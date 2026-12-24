"""Tests sans interface de l'étape 4 de la V4 : catalogues (six modèles, champs, ordre, exclusion, légendes),
migration de projets.sqlite3, options de mise en page des documents (paysage, pied de page, numéros de page).
python3 -m unittest discover -s tests -p test_catalogues.py"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import tempfile
import unittest
import xml.dom.minidom
import zipfile

from helpers import snapshot  # noqa: F401  (helpers place iphotorlib dans le chemin)

import demo_catalogues
from iphotorlib import projets, storage
from iphotorlib.documents import catalogue as cl, docx, html, odt, pdf


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="iphotor-cat-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def photo(i, when=None, lat=None, lon=None, caption="", **info):
    return {"scope": "fichiers", "key": f"k{i}", "path": f"/x/{i}.jpg", "filename": f"P{i}.jpg",
            "ts": when.timestamp() if when else None, "lat": lat, "lon": lon, "caption": caption, "info": info}


class Valeurs(unittest.TestCase):
    def test_rien_n_est_invente(self):
        p = photo(1)
        for key, _label in cl.FIELDS:
            if key != "filename":
                self.assertEqual(cl.value(key, p, {}), "", key)
        self.assertEqual(cl.value("filename", p, {}), "P1.jpg")

    def test_formats(self):
        when = dt.datetime(2010, 7, 3, 9, 5)
        p = photo(1, when, 45.8992, 6.1294, caption="Ma légende")
        info = {"make": "Canon", "model": "Canon EOS 450D", "focal": 35.0, "focal35": 56.0, "aperture": 8.0,
                "exposure": 1 / 250, "iso": 100, "width": 1400, "height": 930, "comment": "Commentaire",
                "city": "Annecy", "country": "France"}
        self.assertEqual(cl.value("caption", p, info), "Ma légende")            # la légende du catalogue prime
        self.assertEqual(cl.value("caption", photo(2), info), "Commentaire")      # sinon le commentaire
        self.assertEqual(cl.value("date", p, info), "samedi 3 juillet 2010, 09:05")
        self.assertEqual(cl.value("camera", p, info), "Canon EOS 450D")
        self.assertEqual(cl.value("focal", p, info), "35 mm (≈ 56 mm en 24 × 36)")
        self.assertEqual(cl.value("aperture", p, info), "f/8")
        self.assertEqual(cl.value("exposure", p, info), "1/250 s")
        self.assertEqual(cl.value("iso", p, info), "ISO 100")
        self.assertEqual(cl.value("dimensions", p, info), "1400 × 930 px")
        self.assertEqual(cl.value("country_city", p, info), "Annecy, France")
        self.assertIn("N", cl.value("place", p, info))                           # coordonnées sans nom de lieu
        self.assertEqual(cl.value("place", p, dict(info, place="Lac d'Annecy")), "Lac d'Annecy")

    def test_changement_de_modele(self):
        o = cl.template_options("classique", {"intro": "Texte", "landscape": True, "fields": ["filename"]})
        o2 = cl.template_options("technique", o)
        self.assertEqual(o2["template"], "technique")
        self.assertEqual(o2["fields"], cl.TEMPLATES["technique"]["fields"])
        self.assertEqual((o2["intro"], o2["landscape"]), ("Texte", True))       # textes et orientation gardés
        self.assertEqual(cl.template_options("inconnu")["template"], "classique")


class Base(TmpCase):
    def test_migration_v1_v2_garde_les_voyages(self):
        path = os.path.join(self.tmp, "projets.sqlite3")
        con = storage.open_user_db(path, projets.MIGRATIONS[:1])          # base de l'étape 3
        con.execute("INSERT INTO voyages (name, options, created, modified) VALUES ('Savoie', '{}', 0, 0)")
        con.commit()
        con.close()
        store = projets.Projets(path)
        self.assertEqual([v["name"] for v in store.voyages()], ["Savoie"])
        self.assertEqual(store.catalogues(), [])
        self.assertTrue(os.path.isfile(path + ".bak-v1"))
        store.close()

    def test_ordre_exclusion_legendes(self):
        store = projets.Projets(os.path.join(self.tmp, "projets.sqlite3"))
        ps = [photo(i, dt.datetime(2010, 7, 3 + i)) for i in range(5)]
        cid = store.create_catalogue("Essai", list(reversed(ps)), cl.template_options("chronologique"))
        keys = lambda: [r["key"] for r in store.catalogue_photos(cid)]
        self.assertEqual(keys(), ["k4", "k3", "k2", "k1", "k0"])          # l'ordre donné est conservé
        self.assertEqual(store.add_to_catalogue(cid, ps[:1] + [photo(9)]), 1)
        self.assertTrue(store.move_in_catalogue(cid, "fichiers", "k9", -100))
        self.assertEqual(keys()[0], "k9")
        self.assertFalse(store.move_in_catalogue(cid, "fichiers", "k9", -1))
        store.sort_catalogue(cid, "date")
        self.assertEqual(keys(), ["k0", "k1", "k2", "k3", "k4", "k9"])     # sans date à la fin
        store.reorder_catalogue(cid, [("fichiers", "k3"), ("fichiers", "absent")])
        self.assertEqual(keys(), ["k3", "k0", "k1", "k2", "k4", "k9"])
        store.set_catalogue_excluded(cid, "fichiers", "k1", True)
        store.set_catalogue_caption(cid, "fichiers", "k0", "Légende")
        kept = store.catalogue_photos(cid, include_excluded=False)
        self.assertNotIn("k1", [r["key"] for r in kept])
        self.assertEqual(kept[1]["caption"], "Légende")
        self.assertEqual(store.catalogue(cid)["options"]["template"], "chronologique")
        store.rename_catalogue(cid, "Autre")
        store.remove_from_catalogue(cid, [("fichiers", "k9")])
        self.assertEqual(store.catalogues()[0]["count"], 5)
        store.delete_catalogue(cid)
        self.assertEqual(store.catalogues(), [])
        store.close()


class Modeles(unittest.TestCase):
    """Structure du document de chaque modèle, sur la sélection de démonstration (sans fichiers)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="iphotor-cat-")
        cls.items = demo_catalogues.items(os.path.join(cls.tmp, "src"))
        cls.prepared = {(p["scope"], p["key"]): (p["path"], 140, 93) for p in cls.items}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def doc(self, template, **opts):
        cat = {"name": "Essai", "options": cl.template_options(template, opts)}
        return cl.build(cat, [dict(p, info=dict(p["info"])) for p in self.items], self.prepared)

    def test_classique_et_couverture(self):
        d = self.doc("classique", cover_key=["fichiers", self.items[3]["key"]], intro="Bonjour")
        self.assertEqual(d.cover.path, self.items[3]["path"])
        self.assertEqual(d.intro, "Bonjour")
        grid = d.sections[0].blocks[0]
        self.assertEqual((grid.kind, grid.per_row, len(grid.images)), ("photos", 3, 16))
        self.assertTrue(d.sections[0].page_break)
        self.assertEqual(grid.images[0].title, "Le lac au matin")
        self.assertIsNone(self.doc("classique", cover=False).cover)

    def test_chronologique(self):
        titles = [s.title for s in self.doc("chronologique").sections]
        self.assertEqual(titles, ["2010", "2011", "Sans date"])

    def test_geographique(self):
        titles = [s.title for s in self.doc("geographique").sections]
        self.assertEqual(titles, ["France", "Italie", "Portugal", "Suisse", "Lieu inconnu"])

    def test_voyage_etapes_a_la_suite(self):
        titles = [s.title for s in self.doc("voyage").sections]
        self.assertTrue(titles[0].startswith("Étape 1 — "))
        self.assertTrue(titles[-2].startswith("Étape 11 — "))
        self.assertEqual(titles[-1], "Sans date")

    def test_technique_non_renseigne(self):
        sheet = self.doc("technique").sections[0].blocks[0]
        self.assertEqual(sheet.kind, "sheet")
        venise = next(i for i in sheet.images if i.title == "Venise")
        self.assertIn(("Appareil", cl.UNKNOWN), venise.facts)
        lac = sheet.images[0]
        self.assertIn(("Vitesse", "1/250 s"), lac.facts)

    def test_editorial_et_numerotation(self):
        d = self.doc("editorial", number_photos=True)
        b = d.sections[0].blocks[0]
        self.assertEqual(b.style, "editorial")
        self.assertEqual(b.images[0].title, "1. Le lac au matin")
        self.assertEqual(b.images[5].title, "N° 6")                       # photo sans titre

    def test_photo_introuvable_signalee(self):
        prepared = dict(self.prepared)
        prepared.pop((self.items[0]["scope"], self.items[0]["key"]))
        cat = {"name": "Essai", "options": cl.template_options("classique", {"cover": False})}
        d = cl.build(cat, [dict(p) for p in self.items], prepared)
        self.assertEqual(len(d.sections[0].blocks[0].images), 15)
        self.assertIn("1 photo introuvable", d.footer)


