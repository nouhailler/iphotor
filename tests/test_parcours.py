"""Tests sans interface de l'export du parcours (4.1.1) : GPX, KML et KMZ valides et complets, nouveau fichier
seulement, refus d'écrire dans une source, aucun chemin de photo dans le fichier.
python3 -m unittest discover -s tests -p test_parcours.py"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from helpers import diff, snapshot, write_jpeg  # noqa: F401  (helpers place iphotorlib dans le chemin)

from iphotorlib import parcours

GPX = "{http://www.topografix.com/GPX/1/1}"
KML = "{http://www.opengis.net/kml/2.2}"


class Parcours(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="iphotor-parcours-")
        self.src = os.path.join(self.tmp, "sources")
        self.out = os.path.join(self.tmp, "sortie")
        os.makedirs(self.out)
        self.photo = write_jpeg(os.path.join(self.src, "IMG_001.jpg"), seed=1, size=(320, 200))
        t = dt.datetime(2012, 3, 23, 11, 50, tzinfo=dt.timezone.utc).timestamp()
        self.days = [
            {"label": "Jour 1 · 23 mars 2012", "points": [(41.9466, 16.0148, t), (41.9470, 16.0160, t + 300),
                                                          (41.9300, 16.0900, t + 3600)],
             "stops": [(41.9466, 16.0148, t, t + 300, 2), (41.9300, 16.0900, t + 3600, None, 1)]},
            {"label": "Jour 2 · 24 mars 2012", "points": [(41.8800, 16.1700, None)], "stops": []}]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, ext: str, name: str = "Peschici & « co » <essai>") -> str:
        path = os.path.join(self.out, f"parcours.{ext}")
        self.assertEqual(parcours.write(path, name, self.days, [self.src]), ext.upper())
        return path

    def test_gpx(self):
        root = ET.parse(self.write("gpx")).getroot()
        self.assertEqual(root.tag, GPX + "gpx")
        self.assertEqual(root.find(f"{GPX}metadata/{GPX}name").text, "Peschici & « co » <essai>")
        segs = root.findall(f"{GPX}trk/{GPX}trkseg")
        self.assertEqual([len(s) for s in segs], [3, 1])                       # un segment par journée
        first = segs[0][0]
        self.assertEqual((first.get("lat"), first.get("lon")), ("41.9466000", "16.0148000"))
        self.assertEqual(first.find(f"{GPX}time").text, "2012-03-23T11:50:00Z")
        self.assertIsNone(segs[1][0].find(f"{GPX}time"))                       # heure inconnue : pas de balise
        wpts = root.findall(f"{GPX}wpt")
        self.assertEqual(len(wpts), 2)
        self.assertIn("2 photos", wpts[0].find(f"{GPX}name").text)

    def test_kml_et_kmz(self):
        kml = ET.parse(self.write("kml")).getroot()
        with zipfile.ZipFile(self.write("kmz")) as z:
            self.assertEqual(z.namelist(), ["doc.kml"])
            kmz = ET.fromstring(z.read("doc.kml"))
        for root in (kml, kmz):
            lines = root.findall(f".//{KML}LineString/{KML}coordinates")
            self.assertEqual(len(lines), 1)                                    # journée d'un seul point : pas de tracé
            self.assertTrue(lines[0].text.startswith("16.0148000,41.9466000,0 "))   # longitude d'abord
            self.assertEqual(len(root.findall(f".//{KML}Point")), 2)

    def test_aucun_chemin_de_photo_et_nouveau_fichier_seul(self):
        before = snapshot(self.src)
        for ext in ("gpx", "kml"):
            with open(self.write(ext), encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn(self.src, text)
            self.assertNotIn("IMG_001", text)
        self.assertEqual(sorted(os.listdir(self.out)), ["parcours.gpx", "parcours.kml"])  # aucun fichier temporaire
        self.assertFalse(diff(before, snapshot(self.src)))

    def test_refus_dans_une_source_et_format_inconnu(self):
        with self.assertRaises((OSError, ValueError)):
            parcours.write(os.path.join(self.src, "x.gpx"), "x", self.days, [self.src])
        self.assertFalse(os.path.exists(os.path.join(self.src, "x.gpx")))
        with self.assertRaises(ValueError):
            parcours.write(os.path.join(self.out, "x.txt"), "x", self.days, [self.src])
        with self.assertRaises(ValueError):
            parcours.write(os.path.join(self.out, "x.gpx"), "x", [{"label": "", "points": [], "stops": []}], [])
        self.assertEqual(os.listdir(self.out), [])


if __name__ == "__main__":
    unittest.main()
