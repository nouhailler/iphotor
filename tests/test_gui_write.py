"""V5 — mode WRITE dans l'interface (écran réel ou virtuel, ExifTool réel, JPEG générés).

    python3 tests/test_gui_write.py

Couvre :
- « Localisation GPS » d'une photo (étape 3) : refus motivés, prévisualisation obligatoire, annulation,
  enregistrement vérifié, carte ;
- « Localisation GPS » d'une sélection (étape 4) : photos déjà localisées laissées, une par une ;
- reprise des opérations interrompues, historique, fiche de la visionneuse, restauration (étape 5) ;
- bibliothèque en lecture seule : aucun accès au mode WRITE.
La géolocalisation par un parcours GPX a ses propres essais (test_gui_gpx.py).
"""

from __future__ import annotations

import gc
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from gui_harness import Harness  # noqa: E402
from helpers import make_exif, scene, snapshot, diff  # noqa: E402

if not shutil.which("exiftool"):
    print("ExifTool absent : essais du mode WRITE ignorés.")
    print("RÉSULTAT : 0/0 vérifications réussies")
    sys.exit(0)

h = Harness()
ip = h.ip
from iphotorlib.ecriture import autorisation as A, journal as J, sauvegarde as SB, service as SV  # noqa: E402


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def gps_of(p):
    out = subprocess.run(["exiftool", "-j", "-n", "-GPSLatitude", "-GPSLongitude", "-GPSAltitude", "--", p],
                         capture_output=True, text=True).stdout
    return json.loads(out)[0]


def instance(cls):
    found = [o for o in gc.get_objects() if isinstance(o, cls)]
    return found[-1] if found else None


folder = os.path.join(h.tmp, "voyage")
os.makedirs(folder)
broot = os.path.join(h.tmp, "Sauvegardes iphotor")
os.makedirs(broot)


def jpeg(name, seed, gps=None, **kw):
    p = os.path.join(folder, name)
    scene(800, 600, seed=seed).save(p, "JPEG", quality=90, exif=make_exif(gps=gps), **kw)
    return p


# -- opérations interrompues, préparées avant le démarrage (comme après une coupure) ----------------
svc = SV.WriteService()                     # journal par défaut, dans les données du banc d'essai
ctx = A.Context(True, folder, (), (broot,))
dead = subprocess.Popen(["true"])
dead.wait()
DEAD = dead.pid


def write(path, lat, lon):
    t = svc.inspect_writable_file(path, ctx)
    root = svc.adopt_backup_root(t.id, broot)
    return svc.write_gps_metadata(t.id, lat, lon, None, root, confirmed=True)


a = jpeg("a_bari.jpg", 1)
a0 = sha(a)
ra = write(a, 41.1256, 16.8696)                                     # écrite et vérifiée
b = jpeg("b_port.jpg", 2)
rb = write(b, 41.13, 16.87)                                         # écrite, fin non notée -> à valider
svc.journal.record(rb.op_id, "gps", b, J.WRITING, "", "coupure", {"pid": DEAD, "sha_after": ""})
m = json.load(open(rb.manifest))
m["after"] = None
SB._write_json_atomic_replace(rb.manifest, m)
c = jpeg("c_gare.jpg", 3)
c0 = sha(c)                                                         # intacte, temporaire laissé
t = svc.inspect_writable_file(c, ctx)
bk = svc.create_backup(t.id, broot, kind="gps", planned={"after": [41.0, 16.5, None]}, final_status=J.BACKUP_CREATED)
svc.journal.record(bk.op_id, "gps", c, J.WRITING, "", "coupure", {"after": [41.0, 16.5, None], "pid": DEAD,
                   "manifest": bk.manifest, "backup": bk.original, "sha256": bk.sha256})
