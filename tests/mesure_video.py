"""Mesures de l'export vidéo (4.1, cahier des charges § 10) : composition d'une image 1080p, vidéo d'environ
3 min en 1080p25, mémoire. Photos générées de 12 Mpx (4000 × 3000), jamais de photos réelles ; tuiles unies dans
un faux cache. Linux (module resource).
Lancement : python3 tests/mesure_video.py [fichier.json]"""
import datetime as dt, json, os, resource, statistics, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests")); sys.path.insert(0, ROOT)
from helpers import write_jpeg  # noqa
from iphotorlib import video, cartefixe, tiles
from PIL import Image

tmp = tempfile.mkdtemp(prefix="iphotor-mesure-")
SPOTS = [(45.8992 + 0.01 * k, 6.1294 + 0.012 * k) for k in range(12)]
items = []
N = 60
t0 = time.time()
for i in range(N):
    stop = i // 5
    when = dt.datetime(2010, 7, 3 + stop // 4, 9 + 2 * (stop % 4), 3 * (i % 5))
    p = write_jpeg(os.path.join(tmp, "src", f"IMG_{i:03d}.jpg"), seed=i, size=(4000, 3000), when=when)
    items.append({"scope": "f", "key": str(i), "path": p, "filename": os.path.basename(p), "label": os.path.basename(p),
                  "ts": when.timestamp(), "lat": SPOTS[stop][0], "lon": SPOTS[stop][1], "caption": ""})
print(f"photos générées : {N} × 12 Mpx en {time.time() - t0:.0f} s, {os.path.getsize(items[0]['path']) // 1024} Ko chacune")
plan = video.make_plan(video.build_days(items), {"size": "1080p", "fps": 25, "photo_s": 3.0, "fade_s": 0.6}, "Mesure")
# faux cache de tuiles couvrant toutes les cartes
tile_dir = os.path.join(tmp, "tuiles")
size = plan.size
big = (int(size[0] * video.MAP_K), int(size[1] * video.MAP_K))
views = [(pts, big, size[0] / 1280 * video.MAP_K) for _i, pts in plan.map_days()]
views.append(([p for _i, ps in plan.map_days() for p in ps], size, size[0] / 1280))
for pts, sz, sc in views:
    z, x0, y0 = cartefixe.view(pts, sz, sc)
    for _x, _y, path in cartefixe._tiles(tile_dir, z, x0, y0, sz[0], sz[1]):
        if not os.path.isfile(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            Image.new("RGB", (256, 256), (170, 200, 170)).save(path)
print(f"plan : {plan.duration:.1f} s, {plan.frames} images, {plan.photos} photos, {len(plan.segments)} séquences")

# 1. composition seule (sans ffmpeg) : toutes les images d'une minute de vidéo
rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
rnd = video.Renderer(plan, tile_dir)
times = []
si = 0
n = min(plan.frames, 1500)
for f in range(n):
    t = f / plan.fps
    nsi = rnd.index_at(t, si)
    if nsi != si:
        si = nsi
        rnd.release_before(si - 1)
    rnd.prefetch(si)
    a = time.perf_counter()
    img = rnd.frame(t, si)
    img.tobytes()
    times.append(time.perf_counter() - a)
rnd.close()
comp = {"images": n, "moyenne_ms": round(statistics.mean(times) * 1000, 1),
        "mediane_ms": round(statistics.median(times) * 1000, 1),
        "p95_ms": round(sorted(times)[int(len(times) * 0.95)] * 1000, 1), "max_ms": round(max(times) * 1000, 1)}
print("composition :", comp)

# 2. vidéo complète 1080p25
a = time.monotonic()
r = video.render_video(plan, os.path.join(tmp, "mesure.mp4"), tile_dir=tile_dir)
el = time.monotonic() - a
rss1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
child = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
res = {"duree_video_s": round(r["duration"], 1), "images": r["frames"], "fabrication_s": round(el, 1),
       "rapport": round(el / r["duration"], 2), "taille_mo": round(r["bytes"] / 1e6, 1),
       "memoire_python_pic_mo": round(rss1 / 1024, 0), "memoire_python_avant_mo": round(rss0 / 1024, 0),
       "memoire_ffmpeg_pic_mo": round(child / 1024, 0), "tuiles": r["tiles"], "absentes": r["missing"],
       "cpu": os.cpu_count()}
print("vidéo :", res)
if len(sys.argv) > 1:
    with open(sys.argv[1], "w") as fh:
        json.dump({"composition": comp, "video": res}, fh, indent=1)
import shutil; shutil.rmtree(tmp, ignore_errors=True)
