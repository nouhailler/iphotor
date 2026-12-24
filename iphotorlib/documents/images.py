"""Copies réduites des photos pour les documents.

L'original est seulement OUVERT EN LECTURE (Pillow) ; la copie est réencodée en JPEG dans un dossier
de travail ou de destination, SANS métadonnées (ni EXIF, ni GPS) : un document partagé ne divulgue
pas les coordonnées exactes des photos.
"""

from __future__ import annotations

import os
from typing import Optional

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = ImageOps = None  # type: ignore


def prepare(src: str, dest: str, max_px: int = 1600, quality: int = 85,
            fallback: Optional[str] = None) -> Optional[tuple[int, int]]:
    """Écrit dest (JPEG) à partir de src (ou de fallback, ex. la vignette en cache, si src est
    illisible). Renvoie (largeur, hauteur) ou None si aucune image n'a pu être lue."""
    if Image is None:
        return None
    for path in (src, fallback):
        if not path or not os.path.isfile(path):
            continue
        try:
            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im)
                im = im.convert("RGB")
                im.thumbnail((max_px, max_px), Image.LANCZOS)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                im.save(dest, "JPEG", quality=quality, optimize=True)
                return im.size
        except Exception:
            continue
    return None


def size_of(path: str) -> tuple[int, int]:
    with Image.open(path) as im:
        return im.size
