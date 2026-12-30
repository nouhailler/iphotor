"""5.0 — fenêtre « Géolocaliser avec un parcours GPX » : réglages, propositions, carte (lecture seule).

    python3 tests/test_gui_gpx.py            (IPHOTOR_CAPTURES=dossier pour garder des captures)

Parcours et JPEG générés ; aucune tuile de carte. Les photos et le GPX doivent rester inchangés.
L'enregistrement dans les photos est essayé par test_gui_gpx_ecriture.py.
"""
import datetime as dt
import os
import sys
import subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from gui_harness import Harness  # noqa: E402
from helpers import write_jpeg, make_exif, snapshot, diff  # noqa: E402

SHOTS = os.environ.get("IPHOTOR_CAPTURES", "")        # dossier des captures d'écran, facultatif


def capture(name):
    if SHOTS:
        subprocess.run(["import", "-window", "root", os.path.join(SHOTS, name)])
h = Harness()
ip = h.ip
G = ip.gpxsync
U = dt.timezone.utc
# dossier de photos et parcours (générés)
ph = os.path.join(h.tmp, "rando")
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
for k in range(8):           # 10:05 … 11:50 locales (08:05Z … 09:50Z) : interpolées
    photo(f"p{k:02d}.jpg", dt.datetime(2026, 7, 14, 10, 5) + dt.timedelta(minutes=15 * k))
photo("q_avant.jpg", dt.datetime(2026, 7, 14, 9, 59, 0))      # 60 s avant le départ : point le plus proche
photo("r_loin.jpg", dt.datetime(2026, 7, 14, 15, 0, 0))       # hors parcours
photo("s_deja.jpg", dt.datetime(2026, 7, 14, 10, 30, 0), gps=(43.6, 1.44))
write_jpeg(os.path.join(ph, "t_sans_date.jpg"), no_exif=True)
before = snapshot(ph, gpx)

h.start()
app = h.app
app.settings.map_tiles = False          # pas de tuiles réseau pendant l'essai
app.settings.gpx_last = gpx
h.wait(0.5)
# en mode bibliothèque : message
h.answers["Géolocaliser avec un parcours GPX"] = "ok"
app.gpx_geotag()
h.wait(0.6)
h.check("mode bibliothèque : pas de fenêtre", not h.toplevels("Géolocaliser"))
app.set_mode(ip.MODE_FOLDER, restore=False)
app.open_folder(ph)
h.wait(10, lambda: app.folder is not None and len(app.folder.photos) == 12)
h.check("dossier ouvert : 12 photos", len(app.folder.photos) == 12, len(app.folder.photos))
app.gpx_geotag()
h.wait(6, lambda: getattr(app, "_gpx_geotag_win", None) is not None and app._gpx_geotag_win.props)
w = app._gpx_geotag_win
h.check("fenêtre ouverte", bool(h.toplevels("Géolocaliser avec un parcours GPX")))
h.check("parcours repris (dernier GPX) sans dialogue", w.track is not None and w.track.name == "Tour du lac")
by = {p.name: p for p in w.props}
h.check("12 propositions", len(w.props) == 12, len(w.props))
h.check("8 interpolées", sum(1 for p in w.props if p.status == G.INTERPOLEE) == 9, [p.status for p in w.props])
h.check("point le plus proche avant le départ", by["q_avant.jpg"].status == G.PROCHE)
h.check("hors parcours", by["r_loin.jpg"].status == G.HORS)
h.check("sans date", by["t_sans_date.jpg"].status == G.SANS_DATE)

