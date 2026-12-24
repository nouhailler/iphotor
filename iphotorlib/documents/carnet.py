"""Document d'un carnet de voyage : page de présentation, puis une section par journée (texte, carte du
jour, arrêts, photos et légendes). Construit à partir des données du voyage (projets.Projets.days) et
des fichiers déjà préparés (copies réduites des photos, cartes figées)."""

from __future__ import annotations

import datetime as _dt
import os
from typing import Callable, Optional

from .. import voyage as voy
from .modele import Block, Document, Image, Section
from ..tiles import ATTRIBUTION


def photo_caption(p: dict) -> str:
    if p.get("caption"):
        return p["caption"]
    return os.path.splitext(p.get("filename") or "")[0]


def build(v: dict, days: list, prepared: dict, maps: Optional[dict] = None,
          place_of: Optional[Callable[[float, float], Optional[str]]] = None, accent: str = "#3672CF",
          text_color: str = "#202631", muted: str = "#646F7F") -> Document:
    """v : voyage (projets) ; days : journées (projets.days, photos écartées déjà retirées) ;
    prepared : {(portée, clé): (chemin, largeur, hauteur)} ; maps : {"all" | AAAA-MM-JJ: dict(path, w, h,
    tiles, missing)} ; place_of(lat, lon) -> nom de lieu ou None (GeoNames local)."""
    opts = v.get("options") or {}
    maps = maps or {}
    s = voy.summary(days)
    per_row = int(opts.get("per_row", 2) or 2)
    with_exif = bool(opts.get("exif"))
    with_maps = bool(opts.get("maps", True))
    with_stops = bool(opts.get("stops", True))
    parts = [voy.period_label(s)]
    if s["days"]:
        parts.append(f"{s['days']} jour{'s' if s['days'] > 1 else ''}")
    parts.append(f"{s['photos']} photo{'s' if s['photos'] > 1 else ''}")
    doc = Document(v["name"], " · ".join(parts), accent=accent, text_color=text_color, muted=muted)

    def img_of(p: dict) -> Optional[Image]:
        prep = prepared.get((p["scope"], p["key"]))
        if not prep:
            return None
        return Image(prep[0], prep[1], prep[2], caption=photo_caption(p),
                     detail=(p.get("exif") or "") if with_exif else "", alt=photo_caption(p))

    def map_img(key: str) -> Optional[Image]:
        m = maps.get(key)
        if not (with_maps and m):
            return None
        return Image(m["path"], m["w"], m["h"], alt="Carte de l'itinéraire")

    used_tiles = any(m.get("tiles") for m in maps.values()) if with_maps else False
    missing_tiles = any(m.get("missing") for m in maps.values()) if with_maps else False

    def names(stops: list) -> list:
        if not (place_of and with_stops):
            return []
        out = []
        for st in stops:
            n = place_of(st["lat"], st["lon"])
            if n and (not out or out[-1] != n):
                out.append(n)
        return out

    # présentation
    facts = [("Période", voy.period_label(s).capitalize())]
    if s["days"]:
        facts.append(("Journées", str(s["days"])))
    facts.append(("Photos", str(s["photos"]) + (f", dont {s['gps']} géolocalisées" if s["gps"] else "")))
    if s["km"] > 0:
        facts.append(("Distance", voy.km_label(s["km"]) + " (entre arrêts)"))
    every = names([st for d in days for st in d["stops"]])
    if every:
        uniq = list(dict.fromkeys(every))
        facts.append(("Lieux", ", ".join(uniq[:12]) + (" …" if len(uniq) > 12 else "")))
    intro = [Block("facts", rows=facts)]
    if v.get("description"):
        intro.append(Block("paragraph", text=v["description"]))
    overview = map_img("all")
    if overview:
        intro.append(Block("image", images=[overview]))
    if missing_tiles:
        intro.append(Block("note", text="Fond de carte incomplet : seules les zones déjà affichées dans la carte "
                                        "d'iphotor sont disponibles hors ligne."))
    doc.sections.append(Section("Le voyage", blocks=intro, page_break=False))

    # journées
    for d in days:
        imgs = [i for i in (img_of(p) for p in d["photos"]) if i is not None]
        if not imgs and not d.get("text"):
            continue
        base = f"Jour {d['n']}" if d["n"] else "Sans date"
        title = d.get("title") or (f"{base} — {d['label']}" if d["n"] else base)
        stops = names(d["stops"])
        sub = []
        if d.get("title") and d["n"]:
            sub.append(f"{base}, {d['label']}")
        if d["km"] > 0:
            sub.append(voy.km_label(d["km"]))
        blocks = []
        if d.get("text"):
            blocks.append(Block("paragraph", text=d["text"]))
        dm = map_img(d["iso"]) if d["gps"] and len(days) > 1 else None
        if dm:
            blocks.append(Block("image", images=[dm]))
        if stops:
            blocks.append(Block("note", text="Arrêts : " + " → ".join(stops)))
        if imgs:
            blocks.append(Block("photos", images=imgs, per_row=per_row))
        missing = len(d["photos"]) - len(imgs)
        if missing:
            blocks.append(Block("note", text=f"{missing} photo{'s' if missing > 1 else ''} introuvable"
                                             f"{'s' if missing > 1 else ''} au moment de l'export."))
        doc.sections.append(Section(title, " · ".join(sub), blocks))

    foot = [f"Carnet créé avec iphotor le {_dt.date.today().strftime('%d/%m/%Y')}.",
            "Photos copiées en taille réduite, sans leurs métadonnées (ni EXIF ni coordonnées GPS).",
            "Distances à vol d'oiseau entre arrêts."]
    if used_tiles:
        foot.append(f"Cartes : {ATTRIBUTION} (licence ODbL).")
    doc.footer = " ".join(foot)
    return doc


