"""Sauvegardes et restauration du mode WRITE (plan V5, § 4).

Décisions de l'auteur (29/12) : un **dossier de sauvegarde choisi une fois par disque**, sur le même
système de fichiers que la photo, hors du dossier ouvert et hors des bibliothèques ; toutes les
sauvegardes sont gardées (aucune suppression automatique).

Arborescence ::

    <dossier de sauvegarde>/.iphotor-sauvegardes        marqueur (rien n'y est jamais modifiable)
    <dossier de sauvegarde>/AAAA/MM/<opération>/original.jpg
    <dossier de sauvegarde>/AAAA/MM/<opération>/manifeste.json

Ce module n'écrit que dans le dossier de sauvegarde, sauf ``restore`` qui remplace la photo par sa
copie vérifiée (temporaire dans le même dossier, puis ``os.replace``). Il ne supprime que les
fichiers temporaires qu'il a lui-même créés.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import time
from dataclasses import dataclass
from typing import Iterable, Optional

from .. import osutil
from . import autorisation
from . import erreurs as E
from .erreurs import WriteRefused

MANIFEST = "manifeste.json"
ORIGINAL = "original.jpg"
MANIFEST_VERSION = 1
MARGIN = 8 * 1024 * 1024            # place libre exigée en plus de la taille de la photo
CHUNK = autorisation.CHUNK


# -- outils -----------------------------------------------------------------------------------
def _fsync_dir(directory: str) -> None:
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _now_iso(ts: Optional[float] = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(ts if ts is not None else time.time()))


def _write_json_atomic(path: str, data: dict) -> None:
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, default=str)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        _unlink_quiet(tmp)
        raise
    _fsync_dir(os.path.dirname(path))


def _unlink_quiet(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _copy_verified(src: str, dst_tmp: str, expected_sha: str = "") -> tuple[str, int]:
    """Copie octet par octet dans un fichier NOUVEAU (O_EXCL), fsync ; renvoie (sha256, taille) lus
    sur la source pendant la copie. ``expected_sha`` : la source doit avoir ce contenu."""
    h = hashlib.sha256()
    size = 0
    fd = os.open(dst_tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with open(src, "rb") as fin, os.fdopen(fd, "wb") as fout:
            for chunk in iter(lambda: fin.read(CHUNK), b""):
                h.update(chunk)
                size += len(chunk)
                fout.write(chunk)
            fout.flush()
            os.fsync(fout.fileno())
    except BaseException:
        _unlink_quiet(dst_tmp)
        raise
    digest = h.hexdigest()
    if expected_sha and digest != expected_sha:
        _unlink_quiet(dst_tmp)
        raise WriteRefused(E.FICHIER_MODIFIE, "Le contenu du fichier a changé pendant la copie : rien n'a été fait.")
    return digest, size


def mount_point(path: str) -> str:
    p = os.path.realpath(path)
    while not os.path.ismount(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def free_space(directory: str) -> int:
    try:
        v = os.statvfs(directory)
        return v.f_bavail * v.f_frsize
    except OSError:
        return -1


# -- dossier de sauvegarde ---------------------------------------------------------------------
DEDICATED_NAME = "Sauvegardes iphotor"


def is_backup_root(directory: str) -> bool:
    return os.path.isfile(os.path.join(directory, autorisation.BACKUP_MARKER))


def check_backup_root(directory: str, photo_path: str, folder_root: str = "",
                      protected: Iterable[str] = (), dedicated: bool = True) -> str:
    """Le dossier convient-il pour sauvegarder ``photo_path`` ? Renvoie son chemin réel, ou lève
    WriteRefused(SAUVEGARDE_DOSSIER) avec la raison. Lecture seule.

    ``dedicated`` : le dossier doit être un espace dédié (vide, ou déjà un dossier de sauvegarde
    d'iphotor). Sinon, tout ce qu'il contient deviendrait non modifiable (marqueur)."""
    if not directory:
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Aucun dossier de sauvegarde n'a été choisi.")
    if os.path.islink(directory.rstrip(os.sep) or os.sep):
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Le dossier de sauvegarde ne doit pas être un lien symbolique.")
    real = os.path.realpath(directory)
    if not os.path.isdir(real):
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, f"Le dossier de sauvegarde est introuvable ({real}) : "
                           "le disque est peut-être débranché.")
    photo = os.path.realpath(photo_path)
    try:
        same_fs = os.stat(real).st_dev == os.stat(photo).st_dev
    except OSError as exc:
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, f"Dossier illisible : {exc.strerror or exc}") from None
    if not same_fs:
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Le dossier de sauvegarde doit être sur le même disque que la photo "
                           f"(disque de la photo : {mount_point(photo)}).")
    if folder_root:
        root = os.path.realpath(folder_root)
        if osutil.is_inside(real, root):
            raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Le dossier de sauvegarde ne doit pas être dans le dossier ouvert.")
        if dedicated and osutil.is_inside(root, real):
            raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Le dossier ouvert ne doit pas être dans le dossier de sauvegarde.")
    if autorisation.is_apple_library(real) or autorisation.apple_library_above(os.path.join(real, "x")):
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Le dossier de sauvegarde ne doit pas être dans une bibliothèque Apple.")
    for p in protected:
        if p and osutil.is_inside(real, p):
            raise WriteRefused(E.SAUVEGARDE_DOSSIER, f"Le dossier de sauvegarde ne doit pas se trouver dans une "
                               f"source consultée ({p}).")
    if autorisation.backup_root_above(os.path.join(real, "x")) not in (None, real):
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Ce dossier se trouve déjà dans un dossier de sauvegarde d'iphotor.")
    if dedicated and not is_backup_root(real):
        try:
            busy = any(True for _ in os.scandir(real))
        except OSError as exc:
            raise WriteRefused(E.SAUVEGARDE_DOSSIER, f"Dossier illisible : {exc.strerror or exc}") from None
        if busy:
            raise WriteRefused(E.SAUVEGARDE_NON_DEDIE, "Le dossier de sauvegarde doit être un espace dédié : "
                               "un dossier vide, ou un dossier de sauvegarde d'iphotor.")
    try:
        if os.statvfs(real).f_flag & getattr(os, "ST_RDONLY", 1):
            raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Le disque du dossier de sauvegarde est en lecture seule.")
    except OSError:
        pass
    if not os.access(real, os.W_OK | os.X_OK):
        raise WriteRefused(E.SAUVEGARDE_DOSSIER, "Droits insuffisants pour écrire dans le dossier de sauvegarde.")
    return real


def make_dedicated(parent: str, photo_path: str, folder_root: str = "", protected: Iterable[str] = ()) -> str:
    """Crée « Sauvegardes iphotor » dans ``parent`` (choisi par l'utilisateur, qui l'a confirmé),
    ou reprend ce dossier s'il existe déjà et convient. Renvoie son chemin réel."""
    base = check_backup_root(parent, photo_path, folder_root, protected, dedicated=False)
    target = os.path.join(base, DEDICATED_NAME)
    if not os.path.isdir(target):
        try:
            os.mkdir(target, 0o700)
        except OSError as exc:
            raise WriteRefused(E.SAUVEGARDE_DOSSIER, f"Impossible de créer « {DEDICATED_NAME} » : "
                               f"{exc.strerror or exc}") from None
    real = check_backup_root(target, photo_path, folder_root, protected)
    ensure_marker(real)
    return real


def suggest_parent(photo_path: str, folder_root: str = "", protected: Iterable[str] = ()) -> Optional[str]:
    """Où proposer de créer « Sauvegardes iphotor » : la racine du disque de la photo (disque externe),
    sinon le dossier personnel (s'il est sur le même disque), sinon le dossier qui contient le dossier
    ouvert. Le premier emplacement qui convient est renvoyé ; rien n'est créé. Lecture seule."""
    photo = os.path.realpath(photo_path)
    mount = mount_point(photo)
    candidates = []
    if mount != os.sep:
        candidates.append(mount)
    candidates.append(os.path.expanduser("~"))
    if folder_root:
        candidates.append(os.path.dirname(os.path.realpath(folder_root)))
    protected = list(protected)
    for c in candidates:
        try:
            return check_backup_root(c, photo, folder_root, protected, dedicated=False)
        except WriteRefused:
            continue
    return None


def find_backup_root(photo_path: str, roots: Iterable[str]) -> Optional[str]:
    """Le dossier de sauvegarde retenu pour le disque de la photo (même st_dev), s'il est présent."""
    try:
        dev = os.stat(os.path.realpath(photo_path)).st_dev
    except OSError:
        return None
    for r in roots:
        try:
            if r and os.path.isdir(r) and os.stat(r).st_dev == dev:
                return os.path.realpath(r)
        except OSError:
            continue
    return None


def ensure_marker(root: str) -> None:
    m = os.path.join(root, autorisation.BACKUP_MARKER)
    if os.path.isfile(m):
        return
    _write_json_atomic(m, {"iphotor": "dossier de sauvegarde du mode WRITE",
                           "note": "Copies exactes des photos avant modification. Ne rien modifier ici : "
                                   "iphotor s'en sert pour restaurer les originaux.",
                           "created": _now_iso()})


# -- sauvegarde -----------------------------------------------------------------------------
@dataclass(frozen=True)
class Backup:
    op_id: str
    directory: str           # <racine>/AAAA/MM/<op>
    original: str            # copie vérifiée
    manifest: str
    sha256: str
    size: int


def create(state: autorisation.FileState, root: str, op_id: str, kind: str, *,
           metadata_before: Optional[dict] = None, exiftool_version: str = "",
           planned: Optional[dict] = None) -> Backup:
    """Copie complète et vérifiée de la photo (plan § 4, étapes 1 à 6). Lève WriteRefused, sans
    rien laisser derrière soi, si la copie ne peut être faite ou vérifiée."""
    autorisation.unchanged(state, with_digest=False)
    try:
        st = os.stat(state.path)
    except OSError as exc:
        raise WriteRefused(E.FICHIER_MODIFIE, f"Fichier illisible : {exc.strerror or exc}") from None
    free = free_space(root)
    if 0 <= free < state.size + MARGIN:
        raise WriteRefused(E.DISQUE_PLEIN, "Pas assez de place sur le disque pour la sauvegarde : "
                           "rien n'a été modifié.")
    when = time.localtime()
    month_dir = os.path.join(root, time.strftime("%Y", when), time.strftime("%m", when))
    op_dir = os.path.join(month_dir, op_id)
    created_dirs: list[str] = []
    try:
        ensure_marker(root)
        for d in (os.path.dirname(month_dir), month_dir):
            if not os.path.isdir(d):
                os.mkdir(d, 0o700)
                created_dirs.append(d)
        os.mkdir(op_dir, 0o700)          # échoue si l'opération existe déjà : jamais d'écrasement
        created_dirs.append(op_dir)
        dst = os.path.join(op_dir, ORIGINAL)
        tmp = dst + ".tmp"
        digest, size = _copy_verified(state.path, tmp, state.sha256)
        os.replace(tmp, dst)
        _fsync_dir(op_dir)
        autorisation.unchanged(state, with_digest=False)
        # vérification de la copie elle-même, relue sur le disque
        if os.path.getsize(dst) != state.size or size != state.size:
            raise WriteRefused(E.SAUVEGARDE_ECHEC, "La taille de la sauvegarde ne correspond pas à l'original.")
        if autorisation.sha256_of(dst) != digest or (state.sha256 and digest != state.sha256):
            raise WriteRefused(E.SAUVEGARDE_ECHEC, "L'empreinte de la sauvegarde ne correspond pas à l'original.")
        manifest = {
            "version": MANIFEST_VERSION,
            "operation": op_id,
            "kind": kind,
            "created": _now_iso(),
            "photo": {"path": state.path, "name": os.path.basename(state.path), "size": state.size,
                      "sha256": digest, "mtime_ns": state.mtime_ns, "atime_ns": st.st_atime_ns,
                      "mode": stat.S_IMODE(st.st_mode), "dev": state.dev, "ino": state.ino},
            "backup": {"file": ORIGINAL, "size": size, "sha256": digest, "verified": _now_iso()},
            "exiftool": exiftool_version,
            "metadata_before": metadata_before or {},
            "planned": planned or {},
            "after": None,             # état du fichier après écriture (étape 3)
            "restorations": [],
        }
        mpath = os.path.join(op_dir, MANIFEST)
        _write_json_atomic(mpath, manifest)
    except WriteRefused:
        _rollback(op_dir, created_dirs)
        raise
    except OSError as exc:
        _rollback(op_dir, created_dirs)
        if getattr(exc, "errno", None) == 28:
            raise WriteRefused(E.DISQUE_PLEIN, "Le disque est plein : la sauvegarde n'a pas pu être faite ; "
                               "rien n'a été modifié.") from None
        raise WriteRefused(E.SAUVEGARDE_ECHEC, f"La sauvegarde n'a pas pu être faite : {exc.strerror or exc}") from None
    return Backup(op_id, op_dir, dst, mpath, digest, size)


def _rollback(op_dir: str, created_dirs: list[str]) -> None:
    """Supprime ce que ``create`` a créé (et seulement cela) après un échec."""
    if op_dir in created_dirs:
        for name in (ORIGINAL, ORIGINAL + ".tmp", MANIFEST, MANIFEST + ".tmp"):
            _unlink_quiet(os.path.join(op_dir, name))
    for d in reversed(created_dirs):
        try:
            os.rmdir(d)          # seulement s'il est vide
        except OSError:
            pass


def read_manifest(manifest_path: str) -> dict:
    try:
        with open(manifest_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, "La sauvegarde est introuvable : le disque est peut-être "
                           "débranché, ou le dossier a été déplacé.") from None
    except (OSError, ValueError) as exc:
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, f"Manifeste de sauvegarde illisible : {exc}") from None
    if not isinstance(data, dict) or data.get("version") != MANIFEST_VERSION or "photo" not in data:
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, "Manifeste de sauvegarde inconnu ou incomplet.")
    return data


