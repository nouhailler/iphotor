"""Catalogues photographiques (V4, étape 4) : six modèles sur le moteur de documents commun.

Un catalogue est une liste ordonnée de RÉFÉRENCES de photos (projets.sqlite3) avec ses propres
légendes, ses photos écartées et ses réglages. Les informations affichées viennent de ce qui est
connu (index des métadonnées, base Apple, noms de lieux GeoNames locaux) : une information absente
n'est jamais inventée ; elle est omise (grilles) ou marquée « non renseigné » (fiches techniques).
"""

from __future__ import annotations

import datetime as _dt
from typing import Callable, Optional

from .. import geo, storage, voyage as voy
from ..tiles import ATTRIBUTION
from .modele import Block, Document, Image, Section

# -- champs affichables -----------------------------------------------------------------------
FIELDS = (("title", "Titre"), ("caption", "Légende"), ("date", "Date et heure"), ("place", "Lieu"),
          ("country_city", "Pays et ville"), ("camera", "Appareil"), ("lens", "Objectif"), ("focal", "Focale"),
          ("aperture", "Ouverture"), ("exposure", "Vitesse"), ("iso", "ISO"), ("dimensions", "Dimensions"),
          ("filename", "Nom du fichier"))
FIELD_LABELS = dict(FIELDS)
UNKNOWN = "non renseigné"

# -- modèles -----------------------------------------------------------------------------------
TEMPLATES = {
    "classique": {"label": "Classique", "description": "Grille de photos avec légendes et dates.",
                  "columns": 3, "size": "moyenne", "fields": ["title", "caption", "date"]},
    "editorial": {"label": "Éditorial", "description": "Grandes photos, textes et mise en page aérée.",
                  "columns": 1, "size": "grande", "fields": ["title", "caption", "country_city"]},
    "chronologique": {"label": "Chronologique", "description": "Classement par année, mois et jour.",
                      "columns": 3, "size": "moyenne", "fields": ["title", "caption", "date"]},
    "geographique": {"label": "Géographique", "description": "Classement par pays, région et ville.",
                     "columns": 3, "size": "moyenne", "fields": ["title", "caption", "date"]},
    "voyage": {"label": "Voyage", "description": "Étapes par journée, arrêts et itinéraire.",
               "columns": 2, "size": "moyenne", "fields": ["title", "caption", "date", "country_city"]},
    "technique": {"label": "Technique", "description": "Fiches détaillées : photo et informations EXIF.",
                  "columns": 1, "size": "moyenne",
                  "fields": ["title", "date", "camera", "lens", "focal", "aperture", "exposure", "iso",
                             "dimensions", "filename"]},
}
TEMPLATE_ORDER = ("classique", "editorial", "chronologique", "geographique", "voyage", "technique")
SIZES = (("petite", "Petites"), ("moyenne", "Moyennes"), ("grande", "Grandes"))
SIZE_FACTOR = {"petite": 0.7, "moyenne": 1.0, "grande": 1.4}
SIZE_PX = {"petite": 1000, "moyenne": 1400, "grande": 2000}

DEFAULT_OPTIONS = {"template": "classique", "subtitle": "", "intro": "", "footer": "", "number_photos": False,
                   "page_numbers": True, "size": "moyenne", "columns": 3, "landscape": False, "cover": True,
                   "cover_key": None, "fields": list(TEMPLATES["classique"]["fields"]), "maps": True}


def template_options(template: str, current: Optional[dict] = None) -> dict:
    """Options après un changement de modèle : colonnes, taille et champs du modèle ; le reste
    (titres, textes, orientation, couverture, numérotation) est conservé."""
    t = TEMPLATES.get(template, TEMPLATES["classique"])
    out = dict(DEFAULT_OPTIONS)
    out.update(current or {})
    out.update(template=template if template in TEMPLATES else "classique", columns=t["columns"], size=t["size"],
               fields=list(t["fields"]))
    return out


# -- valeurs -------------------------------------------------------------------------------------
def _num(x: float, digits: int = 1) -> str:
    s = f"{x:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{x:.0f}"
    return s.replace(".", ",")


def date_text(ts: Optional[float]) -> str:
    if ts is None:
        return ""
    d = storage.local_datetime(ts)
    return f"{voy.day_label((d.year, d.month, d.day))}, {d.strftime('%H:%M')}"


def camera_text(info: dict) -> str:
    mk, md = (info.get("make") or "").strip(), (info.get("model") or "").strip()
    if md and mk and md.lower().startswith(mk.split()[0].lower()):
        return md
    return f"{mk} {md}".strip()


