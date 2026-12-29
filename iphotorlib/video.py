"""Export vidéo d'un itinéraire (4.1.0) : séquencement, composition des images, pilotage d'ffmpeg. Sans Tkinter.

Cahier des charges : reports/v4.1/CAHIER_DES_CHARGES_EXPORT_VIDEO.md (validé le 25/12/2026).

- Entrée : les journées de `voyage.build_days` (photos : dicts {"ts", "lat", "lon", "path", "caption",
  "place", "is_video", "video_path", "thumb", …}). Les chemins sont résolus par l'appelant ; ce module
  ne fait que les LIRE (Pillow, ou ffmpeg pour une image d'une vidéo).
- Séquences : titre, vue d'ensemble, puis pour chaque journée un intertitre, la carte du jour (le tracé
  avance d'arrêt en arrêt) et les photos de chaque arrêt ; image de fin. Mode « diaporama » : sans carte.
- Carte : tuiles DÉJÀ EN CACHE seulement (`cartefixe`), aucun téléchargement ; attribution OpenStreetMap
  sur chaque image de carte qui utilise des tuiles et sur l'image de fin.
- Photos en mode carte : vignette en bas à droite avec le parcours du jour et le repère GPS de la photo,
  composée de la carte du jour déjà préparée et des tuiles en cache seulement.
- Les images sont envoyées à ffmpeg par un tube (rawvideo RGB → H.264, AAC pour la musique, MP4).
  Le fichier est écrit sous « <nom>.mp4.partiel » puis renommé ; arrêt ou erreur : le fichier partiel
  (créé ici) est supprimé, rien d'autre n'est touché. `check_dest` (garde-fou assert_outside de
  l'appelant) est appelé avant toute écriture.
"""

from __future__ import annotations

import collections
import glob
import io
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Iterable, Optional

from . import cartefixe, storage, voyage
from . import tiles as tilelib

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore

# -- réglages -------------------------------------------------------------------------------------------
SIZES = {"1080p": (1920, 1080), "720p": (1280, 720)}
FPS_CHOICES = (25, 30)
PHOTO_S_RANGE = (2.0, 8.0)
FADE_RANGE = (0.0, 1.0)
DEFAULTS = {"mode": "carte", "size": "1080p", "fps": 25, "photo_s": 3.0, "fade_s": 0.6, "kenburns": True,
            "banner": True, "max_per_stop": 0, "music": "", "map_zoom": 0}
MAP_ZOOM_CHOICES = (0, 15, 16, 17)       # 0 = automatique, avec 16 comme maximum historique
MODES = ("carte", "diaporama")

TITLE_S, OVERVIEW_S, OVERVIEW_DRAW_S, DAYTITLE_S, END_S = 4.0, 5.0, 3.5, 2.5, 3.0
ROUTE_S = 4.0               # 4.1.1 : parcours complet, sans les arrêts, avant l'image de fin
DAYMAP_S, LEG_S, HOLD_S = 2.0, 1.2, 0.4
KB_ZOOM = 0.08              # zoom lent : au plus 8 %
MAP_K = 1.6                 # carte du jour composée 1,6 fois plus grande que la vidéo (la caméra s'y déplace)
LONG_VIDEO_S = 20 * 60      # au-delà : confirmation dans le dialogue
MUSIC_FADE_S = 2.0
# libx264 garde des images d'avance pour chaque fil : sans limite (16 fils), pic mesuré à 1,1 Go en 1080p ;
# à 8 fils, environ 0,7 Go, pour un temps à peine plus long (la composition des images reste le facteur limitant)
ENCODER_THREADS = 8
TEXT_S_PER_WORD, TEXT_MAX_S = 0.3, 8.0      # intertitre d'une journée avec un texte du carnet : temps de lecture
TEXT_MAX_LINES = 6

BG = (18, 20, 24)
TEXT = (240, 242, 245)
MUTED = (168, 175, 186)
DAY_COLORS = cartefixe.DAY_COLORS

INSTALL_HINT_LINUX = "Installez le paquet ffmpeg : sudo apt install ffmpeg"
INSTALL_HINT_WINDOWS = ("Installez ffmpeg, par exemple dans un terminal : winget install Gyan.FFmpeg "
                        "(site officiel : https://ffmpeg.org). Ou placez ffmpeg.exe dans « Program Files\\ffmpeg\\bin » "
                        "ou à côté d'iphotor.exe. Relancez ensuite iphotor.")

_NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}     # pas de fenêtre de console sous Windows


def install_hint() -> str:
    return INSTALL_HINT_WINDOWS if os.name == "nt" else INSTALL_HINT_LINUX


def _windows_candidates(env: dict, app_dir: str) -> list:
    """Emplacements habituels d'ffmpeg.exe sous Windows (installé à la main, par winget, Chocolatey ou Scoop, ou
    posé à côté d'iphotor), dans l'ordre où ils sont essayés. Rien n'est téléchargé."""
    out = []
    if app_dir:
        out += [os.path.join(app_dir, "ffmpeg.exe"), os.path.join(app_dir, "ffmpeg", "bin", "ffmpeg.exe")]
    for var in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA"):
        base = env.get(var)
        if base:
            out += [os.path.join(base, "ffmpeg", "bin", "ffmpeg.exe"), os.path.join(base, "ffmpeg", "ffmpeg.exe")]
    local = env.get("LOCALAPPDATA")
    if local:
        out.append(os.path.join(local, "Microsoft", "WinGet", "Links", "ffmpeg.exe"))
        # winget install Gyan.FFmpeg : …\WinGet\Packages\Gyan.FFmpeg_…\ffmpeg-7.1-full_build\bin\ffmpeg.exe
        out += sorted(glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "*", "bin",
                                             "ffmpeg.exe")), reverse=True)
    pdata = env.get("ProgramData") or env.get("ALLUSERSPROFILE")
    if pdata:
        out.append(os.path.join(pdata, "chocolatey", "bin", "ffmpeg.exe"))
    home = env.get("USERPROFILE")
    if home:
        out.append(os.path.join(home, "scoop", "shims", "ffmpeg.exe"))
    drive = env.get("SystemDrive", "C:")
    out.append(os.path.join(drive + os.sep, "ffmpeg", "bin", "ffmpeg.exe"))
    return out


