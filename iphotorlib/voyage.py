"""Voyages (V4) : journées, arrêts et distances d'un ensemble de photos, sans Tk et sans accès disque.

Calcul repris de la carte (`GeoWindow._build_route`, 2.13), qui l'utilise désormais aussi :
- une journée par date locale de prise de vue ;
- dans chaque journée, les photos géolocalisées consécutives proches (STOP_M mètres) et rapprochées
  dans le temps (STOP_GAP secondes) forment un ARRÊT ; les arrêts proches forment une « ville » ;
- distance = somme des distances à vol d'oiseau entre arrêts successifs (jamais une distance routière).
Les photos SANS coordonnées restent dans leur journée, dans l'ordre chronologique, mais ne sont
jamais positionnées ; les photos sans date forment une section « Sans date » à la fin.

Entrée : des dicts {"ts": horodatage Unix ou None, "lat": …, "lon": …, …} (autres clés conservées).
"""

from __future__ import annotations

import datetime as _dt
from typing import Iterable, Optional

from . import geo, storage

STOP_M = 50             # arrêt : photos à moins de 50 m l'une de l'autre…
STOP_GAP = 30 * 60      # … et à moins de 30 min d'écart
TOWN_KM = 1.5           # vue éloignée : arrêts fusionnés à l'échelle d'une ville

MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre")
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def aggregate(items: list, max_km: float, max_gap: Optional[float]) -> list:
    """Regroupe des éléments consécutifs proches (et rapprochés dans le temps) en arrêts.
    Élément : {"lat", "lon", "n", "t0", "t1", "pts", (facultatif) "mx", "my"} ; les coordonnées d'un
    arrêt sont la moyenne pondérée de ses éléments."""
    out = []
    for it in items:
        cur = out[-1] if out else None
        if cur is not None and geo.distance_km(cur["lat"], cur["lon"], it["lat"], it["lon"]) <= max_km and \
                (max_gap is None or it["t0"] - cur["t1"] <= max_gap):
            n0, n1 = cur["n"], it["n"]
            for k in ("lat", "lon", "mx", "my"):
                if k in cur and k in it:
                    cur[k] = (cur[k] * n0 + it[k] * n1) / (n0 + n1)
            cur["n"] = n0 + n1
            cur["t1"] = it["t1"]
            cur["pts"] += it["pts"]
        else:
            out.append(dict(it, pts=list(it["pts"])))
    return out


def day_of(ts: Optional[float]) -> Optional[tuple]:
    if ts is None:
        return None
    try:
        d = storage.local_datetime(ts)
    except (OverflowError, OSError, ValueError):
        return None
    if d.year < 1900:
        return None
    return (d.year, d.month, d.day)


def day_label(day: Optional[tuple], weekday: bool = True) -> str:
    """« samedi 3 juillet 2010 » (ou « Sans date »)."""
    if not day:
        return "Sans date"
    d = _dt.date(*day)
    txt = f"{d.day}{'er' if d.day == 1 else ''} {MONTHS[d.month - 1]} {d.year}"
    return f"{WEEKDAYS[d.weekday()]} {txt}" if weekday else txt


def day_iso(day: Optional[tuple]) -> str:
    return f"{day[0]:04d}-{day[1]:02d}-{day[2]:02d}" if day else ""


def has_gps(p: dict) -> bool:
    return p.get("lat") is not None and p.get("lon") is not None


def stops_of(photos: list[dict]) -> list[dict]:
    """Arrêts d'une journée (photos géolocalisées, dans l'ordre chronologique)."""
    items = [{"lat": p["lat"], "lon": p["lon"], "n": 1, "t0": p["ts"], "t1": p["ts"], "pts": [p]}
             for p in photos if has_gps(p) and p.get("ts") is not None]
    return aggregate(items, STOP_M / 1000.0, STOP_GAP)


def distance(stops: list[dict]) -> float:
    return sum(geo.distance_km(a["lat"], a["lon"], b["lat"], b["lon"]) for a, b in zip(stops, stops[1:]))


