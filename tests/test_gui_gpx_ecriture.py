"""5.0 — « Géolocaliser avec un parcours GPX » : validation et enregistrement dans les photos.

    python3 tests/test_gui_gpx_ecriture.py   (IPHOTOR_CAPTURES=dossier pour garder des captures)

ExifTool réel, parcours et JPEG générés : validation (refus motivés), écriture une par une, vérification,
sauvegardes et origine « parcours GPX », arrêt en cours, restauration exacte.
"""
import datetime as dt
import os
import sys
import subprocess
import json
import hashlib
import glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from gui_harness import Harness  # noqa: E402
from helpers import write_jpeg, make_exif, snapshot  # noqa: E402
SHOTS = os.environ.get("IPHOTOR_CAPTURES", "")        # dossier des captures d'écran, facultatif


def capture(name):
    if SHOTS:
        subprocess.run(["import", "-window", "root", os.path.join(SHOTS, name)])
h = Harness()
ip = h.ip
G = ip.gpxsync
U = dt.timezone.utc
ph = os.path.join(h.tmp, "rando")
os.makedirs(ph)
backups = os.path.join(h.tmp, "sauvegardes")
os.makedirs(backups)
start = dt.datetime(2026, 7, 14, 8, 0, tzinfo=U)
gpx = os.path.join(h.tmp, "rando.gpx")
with open(gpx, "w") as f:
    f.write('<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Tour du lac</name><trkseg>')
    for k in range(721):
        t = start + dt.timedelta(seconds=10 * k)
        f.write(f'<trkpt lat="{45.85 + k * 2e-5:.6f}" lon="{6.15 + k * 3e-5:.6f}"><ele>{450 + k % 50}</ele><time>{t:%Y-%m-%dT%H:%M:%SZ}</time></trkpt>')
    f.write("</trkseg></trk></gpx>")
def photo(name, local, **kw):
    return write_jpeg(os.path.join(ph, name), exif=make_exif(when=local, **kw), seed=len(name))
for k in range(6):
    photo(f"p{k:02d}.jpg", dt.datetime(2026, 7, 14, 10, 5, 3) + dt.timedelta(minutes=17 * k))
photo("s_deja.jpg", dt.datetime(2026, 7, 14, 10, 30, 0), gps=(43.6, 1.44))
photo("r_loin.jpg", dt.datetime(2026, 7, 14, 15, 0, 0))
photo("h_lien.jpg", dt.datetime(2026, 7, 14, 10, 40, 0))
os.link(os.path.join(ph, "h_lien.jpg"), os.path.join(h.tmp, "lien-ailleurs.jpg"))
from PIL import Image  # noqa: E402
Image.new("RGB", (60, 40), "red").save(os.path.join(ph, "png_image.png"), exif=make_exif(when=dt.datetime(2026, 7, 14, 10, 50)))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def exif_gps(p):
    out = subprocess.run(["exiftool", "-j", "-n", "-GPSLatitude", "-GPSLongitude", "-GPSAltitude", "-GPSLatitudeRef", p], capture_output=True, text=True).stdout
    return json.loads(out)[0]
orig = {os.path.basename(p): (sha(p), os.stat(p).st_mtime_ns) for p in glob.glob(ph + "/*")}
before_gpx = snapshot(os.path.dirname(gpx)) and sha(gpx)

h.start()
app = h.app
app.settings.map_tiles = False
app.settings.gpx_last = gpx
app.settings.write_backup_dirs = [backups]
app.set_mode(ip.MODE_FOLDER, restore=False)
app.open_folder(ph)
h.wait(10, lambda: app.folder is not None and len(app.folder.photos) == 10)
h.check("dossier : 10 photos", len(app.folder.photos) == 10, len(app.folder.photos))
app.gpx_geotag()
h.wait(8, lambda: getattr(app, "_gpx_geotag_win", None) is not None and app._gpx_geotag_win.props)
w = app._gpx_geotag_win
h.wait(1)
h.check("« Enregistrer » inactif avant la validation", "disabled" in w.save_btn.state())
h.check("« Valider » actif", "disabled" not in w.validate_btn.state())
w.validate_btn.invoke()
h.wait(30, lambda: not w.running and w.validated is not None)
ready = [r[0] for r in (w.validated or (None, []))[1]]
names = sorted(os.path.basename(p) for p in ready)
h.check("validation : 6 photos prêtes (déjà localisée, PNG, hors parcours laissées ; lien physique refusé)",
        names == [f"p{k:02d}.jpg" for k in range(6)], names)
