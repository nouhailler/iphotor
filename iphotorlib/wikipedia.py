"""Contexte court de Wikipédia pour la première diapo d’une vidéo.

Ce module ne fait aucune requête implicite : l’interface demande un nom de lieu,
confirme l’envoi à Wikipédia, puis appelle ``fetch``. Le résultat relu par
l’utilisateur est enregistré dans un cache JSON local. Les coordonnées GPS,
les photos et les chemins ne sont jamais envoyés.

L’API française est interrogée en texte brut. On conserve les deux premiers
paragraphes (sans les titres de sections), puis on raccourcit le texte pour
qu’il reste lisible sur une diapo. L’URL de l’article est conservée avec lui.
"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

API_URL = "https://fr.wikipedia.org/w/api.php"
CACHE_NAME = "wikipedia.json"
CACHE_VERSION = 1
TIMEOUT = 20
MAX_RESPONSE = 1024 * 1024
MAX_CONTEXT_CHARS = 300
MAX_PARAGRAPHS = 2

_CACHE_LOCK = threading.Lock()


class WikipediaError(RuntimeError):
    """Erreur de réseau, de réponse ou d’article Wikipédia."""


def _key(place: str) -> str:
    return " ".join((place or "").split()).casefold()


def cache_path(cache_dir: str) -> str:
    return os.path.join(cache_dir, CACHE_NAME)


def _read_cache(cache_dir: str) -> dict:
    try:
        with open(cache_path(cache_dir), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, TypeError):
        return {"version": CACHE_VERSION, "places": {}}
    if not isinstance(data, dict) or not isinstance(data.get("places"), dict):
        return {"version": CACHE_VERSION, "places": {}}
    return data


def _valid_entry(entry) -> bool:
    return (isinstance(entry, dict) and bool(str(entry.get("text") or "").strip())
            and bool(str(entry.get("title") or "").strip())
            and bool(str(entry.get("url") or "").strip()))


def load(cache_dir: str, place: str) -> Optional[dict]:
    """Texte déjà relu et mis en cache pour ``place``, ou ``None``."""
    with _CACHE_LOCK:
        entry = _read_cache(cache_dir).get("places", {}).get(_key(place))
        if not _valid_entry(entry):
            return None
        return {k: str(entry.get(k) or "") for k in ("query", "title", "text", "url")}


def save(cache_dir: str, place: str, result: dict) -> None:
    """Enregistre atomiquement un résultat relu dans le cache local."""
    if not _valid_entry(result):
        raise ValueError("Résultat Wikipédia incomplet.")
    entry = {k: str(result.get(k) or "") for k in ("query", "title", "text", "url")}
    entry["query"] = " ".join((place or "").split())
    with _CACHE_LOCK:
        data = _read_cache(cache_dir)
        data["version"] = CACHE_VERSION
        data.setdefault("places", {})[_key(place)] = entry
        os.makedirs(cache_dir, exist_ok=True)
        path = cache_path(cache_dir)
        tmp = path + ".part"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
                f.write("\n")
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


def _paragraphs(extract: str) -> list:
    """Paragraphes du texte brut, sans les titres ``== section ==``."""
    paragraphs, current = [], []
    for raw in (extract or "").splitlines():
        line = raw.strip()
        if re.fullmatch(r"={2,}.*={2,}", line):
            if current:
                paragraphs.append(" ".join(current))
                current = []
            continue
        if line:
            current.append(line)
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return [" ".join(p.split()) for p in paragraphs if p.strip()]


def _shorten(text: str, limit: int = MAX_CONTEXT_CHARS) -> str:
    """Raccourcit sans couper un mot ; privilégie une fin de phrase."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    # Laisser la place de l’ellipse dans la limite.
    candidate = text[:max(1, limit - 2)]
    boundaries = [candidate.rfind(mark) for mark in (". ", "! ", "? ", " ; ")]
    boundary = max(boundaries)
    if boundary >= limit // 2:
        return candidate[:boundary + 1].rstrip() + " …"
    return candidate.rsplit(" ", 1)[0].rstrip(" ,;:") + " …"


def excerpt(extract: str) -> str:
    """Extrait court et lisible : les deux premiers paragraphes au maximum."""
    paragraphs = _paragraphs(extract)
    return _shorten(" ".join(paragraphs[:MAX_PARAGRAPHS]))


def fetch(place: str, user_agent: str) -> dict:
    """Interroge l’API française et renvoie ``query, title, text, url``.

    ``place`` est le seul nom envoyé au serveur. Aucun appel n’est fait par
    ``load`` ou par le rendu de la vidéo.
    """
    place = " ".join((place or "").split())
    if not place:
        raise ValueError("Donnez un nom de lieu.")
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "prop": "extracts|info", "explaintext": "1", "inprop": "url",
        "redirects": "1", "titles": place,
    }
    url = API_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE + 1)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise WikipediaError(f"Wikipédia est injoignable : {exc}") from exc
    if len(raw) > MAX_RESPONSE:
        raise WikipediaError("La réponse de Wikipédia est trop grande.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise WikipediaError("Réponse illisible de Wikipédia.") from exc
    if not isinstance(data, dict):
        raise WikipediaError("Réponse inattendue de Wikipédia.")
    error = data.get("error")
    if error:
        raise WikipediaError(str(error.get("info") if isinstance(error, dict) else error) or "Erreur Wikipédia.")
    query = data.get("query") or {}
    pages = query.get("pages", []) if isinstance(query, dict) else []
    if not isinstance(pages, list):
        pages = []
    page = next((p for p in pages if isinstance(p, dict) and p.get("pageid") and not p.get("missing")), None)
    if page is None:
        raise WikipediaError(f"Aucun article Wikipédia trouvé pour « {place} ».")
    text = excerpt(str(page.get("extract") or ""))
    if not text:
        raise WikipediaError(f"L’article « {place} » ne contient pas de texte exploitable.")
    title = str(page.get("title") or place)
    article_url = str(page.get("fullurl") or
                      "https://fr.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")))
    return {"query": place, "title": title, "text": text, "url": article_url}
