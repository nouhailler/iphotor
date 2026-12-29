"""Vérification d'un JPEG écrit par le mode WRITE (plan V5, § 5, point 5). Lecture seule.

Le fichier écrit (``after``) est comparé à l'original (``before``) :
- coordonnées relues par ExifTool **et** par Pillow, égales à celles demandées ;
- toutes les autres métadonnées (EXIF, XMP, IPTC, MakerNotes, ICC…) identiques, d'après ExifTool
  (``-j -G1 -a -n``) ; seules les différences de la liste blanche sont admises ;
- images incorporées (vignette EXIF, aperçus des MakerNotes, images MPF) identiques octet pour
  octet : seule leur **position** (``ThumbnailOffset``, ``PreviewImageStart``…) peut changer, car
  ExifTool réécrit le bloc EXIF ; un pointeur déplacé sans image vérifiée derrière est refusé ;
- segments JPEG hors EXIF (APPn, COM, tables, en-tête de trame) identiques octet pour octet ;
- **flux compressé** (à partir du premier SOS) identique octet pour octet ;
- **pixels décodés** identiques, dimensions, mode et profil ICC identiques ; fichier lisible.

Toute différence imprévue lève ``WriteRefused(VERIFICATION_ECHEC)`` avec la liste des écarts.
"""

from __future__ import annotations

from typing import Optional

from . import exiftool
from . import erreurs as E
from .erreurs import WriteRefused

GPS_TOLERANCE_DEG = 1e-5          # ≈ 1 m ; ExifTool écrit des secondes au centième (≈ 0,3 m)
ALT_TOLERANCE_M = 0.05

# Groupes qui décrivent le fichier sur le disque ou le programme, pas la photo
IGNORED_PREFIXES = ("System:", "ExifTool:", "SourceFile")
# Champs que l'écriture modifie (selon l'altitude demandée)
GPS_FIELDS = ("GPS:GPSLatitude", "GPS:GPSLatitudeRef", "GPS:GPSLongitude", "GPS:GPSLongitudeRef")
ALT_FIELDS = ("GPS:GPSAltitude", "GPS:GPSAltitudeRef")
# Champs dérivés recalculés par ExifTool
COMPOSITE_GPS = ("Composite:GPSLatitude", "Composite:GPSLongitude", "Composite:GPSAltitude",
                 "Composite:GPSPosition")
# Créés seulement s'ils étaient absents (photo sans bloc GPS ; photo sans aucun EXIF : champs
# obligatoires de l'IFD0, constatés le 29/12 avec ExifTool 13.25)
CREATED_IF_ABSENT = ("GPS:GPSVersionID", "File:ExifByteOrder", "IFD0:ResolutionUnit", "IFD0:XResolution",
                     "IFD0:YResolution", "IFD0:YCbCrPositioning")
# Pointeurs vers une image incorporée : leur valeur (position dans le fichier) change quand le bloc
# EXIF est réécrit (constaté le 29/12 sur un JPEG Nikon : IFD1:ThumbnailOffset,
# PreviewIFD:PreviewImageStart). Admis seulement si l'image pointée, dans le même groupe, est
# relue identique.
POINTER_TAGS = ("ThumbnailOffset", "PreviewImageStart", "JpgFromRawStart", "OtherImageStart",
                "MPImageStart")


# -- structure JPEG -------------------------------------------------------------------------
def jpeg_parts(data: bytes) -> tuple[list[tuple[int, bytes]], bytes]:
    """(segments avant le premier SOS, sauf les APP1 EXIF ; flux à partir du SOS)."""
    if data[:2] != b"\xff\xd8":
        raise WriteRefused(E.VERIFICATION_ECHEC, "Le fichier écrit n'est pas un JPEG.")
    pos, segs = 2, []
    n = len(data)
    while pos + 4 <= n:
        if data[pos] != 0xFF:
            raise WriteRefused(E.VERIFICATION_ECHEC, "Structure JPEG illisible.")
        marker = data[pos + 1]
        if marker == 0xFF:                 # remplissage
            pos += 1
            continue
        if marker == 0xDA:                 # début du flux compressé
            return segs, data[pos:]
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            pos += 2
            continue
        length = int.from_bytes(data[pos + 2:pos + 4], "big")
        if length < 2 or pos + 2 + length > n:
            raise WriteRefused(E.VERIFICATION_ECHEC, "Segment JPEG tronqué.")
        body = data[pos + 4:pos + 2 + length]
        if not (marker == 0xE1 and body.startswith(b"Exif\x00\x00")):
            segs.append((marker, body))
        pos += 2 + length
    raise WriteRefused(E.VERIFICATION_ECHEC, "Flux compressé introuvable dans le fichier écrit.")


def _pillow_gps(path: str) -> tuple[Optional[float], Optional[float], Optional[float]]:
    from PIL import Image

    def dec(dms, ref):
        try:
            d, m, s = (float(x) for x in dms)
        except (TypeError, ValueError):
            return None
        v = d + m / 60 + s / 3600
        return -v if str(ref).upper().startswith(("S", "W")) else v

    with Image.open(path) as im:
        g = im.getexif().get_ifd(0x8825)
    lat = dec(g.get(2), g.get(1)) if 2 in g else None
    lon = dec(g.get(4), g.get(3)) if 4 in g else None
    alt = None
    if 6 in g:
        try:
            alt = float(g.get(6))
            ref = g.get(5)
            if ref in (1, b"\x01"):
                alt = -alt
        except (TypeError, ValueError):
            alt = None
    return lat, lon, alt


