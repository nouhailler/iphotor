"""Jeu d'images de démonstration pour la recherche visuelle (V4, étape 5) et mesure de pertinence.

Toutes les images sont GÉNÉRÉES ici (aucune photo réelle, aucune photo de l'utilisateur) : domaine
public. Les relations de ressemblance sont donc connues d'avance :

- 6 familles de scènes (collines, mer, ville, forêt, nuit, fleurs), 6 images différentes chacune ;
- pour 4 images de base, des variantes : copie exacte en PNG, réduction à 240 px, recompression JPEG
  très forte, recadrage à 80 %, miroir, luminosité +25 %, rotation de 4°, copie WEBP ;
- tailles et formats variés (JPEG, PNG, WEBP, TIFF, BMP ; paysage et portrait), plus un fichier JPEG
  tronqué (illisible) pour vérifier la gestion des échecs.

Usage : python3 tests/demo_visuel.py DOSSIER [signature|dinov2 …] — crée le jeu, l'indexe et mesure.
"""

from __future__ import annotations

import math
import os
import random
import sys
import time

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

FAMILIES = ("collines", "mer", "ville", "foret", "nuit", "fleurs")
SIZES = ((640, 420), (800, 600), (420, 640), (1024, 683), (600, 600), (900, 500))
FORMATS = ("jpg", "png", "jpg", "webp", "jpg", "tif")
BASES = ("collines-0", "mer-2", "ville-1", "fleurs-3")
VARIANTS = ("copie", "petite", "compressee", "recadree", "miroir", "claire", "tournee", "webp")


def _sky(d, w, h, top, bottom, upto):
    for y in range(upto):
        t = y / max(1, upto - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))


def _jit(rnd, c, k=18):
    return tuple(max(0, min(255, v + rnd.randint(-k, k))) for v in c)


