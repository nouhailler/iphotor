"""Portabilité (Linux / Windows) : garde-fou de lecture seule, URI SQLite, dossiers, noms de fichiers.

La logique Windows est vérifiée ici sur des chemins « ntpath » simulés ; la machine Windows de
l'intégration continue exécute en plus ce fichier avec de vrais chemins Windows.
Lancement : python3 tests/test_osutil.py
"""

from __future__ import annotations

import ntpath
import os
import posixpath
import shutil
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from iphotorlib import osutil, storage  # noqa: E402

TMP = tempfile.mkdtemp(prefix="iphotor_osutil_")
Q = "" if os.name == "nt" else " ?"        # « ? » est interdit dans un nom de fichier Windows


def win(p: str) -> str:
    return ntpath.normcase(ntpath.normpath(p))


class ContainsWindows(unittest.TestCase):
    """Sous Windows, la casse ne compte pas et chaque lecteur est séparé."""

    def test_case_insensitive(self):
        lib = win(r"D:\Photos\iPhoto Library")
        self.assertTrue(osutil.contains(win(r"d:\photos\IPHOTO LIBRARY\Masters\a.jpg"), lib, "\\"))
        self.assertTrue(osutil.contains(win(r"D:\PHOTOS\iphoto library"), lib, "\\"))

    def test_sibling_and_other_drive(self):
        lib = win(r"D:\Photos\iPhoto Library")
        self.assertFalse(osutil.contains(win(r"D:\Photos\iPhoto Library 2\x.jpg"), lib, "\\"))
        self.assertFalse(osutil.contains(win(r"E:\Photos\iPhoto Library\x.jpg"), lib, "\\"))
        self.assertFalse(osutil.contains(win(r"D:\Photos"), lib, "\\"))

    def test_drive_root(self):
        self.assertTrue(osutil.contains(win(r"C:\Users\x\cache"), win("C:\\"), "\\"))
        self.assertFalse(osutil.contains(win(r"D:\cache"), win("C:\\"), "\\"))

    def test_mixed_separators(self):
        self.assertTrue(osutil.contains(win("D:\\Lib/Masters/2009/x.jpg"), win("d:/lib"), "\\"))


class ContainsPosix(unittest.TestCase):
    def test_posix(self):
        self.assertTrue(osutil.contains("/media/u/Lib/a.jpg", "/media/u/Lib", "/"))
        self.assertFalse(osutil.contains("/media/u/Lib2/a.jpg", "/media/u/Lib", "/"))
        self.assertTrue(osutil.contains("/anything", "/", "/"))
        self.assertEqual(posixpath.normcase("/A/B"), "/A/B")       # Linux : la casse compte


class Guard(unittest.TestCase):
    def test_real_paths(self):
        lib = os.path.join(TMP, "Bibliothèque #1" + Q)
        os.makedirs(os.path.join(lib, "Masters"), exist_ok=True)
        inside = os.path.join(lib, "Masters", "x.jpg")
        self.assertTrue(osutil.is_inside(inside, lib))
        self.assertFalse(osutil.is_inside(os.path.join(TMP, "autre", "x.jpg"), lib))
        with self.assertRaises(PermissionError):
            storage.assert_outside(inside, [lib])
        if osutil.IS_WINDOWS:            # vrai Windows : la casse ne doit pas contourner le garde-fou
            self.assertTrue(osutil.is_inside(inside.upper(), lib.lower()))
            with self.assertRaises(PermissionError):
                storage.assert_outside(inside.swapcase(), [lib])


class SqliteUri(unittest.TestCase):
    def test_special_characters(self):
        d = os.path.join(TMP, "dossier avec espace #1 100%" + Q)
        os.makedirs(d, exist_ok=True)
        db = os.path.join(d, "base é.sqlite")
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE t (x)")
        con.execute("INSERT INTO t VALUES (42)")
        con.commit()
        con.close()
        for immutable in (False, True):
            uri = osutil.sqlite_uri(db, immutable=immutable)
            self.assertTrue(uri.startswith("file:"), uri)
            c = sqlite3.connect(uri, uri=True)
            self.assertEqual(c.execute("SELECT x FROM t").fetchone()[0], 42)
            with self.assertRaises(sqlite3.OperationalError):     # lecture seule
                c.execute("INSERT INTO t VALUES (1)")
            c.close()
        self.assertEqual(os.listdir(d), ["base é.sqlite"])      # aucun fichier -wal/-shm créé


class Dirs(unittest.TestCase):
    def test_xdg_override(self):
        old = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = os.path.join(TMP, "c")
        try:
            self.assertEqual(osutil.cache_home(), os.path.join(TMP, "c"))
            self.assertEqual(storage.cache_root(), os.path.join(TMP, "c", "photoexplorer_iphoto"))
        finally:
            if old is None:
                del os.environ["XDG_CACHE_HOME"]
            else:
                os.environ["XDG_CACHE_HOME"] = old

    def test_windows_defaults(self):
        if not osutil.IS_WINDOWS:
            self.skipTest("Windows uniquement")
        saved = {k: os.environ.pop(k, None) for k in ("XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME")}
        try:
            self.assertEqual(os.path.normcase(osutil.cache_home()), os.path.normcase(os.environ["LOCALAPPDATA"]))
            self.assertEqual(os.path.normcase(osutil.data_home()), os.path.normcase(os.environ["APPDATA"]))
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v

    def test_search_roots_exist(self):
        for r in osutil.search_roots():
            self.assertTrue(os.path.isdir(r), r)


class Dates(unittest.TestCase):
    def test_before_1970(self):
        import datetime as dt
        for d in (dt.datetime(1850, 6, 1, 12), dt.datetime(1965, 3, 2, 8, 30), dt.datetime(2010, 5, 3, 10)):
            ts = storage.local_timestamp(d)
            back = storage.local_datetime(ts)
            self.assertLess(abs((back - d).total_seconds()), 3600 * 2, (d, back))   # décalage horaire historique
            self.assertEqual(back.year, d.year)


class Names(unittest.TestCase):
    def test_reserved(self):
        self.assertEqual(osutil.safe_windows_name("CON.jpg"), "CON_.jpg")
        self.assertEqual(osutil.safe_windows_name("nul"), "nul_")
        self.assertEqual(osutil.safe_windows_name("Console.jpg"), "Console.jpg")
        self.assertEqual(osutil.local_path(""), "")


class Clipboard(unittest.TestCase):
    def test_dib(self):
        import io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (4, 3), (255, 0, 0)).save(buf, "PNG")
        dib = osutil.png_to_dib(buf.getvalue())
        self.assertEqual(int.from_bytes(dib[:4], "little"), 40)          # BITMAPINFOHEADER
        self.assertEqual(int.from_bytes(dib[4:8], "little"), 4)
        if osutil.IS_WINDOWS:
            osutil.windows_copy_image(buf.getvalue())                     # ne doit pas lever


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
