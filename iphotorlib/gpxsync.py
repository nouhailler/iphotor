"""Géolocalisation par un parcours GPX (5.0, étape A) : lecture du GPX, heure des photos, positions.

Lecture seule. Ce module lit un fichier GPX et l'en-tête EXIF des photos, puis **propose** une position
pour chaque photo ; il n'écrit rien, nulle part. L'enregistrement dans les photos passera par le service
d'écriture de la V5 (``iphotorlib.ecriture``), avec ses sauvegardes et ses vérifications.

Heures :
- un GPX est en temps universel (UTC) : « 2026-07-14T08:12:33Z » ; un décalage écrit dans le fichier
  (« +02:00 ») est respecté ; une heure sans indication est lue comme UTC (norme GPX) ;
- l'appareil photo enregistre l'heure locale **sans fuseau** (``DateTimeOriginal``). Si l'appareil a
  noté son décalage (``OffsetTimeOriginal``), il est utilisé ; sinon le fuseau choisi (par défaut
  « Europe/Paris », heure d'été comprise) ;
- le **décalage de l'appareil** (secondes) corrige une horloge en avance ou en retard : il est ajouté à
  l'heure lue dans la photo ;
- l'heure en double de la nuit du passage à l'heure d'hiver, et l'heure qui n'existe pas la nuit du
  passage à l'heure d'été, ne sont pas tranchées : la photo est signalée, pas localisée.

Positions : entre deux points d'un même segment séparés de ``max_gap`` secondes au plus, la position
est interpolée selon l'heure ; sinon le point le plus proche est retenu s'il est à ``nearest`` secondes
au plus ; sinon la photo est « hors parcours ». On n'interpole jamais d'un segment à l'autre (pause,
perte du signal).
"""

from __future__ import annotations

import bisect
import datetime as _dt
import math
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Iterable, Optional

try:
    import zoneinfo
except ImportError:                       # Python < 3.9 : sans fuseau nommé
    zoneinfo = None

DEFAULT_ZONE = "Europe/Paris"
DEFAULT_MAX_GAP = 300          # s : pas d'interpolation entre deux points plus éloignés que cela
DEFAULT_NEAREST = 120          # s : écart admis avec le point le plus proche
MAX_GPX_BYTES = 200 * 1024 * 1024
MAX_POINTS = 5_000_000
JPEG_MAGIC = b"\xff\xd8\xff"
PHOTO_EXTS = (".jpg", ".jpeg", ".jpe", ".heic", ".heif", ".png", ".tif", ".tiff", ".dng", ".nef", ".nrw",
              ".cr2", ".cr3", ".arw", ".orf", ".rw2", ".raf", ".pef", ".srw")

# États d'une proposition
INTERPOLEE = "interpolee"      # entre deux points du parcours
PROCHE = "proche"              # point le plus proche, à moins de ``nearest`` secondes
HORS = "hors"                  # trop loin du parcours dans le temps
SANS_DATE = "sans_date"        # pas d'heure de prise de vue lisible
AMBIGUE = "ambigue"            # heure en double ou inexistante (changement d'heure)
STATUS_LABELS = {
    INTERPOLEE: "Interpolée",
    PROCHE: "Point le plus proche",
    HORS: "Hors parcours",
    SANS_DATE: "Sans date",
    AMBIGUE: "Heure ambiguë",
}
LOCATED = (INTERPOLEE, PROCHE)


class GpxError(Exception):
    """Fichier GPX refusé ou illisible ; le message est en français."""


# -- parcours --------------------------------------------------------------------------------
@dataclass(frozen=True)
class TrackPoint:
    t: float                   # secondes depuis 1970, UTC
    lat: float
    lon: float
    ele: Optional[float] = None


@dataclass
class Track:
    path: str
    name: str = ""
    segments: list = field(default_factory=list)      # listes de TrackPoint triées par heure
    skipped: int = 0                                   # points sans heure ou invalides

    @property
    def count(self) -> int:
        return sum(len(s) for s in self.segments)

    @property
    def start(self) -> Optional[float]:
        return min((s[0].t for s in self.segments), default=None)

    @property
    def end(self) -> Optional[float]:
        return max((s[-1].t for s in self.segments), default=None)

    @property
    def has_elevation(self) -> bool:
        return any(p.ele is not None for s in self.segments for p in s)


