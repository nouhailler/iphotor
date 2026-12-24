"""Explorateur EXIF (V4) : analyses des réglages de prise de vue, sans Tk et sans accès disque.

Entrée : les enregistrements des statistiques (`MainWindow.build_records(..., for_stats=True)`), qui
réunissent l'index des photos et l'index local des métadonnées. Aucune valeur n'est estimée : une
donnée absente reste « inconnue » et la couverture de chaque champ est toujours donnée.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Optional

from . import stats as statlib
from .metadata import EXPOSURE_PROGRAMS

# (clé, libellé, ordre naturel des valeurs ou None = par fréquence)
DIMENSIONS = [
    ("camera", "Appareils", None),
    ("lens", "Objectifs", None),
    ("lens_make", "Fabricants d'objectifs", None),
    ("focal", "Focales", [b[2] for b in statlib.FOCAL_BUCKETS]),
    ("aperture", "Ouvertures", [b[2] for b in statlib.APERTURE_BUCKETS]),
    ("iso", "Sensibilité ISO", [b[2] for b in statlib.ISO_BUCKETS]),
    ("exposure", "Vitesses d'obturation", [b[2] for b in statlib.EXPOSURE_BUCKETS]),
    ("flash", "Flash", ["Déclenché", "Non déclenché"]),
    ("program", "Programmes d'exposition", [EXPOSURE_PROGRAMS[k] for k in sorted(EXPOSURE_PROGRAMS)]),
]
DIM_LABELS = {k: lbl for k, lbl, _o in DIMENSIONS}
DIM_ORDER = {k: o for k, _l, o in DIMENSIONS}
# Dimensions comparées entre deux valeurs (ex. deux appareils) : réglages typiques.
COMPARE_DIMS = ("focal", "aperture", "iso", "exposure", "flash")


def analysed(records: Iterable[dict]) -> list[dict]:
    """Photos dont les métadonnées ont été lues (vidéos et photos non analysées exclues)."""
    return [r for r in records if r.get("status") == "ok"]


def value(r: dict, dim: str) -> Optional[str]:
    """Valeur (libellé) d'une photo pour une dimension, ou None si inconnue."""
    if dim in ("camera", "lens", "focal", "aperture", "iso", "exposure"):
        return statlib.facets(r).get(dim)
    if dim == "lens_make":
        v = (r.get("lens_make") or "").strip()
        return v or None
    if dim == "flash":
        f = r.get("flash")
        return None if f is None else ("Déclenché" if f else "Non déclenché")
    if dim == "program":
        p = r.get("exposure_program")
        return EXPOSURE_PROGRAMS.get(p) if p else None      # 0 = « non défini » : inconnu
    raise KeyError(dim)


def _year(r: dict) -> Optional[int]:
    return statlib.facets(r).get("year")


def coverage(records: list[dict]) -> list[dict]:
    """Couverture de chaque champ : {dim, label, known, total, pct} sur les photos analysées."""
    rows = analysed(records)
    n = len(rows)
    out = []
    for dim, label, _o in DIMENSIONS:
        k = sum(1 for r in rows if value(r, dim) is not None)
        out.append({"dim": dim, "label": label, "known": k, "total": n, "pct": round(100 * k / n) if n else 0})
    return out


def explore(records: list[dict], dim: str, limit: int = 40) -> dict:
    """Répartition d'une dimension : lignes {label, count, pct, first, last, years{année: n}},
    plus la couverture et les années présentes. first / last : horodatages Unix (date de la photo)."""
    rows = analysed(records)
    counts: Counter = Counter()
    first: dict = {}
    last: dict = {}
    years: dict = {}
    known = 0
    for r in rows:
        v = value(r, dim)
        if v is None:
            continue
        known += 1
        counts[v] += 1
        ts = statlib.facets(r).get("ts")
        if ts is not None:
            if v not in first or ts < first[v]:
                first[v] = ts
            if v not in last or ts > last[v]:
                last[v] = ts
        y = _year(r)
        if y is not None:
            years.setdefault(v, Counter())[y] += 1
    order = DIM_ORDER.get(dim)
    if order:
        labels = [lbl for lbl in order if counts.get(lbl)]
    else:
        labels = [lbl for lbl, _n in counts.most_common(limit)]
    out = [{"label": lbl, "count": counts[lbl], "pct": round(100 * counts[lbl] / known, 1) if known else 0,
            "first": first.get(lbl), "last": last.get(lbl), "years": dict(years.get(lbl, {}))}
           for lbl in labels]
    all_years = sorted({y for c in years.values() for y in c})
    return {"dim": dim, "label": DIM_LABELS[dim], "rows": out, "known": known, "analysed": len(rows),
            "others": sum(counts.values()) - sum(r["count"] for r in out), "years": all_years}


def evolution(result: dict, top: int = 6) -> dict:
    """Part (%) de chaque valeur principale, année par année : {"years": [...], "series": [(libellé, [%…])]}.
    Les années sans aucune donnée connue sont omises."""
    years = result["years"]
    rows = sorted(result["rows"], key=lambda r: -r["count"])[:top]
    totals = Counter()
    for r in result["rows"]:
        for y, n in r["years"].items():
            totals[y] += n
    years = [y for y in years if totals[y]]
    series = [(r["label"], [round(100 * r["years"].get(y, 0) / totals[y], 1) for y in years]) for r in rows]
    return {"years": years, "series": series, "totals": [totals[y] for y in years]}


def matching(records: list[dict], dim: str, label: str) -> list[dict]:
    """Enregistrements dont la valeur pour dim est label (clic → photos)."""
    return [r for r in analysed(records) if value(r, dim) == label]


def compare(records: list[dict], dim: str, a: str, b: str) -> dict:
    """Comparaison de deux valeurs d'une dimension (ex. deux appareils) : effectifs, période d'usage et
    répartition des réglages typiques (COMPARE_DIMS) pour chacune."""
    out = {"dim": dim, "a": a, "b": b, "sides": {}}
    for side in (a, b):
        recs = matching(records, dim, side)
        ts = [statlib.facets(r).get("ts") for r in recs]
        ts = [t for t in ts if t is not None]
        detail = {}
        for d in COMPARE_DIMS:
            if d == dim:
                continue
            res = explore(recs, d, limit=8)
            detail[d] = {"rows": res["rows"], "known": res["known"]}
        out["sides"][side] = {"count": len(recs), "first": min(ts) if ts else None, "last": max(ts) if ts else None,
                              "detail": detail}
    return out