def find_ffmpeg() -> Optional[str]:
    """ffmpeg du PATH ; sous Windows aussi les emplacements habituels (_windows_candidates)."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    if os.name == "nt":
        app_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]))
        for c in _windows_candidates(dict(os.environ), app_dir):
            if os.path.isfile(c):
                return c
    return None


def available() -> bool:
    return Image is not None and find_ffmpeg() is not None


def normalize(opts: Optional[dict]) -> dict:
    """Réglages complétés et ramenés dans leurs bornes."""
    o = dict(DEFAULTS)
    o.update({k: v for k, v in (opts or {}).items() if k in DEFAULTS})
    if o["mode"] not in MODES:
        o["mode"] = DEFAULTS["mode"]
    if o["size"] not in SIZES:
        o["size"] = DEFAULTS["size"]
    try:
        o["map_zoom"] = int(o["map_zoom"] or 0)
    except (TypeError, ValueError):
        o["map_zoom"] = 0
    if o["map_zoom"] not in MAP_ZOOM_CHOICES:
        o["map_zoom"] = 0
    o["fps"] = int(o["fps"]) if int(o["fps"]) in FPS_CHOICES else DEFAULTS["fps"]
    o["photo_s"] = min(PHOTO_S_RANGE[1], max(PHOTO_S_RANGE[0], float(o["photo_s"])))
    o["fade_s"] = min(FADE_RANGE[1], max(FADE_RANGE[0], float(o["fade_s"])))
    o["max_per_stop"] = max(0, int(o["max_per_stop"] or 0))
    o["kenburns"], o["banner"] = bool(o["kenburns"]), bool(o["banner"])
    o["music"] = o["music"] or ""
    return o


# -- polices --------------------------------------------------------------------------------------------
_FONT_DIRS = ("/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/inter",
              os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"))
_fonts: dict = {}


def font(size: int, weight: str = "Regular"):
    """Inter (Regular, Medium, SemiBold, Bold) si elle est installée, sinon la police par défaut de Pillow."""
    key = (size, weight)
    if key in _fonts:
        return _fonts[key]
    f = None
    for d in _FONT_DIRS:
        for ext in (".otf", ".ttf"):
            path = os.path.join(d, f"Inter-{weight}{ext}")
            if os.path.isfile(path):
                try:
                    f = ImageFont.truetype(path, size)
                    break
                except OSError:
                    pass
        if f is not None:
            break
    if f is None:
        try:
            f = ImageFont.load_default(size=size)
        except TypeError:      # Pillow < 10.1
            f = ImageFont.load_default()
    _fonts[key] = f
    return f


def _text_w(draw, text: str, f) -> int:
    b = draw.textbbox((0, 0), text, font=f)
    return b[2] - b[0]


def _fit_text(draw, text: str, f, max_w: int) -> str:
    """Coupe le texte (« … ») pour qu'il tienne dans max_w pixels."""
    if _text_w(draw, text, f) <= max_w:
        return text
    while text and _text_w(draw, text + "…", f) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def _wrap(draw, text: str, f, max_w: int, max_lines: int) -> list:
    """Lignes de text tenant dans max_w pixels (au plus max_lines, la dernière coupée par « … »)."""
    lines: list = []
    for para in (text or "").splitlines():
        words, cur = para.split(), ""
        for w in words:
            t = f"{cur} {w}".strip()
            if not cur or _text_w(draw, t, f) <= max_w:
                cur = t
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _fit_text(draw, lines[-1] + " …", f, max_w)
    return [_fit_text(draw, ln, f, max_w) for ln in lines]


def build_days(items: list, texts: Optional[dict] = None) -> list:
    """Journées de voyage.build_days (l'ordre des éléments est gardé dans chaque journée), avec le titre et le
    texte du carnet s'il y en a : texts = {AAAA-MM-JJ: (titre, texte)}."""
    days = voyage.build_days(items)
    for d in days:
        d["title"], d["text"] = (texts or {}).get(d["iso"], ("", ""))
    return days


def _ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


# -- lecture des images (seulement lecture) -------------------------------------------------------------
def default_loader(item: dict, w: int, h: int):
    """Photo réduite pour tenir dans w × h, orientation EXIF appliquée. Ouverte en lecture seule."""
    path = item.get("path")
    if not path:
        return None
    with Image.open(path) as im:
        try:
            im.draft("RGB", (w, h))
        except (AttributeError, ValueError):
            pass
        im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((w, h), Image.LANCZOS)
    return im


def video_frame(ffmpeg: str, path: str, w: int, h: int):
    """Image d'une vidéo (à 1 s, sinon la première), lue par ffmpeg sans rien écrire."""
    for ss in ("1", "0"):
        try:
            r = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-ss", ss, "-i", path, "-frames:v", "1",
                                "-f", "image2pipe", "-c:v", "png", "-"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60, **_NOWIN)
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode == 0 and r.stdout:
            try:
                im = Image.open(io.BytesIO(r.stdout)).convert("RGB")
            except OSError:
                continue
            im.thumbnail((w, h), Image.LANCZOS)
            return im
    return None


# -- plan de la vidéo -----------------------------------------------------------------------------------
class Segment:
    """Une séquence : kind ∈ title, overview, daytitle, daymap, leg, photo, end ; dur (s) ; fade (s) :
    fondu enchaîné avec la séquence précédente (chevauchement) ; start : début dans la vidéo."""
    __slots__ = ("kind", "dur", "fade", "data", "start")

    def __init__(self, kind: str, dur: float, fade: float, data: Optional[dict] = None):
        self.kind, self.dur, self.fade, self.data, self.start = kind, dur, fade, data or {}, 0.0

    def __repr__(self) -> str:  # pragma: no cover
        return f"<{self.kind} {self.start:.2f}+{self.dur:.2f}>"


class Plan:
    def __init__(self, opts: dict, segments: list, title: str, days: list):
        self.opts, self.segments, self.title, self.days = opts, segments, title, days
        self.size = SIZES[opts["size"]]
        self.fps = opts["fps"]
        t = 0.0
        for i, s in enumerate(segments):
            if i:
                t -= s.fade
            s.start = t
            t += s.dur
        self.duration = t
        self.frames = int(round(t * self.fps))
        self.photos = sum(1 for s in segments if s.kind == "photo")
        self.long = t > LONG_VIDEO_S

    def photo_items(self) -> list:
        """Éléments des photos, dans l'ordre où elles passent dans la vidéo."""
        return [s.data["item"] for s in self.segments if s.kind == "photo"]

    def map_days(self) -> list:
        """[(indice de la journée, points de cadrage)] des cartes du jour, pour la couverture des tuiles.

        Les points de cadrage comprennent les arrêts et les limites GPS des photos, afin que les vignettes
        et leurs repères restent dans la carte en réutilisant les tuiles de cette vue.
        """
        return [(d, pts) for d, pts, _z in self._map_days()]

    def _map_days(self) -> list:
        seen, out = set(), []
        for s in self.segments:
            if s.kind in ("daymap", "leg") and s.data["day"] not in seen:
                seen.add(s.data["day"])
                out.append((s.data["day"], s.data.get("view_pts", s.data["pts"]), s.data.get("zoom")))
        return out


def item_id(it: dict) -> tuple:
    """Identifiant stable d'un élément de la vidéo (portée, clé, chemin) : sert à en écarter certains."""
    return (it.get("scope"), it.get("key"), it.get("path"))


def _pick(photos: list, m: int) -> list:
    """m photos réparties sur la liste (première et dernière comprises)."""
    if m <= 0 or len(photos) <= m:
        return list(photos)
    if m == 1:
        return [photos[0]]
    return [photos[round(i * (len(photos) - 1) / (m - 1))] for i in range(m)]


def _groups(day: dict, max_per_stop: int, exclude: frozenset = frozenset()) -> list:
    """Photos de la journée, dans l'ordre de la journée (ordre du carnet), groupées par arrêt.
    Une photo sans coordonnées reste avec le groupe en cours ; un premier groupe sans arrêt adopte le
    premier arrêt rencontré (la carte arrive avant les photos)."""
    idx = {}
    for si, st in enumerate(day.get("stops") or []):
        for p in st["pts"]:
            idx[id(p)] = si
    groups: list = []
    for p in day["photos"]:
        si = idx.get(id(p))
        cur = groups[-1] if groups else None
        if cur is None:
            groups.append({"stop": si, "photos": [p]})
        elif si is None or si == cur["stop"]:
            cur["photos"].append(p)
        elif cur["stop"] is None:
            cur["stop"] = si
            cur["photos"].append(p)
        else:
            groups.append({"stop": si, "photos": [p]})
    for g in groups:
        # le choix « au plus N par arrêt » est fait d'abord : écarter une photo ne fait pas entrer sa voisine
        g["photos"] = [p for p in _pick(g["photos"], max_per_stop) if item_id(p) not in exclude]
    return groups


