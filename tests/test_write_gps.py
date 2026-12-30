"""V5 — tests du mode WRITE (coordonnées GPS des JPEG du mode dossier), sans interface.

Fichiers réels sur le disque, ExifTool réel : aucun mock ne remplace une écriture. Quelques fonctions
sont remplacées le temps d'un test pour provoquer une panne (erreur d'ExifTool, modification
concurrente) ; l'interruption brutale est une vraie coupure (``kill -9`` d'un processus qui écrit), et
le disque plein un vrai petit système de fichiers (tmpfs monté dans un espace de noms utilisateur).

Les JPEG sont **générés** (helpers.scene) : aucune photo privée. Plan : docs/testing/WRITE_TEST_PLAN.md.

    python3 -m unittest discover -s tests -p "test_write_gps.py"
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageCms  # noqa: E402

from helpers import make_exif, scene, snapshot, diff  # noqa: E402
from iphotorlib.ecriture import (autorisation, exiftool, gps, historique, journal as J,  # noqa: E402
                                 sauvegarde, service, verification)
from iphotorlib.ecriture import erreurs as E  # noqa: E402
from iphotorlib.ecriture.erreurs import WriteRefused  # noqa: E402

HAVE_EXIFTOOL = exiftool.find() is not None
LINUX = sys.platform.startswith("linux")
GPS_KEYS = ("GPS:", "Composite:GPS")


def sha(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def meta(path: str) -> dict:
    out = subprocess.run(["exiftool", "-j", "-G1", "-a", "-n", "--", path], capture_output=True, text=True).stdout
    return json.loads(out)[0]


def pixels(path: str):
    with Image.open(path) as im:
        im.load()
        return im.size, im.mode, im.info.get("icc_profile"), im.tobytes()


def scan(path: str) -> bytes:
    """Flux compressé, à partir du premier SOS (lecteur indépendant de verification.jpeg_parts)."""
    data = open(path, "rb").read()
    pos = 2
    while pos < len(data):
        marker = data[pos + 1]
        if marker == 0xDA:
            return data[pos:]
        pos += 2 + int.from_bytes(data[pos + 2:pos + 4], "big")
    raise AssertionError("pas de SOS")


def makernote(path: str):
    with Image.open(path) as im:
        return im.getexif().get_ifd(0x8769).get(0x927C)


ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
MAKERNOTE = b"IPHOTOR-TEST\x00" + bytes(range(256))


def make_jpeg(path: str, kind: str = "plain", seed: int = 1) -> str:
    """JPEG généré. ``kind`` : plain (EXIF sans GPS), gps, full (GPS, orientation, ICC, MakerNote, XMP,
    IPTC, vignette), vignette (comme full, sans GPS), noexif, gray, progressive."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = scene(480, 320, seed=seed)
    if kind == "noexif":
        img.save(path, "JPEG", quality=88)
        return path
    if kind == "gray":
        img.convert("L").save(path, "JPEG", quality=88, exif=make_exif())
        return path
    if kind == "progressive":
        img.save(path, "JPEG", quality=88, progressive=True, exif=make_exif())
        return path
    ex = make_exif(gps=(43.6047, 1.4442) if kind in ("gps", "full") else None)
    kw = {}
    if kind in ("full", "vignette"):
        ex[0x0112] = 6                                   # orientation : rotation de 90°
        ex.get_ifd(0x8769)[0x927C] = MAKERNOTE           # bloc MakerNotes (constructeur inconnu)
        kw["icc_profile"] = ICC
    img.save(path, "JPEG", quality=88, exif=ex, **kw)
    if kind in ("full", "vignette"):
        thumb = path + ".vignette.jpg"
        scene(160, 107, seed=seed).save(thumb, "JPEG", quality=80)
        subprocess.run(["exiftool", "-q", "-q", "-overwrite_original", "-XMP-dc:Title=Lac d'essai",
                        "-IPTC:Keywords=essai", f"-ThumbnailImage<={thumb}", "--", path], check=True)
        os.unlink(thumb)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        if not LINUX:
            self.skipTest("mode WRITE : Linux seulement")
        if not HAVE_EXIFTOOL:
            self.skipTest("ExifTool absent (paquet libimage-exiftool-perl)")
        self.tmp = tempfile.mkdtemp(prefix="iphotor-write-")
        self.root = os.path.join(self.tmp, "photos")
        self.backup = os.path.join(self.tmp, "sauvegardes")
        os.makedirs(self.root)
        os.makedirs(self.backup)
        self.jpath = os.path.join(self.tmp, "donnees", "journal.sqlite3")
        self.svc = service.WriteService(J.Journal(self.jpath))
        self.ctx = autorisation.Context(True, self.root, (), (self.backup,))

    def tearDown(self):
        for d, dirs, _files in os.walk(self.tmp):
            for x in dirs:
                try:
                    os.chmod(os.path.join(d, x), 0o755)
                except OSError:
                    pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- outils -----------------------------------------------------------------------------
    def photo(self, name: str = "a.jpg", kind: str = "plain", seed: int = 1) -> str:
        return make_jpeg(os.path.join(self.root, name), kind, seed)

    def write(self, path: str, lat=45.899247, lon=6.129384, alt=None, ctx=None):
        t = self.svc.inspect_writable_file(path, ctx or self.ctx)
        return self.svc.write_gps_metadata(t.id, lat, lon, alt, self.backup, confirmed=True)

    def refused(self, code: str, fn, *a, **kw) -> WriteRefused:
        with self.assertRaises(WriteRefused) as cm:
            fn(*a, **kw)
        self.assertEqual(cm.exception.code, code, cm.exception.message)
        return cm.exception

    def backups(self) -> list:
        out = []
        for d, _dirs, files in os.walk(self.backup):
            if sauvegarde.MANIFEST in files:
                out.append(os.path.join(d, sauvegarde.MANIFEST))
        return out

    def last_status(self, path: str) -> str:
        ops = [d for d in self.svc.journal.history(path) if d["kind"] == "gps" and d["status"] != J.REFUSED]
        return ops[0]["status"] if ops else ""

    def temps(self) -> list:
        return [f for f in os.listdir(self.root) if f.startswith(".iphotor-")]


