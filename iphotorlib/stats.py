"""Statistiques d'une photothèque, calculées localement (index + index des métadonnées).

Entrée : des enregistrements normalisés (dict), aucune lecture de fichier source.

2.10 : chaque enregistrement reçoit des « facettes » (année, appareil, objectif, tranche d'ISO…).
Les graphiques sont des listes de lignes {label, value, flt} où `flt` désigne les facettes de la
ligne : un clic dans la fenêtre filtre l'écran sur ces facettes (filtrage croisé, `matches`).
"""

from __future__ import annotations

import csv
import datetime as _dt
import io
import json
import math
import os
from collections import Counter, defaultdict
from typing import Iterable, Optional

from . import storage
from .metadata import RAW_EXTS, VIDEO_EXTS

MONTHS_SHORT = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
MONTHS_LONG = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
               "novembre", "décembre")
WEEKDAYS = ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")
WEEKDAYS_LONG = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

# Tranches semi-ouvertes [bas, haut), dans l'ordre strictement croissant.
ISO_BUCKETS = [(0, 101, "≤ 100"), (101, 201, "101–200"), (201, 401, "201–400"), (401, 801, "401–800"),
               (801, 1601, "801–1 600"), (1601, 3201, "1 601–3 200"), (3201, 10 ** 9, "> 3 200")]
FOCAL_BUCKETS = [(0, 20, "< 20 mm"), (20, 35, "20–34 mm"), (35, 50, "35–49 mm"), (50, 85, "50–84 mm"),
                 (85, 135, "85–134 mm"), (135, 300, "135–299 mm"), (300, 10 ** 6, "≥ 300 mm")]
APERTURE_BUCKETS = [(0, 2.0, "< f/2"), (2.0, 2.85, "f/2 – f/2,8"), (2.85, 4.05, "f/3,2 – f/4"),
                    (4.05, 5.7, "f/4,5 – f/5,6"), (5.7, 8.1, "f/6,3 – f/8"), (8.1, 11.5, "f/9 – f/11"),
                    (11.5, 1000, "> f/11")]
EXPOSURE_BUCKETS = [(0, 1 / 999, "≤ 1/1000 s"), (1 / 999, 1 / 249, "1/1000 – 1/250 s"),
                    (1 / 249, 1 / 59, "1/200 – 1/60 s"), (1 / 59, 1 / 14, "1/50 – 1/15 s · flou possible"),
                    (1 / 14, 1.01, "1/13 – 1 s · basse lumière"), (1.01, 10 ** 6, "> 1 s · pose longue")]
MB = 1024 * 1024
SIZE_BUCKETS = [(0, MB, "< 1 Mo"), (MB, 3 * MB, "1 – 3 Mo"), (3 * MB, 10 * MB, "3 – 10 Mo"),
                (10 * MB, 30 * MB, "10 – 30 Mo"), (30 * MB, 100 * MB, "30 – 100 Mo"),
                (100 * MB, 1024 * MB, "100 Mo – 1 Go"), (1024 * MB, 10 ** 15, "≥ 1 Go")]
RATIOS = [(1.0, "1:1 (carré)"), (1.25, "5:4"), (4 / 3, "4:3"), (1.5, "3:2"), (16 / 9, "16:9")]
FACET_NAMES = {
    "kind": "Type", "year": "Année", "month": "Mois", "weekday": "Jour", "hour": "Heure", "ext": "Extension",
    "dim": "Dimensions", "orientation": "Orientation", "ratio": "Format", "camera": "Appareil",
    "lens": "Objectif", "iso": "ISO", "focal": "Focale", "aperture": "Ouverture", "exposure": "Vitesse",
    "size": "Taille", "place": "Lieu", "gps": "GPS", "suspect": "Date à vérifier", "dup": "Doublon exact",
    "burst": "Rafale", "rawpair": "Paire RAW + JPEG", "exif": "EXIF", "analysed": "Analyse",
    "file": "Fichier",
}
BURST_SECONDS = 2.0
VIDEO_EXT_LABELS = {e.lstrip(".").upper() for e in VIDEO_EXTS}