def build_days(photos: Iterable[dict]) -> list[dict]:
    """Journées d'un voyage : [{"n", "day", "iso", "label", "photos", "stops", "towns", "km", "gps"}].
    L'ordre des photos donné en entrée est conservé à l'intérieur d'une journée (ordre choisi par
    l'utilisateur) ; les journées sont dans l'ordre chronologique ; « Sans date » en dernier."""
    days: dict = {}
    undated = []
    for p in photos:
        d = day_of(p.get("ts"))
        if d is None:
            undated.append(p)
        else:
            days.setdefault(d, []).append(p)
    out = []
    first = min(days) if days else None
    for day, pts in sorted(days.items()):
        n = (_dt.date(*day) - _dt.date(*first)).days + 1      # numéro selon le calendrier : jour 3 = 3e jour
        chrono = sorted(pts, key=lambda p: p["ts"])
        stops = stops_of(chrono)
        out.append({"n": n, "day": day, "iso": day_iso(day), "label": day_label(day), "photos": pts,
                    "stops": stops, "towns": aggregate(stops, TOWN_KM, None), "km": distance(stops),
                    "gps": sum(1 for p in pts if has_gps(p))})
    if undated:
        out.append({"n": None, "day": None, "iso": "", "label": "Sans date", "photos": undated, "stops": [],
                    "towns": [], "km": 0.0, "gps": sum(1 for p in undated if has_gps(p))})
    return out


def summary(days: list[dict]) -> dict:
    dated = [d for d in days if d["day"]]
    return {"days": len(dated), "photos": sum(len(d["photos"]) for d in days),
            "gps": sum(d["gps"] for d in days), "km": sum(d["km"] for d in days),
            "stops": sum(len(d["stops"]) for d in days),
            "start": dated[0]["day"] if dated else None, "end": dated[-1]["day"] if dated else None}


def period_label(s: dict) -> str:
    """« du 3 au 12 juillet 2010 », « le 3 juillet 2010 » ou « dates inconnues »."""
    a, b = s.get("start"), s.get("end")
    if not a:
        return "dates inconnues"
    if a == b:
        return "le " + day_label(a, weekday=False)
    if a[0] == b[0] and a[1] == b[1]:
        return f"du {a[2]}{'er' if a[2] == 1 else ''} au {day_label(b, weekday=False)}"
    if a[0] == b[0]:
        return f"du {a[2]}{'er' if a[2] == 1 else ''} {MONTHS[a[1] - 1]} au {day_label(b, weekday=False)}"
    return f"du {day_label(a, weekday=False)} au {day_label(b, weekday=False)}"


def km_label(km: float) -> str:
    if km <= 0:
        return ""
    return (f"≈ {km:.1f} km" if km < 10 else f"≈ {km:.0f} km").replace(".", ",") + " à vol d'oiseau"


def exif_line(m: dict) -> str:
    """Réglages lisibles d'une photo (index des métadonnées) : « Canon EOS 450D · 50 mm · f/2,8 · 1/125 s ·
    ISO 200 » ; chaîne vide si rien n'est connu."""
    if not m:
        return ""
    out = []
    mk, md = (m.get("make") or "").strip(), (m.get("model") or "").strip()
    cam = md if (md and mk and md.lower().startswith(mk.split()[0].lower())) else f"{mk} {md}".strip()
    if cam:
        out.append(cam)
    f = m.get("focal35") or m.get("focal")
    if f:
        out.append(f"{f:.0f} mm")
    if m.get("aperture"):
        out.append(f"f/{m['aperture']:.1f}".replace(".0", "").replace(".", ","))
    e = m.get("exposure")
    if e:
        out.append(f"1/{round(1 / e)} s" if e < 1 else f"{e:.1f} s".replace(".0", "").replace(".", ","))
    if m.get("iso"):
        out.append(f"ISO {m['iso']}")
    return " · ".join(out)