def verify(manifest_path: str) -> dict:
    """La sauvegarde est-elle présente et intacte ? Renvoie le manifeste, ou lève SAUVEGARDE_INVALIDE."""
    m = read_manifest(manifest_path)
    b = m.get("backup") or {}
    copy = os.path.join(os.path.dirname(manifest_path), b.get("file") or ORIGINAL)
    try:
        st = os.lstat(copy)
    except OSError:
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, "La copie de sauvegarde est introuvable.") from None
    if not stat.S_ISREG(st.st_mode) or st.st_size != b.get("size"):
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, "La copie de sauvegarde n'a pas la taille attendue.")
    if autorisation.sha256_of(copy) != b.get("sha256"):
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, "La copie de sauvegarde a été altérée (empreinte différente).")
    return m


def update_manifest(manifest_path: str, **changes) -> dict:
    m = read_manifest(manifest_path)
    for k, v in changes.items():
        if k == "restoration":
            m.setdefault("restorations", []).append(v)
        else:
            m[k] = v
    _write_json_atomic_replace(manifest_path, m)
    return m


def _write_json_atomic_replace(path: str, data: dict) -> None:
    tmp = path + ".tmp"
    _unlink_quiet(tmp)
    _write_json_atomic(path, data)


# -- restauration ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RestorePlan:
    manifest_path: str
    manifest: dict
    target: autorisation.FileState       # état actuel du fichier à remplacer
    identical: bool                      # le fichier actuel est déjà identique à la sauvegarde
    matches_written: Optional[bool]      # égal à l'état écrit par iphotor (None : aucune écriture connue)

    @property
    def changed_since(self) -> bool:
        """Le fichier a changé depuis la dernière écriture d'iphotor (ou depuis la sauvegarde)."""
        if self.identical:
            return False
        return self.matches_written is not True


