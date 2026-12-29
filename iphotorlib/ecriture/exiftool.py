"""ExifTool, moteur de métadonnées du mode WRITE : présence, version, lecture.

Appels sans shell, arguments séparés, « -- » avant le chemin, délai, code de retour contrôlé.
Aucun argument libre : les seules valeurs transmises sont des nombres validés par ``gps.validate``.
L'écriture (étape 3) se fait **toujours vers un nouveau fichier** (option ``-o``, qu'ExifTool refuse
si la destination existe) : l'original n'est jamais ouvert en écriture par ExifTool.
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
TIMEOUT_WRITE = 120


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


# Images incorporées aux métadonnées (vignette EXIF, aperçus des MakerNotes, images MPF) : leur
# position dans le fichier change quand ExifTool réécrit le bloc EXIF ; leur contenu ne doit pas changer.
EMBEDDED_TAGS = ("ThumbnailImage", "ThumbnailTIFF", "PreviewImage", "PreviewTIFF", "JpgFromRaw",
                 "OtherImage", "MPImage*")


def embedded_images(path: str, tool: Optional[str] = None) -> dict:
    """Empreinte SHA-256 et taille de chaque image incorporée : ``{"IFD1:ThumbnailImage": "sha:taille"}``."""
    import hashlib
    tool = tool or find()
    if not tool:
        raise WriteRefused(EXIFTOOL_ABSENT, "ExifTool est introuvable.")
    args = ["-j", "-G1", "-a", "-b", *[f"-{t}" for t in EMBEDDED_TAGS], "--", path]
    cp = _run(tool, args, TIMEOUT_READ)
    if cp.returncode != 0:
        msg = cp.stderr.decode("utf-8", "replace").strip()[:300]
        raise WriteRefused(EXIFTOOL_ERREUR, f"Lecture ExifTool impossible : {msg or 'erreur inconnue'}")
    try:
        data = json.loads(cp.stdout.decode("utf-8", "replace"))
    except ValueError:
        raise WriteRefused(EXIFTOOL_ERREUR, "Réponse d'ExifTool illisible.") from None
    out = {}
    for k, v in (data[0] if isinstance(data, list) and data and isinstance(data[0], dict) else {}).items():
        if isinstance(v, str) and v.startswith("base64:"):
            import base64
            raw = base64.b64decode(v[7:])
            out[k] = f"{hashlib.sha256(raw).hexdigest()}:{len(raw)}"
    return out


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


def write_gps(tool: str, src: str, dst: str, point) -> None:
    """Copie ``src`` vers ``dst`` (qui ne doit pas exister) avec les coordonnées de ``point``
    (``gps.GpsPoint`` validé). Seuls les champs GPS sont donnés à ExifTool."""
    import math
    vals = [point.lat, point.lon] + ([point.alt] if point.alt is not None else [])
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
        raise WriteRefused(EXIFTOOL_ERREUR, "Coordonnées non validées.")
    args = ["-q", "-q", "-n", "-o", dst,
            f"-GPSLatitude={abs(point.lat):.8f}", f"-GPSLatitudeRef={point.lat_ref}",
            f"-GPSLongitude={abs(point.lon):.8f}", f"-GPSLongitudeRef={point.lon_ref}"]
    if point.alt is not None:
        args += [f"-GPSAltitude={abs(point.alt):.2f}", f"-GPSAltitudeRef={point.alt_ref}"]
    args += ["--", src]
    cp = _run(tool, args, TIMEOUT_WRITE)
    if cp.returncode != 0:
        msg = cp.stderr.decode("utf-8", "replace").strip()[:300]
        raise WriteRefused(EXIFTOOL_ERREUR, f"ExifTool n'a pas pu écrire les coordonnées : {msg or 'erreur inconnue'}")