st = {os.path.basename(k): v for k, v in w.row_state.items()}
h.check("lien physique refusé avec son motif", "liens physiques" in st.get("h_lien.jpg", ""), st.get("h_lien.jpg"))
h.check("bilan de validation", "6 photos seront modifiées" in w.prev_label.cget("text") and "déjà localisées" in w.prev_label.cget("text"), w.prev_label.cget("text"))
h.check("« Enregistrer » actif après la validation", "disabled" not in w.save_btn.state())
w.offset_var.set("+0:00:20")
h.wait(0.6)
h.check("changement de réglage → validation annulée", w.validated is None and "disabled" in w.save_btn.state() and "validez de nouveau" in w.prev_label.cget("text"))
w.offset_var.set("+0:00:00")
h.wait(0.6)
w.validate_btn.invoke()
h.wait(30, lambda: not w.running and w.validated is not None)
expect = {os.path.basename(r[0]): (r[2], r[3]) for r in w.validated[1]}
capture("gpxC_valide.png")
h.answers["Enregistrer dans les originaux"] = "yes"
w.save_btn.invoke()
h.wait(90, lambda: not w.running and w.validated is None and "Terminé" in w.save_label.cget("text"))
h.check("écriture terminée", "Terminé" in w.save_label.cget("text") and "6 photos écrites et vérifiées" in w.save_label.cget("text"), w.save_label.cget("text"))
st = {os.path.basename(k): v for k, v in w.row_state.items()}
h.check("lignes « ✓ Écrite et vérifiée »", all(st.get(f"p{k:02d}.jpg", "").startswith("✓") for k in range(6)), st)
capture("gpxC_ecrit.png")
bad = []
for n, (la, lo) in expect.items():
    g = exif_gps(os.path.join(ph, n))
    if abs(g.get("GPSLatitude", 0) - la) > 1e-5 or abs(g.get("GPSLongitude", 0) - lo) > 1e-5 or "GPSAltitude" in g:
        bad.append((n, g, la, lo))
h.check("coordonnées relues par ExifTool = positions proposées, sans altitude", not bad, bad)
h.check("date des fichiers conservée", all(os.stat(os.path.join(ph, n)).st_mtime_ns == orig[n][1] for n in expect))
h.check("photos non retenues inchangées (SHA-256)", all(sha(os.path.join(ph, n)) == orig[n][0] for n in ("s_deja.jpg", "r_loin.jpg", "h_lien.jpg", "png_image.png")))
h.check("GPX inchangé", sha(gpx) == before_gpx)
mans = glob.glob(backups + "/*/*/*/manifeste.json")
h.check("6 sauvegardes avec manifeste", len(mans) == 6, len(mans))
m = json.load(open(mans[0]))
h.check("manifeste : origine « parcours GPX »", (m.get("planned") or {}).get("origin", {}).get("source") == "gpx" and m["planned"]["origin"]["gpx"] == "rando.gpx", m.get("planned"))
h.check("sauvegarde = original (SHA-256)", sha(os.path.join(os.path.dirname(mans[0]), "original.jpg")) == orig[os.path.basename(m["photo"]["path"])][0])
mods = app.write_modifications(os.path.join(ph, "p00.jpg"))
h.check("historique : « Coordonnées GPS (parcours GPX) » et origine", mods and mods[0].kind_label == "Coordonnées GPS (parcours GPX)" and "rando.gpx" in mods[0].origin_text and "interpolée" in mods[0].origin_text, mods and (mods[0].kind_label, mods[0].origin_text))
h.check("tableau relu : les photos écrites sont « déjà localisées »", all(p.current for p in w.props if p.name.startswith("p0")))
w.validate_btn.invoke()
h.wait(10, lambda: not w.running)
h.check("nouvelle validation : seule la photo à lien physique reste, refusée", w.validated is None and "1 refus" in w.prev_label.cget("text") and "liens physiques" in {os.path.basename(k): v for k, v in w.row_state.items()}.get("h_lien.jpg", ""), w.prev_label.cget("text"))
iid = next(i for i in w.tree.get_children() if w.tree.item(i, "text") == "h_lien.jpg")
w.tree.selection_set(iid)
h.wait(0.3)
h.check("ligne choisie : motif complet sous le tableau", "liens physiques" in w.detail.cget("text"), w.detail.cget("text"))
# second passage : altitude, photos déjà localisées comprises, arrêt demandé
w.skip_var.set(False)
w.alt_var.set(True)
h.wait(0.6)
w.row_state.clear()
w.validate_btn.invoke()
h.wait(30, lambda: not w.running and w.validated is not None)
n2 = len(w.validated[1]) if w.validated else 0
h.check("2e validation : 7 photos (déjà localisée comprise), altitude", n2 == 7, n2)
w.save_btn.invoke()
h.wait(0.05)
w._ask_stop()
h.wait(90, lambda: not w.running and "Terminé" in w.save_label.cget("text"))
st = {os.path.basename(k): v for k, v in w.row_state.items()}
written = [n for n, v in st.items() if v.startswith("✓")]
stopped = [n for n, v in st.items() if "arrêt" in v]
h.check("arrêt demandé : la suite n'est pas traitée", stopped and len(written) + len(stopped) == 7, st)
if written:
    g = exif_gps(os.path.join(ph, written[0]))
    h.check("altitude écrite", "GPSAltitude" in g, g)
for n in stopped:
    pass
h.check("photos non traitées après l'arrêt : inchangées depuis le 1er passage", all(
    exif_gps(os.path.join(ph, n)).get("GPSAltitude") is None for n in stopped))
# restauration d'une photo depuis sa sauvegarde
e = [x for x in app.write_modifications(os.path.join(ph, "p01.jpg")) if x.kind == "gps"][-1]
ctx = app._recovery_context(e.path) if hasattr(app, "_recovery_context") else None
plan = w.svc.plan_restore(e.manifest, ctx)
w.svc.restore_original(plan, confirmed=True)
h.check("restauration de p01 : original exact", sha(os.path.join(ph, "p01.jpg")) == orig["p01.jpg"][0])
h.check("aucun fichier temporaire laissé", not [f for f in os.listdir(ph) if f.startswith(".")], os.listdir(ph))
h.check("aucune erreur Tk", not h.errors, h.errors)
h.stop()
ok, n = h.summary()
print(f"RÉSULTAT : {ok}/{n} vérifications réussies")
h.cleanup()
sys.exit(0 if ok == n else 1)