def value(field: str, p: dict, info: dict) -> str:
    """Valeur lisible d'un champ ; chaîne vide si l'information n'est pas connue."""
    if field == "title":
        return (info.get("title") or "").strip()
    if field == "caption":
        return (p.get("caption") or info.get("comment") or "").strip()
    if field == "date":
        return date_text(p.get("ts"))
    if field == "place":
        if info.get("place"):
            return info["place"]
        if voy.has_gps(p):
            return geo.format_coords(p["lat"], p["lon"])
        return ""
    if field == "country_city":
        return ", ".join(x for x in (info.get("city"), info.get("country")) if x)
    if field == "camera":
        return camera_text(info)
    if field == "lens":
        return (info.get("lens") or "").strip()
    if field == "focal":
        f, f35 = info.get("focal"), info.get("focal35")
        if not f and not f35:
            return ""
        if f and f35 and abs(f35 - f) >= 1:
            return f"{_num(f)} mm (≈ {_num(f35, 0)} mm en 24 × 36)"
        return f"{_num(f or f35)} mm"
    if field == "aperture":
        return f"f/{_num(info['aperture'])}" if info.get("aperture") else ""
    if field == "exposure":
        e = info.get("exposure")
        if not e:
            return ""
        return f"1/{round(1 / e)} s" if e < 1 else f"{_num(e)} s"
    if field == "iso":
        return f"ISO {info['iso']}" if info.get("iso") else ""
    if field == "dimensions":
        w, h = info.get("width"), info.get("height")
        return f"{w} × {h} px" if w and h else ""
    if field == "filename":
        return p.get("filename") or ""
    return ""


def place_parts(p: dict, info: dict, place_of=None) -> tuple:
    """(pays, région, ville) connus ; calculés par place_of(lat, lon) (GeoNames local) s'ils manquent."""
    c, r, v = info.get("country"), info.get("region"), info.get("city")
    if not (c or v) and place_of is not None and voy.has_gps(p):
        res = place_of(p["lat"], p["lon"])
        if res:
            v, r, c = res[0], res[1], res[2]
            info.update(city=v, region=r, country=c)
    return c or "", r or "", v or ""


# -- construction du document ---------------------------------------------------------------------
class _Builder:
    def __init__(self, cat: dict, photos: list, prepared: dict, place_of=None):
        self.cat = cat
        self.o = dict(DEFAULT_OPTIONS)
        self.o.update(cat.get("options") or {})
        self.photos = photos
        self.prepared = prepared
        self.place_of = place_of
        self.fields = [f for f in self.o.get("fields") or [] if f in FIELD_LABELS]
        self.numbers = {(p["scope"], p["key"]): i for i, p in enumerate(photos, start=1)}
        self.missing = 0

    @staticmethod
    def info(p: dict) -> dict:
        if not isinstance(p.get("info"), dict):
            p["info"] = {}
        return p["info"]

    def image(self, p: dict, with_text: bool = True, sheet: bool = False, count: bool = True) -> Optional[Image]:
        prep = self.prepared.get((p["scope"], p["key"]))
        if not prep:
            self.missing += 1 if count else 0
            return None
        info = self.info(p)
        if "country_city" in self.fields:
            place_parts(p, info, self.place_of)
        title = value("title", p, info) if "title" in self.fields else ""
        if self.o.get("number_photos"):
            n = self.numbers.get((p["scope"], p["key"]))
            title = f"{n}. {title}".strip() if title else f"N° {n}"
        caption = value("caption", p, info) if "caption" in self.fields else ""
        rest = [f for f in self.fields if f not in ("title", "caption")]
        img = Image(prep[0], prep[1], prep[2], alt=title or caption or (p.get("filename") or ""))
        if not with_text:
            return img
        img.title, img.caption = title, caption
        if sheet:
            img.facts = [(FIELD_LABELS[f], value(f, p, info) or UNKNOWN) for f in rest]
        else:
            img.detail = "\n".join(v for v in (value(f, p, info) for f in rest) if v)
        return img

    def images(self, photos: list) -> list:
        return [i for i in (self.image(p) for p in photos) if i is not None]

    def grid(self, photos: list) -> list:
        imgs = self.images(photos)
        if not imgs:
            return []
        cols = max(1, min(4, int(self.o.get("columns") or 3)))
        base = 12.0 if cols <= 1 else 9.0 if cols == 2 else 6.5 if cols == 3 else 5.0
        return [Block("photos", images=imgs, per_row=cols,
                      max_h=round(base * SIZE_FACTOR.get(self.o.get("size"), 1.0), 1))]


