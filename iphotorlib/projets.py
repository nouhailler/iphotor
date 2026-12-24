"""Projets de publication (V4) : carnets de voyages (étape 3) et catalogues (étape 4).

Base personnelle ~/.local/share/iphotor/projets.sqlite3 (schéma versionné, sauvegarde avant
migration, comme collections.sqlite3). Un voyage ne contient que des RÉFÉRENCES de photos (portée,
clé, chemin connu, nom) avec ses propres textes : titre et texte de chaque journée, légende de
chaque photo, photos écartées du carnet. Rien n'est jamais écrit dans les photos ni dans les
bibliothèques ; supprimer un voyage ne supprime aucune photo.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from typing import Callable, Iterable, Optional

from . import storage, voyage as voy

DB_NAME = "projets.sqlite3"

MIGRATIONS = [
    # v0 -> v1 : carnets de voyages
    """
    CREATE TABLE voyages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        options TEXT,                             -- JSON : cartes, EXIF, photos par ligne…
        created REAL, modified REAL
    );
    CREATE TABLE voyage_photos (
        voyage_id INTEGER NOT NULL REFERENCES voyages(id) ON DELETE CASCADE,
        scope TEXT NOT NULL, key TEXT NOT NULL,
        path TEXT, filename TEXT, size INTEGER,
        ts REAL,                                  -- prise de vue, horodatage Unix (journée du carnet)
        lat REAL, lon REAL,                       -- NULL : photo non positionnée (gardée dans sa journée)
        position INTEGER NOT NULL,
        caption TEXT DEFAULT '',                  -- légende du carnet (jamais écrite dans la photo)
        excluded INTEGER DEFAULT 0,               -- écartée du carnet (reste dans le voyage)
        exif TEXT DEFAULT '',                     -- ligne de réglages (appareil, focale…) mémorisée
        PRIMARY KEY (voyage_id, scope, key)
    );
    CREATE INDEX idx_vphotos ON voyage_photos(voyage_id, position);
    CREATE TABLE voyage_jours (
        voyage_id INTEGER NOT NULL REFERENCES voyages(id) ON DELETE CASCADE,
        day TEXT NOT NULL,                        -- AAAA-MM-JJ (« » : sans date)
        title TEXT DEFAULT '', text TEXT DEFAULT '',
        PRIMARY KEY (voyage_id, day)
    );
    """,
    # v1 -> v2 : catalogues (étape 4)
    """
    CREATE TABLE catalogues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        options TEXT,                             -- JSON : modèle, champs, colonnes, orientation…
        created REAL, modified REAL
    );
    CREATE TABLE catalogue_photos (
        catalogue_id INTEGER NOT NULL REFERENCES catalogues(id) ON DELETE CASCADE,
        scope TEXT NOT NULL, key TEXT NOT NULL,
        path TEXT, filename TEXT, size INTEGER,
        ts REAL, lat REAL, lon REAL,
        position INTEGER NOT NULL,                -- ordre choisi par l'utilisateur
        caption TEXT DEFAULT '',                  -- légende du catalogue (jamais écrite dans la photo)
        excluded INTEGER DEFAULT 0,
        info TEXT,                                -- JSON : informations connues à l'ajout (titre, EXIF, lieu…)
        PRIMARY KEY (catalogue_id, scope, key)
    );
    CREATE INDEX idx_cphotos ON catalogue_photos(catalogue_id, position);
    """,
]

DEFAULT_OPTIONS = {"maps": True, "exif": False, "per_row": 2, "stops": True}


def _catalogue_defaults() -> dict:
    from .documents.catalogue import DEFAULT_OPTIONS as CAT
    return dict(CAT)


class Projets:
    def __init__(self, path: Optional[str] = None, protected: Callable[[], Iterable[str]] = lambda: ()):
        self.path = path or os.path.join(storage.data_root(), DB_NAME)
        self.protected = protected
        self._con: Optional[sqlite3.Connection] = None

    @property
    def con(self) -> sqlite3.Connection:
        if self._con is None:
            self._con = storage.open_user_db(self.path, MIGRATIONS, protected=self.protected())
            self._con.execute("PRAGMA foreign_keys = ON")
        return self._con

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None

    # -- voyages ------------------------------------------------------------------------------
    def voyages(self) -> list[dict]:
        rows = self.con.execute(
            "SELECT v.*, (SELECT COUNT(*) FROM voyage_photos p WHERE p.voyage_id = v.id) AS n, "
            "(SELECT MIN(ts) FROM voyage_photos p WHERE p.voyage_id = v.id) AS t0 "
            "FROM voyages v ORDER BY t0 DESC, lower(v.name)")
        return [self._voyage(r) for r in rows]

    def get(self, vid: int) -> Optional[dict]:
        r = self.con.execute("SELECT v.*, (SELECT COUNT(*) FROM voyage_photos p WHERE p.voyage_id = v.id) AS n, "
                             "NULL AS t0 FROM voyages v WHERE id = ?", (vid,)).fetchone()
        return self._voyage(r) if r else None

    @staticmethod
    def _voyage(r) -> dict:
        opts = dict(DEFAULT_OPTIONS)
        if r["options"]:
            try:
                opts.update(json.loads(r["options"]))
            except ValueError:
                pass
        return {"id": r["id"], "name": r["name"], "description": r["description"] or "", "options": opts,
                "count": r["n"], "created": r["created"], "modified": r["modified"]}

    def create(self, name: str, photos: Iterable[dict], description: str = "") -> int:
        """photos : dicts scope, key, path, filename, size, ts, lat, lon (et facultatif caption, exif)."""
        name = name.strip()
        if not name:
            raise ValueError("Le nom du voyage est vide.")
        now = time.time()
        cur = self.con.execute("INSERT INTO voyages (name, description, options, created, modified) "
                               "VALUES (?, ?, ?, ?, ?)", (name, description, json.dumps(DEFAULT_OPTIONS), now, now))
        vid = cur.lastrowid
        self._insert(vid, photos, 0)
        self.con.commit()
        return vid

    def add(self, vid: int, photos: Iterable[dict]) -> int:
        start = self.con.execute("SELECT COALESCE(MAX(position), 0) FROM voyage_photos WHERE voyage_id = ?",
                                 (vid,)).fetchone()[0]
        n = self._insert(vid, photos, start)
        self._touch(vid)
        return n

    def _insert(self, vid: int, photos: Iterable[dict], start: int) -> int:
        rows = sorted(photos, key=lambda p: (p.get("ts") is None, p.get("ts") or 0))
        n = 0
        for p in rows:
            cur = self.con.execute(
                "INSERT OR IGNORE INTO voyage_photos (voyage_id, scope, key, path, filename, size, ts, lat, lon, "
                "position, caption, exif) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (vid, p["scope"], p["key"], p.get("path", ""), p.get("filename", ""), int(p.get("size") or 0),
                 p.get("ts"), p.get("lat"), p.get("lon"), start + n + 1, p.get("caption", "") or "",
                 p.get("exif", "") or ""))
            n += cur.rowcount
        return n

    def rename(self, vid: int, name: str) -> None:
        if not name.strip():
            raise ValueError("Le nom du voyage est vide.")
        self.con.execute("UPDATE voyages SET name = ?, modified = ? WHERE id = ?", (name.strip(), time.time(), vid))
        self.con.commit()

    def set_description(self, vid: int, text: str) -> None:
        self.con.execute("UPDATE voyages SET description = ?, modified = ? WHERE id = ?", (text, time.time(), vid))
        self.con.commit()

    def set_options(self, vid: int, options: dict) -> None:
        self.con.execute("UPDATE voyages SET options = ?, modified = ? WHERE id = ?",
                         (json.dumps(options), time.time(), vid))
        self.con.commit()

    def delete(self, vid: int) -> None:
        """Supprime le voyage et ses textes — jamais les photos."""
        self.con.execute("DELETE FROM voyage_photos WHERE voyage_id = ?", (vid,))
        self.con.execute("DELETE FROM voyage_jours WHERE voyage_id = ?", (vid,))
        self.con.execute("DELETE FROM voyages WHERE id = ?", (vid,))
        self.con.commit()

    def _touch(self, vid: int) -> None:
        self.con.execute("UPDATE voyages SET modified = ? WHERE id = ?", (time.time(), vid))
        self.con.commit()

    # -- photos ---------------------------------------------------------------------------------
    def photos(self, vid: int, include_excluded: bool = True) -> list[dict]:
        sql = "SELECT * FROM voyage_photos WHERE voyage_id = ?" + ("" if include_excluded else " AND excluded = 0")
        rows = self.con.execute(sql + " ORDER BY position", (vid,))
        return [{k: r[k] for k in r.keys()} for r in rows]

    def set_caption(self, vid: int, scope: str, key: str, caption: str) -> None:
        self.con.execute("UPDATE voyage_photos SET caption = ? WHERE voyage_id = ? AND scope = ? AND key = ?",
                         (caption, vid, scope, key))
        self._touch(vid)

    def set_excluded(self, vid: int, scope: str, key: str, excluded: bool) -> None:
        self.con.execute("UPDATE voyage_photos SET excluded = ? WHERE voyage_id = ? AND scope = ? AND key = ?",
                         (1 if excluded else 0, vid, scope, key))
        self._touch(vid)

    def remove(self, vid: int, refs: Iterable[tuple[str, str]]) -> int:
        n = 0
        for scope, key in refs:
            n += self.con.execute("DELETE FROM voyage_photos WHERE voyage_id = ? AND scope = ? AND key = ?",
                                  (vid, scope, key)).rowcount
        self._touch(vid)
        return n

    def move(self, vid: int, scope: str, key: str, delta: int) -> bool:
        """Déplace une photo de `delta` places À L'INTÉRIEUR DE SA JOURNÉE (l'ordre des journées reste
        chronologique). Renvoie False si la photo est déjà en bout de journée."""
        rows = self.photos(vid)
        me = next((r for r in rows if r["scope"] == scope and r["key"] == key), None)
        if me is None:
            return False
        day = voy.day_of(me["ts"])
        same = [r for r in rows if voy.day_of(r["ts"]) == day]
        i = same.index(me)
        j = i + delta
        if not 0 <= j < len(same):
            return False
        other = same[j]
        self.con.execute("UPDATE voyage_photos SET position = ? WHERE voyage_id = ? AND scope = ? AND key = ?",
                         (other["position"], vid, me["scope"], me["key"]))
        self.con.execute("UPDATE voyage_photos SET position = ? WHERE voyage_id = ? AND scope = ? AND key = ?",
                         (me["position"], vid, other["scope"], other["key"]))
        self._touch(vid)
        return True

    # -- journées ---------------------------------------------------------------------------------
    def day_texts(self, vid: int) -> dict:
        """{AAAA-MM-JJ: (titre, texte)}."""
        return {r["day"]: (r["title"] or "", r["text"] or "")
                for r in self.con.execute("SELECT * FROM voyage_jours WHERE voyage_id = ?", (vid,))}

    def set_day(self, vid: int, day: str, title: str, text: str) -> None:
        self.con.execute("INSERT INTO voyage_jours (voyage_id, day, title, text) VALUES (?, ?, ?, ?) "
                         "ON CONFLICT(voyage_id, day) DO UPDATE SET title = excluded.title, text = excluded.text",
                         (vid, day, title, text))
        self._touch(vid)

    def days(self, vid: int, include_excluded: bool = False) -> list[dict]:
        """Journées calculées (voyage.build_days) avec titres et textes du carnet."""
        texts = self.day_texts(vid)
        days = voy.build_days(self.photos(vid, include_excluded))
        for d in days:
            d["title"], d["text"] = texts.get(d["iso"], ("", ""))
        return days

    # -- catalogues (étape 4) -------------------------------------------------------------------
    def catalogues(self) -> list[dict]:
        rows = self.con.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM catalogue_photos p WHERE p.catalogue_id = c.id) AS n "
            "FROM catalogues c ORDER BY c.modified DESC")
        return [self._catalogue(r) for r in rows]

    def catalogue(self, cid: int) -> Optional[dict]:
        r = self.con.execute("SELECT c.*, (SELECT COUNT(*) FROM catalogue_photos p WHERE p.catalogue_id = c.id) "
                             "AS n FROM catalogues c WHERE id = ?", (cid,)).fetchone()
        return self._catalogue(r) if r else None

    @staticmethod
    def _catalogue(r) -> dict:
        opts = _catalogue_defaults()
        if r["options"]:
            try:
                opts.update(json.loads(r["options"]))
            except ValueError:
                pass
        return {"id": r["id"], "name": r["name"], "options": opts, "count": r["n"], "created": r["created"],
                "modified": r["modified"]}

    def create_catalogue(self, name: str, photos: Iterable[dict], options: Optional[dict] = None) -> int:
        """photos : dicts scope, key, path, filename, size, ts, lat, lon, info (dict), caption ; l'ordre donné
        est conservé."""
        name = name.strip()
        if not name:
            raise ValueError("Le nom du catalogue est vide.")
        opts = _catalogue_defaults()
        opts.update(options or {})
        now = time.time()
        cid = self.con.execute("INSERT INTO catalogues (name, options, created, modified) VALUES (?, ?, ?, ?)",
                               (name, json.dumps(opts), now, now)).lastrowid
        self._cat_insert(cid, photos, 0)
        self.con.commit()
        return cid

    def add_to_catalogue(self, cid: int, photos: Iterable[dict]) -> int:
        start = self.con.execute("SELECT COALESCE(MAX(position), 0) FROM catalogue_photos WHERE catalogue_id = ?",
                                 (cid,)).fetchone()[0]
        n = self._cat_insert(cid, photos, start)
        self._cat_touch(cid)
        return n

    def _cat_insert(self, cid: int, photos: Iterable[dict], start: int) -> int:
        n = 0
        for p in photos:
            cur = self.con.execute(
                "INSERT OR IGNORE INTO catalogue_photos (catalogue_id, scope, key, path, filename, size, ts, lat, lon, "
                "position, caption, info) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (cid, p["scope"], p["key"], p.get("path", ""), p.get("filename", ""), int(p.get("size") or 0),
                 p.get("ts"), p.get("lat"), p.get("lon"), start + n + 1, p.get("caption", "") or "",
                 json.dumps(p.get("info") or {}, ensure_ascii=False)))
            n += cur.rowcount
        return n

    def _cat_touch(self, cid: int) -> None:
        self.con.execute("UPDATE catalogues SET modified = ? WHERE id = ?", (time.time(), cid))
        self.con.commit()

    def rename_catalogue(self, cid: int, name: str) -> None:
        if not name.strip():
            raise ValueError("Le nom du catalogue est vide.")
        self.con.execute("UPDATE catalogues SET name = ?, modified = ? WHERE id = ?", (name.strip(), time.time(), cid))
        self.con.commit()

    def set_catalogue_options(self, cid: int, options: dict) -> None:
        self.con.execute("UPDATE catalogues SET options = ?, modified = ? WHERE id = ?",
                         (json.dumps(options, ensure_ascii=False), time.time(), cid))
        self.con.commit()

    def delete_catalogue(self, cid: int) -> None:
        """Supprime le catalogue et ses légendes — jamais les photos."""
        self.con.execute("DELETE FROM catalogue_photos WHERE catalogue_id = ?", (cid,))
        self.con.execute("DELETE FROM catalogues WHERE id = ?", (cid,))
        self.con.commit()

    def catalogue_photos(self, cid: int, include_excluded: bool = True) -> list[dict]:
        sql = "SELECT * FROM catalogue_photos WHERE catalogue_id = ?" + ("" if include_excluded else " AND excluded = 0")
        out = []
        for r in self.con.execute(sql + " ORDER BY position", (cid,)):
            d = {k: r[k] for k in r.keys()}
            try:
                d["info"] = json.loads(d["info"] or "{}")
            except ValueError:
                d["info"] = {}
            out.append(d)
        return out

    def set_catalogue_caption(self, cid: int, scope: str, key: str, caption: str) -> None:
        self.con.execute("UPDATE catalogue_photos SET caption = ? WHERE catalogue_id = ? AND scope = ? AND key = ?",
                         (caption, cid, scope, key))
        self._cat_touch(cid)

    def set_catalogue_excluded(self, cid: int, scope: str, key: str, excluded: bool) -> None:
        self.con.execute("UPDATE catalogue_photos SET excluded = ? WHERE catalogue_id = ? AND scope = ? AND key = ?",
                         (1 if excluded else 0, cid, scope, key))
        self._cat_touch(cid)

    def remove_from_catalogue(self, cid: int, refs: Iterable[tuple[str, str]]) -> int:
        n = 0
        for scope, key in refs:
            n += self.con.execute("DELETE FROM catalogue_photos WHERE catalogue_id = ? AND scope = ? AND key = ?",
                                  (cid, scope, key)).rowcount
        self._cat_touch(cid)
        return n

    def reorder_catalogue(self, cid: int, refs: list) -> None:
        """Nouvel ordre complet : refs = [(portée, clé), …] ; les photos non citées gardent leur ordre relatif
        après celles-ci."""
        rows = self.catalogue_photos(cid)
        known = {(r["scope"], r["key"]) for r in rows}
        order = [tuple(x) for x in refs if tuple(x) in known]
        seen = set(order)
        order += [(r["scope"], r["key"]) for r in rows if (r["scope"], r["key"]) not in seen]
        for i, (scope, key) in enumerate(order, start=1):
            self.con.execute("UPDATE catalogue_photos SET position = ? WHERE catalogue_id = ? AND scope = ? AND key = ?",
                             (i, cid, scope, key))
        self._cat_touch(cid)

    def move_in_catalogue(self, cid: int, scope: str, key: str, delta: int) -> bool:
        """Déplace une photo de `delta` places (bornée au début et à la fin). False si rien ne change."""
        refs = [(r["scope"], r["key"]) for r in self.catalogue_photos(cid)]
        try:
            i = refs.index((scope, key))
        except ValueError:
            return False
        j = max(0, min(len(refs) - 1, i + delta))
        if j == i:
            return False
        refs.insert(j, refs.pop(i))
        self.reorder_catalogue(cid, refs)
        return True

    def sort_catalogue(self, cid: int, by: str = "date") -> None:
        """Trie le catalogue par date de prise de vue (sans date à la fin) ou par nom de fichier."""
        rows = self.catalogue_photos(cid)
        if by == "name":
            rows.sort(key=lambda r: (r["filename"] or "").lower())
        else:
            rows.sort(key=lambda r: (r["ts"] is None, r["ts"] or 0))
        self.reorder_catalogue(cid, [(r["scope"], r["key"]) for r in rows])
