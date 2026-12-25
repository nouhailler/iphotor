"""Tests sans interface de la recherche visuelle locale (V4, étape 5) : empreinte, index reprenable,
recherche, pertinence sur le jeu de démonstration, lecture seule, absence de réseau.
DINOv2 n'est testé que si le modèle est présent (IPHOTOR_VISUEL_MODELES) avec onnxruntime et numpy."""

from __future__ import annotations

import io
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import demo_visuel as dv  # noqa: E402
from helpers import snapshot  # noqa: E402
from iphotorlib import visuel  # noqa: E402


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="iphotor-visuel-")
        cls.imgs = os.path.join(cls.tmp, "images")
        cls.truth = dv.build(cls.imgs)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def items(self, names=None):
        return [visuel.Item(n, os.path.join(self.imgs, n)) for n in sorted(names or self.truth)]

    def index(self, name="index.sqlite3"):
        idx = visuel.VisualIndex(os.path.join(self.tmp, "cache", name))
        idx.clear()
        return idx


class Signature(Base):
    def test_vecteur_unitaire_et_stable(self):
        img = dv.load_image(os.path.join(self.imgs, "collines-0.jpg"))
        a, b = visuel.signature(img), visuel.signature(img)
        self.assertEqual(len(a), 153)
        self.assertEqual(a, b)
        self.assertAlmostEqual(sum(x * x for x in a), 1.0, places=5)

    def test_formats_et_tailles(self):
        for name in ("collines-9.bmp", "mer-5.tif", "ville-3.webp", "fleurs-1.png", "foret-2.jpg"):
            v = visuel.signature(dv.load_image(os.path.join(self.imgs, name)))
            self.assertEqual(len(v), 153, name)

    def test_similarite_lisible(self):
        self.assertEqual(visuel.similarity(0.999, visuel.SIGNATURE, 0.3)[1], "identique ou presque")
        self.assertEqual(visuel.similarity(0.3, visuel.SIGNATURE, 0.3)[0], 0)
        self.assertEqual(visuel.similarity(0.4, visuel.SIGNATURE, 0.3)[1], "lointaine")
        self.assertGreater(visuel.similarity(0.9, visuel.SIGNATURE, 0.3)[0], 80)


class Index(Base):
    def test_lecture_seule(self):
        before = snapshot(self.imgs)
        idx = self.index()
        visuel.build(idx, self.items(), visuel.SIGNATURE, visuel.Embedder(visuel.SIGNATURE), dv.load_image)
        self.assertEqual(snapshot(self.imgs), before)
        self.assertFalse(idx.path.startswith(self.imgs))

    def test_interruption_reprise_et_changements(self):
        idx = self.index()
        emb = visuel.Embedder(visuel.SIGNATURE)
        cancel = threading.Event()

        def prog(d, n, _l):
            if d >= 20:
                cancel.set()
        s1 = visuel.build(idx, self.items(), visuel.SIGNATURE, emb, dv.load_image, prog, cancel, batch=5)
        self.assertTrue(s1["cancelled"])
        done1 = s1["done"] + s1["failed"]
        self.assertGreaterEqual(done1, 20)
        self.assertGreaterEqual(idx.counts(visuel.SIGNATURE)[0] + idx.counts(visuel.SIGNATURE)[1], 20)
        s2 = visuel.build(idx, self.items(), visuel.SIGNATURE, emb, dv.load_image)
        self.assertFalse(s2["cancelled"])
        self.assertGreaterEqual(s2["reused"], 20)              # rien de ce qui était fait n'est recalculé
        self.assertEqual(s2["reused"] + s2["done"] + s2["failed"], len(self.truth))
        ok, bad = idx.counts(visuel.SIGNATURE)
        self.assertEqual((ok, bad), (len(self.truth) - 1, 1))  # abime.jpg
        _v, fails = idx.known(visuel.SIGNATURE)
        self.assertIn("abime.jpg", fails)
        # troisième passage : tout est réutilisé
        s3 = visuel.build(idx, self.items(), visuel.SIGNATURE, emb, dv.load_image)
        self.assertEqual((s3["done"], s3["reused"]), (0, len(self.truth)))
        # fichier modifié (dans une copie) : recalculé ; fichier disparu : signalé
        copy_dir = os.path.join(self.tmp, "copie")
        shutil.copytree(self.imgs, copy_dir, dirs_exist_ok=True)
        items = [visuel.Item(n, os.path.join(copy_dir, n)) for n in ("mer-0.jpg", "mer-1.png")]
        idx2 = self.index("copie.sqlite3")
        visuel.build(idx2, items, visuel.SIGNATURE, emb, dv.load_image)
        dv.draw("ville", 7, (640, 420)).save(os.path.join(copy_dir, "mer-0.jpg"), "JPEG")
        os.remove(os.path.join(copy_dir, "mer-1.png"))
        s4 = visuel.build(idx2, items, visuel.SIGNATURE, emb, dv.load_image)
        self.assertEqual((s4["done"], s4["missing"]), (1, 1))
        # réindexation complète
        s5 = visuel.build(idx, self.items(), visuel.SIGNATURE, emb, dv.load_image, reindex=True)
        self.assertEqual(s5["reused"], 0)

    def test_suppression_de_l_index_seul(self):
        idx = self.index()
        visuel.build(idx, self.items(["mer-0.jpg"]), visuel.SIGNATURE, visuel.Embedder(visuel.SIGNATURE),
                     dv.load_image)
        before = snapshot(self.imgs)
        self.assertTrue(idx.exists())
        idx.clear()
        self.assertFalse(idx.exists())
        self.assertEqual(snapshot(self.imgs), before)