def _local(tag: str) -> str:
    return tag.rpartition("}")[2] if isinstance(tag, str) else ""


_ISO = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?\s*"
                  r"(Z|[+-]\d{2}(?::?\d{2})?)?\s*$", re.I)


def parse_gpx_time(text: str) -> Optional[float]:
    """Heure ISO 8601 d'un GPX en secondes UTC ; None si illisible. Sans indication : UTC (norme GPX)."""
    m = _ISO.match(text or "")
    if not m:
        return None
    y, mo, d, h, mi, s, frac, tz = m.groups()
    try:
        base = _dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or 0), tzinfo=_dt.timezone.utc)
    except ValueError:
        return None
    ts = base.timestamp() + (float("0." + frac) if frac else 0.0)
    if tz and tz.upper() != "Z":
        sign = -1 if tz[0] == "-" else 1
        digits = tz[1:].replace(":", "")
        off = int(digits[:2]) * 3600 + (int(digits[2:4]) * 60 if len(digits) >= 4 else 0)
        if off > 14 * 3600:
            return None
        ts -= sign * off
    return ts


def _num(v) -> Optional[float]:
    try:
        f = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def read_gpx(path: str) -> Track:
    """Lit un GPX (1.0 ou 1.1 ; traces ``trk/trkseg/trkpt`` et itinéraires ``rte/rtept``). Lecture seule.
    Refuse les fichiers trop gros et toute déclaration DOCTYPE ou ENTITY (fichiers piégés)."""
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        raise GpxError(f"Fichier GPX introuvable ou illisible : {exc.strerror or exc}") from None
    if size > MAX_GPX_BYTES:
        raise GpxError(f"Fichier GPX trop gros ({size // (1024 * 1024)} Mo ; {MAX_GPX_BYTES // (1024 * 1024)} Mo au plus).")
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as exc:
        raise GpxError(f"Fichier GPX illisible : {exc.strerror or exc}") from None
    head = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", data, re.I):
        raise GpxError("Ce fichier GPX contient une déclaration DOCTYPE ou ENTITY : il est refusé par prudence.")
    if not head.startswith(b"<"):
        raise GpxError("Ce fichier n'est pas un fichier GPX (XML attendu).")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise GpxError(f"Fichier GPX illisible (XML mal formé) : {exc}") from None
    if _local(root.tag) != "gpx":
        raise GpxError("Ce fichier XML n'est pas un fichier GPX (élément <gpx> attendu).")
    track = Track(os.path.abspath(path))
    names = []

    def child(el, name):
        for c in el:
            if _local(c.tag) == name:
                return c
        return None

    def take(points_parent, point_tag) -> list:
        pts = []
        for p in points_parent:
            if _local(p.tag) != point_tag:
                continue
            lat, lon = _num(p.get("lat")), _num(p.get("lon"))
            tel = child(p, "time")
            t = parse_gpx_time(tel.text if tel is not None else "")
            if lat is None or lon is None or not -90 <= lat <= 90 or not -180 <= lon <= 180 or t is None:
                track.skipped += 1
                continue
            eel = child(p, "ele")
            pts.append(TrackPoint(t, lat, lon, _num(eel.text) if eel is not None else None))
        return pts

    for el in root:
        tag = _local(el.tag)
        if tag == "metadata":
            n = child(el, "name")
            if n is not None and (n.text or "").strip():
                names.insert(0, n.text.strip())
        elif tag == "trk":
            n = child(el, "name")
            if n is not None and (n.text or "").strip():
                names.append(n.text.strip())
            for seg in el:
                if _local(seg.tag) == "trkseg":
                    track.segments.append(take(seg, "trkpt"))
        elif tag == "rte":
            n = child(el, "name")
            if n is not None and (n.text or "").strip():
                names.append(n.text.strip())
            track.segments.append(take(el, "rtept"))
        elif tag == "name" and (el.text or "").strip():          # GPX 1.0
            names.insert(0, el.text.strip())
    segs = []
    for s in track.segments:
        if s:
            s.sort(key=lambda p: p.t)
            segs.append(s)
    track.segments = sorted(segs, key=lambda s: s[0].t)
    if track.count > MAX_POINTS:
        raise GpxError(f"Parcours trop long ({track.count} points ; {MAX_POINTS} au plus).")
    track.name = names[0] if names else os.path.splitext(os.path.basename(path))[0]
    if not track.segments:
        raise GpxError("Ce fichier GPX ne contient aucun point horodaté : impossible de dater les photos."
                       + (f" ({track.skipped} points sans heure ignorés.)" if track.skipped else ""))
    return track


