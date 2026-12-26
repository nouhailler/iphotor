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
CACHED_DOWN = 4        # 4.1.1 : au plus 4 niveaux de zoom en dessous du cadrage, pour trouver des tuiles en cache
CACHED_OK = 0.9        # part des tuiles du cadrage qui doivent être en cache pour garder un niveau


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # Pillow < 10.1
        return ImageFont.load_default()


def render(days: list, tile_dir: str, size: tuple = (1600, 1000), muted: bool = True,
           scale: float = 1.0, route: bool = True, attribution: bool = True,
           zoom: Optional[int] = None) -> Optional[dict]:
    """days : [[(lat, lon), …] par journée, dans l'ordre]. Renvoie {"image": PIL.Image, "zoom", "origin",
    "tiles", "missing"} ou None s'il n'y a aucun point. Lit seulement des fichiers du cache des tuiles.
    4.1 (vidéo) : route=False donne le fond seul (le tracé est dessiné ensuite, pas à pas), attribution=False
    laisse l'appelant inscrire l'attribution ; « origin » (x0, y0) permet de placer un point :
    tilelib.to_world(lat, lon, zoom) − origin ; zoom impose le niveau (sinon : le cadrage de view()), par
    exemple celui de cached_zoom()."""
    if Image is None:
        return None
    pts = [p for d in days for p in d]
    if not pts:
        return None
    w, h = size
    z, x0, y0 = view(pts, size, scale, zoom)
    img = Image.new("RGB", (w, h), BG)
    used = missing = 0
    for px_, py_, path in _tiles(tile_dir, z, x0, y0, w, h):
        if not os.path.isfile(path):
            missing += 1
            continue
        try:
            with Image.open(path) as t:
                tile = t.convert("RGB")
            img.paste(tile, (px_, py_))
            used += 1
        except OSError:
            missing += 1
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
    return {"image": img, "zoom": z, "origin": (x0, y0), "tiles": used, "missing": missing}


def view(pts: list, size: tuple, scale: float = 1.0, zoom: Optional[int] = None) -> tuple[int, float, float]:
    """Cadrage de la carte figée : (zoom, x0, y0) pour que tous les points (lat, lon) tiennent dans size ;
    zoom impose un niveau plus petit (les points restent centrés, dans une zone plus large)."""
    w, h = size
    lat0, lat1 = min(p[0] for p in pts), max(p[0] for p in pts)
    lon0, lon1 = min(p[1] for p in pts), max(p[1] for p in pts)
    if zoom is None:
        pad = int(80 * scale)
        z = min(MAX_Z, tilelib.fit_zoom(lat0, lat1, lon0, lon1, w, h, pad=pad))
    else:
        z = int(zoom)
    cx, cy = tilelib.to_world((lat0 + lat1) / 2, (lon0 + lon1) / 2, z)
    return z, cx - w / 2, cy - h / 2


def cached_zoom(days: list, tile_dir: str, size: tuple, scale: float = 1.0) -> int:
    """4.1.1 : niveau de zoom de la carte, limité à ce que le cache contient. Le cadrage de view() est gardé
    si au moins 90 % de ses tuiles sont en cache ; sinon, le premier niveau en dessous (au plus 4) qui y
    parvient ; sinon celui qui a la plus grande part en cache ; sinon (cache vide) le cadrage de view().
    Ne lit que l'existence des fichiers."""
    pts = [p for d in days for p in d]
    z0 = view(pts, size, scale)[0]
    if not tile_dir or not os.path.isdir(tile_dir):
        return z0
    best_z, best = z0, 0.0
    for z in range(z0, max(tilelib.MIN_ZOOM, z0 - CACHED_DOWN) - 1, -1):
        used, missing = coverage(days, tile_dir, size, scale, z)
        part = used / ((used + missing) or 1)
        if part >= CACHED_OK:
            return z
        if part > best:
            best_z, best = z, part
    return best_z


def _tiles(tile_dir: str, z: int, x0: float, y0: float, w: int, h: int):
    """Tuiles du cadrage : (x, y) dans l'image et chemin dans le cache (le fichier peut manquer)."""
    ts = tilelib.TILE_SIZE
    n = 2 ** z
    for ty in range(max(0, int(y0 // ts)), min(n - 1, int((y0 + h) // ts)) + 1):
        for tx in range(int(x0 // ts), int((x0 + w) // ts) + 1):
            yield int(tx * ts - x0), int(ty * ts - y0), os.path.join(tile_dir, str(z), str(tx % n), f"{ty}.png")


def coverage(days: list, tile_dir: str, size: tuple, scale: float = 1.0,
             zoom: Optional[int] = None) -> tuple[int, int]:
    """4.1 : (tuiles en cache, tuiles absentes) de la carte que render() composerait, sans lire d'image."""
    pts = [p for d in days for p in d]
    if not pts:
        return 0, 0
    z, x0, y0 = view(pts, size, scale, zoom)
    used = missing = 0
    for _x, _y, path in _tiles(tile_dir, z, x0, y0, size[0], size[1]):
        if os.path.isfile(path):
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
