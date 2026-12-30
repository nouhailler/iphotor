"""Contrôle d'autorisation du mode WRITE (plan V5, § 3) : un fichier peut-il être modifié ?

Lecture seule : ``os.stat``, ``os.lstat``, ``os.access``, ``os.statvfs`` et la lecture du fichier
(SHA-256, en-tête). Chaque refus est une ``WriteRefused`` avec un code stable. Le contrôle ne fait
confiance ni au chemin reçu ni à l'interface : il résout lui-même le chemin et remonte les parents.
"""

from __future__ import annotations

import hashlib
import os
import stat
import sys
from dataclasses import dataclass
from typing import Iterable, Optional

from .. import osutil
from . import erreurs as E
from .erreurs import WriteRefused

JPEG_MAGIC = b"\xff\xd8\xff"
JPEG_EXTENSIONS = (".jpg", ".jpeg", ".jpe")   # ExifTool 13.25 choisit le format d'après l'extension (30/12)
APPLE_SUFFIXES = (".photoslibrary", ".photolibrary", ".migratedphotolibrary", ".aplibrary")
CHUNK = 1024 * 1024
BACKUP_MARKER = ".iphotor-sauvegardes"   # posé à la racine de chaque dossier de sauvegarde (étape 2)


@dataclass(frozen=True)
class FileState:
    """Empreinte d'un fichier à un instant : sert à repérer toute modification extérieure."""
    path: str          # chemin réel (aucun lien)
    dev: int
    ino: int
    size: int
    mtime_ns: int
    sha256: str

    def same_stat(self, st: os.stat_result) -> bool:
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) == (self.dev, self.ino, self.size, self.mtime_ns)


@dataclass(frozen=True)
class Context:
    """Ce que l'application sait de la photo ; vérifié, jamais cru sur parole."""
    mode_folder: bool                  # la photo est affichée dans le mode « Explorer un dossier »
    folder_root: str                   # racine du dossier ouvert
    protected: tuple = ()              # bibliothèques connues et autres sources (lecture seule)
    backup_dirs: tuple = ()            # dossiers de sauvegarde (étape 2) : jamais modifiables


def is_apple_library(directory: str) -> bool:
    """Le dossier est-il une bibliothèque iPhoto, Photos ou Aperture ? (mêmes signes que library_kind)"""
    name = os.path.basename(directory.rstrip(os.sep)).lower()
    if name.endswith(APPLE_SUFFIXES) or name.startswith("iphoto library"):
        return True
    try:
        if os.path.isfile(os.path.join(directory, "AlbumData.xml")):
            return True
        db = os.path.join(directory, "database")
        return any(os.path.isfile(os.path.join(db, n)) for n in ("Photos.sqlite", "photos.db", "Library.apdb"))
    except OSError:
        return True          # dans le doute : refus


def apple_library_above(path: str) -> Optional[str]:
    """Première bibliothèque Apple parmi les parents de ``path`` (jusqu'à la racine), ou None."""
    d = os.path.dirname(path)
    while True:
        if is_apple_library(d):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def backup_root_above(path: str) -> Optional[str]:
    """Premier dossier de sauvegarde d'iphotor (repéré par son marqueur) parmi les parents, ou None.
    Même si les réglages sont perdus, une sauvegarde n'est jamais modifiable."""
    d = os.path.dirname(path)
    while True:
        try:
            if os.path.isfile(os.path.join(d, BACKUP_MARKER)):
                return d
        except OSError:
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _no_link_below(root: str, path: str) -> None:
    """Aucun composant entre la racine ouverte et le fichier (compris) n'est un lien symbolique."""
    rel = os.path.relpath(path, root)
    if rel == os.curdir or rel.startswith(os.pardir + os.sep) or rel == os.pardir or os.path.isabs(rel):
        raise WriteRefused(E.HORS_RACINE, "Le fichier n'est pas dans le dossier ouvert.")
    cur = root
    for part in rel.split(os.sep):
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            raise WriteRefused(E.LIEN_SYMBOLIQUE, "Le fichier passe par un lien symbolique : "
                               "il reste en lecture seule.")