# -- heure des photos -------------------------------------------------------------------------
def _text(v) -> str:
    if isinstance(v, bytes):
        v = v.decode("ascii", "replace")
    return str(v or "").strip().strip("\x00").strip()


def parse_exif_time(text, subsec=None) -> Optional[_dt.datetime]:
    """« 2026:07:14 10:12:33 » (et ses fractions de seconde) en heure locale sans fuseau ; None si illisible."""
    t = _text(text)
    m = re.match(r"^(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?", t)
    if not m:
        return None
    try:
        d = _dt.datetime(*(int(x or 0) for x in m.groups()))
    except ValueError:
        return None                    # « 0000:00:00 00:00:00 » et autres dates vides
    sub = _text(subsec)
    if sub.isdigit():
        d += _dt.timedelta(seconds=float("0." + sub))
    return d


def parse_offset_text(text) -> Optional[int]:
    """« +02:00 » (OffsetTimeOriginal) en secondes ; None si absent ou illisible."""
    m = re.match(r"^\s*([+-])(\d{2}):?(\d{2})\s*$", _text(text))
    if not m:
        return None
    v = int(m.group(2)) * 3600 + int(m.group(3)) * 60
    return -v if m.group(1) == "-" else v


def parse_offset(text) -> int:
    """Décalage de l'appareil saisi par l'utilisateur : « 75 », « -1:30 » (min:s), « +1:00:00 » (h:min:s).
    Lève ValueError si illisible."""
    t = str(text or "").strip().replace("−", "-").replace(" ", "")
    if not t:
        return 0
    sign = -1 if t.startswith("-") else 1
    t = t.lstrip("+-")
    parts = t.split(":")
    if not 1 <= len(parts) <= 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"Décalage illisible : « {text} » (exemples : 90, -1:30, +1:00:00).")
    nums = [int(p) for p in parts]
    if len(parts) > 1 and any(n >= 60 for n in nums[1:]):
        raise ValueError("Minutes et secondes doivent être inférieures à 60.")
    secs = 0
    for n in nums:
        secs = secs * 60 + n
    if secs > 48 * 3600:
        raise ValueError("Décalage invraisemblable (48 heures au plus).")
    return sign * secs


def format_offset(secs: int) -> str:
    s = "-" if secs < 0 else "+"
    a = abs(int(secs))
    return f"{s}{a // 3600}:{a % 3600 // 60:02d}:{a % 60:02d}"


def get_zone(name: str = DEFAULT_ZONE):
    if zoneinfo is None:
        raise ValueError("Les fuseaux horaires nommés ne sont pas disponibles sur ce système.")
    try:
        return zoneinfo.ZoneInfo(name)
    except Exception:
        raise ValueError(f"Fuseau horaire inconnu : « {name} ».") from None


@dataclass
class PhotoTime:
    local: Optional[_dt.datetime] = None     # heure lue dans la photo (sans fuseau)
    utc: Optional[float] = None              # heure retenue, corrigée du décalage de l'appareil
    source: str = ""                         # « décalage de l'appareil (+02:00) » ou « fuseau Europe/Paris »
    field: str = ""                          # champ EXIF lu
    ambiguous: str = ""                      # raison si l'heure ne peut pas être tranchée
    error: str = ""


def to_utc(local: _dt.datetime, zone, offset_s: int = 0, exif_offset: Optional[int] = None) -> PhotoTime:
    """Heure locale de l'appareil → secondes UTC. ``offset_s`` corrige l'horloge de l'appareil."""
    pt = PhotoTime(local=local)
    true_local = local + _dt.timedelta(seconds=offset_s)
    if exif_offset is not None:
        pt.utc = true_local.replace(tzinfo=_dt.timezone(_dt.timedelta(seconds=exif_offset))).timestamp()
        pt.source = f"décalage noté par l'appareil ({format_offset(exif_offset)[:-3]})"
        return pt
    a = true_local.replace(tzinfo=zone, fold=0)
    b = true_local.replace(tzinfo=zone, fold=1)
    pt.source = f"fuseau {getattr(zone, 'key', str(zone))}"
    if a.utcoffset() != b.utcoffset():
        back = a.astimezone(_dt.timezone.utc).astimezone(zone).replace(tzinfo=None)
        if back != true_local:
            pt.ambiguous = ("heure inexistante (passage à l'heure d'été) : l'horloge de l'appareil n'a peut-être "
                            "pas changé d'heure")
        else:
            pt.ambiguous = "heure en double (passage à l'heure d'hiver) : impossible de savoir laquelle"
        return pt
    pt.utc = a.timestamp()
    return pt


