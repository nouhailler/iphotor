"""Recherche visuelle locale (V4, module E) : photos qui se ressemblent, sans connaître leur nom, leur date
ou leur lieu. Tout est calculé sur l'ordinateur : aucune photo, aucune empreinte n'est transmise.

Deux niveaux de représentation (« modèles ») :

- « signature » (niveau 1, toujours disponible, Pillow seul) : disposition des couleurs, histogramme des
  teintes, orientation des contours. Retrouve une même image (recadrée, réduite, recompressée), les
  prises de vue d'une même scène et les ambiances de couleur voisines ; ne « comprend » pas le sujet.
- « dinov2 » (niveau 2, facultatif) : réseau DINOv2 ViT-S/14 (Meta, licence Apache 2.0) exécuté par
  onnxruntime sur le processeur, version quantifiée int8 de 24 Mo téléchargée à la demande (empreinte
  SHA-256 vérifiée). Rapproche aussi des scènes semblables (plage, montagne, ville, intérieur…).

Index : base SQLite propre (jamais l'index photographique), dans le cache d'iphotor : un vecteur par
photo et par modèle, avec la signature du fichier (taille et date) pour ne recalculer que ce qui a
changé. Les originaux ne sont qu'ouverts en lecture.
"""

from __future__ import annotations

import array
import hashlib
import math
import os
import sqlite3
import threading
import time
import urllib.request
from dataclasses import dataclass
from typing import Callable, Iterable, Optional

from . import storage

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore

SIGNATURE, DINO = "signature", "dinov2"
MODELS = (SIGNATURE, DINO)
MODEL_LABELS = {SIGNATURE: "Empreinte visuelle (intégrée)", DINO: "DINOv2 (modèle local, facultatif)"}

# Modèle DINOv2 : facebook/dinov2-small (Apache 2.0), poids ONNX quantifiés publiés par onnx-community.
# Deux variantes de 24 Mo : int8 (la plus précise, préférée) et uint8. V4 (étape 7) : onnxruntime 1.21
# (paquet Debian 13) ne sait pas exécuter l'int8 (ConvInteger sur poids int8) ; il exécute l'uint8.
# Les vecteurs des deux variantes diffèrent un peu (cosinus médian 0,98) : chacune a sa clé d'index.
_HF = "https://huggingface.co/onnx-community/dinov2-small/resolve/main/onnx/"
DINO_SIZE = 24446700
DINO_VARIANTS = {   # variante : (fichier local, adresse, SHA-256, clé d'index des vecteurs)
    "int8": ("dinov2-small-int8.onnx", _HF + "model_int8.onnx",
             "dfce54a839b491f395c516350ebb4a78f947e9170a6beac0f2bc5638e0f09d61", "dinov2"),
    "uint8": ("dinov2-small-uint8.onnx", _HF + "model_uint8.onnx",
              "c179f8f7f592449c4c1bca4cd124a7538021428c5ffb89afde9503935b197efb", "dinov2-u8"),
}
DINO_ORDER = ("int8", "uint8")
DINO_URL = DINO_VARIANTS["int8"][1]
DINO_SHA256 = DINO_VARIANTS["int8"][2]
DINO_FILE = DINO_VARIANTS["int8"][0]
DINO_LICENSE = ("DINOv2 ViT-S/14 — Meta AI, licence Apache 2.0 (facebook/dinov2-small) ; conversion ONNX "
                "onnx-community/dinov2-small.")
DINO_SIZE_LABEL = "24 Mo"

SCHEMA_VERSION = 1


# -- dépendances facultatives ------------------------------------------------------------------------
def numpy_module():
    try:
        import numpy
        return numpy
    except Exception:
        return None


def onnx_available() -> tuple[bool, str]:
    """(disponible, détail) : onnxruntime et numpy importables ? Importés seulement à la demande."""
    np = numpy_module()
    if np is None:
        return False, "numpy absent"
    try:
        import onnxruntime
    except Exception as exc:
        return False, f"onnxruntime absent ({type(exc).__name__})"
    return True, f"onnxruntime {getattr(onnxruntime, '__version__', '')}, numpy {np.__version__}"


def model_path(model_dir: str, variant: str = "") -> str:
    """Chemin du modèle : la variante demandée, sinon celle qui fonctionne ici, sinon l'int8."""
    variant = variant or usable_variant(model_dir) or "int8"
    return os.path.join(model_dir, DINO_VARIANTS[variant][0])