def _town_names(day: dict, place_name: Optional[Callable]) -> str:
    if not place_name:
        return ""
    names: list = []
    for t in day.get("towns") or []:
        try:
            n = place_name(t["lat"], t["lon"])
        except Exception:
            n = None
        if n and n not in names:
            names.append(n)
    return " · ".join(names[:4]) + (" …" if len(names) > 4 else "")


def _photo_map_points(day: dict, route_pts: list) -> list:
    """Points de cadrage d'une carte de journée, en incluant les limites GPS des photos.

    Seules deux extrémités sont ajoutées : le cadrage et les tuiles couvrent ainsi toutes les photos,
    sans multiplier les points ni modifier le tracé des arrêts.
    """
    gps = [(p["lat"], p["lon"]) for p in day.get("photos", []) if voyage.has_gps(p)]
    out = list(route_pts)
    if gps:
        for p in ((min(x for x, _y in gps), min(y for _x, y in gps)),
                  (max(x for x, _y in gps), max(y for _x, y in gps))):
            if p not in out:
                out.append(p)
    return out


def _banner_texts(p: dict, place_name: Optional[Callable]) -> tuple[str, str]:
    line1 = ""
    if p.get("ts") is not None:
        try:
            d = storage.local_datetime(p["ts"])
            line1 = f"{voyage.day_label((d.year, d.month, d.day))} · {d:%H:%M}"
        except (OverflowError, OSError, ValueError):
            line1 = ""
    place = p.get("place") or ""
    if not place and place_name and voyage.has_gps(p):
        try:
            place = place_name(p["lat"], p["lon"]) or ""
        except Exception:
            place = ""
    line2 = " · ".join(x for x in (place, (p.get("caption") or "").strip()) if x)
    return line1, line2


def _cam_scale(a: tuple, b: tuple, size: tuple) -> float:
    """Taille de la fenêtre de caméra (1 = taille de la vidéo, MAP_K = toute la carte du jour) pour voir a et b."""
    w, h = size
    need = max(abs(a[0] - b[0]) / (w * 0.7), abs(a[1] - b[1]) / (h * 0.7))
    return min(MAP_K, max(1.0, need))


COMMENT_MAX_LINES = 4
COMMENT_EXTRA_S = 1.5        # temps ajouté à la lecture d'un commentaire (au moins la durée normale d'une photo)


def comment_seconds(text: str, photo_s: float) -> float:
    """Durée d'une photo commentée : la durée normale, ou le temps de lire le commentaire s'il est plus long."""
    words = len((text or "").split())
    if not words:
        return photo_s
    return max(photo_s, min(TEXT_MAX_S, words * TEXT_S_PER_WORD) + COMMENT_EXTRA_S)


def make_plan(days: list, opts: Optional[dict] = None, title: str = "",
              place_name: Optional[Callable] = None, exclude: Optional[Iterable] = None,
              intro: str = "", wiki: Optional[dict] = None, comments: Optional[dict] = None) -> Plan:
    """Plan de la vidéo. days : journées de voyage.build_days ; place_name(lat, lon) → nom de lieu (facultatif) ;
    exclude : identifiants (item_id) des photos décochées par l'utilisateur ; intro : texte de présentation d'un
    carnet, sur l'image de titre (4.1.1) ; wiki : contexte Wikipédia relu, avec son titre et son URL ;
    comments : {item_id: texte} — commentaire libre écrit en bas de la photo (5.0).
    Lève ValueError s'il n'y a aucune photo. Aucun réseau n'est utilisé ici."""
    excl = frozenset(exclude or ())
    o = normalize(opts)
    wiki = wiki if isinstance(wiki, dict) else {}
    context = " ".join(str(wiki.get("text") or "").split())
    context_title = str(wiki.get("title") or "").strip()
    context_url = str(wiki.get("url") or "").strip()
    max_zoom = o["map_zoom"] or None
    size = SIZES[o["size"]]
    f = o["fade_s"]
    with_map = o["mode"] == "carte"
    segs: list = []
    s = voyage.summary(days)
    stats = [x for x in (f"{s['days']} jour{'s' if s['days'] > 1 else ''}" if s["days"] else "",
                         f"{s['photos']} photo{'s' if s['photos'] > 1 else ''}", voyage.km_label(s["km"])) if x]
    cover = next((p for d in days for p in d["photos"] if not p.get("is_video")), None)
    intro = " ".join((intro or "").split())
    intro_s = min(TEXT_MAX_S, len(intro.split()) * TEXT_S_PER_WORD) if intro else 0.0
    context_s = min(TEXT_MAX_S, len(context.split()) * TEXT_S_PER_WORD) if context else 0.0
    # Les deux textes restent visibles ensemble : le temps de lecture est le plus long des deux.
    read_s = max(intro_s, context_s)
    segs.append(Segment("title", TITLE_S + read_s, 0.0, {"title": title or "Itinéraire",
                                                          "period": voyage.period_label(s),
                                                          "stats": " · ".join(stats), "cover": cover,
                                                          "intro": intro, "context": context,
                                                          "context_title": context_title, "context_url": context_url}))
    map_days = [(i, [(st["lat"], st["lon"]) for st in d["stops"]]) for i, d in enumerate(days) if d.get("stops")]
    if with_map and map_days:
        ov = [p for _i, p in map_days]
        segs.append(Segment("overview", OVERVIEW_S, f, {
            "days": map_days, "zoom": cartefixe.view([p for d in ov for p in d], size, size[0] / 1280,
                                                       max_zoom=max_zoom)[0]}))
    big = (int(size[0] * MAP_K), int(size[1] * MAP_K))
    scale = size[0] / 1280 * MAP_K
    for di, d in enumerate(days):
        groups = _groups(d, o["max_per_stop"], excl)
        if not any(g["photos"] for g in groups):
            continue
        text = (d.get("text") or "").strip()
        read_s = min(TEXT_MAX_S, len(text.split()) * TEXT_S_PER_WORD) if text else 0.0
        segs.append(Segment("daytitle", DAYTITLE_S + read_s, f, {
            "day": di, "head": f"Jour {d['n']}" if d.get("n") else "Sans date",
            "label": d["label"] if d.get("n") else "Photos sans date",
            "title": (d.get("title") or "").strip(), "text": text,
            "towns": _town_names(d, place_name), "km": voyage.km_label(d.get("km") or 0.0)}))
        pts = [(st["lat"], st["lon"]) for st in d.get("stops") or []]
        view_pts = _photo_map_points(d, pts)
        use_map = with_map and bool(pts)
        if use_map:
            z, x0, y0 = cartefixe.view(view_pts, big, scale, max_zoom=max_zoom)
            px = [(lambda w: (w[0] - x0, w[1] - y0))(tilelib.to_world(la, lo, z)) for la, lo in view_pts]
        visited: list = []
        cam_s = MAP_K
        prev_kind = "daytitle"
        for g in groups:
            if not g["photos"]:
                continue
            if use_map and g["stop"] is not None and (not visited or visited[-1] != g["stop"]):
                if not visited:
                    s_to = 1.0
                    segs.append(Segment("daymap", DAYMAP_S + HOLD_S, f, {
                        "day": di, "pts": pts, "view_pts": view_pts, "route_count": len(pts), "px": px,
                        "big": big, "zoom": z, "to": g["stop"], "s_from": MAP_K, "s_to": s_to}))
                else:
                    a, b = visited[-1], g["stop"]
                    s_to = _cam_scale(px[a], px[b], size)
                    segs.append(Segment("leg", LEG_S + HOLD_S, f if prev_kind == "photo" else 0.0, {
                        "day": di, "pts": pts, "view_pts": view_pts, "route_count": len(pts), "px": px,
                        "big": big, "zoom": z, "path": list(visited), "a": a, "b": b,
                        "s_from": cam_s, "s_to": s_to}))
                visited.append(g["stop"])
                cam_s = s_to
            for p in g["photos"]:
                l1, l2 = _banner_texts(p, place_name)
                comment = " ".join(str((comments or {}).get(item_id(p)) or "").split())
                segs.append(Segment("photo", comment_seconds(comment, o["photo_s"]), f, {
                    "item": p, "day": di, "line1": l1, "line2": l2, "vignette": use_map, "comment": comment}))
                prev_kind = "photo"
    if not any(sg.kind == "photo" for sg in segs):
        raise ValueError("Aucune photo à mettre dans la vidéo.")
    # 4.1.1 : l'image de titre annonce ce que la vidéo montre vraiment (photos décochées ou limitées par arrêt
    # exclues) : nombre de photos, journées, période, distance ; la photo de fond en fait partie
    shown = [sg.data["item"] for sg in segs if sg.kind == "photo"]
    used = sorted({sg.data["day"] for sg in segs if sg.kind == "photo"})
    s2 = voyage.summary([days[i] for i in used])
    stats = [x for x in (f"{s2['days']} jour{'s' if s2['days'] > 1 else ''}" if s2["days"] else "",
                         f"{len(shown)} photo{'s' if len(shown) > 1 else ''}", voyage.km_label(s2["km"])) if x]
    segs[0].data.update(period=voyage.period_label(s2), stats=" · ".join(stats),
                        cover=next((p for p in shown if not p.get("is_video")), None))
    ov_seg = next((sg for sg in segs if sg.kind == "overview"), None)
    if ov_seg is not None:
        segs.append(Segment("route", ROUTE_S, f, dict(ov_seg.data)))
    segs.append(Segment("end", END_S, f, {}))
    return Plan(o, segs, title, days)