# =============================================================================================
class Fonctionnels(Base):
    def test_ajouter_des_coordonnees(self):
        p = self.photo("sans_gps.jpg")
        st0 = os.stat(p)
        res = self.write(p, 45.899247, 6.129384)
        m = meta(p)
        self.assertAlmostEqual(m["GPS:GPSLatitude"], 45.899247, places=5)
        self.assertAlmostEqual(m["GPS:GPSLongitude"], 6.129384, places=5)
        self.assertEqual(m["GPS:GPSLatitudeRef"], "N")
        self.assertIn("GPS:GPSVersionID", m)                       # accepté : photo sans bloc GPS
        self.assertEqual(os.stat(p).st_mtime_ns, st0.st_mtime_ns)    # date conservée
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), stat.S_IMODE(st0.st_mode))
        self.assertEqual(self.last_status(p), J.VERIFIED)
        self.assertEqual(res.sha_after, sha(p))
        self.assertEqual(self.temps(), [])

    def test_modifier_des_coordonnees_existantes(self):
        p = self.photo("avec_gps.jpg", "gps")
        self.write(p, -33.856784, 151.215297, 12.5)
        m = meta(p)
        self.assertAlmostEqual(m["GPS:GPSLatitude"], 33.856784, places=5)
        self.assertEqual(m["GPS:GPSLatitudeRef"], "S")
        self.assertAlmostEqual(m["GPS:GPSLongitude"], 151.215297, places=5)
        self.assertAlmostEqual(m["GPS:GPSAltitude"], 12.5, places=1)
        self.assertEqual(self.last_status(p), J.VERIFIED)

    def test_annuler_apres_previsualisation(self):
        p = self.photo()
        before = sha(p)
        t = self.svc.inspect_writable_file(p, self.ctx)
        pv = self.svc.preview_gps_change(t.id, 45.0, 6.0)
        self.assertIn("GPS:GPSLatitude", pv.fields)
        self.assertTrue(pv.adds_version_id)
        self.assertEqual(sha(p), before)                              # rien d'écrit
        self.assertEqual(self.backups(), [])

    def test_refuser_sans_confirmation(self):
        p = self.photo()
        before = sha(p)
        t = self.svc.inspect_writable_file(p, self.ctx)
        self.refused(E.CONFIRMATION_ABSENTE, self.svc.write_gps_metadata, t.id, 45, 6, None, self.backup, False)
        self.assertEqual(sha(p), before)
        self.assertEqual(self.backups(), [])

    def test_coordonnees_invalides(self):
        p = self.photo()
        before = sha(p)
        t = self.svc.inspect_writable_file(p, self.ctx)
        for lat, lon, alt in ((91, 0, None), (-90.0001, 0, None), (0, 180.5, None), (0, -181, None),
                              ("abc", 0, None), (float("nan"), 0, None), (0, float("inf"), None),
                              (45, 6, 1e9), (45, 6, "haut"), (None, 6, None)):
            self.refused(E.COORDONNEES, self.svc.preview_gps_change, t.id, lat, lon, alt)
            self.refused(E.COORDONNEES, self.svc.write_gps_metadata, t.id, lat, lon, alt, self.backup, True)
        self.assertEqual(sha(p), before)
        self.assertEqual(self.backups(), [])
        self.assertEqual(gps.validate("45,8992", "−6,1294").lon, -6.1294)     # saisie française admise
        self.assertAlmostEqual(gps.parse_coordinate("45° 53′ 57,29″ N", True), 45.899247, places=5)

    def test_fichiers_non_autorises(self):
        outside = make_jpeg(os.path.join(self.tmp, "ailleurs", "x.jpg"))
        self.refused(E.HORS_RACINE, self.svc.inspect_writable_file, outside, self.ctx)
        p = self.photo()
        for ctx in (autorisation.Context(False, self.root), autorisation.Context(True, "")):
            self.refused(E.MODE_NON_DOSSIER, self.svc.inspect_writable_file, p, ctx)   # bibliothèque, album virtuel
        prot = autorisation.Context(True, self.root, (self.root,), ())
        self.refused(E.SOURCE_PROTEGEE, self.svc.inspect_writable_file, p, prot)
        self.refused(E.HORS_RACINE, self.svc.inspect_writable_file, self.root, self.ctx)

    def test_bibliotheques_apple_refusees(self):
        cases = {
            "iPhoto Library/Masters/2015/a.jpg": None,
            "Photos Library.photoslibrary/originals/A/a.jpg": None,
            "Vieille.aplibrary/Masters/a.jpg": None,
            "Biblio/Data/a.jpg": "AlbumData.xml",
            "Moderne/originals/a.jpg": "database/Photos.sqlite",
        }
        for rel, marker in cases.items():
            p = make_jpeg(os.path.join(self.root, rel))
            if marker:
                top = os.path.join(self.root, rel.split("/")[0])
                os.makedirs(os.path.dirname(os.path.join(top, marker)), exist_ok=True)
                open(os.path.join(top, marker), "w").close()
            e = self.refused(E.BIBLIOTHEQUE_APPLE, self.svc.inspect_writable_file, p, self.ctx)
            self.assertIn("bibliothèque Apple", e.message)

    def test_fichiers_non_selectionnes_inchanges(self):
        a = self.photo("a.jpg", seed=1)
        for i in range(2, 6):
            self.photo(f"autre{i}.jpg", "gps" if i % 2 else "plain", seed=i)
        os.makedirs(os.path.join(self.root, "sous"))
        self.photo("sous/b.jpg", seed=9)
        before = snapshot(self.root)
        self.write(a)
        changed = diff(before, snapshot(self.root))
        self.assertEqual(changed, [a], changed)

    def test_fichier_et_dossier_en_lecture_seule(self):
        if os.geteuid() == 0:
            self.skipTest("root ignore les droits")
        p = self.photo()
        os.chmod(p, 0o444)
        self.refused(E.PERMISSION, self.svc.inspect_writable_file, p, self.ctx)
        os.chmod(p, 0o644)
        os.chmod(self.root, 0o555)
        try:
            self.refused(E.PERMISSION, self.svc.inspect_writable_file, p, self.ctx)
        finally:
            os.chmod(self.root, 0o755)

    def test_restaurer_l_original(self):
        p = self.photo("r.jpg", "full")
        before, st0 = sha(p), os.stat(p)
        res = self.write(p, 48.858370, 2.294481)
        self.assertNotEqual(sha(p), before)
        plan = self.svc.plan_restore(res.manifest, self.ctx)
        self.assertFalse(plan.identical)
        self.assertTrue(plan.matches_written)
        self.refused(E.CONFIRMATION_ABSENTE, self.svc.restore_original, plan, False)
        final = self.svc.restore_original(plan, confirmed=True)
        self.assertEqual(final, before)
        self.assertEqual(sha(p), before)
        self.assertEqual(os.stat(p).st_mtime_ns, st0.st_mtime_ns)
        m = sauvegarde.read_manifest(res.manifest)
        self.assertEqual(len(m["restorations"]), 1)
        self.assertEqual(self.last_status(p), J.RESTORED)
        self.assertTrue(os.path.isfile(res.backup))               # la sauvegarde est gardée
        self.assertEqual(self.temps(), [])

    def test_restaurer_un_fichier_modifie_depuis(self):
        p = self.photo()
        before = sha(p)
        res = self.write(p)
        with open(p, "ab") as f:                                  # modification extérieure après l'écriture
            f.write(b"\x00")
        plan = self.svc.plan_restore(res.manifest, self.ctx)
        self.assertTrue(plan.changed_since)
        self.assertEqual(self.svc.restore_original(plan, confirmed=True), before)

    def test_erreur_d_exiftool_pendant_l_ecriture(self):
        p = self.photo()
        before = sha(p)
        boom = WriteRefused(E.EXIFTOOL_ERREUR, "panne simulée")
        with mock.patch.object(exiftool, "write_gps", side_effect=boom):
            self.refused(E.EXIFTOOL_ERREUR, self.write, p)
        self.assertEqual(sha(p), before)
        self.assertEqual(self.last_status(p), J.FAILED)
        self.assertEqual(self.temps(), [])
        self.assertEqual(len(self.backups()), 1)                  # la sauvegarde faite reste

    def test_verification_du_temporaire_en_echec(self):
        p = self.photo()
        before = sha(p)
        real = exiftool.write_gps

        def altered(tool, src, dst, point):                       # écrit aussi un autre champ
            real(tool, src, dst, point)
            subprocess.run(["exiftool", "-q", "-q", "-overwrite_original", "-Artist=Intrus", "--", dst], check=True)
        with mock.patch.object(exiftool, "write_gps", altered):
            e = self.refused(E.VERIFICATION_ECHEC, self.write, p)
        self.assertIn("Artist", e.message)
        self.assertEqual(sha(p), before)
        self.assertEqual(self.last_status(p), J.FAILED)
        self.assertEqual(self.temps(), [])

    def test_echec_apres_le_remplacement_puis_restauration(self):
        p = self.photo()
        before = sha(p)
        real = verification.verify
        calls = []

        def second_fails(*a, **kw):
            calls.append(1)
            if len(calls) == 2:                                   # vérification finale, après os.replace
                raise WriteRefused(E.VERIFICATION_ECHEC, "panne simulée après le remplacement")
            return real(*a, **kw)
        with mock.patch.object(verification, "verify", second_fails):
            e = self.refused(E.VERIFICATION_ECHEC, self.write, p)
        self.assertIn("restaurez", e.message)
        self.assertEqual(self.last_status(p), J.RECOVERY_REQUIRED)
        entry = historique.to_check(self.svc.journal)[0]
        self.assertTrue(entry.restorable)
        plan = self.svc.plan_restore(entry.manifest, self.ctx)
        self.assertEqual(self.svc.restore_original(plan, confirmed=True), before)