def _close(a, b, tol) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol


def _pixels(path: str):
    from PIL import Image
    with Image.open(path) as im:
        im.load()
        return im.size, im.mode, im.info.get("icc_profile"), im.tobytes()


def verify(before: str, after: str, point, meta_before: Optional[dict] = None,
           tool: Optional[str] = None) -> dict:
    """Compare ``after`` à ``before`` ; renvoie le rapport, ou lève WriteRefused(VERIFICATION_ECHEC)."""
    problems: list[str] = []
    mb = meta_before if meta_before is not None else exiftool.read_metadata(before, tool)
    ma = exiftool.read_metadata(after, tool)
    # 1. coordonnées relues par ExifTool
    la, lo, al = exiftool.gps_of(ma)
    if not (_close(la, point.lat, GPS_TOLERANCE_DEG) and _close(lo, point.lon, GPS_TOLERANCE_DEG)):
        problems.append(f"coordonnées relues par ExifTool : {la}, {lo} au lieu de {point.lat}, {point.lon}")
    if point.alt is not None and not _close(al, point.alt, ALT_TOLERANCE_M):
        problems.append(f"altitude relue par ExifTool : {al} au lieu de {point.alt}")
    # 2. coordonnées relues par Pillow (second lecteur, indépendant)
    try:
        pla, plo, pal = _pillow_gps(after)
    except Exception as exc:
        pla = plo = pal = None
        problems.append(f"Pillow ne relit pas le fichier écrit : {exc}")
    if not (_close(pla, point.lat, GPS_TOLERANCE_DEG) and _close(plo, point.lon, GPS_TOLERANCE_DEG)):
        problems.append(f"coordonnées relues par Pillow : {pla}, {plo}")
    if point.alt is not None and not _close(pal, point.alt, ALT_TOLERANCE_M):
        problems.append(f"altitude relue par Pillow : {pal}")
    # 3. toutes les autres métadonnées
    allowed = set(GPS_FIELDS) | set(COMPOSITE_GPS) | (set(ALT_FIELDS) if point.alt is not None else set())
    changed, moved = [], []
    for k in sorted(set(mb) | set(ma)):
        if k.startswith(IGNORED_PREFIXES) or mb.get(k) == ma.get(k):
            continue
        if k in allowed or (k in CREATED_IF_ABSENT and k not in mb):
            changed.append(k)
            continue
        if k in mb and k in ma and k.rpartition(":")[2] in POINTER_TAGS:
            moved.append(k)             # contrôlé au point 3 bis
            continue
        problems.append(f"champ modifié sans raison : {k} ({mb.get(k)!r} → {ma.get(k)!r})")
    # 3 bis. images incorporées : contenu identique ; un pointeur déplacé doit désigner une image vérifiée
    embedded: dict = {}
    try:
        eb = exiftool.embedded_images(before, tool)
        ea = exiftool.embedded_images(after, tool)
    except WriteRefused as exc:
        eb = ea = {}
        problems.append(f"images incorporées illisibles : {exc.message}")
    else:
        for k in sorted(set(eb) | set(ea)):
            if eb.get(k) != ea.get(k):
                problems.append(f"image incorporée différente : {k}")
        embedded = {k: v for k, v in eb.items() if ea.get(k) == v}
    for k in moved:
        group = k.rpartition(":")[0]
        if not any(e.startswith(group + ":") for e in embedded):
            problems.append(f"pointeur déplacé sans image vérifiée : {k} ({mb.get(k)!r} → {ma.get(k)!r})")
    # 4. structure JPEG et flux compressé
    with open(before, "rb") as f:
        db = f.read()
    with open(after, "rb") as f:
        da = f.read()
    sb, scan_b = jpeg_parts(db)
    sa, scan_a = jpeg_parts(da)
    if scan_a != scan_b:
        problems.append("flux compressé différent")
    if sa != sb:
        problems.append("segments JPEG (hors EXIF) différents")
    # 5. pixels décodés
    try:
        pb, pa = _pixels(before), _pixels(after)
        if pb[:2] != pa[:2]:
            problems.append(f"dimensions ou mode différents : {pb[:2]} → {pa[:2]}")
        if pb[2] != pa[2]:
            problems.append("profil de couleur (ICC) différent")
        if pb[3] != pa[3]:
            problems.append("pixels décodés différents")
    except Exception as exc:
        problems.append(f"fichier écrit illisible : {exc}")
    if problems:
        raise WriteRefused(E.VERIFICATION_ECHEC, "La vérification du fichier écrit a échoué : "
                           + " ; ".join(problems[:8]) + ("…" if len(problems) > 8 else ""))
    return {"exiftool": [la, lo, al], "pillow": [pla, plo, pal], "changed": changed,
            "moved": moved, "embedded_identical": sorted(embedded),
            "scan_identical": True, "pixels_identical": True, "segments_identical": True,
            "metadata_checked": len(set(mb) | set(ma))}
