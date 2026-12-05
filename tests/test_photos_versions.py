"""Bibliothèques Photos 5 à 10 : une bibliothèque synthétique par version, mêmes vérifications pour toutes.

Lancement : python3 tests/test_photos_versions.py
"""

from __future__ import annotations

import os
import plistlib
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="iphotor_versions_")
for var, sub in (("XDG_CACHE_HOME", "cache"), ("XDG_DATA_HOME", "data"), ("XDG_CONFIG_HOME", "config")):
    os.environ[var] = os.path.join(TMP, sub)

import iphotor as ip  # noqa: E402
from fixtures import PHOTOS_SCHEMAS, build_photos_version  # noqa: E402
from helpers import diff, snapshot  # noqa: E402
from iphotorlib import applemeta, photos5  # noqa: E402

MACOS = {5: "Catalina", 6: "Big Sur", 7: "Monterey", 8: "Ventura", 9: "Sonoma", 10: "Sequoia"}


class Unarchive(unittest.TestCase):
    def test_keyed_archive(self):
        from fixtures import revgeo
        info = applemeta.unarchive(revgeo("Lyon", None, "France"))
        self.assertEqual(info["$class"], "PLRevGeoLocationInfo")
        self.assertEqual(info["postalAddress"]["_city"], "Lyon")
        self.assertIsNone(info["postalAddress"]["_state"])
        self.assertEqual(applemeta.place_label(info), "Lyon, France")
        self.assertEqual(applemeta.place_label(None), "")
        self.assertEqual(applemeta.unarchive(plistlib.dumps({"a": 1}, fmt=plistlib.FMT_BINARY)), {"a": 1})


class VersionDetection(unittest.TestCase):
    def test_model_mapping(self):
        self.assertEqual(photos5.version_from_model(13703), 5)
        self.assertEqual(photos5.version_from_model(18200), 10)
        self.assertIsNone(photos5.version_from_model(None))
        self.assertIsNone(photos5.version_from_model(9000))
        self.assertIn("non vérifiée", photos5.version_label(11))
        self.assertEqual(photos5.version_label(None, "ZGENERICASSET"), "Photos 5")


class PhotosVersions(unittest.TestCase):
    def check_version(self, v: int) -> None:
        lib = build_photos_version(os.path.join(TMP, f"v{v}"), v)
        before = snapshot(lib)
        self.assertEqual(ip.library_kind(lib), ip.LIB_PHOTOS_NEW)
        lm = ip.LibraryManager(lib)
        cm = ip.CacheManager(lm)
        cm.ensure_dirs()
        stats = cm.build()
        meta = cm.read_meta()
        # Version exacte lue dans Z_METADATA
        self.assertTrue(meta["app_version"].startswith(f"Photos {v} ("), meta["app_version"])
        self.assertIn(MACOS[v], meta["app_version"])
        self.assertIn(f"Photos {v} · ", ip.library_status(lib))
        # 20 éléments − 1 masqué − 1 à la corbeille
        self.assertEqual(stats["photos"], 18)
        self.assertIn("masqué", meta["warnings"])
        con = cm.connect()
        am, pm = ip.AlbumManager(con), ip.PhotoManager(con)
        albums = {a.name: a for a in am._albums.values()}
        self.assertEqual(albums["Anniversaires"].parent_id, albums["Famille"].id)
        self.assertNotIn("Récents (intelligent)", albums)
        alb = pm.page(ip.View("album", album_id=albums["Anniversaires"].id), 0, 10)
        self.assertEqual([p.id for p in alb], [9, 10, 11])         # masquée et corbeille écartées
        self.assertEqual(alb[0].caption, "Gâteau")
        self.assertEqual(alb[0].comment, "Dîner sur la terrasse")
        self.assertEqual(alb[0].filename, "IMG_7009.HEIC")
        self.assertEqual(pm.count(ip.View("album", album_id=albums["Favoris"].id)), 2)
        self.assertIn("Lyon", albums)
        # Original seulement dans iCloud : aperçu local affiché, rien de « introuvable »
        p3 = pm.get(3)
        path, origin = lm.find_display_file(p3, for_thumbnail=False)
        self.assertTrue(path and "derivatives" in path, path)
        self.assertTrue(lm.original_exists(p3))
        self.assertFalse(lm.original_exists(pm.get(4)))           # ni original ni aperçu
        cloud = albums["Originaux dans iCloud"]
        self.assertEqual(sorted(p.id for p in pm.page(ip.View("album", album_id=cloud.id), 0, 10)), [3, 4])
        # Retouchée : le rendu est affiché, l'original reste accessible
        p5 = pm.get(5)
        self.assertIn("renders", p5.image_path)
        self.assertIn("originals", p5.original_path)
        self.assertEqual(pm.get(8).media_type, "Movie")
        # Photothèque partagée (Photos 8 et plus)
        if PHOTOS_SCHEMAS[v]["share"]:
            shared = albums["Photothèque partagée"]
            self.assertEqual(sorted(p.id for p in pm.page(ip.View("album", album_id=shared.id), 0, 10)), [6, 7])
        else:
            self.assertNotIn("Photothèque partagée", albums)
        guid9, guid10 = pm.get(9).guid, pm.get(10).guid
        # Coordonnées GPS de la base Photos (masquée, −180 et 0,0 écartées)
        gps = dict((r[0], (r[1], r[2])) for r in con.execute("SELECT photo_id, lat, lon FROM photo_gps"))
        self.assertEqual(sorted(gps), [3, 9, 10])
        self.assertAlmostEqual(gps[3][0], 45.7640)
        self.assertEqual(meta["gps_count"], "3")
        con.close()
        self.assertEqual(ip.verify(lm, cm), 0)
        # Mots-clés et personnes (Outils › Informations Apple)
        res = applemeta.import_terms(lib, cm.cache_dir, [lib])
        self.assertEqual(res.sources, ["database/Photos.sqlite"])   # séparateur « / » sur tous les systèmes
        self.assertIn((guid9, "Plage"), res.keywords)
        self.assertIn((guid10, "Coucher de soleil"), res.keywords)
        self.assertEqual(len(res.keywords), 3)                      # le mot-clé de la photo masquée est sans objet
        self.assertIn((guid9, "Alice Martin"), res.persons)
        self.assertIn((guid9, "Bruno"), res.persons)               # nom d'affichage à défaut de nom complet
        self.assertEqual({n for _k, n in res.persons}, {"Alice Martin", "Bruno"})
        # Lieux (géocodage inverse de Photos) : adresse postale, sinon lieux du mapItem
        self.assertEqual(sorted(res.places), sorted([(guid9, "Lyon, Auvergne-Rhône-Alpes, France"),
                                                     (guid10, "Vieux Lyon, France")]))
        self.assertTrue(any("illisible" in n for n in res.notes), res.notes)
        # Lecture seule
        self.assertEqual(diff(before, snapshot(lib)), [])


for _v in sorted(PHOTOS_SCHEMAS):
    setattr(PhotosVersions, f"test_photos_{_v}", (lambda v: lambda self: self.check_version(v))(_v))


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
