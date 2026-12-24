"""Tests de la page d'accueil intégrée (2.5).

Lancement : python3 tests/test_accueil.py
Le contenu (iphotorlib.accueil) est testé sans affichage ; le parcours dans la vraie interface
nécessite un affichage (sinon il est ignoré).
"""

from __future__ import annotations

import os
import sys
import traceback
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from iphotorlib import accueil  # noqa: E402
from gui_harness import Harness, display_available  # noqa: E402
from helpers import diff, snapshot  # noqa: E402

SIZES = ("900x560", "1280x800", "1920x1080")


class ContentTest(unittest.TestCase):
    def test_sections_et_textes(self):
        self.assertEqual(accueil.HERO_TITLE, "Toutes vos photos. Une seule application.")
        self.assertEqual(len(accueil.WHY), 6)
        self.assertEqual([f.name for f in accueil.FAMILIES],
                         ["Explorer", "Analyser", "Organiser", "Partager et exporter"])
        for fam in accueil.FAMILIES:
            for item in fam.items:
                self.assertTrue(item.icon and item.title and item.text, item)
                self.assertEqual(bool(item.action), bool(item.action_label), item)
        self.assertEqual(len(accueil.PRIVACY), 8)
        self.assertEqual([p for p, _b in accueil.PLATFORMS], ["Debian 13", "Windows 10 / 11"])

    def test_formats_honnetes(self):
        levels = {fmt: level for fmt, level, _n in accueil.FORMATS}
        self.assertEqual(levels["HEIC / HEIF"], "Facultatif")
        self.assertTrue(any("rawpy" in n for _f, _l, n in accueil.FORMATS))
        self.assertTrue(any("lecteur vidéo du système" in n for _f, _l, n in accueil.FORMATS))

    def test_captures_et_absence_de_reseau(self):
        for theme in ("light", "dark"):
            path = accueil.capture_path(theme)
            self.assertTrue(path and os.path.isfile(path), theme)
        with open(accueil.__file__, encoding="utf-8") as fh:
            src = fh.read()
        for word in ("http", "socket", "urllib", "requests"):
            self.assertNotIn(word, src)

    def test_version_unique(self):
        with open(os.path.join(ROOT, "iphotor.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertEqual(src.count('APP_VERSION = "'), 1)
        with open(accueil.__file__, encoding="utf-8") as fh:
            self.assertNotIn("2.5.0", fh.read())


def _bindings(root) -> dict:
    out = {}
    for seq in root.bind():
        out[("root", seq)] = root.bind(seq)
    for seq in root.bind_all():
        out[("all", seq)] = root.bind_all(seq)
    return out


def _overflow(h, home) -> list:
    """Éléments du canvas qui dépassent la largeur visible."""
    c = home.canvas
    w = c.winfo_width()
    bad = []
    for item in c.find_all():
        if c.type(item) != "window" and c.itemcget(item, "state") == "hidden":
            continue
        bb = c.bbox(item)
        if c.type(item) == "window":
            win = c.nametowidget(c.itemcget(item, "window"))
            x, _y = c.coords(item)
            anchor = c.itemcget(item, "anchor")
            left = x - win.winfo_reqwidth() if "e" in anchor else x
            bb = (left, 0, left + win.winfo_reqwidth(), 0)
        if bb and c.type(item) != "rectangle" and (bb[0] < -1 or bb[2] > w + 1):
            bad.append((c.type(item), bb, w))
    region = str(c.cget("scrollregion")).split()
    last = max((c.bbox(i)[3] for i in c.find_all() if c.bbox(i)), default=0)
    if len(region) == 4 and last > float(region[3]) + 1:
        bad.append(("scrollregion", last, region))
    return bad


def run_all(h: Harness) -> None:
    ip = h.ip
    sources = (os.path.dirname(h.lib), h.folder)
    before = snapshot(*sources)
    app = h.start()
    h.check("démarrage normal : explorateur affiché, accueil non créé (banc d'essai)",
            app.home is None and not app.home_visible and bool(app.page_photos) and app.body_pane.winfo_ismapped())
    binds = _bindings(app.root)
    photos_obj = app.photos

    # --- affichage de l'accueil
    app.btn_home.invoke()
    h.wait(1)
    home = app.home
    h.check("accueil : bouton de la barre supérieure", app.home_visible and home.frame.winfo_ismapped())
    h.check("accueil : explorateur et barre d'outils masqués",
            not app.body_pane.winfo_ismapped() and not app.toolbar.winfo_ismapped())
    h.check("accueil : aucun mode en surbrillance", app.mode_var.get() == "" and app.home_var.get())
    h.check("accueil : l'explorateur n'est pas rechargé", app.photos is photos_obj)
    h.check("accueil : version issue de APP_VERSION",
            any(ip.APP_VERSION in str(home.canvas.itemcget(i, "text")) for i in home.canvas.find_all()
                if home.canvas.type(i) == "text"))
    keys = accueil.action_keys() - {"features"}
    h.check("accueil : chaque action du contenu est reliée à une méthode réelle",
            all(callable(app.home_action(k)) for k in keys), [k for k in keys if not callable(app.home_action(k))])
    h.check("accueil : liens dessinés = actions réelles", set(home.actions_drawn) >= keys,
            keys - set(home.actions_drawn))

    # --- V3 (étape 4) : tableau de bord
    data = home.data or {}
    h.check("accueil V3 : tableau de bord en tête de page",
            "dash" in home.anchors and home.anchors["dash"] < home.anchors.get("why", float("inf")), home.anchors)
    h.check("accueil V3 : source affichée = bibliothèque ouverte",
            data.get("kind") == "library" and data.get("root") == app.library.root, data.get("kind"))
    stats = {s[1]: s[2] for s in data.get("stats", [])}
    h.check("accueil V3 : chiffres = compteurs du panneau latéral",
            stats.get("Photos") == app.tree.set("all", "n") and stats.get("Albums") == app.tree.set("sec:albums", "n"),
            stats)
    thumb_dir = os.path.abspath(app.cache.thumb_dir)
    shown = [p for _v, _ph, p in data.get("recent", [])] + ([data["hero"][2]] if data.get("hero") else [])
    h.check("accueil V3 : photos du tableau de bord lues dans le cache d'iphotor uniquement",
            all(os.path.abspath(p).startswith(thumb_dir + os.sep) for p in shown), shown[:3])
    h.check("accueil V3 : sources récentes issues des réglages",
            all(src[1] in (app.settings.recent or []) + (app.settings.recent_folders or [])
                for src in data.get("sources", [])), data.get("sources", [])[:2])

    # --- tailles de fenêtre
    for geo in SIZES:
        app.root.geometry(geo)
        h.wait(1.2)
        app.root.update()
        bad = _overflow(h, home)
        h.check(f"accueil {geo} : aucun élément ne déborde", not bad, bad[:3])
    app.root.geometry("1400x860")
    h.wait(1)

    # --- défilement vers une section
    home.scroll_to("features")
    h.wait(0.3)
    h.check("accueil : « Découvrir les fonctionnalités » fait défiler", home.canvas.yview()[0] > 0.05,
            home.canvas.yview())
    home.canvas.yview_moveto(0)

    # --- thèmes
    app.set_theme("dark")
    h.wait(1)
    h.check("thème sombre : accueil redessiné", not home.dirty and home.canvas.cget("bg") == ip.COLORS["bg"]
            and ip.COLORS["bg"] == ip.PALETTES["dark"]["bg"])
    app.set_theme("light")
    h.wait(1)
    h.check("thème clair : accueil redessiné", not home.dirty and home.canvas.cget("bg") == ip.PALETTES["light"]["bg"])

    # --- « Ouvrir une photothèque » : vrai dialogue
    b = h.button(home.canvas, "Ouvrir une photothèque")
    b.invoke()
    h.wait(1, lambda: h.toplevels("Ouvrir une bibliothèque"))
    wins = h.toplevels("Ouvrir une bibliothèque")
    h.check("bouton « Ouvrir une photothèque » : LibraryDialog ouvert", bool(wins))
    for w in wins:
        w.destroy()
    h.check("dialogue annulé : l'accueil reste affiché", app.home_visible)
    app.switch_library(h.lib)
    h.wait(8, lambda: bool(app.page_photos) and not app._building)
    h.check("bibliothèque ouverte : retour à l'explorateur", not app.home_visible and app.body_pane.winfo_ismapped()
            and app.toolbar.winfo_ismapped() and bool(app.page_photos))
    h.check("dernière bibliothèque mémorisée", ip.Settings().last_library == os.path.abspath(h.lib))

    # --- « Explorer un dossier » : vrai dialogue de dossier (simulé), vrai mode dossier
    app.show_home()
    h.wait(0.5)
    orig = ip.filedialog.askdirectory
    ip.filedialog.askdirectory = lambda **kw: h.folder
    try:
        h.button(home.canvas, "Explorer un dossier").invoke()
        h.wait(8, lambda: app.mode == ip.MODE_FOLDER and bool(app.page_photos))
    finally:
        ip.filedialog.askdirectory = orig
    h.check("bouton « Explorer un dossier » : mode dossier ouvert", app.mode == ip.MODE_FOLDER
            and not app.home_visible and bool(app.page_photos) and app.mode_var.get() == ip.MODE_FOLDER)

    # --- retour par les boutons de mode
    app.show_home()
    h.wait(0.3)
    app.mode_buttons[ip.MODE_LIBRARY].invoke()
    h.wait(3, lambda: bool(app.page_photos))
    h.check("mode Bibliothèque depuis l'accueil", app.mode == ip.MODE_LIBRARY and not app.home_visible
            and app.mode_var.get() == ip.MODE_LIBRARY and bool(app.page_photos))
    app.show_home()
    h.wait(0.3)
    app.mode_buttons[ip.MODE_COLLECTIONS].invoke()
    h.wait(1)
    h.check("mode Collections depuis l'accueil", app.mode == ip.MODE_COLLECTIONS and not app.home_visible)
    app.show_home()
    h.wait(0.3)
    app.mode_buttons[ip.MODE_FOLDER].invoke()
    h.wait(3, lambda: bool(app.page_photos))
    h.check("mode Dossier depuis l'accueil (état conservé)", app.mode == ip.MODE_FOLDER and bool(app.page_photos))
    app.mode_buttons[ip.MODE_LIBRARY].invoke()
    h.wait(3, lambda: bool(app.page_photos))

    # --- bouton Accueil désactivé, chronologie, barre d'outils
    app.show_home()
    h.wait(0.3)
    app.btn_home.invoke()
    h.wait(0.3)
    h.check("second clic sur Accueil : retour à l'explorateur", not app.home_visible and app.body_pane.winfo_ismapped())
    app.show_home()
    app.toolbar_var.set(False)
    app.toggle_toolbar()
    app.toolbar_var.set(True)
    app.toggle_toolbar()
    h.check("barre d'outils non réaffichée par-dessus l'accueil", not app.toolbar.winfo_ismapped())
    app.home_action("timeline")()
    h.wait(1)
    h.check("lien « Chronologie » : explorateur, chronologie sélectionnée",
            not app.home_visible and app.tree.selection() == ("timeline",) and app.toolbar.winfo_ismapped())

    # --- réglage « Afficher au démarrage »
    app.show_home()
    home.startup_var.set(True)
    home._toggle_startup()
    h.check("réglage « afficher au démarrage » enregistré", ip.Settings().home_startup is True)
    home.startup_var.set(False)
    home._toggle_startup()
    h.check("premier lancement détecté seulement sans historique", ip.Settings().is_first_launch() is False
            and ip.Settings(os.path.join(h.tmp, "vide.json")).is_first_launch() is True)
    app.leave_home()

    h.check("raccourcis clavier inchangés", _bindings(app.root) == binds)
    h.stop()

    # --- premier lancement sur une bibliothèque absente : accueil, pas de dialogue automatique
    lm = ip.LibraryManager(os.path.join(h.tmp, "absente", "iPhoto Library"))
    cm = ip.CacheManager(lm)
    cm.ensure_dirs()
    h.root = ip.tk.Tk(className="iphotor")
    h.root.report_callback_exception = h._tk_error
    h.app = app = ip.MainWindow(h.root, lm, cm, settings=ip.Settings(), show_home=True)
    h.root.after(300, h._close_messageboxes)
    h.wait(2)
    h.check("premier lancement : accueil affiché sans ouvrir le dialogue",
            app.home_visible and not h.toplevels("Ouvrir une bibliothèque"))
    h.stop()

    h.check("LECTURE SEULE : sources inchangées", diff(before, snapshot(*sources)) == [],
            diff(before, snapshot(*sources))[:5])
    h.check("aucune erreur Tk", not h.errors, h.errors[:3])


class HomeGuiTest(unittest.TestCase):
    @unittest.skipUnless(display_available(), "aucun affichage disponible")
    def test_accueil(self):
        h = Harness()
        try:
            run_all(h)
        except Exception:
            traceback.print_exc()
            h.check("exception pendant le parcours", False, traceback.format_exc(limit=3))
        finally:
            try:
                h.stop()
            except Exception:
                pass
            ok, n = h.summary()
            print(f"\nRÉSULTAT : {ok}/{n} vérifications réussies")
            h.cleanup()
        self.assertEqual(ok, n, [r for r in h.results if not r[1]])


if __name__ == "__main__":
    unittest.main()
