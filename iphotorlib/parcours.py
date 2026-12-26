"""Export du parcours (4.1.1) : l'itinéraire affiché dans la carte, enregistré en GPX, KML ou KMZ.

Un nouveau fichier, à l'emplacement choisi par l'utilisateur : rien n'est écrit dans les photothèques ni dans
les dossiers explorés (garde-fou `export.check_destination`), rien n'est envoyé. Le fichier ne contient que
des positions, des heures et des noms d'étapes ; aucune photo, aucun chemin de fichier.

Données : une liste de journées {"label": str, "points": [(lat, lon, ts)], "stops": [(lat, lon, t0, t1, n)]},
dans l'ordre. `ts`, `t0`, `t1` : secondes depuis l'époque (ou None).
"""

from __future__ import annotations

import os
import tempfile
import time
import zipfile
from typing import Iterable, Optional
from xml.sax.saxutils import escape

from . import export as mexport

FORMATS = {".gpx": "GPX", ".kml": "KML", ".kmz": "KMZ"}
KML_COLORS = ["ffcf7236", "ff4f53d9", "ff6a9e2e", "ff1e8ae0", "ffc95b8e", "ffae9a1c", "ff7d47c2", "ff2a7a6b"]


def _iso(ts: Optional[float]) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)) if ts is not None else ""


def _hm(ts: Optional[float]) -> str:
    return time.strftime("%H:%M", time.localtime(ts)) if ts is not None else ""


def _stop_name(k: int, stop: tuple) -> str:
    _la, _lo, t0, t1, n = stop
    when = _hm(t0) + (f"–{_hm(t1)}" if t1 is not None and _hm(t1) != _hm(t0) else "")
    return f"Arrêt {k}" + (f" · {when}" if when else "") + f" · {n} photo{'s' if n > 1 else ''}"


def to_gpx(name: str, days: list, creator: str = "iphotor") -> str:
    """GPX 1.1 : une piste (trk), un segment par journée ; les arrêts en points de passage (wpt)."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<gpx version="1.1" creator="{escape(creator, {chr(34): "&quot;"})}" '
           'xmlns="http://www.topografix.com/GPX/1/1">',
           f"  <metadata><name>{escape(name)}</name></metadata>"]
    k = 0
    for d in days:
        for st in d["stops"]:
            k += 1
            la, lo, t0, _t1, _n = st
            out.append(f'  <wpt lat="{la:.7f}" lon="{lo:.7f}">' + (f"<time>{_iso(t0)}</time>" if t0 is not None else "")
                       + f"<name>{escape(_stop_name(k, st))}</name><desc>{escape(d['label'])}</desc></wpt>")
    out.append(f"  <trk><name>{escape(name)}</name>")
    for d in days:
        if not d["points"]:
            continue
        out.append("    <trkseg>")
        for la, lo, ts in d["points"]:
            out.append(f'      <trkpt lat="{la:.7f}" lon="{lo:.7f}">'
                       + (f"<time>{_iso(ts)}</time>" if ts is not None else "") + "</trkpt>")
        out.append("    </trkseg>")
    out.append("  </trk>")
    out.append("</gpx>")
    return "\n".join(out) + "\n"


def to_kml(name: str, days: list) -> str:
    """KML 2.2 : un tracé (LineString) par journée, aux couleurs de la carte, et un dossier d'arrêts."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<kml xmlns="http://www.opengis.net/kml/2.2">', "<Document>", f"  <name>{escape(name)}</name>"]
    for i, c in enumerate(KML_COLORS):
        out.append(f'  <Style id="j{i}"><LineStyle><color>{c}</color><width>4</width></LineStyle></Style>')
    out.append('  <Style id="arret"><IconStyle><scale>0.8</scale></IconStyle></Style>')
    for i, d in enumerate(days):
        if len(d["points"]) < 2:
            continue
        coords = " ".join(f"{lo:.7f},{la:.7f},0" for la, lo, _ts in d["points"])
        ts = [p[2] for p in d["points"] if p[2] is not None]
        span = (f"<TimeSpan><begin>{_iso(min(ts))}</begin><end>{_iso(max(ts))}</end></TimeSpan>" if ts else "")
        out.append(f"  <Placemark><name>{escape(d['label'])}</name>{span}<styleUrl>#j{i % len(KML_COLORS)}</styleUrl>"
                   f"<LineString><tessellate>1</tessellate><coordinates>{coords}</coordinates></LineString>"
                   "</Placemark>")
    out.append("  <Folder><name>Arrêts</name>")
    k = 0
    for d in days:
        for st in d["stops"]:
            k += 1
            la, lo, t0, _t1, _n = st
            stamp = f"<TimeStamp><when>{_iso(t0)}</when></TimeStamp>" if t0 is not None else ""
            out.append(f"    <Placemark><name>{escape(_stop_name(k, st))}</name>"
                       f"<description>{escape(d['label'])}</description>{stamp}<styleUrl>#arret</styleUrl>"
                       f"<Point><coordinates>{lo:.7f},{la:.7f},0</coordinates></Point></Placemark>")
    out.append("  </Folder>")
    out += ["</Document>", "</kml>"]
    return "\n".join(out) + "\n"


def fmt_of(path: str) -> Optional[str]:
    return FORMATS.get(os.path.splitext(path)[1].lower())


def write(path: str, name: str, days: list, protected: Iterable[str] = ()) -> str:
    """Écrit le parcours au format donné par l'extension (.gpx, .kml, .kmz) : fichier temporaire dans le même
    dossier, puis renommage. Refuse d'écrire dans une source (protected). Renvoie le format."""
    fmt = fmt_of(path)
    if fmt is None:
        raise ValueError("Format inconnu : choisissez un fichier .gpx, .kml ou .kmz.")
    if not any(d["points"] for d in days):
        raise ValueError("Le parcours ne contient aucun point.")
    mexport.check_destination(path, protected)
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".iphotor-parcours-", suffix=".partiel", dir=folder)
    try:
        if fmt == "KMZ":
            os.close(fd)
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("doc.kml", to_kml(name, days))
        else:
            text = to_gpx(name, days) if fmt == "GPX" else to_kml(name, days)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return fmt