def export(v: dict, days: list, fmt: str, dest: str, tile_dir: str = "",
           place_of: Optional[Callable[[float, float], Optional[str]]] = None,
           progress: Optional[Callable[[int, int, str], None]] = None, cancel=None,
           colors: Optional[dict] = None) -> dict:
    """Crée le carnet au format fmt (html | odt | docx | pdf) dans dest (HTML : dossier à créer ; sinon le
    fichier). Photos ouvertes en lecture seule et copiées en taille réduite sans métadonnées ; cartes
    composées à partir des seules tuiles en cache. Renvoie {"path", "photos", "prepared", "maps"}."""
    import shutil
    import tempfile
    from .. import cartefixe
    from . import docx as docx_w, html as html_w, images, odt as odt_w, pdf as pdf_w

    def step(done: int, total: int, text: str) -> None:
        if cancel is not None and cancel.is_set():
            raise RuntimeError("Export annulé.")
        if progress:
            progress(done, total, text)
    opts = v.get("options") or {}
    colors = colors or {}
    work = tempfile.mkdtemp(prefix="iphotor-carnet-")
    try:
        photos = [p for d in days for p in d["photos"]]
        total = len(photos) + 2
        prepared = {}
        max_px = 1400 if int(opts.get("per_row", 2) or 2) > 1 else 2000
        for i, p in enumerate(photos):
            step(i, total, f"Préparation des photos : {i + 1} / {len(photos)}")
            out = os.path.join(work, "photos", f"{i:05d}.jpg")
            wh = images.prepare(p.get("path") or "", out, max_px)
            if wh:
                prepared[(p["scope"], p["key"])] = (out, wh[0], wh[1])
        maps = {}
        if opts.get("maps", True) and tile_dir is not None:
            step(len(photos), total, "Cartes (tuiles déjà en cache, aucun téléchargement)…")
            seq = [[(p["lat"], p["lon"]) for p in sorted(d["photos"], key=lambda q: q.get("ts") or 0)
                    if voy.has_gps(p)] for d in days]
            jobs = [("all", seq, (1800, 1100))] + [(d["iso"], [s], (1700, 680)) for d, s in zip(days, seq)
                                                   if d["iso"] and s]
            for key, pts, size in jobs:
                r = cartefixe.render(pts, tile_dir, size, scale=1.6)
                if r is not None:
                    path = os.path.join(work, "cartes", f"{key}.png")
                    w, h = cartefixe.save(r, path)
                    maps[key] = {"path": path, "w": w, "h": h, "tiles": r["tiles"], "missing": r["missing"]}
        doc = build(v, days, prepared, maps, place_of, **colors)
        step(total - 1, total, "Écriture du document…")
        if fmt == "html":
            os.makedirs(dest, exist_ok=False)
            result = html_w.write(doc, dest)
        elif fmt == "odt":
            result = odt_w.write(doc, dest)
        elif fmt == "docx":
            result = docx_w.write(doc, dest)
        elif fmt == "pdf":
            step(total - 1, total, "Conversion en PDF par LibreOffice…")
            result = pdf_w.convert(odt_w.write(doc, os.path.join(work, "carnet.odt")), dest)
        else:
            raise ValueError(f"Format inconnu : {fmt}")
        return {"path": result, "photos": len(photos), "prepared": len(prepared), "maps": maps}
    finally:
        shutil.rmtree(work, ignore_errors=True)