tmp = os.path.join(folder, f".iphotor-ecriture-{bk.op_id}.jpg")
shutil.copy(c, tmp)
d = jpeg("d_plage.jpg", 4)
d0 = sha(d)                                                         # intacte, sans temporaire -> classée seule
t = svc.inspect_writable_file(d, ctx)
bd = svc.create_backup(t.id, broot, kind="gps", planned={"after": [41.2, 16.6, None]}, final_status=J.BACKUP_CREATED)
svc.journal.record(bd.op_id, "gps", d, J.WRITING, "", "coupure", {"after": [41.2, 16.6, None], "pid": DEAD,
                   "manifest": bd.manifest, "backup": bd.original, "sha256": bd.sha256})
# photos pour la localisation
e = jpeg("e_sans_gps.jpg", 5)
f = jpeg("f_avec_gps.jpg", 6, gps=(43.6047, 1.4442))
g = jpeg("g_lecture_seule.jpg", 7)
os.chmod(g, 0o444)
k = jpeg("k_sans_gps.jpg", 8)
scene(200, 150, seed=9).save(os.path.join(folder, "h_image.png"))

# base des villes fictive (même schéma que GeoNames), dans le cache du banc d'essai : rien n'est téléchargé
import sqlite3  # noqa: E402
os.makedirs(ip.PLACES_DIR, exist_ok=True)
con = sqlite3.connect(ip.lieuxlib.db_path(ip.PLACES_DIR))
con.executescript(ip.lieuxlib.SCHEMA)
con.execute("INSERT INTO info VALUES ('version', ?)", (ip.lieuxlib.DB_VERSION,))
con.executemany("INSERT INTO city VALUES (?, ?, ?, ?, ?, ?)", [
    ("Annecy", 45.899247, 6.129384, "FR", "84", 128000), ("Annemasse", 46.19439, 6.23775, "FR", "84", 36000),
    ("Paris", 48.85341, 2.3488, "FR", "11", 2138551), ("Paris", 33.66094, -95.55551, "US", "TX", 24782),
    ("Venice", 45.43713, 12.33265, "IT", "20", 51298)])
# après la 5.0.0 : autres noms (colonne alternatenames de GeoNames) ; Venice est la 5e ville
con.executemany("INSERT INTO alias VALUES (?, ?, ?)", [(5, "Venise", "venise"), (5, "Venezia", "venezia")])
con.executemany("INSERT INTO admin1 VALUES (?, ?)", [("FR.84", "Auvergne-Rhône-Alpes"), ("FR.11", "Île-de-France"),
                                                    ("US.TX", "Texas"), ("IT.20", "Veneto")])
con.executemany("INSERT INTO country VALUES (?, ?)", [("FR", "France"), ("US", "United States"), ("IT", "Italy")])
con.commit()
con.close()

app = h.start()
app.settings.map_tiles = False                 # aucune tuile réseau pendant l'essai
app.settings.write_backup_dirs = [broot]
app.settings.save()
app._update_ro_label()

# == bibliothèque : lecture seule ===========================================================
h.check("bibliothèque : « Lecture seule · par conception »", app.ro_label.cget("text") == "Lecture seule · par conception",
        app.ro_label.cget("text"))
h.answers["Localisation GPS"] = "ok"
app.gps_location_batch()
h.wait(0.5)
h.check("bibliothèque : « Localisation GPS » refusée par un message", not h.toplevels("Localisation GPS"))

# == reprise des opérations interrompues ====================================================
h.wait(8, lambda: h.toplevels("Opérations à vérifier"))
h.check("démarrage : fenêtre « Opérations à vérifier » ouverte", bool(h.toplevels("Opérations à vérifier")))
rw = instance(ip.WriteRecoveryWindow)
h.check("deux opérations à décider, une classée seule (intacte, sans temporaire)",
        rw is not None and len(rw.diags) == 2 and svc.journal.get(bd.op_id)["status"] == J.FAILED,
        rw and [(x.entry.path, x.state) for x in rw.diags])
h.check("barre d'état : « 2 opérations à vérifier »", app.recovery_label.winfo_ismapped()
        and app.recovery_label.cget("text") == "2 opérations à vérifier", app.recovery_label.cget("text"))