# =============================================================================================
class Integrite(Base):
    KINDS = ("plain", "gps", "full", "vignette", "noexif", "gray", "progressive")

    def test_integrite_de_chaque_variante(self):
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                p = self.photo(f"{kind}.jpg", kind, seed=len(kind))
                orig_sha, m0, px0, sc0, mk0 = sha(p), meta(p), pixels(p), scan(p), makernote(p)
                res = self.write(p, 45.899247, -6.129384, 1012.3)
                # 1. sauvegarde : SHA-256 égal à l'original, manifeste vérifié
                self.assertEqual(sha(res.backup), orig_sha)
                self.assertEqual(sauvegarde.verify(res.manifest)["backup"]["sha256"], orig_sha)
                # 2. coordonnées relues par ExifTool et par Pillow
                m1 = meta(p)
                self.assertAlmostEqual(m1["GPS:GPSLatitude"], 45.899247, places=5)
                self.assertAlmostEqual(m1["GPS:GPSLongitude"], 6.129384, places=5)
                self.assertEqual(m1["GPS:GPSLongitudeRef"], "W")
                self.assertAlmostEqual(m1["GPS:GPSAltitude"], 1012.3, places=1)
                la, lo, al = verification._pillow_gps(p)
                self.assertAlmostEqual(la, 45.899247, places=5)
                self.assertAlmostEqual(lo, -6.129384, places=5)
                self.assertAlmostEqual(al, 1012.3, places=1)
                # 3. métadonnées non ciblées identiques (hors GPS, fichier, et champs créés si absents)
                created = set(verification.CREATED_IF_ABSENT)
                moved = {k for k in m0 if k.rpartition(":")[2] in verification.POINTER_TAGS}
                others = {k for k in set(m0) | set(m1)
                          if not k.startswith(GPS_KEYS + ("System:", "File:FileModifyDate", "SourceFile", "ExifTool:"))}
                bad = [k for k in others if m0.get(k) != m1.get(k) and not (k in created and k not in m0)
                       and k not in moved]
                self.assertEqual(bad, [], f"{kind} : {[(k, m0.get(k), m1.get(k)) for k in bad]}")
                self.assertEqual(m0.get("IFD0:Orientation"), m1.get("IFD0:Orientation"))
                self.assertEqual(mk0, makernote(p))                 # MakerNotes : octets identiques
                # 4. pixels décodés, dimensions, mode, profil ICC, flux compressé
                self.assertEqual(px0, pixels(p))
                self.assertEqual(sc0, scan(p))
                # 5. lisibilité
                with Image.open(p) as im:
                    im.verify()
                self.assertNotIn("ExifTool:Error", m1)
                # 6. restauration exacte
                plan = self.svc.plan_restore(res.manifest, self.ctx)
                self.assertEqual(self.svc.restore_original(plan, confirmed=True), orig_sha)
                self.assertEqual(sha(p), orig_sha)

    def test_variante_complete_contient_bien_ce_qui_est_verifie(self):
        p = self.photo("full.jpg", "full")
        m = meta(p)
        self.assertEqual(m.get("IFD0:Orientation"), 6)
        self.assertIn("IFD1:ThumbnailImage", m)
        self.assertEqual(m.get("XMP-dc:Title"), "Lac d'essai")
        self.assertEqual(m.get("IPTC:Keywords"), "essai")
        self.assertEqual(makernote(p), MAKERNOTE)
        self.assertEqual(pixels(p)[2], ICC)

    def test_vignette_incorporee_deplacee_mais_identique(self):
        p = self.photo("v.jpg", "vignette")                     # sans GPS : le bloc ajouté déplace la vignette
        res = self.write(p)
        self.assertIn("IFD1:ThumbnailOffset", res.report["moved"])
        self.assertIn("IFD1:ThumbnailImage", res.report["embedded_identical"])


