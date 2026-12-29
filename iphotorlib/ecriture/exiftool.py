"""ExifTool, moteur de métadonnées du mode WRITE : présence, version, lecture.

Appels sans shell, arguments séparés, « -- » avant le chemin, délai, code de retour contrôlé.
Aucun argument n'est fourni par l'utilisateur. Étape 1 : **lecture seulement** ; l'écriture
(toujours vers un nouveau fichier, option -o) arrive à l'étape 3.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Optional

from .erreurs import EXIFTOOL_ABSENT, EXIFTOOL_ERREUR, EXIFTOOL_VERSION, WriteRefused

MIN_VERSION = (13, 0)        # Debian 13 ; essai de faisabilité du 29/12/2026 avec la 13.25
TESTED_VERSION = "13.25"
TIMEOUT_VERSION = 10
TIMEOUT_READ = 60


def find() -> Optional[str]:
    return shutil.which("exiftool")


def _run(tool: str, args: list[str], timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([tool, *args], capture_output=True, timeout=timeout, check=False,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise WriteRefused(EXIFTOOL_ERREUR, f"ExifTool n'a pas répondu en {timeout} s.") from None
    except OSError as exc:
        raise WriteRefused(EXIFTOOL_ERREUR, f"ExifTool n'a pas pu être lancé : {exc}") from None


def version(tool: Optional[str] = None) -> str:
    tool = tool or find()
    if not tool:
        raise WriteRefused(EXIFTOOL_ABSENT, "ExifTool est introuvable : installez le paquet "
                           "libimage-exiftool-perl pour modifier les coordonnées GPS.")
    cp = _run(tool, ["-ver"], TIMEOUT_VERSION)
    text = cp.stdout.decode("utf-8", "replace").strip()
    if cp.returncode != 0 or not text:
        raise WriteRefused(EXIFTOOL_ERREUR, "Version d'ExifTool illisible.")
    return text


def parse_version(text: str) -> tuple[int, int]:
    try:
        major, _, minor = text.strip().partition(".")
        return int(major), int((minor or "0")[:2].ljust(2, "0"))
    except ValueError:
        return (0, 0)


def check(tool: Optional[str] = None) -> tuple[str, str]:
    """(chemin, version) d'un ExifTool utilisable, sinon WriteRefused."""
    tool = tool or find()
    v = version(tool)
    if parse_version(v) < MIN_VERSION:
        raise WriteRefused(EXIFTOOL_VERSION, f"ExifTool {v} est trop ancien : la version "
                           f"{MIN_VERSION[0]}.{MIN_VERSION[1]:02d} au moins est nécessaire.")
    return tool, v


def read_metadata(path: str, tool: Optional[str] = None) -> dict:
    """Toutes les métadonnées d'un fichier (valeurs numériques, groupes, doublons compris)."""
    tool = tool or find()
    if not tool:
        raise WriteRefused(EXIFTOOL_ABSENT, "ExifTool est introuvable.")
    cp = _run(tool, ["-j", "-G1", "-a", "-n", "-struct", "--", path], TIMEOUT_READ)
    if cp.returncode != 0:
        msg = cp.stderr.decode("utf-8", "replace").strip()[:300]
        raise WriteRefused(EXIFTOOL_ERREUR, f"Lecture ExifTool impossible : {msg or 'erreur inconnue'}")
    try:
        data = json.loads(cp.stdout.decode("utf-8", "replace"))
    except ValueError:
        raise WriteRefused(EXIFTOOL_ERREUR, "Réponse d'ExifTool illisible.") from None
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise WriteRefused(EXIFTOOL_ERREUR, "Réponse d'ExifTool inattendue.")
    return data[0]


def gps_of(meta: dict) -> tuple[Optional[float], Optional[float], Optional[float]]:
    """Latitude, longitude, altitude signées tirées d'une lecture ExifTool (-n), ou None."""
    def val(*keys):
        for k in keys:
            if k in meta:
                try:
                    return float(meta[k])
                except (TypeError, ValueError):
                    return None
        return None
    lat, lon = val("GPS:GPSLatitude"), val("GPS:GPSLongitude")
    if lat is not None:
        lat = -abs(lat) if str(meta.get("GPS:GPSLatitudeRef", "N")).upper().startswith("S") else abs(lat)
    if lon is not None:
        lon = -abs(lon) if str(meta.get("GPS:GPSLongitudeRef", "E")).upper().startswith("W") else abs(lon)
    alt = val("GPS:GPSAltitude")
    if alt is not None and str(meta.get("GPS:GPSAltitudeRef", "0")) in ("1", "Below Sea Level"):
        alt = -abs(alt)
    return lat, lon, alt