rw.tree.selection_set(rb.op_id)
h.wait(0.3)
h.check("fichier écrit : « Vérifier et valider » actif", "disabled" not in rw.validate_btn.state())
rw.validate()
h.wait(10, lambda: len(rw.diags) == 1)
h.check("vérifié contre la sauvegarde puis validé : VERIFIED", svc.journal.get(rb.op_id)["status"] == J.VERIFIED)
rw.tree.selection_set(bk.op_id)
h.wait(0.3)
h.check("original intact : « Ranger le temporaire » actif, « Valider » inactif",
        "disabled" not in rw.stash_btn.state() and "disabled" in rw.validate_btn.state())
rw.stash()
h.wait(8, lambda: len(rw.diags) == 0)
h.check("temporaire rangé près de la sauvegarde, rien effacé", not os.path.exists(tmp)
        and os.path.isfile(os.path.join(os.path.dirname(bk.manifest), "temporaire-interrompu.jpg"))
        and svc.journal.get(bk.op_id)["status"] == J.FAILED)
h.check("barre d'état : avertissement retiré", not app.recovery_label.winfo_ismapped())
h.check("originaux intacts", sha(c) == c0 and sha(d) == d0)
rw.st.close()

# == mode dossier ===========================================================================
app.set_mode(ip.MODE_FOLDER, restore=False)
app.open_folder(folder)
h.wait(10, lambda: app.folder is not None and len(app.folder.photos) == 9)
h.check("dossier ouvert : 9 photos (temporaire caché ignoré)", app.folder is not None and len(app.folder.photos) == 9,
        app.folder and len(app.folder.photos))
h.check("dossier : « Lecture seule · sauf GPS sur demande »", app.ro_label.cget("text") == "Lecture seule · sauf GPS sur demande",
        app.ro_label.cget("text"))
by_name = {p.filename: p for p in app.folder.photos}


def open_dialog(name, keep=None):
    for w in h.toplevels("Localisation GPS"):
        w.destroy()
    p = by_name[name]
    app.gps_location(p, app.source_file(p, original=True))
    h.wait(8, lambda: bool(h.toplevels("Localisation GPS")))
    h.wait(0.3)
    wins = h.toplevels("Localisation GPS")
    return instance(ip.GpsLocationDialog), (wins[0] if wins else None)


def texts(win):
    return " ".join(w.cget("text") for w in h.walk(win) if w.winfo_class() == "TLabel") if win else ""


# refus motivés
_d, win = open_dialog("g_lecture_seule.jpg")
txt = texts(win)
h.check("fichier en lecture seule : « reste en lecture seule », avec la raison",
        "reste en lecture seule" in txt and "droit" in txt.lower(), txt[:300])
_d, win = open_dialog("h_image.png")
txt = texts(win)
h.check("PNG : refusé, seuls les JPEG", "reste en lecture seule" in txt and "JPEG" in txt, txt[:300])

# photo sans GPS : prévisualisation obligatoire
before = snapshot(folder)
dlg, _w = open_dialog("e_sans_gps.jpg")
h.check("JPEG sans GPS : modifiable", dlg.ticket is not None and not dlg.has_current)
h.check("« Enregistrer » inactif avant la validation", "disabled" in dlg.save_btn.state())
maps = [w for w in h.walk(dlg.win) if w.winfo_class() == "Canvas"]
h.check("la carte se dessine sans tuiles", bool(maps) and len(maps[0].find_all()) > 0)
cv = maps[0]
cv.event_generate("<ButtonPress-1>", x=200, y=150)
cv.event_generate("<ButtonRelease-1>", x=200, y=150)
h.wait(0.4)
h.check("un clic sur la carte place un point (champs remplis)", dlg.lat_var.get().strip() and dlg.lon_var.get().strip(),
        (dlg.lat_var.get(), dlg.lon_var.get()))
