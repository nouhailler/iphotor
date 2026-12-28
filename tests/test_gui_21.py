"""Tests d'intégration des améliorations 2.1 dans la vraie interface.

Lancement : python3 tests/test_gui_21.py (nécessite un affichage ; sinon le test est ignoré).
"""

from __future__ import annotations

import os
import sys
import traceback
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixtures import build_photos5, build_photos_version  # noqa: E402
from gui_harness import OPENED, Harness, display_available  # noqa: E402
from helpers import diff, snapshot  # noqa: E402


def run_all(h: Harness) -> None:
    ip = h.ip
    p5 = build_photos5(os.path.join(h.tmp, "sources_p5"))
    p10 = build_photos_version(os.path.join(h.tmp, "sources_p10"), 10)
    sources = (os.path.dirname(h.lib), p5, p10)
    before = snapshot(*sources)
    app = h.start()
    h.wait(3, lambda: len(app.tile_images) >= 90)

    # --- barre d'outils (2.4)
    tb = app.toolbar_buttons
    # V3 (A14) : 11 commandes depuis la 2.15 (*Audit ▾* regroupe trois anciennes) ; liste exacte vérifiée
    expected = ["search", "timeline", "map", "slideshow", "valbum", "basket", "apple", "stats", "audit", "export",
                "about"]
    h.check("barre d'outils : 11 boutons, ceux attendus", sorted(tb) == sorted(expected)
            and app.toolbar.winfo_ismapped(), list(tb))
    h.check("barre d'outils : Infos Apple actif en mode bibliothèque", "disabled" not in tb["apple"].state())
    tb["stats"].invoke()
    h.wait(1.5)
    h.check("barre d'outils : Statistiques s'ouvre", bool(h.toplevels("Statistiques")))
    for w in h.toplevels("Statistiques"):
        w.destroy()
    app._toolbar_width = -999
    app._layout_toolbar(600)   # V3 (A3) : à 900 px les libellés courts des 11 commandes tiennent désormais
    h.check("barre d'outils étroite : icônes seules", str(tb["map"].cget("compound")) == "image")
    app._toolbar_width = -999
    app._layout_toolbar(1700)
    h.check("barre d'outils large : icône + libellé", str(tb["map"].cget("compound")) == "top"
            and tb["search"].cget("text") == "Recherche avancée")
    app.toolbar_var.set(False)
    app.toggle_toolbar()
    h.wait(0.3)
    hidden = not app.toolbar.winfo_ismapped() and app.settings.toolbar is False
    app.toolbar_var.set(True)
    app.toggle_toolbar()
    h.wait(0.3)
    h.check("barre d'outils masquable (Affichage) et réaffichée", hidden and app.toolbar.winfo_ismapped())
    app.mode_var.set(ip.MODE_FOLDER)
    app.set_mode(ip.MODE_FOLDER)
    h.wait(0.6)
    h.check("barre d'outils : Infos Apple inactif en mode dossier", "disabled" in tb["apple"].state())
    app.mode_var.set(ip.MODE_LIBRARY)
    app.set_mode(ip.MODE_LIBRARY)
    h.wait(0.6)
    h.check("barre d'outils : réactivé au retour en bibliothèque", "disabled" not in tb["apple"].state())

    # --- #7 zoom dans la visionneuse
    app.open_viewer(0)
    v = app.viewer
    h.wait(2, lambda: v.pil is not None)
    v.win.geometry("900x700")
    h.wait(0.8)
    v.zoom_actual()
    h.wait(0.3)
    h.check("zoom : 100 % (photo plus grande que la fenêtre)", v.zoom == 1.0, v.zoom)
    v.zoom_by(1.25)
    h.check("zoom : molette / + (125 %)", abs(v.zoom - 1.25) < 1e-6, v.zoom)
    c0 = v.center
    v._press(type("E", (), {"x": 400, "y": 300})())
    v._pan(type("E", (), {"x": 300, "y": 250})())
    h.check("zoom : panoramique (glisser)", v.center != c0, (c0, v.center))
    v.zoom_fit()
    h.check("zoom : 0 = ajuster", v.zoom == 0.0)
    v.win.focus_force()
    h.wait(0.3)
    v.win.event_generate("<KeyPress-1>", when="tail")
    h.wait(0.3)
    h.check("zoom : touche 1 = 100 %", v.zoom == 1.0)
    v.close()

    # --- #14 taille des vignettes
    app.set_thumb_size(300)
    h.wait(3, lambda: len(app.tile_images) >= 20)
    st = next(iter(app.tile_images.values()))
    h.check("vignettes 300 px : grille et images redimensionnées", app.tile_w == 324 and app.settings.thumb_size == 300
            and max(st["size"]) == 300, (app.tile_w, st.get("size")))
    app.set_thumb_size(160)
    h.wait(1)

    # --- #6 tri en mode bibliothèque
    app.lib_sort_var.set("Date (récentes d'abord)")
    app._on_lib_sort()
    h.wait(0.8)
    dates = [p.date for p in app.page_photos if p.date is not None]
    h.check("tri bibliothèque : date décroissante", dates == sorted(dates, reverse=True) and app.page_photos[0].id == 148,
            app.page_photos[0].id)
    app.lib_sort_var.set("Ordre de la vue")
    app._on_lib_sort()
    h.wait(0.5)

    # --- #15 défilement continu
    app.continuous_var.set(True)
    app.toggle_continuous()
    h.wait(1)
    h.check("défilement continu : 100 premières photos", len(app.page_photos) == 100 and app.page_count() == 1)
    app.canvas.yview_moveto(1.0)
    h.wait(1.5, lambda: len(app.page_photos) == 148)
    h.check("défilement continu : chargement progressif en bas de grille", len(app.page_photos) == 148)
    app.canvas.yview_moveto(1.0)
    h.wait(2)
    loaded = sorted(app.tile_images)
    h.check("défilement continu : vignettes de la zone visible chargées", loaded and loaded[-1] >= 140, loaded[-3:])
    app.open_viewer(120)
    h.wait(1)
    h.check("défilement continu : visionneuse à l'index absolu", app.viewer.index == 120 and app.current_index == 120)
    app.viewer.close()
    app.continuous_var.set(False)
    app.toggle_continuous()
    h.wait(0.8)
    h.check("retour à la pagination", len(app.page_photos) == 100 and app.page_count() == 2)

    # --- #3 fichiers introuvables
    app.tree.selection_set("missing")
    h.wait(10, lambda: app._missing_ids is not None)
    h.wait(0.5)
    h.check("fichiers introuvables : liste et filtre", sorted(app._missing_ids or []) == [12, 27]
            and app.view.kind == "ids" and app.total == 2, app._missing_ids)
    h.check("fichiers introuvables : compteur dans le panneau", app.tree.set("missing", "n") == "2")

    # --- #5 recherche #tag + autocomplétion ; #16 renommer un tag
    p0 = app.photos.get(5)
    app.annotations.set_tags(*app._key(p0), ["Paysage", "Montagne"])
    app._after_annotation_change()
    app.search_entry.focus_set()
    app.search_var.set("#pay")
    app._on_search_key(type("E", (), {"keysym": "y"})())
    h.wait(0.3)
    h.check("autocomplétion des tags", app._tag_popup is not None and app._tag_popup._lb.get(0) == "# Paysage")
    app.do_search()
    h.wait(0.6)
    h.check("recherche #tag : vue du tag", app.view.kind == "keys" and app.total == 1 and "Paysage" in app.view.title,
            app.view.title)
    app.root.focus_set()
    h.on_modal("Renommer le tag", lambda w: (h.entries(w)[0].delete(0, "end"), h.entries(w)[0].insert(0, "Nature"),
                                             h.button(w, "Renommer").invoke()))
    app.rename_tag_dialog("Paysage")
    h.wait(0.3)
    h.check("renommer un tag sur toutes les photos", app.tags_of(p0) == ["Montagne", "Nature"], app.tags_of(p0))

    # --- #10 notes personnelles
    def write_note(w):
        t = [x for x in h.walk(w) if x.winfo_class() == "Text"][0]
        t.insert("1.0", "À tirer en A4")
        h.button(w, "Enregistrer").invoke()
    h.on_modal("Note personnelle", write_note)
    app.edit_note(p0)
    h.wait(0.3)
    h.check("note personnelle enregistrée", app.note_of(p0) == "À tirer en A4")
    app.run_advanced_search({"rules": [{"field": "note", "op": "contains", "value": "tirer"}]})
    h.wait(3, lambda: app.view.kind == "ids" and app.total == 1)
    h.check("recherche avancée sur les notes", app.view.kind == "ids" and app.view.ids == (5,))
    app.open_viewer(0)
    h.wait(1)
    h.check("note affichée dans la visionneuse", "À tirer en A4" in app.viewer.info_note.cget("text"))
    app.viewer.close()

    # --- #17 à propos ; #12 panier ; #11 export renommé
    app.about_library()
    h.wait(0.6)
    h.check("À propos de la photothèque", bool(h.toplevels("À propos de la photothèque")))
    for w in h.toplevels("À propos"):
        w.destroy()
    app.tree.selection_set("all")
    h.wait(0.6)
    app.add_to_basket(app.page_photos[:3])
    app.tree.item("sec:albums", open=True)
    app.tree.selection_set("a:12:flat")
    h.wait(0.8)
    app.add_to_basket(app.page_photos[:2])
    bid = app.basket_id()
    h.check("panier d'export : photos de plusieurs albums", len(app.collections.items(bid)) == 5)
    app.mode_var.set(ip.MODE_COLLECTIONS)
    app.set_mode(ip.MODE_COLLECTIONS)
    h.wait(0.6)
    h.check("panier visible dans Collections", app.ctree.exists(f"va:{bid}"))
    app.settings.copy_dest = h.dest

    def copy_opts(w):
        cd = [x for x in h.walk(w) if x.winfo_class() == "TEntry"]
        pat = next(e for e in cd if "{" in e.get())
        pat.delete(0, "end")
        pat.insert(0, "{date}_{compteur:2}")
        for cb in h.walk(w):
            if cb.winfo_class() == "TCheckbutton" and str(cb.cget("text")).startswith(("Renommer", "Convertir")):
                cb.invoke() if "selected" not in cb.state() else None
            if cb.winfo_class() == "TCheckbutton" and str(cb.cget("text")).startswith("Créer un sous-dossier"):
                cb.invoke() if "selected" in cb.state() else None
        h.button(w, "Copier").invoke()
    h.on_modal("Copier vers", copy_opts)
    app._copy_valbum(bid)
    h.wait(6, lambda: len([f for f in os.listdir(h.dest) if f.endswith(".jpg")]) >= 4)
    out = sorted(f for f in os.listdir(h.dest) if f.endswith(".jpg"))
    h.check("copie du panier renommée selon le motif", len(out) >= 4 and all(f[4] == "-" and f[10] == "_" for f in out),
            out)
    h.wait(3, lambda: bool(h.toplevels("Copie en cours")) is False)
    h.wait(1.5)
    app.empty_basket()
    h.wait(0.3)
    h.check("panier vidé (photos intactes)", not app.collections.items(bid))
    app.mode_var.set(ip.MODE_LIBRARY)
    app.set_mode(ip.MODE_LIBRARY)
    h.wait(0.6)
    # --- #13 galerie HTML
    gal = os.path.join(h.dest, "galerie")
    app.tree.selection_set("a:12:flat")
    h.wait(0.6)
    app.export_gallery("view", gal)
    h.wait(15, lambda: os.path.isfile(os.path.join(gal, "index.html")))
    h.wait(0.5)
    h.check("galerie HTML statique", os.path.isfile(os.path.join(gal, "index.html"))
            and len(os.listdir(os.path.join(gal, "miniatures"))) >= 20)
    h.wait(1.0, lambda: os.path.join(gal, "index.html") in OPENED)
    h.check("galerie : ouverture demandée, sans navigateur lancé",
            os.path.join(gal, "index.html") in OPENED, f"{OPENED[-3:]}")
    h.stop()

    # --- #1 Photos 5+ dans l'interface
    app = h.start(library=p5)
    h.check("Photos 5+ : bibliothèque ouverte (expérimental)", app.total == 23, app.total)
    app.tree.item("sec:folders", open=True)
    h.wait(0.3)
    def descendants(iid):     # V3 (A4) : « Italie » est rangé dans le dossier d'albums « Voyages » (2.6)
        for c in app.tree.get_children(iid):
            yield c
            yield from descendants(c)
    names = {app.tree.item(i, "text").strip().split("   (")[0]: i for i in descendants("sec:albums")}
    h.check("Photos 5+ : albums et favoris", "Italie" in names and "Favoris" in names, list(names))
    app.tree.selection_set(names.get("Italie", "all"))
    h.wait(2, lambda: len(app.tile_images) >= 4)
    h.check("Photos 5+ : vignettes affichées", sum(1 for x in app.tile_images.values() if x.get("img")) >= 4)
    app.open_viewer(0)
    h.wait(2, lambda: app.viewer.pil is not None)
    h.check("Photos 5+ : visionneuse", app.viewer.pil is not None)
    app.viewer.close()
    app.about_library()
    h.wait(0.6)
    h.check("Photos 5+ : format affiché dans À propos", bool(h.toplevels("À propos de la photothèque")))
    for w in h.toplevels("À propos"):
        w.destroy()
    h.stop()

    # --- Photos 10 : carte avec les coordonnées GPS de la base Photos (sans analyse EXIF)
    app = h.start(library=p10)
    h.check("Photos 10 : version détectée", "Photos 10" in app.cache.read_meta().get("app_version", ""))
    got = {}
    orig = ip.GeoWindow.__init__

    def spy(self, a, points, missing, from_library=0, **kw):     # V3 (A14) : focus, restrict depuis la 2.11
        got.update(points=points, extra=from_library)
        orig(self, a, points, missing, from_library, **kw)
    ip.GeoWindow.__init__ = spy
    try:
        app.open_map()
        h.wait(0.6)
    finally:
        ip.GeoWindow.__init__ = orig
    h.check("carte : positions de la base Photos (dont original dans iCloud)",
            got.get("extra") == 3 and sorted(p.photo_id for p in got.get("points", [])) == [3, 9, 10], got.get("extra"))
    for w in h.toplevels("Carte"):
        w.destroy()
    seen = {}
    orig_e = ip.ExifDialog.__init__

    def spy_e(self, a, parent, p, path, data):
        seen.update(data=data, path=path)
        orig_e(self, a, parent, p, path, data)
    ip.ExifDialog.__init__ = spy_e
    try:
        app.show_exif(app.photos.get(3))
        h.wait(2, lambda: "data" in seen)
    finally:
        ip.ExifDialog.__init__ = orig_e
    h.check("infos de la photo : GPS de la base Photos pour un aperçu iCloud sans EXIF",
            seen.get("data", {}).get("gps") is not None and abs(seen["data"]["gps"][0] - 45.764) < 1e-6,
            seen.get("data", {}).get("gps"))
    for w in h.toplevels("Informations"):
        w.destroy()
    h.stop()
    h.check("LECTURE SEULE : sources inchangées (dont Photos.sqlite)", diff(before, snapshot(*sources)) == [],
            diff(before, snapshot(*sources))[:5])
    h.check("aucune erreur Tk", not h.errors, h.errors[:3])


class Gui21Test(unittest.TestCase):
    @unittest.skipUnless(display_available(), "aucun affichage disponible")
    def test_ameliorations(self):
        h = Harness()
        try:
            run_all(h)
        except Exception:
            traceback.print_exc()
            h.check("exception pendant les parcours", False, traceback.format_exc(limit=3))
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