# =============================================================================================
class Securite(Base):
    def test_traversee_de_chemin(self):
        outside = make_jpeg(os.path.join(self.tmp, "x.jpg"))
        before = sha(outside)
        os.makedirs(os.path.join(self.root, "sous"))
        for path in (os.path.join(self.root, "..", "x.jpg"), os.path.join(self.root, "sous", "..", "..", "x.jpg")):
            self.refused(E.HORS_RACINE, self.svc.inspect_writable_file, path, self.ctx)
        self.refused(E.FICHIER_ABSENT, self.svc.inspect_writable_file, self.root + "/a\x00.jpg", self.ctx)
        self.assertEqual(sha(outside), before)
        self.assertEqual(self.backups(), [])

    def test_liens_symboliques(self):
        target = make_jpeg(os.path.join(self.tmp, "cible.jpg"))
        os.symlink(target, os.path.join(self.root, "lien.jpg"))
        self.refused(E.LIEN_SYMBOLIQUE, self.svc.inspect_writable_file, os.path.join(self.root, "lien.jpg"), self.ctx)
        d = os.path.join(self.tmp, "vrai")
        make_jpeg(os.path.join(d, "b.jpg"))
        os.symlink(d, os.path.join(self.root, "dossier-lien"))
        self.refused(E.LIEN_SYMBOLIQUE, self.svc.inspect_writable_file,
                     os.path.join(self.root, "dossier-lien", "b.jpg"), self.ctx)
        inside = self.photo("vrai.jpg")
        os.symlink(inside, os.path.join(self.root, "lien-interne.jpg"))
        self.refused(E.LIEN_SYMBOLIQUE, self.svc.inspect_writable_file,
                     os.path.join(self.root, "lien-interne.jpg"), self.ctx)

    def test_lien_physique(self):
        p = self.photo()
        os.link(p, os.path.join(self.tmp, "autre-nom.jpg"))
        self.refused(E.LIEN_PHYSIQUE, self.svc.inspect_writable_file, p, self.ctx)

    def test_fichier_remplace_entre_inspection_et_ecriture(self):
        p = self.photo("a.jpg", seed=1)
        t = self.svc.inspect_writable_file(p, self.ctx)
        other = make_jpeg(os.path.join(self.tmp, "remplacant.jpg"), seed=7)
        os.replace(other, p)                                      # autre fichier, autre inode
        replaced = sha(p)
        self.refused(E.FICHIER_MODIFIE, self.svc.write_gps_metadata, t.id, 45, 6, None, self.backup, True)
        self.assertEqual(sha(p), replaced)
        self.assertEqual(self.backups(), [])

    def test_contenu_change_sans_changer_taille_ni_date(self):
        p = self.photo()
        t = self.svc.inspect_writable_file(p, self.ctx)
        st0 = os.stat(p)
        with open(p, "r+b") as f:                                 # même taille, même inode
            f.seek(st0.st_size - 10)
            f.write(b"\x00" * 4)
        os.utime(p, ns=(st0.st_atime_ns, st0.st_mtime_ns))         # même date
        self.refused(E.FICHIER_MODIFIE, self.svc.write_gps_metadata, t.id, 45, 6, None, self.backup, True)
        self.assertEqual(self.backups(), [])

    def test_modification_concurrente_pendant_l_ecriture(self):
        p = self.photo()
        real = exiftool.write_gps

        def meanwhile(tool, src, dst, point):
            real(tool, src, dst, point)
            with open(src, "ab") as f:                            # quelqu'un modifie l'original
                f.write(b"\xff\xd9")
        with mock.patch.object(exiftool, "write_gps", meanwhile):
            self.refused(E.FICHIER_MODIFIE, self.write, p)
        concurrent = sha(p)
        self.assertEqual(self.last_status(p), J.FAILED)
        self.assertEqual(self.temps(), [])                         # le temporaire est retiré
        self.assertEqual(sha(p), concurrent)                       # la version de l'autre n'est pas écrasée

    def test_sauvegarde_impossible_ou_refusee(self):
        p = self.photo()
        before = sha(p)
        t = self.svc.inspect_writable_file(p, self.ctx)
        for root, code in (("", E.SAUVEGARDE_DOSSIER), (os.path.join(self.tmp, "absent"), E.SAUVEGARDE_DOSSIER),
                           (os.path.join(self.root), E.SAUVEGARDE_DOSSIER)):
            self.refused(code, self.svc.write_gps_metadata, t.id, 45, 6, None, root, True)
        busy = os.path.join(self.tmp, "occupe")
        os.makedirs(busy)
        open(os.path.join(busy, "document.txt"), "w").close()
        self.refused(E.SAUVEGARDE_NON_DEDIE, self.svc.write_gps_metadata, t.id, 45, 6, None, busy, True)
        if os.geteuid() != 0:
            os.chmod(self.backup, 0o555)
            try:
                self.refused(E.SAUVEGARDE_DOSSIER, self.svc.write_gps_metadata, t.id, 45, 6, None, self.backup, True)
            finally:
                os.chmod(self.backup, 0o755)
        self.assertEqual(sha(p), before)

    def test_sauvegarde_ne_peut_pas_etre_contournee(self):
        p = self.photo()
        before = sha(p)
        calls = []
        with mock.patch.object(sauvegarde, "create", side_effect=OSError(5, "panne de copie simulée")), \
                mock.patch.object(exiftool, "write_gps", side_effect=lambda *a: calls.append(a)):
            self.refused(E.SAUVEGARDE_ECHEC, self.write, p)
        self.assertEqual(calls, [])                                # ExifTool n'a jamais été appelé
        self.assertEqual(sha(p), before)
        t = self.svc.inspect_writable_file(p, self.ctx)
        self.refused(E.SAUVEGARDE_DOSSIER, self.svc.write_gps_metadata, t.id, 45, 6, None, None, True)

    def test_sauvegardes_jamais_modifiables(self):
        res = self.write(self.photo())
        ctx = autorisation.Context(True, self.backup, (), ())       # même ouverte comme dossier, sans réglage
        self.refused(E.DOSSIER_SAUVEGARDE, self.svc.inspect_writable_file, res.backup, ctx)

    def test_jeton_inconnu_ou_expire(self):
        p = self.photo()
        self.refused(E.JETON_INCONNU, self.svc.write_gps_metadata, "0" * 32, 45, 6, None, self.backup, True)
        t = self.svc.inspect_writable_file(p, self.ctx)
        with mock.patch.object(service, "TICKET_TTL", -1):
            self.refused(E.JETON_INCONNU, self.svc.write_gps_metadata, t.id, 45, 6, None, self.backup, True)

    def test_sauvegarde_alteree_pas_de_restauration(self):
        p = self.photo()
        res = self.write(p)
        written = sha(p)
        with open(res.backup, "r+b") as f:
            f.seek(100)
            f.write(b"\x00\x00")
        self.refused(E.SAUVEGARDE_INVALIDE, self.svc.plan_restore, res.manifest, self.ctx)
        self.assertEqual(sha(p), written)

    def test_sans_exiftool_le_mode_write_est_desactive(self):
        p = self.photo()
        with mock.patch.object(exiftool, "find", return_value=None):
            ok, why = self.svc.available()
            self.assertFalse(ok)
            self.assertIn("libimage-exiftool-perl", why)
            self.refused(E.EXIFTOOL_ABSENT, self.svc.inspect_writable_file, p, self.ctx)

    def test_refus_journalises(self):
        p = self.photo()
        t = self.svc.inspect_writable_file(p, self.ctx)
        with self.assertRaises(WriteRefused):
            self.svc.write_gps_metadata(t.id, 45, 6, None, self.backup, False)
        refusals = [d for d in self.svc.journal.history(p) if d["status"] == J.REFUSED]
        self.assertTrue(any(d["code"] == E.CONFIRMATION_ABSENTE for d in refusals))