def bucket(value, buckets) -> Optional[str]:
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if v < 0:
        return None
    for lo, hi, label in buckets:
        if lo <= v < hi:
            return label
    return None


def _ratio(w: int, h: int) -> str:
    r = max(w, h) / max(1, min(w, h))
    if r > 2.1:
        return "panoramique"
    best = min(RATIOS, key=lambda t: abs(t[0] - r))
    return best[1] if abs(best[0] - r) <= 0.04 else "autre"


def _camera(r: dict) -> str:
    mk, md = (r.get("make") or "").strip(), (r.get("model") or "").strip()
    if not md:
        return mk
    if mk and md.lower().startswith(mk.split()[0].lower()):     # évite « Canon Canon EOS 450D »
        return md
    return f"{mk} {md}".strip()


def facets(r: dict) -> dict:
    """Facettes d'un enregistrement (calculées une fois puis gardées dans r["_f"])."""
    f = r.get("_f")
    if f is not None:
        return f
    f = {}
    name = r.get("filename") or ""
    e = os.path.splitext(name)[1].lower()
    f["ext"] = e.lstrip(".").upper() or "(sans)"
    video = (r.get("media_type") or "").lower() == "movie" or e in VIDEO_EXTS
    f["kind"] = "Vidéo" if video else "Photo"
    f["raw"] = e in RAW_EXTS
    d = None
    ts = r.get("date")
    if ts is not None:
        try:
            d = storage.local_datetime(ts)
            if d.year < 1900 or d.year > _dt.date.today().year + 1:
                d = None
        except (OverflowError, OSError, ValueError):
            d = None
    if d is not None:
        f["year"], f["month"], f["weekday"], f["hour"] = d.year, d.month, d.weekday(), d.hour
        f["ts"] = float(ts)
    size = r.get("file_size") or r.get("size")
    if size:
        f["bytes"] = int(size)
        f["size"] = bucket(size, SIZE_BUCKETS)
    if r.get("place"):
        f["place"] = r["place"]
    if r.get("status") == "ok":
        f["analysed"] = "analysée"
        f["exif"] = "avec EXIF" if r.get("has_exif") else "sans EXIF"
        f["gps"] = "géolocalisée" if r.get("gps_lat") is not None else "sans GPS"
        w, h = r.get("width"), r.get("height")
        if w and h:
            f["dim"] = f"{w} × {h}"
            f["orientation"] = "paysage" if w > h * 1.02 else ("portrait" if h > w * 1.02 else "carré")
            f["ratio"] = _ratio(w, h)
        cam = _camera(r)
        if cam:
            f["camera"] = cam
        if r.get("lens"):
            f["lens"] = str(r["lens"]).strip()
        for key, value, buckets in (("iso", r.get("iso"), ISO_BUCKETS),
                                    ("focal", r.get("focal35") or r.get("focal"), FOCAL_BUCKETS),
                                    ("aperture", r.get("aperture"), APERTURE_BUCKETS),
                                    ("exposure", r.get("exposure"), EXPOSURE_BUCKETS)):
            b = bucket(value, buckets)
            if b:
                f[key] = b
        if r.get("taken"):
            f["taken"] = float(r["taken"])
    else:
        f["analysed"] = "pas analysée"
    r["_f"] = f
    return f


def matches(r: dict, filters: Iterable[tuple]) -> bool:
    f = facets(r)
    return all(f.get(k) == v for k, v in filters)


def _rows(counter: Counter, facet: str, order=None, labels=None, limit: Optional[int] = None) -> list[dict]:
    if order is not None:
        keys = [k for k in order if counter.get(k)]
    else:
        keys = [k for k, _n in counter.most_common(limit)]
    return [{"label": labels(k) if labels else str(k), "value": counter[k], "flt": [(facet, k)]} for k in keys]


