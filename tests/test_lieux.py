"""Villes hors ligne (après la 5.0.0) : recherche par les autres noms des villes (« Venise », « Londres »).

Fichier cities1000 fabriqué au format GeoNames (colonne ``alternatenames`` comprise) et servi sans réseau :
rien n'est téléchargé. Lancer : python3 -m unittest discover -s tests -p "test_lieux.py"
"""

from __future__ import annotations

import io
import os
import shutil
import sqlite3
import tempfile
import unittest
import zipfile
from unittest import mock

import helpers  # noqa: F401  (place iphotorlib dans le chemin)
from iphotorlib import lieux

# nom, lat, lon, pays, région, population, autres noms (tels que GeoNames les écrit)
CITIES = [
    ("Venice", 45.43713, 12.33265, "IT", "20", 51298,
     "Benatky,Venecia,Venedig,Venezia,Venise,VCE,albndqyt,Венеция,威尼斯"),
    ("Basel", 47.55839, 7.57327, "CH", "BS", 177595, "BSL,Bale,Basilea,Bâle,Basle,ba sai er"),
    ("Köln", 50.93333, 6.95, "DE", "07", 1024621, "CGN,Colonia,Cologne,Koeln,Keulen"),
    ("Cologne", 45.58333, 9.95, "IT", "09", 7032, "Cologne"),
    ("Mainz", 49.98419, 8.2791, "DE", "08", 222889, "Magonza,Mayence,MZ,Mainz"),
    ("Aachen", 50.77664, 6.08342, "DE", "07", 265208, "Aix-la-Chapelle,Aken,Aquisgrana"),
    ("Venise-en-Québec", 45.08338, -73.13245, "CA", "10", 1547, ""),
    ("Annecy", 45.89925, 6.12938, "FR", "84", 128000, "Anneci,Annecì"),
]
ADMIN1 = "IT.20\tVeneto\tVeneto\t1\nCH.BS\tBasel-City\tBasel-City\t1\nDE.07\tNorth Rhine-Westphalia\tx\t1\n" \
         "DE.08\tRhineland-Palatinate\tx\t1\nIT.09\tLombardy\tx\t1\nCA.10\tQuebec\tx\t1\nFR.84\tAuvergne-Rhone-Alpes\tx\t1\n"
COUNTRIES = "#ISO\tISO3\tnum\tfips\tCountry\nIT\tITA\t380\tIT\tItaly\nCH\tCHE\t756\tSZ\tSwitzerland\n" \
            "DE\tDEU\t276\tGM\tGermany\nCA\tCAN\t124\tCA\tCanada\nFR\tFRA\t250\tFR\tFrance\n"


def cities_zip() -> bytes:
    lines = []
    for k, (name, lat, lon, cc, a1, pop, alt) in enumerate(CITIES, 1):
        c = [str(k), name, name, alt, str(lat), str(lon), "P", "PPL", cc, "", a1, "", "", "", str(pop), "", "0",
             "Europe/Rome", "2024-01-01"]
        lines.append("\t".join(c))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cities1000.txt", "\n".join(lines) + "\n")
    return buf.getvalue()


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(req, timeout=0):
    name = req.full_url.rsplit("/", 1)[1]
    data = {"cities1000.zip": cities_zip(), "admin1CodesASCII.txt": ADMIN1.encode(),
            "countryInfo.txt": COUNTRIES.encode()}[name]
    return _Resp(data)


