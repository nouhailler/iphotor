"""Catalogues de démonstration (images générées, aucune photo réelle) : un catalogue par modèle.

  python3 tests/demo_catalogues.py <dossier> [formats…]   → <dossier>/sources, projets.sqlite3, catalogues/…

Sélection variée de 16 photos : quatre pays, plusieurs régions et villes, deux années, des EXIF complets
et incomplets, une photo sans date, une photo sans coordonnées ni lieu. Les informations (titre,
réglages, lieu) sont celles qu'iphotor aurait trouvées dans ses index : elles sont données ici
directement, sans GeoNames ni bibliothèque.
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
from iphotorlib.documents import catalogue  # noqa: E402

CANON = {"make": "Canon", "model": "Canon EOS 450D", "lens": "EF-S 18-55mm f/3.5-5.6", "focal": 35.0,
         "focal35": 56.0, "aperture": 8.0, "exposure": 1 / 250, "iso": 100}
NIKON = {"make": "NIKON CORPORATION", "model": "NIKON D7000", "lens": "AF-S 50mm f/1.8G", "focal": 50.0,
         "focal35": 75.0, "aperture": 1.8, "exposure": 1 / 60, "iso": 800}
PHONE = {"make": "Apple", "model": "iPhone 12", "focal": 4.2, "aperture": 1.6, "iso": 32}   # sans objectif ni vitesse

PHOTOS = [  # (date, lat, lon, pays, région, ville, réglages, titre, commentaire)
    (dt.datetime(2010, 7, 3, 9, 0), 45.8992, 6.1294, "France", "Auvergne-Rhône-Alpes", "Annecy", CANON,
     "Le lac au matin", "Brume sur le lac."),
    (dt.datetime(2010, 7, 3, 14, 30), 45.8590, 6.2160, "France", "Auvergne-Rhône-Alpes", "Talloires", CANON,
     "Talloires", ""),
    (dt.datetime(2010, 7, 4, 10, 0), 45.9237, 6.8694, "France", "Auvergne-Rhône-Alpes", "Chamonix", CANON,
     "Chamonix", "Vue sur le massif."),
    (dt.datetime(2010, 7, 4, 13, 0), 45.9300, 6.9170, "France", "Auvergne-Rhône-Alpes", "Chamonix", CANON,
     "La Mer de Glace", ""),
    (dt.datetime(2010, 7, 6, 11, 0), 46.2044, 6.1432, "Suisse", "Genève", "Genève", NIKON, "Le jet d'eau", ""),
    (dt.datetime(2010, 7, 6, 16, 0), 46.5197, 6.6323, "Suisse", "Vaud", "Lausanne", NIKON, "", "Les quais."),
    (dt.datetime(2010, 7, 7, 9, 30), 46.4312, 6.9107, "Suisse", "Vaud", "Montreux", NIKON, "Château de Chillon", ""),
    (dt.datetime(2011, 8, 5, 10, 0), 43.2965, 5.3698, "France", "Provence-Alpes-Côte d'Azur", "Marseille", PHONE,
     "Le Vieux-Port", ""),
    (dt.datetime(2011, 8, 5, 17, 0), 43.2140, 5.5370, "France", "Provence-Alpes-Côte d'Azur", "Cassis", PHONE,
     "Cassis", "Fin de journée."),
    (dt.datetime(2011, 8, 6, 15, 0), 43.9493, 4.8055, "France", "Provence-Alpes-Côte d'Azur", "Avignon", PHONE,
     "Le palais des Papes", ""),
    (dt.datetime(2011, 9, 12, 12, 0), 43.7696, 11.2558, "Italie", "Toscane", "Florence", NIKON, "Le Duomo", ""),
    (dt.datetime(2011, 9, 13, 10, 0), 43.3188, 11.3308, "Italie", "Toscane", "Sienne", NIKON, "Piazza del Campo", ""),
    (dt.datetime(2011, 9, 15, 18, 0), 45.4408, 12.3155, "Italie", "Vénétie", "Venise", {}, "Venise", "EXIF absents."),
    (dt.datetime(2011, 9, 16, 9, 0), 38.7223, -9.1393, "Portugal", "Lisbonne", "Lisbonne", PHONE, "", ""),
    (dt.datetime(2011, 9, 17, 9, 0), None, None, "", "", "", CANON, "Sans position", "Photo sans coordonnées."),
    (None, 41.1579, -8.6291, "Portugal", "Porto", "Porto", PHONE, "Sans date", "Photo sans date de prise de vue."),
]


def items(src: str) -> list:
    out = []
    for i, (when, lat, lon, country, region, city, ex, title, comment) in enumerate(PHOTOS):
        size = (900, 1300) if i % 4 == 1 else (1400, 930)
        path = write_jpeg(os.path.join(src, f"P{i:03d}.jpg"), seed=100 + i, size=size,
                          when=when or dt.datetime(2000, 1, 1), gps=(lat, lon) if lat is not None else None)
        info = dict(ex, title=title, comment=comment, width=size[0], height=size[1])
        if country:
            info.update(country=country, region=region, city=city)
        out.append({"scope": "fichiers", "key": path, "path": path, "filename": os.path.basename(path),
                    "size": os.path.getsize(path), "ts": when.timestamp() if when else None, "lat": lat, "lon": lon,
                    "info": info})
    return out


def build(out: str) -> dict:
    src = os.path.join(out, "sources")
    store = projets.Projets(os.path.join(out, "projets.sqlite3"))
    base = items(src)
    cats = {}
    for t in catalogue.TEMPLATE_ORDER:
        opts = catalogue.template_options(t, {"intro": "Catalogue de démonstration : images générées, "
                                                       "aucune photo réelle.",
                                              "footer": f"Démonstration iphotor — modèle {catalogue.TEMPLATES[t]['label']}"})
        cats[t] = store.create_catalogue(f"Catalogue {catalogue.TEMPLATES[t]['label'].lower()}", base, opts)
    # une variante : paysage, sans couverture, photos numérotées, une photo écartée, une légende propre
    cid = store.create_catalogue("Classique paysage", base, catalogue.template_options("classique", {
        "landscape": True, "cover": False, "number_photos": True, "columns": 4}))
    store.set_catalogue_excluded(cid, "fichiers", base[1]["key"], True)
    store.set_catalogue_caption(cid, "fichiers", base[0]["key"], "Légende propre au catalogue")
    store.move_in_catalogue(cid, "fichiers", base[4]["key"], -4)
    cats["paysage"] = cid
    return {"store": store, "catalogues": cats, "sources": src}


def export_all(demo: dict, out: str, formats=("html", "odt", "docx", "pdf"), tile_dir=None) -> dict:
    store = demo["store"]
    res = {}
    os.makedirs(os.path.join(out, "catalogues"), exist_ok=True)
    for name, cid in demo["catalogues"].items():
        cat = store.catalogue(cid)
        photos = store.catalogue_photos(cid, include_excluded=False)
        for fmt in formats:
            dest = os.path.join(out, "catalogues", name if fmt == "html" else f"{name}.{fmt}")
            res[(name, fmt)] = catalogue.export(cat, photos, fmt, dest, tile_dir)
    return res


if __name__ == "__main__":
    target = os.path.abspath(sys.argv[1])
    fmts = tuple(sys.argv[2:]) or ("html", "odt", "docx", "pdf")
    d = build(target)
    for (name, fmt), r in export_all(d, target, fmts).items():
        print(name, fmt, r["path"], f"{r['prepared']}/{r['photos']} photos")