def plan_restore(manifest_path: str, ctx: autorisation.Context) -> RestorePlan:
    """Étapes 1 et 3 de la restauration (plan § 4) : sauvegarde intacte, état actuel du fichier.
    Lecture seule ; la confirmation (étape 2) revient à l'interface."""
    m = verify(manifest_path)
    path = m["photo"]["path"]
    target = autorisation.check(path, ctx, digest=True, require_jpeg=False)
    if target.path != path:
        raise WriteRefused(E.HORS_RACINE, "Le fichier à restaurer n'est plus au même emplacement.")
    after = m.get("after") or {}
    identical = target.sha256 == m["backup"]["sha256"]
    matches = (target.sha256 == after.get("sha256")) if after.get("sha256") else None
    return RestorePlan(manifest_path, m, target, identical, matches)


def restore(plan: RestorePlan) -> str:
    """Remplace la photo par sa sauvegarde (plan § 4, étapes 4 et 5). Renvoie le SHA-256 final, égal à
    celui de l'original. Le fichier actuel ne doit pas avoir changé depuis ``plan_restore``."""
    m = plan.manifest
    photo = m["photo"]
    target = plan.target
    copy = os.path.join(os.path.dirname(plan.manifest_path), m["backup"].get("file") or ORIGINAL)
    folder = os.path.dirname(target.path)
    tmp = os.path.join(folder, f".iphotor-restauration-{m['operation']}.jpg")
    autorisation.unchanged(target, with_digest=True)
    try:
        digest, _size = _copy_verified(copy, tmp, m["backup"]["sha256"])
    except WriteRefused as exc:
        raise WriteRefused(E.SAUVEGARDE_INVALIDE, "La sauvegarde a changé pendant la copie : "
                           "rien n'a été restauré.") from exc
    except OSError as exc:
        raise WriteRefused(E.RESTAURATION_ECHEC, f"La restauration n'a pas pu commencer : {exc.strerror or exc}") from None
    try:
        os.chmod(tmp, int(photo.get("mode", 0o644)) & 0o7777)
        os.utime(tmp, ns=(int(photo.get("atime_ns") or photo["mtime_ns"]), int(photo["mtime_ns"])))
        if autorisation.sha256_of(tmp) != digest:
            raise WriteRefused(E.RESTAURATION_ECHEC, "La copie temporaire ne correspond pas à la sauvegarde.")
        autorisation.unchanged(target, with_digest=False)
        os.replace(tmp, target.path)
    except WriteRefused:
        _unlink_quiet(tmp)
        raise
    except OSError as exc:
        _unlink_quiet(tmp)
        raise WriteRefused(E.RESTAURATION_ECHEC, f"La restauration a échoué ; le fichier n'a pas été "
                           f"remplacé : {exc.strerror or exc}") from None
    _fsync_dir(folder)
    final = autorisation.sha256_of(target.path)
    if final != photo["sha256"]:
        raise WriteRefused(E.RESTAURATION_ECHEC, "Après restauration, l'empreinte du fichier diffère de "
                           "l'original : la sauvegarde reste disponible.")
    return final
