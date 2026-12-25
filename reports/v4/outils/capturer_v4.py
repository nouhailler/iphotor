#!/usr/bin/env python3
"""Captures réelles d'iphotor pour la V4 (après), sur la photothèque de démonstration générée.

Même méthode que reports/v3/outils/capturer_v3.py (qui sert pour la série « avant », lancé sur le code
de l'étiquette v3.0.0) : vraie application (tests/gui_harness.py : profil isolé, données générées, aucune
donnée réelle lue), carte hors ligne (aucune tuile téléchargée). Les écrans 01 à 10 sont ceux de la
série V3, dans le même ordre ; 11 à 16 sont les espaces ajoutés par la V4.

L'écran X doit déjà exister (DISPLAY), à la taille demandée : par exemple
    Xephyr :40 -screen 1920x1080 -ac -br -noreset &
    DISPLAY=:40 python3 reports/v4/outils/capturer_v4.py reports/v4/captures/apres/1920x1080 1920x1080
Une taille d'écran différente de celle demandée est refusée (aucune capture sous une taille qu'elle n'a pas).
"""
import os
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(os.path.dirname(ICI)))
SORTIE = os.path.abspath(sys.argv[1])
L, H = (int(v) for v in sys.argv[2].split("x"))

out = subprocess.run(["xwininfo", "-root"], capture_output=True, text=True).stdout
taille = tuple(int(ligne.split(":")[1]) for ligne in out.splitlines()
               if ligne.strip().startswith(("Width:", "Height:")))
if taille != (L, H):
    sys.exit(f"Écran {taille} au lieu de {L}x{H} : capture refusée.")

sys.path[:0] = [os.path.join(RACINE, "tests"), RACINE]
from gui_harness import Harness  # noqa: E402

os.makedirs(SORTIE, exist_ok=True)
h = Harness()
ip = h.ip
st = ip.Settings()
st.map_tiles = False            # aucune connexion réseau pendant les captures
st.home_startup = False
st.theme = "light"
st.save()
app = h.start(geometry=f"{L}x{H - 30}+0+0")
h.wait(3)
faites = []
plein = f"{L}x{H - 30}+0+0"


def ecran(nom: str) -> None:
    h.wait(1.5)
    app.root.update()
    chemin = os.path.join(SORTIE, f"{nom}.png")
    subprocess.run(["import", "-window", "root", "-crop", f"{L}x{H}+0+0", "+repage", chemin], check=True)
    faites.append(nom)
    print("capture", nom, flush=True)


def fermer_fenetres() -> None:
    for w in app.root.winfo_children():
        if isinstance(w, ip.tk.Toplevel):
            try:
                w.destroy()
            except Exception:
                pass
    h.wait(0.5)


def etape(nom: str, action) -> None:
    try:
        action()
        ecran(nom)
    except Exception:
        traceback.print_exc()
        print("ÉCHEC", nom, flush=True)
    fermer_fenetres()


def placer_dernier(geom: str = plein) -> None:
    tops = [w for w in app.root.winfo_children() if isinstance(w, ip.tk.Toplevel)]
    if tops:
        tops[-1].geometry(geom)


def bibliotheque() -> None:
    app.mode_var.set(ip.MODE_LIBRARY)
    app.set_mode(ip.MODE_LIBRARY)
    h.wait(1.5)
    app.tree.selection_set("all")
    h.wait(1)


# -- données des espaces V4 : analyse, un voyage, un catalogue, un index visuel (empreinte intégrée) ----
fin = {}
app.analyze_metadata(done=lambda: fin.setdefault("ok", True))
h.wait(120, lambda: fin.get("ok"))
bibliotheque()
app.select_page()
photos = app.scope_photos("selection")
app.projets.create("Escapade de démonstration", app.voyage_items(photos))
app.projets.create_catalogue("Catalogue de démonstration", app.catalogue_items(photos),
                             ip.doclib.catalogue.template_options(next(iter(ip.doclib.catalogue.TEMPLATES))))
