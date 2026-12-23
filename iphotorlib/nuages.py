"""Nuages de mots-clés et de commentaires (2.9).

Sans Tkinter. Lit l'index local d'une bibliothèque (jamais la bibliothèque elle-même) et enregistre dans
un fichier à part du cache, ``nuages.sqlite3`` :

- les **commentaires uniques** : chaque commentaire, pris comme un tout (espaces normalisés), n'est
  enregistré qu'une fois, avec la liste des photos qui le portent ;
- les **mots** des titres des photos et des noms d'événements, avec les photos où ils apparaissent.

Les commentaires ne sont jamais découpés en mots : longs et souvent répétés, ils fausseraient le nuage.
Les tags (iphotor et mots-clés Apple) changent sans que l'index change : ils sont ajoutés au nuage par
l'application, à l'ouverture de la fenêtre, avec ``merge_terms``.

Le fichier est reconstruit quand l'index change (signature : taille et date de l'index).
"""

from __future__ import annotations

import math
import os
import re
import sqlite3
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, Optional

STORE_NAME = "nuages.sqlite3"
STORE_VERSION = "1"
MIN_WORD = 3

SCHEMA = """
CREATE TABLE info (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE comments (id INTEGER PRIMARY KEY, text TEXT NOT NULL, norm TEXT UNIQUE NOT NULL, n INTEGER);
CREATE TABLE comment_photos (comment_id INTEGER, photo_id INTEGER, PRIMARY KEY (comment_id, photo_id))
    WITHOUT ROWID;
CREATE TABLE words (norm TEXT PRIMARY KEY, label TEXT NOT NULL, n INTEGER) WITHOUT ROWID;
CREATE TABLE word_photos (norm TEXT, photo_id INTEGER, PRIMARY KEY (norm, photo_id)) WITHOUT ROWID;
"""

# Mots outils (français, anglais) et mots sans intérêt dans des titres de photos
STOPWORDS = set("""
les des une un le la du de et en au aux pour par sur sous dans avec sans chez entre vers est sont
etait ces cet cette ses son sa mes mon ma tes ton ta nos notre vos votre leur leurs qui que quoi
dont ou mais donc car pas plus tres bien tout tous toute toutes nous vous ils elles elle lui eux
the and for with from this that those these are was were our your their his her its not but all
into onto over under out off about after before then than
img dsc dscn dscf pict photo photos image images picture pictures copy copie sans titre untitled
jpg jpeg png heic mov mp4 avi raw crw cr2 nef tif tiff
""".split())

_WORD_RE = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)
_SPACES = re.compile(r"\s+")
_ELISION = re.compile(r"^(?:[ldjmnstc]|qu|jusqu|lorsqu|puisqu)['’]", re.IGNORECASE)


def normalize(value: str) -> str:
    """Minuscules, sans accents (même règle que la recherche d'iphotor)."""
    if not value:
        return ""
    value = unicodedata.normalize("NFKD", value.replace("\xa0", " "))
    return "".join(c for c in value if not unicodedata.combining(c)).casefold()


def clean_comment(text: Optional[str]) -> str:
    """Commentaire pris comme un tout : espaces normalisés ; vide s'il n'y a rien."""
    return _SPACES.sub(" ", (text or "").replace("\xa0", " ")).strip()


def words_of(text: Optional[str]) -> list[str]:
    """Mots d'un titre ou d'un nom d'événement : lettres seulement, au moins 3, sans mots outils.

    Les jetons qui contiennent un chiffre (IMG_1234, PICT0437, 2015) sont écartés par l'expression elle-même.
    """
    out = []
    for m in _WORD_RE.finditer(text or ""):
        w = _ELISION.sub("", m.group(0)).strip("'’-")
        if len(w) < MIN_WORD:
            continue
        if normalize(w) in STOPWORDS:
            continue
        out.append(w)
    return out


def _is_filename_title(caption: str, filename: str) -> bool:
    """iPhoto donne souvent le nom du fichier comme titre : ce n'est pas un vrai titre."""
    if not caption:
        return True
    stem = os.path.splitext(filename or "")[0]
    c = normalize(caption).strip()
    return bool(stem) and c in (normalize(stem), normalize(filename or ""))


def index_signature(index_path: str) -> str:
    st = os.stat(index_path)
    return f"{STORE_VERSION}:{st.st_size}:{int(st.st_mtime)}"


def store_is_current(store_path: str, index_path: str) -> bool:
    if not os.path.isfile(store_path):
        return False
    try:
        con = sqlite3.connect(f"file:{store_path}?mode=ro", uri=True)
        try:
            row = con.execute("SELECT value FROM info WHERE key = 'signature'").fetchone()
        finally:
            con.close()
        return bool(row) and row[0] == index_signature(index_path)
    except (sqlite3.Error, OSError):
        return False