def build(cat: dict, photos: list, prepared: dict, place_of: Optional[Callable] = None,
          maps: Optional[dict] = None, accent: str = "#3672CF", text_color: str = "#202631",
          muted: str = "#646F7F") -> Document:
    """cat : catalogue (projets.catalogue) ; photos : photos retenues, dans l'ordre du catalogue, chacune
    avec son dict « info » ; prepared : {(portée, clé): (chemin, l, h)} ; place_of(lat, lon) ->
    (ville, région, pays) ou None ; maps : cartes figées du modèle Voyage ({"all" | AAAA-MM-JJ: …})."""
    b = _Builder(cat, photos, prepared, place_of)
    o = b.o
    template = o.get("template") if o.get("template") in TEMPLATES else "classique"
    maps = maps or {}
    s = voy.summary(voy.build_days(photos)) if photos else {"start": None}
    subtitle = o.get("subtitle") or ""
    if not subtitle:
        parts = [voy.period_label(s)] if s.get("start") else []
        parts.append(f"{len(photos)} photo{'s' if len(photos) > 1 else ''}")
        subtitle = " · ".join(parts)
    doc = Document(cat["name"], subtitle, accent=accent, text_color=text_color, muted=muted,
                   landscape=bool(o.get("landscape")), page_numbers=bool(o.get("page_numbers")),
                   page_footer=o.get("footer") or "", intro=o.get("intro") or "")
    if o.get("cover") and photos:
        ck = tuple(o["cover_key"]) if o.get("cover_key") else None
        cp = next((p for p in photos if (p["scope"], p["key"]) == ck), photos[0])
        doc.cover = b.image(cp, with_text=False, count=False)     # réutilise la copie de la photo
    brk = doc.cover is not None
    secs = doc.sections

    if template == "classique":
        secs.append(Section("", blocks=b.grid(photos), page_break=brk))
    elif template == "editorial":
        cols = max(1, min(2, int(o.get("columns") or 1)))
        if cols > 1:
            secs.append(Section("", blocks=b.grid(photos), page_break=brk))
        else:
            imgs = b.images(photos)
            for img in imgs:
                img.detail = img.detail.replace("\n", " · ")
            h = round(10.0 * SIZE_FACTOR.get(o.get("size"), 1.0) / 1.4, 1)    # « grandes » : deux par page
            blocks = [Block("photos", images=imgs, per_row=1, max_h=h, style="editorial")] if imgs else []
            secs.append(Section("", blocks=blocks, page_break=brk))
    elif template == "chronologique":
        years: dict = {}
        undated = []
        for p in photos:
            if p.get("ts") is None:
                undated.append(p)
                continue
            d = storage.local_datetime(p["ts"])
            years.setdefault(d.year, {}).setdefault(d.month, {}).setdefault(d.day, []).append(p)
        first = True
        for y in sorted(years):
            blocks = []
            n_y = 0
            for m in sorted(years[y]):
                blocks.append(Block("heading", text=f"{voy.MONTHS[m - 1].capitalize()} {y}"))
                for day in sorted(years[y][m]):
                    ps = years[y][m][day]
                    n_y += len(ps)
                    blocks.append(Block("note", text=voy.day_label((y, m, day)).capitalize()
                                        + f" — {len(ps)} photo{'s' if len(ps) > 1 else ''}"))
                    blocks += b.grid(ps)
            secs.append(Section(str(y), f"{n_y} photo{'s' if n_y > 1 else ''}", blocks,
                                page_break=brk or not first))
            first = False
        if undated:
            secs.append(Section("Sans date", "", b.grid(undated), page_break=brk or not first))
    elif template == "geographique":
        tree: dict = {}
        unknown = []
        for p in photos:
            c, r, v = place_parts(p, _Builder.info(p), place_of)
            if not c:
                unknown.append(p)
                continue
            tree.setdefault(c, {}).setdefault(r, {}).setdefault(v, []).append(p)
        first = True
        for c in sorted(tree, key=lambda x: x.lower()):
            blocks = []
            n_c = 0
            for r in sorted(tree[c], key=lambda x: (not x, x.lower())):
                if r:
                    blocks.append(Block("heading", text=r))
                for v in sorted(tree[c][r], key=lambda x: (not x, x.lower())):
                    ps = tree[c][r][v]
                    n_c += len(ps)
                    blocks.append(Block("note", text=f"{v or 'Ville inconnue'} — {len(ps)} photo"
                                                     f"{'s' if len(ps) > 1 else ''}"))
                    blocks += b.grid(ps)
            secs.append(Section(c, f"{n_c} photo{'s' if n_c > 1 else ''}", blocks, page_break=brk or not first))
            first = False
        if unknown:
            secs.append(Section("Lieu inconnu", "Photos sans coordonnées, ou loin de toute ville connue",
                                b.grid(unknown), page_break=brk or not first))
    elif template == "voyage":
        days = voy.build_days(photos)
        step = 0                # étapes numérotées à la suite : une sélection peut couvrir plusieurs années
        first = True
        overview = maps.get("all") if o.get("maps", True) else None
        if overview:
            secs.append(Section("Itinéraire", voy.km_label(sum(d["km"] for d in days)) + " entre arrêts",
                                [Block("image", images=[Image(overview["path"], overview["w"], overview["h"],
                                                              alt="Carte de l'itinéraire")])], page_break=brk))
            first = False
        for d in days:
            blocks = []
            m = maps.get(d["iso"]) if o.get("maps", True) else None
            if m:
                blocks.append(Block("image", images=[Image(m["path"], m["w"], m["h"], alt="Carte de l'étape")]))
            if place_of is not None and d["stops"]:
                names = []
                for st in d["stops"]:
                    res = place_of(st["lat"], st["lon"])
                    if res and res[0] and (not names or names[-1] != res[0]):
                        names.append(res[0])
                if names:
                    blocks.append(Block("note", text="Arrêts : " + " → ".join(names)))
            blocks += b.grid(d["photos"])
            if d["n"]:
                step += 1
            title = f"Étape {step} — {d['label']}" if d["n"] else "Sans date"
            sub = voy.km_label(d["km"]) if d["km"] > 0 else ""
            secs.append(Section(title, sub, blocks, page_break=brk or not first))
            first = False
    else:   # technique
        imgs = [i for i in (b.image(p, sheet=True) for p in photos) if i is not None]
        h = round(9.0 * SIZE_FACTOR.get(o.get("size"), 1.0), 1)
        secs.append(Section("", blocks=[Block("sheet", images=imgs, max_h=h)] if imgs else [], page_break=brk))

    foot = [f"Catalogue créé avec iphotor le {_dt.date.today().strftime('%d/%m/%Y')}.",
            "Photos copiées en taille réduite, sans leurs métadonnées (ni EXIF ni coordonnées GPS)."]
    if b.missing:
        foot.append(f"{b.missing} photo{'s' if b.missing > 1 else ''} introuvable{'s' if b.missing > 1 else ''} "
                    "au moment de l'export.")
    if any(m.get("tiles") for m in maps.values()):
        foot.append(f"Cartes : {ATTRIBUTION} (licence ODbL).")
    doc.footer = " ".join(foot)
    return doc