def installed_variants(model_dir: str) -> list:
    out = []
    for v in DINO_ORDER:
        p = os.path.join(model_dir, DINO_VARIANTS[v][0])
        if os.path.isfile(p) and os.path.getsize(p) == DINO_SIZE:
            out.append(v)
    return out


def model_installed(model_dir: str) -> bool:
    """Un fichier de modèle est présent (il peut ne pas fonctionner avec cet onnxruntime : model_ready)."""
    return bool(installed_variants(model_dir))


_USABLE: dict = {}


def _session_ok(path: str) -> bool:
    """La session onnxruntime s'ouvre-t-elle sur ce fichier ? (opérations prises en charge par cette version)"""
    try:
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        ort.InferenceSession(path, opts, providers=["CPUExecutionProvider"])
        return True
    except Exception:
        return False


def usable_variant(model_dir: str) -> str:
    """Première variante installée qui s'exécute avec l'onnxruntime présent ('' si aucune).
    Le résultat est gardé tant que les fichiers ne changent pas (ouvrir une session prend ~0,3 s)."""
    if not model_dir:
        return ""
    found = installed_variants(model_dir)
    stamp = (model_dir, tuple((v, os.path.getmtime(os.path.join(model_dir, DINO_VARIANTS[v][0]))) for v in found))
    if stamp not in _USABLE:
        ok = ""
        if found and onnx_available()[0]:
            for v in found:
                if _session_ok(os.path.join(model_dir, DINO_VARIANTS[v][0])):
                    ok = v
                    break
        _USABLE[stamp] = ok
    return _USABLE[stamp]


def model_ready(model_dir: str) -> bool:
    return bool(usable_variant(model_dir))


def index_key(model: str, model_dir: str = "") -> str:
    """Nom sous lequel les vecteurs sont rangés dans l'index : 'signature', 'dinov2' (int8) ou 'dinov2-u8'."""
    if model != DINO:
        return model
    return DINO_VARIANTS[usable_variant(model_dir) or "int8"][3]


def install_model(model_dir: str, user_agent: str, progress: Optional[Callable[[int, int, str], None]] = None,
                  cancel: Optional[threading.Event] = None) -> str:
    """Installe le modèle DINOv2 (seul échange réseau de la recherche visuelle, sur demande explicite).
    Essaie l'int8, puis l'uint8 si cet onnxruntime ne sait pas exécuter l'int8 ; chaque fichier est
    vérifié (taille, SHA-256) ; un fichier qui ne s'exécute pas est retiré. Aucune photo n'est envoyée."""
    can_test = onnx_available()[0]
    last = None
    for variant in DINO_ORDER:
        path = os.path.join(model_dir, DINO_VARIANTS[variant][0])
        if variant not in installed_variants(model_dir):
            _download(model_dir, variant, user_agent, progress, cancel)
        if not can_test or _session_ok(path):
            _USABLE.clear()
            return path
        os.remove(path)
        last = variant
    _USABLE.clear()
    raise RuntimeError(f"aucune variante du modèle ne s'exécute avec cet onnxruntime (dernière essayée : {last})")


def _download(model_dir: str, variant: str, user_agent: str, progress, cancel) -> str:
    fname, url, sha, _key = DINO_VARIANTS[variant]
    os.makedirs(model_dir, exist_ok=True)
    dest = os.path.join(model_dir, fname)
    tmp = dest + ".part"
    h = hashlib.sha256()
    done = 0
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
            while True:
                if cancel is not None and cancel.is_set():
                    raise InterruptedError
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, DINO_SIZE, f"Téléchargement du modèle ({variant}) : "
                                              f"{done / 1e6:.1f} / {DINO_SIZE / 1e6:.1f} Mo")
        if done != DINO_SIZE or h.hexdigest() != sha:
            raise ValueError("le fichier téléchargé ne correspond pas au modèle attendu (empreinte SHA-256)")
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return dest


# -- niveau 1 : empreinte visuelle (Pillow seul) -------------------------------------------------------
_W_LAYOUT, _W_HIST, _W_EDGES = 1.0, 1.0, 0.8


def _unit(v: list) -> list:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _pixels(img) -> list:
    """Pixels d'une image (get_flattened_data depuis Pillow 12, getdata avant)."""
    f = getattr(img, "get_flattened_data", None)
    return list(f() if f is not None else img.getdata())


def _rgb(img):
    if hasattr(ImageOps, "exif_transpose"):
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass
    return img.convert("RGB")


