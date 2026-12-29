"""Write Service : seul point d'entrée du mode WRITE (plan V5, § 2.1).

Étape 1 : ``available``, ``inspect_writable_file``, ``preview_gps_change``, ``get_write_history``.
Aucune de ces opérations n'écrit dans une photo. ``create_backup``, ``write_gps_metadata``,
``verify_gps_metadata`` et ``restore_original`` arrivent aux étapes 2 et 3.

Correspondance avec le cahier des charges : inspectWritableFile → inspect_writable_file,
previewGpsChange → preview_gps_change, getWriteHistory → get_write_history.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

from . import autorisation, exiftool, gps
from . import erreurs as E
from . import journal as J
from .erreurs import WriteRefused

TICKET_TTL = 30 * 60          # un jeton vaut 30 minutes
AUTHORIZED_FIELDS = ("GPS:GPSLatitude", "GPS:GPSLatitudeRef", "GPS:GPSLongitude", "GPS:GPSLongitudeRef")
ALTITUDE_FIELDS = ("GPS:GPSAltitude", "GPS:GPSAltitudeRef")
CREATED_WITH_GPS = ("GPS:GPSVersionID",)      # accepté par l'auteur le 29/12 (photo sans bloc GPS)


@dataclass
class Ticket:
    """Autorisation délivrée par le service pour UN fichier, gardée par lui seul."""
    id: str
    state: autorisation.FileState
    ctx: autorisation.Context
    created: float
    exiftool_version: str
    file_type: str
    current: tuple                     # (lat, lon, alt) lus par ExifTool, None si absents
    has_gps_block: bool
    meta: dict = field(repr=False, default_factory=dict)

    @property
    def path(self) -> str:
        return self.state.path


@dataclass(frozen=True)
class Preview:
    ticket_id: str
    path: str
    before: tuple
    after: gps.GpsPoint
    fields: tuple                      # champs EXIF qui seront écrits
    adds_version_id: bool


class WriteService:
    def __init__(self, journal: Optional[J.Journal] = None):
        self.journal = journal or J.Journal()
        self._tickets: dict[str, Ticket] = {}
        self._lock = threading.Lock()

    # -- disponibilité ------------------------------------------------------------------------
    @staticmethod
    def available() -> tuple[bool, str]:
        """(True, version d'ExifTool) si le mode WRITE peut fonctionner ici, sinon (False, raison)."""
        import sys
        if not sys.platform.startswith("linux"):
            return False, "La modification des photos n'est proposée que sous Linux."
        try:
            _tool, v = exiftool.check()
        except WriteRefused as exc:
            return False, exc.message
        return True, v

    # -- inspection ---------------------------------------------------------------------------
    def inspect_writable_file(self, path: str, ctx: autorisation.Context) -> Ticket:
        """Toutes les vérifications du plan, § 3. Renvoie un jeton, ou lève WriteRefused (journalisé)."""
        try:
            tool, ver = exiftool.check()
            state = autorisation.check(path, ctx)
            meta = exiftool.read_metadata(state.path, tool)
            ftype = str(meta.get("File:FileType") or "")
            if ftype != "JPEG":
                raise WriteRefused(E.FORMAT_NON_VALIDE, f"ExifTool reconnaît ce fichier comme « {ftype or '?'} » "
                                   "et non comme un JPEG : il reste en lecture seule.")
            autorisation.unchanged(state, with_digest=False)
        except WriteRefused as exc:
            self._log_refusal("inspection", path, exc)
            raise
        has_block = any(k.startswith("GPS:") for k in meta)
        t = Ticket(secrets.token_hex(16), state, ctx, time.monotonic(), ver, ftype,
                   exiftool.gps_of(meta), has_block, meta)
        with self._lock:
            self._purge()
            self._tickets[t.id] = t
        return t

    def ticket(self, ticket_id: str) -> Ticket:
        with self._lock:
            self._purge()
            t = self._tickets.get(ticket_id)
        if t is None:
            raise WriteRefused(E.JETON_INCONNU, "Autorisation inconnue ou expirée : inspectez de nouveau le fichier.")
        return t

    def _purge(self) -> None:
        now = time.monotonic()
        for k in [k for k, t in self._tickets.items() if now - t.created > TICKET_TTL]:
            del self._tickets[k]

    # -- prévisualisation ---------------------------------------------------------------------
    def preview_gps_change(self, ticket_id: str, lat, lon, alt=None) -> Preview:
        """Champs qui changeraient, sans rien écrire. Vérifie que le fichier n'a pas bougé."""
        t = self.ticket(ticket_id)
        try:
            point = gps.validate(lat, lon, alt)
            autorisation.unchanged(t.state, with_digest=False)
        except WriteRefused as exc:
            self._log_refusal("gps", t.path, exc)
            raise
        fields = AUTHORIZED_FIELDS + (ALTITUDE_FIELDS if point.alt is not None else ())
        return Preview(t.id, t.path, t.current, point, fields, not t.has_gps_block)

    # -- historique ---------------------------------------------------------------------------
    def get_write_history(self, path: Optional[str] = None) -> list[dict]:
        return self.journal.history(path)

    def _log_refusal(self, kind: str, path: str, exc: WriteRefused) -> None:
        try:
            self.journal.record(uuid.uuid4().hex, kind, str(path or ""), J.REFUSED, exc.code, exc.message)
        except Exception:
            pass            # le journal ne doit jamais empêcher d'informer l'utilisateur