# =============================================================================================
CHILD = textwrap.dedent('''
    import os, sys, time
    sys.path.insert(0, {root!r})
    from iphotorlib.ecriture import autorisation, exiftool, journal as J, sauvegarde, service
    point, path, root, backup, jpath = sys.argv[1:6]

    class Journal(J.Journal):
        def record(self, op, kind, p, status, *a, **kw):
            super().record(op, kind, p, status, *a, **kw)
            if point == "sauvegarde" and status == J.BACKUP_CREATED:
                print("PRET", flush=True); time.sleep(60)

    real_write, real_fsync = exiftool.write_gps, sauvegarde._fsync_dir
    def write_gps(*a):
        real_write(*a)
        if point == "temporaire":
            print("PRET", flush=True); time.sleep(60)
    def fsync_dir(d):
        real_fsync(d)
        if point == "remplace" and os.path.realpath(d) == os.path.realpath(root):
            print("PRET", flush=True); time.sleep(60)
    exiftool.write_gps, sauvegarde._fsync_dir = write_gps, fsync_dir
    svc = service.WriteService(Journal(jpath))
    ctx = autorisation.Context(True, root, (), (backup,))
    t = svc.inspect_writable_file(path, ctx)
    svc.write_gps_metadata(t.id, 45.899247, 6.129384, None, backup, confirmed=True)
    print("FINI", flush=True)
''')


