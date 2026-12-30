"""Write Service : seul point d'entrée du mode WRITE (plan V5, § 2.1).

Étape 1 : ``available``, ``inspect_writable_file``, ``preview_gps_change``, ``get_write_history``
(aucune écriture). Étape 2 : ``check_backup_root``, ``create_backup``, ``backups_of``,
``plan_restore`` et ``restore_original`` (sauvegarde vérifiée, restauration exacte).
Étape 3 : ``write_gps_metadata`` (sauvegarde, écriture dans un temporaire, vérification,
remplacement atomique, vérification finale) et ``verify_gps_metadata``.

Correspondance avec le cahier des charges : inspectWritableFile → inspect_writable_file,
previewGpsChange → preview_gps_change, createBackup → create_backup,
restoreOriginal → restore_original, writeGpsMetadata → write_gps_metadata,
verifyGpsMetadata → verify_gps_metadata, getWriteHistory → get_write_history.
"""

from __future__ import annotations

import os
import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

from . import autorisation, exiftool, gps, sauvegarde, verification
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
class WriteResult:
    op_id: str
    path: str
    before: tuple
    after: gps.GpsPoint
    fields: tuple
    backup: str                        # copie de l'original
    manifest: str
    sha_before: str
    sha_after: str
    report: dict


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

    # -- sauvegardes (étape 2) ---------------------------------------------------------------
    @staticmethod
    def backup_root_for(path: str, roots) -> Optional[str]:
        """Dossier de sauvegarde retenu pour le disque de ``path``, s'il est branché."""
        return sauvegarde.find_backup_root(path, roots)

    def check_backup_root(self, ticket_id: str, directory: str, dedicated: bool = True) -> str:
        """Le dossier choisi convient-il pour la photo du jeton ? Renvoie son chemin réel."""
        t = self.ticket(ticket_id)
        return sauvegarde.check_backup_root(directory, t.path, t.ctx.folder_root, t.ctx.protected, dedicated)

    def suggest_backup_parent(self, ticket_id: str) -> Optional[str]:
        """Emplacement proposé pour créer « Sauvegardes iphotor » (rien n'est créé)."""
        t = self.ticket(ticket_id)
        return sauvegarde.suggest_parent(t.path, t.ctx.folder_root, t.ctx.protected)

    def adopt_backup_root(self, ticket_id: str, directory: str, create_subfolder: bool = False) -> str:
        """Prépare le dossier choisi par l'utilisateur : vide → il devient le dossier de sauvegarde ;
        ``create_subfolder`` → « Sauvegardes iphotor » y est créé (après confirmation de l'utilisateur)."""
        t = self.ticket(ticket_id)
        if create_subfolder:
            return sauvegarde.make_dedicated(directory, t.path, t.ctx.folder_root, t.ctx.protected)
        real = self.check_backup_root(ticket_id, directory)
        sauvegarde.ensure_marker(real)
        return real

    def create_backup(self, ticket_id: str, root: str, kind: str = "sauvegarde",
                      planned: Optional[dict] = None, final_status: str = J.VERIFIED) -> sauvegarde.Backup:
        """Copie complète et vérifiée de la photo du jeton (plan § 4). Le journal suit chaque étape ;
        en cas d'échec, rien n'est laissé dans le dossier de sauvegarde et la photo est intacte."""
        t = self.ticket(ticket_id)
        op = uuid.uuid4().hex
        try:
            root = self.check_backup_root(ticket_id, root)
        except WriteRefused as exc:
            self._log_refusal(kind, t.path, exc)
            raise
        self.journal.record(op, kind, t.path, J.PENDING, details={"backup_root": root})
        try:
            b = sauvegarde.create(t.state, root, op, kind, metadata_before=t.meta,
                                  exiftool_version=t.exiftool_version, planned=planned)
        except WriteRefused as exc:
            self.journal.record(op, kind, t.path, J.FAILED, exc.code, exc.message)
            raise
        except Exception as exc:               # imprévu : journalisé, et toujours une WriteRefused
            msg = f"La sauvegarde a échoué : {exc}"
            self.journal.record(op, kind, t.path, J.FAILED, E.SAUVEGARDE_ECHEC, msg)
            raise WriteRefused(E.SAUVEGARDE_ECHEC, msg) from exc
        details = {"manifest": b.manifest, "backup": b.original, "sha256": b.sha256, "size": b.size}
        self.journal.record(op, kind, t.path, J.BACKUP_CREATED, "", "Sauvegarde créée et vérifiée.", details)
        if final_status != J.BACKUP_CREATED:
            self.journal.record(op, kind, t.path, final_status, "", "Sauvegarde vérifiée (SHA-256 identique).")
        return b

    def backups_of(self, path: str) -> list[dict]:
        """Sauvegardes connues de ce fichier (les plus récentes d'abord), avec leur disponibilité."""
        out = []
        for d in self.journal.history(path):
            det = d.get("details") or {}
            mpath = det.get("manifest")
            if not mpath or d.get("kind") == "restore":
                continue
            out.append({"op": d["id"], "kind": d.get("kind"), "status": d.get("status"),
                        "created": d.get("created"), "manifest": mpath, "backup": det.get("backup"),
                        "sha256": det.get("sha256"), "available": os.path.isfile(mpath)})
        return out

    def plan_restore(self, manifest_path: str, ctx: autorisation.Context) -> sauvegarde.RestorePlan:
        """Sauvegarde intacte ? état actuel du fichier ? Lecture seule (plan § 4, restauration 1 et 3)."""
        try:
            return sauvegarde.plan_restore(manifest_path, ctx)
        except WriteRefused as exc:
            self._log_refusal("restore", "", exc)
            raise

    def restore_original(self, plan: sauvegarde.RestorePlan, confirmed: bool = False) -> str:
        """Remplace le fichier par sa sauvegarde, après confirmation de l'utilisateur. Renvoie le SHA-256
        final (égal à celui de l'original). Journalisé ; le manifeste garde la trace de la restauration."""
        path = plan.target.path
        if not confirmed:
            exc = WriteRefused(E.CONFIRMATION_ABSENTE, "La restauration demande une confirmation.")
            self._log_refusal("restore", path, exc)
            raise exc
        op = uuid.uuid4().hex
        src_op = plan.manifest.get("operation", "")
        details = {"manifest": plan.manifest_path, "source_op": src_op, "changed_since": plan.changed_since}
        self.journal.record(op, "restore", path, J.PENDING, details=details)
        try:
            final = sauvegarde.restore(plan)
        except WriteRefused as exc:
            self.journal.record(op, "restore", path, J.FAILED, exc.code, exc.message)
            raise
        except Exception as exc:
            msg = f"La restauration a échoué : {exc}"
            self.journal.record(op, "restore", path, J.FAILED, E.RESTAURATION_ECHEC, msg)
            raise WriteRefused(E.RESTAURATION_ECHEC, msg) from exc
        self.journal.record(op, "restore", path, J.RESTORED, "", "Original restauré (SHA-256 identique).",
                            {"sha256": final})
        try:
            sauvegarde.update_manifest(plan.manifest_path, restoration={
                "operation": op, "date": sauvegarde._now_iso(), "sha256": final,
                "changed_since": plan.changed_since})
        except (WriteRefused, OSError):
            pass                       # le journal garde la trace ; la sauvegarde elle-même est intacte
        if plan.manifest.get("kind") == "gps" and src_op:
            self.journal.record(src_op, "gps", path, J.RESTORED, "", "Original restauré.")
        with self._lock:               # le fichier a changé d'inode : les jetons de ce fichier ne valent plus
            for k in [k for k, t in self._tickets.items() if t.path == path]:
                del self._tickets[k]
        return final

    # -- écriture GPS (étape 3) --------------------------------------------------------------
    @staticmethod
    def verify_gps_metadata(before: str, after: str, point: gps.GpsPoint, meta_before: Optional[dict] = None) -> dict:
        """Le fichier ``after`` est-il ``before`` avec ces coordonnées, et rien d'autre ? (plan § 5, point 5)"""
        return verification.verify(before, after, point, meta_before)

    def write_gps_metadata(self, ticket_id: str, lat, lon, alt=None, backup_root: str = "",
                           confirmed: bool = False, origin: Optional[dict] = None) -> WriteResult:
        """Écrit les coordonnées dans l'original (plan § 5). Ordre : recontrôles, sauvegarde vérifiée,
        écriture d'un temporaire par ExifTool, vérification du temporaire, recontrôle de l'empreinte,
        droits et date d'origine, ``os.replace``, vérification finale. Toute anomalie avant le
        remplacement laisse l'original intact ; après, le statut devient RECOVERY_REQUIRED.
        ``origin`` : d'où vient la position (5.0 : parcours GPX, méthode, écart), noté au journal et au
        manifeste ; seules des valeurs simples sont gardées."""
        t = self.ticket(ticket_id)
        origin = _clean_origin(origin)
        path = t.path
        if not confirmed:
            exc = WriteRefused(E.CONFIRMATION_ABSENTE, "L'écriture dans l'original demande une confirmation.")
            self._log_refusal("gps", path, exc)
            raise exc
        try:
            point = gps.validate(lat, lon, alt)
            tool, _ver = exiftool.check()
            state = autorisation.check(path, t.ctx, digest=True)       # tout est recontrôlé
            if state != t.state:
                raise WriteRefused(E.FICHIER_MODIFIE, "Le fichier a été modifié ou remplacé depuis son inspection.")
            if not backup_root:
                raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Aucun dossier de sauvegarde : rien n'a été modifié.")
        except WriteRefused as exc:
            self._log_refusal("gps", path, exc)
            raise
        fields = verification.GPS_FIELDS + (verification.ALT_FIELDS if point.alt is not None else ())
        if not t.has_gps_block:
            fields += verification.CREATED_IF_ABSENT[:1]
        planned = {"before": list(t.current), "after": [point.lat, point.lon, point.alt], "fields": list(fields)}
        if origin:
            planned["origin"] = origin
        b = self.create_backup(ticket_id, backup_root, kind="gps", planned=planned, final_status=J.BACKUP_CREATED)
        op = b.op_id
        details = {"before": list(t.current), "after": [point.lat, point.lon, point.alt], "fields": list(fields),
                   "manifest": b.manifest, "backup": b.original, "sha256": b.sha256, "size": b.size}
        if origin:
            details["origin"] = origin
        self.journal.record(op, "gps", path, J.WRITING, "", "Écriture dans un fichier temporaire.", details)
        folder = os.path.dirname(path)
        tmp = os.path.join(folder, f".iphotor-ecriture-{op}.jpg")
        replaced = False
        try:
            st = os.stat(path)
            exiftool.write_gps(tool, path, tmp, point)
            autorisation.unchanged(t.state, with_digest=True)            # personne n'a touché l'original
            report = verification.verify(path, tmp, point, t.meta, tool)
            autorisation.unchanged(t.state, with_digest=True)            # ni pendant la vérification
            os.chmod(tmp, st.st_mode & 0o7777)
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))           # décision de l'auteur : date conservée
            fd = os.open(tmp, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            autorisation.unchanged(t.state, with_digest=False)
            os.replace(tmp, path)
            replaced = True
            sauvegarde._fsync_dir(folder)
            # vérification finale : l'original remplacé, comparé à la sauvegarde
            final = verification.verify(b.original, path, point, t.meta, tool)
            after = os.stat(path)
            sha_after = autorisation.sha256_of(path)
            if after.st_mtime_ns != st.st_mtime_ns:
                raise WriteRefused(E.VERIFICATION_ECHEC, "La date de modification n'a pas été conservée.")
        except BaseException as exc:
            if not replaced:
                sauvegarde._unlink_quiet(tmp)
                status = J.FAILED
                tail = " L'original n'a pas été modifié."
            else:
                status = J.RECOVERY_REQUIRED
                tail = " L'original a été remplacé : restaurez-le depuis la sauvegarde."
            code = exc.code if isinstance(exc, WriteRefused) else E.ECRITURE_ECHEC
            msg = (exc.message if isinstance(exc, WriteRefused) else f"Écriture interrompue : {exc}") + tail
            self.journal.record(op, "gps", path, status, code, msg)
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            raise WriteRefused(code, msg) from exc
        after_state = {"sha256": sha_after, "size": after.st_size, "mtime_ns": after.st_mtime_ns,
                       "gps": [point.lat, point.lon, point.alt], "fields": list(fields),
                       "verification": final, "date": sauvegarde._now_iso()}
        try:
            sauvegarde.update_manifest(b.manifest, after=after_state)
        except (WriteRefused, OSError):
            pass                         # le journal garde la trace ; la sauvegarde est intacte
        self.journal.record(op, "gps", path, J.VERIFIED, "", "Coordonnées écrites et vérifiées.",
                            {"sha_after": sha_after, "verification": report})
        with self._lock:                 # le fichier a changé : les jetons de ce fichier ne valent plus
            for k in [k for k, x in self._tickets.items() if x.path == path]:
                del self._tickets[k]
        return WriteResult(op, path, t.current, point, fields, b.original, b.manifest, b.sha256, sha_after, final)

    # -- historique et reprise (étape 5) -----------------------------------------------------
    def get_write_history(self, path: Optional[str] = None) -> list[dict]:
        return self.journal.history(path)

    def validate_interrupted(self, op_id: str) -> dict:
        """Opération GPS interrompue dont le fichier diffère de l'original : il est comparé à la sauvegarde
        (même vérification qu'après une écriture : coordonnées, autres métadonnées, pixels, flux, date). S'il
        la passe, l'opération devient VERIFIED ; sinon elle reste RECOVERY_REQUIRED. Rien n'est écrit dans
        la photo."""
        d = self.journal.get(op_id)
        if d is None or d.get("kind") != "gps" or d.get("status") != J.RECOVERY_REQUIRED:
            raise WriteRefused(E.INTERROMPUE, "Cette opération n'est pas une écriture GPS à vérifier.")
        det = d.get("details") or {}
        path = d.get("path") or ""
        m = sauvegarde.verify(det.get("manifest") or "")
        copy = os.path.join(os.path.dirname(det["manifest"]), (m.get("backup") or {}).get("file") or sauvegarde.ORIGINAL)
        after = det.get("after") or (m.get("planned") or {}).get("after") or []
        try:
            point = gps.validate(after[0], after[1], after[2] if len(after) > 2 else None)
        except (IndexError, TypeError) as exc:
            raise WriteRefused(E.INTERROMPUE, "Les coordonnées prévues sont inconnues : restaurez l'original.") from exc
        tool, _ver = exiftool.check()
        try:
            report = verification.verify(copy, path, point, m.get("metadata_before") or None, tool)
            st = os.stat(path)
            if st.st_mtime_ns != int((m.get("photo") or {}).get("mtime_ns") or -1):
                raise WriteRefused(E.VERIFICATION_ECHEC, "La date de modification du fichier n'est pas celle "
                                   "de l'original.")
        except WriteRefused as exc:
            self.journal.record(op_id, "gps", path, J.RECOVERY_REQUIRED, exc.code,
                                f"Vérification après l'interruption : échec — {exc.message} Restaurez l'original.")
            raise
        sha_after = autorisation.sha256_of(path)
        try:
            sauvegarde.update_manifest(det["manifest"], after={
                "sha256": sha_after, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                "gps": [point.lat, point.lon, point.alt], "fields": list(det.get("fields") or ()),
                "verification": report, "date": sauvegarde._now_iso(), "after_interruption": True})
        except (WriteRefused, OSError):
            pass
        self.journal.record(op_id, "gps", path, J.VERIFIED, "",
                            "Écriture terminée avant l'interruption ; vérifiée ensuite (coordonnées, métadonnées, "
                            "pixels).", {"sha_after": sha_after, "verification": report})
        return report

    @staticmethod
    def recovery_context(path: str, protected, backup_dirs) -> autorisation.Context:
        """Contexte d'une restauration lancée depuis l'historique ou la reprise, sans que le dossier de la
        photo soit ouvert : la racine est le dossier du fichier ; bibliothèques consultées, bibliothèques
        Apple et dossiers de sauvegarde restent refusés par ``autorisation.check``."""
        return autorisation.Context(True, os.path.dirname(os.path.abspath(path)), tuple(protected), tuple(backup_dirs))

    def _log_refusal(self, kind: str, path: str, exc: WriteRefused) -> None:
        try:
            self.journal.record(uuid.uuid4().hex, kind, str(path or ""), J.REFUSED, exc.code, exc.message)
        except Exception:
            pass            # le journal ne doit jamais empêcher d'informer l'utilisateur


def _clean_origin(origin) -> dict:
    """Origine d'une position (``{"source": "gpx", "gpx": "rando.gpx", "method": "interpolee", "gap": 5.0}``) :
    clés et valeurs simples seulement (texte court, nombres finis, booléens)."""
    import math
    if not isinstance(origin, dict):
        return {}
    out = {}
    for k, v in list(origin.items())[:12]:
        if not isinstance(k, str) or len(k) > 32:
            continue
        if isinstance(v, bool) or v is None:
            out[k] = v
        elif isinstance(v, (int, float)) and math.isfinite(v):
            out[k] = v
        elif isinstance(v, str):
            out[k] = v[:300]
    return out
