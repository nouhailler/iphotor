"""Deux voyages de démonstration (images générées, aucune photo réelle) et leurs carnets exportés.

  python3 tests/demo_carnets.py <dossier>        → <dossier>/sources, projets.sqlite3, carnets/…

Voyage 1 « Savoie, juillet 2010 » : 3 journées géolocalisées, textes, légendes, une photo écartée.
Voyage 2 « Provence » : 2 journées dont des photos SANS coordonnées (gardées dans leur journée) et une
photo sans date (section « Sans date »).
"""

from __future__ import annotations

import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from helpers import write_jpeg  # noqa: E402

from iphotorlib import projets  # noqa: E402
from iphotorlib.documents import carnet  # noqa: E402

SAVOIE = [  # (jour, heure, lat, lon, légende)
    (3, 9.0, 45.8992, 6.1294, "Le lac d'Annecy au matin"), (3, 9.2, 45.8995, 6.1297, ""),
    (3, 14.5, 45.8590, 6.2160, "Talloires"), (3, 16.0, 45.8070, 6.2190, ""),
    (4, 10.0, 45.9237, 6.8694, "Chamonix"), (4, 12.5, 45.8780, 6.8870, "Montée vers le Montenvers"),
    (4, 13.0, 45.9300, 6.9170, "La Mer de Glace"),
    (5, 11.0, 45.5640, 5.9170, "Chambéry"), (5, 15.0, 45.6890, 5.9160, "Aix-les-Bains"),
]
PROVENCE = [
    (dt.datetime(2011, 8, 5, 10), 43.2965, 5.3698, "Le Vieux-Port"),
    (dt.datetime(2011, 8, 5, 12), None, None, "Déjeuner (sans GPS)"),
    (dt.datetime(2011, 8, 5, 17), 43.2140, 5.5370, "Cassis"),
    (dt.datetime(2011, 8, 6, 9), None, None, "Marché (sans GPS)"),
    (dt.datetime(2011, 8, 6, 15), 43.9493, 4.8055, "Avignon"),
    (None, None, None, "Photo sans date"),
]


def build(out: str) -> dict:
    src = os.path.join(out, "sources")
    store = projets.Projets(os.path.join(out, "projets.sqlite3"))
    items = []
    for i, (day, hour, lat, lon, cap) in enumerate(SAVOIE):
        when = dt.datetime(2010, 7, day, int(hour), int((hour % 1) * 60))
        path = write_jpeg(os.path.join(src, "savoie", f"IMG_{i:03d}.jpg"), seed=i, size=(1200, 800),
                          when=when, gps=(lat, lon))
        items.append({"scope": "fichiers", "key": path, "path": path, "filename": os.path.basename(path),
                      "ts": when.timestamp(), "lat": lat, "lon": lon, "caption": cap,
                      "exif": "Canon EOS 450D · 50 mm · f/2,8 · 1/125 s · ISO 200"})
    v1 = store.create("Savoie, juillet 2010", items, "Trois jours entre lacs et montagnes.")
    store.set_day(v1, "2010-07-03", "Annecy et son lac", "Arrivée le matin.\n\nTour du lac l'après-midi.")
    store.set_day(v1, "2010-07-04", "", "Journée en altitude.")
    store.set_excluded(v1, "fichiers", items[1]["key"], True)
    store.set_options(v1, dict(projets.DEFAULT_OPTIONS, exif=True, per_row=2))
    items = []
    for i, (when, lat, lon, cap) in enumerate(PROVENCE):
        path = write_jpeg(os.path.join(src, "provence", f"DSC_{i:03d}.jpg"), seed=40 + i,
                          size=(800, 1200) if i % 2 else (1200, 800),
                          when=when or dt.datetime(2011, 1, 1), gps=(lat, lon) if lat is not None else None)
        items.append({"scope": "fichiers", "key": path, "path": path, "filename": os.path.basename(path),
                      "ts": when.timestamp() if when else None, "lat": lat, "lon": lon, "caption": cap})
    v2 = store.create("Provence", items)
    store.set_options(v2, dict(projets.DEFAULT_OPTIONS, per_row=3))
    return {"store": store, "voyages": (v1, v2), "sources": src}


def export_all(demo: dict, out: str, tile_dir: str, formats=("html", "odt", "docx", "pdf")) -> dict:
    store = demo["store"]
    res = {}
    os.makedirs(os.path.join(out, "carnets"), exist_ok=True)
    for vid in demo["voyages"]:
        v = store.get(vid)
        days = store.days(vid)
        for fmt in formats:
            name = f"voyage{vid}"
            dest = os.path.join(out, "carnets", name if fmt == "html" else f"{name}.{fmt}")
            res[(vid, fmt)] = carnet.export(v, days, fmt, dest, tile_dir)
    return res


if __name__ == "__main__":
    target = os.path.abspath(sys.argv[1])
    d = build(target)
    tiles = os.path.join(os.path.expanduser("~"), ".cache", "photoexplorer_iphoto", "tuiles")
    for (vid, fmt), r in export_all(d, target, tiles).items():
        print(vid, fmt, r["path"], f"{r['prepared']}/{r['photos']} photos", {k: (m["tiles"], m["missing"])
                                                                           for k, m in r["maps"].items()})