def check(path: str, ctx: Context, digest: bool = True, require_jpeg: bool = True) -> FileState:
    """Toutes les conditions du plan, § 3 (hors ExifTool, vérifié par le service). Lecture seule.
    ``require_jpeg=False`` sert à la restauration : le fichier à remplacer n'a pas à être un JPEG valide."""
    if not sys.platform.startswith("linux"):
        raise WriteRefused(E.PLATEFORME, "La modification des photos n'est proposée que sous Linux.")
    if not ctx.mode_folder or not ctx.folder_root:
        raise WriteRefused(E.MODE_NON_DOSSIER, "Seules les photos ouvertes par « Explorer un dossier » "
                           "peuvent être modifiées (pas les bibliothèques, albums virtuels ni historiques).")
    if not path or "\x00" in path:
        raise WriteRefused(E.FICHIER_ABSENT, "Aucun fichier.")
    root = os.path.abspath(ctx.folder_root)
    apath = os.path.abspath(path)
    if not os.path.lexists(apath):
        raise WriteRefused(E.FICHIER_ABSENT, "Le fichier est introuvable.")
    _no_link_below(root, apath)
    real = os.path.realpath(apath)
    if not osutil.is_inside(real, root) or osutil.canonical(real) == osutil.canonical(root):
        raise WriteRefused(E.HORS_RACINE, "Le fichier n'est pas dans le dossier ouvert.")
    lib = apple_library_above(real)
    if lib:
        raise WriteRefused(E.BIBLIOTHEQUE_APPLE, f"Le fichier se trouve dans une bibliothèque Apple ({lib}) : "
                           "iphotor n'y modifie jamais rien.")
    for p in ctx.protected:
        if p and osutil.is_inside(real, p):
            raise WriteRefused(E.SOURCE_PROTEGEE, f"Le fichier se trouve dans une bibliothèque consultée ({p}).")
    for b in ctx.backup_dirs:
        if b and osutil.is_inside(real, b):
            raise WriteRefused(E.DOSSIER_SAUVEGARDE, "Le fichier est une sauvegarde d'iphotor : "
                               "il n'est jamais modifié.")
    if backup_root_above(real):
        raise WriteRefused(E.DOSSIER_SAUVEGARDE, "Le fichier se trouve dans un dossier de sauvegarde d'iphotor : "
                           "il n'est jamais modifié.")
    try:
        st = os.lstat(real)
    except OSError as exc:
        raise WriteRefused(E.FICHIER_ABSENT, f"Fichier illisible : {exc.strerror or exc}") from None
    if not stat.S_ISREG(st.st_mode):
        raise WriteRefused(E.PAS_UN_FICHIER, "Ce n'est pas un fichier ordinaire.")
    if st.st_nlink != 1:
        raise WriteRefused(E.LIEN_PHYSIQUE, f"Le fichier a {st.st_nlink} noms sur le disque (liens physiques) : "
                           "le modifier changerait aussi les autres ; il reste en lecture seule.")
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise WriteRefused(E.PROPRIETAIRE, "Le fichier appartient à un autre utilisateur : il reste en lecture seule.")
    folder = os.path.dirname(real)
    try:
        if os.statvfs(folder).f_flag & getattr(os, "ST_RDONLY", 1):
            raise WriteRefused(E.DISQUE_LECTURE_SEULE, "Le disque est monté en lecture seule.")
    except OSError:
        pass
    if not os.access(real, os.R_OK | os.W_OK) or not os.access(folder, os.W_OK | os.X_OK):
        raise WriteRefused(E.PERMISSION, "Droits insuffisants pour modifier ce fichier ou son dossier.")
    if not require_jpeg:
        return FileState(real, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns,
                         sha256_of(real) if digest else "")
    try:
        with open(real, "rb") as f:
            head = f.read(3)
    except OSError as exc:
        raise WriteRefused(E.FICHIER_ABSENT, f"Fichier illisible : {exc.strerror or exc}") from None
    if head != JPEG_MAGIC:
        raise WriteRefused(E.FORMAT_NON_VALIDE, "Ce fichier n'est pas un JPEG (contenu examiné, pas l'extension) : "
                           "seuls les JPEG sont modifiables en V5.")
    try:
        from PIL import Image
        with Image.open(real) as im:
            fmt = im.format
    except Exception:
        fmt = None
    if fmt != "JPEG":
        raise WriteRefused(E.FORMAT_NON_VALIDE, "Pillow ne reconnaît pas ce fichier comme un JPEG valide.")
    ext = os.path.splitext(real)[1]
    if ext.lower() not in JPEG_EXTENSIONS:
        raise WriteRefused(E.FORMAT_NON_VALIDE, f"Ce fichier est un JPEG, mais son extension « {ext or '(aucune)'} » "
                           "ne l'est pas : ExifTool refuserait de l'écrire. Renommez-le en .jpg pour le modifier.")
    return FileState(real, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns,
                     sha256_of(real) if digest else "")


def unchanged(state: FileState, with_digest: bool = True) -> None:
    """Le fichier est-il toujours celui qui a été inspecté ? Sinon WriteRefused(FICHIER_MODIFIE)."""
    try:
        st = os.lstat(state.path)
    except OSError:
        raise WriteRefused(E.FICHIER_MODIFIE, "Le fichier a disparu depuis son inspection.") from None
    if not stat.S_ISREG(st.st_mode) or not state.same_stat(st):
        raise WriteRefused(E.FICHIER_MODIFIE, "Le fichier a été modifié ou remplacé depuis son inspection.")
    if with_digest and state.sha256 and sha256_of(state.path) != state.sha256:
        raise WriteRefused(E.FICHIER_MODIFIE, "Le contenu du fichier a changé depuis son inspection.")


def roots(values: Iterable[str]) -> tuple:
    return tuple(sorted({os.path.abspath(v) for v in values if v}))
