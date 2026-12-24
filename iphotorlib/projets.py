"""Projets de publication (V4) : carnets de voyages (et, à l'étape 4, catalogues).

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
]

DEFAULT_OPTIONS = {"maps": True, "exif": False, "per_row": 2, "stops": True}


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
