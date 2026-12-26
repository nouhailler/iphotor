"""Tests d'interface de l'export vidéo (4.1.0, étape 5), dans la vraie application et sur la photothèque de
démonstration générée (aucune donnée réelle) :

  A. carte : itinéraire d'un jour, « Créer la vidéo… », réglages, page « Photos de la vidéo » (3 photos
     décochées), fabrication courte en 720p, bilan, réglages mémorisés, MP4 lu par ffprobe ;
  B. carte : arrêt en cours de fabrication, aucun fichier laissé ;
  C. carnet de voyage : « Exporter… › Vidéo (MP4)… », ordre du carnet, photo écartée absente, texte du jour ;
  D. dialogue en thème clair (le thème sombre est celui des parcours A à C) ;
  E. visionneuse : boutons de zoom, vue d'ensemble, retour à « Ajusté » ;
  et pour finir : sources strictement inchangées, aucune erreur Tk.

Lancement : python3 tests/test_gui_video.py   (nécessite un affichage et ffmpeg ; sinon le test est ignoré)
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import traceback
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from gui_harness import Harness, display_available  # noqa: E402
from helpers import diff, snapshot  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def probe(path: str) -> list:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,"
                          "nb_frames,duration", "-of", "json", path], capture_output=True, text=True).stdout
    return json.loads(out or "{}").get("streams", [])


def spy(ip, cls_name: str, seen: dict, key: str) -> None:
    """Retient la dernière instance créée de la classe (dialogues modaux : on_modal ne donne que la fenêtre)."""
    cls = getattr(ip, cls_name)
    orig = cls.__init__

    def init(self, *a, **k):
        seen[key] = self
        orig(self, *a, **k)
    cls.__init__ = init


def run_all(h: Harness) -> None:
    ip = h.ip
    app = h.start()
    sources = (h.lib, h.folder)
    before = snapshot(*sources)
    seen: dict = {}
    for name, key in (("VideoDialog", "dlg"), ("VideoPickDialog", "pick"), ("VideoDoneDialog", "done")):
        spy(ip, name, seen, key)
    done = {}
    app.analyze_metadata(done=lambda: done.setdefault("ok", True))
    h.wait(120, lambda: done.get("ok"))

    # -- A. carte -----------------------------------------------------------------------------------------
    app.map_by_days()
    h.wait(4, lambda: getattr(app, "_map_win", None) is not None and bool(app._map_win._day_nodes))
    g = app._map_win
    day_ids = [k for k in g._day_nodes if k.count(".") == 2]
    best = max(day_ids, key=lambda k: len(g._day_nodes[k][0]))
    g.tree.selection_set(best)
    g._on_tree()
    h.wait(2, lambda: bool(g.route))
    h.check("A1 itinéraire d'un jour et bouton « Créer la vidéo… »",
            bool(g.route) and str(g.video_btn.cget("text")) == "Créer la vidéo…")
    dest = os.path.join(h.dest, "carte.mp4")
    ip.filedialog.asksaveasfilename = lambda **kw: dest

    def pick(w):
        o = seen["pick"]
        seen["n_pick"] = len(o.vars)
        h.wait(4, lambda: len([k for k in o._imgs if k != "blank"]) >= min(3, len(o.vars)))
        seen["thumbs"] = len([k for k in o._imgs if k != "blank"])
        for k in (0, 2, 4):
            o.vars[k].set(False)
            o._changed(k)
        seen["count"] = o.count.cget("text")
        h.button(w, "Continuer…").invoke()

    def dialog(w):
        o = seen["dlg"]
        o.size.set(dict(o.SIZES)["720p"])
        o.photo_s.set("2")
        o.nogps.set(False)
        o.update_estimate()
        seen["estimate"] = o.estimate.cget("text")
        h.on_modal("Photos de la vidéo", pick)
        h.button(w, "Choisir les photos…").invoke()
    h.on_modal("Vidéo", dialog)
    g.make_video()
    h.wait(5, lambda: app._video_task is not None)
    h.check("A2 fabrication lancée en arrière-plan", app._video_task is not None or os.path.isfile(dest))
    h.wait(240, lambda: app._video_task is None)
    h.wait(1.0)
    h.check("A3 page « Photos de la vidéo » : photos et vignettes",
            seen.get("n_pick", 0) >= 5 and seen.get("thumbs", 0) >= 3, (seen.get("n_pick"), seen.get("thumbs")))
    n_pick = seen.get("n_pick", 0)
    h.check("A4 compteur après 3 cases décochées", seen.get("count", "").startswith(f"{n_pick - 3} sur"),
            seen.get("count"))
    h.check("A5 vidéo créée, pas de fichier partiel", os.path.isfile(dest) and not os.path.exists(dest + ".partiel"))
    h.check("A6 bilan « Vidéo créée » affiché", "done" in seen and seen["done"].win.winfo_exists())
    for w in h.toplevels("Vidéo"):
        w.destroy()
    st = probe(dest) if os.path.isfile(dest) else []
    v = next((s for s in st if s.get("codec_type") == "video"), {})
    h.check("A7 MP4 lu par ffprobe : H.264 1280 × 720", (v.get("codec_name"), v.get("width"), v.get("height")) ==
            ("h264", 1280, 720), st)
    plan = ip.videolib.make_plan(seen["dlg"].days(), app.settings.video_opts, "x", exclude=seen["dlg"].excluded)
    h.check("A8 photos décochées absentes : nombre d'images = plan", int(v.get("nb_frames", -1)) == plan.frames
            and plan.photos == n_pick - 3, (v.get("nb_frames"), plan.frames, plan.photos))
    h.check("A9 réglages et dossier mémorisés", app.settings.video_opts.get("size") == "720p"
            and app.settings.video_dir == h.dest, app.settings.video_opts)

    # -- B. arrêt -----------------------------------------------------------------------------------------
    dest2 = os.path.join(h.dest, "arret.mp4")
    ip.filedialog.asksaveasfilename = lambda **kw: dest2
    h.on_modal("Vidéo", lambda w: (h.on_modal("Photos de la vidéo", lambda w2: h.button(w2, "Continuer…").invoke()),
                                    h.button(w, "Choisir les photos…").invoke()))
    g.make_video()
    h.wait(10, lambda: app._video_task is not None and app._video_task.done > 10)
    if app._video_task is not None:
        app._video_task.request_cancel()
    h.wait(30, lambda: app._video_task is None)
    h.wait(0.5)
    h.check("B1 arrêt : aucun fichier laissé", not os.path.exists(dest2) and not os.path.exists(dest2 + ".partiel"),
            os.listdir(h.dest))

    # -- C. carnet ----------------------------------------------------------------------------------------
    photos = [p for p in app.photos.page(ip.View("all"), 0, 200) if not p.is_video][:12]
    items = sorted(app.voyage_items(photos), key=lambda it: it["ts"] or 0)[::-1]      # ordre non chronologique
    vid = app.projets.create("Carnet vidéo", items)
    rows = app.projets.photos(vid)
    iso = app.projets.days(vid)[0]["iso"]
    app.projets.set_day(vid, iso, "Le grand départ", "Partis tôt le matin, nous avons longé la côte.")
    app.projets.set_caption(vid, rows[1]["scope"], rows[1]["key"], "Légende du carnet")
    app.projets.set_excluded(vid, rows[2]["scope"], rows[2]["key"], True)
    app.projets.con.commit()
    order = [(r["scope"], r["key"]) for r in app.projets.photos(vid, include_excluded=False)]
    app.open_voyages()
    h.wait(3, lambda: getattr(app, "_voyage_win", None) is not None)
    vw = app._voyage_win
    vw.refresh_list(select=vid)
    h.wait(0.5)
    dest3 = os.path.join(h.dest, "carnet.mp4")
    ip.filedialog.asksaveasfilename = lambda **kw: dest3

    def pick3(w):
        seen["order3"] = [(it["scope"], it["key"]) for it in seen["pick"].items]
        h.button(w, "Continuer…").invoke()

    def dialog3(w):
        o = seen["dlg"]
        seen["heading3"] = o.carnet
        o.mode.set("diaporama")
        o.update_estimate()
        h.on_modal("Photos de la vidéo", pick3)
        h.button(w, "Choisir les photos…").invoke()
    h.on_modal("Vidéo", dialog3)
    vw.export_video()
    h.wait(5, lambda: app._video_task is not None)
    h.wait(240, lambda: app._video_task is None)
    h.wait(1.0)
    for w in h.toplevels("Vidéo"):
        w.destroy()
    h.check("C1 vidéo du carnet créée", os.path.isfile(dest3) and seen.get("heading3") is True)
    h.check("C2 ordre du carnet gardé, photo écartée absente", seen.get("order3") == order,
            (seen.get("order3"), order))
    p3 = ip.videolib.make_plan(seen["dlg"].days(), app.settings.video_opts, "Carnet vidéo")
    dts = [s for s in p3.segments if s.kind == "daytitle" and s.data.get("title") == "Le grand départ"]
    caps = [s for s in p3.segments if s.kind == "photo" and "Légende du carnet" in s.data["line2"]]
    h.check("C3 titre et texte du jour, légende du carnet", len(dts) == 1 and dts[0].dur > ip.videolib.DAYTITLE_S
            and len(caps) == 1)
    vw.win.destroy()

    # -- D. thème clair -------------------------------------------------------------------------------------
    app.set_theme("light")
    h.wait(0.5)

    def light(w):
        bg = w.cget("bg")
        seen["light_bg"] = bg
        seen["light_h"] = w.winfo_height()
        w.destroy()
    h.on_modal("Vidéo", light)
    g.make_video()
    h.wait(1.0)
    h.check("D1 dialogue en thème clair (fond clair), tient dans 768 px",
            seen.get("light_bg", "").lower() in (ip.COLORS["panel"].lower(),) and 0 < seen.get("light_h", 0) <= 740,
            (seen.get("light_bg"), ip.COLORS["panel"], seen.get("light_h")))
    app.set_theme("dark")
    h.wait(0.3)
    g.win.destroy()

    # -- E. visionneuse ------------------------------------------------------------------------------------
    app.open_viewer(0)
    h.wait(5, lambda: app.viewer is not None and app.viewer.pil is not None)
    vv = app.viewer
    h.wait(0.8)
    h.check("E1 bouton du niveau : « Ajusté »", vv.zoom_btn.cget("text") == "Ajusté", vv.zoom_btn.cget("text"))
    for _ in range(3):
        vv.zoom_by(1.5)
    h.wait(0.8)
    h.check("E2 zoom : pourcentage et vue d'ensemble", vv.zoom_btn.cget("text").endswith("%")
            and bool(vv.canvas.find_withtag("overview")), vv.zoom_btn.cget("text"))
    vv.zoom_cycle()
    h.wait(0.3)
    h.check("E3 retour à « Ajusté », vue d'ensemble retirée", vv.zoom_btn.cget("text") == "Ajusté"
            and not vv.canvas.find_withtag("overview"))
    vv.close()

    h.stop()
    h.check("LECTURE SEULE : bibliothèque et dossier strictement inchangés", diff(before, snapshot(*sources)) == [],
            diff(before, snapshot(*sources))[:5])
    h.check("aucune erreur Tk", not h.errors, h.errors[:3])


class VideoGuiTest(unittest.TestCase):
    @unittest.skipUnless(display_available() and HAS_FFMPEG, "aucun affichage, ou ffmpeg absent")
    def test_export_video(self):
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
            for r in h.results:
                print(("OK    " if r[1] else "ÉCHEC ") + r[0] + ("" if r[1] else f" — {r[2]}"))
            print(f"\nRÉSULTAT : {ok}/{n} vérifications réussies")
            h.cleanup()
        self.assertEqual(ok, n, [r for r in h.results if not r[1]])


if __name__ == "__main__":
    unittest.main()
