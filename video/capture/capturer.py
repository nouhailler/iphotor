#!/usr/bin/env python3
"""Capture des VRAIS écrans d'iphotor pour le tutoriel vidéo (video-studio ne filme que des pages web).

Lance iphotor dans un écran virtuel (Xwayland), avec le profil isolé et la photothèque générée du banc
d'essai (tests/gui_harness.py), actionne les vraies commandes, puis enregistre dans video/rejoueur/ :
  - une image par état de l'interface ;
  - index.html : ces images et, sur chacune, les zones data-demo-id aux positions réelles des widgets.
Aucun fichier de l'application n'est modifié ; aucune donnée réelle n'est lue.

Usage : python3 video/capture/capturer.py [--si-absent]
"""
import json
import os
import random
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
SORTIE = os.path.join(RACINE, "video", "rejoueur")
L, H = 1360, 850
BARRE = 30          # barre de titre (l'écran virtuel n'a pas de gestionnaire de fenêtres)
if "--si-absent" in sys.argv and os.path.isfile(os.path.join(SORTIE, "index.html")):
    sys.exit(0)

if "IPHOTOR_CAPTURE" not in os.environ:          # relance de soi-même dans un écran virtuel
    num = next(n for n in range(60, 99) if not os.path.exists(f"/tmp/.X11-unix/X{n}"))
    x = subprocess.Popen(["Xwayland", f":{num}", "-geometry", f"{L}x{H}", "-ac", "-noreset", "-shm"],
                         env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1"), stderr=subprocess.DEVNULL)
    try:
        time.sleep(3)
        env = dict(os.environ, DISPLAY=f":{num}", IPHOTOR_CAPTURE="1")
        env.pop("WAYLAND_DISPLAY", None)
        sys.exit(subprocess.call([sys.executable, os.path.abspath(__file__)], env=env))
    finally:
        x.terminate()

sys.path[:0] = [os.path.join(RACINE, "tests"), RACINE]
import tempfile  # noqa: E402

if not os.path.exists("/tmp/iphotor-demo"):      # chemin lisible dans les écrans qui affichent un emplacement
    tempfile.mkdtemp = lambda *a, **k: (os.makedirs("/tmp/iphotor-demo"), "/tmp/iphotor-demo")[1]
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402
from gui_harness import Harness  # noqa: E402
import fixtures  # noqa: E402

shutil.rmtree(SORTIE, ignore_errors=True)
os.makedirs(SORTIE)
h = Harness()
# Deux fichiers sont volontairement absents ou illisibles dans les tests : on les remplace ici.
for rep, _d, noms in os.walk(os.path.join(h.lib, "Masters")):
    for n in noms:
        if n == "IMG_1033.JPG":
            fixtures.scene(1200, 800, 33).save(os.path.join(rep, n), quality=82)
        if n == "IMG_1026.JPG":
            fixtures.scene(1200, 800, 27).save(os.path.join(rep, "IMG_1027.JPG"), quality=82)
        if n == "IMG_1011.JPG":
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=1", "-y",
                            os.path.join(rep, "IMG_1012.MOV")], check=True)
app = h.start(geometry=f"{L}x{H - 28}+0+0")      # 28 px : barre de menus
ip, root = h.ip, h.root
h.wait(3)

scenes: list[dict] = []
pile: list = []          # fenêtres, de la plus ancienne à la plus récemment placée
POLICE = ImageFont.truetype(subprocess.run(["fc-match", "-f", "%{file}", "Inter:semibold"], capture_output=True,
                                           text=True).stdout, 13)


def rect(w):
    return [w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height()]


def ligne(tree, iid):
    x, y, _w, hh = tree.bbox(iid)
    return [tree.winfo_rootx() + 4, tree.winfo_rooty() + y, tree.winfo_width() - 8, hh]


def tuile(i):
    x, y = app._tile_origin(i)
    c = app.canvas
    return [c.winfo_rootx() + x + 4, int(c.winfo_rooty() + y - c.canvasy(0)) + 2, app.tile_w - 8, app.tile_h - 8]


def fenetres():
    w = [w for w in h.walk(root) if isinstance(w, ip.tk.Toplevel) and w.winfo_viewable() and not w.overrideredirect()]
    return sorted(w, key=lambda f: pile.index(f) if f in pile else -1)


def fermer(w):
    return [w.winfo_rootx() + w.winfo_width() - BARRE, w.winfo_rooty() - BARRE, BARRE, BARRE]


def placer(w, y=None, larg=None, haut=None):
    """Centre la fenêtre, comme le ferait le gestionnaire de fenêtres."""
    h.wait(0.3)
    lw, lh = larg or w.winfo_width(), haut or w.winfo_height()
    w.geometry(f"{lw}x{lh}+{(L - lw) // 2}+{y if y is not None else max(BARRE, (H - lh + BARRE) // 2)}")
    w.lift()
    if w in pile:
        pile.remove(w)
    pile.append(w)
    h.wait(0.5)