def read_photo_time(path: str) -> tuple[Optional[_dt.datetime], Optional[int], str, str]:
    """(heure locale, décalage noté par l'appareil, champ lu, erreur) d'après l'EXIF. Lecture seule."""
    try:
        from PIL import Image
    except ImportError:
        return None, None, "", "Pillow est absent."
    import warnings
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with Image.open(path) as im:
                ex = im.getexif()
                sub = ex.get_ifd(0x8769) if ex else {}
    except Exception as exc:
        return None, None, "", f"fichier illisible par Pillow ({str(exc)[:80]})"
    for tag, sstag, otag, name in ((0x9003, 0x9291, 0x9011, "DateTimeOriginal"),
                                   (0x9004, 0x9292, 0x9012, "DateTimeDigitized")):
        d = parse_exif_time(sub.get(tag), sub.get(sstag)) if sub else None
        if d is not None:
            return d, parse_offset_text(sub.get(otag)), name, ""
    return None, None, "", "aucune heure de prise de vue (DateTimeOriginal)"


def _gps_of(path: str) -> Optional[tuple]:
    try:
        from PIL import Image
        with Image.open(path) as im:
            g = im.getexif().get_ifd(0x8825)
    except Exception:
        return None
    if 2 not in g or 4 not in g:
        return None

    def dec(dms, ref):
        try:
            d, m, s = (float(x) for x in dms)
        except (TypeError, ValueError):
            return None
        v = d + m / 60 + s / 3600
        return -v if _text(ref).upper().startswith(("S", "W")) else v
    lat, lon = dec(g.get(2), g.get(1)), dec(g.get(4), g.get(3))
    return (lat, lon) if lat is not None and lon is not None else None


def is_jpeg(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(3) == JPEG_MAGIC
    except OSError:
        return False


# -- position ---------------------------------------------------------------------------------
@dataclass(frozen=True)
class Match:
    status: str                    # INTERPOLEE, PROCHE ou HORS
    lat: Optional[float] = None
    lon: Optional[float] = None
    ele: Optional[float] = None
    gap: Optional[float] = None    # secondes jusqu'au point le plus proche du parcours
    span: Optional[float] = None   # écart entre les deux points encadrants (interpolation)


def _lerp_lon(a: float, b: float, f: float) -> float:
    d = b - a
    if d > 180:
        d -= 360
    elif d < -180:
        d += 360
    v = a + d * f
    return (v + 180) % 360 - 180 if not -180 <= v <= 180 else v


def locate(track: Track, t: float, max_gap: float = DEFAULT_MAX_GAP, nearest: float = DEFAULT_NEAREST) -> Match:
    """Position du parcours à l'heure ``t`` (secondes UTC)."""
    best: Optional[tuple] = None           # (écart, point) le plus proche, tous segments confondus
    for seg in track.segments:
        if seg[0].t <= t <= seg[-1].t:
            i = bisect.bisect_left(seg, t, key=lambda p: p.t)
            if i < len(seg) and seg[i].t == t:
                p = seg[i]
                return Match(INTERPOLEE, p.lat, p.lon, p.ele, 0.0, 0.0)
            p0, p1 = seg[i - 1], seg[i]
            span = p1.t - p0.t
            gap = min(t - p0.t, p1.t - t)
            if span <= max_gap:
                f = (t - p0.t) / span if span > 0 else 0.0
                ele = p0.ele + (p1.ele - p0.ele) * f if p0.ele is not None and p1.ele is not None else \
                    (p0.ele if f < 0.5 else p1.ele)
                return Match(INTERPOLEE, p0.lat + (p1.lat - p0.lat) * f, _lerp_lon(p0.lon, p1.lon, f), ele, gap, span)
            cand = (t - p0.t, p0) if t - p0.t <= p1.t - t else (p1.t - t, p1)
        else:
            cand = (seg[0].t - t, seg[0]) if t < seg[0].t else (t - seg[-1].t, seg[-1])
        if best is None or cand[0] < best[0]:
            best = cand
    if best is None:
        return Match(HORS)
    gap, p = best
    if gap <= nearest:
        return Match(PROCHE, p.lat, p.lon, p.ele, gap)
    return Match(HORS, gap=gap)


# -- propositions pour des photos ------------------------------------------------------------
@dataclass
class Proposal:
    path: str
    local: Optional[_dt.datetime] = None
    utc: Optional[float] = None
    source: str = ""
    status: str = SANS_DATE
    lat: Optional[float] = None
    lon: Optional[float] = None
    ele: Optional[float] = None
    gap: Optional[float] = None
    reason: str = ""
    jpeg: bool = False
    current: Optional[tuple] = None    # (lat, lon) déjà dans la photo

    @property
    def name(self) -> str:
        return os.path.basename(self.path)

    @property
    def located(self) -> bool:
        return self.status in LOCATED

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)