def _percentile(sorted_values: list, p: float) -> float:
    if not sorted_values:
        return 0.0
    k = (len(sorted_values) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)


def prepare(records: list) -> dict:
    """Calcule une fois, sur toute la source, les facettes et les marques globales : doublons exacts
    (même SHA-256), rafales (même appareil et mêmes dimensions, 3 vues ou plus à 2 s d'écart au plus),
    paires RAW + JPEG (même dossier et même nom), dates à vérifier (années isolées). Ces marques restent
    valables quand l'écran est filtré."""
    by_sha = defaultdict(list)
    burst_groups = defaultdict(list)
    pairs = defaultdict(dict)
    years = Counter()
    for i, r in enumerate(records):
        f = facets(r)
        for key in ("dup", "burst", "burst_id", "rawpair", "suspect"):
            f.pop(key, None)
        if f.get("year") is not None:
            years[f["year"]] += 1
        sha = r.get("sha256")
        if sha:
            by_sha[sha].append(i)
        if f.get("camera") and f.get("dim") and (f.get("taken") or f.get("ts")):
            burst_groups[(f["camera"], f["dim"])].append((f.get("taken") or f["ts"], i))
        path = r.get("path") or r.get("filename") or ""
        if path:
            stem, e = os.path.splitext(path)
            e = e.lower()
            if f["raw"]:
                pairs[stem.lower()]["raw"] = i
            elif e in (".jpg", ".jpeg", ".heic"):
                pairs[stem.lower()]["jpg"] = i
    for ids in by_sha.values():
        if len(ids) > 1:
            for j in ids:
                facets(records[j])["dup"] = "oui"
    burst_no = 0

    def flush(run):
        nonlocal burst_no
        if len(run) >= 3:
            burst_no += 1
            for _t, j in run:
                f = facets(records[j])
                f["burst"], f["burst_id"] = "oui", burst_no
    for items in burst_groups.values():
        if len(items) < 2:
            continue
        items.sort()
        run = [items[0]]
        for prev, cur in zip(items, items[1:]):
            if cur[0] - prev[0] <= BURST_SECONDS:
                run.append(cur)
            else:
                flush(run)
                run = [cur]
        flush(run)
    for p in pairs.values():
        if "raw" in p and "jpg" in p:
            facets(records[p["raw"]])["rawpair"] = "oui"
            facets(records[p["jpg"]])["rawpair"] = "oui"
    ys = sorted(years)
    threshold = max(3, len(records) * 0.001)
    suspect_years = [y for y in ys if years[y] <= threshold
                     and min((abs(y - o) for o in ys if o != y), default=99) >= 5]
    for r in records:
        f = facets(r)
        if f.get("year") in suspect_years:
            f["suspect"] = "oui"
    return {"suspect_years": suspect_years}