# recherche d'une ville, hors ligne
dlg.search_var.set("anne")
dlg.search_city()
h.wait(6, lambda: len(dlg.results.get_children()) > 0)
rows = [dlg.results.item(i, "text") for i in dlg.results.get_children()]
h.check("recherche de villes hors ligne : « anne » → Annecy puis Annemasse (par population)",
        rows == ["Annecy", "Annemasse"], rows)
dlg.search_var.set("paris, texas")
dlg.search_city()
h.wait(6, lambda: [dlg.results.item(i, "text") for i in dlg.results.get_children()] == ["Paris"])
vals = [dlg.results.item(i, "values") for i in dlg.results.get_children()]
h.check("« paris, texas » : la seule Paris du Texas", len(vals) == 1 and "Texas" in vals[0][0], vals)
dlg.search_var.set("annecy")
dlg.search_city()
h.wait(6, lambda: [dlg.results.item(i, "text") for i in dlg.results.get_children()] == ["Annecy"])
dlg.results.selection_set(dlg.results.get_children()[0])
dlg._city_selected(True)
h.wait(0.3)
h.check("double-clic sur une ville : son centre devient la position (à valider)",
        abs(float(dlg.lat_var.get().replace(",", ".")) - 45.899247) < 1e-5 and dlg.preview is None,
        (dlg.lat_var.get(), dlg.lon_var.get()))
dlg.search_var.set("zzzz")
dlg.search_city()
h.wait(6, lambda: "Aucune ville" in dlg.search_msg.cget("text"))
h.check("aucune ville : message", "Aucune ville" in dlg.search_msg.cget("text"), dlg.search_msg.cget("text"))
# après la 5.0.0 : autres noms des villes
h.check("base à jour : pas de bouton « Mettre à jour la liste des villes… »", not dlg.update_btn.winfo_ismapped())
dlg.search_var.set("venise")
dlg.search_city()
h.wait(6, lambda: [dlg.results.item(i, "text") for i in dlg.results.get_children()] == ["Venice (Venise)"])
rows = [dlg.results.item(i, "text") for i in dlg.results.get_children()]
h.check("« venise » : Venice trouvée par son autre nom, affichée « Venice (Venise) »", rows == ["Venice (Venise)"], rows)
dlg.results.selection_set(dlg.results.get_children()[0])
dlg._city_selected(False)
h.wait(0.3)
h.check("clic : carte centrée, note « Carte centrée sur Venice (Venise) »",
        "Venice (Venise)" in dlg.map_note.cget("text"), dlg.map_note.cget("text"))
# base de l'ancien format (version 1, sans autres noms) : recherche par le nom, bouton de mise à jour
con = sqlite3.connect(ip.lieuxlib.db_path(ip.PLACES_DIR))
con.execute("UPDATE info SET value = '1' WHERE key = 'version'")
con.commit()
con.close()
app._gazetteer = None
dlg.search_var.set("mayence")
dlg.search_city()
h.wait(6, lambda: "Aucune ville" in dlg.search_msg.cget("text"))
h.check("base version 1 : message « Mettez à jour la liste des villes »",
        "Mettez à jour la liste des villes" in dlg.search_msg.cget("text"), dlg.search_msg.cget("text"))
h.check("base version 1 : bouton « Mettre à jour la liste des villes… » affiché", dlg.update_btn.winfo_ismapped())
h.answers["Noms de lieux"] = "no"
dlg._update_places()
h.wait(0.5)
h.check("mise à jour refusée : rien de téléchargé, base version 1 gardée",
        ip.lieuxlib.is_installed(ip.PLACES_DIR) and not ip.lieuxlib.has_aliases(ip.PLACES_DIR))
con = sqlite3.connect(ip.lieuxlib.db_path(ip.PLACES_DIR))
con.execute("UPDATE info SET value = ?", (ip.lieuxlib.DB_VERSION,))
con.commit()
con.close()
app._gazetteer = None
dlg._refresh_update_btn()
dlg.lat_var.set("95")
dlg.lon_var.set("6")
h.wait(0.2)
dlg.do_preview()
h.check("latitude 95 : refusée, « Enregistrer » inactif", "disabled" in dlg.save_btn.state()
        and "atitude" in dlg.prev_label.cget("text"), dlg.prev_label.cget("text"))
