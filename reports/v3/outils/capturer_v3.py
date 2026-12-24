#!/usr/bin/env python3
"""Captures réelles d'iphotor pour la V3 (avant / après), sur la photothèque de démonstration.

Lance la vraie application (tests/gui_harness.py : profil isolé, données générées, aucune donnée
réelle lue) dans un écran X virtuel (Xwayland), ouvre les principaux écrans et enregistre une image
PNG de l'écran entier pour chacun. La carte est mise hors ligne (aucune tuile téléchargée).

Usage : python3 reports/v3/outils/capturer_v3.py <dossier de sortie> <largeur>x<hauteur> [échelle]
        (échelle : valeur de IPHOTOR_SCALE, pour simuler un écran HiDPI ; 1 par défaut)
"""
import os
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(os.path.dirname(ICI)))
SORTIE = os.path.abspath(sys.argv[1])
L, H = (int(v) for v in sys.argv[2].split("x"))
ECHELLE = sys.argv[3] if len(sys.argv) > 3 else "1"

if "IPHOTOR_V3_CAPTURE" not in os.environ:          # relance de soi-même dans un écran virtuel
    num = next(n for n in range(70, 99) if not os.path.exists(f"/tmp/.X11-unix/X{n}"))
    x = subprocess.Popen(["Xwayland", f":{num}", "-geometry", f"{L}x{H}", "-ac", "-noreset", "-shm"],
                         env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1"), stderr=subprocess.DEVNULL)
    try:
        time.sleep(3)
        env = dict(os.environ, DISPLAY=f":{num}", IPHOTOR_V3_CAPTURE="1", IPHOTOR_SCALE=ECHELLE)
        env.pop("WAYLAND_DISPLAY", None)
        sys.exit(subprocess.call([sys.executable, os.path.abspath(__file__)] + sys.argv[1:], env=env))
    finally:
        x.terminate()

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


def ecran(nom: str) -> None:
    h.wait(1.5)
    app.root.update()
    chemin = os.path.join(SORTIE, f"{nom}.png")
    subprocess.run(["import", "-window", "root", chemin], check=True)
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


def placer_dernier(geom: str) -> None:
    tops = [w for w in app.root.winfo_children() if isinstance(w, ip.tk.Toplevel)]
    if tops:
        tops[-1].geometry(geom)


plein = f"{L}x{H - 30}+0+0"
for theme in ("light", "dark"):
    if app.settings.theme != theme:
        app.toggle_theme()
        h.wait(1)
    t = "clair" if theme == "light" else "sombre"
    etape(f"01_principal_{t}", lambda: None)
    etape(f"02_accueil_{t}", lambda: (app.show_home(), h.wait(1)))
    if app.home_visible:
        app.leave_home()
    etape(f"03_visionneuse_{t}", lambda: (app.open_viewer(0), h.wait(2), placer_dernier(plein)))
    etape(f"04_carte_{t}", lambda: (app.open_map(), h.wait(3), placer_dernier(plein)))
    etape(f"05_statistiques_{t}", lambda: (app.open_stats(), h.wait(4), placer_dernier(plein)))
    etape(f"06_recherche_avancee_{t}", lambda: (app.open_advanced_search(), h.wait(1.5)))
    etape(f"07_mode_dossier_{t}", lambda: (app.mode_var.set(ip.MODE_FOLDER), app.set_mode(ip.MODE_FOLDER),
                                            app.open_folder(h.folder), h.wait(4)))
    app.mode_var.set(ip.MODE_LIBRARY)
    app.set_mode(ip.MODE_LIBRARY)
    h.wait(2)

print("captures :", len(faites), flush=True)
h.stop()
h.cleanup()