def compute(records: list, extra: Optional[dict] = None, suspect_years: Iterable[int] = ()) -> dict:
    """Statistiques d'une liste d'enregistrements déjà passés par `prepare` (éventuellement filtrée).
    `extra` : informations sur l'analyse (dernière analyse, photos à analyser) recopiées telles quelles."""
    suspect_years = list(suspect_years)
    n = len(records)
    c = defaultdict(Counter)               # facette → compteur
    year_bytes, year_gps, cam_bytes = Counter(), Counter(), Counter()
    heat = Counter()
    ym = Counter()
    cam_lens = Counter()
    cam_year = defaultdict(Counter)
    sizes: list = []
    biggest: list = []
    by_sha = defaultdict(list)
    burst_ids = set()
    raw_pairs = raw_pair_bytes = jpg_pair_bytes = 0
    for i, r in enumerate(records):
        f = facets(r)
        for key in ("kind", "ext", "year", "month", "weekday", "dim", "orientation", "ratio", "camera", "lens",
                    "iso", "focal", "aperture", "exposure", "size", "place", "gps", "exif", "analysed",
                    "dup", "burst", "rawpair", "suspect"):
            v = f.get(key)
            if v is not None:
                c[key][v] += 1
        if f["raw"]:
            c["raw"][True] += 1
        y = f.get("year")
        b = f.get("bytes")
        if y is not None:
            ym[(y, f["month"])] += 1
            heat[(f["weekday"], f["hour"])] += 1
            if b:
                year_bytes[y] += b
            if f.get("gps") == "géolocalisée":
                year_gps[y] += 1
            if f.get("camera"):
                cam_year[y][f["camera"]] += 1
        if b:
            sizes.append(b)
            if f.get("camera"):
                cam_bytes[f["camera"]] += b
            biggest.append((b, i))
        if f.get("camera") and f.get("lens"):
            cam_lens[(f["camera"], f["lens"])] += 1
        if f.get("dup") and r.get("sha256"):
            by_sha[r["sha256"]].append(b or 0)
        if f.get("burst_id"):
            burst_ids.add(f["burst_id"])
        if f.get("rawpair"):
            if f["raw"]:
                raw_pairs += 1
                raw_pair_bytes += b or 0
            else:
                jpg_pair_bytes += b or 0
    dup_groups = [g for g in by_sha.values() if len(g) > 1]
    dup_extra = sum(len(g) - 1 for g in dup_groups)
    dup_bytes = sum(sum(g[1:]) for g in dup_groups)
    suspect = c["suspect"].get("oui", 0)
    years = sorted(c["year"])

    # -- périodes sans photos (≥ 6 mois consécutifs, hors dates à vérifier) ------------------------------
    gaps_list = []
    months = sorted(k for k in ym if k[0] not in suspect_years)
    for (y0, m0), (y1, m1) in zip(months, months[1:]):
        span = (y1 * 12 + m1) - (y0 * 12 + m0) - 1
        if span >= 6:
            sy, sm = divmod(y0 * 12 + m0, 12)          # mois suivant (sm de 0 à 11)
            ey, em = divmod(y1 * 12 + m1 - 2, 12)
            gaps_list.append({"label": f"{MONTHS_LONG[sm]} {sy} – {MONTHS_LONG[em]} {ey}", "months": span})
    gaps_list.sort(key=lambda g: -g["months"])

    sizes.sort()
    total_size = sum(sizes)
    biggest.sort(reverse=True)
    analysed = c["analysed"].get("analysée", 0)
    videos = c["kind"].get("Vidéo", 0)
    with_lens = sum(c["lens"].values())
    with_dims = sum(c["dim"].values())
    gps = c["gps"].get("géolocalisée", 0)
    with_exif = c["exif"].get("avec EXIF", 0)

    ok_years = [y for y in years if y not in suspect_years]
    year_keys = list(range(ok_years[0], ok_years[-1] + 1)) if ok_years else []
    charts = {
        "years": [{"label": str(y), "value": c["year"].get(y, 0), "sub": year_gps.get(y, 0), "flt": [("year", y)]}
                  for y in year_keys],
        "year_bytes": [{"label": str(y), "value": year_bytes.get(y, 0), "flt": [("year", y)]} for y in year_keys],
        "months": [{"label": MONTHS_SHORT[m - 1], "value": c["month"].get(m, 0), "flt": [("month", m)]}
                   for m in range(1, 13)],
        "weekdays": [{"label": WEEKDAYS_LONG[d], "value": c["weekday"].get(d, 0), "flt": [("weekday", d)]}
                     for d in range(7)],
        "ext_photos": [r for r in _rows(c["ext"], "ext") if r["flt"][0][1] not in VIDEO_EXT_LABELS],
        "ext_videos": [r for r in _rows(c["ext"], "ext") if r["flt"][0][1] in VIDEO_EXT_LABELS],
        "dimensions": _rows(c["dim"], "dim", limit=12),
        "orientation": _rows(c["orientation"], "orientation", order=("paysage", "portrait", "carré")),
        "ratio": _rows(c["ratio"], "ratio", order=[lbl for _r, lbl in RATIOS] + ["panoramique", "autre"]),
        "cameras": _rows(c["camera"], "camera", limit=15),
        "camera_bytes": [{"label": k, "value": v, "flt": [("camera", k)]} for k, v in cam_bytes.most_common(15)],
        "lenses": _rows(c["lens"], "lens", limit=15),
        "iso": _rows(c["iso"], "iso", order=[lbl for _a, _b, lbl in ISO_BUCKETS]),
        "focal": _rows(c["focal"], "focal", order=[lbl for _a, _b, lbl in FOCAL_BUCKETS]),
        "aperture": _rows(c["aperture"], "aperture", order=[lbl for _a, _b, lbl in APERTURE_BUCKETS]),
        "exposure": _rows(c["exposure"], "exposure", order=[lbl for _a, _b, lbl in EXPOSURE_BUCKETS]),
        "sizes": _rows(c["size"], "size", order=[lbl for _a, _b, lbl in SIZE_BUCKETS]),
        "places": _rows(c["place"], "place", limit=15),
        "main_camera": [],
        "biggest": [{"label": records[i].get("filename") or "?", "value": b, "flt": [("file", i)]}
                    for b, i in biggest[:10]],
    }
    for y in year_keys:
        if cam_year.get(y):
            cam, k = cam_year[y].most_common(1)[0]
            tot = sum(cam_year[y].values())
            charts["main_camera"].append({"label": f"{y} · {cam}", "value": k, "share": k / tot,
                                          "flt": [("year", y), ("camera", cam)]})
    top_cams = [k for k, _v in c["camera"].most_common(8)]
    top_lenses = [k for k, _v in c["lens"].most_common(6)]
    matrix = {"rows": top_cams, "cols": top_lenses,
              "cells": [[cam_lens.get((a, b), 0) for b in top_lenses] for a in top_cams]}
    return {
        "total": n, "photos": n - videos, "videos": videos, "raw": c["raw"].get(True, 0),
        "size_known": len(sizes), "size_unknown": n - len(sizes), "size_total": total_size,
        "size_avg": (total_size / len(sizes)) if sizes else 0,
        "size_median": _percentile(sizes, 0.5), "size_p90": _percentile(sizes, 0.9),
        "analysed": analysed, "with_exif": with_exif, "without_exif": analysed - with_exif,
        "gps": gps, "gps_pct": (100.0 * gps / analysed) if analysed else 0.0,
        "with_lens": with_lens, "with_dims": with_dims,
        "no_date": n - sum(c["year"].values()), "suspect": suspect, "suspect_years": suspect_years,
        "first_year": ok_years[0] if ok_years else None,
        "last_year": max(years, default=None),
        "gaps": gaps_list[:12],
        "dup_groups": len(dup_groups), "dup_extra": dup_extra, "dup_bytes": dup_bytes,
        "hashed": sum(1 for r in records if r.get("sha256")),
        "bursts": len(burst_ids), "burst_photos": c["burst"].get("oui", 0),
        "raw_pairs": raw_pairs, "raw_pair_bytes": raw_pair_bytes, "jpg_pair_bytes": jpg_pair_bytes,
        "charts": charts, "heat": dict(heat), "matrix": matrix,
        "extra": dict(extra or {}),
    }