class Recherche(Base):
    def test_pertinence_signature(self):
        r = dv.evaluate(self.imgs, self.truth, visuel.SIGNATURE)
        self.assertEqual(r["identical"], len(dv.BASES))                 # copie exacte : « identique ou presque »
        self.assertGreaterEqual(r["variants_found"], 26)                 # sur 32 variantes
        self.assertGreaterEqual(r["scene_p5"], 0.9)                      # même famille parmi les 5 premiers
        for q, hits in r["examples"].items():
            scores = [s for _k, s, _d in hits]
            self.assertEqual(scores, sorted(scores, reverse=True), q)  # classement décroissant

    def test_numpy_et_python_pur_identiques(self):
        idx = self.index()
        visuel.build(idx, self.items(), visuel.SIGNATURE, visuel.Embedder(visuel.SIGNATURE), dv.load_image)
        names, vecs = idx.load(visuel.SIGNATURE)
        q = list(idx.vector("ville-1.png", visuel.SIGNATURE))
        a = visuel.search(q, names, vecs, 10, exclude=["ville-1.png"])
        with mock.patch.object(visuel, "numpy_module", return_value=None):
            names2, vecs2 = idx.load(visuel.SIGNATURE)
            b = visuel.search(q, names2, vecs2, 10, exclude=["ville-1.png"])
        self.assertEqual([k for k, _s in a.hits], [k for k, _s in b.hits])
        self.assertAlmostEqual(a.baseline, b.baseline, delta=0.02)
        self.assertNotIn("ville-1.png", [k for k, _s in a.hits])

    def test_image_externe_sans_index(self):
        idx = self.index()
        visuel.build(idx, self.items(), visuel.SIGNATURE, visuel.Embedder(visuel.SIGNATURE), dv.load_image)
        names, vecs = idx.load(visuel.SIGNATURE)
        ext = os.path.join(self.tmp, "externe.jpg")
        dv.variant(dv.draw("foret", 4, dv.SIZES[4]), "recadree").save(ext, "JPEG", quality=60)
        before = os.path.getmtime(ext)
        q = visuel.signature(dv.load_image(ext))
        r = visuel.search(q, names, vecs, 5)
        self.assertEqual(r.hits[0][0], "foret-4.jpg")
        self.assertEqual(os.path.getmtime(ext), before)
        self.assertNotIn("externe.jpg", idx.known(visuel.SIGNATURE)[0])  # jamais ajoutée à l'index


