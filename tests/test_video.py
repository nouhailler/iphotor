"""Tests sans interface de l'export vidéo (4.1.0, étape 5) : plan et durées, composition des images, fichier MP4
lu par ffprobe, arrêt sans fichier partiel, refus d'écrire dans une source, absence d'ffmpeg, aucune connexion
réseau, lecture seule des photos. 4.1.1 : nombre de photos annoncé, parcours final, texte de présentation, tuile
absente remplacée par une tuile agrandie, mini-carte d'un point.
python3 -m unittest discover -s tests -p test_video.py"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import socket
import stat
import subprocess
import tempfile
import threading
import unittest
from unittest import mock

from helpers import diff, snapshot, write_jpeg  # noqa: F401  (helpers place iphotorlib dans le chemin)

from iphotorlib import cartefixe, tiles, video, wikipedia
from iphotorlib import export as mexport
from PIL import Image

HAS_FFMPEG = video.find_ffmpeg() is not None and shutil.which("ffprobe") is not None
# Annecy, puis Genève : deux journées, deux arrêts chacune
SPOTS = [(45.8992, 6.1294), (45.9030, 6.1400), (46.2044, 6.1432), (46.2100, 6.1500)]


def probe(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,nb_frames,duration:format=duration",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="iphotor-video-")
        self.src = os.path.join(self.tmp, "sources")
        self.out = os.path.join(self.tmp, "sortie")
        os.makedirs(self.out)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def items(self, n: int = 8, gps: bool = True) -> list:
        """n photos sur deux journées (juillet 2010), deux arrêts par journée ; fichiers JPEG réels."""
        out = []
        for i in range(n):
            stop = (i * 4) // n                              # arrêt : même lieu, photos à 5 min d'écart
            when = dt.datetime(2010, 7, 3 + stop // 2, 9 + 3 * (stop % 2), 5 * (i % 4))
            lat, lon = SPOTS[stop] if gps else (None, None)
            path = write_jpeg(os.path.join(self.src, f"IMG_{i:03d}.jpg"), seed=i, size=(640, 420), when=when)
            out.append({"scope": "fichiers", "key": f"k{i}", "path": path, "filename": os.path.basename(path),
                        "label": os.path.basename(path), "ts": when.timestamp(), "lat": lat, "lon": lon,
                        "caption": ""})
        return out

    def plan(self, items=None, texts=None, exclude=None, **opts):
        wiki = opts.pop("wiki", None)
        o = {"size": "720p", "photo_s": 2.0, "fade_s": 0.4, "kenburns": False}
        o.update(opts)
        return video.make_plan(video.build_days(items if items is not None else self.items(), texts), o, "Essai",
                               exclude=exclude, wiki=wiki)

    def fill_tiles(self, plan) -> int:
        """Écrit des tuiles unies (vert pâle) dans un faux cache, pour toutes les cartes du plan."""
        tile_dir = os.path.join(self.tmp, "tuiles")
        size = plan.size
        big = (int(size[0] * video.MAP_K), int(size[1] * video.MAP_K))
        views = [(pts, big, size[0] / 1280 * video.MAP_K) for _i, pts in plan.map_days()]
        views.append(([p for _i, p in plan.map_days() for p in p], size, size[0] / 1280))
        n = 0
        for pts, sz, scale in views:
            z, x0, y0 = cartefixe.view(pts, sz, scale)
            for _x, _y, path in cartefixe._tiles(tile_dir, z, x0, y0, sz[0], sz[1]):
                if not os.path.isfile(path):
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    Image.new("RGB", (tiles.TILE_SIZE, tiles.TILE_SIZE), (150, 200, 150)).save(path)
                    n += 1
        return n


class Plan(TmpCase):
    def test_sequencement(self):
        p = self.plan()
        kinds = [s.kind for s in p.segments]
        self.assertEqual(kinds[0], "title")
        self.assertEqual(kinds[1], "overview")
        self.assertEqual(kinds[-1], "end")
        self.assertEqual(kinds.count("daytitle"), 2)
        self.assertEqual(kinds.count("photo"), 8)
        self.assertEqual(kinds.count("daymap"), 2)          # une carte du jour par journée
        self.assertEqual(kinds.count("leg"), 2)             # puis un trajet par arrêt suivant
        # chaque journée : intertitre, carte, photos du 1er arrêt, trajet, photos du 2e arrêt
        d0 = kinds.index("daytitle")
        self.assertEqual(kinds[d0:d0 + 8], ["daytitle", "daymap", "photo", "photo", "leg", "photo", "photo",
                                            "daytitle"])
        # photos dans l'ordre chronologique de l'itinéraire
        ts = [it["ts"] for it in p.photo_items()]
        self.assertEqual(ts, sorted(ts))

    def test_tuiles_requises_couvrent_toutes_les_cartes(self):
        items = self.items()
        p = self.plan(items)
        keys = video.required_tiles(p)
        self.assertTrue(keys)
        self.assertEqual(len(keys), len(set(keys)))
        tile_dir = os.path.join(self.tmp, "tuiles-requises")
        for z, x, y in keys:
            path = tiles.tile_path(tile_dir, z, x, y)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            Image.new("RGB", (tiles.TILE_SIZE, tiles.TILE_SIZE), (150, 200, 150)).save(path)
        self.assertEqual(video.coverage(p, tile_dir)[1], 0)
        self.assertEqual(video.required_tiles(self.plan(items, mode="diaporama")), [])

    def test_tuiles_a_telecharger_reutilise_upscale(self):
        p = self.plan(self.items())
        key = video.required_tiles(p)[0]
        tile_dir = os.path.join(self.tmp, "tuiles-legeres")
        self.assertIn(key, video.tiles_to_download(p, tile_dir))
        z, x, y = key
        ancestor = (z - 1, x >> 1, y >> 1)
        path = tiles.tile_path(tile_dir, *ancestor)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"\x89PNG....")
        self.assertNotIn(key, video.tiles_to_download(p, tile_dir))
        path = tiles.tile_path(tile_dir, *key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"\x89PNG....")
        self.assertNotIn(key, video.tiles_to_download(p, tile_dir))

    def test_zoom_maximal_des_cartes(self):
        items = self.items(4)
        for value, limit in ((0, 16), (15, 15), (16, 16), (17, 17)):
            plan = self.plan(items, map_zoom=value)
            zooms = [s.data["zoom"] for s in plan.segments
                     if s.kind in ("overview", "daymap", "leg", "route")]
            self.assertTrue(zooms)
            self.assertLessEqual(max(zooms), limit)
        pts = [(45.9, 6.13), (45.9001, 6.1301)]
        self.assertEqual(cartefixe.view(pts, (1280, 720))[0], 16)
        self.assertEqual(cartefixe.view(pts, (1280, 720), max_zoom=15)[0], 15)
        self.assertEqual(cartefixe.view(pts, (1280, 720), max_zoom=17)[0], 17)
        self.assertEqual(video.normalize({"map_zoom": 99})["map_zoom"], 0)
        self.assertEqual(video.normalize({"map_zoom": "17"})["map_zoom"], 17)

    def test_durees(self):
        p = self.plan(fade_s=0.5)
        expected = sum(s.dur for s in p.segments) - sum(s.fade for s in p.segments[1:])
        self.assertAlmostEqual(p.duration, expected, places=6)
        self.assertEqual(p.frames, round(p.duration * p.fps))
        for a, b in zip(p.segments, p.segments[1:]):
            self.assertAlmostEqual(b.start, a.start + a.dur - b.fade, places=6)
        self.assertFalse(p.long)

    def test_diaporama_seul(self):
        p = self.plan(mode="diaporama")
        kinds = {s.kind for s in p.segments}
        self.assertFalse(kinds & {"overview", "daymap", "leg"})
        self.assertEqual(p.photos, 8)
        self.assertEqual(video.coverage(p, os.path.join(self.tmp, "rien")), (0, 0))

    def test_photos_sans_coordonnees(self):
        p = self.plan(items=self.items(4, gps=False))
        kinds = [s.kind for s in p.segments]
        self.assertNotIn("daymap", kinds)
        self.assertEqual(kinds.count("photo"), 4)

    def test_au_plus_n_par_arret_et_exclusion(self):
        items = self.items(8)
        p = self.plan(items, max_per_stop=1)
        self.assertEqual(p.photos, 4)                       # 4 arrêts, une photo chacun
        kept = p.photo_items()
        # écarter une photo retenue ne fait pas entrer sa voisine
        p2 = self.plan(items, max_per_stop=1, exclude={video.item_id(kept[0])})
        self.assertEqual(p2.photos, 3)
        self.assertNotIn(video.item_id(kept[0]), {video.item_id(it) for it in p2.photo_items()})
        # tout écarter : erreur claire
        with self.assertRaises(ValueError):
            self.plan(items, exclude={video.item_id(it) for it in items})

    def test_ordre_et_textes_du_carnet(self):
        items = self.items(8)
        day = items[:4][::-1] + items[4:]                   # ordre choisi dans le carnet (inversé le 1er jour)
        iso = video.build_days(items)[0]["iso"]
        texts = {iso: ("Le grand départ", " ".join(["mot"] * 20))}
        p = self.plan(day, texts=texts)
        self.assertEqual([it["key"] for it in p.photo_items()][:4], [it["key"] for it in day[:4]])
        dt0 = next(s for s in p.segments if s.kind == "daytitle")
        dt1 = [s for s in p.segments if s.kind == "daytitle"][1]
        self.assertEqual(dt0.data["title"], "Le grand départ")
        self.assertAlmostEqual(dt0.dur, video.DAYTITLE_S + 20 * video.TEXT_S_PER_WORD)
        self.assertEqual(dt1.dur, video.DAYTITLE_S)
        long_text = {iso: ("", " ".join(["mot"] * 500))}
        self.assertAlmostEqual(next(s for s in self.plan(day, texts=long_text).segments
                                    if s.kind == "daytitle").dur, video.DAYTITLE_S + video.TEXT_MAX_S)

    def test_legende_dans_le_bandeau(self):
        items = self.items(2)
        items[1]["caption"] = "Légende du carnet"
        p = self.plan(items)
        lines = [s.data["line2"] for s in p.segments if s.kind == "photo"]
        self.assertEqual(lines[1], "Légende du carnet")
        self.assertTrue(all(s.data["line1"].endswith(dt.datetime.fromtimestamp(it["ts"]).strftime("%H:%M"))
                            for s, it in zip([s for s in p.segments if s.kind == "photo"], items)))

    def test_aucune_photo(self):
        with self.assertRaises(ValueError):
            video.make_plan([], {}, "Vide")

    def test_titre_annonce_les_photos_retenues(self):
        items = self.items()
        p = self.plan(items, exclude={video.item_id(it) for it in items[:5]})   # restent 3 photos, le 4 juillet
        title = p.segments[0].data
        self.assertEqual(p.photos, 3)
        self.assertTrue(title["stats"].startswith("1 jour · 3 photos"), title["stats"])
        self.assertEqual(title["period"], "le 4 juillet 2010")
        self.assertIn(video.item_id(title["cover"]), {video.item_id(it) for it in items[5:]})  # fond : une photo retenue
        self.assertTrue(self.plan(items).segments[0].data["stats"].startswith("2 jours · 8 photos"))

    def test_parcours_complet_a_la_fin(self):
        p = self.plan()
        kinds = [s.kind for s in p.segments]
        self.assertEqual(kinds[-2:], ["route", "end"])
        self.assertEqual(p.segments[-2].data["days"], p.segments[1].data["days"])  # tout le voyage
        self.assertEqual(p.segments[-2].dur, video.ROUTE_S)
        self.assertNotIn("route", [s.kind for s in self.plan(mode="diaporama").segments])

    def test_texte_de_presentation_du_carnet(self):
        intro = "Trois jours entre Annecy et Genève, à pied et en bateau."
        p = video.make_plan(video.build_days(self.items()), {"size": "720p"}, "Carnet", intro=intro)
        self.assertEqual(p.segments[0].data["intro"], intro)
        self.assertAlmostEqual(p.segments[0].dur, video.TITLE_S + len(intro.split()) * video.TEXT_S_PER_WORD)
        long = video.make_plan(video.build_days(self.items()), {"size": "720p"}, "Carnet", intro="mot " * 200)
        self.assertAlmostEqual(long.segments[0].dur, video.TITLE_S + video.TEXT_MAX_S)
        self.assertEqual(self.plan().segments[0].dur, video.TITLE_S)              # sans texte : inchangé

    def test_contexte_wikipedia_sur_le_titre(self):
        context = ("Vieste est une commune de la province de Foggia dans les Pouilles en Italie. "
                   "La ville est bâtie sur un éperon rocheux qui s'avance dans la mer.")
        wiki = {"query": "Vieste", "title": "Vieste", "text": context,
                "url": "https://fr.wikipedia.org/wiki/Vieste"}
        p = video.make_plan(video.build_days(self.items(2)), {"size": "720p", "mode": "diaporama"},
                            "Vieste, 20 mars 2012", wiki=wiki)
        data = p.segments[0].data
        self.assertEqual(data["context"], context)
        self.assertEqual(data["context_title"], "Vieste")
        self.assertEqual(data["context_url"], wiki["url"])
        self.assertAlmostEqual(p.segments[0].dur,
                               video.TITLE_S + min(video.TEXT_MAX_S,
                                                   len(context.split()) * video.TEXT_S_PER_WORD))

    def test_encodeur_limite_a_8_fils(self):
        cmd = video._ffmpeg_cmd("ffmpeg", self.plan(self.items(1), mode="diaporama"), "x.mp4")
        i = cmd.index("-threads")
        self.assertLessEqual(int(cmd[i + 1]), video.ENCODER_THREADS)
        self.assertGreater(i, cmd.index("libx264"))                 # option de l'encodeur, pas de l'entrée

    def test_reglages_bornes(self):
        o = video.normalize({"photo_s": 99, "fade_s": -1, "fps": 60, "size": "4k", "mode": "x", "inconnu": 1})
        self.assertEqual((o["photo_s"], o["fade_s"], o["fps"], o["size"], o["mode"]), (8.0, 0.0, 25, "1080p", "carte"))
        self.assertNotIn("inconnu", o)


class WikipediaTests(TmpCase):
    def test_extrait_et_cache(self):
        extract = ("Vieste est une commune des Pouilles.\n\n== Géographie ==\n\n"
                   "La ville est bâtie sur un éperon rocheux.\n\n== Histoire ==\n\nUn troisième paragraphe.")
        text = wikipedia.excerpt(extract)
        self.assertIn("Vieste est", text)
        self.assertIn("éperon rocheux", text)
        self.assertNotIn("==", text)
        self.assertNotIn("troisième", text)
        self.assertLessEqual(len(wikipedia.excerpt("mot " * 200)), wikipedia.MAX_CONTEXT_CHARS)
        result = {"query": "Vieste", "title": "Vieste", "text": text,
                  "url": "https://fr.wikipedia.org/wiki/Vieste"}
        wikipedia.save(self.tmp, "Vieste", result)
        self.assertEqual(wikipedia.load(self.tmp, "  vIeste  "), result)

    def test_fetch_analyse_la_reponse_api(self):
        payload = json.dumps({"query": {"pages": [{
            "pageid": 859818, "title": "Vieste",
            "extract": "Vieste est une commune des Pouilles.\n\n== Géographie ==\n\n"
                       "La ville est bâtie sur un éperon rocheux.",
            "fullurl": "https://fr.wikipedia.org/wiki/Vieste",
        }]}}).encode("utf-8")

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _n=-1):
                return payload

        with mock.patch.object(wikipedia.urllib.request, "urlopen", return_value=Response()) as urlopen:
            result = wikipedia.fetch("Vieste", "iphotor-test")
        self.assertEqual(result["title"], "Vieste")
        self.assertIn("éperon rocheux", result["text"])
        self.assertEqual(result["url"], "https://fr.wikipedia.org/wiki/Vieste")
        request = urlopen.call_args.args[0]
        self.assertIn("titles=Vieste", request.full_url)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], wikipedia.TIMEOUT)
        self.assertEqual(request.get_header("User-agent"), "iphotor-test")

    def test_fetch_signale_un_article_introuvable(self):
        payload = json.dumps({"query": {"pages": [{"title": "Inconnu", "missing": True}]}}).encode("utf-8")

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _n=-1):
                return payload

        with mock.patch.object(wikipedia.urllib.request, "urlopen", return_value=Response()):
            with self.assertRaises(wikipedia.WikipediaError):
                wikipedia.fetch("Inconnu", "iphotor-test")


class Composition(TmpCase):
    def test_titre_avec_contexte_wikipedia(self):
        context = ("Vieste est une commune de la province de Foggia dans les Pouilles en Italie. "
                   "La ville est bâtie sur un éperon rocheux qui s'avance dans la mer.")
        wiki = {"query": "Vieste", "title": "Vieste", "text": context,
                "url": "https://fr.wikipedia.org/wiki/Vieste"}
        p = video.make_plan(video.build_days(self.items(2)), {"size": "720p", "mode": "diaporama"},
                            "Vieste, 20 mars 2012", wiki=wiki)
        r = video.Renderer(p)
        seen = []
        original = r._center

        def center(draw, y, text, f, fill):
            seen.append((y, text))
            return original(draw, y, text, f, fill)

        r._center = center
        try:
            img = r._prepare(0)["static"]
        finally:
            r.close()
        self.assertEqual(img.size, (1280, 720))
        self.assertTrue(any("Vieste est" in text for _y, text in seen))
        self.assertTrue(any("Source : Wikipédia" in text and wiki["url"] in text for _y, text in seen))
        self.assertFalse(any(text == p.segments[0].data["period"] for _y, text in seen))
        # Le bloc reste verticalement ordonné, sans revenir sur le titre.
        self.assertEqual([y for y, _text in seen], sorted(y for y, _text in seen))

    def test_vignette_parcours_et_repére_photo(self):
        p = self.plan(self.items(4))
        self.fill_tiles(p)
        r = video.Renderer(p, os.path.join(self.tmp, "tuiles"))
        try:
            i = next(i for i, s in enumerate(p.segments) if s.kind == "photo")
            vignette = r._photo_vignette(p.segments[i].data)
            self.assertIsNotNone(vignette)
            self.assertLess(vignette.width, p.size[0] // 2)
            colors = {color for _n, color in (vignette.getcolors(1 << 20) or [])}
            self.assertIn((217, 83, 79, 255), colors)       # repère rouge de la photo
            frame = r.frame(p.segments[i].start + p.segments[i].dur / 2, i)
            self.assertEqual(frame.size, p.size)
        finally:
            r.close()

    def test_vignette_sans_gps(self):
        items = self.items(4)
        items[1]["lat"] = items[1]["lon"] = None
        p = self.plan(items)
        self.fill_tiles(p)
        r = video.Renderer(p, os.path.join(self.tmp, "tuiles"))
        try:
            target = next(s for s in p.segments if s.kind == "photo" and video.item_id(s.data["item"]) == video.item_id(items[1]))
            vignette = r._photo_vignette(target.data)
            self.assertIsNotNone(vignette)                 # le parcours reste visible
            colors = {color for _n, color in (vignette.getcolors(1 << 20) or [])}
            self.assertNotIn((217, 83, 79, 255), colors)   # aucun repère inventé sans GPS
        finally:
            r.close()

    def test_vignette_absente_en_diaporama(self):
        p = self.plan(self.items(2), mode="diaporama")
        self.assertTrue(all(not s.data.get("vignette") for s in p.segments if s.kind == "photo"))
        r = video.Renderer(p)
        try:
            i = next(i for i, s in enumerate(p.segments) if s.kind == "photo")
            self.assertEqual(r.frame(p.segments[i].start, i).size, p.size)
        finally:
            r.close()

    def test_taille_et_bandeau(self):
        items = self.items(2)
        with_b = self.plan(items, banner=True)
        without = self.plan(items, banner=False)
        seg = next(i for i, s in enumerate(with_b.segments) if s.kind == "photo")
        t = with_b.segments[seg].start + with_b.segments[seg].dur / 2
        r1, r2 = video.Renderer(with_b), video.Renderer(without)
        try:
            a, b = r1.frame(t, seg), r2.frame(t, seg)
        finally:
            r1.close()
            r2.close()
        self.assertEqual(a.size, (1280, 720))
        self.assertEqual(b.size, (1280, 720))
        box = (0, int(720 * 0.86), 1280, 720)
        self.assertNotEqual(a.crop(box).tobytes(), b.crop(box).tobytes())        # bandeau en bas
        self.assertEqual(a.crop((0, 0, 1280, 300)).tobytes(), b.crop((0, 0, 1280, 300)).tobytes())

    def test_attribution_des_qu_une_tuile_sert(self):
        p = self.plan(self.items(4))
        dm = next(i for i, s in enumerate(p.segments) if s.kind == "daymap")
        t = p.segments[dm].start + p.segments[dm].dur / 2
        end = len(p.segments) - 1
        te = p.segments[end].start + p.segments[end].dur / 2
        empty = video.Renderer(p, os.path.join(self.tmp, "cache-vide"))
        try:
            f0 = empty.frame(t, dm)
            e0 = empty.frame(te, end)
            self.assertEqual(empty.tiles_used, 0)
        finally:
            empty.close()
        self.assertGreater(self.fill_tiles(p), 0)
        full = video.Renderer(p, os.path.join(self.tmp, "tuiles"))
        try:
            f1 = full.frame(t, dm)
            e1 = full.frame(te, end)
            self.assertGreater(full.tiles_used, 0)
        finally:
            full.close()
        corner = (1280 - 12, 720 - 6)
        self.assertGreater(sum(f1.getpixel(corner)), 690)          # cartouche clair de l'attribution
        self.assertNotEqual(f0.getpixel(corner), f1.getpixel(corner))
        self.assertNotEqual(e0.tobytes(), e1.tobytes())            # image de fin : ligne d'attribution ajoutée

    def test_parcours_final_sans_points_d_arret(self):
        p = self.plan()
        r = video.Renderer(p, "")
        try:
            ov = r.segment_frame(1, video.OVERVIEW_S)         # vue d'ensemble achevée : points des journées (bord blanc)
            route = r.segment_frame(len(p.segments) - 2, 1.0)
        finally:
            r.close()
        white = (255, 255, 255)
        self.assertGreater(ov.getcolors(1 << 20).__len__(), 1)
        self.assertIn(white, {c for _n, c in ov.getcolors(1 << 20)})
        self.assertNotIn(white, {c for _n, c in route.getcolors(1 << 20)})   # tracé seul
        self.assertIn(cartefixe.DAY_COLORS[0], ["#%02X%02X%02X" % c for _n, c in route.getcolors(1 << 20)])

    def test_tuile_absente_remplacee_par_une_tuile_agrandie(self):
        p = self.plan()
        pts = p.map_days()[0][1]
        big = (int(1280 * video.MAP_K), int(720 * video.MAP_K))
        z, x0, y0 = cartefixe.view(pts, big, video.MAP_K)
        tile_dir = os.path.join(self.tmp, "tuiles")
        z2, x2, y2 = cartefixe.view(pts, big, video.MAP_K, z - 2)   # le cache n'a que le niveau z − 2
        for _x, _y, path in cartefixe._tiles(tile_dir, z - 2, x2, y2, *big):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            Image.new("RGB", (tiles.TILE_SIZE, tiles.TILE_SIZE), (150, 200, 150)).save(path)
        plain = cartefixe.render([pts], tile_dir, big, scale=video.MAP_K, route=False)
        self.assertEqual(plain["tiles"], 0)
        up = cartefixe.render([pts], tile_dir, big, scale=video.MAP_K, route=False, upscale=True)
        self.assertEqual(up["zoom"], z)                            # le zoom détaillé est gardé
        self.assertEqual(up["missing"], 0)
        self.assertEqual(up["upscaled"], up["tiles"])
        self.assertEqual(cartefixe.coverage([pts], tile_dir, big, video.MAP_K, upscale=True)[1], 0)
        self.assertEqual(up["image"].getpixel((big[0] // 2, big[1] // 2))[:3] != cartefixe.BG, True)

    def test_mini_carte_d_un_point(self):
        lat, lon = SPOTS[0]
        tile_dir = os.path.join(self.tmp, "tuiles")
        empty = cartefixe.point_map(lat, lon, tile_dir, (320, 200))
        self.assertEqual((empty["tiles"], empty["image"].size), (0, (320, 200)))
        for z in (13, 7):                                          # niveau local (agrandi en 16) et encart régional
            x, y = tiles.to_world(lat, lon, z)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    path = os.path.join(tile_dir, str(z), str(int(x // 256) + dx), f"{int(y // 256) + dy}.png")
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    Image.new("RGB", (256, 256), (150, 200, 150)).save(path)
        m = cartefixe.point_map(lat, lon, tile_dir, (320, 200))
        self.assertEqual(m["zoom"], 16)
        self.assertGreater(m["tiles"], 0)
        self.assertEqual(m["image"].getpixel((160, 100))[:3], (54, 114, 207))   # repère au centre

    def test_photo_illisible(self):
        items = self.items(2)
        bad = os.path.join(self.src, "abime.jpg")
        with open(bad, "wb") as fh:
            fh.write(b"pas une image")
        items.append(dict(items[1], key="kbad", path=bad, filename="abime.jpg", label="abime.jpg",
                          ts=items[1]["ts"] + 60))
        p = self.plan(items)
        seg = [i for i, s in enumerate(p.segments) if s.kind == "photo"][-1]
        r = video.Renderer(p)
        try:
            img = r.frame(p.segments[seg].start + p.segments[seg].dur / 2, seg)
        finally:
            r.close()
        self.assertEqual(img.size, (1280, 720))
        self.assertEqual(r.unreadable, ["abime.jpg"])


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg ou ffprobe absent")
class Fabrication(TmpCase):
    def test_mp4_valide_et_duree(self):
        items = self.items(4)
        p = self.plan(items)
        self.fill_tiles(p)
        before = snapshot(self.src)
        dest = os.path.join(self.out, "voyage.mp4")
        seen = []
        r = video.render_video(p, dest, tile_dir=os.path.join(self.tmp, "tuiles"),
                               progress=lambda d, t, lab: seen.append((d, t, lab)))
        info = probe(dest)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        self.assertEqual((v["codec_name"], v["width"], v["height"]), ("h264", 1280, 720))
        self.assertEqual(int(v["nb_frames"]), p.frames)
        self.assertAlmostEqual(float(info["format"]["duration"]), p.duration, delta=1.5 / p.fps)
        self.assertEqual(len(info["streams"]), 1)                   # sans musique : pas de piste audio
        self.assertEqual((r["frames"], r["photos"], r["path"]), (p.frames, 4, dest))
        self.assertGreater(r["tiles"], 0)
        self.assertEqual(seen[-1][:2], (p.frames, p.frames))
        self.assertTrue(any("Jour 1" in lab for _d, _t, lab in seen))
        self.assertFalse(os.path.exists(dest + ".partiel"))
        self.assertEqual(sorted(os.listdir(self.out)), ["voyage.mp4"])
        self.assertEqual(diff(before, snapshot(self.src)), [])     # photos seulement lues

    def test_musique_repetee(self):
        music = os.path.join(self.tmp, "son.wav")
        subprocess.run([video.find_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                        music], check=True)
        p = self.plan(self.items(3), mode="diaporama", music=music)
        dest = os.path.join(self.out, "musique.mp4")
        video.render_video(p, dest)
        a = next(s for s in probe(dest)["streams"] if s["codec_type"] == "audio")
        self.assertEqual(a["codec_name"], "aac")
        self.assertGreater(float(a["duration"]), p.duration - 0.5)       # 3 s de son répétées sur toute la vidéo

    def test_arret_sans_fichier_partiel(self):
        p = self.plan(self.items(4), mode="diaporama")
        dest = os.path.join(self.out, "arret.mp4")
        stop = threading.Event()
        before = snapshot(self.src)

        def progress(done, total, _label):
            if done > 20:
                stop.set()
        with self.assertRaises(video.Cancelled):
            video.render_video(p, dest, progress=progress, cancel=stop)
        self.assertEqual(os.listdir(self.out), [])
        self.assertEqual(diff(before, snapshot(self.src)), [])

    def test_refus_d_ecrire_dans_une_source(self):
        p = self.plan(self.items(2), mode="diaporama")
        before = snapshot(self.src)
        dest = os.path.join(self.src, "dans-la-source.mp4")
        with self.assertRaises((PermissionError, ValueError, OSError)):
            mexport.check_destination(dest, [self.src])
        with self.assertRaises((PermissionError, ValueError, OSError)):
            video.render_video(p, dest, check_dest=lambda path: mexport.check_destination(path, [self.src]))
        self.assertEqual(diff(before, snapshot(self.src)), [])

    def test_aucune_connexion_reseau(self):
        p = self.plan(self.items(4), wiki={"text": "Contexte Wikipédia relu.", "title": "Lieu",
                                           "url": "https://fr.wikipedia.org/wiki/Lieu"})
        self.fill_tiles(p)

        def refuse(*_a, **_k):
            raise AssertionError("connexion réseau pendant l'export")
        with mock.patch.object(socket.socket, "connect", refuse), \
                mock.patch.object(socket, "create_connection", refuse):
            r = video.render_video(p, os.path.join(self.out, "hors-ligne.mp4"),
                                   tile_dir=os.path.join(self.tmp, "tuiles"))
        self.assertTrue(os.path.isfile(r["path"]))

    @unittest.skipIf(os.name == "nt", "faux ffmpeg en script shell")
    def test_erreur_ffmpeg_en_clair(self):
        fake = os.path.join(self.tmp, "ffmpeg")
        with open(fake, "w") as fh:
            fh.write("#!/bin/sh\necho 'Encodeur introuvable : libx264' >&2\nexit 3\n")
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        p = self.plan(self.items(2), mode="diaporama")
        dest = os.path.join(self.out, "echec.mp4")
        with self.assertRaises(RuntimeError) as cm:
            video.render_video(p, dest, ffmpeg=fake)
        self.assertIn("code 3", str(cm.exception))
        self.assertIn("libx264", str(cm.exception))
        self.assertEqual(os.listdir(self.out), [])


class SansFfmpeg(TmpCase):
    def test_message_clair(self):
        with mock.patch.object(video.shutil, "which", return_value=None), \
                mock.patch.object(video.os, "name", "posix"):
            self.assertIsNone(video.find_ffmpeg())
            self.assertFalse(video.available())
            p = self.plan(self.items(1), mode="diaporama")
            with self.assertRaises(RuntimeError) as cm:
                video.render_video(p, os.path.join(self.out, "x.mp4"))
        self.assertIn("ffmpeg", str(cm.exception))
        self.assertIn("apt install ffmpeg", video.INSTALL_HINT_LINUX)
        self.assertIn("winget install Gyan.FFmpeg", video.INSTALL_HINT_WINDOWS)
        self.assertEqual(os.listdir(self.out), [])

    def test_emplacements_windows(self):
        env = {"ProgramFiles": r"C:\Program Files", "LOCALAPPDATA": r"C:\Users\u\AppData\Local",
               "ProgramData": r"C:\ProgramData", "USERPROFILE": r"C:\Users\u"}
        c = video._windows_candidates(env, r"D:\iphotor")
        self.assertTrue(c[0].startswith(r"D:\iphotor"))                  # à côté d'iphotor.exe d'abord
        joined = "\n".join(c)
        for part in (os.path.join("ffmpeg", "bin", "ffmpeg.exe"), os.path.join("WinGet", "Links"),
                     os.path.join("chocolatey", "bin"), os.path.join("scoop", "shims")):
            self.assertIn(part, joined)


if __name__ == "__main__":
    unittest.main()