def format_bytes(n: float) -> str:
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if n < 1024 or unit == "To":
            return f"{n:.0f} {unit}" if unit == "o" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return str(n)


# -- export d'un instantané ----------------------------------------------------------------------------

CHART_TITLES = [
    ("years", "Photos par année"), ("year_bytes", "Volume par année (octets)"), ("months", "Photos par mois"),
    ("weekdays", "Photos par jour de la semaine"), ("ext_photos", "Extensions des photos"),
    ("ext_videos", "Extensions des vidéos"), ("dimensions", "Dimensions"), ("orientation", "Orientation"),
    ("ratio", "Format"), ("cameras", "Appareils"), ("camera_bytes", "Volume par appareil (octets)"),
    ("lenses", "Objectifs"), ("main_camera", "Appareil principal par année"), ("iso", "Sensibilité ISO"),
    ("focal", "Focales"), ("aperture", "Ouvertures"), ("exposure", "Vitesses"), ("sizes", "Tailles de fichier"),
    ("places", "Lieux"), ("biggest", "Plus gros fichiers (octets)"),
]
SUMMARY_KEYS = [
    ("total", "Photos et vidéos"), ("photos", "Photos"), ("videos", "Vidéos"), ("raw", "Fichiers RAW"),
    ("size_total", "Taille totale connue (octets)"), ("size_unknown", "Fichiers sans taille connue"),
    ("size_median", "Taille médiane (octets)"), ("size_p90", "Taille P90 (octets)"),
    ("analysed", "Photos analysées"), ("with_exif", "Avec EXIF"), ("gps", "Géolocalisées"),
    ("with_lens", "Avec objectif connu"), ("no_date", "Sans date exploitable"), ("suspect", "Dates à vérifier"),
    ("dup_extra", "Copies en double (exactes)"), ("dup_bytes", "Espace des doubles (octets)"),
    ("bursts", "Rafales"), ("burst_photos", "Photos en rafale"), ("raw_pairs", "Paires RAW + JPEG"),
    ("raw_pair_bytes", "Espace des RAW appariés (octets)"),
]