def read_photo(path: str) -> tuple:
    """Tout ce qu'il faut lire dans une photo, une seule fois : (heure locale, décalage noté, champ, erreur,
    JPEG ?, position actuelle). Lecture seule."""
    local, exoff, fld, err = read_photo_time(path)
    jpeg = is_jpeg(path)
    current = _gps_of(path) if jpeg or local is not None else None
    return local, exoff, fld, err, jpeg, current


def propose(track: Track, paths: Iterable[str], zone_name: str = DEFAULT_ZONE, offset_s: int = 0,
            max_gap: float = DEFAULT_MAX_GAP, nearest: float = DEFAULT_NEAREST,
            use_exif_offset: bool = True, cache: Optional[dict] = None) -> list[Proposal]:
    """Une proposition par photo, dans l'ordre de prise de vue. Lecture seule.
    ``cache`` : {chemin: read_photo(chemin)}, rempli au besoin, pour recalculer sans relire les fichiers
    après un changement de réglage."""
    zone = get_zone(zone_name)
    out = []
    for path in paths:
        info = cache.get(path) if cache is not None else None
        if info is None:
            info = read_photo(path)
            if cache is not None:
                cache[path] = info
        local, exoff, _field, err, jpeg, current = info
        pr = Proposal(path, local=local, jpeg=jpeg, current=current)
        if local is None:
            pr.status, pr.reason = SANS_DATE, err
            out.append(pr)
            continue
        pt = to_utc(local, zone, offset_s, exoff if use_exif_offset else None)
        pr.source = pt.source
        if pt.ambiguous:
            pr.status, pr.reason = AMBIGUE, pt.ambiguous
            out.append(pr)
            continue
        pr.utc = pt.utc
        m = locate(track, pt.utc, max_gap, nearest)
        pr.status, pr.gap = m.status, m.gap
        if m.status in LOCATED:
            pr.lat, pr.lon, pr.ele = m.lat, m.lon, m.ele
        else:
            pr.reason = (f"à {format_duration(m.gap)} du point le plus proche" if m.gap is not None else "")
        out.append(pr)
    out.sort(key=lambda p: (p.utc is None, p.utc or 0, p.local or _dt.datetime.min, p.name))
    return out


ZONE_CHOICES = ("Europe/Paris", "UTC", "Europe/London", "Europe/Lisbon", "Atlantic/Canary", "Europe/Athens",
                "America/New_York", "America/Montreal", "America/Los_Angeles", "Asia/Tokyo", "Australia/Sydney")


def outline(track: Track, max_points: int = 20000) -> list[list[tuple[float, float]]]:
    """Le parcours allégé pour l'affichage (un point sur n), segment par segment, extrémités gardées."""
    step = max(1, math.ceil(track.count / max(2, max_points)))
    out = []
    for seg in track.segments:
        pts = [(p.lat, p.lon) for p in seg[::step]]
        last = seg[-1]
        if pts[-1] != (last.lat, last.lon):
            pts.append((last.lat, last.lon))
        out.append(pts)
    return out


def summary(props: list[Proposal]) -> dict:
    out = {k: 0 for k in STATUS_LABELS}
    for p in props:
        out[p.status] = out.get(p.status, 0) + 1
    return out