class InterruptionBrutale(Base):
    """Coupure réelle : le processus qui écrit est tué (SIGKILL) à trois moments de l'opération."""

    def interrupt(self, point: str, name: str) -> tuple:
        p = self.photo(name)
        before = sha(p)
        script = os.path.join(self.tmp, "ecrivain.py")
        with open(script, "w") as f:
            f.write(CHILD.format(root=ROOT))
        proc = subprocess.Popen([sys.executable, script, point, p, self.root, self.backup, self.jpath],
                                stdout=subprocess.PIPE, text=True)
        line = proc.stdout.readline().strip()
        self.assertEqual(line, "PRET")
        proc.send_signal(signal.SIGKILL)
        proc.wait(10)
        marked = historique.mark_interrupted(self.svc.journal)
        self.assertEqual(len(marked), 1)
        e = historique.to_check(self.svc.journal)[0]
        self.assertEqual(e.status, J.RECOVERY_REQUIRED)
        self.assertEqual(e.code, E.INTERROMPUE)
        return p, before, e

    def test_coupure_apres_la_sauvegarde(self):
        p, before, e = self.interrupt("sauvegarde", "s.jpg")
        self.assertEqual(sha(p), before)
        dg = historique.diagnose(e)
        self.assertEqual(dg.state, "intact")
        self.assertTrue(historique.settle(self.svc.journal, dg))
        self.assertEqual(self.svc.journal.get(e.op_id)["status"], J.FAILED)

    def test_coupure_avec_le_temporaire_ecrit(self):
        p, before, e = self.interrupt("temporaire", "t.jpg")
        self.assertEqual(sha(p), before)                           # l'original n'a pas été remplacé
        dg = historique.diagnose(e)
        self.assertEqual(dg.state, "intact")
        self.assertEqual(len(dg.temps), 1)
        moved = historique.stash_temp(dg, dg.temps[0])
        self.assertTrue(os.path.isfile(moved))
        self.assertEqual(self.temps(), [])
        self.assertTrue(os.path.isfile(e.manifest))                # rien n'est supprimé

    def test_coupure_apres_le_remplacement(self):
        p, before, e = self.interrupt("remplace", "r.jpg")
        self.assertNotEqual(sha(p), before)
        dg = historique.diagnose(e)
        self.assertEqual(dg.state, "modifie")
        self.assertTrue(dg.can_validate and dg.can_restore)
        self.svc.validate_interrupted(e.op_id)                     # vérification complète contre la sauvegarde
        self.assertEqual(self.svc.journal.get(e.op_id)["status"], J.VERIFIED)
        self.assertAlmostEqual(meta(p)["GPS:GPSLatitude"], 45.899247, places=5)

    def test_validation_refusee_si_le_fichier_a_ete_altere(self):
        p, before, e = self.interrupt("remplace", "x.jpg")
        subprocess.run(["exiftool", "-q", "-q", "-overwrite_original", "-Artist=Intrus", "--", p], check=True)
        with self.assertRaises(WriteRefused):
            self.svc.validate_interrupted(e.op_id)
        self.assertEqual(self.svc.journal.get(e.op_id)["status"], J.RECOVERY_REQUIRED)
        plan = self.svc.plan_restore(e.manifest, self.svc.recovery_context(p, (), (self.backup,)))
        self.assertEqual(self.svc.restore_original(plan, confirmed=True), before)

    def test_operation_vivante_laissee(self):
        p = self.photo()
        op = "vivante"
        self.svc.journal.record(op, "gps", p, J.WRITING)           # ce processus est vivant
        self.assertEqual(historique.mark_interrupted(self.svc.journal), [])