def snapshot(s: dict, title: str) -> dict:
    """Instantané exportable (sans les données internes de filtrage)."""
    return {
        "titre": title, "date": _dt.datetime.now().isoformat(timespec="seconds"),
        "résumé": {label: round(s.get(key, 0)) if isinstance(s.get(key), float) else s.get(key)
                   for key, label in SUMMARY_KEYS},
        "graphiques": {label: [{"libellé": r["label"], "valeur": r["value"]} for r in s["charts"].get(key, [])]
                       for key, label in CHART_TITLES},
        "périodes sans photos": [{"période": g["label"], "mois": g["months"]} for g in s.get("gaps", [])],
    }


def export_text(s: dict, fmt: str, title: str) -> str:
    snap = snapshot(s, title)
    if fmt == "json":
        return json.dumps(snap, ensure_ascii=False, indent=2) + "\n"
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["section", "libellé", "valeur"])
        for k, v in snap["résumé"].items():
            w.writerow(["Résumé", k, v])
        for section, rows in snap["graphiques"].items():
            for r in rows:
                w.writerow([section, r["libellé"], r["valeur"]])
        for g in snap["périodes sans photos"]:
            w.writerow(["Périodes sans photos", g["période"], g["mois"]])
        return buf.getvalue()
    out = [f"# {title}", "", f"Instantané du {snap['date'].replace('T', ' à ')}", "", "## Résumé", "",
           "| Indicateur | Valeur |", "|---|---:|"]
    out += [f"| {k} | {v} |" for k, v in snap["résumé"].items()]
    for section, rows in snap["graphiques"].items():
        if not rows:
            continue
        out += ["", f"## {section}", "", "| Libellé | Valeur |", "|---|---:|"]
        out += [f"| {str(r['libellé']).replace('|', '/')} | {r['valeur']} |" for r in rows]
    if snap["périodes sans photos"]:
        out += ["", "## Périodes sans photos", "", "| Période | Mois |", "|---|---:|"]
        out += [f"| {g['période']} | {g['mois']} |" for g in snap["périodes sans photos"]]
    return "\n".join(out) + "\n"
