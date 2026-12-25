"""Tests des éléments d'iphotor.py utilisés par la version 2.1 (sans interface graphique)."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fixtures import build_photos5  # noqa: E402
from helpers import ROOT, diff, snapshot, write_jpeg  # noqa: E402

TMP = tempfile.mkdtemp(prefix="iphotor-core-")
for k in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
    os.environ[k] = os.path.join(TMP, k.lower())
spec = importlib.util.spec_from_file_location("iphotor_core", os.path.join(ROOT, "iphotor.py"))
ip = importlib.util.module_from_spec(spec)
sys.modules["iphotor_core"] = ip
spec.loader.exec_module(ip)
from iphotorlib import export, search  # noqa: E402


def photo(path, i=1, date=None, caption=""):
    return ip.Photo(id=i, guid="", caption=caption, comment="", rating=0, roll_id=None, media_type="Image",
                    image_path=path, original_path="", thumb_path="", date=date, mod_date=None,
                    filename=os.path.basename(path), size=os.path.getsize(path), source="folder")


class AnnotationsNotesTests(unittest.TestCase):
    def test_notes_and_rename(self):
        a = ip.Annotations(os.path.join(TMP, "annot.sqlite3"))
        a.set_note("s", "k1", "  Tirage A4 pour mamie ")
        a.set_tags("s", "k1", ["mer", "été"])
        a.set_tags("s", "k2", ["Mer"])
        self.assertEqual(a.note_of("s", "k1"), "Tirage A4 pour mamie")
        self.assertEqual(a.rename_tag("s", "mer", "Océan"), 1)
        self.assertEqual(a.tags_of("s", "k1"), ["été", "Océan"])
        a.rename_tag("s", "Mer", "Océan")             # fusion
        self.assertEqual(a.keys_with_tag("s", "Océan"), {"k1", "k2"})
        a.close()
        b = ip.Annotations(os.path.join(TMP, "annot.sqlite3"))
        self.assertEqual(b.note_of("s", "k1"), "Tirage A4 pour mamie")      # persistance
        b.set_note("s", "k1", "")
        self.assertEqual(b.notes("s"), {})
        b.close()

    def test_note_search_criterion(self):
        class A:
            def favorites(self): return set()
            def keys_with_tag(self, t): return set()
            def tagged_keys(self): return set()
            def notes(self): return {"G1": "À imprimer en A4", "G2": "flou"}
        c = search.compile_criteria({"rules": [{"field": "note", "op": "contains", "value": "imprimer"}]},
                                    search.LIBRARY, A())
        self.assertIn('"G1"', c.params[0])
        self.assertNotIn('"G2"', c.params[0])


class CopyRenameConvertTests(unittest.TestCase):
    def setUp(self):
        self.src = tempfile.mkdtemp(dir=TMP)
        self.dst = tempfile.mkdtemp(dir=TMP)

    def test_pattern_and_conversion(self):
        p1 = write_jpeg(os.path.join(self.src, "IMG_1.jpg"), seed=1, size=(1200, 800))
        p2 = os.path.join(self.src, "scan.png")
        from PIL import Image
        Image.new("RGB", (900, 600), (10, 120, 200)).save(p2)
        date = 1500000000 - 978307200
        items = [(photo(p1, 1, date, "Plage"), ""), (photo(p2, 2, date, ""), "")]
        before = snapshot(self.src)
        t = ip.CopyTask(items, lambda ph: ph.image_path, self.dst, [self.src], pattern="{date}_{legende}_{compteur:3}",
                        convert=True, max_side=500)
        t.run()
        out = sorted(os.listdir(self.dst))
        self.assertEqual(out, ["2017-07-14_Plage_001.jpg", "2017-07-14_scan_002.jpg"], (out, t.failed))
        with Image.open(os.path.join(self.dst, out[0])) as im:
            self.assertEqual(max(im.size), 500)
            self.assertEqual(im.format, "JPEG")
            self.assertEqual(im.getexif().get(0x010F), "Canon")      # EXIF conservé
        self.assertEqual(diff(before, snapshot(self.src)), [])
        # second passage : jamais d'écrasement
        t2 = ip.CopyTask(items[:1], lambda ph: ph.image_path, self.dst, [self.src], pattern="{date}_{legende}_{compteur:3}",
                         convert=True, max_side=500)
        t2.run()
        self.assertIn("2017-07-14_Plage_001 (2).jpg", os.listdir(self.dst))

    def test_format_name(self):
        n = export.format_name("{AAAA}/{MM}: {legende}?", date_unix=86400 * 400, caption='a<b>"c', stem="x")
        self.assertNotRegex(n, r'[<>:"/\\|?*]')
        self.assertEqual(export.format_name("{nom}-{compteur:4}", stem="IMG", counter=7), "IMG-0007")
        self.assertEqual(export.format_name("{date}", stem="IMG"), "sans-date")


class GalleryTests(unittest.TestCase):
    def test_gallery(self):
        src = tempfile.mkdtemp(dir=TMP)
        files = [write_jpeg(os.path.join(src, f"g{i}.jpg"), seed=i) for i in range(3)]
        dest = os.path.join(TMP, "galerie")
        before = snapshot(src)
        items = [{"filename": os.path.basename(f), "path": f, "caption": f"Photo {i}", "date": 1.6e9,
                  "tags": ["mer"], "favorite": i == 0} for i, f in enumerate(files)]
        items.append({"filename": "absent.jpg", "path": os.path.join(src, "absent.jpg")})
        n = export.write_gallery(dest, "Vacances <test>", items, lambda p, s: ip.load_pil_image(p, s, s), [src])
        self.assertEqual(n, 3)
        with open(os.path.join(dest, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn("Vacances &lt;test&gt;", html)
        self.assertIn("Image indisponible", html)
        self.assertEqual(len(os.listdir(os.path.join(dest, "miniatures"))), 3)
        self.assertEqual(diff(before, snapshot(src)), [])
        with self.assertRaises(FileExistsError):
            export.write_gallery(dest, "x", items, lambda p, s: None)
        with self.assertRaises(PermissionError):
            export.write_gallery(os.path.join(src, "g"), "x", items, lambda p, s: None, [src])


class Photos5Tests(unittest.TestCase):
    def test_parse_and_index(self):
        lib = build_photos5(os.path.join(TMP, "p5"))
        before = snapshot(lib)
        self.assertEqual(ip.library_kind(lib), ip.LIB_PHOTOS_NEW)
        lm = ip.LibraryManager(lib)
        self.assertTrue(lm.is_available())
        cm = ip.CacheManager(lm)
        cm.ensure_dirs()
        stats = cm.build()
        self.assertEqual(stats["photos"], 23)              # 24 - 1 à la corbeille
        con = cm.connect()
        am, pm = ip.AlbumManager(con), ip.PhotoManager(con)
        names = {a.name: a for a in am.all()} if hasattr(am, "all") else {a.name: a for a in am._albums.values()}
        self.assertIn("Voyages", names)
        self.assertEqual(names["Italie"].parent_id, names["Voyages"].id)
        self.assertNotIn("Supprimé", names)
        self.assertEqual(pm.count(ip.View("album", album_id=names["Italie"].id)), 4)
        self.assertEqual(pm.count(ip.View("album", album_id=names["Favoris"].id)), 4)
        self.assertIn("Rome", names)
        ph = pm.page(ip.View("album", album_id=names["Italie"].id), 0, 10)
        self.assertEqual(ph[1].caption, "Colisée")
        self.assertEqual(ph[0].filename, "IMG_4002.JPG")
        path, origin = lm.find_display_file(ph[0], for_thumbnail=False)
        self.assertTrue(path and os.path.isfile(path), path)
        thumb, o = lm.find_display_file(pm.get(4), for_thumbnail=True)
        self.assertIn("derivatives", thumb)
        pm.order = "date_desc"
        self.assertEqual(pm.page(ip.View("all"), 0, 1)[0].id, 23)
        con.close()
        self.assertEqual(ip.verify(lm, cm), 0)
        self.assertEqual(diff(before, snapshot(lib)), [])


class CheminsTests(unittest.TestCase):
    """Rattachement des chemins du XML à l'emplacement réel de la bibliothèque (copie, disque déplacé)."""

    def test_rattachement(self):
        lm = ip.LibraryManager(os.path.join(TMP, "copie", "iPhoto Library"))
        lm.set_mac_root("/Volumes/Disque/iPhoto Library/")
        self.assertEqual(lm.to_linux("/Volumes/Disque/iPhoto Library/Masters/a.jpg"),
                         ip.osutil.local_path(lm.root + "/Masters/a.jpg"))
        self.assertEqual(lm.to_linux("/ailleurs/b.jpg"), "/ailleurs/b.jpg")
        # séparateurs Windows (photothèque de démonstration générée sous Windows)
        lm.set_mac_root("C:\\Demo\\iPhoto Library\\")
        self.assertEqual(lm.mac_root, "C:\\Demo\\iPhoto Library")
        self.assertEqual(lm.to_linux("C:\\Demo\\iPhoto Library\\Masters\\a.jpg"),
                         ip.osutil.local_path(lm.root + "\\Masters\\a.jpg"))


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
