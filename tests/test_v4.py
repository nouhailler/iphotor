"""Tests sans interface des fonctions V4 (étapes 1 et 2). python3 -m unittest discover -s tests -p test_v4.py"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from helpers import snapshot, write_jpeg  # noqa: F401  (helpers place iphotorlib dans le chemin)

from iphotorlib import collections, exifexplorer, metadata, search, tiles, timeline
from PIL import Image


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="iphotor-v4-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


V2_SCHEMA = metadata.SCHEMA.split("CREATE TABLE IF NOT EXISTS photo_place")[0]
for _col in ("flash INTEGER,", "exposure_program INTEGER,", "lens_make TEXT,"):
    V2_SCHEMA = V2_SCHEMA.replace(_col, "")
V2_SCHEMA = V2_SCHEMA.replace("updated REAL,", "updated REAL").replace(
    "xv INTEGER                     -- V4 : version de l'extraction (EXTRACT_VERSION)", "")


def v2_base(path: str) -> None:
    """Base metadata.sqlite3 au schéma 2 (avant la V4)."""
    con = sqlite3.connect(path)
    con.executescript(V2_SCHEMA)
    con.execute("PRAGMA user_version = 2")
    con.commit()
    con.close()


class Migration(TmpCase):
    def test_v2_vers_v3_sans_perte(self):
        p = os.path.join(self.tmp, "metadata.sqlite3")
        v2_base(p)
        con = sqlite3.connect(p)
        con.execute("INSERT INTO photo_meta (key, status, make, sha256, phash, hash_sig) "
                    "VALUES ('k', 'ok', 'Canon', 'abc', 'def', '1:2')")
        con.execute("INSERT INTO apple_terms VALUES ('k', 'keyword', 'Mer', 'mer')")
        con.commit()
        con.close()
        idx = metadata.MetadataIndex(p)
        c = idx.connect()
        try:
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 3)
            r = c.execute("SELECT make, sha256, phash, flash, xv FROM photo_meta WHERE key = 'k'").fetchone()
            self.assertEqual(tuple(r), ("Canon", "abc", "def", None, None))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM apple_terms").fetchone()[0], 1)
            c.execute("SELECT * FROM photo_place").fetchall()
        finally:
            c.close()

    def test_migrate_file_avant_attach(self):
        p = os.path.join(self.tmp, "metadata.sqlite3")
        v2_base(p)
        con = sqlite3.connect(":memory:")
        search.attach_meta(con, p)
        con.execute("SELECT flash, lens_make FROM md.photo_meta").fetchall()
        con.execute("SELECT * FROM md.photo_place").fetchall()
        con.close()

    def test_relecture_progressive(self):
        src = os.path.join(self.tmp, "src")
        img = write_jpeg(os.path.join(src, "a.jpg"))
        before = snapshot(src)
        p = os.path.join(self.tmp, "cache", "metadata.sqlite3")
        os.makedirs(os.path.dirname(p))
        v2_base(p)
        sig = metadata.storage.file_signature(img)
        con = sqlite3.connect(p)
        con.execute("INSERT INTO photo_meta (key, path, sig, status, make) VALUES ('a', ?, ?, 'ok', 'Ancien')",
                    (img, sig))
        con.commit()
        con.close()
        idx = metadata.MetadataIndex(p, protected=[src])
        prog = idx.update([("a", 1, lambda: img)], metadata.IndexProgress(), threading.Event(), total=1)
        self.assertEqual((prog.updated, prog.skipped), (1, 0))       # relue malgré la même signature
        self.assertEqual(idx.get("a")["xv"], metadata.EXTRACT_VERSION)
        prog = idx.update([("a", 1, lambda: img)], metadata.IndexProgress(), threading.Event(), total=1)
        self.assertEqual((prog.updated, prog.skipped), (0, 1))       # puis ignorée
        self.assertEqual(snapshot(src), before)                     # source jamais modifiée


class Extraction(TmpCase):
    def test_flash_programme_fabricant_objectif(self):
        ex = Image.Exif()
        ex[0x010F] = "Canon"
        sub = ex.get_ifd(0x8769)
        sub[0x9209] = 0x19
        sub[0x8822] = 3
        sub[0xA433] = "Canon"
        p = write_jpeg(os.path.join(self.tmp, "f.jpg"), exif=ex)
        d = metadata.extract(p)
        self.assertEqual((d["flash"], d["exposure_program"], d["lens_make"], d["xv"]), (1, 3, "Canon", 3))

    def test_exif_incomplets(self):
        p = write_jpeg(os.path.join(self.tmp, "n.jpg"), no_exif=True)
        d = metadata.extract(p)
        self.assertIsNone(d["flash"])
        self.assertIsNone(d["exposure_program"])


class Groupes(TmpCase):
    def setUp(self):
        super().setUp()
        p = os.path.join(self.tmp, "metadata.sqlite3")
        idx = metadata.MetadataIndex(p)
        c = idx.connect()
        c.executemany("INSERT INTO photo_meta (key, status, make, iso, gps_lat, gps_lon, flash) "
                      "VALUES (?, 'ok', ?, ?, ?, ?, ?)",
                      [("a", "Canon", 3200, 46.2, 6.1, 1), ("b", "Nikon", 100, None, None, 0),
                       ("c", "Sony", 6400, 48.85, 2.35, None)])
        c.commit()
        c.close()
        self.n = idx.fill_places(lambda la, lo: ("Genève", "Genève", "Suisse") if la < 47
                                 else ("Paris", "Île-de-France", "France"), extra=[("b", 45.0, 5.0)])
        self.idx = idx
        self.con = sqlite3.connect(":memory:")
        search.install_functions(self.con)
        search.folder_table(self.con, [], lambda x: x)
        self.con.executemany("INSERT INTO photos VALUES (?, ?, ?, '', 1, 0, 'photo')",
                             [(1, "a", "a.jpg"), (2, "b", "b.jpg"), (3, "c", "c.jpg")])
        search.attach_meta(self.con, p)

    def tearDown(self):
        self.con.close()
        super().tearDown()

    def run_(self, crit):
        c = search.compile_criteria(crit, search.FOLDER)
        return [r[0] for r in self.con.execute(search.build_query(c, search.FOLDER, True), c.params)]

    def test_ancien_format(self):
        self.assertEqual(self.run_({"match": "all", "rules": [{"field": "make", "op": "contains",
                                                               "value": "canon"}]}), [1])

    def test_groupe_ou_dans_et(self):
        crit = {"match": "all", "rules": [
            {"match": "any", "rules": [{"field": "make", "op": "equals", "value": "canon"},
                                       {"field": "make", "op": "equals", "value": "sony"}]},
            {"field": "iso", "op": "gt", "value": "1600"}]}
        self.assertEqual(self.run_(crit), [1, 3])
        self.assertEqual(search.describe(crit),
                         "(Fabricant est canon ou Fabricant est sony) et Sensibilité ISO > 1600")

    def test_groupe_vide_neutre(self):
        crit = {"match": "all", "rules": [{"match": "any", "rules": []}, {"field": "flash", "op": "yes"}]}
        self.assertEqual(self.run_(crit), [1])

    def test_flash_non_exclut_inconnu(self):
        self.assertEqual(self.run_({"match": "all", "rules": [{"field": "flash", "op": "no"}]}), [2])

    def test_profondeur(self):
        crit = {"rules": [{"rules": [{"rules": [{"rules": [{"field": "iso", "op": "known"}]}]}]}]}
        with self.assertRaises(search.CriteriaError):
            search.compile_criteria(crit, search.FOLDER)

    def test_lieux(self):
        self.assertEqual(self.n, 3)                   # b vient des coordonnées de la bibliothèque
        crit = {"match": "any", "rules": [{"field": "country", "op": "equals", "value": "suisse"},
                                          {"field": "city", "op": "contains", "value": "par"}]}
        self.assertEqual(self.run_(crit), [1, 2, 3])
        self.assertEqual(self.run_({"rules": [{"field": "country", "op": "equals", "value": "france"}]}), [3])
        self.assertEqual(self.idx.fill_places(lambda a, b: None, extra=[("b", 45.0, 5.0)]), 0)   # rien à refaire
        self.assertTrue(search.uses_fields(crit, ("country",)))

    def test_zone_gps(self):
        crit = {"match": "all", "rules": [{"field": "lat", "op": "between", "value": "46", "value2": "49"},
                                          {"field": "lon", "op": "between", "value": "2", "value2": "7"}]}
        self.assertEqual(self.run_(crit), [1, 3])


class Explorateur(unittest.TestCase):
    def setUp(self):
        ts = lambda y: dt.datetime(y, 6, 1).timestamp()
        self.recs = [
            {"status": "ok", "make": "Canon", "model": "Canon EOS 5D", "iso": 3200, "focal": 50, "aperture": 1.8,
             "exposure": 1 / 125, "flash": 0, "exposure_program": 3, "date": ts(2018), "filename": "a.jpg"},
            {"status": "ok", "make": "Canon", "model": "Canon EOS 5D", "iso": 100, "focal": 24, "aperture": 8,
             "exposure": 1 / 500, "flash": 1, "exposure_program": 2, "date": ts(2019), "filename": "b.jpg"},
            {"status": "ok", "make": "NIKON CORPORATION", "model": "NIKON D750", "iso": 800, "date": ts(2019),
             "filename": "c.jpg"},
            {"status": "ok", "date": ts(2020), "filename": "d.jpg"},
            {"status": "missing", "filename": "e.jpg"},
        ]

    def test_couverture(self):
        cov = {c["dim"]: (c["known"], c["total"]) for c in exifexplorer.coverage(self.recs)}
        self.assertEqual(cov["camera"], (3, 4))
        self.assertEqual(cov["flash"], (2, 4))
        self.assertEqual(cov["lens"], (0, 4))

    def test_repartition_et_evolution(self):
        r = exifexplorer.explore(self.recs, "camera")
        self.assertEqual([(x["label"], x["count"]) for x in r["rows"]], [("Canon EOS 5D", 2), ("NIKON D750", 1)])
        self.assertEqual((r["known"], r["analysed"]), (3, 4))
        ev = exifexplorer.evolution(r)
        self.assertEqual(ev["years"], [2018, 2019])
        self.assertEqual(ev["series"][0], ("Canon EOS 5D", [100.0, 50.0]))

    def test_ordre_naturel_et_comparaison(self):
        r = exifexplorer.explore(self.recs, "iso")
        self.assertEqual(r["rows"][0]["label"], "≤ 100")
        c = exifexplorer.compare(self.recs, "camera", "Canon EOS 5D", "NIKON D750")
        self.assertEqual(c["sides"]["Canon EOS 5D"]["count"], 2)
        self.assertEqual(len(exifexplorer.matching(self.recs, "flash", "Déclenché")), 1)


class Collections(TmpCase):
    def test_duplication(self):
        st = collections.Collections(os.path.join(self.tmp, "collections.sqlite3"))
        a = st.create("Voyage", "manual")
        st.add(a, [{"scope": "lib", "key": "k1", "path": "/x/1.jpg", "name": "1.jpg"},
                   {"scope": "lib", "key": "k2", "path": "/x/2.jpg", "name": "2.jpg"}])
        b = st.duplicate(a, "Voyage (copie)")
        self.assertEqual([i.key for i in st.items(b)], ["k1", "k2"])
        crit = {"match": "any", "rules": [{"match": "all", "rules": [{"field": "iso", "op": "known"}]}]}
        s = st.create("Smart", "smart", crit)
        s2 = st.duplicate(s, "Smart 2")
        self.assertEqual((st.get(s2).criteria, st.get(s2).kind), (crit, "smart"))
        self.assertEqual(st.get(s).criteria, crit)
        st.close()


class Etape1(TmpCase):
    def test_chronologie(self):
        ts = lambda y, m, d: dt.datetime(y, m, d, 12).timestamp()
        t = timeline.Timeline.build([(1, ts(2019, 12, 3)), (2, ts(2019, 12, 3)), (3, ts(2019, 12, 5)),
                                     (4, ts(2021, 2, 1))])
        self.assertEqual((t.active_days(2019), t.active_days(2019, 12)), (2, 2))
        self.assertEqual(t.adjacent(2019), (2021,))
        self.assertEqual(t.adjacent(2021, 2, -1), (2019, 12))
        self.assertIsNone(t.adjacent(2021))

    def test_tuiles(self):
        self.assertEqual(tiles.child_tiles(3, 1, 2), [(4, 2, 4), (4, 3, 4), (4, 2, 5), (4, 3, 5)])
        d = os.path.join(self.tmp, "tuiles")
        os.makedirs(os.path.join(d, "3", "1"))
        for n in ("1.png", "2.png"):
            with open(os.path.join(d, "3", "1", n), "wb") as f:
                f.write(b"\x89PNG....")
        other = os.path.join(d, "garder.txt")
        with open(other, "w") as f:
            f.write("x")
        self.assertEqual(tiles.cache_usage(d)[0], 2)
        self.assertEqual(tiles.clear_cache(d), 2)
        self.assertTrue(os.path.isfile(other))        # seuls les .png du cache sont effacés
        self.assertEqual(tiles.cache_usage(d)[0], 0)

    def test_preload_tuiles(self):
        d = os.path.join(self.tmp, "preload")
        keys = [(3, 1, 2), (3, 1, 3), (4, 2, 4)]
        path = tiles.tile_path(d, *keys[0])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"\x89PNG....")
        calls = []

        def fake_download(cache_dir, z, x, y, user_agent, cancel=None):
            calls.append((z, x, y))
            if (z, x, y) == keys[2]:
                raise OSError("hors ligne")
            target = tiles.tile_path(cache_dir, z, x, y)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(b"\x89PNG....")

        with mock.patch.object(tiles, "download_tile", side_effect=fake_download):
            seen = []
            stats = tiles.preload_tiles(d, keys, "test", progress=lambda *args: seen.append(args))
        self.assertEqual((stats["done"], stats["reused"], stats["failed"]), (1, 1, 1))
        self.assertEqual(set(calls), {keys[1], keys[2]})
        self.assertEqual(stats["errors"][0][0], keys[2])
        self.assertEqual({args[2] for args in seen}, set(keys))
        self.assertFalse(stats["cancelled"])

    def test_preload_tuiles_annulation(self):
        cancel = threading.Event()
        cancel.set()
        with mock.patch.object(tiles, "download_tile") as download:
            stats = tiles.preload_tiles(self.tmp, [(5, 1, 1)], "test", cancel=cancel)
        self.assertTrue(stats["cancelled"])
        download.assert_not_called()

    def test_download_tile_atomique(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b"\x89PNG...."

        d = os.path.join(self.tmp, "download")
        with mock.patch.object(tiles.urllib.request, "urlopen", return_value=Response()) as urlopen:
            path = tiles.download_tile(d, 3, 1, 2, "test-agent")
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"\x89PNG....")
        self.assertEqual(urlopen.call_args.args[0].full_url, "https://tile.openstreetmap.org/3/1/2.png")
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 15)
        self.assertFalse(any(name.endswith(".part") for name in os.listdir(os.path.dirname(path))))


if __name__ == "__main__":
    unittest.main()