dlg.lat_var.set("45° 53′ 57,29″ N")
dlg.lon_var.set("6,129384")
h.wait(0.2)
dlg.do_preview()
h.check("degrés-minutes-secondes et virgule : position validée", dlg.preview is not None
        and "Position validée" in dlg.prev_label.cget("text") and "GPSVersionID (créé)" in dlg.prev_label.cget("text"),
        dlg.prev_label.cget("text"))
h.check("« Enregistrer » actif après la validation", "disabled" not in dlg.save_btn.state())
dlg.lon_var.set("6,2")
h.wait(0.3)
h.check("champ modifié après la validation : validation annulée", dlg.preview is None and "disabled" in dlg.save_btn.state())
dlg.lon_var.set("6,129384")
h.wait(0.2)
dlg.do_preview()
h.answers["Enregistrer dans l'original"] = "no"
dlg.save()
h.wait(1.5)
h.check("confirmation refusée : rien écrit, aucune sauvegarde", not diff(before, snapshot(folder))
        and not svc.backups_of(e), diff(before, snapshot(folder)))
h.answers["Enregistrer dans l'original"] = "yes"
h.answers["Enregistrer"] = "ok"
mt = os.stat(e).st_mtime_ns
dlg.save()
h.wait(15, lambda: svc.backups_of(e) and not h.toplevels("Enregistrer"))
h.wait(1.5)
gp = gps_of(e)
h.check("écrit : coordonnées relues par ExifTool", abs(gp.get("GPSLatitude", 0) - 45.899247) < 1e-5
        and abs(gp.get("GPSLongitude", 0) - 6.129384) < 1e-5 and "GPSAltitude" not in gp, gp)
h.check("date du fichier conservée", os.stat(e).st_mtime_ns == mt)
h.check("seul ce fichier a changé", diff(before, snapshot(folder)) == [e], diff(before, snapshot(folder)))
h.check("dernière position retenue", app.settings.gps_last and abs(app.settings.gps_last["lat"] - 45.899247) < 1e-5)
dlg = instance(ip.GpsLocationDialog)
h.check("fenêtre rouverte : position actuelle relue dans le fichier", dlg is not None and dlg.has_current)

# == sélection : une même position pour plusieurs photos ======================================
for w in h.toplevels("Localisation GPS"):
    w.destroy()
ids = [p for p in app.page_photos]
idx = {p.filename: i for i, p in enumerate(ids) if p is not None}
app.selection.clear()
h.click_tile(idx["f_avec_gps.jpg"], state=0x4)
h.click_tile(idx["g_lecture_seule.jpg"], state=0x4)
h.click_tile(idx["k_sans_gps.jpg"], state=0x4)
h.wait(0.4)
h.check("sélection : 3 photos, bouton « GPS » visible", len(app.selected_photos()) == 3 and app.btn_sel_gps.winfo_ismapped(),
        ([p.filename for p in app.selected_photos()], idx))
f0, g0 = sha(f), sha(g)
app.gps_location_batch()
h.wait(10, lambda: instance(ip.GpsBatchDialog) is not None and instance(ip.GpsBatchDialog).inspected)
bw = instance(ip.GpsBatchDialog)
h.wait(0.5)
states = {os.path.basename(it["path"] or it["photo"].filename): it for it in bw.items}
h.check("inspection : lecture seule refusée avec sa raison", states["g_lecture_seule.jpg"]["ticket"] is None
        and states["g_lecture_seule.jpg"]["reason"])