app.clear_selection()
app.settings.visual_enabled = True
app.settings.visual_model = "signature"
app.open_visual()
app._visual_win.start_index(False)
h.wait(120, lambda: not app._visual_job["thread"].is_alive())
fermer_fenetres()


def collections() -> None:
    app.open_advanced_search()
    app._adv_dialog.load({"match": "all", "rules": [
        {"match": "any", "rules": [{"field": "gps", "op": "yes"}, {"field": "iso", "op": "ge", "value": "800"}]},
        {"field": "filename", "op": "contains", "value": "IMG"}]})
    app._adv_dialog._schedule_count()
    h.wait(3, lambda: "correspond" in app._adv_dialog.live.cget("text"))


def exif() -> None:
    app.open_exif_explorer()
    h.wait(20, lambda: len(app._exif_win.table.get_children()) > 0)
    placer_dernier()


def voyages() -> None:
    app.open_voyages()
    w = app._voyage_win
    w.refresh_list(app.projets.voyages()[0]["id"])
    h.wait(2)
    placer_dernier()


def carte_jours() -> None:
    app.map_by_days()
    g = app._map_win
    h.wait(4, lambda: bool(g._day_nodes))
    jours = [k for k in g._day_nodes if k.count(".") == 2]
    if jours:
        best = max(jours, key=lambda k: len(g._day_nodes[k][0]))
        g.tree.see(best)
        g.tree.selection_set(best)
        g._on_tree()
    h.wait(2)
    placer_dernier()


def catalogues() -> None:
    app.open_catalogues()
    w = app._catalogue_win
    w.refresh_list(app.projets.catalogues()[0]["id"])
    h.wait(2)
    placer_dernier()


def visuelle() -> None:
    app.open_visual()
    vis = app._visual_win
    photo = next(p for p in app.page_photos if not p.is_video)
    vis.search_photo(photo)
    h.wait(20, lambda: vis.result is not None)
    placer_dernier()


for theme in ("light", "dark"):
    if app.settings.theme != theme:
        app.toggle_theme()
        h.wait(1)
    t = "clair" if theme == "light" else "sombre"
    bibliotheque()
    etape(f"01_principal_{t}", lambda: None)
    etape(f"02_accueil_{t}", lambda: (app.show_home(), h.wait(1)))
    if app.home_visible:
        app.leave_home()
    etape(f"03_visionneuse_{t}", lambda: (app.open_viewer(0), h.wait(2), placer_dernier()))
    etape(f"04_carte_{t}", lambda: (app.open_map(), h.wait(3), placer_dernier()))
    etape(f"05_statistiques_{t}", lambda: (app.open_stats(), h.wait(4), placer_dernier()))
    etape(f"06_recherche_avancee_{t}", lambda: (app.open_advanced_search(), h.wait(1.5)))
    etape(f"07_mode_dossier_{t}", lambda: (app.mode_var.set(ip.MODE_FOLDER), app.set_mode(ip.MODE_FOLDER),
                                            app.open_folder(h.folder), h.wait(4)))
    etape(f"08_collections_{t}", lambda: (app.mode_var.set(ip.MODE_COLLECTIONS), app.set_mode(ip.MODE_COLLECTIONS),
                                          h.wait(2)))
    bibliotheque()
    etape(f"09_selection_{t}", lambda: (app.select_page(), h.wait(1)))
    app.clear_selection()
    etape(f"10_panneau_reduit_{t}", lambda: (app.toggle_sidebar(True), h.wait(1)))
    app.toggle_sidebar(False)
    h.wait(1)
    # Espaces ajoutés par la V4
    etape(f"11_collection_intelligente_{t}", collections)
    etape(f"12_explorateur_exif_{t}", exif)
    etape(f"13_carnets_voyages_{t}", voyages)
    etape(f"14_carte_par_journees_{t}", carte_jours)
    etape(f"15_catalogues_{t}", catalogues)
    etape(f"16_recherche_visuelle_{t}", visuelle)

print("captures :", len(faites), flush=True)
h.stop()
h.cleanup()
