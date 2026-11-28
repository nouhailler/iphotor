"""Export des métadonnées en CSV ou JSON, vers un fichier choisi par l'utilisateur uniquement."""

from __future__ import annotations

import csv
import datetime as _dt
import json
import os
import threading
from typing import Callable, Iterable, Optional

from . import storage

# (clé, libellé) — ordre d'export
FIELDS = [
    ("filename", "Nom du fichier"), ("path", "Chemin"), ("extension", "Extension"),
    ("width", "Largeur (px)"), ("height", "Hauteur (px)"), ("file_size", "Taille (octets)"),
    ("date", "Date"), ("taken", "Prise de vue (EXIF)"), ("caption", "Légende"), ("comment", "Commentaire"),
    ("rating", "Note"), ("event", "Événement"), ("favorite", "Favori"), ("tags", "Tags"), ("note", "Note personnelle"),
    ("keywords", "Mots-clés Apple"), ("make", "Fabricant"), ("model", "Appareil"), ("lens", "Objectif"),
    ("focal", "Focale (mm)"), ("focal35", "Focale 24×36 (mm)"), ("aperture", "Ouverture"),
    ("exposure", "Temps de pose (s)"), ("iso", "ISO"), ("gps_lat", "Latitude"), ("gps_lon", "Longitude"),
    ("gps_alt", "Altitude (m)"), ("has_exif", "EXIF présent"), ("analysed", "Métadonnées analysées"),
]
DEFAULT_FIELDS = [k for k, _ in FIELDS]


def _iso(ts) -> str:
    if ts is None:
        return ""
    try:
        return _dt.datetime.fromtimestamp(ts).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return ""


def normalize(rec: dict) -> dict:
    """Valeurs prêtes à l'export (dates ISO 8601, listes, booléens)."""
    out = dict(rec)
    out["extension"] = os.path.splitext(rec.get("filename") or "")[1].lower().lstrip(".")
    out["date"] = _iso(rec.get("date"))
    out["taken"] = _iso(rec.get("taken"))
    out["favorite"] = bool(rec.get("favorite"))
    out["tags"] = list(rec.get("tags") or [])
    out["keywords"] = list(rec.get("keywords") or [])
    out["analysed"] = rec.get("status") == "ok"
    out["has_exif"] = bool(rec.get("has_exif")) if out["analysed"] else None
    return out


def check_destination(path: str, protected: Iterable[str]) -> None:
    if not path:
        raise ValueError("Aucun fichier de destination.")
    storage.assert_outside(path, protected)
    d = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(d):
        raise FileNotFoundError(f"Le dossier de destination n'existe pas : {d}")
    if not os.access(d, os.W_OK):
        raise PermissionError(f"Écriture impossible dans {d}")