class MiseEnPage(TmpCase):
    def doc(self):
        items = demo_catalogues.items(os.path.join(self.tmp, "src"))[:3]
        cat = {"name": "Paysage", "options": cl.template_options("technique", {"landscape": True, "page_numbers": True,
                                                                                "footer": "Pied « essai »"})}
        prepared = {(p["scope"], p["key"]): (p["path"], 1400, 930) for p in items}
        return cl.build(cat, items, prepared)

    def test_odt_paysage_et_pied(self):
        path = odt.write(self.doc(), os.path.join(self.tmp, "c.odt"))
        with zipfile.ZipFile(path) as z:
            styles = z.read("styles.xml").decode("utf-8")
            for n in ("content.xml", "styles.xml"):
                xml.dom.minidom.parseString(z.read(n))
        self.assertIn('fo:page-width="29.7cm"', styles)
        self.assertIn('style:print-orientation="landscape"', styles)
        self.assertIn("<text:page-number", styles)
        self.assertIn("Pied « essai »", styles)

    def test_docx_paysage_et_pied(self):
        path = docx.write(self.doc(), os.path.join(self.tmp, "c.docx"))
        with zipfile.ZipFile(path) as z:
            document = z.read("word/document.xml").decode("utf-8")
            footer = z.read("word/footer1.xml").decode("utf-8")
            for n in ("word/document.xml", "word/footer1.xml", "[Content_Types].xml", "word/_rels/document.xml.rels"):
                xml.dom.minidom.parseString(z.read(n))
            self.assertIn("footer1.xml", z.read("[Content_Types].xml").decode("utf-8"))
        self.assertIn('w:orient="landscape"', document)
        self.assertIn('<w:footerReference w:type="default" r:id="rIdFooter1"/>', document)
        self.assertIn("PAGE", footer)

    def test_html_paysage(self):
        out = os.path.join(self.tmp, "site")
        os.makedirs(out)
        with open(html.write(self.doc(), out), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("size: A4 landscape", text)
        self.assertIn('class="sheet"', text)
        self.assertNotIn("http", text)


class Demonstration(TmpCase):
    def test_tous_modeles_tous_formats(self):
        demo = demo_catalogues.build(self.tmp)
        before = snapshot(demo["sources"])
        formats = ("html", "odt", "docx") + (("pdf",) if pdf.available() else ())
        res = demo_catalogues.export_all(demo, self.tmp, formats)
        self.assertEqual(len(res), 7 * len(formats))
        for (name, fmt), r in res.items():
            self.assertTrue(os.path.exists(r["path"]), (name, fmt))
            self.assertEqual(r["prepared"], r["photos"])
            if fmt == "html":
                with open(r["path"], encoding="utf-8") as f:
                    text = f.read()
                self.assertNotIn("http://", text)
                self.assertNotIn("https://", text)
                self.assertEqual(len(os.listdir(os.path.join(os.path.dirname(r["path"]), "images"))), r["photos"])
            if fmt == "pdf":
                with open(r["path"], "rb") as f:
                    self.assertEqual(f.read(5), b"%PDF-")
        self.assertEqual(res[("paysage", "odt")]["photos"], 15)                 # une photo écartée
        self.assertEqual(snapshot(demo["sources"]), before)                     # sources jamais modifiées
        demo["store"].close()

    @unittest.skipUnless(pdf.available(), "LibreOffice absent")
    def test_relecture_docx_par_libreoffice(self):
        demo = demo_catalogues.build(self.tmp)
        res = demo_catalogues.export_all(demo, self.tmp, ("docx",))
        for name in ("technique", "paysage"):
            src = res[(name, "docx")]["path"]
            dest = os.path.join(self.tmp, f"{name}-relu.pdf")
            pdf.convert(src, dest)
            with open(dest, "rb") as f:
                self.assertEqual(f.read(5), b"%PDF-")
        demo["store"].close()


if __name__ == "__main__":
    unittest.main()