def offset_hint(track: Track, props: list[Proposal], max_gap: float = DEFAULT_MAX_GAP,
                nearest: float = DEFAULT_NEAREST) -> Optional[int]:
    """Si un décalage d'une ou deux heures localise nettement plus de photos, le renvoie (secondes) : signe
    d'un appareil resté à l'heure d'hiver, ou réglé sur l'heure d'un autre pays. Sinon None."""
    timed = [p for p in props if p.utc is not None]
    if not timed:
        return None
    base = sum(1 for p in timed if p.located)
    best, best_n = None, base
    for h in (-2, -1, 1, 2):
        n = sum(1 for p in timed if locate(track, p.utc + h * 3600, max_gap, nearest).status in LOCATED)
        if n > best_n:
            best, best_n = h * 3600, n
    if best is not None and best_n >= max(2, base * 2) and best_n >= len(timed) // 2:
        return best
    return None


def format_duration(secs: Optional[float]) -> str:
    if secs is None:
        return "—"
    s = int(round(abs(secs)))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min {s % 60:02d} s"
    if s < 86400 * 2:
        return f"{s // 3600} h {s % 3600 // 60:02d} min"
    return f"{s // 86400} jours"


def photos_in(folder: str, recursive: bool = True) -> list[str]:
    """Photos d'un dossier (essai en ligne de commande). Ignore les fichiers et dossiers cachés, donc les
    temporaires d'iphotor, et les dossiers de sauvegarde d'iphotor. Lecture seule."""
    out = []
    for d, dirs, files in os.walk(folder):
        dirs[:] = sorted(x for x in dirs if not x.startswith("."))
        if os.path.isfile(os.path.join(d, ".iphotor-sauvegardes")):
            dirs[:] = []
            continue
        for f in sorted(files):
            if not f.startswith(".") and os.path.splitext(f)[1].lower() in PHOTO_EXTS:
                out.append(os.path.join(d, f))
        if not recursive:
            break
    return out


def report_lines(track: Track, props: list[Proposal], zone_name: str, offset_s: int,
                 max_gap: float = DEFAULT_MAX_GAP, nearest: float = DEFAULT_NEAREST) -> list[str]:
    """Rapport texte (essai en ligne de commande)."""
    zone = get_zone(zone_name)

    def loc(ts):
        return _dt.datetime.fromtimestamp(ts, zone).strftime("%d/%m/%Y %H:%M:%S") if ts is not None else "—"
    lines = [f"Parcours : {track.name} — {track.count} points, {len(track.segments)} segment(s)"
             + (f", {track.skipped} point(s) ignoré(s)" if track.skipped else ""),
             f"  du {loc(track.start)} au {loc(track.end)} (heure de {zone_name})",
             f"Réglages : fuseau {zone_name}, décalage de l'appareil {format_offset(offset_s)}, "
             f"interpolation jusqu'à {format_duration(max_gap)} entre deux points, "
             f"point le plus proche jusqu'à {format_duration(nearest)}", ""]
    for p in props:
        taken = p.local.strftime("%d/%m/%Y %H:%M:%S") if p.local else "—"
        pos = f"{p.lat:.6f}, {p.lon:.6f}" if p.located else "—"
        if p.located and p.ele is not None:
            pos += f" ({p.ele:.0f} m)"
        extra = []
        if p.located and p.gap:
            extra.append(f"écart {format_duration(p.gap)}")
        if p.reason:
            extra.append(p.reason)
        if p.current:
            extra.append("déjà localisée")
        if not p.jpeg:
            extra.append("pas un JPEG : lecture seule")
        lines.append(f"  {p.name:<34} {taken:<19}  {p.status_label:<21} {pos:<30} {'; '.join(extra)}")
    s = summary(props)
    lines += ["", "Bilan : " + ", ".join(f"{STATUS_LABELS[k].lower()} {v}" for k, v in s.items() if v)]
    hint = offset_hint(track, props, max_gap, nearest)
    if hint is not None:
        lines.append(f"Conseil : avec un décalage de {format_offset(hint)}, nettement plus de photos tombent sur le "
                     "parcours (appareil resté à l'heure d'hiver, ou réglé sur l'heure d'un autre pays ?).")
    lines.append("Rien n'a été écrit : cet essai ne fait que lire le parcours et les photos.")
    return lines