def coverage(plan: Plan, tile_dir: str) -> tuple[int, int]:
    """(tuiles en cache, tuiles absentes) des cartes de la vidéo, sans lire d'image ; (0, 0) sans carte."""
    if plan.opts["mode"] != "carte":
        return 0, 0
    size = plan.size
    used = missing = 0
    ov = next((s for s in plan.segments if s.kind == "overview"), None)
    if ov is not None:
        u, m = cartefixe.coverage([p for _i, p in ov.data["days"]], tile_dir, size, size[0] / 1280,
                                  ov.data.get("zoom"), upscale=True)
        used, missing = used + u, missing + m
    big = (int(size[0] * MAP_K), int(size[1] * MAP_K))
    for _i, pts, z in plan._map_days():
        u, m = cartefixe.coverage([pts], tile_dir, big, size[0] / 1280 * MAP_K, z, upscale=True)
        used, missing = used + u, missing + m
    return used, missing


def required_tiles(plan: Plan) -> list[tuple[int, int, int]]:
    """Clés des tuiles que le rendu de ``plan`` lira, dédoublonnées et triées.

    Le calcul reprend les cadrages de la vue d'ensemble et de chaque journée ; aucune tuile n'est lue
    ni téléchargée ici. Cela permet de précharger exactement ce dont la vidéo aura besoin.
    """
    if plan.opts["mode"] != "carte":
        return []
    keys = set()
    size = plan.size
    ov = next((s for s in plan.segments if s.kind == "overview"), None)
    if ov is not None:
        days = [p for _i, p in ov.data["days"]]
        keys.update(cartefixe.tile_keys(days, size, size[0] / 1280, ov.data.get("zoom")))
    big = (int(size[0] * MAP_K), int(size[1] * MAP_K))
    scale = size[0] / 1280 * MAP_K
    for _i, pts, z in plan._map_days():
        keys.update(cartefixe.tile_keys([pts], big, scale, z))
    return sorted(keys)


def tiles_to_download(plan: Plan, tile_dir: str) -> list[tuple[int, int, int]]:
    """Tuiles exactes à télécharger, en réutilisant d'abord celles d'``upscale``.

    Une tuile est inutile si elle est déjà en cache ou si un ancêtre dans la limite
    ``UPSCALE_DOWN`` peut la fournir au rendu. Cela évite de télécharger des tuiles dont le fond
    sera de toute façon disponible, parfois agrandi.
    """
    out = []
    for z, x, y in required_tiles(plan):
        if os.path.isfile(tilelib.tile_path(tile_dir, z, x, y)):
            continue
        if cartefixe._ancestor(tile_dir, z, x, y) is not None:
            continue
        out.append((z, x, y))
    return out


