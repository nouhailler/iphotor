"""Historique et reprise du mode WRITE (V5, étape 5). Sans Tk.

* ``entries`` : opérations du journal, prêtes à afficher (fiche de la photo, vue globale).
* ``mark_interrupted`` : au démarrage, une opération restée PENDING, BACKUP_CREATED ou WRITING alors que
  le programme qui la menait n'existe plus passe en RECOVERY_REQUIRED. Rien n'est supposé intact.
* ``diagnose`` : état réel du fichier d'une opération à vérifier (SHA-256 comparés à la sauvegarde et à
  l'état écrit). Lecture seule.
* ``settle`` : classe une opération quand l'état est **prouvé** par les empreintes (original intact,
  écriture vérifiée, restauration faite) ; seul le journal change.
* ``stash_temp`` : range, sur demande, le fichier temporaire d'iphotor laissé dans le dossier de la photo,
  à côté de la sauvegarde de l'opération (simple renommage sur le même disque ; rien n'est supprimé).

Aucune fonction de ce module n'écrit dans une photo : la validation par vérification et la restauration
passent par ``WriteService``.
"""

from __future__ import annotations

import os
import stat
import time
from dataclasses import dataclass, field
from typing import Optional

from . import autorisation, sauvegarde
from . import erreurs as E
from . import journal as J
from .erreurs import WriteRefused

KIND_LABELS = {"gps": "Coordonnées GPS", "restore": "Restauration de l'original", "sauvegarde": "Sauvegarde",
               "inspection": "Inspection"}
STATUS_LABELS = {
    J.PENDING: "En attente",
    J.BACKUP_CREATED: "Sauvegarde faite, écriture pas commencée",
    J.WRITING: "Écriture en cours",
    J.VERIFIED: "Vérifiée",
    J.FAILED: "Échec",
    J.RESTORED: "Original restauré",
    J.RECOVERY_REQUIRED: "À vérifier",
    J.REFUSED: "Refusée, rien modifié",
}
STASHED_NAME = "temporaire-interrompu.jpg"


def kind_label(kind: str) -> str:
    return KIND_LABELS.get(kind or "", kind or "?")


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status or "", status or "?")


def format_point(v) -> str:
    """[lat, lon, alt] du journal → texte ; None ou vide → « aucune coordonnée »."""
    if not v or v[0] is None or v[1] is None:
        return "aucune coordonnée"
    out = f"{float(v[0]):.6f}, {float(v[1]):.6f}"
    if len(v) > 2 and v[2] is not None:
        out += f" · altitude {float(v[2]):.1f} m"
    return out


def short_field(name: str) -> str:
    return str(name).split(":", 1)[-1]


@dataclass
class Entry:
    op_id: str
    created: float
    updated: float
    kind: str
    path: str
    status: str
    code: str
    message: str
    fields: tuple = ()
    before: Optional[list] = None
    after: Optional[list] = None
    manifest: str = ""
    backup: str = ""
    source_op: str = ""
    details: dict = field(default_factory=dict, repr=False)

    @property
    def origin(self) -> dict:
        o = (self.details or {}).get("origin")
        return o if isinstance(o, dict) else {}

    @property
    def kind_label(self) -> str:
        if self.kind == "gps" and self.origin.get("source") == "gpx":
            return "Coordonnées GPS (parcours GPX)"
        return kind_label(self.kind)

    @property
    def origin_text(self) -> str:
        """« parcours « rando.gpx », position interpolée, écart 5 s » ; vide sans origine connue."""
        o = self.origin
        if o.get("source") != "gpx":
            return ""
        parts = [f"parcours « {o.get('gpx') or '?'} »"]
        method = {"interpolee": "position interpolée", "proche": "point le plus proche"}.get(o.get("method"))
        if method:
            parts.append(method)
        gap = o.get("gap")
        if isinstance(gap, (int, float)):
            s = int(round(abs(gap)))
            parts.append(f"écart {s} s" if s < 60 else f"écart {s // 60} min {s % 60:02d} s")
        if o.get("offset"):
            parts.append(f"décalage de l'appareil {o['offset']}")
        return ", ".join(parts)

    @property
    def status_label(self) -> str:
        if self.status == J.FAILED and self.kind in ("gps", "sauvegarde"):
            return "Échec, original intact"      # ces échecs ont toujours lieu avant tout remplacement
        return status_label(self.status)

    @property
    def has_backup(self) -> bool:
        return bool(self.manifest) and self.kind != "restore"

    @property
    def backup_available(self) -> bool:
        return self.has_backup and os.path.isfile(self.manifest)

    @property
    def restorable(self) -> bool:
        """Une restauration de l'état d'avant cette écriture est possible (sauvegarde et fichier présents)."""
        return (self.kind == "gps" and self.status in (J.VERIFIED, J.RECOVERY_REQUIRED, J.FAILED)
                and self.backup_available and os.path.lexists(self.path))

    @property
    def backup_text(self) -> str:
        if not self.has_backup:
            return "—" if self.kind != "restore" else "depuis la sauvegarde de l'écriture"
        return "disponible" if self.backup_available else "indisponible (disque débranché ou déplacée)"

    @property
    def fields_text(self) -> str:
        return ", ".join(short_field(f) for f in self.fields) or "—"


