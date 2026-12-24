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


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # Pillow < 10.1
        return ImageFont.load_default()


def render(days: list, tile_dir: str, size: tuple = (1600, 1000), muted: bool = True,
           scale: float = 1.0) -> Optional[dict]:
    """days : [[(lat, lon), …] par journée, dans l'ordre]. Renvoie {"image": PIL.Image, "zoom",
    "tiles", "missing"} ou None s'il n'y a aucun point. Lit seulement des fichiers du cache des tuiles."""
    if Image is None:
        return None
    pts = [p for d in days for p in d]
    if not pts:
        return None
    w, h = size
    lat0, lat1 = min(p[0] for p in pts), max(p[0] for p in pts)
    lon0, lon1 = min(p[1] for p in pts), max(p[1] for p in pts)
    pad = int(80 * scale)
    z = min(MAX_Z, tilelib.fit_zoom(lat0, lat1, lon0, lon1, w, h, pad=pad))
    cx, cy = tilelib.to_world((lat0 + lat1) / 2, (lon0 + lon1) / 2, z)
    x0, y0 = cx - w / 2, cy - h / 2
    img = Image.new("RGB", (w, h), BG)
    ts = tilelib.TILE_SIZE
    n = 2 ** z
    used = missing = 0
    for ty in range(max(0, int(y0 // ts)), min(n - 1, int((y0 + h) // ts)) + 1):
        for tx in range(int(x0 // ts), int((x0 + w) // ts) + 1):
            path = os.path.join(tile_dir, str(z), str(tx % n), f"{ty}.png")
            if not os.path.isfile(path):
                missing += 1
                continue
            try:
                with Image.open(path) as t:
                    tile = t.convert("RGB")
                img.paste(tile, (int(tx * ts - x0), int(ty * ts - y0)))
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
    for i, d in enumerate(days):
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
    for (px_, py_), label in ((first, "Départ"), (last, "Arrivée")):
        rr = r + int(4 * scale)
        draw.ellipse([px_ - rr, py_ - rr, px_ + rr, py_ + rr], outline=(32, 38, 49, 255), width=max(2, lw // 2))
    if used:
        f = _font(int(15 * scale))
        text = tilelib.ATTRIBUTION
        tb = draw.textbbox((0, 0), text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        m = int(6 * scale)
        draw.rectangle([w - tw - 3 * m, h - th - 3 * m, w, h], fill=(255, 255, 255, 210))
        draw.text((w - tw - 1.5 * m, h - th - 2 * m), text, fill=(60, 66, 80, 255), font=f)
    return {"image": img, "zoom": z, "tiles": used, "missing": missing}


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