# =============================================================================================
FULL_DISK = textwrap.dedent('''
    import os, sys
    sys.path.insert(0, {root!r})
    sys.path.insert(0, {tests!r})
    from helpers import scene, make_exif
    from iphotorlib.ecriture import autorisation, journal as J, sauvegarde, service
    from iphotorlib.ecriture.erreurs import WriteRefused
    base, case, jpath = sys.argv[1:4]
    root, backup = os.path.join(base, "photos"), os.path.join(base, "sauvegardes")
    os.makedirs(root); os.makedirs(backup)
    p = os.path.join(root, "a.jpg")
    scene(900, 600, seed=4).save(p, "JPEG", quality=95, exif=make_exif())
    import hashlib
    before = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if case == "copie":
        sauvegarde.MARGIN = 0                     # la marge ne protège plus : la copie elle-même manque de place
    st = os.statvfs(base)
    free = st.f_bavail * st.f_frsize
    keep = {{"marge": 4096, "copie": os.path.getsize(p) // 2}}[case]
    with open(os.path.join(base, "remplissage"), "wb") as f:
        try:
            f.write(b"\\0" * max(0, free - keep))
        except OSError:
            pass
    svc = service.WriteService(J.Journal(jpath))
    ctx = autorisation.Context(True, root, (), (backup,))
    t = svc.inspect_writable_file(p, ctx)
    try:
        svc.write_gps_metadata(t.id, 45, 6, None, backup, confirmed=True)
        print("ECRIT")
    except WriteRefused as exc:
        print("REFUS", exc.code)
    after = hashlib.sha256(open(p, "rb").read()).hexdigest()
    left = [os.path.join(d, f) for d, _, fs in os.walk(backup) for f in fs if f != ".iphotor-sauvegardes"]
    tmp = [f for f in os.listdir(root) if f.startswith(".")]
    print("INTACT" if after == before else "MODIFIE", len(left), len(tmp))
''')

READONLY_DISK = textwrap.dedent('''
    import os, sys, subprocess
    sys.path.insert(0, {root!r})
    sys.path.insert(0, {tests!r})
    from helpers import scene, make_exif
    from iphotorlib.ecriture import autorisation, journal as J, service
    from iphotorlib.ecriture.erreurs import WriteRefused
    base, jpath = sys.argv[1:3]
    root = os.path.join(base, "photos"); os.makedirs(root)
    p = os.path.join(root, "a.jpg")
    scene(300, 200, seed=4).save(p, "JPEG", exif=make_exif())
    ro = os.path.join(os.path.dirname(base), "lecture-seule")
    subprocess.run(["mount", "--bind", base, ro], check=True)
    subprocess.run(["mount", "-o", "remount,bind,ro", ro], check=True)
    p = os.path.join(ro, "photos", "a.jpg")
    root = os.path.join(ro, "photos")
    svc = service.WriteService(J.Journal(jpath))
    try:
        svc.inspect_writable_file(p, autorisation.Context(True, root, (), ()))
        print("ACCEPTE")
    except WriteRefused as exc:
        print("REFUS", exc.code)
''')


def _userns_tmpfs() -> bool:
    if not LINUX or not shutil.which("unshare"):
        return False
    cp = subprocess.run(["unshare", "-r", "-m", "sh", "-c", "d=$(mktemp -d) && mount -t tmpfs -o size=1m tmpfs $d"],
                        capture_output=True)
    return cp.returncode == 0


class DisquePlein(Base):
    """Vrai petit système de fichiers (tmpfs de 3 Mo) monté dans un espace de noms utilisateur ; disque en
    lecture seule : le même, remonté en lecture seule par liaison (``mount --bind`` puis ``remount,ro``)."""

    def run_in_tmpfs(self, script: str, *args) -> str:
        if not _userns_tmpfs():
            self.skipTest("espace de noms utilisateur indisponible (unshare -r -m)")
        path = os.path.join(self.tmp, "script.py")
        with open(path, "w") as f:
            f.write(script.format(root=ROOT, tests=os.path.dirname(os.path.abspath(__file__))))
        mnt = os.path.join(self.tmp, "petit-disque")
        os.makedirs(mnt)
        os.makedirs(os.path.join(self.tmp, "lecture-seule"))
        cmd = (f"mount -t tmpfs -o size=3m tmpfs '{mnt}' && '{sys.executable}' '{path}' '{mnt}' "
               + " ".join(f"'{a}'" for a in args))
        cp = subprocess.run(["unshare", "-r", "-m", "sh", "-c", cmd], capture_output=True, text=True, timeout=120)
        self.assertEqual(cp.returncode, 0, cp.stderr[-800:])
        return cp.stdout

    def test_place_insuffisante_avant_la_copie(self):
        out = self.run_in_tmpfs(FULL_DISK, "marge", os.path.join(self.tmp, "j1.sqlite3")).split()
        self.assertEqual(out[:2], ["REFUS", E.DISQUE_PLEIN], out)
        self.assertEqual(out[2:], ["INTACT", "0", "0"], out)

    def test_disque_plein_pendant_la_copie(self):
        out = self.run_in_tmpfs(FULL_DISK, "copie", os.path.join(self.tmp, "j2.sqlite3")).split()
        self.assertEqual(out[:2], ["REFUS", E.DISQUE_PLEIN], out)
        self.assertEqual(out[2:], ["INTACT", "0", "0"], out)      # rien laissé à moitié

    def test_disque_monte_en_lecture_seule(self):
        out = self.run_in_tmpfs(READONLY_DISK, os.path.join(self.tmp, "j3.sqlite3")).split()
        self.assertEqual(out, ["REFUS", E.DISQUE_LECTURE_SEULE], out)


