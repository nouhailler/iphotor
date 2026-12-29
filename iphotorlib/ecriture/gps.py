"""Coordonnées GPS : validation, conversion décimal ⇄ degrés-minutes-secondes, lecture d'une saisie.

Aucune écriture : fonctions pures, sans dépendance. Précision des secondes : 1/100 (≈ 0,3 m), celle
qu'ExifTool écrit dans les rationnels EXIF (essai du 29/12/2026, docs/audit/WRITE_ARCHITECTURE_AUDIT.md).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional

from .erreurs import COORDONNEES, WriteRefused

SECONDS_DECIMALS = 2


@dataclass(frozen=True)
class GpsPoint:
    lat: float
    lon: float
    alt: Optional[float] = None      # mètres ; None : l'altitude n'est pas touchée

    @property
    def lat_ref(self) -> str:
        return "N" if self.lat >= 0 else "S"

    @property
    def lon_ref(self) -> str:
        return "E" if self.lon >= 0 else "W"

    @property
    def alt_ref(self) -> Optional[int]:
        """Référence EXIF de l'altitude : 0 au-dessus du niveau de la mer, 1 au-dessous."""
        return None if self.alt is None else (0 if self.alt >= 0 else 1)


def validate(lat, lon, alt=None) -> GpsPoint:
    """Coordonnées vérifiées (nombres finis, bornes), sinon WriteRefused(COORDONNEES)."""
    def num(v, what):
        if isinstance(v, str):
            v = v.strip().replace(",", ".").replace("−", "-")     # saisie française : « 45,8992 »
        try:
            f = float(v)
        except (TypeError, ValueError):
            raise WriteRefused(COORDONNEES, f"{what} : ce n'est pas un nombre.") from None
        if not math.isfinite(f):
            raise WriteRefused(COORDONNEES, f"{what} : valeur non finie.")
        return f
    la, lo = num(lat, "Latitude"), num(lon, "Longitude")
    if not -90.0 <= la <= 90.0:
        raise WriteRefused(COORDONNEES, "Latitude hors des bornes (de -90 à +90).")
    if not -180.0 <= lo <= 180.0:
        raise WriteRefused(COORDONNEES, "Longitude hors des bornes (de -180 à +180).")
    al = None
    if alt is not None and str(alt).strip() != "":
        al = num(alt, "Altitude")
        if not -12000.0 <= al <= 100000.0:
            raise WriteRefused(COORDONNEES, "Altitude invraisemblable (de -12 000 à 100 000 m).")
    return GpsPoint(la, lo, al)


def to_dms(value: float) -> tuple[int, int, float]:
    """Valeur absolue en degrés, minutes, secondes arrondies au centième (retenues reportées)."""
    v = abs(float(value))
    d = int(v)
    m = int((v - d) * 60)
    s = round(((v - d) * 60 - m) * 60, SECONDS_DECIMALS)
    if s >= 60:
        s, m = s - 60, m + 1
    if m >= 60:
        m, d = m - 60, d + 1
    return d, m, round(s, SECONDS_DECIMALS)


def from_dms(d: float, m: float, s: float, ref: str) -> float:
    """Degrés-minutes-secondes et référence (N, S, E, W) vers une valeur signée."""
    ref = (ref or "").strip().upper()
    if ref not in ("N", "S", "E", "W"):
        raise WriteRefused(COORDONNEES, f"Référence inconnue : « {ref} » (N, S, E ou W).")
    for v in (d, m, s):
        if not math.isfinite(float(v)) or float(v) < 0:
            raise WriteRefused(COORDONNEES, "Degrés, minutes et secondes doivent être positifs.")
    if float(m) >= 60 or float(s) >= 60:
        raise WriteRefused(COORDONNEES, "Minutes et secondes doivent être inférieures à 60.")
    v = float(d) + float(m) / 60 + float(s) / 3600
    return -v if ref in ("S", "W") else v


def format_dms(value: float, is_lat: bool) -> str:
    d, m, s = to_dms(value)
    ref = ("N" if value >= 0 else "S") if is_lat else ("E" if value >= 0 else "W")
    return f"{d}° {m}′ {s:05.2f}″ {ref}".replace(".", ",")


def format_point(p: GpsPoint) -> str:
    txt = f"{p.lat:.6f}, {p.lon:.6f}"
    if p.alt is not None:
        txt += f" ; altitude {p.alt:.1f} m".replace(".", ",")
    return txt


_DMS = re.compile(r"""^\s*(?P<d>\d+(?:[.,]\d+)?)\s*[°º d]\s*
                      (?:(?P<m>\d+(?:[.,]\d+)?)\s*['′ m]\s*)?
                      (?:(?P<s>\d+(?:[.,]\d+)?)\s*(?:["″]|''|s)?\s*)?
                      (?P<ref>[NSEWO])\s*$""", re.X | re.I)


def parse_coordinate(text: str, is_lat: bool) -> float:
    """Saisie libre : « 45,8992 », « -6.1294 » ou « 45° 53′ 57,12″ N » (O accepté pour Ouest)."""
    t = (text or "").strip()
    if not t:
        raise WriteRefused(COORDONNEES, ("Latitude" if is_lat else "Longitude") + " vide.")
    try:
        return float(t.replace(",", ".").replace("−", "-"))
    except ValueError:
        pass
    m = _DMS.match(t)
    if not m:
        raise WriteRefused(COORDONNEES, f"Coordonnée illisible : « {t} ».")
    ref = m.group("ref").upper().replace("O", "W")
    if is_lat and ref not in ("N", "S") or not is_lat and ref not in ("E", "W"):
        raise WriteRefused(COORDONNEES, f"Référence « {ref} » impossible pour une "
                           + ("latitude." if is_lat else "longitude."))
    f = lambda g: float((m.group(g) or "0").replace(",", "."))   # noqa: E731
    return from_dms(f("d"), f("m"), f("s"), ref)