p01 = by["p01.jpg"]
h.check("position interpolée exacte", abs(p01.lat - (45.85 + 120 * 2e-5)) < 1e-9 and abs(p01.lon - (6.15 + 120 * 3e-5)) < 1e-9, (p01.lat, p01.lon))
h.check("lignes du tableau", len(w.tree.get_children()) == 12)
vals = w.tree.item(next(i for i in w.tree.get_children() if w.tree.item(i, "text") == "s_deja.jpg"), "values")
h.check("remarque « déjà localisée »", "déjà localisée" in vals[4], vals)
h.check("ronds sur la carte (localisées)", len(w.map.dots) == 10, len(w.map.dots))
h.check("parcours tracé", len(w.map.lines) == 1 and len(w.map.lines[0]) > 100)
h.check("bilan", "10 photos localisées sur 12" in w.sum_label.cget("text"), w.sum_label.cget("text"))
# choix d'une ligne
iid = next(i for i in w.tree.get_children() if w.tree.item(i, "text") == "p01.jpg")
w.tree.selection_set(iid)
h.wait(0.3)
h.check("ligne choisie → marqueur sur la carte", w.map.new == (p01.lat, p01.lon), w.map.new)
# clic réel sur un rond
w.map.center_on(by["p05.jpg"].lat, by["p05.jpg"].lon, 15)
h.wait(0.3)
x, y = w.map._screen(by["p05.jpg"].lat, by["p05.jpg"].lon)
w.map.canvas.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
w.map.canvas.event_generate("<ButtonRelease-1>", x=int(x), y=int(y))
h.wait(0.3)
sel = w.tree.selection()
h.check("clic sur un rond → ligne choisie", sel and w.tree.item(sel[0], "text") == "p05.jpg", sel and w.tree.item(sel[0], "text"))
h.check("le clic ne place aucun point", w.map.new == (by["p05.jpg"].lat, by["p05.jpg"].lon))
capture("gpx_fenetre.png")
# décalage : appareil en avance d'une heure simulé par un décalage −1 h → tout hors parcours, conseil +1 h
w.offset_var.set("-2:00:00")
h.wait(0.6)
s = G.summary(w.props)
h.check("décalage −2 h : plus aucune photo localisée", s[G.INTERPOLEE] + s[G.PROCHE] == 0, s)
h.check("conseil de décalage affiché", w.hint_label.winfo_ismapped() and "+0:00:00" in w.hint_label.cget("text"), w.hint_label.cget("text"))
h.wait(0.3)
capture("gpx_conseil.png")
w.hint_btn.invoke()
h.wait(0.6)
h.check("« Appliquer ce décalage » → +0:00:00 et 10 localisées", w.offset_var.get() == "+0:00:00" and sum(p.located for p in w.props) == 10, (w.offset_var.get(), sum(p.located for p in w.props)))
h.check("conseil retiré", not w.hint_label.winfo_ismapped())
w.offset_var.set("abc")
h.wait(0.5)
h.check("décalage illisible signalé", "illisible" in w.err_label.cget("text"), w.err_label.cget("text"))
w.offset_var.set("+0:00:30")
h.wait(0.5)
h.check("décalage +30 s : recalcul, erreur effacée", w.err_label.cget("text") == "" and abs(by["p01.jpg"].lat - [p for p in w.props if p.name == "p01.jpg"][0].lat + 3 * 2e-5) < 1e-9)
w.near_var.set("0")
h.wait(0.5)
h.check("tolérance 0 min : le point d'avant le départ devient hors parcours", [p for p in w.props if p.name == "q_avant.jpg"][0].status == G.HORS)
w.near_var.set("2")
w.zone_var.set("UTC")
h.wait(0.5)
h.check("fuseau UTC : seule la photo de 9:59 (09:59Z) tombe sur le parcours", [p.name for p in w.props if p.located] == ["q_avant.jpg"], [p.name for p in w.props if p.located])
w.zone_var.set("Europe/Paris")
h.wait(0.5)
# barre de sélection
h.click_tile(0, state=0x4)
h.click_tile(1, state=0x4)
h.wait(0.4)
h.check("2 photos sélectionnées", len(app.selection) == 2, len(app.selection))
h.check("bouton « GPX » dans la barre de sélection", app.btn_sel_gpx.winfo_ismapped())
app.btn_sel_gpx.invoke()
h.wait(4, lambda: app._gpx_geotag_win is not w and len(app._gpx_geotag_win.props) == 2)
w2 = app._gpx_geotag_win
h.check("fenêtre de la sélection : 2 photos, une seule fenêtre", len(w2.props) == 2 and len(h.toplevels("Géolocaliser avec")) == 1, (len(w2.props), len(h.toplevels("Géolocaliser avec"))))
h.check("sous-titre « sélectionnées »", "photos localisées sur 2" in w2.st.sub.cget("text"), w2.st.sub.cget("text"))
w2.offset_var.set("+0:00:15")
h.wait(0.5)
w2.st.close()
h.wait(0.3)
h.check("réglages retenus à la fermeture", app.settings.gpx_opts.get("offset") == 15 and app.settings.gpx_opts.get("zone") == "Europe/Paris", app.settings.gpx_opts)
import json  # noqa: E402
saved = json.load(open(app.settings.path))
h.check("réglages enregistrés (gpx_last, gpx_opts)", saved.get("gpx_last") == gpx and saved.get("gpx_opts", {}).get("offset") == 15)
after = snapshot(ph, gpx)
h.check("photos et GPX inchangés (SHA-256, taille, date, liste)", not diff(before, after), diff(before, after))
h.check("aucune erreur Tk", not h.errors, h.errors)
h.stop()
ok, n = h.summary()
print(f"RÉSULTAT : {ok}/{n} vérifications réussies")
h.cleanup()
sys.exit(0 if ok == n else 1)
