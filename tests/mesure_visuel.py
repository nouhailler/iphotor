"""Mesures de la recherche visuelle (V4, étape 5) : temps processeur et mémoire de l'indexation, temps de
recherche, absence de trafic réseau.

Usage :
  python3 tests/mesure_visuel.py DOSSIER [N] [signature dinov2]
  unshare -rn python3 tests/mesure_visuel.py DOSSIER …   (sans aucune interface réseau)

Chaque modèle est mesuré dans un processus à part (pic de mémoire propre). Les images sont générées
(tests/demo_visuel.py). Pendant toute la mesure, les fonctions réseau de Python (socket.connect,
getaddrinfo, create_connection…) sont remplacées par des sondes qui comptent et refusent tout appel.
DINOv2 : le modèle doit déjà être dans IPHOTOR_VISUEL_MODELES (aucun téléchargement ici).
"""

from __future__ import annotations

import json
import os
import resource
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

NET_CALLS: list = []


def guard_network() -> None:
    def refuse(name):
        def f(*a, **k):
            NET_CALLS.append(name)
            raise OSError(f"réseau interdit pendant la mesure ({name})")
        return f
    socket.socket.connect = refuse("connect")
    socket.socket.connect_ex = refuse("connect_ex")
    socket.socket.sendto = refuse("sendto")
    socket.create_connection = refuse("create_connection")
    socket.getaddrinfo = refuse("getaddrinfo")


def rss_kb() -> int:
    with open("/proc/self/status") as fh:
        for line in fh:
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    return 0


def make_images(folder: str, n: int) -> list:
    from demo_visuel import FAMILIES, draw
    os.makedirs(folder, exist_ok=True)
    paths = []
    for i in range(n):
        p = os.path.join(folder, f"img-{i:05d}.jpg")
        if not os.path.exists(p):
            draw(FAMILIES[i % len(FAMILIES)], 100 + i, (1024, 683)).save(p, "JPEG", quality=88)
        paths.append(p)
    return paths


def measure(folder: str, model: str) -> dict:
    guard_network()
    from demo_visuel import load_image
    from iphotorlib import visuel
    paths = sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".jpg"))
    idx = visuel.VisualIndex(os.path.join(folder, "..", f"mesure-{model}.sqlite3"))
    idx.clear()
    rss0 = rss_kb()
    t_load = time.time()
    emb = visuel.Embedder(model, os.environ.get("IPHOTOR_VISUEL_MODELES", ""))
    t_load = time.time() - t_load
    items = [visuel.Item(os.path.basename(p), p) for p in paths]
    c0, w0 = time.process_time(), time.time()
    stats = visuel.build(idx, items, emb.key, emb, load_image)
    cpu, wall = time.process_time() - c0, time.time() - w0
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # seconde passe : tout est réutilisé (rien n'est relu)
    w1 = time.time()
    again = visuel.build(idx, items, emb.key, emb, load_image)
    reuse = time.time() - w1
    names, vecs = idx.load(emb.key)
    q = list(idx.vector(names[0], emb.key))
    t = time.time()
    for _ in range(20):
        visuel.search(q, names, vecs, 24, model=model)
    search_ms = (time.time() - t) / 20 * 1000
    return {"model": model, "images": len(paths), "load_model_s": round(t_load, 2),
            "wall_s": round(wall, 1), "cpu_s": round(cpu, 1), "ms_per_image": round(wall / len(paths) * 1000),
            "cpu_cores_used": round(cpu / wall, 2) if wall else 0, "rss_start_mb": round(rss0 / 1024),
            "peak_rss_mb": round(peak / 1024), "second_pass_s": round(reuse, 2), "reused": again["reused"],
            "index_mb": round(os.path.getsize(idx.path) / 1e6, 2), "dim": len(q),
            "search_ms": round(search_ms, 1), "failed": stats["failed"], "network_calls": len(NET_CALLS)}


def scale(dim: int, n: int = 100_000) -> dict:
    """Recherche sur n vecteurs aléatoires : avec numpy, puis en Python pur (sans numpy)."""
    import array
    import random
    from iphotorlib import visuel
    rnd = random.Random(1)
    vecs = [array.array("f", (rnd.uniform(-1, 1) for _ in range(dim))) for _ in range(n)]
    names = [str(i) for i in range(n)]
    q = list(vecs[0])
    out = {"n": n, "dim": dim}
    np = visuel.numpy_module()
    if np is not None:
        mat = np.frombuffer(b"".join(v.tobytes() for v in vecs), dtype=np.float32).reshape(n, dim)
        t = time.time()
        visuel.search(q, names, mat, 24)
        out["numpy_ms"] = round((time.time() - t) * 1000)
        out["numpy_mb"] = round(mat.nbytes / 1e6)
    t = time.time()
    visuel.search(q, names, vecs, 24)
    out["python_ms"] = round((time.time() - t) * 1000)
    return out


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--un":
        print(json.dumps(measure(sys.argv[2], sys.argv[3])))
        sys.exit(0)
    if len(sys.argv) > 2 and sys.argv[1] == "--scale":
        guard_network()
        print(json.dumps(scale(int(sys.argv[2]))))
        sys.exit(0)
    target = os.path.abspath(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 500
    models = [a for a in sys.argv[2:] if not a.isdigit()] or ["signature"]
    imgs = os.path.join(target, "images-mesure")
    make_images(imgs, n)
    print(f"{n} images 1024 × 683 dans {imgs} ; processeurs : {os.cpu_count()}")
    for m in models:
        r = subprocess.run([sys.executable, __file__, "--un", imgs, m], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr[-2000:])
    for dim in (153, 384):
        r = subprocess.run([sys.executable, __file__, "--scale", str(dim)], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr[-2000:])