def _entry(d: dict) -> Entry:
    det = d.get("details") or {}
    return Entry(d["id"], float(d.get("created") or 0), float(d.get("updated") or 0), d.get("kind") or "",
                 d.get("path") or "", d.get("status") or "", d.get("code") or "", d.get("message") or "",
                 tuple(det.get("fields") or ()), det.get("before"), det.get("after"), det.get("manifest") or "",
                 det.get("backup") or "", det.get("source_op") or "", det)


SHOWN_KINDS = ("gps", "restore", "sauvegarde")


def entries(journal: J.Journal, path: Optional[str] = None, include_refused: bool = False,
            limit: int = 5000) -> list[Entry]:
    """Opérations du journal, les plus récentes d'abord. Les inspections ne sont pas montrées ; les refus
    (rien n'a été modifié) seulement sur demande."""
    out = []
    for d in journal.history(path, limit=limit):
        if d.get("status") == J.REFUSED:
            if include_refused:
                out.append(_entry(d))
            continue
        if d.get("kind") in SHOWN_KINDS:
            out.append(_entry(d))
    return out


def modifications_of(journal: J.Journal, path: str) -> list[Entry]:
    """Écritures et restaurations d'un fichier (fiche de la photo)."""
    return [e for e in entries(journal, path) if e.kind in ("gps", "restore")]


# -- reprise ---------------------------------------------------------------------------------------
def _alive(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, OverflowError, ValueError):
        return False
    return True


def is_interrupted(d: dict, boot: Optional[str] = None) -> bool:
    """L'opération inachevée ``d`` n'est plus menée par personne (programme arrêté, ordinateur redémarré)."""
    if d.get("status") not in J.UNFINISHED:
        return False
    det = d.get("details") or {}
    boot = J.boot_id() if boot is None else boot
    if not det.get("pid"):
        return True                      # opération d'avant l'étape 5 : aucun programme ne la mène
    if det.get("boot") and boot and det.get("boot") != boot:
        return True
    return not _alive(det.get("pid"))


def mark_interrupted(journal: J.Journal) -> list[str]:
    """Au démarrage : les opérations interrompues passent en RECOVERY_REQUIRED. Renvoie leurs identifiants."""
    boot = J.boot_id()
    marked = []
    for d in journal.unfinished():
        if not is_interrupted(d, boot):
            continue
        was = d.get("status")
        journal.record(d["id"], d.get("kind") or "", d.get("path") or "", J.RECOVERY_REQUIRED, E.INTERROMPUE,
                       f"Opération interrompue (arrêt d'iphotor ou de l'ordinateur) à l'état « {status_label(was)} » : "
                       "rien n'est supposé intact, l'état du fichier doit être vérifié.",
                       {"interrupted_from": was, "interrupted_seen": time.time()})
        marked.append(d["id"])
    return marked


