"""Tests d'interface des espaces de la V4 (étape 7), dans la vraie application et sur la photothèque
de démonstration générée (aucune donnée réelle) :

  A. collections intelligentes : groupe OU imbriqué, compte en direct, création, duplication ;
  B. explorateur EXIF : champs, valeurs, « Voir les photos », comparaison ;
  C. carnet de voyage : création depuis la sélection, réordonnancement, export HTML / ODT / DOCX (PDF si
     LibreOffice est installé) ;
  D. carte par journées : itinéraire d'un jour, plage horaire, carnet créé depuis la carte ;
  E. catalogue : création, réordonnancement, photo écartée, export dans les mêmes formats ;
  F. recherche visuelle (empreinte intégrée) : indexation, arrêt et reprise, recherche, suppression de
     l'index seul ;
  et pour finir : sources strictement inchangées, aucune erreur Tk.

Lancement : python3 tests/test_gui_v4.py   (nécessite un affichage ; sinon le test est ignoré)
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import sys
import traceback
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from gui_harness import Harness, display_available  # noqa: E402
from helpers import diff, snapshot  # noqa: E402

FORMATS = ["html", "odt", "docx"] + (["pdf"] if shutil.which("soffice") or shutil.which("libreoffice") else [])


def _fill_and_click(h, button: str, text: str = ""):
    """Action pour h.on_modal : écrit text dans le premier champ (s'il y en a un) puis clique button."""
    def act(w):
        ents = h.entries(w)
        if text and ents:
            ents[0].delete(0, "end")
            ents[0].insert(0, text)
        h.button(w, button).invoke()
    return act


def _check_document(h, label: str, path: str, fmt: str) -> None:
    """Le document exporté existe et a la forme attendue (lisible hors ligne, éditable pour ODT / DOCX)."""
    if fmt == "html":
        # l'export renvoie le chemin de index.html, dans un dossier neuf qui contient aussi images/
        index = path if path.endswith(".html") else os.path.join(path, "index.html")
        folder = os.path.dirname(index)
        ok = os.path.isfile(index)
        src = ""
        if ok:
            with open(index, encoding="utf-8") as fh:
                src = fh.read()
        remote = re.findall(r'(?:src|href)="(https?:[^"]+)"', src)
        local = re.findall(r'src="(images/[^"]+)"', src)
        imgs = [n for n in local if os.path.isfile(os.path.join(folder, n))]
        ok = ok and local and len(imgs) == len(local)
        h.check(f"{label} : HTML autonome (images locales, aucune ressource distante)",
                ok and imgs and not remote, (ok, len(imgs), remote[:2]))
    elif fmt in ("odt", "docx"):
        ok = os.path.isfile(path) and zipfile.is_zipfile(path)
        names = zipfile.ZipFile(path).namelist() if ok else []
        want = ("mimetype", "content.xml") if fmt == "odt" else ("word/document.xml",)
        pics = [n for n in names if n.startswith(("Pictures/", "word/media/"))]
        h.check(f"{label} : {fmt.upper()} valide avec ses images", ok and all(w in names for w in want) and pics,
                (ok, names[:3], len(pics)))
    else:
        ok = os.path.isfile(path)
        if ok:
            with open(path, "rb") as fh:
                ok = fh.read(5) == b"%PDF-"
        h.check(f"{label} : PDF produit par LibreOffice", ok, path)


def _export_all(h, label: str, export, out_dir: str) -> None:
    for fmt in FORMATS:
        target = os.path.join(out_dir, f"{label}-{fmt}" if fmt == "html" else f"{label}.{fmt}")
        done = {}
        export(fmt, target, lambda p, d=done: d.setdefault("path", p))
        h.wait(180, lambda: "path" in done)
        h.check(f"{label} : export {fmt.upper()} terminé", "path" in done, fmt)
        if "path" in done:
            _check_document(h, label, done["path"], fmt)


def run_all(h: Harness) -> None:
    ip = h.ip
    app = h.start()
    sources = [h.lib, h.folder]
    before = snapshot(*sources)
    out_dir = os.path.join(h.dest, "documents")
    os.makedirs(out_dir)

    done = {}
    app.analyze_metadata(done=lambda: done.setdefault("ok", True))
    h.wait(120, lambda: done.get("ok"))
    _total, analysed, _exif = app.metadata_coverage()
    h.check("analyse des métadonnées", analysed > 0, analysed)

    # ------------------------------------------------------------ 0. panneau latéral (§ 6 du cahier des charges)
    roots, group, where = list(app.tree.get_children("")), None, {}
    for iid in roots:
        if iid.startswith("grp:"):
            group = iid[4:]
        else:
            where[iid] = group
    launchers = app._sidebar_launchers()
    expected = {"run:exif": ("ANALYSE", app.open_exif_explorer), "run:visual": ("ANALYSE", app.open_visual),
                "run:voyages": ("CARTOGRAPHIE", app.open_voyages), "run:catalogues": ("PUBLICATION", app.open_catalogues)}
    wrong = {k: where.get(k) for k, (grp, cmd) in expected.items()
             if where.get(k) != grp or launchers.get(k, (0, 0, None))[2] != cmd}
    h.check("0 panneau : lanceurs V4 dans ANALYSE, CARTOGRAPHIE et PUBLICATION, reliés aux bons espaces",
            not wrong and "grp:PUBLICATION" in roots, wrong)

    # ------------------------------------------------------------ A. collections intelligentes
    app.open_advanced_search()
    dlg = app._adv_dialog
    title = dlg.win.title()
    # un groupe OU dans un ET : forme imbriquée de la V4
    crit = {"match": "all", "rules": [
        {"match": "any", "rules": [{"field": "gps", "op": "yes"}, {"field": "iso", "op": "ge", "value": "800"}]}]}
    dlg.load(crit)
    dlg._schedule_count()
    h.wait(15, lambda: "correspond" in dlg.live.cget("text"))
    live = dlg.live.cget("text")
    con = sqlite3.connect(os.path.join(app.cache.cache_dir, "metadata.sqlite3"))
    exp_n = con.execute("SELECT COUNT(*) FROM photo_meta WHERE gps_lat IS NOT NULL OR iso >= 800").fetchone()[0]
    con.close()
    n_live = int(re.sub(r"\D", "", live.split(" ")[0]) or -1)
    h.check("A1 compte en direct d'un groupe OU imbriqué", n_live == exp_n, (live, exp_n))
    h.on_modal("Collection intelligente", _fill_and_click(h, "Créer", "V4 GPS ou ISO élevé"))
    dlg.create_smart()
    h.wait(0.5)
    smart = app.collections.albums("smart")
    h.check("A2 collection intelligente créée", len(smart) == 1, [a.name for a in smart])
    if smart:
        sid = smart[0].id
        app.tree.selection_set(f"smart:{sid}")
        h.wait(5, lambda: app.view.kind == "ids" and app.total == exp_n)
        h.check("A3 contenu de la collection à l'ouverture", app.total == exp_n, (app.total, exp_n))
        h.on_modal("Dupliquer", _fill_and_click(h, "Dupliquer", "V4 copie"))
        app._duplicate_smart(sid)
        h.wait(0.8)
        smart = app.collections.albums("smart")
        crits = [a.criteria for a in smart]
        h.check("A4 duplication : deux collections, mêmes critères, originale intacte",
                len(smart) == 2 and crits[0] == crits[1] and app.collections.get(sid).name == "V4 GPS ou ISO élevé",
                [a.name for a in smart])
    for w in h.toplevels(title):
        w.destroy()
    h.wait(0.3)

    # ------------------------------------------------------------ B. explorateur EXIF
    app.tree.selection_set("all")
    h.wait(1.0)
    app.open_exif_explorer()
    ew = app._exif_win
    h.wait(30, lambda: len(ew.table.get_children()) > 0)
    h.check("B1 explorateur : 9 champs avec leur couverture", len(ew.dims.get_children()) == 9,
            len(ew.dims.get_children()))
    rows = ew.table.get_children()
    h.check("B2 explorateur : valeurs des appareils", len(rows) >= 2, len(rows))
    if rows:
        ew.table.selection_set(rows[0])
        ew._update_buttons()
        ew.show_photos()
        h.wait(3, lambda: app.view.kind in ("ids", "keys") and app.total > 0)
        h.check("B3 « Voir les photos » envoie les photos dans la grille", app.total > 0, app.view.title)
    if len(rows) >= 2:
        ew.table.selection_set(rows[:2])
        ew._update_buttons()
        ew.compare()
        h.wait(1.0)
        cmp_ = h.toplevels("Comparaison EXIF")
        h.check("B4 comparaison de deux valeurs", bool(cmp_))
        for w in cmp_:
            w.destroy()
    ew.win.destroy()
    h.wait(0.3)

    # ------------------------------------------------------------ C. carnet de voyage
    app.tree.selection_set("all")
    h.wait(1.0)
    app.clear_selection()
    app.select_page()
    n_sel = len(app.selection)
    h.on_modal("Carnet de voyage", _fill_and_click(h, "Créer le voyage", "Voyage de test V4"))
    app.open_voyages(new_from="selection")
    h.wait(2.0, lambda: bool(app.projets.voyages()))
    vw = app._voyage_win
    voy = app.projets.voyages()
    h.check("C1 voyage créé depuis la sélection (références seulement)", len(voy) == 1, (n_sel, voy[:1]))
    if voy:
        vid = voy[0]["id"]
        photos = app.projets.photos(vid)
        h.check("C2 photos du voyage (vidéos ignorées)", 0 < len(photos) <= n_sel, (len(photos), n_sel))
        days = app.projets.days(vid)
        h.check("C3 journées calculées", len(days) >= 1, len(days))
        # « Plus tard » : une photo qui a une voisine le même jour passe après elle
        pair = next(((a, b) for a, b in zip(photos, photos[1:])
                     if ip.voyagelib.day_of(a.get("ts")) == ip.voyagelib.day_of(b.get("ts"))), None)
        if pair:
            a, b = pair
            moved = app.projets.move(vid, a["scope"], a["key"], 1)
            order = [(p["scope"], p["key"]) for p in app.projets.photos(vid)]
            h.check("C4 « Plus tard » dans une journée", moved and order.index((a["scope"], a["key"]))
                    == order.index((b["scope"], b["key"])) + 1, moved)
        _export_all(h, "carnet", lambda fmt, target, cb: app.export_voyage(vid, fmt, target, vw.win, done=cb),
                    out_dir)
    app.clear_selection()

    # ------------------------------------------------------------ D. carte par journées
    app.map_by_days()
    h.wait(4, lambda: getattr(app, "_map_win", None) is not None and bool(app._map_win._day_nodes))
    g = app._map_win
    day_ids = [k for k in (g._day_nodes if g else {}) if k.count(".") == 2]
    h.check("D1 carte rangée par journées", g is not None and g.list_mode.get() == "jours" and day_ids,
            len(day_ids))
    if day_ids:
        best = max(day_ids, key=lambda k: len(g._day_nodes[k][0]))
        g.tree.see(best)
        g.tree.selection_set(best)
        g._on_tree()
        h.wait(2, lambda: bool(g.route))
        h.check("D2 clic sur un jour : son itinéraire", bool(g.route), best)
        g.hour_from.set("00:00")
        g.hour_to.set("23:59")
        g._hours_changed()
        h.wait(1.0)
        h.check("D3 plage horaire appliquée sans perdre le jour", g.hours is not None and bool(g.route), g.hours)
        n_before = len(app.projets.voyages())
        h.on_modal("Carnet de voyage", _fill_and_click(h, "Créer le carnet", "Carnet depuis la carte"))
        g.make_carnet()
        h.wait(3, lambda: len(app.projets.voyages()) > n_before)
        h.check("D4 carnet créé depuis la carte", len(app.projets.voyages()) == n_before + 1)
    if g is not None and g.win.winfo_exists():
        g.win.destroy()
    if getattr(app, "_voyage_win", None) is not None and app._voyage_win.win.winfo_exists():
        app._voyage_win.close()
    h.wait(0.5)

    # ------------------------------------------------------------ E. catalogue
    app.tree.selection_set("all")
    h.wait(1.0)
    app.clear_selection()
    app.select_page()
    app.open_catalogues()
    cw = app._catalogue_win
    h.on_modal("Catalogue", _fill_and_click(h, "Créer le catalogue", "Catalogue de test V4"))
    cw.new_catalogue()
    h.wait(1.0)
    cats = app.projets.catalogues()
    h.check("E1 catalogue créé", len(cats) == 1, cats[:1])
    if cats:
        cid = cats[0]["id"]
        ph = app.projets.catalogue_photos(cid)
        if len(ph) >= 3:
            first = (ph[0]["scope"], ph[0]["key"])
            app.projets.move_in_catalogue(cid, ph[0]["scope"], ph[0]["key"], 1)
            ph2 = app.projets.catalogue_photos(cid)
            h.check("E2 réordonner : la première photo descend d'un rang", (ph2[1]["scope"], ph2[1]["key"]) == first)
            app.projets.set_catalogue_excluded(cid, ph2[2]["scope"], ph2[2]["key"], True)
            kept = app.projets.catalogue_photos(cid, include_excluded=False)
            h.check("E3 photo écartée absente du document", len(kept) == len(ph) - 1, (len(kept), len(ph)))
        cw.refresh_list(cid)
        _export_all(h, "catalogue", lambda fmt, target, cb: app.export_catalogue(cid, fmt, target, cw.win, done=cb),
                    out_dir)
    cw.close()
    app.clear_selection()
    h.wait(0.5)

    # ------------------------------------------------------------ F. recherche visuelle (empreinte intégrée)
    app.tree.selection_set("all")
    h.wait(1.0)
    app.open_visual()
    vis = app._visual_win
    vis.enabled.set(True)
    vis._toggle()
    vis.model.set("signature")
    vis._model_changed()
    idx = app.visual_index()
    vis.start_index(False)
    h.wait(1.0)
    vis.stop_index()
    h.wait(30, lambda: not app._visual_job["thread"].is_alive())
    first = app._visual_job.get("stats") or {}
    vis.start_index(False)
    h.wait(120, lambda: not app._visual_job["thread"].is_alive())
    second = app._visual_job.get("stats") or {}
    n_ok, n_bad = idx.counts("signature", app.visual_source_keys())
    h.check("F1 indexation en arrière-plan, arrêt puis reprise sans recalcul",
            second.get("reused", 0) >= first.get("done", 0) and n_ok > 0 and not second.get("cancelled"),
            (first.get("done"), first.get("cancelled"), second.get("reused"), second.get("done"), n_ok, n_bad))
    photo = next(p for p in app.page_photos if not p.is_video)
    vis.search_photo(photo)
    h.wait(20, lambda: vis.result is not None)
    res = vis.result or {}
    h.check("F2 recherche depuis une photo : résultats classés, source exclue",
            bool(res.get("photos")) and app.meta_key(photo) not in res.get("by_key", {}),
            len(res.get("photos") or []))
    h.answers["Supprimer l'index visuel"] = "yes"
    vis.clear_index()
    h.wait(1.0)
    h.check("F3 suppression de l'index visuel seul", not os.path.exists(idx.path), idx.path)
    vis.win.destroy()
    h.wait(0.5)

    h.stop()
    h.check("LECTURE SEULE : bibliothèque et dossier strictement inchangés", diff(before, snapshot(*sources)) == [],
            diff(before, snapshot(*sources))[:5])
    h.check("aucune erreur Tk", not h.errors, h.errors[:3])


class V4GuiTest(unittest.TestCase):
    @unittest.skipUnless(display_available(), "aucun affichage disponible")
    def test_espaces_v4(self):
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