class Reseau(Base):
    def test_aucun_appel_reseau(self):
        calls = []

        def refuse(*a, **k):
            calls.append(a)
            raise OSError("réseau interdit")
        with mock.patch.object(socket.socket, "connect", refuse), \
                mock.patch.object(socket, "getaddrinfo", refuse), \
                mock.patch.object(socket, "create_connection", refuse):
            idx = self.index()
            visuel.build(idx, self.items(), visuel.SIGNATURE, visuel.Embedder(visuel.SIGNATURE), dv.load_image)
            names, vecs = idx.load(visuel.SIGNATURE)
            visuel.search(list(idx.vector("mer-2.jpg", visuel.SIGNATURE)), names, vecs, 10)
        self.assertEqual(calls, [])

    def test_telechargement_verifie(self):
        """Modèle corrompu (empreinte SHA-256 fausse) : refusé, aucun fichier laissé."""
        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        d = os.path.join(self.tmp, "modeles")
        with mock.patch.object(visuel.urllib.request, "urlopen", return_value=Resp(b"x" * 1000)):
            with self.assertRaises(ValueError):
                visuel.install_model(d, "test")
        self.assertFalse(visuel.model_installed(d))
        self.assertEqual(os.listdir(d), [])

    def test_variante_compatible(self):
        """V4 (étape 7) : si cet onnxruntime n'exécute pas l'int8 (cas d'onnxruntime 1.21 de Debian 13),
        l'installation retire l'int8 et garde l'uint8 ; ses vecteurs ont leur propre clé d'index."""
        d = os.path.join(self.tmp, "modeles-var")
        fetched = []

        def fake_download(model_dir, variant, ua, progress, cancel):
            fetched.append(variant)
            os.makedirs(model_dir, exist_ok=True)
            with open(os.path.join(model_dir, visuel.DINO_VARIANTS[variant][0]), "wb") as fh:
                fh.write(b"\0" * visuel.DINO_SIZE)

        def fake_ok(path):
            return path.endswith(visuel.DINO_VARIANTS["uint8"][0])
        with mock.patch.object(visuel, "_download", fake_download), \
                mock.patch.object(visuel, "_session_ok", fake_ok), \
                mock.patch.object(visuel, "onnx_available", lambda: (True, "test")):
            visuel._USABLE.clear()
            path = visuel.install_model(d, "test")
            self.assertEqual(fetched, ["int8", "uint8"])
            self.assertTrue(path.endswith("dinov2-small-uint8.onnx"))
            self.assertEqual(visuel.installed_variants(d), ["uint8"])       # l'int8 inutilisable est retiré
            self.assertEqual(visuel.usable_variant(d), "uint8")
            self.assertEqual(visuel.index_key(visuel.DINO, d), "dinov2-u8")
            # onnxruntime récent : l'int8 est préféré et garde la clé « dinov2 » (index existants valables)
            visuel._USABLE.clear()
            fake_download(d, "int8", "", None, None)
            with mock.patch.object(visuel, "_session_ok", lambda path: True):
                self.assertEqual(visuel.usable_variant(d), "int8")
                self.assertEqual(visuel.index_key(visuel.DINO, d), "dinov2")
        visuel._USABLE.clear()
        self.assertEqual(visuel.index_key(visuel.SIGNATURE, d), "signature")


MODEL_DIR = os.environ.get("IPHOTOR_VISUEL_MODELES", "")


@unittest.skipUnless(visuel.onnx_available()[0] and MODEL_DIR and visuel.model_installed(MODEL_DIR),
                     "DINOv2 : onnxruntime, numpy ou le modèle absents (IPHOTOR_VISUEL_MODELES)")
class Dinov2(Base):
    def test_pertinence_dinov2(self):
        r = dv.evaluate(self.imgs, self.truth, visuel.DINO, MODEL_DIR)
        self.assertGreaterEqual(r["identical"], 3)
        self.assertGreaterEqual(r["variants_found"], 22)
        self.assertGreaterEqual(r["scene_p5"], 0.9)
        self.assertEqual(r["stats"]["failed"], 1)


if __name__ == "__main__":
    unittest.main()