class AutresNoms(unittest.TestCase):
    def test_filtre(self):
        got = dict((n, a) for a, n in lieux.aliases("Venice", CITIES[0][6]))
        self.assertIn("venise", got)
        self.assertIn("venezia", got)
        self.assertNotIn("vce", got)                 # code d'aéroport
        self.assertNotIn("albndqyt", got)            # translittération en minuscules
        self.assertFalse(any(not lieux._latin(a) for a in got.values()))   # ni cyrillique ni chinois

    def test_nom_et_doublons(self):
        got = lieux.aliases("Mainz", "Mainz,Mayence,Mayence,MZ")
        self.assertEqual(got, [("Mayence", "mayence")])          # ni le nom, ni un doublon, ni « MZ »

    def test_accents_preferes(self):
        got = dict((n, a) for a, n in lieux.aliases("Basel", "Bale,Bâle"))
        self.assertEqual(got["bale"], "Bâle")
        got = dict((n, a) for a, n in lieux.aliases("Basel", "Bâle,Bale"))
        self.assertEqual(got["bale"], "Bâle")


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="iphotor-lieux-")
        with mock.patch("urllib.request.urlopen", fake_urlopen):
            self.n = lieux.install(self.dir, "test")
        self.gaz = lieux.Gazetteer(self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def names(self, text):
        return [(c["name"], c["alias"]) for c in self.gaz.search(text)]

    def test_installation(self):
        self.assertEqual(self.n, len(CITIES))
        self.assertTrue(lieux.is_installed(self.dir))
        self.assertTrue(lieux.has_aliases(self.dir))
        self.assertTrue(self.gaz.has_aliases)

    def test_autre_nom(self):
        self.assertEqual(self.names("venise")[0], ("Venice", "Venise"))
        self.assertEqual(self.names("Mayence"), [("Mainz", "Mayence")])
        self.assertEqual(self.names("aix-la-chapelle"), [("Aachen", "Aix-la-Chapelle")])
        self.assertEqual(self.names("bale"), [("Basel", "Bâle")])

    def test_nom_prioritaire(self):
        # « Venise » : Venice (autre nom exact) avant Venise-en-Québec (début du nom)
        self.assertEqual(self.names("venise"), [("Venice", "Venise"), ("Venise-en-Québec", None)])
        # trouvée par son nom : pas d'autre nom affiché
        self.assertEqual(self.names("annecy"), [("Annecy", None)])

    def test_population(self):
        # deux correspondances exactes : la plus peuplée d'abord (Köln par « Cologne »)
        self.assertEqual(self.names("cologne"), [("Köln", "Cologne"), ("Cologne", None)])

    def test_filtre_pays(self):
        self.assertEqual(self.names("venise, italie"), [("Venice", "Venise")])
        self.assertEqual(self.names("cologne, allemagne"), [("Köln", "Cologne")])
        r = self.gaz.search("venise")[0]
        self.assertEqual((r["region"], r["country"]), ("Veneto", "Italie"))

    def test_ville_la_plus_proche(self):
        self.assertEqual(self.gaz.nearest(45.44, 12.33), ("Venice", "Veneto", "Italie"))

    def test_base_version_1(self):
        """Une base de l'ancien format (version 1) reste utilisable ; seuls les autres noms manquent."""
        p = lieux.db_path(self.dir)
        con = sqlite3.connect(p)
        con.execute("DROP TABLE alias")
        con.execute("UPDATE info SET value = '1' WHERE key = 'version'")
        con.commit()
        con.close()
        self.assertTrue(lieux.is_installed(self.dir))
        self.assertFalse(lieux.has_aliases(self.dir))
        gaz = lieux.Gazetteer(self.dir)
        self.assertFalse(gaz.has_aliases)
        self.assertEqual([c["name"] for c in gaz.search("annecy")], ["Annecy"])
        self.assertEqual([c["name"] for c in gaz.search("mayence")], [])
        self.assertEqual(gaz.nearest(45.9, 6.13)[0], "Annecy")

    def test_version_inconnue(self):
        con = sqlite3.connect(lieux.db_path(self.dir))
        con.execute("UPDATE info SET value = '99' WHERE key = 'version'")
        con.commit()
        con.close()
        self.assertFalse(lieux.is_installed(self.dir))
        self.assertFalse(os.path.exists(lieux.db_path(self.dir) + ".part"))


if __name__ == "__main__":
    unittest.main()