bw.lat_var.set("41,90225")
bw.lon_var.set("12,4533")
h.wait(0.2)
bw.do_preview()
pv = bw.preview
h.check("validation : seule la photo sans GPS sera modifiée (déjà localisée laissée)",
        pv is not None and [os.path.basename(it["ticket"].path) for it in pv[1]] == ["k_sans_gps.jpg"],
        pv and [os.path.basename(it["ticket"].path) for it in pv[1]])
h.answers["Enregistrer dans les originaux"] = "yes"
h.answers["Localisation GPS"] = "ok"
bw.save()
h.wait(20, lambda: bw.finished)
h.wait(1)
gk = gps_of(k)
h.check("sélection : photo écrite et vérifiée", abs(gk.get("GPSLatitude", 0) - 41.90225) < 1e-5, gk)
h.check("photo déjà localisée et photo refusée inchangées", sha(f) == f0 and sha(g) == g0)
h.check("une sauvegarde par photo écrite", len(svc.backups_of(k)) == 1 and not svc.backups_of(f))
bw.st.close() if hasattr(bw, "st") else bw.win.destroy()

# == historique et fiche ====================================================================
app.open_write_history()
h.wait(1)
hw = app._write_history_win
gps_ops = [x for x in hw.entries if x.kind == "gps"]
h.check("historique global : 6 écritures GPS", len(gps_ops) == 6, [(x.path, x.status) for x in hw.entries])
h.check("refus masqués par défaut", all(x.status != J.REFUSED for x in hw.entries))
hw.refused.set(True)
hw.reload()
h.wait(0.5)
h.check("refus montrés sur demande (confirmation refusée, lecture seule…)", any(x.status == J.REFUSED for x in hw.entries))
hw.refused.set(False)
hw.reload()
hw.tree.selection_set(ra.op_id)
h.wait(0.3)
hw._selected(scroll=True)
h.wait(0.2)
txt = hw.detail.cget("text")
h.check("détail : champs, avant / après, sauvegarde, étapes", "GPSLatitude" in txt and "aucune coordonnée" in txt
        and "41.125600" in txt and "disponible" in txt and "Étapes" in txt, txt)
pids = app.view_ids or app.photos.ids(app.view)
i = next(n for n, pid in enumerate(pids) if app.photos.get(pid).image_path == a)
app.open_viewer(i)
h.wait(1)
v = app.viewer
if not v.panel_visible:
    v.toggle_panel(True, save=False)


def labels():
    return [w.cget("text") for w in v.panel_body.winfo_children() if isinstance(w, ip.ttk.Label)]


h.wait(6, lambda: "Modifiée" in labels())
h.check("fiche : modification, champs, avant, après, vérification, sauvegarde, restauration",
        all(x in labels() for x in ("Modifiée", "Champs", "Avant", "Après", "Vérification", "Sauvegarde", "Restauration")),
        labels())
v.btn_panel_hist.invoke()
h.wait(1)
h.check("bouton de la fiche : historique de ce seul fichier", hw.path == a and len(hw.entries) == 1)
hw.tree.selection_set(ra.op_id)
hw._selected()
h.answers["Restaurer l'original"] = "yes"
hw.restore()
h.wait(10, lambda: svc.journal.get(ra.op_id)["status"] == J.RESTORED)
h.wait(1.5)
h.check("restauration : original exact (SHA-256), RESTORED", sha(a) == a0 and svc.journal.get(ra.op_id)["status"] == J.RESTORED)
h.wait(4, lambda: "Restaurée" in labels())
h.check("fiche relue : « Restaurée »", "Restaurée" in labels(), labels())
h.check("aucune sauvegarde effacée", all(os.path.isfile(x) for x in (ra.backup, rb.backup, bk.original, bd.original)))
h.check("aucun fichier temporaire laissé", not [x for x in os.listdir(folder) if x.startswith(".iphotor-")])
h.check("aucune erreur Tk", not h.errors, h.errors)
h.stop()
ok, n = h.summary()
print(f"RÉSULTAT : {ok}/{n} vérifications réussies")
h.cleanup()
sys.exit(0 if ok == n else 1)
