"""Journal du mode WRITE : opérations, statuts, refus et erreurs.

Base de données de l'utilisateur (pas un cache) : ``~/.local/share/iphotor/ecriture/journal.sqlite3``,
jamais dans un dossier photographique. Les manifestes des sauvegardes (étape 2) seront la référence
de chaque opération ; ce journal sert à l'historique global et à la reprise des opérations
interrompues (statut RECOVERY_REQUIRED).
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Iterable, Optional

from .. import storage

PENDING = "PENDING"
BACKUP_CREATED = "BACKUP_CREATED"
WRITING = "WRITING"
VERIFIED = "VERIFIED"
FAILED = "FAILED"
RESTORED = "RESTORED"
RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
REFUSED = "REFUSED"          # demande refusée avant toute action : rien n'a été modifié
STATUSES = (PENDING, BACKUP_CREATED, WRITING, VERIFIED, FAILED, RESTORED, RECOVERY_REQUIRED, REFUSED)
UNFINISHED = (PENDING, BACKUP_CREATED, WRITING)

SCHEMA = """
CREATE TABLE IF NOT EXISTS operations (
    id TEXT PRIMARY KEY,
    created REAL, updated REAL,
    kind TEXT,                 -- inspection | sauvegarde | gps | restore
    path TEXT,
    status TEXT,
    code TEXT, message TEXT,
    details TEXT               -- JSON : champs, valeurs avant / après, sauvegarde, vérification
);
CREATE INDEX IF NOT EXISTS idx_ops_path ON operations(path);
CREATE TABLE IF NOT EXISTS events (
    op_id TEXT, ts REAL, status TEXT, message TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_op ON events(op_id);
"""


def boot_id() -> str:
    """Identifiant du démarrage de l'ordinateur (Linux) : une opération d'un démarrage précédent est forcément
    interrompue."""
    try:
        with open("/proc/sys/kernel/random/boot_id", encoding="ascii") as f:
            return f.read().strip()
    except OSError:
        return ""


def default_path() -> str:
    return os.path.join(storage.data_root(), "ecriture", "journal.sqlite3")


class Journal:
    def __init__(self, path: Optional[str] = None, protected: Iterable[str] = ()):
        self.path = path or default_path()
        storage.assert_outside(self.path, protected)
        self._lock = threading.Lock()

    def _connect(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        return con

    def record(self, op_id: str, kind: str, path: str, status: str, code: str = "", message: str = "",
               details: Optional[dict] = None) -> None:
        if status not in STATUSES:
            raise ValueError(f"Statut inconnu : {status}")
        now = time.time()
        with self._lock:
            con = self._connect()
            try:
                with con:
                    row = con.execute("SELECT details FROM operations WHERE id = ?", (op_id,)).fetchone()
                    merged = json.loads(row["details"] or "{}") if row else {}
                    if row is None:              # étape 5 : qui mène l'opération (reprise au démarrage)
                        merged["pid"], merged["boot"] = os.getpid(), boot_id()
                    merged.update(details or {})
                    con.execute("INSERT INTO operations(id, created, updated, kind, path, status, code, message, details)"
                                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET"
                                " updated = excluded.updated, status = excluded.status, code = excluded.code,"
                                " message = excluded.message, details = excluded.details",
                                (op_id, now, now, kind, path, status, code, message,
                                 json.dumps(merged, ensure_ascii=False)))
                    con.execute("INSERT INTO events(op_id, ts, status, message) VALUES (?, ?, ?, ?)",
                                (op_id, now, status, message))
            finally:
                con.close()

    def history(self, path: Optional[str] = None, limit: int = 500) -> list[dict]:
        if not os.path.exists(self.path):
            return []
        with self._lock:
            con = self._connect()
            try:
                sql = "SELECT * FROM operations"
                args: tuple = ()
                if path:
                    sql += " WHERE path = ?"
                    args = (path,)
                rows = con.execute(sql + " ORDER BY created DESC LIMIT ?", args + (int(limit),)).fetchall()
            finally:
                con.close()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["details"] = json.loads(d.get("details") or "{}")
            except ValueError:
                d["details"] = {}
            out.append(d)
        return out

    def get(self, op_id: str) -> Optional[dict]:
        if not os.path.exists(self.path):
            return None
        with self._lock:
            con = self._connect()
            try:
                r = con.execute("SELECT * FROM operations WHERE id = ?", (op_id,)).fetchone()
            finally:
                con.close()
        if r is None:
            return None
        d = dict(r)
        try:
            d["details"] = json.loads(d.get("details") or "{}")
        except ValueError:
            d["details"] = {}
        return d

    def events(self, op_id: str) -> list[dict]:
        """Étapes successives d'une opération (statut, message), dans l'ordre."""
        if not os.path.exists(self.path):
            return []
        with self._lock:
            con = self._connect()
            try:
                rows = con.execute("SELECT ts, status, message FROM events WHERE op_id = ? ORDER BY ts, rowid",
                                   (op_id,)).fetchall()
            finally:
                con.close()
        return [dict(r) for r in rows]

    def unfinished(self) -> list[dict]:
        """Opérations commencées mais jamais terminées (coupure, plantage) : à traiter, rien n'est supposé intact."""
        return [d for d in self.history(limit=100000) if d.get("status") in UNFINISHED]