# =============================================================================================
class Formats(Base):
    """Seul le JPEG est activé : le contenu décide, pas l'extension."""

    def test_formats_non_valides_refuses(self):
        img = scene(120, 80, seed=2)
        files = {}
        for name, fmt in (("a.tif", "TIFF"), ("a.png", "PNG"), ("a.webp", "WEBP"), ("a.bmp", "BMP"), ("a.gif", "GIF")):
            path = os.path.join(self.root, name)
            img.save(path, fmt)
            files[name] = path
        tiff_as_jpg = os.path.join(self.root, "tiff-deguise.jpg")
        img.save(tiff_as_jpg, "TIFF")
        files["tiff-deguise.jpg"] = tiff_as_jpg
        heic = os.path.join(self.root, "a.heic")                   # en-tête HEIF (ftyp heic) : pas d'échantillon réel
        with open(heic, "wb") as f:
            f.write(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + bytes(64))
        files["a.heic"] = heic
        dng = os.path.join(self.root, "a.dng")                     # DNG : un TIFF
        img.save(dng, "TIFF")
        files["a.dng"] = dng
        for name, path in files.items():
            with self.subTest(name=name):
                before = sha(path)
                self.refused(E.FORMAT_NON_VALIDE, self.svc.inspect_writable_file, path, self.ctx)
                self.assertEqual(sha(path), before)

    def test_extension_trompeuse_refusee_des_l_inspection(self):
        """Un JPEG nommé .png ou .jfif : ExifTool refuse de l'écrire ; le refus doit venir de l'inspection,
        avant toute sauvegarde, et non d'un échec d'écriture."""
        for name in ("vraie-photo.png", "photo.jfif", "sans-extension"):
            with self.subTest(name=name):
                p = make_jpeg(os.path.join(self.root, name))
                before = sha(p)
                e = self.refused(E.FORMAT_NON_VALIDE, self.svc.inspect_writable_file, p, self.ctx)
                self.assertIn("Renommez", e.message)
                self.assertEqual(sha(p), before)
        self.assertEqual(self.backups(), [])

    def test_extensions_jpeg_acceptees(self):
        for name in ("a.jpg", "b.JPG", "c.jpeg", "d.JPEG", "e.jpe"):
            with self.subTest(name=name):
                p = make_jpeg(os.path.join(self.root, name))
                self.write(p)
                self.assertAlmostEqual(meta(p)["GPS:GPSLatitude"], 45.899247, places=5)

    def test_jpeg_tronque_jamais_remplace(self):
        p = self.photo("tronque.jpg")
        data = open(p, "rb").read()
        with open(p, "wb") as f:
            f.write(data[:len(data) * 2 // 3])
        before = sha(p)
        with self.assertRaises(WriteRefused):
            self.write(p)
        self.assertEqual(sha(p), before)
        self.assertEqual(self.temps(), [])


# =============================================================================================
class Architecture(unittest.TestCase):
    """Séparation READ ONLY / WRITE vérifiée dans le code."""

    def sources(self):
        for d, _dirs, files in os.walk(ROOT):
            if any(x in d for x in (os.sep + ".git", "__pycache__", os.sep + "dist", os.sep + "tests")):
                continue
            for f in files:
                if f.endswith(".py"):
                    yield os.path.join(d, f)

    def test_seul_le_paquet_ecriture_ecrit_avec_exiftool(self):
        allowed = os.path.join(ROOT, "iphotorlib", "ecriture", "exiftool.py")
        for path in self.sources():
            text = open(path, encoding="utf-8").read()
            for needle in ("-GPSLatitude=", "-overwrite_original", "-tagsFromFile"):
                if needle in text:
                    self.assertEqual(path, allowed, f"{needle} dans {path}")

    def test_aucun_module_de_lecture_n_importe_l_ecriture(self):
        lib = os.path.join(ROOT, "iphotorlib")
        for path in self.sources():
            if not path.startswith(lib) or os.sep + "ecriture" + os.sep in path:
                continue
            imports = [line for line in open(path, encoding="utf-8")
                       if line.lstrip().startswith(("import ", "from ")) and "ecriture" in line]
            self.assertEqual(imports, [], path)

    def test_l_interface_n_ecrit_que_par_le_service(self):
        text = open(os.path.join(ROOT, "iphotor.py"), encoding="utf-8").read()
        self.assertNotIn("exiftool.write_gps", text)
        self.assertNotIn("writesave.restore(", text)
        self.assertNotIn("sauvegarde.restore(", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