def export(cat: dict, photos: list, fmt: str, dest: str, tile_dir: Optional[str] = None,
           place_of: Optional[Callable] = None, progress: Optional[Callable[[int, int, str], None]] = None,
           cancel=None, colors: Optional[dict] = None) -> dict:
    """Crée le catalogue au format fmt dans dest (HTML : dossier à créer ; sinon le fichier). photos :
    photos retenues dans l'ordre. Renvoie {"path", "photos", "prepared", "maps"}."""
    from .sortie import Travail
    o = dict(DEFAULT_OPTIONS)
    o.update(cat.get("options") or {})
    max_px = SIZE_PX.get(o.get("size"), 1400)
    if o.get("template") in ("editorial", "technique") or int(o.get("columns") or 3) <= 1:
        max_px = max(max_px, 1800)
    with Travail(progress, cancel, "iphotor-catalogue-") as t:
        t.total = len(photos) + 2
        prepared = t.prepare_photos(photos, max_px)
        maps = {}
        if o.get("template") == "voyage" and o.get("maps", True) and tile_dir is not None:
            t.step(len(photos), "Cartes (tuiles déjà en cache, aucun téléchargement)…")
            days = voy.build_days(photos)
            seq = [[(p["lat"], p["lon"]) for p in sorted(d["photos"], key=lambda q: q.get("ts") or 0)
                    if voy.has_gps(p)] for d in days]
            size_all = (2400, 1300) if o.get("landscape") else (1800, 1100)
            for key, pts, size in [("all", seq, size_all)] + [(d["iso"], [s], (1700, 680))
                                                             for d, s in zip(days, seq) if d["iso"] and s]:
                m = t.map(key, pts, tile_dir, size)
                if m is not None:
                    maps[key] = m
        doc = build(cat, photos, prepared, place_of, maps, **(colors or {}))
        return {"path": t.write(doc, fmt, dest), "photos": len(photos), "prepared": len(prepared), "maps": maps}


def safe_name(name: str) -> str:
    return "".join(ch for ch in name if ch not in '<>:"/\\|?*').strip() or "Catalogue"