def photo():
    brut = os.path.join(SORTIE, "brut.png")
    subprocess.run(["import", "-window", "root", brut], check=True)
    im = Image.open(brut).convert("RGB")
    os.remove(brut)
    origine = im.copy()
    sombre = app.settings.theme == "dark"
    for w in fenetres():
        x, y, lw, lh = rect(w)
        fen = origine.crop((x, y, x + lw, y + lh))
        ombre = Image.new("L", im.size, 0)
        ImageDraw.Draw(ombre).rectangle([x - 2, y - BARRE, x + lw + 2, y + lh + 6], fill=120)
        im.paste((20, 25, 35), (0, 0), ombre.filter(ImageFilter.GaussianBlur(12)))
        im.paste(fen, (x, y))
        d = ImageDraw.Draw(im)
        encre = (225, 230, 238) if sombre else (45, 52, 64)
        d.rectangle([x, y - BARRE, x + lw - 1, y - 1], fill=(38, 44, 54) if sombre else (222, 227, 234))
        d.text((x + lw / 2, y - BARRE / 2), w.title(), font=POLICE, fill=encre, anchor="mm")
        cx, cy = x + lw - BARRE / 2, y - BARRE / 2
        d.line([cx - 4, cy - 4, cx + 4, cy + 4], fill=encre, width=2)
        d.line([cx - 4, cy + 4, cx + 4, cy - 4], fill=encre, width=2)
    return im


def ecran(nom, suite=0, **cibles):
    """Enregistre l'état affiché. cibles : identifiant (_ → -) = (zone, écran suivant ou None).
    suite : durée en ms avant de passer seul à l'écran suivant (animation, progression)."""
    h.wait(0.05 if suite else 0.5)
    photo().save(os.path.join(SORTIE, f"{nom}.png"))
    zones = []
    for ident, (zone, vers) in cibles.items():
        z = rect(zone) if not isinstance(zone, (list, tuple)) else list(zone)
        zones.append({"id": ident.replace("_", "-"), "r": [int(v) for v in z], "vers": vers})
    scenes.append({"nom": nom, "suite": suite, "zones": zones})
    print("écran", nom, flush=True)


def saisie(prefixe, texte, poser, zone, ident):
    """Un écran par caractère saisi : la frappe montrée est celle du vrai champ."""
    for i in range(len(texte) + 1):
        poser(texte[:i])
        h.wait(0.12)
        photo().save(os.path.join(SORTIE, f"{prefixe}-{i}.png"))
    scenes.append({"nom": prefixe, "suite": 0, "champ": len(texte),
                   "zones": [{"id": ident, "r": [int(v) for v in (zone if isinstance(zone, list) else rect(zone))], "vers": None}]})


def ajouter_zone(scene, ident, zone, vers):
    s = next(s for s in scenes if s["nom"] == scene)
    s["zones"].append({"id": ident, "r": [int(v) for v in (zone if isinstance(zone, list) else rect(zone))], "vers": vers})


def bouton(win, texte):
    b = next((w for w in h.walk(win) if w.winfo_class() in ("TButton", "TMenubutton", "TRadiobutton", "TCheckbutton")
              and str(w.cget("text")).strip().startswith(texte) and w.winfo_viewable()), None)
    assert b is not None, f"bouton « {texte} » introuvable"
    return b


def inventaire(win, titre):
    print("==", titre)
    for w in h.walk(win):
        if w.winfo_viewable() and w.winfo_class() in ("TButton", "TMenubutton", "TRadiobutton", "TCombobox", "TLabel", "Canvas", "TScale", "TEntry"):
            t = ""
            try:
                t = str(w.cget("text"))[:50]
            except Exception:
                pass
            print("  ", w.winfo_class(), repr(t), rect(w))


code = 1
try:
    exec(compile(open(os.path.join(ICI, "parcours.py"), encoding="utf-8").read(), "parcours.py", "exec"))
    code = 0
finally:
    h.stop()
    h.cleanup()
if h.errors:
    print("ERREURS TK :", h.errors)
    code = 1

# ── Page rejouée par video-studio ─────────────────────────────────────────────────────────
corps = []
for s in scenes:
    zones = ""
    for n, z in enumerate(s["zones"]):
        balise = "input" if "champ" in s and n == 0 else "button"
        zones += (f'<{balise} data-demo-id="{z["id"]}" ' + (f'data-vers="{z["vers"]}" ' if z["vers"] else "")
                  + 'style="left:{}px;top:{}px;width:{}px;height:{}px">'.format(*z["r"])
                  + ("</button>" if balise == "button" else ""))
    images = [f'{s["nom"]}-{i}' for i in range(s["champ"] + 1)] if "champ" in s else [s["nom"]]
    imgs = "".join(f'<img src="{i}.png" width="{L}" height="{H}" alt=""{" hidden" if k else ""}>' for k, i in enumerate(images))
    corps.append(f'<section id="{s["nom"]}" data-suite="{s["suite"]}">{imgs}{zones}</section>')
ids = [z["id"] for s in scenes for z in s["zones"]]
noms = {s["nom"] for s in scenes}
assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
assert all(z["vers"] in noms for s in scenes for z in s["zones"] if z["vers"])
modele = open(os.path.join(ICI, "modele.html"), encoding="utf-8").read()
with open(os.path.join(SORTIE, "index.html"), "w", encoding="utf-8") as fh:
    fh.write(modele.replace("<!--SCENES-->", "\n".join(corps)))
print(len(scenes), "écrans,", len(ids), "cibles")
sys.exit(code)