def build_store(index_uri: str, index_path: str, store_path: str) -> dict:
    """Lit l'index (en lecture seule) et écrit le fichier des nuages ; renvoie un bilan.

    ``index_uri`` : URI SQLite en lecture seule de l'index ; ``store_path`` : fichier à écrire, qui doit
    se trouver dans le cache (l'appelant le vérifie avec son garde-fou de lecture seule).
    """
    comments: dict[str, list] = {}        # norm -> [texte affiché, set(ids)]
    words: dict[str, list] = {}           # norm -> [{forme: nombre}, set(ids)]
    src = sqlite3.connect(index_uri, uri=True)
    try:
        rows = src.execute("SELECT id, caption, comment, filename, event_name FROM photos")
        for pid, caption, comment, filename, event in rows:
            c = clean_comment(comment)
            if c and normalize(c) != normalize(clean_comment(caption)):
                entry = comments.setdefault(normalize(c), [c, set()])
                entry[1].add(pid)
            found = []
            if not _is_filename_title(caption or "", filename or ""):
                found += words_of(caption)
            found += words_of(event)
            for w in found:
                entry = words.setdefault(normalize(w), [{}, set()])
                entry[0][w] = entry[0].get(w, 0) + 1
                entry[1].add(pid)
    finally:
        src.close()

    tmp = f"{store_path}.{os.getpid()}.part"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    try:
        con.executescript(SCHEMA)
        with con:
            for i, (norm, (text, ids)) in enumerate(sorted(comments.items()), 1):
                con.execute("INSERT INTO comments VALUES (?, ?, ?, ?)", (i, text, norm, len(ids)))
                con.executemany("INSERT INTO comment_photos VALUES (?, ?)", ((i, pid) for pid in ids))
            for norm, (forms, ids) in words.items():
                label = max(forms.items(), key=lambda kv: (kv[1], kv[0][:1].isupper(), kv[0]))[0]
                con.execute("INSERT INTO words VALUES (?, ?, ?)", (norm, label, len(ids)))
                con.executemany("INSERT INTO word_photos VALUES (?, ?)", ((norm, pid) for pid in ids))
            con.execute("INSERT INTO info VALUES ('signature', ?)", (index_signature(index_path),))
    finally:
        con.close()
    os.replace(tmp, store_path)
    return {"comments": len(comments), "words": len(words),
            "commented_photos": sum(len(v[1]) for v in comments.values())}


# -- lecture -------------------------------------------------------------------------------------

@dataclass
class Term:
    """Entrée du nuage de mots-clés : un mot, un tag, ou les deux (même forme normalisée)."""
    norm: str
    label: str
    ids: set = field(default_factory=set)
    sources: set = field(default_factory=set)     # "mot", "tag", "mot-clé Apple"

    @property
    def count(self) -> int:
        return len(self.ids)


@dataclass
class Comment:
    id: int
    text: str
    count: int


def load_terms(store_path: str) -> dict[str, Term]:
    con = sqlite3.connect(f"file:{store_path}?mode=ro", uri=True)
    try:
        terms = {norm: Term(norm, label, set(), {"mot"}) for norm, label, _n in con.execute("SELECT * FROM words")}
        for norm, pid in con.execute("SELECT norm, photo_id FROM word_photos"):
            t = terms.get(norm)
            if t is not None:
                t.ids.add(pid)
    finally:
        con.close()
    return terms


def merge_terms(terms: dict[str, Term], label: str, ids: Iterable[int], source: str) -> None:
    """Ajoute un tag (ou mot-clé) au nuage ; un tag et un mot de même forme ne font qu'une entrée."""
    label = " ".join((label or "").split())
    if not label:
        return
    norm = normalize(label)
    t = terms.get(norm)
    if t is None:
        t = terms[norm] = Term(norm, label)
    elif "mot" in t.sources and source != "mot":
        t.label = label                       # la graphie du tag l'emporte
    t.ids.update(ids)
    t.sources.add(source)


def load_comments(store_path: str) -> list[Comment]:
    con = sqlite3.connect(f"file:{store_path}?mode=ro", uri=True)
    try:
        return [Comment(i, text, n) for i, text, n in con.execute("SELECT id, text, n FROM comments")]
    finally:
        con.close()


def comment_photo_ids(store_path: str, comment_id: int) -> list[int]:
    con = sqlite3.connect(f"file:{store_path}?mode=ro", uri=True)
    try:
        return [r[0] for r in con.execute("SELECT photo_id FROM comment_photos WHERE comment_id = ?",
                                          (comment_id,))]
    finally:
        con.close()


def weight(count: int, lo: int, hi: int) -> float:
    """Poids entre 0 et 1 (échelle logarithmique) pour la taille du texte dans le nuage."""
    if hi <= lo:
        return 0.5
    return (math.log(count) - math.log(lo)) / (math.log(hi) - math.log(lo))
