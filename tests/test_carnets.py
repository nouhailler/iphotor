"""Tests sans interface de l'étape 3 de la V4 : journées d'un voyage, base des projets, moteur de documents
(HTML, ODT, DOCX, PDF), copies sans métadonnées, carte figée hors ligne.
python3 -m unittest discover -s tests -p test_carnets.py"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import tempfile
import unittest
import xml.dom.minidom
import zipfile

from helpers import snapshot, write_jpeg  # noqa: F401  (helpers place iphotorlib dans le chemin)

import demo_carnets
from iphotorlib import cartefixe, projets, tiles, voyage
from iphotorlib.documents import Block, Document, Image as DImage, Section, carnet, docx, html, images, odt, pdf
from PIL import Image


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="iphotor-carnet-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def item(i, when, lat=None, lon=None, **kw):
    d = {"scope": "fichiers", "key": f"k{i}", "path": f"/x/{i}.jpg", "filename": f"{i}.jpg",
         "ts": when.timestamp() if when else None, "lat": lat, "lon": lon}
    d.update(kw)
    return d


class Journees(unittest.TestCase):
    def test_jours_arrets_et_photos_sans_gps(self):
        items = [item(0, dt.datetime(2010, 7, 3, 9), 45.8992, 6.1294),
                 item(1, dt.datetime(2010, 7, 3, 9, 5), 45.8993, 6.1295),      # même arrêt (< 50 m, < 30 min)
                 item(2, dt.datetime(2010, 7, 3, 12)),                          # sans GPS : reste au 3 juillet
                 item(3, dt.datetime(2010, 7, 3, 15), 45.8590, 6.2160),
                 item(4, dt.datetime(2010, 7, 5, 10), 45.5640, 5.9170),         # 4 juillet vide : jour 3
                 item(5, None)]
        days = voyage.build_days(items)
        self.assertEqual([d["n"] for d in days], [1, 3, None])
        self.assertEqual([len(d["photos"]) for d in days], [4, 1, 1])
        self.assertEqual(days[0]["gps"], 3)
        self.assertEqual(len(days[0]["stops"]), 2)
        self.assertGreater(days[0]["km"], 5)
        self.assertEqual(days[-1]["label"], "Sans date")
        self.assertIn("samedi 3 juillet 2010", days[0]["label"])
        s = voyage.summary(days)
        self.assertEqual((s["days"], s["photos"], s["gps"]), (2, 6, 4))
        self.assertEqual(voyage.period_label(s), "du 3 au 5 juillet 2010")

    def test_ligne_exif(self):
        m = {"make": "Canon", "model": "Canon EOS 450D", "focal": 50.0, "aperture": 2.8, "exposure": 0.008,
             "iso": 200}
        self.assertEqual(voyage.exif_line(m), "Canon EOS 450D · 50 mm · f/2,8 · 1/125 s · ISO 200")
        self.assertEqual(voyage.exif_line({}), "")


class Projets(TmpCase):
    def test_crud_ordre_et_textes(self):
        store = projets.Projets(os.path.join(self.tmp, "projets.sqlite3"))
        items = [item(i, dt.datetime(2010, 7, 3, 9 + i), 45.9, 6.1 + i / 100) for i in range(3)]
        items.append(item(3, dt.datetime(2010, 7, 4, 9)))
        vid = store.create("Savoie", items, "Intro")
        self.assertEqual(store.get(vid)["description"], "Intro")
        self.assertEqual(store.voyages()[0]["count"], 4)
        self.assertEqual(store.add(vid, items[:1] + [item(9, dt.datetime(2010, 7, 4, 11))]), 1)   # pas de doublon
        store.set_caption(vid, "fichiers", "k0", "Le lac")
        store.set_excluded(vid, "fichiers", "k1", True)
        store.set_day(vid, "2010-07-03", "Annecy", "Récit")
        days = store.days(vid)
        self.assertEqual([p["key"] for p in days[0]["photos"]], ["k0", "k2"])
        self.assertEqual((days[0]["title"], days[0]["text"]), ("Annecy", "Récit"))
        self.assertEqual(days[0]["photos"][0]["caption"], "Le lac")
        self.assertEqual(len(store.days(vid, include_excluded=True)[0]["photos"]), 3)
        self.assertTrue(store.move(vid, "fichiers", "k2", -1))
        self.assertEqual([p["key"] for p in store.days(vid, True)[0]["photos"]], ["k0", "k2", "k1"])
        self.assertFalse(store.move(vid, "fichiers", "k0", -1))           # déjà la première
        store.set_options(vid, {"per_row": 3})
        self.assertEqual(store.get(vid)["options"]["per_row"], 3)
        self.assertTrue(store.get(vid)["options"]["maps"])                # options par défaut conservées
        store.rename(vid, "Alpes")
        store.remove(vid, [("fichiers", "k3")])
        self.assertEqual(store.voyages()[0]["name"], "Alpes")
        self.assertEqual(store.voyages()[0]["count"], 4)
        store.delete(vid)
        self.assertEqual(store.voyages(), [])
        store.close()

    def test_refuse_une_base_dans_une_source(self):
        src = os.path.join(self.tmp, "Photos")
        os.makedirs(src)
        with self.assertRaises((OSError, ValueError, RuntimeError)):
            projets.Projets(os.path.join(src, "projets.sqlite3"), protected=lambda: [src]).voyages()
        self.assertEqual(os.listdir(src), [])


class CopiesEtCarte(TmpCase):
    def test_copie_sans_metadonnees_et_original_intact(self):
        src = write_jpeg(os.path.join(self.tmp, "src", "a.jpg"), seed=3, size=(1600, 1000),
                         gps=(45.9, 6.1))
        before = snapshot(os.path.dirname(src))
        out = os.path.join(self.tmp, "out", "a.jpg")
        self.assertEqual(images.prepare(src, out, 800), (800, 500))
        with Image.open(out) as im:
            self.assertEqual(len(im.getexif()), 0)
            self.assertNotIn("exif", im.info)
        self.assertEqual(snapshot(os.path.dirname(src)), before)
        self.assertIsNone(images.prepare(os.path.join(self.tmp, "absent.jpg"), out + "2"))

    def test_carte_hors_ligne(self):
        tile_dir = os.path.join(self.tmp, "tuiles")
        days = [[(45.8992, 6.1294), (45.92, 6.16)], [(45.9237, 6.8694)]]
        r = cartefixe.render(days, tile_dir, (800, 500))            # cache vide : fond uni, aucun réseau
        self.assertEqual(r["tiles"], 0)
        self.assertGreater(r["missing"], 0)
        z = r["zoom"]
        x, y = tiles.to_world(45.91, 6.5, z)
        os.makedirs(os.path.join(tile_dir, str(z), str(int(x // 256))))
        Image.new("RGB", (256, 256), (200, 220, 200)).save(
            os.path.join(tile_dir, str(z), str(int(x // 256)), f"{int(y // 256)}.png"))
        r2 = cartefixe.render(days, tile_dir, (800, 500))
        self.assertEqual(r2["tiles"], 1)
        self.assertEqual(r2["missing"], r["missing"] - 1)
        self.assertIsNone(cartefixe.render([[], []], tile_dir))


def sample_doc(tmp: str) -> Document:
    imgs = []
    for i, size in enumerate([(1200, 800), (800, 1200), (1000, 1000)]):
        p = os.path.join(tmp, "img", f"{i}.jpg")
        w, h = images.prepare(write_jpeg(os.path.join(tmp, "src", f"{i}.jpg"), seed=i, size=size), p, 600)
        imgs.append(DImage(p, w, h, caption=f"Légende {i} — « été » & <test>", detail="f/2,8"))
    return Document("Voyage & essai", "du 3 au 5 juillet 2010", [
        Section("Le voyage", blocks=[Block("facts", rows=[("Période", "3 jours")]),
                                     Block("paragraph", text="Premier.\n\nSecond <b>non</b> interprété.")],
                page_break=False),
        Section("Jour 1", "Annecy", [Block("photos", images=imgs, per_row=2), Block("note", text="Arrêts : A → B")]),
        Section("Jour 2", blocks=[Block("image", images=imgs[:1])])], footer="Pied de page")


class Documents(TmpCase):
    def test_html_autonome(self):
        out = os.path.join(self.tmp, "site")
        os.makedirs(out)
        path = html.write(sample_doc(self.tmp), out)
        text = open(path, encoding="utf-8").read()
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)
        self.assertIn("&lt;test&gt;", text)
        self.assertIn("&lt;b&gt;non&lt;/b&gt;", text)
        self.assertEqual(len(os.listdir(os.path.join(out, "images"))), 3)

    def _check_zip(self, path, xml_names):
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            for name in xml_names:
                xml.dom.minidom.parseString(z.read(name))      # XML bien formé
            return z.namelist()

    def test_odt_valide(self):
        path = odt.write(sample_doc(self.tmp), os.path.join(self.tmp, "c.odt"))
        names = self._check_zip(path, ["content.xml", "styles.xml", "meta.xml", "META-INF/manifest.xml"])
        self.assertEqual(names[0], "mimetype")
        with zipfile.ZipFile(path) as z:
            self.assertEqual(z.getinfo("mimetype").compress_type, zipfile.ZIP_STORED)
            self.assertEqual(z.read("mimetype"), b"application/vnd.oasis.opendocument.text")
            self.assertEqual(len([n for n in names if n.startswith("Pictures/")]), 3)
            self.assertIn("Légende 0", z.read("content.xml").decode("utf-8"))

    def test_docx_valide(self):
        path = docx.write(sample_doc(self.tmp), os.path.join(self.tmp, "c.docx"))
        names = self._check_zip(path, ["[Content_Types].xml", "word/document.xml", "word/styles.xml",
                                       "word/_rels/document.xml.rels", "_rels/.rels", "docProps/core.xml"])
        self.assertEqual(len([n for n in names if n.startswith("word/media/")]), 3)

    @unittest.skipUnless(pdf.available(), "LibreOffice absent")
    def test_relecture_libreoffice_et_pdf(self):
        for writer, name in ((odt.write, "c.odt"), (docx.write, "c.docx")):
            src = writer(sample_doc(self.tmp), os.path.join(self.tmp, name))
            dest = os.path.join(self.tmp, name + ".pdf")
            pdf.convert(src, dest)
            with open(dest, "rb") as f:
                head = f.read(5)
            self.assertEqual(head, b"%PDF-")
            self.assertGreater(os.path.getsize(dest), 10_000)

    def test_pdf_sans_libreoffice(self):
        old = os.environ.get("PATH", "")
        try:
            os.environ["PATH"] = self.tmp
            if pdf.find_soffice() is not None:
                self.skipTest("LibreOffice trouvé hors du PATH")
            self.assertFalse(pdf.available())
            with self.assertRaises(pdf.PdfUnavailable):
                pdf.convert(os.path.join(self.tmp, "x.odt"), os.path.join(self.tmp, "x.pdf"))
        finally:
            os.environ["PATH"] = old
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x.pdf")))


class Demonstration(TmpCase):
    def test_deux_voyages_tous_formats(self):
        demo = demo_carnets.build(self.tmp)
        before = snapshot(demo["sources"])
        formats = ("html", "odt", "docx") + (("pdf",) if pdf.available() else ())
        res = demo_carnets.export_all(demo, self.tmp, os.path.join(self.tmp, "tuiles-vides"), formats)
        v1, v2 = demo["voyages"]
        self.assertEqual(res[(v1, "odt")]["photos"], 8)                  # 9 photos, 1 écartée
        self.assertEqual(res[(v2, "odt")]["prepared"], 6)
        for r in res.values():
            self.assertTrue(os.path.isfile(r["path"]))
        days2 = demo["store"].days(v2)
        self.assertEqual([len(d["photos"]) for d in days2], [3, 2, 1])   # photos sans GPS dans leur jour
        prepared = {(p["scope"], p["key"]): (p["path"], 120, 80) for d in days2 for p in d["photos"]}
        doc = carnet.build(demo["store"].get(v2), days2, prepared, {})
        self.assertEqual(len(carnet.build(demo["store"].get(v2), days2, {}, {}).sections), 1)   # rien à montrer
        titles = [s.title for s in doc.sections]
        self.assertEqual(titles[0], "Le voyage")
        self.assertIsNone(days2[-1]["day"])
        self.assertEqual(titles[-1], "Sans date")
        self.assertEqual(snapshot(demo["sources"]), before)              # sources jamais modifiées
        demo["store"].close()


if __name__ == "__main__":
    unittest.main()