def write(path: str, fmt: str, records: Iterable[dict], fields: Optional[list[str]] = None,
          protected: Iterable[str] = (), cancel: Optional[threading.Event] = None,
          progress: Callable[[int], None] = lambda n: None) -> int:
    """Écrit l'export (fichier temporaire puis renommage). Renvoie le nombre de lignes."""
    fields = fields or DEFAULT_FIELDS
    check_destination(path, protected)
    labels = dict(FIELDS)
    tmp = path + ".iphotor-part"
    storage.assert_outside(tmp, protected)
    n = 0
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            if fmt == "csv":
                w = csv.writer(fh, delimiter=";")
                w.writerow([labels.get(f, f) for f in fields])
                for rec in records:
                    if cancel is not None and cancel.is_set():
                        raise InterruptedError
                    r = normalize(rec)
                    w.writerow([", ".join(r[f]) if isinstance(r.get(f), list) else
                                ("oui" if r.get(f) is True else "non" if r.get(f) is False else
                                 "" if r.get(f) is None else r.get(f)) for f in fields])
                    n += 1
                    if n % 500 == 0:
                        progress(n)
            else:
                fh.write('{\n  "generateur": "iphotor",\n  "date_export": '
                         + json.dumps(_dt.datetime.now().isoformat(timespec="seconds"))
                         + ',\n  "photos": [\n')
                for rec in records:
                    if cancel is not None and cancel.is_set():
                        raise InterruptedError
                    r = normalize(rec)
                    fh.write(("    " if n == 0 else ",\n    ")
                             + json.dumps({f: r.get(f) for f in fields}, ensure_ascii=False))
                    n += 1
                    if n % 500 == 0:
                        progress(n)
                fh.write("\n  ]\n}\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    progress(n)
    return n


# ---------------------------------------------------------------------------
# Noms de fichiers selon un motif (« Copier vers un dossier »)
# ---------------------------------------------------------------------------

PATTERN_HELP = ("{date} = AAAA-MM-JJ · {AAAA} {MM} {JJ} · {heure} = HH-MM-SS · {legende} · {nom} "
                "(nom d'origine) · {compteur} ou {compteur:4}")
_BAD = '<>:"/\\|?*'


def format_name(pattern: str, *, date_unix=None, caption: str = "", stem: str = "", counter: int = 1) -> str:
    """Nom (sans extension) construit à partir d'un motif ; caractères interdits remplacés."""
    import re as _re
    d = None
    if date_unix is not None:
        try:
            d = _dt.datetime.fromtimestamp(date_unix)
        except (OverflowError, OSError, ValueError):
            d = None
    values = {
        "date": d.strftime("%Y-%m-%d") if d else "sans-date",
        "AAAA": d.strftime("%Y") if d else "0000", "MM": d.strftime("%m") if d else "00",
        "JJ": d.strftime("%d") if d else "00", "heure": d.strftime("%H-%M-%S") if d else "00-00-00",
        "legende": (caption or stem or "").strip(), "nom": stem,
    }

    def repl(m):
        key, width = m.group(1), m.group(2)
        if key == "compteur":
            return str(counter).zfill(int(width) if width else 1)
        return values.get(key, m.group(0))
    name = _re.sub(r"\{(\w+)(?::(\d+))?\}", repl, pattern or "{nom}")
    name = "".join("_" if c in _BAD or ord(c) < 32 else c for c in name).strip(" .")
    name = _re.sub(r"_+", "_", name)
    return (name or stem or "image")[:180]


# ---------------------------------------------------------------------------
# Galerie HTML statique
# ---------------------------------------------------------------------------

def _esc(s) -> str:
    import html
    return html.escape("" if s is None else str(s), quote=True)


def write_gallery(dest_dir: str, title: str, items: list, make_image, protected=(), cancel=None,
                  progress=lambda n: None, thumb: int = 360, large: int = 1600) -> int:
    """Galerie HTML statique (index.html, miniatures/, images/) dans un NOUVEAU dossier dest_dir.

    items : dicts (filename, path, caption, date, width, height, make, model, tags, favorite).
    make_image(path, max_side) -> image PIL (lecture seule de l'original). Les originaux ne sont
    jamais copiés tels quels : seules des versions JPEG réduites sont écrites.
    """
    storage.assert_outside(dest_dir, protected)
    if os.path.exists(dest_dir):
        raise FileExistsError(f"Le dossier existe déjà : {dest_dir}")
    os.makedirs(os.path.join(dest_dir, "miniatures"))
    os.makedirs(os.path.join(dest_dir, "images"))
    cards = []
    n = 0
    for i, it in enumerate(items, start=1):
        if cancel is not None and cancel.is_set():
            break
        base = f"{i:05d}.jpg"
        try:
            img = make_image(it["path"], large)
            img.save(os.path.join(dest_dir, "images", base), "JPEG", quality=88)
            img.thumbnail((thumb, thumb))
            img.save(os.path.join(dest_dir, "miniatures", base), "JPEG", quality=82)
        except Exception as exc:
            cards.append(f'<figure class="err"><div>Image indisponible<br><small>{_esc(it.get("filename"))}'
                         f'</small></div><figcaption>{_esc(exc)}</figcaption></figure>')
            continue
        meta = " · ".join(x for x in (_iso(it.get("date"))[:10],
                                      " ".join(y for y in (it.get("make"), it.get("model")) if y)) if x)
        tags = ", ".join(it.get("tags") or [])
        cards.append(
            f'<figure><a href="images/{base}"><img loading="lazy" src="miniatures/{base}" alt="{_esc(it.get("caption") or it.get("filename"))}"></a>'
            f'<figcaption><b>{_esc(it.get("caption") or it.get("filename"))}</b>'
            f'{"<span class=fav>♥</span>" if it.get("favorite") else ""}'
            f'<br><small>{_esc(meta)}{(" · " + _esc(tags)) if tags else ""}</small></figcaption></figure>')
        n += 1
        progress(n)
    page = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title>
<style>
:root{{--bg:#F5F6F8;--card:#fff;--text:#202631;--muted:#646F7F;--accent:#3978D5}}
@media (prefers-color-scheme:dark){{:root{{--bg:#171A21;--card:#272E3A;--text:#EDF1F7;--muted:#A0AABA}}}}
body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.4 system-ui,sans-serif}}
header{{padding:24px 16px 8px}} h1{{margin:0;font-size:24px}} header p{{color:var(--muted);margin:4px 0 0}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;padding:16px}}
figure{{margin:0;background:var(--card);border-radius:10px;overflow:hidden;box-shadow:0 1px 3px #0002}}
figure img{{width:100%;aspect-ratio:1/1;object-fit:cover;display:block}}
figcaption{{padding:8px 10px}} small{{color:var(--muted)}} .fav{{color:#DE3F5C;margin-left:6px}}
.err div{{aspect-ratio:1/1;display:flex;align-items:center;justify-content:center;text-align:center;color:var(--muted)}}
</style></head><body>
<header><h1>{_esc(title)}</h1><p>{n} photo{"s" if n > 1 else ""} — galerie générée par iphotor le {_dt.datetime.now().strftime("%d/%m/%Y")}</p></header>
<main>
{chr(10).join(cards)}
</main></body></html>
"""
    with open(os.path.join(dest_dir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    return n