def to_check(journal: J.Journal) -> list[Entry]:
    """Opérations à vérifier (RECOVERY_REQUIRED), les plus anciennes d'abord."""
    return sorted((_entry(d) for d in journal.history(limit=100000) if d.get("status") == J.RECOVERY_REQUIRED),
                  key=lambda e: e.created)


@dataclass
class Diagnosis:
    entry: Entry
    file_exists: bool = False
    manifest: Optional[dict] = None
    manifest_error: str = ""
    current_sha: str = ""
    original_sha: str = ""            # SHA-256 du fichier avant l'opération (sauvegarde)
    written_sha: str = ""             # SHA-256 du fichier écrit et vérifié par iphotor, s'il est connu
    temps: list = field(default_factory=list)      # fichiers temporaires d'iphotor laissés par la coupure
    state: str = ""                   # absent | intact | ecrit | restaure | modifie | inconnu
    text: str = ""
    settle: Optional[tuple] = None    # (statut, message) prouvé par les empreintes
    can_validate: bool = False        # vérification complète possible (fichier différent de l'original)
    can_restore: bool = False

    @property
    def backup_available(self) -> bool:
        return self.manifest is not None


def _temp_paths(e: Entry, manifest: Optional[dict]) -> list[str]:
    folder = os.path.dirname(e.path)
    names = []
    if e.kind == "gps":
        names.append(f".iphotor-ecriture-{e.op_id}.jpg")
    elif e.kind == "restore":
        src = (manifest or {}).get("operation") or e.source_op
        if src:
            names.append(f".iphotor-restauration-{src}.jpg")
    out = []
    for n in names:
        p = os.path.join(folder, n)
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode):
            out.append(p)
    return out


def diagnose(e: Entry) -> Diagnosis:
    """État réel du fichier d'une opération à vérifier. Lecture seule (SHA-256 du fichier et de la sauvegarde)."""
    dg = Diagnosis(e)
    det = e.details
    if e.manifest:
        try:
            dg.manifest = sauvegarde.verify(e.manifest)      # sauvegarde présente et intacte
        except WriteRefused as exc:
            dg.manifest_error = exc.message
    m = dg.manifest or {}
    dg.original_sha = ((m.get("photo") or {}).get("sha256") or det.get("sha256") or "") if e.kind != "restore" \
        else ((m.get("photo") or {}).get("sha256") or "")
    dg.written_sha = (m.get("after") or {}).get("sha256") or det.get("sha_after") or ""
    dg.temps = _temp_paths(e, m)
    try:
        st = os.lstat(e.path)
        dg.file_exists = stat.S_ISREG(st.st_mode)
    except OSError:
        dg.file_exists = False
    if e.kind in ("sauvegarde", "inspection"):
        dg.state = "intact"
        dg.text = "Une sauvegarde ne modifie jamais la photo : seule la copie a été interrompue."
        dg.settle = (J.FAILED, "Sauvegarde interrompue ; la photo n'est jamais modifiée par une sauvegarde.")
        return dg
    if not dg.file_exists:
        dg.state = "absent"
        dg.text = ("Le fichier est introuvable (disque débranché, fichier déplacé ou renommé) : "
                   "son état sera vérifié quand il sera de nouveau accessible.")
        return dg
    try:
        dg.current_sha = autorisation.sha256_of(e.path)
    except OSError as exc:
        dg.state = "inconnu"
        dg.text = f"Le fichier ne peut pas être lu : {exc.strerror or exc}."
        return dg
    if e.kind == "restore":
        if dg.original_sha and dg.current_sha == dg.original_sha:
            dg.state = "restaure"
            dg.text = "Le fichier est identique à l'original sauvegardé (SHA-256) : la restauration a eu lieu."
            dg.settle = (J.RESTORED, "Restauration terminée avant l'interruption (SHA-256 identique à l'original).")
        elif dg.original_sha:
            dg.state = "modifie"
            dg.text = ("Le fichier n'a pas été remplacé par l'original : la restauration n'a pas eu lieu. "
                       "Elle peut être refaite.")
            dg.settle = (J.FAILED, "Restauration interrompue avant le remplacement : le fichier n'a pas été remplacé.")
            dg.can_restore = True
        else:
            dg.state = "inconnu"
            dg.text = "Sauvegarde indisponible : " + (dg.manifest_error or "manifeste introuvable") + "."
        return dg
    # écriture GPS
    if dg.original_sha and dg.current_sha == dg.original_sha:
        dg.state = "intact"
        dg.text = ("Le fichier est identique à l'original d'avant l'opération (SHA-256) : il n'a pas été "
                   "modifié.")
        dg.settle = (J.FAILED, "Interrompue avant le remplacement : l'original est intact (SHA-256 identique).")
        return dg
    if dg.written_sha and dg.current_sha == dg.written_sha:
        dg.state = "ecrit"
        dg.text = "Le fichier est identique à l'état écrit et vérifié par iphotor (SHA-256)."
        dg.settle = (J.VERIFIED, "Écriture terminée et vérifiée avant l'interruption (SHA-256 identique).")
        return dg
    dg.state = "modifie"
    if dg.manifest is None:
        dg.text = ("Le fichier diffère de l'original, mais la sauvegarde est indisponible ("
                   + (dg.manifest_error or "manifeste introuvable") + ") : rebranchez le disque de la sauvegarde.")
        return dg
    dg.text = ("Le fichier diffère de l'original : l'écriture a peut-être eu lieu sans être vérifiée. "
               "« Vérifier et valider » le compare à la sauvegarde (coordonnées, autres métadonnées, pixels) ; "
               "« Restaurer l'original… » le remplace par la sauvegarde.")
    dg.can_validate = True
    dg.can_restore = True
    return dg