def draw(family: str, seed: int, size=(640, 420)) -> Image.Image:
    rnd = random.Random(f"{family}-{seed}")
    w, h = size
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    if family == "collines":
        _sky(d, w, h, _jit(rnd, (90, 150, 220)), _jit(rnd, (190, 220, 245)), h)
        r = int(min(w, h) * rnd.uniform(.06, .1))
        sx, sy = int(w * rnd.uniform(.2, .8)), int(h * rnd.uniform(.12, .3))
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 245, 200))
        for k, base in enumerate(((70, 130, 70), (50, 100, 55), (30, 70, 40))):
            y0, amp, fr, ph = h * (.5 + .14 * k), h * rnd.uniform(.04, .09), rnd.uniform(1, 3), rnd.uniform(0, 6)
            pts = [(x, y0 + amp * math.sin(fr * x / w * 6.28 + ph)) for x in range(0, w + 8, 8)]
            d.polygon(pts + [(w, h), (0, h)], fill=_jit(rnd, base, 12))
    elif family == "mer":
        hz = int(h * rnd.uniform(.38, .5))
        _sky(d, w, h, _jit(rnd, (120, 180, 235)), _jit(rnd, (220, 235, 250)), hz)
        sand = int(h * rnd.uniform(.72, .82))
        for y in range(hz, sand):
            t = (y - hz) / max(1, sand - hz)
            d.line([(0, y), (w, y)], fill=(int(20 + 40 * t), int(90 + 60 * t), int(150 + 40 * t)))
        for _ in range(40):
            y, x = rnd.randint(hz + 4, sand - 4), rnd.randint(0, w)
            d.line([(x, y), (x + rnd.randint(15, 60), y)], fill=(200, 225, 240), width=1)
        d.rectangle([0, sand, w, h], fill=_jit(rnd, (225, 200, 150), 10))
        r = int(min(w, h) * .07)
        sx = int(w * rnd.uniform(.2, .8))
        d.ellipse([sx - r, hz - 3 * r, sx + r, hz - r], fill=(255, 240, 190))
    elif family == "ville":
        _sky(d, w, h, _jit(rnd, (70, 90, 140)), _jit(rnd, (240, 170, 120)), h)
        x = 0
        while x < w:
            bw, bh = rnd.randint(w // 14, w // 6), int(h * rnd.uniform(.3, .85))
            col = _jit(rnd, (55, 55, 70), 15)
            d.rectangle([x, h - bh, x + bw, h], fill=col)
            for wy in range(h - bh + 8, h - 6, 14):
                for wx in range(x + 5, x + bw - 6, 10):
                    if rnd.random() < .55:
                        d.rectangle([wx, wy, wx + 4, wy + 6], fill=(250, 215, 120))
            x += bw + rnd.randint(0, 6)
    elif family == "foret":
        _sky(d, w, h, _jit(rnd, (150, 190, 230)), (210, 230, 235), int(h * .45))
        d.rectangle([0, int(h * .45), w, h], fill=_jit(rnd, (70, 110, 50)))
        for _ in range(int(w / 18)):
            tx, base = rnd.randint(-20, w + 20), int(h * rnd.uniform(.55, 1.0))
            th, tw = int(h * rnd.uniform(.25, .55)), rnd.randint(w // 30, w // 14)
            d.rectangle([tx - 3, base - th // 5, tx + 3, base], fill=(80, 55, 35))
            d.polygon([(tx, base - th), (tx - tw, base - th // 5), (tx + tw, base - th // 5)],
                      fill=_jit(rnd, (30, 95, 45), 20))
    elif family == "nuit":
        _sky(d, w, h, (5, 8, 25), _jit(rnd, (25, 35, 75), 10), h)
        for _ in range(int(w * h / 900)):
            x, y = rnd.randint(0, w), rnd.randint(0, int(h * .8))
            d.point((x, y), fill=(255, 255, 230))
        r = int(min(w, h) * rnd.uniform(.05, .08))
        mx, my = int(w * rnd.uniform(.15, .85)), int(h * rnd.uniform(.12, .3))
        d.ellipse([mx - r, my - r, mx + r, my + r], fill=(240, 240, 220))
        pts = [(x, h * (.78 + .08 * math.sin(x / w * 9 + seed))) for x in range(0, w + 10, 10)]
        d.polygon(pts + [(w, h), (0, h)], fill=(8, 10, 15))
    elif family == "fleurs":
        d.rectangle([0, 0, w, h], fill=_jit(rnd, (60, 120, 50)))
        for _ in range(int(w * h / 2500)):
            x, y = rnd.randint(0, w), rnd.randint(0, h)
            r = rnd.randint(6, 16)
            col = rnd.choice([(230, 60, 90), (250, 200, 40), (240, 240, 245), (170, 80, 200), (250, 130, 40)])
            for a in range(5):
                ang = a * 1.2566 + rnd.uniform(0, .3)
                px, py = x + r * math.cos(ang), y + r * math.sin(ang)
                d.ellipse([px - r * .6, py - r * .6, px + r * .6, py + r * .6], fill=col)
            d.ellipse([x - r * .4, y - r * .4, x + r * .4, y + r * .4], fill=(250, 220, 60))
    return img


def variant(img: Image.Image, kind: str) -> Image.Image:
    if kind == "petite":
        out = img.copy()
        out.thumbnail((240, 240))
        return out
    if kind == "recadree":
        w, h = img.size
        return img.crop((int(w * .1), int(h * .1), int(w * .9), int(h * .9)))
    if kind == "miroir":
        return ImageOps.mirror(img)
    if kind == "claire":
        return ImageEnhance.Brightness(img).enhance(1.25)
    if kind == "tournee":
        return img.rotate(4, resample=Image.BICUBIC, expand=False, fillcolor=(128, 128, 128))
    return img.copy()


def build(out: str) -> dict:
    """Crée le jeu dans out ; renvoie {nom de fichier: (famille, base ou None)}."""
    os.makedirs(out, exist_ok=True)
    truth = {}
    for fam in FAMILIES:
        for s in range(6):
            size = SIZES[s]
            fmt = FORMATS[s]
            img = draw(fam, s, size)
            name = f"{fam}-{s}.{fmt}"
            path = os.path.join(out, name)
            if fmt == "jpg":
                img.save(path, "JPEG", quality=88)
            elif fmt == "tif":
                img.save(path, "TIFF")
            else:
                img.save(path, fmt.upper())
            truth[name] = (fam, f"{fam}-{s}")
            if f"{fam}-{s}" in BASES:
                for v in VARIANTS:
                    vimg = variant(img, v)
                    if v == "copie":
                        vname, kw = f"{fam}-{s}-copie.png", {"format": "PNG"}
                    elif v == "webp":
                        vname, kw = f"{fam}-{s}-webp.webp", {"format": "WEBP", "quality": 80}
                    elif v == "compressee":
                        vname, kw = f"{fam}-{s}-compressee.jpg", {"format": "JPEG", "quality": 12}
                    else:
                        vname, kw = f"{fam}-{s}-{v}.jpg", {"format": "JPEG", "quality": 85}
                    vimg.save(os.path.join(out, vname), **kw)
                    truth[vname] = (fam, f"{fam}-{s}")
    # BMP et un fichier illisible
    draw("collines", 9, (500, 330)).save(os.path.join(out, "collines-9.bmp"), "BMP")
    truth["collines-9.bmp"] = ("collines", "collines-9")
    with open(os.path.join(out, "collines-0.jpg"), "rb") as fh:
        data = fh.read()
    with open(os.path.join(out, "abime.jpg"), "wb") as fh:
        fh.write(data[:600])
    truth["abime.jpg"] = (None, None)
    return truth


def load_image(path: str):
    img = Image.open(path)
    img.draft("RGB", (512, 512))
    img.load()
    return img


def evaluate(folder: str, truth: dict, model: str, model_dir: str = "") -> dict:
    """Indexe le jeu puis mesure : copie exacte en tête, variantes dans les premiers résultats, précision
    de la famille de scène parmi les 5 premiers (variantes de la même image exclues)."""
    from iphotorlib import visuel
    idx = visuel.VisualIndex(os.path.join(folder, "..", f"index-{model}.sqlite3"))
    idx.clear()
    items = [visuel.Item(n, os.path.join(folder, n)) for n in sorted(truth)]
    emb = visuel.Embedder(model, model_dir)
    key = emb.key                       # V4 : 'dinov2' (int8) ou 'dinov2-u8' selon l'onnxruntime présent
    stats = visuel.build(idx, items, key, emb, load_image)
    names, vecs = idx.load(key)
    res = {"stats": stats, "identical": 0, "variants_found": 0, "variants_total": 0, "scene_p5": []}
    for base in BASES:
        fam = base.split("-")[0]
        qname = next(n for n in truth if truth[n][1] == base and n.startswith(base + "."))
        q = idx.vector(qname, key)
        r = visuel.search(list(q), names, vecs, k=len(VARIANTS) + 1, exclude=[qname], model=model)
        hits = r.hits
        copy = next((s for k, s in hits if k == f"{base}-copie.png"), 0.0)
        res["identical"] += int(r.describe(copy)[1] == "identique ou presque")
        vs = {n for n in truth if truth[n][1] == base and n != qname}
        res["variants_total"] += len(vs)
        res["variants_found"] += len(vs & {k for k, _s in hits})
        res.setdefault("examples", {})[qname] = [(k, round(s, 3), r.describe(s)) for k, s in hits[:9]]
        res.setdefault("baseline", {})[qname] = round(r.baseline, 3)
    for name, (fam, base) in truth.items():
        if fam is None or name not in names or "-" in name[len(base):]:
            continue                          # seulement les images d'origine comme requêtes
        q = idx.vector(name, key)
        same_base = [n for n in truth if truth[n][1] == base]
        hits = visuel.search(list(q), names, vecs, k=5, exclude=same_base, model=model).hits
        res["scene_p5"].append(sum(1 for k, _s in hits if truth[k][0] == fam) / 5)
    res["scene_p5"] = round(sum(res["scene_p5"]) / len(res["scene_p5"]), 3)
    return res


if __name__ == "__main__":
    target = os.path.abspath(sys.argv[1])
    models = sys.argv[2:] or ["signature"]
    model_dir = os.environ.get("IPHOTOR_VISUEL_MODELES", "")
    imgs = os.path.join(target, "images")
    truth = build(imgs)
    print(f"{len(truth)} fichiers dans {imgs}")
    for m in models:
        t = time.time()
        r = evaluate(imgs, truth, m, model_dir)
        print(f"\n== {m} ({time.time() - t:.1f} s) : {r['stats']}")
        print(f"   copie exacte jugée « identique » : {r['identical']}/{len(BASES)} ; variantes retrouvées : "
              f"{r['variants_found']}/{r['variants_total']} ; même famille parmi les 5 premiers : {r['scene_p5']}")
        for q, hits in r["examples"].items():
            print("  ", q, f"(médiane {r['baseline'][q]})", "→", ", ".join(f"{k} {s} ({p} % {t})" for k, s, (p, t) in hits))