def signature(img) -> list:
    """Vecteur unitaire (153 valeurs) : disposition des couleurs 4×4 (YCbCr centré), histogramme
    teinte × saturation × luminosité (8×3×3, racine carrée), orientation des contours (8 directions
    sur 2×2 zones, plus la densité de contours)."""
    rgb = _rgb(img)
    # disposition des couleurs
    small = rgb.convert("YCbCr").resize((4, 4), Image.BOX)
    layout = [(c - 128) / 128.0 for px in _pixels(small) for c in px]
    # histogramme des couleurs
    hsv = rgb.resize((48, 48), Image.BILINEAR).convert("HSV")
    hist = [0.0] * 72
    for hh, ss, vv in _pixels(hsv):
        if ss < 40 or vv < 40:          # gris, noir : la teinte n'a pas de sens
            b = (0 if vv < 85 else 1 if vv < 170 else 2) * 24 + 0
        else:
            b = (min(2, ss // 86)) * 24 + (min(2, vv // 86)) * 8 + hh // 32
        hist[b] += 1.0
    total = sum(hist) or 1.0
    hist = [math.sqrt(x / total) for x in hist]
    # orientation des contours
    g = rgb.convert("L").resize((32, 32), Image.BILINEAR)
    px = _pixels(g)
    cells = [[0.0] * 8 for _ in range(4)]
    strong = 0
    for y in range(1, 31):
        row = y * 32
        for x in range(1, 31):
            gx = px[row + x + 1] - px[row + x - 1]
            gy = px[row + 32 + x] - px[row - 32 + x]
            m = math.hypot(gx, gy)
            if m < 8:
                continue
            if m > 40:
                strong += 1
            a = math.atan2(gy, gx) % math.pi
            cells[(y // 16) * 2 + (x // 16)][min(7, int(a / math.pi * 8))] += m
    edges = [v for c in cells for v in c]
    edges = _unit(edges) + [strong / 900.0]
    out = ([x * _W_LAYOUT for x in _unit(layout)] + [x * _W_HIST for x in _unit(hist)]
           + [x * _W_EDGES for x in _unit(edges)])
    return _unit(out)


# -- niveau 2 : DINOv2 (onnxruntime, facultatif) -------------------------------------------------------
_MEAN = (0.485, 0.456, 0.406)
_STD = (0.229, 0.224, 0.225)


class Dino:
    """Session onnxruntime du modèle DINOv2 ; vecteur = jeton de classe normalisé (384 valeurs)."""

    def __init__(self, model_dir: str, threads: int = 0):
        import onnxruntime as ort
        self.np = numpy_module()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads or max(1, min(4, (os.cpu_count() or 2) // 2))
        opts.inter_op_num_threads = 1
        self.variant = usable_variant(model_dir)
        if not self.variant:
            raise RuntimeError("le modèle DINOv2 installé ne s'exécute pas avec cet onnxruntime "
                               "(retéléchargez-le : la variante compatible sera choisie)"
                               if model_installed(model_dir) else "modèle DINOv2 non installé")
        self.key = DINO_VARIANTS[self.variant][3]
        self.session = ort.InferenceSession(model_path(model_dir, self.variant), opts,
                                            providers=["CPUExecutionProvider"])

    def embed(self, img) -> list:
        np = self.np
        rgb = _rgb(img)
        w, h = rgb.size
        k = 256 / min(w, h)
        rgb = rgb.resize((max(224, round(w * k)), max(224, round(h * k))), Image.BICUBIC)
        w, h = rgb.size
        left, top = (w - 224) // 2, (h - 224) // 2
        rgb = rgb.crop((left, top, left + 224, top + 224))
        x = np.asarray(rgb, dtype=np.float32) / 255.0
        x = (x - np.array(_MEAN, dtype=np.float32)) / np.array(_STD, dtype=np.float32)
        x = x.transpose(2, 0, 1)[None, ...]
        out = self.session.run(None, {"pixel_values": x})[0][0]
        v = out[0]
        v = v / (float(np.linalg.norm(v)) or 1.0)
        return v.astype(np.float32).tolist()


class Embedder:
    """Calcule le vecteur d'une image PIL pour un modèle donné."""

    def __init__(self, model: str, model_dir: str = ""):
        self.model = model
        self.dino = Dino(model_dir) if model == DINO else None
        self.key = self.dino.key if self.dino is not None else model     # clé des vecteurs dans l'index

    def __call__(self, img) -> list:
        if Image is None:
            raise RuntimeError("Pillow est nécessaire")
        if self.dino is not None:
            return self.dino.embed(img)
        return signature(img)


# -- index visuel -------------------------------------------------------------------------------------
@dataclass
class Item:
    key: str
    path: str
    label: str = ""


def _pack(vec: list) -> bytes:
    return array.array("f", vec).tobytes()


def _unpack(blob: bytes) -> array.array:
    a = array.array("f")
    a.frombytes(blob)
    return a


class VisualIndex:
    """Base SQLite de l'index visuel (cache d'iphotor). Supprimer ce fichier ne supprime aucune photo."""

    def __init__(self, path: str, protected: Iterable[str] = ()):
        storage.assert_outside(path, protected)
        self.path = path

    def connect(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        con = sqlite3.connect(self.path, timeout=30)
        v = con.execute("PRAGMA user_version").fetchone()[0]
        if v < SCHEMA_VERSION:
            con.executescript(
                "CREATE TABLE IF NOT EXISTS vectors (key TEXT NOT NULL, model TEXT NOT NULL, sig TEXT, "
                "dim INTEGER, vec BLOB, updated REAL, PRIMARY KEY (key, model));"
                "CREATE TABLE IF NOT EXISTS failures (key TEXT NOT NULL, model TEXT NOT NULL, sig TEXT, "
                "reason TEXT, PRIMARY KEY (key, model));")
            con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            con.commit()
        return con

    def exists(self) -> bool:
        return os.path.isfile(self.path)

    def counts(self, model: str, keys: Optional[set] = None) -> tuple[int, int]:
        """(photos indexées, photos impossibles à analyser) parmi keys (toutes si None)."""
        if not self.exists():
            return 0, 0
        con = self.connect()
        try:
            ok = [r[0] for r in con.execute("SELECT key FROM vectors WHERE model = ?", (model,))]
            bad = [r[0] for r in con.execute("SELECT key FROM failures WHERE model = ?", (model,))]
        finally:
            con.close()
        if keys is not None:
            return sum(1 for k in ok if k in keys), sum(1 for k in bad if k in keys)
        return len(ok), len(bad)

    def known(self, model: str) -> tuple[dict, dict]:
        """({clé: signature} des vecteurs, {clé: signature} des échecs) pour un modèle."""
        if not self.exists():
            return {}, {}
        con = self.connect()
        try:
            ok = dict(con.execute("SELECT key, sig FROM vectors WHERE model = ?", (model,)).fetchall())
            bad = dict(con.execute("SELECT key, sig FROM failures WHERE model = ?", (model,)).fetchall())
        finally:
            con.close()
        return ok, bad

    def vector(self, key: str, model: str) -> Optional[array.array]:
        if not self.exists():
            return None
        con = self.connect()
        try:
            r = con.execute("SELECT vec FROM vectors WHERE key = ? AND model = ?", (key, model)).fetchone()
        finally:
            con.close()
        return _unpack(r[0]) if r else None

    def load(self, model: str, keys: Optional[set] = None) -> tuple[list, object]:
        """(clés, vecteurs) pour la recherche : matrice numpy si disponible, sinon liste de tableaux."""
        if not self.exists():
            return [], []
        con = self.connect()
        try:
            rows = [(k, v) for k, v in con.execute("SELECT key, vec FROM vectors WHERE model = ?", (model,))
                    if keys is None or k in keys]
        finally:
            con.close()
        names = [k for k, _v in rows]
        np = numpy_module()
        if np is not None:
            if not rows:
                return names, np.zeros((0, 1), dtype=np.float32)
            mat = np.frombuffer(b"".join(v for _k, v in rows), dtype=np.float32)
            return names, mat.reshape(len(rows), -1)
        return names, [_unpack(v) for _k, v in rows]

    def clear(self) -> None:
        """Supprime le seul fichier de l'index visuel (et ses fichiers annexes SQLite)."""
        for suffix in ("", "-journal", "-wal", "-shm"):
            p = self.path + suffix
            if os.path.isfile(p):
                os.remove(p)


def build(index: VisualIndex, items: list, model: str, embed: Callable, load_image: Callable,
          progress: Optional[Callable[[int, int, str], None]] = None, cancel: Optional[threading.Event] = None,
          reindex: bool = False, batch: int = 40) -> dict:
    """Indexe les photos (lecture seule), en reprenant là où l'index s'était arrêté.

    items : [Item(clé, chemin)] ; load_image(chemin) -> image PIL réduite ; embed(image) -> vecteur.
    Une photo déjà indexée dont le fichier n'a pas changé (taille et date) n'est pas relue ; reindex :
    tout recalculer. Les résultats sont enregistrés par paquets : une interruption ne perd presque rien.
    Renvoie {"done", "reused", "failed", "missing", "total", "cancelled", "seconds"}."""
    t0 = time.time()
    ok, bad = ({}, {}) if reindex else index.known(model)
    stats = {"done": 0, "reused": 0, "failed": 0, "missing": 0, "total": len(items), "cancelled": False}
    todo = []
    for it in items:
        sig = storage.file_signature(it.path) if it.path else None
        if sig is None:
            stats["missing"] += 1
            todo.append((it, None))
            continue
        if ok.get(it.key) == sig or bad.get(it.key) == sig:
            stats["reused"] += 1
            continue
        todo.append((it, sig))
    con = index.connect()
    vecs, fails = [], []

    def flush():
        if vecs:
            con.executemany("INSERT OR REPLACE INTO vectors VALUES (?, ?, ?, ?, ?, ?)", vecs)
            con.executemany("DELETE FROM failures WHERE key = ? AND model = ?", [(v[0], model) for v in vecs])
        if fails:
            con.executemany("INSERT OR REPLACE INTO failures VALUES (?, ?, ?, ?)", fails)
        con.commit()
        vecs.clear()
        fails.clear()
    try:
        n = len(todo)
        for i, (it, sig) in enumerate(todo, start=1):
            if cancel is not None and cancel.is_set():
                stats["cancelled"] = True
                break
            if sig is None:
                fails.append((it.key, model, None, "fichier introuvable"))
            else:
                try:
                    img = load_image(it.path)
                    vec = embed(img)
                    vecs.append((it.key, model, sig, len(vec), _pack(vec), time.time()))
                    stats["done"] += 1
                except Exception as exc:     # format non pris en charge, fichier abîmé…
                    reason = str(exc) or type(exc).__name__
                    fails.append((it.key, model, sig, reason[:200]))
                    stats["failed"] += 1
            if len(vecs) + len(fails) >= batch:
                flush()
            if progress:
                progress(i, n, it.label or os.path.basename(it.path or it.key))
        flush()
    finally:
        con.close()
    stats["seconds"] = round(time.time() - t0, 2)
    return stats


# -- recherche ----------------------------------------------------------------------------------------
@dataclass
class Result:
    hits: list            # [(clé, similarité cosinus)], de la plus proche à la moins proche
    baseline: float       # similarité médiane de la requête avec toute la source (repère « sans rapport »)
    model: str = SIGNATURE

    def describe(self, score: float) -> tuple[int, str]:
        return similarity(score, self.model, self.baseline)


def search(query: list, names: list, vectors, k: int = 24, exclude: Iterable[str] = (),
           model: str = SIGNATURE) -> Result:
    """Les k photos les plus proches de la requête, et la similarité médiane avec toute la source."""
    skip = set(exclude)
    if not names:
        return Result([], 0.0, model)
    np = numpy_module()
    if np is not None and hasattr(vectors, "shape"):
        q = np.asarray(query, dtype=np.float32)
        if vectors.shape[1] != q.shape[0]:
            return Result([], 0.0, model)
        scores = vectors @ q
        order = np.argsort(-scores)
        out = []
        for i in order:
            if names[i] in skip:
                continue
            out.append((names[i], float(scores[i])))
            if len(out) >= k:
                break
        return Result(out, float(np.median(scores)), model)
    import heapq
    import operator
    q = list(query)
    scores = [(sum(map(operator.mul, v, q)), names[i]) for i, v in enumerate(vectors) if len(v) == len(q)]
    if not scores:
        return Result([], 0.0, model)
    med = sorted(s for s, _n in scores)[len(scores) // 2]
    best = heapq.nlargest(k, ((s, n) for s, n in scores if n not in skip))
    return Result([(n, s) for s, n in best], med, model)


# Au-delà de ce seuil (cosinus), deux images sont la même photo, à un recadrage ou une compression près.
IDENTICAL = {SIGNATURE: 0.985, DINO: 0.97, "dinov2-u8": 0.97}


def similarity(score: float, model: str, baseline: float = 0.0) -> tuple[int, str]:
    """(pourcentage, appréciation) lisibles : 100 % pour une image identique, 0 % pour une image aussi
    éloignée que la photo « médiane » de la source (repère qui s'adapte à chaque bibliothèque)."""
    b = min(0.95, max(0.0, baseline))
    pct = max(0, min(100, round(100 * (score - b) / (1 - b))))
    if score >= IDENTICAL.get(model, 0.985):
        text = "identique ou presque"
    elif pct >= 75:
        text = "très proche"
    elif pct >= 50:
        text = "proche"
    elif pct >= 25:
        text = "ressemblance"
    else:
        text = "lointaine"
    return pct, text
