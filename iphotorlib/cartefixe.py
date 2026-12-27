"""Carte figée (V4) pour les documents : image composée à partir des tuiles OpenStreetMap DÉJÀ EN
CACHE, sans aucun téléchargement. Une zone jamais affichée dans la carte d'iphotor apparaît en fond
uni ; l'image l'indique (renvoyé dans `missing`). Tracé par journée, arrêts, départ et arrivée.
L'attribution « © les contributeurs d'OpenStreetMap » est inscrite sur l'image quand des tuiles sont
utilisées (licence ODbL).
"""

from __future__ import annotations

import math
import os
from typing import Optional

from . import tiles as tilelib

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
except ImportError:  # pragma: no cover
    Image = None  # type: ignore

DAY_COLORS = ["#3672CF", "#D9534F", "#2E9E6A", "#E08A1E", "#8E5BC9", "#1C9AAE", "#C2477D", "#6B7A2A"]
BG = (233, 236, 240)
MAX_Z = 16
UPSCALE_DOWN = 4       # 4.1.1 : tuile absente → la partie d'une tuile d'un niveau moins détaillé (au plus 4), agrandie


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # Pillow < 10.1
        return ImageFont.load_default()


def render(days: list, tile_dir: str, size: tuple = (1600, 1000), muted: bool = True,
           scale: float = 1.0, route: bool = True, attribution: bool = True,
           zoom: Optional[int] = None, upscale: bool = False) -> Optional[dict]:
    """days : [[(lat, lon), …] par journée, dans l'ordre]. Renvoie {"image": PIL.Image, "zoom", "origin",
    "tiles", "missing"} ou None s'il n'y a aucun point. Lit seulement des fichiers du cache des tuiles.
    4.1 (vidéo) : route=False donne le fond seul (le tracé est dessiné ensuite, pas à pas), attribution=False
    laisse l'appelant inscrire l'attribution ; « origin » (x0, y0) permet de placer un point :
    tilelib.to_world(lat, lon, zoom) − origin ; zoom impose le niveau (sinon : le cadrage de view()).
    4.1.1 : upscale=True remplace une tuile absente du cache par l'agrandissement de la partie correspondante
    d'une tuile moins détaillée qui s'y trouve (« upscaled » : leur nombre) ; le cadrage reste détaillé."""
    if Image is None:
        return None
    pts = [p for d in days for p in d]
    if not pts:
        return None
    w, h = size
    z, x0, y0 = view(pts, size, scale, zoom)
    img = Image.new("RGB", (w, h), BG)
    used = missing = upscaled = 0
    for px_, py_, tx, ty, path in _tiles_xy(tile_dir, z, x0, y0, w, h):
        tile = None
        if os.path.isfile(path):
            try:
                with Image.open(path) as t:
                    tile = t.convert("RGB")
            except OSError:
                tile = None
        if tile is None and upscale:
            tile = _upscaled(tile_dir, z, tx, ty)
            upscaled += tile is not None
        if tile is None:
            missing += 1
            continue
        img.paste(tile, (px_, py_))
        used += 1
    if used and muted:
        img = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(0.35)).enhance(1.05)
    draw = ImageDraw.Draw(img, "RGBA")

    def xy(lat, lon):
        x, y = tilelib.to_world(lat, lon, z)
        return x - x0, y - y0
    lw = max(3, int(4 * scale))
    r = max(5, int(7 * scale))
    prev = None
    for i, d in enumerate(days if route else []):
        if not d:
            continue
        color = DAY_COLORS[i % len(DAY_COLORS)]
        line = [xy(*p) for p in d]
        if prev is not None:                       # liaison pointillée entre deux journées
            _dashed(draw, prev, line[0], (90, 100, 115, 200), max(1, lw // 2), int(10 * scale))
        if len(line) > 1:
            draw.line(line, fill=color, width=lw, joint="curve")
        for p in line:
            draw.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color, outline="white", width=max(2, lw // 2))
        prev = line[-1]
    first = xy(*pts[0])
    last = xy(*pts[-1])
    for (px_, py_), label in (((first, "Départ"), (last, "Arrivée")) if route else ()):
        rr = r + int(4 * scale)
        draw.ellipse([px_ - rr, py_ - rr, px_ + rr, py_ + rr], outline=(32, 38, 49, 255), width=max(2, lw // 2))
    if used and attribution:
        f = _font(int(15 * scale))
        text = tilelib.ATTRIBUTION
        tb = draw.textbbox((0, 0), text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        m = int(6 * scale)
        draw.rectangle([w - tw - 3 * m, h - th - 3 * m, w, h], fill=(255, 255, 255, 210))
        draw.text((w - tw - 1.5 * m, h - th - 2 * m), text, fill=(60, 66, 80, 255), font=f)
    return {"image": img, "zoom": z, "origin": (x0, y0), "tiles": used, "missing": missing, "upscaled": upscaled}


def view(pts: list, size: tuple, scale: float = 1.0, zoom: Optional[int] = None,
         max_zoom: Optional[int] = None) -> tuple[int, float, float]:
    """Cadrage de la carte figée : (zoom, x0, y0) pour que tous les points (lat, lon) tiennent dans size ;
    zoom impose un niveau plus petit (les points restent centrés, dans une zone plus large). max_zoom
    limite le niveau automatique sans forcer le cadrage ; None conserve la limite historique MAX_Z."""
    w, h = size
    lat0, lat1 = min(p[0] for p in pts), max(p[0] for p in pts)
    lon0, lon1 = min(p[1] for p in pts), max(p[1] for p in pts)
    if zoom is None:
        pad = int(80 * scale)
        z = min(max_zoom or MAX_Z, tilelib.fit_zoom(lat0, lat1, lon0, lon1, w, h, pad=pad))
    else:
        z = int(zoom)
    cx, cy = tilelib.to_world((lat0 + lat1) / 2, (lon0 + lon1) / 2, z)
    return z, cx - w / 2, cy - h / 2


def _ancestor(tile_dir: str, z: int, x: int, y: int) -> Optional[tuple]:
    """4.1.1 : (chemin, écart de niveaux, colonne, ligne) de la tuile en cache la plus détaillée qui couvre la tuile
    (z, x, y), au plus UPSCALE_DOWN niveaux au-dessus ; None sinon. Ne lit que l'existence des fichiers."""
    for d in range(1, UPSCALE_DOWN + 1):
        if z - d < 0:
            break
        path = os.path.join(tile_dir, str(z - d), str(x >> d), f"{y >> d}.png")
        if os.path.isfile(path):
            return path, d, x & ((1 << d) - 1), y & ((1 << d) - 1)
    return None


def _upscaled(tile_dir: str, z: int, x: int, y: int):
    """Tuile (z, x, y) reconstituée en agrandissant la partie qui la couvre d'une tuile moins détaillée ; None
    s'il n'y en a pas en cache (ou si elle est illisible)."""
    anc = _ancestor(tile_dir, z, x, y) if tile_dir else None
    if anc is None:
        return None
    path, d, ix, iy = anc
    ts = tilelib.TILE_SIZE
    part = ts / (1 << d)
    try:
        with Image.open(path) as t:
            tile = t.convert("RGB")
        return tile.resize((ts, ts), Image.BICUBIC, box=(ix * part, iy * part, (ix + 1) * part, (iy + 1) * part))
    except OSError:
        return None


def _tiles_xy(tile_dir: str, z: int, x0: float, y0: float, w: int, h: int):
    """Tuiles du cadrage : (x, y) dans l'image, colonne et ligne de la tuile, chemin dans le cache (le fichier peut
    manquer)."""
    ts = tilelib.TILE_SIZE
    n = 2 ** z
    for ty in range(max(0, int(y0 // ts)), min(n - 1, int((y0 + h) // ts)) + 1):
        for tx in range(int(x0 // ts), int((x0 + w) // ts) + 1):
            yield (int(tx * ts - x0), int(ty * ts - y0), tx % n, ty,
                   os.path.join(tile_dir, str(z), str(tx % n), f"{ty}.png"))


def tile_keys(days: list, size: tuple, scale: float = 1.0, zoom: Optional[int] = None,
              max_zoom: Optional[int] = None) -> list[tuple[int, int, int]]:
    """Clés ``(z, x, y)`` des tuiles que ``render`` lira pour ce cadrage, sans lire le cache."""
    pts = [p for d in days for p in d]
    if not pts:
        return []
    z, x0, y0 = view(pts, size, scale, zoom, max_zoom=max_zoom)
    return [(z, tx, ty) for _x, _y, tx, ty, _path in _tiles_xy("", z, x0, y0, size[0], size[1])]


def _tiles(tile_dir: str, z: int, x0: float, y0: float, w: int, h: int):
    """Tuiles du cadrage : (x, y) dans l'image et chemin dans le cache (le fichier peut manquer)."""
    for px_, py_, _tx, _ty, path in _tiles_xy(tile_dir, z, x0, y0, w, h):
        yield px_, py_, path


def coverage(days: list, tile_dir: str, size: tuple, scale: float = 1.0,
             zoom: Optional[int] = None, upscale: bool = False) -> tuple[int, int]:
    """4.1 : (tuiles en cache, tuiles absentes) de la carte que render() composerait, sans lire d'image ; avec
    upscale, une tuile qu'une tuile moins détaillée du cache peut remplacer compte comme présente."""
    pts = [p for d in days for p in d]
    if not pts:
        return 0, 0
    z, x0, y0 = view(pts, size, scale, zoom)
    used = missing = 0
    for _x, _y, tx, ty, path in _tiles_xy(tile_dir, z, x0, y0, size[0], size[1]):
        if os.path.isfile(path) or (upscale and tile_dir and _ancestor(tile_dir, z, tx, ty)):
            used += 1
        else:
            missing += 1
    return used, missing


def _dashed(draw, a, b, color, width, step):
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = math.hypot(dx, dy)
    if dist < 1:
        return
    k = 0.0
    while k < dist:
        s, e = k / dist, min(dist, k + step) / dist
        draw.line([(a[0] + dx * s, a[1] + dy * s), (a[0] + dx * e, a[1] + dy * e)], fill=color, width=width)
        k += 2 * step


def save(result: dict, path: str) -> tuple[int, int]:
    """Enregistre l'image (PNG : traits nets) ; renvoie sa taille."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    result["image"].save(path, "PNG", optimize=True)
    return result["image"].size


def point_map(lat: float, lon: float, tile_dir: str, size: tuple = (320, 200), scale: float = 1.0,
              zooms: tuple = (16, 13, 10), locator: bool = True) -> Optional[dict]:
    """4.1.1 : mini-carte d'un point (informations EXIF) : vue locale détaillée, centrée sur le point, avec son
    repère ; en encart, une vue éloignée (zoom 7) où un carré situe la zone. Tuiles du cache seulement (une
    tuile absente : la partie agrandie d'une tuile moins détaillée). Le premier niveau de zooms qui trouve des
    tuiles est gardé ; sinon fond uni. Renvoie {"image", "zoom", "tiles", "missing"} ou None sans Pillow."""
    if Image is None:
        return None
    r = None
    for z in zooms:
        r = render([[(lat, lon)]], tile_dir, size, muted=False, scale=scale, route=False, attribution=False,
                   zoom=z, upscale=True)
        if r is None or r["tiles"]:
            break
    if r is None:
        return None
    img = r["image"]
    draw = ImageDraw.Draw(img, "RGBA")
    w, h = size
    cx, cy = w / 2, h / 2
    rr = max(6, int(8 * scale))
    draw.ellipse([cx - 3 * rr, cy - 3 * rr, cx + 3 * rr, cy + 3 * rr], fill=(54, 114, 207, 50))
    draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(54, 114, 207, 255), outline="white",
                 width=max(2, int(3 * scale)))
    if locator and r["zoom"] > 9:
        lw_, lh_ = int(w * 0.30), int(h * 0.30)
        loc = render([[(lat, lon)]], tile_dir, (lw_, lh_), muted=False, scale=scale, route=False, attribution=False,
                     zoom=7, upscale=True)
        if loc is not None and loc["tiles"]:
            li = loc["image"]
            ld = ImageDraw.Draw(li, "RGBA")
            k = 2 ** (7 - r["zoom"])              # taille de la vue locale à l'échelle de l'encart
            bw, bh = max(4, w * k), max(4, h * k)
            ld.rectangle([lw_ / 2 - bw / 2, lh_ / 2 - bh / 2, lw_ / 2 + bw / 2, lh_ / 2 + bh / 2],
                         outline=(217, 83, 79, 255), width=max(2, int(2 * scale)))
            m = max(4, int(6 * scale))
            draw.rectangle([m - 2, h - lh_ - m - 2, m + lw_ + 1, h - m + 1], outline="white", width=2)
            img.paste(li, (m, h - lh_ - m))
            r["tiles"] += loc["tiles"]
    if r["tiles"]:
        f = _font(int(11 * scale))
        text = tilelib.ATTRIBUTION
        tb = draw.textbbox((0, 0), text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        m = int(4 * scale)
        draw.rectangle([w - tw - 3 * m, h - th - 3 * m, w, h], fill=(255, 255, 255, 210))
        draw.text((w - tw - 1.5 * m, h - th - 2 * m), text, fill=(60, 66, 80, 255), font=f)
    return {"image": img, "zoom": r["zoom"], "tiles": r["tiles"], "missing": r["missing"]}