def settle(journal: J.Journal, dg: Diagnosis) -> bool:
    """Classe l'opération d'après le diagnostic quand les empreintes prouvent son état. Seul le journal change."""
    if dg.settle is None:
        return False
    status, message = dg.settle
    e = dg.entry
    journal.record(e.op_id, e.kind, e.path, status, "", message,
                   {"settled": time.time(), "settled_sha": dg.current_sha})
    if e.kind == "restore" and status == J.RESTORED:
        src = (dg.manifest or {}).get("operation") or e.source_op
        if src and (dg.manifest or {}).get("kind") == "gps":
            journal.record(src, "gps", e.path, J.RESTORED, "", "Original restauré.")
    return True


def stash_temp(dg: Diagnosis, temp: str) -> str:
    """Range le fichier temporaire d'iphotor ``temp`` dans le dossier de sauvegarde de l'opération (renommage
    sur le même disque, rien n'est supprimé ni écrasé). Renvoie le nouveau chemin."""
    if temp not in dg.temps:
        raise WriteRefused(E.TEMPORAIRE, "Ce fichier n'est pas un temporaire de cette opération.")
    if dg.manifest is None:
        raise WriteRefused(E.TEMPORAIRE, "La sauvegarde de l'opération est indisponible : le fichier temporaire "
                           "reste où il est.")
    st = os.lstat(temp)
    if not stat.S_ISREG(st.st_mode):
        raise WriteRefused(E.TEMPORAIRE, "Ce n'est pas un fichier ordinaire.")
    op_dir = os.path.dirname(dg.entry.manifest)
    if os.stat(op_dir).st_dev != st.st_dev:
        raise WriteRefused(E.TEMPORAIRE, "La sauvegarde est sur un autre disque : le fichier temporaire reste où "
                           "il est (il peut être retiré à la main ; l'original n'en dépend pas).")
    base, ext = os.path.splitext(STASHED_NAME)
    dest = os.path.join(op_dir, STASHED_NAME)
    n = 1
    while os.path.lexists(dest):
        n += 1
        dest = os.path.join(op_dir, f"{base}-{n}{ext}")
    os.rename(temp, dest)
    sauvegarde._fsync_dir(os.path.dirname(temp))
    sauvegarde._fsync_dir(op_dir)
    return dest