# -- composition des images -----------------------------------------------------------------------------
class Renderer:
    """Compose l'image de n'importe quel instant de la vidéo (frame(t)). Les ressources (photos, cartes) sont
    préparées à la demande, en avance par deux fils, et libérées après usage."""

    def __init__(self, plan: Plan, tile_dir: str = "", loader: Optional[Callable] = None,
                 ffmpeg: Optional[str] = None):
        if Image is None:
            raise RuntimeError("Pillow est nécessaire pour l'export vidéo.")
        self.plan = plan
        self.W, self.H = plan.size
        self.o = plan.opts
        self.tile_dir = tile_dir
        self.loader = loader or default_loader
        self.ffmpeg = ffmpeg
        self.u = self.W / 1280                    # échelle des tracés et des textes (1 en 720p, 1,5 en 1080p)
        self.unreadable: list = []
        self.tiles_used = 0
        self.tiles_missing = 0
        self._res: dict = {}                      # clé → Future
        self._last = {}                           # clé → dernière séquence qui s'en sert
        self._map_segment = {}                    # jour → première séquence de carte du jour
        self._vignette_base = {}                  # jour → fond de vignette mis en cache
        for i, s in enumerate(plan.segments):
            self._last[self._key(i)] = i
            if s.kind in ("daymap", "leg"):
                self._map_segment.setdefault(s.data["day"], i)
        # La carte du jour sert aussi aux vignettes des photos : la conserver jusqu'à la dernière photo du jour.
        for i, s in enumerate(plan.segments):
            if s.kind == "photo" and s.data.get("vignette") and s.data["day"] in self._map_segment:
                self._last[("day", s.data["day"])] = i
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="iphotor-video")
        self._attrib = None

    def close(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=True)
        self._res.clear()
        self._vignette_base.clear()

    # ressources ---------------------------------------------------------------------------------------
    def _key(self, i: int):
        s = self.plan.segments[i]
        if s.kind in ("daymap", "leg"):
            return ("day", s.data["day"])
        if s.kind in ("overview", "route"):
            return ("overview",)
        return ("seg", i)

    def _prepare(self, i: int):
        s = self.plan.segments[i]
        k = s.kind
        if k == "photo":
            return self._prep_photo(s.data)
        if k in ("daymap", "leg"):
            points = s.data.get("view_pts", s.data["pts"])
            return self._prep_map([points], s.data["big"], self.u * MAP_K, s.data.get("zoom"))
        if k in ("overview", "route"):
            return self._prep_map([p for _i, p in s.data["days"]], (self.W, self.H), self.u, s.data.get("zoom"))
        if k == "title":
            return self._card_title(s.data)
        if k == "daytitle":
            return self._card_day(s.data)
        if k == "end":
            return self._card_end()
        return None

    def _get(self, i: int):
        key = self._key(i)
        with self._lock:
            fut = self._res.get(key)
            if fut is None:
                fut = self._res[key] = self._pool.submit(self._prepare, i)
        return fut.result()

    def prefetch(self, i: int) -> None:
        """Prépare en avance les deux séquences suivantes (pas l'image de fin : son attribution dépend des
        cartes réellement composées avant elle)."""
        for j in (i + 1, i + 2):
            if j < len(self.plan.segments) and self.plan.segments[j].kind != "end":
                key = self._key(j)
                with self._lock:
                    if key not in self._res:
                        self._res[key] = self._pool.submit(self._prepare, j)

    def release_before(self, i: int) -> None:
        """Libère les ressources dont la dernière séquence est antérieure à i."""
        with self._lock:
            for key in [k for k in self._res if self._last.get(k, -1) < i]:
                self._res.pop(key, None)

    def _prep_map(self, days_pts: list, size: tuple, scale: float, zoom: Optional[int] = None):
        r = cartefixe.render(days_pts, self.tile_dir, size, muted=True, scale=scale, route=False, attribution=False,
                             zoom=zoom, upscale=True)
        if r is None:
            return None
        with self._lock:
            self.tiles_used += r["tiles"]
            self.tiles_missing += r["missing"]
        z, (x0, y0) = r["zoom"], r["origin"]
        px = [[(lambda w: (w[0] - x0, w[1] - y0))(tilelib.to_world(la, lo, z)) for la, lo in d] for d in days_pts]
        return {"img": r["image"], "px": px, "tiles": r["tiles"], "zoom": z, "origin": (x0, y0)}

    def _prep_photo(self, data: dict):
        p = data["item"]
        k = 1 + KB_ZOOM if self.o["kenburns"] else 1.0
        bw, bh = int(self.W * k), int(self.H * k)
        img = None
        try:
            if p.get("is_video") and self.ffmpeg and (p.get("video_path") or p.get("path")):
                img = video_frame(self.ffmpeg, p.get("video_path") or p.get("path"), bw, bh)
            if img is None and not p.get("is_video"):
                img = self.loader(p, bw, bh)
            if img is None and p.get("thumb"):
                img = default_loader({"path": p["thumb"]}, bw, bh)
        except Exception:
            img = None
        if img is None:
            with self._lock:
                self.unreadable.append(p.get("label") or os.path.basename(p.get("path") or "") or "?")
            img = self._card_unreadable(p)
        elif p.get("is_video"):
            img = img.copy()
            self._play_badge(img)
        banner = self._banner(data["line1"], data["line2"]) if self.o["banner"] else None
        banner = self._with_comment(banner, data.get("comment") or "")
        static = None
        if not self.o["kenburns"]:
            static = self._compose_photo(img, 1.0, banner)
        return {"img": img, "banner": banner, "static": static}

    # cartons ------------------------------------------------------------------------------------------
    def _canvas(self):
        return Image.new("RGB", (self.W, self.H), BG)

    def _center(self, draw, y: int, text: str, f, fill) -> None:
        text = _fit_text(draw, text, f, int(self.W * 0.9))
        draw.text(((self.W - _text_w(draw, text, f)) / 2, y), text, font=f, fill=fill)

    def _card_title(self, d: dict):
        img = self._canvas()
        cover = d.get("cover")
        if cover is not None:
            try:
                ph = self.loader(cover, self.W * 2, self.H * 2)
            except Exception:
                ph = None
            if ph is not None:
                ph = ImageOps.fit(ph, (self.W, self.H), Image.LANCZOS)
                img = Image.blend(ph, img, 0.68)
        draw = ImageDraw.Draw(img)
        H, W = self.H, self.W
        intro = d.get("intro") or ""
        context = d.get("context") or ""
        ft = font(int(H * 0.030))
        lh = int(H * 0.045)
        context_ft = font(int(H * 0.027))
        context_lines = _wrap(draw, context, context_ft, int(W * 0.78), 3) if context else []
        # Avec un contexte Wikipédia, la place est plus limitée : quatre lignes de présentation suffisent.
        lines = _wrap(draw, intro, ft, int(W * 0.7), 4 if context_lines else TEXT_MAX_LINES) if intro else []
        if context_lines:
            # Le contexte remplace la période redondante ; titre, source, chiffres et présentation restent lisibles.
            y = H * 0.27
            self._center(draw, int(y), d["title"], font(int(H * 0.075), "Bold"), TEXT)
            yy = y + H * 0.14
            context_lh = int(H * 0.038)
            for ln in context_lines:
                self._center(draw, int(yy), ln, context_ft, TEXT)
                yy += context_lh
            source = "Source : Wikipédia"
            if d.get("context_title"):
                source += " — " + str(d["context_title"]) + " (extrait raccourci)"
            if d.get("context_url"):
                source += " · " + str(d["context_url"])
            self._center(draw, int(yy + H * 0.012), source, font(int(H * 0.020)), MUTED)
            yy += H * 0.075
            if d.get("stats"):
                self._center(draw, int(yy), d["stats"], font(int(H * 0.028)), MUTED)
                yy += H * 0.07
            else:
                yy += H * 0.02
            for ln in lines:
                draw.text(((W - _text_w(draw, ln, ft)) / 2, yy), ln, font=ft, fill=TEXT)
                yy += lh
            return {"static": img}
        # sans texte de présentation : mise en page d'origine ; avec : le bloc remonte de la moitié du texte
        y = H * 0.36 - (len(lines) * lh + H * 0.04) / 2 if lines else H * 0.36
        self._center(draw, int(y), d["title"], font(int(H * 0.075), "Bold"), TEXT)
        self._center(draw, int(y + H * 0.14), d["period"], font(int(H * 0.036), "Medium"), TEXT)
        yy = y + H * 0.21
        if d.get("stats"):
            self._center(draw, int(yy), d["stats"], font(int(H * 0.028)), MUTED)
            yy += H * 0.08
        else:
            yy += H * 0.02
        for ln in lines:
            draw.text(((W - _text_w(draw, ln, ft)) / 2, yy), ln, font=ft, fill=TEXT)
            yy += lh
        return {"static": img}

    def _card_day(self, d: dict):
        """Intertitre : « Jour 3 », la date, les villes et la distance ; avec un carnet, son titre de journée (en
        grand, « Jour 3 · date » dessous) et son texte (quelques lignes)."""
        img = self._canvas()
        draw = ImageDraw.Draw(img)
        H, W = self.H, self.W
        color = DAY_COLORS[d["day"] % len(DAY_COLORS)]
        title, text = d.get("title") or "", d.get("text") or ""
        ft = font(int(H * 0.030))
        lines = _wrap(draw, text, ft, int(W * 0.7), TEXT_MAX_LINES) if text else []
        lh = int(H * 0.045)
        y = H * 0.34 - (len(lines) * lh) / 2 if lines else H * 0.34
        if title:
            self._center(draw, int(y), title, font(int(H * 0.06), "Bold"), TEXT)
            head2 = f"{d['head']} · {d['label']}"
        else:
            self._center(draw, int(y), d["head"], font(int(H * 0.065), "Bold"), TEXT)
            head2 = d["label"]
        lw = int(W * 0.06)
        yb = y + H * 0.11
        draw.rounded_rectangle([(W - lw) / 2, yb, (W + lw) / 2, yb + max(4, int(5 * self.u))], radius=3, fill=color)
        self._center(draw, int(yb + H * 0.04), head2, font(int(H * 0.04 if not title else H * 0.034), "Medium"),
                     TEXT)
        sub = " — ".join(x for x in (d.get("towns"), d.get("km")) if x)
        yy = yb + H * 0.12
        if sub:
            self._center(draw, int(yy), sub, font(int(H * 0.027)), MUTED)
            yy += H * 0.07
        else:
            yy += H * 0.02
        for ln in lines:
            draw.text(((W - _text_w(draw, ln, ft)) / 2, yy), ln, font=ft, fill=TEXT)
            yy += lh
        return {"static": img}

    def _card_end(self):
        img = self._canvas()
        draw = ImageDraw.Draw(img)
        H = self.H
        self._center(draw, int(H * 0.44), "Réalisé avec iphotor", font(int(H * 0.045), "SemiBold"), TEXT)
        # l'attribution dépend des cartes déjà composées : l'image de fin est préparée en dernier
        if self.tiles_used:
            self._center(draw, int(H * 0.53), "Fond de carte " + tilelib.ATTRIBUTION + " (licence ODbL)",
                         font(int(H * 0.026)), MUTED)
        return {"static": img}

    def _card_unreadable(self, p: dict):
        img = Image.new("RGB", (self.W, self.H), (34, 37, 43))
        draw = ImageDraw.Draw(img)
        self._center(draw, int(self.H * 0.44), "Photo illisible", font(int(self.H * 0.045), "SemiBold"), TEXT)
        name = p.get("label") or os.path.basename(p.get("path") or "")
        if name:
            self._center(draw, int(self.H * 0.52), name, font(int(self.H * 0.027)), MUTED)
        return img

    def _play_badge(self, img) -> None:
        draw = ImageDraw.Draw(img, "RGBA")
        r = int(min(img.size) * 0.09)
        cx, cy = img.width / 2, img.height / 2
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0, 140), outline=(255, 255, 255, 220),
                     width=max(2, r // 14))
        t = r * 0.45
        draw.polygon([(cx - t * 0.7, cy - t), (cx - t * 0.7, cy + t), (cx + t, cy)], fill=(255, 255, 255, 235))

    def _banner(self, line1: str, line2: str):
        if not (line1 or line2):
            return None
        W, H = self.W, self.H
        bh = int(H * 0.16)
        band = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
        grad = Image.linear_gradient("L").resize((1, bh)).point(lambda v: int(v * 0.72))
        band.putalpha(grad.resize((W, bh)))
        draw = ImageDraw.Draw(band)
        x = int(W * 0.04)
        f1, f2 = font(int(H * 0.030), "SemiBold"), font(int(H * 0.024))
        y2 = bh - int(H * 0.035) - (f2.size if hasattr(f2, "size") else 12)
        y1 = y2 - int(H * 0.042) if line2 else y2
        if line1:
            draw.text((x, y1), _fit_text(draw, line1, f1, int(W * 0.92)), font=f1, fill=TEXT + (255,))
        if line2:
            draw.text((x, y2), _fit_text(draw, line2, f2, int(W * 0.92)), font=f2, fill=MUTED + (255,))
        return band

    def _with_comment(self, banner, text: str):
        """5.0 : commentaire de l'utilisateur, en bas de la photo, au-dessus du bandeau (date, lieu) ; texte
        blanc sur un cadre sombre centré, au plus COMMENT_MAX_LINES lignes. Renvoie la couche du bas (le
        commentaire et le bandeau), que la vignette de carte laisse libre."""
        if not text:
            return banner
        W, H = self.W, self.H
        f = font(int(H * 0.036))
        tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        lines = _wrap(tmp, text, f, int(W * 0.78), COMMENT_MAX_LINES)
        if not lines:
            return banner
        lh = int(H * 0.036 * 1.32)
        pad_x, pad_y = int(H * 0.028), int(H * 0.018)
        tw = max(_text_w(tmp, ln, f) for ln in lines)
        bw, bh = tw + 2 * pad_x, len(lines) * lh + 2 * pad_y
        gap = int(H * 0.02)
        below = banner.height if banner is not None else int(H * 0.04)
        layer = Image.new("RGBA", (W, bh + gap + below), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        x0 = (W - bw) // 2
        draw.rounded_rectangle([x0, 0, x0 + bw, bh], radius=int(H * 0.014), fill=(12, 14, 18, 178))
        for i, ln in enumerate(lines):
            w = _text_w(draw, ln, f)
            draw.text(((W - w) // 2, pad_y + i * lh), ln, font=f, fill=TEXT + (255,))
        if banner is not None:
            layer.paste(banner, (0, layer.height - banner.height), banner)
        return layer

    def _attribution(self):
        if self._attrib is None:
            f = font(max(11, int(13 * self.u)))
            tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            b = tmp.textbbox((0, 0), tilelib.ATTRIBUTION, font=f)
            m = int(6 * self.u)
            box = Image.new("RGBA", (b[2] - b[0] + 3 * m, b[3] - b[1] + 3 * m), (255, 255, 255, 205))
            ImageDraw.Draw(box).text((1.5 * m, m - b[1] + m // 2), tilelib.ATTRIBUTION, font=f, fill=(60, 66, 80, 255))
            self._attrib = box
        return self._attrib

    # images -------------------------------------------------------------------------------------------
    def _photo_vignette(self, data: dict):
        """Vignette du parcours du jour pour une photo, préparée sur le fil de rendu principal.

        La ressource de carte est partagée avec les séquences ``daymap``/``leg`` : aucune tuile
        supplémentaire n'est lue pour la vignette. Le repère utilise les coordonnées GPS réelles
        de la photo, pas la position moyenne de son arrêt.
        """
        day = data["day"]
        i = self._map_segment.get(day)
        if i is None:
            return None
        if day not in self._vignette_base:
            res = self._get(i)
            if res is None:
                return None
            route_count = self.plan.segments[i].data.get("route_count")
            self._vignette_base[day] = self._vignette_base_for(res, day, route_count)
        return self._make_vignette(self._vignette_base[day], data["item"])

    def _vignette_base_for(self, res: dict, day: int, route_count: Optional[int] = None) -> dict:
        """Fond de vignette mis en cache : carte redimensionnée et parcours du jour."""
        bw, bh = res["img"].size
        tw = max(160, int(self.W * 0.22))
        th = max(1, int(round(tw * self.H / self.W)))
        thumb = res["img"].resize((tw, th), Image.LANCZOS).convert("RGBA")
        route = res["px"][0]
        if route_count is not None:
            route = route[:route_count]
        points = [(p[0] * tw / bw, p[1] * th / bh) for p in route]
        draw = ImageDraw.Draw(thumb, "RGBA")
        color = DAY_COLORS[day % len(DAY_COLORS)]
        lw = max(2, int(round(2 * self.u)))
        if len(points) > 1:
            draw.line(points, fill=color, width=lw, joint="curve")
        r = max(3, int(round(4 * self.u)))
        for x, y in points:
            draw.ellipse([x - r, y - r, x + r, y + r], fill=color, outline="white", width=max(1, lw // 2))
        return {"img": thumb, "zoom": res["zoom"], "origin": res["origin"],
                "bw": bw, "bh": bh, "tiles": res["tiles"]}

    def _make_vignette(self, base: dict, item: dict):
        thumb = base["img"].copy()
        tw, th = thumb.size
        draw = ImageDraw.Draw(thumb, "RGBA")
        if voyage.has_gps(item):
            z, (x0, y0) = base["zoom"], base["origin"]
            wx, wy = tilelib.to_world(item["lat"], item["lon"], z)
            x, y = (wx - x0) * tw / base["bw"], (wy - y0) * th / base["bh"]
            # Le cadrage inclut les limites GPS des photos ; ne jamais déplacer un repère hors cadre.
            if 0 <= x <= tw and 0 <= y <= th:
                rr = max(4, int(round(6 * self.u)))
                draw.ellipse([x - rr - 2, y - rr - 2, x + rr + 2, y + rr + 2], fill=(32, 38, 49, 230))
                draw.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, 255))
                r2 = max(2, rr // 2)
                draw.ellipse([x - r2, y - r2, x + r2, y + r2], fill=(217, 83, 79, 255))
        if base["tiles"]:
            # Attribution OpenStreetMap au-dessus du repère pour rester lisible.
            m = max(2, int(round(2 * self.u)))
            f = font(max(8, int(9 * self.u)))
            text = _fit_text(draw, tilelib.ATTRIBUTION, f, tw - 2 * m)
            box = draw.textbbox((0, 0), text, font=f)
            bh_ = box[3] - box[1]
            draw.rectangle([0, th - bh_ - 2 * m, tw, th], fill=(255, 255, 255, 215))
            draw.text((m, th - bh_ - m - box[1]), text, font=f, fill=(60, 66, 80, 255))
        draw.rectangle([0, 0, tw - 1, th - 1], outline=(255, 255, 255, 235), width=max(1, int(self.u)))
        return thumb

    def _paste_vignette(self, canvas, vignette, banner) -> None:
        margin = max(4, int(round(self.W * 0.02)))
        x = canvas.width - vignette.width - margin
        bottom = canvas.height - margin - (banner.height if banner is not None else 0)
        canvas.paste(vignette, (x, bottom - vignette.height), vignette)

    def _with_vignette(self, canvas, vignette, banner):
        out = canvas.copy()
        self._paste_vignette(out, vignette, banner)
        return out

    def _compose_photo(self, img, zoom: float, banner, vignette=None):
        """Photo entière sur fond uni sombre ; zoom ∈ [1, 1 + KB_ZOOM] (img préparée à 1 + KB_ZOOM)."""
        canvas = self._canvas()
        k = 1 + KB_ZOOM if self.o["kenburns"] else 1.0
        f = zoom / k
        w, h = max(1, int(img.width * f)), max(1, int(img.height * f))
        im = img if (w, h) == img.size else img.resize((w, h), Image.BILINEAR)
        canvas.paste(im, ((self.W - w) // 2, (self.H - h) // 2))
        if banner is not None:
            canvas.paste(banner, (0, self.H - banner.height), banner)
        if vignette is not None:
            self._paste_vignette(canvas, vignette, banner)
        return canvas

    def _draw_route(self, draw, pts: list, upto: int, partial: Optional[tuple], color: str, cur: Optional[tuple]):
        """Tracé de la journée (coordonnées de l'image) : arrêts 0..upto reliés, puis un bout partiel."""
        lw = max(3, int(round(4 * self.u)))
        r = max(5, int(round(7 * self.u)))
        line = list(pts[:upto + 1])
        if partial is not None:
            line.append(partial)
        if len(line) > 1:
            draw.line(line, fill=color, width=lw, joint="curve")
        for p in pts[:upto + 1]:
            draw.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color, outline="white", width=max(2, lw // 2))
        if cur is not None:      # repère de l'arrêt en cours : anneaux blancs cernés de foncé (visibles sur tout fond)
            for rr, wd in ((int(16 * self.u), max(2, int(2 * self.u))), (int(9 * self.u), max(3, int(3 * self.u)))):
                draw.ellipse([cur[0] - rr - 1, cur[1] - rr - 1, cur[0] + rr + 1, cur[1] + rr + 1],
                             outline=(32, 38, 49), width=wd + 2)
                draw.ellipse([cur[0] - rr, cur[1] - rr, cur[0] + rr, cur[1] + rr], outline=(255, 255, 255), width=wd)

    def _map_frame(self, s: Segment, res, t: float):
        d = s.data
        if res is None:
            return self._canvas()
        base = res["img"]
        px = [tuple(p) for p in res["px"][0]]
        px = px[:d.get("route_count", len(px))]       # les points de cadrage des photos ne sont pas des arrêts
        bw, bh = base.size
        if s.kind == "daymap":
            u = _ease(t / DAYMAP_S)
            target = px[d["to"]]
            center = ((bw / 2) + (target[0] - bw / 2) * u, (bh / 2) + (target[1] - bh / 2) * u)
            sc = d["s_from"] + (d["s_to"] - d["s_from"]) * u
            upto_pts, partial, cur = [px[d["to"]]], None, px[d["to"]]
        else:
            u = _ease(t / LEG_S)
            a, b = px[d["a"]], px[d["b"]]
            pos = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            center = pos
            sc = d["s_from"] + (d["s_to"] - d["s_from"]) * u
            upto_pts = [px[i] for i in d["path"]]
            partial, cur = (pos if u < 1 else None), (pos if u < 1 else b)
            if u >= 1:
                upto_pts = upto_pts + [b]
        ww, wh = self.W * sc, self.H * sc
        ww, wh = min(ww, bw), min(wh, bh)
        x0 = min(max(0.0, center[0] - ww / 2), bw - ww)
        y0 = min(max(0.0, center[1] - wh / 2), bh - wh)
        frame = base.resize((self.W, self.H), Image.BILINEAR, box=(x0, y0, x0 + ww, y0 + wh))
        k = self.W / ww

        def tr(p):
            return ((p[0] - x0) * k, (p[1] - y0) * k)
        draw = ImageDraw.Draw(frame, "RGBA")
        color = DAY_COLORS[d["day"] % len(DAY_COLORS)]
        self._draw_route(draw, [tr(p) for p in upto_pts], len(upto_pts) - 1,
                         tr(partial) if partial is not None else None, color, tr(cur) if cur else None)
        if res["tiles"]:
            a = self._attribution()
            frame.paste(a, (self.W - a.width, self.H - a.height), a)
        return frame

    def _overview_frame(self, s: Segment, res, t: float):
        if res is None:
            return self._canvas()
        frame = res["img"].copy()
        draw = ImageDraw.Draw(frame, "RGBA")
        days = s.data["days"]
        # longueur totale du tracé (journées + liaisons), dessinée progressivement
        legs = []
        prev_end = None
        for (di, _p), pts in zip(days, res["px"]):
            pts = [tuple(p) for p in pts]
            if prev_end is not None:
                legs.append(("dash", prev_end, pts[0], None))
            for a, b in zip(pts, pts[1:]):
                legs.append(("line", a, b, DAY_COLORS[di % len(DAY_COLORS)]))
            legs.append(("dot", pts[0], None, DAY_COLORS[di % len(DAY_COLORS)]))
            prev_end = pts[-1]
        total = sum(math.dist(a, b) for kind, a, b, _c in legs if kind != "dot") or 1.0
        final = s.kind == "route"                  # 4.1.1 : parcours complet d'emblée, sans les points des arrêts
        reach = total if final else total * _ease(t / OVERVIEW_DRAW_S)
        lw = max(3, int(round(4 * self.u)))
        r = max(5, int(round(6 * self.u)))
        done = 0.0
        for kind, a, b, color in legs:
            if kind == "dot":
                if not final and done <= reach + 1e-6:
                    draw.ellipse([a[0] - r, a[1] - r, a[0] + r, a[1] + r], fill=color, outline="white", width=2)
                continue
            seg = math.dist(a, b)
            if done >= reach:
                break
            frac = min(1.0, (reach - done) / seg) if seg else 1.0
            end = (a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac)
            if kind == "dash":
                cartefixe._dashed(draw, a, end, (200, 205, 215, 200), max(1, lw // 2), int(10 * self.u))
            else:
                draw.line([a, end], fill=color, width=lw)
                if final:
                    rr = lw / 2                        # jointure arrondie, pas de point d'arrêt
                    draw.ellipse([end[0] - rr, end[1] - rr, end[0] + rr, end[1] + rr], fill=color)
                elif frac >= 1:
                    draw.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=color, outline="white", width=2)
            done += seg
        if res["tiles"]:
            at = self._attribution()
            frame.paste(at, (self.W - at.width, self.H - at.height), at)
        return frame

    def segment_frame(self, i: int, t: float):
        """Image de la séquence i, t secondes après son début."""
        s = self.plan.segments[i]
        res = self._get(i)
        if s.kind == "photo":
            if "vignette" not in res:
                res["vignette"] = self._photo_vignette(s.data) if s.data.get("vignette") else None
            vignette = res["vignette"]
            if res["static"] is not None:
                if vignette is None:
                    return res["static"]
                if "static_vignette" not in res:
                    res["static_vignette"] = self._with_vignette(res["static"], vignette, res["banner"])
                return res["static_vignette"]
            z = 1 + KB_ZOOM * min(1.0, max(0.0, t / s.dur))
            return self._compose_photo(res["img"], z, res["banner"], vignette)
        if s.kind in ("daymap", "leg"):
            return self._map_frame(s, res, t)
        if s.kind in ("overview", "route"):
            return self._overview_frame(s, res, t)
        return res["static"]

    def index_at(self, t: float, hint: int = 0) -> int:
        """Séquence en cours à l'instant t (la dernière commencée)."""
        segs = self.plan.segments
        i = min(max(0, hint), len(segs) - 1)
        while i > 0 and segs[i].start > t:
            i -= 1
        while i + 1 < len(segs) and segs[i + 1].start <= t:
            i += 1
        return i

    def frame(self, t: float, hint: int = 0):
        """Image de l'instant t de la vidéo (fondu enchaîné compris)."""
        segs = self.plan.segments
        i = self.index_at(t, hint)
        cur = self.segment_frame(i, t - segs[i].start)
        # fondu : la séquence i a commencé pendant la fin de la précédente
        if i > 0 and segs[i].fade > 0 and t - segs[i].start < segs[i].fade:
            prev = self.segment_frame(i - 1, t - segs[i - 1].start)
            a = (t - segs[i].start) / segs[i].fade
            return Image.blend(prev, cur, max(0.0, min(1.0, a)))
        return cur


# -- fabrication ----------------------------------------------------------------------------------------
class Cancelled(Exception):
    pass


def _ffmpeg_cmd(ffmpeg: str, plan: Plan, out: str) -> list:
    W, H = plan.size
    music = plan.opts["music"]
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(plan.fps), "-i", "-"]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]          # musique trop courte : répétée (Q6)
    cmd += ["-map", "0:v"]
    if music:
        st = max(0.0, plan.duration - MUSIC_FADE_S)
        cmd += ["-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-af", f"afade=t=out:st={st:.2f}:d={MUSIC_FADE_S}"]
    threads = max(1, min(ENCODER_THREADS, os.cpu_count() or ENCODER_THREADS))
    cmd += ["-t", f"{plan.duration:.3f}", "-c:v", "libx264", "-threads", str(threads), "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", "-f", "mp4", out]
    return cmd


def render_video(plan: Plan, dest: str, *, tile_dir: str = "", loader: Optional[Callable] = None,
                 ffmpeg: Optional[str] = None, check_dest: Optional[Callable] = None,
                 progress: Optional[Callable] = None, cancel: Optional[threading.Event] = None) -> dict:
    """Fabrique la vidéo dans dest (.mp4). progress(fait, total, libellé) ; cancel : Event (arrêt).
    Renvoie {"path", "duration", "frames", "bytes", "photos", "unreadable", "tiles", "missing", "elapsed"}.
    Lève Cancelled (arrêt), RuntimeError (ffmpeg absent ou en échec), PermissionError (check_dest)."""
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("ffmpeg est introuvable. " + install_hint())
    dest = os.path.abspath(dest)
    partial = dest + ".partiel"
    if check_dest is not None:
        check_dest(dest)
        check_dest(partial)
    if not os.path.isdir(os.path.dirname(dest)):
        raise RuntimeError(f"Dossier introuvable : {os.path.dirname(dest)}")
    if plan.opts["music"] and not os.path.isfile(plan.opts["music"]):
        raise RuntimeError(f"Fichier de musique introuvable : {plan.opts['music']}")
    t0 = time.monotonic()
    rnd = Renderer(plan, tile_dir, loader, ffmpeg)
    errlog: collections.deque = collections.deque(maxlen=40)
    proc = subprocess.Popen(_ffmpeg_cmd(ffmpeg, plan, partial), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, **_NOWIN)

    def read_err():
        for line in iter(proc.stderr.readline, b""):
            errlog.append(line.decode("utf-8", "replace").rstrip())
    reader = threading.Thread(target=read_err, daemon=True)
    reader.start()
    ok = False
    try:
        si = 0
        total = plan.frames
        for f in range(total):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            t = f / plan.fps
            nsi = rnd.index_at(t, si)
            if nsi != si:
                si = nsi
                rnd.release_before(si - 1)           # la séquence précédente sert encore au fondu
            rnd.prefetch(si)
            img = rnd.frame(t, si)
            if img.mode != "RGB":
                img = img.convert("RGB")
            try:
                proc.stdin.write(img.tobytes())
            except (BrokenPipeError, OSError):
                break
            if progress is not None and (f % 5 == 0 or f == total - 1):
                progress(f + 1, total, _label(plan, si))
        try:
            proc.stdin.close()
        except OSError:
            pass
        code = proc.wait()
        reader.join(timeout=5)
        if code != 0:
            tail = "\n".join(list(errlog)[-12:])
            raise RuntimeError(f"ffmpeg a échoué (code {code}).\n{tail}")
        os.replace(partial, dest)
        ok = True
        return {"path": dest, "duration": plan.duration, "frames": total, "bytes": os.path.getsize(dest),
                "photos": plan.photos, "unreadable": list(rnd.unreadable), "tiles": rnd.tiles_used,
                "missing": rnd.tiles_missing, "elapsed": time.monotonic() - t0}
    finally:
        rnd.close()
        if not ok and proc.poll() is None:
            try:
                proc.stdin.close()
            except OSError:
                pass
            proc.kill()
            proc.wait()
        reader.join(timeout=5)
        try:
            proc.stderr.close()
        except OSError:
            pass
        if not ok:
            if os.path.isfile(partial):         # seulement le fichier partiel créé ici
                os.remove(partial)


def _label(plan: Plan, i: int) -> str:
    s = plan.segments[i]
    names = {"title": "Titre", "overview": "Vue d'ensemble", "route": "Parcours complet", "end": "Image de fin"}
    if s.kind in names:
        return names[s.kind]
    d = plan.days[s.data["day"]]
    head = f"Jour {d['n']}" if d.get("n") else "Sans date"
    if s.kind in ("daymap", "leg"):
        return f"{head} — carte"
    if s.kind == "photo":
        same = [k for k, x in enumerate(plan.segments) if x.kind == "photo" and x.data["day"] == s.data["day"]]
        return f"{head} — photo {same.index(i) + 1} / {len(same)}"
    return head
