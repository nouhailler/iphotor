#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
iphotor — Explorateur en lecture seule d'une ancienne bibliothèque iPhoto ou Photos (1 à 4),
et de n'importe quel dossier d'images (mode « Explorer un dossier »).

Version 2.1

Principe fondamental : la bibliothèque iPhoto et les dossiers consultés ne sont JAMAIS modifiés.
  * Tous les fichiers de la bibliothèque sont ouverts en lecture seule ("rb").
  * Aucun fichier n'est créé, déplacé, renommé ou supprimé dans la bibliothèque.
  * L'index et le cache des miniatures sont stockés dans
    ~/.cache/photoexplorer_iphoto/ (ou $XDG_CACHE_HOME/photoexplorer_iphoto/).
  * Les miniatures des dossiers explorés vont dans ~/.cache/photoexplorer_iphoto/dossiers/.
  * Les favoris et les tags sont enregistrés dans ~/.local/share/iphotor/annotations.sqlite3.
  * Les copies (« Copier vers un dossier… ») ne lisent que les fichiers sources ; elles sont
    refusées vers une bibliothèque ou un dossier consulté et ne remplacent jamais un fichier.

Interface (1.5) : design system centralisé (PALETTES / COLORS, Theme, Icons) ; thème clair
par défaut et thème sombre facultatif ; icônes vectorielles dessinées localement avec Pillow.

Utilisation :
    ./iphotor.py                       interface graphique
    ./iphotor.py --bibliotheque CHEMIN interface graphique sur une autre bibliothèque
    ./iphotor.py --reindexer           force la reconstruction de l'index
    ./iphotor.py --verifier            contrôle de cohérence (sans interface)
"""

from __future__ import annotations

import argparse
import bisect
import calendar
import concurrent.futures
from collections import Counter
import datetime as _dt
import gc
import hashlib
import heapq
import io
import json
import math
import os
import plistlib
import queue
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unicodedata
from dataclasses import dataclass
from typing import Callable, Iterable, Optional

# Tkinter et Pillow ne sont importés « mollement » que pour permettre
# l'utilisation de --verifier / --reindexer sans interface graphique.
try:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import filedialog, messagebox, ttk
except ImportError:  # pragma: no cover - dépend de l'installation
    tk = None  # type: ignore

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageOps
    Image.MAX_IMAGE_PIXELS = 400_000_000  # grands scans tolérés
except ImportError:  # pragma: no cover
    Image = None  # type: ignore

try:
    from PIL import ImageTk
except ImportError:  # pragma: no cover
    ImageTk = None  # type: ignore

# Facultatifs : HEIC via Pillow (pillow-heif) et développement des RAW (rawpy).
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    PILLOW_HEIF = True
except Exception:
    PILLOW_HEIF = False
try:
    import rawpy  # type: ignore
except Exception:
    rawpy = None  # type: ignore

def _setup_streams() -> None:
    """Sorties standard sûres sur tous les systèmes.

    Exécutable Windows sans console (PyInstaller --windowed) : sys.stdout et sys.stderr valent None ;
    les options en ligne de commande (--diagnostic…) s'affichent alors dans la console qui a lancé
    le programme, sinon les messages sont ignorés. IPHOTOR_STDOUT=<fichier> redirige tout vers un
    fichier (tests de l'exécutable). Un caractère non représentable n'interrompt jamais l'affichage.
    """
    target = os.environ.get("IPHOTOR_STDOUT")
    if target:
        sys.stdout = sys.stderr = open(target, "w", encoding="utf-8", buffering=1)
        return
    if sys.stdout is None or sys.stderr is None:
        stream = None
        if os.name == "nt" and len(sys.argv) > 1:
            try:
                import ctypes
                if ctypes.windll.kernel32.AttachConsole(-1):     # console du programme appelant
                    stream = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            except (OSError, AttributeError):
                stream = None
        stream = stream or open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


_setup_streams()

# Logique des fonctionnalités d'iphotor 2 (paquet iphotorlib, sans interface graphique),
# cherché à côté du script puis dans /usr/share/iphotor (paquet Debian).
_here = os.path.dirname(os.path.realpath(__file__))
for _dir in (_here, os.path.normpath(os.path.join(_here, "..", "share", "iphotor")), "/usr/share/iphotor"):
    if os.path.isdir(os.path.join(_dir, "iphotorlib")):
        if _dir in sys.path:
            sys.path.remove(_dir)
        sys.path.insert(0, _dir)      # la copie la plus proche du script est prioritaire
        break
try:
    from iphotorlib import (applemeta, collections as vcoll, deps as depcheck, duplicates as dupes,  # noqa: E402
                            export as mexport, folders as folderlib, geo, metadata as mdlib,
                            osutil, search as advsearch, stats as statlib, storage, timeline as tl)
    from iphotorlib import accueil  # noqa: E402
    from iphotorlib import exifexplorer as exiflib  # noqa: E402   V4 : explorateur EXIF
    from iphotorlib import voyage as voyagelib, projets as projetslib  # noqa: E402   V4 : carnets de voyages
    from iphotorlib import documents as doclib, cartefixe  # noqa: E402   V4 : documents, carte figée
    from iphotorlib.documents import carnet as _carnet, docx as _docx, html as _html, images as _images, \
        odt as _odt, pdf as _pdf  # noqa: E402,F401   (sous-modules chargés : doclib.html, doclib.odt…)
    from iphotorlib import nuages as nuageslib  # noqa: E402
    from iphotorlib import tiles as tilelib  # noqa: E402
    from iphotorlib import lieux as lieuxlib  # noqa: E402
    from iphotorlib import design as ds  # noqa: E402   V3 : Photo Library Studio Design System
    from iphotorlib.photos5 import Photos5Parser  # noqa: E402
except ImportError as _exc:  # installation incomplète : message clair plutôt qu'une trace Python
    sys.stderr.write("iphotor : le dossier « iphotorlib » est introuvable (il doit se trouver à côté de "
                     f"iphotor.py ou dans /usr/share/iphotor).\nDétail : {_exc}\n")
    sys.exit(3)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

APP_NAME = "iphotor"
APP_VERSION = "3.0.0"

# Emplacement par défaut (nom standard sous macOS) ; sinon, choisir via « Ouvrir une bibliothèque ».
DEFAULT_LIBRARY = os.path.expanduser("~/Pictures/iPhoto Library")
XML_NAME = "AlbumData.xml"

# Linux : ~/.cache, ~/.config (ou variables XDG) ; Windows : %LOCALAPPDATA% et %APPDATA%
CACHE_DIR = os.path.join(osutil.cache_home(), "photoexplorer_iphoto")
CONFIG_PATH = os.path.join(osutil.config_home(), "iphotor", "config.json")
MAX_RECENT = 10
INDEX_SCHEMA_VERSION = "6"

PAGE_SIZE = 100            # nombre maximal de photos par page
THUMB_SIZE = 160           # taille d'affichage des vignettes (px)
THUMB_CACHE_SIZE = 200     # taille des vignettes stockées dans le cache
TILE_W = 184
TILE_H = 228
THUMB_WORKERS = 4

APPLE_EPOCH = _dt.datetime(2001, 1, 1)   # origine des « TimerInterval »

IMAGE_EXTS = {".jpg", ".jpeg", ".jpe", ".png", ".bmp", ".gif", ".tif", ".tiff"}
VIDEO_EXTS = {".mov", ".mpg", ".mpeg", ".avi", ".mp4", ".m4v", ".3gp", ".mts", ".wmv"}
RAW_EXTS = {".cr2", ".crw", ".nef", ".arw", ".orf", ".raf", ".dng", ".rw2", ".pef"}
# RAW au format TIFF dont on sait extraire l'aperçu JPEG intégré
RAW_TIFF_EXTS = {".cr2", ".nef", ".arw", ".dng", ".pef", ".srw"}
HEIF_EXTS = {".heic", ".heif"}

# Types d'albums iPhoto -> catégorie interne
KIND_ALBUM = "album"
KIND_SMART = "smart"
KIND_FOLDER = "folder"
KIND_EVENT = "event"
KIND_SPECIAL = "special"
KIND_ALL = "all"

# Modes de l'interface
MODE_LIBRARY = "library"   # bibliothèque iPhoto / Photos
MODE_FOLDER = "folder"     # dossier indépendant
MODE_COLLECTIONS = "collections"   # albums virtuels (références multi-sources)


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------

def normalize_text(value: str) -> str:
    """Texte normalisé pour la recherche : minuscules, sans accents."""
    if not value:
        return ""
    value = value.replace("\xa0", " ").replace(" ", " ")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return value.casefold()


def timer_interval_to_datetime(value) -> Optional[_dt.datetime]:
    """Convertit un « TimerInterval » Apple (secondes depuis 2001-01-01)."""
    if value is None:
        return None
    try:
        return APPLE_EPOCH + _dt.timedelta(seconds=float(value))
    except (TypeError, ValueError, OverflowError):
        return None


def format_date(value, with_time: bool = True) -> str:
    d = timer_interval_to_datetime(value)
    if d is None:
        return ""
    return d.strftime("%d/%m/%Y %H:%M") if with_time else d.strftime("%d/%m/%Y")


def format_count(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def plural(n: int, singular: str, plural_form: Optional[str] = None) -> str:
    return f"{format_count(n)} {singular if n <= 1 else (plural_form or singular + 's')}"


def file_ext(path: Optional[str]) -> str:
    return os.path.splitext(path or "")[1].lower()


def is_inside(path: str, directory: str) -> bool:
    """Vrai si `path` se trouve dans `directory` (après résolution ; casse ignorée sous Windows).
    Garde-fou de lecture seule : une seule implémentation, osutil.is_inside."""
    return osutil.is_inside(path, directory)


def _as_int(value) -> Optional[int]:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", "replace")
        except Exception:
            return ""
    return str(value)


# ---------------------------------------------------------------------------
# Modèle de données
# ---------------------------------------------------------------------------

@dataclass
class Photo:
    id: int
    guid: str
    caption: str
    comment: str
    rating: int
    roll_id: Optional[int]
    media_type: str
    image_path: str
    original_path: str
    thumb_path: str
    date: Optional[float]
    mod_date: Optional[float]
    filename: str
    event_name: str = ""
    size: int = 0          # taille du fichier (mode « Explorer un dossier »)
    folder: str = ""       # sous-dossier relatif au dossier ouvert ("" = le dossier lui-même)
    source: str = ""       # "folder" pour une image d'un dossier indépendant
    ref: Optional[tuple] = None   # albums virtuels : (portée, clé) de la photo d'origine

    @property
    def is_video(self) -> bool:
        return self.media_type.lower() == "movie" or file_ext(self.image_path) in VIDEO_EXTS

    @property
    def label(self) -> str:
        """Légende si elle apporte une information, sinon nom de fichier."""
        stem = os.path.splitext(self.filename)[0]
        if self.caption and self.caption != stem and self.caption != self.filename:
            return self.caption
        return self.filename or self.caption or f"Photo {self.id}"


@dataclass
class Album:
    id: int
    name: str
    kind: str
    raw_type: str
    parent_id: Optional[int]
    position: int
    photo_count: int
    date: Optional[float]
    roll_id: Optional[int]
    guid: str
    year: Optional[int]
    first_date: Optional[float] = None


# ---------------------------------------------------------------------------
# LibraryManager : accès à la bibliothèque et conversion des chemins
# ---------------------------------------------------------------------------

class LibraryManager:
    """Accès (lecture seule) à la bibliothèque et conversion des chemins macOS."""

    def __init__(self, root: str):
        self.root = os.path.abspath(root.rstrip("/")) if root else DEFAULT_LIBRARY
        self.xml_path = os.path.join(self.root, XML_NAME)
        # Chemin de la bibliothèque tel qu'enregistré sous macOS ;
        # mis à jour depuis l'index (« Archive Path » du XML).
        self.mac_root = "/Volumes/" + os.path.basename(os.path.dirname(self.root)) + "/" + os.path.basename(self.root)
        self._lib_dirname = os.path.basename(self.root)

    # -- état --------------------------------------------------------------
    @property
    def kind(self) -> Optional[str]:
        return library_kind(self.root)

    @property
    def data_files(self) -> list[str]:
        """Fichiers dont dépend l'index : AlbumData.xml, ou la base Photos (+ son journal WAL)."""
        if self.kind == LIB_PHOTOS:
            db = photos_db_path(self.root)
            return [db, db + "-wal"] if db else []
        if self.kind == LIB_PHOTOS_NEW:
            db = os.path.join(self.root, "database", "Photos.sqlite")
            return [db, db + "-wal"]
        return [self.xml_path]

    def is_available(self) -> bool:
        files = self.data_files
        return os.path.isdir(self.root) and bool(files) and os.path.isfile(files[0])

    def unavailable_message(self) -> str:
        return (
            "La bibliothèque est inaccessible.\n\n"
            f"Chemin attendu :\n{self.root}\n\n"
            "Vérifiez que le disque externe qui contient la bibliothèque est bien "
            "branché et monté, puis utilisez « Fichier › Recharger la bibliothèque » "
            "ou « Fichier › Ouvrir une bibliothèque… »."
        )

    def set_mac_root(self, archive_path: str) -> None:
        if archive_path:
            self.mac_root = archive_path.rstrip("/")

    # -- chemins -----------------------------------------------------------
    def to_linux(self, mac_path: str) -> str:
        """Convertit un chemin macOS enregistré dans le XML en chemin Linux."""
        if not mac_path:
            return ""
        p = mac_path
        if p == self.mac_root or p.startswith(self.mac_root + "/"):
            return osutil.local_path(self.root + p[len(self.mac_root):])
        # Variante : même volume, mais casse ou nom de volume différent.
        marker = "/" + self._lib_dirname + "/"
        idx = p.find(marker)
        if p.startswith("/Volumes/") and idx >= 0:
            return osutil.local_path(self.root + p[idx + len(marker) - 1:])
        # Chemin relatif à la bibliothèque (Photos 5+, cas rares d'iPhoto).
        if not p.startswith("/"):
            return osutil.local_path(os.path.join(self.root, p))
        return p

    @staticmethod
    def existing(path: str) -> Optional[str]:
        """Renvoie le chemin s'il existe (en tolérant NFC/NFD), sinon None."""
        if not path:
            return None
        try:
            if os.path.isfile(path):
                return path
            for form in ("NFD", "NFC"):
                alt = unicodedata.normalize(form, path)
                if alt != path and os.path.isfile(alt):
                    return alt
        except (OSError, ValueError):
            pass
        return None

    def original_exists(self, photo: Photo) -> bool:
        """La photo (ImagePath ou OriginalPath) est-elle présente sur le disque ?"""
        for mp in (photo.image_path, photo.original_path):
            if mp and self.existing(self.to_linux(mp)):
                return True
        return False

    def display_candidates(self, photo: Photo, for_thumbnail: bool) -> list[tuple[str, str]]:
        """Liste ordonnée (chemin Linux, origine) des fichiers affichables."""
        out: list[tuple[str, str]] = []
        order = (
            [("thumb", photo.thumb_path), ("image", photo.image_path), ("original", photo.original_path)]
            if for_thumbnail else
            [("image", photo.image_path), ("original", photo.original_path), ("thumb", photo.thumb_path)]
        )
        for origin, mp in order:
            if not mp:
                continue
            if not is_displayable(mp):
                continue  # vidéo, RAW non TIFF… : non décodés
            out.append((self.to_linux(mp), origin))
        return out

    def find_display_file(self, photo: Photo, for_thumbnail: bool) -> tuple[Optional[str], str]:
        for path, origin in self.display_candidates(photo, for_thumbnail):
            real = self.existing(path)
            if real:
                return real, origin
        return None, ""

    def assert_outside(self, path: str) -> None:
        """Garde-fou : refuse toute écriture dans la bibliothèque."""
        if is_inside(path, self.root):
            raise PermissionError(
                f"Écriture refusée : {path} se trouve dans la bibliothèque iPhoto "
                "(la bibliothèque est en lecture seule)."
            )


# ---------------------------------------------------------------------------
# XMLParser : lecture et interprétation d'AlbumData.xml
# ---------------------------------------------------------------------------

class XMLParser:
    """Lit AlbumData.xml (plist XML) et produit des structures normalisées."""

    def __init__(self, xml_path: str):
        self.xml_path = xml_path
        self.data: dict = {}
        self.warnings: list[str] = []

    def load(self) -> None:
        with open(self.xml_path, "rb") as fh:          # lecture seule
            data = plistlib.load(fh)
        if not isinstance(data, dict):
            raise ValueError("AlbumData.xml n'a pas la structure attendue (dictionnaire racine absent).")
        self.data = data

    @property
    def archive_path(self) -> str:
        return _as_str(self.data.get("Archive Path"))

    @property
    def app_version(self) -> str:
        return _as_str(self.data.get("Application Version"))

    @staticmethod
    def key_list(entry: dict) -> list[int]:
        """Liste des identifiants de photos (KeyList ou KeyListString)."""
        raw = entry.get("KeyList")
        if raw is None:
            raw = entry.get("KeyListString")
        keys: list[int] = []
        if isinstance(raw, (list, tuple)):
            for k in raw:
                v = _as_int(k)
                if v is not None:
                    keys.append(v)
        elif isinstance(raw, (str, bytes)):
            for k in re.findall(r"\d+", _as_str(raw)):
                keys.append(int(k))
        return keys

    def photos(self) -> Iterable[dict]:
        master = self.data.get("Master Image List") or {}
        if not isinstance(master, dict):
            self.warnings.append("« Master Image List » absente ou invalide.")
            return
        for key, m in master.items():
            pid = _as_int(key)
            if pid is None or not isinstance(m, dict):
                self.warnings.append(f"Photo ignorée (entrée invalide) : {key!r}")
                continue
            image_path = _as_str(m.get("ImagePath"))
            original_path = _as_str(m.get("OriginalPath"))
            filename = os.path.basename(original_path or image_path)
            yield {
                "id": pid,
                "guid": _as_str(m.get("GUID")),
                "caption": _as_str(m.get("Caption")).strip(),
                "comment": _as_str(m.get("Comment")).strip(),
                "rating": _as_int(m.get("Rating")) or 0,
                "roll_id": _as_int(m.get("Roll")),
                "media_type": _as_str(m.get("MediaType")) or "Image",
                "image_path": image_path,
                "original_path": original_path,
                "thumb_path": _as_str(m.get("ThumbPath")),
                "date": _as_float(m.get("DateAsTimerInterval")),
                "mod_date": _as_float(m.get("MetaModDateAsTimerInterval")) or _as_float(m.get("ModDateAsTimerInterval")),
                "filename": filename,
            }

    def rolls(self) -> list[dict]:
        out = []
        for r in self.data.get("List of Rolls") or []:
            if not isinstance(r, dict):
                continue
            rid = _as_int(r.get("RollID"))
            if rid is None:
                self.warnings.append("Événement (Roll) sans RollID ignoré.")
                continue
            out.append({
                "roll_id": rid,
                "uuid": _as_str(r.get("ProjectUuid")),
                "name": _as_str(r.get("RollName")),
                "date": _as_float(r.get("RollDateAsTimerInterval")),
                "keys": self.key_list(r),
            })
        return out

    def albums(self) -> list[dict]:
        out = []
        for pos, a in enumerate(self.data.get("List of Albums") or []):
            if not isinstance(a, dict):
                continue
            aid = _as_int(a.get("AlbumId"))
            if aid is None:
                self.warnings.append(f"Album sans AlbumId ignoré : {a.get('AlbumName')!r}")
                continue
            out.append({
                "id": aid,
                "name": _as_str(a.get("AlbumName")).strip() or "(sans nom)",
                "raw_type": _as_str(a.get("Album Type")) or "Regular",
                "parent_id": _as_int(a.get("Parent")),
                "guid": _as_str(a.get("GUID")),
                "position": pos,
                "xml_count": _as_int(a.get("PhotoCount")),
                "date": _as_float(a.get("ProjectEarliestDateAsTimerInterval")),
                "keys": self.key_list(a),
            })
        return out


# ---------------------------------------------------------------------------
# PhotosDBParser : bibliothèques de l'app Photos 1 à 4 (macOS 10.10 à 10.14)
# ---------------------------------------------------------------------------

FR_MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")

# Identifiants des dossiers / événements / albums spéciaux dans l'index : les
# tables RKFolder, RKMoment et RKAlbum ont chacune leur propre numérotation.
PHOTOS_FOLDER_BASE = 10_000_000
PHOTOS_EVENT_BASE = 20_000_000
PHOTOS_SPECIAL_BASE = 30_000_000


def format_day_fr(value) -> str:
    d = timer_interval_to_datetime(value)
    if d is None:
        return ""
    return f"{d.day} {FR_MONTHS[d.month - 1]} {d.year}"


class PhotosDBParser:
    """Lit la base SQLite d'une bibliothèque Photos 1 à 4 (tables RK* héritées d'Aperture).

    La base n'est jamais ouverte dans la bibliothèque : elle est d'abord copiée,
    avec son journal WAL, dans le dossier de cache, puis lue depuis cette copie.
    Le schéma n'est pas documenté par Apple ; les champs absents sont tolérés.
    """

    def __init__(self, root: str, workdir: str, assert_outside: Callable[[str], None]):
        self.root = root
        self.workdir = workdir
        self.assert_outside = assert_outside
        self.warnings: list[str] = []
        self._tmpdir = ""
        self._photos: list[dict] = []
        self._albums: list[dict] = []
        self._rolls: list[dict] = []
        self.archive_path = ""
        self.app_version = "Photos"

    # -- lecture -----------------------------------------------------------
    def load(self) -> None:
        db = photos_db_path(self.root)
        if not db:
            raise FileNotFoundError("Base de la bibliothèque Photos introuvable (database/photos.db).")
        try:
            with open(os.path.join(self.root, "database", "DataModelVersion.plist"), "rb") as fh:
                dmv = plistlib.load(fh)
            self.app_version = f"Photos (schéma {dmv.get('LibrarySchemaVersion', '?')})"
        except (OSError, plistlib.InvalidFileException, ValueError):
            pass

        # Copie de la base (et du journal WAL) hors de la bibliothèque
        self._tmpdir = os.path.join(self.workdir, "photosdb.tmp")
        self.assert_outside(self._tmpdir)
        shutil.rmtree(self._tmpdir, ignore_errors=True)
        os.makedirs(self._tmpdir)
        copy = os.path.join(self._tmpdir, "photos.db")
        shutil.copyfile(db, copy)
        if os.path.isfile(db + "-wal"):
            shutil.copyfile(db + "-wal", copy + "-wal")
        con = sqlite3.connect(copy)
        con.row_factory = sqlite3.Row
        try:
            self._read(con)
        finally:
            con.close()

    def cleanup(self) -> None:
        if self._tmpdir:
            shutil.rmtree(self._tmpdir, ignore_errors=True)

    @staticmethod
    def _columns(con, table: str) -> set[str]:
        try:
            return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        except sqlite3.Error:
            return set()

    @staticmethod
    def _res_path(kind: str, rid: int) -> str:
        return f"resources/media/{kind}/{(rid >> 8) & 255:02x}/{(rid >> 16) & 255:02x}/fullsizeoutput_{rid:x}.jpeg"

    @staticmethod
    def _thumb_path(vid: int, adjustment: str) -> str:
        return (f"resources/proxies/derivatives/{(vid >> 8) & 255:02x}/{(vid >> 16) & 255:02x}/"
                f"{vid:x}/{adjustment or 'UNADJUSTEDNONRAW'}_thumb_{vid:x}.jpg")

    def _moment_name(self, blob, date) -> str:
        names: list[str] = []
        if blob:
            try:
                data = plistlib.loads(blob)
                for key in ("compoundNames", "compoundSecondaryNames"):
                    part = data.get(key) or {}
                    sorted_names = [n for n in part.get("sortedNames") or [] if n]
                    if sorted_names:
                        label = ", ".join(sorted_names)
                        if part.get("nameSuffix"):
                            label += f" ({part['nameSuffix']})"
                        names.append(label)
                        break
            except Exception:
                pass
        day = format_day_fr(date)
        if names:
            return f"{names[0]} — {day}" if day else names[0]
        return day or "Moment sans date"

    def _read(self, con) -> None:
        vcols = self._columns(con, "RKVersion")
        mcols = self._columns(con, "RKMaster")
        if not vcols or not mcols:
            raise ValueError("Base Photos non reconnue (tables RKVersion / RKMaster absentes).")

        def col(table_cols, alias, name, default="NULL"):
            return f"{alias}.{name}" if name in table_cols else default

        # Ressources générées par Photos (rendus JPEG pleine taille)
        version_res: dict[int, int] = {}
        master_res: dict[int, int] = {}
        if self._columns(con, "RKModelResource"):
            for r in con.execute(
                    "SELECT modelId, attachedModelId, attachedModelType FROM RKModelResource "
                    "WHERE resourceType = 4 AND UTI = 'public.jpeg' ORDER BY modelId"):
                (version_res if r["attachedModelType"] == 2 else master_res)[r["attachedModelId"]] = r["modelId"]

        # Aperçus « Previews/<…>/<uuid>/<fichier>.jpg » (anciennes bibliothèques)
        previews: dict[str, str] = {}
        prev_dir = os.path.join(self.root, "Previews")
        if os.path.isdir(prev_dir):
            for dirpath, _dirs, files in os.walk(prev_dir):
                for f in files:
                    if file_ext(f) in IMAGE_EXTS:
                        rel = os.path.relpath(os.path.join(dirpath, f), self.root)
                        previews[os.path.basename(dirpath)] = rel
        has_derivatives = os.path.isdir(os.path.join(self.root, "resources", "proxies", "derivatives"))

        # Moments -> événements
        moments: dict[str, dict] = {}
        if self._columns(con, "RKMoment"):
            for r in con.execute("SELECT modelId, uuid, startDate, reverseLocationData FROM RKMoment"):
                moments[r["uuid"]] = {"id": PHOTOS_EVENT_BASE + r["modelId"], "uuid": r["uuid"],
                                      "start": r["startDate"], "blob": r["reverseLocationData"], "keys": []}

        where = ["v.isInTrash = 0"] if "isInTrash" in vcols else []
        if "showInLibrary" in vcols:
            where.append("v.showInLibrary = 1")
        sql = f"""
            SELECT v.modelId AS vid, v.uuid AS vuuid, {col(vcols, 'v', 'name')} AS title,
                   {col(vcols, 'v', 'extendedDescription')} AS descr, {col(vcols, 'v', 'mainRating', '0')} AS rating,
                   {col(vcols, 'v', 'isFavorite', '0')} AS fav, {col(vcols, 'v', 'type', '2')} AS vtype,
                   {col(vcols, 'v', 'fileName')} AS vfile, {col(vcols, 'v', 'imageDate')} AS idate,
                   {col(vcols, 'v', 'imageTimeZoneOffsetSeconds', '0')} AS tz,
                   {col(vcols, 'v', 'lastModifiedDate')} AS mdate, {col(vcols, 'v', 'adjustmentUuid')} AS adj,
                   {col(vcols, 'v', 'momentUuid')} AS moment,
                   m.modelId AS mid, {col(mcols, 'm', 'imagePath')} AS mpath, {col(mcols, 'm', 'fileName')} AS mfile,
                   {col(mcols, 'm', 'UTI')} AS uti, {col(mcols, 'm', 'fileIsReference', '0')} AS ref
            FROM RKVersion v LEFT JOIN RKMaster m ON m.modelId = v.masterId
            {"WHERE " + " AND ".join(where) if where else ""}
            ORDER BY v.imageDate, v.modelId"""
        self._fav: list[int] = []
        by_uuid: dict[str, int] = {}
        for r in con.execute(sql):
            vid = r["vid"]
            master_rel = ""
            if r["mpath"] and not r["ref"]:
                master_rel = "Masters/" + r["mpath"].lstrip("/")
            image_rel = ""
            if vid in version_res:
                image_rel = self._res_path("version", version_res[vid])
            elif r["vuuid"] in previews:
                image_rel = previews[r["vuuid"]]
            elif r["mid"] in master_res and not (master_rel and file_ext(master_rel) in IMAGE_EXTS | HEIF_EXTS):
                image_rel = self._res_path("master", master_res[r["mid"]])
            else:
                image_rel = master_rel or (self._res_path("master", master_res[r["mid"]])
                                           if r["mid"] in master_res else "")
            original_rel = master_rel if master_rel != image_rel else ""
            thumb_rel = self._thumb_path(vid, r["adj"]) if has_derivatives else ""
            date = r["idate"] + (r["tz"] or 0) if r["idate"] is not None else None
            moment = moments.get(r["moment"]) if r["moment"] else None
            caption = (_as_str(r["title"])).strip()
            filename = _as_str(r["vfile"]) or _as_str(r["mfile"]) or os.path.basename(master_rel)
            self._photos.append({
                "id": vid, "guid": _as_str(r["vuuid"]), "caption": caption or os.path.splitext(filename)[0],
                "comment": _as_str(r["descr"]).strip(), "rating": _as_int(r["rating"]) or 0,
                "roll_id": moment["id"] if moment else None,
                "media_type": "Movie" if r["vtype"] == 8 else "Image",
                "image_path": image_rel, "original_path": original_rel, "thumb_path": thumb_rel,
                "date": date, "mod_date": _as_float(r["mdate"]), "filename": filename,
            })
            by_uuid[_as_str(r["vuuid"])] = vid
            if moment is not None:
                moment["keys"].append(vid)
                if date is not None and (moment.get("date") is None or date < moment["date"]):
                    moment["date"] = date
            if r["fav"]:
                self._fav.append(vid)
        photo_ids = {p["id"] for p in self._photos}

        # Événements : moments non vides ; les moments d'une même journée qui portent
        # le même nom (même lieu, ou lieu inconnu) sont regroupés en un seul événement.
        merged: dict[str, dict] = {}
        remap: dict[int, int] = {}
        for m in sorted(moments.values(), key=lambda m: (m.get("date", m["start"]) or 0, m["id"])):
            if not m["keys"]:
                continue
            date = m.get("date", m["start"])
            name = self._moment_name(m["blob"], date)
            ev = merged.get(name)
            if ev is None:
                ev = merged[name] = {"roll_id": m["id"], "uuid": m["uuid"], "name": name, "date": date,
                                     "keys": []}
            ev["keys"].extend(m["keys"])
            remap[m["id"]] = ev["roll_id"]
        self._rolls = sorted(merged.values(), key=lambda r: (r["date"] or 0, r["roll_id"]))
        for p in self._photos:
            if p["roll_id"] is not None:
                p["roll_id"] = remap.get(p["roll_id"], p["roll_id"])

        # Dossiers créés par l'utilisateur
        folders: dict[str, dict] = {}
        fcols = self._columns(con, "RKFolder")
        if fcols:
            cond = ["isMagic = 0"] if "isMagic" in fcols else []
            if "isInTrash" in fcols:
                cond.append("isInTrash = 0")
            if "folderType" in fcols:
                cond.append("folderType = 1")
            for r in con.execute("SELECT modelId, uuid, name, parentFolderUuid FROM RKFolder"
                                 + (" WHERE " + " AND ".join(cond) if cond else "")):
                folders[r["uuid"]] = {"id": PHOTOS_FOLDER_BASE + r["modelId"], "name": _as_str(r["name"]),
                                      "parent_uuid": r["parentFolderUuid"], "keys": [], "children": []}

        # Ordre personnalisé des albums
        custom: dict[str, dict[str, int]] = {}
        if self._columns(con, "RKCustomSortOrder"):
            for r in con.execute("SELECT containerUuid, objectUuid, orderNumber FROM RKCustomSortOrder"):
                custom.setdefault(r["containerUuid"], {})[r["objectUuid"]] = r["orderNumber"]
        uuid_of = {v: u for u, v in by_uuid.items()}

        albums: list[dict] = []
        acols = self._columns(con, "RKAlbum")
        if acols:
            cond = ["name IS NOT NULL", "name != ''"]
            for c_, v_ in (("isMagic", 0), ("isInTrash", 0), ("albumSubclass", 3), ("albumType", 1)):
                if c_ in acols:
                    cond.append(f"{c_} = {v_}")
            members: dict[int, list[int]] = {}
            for r in con.execute("SELECT albumId, versionId FROM RKAlbumVersion ORDER BY modelId"):
                if r["versionId"] in photo_ids:
                    members.setdefault(r["albumId"], []).append(r["versionId"])
            date_of = {p["id"]: (p["date"] or 0) for p in self._photos}
            for r in con.execute("SELECT modelId, uuid, name, folderUuid FROM RKAlbum WHERE " + " AND ".join(cond)):
                keys = members.get(r["modelId"], [])
                order = custom.get(r["uuid"])
                if order:
                    keys = sorted(keys, key=lambda k: (order.get(uuid_of.get(k, ""), 1 << 30), date_of.get(k, 0)))
                else:
                    keys = sorted(keys, key=lambda k: (date_of.get(k, 0), k))
                parent = folders.get(r["folderUuid"])
                albums.append({"id": r["modelId"], "name": _as_str(r["name"]), "raw_type": "Regular",
                               "parent_id": parent["id"] if parent else None, "guid": _as_str(r["uuid"]),
                               "date": None, "keys": keys, "folder_uuid": r["folderUuid"]})

        # Contenu des dossiers : photos de leurs albums et sous-dossiers
        for f in folders.values():
            parent = folders.get(f["parent_uuid"])
            f["parent_id"] = parent["id"] if parent else None
            if parent:
                parent["children"].append(f)
        for a in albums:
            f = folders.get(a.pop("folder_uuid"))
            while f is not None:
                f["keys"].extend(a["keys"])
                f = folders.get(f["parent_uuid"])

        pos = 0
        out = []
        for f in sorted(folders.values(), key=lambda f: normalize_text(f["name"])):
            out.append({"id": f["id"], "name": f["name"] or "(sans nom)", "raw_type": "Folder",
                        "parent_id": f["parent_id"], "guid": "", "position": 0, "xml_count": None,
                        "date": None, "keys": f["keys"]})
        for a in sorted(albums, key=lambda a: normalize_text(a["name"])):
            a.update(position=0, xml_count=None)
            out.append(a)
        if self._fav:
            out.append({"id": PHOTOS_SPECIAL_BASE + 1, "name": "Favoris", "raw_type": "Flagged",
                        "parent_id": None, "guid": "favorites", "position": 0, "xml_count": None,
                        "date": None, "keys": self._fav})
        for r in self._rolls:
            out.append({"id": r["roll_id"], "name": r["name"], "raw_type": "Event", "parent_id": None,
                        "guid": r["uuid"], "position": 0, "xml_count": None, "date": r["date"],
                        "keys": r["keys"]})
        for a in out:
            a["position"] = pos
            pos += 1
        self._albums = out

    # -- interface commune avec XMLParser ------------------------------------
    def photos(self) -> Iterable[dict]:
        return iter(self._photos)

    def rolls(self) -> list[dict]:
        return self._rolls

    def albums(self) -> list[dict]:
        return self._albums


# ---------------------------------------------------------------------------
# CacheManager : index SQLite local et cache de miniatures
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE photos (
    id INTEGER PRIMARY KEY,
    guid TEXT, caption TEXT, comment TEXT, rating INTEGER,
    roll_id INTEGER, media_type TEXT,
    image_path TEXT, original_path TEXT, thumb_path TEXT,
    date REAL, mod_date REAL, filename TEXT,
    event_name TEXT, search TEXT
);
CREATE TABLE albums (
    id INTEGER PRIMARY KEY,
    name TEXT, name_norm TEXT, kind TEXT, raw_type TEXT,
    parent_id INTEGER, position INTEGER, photo_count INTEGER,
    date REAL, roll_id INTEGER, guid TEXT, year INTEGER,
    first_date REAL
);
CREATE TABLE album_photos (
    album_id INTEGER, position INTEGER, photo_id INTEGER,
    PRIMARY KEY (album_id, position)
) WITHOUT ROWID;
CREATE TABLE photo_gps (photo_id INTEGER PRIMARY KEY, lat REAL, lon REAL);
CREATE INDEX idx_photos_date ON photos(date, id);
CREATE INDEX idx_photos_roll ON photos(roll_id);
CREATE INDEX idx_album_photos_photo ON album_photos(photo_id);
CREATE INDEX idx_albums_parent ON albums(parent_id, position);
CREATE INDEX idx_albums_kind ON albums(kind, year);
CREATE INDEX idx_albums_roll ON albums(roll_id);
"""


class CacheManager:
    """Gestion de l'index local (SQLite) et du cache des miniatures."""

    def __init__(self, library: LibraryManager, cache_dir: Optional[str] = None):
        self.library = library
        cache_dir = cache_dir or library_cache_dir(library.root)
        self.cache_dir = cache_dir
        library.assert_outside(cache_dir)
        self.index_path = os.path.join(cache_dir, "index.sqlite3")
        self.thumb_dir = os.path.join(cache_dir, "thumbs")

    def ensure_dirs(self) -> None:
        self.library.assert_outside(self.cache_dir)
        os.makedirs(self.thumb_dir, exist_ok=True)

    # -- validité de l'index ---------------------------------------------
    def xml_signature(self) -> Optional[tuple[str, str]]:
        """Taille et date des fichiers de données (AlbumData.xml ou base Photos + WAL)."""
        files = self.library.data_files
        sizes, mtimes = [], []
        for i, path in enumerate(files):
            try:
                st = os.stat(path)
            except OSError:
                if i == 0:
                    return None
                continue   # pas de journal WAL : normal
            sizes.append(str(st.st_size))
            mtimes.append(str(int(st.st_mtime)))
        if not sizes:
            return None
        return "+".join(sizes), "+".join(mtimes)

    def read_meta(self) -> dict:
        if not os.path.isfile(self.index_path):
            return {}
        try:
            con = sqlite3.connect(osutil.sqlite_uri(self.index_path), uri=True)
            try:
                return dict(con.execute("SELECT key, value FROM meta").fetchall())
            finally:
                con.close()
        except sqlite3.Error:
            return {}

    def index_exists(self) -> bool:
        meta = self.read_meta()
        return meta.get("schema") == INDEX_SCHEMA_VERSION and meta.get("complete") == "1"

    def is_valid(self) -> bool:
        """L'index existe et correspond à la taille / date de AlbumData.xml."""
        meta = self.read_meta()
        sig = self.xml_signature()
        if not meta or sig is None:
            return False
        return (
            meta.get("schema") == INDEX_SCHEMA_VERSION
            and meta.get("complete") == "1"
            and meta.get("xml_size") == sig[0]
            and meta.get("xml_mtime") == sig[1]
            and meta.get("library_root") == self.library.root
        )

    def connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.index_path)
        con.row_factory = sqlite3.Row
        return con

    # -- construction de l'index -----------------------------------------
    def build(self, progress: Callable[[str], None] = lambda msg: None) -> dict:
        """Lit la bibliothèque (AlbumData.xml ou base Photos) et (re)construit l'index."""
        self.ensure_dirs()
        sig = self.xml_signature()
        if sig is None:
            raise FileNotFoundError(self.library.unavailable_message())

        t0 = time.time()
        if self.library.kind == LIB_PHOTOS:
            progress("Lecture de la base de la bibliothèque Photos…")
            parser = PhotosDBParser(self.library.root, workdir=self.cache_dir,
                                    assert_outside=self.library.assert_outside)
        elif self.library.kind == LIB_PHOTOS_NEW:
            progress("Lecture de la base Photos.sqlite (Photos 5 à 10 et suivants)…")
            parser = Photos5Parser(self.library.root, workdir=self.cache_dir,
                                   assert_outside=self.library.assert_outside)
        else:
            progress("Lecture de AlbumData.xml (patientez quelques secondes pour une grande bibliothèque)…")
            parser = XMLParser(self.library.xml_path)
        try:
            parser.load()
        finally:
            if hasattr(parser, "cleanup"):
                parser.cleanup()

        tmp_path = self.index_path + ".tmp"
        self.library.assert_outside(tmp_path)
        for p in (tmp_path, tmp_path + "-journal"):
            if os.path.exists(p):
                os.remove(p)
        con = sqlite3.connect(tmp_path)
        try:
            con.execute("PRAGMA journal_mode=OFF")
            con.execute("PRAGMA synchronous=OFF")
            con.executescript(SCHEMA)

            # --- événements (Rolls) : pour nommer les événements des photos
            progress("Analyse des événements…")
            rolls = parser.rolls()
            roll_by_id = {r["roll_id"]: r for r in rolls}
            roll_by_uuid = {r["uuid"]: r for r in rolls if r["uuid"]}

            # --- photos
            progress("Indexation des photos…")
            rows = []
            gps_rows = []
            photo_ids: set[int] = set()
            for p in parser.photos():
                if p.get("gps"):     # coordonnées tenues par la bibliothèque (Photos 5+), hors EXIF
                    gps_rows.append((p["id"], p["gps"][0], p["gps"][1]))
                roll = roll_by_id.get(p["roll_id"]) if p["roll_id"] is not None else None
                event_name = roll["name"] if roll else ""
                search = normalize_text(" ".join((p["caption"], p["comment"], p["filename"], event_name)))
                rows.append((
                    p["id"], p["guid"], p["caption"], p["comment"], p["rating"],
                    p["roll_id"], p["media_type"], p["image_path"], p["original_path"],
                    p["thumb_path"], p["date"], p["mod_date"], p["filename"], event_name, search,
                ))
                photo_ids.add(p["id"])
                if len(rows) >= 5000:
                    con.executemany("INSERT OR REPLACE INTO photos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
                    rows.clear()
                    progress(f"Indexation des photos… {format_count(len(photo_ids))}")
            if rows:
                con.executemany("INSERT OR REPLACE INTO photos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            con.executemany("INSERT OR REPLACE INTO photo_gps VALUES (?,?,?)", gps_rows)

            # --- albums, dossiers, événements
            progress("Indexation des albums, dossiers et événements…")
            albums = parser.albums()
            album_ids = {a["id"] for a in albums}
            stale_keys = 0
            event_without_roll = 0
            for a in albums:
                raw = a["raw_type"]
                if raw == "Folder":
                    kind = KIND_FOLDER
                elif raw == "Event":
                    kind = KIND_EVENT
                elif raw == "Smart":
                    kind = KIND_SMART
                elif raw == "Regular":
                    kind = KIND_ALBUM
                elif raw == "99" or a["guid"] == "allPhotosAlbum":
                    kind = KIND_ALL
                else:
                    kind = KIND_SPECIAL

                roll_id = None
                date = a["date"]
                keys = a["keys"]
                if kind == KIND_EVENT:
                    roll = roll_by_uuid.get(a["guid"])
                    if roll is None:
                        # Repli : même nom et mêmes photos
                        roll = next((r for r in rolls if r["name"] == a["name"] and r["keys"] == keys), None)
                    if roll is not None:
                        roll_id = roll["roll_id"]
                        if date is None:
                            date = roll["date"]
                        if not keys:
                            keys = roll["keys"]
                    else:
                        event_without_roll += 1

                # Photos valides, sans doublon, dans l'ordre d'iPhoto
                seen: set[int] = set()
                valid: list[int] = []
                for k in keys:
                    if k in photo_ids and k not in seen:
                        seen.add(k)
                        valid.append(k)
                    elif k not in photo_ids:
                        stale_keys += 1

                # Date d'un événement : à défaut, date de sa première photo
                if kind == KIND_EVENT and date is None and valid:
                    row = con.execute("SELECT MIN(date) FROM photos WHERE id IN (%s)" %
                                      ",".join(str(x) for x in valid[:500])).fetchone()
                    date = row[0] if row else None
                dt = timer_interval_to_datetime(date)
                year = dt.year if dt else None

                parent = a["parent_id"] if a["parent_id"] in album_ids else None
                con.execute(
                    "INSERT OR REPLACE INTO albums VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (a["id"], a["name"], normalize_text(a["name"]), kind, raw, parent,
                     a["position"], len(valid), date, roll_id, a["guid"], year, None),
                )
                if kind != KIND_ALL:   # « Toutes les photos » est calculé à part
                    con.executemany(
                        "INSERT INTO album_photos VALUES (?,?,?)",
                        ((a["id"], i, pid) for i, pid in enumerate(valid)),
                    )

            # Date de la première photo de chaque album (sert à distinguer les homonymes)
            con.execute("CREATE INDEX idx_tmp_ap ON album_photos(album_id)")
            con.execute("UPDATE albums SET first_date = (SELECT MIN(p.date) FROM album_photos ap "
                        "JOIN photos p ON p.id = ap.photo_id WHERE ap.album_id = albums.id)")
            con.execute("DROP INDEX idx_tmp_ap")

            meta = {
                "schema": INDEX_SCHEMA_VERSION,
                "xml_size": sig[0],
                "xml_mtime": sig[1],
                "library_root": self.library.root,
                "archive_path": parser.archive_path,
                "app_version": parser.app_version,
                "built_at": _dt.datetime.now().isoformat(timespec="seconds"),
                "photo_count": str(len(photo_ids)),
                "album_count": str(len(albums)),
                "roll_count": str(len(rolls)),
                "gps_count": str(len(gps_rows)),
                "stale_keys": str(stale_keys),
                "warnings": "\n".join(parser.warnings[:200]),
                "complete": "1",
            }
            con.executemany("INSERT INTO meta VALUES (?,?)", meta.items())
            con.commit()
        finally:
            con.close()
        os.replace(tmp_path, self.index_path)
        del parser
        stats = {
            "photos": len(photo_ids), "albums": len(albums), "rolls": len(rolls),
            "stale_keys": stale_keys, "event_without_roll": event_without_roll,
            "seconds": round(time.time() - t0, 1),
        }
        progress(f"Index construit en {stats['seconds']} s.")
        return stats

    # -- cache des miniatures -----------------------------------------------
    def thumb_cache_path(self, photo: Photo) -> str:
        stamp = int(photo.mod_date or 0)
        sub = f"{photo.id % 256:02x}"
        return os.path.join(self.thumb_dir, sub, f"{photo.id}_{stamp}.jpg")

    def clear_thumbnails(self) -> None:
        self.library.assert_outside(self.thumb_dir)
        if os.path.isdir(self.thumb_dir):
            shutil.rmtree(self.thumb_dir, ignore_errors=True)
        os.makedirs(self.thumb_dir, exist_ok=True)

    def thumbnails_size(self) -> tuple[int, int]:
        total = count = 0
        for dirpath, _dirs, files in os.walk(self.thumb_dir):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(dirpath, f))
                    count += 1
                except OSError:
                    pass
        return count, total


# ---------------------------------------------------------------------------
# Plusieurs bibliothèques : caches séparés, préférences, détection
# ---------------------------------------------------------------------------

def library_cache_dir(root: str) -> str:
    """Dossier de cache propre à une bibliothèque (index + miniatures)."""
    root = os.path.abspath(root.rstrip("/"))
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(root)).strip("_")[:40] or "bibliotheque"
    digest = hashlib.sha1(root.encode("utf-8", "surrogateescape")).hexdigest()[:10]
    return os.path.join(CACHE_DIR, "bibliotheques", f"{slug}-{digest}")


def migrate_legacy_cache() -> None:
    """Déplace le cache de la version 1.0.0 (un seul index) vers le dossier de sa bibliothèque."""
    legacy_index = os.path.join(CACHE_DIR, "index.sqlite3")
    legacy_thumbs = os.path.join(CACHE_DIR, "thumbs")
    if not os.path.isfile(legacy_index):
        return
    try:
        con = sqlite3.connect(osutil.sqlite_uri(legacy_index), uri=True)
        try:
            row = con.execute("SELECT value FROM meta WHERE key='library_root'").fetchone()
        finally:
            con.close()
        root = row[0] if row else ""
        if not root:
            return
        target = library_cache_dir(root)
        os.makedirs(target, exist_ok=True)
        if not os.path.exists(os.path.join(target, "index.sqlite3")):
            os.replace(legacy_index, os.path.join(target, "index.sqlite3"))
        if os.path.isdir(legacy_thumbs) and not os.path.exists(os.path.join(target, "thumbs")):
            os.replace(legacy_thumbs, os.path.join(target, "thumbs"))
    except (sqlite3.Error, OSError) as exc:
        sys.stderr.write(f"[cache] migration de l'ancien index impossible : {exc}\n")


class Settings:
    """Préférences de l'utilisateur (~/.config/iphotor/config.json)."""

    def __init__(self, path: str = CONFIG_PATH):
        self.path = path
        self.last_library: str = ""
        self.recent: list[str] = []
        self.last_folder: str = ""
        self.folder_sort: str = ""
        self.copy_dest: str = ""
        self.copy_original: bool = False
        self.copy_open: bool = False
        self.theme: str = ds.DEFAULT_THEME     # V3 : thème sombre au premier lancement
        self.recent_folders: list[str] = []
        self.folder_favorites: list[str] = []
        self.folder_watch: bool = False
        self.slideshow_interval: int = 4
        self.slideshow_loop: bool = True
        self.slideshow_info: bool = True
        self.slideshow_order: str = "chrono"
        self.copy_pattern: str = ""
        self.copy_convert: bool = False
        self.copy_max_side: int = 0
        self.library_sort: str = ""
        self.thumb_size: int = THUMB_SIZE
        self.continuous: bool = True         # 2.15 : défilement continu par défaut
        self.toolbar: bool = True
        self.tile_legend: bool = True        # 2.15.1 : légende des pastilles au-dessus de la grille
        self.sidebar_collapsed: bool = False  # V3 : panneau latéral réduit à une colonne d'icônes
        self.grid_sections: bool = True      # V3 : en-têtes de mois dans la grille triée par date
        self.viewer_panel: bool = False      # V3 : panneau d'informations de la visionneuse ouvert
        self.home_startup: bool = False      # 2.5 : page d'accueil à chaque démarrage
        self.offline_thumbs: bool = True     # 2.7 : préparer toutes les vignettes (consultation hors ligne)
        self.map_tiles: bool = True          # 2.9.3 : fond de carte OpenStreetMap (tuiles mises en cache)
        self.map_radius_km: float = 1.0      # 2.11 : « photos proches » : rayon autour de la photo
        self.map_days: int = 7               # 2.11 : écart de dates (jours, 0 = toutes les années)
        self.map_year_colors: bool = False   # 2.11 : couleur des groupes selon l'année
        self.map_tiles_muted: bool = True    # 2.14 : fond de carte désaturé (les tracés ressortent mieux)
        self.map_tiles_sharp: bool = False   # V4 : écrans haute densité : tuiles nettes (zoom suivant assemblé)
        self.window_sizes: dict = {}         # V4 : taille des fenêtres secondaires (pixels logiques)
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            self.last_library = _as_str(data.get("last_library"))
            self.recent = [_as_str(p) for p in data.get("recent", []) if p][:MAX_RECENT]
            self.last_folder = _as_str(data.get("last_folder"))
            self.folder_sort = _as_str(data.get("folder_sort"))
            self.copy_dest = _as_str(data.get("copy_dest"))
            self.copy_original = bool(data.get("copy_original", False))
            self.copy_open = bool(data.get("copy_open", False))
            theme = _as_str(data.get("theme"))
            self.theme = theme if theme in ds.THEMES else ds.DEFAULT_THEME
            self.recent_folders = [_as_str(p) for p in data.get("recent_folders", []) if p][:12]
            self.folder_favorites = [_as_str(p) for p in data.get("folder_favorites", []) if p]
            self.folder_watch = bool(data.get("folder_watch", False))
            try:
                self.slideshow_interval = max(1, min(60, int(data.get("slideshow_interval", 4))))
            except (TypeError, ValueError):
                self.slideshow_interval = 4
            self.slideshow_loop = bool(data.get("slideshow_loop", True))
            self.slideshow_info = bool(data.get("slideshow_info", True))
            self.slideshow_order = _as_str(data.get("slideshow_order")) or "chrono"
            self.copy_pattern = _as_str(data.get("copy_pattern"))
            self.copy_convert = bool(data.get("copy_convert", False))
            self.library_sort = _as_str(data.get("library_sort"))
            self.continuous = bool(data.get("continuous", True)) if "continuous_215" in data else True
            self.toolbar = bool(data.get("toolbar", True))
            self.tile_legend = bool(data.get("tile_legend", True))
            self.sidebar_collapsed = bool(data.get("sidebar_collapsed", False))
            self.grid_sections = bool(data.get("grid_sections", True))
            self.viewer_panel = bool(data.get("viewer_panel", False))
            self.home_startup = bool(data.get("home_startup", False))
            self.offline_thumbs = bool(data.get("offline_thumbs", True))
            self.map_tiles = bool(data.get("map_tiles", True))
            self.map_radius_km = float(data.get("map_radius_km", 1.0) or 1.0)
            self.map_days = int(data.get("map_days", 7) or 0)
            self.map_year_colors = bool(data.get("map_year_colors", False))
            self.map_tiles_muted = bool(data.get("map_tiles_muted", True))
            self.map_tiles_sharp = bool(data.get("map_tiles_sharp", False))
            # V4 : taille de chaque fenêtre secondaire (pixels logiques), retrouvée à la réouverture
            sizes = data.get("window_sizes")
            self.window_sizes = {str(k): (int(v[0]), int(v[1])) for k, v in sizes.items()
                                 if isinstance(v, (list, tuple)) and len(v) == 2} if isinstance(sizes, dict) else {}
            try:
                self.copy_max_side = max(0, int(data.get("copy_max_side", 0)))
                self.thumb_size = max(100, min(400, int(data.get("thumb_size", THUMB_SIZE))))
            except (TypeError, ValueError):
                self.copy_max_side, self.thumb_size = 0, THUMB_SIZE

    def save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"last_library": self.last_library, "recent": self.recent,
                           "last_folder": self.last_folder,
                           "folder_sort": self.folder_sort, "copy_dest": self.copy_dest,
                           "copy_original": self.copy_original, "copy_open": self.copy_open,
                           "theme": self.theme, "recent_folders": self.recent_folders,
                           "folder_favorites": self.folder_favorites, "folder_watch": self.folder_watch,
                           "slideshow_interval": self.slideshow_interval, "slideshow_loop": self.slideshow_loop,
                           "slideshow_info": self.slideshow_info, "slideshow_order": self.slideshow_order,
                           "copy_pattern": self.copy_pattern, "copy_convert": self.copy_convert,
                           "copy_max_side": self.copy_max_side, "library_sort": self.library_sort,
                           "thumb_size": self.thumb_size, "continuous": self.continuous, "continuous_215": True,
                           "toolbar": self.toolbar, "home_startup": self.home_startup,
                           "tile_legend": self.tile_legend, "sidebar_collapsed": self.sidebar_collapsed,
                           "grid_sections": self.grid_sections, "viewer_panel": self.viewer_panel,
                           "offline_thumbs": self.offline_thumbs, "map_tiles": self.map_tiles,
                           "map_radius_km": self.map_radius_km, "map_days": self.map_days,
                           "map_year_colors": self.map_year_colors, "map_tiles_muted": self.map_tiles_muted,
                           "map_tiles_sharp": self.map_tiles_sharp,
                           "window_sizes": {k: list(v) for k, v in getattr(self, "window_sizes", {}).items()}},
                          fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError as exc:
            sys.stderr.write(f"[préférences] enregistrement impossible : {exc}\n")

    def is_first_launch(self) -> bool:
        """Aucune bibliothèque ni aucun dossier n'a encore été ouvert."""
        return not (self.last_library or self.recent or self.last_folder or self.recent_folders)

    def remember(self, root: str) -> None:
        root = os.path.abspath(root.rstrip("/"))
        self.last_library = root
        self.recent = [root] + [p for p in self.recent if p != root]
        self.recent = self.recent[:MAX_RECENT]
        self.save()


LIB_IPHOTO = "iphoto"      # bibliothèque iPhoto lisible (AlbumData.xml)
LIB_PHOTOS = "photos"      # app Photos 1 à 4 (macOS 10.10 à 10.14) : base photos.db / Library.apdb
LIB_PHOTOS_NEW = "photos5" # app Photos 5 à 10 et suivantes (Photos.sqlite) : version détectée (2.2)


def photos_db_path(root: str) -> Optional[str]:
    """Base principale d'une bibliothèque Photos 1 à 4, si elle existe."""
    for name in ("photos.db", "Library.apdb"):
        p = os.path.join(root, "database", name)
        try:
            if os.path.isfile(p) and os.path.getsize(p) > 0:
                return p
        except OSError:
            pass
    return None


def library_kind(path: str) -> Optional[str]:
    try:
        if os.path.isfile(os.path.join(path, XML_NAME)):
            return LIB_IPHOTO
        if os.path.isfile(os.path.join(path, "database", "Photos.sqlite")):
            return LIB_PHOTOS_NEW
        if photos_db_path(path):
            return LIB_PHOTOS
        if path.lower().endswith(".photoslibrary") and os.path.isdir(path):
            return LIB_PHOTOS_NEW
    except OSError:
        pass
    return None


def default_search_roots() -> list[str]:
    """Linux : /media, /run/media, /mnt, Images, Pictures ; Windows : Images, puis les autres lecteurs."""
    return osutil.search_roots()


def find_libraries(roots: Optional[list[str]] = None, max_depth: int = 3, time_limit: float = 20.0,
                   cancel: Optional[threading.Event] = None) -> list[tuple[str, str]]:
    """Recherche les bibliothèques iPhoto (et Photos) sous les dossiers donnés.

    Parcours en largeur, limité en profondeur et en durée ; ne descend jamais à
    l'intérieur d'une bibliothèque trouvée. Lecture seule.
    """
    roots = roots if roots is not None else default_search_roots()
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    deadline = time.time() + time_limit
    skip = {"$RECYCLE.BIN", "System Volume Information", "lost+found", "node_modules", "__pycache__",
            "Masters", "Previews", "Thumbnails", "Originals", "Modified"}
    frontier = [(os.path.abspath(r), 0) for r in roots]
    while frontier:
        if time.time() > deadline or (cancel is not None and cancel.is_set()):
            break
        path, depth = frontier.pop(0)
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        kind = library_kind(path)
        if kind:
            found.append((path, kind))
            continue
        if depth >= max_depth:
            continue
        try:
            with os.scandir(path) as it:
                entries = sorted((e for e in it if not e.name.startswith(".") and e.name not in skip),
                                 key=lambda e: e.name.lower())
        except OSError:
            continue
        for e in entries:
            try:
                if e.is_dir(follow_symlinks=False):
                    frontier.append((e.path, depth + 1))
            except OSError:
                pass
    return found


def library_state(root: str) -> tuple[str, str]:
    """(état, texte) d'une bibliothèque pour la liste de choix (2.9.2).

    États : « indexed » (déjà ouverte dans iphotor : son index existe dans le cache), « new » (jamais ouverte),
    « missing » (inaccessible) et « invalid » (dossier sans bibliothèque lisible).
    """
    kind = library_kind(root)
    if kind is None:
        return ("missing", "inaccessible") if not os.path.exists(root) else ("invalid", "pas de AlbumData.xml")
    if kind == LIB_PHOTOS_NEW and not os.path.isfile(os.path.join(root, "database", "Photos.sqlite")):
        return "invalid", "Photos 5+ : base Photos.sqlite absente"
    prefix = {LIB_PHOTOS: "Photos · ", LIB_PHOTOS_NEW: "Photos 5+ · "}.get(kind, "")
    cache = os.path.join(library_cache_dir(root), "index.sqlite3")
    if os.path.isfile(cache):
        try:
            con = sqlite3.connect(osutil.sqlite_uri(cache), uri=True)
            try:
                meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
                n = meta.get("photo_count")
            finally:
                con.close()
            if kind == LIB_PHOTOS_NEW and meta.get("app_version", "").startswith("Photos "):
                prefix = meta["app_version"].split(" (")[0] + " · "
            if n:
                when = time.strftime("%d/%m/%Y", time.localtime(os.path.getmtime(cache)))
                return "indexed", f"{prefix}déjà ouverte · {plural(int(n), 'photo')} · index du {when}"
        except (sqlite3.Error, ValueError, OSError):
            pass
    return "new", f"{prefix}jamais ouverte · sera indexée à l'ouverture"


def library_status(root: str) -> str:
    """Texte court décrivant l'état d'une bibliothèque (pour la liste de choix)."""
    return library_state(root)[1]


# ---------------------------------------------------------------------------
# AlbumManager : albums, dossiers et événements
# ---------------------------------------------------------------------------

class AlbumManager:
    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self._albums: dict[int, Album] = {}
        self.reload()

    def reload(self) -> None:
        self._albums = {}
        for r in self.con.execute("SELECT * FROM albums ORDER BY position"):
            self._albums[r["id"]] = Album(
                id=r["id"], name=r["name"], kind=r["kind"], raw_type=r["raw_type"],
                parent_id=r["parent_id"], position=r["position"],
                photo_count=r["photo_count"] or 0, date=r["date"], roll_id=r["roll_id"],
                guid=r["guid"] or "", year=r["year"], first_date=r["first_date"],
            )
        # Protection contre d'éventuels cycles de parenté : on coupe le lien.
        for a in self._albums.values():
            seen = {a.id}
            p = a.parent_id
            while p is not None:
                if p in seen or p not in self._albums:
                    a.parent_id = None
                    break
                seen.add(p)
                p = self._albums[p].parent_id

    def get(self, album_id: int) -> Optional[Album]:
        return self._albums.get(album_id)

    def all(self) -> list[Album]:
        return list(self._albums.values())

    def children(self, parent_id: Optional[int]) -> list[Album]:
        return sorted((a for a in self._albums.values() if a.parent_id == parent_id),
                      key=lambda a: a.position)

    def path(self, album: Album) -> list[Album]:
        """Chaîne des dossiers parents (du plus haut au plus proche)."""
        chain = []
        p = album.parent_id
        while p is not None and p in self._albums:
            chain.append(self._albums[p])
            p = self._albums[p].parent_id
        return list(reversed(chain))

    def path_label(self, album: Album) -> str:
        return " › ".join(a.name for a in self.path(album))

    def top_folders(self) -> list[Album]:
        return [a for a in self.children(None) if a.kind == KIND_FOLDER]

    def albums_flat(self) -> list[Album]:
        """Tous les albums consultables (hors dossiers et événements), triés par nom."""
        items = [a for a in self._albums.values() if a.kind in (KIND_ALBUM, KIND_SMART, KIND_SPECIAL)]
        return sorted(items, key=lambda a: (normalize_text(a.name), normalize_text(self.path_label(a)),
                                            a.first_date or 0, a.id))

    def events_by_year(self) -> list[tuple[Optional[int], list[Album]]]:
        events = [a for a in self._albums.values() if a.kind == KIND_EVENT]
        groups: dict[Optional[int], list[Album]] = {}
        for e in events:
            groups.setdefault(e.year, []).append(e)
        result = []
        for year in sorted(groups, key=lambda y: (y is None, -(y or 0))):
            evs = sorted(groups[year], key=lambda e: (e.date if e.date is not None else 0, e.id))
            result.append((year, evs))
        return result

    def search(self, query: str, limit: int = 300) -> list[Album]:
        q = normalize_text(query.strip())
        if not q:
            return []
        rows = self.con.execute(
            "SELECT id FROM albums WHERE name_norm LIKE ? ESCAPE '\\' AND kind != ? "
            "ORDER BY kind, name_norm LIMIT ?",
            ("%" + _like_escape(q) + "%", KIND_ALL, limit),
        ).fetchall()
        return [self._albums[r[0]] for r in rows if r[0] in self._albums]


def _like_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# ---------------------------------------------------------------------------
# PhotoManager : accès aux photos et à leurs métadonnées
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class View:
    """Ce qui est affiché dans la grille."""
    kind: str                     # "all" | "album" | "year" | "search" | "keys" | "folder" | "empty"
    album_id: Optional[int] = None
    year: Optional[int] = None
    query: str = ""
    title: str = ""
    keys: tuple = ()              # "keys" : favoris ou tag (GUID, ou « id:N »)
    ids: tuple = ()               # "ids" : résultat d'une recherche avancée, groupe de doublons…
    start: Optional[float] = None # "date" : intervalle [start, end[ (secondes Apple)
    end: Optional[float] = None
    level: str = ""               # "timeline" : years | months | days
    month: Optional[int] = None


class PhotoManager:
    COLUMNS = ("p.id, p.guid, p.caption, p.comment, p.rating, p.roll_id, p.media_type, "
               "p.image_path, p.original_path, p.thumb_path, p.date, p.mod_date, p.filename, "
               "p.event_name")

    # Tri choisi par l'utilisateur (None : ordre propre à la vue — album, événement, date)
    ORDERS = {"date_asc": "p.date, p.id", "date_desc": "p.date DESC, p.id DESC",
              "rating": "p.rating DESC, p.date, p.id", "name": "p.filename COLLATE NOCASE, p.id"}

    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.order: Optional[str] = None

    def _ordered(self, sql: str) -> str:
        if not self.order or self.order not in self.ORDERS:
            return sql
        i = sql.rfind(" ORDER BY ")
        return (sql[:i] if i >= 0 else sql) + " ORDER BY " + self.ORDERS[self.order]

    @staticmethod
    def _photo(r) -> Photo:
        return Photo(
            id=r["id"], guid=r["guid"] or "", caption=r["caption"] or "",
            comment=r["comment"] or "", rating=r["rating"] or 0, roll_id=r["roll_id"],
            media_type=r["media_type"] or "Image", image_path=r["image_path"] or "",
            original_path=r["original_path"] or "", thumb_path=r["thumb_path"] or "",
            date=r["date"], mod_date=r["mod_date"], filename=r["filename"] or "",
            event_name=r["event_name"] or "",
        )

    def _sql(self, view: View, select: str) -> tuple[str, list]:
        """Renvoie (requête, paramètres) pour la vue, avec ORDER BY."""
        if view.kind == "all":
            return (f"SELECT {select} FROM photos p "
                    "ORDER BY p.date, p.id", [])
        if view.kind == "album":
            return (f"SELECT {select} FROM album_photos ap JOIN photos p ON p.id = ap.photo_id "
                    f"WHERE ap.album_id = ? ORDER BY ap.position", [view.album_id])
        if view.kind == "year":
            cond = "e.year IS NULL" if view.year is None else "e.year = ?"
            params = [] if view.year is None else [view.year]
            return (f"SELECT {select} FROM albums e JOIN album_photos ap ON ap.album_id = e.id "
                    f"JOIN photos p ON p.id = ap.photo_id "
                    f"WHERE e.kind = 'event' AND {cond} ORDER BY e.date, e.id, ap.position", params)
        if view.kind == "search":
            q = "%" + _like_escape(normalize_text(view.query.strip())) + "%"
            if view.album_id is not None:
                return (f"SELECT {select} FROM album_photos ap JOIN photos p ON p.id = ap.photo_id "
                        f"WHERE ap.album_id = ? AND p.search LIKE ? ESCAPE '\\' "
                        "ORDER BY ap.position", [view.album_id, q])
            return (f"SELECT {select} FROM photos p "
                    "WHERE p.search LIKE ? ESCAPE '\\' ORDER BY p.date, p.id", [q])
        if view.kind == "ids":
            return (f"SELECT {select} FROM photos p WHERE p.id IN (SELECT value FROM json_each(?)) "
                    "ORDER BY p.date, p.id", [json.dumps(list(view.ids))])
        if view.kind == "date":
            return (f"SELECT {select} FROM photos p WHERE p.date >= ? AND p.date < ? ORDER BY p.date, p.id",
                    [view.start, view.end])
        if view.kind == "keys":
            keys = json.dumps(list(view.keys))
            return (f"SELECT {select} FROM photos p "
                    "WHERE p.guid IN (SELECT value FROM json_each(?)) "
                    "OR ('id:' || p.id) IN (SELECT value FROM json_each(?)) ORDER BY p.date, p.id",
                    [keys, keys])
        return ("SELECT " + select + " FROM photos p WHERE 0", [])

    def count(self, view: View) -> int:
        sql, params = self._sql(view, "p.id")
        return self.con.execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0]

    def page(self, view: View, offset: int, limit: int = PAGE_SIZE) -> list[Photo]:
        sql, params = self._sql(view, self.COLUMNS)
        sql = self._ordered(sql)
        rows = self.con.execute(f"{sql} LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
        return [self._photo(r) for r in rows]

    def ids(self, view: View) -> list[int]:
        sql, params = self._sql(view, "p.id")
        return [r[0] for r in self.con.execute(self._ordered(sql), params)]

    def get(self, photo_id: int) -> Optional[Photo]:
        r = self.con.execute(f"SELECT {self.COLUMNS} FROM photos p WHERE p.id = ?",
                             (photo_id,)).fetchone()
        return self._photo(r) if r else None

    def albums_of(self, photo_id: int) -> list[int]:
        return [r[0] for r in self.con.execute(
            "SELECT album_id FROM album_photos WHERE photo_id = ?", (photo_id,))]


# ---------------------------------------------------------------------------
# Chargement des images (threads)
# ---------------------------------------------------------------------------

_HEIF_STATE: dict = {}


def heif_supported() -> bool:
    """Le décodage HEIC est-il possible (GdkPixbuf + chargeur heif) ?"""
    if "ok" not in _HEIF_STATE:
        ok = False
        try:
            import gi
            gi.require_version("GdkPixbuf", "2.0")
            from gi.repository import GdkPixbuf
            names = {f.get_name() for f in GdkPixbuf.Pixbuf.get_formats()}
            ok = any("heif" in n for n in names)
            _HEIF_STATE["GdkPixbuf"] = GdkPixbuf
        except Exception:
            ok = False
        _HEIF_STATE["ok"] = ok
    return _HEIF_STATE["ok"]


def is_displayable(path: str) -> bool:
    ext = file_ext(path)
    return ext in IMAGE_EXTS or ext in RAW_TIFF_EXTS or (ext in HEIF_EXTS and heif_supported())


def _load_heif(path: str, max_w: int, max_h: int):
    GdkPixbuf = _HEIF_STATE["GdkPixbuf"]
    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, max_w, max_h, True)   # lecture seule
    pb = pb.apply_embedded_orientation() or pb
    mode = "RGBA" if pb.get_has_alpha() else "RGB"
    img = Image.frombuffer(mode, (pb.get_width(), pb.get_height()), pb.get_pixels(),
                           "raw", mode, pb.get_rowstride(), 1)
    return img.copy()


def _jpeg_sof(prefix: bytes) -> Optional[int]:
    """Renvoie le marqueur SOF (0xC0…0xCF) d'un JPEG, d'après ses premiers octets."""
    i = 2
    while i + 4 <= len(prefix):
        if prefix[i] != 0xFF:
            return None
        marker = prefix[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return marker
        length = struct.unpack(">H", prefix[i + 2:i + 4])[0]
        i += 2 + length
    return None


def extract_raw_preview(path: str) -> tuple[Optional[bytes], int]:
    """Extrait le plus grand aperçu JPEG lisible d'un RAW au format TIFF (CR2, NEF, DNG…).

    Renvoie (données JPEG, orientation EXIF). Le fichier n'est lu qu'en partie.
    """
    orientation = 1
    with open(path, "rb") as fh:
        head = fh.read(8)
        if head[:2] == b"II":
            e = "<"
        elif head[:2] == b"MM":
            e = ">"
        else:
            return None, 1
        size = os.fstat(fh.fileno()).st_size
        first = struct.unpack(e + "I", head[4:8])[0]
        type_sizes = {1: 1, 3: 2, 4: 4, 7: 1, 9: 4, 13: 4}
        candidates: list[tuple[int, int]] = []     # (taille, position)
        queue_ifd = [(first, True)]
        visited: set[int] = set()

        def values(typ, count, raw):
            unit = type_sizes.get(typ)
            if unit is None:
                return []
            fmt = {1: "B", 3: "H", 4: "I", 7: "B", 9: "i", 13: "I"}[typ]
            if unit * count <= 4:
                data = raw[:unit * count]
            else:
                if count > 4096:
                    return []
                fh.seek(struct.unpack(e + "I", raw)[0])
                data = fh.read(unit * count)
            n = len(data) // unit
            return list(struct.unpack(e + fmt * n, data[:n * unit]))

        while queue_ifd and len(visited) < 24:
            off, is_first = queue_ifd.pop(0)
            if off <= 0 or off >= size or off in visited:
                continue
            visited.add(off)
            fh.seek(off)
            raw_n = fh.read(2)
            if len(raw_n) < 2:
                continue
            n = struct.unpack(e + "H", raw_n)[0]
            if n == 0 or n > 512:
                continue
            block = fh.read(12 * n + 4)
            if len(block) < 12 * n + 4:
                continue
            tags = {}
            for k in range(n):
                tag, typ, count = struct.unpack(e + "HHI", block[12 * k:12 * k + 8])
                tags[tag] = (typ, count, block[12 * k + 8:12 * k + 12])
            nxt = struct.unpack(e + "I", block[12 * n:12 * n + 4])[0]
            get = lambda t: values(*tags[t]) if t in tags else []
            if is_first and 0x0112 in tags:
                o = get(0x0112)
                if o:
                    orientation = o[0]
            if 0x0201 in tags and 0x0202 in tags:
                a, b = get(0x0201), get(0x0202)
                if a and b:
                    candidates.append((b[0], a[0]))
            comp = get(0x0103)
            if 0x0111 in tags and 0x0117 in tags and (not comp or comp[0] in (6, 7)):
                offs, counts = get(0x0111), get(0x0117)
                if len(offs) == 1 and len(counts) == 1:
                    candidates.append((counts[0], offs[0]))
            for sub in get(0x014A):
                queue_ifd.append((sub, False))
            if nxt:
                queue_ifd.append((nxt, False))

        for length, pos in sorted(set(candidates), reverse=True):
            if length < 1024 or pos + length > size:
                continue
            fh.seek(pos)
            prefix = fh.read(min(length, 65536))
            if prefix[:2] != b"\xff\xd8":
                continue
            sof = _jpeg_sof(prefix)
            if sof not in (0xC0, 0xC1, 0xC2):
                continue   # JPEG sans perte (données RAW) : non décodable
            fh.seek(pos)
            return fh.read(length), orientation
    return None, orientation


_ORIENT_OPS = {2: [0], 3: [3], 4: [1], 5: [0, 4], 6: [4], 7: [0, 2], 8: [2]}


def _apply_orientation(img, orientation: int):
    """Applique une orientation EXIF (1…8) à une image PIL."""
    ops = {0: Image.FLIP_LEFT_RIGHT, 1: Image.FLIP_TOP_BOTTOM, 2: Image.ROTATE_90,
           3: Image.ROTATE_180, 4: Image.ROTATE_270}
    for op in _ORIENT_OPS.get(orientation, []):
        img = img.transpose(ops[op])
    return img


def _load_rawpy(path: str, max_w: int, max_h: int):
    """Développement d'un RAW sans aperçu intégré (module facultatif rawpy, lecture seule)."""
    with rawpy.imread(path) as raw:
        rgb = raw.postprocess(half_size=True, use_camera_wb=True, no_auto_bright=False, output_bps=8)
    img = Image.fromarray(rgb)
    img.thumbnail((max_w, max_h))
    return img


def load_pil_image(path: str, max_w: int, max_h: int):
    """Ouvre une image en lecture seule et la réduit (sans déformation).

    Gère aussi le HEIC (via GdkPixbuf) et les RAW TIFF (aperçu JPEG intégré).
    """
    ext = file_ext(path)
    if ext in HEIF_EXTS and heif_supported():
        img = _load_heif(path, max_w, max_h)
    elif ext in HEIF_EXTS and not PILLOW_HEIF:
        raise ValueError("format HEIC non pris en charge : installez heif-gdk-pixbuf (ou python3-pillow-heif)")
    else:
        raw_orientation = None
        data = None
        if ext in RAW_TIFF_EXTS:
            data, raw_orientation = extract_raw_preview(path)
        if ext in RAW_EXTS and data is None:
            if rawpy is None:
                raise ValueError("aucun aperçu JPEG intégré dans ce fichier RAW "
                                 "(installez le module facultatif rawpy pour le développer)")
            return _load_rawpy(path, max_w, max_h)
        if data is not None:
            fh = io.BytesIO(data)
        else:
            with open(path, "rb") as f:
                fh = io.BytesIO(f.read())
        img = Image.open(fh)
        try:
            img.draft("RGB", (max_w, max_h))   # décodage JPEG réduit : très rapide
        except Exception:
            pass
        img.load()
        try:
            if raw_orientation is not None:
                img = _apply_orientation(img, raw_orientation)
            else:
                img = ImageOps.exif_transpose(img)
        except Exception:
            pass
    if img.mode not in ("RGB", "L"):
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            bg = Image.new("RGB", img.size, (40, 40, 40))
            bg.paste(img, mask=img.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
    img.thumbnail((max_w, max_h), Image.LANCZOS if hasattr(Image, "LANCZOS") else Image.BICUBIC)
    return img


class ThumbnailLoader:
    """Charge les vignettes en arrière-plan (disque -> cache local -> PIL)."""

    size = THUMB_SIZE      # taille d'affichage commune (réglable dans l'interface, 100 à 400 px)

    def __init__(self, library: LibraryManager, cache: CacheManager):
        self.library = library
        self.cache = cache
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=THUMB_WORKERS,
                                                          thread_name_prefix="vignettes")
        self.results: "queue.Queue[tuple]" = queue.Queue()
        self.futures: list[concurrent.futures.Future] = []

    def cancel_pending(self) -> None:
        for f in self.futures:
            f.cancel()
        self.futures = []

    def request(self, generation: int, index: int, photo: Photo) -> None:
        self.futures.append(self.pool.submit(self._work, generation, index, photo))

    def _work(self, generation: int, index: int, photo: Photo) -> None:
        img = None
        status = ""
        exists = self.library.original_exists(photo)
        cache_path = self.cache.thumb_cache_path(photo)
        size = self.size
        stored = THUMB_CACHE_SIZE
        if size > THUMB_CACHE_SIZE:          # grandes vignettes : cache séparé en 400 px
            cache_path, stored = cache_path[:-4] + "_400.jpg", 400
        try:
            if os.path.isfile(cache_path):
                img = load_pil_image(cache_path, size, size)
            else:
                src, _origin = self.library.find_display_file(photo, for_thumbnail=True)
                if src:
                    big = load_pil_image(src, stored, stored)
                    try:
                        self.cache.library.assert_outside(cache_path)
                        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
                        tmp = cache_path + ".part"
                        big.save(tmp, "JPEG", quality=85)
                        os.replace(tmp, cache_path)
                    except OSError:
                        pass  # le cache est facultatif
                    big.thumbnail((size, size))
                    img = big
                elif photo.is_video:
                    status = "video"
                elif file_ext(photo.image_path) in RAW_EXTS:
                    status = "raw"
                else:
                    status = "missing"
        except Exception as exc:  # fichier illisible : on n'interrompt rien
            status = "error"
            img = None
            sys.stderr.write(f"[vignette] {photo.id} : {exc}\n")
        self.results.put((generation, index, photo.id, img, exists, status))

    def shutdown(self) -> None:
        self.cancel_pending()
        self.pool.shutdown(wait=False, cancel_futures=True)


class OfflineThumbPreparer:
    """Prépare, en arrière-plan, la vignette en cache de chaque photo d'une bibliothèque.

    But : garder un aperçu de toutes les photos quand le disque sera débranché (le cache est
    hors de la bibliothèque, qui n'est que lue). Un seul thread, qui laisse passer la grille
    (busy()) et s'arrête si la bibliothèque devient inaccessible ou si cancel() est appelé.
    """

    BATCH = 400

    def __init__(self, library: "LibraryManager", cache: "CacheManager", busy: Callable[[], bool]):
        self.library, self.cache, self.busy = library, cache, busy
        self.stopped = threading.Event()
        self.total = self.seen = self.made = self.failed = 0
        self.finished = False
        self.interrupted = ""            # raison d'un arrêt avant la fin
        self.thread = threading.Thread(target=self._run, daemon=True, name="vignettes-hors-ligne")

    def start(self) -> None:
        self.thread.start()

    def cancel(self) -> None:
        self.stopped.set()

    def _run(self) -> None:
        try:
            con = sqlite3.connect(osutil.sqlite_uri(self.cache.index_path), uri=True)
            con.row_factory = sqlite3.Row
        except sqlite3.Error as exc:
            self.interrupted = f"index illisible ({exc})"
            self.finished = True
            return
        try:
            pm = PhotoManager(con)
            view = View("all")
            self.total = pm.count(view)
            for offset in range(0, self.total, self.BATCH):
                for photo in pm.page(view, offset, self.BATCH):
                    if self.stopped.is_set():
                        self.interrupted = "annulée"
                        return
                    self.seen += 1
                    self._one(photo)
                if not self.library.is_available():
                    self.interrupted = "bibliothèque déconnectée"
                    return
        except sqlite3.Error as exc:
            self.interrupted = f"index illisible ({exc})"
        finally:
            con.close()
            self.finished = True

    def _one(self, photo: "Photo") -> None:
        path = self.cache.thumb_cache_path(photo)
        if os.path.isfile(path) or os.path.isfile(path[:-4] + "_400.jpg"):
            return
        while self.busy() and not self.stopped.is_set():
            time.sleep(0.2)              # la grille passe d'abord
        try:
            src, _origin = self.library.find_display_file(photo, for_thumbnail=True)
            if not src:
                return                   # vidéo sans miniature, fichier absent… : rien à préparer
            img = load_pil_image(src, THUMB_CACHE_SIZE, THUMB_CACHE_SIZE)
            self.library.assert_outside(path)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = f"{path}.{threading.get_ident()}.part"
            img.save(tmp, "JPEG", quality=85)
            os.replace(tmp, path)
            self.made += 1
        except Exception as exc:          # une photo illisible n'arrête pas la préparation
            self.failed += 1
            sys.stderr.write(f"[vignettes hors ligne] {photo.id} : {exc}\n")


def last_known_location(app_library, photo: "Photo") -> str:
    """Où se trouvait le fichier la dernière fois que la bibliothèque ou le dossier était branché."""
    lines = []
    if not photo.source:                     # photo d'une bibliothèque
        root = getattr(app_library, "root", "")
        if root:
            lines.append(f"Bibliothèque : {safe_text(os.path.basename(root.rstrip('/')) or root)}")
            lines.append(f"Dernier emplacement connu de la bibliothèque : {safe_text(root)}")
        seen = set()
        for label, mp in (("Fichier", photo.image_path), ("Original", photo.original_path)):
            if not mp:
                continue
            path = app_library.to_linux(mp) if hasattr(app_library, "to_linux") else mp
            if path in seen:
                continue
            seen.add(path)
            outside = root and not is_inside(path, root)
            lines.append(f"{label}{' (hors de la bibliothèque)' if outside else ''} : {safe_text(path)}")
    else:
        lines.append(f"Dossier : {safe_text(os.path.dirname(photo.image_path))}")
        lines.append(f"Fichier : {safe_text(photo.image_path)}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Exploration de dossiers indépendants (lecture seule)
# ---------------------------------------------------------------------------

FOLDER_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff",
                     # 2.0 : RAW (aperçu intégré, ou rawpy) et HEIC (GdkPixbuf ou pillow-heif) ;
                     # un format non décodable est signalé sur sa vignette.
                     ".cr2", ".nef", ".arw", ".dng", ".pef", ".srw", ".heic", ".heif"}
FOLDER_CACHE_DIR = os.path.join(CACHE_DIR, "dossiers")
PLACES_DIR = os.path.join(CACHE_DIR, "lieux")          # 2.12 : noms de lieux GeoNames (hors ligne)

# (libellé, clé, ordre décroissant)
FOLDER_SORTS = [
    ("Nom (A → Z)", "name", False),
    ("Nom (Z → A)", "name", True),
    ("Date de modification (récentes)", "mtime", True),
    ("Date de modification (anciennes)", "mtime", False),
    ("Taille (grandes d'abord)", "size", True),
    ("Taille (petites d'abord)", "size", False),
]


def safe_text(value: str) -> str:
    """Nom affichable dans Tk, même si le nom de fichier n'est pas de l'UTF-8 valide."""
    try:
        value.encode("utf-8")
        return value
    except UnicodeEncodeError:
        return value.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def unix_to_interval(ts: float) -> Optional[float]:
    """Date Unix -> « TimerInterval » Apple (heure locale), pour réutiliser format_date."""
    try:
        return (storage.local_datetime(ts) - APPLE_EPOCH).total_seconds()
    except (OverflowError, OSError, ValueError):
        return None


def format_size(n: int) -> str:
    if n < 1024:
        return f"{n} o"
    for unit in ("Ko", "Mo", "Go", "To"):
        n /= 1024
        if n < 1024 or unit == "To":
            return f"{n:.1f} {unit}".replace(".", ",")
    return ""


def natural_key(text: str) -> list:
    """Clé de tri « naturelle » : IMG_2 avant IMG_10, sans tenir compte de la casse ni des accents."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", normalize_text(text))]


def image_size(path: str) -> Optional[tuple[int, int]]:
    """Dimensions d'une image (lecture de l'en-tête uniquement), orientation EXIF comprise."""
    if Image is None or file_ext(path) in RAW_TIFF_EXTS | HEIF_EXTS:
        return None
    try:
        with Image.open(path) as im:
            w, h = im.size
            try:
                if im.getexif().get(0x0112) in (5, 6, 7, 8):
                    w, h = h, w
            except Exception:
                pass
            return w, h
    except Exception:
        return None


class FolderScanner:
    """Recherche les images d'un dossier (et éventuellement de ses sous-dossiers).

    Lecture seule : seuls os.scandir() et stat() sont utilisés. Les dossiers
    inaccessibles et les fichiers illisibles sont comptés, sans interrompre l'analyse.
    Les éléments cachés (« .xxx », dont les fichiers « ._xxx » des disques macOS)
    et les liens symboliques vers des dossiers sont ignorés.
    """

    def __init__(self, root: str, recursive: bool):
        self.root = root
        self.recursive = recursive
        self.cancelled = threading.Event()
        self.entries: list[tuple[str, str, str, float, int]] = []   # chemin, sous-dossier, nom, mtime, taille
        self.errors: list[tuple[str, str]] = []                     # dossiers inaccessibles
        self.unreadable = 0
        self.dirs_seen = 0

    def cancel(self) -> None:
        self.cancelled.set()

    def run(self, progress: Callable[[int, int], None] = lambda d, n: None) -> None:
        stack: list[tuple[str, str]] = [(self.root, "")]
        last = time.monotonic()
        while stack:
            if self.cancelled.is_set():
                return
            directory, rel = stack.pop()
            try:
                with os.scandir(directory) as it:
                    items = list(it)
            except OSError as exc:
                self.errors.append((rel or ".", exc.strerror or str(exc)))
                continue
            self.dirs_seen += 1
            subdirs = []
            for e in items:
                name = e.name
                if name.startswith("."):
                    continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        if self.recursive:
                            subdirs.append((e.path, f"{rel}/{name}" if rel else name))
                        continue
                    if file_ext(name) not in FOLDER_IMAGE_EXTS or not e.is_file():
                        continue
                    st = e.stat()
                except OSError:
                    self.unreadable += 1
                    continue
                self.entries.append((e.path, rel, name, st.st_mtime, st.st_size))
            subdirs.sort(key=lambda d: natural_key(d[1]), reverse=True)
            stack.extend(subdirs)
            now = time.monotonic()
            if now - last > 0.25:
                last = now
                progress(self.dirs_seen, len(self.entries))


class FolderBrowser:
    """Contenu d'un dossier analysé : filtre, tri et pagination.

    Expose la même interface que PhotoManager (count, page, ids, get), ce qui permet
    de réutiliser la grille de vignettes et la visionneuse.
    """

    def __init__(self):
        self.root = ""
        self.recursive = False
        self.photos: list[Photo] = []
        self.errors: list[tuple[str, str]] = []
        self.unreadable = 0
        self.dir_counts: dict[str, int] = {}
        self.sort_key = "name"
        self.sort_desc = False
        self.query = ""
        self.subdir: Optional[str] = None
        self.only: Optional[set[str]] = None     # favoris / tag : clés des images à garder
        self.only_title = ""
        self.date_range: Optional[tuple[float, float]] = None   # chronologie (secondes Apple)
        self.order: list[int] = []

    def load(self, scanner: FolderScanner) -> None:
        self.root = scanner.root
        self.recursive = scanner.recursive
        self.errors = scanner.errors
        self.unreadable = scanner.unreadable
        self.photos = []
        self.dir_counts = {}
        for i, (path, rel, name, mtime, size) in enumerate(scanner.entries):
            interval = unix_to_interval(mtime)
            self.photos.append(Photo(
                id=i, guid="", caption="", comment="", rating=0, roll_id=None, media_type="Image",
                image_path=path, original_path="", thumb_path="", date=interval, mod_date=mtime,
                filename=safe_text(name), size=size, folder=safe_text(rel), source="folder"))
            key = safe_text(rel)
            self.dir_counts[key] = self.dir_counts.get(key, 0) + 1
        self.query = ""
        self.subdir = None
        self.only = None
        self.date_range = None
        self.refresh()

    def set_sort(self, key: str, desc: bool) -> None:
        self.sort_key, self.sort_desc = key, desc
        self.refresh()

    def refresh(self) -> None:
        """Recalcule la liste affichée (sous-dossier, recherche, tri)."""
        idx = range(len(self.photos))
        sub = self.subdir
        if sub:
            prefix = sub + "/"
            idx = [i for i in idx if self.photos[i].folder == sub or self.photos[i].folder.startswith(prefix)]
        if self.only is not None:
            only = self.only
            idx = [i for i in idx if path_key(self.photos[i].image_path) in only]
        if self.date_range is not None:
            a, b = self.date_range
            idx = [i for i in idx if self.photos[i].date is not None and a <= self.photos[i].date < b]
        q = normalize_text(self.query.strip())
        if q:
            idx = [i for i in idx if q in normalize_text(self.photos[i].filename)]
        ph = self.photos
        if self.sort_key == "mtime":
            key = lambda i: (ph[i].mod_date or 0)
        elif self.sort_key == "size":
            key = lambda i: ph[i].size
        else:
            key = lambda i: natural_key(f"{ph[i].folder}/{ph[i].filename}" if ph[i].folder else ph[i].filename)
        if self.sort_key == "position":
            key = lambda i: i
        self.order = sorted(idx, key=key, reverse=self.sort_desc)

    # -- interface commune avec PhotoManager -----------------------------------
    def count(self, _view=None) -> int:
        return len(self.order)

    def page(self, _view, offset: int, limit: int = PAGE_SIZE) -> list[Photo]:
        return [self.photos[i] for i in self.order[offset:offset + limit]]

    def ids(self, _view=None) -> list[int]:
        return list(self.order)

    def get(self, photo_id: int) -> Optional[Photo]:
        return self.photos[photo_id] if 0 <= photo_id < len(self.photos) else None


class FolderLibrary:
    """Équivalent de LibraryManager pour un dossier indépendant (lecture seule)."""

    def __init__(self, root: str):
        self.root = os.path.abspath(root) if root else ""

    existing = staticmethod(LibraryManager.existing)

    def is_available(self) -> bool:
        return bool(self.root) and os.path.isdir(self.root)

    def unavailable_message(self) -> str:
        return (f"Le dossier est inaccessible :\n{self.root}\n\n"
                "Vérifiez que le disque qui le contient est bien branché et monté.")

    def to_linux(self, path: str) -> str:
        return path

    def original_exists(self, photo: Photo) -> bool:
        try:
            return os.path.isfile(photo.image_path)
        except (OSError, ValueError):
            return False

    def find_display_file(self, photo: Photo, for_thumbnail: bool) -> tuple[Optional[str], str]:
        return (photo.image_path, "image") if self.original_exists(photo) else (None, "")

    def assert_outside(self, path: str) -> None:
        """Garde-fou : refuse toute écriture dans le dossier consulté."""
        if self.root and is_inside(path, self.root):
            raise PermissionError(f"Écriture refusée : {path} se trouve dans le dossier consulté.")


class CollectionBrowser(FolderBrowser):
    """Contenu d'un album virtuel : références vers des fichiers de plusieurs sources (ordre de l'album)."""

    def load_items(self, items: list) -> None:
        self.root = ""
        self.photos = []
        self.missing = 0
        for i, it in enumerate(items):
            try:
                st = os.stat(it.path)
                size, mtime = st.st_size, st.st_mtime
            except (OSError, ValueError):
                size, mtime = it.size, 0.0
                self.missing += 1
            self.photos.append(Photo(
                id=i, guid="", caption="", comment="", rating=0, roll_id=None, media_type="Image",
                image_path=it.path, original_path="", thumb_path="", date=it.date, mod_date=mtime,
                filename=it.filename or os.path.basename(it.path), size=size, folder="", source="folder",
                ref=(it.scope, it.key)))
        self.dir_counts = {}
        self.query = ""
        self.subdir = None
        self.only = None
        self.date_range = None
        self.sort_key, self.sort_desc = "position", False
        self.refresh()


class CollectionLibrary(FolderLibrary):
    """Équivalent de FolderLibrary pour les albums virtuels : chemins absolus, sources protégées."""

    def __init__(self, protected: Callable[[], list]):
        super().__init__("")
        self._protected = protected
        self._dirs: set[str] = set()

    def set_items(self, items: list) -> None:
        self._dirs = {os.path.dirname(i.path) for i in items if i.path}

    def is_available(self) -> bool:
        return True

    def unavailable_message(self) -> str:
        return "Certaines photos de cet album sont introuvables (disque débranché ou fichier déplacé)."

    def assert_outside(self, path: str) -> None:
        storage.assert_outside(path, list(self._protected()) + sorted(self._dirs))


class HistoryLibrary(LibraryManager):
    """Historique (2.16) : photos de toutes les bibliothèques déjà indexées. Les chemins sont convertis
    au chargement (chaque bibliothèque a sa racine macOS) : ici, to_linux ne fait plus rien."""

    def __init__(self, protected: Callable[[], list]):          # pas d'appel au parent : aucune racine
        self.root = ""
        self.xml_path = ""
        self.mac_root = ""
        self._lib_dirname = ""
        self._protected = protected
        self.roots: list[str] = []

    def to_linux(self, mac_path: str) -> str:
        return mac_path or ""

    def is_available(self) -> bool:
        return True

    def unavailable_message(self) -> str:
        return "Certaines bibliothèques de l'historique sont inaccessibles (disque débranché)."

    def assert_outside(self, path: str) -> None:
        storage.assert_outside(path, list(self._protected()) + list(self.roots))


class HistoryThumbCache:
    """Vignettes de l'historique : celles déjà en cache pour chaque bibliothèque (aussi disque débranché)."""

    def __init__(self, library: HistoryLibrary, app):
        self.library = library
        self.app = app
        self.cache_dir = CACHE_DIR
        self.thumb_dir = os.path.join(CACHE_DIR, "bibliotheques")

    def ensure_dirs(self) -> None:
        pass

    def usable(self) -> bool:
        return True

    def thumb_cache_path(self, photo: Photo) -> str:
        b = getattr(self.app, "hist_browser", None)
        cache_dir, oid = b.origin[photo.id][:2] if b is not None and photo.id < len(b.origin) else ("", photo.id)
        stamp = int(photo.mod_date or 0)
        return os.path.join(cache_dir or CACHE_DIR, "thumbs", f"{oid % 256:02x}", f"{oid}_{stamp}.jpg")


class HistoryBrowser(FolderBrowser):
    """Toutes les photos de toutes les bibliothèques indexées, récentes d'abord (année ou sans date)."""

    def load_history(self, photos: list, origin: list) -> None:
        self.root = ""
        self.photos = photos
        self.origin = origin
        self.dir_counts = {}
        self.query = ""
        self.subdir = None
        self.only = None
        self.date_range = None
        self.no_date = False
        self.sort_key, self.sort_desc = "position", False
        self.refresh()

    def refresh(self) -> None:
        if getattr(self, "no_date", False):
            self.order = [i for i, p in enumerate(self.photos) if p.date is None]
            return
        super().refresh()


def load_history(cancel: Callable[[], bool], progress: Callable[[str], None]) -> dict:
    """Lit (lecture seule) l'index de chaque bibliothèque déjà ouverte : photos converties en chemins
    Linux, rangées des plus récentes aux plus anciennes (sans date à la fin)."""
    base = os.path.join(CACHE_DIR, "bibliotheques")
    try:
        dirs = sorted(os.path.join(base, d) for d in os.listdir(base))
    except OSError:
        dirs = []
    photos: list = []
    origin: list = []
    libs: list = []
    for cache_dir in dirs:
        if cancel():
            return {}
        index = os.path.join(cache_dir, "index.sqlite3")
        if not os.path.isfile(index):
            continue
        try:
            con = sqlite3.connect(osutil.sqlite_uri(index), uri=True)
            con.row_factory = sqlite3.Row
        except sqlite3.Error:
            continue
        try:
            meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
            root = meta.get("library_root", "")
            if meta.get("complete") != "1" or meta.get("schema") != INDEX_SCHEMA_VERSION or not root:
                continue
            lib = LibraryManager(root)
            lib.set_mac_root(meta.get("archive_path", ""))
            name = safe_text(os.path.basename(root.rstrip("/")) or root)
            scope = library_scope(root)
            progress(f"{name}…")
            n = 0
            for r in mdlib.iter_rows(con, f"SELECT {PhotoManager.COLUMNS} FROM photos p"):
                ph = PhotoManager._photo(r)
                oid = ph.id
                ph.ref = (scope, ph.guid or f"id:{oid}")
                ph.image_path = lib.to_linux(ph.image_path)
                ph.original_path = lib.to_linux(ph.original_path)
                ph.thumb_path = lib.to_linux(ph.thumb_path)
                ph.folder = name
                photos.append(ph)
                origin.append((cache_dir, oid, root))
                n += 1
            libs.append({"root": root, "name": name, "count": n, "cache_dir": cache_dir})
        except sqlite3.Error:
            continue
        finally:
            con.close()
    progress("Classement par date…")
    order = sorted(range(len(photos)), key=lambda i: (photos[i].date is None, -(photos[i].date or 0)))
    photos = [photos[i] for i in order]
    origin = [origin[i] for i in order]
    years: dict = {}
    for i, ph in enumerate(photos):
        ph.id = i
        dt = timer_interval_to_datetime(ph.date) if ph.date is not None else None
        y = dt.year if dt is not None else 0
        years[y] = years.get(y, 0) + 1
    return {"photos": photos, "origin": origin, "libs": libs, "years": years}


def load_folder_history(cancel: Callable[[], bool], progress: Callable[[str], None]) -> dict:
    """Historique des dossiers (2.17) : réunion des instantanés de tous les dossiers déjà ouverts (liste
    des images vue à chaque visite), datés par l'EXIF si les métadonnées ont été lues, sinon par la date
    du fichier ; des plus récentes aux plus anciennes. Lecture du cache d'iphotor seulement."""
    files: dict = {}
    roots: list = []
    for snap in folderlib.iter_snapshots(FOLDER_CACHE_DIR):
        if cancel():
            return {}
        root = snap["root"]
        roots.append(root)
        progress(f"{safe_text(root)} — {format_count(len(snap['files']))} images…")
        exact = snap.get("mtimes") or {}
        for path, sig in snap["files"].items():
            prev = files.get(path)
            if prev is not None and prev[1] is not None and not float(prev[1]).is_integer():
                continue
            try:
                size_s, mt_s = str(sig).split(":", 1)
                size, mtime = int(size_s), float(mt_s)
            except ValueError:
                continue
            files[path] = (size, float(exact.get(path, mtime)))
    if cancel():
        return {}
    taken: dict = {}
    meta = os.path.join(FOLDER_CACHE_DIR, "metadata.sqlite3")
    if os.path.isfile(meta):
        progress("Dates de prise de vue (index des métadonnées)…")
        try:
            con = sqlite3.connect(osutil.sqlite_uri(meta), uri=True)
            try:
                taken = {k: t for k, t in con.execute("SELECT key, taken FROM photo_meta WHERE taken IS NOT NULL")}
            finally:
                con.close()
        except sqlite3.Error:
            taken = {}
    progress("Classement par date…")
    parents: dict = {}
    rows = []
    for path, (size, mtime) in files.items():
        when = taken.get(path_key(path)) or mtime
        parent = os.path.basename(os.path.dirname(path))
        parent = parents.setdefault(parent, parent)
        rows.append((path, size, mtime, unix_to_interval(when) if when else None, parent))
    rows.sort(key=lambda r: (r[3] is None, -(r[3] or 0)))
    years: dict = {}
    for r in rows:
        dt = timer_interval_to_datetime(r[3]) if r[3] is not None else None
        y = dt.year if dt is not None else 0
        years[y] = years.get(y, 0) + 1
    return {"rows": rows, "roots": sorted(set(roots)), "years": years}


class FolderHistoryBrowser:
    """Historique des dossiers : lignes compactes (chemin, taille, date du fichier, date, dossier parent) ;
    les objets Photo ne sont fabriqués qu'à l'affichage (près d'un demi-million d'images possible)."""

    def __init__(self, rows: list):
        self.rows = rows
        self.root = ""
        self.query = ""
        self.date_range: Optional[tuple[float, float]] = None
        self.no_date = False
        self.order: list[int] = []
        self.refresh()

    def refresh(self) -> None:
        rows = self.rows
        idx = range(len(rows))
        if self.no_date:
            idx = [i for i in idx if rows[i][3] is None]
        elif self.date_range is not None:
            a, b = self.date_range
            idx = [i for i in idx if rows[i][3] is not None and a <= rows[i][3] < b]
        q = normalize_text(self.query.strip())
        if q:
            idx = [i for i in idx if q in normalize_text(os.path.basename(rows[i][0]))]
        self.order = list(idx)

    def _photo(self, i: int) -> Photo:
        path, size, mtime, date, parent = self.rows[i]
        return Photo(id=i, guid="", caption="", comment="", rating=0, roll_id=None, media_type="Image",
                     image_path=path, original_path="", thumb_path="", date=date, mod_date=mtime,
                     filename=safe_text(os.path.basename(path)), size=size, folder=parent, source="folder",
                     ref=(FILES_SCOPE, path_key(path)))

    def count(self, _view=None) -> int:
        return len(self.order)

    def page(self, _view, offset: int, limit: int = PAGE_SIZE) -> list[Photo]:
        return [self._photo(i) for i in self.order[offset:offset + limit]]

    def ids(self, _view=None) -> list[int]:
        return list(self.order)

    def get(self, photo_id: int) -> Optional[Photo]:
        return self._photo(photo_id) if 0 <= photo_id < len(self.rows) else None


class FolderThumbCache:
    """Cache des miniatures des dossiers indépendants (~/.cache/photoexplorer_iphoto/dossiers/)."""

    def __init__(self, library: FolderLibrary):
        self.library = library
        self.cache_dir = FOLDER_CACHE_DIR
        self.thumb_dir = os.path.join(self.cache_dir, "thumbs")

    def ensure_dirs(self) -> None:
        self.library.assert_outside(self.thumb_dir)
        os.makedirs(self.thumb_dir, exist_ok=True)

    def usable(self) -> bool:
        """Le cache est-il hors du dossier consulté ?"""
        return not (self.library.root and is_inside(self.thumb_dir, self.library.root))

    def thumb_cache_path(self, photo: Photo) -> str:
        key = f"{photo.image_path}|{photo.size}|{photo.mod_date}"
        digest = hashlib.sha1(key.encode("utf-8", "surrogateescape")).hexdigest()
        return os.path.join(self.thumb_dir, digest[:2], digest + ".jpg")

    clear_thumbnails = CacheManager.clear_thumbnails
    thumbnails_size = CacheManager.thumbnails_size


class FolderHistoryLibrary(CollectionLibrary):
    """Historique des dossiers : chemins absolus, tous les dossiers déjà ouverts protégés."""


class FolderHistoryThumbCache(FolderThumbCache):
    """Vignettes de l'historique des dossiers : même cache que le mode dossier. Un ancien instantané ne
    garde que la date du fichier à la seconde : on relit alors la date exacte si le disque est branché."""

    def thumb_cache_path(self, photo: Photo) -> str:
        if photo.mod_date is not None and float(photo.mod_date).is_integer():
            try:
                photo.mod_date = os.stat(photo.image_path).st_mtime
            except (OSError, ValueError):
                pass
        return super().thumb_cache_path(photo)


# ---------------------------------------------------------------------------
# Favoris et tags (stockés hors des bibliothèques et des dossiers consultés)
# ---------------------------------------------------------------------------

DATA_DIR = os.path.join(osutil.data_home(), "iphotor")
ANNOTATIONS_PATH = os.path.join(DATA_DIR, "annotations.sqlite3")
FILES_SCOPE = "fichiers"   # images des dossiers indépendants (clé = chemin absolu)


def library_scope(root: str) -> str:
    return "bib:" + os.path.abspath(root.rstrip("/"))


def path_key(path: str) -> str:
    """Clé texte d'un chemin, même si le nom n'est pas de l'UTF-8 valide."""
    path = os.path.abspath(path)
    try:
        path.encode("utf-8")
        return path
    except UnicodeEncodeError:
        return "hex:" + os.fsencode(path).hex()


def photo_scope_key(photo: Photo, library_root: str) -> tuple[str, str]:
    """(portée, clé) qui identifie durablement une photo pour les favoris et les tags."""
    if photo.source == "folder":
        return FILES_SCOPE, path_key(photo.image_path)
    return library_scope(library_root), (photo.guid or f"id:{photo.id}")


def clean_tag(tag: str) -> str:
    return " ".join(tag.replace(",", " ").split())[:60]


class Annotations:
    """Favoris et tags de l'utilisateur (~/.local/share/iphotor/annotations.sqlite3).

    Ces informations appartiennent à iphotor : elles ne sont jamais écrites dans la
    bibliothèque ni dans les dossiers consultés, et survivent à un vidage du cache.
    """

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS favorites (scope TEXT, key TEXT, added REAL, PRIMARY KEY (scope, key));
    CREATE TABLE IF NOT EXISTS tags (scope TEXT, key TEXT, tag TEXT, PRIMARY KEY (scope, key, tag));
    CREATE INDEX IF NOT EXISTS idx_tags_tag ON tags(scope, tag);
    CREATE TABLE IF NOT EXISTS notes (scope TEXT, key TEXT, note TEXT, modified REAL, PRIMARY KEY (scope, key));
    """

    def __init__(self, path: str = ANNOTATIONS_PATH):
        self.path = path
        self.con: Optional[sqlite3.Connection] = None
        self.error = ""
        self._fav: dict[str, set[str]] = {}
        self._tags: dict[str, dict[str, list[str]]] = {}
        self._notes: dict[str, dict[str, str]] = {}

    def _db(self) -> sqlite3.Connection:
        if self.con is None:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            self.con = sqlite3.connect(self.path)
            self.con.executescript(self.SCHEMA)
        return self.con

    def close(self) -> None:
        if self.con is not None:
            self.con.close()
            self.con = None

    def _load(self, scope: str) -> None:
        if scope in self._fav:
            return
        con = self._db()
        self._fav[scope] = {r[0] for r in con.execute("SELECT key FROM favorites WHERE scope=?", (scope,))}
        tags: dict[str, list[str]] = {}
        for key, tag in con.execute("SELECT key, tag FROM tags WHERE scope=?", (scope,)):
            tags.setdefault(key, []).append(tag)
        for lst in tags.values():
            lst.sort(key=normalize_text)
        self._tags[scope] = tags
        self._notes[scope] = {k: n for k, n in con.execute("SELECT key, note FROM notes WHERE scope=?", (scope,))}

    # -- favoris -------------------------------------------------------------
    def is_favorite(self, scope: str, key: str) -> bool:
        self._load(scope)
        return key in self._fav[scope]

    def set_favorite(self, scope: str, key: str, on: bool) -> None:
        self._load(scope)
        con = self._db()
        with con:
            if on:
                con.execute("INSERT OR REPLACE INTO favorites VALUES (?, ?, ?)", (scope, key, time.time()))
                self._fav[scope].add(key)
            else:
                con.execute("DELETE FROM favorites WHERE scope=? AND key=?", (scope, key))
                self._fav[scope].discard(key)

    def favorites(self, scope: str) -> set[str]:
        self._load(scope)
        return set(self._fav[scope])

    # -- tags ----------------------------------------------------------------
    def tags_of(self, scope: str, key: str) -> list[str]:
        self._load(scope)
        return list(self._tags[scope].get(key, []))

    def set_tags(self, scope: str, key: str, tags: Iterable[str]) -> None:
        self._load(scope)
        clean = sorted({t for t in (clean_tag(x) for x in tags) if t}, key=normalize_text)
        con = self._db()
        with con:
            con.execute("DELETE FROM tags WHERE scope=? AND key=?", (scope, key))
            con.executemany("INSERT INTO tags VALUES (?, ?, ?)", [(scope, key, t) for t in clean])
        if clean:
            self._tags[scope][key] = clean
        else:
            self._tags[scope].pop(key, None)

    def all_tags(self, scope: str) -> list[str]:
        self._load(scope)
        names = {t for lst in self._tags[scope].values() for t in lst}
        return sorted(names, key=normalize_text)

    def keys_with_tag(self, scope: str, tag: str) -> set[str]:
        self._load(scope)
        return {k for k, lst in self._tags[scope].items() if tag in lst}

    def rename_tag(self, scope: str, old: str, new: str) -> int:
        """Renomme (ou fusionne) un tag sur toutes les photos ; renvoie le nombre de photos."""
        new = clean_tag(new)
        keys = self.keys_with_tag(scope, old)
        for k in keys:
            self.set_tags(scope, k, [new if t == old else t for t in self.tags_of(scope, k)])
        return len(keys)

    # -- notes personnelles ---------------------------------------------------------
    def note_of(self, scope: str, key: str) -> str:
        self._load(scope)
        return self._notes[scope].get(key, "")

    def set_note(self, scope: str, key: str, note: str) -> None:
        self._load(scope)
        note = note.strip()
        con = self._db()
        with con:
            if note:
                con.execute("INSERT OR REPLACE INTO notes VALUES (?, ?, ?, ?)", (scope, key, note, time.time()))
                self._notes[scope][key] = note
            else:
                con.execute("DELETE FROM notes WHERE scope=? AND key=?", (scope, key))
                self._notes[scope].pop(key, None)

    def notes(self, scope: str) -> dict[str, str]:
        self._load(scope)
        return dict(self._notes[scope])


# ---------------------------------------------------------------------------
# Informations EXIF
# ---------------------------------------------------------------------------

_EXIF_ORIENT = {1: "Normale", 2: "Miroir horizontal", 3: "Retournée (180°)", 4: "Miroir vertical",
                5: "Miroir + rotation 90° antihoraire", 6: "Rotation 90° horaire",
                7: "Miroir + rotation 90° horaire", 8: "Rotation 90° antihoraire"}
_EXIF_PROGRAM = {0: "Non défini", 1: "Manuel", 2: "Programme normal", 3: "Priorité ouverture",
                 4: "Priorité vitesse", 5: "Créatif", 6: "Action", 7: "Portrait", 8: "Paysage"}
_EXIF_METERING = {0: "Inconnue", 1: "Moyenne", 2: "Pondérée centrale", 3: "Spot", 4: "Multi-spot",
                  5: "Matricielle", 6: "Partielle", 255: "Autre"}
_EXIF_WB = {0: "Automatique", 1: "Manuelle"}
_EXIF_SKIP_BINARY = {0x927C, 0x9286, 0x02BC, 0x8773, 0x83BB}  # MakerNote, UserComment, XMP, ICC, IPTC


def _rational(value) -> Optional[float]:
    try:
        if isinstance(value, tuple) and len(value) == 2:
            return value[0] / value[1] if value[1] else None
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _exif_text(value) -> str:
    """Valeur EXIF brute -> texte lisible."""
    if isinstance(value, bytes):
        raw = value.rstrip(b"\x00")
        if raw and len(raw) <= 200 and all(32 <= b < 127 for b in raw):
            return raw.decode("ascii")
        return f"(données binaires, {len(value)} octets)"
    if isinstance(value, str):
        return value.replace("\x00", "").strip()
    if isinstance(value, tuple):
        return ", ".join(_exif_text(v) for v in value[:16]) + (" …" if len(value) > 16 else "")
    f = _rational(value) if not isinstance(value, int) else None
    if f is not None and not isinstance(value, (int, float)):
        return f"{f:.6g}"
    return str(value)


def _gps_degrees(dms, ref) -> Optional[float]:
    try:
        d, m, s = (_rational(x) for x in dms)
        val = d + m / 60 + s / 3600
    except (TypeError, ValueError):
        return None
    ref = ref.decode() if isinstance(ref, bytes) else str(ref or "")
    return -val if ref.strip().upper() in ("S", "W") else val


def _user_comment(value) -> str:
    if isinstance(value, bytes) and len(value) > 8:
        head, body = value[:8], value[8:]
        try:
            text = body.decode("utf-16" if head.startswith(b"UNICODE") else "latin-1")
        except UnicodeDecodeError:
            return ""
        return text.replace("\x00", "").strip()
    return _exif_text(value) if isinstance(value, str) else ""


def read_exif(path: str) -> dict:
    """Lit les métadonnées EXIF d'un fichier (lecture seule, en-tête uniquement).

    Renvoie {"summary": [(libellé, valeur)], "groups": [(groupe, [(balise, valeur)])],
             "gps": (lat, lon) | None, "error": str}.
    """
    result: dict = {"summary": [], "groups": [], "gps": None, "error": ""}
    try:
        import warnings
        from PIL import ExifTags
        with warnings.catch_warnings(), Image.open(path) as im:
            warnings.simplefilter("ignore")
            fmt, dims, mode = im.format or "", im.size, im.mode
            exif = im.getexif()
            ifd0 = dict(exif)
            try:
                sub = dict(exif.get_ifd(0x8769))
            except Exception:
                sub = {}
            try:
                gps = dict(exif.get_ifd(0x8825))
            except Exception:
                gps = {}
            info = {k: v for k, v in im.info.items() if isinstance(v, str) and len(v) < 300}
    except Exception as exc:
        tool = shutil.which("exiftool")
        if tool:
            return _read_exif_tool(tool, path)
        if file_ext(path) in HEIF_EXTS:
            result["error"] = ("Les informations EXIF des fichiers HEIC ne peuvent être lues qu'avec "
                               "l'outil exiftool (paquet libimage-exiftool-perl).")
        else:
            detail = "format non reconnu" if "cannot identify image file" in str(exc) else str(exc)
            result["error"] = f"Lecture des informations impossible : {detail}"
        return result

    tags = dict(ifd0)
    tags.update(sub)
    s: list[tuple[str, str]] = []
    s.append(("Format", f"{fmt} — {mode}" if fmt else mode))
    w, h = dims
    if file_ext(path) in RAW_EXTS and tags.get(0xA002) and tags.get(0xA003):
        w, h = int(tags[0xA002]), int(tags[0xA003])    # le RAW lui-même, pas son aperçu
    if tags.get(0x0112) in (5, 6, 7, 8):
        w, h = h, w
    s.append(("Dimensions", f"{w} × {h} px ({w * h / 1e6:.1f} Mpx)".replace(".", ",")))
    make, model = _exif_text(tags.get(0x010F, "")).strip(), _exif_text(tags.get(0x0110, "")).strip()
    if model or make:
        s.append(("Appareil", model if make and model.lower().startswith(make.split()[0].lower())
                  else " ".join(x for x in (make, model) if x)))
    if 0xA434 in tags:
        s.append(("Objectif", _exif_text(tags[0xA434])))
    for tag, label in ((0x9003, "Date de prise de vue"), (0x0132, "Date de modification")):
        if tag in tags:
            s.append((label, _exif_text(tags[tag]).replace(":", "-", 2).replace(" ", " à ", 1)))
            break
    t = _rational(tags.get(0x829A))
    if t:
        s.append(("Temps de pose", f"1/{round(1 / t)} s" if t < 1 else f"{t:g} s"))
    f = _rational(tags.get(0x829D))
    if f:
        s.append(("Ouverture", f"f/{f:.1f}".replace(".", ",")))
    iso = tags.get(0x8827)
    if iso:
        s.append(("Sensibilité", f"ISO {iso[0] if isinstance(iso, tuple) else iso}"))
    fl = _rational(tags.get(0x920A))
    if fl:
        eq = tags.get(0xA405)
        s.append(("Focale", f"{fl:g} mm".replace(".", ",") + (f" (équiv. 24×36 : {eq} mm)" if eq else "")))
    bias = _rational(tags.get(0x9204))
    if bias is not None and 0x9204 in tags:
        s.append(("Correction d'exposition", f"{bias:+.1f} EV".replace(".", ",")))
    if 0x8822 in tags:
        s.append(("Mode d'exposition", _EXIF_PROGRAM.get(tags[0x8822], str(tags[0x8822]))))
    if 0x9207 in tags:
        s.append(("Mesure", _EXIF_METERING.get(tags[0x9207], str(tags[0x9207]))))
    if 0x9209 in tags:
        try:
            s.append(("Flash", "Déclenché" if int(tags[0x9209]) & 1 else "Non déclenché"))
        except (TypeError, ValueError):
            pass
    if 0xA403 in tags:
        s.append(("Balance des blancs", _EXIF_WB.get(tags[0xA403], str(tags[0xA403]))))
    if 0x0112 in tags:
        s.append(("Orientation", _EXIF_ORIENT.get(tags[0x0112], str(tags[0x0112]))))
    for tag, label in ((0x0131, "Logiciel"), (0x013B, "Auteur"), (0x8298, "Copyright"),
                       (0x010E, "Description")):
        if tags.get(tag):
            txt = _exif_text(tags[tag])
            if txt and not txt.startswith("(données"):
                s.append((label, txt))
    uc = _user_comment(tags.get(0x9286))
    if uc:
        s.append(("Commentaire", uc))
    if gps:
        lat = _gps_degrees(gps.get(2), gps.get(1)) if 2 in gps else None
        lon = _gps_degrees(gps.get(4), gps.get(3)) if 4 in gps else None
        if lat is not None and lon is not None:
            result["gps"] = (lat, lon)
            s.append(("Coordonnées GPS", f"{lat:.6f}, {lon:.6f}"))
        alt = _rational(gps.get(6))
        if alt is not None:
            below = gps.get(5) in (1, b"\x01")
            s.append(("Altitude", f"{-alt if below else alt:.0f} m"))
    if len(s) <= 2 and not info:
        s.append(("EXIF", "Aucune information EXIF dans ce fichier"))
    result["summary"] = s

    def named(d: dict, names: dict) -> list[tuple[str, str]]:
        out = []
        for tag in sorted(d):
            if tag in (0x8769, 0x8825, 0xA005):
                continue   # pointeurs vers les sous-répertoires
            name = names.get(tag, f"0x{tag:04X}")
            value = d[tag]
            if tag in _EXIF_SKIP_BINARY and isinstance(value, bytes):
                text = _user_comment(value) if tag == 0x9286 else f"(données binaires, {len(value)} octets)"
            else:
                text = _exif_text(value)
            out.append((name, text))
        return out

    groups = []
    if ifd0:
        groups.append(("Image (IFD0)", named(ifd0, ExifTags.TAGS)))
    if sub:
        groups.append(("Exif", named(sub, ExifTags.TAGS)))
    if gps:
        groups.append(("GPS", named(gps, ExifTags.GPSTAGS)))
    if info:
        groups.append(("Autres métadonnées du fichier", sorted(info.items())))
    result["groups"] = groups
    return result


def _read_exif_tool(tool: str, path: str) -> dict:
    """Repli sur exiftool (HEIC, RAW non lisibles par Pillow)."""
    result: dict = {"summary": [], "groups": [], "gps": None, "error": ""}
    try:
        out = subprocess.run([tool, "-json", "-G1", "-s", "--", path], capture_output=True,
                             timeout=30, check=False,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        data = json.loads(out.decode("utf-8", "replace"))[0]
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
        result["error"] = f"Lecture des informations impossible : {exc}"
        return result
    groups: dict[str, list[tuple[str, str]]] = {}
    for k, v in data.items():
        if k == "SourceFile":
            continue
        g, _, name = k.partition(":")
        if not name:
            g, name = "Fichier", k
        groups.setdefault(g, []).append((name, _exif_text(v) if not isinstance(v, (int, float)) else str(v)))
    flat = {name: val for lst in groups.values() for name, val in lst}
    for key, label in (("Model", "Appareil"), ("LensModel", "Objectif"), ("DateTimeOriginal", "Date de prise de vue"),
                       ("ExposureTime", "Temps de pose"), ("FNumber", "Ouverture"), ("ISO", "Sensibilité"),
                       ("FocalLength", "Focale"), ("ImageSize", "Dimensions"), ("GPSPosition", "Coordonnées GPS")):
        if key in flat:
            result["summary"].append((label, flat[key]))
    result["groups"] = sorted(groups.items())
    return result


# ---------------------------------------------------------------------------
# Presse-papiers (image) : wl-copy, xclip, ou GTK en processus auxiliaire
# ---------------------------------------------------------------------------

CLIPBOARD_MAX_SIDE = 8000

# Processus auxiliaire : garde l'image dans le presse-papiers (X11 / XWayland) jusqu'à ce
# qu'une autre application en prenne possession. Tk ne sait copier que du texte.
_GTK_CLIP_HELPER = r"""
import sys
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
data = sys.stdin.buffer.read()
loader = GdkPixbuf.PixbufLoader.new_with_type("png"); loader.write(data); loader.close()
cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
cb.set_image(loader.get_pixbuf())
armed = [False]
def changed(*_):
    if armed[0]:
        Gtk.main_quit()
cb.connect("owner-change", changed)
GLib.timeout_add(800, lambda: armed.__setitem__(0, True) or False)
GLib.timeout_add_seconds(6 * 3600, lambda: Gtk.main_quit() or False)
print("ok", flush=True)
Gtk.main()
"""


def image_to_png(path: str) -> bytes:
    img = load_pil_image(path, CLIPBOARD_MAX_SIDE, CLIPBOARD_MAX_SIDE)
    if img.mode not in ("RGB", "RGBA", "L", "LA"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    buf = io.BytesIO()
    img.save(buf, "PNG", compress_level=3)
    return buf.getvalue()


def clipboard_methods() -> list[str]:
    if osutil.IS_WINDOWS:
        return ["windows"]
    methods = []
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        methods.append("wl-copy")
    if os.environ.get("DISPLAY") and shutil.which("xclip"):
        methods.append("xclip")
    if os.environ.get("DISPLAY"):
        methods.append("gtk")
    return methods


def copy_png_to_clipboard(png: bytes) -> str:
    """Place une image PNG dans le presse-papiers. Renvoie la méthode utilisée, lève OSError sinon."""
    errors = []
    for method in clipboard_methods():
        try:
            if method == "windows":
                osutil.windows_copy_image(png)
                return method
            if method == "wl-copy":
                cmd, env = ["wl-copy", "--type", "image/png"], None
            elif method == "xclip":
                cmd, env = ["xclip", "-selection", "clipboard", "-t", "image/png", "-i"], None
            else:
                cmd = [sys.executable, "-c", _GTK_CLIP_HELPER]
                env = dict(os.environ, GDK_BACKEND="x11")
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, env=env, start_new_session=True,
                                    cwd=os.path.expanduser("~"))
            proc.stdin.write(png)
            proc.stdin.close()
            if method == "gtk":
                if proc.stdout.readline().strip() != b"ok":
                    raise OSError("GTK indisponible (paquets python3-gi et gir1.2-gtk-3.0)")
            else:
                try:
                    if proc.wait(timeout=5) != 0:
                        raise OSError(f"{method} a échoué")
                except subprocess.TimeoutExpired:
                    pass   # xclip reste actif pour servir le presse-papiers
            proc.stdout.close()
            return method
        except (OSError, ValueError) as exc:
            errors.append(f"{method} : {exc}")
    raise OSError("aucun moyen de copier une image dans le presse-papiers"
                  + (" (" + " ; ".join(errors) + ")" if errors else ""))


def resolve_photo_file(library, photo: Photo, original: bool = False) -> Optional[str]:
    """Fichier d'une photo sur le disque : version affichée (par défaut) ou original."""
    if photo.source == "folder":
        return photo.image_path if library.original_exists(photo) else None
    order = (photo.original_path, photo.image_path) if original else (photo.image_path, photo.original_path)
    for mp in order:
        if mp:
            real = library.existing(library.to_linux(mp))
            if real:
                return real
    return None


# ---------------------------------------------------------------------------
# Copie vers un dossier de destination (les fichiers sources ne sont que lus)
# ---------------------------------------------------------------------------

_BAD_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name: str, fallback: str = "Sans titre") -> str:
    """Nom de fichier ou de dossier valide aussi sur les clés USB (FAT/exFAT)."""
    name = _BAD_NAME_CHARS.sub("_", safe_text(name)).strip().rstrip(".").strip()
    return osutil.safe_windows_name(name[:120]) if name else fallback


def unique_path(directory: str, name: str, taken: Optional[set[str]] = None) -> str:
    """Chemin libre dans directory : « nom.jpg », sinon « nom (2).jpg »… (aucun écrasement)."""
    stem, ext = os.path.splitext(name)
    taken = taken if taken is not None else set()
    n = 1
    while True:
        candidate = name if n == 1 else f"{stem} ({n}){ext}"
        path = os.path.join(directory, candidate)
        if candidate.lower() not in taken and not os.path.lexists(path):
            taken.add(candidate.lower())
            return path
        n += 1


class CopyTask:
    """Copie des photos vers un dossier, dans un thread. Ne remplace jamais un fichier.

    items : liste (photo, sous-dossier relatif). resolve(photo) renvoie le fichier source
    (ou None s'il est introuvable) ; il est appelé dans le thread, car un disque externe
    peut être lent. Les fichiers sources ne sont ouverts qu'en lecture.
    """

    def __init__(self, items: list[tuple[Photo, str]], resolve: Callable[[Photo], Optional[str]],
                 dest: str, forbidden: list[str], pattern: str = "", convert: bool = False, max_side: int = 0):
        self.pattern = pattern            # motif de nom (vide : nom d'origine)
        self.convert = convert            # conversion en JPEG (HEIC, PNG, TIFF, RAW…)
        self.max_side = max_side          # redimensionnement (0 : taille d'origine) ; implique la conversion
        self.items = items
        self.resolve = resolve
        self.dest = dest
        self.forbidden = [r for r in forbidden if r]
        self.cancelled = threading.Event()
        self.phase = "prepare"
        self.total = len(items)
        self.done = 0
        self.copied = 0
        self.bytes_done = 0
        self.total_bytes = 0
        self.missing: list[str] = []
        self.failed: list[str] = []
        self.created_dirs: set[str] = set()
        self.finished = False
        self.fatal = ""

    def check_destination(self) -> None:
        """Contrôles rapides (dans le thread de l'interface) ; lève une erreur explicite."""
        if not os.path.isdir(self.dest):
            raise OSError(f"Le dossier de destination n'existe pas :\n{self.dest}")
        for root in self.forbidden:
            if is_inside(self.dest, root):
                raise PermissionError(
                    "La destination se trouve dans une bibliothèque ou un dossier consulté, qui sont "
                    f"en lecture seule :\n{root}\n\nChoisissez un autre dossier.")
        if not os.access(self.dest, os.W_OK | os.X_OK):
            raise PermissionError(f"Vous n'avez pas le droit d'écrire dans :\n{self.dest}")

    def _assert_target(self, path: str) -> None:
        for root in self.forbidden:
            if is_inside(path, root):
                raise PermissionError(f"Écriture refusée dans {root}")

    def run(self) -> None:
        try:
            jobs: list[tuple[str, str, str, Photo]] = []      # source, sous-dossier, libellé, photo
            for photo, subdir in self.items:
                if self.cancelled.is_set():
                    return
                label = photo.filename or photo.label
                src = self.resolve(photo)
                if not src:
                    self.missing.append(label)
                    continue
                try:
                    self.total_bytes += os.path.getsize(src)
                except OSError:
                    self.missing.append(label)
                    continue
                jobs.append((src, subdir, label, photo))
                self.done += 1
            free = shutil.disk_usage(self.dest).free
            if self.total_bytes > free:
                self.fatal = (f"Espace insuffisant sur la destination : {format_size(self.total_bytes)} "
                              f"nécessaires, {format_size(free)} disponibles.")
                return
            self.phase = "copy"
            self.total = len(jobs)
            self.done = 0
            taken: dict[str, set[str]] = {}
            for n, (src, subdir, label, photo) in enumerate(jobs, start=1):
                if self.cancelled.is_set():
                    break
                self._copy_one(src, subdir, label, taken, self._target_name(src, photo, n))
                self.done += 1
        except Exception as exc:   # erreur inattendue : signalée sans planter l'application
            self.fatal = str(exc)
        finally:
            self.finished = True

    def _target_name(self, src: str, photo: Photo, n: int) -> str:
        stem, ext = os.path.splitext(os.path.basename(src))
        if self.convert or self.max_side:
            ext = ".jpg"
        if not self.pattern:
            return stem + ext
        date = photo.date + 978307200 if photo.date is not None else None
        return mexport.format_name(self.pattern, date_unix=date, caption=photo.caption, stem=stem, counter=n) + ext

    def _convert(self, src: str, tmp: str) -> None:
        """Version JPEG (orientation appliquée, EXIF conservé si possible) ; l'original n'est que lu."""
        side = self.max_side or 100000
        img = load_pil_image(src, side, side)
        exif = None
        try:
            with Image.open(src) as orig:
                ex = orig.getexif()
                if ex:
                    ex[0x0112] = 1           # orientation déjà appliquée
                    exif = ex.tobytes()
        except Exception:
            exif = None
        with open(tmp, "xb") as fh:
            if exif:
                img.convert("RGB").save(fh, "JPEG", quality=92, exif=exif)
            else:
                img.convert("RGB").save(fh, "JPEG", quality=92)

    def _copy_one(self, src: str, subdir: str, label: str, taken: dict[str, set[str]],
                  name: Optional[str] = None) -> None:
        directory = os.path.join(self.dest, subdir) if subdir else self.dest
        tmp = None
        try:
            self._assert_target(directory)
            if not os.path.isdir(directory):
                os.makedirs(directory)
                self.created_dirs.add(directory)
            names = taken.setdefault(directory, set())
            target = unique_path(directory, safe_filename(name or os.path.basename(src), "image"), names)
            tmp = target + ".iphotor-part"
            st = os.stat(src)
            if self.convert or self.max_side:
                if self.cancelled.is_set():
                    raise InterruptedError
                self._convert(src, tmp)
                self.bytes_done += st.st_size
            else:
                with open(src, "rb") as fsrc, open(tmp, "xb") as fdst:
                    while True:
                        if self.cancelled.is_set():
                            raise InterruptedError
                        chunk = fsrc.read(1 << 20)
                        if not chunk:
                            break
                        fdst.write(chunk)
                        self.bytes_done += len(chunk)
            try:
                os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
            except OSError:
                pass
            if os.path.lexists(target):            # apparu entre-temps : jamais d'écrasement
                target = unique_path(directory, os.path.basename(target), names)
            os.rename(tmp, target)
            tmp = None
            self.copied += 1
        except InterruptedError:
            pass
        except OSError as exc:
            self.failed.append(f"{label} : {exc.strerror or exc}")
        except Exception as exc:          # conversion impossible (format illisible…)
            self.failed.append(f"{label} : conversion impossible ({exc})")
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# Interface graphique
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Design system : palettes, typographie, icônes vectorielles et styles ttk
# ---------------------------------------------------------------------------
# Toutes les couleurs de l'interface passent par COLORS (palette courante, modifiée
# en place lors d'un changement de thème). Les icônes et les éléments arrondis
# (boutons, champs, cases à cocher, barres de défilement) sont dessinés localement
# avec Pillow : aucune ressource externe, aucun accès réseau.

# V3 : les palettes viennent du Photo Library Studio Design System (iphotorlib/design.py). Les noms
# de rôles 2.x sont conservés ; COLORS reste la palette courante, modifiée en place.
PALETTES = {name: dict(pal) for name, pal in ds.PALETTES.items()}
THEMES = ds.THEMES
COLORS: dict[str, str] = dict(PALETTES[ds.DEFAULT_THEME])

# Polices système courantes sous Debian, par ordre de préférence.
FONT_FAMILIES = ds.FONT_FAMILIES

# Espacements (px) : une seule échelle pour toute l'interface.
# V3 : mises à l'échelle HiDPI par setup_fonts (px()), avant la construction de l'interface.
SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL = (ds.SPACE[k] for k in ("xs", "s", "m", "l", "xl"))


def _rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def _rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    return (*_rgb(color), alpha)


def mix(c1: str, c2: str, t: float) -> str:
    """Mélange deux couleurs (t = 0 : c1, t = 1 : c2)."""
    a, b = _rgb(c1), _rgb(c2)
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rounded_image(w: int, h: int, r: float, fill: Optional[str], border: Optional[str] = None,
                  bw: float = 1.0, bg: Optional[str] = None, fill_alpha: int = 255,
                  shadow: Optional[tuple[str, int, float]] = None, inset: int = 0):
    """Rectangle arrondi anticrénelé (image PIL). bg : couleur de fond opaque, sinon transparent.
    shadow = (couleur, opacité 0-255, flou en px) ; inset : marge réservée à l'ombre."""
    ss = 4
    W, H = w * ss, h * ss
    base = Image.new("RGBA", (W, H), _rgba(bg) if bg else (0, 0, 0, 0))
    box = [inset * ss, inset * ss, W - inset * ss - 1, H - inset * ss - 1]
    if shadow is not None:
        from PIL import ImageFilter
        col, alpha, blur = shadow
        sh = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sh).rounded_rectangle([box[0], box[1] + ss, box[2], box[3] + ss], r * ss, fill=alpha)
        sh = sh.filter(ImageFilter.GaussianBlur(blur * ss))
        layer = Image.new("RGBA", (W, H), _rgba(col))
        layer.putalpha(sh)
        base = Image.alpha_composite(base, layer)
    shape = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(shape)
    if fill:
        d.rounded_rectangle(box, r * ss, fill=_rgba(fill, fill_alpha))
    if border:
        d.rounded_rectangle(box, r * ss, outline=_rgba(border), width=max(1, round(bw * ss)))
    base = Image.alpha_composite(base, shape)
    return base.resize((w, h), Image.LANCZOS)


class _Pen:
    """Dessin d'icônes « au trait » sur une grille 24 × 24, suréchantillonné (anticrénelage)."""

    SS = 4

    def __init__(self, size: int, color: str, stroke: float = 2.0):
        self.size = size
        self.k = size * self.SS / 24.0
        self.img = Image.new("RGBA", (size * self.SS, size * self.SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.c = _rgba(color)
        self.w = max(2, round(stroke * self.k))

    def p(self, x: float, y: float) -> tuple[float, float]:
        return x * self.k, y * self.k

    def line(self, *pts, closed: bool = False, erase: bool = False, width: Optional[float] = None) -> None:
        col = (0, 0, 0, 0) if erase else self.c
        w = self.w if width is None else max(2, round(width * self.k))
        xy = [self.p(*q) for q in pts]
        if closed:
            xy.append(xy[0])
        self.d.line(xy, fill=col, width=w, joint="curve")
        r = w / 2
        for x, y in xy:
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=col)

    def rrect(self, x0, y0, x1, y1, r, fill: bool = False, erase: bool = False) -> None:
        col = (0, 0, 0, 0) if erase else self.c
        box = [*self.p(x0, y0), *self.p(x1, y1)]
        if fill:
            self.d.rounded_rectangle(box, r * self.k, fill=col)
        else:
            self.d.rounded_rectangle(box, r * self.k, outline=col, width=self.w)

    def circle(self, cx, cy, r, fill: bool = False, erase: bool = False) -> None:
        col = (0, 0, 0, 0) if erase else self.c
        box = [*self.p(cx - r, cy - r), *self.p(cx + r, cy + r)]
        if fill:
            self.d.ellipse(box, fill=col)
        else:
            self.d.ellipse(box, outline=col, width=self.w)

    def poly(self, pts, erase: bool = False) -> None:
        self.d.polygon([self.p(*q) for q in pts], fill=(0, 0, 0, 0) if erase else self.c)

    def arc(self, cx, cy, r, start, end) -> None:
        box = [*self.p(cx - r, cy - r), *self.p(cx + r, cy + r)]
        self.d.arc(box, start, end, fill=self.c, width=self.w)

    def image(self):
        return self.img.resize((self.size, self.size), Image.LANCZOS)


def _heart_points(cx=12.0, cy=12.6, s=0.56, n=64):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s, cy - y * s - 1.2))
    return pts


def _star_points(cx=12.0, cy=12.4, ro=9.5, ri=4.0):
    return [(cx + (ro if i % 2 == 0 else ri) * math.sin(math.pi * i / 5),
             cy - (ro if i % 2 == 0 else ri) * math.cos(math.pi * i / 5)) for i in range(10)]


def draw_icon(name: str, size: int, color: str):
    """Renvoie l'icône `name` (image PIL RGBA) dans la couleur demandée."""
    pen = _Pen(size, color, stroke=2.0 if size <= 18 else 1.8)
    P = pen
    if name == "photos":
        P.rrect(3, 3, 21, 21, 3.5)
        P.circle(9, 9, 2)
        P.line((21, 15.5), (16, 10.5), (5, 21))
    elif name == "album":
        P.rrect(7, 7, 21, 20, 2.5)
        P.line((4, 16.5), (4, 6), (5.5, 4.5), (16.5, 4.5))
        P.line((7.5, 18.5), (12, 14), (14.5, 16.5), (17, 14), (20.5, 17.5))
    elif name == "smart":
        P.rrect(3, 4, 21, 20, 3)
        P.poly(_star_points(12, 12.2, 5.6, 2.0))
    elif name == "event":
        P.rrect(3, 5, 21, 21, 3)
        P.line((3.5, 10), (20.5, 10))
        P.line((8, 3), (8, 6.5))
        P.line((16, 3), (16, 6.5))
        P.circle(8.5, 15, 1.4, fill=True)
    elif name == "folder":
        P.line((3, 6.5), (3, 18), (4.5, 19.5), (19.5, 19.5), (21, 18), (21, 10), (19.5, 8.5),
               (12.5, 8.5), (10.5, 5), (4.5, 5), closed=True)
    elif name == "folder_open":
        P.line((3, 18.5), (3, 6.5), (4.5, 5), (10, 5), (12, 8), (18, 8), (19.5, 9.5), (19.5, 11))
        P.line((3, 18.5), (6, 11.5), (22, 11.5), (19, 19.5), (4.5, 19.5), closed=True)
    elif name == "folder_arrow":
        P.line((3, 6.5), (3, 18), (4.5, 19.5), (19.5, 19.5), (21, 18), (21, 10), (19.5, 8.5),
               (12.5, 8.5), (10.5, 5), (4.5, 5), closed=True)
        P.line((8.5, 14), (15, 14))
        P.line((12.5, 11.5), (15, 14), (12.5, 16.5))
    elif name in ("heart", "heart_fill"):
        pts = _heart_points()
        if name == "heart_fill":
            P.poly(pts)
            P.line(*pts, closed=True)
        else:
            P.line(*pts, closed=True)
    elif name == "tag":
        P.line((3, 4.5), (4.5, 3), (11.5, 3), (21, 12.5), (21, 13.5), (13.5, 21), (12.5, 21), (3, 11.5),
               closed=True)
        P.circle(8, 8, 1.6, fill=True)
    elif name == "hash":
        P.line((9.5, 4), (7.5, 20))
        P.line((16.5, 4), (14.5, 20))
        P.line((4.5, 9), (19.5, 9))
        P.line((4, 15), (19, 15))
    elif name == "search":
        P.circle(10.5, 10.5, 6.5)
        P.line((15.5, 15.5), (20.5, 20.5))
    elif name == "close":
        P.line((6.5, 6.5), (17.5, 17.5))
        P.line((17.5, 6.5), (6.5, 17.5))
    elif name == "chev_left":
        P.line((15, 5), (8, 12), (15, 19))
    elif name == "chev_right":
        P.line((9, 5), (16, 12), (9, 19))
    elif name == "chev_down":
        P.line((6, 9), (12, 15), (18, 9))
    elif name == "info":
        P.circle(12, 12, 9)
        P.line((12, 11), (12, 16.5))
        P.circle(12, 7.6, 1.4, fill=True)
    elif name == "copy":
        P.rrect(8, 8, 21, 21, 2.5)
        P.line((4.5, 16), (3, 14.5), (3, 4.5), (4.5, 3), (14.5, 3), (16, 4.5))
    elif name == "file":
        P.line((6.5, 3), (14, 3), (19, 8), (19, 19.5), (17.5, 21), (6.5, 21), (5, 19.5), (5, 4.5), closed=True)
        P.line((14, 3.5), (14, 8), (18.5, 8))
        P.line((8.5, 13), (15.5, 13))
        P.line((8.5, 17), (13, 17))
    elif name == "external":
        P.line((14, 3), (21, 3), (21, 10))
        P.line((21, 3), (11.5, 12.5))
        P.line((18, 14), (18, 19.5), (16.5, 21), (4.5, 21), (3, 19.5), (3, 7.5), (4.5, 6), (10, 6))
    elif name == "video":
        P.circle(12, 12, 9)
        P.poly([(10, 8.2), (16.2, 12), (10, 15.8)])
    elif name == "play":
        P.poly([(7, 4.5), (19.5, 12), (7, 19.5)])
        P.line((7, 4.5), (19.5, 12), (7, 19.5), closed=True, width=1.5)
    elif name == "warning":
        P.line((12, 3.5), (21.5, 20), (2.5, 20), closed=True)
        P.line((12, 9.5), (12, 13.8))
        P.circle(12, 16.9, 1.3, fill=True)
    elif name == "image_off":
        P.rrect(3, 3, 21, 21, 3.5)
        P.circle(9, 9, 2)
        P.line((21, 15.5), (16, 10.5), (5, 21))
        P.line((2, 2), (22, 22), erase=True, width=5)
        P.line((3, 3), (21, 21))
    elif name == "library":
        P.rrect(3, 3, 10.5, 10.5, 2)
        P.rrect(13.5, 3, 21, 10.5, 2)
        P.rrect(3, 13.5, 10.5, 21, 2)
        P.rrect(13.5, 13.5, 21, 21, 2)
    elif name == "sun":
        P.circle(12, 12, 4.2)
        for i in range(8):
            a = math.pi * i / 4
            P.line((12 + 7.2 * math.cos(a), 12 + 7.2 * math.sin(a)), (12 + 9.6 * math.cos(a), 12 + 9.6 * math.sin(a)))
    elif name == "moon":
        P.circle(12, 12, 8.5, fill=True)
        P.circle(16.5, 7.5, 6.8, fill=True, erase=True)
        inner = _Pen(size, color)
        inner.circle(12, 12, 8.5 - 2.0 * 1.0, fill=True)
        inner.circle(16.5, 7.5, 6.8 + 2.0 * 1.0, fill=True, erase=True)
        cut = inner.img.getchannel("A")
        alpha = P.img.getchannel("A")
        from PIL import ImageChops
        P.img.putalpha(ImageChops.subtract(alpha, cut))
    elif name == "lock":
        P.rrect(5, 11, 19, 21, 2.5)
        P.arc(12, 7.5, 4, 180, 360)
        P.line((8, 7.5), (8, 11))
        P.line((16, 7.5), (16, 11))
    elif name == "star_fill":
        P.poly(_star_points())
    elif name == "check":
        P.line((5, 12.5), (10, 17.5), (19, 7))
    elif name == "dot":
        P.circle(12, 12, 3.5, fill=True)
    elif name == "refresh":
        P.arc(12, 12, 8, 210, 520 - 360 + 360)
        P.line((20, 4.5), (20, 9.5), (15, 9.5))
    elif name == "pin":           # carte
        P.line((12, 21.5), (6.6, 13.8), (5.5, 10.2), (6.2, 6.8), (8.6, 4), (12, 2.8), (15.4, 4), (17.8, 6.8),
               (18.5, 10.2), (17.4, 13.8), closed=True)
        P.circle(12, 9.8, 2.6)
    elif name == "chart":         # statistiques
        P.line((3.5, 3.5), (3.5, 20.5), (20.5, 20.5))
        P.rrect(7, 12, 10, 17.5, 1)
        P.rrect(12, 7, 15, 17.5, 1)
        P.rrect(17, 10, 20, 17.5, 1)
    elif name == "duplicate":     # doublons
        P.rrect(8, 8, 21, 21, 2.5)
        P.line((16, 4.5), (16, 4), (14.5, 3), (4.5, 3), (3, 4.5), (3, 14.5), (4.5, 16), (5, 16))
        P.line((11.5, 14.5), (17.5, 14.5))
        P.line((14.5, 11.5), (14.5, 17.5))
    elif name == "compare":       # comparaison côte à côte
        P.rrect(3, 4, 10.5, 20, 2)
        P.rrect(13.5, 4, 21, 20, 2)
        P.line((12, 2), (12, 22))
    elif name == "export":        # exporter
        P.line((8, 8.5), (5, 8.5), (3.5, 10), (3.5, 19.5), (5, 21), (19, 21), (20.5, 19.5), (20.5, 10), (19, 8.5),
               (16, 8.5))
        P.line((12, 15), (12, 2.5))
        P.line((8, 6.5), (12, 2.5), (16, 6.5))
    elif name == "scan":          # analyser les métadonnées
        P.line((3, 8), (3, 4.5), (4.5, 3), (8, 3))
        P.line((16, 3), (19.5, 3), (21, 4.5), (21, 8))
        P.line((21, 16), (21, 19.5), (19.5, 21), (16, 21))
        P.line((8, 21), (4.5, 21), (3, 19.5), (3, 16))
        P.circle(12, 12, 4)
        P.circle(12, 12, 1.2, fill=True)
    elif name == "basket":        # panier d'export
        P.line((2.5, 4), (5.5, 4), (8, 16), (18.5, 16), (21, 7.5), (6.4, 7.5))
        P.circle(9.5, 19.6, 1.5, fill=True)
        P.circle(17, 19.6, 1.5, fill=True)
    elif name == "person":        # personnes / informations Apple
        P.circle(12, 8, 4)
        P.line((4, 21), (4.6, 17.6), (7, 14.8), (12, 13.6), (17, 14.8), (19.4, 17.6), (20, 21))
    elif name == "album_add":     # nouvel album virtuel
        P.line((14, 4.5), (4.5, 4.5), (3, 6), (3, 19.5), (4.5, 21), (18.5, 21), (20, 19.5), (20, 13))
        P.line((6.5, 17.5), (9.5, 14), (12, 16.5), (14, 14.5), (16.5, 17.5))
        P.line((18.5, 2.5), (18.5, 9.5))
        P.line((15, 6), (22, 6))
    elif name == "home":          # page d'accueil (2.5)
        P.line((3, 11.5), (12, 3.5), (21, 11.5))
        P.line((5.5, 9.5), (5.5, 20.5), (18.5, 20.5), (18.5, 9.5))
        P.line((10, 20.5), (10, 15), (14, 15), (14, 20.5))
    elif name == "shield":        # confidentialité
        P.line((12, 2.8), (19.5, 5.6), (19.5, 11), (18.2, 15.4), (15.4, 18.8), (12, 21.2), (8.6, 18.8), (5.8, 15.4),
               (4.5, 11), (4.5, 5.6), closed=True)
        P.line((8.6, 12), (11, 14.4), (15.6, 9.6))
    elif name == "monitor":       # plateforme
        P.rrect(2.5, 4, 21.5, 16.5, 2)
        P.line((12, 16.5), (12, 20))
        P.line((8, 20.5), (16, 20.5))
    elif name == "cloud_off":     # local, sans nuage
        P.line((7, 18.5), (4.8, 17.8), (3.3, 16), (3, 13.6), (4, 11.6), (6, 10.4), (6.6, 7.6), (8.6, 5.4),
               (11.6, 4.6), (14.6, 5.4), (16.6, 7.6), (17.4, 9.8), (19.6, 10.6), (21, 12.6), (21, 15.2), (19.8, 17.4),
               (17.6, 18.5), closed=True)
        P.line((2, 2), (22, 22), erase=True, width=5)
        P.line((3, 3), (21, 21))
    elif name == "gear":          # V3 : réglages
        P.circle(12, 12, 3.2)
        for i in range(8):
            a = math.pi * i / 4
            P.line((12 + 6.2 * math.cos(a), 12 + 6.2 * math.sin(a)), (12 + 9.4 * math.cos(a), 12 + 9.4 * math.sin(a)))
        P.circle(12, 12, 6.6)
    elif name == "more":          # V3 : autres commandes (⋯)
        for x in (5.5, 12, 18.5):
            P.circle(x, 12, 1.9, fill=True)
    elif name == "sidebar":       # V3 : replier / déplier le panneau latéral
        P.rrect(3, 4, 21, 20, 2.5)
        P.line((9, 4), (9, 20))
    elif name == "route":         # V3 : itinéraire
        P.circle(5.5, 18.5, 2.2)
        P.circle(18.5, 5.5, 2.2)
        P.line((7.5, 17.5), (12, 15.5), (11, 10), (16.5, 7))
    else:  # icône inconnue : carré discret
        P.rrect(5, 5, 19, 19, 3)
    return pen.image()


def draw_logo(size: int, accent: str):
    """Logo d'iphotor : carré arrondi bleu, photo stylisée."""
    ss = 4
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    top, bottom = _rgb(mix(accent, "#7FB2FF", 0.35)), _rgb(mix(accent, "#1E3F7A", 0.25))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / S
        gd.line([(0, y), (S, y)], fill=tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], S * 0.24, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    k = S / 24
    d.ellipse([8.6 * k - 2.2 * k, 8.4 * k - 2.2 * k, 8.6 * k + 2.2 * k, 8.4 * k + 2.2 * k], fill=(255, 214, 102, 255))
    d.polygon([(3.5 * k, 19 * k), (9.5 * k, 12.5 * k), (13 * k, 16 * k), (15.8 * k, 13.2 * k), (20.5 * k, 19 * k)],
              fill=(255, 255, 255, 240))
    return img.resize((size, size), Image.LANCZOS)


class Icons:
    """Icônes de l'interface (PhotoImage), regénérées en place lors d'un changement de thème."""

    def __init__(self, master):
        self.master = master
        self._cache: dict[tuple[str, int, str], object] = {}

    def get(self, name: str, size: int = 16, role: str = "secondary"):
        key = (name, size, role)
        img = self._cache.get(key)
        if img is None:
            img = ImageTk.PhotoImage(self._render(*key), master=self.master)
            self._cache[key] = img
        return img

    @staticmethod
    def _render(name: str, size: int, role: str):
        size = px(size)              # V3 : tailles logiques, mises à l'échelle de l'écran (HiDPI)
        if name == "logo":
            return draw_logo(size, COLORS["accent_fill"])
        color = "#FFFFFF" if role == "white" else COLORS.get(role, role if role.startswith("#") else COLORS["secondary"])
        return draw_icon(name, size, color)

    def refresh(self) -> None:
        for key, img in self._cache.items():
            img.paste(self._render(*key))


class Theme:
    """Styles ttk de l'application (clam personnalisé + éléments arrondis dessinés par Pillow)."""

    def __init__(self, root, fonts: dict):
        self.root = root
        self.fonts = fonts
        self.style = ttk.Style(root)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self._images: dict[str, object] = {}
        self._created = False

    # -- images des éléments ---------------------------------------------------
    def _img(self, key: str, pil) -> object:
        img = self._images.get(key)
        if img is None:
            img = ImageTk.PhotoImage(pil, master=self.root)
            self._images[key] = img
        else:
            img.paste(pil)
        return img

    def _element_images(self) -> None:
        c = COLORS
        R = 7
        n = 2 * R + 6
        btn = lambda fill, border, bg="panel": rounded_image(n, n, R, c[fill], c[border] if border else None, 1, bg=c[bg])
        self._img("btn", btn("button", "button_border"))
        self._img("btn_hover", btn("button_hover", "button_border"))
        self._img("btn_pressed", btn("button_pressed", "button_border"))
        self._img("btn_disabled", btn("panel", "separator"))
        self._img("btn_focus", rounded_image(n, n, R, c["button"], c["accent"], 1.6, bg=c["panel"]))
        self._img("acc", btn("accent_fill", None))
        self._img("acc_hover", btn("accent_hover", None))
        self._img("acc_pressed", btn("accent_pressed", None))
        self._img("acc_disabled", rounded_image(n, n, R, mix(c["accent_fill"], c["panel"], 0.55), None, bg=c["panel"]))
        self._img("acc_focus", rounded_image(n, n, R, c["accent_fill"], mix(c["accent_fill"], c["text"], 0.45), 1.6,
                                             bg=c["panel"]))
        self._img("ghost", rounded_image(n, n, R, c["panel"], None, bg=c["panel"]))
        self._img("ghost_hover", btn("ghost_hover", None))
        self._img("ghost_pressed", btn("ghost_pressed", None))
        self._img("ghost_focus", rounded_image(n, n, R, c["panel"], c["accent"], 1.4, bg=c["panel"]))
        # V3 (étape 5) : boutons de la visionneuse, toujours sombres (ds.VIEWER), sur la barre et sur le panneau
        V = ds.VIEWER
        for surf in ("bar", "panel"):
            b = V[surf]
            self._img(f"v{surf}", rounded_image(n, n, R, b, None, bg=b))
            self._img(f"v{surf}_hover", rounded_image(n, n, R, V["hover"] if surf == "bar" else V["pressed"], None, bg=b))
            self._img(f"v{surf}_pressed", rounded_image(n, n, R, V["pressed"], None, bg=b))
            self._img(f"v{surf}_focus", rounded_image(n, n, R, b, V["accent"], 1.4, bg=b))
            self._img(f"v{surf}_on", rounded_image(n, n, R, V["chip_bg"], None, bg=b))
        self._img("vbtn", rounded_image(n, n, R, V["surface"], None, bg=V["panel"]))
        self._img("vbtn_hover", rounded_image(n, n, R, V["pressed"], None, bg=V["panel"]))
        self._img("vbtn_focus", rounded_image(n, n, R, V["surface"], V["accent"], 1.4, bg=V["panel"]))
        # Sélecteur de mode (contrôle segmenté)
        self._img("track", rounded_image(n, n, R + 1, c["field"], c["separator"], 1, bg=c["panel"]))
        self._img("seg", rounded_image(n, n, R - 1, c["field"], None, bg=c["field"]))
        self._img("seg_hover", rounded_image(n, n, R - 1, mix(c["field"], c["text"], 0.06), None, bg=c["field"]))
        self._img("seg_sel", rounded_image(n, n, R - 1, c["panel"], c["button_border"], 1, bg=c["field"]))
        # V3 : barre d'accent de la rubrique active du panneau latéral
        rh = px(30)
        self._img("mark_off", Image.new("RGBA", (px(3), rh), (0, 0, 0, 0)))
        mark = Image.new("RGBA", (px(3), rh), (0, 0, 0, 0))
        ImageDraw.Draw(mark).rectangle([0, px(5), px(3) - 1, rh - px(5) - 1], fill=c["accent"])
        self._img("mark_on", mark)
        # Champ de recherche
        self._img("field", rounded_image(n, n, R + 1, c["field"], c["field_border"], 1, bg=c["panel"]))
        self._img("field_focus", rounded_image(n, n, R + 1, c["panel"], c["accent"], 1.6, bg=c["panel"]))
        # Cases à cocher et boutons radio (16 px)
        s = 18
        box = lambda fill, border: rounded_image(s, s, 4.5, c[fill], c[border] if border else None, 1.2,
                                                 bg=c["panel"], inset=1)
        chk = box("accent_fill", None)
        chk.alpha_composite(draw_icon("check", s, "#FFFFFF"))
        def margin(im):   # espace entre la case et son libellé
            out = Image.new("RGBA", (s + 7, s), _rgba(c["panel"]))
            out.alpha_composite(im.convert("RGBA"))
            return out
        self._img("chk_off", margin(box("button", "button_border")))
        self._img("chk_hover", margin(box("button", "accent")))
        self._img("chk_on", margin(chk))
        self._img("chk_dis", margin(box("panel", "separator")))
        rad = lambda fill, border, bw=1.2: rounded_image(s, s, 8, c[fill], c[border] if border else None, bw,
                                                         bg=c["panel"], inset=1)
        on = rad("accent_fill", None)
        dot = rounded_image(s, s, 3, "#FFFFFF", None, inset=6)
        on.alpha_composite(dot)
        self._img("rad_off", margin(rad("button", "button_border")))
        self._img("rad_hover", margin(rad("button", "accent")))
        self._img("rad_on", margin(on))
        self._img("rad_dis", margin(rad("panel", "separator")))
        # Indicateurs de l'arborescence (transparents)
        self._img("tree_closed", draw_icon("chev_right", px(14), c["faint"]))
        self._img("tree_open", draw_icon("chev_down", px(14), c["muted"]))
        self._img("tree_leaf", Image.new("RGBA", (px(14), px(14)), (0, 0, 0, 0)))
        # Barres de défilement fines
        for surf in ("panel", "bg"):
            for st, col in (("", "scroll_thumb"), ("_hover", "scroll_thumb_hover")):
                self._img(f"thumb_{surf}{st}", rounded_image(12, 24, 3.5, c[col], None, bg=c[surf] if surf != "bg"
                                                             else c["bg"], inset=3))
            self._img(f"trough_{surf}", Image.new("RGB", (12, 12), _rgb(c[surf])))
            for st, col in (("", "scroll_thumb"), ("_hover", "scroll_thumb_hover")):   # V3 (A15) : horizontale
                self._img(f"hthumb_{surf}{st}", rounded_image(24, 12, 3.5, c[col], None, bg=c[surf], inset=3))
        # Barre de progression
        for surf in ("panel", "bg"):
            self._img(f"ptrough_{surf}", rounded_image(16, 8, 4, mix(c[surf], c["text"], 0.1), None, bg=c[surf]))
            self._img(f"pbar_{surf}", rounded_image(16, 8, 4, c["accent_fill"], None, bg=c[surf]))

    def _create_elements(self) -> None:
        st = self.style
        I = self._images
        ce = st.element_create
        ce("Iph.Button.bg", "image", I["btn"], ("disabled", I["btn_disabled"]), ("pressed", I["btn_pressed"]),
           ("active", I["btn_hover"]), ("focus", I["btn_focus"]), border=8, padding=3, sticky="nsew")
        ce("Iph.Accent.bg", "image", I["acc"], ("disabled", I["acc_disabled"]), ("pressed", I["acc_pressed"]),
           ("active", I["acc_hover"]), ("focus", I["acc_focus"]), border=8, padding=3, sticky="nsew")
        ce("Iph.Ghost.bg", "image", I["ghost"], ("pressed", I["ghost_pressed"]), ("active", I["ghost_hover"]),
           ("focus", I["ghost_focus"]), border=8, padding=3, sticky="nsew")
        ce("Iph.Track.bg", "image", I["track"], border=9, padding=0, sticky="nsew")
        ce("Iph.Sidebar.mark", "image", I["mark_off"], ("selected", I["mark_on"]), sticky="ns")
        ce("Iph.Seg.bg", "image", I["seg"], ("selected", I["seg_sel"]), ("active", I["seg_hover"]),
           border=8, padding=3, sticky="nsew")
        ce("Iph.Field.bg", "image", I["field"], border=9, padding=0, sticky="nsew")
        ce("Iph.FieldFocus.bg", "image", I["field_focus"], border=9, padding=0, sticky="nsew")
        ce("Iph.Check.indicator", "image", I["chk_off"], ("disabled", I["chk_dis"]), ("selected", I["chk_on"]),
           ("active", I["chk_hover"]), sticky="")
        ce("Iph.Radio.indicator", "image", I["rad_off"], ("disabled", I["rad_dis"]), ("selected", I["rad_on"]),
           ("active", I["rad_hover"]), sticky="")
        ce("Iph.Treeitem.indicator", "image", I["tree_closed"], ("user1", "!user2", I["tree_open"]),
           ("user2", I["tree_leaf"]), sticky="", padding=(0, 0, 4, 0))
        for surf in ("panel", "bg"):
            ce(f"Iph.{surf}.thumb", "image", I[f"thumb_{surf}"], ("active", I[f"thumb_{surf}_hover"]),
               ("pressed", I[f"thumb_{surf}_hover"]), border=(0, 8), sticky="nsew")
            ce(f"Iph.{surf}.trough", "image", I[f"trough_{surf}"], border=0, sticky="nsew")
            ce(f"Iph.{surf}.hthumb", "image", I[f"hthumb_{surf}"], ("active", I[f"hthumb_{surf}_hover"]),
               ("pressed", I[f"hthumb_{surf}_hover"]), border=(8, 0), sticky="nsew")
            ce(f"Iph.{surf}.ptrough", "image", I[f"ptrough_{surf}"], border=4, sticky="nsew")
            ce(f"Iph.{surf}.pbar", "image", I[f"pbar_{surf}"], border=4, sticky="nsew")

        for surf in ("bar", "panel"):          # V3 (étape 5) : visionneuse
            ce(f"Iph.V{surf}.bg", "image", I[f"v{surf}"], ("pressed", I[f"v{surf}_pressed"]),
               ("selected", I[f"v{surf}_on"]), ("active", I[f"v{surf}_hover"]), ("focus", I[f"v{surf}_focus"]),
               border=8, padding=3, sticky="nsew")
        ce("Iph.Vbtn.bg", "image", I["vbtn"], ("pressed", I["vpanel_pressed"]), ("active", I["vbtn_hover"]),
           ("focus", I["vbtn_focus"]), border=8, padding=3, sticky="nsew")

        def btn_layout(element):
            return [(element, {"sticky": "nsew", "children": [
                ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})]})]

        st.layout("ViewerIcon.TButton", btn_layout("Iph.Vbar.bg"))
        st.layout("VPanelIcon.TButton", btn_layout("Iph.Vpanel.bg"))
        st.layout("VPanel.TButton", btn_layout("Iph.Vbtn.bg"))

        st.layout("TButton", btn_layout("Iph.Button.bg"))
        st.layout("Accent.TButton", btn_layout("Iph.Accent.bg"))
        st.layout("Ghost.TButton", btn_layout("Iph.Ghost.bg"))
        st.layout("Icon.TButton", btn_layout("Iph.Ghost.bg"))
        st.layout("Tool.TButton", btn_layout("Iph.Ghost.bg"))
        st.layout("ToolIcon.TButton", btn_layout("Iph.Ghost.bg"))
        st.layout("AccentIcon.TButton", btn_layout("Iph.Accent.bg"))
        st.layout("Segment.TFrame", [("Iph.Track.bg", {"sticky": "nsew"})])
        st.layout("Sidebar.Treeview.Row", [("Iph.Sidebar.mark", {"side": "left", "sticky": "ns"}),
                                           ("Treeitem.row", {"sticky": "nsew"})])
        st.layout("Search.TFrame", [("Iph.Field.bg", {"sticky": "nsew"})])
        st.layout("SearchFocus.TFrame", [("Iph.FieldFocus.bg", {"sticky": "nsew"})])
        st.layout("Segment.Toolbutton", [("Iph.Seg.bg", {"sticky": "nsew", "children": [
            ("Toolbutton.padding", {"sticky": "nsew", "children": [("Toolbutton.label", {"sticky": "nsew"})]})]})])
        st.layout("Search.TEntry", [("Entry.field", {"sticky": "nsew", "border": "1", "children": [
            ("Entry.padding", {"sticky": "nsew", "children": [("Entry.textarea", {"sticky": "nsew"})]})]})])
        st.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Iph.Check.indicator", {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})])
        st.layout("TRadiobutton", [("Radiobutton.padding", {"sticky": "nswe", "children": [
            ("Iph.Radio.indicator", {"side": "left", "sticky": ""}),
            ("Radiobutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Radiobutton.label", {"sticky": "nswe"})]})]})])
        st.layout("Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [
            ("Iph.Treeitem.indicator", {"side": "left", "sticky": ""}),
            ("Treeitem.image", {"side": "left", "sticky": ""}),
            ("Treeitem.text", {"sticky": "nswe"})]})])
        for surf, name in (("panel", "Vertical.TScrollbar"), ("bg", "Grid.Vertical.TScrollbar")):
            st.layout(name, [(f"Iph.{surf}.trough", {"sticky": "ns", "children": [
                (f"Iph.{surf}.thumb", {"expand": "1", "sticky": "nswe"})]})])
        for surf, name in (("panel", "Horizontal.TScrollbar"), ("bg", "Grid.Horizontal.TScrollbar")):   # V3 (A15)
            st.layout(name, [(f"Iph.{surf}.trough", {"sticky": "ew", "children": [
                (f"Iph.{surf}.hthumb", {"expand": "1", "sticky": "nswe"})]})])
        for surf, name in (("panel", "Horizontal.TProgressbar"), ("bg", "Grid.Horizontal.TProgressbar")):
            st.layout(name, [(f"Iph.{surf}.ptrough", {"sticky": "nswe", "children": [
                (f"Iph.{surf}.pbar", {"side": "left", "sticky": "ns"})]})])

    # -- application ---------------------------------------------------------------
    def apply(self) -> None:
        """(Ré)applique la palette COLORS courante à tous les styles."""
        self._element_images()
        if not self._created:
            self._create_elements()
            self._created = True
        c, f = COLORS, self.fonts
        st = self.style
        st.configure(".", background=c["panel"], foreground=c["text"], fieldbackground=c["field"],
                     bordercolor=c["button_border"], lightcolor=c["panel"], darkcolor=c["panel"],
                     troughcolor=c["field"], selectbackground=c["accent_soft"], selectforeground=c["text"],
                     insertcolor=c["text"], focuscolor=c["accent"], font=f["base"])
        st.map(".", foreground=[("disabled", c["faint"])])
        for name, bg in (("TFrame", "panel"), ("Panel.TFrame", "panel"), ("Bg.TFrame", "bg"),
                         ("Footer.TFrame", "footer"), ("Header.TFrame", "header"), ("Field.TFrame", "field"),
                         ("Toolbar.TFrame", "panel")):
            st.configure(name, background=c[bg])
        labels = {
            "TLabel": ("panel", "text", "base"), "Panel.TLabel": ("panel", "text", "base"),
            "Muted.TLabel": ("panel", "muted", "base"), "Small.TLabel": ("panel", "muted", "small"),
            "Favorite.TLabel": ("panel", "favorite", "base"), "Title.TLabel": ("panel", "text", "title"),
            "Brand.TLabel": ("panel", "text", "brand"), "Section.TLabel": ("panel", "muted", "caption"),
            "Heading.TLabel": ("header", "text", "h1"), "Subheading.TLabel": ("header", "muted", "base"),
            "HeaderMuted.TLabel": ("header", "muted", "small"), "Header.TLabel": ("header", "text", "base"),
            "Status.TLabel": ("footer", "muted", "small"), "StatusIcon.TLabel": ("footer", "muted", "small"),
            "Footer.TLabel": ("footer", "muted", "small"), "Field.TLabel": ("field", "muted", "base"),
            "Error.TLabel": ("panel", "missing", "base"), "Strong.TLabel": ("panel", "text", "bold"),
            "Chip.TLabel": ("accent_soft", "accent_soft_text", "small"),
            "FavChip.TLabel": ("panel", "favorite", "bold"),
            # V3 : indicateur de source (barre supérieure) et barre d'état
            "Source.TLabel": ("panel", "secondary", "small"), "StatusStrong.TLabel": ("footer", "text", "small"),
            "StatusWarn.TLabel": ("footer", "warning", "small"),
        }
        for name, (bg, fg, font) in labels.items():
            st.configure(name, background=c[bg], foreground=c[fg], font=f[font])
        # V3 (étape 5) : visionneuse sombre dans les deux thèmes
        V = ds.VIEWER
        for name, bg in (("Viewer.TFrame", "bar"), ("VPanel.TFrame", "panel")):
            st.configure(name, background=V[bg])
        for name, (bg, fg, font) in {
                "Viewer.TLabel": ("bar", "text", "base"), "ViewerMuted.TLabel": ("bar", "muted", "base"),
                "ViewerSmall.TLabel": ("bar", "muted", "small"), "ViewerTitle.TLabel": ("bar", "text", "title"),
                "ViewerStrong.TLabel": ("bar", "text", "bold"), "ViewerFav.TLabel": ("bar", "favorite", "bold"),
                "ViewerChip.TLabel": ("chip_bg", "chip_text", "small"), "ViewerWarn.TLabel": ("bar", "warning", "small"),
                "VPanel.TLabel": ("panel", "text", "base"), "VPanelMuted.TLabel": ("panel", "muted", "small"),
                "VPanelHead.TLabel": ("panel", "muted", "caption"), "VPanelTitle.TLabel": ("panel", "text", "bold"),
                "VPanelWarn.TLabel": ("panel", "warning", "small")}.items():
            st.configure(name, background=V[bg], foreground=V[fg], font=f[font])
        st.configure("ViewerChip.TLabel", padding=(px(8), px(2)))
        for name in ("ViewerIcon.TButton", "VPanelIcon.TButton"):
            st.configure(name, foreground=V["text"], padding=(px(6), px(5)), width=0, relief="flat", borderwidth=0,
                         font=f["base"], anchor="center")
            st.map(name, foreground=[("disabled", V["faint"])])
        st.configure("VPanel.TButton", foreground=V["text"], padding=(px(12), px(4)), width=0, relief="flat",
                     borderwidth=0, font=f["base"], anchor="center")
        st.configure("Chip.TLabel", padding=(px(8), px(2)))
        for name in ("TButton", "Accent.TButton", "Ghost.TButton", "Icon.TButton"):
            st.configure(name, font=f["base"], anchor="center", relief="flat", borderwidth=0)
        st.configure("TButton", foreground=c["text"], padding=(px(12), px(3)))
        st.configure("Accent.TButton", foreground=c["on_accent"], padding=(px(14), px(3)), font=f["bold"])
        st.map("Accent.TButton", foreground=[("disabled", mix(c["on_accent"], c["panel"], 0.25))])
        st.configure("AccentIcon.TButton", padding=(px(8), px(3)), width=0)
        st.configure("TButton", width=-9)
        st.configure("Accent.TButton", width=-9)
        st.configure("Ghost.TButton", foreground=c["text"], padding=(px(8), px(4)), width=0)
        st.configure("Icon.TButton", foreground=c["text"], padding=(px(5), px(4)), width=0)
        st.map("TButton", foreground=[("disabled", c["faint"])])
        st.map("Ghost.TButton", foreground=[("disabled", c["faint"])])
        st.map("Icon.TButton", foreground=[("disabled", c["faint"])])
        st.configure("Tool.TButton", font=f["small"], foreground=c["secondary"], padding=(px(7), px(3), px(7), px(2)), width=0,
                     relief="flat", borderwidth=0, anchor="center")
        st.configure("ToolIcon.TButton", font=f["base"], foreground=c["text"], padding=(px(7), px(5)), width=0,
                     relief="flat", borderwidth=0)
        st.map("Tool.TButton", foreground=[("disabled", c["faint"]), ("active", c["text"])])
        st.map("ToolIcon.TButton", foreground=[("disabled", c["faint"])])
        st.configure("Segment.TFrame", padding=px(3))
        st.configure("Segment.Toolbutton", foreground=c["muted"], padding=(px(10), px(2)), font=f["base"], anchor="center",
                     width=0)
        st.map("Segment.Toolbutton", foreground=[("selected", c["text"]), ("active", c["text"])],
               font=[("selected", f["bold"])])
        st.configure("Search.TFrame", padding=(px(8), px(1), px(3), px(1)))
        st.configure("SearchFocus.TFrame", padding=(px(8), px(1), px(3), px(1)))
        st.configure("Search.TEntry", fieldbackground=c["field"], foreground=c["text"], padding=(px(4), px(4)),
                     insertcolor=c["text"], insertwidth=1, bordercolor=c["field"], lightcolor=c["field"],
                     darkcolor=c["field"])
        st.map("Search.TEntry", fieldbackground=[("focus", c["panel"])], bordercolor=[("focus", c["panel"])],
               lightcolor=[("focus", c["panel"])], darkcolor=[("focus", c["panel"])])
        st.configure("SearchIcon.TLabel", background=c["field"], foreground=c["muted"])
        st.configure("SearchIconFocus.TLabel", background=c["panel"], foreground=c["muted"])
        st.configure("SearchClear.TButton", padding=(px(4), px(3)))
        st.layout("SearchClear.TButton", [("Button.padding", {"sticky": "nsew", "children": [
            ("Button.label", {"sticky": "nsew"})]})])
        st.configure("SearchClear.TButton", background=c["field"])
        st.map("SearchClear.TButton", background=[("active", c["ghost_hover"])])
        st.configure("SearchClearFocus.TButton", padding=(px(4), px(3)), background=c["panel"])
        for name, bg in (("SearchScope.TButton", "field"), ("SearchScopeFocus.TButton", "panel")):   # V3
            st.configure(name, padding=(px(6), px(2)), background=bg and c[bg], foreground=c["secondary"],
                         font=f["small"])
            st.layout(name, st.layout("SearchClear.TButton"))
            st.map(name, background=[("active", c["ghost_hover"])], foreground=[("active", c["text"])])
        st.layout("SearchClearFocus.TButton", st.layout("SearchClear.TButton"))
        st.map("SearchClearFocus.TButton", background=[("active", c["ghost_hover"])])
        st.configure("TEntry", fieldbackground=c["panel"], foreground=c["text"], padding=(px(8), px(5)),
                     bordercolor=c["field_border"], lightcolor=c["field_border"], darkcolor=c["field_border"])
        st.map("TEntry", bordercolor=[("focus", c["accent"])], lightcolor=[("focus", c["accent"])],
               darkcolor=[("focus", c["accent"])])
        st.configure("TCombobox", fieldbackground=c["button"], background=c["button"], foreground=c["text"],
                     bordercolor=c["button_border"], lightcolor=c["button"], darkcolor=c["button"],
                     arrowcolor=c["muted"], arrowsize=12, padding=(px(8), px(4)))
        st.map("TCombobox", fieldbackground=[("readonly", c["button"])], foreground=[("readonly", c["text"])],
               background=[("active", c["button_hover"]), ("readonly", c["button"])],
               bordercolor=[("focus", c["accent"])], selectbackground=[("readonly", c["button"])],
               selectforeground=[("readonly", c["text"])], arrowcolor=[("active", c["text"])])
        self.root.option_add("*TCombobox*Listbox.background", c["panel"])
        self.root.option_add("*TCombobox*Listbox.foreground", c["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", c["accent_soft"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", c["accent_soft_text"])
        self.root.option_add("*TCombobox*Listbox.font", f["base"])
        self.root.option_add("*TCombobox*Listbox.borderWidth", 0)
        for name in ("TCheckbutton", "TRadiobutton"):
            st.configure(name, background=c["panel"], foreground=c["text"], padding=(px(0), px(3)), font=f["base"])
            st.map(name, background=[("active", c["panel"])], foreground=[("disabled", c["faint"])])
        st.configure("Treeview", background=c["panel"], fieldbackground=c["panel"], foreground=c["text"],
                     rowheight=px(28), borderwidth=0, relief="flat", font=f["base"], indent=px(16))
        st.map("Treeview", background=[("selected", c["accent_soft"])],
               foreground=[("selected", c["accent_soft_text"])])
        st.configure("Treeview.Heading", background=c["footer"], foreground=c["muted"], relief="flat",
                     borderwidth=0, font=f["small_bold"], padding=(px(8), px(5)))
        st.map("Treeview.Heading", background=[("active", c["button_hover"])])
        st.configure("Sidebar.Treeview", background=c["panel"], fieldbackground=c["panel"], rowheight=px(30),
                     indent=px(14), padding=(px(6), px(4)))
        st.configure("Item.Treeview", rowheight=px(26))
        st.layout("Sidebar.Treeview", [("Treeview.field", {"sticky": "nswe", "border": "0", "children": [
            ("Treeview.padding", {"sticky": "nswe", "children": [("Treeview.treearea", {"sticky": "nswe"})]})]})])
        st.configure("TSeparator", background=c["separator"], lightcolor=c["separator"],
                     darkcolor=c["separator"], bordercolor=c["separator"])
        st.configure("Vertical.TScrollbar", width=12, arrowsize=0)
        st.configure("Grid.Vertical.TScrollbar", width=12, arrowsize=0)
        st.configure("Horizontal.TScrollbar", width=12, arrowsize=0)
        st.configure("Grid.Horizontal.TScrollbar", width=12, arrowsize=0)
        st.configure("Horizontal.TProgressbar", thickness=8)
        st.configure("Thumb.Horizontal.TScale", background=c["accent_fill"], troughcolor=c["separator"],
                     bordercolor=c["footer"], lightcolor=c["accent_fill"], darkcolor=c["accent_fill"])
        st.map("Thumb.Horizontal.TScale", background=[("active", c["accent_hover"])])
        st.configure("Grid.Horizontal.TProgressbar", thickness=8)
        st.configure("TPanedwindow", background=c["separator"])
        # Menus Tk (barre de menus, menus contextuels)
        for opt, val in (("background", c["panel"]), ("foreground", c["text"]),
                         ("activeBackground", c["accent_soft"]), ("activeForeground", c["accent_soft_text"]),
                         ("disabledForeground", c["faint"]), ("selectColor", c["accent"]),
                         ("relief", "flat"), ("activeBorderWidth", 0), ("borderWidth", 1), ("font", f["base"])):
            self.root.option_add(f"*Menu.{opt}", val)
        # Boîtes de dialogue standard de Tk (messages, choix de dossier)
        self.root.option_add("*Dialog.msg.font", f["base"])
        self.root.option_add("*Dialog.dtl.font", f["base"])
        self.root.option_add("*Background", c["panel"])
        self.root.option_add("*Foreground", c["text"])
        self.root.option_add("*selectBackground", c["accent_soft"])
        self.root.option_add("*selectForeground", c["accent_soft_text"])
        self.root.option_add("*highlightColor", c["accent"])
        self.root.option_add("*highlightBackground", c["panel"])
        self.root.option_add("*Listbox.background", c["panel"])
        self.root.option_add("*Entry.background", c["panel"])
        self.root.option_add("*Text.background", c["panel"])


def pick_font_family(root) -> str:
    try:
        available = {f.lower(): f for f in tkfont.families(root)}
    except tk.TclError:
        available = {}
    for fam in FONT_FAMILIES:
        if fam.lower() in available:
            return available[fam.lower()]
    return tkfont.nametofont("TkDefaultFont").cget("family")


def maximize_window(win) -> None:
    """Agrandit la fenêtre à tout l'écran (barre des tâches et barre du bureau conservées)."""
    try:
        if osutil.IS_WINDOWS:
            win.state("zoomed")
        else:
            win.attributes("-zoomed", True)
    except tk.TclError:
        pass


UI_SCALE = 1.0      # 2.8 : rapport entre la taille réelle du texte et celle prévue (2 sur un écran HiDPI)


def _xft_dpi() -> Optional[float]:
    """Résolution du texte déclarée par le bureau (ressource X « Xft.dpi »), ou None."""
    if osutil.IS_WINDOWS or not shutil.which("xrdb"):
        return None
    try:
        out = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        key, _sep, value = line.partition(":")
        if key.strip().lower() == "xft.dpi":
            try:
                return float(value.strip())
            except ValueError:
                return None
    return None


def measure_ui_scale(root, family: str) -> float:
    """Facteur d'agrandissement du texte appliqué par le système (Xft.dpi, réglage Windows…).

    Les dimensions de l'interface (fenêtres, marges, largeur de l'accueil) sont prévues pour un texte de
    10 points à 96 ppp. Quand le bureau agrandit le texte (écran HiDPI), elles doivent suivre.
    Ordre : variable d'environnement IPHOTOR_SCALE (réglage manuel), ressource Xft.dpi (le bureau agrandit
    alors toutes les polices, y compris celles données en pixels), puis hauteur de ligne réelle d'une police
    de 10 points comparée à celle attendue (environ 1,36 fois la taille en pixels).
    """
    env = os.environ.get("IPHOTOR_SCALE", "").replace(",", ".").strip()
    if env:
        try:
            return min(4.0, max(0.5, float(env)))
        except ValueError:
            pass
    dpi = _xft_dpi()
    if dpi:
        ratio = dpi / 96.0
    else:
        try:
            line = tkfont.Font(root=root, family=family, size=10).metrics("linespace")
            expected = 10 * float(root.tk.call("tk", "scaling")) * 1.36
            ratio = line / max(1.0, expected)
        except (tk.TclError, ValueError):
            return 1.0
    return min(3.0, max(1.0, round(ratio * 4) / 4))


def px(value: float) -> int:
    """Dimension en pixels à l'échelle de l'affichage (voir UI_SCALE)."""
    return int(round(value * UI_SCALE))


def fit_window(win, width: int, height: int, min_w: int = 0, min_h: int = 0) -> None:
    """Taille d'une fenêtre secondaire, à l'échelle de l'affichage et limitée à l'écran."""
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    w, h = min(px(width), int(sw * 0.94)), min(px(height), int(sh * 0.9))
    win.geometry(f"{w}x{h}")
    if min_w and min_h:
        win.minsize(min(px(min_w), w), min(px(min_h), h))
    win.after_idle(lambda: grow_to_content(win, w, h))


def grow_to_content(win, w: int = 0, h: int = 0) -> None:
    """Agrandit une fenêtre jusqu'à la place que demande son contenu (2.8.2), sans dépasser l'écran.

    Une fois la fenêtre construite, Tk connaît la taille naturelle de chaque élément (boutons, champs,
    textes) : `winfo_reqwidth/reqheight` donnent l'espace nécessaire pour tout afficher. La fenêtre prend
    le plus grand de cette taille et de celle prévue, puis elle est recentrée sur l'écran.
    """
    try:
        if not win.winfo_exists():
            return
        win.update_idletasks()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        cur_w, cur_h = max(w, win.winfo_width()), max(h, win.winfo_height())
        new_w = min(max(cur_w, win.winfo_reqwidth()), int(sw * 0.94))
        new_h = min(max(cur_h, win.winfo_reqheight()), int(sh * 0.9))
        if (new_w, new_h) != (cur_w, cur_h):
            win.geometry(f"{new_w}x{new_h}+{max(0, (sw - new_w) // 2)}+{max(0, (sh - new_h) // 2)}")
    except tk.TclError:
        pass


class StudioWindow:
    """V4 : gabarit commun des fenêtres secondaires Photo Library Studio.

    - en-tête : icône, titre, sous-titre qui se replie selon la largeur réelle, zone d'actions à droite
      (créée AVANT le texte : un libellé long ne peut plus couper les commandes, cf. A16) ;
    - corps (`body`), sur le fond de l'application ;
    - pied facultatif (`footer()`) : aide à gauche, actions à droite, l'action principale la plus à droite ;
    - taille mémorisée par fenêtre (`Settings.window_sizes`, en pixels logiques : la même fenêtre garde sa
      taille apparente sur un écran d'une autre échelle) ; Échap ferme.

    Les actions s'ajoutent de la droite vers la gauche : la première ajoutée est la plus à droite.
    """

    def __init__(self, app: "MainWindow", key: str, title: str, heading: str, icon: str,
                 size: tuple = (900, 600), minsize: tuple = (0, 0), subtitle: str = "", parent=None):
        self.app, self.key = app, key
        self.win = tk.Toplevel(parent or app.root)
        self.win.title(f"{title} — iphotor")
        self.win.configure(bg=COLORS["panel"])
        st = getattr(app, "settings", None)
        w, h = (getattr(st, "window_sizes", {}) or {}).get(key, size)
        fit_window(self.win, max(w, minsize[0]), max(h, minsize[1]), *minsize)
        self.head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L))
        self.head.pack(fill="x")
        self.icon_label = ttk.Label(self.head, image=app.icons.get(icon, 28, "accent"), style="Panel.TLabel")
        self.icon_label.pack(side="left", padx=(0, SPACE_M), anchor="n")
        self.actions = ttk.Frame(self.head, style="Panel.TFrame")
        self.actions.pack(side="right", anchor="center")
        txt = ttk.Frame(self.head, style="Panel.TFrame")
        txt.pack(side="left", fill="x", expand=True)
        self.title_label = ttk.Label(txt, text=heading, style="Title.TLabel")
        self.title_label.pack(anchor="w")
        self.sub = ttk.Label(txt, text=subtitle, style="Muted.TLabel", justify="left", wraplength=px(700))
        self.sub.pack(anchor="w", fill="x")
        txt.bind("<Configure>", lambda e: self.sub.configure(wraplength=max(px(200), e.width - px(4))))
        self.sep = ttk.Separator(self.win, orient="horizontal")
        self.sep.pack(fill="x")
        self._foot = None
        self.body = ttk.Frame(self.win, style="Bg.TFrame")
        self.body.pack(fill="both", expand=True)
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.bind("<Destroy>", self._remember, add="+")

    # -- en-tête ------------------------------------------------------------------------------
    def set_subtitle(self, text: str) -> None:
        self.sub.configure(text=text)

    def action(self, text: str, command: Callable, icon: Optional[str] = None, primary: bool = False,
               tip: str = "", parent=None):
        """Bouton d'action (en-tête par défaut, ou `parent`), ajouté à gauche des précédents."""
        img = ""
        if icon:
            img = self.app.icons.get(icon, 16, "white") if primary else self.app.icons.get(icon, 16)
        b = ttk.Button(parent or self.actions, text=text, command=command,
                       style="Accent.TButton" if primary else "TButton", image=img,
                       compound="left" if icon else "none")
        b.pack(side="right", padx=(SPACE_S, 0))
        b.tip = Tooltip(b, tip) if tip else None
        return b

    def label(self, text: str, parent=None, style: str = "Muted.TLabel"):
        """Libellé dans la zone d'actions (« Portée », « Trier par »…), à gauche des précédents."""
        lab = ttk.Label(parent or self.actions, text=text, style=style)
        lab.pack(side="right", padx=(SPACE_L, SPACE_S))
        return lab

    def place(self, widget, padx=(SPACE_S, 0)) -> None:
        """Range un élément construit par l'appelant (parent : `actions`), à gauche des précédents."""
        widget.pack(side="right", padx=padx)

    # -- pied ---------------------------------------------------------------------------------
    def footer(self, hint: str = "", close: bool = True):
        """Pied de fenêtre (créé une fois) : aide à gauche, actions à droite, Fermer le plus à droite."""
        if self._foot is None:
            self._foot = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
            self._foot.pack(side="bottom", fill="x", before=self.body)
            ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x", before=self.body)
            self.foot_actions = ttk.Frame(self._foot, style="Footer.TFrame")
            self.foot_actions.pack(side="right")
            self.hint = ttk.Label(self._foot, text=hint, style="Footer.TLabel", justify="left")
            self.hint.pack(side="left", fill="x", expand=True)
            self._foot.bind("<Configure>", lambda e: self.hint.configure(
                wraplength=max(px(200), e.width - self.foot_actions.winfo_width() - px(40))))
            if close:
                self.action("Fermer", self.close, parent=self.foot_actions)
        elif hint:
            self.hint.configure(text=hint)
        return self._foot

    def foot_action(self, text: str, command: Callable, icon: Optional[str] = None, primary: bool = False,
                    tip: str = ""):
        self.footer()
        return self.action(text, command, icon, primary, tip, parent=self.foot_actions)

    # -- fermeture ----------------------------------------------------------------------------
    def _remember(self, event) -> None:
        if event.widget is not self.win:
            return
        try:
            w, h = self.win.winfo_width(), self.win.winfo_height()
            st = self.app.settings
            if w > 50 and h > 50 and isinstance(getattr(st, "window_sizes", None), dict):
                st.window_sizes[self.key] = (round(w / UI_SCALE), round(h / UI_SCALE))
                st.save()
        except (tk.TclError, AttributeError):
            pass

    def close(self) -> None:
        try:
            self.win.destroy()
        except tk.TclError:
            pass


def widen_window(win, min_w: int) -> None:
    """Élargit une fenêtre dimensionnée par son contenu à au moins `min_w` (mis à l'échelle)."""
    try:
        win.update_idletasks()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        w = min(max(win.winfo_reqwidth(), px(min_w)), int(sw * 0.94))
        h = min(win.winfo_reqheight(), int(sh * 0.9))
        win.geometry(f"{w}x{h}")
    except tk.TclError:
        pass


def apply_ui_scale(root) -> None:
    """Met les dialogues standard de Tk (messages, choix de dossier) à l'échelle de l'affichage (2.8.1).

    Le facteur `tk scaling` (pixels par point) ne change pas la taille du texte quand le bureau l'agrandit
    lui-même (Xft.dpi), mais il agrandit les dimensions exprimées en pouces ou en points des dialogues de Tk,
    dont la largeur des messages (3 pouces). La largeur des messages est en outre portée à 560 points.
    """
    if UI_SCALE <= 1.0:
        return
    try:
        current = float(root.tk.call("tk", "scaling"))
        root.tk.call("tk", "scaling", max(current, UI_SCALE * 96 / 72))
    except (tk.TclError, ValueError):
        pass
    for opt in ("*Dialog.msg.wrapLength", "*Dialog.dtl.wrapLength"):
        root.option_add(opt, px(560), "userDefault")


def setup_fonts(root) -> dict:
    """Polices de l'application : une seule famille système, hiérarchie par taille et graisse."""
    global UI_SCALE, SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL
    fam = pick_font_family(root)
    UI_SCALE = measure_ui_scale(root, fam)
    apply_ui_scale(root)
    # V3 : l'échelle d'espacement suit l'écran (les marges restaient en pixels bruts en HiDPI)
    SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL = (px(ds.SPACE[k]) for k in ("xs", "s", "m", "l", "xl"))
    for name, size, weight in ds.TK_NAMED_FONTS:
        try:
            tkfont.nametofont(name).configure(family=fam, size=size, weight=weight)
        except tk.TclError:
            pass
    base = tkfont.nametofont("TkDefaultFont")
    mk = lambda size, weight="normal": tkfont.Font(root=root, family=fam, size=size, weight=weight)
    fonts = {"family": fam, "base": base}
    for key, (size, weight) in ds.TYPE_SCALE.items():      # V3 : échelle typographique du design system
        fonts[key] = mk(size, weight)
    return fonts


class ThemedMessagebox:
    """V3 (étape 6) : boîtes de message aux couleurs du thème, à la place de tkinter.messagebox.

    Même interface (showinfo, showwarning, showerror, askyesno, askokcancel, askyesnocancel), mêmes textes,
    mêmes valeurs de retour, et modale comme l'originale. La fenêtre est nommée « …messagebox… », enfant de la
    racine, avec des boutons ok / yes / no / cancel enfants directs : comme une tk_messageBox, si bien que ce qui
    reconnaît et valide celles-ci (bancs d'essai) fonctionne de la même façon. Sans fenêtre Tk, ou si le thème
    ne peut pas être dessiné, la boîte d'origine est utilisée.
    """

    LABELS = {"ok": "OK", "yes": "Oui", "no": "Non", "cancel": "Annuler"}
    KINDS = {"info": ("info", "accent"), "warning": ("warning", "warning"), "error": ("warning", "missing"),
             "question": ("info", "accent")}

    def __init__(self, native):
        self.native = native
        self._n = 0

    def __getattr__(self, name):            # constantes et fonctions non reprises : celles de tkinter
        return getattr(self.native, name)

    def showinfo(self, title=None, message=None, **options):
        return self._ask("showinfo", "info", title, message, ("ok",), options)

    def showwarning(self, title=None, message=None, **options):
        return self._ask("showwarning", "warning", title, message, ("ok",), options)

    def showerror(self, title=None, message=None, **options):
        return self._ask("showerror", "error", title, message, ("ok",), options)

    def askyesno(self, title=None, message=None, **options):
        return self._ask("askyesno", "question", title, message, ("yes", "no"), options) == "yes"

    def askokcancel(self, title=None, message=None, **options):
        return self._ask("askokcancel", "question", title, message, ("ok", "cancel"), options) == "ok"

    def askyesnocancel(self, title=None, message=None, **options):
        r = self._ask("askyesnocancel", "question", title, message, ("yes", "no", "cancel"), options)
        return None if r == "cancel" else r == "yes"

    def _ask(self, fname, kind, title, message, buttons, options):
        root = getattr(tk, "_default_root", None)
        if root is None or ImageTk is None:
            r = getattr(self.native, fname)(title, message, **options)
            return {True: buttons[0], False: buttons[1] if len(buttons) > 1 else "ok", None: "cancel"}.get(r, r)
        try:
            return self._dialog(root, kind, title or "", str(message or ""), buttons, options)
        except tk.TclError:
            r = getattr(self.native, fname)(title, message, **options)
            return {True: buttons[0], False: buttons[1] if len(buttons) > 1 else "ok", None: "cancel"}.get(r, r)

    def _dialog(self, root, kind, title, message, buttons, options) -> str:
        c = COLORS
        default = options.get("default") if options.get("default") in buttons else buttons[0]
        cancel = "cancel" if "cancel" in buttons else ("no" if "no" in buttons else "ok")
        parent = options.get("parent")
        try:
            owner = parent.winfo_toplevel() if parent is not None else root
        except tk.TclError:
            owner = root
        self._n += 1
        win = tk.Toplevel(root, name=f"iphotor_messagebox{self._n}")
        win.withdraw()
        win.title(title)
        win.configure(bg=c["panel"])
        win.resizable(False, False)
        try:
            if owner.winfo_viewable():
                win.transient(owner)
        except tk.TclError:
            pass
        result = [cancel]
        try:
            prev = root.grab_current()      # une fenêtre modale déjà ouverte le redevient ensuite
        except (tk.TclError, KeyError):
            prev = None

        def finish(key):
            result[0] = key
            try:
                win.grab_release()
            except tk.TclError:
                pass
            win.destroy()
            if prev is not None:
                try:
                    if prev.winfo_exists():
                        prev.grab_set()
                except tk.TclError:
                    pass

        foot = ttk.Frame(win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        tk.Frame(win, height=1, bg=c["separator"]).pack(side="bottom", fill="x")
        body = ttk.Frame(win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_L))
        body.pack(side="top", fill="both", expand=True)
        icon, role = self.KINDS.get(kind, self.KINDS["info"])
        size = px(40)
        chip = rounded_image(size, size, size * 0.3, mix(c["panel"], c[role], 0.2), None, bg=c["panel"])
        s = int(size * 0.55)
        chip.alpha_composite(draw_icon(icon, s, c[role]), ((size - s) // 2, (size - s) // 2))
        win._img = ImageTk.PhotoImage(chip, master=win)
        ttk.Label(body, image=win._img, style="Panel.TLabel").pack(side="left", anchor="n", padx=(0, SPACE_L))
        text = ttk.Frame(body, style="Panel.TFrame")
        text.pack(side="left", fill="both", expand=True)
        if title:
            ttk.Label(text, text=title, style="Strong.TLabel", wraplength=px(440), justify="left").pack(anchor="w")
        ttk.Label(text, text=message, style="Panel.TLabel", wraplength=px(440), justify="left").pack(
            anchor="w", pady=(SPACE_XS if title else 0, 0))
        widgets = {}
        for key in reversed(buttons):      # enfants directs de la fenêtre (nom = réponse), rangés dans le pied
            b = ttk.Button(win, name=key, text=self.LABELS[key], command=lambda k=key: finish(k),
                           style="Accent.TButton" if key == default else "TButton")
            b.pack(in_=foot, side="right", padx=(SPACE_S, 0))
            widgets[key] = b
        win.protocol("WM_DELETE_WINDOW", lambda: finish(cancel))
        win.bind("<Escape>", lambda e: finish(cancel))
        win.bind("<Return>", lambda e: e.widget.invoke() if isinstance(e.widget, ttk.Button) else finish(default))
        for key in ("Left", "Right"):
            win.bind(f"<{key}>", lambda e, d=(-1 if key == "Left" else 1): self._move_focus(win, buttons, d))
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        try:
            if owner.winfo_viewable():
                x = owner.winfo_rootx() + (owner.winfo_width() - w) // 2
                y = owner.winfo_rooty() + max(0, (owner.winfo_height() - h) // 3)
            else:
                x, y = (win.winfo_screenwidth() - w) // 2, (win.winfo_screenheight() - h) // 3
        except tk.TclError:
            x, y = 100, 100
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        win.deiconify()
        win.lift()
        widgets[default].focus_set()

        tries = [0]

        def grab():                         # la fenêtre doit être affichée pour être modale
            if not win.winfo_exists():
                return
            try:
                win.grab_set()
            except tk.TclError:
                tries[0] += 1
                if tries[0] < 40:
                    win.after(50, grab)
        win.after(10, grab)
        win.wait_window()
        return result[0]

    @staticmethod
    def _move_focus(win, buttons, d) -> None:
        names = [str(win) + "." + k for k in buttons]
        cur = str(win.focus_get() or "")
        i = names.index(cur) if cur in names else 0
        win.nametowidget(names[(i + d) % len(names)]).focus_set()   # ← / → : bouton voisin


if tk is not None:          # V3 (étape 6) : toutes les boîtes de message d'iphotor passent par le thème
    messagebox = ThemedMessagebox(messagebox)


class Tooltip:
    """Info-bulle discrète (utile pour les boutons réduits à leur icône)."""

    def __init__(self, widget, text: str, delay: int = 600):
        self.widget, self.text, self.delay = widget, text, delay
        self._job = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None) -> None:
        self._hide()
        self._job = self.widget.after(self.delay, self._show)

    def _show(self) -> None:
        if not self.text or not self.widget.winfo_viewable():
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        tip.configure(bg=COLORS["border"])            # V3 : bulle sur surface, liseré
        tk.Label(tip, text=self.text, bg=COLORS["surface"], fg=COLORS["text"], padx=px(8), pady=px(4),
                 font=tkfont.nametofont("TkTooltipFont")).pack(padx=1, pady=1)
        tip.update_idletasks()
        tip.geometry(f"+{x - tip.winfo_width() // 2}+{y}")
        self._tip = tip

    def _hide(self, _e=None) -> None:
        if self._job:
            self.widget.after_cancel(self._job)
            self._job = None
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


class PhotoViewer:
    """Fenêtre de visualisation d'une photo, avec navigation."""

    # (action, libellé, icône, info-bulle avec raccourci)
    ACTIONS = (
        ("fav", "Favori", "heart", "Ajouter aux favoris / retirer (F)"),
        ("tags", "Tags", "tag", "Tags de la photo (T)"),
        ("note", "Note", "file", "Note personnelle (N)"),
        ("exif", "Infos", "info", "Panneau d'informations : appareil, réglages, lieu (I)"),
        ("map", "Carte", "pin", "Photos proches sur la carte (M)"),
        ("copy", "Copier", "copy", "Copier l'image dans le presse-papiers (Ctrl+C)"),
        ("path", "Chemin", "file", "Copier le chemin du fichier (Ctrl+Maj+C)"),
        ("to", "Copier vers…", "folder_arrow", "Copier vers un dossier (Ctrl+S)"),
        ("open", "Ouvrir", "external", "Ouvrir avec l'application par défaut"),
    )
    # V3 (étape 5) : ajoutées à la barre de la visionneuse
    EXTRA_ACTIONS = (
        ("slideshow", "Diaporama", "play", "Diaporama à partir de cette photo"),
        ("rotate", "Rotation", "refresh", "Tourner l'affichage d'un quart de tour (R) — le fichier n'est pas modifié"),
    )

    def __init__(self, app: "MainWindow"):
        self.app = app
        icons = app.icons
        self.win = tk.Toplevel(app.root)
        self.win.title("Visualisation — iphotor")
        self.win.configure(bg=COLORS["panel"])
        sw, sh = app.root.winfo_screenwidth(), app.root.winfo_screenheight()
        self.max_w, self.max_h = min(sw, 3000), min(sh, 2000)
        self.win.geometry(f"{int(sw * 0.75)}x{int(sh * 0.8)}")
        self.win.minsize(min(px(560), sw // 2), min(px(420), sh // 2))
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        self.ids: list[int] = []
        self.index = 0
        self.photo: Optional[Photo] = None
        self.pil = None
        self.tkimg = None
        self.request_no = 0
        self.results: "queue.Queue[tuple]" = queue.Queue()
        self._resize_job = None
        self._details = ""
        self._compact: Optional[bool] = None
        self.zoom = 0.0            # 0 : ajusté à la fenêtre ; sinon facteur (1.0 = 100 %)
        self.center = (0.5, 0.5)   # centre de la vue, en coordonnées relatives
        self._drag = None
        self.full_size: Optional[tuple] = None     # dimensions réelles du fichier affiché
        self._hires_for = None
        self._path = ""

        V = ds.VIEWER
        ic = lambda name, size=18, color=V["text"]: icons.get(name, size, color)
        self.win.configure(bg=V["bar"])          # V3 (étape 5) : fenêtre entièrement sombre, dans les deux thèmes

        # Informations (sous la photo)
        info = ttk.Frame(self.win, style="Viewer.TFrame", padding=(SPACE_XL, SPACE_M, SPACE_XL, SPACE_L))
        info.pack(side="bottom", fill="x")
        tk.Frame(self.win, height=1, bg=V["border"]).pack(side="bottom", fill="x")
        head = ttk.Frame(info, style="Viewer.TFrame")
        head.pack(fill="x")
        self.info_fav = ttk.Label(head, text=" Favori", image=ic("heart_fill", 14, V["favorite"]),
                                  compound="left", style="ViewerFav.TLabel")
        self.info_annot = ttk.Label(head, text="", image=ic("tag", 14, V["chip_text"]),
                                    compound="left", style="ViewerChip.TLabel")
        self.info_title = ttk.Label(head, text="", style="ViewerTitle.TLabel")
        self.info_title.pack(side="left", fill="x", expand=True, anchor="w")
        self.info_details = ttk.Label(info, text="", style="ViewerMuted.TLabel", justify="left")
        self.info_details.pack(anchor="w", pady=(SPACE_XS, 0))
        self.info_comment = ttk.Label(info, text="", style="ViewerSmall.TLabel", justify="left")
        self.info_comment.pack(anchor="w", pady=(2, 0))
        # 2.9.3 : où se trouve le fichier sur le disque, et dans quels albums est la photo
        self.info_loc = ttk.Label(info, text="", style="ViewerSmall.TLabel", justify="left", wraplength=px(1300))
        self.info_loc.pack(anchor="w", pady=(2, 0))
        self.info_note = ttk.Label(info, text="", style="Viewer.TLabel", justify="left", wraplength=px(900),
                                   image=ic("file", 14, V["accent"]), compound="left")
        # Photo introuvable : où elle se trouvait (texte sélectionnable par Chemin › copier)
        self.info_where = ttk.Label(info, text="", style="ViewerWarn.TLabel", justify="left", wraplength=px(1100),
                                    image=ic("warning", 14, V["warning"]), compound="left")

        # V3 (étape 5) : panneau d'informations escamotable, à droite (touche I)
        self.panel = ttk.Frame(self.win, style="VPanel.TFrame", width=px(310))
        self.panel.pack_propagate(False)
        self.panel_sep = tk.Frame(self.win, width=1, bg=V["border"])
        ph = ttk.Frame(self.panel, style="VPanel.TFrame", padding=(SPACE_L, SPACE_M, SPACE_S, SPACE_S))
        ph.pack(side="top", fill="x")
        ttk.Label(ph, text="INFORMATIONS", style="VPanelHead.TLabel").pack(side="left")
        b = ttk.Button(ph, image=ic("close", 14), style="VPanelIcon.TButton", takefocus=False,
                       command=lambda: self.toggle_panel(False))
        b.pack(side="right")
        Tooltip(b, "Masquer le panneau (I)")
        pf = ttk.Frame(self.panel, style="VPanel.TFrame", padding=(SPACE_L, SPACE_S, SPACE_L, SPACE_L))
        pf.pack(side="bottom", fill="x")
        self.btn_all_exif = ttk.Button(pf, text="Toutes les informations EXIF…", style="VPanel.TButton",
                                       image=ic("info", 16), compound="left",
                                       command=lambda: self.photo is not None and self.app.show_exif(self.photo, self.win))
        self.btn_all_exif.pack(side="top", fill="x")
        self.btn_panel_map = ttk.Button(pf, text="Photos proches sur la carte", style="VPanel.TButton",
                                        image=ic("pin", 16), compound="left", command=lambda: self._act("map"))
        self.panel_body = ttk.Frame(self.panel, style="VPanel.TFrame", padding=(SPACE_L, SPACE_XS, SPACE_L, 0))
        self.panel_body.pack(side="top", fill="both", expand=True)
        self.panel_body.columnconfigure(1, weight=1)
        self.panel_visible = False
        self._exif_cache: dict = {}
        self._exif_for = None

        # Image : fond sombre, la photo reste l'élément central
        self.canvas = tk.Canvas(self.win, bg=COLORS["viewer_bg"], highlightthickness=0)
        self.canvas._viewer = True
        self.canvas.pack(side="top", fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_resize)
        self.win.bind("<Configure>", self._on_win_resize, add="+")

        # V3 (étape 5) : barre supérieure discrète, posée sur la photo ; elle s'efface après 2 s d'inactivité
        bar = self.topbar = ttk.Frame(self.win, style="Viewer.TFrame", padding=(SPACE_M, SPACE_XS))
        self.btn_prev = ttk.Button(bar, image=(ic("chev_left"), "disabled", ic("chev_left", 18, V["faint"])),
                                   style="ViewerIcon.TButton", command=self.prev, takefocus=False)
        self.btn_prev.pack(side="left")
        Tooltip(self.btn_prev, "Photo précédente (←)")
        self.btn_next = ttk.Button(bar, image=(ic("chev_right"), "disabled", ic("chev_right", 18, V["faint"])),
                                   style="ViewerIcon.TButton", command=self.next, takefocus=False)
        self.btn_next.pack(side="left", padx=(2, 0))
        Tooltip(self.btn_next, "Photo suivante (→)")
        self.pos_label = ttk.Label(bar, text="", style="ViewerSmall.TLabel")
        self.pos_label.pack(side="left", padx=(SPACE_M, 0))
        self.btn_close = ttk.Button(bar, image=ic("close"), style="ViewerIcon.TButton", command=self.close,
                                    takefocus=False)
        self.btn_close.pack(side="right")
        Tooltip(self.btn_close, "Fermer la visionneuse (Échap)")
        tk.Frame(bar, width=1, height=px(22), bg=V["border"]).pack(side="right", padx=SPACE_S)
        self.action_buttons: dict[str, ttk.Button] = {}
        groups = (("exif",), ("open", "to", "path", "copy"), ("slideshow", "rotate"), ("map", "note", "tags", "fav"))
        spec = {a: (lab, icon, tip) for a, lab, icon, tip in self.ACTIONS + self.EXTRA_ACTIONS}
        for k, group in enumerate(groups):
            if k:
                tk.Frame(bar, width=1, height=px(22), bg=V["border"]).pack(side="right", padx=SPACE_S)
            for action in group:
                label, icon, tip = spec[action]
                cmd = {"open": self.open_external, "rotate": self.rotate, "slideshow": self.start_slideshow,
                       "exif": self.toggle_panel}.get(action, lambda a=action: self._act(a))
                b = ttk.Button(bar, image=ic(icon), style="ViewerIcon.TButton", command=cmd, takefocus=False)
                b.pack(side="right", padx=(2, 0))
                Tooltip(b, tip)
                self.action_buttons[action] = b
        self.btn_fav = self.action_buttons["fav"]
        self.btn_open = self.action_buttons["open"]
        self.top_title = ttk.Label(bar, text="", style="ViewerStrong.TLabel")
        self.top_title.pack(side="left", padx=(SPACE_M, 0), fill="x", expand=True)
        self._bar_shown = False
        self._bar_job = None
        self._wake_bar()
        self.win.bind("<Motion>", self._wake_bar, add="+")
        if app.settings.viewer_panel:
            self.toggle_panel(True, save=False)

        self._full = False          # plein écran (F11, ou aperçu ouvert par Espace)
        self.quick = False          # aperçu ouvert par Espace : Espace le referme
        self.rot = 0                # rotation d'affichage (quarts de tour), le fichier n'est pas modifié
        for key in ("<Left>", "<Prior>", "<BackSpace>"):
            self.win.bind(key, lambda e: self.prev())
        for key in ("<Right>", "<Next>"):
            self.win.bind(key, lambda e: self.next())
        self.win.bind("<space>", lambda e: self.close() if self.quick else self.next())
        self.win.bind("<F11>", lambda e: self.set_fullscreen(not self._full))
        self.win.bind("<KeyPress-r>", lambda e: self.rotate())
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.bind("<Home>", lambda e: self.show_index(0))
        self.win.bind("<End>", lambda e: self.show_index(len(self.ids) - 1))
        for seq, action in (("<Control-c>", "copy"), ("<Control-C>", "path"), ("<Control-s>", "to"),
                            ("<KeyPress-f>", "fav"), ("<KeyPress-t>", "tags"), ("<KeyPress-i>", "exif"),
                            ("<KeyPress-n>", "note"), ("<KeyPress-m>", "map")):
            self.win.bind(seq, lambda e, a=action: self._act(a))
        self.canvas.bind("<Button-3>", self._on_menu)
        for seq, f in (("<Button-4>", 1.25), ("<Button-5>", 0.8)):
            self.canvas.bind(seq, lambda e, f=f: self.zoom_by(f, e.x, e.y))
        self.canvas.bind("<MouseWheel>", lambda e: self.zoom_by(1.25 if e.delta > 0 else 0.8, e.x, e.y))
        self.canvas.bind("<Double-Button-1>", self._toggle_100)
        self.canvas.bind("<ButtonPress-1>", self._press, add="+")
        self.canvas.bind("<B1-Motion>", self._pan)
        for seq in ("<plus>", "<KP_Add>", "<equal>"):
            self.win.bind(seq, lambda e: self.zoom_by(1.25))
        for seq in ("<minus>", "<KP_Subtract>"):
            self.win.bind(seq, lambda e: self.zoom_by(0.8))
        self.win.bind("<KeyPress-0>", lambda e: self.zoom_fit())
        self.win.bind("<KeyPress-1>", lambda e: self.zoom_actual())
        self.canvas.tag_bind("navprev", "<Button-1>", lambda e: self.prev())
        self.canvas.tag_bind("navnext", "<Button-1>", lambda e: self.next())
        self.canvas.tag_bind("play", "<Button-1>", lambda e: self.play_video())
        for seq in ("<Return>", "<KP_Enter>"):
            self.win.bind(seq, lambda e: self.play_video() if self.photo and self.photo.is_video else None)
        for t in ("navprev", "navnext", "play"):
            self.canvas.tag_bind(t, "<Enter>", lambda e: self.canvas.configure(cursor="hand2"))
            self.canvas.tag_bind(t, "<Leave>", lambda e: self.canvas.configure(cursor=""))
        self._poll()

    def _on_win_resize(self, event) -> None:
        if event.widget is not self.win:
            return
        compact = event.width < px(760)          # V3 : boutons en icônes seules ; fenêtre étroite : sans titre
        if compact != self._compact:
            self._compact = compact
            if compact:
                self.top_title.pack_forget()
            else:
                self.top_title.pack(side="left", padx=(SPACE_M, 0), fill="x", expand=True)

    def apply_theme(self) -> None:
        # V3 : barres et panneau restent sombres (ds.VIEWER) ; seul le fond de la photo suit le thème
        self.canvas.configure(bg=COLORS["viewer_bg"])
        if self.pil is not None:
            self._render()

    # -- V3 (étape 5) : barre supérieure qui s'efface -------------------------------------
    def _wake_bar(self, _event=None) -> None:
        """Affiche la barre supérieure et relance le délai de 2 s avant qu'elle s'efface."""
        if not self._bar_shown:
            self.topbar.place(in_=self.canvas, x=0, y=0, relwidth=1.0)
            self.topbar.lift()
            self._bar_shown = True
        if self._bar_job is not None:
            self.win.after_cancel(self._bar_job)
        self._bar_job = self.win.after(2000, self._sleep_bar)

    def _sleep_bar(self) -> None:
        self._bar_job = None
        if not self.win.winfo_exists():
            return
        try:                                   # souris sur la barre : elle reste
            w = self.win.winfo_containing(*self.win.winfo_pointerxy())
        except (KeyError, tk.TclError):
            w = None
        if w is not None and (str(w) == str(self.topbar) or str(w).startswith(str(self.topbar) + ".")):
            self._bar_job = self.win.after(2000, self._sleep_bar)
            return
        self.topbar.place_forget()
        self._bar_shown = False

    # -- V3 (étape 5) : diaporama et panneau d'informations ---------------------------------
    def start_slideshow(self) -> None:
        """Diaporama des photos de la visionneuse, à partir de la photo affichée."""
        cur = self.photo
        if cur is None:
            return
        app = self.app
        if getattr(self, "detached", False) or app.view is None or app.view.kind in ("empty", "timeline"):
            photos = [q for q in (app.photos.get(i) for i in self.ids) if q is not None]
        else:
            photos = app.scope_photos("view")      # mêmes photos, même ordre que la visionneuse
        if not photos:
            return
        shown = [q for q in photos if not q.is_video] or photos     # comme SlideshowWindow
        start = next((i for i, q in enumerate(shown) if q.id == cur.id and q.image_path == cur.image_path), 0)
        self.close()
        SlideshowWindow(app, photos, start)

    def toggle_panel(self, on: Optional[bool] = None, save: bool = True) -> None:
        """Ouvre ou ferme le panneau d'informations (I) ; le choix est mémorisé."""
        on = (not self.panel_visible) if on is None else bool(on)
        if on == self.panel_visible:
            return
        self.panel_visible = on
        if on:
            self.panel.pack(side="right", fill="y", before=self.canvas)
            self.panel_sep.pack(side="right", fill="y", before=self.canvas)
            self._fill_panel()
        else:
            self.panel.pack_forget()
            self.panel_sep.pack_forget()
        self.action_buttons["exif"].state(["selected"] if on else ["!selected"])
        if save:
            self.app.settings.viewer_panel = on
            self.app.settings.save()

    def _panel_rows(self, rows: list, note: str = "", gps: bool = False) -> None:
        body = self.panel_body
        for w in body.winfo_children():
            w.destroy()
        r = 0
        for label, value in rows:
            ttk.Label(body, text=label, style="VPanelMuted.TLabel", anchor="nw").grid(
                row=r, column=0, sticky="nw", padx=(0, SPACE_M), pady=(px(5), 0))
            ttk.Label(body, text=value, style="VPanel.TLabel", justify="left", wraplength=px(185)).grid(
                row=r, column=1, sticky="nw", pady=(px(4), 0))
            r += 1
        if note:
            ttk.Label(body, text=note, style="VPanelWarn.TLabel", justify="left", wraplength=px(270)).grid(
                row=r, column=0, columnspan=2, sticky="nw", pady=(SPACE_M, 0))
        if gps and not self.btn_panel_map.winfo_ismapped():
            self.btn_panel_map.pack(side="top", fill="x", pady=(SPACE_S, 0))
        elif not gps and self.btn_panel_map.winfo_ismapped():
            self.btn_panel_map.pack_forget()

    # Champs du résumé de read_exif repris dans le panneau, dans cet ordre (libellé du panneau)
    PANEL_FIELDS = (("Appareil", "Appareil"), ("Objectif", "Objectif"), ("Focale", "Focale"),
                    ("Ouverture", "Ouverture"), ("Temps de pose", "Vitesse"), ("Sensibilité", "ISO"),
                    ("Dimensions", "Dimensions"), ("Format", "Format"))

    def _fill_panel(self) -> None:
        """Champs du panneau : ceux réellement lus (index, puis EXIF du fichier en arrière-plan)."""
        if not self.panel_visible:
            return
        p = self.photo
        if p is None:
            self._panel_rows([], "Photo introuvable dans l'index." if self.ids else "")
            return
        app = self.app
        base = [("Nom", safe_text(p.filename or p.label))]
        if p.date is not None:
            base.append(("Date", format_date(p.date)))
        path = app.source_file(p, original=True)
        token = (self.request_no, p.id, p.image_path)
        self._exif_for = token
        if not path:
            where = last_known_location(app.library, p)
            self._panel_rows(base + ([("Emplacement", where)] if where else []),
                             "Fichier introuvable sur le disque : informations EXIF indisponibles.")
            return
        cached = self._exif_cache.get(path)
        if cached is not None:
            self._show_exif_rows(base, path, *cached)
            return
        self._panel_rows(base + [("Emplacement", safe_text(path))], "Lecture des informations…")
        lib_gps = app.photo_library_gps(p.id) if (p.source != "folder" and app.mode == MODE_LIBRARY) else None
        places = lieuxlib.is_installed(PLACES_DIR)

        def work():
            data = read_exif(path)
            gps = data.get("gps") or lib_gps
            place, gaz = None, None
            if gps and places:
                gaz = getattr(app, "_gazetteer", None) or lieuxlib.Gazetteer(PLACES_DIR)
                place = gaz.nearest(gps[0], gps[1])
            return data, gps, place, gaz

        def done(result, error):
            if error is not None:
                result = ({"summary": [], "error": str(error)}, lib_gps, None, None)
            data, gps, place, gaz = result
            if gaz is not None and getattr(app, "_gazetteer", None) is None:
                app._gazetteer = gaz
            if len(self._exif_cache) > 60:
                self._exif_cache.clear()
            self._exif_cache[path] = (data, gps, place)
            if self._exif_for == token and self.win.winfo_exists() and self.panel_visible:
                self._show_exif_rows(base, path, data, gps, place)

        app._run_background(work, done)

    def _show_exif_rows(self, base: list, path: str, data: dict, gps, place) -> None:
        summary = dict(data.get("summary") or [])
        rows = list(base)
        taken = summary.get("Date de prise de vue")
        if taken:
            rows = [r for r in rows if r[0] != "Date"] + [("Prise de vue", taken)]
        rows += [(label, summary[key]) for key, label in self.PANEL_FIELDS if summary.get(key)]
        if gps:
            rows.append(("GPS", f"{gps[0]:.5f}, {gps[1]:.5f}"))
        if place:
            rows.append(("Lieu", f"{place[0]} ({place[1]}, {place[2]})"))
        rows.append(("Emplacement", safe_text(path)))
        note = data.get("error") or ("" if len(rows) > len(base) + 1 else "Aucune information EXIF dans ce fichier.")
        self._panel_rows(rows, note, gps=bool(gps))

    # -- actions sur la photo affichée ---------------------------------------------
    def _act(self, action: str) -> None:
        p = self.photo
        if p is None:
            return
        app = self.app
        {"copy": lambda: app.copy_image(p, self.win), "path": lambda: app.copy_path(p),
         "to": lambda: app.copy_photo_to(p, self.win), "fav": lambda: app.toggle_favorite(p, self.win),
         "tags": lambda: app.edit_tags(p, self.win), "exif": self.toggle_panel,    # V3 : panneau (I)
         "note": lambda: app.edit_note(p, self.win), "map": lambda: app.map_around(p, self.win)}[action]()

    def _on_menu(self, event) -> None:
        if self.photo is not None:
            self.app.photo_menu(self.photo, self.win, event.x_root, event.y_root)

    def refresh_annotations(self) -> None:
        p = self.photo
        self.info_fav.pack_forget()
        self.info_annot.pack_forget()
        if p is None:
            self.info_annot.config(text="")
            return
        fav = self.app.is_favorite(p)
        self.btn_fav.config(image=self.app.icons.get("heart_fill" if fav else "heart", 18,
                                                     ds.VIEWER["favorite"] if fav else ds.VIEWER["text"]),
                            text="Favori ✓" if fav else "Favori")
        tags = self.app.tags_of(p)
        self.info_annot.config(text=" " + "  ·  ".join(tags) if tags else "")
        note = self.app.note_of(p)
        self.info_note.config(text="  " + note if note else "")
        if note and not self.info_note.winfo_ismapped():
            self.info_note.pack(anchor="w", pady=(SPACE_XS, 0))
        elif not note and self.info_note.winfo_ismapped():
            self.info_note.pack_forget()
        if tags:
            self.info_annot.pack(side="right", padx=(SPACE_S, 0))
        if fav:
            self.info_fav.pack(side="right", padx=(SPACE_S, 0))

    # -- navigation --------------------------------------------------------
    def show(self, ids: list[int], index: int) -> None:
        self.ids = ids
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        self.show_index(index)
        self._wake_bar()

    def show_index(self, index: int) -> None:
        if not self.ids:
            return
        index = max(0, min(index, len(self.ids) - 1))
        self.index = index
        self.photo = self.app.photos.get(self.ids[index])
        self.btn_prev.state(["!disabled"] if index > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if index < len(self.ids) - 1 else ["disabled"])
        noun = "Image" if self.photo is not None and self.photo.source == "folder" else "Photo"
        self.pos_label.config(text=f"{noun} {format_count(index + 1)} sur {format_count(len(self.ids))}")
        self.top_title.config(text=safe_text(self.photo.filename or self.photo.label) if self.photo else "")
        self._update_info()
        self._load_current()
        self._fill_panel()
        if not getattr(self, "detached", False):       # visionneuse de la carte : la grille ne bouge pas
            self.app.sync_page_to_index(index)

    def prev(self) -> None:
        if self.index > 0:
            self.show_index(self.index - 1)

    def next(self) -> None:
        if self.index < len(self.ids) - 1:
            self.show_index(self.index + 1)

    def set_fullscreen(self, on: bool) -> None:
        self._full = bool(on)
        try:
            self.win.attributes("-fullscreen", self._full)
        except tk.TclError:
            self._full = False

    @staticmethod
    def _rot_op():
        return getattr(Image, "Transpose", Image).ROTATE_270      # quart de tour horaire

    def rotate(self) -> None:
        """Tourne l'affichage d'un quart de tour (R) ; le fichier n'est jamais modifié."""
        if self.pil is None:
            return
        self.rot = (self.rot + 1) % 4
        self.pil = self.pil.transpose(self._rot_op())
        if self.full_size:
            self.full_size = (self.full_size[1], self.full_size[0])
        self.zoom, self.center = 0.0, (0.5, 0.5)
        self._render()
        self.app._set_status("Rotation de l'affichage seulement (R) : le fichier n'est pas modifié.")

    def _apply_rot(self, img):
        for _k in range(self.rot):
            img = img.transpose(self._rot_op())
        return img

    def close(self) -> None:
        if self._full:
            self.set_fullscreen(False)
        self.quick = False
        self.pil = None
        self.tkimg = None
        self.canvas.delete("all")
        if self._bar_job is not None:
            self.win.after_cancel(self._bar_job)
            self._bar_job = None
        self.win.withdraw()
        if not getattr(self, "detached", False):
            self.app.viewer_closed()
        cb = getattr(self, "on_close", None)          # visionneuse de la carte : revenir sur la photo
        if cb is not None and self.photo is not None:
            cb(self.photo)

    # -- affichage -----------------------------------------------------------
    def _update_info(self) -> None:
        p = self.photo
        if p is None:
            self.info_title.config(text="Photo introuvable dans l'index")
            self.info_details.config(text="")
            self.info_comment.config(text="")
            self.info_annot.config(text="")
            return
        self.win.title(f"{p.filename or p.label} — iphotor")
        self.info_title.config(text=p.caption or p.filename)
        self.refresh_annotations()
        terms = self.app.apple_terms_text(p)
        if p.source == "folder":
            details = [f"Dossier : {p.folder or '.'}"]
            if p.date is not None:
                details.append(f"Modifiée le : {format_date(p.date)}")
            details.append(f"Taille : {format_size(p.size)}")
            self._details = "   ·   ".join(details)
            self.info_details.config(text=self._details)
            self.info_comment.config(text=f"Chemin : {safe_text(p.image_path)}")
            self.info_loc.config(text="")
            return
        details = [f"Fichier : {p.filename or '—'}"]
        if p.date is not None:
            details.append(f"Date : {format_date(p.date)}")
        if p.rating:
            details.append("Note : " + "★" * max(0, min(p.rating, 5)) + "☆" * (5 - max(0, min(p.rating, 5))))
        if p.event_name:
            details.append(f"Événement : {p.event_name}")
        if p.is_video:
            details.append("Type : vidéo")
        self._details = "   ·   ".join(details)
        self.info_details.config(text=self._details)
        comment = p.comment if p.comment and p.comment != p.caption else ""
        text = f"Commentaire : {comment}" if comment else ""
        if terms:
            text = f"{text}   ·   {terms}" if text else terms
        self.info_comment.config(text=text)
        self.info_loc.config(text=self._location_text(p))

    def _location_text(self, p: Photo) -> str:
        """Emplacement du fichier sur le disque et albums de la photo (pour retrouver l'original)."""
        lib = self.app.library
        parts = []
        try:
            path = lib.to_linux(p.original_path or p.image_path) if (p.original_path or p.image_path) else ""
        except Exception:
            path = ""
        if path:
            parts.append(f"Sur le disque : {safe_text(path)}")
        names = []
        try:
            albums = getattr(self.app, "albums", None)
            for aid in self.app.photos.albums_of(p.id):
                a = albums.get(aid) if albums is not None else None
                if a is None or a.kind not in (KIND_ALBUM, KIND_SMART):
                    continue
                chain, cur, guard = [a.name], a, 0
                while cur.parent_id and guard < 20:
                    cur = albums.get(cur.parent_id)
                    if cur is None or cur.kind != KIND_FOLDER:
                        break
                    chain.insert(0, cur.name)
                    guard += 1
                names.append(" › ".join(chain))
        except (sqlite3.Error, AttributeError):
            pass
        if names:
            shown = ", ".join(names[:6]) + (f" et {len(names) - 6} autre(s)" if len(names) > 6 else "")
            parts.append(f"Albums : {shown}")
        return "   ·   ".join(parts)

    def _message(self, text: str, color: Optional[str] = None, error: bool = False) -> None:
        self.canvas.delete("all")
        w, h = max(self.canvas.winfo_width(), 100), max(self.canvas.winfo_height(), 100)
        icon = self.app.icons.get("image_off" if error else "photos", 48, COLORS["faint"])
        self.canvas.create_image(w // 2, h // 2 - 44, image=icon)
        self.canvas.create_text(w // 2, h // 2 + 14, text=text, fill=color or COLORS["viewer_text"],
                                font=self.app.font_big, justify="center", width=w - 80, anchor="n")
        self._draw_nav(w, h)

    def _draw_nav(self, cw: int, ch: int) -> None:
        """Boutons « précédente / suivante » en surimpression, de part et d'autre de la photo."""
        if cw < 260:
            return
        for tag, x, icon, ok in (("navprev", px(36), "chev_left", self.index > 0),
                                 ("navnext", cw - px(36), "chev_right", self.index < len(self.ids) - 1)):
            if ok:
                self.canvas.create_image(x, ch // 2, image=self.app.overlay_button(icon), tags=(tag,))

    def _load_current(self) -> None:
        p = self.photo
        self.pil = None
        self.tkimg = None
        self.rot = 0
        self.zoom, self.center, self.full_size, self._hires_for = 0.0, (0.5, 0.5), None, None
        self.request_no += 1
        if p is None:
            self._message("Photo introuvable dans l'index.")
            return
        self._message("Chargement…")
        no = self.request_no
        threading.Thread(target=self._worker, args=(no, p), daemon=True).start()

    def _worker(self, no: int, p: Photo) -> None:
        lib = self.app.library
        try:
            path, origin = lib.find_display_file(p, for_thumbnail=False)
            if not path:
                if file_ext(p.image_path) in RAW_EXTS and not p.original_path and lib.is_available():
                    self.results.put((no, None, "Format RAW sans aperçu JPEG exploitable : affichage impossible.", "", None))
                    return
                why = ("Bibliothèque inaccessible : le disque externe n'est pas connecté."
                       if not lib.is_available() else "Fichier introuvable sur le disque.")
                where = last_known_location(lib, p)
                thumb = self._cached_thumbnail(p)
                if thumb is not None:
                    self.results.put((no, thumb, "", why.split(" :")[0] + " — vignette conservée par iphotor",
                                      None, where))
                else:
                    self.results.put((no, None, why + "\nAucune vignette n'a été conservée pour cette photo.",
                                      "", None, where))
                return
            img = load_pil_image(path, self.max_w, self.max_h)
            note = ""
            if p.is_video:
                note = "Vidéo — cliquez sur ▶ ou appuyez sur Entrée pour la lire"
            elif origin == "thumb":
                note = "Original indisponible : affichage de la miniature"
            elif file_ext(path) in RAW_TIFF_EXTS:
                note = "Aperçu JPEG intégré au fichier RAW"
            elif "resources/media/version/" in path:
                note = "Version retouchée (rendu enregistré par Photos)"
            elif "resources/media/master/" in path:
                note = "Rendu JPEG du fichier RAW (enregistré par Photos)"
            elif origin == "image" and "/Previews/" in path:
                note = "Version développée (Previews)"
            self._path = path
            self.results.put((no, img, "", note, image_size(path)))
        except Exception as exc:
            detail = "format d'image non reconnu" if "cannot identify image file" in str(exc) else str(exc)
            self.results.put((no, None, f"Impossible d'ouvrir cette image (fichier illisible ou corrompu).\n{detail}", "", None))

    def _cached_thumbnail(self, p: Photo):
        """Vignette du cache d'iphotor (la plus grande disponible), agrandie pour la visionneuse."""
        cache = self.app.cache
        if not hasattr(cache, "thumb_cache_path"):
            return None
        base = cache.thumb_cache_path(p)
        for path in (base[:-4] + "_400.jpg", base):
            try:
                if os.path.isfile(path):
                    img = load_pil_image(path, 4000, 4000)
                    k = min(900 / max(img.size), 4.0)
                    if k > 1:
                        img = img.resize((int(img.width * k), int(img.height * k)), Image.BICUBIC)
                    return img
            except Exception:
                continue
        return None

    def _show_where(self, where: str) -> None:
        """Dernier emplacement connu du fichier (photo introuvable), sous les informations."""
        if where:
            self.info_where.config(text="Fichier introuvable — " + where)
            if not self.info_where.winfo_ismapped():
                self.info_where.pack(anchor="w", fill="x", pady=(SPACE_S, 0))
        elif self.info_where.winfo_ismapped():
            self.info_where.pack_forget()

    def _poll(self) -> None:
        try:
            while True:
                item = self.results.get_nowait()
                no, img, err, note, dims = item[:5]
                if no == self.request_no:
                    self._show_where(item[5] if len(item) > 5 else "")
                if no != self.request_no and no != "hires":
                    continue
                if no == "hires":
                    if img is not None and self.pil is not None:
                        self.pil = self._apply_rot(img)
                        self._render()
                    continue
                if dims:
                    self.full_size = dims
                    self.info_details.config(
                        text=f"{self._details}   ·   {dims[0]} × {dims[1]} px")
                if img is None:
                    self._message(err, COLORS["missing"], error=True)
                else:
                    self.pil = img
                    self.note = note
                    self._render()
        except queue.Empty:
            pass
        if self.win.winfo_exists():
            self.win.after(40, self._poll)

    def _on_resize(self, _event=None) -> None:
        if self._resize_job:
            self.win.after_cancel(self._resize_job)
        self._resize_job = self.win.after(120, self._render)

    # -- zoom et panoramique --------------------------------------------------------
    def _fit_scale(self) -> float:
        """Échelle (par rapport aux dimensions RÉELLES du fichier) qui fait tenir la photo."""
        cw, ch = max(self.canvas.winfo_width(), 50), max(self.canvas.winfo_height(), 50)
        pad = SPACE_XL if min(cw, ch) > 300 else SPACE_S
        fw, fh = self.full_size or self.pil.size
        return min((cw - 2 * pad) / fw, (ch - 2 * pad) / fh, 1.0)

    def zoom_by(self, factor: float, x: Optional[int] = None, y: Optional[int] = None) -> None:
        if self.pil is None:
            return
        cur = self.zoom or self._fit_scale()
        new = max(self._fit_scale(), min(8.0, cur * factor))
        if x is not None and self.zoom:
            fw, fh = self.full_size or self.pil.size
            cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
            cx, cy = self.center
            px, py = cx + (x - cw / 2) / (fw * cur), cy + (y - ch / 2) / (fh * cur)   # point visé
            self.center = (px - (x - cw / 2) / (fw * new), py - (y - ch / 2) / (fh * new))
        self.zoom = 0.0 if new <= self._fit_scale() + 1e-6 else new
        self._clamp()
        self._need_hires()
        self._render()

    def zoom_fit(self) -> None:
        self.zoom, self.center = 0.0, (0.5, 0.5)
        self._render()

    def zoom_actual(self) -> None:
        if self.pil is None:
            return
        self.zoom = 1.0 if self._fit_scale() < 1.0 else 0.0
        self._clamp()
        self._need_hires()
        self._render()

    def _toggle_100(self, event) -> None:
        if self.pil is None or self.canvas.find_withtag("current") and \
                any(t in ("navprev", "navnext", "play") for t in self.canvas.gettags("current")):
            return
        if self.zoom:
            self.zoom_fit()
        elif self._fit_scale() < 1.0:
            fw, fh = self.full_size or self.pil.size
            cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
            s = self._fit_scale()
            iw, ih = fw * s, fh * s
            self.center = (min(1, max(0, (event.x - (cw - iw) / 2) / iw)), min(1, max(0, (event.y - (ch - ih) / 2) / ih)))
            self.zoom_actual()

    def _press(self, event) -> None:
        self._drag = (event.x, event.y, self.center)
        self.canvas.configure(cursor="fleur" if self.zoom else "")

    def _pan(self, event) -> None:
        if not self.zoom or self._drag is None or self.pil is None:
            return
        x0, y0, (cx, cy) = self._drag
        fw, fh = self.full_size or self.pil.size
        self.center = (cx - (event.x - x0) / (fw * self.zoom), cy - (event.y - y0) / (fh * self.zoom))
        self._clamp()
        if not self._resize_job:
            self._resize_job = self.win.after(16, self._render)

    def _clamp(self) -> None:
        if not self.zoom or self.pil is None:
            self.center = (0.5, 0.5)
            return
        fw, fh = self.full_size or self.pil.size
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        hx = min(0.5, cw / (2 * fw * self.zoom))
        hy = min(0.5, ch / (2 * fh * self.zoom))
        self.center = (min(1 - hx, max(hx, self.center[0])), min(1 - hy, max(hy, self.center[1])))

    def _need_hires(self) -> None:
        """Recharge le fichier en pleine résolution si le zoom dépasse la résolution chargée."""
        if not self.zoom or self.pil is None or not self._path or self._hires_for == self.request_no:
            return
        fw, fh = self.full_size or self.pil.size
        if self.pil.size[0] >= min(fw, 12000) - 2:
            return
        self._hires_for = self.request_no
        no, path = self.request_no, self._path

        def work():
            try:
                img = load_pil_image(path, 12000, 12000)
                if no == self.request_no:
                    self.results.put(("hires", img, "", "", None))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _render(self) -> None:
        self._resize_job = None
        if self.pil is None:
            return
        cw, ch = max(self.canvas.winfo_width(), 50), max(self.canvas.winfo_height(), 50)
        pad = SPACE_XL if min(cw, ch) > 300 else SPACE_S
        iw, ih = self.pil.size
        fw, fh = self.full_size or (iw, ih)
        if self.zoom:
            k = iw / fw                        # pixels chargés par pixel réel
            s = self.zoom / k                  # échelle à appliquer à l'image chargée
            vw, vh = min(iw, cw / s), min(ih, ch / s)
            x0 = min(max(0, self.center[0] * iw - vw / 2), iw - vw)
            y0 = min(max(0, self.center[1] * ih - vh / 2), ih - vh)
            crop = self.pil.crop((int(x0), int(y0), int(x0 + vw), int(y0 + vh)))
            size = (max(1, int(crop.width * s)), max(1, int(crop.height * s)))
            img = crop.resize(size, Image.NEAREST if s >= 2 else Image.BILINEAR)
        else:
            scale = min((cw - 2 * pad) / iw, (ch - 2 * pad) / ih, 1.0)
            size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
            img = self.pil if size == self.pil.size else self.pil.resize(size, Image.BILINEAR)
        self.tkimg = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self.tkimg, anchor="center")
        if self.zoom:
            label = f"{round(self.zoom * 100)} %"
            w = self.app.font_small.measure(label) + px(20)
            hz = max(px(24), self.app.font_small.metrics("linespace") + px(6))
            # V3 : en bas à droite (la barre supérieure passe au-dessus du haut de la photo)
            self.canvas.create_image(cw - pad, ch - pad, image=self.app.pill_image(w, hz), anchor="se")
            self.canvas.create_text(cw - pad - w // 2, ch - pad - hz // 2, text=label, fill=COLORS["on_overlay"],
                                    font=self.app.font_small)
        note = getattr(self, "note", "")
        if note:
            video = bool(self.photo and self.photo.is_video)
            font = self.app.font_small
            tw = font.measure(note) + (px(40) if video else px(24))
            hn = max(px(26), font.metrics("linespace") + px(8))
            self.canvas.create_image(pad, ch - pad, image=self.app.pill_image(tw, hn), anchor="sw")
            x = pad + px(12)
            if video:
                self.canvas.create_image(x, ch - pad - hn // 2, image=self.app.icons.get("play", 12, "white"),
                                         anchor="w")
                x += px(16)
            self.canvas.create_text(x, ch - pad - hn // 2, text=note, fill=COLORS["on_overlay"], anchor="w", font=font)
        self._draw_nav(cw, ch)
        if self.photo is not None and self.photo.is_video and not self.zoom:
            self.canvas.create_image(cw // 2, ch // 2, image=self.app.play_overlay(), tags=("play",))

    def _video_file(self, p: Photo) -> Optional[str]:
        """Fichier vidéo de l'élément : original d'abord, puis fichier affiché (lecture seule)."""
        lib = self.app.library
        found = []
        for mp in (p.original_path, p.image_path):
            path = lib.existing(lib.to_linux(mp)) if mp else None
            if path and path not in found:
                found.append(path)
        for path in found:
            if file_ext(path) in VIDEO_EXTS:
                return path
        return found[0] if found else None

    def play_video(self) -> None:
        """Lit la vidéo affichée avec VLC, ou à défaut avec le lecteur vidéo par défaut du système (2.8)."""
        p = self.photo
        if p is None or not p.is_video:
            return
        path = self._video_file(p)
        if not path:
            where = last_known_location(self.app.library, p)
            messagebox.showwarning("Vidéo introuvable", "Le fichier de cette vidéo est introuvable sur le disque."
                                   + (f"\n\n{where}" if where else ""), parent=self.win)
            return
        try:
            player = osutil.open_video(path)
        except OSError as exc:
            messagebox.showerror("Lecture impossible", f"Impossible de lancer le lecteur vidéo :\n{exc}",
                                 parent=self.win)
            return
        self.app._set_status(f"Lecture de {os.path.basename(path)} avec {player}")

    def open_external(self) -> None:
        p = self.photo
        if p is None:
            return
        for mp in (p.image_path, p.original_path):
            path = self.app.library.existing(self.app.library.to_linux(mp))
            if path:
                try:
                    osutil.open_external(path)
                except OSError as exc:
                    messagebox.showerror("Ouverture impossible", f"Impossible de lancer l'application par défaut :\n{exc}", parent=self.win)
                return
        messagebox.showwarning("Fichier introuvable", "Le fichier de cette photo est introuvable sur le disque.", parent=self.win)


class LibraryDialog:
    """Fenêtre de choix d'une bibliothèque : récentes, détectées sur les disques, ou parcourir."""

    def __init__(self, app: "MainWindow"):
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("Ouvrir une bibliothèque — iphotor")
        self.win.configure(bg=COLORS["panel"])
        self.win.transient(app.root)
        fit_window(self.win, 900, 500, 640, 360)
        self.results: "queue.Queue[list]" = queue.Queue()
        self.cancel = threading.Event()
        self.paths: dict[str, tuple[str, str]] = {}   # iid -> (chemin, type)

        head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_M))
        head.pack(side="top", fill="x")
        ttk.Label(head, image=app.icons.get("library", 28, "accent"), style="Panel.TLabel").pack(
            side="left", padx=(0, SPACE_M), anchor="n")
        txt = ttk.Frame(head, style="Panel.TFrame")
        txt.pack(side="left", fill="x", expand=True)
        ttk.Label(txt, text="Choisissez la bibliothèque à explorer", style="Title.TLabel").pack(anchor="w")
        ttk.Label(txt, text=f"Bibliothèque actuelle : {app.library.root}", style="Muted.TLabel").pack(anchor="w")
        legend = ttk.Frame(txt, style="Panel.TFrame")
        legend.pack(anchor="w", pady=(SPACE_XS, 0))
        for color, label in (("success", "● actuelle"), ("text", "● déjà ouverte (indexée)"),
                             ("video", "● jamais ouverte"), ("faint", "● inaccessible")):
            tk.Label(legend, text=label, fg=COLORS[color], bg=COLORS["panel"], font=app.font_small).pack(
                side="left", padx=(0, SPACE_L))

        foot = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x")
        btns = foot
        self.scan_label = ttk.Label(btns, text="", style="Footer.TLabel")
        self.scan_label.pack(side="left")
        self.btn_open = ttk.Button(btns, text="Ouvrir", style="Accent.TButton", command=self.open_selected)
        self.btn_open.pack(side="right")
        ttk.Button(btns, text="Annuler", command=self.close).pack(side="right", padx=(0, SPACE_S))
        ttk.Button(btns, text="Parcourir…", image=app.icons.get("folder_open", 16), compound="left",
                   command=self.browse).pack(side="right", padx=(0, SPACE_S))
        self.btn_scan = ttk.Button(btns, text="Rechercher sur les disques", image=app.icons.get("search", 16),
                                   compound="left", command=self.scan)
        self.btn_scan.pack(side="right", padx=(0, SPACE_S))

        body = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, 0, SPACE_XL, SPACE_M))
        body.pack(side="top", fill="both", expand=True)
        self.tree = ttk.Treeview(body, columns=("path", "state"), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Bibliothèque", anchor="w")
        self.tree.heading("path", text="Emplacement", anchor="w")
        self.tree.heading("state", text="État", anchor="w")
        self.tree.column("#0", width=px(240))
        self.tree.column("path", width=px(300))
        self.tree.column("state", width=px(270))
        sb = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("section", font=app.font_bold, foreground=COLORS["text"])
        self.tree.tag_configure("current", foreground=COLORS["success"])
        self.tree.tag_configure("disabled", foreground=COLORS["faint"])
        self.tree.tag_configure("indexed", foreground=COLORS["text"])                      # déjà ouverte
        self.tree.tag_configure("new", foreground=COLORS["video"], font=app.font_bold)     # jamais ouverte
        self.tree.bind("<Double-1>", lambda e: self.open_selected())
        self.tree.bind("<Return>", lambda e: self.open_selected())
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        self.tree.insert("", "end", iid="recent", text=" Récentes", open=True, tags=("section",),
                         image=app.icons.get("refresh", 16, "accent"))
        self.tree.insert("", "end", iid="found", text=" Détectées sur les disques", open=True, tags=("section",),
                         image=app.icons.get("search", 16, "accent"))
        for p in app.settings.recent:
            self._add("recent", p, library_kind(p) or LIB_IPHOTO)
        if not app.settings.recent:
            self._add("recent", app.library.root, LIB_IPHOTO)
        self.win.after(50, self.scan)
        self.win.after(100, self._grab)

    def _grab(self) -> None:
        try:
            self.win.grab_set()
        except tk.TclError:
            pass

    def _add(self, parent: str, path: str, kind: str) -> None:
        iid = f"{parent}:{len(self.tree.get_children(parent))}"
        name = os.path.basename(path.rstrip("/")) or path
        name = re.sub(r"\.photo(s)?library$", "", name)
        state, status = library_state(path)
        icon = self.app.icons.get("library", 16)
        if state in ("missing", "invalid"):
            tags = ("disabled",)
            icon = self.app.icons.get("library", 16, "faint")
        elif os.path.abspath(path) == self.app.library.root:
            tags = ("current",)
            name += "  (actuelle)"
            icon = self.app.icons.get("check", 16, "success")
        elif state == "indexed":
            tags = ("indexed",)
            icon = self.app.icons.get("check", 16, "secondary")
        else:
            tags = ("new",)
            name += "  (nouvelle)"
            icon = self.app.icons.get("library", 16, "video")
        self.tree.insert(parent, "end", iid=iid, text=" " + name, image=icon,
                         values=(os.path.dirname(path), status), tags=tags)
        self.paths[iid] = (path, kind)

    def scan(self) -> None:
        self.btn_scan.state(["disabled"])
        self.scan_label.config(text="Recherche des bibliothèques en cours…")
        self.tree.delete(*self.tree.get_children("found"))
        self.paths = {k: v for k, v in self.paths.items() if not k.startswith("found:")}

        def run():
            try:
                self.results.put(find_libraries(cancel=self.cancel))
            except Exception as exc:   # la recherche est facultative
                sys.stderr.write(f"[recherche] {exc}\n")
                self.results.put([])

        threading.Thread(target=run, daemon=True, name="recherche-bibliotheques").start()
        self.win.after(100, self._poll)

    def _poll(self) -> None:
        if not self.win.winfo_exists():
            return
        try:
            found = self.results.get_nowait()
        except queue.Empty:
            self.win.after(150, self._poll)
            return
        for path, kind in found:
            self._add("found", path, kind)
        n = sum(1 for _p, k in found if k in (LIB_IPHOTO, LIB_PHOTOS, LIB_PHOTOS_NEW))
        self.scan_label.config(text=f"{plural(n, 'bibliothèque lisible trouvée', 'bibliothèques lisibles trouvées')}"
                               if found else "Aucune bibliothèque trouvée : utilisez « Parcourir… ».")
        self.btn_scan.state(["!disabled"])
        first = next((iid for iid, (p, k) in self.paths.items()
                      if k in (LIB_IPHOTO, LIB_PHOTOS, LIB_PHOTOS_NEW) and os.path.abspath(p) != self.app.library.root), None)
        if first and not self.tree.selection():
            self.tree.selection_set(first)
            self.tree.focus(first)

    def browse(self) -> None:
        start = os.path.dirname(self.app.library.root) if os.path.isdir(os.path.dirname(self.app.library.root)) \
            else os.path.expanduser("~")
        path = filedialog.askdirectory(parent=self.win, initialdir=start, mustexist=True,
                                       title="Sélectionnez le dossier de la bibliothèque iPhoto ou Photos")
        if path:
            self._try_open(path)

    def open_selected(self) -> None:
        sel = self.tree.selection()
        if not sel or sel[0] not in self.paths:
            messagebox.showinfo("Ouvrir", "Sélectionnez une bibliothèque dans la liste.", parent=self.win)
            return
        self._try_open(self.paths[sel[0]][0])

    def _try_open(self, path: str) -> None:
        kind = library_kind(path)
        if kind == LIB_PHOTOS_NEW:
            if not os.path.isfile(os.path.join(path, "database", "Photos.sqlite")):
                messagebox.showwarning("Bibliothèque incomplète", "Cette bibliothèque Photos ne contient pas de base "
                                       "database/Photos.sqlite lisible.", parent=self.win)
                return
            if not messagebox.askokcancel(
                    "Photos 5 à 10 — base Photos.sqlite",
                    "Cette bibliothèque vient de l'application Photos 5 ou plus récente (macOS 10.15 Catalina "
                    "à macOS 15 Sequoia) ; la version exacte est détectée à l'ouverture.\n\n"
                    "iphotor lit les photos, vidéos, albums, dossiers, favoris, moments, la photothèque "
                    "partagée et, via Outils › Importer mots-clés, personnes et lieux Apple, les mots-clés, les personnes et les lieux. Les photos "
                    "dont l'original n'est que dans iCloud sont montrées par leur aperçu local. Les albums "
                    "intelligents et les photos masquées ne sont pas affichés.\n\n"
                    "Le format interne d'Apple n'est pas documenté : la lecture a été vérifiée sur des "
                    "bibliothèques de test, pas sur toutes les bibliothèques réelles.\n\n"
                    "La bibliothèque n'est jamais modifiée. Continuer ?",
                    parent=self.win):
                return
        if kind is None:
            if not os.path.exists(path):
                msg = f"Ce dossier est inaccessible :\n{path}\n\nLe disque est peut-être débranché."
            else:
                msg = (f"Ce dossier ne contient pas de bibliothèque iPhoto ou Photos :\n{path}\n\n"
                       "Ni AlbumData.xml ni base Photos n'a été trouvé. Sélectionnez le dossier de la "
                       "bibliothèque elle-même (par exemple « iPhoto Library » ou « Ma photothèque.photolibrary »).")
            messagebox.showerror("Bibliothèque introuvable", msg, parent=self.win)
            return
        self.close()
        self.app.switch_library(path)

    def close(self) -> None:
        self.cancel.set()
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        self.win.destroy()


class _Dialog:
    """Base des petites fenêtres modales : en-tête (icône, titre, sous-titre), corps, pied à boutons."""

    def __init__(self, app: "MainWindow", parent, title: str, heading: str = "", subtitle: str = "",
                 icon: str = ""):
        self.app = app
        self.win = tk.Toplevel(parent)
        self.win.title(title)
        self.win.configure(bg=COLORS["panel"])
        self.win.transient(parent)
        self.win.resizable(True, False)
        if heading:
            head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, 0))
            head.pack(side="top", fill="x")
            if icon:
                ttk.Label(head, image=app.icons.get(icon, 28, "accent"), style="Panel.TLabel").pack(
                    side="left", padx=(0, SPACE_M), anchor="n")
            txt = ttk.Frame(head, style="Panel.TFrame")
            txt.pack(side="left", fill="x", expand=True)
            ttk.Label(txt, text=heading, style="Title.TLabel").pack(anchor="w")
            if subtitle:
                ttk.Label(txt, text=subtitle, style="Muted.TLabel").pack(anchor="w")
        self.footer = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        self.footer.pack(side="bottom", fill="x")
        ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x")
        self.body = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L))
        self.body.pack(fill="both", expand=True)

    def buttons(self, ok_text: str, ok_cmd: Callable, cancel_text: str = "Annuler") -> None:
        """Bouton principal (bleu) à droite, bouton secondaire à sa gauche."""
        ttk.Button(self.footer, text=ok_text, style="Accent.TButton", command=ok_cmd).pack(side="right")
        ttk.Button(self.footer, text=cancel_text, command=self.win.destroy).pack(side="right", padx=(0, SPACE_S))

    def _grab(self) -> None:
        widen_window(self.win, 620)
        try:
            self.win.wait_visibility()
            self.win.grab_set()
        except tk.TclError:
            pass
        self.win.focus_force()


class TagDialog(_Dialog):
    """Choix des tags d'une photo : tags existants (cases) et nouveaux tags."""

    def __init__(self, app: "MainWindow", parent, photo: Photo, current: list[str], known: list[str]):
        super().__init__(app, parent, "Tags — iphotor", "Tags de la photo",
                         safe_text(photo.filename or photo.label), icon="tag")
        self.result: Optional[list[str]] = None
        b = self.body
        self.vars: dict[str, tk.BooleanVar] = {}
        names = sorted(set(known) | set(current), key=normalize_text)
        if names:
            ttk.Label(b, text="TAGS EXISTANTS", style="Section.TLabel").pack(anchor="w")
            box = ttk.Frame(b, style="Panel.TFrame")
            box.pack(anchor="w", fill="x", pady=(SPACE_XS, SPACE_L))
            cols = 3
            for i, name in enumerate(names):
                var = tk.BooleanVar(value=name in current)
                self.vars[name] = var
                ttk.Checkbutton(box, text=name, variable=var).grid(row=i // cols, column=i % cols,
                                                                   sticky="w", padx=(0, 18), pady=1)
        ttk.Label(b, text="NOUVEAUX TAGS", style="Section.TLabel").pack(anchor="w")
        self.new_var = tk.StringVar()
        entry = ttk.Entry(b, textvariable=self.new_var, width=48)
        entry.pack(anchor="w", fill="x", pady=(SPACE_XS, 2))
        ttk.Label(b, text="Séparez plusieurs tags par des virgules.", style="Small.TLabel").pack(anchor="w")
        self.buttons("Enregistrer", self.ok)
        self.win.bind("<Return>", lambda e: self.ok())
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self._grab()
        entry.focus_set()
        self.win.wait_window()

    def ok(self) -> None:
        tags = [name for name, var in self.vars.items() if var.get()]
        tags += [t for t in (clean_tag(x) for x in self.new_var.get().split(",")) if t]
        self.result = tags
        self.win.destroy()


class ExifDialog:
    """Fenêtre des informations EXIF d'une photo (non modale)."""

    def __init__(self, app: "MainWindow", parent, photo: Photo, path: str, data: dict):
        self.app = app
        self.photo = photo
        self.data = data
        self.path = path
        try:
            size = format_size(os.path.getsize(path))
        except OSError:
            size = "?"
        # V4 : gabarit commun
        name = safe_text(photo.filename or photo.label)
        self.sw = st = StudioWindow(app, "exif", f"Informations — {name}", name, "info", (680, 640), (440, 320),
                                    subtitle=f"{safe_text(path)}   ·   {size}", parent=parent)
        self.win = st.win
        st.footer("Lecture seule : ces informations sont lues dans le fichier, jamais modifiées.", close=False)
        st.foot_action("Fermer", st.close, primary=True)
        st.foot_action("Copier le texte", self.copy_text, icon="copy")
        if data.get("gps"):
            st.foot_action("OpenStreetMap…", self.open_map, icon="external")
            st.foot_action("Photos proches sur la carte", lambda: app.map_around(photo, self.win), icon="pin")

        frame = ttk.Frame(st.body, style="Panel.TFrame", padding=(SPACE_L, SPACE_M, SPACE_L, SPACE_S))
        frame.pack(side="top", fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=("v",), show="tree", selectmode="browse", style="Item.Treeview")
        self.tree.column("#0", width=px(230), stretch=False)
        self.tree.column("v", width=px(380), stretch=True)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("section", font=app.font_bold, foreground=COLORS["text"])
        self.tree.tag_configure("odd", background=COLORS["footer"])
        self.tree.tag_configure("error", foreground=COLORS["missing"])

        if data.get("error"):
            self.tree.insert("", "end", text=" " + data["error"], tags=("error",),
                             image=app.icons.get("warning", 16, "missing"))
        if data.get("summary"):
            sec = self.tree.insert("", "end", text="Résumé", tags=("section",), open=True)
            for i, (label, value) in enumerate(data["summary"]):
                self.tree.insert(sec, "end", text=label, values=(value,), tags=("odd",) if i % 2 else ())
        for group, items in data.get("groups", []):
            sec = self.tree.insert("", "end", text=f"{group} ({len(items)})", tags=("section",), open=False)
            for i, (name, value) in enumerate(items):
                self.tree.insert(sec, "end", text=name, values=(value,), tags=("odd",) if i % 2 else ())
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self.win.focus_force()

    def as_text(self) -> str:
        lines = [self.path, ""]
        if self.data.get("error"):
            lines.append(self.data["error"])
        for label, value in self.data.get("summary", []):
            lines.append(f"{label} : {value}")
        for group, items in self.data.get("groups", []):
            lines += ["", f"[{group}]"] + [f"{n} : {v}" for n, v in items]
        return "\n".join(lines)

    def copy_text(self) -> None:
        self.win.clipboard_clear()
        self.win.clipboard_append(self.as_text())
        self.app._set_status("Informations copiées dans le presse-papiers (texte).")

    def open_map(self) -> None:
        if not messagebox.askyesno("Ouvrir OpenStreetMap", "Le navigateur va ouvrir openstreetmap.org à cette "
                                   "position : les coordonnées seront envoyées à ce site. Continuer ?", parent=self.win):
            return
        lat, lon = self.data["gps"]
        url = f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=15/{lat:.6f}/{lon:.6f}"
        try:
            osutil.open_external(url)
        except OSError as exc:
            messagebox.showerror("Carte", f"Impossible d'ouvrir le navigateur :\n{exc}", parent=self.win)


class CopyDialog(_Dialog):
    """Choix de la destination d'une copie."""

    def __init__(self, app: "MainWindow", parent, what: str, summary: str, subdir_name: str,
                 is_library: bool):
        super().__init__(app, parent, "Copier vers un dossier — iphotor", f"Copier {what}", summary,
                         icon="folder_arrow")
        self.result: Optional[dict] = None
        st = app.settings
        b = self.body
        ttk.Label(b, text="DOSSIER DE DESTINATION", style="Section.TLabel").pack(anchor="w")
        row = ttk.Frame(b, style="Panel.TFrame")
        row.pack(fill="x", pady=(SPACE_XS, SPACE_M))
        default = st.copy_dest if st.copy_dest and os.path.isdir(st.copy_dest) else ""
        self.dest_var = tk.StringVar(value=default)
        self.entry = ttk.Entry(row, textvariable=self.dest_var, width=56)
        self.entry.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Parcourir…", image=app.icons.get("folder_open", 16), compound="left",
                   command=self.browse).pack(side="left", padx=(SPACE_S, 0))
        self.sub_var = tk.BooleanVar(value=bool(subdir_name))
        self.subdir_name = subdir_name
        if subdir_name:
            ttk.Checkbutton(b, text=f"Créer un sous-dossier « {safe_filename(subdir_name)} »",
                            variable=self.sub_var).pack(anchor="w")
        self.orig_var = tk.BooleanVar(value=st.copy_original)
        if is_library:
            ttk.Label(b, text="FICHIER COPIÉ", style="Section.TLabel").pack(anchor="w", pady=(SPACE_M, 2))
            ttk.Radiobutton(b, text="Version affichée (la version retouchée si elle existe)",
                            variable=self.orig_var, value=False).pack(anchor="w")
            ttk.Radiobutton(b, text="Fichier original (tel que sorti de l'appareil, RAW compris)",
                            variable=self.orig_var, value=True).pack(anchor="w")
        ttk.Label(b, text="NOMS ET FORMAT", style="Section.TLabel").pack(anchor="w", pady=(SPACE_M, 2))
        prow = ttk.Frame(b, style="Panel.TFrame")
        prow.pack(fill="x")
        self.rename_var = tk.BooleanVar(value=bool(st.copy_pattern))
        ttk.Checkbutton(prow, text="Renommer selon le motif", variable=self.rename_var).pack(side="left")
        self.pattern_var = tk.StringVar(value=st.copy_pattern or "{date}_{legende}")
        pe = ttk.Entry(prow, textvariable=self.pattern_var, width=30)
        pe.pack(side="left", padx=(SPACE_S, 0), fill="x", expand=True)
        pe.bind("<FocusIn>", lambda e: self.rename_var.set(True))
        ttk.Label(b, text=mexport.PATTERN_HELP, style="Small.TLabel", wraplength=px(560), justify="left").pack(
            anchor="w", padx=(26, 0))
        crow = ttk.Frame(b, style="Panel.TFrame")
        crow.pack(fill="x", pady=(4, 0))
        self.convert_var = tk.BooleanVar(value=st.copy_convert)
        ttk.Checkbutton(crow, text="Convertir en JPEG (HEIC, PNG, TIFF, RAW…)", variable=self.convert_var).pack(side="left")
        self.resize_var = tk.BooleanVar(value=bool(st.copy_max_side))
        ttk.Checkbutton(crow, text="Réduire, côté max.", variable=self.resize_var).pack(side="left", padx=(SPACE_L, 0))
        self.side_var = tk.StringVar(value=str(st.copy_max_side or 2048))
        sb = ttk.Combobox(crow, textvariable=self.side_var, width=6, values=("1024", "1600", "2048", "3000", "4096"))
        sb.pack(side="left", padx=(SPACE_S, 0))
        sb.bind("<FocusIn>", lambda e: self.resize_var.set(True))
        ttk.Label(crow, text="px", style="Muted.TLabel").pack(side="left", padx=(4, 0))
        self.open_var = tk.BooleanVar(value=st.copy_open)
        ttk.Checkbutton(b, text="Ouvrir le dossier de destination à la fin",
                        variable=self.open_var).pack(anchor="w", pady=(8, 0))
        note = ttk.Frame(b, style="Panel.TFrame")
        note.pack(anchor="w", fill="x", pady=(SPACE_M, 0))
        ttk.Label(note, image=app.icons.get("lock", 14, "muted"), style="Panel.TLabel").pack(side="left", anchor="n",
                                                                                          pady=(2, 0))
        ttk.Label(note, text="Les fichiers existants ne sont jamais remplacés : un numéro est ajouté au nom "
                             "si besoin.\nLes fichiers d'origine ne sont ni modifiés ni déplacés.",
                  style="Small.TLabel", justify="left").pack(side="left", padx=(SPACE_S, 0))
        self.buttons("Copier", self.ok)
        self.win.bind("<Return>", lambda e: self.ok())
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self._grab()
        if not default:
            self.win.after(50, self.browse)
        self.win.wait_window()

    def browse(self) -> None:
        start = self.dest_var.get() or self.app.settings.copy_dest
        if not start or not os.path.isdir(start):
            start = os.path.expanduser("~")
        path = filedialog.askdirectory(parent=self.win, title="Dossier de destination",
                                       initialdir=start, mustexist=True)
        if path:
            self.dest_var.set(path)

    def ok(self) -> None:
        dest = os.path.expanduser(self.dest_var.get().strip())
        if not dest:
            messagebox.showwarning("Destination", "Choisissez un dossier de destination.", parent=self.win)
            return
        if not os.path.isdir(dest):
            messagebox.showerror("Destination", f"Ce dossier n'existe pas :\n{dest}", parent=self.win)
            return
        dest = os.path.abspath(dest)
        st = self.app.settings
        pattern = self.pattern_var.get().strip() if self.rename_var.get() else ""
        side = 0
        if self.resize_var.get():
            try:
                side = max(64, int(self.side_var.get()))
            except ValueError:
                messagebox.showwarning("Taille", "Indiquez une taille en pixels (par exemple 2048).", parent=self.win)
                return
        st.copy_dest, st.copy_original, st.copy_open = dest, bool(self.orig_var.get()), bool(self.open_var.get())
        st.copy_pattern, st.copy_convert, st.copy_max_side = pattern, bool(self.convert_var.get()), side
        st.save()
        self.result = {"dest": dest, "subdir": self.subdir_name if self.sub_var.get() else "",
                       "original": bool(self.orig_var.get()), "open": bool(self.open_var.get()),
                       "pattern": pattern, "convert": bool(self.convert_var.get()), "max_side": side}
        self.win.destroy()


class CopyProgress:
    """Suivi d'une copie en cours (non modal : la navigation reste possible)."""

    def __init__(self, app: "MainWindow", parent, task: CopyTask, title: str, open_dir: Optional[str]):
        self.app = app
        self.task = task
        self.open_dir = open_dir
        self.title = title
        self.win = tk.Toplevel(parent)
        self.win.title("Copie en cours — iphotor")
        self.win.configure(bg=COLORS["panel"])
        self.win.resizable(False, False)
        self.win.after_idle(lambda: widen_window(self.win, 560))
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, 0))
        head.pack(fill="x")
        ttk.Label(head, image=app.icons.get("copy", 28, "accent"), style="Panel.TLabel").pack(
            side="left", padx=(0, SPACE_M), anchor="n")
        txt = ttk.Frame(head, style="Panel.TFrame")
        txt.pack(side="left", fill="x", expand=True)
        ttk.Label(txt, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(txt, text=f"vers {safe_text(task.dest)}", style="Muted.TLabel").pack(anchor="w")
        foot = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x")
        b = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L))
        b.pack(fill="both", expand=True)
        self.bar = ttk.Progressbar(b, mode="determinate", length=440, maximum=max(1, task.total))
        self.bar.pack(fill="x")
        self.label = ttk.Label(b, text="Préparation…", style="Muted.TLabel")
        self.label.pack(anchor="w", pady=(SPACE_S, 0))
        self.btn = ttk.Button(foot, text="Annuler", command=self.cancel)
        self.btn.pack(side="right")
        threading.Thread(target=task.run, daemon=True, name="copie").start()
        self.win.after(100, self._poll)

    def cancel(self) -> None:
        self.task.cancelled.set()
        self.btn.state(["disabled"])
        self.label.config(text="Annulation…")

    def _poll(self) -> None:
        t = self.task
        if not self.win.winfo_exists():
            return
        if t.finished:
            self._finish()
            return
        if not t.cancelled.is_set():
            if t.phase == "prepare":
                self.bar.configure(maximum=max(1, t.total), value=t.done + len(t.missing))
                self.label.config(text=f"Recherche des fichiers… {format_count(t.done)} / {format_count(t.total)}")
            else:
                self.bar.configure(maximum=max(1, t.total_bytes), value=t.bytes_done)
                self.label.config(text=f"{format_count(t.done)} / {format_count(t.total)} fichiers   ·   "
                                       f"{format_size(t.bytes_done)} sur {format_size(t.total_bytes)}")
        self.win.after(100, self._poll)

    def _finish(self) -> None:
        t = self.task
        self.win.destroy()
        if t.fatal:
            messagebox.showerror("Copie impossible", t.fatal, parent=self.app.root)
            self.app._set_status("Copie interrompue : " + t.fatal.splitlines()[0])
            return
        lines = [f"{plural(t.copied, 'fichier copié', 'fichiers copiés')} dans :\n{safe_text(t.dest)}"]
        if t.cancelled.is_set():
            lines.insert(0, "Copie annulée.")
        if t.missing:
            lines.append(f"\n{plural(len(t.missing), 'fichier introuvable', 'fichiers introuvables')} "
                         "(disque débranché ou fichier absent) :\n  " + "\n  ".join(t.missing[:8])
                         + ("\n  …" if len(t.missing) > 8 else ""))
        if t.failed:
            lines.append(f"\n{plural(len(t.failed), 'erreur')} :\n  " + "\n  ".join(t.failed[:8])
                         + ("\n  …" if len(t.failed) > 8 else ""))
        self.app._set_status(f"{self.title} : {plural(t.copied, 'fichier copié', 'fichiers copiés')}"
                             + (f", {len(t.missing)} introuvable(s)" if t.missing else "")
                             + (f", {len(t.failed)} erreur(s)" if t.failed else "") + ".")
        if t.missing or t.failed or t.cancelled.is_set():
            messagebox.showwarning("Copie terminée", "\n".join(lines), parent=self.app.root)
        elif t.copied > 1:
            messagebox.showinfo("Copie terminée", "\n".join(lines), parent=self.app.root)
        if self.open_dir and t.copied and os.path.isdir(self.open_dir):
            try:
                osutil.open_external(self.open_dir)
            except OSError:
                pass


class TaskDialog:
    """Progression d'une opération longue exécutée dans un thread (non modale, annulable).

    work(task) s'exécute dans un thread ; il met à jour task.done / task.total / task.text et
    surveille task.cancel. done(result, error) est appelée dans le thread Tk à la fin.
    """

    def __init__(self, app: "MainWindow", parent, title: str, heading: str, work: Callable, done: Callable,
                 icon: str = "refresh", cancellable: bool = True):
        self.app = app
        self.cancel = threading.Event()
        self.done_cb = done
        self.total = 0
        self.done = 0
        self.text = "Préparation…"
        self._result: list = []
        self.win = tk.Toplevel(parent)
        self.win.title(f"{title} — iphotor")
        self.win.configure(bg=COLORS["panel"])
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.after_idle(lambda: widen_window(self.win, 560))
        self.win.protocol("WM_DELETE_WINDOW", self.request_cancel)
        head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, 0))
        head.pack(fill="x")
        ttk.Label(head, image=app.icons.get(icon, 28, "accent"), style="Panel.TLabel").pack(side="left", padx=(0, SPACE_M))
        ttk.Label(head, text=heading, style="Title.TLabel", wraplength=px(420), justify="left").pack(side="left", anchor="w")
        foot = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x")
        body = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L))
        body.pack(fill="both", expand=True)
        self.bar = ttk.Progressbar(body, mode="indeterminate", length=440)
        self.bar.pack(fill="x")
        self.bar.start(12)
        self.label = ttk.Label(body, text=self.text, style="Muted.TLabel", wraplength=px(440), justify="left")
        self.label.pack(anchor="w", pady=(SPACE_S, 0))
        self.btn = ttk.Button(foot, text="Annuler", command=self.request_cancel)
        if cancellable:
            self.btn.pack(side="right")

        def runner():
            try:
                self._result.append((work(self), None))
            except Exception as exc:
                traceback.print_exc()
                self._result.append((None, exc))
        threading.Thread(target=runner, daemon=True, name="tache").start()
        self.win.after(120, self._poll)

    def request_cancel(self) -> None:
        self.cancel.set()
        self.btn.state(["disabled"])
        self.label.config(text="Annulation…")

    def _poll(self) -> None:
        if not self.win.winfo_exists():
            return
        if self._result:
            result, error = self._result[0]
            self.win.destroy()
            self.done_cb(result, error)
            return
        if self.total and str(self.bar.cget("mode")) != "determinate":
            self.bar.stop()
            self.bar.configure(mode="determinate")
        if self.total:
            self.bar.configure(maximum=max(1, self.total), value=self.done)
        if not self.cancel.is_set():
            self.label.config(text=self.text)
        self.win.after(120, self._poll)


class TextDialog(_Dialog):
    """Saisie d'un texte (nom d'album, de recherche…)."""

    def __init__(self, app, parent, title: str, heading: str, label: str, initial: str = "", icon: str = "album",
                 ok_text: str = "Valider"):
        super().__init__(app, parent, f"{title} — iphotor", heading, icon=icon)
        self.result: Optional[str] = None
        ttk.Label(self.body, text=label.upper(), style="Section.TLabel").pack(anchor="w")
        self.var = tk.StringVar(value=initial)
        e = ttk.Entry(self.body, textvariable=self.var, width=44)
        e.pack(fill="x", pady=(SPACE_XS, 0))
        e.select_range(0, "end")
        self.buttons(ok_text, self.ok)
        self.win.bind("<Return>", lambda ev: self.ok())
        self.win.bind("<Escape>", lambda ev: self.win.destroy())
        self._grab()
        e.focus_set()
        self.win.wait_window()

    def ok(self) -> None:
        v = self.var.get().strip()
        if not v:
            messagebox.showwarning("Nom vide", "Saisissez un nom.", parent=self.win)
            return
        self.result = v
        self.win.destroy()


class NoteDialog(_Dialog):
    """Note personnelle sur une photo (enregistrée par iphotor, jamais dans la photo)."""

    def __init__(self, app, parent, photo: Photo, current: str):
        super().__init__(app, parent, "Note personnelle — iphotor", "Note personnelle",
                         f"{safe_text(photo.filename or photo.label)} — enregistrée dans iphotor ; la photo et la "
                         "bibliothèque ne sont pas modifiées.", icon="file")
        self.result: Optional[str] = None
        self.win.resizable(True, True)
        self.text = tk.Text(self.body, width=60, height=8, wrap="word", font=app.font, relief="flat",
                            bg=COLORS["field"], fg=COLORS["text"], insertbackground=COLORS["text"],
                            highlightthickness=1, highlightbackground=COLORS["field_border"],
                            highlightcolor=COLORS["accent"], padx=8, pady=6)
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", current)
        self.buttons("Enregistrer", self.ok)
        if current:
            ttk.Button(self.footer, text="Supprimer la note", command=self.delete).pack(side="left")
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self.win.bind("<Control-Return>", lambda e: self.ok())
        self._grab()
        self.text.focus_set()
        self.win.wait_window()

    def ok(self) -> None:
        self.result = self.text.get("1.0", "end").strip()
        self.win.destroy()

    def delete(self) -> None:
        self.result = ""
        self.win.destroy()


class AlbumChooserDialog(_Dialog):
    """Choix d'un album virtuel existant, ou création d'un nouvel album."""

    def __init__(self, app, parent, count: int):
        super().__init__(app, parent, "Ajouter à un album virtuel — iphotor", "Ajouter à un album virtuel",
                         f"{plural(count, 'photo')} : seules des références sont enregistrées, les fichiers ne "
                         "bougent pas.", icon="album")
        self.result: Optional[int] = None
        self.albums = app.collections.albums("manual")
        ttk.Label(self.body, text="ALBUM", style="Section.TLabel").pack(anchor="w")
        self.var = tk.StringVar(value="__new__" if not self.albums else str(self.albums[0].id))
        box = ttk.Frame(self.body, style="Panel.TFrame")
        box.pack(fill="x", pady=(SPACE_XS, SPACE_S))
        for a in self.albums[:14]:
            ttk.Radiobutton(box, text=f"{a.name}  ({plural(a.count, 'photo')})", value=str(a.id),
                            variable=self.var).pack(anchor="w")
        row = ttk.Frame(box, style="Panel.TFrame")
        row.pack(anchor="w", fill="x")
        ttk.Radiobutton(row, text="Nouvel album :", value="__new__", variable=self.var).pack(side="left")
        self.name = tk.StringVar(value="")
        e = ttk.Entry(row, textvariable=self.name, width=28)
        e.pack(side="left", padx=(SPACE_S, 0), fill="x", expand=True)
        e.bind("<FocusIn>", lambda ev: self.var.set("__new__"))
        self.buttons("Ajouter", self.ok)
        self.win.bind("<Return>", lambda ev: self.ok())
        self.win.bind("<Escape>", lambda ev: self.win.destroy())
        self._grab()
        if not self.albums:
            e.focus_set()
        self.win.wait_window()

    def ok(self) -> None:
        if self.var.get() == "__new__":
            name = self.name.get().strip()
            if not name:
                messagebox.showwarning("Nom vide", "Saisissez le nom du nouvel album.", parent=self.win)
                return
            try:
                self.result = self.app.collections.create(name)
            except (sqlite3.Error, ValueError, OSError, RuntimeError) as exc:
                messagebox.showerror("Album virtuel", str(exc), parent=self.win)
                return
        else:
            self.result = int(self.var.get())
        self.win.destroy()


class InfoDialog:
    """Fiche d'informations (clé / valeur), non modale, avec copie du texte."""

    def __init__(self, app, parent, title: str, heading: str, subtitle: str, rows: list, icon: str = "info"):
        self.app = app
        self.rows = rows
        self.win = tk.Toplevel(parent)
        self.win.title(f"{title} — iphotor")
        self.win.configure(bg=COLORS["panel"])
        fit_window(self.win, 640, 520, 420, 300)
        head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_M))
        head.pack(fill="x")
        ttk.Label(head, image=app.icons.get(icon, 28, "accent"), style="Panel.TLabel").pack(side="left", padx=(0, SPACE_M), anchor="n")
        txt = ttk.Frame(head, style="Panel.TFrame")
        txt.pack(side="left", fill="x", expand=True)
        ttk.Label(txt, text=heading, style="Title.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(txt, text=subtitle, style="Muted.TLabel", wraplength=px(520), justify="left").pack(anchor="w")
        foot = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x")
        ttk.Button(foot, text="Fermer", style="Accent.TButton", command=self.win.destroy).pack(side="right")
        ttk.Button(foot, text="Copier le texte", image=app.icons.get("copy", 16), compound="left",
                   command=self.copy).pack(side="right", padx=(0, SPACE_S))
        frame = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_L, 0, SPACE_L, SPACE_S))
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=("v",), show="tree", style="Item.Treeview")
        self.tree.column("#0", width=px(230), stretch=False)
        self.tree.column("v", width=px(360), stretch=True)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("section", font=app.font_bold, foreground=COLORS["text"])
        self.tree.tag_configure("warn", foreground=COLORS["missing"])
        parent_iid = ""
        for row in rows:
            if row[0] == "#":
                parent_iid = self.tree.insert("", "end", text=row[1], tags=("section",), open=True)
            else:
                tags = ("warn",) if len(row) > 2 and row[2] == "warn" else ()
                self.tree.insert(parent_iid, "end", text=row[0], values=(row[1],), tags=tags)
        self.win.bind("<Escape>", lambda e: self.win.destroy())

    def copy(self) -> None:
        lines = []
        for row in self.rows:
            lines.append(f"\n[{row[1]}]" if row[0] == "#" else f"{row[0]} : {row[1]}")
        self.win.clipboard_clear()
        self.win.clipboard_append("\n".join(lines).strip())
        self.app._set_status("Informations copiées dans le presse-papiers.")


class AdvancedSearchDialog:
    """Recherche avancée multicritère (fenêtre non modale, une seule instance)."""

    def __init__(self, app: "MainWindow", criteria: Optional[dict] = None, smart_id: Optional[int] = None):
        self.app = app
        self.smart_id = smart_id
        self.dialect = app.search_dialect()
        self.rows: list[dict] = []
        self.fields = [f for f in advsearch.FIELDS if f.expr(self.dialect) is not None]
        self.unavailable = [f for f in advsearch.FIELDS if f.expr(self.dialect) is None]
        self.labels = [f"{f.group} · {f.label}" for f in self.fields]
        # V4 : gabarit commun
        self.sw = sw = StudioWindow(app, "advsearch", "Recherche avancée",
                                    "Modifier la collection intelligente" if smart_id else "Recherche avancée", "search",
                                    (900, 560), (720, 380))
        self.win = sw.win
        self.win.transient(app.root)
        self.coverage = sw.sub
        self.btn_analyze = sw.action("Analyser les métadonnées…", self._analyze, icon="refresh")
        sw.sep.pack_forget()            # la ligne « Afficher les photos qui… » prolonge l'en-tête
        # combinaison
        mrow = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, 0, SPACE_XL, SPACE_M))
        mrow.pack(fill="x", before=sw.body)
        ttk.Separator(self.win, orient="horizontal").pack(fill="x", before=sw.body)
        ttk.Label(mrow, text="Afficher les photos qui remplissent", style="Panel.TLabel").pack(side="left")
        self.match = tk.StringVar(value="all")
        ttk.Radiobutton(mrow, text="tous les critères (ET)", value="all", variable=self.match).pack(side="left", padx=(SPACE_M, 0))
        ttk.Radiobutton(mrow, text="au moins un critère (OU)", value="any", variable=self.match).pack(side="left", padx=(SPACE_M, 0))
        # V4 : nombre de photos correspondantes, recalculé pendant la saisie
        self.live = ttk.Label(mrow, text="", style="Muted.TLabel")
        self.live.pack(side="right")
        self._count_job = None
        self._count_gen = 0
        self.match.trace_add("write", lambda *_a: self._schedule_count())
        sw.footer(close=False)
        foot = sw.foot_actions
        self.result_label = sw.hint
        sw.foot_action("Rechercher" if not smart_id else "Enregistrer", self.apply if not smart_id else self.save_smart,
                       icon="search" if not smart_id else None, primary=True)
        sw.foot_action("Fermer", sw.close)
        if not smart_id:
            mb = ttk.Menubutton(foot, text="Enregistrer…", style="TButton")
            m = tk.Menu(mb, tearoff=False)
            m.add_command(label="Enregistrer comme recherche…", command=self.save_search)
            m.add_command(label="Créer une collection intelligente…", command=self.create_smart)
            mb["menu"] = m
            mb.pack(side="right", padx=(0, SPACE_S))
            self.saved_mb = ttk.Menubutton(foot, text="Recherches enregistrées", style="TButton")
            self.saved_menu = tk.Menu(self.saved_mb, tearoff=False, postcommand=self._fill_saved)
            self.saved_mb["menu"] = self.saved_menu
            self.saved_mb.pack(side="right", padx=(0, SPACE_S))
        ttk.Button(foot, text="Réinitialiser", command=self.reset).pack(side="right", padx=(0, SPACE_S))
        # critères (zone défilante)
        outer = ttk.Frame(sw.body, style="Panel.TFrame", padding=(SPACE_XL, SPACE_M, SPACE_L, SPACE_S))
        outer.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(outer, bg=COLORS["panel"], highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.inner = ttk.Frame(self.canvas, style="Panel.TFrame")
        self._inner_id = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._inner_id, width=e.width))
        # V4 : groupe principal (ses éléments : critères et sous-groupes ET / OU)
        self.root_group = {"kind": "group", "depth": 1, "items": [], "parent": None, "match": self.match,
                           "body": ttk.Frame(self.inner, style="Panel.TFrame")}
        self.root_group["body"].pack(fill="x")
        self._group_tools(self.root_group)
        self.add_btn = self.root_group["add_btn"]
        if self.unavailable:
            names = ", ".join(f.label.lower() for f in self.unavailable)
            self.na_label = ttk.Label(self.inner, text=f"Non disponibles pour cette source : {names}.",
                                      style="Small.TLabel", wraplength=px(780), justify="left")
        else:
            self.na_label = None
        self.load(criteria or app.adv_criteria or {"match": "all", "rules": [{"field": "filename", "op": "contains", "value": ""}]})
        self.refresh_coverage()
        self.win.bind("<Return>", lambda e: self.apply() if not smart_id else self.save_smart())
        self.win.bind("<Escape>", lambda e: self.win.destroy())

    # -- critères (V4 : groupes ET / OU imbriqués) ------------------------------------
    def _group_tools(self, g: dict) -> None:
        """Boutons « Ajouter un critère » / « Ajouter un groupe » en bas d'un groupe."""
        tools = ttk.Frame(g["body"], style="Panel.TFrame")
        tools.pack(anchor="w", pady=(SPACE_XS, 0))
        g["tools"] = tools
        g["add_btn"] = ttk.Button(tools, text="Ajouter un critère", image=self.app.icons.get("search", 16),
                                  compound="left", style="Ghost.TButton", command=lambda: self.add_rule(group=g))
        g["add_btn"].pack(side="left")
        if g["depth"] < advsearch.MAX_DEPTH:
            b = ttk.Button(tools, text="Ajouter un groupe", image=self.app.icons.get("smart", 16), compound="left",
                           style="Ghost.TButton", command=lambda: self.add_group(group=g))
            b.pack(side="left", padx=(SPACE_S, 0))
            Tooltip(b, "Groupe de critères combinés entre eux par ET ou par OU, par exemple "
                       "« (Canon OU Nikon) ET ISO > 1600 »")

    def _clear(self) -> None:
        for item in list(self.root_group["items"]):
            item["frame"].destroy()
        self.root_group["items"] = []
        self.rows = []

    def load(self, criteria: dict) -> None:
        self._clear()
        self.match.set(criteria.get("match", "all"))
        self._load_items(self.root_group, criteria.get("rules", []) or [{}])
        self._schedule_count()

    def _load_items(self, g: dict, items: list) -> None:
        for item in items:
            if advsearch.is_group(item):
                if g["depth"] < advsearch.MAX_DEPTH:
                    self.add_group(item, group=g)
            elif isinstance(item, dict):
                self.add_rule(item, group=g)

    def add_group(self, data: Optional[dict] = None, group: Optional[dict] = None) -> dict:
        parent = group or self.root_group
        data = data or {"match": "any", "rules": [{}, {}]}
        outer = ttk.Frame(parent["body"], style="Panel.TFrame")
        outer.pack(fill="x", pady=(SPACE_XS, SPACE_XS), before=parent["tools"])
        stripe = tk.Frame(outer, width=px(3), bg=COLORS["accent"])
        stripe.pack(side="left", fill="y", padx=(px(2), SPACE_M))
        content = ttk.Frame(outer, style="Panel.TFrame")
        content.pack(side="left", fill="x", expand=True)
        head = ttk.Frame(content, style="Panel.TFrame")
        head.pack(fill="x")
        g = {"kind": "group", "depth": parent["depth"] + 1, "items": [], "parent": parent, "frame": outer,
             "match": tk.StringVar(value=data.get("match", "any")), "body": ttk.Frame(content, style="Panel.TFrame")}
        ttk.Label(head, text="Groupe : photos qui remplissent", style="Muted.TLabel").pack(side="left")
        ttk.Radiobutton(head, text="tous (ET)", value="all", variable=g["match"]).pack(side="left", padx=(SPACE_S, 0))
        ttk.Radiobutton(head, text="au moins un (OU)", value="any", variable=g["match"]).pack(side="left",
                                                                                           padx=(SPACE_S, 0))
        rm = ttk.Button(head, image=self.app.icons.get("close", 14, "muted"), style="Icon.TButton",
                        command=lambda: self._remove(g))
        rm.pack(side="right")
        Tooltip(rm, "Retirer ce groupe et ses critères")
        g["match"].trace_add("write", lambda *_a: self._schedule_count())
        g["body"].pack(fill="x")
        self._group_tools(g)
        parent["items"].append(g)
        self._load_items(g, data.get("rules", []) or [{}])
        self._schedule_count()
        return g

    def add_rule(self, rule: Optional[dict] = None, group: Optional[dict] = None) -> None:
        rule = rule or {}
        g = group or self.root_group
        fr = ttk.Frame(g["body"], style="Panel.TFrame")
        fr.pack(fill="x", pady=3, before=g["tools"])
        r = {"kind": "rule", "group": g, "frame": fr, "field": tk.StringVar(), "op": tk.StringVar(),
             "value": tk.StringVar(), "value2": tk.StringVar()}
        fbox = ttk.Combobox(fr, textvariable=r["field"], values=self.labels, state="readonly", width=28)
        fbox.pack(side="left")
        obox = ttk.Combobox(fr, textvariable=r["op"], state="readonly", width=14)
        obox.pack(side="left", padx=(SPACE_S, 0))
        val = ttk.Combobox(fr, textvariable=r["value"], width=14)
        val.pack(side="left", padx=(SPACE_S, 0), fill="x", expand=True)
        and_lbl = ttk.Label(fr, text="et", style="Muted.TLabel")
        val2 = ttk.Entry(fr, textvariable=r["value2"], width=12)
        unit = ttk.Label(fr, text="", style="Muted.TLabel")
        rm = ttk.Button(fr, image=self.app.icons.get("close", 14, "muted"), style="Icon.TButton",
                        command=lambda: self._remove(r))
        rm.pack(side="right", padx=(SPACE_S, 0))
        Tooltip(rm, "Retirer ce critère")
        r.update(fbox=fbox, obox=obox, val=val, val2=val2, and_lbl=and_lbl, unit=unit)
        self.rows.append(r)
        g["items"].append(r)
        name = rule.get("field") or "filename"
        f = advsearch.FIELD_BY_NAME.get(name)
        if f not in self.fields:
            f = self.fields[0]
        r["field"].set(self.labels[self.fields.index(f)])
        self._field_changed(r, rule.get("op"))
        if rule.get("value") is not None:
            v = rule["value"]
            if f.type == "choice":
                v = dict(f.choices).get(v, v)
            r["value"].set(str(v))
        if rule.get("value2") is not None:
            r["value2"].set(str(rule["value2"]))
        fbox.bind("<<ComboboxSelected>>", lambda e: (fbox.selection_clear(), self._field_changed(r)))
        obox.bind("<<ComboboxSelected>>", lambda e: (obox.selection_clear(), self._op_changed(r)))
        val.bind("<<ComboboxSelected>>", lambda e: val.selection_clear())
        for var in ("field", "op", "value", "value2"):
            r[var].trace_add("write", lambda *_a: self._schedule_count())
        if self.na_label is not None:
            self.na_label.pack_forget()
            self.na_label.pack(anchor="w", pady=(SPACE_M, 0))
        self._schedule_count()

    def _remove(self, item: dict) -> None:
        item["frame"].destroy()
        owner = item["group"] if item["kind"] == "rule" else item["parent"]
        owner["items"].remove(item)
        dead = [item] if item["kind"] == "rule" else list(self._rules_of(item))
        self.rows = [r for r in self.rows if r not in dead]
        self._schedule_count()

    def _rules_of(self, g: dict):
        for it in g["items"]:
            if it["kind"] == "rule":
                yield it
            else:
                yield from self._rules_of(it)

    def _field(self, r: dict) -> "advsearch.Field":
        lbl = r["field"].get()
        return self.fields[self.labels.index(lbl)] if lbl in self.labels else self.fields[0]

    def _field_changed(self, r: dict, op: Optional[str] = None) -> None:
        f = self._field(r)
        ops = advsearch.OPS[f.type]
        r["obox"].configure(values=[lbl for _o, lbl in ops])
        code = op if op in dict(ops) else ops[0][0]
        r["op"].set(dict(ops)[code])
        if f.type == "choice":
            r["val"].configure(values=[lbl for _v, lbl in f.choices], state="readonly")
            r["value"].set(f.choices[0][1])
        elif f.type == "tag":
            r["val"].configure(values=self.app.known_tags(), state="normal")
            r["value"].set("")
        else:
            r["val"].configure(values=(), state="normal")
            r["value"].set("")
        r["unit"].configure(text=f.unit)
        self._op_changed(r)

    def _op_code(self, r: dict) -> str:
        f = self._field(r)
        return next((o for o, lbl in advsearch.OPS[f.type] if lbl == r["op"].get()), advsearch.OPS[f.type][0][0])

    def _op_changed(self, r: dict) -> None:
        code = self._op_code(r)
        f = self._field(r)
        for w in (r["and_lbl"], r["val2"], r["unit"]):
            w.pack_forget()
        if code in advsearch.NO_VALUE_OPS:
            r["val"].pack_forget()
            return
        if not r["val"].winfo_ismapped():
            r["val"].pack(side="left", padx=(SPACE_S, 0), fill="x", expand=True, after=r["obox"])
        last = r["val"]
        if code == "between":
            r["and_lbl"].pack(side="left", padx=(SPACE_S, 0), after=r["val"])
            r["val2"].pack(side="left", padx=(SPACE_S, 0), after=r["and_lbl"])
            last = r["val2"]
        if f.unit:
            r["unit"].pack(side="left", padx=(SPACE_XS, 0), after=last)

    def criteria(self) -> dict:
        return self._group_criteria(self.root_group)

    def _group_criteria(self, g: dict) -> dict:
        rules = []
        for r in g["items"]:
            if r["kind"] == "group":
                sub = self._group_criteria(r)
                if sub["rules"]:
                    rules.append(sub)
                continue
            f = self._field(r)
            code = self._op_code(r)
            rule = {"field": f.name, "op": code}
            if code not in advsearch.NO_VALUE_OPS:
                v = r["value"].get().strip()
                if f.type == "choice":
                    v = next((c for c, lbl in f.choices if lbl == v), v)
                rule["value"] = v
                if code == "between":
                    rule["value2"] = r["value2"].get().strip()
            rules.append(rule)
        return {"match": g["match"].get(), "rules": rules}

    def reset(self) -> None:
        self.load({"match": "all", "rules": [{"field": "filename", "op": "contains"}]})
        self.result_label.config(text="")

    # -- V4 : nombre de résultats en direct ---------------------------------------------
    def _schedule_count(self) -> None:
        if getattr(self, "live", None) is None or not self.win.winfo_exists():
            return
        if self._count_job is not None:
            self.win.after_cancel(self._count_job)
        self._count_job = self.win.after(700, self._count)

    def _count(self) -> None:
        self._count_job = None
        self._count_gen += 1
        gen = self._count_gen
        try:
            _compiled, work = self.app.search_job(self.criteria())
        except advsearch.CriteriaError as exc:
            self.live.config(text=str(exc)[:70])
            return
        except (sqlite3.Error, OSError) as exc:
            self.live.config(text=f"Compte impossible : {exc}")
            return
        self.live.config(text="Calcul…")

        def done(ids, error):
            if not self.win.winfo_exists() or gen != self._count_gen:
                return
            if error is not None:
                self.live.config(text="Compte impossible")
            else:
                self.live.config(text=plural(len(ids), "photo correspond", "photos correspondent"))
        self.app._run_background(work, done)

    # -- actions -------------------------------------------------------------------
    def refresh_coverage(self) -> None:
        total, analysed, with_exif = self.app.metadata_coverage()
        if total == 0:
            self.coverage.config(text="Aucune photo dans la source courante.")
        elif analysed < total:
            self.coverage.config(text=f"Métadonnées analysées : {format_count(analysed)} sur {format_count(total)} "
                                      "photos. Les critères marqués « Photo » (appareil, dimensions, ISO, GPS…) "
                                      "ne peuvent retenir que des photos analysées.")
        else:
            self.coverage.config(text=f"Métadonnées analysées pour les {format_count(total)} photos "
                                      f"({format_count(with_exif)} avec EXIF).")

    def _analyze(self) -> None:
        self.app.analyze_metadata(parent=self.win, done=lambda: self.win.winfo_exists() and self.refresh_coverage())

    def apply(self) -> None:
        crit = self.criteria()
        try:
            advsearch.compile_criteria(crit, self.dialect, self.app.annotation_source())
        except advsearch.CriteriaError as exc:
            messagebox.showwarning("Recherche avancée", str(exc), parent=self.win)
            return
        self.result_label.config(text="Recherche en cours…")
        self.app.run_advanced_search(crit, title="Recherche avancée",
                                     done=lambda n, warns: self.win.winfo_exists() and self.result_label.config(
                                         text=f"{plural(n, 'photo trouvée', 'photos trouvées')}"
                                              + (f" — {warns[0]}" if warns else "")))

    def _fill_saved(self) -> None:
        m = self.saved_menu
        m.delete(0, "end")
        saved = self.app.collections.searches()
        if not saved:
            m.add_command(label="(aucune recherche enregistrée)", state="disabled")
        for sid, name, crit in saved:
            m.add_command(label=name, command=lambda c=crit: self.load(c))
        if saved:
            m.add_separator()
            sub = tk.Menu(m, tearoff=False)
            for sid, name, _c in saved:
                sub.add_command(label=name, command=lambda i=sid, n=name: self._delete_saved(i, n))
            m.add_cascade(label="Supprimer", menu=sub)

    def _delete_saved(self, sid: int, name: str) -> None:
        if messagebox.askyesno("Supprimer", f"Supprimer la recherche enregistrée « {name} » ?", parent=self.win):
            self.app.collections.delete_search(sid)
            self.app.refresh_smart_entries()

    def _validated(self) -> Optional[dict]:
        crit = self.criteria()
        try:
            advsearch.compile_criteria(crit, self.dialect, self.app.annotation_source())
        except advsearch.CriteriaError as exc:
            messagebox.showwarning("Recherche avancée", str(exc), parent=self.win)
            return None
        return crit

    def save_search(self) -> None:
        crit = self._validated()
        if crit is None:
            return
        d = TextDialog(self.app, self.win, "Enregistrer la recherche", "Enregistrer la recherche",
                       "Nom de la recherche", advsearch.describe(crit)[:60], icon="search", ok_text="Enregistrer")
        if d.result:
            self.app.collections.save_search(d.result, crit)
            self.app.refresh_smart_entries()
            self.app._set_status(f"Recherche « {d.result} » enregistrée.")

    def create_smart(self) -> None:
        crit = self._validated()
        if crit is None:
            return
        d = TextDialog(self.app, self.win, "Collection intelligente", "Créer une collection intelligente",
                       "Nom de la collection", advsearch.describe(crit)[:60], icon="smart", ok_text="Créer")
        if d.result:
            self.app.collections.create(d.result, "smart", crit)
            self.app.refresh_smart_entries()
            self.app._set_status(f"Collection intelligente « {d.result} » créée : elle se met à jour à chaque ouverture.")

    def save_smart(self) -> None:
        crit = self._validated()
        if crit is None:
            return
        self.app.collections.set_criteria(self.smart_id, crit)
        self.app.refresh_smart_entries()
        self.win.destroy()
        self.app.open_smart(self.smart_id)


SCOPE_LABELS = (("selection", "La sélection"), ("view", "La vue affichée"), ("source", "Toute la source"))


class ExportDialog(_Dialog):
    """Export des métadonnées en CSV ou JSON."""

    def __init__(self, app: "MainWindow", parent, scope: str = ""):
        super().__init__(app, parent, "Exporter les métadonnées — iphotor", "Exporter les métadonnées",
                         "CSV (tableur) ou JSON. Le fichier est écrit uniquement à l'emplacement choisi.",
                         icon="file")
        b = self.body
        ttk.Label(b, text="PHOTOS À EXPORTER", style="Section.TLabel").pack(anchor="w")
        self.scope = tk.StringVar(value=scope or ("selection" if app.selection else "view"))
        row = ttk.Frame(b, style="Panel.TFrame")
        row.pack(anchor="w", pady=(SPACE_XS, SPACE_M))
        for code, label in SCOPE_LABELS:
            n = app.scope_count(code)
            rb = ttk.Radiobutton(row, text=f"{label} ({format_count(n)})", value=code, variable=self.scope)
            rb.pack(side="left", padx=(0, SPACE_L))
            if n == 0:
                rb.state(["disabled"])
        ttk.Label(b, text="FORMAT", style="Section.TLabel").pack(anchor="w")
        self.fmt = tk.StringVar(value="csv")
        row = ttk.Frame(b, style="Panel.TFrame")
        row.pack(anchor="w", pady=(SPACE_XS, SPACE_M))
        ttk.Radiobutton(row, text="CSV (séparateur « ; », UTF-8)", value="csv", variable=self.fmt).pack(side="left")
        ttk.Radiobutton(row, text="JSON", value="json", variable=self.fmt).pack(side="left", padx=(SPACE_L, 0))
        ttk.Radiobutton(row, text="Galerie HTML (page + images réduites)", value="html",
                        variable=self.fmt).pack(side="left", padx=(SPACE_L, 0))
        hdr = ttk.Frame(b, style="Panel.TFrame")
        hdr.pack(fill="x")
        ttk.Label(hdr, text="CHAMPS", style="Section.TLabel").pack(side="left")
        ttk.Button(hdr, text="Aucun", style="Ghost.TButton", command=lambda: self._all(False)).pack(side="right")
        ttk.Button(hdr, text="Tous", style="Ghost.TButton", command=lambda: self._all(True)).pack(side="right")
        grid = ttk.Frame(b, style="Panel.TFrame")
        grid.pack(fill="x", pady=(SPACE_XS, 0))
        self.vars = {}
        for i, (key, label) in enumerate(mexport.FIELDS):
            v = tk.BooleanVar(value=True)
            self.vars[key] = v
            ttk.Checkbutton(grid, text=label, variable=v).grid(row=i // 3, column=i % 3, sticky="w", padx=(0, SPACE_L))
        ttk.Label(b, text="Les champs EXIF ne sont remplis que pour les photos dont les métadonnées ont été "
                          "analysées (Outils › Analyser les métadonnées).", style="Small.TLabel",
                  wraplength=px(560), justify="left").pack(anchor="w", pady=(SPACE_M, 0))
        self.buttons("Exporter…", self.ok)
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self._grab()

    def _all(self, on: bool) -> None:
        for v in self.vars.values():
            v.set(on)

    def ok(self) -> None:
        fields = [k for k, _ in mexport.FIELDS if self.vars[k].get()]
        if not fields:
            messagebox.showwarning("Export", "Choisissez au moins un champ.", parent=self.win)
            return
        fmt = self.fmt.get()
        start = self.app.settings.copy_dest if os.path.isdir(self.app.settings.copy_dest or "") else os.path.expanduser("~")
        if fmt == "html":
            folder = filedialog.askdirectory(parent=self.win, title="Dossier où créer la galerie", initialdir=start,
                                             mustexist=True)
            if not folder:
                return
            dest = unique_path(folder, "Galerie iphotor " + _dt.datetime.now().strftime("%Y-%m-%d %Hh%M"))
            try:
                storage.assert_outside(dest, self.app._protected_roots())
            except PermissionError as exc:
                messagebox.showerror("Export impossible", str(exc), parent=self.win)
                return
            scope = self.scope.get()
            self.win.destroy()
            self.app.export_gallery(scope, dest)
            return
        path = filedialog.asksaveasfilename(parent=self.win, title="Fichier d'export", initialdir=start,
                                            initialfile=f"iphotor-metadonnees.{fmt}", defaultextension=f".{fmt}",
                                            filetypes=[("CSV", "*.csv")] if fmt == "csv" else [("JSON", "*.json")])
        if not path:
            return
        try:
            mexport.check_destination(path, self.app._protected_roots())
        except (OSError, ValueError) as exc:
            messagebox.showerror("Export impossible", str(exc), parent=self.win)
            return
        scope = self.scope.get()
        self.win.destroy()
        self.app.export_metadata(scope, fmt, fields, path)


class CloudCanvas:
    """Nuage cliquable (2.9) : des étiquettes de tailles variées, disposées en lignes qui passent à la ligne."""

    def __init__(self, parent, app: "MainWindow", on_click: Callable, on_hover: Callable):
        self.app = app
        self.on_click, self.on_hover = on_click, on_hover
        self.frame = ttk.Frame(parent, style="Bg.TFrame")
        self.canvas = tk.Canvas(self.frame, bg=COLORS["bg"], highlightthickness=0, yscrollincrement=px(20))
        sb = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview, style="Grid.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.items: list[dict] = []
        self.message = ""
        self._fonts: dict = {}
        self._job = None
        self._width = 0
        self._hover: Optional[int] = None
        c = self.canvas
        c.bind("<Configure>", self._on_configure)
        c.bind("<Button-4>", lambda e: c.yview_scroll(-3, "units"))
        c.bind("<Button-5>", lambda e: c.yview_scroll(3, "units"))
        c.bind("<MouseWheel>", lambda e: c.yview_scroll(-3 if e.delta > 0 else 3, "units"))
        c.tag_bind("item", "<Enter>", self._enter)
        c.tag_bind("item", "<Leave>", self._leave)
        c.tag_bind("item", "<Button-1>", self._click)

    def _font(self, size: int, bold: bool):
        key = (size, bold)
        f = self._fonts.get(key)
        if f is None:
            f = self._fonts[key] = tkfont.Font(root=self.app.root, family=self.app.fonts["family"], size=size,
                                               weight="bold" if bold else "normal")
        return f

    def set_items(self, items: list[dict], message: str = "") -> None:
        """items : dictionnaires text, size (points), color (rôle de COLORS), boxed, bold."""
        self.items = items
        self.message = message
        self._hover = None
        self.canvas.yview_moveto(0)
        self.redraw()

    def _on_configure(self, event) -> None:
        if abs(event.width - self._width) < 2:
            return
        if self._job is not None:
            self.canvas.after_cancel(self._job)
        self._job = self.canvas.after(60, self.redraw)

    def _index(self) -> Optional[int]:
        for t in self.canvas.gettags("current"):
            if t.startswith("i") and t[1:].isdigit():
                return int(t[1:])
        return None

    def _enter(self, _e=None) -> None:
        i = self._index()
        if i is None:
            return
        self._hover = i
        self.canvas.itemconfigure(f"t{i}", fill=COLORS["accent_hover"])
        self.canvas.itemconfigure(f"b{i}", outline=COLORS["accent"])
        self.canvas.configure(cursor="hand2")
        self.on_hover(self.items[i])

    def _leave(self, _e=None) -> None:
        i = self._hover
        if i is not None and i < len(self.items):
            self.canvas.itemconfigure(f"t{i}", fill=COLORS[self.items[i]["color"]])
            self.canvas.itemconfigure(f"b{i}", outline=COLORS["card_border"])
        self._hover = None
        self.canvas.configure(cursor="")
        self.on_hover(None)

    def _click(self, _e=None) -> None:
        i = self._index()
        if i is not None:
            self.on_click(self.items[i])

    def redraw(self) -> None:
        self._job = None
        c = self.canvas
        W = c.winfo_width()
        if W < 50:
            return
        self._width = W
        c.delete("all")
        pad, gx, gy, bx, by = px(20), px(16), px(12), px(12), px(5)
        if not self.items:
            c.create_text(W // 2, px(60), text=self.message or "Rien à afficher.", fill=COLORS["muted"],
                          font=self.app.font, width=W - 2 * pad, justify="center", anchor="n")
            c.configure(scrollregion=(0, 0, W, px(120)))
            return
        # 1. mesure et répartition en lignes
        rows, row, x = [], [], pad
        for i, it in enumerate(self.items):
            f = self._font(it["size"], it.get("bold", False))
            tw, th = f.measure(it["text"]), f.metrics("linespace")
            w = tw + (2 * bx if it.get("boxed") else 0)
            h = th + (2 * by if it.get("boxed") else 0)
            if row and x + w > W - pad:
                rows.append(row)
                row, x = [], pad
            row.append((i, it, f, w, h))
            x += w + gx
        if row:
            rows.append(row)
        # 2. dessin, chaque étiquette centrée verticalement dans sa ligne
        y = pad
        for row in rows:
            rh = max(h for *_r, h in row)
            x = pad
            for i, it, f, w, h in row:
                top = y + (rh - h) / 2
                if it.get("boxed"):
                    c.create_rectangle(x, top, x + w, top + h, fill=COLORS["panel"], outline=COLORS["card_border"],
                                       tags=("item", f"i{i}", f"b{i}"))
                    c.create_text(x + bx, top + by, text=it["text"], anchor="nw", font=f, fill=COLORS[it["color"]],
                                  tags=("item", f"i{i}", f"t{i}"))
                else:
                    c.create_text(x, top, text=it["text"], anchor="nw", font=f, fill=COLORS[it["color"]],
                                  tags=("item", f"i{i}", f"t{i}"))
                x += w + gx
            y += rh + gy
        c.configure(scrollregion=(0, 0, W, y + pad))


class NuagesWindow:
    """Nuages de mots-clés (titres, événements, tags) et de commentaires (2.9).

    Les données viennent de iphotorlib.nuages (fichier nuages.sqlite3 du cache, reconstruit quand l'index
    change) et des tags. Un clic sur une étiquette affiche ses photos dans la grille principale.
    """

    MAX_TERMS = 500
    MAX_COMMENTS = 400
    SORTS = ("Fréquence", "Ordre alphabétique")

    def __init__(self, app: "MainWindow"):
        self.app = app
        self.terms: dict = {}
        self.comments: list = []
        self.store = ""
        # V4 : gabarit commun
        self.sw = sw = StudioWindow(app, "nuages", "Nuages", "Nuages de mots-clés et de commentaires", "hash",
                                    (1200, 820), (760, 480), subtitle="Préparation des nuages…")
        self.win, self.sub = sw.win, sw.sub
        sw.footer("Cliquez sur un mot ou un commentaire pour afficher ses photos.")
        self.hint = sw.hint
        nb = ttk.Notebook(sw.body)
        nb.pack(fill="both", expand=True, padx=SPACE_L, pady=(SPACE_M, 0))
        self.tabs = {}
        for key, label in (("terms", "Mots-clés et tags"), ("comments", "Commentaires")):
            page = ttk.Frame(nb, style="Bg.TFrame")
            nb.add(page, text=f"  {label}  ")
            bar = ttk.Frame(page, style="Bg.TFrame", padding=(SPACE_M, SPACE_M, SPACE_M, SPACE_S))
            bar.pack(fill="x")
            ttk.Label(bar, text="Filtrer", style="Muted.TLabel").pack(side="left", padx=(0, SPACE_S))
            var = tk.StringVar()
            entry = ttk.Entry(bar, textvariable=var, width=30)
            entry.pack(side="left")
            ttk.Label(bar, text="Trier par", style="Muted.TLabel").pack(side="left", padx=(SPACE_L, SPACE_S))
            sort = ttk.Combobox(bar, state="readonly", width=20, values=self.SORTS)
            sort.set(self.SORTS[0])
            sort.pack(side="left")
            count = ttk.Label(bar, text="", style="Muted.TLabel")
            count.pack(side="right")
            cloud = CloudCanvas(page, app, lambda it, k=key: self._open(k, it), self._hover)
            cloud.frame.pack(fill="both", expand=True)
            self.tabs[key] = {"var": var, "sort": sort, "count": count, "cloud": cloud}
            var.trace_add("write", lambda *_a, k=key: self._schedule(k))
            sort.bind("<<ComboboxSelected>>", lambda e, k=key, s=sort: (s.selection_clear(), self.refresh(k)))
        self._jobs: dict = {}
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        for t in self.tabs.values():
            t["cloud"].set_items([], "Préparation des nuages…")
        app.cloud_data(self._loaded)

    def _loaded(self, result, error) -> None:
        if not self.win.winfo_exists():
            return
        if error is not None:
            self.sub.config(text=f"Les nuages n'ont pas pu être préparés : {error}")
            for t in self.tabs.values():
                t["cloud"].set_items([], "Les nuages n'ont pas pu être préparés.")
            return
        self.terms, self.comments, self.store, built = result
        n_tags = sum(1 for t in self.terms.values() if t.sources - {"mot"})
        parts = [f"{format_count(len(self.terms))} mots-clés et tags (dont {format_count(n_tags)} tags)",
                 f"{format_count(len(self.comments))} commentaires différents"]
        self.sub.config(text="   ·   ".join(parts) + f"\nCommentaires enregistrés dans {self.store}"
                        + (" (mis à jour)" if built else ""))
        self.refresh("terms")
        self.refresh("comments")

    def _schedule(self, key: str) -> None:
        job = self._jobs.get(key)
        if job is not None:
            self.win.after_cancel(job)
        self._jobs[key] = self.win.after(250, lambda: self.refresh(key))

    def refresh(self, key: str) -> None:
        self._jobs.pop(key, None)
        tab = self.tabs[key]
        q = nuageslib.normalize(tab["var"].get().strip())
        alpha = tab["sort"].get() == self.SORTS[1]
        if key == "terms":
            pool = [t for t in self.terms.values() if t.count and (not q or q in t.norm)]
            total = len(pool)
            pool.sort(key=lambda t: (-t.count, t.norm))
            shown = pool[:self.MAX_TERMS]
            if alpha:
                shown.sort(key=lambda t: t.norm)
            counts = [t.count for t in shown] or [1]
            lo, hi = min(counts), max(counts)
            items = []
            for t in shown:
                w = nuageslib.weight(t.count, lo, hi)
                color = "accent" if "tag" in t.sources else ("video" if "mot-clé Apple" in t.sources else "text")
                items.append({"text": t.label, "size": int(round(9 + w * 15)), "bold": w > 0.55, "color": color,
                              "data": t})
            what = "mots-clés"
            limit = self.MAX_TERMS
        else:
            pool = [cm for cm in self.comments if not q or q in nuageslib.normalize(cm.text)]
            total = len(pool)
            pool.sort(key=lambda cm: (-cm.count, nuageslib.normalize(cm.text)))
            shown = pool[:self.MAX_COMMENTS]
            if alpha:
                shown.sort(key=lambda cm: nuageslib.normalize(cm.text))
            counts = [cm.count for cm in shown] or [1]
            lo, hi = min(counts), max(counts)
            items = []
            for cm in shown:
                w = nuageslib.weight(cm.count, lo, hi)
                text = cm.text if len(cm.text) <= 70 else cm.text[:68].rstrip() + "…"
                items.append({"text": f"{text}   {format_count(cm.count)}", "size": int(round(9 + w * 5)),
                              "bold": False, "color": "text", "boxed": True, "data": cm})
            what = "commentaires"
            limit = self.MAX_COMMENTS
        msg = "Aucun résultat pour ce filtre." if q else f"Aucun {what[:-1]} dans cette bibliothèque."
        tab["cloud"].set_items(items, msg)
        if total > limit:
            tab["count"].config(text=f"{format_count(len(items))} {what} les plus fréquents sur {format_count(total)}")
        else:
            tab["count"].config(text=f"{format_count(total)} {what}")

    def _hover(self, item) -> None:
        if item is None:
            self.hint.config(text="Cliquez sur un mot ou un commentaire pour afficher ses photos.")
            return
        d = item["data"]
        if isinstance(d, nuageslib.Term):
            src = ", ".join(sorted(d.sources))
            self.hint.config(text=f"{d.label} — {plural(d.count, 'photo')} ({src})")
        else:
            self.hint.config(text=f"{plural(d.count, 'photo')} — « {d.text} »")

    def _open(self, key: str, item) -> None:
        d = item["data"]
        try:
            if key == "terms":
                ids = sorted(d.ids)
                label = d.label
                self.app.show_ids(ids, f"Mot-clé : {label}", tree_label=f"Nuage : {label}",
                                  desc=f"titres, événements et tags contenant « {label} »")
            else:
                ids = nuageslib.comment_photo_ids(self.store, d.id)
                short = d.text if len(d.text) <= 40 else d.text[:38].rstrip() + "…"
                self.app.show_ids(ids, "Commentaire", tree_label=f"Nuage : {short}", desc=f"« {d.text} »")
        except (sqlite3.Error, OSError) as exc:
            messagebox.showerror("Nuages", f"Impossible d'afficher ces photos :\n{exc}", parent=self.win)
            return
        self.app._set_status(f"{plural(len(ids), 'photo')} affichée(s) depuis le nuage.")


def mix_color(c1: str, c2: str, t: float) -> str:
    """Couleur entre c1 (t = 0) et c2 (t = 1)."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def fit_text(font, text: str, width: float) -> str:
    """Texte tronqué (avec « … ») pour tenir dans `width` pixels."""
    text = str(text)
    if width <= 0:
        return ""
    if font.measure(text) <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.measure(text[:mid].rstrip() + "…") <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "…"


class StatsWindow:
    """Statistiques photographiques (2.10) : tableau de bord en cartes, lisible à toute échelle.

    Tout est mesuré d'après les polices (colonnes de libellés et de valeurs de largeur fixe, libellés
    tronqués avec infobulle). Un clic sur une barre, une case ou un indicateur filtre tout l'écran
    (filtres cumulables, en tête de page) ; « Voir ces photos » les affiche dans la grille.
    """

    def __init__(self, app: "MainWindow"):
        self.app = app
        self.base: Optional[dict] = None       # statistiques de toute la portée
        self.stats: Optional[dict] = None      # statistiques affichées (filtrées)
        self.filters: list = []                # (facette, valeur, libellé)
        self._hits: dict = {}
        self._render_job = None
        # V4 : gabarit commun (en-tête, actions, taille mémorisée)
        self.sw = sw = StudioWindow(app, "stats", "Statistiques", "Statistiques", "chart", (1400, 900), (760, 480))
        self.win, self.sub, head = sw.win, sw.sub, sw.actions
        self.scope = tk.StringVar(value="source")
        box = ttk.Combobox(head, state="readonly", width=22,
                           values=[lbl for code, lbl in SCOPE_LABELS if app.scope_count(code)])
        box.set("Toute la source")
        sw.place(box, padx=(0, 0))
        box.bind("<<ComboboxSelected>>", lambda e: (box.selection_clear(), self.compute(
            next(c for c, l in SCOPE_LABELS if l == box.get()))))
        sw.label("Portée")
        self.analyse_btn = sw.action("Analyser…", self.analyse, icon="refresh",
                                     tip="Analyser les métadonnées (EXIF, GPS, dimensions) des photos "
                                         "qui ne le sont pas encore")
        self.analyse_tip = self.analyse_btn.tip
        sw.action("Exporter…", self.export, icon="file")
        self.log_var = tk.BooleanVar(value=False)
        sw.place(ttk.Checkbutton(head, text="Échelle logarithmique", variable=self.log_var,
                                 command=lambda: self.stats and self.render(self.stats)), padx=(0, SPACE_L))
        # V4 : filtres visibles (période, appareil, format, lieu), en plus du clic sur les graphiques ;
        # ils alimentent les mêmes filtres que les clics (puces en haut de l'écran).
        self.fbar = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, 0, SPACE_XL, SPACE_M))
        self.fbar.pack(fill="x", before=sw.sep)
        self._fboxes: dict = {}
        for i, (key, label, width) in enumerate((("year", "Année", 8), ("camera", "Appareil", 24),
                                                 ("ext", "Format", 9), ("place", "Lieu", 22))):
            ttk.Label(self.fbar, text=label, style="Muted.TLabel").pack(side="left",
                                                                        padx=(0 if i == 0 else SPACE_L, SPACE_S))
            cb = ttk.Combobox(self.fbar, state="disabled", width=width, values=())
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda e, k=key, cb=cb: (cb.selection_clear(), self._pick_filter(k, cb)))
            self._fboxes[key] = (cb, {})
        self.btn_all = ttk.Button(self.fbar, text="Tout afficher", style="Ghost.TButton",
                                  command=lambda: self._remove_filter(None))
        self.btn_all.pack(side="left", padx=(SPACE_L, 0))
        frame = sw.body
        self.canvas = tk.Canvas(frame, bg=COLORS["bg"], highlightthickness=0)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.canvas.yview, style="Grid.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=sb.set, yscrollincrement=px(20))
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        c = self.canvas
        for seq, d in (("<Button-4>", -3), ("<Button-5>", 3)):
            c.bind(seq, lambda e, d=d: c.yview_scroll(d, "units"))
        c.bind("<MouseWheel>", lambda e: c.yview_scroll(-3 if e.delta > 0 else 3, "units"))
        c.bind("<Configure>", lambda e: self._schedule_render())
        c.tag_bind("hit", "<Enter>", self._hit_enter)
        c.tag_bind("hit", "<Motion>", self._hit_motion)
        c.tag_bind("hit", "<Leave>", self._hit_leave)
        c.tag_bind("hit", "<Button-1>", self._hit_click)
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self.compute("source")

    # -- calcul -----------------------------------------------------------------------------------
    def _message(self, text: str, error: bool = False) -> None:
        self.canvas.delete("all")
        self.canvas.create_text(px(30), px(30), text=text, anchor="nw", font=self.app.font_big,
                                fill=COLORS["missing"] if error else COLORS["muted"])

    def compute(self, scope: str) -> None:
        self.scope.set(scope)
        self.filters = []
        self._message("Calcul des statistiques…")
        t0 = time.time()

        def done(result, error):
            if not self.win.winfo_exists():
                return
            if error is not None:
                self._message(f"Calcul impossible : {error}", error=True)
                return
            self.base = self.stats = result
            self._fill_filter_bar(result)
            self.sub.config(text=f"{dict(SCOPE_LABELS)[scope]} — calculées en {time.time() - t0:.1f} s à partir de "
                                 "l'index local (aucun fichier relu). Cliquez sur une barre, une case ou un "
                                 "indicateur pour filtrer tout l'écran.")
            pending = result["extra"].get("pending", 0)
            self.analyse_btn.config(text=f"Analyser ({format_count(pending)} à faire)…" if pending else "Analyser…")
            self.analyse_tip.text = (
                f"Lit les EXIF, le GPS et les dimensions des {plural(pending, 'photo')} pas encore analysées "
                "(lecture seule), puis recalcule toutes les statistiques." if pending else
                "Toutes les photos sont analysées : une nouvelle analyse ne relit que les fichiers modifiés.")
            self.render(result)

        self.app.compute_stats(scope, done)

    def analyse(self) -> None:
        self.app.analyze_metadata(parent=self.win, done=lambda: self.compute(self.scope.get()))

    def _apply_filters(self) -> None:
        base = self.base
        if base is None:
            return
        if not self.filters:
            self.stats = base
            self.render(base)
            return
        flt = [(k, v) for k, v, _l in self.filters]
        recs = base["_records"]

        def work():
            sub = [r for r in recs if statlib.matches(r, flt)]
            res = statlib.compute(sub, base["extra"], base["_suspect"])
            res["_subset"] = sub
            return res

        def done(result, error):
            if not self.win.winfo_exists():
                return
            if error is not None:
                self._message(f"Calcul impossible : {error}", error=True)
                return
            self.stats = result
            self.render(result)
        self._run(work, done)

    def _run(self, work, done) -> None:
        self.app._run_background(work, done)

    def _filtered_photos(self) -> list:
        s, base = self.stats, self.base
        if s is None or base is None:
            return []
        recs = s.get("_subset", base["_records"])
        photos = base["_photos"]
        return [photos[r["_i"]] for r in recs]

    def show_in_grid(self, photos: Optional[list] = None, title: str = "") -> None:
        photos = self._filtered_photos() if photos is None else photos
        if not photos:
            return
        app = self.app
        if app.mode == MODE_LIBRARY:
            ids = [p.id for p in photos]
        else:
            pos = {id(ph): i for i, ph in enumerate(app.folder.photos)}
            ids = [pos[id(ph)] for ph in photos if id(ph) in pos]
        desc = " · ".join(lbl for _k, _v, lbl in self.filters)
        app.show_ids(ids, title or "Statistiques", desc=desc)
        app.root.lift()

    # -- export -----------------------------------------------------------------------------------
    def export(self) -> None:
        s = self.stats
        if s is None:
            return
        name = os.path.basename(self.app.library.root or self.app.folder.root or "") or "photothèque"
        path = filedialog.asksaveasfilename(
            parent=self.win, title="Exporter les statistiques", initialfile=f"statistiques-{name}.md",
            defaultextension=".md", filetypes=[("Markdown", "*.md"), ("CSV", "*.csv"), ("JSON", "*.json")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        fmt = {".csv": "csv", ".json": "json"}.get(ext, "md")
        title = f"Statistiques — {name} — {dict(SCOPE_LABELS)[self.scope.get()]}"
        if self.filters:
            title += " — " + ", ".join(lbl for _k, _v, lbl in self.filters)
        try:
            mexport.check_destination(path, self.app._protected_roots())
            tmp = path + ".part"
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(statlib.export_text(s, fmt, title))
            os.replace(tmp, path)
        except (OSError, ValueError, PermissionError) as exc:
            messagebox.showerror("Export", f"Export impossible :\n{exc}", parent=self.win)
            return
        self.app._set_status(f"Statistiques exportées dans {safe_text(path)}")
        messagebox.showinfo("Export terminé", f"Instantané des statistiques enregistré dans :\n{safe_text(path)}",
                            parent=self.win)

    # -- zones cliquables et infobulles -------------------------------------------------------------
    def _new_hit(self, flt: list, tip: str) -> str:
        n = len(self._hits)
        self._hits[n] = (flt, tip)
        return f"h{n}"

    def _hit_of(self) -> Optional[int]:
        for t in self.canvas.gettags("current"):
            if t.startswith("h") and t[1:].isdigit():
                return int(t[1:])
        return None

    def _hit_enter(self, e) -> None:
        n = self._hit_of()
        if n is None:
            return
        self.canvas.configure(cursor="hand2" if self._hits[n][0] else "")
        self.canvas.itemconfigure(f"bg{n}", fill=COLORS["accent_soft"])
        self._show_tip(e, self._hits[n][1])

    def _hit_motion(self, e) -> None:
        n = self._hit_of()
        if n is not None:
            self._show_tip(e, self._hits[n][1])

    def _hit_leave(self, _e) -> None:
        self.canvas.configure(cursor="")
        self.canvas.itemconfigure("rowbg", fill=COLORS["card"])
        self.canvas.delete("tip")

    def _show_tip(self, e, text: str) -> None:
        c = self.canvas
        c.delete("tip")
        if not text:
            return
        f = self.app.fonts["small"]
        x, y = c.canvasx(e.x) + px(16), c.canvasy(e.y) + px(18)
        t = c.create_text(x + px(10), y + px(7), text=text, anchor="nw", font=f, fill=COLORS["panel"],
                          width=px(520), tags=("tip",))
        x0, y0, x1, y1 = c.bbox(t)
        w = c.winfo_width()
        if x1 + px(10) > c.canvasx(w):                 # bulle à gauche du pointeur si elle déborde
            dx = (x1 + px(10)) - c.canvasx(w) + px(4)
            c.move(t, -dx, 0)
            x0, x1 = x0 - dx, x1 - dx
        bg = self._round_rect(x0 - px(10), y0 - px(7), x1 + px(10), y1 + px(7), px(8), fill=COLORS["text"],
                              outline="", tags=("tip",))
        c.tag_raise(t, bg)

    def _hit_click(self, _e) -> None:
        n = self._hit_of()
        if n is None:
            return
        flt, _tip = self._hits[n]
        if not flt:
            return
        if flt[0][0] == "action":
            flt[0][1]()
            return
        if flt[0][0] == "file":
            recs = self.stats.get("_subset", self.base["_records"])
            self.show_in_grid([self.base["_photos"][recs[flt[0][1]]["_i"]]], "Statistiques : fichier")
            return
        for k, v in flt:
            label = self._chip_label(k, v)
            self.filters = [f for f in self.filters if f[0] != k] + [(k, v, label)]
        self.canvas.yview_moveto(0)
        self._message("Filtrage…")
        self._apply_filters()

    def _chip_label(self, k: str, v) -> str:
        name = statlib.FACET_NAMES.get(k, k)
        if v is None:
            return f"{name} : aucune"
        if k == "month":
            v = statlib.MONTHS_LONG[v - 1]
        elif k == "weekday":
            v = statlib.WEEKDAYS_LONG[v]
        elif k == "hour":
            v = f"{v} h – {v + 1} h"
        elif k == "raw":
            return "Fichiers RAW"
        elif v == "oui":
            return name
        return f"{name} : {v}"

    ALL = "Toutes"

    def _fill_filter_bar(self, base: dict) -> None:
        """Valeurs des listes de filtres, tirées des statistiques de toute la portée."""
        ch = base["charts"]
        sources = {"year": [r for r in ch["years"] if r["value"]], "camera": ch["cameras"],
                   "ext": ch["ext_photos"] + ch["ext_videos"], "place": ch["places"]}
        for key, rows in sources.items():
            cb, mapping = self._fboxes[key]
            mapping.clear()
            for r in rows:
                if r.get("flt"):
                    mapping[r["label"]] = r["flt"][0][1]
            if mapping:
                cb.configure(values=[self.ALL] + list(mapping), state="readonly")
                cb.set(self.ALL)
            else:
                cb.configure(values=(), state="disabled")
                cb.set("aucun" if key == "place" else "—")

    def _pick_filter(self, k: str, cb) -> None:
        label = cb.get()
        mapping = self._fboxes[k][1]
        if label not in mapping:
            self._remove_filter(k)
            return
        v = mapping[label]
        self.filters = [f for f in self.filters if f[0] != k] + [(k, v, self._chip_label(k, v))]
        self.canvas.yview_moveto(0)
        self._message("Filtrage…")
        self._apply_filters()

    def _sync_filter_bar(self) -> None:
        current = {k: v for k, v, _l in self.filters}
        for key, (cb, mapping) in self._fboxes.items():
            if not mapping:
                continue
            v = current.get(key)
            label = next((lbl for lbl, val in mapping.items() if val == v), None) if key in current else None
            cb.set(label or self.ALL)
        self.btn_all.state(["!disabled"] if self.filters else ["disabled"])

    def _remove_filter(self, k: Optional[str]) -> None:
        self.filters = [] if k is None else [f for f in self.filters if f[0] != k]
        self._apply_filters()

    # -- dessin ----------------------------------------------------------------------------------------
    def _round_rect(self, x0, y0, x1, y1, r, **kw):
        r = max(1, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
        pts = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y0 + r, x1, y1 - r,
               x1, y1 - r, x1, y1, x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
               x0, y1 - r, x0, y0 + r, x0, y0 + r, x0, y0]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _schedule_render(self) -> None:
        if self._render_job is not None:
            self.win.after_cancel(self._render_job)
        self._render_job = self.win.after(80, lambda: self.stats and self.render(self.stats))

    def _fmt(self, v, unit: str) -> str:
        return statlib.format_bytes(v) if unit == "bytes" else format_count(v)

    def _pct(self, v, total) -> str:
        if not total:
            return ""
        p = 100.0 * v / total
        return (f"{p:.1f} %" if p < 10 else f"{p:.0f} %").replace(".", ",")

    def render(self, s: dict) -> None:
        self._render_job = None
        c = self.canvas
        c.delete("all")
        self._hits = {}
        self._sync_filter_bar()
        f = self.app.fonts
        self.ls = f["small"].metrics("linespace")
        self.row_h = self.ls + px(8)
        self.pad, self.gap, self.cpad = px(24), px(18), px(18)
        W = max(px(700), c.winfo_width())
        x, w = self.pad, W - 2 * self.pad
        y = self.pad
        y = self._draw_filters(s, x, y, w)
        y = self._draw_kpis(s, x, y, w)
        y = self._draw_coverage(s, x, y, w)
        c.create_line(x, y, x + w, y, fill=COLORS["card_border"], width=max(1, px(1)))
        y += self.gap
        two = w >= px(1000)
        half = (w - self.gap) // 2 if two else w
        ch = s["charts"]
        acc, sec = COLORS["accent_fill"], COLORS["secondary"]
        total, size_total = s["total"], s["size_total"]

        def pair(left, right):
            nonlocal y
            if not two:
                for item in (left, right):
                    if item:
                        h = self._card(x, y, w, *item)
                        y += h + self.gap
                return
            h1 = self._card(x, y, half, *left, draw_bg=False) if left else 0
            h2 = self._card(x + half + self.gap, y, half, *right, draw_bg=False) if right else 0
            h = max(h1, h2)
            if left:
                self._card_bg(x, y, half, h)
            if right:
                self._card_bg(x + half + self.gap, y, half, h)
            y += h + self.gap

        def full(item):
            nonlocal y
            y += self._card(x, y, w, *item) + self.gap

        def section(title):
            nonlocal y
            y += px(6)
            c.create_text(x, y, text=title, anchor="nw", font=f["title"], fill=COLORS["text"])
            y += f["title"].metrics("linespace") + px(10)

        hb = lambda rows, color, unit="count", tot=None: ("hbar", rows, color, unit, tot)
        an = s["analysed"]

        def known(rows=(), n=None, before=""):
            """V4 : part des photos pour lesquelles la donnée est réellement renseignée (jamais estimée)."""
            n = sum(r["value"] for r in rows) if n is None else n
            if not an:
                return (before + " " if before else "") + "Aucune photo analysée : Analyser…"
            pct = round(100 * n / an)
            return ((before + " " if before else "")
                    + f"Renseigné pour {format_count(n)} des {format_count(an)} photos analysées ({pct} %).")
        section("Dans le temps")
        geo_note = ("Barre bleue : toutes les photos ; partie foncée : photos géolocalisées. "
                    + (f"Années isolées écartées de l'axe (dates à vérifier) : "
                       f"{', '.join(map(str, s['suspect_years']))}." if s["suspect_years"] else ""))
        full(("Photos par année", geo_note, ("vbar", ch["years"], acc, "count", px(210), sec)))
        pair(("Photos par mois (toutes années)", "", ("vbar", ch["months"], sec, "count", px(150), None)),
             ("Habitudes : jour de la semaine × heure", "Date de l'index (heure locale). Plus la case est foncée, "
                                                          "plus il y a de photos.", ("heat", s["heat"])))
        gaps = s["gaps"]
        gap_rows = [{"label": g["label"], "value": g["months"], "flt": [], "text": plural(g["months"], "mois", "mois")}
                    for g in gaps]
        pair(("Périodes sans photos (6 mois ou plus)", "Trous possibles dans l'archivage." if gaps else
              "Aucune période de 6 mois sans photo.", hb(gap_rows, COLORS["favorite"])),
             ("Lieux les plus fréquents", "Noms de lieux des bases Apple (aucun géocodage)." if ch["places"] else
              "Aucun nom de lieu dans les bases Apple : voir la carte pour les coordonnées.",
              hb(ch["places"], acc, "count", total)))
        section("Technique photo")
        pair(("Appareils les plus utilisés", "Nombre de photos.", hb(ch["cameras"], acc, "count", total)),
             ("Appareils par volume", "Place occupée sur le disque.", hb(ch["camera_bytes"], sec, "bytes", size_total)))
        main_rows = [dict(r, text=f"{format_count(r['value'])} · {round(r['share'] * 100)} %") for r in ch["main_camera"]]
        pair(("Objectifs les plus utilisés", known(n=s["with_lens"]), hb(ch["lenses"], acc, "count", total)),
             ("Appareil principal de chaque année", "Part des photos de l'année prises avec cet appareil.",
              hb(main_rows, sec)))
        mx = s["matrix"]
        if mx["rows"] and mx["cols"]:
            full(("Boîtier × objectif", "Photos par couple appareil / objectif (les plus fréquents).", ("matrix", mx)))
        pair(("Sensibilité ISO", known(ch["iso"]), hb(ch["iso"], acc, "count", total)),
             ("Focales (équivalent 24×36 si connu)", known(ch["focal"], before="Tranches dans l'ordre croissant."),
              hb(ch["focal"], sec, "count", total)))
        pair(("Ouvertures", known(ch["aperture"]), hb(ch["aperture"], acc, "count", total)),
             ("Vitesses d'obturation", known(ch["exposure"],
                                             before="En dessous de 1/60 s à main levée, risque de flou de bougé."),
              hb(ch["exposure"], sec, "count", total)))
        pair(("Orientation", "", hb(ch["orientation"], acc, "count", total)),
             ("Format (rapport largeur / hauteur)", "", hb(ch["ratio"], sec, "count", total)))
        pair(("Dimensions les plus fréquentes", known(n=s["with_dims"]), hb(ch["dimensions"], acc, "count", total)),
             ("Extensions des photos", "Cochez « Échelle logarithmique » pour voir les petites valeurs.",
              hb(ch["ext_photos"], sec, "count", total)))
        section("Stockage")
        full(("Volume par année", "Place occupée par les photos et vidéos de chaque année.",
              ("vbar", ch["year_bytes"], sec, "bytes", px(170), None)))
        med = (f"Médiane : {statlib.format_bytes(s['size_median'])} · P90 : {statlib.format_bytes(s['size_p90'])} · "
               f"moyenne : {statlib.format_bytes(s['size_avg'])}." if s["size_known"] else "Aucune taille connue.")
        pair(("Tailles de fichier", med, hb(ch["sizes"], acc, "count", total)),
             ("Plus gros fichiers", "Clic : afficher le fichier dans la grille.",
              hb(ch["biggest"], COLORS["video"], "bytes")))
        pair(("Extensions des vidéos", "", hb(ch["ext_videos"], COLORS["video"], "count", total)), None)
        section("Santé de la photothèque")
        full(("Doublons, rafales, paires RAW + JPEG", self._health_note(s), ("health", s)))
        c.configure(scrollregion=(0, 0, W, y + self.pad))

    def _health_note(self, s: dict) -> str:
        if s["analysed"] and s["hashed"] < s["analysed"]:
            return (f"Empreintes (SHA-256) connues pour {format_count(s['hashed'])} photos sur "
                    f"{format_count(s['analysed'])} analysées : lancez Outils › Rechercher les doublons pour les "
                    "compléter.")
        return "Clic sur une ligne : filtrer l'écran sur ces photos."

    def _card_bg(self, x, y, w, h) -> None:
        bg = self._round_rect(x, y, x + w, y + h, px(10), fill=COLORS["card"], outline=COLORS["card_border"])
        self.canvas.tag_lower(bg)

    def _card(self, x, y, w, title, note, body, draw_bg: bool = True) -> int:
        c, f = self.canvas, self.app.fonts
        cp = self.cpad
        yy = y + cp
        c.create_text(x + cp, yy, text=title, anchor="nw", font=f["bold"], fill=COLORS["text"],
                      width=w - 2 * cp)
        yy += f["bold"].metrics("linespace") + px(4)
        if note:
            t = c.create_text(x + cp, yy, text=note, anchor="nw", font=f["small"], fill=COLORS["muted"],
                              width=w - 2 * cp)
            yy = c.bbox(t)[3] + px(4)
        yy += px(8)
        kind = body[0]
        bx, bw = x + cp, w - 2 * cp
        if kind == "hbar":
            yy += self._hbars(bx, yy, bw, *body[1:])
        elif kind == "vbar":
            yy += self._vbars(bx, yy, bw, *body[1:])
        elif kind == "heat":
            yy += self._heat(bx, yy, bw, body[1])
        elif kind == "matrix":
            yy += self._matrix(bx, yy, bw, body[1])
        elif kind == "health":
            yy += self._health(bx, yy, bw, body[1])
        h = yy - y + cp
        if draw_bg:
            self._card_bg(x, y, w, h)
        return h

    def _empty(self, x, y) -> int:
        self.canvas.create_text(x, y, text="Aucune donnée disponible.", anchor="nw", font=self.app.fonts["small"],
                                fill=COLORS["muted"])
        return self.row_h

    def _hbars(self, x, y, w, rows, color, unit="count", total=None) -> int:
        """Barres horizontales : libellé (largeur fixe, tronqué) · barre · valeur alignée à droite."""
        if not rows or not any(r["value"] for r in rows):
            return self._empty(x, y)
        c, fs = self.canvas, self.app.fonts["small"]
        rh = self.row_h
        texts = [r.get("text") or self._fmt(r["value"], unit) for r in rows]
        vw = max(fs.measure(t) for t in texts) + px(10)
        lw = min(max(fs.measure(r["label"]) for r in rows) + px(14), int(w * 0.42))
        bx0, bx1 = x + lw, x + w - vw
        vmax = max(r["value"] for r in rows) or 1
        log = self.log_var.get()
        th = max(px(6), int(rh * 0.5))
        for i, (r, vt) in enumerate(zip(rows, texts)):
            yy = y + i * rh
            mid = yy + rh / 2
            pct = self._pct(r["value"], total) if total else ""
            tip = f"{r['label']}\n{vt}" + (f" · {pct}" if pct else "")
            if r["flt"]:
                tip += "\nClic : " + ("afficher ce fichier" if r["flt"][0][0] == "file" else "filtrer l'écran sur cette valeur")
            tag = self._new_hit(r["flt"], tip)
            n = tag[1:]
            c.create_rectangle(x - px(6), yy, x + w + px(6), yy + rh, fill=COLORS["card"], outline="",
                               tags=("hit", tag, "rowbg", f"bg{n}"))
            c.create_text(x, mid, text=fit_text(fs, r["label"], lw - px(14)), anchor="w", font=fs,
                          fill=COLORS["text"], tags=("hit", tag))
            v = r["value"]
            frac = (math.log1p(v) / math.log1p(vmax)) if log else v / vmax
            bl = max(px(2), frac * (bx1 - bx0 - px(4))) if v else 0
            if bl:
                c.create_rectangle(bx0, mid - th / 2, bx0 + bl, mid + th / 2, fill=color, outline="",
                                   tags=("hit", tag))
            c.create_text(x + w, mid, text=vt, anchor="e", font=fs, fill=COLORS["muted"], tags=("hit", tag))
        return len(rows) * rh

    def _vbars(self, x, y, w, rows, color, unit, height, sub_color=None) -> int:
        """Barres verticales sur toute la largeur ; libellés espacés pour ne jamais se chevaucher."""
        if not rows or not any(r["value"] for r in rows):
            return self._empty(x, y)
        c, fs = self.canvas, self.app.fonts["small"]
        n = len(rows)
        slot = w / n
        bw = max(px(3), slot * 0.7)
        vmax = max(r["value"] for r in rows) or 1
        texts = [self._fmt(r["value"], unit) for r in rows]
        show_values = max(fs.measure(t) for t in texts) + px(6) <= slot
        lab_w = max(fs.measure(r["label"]) for r in rows) + px(8)
        step = max(1, math.ceil(lab_w / slot))
        top = y + (self.ls + px(2) if show_values else 0)
        base = top + height
        total = sum(r["value"] for r in rows)
        for i, (r, vt) in enumerate(zip(rows, texts)):
            x0 = x + i * slot
            bx = x0 + (slot - bw) / 2
            v = r["value"]
            bh = height * v / vmax
            tip = f"{r['label']} : {vt}" + (f" ({self._pct(v, total)})" if unit == "count" else "")
            if sub_color is not None and "sub" in r:
                tip += f"\ndont géolocalisées : {format_count(r['sub'])} ({self._pct(r['sub'], v) or '0 %'})"
            tip += "\nClic : filtrer l'écran sur cette valeur"
            tag = self._new_hit(r["flt"], tip)
            nn = tag[1:]
            c.create_rectangle(x0, y, x0 + slot, base + self.ls + px(6), fill=COLORS["card"], outline="",
                               tags=("hit", tag, "rowbg", f"bg{nn}"))
            if v:
                c.create_rectangle(bx, base - max(1, bh), bx + bw, base, fill=color, outline="", tags=("hit", tag))
                if sub_color is not None and r.get("sub"):
                    sh = height * r["sub"] / vmax
                    c.create_rectangle(bx, base - max(1, sh), bx + bw, base, fill=sub_color, outline="",
                                       tags=("hit", tag))
                if show_values:
                    c.create_text(x0 + slot / 2, base - bh - px(2), text=vt, anchor="s", font=fs,
                                  fill=COLORS["muted"], tags=("hit", tag))
            if i % step == 0:
                c.create_text(x0 + slot / 2, base + px(4), text=r["label"], anchor="n", font=fs,
                              fill=COLORS["muted"], tags=("hit", tag))
        c.create_line(x, base, x + w, base, fill=COLORS["card_border"])
        return base - y + self.ls + px(8)

    def _heat(self, x, y, w, heat: dict) -> int:
        c, fs = self.canvas, self.app.fonts["small"]
        lw = max(fs.measure(d) for d in statlib.WEEKDAYS) + px(12)
        cw = (w - lw) / 24
        ch = self.row_h
        vmax = max(heat.values(), default=0) or 1
        for h in range(0, 24, 3 if cw * 3 >= fs.measure("21 h") + px(4) else 6):
            c.create_text(x + lw + h * cw, y, text=f"{h} h", anchor="nw", font=fs, fill=COLORS["muted"])
        y0 = y + self.ls + px(4)
        lo, hi = COLORS["well"], COLORS["accent_fill"]
        for d in range(7):
            c.create_text(x, y0 + d * ch + ch / 2, text=statlib.WEEKDAYS[d], anchor="w", font=fs,
                          fill=COLORS["text"])
            for h in range(24):
                v = heat.get((d, h), 0)
                tip = (f"{statlib.WEEKDAYS_LONG[d]}, {h} h – {h + 1} h : {plural(v, 'photo')}"
                       + ("\nClic : filtrer l'écran sur ce créneau" if v else ""))
                tag = self._new_hit([("weekday", d), ("hour", h)] if v else [], tip)
                fill = mix_color(lo, hi, (v / vmax) ** 0.5) if v else lo
                c.create_rectangle(x + lw + h * cw + 1, y0 + d * ch + 1, x + lw + (h + 1) * cw - 1,
                                   y0 + (d + 1) * ch - 1, fill=fill, outline="", tags=("hit", tag))
        return y0 - y + 7 * ch

    def _matrix(self, x, y, w, mx: dict) -> int:
        c, fs = self.canvas, self.app.fonts["small"]
        rows, cols, cells = mx["rows"], mx["cols"], mx["cells"]
        lw = min(max(fs.measure(r) for r in rows) + px(14), int(w * 0.28))
        cw = (w - lw) / len(cols)
        hh = self.ls * 2 + px(6)
        for j, lens in enumerate(cols):
            c.create_text(x + lw + j * cw + cw / 2, y + hh, text=fit_text(fs, lens, 2 * (cw - px(10))), anchor="s",
                          font=fs, fill=COLORS["muted"], width=cw - px(8), justify="center")
        y0 = y + hh + px(6)
        ch = self.row_h + px(4)
        vmax = max((v for row in cells for v in row), default=0) or 1
        lo, hi = COLORS["well"], COLORS["accent_fill"]
        for i, cam in enumerate(rows):
            c.create_text(x, y0 + i * ch + ch / 2, text=fit_text(fs, cam, lw - px(14)), anchor="w", font=fs,
                          fill=COLORS["text"])
            for j, lens in enumerate(cols):
                v = cells[i][j]
                tip = f"{cam}\n{lens}\n{plural(v, 'photo')}" + ("\nClic : filtrer l'écran sur ce couple" if v else "")
                tag = self._new_hit([("camera", cam), ("lens", lens)] if v else [], tip)
                t = (v / vmax) ** 0.5 if v else 0
                c.create_rectangle(x + lw + j * cw + 2, y0 + i * ch + 2, x + lw + (j + 1) * cw - 2,
                                   y0 + (i + 1) * ch - 2, fill=mix_color(lo, hi, t) if v else lo, outline="",
                                   tags=("hit", tag))
                if v:
                    c.create_text(x + lw + j * cw + cw / 2, y0 + i * ch + ch / 2, text=format_count(v), font=fs,
                                  fill=COLORS["on_accent"] if t > 0.55 else COLORS["text"], tags=("hit", tag))
        return y0 - y + len(rows) * ch

    def _health(self, x, y, w, s: dict) -> int:
        fb = statlib.format_bytes
        rows = [
            {"label": "Doublons exacts (même contenu)", "value": s["dup_extra"],
             "text": (f"{plural(s['dup_extra'], 'copie en trop', 'copies en trop')} · {fb(s['dup_bytes'])}"
                      if s["dup_extra"] else "aucun trouvé"), "flt": [("dup", "oui")] if s["dup_extra"] else []},
            {"label": "Rafales (≥ 3 vues à 2 s d'intervalle, même appareil)", "value": s["burst_photos"],
             "text": f"{plural(s['bursts'], 'rafale')} · {plural(s['burst_photos'], 'photo')}" if s["bursts"] else "aucune",
             "flt": [("burst", "oui")] if s["bursts"] else []},
            {"label": "Paires RAW + JPEG (même dossier, même nom)", "value": s["raw_pairs"],
             "text": (f"{plural(s['raw_pairs'], 'paire')} · RAW {fb(s['raw_pair_bytes'])}, JPEG {fb(s['jpg_pair_bytes'])}"
                      if s["raw_pairs"] else "aucune"), "flt": [("rawpair", "oui")] if s["raw_pairs"] else []},
            {"label": "Dates à vérifier (années isolées)", "value": s["suspect"],
             "text": (f"{plural(s['suspect'], 'photo')} · {', '.join(map(str, s['suspect_years']))}"
                      if s["suspect"] else "aucune"), "flt": [("suspect", "oui")] if s["suspect"] else []},
            {"label": "Sans date exploitable", "value": s["no_date"], "text": plural(s["no_date"], "photo"),
             "flt": [("year", None)] if s["no_date"] else []},
            {"label": "Analysées sans EXIF", "value": s["without_exif"], "text": plural(s["without_exif"], "photo"),
             "flt": [("exif", "sans EXIF")] if s["without_exif"] else []},
        ]
        return self._hbars(x, y, w, rows, COLORS["favorite"], "count", s["total"])

    def _draw_filters(self, s: dict, x, y, w) -> int:
        if not self.filters:
            return y
        c, f = self.canvas, self.app.fonts
        fs = f["small"]
        h = self.row_h + px(8)
        c.create_text(x, y + h / 2, text="Filtré sur :", anchor="w", font=f["bold"], fill=COLORS["text"])
        cx = x + f["bold"].measure("Filtré sur :") + px(12)
        for k, _v, label in self.filters:
            text = f"{label}   ✕"
            tw = fs.measure(text) + px(24)
            tag = self._new_hit([("action", lambda k=k: self._remove_filter(k))], "Clic : retirer ce filtre")
            self._round_rect(cx, y, cx + tw, y + h, h / 2, fill=COLORS["accent_soft"], outline="",
                             tags=("hit", tag))
            c.create_text(cx + tw / 2, y + h / 2, text=text, font=fs, fill=COLORS["accent_soft_text"],
                          tags=("hit", tag))
            cx += tw + px(8)
        for text, act, tip in ((f"Voir ces {plural(s['total'], 'photo')} dans la grille", self.show_in_grid,
                                "Afficher les photos filtrées dans la fenêtre principale"),
                               ("Tout effacer", lambda: self._remove_filter(None), "Retirer tous les filtres")):
            tw = fs.measure(text) + px(24)
            if cx + tw > x + w:
                break
            tag = self._new_hit([("action", act)], tip)
            self._round_rect(cx, y, cx + tw, y + h, h / 2, fill=COLORS["accent_fill"] if "Voir" in text else
                             COLORS["card"], outline=COLORS["card_border"], tags=("hit", tag))
            c.create_text(cx + tw / 2, y + h / 2, text=text, font=fs, tags=("hit", tag),
                          fill=COLORS["on_accent"] if "Voir" in text else COLORS["text"])
            cx += tw + px(8)
        return y + h + self.gap

    def _draw_kpis(self, s: dict, x, y, w) -> int:
        c, f = self.canvas, self.app.fonts
        fb = statlib.format_bytes
        an = s["analysed"]
        tiles = [
            ("Photos", format_count(s["photos"]), "hors vidéos", [("kind", "Photo")]),
            ("Vidéos", format_count(s["videos"]), self._pct(s["videos"], s["total"]) + " du total" if s["total"] else "",
             [("kind", "Vidéo")]),
            ("Photos et vidéos", format_count(s["total"]),
             f"{format_count(s['photos'])} photos + {format_count(s['videos'])} vidéos", []),
            ("Fichiers RAW", format_count(s["raw"]), f"dont {plural(s['raw_pairs'], 'paire')} RAW + JPEG",
             [("raw", True)]),
            ("Taille totale", fb(s["size_total"]),
             (f"{plural(s['size_unknown'], 'fichier')} sans taille connue" if s["size_unknown"]
              else "taille connue pour tous les fichiers"), []),
            ("Taille médiane", fb(s["size_median"]) if s["size_known"] else "—",
             f"P90 {fb(s['size_p90'])} · moyenne {fb(s['size_avg'])}" if s["size_known"] else "", []),
            ("Géolocalisées", f"{s['gps_pct']:.0f} %" if an else "—",
             f"{format_count(s['gps'])} sur {format_count(an)} analysées" if an else "métadonnées non analysées",
             [("gps", "géolocalisée")]),
            ("Sans date exploitable", format_count(s["no_date"]), f"date absente ou hors 1900–{time.localtime().tm_year + 1}",
             [("year", None)] if s["no_date"] else []),
            ("Dates à vérifier", format_count(s["suspect"]),
             ("années isolées : " + ", ".join(map(str, s["suspect_years"]))) if s["suspect_years"] else "aucune année isolée",
             [("suspect", "oui")] if s["suspect"] else []),
            ("Sans EXIF", format_count(s["without_exif"]) if an else "—", "parmi les photos analysées",
             [("exif", "sans EXIF")] if s["without_exif"] else []),
        ]
        cols = max(2, min(5, int(w // px(250))))
        gap = px(12)
        tw = (w - (cols - 1) * gap) / cols
        lh_s, lh_t = self.ls, f["title"].metrics("linespace")
        th = px(12) + lh_s + px(2) + lh_t + px(2) + lh_s + px(12)
        fs = f["small"]
        for i, (label, value, sub, flt) in enumerate(tiles):
            x0 = x + (i % cols) * (tw + gap)
            y0 = y + (i // cols) * (th + gap)
            tip = f"{label} : {value}" + (f"\n{sub}" if sub else "") + ("\nClic : filtrer l'écran" if flt else "")
            tag = self._new_hit(flt, tip)
            n = tag[1:]
            self._round_rect(x0, y0, x0 + tw, y0 + th, px(10), fill=COLORS["card"], outline=COLORS["card_border"],
                             tags=("hit", tag, "rowbg", f"bg{n}"))
            c.create_text(x0 + px(14), y0 + px(12), text=fit_text(fs, label, tw - px(28)), anchor="nw", font=fs,
                          fill=COLORS["muted"], tags=("hit", tag))
            c.create_text(x0 + px(14), y0 + px(14) + lh_s, text=value, anchor="nw", font=f["title"],
                          fill=COLORS["text"], tags=("hit", tag))
            c.create_text(x0 + px(14), y0 + px(16) + lh_s + lh_t, text=fit_text(fs, sub, tw - px(28)), anchor="nw",
                          font=fs, fill=COLORS["muted"], tags=("hit", tag))
        rows = (len(tiles) + cols - 1) // cols
        return y + rows * (th + gap) - gap + self.gap

    def _draw_coverage(self, s: dict, x, y, w) -> int:
        """Qualité de l'index : part des photos analysées, avec EXIF, GPS, objectif, dimensions, empreinte."""
        c, f = self.canvas, self.app.fonts
        fs = f["small"]
        an = s["analysed"]
        photos = max(1, s["photos"])
        items = [("Métadonnées analysées", an, photos, "des photos (vidéos exclues)"),
                 ("Avec EXIF", s["with_exif"], an, "des photos analysées"),
                 ("Avec GPS", s["gps"], an, "des photos analysées"),
                 ("Avec objectif connu", s["with_lens"], an, "des photos analysées"),
                 ("Avec dimensions", s["with_dims"], an, "des photos analysées"),
                 ("Avec empreinte (doublons)", s["hashed"], an, "des photos analysées")]
        ex = s["extra"]
        last = ex.get("last")
        when = (time.strftime("Dernière analyse : %d/%m/%Y à %H:%M", time.localtime(last)) if last
                else "Métadonnées jamais analysées")
        pending = ex.get("pending", 0)
        note = when + (f" · {plural(pending, 'photo')} à analyser (bouton « Analyser » en haut à droite)" if pending
                       else " · index à jour")
        y0 = y
        cp = self.cpad
        c.create_text(x + cp, y + cp, text="Qualité de l'index", anchor="nw", font=f["bold"], fill=COLORS["text"])
        t = c.create_text(x + cp, y + cp + f["bold"].metrics("linespace") + px(4), text=note, anchor="nw", font=fs,
                          fill=COLORS["missing"] if pending else COLORS["muted"], width=w - 2 * cp)
        yy = c.bbox(t)[3] + px(12)
        cols = 3 if w >= px(900) else 2
        gap = px(24)
        iw = (w - 2 * cp - (cols - 1) * gap) / cols
        bar_h = max(px(6), self.ls // 2)
        ih = self.ls + px(6) + bar_h + px(14)
        for i, (label, v, tot, of) in enumerate(items):
            ix = x + cp + (i % cols) * (iw + gap)
            iy = yy + (i // cols) * ih
            pct = (v / tot) if tot else 0
            ptxt = self._pct(v, tot) if tot else "—"
            c.create_text(ix, iy, text=fit_text(fs, label, iw - fs.measure("100 %") - px(10)), anchor="nw", font=fs,
                          fill=COLORS["text"])
            c.create_text(ix + iw, iy, text=ptxt, anchor="ne", font=f["small_bold"], fill=COLORS["text"])
            by = iy + self.ls + px(6)
            self._round_rect(ix, by, ix + iw, by + bar_h, bar_h / 2, fill=COLORS["well"], outline="")
            if pct > 0:
                self._round_rect(ix, by, ix + max(bar_h, iw * pct), by + bar_h, bar_h / 2,
                                 fill=COLORS["success"] if pct >= 0.95 else COLORS["accent_fill"], outline="")
        rows = (len(items) + cols - 1) // cols
        h = yy - y + rows * ih + cp - px(10)
        self._card_bg(x, y0, w, h)
        return y + h + self.gap

class ExifExplorerWindow:
    """V4 : explorateur EXIF. Répartition des réglages de prise de vue (appareils, objectifs, focales,
    ouvertures, ISO, vitesses, flash, programmes), première et dernière utilisation, évolution par
    année, comparaison de deux valeurs, couverture réelle de chaque champ ; clic → photos.
    Calculé à partir de l'index local (mêmes données que les statistiques) : aucun fichier n'est relu."""

    SERIES = ("accent_fill", "secondary", "success", "warning", "favorite", "video")

    def __init__(self, app: "MainWindow"):
        self.app = app
        self.base: Optional[dict] = None
        self.result: Optional[dict] = None
        self.dim = "camera"
        self.sw = sw = StudioWindow(app, "exifexplorer", "Explorateur EXIF", "Explorateur EXIF", "info",
                                    (1240, 820), (760, 480))
        self.win = sw.win
        self.scope = tk.StringVar(value="source")
        box = ttk.Combobox(sw.actions, state="readonly", width=22,
                           values=[lbl for code, lbl in SCOPE_LABELS if app.scope_count(code)])
        box.set("Toute la source")
        sw.place(box, padx=(0, 0))
        box.bind("<<ComboboxSelected>>", lambda e: (box.selection_clear(), self.compute(
            next(c for c, l in SCOPE_LABELS if l == box.get()))))
        sw.label("Portée")
        self.analyse_btn = sw.action("Analyser…", self.analyse, icon="refresh",
                                     tip="Lire les EXIF des photos pas encore analysées (lecture seule)")
        sw.footer("Double-clic sur une valeur : ses photos dans la grille. Sélectionnez deux valeurs "
                  "(Ctrl+clic) pour les comparer. Aucune valeur n'est estimée : une donnée absente reste inconnue.")
        self.btn_cmp = sw.foot_action("Comparer", self.compare, icon="compare")
        self.btn_show = sw.foot_action("Voir les photos", self.show_photos, icon="photos", primary=True)
        pane = ttk.PanedWindow(sw.body, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=SPACE_XL, pady=SPACE_M)
        # champs et couverture
        left = ttk.Frame(pane, style="Panel.TFrame")
        pane.add(left, weight=0)
        ttk.Label(left, text="CHAMPS", style="Section.TLabel").pack(anchor="w", pady=(0, SPACE_XS))
        self.dims = ttk.Treeview(left, columns=("cov",), show="tree", selectmode="browse", style="Item.Treeview",
                                 height=12)
        self.dims.column("#0", width=px(200), stretch=True)
        self.dims.column("cov", width=px(70), anchor="e", stretch=False)
        self.dims.pack(fill="y", expand=True)
        for dim, label, _o in exiflib.DIMENSIONS:
            self.dims.insert("", "end", iid=dim, text=f" {label}", values=("",))
        self.dims.bind("<<TreeviewSelect>>", self._on_dim)
        self.cov_note = ttk.Label(left, text="", style="Small.TLabel", wraplength=px(260), justify="left")
        self.cov_note.pack(anchor="w", pady=(SPACE_S, 0))
        # valeurs et évolution
        right = ttk.Frame(pane, style="Panel.TFrame")
        pane.add(right, weight=1)
        self.title = ttk.Label(right, text="", style="Section.TLabel")
        self.title.pack(anchor="w", pady=(0, SPACE_XS))
        tf = ttk.Frame(right, style="Panel.TFrame")
        tf.pack(fill="both", expand=True)
        cols = ("n", "pct", "first", "last")
        self.table = ttk.Treeview(tf, columns=cols, show="tree headings", selectmode="extended",
                                  style="Item.Treeview")
        self.table.heading("#0", text="Valeur", anchor="w")
        for c, t, w in (("n", "Photos", 80), ("pct", "Part", 70), ("first", "Première", 90), ("last", "Dernière", 90)):
            self.table.heading(c, text=t, anchor="e")
            self.table.column(c, width=px(w), anchor="e", stretch=False)
        self.table.column("#0", width=px(300), stretch=True)
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        self.table.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.table.tag_configure("muted", foreground=COLORS["muted"])
        self.table.bind("<Double-1>", lambda e: self.show_photos())
        self.table.bind("<Return>", lambda e: self.show_photos())
        self.table.bind("<<TreeviewSelect>>", lambda e: self._update_buttons())
        ttk.Label(right, text="ÉVOLUTION PAR ANNÉE (part des photos où la donnée est connue)",
                  style="Section.TLabel").pack(anchor="w", pady=(SPACE_L, SPACE_XS))
        self.chart = tk.Canvas(right, height=px(220), bg=COLORS["panel"], highlightthickness=0)
        self.chart.pack(fill="x")
        self.chart.bind("<Configure>", lambda e: self._draw_chart())
        self._update_buttons()
        self.dims.selection_set(self.dim)
        self.compute("source")

    # -- données ----------------------------------------------------------------------------------
    def compute(self, scope: str) -> None:
        self.scope.set(scope)
        self.sw.set_subtitle("Calcul…")
        t0 = time.time()

        def done(result, error):
            if not self.win.winfo_exists():
                return
            if error is not None:
                self.sw.set_subtitle(f"Calcul impossible : {error}")
                return
            self.base = result
            recs = result["_records"]
            cov = exiflib.coverage(recs)
            n = cov[0]["total"] if cov else 0
            for cv in cov:
                self.dims.item(cv["dim"], values=(f"{cv['pct']} %" if n else "—",))
            pending = result["extra"].get("pending", 0)
            self.analyse_btn.config(text=f"Analyser ({format_count(pending)} à faire)…" if pending else "Analyser…")
            self.cov_note.config(text=(f"Pourcentage : part des {format_count(n)} photos analysées où le champ est "
                                       "renseigné." if n else "Aucune photo analysée : cliquez sur « Analyser… ».")
                                 + (f" {plural(pending, 'photo')} pas encore analysée(s)." if pending else ""))
            self.sw.set_subtitle(f"{dict(SCOPE_LABELS)[scope]} — {plural(n, 'photo analysée', 'photos analysées')}, "
                                 f"calculé en {time.time() - t0:.1f} s à partir de l'index local.")
            self.show_dim(self.dim)
        self.app.compute_stats(scope, done)

    def analyse(self) -> None:
        self.app.analyze_metadata(parent=self.win, done=lambda: self.win.winfo_exists()
                                  and self.compute(self.scope.get()))

    def _on_dim(self, _e=None) -> None:
        sel = self.dims.selection()
        if sel and sel[0] != self.dim:
            self.show_dim(sel[0])

    def show_dim(self, dim: str) -> None:
        self.dim = dim
        if self.base is None:
            return
        res = exiflib.explore(self.base["_records"], dim)
        self.result = res
        t = self.table
        t.delete(*t.get_children())
        fmt = lambda ts: storage.local_datetime(ts).strftime("%m/%Y") if ts is not None else ""
        for i, r in enumerate(res["rows"]):
            t.insert("", "end", iid=f"r{i}", text=f" {r['label']}",
                     values=(format_count(r["count"]), f"{r['pct']:.1f} %".replace(".", ","), fmt(r["first"]),
                             fmt(r["last"])))
        if res["others"]:
            t.insert("", "end", iid="others", text=" Autres valeurs", values=(format_count(res["others"]), "", "", ""),
                     tags=("muted",))
        unknown = res["analysed"] - res["known"]
        self.title.config(text=f"{res['label'].upper()} — connu pour {format_count(res['known'])} des "
                               f"{format_count(res['analysed'])} photos analysées"
                               + (f" ({format_count(unknown)} inconnues)" if unknown else ""))
        self._update_buttons()
        self._draw_chart()

    def _selected_labels(self) -> list:
        if self.result is None:
            return []
        rows = self.result["rows"]
        return [rows[int(i[1:])]["label"] for i in self.table.selection() if i.startswith("r")]

    def _update_buttons(self) -> None:
        n = len(self._selected_labels())
        self.btn_show.state(["!disabled"] if n >= 1 else ["disabled"])
        self.btn_cmp.state(["!disabled"] if n == 2 else ["disabled"])

    # -- graphique d'évolution ---------------------------------------------------------------------
    def _draw_chart(self) -> None:
        c = self.chart
        c.delete("all")
        if self.result is None:
            return
        ev = exiflib.evolution(self.result)
        years, series = ev["years"], ev["series"]
        w, h = c.winfo_width(), c.winfo_height()
        f = self.app.fonts
        if not years or w < 50:
            c.create_text(w // 2, h // 2, text="Aucune date exploitable pour ce champ.", fill=COLORS["muted"],
                          font=f["small"])
            return
        legend_h = f["small"].metrics("linespace") + px(8)
        top, bottom = px(6), h - px(22) - legend_h
        n = len(years)
        step = (w - px(10)) / n
        bw = max(2, min(px(36), step * 0.7))
        colors = [COLORS[k] for k in self.SERIES]
        for i, y in enumerate(years):
            x = px(5) + i * step + (step - bw) / 2
            acc = 0.0
            for k, (_lbl, vals) in enumerate(series):
                v = vals[i]
                if v <= 0:
                    continue
                y1 = bottom - (bottom - top) * acc / 100
                y0 = bottom - (bottom - top) * (acc + v) / 100
                c.create_rectangle(x, y0, x + bw, y1, fill=colors[k % len(colors)], outline="")
                acc += v
            if acc < 99.9:                         # autres valeurs que les principales
                c.create_rectangle(x, top, x + bw, bottom - (bottom - top) * acc / 100, fill=COLORS["well"],
                                   outline="")
            if n <= 14 or i % max(1, n // 12) == 0:
                c.create_text(x + bw / 2, bottom + px(4), text=str(y), anchor="n", fill=COLORS["muted"],
                              font=f["small"])
        lx, ly = px(5), h - legend_h + px(4)
        for k, (lbl, _v) in enumerate(series):
            text = lbl if len(lbl) <= 24 else lbl[:23] + "…"
            c.create_rectangle(lx, ly + px(3), lx + px(10), ly + px(13), fill=colors[k % len(colors)], outline="")
            c.create_text(lx + px(14), ly, text=text, anchor="nw", fill=COLORS["text"], font=f["small"])
            lx += px(26) + f["small"].measure(text)
            if lx > w - px(60):
                break

    # -- actions -----------------------------------------------------------------------------------
    def show_photos(self) -> None:
        labels = self._selected_labels()
        if not labels or self.base is None:
            return
        recs = [r for lbl in labels for r in exiflib.matching(self.base["_records"], self.dim, lbl)]
        photos = self.base["_photos"]
        sel = [photos[r["_i"]] for r in recs]
        app = self.app
        if app.mode == MODE_LIBRARY:
            ids = [p.id for p in sel]
        else:
            pos = {id(ph): i for i, ph in enumerate(app.folder.photos)}
            ids = [pos[id(ph)] for ph in sel if id(ph) in pos]
        title = f"{exiflib.DIM_LABELS[self.dim]} : " + ", ".join(labels)
        app.show_ids(ids, title[:120], desc="Explorateur EXIF")
        app.root.lift()

    def compare(self) -> None:
        labels = self._selected_labels()
        if len(labels) != 2 or self.base is None:
            return
        res = exiflib.compare(self.base["_records"], self.dim, labels[0], labels[1])
        a, b = labels
        st = StudioWindow(self.app, "exifcompare", "Comparaison EXIF", f"{a}  ↔  {b}", "compare", (760, 640),
                          (520, 360), subtitle=exiflib.DIM_LABELS[self.dim], parent=self.win)
        st.footer("Parts calculées sur les photos où le réglage est connu.")
        fr = ttk.Frame(st.body, style="Panel.TFrame", padding=(SPACE_XL, SPACE_M))
        fr.pack(fill="both", expand=True)
        t = ttk.Treeview(fr, columns=("a", "b"), show="tree headings", style="Item.Treeview")
        t.heading("#0", text="", anchor="w")
        t.heading("a", text=a if len(a) < 28 else a[:27] + "…", anchor="e")
        t.heading("b", text=b if len(b) < 28 else b[:27] + "…", anchor="e")
        t.column("#0", width=px(260), stretch=True)
        for col in ("a", "b"):
            t.column(col, width=px(180), anchor="e", stretch=False)
        sb = ttk.Scrollbar(fr, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        t.tag_configure("section", font=self.app.fonts["bold"])
        sa, sbd = res["sides"][a], res["sides"][b]
        fmt = lambda ts: storage.local_datetime(ts).strftime("%m/%Y") if ts is not None else "—"
        t.insert("", "end", text=" Photos", values=(format_count(sa["count"]), format_count(sbd["count"])))
        t.insert("", "end", text=" Période d'utilisation",
                 values=(f"{fmt(sa['first'])} – {fmt(sa['last'])}", f"{fmt(sbd['first'])} – {fmt(sbd['last'])}"))
        for d in exiflib.COMPARE_DIMS:
            if d == self.dim:
                continue
            da, db = sa["detail"][d], sbd["detail"][d]
            parent = t.insert("", "end", text=f" {exiflib.DIM_LABELS[d]}", open=True, tags=("section",),
                              values=(f"connu : {format_count(da['known'])}", f"connu : {format_count(db['known'])}"))
            pa = {r["label"]: r["pct"] for r in da["rows"]}
            pb = {r["label"]: r["pct"] for r in db["rows"]}
            order = exiflib.DIM_ORDER.get(d) or list(dict.fromkeys(list(pa) + list(pb)))
            for lbl in order:
                if lbl in pa or lbl in pb:
                    pct = lambda m: f"{m[lbl]:.0f} %" if lbl in m else "—"
                    t.insert(parent, "end", text=f"   {lbl}", values=(pct(pa), pct(pb)))


class NewVoyageDialog(_Dialog):
    """V4 : création d'un voyage à partir de la sélection ou de la vue affichée (une période de la
    chronologie, une collection, un album, un résultat de recherche par pays, l'itinéraire de la carte…)."""

    def __init__(self, app: "MainWindow", parent, scope: str = "", target: str = "new"):
        add = target != "new"
        super().__init__(app, parent, "Carnet de voyage — iphotor",
                         "Ajouter des photos au voyage" if add else "Nouveau voyage",
                         "Le voyage ne contient que des références : aucune photo n'est copiée ni modifiée.",
                         icon="route")
        self.result: Optional[tuple] = None
        b = self.body
        self.name = tk.StringVar(value="")
        if not add:
            ttk.Label(b, text="NOM DU VOYAGE", style="Section.TLabel").pack(anchor="w")
            e = ttk.Entry(b, textvariable=self.name, width=48)
            e.pack(fill="x", pady=(SPACE_XS, SPACE_L))
            e.focus_set()
        ttk.Label(b, text="PHOTOS", style="Section.TLabel").pack(anchor="w")
        n_sel, n_view = app.scope_count("selection"), app.scope_count("view")
        self.scope = tk.StringVar(value=scope or ("selection" if n_sel else "view"))
        rb = ttk.Radiobutton(b, text=f"La sélection ({format_count(n_sel)})", value="selection", variable=self.scope,
                             command=self._suggest)
        rb.pack(anchor="w", pady=(SPACE_XS, 0))
        if not n_sel:
            rb.state(["disabled"])
        title = app.view.title if app.view.kind not in ("empty", "timeline") else ""
        rb = ttk.Radiobutton(b, text=f"La vue affichée{f' « {title} »' if title else ''} ({format_count(n_view)})",
                             value="view", variable=self.scope, command=self._suggest)
        rb.pack(anchor="w")
        if not n_view:
            rb.state(["disabled"])
        ttk.Label(b, text="Pour un voyage précis, affichez d'abord ses photos : un jour ou un mois de la chronologie, "
                          "une collection, un album, une recherche par pays ou par période, ou les photos d'un "
                          "itinéraire de la carte. Les vidéos sont ignorées.", style="Small.TLabel",
                  wraplength=px(540), justify="left").pack(anchor="w", pady=(SPACE_M, 0))
        self._suggest()
        self.buttons("Ajouter" if add else "Créer le voyage", self.ok)
        self.win.bind("<Return>", lambda e: self.ok())
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self._grab()
        self.win.wait_window()

    def _suggest(self) -> None:
        if self.name.get().strip():
            return
        v = self.app.view
        if self.scope.get() == "view" and v.kind not in ("empty", "timeline", "all") and v.title:
            self.name.set(v.title.replace("Photos du ", "").replace("Photos de ", "")[:60])

    def ok(self) -> None:
        if not self.app.scope_count(self.scope.get()):
            messagebox.showwarning("Carnet de voyage", "Aucune photo dans ce choix.", parent=self.win)
            return
        name = self.name.get().strip()
        self.result = (name, self.scope.get())
        self.win.destroy()


class VoyageWindow:
    """V4 : carnets de voyages. Liste des voyages, journées et photos, textes du carnet, aperçu et export
    (HTML, ODT, DOCX, PDF). Textes et légendes vivent dans projets.sqlite3, jamais dans les photos."""

    PER_ROW = (("1 photo par ligne", 1), ("2 photos par ligne", 2), ("3 photos par ligne", 3))

    def __init__(self, app: "MainWindow"):
        self.app = app
        self.store = app.projets
        self.vid: Optional[int] = None
        self._rows: dict = {}             # iid → photo (dict projets)
        self._days: list = []
        self._commit: Optional[Callable] = None
        self._thumb = None
        self.sw = sw = StudioWindow(app, "voyages", "Carnets de voyages", "Carnets de voyages", "route",
                                    (1280, 820), (900, 520))
        self.win = sw.win
        sw.set_subtitle("Un voyage réunit des photos par journée, avec vos textes et légendes ; le carnet s'exporte "
                        "en page web, ODT, DOCX ou PDF. Aucune photo n'est copiée ni modifiée dans les sources.")
        sw.action("Nouveau voyage…", self.new_voyage, icon="route", primary=True,
                  tip="Créer un voyage à partir de la sélection ou de la vue affichée")
        sw.footer("Les photos sans coordonnées restent dans leur journée, sans position sur la carte. Les cartes du "
                  "carnet utilisent seulement les tuiles déjà en cache.")
        self.btn_export = sw.foot_action("Exporter…", self.export_menu, icon="export", primary=True)
        self.btn_preview = sw.foot_action("Aperçu", self.preview, icon="external",
                                          tip="Ouvrir le carnet en page web dans le navigateur (copie temporaire)")
        pane = ttk.PanedWindow(sw.body, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=SPACE_XL, pady=SPACE_M)
        # voyages
        left = ttk.Frame(pane, style="Panel.TFrame")
        pane.add(left, weight=0)
        ttk.Label(left, text="VOYAGES", style="Section.TLabel").pack(anchor="w", pady=(0, SPACE_XS))
        self.vlist = ttk.Treeview(left, columns=("n",), show="tree", selectmode="browse", style="Item.Treeview")
        self.vlist.column("#0", width=px(230), stretch=True)
        self.vlist.column("n", width=px(56), anchor="e", stretch=False)
        self.vlist.pack(fill="both", expand=True)
        self.vlist.bind("<<TreeviewSelect>>", self._on_voyage)
        row = ttk.Frame(left, style="Panel.TFrame")
        row.pack(fill="x", pady=(SPACE_S, 0))
        self.btn_rename = ttk.Button(row, text="Renommer…", command=self.rename)
        self.btn_rename.pack(side="left")
        self.btn_delete = ttk.Button(row, text="Supprimer…", command=self.delete)
        self.btn_delete.pack(side="left", padx=(SPACE_S, 0))
        # journées et photos
        mid = ttk.Frame(pane, style="Panel.TFrame")
        pane.add(mid, weight=1)
        self.vtitle = ttk.Label(mid, text="", style="Section.TLabel")
        self.vtitle.pack(anchor="w", pady=(0, SPACE_XS))
        tf = ttk.Frame(mid, style="Panel.TFrame")
        tf.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tf, columns=("info",), show="tree", selectmode="browse", style="Item.Treeview")
        self.tree.column("#0", width=px(330), stretch=True)
        self.tree.column("info", width=px(190), anchor="e", stretch=False)
        self.tree.tag_configure("day", font=app.fonts["bold"])
        self.tree.tag_configure("excluded", foreground=COLORS["faint"])
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_item)
        # détail
        self.detail_host = ttk.Frame(pane, style="Panel.TFrame", padding=(SPACE_L, 0, 0, 0))
        pane.add(self.detail_host, weight=0)
        self.detail = None
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda e: self.close())
        self.refresh_list()

    # -- liste des voyages ------------------------------------------------------------------------
    def refresh_list(self, select: Optional[int] = None) -> None:
        t = self.vlist
        t.delete(*t.get_children())
        try:
            vs = self.store.voyages()
        except (sqlite3.Error, OSError, RuntimeError) as exc:
            t.insert("", "end", text=f" Carnets illisibles : {exc}")
            return
        for v in vs:
            t.insert("", "end", iid=f"v{v['id']}", text=f" {v['name']}", values=(format_count(v["count"]),),
                     image=self.app.icons.get("route", 16))
        if not vs:
            self.vid = None
            self._show_empty()
        target = select if select is not None else self.vid
        if target is not None and t.exists(f"v{target}"):
            t.selection_set(f"v{target}")
            t.see(f"v{target}")
        elif vs:
            t.selection_set(f"v{vs[0]['id']}")
        for b in (self.btn_rename, self.btn_delete, self.btn_export, self.btn_preview):
            b.state(["!disabled"] if vs else ["disabled"])

    def _show_empty(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.vtitle.config(text="")
        self._detail_frame()
        ttk.Label(self.detail, text="Aucun voyage pour l'instant.\n\nAffichez les photos d'un voyage (un mois de la "
                                    "chronologie, une collection, une recherche par pays…) ou sélectionnez-les, puis "
                                    "« Nouveau voyage… ».", style="Muted.TLabel", wraplength=px(300),
                  justify="left").pack(anchor="w")

    def _on_voyage(self, _e=None) -> None:
        sel = self.vlist.selection()
        if not sel:
            return
        self._flush()
        self.vid = int(sel[0][1:])
        self.load_voyage()

    def load_voyage(self, keep: str = "") -> None:
        v = self.store.get(self.vid)
        if v is None:
            return
        self._days = self.store.days(self.vid, include_excluded=True)
        s = voyagelib.summary(self._days)
        self.vtitle.config(text=f"{v['name'].upper()} — {voyagelib.period_label(s)}")
        t = self.tree
        t.delete(*t.get_children())
        self._rows = {}
        t.insert("", "end", iid="voyage", text=" Présentation du carnet", values=("",), tags=("day",),
                 image=self.app.icons.get("file", 16))
        for d in self._days:
            did = f"d:{d['iso'] or 'none'}"
            info = plural(len(d["photos"]), "photo") + (f" · {voyagelib.km_label(d['km']).split(' à')[0]}"
                                                         if d["km"] > 0 else "")
            name = (f"J{d['n']} · {d['label']}" if d["n"] else "Sans date") + (f" — {d['title']}" if d["title"] else "")
            t.insert("", "end", iid=did, text=f" {name}", values=(info,), tags=("day",), open=False,
                     image=self.app.icons.get("event", 16))
            for p in d["photos"]:
                iid = f"p:{p['scope']}|{p['key']}"
                self._rows[iid] = p
                label = p["caption"] or p["filename"]
                where = "" if voyagelib.has_gps(p) else "sans position"
                tags = ("excluded",) if p["excluded"] else ()
                t.insert(did, "end", iid=iid, text=f"   {label}", tags=tags,
                         values=("écartée" if p["excluded"] else where,))
        target = keep if keep and t.exists(keep) else "voyage"
        if keep.startswith("p:") and t.exists(keep):
            t.item(t.parent(keep), open=True)
        t.selection_set(target)
        t.see(target)

    # -- détail --------------------------------------------------------------------------------
    def _detail_frame(self) -> None:
        self._commit = None
        if self.detail is not None:
            self.detail.destroy()
        self.detail = ttk.Frame(self.detail_host, style="Panel.TFrame")
        self.detail.pack(fill="both", expand=True)

    def _flush(self) -> None:
        """Enregistre les textes en cours d'édition."""
        if self._commit is not None:
            try:
                self._commit()
            except (sqlite3.Error, tk.TclError):
                pass

    def _text(self, parent, value: str, height: int) -> tk.Text:
        t = tk.Text(parent, height=height, width=40, wrap="word", font=self.app.fonts["base"], relief="flat",
                    bg=COLORS["field"], fg=COLORS["text"], insertbackground=COLORS["text"], padx=px(6), pady=px(4),
                    highlightthickness=1, highlightbackground=COLORS["field_border"],
                    highlightcolor=COLORS["accent"])
        t.insert("1.0", value)
        return t

    def _on_item(self, _e=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        self._flush()
        iid = sel[0]
        if iid == "voyage":
            self._voyage_panel()
        elif iid.startswith("d:"):
            self._day_panel(iid[2:])
        elif iid in self._rows:
            self._photo_panel(iid)

    def _voyage_panel(self) -> None:
        v = self.store.get(self.vid)
        self._detail_frame()
        f = self.detail
        s = voyagelib.summary(self._days)
        lines = [voyagelib.period_label(s).capitalize(), plural(s["days"], "journée"),
                 plural(s["photos"], "photo") + (f", dont {format_count(s['gps'])} géolocalisées" if s["gps"] else
                                                 " (aucune géolocalisée)")]
        if s["km"] > 0:
            lines.append(voyagelib.km_label(s["km"]) + " entre arrêts")
        ttk.Label(f, text="EN RÉSUMÉ", style="Section.TLabel").pack(anchor="w")
        ttk.Label(f, text="\n".join(lines), style="Panel.TLabel", justify="left").pack(anchor="w", pady=(SPACE_XS, SPACE_L))
        ttk.Label(f, text="TEXTE DE PRÉSENTATION", style="Section.TLabel").pack(anchor="w")
        txt = self._text(f, v["description"], 7)
        txt.pack(fill="x", pady=(SPACE_XS, SPACE_L))
        ttk.Label(f, text="CONTENU DU CARNET", style="Section.TLabel").pack(anchor="w")
        opts = dict(v["options"])
        vars_ = {}
        for key, label in (("maps", "Cartes de l'itinéraire (tuiles en cache)"), ("stops", "Noms des arrêts (GeoNames)"),
                           ("exif", "Réglages des photos (appareil, focale…)")):
            vars_[key] = tk.BooleanVar(value=bool(opts.get(key)))
            ttk.Checkbutton(f, text=label, variable=vars_[key]).pack(anchor="w", pady=px(2))
        if not lieuxlib.is_installed(PLACES_DIR):
            ttk.Label(f, text="Noms des arrêts : téléchargez d'abord les noms de lieux depuis la carte.",
                      style="Small.TLabel", wraplength=px(300), justify="left").pack(anchor="w", padx=(px(24), 0))
        per = ttk.Combobox(f, state="readonly", width=22, values=[lbl for lbl, _n in self.PER_ROW])
        per.set(next((lbl for lbl, n in self.PER_ROW if n == int(opts.get("per_row", 2))), self.PER_ROW[1][0]))
        per.pack(anchor="w", pady=(SPACE_S, SPACE_L))
        b = ttk.Button(f, text="Ajouter des photos…", command=self.add_photos, image=self.app.icons.get("album_add", 16),
                       compound="left")
        b.pack(anchor="w")

        def commit():
            self.store.set_description(self.vid, txt.get("1.0", "end-1c").strip())
            new = dict(opts)
            for k, var in vars_.items():
                new[k] = bool(var.get())
            new["per_row"] = next((n for lbl, n in self.PER_ROW if lbl == per.get()), 2)
            if new != v["options"]:
                self.store.set_options(self.vid, new)
        self._commit = commit

    def _day_panel(self, iso: str) -> None:
        iso = "" if iso == "none" else iso
        d = next((x for x in self._days if x["iso"] == iso), None)
        if d is None:
            return
        self._detail_frame()
        f = self.detail
        head = f"Jour {d['n']} — {d['label']}" if d["n"] else "Photos sans date"
        ttk.Label(f, text=head, style="Title.TLabel", wraplength=px(320), justify="left").pack(anchor="w")
        info = [plural(len(d["photos"]), "photo"), plural(len(d["stops"]), "arrêt")]
        if d["km"] > 0:
            info.append(voyagelib.km_label(d["km"]))
        nogps = len(d["photos"]) - d["gps"]
        if nogps:
            info.append(f"{format_count(nogps)} sans position")
        ttk.Label(f, text=" · ".join(info), style="Muted.TLabel", wraplength=px(320), justify="left").pack(
            anchor="w", pady=(SPACE_XS, SPACE_L))
        ttk.Label(f, text="TITRE DE LA JOURNÉE (FACULTATIF)", style="Section.TLabel").pack(anchor="w")
        title = tk.StringVar(value=d["title"])
        ttk.Entry(f, textvariable=title, width=40).pack(fill="x", pady=(SPACE_XS, SPACE_L))
        ttk.Label(f, text="RÉCIT DE LA JOURNÉE", style="Section.TLabel").pack(anchor="w")
        txt = self._text(f, d["text"], 10)
        txt.pack(fill="both", expand=True, pady=(SPACE_XS, 0))
        ttk.Label(f, text="Une ligne vide sépare deux paragraphes.", style="Small.TLabel").pack(anchor="w")
        if d["iso"] and self.app.photos is not None:
            ttk.Button(f, text="Voir ces photos dans la grille", image=self.app.icons.get("photos", 16),
                       compound="left", command=lambda: self._show_day(d)).pack(anchor="w", pady=(SPACE_M, 0))

        def commit():
            t, x = title.get().strip(), txt.get("1.0", "end-1c").strip()
            if (t, x) != (d["title"], d["text"]):
                self.store.set_day(self.vid, d["iso"], t, x)
                d["title"], d["text"] = t, x
        self._commit = commit

    def _show_day(self, d: dict) -> None:
        a = self.app
        keys = {(p["scope"], p["key"]) for p in d["photos"]}
        title = f"Voyage : {d['label']}"
        if a.mode == MODE_LIBRARY:
            a.show_keys_in_grid({k for _s, k in keys}, title)
            return
        if a.mode == MODE_FOLDER:
            ids = [p.id for p in a.folder.photos if a._key(p) in keys]
            if ids:
                a.show_ids(ids, title, tree_iid="adv", tree_label="Résultat", desc="Carnet de voyage")
                a.root.lift()
                return
        messagebox.showinfo("Carnet de voyage", "Ces photos ne font pas partie de la source ouverte.",
                            parent=self.win)

    def _photo_panel(self, iid: str) -> None:
        p = self._rows[iid]
        self._detail_frame()
        f = self.detail
        prev = ttk.Label(f, style="Panel.TLabel", text="Chargement…")
        prev.pack(anchor="w", pady=(0, SPACE_S))
        self._load_preview(prev, p["path"])
        ttk.Label(f, text=p["filename"], style="Title.TLabel", wraplength=px(320)).pack(anchor="w")
        info = []
        if p["ts"]:
            info.append(storage.local_datetime(p["ts"]).strftime("%d/%m/%Y %H:%M"))
        info.append(geo.format_coords(p["lat"], p["lon"]) if voyagelib.has_gps(p) else
                    "Sans coordonnées : gardée dans sa journée, sans position sur la carte")
        if p["exif"]:
            info.append(p["exif"])
        ttk.Label(f, text="\n".join(info), style="Muted.TLabel", wraplength=px(320), justify="left").pack(
            anchor="w", pady=(SPACE_XS, SPACE_L))
        ttk.Label(f, text="LÉGENDE DANS LE CARNET", style="Section.TLabel").pack(anchor="w")
        cap = tk.StringVar(value=p["caption"])
        e = ttk.Entry(f, textvariable=cap, width=40)
        e.pack(fill="x", pady=(SPACE_XS, SPACE_XS))
        ttk.Label(f, text="Gardée par iphotor : la photo n'est pas modifiée.", style="Small.TLabel").pack(anchor="w")
        excl = tk.BooleanVar(value=bool(p["excluded"]))
        ttk.Checkbutton(f, text="Écarter cette photo du carnet", variable=excl,
                        command=lambda: self._set_excluded(iid, excl.get())).pack(anchor="w", pady=(SPACE_M, 0))
        row = ttk.Frame(f, style="Panel.TFrame")
        row.pack(anchor="w", pady=(SPACE_M, 0))
        ttk.Button(row, text="↑ Plus tôt",
                   command=lambda: self._move(iid, -1)).pack(side="left")
        ttk.Button(row, text="↓ Plus tard",
                   command=lambda: self._move(iid, 1)).pack(side="left", padx=(SPACE_S, 0))
        ttk.Button(f, text="Retirer du voyage", command=lambda: self._remove(iid)).pack(anchor="w", pady=(SPACE_M, 0))

        def commit():
            c = cap.get().strip()
            if c != (p["caption"] or ""):
                self.store.set_caption(self.vid, p["scope"], p["key"], c)
                p["caption"] = c
                if self.tree.exists(iid):
                    self.tree.item(iid, text=f"   {c or p['filename']}")
        self._commit = commit
        e.bind("<Return>", lambda _e: commit())

    def _load_preview(self, label, path: str) -> None:
        size = px(300)

        def work():
            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im)
                im.thumbnail((size, size))
                return im.convert("RGB")

        def done(img, error):
            if not label.winfo_exists():
                return
            if error is not None or img is None:
                label.config(text="Aperçu indisponible (fichier introuvable ?)")
                return
            self._thumb = ImageTk.PhotoImage(img, master=self.win)
            label.config(image=self._thumb, text="")
        self.app._run_background(work, done)

    def _set_excluded(self, iid: str, on: bool) -> None:
        p = self._rows[iid]
        self.store.set_excluded(self.vid, p["scope"], p["key"], on)
        p["excluded"] = 1 if on else 0
        self.tree.item(iid, tags=("excluded",) if on else (),
                       values=("écartée" if on else ("" if voyagelib.has_gps(p) else "sans position"),))

    def _move(self, iid: str, delta: int) -> None:
        self._flush()
        p = self._rows[iid]
        if self.store.move(self.vid, p["scope"], p["key"], delta):
            self.load_voyage(keep=iid)

    def _remove(self, iid: str) -> None:
        p = self._rows[iid]
        if not messagebox.askyesno("Carnet de voyage", f"Retirer « {p['filename']} » du voyage ?\n"
                                   "La photo elle-même n'est pas touchée.", parent=self.win):
            return
        self._commit = None
        self.store.remove(self.vid, [(p["scope"], p["key"])])
        self.load_voyage()
        self.refresh_list()

    # -- actions --------------------------------------------------------------------------------
    def new_voyage(self, scope: str = "") -> None:
        a = self.app
        if not a.scope_count("selection") and not a.scope_count("view"):
            messagebox.showinfo("Carnet de voyage", "Ouvrez d'abord une bibliothèque, un dossier ou une collection, "
                                "puis affichez ou sélectionnez les photos du voyage.", parent=self.win)
            return
        d = NewVoyageDialog(a, self.win, scope)
        if not d.result:
            return
        name, sc = d.result
        items = a.voyage_items(a.scope_photos(sc))
        if not items:
            messagebox.showinfo("Carnet de voyage", "Aucune photo (les vidéos sont ignorées).", parent=self.win)
            return
        if not name:
            s = voyagelib.summary(voyagelib.build_days(items))
            name = "Voyage " + (voyagelib.period_label(s) if s["start"] else "sans date")
        self._flush()
        vid = self.store.create(name, items)
        self.vid = vid
        self.refresh_list(vid)
        a._set_status(f"Voyage « {name} » créé : {plural(len(items), 'photo')}.")

    def add_photos(self) -> None:
        if self.vid is None:
            return
        d = NewVoyageDialog(self.app, self.win, target="add")
        if not d.result:
            return
        self._flush()
        n = self.store.add(self.vid, self.app.voyage_items(self.app.scope_photos(d.result[1])))
        self.load_voyage()
        self.refresh_list()
        self.app._set_status(f"{plural(n, 'photo ajoutée', 'photos ajoutées')} au voyage.")

    def rename(self) -> None:
        v = self.store.get(self.vid) if self.vid else None
        if v is None:
            return
        d = TextDialog(self.app, self.win, "Renommer", "Renommer le voyage", "Nom du voyage", v["name"], icon="route",
                       ok_text="Renommer")
        if d.result:
            self.store.rename(self.vid, d.result)
            self.refresh_list()
            self.load_voyage()

    def delete(self) -> None:
        v = self.store.get(self.vid) if self.vid else None
        if v is None:
            return
        if not messagebox.askyesno("Supprimer le voyage", f"Supprimer le voyage « {v['name']} », ses textes et ses "
                                   "légendes ?\n\nAucune photo n'est supprimée : le voyage ne contient que des "
                                   "références.", parent=self.win):
            return
        self._commit = None
        self.store.delete(self.vid)
        self.vid = None
        self.refresh_list()

    def export_menu(self) -> None:
        if self.vid is None:
            return
        m = tk.Menu(self.win, tearoff=False)
        pdf_ok = doclib.pdf.available()
        for code, label, _ext in doclib.FORMATS:
            text = label + ("" if code != "pdf" or pdf_ok else " — LibreOffice absent")
            m.add_command(label=f"  {text}…", command=lambda c=code: self.export(c),
                          state="normal" if code != "pdf" or pdf_ok else "disabled")
        b = self.btn_export
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() - px(4) - m.winfo_reqheight())

    def export(self, fmt: str) -> None:
        self._flush()
        v = self.store.get(self.vid)
        if v is None:
            return
        safe = "".join(ch for ch in v["name"] if ch not in '<>:"/\\|?*').strip() or "Carnet"
        start = self.app.settings.copy_dest if os.path.isdir(self.app.settings.copy_dest or "") else os.path.expanduser("~")
        if fmt == "html":
            folder = filedialog.askdirectory(parent=self.win, title="Dossier où créer le carnet (page web)",
                                             initialdir=start, mustexist=True)
            if not folder:
                return
            dest = unique_path(folder, f"Carnet - {safe}")
        else:
            ext = dict((c, e) for c, _l, e in doclib.FORMATS)[fmt]
            dest = filedialog.asksaveasfilename(parent=self.win, title="Enregistrer le carnet", initialdir=start,
                                                initialfile=f"{safe}{ext}", defaultextension=ext,
                                                filetypes=[(dict((c, l) for c, l, _e in doclib.FORMATS)[fmt], f"*{ext}")])
            if not dest:
                return

        def done(path):
            if self.win.winfo_exists() and messagebox.askyesno(
                    "Carnet de voyage", f"Carnet créé :\n{safe_text(path)}\n\nL'ouvrir maintenant ?", parent=self.win):
                osutil.open_external(path)
        self.app.export_voyage(self.vid, fmt, dest, self.win, done)

    def preview(self) -> None:
        self._flush()
        if self.vid is None:
            return
        tmp = tempfile.mkdtemp(prefix="iphotor-apercu-")
        self.app.export_voyage(self.vid, "html", os.path.join(tmp, "carnet"), self.win,
                               lambda path: osutil.open_external(path))

    def close(self) -> None:
        self._flush()
        self.win.destroy()


class DuplicatesWindow:
    """Résultats de la détection des doublons. Aucune suppression : copie possible des versions retenues."""

    def __init__(self, app: "MainWindow", report: "dupes.Report", saved_at: Optional[float] = None):
        self.app = app
        self.report = report
        self._thumb = None
        self._thumb_req = 0
        self._res: "queue.Queue[tuple]" = queue.Queue()
        counts = report.counts()
        when = f" — résultats du {_dt.datetime.fromtimestamp(saved_at).strftime('%d/%m/%Y à %H:%M')}" if saved_at else ""
        # V4 : gabarit commun ; actions dans le pied (Comparer, principale, à droite de Copier)
        self.sw = sw = StudioWindow(
            app, "duplicates", "Doublons", "Doublons et photos proches", "duplicate", (1180, 700), (820, 420),
            subtitle=f"{format_count(report.analysed)} fichiers analysés : {counts[dupes.IDENTICAL]} groupe(s) "
                     f"identiques, {counts[dupes.NEAR]} quasi-identiques, {counts[dupes.SIMILAR]} proches{when}.")
        self.win = sw.win
        sw.footer("Ctrl+clic : sélectionner plusieurs fichiers.  ·  iphotor ne supprime jamais de fichier : "
                  "copiez les versions retenues vers un dossier, puis faites le tri vous-même.")
        self.btn_cmp = sw.foot_action("Comparer", self.compare, icon="compare", primary=True,
                                      tip="Comparer côte à côte les deux fichiers sélectionnés (ou les deux "
                                          "premiers du groupe)")
        self.btn_copy = sw.foot_action("Copier la sélection vers…", self.copy_selected, icon="folder_arrow")
        self.btn_grid = sw.foot_action("Afficher le groupe dans la grille", self.show_in_grid, icon="photos")
        # V4 : filtre par niveau (les doublons exacts ne se confondent plus avec de simples ressemblances)
        self.level_var = tk.StringVar(value="Tous les groupes")
        self.LEVELS = {"Tous les groupes": None, "Contenu identique": dupes.IDENTICAL,
                       "Quasi-identiques": dupes.NEAR, "Photos proches": dupes.SIMILAR}
        lv = ttk.Combobox(sw.actions, state="readonly", width=20, textvariable=self.level_var,
                          values=list(self.LEVELS))
        sw.place(lv, padx=(0, 0))
        lv.bind("<<ComboboxSelected>>", lambda e: (lv.selection_clear(), self._fill()))
        sw.label("Afficher")
        body = tk.PanedWindow(sw.body, orient="horizontal", sashwidth=5, bg=COLORS["bg"], bd=0)
        body.pack(fill="both", expand=True, padx=SPACE_L, pady=SPACE_S)
        left = ttk.Frame(body, style="Panel.TFrame")
        cols = ("loc", "dims", "date", "size", "sim")
        self.tree = ttk.Treeview(left, columns=cols, show="tree headings", selectmode="extended", style="Item.Treeview")
        for col, label, w in (("#0", "Fichier", 300), ("loc", "Emplacement", 200), ("dims", "Dimensions", 95),
                              ("date", "Date", 125), ("size", "Taille", 70), ("sim", "Similarité", 120)):
            self.tree.heading(col, text=label, anchor="w")
            self.tree.column(col, width=w, stretch=col in ("#0", "loc"))
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("group", font=app.font_bold)
        self.tree.tag_configure("missing", foreground=COLORS["missing"])
        body.add(left, minsize=px(480), width=px(830))
        right = ttk.Frame(body, style="Panel.TFrame", padding=(SPACE_M, 0, 0, 0))
        self.preview = tk.Canvas(right, bg=COLORS["well"], highlightthickness=0, width=300, height=300)
        self.preview.pack(fill="both", expand=True)
        self.info = ttk.Label(right, text="", style="Small.TLabel", wraplength=px(300), justify="left")
        self.info.pack(anchor="w", pady=(SPACE_S, 0))
        body.add(right, minsize=240)
        self.entries: dict[str, tuple] = {}
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self._fill()
        self._update_buttons()
        self._poll()

    def _fill(self) -> None:
        """(Re)remplit la liste selon le niveau choisi ; les numéros de groupe restent ceux du rapport."""
        app, report = self.app, self.report
        self.tree.delete(*self.tree.get_children())
        self.entries = {}
        want = self.LEVELS.get(self.level_var.get())
        icon = {dupes.IDENTICAL: "copy", dupes.NEAR: "image_off", dupes.SIMILAR: "photos"}
        shown = 0
        for gi, g in enumerate(report.groups):
            if want is not None and g.level != want:
                continue
            shown += 1
            title = {dupes.IDENTICAL: "Contenu identique", dupes.NEAR: "Quasi-identiques (redimensionnée, recompressée…)",
                     dupes.SIMILAR: "Photos proches — même série possible, pas forcément des doublons"}[g.level]
            gid = self.tree.insert("", "end", iid=f"g{gi}", text=f" {title} · {len(g.entries)} fichiers",
                                   values=("", "", "", "", g.similarity), tags=("group",), open=shown <= 30,
                                   image=app.icons.get(icon[g.level], 16, "accent"))
            for ei, e in enumerate(g.entries):
                iid = f"g{gi}e{ei}"
                exists = os.path.isfile(e.path)
                self.tree.insert(gid, "end", iid=iid, text=os.path.basename(e.path),
                                 values=(safe_text(os.path.dirname(e.path)),
                                         f"{e.width} × {e.height}" if e.width else "—",
                                         format_date(storage.unix_to_apple(e.date)) if e.date else "—",
                                         format_size(e.size) if e.size else "—",
                                         "" if g.level == dupes.IDENTICAL or not e.phash or not g.entries[0].phash
                                         else f"{dupes.distance(e.phash, g.entries[0].phash)} bit(s) d'écart"),
                                 tags=() if exists else ("missing",))
                self.entries[iid] = (gi, e)
        if not shown:
            self.tree.insert("", "end", text="Aucun doublon ni photo proche trouvé." if not report.groups
                             else "Aucun groupe de ce niveau.")
        self._update_buttons()

    def _selected_entries(self) -> list:
        return [self.entries[i][1] for i in self.tree.selection() if i in self.entries]

    def _group_of_selection(self) -> Optional[int]:
        for iid in self.tree.selection():
            if iid in self.entries:
                return self.entries[iid][0]
            if iid.startswith("g") and iid[1:].isdigit():
                return int(iid[1:])
        return None

    def _compare_pair(self) -> list:
        """Les deux fichiers sélectionnés ; sinon les deux premiers du groupe de la sélection (V4)."""
        sel = self._selected_entries()
        if len(sel) == 2:
            return sel
        gi = self._group_of_selection()
        if gi is not None and len(self.report.groups[gi].entries) >= 2 and len(sel) <= 1:
            return list(self.report.groups[gi].entries[:2])
        return []

    def _update_buttons(self) -> None:
        sel = self._selected_entries()
        self.btn_cmp.state(["!disabled"] if self._compare_pair() else ["disabled"])
        self.btn_copy.state(["!disabled"] if sel else ["disabled"])
        self.btn_grid.state(["!disabled"] if self._group_of_selection() is not None else ["disabled"])

    def _on_select(self, _e=None) -> None:
        self._update_buttons()
        sel = self.tree.selection()
        if not sel:
            return
        w, h = max(200, self.preview.winfo_width()), max(200, self.preview.winfo_height())
        if sel[-1] in self.entries:
            e = self.entries[sel[-1]][1]
            self.info.config(text=f"{safe_text(e.path)}\n{format_size(e.size) if e.size else ''}"
                                  + (f"\nSHA-256 : {e.sha256[:16]}…" if e.sha256 else ""))
            paths, cols = [e.path], 1
        else:
            # V4 : groupe sélectionné → planche des fichiers du groupe, pour les comparer d'un coup d'œil
            gi = self._group_of_selection()
            if gi is None:
                return
            g = self.report.groups[gi]
            paths = [e.path for e in g.entries[:6]]
            cols = 1 if len(paths) == 1 else (2 if len(paths) <= 4 else 3)
            more = len(g.entries) - len(paths)
            self.info.config(text=f"Groupe {gi + 1} · {plural(len(g.entries), 'fichier')}"
                                  + (f" (les {len(paths)} premiers ci-dessus, {more} de plus)" if more else "")
                                  + ". Sélectionnez un fichier pour son chemin complet.")
        rows = -(-len(paths) // cols)
        cw, ch = (w - 16) // cols - px(6), (h - 16) // rows - px(6)
        self._thumb_req += 1
        no = self._thumb_req

        def work():
            imgs = []
            for path in paths:
                try:
                    imgs.append(load_pil_image(path, max(40, cw), max(40, ch)))
                except Exception as exc:
                    imgs.append(str(exc))
            self._res.put((no, imgs, cols))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self) -> None:
        if not self.win.winfo_exists():
            return
        try:
            while True:
                no, imgs, cols = self._res.get_nowait()
                if no != self._thumb_req:
                    continue
                self.preview.delete("all")
                w, h = self.preview.winfo_width(), self.preview.winfo_height()
                rows = -(-len(imgs) // cols)
                cw, ch = w // cols, h // rows
                self._thumb = []
                for k, img in enumerate(imgs):
                    x, y = (k % cols) * cw + cw // 2, (k // cols) * ch + ch // 2
                    if isinstance(img, str):
                        self.preview.create_text(x, y, text=f"Aperçu impossible\n{img}", fill=COLORS["muted"],
                                                 justify="center", width=cw - 20)
                    else:
                        tkimg = ImageTk.PhotoImage(img)
                        self._thumb.append(tkimg)
                        self.preview.create_image(x, y, image=tkimg)
                        if cols > 1:
                            self.preview.create_text(x - img.width // 2 + px(6), y - img.height // 2 + px(6),
                                                     text=str(k + 1), anchor="nw", fill=COLORS["on_overlay"],
                                                     font=self.app.font_badge)
        except queue.Empty:
            pass
        self.win.after(80, self._poll)

    def compare(self) -> None:
        pair = self._compare_pair()
        if pair:
            CompareWindow(self.app, [(os.path.basename(e.path), e.path, e.key) for e in pair])

    def copy_selected(self) -> None:
        sel = self._selected_entries()
        if not sel:
            return
        photos = [self.app.photo_from_path(e.path) for e in sel]
        self.app._start_copy([(p, "") for p in photos], f"{plural(len(photos), 'fichier retenu', 'fichiers retenus')}",
                             plural(len(photos), "fichier"), "", parent=self.win)

    def show_in_grid(self) -> None:
        gi = self._group_of_selection()
        if gi is None:
            return
        keys = {e.key for e in self.report.groups[gi].entries}
        self.app.show_keys_in_grid(keys, f"Doublons : groupe {gi + 1}")


class CompareWindow:
    """Comparaison de deux photos : côte à côte (zoom et déplacement synchronisés) ou rideau."""

    FIELDS = (("Fichier", "filename"), ("Dimensions", "dims"), ("Date de prise de vue", "taken"),
              ("Taille du fichier", "size"), ("Appareil", "camera"), ("Objectif", "lens"), ("Focale", "focal"),
              ("Ouverture", "aperture"), ("Temps de pose", "exposure"), ("ISO", "iso"), ("GPS", "gps"),
              ("Emplacement", "folder"))

    def __init__(self, app: "MainWindow", items: list):
        """items : deux tuples (libellé, chemin, clé de métadonnées)."""
        self.app = app
        self.items = items[:2]
        self.pils = [None, None]
        self.tk = [None, None]
        self.zoom = 1.0           # 1.0 = image entière visible
        self.center = (0.5, 0.5)  # centre de la vue, en coordonnées relatives de l'image
        self.mode = tk.StringVar(value="side")
        self.split = 0.5
        self._drag = None
        self._job = None
        self.res: "queue.Queue[tuple]" = queue.Queue()
        # V4 : gabarit commun ; modes et zoom dans l'en-tête, aide dans le pied
        sw0, sh0 = app.root.winfo_screenwidth(), app.root.winfo_screenheight()
        self.sw = st = StudioWindow(app, "compare", "Comparer", "Comparer deux photos", "compare",
                                    (round(sw0 * 0.8 / UI_SCALE), round(sh0 * 0.82 / UI_SCALE)), (700, 480),
                                    subtitle="  ↔  ".join(safe_text(lbl) for lbl, _p, _k in self.items))
        self.win = st.win
        bar = st.actions
        for text, cmd in (("Inverser", self.swap), ("100 %", self.actual), ("Ajuster", self.fit)):
            st.place(ttk.Button(bar, text=text, style="Ghost.TButton", command=cmd), padx=(2, 0))
        seg = ttk.Frame(bar, style="Panel.TFrame")
        ttk.Radiobutton(seg, text="Côte à côte", value="side", variable=self.mode, style="Segment.Toolbutton",
                        command=self.render).pack(side="left")
        ttk.Radiobutton(seg, text="Rideau", value="curtain", variable=self.mode, style="Segment.Toolbutton",
                        command=self.render).pack(side="left", padx=(2, 0))
        st.place(seg, padx=(0, SPACE_M))
        st.footer("Molette : zoom synchronisé  ·  glisser : déplacer  ·  rideau : glisser la séparation  ·  "
                  "en couleur : ce qui diffère entre les deux photos")
        self.table = ttk.Treeview(st.body, columns=("a", "b"), show="tree headings", height=12,
                                  style="Item.Treeview")
        self.table.heading("#0", text="", anchor="w")
        self.table.column("#0", width=px(170), stretch=False)
        self.table.pack(side="bottom", fill="x", padx=SPACE_L, pady=SPACE_S)
        self.table.tag_configure("diff", foreground=COLORS["accent"], font=app.font_bold)
        self.area = ttk.Frame(st.body, style="Panel.TFrame")
        self.area.pack(fill="both", expand=True)
        self.canvases = [tk.Canvas(self.area, bg=COLORS["viewer_bg"], highlightthickness=0) for _ in range(2)]
        for cv in self.canvases:
            cv._viewer = True
            cv.bind("<Configure>", lambda e=None: self._schedule())
            cv.bind("<Button-4>", lambda e=None: self._wheel(e, 1.25))
            cv.bind("<Button-5>", lambda e=None: self._wheel(e, 0.8))
            cv.bind("<MouseWheel>", lambda e=None: self._wheel(e, 1.25 if getattr(e, "delta", 1) > 0 else 0.8))
            cv.bind("<ButtonPress-1>", self._press)
            cv.bind("<B1-Motion>", self._motion)
        self.win.bind("<Escape>", lambda e=None: self.win.destroy())
        self._fill_table()
        for i, (_label, path, _key) in enumerate(self.items):
            threading.Thread(target=self._load, args=(i, path), daemon=True).start()
        self._poll()

    def _load(self, i: int, path: str) -> None:
        try:
            self.res.put((i, load_pil_image(path, 2600, 2600), None))
        except Exception as exc:
            self.res.put((i, None, str(exc)))

    def _poll(self) -> None:
        if not self.win.winfo_exists():
            return
        try:
            while True:
                i, img, err = self.res.get_nowait()
                self.pils[i] = img if img is not None else err
                self.render()
        except queue.Empty:
            pass
        self.win.after(60, self._poll)

    def _meta(self, path: str, key: str) -> dict:
        m = self.app.meta_record(key, path) or {}
        if not m.get("width"):
            try:
                m = {**mdlib.extract(path), **{k: v for k, v in m.items() if v is not None}}
            except Exception:
                pass
        return m

    def _fill_table(self) -> None:
        metas = [self._meta(p, k) for _l, p, k in self.items]
        self.table.heading("a", text=self.items[0][0], anchor="w")
        self.table.heading("b", text=self.items[1][0], anchor="w")

        def val(m, f, path):
            if f == "filename":
                return os.path.basename(path)
            if f == "folder":
                return safe_text(os.path.dirname(path))
            if f == "dims":
                return f"{m['width']} × {m['height']} px" if m.get("width") else "—"
            if f == "taken":
                return format_date(storage.unix_to_apple(m["taken"])) if m.get("taken") else "—"
            if f == "size":
                return format_size(m["file_size"]) if m.get("file_size") else "—"
            if f == "camera":
                mk, md = (m.get("make") or "").strip(), (m.get("model") or "").strip()
                if mk and md.lower().startswith(mk.split()[0].lower()):
                    return md
                return " ".join(x for x in (mk, md) if x) or "—"
            if f == "focal":
                return f"{m['focal']:g} mm" if m.get("focal") else "—"
            if f == "aperture":
                return f"f/{m['aperture']:g}" if m.get("aperture") else "—"
            if f == "exposure":
                e = m.get("exposure")
                return ("—" if not e else f"1/{round(1 / e)} s" if e < 1 else f"{e:g} s")
            if f == "gps":
                return geo.format_coords(m["gps_lat"], m["gps_lon"]) if m.get("gps_lat") is not None else "—"
            v = m.get(f)
            return "—" if v in (None, "") else str(v)
        for label, f in self.FIELDS:
            a, b = val(metas[0], f, self.items[0][1]), val(metas[1], f, self.items[1][1])
            self.table.insert("", "end", text=label, values=(a, b),
                              tags=("diff",) if a != b and f not in ("filename", "folder") else ())

    def fit(self) -> None:
        self.zoom, self.center = 1.0, (0.5, 0.5)
        self.render()

    def actual(self) -> None:
        img = self.pils[0] if not isinstance(self.pils[0], (str, type(None))) else self.pils[1]
        if img is None or isinstance(img, str):
            return
        cv = self.canvases[0]
        fit = min(cv.winfo_width() / img.width, cv.winfo_height() / img.height)
        self.zoom = max(1.0, 1.0 / fit) if fit < 1 else 1.0
        self.render()

    def swap(self) -> None:
        self.items.reverse()
        self.pils.reverse()
        self.table.delete(*self.table.get_children())
        self._fill_table()
        self.render()

    def _wheel(self, e, factor: float) -> None:
        self.zoom = max(1.0, min(16.0, self.zoom * factor))
        if self.zoom == 1.0:
            self.center = (0.5, 0.5)
        self._schedule()

    def _press(self, e) -> None:
        self._drag = (e.x, e.y, self.center, e.widget)
        if self.mode.get() == "curtain":
            self.split = min(0.98, max(0.02, e.x / max(1, e.widget.winfo_width())))
            self.render()

    def _motion(self, e) -> None:
        if self._drag is None:
            return
        if self.mode.get() == "curtain" and self.zoom == 1.0:
            self.split = min(0.98, max(0.02, e.x / max(1, e.widget.winfo_width())))
            self._schedule(10)
            return
        x0, y0, (cx, cy), cv = self._drag
        img = next((p for p in self.pils if p is not None and not isinstance(p, str)), None)
        if img is None:
            return
        scale = self._scale(img, cv)
        self.center = (min(1, max(0, cx - (e.x - x0) / (img.width * scale))),
                       min(1, max(0, cy - (e.y - y0) / (img.height * scale))))
        self._schedule(15)

    def _scale(self, img, cv) -> float:
        return min(cv.winfo_width() / img.width, cv.winfo_height() / img.height, 1.0) * self.zoom

    def _schedule(self, delay: int = 60) -> None:
        if self._job:
            self.win.after_cancel(self._job)
        self._job = self.win.after(delay, self.render)

    def _view(self, img, cv):
        """Partie visible de l'image (zoom et centre partagés), redimensionnée pour le canevas."""
        cw, ch = max(cv.winfo_width(), 10), max(cv.winfo_height(), 10)
        s = self._scale(img, cv)
        vw, vh = min(img.width, cw / s), min(img.height, ch / s)
        cx, cy = self.center[0] * img.width, self.center[1] * img.height
        x0 = min(max(0, cx - vw / 2), img.width - vw)
        y0 = min(max(0, cy - vh / 2), img.height - vh)
        crop = img.crop((int(x0), int(y0), int(x0 + vw), int(y0 + vh)))
        size = (max(1, int(crop.width * s)), max(1, int(crop.height * s)))
        return crop.resize(size, Image.BILINEAR if s < 2 else Image.NEAREST)

    def render(self) -> None:
        self._job = None
        side = self.mode.get() == "side"
        for cv in self.canvases:
            cv.pack_forget()
        if side:
            self.canvases[0].pack(side="left", fill="both", expand=True, padx=(0, 1))
            self.canvases[1].pack(side="left", fill="both", expand=True)
        else:
            self.canvases[0].pack(fill="both", expand=True)
        self.win.update_idletasks()
        for i, cv in enumerate(self.canvases if side else self.canvases[:1]):
            cv.delete("all")
        if side:
            for i, cv in enumerate(self.canvases):
                self._draw(cv, i)
        else:
            self._draw_curtain(self.canvases[0])

    def _draw(self, cv, i: int) -> None:
        cw, ch = cv.winfo_width(), cv.winfo_height()
        img = self.pils[i]
        if img is None or isinstance(img, str):
            cv.create_text(cw // 2, ch // 2, text="Chargement…" if img is None else f"Image illisible\n{img}",
                           fill=COLORS["viewer_text"], justify="center", width=cw - 40)
        else:
            self.tk[i] = ImageTk.PhotoImage(self._view(img, cv))
            cv.create_image(cw // 2, ch // 2, image=self.tk[i])
        cv.create_text(12, 12, text=self.items[i][0], anchor="nw", fill=COLORS["on_overlay"], font=self.app.font_bold)

    def _draw_curtain(self, cv) -> None:
        cw, ch = cv.winfo_width(), cv.winfo_height()
        imgs = [p for p in self.pils if p is not None and not isinstance(p, str)]
        if len(imgs) < 2:
            cv.create_text(cw // 2, ch // 2, text="Chargement…", fill=COLORS["viewer_text"])
            return
        a = self._view(self.pils[0], cv)
        b = self._view(self.pils[1], cv).resize(a.size, Image.BILINEAR)
        cut = int(a.width * self.split)
        comp = a.copy()
        comp.paste(b.crop((cut, 0, b.width, b.height)), (cut, 0))
        self.tk[0] = ImageTk.PhotoImage(comp)
        x0 = (cw - a.width) // 2
        cv.create_image(cw // 2, ch // 2, image=self.tk[0])
        cv.create_line(x0 + cut, 0, x0 + cut, ch, fill=COLORS["on_overlay"], width=2)
        cv.create_text(x0 + cut - 10, 14, text=self.items[0][0], anchor="ne", fill=COLORS["on_overlay"], font=self.app.font_bold)
        cv.create_text(x0 + cut + 10, 14, text=self.items[1][0], anchor="nw", fill=COLORS["on_overlay"], font=self.app.font_bold)


class ThumbFeeder:
    """Charge des vignettes dans un fil à part (2.9.3) : cache d'iphotor d'abord, sinon le fichier s'il est
    accessible. `on_image(k, image PIL ou None)` est appelée dans le fil Tk."""

    def __init__(self, app: "MainWindow", widget, photos: list, size: int, on_image: Callable):
        self.app, self.widget, self.size, self.on_image = app, widget, size, on_image
        self.out: "queue.Queue[tuple]" = queue.Queue()
        self.cancelled = threading.Event()
        lib, cache = app.library, app.cache

        def run():
            for k, ph in enumerate(photos):
                if self.cancelled.is_set():
                    return
                img = None
                if hasattr(cache, "thumb_cache_path"):
                    base = cache.thumb_cache_path(ph)
                    for path in (base, base[:-4] + "_400.jpg"):
                        if os.path.isfile(path):
                            try:
                                img = load_pil_image(path, size, size)
                                break
                            except Exception:
                                img = None
                if img is None:
                    try:
                        if lib.is_available():
                            path, _o = lib.find_display_file(ph, for_thumbnail=True)
                            if path and file_ext(path) not in VIDEO_EXTS:
                                img = load_pil_image(path, size, size)
                    except Exception:
                        img = None
                self.out.put((k, img))
            self.out.put((None, None))

        threading.Thread(target=run, daemon=True, name="vignettes-carte").start()
        widget.after(30, self._poll)

    def cancel(self) -> None:
        self.cancelled.set()

    def _poll(self) -> None:
        if self.cancelled.is_set():
            return
        try:
            if not self.widget.winfo_exists():
                self.cancel()
                return
        except tk.TclError:
            return
        try:
            for _n in range(12):
                k, img = self.out.get_nowait()
                if k is None:
                    return
                self.on_image(k, img)
        except queue.Empty:
            pass
        self.widget.after(30, self._poll)


class GeoWindow:
    """Carte des photos géolocalisées (2.9.3 : fond OpenStreetMap, zoom, vignettes).

    Coordonnées : index des métadonnées du cache (jamais la bibliothèque). Fond de carte : tuiles
    OpenStreetMap téléchargées à la demande et conservées dans le cache (iphotorlib.tiles) ; réglage
    « Fond de carte OpenStreetMap » pour s'en passer. Les photos sont regroupées selon le zoom : survol
    d'un groupe → bulle de vignettes ; clic → zoom sur le groupe et vignettes sous la carte ; clic sur une
    vignette → la photo en grand, avec ses détails et son emplacement sur le disque.
    """

    CELL = 60                 # taille (points) d'une case de regroupement à l'écran
    STRIP_MAX = 300
    POP_MAX = 300
    RADII = [(0.1, "100 m"), (0.25, "250 m"), (0.5, "500 m"), (1.0, "1 km"), (2.0, "2 km"), (5.0, "5 km"),
             (10.0, "10 km"), (25.0, "25 km"), (50.0, "50 km")]
    DAYS = [(1, "± 1 jour"), (3, "± 3 jours"), (7, "± 7 jours"), (15, "± 15 jours"), (31, "± 1 mois"),
            (92, "± 3 mois"), (366, "± 1 an"), (0, "toutes les années")]
    YEAR_STOPS = ds.YEAR_STOPS

    def __init__(self, app: "MainWindow", points: list, missing: int, from_library: int = 0,
                 focus: Optional[dict] = None, restrict: Optional[tuple] = None):
        self.app = app
        self.points = points
        self.focus: Optional[dict] = None      # « photos proches » : {key, lat, lon, ts, name}
        self.restrict = restrict               # (libellé, clés) : seulement les photos d'une vue
        self._pending_focus = focus
        self._years: dict = {}
        for p in points:
            if p.date is not None:
                try:
                    self._years[id(p)] = time.localtime(p.date).tm_year
                except (OverflowError, OSError, ValueError):
                    pass
        years = sorted(set(self._years.values()))
        self.year_min, self.year_max = (years[0], years[-1]) if years else (None, None)
        self.visible: list = []
        self.gaz = None                        # noms de lieux (iphotorlib.lieux), chargés en arrière-plan
        self._names: dict = {}                 # id(point) → (ville, région, pays) ou None
        self._node_points: dict = {}           # nœud de la liste → points
        self._by_key = {p.key: p for p in points}
        self.highlight = None                  # photo revue dans la visionneuse : (point, photo)
        self.route: list = []                  # itinéraire : étapes (une par jour)
        self.route_note = ""
        self.day_only: Optional[int] = None    # itinéraire : un jour isolé
        self._day_of: dict = {}                # id(point) → indice du jour
        self._play_job = None
        self._play_t = None
        self._play_cur = None
        self._play_seq: list = []
        self._play_k = 0
        self._strip_xs: list = []
        self._strip_keys: list = []
        self._strip_day_x: dict = {}
        self._strip_width = 1
        self._hl_img = None
        self._hl_feeder: Optional[ThumbFeeder] = None
        self.box = geo.bounds(points)
        self.clusters: list = []           # liste de gauche (regroupement fixe)
        self.selected: Optional[int] = None
        self.groups: list = []             # groupes affichés sur la carte : (sx, sy, r, points)
        self.sel_points: list = []         # photos du dernier groupe choisi
        self._sel_ids: set = set()
        self.sel_name = ""
        self.k = min(2.0, max(1.0, UI_SCALE))          # agrandissement des tuiles (écrans HiDPI)
        self.ts = int(round(tilelib.TILE_SIZE * self.k))
        # V4 : sur écran haute densité, tuiles nettes au choix (les 4 tuiles du zoom suivant assemblées puis
        # ramenées à la taille d'affichage, au lieu d'une tuile 256 px agrandie) ; texte des cartes plus petit.
        self.sharp = self.k >= 1.5 and bool(getattr(app.settings, "map_tiles_sharp", False))
        self.z = 3
        self.cx = self.cy = 0.0                         # centre de la vue, en pixels « monde » au zoom z
        self._tile_imgs: "dict[tuple, object]" = {}
        self._drag = None
        self._redraw_job = None
        self._hover_job = None
        self._hover_group = None
        self._pop = None
        self._pop_feeder: Optional[ThumbFeeder] = None
        self._strip_feeder: Optional[ThumbFeeder] = None
        self.viewer: Optional[PhotoViewer] = None
        # coordonnées Mercator normalisées (0..1), calculées une fois
        self._merc = []
        for p in points:
            x, y = tilelib.to_world(p.lat, p.lon, 0)
            self._merc.append((x / tilelib.TILE_SIZE, y / tilelib.TILE_SIZE, p))
        self.tiles_var = tk.BooleanVar(value=app.settings.map_tiles)
        self.store = tilelib.TileStore(os.path.join(CACHE_DIR, "tuiles"),
                                       f"iphotor/{APP_VERSION} (+https://github.com/nouhailler/iphotor)")

        self.win = tk.Toplevel(app.root)
        self.win.title("Carte — iphotor")
        self.win.configure(bg=COLORS["panel"])
        fit_window(self.win, 1280, 820, 820, 520)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        head = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_M))
        head.pack(fill="x")
        ttk.Label(head, image=app.icons.get("pin", 28, "accent"), style="Panel.TLabel").pack(side="left",
                                                                                         padx=(0, SPACE_M))
        txt = ttk.Frame(head, style="Panel.TFrame")      # V3 (A16) : placé après les commandes de droite
        ttk.Label(txt, text="Photos géolocalisées", style="Title.TLabel").pack(anchor="w")
        self.sub = ttk.Label(txt, text="", style="Muted.TLabel", wraplength=px(900), justify="left")
        self.sub.pack(anchor="w", fill="x")
        txt.bind("<Configure>", lambda e: self.sub.configure(wraplength=max(px(200), e.width - px(8))))
        self._sub_base = (f"{format_count(len(points))} photos avec coordonnées GPS"
                          + (f" (dont {format_count(from_library)} d'après la base Photos)" if from_library else "")
                          + (f" ; {format_count(missing)} photos pas encore analysées" if missing else "") + ".")
        self.level = tk.StringVar(value="secteur")
        box = ttk.Combobox(head, state="readonly", width=20, values=[lbl for _n, _s, lbl in geo.LEVELS])
        box.set(dict((n, l) for n, _s, l in geo.LEVELS)["secteur"])
        box.pack(side="right")
        box.bind("<<ComboboxSelected>>", lambda e: (box.selection_clear(), self.level.set(
            next(n for n, _s, l in geo.LEVELS if l == box.get())), self.rebuild()))
        self.level_label = ttk.Label(head, text="Liste par", style="Muted.TLabel")
        self.level_label.pack(side="right", padx=(0, SPACE_S))
        self.level_box = box
        self.muted_var = tk.BooleanVar(value=app.settings.map_tiles_muted)
        ttk.Checkbutton(head, text="atténué", variable=self.muted_var,
                        command=self._toggle_muted).pack(side="right", padx=(0, SPACE_L))
        ttk.Checkbutton(head, text="Fond de carte OpenStreetMap", variable=self.tiles_var,
                        command=self._toggle_tiles).pack(side="right", padx=(0, SPACE_S))
        txt.pack(side="left", fill="x", expand=True)    # V3 (A16) : le titre prend la place restante

        # Filtres (2.11) : période, couleurs par année ; photos proches d'une photo ; photos d'une vue
        bar = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, 0, SPACE_XL, SPACE_S))
        bar.pack(fill="x")
        self.filter_bar = bar
        ttk.Label(bar, text="Période : du", style="Panel.TLabel").pack(side="left")
        year_values = ["—"] + [str(y) for y in years]
        self.year_from = ttk.Combobox(bar, width=11, values=year_values)
        self.year_to = ttk.Combobox(bar, width=11, values=year_values)
        self.year_from.set("—")
        self.year_to.set("—")
        self.year_from.pack(side="left", padx=(SPACE_S, SPACE_S))
        ttk.Label(bar, text="au", style="Panel.TLabel").pack(side="left")
        self.year_to.pack(side="left", padx=(SPACE_S, SPACE_L))
        for b in (self.year_from, self.year_to):
            b.bind("<<ComboboxSelected>>", lambda e, b=b: (b.selection_clear(), self._apply_filters()))
            b.bind("<Return>", lambda e: self._apply_filters())
            b.bind("<FocusOut>", lambda e: self._period_changed())
            Tooltip(b, "Une année (2012), un mois (03/2012) ou un jour (20/03/2012) ; « — » : sans limite")
        self._last_period = None
        self.route_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Itinéraire", variable=self.route_var,
                        command=self._route_changed).pack(side="left", padx=(0, SPACE_L))
        self.colors_var = tk.BooleanVar(value=app.settings.map_year_colors)
        ttk.Checkbutton(bar, text="Couleurs selon l'année", variable=self.colors_var,
                        command=self._toggle_colors).pack(side="left", padx=(0, SPACE_L))
        self.ctx = ttk.Frame(bar, style="Panel.TFrame")
        self.ctx_label = ttk.Label(self.ctx, text="", style="Panel.TLabel", image=app.icons.get("pin", 16, "favorite"),
                                   compound="left")
        self.ctx_label.pack(side="left", padx=(0, SPACE_S))
        self.focus_box = ttk.Frame(self.ctx, style="Panel.TFrame")
        ttk.Label(self.focus_box, text="rayon", style="Muted.TLabel").pack(side="left")
        self.radius_box = ttk.Combobox(self.focus_box, state="readonly", width=7, values=[l for _v, l in self.RADII])
        self.radius_box.set(min(self.RADII, key=lambda t: abs(t[0] - app.settings.map_radius_km))[1])
        self.radius_box.pack(side="left", padx=(SPACE_S, SPACE_M))
        ttk.Label(self.focus_box, text="dates", style="Muted.TLabel").pack(side="left")
        self.days_box = ttk.Combobox(self.focus_box, state="readonly", width=16, values=[l for _v, l in self.DAYS])
        self.days_box.set(dict(self.DAYS).get(app.settings.map_days, "± 7 jours"))
        self.days_box.pack(side="left", padx=(SPACE_S, SPACE_M))
        for b in (self.radius_box, self.days_box):
            b.bind("<<ComboboxSelected>>", lambda e, b=b: (b.selection_clear(), self._focus_changed()))
        ttk.Button(self.ctx, text="Toute la carte", command=self.clear_context).pack(side="left")
        self.count_label = ttk.Label(bar, text="", style="Muted.TLabel")
        self.count_label.pack(side="right")
        # Itinéraire (2.14) : jours, interrupteurs, lecture — affichée seulement avec l'itinéraire
        self.route_bar = ttk.Frame(self.win, style="Panel.TFrame", padding=(SPACE_XL, 0, SPACE_XL, SPACE_S))
        self.chips = tk.Frame(self.route_bar, bg=COLORS["panel"])
        self.chips._panel = True
        self.chips.pack(side="left")
        self.play_btn = ttk.Button(self.route_bar, text="▶ Lecture", command=self.toggle_play)
        self.play_btn.pack(side="right")
        Tooltip(self.play_btn, "Rejouer le voyage photo par photo (le trajet avance, la carte suit)")
        self.lines_var, self.arrows_var = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        self.groups_var, self.stops_var = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        for text, var, tip in (("Arrêts", self.stops_var, "Relier les arrêts (photos à moins de 50 m et 30 min) "
                                                          "plutôt que chaque photo"),
                               ("Groupes", self.groups_var, "Cercles des groupes de photos"),
                               ("Flèches", self.arrows_var, "Chevrons du sens de parcours (zoom 12 et plus)"),
                               ("Lignes", self.lines_var, "Trait de l'itinéraire")):
            cb = ttk.Checkbutton(self.route_bar, text=text, variable=var, command=self.redraw)
            cb.pack(side="right", padx=(0, SPACE_M))
            Tooltip(cb, tip)

        foot = ttk.Frame(self.win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Separator(self.win, orient="horizontal").pack(side="bottom", fill="x")
        ttk.Button(foot, text="Fermer", style="Accent.TButton", command=self.close).pack(side="right")
        ttk.Button(foot, text="Ouvrir dans OpenStreetMap…", image=app.icons.get("external", 16), compound="left",
                   command=self.open_osm).pack(side="right", padx=(0, SPACE_S))
        ttk.Button(foot, text="Copier les coordonnées", command=self.copy_coords).pack(side="right", padx=(0, SPACE_S))
        ttk.Button(foot, text="Afficher les photos dans la grille", image=app.icons.get("photos", 16), compound="left",
                   command=self.show_grid).pack(side="left")
        ttk.Button(foot, text="Tout voir", command=self.fit_all).pack(side="left", padx=(SPACE_S, 0))
        ttk.Button(foot, text="−", width=3, command=lambda: self.zoom_at(-1)).pack(side="left", padx=(SPACE_S, 0))
        ttk.Button(foot, text="+", width=3, command=lambda: self.zoom_at(1)).pack(side="left", padx=(2, 0))
        self.coord = ttk.Label(foot, text="", style="Footer.TLabel")
        self.coord.pack(side="left", padx=(SPACE_M, 0))

        body = tk.PanedWindow(self.win, orient="horizontal", sashwidth=5, bg=COLORS["panel"], bd=0)
        body.pack(fill="both", expand=True, padx=SPACE_L, pady=SPACE_S)
        left = ttk.Frame(body, style="Panel.TFrame")
        self.places_box = ttk.Frame(left, style="Panel.TFrame", padding=(0, 0, 0, SPACE_S))
        self.places_msg = ttk.Label(self.places_box, text="", style="Small.TLabel", wraplength=px(300),
                                    justify="left")
        self.places_msg.pack(anchor="w", fill="x")
        self.places_btn = ttk.Button(self.places_box, text="Télécharger les noms de lieux…",
                                     image=app.icons.get("export", 16), compound="left", command=self.install_places)
        self.places_btn.pack(anchor="w", pady=(SPACE_XS, 0))
        self.places_box.pack(side="top", fill="x")
        self.attrib = ttk.Label(left, text="", style="Muted.TLabel")
        self.attrib.pack(side="bottom", anchor="w", pady=(SPACE_XS, 0))
        self.tree = ttk.Treeview(left, columns=("n",), show="tree headings", selectmode="browse", style="Item.Treeview")
        self.tree.heading("#0", text="Lieu", anchor="w")
        self.tree.heading("n", text="Photos", anchor="e")
        self.tree.column("n", width=px(80), anchor="e", stretch=False)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree)
        body.add(left, minsize=px(240), width=px(330))

        right = ttk.Frame(body, style="Panel.TFrame")
        strip_box = ttk.Frame(right, style="Panel.TFrame")
        strip_box.pack(side="bottom", fill="x", pady=(SPACE_S, 0))
        self.strip_title = ttk.Label(strip_box, text="Cliquez sur un groupe de la carte pour voir ses photos.",
                                     style="Muted.TLabel")
        self.strip_title.pack(anchor="w")
        self.strip_px = px(100)
        self.strip = tk.Canvas(strip_box, bg=COLORS["panel"], highlightthickness=0, height=self.strip_px + px(12))
        ssb = ttk.Scrollbar(strip_box, orient="horizontal", command=self.strip.xview)
        self.strip.configure(xscrollcommand=ssb.set)
        self.strip.pack(fill="x")
        ssb.pack(fill="x")
        for seq, d in (("<Button-4>", -3), ("<Button-5>", 3)):
            self.strip.bind(seq, lambda e, d=d: self.strip.xview_scroll(d, "units"))
        self.strip.bind("<MouseWheel>", lambda e: self.strip.xview_scroll(-3 if e.delta > 0 else 3, "units"))
        self.strip.tag_bind("thumb", "<Enter>", self._strip_enter)
        self.strip.tag_bind("thumb", "<Leave>", self._strip_leave)
        self.strip.tag_bind("daylabel", "<Enter>", lambda e: self.strip.configure(cursor="hand2"))
        self.strip.tag_bind("daylabel", "<Leave>", lambda e: self.strip.configure(cursor=""))
        self.strip.tag_bind("daylabel", "<Button-1>", self._strip_day_click)
        self.strip.tag_bind("thumb", "<Button-1>", self._strip_click)
        self._strip_imgs: dict = {}
        self._strip_photos: list = []
        self.map = tk.Canvas(right, bg=COLORS["well"], highlightthickness=0)
        self.map.pack(side="top", fill="both", expand=True)
        body.add(right, minsize=px(420))
        m = self.map
        m.bind("<Configure>", lambda e: self._schedule_redraw(first=not self._ready))
        m.bind("<Motion>", self._on_motion)
        m.bind("<Leave>", lambda e: self._leave_map())
        m.bind("<ButtonPress-1>", self._press)
        m.bind("<B1-Motion>", self._drag_move)
        m.bind("<ButtonRelease-1>", self._release)
        m.bind("<Double-Button-1>", lambda e: self.zoom_at(1, e.x, e.y))
        m.bind("<Button-4>", lambda e: self.zoom_at(1, e.x, e.y))
        m.bind("<Button-5>", lambda e: self.zoom_at(-1, e.x, e.y))
        m.bind("<MouseWheel>", lambda e: self.zoom_at(1 if e.delta > 0 else -1, e.x, e.y))
        for seq, d in (("<KeyPress-plus>", 1), ("<KeyPress-KP_Add>", 1), ("<KeyPress-minus>", -1),
                       ("<KeyPress-KP_Subtract>", -1)):
            self.win.bind(seq, lambda e, d=d: self.zoom_at(d))
        self.win.bind("<Escape>", lambda e: self.close())
        self._ready = False
        self._update_sub()
        self._apply_filters(refit=False)
        self.win.after(100, self._poll_tiles)
        self.load_places()

    # -- projection --------------------------------------------------------------------------
    def _world(self, mx: float, my: float, z: Optional[int] = None) -> tuple[float, float]:
        n = self.ts * (2 ** (self.z if z is None else z))
        return mx * n, my * n

    def _screen(self, mx: float, my: float) -> tuple[float, float]:
        wx, wy = self._world(mx, my)
        return wx - self.cx + self.map.winfo_width() / 2, wy - self.cy + self.map.winfo_height() / 2

    def _latlon_at(self, x: float, y: float) -> tuple[float, float]:
        wx = (x - self.map.winfo_width() / 2 + self.cx) / self.k
        wy = (y - self.map.winfo_height() / 2 + self.cy) / self.k
        return tilelib.from_world(wx, wy, self.z)

    def _center_on(self, lat: float, lon: float, z: int) -> None:
        self.z = max(tilelib.MIN_ZOOM, min(tilelib.MAX_ZOOM, int(z)))
        x, y = tilelib.to_world(lat, lon, self.z)
        self.cx, self.cy = x * self.k, y * self.k

    def _fit(self, pts: list) -> None:
        w, h = max(200, self.map.winfo_width()), max(200, self.map.winfo_height())
        if not pts:
            self._center_on(30, 0, 2)
            return
        lat0, lat1 = min(p.lat for p in pts), max(p.lat for p in pts)
        lon0, lon1 = min(p.lon for p in pts), max(p.lon for p in pts)
        z = tilelib.fit_zoom(lat0, lat1, lon0, lon1, int(w / self.k), int(h / self.k))
        if lat1 - lat0 < 1e-4 and lon1 - lon0 < 1e-4:
            z = 16
        self._center_on((lat0 + lat1) / 2, (lon0 + lon1) / 2, min(z, 17))

    def fit_all(self) -> None:
        self._fit([p for _x, _y, p in self.visible] or self.points)
        self.redraw()

    def zoom_at(self, d: int, x: Optional[float] = None, y: Optional[float] = None) -> None:
        nz = max(tilelib.MIN_ZOOM, min(tilelib.MAX_ZOOM, self.z + d))
        if nz == self.z:
            return
        w, h = self.map.winfo_width(), self.map.winfo_height()
        if x is None:
            x, y = w / 2, h / 2
        # le point sous la souris reste en place
        wx, wy = x - w / 2 + self.cx, y - h / 2 + self.cy
        f = 2 ** (nz - self.z)
        self.cx, self.cy = wx * f - (x - w / 2), wy * f - (y - h / 2)
        self.z = nz
        self.store.forget_pending()
        self._hide_pop()
        self.redraw()

    # -- dessin ------------------------------------------------------------------------------
    def _schedule_redraw(self, first: bool = False) -> None:
        if first and self.map.winfo_width() > 50:
            self._ready = True
            if self._pending_focus is not None:
                f, self._pending_focus = self._pending_focus, None
                self.set_focus(f)
                return
            self._fit([p for _x, _y, p in self.visible] or self.points)
        if self._redraw_job is not None:
            self.win.after_cancel(self._redraw_job)
        self._redraw_job = self.win.after(40, self.redraw)

    def _toggle_muted(self) -> None:
        self.app.settings.map_tiles_muted = bool(self.muted_var.get())
        self.app.settings.save()
        self._tile_imgs.clear()
        self.redraw()

    def set_sharp(self, on: bool) -> None:
        """V4 : tuiles nettes (écrans haute densité), appliqué à la carte ouverte."""
        self.sharp = self.k >= 1.5 and bool(on)
        self._tile_imgs.clear()
        self.store.forget_pending()
        self.redraw()

    def _sharp_tile(self, z: int, x: int, y: int):
        """V4 : tuile assemblée à partir des 4 tuiles du zoom z+1 (512 px), ou None si l'une manque
        (elles sont alors demandées ; la tuile agrandie sert en attendant, si elle est en cache)."""
        parts = tilelib.child_tiles(z, x, y)
        paths = [self.store.cached(*k) for k in parts]
        if not all(paths):
            for k, pth in zip(parts, paths):
                if not pth:
                    self.store.request(*k)
            return None
        try:
            ts0 = tilelib.TILE_SIZE
            pil = Image.new("RGB", (2 * ts0, 2 * ts0))
            for n, pth in enumerate(paths):
                with Image.open(pth) as im:
                    pil.paste(im.convert("RGB"), ((n % 2) * ts0, (n // 2) * ts0))
            return pil.resize((self.ts, self.ts), Image.LANCZOS) if self.ts != 2 * ts0 else pil
        except Exception:
            return None

    def _tile_image(self, z: int, x: int, y: int):
        sharp = self.sharp and z < tilelib.MAX_ZOOM
        key = ("s", z, x, y) if sharp else (z, x, y)
        img = self._tile_imgs.get(key)
        if img is not None:
            return img
        pil = self._sharp_tile(z, x, y) if sharp else None
        if pil is None and sharp:
            key = (z, x, y)                     # en attendant les tuiles du zoom suivant
            img = self._tile_imgs.get(key)
            if img is not None:
                return img
        path = None if pil is not None else self.store.cached(z, x, y)
        if pil is None and not path:
            return None
        try:
            if pil is None:
                with Image.open(path) as im:
                    pil = im.convert("RGB")
                if self.ts != tilelib.TILE_SIZE:
                    pil = pil.resize((self.ts, self.ts), Image.LANCZOS)
            if self.muted_var.get():               # fond désaturé et éclairci : les tracés ressortent
                pil = ImageEnhance.Brightness(ImageEnhance.Color(pil).enhance(0.3)).enhance(1.06)
            img = ImageTk.PhotoImage(pil, master=self.map)
        except Exception:
            return None
        if len(self._tile_imgs) > 400:
            for old in list(self._tile_imgs)[:150]:
                del self._tile_imgs[old]
        self._tile_imgs[key] = img
        return img

    def redraw(self) -> None:
        self._redraw_job = None
        m = self.map
        w, h = m.winfo_width(), m.winfo_height()
        if w < 50 or not self._ready:
            return
        m.delete("all")
        z, ts = self.z, self.ts
        n = 2 ** z
        left, top = self.cx - w / 2, self.cy - h / 2
        if self.tiles_var.get():
            tx0, tx1 = int(left // ts), int((left + w) // ts)
            ty0, ty1 = max(0, int(top // ts)), min(n - 1, int((top + h) // ts))
            for ty in range(ty0, ty1 + 1):
                for tx in range(tx0, tx1 + 1):
                    sx, sy = tx * ts - left, ty * ts - top
                    img = self._tile_image(z, tx % n, ty)
                    if img is not None:
                        m.create_image(sx, sy, image=img, anchor="nw", tags=("tile",))
                    else:
                        m.create_rectangle(sx, sy, sx + ts, sy + ts, fill=COLORS["well"], outline=COLORS["card_border"],
                                           tags=("tile",))
                        if not (self.sharp and z < tilelib.MAX_ZOOM):   # mode net : tuiles z+1 déjà demandées
                            self.store.request(z, tx % n, ty)
        else:
            self._draw_graticule(w, h)
        self._draw_focus()
        self._draw_route(w, h)
        self._draw_groups(w, h)
        self._draw_highlight(w, h)
        self._draw_play()
        self._draw_legend(w, h)
        # attribution (obligatoire avec les tuiles OpenStreetMap)
        if self.tiles_var.get():
            text = tilelib.ATTRIBUTION
            tw = self.app.font_small.measure(text) + px(12)
            th = self.app.font_small.metrics("linespace") + px(4)
            m.create_rectangle(w - tw, h - th, w, h, fill=COLORS["map_card"], outline="", stipple="gray75")
            m.create_text(w - px(6), h - px(2), text=text, anchor="se", fill=COLORS["map_attrib_text"], font=self.app.font_small)
        if self.tiles_var.get() and not self.store.online:
            msg = "Fond de carte indisponible (pas de connexion) : seules les zones déjà vues s'affichent."
            m.create_text(px(10), px(10), text=msg, anchor="nw", fill=COLORS["missing"], font=self.app.font_small)
        self._update_sub()

    def _draw_graticule(self, w: int, h: int) -> None:
        m = self.map
        lat_a, lon_a = self._latlon_at(0, 0)
        lat_b, lon_b = self._latlon_at(w, h)
        step = geo.grid_step(max(abs(lat_a - lat_b), abs(lon_b - lon_a)))
        import math as _m
        lon = _m.floor(lon_a / step) * step
        while lon <= lon_b:
            x, _y = self._screen(*[v / tilelib.TILE_SIZE for v in tilelib.to_world(0, lon, 0)])
            m.create_line(x, 0, x, h, fill=COLORS["card_border"])
            m.create_text(x + 3, h - 3, text=f"{lon:g}°", anchor="sw", fill=COLORS["faint"], font=self.app.font_badge)
            lon += step
        lat = _m.floor(lat_b / step) * step
        while lat <= lat_a:
            _x, y = self._screen(*[v / tilelib.TILE_SIZE for v in tilelib.to_world(lat, 0, 0)])
            m.create_line(0, y, w, y, fill=COLORS["card_border"])
            m.create_text(3, y - 2, text=f"{lat:g}°", anchor="sw", fill=COLORS["faint"], font=self.app.font_badge)
            lat += step

    # V3 : couleurs des groupes dans le design system (COLORS["map_group"], COLORS["map_single"])

    def _group_radius(self, n: int) -> float:
        if n == 1:
            return px(5)
        r = min(px(22), max(px(12), px(10) + 1.5 * n ** 0.5 * UI_SCALE))
        return max(r, self.app.fonts["badge"].measure(format_count(n)) / 2 + px(5))

    def _draw_groups(self, w: int, h: int) -> None:
        """Regroupe les photos visibles par cases à l'écran, fusionne les cercles qui se chevauchent, puis
        dessine : un point pour une photo seule, un cercle numéroté pour un groupe."""
        m = self.map
        self.groups = []
        route_on = self.route_var.get() and bool(self.route)
        if route_on and not self.groups_var.get():
            return
        allowed = self.route[self.day_only]["ids"] if route_on and self.day_only is not None else None
        play_t = self._play_t
        cell = px(self.CELL)
        cells: dict = {}
        margin = cell
        for mx, my, p in self.visible:
            if allowed is not None and id(p) not in allowed:
                continue
            if play_t is not None and (p.date is None or p.date > play_t):
                continue
            sx, sy = self._screen(mx, my)
            if -margin <= sx <= w + margin and -margin <= sy <= h + margin:
                g = cells.setdefault((int(sx // cell), int(sy // cell)), [0.0, 0.0, []])
                g[0] += sx
                g[1] += sy
                g[2].append(p)
        groups = [[sx / len(pts), sy / len(pts), pts] for sx, sy, pts in cells.values()]
        groups.sort(key=lambda g: -len(g[2]))
        for _pass in range(3):                     # fusion des cercles qui se chevauchent
            kept: list = []
            merged = False
            for g in groups:
                rg = self._group_radius(len(g[2]))
                for k in kept:
                    rk = self._group_radius(len(k[2]))
                    if (k[0] - g[0]) ** 2 + (k[1] - g[1]) ** 2 < ((rk + rg) * 0.9) ** 2:
                        n0, n1 = len(k[2]), len(g[2])
                        k[0] = (k[0] * n0 + g[0] * n1) / (n0 + n1)
                        k[1] = (k[1] * n0 + g[1] * n1) / (n0 + n1)
                        k[2] = k[2] + g[2]
                        merged = True
                        break
                else:
                    kept.append(g)
            groups = kept
            if not merged:
                break
        fb = self.app.fonts["badge"]
        for sx, sy, pts in sorted(groups, key=lambda g: len(g[2])):
            nb = len(pts)
            r = self._group_radius(nb)
            sel = (not route_on and len(self.sel_points) < len(self.visible) and id(pts[0]) in self._sel_ids)
            if route_on:
                days = Counter(self._day_of.get(id(p)) for p in pts)
                di = days.most_common(1)[0][0]
                fill = self._route_color(di) if di is not None else COLORS["map_group"]
            elif self.colors_var.get():
                fill = self._year_color(pts)
            else:
                fill = COLORS["map_group"] if nb > 1 else COLORS["map_single"]
            if nb == 1:
                m.create_oval(sx - r, sy - r, sx + r, sy + r, fill=fill, outline=COLORS["map_outline"], width=max(1, px(1.5)))
            else:
                if sel:
                    m.create_oval(sx - r - px(4), sy - r - px(4), sx + r + px(4), sy + r + px(4), outline=COLORS["map_place_ring"],
                                  width=max(2, px(2)))
                m.create_oval(sx - r, sy - r, sx + r, sy + r, fill=fill, outline=COLORS["map_outline"], width=max(1, px(1.5)))
                m.create_text(sx, sy, text=format_count(nb), fill=COLORS["on_overlay"], font=fb)
            self.groups.append((sx, sy, max(r, px(7)), pts))

    # -- itinéraire (2.13, nettoyé en 2.14) -------------------------------------------------------------
    ROUTE_MAX = 30000
    STOP_M = voyagelib.STOP_M        # arrêt : photos à moins de 50 m l'une de l'autre…
    STOP_GAP = voyagelib.STOP_GAP    # … et à moins de 30 min d'écart
    TOWN_KM = voyagelib.TOWN_KM      # vue éloignée (zoom < 12) : arrêts fusionnés à l'échelle d'une ville
    CHIPS_MAX = 20

    def _route_changed(self) -> None:
        self._stop_play()
        self.day_only = None
        if self.route_var.get() and not self.sel_points and 0 < len(self.visible) <= self.ROUTE_MAX:
            pts = [p for _x, _y, p in self.visible]       # bandeau rangé par jour pour toute la carte filtrée
            self.select_points(pts, self._group_name(pts))
            if self._ready:
                self._fit(pts)
        else:
            self._build_route()
            self._fill_strip() if self.sel_points else None
        self._update_route_bar()
        self.redraw()

    @staticmethod
    def _aggregate(items: list, max_km: float, max_gap: Optional[float]) -> list:
        """Regroupe des éléments consécutifs proches (et rapprochés dans le temps) en arrêts.
        V4 : calcul partagé avec les carnets de voyages (iphotorlib/voyage.py)."""
        return voyagelib.aggregate(items, max_km, max_gap)

    def _build_route(self) -> None:
        """Photos datées de la sélection (sinon de la carte filtrée), dans l'ordre chronologique, une étape
        par jour ; chaque jour est réduit en arrêts (photos proches et rapprochées dans le temps), et en
        arrêts « ville » pour la vue éloignée. Calculé une fois par changement de sélection ou de filtre."""
        self.route = []
        self.route_note = ""
        self.day_only = None
        self._day_of = {}
        if not self.route_var.get():
            self._update_route_label()
            self._update_route_bar()
            return
        if self.sel_points:
            ids = self._sel_ids
            src = [(mx, my, p) for mx, my, p in self._merc if id(p) in ids]
        else:
            src = list(self.visible)
        dated = [t for t in src if t[2].date is not None]
        if len(dated) > self.ROUTE_MAX:
            self.route_note = (f"Itinéraire : trop de photos ({format_count(len(dated))}) — choisissez une période, "
                               "un lieu dans la liste ou un groupe sur la carte.")
            self._update_route_label()
            self._update_route_bar()
            return
        dated.sort(key=lambda t: t[2].date)
        days: dict = {}
        for t in dated:
            d = time.localtime(t[2].date)
            days.setdefault((d.tm_year, d.tm_mon, d.tm_mday), []).append(t)
        for n, (day, pts) in enumerate(sorted(days.items()), start=1):
            items = [{"lat": p.lat, "lon": p.lon, "mx": mx, "my": my, "n": 1, "t0": p.date, "t1": p.date,
                      "pts": [p]} for mx, my, p in pts]
            stops = self._aggregate(items, self.STOP_M / 1000.0, self.STOP_GAP)
            towns = self._aggregate(stops, self.TOWN_KM, None)
            km = sum(geo.distance_km(a["lat"], a["lon"], b["lat"], b["lon"]) for a, b in zip(stops, stops[1:]))
            for _x, _y, p in pts:
                self._day_of[id(p)] = n - 1
            self.route.append({"n": n, "day": day, "pts": pts, "raw": items, "stops": stops, "towns": towns,
                               "km": km, "ids": {id(p) for _x, _y, p in pts},
                               "label": f"J{n} · {day[2]:02d}/{day[1]:02d}/{day[0]}"})
        self._update_route_label()
        self._update_route_bar()

    def _days_shown(self) -> list:
        if self.day_only is not None and self.day_only < len(self.route):
            return [self.day_only]
        return list(range(len(self.route)))

    def _update_route_label(self) -> None:
        n = len(self.visible)
        base = f"{plural(n, 'photo')} sur la carte" if n != len(self.points) else plural(n, "photo")
        if self.route_var.get():
            if self.route_note:
                base = self.route_note
            elif self.route:
                shown = [self.route[i] for i in self._days_shown()]
                km = sum(d["km"] for d in shown)
                nb = sum(len(d["pts"]) for d in shown)
                stops = sum(len(d["stops"]) for d in shown)
                first, last = shown[0]["day"], shown[-1]["day"]
                when = (f"le {first[2]:02d}/{first[1]:02d}/{first[0]}" if first == last else
                        f"du {first[2]:02d}/{first[1]:02d}/{first[0]} au {last[2]:02d}/{last[1]:02d}/{last[0]}")
                what = shown[0]["label"].split(" · ")[0] if len(shown) == 1 else plural(len(shown), "jour")
                where = " dans la sélection" if self.sel_points else ""
                base = (f"Itinéraire{where} : {what}, {plural(nb, 'photo')}, {plural(stops, 'arrêt')}, "
                        f"≈ {km:.1f} km entre arrêts à vol d'oiseau, {when}").replace(".", ",")
            else:
                base = "Itinéraire : aucune photo datée dans la sélection."
        self.count_label.config(text=base)

    def _route_color(self, i: int) -> str:
        n = len(self.route)
        return self._palette(i / max(1, n - 1)) if n > 1 else COLORS["accent_fill"]

    # puces J1…Jn, interrupteurs, lecture
    def _update_route_bar(self) -> None:
        bar = self.route_bar
        for wdg in self.chips.winfo_children():
            wdg.destroy()
        if not self.route_var.get() or not self.route:
            bar.pack_forget()
            return
        bar.pack(fill="x", after=self.filter_bar)
        fs = self.app.fonts["small"]

        def chip(text, bg, fg, idx):
            sel = (self.day_only == idx)
            lab = tk.Label(self.chips, text=text, bg=bg, fg=fg, font=self.app.fonts["small_bold"] if sel else fs,
                           padx=px(8), pady=px(2), cursor="hand2", relief="solid" if sel else "flat",
                           bd=max(1, px(2)) if sel else 0)
            lab.pack(side="left", padx=(0, px(4)))
            lab.bind("<Button-1>", lambda e, i=idx: self.isolate_day(i))
            Tooltip(lab, "Tous les jours" if idx is None else
                    f"{self.route[idx]['label']} : {plural(len(self.route[idx]['pts']), 'photo')} — clic : ce jour seul")
        chip("Tous", COLORS["card"], COLORS["text"], None)
        if len(self.route) <= self.CHIPS_MAX:
            for i, d in enumerate(self.route):
                chip(f"J{d['n']} {d['day'][2]:02d}/{d['day'][1]:02d} · {len(d['pts'])}", self._route_color(i), COLORS["on_overlay"], i)
        else:
            box = ttk.Combobox(self.chips, state="readonly", width=24,
                               values=[f"{d['label']} ({len(d['pts'])})" for d in self.route])
            if self.day_only is not None:
                box.current(self.day_only)
            box.pack(side="left")
            box.bind("<<ComboboxSelected>>", lambda e: (box.selection_clear(), self.isolate_day(box.current())))

    def isolate_day(self, i: Optional[int]) -> None:
        """Un jour seul (trajet, groupes, bandeau), ou tous les jours si i vaut None."""
        self._stop_play()
        self.day_only = i if i is not None and 0 <= i < len(self.route) else None
        self._update_route_bar()
        self._update_route_label()
        if self._ready:
            pts = ([p for _x, _y, p in self.route[self.day_only]["pts"]] if self.day_only is not None
                   else [p for d in self.route for _x, _y, p in d["pts"]])
            if pts:
                self._fit(pts)
        self._scroll_strip_to_day(self.day_only)
        self.redraw()

    def _scroll_strip_to_day(self, i: Optional[int]) -> None:
        if i is None or not getattr(self, "_strip_day_x", None):
            return
        x = self._strip_day_x.get(self.route[i]["day"])
        total = max(1, self._strip_width)
        if x is not None:
            self.strip.xview_moveto(max(0.0, (x - px(8)) / total))

    def _draw_route(self, w: int, h: int) -> None:
        if not self.route_var.get() or not self.route or not self.lines_var.get():
            return
        m = self.map
        lw = max(3, px(3))
        z = self.z
        level = "towns" if z < 12 else ("stops" if self.stops_var.get() else "raw")
        arrows = self.arrows_var.get() and z >= 12
        arrow_every = px(160) if z >= 15 else px(240)
        margin = px(24)
        play_t = self._play_t

        def inside(x, y):
            return -margin <= x <= w + margin and -margin <= y <= h + margin
        prev_end = None
        markers = []
        for i in self._days_shown():
            d = self.route[i]
            color = self._route_color(i)
            coords = []
            for st in d[level]:
                if play_t is not None and st["t0"] > play_t:
                    break
                sx, sy = self._screen(st["mx"], st["my"])
                if not coords or abs(sx - coords[-1][0]) + abs(sy - coords[-1][1]) >= px(3):
                    coords.append((sx, sy))
            if not coords:
                continue
            if prev_end is not None and self.day_only is None and inside(*prev_end) and inside(*coords[0]):
                m.create_line(prev_end[0], prev_end[1], coords[0][0], coords[0][1], fill=COLORS["map_route_off"],
                              width=max(1, px(1)), dash=(2, 6), tags=("route",))
            # segments dans le cadre : trait plein ; segments qui sortent du cadre : pointillés très fins
            run: list = []
            for a, b in zip(coords, coords[1:]):
                if inside(*a) and inside(*b):
                    if not run:
                        run = [a]
                    run.append(b)
                    continue
                if len(run) >= 2:
                    self._route_polyline(run, color, lw, arrows, arrow_every)
                run = []
                m.create_line(a[0], a[1], b[0], b[1], fill=color, width=1, dash=(2, 5), tags=("route",))
            if len(run) >= 2:
                self._route_polyline(run, color, lw, arrows, arrow_every)
            if not self.groups_var.get():                 # sans groupes : un point par arrêt
                r = px(4)
                for (sx, sy) in coords:
                    if inside(sx, sy):
                        m.create_oval(sx - r, sy - r, sx + r, sy + r, fill=color, outline=COLORS["map_outline"], width=1,
                                      tags=("route",))
            prev_end = coords[-1]
            markers.append((coords[0], i, d))
        r = px(10)
        fb = self.app.fonts["badge"]
        for (sx, sy), i, d in markers:
            if inside(sx, sy):
                tag = f"day{i}"
                m.create_oval(sx - r, sy - r, sx + r, sy + r, fill=self._route_color(i), outline=COLORS["map_outline"],
                              width=max(2, px(2)), tags=("route", "daymark", tag))
                m.create_text(sx, sy, text=str(d["n"]), fill=COLORS["on_overlay"], font=fb, tags=("route", "daymark", tag))
        if prev_end is not None and inside(*prev_end) and play_t is None:          # arrivée
            sx, sy = prev_end
            m.create_rectangle(sx - px(5), sy - px(5), sx + px(5), sy + px(5), fill=COLORS["map_mark"], outline=COLORS["map_card"],
                               width=max(1, px(1)), tags=("route",))

    def _route_polyline(self, coords: list, color: str, lw: int, arrows: bool, every: float) -> None:
        m = self.map
        flat = [v for c in coords for v in c]
        m.create_line(*flat, fill=COLORS["map_outline"], width=lw + max(2, px(2)), capstyle="round", joinstyle="round",
                      tags=("route",))
        m.create_line(*flat, fill=color, width=lw, dash=(10, 6), capstyle="round", joinstyle="round", tags=("route",))
        if not arrows:
            return
        run = every / 2
        a = px(6)
        for (x0, y0), (x1, y1) in zip(coords, coords[1:]):
            seg = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            if seg < 1:
                continue
            ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
            pos = every - run
            while pos <= seg:                       # chevrons espacés régulièrement le long du trajet
                cx, cy = x0 + ux * pos, y0 + uy * pos
                m.create_line(cx - ux * a - uy * a, cy - uy * a + ux * a, cx, cy, cx - ux * a + uy * a,
                              cy - uy * a - ux * a, fill=COLORS["map_outline"], width=lw + 2, capstyle="round",
                              joinstyle="round", tags=("route",))
                m.create_line(cx - ux * a - uy * a, cy - uy * a + ux * a, cx, cy, cx - ux * a + uy * a,
                              cy - uy * a - ux * a, fill=color, width=max(2, lw - 1), capstyle="round",
                              joinstyle="round", tags=("route",))
                pos += every
            run = (run + seg) % every

    def _day_at_current(self) -> Optional[int]:
        for t in self.map.gettags("current"):
            if t.startswith("day") and t[3:].isdigit():
                return int(t[3:])
        return None

    def _open_day(self, i: int) -> None:
        self.isolate_day(None if self.day_only == i else i)

    # lecture du voyage, photo par photo
    PLAY_MS = 700

    def toggle_play(self) -> None:
        if self._play_job is not None:
            self._stop_play()
            return
        seq = [st for i in self._days_shown() for st in self.route[i]["raw"]] if self.route else []
        if not seq:
            return
        self._play_seq = seq
        self._play_k = 0
        self.play_btn.config(text="⏸ Pause")
        self._play_step()

    def _stop_play(self) -> None:
        if getattr(self, "_play_job", None) is not None:
            self.win.after_cancel(self._play_job)
        self._play_job = None
        self._play_t = None
        self._play_cur = None
        if hasattr(self, "play_btn"):
            self.play_btn.config(text="▶ Lecture")

    def _play_step(self) -> None:
        self._play_job = None
        if not self.win.winfo_exists() or self._play_k >= len(self._play_seq):
            self._stop_play()
            self.redraw()
            return
        st = self._play_seq[self._play_k]
        p = st["pts"][0]
        self._play_t = st["t1"]
        self._play_cur = p
        sx, sy = self._screen(st["mx"], st["my"])
        w, h = self.map.winfo_width(), self.map.winfo_height()
        if not (px(40) <= sx <= w - px(40) and px(40) <= sy <= h - px(40)):     # suivre le trajet
            self.cx += sx - w / 2
            self.cy += sy - h / 2
        when = time.strftime("%d/%m/%Y %H:%M", time.localtime(p.date))
        place = self._place_text(self._names.get(id(p))) if self._names else ""
        self.coord.config(text=f"▶ {when} — {p.label or ''} {('— ' + place) if place else ''}".strip())
        self._mark_strip_key(p.key)
        self.redraw()
        self._play_k += 1
        self._play_job = self.win.after(self.PLAY_MS, self._play_step)

    def _draw_play(self) -> None:
        p = self._play_cur
        if p is None:
            return
        mx, my = [v / tilelib.TILE_SIZE for v in tilelib.to_world(p.lat, p.lon, 0)]
        sx, sy = self._screen(mx, my)
        for r, wdt in ((px(16), max(2, px(2))), (px(9), max(3, px(3)))):
            self.map.create_oval(sx - r, sy - r, sx + r, sy + r, outline=COLORS["map_place_ring"], width=wdt, tags=("play",))

    # survol croisé carte ↔ bandeau
    def _strip_enter(self, _e=None) -> None:
        self.strip.configure(cursor="hand2")
        k = self._strip_k()
        if k is None or k >= len(self._strip_photos):
            return
        p = self._by_key.get(self._strip_keys[k]) if k < len(self._strip_keys) else None
        self.map.delete("hovermark")
        if p is None:
            return
        mx, my = [v / tilelib.TILE_SIZE for v in tilelib.to_world(p.lat, p.lon, 0)]
        sx, sy = self._screen(mx, my)
        for r, col, wdt in ((px(15), COLORS["map_outline"], max(4, px(4))), (px(15), COLORS["favorite"], max(2, px(2)))):
            self.map.create_oval(sx - r, sy - r, sx + r, sy + r, outline=col, width=wdt, tags=("hovermark",))
        self.map.create_oval(sx - px(4), sy - px(4), sx + px(4), sy + px(4), fill=COLORS["favorite"], outline="",
                             tags=("hovermark",))

    def _strip_leave(self, _e=None) -> None:
        self.strip.configure(cursor="")
        self.map.delete("hovermark")

    def _strip_k(self) -> Optional[int]:
        for t in self.strip.gettags("current"):
            if t.startswith("s") and t[1:].isdigit():
                return int(t[1:])
        return None

    def _mark_strip_keys(self, keys: set, scroll: bool = True) -> None:
        """Encadre dans le bandeau les vignettes des photos survolées sur la carte."""
        c = self.strip
        c.delete("thumbmark")
        if not keys or not getattr(self, "_strip_xs", None):
            return
        size = self.strip_px
        first = None
        for k, key in enumerate(self._strip_keys):
            if key in keys:
                x = self._strip_xs[k]
                c.create_rectangle(x - px(3), px(3), x + size + px(3), px(9) + size, outline=COLORS["favorite"],
                                   width=max(3, px(3)), tags=("thumbmark",))
                first = x if first is None else first
        if scroll and first is not None:
            x0, x1 = c.xview()
            total = max(1, self._strip_width)
            if not (x0 * total <= first <= x1 * total - size):
                c.xview_moveto(max(0.0, (first - px(40)) / total))

    def _mark_strip_key(self, key: str) -> None:
        self._mark_strip_keys({key})

    # -- noms de lieux (GeoNames, hors ligne) ------------------------------------------------------
    def load_places(self) -> None:
        if not lieuxlib.is_installed(PLACES_DIR):
            self.places_msg.config(text="Pour classer les lieux par pays, région et ville plutôt que par "
                                        "coordonnées, iphotor a besoin de la liste des villes du monde "
                                        f"(GeoNames, {lieuxlib.DOWNLOAD_SIZE}, téléchargée une seule fois).")
            self.places_btn.pack(anchor="w", pady=(SPACE_XS, 0))
            return
        self.places_msg.config(text="Recherche des noms de lieux…")
        self.places_btn.pack_forget()
        points = self.points
        app = self.app

        def work():
            gaz = getattr(app, "_gazetteer", None) or lieuxlib.Gazetteer(PLACES_DIR)
            names = {id(p): gaz.nearest(p.lat, p.lon) for p in points}
            return gaz, names

        def done(result, error):
            if not self.win.winfo_exists():
                return
            if error is not None:
                self.places_msg.config(text=f"Noms de lieux indisponibles : {error}")
                return
            self.gaz, self._names = result
            app._gazetteer = self.gaz
            self.places_box.pack_forget()
            self.attrib.config(text=lieuxlib.ATTRIBUTION)
            self.level_box.pack_forget()
            self.level_label.pack_forget()
            self.rebuild()
            if self.sel_points:
                self.select_points(self.sel_points, self._focus_title() if self.focus else self._group_name(self.sel_points))
            self.redraw()
        app._run_background(work, done)

    def install_places(self) -> None:
        if not messagebox.askyesno(
                "Noms de lieux",
                "iphotor va télécharger depuis download.geonames.org la liste des villes de plus de 1 000 "
                f"habitants, avec leurs régions et pays ({lieuxlib.DOWNLOAD_SIZE}, licence CC BY 4.0).\n\n"
                "Elle est gardée dans le cache d'iphotor : ensuite les noms de lieux sont trouvés sans "
                "connexion, et aucune coordonnée de vos photos n'est envoyée.\n\nTélécharger maintenant ?",
                parent=self.win):
            return
        ua = f"iphotor/{APP_VERSION} (+https://github.com/nouhailler/iphotor)"

        def work(task):
            def prog(k, n, text):
                task.total, task.done, task.text = n, k, text
            return lieuxlib.install(PLACES_DIR, ua, prog, task.cancel)

        def done(n, error):
            if not self.win.winfo_exists():
                return
            if isinstance(error, InterruptedError):
                return
            if error is not None:
                messagebox.showerror("Noms de lieux", f"Téléchargement impossible :\n{error}", parent=self.win)
                return
            self.app._set_status(f"Noms de lieux installés : {format_count(n)} villes.")
            self.load_places()

        TaskDialog(self.app, self.win, "Noms de lieux", "Téléchargement de la liste des villes (GeoNames)",
                   work, done, icon="pin")

    def _place_text(self, n) -> str:
        return f"{n[0]} ({n[1]}, {n[2]})" if n else "Lieu isolé"

    # -- années : filtre de période, couleurs ----------------------------------------------------
    def _year_of(self, p) -> Optional[int]:
        return self._years.get(id(p))

    def _palette(self, t: float) -> str:
        stops = self.YEAR_STOPS
        t = max(0.0, min(1.0, t)) * (len(stops) - 1)
        i = min(int(t), len(stops) - 2)
        return mix_color(stops[i], stops[i + 1], t - i)

    def _year_color(self, pts: list) -> str:
        ys = sorted(y for y in (self._year_of(p) for p in pts) if y is not None)
        if not ys or self.year_min is None:
            return COLORS["muted"]
        y = ys[len(ys) // 2]
        span = max(1, self.year_max - self.year_min)
        return self._palette((y - self.year_min) / span)

    def _draw_legend(self, w: int, h: int) -> None:
        if not self.colors_var.get() or self.year_min is None:
            return
        m, fs = self.map, self.app.font_small
        n, sw, sh = 24, px(9), px(12)
        x0, y0 = px(12), h - px(12) - sh - fs.metrics("linespace") - px(16)
        tw = n * sw + px(24)
        m.create_rectangle(x0, y0, x0 + tw, h - px(10), fill=COLORS["map_card"], outline=COLORS["map_legend_border"])
        for i in range(n):
            m.create_rectangle(x0 + px(12) + i * sw, y0 + px(8), x0 + px(12) + (i + 1) * sw, y0 + px(8) + sh,
                               fill=self._palette(i / (n - 1)), outline="")
        ly = y0 + px(12) + sh
        m.create_text(x0 + px(12), ly, text=str(self.year_min), anchor="nw", font=fs, fill=COLORS["map_attrib_text"])
        m.create_text(x0 + tw - px(12), ly, text=str(self.year_max), anchor="ne", font=fs, fill=COLORS["map_attrib_text"])

    def _toggle_colors(self) -> None:
        self.app.settings.map_year_colors = bool(self.colors_var.get())
        self.app.settings.save()
        self.redraw()

    @staticmethod
    def _parse_when(text: str, end: bool) -> Optional[float]:
        """« 2012 », « 03/2012 » ou « 20/03/2012 » → début (ou fin) de la période, horodatage Unix local."""
        t = text.strip().replace("-", "/").replace(".", "/")
        if not t or t == "—":
            return None
        parts = t.split("/")
        if not all(x.isdigit() for x in parts):
            raise ValueError(text)
        nums = [int(x) for x in parts]
        if len(nums) == 1:
            y, m0, m1, d0, d1 = nums[0], 1, 12, 1, 31
        elif len(nums) == 2:
            y, m0, d0 = nums[1], nums[0], 1
            m1 = m0
            d1 = calendar.monthrange(y, m0)[1]
        elif len(nums) == 3:
            y, m0, d0 = nums[2], nums[1], nums[0]
            m1, d1 = m0, d0
        else:
            raise ValueError(text)
        if end:
            return _dt.datetime(y, m1, d1, 23, 59, 59).timestamp()
        return _dt.datetime(y, m0, d0).timestamp()

    def _period(self) -> tuple:
        """(début, fin) en horodatage Unix, ou None de chaque côté ; texte invalide → ignoré (signalé)."""
        try:
            t0 = self._parse_when(self.year_from.get(), end=False)
            t1 = self._parse_when(self.year_to.get(), end=True)
        except (ValueError, OverflowError):
            self.app._set_status("Période non comprise : écrivez 2012, 03/2012 ou 20/03/2012.")
            return None, None
        if t0 is not None and t1 is not None and t0 > t1:
            t0, t1 = self._parse_when(self.year_to.get(), end=False), self._parse_when(self.year_from.get(), end=True)
        return t0, t1

    def _period_changed(self) -> None:
        cur = (self.year_from.get(), self.year_to.get())
        if cur != self._last_period:
            self._apply_filters()

    # -- filtres : période, photos proches, photos d'une vue --------------------------------------
    def _radius(self) -> float:
        return dict((l, v) for v, l in self.RADII).get(self.radius_box.get(), 1.0)

    def _days(self) -> int:
        return dict((l, v) for v, l in self.DAYS).get(self.days_box.get(), 7)

    def _apply_filters(self, refit: bool = True) -> None:
        y0, y1 = self._period()
        self._last_period = (self.year_from.get(), self.year_to.get())
        f = self.focus
        keys = self.restrict[1] if self.restrict else None
        if f:
            radius, days = self._radius(), self._days()
            dlat = radius / 110.0 + 1e-6
            dlon = dlat / max(0.05, math.cos(math.radians(f["lat"])))
        out = []
        for mx, my, p in self._merc:
            if keys is not None and p.key not in keys:
                continue
            if y0 is not None or y1 is not None:
                if p.date is None or (y0 is not None and p.date < y0) or (y1 is not None and p.date > y1):
                    continue
            if f:
                if abs(p.lat - f["lat"]) > dlat or abs(p.lon - f["lon"]) > dlon:
                    continue
                if geo.distance_km(f["lat"], f["lon"], p.lat, p.lon) > radius:
                    continue
                if days and f.get("ts") is not None and (p.date is None or abs(p.date - f["ts"]) > days * 86400):
                    continue
            out.append((mx, my, p))
        self.visible = out
        self.rebuild()
        self._update_context()
        self._build_route()
        if not self._ready:
            return
        if f:
            self._fit_focus()
            self.select_points([p for _x, _y, p in out], self._focus_title())
        elif refit and (self.restrict or y0 is not None or y1 is not None):
            self._fit([p for _x, _y, p in out] or self.points)
        self.redraw()

    def _focus_title(self) -> str:
        f = self.focus
        days = self._days()
        when = "toutes les années" if not days or f.get("ts") is None else \
            f"{self.days_box.get()} autour du {time.strftime('%d/%m/%Y', time.localtime(f['ts']))}"
        where = ""
        if self.gaz is not None:
            n = self.gaz.nearest(f["lat"], f["lon"])
            where = f", {n[0]}" if n else ""
        return f"À moins de {self.radius_box.get()} de {f['name']}{where} ({when})"

    def _update_context(self) -> None:
        if self.focus:
            self.ctx_label.config(text=f"Autour de {self.focus['name']} :")
            self.focus_box.pack(side="left", after=self.ctx_label)
            self.ctx.pack(side="left", padx=(SPACE_L, 0))
        elif self.restrict:
            self.ctx_label.config(text=f"{self.restrict[0]} — {plural(len(self.visible), 'photo géolocalisée', 'photos géolocalisées')}")
            self.focus_box.pack_forget()
            self.ctx.pack(side="left", padx=(SPACE_L, 0))
        else:
            self.ctx.pack_forget()

    def set_focus(self, focus: dict) -> None:
        """Photos proches d'une photo : rayon et écart de dates réglables dans la barre des filtres."""
        self.restrict = None
        self.highlight = None
        self.focus = focus
        if not self._ready:
            self._pending_focus, self.focus = focus, None
            return
        self._apply_filters()

    def set_restrict(self, label: str, keys: set) -> None:
        self.focus = None
        self.restrict = (label, set(keys))
        self.highlight = None
        self.sel_points, self._sel_ids, self.sel_name = [], set(), ""
        self._fill_strip()
        self._apply_filters()

    def _focus_changed(self) -> None:
        self.app.settings.map_radius_km = self._radius()
        self.app.settings.map_days = self._days()
        self.app.settings.save()
        self._apply_filters()

    def clear_context(self) -> None:
        self.focus = None
        self.restrict = None
        self.highlight = None
        self.sel_points, self._sel_ids, self.sel_name = [], set(), ""
        self._fill_strip()
        self._apply_filters()

    def _fit_focus(self) -> None:
        f = self.focus
        r = self._radius()
        dlat = r / 111.0
        dlon = dlat / max(0.05, math.cos(math.radians(f["lat"])))
        w, h = max(200, self.map.winfo_width()), max(200, self.map.winfo_height())
        z = tilelib.fit_zoom(f["lat"] - dlat, f["lat"] + dlat, f["lon"] - dlon, f["lon"] + dlon,
                             int(w / self.k), int(h / self.k))
        self.store.forget_pending()
        self._center_on(f["lat"], f["lon"], min(z, 18))

    def _draw_focus(self) -> None:
        f = self.focus
        if not f:
            return
        m = self.map
        mx, my = [v / tilelib.TILE_SIZE for v in tilelib.to_world(f["lat"], f["lon"], 0)]
        sx, sy = self._screen(mx, my)
        # mètres par pixel à cette latitude et à ce zoom (tuiles agrandies d'un facteur k)
        mpp = math.cos(math.radians(f["lat"])) * 2 * math.pi * 6378137 / (self.ts * 2 ** self.z)
        rr = self._radius() * 1000 / max(mpp, 1e-9)
        m.create_oval(sx - rr, sy - rr, sx + rr, sy + rr, outline=COLORS["favorite"], width=max(2, px(2)),
                      dash=(6, 4), fill=COLORS["favorite"], stipple="gray12")
        s = px(9)
        m.create_polygon(sx, sy - s, sx + s * 0.3, sy - s * 0.3, sx + s, sy, sx + s * 0.3, sy + s * 0.3, sx, sy + s,
                         sx - s * 0.3, sy + s * 0.3, sx - s, sy, sx - s * 0.3, sy - s * 0.3,
                         fill=COLORS["favorite"], outline=COLORS["map_outline"], width=max(1, px(1)))

    def _group_at(self, x: float, y: float):
        best = None
        for g in self.groups:
            d = ((g[0] - x) ** 2 + (g[1] - y) ** 2) ** 0.5
            if d <= g[2] + px(3) and (best is None or d < best[0]):
                best = (d, g)
        return best[1] if best else None

    def _poll_tiles(self) -> None:
        if not self.win.winfo_exists():
            return
        got = False
        try:
            while True:
                z, _x, _y = self.store.done.get_nowait()
                got = got or z == self.z or (self.sharp and z == self.z + 1)
        except queue.Empty:
            pass
        if got and self._drag is None:
            self._schedule_redraw()
        self.win.after(150, self._poll_tiles)

    def _toggle_tiles(self) -> None:
        self.app.settings.map_tiles = bool(self.tiles_var.get())
        self.app.settings.save()
        self.redraw()

    def _update_sub(self) -> None:
        if self.tiles_var.get():
            extra = (" Fond de carte : tuiles OpenStreetMap, téléchargées pour les zones affichées puis gardées en "
                     "cache (les zones déjà vues restent disponibles hors ligne).")
        else:
            extra = " Carte locale sans fond : aucune donnée n'est envoyée sur Internet."
        self.sub.config(text=self._sub_base + extra + f"  Zoom {self.z}.")

    # -- souris ------------------------------------------------------------------------------
    def _press(self, e) -> None:
        self._drag = (e.x, e.y, self.cx, self.cy, False)
        self._hide_pop()

    def _drag_move(self, e) -> None:
        if self._drag is None:
            return
        x0, y0, cx, cy, moved = self._drag
        dx, dy = e.x - x0, e.y - y0
        if not moved and abs(dx) + abs(dy) < px(4):
            return
        self.map.configure(cursor="fleur")
        old = (self.cx, self.cy)
        self.cx, self.cy = cx - dx, cy - dy
        self.map.move("all", old[0] - self.cx, old[1] - self.cy)
        self._drag = (x0, y0, cx, cy, True)

    def _release(self, e) -> None:
        drag, self._drag = self._drag, None
        self.map.configure(cursor="")
        if drag and drag[4]:
            self.redraw()
            return
        if "hl" in self.map.gettags("current"):
            self._highlight_click()
            return
        day = self._day_at_current()
        if day is not None and day < len(self.route):
            self._open_day(day)
            return
        g = self._group_at(e.x, e.y)
        if g is not None:
            self.highlight = None
            self.open_group(g[3])

    def _on_motion(self, e) -> None:
        if self._drag is not None:
            return
        lat, lon = self._latlon_at(e.x, e.y)
        if self.gaz is not None:
            n = self.gaz.nearest(lat, lon)
            self.coord.config(text=f"Près de {self._place_text(n)}" if n else "")
        else:
            self.coord.config(text=geo.format_coords(lat, lon))
        if "hl" in self.map.gettags("current"):
            self.map.configure(cursor="hand2")
            return
        day = self._day_at_current()
        if day is not None and day < len(self.route):
            d = self.route[day]
            self.map.configure(cursor="hand2")
            self.coord.config(text=f"{d['label']} : {plural(len(d['pts']), 'photo')}, ≈ {d['km']:.0f} km — clic : "
                                   "les photos du jour".replace(".", ","))
            return
        g = self._group_at(e.x, e.y)
        self.map.configure(cursor="hand2" if g else "")
        if g is self._hover_group:
            return
        self._hover_group = g
        if self._play_job is None:
            self._mark_strip_keys({p.key for p in g[3]} if g else set())
        if self._hover_job is not None:
            self.win.after_cancel(self._hover_job)
            self._hover_job = None
        if g is None:
            self._hover_job = self.win.after(350, self._maybe_hide_pop)
        else:
            self._hover_job = self.win.after(300, lambda: self._show_pop(g))

    def _leave_map(self) -> None:
        self._hover_group = None
        if self._hover_job is not None:
            self.win.after_cancel(self._hover_job)
        self._hover_job = self.win.after(350, self._maybe_hide_pop)

    # -- bulle de vignettes (survol) -----------------------------------------------------------
    def _photos_for(self, pts: list, limit: int) -> list:
        """Photos des points, dans l'ordre chronologique (les `limit` premières)."""
        app = self.app
        pts = sorted(pts, key=lambda p: p.date if p.date is not None else float("inf"))
        if app.mode == MODE_LIBRARY:
            ids = [p.photo_id for p in pts if p.photo_id is not None][:limit]
            photos = app._photos_of_view(View("ids", ids=tuple(ids))) if ids else []
        else:
            keys = {p.key for p in pts}
            photos = [ph for ph in app.folder.photos if path_key(ph.image_path) in keys]
        photos.sort(key=lambda ph: ph.date if ph.date is not None else float("inf"))
        return photos[:limit]

    @staticmethod
    def _photo_year(ph) -> Optional[int]:
        d = timer_interval_to_datetime(ph.date) if ph.date is not None else None
        return d.year if d is not None else None

    def _date_range(self, photos: list) -> str:
        ds = [ph.date for ph in photos if ph.date is not None]
        if not ds:
            return ""
        a, b = format_date(min(ds), with_time=False), format_date(max(ds), with_time=False)
        return a if a == b else f"{a} – {b}"

    def _group_name(self, pts: list) -> str:
        if self._names:
            ns = [n for n in (self._names.get(id(p)) for p in pts) if n]
            if not ns:
                return "Lieux isolés"
            cities = Counter(ns)
            top = cities.most_common(1)[0][0]
            if len(cities) == 1:
                return self._place_text(top)
            regions = {(n[1], n[2]) for n in ns}
            if len(regions) == 1:
                return f"{top[0]} et alentours ({top[1]}, {top[2]})"
            countries = Counter(n[2] for n in ns)
            if len(countries) == 1:
                return f"{top[2]} — {plural(len(regions), 'région')}, {plural(len(cities), 'ville')}"
            return f"{plural(len(countries), 'pays', 'pays')} — principalement {countries.most_common(1)[0][0]}"
        places: dict = {}
        for p in pts:
            if p.place:
                places[p.place] = places.get(p.place, 0) + 1
        if places:
            return max(places.items(), key=lambda kv: kv[1])[0]
        lat = sum(p.lat for p in pts) / len(pts)
        lon = sum(p.lon for p in pts) / len(pts)
        return geo.format_coords(lat, lon)

    def _maybe_hide_pop(self) -> None:
        self._hover_job = None
        if self._pop is None:
            return
        try:
            px_, py_ = self.win.winfo_pointerxy()
            wdg = self.win.winfo_containing(px_, py_)
        except (tk.TclError, KeyError):
            wdg = None
        if wdg is not None and str(wdg).startswith(str(self._pop)):
            return                    # la souris est dans la bulle : on la garde
        if self._hover_group is None:
            self._hide_pop()

    def _hide_pop(self) -> None:
        if self._pop_feeder is not None:
            self._pop_feeder.cancel()
            self._pop_feeder = None
        if self._pop is not None:
            try:
                self._pop.destroy()
            except tk.TclError:
                pass
            self._pop = None

    def _show_pop(self, g) -> None:
        self._hover_job = None
        self._hide_pop()
        sx, sy, r, pts = g
        try:
            photos = self._photos_for(pts, self.POP_MAX)
        except (sqlite3.Error, AttributeError):
            photos = []
        if not photos:
            return
        size, gap, cols = px(40), px(4), 5
        rows_visible = 2
        pop = tk.Toplevel(self.win)
        pop.wm_overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(pop, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["accent"],
                         padx=px(8), pady=px(6))
        frame.pack()
        more = f" — {len(photos)} premières" if len(photos) < len(pts) else ""
        tk.Label(frame, text=f"{self._group_name(pts)} · {plural(len(pts), 'photo')}{more}", font=self.app.font_small,
                 fg=COLORS["text"], bg=COLORS["panel"], anchor="w").pack(fill="x")
        rng = self._date_range(photos)
        if rng:
            tk.Label(frame, text=rng, font=self.app.font_small, fg=COLORS["muted"], bg=COLORS["panel"],
                     anchor="w").pack(fill="x")
        tk.Label(frame, text="Clic : la photo en grand", font=self.app.font_small, fg=COLORS["muted"],
                 bg=COLORS["panel"], anchor="w").pack(fill="x")
        row = tk.Frame(frame, bg=COLORS["panel"])
        row.pack(fill="both", pady=(px(4), 0))
        nrows = (len(photos) + cols - 1) // cols
        cw, ch = cols * (size + gap), min(nrows, rows_visible) * (size + gap)
        c = tk.Canvas(row, width=cw, height=ch, bg=COLORS["panel"], highlightthickness=0)
        c.pack(side="left")
        if nrows > rows_visible:
            sb = ttk.Scrollbar(row, orient="vertical", command=c.yview)
            c.configure(yscrollcommand=sb.set)
            sb.pack(side="left", fill="y")
        c.configure(scrollregion=(0, 0, cw, nrows * (size + gap)))
        for seq, d in (("<Button-4>", -1), ("<Button-5>", 1)):
            c.bind(seq, lambda e, d=d: c.yview_scroll(d, "units"))
        c.bind("<MouseWheel>", lambda e: c.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        c.configure(yscrollincrement=size + gap)
        imgs: dict = {}
        for k in range(len(photos)):
            x, y = (k % cols) * (size + gap), (k // cols) * (size + gap)
            c.create_rectangle(x, y, x + size, y + size, fill=COLORS["well"], outline="", tags=("ph", f"p{k}"))

        def put(k, img):
            x, y = (k % cols) * (size + gap), (k // cols) * (size + gap)
            if img is None:
                c.create_image(x + size // 2, y + size // 2, image=self.app.icons.get("image_off", 16, "faint"),
                               tags=("ph", f"p{k}"))
                return
            tki = ImageTk.PhotoImage(img, master=c)
            imgs[k] = tki
            c.create_image(x + size // 2, y + size // 2, image=tki, tags=("ph", f"p{k}"))

        def click(_e):
            for t in c.gettags("current"):
                if t.startswith("p") and t[1:].isdigit():
                    self._hide_pop()
                    self.open_photo(photos, int(t[1:]))
                    return
        c.tag_bind("ph", "<Button-1>", click)
        c.tag_bind("ph", "<Enter>", lambda e: c.configure(cursor="hand2"))
        c.tag_bind("ph", "<Leave>", lambda e: c.configure(cursor=""))
        pop.bind("<Leave>", lambda e: self.win.after(300, self._maybe_hide_pop))
        pop._imgs = imgs
        pop.update_idletasks()
        w, h = pop.winfo_reqwidth(), pop.winfo_reqheight()
        # dans le coin haut de la carte opposé au groupe : elle ne cache pas les groupes voisins
        mw = self.map.winfo_width()
        if sx > mw / 2:
            rx = self.map.winfo_rootx() + px(10)
        else:
            rx = self.map.winfo_rootx() + mw - w - px(10)
        ry = self.map.winfo_rooty() + px(10)
        pop.geometry(f"+{max(0, rx)}+{max(0, ry)}")
        self._pop = pop
        self._pop_feeder = ThumbFeeder(self.app, c, photos, size, put)

    # -- groupe choisi : zoom et vignettes 100 px ------------------------------------------------
    def open_group(self, pts: list, name: str = "", zoom_in: bool = True, keep_route: bool = False) -> None:
        self._hide_pop()
        lat0, lat1 = min(p.lat for p in pts), max(p.lat for p in pts)
        lon0, lon1 = min(p.lon for p in pts), max(p.lon for p in pts)
        w, h = self.map.winfo_width(), self.map.winfo_height()
        z = tilelib.fit_zoom(lat0, lat1, lon0, lon1, int(w / self.k), int(h / self.k))
        if lat1 - lat0 < 1e-4 and lon1 - lon0 < 1e-4:
            z = max(self.z, 16)
        if zoom_in:
            z = max(self.z + 1, min(z, 17)) if self.z < 17 else self.z
        else:
            z = min(z, 17)
        self.store.forget_pending()
        self._center_on((lat0 + lat1) / 2, (lon0 + lon1) / 2, z)
        self.select_points(pts, name or self._group_name(pts), keep_route=keep_route)
        self.redraw()

    def select_points(self, pts: list, name: str, keep_route: bool = False) -> None:
        self.sel_points = list(pts)
        self._sel_ids = set(map(id, pts))
        self.sel_name = name
        self.coord.config(text=f"{name} — {plural(len(pts), 'photo')}")
        if not keep_route:
            self._build_route()
        self._fill_strip()

    def _fill_strip(self) -> None:
        if self._strip_feeder is not None:
            self._strip_feeder.cancel()
        c = self.strip
        c.delete("all")
        self._strip_imgs = {}
        try:
            photos = self._photos_for(self.sel_points, self.STRIP_MAX)
        except (sqlite3.Error, AttributeError):
            photos = []
        self._strip_photos = photos
        n = len(self.sel_points)
        if n == 0:
            self.strip_title.config(text="Cliquez sur un groupe de la carte ou sur un lieu de la liste pour voir ses "
                                         "photos.")
            return
        more = f" (les {len(photos)} premières)" if len(photos) < n else ""
        rng = self._date_range(photos)
        self.strip_title.config(text=f"{self.sel_name} — {plural(n, 'photo')}{more}" + (f", {rng}" if rng else "")
                                + ". Clic sur une vignette : la photo en grand, avec ses détails et son emplacement "
                                  "sur le disque.")
        size, gap = self.strip_px, px(8)
        # vignettes dans l'ordre chronologique, une étiquette à chaque nouvelle année
        xs, x, last = [], gap, None
        fb = self.app.fonts["bold"]
        by_day = self.route_var.get() and bool(self.route)
        day_no = {d["day"]: d["n"] for d in self.route} if by_day else {}
        day_idx = {d["day"]: i for i, d in enumerate(self.route)} if by_day else {}
        self._strip_day_x = {}
        for ph in photos:
            if by_day:
                dt = timer_interval_to_datetime(ph.date) if ph.date is not None else None
                key = (dt.year, dt.month, dt.day) if dt is not None else None
                yr = key
            else:
                yr = self._photo_year(ph)
            if yr != last:
                if by_day:
                    label = (f"J{day_no[key]}\n{key[2]:02d}/{key[1]:02d}" if key in day_no else
                             (f"{key[2]:02d}/{key[1]:02d}\n{key[0]}" if key else "sans date"))
                else:
                    label = str(yr) if yr is not None else "sans date"
                lw = max(fb.measure(t) for t in label.split("\n")) + px(16)
                tags = ("daylabel", f"dl{day_idx[key]}") if by_day and key in day_idx else ()
                if by_day and key in day_idx:
                    self._strip_day_x[key] = x
                    bg, fg = self._route_color(day_idx[key]), COLORS["on_overlay"]
                else:
                    bg, fg = COLORS["accent_soft"], COLORS["accent_soft_text"]
                c.create_rectangle(x, px(6), x + lw, px(6) + size, fill=bg, outline="", tags=tags)
                c.create_text(x + lw / 2, px(6) + size / 2, text=label, font=fb, fill=fg, justify="center", tags=tags)
                x += lw + gap
                last = yr
            xs.append(x)
            x += size + gap
        c.configure(scrollregion=(0, 0, max(1, x), size + px(12)))
        c.xview_moveto(0)
        self._strip_xs, self._strip_width = xs, max(1, x)
        self._strip_keys = [self.app.meta_key(ph) for ph in photos]
        for k, x in enumerate(xs):
            c.create_rectangle(x, px(6), x + size, px(6) + size, fill=COLORS["well"], outline="", tags=("thumb", f"s{k}"))

        def put(k, img):
            x, y = xs[k], px(6)
            if img is None:
                c.create_image(x + size // 2, y + size // 2, image=self.app.icons.get("image_off", 24, "faint"),
                               tags=("thumb", f"s{k}"))
                return
            tki = ImageTk.PhotoImage(img, master=c)
            self._strip_imgs[k] = tki
            c.create_image(x + size // 2, y + size // 2, image=tki, tags=("thumb", f"s{k}"))
        self._strip_feeder = ThumbFeeder(self.app, c, photos, size, put)

    def _strip_day_click(self, _e=None) -> None:
        for t in self.strip.gettags("current"):
            if t.startswith("dl") and t[2:].isdigit():
                i = int(t[2:])
                self.isolate_day(None if self.day_only == i else i)
                return

    def _strip_click(self, _e=None) -> None:
        for t in self.strip.gettags("current"):
            if t.startswith("s") and t[1:].isdigit():
                self.open_photo(self._strip_photos, int(t[1:]))
                return

    def open_photo(self, photos: list, index: int) -> None:
        """Visionneuse propre à la carte : la photo en grand, ses détails et son emplacement sur le disque."""
        if not photos:
            return
        if self.app.mode == MODE_LIBRARY:
            ids = [ph.id for ph in photos]
        else:
            pos = {id(ph): i for i, ph in enumerate(self.app.folder.photos)}
            ids = [pos[id(ph)] for ph in photos if id(ph) in pos]
        if self.viewer is None or not self.viewer.win.winfo_exists():
            self.viewer = PhotoViewer(self.app)
            self.viewer.detached = True
            self.viewer.on_close = self._viewer_closed
        self.viewer.show(ids, index)

    # -- retour sur la carte après la visionneuse ------------------------------------------------
    def _viewer_closed(self, photo) -> None:
        """Zoom sur l'endroit de la dernière photo vue, avec sa vignette et les photos autour."""
        if not self.win.winfo_exists():
            return
        p = self._by_key.get(self.app.meta_key(photo))
        if p is None:
            return
        self._hide_pop()
        radius = self._radius()
        near = same_day = 0
        for _x, _y, q in self.visible:
            if q is p or abs(q.lat - p.lat) > radius / 110.0 + 0.01:
                continue
            if geo.distance_km(p.lat, p.lon, q.lat, q.lon) <= radius:
                near += 1
                if p.date is not None and q.date is not None and abs(q.date - p.date) < 86400:
                    same_day += 1
        self.highlight = {"point": p, "photo": photo, "near": near, "same_day": same_day, "radius": radius}
        self._hl_img = None
        if self._hl_feeder is not None:
            self._hl_feeder.cancel()

        def put(_k, img):
            if img is not None and self.highlight and self.highlight["photo"] is photo:
                self._hl_img = ImageTk.PhotoImage(img, master=self.map)
                self.redraw()
        self._hl_feeder = ThumbFeeder(self.app, self.map, [photo], px(110), put)
        self.store.forget_pending()
        self._center_on(p.lat, p.lon, max(self.z, 17))
        self.redraw()
        self.win.lift()

    def _draw_highlight(self, w: int, h: int) -> None:
        hl = self.highlight
        if not hl:
            return
        m, f = self.map, self.app.fonts
        p, photo = hl["point"], hl["photo"]
        mx, my = [v / tilelib.TILE_SIZE for v in tilelib.to_world(p.lat, p.lon, 0)]
        sx, sy = self._screen(mx, my)
        size, pad = px(110), px(8)
        name = photo.filename or photo.label
        date = format_date(photo.date, with_time=False) if photo.date is not None else ""
        lines = [f"{name}" + (f" · {date}" if date else "")]
        if self.gaz is not None:
            n = self._names.get(id(p)) or self.gaz.nearest(p.lat, p.lon)
            if n:
                lines.append(self._place_text(n))
        r_txt = dict(self.RADII).get(hl["radius"], f"{hl['radius']:g} km")
        if hl["near"]:
            lines.append(f"{plural(hl['near'], 'autre photo', 'autres photos')} à moins de {r_txt}"
                         + (f" (dont {hl['same_day']} le même jour)" if hl["same_day"] else ""))
            lines.append("Clic : voir les photos proches")
        else:
            lines.append(f"Aucune autre photo à moins de {r_txt}")
        fs = f["small"]
        tw = max(size, max(fs.measure(t) for t in lines))
        bw = tw + 2 * pad
        bh = pad + size + px(6) + len(lines) * fs.metrics("linespace") + pad
        x0 = min(max(px(4), sx - bw / 2), w - bw - px(4))
        above = sy - px(22) - bh >= px(4)
        y0 = sy - px(22) - bh if above else sy + px(22)
        tags = ("hl",)
        m.create_line(sx, sy, sx, y0 + bh if above else y0, fill=COLORS["favorite"], width=max(2, px(2)), tags=tags)
        m.create_rectangle(x0 + px(3), y0 + px(3), x0 + bw + px(3), y0 + bh + px(3), fill=COLORS["shadow"], outline="",
                           stipple="gray25", tags=tags)
        m.create_rectangle(x0, y0, x0 + bw, y0 + bh, fill=COLORS["map_card"], outline=COLORS["favorite"],
                           width=max(2, px(2)), tags=tags)
        cx = x0 + bw / 2
        if self._hl_img is not None:
            m.create_image(cx, y0 + pad + size / 2, image=self._hl_img, tags=tags)
        else:
            m.create_rectangle(cx - size / 2, y0 + pad, cx + size / 2, y0 + pad + size, fill=COLORS["map_card_well"], outline="",
                               tags=tags)
        ty = y0 + pad + size + px(6)
        for i, t in enumerate(lines):
            m.create_text(cx, ty, text=t, anchor="n", font=f["small_bold"] if i == 0 else fs, tags=tags,
                          fill=COLORS["favorite"] if t.startswith("Clic") else COLORS["map_mark"])
            ty += fs.metrics("linespace")
        rr = px(8)
        m.create_oval(sx - rr, sy - rr, sx + rr, sy + rr, fill=COLORS["favorite"], outline=COLORS["map_outline"],
                      width=max(2, px(2)), tags=tags)

    def _highlight_click(self) -> None:
        hl = self.highlight
        if not hl:
            return
        p, photo = hl["point"], hl["photo"]
        self.highlight = None
        if not hl["near"]:
            self.redraw()
            return
        self.set_focus({"key": p.key, "lat": p.lat, "lon": p.lon, "ts": p.date, "name": photo.filename or photo.label})

    # -- liste de gauche -----------------------------------------------------------------------
    def rebuild(self) -> None:
        if self._names:
            self._rebuild_names()
            return
        self.clusters = geo.clusters([p for _x, _y, p in self.visible], self.level.get())
        self.tree.delete(*self.tree.get_children())
        for i, c in enumerate(self.clusters):
            self.tree.insert("", "end", iid=f"c{i}", text=" " + c.name, values=(format_count(len(c.points)),),
                             image=self.app.icons.get("dot", 12, "accent"))
        self.selected = None

    def _rebuild_names(self) -> None:
        """Accordéon : pays › région › ville, triés par nombre de photos."""
        t = self.tree
        t.delete(*t.get_children())
        self._node_points = {}
        self.selected = None
        tree: dict = {}
        isolated = []
        for _x, _y, p in self.visible:
            n = self._names.get(id(p))
            if n is None:
                isolated.append(p)
                continue
            city, region, country = n
            tree.setdefault(country, {}).setdefault(region, {}).setdefault(city, []).append(p)
        ic = self.app.icons

        def count(d):
            return sum(count(v) for v in d.values()) if isinstance(d, dict) else len(d)

        def flat(d):
            if isinstance(d, list):
                return d
            out = []
            for v in d.values():
                out += flat(v)
            return out
        for ci, (country, regions) in enumerate(sorted(tree.items(), key=lambda kv: -count(kv[1]))):
            cid = f"P{ci}"
            t.insert("", "end", iid=cid, text=f" {country}", values=(format_count(count(regions)),),
                     image=ic.get("pin", 14, "accent"))
            self._node_points[cid] = (flat(regions), country)
            for ri, (region, cities) in enumerate(sorted(regions.items(), key=lambda kv: -count(kv[1]))):
                rid = f"{cid}.{ri}"
                t.insert(cid, "end", iid=rid, text=f" {region}", values=(format_count(count(cities)),))
                self._node_points[rid] = (flat(cities), f"{region}, {country}")
                for vi, (city, pts) in enumerate(sorted(cities.items(), key=lambda kv: -len(kv[1]))):
                    vid = f"{rid}.{vi}"
                    t.insert(rid, "end", iid=vid, text=f" {city}", values=(format_count(len(pts)),))
                    self._node_points[vid] = (pts, f"{city} ({region}, {country})")
        if isolated:
            t.insert("", "end", iid="ISO", text=" Lieux isolés (à plus de 40 km d'une ville)",
                     values=(format_count(len(isolated)),), image=ic.get("pin", 14, "faint"))
            self._node_points["ISO"] = (isolated, "Lieux isolés")
        if len(tree) == 1:
            t.item("P0", open=True)

    def _on_tree(self, _e=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        if self._names:
            node = self._node_points.get(sel[0])
            if node and self._ready:
                self.open_group(node[0], node[1], zoom_in=False)
            return
        try:
            self.selected = int(sel[0][1:])
        except ValueError:
            return
        cl = self.clusters[self.selected]
        if self._ready:
            self.open_group(cl.points)

    # -- actions -------------------------------------------------------------------------------
    def _current_points(self) -> Optional[list]:
        if not self.sel_points:
            messagebox.showinfo("Carte", "Cliquez d'abord sur un groupe de la carte ou sur un lieu de la liste.",
                                parent=self.win)
            return None
        return self.sel_points

    def show_grid(self) -> None:
        pts = self._current_points()
        if pts:
            title = f"Lieu : {self.sel_name}"
            self.app._place_view = {"title": title, "keys": {p.key for p in pts}, "focus": self.focus,
                                    "radius": self.radius_box.get(), "days": self.days_box.get()}
            self.app.show_keys_in_grid({p.key for p in pts}, title)

    def copy_coords(self) -> None:
        pts = self._current_points()
        if pts:
            lat = sum(p.lat for p in pts) / len(pts)
            lon = sum(p.lon for p in pts) / len(pts)
            self.win.clipboard_clear()
            self.win.clipboard_append(f"{lat:.6f}, {lon:.6f}")
            self.app._set_status("Coordonnées copiées.")

    def open_osm(self) -> None:
        pts = self._current_points()
        if not pts:
            return
        lat = sum(p.lat for p in pts) / len(pts)
        lon = sum(p.lon for p in pts) / len(pts)
        if not messagebox.askyesno("Ouvrir OpenStreetMap",
                                   "Le navigateur va ouvrir openstreetmap.org à cette position :\n"
                                   f"{geo.format_coords(lat, lon)}\n\nLes coordonnées seront donc envoyées à ce "
                                   "site. Continuer ?", parent=self.win):
            return
        try:
            osutil.open_external(geo.osm_url(lat, lon, max(10, min(self.z, 18))))
        except OSError as exc:
            messagebox.showerror("Carte", f"Impossible d'ouvrir le navigateur :\n{exc}", parent=self.win)

    def close(self) -> None:
        self._stop_play()
        self._hide_pop()
        if self._hl_feeder is not None:
            self._hl_feeder.cancel()
        if getattr(self.app, "_map_win", None) is self:
            self.app._map_win = None
        for f in (self._strip_feeder,):
            if f is not None:
                f.cancel()
        self.store.close()
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.win.destroy()
        self.win.destroy()


class SlideshowWindow:
    """Diaporama plein écran (images adaptées à l'écran, chargées dans un thread)."""

    def __init__(self, app: "MainWindow", photos: list, start: int = 0):
        self.app = app
        st = app.settings
        self.photos = [p for p in photos if not p.is_video] or photos
        if st.slideshow_order == "random":
            import random
            self.photos = self.photos[:]
            random.shuffle(self.photos)
        self.index = max(0, min(start, len(self.photos) - 1))
        self.playing = True
        self.interval = st.slideshow_interval
        self.loop = st.slideshow_loop
        self.show_info = st.slideshow_info
        self.cache: dict[int, object] = {}
        self.res: "queue.Queue[tuple]" = queue.Queue()
        self._timer = None
        self._tk = None
        self.win = tk.Toplevel(app.root)
        self.win.title("Diaporama — iphotor")
        self.win.configure(bg=COLORS["slideshow_bg"])
        self.win.attributes("-fullscreen", True)
        self.canvas = tk.Canvas(self.win, bg=COLORS["slideshow_bg"], highlightthickness=0, cursor="none")
        self.canvas.pack(fill="both", expand=True)
        self.sw, self.sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        b = self.win.bind
        b("<Escape>", lambda e: self.close())
        b("<space>", lambda e: self.toggle())
        b("<Right>", lambda e: self.step(1))
        b("<Left>", lambda e: self.step(-1))
        b("<plus>", lambda e: self.set_interval(self.interval + 1))
        b("<KP_Add>", lambda e: self.set_interval(self.interval + 1))
        b("<minus>", lambda e: self.set_interval(self.interval - 1))
        b("<KP_Subtract>", lambda e: self.set_interval(self.interval - 1))
        b("<KeyPress-i>", lambda e: self.toggle_info())
        b("<KeyPress-l>", lambda e: self.toggle_loop())
        b("<KeyPress-f>", lambda e: self.win.attributes("-fullscreen", not self.win.attributes("-fullscreen")))
        self.canvas.bind("<Button-1>", lambda e: self.step(1))
        self.canvas.bind("<Button-3>", lambda e: self.step(-1))
        self.win.focus_force()
        self._message = ""
        self._poll()
        self.show()

    def _load(self, i: int) -> None:
        p = self.photos[i]
        lib = self.app.library
        try:
            path, _o = lib.find_display_file(p, for_thumbnail=False)
            if not path:
                raise FileNotFoundError("fichier introuvable")
            self.res.put((i, load_pil_image(path, self.sw, self.sh), None))
        except Exception as exc:
            self.res.put((i, None, str(exc)))

    def _request(self, i: int) -> None:
        if 0 <= i < len(self.photos) and i not in self.cache:
            self.cache[i] = None
            threading.Thread(target=self._load, args=(i,), daemon=True).start()

    def _poll(self) -> None:
        if not self.win.winfo_exists():
            return
        try:
            while True:
                i, img, err = self.res.get_nowait()
                self.cache[i] = img if img is not None else err
                if i == self.index:
                    self.render()
        except queue.Empty:
            pass
        self.win.after(50, self._poll)

    def show(self) -> None:
        for k in [k for k in self.cache if abs(k - self.index) > 2]:
            del self.cache[k]           # au plus 5 images en mémoire
        self._request(self.index)
        self._request(self.index + 1)
        self.render()
        self._arm()

    def _arm(self) -> None:
        if self._timer:
            self.win.after_cancel(self._timer)
            self._timer = None
        if self.playing:
            self._timer = self.win.after(self.interval * 1000, self._tick)

    def _tick(self) -> None:
        self._timer = None
        if self.index >= len(self.photos) - 1 and not self.loop:
            self.playing = False
            self._flash("Fin du diaporama — Échap pour quitter")
            return
        self.step(1)

    def step(self, d: int) -> None:
        n = len(self.photos)
        if not n:
            return
        j = self.index + d
        if self.loop:
            j %= n
        self.index = max(0, min(n - 1, j))
        self.show()

    def toggle(self) -> None:
        self.playing = not self.playing
        self._flash("Lecture" if self.playing else "Pause")
        self._arm()

    def set_interval(self, v: int) -> None:
        self.interval = max(1, min(60, v))
        self.app.settings.slideshow_interval = self.interval
        self.app.settings.save()
        self._flash(f"Intervalle : {self.interval} s")
        self._arm()

    def toggle_info(self) -> None:
        self.show_info = not self.show_info
        self.app.settings.slideshow_info = self.show_info
        self.app.settings.save()
        self.render()

    def toggle_loop(self) -> None:
        self.loop = not self.loop
        self.app.settings.slideshow_loop = self.loop
        self.app.settings.save()
        self._flash("Boucle activée" if self.loop else "Boucle désactivée")

    def _flash(self, text: str) -> None:
        self._message = text
        self.render()
        self.win.after(1500, lambda: (setattr(self, "_message", ""), self.render()) if self.win.winfo_exists() else None)

    def render(self) -> None:
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width() or self.sw, c.winfo_height() or self.sh
        img = self.cache.get(self.index)
        if img is None:
            c.create_text(w // 2, h // 2, text="Chargement…", fill=COLORS["slideshow_muted"], font=self.app.font_big)
        elif isinstance(img, str):
            c.create_text(w // 2, h // 2, text=f"Image indisponible\n{img}", fill=COLORS["slideshow_error"], font=self.app.font_big,
                          justify="center")
        else:
            self._tk = ImageTk.PhotoImage(img)
            c.create_image(w // 2, h // 2, image=self._tk)
        if self.show_info and self.photos:
            p = self.photos[self.index]
            info = f"{p.label}   ·   {self.index + 1} / {len(self.photos)}"
            if p.date is not None:
                info += f"   ·   {format_date(p.date)}"
            c.create_text(24, h - 24, text=info, anchor="sw", fill=COLORS["slideshow_text"], font=self.app.font)
            c.create_text(w - 24, h - 24, anchor="se", fill=COLORS["slideshow_muted"], font=self.app.font_small,
                          text=f"{'▶' if self.playing else '❚❚'} {self.interval} s · Espace pause · ←/→ · +/- "
                               f"intervalle · I infos · L boucle{' (activée)' if self.loop else ''} · Échap")
        if self._message:
            c.create_text(w // 2, 60, text=self._message, fill=COLORS["on_overlay"], font=self.app.font_title)

    def close(self) -> None:
        if self._timer:
            self.win.after_cancel(self._timer)
        self.cache.clear()
        self.win.destroy()


class HomePage:
    """Page d'accueil intégrée à la fenêtre principale (2.5).

    Un Canvas défilant, dessiné comme la grille : cartes arrondies (rounded_image, mises en cache par
    taille), textes retournés à la largeur disponible, boutons ttk placés par create_window. La page est
    redessinée quand la largeur change (3, 2 ou 1 colonne) et lors d'un changement de thème. Elle ne lit
    ni base de données ni miniature : seulement le contenu de iphotorlib.accueil et, à l'affichage, la
    capture d'écran fournie avec l'application.
    """


    def __init__(self, app: "MainWindow", parent):
        self.app = app
        self.frame = ttk.Frame(parent, style="Bg.TFrame")
        self.canvas = tk.Canvas(self.frame, bg=COLORS["bg"], highlightthickness=0, yscrollincrement=24)
        self.sb = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview,
                                style="Grid.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        fam = app.fonts["family"]
        mk = lambda size, weight="normal": tkfont.Font(root=app.root, family=fam, size=size, weight=weight)
        self.f = {"display": mk(26, "bold"), "display_s": mk(20, "bold"), "h2": mk(18, "bold"),
                  "h3": mk(11, "bold"), "h3l": mk(13, "bold"), "lead": mk(12), "body": mk(10),
                  "small": mk(9), "small_b": mk(9, "bold"), "eyebrow": mk(8, "bold"), "brand": mk(17, "bold"),
                  "stat": mk(22, "bold")}
        self._imgs: dict = {}
        self._thumb_src: dict = {}         # V3 : vignettes du cache (PIL), par chemin
        self.data: Optional[dict] = None   # V3 : données du tableau de bord (MainWindow.home_data)
        self._stale = True
        self._capture_src: dict = {}
        self._widgets: list = []
        self.anchors: dict[str, int] = {}
        self.actions_drawn: list[str] = []
        self._width = 0
        self._job = None
        self.dirty = True
        self.startup_var = tk.BooleanVar(value=app.settings.home_startup)
        self.canvas.bind("<Configure>", self._on_configure)
        self._bind_wheel(self.canvas)

    # -- outils ------------------------------------------------------------------------
    def _bind_wheel(self, w) -> None:
        w.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"), add="+")
        w.bind("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"), add="+")
        w.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-3 if e.delta > 0 else 3, "units"), add="+")

    def _on_configure(self, event) -> None:
        if abs(event.width - self._width) < 2 and not self.dirty:
            return
        if self._job is not None:
            self.canvas.after_cancel(self._job)
        self._job = self.canvas.after(40, self.redraw)

    def apply_theme(self) -> None:
        self._imgs.clear()
        self.canvas.configure(bg=COLORS["bg"])
        self.dirty = True
        if self.frame.winfo_ismapped():
            self.redraw()

    def _photo(self, key, build):
        img = self._imgs.get(key)
        if img is None:
            if len(self._imgs) > 400:
                self._imgs.clear()
            img = ImageTk.PhotoImage(build(), master=self.canvas)
            self._imgs[key] = img
        return img

    def _box(self, x, y, w, h, fill, border=None, r=None, bg=None, shadow=True, bw=1.0):
        """Carte arrondie (image) ; renvoie l'identifiant du canvas."""
        r = px(14) if r is None else r
        w, h = max(8, int(w)), max(8, int(h))
        inset = 6 if shadow else 0
        dark = self.app.settings.theme == "dark"
        sh = (COLORS["shadow"], 22, 4) if (shadow and not dark) else None
        bgc = bg or COLORS["bg"]
        key = ("box", w, h, fill, border, r, bgc, sh, bw)
        img = self._photo(key, lambda: rounded_image(w + 2 * inset, h + 2 * inset, r, fill, border, bw, bg=bgc,
                                                     shadow=sh, inset=inset))
        return self.canvas.create_image(x - inset, y - inset, image=img, anchor="nw")

    def _chip(self, x, y, icon, role, size=None, bg=None):
        """Pastille arrondie teintée portant une icône."""
        size = size or px(40)
        c = COLORS
        col = c[role] if role in c else role
        surf = bg or c["panel"]
        tint = mix(surf, col, 0.16 if self.app.settings.theme == "light" else 0.28)
        key = ("chip", icon, col, size, surf)
        def build():
            img = rounded_image(size, size, size * 0.3, tint, None, bg=surf)
            s = int(size * 0.55)
            img.alpha_composite(draw_icon(icon, s, col), ((size - s) // 2, (size - s) // 2))
            return img
        return self.canvas.create_image(x, y, image=self._photo(key, build), anchor="nw")

    def _icon(self, x, y, icon, role, size=None):
        size = size or px(16)
        col = COLORS[role] if role in COLORS else role
        img = self._photo(("icon", icon, col, size), lambda: draw_icon(icon, size, col))
        return self.canvas.create_image(x, y, image=img, anchor="nw")

    def _text(self, x, y, text, font, color, width=None, anchor="nw", justify="left", tags=()):
        """Texte (retourné à `width`) ; renvoie (id, y du bas)."""
        kw = {"width": int(width)} if width else {}
        i = self.canvas.create_text(x, y, text=text, font=self.f[font], fill=COLORS[color] if color in COLORS
                                    else color, anchor=anchor, justify=justify, tags=tags, **kw)
        bb = self.canvas.bbox(i)
        return i, (bb[3] if bb else y)

    def _button(self, x, y, text, cmd, style="TButton", icon=None, anchor="nw", tip=None):
        b = ttk.Button(self.canvas, text=text, style=style, command=cmd, takefocus=True,
                       image=self.app.icons.get(icon, 16, "on_accent" if style == "Accent.TButton" else "secondary")
                       if icon else "", compound="left" if icon else "none", padding=(px(14), px(7)))
        self._bind_wheel(b)
        if tip:
            Tooltip(b, tip)
        self._widgets.append(b)
        b.update_idletasks()
        self.canvas.create_window(x, y, window=b, anchor=anchor)
        return b, b.winfo_reqwidth(), b.winfo_reqheight()

    def _buttons(self, x, y, width, specs) -> int:
        """Rangée de boutons, passée à la ligne si la largeur manque ; renvoie le bas."""
        cx, cy, row_h = x, y, 0
        for spec in specs:
            b, bw, bh = self._button(cx, cy, *spec)
            if cx > x and cx + bw > x + width:
                cx, cy = x, cy + row_h + px(10)
                self.canvas.coords(self.canvas.find_all()[-1], cx, cy)
                row_h = 0
            cx += bw + px(10)
            row_h = max(row_h, bh)
        return cy + row_h

    def _link(self, x, y, text, cmd, color="accent", font="small_b", anchor="nw"):
        self._nlinks = getattr(self, "_nlinks", 0) + 1
        tag = f"link{self._nlinks}"
        i, bottom = self._text(x, y, text, font, color, anchor=anchor, tags=(tag, "link"))
        c = self.canvas
        c.tag_bind(tag, "<Enter>", lambda e: (c.itemconfigure(tag, fill=COLORS["accent_hover"]),
                                             c.configure(cursor="hand2")))
        c.tag_bind(tag, "<Leave>", lambda e: (c.itemconfigure(tag, fill=COLORS[color]), c.configure(cursor="")))
        c.tag_bind(tag, "<Button-1>", lambda e: cmd())
        return i, bottom

    def _section_head(self, x, y, w, key, eyebrow, title, lead=None, center=False) -> int:
        self.anchors[key] = y
        ax, an, js = (x + w / 2, "n", "center") if center else (x, "nw", "left")
        _i, y = self._text(ax, y, eyebrow.upper(), "eyebrow", "accent", anchor=an, justify=js)
        _i, y = self._text(ax, y + px(6), title, "h2", "text", width=w, anchor=an, justify=js)
        if lead:
            _i, y = self._text(ax, y + px(8), lead, "lead", "muted", width=min(w, px(760)), anchor=an, justify=js)
        return y + px(24)

    def _grid(self, x, y, w, cols, gap, cells, draw_cell) -> int:
        """Dispose des cartes en grille ; chaque rangée prend la hauteur de sa carte la plus haute."""
        cw = (w - gap * (cols - 1)) / cols
        for r0 in range(0, len(cells), cols):
            row = cells[r0:r0 + cols]
            parts = []
            for k, cell in enumerate(row):
                cx = x + k * (cw + gap)
                first = self.canvas.create_rectangle(0, 0, 0, 0, state="hidden")
                bottom = draw_cell(cx, y, cw, cell)
                parts.append((cx, first, bottom))
            h = max(b for _x, _f, b in parts) - y
            for cx, first, _b in parts:
                card = self._box(cx, y, cw, h, COLORS["panel"], COLORS["card_border"])
                self.canvas.tag_lower(card, first)
            y += h + gap
        return y - gap

    def _capture(self, width: int):
        """Capture réelle de l'interface, réduite à `width` px, coins arrondis ; None si absente."""
        theme = self.app.settings.theme
        path = accueil.capture_path(theme)
        if not path:
            return None
        src = self._capture_src.get(path)
        if src is None:
            try:
                with Image.open(path) as im:
                    src = im.convert("RGBA")
                    src.load()
            except Exception:
                return None
            self._capture_src[path] = src
        width = max(160, int(width) // 8 * 8)
        def build():
            h = round(src.height * width / src.width)
            img = src.resize((width, h), Image.LANCZOS)
            mask = Image.new("L", (width * 2, h * 2), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, width * 2 - 1, h * 2 - 1], px(20), fill=255)
            img.putalpha(mask.resize((width, h), Image.LANCZOS))
            return img
        return self._photo(("capture", path, width), build)

    def invalidate(self) -> None:
        """V3 : la source ou ses données ont changé ; relit le tableau de bord au prochain dessin."""
        self._stale = True
        self.dirty = True
        if self.frame.winfo_ismapped():
            if self._job is not None:
                self.canvas.after_cancel(self._job)
            self._job = self.canvas.after(60, self.redraw)

    def _thumb(self, path: str, w: int, h: int, r: int):
        """Vignette du cache d'iphotor recadrée à w × h, coins arrondis ; None si illisible."""
        w, h = max(16, int(w)), max(16, int(h))

        def build():
            src = self._thumb_src.get(path)
            if src is None:
                if len(self._thumb_src) > 64:
                    self._thumb_src.clear()
                src = self._thumb_src[path] = load_pil_image(path, 400, 400).convert("RGB")
            img = ImageOps.fit(src, (w, h), Image.LANCZOS).convert("RGBA")
            mask = Image.new("L", (w * 2, h * 2), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], r * 2, fill=255)
            img.putalpha(mask.resize((w, h), Image.LANCZOS))
            return img
        try:
            return self._photo(("thumb", path, w, h, r), build)
        except Exception:      # vignette du cache abîmée : la case n'est pas dessinée
            return None

    def _fit(self, text: str, font: str, width: float, keep_end: bool = False) -> str:
        """Texte raccourci (…) pour tenir dans `width` px."""
        f = self.f[font]
        if f.measure(text) <= width:
            return text
        while len(text) > 1 and f.measure(("…" + text) if keep_end else (text + "…")) > width:
            text = text[1:] if keep_end else text[:-1]
        return ("…" + text) if keep_end else (text + "…")

    def _hit(self, first: int, tag: str, cmd, swap: Optional[tuple] = None) -> None:
        """Rend cliquables les éléments dessinés après `first` (main au survol ; `swap` : (normal, survol))."""
        c = self.canvas
        for i in c.find_all():
            if i > first:
                c.addtag_withtag(tag, i)

        def hover(on):
            c.configure(cursor="hand2" if on else "")
            if swap:
                c.itemconfigure(swap[0], state="hidden" if on else "normal")
                c.itemconfigure(swap[1], state="normal" if on else "hidden")
        c.tag_bind(tag, "<Enter>", lambda e: hover(True))
        c.tag_bind(tag, "<Leave>", lambda e: hover(False))
        c.tag_bind(tag, "<Button-1>", lambda e: cmd())

    def _card(self, x, y, w, h, first: int, tag: str, cmd, r=None) -> None:
        """Carte cliquable : fond normal et fond de survol (bordure d'accent) sous le contenu."""
        col = COLORS
        normal = self._box(x, y, w, h, col["panel"], col["card_border"], r=r)
        over = self._box(x, y, w, h, mix(col["panel"], col["accent"], 0.07), col["accent"], r=r)
        self.canvas.itemconfigure(over, state="hidden")
        self.canvas.tag_lower(over, first)
        self.canvas.tag_lower(normal, first)
        self._hit(first, tag, cmd, (normal, over))

    def _draw_dashboard(self, x0: int, y: int, cw: int) -> int:
        """V3 (étape 4) : tableau de bord (source ouverte, photo, chiffres, accès rapides, photos et sources
        récentes) ; renvoie le bas. Tout est lu dans `self.data` (MainWindow.home_data)."""
        a, c, col = self.app, self.canvas, COLORS
        d = self.data or {}
        kind = d.get("kind")
        narrow = cw < px(640)
        self.anchors["dash"] = y

        # -- en-tête : texte, actions et une photo réelle de la source ----------------------
        hero_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
        ip = px(36) if not narrow else px(20)
        hero = d.get("hero")
        two = cw >= px(900)
        tw = (cw - 2 * ip) * (0.5 if two else 1.0)
        tx, ty = x0 + ip, y + ip
        if kind in ("library", "folder"):
            role = "accent2" if d.get("ok") else "warning"
            label = {"library": "BIBLIOTHÈQUE", "folder": "DOSSIER"}[kind]
            state = "branchée" if d.get("ok") else "débranchée"
            c.create_image(tx, ty + px(5), image=a.dot_image(role), anchor="w")
            line = self._fit(f"{label}  ·  {d.get('name', '')}  ·  {state}".upper(), "eyebrow", tw - px(16))
            _i, ty = self._text(tx + px(14), ty, line, "eyebrow", role)
            ty += px(10)
        elif kind == "collections":
            _i, ty = self._text(tx, ty, "COLLECTIONS  ·  ALBUMS VIRTUELS, PANIER ET HISTORIQUES", "eyebrow", "accent")
            ty += px(10)
        _i, ty = self._text(tx, ty, accueil.DASH_TITLE, "display" if cw >= px(700) else "display_s", "text", width=tw)
        _i, ty = self._text(tx, ty + px(8), accueil.DASH_SUBTITLE, "lead", "muted", width=tw)
        if not kind:
            _i, ty = self._text(tx, ty + px(14), accueil.DASH_EMPTY, "body", "text", width=tw)
        elif d.get("building"):
            _i, ty = self._text(tx, ty + px(14), "Indexation en cours : les chiffres et les photos apparaîtront "
                                "dès qu'elle sera terminée.", "body", "warning", width=tw)
        elif kind in ("library", "folder") and not d.get("ok"):
            _i, ty = self._text(tx, ty + px(14), "La source est débranchée : l'index reste consultable, les "
                                "originaux ne sont plus accessibles. Rebranchez le disque pour les revoir.",
                                "body", "warning", width=tw)
        specs = []
        if kind:
            specs.append(("Explorer mes photos", a.leave_home, "Accent.TButton", "photos", "nw",
                          "Revenir à l'explorateur, dans la vue laissée"))
        specs += [("Ouvrir une bibliothèque", a.open_library_dialog, "TButton" if kind else "Accent.TButton",
                   "album", "nw", "Ouvrir une bibliothèque iPhoto ou Photos (Ctrl+O)"),
                  ("Explorer un dossier", a.open_folder_dialog, "TButton", "folder_open", "nw",
                   "Explorer les images d'un dossier (Ctrl+Maj+O)")]
        ty = self._buttons(tx, ty + px(22), tw, specs)
        text_bottom = ty
        bottom = text_bottom
        if hero is not None:
            vid, ph, path, is_fav = hero
            iw = int(min((cw - 2 * ip - tw - px(36)) if two else (cw - 2 * ip), px(620)))
            ih = int(min(iw * 0.64, px(360)))
            img = self._thumb(path, iw, ih, px(14))
            if img is not None:
                ix = (x0 + cw - ip - iw) if two else tx
                iy = (y + ip) if two else text_bottom + px(26)
                ph_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
                c.create_image(ix, iy, image=img, anchor="nw")
                when = format_date(ph.date, with_time=False)
                cap = ("♥ Favori  ·  " if is_fav else "") + ph.label + (f"  ·  {when}" if when else "")
                _i, cap_b = self._text(ix, iy + ih + px(10), self._fit(cap, "small", iw), "small", "muted")
                _i, cap_b = self._text(ix, cap_b + px(2), "Photo du jour, tirée de " + ("vos favoris" if is_fav
                                       else "vos photos récentes") + " · cliquez pour l'ouvrir", "small", "faint")
                ids = d.get("recent_ids") or []
                cmd = ((lambda: a.open_home_photo(ids, ids.index(vid))) if vid in ids
                       else (lambda: a.open_home_photo([vid], 0)))
                self._hit(ph_first, "dash_hero", cmd)
                bottom = max(text_bottom, cap_b) if two else cap_b
        elif two and not kind:
            # sans source : visuel d'accueil (logo), à droite du texte
            vw = cw - 2 * ip - tw - px(36)
            vx, vy, vh = x0 + cw - ip - vw, y + ip, max(px(200), text_bottom - y - ip)
            self._box(vx, vy, vw, vh, col["accent_soft"], None, r=px(14), bg=col["panel"], shadow=False)
            c.create_image(vx + vw / 2, vy + vh / 2 - px(18), image=a.icons.get("logo", 96), anchor="center")
            self._text(vx + vw / 2, vy + vh / 2 + px(44), "Iphotor", "brand", "accent_soft_text", anchor="n")
            bottom = max(text_bottom, vy + vh)
        hero_h = bottom + ip - y
        box = self._box(x0, y, cw, hero_h, col["panel"], col["card_border"], r=px(18))
        c.tag_lower(box, hero_first)
        y += hero_h + px(24)

        # -- chiffres (compteurs déjà affichés par le panneau latéral) -------------------------
        stats = d.get("stats") or []
        if stats and not d.get("building"):
            scols = 4 if cw >= px(760) else 2
            gap = px(14)
            sw = (cw - gap * (scols - 1)) / scols
            sh = px(92)
            for k, (icon, label, value, target, role) in enumerate(stats):
                sx = x0 + (k % scols) * (sw + gap)
                sy = y + (k // scols) * (sh + gap)
                first = c.create_rectangle(0, 0, 0, 0, state="hidden")
                self._chip(sx + px(18), sy + (sh - px(40)) / 2, icon, role)
                self._text(sx + px(72), sy + px(18), value or "—", "stat", "text")
                self._text(sx + px(72), sy + px(56), label, "body", "muted")
                go = {"all": "all", "albums": "sec:albums", "events": "sec:events", "fav": "fav",
                      "tags": "sec:tags"}[target]
                self._card(sx, sy, sw, sh, first, f"dash_stat{k}", lambda g=go: a._rail_go(g), r=px(14))
            y += ((len(stats) + scols - 1) // scols) * (sh + gap) - gap + px(36)

        # -- accès rapides --------------------------------------------------------------------
        _i, y = self._text(x0, y, "Accès rapides", "h3l", "text")
        y += px(14)
        quick = [q for q in accueil.QUICK if not (kind == "folder" and q[0] == "albums")
                 and not (kind == "collections" and q[0] in ("timeline", "albums"))]
        qcols = 4 if cw >= px(900) else (2 if cw >= px(460) else 1)
        gap = px(12)
        qw = (cw - gap * (qcols - 1)) / qcols
        qh = px(70)
        for k, (key, icon, title, hint) in enumerate(quick):
            cmd = a.home_action(key)
            if cmd is None:
                continue
            qx = x0 + (k % qcols) * (qw + gap)
            qy = y + (k // qcols) * (qh + gap)
            first = c.create_rectangle(0, 0, 0, 0, state="hidden")
            self._chip(qx + px(14), qy + (qh - px(38)) / 2, icon, "accent", px(38))
            self._text(qx + px(64), qy + px(15), self._fit(title, "h3", qw - px(78)), "h3", "text")
            self._text(qx + px(64), qy + px(37), self._fit(hint, "small", qw - px(78)), "small", "muted")
            self._card(qx, qy, qw, qh, first, f"dash_quick{k}", cmd, r=px(12))
            self.actions_drawn.append(key)
        y += ((len(quick) + qcols - 1) // qcols) * (qh + gap) - gap + px(36)

        # -- photos récentes (vignettes déjà en cache) ---------------------------------------
        recent = d.get("recent") or []
        if recent:
            self.anchors["recent"] = y
            _i, hb = self._text(x0, y, "Photos récentes", "h3l", "text")
            self._link(x0 + cw, y + px(3), "Toutes les photos ›", lambda: a._rail_go("all"), anchor="ne")
            y = hb + px(14)
            gap = px(12)
            n = max(1, int((cw + gap) // (px(120) + gap)))
            ts = (cw - gap * (n - 1)) / n
            ids = d.get("recent_ids") or []
            for k, (vid, ph, path) in enumerate(recent[:n]):
                rx = x0 + k * (ts + gap)
                img = self._thumb(path, ts, ts, px(10))
                if img is None:
                    continue
                first = c.create_rectangle(0, 0, 0, 0, state="hidden")
                c.create_image(rx, y, image=img, anchor="nw")
                ring = self._photo(("ring", int(ts), col["accent"]),
                                   lambda: rounded_image(int(ts), int(ts), px(10), None, col["accent"], 2.0))
                over = c.create_image(rx, y, image=ring, anchor="nw", state="hidden")
                when = format_date(ph.date, with_time=False)
                self._text(rx, y + ts + px(6), self._fit(when or ph.label, "small", ts), "small", "muted")
                cmd = (lambda i=ids.index(vid): a.open_home_photo(ids, i)) if vid in ids else \
                      (lambda v=vid: a.open_home_photo([v], 0))
                plain = c.create_rectangle(0, 0, 0, 0, state="hidden")
                self._hit(first, f"dash_photo{k}", cmd, (plain, over))
            y += ts + px(6) + self.f["small"].metrics("linespace") + px(36)

        # -- sources récentes --------------------------------------------------------------------
        sources = d.get("sources") or []
        if sources:
            self.anchors["sources"] = y
            _i, y = self._text(x0, y, "Sources récentes", "h3l", "text")
            y += px(14)
            scols = 2 if cw >= px(760) else 1
            gap = px(12)
            sw = (cw - gap * (scols - 1)) / scols
            sh = px(74)
            pills = {"missing": ("Inaccessible", "warning"), "invalid": ("Illisible", "error"),
                     "new": ("Jamais ouverte", "accent")}
            for k, (skind, root, name, state, text, current) in enumerate(sources):
                sx = x0 + (k % scols) * (sw + gap)
                sy = y + (k // scols) * (sh + gap)
                first = c.create_rectangle(0, 0, 0, 0, state="hidden")
                self._chip(sx + px(14), sy + (sh - px(38)) / 2, "library" if skind == "library" else "folder",
                           "accent2" if state == "indexed" else ("warning" if state == "missing" else "accent"),
                           px(38))
                pill_txt, pill_role = ("Ouverte", "accent2") if current else pills.get(state, ("", ""))
                pw = (self.f["small_b"].measure(pill_txt) + px(18)) if pill_txt else 0
                avail = sw - px(64) - px(16) - (pw + px(10) if pw else 0)
                self._text(sx + px(64), sy + px(13), self._fit(safe_text(name), "h3", avail), "h3", "text")
                self._text(sx + px(64), sy + px(33), self._fit(safe_text(text), "small", sw - px(80)), "small",
                           "muted")
                self._text(sx + px(64), sy + px(50), self._fit(safe_text(os.path.dirname(root)), "small",
                                                               sw - px(80), keep_end=True), "small", "faint")
                if pw:
                    px0 = sx + sw - px(14) - pw
                    pill = self._photo(("pill", pw, col[pill_role], col["panel"]),
                                       lambda: rounded_image(pw, px(22), px(11), mix(col["panel"], col[pill_role], 0.18),
                                                             None, bg=col["panel"]))
                    c.create_image(px0, sy + px(12), image=pill, anchor="nw")
                    self._text(px0 + pw / 2, sy + px(23), pill_txt, "small_b", pill_role, anchor="center")
                if skind == "library":
                    cmd = a.leave_home if current else (lambda r=root: a.switch_library(r))
                else:
                    cmd = a.leave_home if current else (lambda r=root: a.open_folder_path(r))
                self._card(sx, sy, sw, sh, first, f"dash_src{k}", cmd, r=px(12))
            y += ((len(sources) + scols - 1) // scols) * (sh + gap) - gap + px(36)
        return y

    # -- dessin ------------------------------------------------------------------------
    def scroll_to(self, key: str) -> None:
        y = self.anchors.get(key)
        region = str(self.canvas.cget("scrollregion")).split()
        total = float(region[-1]) if len(region) == 4 else 0.0
        if y is not None and total > 0:
            self.canvas.yview_moveto(max(0.0, (y - px(24)) / total))

    def redraw(self) -> None:
        self._job = None
        c = self.canvas
        W = c.winfo_width()
        if W < 50:
            return
        frac = c.yview()[0]
        self._width = W
        self.dirty = False
        for w in self._widgets:
            w.destroy()
        self._widgets = []
        c.delete("all")
        self.anchors = {}
        self.actions_drawn = []
        a = self.app
        col = COLORS
        pad = px(48) if W >= px(900) else px(18)
        cw = W - 2 * pad                  # 2.8.1 : toute la largeur de la fenêtre (plus de largeur maximale)
        x0 = (W - cw) // 2
        narrow = cw < px(640)
        y = px(22)
        if self._stale or self.data is None:      # V3 : données du tableau de bord (relues si la source change)
            self._stale = False
            try:
                self.data = a.home_data()
            except Exception:                     # jamais d'accueil cassé : le tableau de bord se réduit
                traceback.print_exc()
                self.data = {}

        # -- barre de navigation interne --------------------------------------------------
        self._icon(x0, y + px(2), "home", "accent", px(18))
        _i, _b = self._text(x0 + px(26), y + px(2), "Accueil", "h3", "text")
        bx = x0 + px(26) + self.f["h3"].measure("Accueil") + px(22)
        if cw >= px(820):
            for key, label in accueil.SECTIONS:
                if key == "platforms" and cw < px(980):
                    continue
                self._link(bx, y + px(4), label, lambda k=key: self.scroll_to(k), color="muted", font="body")
                bx += self.f["body"].measure(label) + px(20)
        back, _bw, bh = self._button(x0 + cw, y - px(4), "Explorer mes photos", a.leave_home, "TButton",
                                     "chev_right", anchor="ne", tip="Revenir à l'explorateur (bibliothèque, "
                                     "dossier ou collections)")
        back.configure(compound="right")
        y += max(bh, px(26)) + px(18)

        # -- V3 (étape 4) : tableau de bord, puis la présentation d'iphotor ----------------------
        y = self._draw_dashboard(x0, y, cw) + px(36)
        y = self._section_head(x0, y, cw, "about", "Découvrir iphotor", "Présentation",
                               "Ce que fait iphotor, ce qu'il lit et comment il protège vos photothèques.")

        # -- 1. Hero ---------------------------------------------------------------------
        hero_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
        ip = px(44) if not narrow else px(22)
        two = cw >= px(940)
        tw = (cw - 2 * ip) * (0.47 if two else 1.0)
        tx, ty = x0 + ip, y + ip
        c.create_image(tx, ty, image=a.icons.get("logo", 48), anchor="nw")
        _i, brand_b = self._text(tx + px(60), ty, "Iphotor", "brand", "text")
        _i, sub_b = self._text(tx + px(60), brand_b + px(2), f"Explorateur de photothèques  ·  version {APP_VERSION}",
                               "small", "muted")
        ty = max(ty + px(48), sub_b) + px(24)
        _i, ty = self._text(tx, ty, accueil.HERO_TITLE, "display" if cw >= px(700) else "display_s", "text", width=tw)
        _i, ty = self._text(tx, ty + px(12), accueil.HERO_SUBTITLE, "lead", "muted", width=tw)
        ty += px(18)
        for point in accueil.HERO_POINTS:
            self._icon(tx, ty + 1, "check", "success", px(16))
            _i, ty = self._text(tx + px(24), ty, point, "body", "text", width=tw - px(24))
            ty += px(8)
        ty = self._buttons(tx, ty + px(14), tw, [
            ("Ouvrir une photothèque", a.open_library_dialog, "Accent.TButton", "album",
             "nw", "Ouvrir une bibliothèque iPhoto ou Photos (Ctrl+O)"),
            ("Explorer un dossier", a.open_folder_dialog, "TButton", "folder_open",
             "nw", "Explorer les images d'un dossier (Ctrl+Maj+O)"),
        ])
        self.actions_drawn += ["open_library", "open_folder"]
        text_bottom = ty
        iw = (cw - 2 * ip - tw - px(40)) if two else min(cw - 2 * ip, px(760))
        img = self._capture(iw)
        if img is not None:
            ih = img.height()
            if two:
                ix = x0 + cw - ip - img.width()
                iy = y + ip + max(0, (text_bottom - (y + ip) - ih - px(22)) // 2)
            else:
                ix = x0 + (cw - img.width()) // 2
                iy = text_bottom + px(30)
            self._box(ix, iy, img.width(), ih, col["panel"], col["card_border"], r=px(10), bg=col["panel"])
            c.create_image(ix, iy, image=img, anchor="nw")
            _i, cap_b = self._text(ix + img.width() / 2, iy + ih + px(10), "Capture réelle d'iphotor, bibliothèque de "
                                   "démonstration", "small", "faint", anchor="n", justify="center")
            bottom = max(text_bottom, cap_b)
        else:
            bottom = text_bottom
        hero_h = bottom + ip - y
        hero = self._box(x0, y, cw, hero_h, col["panel"], col["card_border"], r=px(18))
        c.tag_lower(hero, hero_first)
        y += hero_h + px(64)

        cols3 = 3 if cw >= px(900) else (2 if cw >= px(600) else 1)

        # -- 2. Pourquoi Iphotor ? --------------------------------------------------------
        y = self._section_head(x0, y, cw, "why", "Avantages", "Pourquoi Iphotor ?",
                               "Un explorateur pensé pour les photothèques que l'on ne veut pas perdre, "
                               "et qui ne touche jamais à vos fichiers.")

        def why_cell(cx, cy, w, item):
            self._chip(cx + px(22), cy + px(22), item.icon, "accent")
            _i, b = self._text(cx + px(22), cy + px(76), item.title, "h3", "text", width=w - px(44))
            _i, b = self._text(cx + px(22), b + px(6), item.text, "body", "muted", width=w - px(44))
            return b + px(22)
        y = self._grid(x0, y, cw, cols3, px(16), list(accueil.WHY), why_cell) + px(72)

        # -- 3. Fonctionnalités -----------------------------------------------------------
        y = self._section_head(x0, y, cw, "features", "Fonctionnalités", "Les fonctionnalités principales",
                               "Quatre familles d'outils, toutes accessibles depuis l'explorateur, la barre "
                               "d'outils et les menus.")
        fcols = 3 if cw >= px(900) else (2 if cw >= px(560) else 1)
        for fam in accueil.FAMILIES:
            self._chip(x0, y, fam.icon, fam.color, px(44), bg=col["bg"])
            _i, b1 = self._text(x0 + px(58), y + 1, fam.name.upper(), "h3l", fam.color)
            _i, b2 = self._text(x0 + px(58), b1 + px(2), fam.tagline, "body", "muted", width=cw - px(58))
            y = max(y + px(44), b2) + px(14)

            def feat_cell(cx, cy, w, item, fam=fam):
                self._icon(cx + px(18), cy + px(18), item.icon, fam.color, px(20))
                _i, b = self._text(cx + px(48), cy + px(18), item.title, "h3", "text", width=w - px(66))
                _i, b = self._text(cx + px(48), b + px(4), item.text, "small", "muted", width=w - px(66))
                cmd = a.home_action(item.action) if item.action else None
                if cmd is not None:
                    _i, b = self._link(cx + px(48), b + px(8), f"{item.action_label} ›", cmd)
                    self.actions_drawn.append(item.action)
                return b + px(18)
            y = self._grid(x0, y, cw, fcols, px(12), list(fam.items), feat_cell) + px(36)
        y += px(36)

        # -- 4. Compatibilité -------------------------------------------------------------
        y = self._section_head(x0, y, cw, "compat", "Compatibilité", "Compatible avec vos bibliothèques",
                               "Des anciennes photothèques iPhoto aux bibliothèques Photos récentes, toujours "
                               "ouvertes en lecture seule.")
        lcols = 4 if cw >= px(1000) else (2 if cw >= px(560) else 1)

        def lib_cell(cx, cy, w, item):
            self._chip(cx + px(20), cy + px(20), item.icon, "accent", px(36))
            _i, b = self._text(cx + px(20), cy + px(68), item.title, "h3l", "text", width=w - px(40))
            _i, b = self._text(cx + px(20), b + px(6), item.text, "small", "muted", width=w - px(40))
            return b + px(20)
        y = self._grid(x0, y, cw, lcols, px(16), list(accueil.LIBRARIES), lib_cell) + px(28)

        tbl_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
        tp = px(24)
        ty = y + tp
        _i, ty = self._text(x0 + tp, ty, "Formats pris en charge", "h3l", "text")
        ty += px(14)
        stack = cw < px(760)
        c1 = px(260) if not stack else cw - 2 * tp
        badge_roles = {"Natif": "success", "Facultatif": "video", "Aperçu intégré": "accent", "Vignette": "secondary"}
        for k, (fmt, level, note) in enumerate(accueil.FORMATS):
            if k:
                c.create_line(x0 + tp, ty, x0 + cw - tp, ty, fill=col["separator"])
                ty += px(12)
            _i, b1 = self._text(x0 + tp, ty, fmt, "body", "text", width=c1 - px(12))
            role = badge_roles.get(level, "accent")
            bx = x0 + tp + (0 if stack else c1)
            by = (b1 + px(6)) if stack else ty
            bw_ = self.f["small_b"].measure(level) + px(20)
            pill = self._photo(("pill", bw_, col[role], col["panel"]),
                               lambda: rounded_image(bw_, px(22), px(11), mix(col["panel"], col[role], 0.16), None,
                                                     bg=col["panel"]))
            c.create_image(bx, by, image=pill, anchor="nw")
            self._text(bx + bw_ / 2, by + px(11), level, "small_b", role, anchor="center")
            nx = x0 + tp + (0 if stack else c1 + px(140))
            ny = (by + px(30)) if stack else ty
            _i, b3 = self._text(nx, ny, note, "small", "muted", width=x0 + cw - tp - nx)
            ty = max(b1, by + px(22), b3) + px(12)
        _i, ty = self._link(x0 + tp, ty + px(4), "Vérifier les dépendances installées sur cet ordinateur ›",
                            a.show_diagnostic)
        self.actions_drawn.append("diagnostic")
        _i, ty = self._text(x0 + tp, ty + px(8), "Les formats facultatifs ne sont décodés que si la dépendance "
                            "correspondante est installée ; sinon la vignette l'indique.", "small", "faint",
                            width=cw - 2 * tp)
        tbl = self._box(x0, y, cw, ty + tp - y, col["panel"], col["card_border"])
        c.tag_lower(tbl, tbl_first)
        y = ty + tp + px(72)

        # -- 5. Confidentialité (bande pleine largeur) --------------------------------------
        band_top = y
        band_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
        self.anchors["privacy"] = y
        y += px(56)
        soft = col["accent_soft"]
        self._chip(x0 + cw / 2 - px(28), y, "shield", "accent", px(56), bg=soft)
        y += px(72)
        _i, y = self._text(x0 + cw / 2, y, "CONFIDENTIALITÉ ET SÉCURITÉ", "eyebrow", "accent_soft_text",
                           anchor="n", justify="center")
        _i, y = self._text(x0 + cw / 2, y + px(6), accueil.PRIVACY_TITLE, "display_s", "accent_soft_text", width=cw,
                           anchor="n", justify="center")
        _i, y = self._text(x0 + cw / 2, y + px(12), accueil.PRIVACY_TEXT, "lead", "text", width=min(cw, px(720)),
                           anchor="n", justify="center")
        y += px(30)
        pcols = 2 if cw >= px(640) else 1
        gap = px(12)
        pw = (cw - gap * (pcols - 1)) / pcols
        for r0 in range(0, len(accueil.PRIVACY), pcols):
            row = accueil.PRIVACY[r0:r0 + pcols]
            parts = []
            for k, txt in enumerate(row):
                cx = x0 + k * (pw + gap)
                first = c.create_rectangle(0, 0, 0, 0, state="hidden")
                self._icon(cx + px(16), y + px(14), "check", "success", px(18))
                _i, b = self._text(cx + px(44), y + px(14), txt, "body", "text", width=pw - px(60))
                parts.append((cx, first, b))
            h = max(max(b for _x, _f, b in parts) + px(14), y + px(46)) - y
            for cx, first, _b in parts:
                card = self._box(cx, y, pw, h, col["panel"], None, r=px(10), bg=soft, shadow=False)
                c.tag_lower(card, first)
            y += h + gap
        y += px(10)
        _i, y = self._text(x0 + cw / 2, y, "Copier des photos n'est ni une synchronisation ni une sauvegarde "
                           "automatique : une copie n'a lieu que lorsque vous la demandez, vers le dossier que vous "
                           "choisissez.", "small", "muted", width=min(cw, px(720)), anchor="n", justify="center")
        _i, y = self._link(x0 + cw / 2, y + px(14), "Où iphotor enregistre-t-il ses données ? ›", a.show_cache_info,
                           color="accent_soft_text", anchor="n")
        self.actions_drawn.append("cache_info")
        y += px(56)
        band = c.create_rectangle(0, band_top, W, y, fill=soft, outline="")
        c.tag_lower(band, band_first)
        y += px(72)

        # -- 6. Plateformes ---------------------------------------------------------------
        y = self._section_head(x0, y, cw, "platforms", "Plateformes", "Une application multiplateforme",
                               "Le même logiciel, les mêmes garanties, sous Linux et sous Windows.")
        current = "Windows 10 / 11" if osutil.IS_WINDOWS else "Debian 13"

        def plat_cell(cx, cy, w, plat):
            name, bullets = plat
            self._chip(cx + px(22), cy + px(22), "monitor", "accent", px(40))
            _i, b = self._text(cx + px(76), cy + px(32), name, "h3l", "text")
            if name == current:
                lw = self.f["small_b"].measure("Cet ordinateur") + px(20)
                pill = self._photo(("pill", lw, col["success"], col["panel"]),
                                   lambda: rounded_image(lw, px(22), px(11), mix(col["panel"], col["success"], 0.16), None,
                                                         bg=col["panel"]))
                pill_x = cx + px(76) + self.f["h3l"].measure(name) + px(12)
                if pill_x + lw <= cx + w - px(16):
                    c.create_image(pill_x, cy + px(31), image=pill, anchor="nw")
                    self._text(pill_x + lw / 2, cy + px(42), "Cet ordinateur", "small_b", "success", anchor="center")
            b = cy + px(80)
            for bl in bullets:
                self._icon(cx + px(22), b + 1, "check", "accent", px(16))
                _i, b = self._text(cx + px(48), b, bl, "body", "text", width=w - px(70))
                b += px(8)
            return b + px(14)
        y = self._grid(x0, y, cw, 2 if cw >= px(640) else 1, px(16), list(accueil.PLATFORMS), plat_cell)
        plat = "Windows" if osutil.IS_WINDOWS else ("Linux" if sys.platform.startswith("linux") else sys.platform)
        _i, y = self._text(x0 + cw / 2, y + px(18), f"iphotor {APP_VERSION}  ·  {plat}  ·  Python "
                           f"{sys.version_info.major}.{sys.version_info.minor}", "small", "muted", anchor="n",
                           justify="center")
        y += px(72)

        # -- 7. Appel à l'action ----------------------------------------------------------
        cta_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
        cp = px(48) if not narrow else px(24)
        cy = y + cp
        c.create_rectangle(x0 + cw / 2 - px(28), y + 1, x0 + cw / 2 + px(28), y + px(5), fill=col["accent_fill"], outline="")
        _i, cy = self._text(x0 + cw / 2, cy, accueil.CTA_TITLE, "h2" if narrow else "display_s", "text",
                            width=cw - 2 * cp, anchor="n", justify="center")
        _i, cy = self._text(x0 + cw / 2, cy + px(12), accueil.CTA_TEXT, "lead", "muted", width=min(cw - 2 * cp, px(700)),
                            anchor="n", justify="center")
        cy += px(26)
        specs = [("Ouvrir une bibliothèque", a.open_library_dialog, "Accent.TButton", "album"),
                 ("Explorer un dossier", a.open_folder_dialog, "TButton", "folder_open"),
                 ("Découvrir les fonctionnalités", lambda: self.scroll_to("features"), "TButton", "chev_down")]
        self.actions_drawn.append("features")
        # centrage : mesure préalable des boutons
        probe = [ttk.Button(c, text=t, style=s, image=a.icons.get(i, 16), compound="left", padding=(px(14), px(7)))
                 for t, _f, s, i in specs]
        widths = []
        for p in probe:
            p.update_idletasks()
            widths.append(p.winfo_reqwidth())
            p.destroy()
        total_w = sum(widths) + 10 * (len(widths) - 1)
        if total_w <= cw - 2 * cp:
            bx = x0 + (cw - total_w) / 2
            cy = self._buttons(bx, cy, total_w + 1, specs)
        else:
            for spec, bw_ in zip(specs, widths):
                _b, _w, bh = self._button(x0 + (cw - bw_) / 2, cy, *spec)
                cy += bh + px(10)
            cy -= px(10)
        cta = self._box(x0, y, cw, cy + cp - y, col["panel"], col["card_border"], r=px(18))
        c.tag_lower(cta, cta_first)
        y = cy + cp + px(28)

        # -- pied de page ----------------------------------------------------------------
        foot_first = c.create_rectangle(0, 0, 0, 0, state="hidden")
        chk = ttk.Checkbutton(c, text="Afficher cet accueil au démarrage", variable=self.startup_var,
                              command=self._toggle_startup)
        self._widgets.append(chk)
        self._bind_wheel(chk)
        chk.update_idletasks()
        c.create_window(x0 + px(18), y + px(12), window=chk, anchor="nw")
        fb = y + px(12) + chk.winfo_reqheight()
        hint = "Accueil : bouton de la barre supérieure, menu Affichage ou Aide"
        if cw - chk.winfo_reqwidth() - px(60) > self.f["small"].measure(hint):
            self._text(x0 + cw - px(18), y + px(14), hint, "small", "faint", anchor="ne")
        else:
            _i, fb = self._text(x0 + px(18), fb + px(6), hint, "small", "faint", width=cw - px(36))
        foot = self._box(x0, y, cw, fb + px(12) - y, col["panel"], col["card_border"], r=px(12), shadow=False)
        c.tag_lower(foot, foot_first)
        y = fb + px(12) + px(32)
        c.configure(scrollregion=(0, 0, W, y))
        if frac:
            c.yview_moveto(frac)

    def _toggle_startup(self) -> None:
        self.app.settings.home_startup = bool(self.startup_var.get())
        self.app.settings.save()


class SettingsWindow:
    """V3 (étape 6) : fenêtre Réglages. Elle regroupe les réglages existants, avec les mêmes variables et les
    mêmes commandes que les menus (qui restent) : un changement est appliqué et enregistré aussitôt."""

    def __init__(self, app: "MainWindow"):
        self.app = app
        st = app.settings
        win = self.win = tk.Toplevel(app.root)
        win.title("Réglages — iphotor")
        win.configure(bg=COLORS["panel"])
        fit_window(win, 660, 760, 520, 420)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda e: self.close())

        head = ttk.Frame(win, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_XL, SPACE_M))
        head.pack(side="top", fill="x")
        ttk.Label(head, image=app.icons.get("gear", 28, "accent"), style="Panel.TLabel").pack(
            side="left", padx=(0, SPACE_M), anchor="n")
        txt = ttk.Frame(head, style="Panel.TFrame")
        txt.pack(side="left", fill="x", expand=True)
        ttk.Label(txt, text="Réglages", style="Title.TLabel").pack(anchor="w")
        ttk.Label(txt, text="Appliqués et enregistrés aussitôt ; les mêmes choix restent dans les menus.",
                  style="Muted.TLabel").pack(anchor="w")

        foot = ttk.Frame(win, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Separator(win, orient="horizontal").pack(side="bottom", fill="x")
        ttk.Button(foot, text="Fermer", style="Accent.TButton", command=self.close).pack(side="right")
        ttk.Button(foot, text="Raccourcis clavier", command=app.show_shortcuts).pack(side="left")
        ttk.Button(foot, text="Diagnostic", command=app.show_diagnostic).pack(side="left", padx=(SPACE_S, 0))

        # contenu défilant
        outer = ttk.Frame(win, style="Panel.TFrame")
        outer.pack(side="top", fill="both", expand=True)
        canvas = self.canvas = tk.Canvas(outer, bg=COLORS["panel"], highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = self.body = ttk.Frame(canvas, style="Panel.TFrame", padding=(SPACE_XL, 0, SPACE_XL, SPACE_L))
        item = canvas.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
        for w in (canvas, body):
            w.bind("<Button-4>", lambda e: canvas.yview_scroll(-3, "units"), add="+")
            w.bind("<Button-5>", lambda e: canvas.yview_scroll(3, "units"), add="+")
            w.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-3 if e.delta > 0 else 3, "units"), add="+")

        a = app
        self.section("Apparence")
        self.check("Thème sombre", a.theme_var, lambda: a.set_theme("dark" if a.theme_var.get() else "light"))
        self.check("Barre d'outils", a.toolbar_var, a.toggle_toolbar)
        self.check("Panneau latéral réduit en colonne d'icônes (F9)", a.sidebar_var,
                   lambda: a.toggle_sidebar(a.sidebar_var.get()))
        self.check("Légende des pastilles au-dessus de la grille", a.legend_var,
                   lambda: a.show_tile_legend(a.legend_var.get()))
        self.home_var = tk.BooleanVar(value=st.home_startup)
        self.check("Afficher l'accueil au démarrage", self.home_var, self._home_startup)

        self.section("Grille")
        self.check("En-têtes de mois quand les photos sont triées par date", a.sections_var, a.toggle_grid_sections)
        self.check("Défilement continu (sans pagination)", a.continuous_var, a.toggle_continuous)
        row = self.row()
        ttk.Label(row, text="Taille des vignettes", style="Panel.TLabel").pack(side="left")
        self.thumb_label = ttk.Label(row, text=f"{a.thumb} px", style="Muted.TLabel", width=7)
        self.thumb_label.pack(side="right")
        self.thumb_scale = ttk.Scale(row, from_=100, to=400, orient="horizontal", length=px(220),
                                     command=self._thumb_changed)
        self.thumb_scale.set(a.thumb)
        self.thumb_scale.pack(side="right", padx=(SPACE_M, SPACE_S))

        self.section("Mode dossier")
        self.check("Surveiller le dossier ouvert (relecture toutes les 30 s)", a.watch_var, a.toggle_folder_watch)

        self.section("Visionneuse")
        self.viewer_var = tk.BooleanVar(value=st.viewer_panel)
        self.check("Ouvrir le panneau d'informations (touche I)", self.viewer_var, self._viewer_panel)

        self.section("Diaporama")
        row = self.row()
        ttk.Label(row, text="Durée d'affichage de chaque photo", style="Panel.TLabel").pack(side="left")
        ttk.Label(row, text="s", style="Muted.TLabel").pack(side="right")
        self.interval_var = tk.StringVar(value=str(st.slideshow_interval))
        spin = ttk.Spinbox(row, from_=1, to=60, width=4, textvariable=self.interval_var, command=self._interval)
        spin.pack(side="right", padx=(0, SPACE_XS))
        spin.bind("<FocusOut>", lambda e: self._interval())
        spin.bind("<Return>", lambda e: self._interval())
        self.loop_var = tk.BooleanVar(value=st.slideshow_loop)
        self.check("Recommencer au début après la dernière photo", self.loop_var,
                   lambda: self._set("slideshow_loop", self.loop_var.get()))
        self.info_var = tk.BooleanVar(value=st.slideshow_info)
        self.check("Afficher le nom et la date des photos", self.info_var,
                   lambda: self._set("slideshow_info", self.info_var.get()))
        row = self.row()
        ttk.Label(row, text="Ordre", style="Panel.TLabel").pack(side="left")
        self.order_var = tk.StringVar(value="random" if st.slideshow_order == "random" else "chrono")
        for value, label in (("random", "aléatoire"), ("chrono", "chronologique")):
            ttk.Radiobutton(row, text=label, value=value, variable=self.order_var,
                            command=lambda: self._set("slideshow_order", self.order_var.get())).pack(
                side="right", padx=(SPACE_M, 0))

        self.section("Carte")
        self.tiles_var = tk.BooleanVar(value=st.map_tiles)
        self.check("Fond de carte OpenStreetMap (tuiles téléchargées puis gardées en cache)", self.tiles_var,
                   lambda: self._map("tiles"))
        self.muted_var = tk.BooleanVar(value=st.map_tiles_muted)
        self.check("Fond de carte atténué (les tracés ressortent mieux)", self.muted_var, lambda: self._map("muted"))
        ttk.Label(body, text="Sans fond de carte, iphotor ne se connecte jamais à Internet.", style="Small.TLabel",
                  wraplength=px(560), justify="left").pack(anchor="w", padx=(px(26), 0))
        # V4 : netteté des tuiles sur écran haute densité, gestion du cache des tuiles
        self.sharp_var = tk.BooleanVar(value=st.map_tiles_sharp)
        hidpi = UI_SCALE >= 1.5
        cb = ttk.Checkbutton(body, text="Tuiles nettes sur écran haute densité (texte des cartes plus petit)",
                             variable=self.sharp_var, command=self._map_sharp)
        cb.pack(anchor="w", pady=px(3))
        if not hidpi:
            cb.state(["disabled"])
        ttk.Label(body, text=("Assemble les tuiles du zoom suivant au lieu d'agrandir les tuiles : image nette, "
                              "quatre fois plus de tuiles téléchargées pour une même zone."
                              if hidpi else "Sans effet sur cet écran (échelle d'affichage inférieure à 150 %)."),
                  style="Small.TLabel", wraplength=px(560), justify="left").pack(anchor="w", padx=(px(26), 0))
        row = self.row()
        self.tiles_info = ttk.Label(row, text="Cache des tuiles : calcul…", style="Muted.TLabel")
        self.tiles_info.pack(side="left")
        ttk.Button(row, text="Vider le cache des tuiles…", command=self._clear_tiles).pack(side="right")
        ttk.Label(body, text="Les tuiles ne sont jamais effacées automatiquement : les zones déjà vues restent "
                             "consultables hors ligne. Vider le cache les fera télécharger de nouveau.",
                  style="Small.TLabel", wraplength=px(560), justify="left").pack(anchor="w")
        self._tiles_usage()

        self.section("Cache")
        self.check("Conserver les vignettes de toute la bibliothèque (consultation hors ligne)", a.offline_var,
                   a.toggle_offline_thumbs)
        row = self.row()
        ttk.Button(row, text="Informations sur le cache…", image=a.icons.get("info", 16), compound="left",
                   command=a.show_cache_info).pack(side="left")
        win.focus_force()

    # -- construction ------------------------------------------------------------------
    def section(self, title: str) -> None:
        ttk.Label(self.body, text=title.upper(), style="Section.TLabel").pack(anchor="w", pady=(SPACE_L, SPACE_XS))

    def row(self):
        r = ttk.Frame(self.body, style="Panel.TFrame")
        r.pack(fill="x", pady=px(3))
        return r

    def check(self, text: str, var, command) -> None:
        ttk.Checkbutton(self.body, text=text, variable=var, command=command).pack(anchor="w", pady=px(3))

    # -- réglages sans commande dans les menus --------------------------------------------
    def _set(self, name: str, value) -> None:
        setattr(self.app.settings, name, value)
        self.app.settings.save()

    def _home_startup(self) -> None:
        on = bool(self.home_var.get())
        self._set("home_startup", on)
        if self.app.home is not None:
            self.app.home.startup_var.set(on)

    def _viewer_panel(self) -> None:
        on = bool(self.viewer_var.get())
        self._set("viewer_panel", on)
        v = self.app.viewer
        if v is not None and v.win.winfo_exists():
            v.toggle_panel(on, save=False)

    def _interval(self) -> None:
        try:
            n = max(1, min(60, int(float(self.interval_var.get()))))
        except ValueError:
            n = self.app.settings.slideshow_interval
        self.interval_var.set(str(n))
        self._set("slideshow_interval", n)

    def _thumb_changed(self, value) -> None:
        v = int(float(value))
        self.thumb_label.config(text=f"{v} px")
        self.app.thumb_scale.set(v)           # curseur de la barre d'état : même réglage
        self.app._on_thumb_scale(v)

    def _map(self, which: str) -> None:
        """Fond de carte : appliqué aussi à la carte ouverte."""
        geo = getattr(self.app, "_map_win", None)
        open_ = geo is not None and geo.win.winfo_exists()
        if which == "tiles":
            if open_:
                geo.tiles_var.set(self.tiles_var.get())
                geo._toggle_tiles()
            else:
                self._set("map_tiles", bool(self.tiles_var.get()))
        else:
            if open_:
                geo.muted_var.set(self.muted_var.get())
                geo._toggle_muted()
            else:
                self._set("map_tiles_muted", bool(self.muted_var.get()))

    TILES_DIR = os.path.join(CACHE_DIR, "tuiles")

    def _tiles_usage(self) -> None:
        def done(res, error):
            if self.win.winfo_exists():
                n, size = res if error is None else (0, 0)
                self.tiles_info.config(text=f"Cache des tuiles : {format_count(n)} tuiles, {format_size(size)}")
        self.app._run_background(lambda: tilelib.cache_usage(self.TILES_DIR), done)

    def _clear_tiles(self) -> None:
        if not messagebox.askyesno("Cache des tuiles",
                                   "Vider le cache des tuiles de carte ?\n\nLes zones déjà vues ne seront plus "
                                   "consultables hors ligne avant d'avoir été téléchargées de nouveau. Aucune photo "
                                   "n'est concernée.", parent=self.win):
            return
        d = self.TILES_DIR
        if os.path.basename(d) != "tuiles" or not storage.is_inside(d, CACHE_DIR):
            return                               # garde-fou : seulement le dossier des tuiles d'iphotor
        geo = getattr(self.app, "_map_win", None)
        if geo is not None and geo.win.winfo_exists():
            geo._tile_imgs.clear()
        self.app._run_background(lambda: tilelib.clear_cache(d), lambda _r, _e: self._tiles_usage())

    def _map_sharp(self) -> None:
        self._set("map_tiles_sharp", bool(self.sharp_var.get()))
        geo = getattr(self.app, "_map_win", None)
        if geo is not None and geo.win.winfo_exists():
            geo.set_sharp(bool(self.sharp_var.get()))

    def close(self) -> None:
        self.win.destroy()


class MainWindow:
    """Fenêtre principale : arborescence, grille de vignettes, recherche."""

    def __init__(self, root: "tk.Tk", library: LibraryManager, cache: CacheManager,
                 settings: Optional[Settings] = None, force_reindex: bool = False, show_home: bool = False):
        self.root = root
        self.library = library
        self.cache = cache
        self.settings = settings or Settings()
        self.con: Optional[sqlite3.Connection] = None
        self.albums: Optional[AlbumManager] = None
        self.photos: Optional[PhotoManager] = None
        self.loader = ThumbnailLoader(library, cache)
        self.viewer: Optional[PhotoViewer] = None

        self.view = View("empty")
        self.total = 0
        self.page_no = 0
        self.page_photos: list[Photo] = []
        self.generation = 0
        self.tile_images: dict[int, object] = {}
        self._hot: dict = {}                   # zones cliquables des vignettes (case, favori, carte)
        self._cap_hide: frozenset = frozenset()  # lignes de légende identiques partout (masquées)
        self._gps_cache = None                 # (base, mtime, clés géolocalisées)
        self._pos_job = None
        self.view_ids: Optional[list[int]] = None
        self.hover_index: Optional[int] = None
        self._layout_job = None
        self._building = False
        self._build_queue: "queue.Queue[tuple]" = queue.Queue()
        self.current_album_id: Optional[int] = None
        self._last_grid_msg: tuple[str, str] = ("", "")
        self.current_index: Optional[int] = None   # photo affichée dans la visionneuse (index absolu)

        # Mode « Explorer un dossier »
        self.mode = MODE_LIBRARY
        self._mode_states: dict[str, dict] = {}
        self.folder = FolderBrowser()
        self._scanner: Optional[FolderScanner] = None
        self._scan_queue: "queue.Queue[tuple]" = queue.Queue()
        self._scan_polling = False

        # Favoris et tags (hors bibliothèque)
        self.annotations = Annotations()
        self._annot_sel = None          # "fav", ("tag", nom) ou None
        self._tag_names: list[str] = []
        self._tree_silent = False
        self._disk_dirs: dict = {}       # dossiers du disque : morceaux du chemin -> photos
        self._disk_nodes: dict = {}      # entrée de l'arborescence -> morceaux du chemin

        # iphotor 2
        self.selection: dict[str, Photo] = {}
        self._sel_anchor: Optional[int] = None
        self.adv_criteria: Optional[dict] = None
        self._adv_views: dict = {}
        self._adv_dialog = None
        self.collections = vcoll.Collections(protected=self._protected_roots)
        self.projets = projetslib.Projets(protected=self._protected_roots)      # V4 : carnets de voyages
        self.coll_browser: Optional[CollectionBrowser] = None
        self.hist_browser: Optional[HistoryBrowser] = None
        self._history: Optional[dict] = None      # historique chargé (une fois par session)
        self._hist_parts = None                   # (bibliothèque, cache, chargeur) de l'historique
        self._fhistory: Optional[dict] = None     # historique des dossiers (2.17)
        self._fhist_parts = None
        self._coll_parts = None                   # ceux des albums virtuels, mis de côté
        self.current_valbum: Optional[int] = None
        self._timeline = None
        self._timeline_key = None
        self._tl_unknown: list[int] = []
        self._tl_stack: list = []
        self.periods: list = []
        self._stats_cache: dict = {}
        self._disk_ok: Optional[bool] = None
        self._watch_count = 0
        self._watch_busy = False
        self._folder_sig: Optional[dict] = None
        self._missing_count: Optional[int] = None
        self._missing_ids: Optional[list] = None
        self._tag_popup = None
        self.home: Optional[HomePage] = None        # 2.5 : page d'accueil, créée au premier affichage
        self.home_visible = False
        self.set_thumb_size(self.settings.thumb_size, reload=False)
        self._tile_tip = None
        self._tip_job = None

        self._setup_style()
        self.set_thumb_size(self.settings.thumb_size, reload=False)   # légende à la taille réelle du texte
        self._build_ui()
        self._update_title()
        if show_home:
            self.show_home()
        self.root.after(30, self._poll_thumbnails)
        self.root.after(100, lambda: self.start(force_reindex))
        self.root.after(5000, self._watch_tick)

    # -- style ---------------------------------------------------------------
    def _setup_style(self) -> None:
        root = self.root
        COLORS.clear()
        COLORS.update(PALETTES.get(self.settings.theme, PALETTES["light"]))
        root.configure(bg=COLORS["bg"])
        self.fonts = setup_fonts(root)
        # 2.8 : taille de repli (si la fenêtre est restaurée), puis fenêtre maximisée au démarrage
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{int(sw * 0.9)}x{int(sh * 0.88)}+{int(sw * 0.05)}+{int(sh * 0.04)}")
        root.minsize(min(px(900), int(sw * 0.9)), min(px(560), int(sh * 0.88)))
        maximize_window(root)
        f = self.fonts
        self.font = f["base"]
        self.font_small = f["small"]
        self.font_bold = f["bold"]
        self.font_title = f["title"]
        self.font_big = f["big"]
        self.font_badge = f["badge"]
        self.icons = Icons(root)
        self.theme = Theme(root, f)
        self.theme.apply()
        self._custom_images: dict[str, tuple[object, Callable]] = {}
        try:
            root.iconphoto(True, ImageTk.PhotoImage(draw_logo(64, PALETTES["light"]["accent_fill"]), master=root))
        except tk.TclError:
            pass

    # -- taille des vignettes -----------------------------------------------------------
    def _caption_height(self, hide: frozenset = frozenset()) -> int:
        """Hauteur de la légende sous la vignette (2.9.1) : titre, date, fichier, d'après la taille réelle
        du texte (le bureau peut l'agrandir) ; 56 pixels tant que les polices ne sont pas créées. Les lignes
        identiques sur toute la vue (2.15) ne sont pas répétées : la carte est plus basse."""
        if not hasattr(self, "font_small"):
            return 56
        h = px(8) + px(2) + px(12) + self.font_small.metrics("linespace")
        if "label" not in hide:
            h += self.font.metrics("linespace")
        if "date" not in hide:
            h += self.font_small.metrics("linespace")
        return h

    def _caption_mode(self) -> frozenset:
        """Lignes de légende identiques sur toutes les vignettes chargées (titre, jour)."""
        photos = [p for p in self.page_photos if p is not None]
        if self.view.kind == "timeline" or len(photos) < 6:
            return frozenset()
        hide = set()
        first = photos[0]
        if first.label and all(p.label == first.label for p in photos):
            hide.add("label")
        d0 = format_date(first.date, with_time=False) if first.date is not None else None
        if d0 and all(p.date is not None and format_date(p.date, with_time=False) == d0 for p in photos):
            hide.add("date")
        return frozenset(hide)

    def _update_common_label(self) -> None:
        parts = []
        if self.page_photos and self.view.kind != "timeline":
            p = next((ph for ph in self.page_photos if ph is not None), None)
            if p is not None:
                if "label" in self._cap_hide:
                    parts.append(f"« {p.label} »")
                if "date" in self._cap_hide:
                    parts.append(format_date(p.date, with_time=False))
        if parts:
            self.common_label.config(text="Toutes les photos : " + " · ".join(parts)
                                     + " (non répété sous les vignettes)")
            if not self.common_label.winfo_ismapped():
                self.common_label.pack(anchor="w", pady=(2, 0))
        else:
            self.common_label.pack_forget()

    def set_thumb_size(self, size: int, reload: bool = True) -> None:
        size = max(100, min(400, int(size)))
        self.thumb = size
        self.tile_w = size + 24
        self.tile_h = size + 12 + self._caption_height()
        ThumbnailLoader.size = size
        if reload:
            self.settings.thumb_size = size
            self.settings.save()
            self._layout_job = None
            if self.page_photos:
                self.loader.cancel_pending()
                self.generation += 1
                self.tile_images.clear()
                self._requested = set()
                self._layout()
                if self._continuous():
                    return
                gen = self.generation
                for i, p in enumerate(self.page_photos):
                    if p is not None:
                        self.loader.request(gen, i, p)

    def _on_thumb_scale(self, value) -> None:
        v = int(float(value))
        self.thumb_label.config(text=f"{v} px")
        if self._thumb_job:
            self.root.after_cancel(self._thumb_job)
        self._thumb_job = self.root.after(250, lambda: self.set_thumb_size(v))

    # -- images composées (vignettes, badges, surimpressions) ----------------------------
    def _custom(self, key: str, build: Callable):
        """Image mise en cache ; build() est rappelée lors d'un changement de thème."""
        entry = self._custom_images.get(key)
        if entry is None:
            entry = (ImageTk.PhotoImage(build(), master=self.root), build)
            self._custom_images[key] = entry
        return entry[0]

    def card_image(self, state: str):
        """Fond d'une vignette (carte arrondie avec ombre douce) : normal, hover, current."""
        def build():
            c = COLORS
            dark = self.settings.theme == "dark"
            base = state.replace("sel_", "")
            border = {"normal": None, "hover": c["card_hover_border"], "current": c["accent"]}[base]   # V3 : sans cadre
            selected = state.startswith("sel_")
            fill = c["accent_soft"] if selected else c["card"]
            if selected:
                border = c["accent"]
            shadow = None if dark else (c["shadow"], 26 if base == "normal" else 46, 3 if base == "normal" else 5)
            return rounded_image(self.tile_w, self.tile_h, 10, fill, border, 2 if (base == "current" or selected) else 1,
                                 bg=c["bg"], shadow=shadow, inset=5)
        return self._custom(f"card:{state}:{self.thumb}:{self.tile_h}", build)

    def well_image(self):
        return self._custom(f"well:{self.thumb}", lambda: rounded_image(self.thumb, self.thumb, 7, COLORS["well"], None,
                                                          bg=COLORS["card"]))

    def pill_image(self, w: int, h: int = 20, color: Optional[str] = None, alpha: int = 170):
        w = max(h, int(w))
        color = color or COLORS["overlay"]
        return self._custom(f"pill:{w}:{h}:{color}:{alpha}",
                            lambda: rounded_image(w, h, h / 2, color, None, fill_alpha=alpha))

    @staticmethod
    def badge_size() -> int:
        """V3 : diamètre des pastilles rondes (sélection, favori), à l'échelle de l'écran, de la hauteur des
        pastilles de texte."""
        return px(22)

    def badge_image(self, icon: str, role: str):
        """Pastille ronde blanche avec icône (favori sur les vignettes)."""
        d, k = self.badge_size(), px(12)              # V3 (A7) : à l'échelle de l'écran
        def build():
            img = rounded_image(d, d, d / 2, "#FFFFFF", None, fill_alpha=235,
                                shadow=("#000000", 60, 1.5), inset=px(2))
            ic = draw_icon(icon, k, COLORS[role])
            img.alpha_composite(ic, ((d - k) // 2, (d - k) // 2))
            return img
        return self._custom(f"badge:{icon}:{role}:{d}", build)

    def badge_check(self):
        """Pastille bleue cochée (photo sélectionnée)."""
        d, k = self.badge_size(), px(12)              # V3 (A7)
        def build():
            img = rounded_image(d, d, d / 2, COLORS["accent_fill"], "#FFFFFF", 2, shadow=("#000000", 60, 1.5),
                                inset=px(2))
            img.alpha_composite(draw_icon("check", k, "#FFFFFF"), ((d - k) // 2, (d - k) // 2))
            return img
        return self._custom(f"badge:check:{d}", build)

    def badge_uncheck(self):
        """Case ronde vide (survol) : cliquer sélectionne la photo."""
        d = self.badge_size()              # V3 (A7)
        def build():
            return rounded_image(d, d, d / 2, COLORS["overlay"], "#FFFFFF", 2, fill_alpha=80,
                                 shadow=("#000000", 50, 1.5), inset=px(2))
        return self._custom(f"badge:uncheck:{d}", build)

    def play_overlay(self):
        """Grand bouton « lire » posé sur l'aperçu d'une vidéo dans la visionneuse (2.8)."""
        size = px(88)
        def build():
            img = rounded_image(size, size, size // 2, COLORS["overlay"], None, fill_alpha=150)
            s = int(size * 0.46)
            img.alpha_composite(draw_icon("play", s, "#FFFFFF"), ((size - s) // 2 + size // 20, (size - s) // 2))
            return img
        return self._custom(f"overlay:play:{size}", build)

    def overlay_button(self, icon: str):
        d, k = px(44), px(22)              # V3 (A7)
        def build():
            img = rounded_image(d, d, d / 2, COLORS["overlay"], None, fill_alpha=120)
            img.alpha_composite(draw_icon(icon, k, "#FFFFFF"), ((d - k) // 2, (d - k) // 2))
            return img
        return self._custom(f"overlay:{icon}:{d}", build)

    _round_masks: dict = {}

    @classmethod
    def _round_mask(cls, size: tuple[int, int], r: int = 6):
        mask = cls._round_masks.get(size)
        if mask is None:
            ss = 3
            big = Image.new("L", (size[0] * ss, size[1] * ss), 0)
            ImageDraw.Draw(big).rounded_rectangle([0, 0, size[0] * ss - 1, size[1] * ss - 1], r * ss, fill=255)
            mask = big.resize(size, Image.LANCZOS)
            if len(cls._round_masks) > 400:
                cls._round_masks.clear()
            cls._round_masks[size] = mask
        return mask

    def rounded_thumbnail(self, img):
        """Coins arrondis anticrénelés pour une vignette (copie, l'image chargée n'est pas modifiée)."""
        try:
            out = img.convert("RGBA")
            out.putalpha(self._round_mask(out.size))
            return out
        except Exception:
            return img

    # -- thème clair / sombre -------------------------------------------------------------
    def set_theme(self, name: str) -> None:
        if name not in PALETTES:
            return
        old = dict(COLORS)
        self.settings.theme = name
        self.settings.save()
        if self.theme_var.get() != (name == "dark"):
            self.theme_var.set(name == "dark")
        COLORS.clear()
        COLORS.update(PALETTES[name])
        remap = {old[k]: COLORS[k] for k in old}
        self.theme.apply()
        self.icons.refresh()
        for img, build in self._custom_images.values():
            img.paste(build())
        self._apply_tk_colors(self.root)
        self.btn_theme.configure(image=self.icons.get("sun" if name == "dark" else "moon", 18, "secondary"))
        self._last_grid_msg = (self._last_grid_msg[0], remap.get(self._last_grid_msg[1], self._last_grid_msg[1]))
        for st in self._mode_states.values():
            if "grid_msg" in st:
                st["grid_msg"] = (st["grid_msg"][0], remap.get(st["grid_msg"][1], st["grid_msg"][1]))
        self._configure_tree_tags()
        if self.page_photos:
            self._layout()
        else:
            self._show_grid_message(*self._last_grid_msg)
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.apply_theme()
        if self.home is not None:
            self.home.apply_theme()
        self._set_status("Thème sombre activé." if name == "dark" else "Thème clair activé.")

    def toggle_theme(self) -> None:
        self.set_theme("light" if self.settings.theme == "dark" else "dark")

    def _apply_tk_colors(self, widget) -> None:
        """Recolore les widgets Tk classiques (les widgets ttk suivent leur style)."""
        for child in widget.winfo_children():
            self._apply_tk_colors(child)
        w = widget
        try:
            if isinstance(w, tk.Canvas):
                w.configure(bg=COLORS["viewer_bg"] if getattr(w, "_viewer", False) else COLORS["bg"])
            elif isinstance(w, tk.PanedWindow):
                w.configure(bg=COLORS["bg"])
            elif isinstance(w, tk.Menu):
                w.configure(bg=COLORS["panel"], fg=COLORS["text"], activebackground=COLORS["accent_soft"],
                            activeforeground=COLORS["accent_soft_text"], disabledforeground=COLORS["faint"],
                            selectcolor=COLORS["accent"])
            elif isinstance(w, tk.Tk):
                w.configure(bg=COLORS["bg"])
            elif isinstance(w, tk.Toplevel):
                w.configure(bg=COLORS["panel"])
            elif isinstance(w, tk.Frame):
                w.configure(bg=COLORS["panel"] if getattr(w, "_panel", False) else COLORS["separator"])
            elif isinstance(w, tk.Label) and getattr(w, "_panel", False):
                w.configure(bg=COLORS["panel"])
        except tk.TclError:
            pass

    def _configure_tree_tags(self) -> None:
        for t in (self.tree, self.ftree, getattr(self, "ctree", self.tree)):
            t.tag_configure("section", font=self.fonts["base"], foreground=COLORS["text"])   # V3 : groupes
            t.tag_configure("empty", foreground=COLORS["faint"])
            t.tag_configure("folder", foreground=COLORS["text"])
            t.tag_configure("error", foreground=COLORS["missing"])
            t.tag_configure("hover", background=COLORS["row_hover"])
            t.tag_configure("group", font=self.fonts["caption"], foreground=COLORS["muted"])   # V3
            t.tag_configure("launch", foreground=COLORS["secondary"])

    def _tree_hover(self, tree, event) -> None:
        iid = tree.identify_row(event.y)
        old = getattr(tree, "_hover_iid", "")
        if iid == old:
            return
        if old and tree.exists(old):
            tree.item(old, tags=tuple(t for t in tree.item(old, "tags") if t != "hover"))
        tree._hover_iid = iid
        if iid and iid not in tree.selection() and not iid.startswith("grp:"):
            tree.item(iid, tags=tuple(tree.item(iid, "tags")) + ("hover",))

    def _tree_unhover(self, tree) -> None:
        old = getattr(tree, "_hover_iid", "")
        if old and tree.exists(old):
            tree.item(old, tags=tuple(t for t in tree.item(old, "tags") if t != "hover"))
        tree._hover_iid = ""

    # -- construction de l'interface ---------------------------------------
    def _build_ui(self) -> None:
        root = self.root
        ic = self.icons
        menubar = tk.Menu(root)
        m_file = tk.Menu(menubar, tearoff=False)
        m_file.add_command(label="Ouvrir une bibliothèque…", command=self.open_library_dialog,
                           accelerator="Ctrl+O")
        self.m_recent = tk.Menu(m_file, tearoff=False)
        m_file.add_cascade(label="Bibliothèques récentes", menu=self.m_recent)
        self._rebuild_recent_menu()
        m_file.add_command(label="Ouvrir un dossier…", command=self.open_folder_dialog,
                           accelerator="Ctrl+Maj+O")
        m_file.add_command(label="Historique des bibliothèques", command=lambda: self.open_history(),
                           accelerator="Ctrl+H")
        m_file.add_command(label="Historique des dossiers", command=lambda: self.open_history(kind="dir"),
                           accelerator="Ctrl+Maj+H")
        self.m_recent_folders = tk.Menu(m_file, tearoff=False)
        m_file.add_cascade(label="Dossiers récents", menu=self.m_recent_folders)
        self.m_fav_folders = tk.Menu(m_file, tearoff=False)
        m_file.add_cascade(label="Dossiers favoris", menu=self.m_fav_folders)
        self._rebuild_folder_menus()
        m_file.add_separator()
        m_file.add_command(label="Copier l'élément sélectionné vers un dossier…",
                           command=self.copy_selected_tree_item, accelerator="Ctrl+Maj+S")
        m_file.add_separator()
        m_file.add_command(label="Recharger", command=self.reload_current, accelerator="F5")
        m_file.add_command(label="Reconstruire l'index de la bibliothèque", command=self.rebuild_index)
        m_file.add_separator()
        self.offline_var = tk.BooleanVar(value=self.settings.offline_thumbs)
        m_file.add_checkbutton(label="Conserver les vignettes de toute la bibliothèque (hors ligne)",
                               variable=self.offline_var, command=self.toggle_offline_thumbs)
        m_file.add_command(label="Vider le cache des miniatures", command=self.clear_thumb_cache)
        m_file.add_command(label="Informations sur le cache", command=self.show_cache_info)
        m_file.add_command(label="Nettoyer les caches obsolètes…", command=self.clean_obsolete_caches)
        m_file.add_separator()
        m_file.add_command(label="Quitter", command=self.quit, accelerator="Ctrl+Q")
        menubar.add_cascade(label="Fichier", menu=m_file)
        m_edit = tk.Menu(menubar, tearoff=False)
        m_edit.add_command(label="Sélectionner la page", command=self.select_page, accelerator="Ctrl+A")
        m_edit.add_command(label="Sélectionner toute la vue", command=self.select_view)
        m_edit.add_command(label="Inverser la sélection de la page", command=self.invert_page_selection)
        m_edit.add_command(label="Tout désélectionner", command=self.clear_selection, accelerator="Échap")
        m_edit.add_separator()
        m_edit.add_command(label="Ajouter la sélection à un album virtuel…", command=self.add_to_virtual_album)
        m_edit.add_command(label="Propriétés de la sélection", command=self.batch_properties)
        m_edit.add_separator()
        m_edit.add_command(label="Réglages…", command=self.open_settings, accelerator="Ctrl+,")    # V3
        menubar.add_cascade(label="Édition", menu=m_edit)
        m_view = tk.Menu(menubar, tearoff=False)
        self.home_var = tk.BooleanVar(value=False)
        m_view.add_checkbutton(label="Accueil", variable=self.home_var, command=self._on_home_button)
        m_view.add_separator()
        self.theme_var = tk.BooleanVar(value=self.settings.theme == "dark")
        m_view.add_checkbutton(label="Thème sombre", variable=self.theme_var,
                               command=lambda: self.set_theme("dark" if self.theme_var.get() else "light"))
        self.toolbar_var = tk.BooleanVar(value=self.settings.toolbar)
        m_view.add_checkbutton(label="Barre d'outils", variable=self.toolbar_var, command=self.toggle_toolbar)
        self.legend_var = tk.BooleanVar(value=self.settings.tile_legend)
        m_view.add_checkbutton(label="Légende des pastilles des vignettes", variable=self.legend_var,
                               command=lambda: self.show_tile_legend(self.legend_var.get()))
        self.sidebar_var = tk.BooleanVar(value=self.settings.sidebar_collapsed)          # V3
        m_view.add_checkbutton(label="Panneau latéral réduit", variable=self.sidebar_var, accelerator="F9",
                               command=lambda: self.toggle_sidebar(self.sidebar_var.get()))
        self.sections_var = tk.BooleanVar(value=self.settings.grid_sections)            # V3
        m_view.add_checkbutton(label="En-têtes de mois dans la grille", variable=self.sections_var,
                               command=self.toggle_grid_sections)
        m_view.add_separator()
        m_view.add_command(label="Chronologie", command=lambda: self._select_tree_entry("timeline"))
        self.continuous_var = tk.BooleanVar(value=self.settings.continuous)
        m_view.add_checkbutton(label="Défilement continu (sans pagination)", variable=self.continuous_var,
                               command=self.toggle_continuous)
        self.watch_var = tk.BooleanVar(value=self.settings.folder_watch)
        m_view.add_checkbutton(label="Surveiller le dossier ouvert (toutes les 30 s)", variable=self.watch_var,
                               command=self.toggle_folder_watch)
        menubar.add_cascade(label="Affichage", menu=m_view)
        m_tools = tk.Menu(menubar, tearoff=False)
        m_tools.add_command(label="Recherche avancée…", command=self.open_advanced_search, accelerator="Ctrl+Maj+F")
        m_tools.add_command(label="Carte des photos géolocalisées", command=self.open_map)
        m_tools.add_command(label="Vue affichée sur la carte", command=self.map_of_view)
        m_tools.add_command(label="Itinéraire de la vue affichée", command=lambda: self.map_of_view(route=True))
        m_tools.add_command(label="Statistiques", command=self.open_stats)
        m_tools.add_command(label="Explorateur EXIF", command=self.open_exif_explorer)
        m_tools.add_command(label="Carnets de voyages…", command=self.open_voyages)
        m_tools.add_command(label="Nuages de mots-clés et de commentaires…", command=self.open_clouds,
                            accelerator="Ctrl+K")
        m_tools.add_separator()
        m_tools.add_command(label="Rechercher les doublons…", command=self.find_duplicates)
        m_tools.add_command(label="Derniers résultats de doublons", command=self.open_last_duplicates)
        m_tools.add_command(label="Comparer les deux photos sélectionnées", command=self.compare_selection)
        m_tools.add_separator()
        m_tools.add_command(label="Diaporama", command=self.start_slideshow)
        m_tools.add_command(label="Exporter les métadonnées (CSV, JSON)…", command=lambda: ExportDialog(self, self.root))
        m_tools.add_command(label="Nouvel album virtuel…", command=self.new_valbum)
        m_tools.add_separator()
        m_tools.add_command(label="Analyser les métadonnées (EXIF, GPS)…", command=self.analyze_metadata)
        m_tools.add_command(label="Importer mots-clés, personnes et lieux Apple…", command=self.import_apple_terms)
        menubar.add_cascade(label="Outils", menu=m_tools)
        m_help = tk.Menu(menubar, tearoff=False)
        m_help.add_command(label="Accueil d'iphotor", command=self.show_home)
        m_help.add_separator()
        m_help.add_command(label="Raccourcis clavier", command=self.show_shortcuts)
        m_help.add_command(label="Diagnostic", command=self.show_diagnostic)
        m_help.add_command(label="À propos de la photothèque", command=self.about_library)
        m_help.add_command(label="À propos", command=self.show_about)
        menubar.add_cascade(label="Aide", menu=m_help)
        root.config(menu=menubar)
        root.bind_all("<Control-q>", lambda e: self.quit())
        root.bind_all("<Control-o>", lambda e: self.open_library_dialog())
        root.bind_all("<Control-O>", lambda e: self.open_folder_dialog())
        root.bind_all("<F5>", lambda e: self.reload_current())
        root.bind_all("<F9>", lambda e: self.toggle_sidebar())                         # V3
        root.bind_all("<Control-comma>", lambda e: self.open_settings())                # V3 : Réglages
        root.bind("<Control-S>", lambda e: self.copy_selected_tree_item())
        # Raccourcis portant sur la vignette survolée (fenêtre principale uniquement)
        for seq, action in (("<Control-c>", "copy"), ("<Control-C>", "path"), ("<Control-s>", "to"),
                            ("<KeyPress-f>", "fav"), ("<KeyPress-t>", "tags"), ("<KeyPress-i>", "exif"),
                            ("<KeyPress-n>", "note"), ("<KeyPress-b>", "basket"), ("<KeyPress-m>", "map")):
            root.bind(seq, lambda e, a=action: self._grid_shortcut(a))
        root.bind_all("<Control-f>", lambda e: self.search_entry.focus_set())
        root.bind_all("<Control-F>", lambda e: self.open_advanced_search())
        root.bind("<space>", self._quick_look)
        root.bind("<Control-h>", lambda e: self.open_history() if not self._focus_in_entry() else None)
        root.bind("<Control-H>", lambda e: self.open_history(kind="dir") if not self._focus_in_entry() else None)
        root.bind("<Control-a>", lambda e: self.select_page())
        root.bind("<Escape>", self.clear_selection)
        root.protocol("WM_DELETE_WINDOW", self.quit)

        # ---- Barre supérieure : identité, mode, ouverture, recherche --------------------
        top = ttk.Frame(root, style="Panel.TFrame", padding=(SPACE_L, SPACE_S + 2, SPACE_L, SPACE_S + 2))
        top.pack(side="top", fill="x")
        self.topbar = top
        top_left = ttk.Frame(top, style="Panel.TFrame")     # empaqueté après la partie droite (prioritaire)
        brand = ttk.Frame(top_left, style="Panel.TFrame")
        brand.pack(side="left")
        ttk.Label(brand, image=ic.get("logo", 28), style="Panel.TLabel").pack(side="left")
        self.brand_label = ttk.Label(brand, text="iphotor", style="Brand.TLabel")
        self.brand_label.pack(side="left", padx=(SPACE_S, 0))

        self.mode_var = tk.StringVar(value=MODE_LIBRARY)
        hseg = ttk.Frame(top_left, style="Segment.TFrame", padding=3)
        hseg.pack(side="left", padx=(SPACE_XL, 0))
        self.btn_home = ttk.Checkbutton(hseg, text="Accueil", variable=self.home_var, image=ic.get("home", 16),
                                        compound="left", style="Segment.Toolbutton", command=self._on_home_button)
        self.btn_home.pack(side="left")
        Tooltip(self.btn_home, "Présentation d'iphotor et accès rapide aux fonctions")
        seg = ttk.Frame(top_left, style="Segment.TFrame", padding=3)
        seg.pack(side="left", padx=(SPACE_S, 0))
        self.mode_buttons = {}
        for mode, label, short, icon in ((MODE_LIBRARY, "Bibliothèque iPhoto", "Bibliothèque", "library"),
                                         (MODE_FOLDER, "Explorer un dossier", "Dossier", "folder_open"),
                                         (MODE_COLLECTIONS, "Collections", "Collections", "album")):
            b = ttk.Radiobutton(seg, text=label, value=mode, variable=self.mode_var, image=ic.get(icon, 16),
                                compound="left", style="Segment.Toolbutton",
                                command=self._on_mode_button)
            b.pack(side="left", padx=(0 if mode == MODE_LIBRARY else 2, 0))
            b._labels = (label, short)
            self.mode_buttons[mode] = b

        # 2.15 : un seul bouton « Ouvrir ▾ » (bibliothèque, dossier, bibliothèques récentes)
        self.btn_open = ttk.Button(top_left, text="Ouvrir ▾", image=ic.get("folder_open", 16),
                                   compound="left", style="Ghost.TButton")
        self.btn_open.configure(command=lambda: self._post_open_menu(self.btn_open))
        self.btn_open.pack(side="left", padx=(SPACE_M, 0))
        Tooltip(self.btn_open, "Ouvrir une bibliothèque iPhoto ou Photos (Ctrl+O) ou un dossier d'images "
                "(Ctrl+Maj+O)")
        # V3 : source active (nom, branchée ou non) ; clic : détail de la lecture seule et de la source
        self.source_ind = ttk.Label(top_left, text="", style="Source.TLabel", compound="left",
                                    padding=(px(10), px(4)), cursor="hand2")
        self.source_ind.pack(side="left", padx=(SPACE_M, 0))
        self.source_ind.bind("<Button-1>", lambda e: self.explain_read_only())
        self.source_tip = Tooltip(self.source_ind, "")

        self.btn_theme = ttk.Button(top, image=ic.get("sun" if self.settings.theme == "dark" else "moon", 18),
                                    style="Icon.TButton", command=self.toggle_theme)
        self.btn_theme.pack(side="right", padx=(SPACE_S, 0))
        Tooltip(self.btn_theme, "Basculer entre thème clair et thème sombre")
        self.btn_settings = ttk.Button(top, image=ic.get("gear", 18), style="Icon.TButton",      # V3
                                       command=lambda: self._post_settings_menu(self.btn_settings))
        self.btn_settings.pack(side="right", padx=(SPACE_S, 0))
        Tooltip(self.btn_settings, "Réglages : thème, panneau, barre d'outils, grille, cache…")

        search = ttk.Frame(top, style="Panel.TFrame")
        search.pack(side="right")
        self.search_box = ttk.Frame(search, style="Search.TFrame", padding=(9, 2, 3, 2))
        self.search_box.pack(side="left")
        self.search_icon = ttk.Label(self.search_box, image=ic.get("search", 16, "muted"), style="SearchIcon.TLabel")
        self.search_icon.pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(self.search_box, textvariable=self.search_var, width=26, style="Search.TEntry")
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.bind("<Return>", lambda e: self.do_search())
        self.search_entry.bind("<Escape>", lambda e: (self._hide_tag_popup(), self.clear_search()))
        self.search_entry.bind("<KeyRelease>", self._on_search_key, add="+")
        self.search_entry.bind("<Down>", lambda e: self._tag_nav(1))
        self.search_entry.bind("<Up>", lambda e: self._tag_nav(-1))
        self.search_entry.bind("<FocusOut>", lambda e: self.root.after(200, self._hide_tag_popup), add="+")
        Tooltip(self.search_entry, "Texte libre, ou #tag pour afficher les photos d'un tag (autocomplétion)")
        self.scope_var = tk.StringVar(value="Toute la photothèque")
        # V3 : la portée est un menu dans le champ (« Partout ▾ » / « Album ▾ ») au lieu d'une liste à côté
        self.scope = ttk.Button(self.search_box, text="Partout ▾", style="SearchScope.TButton", takefocus=False,
                                command=self._post_scope_menu)
        self.scope.pack(side="left")
        self.scope_var.trace_add("write", lambda *_a: self.scope.configure(
            text="Album ▾" if self.scope_var.get() == "Album sélectionné" else "Partout ▾"))
        Tooltip(self.scope, "Portée de la recherche : toute la photothèque ou l'album sélectionné")
        self.btn_clear = ttk.Button(self.search_box, image=ic.get("close", 14, "muted"), style="SearchClear.TButton",
                                    command=self.clear_search, takefocus=False)
        self.btn_clear.pack(side="left")
        Tooltip(self.btn_clear, "Effacer la recherche (Échap)")
        self.search_entry.bind("<FocusIn>", lambda e: self._search_focus(True), add="+")
        self.search_entry.bind("<FocusOut>", lambda e: self._search_focus(False), add="+")
        self.search_box.bind("<Button-1>", lambda e: self.search_entry.focus_set())
        self.search_icon.bind("<Button-1>", lambda e: self.search_entry.focus_set())
        self.btn_search = ttk.Button(search, text="Rechercher", style="Accent.TButton", command=self.do_search,
                                     image=ic.get("search", 16, "on_accent"), compound="none")
        self.btn_search.pack(side="left", padx=(SPACE_S, 0))
        Tooltip(self.btn_search, "Rechercher dans les légendes, commentaires, noms de fichiers… (Ctrl+F)")
        top_left.pack(side="left", fill="x")
        self.topbar_sep = ttk.Separator(root, orient="horizontal")
        self.topbar_sep.pack(side="top", fill="x")
        self._build_toolbar(root, ic)

        # ---- Barre d'état ---------------------------------------------------------------
        status_bar = ttk.Frame(root, style="Footer.TFrame", padding=(SPACE_M, 0))
        status_bar.pack(side="bottom", fill="x")
        ttk.Separator(root, orient="horizontal").pack(side="bottom", fill="x")
        self.status_var = tk.StringVar(value="")
        ro = ttk.Label(status_bar, text="Lecture seule", image=ic.get("lock", 12, "muted"), compound="left",
                       style="StatusIcon.TLabel", padding=(SPACE_S, 4), cursor="hand2")
        ro.pack(side="right")
        ro.bind("<Button-1>", lambda e: self.explain_read_only())
        self.ro_label = ro
        self.ro_tip = Tooltip(ro, "Les bibliothèques et les dossiers consultés ne sont jamais modifiés — "
                              "cliquez pour le détail.")
        self._thumb_job = None
        self.thumb_label = ttk.Label(status_bar, text=f"{self.thumb} px", style="Status.TLabel", width=6)
        self.thumb_label.pack(side="right", padx=(0, SPACE_M))
        self.thumb_scale = ttk.Scale(status_bar, from_=100, to=400, orient="horizontal", length=120,
                                     value=self.thumb, command=self._on_thumb_scale, style="Thumb.Horizontal.TScale")
        self.thumb_scale.pack(side="right", padx=(SPACE_S, 2))
        Tooltip(self.thumb_scale, "Taille des vignettes (100 à 400 px)")
        ttk.Label(status_bar, image=ic.get("photos", 12, "muted"), style="StatusIcon.TLabel").pack(side="right")
        self.sel_label = ttk.Label(status_bar, text="", style="StatusStrong.TLabel", padding=(SPACE_M, 4))
        self.sel_label.pack(side="right")
        # V3 : panier, nombre de photos de la vue, disponibilité de la source
        self.basket_status = ttk.Label(status_bar, text="", style="Status.TLabel", padding=(SPACE_M, 4),
                                       cursor="hand2")
        self.basket_status.pack(side="right")
        self.basket_status.bind("<Button-1>", lambda e: self.open_basket())
        Tooltip(self.basket_status, "Ouvrir le panier d'export")
        self.count_status = ttk.Label(status_bar, text="", style="Status.TLabel", padding=(SPACE_M, 4))
        self.count_status.pack(side="right")
        self.source_status = ttk.Label(status_bar, text="", style="Status.TLabel", compound="left",
                                       padding=(SPACE_M, 4), cursor="hand2")
        self.source_status.pack(side="right")
        self.source_status.bind("<Button-1>", lambda e: self.explain_read_only())
        status = ttk.Label(status_bar, textvariable=self.status_var, style="Status.TLabel", anchor="w",
                           padding=(0, 5))
        status.pack(side="left", fill="x", expand=True)

        # ---- Corps : panneau latéral + contenu ---------------------------------------------
        body = tk.PanedWindow(root, orient="horizontal", sashwidth=5, bg=COLORS["bg"], bd=0,
                              sashcursor="sb_h_double_arrow", opaqueresize=True)
        body.pack(side="top", fill="both", expand=True)
        self.body_pane = body

        left_pane = ttk.Frame(body, style="Panel.TFrame")
        sep = tk.Frame(left_pane, width=1, bg=COLORS["separator"])
        sep.pack(side="right", fill="y")
        # 2.15 : fichiers introuvables en bas du panneau, avec leur nombre et les actions rapides
        self.missing_bar = ttk.Frame(left_pane, style="Panel.TFrame", padding=(SPACE_L, SPACE_S, SPACE_S, SPACE_S))
        mb_top = ttk.Frame(self.missing_bar, style="Panel.TFrame")
        mb_top.pack(fill="x")
        self.missing_icon = ttk.Label(mb_top, image=ic.get("warning", 16, "missing"), style="Panel.TLabel")
        self.missing_icon.pack(side="left")
        self.missing_text = tk.Label(mb_top, text="", bg=COLORS["panel"], fg=COLORS["missing"],
                                     font=self.fonts["bold"], cursor="hand2", anchor="w")
        self.missing_text._panel = True
        self.missing_text.pack(side="left", padx=(SPACE_XS, 0), fill="x", expand=True)
        self.missing_text.bind("<Button-1>", lambda e: self.show_missing_files())
        self.missing_badge = tk.Label(mb_top, text="", bg=COLORS["missing"], fg=COLORS["on_error"], font=self.fonts["badge"],
                                      padx=px(7), pady=0)
        self.missing_badge.pack(side="right")
        mb_act = ttk.Frame(self.missing_bar, style="Panel.TFrame")
        mb_act.pack(fill="x", pady=(SPACE_XS, 0))
        self.missing_btns = []
        for text, cmd, tip in (("Afficher", lambda: self.show_missing_files(), "Afficher ces photos dans la grille"),
                               ("Retrouver…", lambda: self.relocate_missing(),
                                "Chercher les fichiers par nom dans un autre dossier ou disque (lecture seule)"),
                               ("⋯", lambda: self._missing_menu(), "Revérifier, copier la liste…")):
            b = ttk.Button(mb_act, text=text, style="Ghost.TButton", command=cmd)
            b.pack(side="left", padx=(0, 2))
            Tooltip(b, tip)
            self.missing_btns.append(b)
        self.missing_sep = tk.Frame(left_pane, height=1, bg=COLORS["separator"])
        self._missing_check = None          # vérification en arrière-plan : (racine, thread, résultat)
        side_head = ttk.Frame(left_pane, style="Panel.TFrame")
        side_head.pack(side="top", fill="x")
        self.btn_collapse = ttk.Button(side_head, image=ic.get("sidebar", 16, "muted"), style="Icon.TButton",
                                       command=lambda: self.toggle_sidebar(True), takefocus=False)
        self.btn_collapse.pack(side="right", padx=(0, SPACE_S), pady=(SPACE_S, 0))
        Tooltip(self.btn_collapse, "Réduire le panneau à une colonne d'icônes (F9)")
        self.sidebar_caption = ttk.Label(side_head, text="PHOTOTHÈQUE", style="Section.TLabel",
                                         padding=(SPACE_L, SPACE_M, SPACE_S, SPACE_XS))
        self.sidebar_caption.pack(side="left", fill="x", expand=True)
        tree_frame = ttk.Frame(left_pane, style="Panel.TFrame")
        tree_frame.pack(fill="both", expand=True)
        self.tree_frame = tree_frame
        count_w = max(56, self.font_bold.measure("888 888") + 14)      # « 84 716 » en gras, sans coupure
        self.tree = ttk.Treeview(tree_frame, columns=("n",), show="tree", selectmode="browse",
                                 style="Sidebar.Treeview")
        self.tree.column("#0", width=px(200), stretch=True)
        self.tree.column("n", width=count_w, anchor="e", stretch=False)
        tsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tsb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<ButtonRelease-1>", self._on_tree_click)
        self.tree.bind("<<TreeviewOpen>>", lambda e: self._accordion_open(self.tree, self.tree.focus()))
        self.tree.bind("<Button-3>", lambda e: self._on_tree_menu(e, self.tree))

        self.ftree_frame = ttk.Frame(left_pane, style="Panel.TFrame")
        self.ftree = ttk.Treeview(self.ftree_frame, columns=("n",), show="tree", selectmode="browse",
                                  style="Sidebar.Treeview")
        self.ftree.column("#0", width=px(200), stretch=True)
        self.ftree.column("n", width=count_w, anchor="e", stretch=False)
        fsb = ttk.Scrollbar(self.ftree_frame, orient="vertical", command=self.ftree.yview)
        self.ftree.configure(yscrollcommand=fsb.set)
        self.ftree.pack(side="left", fill="both", expand=True)
        fsb.pack(side="right", fill="y")
        self.ftree.bind("<<TreeviewSelect>>", self._on_ftree_select)
        self.ftree.bind("<ButtonRelease-1>", self._on_tree_click)
        self.ftree.bind("<<TreeviewOpen>>", lambda e: self._accordion_open(self.ftree, self.ftree.focus()))
        self.ftree.bind("<Button-3>", lambda e: self._on_tree_menu(e, self.ftree))
        self.ctree_frame = ttk.Frame(left_pane, style="Panel.TFrame")
        self.ctree = ttk.Treeview(self.ctree_frame, columns=("n",), show="tree", selectmode="browse",
                                  style="Sidebar.Treeview")
        self.ctree.column("#0", width=px(200), stretch=True)
        self.ctree.column("n", width=count_w, anchor="e", stretch=False)
        csb = ttk.Scrollbar(self.ctree_frame, orient="vertical", command=self.ctree.yview)
        self.ctree.configure(yscrollcommand=csb.set)
        self.ctree.pack(side="left", fill="both", expand=True)
        csb.pack(side="right", fill="y")
        self.ctree.bind("<<TreeviewSelect>>", self._on_ctree_select)
        self.ctree.bind("<Button-3>", lambda e: self.valbum_menu(self.ctree.identify_row(e.y), e.x_root, e.y_root))
        for t in (self.tree, self.ftree, self.ctree):
            t.bind("<Button-1>", lambda e, tr=t: self._sidebar_press(tr, e))        # V3 : intitulés, lanceurs
            t.bind("<Motion>", lambda e, tr=t: self._tree_hover(tr, e), add="+")
            t.bind("<Leave>", lambda e, tr=t: self._tree_unhover(tr), add="+")
            t.bind("<<TreeviewSelect>>", lambda e, tr=t: self._tree_unhover(tr), add="+")
        self._configure_tree_tags()
        body.add(left_pane, minsize=px(220), width=px(320))
        self.left_pane = left_pane
        self._build_sidebar_rail(body, ic)

        content = ttk.Frame(body, style="Bg.TFrame")
        self.content_pane = content
        # En-tête du contenu : titre de la vue, options du mode dossier, pagination
        header = ttk.Frame(content, style="Header.TFrame", padding=(SPACE_XL, SPACE_L, SPACE_L, SPACE_S))
        header.pack(side="top", fill="x")
        self.header = header
        nav = ttk.Frame(header, style="Header.TFrame")
        nav.pack(side="right", anchor="n")
        self.lib_sort = ttk.Frame(header, style="Header.TFrame")
        ttk.Label(self.lib_sort, text="Trier", style="HeaderMuted.TLabel").pack(side="left", padx=(0, SPACE_S))
        self.lib_sort_var = tk.StringVar(value=dict((v, k) for k, v in self.LIB_SORTS).get(
            self.settings.library_sort or None, self.LIB_SORTS[0][0]))
        self.lib_sort_box = ttk.Combobox(self.lib_sort, textvariable=self.lib_sort_var, state="readonly", width=22,
                                         values=[k for k, _v in self.LIB_SORTS])
        self.lib_sort_box.pack(side="left")
        self.lib_sort_box.bind("<<ComboboxSelected>>", self._on_lib_sort)
        self.lib_sort.pack(side="right", anchor="n", padx=(0, SPACE_L))
        self.btn_prev = ttk.Button(nav, text="Précédent", compound="left",
                                   image=(ic.get("chev_left", 16, "text"), "disabled", ic.get("chev_left", 16, "faint")),
                                   style="TButton", command=self.prev_page)
        self.btn_prev.pack(side="left")
        Tooltip(self.btn_prev, "Page précédente (Page préc.)")
        self.page_label = ttk.Label(nav, text="", style="Header.TLabel", width=13, anchor="center", cursor="hand2")
        self.page_label.pack(side="left", padx=SPACE_XS)
        self.page_label.bind("<Button-1>", self.goto_page_dialog)
        Tooltip(self.page_label, "Aller à une page précise (Ctrl+G) ; première et dernière page : Ctrl+Début, "
                "Ctrl+Fin")
        self.btn_next = ttk.Button(nav, text="Suivant", compound="right",
                                   image=(ic.get("chev_right", 16, "text"), "disabled", ic.get("chev_right", 16, "faint")),
                                   style="TButton", command=self.next_page)
        self.btn_next.pack(side="left")
        Tooltip(self.btn_next, "Page suivante (Page suiv.)")

        # Barre de filtres du mode dossier (sous l'en-tête)
        self.folder_opts = ttk.Frame(content, style="Header.TFrame", padding=(SPACE_XL, 0, SPACE_L, SPACE_S))
        opts_inner = ttk.Frame(self.folder_opts, style="Panel.TFrame", padding=(SPACE_M, 3, 4, 3))
        opts_inner.pack(side="left")
        self.recursive_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts_inner, text="Inclure les sous-dossiers", variable=self.recursive_var,
                        command=self._on_recursive_toggle).pack(side="left")
        ttk.Label(opts_inner, text="Trier par", style="Muted.TLabel").pack(side="left", padx=(SPACE_L, SPACE_S))
        labels = [lbl for lbl, _k, _d in FOLDER_SORTS]
        self.sort_var = tk.StringVar(value=self.settings.folder_sort if self.settings.folder_sort in labels else labels[0])
        self.sort_box = ttk.Combobox(opts_inner, textvariable=self.sort_var, state="readonly",
                                     width=26, values=labels)
        self.sort_box.pack(side="left")
        self.sort_box.bind("<<ComboboxSelected>>", self._on_sort_change)
        key, desc = self._sort_choice()
        self.folder.sort_key, self.folder.sort_desc = key, desc

        self.btn_back = ttk.Button(header, text="Retour", compound="left", style="TButton",
                                   image=ic.get("chev_left", 16, "text"), command=self.timeline_back)
        Tooltip(self.btn_back, "Revenir au niveau précédent de la chronologie")
        # V4 : navigation dans la chronologie (période voisine, photos de la période affichée)
        self.tl_nav = ttk.Frame(header, style="Header.TFrame")
        self.btn_tl_prev = ttk.Button(self.tl_nav, text="‹", style="TButton", width=3,
                                      command=lambda: self.timeline_step(-1))
        self.btn_tl_prev.pack(side="left")
        self.btn_tl_next = ttk.Button(self.tl_nav, text="›", style="TButton", width=3,
                                      command=lambda: self.timeline_step(1))
        self.btn_tl_next.pack(side="left", padx=(2, 0))
        self.btn_tl_photos = ttk.Button(self.tl_nav, text="Voir les photos", style="TButton", compound="left",
                                        image=ic.get("photos", 16), command=self.timeline_photos)
        self.btn_tl_photos.pack(side="left", padx=(SPACE_S, 0))
        self.tl_prev_tip = Tooltip(self.btn_tl_prev, "")
        self.tl_next_tip = Tooltip(self.btn_tl_next, "")
        Tooltip(self.btn_tl_photos, "Afficher toutes les photos de la période dans la grille")
        left = ttk.Frame(header, style="Header.TFrame")
        left.pack(side="left", fill="x", expand=True)
        self.header_left = left
        self.title_label = ttk.Label(left, text="iphotor", style="Heading.TLabel")
        self.title_label.pack(anchor="w")
        self.title_label.bind("<Button-1>", self._on_title_click)       # 2.11 : « Lieu : … » → carte
        self.subtitle_label = ttk.Label(left, text="", style="Subheading.TLabel")
        self.subtitle_label.pack(anchor="w", pady=(2, 0))
        self.common_label = ttk.Label(left, text="", style="Subheading.TLabel")      # 2.15 : légende commune

        # Barre d'actions contextuelle (sélection multiple)
        self.selbar = ttk.Frame(content, style="Header.TFrame", padding=(SPACE_XL, 0, SPACE_L, SPACE_S))
        sb_inner = ttk.Frame(self.selbar, style="Panel.TFrame", padding=(SPACE_M, 3, 4, 3))
        sb_inner.pack(fill="x")
        ttk.Label(sb_inner, image=ic.get("check", 16, "accent"), style="Panel.TLabel").pack(side="left")
        self.selbar_count = ttk.Label(sb_inner, text="", style="Strong.TLabel")
        self.selbar_count.pack(side="left", padx=(SPACE_XS, SPACE_M))

        self._selbar_buttons: list = []

        def sbtn(text, icon, cmd, tip, role="secondary"):
            b = ttk.Button(sb_inner, text=text, image=ic.get(icon, 16, role), compound="left" if text else "image",
                           style="Ghost.TButton" if text else "Icon.TButton", command=cmd)
            b.pack(side="left", padx=(2, 0))
            Tooltip(b, tip)
            if text:
                self._selbar_buttons.append(b)
            return b
        sbtn("Favoris", "heart_fill", lambda: self.batch_favorite(True), "Ajouter la sélection aux favoris", "favorite")
        sbtn("", "heart", lambda: self.batch_favorite(False), "Retirer la sélection des favoris")
        sbtn("Tag", "tag", self.batch_add_tags, "Ajouter un ou plusieurs tags")
        sbtn("", "close", self.batch_remove_tag, "Retirer un tag de la sélection")
        sbtn("Album virtuel", "album", self.add_to_virtual_album, "Ajouter à un album virtuel (références)")
        sbtn("Panier", "folder_arrow", self.add_to_basket, "Ajouter au panier d'export (B)")
        sbtn("Copier vers…", "folder_arrow", self.batch_copy, "Copier les fichiers vers un dossier")
        sbtn("Exporter", "file", lambda: ExportDialog(self, self.root, "selection"), "Exporter les métadonnées")
        sbtn("Infos", "info", self.batch_properties, "Propriétés communes de la sélection")
        self.btn_sel_compare = sbtn("Comparer", "library", self.compare_selection, "Comparer deux photos")
        sbtn("Diaporama", "play", lambda: self.start_slideshow("selection"), "Diaporama de la sélection")
        self.btn_sel_up = ttk.Button(sb_inner, image=ic.get("chev_left", 16), style="Icon.TButton",
                                     command=lambda: self.valbum_move_selection(-1))
        Tooltip(self.btn_sel_up, "Avancer dans l'album virtuel")
        self.btn_sel_down = ttk.Button(sb_inner, image=ic.get("chev_right", 16), style="Icon.TButton",
                                       command=lambda: self.valbum_move_selection(1))
        Tooltip(self.btn_sel_down, "Reculer dans l'album virtuel")
        self.btn_sel_remove = ttk.Button(sb_inner, text="Retirer de l'album", style="Ghost.TButton",
                                         command=self.valbum_remove_selection)
        clear = ttk.Button(sb_inner, image=ic.get("close", 14, "muted"), style="Icon.TButton",
                           command=self.clear_selection)
        clear.pack(side="right")
        Tooltip(clear, "Tout désélectionner (Échap)")

        grid_frame = ttk.Frame(content, style="Bg.TFrame")
        grid_frame.pack(side="top", fill="both", expand=True)
        self.grid_frame = grid_frame
        # Légende des pastilles posées sur les vignettes (2.15.1)
        self.legend_bar = tk.Canvas(content, bg=COLORS["bg"], highlightthickness=0, height=px(30))
        self.legend_bar.bind("<Configure>", lambda e: self._draw_tile_legend())
        self.legend_bar.tag_bind("close", "<Button-1>", lambda e: self.show_tile_legend(False))
        self.legend_bar.tag_bind("close", "<Enter>", lambda e: self.legend_bar.configure(cursor="hand2"))
        self.legend_bar.tag_bind("close", "<Leave>", lambda e: self.legend_bar.configure(cursor=""))
        if self.settings.tile_legend:
            self.legend_bar.pack(side="top", fill="x", before=grid_frame, padx=(SPACE_XL, SPACE_L))
        self.canvas = tk.Canvas(grid_frame, bg=COLORS["bg"], highlightthickness=0)
        gsb = ttk.Scrollbar(grid_frame, orient="vertical", command=self.canvas.yview,
                            style="Grid.Vertical.TScrollbar")
        self._grid_sb = gsb
        self._more_job = None
        self._visible_job = None
        self._requested: set = set()
        self.canvas.configure(yscrollcommand=self._on_grid_scroll)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(SPACE_S, 0))
        gsb.pack(side="right", fill="y")
        body.add(content, minsize=420)

        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<Button-3>", self._on_canvas_menu)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        for widget in (self.canvas,):
            widget.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
            widget.bind("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))
            widget.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.canvas.configure(yscrollincrement=20)
        root.bind("<Prior>", lambda e: self.prev_page() if not self._focus_in_entry() else None)
        root.bind("<Next>", lambda e: self.next_page() if not self._focus_in_entry() else None)
        root.bind("<Control-g>", self.goto_page_dialog)
        root.bind("<Control-Home>", lambda e: self.goto_page(1) if not self._focus_in_entry() else None)
        root.bind("<Control-End>", lambda e: self.goto_page(self.page_count()) if not self._focus_in_entry() else None)
        root.bind("<Control-k>", lambda e: self.open_clouds())
        root.bind("<Configure>", self._on_root_resize, add="+")

        # Indicateur de chargement (au centre de la grille)
        self.progress = ttk.Progressbar(grid_frame, mode="indeterminate", length=260,
                                        style="Grid.Horizontal.TProgressbar")
        self._update_nav()
        if self.settings.sidebar_collapsed:
            self.toggle_sidebar(True, save=False)

    # -- V3 : panneau latéral (groupes, lanceurs, repli) -------------------------------------
    # Groupes affichés comme intitulés au même niveau que les rubriques : les iid, la hiérarchie et
    # l'accordéon sont inchangés ; « grp:… » (intitulés) et « run:… » (lanceurs) ne se sélectionnent pas.
    SIDEBAR_GROUPS = (
        ("EXPLORER", ("search", "adv", "all", "timeline", "fav")),
        ("ORGANISATION", ("sec:albums", "sec:events", "sec:tags")),
        ("EMPLACEMENTS", ("f:", "sec:folders", "missing", "err")),
        ("COLLECTIONS", ("sec:smart", "sec:saved", "run:coll")),
        ("ANALYSE", ("run:stats", "run:exif", "run:dups", "run:compare")),
        ("CARTOGRAPHIE", ("run:map", "run:route", "run:voyages")),
    )
    CTREE_GROUPS = (("HISTORIQUES", ("hist", "fhist")), ("COLLECTIONS", ("va:", "sec:valbums")))

    def _sidebar_launchers(self) -> dict:
        """Lanceurs du panneau : (libellé, icône, commande, info-bulle) ; ils appellent les fonctions existantes."""
        return {
            "run:coll": ("Albums virtuels et panier", "album", self._open_collections,
                         "Ouvrir les collections : albums virtuels, panier d'export, historiques"),
            "run:stats": ("Statistiques", "chart", self.open_stats, "Répartitions par date, appareil, format…"),
            "run:exif": ("Explorateur EXIF", "info", self.open_exif_explorer,
                         "Appareils, objectifs, focales, ouvertures, ISO, vitesses, flash : répartitions, évolution, "
                         "comparaisons"),
            "run:dups": ("Doublons", "duplicate", self.find_duplicates, "Rechercher les doublons et photos proches"),
            "run:compare": ("Comparaison", "compare", self.compare_selection,
                            "Comparer les deux photos sélectionnées"),
            "run:map": ("Carte", "pin", self.open_map, "Carte des photos géolocalisées"),
            "run:voyages": ("Carnets de voyages", "file", self.open_voyages,
                            "Voyages par journée, textes et légendes, export en page web, ODT, DOCX ou PDF"),
            "run:route": ("Itinéraire de la vue", "route", lambda: self.map_of_view(route=True),
                          "Tracer sur la carte l'itinéraire des photos affichées"),
        }

    def _open_collections(self) -> None:
        self.mode_var.set(MODE_COLLECTIONS)
        self.set_mode(MODE_COLLECTIONS)

    @staticmethod
    def _is_sidebar_special(iid: str) -> bool:
        return iid.startswith(("grp:", "run:"))

    def _regroup_sidebar(self, t) -> None:
        """Range les rubriques de premier niveau sous leurs intitulés de groupe (lignes non sélectionnables)."""
        if t is None or not t.winfo_exists():
            return
        for iid in t.get_children(""):
            if self._is_sidebar_special(iid):
                t.delete(iid)
        roots = list(t.get_children(""))
        if not roots:
            return
        if t is self.ctree:
            groups = self.CTREE_GROUPS
        else:
            groups = self.SIDEBAR_GROUPS
            launchers = self._sidebar_launchers()
            for iid, (label, icon, _cmd, _tip) in launchers.items():
                if iid == "run:coll" and self.mode not in (MODE_LIBRARY, MODE_FOLDER):
                    continue
                t.insert("", "end", iid=iid, text=" " + label, values=("",), tags=("launch",),
                         image=self.icons.get(icon, 16))
                roots.append(iid)
        buckets: dict[str, list] = {name: [] for name, _m in groups}
        other = []
        for iid in roots:
            name = next((g for g, members in groups
                         if iid in members or any(m.endswith(":") and m != "f:" and iid.startswith(m)
                                                  for m in members)), None)
            (buckets[name] if name else other).append(iid)
        pos = 0
        for name, _m in groups:
            if not buckets[name]:
                continue
            t.insert("", pos, iid=f"grp:{name}", text=name, values=("",), tags=("group",))
            pos += 1
            for iid in buckets[name]:
                t.move(iid, "", pos)
                pos += 1
        for iid in other:
            t.move(iid, "", pos)
            pos += 1

    def _sidebar_press(self, t, event):
        """Clic sur un intitulé (rien) ou un lanceur (la fonction) : la sélection du panneau ne change pas."""
        iid = t.identify_row(event.y)
        if not iid or not self._is_sidebar_special(iid):
            return None
        if iid.startswith("run:"):
            entry = self._sidebar_launchers().get(iid)
            if entry:
                self.root.after_idle(entry[2])
        return "break"

    def _skip_special_row(self, t) -> bool:
        """Sélection au clavier arrivée sur un intitulé ou un lanceur : passe à la rubrique voisine."""
        sel = t.selection()
        if not sel or not self._is_sidebar_special(sel[0]):
            if sel:
                t._last_real = sel[0]
            return False
        rows = list(t.get_children(""))
        i = rows.index(sel[0]) if sel[0] in rows else 0
        last = getattr(t, "_last_real", "")
        up = last in rows and rows.index(last) > i
        order = list(reversed(rows[:i])) if up else rows[i + 1:]
        order += rows[i + 1:] if up else list(reversed(rows[:i]))
        target = next((r for r in order if not self._is_sidebar_special(r)), None)
        if target:
            t.selection_set(target)
            t.focus(target)
            t.see(target)
        else:
            t.selection_remove(sel[0])
        return True

    def _build_sidebar_rail(self, body, ic) -> None:
        """Panneau réduit : une colonne d'icônes vers les rubriques principales et les fonctions."""
        rail = ttk.Frame(body, style="Panel.TFrame", padding=(px(6), SPACE_S))
        self.sidebar_rail = rail
        b = ttk.Button(rail, image=ic.get("sidebar", 18, "muted"), style="Icon.TButton", takefocus=False,
                       command=lambda: self.toggle_sidebar(False))
        b.pack(side="top", pady=(0, SPACE_S))
        Tooltip(b, "Déplier le panneau latéral (F9)")
        for key, icon, tip in (("all", "photos", "Toutes les photos"), ("timeline", "event", "Chronologie"),
                               ("fav", "heart", "Mes favoris"), ("sec:albums", "album", "Albums"),
                               ("sec:folders", "folder", "Dossiers"), (None, None, None),
                               ("run:stats", "chart", "Statistiques"), ("run:dups", "duplicate", "Doublons"),
                               ("run:map", "pin", "Carte"), ("run:coll", "basket", "Albums virtuels et panier")):
            if key is None:
                ttk.Separator(rail, orient="horizontal").pack(side="top", fill="x", pady=SPACE_S)
                continue
            b = ttk.Button(rail, image=ic.get(icon, 18), style="Icon.TButton", takefocus=False,
                           command=lambda k=key: self._rail_go(k))
            b.pack(side="top", pady=1)
            Tooltip(b, tip)

    def _rail_go(self, key: str) -> None:
        if key.startswith("run:"):
            self._sidebar_launchers()[key][2]()
            return
        if self.mode == MODE_FOLDER and key in ("all", "sec:folders"):
            key = "f:"
        elif key in ("sec:albums", "sec:folders", "sec:events", "sec:tags"):
            self._select_tree_entry(key)
            t = self.ftree if self.mode == MODE_FOLDER else self.tree
            if t.exists(key):
                t.item(key, open=True)
                self._accordion_open(t, key)
            self.toggle_sidebar(False)
            return
        self._select_tree_entry(key)

    def toggle_sidebar(self, collapsed: Optional[bool] = None, save: bool = True) -> None:
        """Réduit le panneau latéral à une colonne d'icônes, ou le rétablit (F9)."""
        rail_shown = str(self.sidebar_rail) in [str(w) for w in self.body_pane.panes()]
        if collapsed is None:
            collapsed = not rail_shown
        self.sidebar_var.set(collapsed)
        if save:
            self.settings.sidebar_collapsed = collapsed
            self.settings.save()
        body = self.body_pane
        if collapsed and not rail_shown:
            self._sidebar_width = max(px(220), self.left_pane.winfo_width())
            body.forget(self.left_pane)
            body.add(self.sidebar_rail, before=self.content_pane, minsize=px(48), stretch="never")
        elif not collapsed and rail_shown:
            body.forget(self.sidebar_rail)
            body.add(self.left_pane, before=self.content_pane, minsize=px(220),
                     width=getattr(self, "_sidebar_width", px(320)), stretch="never")

    LIB_SORTS = (("Ordre de la vue", None), ("Date (anciennes d'abord)", "date_asc"),
                 ("Date (récentes d'abord)", "date_desc"), ("Note (meilleures d'abord)", "rating"),
                 ("Nom de fichier", "name"))

    def _on_lib_sort(self, _e=None) -> None:
        self.lib_sort_box.selection_clear()
        order = dict(self.LIB_SORTS).get(self.lib_sort_var.get())
        self.settings.library_sort = order or ""
        self.settings.save()
        if isinstance(self.photos, PhotoManager):
            self.photos.order = order
            if self.view.kind not in ("empty", "timeline"):
                self.view_ids = None
                self.page_no = 0
                self.load_page()

    def _search_focus(self, focused: bool) -> None:
        self.search_box.configure(style="SearchFocus.TFrame" if focused else "Search.TFrame")
        self.search_icon.configure(style="SearchIconFocus.TLabel" if focused else "SearchIcon.TLabel")
        self.btn_clear.configure(style="SearchClearFocus.TButton" if focused else "SearchClear.TButton")
        self.scope.configure(style="SearchScopeFocus.TButton" if focused else "SearchScope.TButton")

    def _post_scope_menu(self) -> None:
        m = tk.Menu(self.scope, tearoff=False)
        for value in ("Toute la photothèque", "Album sélectionné"):
            m.add_radiobutton(label=value, variable=self.scope_var, value=value)
        self._popup_under(m, self.scope)

    def _post_settings_menu(self, widget) -> None:
        """V3 : réglages d'affichage et de cache réunis sous ⚙, et la fenêtre Réglages (étape 6)."""
        m = tk.Menu(widget, tearoff=False)
        m.add_command(label="Réglages…", command=self.open_settings, accelerator="Ctrl+,")
        m.add_separator()
        m.add_command(label="Affichage", state="disabled")
        m.add_checkbutton(label="Thème sombre", variable=self.theme_var,
                          command=lambda: self.set_theme("dark" if self.theme_var.get() else "light"))
        m.add_checkbutton(label="Panneau latéral réduit (F9)", variable=self.sidebar_var,
                          command=lambda: self.toggle_sidebar(self.sidebar_var.get()))
        m.add_checkbutton(label="Barre d'outils", variable=self.toolbar_var, command=self.toggle_toolbar)
        m.add_checkbutton(label="Légende des pastilles des vignettes", variable=self.legend_var,
                          command=lambda: self.show_tile_legend(self.legend_var.get()))
        m.add_separator()
        m.add_command(label="Grille", state="disabled")
        m.add_checkbutton(label="En-têtes de mois (grille triée par date)", variable=self.sections_var,
                          command=self.toggle_grid_sections)
        m.add_checkbutton(label="Défilement continu (sans pagination)", variable=self.continuous_var,
                          command=self.toggle_continuous)
        m.add_checkbutton(label="Surveiller le dossier ouvert (toutes les 30 s)", variable=self.watch_var,
                          command=self.toggle_folder_watch)
        m.add_separator()
        m.add_command(label="Cache", state="disabled")
        m.add_checkbutton(label="Conserver les vignettes de toute la bibliothèque (hors ligne)",
                          variable=self.offline_var, command=self.toggle_offline_thumbs)
        m.add_command(label="Informations sur le cache", command=self.show_cache_info)
        m.add_separator()
        m.add_command(label="Raccourcis clavier", command=self.show_shortcuts)
        m.add_command(label="Diagnostic", command=self.show_diagnostic)
        self._popup_under(m, widget)

    def open_settings(self) -> None:
        """V3 (étape 6) : fenêtre Réglages (une seule à la fois)."""
        w = getattr(self, "_settings_win", None)
        if w is not None and w.win.winfo_exists():
            w.win.deiconify()
            w.win.lift()
            w.win.focus_force()
            return
        self._settings_win = SettingsWindow(self)

    # Barre d'outils : (groupe, [(clé, libellé, icône, commande, info-bulle)])
    def _toolbar_spec(self) -> list:
        """V3 : quatre groupes (Consultation, Organisation, Analyse, Partage) ; clés inchangées depuis 2.4."""
        return [
            ("Consultation", [
                ("search", "Recherche avancée|Recherche", "search", self.open_advanced_search,
                 "Recherche multicritère : dates, appareil, tags, notes, lieux… (Ctrl+Maj+F)"),
                ("timeline", "Chronologie", "event", lambda: self._select_tree_entry("timeline"),
                 "Parcourir les photos par année, mois et jour"),
                ("map", "Carte", "pin", self.open_map, "Carte des photos géolocalisées (fond OpenStreetMap). "
                 "Astuce : touche M sur une vignette ou dans la visionneuse → ses photos proches sur la carte"),
                ("slideshow", "Diaporama", "play", self.start_slideshow,
                 "Diaporama de la sélection ou de la vue courante"),
            ]),
            ("Organisation", [
                ("valbum", "Album virtuel|Album", "album_add", self.new_valbum,
                 "Créer un album virtuel (références, sans copie)"),
                ("basket", "Panier", "basket", self.toolbar_basket,
                 "Ajouter la sélection au panier d'export, ou ouvrir le panier (B)"),
                ("apple", "Infos Apple", "person", self.import_apple_terms,
                 "Importer mots-clés, personnes et lieux de la bibliothèque Apple"),
            ]),
            ("Analyse", [
                ("stats", "Statistiques|Stats", "chart", self.open_stats, "Répartitions par date, appareil, format…"),
                ("audit", "Audit ▾|Audit", "scan", lambda: self._post_audit_menu(self.toolbar_buttons["audit"]),
                 "Doublons, comparaison, analyse des métadonnées, fichiers introuvables"),
            ]),
            ("Partage", [
                ("export", "Exporter", "export", lambda: ExportDialog(self, self.root),
                 "Exporter les métadonnées (CSV, JSON) ou une galerie HTML"),
            ]),
        ]

    def _build_toolbar(self, root, ic) -> None:
        bar = ttk.Frame(root, style="Toolbar.TFrame", padding=(SPACE_L, 3, SPACE_L, 3))
        self.toolbar = bar
        self.toolbar_sep = ttk.Separator(root, orient="horizontal")
        self.toolbar_buttons: dict[str, ttk.Button] = {}
        self._toolbar_groups: list = []          # V3 : [(séparateur ou None, [clés])] pour la disposition contextuelle
        for gi, (group, items) in enumerate(self._toolbar_spec()):
            sep = ttk.Separator(bar, orient="vertical") if gi else None
            keys = []
            for key, label, icon, cmd, tip in items:
                label, short = (label.split("|") + [label])[:2]
                b = ttk.Button(bar, text=label, image=(ic.get(icon, 20), "disabled", ic.get(icon, 20, "faint")),
                               compound="top", style="Tool.TButton", command=cmd, takefocus=False)
                Tooltip(b, f"{group} · {label} — {tip}")
                b._labels = (label, short)
                self.toolbar_buttons[key] = b
                keys.append(key)
            self._toolbar_groups.append((sep, keys))
        about = ttk.Button(bar, text="À propos", image=ic.get("info", 20), compound="top", style="Tool.TButton",
                           command=self.about_library, takefocus=False)
        about.pack(side="right")
        Tooltip(about, "À propos de la photothèque : contenu, période, appareils, format")
        about._labels = ("À propos", "À propos")
        self.toolbar_buttons["about"] = about
        self.btn_more = ttk.Button(bar, text="Plus", image=ic.get("more", 20), compound="top", style="Tool.TButton",
                                   takefocus=False, command=lambda: self._post_more_menu(self.btn_more))
        self.btn_more._labels = ("Plus", "Plus")
        self.btn_more.pack(side="right")
        Tooltip(self.btn_more, "Autres commandes : nuages de mots, itinéraire, doublons précédents, analyse…")
        self._toolbar_visible: tuple = ()
        self._pack_toolbar()
        if self.settings.toolbar:
            bar.pack(side="top", fill="x")
            self.toolbar_sep.pack(side="top", fill="x")

    def _toolbar_shown_keys(self) -> set:
        """V3 : commandes utiles dans le mode courant (les autres sont masquées, et inactives)."""
        hidden = set()
        if self.mode != MODE_LIBRARY:
            hidden.add("apple")
        if self.mode == MODE_COLLECTIONS:
            hidden |= {"timeline", "map"}
        return {k for k in self.toolbar_buttons if k not in hidden}

    def _pack_toolbar(self) -> None:
        shown = self._toolbar_shown_keys()
        order = tuple(k for _s, keys in self._toolbar_groups for k in keys if k in shown)
        if order == self._toolbar_visible:
            return
        self._toolbar_visible = order
        for sep, keys in self._toolbar_groups:
            if sep is not None:
                sep.pack_forget()
            for k in keys:
                self.toolbar_buttons[k].pack_forget()
        first = True
        for sep, keys in self._toolbar_groups:
            vis = [k for k in keys if k in shown]
            if not vis:
                continue
            if sep is not None and not first:
                sep.pack(side="left", fill="y", padx=SPACE_S, pady=3)
            first = False
            for k in vis:
                self.toolbar_buttons[k].pack(side="left", padx=(0, 1))
        self._toolbar_width = -999
        if self.root.winfo_width() > 1:
            self._layout_toolbar(self.root.winfo_width())

    def _post_more_menu(self, widget) -> None:
        lib = self.mode == MODE_LIBRARY
        coll = self.mode == MODE_COLLECTIONS
        m = tk.Menu(widget, tearoff=False)
        m.add_command(label="  Nuages de mots-clés et de commentaires…", accelerator="Ctrl+K",
                      command=self.open_clouds, image=self.icons.get("tag", 16), compound="left")
        m.add_command(label="  Vue affichée sur la carte", command=self.map_of_view,
                      image=self.icons.get("pin", 16), compound="left", state="disabled" if coll else "normal")
        m.add_command(label="  Itinéraire de la vue affichée", command=lambda: self.map_of_view(route=True),
                      image=self.icons.get("route", 16), compound="left", state="disabled" if coll else "normal")
        m.add_separator()
        m.add_command(label="  Derniers résultats de doublons", command=self.open_last_duplicates,
                      image=self.icons.get("duplicate", 16), compound="left")
        m.add_command(label="  Analyser les métadonnées (EXIF, GPS)…", command=self.analyze_metadata,
                      image=self.icons.get("scan", 16), compound="left", state="disabled" if coll else "normal")
        m.add_command(label="  Importer mots-clés, personnes et lieux Apple…", command=self.import_apple_terms,
                      image=self.icons.get("person", 16), compound="left", state="normal" if lib else "disabled")
        m.add_separator()
        m.add_command(label="  Historique des bibliothèques", accelerator="Ctrl+H", command=lambda: self.open_history(),
                      image=self.icons.get("event", 16), compound="left")
        m.add_command(label="  Historique des dossiers", accelerator="Ctrl+Maj+H",
                      command=lambda: self.open_history(kind="dir"), image=self.icons.get("folder_open", 16),
                      compound="left")
        m.add_separator()
        m.add_command(label="  Raccourcis clavier", command=self.show_shortcuts,
                      image=self.icons.get("info", 16), compound="left")
        self._popup_under(m, widget)

    def toggle_toolbar(self) -> None:
        self.settings.toolbar = bool(self.toolbar_var.get())
        self.settings.save()
        if self.home_visible:          # rétablie au retour dans l'explorateur
            return
        if self.settings.toolbar:
            self.toolbar.pack(side="top", fill="x", after=self.topbar_sep)
            self.toolbar_sep.pack(side="top", fill="x", after=self.toolbar)
            self._toolbar_width = -999
            self._layout_toolbar(self.root.winfo_width())
        else:
            self.toolbar.pack_forget()
            self.toolbar_sep.pack_forget()

    def _popup_under(self, menu: tk.Menu, widget) -> None:
        menu.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    def _post_open_menu(self, widget) -> None:
        m = tk.Menu(widget, tearoff=False)
        m.add_command(label="  Une bibliothèque iPhoto ou Photos…", accelerator="Ctrl+O",
                      command=self.open_library_dialog, image=self.icons.get("album", 16), compound="left")
        m.add_command(label="  Un dossier d'images…", accelerator="Ctrl+Maj+O", command=self.open_folder_dialog,
                      image=self.icons.get("folder_open", 16), compound="left")
        m.add_command(label="  Historique des bibliothèques", accelerator="Ctrl+H",
                      command=lambda: self.open_history(), image=self.icons.get("event", 16), compound="left")
        m.add_command(label="  Historique des dossiers", accelerator="Ctrl+Maj+H",
                      command=lambda: self.open_history(kind="dir"), image=self.icons.get("folder_open", 16),
                      compound="left")
        recent = [r for r in (self.settings.recent or []) if r]
        if recent:
            m.add_separator()
            m.add_command(label="Bibliothèques récentes", state="disabled")
            for path in recent[:8]:
                label = os.path.basename(path) or path
                mark = "✓ " if path == self.library.root and self.mode == MODE_LIBRARY else "   "
                m.add_command(label=f"{mark}{label}   —   {os.path.dirname(path)}",
                              command=lambda pth=path: self.switch_library(pth))
        self._popup_under(m, widget)

    def _post_audit_menu(self, widget) -> None:
        coll = self.mode == MODE_COLLECTIONS
        m = tk.Menu(widget, tearoff=False)
        m.add_command(label="  Doublons et photos proches…", command=self.find_duplicates,
                      image=self.icons.get("duplicate", 16), compound="left")
        m.add_command(label="  Comparer les deux photos sélectionnées", command=self.compare_selection,
                      image=self.icons.get("compare", 16), compound="left",
                      state="normal" if len(self.selection) == 2 else "disabled")
        m.add_command(label="  Analyser les métadonnées (EXIF, GPS)", command=self.analyze_metadata,
                      image=self.icons.get("scan", 16), compound="left", state="disabled" if coll else "normal")
        m.add_separator()
        lib = self.mode == MODE_LIBRARY
        m.add_command(label="  Fichiers introuvables", command=self.show_missing_files,
                      image=self.icons.get("warning", 16, "missing"), compound="left",
                      state="normal" if lib else "disabled")
        m.add_command(label="  Retrouver les fichiers introuvables…", command=self.relocate_missing,
                      image=self.icons.get("search", 16), compound="left", state="normal" if lib else "disabled")
        self._popup_under(m, widget)

    def _update_basket_count(self) -> None:
        """Nombre de photos du panier sur le bouton de la barre d'outils (sans créer le panier)."""
        b = getattr(self, "toolbar_buttons", {}).get("basket")
        if b is None:
            return
        try:
            bk = next((a for a in self.collections.albums("basket")), None)
            n = bk.count if bk is not None else 0
        except (sqlite3.Error, AttributeError):
            n = 0
        b._labels = (f"Panier · {format_count(n)}", f"Panier {format_count(n)}") if n else ("Panier", "Panier")
        if hasattr(self, "basket_status"):
            self.basket_status.configure(text=f"Panier : {format_count(n)}" if n else "")
        lvl = getattr(self, "_toolbar_level", 0)
        b.configure(text=b._labels[0] if lvl == 0 else b._labels[1])

    def toolbar_basket(self) -> None:
        if self.selection:
            self.add_to_basket()
            return
        self.open_basket()

    def _update_toolbar(self) -> None:
        """Active les boutons utiles dans le mode courant."""
        if not hasattr(self, "toolbar_buttons"):
            return
        lib = self.mode == MODE_LIBRARY
        state = {"apple": lib, "timeline": self.mode != MODE_COLLECTIONS, "map": self.mode != MODE_COLLECTIONS}
        for key, b in self.toolbar_buttons.items():
            b.state(["!disabled"] if state.get(key, True) else ["disabled"])
        self._pack_toolbar()
        self._update_basket_count()
        self._update_ro_label()
        self._update_missing_bar()

    def _layout_toolbar(self, width: int) -> None:
        """Choisit la forme la plus riche qui tient dans la largeur : icône + libellé, icône + libellé court,
        puis icônes seules (info-bulles dans tous les cas)."""
        if getattr(self, "_toolbar_busy", False) or abs(width - getattr(self, "_toolbar_width", -999)) < 8:
            return
        self._toolbar_width = width
        self._toolbar_busy = True      # update_idletasks peut relancer <Configure> : pas de réentrance
        try:
            for lvl in range(3):
                self._apply_toolbar_level(lvl)
                self.toolbar.update_idletasks()
                if self.toolbar.winfo_reqwidth() <= width:
                    break
        finally:
            self._toolbar_busy = False

    def _apply_toolbar_level(self, lvl: int) -> None:
        if lvl == getattr(self, "_toolbar_level", None):
            return
        self._toolbar_level = lvl
        for b in list(self.toolbar_buttons.values()) + [self.btn_more]:
            b.configure(text=b._labels[0] if lvl == 0 else b._labels[1],
                        compound="top" if lvl < 2 else "image",
                        style="Tool.TButton" if lvl < 2 else "ToolIcon.TButton")

    def _on_root_resize(self, event) -> None:
        """Adapte la barre supérieure à la largeur de la fenêtre (libellés réduits, puis icônes seules)."""
        if event.widget is not self.root:
            return
        w = event.width
        if hasattr(self, "toolbar_buttons"):
            self._layout_toolbar(w)
        level = 0 if w >= 1660 else (1 if w >= 1180 else 2)
        if level == getattr(self, "_compact_level", None):
            return
        self._compact_level = level
        for b in self.mode_buttons.values():
            b.configure(text=b._labels[0] if level == 0 else b._labels[1])
        self.btn_home.configure(compound="left" if level < 2 else "image")
        self.btn_open.configure(text="Ouvrir ▾" if level < 2 else "▾", compound="left")
        self.brand_label.pack_forget() if level == 2 else self.brand_label.pack(side="left", padx=(SPACE_S, 0))
        self.search_entry.configure(width={0: 28, 1: 22, 2: 10}[level]
                                    + (6 if self.mode == MODE_FOLDER else 0))
        self.scope.configure(text=("Album ▾" if self.scope_var.get() == "Album sélectionné" else "Partout ▾")
                             if level < 2 else "▾")
        self._update_source_indicator()
        self.btn_search.configure(compound="none" if level < 2 else "image",
                                  style="Accent.TButton" if level < 2 else "AccentIcon.TButton")
        for b in getattr(self, "_selbar_buttons", []):
            b.configure(compound="left" if level == 0 else "image",
                        style="Ghost.TButton" if level == 0 else "Icon.TButton")
        for b, txt in ((self.btn_prev, "Précédent"), (self.btn_next, "Suivant")):
            b.configure(text=txt if level < 2 else "", compound=("left" if b is self.btn_prev else "right")
                        if level < 2 else "image")

    # -- page d'accueil (2.5) ------------------------------------------------------------
    def show_home(self) -> None:
        """Affiche l'accueil à la place de l'explorateur (même fenêtre ; l'état de l'explorateur est conservé)."""
        if self.home is None:
            self.home = HomePage(self, self.root)
        self.home_var.set(True)
        self.mode_var.set("")          # aucun mode en surbrillance tant que l'accueil est affiché
        if self.home_visible:
            return
        self.home_visible = True
        self.body_pane.pack_forget()
        self.toolbar.pack_forget()
        self.toolbar_sep.pack_forget()
        self.home.frame.pack(side="top", fill="both", expand=True)
        # V3 : données du tableau de bord relues, et page redessinée même si la taille n'a pas changé (thème
        # modifié pendant que l'accueil était caché : aucun <Configure>, la page restait aux anciennes couleurs)
        self.home.invalidate()
        self.root.title(f"Accueil — iphotor {APP_VERSION}")

    def leave_home(self) -> None:
        """Revient à l'explorateur, dans le mode et la vue où on l'avait laissé."""
        if not self.home_visible:
            return
        self.home_visible = False
        self.home_var.set(False)
        self.mode_var.set(self.mode)
        self.home.frame.pack_forget()
        if self.settings.toolbar:
            self.toolbar.pack(side="top", fill="x", after=self.topbar_sep)
            self.toolbar_sep.pack(side="top", fill="x", after=self.toolbar)
            self._toolbar_width = -999
            self._layout_toolbar(self.root.winfo_width())
        self.body_pane.pack(side="top", fill="both", expand=True)
        self._update_title()

    def _on_home_button(self) -> None:
        if self.home_var.get():
            self.show_home()
        else:
            self.leave_home()

    def _on_mode_button(self) -> None:
        target = self.mode_var.get() or self.mode
        self.leave_home()
        self.set_mode(target)

    def home_action(self, key: Optional[str]) -> Optional[Callable]:
        """Action réelle associée à une clé du contenu de l'accueil (None : pas de lien affiché)."""
        actions = {
            "open_library": self.open_library_dialog,
            "open_folder": self.open_folder_dialog,
            "search": self.open_advanced_search,
            "timeline": lambda: self._select_tree_entry("timeline"),
            "library_mode": lambda: self.set_mode(MODE_LIBRARY),
            "duplicates": self.find_duplicates,
            "analyze": self.analyze_metadata,
            "stats": self.open_stats,
            "map": self.open_map,
            "new_valbum": self.new_valbum,
            "basket": self.toolbar_basket,
            "export": lambda: ExportDialog(self, self.root),
            "slideshow": self.start_slideshow,
            # V3 (étape 4) : accès rapides du tableau de bord
            "all": lambda: self._rail_go("all"),
            "albums": lambda: self._rail_go("sec:albums"),
            "history": self._open_histories,
        }
        return actions.get(key)

    def _open_histories(self) -> None:
        """Collections, rubrique des historiques (photos déjà vues)."""
        self.leave_home()
        self._open_collections()
        for iid in ("hist", "fhist"):
            if self.ctree.exists(iid):
                self.ctree.selection_set(iid)
                self.ctree.see(iid)
                break

    def _home_refresh(self) -> None:
        """V3 : les compteurs ou la source ont changé ; l'accueil relira ses données."""
        if self.home is not None:
            self.home.invalidate()

    def _sidebar_count(self, iid: str) -> str:
        """Compteur affiché par le panneau latéral pour une rubrique ("" si absente)."""
        t = self.ftree if self.mode == MODE_FOLDER else self.tree
        try:
            return str(t.set(iid, "n")) if t.exists(iid) else ""
        except tk.TclError:
            return ""

    def home_data(self) -> dict:
        """V3 (étape 4) : ce que le tableau de bord de l'accueil affiche, lu dans ce qui est déjà chargé.

        Compteurs : ceux du panneau latéral. Photos : l'index (une requête limitée) ou la liste du dossier
        ouvert ; seules les vignettes déjà présentes dans le cache d'iphotor sont retenues (aucune lecture des
        originaux, aucune vignette fabriquée). Sources récentes : réglages et état de l'index local.
        """
        d = {"kind": None, "name": "", "root": "", "ok": False, "stats": [], "hero": None, "recent": [],
             "sources": [], "building": bool(self._building)}
        if self.mode == MODE_FOLDER and self.folder.root:
            d["kind"] = "folder"
        elif self.mode == MODE_LIBRARY and self.library.root:
            d["kind"] = "library"
        elif self.mode == MODE_COLLECTIONS:
            d["kind"] = "collections"
        if d["kind"]:
            d["name"], d["root"], d["ok"], _k = self._source_state()
        # -- compteurs (panneau latéral)
        if d["kind"] == "library":
            d["stats"] = [("photos", "Photos", self._sidebar_count("all"), "all", "accent"),
                          ("album", "Albums", self._sidebar_count("sec:albums"), "albums", "accent2"),
                          ("event", "Événements", self._sidebar_count("sec:events"), "events", "video"),
                          ("heart", "Favoris", self._sidebar_count("fav"), "fav", "favorite")]
        elif d["kind"] == "folder":
            n_dirs = len({p.folder for p in self.folder.photos})
            d["stats"] = [("photos", "Photos", self._sidebar_count("f:") or format_count(len(self.folder.photos)),
                           "all", "accent"),
                          ("folder", "Dossiers", format_count(n_dirs) if self.folder.photos else "", "all",
                           "accent2"),
                          ("heart", "Favoris", self._sidebar_count("fav"), "fav", "favorite"),
                          ("tag", "Tags", self._sidebar_count("sec:tags") or "0", "tags", "video")]
        # -- photos (vignettes déjà en cache seulement)
        if d["kind"] in ("library", "folder") and d["ok"] and not self._building and self.photos is not None:
            try:
                favs, recent = self._home_candidates()
            except (sqlite3.Error, OSError, AttributeError, TypeError):
                favs, recent = [], []
            seen = set()

            def cached(pairs, limit, big=False):
                out = []
                for vid, ph in pairs:
                    if vid in seen or ph.is_video:
                        continue
                    try:
                        base = self.cache.thumb_cache_path(ph)
                    except (AttributeError, TypeError, ValueError, IndexError):
                        continue
                    paths = (base[:-4] + "_400.jpg", base) if big else (base, base[:-4] + "_400.jpg")
                    path = next((q for q in paths if os.path.isfile(q)), None)
                    if path:
                        out.append((vid, ph, path))
                        if len(out) >= limit:
                            break
                return out
            pool = cached(favs, 24, big=True) or cached(recent[:24], 24, big=True)
            if pool:   # une photo différente chaque jour, choisie parmi les favoris (sinon les récentes)
                pick = pool[_dt.date.today().toordinal() % len(pool)]
                d["hero"] = pick + (any(pick[0] == v for v, _p in favs),)
                seen.add(pick[0])
            d["recent"] = cached(recent, 16)
            d["recent_ids"] = [vid for vid, _p in recent]
        # -- sources récentes
        cur_lib = os.path.abspath(self.library.root) if self.mode == MODE_LIBRARY and self.library.root else ""
        cur_dir = os.path.abspath(self.folder.root) if self.mode == MODE_FOLDER and self.folder.root else ""
        libs = [r for r in (self.settings.recent or []) if r][:4]
        for root in libs:
            try:
                state, text = library_state(root)
            except (OSError, sqlite3.Error, ValueError):
                state, text = "missing", "inaccessible"
            name = re.sub(r"\.photo(s)?library$", "", os.path.basename(root.rstrip("/")) or root)
            d["sources"].append(("library", root, name, state, text, os.path.abspath(root) == cur_lib))
        for root in [r for r in (self.settings.recent_folders or []) if r][:4]:
            ok = os.path.isdir(root)
            d["sources"].append(("folder", root, os.path.basename(root.rstrip("/")) or root,
                                 "indexed" if ok else "missing", "dossier d'images" if ok else "inaccessible",
                                 os.path.abspath(root) == cur_dir))
        return d

    def _home_candidates(self) -> tuple[list, list]:
        """(favoris, photos récentes) : listes de (identifiant pour la visionneuse, Photo), au plus 60 chacune."""
        scope = self._scope()
        try:
            fav_keys = self.annotations.favorites(scope)
        except (sqlite3.Error, OSError):
            fav_keys = set()
        if self.mode == MODE_FOLDER:
            photos = self.folder.photos
            dated = [i for i, ph in enumerate(photos) if ph.date is not None]
            recent = [(i, photos[i]) for i in heapq.nlargest(60, dated, key=lambda i: photos[i].date)]
            favs = []
            if fav_keys:
                for i, ph in enumerate(photos):
                    if self._key(ph)[1] in fav_keys:
                        favs.append((i, ph))
                        if len(favs) >= 60:
                            break
            return favs, recent
        con = self.photos.con          # connexion de l'index (lignes sqlite3.Row)
        rows = con.execute(f"SELECT {PhotoManager.COLUMNS} FROM photos p WHERE p.date IS NOT NULL "
                           "ORDER BY p.date DESC, p.id DESC LIMIT 60").fetchall()
        recent = [(r["id"], PhotoManager._photo(r)) for r in rows]
        favs = []
        if fav_keys:
            favs = [(ph.id, ph) for ph in self.photos.page(View(kind="keys", keys=tuple(fav_keys)), 0, 60)]
        return favs, recent

    def open_home_photo(self, ids: list, index: int) -> None:
        """Visionneuse détachée (comme celle de la carte) sur des photos de l'accueil."""
        if not ids:
            return
        viewer = getattr(self, "_home_viewer", None)
        if viewer is None or not viewer.win.winfo_exists():
            viewer = self._home_viewer = PhotoViewer(self)
            viewer.detached = True
        viewer.show(list(ids), index)

    def _focus_in_entry(self) -> bool:
        return self.root.focus_get() is self.search_entry

    # -- choix de la bibliothèque -----------------------------------------------
    def dot_image(self, role: str):
        """V3 : pastille ronde de couleur (état d'une source), regénérée au changement de thème."""
        def build():
            k = 4
            d = px(8)
            img = Image.new("RGBA", (d * k, d * k), (0, 0, 0, 0))
            ImageDraw.Draw(img).ellipse([0, 0, d * k - 1, d * k - 1], fill=COLORS[role])
            return img.resize((d, d), Image.LANCZOS)
        return self._custom(f"dot:{role}", build)

    def _source_state(self) -> tuple:
        """(nom court, chemin, disponible ?, genre) de la source affichée."""
        if self.mode == MODE_FOLDER:
            root = self.folder.root
            return (os.path.basename(root.rstrip("/")) or root, root,
                    bool(root) and os.path.isdir(root), "Dossier")
        if self.mode == MODE_COLLECTIONS:
            return ("Collections", "", True, "Collections")
        root = self.library.root
        name = re.sub(r"\.(photo(s)?library|photolibrary)$", "", os.path.basename(root.rstrip("/")) or root)
        ok = bool(root) and (self._disk_ok if self._disk_ok is not None else self.library.is_available())
        return name, root, ok, "Bibliothèque"

    def _update_source_indicator(self) -> None:
        """V3 : nom de la source, branchée (accent secondaire) ou débranchée (alerte), en haut et en bas."""
        ind = getattr(self, "source_ind", None)
        if ind is None:
            return
        name, root, ok, kind = self._source_state()
        if not root and kind != "Collections":
            ind.configure(text="Aucune source", image=self.dot_image("faint"))
            self.source_tip.text = "Ouvrez une bibliothèque ou un dossier (Ouvrir ▾)"
            self.source_status.configure(text="", image="")
            return
        role = "accent2" if ok else "warning"
        state = "branchée" if ok else "débranchée"
        level = getattr(self, "_compact_level", 0)
        short = name if len(name) <= 24 else name[:23] + "…"
        if kind == "Collections":
            text, tip = "Collections · locales", "Albums virtuels, panier et historiques (fichiers d'iphotor)"
        else:
            text = f"{short} · {state}" if level < 2 else ""
            tip = (f"{kind} : {safe_text(root)}\n" + ("Source accessible" if ok else
                   "Source inaccessible : disque débranché ou dossier déplacé ; l'index reste consultable")
                   + "\nCliquez pour le détail (lecture seule).")
        ind.configure(text=text, image=self.dot_image(role))
        self.source_tip.text = tip
        self.source_status.configure(text="Source accessible" if ok else "Source débranchée",
                                     image=self.dot_image(role),
                                     style="Status.TLabel" if ok else "StatusWarn.TLabel")

    def _update_status_counts(self) -> None:
        """V3 : nombre de photos de la vue, page, panier (barre d'état)."""
        lab = getattr(self, "count_status", None)
        if lab is None:
            return
        text = ""
        if self.page_photos or self.total:
            text = plural(self.total, "photo")
            pc = self.page_count()
            if pc > 1:
                text += f" · page {self.page_no + 1}/{pc}"
        if self._building:
            text = "Indexation en cours…"
        lab.configure(text=text)
        try:
            bk = next((a for a in self.collections.albums("basket")), None)
            n = bk.count if bk is not None else 0
        except (sqlite3.Error, AttributeError, OSError, RuntimeError):
            n = 0
        self.basket_status.configure(text=f"Panier : {format_count(n)}" if n else "")

    def open_basket(self) -> None:
        """Affiche le panier d'export (mode Collections)."""
        bid = self.basket_id()
        if self.mode != MODE_COLLECTIONS:
            self.mode_var.set(MODE_COLLECTIONS)
            self.set_mode(MODE_COLLECTIONS)
        if bid is not None and self.ctree.exists(f"va:{bid}"):
            self.ctree.selection_set(f"va:{bid}")
            self.ctree.see(f"va:{bid}")

    def _update_title(self) -> None:
        self._update_source_indicator()
        if self.home_visible:
            return
        name = os.path.basename(self.library.root) or self.library.root
        if self.mode == MODE_COLLECTIONS:
            name = "Collections"
        if self.mode == MODE_FOLDER and not name:
            name = "Explorer un dossier"
        name = safe_text(name)
        self.root.title(f"{name} — iphotor {APP_VERSION}")
        if hasattr(self, "sidebar_caption"):
            caption = {MODE_FOLDER: "DOSSIER", MODE_COLLECTIONS: "COLLECTIONS"}.get(self.mode, "PHOTOTHÈQUE")
            if name and name not in ("Explorer un dossier", "Collections"):
                caption += "  ·  " + re.sub(r"\.photo(s)?library$", "", name).upper()
            self.sidebar_caption.config(text=caption)

    def _rebuild_recent_menu(self) -> None:
        self.m_recent.delete(0, "end")
        recent = self.settings.recent or [self.library.root]
        for path in recent:
            label = os.path.basename(path) or path
            if path == self.library.root:
                label = "✓ " + label
            self.m_recent.add_command(label=f"{label}   —   {os.path.dirname(path)}",
                                      command=lambda p=path: self.switch_library(p))

    def open_library_dialog(self) -> None:
        if self._building:
            messagebox.showinfo("Indexation en cours",
                                "Attendez la fin de l'indexation avant de changer de bibliothèque.",
                                parent=self.root)
            return
        LibraryDialog(self)

    def switch_library(self, path: str) -> None:
        """Ouvre une autre bibliothèque (son index et ses miniatures ont leur propre cache)."""
        if self._building:
            messagebox.showinfo("Indexation en cours",
                                "Attendez la fin de l'indexation avant de changer de bibliothèque.",
                                parent=self.root)
            return
        path = os.path.abspath(path.rstrip("/"))
        library = LibraryManager(path)
        if not library.is_available():
            messagebox.showerror("Bibliothèque inaccessible", library.unavailable_message(), parent=self.root)
            return
        try:
            cache = CacheManager(library)
            cache.ensure_dirs()
        except (PermissionError, OSError) as exc:
            messagebox.showerror("Cache inaccessible", f"Impossible de préparer le cache local :\n{exc}",
                                 parent=self.root)
            return
        self.leave_home()
        if self.mode != MODE_LIBRARY:
            self.set_mode(MODE_LIBRARY, restore=False)
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.close()
        self.loader.shutdown()
        self.library = library
        self.cache = cache
        self.loader = ThumbnailLoader(library, cache)
        self.settings.remember(path)
        self.clear_selection()
        self._timeline = None
        self._disk_ok = None
        self._adv_views = {}
        self._missing_count = self._missing_ids = None
        self._history = None
        if self._missing_check is not None:
            self._missing_check[2]["stop"] = True
        self._missing_check = None
        self._rebuild_recent_menu()
        self._update_title()
        self.search_var.set("")
        self.current_album_id = None
        self.status_var.set("")
        self.start(False)

    # -- modes : bibliothèque iPhoto / explorer un dossier ---------------------------
    # Attributs propres à chaque mode, sauvegardés et restaurés lors d'un changement de mode.
    _MODE_ATTRS = ("library", "cache", "loader", "photos", "view", "total", "page_no",
                   "view_ids", "current_album_id", "_annot_sel", "_tag_names", "_tl_stack", "_adv_views")

    def _initial_collections_state(self) -> dict:
        lib = CollectionLibrary(self._protected_roots)
        cache = FolderThumbCache(lib)
        return {
            "library": lib, "cache": cache, "loader": ThumbnailLoader(lib, cache),
            "photos": None, "view": View("empty", title="Albums virtuels"), "total": 0,
            "page_no": 0, "view_ids": None, "current_album_id": None, "search": "",
            "_annot_sel": None, "_tag_names": [], "_tl_stack": [], "_adv_views": {},
            "title": "Collections", "subtitle": "Albums virtuels : des photos de plusieurs sources, sans copie",
            "status": "", "yview": 0.0,
            "grid_msg": ("Les albums virtuels regroupent des photos de plusieurs bibliothèques et dossiers,\n"
                         "sans copier ni déplacer les fichiers.\n\nSélectionnez des photos (Ctrl+clic) dans une "
                         "bibliothèque ou un dossier,\npuis « Album virtuel » dans la barre de sélection.",
                         COLORS["muted"]),
        }

    def _initial_folder_state(self) -> dict:
        lib = FolderLibrary("")
        cache = FolderThumbCache(lib)
        return {
            "library": lib, "cache": cache, "loader": ThumbnailLoader(lib, cache),
            "photos": None, "view": View("empty", title="Explorer un dossier"), "total": 0,
            "page_no": 0, "view_ids": None, "current_album_id": None, "search": "",
            "_annot_sel": None, "_tag_names": [], "_tl_stack": [], "_adv_views": {},
            "title": "Explorer un dossier", "subtitle": "Aucun dossier ouvert", "status": "",
            "yview": 0.0,
            "grid_msg": ("Cliquez sur « Ouvrir un dossier… » pour afficher les images d'un dossier\n"
                         "de l'ordinateur ou d'un disque externe.\n\n"
                         "Formats affichés : JPG, JPEG, PNG, GIF, BMP et TIFF.\n"
                         "Les fichiers consultés ne sont jamais modifiés.", COLORS["muted"]),
        }

    def set_mode(self, mode: str, restore: bool = True) -> None:
        """Passe d'un mode à l'autre en conservant l'état de navigation de chacun."""
        self.leave_home()
        if mode == self.mode:
            self.mode_var.set(mode)
            return
        if self._building:
            messagebox.showinfo("Indexation en cours",
                                "Attendez la fin de l'indexation de la bibliothèque avant de changer de mode.",
                                parent=self.root)
            self.mode_var.set(self.mode)
            return
        self.clear_selection()
        state = {a: getattr(self, a) for a in self._MODE_ATTRS}
        state.update(search=self.search_var.get(), title=self.title_label.cget("text"),
                     subtitle=self.subtitle_label.cget("text"), status=self.status_var.get(),
                     yview=self.canvas.yview()[0], grid_msg=self._last_grid_msg)
        self._mode_states[self.mode] = state
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.close()
        self._clear_grid()
        self.progress.stop()
        self.progress.place_forget()

        self.mode = mode
        self.mode_var.set(mode)
        new = self._mode_states.get(mode) or (self._initial_collections_state() if mode == MODE_COLLECTIONS
                                              else self._initial_folder_state())
        for a in self._MODE_ATTRS:
            setattr(self, a, new[a])
        self.search_var.set(new["search"])
        self.title_label.config(text=new["title"])
        self.subtitle_label.config(text=new["subtitle"])
        self.status_var.set(new["status"])
        self._apply_mode_widgets()
        if not restore:
            return
        self._refresh_annotations_tree()
        self._update_nav()
        if self.photos is not None and self.view.kind != "empty" and self.total > 0:
            self.load_page()
            if new.get("yview"):
                self.canvas.yview_moveto(new["yview"])
        else:
            self._show_grid_message(*new["grid_msg"])
        if mode == MODE_FOLDER:
            if self._scanner is not None:
                self._show_scan_progress()
            elif (not self.folder.root and self.settings.last_folder
                  and os.path.isdir(self.settings.last_folder)):
                self.open_folder(self.settings.last_folder)

    def _apply_mode_widgets(self) -> None:
        self._update_toolbar()
        level = getattr(self, "_compact_level", 0) or 0
        for fr in (self.tree_frame, self.ftree_frame, self.ctree_frame):
            fr.pack_forget()
        if self.btn_back.winfo_ismapped():
            self.btn_back.pack_forget()
        if self.mode == MODE_LIBRARY:
            if not self.lib_sort.winfo_ismapped():
                self.lib_sort.pack(side="right", anchor="n", padx=(0, SPACE_L), before=self.header_left)
        elif self.lib_sort.winfo_ismapped():
            self.lib_sort.pack_forget()
        if self.mode == MODE_FOLDER:
            self.ftree_frame.pack(fill="both", expand=True)
            self.scope.pack_forget()
            self.folder_opts.pack(side="top", fill="x", before=self.grid_frame)
            self.search_entry.configure(width={0: 28, 1: 22, 2: 10}[level] + 6)
        elif self.mode == MODE_COLLECTIONS:
            self.ctree_frame.pack(fill="both", expand=True)
            self.scope.pack_forget()
            self.folder_opts.pack_forget()
            self.search_entry.configure(width={0: 28, 1: 22, 2: 10}[level] + 6)
            self._populate_ctree()
        else:
            self.tree_frame.pack(fill="both", expand=True)
            self.folder_opts.pack_forget()
            self.scope.pack(side="left", before=self.btn_clear)
            self.search_entry.configure(width={0: 28, 1: 22, 2: 10}[level])
        self._update_title()

    def reload_current(self) -> None:
        if self.mode == MODE_FOLDER:
            if self.library.root:
                self.open_folder(self.library.root, bool(self.recursive_var.get()))
            else:
                self.open_folder_dialog()
        else:
            self.start(False)

    def rebuild_index(self) -> None:
        if self.mode != MODE_LIBRARY:
            self.set_mode(MODE_LIBRARY, restore=False)
            if self.mode != MODE_LIBRARY:
                return
        self.start(True)

    # -- explorer un dossier ----------------------------------------------------------
    def open_folder_dialog(self) -> None:
        if self._building:
            messagebox.showinfo("Indexation en cours",
                                "Attendez la fin de l'indexation de la bibliothèque.", parent=self.root)
            return
        initial = (self.library.root if self.mode == MODE_FOLDER and self.library.root else
                   self.settings.last_folder) or os.path.expanduser("~")
        if not os.path.isdir(initial):
            initial = os.path.expanduser("~")
        path = filedialog.askdirectory(parent=self.root, title="Ouvrir un dossier d'images",
                                       initialdir=initial, mustexist=True)
        if not path:
            return
        if self.mode != MODE_FOLDER:
            self.set_mode(MODE_FOLDER, restore=False)
            if self.mode != MODE_FOLDER:
                return
        self.open_folder(path)

    def open_folder(self, path: str, recursive: bool = True) -> None:
        """Analyse un dossier (lecture seule) dans un thread, puis affiche ses images.

        Les sous-dossiers sont toujours inclus à l'ouverture ; seules la case « Inclure les
        sous-dossiers » et l'actualisation (F5) du dossier affiché passent un autre choix.
        """
        self.leave_home()
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            messagebox.showerror("Dossier inaccessible",
                                 f"Ce dossier n'existe pas ou n'est plus accessible :\n{safe_text(path)}\n\n"
                                 "Vérifiez que le disque qui le contient est bien branché.", parent=self.root)
            return
        if not os.access(path, os.R_OK | os.X_OK):
            messagebox.showerror("Dossier inaccessible",
                                 f"Vous n'avez pas le droit de lire ce dossier :\n{safe_text(path)}",
                                 parent=self.root)
            return
        if self._scanner is not None:
            self._scanner.cancel()
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.close()
        lib = FolderLibrary(path)
        cache = FolderThumbCache(lib)
        try:
            cache.ensure_dirs()
        except (PermissionError, OSError):
            pass   # miniatures non mises en cache (le cache se trouverait dans le dossier consulté)
        self._clear_grid()
        self.loader.shutdown()
        self.library, self.cache = lib, cache
        self.loader = ThumbnailLoader(lib, cache)
        self.photos = None
        self.view = View("empty", title="Analyse du dossier")
        self.total = 0
        self.page_no = 0
        self.view_ids = None
        self.search_var.set("")
        self.ftree.delete(*self.ftree.get_children())
        self._update_nav()
        self._update_title()

        self.recursive_var.set(recursive)
        self.settings.last_folder = path
        self.settings.recent_folders = folderlib.remember(self.settings.recent_folders, path)
        self.settings.save()
        self._rebuild_folder_menus()
        self.clear_selection()

        scanner = FolderScanner(path, recursive)
        self._scanner = scanner
        self._show_scan_progress()

        def run():
            try:
                scanner.run(progress=lambda d, n: self._scan_queue.put(("progress", scanner, d, n)))
                self._scan_queue.put(("done", scanner, None, 0))
            except Exception as exc:
                traceback.print_exc()
                self._scan_queue.put(("error", scanner, exc, 0))

        threading.Thread(target=run, daemon=True, name="analyse-dossier").start()
        if not self._scan_polling:
            self._scan_polling = True
            self.root.after(100, self._poll_scan)

    def _show_scan_progress(self, text: str = "Recherche des images…") -> None:
        if self.mode != MODE_FOLDER or self._scanner is None:
            return
        sc = self._scanner
        self.title_label.config(text="Analyse du dossier")
        self.subtitle_label.config(text=safe_text(sc.root) + ("   ·   sous-dossiers inclus" if sc.recursive else ""))
        self._show_grid_message(text, COLORS["text"])
        self.progress.place(relx=0.5, rely=0.58, anchor="center")
        self.progress.start(12)

    def _poll_scan(self) -> None:
        try:
            while True:
                kind, scanner, a, b = self._scan_queue.get_nowait()
                if scanner is not self._scanner:
                    continue   # analyse annulée (autre dossier choisi entre-temps)
                if kind == "progress":
                    text = (f"Recherche des images…\n{plural(a, 'dossier parcouru', 'dossiers parcourus')}, "
                            f"{plural(b, 'image trouvée', 'images trouvées')}")
                    if self.mode == MODE_FOLDER:
                        self._show_grid_message(text, COLORS["text"])
                    elif MODE_FOLDER in self._mode_states:
                        self._mode_states[MODE_FOLDER]["grid_msg"] = (text, COLORS["text"])
                else:
                    self._scanner = None
                    self._finish_scan(scanner, a if kind == "error" else None)
        except queue.Empty:
            pass
        if self._scanner is not None:
            self.root.after(100, self._poll_scan)
        else:
            self._scan_polling = False

    def _finish_scan(self, scanner: FolderScanner, error: Optional[Exception]) -> None:
        active = self.mode == MODE_FOLDER
        if active:
            self.progress.stop()
            self.progress.place_forget()
        if error is not None:
            msg = f"L'analyse du dossier a échoué :\n{error}"
            if active:
                self._show_grid_message(msg, COLORS["missing"])
            else:
                self._mode_states[MODE_FOLDER]["grid_msg"] = (msg, COLORS["missing"])
            return
        self.folder.load(scanner)
        if active:
            self._annot_sel = None
        else:
            self._mode_states[MODE_FOLDER]["_annot_sel"] = None
        self._populate_ftree()
        summary = f"{plural(len(self.folder.photos), 'image')} dans {plural(scanner.dirs_seen, 'dossier')}"
        if scanner.errors:
            summary += f"   ·   ⚠ {plural(len(scanner.errors), 'dossier inaccessible', 'dossiers inaccessibles')}"
        if scanner.unreadable:
            summary += f"   ·   ⚠ {plural(scanner.unreadable, 'fichier illisible', 'fichiers illisibles')}"
        if not self.cache.usable():
            summary += "   ·   miniatures non mises en cache (le cache se trouve dans ce dossier)"
        changes = self._folder_snapshot(scanner)
        self._fhistory = None                 # l'historique des dossiers sera relu (nouvel instantané)
        if changes:
            summary += f"   ·   {changes}"
        self._timeline = None
        if active:
            self.photos = self.folder
            self.set_view(self._folder_view())
            self._set_status(summary)
        else:
            view = self._folder_view()
            self._mode_states[MODE_FOLDER].update(
                photos=self.folder, view=view, total=self.folder.count(), page_no=0, view_ids=None,
                yview=0.0, title=view.title, subtitle=self._folder_subtitle(), status=summary)
        self._select_ftree("f:")

    def _select_ftree(self, iid: str) -> None:
        """Sélectionne une entrée de l'arborescence sans recharger la grille."""
        self._ftree_silent = True
        self.ftree.selection_set(iid)
        self.ftree.focus(iid)
        self.root.after_idle(lambda: setattr(self, "_ftree_silent", False))

    def _populate_ftree(self) -> None:
        t = self.ftree
        t.delete(*t.get_children())
        f = self.folder
        if not f.root:
            return
        totals: dict[str, int] = {"": 0}
        for rel, n in f.dir_counts.items():
            parts = rel.split("/") if rel else []
            for k in range(len(parts) + 1):
                key = "/".join(parts[:k])
                totals[key] = totals.get(key, 0) + n
        name = os.path.basename(f.root) or f.root
        ic = self.icons
        t.insert("", "end", iid="f:", text=" " + safe_text(name), values=(format_count(totals[""]),),
                 tags=("section",), open=True, image=ic.get("folder_open", 16, "accent"))
        for rel in sorted((k for k in totals if k), key=lambda k: (k.count("/"), natural_key(k))):
            parent = rel.rpartition("/")[0]
            t.insert("f:" + parent, "end", iid="f:" + rel, text=" " + rel.rpartition("/")[2],
                     values=(format_count(totals[rel]),), tags=("folder",), image=ic.get("folder", 16))
        if f.errors:
            t.insert("", "end", iid="err", text=" Dossiers inaccessibles", values=(format_count(len(f.errors)),),
                     tags=("error",), image=ic.get("warning", 16, "missing"))
            for i, (rel, _reason) in enumerate(f.errors):
                t.insert("err", "end", iid=f"err:{i}", text=safe_text(rel), tags=("error",))
        if self.mode == MODE_FOLDER:
            self._refresh_annotations_tree()
        self._regroup_sidebar(t)
        self._home_refresh()

    def _on_ftree_select(self, _event=None) -> None:
        if self._skip_special_row(self.ftree):
            return
        if (self.mode != MODE_FOLDER or not self.folder.root or getattr(self, "_ftree_silent", False)
                or self._tree_silent):
            return
        sel = self.ftree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == "err":
            self._set_status(f"⚠ {plural(len(self.folder.errors), 'dossier n’a', 'dossiers n’ont')} pas pu être "
                             "lus (droits insuffisants ou erreur de lecture) : ils sont ignorés.")
            return
        if iid.startswith("err:"):
            rel, reason = self.folder.errors[int(iid[4:])]
            self._set_status(f"⚠ Dossier inaccessible : {safe_text(rel)} — {reason}")
            return
        if self._v2_tree_select(self.ftree, iid):
            return
        if iid == "fav" or iid.startswith("tag:"):
            self.folder.date_range = None
            self._show_annotation_view("fav" if iid == "fav" else ("tag", self._tag_names[int(iid[4:])]))
            self._update_back()
            return
        if iid == "sec:tags":
            self.ftree.item(iid, open=True)
            return
        self._annot_sel = None
        self.folder.date_range = None
        self.folder.only = None
        self.folder.subdir = iid[2:] or None
        self.folder.refresh()
        self.photos = self.folder
        self.set_view(self._folder_view())
        self._set_status(safe_text(os.path.join(self.folder.root, self.folder.subdir or "")))

    def _folder_view(self) -> View:
        f = self.folder
        name = f.subdir.rpartition("/")[2] if f.subdir else (os.path.basename(f.root) or f.root)
        if f.only is not None:
            title = f"Recherche « {f.query} » dans {f.only_title}" if f.query else f.only_title
            return View("folder", query=f.query, title=safe_text(title))
        if f.date_range is not None:
            return View("folder", query=f.query, title=getattr(f, "range_title", "Chronologie"))
        title = f"Recherche « {f.query} » dans {name}" if f.query else f"Dossier : {name}"
        return View("folder", query=f.query, title=safe_text(title))

    def _folder_subtitle(self) -> str:
        f = self.folder
        path = os.path.join(f.root, f.subdir) if f.subdir else f.root
        sub = f"{plural(f.count(), 'image')}   ·   {safe_text(path)}"
        if f.recursive:
            sub += "   ·   sous-dossiers inclus"
        return sub

    def _folder_search(self) -> None:
        if not self.folder.root or self.photos is None:
            return
        q = self.search_var.get().strip()
        self.folder.query = q
        self.folder.refresh()
        self.set_view(self._folder_view())
        if q:
            self._set_status(f"Recherche « {q} » : {plural(self.folder.count(), 'image')} "
                             "dont le nom contient ce texte.")

    def _sort_choice(self) -> tuple[str, bool]:
        for label, key, desc in FOLDER_SORTS:
            if label == self.sort_var.get():
                return key, desc
        return "name", False

    def _on_sort_change(self, _event=None) -> None:
        self.sort_box.selection_clear()
        self.settings.folder_sort = self.sort_var.get()
        self.settings.save()
        key, desc = self._sort_choice()
        self.folder.set_sort(key, desc)
        if self.mode == MODE_FOLDER and self.photos is not None:
            self.set_view(self._folder_view())

    def _on_recursive_toggle(self) -> None:
        if self.mode == MODE_FOLDER and self.library.root:
            self.open_folder(self.library.root, bool(self.recursive_var.get()))

    # -- démarrage / indexation ----------------------------------------------
    def start(self, force_reindex: bool) -> None:
        if self._building:
            return
        self._close_db()
        self._clear_grid()
        self.tree.delete(*self.tree.get_children())

        available = self.library.is_available()
        if available and (force_reindex or not self.cache.is_valid()):
            self._start_build()
            return
        if not available:
            if self.cache.index_exists():
                self._open_db()
                self._set_status("⚠ Bibliothèque inaccessible : affichage de l'index en cache "
                                 "(les vignettes déjà en cache restent visibles, les photos ne peuvent pas être ouvertes).")
                messagebox.showwarning("Bibliothèque inaccessible",
                                       self.library.unavailable_message() +
                                       "\n\nL'index enregistré précédemment est utilisé pour parcourir les albums.",
                                       parent=self.root)
            else:
                self._show_grid_message(self.library.unavailable_message(), COLORS["missing"])
                self.title_label.config(text="Bibliothèque inaccessible")
                self.subtitle_label.config(text=self.library.root)
                self._set_status("Bibliothèque inaccessible et aucun index en cache : "
                                 "choisissez une bibliothèque (Fichier › Ouvrir une bibliothèque…) "
                                 "ou explorez un dossier.")
                if not self.home_visible:    # l'accueil propose déjà d'ouvrir une bibliothèque
                    self.root.after(400, self.open_library_dialog)
            return
        self._open_db()

    def _start_build(self) -> None:
        self._building = True
        self.title_label.config(text="Indexation de la bibliothèque")
        self.subtitle_label.config(text="Première lecture ou bibliothèque modifiée : construction de l'index local…")
        self._show_grid_message("Indexation en cours…\nLecture de AlbumData.xml", COLORS["text"])
        self.progress.place(relx=0.5, rely=0.58, anchor="center")
        self.progress.start(12)

        def run():
            try:
                stats = self.cache.build(progress=lambda msg: self._build_queue.put(("progress", msg)))
                self._build_queue.put(("done", stats))
            except Exception as exc:
                traceback.print_exc()
                self._build_queue.put(("error", exc))

        threading.Thread(target=run, daemon=True, name="indexation").start()
        self.root.after(100, self._poll_build)

    def _poll_build(self) -> None:
        try:
            while True:
                kind, payload = self._build_queue.get_nowait()
                if kind == "progress":
                    self._set_status(payload)
                    self._show_grid_message("Indexation en cours…\n" + payload, COLORS["text"])
                elif kind == "done":
                    self._building = False
                    self.progress.stop()
                    self.progress.place_forget()
                    self._open_db()
                    self._set_status(
                        f"Index construit en {payload['seconds']} s : {plural(payload['photos'], 'photo')}, "
                        f"{plural(payload['albums'], 'album')}, {plural(payload['rolls'], 'événement')}.")
                    return
                elif kind == "error":
                    self._building = False
                    self.progress.stop()
                    self.progress.place_forget()
                    msg = str(payload)
                    if isinstance(payload, plistlib.InvalidFileException) or "plist" in msg.lower():
                        msg = "Le fichier AlbumData.xml est illisible ou endommagé.\n\n" + msg
                    self._show_grid_message("L'indexation a échoué.\n\n" + msg, COLORS["missing"])
                    messagebox.showerror("Erreur d'indexation", "Impossible de construire l'index :\n\n" + msg,
                                         parent=self.root)
                    if self.cache.index_exists():
                        self._open_db()
                    return
        except queue.Empty:
            pass
        self.root.after(100, self._poll_build)

    def _open_db(self) -> None:
        if self.library.is_available() and self.settings.last_library != self.library.root:
            self.settings.remember(self.library.root)
            self._rebuild_recent_menu()
        try:
            self.con = self.cache.connect()
            meta = dict(self.con.execute("SELECT key, value FROM meta").fetchall())
            self.library.set_mac_root(meta.get("archive_path", ""))
            self.albums = AlbumManager(self.con)
            self.photos = PhotoManager(self.con)
            self.photos.order = self.settings.library_sort or None
        except sqlite3.Error as exc:
            self._close_db()
            self._show_grid_message(f"L'index local est endommagé ({exc}).\n"
                                    "Utilisez « Fichier › Reconstruire l'index ».", COLORS["missing"])
            return
        self._populate_tree()
        self._disk_ok = self.library.is_available()
        self.start_offline_thumbs()
        self._attach_meta()
        self.tree.selection_set("all")
        self.tree.focus("all")
        if not self.status_var.get():
            self._set_status(f"Index du {meta.get('built_at', '?').replace('T', ' à ')} — "
                             f"{plural(int(meta.get('photo_count', 0)), 'photo')}.")

    # -- vignettes conservées pour la consultation hors ligne -------------------------------
    def start_offline_thumbs(self, announce: bool = False) -> None:
        """Lance la préparation des vignettes manquantes de la bibliothèque ouverte (si le disque est là)."""
        self.stop_offline_thumbs()
        if (not self.settings.offline_thumbs or self.mode != MODE_LIBRARY or self.con is None
                or not isinstance(self.cache, CacheManager) or not self.library.is_available()):
            return
        loader = self.loader
        prep = OfflineThumbPreparer(self.library, self.cache,
                                    busy=lambda: any(not f.done() for f in list(loader.futures)))
        self._offline = prep
        prep.start()
        if announce:
            self._set_status("Préparation des vignettes de toute la bibliothèque, en arrière-plan.")
        self.root.after(2000, lambda: self._poll_offline(prep))

    def stop_offline_thumbs(self) -> None:
        prep = getattr(self, "_offline", None)
        if prep is not None:
            prep.cancel()
        self._offline = None

    def _poll_offline(self, prep: "OfflineThumbPreparer") -> None:
        if prep is not getattr(self, "_offline", None):
            return
        if not prep.finished:
            self.root.after(2000, lambda: self._poll_offline(prep))
            return
        self._offline = None
        if prep.made and not prep.interrupted:
            self._set_status(f"Vignettes conservées pour la consultation hors ligne : "
                             f"{plural(prep.made, 'nouvelle')} ({format_count(prep.total)} photos en tout).")
        elif prep.interrupted == "bibliothèque déconnectée":
            self._set_status(f"Préparation des vignettes interrompue (disque débranché) après "
                             f"{plural(prep.made, 'nouvelle vignette', 'nouvelles vignettes')} ; "
                             "elle reprendra au rebranchement.")

    def toggle_offline_thumbs(self) -> None:
        self.settings.offline_thumbs = bool(self.offline_var.get())
        self.settings.save()
        if self.settings.offline_thumbs:
            self.start_offline_thumbs(announce=True)
        else:
            self.stop_offline_thumbs()
            self._set_status("Les vignettes ne seront plus préparées d'avance ; celles déjà conservées restent.")

    def _close_db(self) -> None:
        self.stop_offline_thumbs()
        if self.con is not None:
            try:
                self.con.close()
            except sqlite3.Error:
                pass
        self.con = None
        self.albums = None
        self.photos = None

    # -- arborescence ---------------------------------------------------------
    def _populate_tree(self) -> None:
        t = self.tree
        t.delete(*t.get_children())
        am = self.albums
        total = self.con.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
        ic = self.icons
        t.insert("", "end", iid="all", text=" Toutes les photos", values=(format_count(total),), tags=("section",),
                 image=ic.get("photos", 16, "accent"))

        t.insert("all", "end", iid="all:lazy")      # années et mois : calculés au premier dépliage

        # Albums : hiérarchie d'origine (dossiers d'albums, puis albums), triée par nom
        flat = am.albums_flat()
        t.insert("", "end", iid="sec:albums", text=" Albums", values=(format_count(len(flat)),), tags=("section",),
                 image=ic.get("album", 16, "accent"))

        def add_album(parent_iid: str, a: Album, hint: bool) -> None:
            t.insert(parent_iid, "end", iid=f"a:{a.id}:flat",
                     text=" " + a.name + (self._homonym_hint(a) if hint else ""),
                     image=ic.get("smart" if a.kind == KIND_SMART else "album", 16),
                     values=(format_count(a.photo_count),), tags=("empty",) if a.photo_count == 0 else ())

        def add_children(parent_iid: str, parent_id: Optional[int]) -> None:
            kids = [c for c in am.children(parent_id)
                    if c.kind in (KIND_FOLDER, KIND_ALBUM, KIND_SMART, KIND_SPECIAL)]
            kids.sort(key=lambda c: (c.kind != KIND_FOLDER, normalize_text(c.name), c.first_date or 0, c.id))
            names: dict[str, int] = {}
            for c in kids:
                names[c.name] = names.get(c.name, 0) + 1
            for c in kids:
                if c.kind == KIND_FOLDER:
                    iid = f"a:{c.id}:tree"
                    t.insert(parent_iid, "end", iid=iid, image=ic.get("folder", 16),
                             text=" " + c.name + (self._homonym_hint(c) if names[c.name] > 1 else ""),
                             values=(format_count(c.photo_count),), tags=("folder",))
                    add_children(iid, c.id)
                else:
                    add_album(parent_iid, c, names[c.name] > 1)

        add_children("sec:albums", None)
        for a in flat:                              # albums rattachés à un parent inattendu : jamais perdus
            if not t.exists(f"a:{a.id}:flat"):
                add_album("sec:albums", a, False)

        # Événements, groupés par année
        groups = am.events_by_year()
        n_events = sum(len(e) for _, e in groups)
        t.insert("", "end", iid="sec:events", text=" Événements", values=(format_count(n_events),),
                 tags=("section",), image=ic.get("event", 16, "accent"))
        for year, events in groups:
            yid = f"y:{year if year is not None else 'none'}"
            ycount = sum(e.photo_count for e in events)
            t.insert("sec:events", "end", iid=yid,
                     text=" " + (str(year) if year is not None else "Date inconnue"),
                     values=(format_count(ycount),), image=ic.get("event", 16))
            for e in events:
                t.insert(yid, "end", iid=f"a:{e.id}:ev", text=" " + e.name,
                         values=(format_count(e.photo_count),), tags=("empty",) if e.photo_count == 0 else ())

        # Dossiers : emplacement réel des fichiers originaux
        self._disk_dirs = self._read_disk_dirs()
        t.insert("", "end", iid="sec:folders", text=" Dossiers", values=(format_count(len(self._disk_dirs)),),
                 tags=("section",), image=ic.get("folder", 16, "accent"))
        self._disk_nodes = {}
        totals: dict[tuple, int] = {}
        for key, ids in self._disk_dirs.items():
            for k in range(1, len(key) + 1):
                totals[key[:k]] = totals.get(key[:k], 0) + len(ids)
        node_iids: dict[tuple, str] = {(): "sec:folders"}
        for i, key in enumerate(sorted(totals, key=lambda k: (len(k), natural_key(k[-1])))):
            iid = node_iids[key] = f"d:{i}"
            self._disk_nodes[iid] = key
            t.insert(node_iids[key[:-1]], "end", iid=iid, text=" " + safe_text(key[-1]),
                     values=(format_count(totals[key]),), tags=("folder",), image=ic.get("folder", 16))
        self._refresh_annotations_tree()
        self._regroup_sidebar(t)
        self._home_refresh()

    def _read_disk_dirs(self) -> dict:
        """{chemin du dossier (morceaux) : identifiants des photos}, d'après l'index seul (aucun accès disque).

        Dans la bibliothèque, le chemin part de « Masters » ou « originals » (non affiché). Pour les
        photos restées ailleurs, il part du dernier dossier commun à toutes.
        """
        marker = "/" + os.path.basename(self.library.root) + "/"
        roots = [r.rstrip("/") + "/" for r in (getattr(self.library, "mac_root", ""), self.library.root) if r]
        inside: dict[tuple, list] = {}
        outside: dict[tuple, list] = {}
        for pid, path in self.con.execute(
                "SELECT id, COALESCE(NULLIF(original_path, ''), image_path) FROM photos ORDER BY date, id"):
            if not path:
                continue
            rel = next((path[len(r):] for r in roots if path.startswith(r)), path)
            if rel.startswith("/Volumes/") and marker in rel:      # même bibliothèque, autre nom de disque
                rel = rel.split(marker, 1)[1]
            parts = tuple(x for x in rel.split("/")[:-1] if x)
            if rel.startswith("/"):
                outside.setdefault(parts, []).append(pid)
                continue
            if parts and parts[0].lower() in ("masters", "originals"):
                parts = parts[1:]
            inside.setdefault(parts or ("(racine)",), []).append(pid)
        if outside:
            cut = max(0, len(os.path.commonprefix(list(outside))) - 1)
            for parts, ids in outside.items():
                inside.setdefault(parts[cut:] or ("/",), []).extend(ids)
        return inside

    def _fill_all_dates(self) -> None:
        """Années (les plus récentes d'abord) et mois sous « Toutes les photos »."""
        t = self.tree
        if self.photos is None or not t.exists("all:lazy"):
            return
        t.delete("all:lazy")
        data = self._timeline_data()
        for per in reversed(data.year_periods(show_gaps=False)):
            if per.level != "year":
                continue
            yid = f"ty:{per.year}"
            t.insert("all", "end", iid=yid, text=f" {per.year}", values=(format_count(per.count),),
                     image=self.icons.get("event", 16))
            for m in data.month_periods(per.year):
                if m.count:
                    t.insert(yid, "end", iid=f"tm:{m.year}:{m.month}", values=(format_count(m.count),),
                             text=" " + tl.MONTHS_FR[m.month - 1].capitalize())
        if data.unknown:
            t.insert("all", "end", iid="tu", text=" Sans date", values=(format_count(data.unknown),),
                     image=self.icons.get("event", 16))

    def _branch_view(self, iid: str) -> Optional[View]:
        """Vue d'une branche « année / mois » de Toutes les photos, ou d'un dossier du disque."""
        if iid.startswith(("ty:", "tm:")):
            nums = [int(x) for x in iid.split(":")[1:]]
            start, end = tl._bounds(*nums)
            title = str(nums[0]) if len(nums) == 1 else f"{tl.MONTHS_FR[nums[1] - 1].capitalize()} {nums[0]}"
            return View("date", start=storage.unix_to_apple(start), end=storage.unix_to_apple(end),
                        title=f"Photos : {title}")
        if iid == "tu":
            self._timeline_data()
            return View("ids", ids=tuple(self._tl_unknown), title="Photos : sans date")
        key = self._disk_nodes.get(iid)
        if key is None:
            return None
        ids = tuple(i for k, v in self._disk_dirs.items() if k[:len(key)] == key for i in v)
        return View("ids", ids=ids, title=f"Dossier : {safe_text(key[-1])}", query=safe_text(" › ".join(key)))

    @staticmethod
    def _homonym_hint(a: Album) -> str:
        """Complément affiché pour distinguer des albums portant le même nom."""
        if a.first_date is not None:
            return f"  · {format_date(a.first_date)}"
        return f"  · n° {a.id}"

    def _album_from_iid(self, iid: str) -> Optional[int]:
        parts = iid.split(":")
        if iid.startswith("a:") or iid.startswith("s:a:"):
            try:
                return int(parts[1] if parts[0] == "a" else parts[2])
            except (IndexError, ValueError):
                return None
        return None

    def _v2_tree_select(self, tree, iid: str) -> bool:
        """Entrées ajoutées par iphotor 2 (chronologie, résultats, albums intelligents, recherches)."""
        handled = True
        if iid == "timeline":
            self.show_timeline("years", push=False)
        elif iid == "missing":
            self.show_missing_files()
        elif iid == "adv":
            v = self._adv_views.get("adv")
            if isinstance(v, View):
                self.set_view(v)
            elif v:
                f = self.folder
                f.subdir, f.date_range = None, None
                f.only, f.only_title = set(v[1]), v[2]
                f.refresh()
                self.photos = f
                self.set_view(self._folder_view())
        elif iid.startswith("smart:"):
            self.open_smart(int(iid[6:]))
        elif iid.startswith("saved:"):
            self.open_saved_search(int(iid[6:]))
        elif iid in ("sec:smart", "sec:saved"):
            tree.item(iid, open=True)
        else:
            handled = False
        if handled or self._tl_stack:
            if not handled:
                self._tl_stack = []
            self._update_back()
        return handled

    def _select_tree_entry(self, iid: str) -> None:
        self.leave_home()
        if self.mode == MODE_COLLECTIONS:
            self.set_mode(MODE_LIBRARY)
        t = self.ftree if self.mode == MODE_FOLDER else self.tree
        if t.exists(iid):
            t.selection_set(iid)
            t.see(iid)

    def _on_tree_click(self, event) -> None:
        """Accordéon : un clic sur une ligne qui a un contenu la déplie ou la replie."""
        t = event.widget
        iid = t.identify_row(event.y)
        if not iid or iid in ("search", "f:") or not t.get_children(iid):
            return
        if t.identify_element(event.x, event.y) == "Treeitem.indicator":
            return   # la flèche est déjà gérée par Tk
        if t.item(iid, "open"):
            t.item(iid, open=False)
        else:
            t.item(iid, open=True)
            self._accordion_open(t, iid)

    def _accordion_open(self, t, iid: str) -> None:
        """Une branche s'ouvre : les autres branches du même niveau se referment."""
        if not iid or not t.exists(iid):
            return
        if iid == "all":
            self._fill_all_dates()
        for other in t.get_children(t.parent(iid)):
            if other not in (iid, "search", "f:") and t.item(other, "open"):
                t.item(other, open=False)
        # Dossiers emboîtés un à un (2015 › 05 › 23) : dépliés d'un seul clic
        if iid == "sec:folders" or iid.startswith("d:"):
            kids = t.get_children(iid)
            while len(kids) == 1 and t.get_children(kids[0]):
                t.item(kids[0], open=True)
                kids = t.get_children(kids[0])
        t.see(iid)

    def _on_tree_select(self, _event=None) -> None:
        if self._skip_special_row(self.tree):
            return
        if self.photos is None or self._tree_silent or self.mode != MODE_LIBRARY:
            return
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        if self._v2_tree_select(self.tree, iid):
            return
        if iid == "fav" or iid.startswith("tag:"):
            self._show_annotation_view("fav" if iid == "fav" else ("tag", self._tag_names[int(iid[4:])]))
            self._set_status(self.tree.item(iid, "text").strip())
            self._update_back()
            return
        self._annot_sel = None
        album_id = self._album_from_iid(iid)
        label = self.tree.item(iid, "text").strip()
        if label:
            self._set_status(label)
        if iid == "all":
            self.current_album_id = None
            self.set_view(View("all", title="Toutes les photos"))
        elif album_id is not None:
            a = self.albums.get(album_id)
            if a is None:
                return
            self.current_album_id = album_id
            kind_label = {KIND_FOLDER: "Dossier", KIND_EVENT: "Événement", KIND_SMART: "Album intelligent"}.get(a.kind, "Album")
            self.set_view(View("album", album_id=album_id, title=f"{kind_label} : {a.name}"))
        elif iid.startswith(("ty:", "tm:", "d:")) or iid == "tu":
            self.current_album_id = None
            view = self._branch_view(iid)
            if view is not None:
                self.set_view(view)
        elif iid.startswith("y:"):
            ys = iid[2:]
            year = None if ys == "none" else int(ys)
            self.current_album_id = None
            self.set_view(View("year", year=year, title=f"Événements {ys if year else '(date inconnue)'}"))
        elif iid.startswith("sec:"):
            self.current_album_id = None
            hint = {
                "sec:tags": "Sélectionnez un tag pour afficher ses photos.",
                "sec:albums": "Sélectionnez un album dans la liste à gauche.",
                "sec:events": "Dépliez une année puis sélectionnez un événement.",
                "sec:folders": "Sélectionnez un dossier dans la liste à gauche pour afficher ses photos.",
            }.get(iid, "")
            self.set_view(View("empty", title=self.tree.item(iid, "text").strip()), message=hint)
        elif iid == "search":
            self.set_view(self._search_view())

    # -- vues et pagination ------------------------------------------------------
    def set_view(self, view: View, message: str = "") -> None:
        self.view = view
        self.view_ids = None
        self.page_no = 0
        try:
            if view.kind == "timeline":
                self.periods = self._timeline_periods()
                self.total = len(self.periods)
            else:
                self.total = self.photos.count(view) if (self.photos and view.kind != "empty") else 0
        except sqlite3.Error as exc:
            self.total = 0
            message = f"Erreur de lecture de l'index : {exc}"
        self.title_label.config(text=view.title or "iphotor")
        pv = getattr(self, "_place_view", None)
        on_map = bool(pv and view.title == pv["title"])
        self.title_label.configure(cursor="hand2" if on_map else "")
        sub = plural(self.total, "photo") if view.kind != "empty" else ""
        if view.kind == "folder":
            sub = self._folder_subtitle()
        if view.kind == "ids" and view.query:
            sub += f"   ·   {view.query}"
        if view.kind == "valbum" and self.coll_browser is not None:
            miss = self.coll_browser.missing
            sub = plural(self.total, "photo") + (f"   ·   {miss} introuvable(s) — clic droit sur l'album › Retrouver"
                                                  if miss else "") + "   ·   références seulement, fichiers intacts"
        if view.kind == "history" and view.query == "dir" and self._fhistory:
            sub = (plural(self.total, "image") + f"   ·   {plural(len(self._fhistory['roots']), 'dossier ouvert', 'dossiers ouverts')}"
                   "   ·   récentes d'abord   ·   clic : l'image, si son disque est branché")
        elif view.kind == "history" and self._history:
            libs = self._history["libs"]
            sub = (plural(self.total, "photo") + f"   ·   {plural(len(libs), 'bibliothèque')} déjà ouvertes, "
                   "récentes d'abord   ·   clic : la photo, si sa bibliothèque est branchée")
        if view.kind == "timeline":
            t = self._timeline_data()
            n = sum(p.count for p in self.periods if p.level not in ("gap",))
            sub = plural(n, "photo")
            rich = t.richest_days(3)
            if rich and view.level == "years":
                sub += "   ·   jours les plus riches : " + ", ".join(f"{p.label} ({p.count})" for p in rich)
            if t.unknown and view.level == "years":
                sub += f"   ·   {t.unknown} sans date exploitable"
        if view.kind == "album" and self.albums:
            a = self.albums.get(view.album_id)
            if a:
                path = self.albums.path_label(a)
                if path:
                    sub += f"   ·   {path}"
                if a.kind == KIND_EVENT and a.date is not None:
                    sub += f"   ·   {format_date(a.date, with_time=False)}"
        if on_map:
            sub += "   ·   cliquez sur le titre pour revenir à la carte"
        self.subtitle_label.config(text=sub)
        self.load_page(message=message)
        if hasattr(self, "btn_back"):
            self._update_back()

    def page_count(self) -> int:
        if self._continuous():
            return 1
        return max(1, (self.total + PAGE_SIZE - 1) // PAGE_SIZE)

    # -- défilement continu (chargement progressif, vignettes limitées à la zone visible) ----
    def _continuous(self) -> bool:
        return bool(self.settings.continuous) and self.view.kind != "timeline"

    def toggle_continuous(self) -> None:
        self.settings.continuous = bool(self.continuous_var.get())
        self.settings.save()
        self.page_no = 0
        if self.photos is not None and self.view.kind not in ("empty",):
            self.load_page()
        self._set_status("Défilement continu activé : les photos se chargent au fil du défilement."
                         if self.settings.continuous else "Pagination par 100 photos rétablie.")

    def _on_grid_scroll(self, first: str, last: str) -> None:
        self._grid_sb.set(first, last)
        self._hide_tile_tip()
        self._show_scroll_pos(float(first), float(last))
        if not self._continuous() or not self.page_photos:
            return
        if float(last) > 0.85 and len(self.page_photos) < self.total and not self._more_job:
            self._more_job = self.root.after_idle(self._load_more)
        if self._visible_job:
            self.root.after_cancel(self._visible_job)
        self._visible_job = self.root.after(80, self._request_visible)

    def _show_scroll_pos(self, first: float, last: float) -> None:
        """Pastille près de la barre de défilement : mois et année de la première photo visible, rang."""
        if (not self._continuous() or not self.page_photos or self.view.kind == "timeline"
                or (first <= 0.0 and last >= 1.0)):
            return
        pill = getattr(self, "scroll_pill", None)
        if pill is None:
            pill = self.scroll_pill = tk.Label(self.grid_frame, bg=COLORS["overlay"], fg=COLORS["on_overlay"], font=self.fonts["small_bold"],
                                               padx=px(10), pady=px(3))
        i = self._index_near_y(self.canvas.canvasy(0))
        p = self.page_photos[i]
        when = ""
        if p is not None and p.date is not None:
            dt = timer_interval_to_datetime(p.date)
            if dt is not None:
                when = f"{tl.MONTHS_FR[dt.month - 1].capitalize()} {dt.year}   ·   "
        pill.config(text=f"{when}{format_count(i + 1)} / {format_count(self.total)}")
        h = max(1, self.grid_frame.winfo_height())
        y = int(h * (first + last) / 2)
        pill.place(relx=1.0, x=-px(26), y=max(px(14), min(h - px(14), y)), anchor="e")
        pill.lift()
        if self._pos_job is not None:
            self.root.after_cancel(self._pos_job)
        self._pos_job = self.root.after(1200, self._hide_scroll_pos)

    def _hide_scroll_pos(self) -> None:
        self._pos_job = None
        pill = getattr(self, "scroll_pill", None)
        if pill is not None:
            pill.place_forget()

    def _load_more(self) -> None:
        self._more_job = None
        if not self._continuous() or self.photos is None or len(self.page_photos) >= self.total:
            return
        start = len(self.page_photos)
        try:
            more = self.photos.page(self.view, start, PAGE_SIZE)
        except sqlite3.Error:
            return
        self.page_photos.extend(more)
        n_sec = len(self._sec_first)
        chrono = self._extend_sections(start) if self._sec_first else True
        if self._caption_mode() != self._cap_hide or not chrono:   # légende commune ou ordre : tout redessiner
            y = self.canvas.yview()[0]
            self._layout()
            self.canvas.yview_moveto(y)
        else:
            if len(self._sec_first) > n_sec:
                self._draw_section_headers(n_sec)
            for i in range(start, len(self.page_photos)):
                self._draw_tile(i, self.page_photos[i])
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), self._content_height()))
        self._update_nav()
        self._request_visible()

    def _request_visible(self) -> None:
        """Demande les vignettes proches de la zone visible ; libère les plus éloignées."""
        self._visible_job = None
        if not self.page_photos:
            return
        cols = self._columns()
        y0 = self.canvas.canvasy(0)
        h = max(1, self.canvas.winfo_height())
        first = self._index_near_y(y0 - 2 * h)
        last = min(len(self.page_photos), self._index_near_y(y0 + 3 * h) + 2 * cols)
        gen = self.generation
        for i in range(first, last):
            if i not in self.tile_images and i not in self._requested and self.page_photos[i] is not None:
                self._requested.add(i)
                self.loader.request(gen, i, self.page_photos[i])
        if len(self.tile_images) > 700:
            keep_lo, keep_hi = first - 300, last + 300
            for i in [k for k in self.tile_images if k < keep_lo or k > keep_hi]:
                del self.tile_images[i]
                self._requested.discard(i)
                self._redraw_tile(i)

    def prev_page(self) -> None:
        if self._continuous():
            self.canvas.yview_scroll(-1, "pages")
            return
        if self.page_no > 0:
            self.page_no -= 1
            self.load_page()

    def next_page(self) -> None:
        if self._continuous():
            self.canvas.yview_scroll(1, "pages")
            return
        if self.page_no < self.page_count() - 1:
            self.page_no += 1
            self.load_page()

    def _update_nav(self) -> None:
        self._update_status_counts()
        pc = self.page_count()
        if self._continuous() and self.total:
            self.page_label.config(text=f"{format_count(len(self.page_photos))} / {format_count(self.total)}")
            self.btn_prev.state(["!disabled"])
            self.btn_next.state(["!disabled"])
            return
        self.page_label.config(text=f"Page {self.page_no + 1} / {pc}" if self.total else "")
        self.btn_prev.state(["!disabled"] if self.page_no > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if self.page_no < pc - 1 else ["disabled"])

    def _clear_grid(self) -> None:
        self._hide_tile_tip()
        self.generation += 1
        self.loader.cancel_pending()
        self.canvas.delete("all")
        self.tile_images.clear()    # libère les images de la page précédente
        self.page_photos = []
        self._reset_sections()
        self.hover_index = None
        self._hot = {}
        if hasattr(self, "common_label"):
            self.common_label.pack_forget()
        self._requested = set()

    def load_page(self, message: str = "") -> None:
        self._clear_grid()
        self._update_nav()
        if self.photos is None or self.view.kind == "empty" or self.total == 0:
            if not message:
                message = "Aucune photo." if self.view.kind != "empty" else ""
                if self.view.kind == "search":
                    message = f"Aucune photo ne correspond à « {self.view.query} »."
                elif self.view.kind == "album":
                    message = "Cet album ne contient aucune photo."
                elif self.view.kind == "valbum":
                    message = ("Cet album virtuel est vide.\nSélectionnez des photos dans une bibliothèque ou un "
                               "dossier, puis « Album virtuel » dans la barre de sélection.")
                elif self.view.kind == "timeline":
                    message = "Aucune photo datée."
                elif self.view.kind == "ids":
                    message = "Aucune photo ne correspond à ces critères."
                elif self.view.kind == "folder":
                    if self.folder.query:
                        message = f"Aucune image dont le nom contient « {self.folder.query} »."
                    else:
                        message = ("Aucune image (JPG, PNG, GIF, BMP, TIFF) dans ce dossier."
                                   + ("" if self.folder.recursive else
                                      "\nCochez « Inclure les sous-dossiers » pour chercher plus loin."))
            self._show_grid_message(message)
            return
        if self.view.kind == "timeline":
            self.page_photos = [self._timeline_photo(p.first_id) if p.count else None for p in self.periods]
            self.canvas.yview_moveto(0)
            self._layout()
            gen = self.generation
            for i, p in enumerate(self.page_photos):
                if p is not None:
                    self.loader.request(gen, i, p)
            return
        try:
            self.page_photos = self.photos.page(self.view, self.page_no * PAGE_SIZE, PAGE_SIZE)
        except sqlite3.Error as exc:
            self._show_grid_message(f"Erreur de lecture de l'index : {exc}", COLORS["missing"])
            return
        self.canvas.yview_moveto(0)
        self._layout()
        if self._continuous():
            self._update_nav()
            self.root.after_idle(self._request_visible)
            return
        gen = self.generation
        for i, p in enumerate(self.page_photos):
            self.loader.request(gen, i, p)

    def _columns(self) -> int:
        return max(1, (self.canvas.winfo_width() - 10) // self.tile_w)

    def _grid_margin(self, cols: int) -> int:
        return max(5, (self.canvas.winfo_width() - cols * self.tile_w) // 2)

    def _tile_origin(self, index: int) -> tuple[int, int]:
        cols = self._columns()
        margin = self._grid_margin(cols)
        if not self._sec_first:
            return margin + (index % cols) * self.tile_w, 4 + (index // cols) * self.tile_h
        tops = self._sec_tops(cols)
        s = bisect.bisect_right(self._sec_first, index) - 1
        k = index - self._sec_first[s]
        return margin + (k % cols) * self.tile_w, 4 + tops[s] + self._sec_h + (k // cols) * self.tile_h

    # -- V3 : en-têtes de période dans la grille ------------------------------------------------
    # Quand les photos de la page se suivent dans l'ordre chronologique (croissant ou décroissant), la
    # grille est coupée en groupes « mois année » (ou « année » si les mois sont trop épars). Chaque groupe
    # commence une nouvelle rangée, sous un en-tête. Sinon (ordre manuel d'un album, tri par nom…), rien
    # ne change.
    _sec_first: list = []
    _sec_label: list = []

    def _reset_sections(self) -> None:
        self._sec_first, self._sec_label = [], []
        self._sec_state = None
        self._sec_geom = None

    def _compute_sections(self) -> None:
        self._reset_sections()
        if (not self.settings.grid_sections or self.view.kind == "timeline" or not self.page_photos
                or len(self.page_photos) < 2):
            return
        self._sec_state = {"gran": "month", "dir": 0, "last": None, "key": "∅"}
        if not self._extend_sections(0):
            self._reset_sections()
            return
        n = len(self.page_photos)
        if len(self._sec_first) > 4 and n / len(self._sec_first) < 3:      # mois trop épars : par année
            self._reset_sections()
            self._sec_state = {"gran": "year", "dir": 0, "last": None, "key": "∅"}
            self._extend_sections(0)
        if len(self._sec_first) <= 1 and self._sec_label and self._sec_label[0] == "Date inconnue":
            self._reset_sections()

    def _extend_sections(self, start: int) -> bool:
        """Ajoute les groupes des photos à partir de `start` ; False si l'ordre n'est pas chronologique."""
        st = self._sec_state
        if st is None:
            return True
        for i in range(start, len(self.page_photos)):
            p = self.page_photos[i]
            if p is None:
                continue
            dt = timer_interval_to_datetime(p.date) if p.date is not None else None
            if dt is not None:
                if st["last"] is not None and p.date != st["last"]:
                    d = 1 if p.date > st["last"] else -1
                    if st["dir"] == 0:
                        st["dir"] = d
                    elif d != st["dir"]:
                        return False
                st["last"] = p.date
                key = (dt.year,) if st["gran"] == "year" else (dt.year, dt.month)
                label = (str(dt.year) if st["gran"] == "year"
                         else f"{tl.MONTHS_FR[dt.month - 1].capitalize()} {dt.year}")
            else:
                key, label = None, "Date inconnue"
            if key != st["key"]:
                st["key"] = key
                self._sec_first.append(i)
                self._sec_label.append(label)
        self._sec_geom = None
        return True

    @property
    def _sec_h(self) -> int:
        return px(44)

    def _sec_tops(self, cols: int) -> list:
        """Ordonnée (sans la marge du haut) de chaque groupe, pour `cols` colonnes."""
        key = (cols, self.tile_h, len(self._sec_first))
        if self._sec_geom is not None and self._sec_geom[0] == key:
            return self._sec_geom[1]
        tops, y = [], 0
        for s, first in enumerate(self._sec_first):
            tops.append(y)
            end = self._sec_first[s + 1] if s + 1 < len(self._sec_first) else len(self.page_photos)
            y += self._sec_h + ((end - first + cols - 1) // cols) * self.tile_h
        self._sec_geom = (key, tops)
        return tops

    def _content_height(self) -> int:
        cols = self._columns()
        if not self._sec_first:
            return ((len(self.page_photos) + cols - 1) // cols) * self.tile_h + 16
        tops = self._sec_tops(cols)
        last = len(self.page_photos) - self._sec_first[-1]
        return 4 + tops[-1] + self._sec_h + ((last + cols - 1) // cols) * self.tile_h + 16

    def _index_near_y(self, y: float) -> int:
        """Première photo de la rangée située à l'ordonnée `y` du canevas (bornée à la page)."""
        n = len(self.page_photos)
        if n == 0:
            return 0
        cols = self._columns()
        if not self._sec_first:
            return min(n - 1, max(0, int(y // max(1, self.tile_h)) * cols))
        tops = self._sec_tops(cols)
        s = max(0, bisect.bisect_right(tops, y - 4) - 1)
        first = self._sec_first[s]
        end = self._sec_first[s + 1] if s + 1 < len(self._sec_first) else n
        row = int(max(0, y - 4 - tops[s] - self._sec_h) // max(1, self.tile_h))
        return min(end - 1, first + row * cols)

    def _draw_section_headers(self, start: int = 0) -> None:
        cols = self._columns()
        tops = self._sec_tops(cols)
        x = self._grid_margin(cols) + px(8)
        for s in range(start, len(self._sec_first)):
            self.canvas.create_text(x, 4 + tops[s] + px(16), text=self._sec_label[s], anchor="nw",
                                    font=self.fonts["h2"], fill=COLORS["text"], tags=("sechead",))

    def toggle_grid_sections(self) -> None:
        self.settings.grid_sections = bool(self.sections_var.get())
        self.settings.save()
        if self.page_photos and self.view.kind != "timeline":
            y = self.canvas.yview()[0]
            self._layout()
            self.canvas.yview_moveto(y)

    def _layout(self) -> None:
        """Dessine (ou redessine) toutes les vignettes de la page."""
        if getattr(self, "legend_bar", None) is not None and self.legend_bar.winfo_ismapped():
            self._draw_tile_legend()
        self._layout_job = None
        self.canvas.delete("all")
        self._hot = {}
        self._cap_hide = self._caption_mode()
        self.tile_h = self.thumb + 12 + self._caption_height(self._cap_hide)
        self._update_common_label()
        self._compute_sections()
        if not self.page_photos:
            return
        if self._sec_first:
            self._draw_section_headers()
        for i, p in enumerate(self.page_photos):
            if self.view.kind == "timeline":
                self._draw_period(i, self.periods[i])
            else:
                self._draw_tile(i, p)
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), self._content_height()))
        if self._continuous():
            self.root.after_idle(self._request_visible)

    def _truncate(self, text: str, font, width: int) -> str:
        if font.measure(text) <= width:
            return text
        ell = "…"
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.measure(text[:mid] + ell) <= width:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo] + ell

    def _draw_tile(self, i: int, p: Photo) -> None:
        c = self.canvas
        x, y = self._tile_origin(i)
        tag = f"t{i}"
        state = self.tile_images.get(i)
        look = self._tile_look(i)
        c.create_image(x, y, image=self.card_image(look), anchor="nw", tags=(tag, f"bg{i}"))
        # Zone de la miniature : carré neutre, photo centrée (proportions respectées)
        wx, wy = x + (self.tile_w - self.thumb) // 2, y + 12
        cx, cy = wx + self.thumb // 2, wy + self.thumb // 2
        c.create_image(wx, wy, image=self.well_image(), anchor="nw", tags=(tag,))
        img_box = (wx, wy, wx + self.thumb, wy + self.thumb)
        if isinstance(state, dict) and state.get("img") is not None:
            c.create_image(cx, cy, image=state["img"], anchor="center", tags=(tag,))
            iw, ih = state.get("size", (self.thumb, self.thumb))
            img_box = (cx - iw // 2, cy - ih // 2, cx + iw // 2, cy + ih // 2)
        else:
            icon, label = "photos", ""
            if isinstance(state, dict):
                icon, label = {"video": ("video", "Vidéo"), "raw": ("image_off", "RAW sans aperçu"),
                               "missing": ("image_off", "Image introuvable"),
                               "error": ("warning", "Image illisible")}.get(state.get("status", ""),
                                                                            ("image_off", "Aucun aperçu"))
            c.create_image(cx, cy - (10 if label else 0), image=self.icons.get(icon, 32, "faint"), tags=(tag,))
            if label:
                c.create_text(cx, cy + 20, text=label, fill=COLORS["muted"], font=self.font_small,
                              justify="center", tags=(tag,))
        bx0, by0, bx1, by1 = img_box
        # Pastilles (2.15) : case de sélection (haut gauche, au survol ou en sélection), note (haut droite),
        # format VIDÉO / RAW / RAW+JPG et position GPS (bas gauche), favori (bas droite, cliquable au survol)
        hot = []
        hover = (i == self.hover_index)
        ph = max(20, self.font_badge.metrics("linespace") + 4)        # hauteur des pastilles (2.9.1)
        selected = bool(self.selection) and self.is_selected(p)
        if selected:
            c.create_image(bx0 + px(4), by0 + px(4), image=self.badge_check(), anchor="nw", tags=(tag,))
        elif hover or self.selection:
            c.create_image(bx0 + px(4), by0 + px(4), image=self.badge_uncheck(), anchor="nw", tags=(tag,))
        if selected or hover or self.selection:
            hot.append((bx0, by0, bx0 + px(34), by0 + px(34), "check"))
        if p.rating:
            stars = "★" * min(p.rating, 5)
            w = self.font_small.measure(stars) + 14
            sh = max(ph, self.font_small.metrics("linespace") + 4)
            c.create_image(bx1 - 6, by0 + 6, image=self.pill_image(w, sh), anchor="ne", tags=(tag,))
            c.create_text(bx1 - 6 - w // 2, by0 + 6 + sh // 2, text=stars, fill=COLORS["star"], font=self.font_small,
                          tags=(tag,))
        lx = bx0 + 6
        ly = by1 - 6 - ph
        fmt = "VIDÉO" if p.is_video else self._format_badge(p)
        if fmt:
            icon_w = 18 if p.is_video else 0
            w = self.font_badge.measure(fmt) + 16 + icon_w
            c.create_image(lx, ly, image=self.pill_image(w, ph), anchor="nw", tags=(tag,))
            if p.is_video:
                c.create_image(lx + 11, ly + ph // 2, image=self.icons.get("play", 10, "white"), tags=(tag,))
            c.create_text(lx + 8 + icon_w, ly + ph // 2, text=fmt, fill=COLORS["on_overlay"], font=self.font_badge, anchor="w",
                          tags=(tag,))
            lx += w + 4
        has_gps = self._has_gps(p)
        if hover or has_gps:
            label = "M" if hover else ""
            w = ph + (self.font_badge.measure(label) + 6 if label else 0)
            col = COLORS["accent_fill"] if hover else COLORS["overlay"]
            c.create_image(lx, ly, image=self.pill_image(w, ph, col, 210 if hover else 170), anchor="nw", tags=(tag,))
            c.create_image(lx + ph // 2, ly + ph // 2, image=self.icons.get("pin", 11, "white"), tags=(tag,))
            if label:
                c.create_text(lx + ph - 2, ly + ph // 2, text=label, fill=COLORS["on_overlay"], font=self.font_badge, anchor="w",
                              tags=(tag,))
            if hover:
                hot.append((lx - 2, ly - 2, lx + w + 2, ly + ph + 2, "map"))
        fav = self.is_favorite(p)
        if fav or hover:
            c.create_image(bx1 - px(4), by1 - px(4), image=self.badge_image("heart_fill" if fav else "heart",
                                                                            "favorite" if fav else "muted"),
                           anchor="se", tags=(tag,))
            if hover:
                hot.append((bx1 - px(32), by1 - px(32), bx1, by1, "fav"))
        self._hot[i] = hot
        if isinstance(state, dict) and state.get("exists") is False:
            text = "Fichier introuvable"
            w = self.font_badge.measure(text) + 34
            mh = max(22, ph + 2)
            my = wy + self.thumb // 2 + mh // 2
            c.create_image(cx, my, image=self.pill_image(w, mh, COLORS["missing"], 235), anchor="s", tags=(tag,))
            c.create_image(cx - w // 2 + 14, my - mh // 2, image=self.icons.get("warning", 12, "white"), tags=(tag,))
            c.create_text(cx - w // 2 + 24, my - mh // 2, text=text, fill=COLORS["on_overlay"], font=self.font_badge, anchor="w",
                          tags=(tag,))
        # Légende (2.9.1, allégée en 2.15) : titre, date, fichier ; les lignes communes à toute la vue sont omises
        text_w = self.tile_w - 28
        ty = wy + self.thumb + px(8)
        hide = self._cap_hide
        third = p.filename if (p.filename and p.label != p.filename) else ""
        if p.source == "folder" and p.size:
            third = (third + "  ·  " if third else "") + format_size(p.size)
        if self.view.kind == "history" and p.folder:
            third = (third + "  ·  " if third else "") + p.folder
        if "label" not in hide:
            c.create_text(x + 14, ty, text=self._truncate(p.label, self.font, text_w), anchor="nw",
                          fill=COLORS["text"], font=self.font, tags=(tag,))
            ty += self.font.metrics("linespace") + px(2)
        lines = []
        if "date" not in hide:
            lines.append(format_date(p.date, with_time=False) if p.date is not None else "")
        lines.append(third)
        l2 = self.font_small.metrics("linespace")
        for k, line in enumerate(lines):
            if line:
                c.create_text(x + 14, ty + k * l2, text=self._truncate(line, self.font_small, text_w),
                              anchor="nw", fill=COLORS["muted"], font=self.font_small, tags=(tag,))

    def _format_badge(self, p: Photo) -> str:
        """« RAW », « RAW+JPG » (original RAW et version JPEG dans la bibliothèque), ou rien."""
        img, orig = file_ext(p.image_path), file_ext(p.original_path)
        if orig in RAW_EXTS and img and img not in RAW_EXTS:
            return "RAW+JPG" if img in (".jpg", ".jpeg") else f"RAW+{img[1:].upper()}"
        if img in RAW_EXTS or orig in RAW_EXTS:
            return "RAW"
        return ""

    def _gps_keys(self) -> set:
        """Clés des photos géolocalisées (index des métadonnées, et base Photos) ; relu si l'index change."""
        if self.mode == MODE_COLLECTIONS or self.photos is None:
            return set()
        path = self.meta_path()
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = None
        cache = self._gps_cache
        if cache is not None and cache[0] == path and cache[1] == mtime:
            return cache[2]
        keys: set = set()
        if mtime is not None:
            try:
                con = self.meta_index().connect()
                keys = {r[0] for r in con.execute("SELECT key FROM photo_meta WHERE gps_lat IS NOT NULL")}
                con.close()
            except sqlite3.Error:
                keys = set()
        if self.mode == MODE_LIBRARY:
            keys |= {k for k, *_rest in self.library_gps()}
        self._gps_cache = (path, mtime, keys)
        return keys

    def _has_gps(self, p: Photo) -> bool:
        try:
            return self.meta_key(p) in self._gps_keys()
        except (sqlite3.Error, OSError, AttributeError):
            return False

    def _redraw_tile(self, i: int) -> None:
        if 0 <= i < len(self.page_photos):
            self.canvas.delete(f"t{i}")
            if self.view.kind == "timeline":
                if i < len(self.periods):
                    self._draw_period(i, self.periods[i])
            else:
                self._draw_tile(i, self.page_photos[i])

    def _show_grid_message(self, text: str, color: Optional[str] = None) -> None:
        color = color or COLORS["muted"]
        self._last_grid_msg = (text, color)
        self.canvas.delete("all")
        if not text:
            return
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 300)
        icon = "warning" if color == COLORS["missing"] else ("photos" if color == COLORS["muted"] else "library")
        self.canvas.create_image(w // 2, h // 2 - 92, image=self.icons.get(icon, 48, "faint" if icon != "warning"
                                                                            else "missing"), tags=("msgicon",))
        self.canvas.create_text(w // 2, h // 2 - 52, text=text, fill=color, font=self.font_big, anchor="n",
                                justify="center", width=min(w - 80, 640), tags=("msg",))
        self.canvas.configure(scrollregion=(0, 0, w, h))

    def _on_canvas_resize(self, _event=None) -> None:
        if self._layout_job:
            self.root.after_cancel(self._layout_job)
        if self.page_photos:
            self._layout_job = self.root.after(80, self._layout)
        else:
            msg = self.canvas.find_withtag("msg")
            if msg:
                w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
                self.canvas.coords(msg[0], w // 2, h // 2 - 52)
                self.canvas.itemconfigure(msg[0], width=min(w - 80, 640))
                for item in self.canvas.find_withtag("msgicon"):
                    self.canvas.coords(item, w // 2, h // 2 - 92)

    def _index_at(self, event) -> Optional[int]:
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        cols = self._columns()
        margin = self._grid_margin(cols)
        col = int((x - margin) // self.tile_w)
        if col < 0 or col >= cols:
            return None
        if self._sec_first:                     # V3 : grille coupée par des en-têtes de période
            tops = self._sec_tops(cols)
            s = bisect.bisect_right(tops, y - 4) - 1
            if s < 0:
                return None
            r = y - 4 - tops[s] - self._sec_h
            if r < 0:
                return None
            end = self._sec_first[s + 1] if s + 1 < len(self._sec_first) else len(self.page_photos)
            i = self._sec_first[s] + int(r // self.tile_h) * cols + col
            return i if i < end else None
        row = int((y - 4) // self.tile_h)
        if row < 0:
            return None
        i = row * cols + col
        return i if i < len(self.page_photos) else None

    # -- bulle d'informations au survol d'une vignette (2.9.1) -------------------------------------
    TILE_TIP_DELAY = 650

    def _hide_tile_tip(self, _event=None) -> None:
        if self._tip_job is not None:
            self.root.after_cancel(self._tip_job)
            self._tip_job = None
        if self._tile_tip is not None:
            try:
                self._tile_tip.destroy()
            except tk.TclError:
                pass
            self._tile_tip = None

    def _tile_tip_lines(self, i: int) -> list[tuple[str, str, str]]:
        """Lignes de la bulle : (texte, police, couleur)."""
        p = self.page_photos[i]
        lines = [(p.label or p.filename or "—", "bold", "text")]
        if p.date is not None:
            lines.append((format_date(p.date), "base", "text"))
        if p.source == "folder":
            lines.append((safe_text(p.image_path), "small", "muted"))
            if p.size:
                lines.append((format_size(p.size), "small", "muted"))
        else:
            if p.filename and p.filename != p.label:
                lines.append((f"Fichier : {p.filename}", "base", "text"))
            if p.event_name:
                lines.append((f"Événement : {p.event_name}", "base", "text"))
            if self.view.kind == "history" and p.folder:
                lines.append((f"Bibliothèque : {p.folder}", "base", "text"))
        if p.rating:
            lines.append(("Note : " + "★" * min(p.rating, 5) + "☆" * (5 - min(p.rating, 5)), "base", "star"))
        if p.is_video:
            lines.append(("Vidéo", "base", "muted"))
        for part in self._annotation_parts(p):
            lines.append((part, "base", "accent"))
        comment = (p.comment or "").strip() if p.source != "folder" else ""
        if comment and comment != p.caption:
            short = comment if len(comment) <= 320 else comment[:318].rstrip() + "…"
            lines.append((f"Commentaire : {short}", "small", "muted"))
        state = self.tile_images.get(i)
        if isinstance(state, dict) and state.get("exists") is False:
            lines.append(("⚠ Fichier introuvable sur le disque", "base", "missing"))
        fmt = self._format_badge(p)
        if fmt:
            lines.append((f"Format : {fmt}", "small", "muted"))
        lines.append(("M : sur la carte  ·  Espace : aperçu  ·  F : favori  ·  clic droit : plus", "small", "accent"))
        return lines

    def _show_tile_tip(self, i: int) -> None:
        self._tip_job = None
        if (i != self.hover_index or self.view.kind == "timeline" or i >= len(self.page_photos)
                or self.page_photos[i] is None or not self.canvas.winfo_viewable()):
            return
        fonts = {"bold": self.font_bold, "base": self.font, "small": self.font_small}
        tip = tk.Toplevel(self.root)
        tip.wm_overrideredirect(True)
        try:
            tip.attributes("-topmost", True)
        except tk.TclError:
            pass
        box = tk.Frame(tip, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["card_border"],
                       padx=px(12), pady=px(8))
        box.pack()
        for text, font, color in self._tile_tip_lines(i):
            tk.Label(box, text=text, font=fonts[font], fg=COLORS[color], bg=COLORS["panel"], justify="left",
                     anchor="w", wraplength=px(440)).pack(anchor="w", fill="x")
        tip.update_idletasks()
        w, h = tip.winfo_reqwidth(), tip.winfo_reqheight()
        sw, sh = tip.winfo_screenwidth(), tip.winfo_screenheight()
        mx, my = self.root.winfo_pointerxy()
        x = mx + px(18) if mx + px(18) + w < sw else max(0, mx - px(12) - w)
        y = my + px(20) if my + px(20) + h < sh else max(0, my - px(12) - h)
        tip.geometry(f"+{x}+{y}")
        tip.bind("<Enter>", self._hide_tile_tip)
        self._tile_tip = tip

    def _set_hover(self, i: Optional[int]) -> None:
        if i == self.hover_index:
            return
        self._hide_tile_tip()
        old = self.hover_index
        self.hover_index = i
        if self.view.kind != "timeline":
            for k in (old, i):
                if k is not None:
                    self._redraw_tile(k)
        else:
            if old is not None:
                self.canvas.itemconfigure(f"bg{old}", image=self.card_image(self._tile_look(old)))
            if i is not None:
                self.canvas.itemconfigure(f"bg{i}", image=self.card_image(self._tile_look(i)))
        if i is not None:
            if self.view.kind == "timeline":
                per = self.periods[i] if i < len(self.periods) else None
                if per is not None:
                    hint = {"year": "clic : afficher les mois", "month": "clic : afficher les jours",
                            "day": "clic : afficher les photos", "unknown": "clic : afficher ces photos"}.get(per.level, "")
                    txt = per.label + ("" if per.level == "gap" else f"   ·   {plural(per.count, 'photo')}")
                    if hint and per.count:
                        txt += f"   ·   {hint}"
                    self.status_var.set(txt)
                self.canvas.configure(cursor="hand2" if per is not None and per.count else "")
                return
            p = self.page_photos[i]
            if p.source == "folder":
                parts = [safe_text(p.image_path), format_size(p.size)]
                if p.date is not None:
                    parts.append(format_date(p.date))
                state = self.tile_images.get(i)
                if isinstance(state, dict) and state.get("status") == "error":
                    parts.append("⚠ image illisible")
                parts += self._annotation_parts(p)
                parts.append(self.HOVER_KEYS)
                self.status_var.set("   ·   ".join(parts))
                self.canvas.configure(cursor="hand2")
                return
            parts = [p.filename]
            if p.caption and p.caption != os.path.splitext(p.filename)[0]:
                parts.append(f"« {p.caption} »")
            if p.date is not None:
                parts.append(format_date(p.date))
            if p.event_name:
                parts.append(f"Événement : {p.event_name}")
            if self.view.kind == "history" and p.folder:
                parts.append(f"Bibliothèque : {p.folder}")
            state = self.tile_images.get(i)
            if isinstance(state, dict) and state.get("exists") is False:
                parts.append("⚠ fichier introuvable")
            parts += self._annotation_parts(p)
            parts.append(self.HOVER_KEYS)
            self.status_var.set("   ·   ".join(parts))
        self.canvas.configure(cursor="hand2" if i is not None else "")

    HOVER_KEYS = "M : photos proches sur la carte   ·   Espace : aperçu plein écran   ·   F : favori"
    HOT_HELP = {"check": "Case : sélectionner ou désélectionner cette photo (comme Ctrl+clic)",
                "fav": "Cœur : ajouter cette photo aux favoris d'iphotor, ou l'en retirer (touche F)",
                "map": "📍 M : ouvrir la carte sur les photos prises près de celle-ci (touche M)"}

    def show_tile_legend(self, on: bool) -> None:
        self.settings.tile_legend = bool(on)
        self.settings.save()
        self.legend_var.set(bool(on))
        if on:
            if not self.legend_bar.winfo_ismapped():
                self.legend_bar.pack(side="top", fill="x", before=self.grid_frame, padx=(SPACE_XL, SPACE_L))
            self._draw_tile_legend()
        else:
            self.legend_bar.pack_forget()
            self._set_status("Légende masquée — Affichage › Légende des pastilles des vignettes pour la retrouver.")

    def _draw_tile_legend(self) -> None:
        """Pastilles réelles suivies de leur sens, sur une ou plusieurs lignes selon la largeur."""
        c = self.legend_bar
        c.delete("all")
        width = max(200, c.winfo_width())
        fb, fs = self.font_badge, self.font_small
        ph = max(20, fb.metrics("linespace") + 4)
        row_h = max(self.badge_size(), ph) + px(8)

        def pill(text, color=COLORS["overlay"], alpha=170, pin=False):
            def draw(x, y):
                w = (ph if pin else 0) + (fb.measure(text) + (6 if pin else 16) if text else 0)
                w = max(w, ph)
                c.create_image(x, y, image=self.pill_image(w, ph, color, alpha), anchor="w")
                tx = x + 8
                if pin:
                    c.create_image(x + ph // 2, y, image=self.icons.get("pin", 11, "white"))
                    tx = x + ph - 2
                if text:
                    c.create_text(tx, y, text=text, fill=COLORS["star"] if text.startswith("★") else COLORS["on_overlay"],
                                  font=fb, anchor="w")
                return w
            return draw

        def image(img):
            def draw(x, y):
                c.create_image(x, y, image=img, anchor="w")
                return img.width()          # V3 : largeur réelle (pastilles à l'échelle de l'écran)
            return draw
        items = [(image(self.badge_uncheck()), "sélectionner"),
                 (image(self.badge_check()), "sélectionnée"),
                 (image(self.badge_image("heart", "muted")), "ajouter aux favoris (F)"),
                 (image(self.badge_image("heart_fill", "favorite")), "favori"),
                 (pill("M", COLORS["accent_fill"], 210, pin=True), "photos proches sur la carte (M)"),
                 (pill("", pin=True), "géolocalisée"),
                 (pill("RAW+JPG"), "format : RAW, RAW+JPG, VIDÉO"),
                 (pill("★★★"), "note"),
                 (None, "Espace : aperçu plein écran")]
        x, y = 0, row_h // 2
        title = "Sur les vignettes :"
        c.create_text(x, y, text=title, font=self.font_bold, fill=COLORS["text"], anchor="w")
        x += self.font_bold.measure(title) + px(12)
        close_w = fs.measure("Masquer ×") + px(12)
        for draw, text in items:
            need = (self.badge_size() + px(8) if draw else 0) + fs.measure(text) + px(18)
            if x + need > width - close_w and x > 0:
                x, y = px(12), y + row_h
            if draw is not None:
                x += draw(x, y) + px(6)
            c.create_text(x, y, text=text, font=fs, fill=COLORS["muted"], anchor="w")
            x += fs.measure(text) + px(18)
        c.create_text(width - 2, row_h // 2, text="Masquer ×", font=fs, fill=COLORS["accent"], anchor="e",
                      tags=("close",))
        h = y + row_h // 2 + px(4)
        if int(c.cget("height")) != h:
            c.configure(height=h)

    def _tile_look(self, i: int) -> str:
        if self.current_index == self.page_no * PAGE_SIZE + i:
            look = "current"
        else:
            look = "hover" if self.hover_index == i else "normal"
        if (self.selection and self.view.kind != "timeline" and 0 <= i < len(self.page_photos)
                and self.page_photos[i] is not None and self.is_selected(self.page_photos[i])):
            look = "sel_" + look
        return look

    def _annotation_parts(self, p: Photo) -> list[str]:
        parts = ["♥ favori"] if self.is_favorite(p) else []
        tags = self.tags_of(p)
        if tags:
            parts.append("Tags : " + ", ".join(tags))
        return parts

    def _on_canvas_motion(self, event) -> None:
        i = self._index_at(event)
        if i != self.hover_index:
            self._hot_zone = None
            self._set_hover(i)
            self._tile_status = self.status_var.get()
            if i is not None and self.view.kind != "timeline":       # bulle seulement à la souris (2.9.1)
                self._tip_job = self.root.after(self.TILE_TIP_DELAY, lambda k=i: self._show_tile_tip(k))
        self._hot_hint(i, event)

    def _hot_hint(self, i: Optional[int], event) -> None:
        """Survol d'une pastille cliquable : son rôle dans la barre d'état (2.15.1)."""
        zone = None
        if i is not None:
            cx, cy = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
            zone = next((a for x0, y0, x1, y1, a in self._hot.get(i, ()) if x0 <= cx <= x1 and y0 <= cy <= y1),
                        None)
        if zone == getattr(self, "_hot_zone", None):
            return
        self._hot_zone = zone
        if zone is not None:
            self._hide_tile_tip()
            self.status_var.set(self.HOT_HELP[zone])
        elif i is not None:
            self.status_var.set(getattr(self, "_tile_status", ""))

    def _on_canvas_click(self, event) -> None:
        self._hide_tile_tip()
        i = self._index_at(event)
        if i is None:
            return
        if self.view.kind == "timeline":
            if i < len(self.periods):
                self.open_period(self.periods[i])
            return
        cx, cy = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        for x0, y0, x1, y1, action in self._hot.get(i, ()):
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                p = self.page_photos[i]
                if action == "check":
                    self.toggle_select(i)
                elif action == "fav":
                    self.toggle_favorite(p)
                    self._redraw_tile(i)
                elif action == "map":
                    self.map_around(p)
                return
        if event.state & 0x0004:          # Ctrl+clic : (dé)sélectionner
            self.toggle_select(i)
            return
        if event.state & 0x0001:          # Maj+clic : sélectionner une plage
            self.select_range(i)
            return
        if self.view.kind == "history" and not self._history_click(self.page_photos[i]):
            return
        self._sel_anchor = self.page_no * PAGE_SIZE + i
        self.open_viewer(self.page_no * PAGE_SIZE + i)

    def _poll_thumbnails(self) -> None:
        processed = 0
        try:
            while processed < 40:
                gen, index, _pid, img, exists, status = self.loader.results.get_nowait()
                processed += 1
                if gen != self.generation:
                    continue   # résultat d'une page qui n'est plus affichée
                tkimg = ImageTk.PhotoImage(self.rounded_thumbnail(img)) if img is not None else None
                self.tile_images[index] = {"img": tkimg, "exists": exists, "status": status,
                                           "size": img.size if img is not None else None}
                self._redraw_tile(index)
        except queue.Empty:
            pass
        self.root.after(30 if processed else 60, self._poll_thumbnails)

    # -- visionneuse -------------------------------------------------------------
    def open_viewer(self, absolute_index: int) -> None:
        if self.photos is None or self.view.kind == "timeline":
            return
        if self.view_ids is None:
            try:
                self.view_ids = self.photos.ids(self.view)
            except sqlite3.Error as exc:
                messagebox.showerror("Erreur", f"Lecture de l'index impossible : {exc}", parent=self.root)
                return
        if self.viewer is None or not self.viewer.win.winfo_exists():
            self.viewer = PhotoViewer(self)
        self.viewer.show(self.view_ids, absolute_index)

    def sync_page_to_index(self, absolute_index: int) -> None:
        """Garde la grille alignée sur la photo affichée dans la visionneuse."""
        page = absolute_index // PAGE_SIZE
        old = self.current_index
        self.current_index = absolute_index
        if self._continuous():
            while len(self.page_photos) <= absolute_index < self.total:
                n = len(self.page_photos)
                self._load_more()
                if len(self.page_photos) == n:
                    break
            for idx in (old, absolute_index):
                if idx is not None and idx < len(self.page_photos):
                    self._redraw_tile(idx)
            if self.page_photos and absolute_index < len(self.page_photos):
                y = self._tile_origin(absolute_index)[1]
                top, height = self.canvas.canvasy(0), self.canvas.winfo_height()
                if y < top or y + self.tile_h > top + height:
                    self.canvas.yview_moveto(max(0.0, (y - height / 3) / self._content_height()))
                    self._request_visible()
            return
        if page != self.page_no and 0 <= page < self.page_count():
            self.page_no = page
            self.load_page()
            return
        for idx in (old, absolute_index):     # met en évidence la photo affichée dans la visionneuse
            if idx is not None and idx // PAGE_SIZE == self.page_no:
                self._redraw_tile(idx - self.page_no * PAGE_SIZE)

    def viewer_closed(self) -> None:
        old, self.current_index = self.current_index, None
        if old is not None and old // PAGE_SIZE == self.page_no:
            self._redraw_tile(old - self.page_no * PAGE_SIZE)

    # -- recherche ---------------------------------------------------------------
    def _search_view(self) -> View:
        q = self.search_var.get().strip()
        if self.scope_var.get() == "Album sélectionné" and self.current_album_id is not None:
            a = self.albums.get(self.current_album_id)
            return View("search", album_id=self.current_album_id, query=q,
                        title=f"Recherche « {q} » dans {a.name if a else 'l’album'}")
        return View("search", query=q, title=f"Recherche « {q} » dans toute la photothèque")

    def do_search(self) -> None:
        self.leave_home()
        if self.mode == MODE_FOLDER and self._tag_query(self.search_var.get()) is not None:
            tagq = self._tag_query(self.search_var.get())
            if self._pick_tag() is None and tagq:
                self.search_tag(tagq)
            return
        if self.mode == MODE_FOLDER:
            self._folder_search()
            return
        if self.mode == MODE_COLLECTIONS:
            self._collection_search()
            return
        if self.photos is None:
            return
        tagq = self._tag_query(self.search_var.get())
        if tagq is not None:
            if self._pick_tag() is None and tagq:
                self.search_tag(tagq)
            return
        q = self.search_var.get().strip()
        if not q:
            self.clear_search()
            return
        if self.scope_var.get() == "Album sélectionné" and self.current_album_id is None:
            messagebox.showinfo("Recherche",
                                "Aucun album n'est sélectionné : la recherche porte sur toute la photothèque.",
                                parent=self.root)
        view = self._search_view()
        t = self.tree
        if t.exists("search"):
            t.delete("search")
        n_photos = self.photos.count(view)
        t.insert("", 0, iid="search", text=f" Résultats : « {q} »", values=(format_count(n_photos),),
                 tags=("section",), open=True, image=self.icons.get("search", 16, "accent"))
        found = self.albums.search(q)
        for a in found:
            kind = {KIND_FOLDER: "folder", KIND_EVENT: "event", KIND_SMART: "smart"}.get(a.kind, "album")
            label = " " + a.name
            path = self.albums.path_label(a)
            if path:
                label += f"   ({path})"
            elif a.kind == KIND_EVENT and a.year:
                label += f"   ({a.year})"
            t.insert("search", "end", iid=f"s:a:{a.id}", text=label, values=(format_count(a.photo_count),),
                     image=self.icons.get(kind, 16))
        self._set_status(f"Recherche « {q} » : {plural(n_photos, 'photo')}, "
                         f"{plural(len(found), 'album ou événement', 'albums ou événements')} trouvés.")
        self._regroup_sidebar(t)
        t.see("search")
        t.selection_set("search")   # déclenche set_view via _on_tree_select

    def clear_search(self) -> None:
        self.search_var.set("")
        if self.mode == MODE_FOLDER:
            self._folder_search()
            return
        if self.mode == MODE_COLLECTIONS:
            self._collection_search()
            return
        if self.tree.exists("search"):
            self.tree.delete("search")
            self._regroup_sidebar(self.tree)
            if self.tree.exists("all"):
                self.tree.selection_set("all")

    # -- favoris et tags -----------------------------------------------------------
    def _collection_search(self) -> None:
        b = self.coll_browser
        if b is None or self.view.kind != "valbum":
            return
        b.query = self.search_var.get().strip()
        b.refresh()
        self.set_view(self.view)

    def _scope(self) -> str:
        return FILES_SCOPE if self.mode in (MODE_FOLDER, MODE_COLLECTIONS) else library_scope(self.library.root)

    def _key(self, p: Photo) -> tuple[str, str]:
        if p.ref:
            return p.ref
        return photo_scope_key(p, self.library.root)

    def is_favorite(self, p: Photo) -> bool:
        try:
            return self.annotations.is_favorite(*self._key(p))
        except (sqlite3.Error, OSError):
            return False

    def tags_of(self, p: Photo) -> list[str]:
        try:
            return self.annotations.tags_of(*self._key(p))
        except (sqlite3.Error, OSError):
            return []

    def _annotation_error(self, exc: Exception, parent=None) -> None:
        messagebox.showerror("Favoris et tags",
                             f"Enregistrement impossible dans {ANNOTATIONS_PATH} :\n{exc}",
                             parent=parent or self.root)

    def toggle_favorite(self, p: Photo, parent=None) -> None:
        on = not self.is_favorite(p)
        try:
            self.annotations.set_favorite(*self._key(p), on)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc, parent)
            return
        name = safe_text(p.filename or p.label)
        self._set_status(f"♥ {name} ajoutée aux favoris." if on else f"{name} retirée des favoris.")
        self._after_annotation_change()

    def edit_tags(self, p: Photo, parent=None) -> None:
        scope, key = self._key(p)
        try:
            current = self.annotations.tags_of(scope, key)
            known = self.annotations.all_tags(scope)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc, parent)
            return
        dlg = TagDialog(self, parent or self.root, p, current, known)
        if dlg.result is None:
            return
        try:
            self.annotations.set_tags(scope, key, dlg.result)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc, parent)
            return
        tags = self.annotations.tags_of(scope, key)
        self._set_status(f"Tags de {safe_text(p.filename or p.label)} : " + (", ".join(tags) if tags else "aucun"))
        self._after_annotation_change()

    def _annotation_keys(self, sel) -> set[str]:
        scope = self._scope()
        if sel == "fav":
            return self.annotations.favorites(scope)
        return self.annotations.keys_with_tag(scope, sel[1])

    @staticmethod
    def _annotation_title(sel) -> str:
        return "Mes favoris" if sel == "fav" else f"Tag : {sel[1]}"

    def _show_annotation_view(self, sel) -> None:
        """Affiche les favoris (sel = "fav") ou les photos d'un tag (sel = ("tag", nom))."""
        self._annot_sel = sel
        self.current_album_id = None
        try:
            keys = self._annotation_keys(sel)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc)
            return
        empty = ("Aucune photo dans vos favoris.\nClic droit sur une photo › « Ajouter aux favoris »."
                 if sel == "fav" else "Aucune photo n'a ce tag.")
        if self.mode == MODE_FOLDER:
            f = self.folder
            f.subdir = None
            f.only = keys
            f.only_title = self._annotation_title(sel)
            f.refresh()
            self.photos = f
            self.set_view(self._folder_view(), message="" if f.count() else empty)
        else:
            view = View("keys", keys=tuple(sorted(keys)), title=self._annotation_title(sel))
            self.set_view(view, message=empty if not keys else "")

    def _annotation_count(self, keys: set[str]) -> int:
        if not keys:
            return 0
        if self.mode == MODE_FOLDER:
            return sum(1 for p in self.folder.photos if path_key(p.image_path) in keys)
        try:
            return self.photos.count(View("keys", keys=tuple(keys)))
        except sqlite3.Error:
            return 0

    def _refresh_annotations_tree(self) -> None:
        """(Re)crée les entrées « Mes favoris » et « Tags » de l'arborescence du mode courant."""
        if self.mode == MODE_FOLDER:
            t = self.ftree
            if not self.folder.root or not t.exists("f:"):
                return
            pos = 1
        else:
            t = self.tree
            if self.photos is None or not t.exists("all"):
                return
            pos = t.index("all") + 1
        scope = self._scope()
        try:
            favs = self.annotations.favorites(scope)
            tags = self.annotations.all_tags(scope)
            tag_keys = [self.annotations.keys_with_tag(scope, tg) for tg in tags]
        except (sqlite3.Error, OSError):
            return
        sel = t.selection()
        was_open = t.exists("sec:tags") and t.item("sec:tags", "open")
        for iid in ("timeline", "fav", "sec:tags"):
            if t.exists(iid):
                t.delete(iid)
        t.insert("", pos, iid="timeline", text=" Chronologie", values=("",), tags=("section",),
                 image=self.icons.get("event", 16, "accent"))
        pos += 1
        if self.mode == MODE_LIBRARY:
            if t.exists("missing"):
                t.delete("missing")
            self.root.after_idle(self._update_missing_bar)
            t.insert("", "end", iid="missing", text=" Fichiers introuvables",
                     values=(format_count(self._missing_count) if self._missing_count is not None else "",),
                     tags=("section",), image=self.icons.get("warning", 16, "missing"))
        t.insert("", pos, iid="fav", text=" Mes favoris", values=(format_count(self._annotation_count(favs)),),
                 tags=("section",), image=self.icons.get("heart", 16, "favorite"))
        self._tag_names = tags
        if tags:
            t.insert("", pos + 1, iid="sec:tags", text=" Tags", values=(format_count(len(tags)),),
                     tags=("section",), open=bool(was_open), image=self.icons.get("tag", 16, "accent"))
            for i, (name, keys) in enumerate(zip(tags, tag_keys)):
                t.insert("sec:tags", "end", iid=f"tag:{i}", text=" " + name, image=self.icons.get("hash", 16),
                         values=(format_count(self._annotation_count(keys)),))
        # Resélectionne l'entrée courante sans recharger la grille.
        target = None
        if self._annot_sel == "fav":
            target = "fav"
        elif isinstance(self._annot_sel, tuple) and self._annot_sel[1] in tags:
            target = f"tag:{tags.index(self._annot_sel[1])}"
        elif sel and t.exists(sel[0]) and sel[0] != "sec:tags" and not sel[0].startswith("tag:"):
            target = sel[0]
        self.refresh_smart_entries()
        self._regroup_sidebar(t)
        self._home_refresh()          # V3 : compteur des favoris du tableau de bord
        if target and t.exists(target):
            self._select_silently(t, target)

    def _select_silently(self, tree, iid: str) -> None:
        self._tree_silent = True
        tree.selection_set(iid)
        tree.focus(iid)
        tree.see(iid)
        self.root.after_idle(lambda: setattr(self, "_tree_silent", False))

    def _after_annotation_change(self) -> None:
        self._refresh_annotations_tree()
        if self._annot_sel is not None and self._annotation_view_active():
            page, y = self.page_no, self.canvas.yview()[0]
            self._show_annotation_view(self._annot_sel)
            page = min(page, self.page_count() - 1)
            if page > 0:
                self.page_no = page
                self.load_page()
            self.canvas.yview_moveto(y)
        elif self.page_photos:
            self._layout()        # met à jour les badges ♥ des vignettes
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.refresh_annotations()

    def _annotation_view_active(self) -> bool:
        if self.mode == MODE_FOLDER:
            return self.folder.only is not None and self.view.kind == "folder"
        return self.view.kind == "keys"

    # -- fichiers sources -------------------------------------------------------------
    def source_file(self, p: Photo, original: bool = False) -> Optional[str]:
        """Fichier à copier ou à analyser : version affichée ou original (lecture seule)."""
        return resolve_photo_file(self.library, p, original)

    # -- presse-papiers ----------------------------------------------------------------
    def copy_image(self, p: Photo, parent=None) -> None:
        parent = parent or self.root
        if p.is_video:
            messagebox.showinfo("Copier l'image", "Les vidéos ne peuvent pas être copiées comme image.\n"
                                "Utilisez « Copier vers un dossier… » pour copier le fichier.", parent=parent)
            return
        path, _origin = self.library.find_display_file(p, for_thumbnail=False)
        if not path:
            messagebox.showwarning("Copier l'image", "Le fichier de cette photo est introuvable sur le disque.",
                                   parent=parent)
            return
        name = safe_text(p.filename or p.label)
        self._set_status(f"Copie de {name} dans le presse-papiers…")

        def work():
            png = image_to_png(path)
            return copy_png_to_clipboard(png), len(png)

        def done(result, error):
            if error is not None:
                detail = "format d'image non reconnu" if "cannot identify image file" in str(error) else str(error)
                self._set_status(f"Copie de l'image impossible : {detail}")
                messagebox.showerror(
                    "Copier l'image",
                    f"Impossible de placer l'image dans le presse-papiers :\n{detail}\n\n"
                    "Installez le paquet wl-clipboard (Wayland) ou xclip (X11), ou utilisez "
                    "« Copier le chemin du fichier ».", parent=parent)
                return
            self._set_status(f"Image copiée dans le presse-papiers : {name} — collez-la avec Ctrl+V "
                             "dans une autre application.")

        self._run_background(work, done)

    def copy_path(self, p: Photo) -> None:
        path = self.source_file(p) or self.library.to_linux(p.image_path)
        self.root.clipboard_clear()
        self.root.clipboard_append(safe_text(path))
        self._set_status(f"Chemin copié : {safe_text(path)}")

    def _run_background(self, work: Callable, done: Callable) -> None:
        """Exécute work() dans un thread puis done(résultat, erreur) dans le thread Tk."""
        box: list = []

        def runner():
            try:
                box.append((work(), None))
            except Exception as exc:
                box.append((None, exc))

        th = threading.Thread(target=runner, daemon=True)
        th.start()

        def poll():
            if box:
                done(*box[0])
            else:
                self.root.after(60, poll)

        self.root.after(60, poll)

    # -- EXIF ---------------------------------------------------------------------------
    def show_exif(self, p: Photo, parent=None) -> None:
        parent = parent or self.root
        path = self.source_file(p, original=True)
        if not path:
            messagebox.showwarning("Informations EXIF", "Le fichier de cette photo est introuvable sur le disque.",
                                   parent=parent)
            return
        self._set_status(f"Lecture des informations de {safe_text(os.path.basename(path))}…")

        def done(data, error):
            if error is not None:
                data = {"summary": [], "groups": [], "gps": None, "error": str(error)}
            if not data.get("gps") and p.source != "folder" and self.mode == MODE_LIBRARY:
                lg = self.photo_library_gps(p.id)    # fichier sans GPS (aperçu iCloud…) : position tenue par Photos
                if lg:
                    data["gps"] = lg
                    data.setdefault("summary", []).append(("Coordonnées GPS (base Photos)", f"{lg[0]:.6f}, {lg[1]:.6f}"))
            self._set_status("")
            ExifDialog(self, parent, p, path, data)

        self._run_background(lambda: read_exif(path), done)

    # -- copie vers un dossier -------------------------------------------------------------
    def _protected_roots(self) -> list[str]:
        roots = {self.library.root}
        for st in self._mode_states.values():
            lib = st.get("library")
            if lib is not None and lib.root:
                roots.add(lib.root)
        if self.folder.root:
            roots.add(self.folder.root)
        return [r for r in roots if r]

    def copy_photo_to(self, p: Photo, parent=None) -> None:
        name = safe_text(p.filename or p.label)
        self._start_copy([(p, "")], f"« {name} »", "1 image" if p.source == "folder" else "1 photo", "", parent)

    def _start_copy(self, items: list[tuple[Photo, str]], what: str, summary: str, subdir_name: str,
                    parent=None) -> None:
        parent = parent or self.root
        if not items:
            messagebox.showinfo("Copier", "Il n'y a aucune photo à copier.", parent=parent)
            return
        is_library = self.mode == MODE_LIBRARY
        dlg = CopyDialog(self, parent, what, summary, subdir_name, is_library)
        opts = dlg.result
        if not opts:
            return
        sub = safe_filename(opts["subdir"]) if opts["subdir"] else ""
        if sub:
            top = unique_path(opts["dest"], sub)
            sub = os.path.basename(top)
            items = [(ph, os.path.join(sub, rel) if rel else sub) for ph, rel in items]
        lib, original = self.library, opts["original"]
        task = CopyTask(items, lambda ph: resolve_photo_file(lib, ph, original), opts["dest"],
                        self._protected_roots(), pattern=opts.get("pattern", ""),
                        convert=opts.get("convert", False), max_side=opts.get("max_side", 0))
        try:
            task.check_destination()
        except OSError as exc:
            messagebox.showerror("Copie impossible", str(exc), parent=parent)
            return
        open_dir = (os.path.join(opts["dest"], sub) if sub else opts["dest"]) if opts["open"] else None
        CopyProgress(self, parent, task, f"Copie de {what}", open_dir)

    def _photos_of_view(self, view: View) -> list[Photo]:
        n = self.photos.count(view)
        return self.photos.page(view, 0, n) if n else []

    def copy_tree_item(self, iid: str) -> None:
        """Copie l'album, l'événement, le dossier ou la liste correspondant à une entrée de l'arborescence."""
        if self.photos is None:
            return
        try:
            spec = self._copy_spec(iid)
        except sqlite3.Error as exc:
            messagebox.showerror("Copier", f"Lecture de l'index impossible : {exc}", parent=self.root)
            return
        if spec is None:
            messagebox.showinfo("Copier", "Sélectionnez d'abord un album, un événement ou un dossier "
                                "dans l'arborescence.", parent=self.root)
            return
        items, what, name = spec
        n = len(items)
        self._start_copy(items, what, plural(n, "photo" if self.mode == MODE_LIBRARY else "image"), name)

    def _copy_spec(self, iid: str) -> Optional[tuple[list[tuple[Photo, str]], str, str]]:
        """(photos avec leur sous-dossier relatif, description, nom du dossier à créer)."""
        if iid == "adv" and self._adv_views.get("adv") is not None:
            v = self._adv_views["adv"]
            if isinstance(v, View):
                return [(p, "") for p in self._photos_of_view(v)], "les résultats de la recherche", "Recherche"
            return ([(p, "") for p in self.folder.photos if path_key(p.image_path) in v[1]],
                    "les résultats de la recherche", "Recherche")
        if self.mode == MODE_FOLDER:
            f = self.folder
            if iid == "fav" or iid.startswith("tag:"):
                sel = "fav" if iid == "fav" else ("tag", self._tag_names[int(iid[4:])])
                keys = self._annotation_keys(sel)
                items = [(p, "") for p in f.photos if path_key(p.image_path) in keys]
                title = self._annotation_title(sel)
                return items, f"« {title} »", "Favoris" if sel == "fav" else sel[1]
            if not iid.startswith("f:"):
                return None
            rel = iid[2:]
            name = rel.rpartition("/")[2] if rel else (os.path.basename(f.root) or "Dossier")
            items = []
            for p in f.photos:
                if rel and not (p.folder == rel or p.folder.startswith(rel + "/")):
                    continue
                sub = p.folder[len(rel):].lstrip("/") if rel else p.folder
                items.append((p, "/".join(safe_filename(x) for x in sub.split("/")) if sub else ""))
            items.sort(key=lambda it: natural_key(f"{it[1]}/{it[0].filename}"))
            return items, f"le dossier « {safe_text(name)} »", safe_text(name)

        am = self.albums
        if iid == "all":
            return [(p, "") for p in self._photos_of_view(View("all"))], "toutes les photos", "Toutes les photos"
        if iid.startswith("d:"):
            key = self._disk_nodes.get(iid)
            if key is None:
                return None
            items = []
            for k, ids in self._disk_dirs.items():
                if k[:len(key)] == key:
                    sub = "/".join(safe_filename(x) for x in k[len(key):])
                    items += [(p, sub) for p in self._photos_of_view(View("ids", ids=tuple(ids)))]
            return items, f"le dossier « {safe_text(key[-1])} »", safe_text(key[-1])
        if iid.startswith(("ty:", "tm:")) or iid == "tu":
            view = self._branch_view(iid)
            return ([(p, "") for p in self._photos_of_view(view)], f"« {view.title} »",
                    view.title.replace(" : ", " "))
        if iid == "fav" or iid.startswith("tag:"):
            sel = "fav" if iid == "fav" else ("tag", self._tag_names[int(iid[4:])])
            view = View("keys", keys=tuple(self._annotation_keys(sel)))
            title = self._annotation_title(sel)
            return ([(p, "") for p in self._photos_of_view(view)], f"« {title} »",
                    "Favoris" if sel == "fav" else sel[1])
        if iid == "search":
            view = self._search_view()
            return [(p, "") for p in self._photos_of_view(view)], "les résultats de la recherche", view.title
        if iid.startswith("y:"):
            ys = iid[2:]
            year = None if ys == "none" else int(ys)
            items = []
            for y, events in am.events_by_year():
                if y == year:
                    for e in events:
                        items += [(p, safe_filename(e.name)) for p in self._photos_of_view(View("album", album_id=e.id))]
            label = f"Événements {ys}" if year is not None else "Événements sans date"
            return items, f"les événements de {ys}" if year is not None else "les événements sans date", label
        album_id = self._album_from_iid(iid)
        a = am.get(album_id) if album_id is not None else None
        if a is None:
            return None
        if a.kind == KIND_FOLDER:
            items: list[tuple[Photo, str]] = []

            def walk(folder: Album, rel: str, seen: set[int]) -> None:
                for child in am.children(folder.id):
                    if child.id in seen:
                        continue
                    seen.add(child.id)
                    sub = os.path.join(rel, safe_filename(child.name)) if rel else safe_filename(child.name)
                    if child.kind == KIND_FOLDER:
                        walk(child, sub, seen)
                    else:
                        items.extend((p, sub) for p in self._photos_of_view(View("album", album_id=child.id)))

            walk(a, "", {a.id})
            return items, f"le dossier « {a.name} »", a.name
        kind = "l'événement" if a.kind == KIND_EVENT else "l'album"
        return ([(p, "") for p in self._photos_of_view(View("album", album_id=a.id))],
                f"{kind} « {a.name} »", a.name)

    def copy_selected_tree_item(self) -> None:
        tree = self.ftree if self.mode == MODE_FOLDER else self.tree
        sel = tree.selection()
        self.copy_tree_item(sel[0] if sel else "")

    # -- menus contextuels ------------------------------------------------------------------
    def photo_menu(self, p: Photo, parent, x: int, y: int, open_cmd: Optional[Callable] = None) -> None:
        m = tk.Menu(parent, tearoff=False)
        if open_cmd is not None:
            m.add_command(label="  Ouvrir", command=open_cmd, image=self.icons.get("photos", 16), compound="left")
            m.add_separator()
        ic = self.icons
        m.add_command(label="  Copier l'image", command=lambda: self.copy_image(p, parent), accelerator="Ctrl+C",
                      image=ic.get("copy", 16), compound="left")
        m.add_command(label="  Copier le chemin du fichier", command=lambda: self.copy_path(p),
                      accelerator="Ctrl+Maj+C", image=ic.get("file", 16), compound="left")
        m.add_command(label="  Copier vers un dossier…", command=lambda: self.copy_photo_to(p, parent),
                      accelerator="Ctrl+S", image=ic.get("folder_arrow", 16), compound="left")
        m.add_separator()
        fav = self.is_favorite(p)
        m.add_command(label="  Retirer des favoris" if fav else "  Ajouter aux favoris",
                      command=lambda: self.toggle_favorite(p, parent), accelerator="F",
                      image=ic.get("heart_fill" if fav else "heart", 16, "favorite"), compound="left")
        m.add_command(label="  Tags…", command=lambda: self.edit_tags(p, parent), accelerator="T",
                      image=ic.get("tag", 16), compound="left")
        m.add_command(label="  Note personnelle…", command=lambda: self.edit_note(p, parent), accelerator="N",
                      image=ic.get("file", 16), compound="left")
        m.add_separator()
        m.add_command(label="  Informations EXIF…", command=lambda: self.show_exif(p, parent), accelerator="I",
                      image=ic.get("info", 16), compound="left")
        m.add_command(label="  Photos proches sur la carte", command=lambda: self.map_around(p, parent),
                      accelerator="M", image=ic.get("pin", 16), compound="left")
        if parent is self.root:
            m.add_separator()
            selected = self.is_selected(p)
            m.add_command(label="  Retirer de la sélection" if selected else "  Ajouter à la sélection",
                          accelerator="Ctrl+clic", image=ic.get("check", 16), compound="left",
                          command=lambda: self._toggle_photo_selection(p))
            many = len(self.selection) > 1 and selected
            m.add_command(label=f"  Ajouter {'la sélection' if many else 'à un album virtuel'}…"
                          if not many else f"  Ajouter les {len(self.selection)} photos à un album virtuel…",
                          image=ic.get("album", 16), compound="left",
                          command=lambda: self.add_to_virtual_album(self.selected_photos() if many else [p]))
            m.add_command(label="  Ajouter au panier d'export", accelerator="B",
                          command=lambda: self.add_to_basket(self.selected_photos() if many else [p]))
            if self.mode == MODE_COLLECTIONS and self.view.kind == "valbum" and p.ref:
                m.add_command(label="  Retirer de l'album virtuel (le fichier reste intact)",
                              command=lambda: self._valbum_remove_one(p))
            if self.view.kind == "history" and p.source == "folder":
                m.add_separator()
                m.add_command(label=f"  Ouvrir son dossier « {safe_text(os.path.basename(os.path.dirname(p.image_path)))} »",
                              command=lambda: self.open_history_folder(p), image=ic.get("folder_open", 16),
                              compound="left")
            if self.view.kind == "history" and self._history_root(p):
                m.add_separator()
                m.add_command(label=f"  Ouvrir sa bibliothèque « {p.folder} »",
                              command=lambda: self.open_history_library(p), image=ic.get("library", 16),
                              compound="left")
        m.tk_popup(x, y)

    def _toggle_photo_selection(self, p: Photo) -> None:
        k = self.photo_key(p)
        if k in self.selection:
            del self.selection[k]
        else:
            self.selection[k] = p
        self._selection_changed()

    def _valbum_remove_one(self, p: Photo) -> None:
        self.selection = {self.photo_key(p): p}
        self.valbum_remove_selection()

    def _on_canvas_menu(self, event) -> None:
        i = self._index_at(event)
        if i is None:
            return
        if self.view.kind == "timeline":
            return
        self._set_hover(i)
        p = self.page_photos[i]
        absolute = self.page_no * PAGE_SIZE + i
        self.photo_menu(p, self.root, event.x_root, event.y_root, lambda: self.open_viewer(absolute))

    def _hovered_photo(self) -> Optional[Photo]:
        if (self.view.kind != "timeline" and self.hover_index is not None
                and self.hover_index < len(self.page_photos)):
            return self.page_photos[self.hover_index]
        return None

    def _quick_look(self, _event=None):
        """Espace : la photo survolée en plein écran ; Espace ou Échap referme l'aperçu."""
        if self._focus_in_entry() or self.view.kind == "timeline":
            return None
        i = self.hover_index
        if i is None or i >= len(self.page_photos) or self.page_photos[i] is None:
            self._set_status("Placez le pointeur sur une vignette, puis Espace pour l'afficher en plein écran.")
            return "break"
        self.open_viewer(self.page_no * PAGE_SIZE + i)
        if self.viewer is not None and self.viewer.win.winfo_exists():
            self.viewer.quick = True
            self.viewer.set_fullscreen(True)
            self.viewer.win.focus_force()
        return "break"

    def _grid_shortcut(self, action: str) -> None:
        """Raccourcis de la fenêtre principale : ils portent sur la vignette survolée."""
        if self._focus_in_entry():
            return
        p = self._hovered_photo()
        if p is None:
            self._set_status("Placez le pointeur sur une vignette pour utiliser ce raccourci.")
            return
        {"copy": self.copy_image, "path": lambda ph: self.copy_path(ph), "to": self.copy_photo_to,
         "fav": self.toggle_favorite, "tags": self.edit_tags, "exif": self.show_exif,
         "note": self.edit_note, "basket": lambda ph: self.add_to_basket([ph]),
         "map": self.map_around}[action](p)

    def _on_tree_menu(self, event, tree) -> None:
        iid = tree.identify_row(event.y)
        if not iid:
            return
        if iid.startswith("smart:") or iid.startswith("saved:"):
            self.smart_menu(iid, event.x_root, event.y_root, tree)
            return
        if iid == "missing":
            m = tk.Menu(tree, tearoff=False)
            m.add_command(label="  Revérifier la présence des fichiers", command=lambda: self.show_missing_files(True))
            if self._missing_ids:
                m.add_command(label="  Copier la liste des fichiers introuvables",
                              command=self._copy_missing_list)
            m.tk_popup(event.x_root, event.y_root)
            return
        if self.mode == MODE_FOLDER:
            ok = iid.startswith("f:") or iid in ("fav", "adv") or iid.startswith("tag:")
        else:
            ok = (iid in ("all", "fav", "search", "adv", "tu")
                  or iid.startswith(("tag:", "y:", "ty:", "tm:", "d:"))
                  or self._album_from_iid(iid) is not None)
        if not ok:
            return
        label = tree.item(iid, "text").strip()
        if len(label) > 50:
            label = label[:49] + "…"
        m = tk.Menu(tree, tearoff=False)
        m.add_command(label=f"  Copier « {label} » vers un dossier…", command=lambda: self.copy_tree_item(iid),
                      image=self.icons.get("folder_arrow", 16), compound="left")
        if iid.startswith("tag:"):
            name = self._tag_names[int(iid[4:])]
            m.add_separator()
            m.add_command(label=f"  Renommer le tag « {name} »…", command=lambda: self.rename_tag_dialog(name),
                          image=self.icons.get("tag", 16), compound="left")
            m.add_command(label=f"Retirer le tag « {name} » de toutes les photos",
                          command=lambda: self.delete_tag(name))
        m.tk_popup(event.x_root, event.y_root)

    def delete_tag(self, name: str) -> None:
        scope = self._scope()
        keys = self.annotations.keys_with_tag(scope, name)
        if not messagebox.askyesno("Retirer un tag",
                                   f"Retirer le tag « {name} » de {plural(len(keys), 'photo')} ?\n"
                                   "Les photos elles-mêmes ne sont pas modifiées.", parent=self.root):
            return
        try:
            for k in keys:
                self.annotations.set_tags(scope, k, [t for t in self.annotations.tags_of(scope, k) if t != name])
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc)
            return
        if self._annot_sel == ("tag", name):
            self._annot_sel = "fav"
        self._after_annotation_change()

    # =====================================================================================
    # iphotor 2 — sélection multiple, métadonnées, recherche avancée, chronologie,
    # collections, outils d'analyse, dossiers, disques, diagnostic
    # =====================================================================================

    # -- clés --------------------------------------------------------------------------
    def photo_key(self, p: Photo) -> str:
        return "|".join(self._key(p))

    def meta_key(self, p: Photo) -> str:
        """Clé dans metadata.sqlite3 : GUID / « id:N » (bibliothèque) ou chemin (dossier, collections)."""
        if self.mode == MODE_LIBRARY:
            return self._key(p)[1]
        return path_key(p.image_path)

    def meta_path(self) -> str:
        if self.mode == MODE_LIBRARY:
            return os.path.join(self.cache.cache_dir, "metadata.sqlite3")
        return os.path.join(FOLDER_CACHE_DIR, "metadata.sqlite3")

    def meta_index(self) -> "mdlib.MetadataIndex":
        return mdlib.MetadataIndex(self.meta_path(), self._protected_roots())

    def search_dialect(self) -> str:
        return advsearch.LIBRARY if self.mode == MODE_LIBRARY else advsearch.FOLDER

    # -- sélection multiple ------------------------------------------------------------------
    def _selection_changed(self) -> None:
        n = len(self.selection)
        self.sel_label.config(text=plural(n, "photo sélectionnée", "photos sélectionnées") if n else "")
        self._update_status_counts()
        if n:
            self.selbar_count.config(text=plural(n, "photo sélectionnée", "photos sélectionnées"))
            self.btn_sel_compare.state(["!disabled"] if n == 2 else ["disabled"])
            in_valbum = self.mode == MODE_COLLECTIONS and self.view.kind == "valbum"
            for b in (self.btn_sel_up, self.btn_sel_down, self.btn_sel_remove):
                (b.pack if in_valbum else b.pack_forget)(**({"side": "left", "padx": (2, 0)} if in_valbum else {}))
            if not self.selbar.winfo_ismapped():
                self.selbar.pack(side="top", fill="x", before=self.grid_frame)
        elif self.selbar.winfo_ismapped():
            self.selbar.pack_forget()
        if self.page_photos and self.view.kind != "timeline":
            self._layout()

    def is_selected(self, p: Photo) -> bool:
        return self.photo_key(p) in self.selection

    def toggle_select(self, i: int) -> None:
        p = self.page_photos[i]
        k = self.photo_key(p)
        if k in self.selection:
            del self.selection[k]
        else:
            self.selection[k] = p
        self._sel_anchor = self.page_no * PAGE_SIZE + i
        self._selection_changed()

    def select_range(self, i: int) -> None:
        """Maj+clic : sélectionne de l'ancre jusqu'à la vignette (sur plusieurs pages si besoin)."""
        target = self.page_no * PAGE_SIZE + i
        anchor = self._sel_anchor if self._sel_anchor is not None else target
        lo, hi = min(anchor, target), max(anchor, target)
        try:
            photos = self.photos.page(self.view, lo, hi - lo + 1)
        except sqlite3.Error as exc:
            self._set_status(f"Sélection impossible : {exc}")
            return
        for p in photos:
            self.selection[self.photo_key(p)] = p
        self._selection_changed()

    def select_page(self) -> None:
        if self._focus_in_entry() or self.view.kind == "timeline":
            return
        for p in self.page_photos:
            self.selection[self.photo_key(p)] = p
        self._selection_changed()
        self._set_status(f"{plural(len(self.page_photos), 'photo')} de la page ajoutée(s) à la sélection.")

    def select_view(self) -> None:
        if self.photos is None or self.view.kind in ("empty", "timeline"):
            return
        if self.total > 50000 and not messagebox.askyesno(
                "Sélection", f"Sélectionner les {format_count(self.total)} photos de la vue ?", parent=self.root):
            return
        for p in self.photos.page(self.view, 0, self.total):
            self.selection[self.photo_key(p)] = p
        self._selection_changed()

    def invert_page_selection(self) -> None:
        for p in self.page_photos:
            k = self.photo_key(p)
            if k in self.selection:
                del self.selection[k]
            else:
                self.selection[k] = p
        self._selection_changed()

    def clear_selection(self, _event=None) -> None:
        if _event is not None and self._focus_in_entry():
            return
        if self.selection:
            self.selection.clear()
            self._sel_anchor = None
            self._selection_changed()

    def selected_photos(self) -> list[Photo]:
        return list(self.selection.values())

    # -- actions groupées --------------------------------------------------------------------
    def batch_favorite(self, on: bool) -> None:
        photos = self.selected_photos()
        try:
            for p in photos:
                self.annotations.set_favorite(*self._key(p), on)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc)
            return
        self._set_status(f"{plural(len(photos), 'photo')} {'ajoutée(s) aux' if on else 'retirée(s) des'} favoris.")
        self._after_annotation_change()

    def batch_add_tags(self) -> None:
        photos = self.selected_photos()
        if not photos:
            return
        d = TextDialog(self, self.root, "Ajouter des tags", f"Ajouter des tags à {plural(len(photos), 'photo')}",
                       "Tags (séparés par des virgules)", icon="tag", ok_text="Ajouter")
        if not d.result:
            return
        new = [t for t in (clean_tag(x) for x in d.result.split(",")) if t]
        try:
            for p in photos:
                scope, key = self._key(p)
                cur = self.annotations.tags_of(scope, key)
                self.annotations.set_tags(scope, key, cur + [t for t in new if t not in cur])
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc)
            return
        self._set_status(f"Tags {', '.join(new)} ajoutés à {plural(len(photos), 'photo')}.")
        self._after_annotation_change()

    def batch_remove_tag(self) -> None:
        photos = self.selected_photos()
        present = sorted({t for p in photos for t in self.annotations.tags_of(*self._key(p))}, key=normalize_text)
        if not present:
            messagebox.showinfo("Retirer un tag", "Aucune photo sélectionnée ne porte de tag.", parent=self.root)
            return
        d = TextDialog(self, self.root, "Retirer un tag", "Retirer un tag de la sélection",
                       f"Tag à retirer ({', '.join(present[:12])}{'…' if len(present) > 12 else ''})",
                       present[0], icon="tag", ok_text="Retirer")
        if not d.result:
            return
        name = clean_tag(d.result)
        n = 0
        try:
            for p in photos:
                scope, key = self._key(p)
                cur = self.annotations.tags_of(scope, key)
                if name in cur:
                    self.annotations.set_tags(scope, key, [t for t in cur if t != name])
                    n += 1
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc)
            return
        self._set_status(f"Tag « {name} » retiré de {plural(n, 'photo')}.")
        self._after_annotation_change()

    def batch_copy(self) -> None:
        photos = self.selected_photos()
        self._start_copy([(p, "") for p in photos], plural(len(photos), "photo sélectionnée", "photos sélectionnées"),
                         plural(len(photos), "photo"), "")

    def batch_properties(self) -> None:
        photos = self.selected_photos()
        if not photos:
            return
        keys = [self.meta_key(p) for p in photos]
        metas = self.meta_records(keys)
        dates = [p.date for p in photos if p.date is not None]
        sizes = [m.get("file_size") for m in metas.values() if m.get("file_size")]
        favs = sum(1 for p in photos if self.is_favorite(p))
        tag_sets = [set(self.tags_of(p)) for p in photos]
        common_tags = set.intersection(*tag_sets) if tag_sets else set()

        def common(field):
            vals = {metas[k].get(field) for k in keys if k in metas}
            vals.discard(None)
            vals.discard("")
            if len(vals) == 1:
                return str(vals.pop())
            return "(varie)" if vals else "—"
        rows = [("#", "Sélection"), ("Photos", format_count(len(photos))),
                ("Vidéos", format_count(sum(1 for p in photos if p.is_video))),
                ("Favoris", format_count(favs)),
                ("Tags communs", ", ".join(sorted(common_tags, key=normalize_text)) or "—"),
                ("Période", f"{format_date(min(dates), False)} → {format_date(max(dates), False)}" if dates else "—"),
                ("Taille totale", (format_size(sum(sizes)) + (f" ({len(sizes)} fichiers connus)" if len(sizes) < len(photos)
                                                             else "")) if sizes else "inconnue (métadonnées non analysées)"),
                ("#", "Propriétés communes (métadonnées analysées)"),
                ("Analysées", f"{len(metas)} / {len(photos)}"),
                ("Fabricant", common("make")), ("Appareil", common("model")), ("Objectif", common("lens")),
                ("ISO", common("iso")), ("Focale", common("focal")), ("Ouverture", common("aperture")),
                ("Largeur", common("width")), ("Hauteur", common("height"))]
        events = {p.event_name for p in photos if p.event_name}
        if events:
            rows.insert(6, ("Événements", ", ".join(sorted(events))[:200]))
        InfoDialog(self, self.root, "Propriétés", "Propriétés de la sélection", plural(len(photos), "photo"), rows)

    def add_to_virtual_album(self, photos: Optional[list] = None) -> None:
        photos = photos if photos is not None else self.selected_photos()
        if not photos:
            return
        d = AlbumChooserDialog(self, self.root, len(photos))
        if d.result is None:
            return
        refs = [self.photo_ref(p) for p in photos]
        try:
            n = self.collections.add(d.result, refs)
        except (sqlite3.Error, OSError) as exc:
            messagebox.showerror("Album virtuel", str(exc), parent=self.root)
            return
        a = self.collections.get(d.result)
        self._set_status(f"{plural(n, 'photo ajoutée', 'photos ajoutées')} à l'album virtuel « {a.name if a else ''} »"
                         + (f" ({len(refs) - n} déjà présente(s))" if n < len(refs) else "") + ".")
        if self.mode == MODE_COLLECTIONS:
            self._populate_ctree()

    # -- panier d'export (liste multi-sources, copiée en une fois) -------------------------------
    BASKET_NAME = "Panier d'export"

    def basket_id(self) -> int:
        b = next((a for a in self.collections.albums("basket")), None)
        return b.id if b else self.collections.create(self.BASKET_NAME, "basket")

    def add_to_basket(self, photos: Optional[list] = None) -> None:
        photos = photos if photos is not None else self.selected_photos()
        if not photos:
            return
        try:
            n = self.collections.add(self.basket_id(), [self.photo_ref(p) for p in photos])
            total = self.collections.get(self.basket_id()).count
        except (sqlite3.Error, OSError, RuntimeError) as exc:
            messagebox.showerror("Panier", str(exc), parent=self.root)
            return
        self._set_status(f"{plural(n, 'photo ajoutée', 'photos ajoutées')} au panier d'export "
                         f"({plural(total, 'photo')} au total) — Collections › Panier pour tout copier.")
        self._update_basket_count()
        if self.mode == MODE_COLLECTIONS:
            self._populate_ctree()

    def empty_basket(self) -> None:
        bid = self.basket_id()
        items = self.collections.items(bid)
        if items and messagebox.askyesno("Panier d'export", f"Vider le panier ({plural(len(items), 'photo')}) ?\n"
                                         "Les photos elles-mêmes ne sont pas touchées.", parent=self.root):
            self.collections.remove(bid, [(i.scope, i.key) for i in items])
            self._populate_ctree()
            if self.current_valbum == bid:
                self.open_valbum(bid)

    def photo_ref(self, p: Photo) -> dict:
        scope, key = self._key(p)
        path = self.source_file(p) or self.library.to_linux(p.image_path) or p.image_path
        try:
            size = os.path.getsize(path)
        except (OSError, ValueError):
            size = p.size
        return {"scope": scope, "key": key, "path": path, "filename": p.filename, "size": size, "date": p.date}

    # -- index des métadonnées ------------------------------------------------------------
    def _metadata_items(self):
        """(itérateur à exécuter dans un thread, total) pour la source courante."""
        if self.mode == MODE_LIBRARY:
            index_path, lib = self.cache.index_path, self.library
            total = self.total_photos()

            def gen():
                con = sqlite3.connect(osutil.sqlite_uri(index_path), uri=True)
                con.row_factory = sqlite3.Row
                try:
                    for r in mdlib.iter_rows(con, f"SELECT {PhotoManager.COLUMNS} FROM photos p ORDER BY p.id"):
                        ph = PhotoManager._photo(r)
                        yield (ph.guid or f"id:{ph.id}", ph.id, (lambda ph=ph: resolve_photo_file(lib, ph, True)))
                finally:
                    con.close()
            return gen(), total
        photos = list(self.photos.photos) if self.photos is not None and hasattr(self.photos, "photos") else []
        return ((path_key(p.image_path), p.id, (lambda p=p: p.image_path if os.path.isfile(p.image_path) else None))
                for p in photos), len(photos)

    def total_photos(self) -> int:
        if self.mode == MODE_LIBRARY:
            if self.con is None:
                return 0
            return self.con.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
        return len(self.photos.photos) if self.photos is not None and hasattr(self.photos, "photos") else 0

    def metadata_coverage(self) -> tuple[int, int, int]:
        """(photos de la source, photos analysées, dont avec EXIF)."""
        total = self.total_photos()
        if not total or not os.path.isfile(self.meta_path()):
            return total, 0, 0
        try:
            idx = self.meta_index()
            if self.mode == MODE_LIBRARY:
                con = idx.connect()
                try:
                    r = con.execute("SELECT SUM(status = 'ok'), SUM(has_exif) FROM photo_meta").fetchone()
                finally:
                    con.close()
                return total, int(r[0] or 0), int(r[1] or 0)
            keys = [path_key(p.image_path) for p in self.photos.photos]
            n, ex = idx.coverage(keys)
            return total, n, ex
        except (sqlite3.Error, OSError, PermissionError):
            return total, 0, 0

    def analyze_metadata(self, parent=None, done: Optional[Callable] = None) -> None:
        """Construit / met à jour l'index des métadonnées (incrémental, reprenable, annulable)."""
        if self.photos is None or self.total_photos() == 0:
            messagebox.showinfo("Métadonnées", "Ouvrez d'abord une bibliothèque ou un dossier.", parent=parent or self.root)
            return
        if self.mode == MODE_LIBRARY and not self.library.is_available():
            messagebox.showwarning("Métadonnées", "La bibliothèque est inaccessible (disque débranché ?) : "
                                   "les fichiers ne peuvent pas être lus.", parent=parent or self.root)
            return
        try:
            idx = self.meta_index()
        except PermissionError as exc:
            messagebox.showerror("Métadonnées", str(exc), parent=parent or self.root)
            return
        items, total = self._metadata_items()
        prog = mdlib.IndexProgress()

        def work(task):
            task.total = total
            th = threading.Thread(target=idx.update, args=(items, prog, task.cancel, total), daemon=True)
            th.start()
            while th.is_alive():
                task.done = prog.done
                rate = prog.done / max(0.5, time.time() - prog.started)
                eta = (total - prog.done) / rate if rate > 0 else 0
                task.text = (f"{format_count(prog.done)} / {format_count(total)} fichiers — {format_count(prog.updated)} "
                             f"lus, {format_count(prog.skipped)} déjà à jour"
                             + (f", {prog.missing} introuvables" if prog.missing else "")
                             + (f" — reste ≈ {int(eta // 60)} min {int(eta % 60)} s" if prog.done > 20 and eta > 5 else ""))
                th.join(0.2)
            return prog

        def finished(p, error):
            if error is not None or (p and p.fatal):
                messagebox.showerror("Métadonnées", f"Analyse interrompue : {error or p.fatal}", parent=parent or self.root)
            elif p:
                msg = (f"Métadonnées : {format_count(p.updated)} fichier(s) analysé(s), {format_count(p.skipped)} déjà à jour"
                       + (f", {p.missing} introuvable(s)" if p.missing else "")
                       + (f", {p.errors} illisible(s)" if p.errors else "")
                       + (" — analyse annulée (elle reprendra là où elle s'est arrêtée)." if p.cancelled else "."))
                self._set_status(msg)
            self._attach_meta()
            if done:
                done()

        TaskDialog(self, parent or self.root, "Analyse des métadonnées",
                   f"Analyse des métadonnées de {plural(total, 'photo')} (EXIF, dimensions, GPS)", work, finished)

    def _attach_meta(self) -> None:
        if self.con is not None and self.mode == MODE_LIBRARY:
            try:
                advsearch.install_functions(self.con)
                advsearch.attach_meta(self.con, self.meta_path())
            except sqlite3.Error:
                pass

    def meta_records(self, keys: list) -> dict:
        """Métadonnées analysées (dict par clé) ; {} si l'index n'existe pas."""
        if not keys or not os.path.isfile(self.meta_path()):
            return {}
        try:
            con = self.meta_index().connect()
            try:
                out = {}
                for i in range(0, len(keys), 900):
                    chunk = keys[i:i + 900]
                    for r in con.execute(f"SELECT * FROM photo_meta WHERE status = 'ok' AND key IN "
                                         f"({','.join('?' * len(chunk))})", chunk):
                        out[r["key"]] = dict(r)
                return out
            finally:
                con.close()
        except (sqlite3.Error, OSError):
            return {}

    def meta_record(self, key: str, path: str) -> Optional[dict]:
        rec = self.meta_records([key]).get(key) if key else None
        if rec is None and path:
            rec = self.meta_records([path_key(path)]).get(path_key(path))
        return rec

    def apple_terms_text(self, p: Photo) -> str:
        if self.mode != MODE_LIBRARY or not os.path.isfile(self.meta_path()):
            return ""
        try:
            terms = self.meta_index().terms_of(self.meta_key(p))
        except (sqlite3.Error, OSError):
            return ""
        parts = []
        for kind, label in (("keyword", "Mots-clés"), ("person", "Personnes"), ("place", "Lieu")):
            if terms.get(kind):
                parts.append(f"{label} : {', '.join(terms[kind])}")
        return "   ·   ".join(parts)

    # -- annotations pour la recherche ------------------------------------------------------
    def annotation_source(self):
        scope = self._scope()
        ann = self.annotations

        class Snap:
            def __init__(s):
                s.fav = ann.favorites(scope)
                s.tags = {t: ann.keys_with_tag(scope, t) for t in ann.all_tags(scope)}
                s._notes = ann.notes(scope)

            def notes(s):
                return s._notes

            def favorites(s):
                return s.fav

            def keys_with_tag(s, t):
                t = clean_tag(t)
                return next((v for k, v in s.tags.items() if normalize_text(k) == normalize_text(t)), set())

            def tagged_keys(s):
                out = set()
                for v in s.tags.values():
                    out |= v
                return out
        return Snap()

    def known_tags(self) -> list[str]:
        try:
            return self.annotations.all_tags(self._scope())
        except (sqlite3.Error, OSError):
            return []

    # -- recherche avancée -----------------------------------------------------------------
    def open_advanced_search(self, criteria: Optional[dict] = None) -> None:
        if self.mode == MODE_COLLECTIONS:
            messagebox.showinfo("Recherche avancée", "La recherche avancée porte sur une bibliothèque ou un dossier. "
                                "Passez en mode Bibliothèque ou Dossier.", parent=self.root)
            return
        if self.photos is None:
            messagebox.showinfo("Recherche avancée", "Ouvrez d'abord une bibliothèque ou un dossier.", parent=self.root)
            return
        if self._adv_dialog is not None and self._adv_dialog.win.winfo_exists():
            self._adv_dialog.win.lift()
            if criteria:
                self._adv_dialog.load(criteria)
            return
        self._adv_dialog = AdvancedSearchDialog(self, criteria)

    def search_job(self, criteria: dict) -> tuple:
        """V4 : (critères compilés, fonction de recherche à exécuter dans un thread → liste d'ids).
        Lève advsearch.CriteriaError si les critères sont incomplets."""
        compiled = advsearch.compile_criteria(criteria, self.search_dialect(), self.annotation_source())
        meta_path = self.meta_path()
        mode = self.mode
        prepare = self._places_preparer(criteria, compiled)
        if mode == MODE_LIBRARY:
            index_path = self.cache.index_path
            sql = advsearch.build_query(compiled, advsearch.LIBRARY, True)

            def work():
                prepare()
                con = sqlite3.connect(osutil.sqlite_uri(index_path), uri=True)
                try:
                    advsearch.install_functions(con)
                    advsearch.attach_meta(con, meta_path)
                    return [r[0] for r in con.execute(sql, compiled.params)]
                finally:
                    con.close()
        else:
            photos = list(self.folder.photos)
            sql = advsearch.build_query(compiled, advsearch.FOLDER, True)

            def work():
                prepare()
                con = sqlite3.connect(":memory:")
                try:
                    advsearch.install_functions(con)
                    advsearch.attach_meta(con, meta_path)
                    advsearch.folder_table(con, photos, lambda p: path_key(p.image_path))
                    return [r[0] for r in con.execute(sql, compiled.params)]
                finally:
                    con.close()
        return compiled, work

    def run_advanced_search(self, criteria: dict, title: str = "Recherche avancée",
                            done: Optional[Callable] = None, tree_iid: str = "adv") -> None:
        try:
            compiled, work = self.search_job(criteria)
        except advsearch.CriteriaError as exc:
            messagebox.showwarning("Recherche avancée", str(exc), parent=self.root)
            return
        mode = self.mode
        self._set_status("Recherche en cours…")
        t0 = time.time()

        def finished(ids, error):
            if error is not None:
                messagebox.showerror("Recherche avancée", f"La recherche a échoué :\n{error}", parent=self.root)
                return
            if self.mode != mode:
                return
            self.adv_criteria = criteria
            self.show_ids(ids, title, tree_iid=tree_iid, tree_label=title, desc=advsearch.describe(criteria))
            note = ""
            if compiled.uses_meta:
                total, analysed, _ex = self.metadata_coverage()
                if analysed < total:
                    note = f" — {format_count(total - analysed)} photo(s) non analysée(s) exclue(s) des critères EXIF"
            self._set_status(f"{title} : {plural(len(ids), 'photo')} en {time.time() - t0:.2f} s{note}."
                             + (" " + compiled.warnings[0] if compiled.warnings else ""))
            if done:
                done(len(ids), compiled.warnings + ([note.strip(' —')] if note else []))

        self._run_background(work, finished)

    PLACE_FIELDS = ("country", "region", "city")

    def _places_preparer(self, criteria: dict, compiled) -> Callable[[], None]:
        """V4 : critères Pays / Région / Ville : renvoie une fonction (exécutée dans le thread de la
        recherche) qui complète la table locale photo_place (cache) ; sans GeoNames, un avertissement."""
        if not advsearch.uses_fields(criteria, self.PLACE_FIELDS):
            return lambda: None
        if not lieuxlib.is_installed(PLACES_DIR):
            compiled.warnings.insert(0, "Les noms de lieux ne sont pas installés (Carte : « Télécharger les noms de lieux… ») : les critères "
                                        "Pays, Région et Ville ne trouvent rien.")
            return lambda: None
        extra = [(k, la, lo) for k, _i, la, lo, _n in self.library_gps()] if self.mode == MODE_LIBRARY else []
        index = self.meta_index()
        app = self

        def prepare():
            gaz = getattr(app, "_gazetteer", None) or lieuxlib.Gazetteer(PLACES_DIR)
            app._gazetteer = gaz              # simple affectation d'attribut, relue dans le thread Tk
            index.fill_places(gaz.nearest, extra=extra)
        return prepare

    def show_ids(self, ids: list, title: str, tree_iid: str = "adv", tree_label: str = "Recherche avancée",
                 desc: str = "") -> None:
        """Affiche une liste d'identifiants dans la grille (et une entrée dans l'arborescence)."""
        self.leave_home()
        self._annot_sel = None
        self.current_album_id = None
        if self.mode == MODE_LIBRARY:
            view = View("ids", ids=tuple(ids), title=title, query=desc)
            self._adv_views[tree_iid] = view
            self._insert_result_entry(self.tree, tree_iid, tree_label, len(ids))
            self.set_view(view)
        else:
            f = self.folder
            f.subdir, f.date_range = None, None
            f.only = {path_key(f.photos[i].image_path) for i in ids if 0 <= i < len(f.photos)}
            f.only_title = f"{title} : {desc}" if desc else title
            f.refresh()
            self.photos = f
            self._adv_views[tree_iid] = ("folder", set(f.only), f.only_title)
            self._insert_result_entry(self.ftree, tree_iid, tree_label, len(ids))
            self.set_view(self._folder_view())

    def _insert_result_entry(self, tree, iid: str, label: str, n: int) -> None:
        if iid != "adv":
            self._select_silently(tree, iid) if tree.exists(iid) else None
            return
        if tree.exists(iid):
            tree.delete(iid)
        tree.insert("", 0, iid=iid, text=f" {label}", values=(format_count(n),), tags=("section",),
                    image=self.icons.get("search", 16, "accent"))
        self._regroup_sidebar(tree)
        self._select_silently(tree, iid)

    def show_keys_in_grid(self, keys: set, title: str) -> None:
        """Affiche des photos désignées par leurs clés de métadonnées (doublons, carte)."""
        self.leave_home()
        if self.mode == MODE_LIBRARY:
            ids = []
            for k in keys:
                if k.startswith("id:"):
                    ids.append(int(k[3:]))
            guids = [k for k in keys if not k.startswith("id:")]
            for i in range(0, len(guids), 900):
                chunk = guids[i:i + 900]
                ids += [r[0] for r in self.con.execute(
                    f"SELECT id FROM photos WHERE guid IN ({','.join('?' * len(chunk))})", chunk)]
            self.show_ids(ids, title, tree_iid="adv", tree_label="Résultat")
        elif self.mode == MODE_FOLDER:
            ids = [p.id for p in self.folder.photos if path_key(p.image_path) in keys]
            self.show_ids(ids, title, tree_iid="adv", tree_label="Résultat")
        self.root.lift()

    def photo_from_path(self, path: str) -> Photo:
        try:
            st = os.stat(path)
            size, mtime = st.st_size, st.st_mtime
        except OSError:
            size, mtime = 0, 0
        return Photo(id=-1, guid="", caption="", comment="", rating=0, roll_id=None, media_type="Image",
                     image_path=path, original_path="", thumb_path="", date=unix_to_interval(mtime) if mtime else None,
                     mod_date=mtime, filename=os.path.basename(path), size=size, source="folder")

    # -- fichiers introuvables (préparer une sauvegarde, disque externe) ---------------------
    def show_missing_files(self, rescan: bool = False) -> None:
        if self.mode != MODE_LIBRARY or self.photos is None:
            return
        if self._missing_ids is not None and not rescan:
            self._show_missing()
            return
        if not self.library.is_available():
            messagebox.showwarning("Fichiers introuvables", "La bibliothèque est inaccessible (disque débranché ?) : "
                                   "tous ses fichiers sont actuellement introuvables.", parent=self.root)
            return
        index_path, lib = self.cache.index_path, self.library

        def work(task):
            con = sqlite3.connect(osutil.sqlite_uri(index_path), uri=True)
            con.row_factory = sqlite3.Row
            try:
                task.total = con.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
                out = []
                for r in mdlib.iter_rows(con, f"SELECT {PhotoManager.COLUMNS} FROM photos p ORDER BY p.id"):
                    if task.cancel.is_set():
                        return None
                    ph = PhotoManager._photo(r)
                    if not lib.original_exists(ph) and not lib.find_display_file(ph, for_thumbnail=False)[0]:
                        out.append(ph.id)
                    task.done += 1
                    if task.done % 200 == 0:
                        task.text = (f"{format_count(task.done)} / {format_count(task.total)} photos vérifiées — "
                                     f"{format_count(len(out))} introuvable(s)")
                return out
            finally:
                con.close()

        def done(ids, error):
            if error is not None:
                messagebox.showerror("Fichiers introuvables", str(error), parent=self.root)
                return
            if ids is None:
                self._set_status("Vérification annulée.")
                return
            self._missing_ids, self._missing_count = ids, len(ids)
            if self.tree.exists("missing"):
                self.tree.set("missing", "n", format_count(len(ids)))
            self._update_missing_bar()
            self._show_missing()

        TaskDialog(self, self.root, "Fichiers introuvables", "Vérification de la présence des fichiers (lecture seule)",
                   work, done, icon="warning")

    # bandeau du panneau latéral (2.15)
    def _update_missing_bar(self) -> None:
        bar = getattr(self, "missing_bar", None)
        if bar is None:
            return
        lib_mode = self.mode == MODE_LIBRARY and not self.home_visible and self.photos is not None
        n = self._missing_count
        if not lib_mode or n == 0:
            bar.pack_forget()
            self.missing_sep.pack_forget()
            return
        self.missing_badge.configure(bg=COLORS["missing"], fg=COLORS["on_error"])
        if n is None:
            self._start_missing_check()
            self.missing_text.config(text="Vérification des fichiers…", fg=COLORS["muted"])
            self.missing_badge.pack_forget()
            for b in self.missing_btns[:2]:
                b.state(["disabled"])
        else:
            self.missing_text.config(text="Fichiers introuvables", fg=COLORS["missing"])
            self.missing_badge.config(text=format_count(n))
            self.missing_badge.pack(side="right")
            for b in self.missing_btns[:2]:
                b.state(["!disabled"])
        if not bar.winfo_ismapped():
            bar.pack(side="bottom", fill="x")
            self.missing_sep.pack(side="bottom", fill="x")

    def _start_missing_check(self) -> None:
        """Compte les fichiers introuvables en arrière-plan (stat seulement), une fois par bibliothèque."""
        root = self.library.root
        if self._missing_check is not None and self._missing_check[0] == root:
            return
        if not self.library.is_available():
            return
        index_path, lib = self.cache.index_path, self.library
        result: dict = {}

        def work():
            try:
                con = sqlite3.connect(osutil.sqlite_uri(index_path), uri=True)
                con.row_factory = sqlite3.Row
                try:
                    out = []
                    for r in mdlib.iter_rows(con, f"SELECT {PhotoManager.COLUMNS} FROM photos p ORDER BY p.id"):
                        if result.get("stop"):
                            return
                        ph = PhotoManager._photo(r)
                        if not lib.original_exists(ph) and not lib.find_display_file(ph, for_thumbnail=False)[0]:
                            out.append(ph.id)
                    result["ids"] = out
                finally:
                    con.close()
            except (sqlite3.Error, OSError) as exc:
                result["error"] = exc

        th = threading.Thread(target=work, daemon=True, name="iphotor-introuvables")
        self._missing_check = (root, th, result)
        th.start()
        self.root.after(500, self._poll_missing_check)

    def _poll_missing_check(self) -> None:
        chk = self._missing_check
        if chk is None:
            return
        root, th, result = chk
        if th.is_alive():
            self.root.after(500, self._poll_missing_check)
            return
        if root != self.library.root or "ids" not in result:
            return
        if self._missing_ids is None:
            self._missing_ids, self._missing_count = result["ids"], len(result["ids"])
            if self.tree.exists("missing"):
                self.tree.set("missing", "n", format_count(self._missing_count))
        self._update_missing_bar()

    def _missing_menu(self) -> None:
        m = tk.Menu(self.root, tearoff=False)
        m.add_command(label="  Revérifier la présence des fichiers", command=lambda: self.show_missing_files(True))
        m.add_command(label="  Copier la liste des fichiers introuvables", command=self._copy_missing_list,
                      state="normal" if self._missing_ids else "disabled")
        m.add_separator()
        m.add_command(label="  Pourquoi iphotor ne les supprime pas…", command=self.explain_read_only)
        self._popup_under(m, self.missing_btns[2])

    def relocate_missing(self) -> None:
        """Cherche les fichiers introuvables, par nom (et taille si connue), dans un dossier choisi ; les
        fichiers retrouvés sont rassemblés dans un album virtuel (références). Rien n'est modifié."""
        if self.mode != MODE_LIBRARY or self.photos is None:
            return
        if self._missing_ids is None:
            self.show_missing_files(True)
            return
        if not self._missing_ids:
            messagebox.showinfo("Retrouver", "Tous les fichiers de la bibliothèque sont présents.", parent=self.root)
            return
        folder = filedialog.askdirectory(parent=self.root, mustexist=True,
                                         title=f"Dossier ou disque où chercher les {len(self._missing_ids)} "
                                               "fichier(s) introuvable(s)")
        if not folder:
            return
        wanted = []
        for pid in self._missing_ids:
            ph = self.photos.get(pid)
            if ph is None:
                continue
            names = {os.path.basename(x).lower() for x in (ph.filename, ph.original_path, ph.image_path) if x}
            wanted.append((ph, names))

        def work(task):
            task.text = "Inventaire du dossier (lecture seule)…"
            by_name: dict = {}
            for dirpath, dirnames, files in os.walk(folder):
                if task.cancel.is_set():
                    return None
                dirnames[:] = [d for d in dirnames if not d.startswith(".")]
                for f in files:
                    by_name.setdefault(f.lower(), []).append(os.path.join(dirpath, f))
                task.done += 1
                if task.done % 50 == 0:
                    task.text = f"{format_count(len(by_name))} fichiers inventoriés…"
            found = []
            for ph, names in wanted:
                hits = [h for n in names for h in by_name.get(n, [])]
                if not hits:
                    continue
                if ph.size:
                    same = [h for h in hits if os.path.getsize(h) == ph.size]
                    hits = same or hits
                found.append((ph, hits[0]))
            return found

        def done(found, error):
            if error is not None:
                messagebox.showerror("Retrouver", str(error), parent=self.root)
                return
            if found is None:
                self._set_status("Recherche annulée.")
                return
            if not found:
                messagebox.showinfo("Retrouver", f"Aucun des {len(wanted)} fichiers introuvables n'a été trouvé "
                                    f"dans\n{folder}", parent=self.root)
                return
            name = f"Retrouvés — {os.path.basename(self.library.root)} — {time.strftime('%d/%m/%Y %H:%M')}"
            try:
                aid = self.collections.create(name)
                refs = []
                for ph, path in found:
                    try:
                        size = os.path.getsize(path)
                    except OSError:
                        size = 0
                    refs.append({"scope": FILES_SCOPE, "key": path_key(path), "path": path,
                                 "filename": os.path.basename(path), "size": size, "date": ph.date})
                self.collections.add(aid, refs)
            except (sqlite3.Error, OSError) as exc:
                messagebox.showerror("Retrouver", str(exc), parent=self.root)
                return
            left = len(wanted) - len(found)
            if messagebox.askyesno("Retrouver",
                                   f"{plural(len(found), 'fichier retrouvé', 'fichiers retrouvés')} sur "
                                   f"{len(wanted)}" + (f" ({left} toujours introuvable(s))" if left else "") +
                                   f".\n\nIls sont rassemblés dans l'album virtuel « {name} » (Collections) : "
                                   "de simples références, la bibliothèque n'est pas modifiée.\n\n"
                                   "Ouvrir cet album maintenant ?", parent=self.root):
                self.mode_var.set(MODE_COLLECTIONS)
                self.set_mode(MODE_COLLECTIONS)
                self._populate_ctree()
                self.open_valbum(aid)
            elif self.mode == MODE_COLLECTIONS:
                self._populate_ctree()

        TaskDialog(self, self.root, "Retrouver", "Recherche des fichiers introuvables par nom (lecture seule)",
                   work, done, icon="search")

    # lecture seule : pourquoi (2.15)
    def _ro_reason(self) -> tuple[str, str]:
        """(mot court, explication) pour la source affichée."""
        if self.mode == MODE_FOLDER:
            root = self.folder.root
        elif self.mode == MODE_LIBRARY:
            root = self.library.root
        else:
            root = ""
        if not root or not os.path.exists(root):
            return "par conception", ""
        try:
            if os.statvfs(root).f_flag & getattr(os, "ST_RDONLY", 1):
                return "disque verrouillé", "le disque qui la contient est monté en lecture seule"
        except (OSError, AttributeError):
            pass
        if not os.access(root, os.W_OK):
            return "sans droit d'écriture", "votre compte n'a pas le droit d'y écrire"
        return "par conception", "le disque est accessible en écriture, mais iphotor n'y écrit jamais"

    def _update_ro_label(self) -> None:
        lab = getattr(self, "ro_label", None)
        if lab is None:
            return
        short, _long = self._ro_reason()
        lab.configure(text=f"Lecture seule · {short}")

    def explain_read_only(self) -> None:
        short, why = self._ro_reason()
        if self.mode == MODE_FOLDER:
            what, root = "Dossier affiché", self.folder.root
        elif self.mode == MODE_LIBRARY:
            what, root = "Bibliothèque affichée", self.library.root
        else:
            what, root = "Collections", ""
        rows = [("#", "Pourquoi"),
                ("Principe", "iphotor est un explorateur : il ne modifie, ne déplace et ne supprime jamais vos "
                             "photos ni vos bibliothèques. C'est voulu, pour qu'aucune fausse manœuvre ne puisse "
                             "abîmer une photothèque ou une sauvegarde."),
                ("#", "Source actuelle")]
        if root:
            rows += [(what, safe_text(root)), ("État", why or short)]
        rows += [("#", "Ce qu'iphotor écrit (ses propres fichiers seulement)"),
                 ("Index et miniatures", CACHE_DIR),
                 ("Favoris, tags, notes", ANNOTATIONS_PATH),
                 ("Réglages", CONFIG_PATH),
                 ("Copies et exports", "uniquement dans le dossier de destination que vous choisissez"),
                 ("#", "Interrupteur"),
                 ("Mode écriture", "aucun : iphotor n'a pas de mode écriture. Pour corriger une bibliothèque "
                                   "(supprimer, déplacer, renommer), utilisez iPhoto ou Photos ; iphotor peut vous "
                                   "aider à préparer la liste (fichiers introuvables, doublons, panier).")]
        InfoDialog(self, self.root, "Lecture seule", f"Lecture seule · {short}",
                   "Ce qu'iphotor modifie, et ce qu'il ne modifie jamais.", rows, icon="lock")

    def _copy_missing_list(self) -> None:
        lines = []
        for pid in self._missing_ids or []:
            p = self.photos.get(pid)
            if p:
                lines.append(safe_text(self.library.to_linux(p.image_path or p.original_path)))
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(lines))
        self._set_status(f"{plural(len(lines), 'chemin copié', 'chemins copiés')} dans le presse-papiers.")

    def _show_missing(self) -> None:
        ids = self._missing_ids or []
        self.show_ids(ids, "Fichiers introuvables", tree_iid="missing",
                      desc="photos indexées dont aucun fichier n'est accessible — F5 ou clic droit pour revérifier")
        self._set_status(f"{plural(len(ids), 'photo introuvable', 'photos introuvables')} sur "
                         f"{format_count(self.total_photos())}." if ids else "Tous les fichiers sont présents.")

    # -- recherche par tag (#tag) et autocomplétion --------------------------------------------
    def _tag_query(self, q: str) -> Optional[str]:
        q = q.strip()
        if q.startswith("#"):
            return q[1:].strip()
        if q.lower().startswith("tag:"):
            return q[4:].strip()
        return None

    def search_tag(self, name: str) -> bool:
        tags = self.known_tags()
        match = next((t for t in tags if normalize_text(t) == normalize_text(name)), None)
        if match is None:
            cands = [t for t in tags if normalize_text(name) in normalize_text(t)]
            match = cands[0] if len(cands) == 1 else None
        if match is None:
            self._set_status(f"Aucun tag « {name} »." + (f" Tags existants : {', '.join(tags[:10])}" if tags else ""))
            return True
        self._hide_tag_popup()
        tree = self.ftree if self.mode == MODE_FOLDER else self.tree
        self._refresh_annotations_tree()
        self._show_annotation_view(("tag", match))
        if match in self._tag_names and tree.exists(f"tag:{self._tag_names.index(match)}"):
            tree.item("sec:tags", open=True)
            self._select_silently(tree, f"tag:{self._tag_names.index(match)}")
        self._set_status(f"Tag « {match} » : {plural(self.total, 'photo')}.")
        return True

    def _on_search_key(self, event) -> None:
        if event.keysym in ("Return", "Escape", "Up", "Down"):
            return
        name = self._tag_query(self.search_var.get())
        if name is None or self.mode == MODE_COLLECTIONS:
            self._hide_tag_popup()
            return
        tags = [t for t in self.known_tags() if normalize_text(name) in normalize_text(t)][:10]
        if not tags:
            self._hide_tag_popup()
            return
        if self._tag_popup is None or not self._tag_popup.winfo_exists():
            pop = tk.Toplevel(self.root)
            pop.wm_overrideredirect(True)
            lb = tk.Listbox(pop, activestyle="none", borderwidth=1, relief="solid", highlightthickness=0,
                            font=self.font, bg=COLORS["panel"], fg=COLORS["text"],
                            selectbackground=COLORS["accent_soft"], selectforeground=COLORS["accent_soft_text"])
            lb.pack(fill="both", expand=True)
            lb.bind("<ButtonRelease-1>", lambda e: self._pick_tag())
            pop._lb = lb
            self._tag_popup = pop
        lb = self._tag_popup._lb
        lb.delete(0, "end")
        for t in tags:
            lb.insert("end", "# " + t)
        lb.selection_set(0)
        lb.configure(height=len(tags))
        e = self.search_entry
        self._tag_popup.geometry(f"{max(px(220), e.winfo_width() + px(40))}x"
                                 f"{len(tags) * (self.font.metrics('linespace') + 4) + 4}"
                                 f"+{e.winfo_rootx() - 30}+{e.winfo_rooty() + e.winfo_height() + 6}")
        self._tag_popup.lift()

    def _tag_nav(self, d: int) -> Optional[str]:
        if self._tag_popup is None or not self._tag_popup.winfo_exists():
            return None
        lb = self._tag_popup._lb
        cur = lb.curselection()
        i = max(0, min(lb.size() - 1, (cur[0] if cur else -1) + d))
        lb.selection_clear(0, "end")
        lb.selection_set(i)
        return "break"

    def _pick_tag(self) -> Optional[str]:
        if self._tag_popup is None or not self._tag_popup.winfo_exists():
            return None
        lb = self._tag_popup._lb
        cur = lb.curselection()
        if not cur:
            return None
        name = lb.get(cur[0])[2:]
        self.search_var.set("#" + name)
        self.search_tag(name)
        return "break"

    def _hide_tag_popup(self, _e=None) -> None:
        if self._tag_popup is not None and self._tag_popup.winfo_exists():
            self._tag_popup.destroy()
        self._tag_popup = None

    # -- notes personnelles ---------------------------------------------------------------------
    def note_of(self, p: Photo) -> str:
        try:
            return self.annotations.note_of(*self._key(p))
        except (sqlite3.Error, OSError):
            return ""

    def edit_note(self, p: Photo, parent=None) -> None:
        d = NoteDialog(self, parent or self.root, p, self.note_of(p))
        if d.result is None:
            return
        try:
            self.annotations.set_note(*self._key(p), d.result)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc, parent)
            return
        self._set_status("Note enregistrée (dans iphotor, la photo n'est pas modifiée)." if d.result
                         else "Note supprimée.")
        self._after_annotation_change()

    def rename_tag_dialog(self, name: str) -> None:
        d = TextDialog(self, self.root, "Renommer le tag", f"Renommer le tag « {name} »",
                       "Nouveau nom (un nom existant fusionne les deux tags)", name, icon="tag", ok_text="Renommer")
        if not d.result or clean_tag(d.result) == name:
            return
        try:
            n = self.annotations.rename_tag(self._scope(), name, d.result)
        except (sqlite3.Error, OSError) as exc:
            self._annotation_error(exc)
            return
        if self._annot_sel == ("tag", name):
            self._annot_sel = ("tag", clean_tag(d.result))
        self._set_status(f"Tag « {name} » renommé en « {clean_tag(d.result)} » sur {plural(n, 'photo')}.")
        self._after_annotation_change()

    # -- à propos de la photothèque --------------------------------------------------------------
    def about_library(self) -> None:
        if self.photos is None or self.mode == MODE_COLLECTIONS or self.total_photos() == 0:
            messagebox.showinfo("À propos de la photothèque", "Ouvrez d'abord une bibliothèque ou un dossier.",
                                parent=self.root)
            return
        photos = self.scope_photos("source")
        dates = [p.date for p in photos if p.date is not None and -3.2e9 < p.date < 1.0e9]
        videos = sum(1 for p in photos if p.is_video)
        raws = sum(1 for p in photos if file_ext(p.image_path or p.filename) in RAW_EXTS)
        total, analysed, with_exif = self.metadata_coverage()
        metas = self.meta_records([self.meta_key(p) for p in photos]) if analysed else {}
        name_of = {self.meta_key(p): p.label for p in photos}
        cams: dict[str, int] = {}
        for m in metas.values():
            mk, md = (m.get("make") or "").strip(), (m.get("model") or "").strip()
            cam = md if mk and md.lower().startswith(mk.split()[0].lower()) else " ".join(x for x in (mk, md) if x)
            if cam:
                cams[cam] = cams.get(cam, 0) + 1
        title = os.path.basename(self.library.root) or self.library.root
        rows = []
        if self.mode == MODE_LIBRARY:
            fmt = {LIB_PHOTOS_NEW: "", LIB_PHOTOS: "Photos 1 à 4 (photos.db)"}.get(self.library.kind, "iPhoto")
            meta = self.cache.read_meta()
            if self.library.kind == LIB_PHOTOS_NEW:
                fmt = (meta.get("app_version") or "Photos 5+") + " — Photos.sqlite"
            rows += [("#", "Bibliothèque"), ("Format", fmt)]
            rows += [("•", w, "warn") for w in (meta.get("warnings") or "").splitlines()[:8] if w.strip()]
        rows += [("#", "Contenu"), ("Photos", format_count(len(photos) - videos)), ("Vidéos", format_count(videos)),
                ("Fichiers RAW", format_count(raws)),
                ("Période couverte", f"du {format_date(min(dates), False)} au {format_date(max(dates), False)}"
                 if dates else "inconnue"),
                ("Sans date", format_count(len(photos) - len(dates)))]
        if self.mode == MODE_LIBRARY and self.albums is not None:
            n_alb = len(self.albums.albums_flat())
            n_ev = sum(len(e) for _y, e in self.albums.events_by_year())
            rows += [("Albums", format_count(n_alb)), ("Événements", format_count(n_ev))]
        rows += [("#", "Métadonnées"), ("Analysées", f"{format_count(analysed)} / {format_count(total)}"
                                         + ("" if analysed else " — Outils › Analyser les métadonnées"),
                                         "" if analysed else "warn")]
        if metas:
            sizes = sum(m.get("file_size") or 0 for m in metas.values())
            rows.append(("Taille des fichiers analysés", format_size(sizes)))
            rows.append(("#", "Appareils détectés (EXIF)"))
            rows += [(c, plural(n, "photo")) for c, n in sorted(cams.items(), key=lambda kv: -kv[1])[:12]] or \
                [("—", "aucun appareil indiqué dans les EXIF")]
            big = sorted(metas.values(), key=lambda m: -((m.get("width") or 0) * (m.get("height") or 0)))[:8]
            rows.append(("#", "Plus grandes photos (pixels)"))
            rows += [(name_of.get(m["key"], os.path.basename(m.get("path") or "")),
                      f"{m['width']} × {m['height']} px ({m['width'] * m['height'] / 1e6:.1f} Mpx)".replace(".", ","))
                     for m in big if m.get("width")]
            heavy = sorted(metas.values(), key=lambda m: -(m.get("file_size") or 0))[:5]
            rows.append(("#", "Plus gros fichiers"))
            rows += [(name_of.get(m["key"], os.path.basename(m.get("path") or "")), format_size(m["file_size"]))
                     for m in heavy if m.get("file_size")]
        InfoDialog(self, self.root, "À propos de la photothèque", safe_text(title),
                   "Calculé à partir de l'index local ; les fichiers ne sont pas relus.", rows, icon="library")

    # -- albums intelligents et recherches enregistrées --------------------------------------
    def refresh_smart_entries(self) -> None:
        if self.mode == MODE_LIBRARY:
            t = self.tree
            if self.photos is None or not t.exists("all"):
                return
        elif self.mode == MODE_FOLDER:
            t = self.ftree
            if not self.folder.root or not t.exists("f:"):
                return
        else:
            return
        try:
            smart = self.collections.albums("smart")
            saved = self.collections.searches()
        except (sqlite3.Error, OSError, RuntimeError):
            return
        # V4 (A6) : l'état ouvert / fermé survit à la reconstruction des deux rubriques
        was_open = {iid: bool(t.item(iid, "open")) for iid in ("sec:smart", "sec:saved") if t.exists(iid)}
        for iid in ("sec:smart", "sec:saved"):
            if t.exists(iid):
                t.delete(iid)
        anchor = "sec:tags" if t.exists("sec:tags") else "fav"
        pos = t.index(anchor) + 1 if t.exists(anchor) else 1
        if smart:
            t.insert("", pos, iid="sec:smart", text=" Collections intelligentes", values=(format_count(len(smart)),),
                     tags=("section",), image=self.icons.get("smart", 16, "accent"), open=was_open.get("sec:smart", True))
            for a in smart:
                t.insert("sec:smart", "end", iid=f"smart:{a.id}", text=" " + a.name, values=("",),
                         image=self.icons.get("smart", 16))
            pos += 1
        if saved:
            t.insert("", pos, iid="sec:saved", text=" Recherches enregistrées", values=(format_count(len(saved)),),
                     tags=("section",), image=self.icons.get("search", 16, "accent"),
                     open=was_open.get("sec:saved", False))
            for sid, name, _c in saved:
                t.insert("sec:saved", "end", iid=f"saved:{sid}", text=" " + name, values=("",),
                         image=self.icons.get("search", 16))
        self._regroup_sidebar(t)

    def open_smart(self, album_id: int) -> None:
        a = self.collections.get(album_id)
        if a is None or not a.criteria:
            return
        self.run_advanced_search(a.criteria, title=f"Collection intelligente « {a.name} »", tree_iid=f"smart:{album_id}")

    def _duplicate_smart(self, album_id: int) -> None:
        """V4 : copie d'une collection intelligente (mêmes critères, nouveau nom) ; l'originale est intacte."""
        a = self.collections.get(album_id)
        if a is None:
            return
        d = TextDialog(self, self.root, "Dupliquer", "Dupliquer la collection intelligente", "Nom de la copie",
                       f"{a.name} (copie)", icon="smart", ok_text="Dupliquer")
        if not d.result:
            return
        try:
            new_id = self.collections.duplicate(album_id, d.result)
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Dupliquer", str(exc), parent=self.root)
            return
        self.refresh_smart_entries()
        AdvancedSearchDialog(self, a.criteria, new_id)

    def open_saved_search(self, search_id: int) -> None:
        for sid, name, crit in self.collections.searches():
            if sid == search_id:
                self.run_advanced_search(crit, title=f"Recherche « {name} »", tree_iid=f"saved:{sid}")
                return

    def smart_menu(self, iid: str, x: int, y: int, tree) -> None:
        m = tk.Menu(tree, tearoff=False)
        if iid.startswith("smart:"):
            aid = int(iid[6:])
            a = self.collections.get(aid)
            m.add_command(label="  Modifier les critères…", command=lambda: AdvancedSearchDialog(self, a.criteria, aid),
                          image=self.icons.get("search", 16), compound="left")
            m.add_command(label="  Renommer…", command=lambda: self._rename_valbum(aid))
            m.add_command(label="  Dupliquer…", command=lambda: self._duplicate_smart(aid),
                          image=self.icons.get("copy", 16), compound="left")
            m.add_separator()
            m.add_command(label="  Supprimer la collection intelligente", command=lambda: self._delete_valbum(aid))
        elif iid.startswith("saved:"):
            sid = int(iid[6:])
            crit = next((c for i, _n, c in self.collections.searches() if i == sid), None)
            m.add_command(label="  Ouvrir dans la recherche avancée…", command=lambda: self.open_advanced_search(crit))
            m.add_separator()
            m.add_command(label="  Supprimer la recherche", command=lambda: (self.collections.delete_search(sid),
                                                                             self.refresh_smart_entries()))
        m.tk_popup(x, y)

    # -- chronologie ---------------------------------------------------------------------------
    def _timeline_data(self) -> "tl.Timeline":
        key = (self.mode, self.library.root, self.total_photos())
        if self._timeline is None or self._timeline_key != key:
            if self.mode == MODE_LIBRARY:
                rows = self.con.execute("SELECT id, date FROM photos").fetchall()
                items = [(r[0], storage.apple_to_unix(r[1])) for r in rows]
            else:
                items = [(p.id, storage.apple_to_unix(p.date)) for p in self.folder.photos]
            self._timeline = tl.Timeline.build(items)
            valid = {i for i, ts in items if tl._valid(ts) is not None}
            self._tl_unknown = [i for i, _t in items if i not in valid]
            self._timeline_key = key
        return self._timeline

    def show_timeline(self, level: str = "years", year: Optional[int] = None, month: Optional[int] = None,
                      push: bool = True) -> None:
        if self.photos is None or self.mode == MODE_COLLECTIONS:
            return
        if push and self.view.kind in ("timeline", "date") and level != "years":
            self._tl_stack.append(self.view)
        elif level == "years":
            self._tl_stack = []
        t = self._timeline_data()
        if level == "years":
            title = "Chronologie"
        elif level == "months":
            title = f"Chronologie · {year}"
        else:
            title = f"Chronologie · {tl.MONTHS_FR[month - 1].capitalize()} {year}"
        self._annot_sel = None
        self.folder.date_range = None
        self.set_view(View("timeline", level=level, year=year, month=month, title=title))

    def _timeline_periods(self) -> list:
        t = self._timeline_data()
        v = self.view
        if v.level == "years":
            return t.year_periods()
        if v.level == "months":
            return t.month_periods(v.year)
        return t.day_periods(v.year, v.month)

    def _timeline_photo(self, pid: Optional[int]) -> Optional[Photo]:
        if pid is None:
            return None
        return self.photos.get(pid) if self.mode == MODE_LIBRARY else self.folder.get(pid)

    def open_period(self, per) -> None:
        v = self.view
        if per.level == "year":
            self.show_timeline("months", per.year)
        elif per.level == "month" and per.count:
            self.show_timeline("days", per.year, per.month)
        elif per.level == "day":
            self._tl_stack.append(v)
            self._open_range(per.start, per.end, f"Photos du {per.label}")
        elif per.level == "unknown":
            self._tl_stack.append(v)
            self.show_ids(self._tl_unknown, "Photos sans date exploitable", tree_iid="timeline")
        self._update_back()

    def _open_range(self, start_unix: float, end_unix: float, title: str) -> None:
        """Photos prises dans [start, end[ (bornes Unix), dans la grille."""
        start, end = storage.unix_to_apple(start_unix), storage.unix_to_apple(end_unix)
        if self.mode == MODE_LIBRARY:
            self.set_view(View("date", start=start, end=end, title=title))
        else:
            f = self.folder
            f.only, f.subdir = None, None
            f.date_range = (start, end)
            f.range_title = title
            f.refresh()
            self.photos = f
            self.set_view(self._folder_view())

    def timeline_step(self, step: int) -> None:
        """V4 : année ou mois voisin ayant des photos, au même niveau de la chronologie."""
        v = self.view
        if v.kind != "timeline" or v.level == "years":
            return
        t = self._timeline_data()
        if v.level == "months":
            k = t.adjacent(v.year, step=step)
            if k:
                self.show_timeline("months", k[0], push=False)
        else:
            k = t.adjacent(v.year, v.month, step)
            if k:
                self.show_timeline("days", k[0], k[1], push=False)
        self._update_back()

    def timeline_photos(self) -> None:
        """V4 : toutes les photos de l'année ou du mois affiché, sans descendre jusqu'au jour."""
        v = self.view
        if v.kind != "timeline" or v.level == "years":
            return
        month = v.month if v.level == "days" else None
        start, end = tl._bounds(v.year, month)
        title = (f"Photos de {v.year}" if month is None
                 else f"Photos de {tl.MONTHS_FR[month - 1]} {v.year}")
        self._tl_stack.append(v)
        self._open_range(start, end, title)
        self._update_back()

    def _period_name(self, key: Optional[tuple]) -> str:
        if not key:
            return ""
        return str(key[0]) if len(key) == 1 else f"{tl.MONTHS_FR[key[1] - 1].capitalize()} {key[0]}"

    def timeline_back(self) -> None:
        if not self._tl_stack:
            self.show_timeline("years", push=False)
            return
        prev = self._tl_stack.pop()
        self.folder.date_range = None
        if prev.kind == "timeline":
            self.set_view(prev)
        self._update_back()

    def _update_back(self) -> None:
        show = (self.view.kind == "timeline" and self.view.level != "years") or bool(self._tl_stack)
        show = show and self._tree_current() == "timeline"
        if show and not self.btn_back.winfo_ismapped():
            self.btn_back.pack(side="left", padx=(0, SPACE_M), anchor="n", before=self.header_left)
        elif not show and self.btn_back.winfo_ismapped():
            self.btn_back.pack_forget()
        # V4 : navigation latérale et « Voir les photos » aux niveaux mois et jours
        v = self.view
        nav = v.kind == "timeline" and v.level in ("months", "days") and self.photos is not None
        if nav:
            t = self._timeline_data()
            month = v.month if v.level == "days" else None
            prev, nxt = t.adjacent(v.year, month, -1), t.adjacent(v.year, month, 1)
            self.btn_tl_prev.state(["!disabled"] if prev else ["disabled"])
            self.btn_tl_next.state(["!disabled"] if nxt else ["disabled"])
            self.tl_prev_tip.text = f"Période précédente : {self._period_name(prev)}" if prev else "Aucune période avant"
            self.tl_next_tip.text = f"Période suivante : {self._period_name(nxt)}" if nxt else "Aucune période après"
            n = t.months.get((v.year, month), [0])[0] if month else t.years.get(v.year, [0])[0]
            self.btn_tl_photos.configure(text=f"Voir les {format_count(n)} photos" if n > 1 else "Voir la photo")
            if not self.tl_nav.winfo_manager():
                self.tl_nav.pack(side="left", padx=(0, SPACE_M), anchor="n", before=self.header_left)
            if self.btn_back.winfo_manager():      # toujours dans l'ordre : Retour, ‹ ›, Voir les photos
                self.btn_back.pack_configure(before=self.tl_nav)
        elif self.tl_nav.winfo_manager():
            self.tl_nav.pack_forget()

    def _tree_current(self) -> str:
        t = {MODE_LIBRARY: self.tree, MODE_FOLDER: self.ftree}.get(self.mode, getattr(self, "ctree", self.tree))
        sel = t.selection()
        return sel[0] if sel else ""

    def _draw_period(self, i: int, per) -> None:
        c = self.canvas
        x, y = self._tile_origin(i)
        tag = f"t{i}"
        empty = per.level in ("gap",) or (per.level == "month" and per.count == 0)
        c.create_image(x, y, image=self.card_image("hover" if self.hover_index == i and not empty else "normal"),
                       anchor="nw", tags=(tag, f"bg{i}"))
        wx, wy = x + (self.tile_w - self.thumb) // 2, y + 12
        cx, cy = wx + self.thumb // 2, wy + self.thumb // 2
        c.create_image(wx, wy, image=self.well_image(), anchor="nw", tags=(tag,))
        state = self.tile_images.get(i)
        if isinstance(state, dict) and state.get("img") is not None:
            c.create_image(cx, cy, image=state["img"], tags=(tag,))
        else:
            icon = "event" if per.level != "unknown" else "warning"
            c.create_image(cx, cy - (8 if empty else 0), image=self.icons.get(icon, 32, "faint"), tags=(tag,))
            if empty:
                c.create_text(cx, cy + 24, text="Aucune photo", fill=COLORS["muted"], font=self.font_small, tags=(tag,))
        if per.top and per.count:
            w = self.font_badge.measure("LA PLUS RICHE") + 30
            ph = max(20, self.font_badge.metrics("linespace") + 4)
            c.create_image(wx + 6, wy + 6, image=self.pill_image(w, ph), anchor="nw", tags=(tag,))
            c.create_image(wx + 15, wy + 6 + ph // 2, image=self.icons.get("star_fill", 10, "star"), tags=(tag,))
            c.create_text(wx + 24, wy + 6 + ph // 2, text="LA PLUS RICHE", fill=COLORS["on_overlay"], font=self.font_badge,
                          anchor="w", tags=(tag,))
        ty = wy + self.thumb + px(8)
        c.create_text(x + 14, ty, text=self._truncate(per.label, self.font_bold, self.tile_w - 28), anchor="nw",
                      fill=COLORS["faint"] if empty else COLORS["text"], font=self.font_bold, tags=(tag,))
        sub = ("Période sans photo" if per.level == "gap" else plural(per.count, "photo"))
        if per.count and per.level in ("year", "month"):     # V4 : jours de prise de vue de la période
            days = self._timeline_data().active_days(per.year, per.month if per.level == "month" else None)
            sub = self._truncate(f"{sub} · {plural(days, 'jour')}", self.font_small, self.tile_w - 28)
        c.create_text(x + 14, ty + self.font_bold.metrics("linespace") + px(2), text=sub, anchor="nw",
                      fill=COLORS["muted"], font=self.font_small, tags=(tag,))

    # -- collections (albums virtuels) --------------------------------------------------------
    def _populate_ctree(self) -> None:
        self.root.after_idle(self._update_basket_count)
        t = self.ctree
        sel = t.selection()
        t.delete(*t.get_children())
        try:
            albums = self.collections.albums("manual")
        except (sqlite3.Error, OSError, RuntimeError) as exc:
            t.insert("", "end", text=f" Collections illisibles : {exc}", tags=("error",),
                     image=self.icons.get("warning", 16, "missing"))
            return
        h = self._history
        t.insert("", "end", iid="hist", text=" Historique des bibliothèques",
                 values=(format_count(len(h["photos"])) if h else "",), tags=("section",),
                 open=bool(h) and t.exists("hist") is False, image=self.icons.get("event", 16, "accent"))
        if h:
            for y in sorted(h["years"], reverse=True):
                if y:
                    t.insert("hist", "end", iid=f"hist:{y}", text=f" {y}", values=(format_count(h["years"][y]),),
                             image=self.icons.get("event", 16))
            if h["years"].get(0):
                t.insert("hist", "end", iid="hist:0", text=" Sans date", values=(format_count(h["years"][0]),),
                         image=self.icons.get("event", 16), tags=("empty",))
        fh = self._fhistory
        t.insert("", "end", iid="fhist", text=" Historique des dossiers",
                 values=(format_count(len(fh["rows"])) if fh else "",), tags=("section",),
                 open=bool(fh), image=self.icons.get("folder_open", 16, "accent"))
        if fh:
            for y in sorted(fh["years"], reverse=True):
                if y:
                    t.insert("fhist", "end", iid=f"fhist:{y}", text=f" {y}", values=(format_count(fh["years"][y]),),
                             image=self.icons.get("event", 16))
            if fh["years"].get(0):
                t.insert("fhist", "end", iid="fhist:0", text=" Sans date", values=(format_count(fh["years"][0]),),
                         image=self.icons.get("event", 16), tags=("empty",))
        try:
            bid = self.basket_id()
            bcount = self.collections.get(bid).count
            t.insert("", "end", iid=f"va:{bid}", text=f" {self.BASKET_NAME}", values=(format_count(bcount),),
                     tags=("section",), image=self.icons.get("folder_arrow", 16, "accent"))
        except (sqlite3.Error, OSError, RuntimeError, AttributeError):
            pass
        t.insert("", "end", iid="sec:valbums", text=" Albums virtuels", values=(format_count(len(albums)),),
                 tags=("section",), open=True, image=self.icons.get("album", 16, "accent"))
        for a in albums:
            t.insert("sec:valbums", "end", iid=f"va:{a.id}", text=" " + a.name, values=(format_count(a.count),),
                     image=self.icons.get("album", 16), tags=("empty",) if a.count == 0 else ())
        if not albums:
            t.insert("sec:valbums", "end", iid="va:none", text="Aucun album : sélectionnez des photos puis "
                     "« Album virtuel… »", tags=("empty",))
        self._regroup_sidebar(t)
        if sel and t.exists(sel[0]):
            self._select_silently(t, sel[0])

    def _on_ctree_select(self, _event=None) -> None:
        if self._skip_special_row(self.ctree):
            return
        if self.mode != MODE_COLLECTIONS or self._tree_silent:
            return
        sel = self.ctree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == "hist":
            self.open_history()
            return
        if iid.startswith("hist:"):
            self.open_history(int(iid[5:]))
            return
        if iid == "fhist":
            self.open_history(kind="dir")
            return
        if iid.startswith("fhist:"):
            self.open_history(int(iid[6:]), kind="dir")
            return
        self._leave_history()
        if iid.startswith("va:") and iid != "va:none":
            self.open_valbum(int(iid[3:]))
        elif iid == "sec:valbums":
            self.set_view(View("empty", title="Albums virtuels"),
                          message="Un album virtuel regroupe des photos de plusieurs bibliothèques et dossiers, "
                                  "sans copier ni déplacer les fichiers.\n\nSélectionnez des photos (Ctrl+clic), puis "
                                  "« Album virtuel… » dans la barre de sélection.")

    def open_valbum(self, album_id: int) -> None:
        a = self.collections.get(album_id)
        if a is None:
            return
        items = self.collections.items(album_id)
        self._leave_history()
        b = CollectionBrowser()
        b.load_items(items)
        self.coll_browser = b
        self.library.set_items(items)
        self.photos = b
        self.current_valbum = album_id
        self.set_view(View("valbum", album_id=album_id, title=f"Album virtuel : {a.name}"))

    # -- historique de toutes les bibliothèques (2.16) ------------------------------------------
    def open_history(self, year: Optional[int] = None, reload: bool = False, kind: str = "lib") -> None:
        """Historique : toutes les photos des bibliothèques déjà ouvertes (kind « lib »), ou toutes les images
        des dossiers déjà ouverts (« dir », 2.17), récentes d'abord. year : une année, 0 : sans date.
        Lecture des index et instantanés d'iphotor seulement : rien n'est lu dans les sources."""
        if self.home_visible:
            self.leave_home()
        if self.mode != MODE_COLLECTIONS:
            self.mode_var.set(MODE_COLLECTIONS)
            self.set_mode(MODE_COLLECTIONS)
        attr = "_history" if kind == "lib" else "_fhistory"
        if getattr(self, attr) is None or reload:
            loader = load_history if kind == "lib" else load_folder_history

            def work(task):
                return loader(task.cancel.is_set, lambda msg: setattr(task, "text", msg))

            def done(res, error):
                if error is not None:
                    messagebox.showerror("Historique", str(error), parent=self.root)
                    return
                if not res:
                    self._set_status("Chargement de l'historique annulé.")
                    return
                setattr(self, attr, res)
                self._populate_ctree()
                self.open_history(year, kind=kind)

            what = ("Lecture des index des bibliothèques déjà ouvertes" if kind == "lib" else
                    "Lecture des listes d'images des dossiers déjà ouverts")
            TaskDialog(self, self.root, "Historique", what + " (lecture seule)", work, done,
                       icon="event" if kind == "lib" else "folder_open")
            return
        h = getattr(self, attr)
        if kind == "lib":
            b = HistoryBrowser()
            b.load_history(h["photos"], h["origin"])
        else:
            b = FolderHistoryBrowser(h["rows"])
        if year == 0:
            b.no_date = True
            b.refresh()
        elif year:
            start = unix_to_interval(time.mktime((year, 1, 1, 0, 0, 0, 0, 0, -1)))
            end = unix_to_interval(time.mktime((year + 1, 1, 1, 0, 0, 0, 0, 0, -1)))
            b.date_range = (start, end)
            b.refresh()
        self._enter_history(kind, h)
        if kind == "lib":
            self.hist_browser = b
        self.photos = b
        self.current_valbum = None
        base = "Historique des bibliothèques" if kind == "lib" else "Historique des dossiers"
        title = base + ("" if year is None else (" · sans date" if year == 0 else f" · {year}"))
        prefix = "hist" if kind == "lib" else "fhist"
        iid = prefix if year is None else f"{prefix}:{year}"
        if self.ctree.exists(iid):
            self._select_silently(self.ctree, iid)
        self.set_view(View("history", year=year, title=title, query=kind))

    def _enter_history(self, kind: str, h: dict) -> None:
        if not isinstance(self.library, (HistoryLibrary, FolderHistoryLibrary)):
            self._coll_parts = (self.library, self.cache, self.loader)
        if kind == "lib":
            if self._hist_parts is None:
                hl = HistoryLibrary(self._protected_roots)
                hc = HistoryThumbCache(hl, self)
                self._hist_parts = (hl, hc, ThumbnailLoader(hl, hc))
            parts = self._hist_parts
            parts[0].roots = [lib["root"] for lib in h["libs"]]
        else:
            if self._fhist_parts is None:
                fl = FolderHistoryLibrary(self._protected_roots)
                fc = FolderHistoryThumbCache(fl)
                self._fhist_parts = (fl, fc, ThumbnailLoader(fl, fc))
            parts = self._fhist_parts
            parts[0]._dirs = set(h["roots"])
        if self.library is not parts[0]:
            self.loader.cancel_pending()
            self.library, self.cache, self.loader = parts

    def _leave_history(self) -> None:
        if isinstance(self.library, (HistoryLibrary, FolderHistoryLibrary)) and self._coll_parts is not None:
            self.loader.cancel_pending()
            self.library, self.cache, self.loader = self._coll_parts
            self.hist_browser = None

    def _history_root(self, p: Photo) -> str:
        return p.ref[0][4:] if p.ref and str(p.ref[0]).startswith("bib:") else ""

    def _history_click(self, p: Photo) -> bool:
        """Vrai si la photo peut s'ouvrir (sa bibliothèque, ou son fichier, est accessible) ; sinon, dit
        quelle bibliothèque ou quel dossier ouvrir."""
        if p.source == "folder":
            if os.path.isfile(p.image_path):
                return True
            folder = os.path.dirname(p.image_path)
            if os.path.isdir(folder):
                messagebox.showinfo("Historique", f"« {p.filename} » n'est plus dans le dossier\n"
                                    f"{safe_text(folder)}\n\n(déplacé, renommé ou supprimé depuis la dernière visite).",
                                    parent=self.root)
                return False
            if messagebox.askyesno(
                    "Historique",
                    f"Cette image se trouvait dans le dossier « {safe_text(os.path.basename(folder))} »\n"
                    f"({safe_text(folder)}),\nqui n'est pas accessible en ce moment (disque débranché ?).\n\n"
                    "Branchez le disque, puis ouvrez ce dossier (Ouvrir ▾ › Un dossier d'images…) pour voir "
                    "l'image.\n\nRéessayer d'ouvrir le dossier maintenant ?", parent=self.root):
                self.open_history_folder(p)
            return False
        root = self._history_root(p)
        if not root or LibraryManager(root).is_available():
            return True
        name = safe_text(os.path.basename(root) or root)
        if messagebox.askyesno(
                "Historique",
                f"Cette photo vient de la bibliothèque « {name} »\n({safe_text(os.path.dirname(root))}),\n"
                "qui n'est pas accessible en ce moment (disque débranché ?).\n\n"
                f"Branchez le disque, puis ouvrez « {name} » (Ouvrir ▾ › Bibliothèques récentes) pour voir la "
                "photo.\n\nOuvrir cette bibliothèque maintenant ?", parent=self.root):
            self.open_history_library(p)
        return False

    def open_history_folder(self, p: Photo) -> None:
        folder = os.path.dirname(p.image_path)
        if not os.path.isdir(folder):
            messagebox.showwarning("Historique", f"Le dossier est toujours inaccessible :\n{safe_text(folder)}",
                                   parent=self.root)
            return
        self.mode_var.set(MODE_FOLDER)
        self.set_mode(MODE_FOLDER)
        self.open_folder(folder)

    def open_history_library(self, p: Photo) -> None:
        root = self._history_root(p)
        if not root:
            return
        if not LibraryManager(root).is_available():
            messagebox.showwarning("Historique", LibraryManager(root).unavailable_message(), parent=self.root)
            return
        self.mode_var.set(MODE_LIBRARY)
        self.set_mode(MODE_LIBRARY)
        if os.path.abspath(root) != os.path.abspath(self.library.root):
            self.switch_library(root)

    def valbum_menu(self, iid: str, x: int, y: int) -> None:
        m = tk.Menu(self.ctree, tearoff=False)
        ic = self.icons
        if iid.startswith("hist") or iid.startswith("fhist"):
            kind = "dir" if iid.startswith("fhist") else "lib"
            m.add_command(label="  Relire l'historique (" + ("dossiers" if kind == "dir" else "bibliothèques")
                          + " ouverts depuis)", command=lambda: self.open_history(reload=True, kind=kind),
                          image=ic.get("event", 16), compound="left")
            m.tk_popup(x, y)
            return
        m.add_command(label="  Nouvel album virtuel…", command=self.new_valbum, image=ic.get("album", 16), compound="left")
        alb = self.collections.get(int(iid[3:])) if iid.startswith("va:") and iid != "va:none" else None
        if alb is not None and alb.kind == "basket":
            aid = alb.id
            m.delete(0, "end")
            m.add_command(label="  Copier tout le panier vers un dossier…", command=lambda: self._copy_valbum(aid),
                          image=ic.get("folder_arrow", 16), compound="left")
            m.add_command(label="  Exporter les métadonnées…", command=lambda: (self.open_valbum(aid),
                                                                                ExportDialog(self, self.root, "view")))
            m.add_command(label="  Diaporama", command=lambda: (self.open_valbum(aid), self.start_slideshow("view")))
            m.add_separator()
            m.add_command(label="  Vider le panier (les photos ne sont pas touchées)", command=self.empty_basket)
        elif alb is not None:
            aid = alb.id
            m.add_separator()
            m.add_command(label="  Renommer…", command=lambda: self._rename_valbum(aid))
            m.add_command(label="  Propriétés", command=lambda: self._valbum_properties(aid),
                          image=ic.get("info", 16), compound="left")
            m.add_command(label="  Retrouver les photos introuvables…", command=lambda: self._relocate_valbum(aid),
                          image=ic.get("search", 16), compound="left")
            m.add_separator()
            m.add_command(label="  Diaporama", command=lambda: (self.open_valbum(aid), self.start_slideshow("view")))
            m.add_command(label="  Copier les photos vers un dossier…",
                          command=lambda: self._copy_valbum(aid), image=ic.get("folder_arrow", 16), compound="left")
            m.add_command(label="  Exporter les métadonnées…", command=lambda: (self.open_valbum(aid),
                                                                                ExportDialog(self, self.root, "view")))
            m.add_separator()
            m.add_command(label="  Supprimer l'album (les photos ne sont pas supprimées)",
                          command=lambda: self._delete_valbum(aid))
        m.tk_popup(x, y)

    def new_valbum(self) -> None:
        d = TextDialog(self, self.root, "Nouvel album virtuel", "Nouvel album virtuel", "Nom de l'album",
                       icon="album", ok_text="Créer")
        if d.result:
            aid = self.collections.create(d.result)
            if self.mode == MODE_COLLECTIONS:
                self._populate_ctree()
                self.ctree.selection_set(f"va:{aid}")

    def _rename_valbum(self, aid: int) -> None:
        a = self.collections.get(aid)
        if a is None:
            return
        d = TextDialog(self, self.root, "Renommer", "Renommer l'album", "Nouveau nom", a.name, icon="album",
                       ok_text="Renommer")
        if d.result:
            self.collections.rename(aid, d.result)
            self._populate_ctree() if self.mode == MODE_COLLECTIONS else self.refresh_smart_entries()

    def _delete_valbum(self, aid: int) -> None:
        a = self.collections.get(aid)
        if a is None:
            return
        what = "la collection intelligente" if a.kind == "smart" else "l'album virtuel"
        if not messagebox.askyesno("Supprimer", f"Supprimer {what} « {a.name} » ?\n\nSeules les références sont "
                                   "supprimées : aucune photo n'est effacée.", parent=self.root):
            return
        self.collections.delete(aid)
        if a.kind == "smart":
            self.refresh_smart_entries()
        else:
            self._populate_ctree()
            if self.current_valbum == aid:
                self.current_valbum = None
                self.photos = None
                self.set_view(View("empty", title="Albums virtuels"))

    def _valbum_properties(self, aid: int) -> None:
        a = self.collections.get(aid)
        items = self.collections.items(aid)
        scopes: dict[str, int] = {}
        for i in items:
            label = "Dossiers" if i.scope == FILES_SCOPE else os.path.basename(i.scope[4:]) or i.scope
            scopes[label] = scopes.get(label, 0) + 1
        missing = [i for i in items if not i.exists]
        rows = [("#", "Album virtuel"), ("Nom", a.name), ("Photos", format_count(len(items))),
                ("Introuvables", format_count(len(missing)), "warn" if missing else ""),
                ("Créé le", format_date(storage.unix_to_apple(a.created)) if a.created else "—"),
                ("Modifié le", format_date(storage.unix_to_apple(a.modified)) if a.modified else "—"),
                ("#", "Sources")] + [(k, format_count(v)) for k, v in sorted(scopes.items())]
        if missing:
            rows += [("#", "Références introuvables (extrait)")] + [(i.filename, safe_text(i.path), "warn")
                                                                     for i in missing[:30]]
        InfoDialog(self, self.root, "Album virtuel", a.name, "Les albums virtuels ne contiennent que des références.",
                   rows, icon="album")

    def _relocate_valbum(self, aid: int) -> None:
        missing = [i for i in self.collections.items(aid) if not i.exists]
        if not missing:
            messagebox.showinfo("Retrouver", "Toutes les photos de cet album sont accessibles.", parent=self.root)
            return
        folder = filedialog.askdirectory(parent=self.root, mustexist=True,
                                         title=f"Dossier où chercher les {len(missing)} photo(s) introuvable(s)")
        if not folder:
            return
        old_common = os.path.commonpath([os.path.dirname(i.path) for i in missing if i.path]) if all(
            i.path for i in missing) else ""

        def work(task):
            task.text = "Recherche par nom et taille (lecture seule)…"
            n = 0
            if old_common and old_common != "/":
                n = self.collections.relocate(aid, old_common, folder)
            return n + self.collections.find_by_name(aid, folder, cancelled=task.cancel.is_set)

        def done(n, error):
            if error is not None:
                messagebox.showerror("Retrouver", str(error), parent=self.root)
                return
            left = sum(1 for i in self.collections.items(aid) if not i.exists)
            messagebox.showinfo("Retrouver", f"{plural(n or 0, 'référence retrouvée', 'références retrouvées')}."
                                + (f"\n{left} photo(s) restent introuvables." if left else ""), parent=self.root)
            self._populate_ctree()
            if self.current_valbum == aid:
                self.open_valbum(aid)

        TaskDialog(self, self.root, "Retrouver", "Recherche des photos introuvables", work, done, icon="search")

    def _copy_valbum(self, aid: int) -> None:
        a = self.collections.get(aid)
        self.open_valbum(aid)
        photos = self.coll_browser.page(None, 0, self.coll_browser.count())
        self._start_copy([(p, "") for p in photos], f"l'album virtuel « {a.name} »", plural(len(photos), "photo"), a.name)

    def valbum_remove_selection(self) -> None:
        if self.current_valbum is None:
            return
        refs = [p.ref for p in self.selected_photos() if p.ref]
        n = self.collections.remove(self.current_valbum, refs)
        self.clear_selection()
        self._set_status(f"{plural(n, 'photo retirée', 'photos retirées')} de l'album virtuel (fichiers intacts).")
        self.open_valbum(self.current_valbum)
        self._populate_ctree()

    def valbum_move_selection(self, delta: int) -> None:
        if self.current_valbum is None:
            return
        refs = [p.ref for p in self.selected_photos() if p.ref]
        self.collections.move(self.current_valbum, refs, delta)
        keep = set(refs)
        self.open_valbum(self.current_valbum)
        self.selection = {self.photo_key(p): p for p in self.coll_browser.photos if p.ref in keep}
        self._selection_changed()

    # -- portées (sélection / vue / source) ------------------------------------------------------
    def scope_photos(self, scope: str) -> list[Photo]:
        if scope == "selection":
            return self.selected_photos()
        if self.photos is None:
            return []
        if scope == "view":
            if self.view.kind in ("empty", "timeline"):
                return []
            return self.photos.page(self.view, 0, self.total)
        if self.mode == MODE_LIBRARY:
            return self.photos.page(View("all"), 0, self.total_photos())
        return list(getattr(self.photos, "photos", []))

    def scope_count(self, scope: str) -> int:
        if scope == "selection":
            return len(self.selection)
        if scope == "view":
            return 0 if self.view.kind in ("empty", "timeline") else self.total
        return self.total_photos()

    def build_records(self, photos: list, for_stats: bool = False) -> list[dict]:
        """Enregistrements pour l'export et les statistiques (index + métadonnées + annotations).
        for_stats : ajoute l'empreinte SHA-256, le premier nom de lieu Apple et la position `_i`."""
        keys = [self.meta_key(p) for p in photos]
        metas = self.meta_records(keys)
        snap = self.annotation_source()
        fav = snap.favorites()
        tag_of: dict[str, list] = {}
        for t, ks in snap.tags.items():
            for k in ks:
                tag_of.setdefault(k, []).append(t)
        terms: dict[str, list] = {}
        places: dict[str, str] = {}
        if self.mode == MODE_LIBRARY and os.path.isfile(self.meta_path()):
            try:
                con = self.meta_index().connect()
                for r in con.execute("SELECT key, value FROM apple_terms WHERE kind = 'keyword'"):
                    terms.setdefault(r[0], []).append(r[1])
                if for_stats:
                    for r in con.execute("SELECT key, value FROM apple_terms WHERE kind = 'place'"):
                        places.setdefault(r[0], r[1])
                con.close()
            except sqlite3.Error:
                pass
        out = []
        for p, mk in zip(photos, keys):
            ak = self._key(p)[1]
            m = metas.get(mk, {})
            rec = {k: m.get(k) for k in ("status", "width", "height", "has_exif", "make", "model", "lens", "focal",
                                         "focal35", "aperture", "exposure", "iso", "taken", "gps_lat", "gps_lon",
                                         "gps_alt", "flash", "exposure_program", "lens_make")}
            rec.update(filename=p.filename, media_type=p.media_type, caption=p.caption, comment=p.comment,
                       rating=p.rating or None, event=p.event_name,
                       path=m.get("path") or (p.image_path if p.source == "folder" else self.library.to_linux(p.image_path)),
                       date=storage.apple_to_unix(p.date), file_size=m.get("file_size") or p.size or None,
                       favorite=ak in fav, tags=sorted(tag_of.get(ak, []), key=normalize_text),
                       note=snap.notes().get(ak, ""),
                       keywords=sorted(terms.get(mk, [])))
            if for_stats:
                rec.update(sha256=m.get("sha256"), place=places.get(mk), _i=len(out))
            out.append(rec)
        return out

    # -- export -----------------------------------------------------------------------------
    def export_metadata(self, scope: str, fmt: str, fields: list, path: str) -> None:
        photos = self.scope_photos(scope)
        if not photos:
            messagebox.showinfo("Export", "Aucune photo à exporter.", parent=self.root)
            return
        records = self.build_records(photos)
        protected = self._protected_roots()

        def work(task):
            task.total = len(records)

            def prog(n):
                task.done = n
                task.text = f"{format_count(n)} / {format_count(len(records))} photos"
            return mexport.write(path, fmt, records, fields, protected, task.cancel, prog)

        def done(n, error):
            if isinstance(error, InterruptedError):
                self._set_status("Export annulé : aucun fichier écrit.")
            elif error is not None:
                messagebox.showerror("Export", f"Export impossible :\n{error}", parent=self.root)
            else:
                self._set_status(f"Export {fmt.upper()} : {plural(n, 'photo')} dans {safe_text(path)}")
                messagebox.showinfo("Export terminé", f"{plural(n, 'photo exportée', 'photos exportées')} dans :\n"
                                    f"{safe_text(path)}", parent=self.root)

        TaskDialog(self, self.root, "Export", f"Export de {plural(len(records), 'photo')} en {fmt.upper()}", work, done,
                   icon="file")

    def export_gallery(self, scope: str, dest: str) -> None:
        photos = [p for p in self.scope_photos(scope) if not p.is_video]
        if not photos:
            messagebox.showinfo("Galerie", "Aucune photo à exporter.", parent=self.root)
            return
        records = self.build_records(photos)
        lib, protected = self.library, self._protected_roots()
        title = self.view.title if scope == "view" else ("Sélection" if scope == "selection" else
                                                        (os.path.basename(lib.root) or "Photothèque"))

        def work(task):
            task.total = len(photos)
            for rec, p in zip(records, photos):
                rec["path"] = lib.find_display_file(p, for_thumbnail=False)[0] or ""

            def prog(n):
                task.done = n
                task.text = f"{format_count(n)} / {format_count(len(photos))} images préparées"
            return mexport.write_gallery(dest, safe_text(title), records,
                                         lambda path, side: load_pil_image(path, side, side), protected,
                                         task.cancel, prog)

        def done(n, error):
            if error is not None:
                messagebox.showerror("Galerie", f"Création impossible :\n{error}", parent=self.root)
                return
            self._set_status(f"Galerie HTML : {plural(n, 'photo')} dans {safe_text(dest)}")
            if messagebox.askyesno("Galerie créée", f"Galerie de {plural(n, 'photo')} créée dans :\n{safe_text(dest)}"
                                   "\n\nL'ouvrir dans le navigateur ?", parent=self.root):
                try:
                    osutil.open_external(os.path.join(dest, "index.html"))
                except OSError:
                    pass

        TaskDialog(self, self.root, "Galerie HTML", f"Création d'une galerie de {plural(len(photos), 'photo')}",
                   work, done, icon="photos")

    # -- statistiques ------------------------------------------------------------------------
    def compute_stats(self, scope: str, done: Callable) -> None:
        photos = self.scope_photos(scope)
        cache_key = (self.mode, self.library.root, scope, len(photos),
                     os.path.getmtime(self.meta_path()) if os.path.isfile(self.meta_path()) else 0,
                     self.view.title if scope == "view" else "", tuple(sorted(self.selection)) if scope == "selection" else ())
        if self._stats_cache.get("key") == cache_key:
            done(self._stats_cache["value"], None)
            return
        records = self.build_records(photos, for_stats=True)
        keys = {self.meta_key(p) for p in photos if not p.is_video}
        meta = self.meta_index() if os.path.isfile(self.meta_path()) else None

        def work():
            extra = {"pending": len(keys), "last": None}
            if meta is not None:
                con = meta.connect()
                try:
                    seen = set()
                    last = None
                    for k, upd in con.execute("SELECT key, updated FROM photo_meta"):
                        if k in keys:
                            seen.add(k)
                            if upd and (last is None or upd > last):
                                last = upd
                    extra = {"pending": len(keys) - len(seen), "last": last}
                finally:
                    con.close()
            info = statlib.prepare(records)
            result = statlib.compute(records, extra, info["suspect_years"])
            result.update(_records=records, _photos=photos, _suspect=info["suspect_years"])
            return result

        def finished(result, error):
            if error is None:
                self._stats_cache = {"key": cache_key, "value": result}
            done(result, error)
        self._run_background(work, finished)

    # -- nuages (2.9) ----------------------------------------------------------------------------
    def open_clouds(self) -> None:
        if self.mode != MODE_LIBRARY or self.photos is None or self.con is None:
            messagebox.showinfo("Nuages", "Les nuages de mots-clés et de commentaires portent sur une bibliothèque "
                                "iPhoto ou Photos. Ouvrez d'abord une bibliothèque.", parent=self.root)
            return
        win = getattr(self, "_clouds_win", None)
        if win is not None and win.win.winfo_exists():
            win.win.lift()
            return
        self._clouds_win = NuagesWindow(self)

    def cloud_data(self, done: Callable) -> None:
        """Prépare les nuages en arrière-plan ; done((termes, commentaires, fichier, reconstruit), erreur)."""
        cache = self.cache
        index_path = cache.index_path
        uri = osutil.sqlite_uri(index_path)
        store = os.path.join(cache.cache_dir, nuageslib.STORE_NAME)
        self.library.assert_outside(store)
        snap = self.annotation_source()            # tags lus ici : la connexion appartient au fil Tk
        tags = {t: set(keys) for t, keys in snap.tags.items()}
        meta = self.meta_index() if os.path.isfile(self.meta_path()) else None

        def work():
            built = False
            if not nuageslib.store_is_current(store, index_path):
                nuageslib.build_store(uri, index_path, store)
                built = True
            terms = nuageslib.load_terms(store)
            comments = nuageslib.load_comments(store)
            con = sqlite3.connect(uri, uri=True)
            try:
                by_guid = {g: i for i, g in con.execute("SELECT id, guid FROM photos") if g}
            finally:
                con.close()

            def ids_of(keys):
                out = []
                for k in keys:
                    if k.startswith("id:") and k[3:].isdigit():
                        out.append(int(k[3:]))
                    elif k in by_guid:
                        out.append(by_guid[k])
                return out
            for tag, keys in tags.items():
                nuageslib.merge_terms(terms, tag, ids_of(keys), "tag")
            if meta is not None:
                try:
                    mcon = meta.connect()
                    try:
                        kw: dict = {}
                        for key, value in mcon.execute("SELECT key, value FROM apple_terms WHERE kind = 'keyword'"):
                            kw.setdefault(value, []).append(key)
                    finally:
                        mcon.close()
                    for value, keys in kw.items():
                        nuageslib.merge_terms(terms, value, ids_of(keys), "mot-clé Apple")
                except sqlite3.Error:
                    pass
            return terms, comments, store, built

        self._run_background(work, done)

    # -- aller à une page (2.9) ---------------------------------------------------------------------
    def goto_page(self, number: int) -> None:
        pc = self.page_count()
        if self._continuous() or not self.total or pc <= 0:
            return
        number = max(1, min(pc, int(number)))
        if number - 1 != self.page_no:
            self.page_no = number - 1
            self.load_page()

    def goto_page_dialog(self, _event=None) -> None:
        """Petite fenêtre pour aller directement à une page : numéro, curseur, première et dernière page."""
        if self._continuous():
            messagebox.showinfo("Aller à la page", "En défilement continu, toutes les photos sont sur une seule "
                                "page : faites défiler, ou repassez en affichage par pages (menu Affichage).",
                                parent=self.root)
            return
        pc = self.page_count()
        if not self.total or pc <= 1:
            return
        pop = tk.Toplevel(self.root)
        pop.title("Aller à la page — iphotor")
        pop.configure(bg=COLORS["panel"])
        pop.transient(self.root)
        pop.resizable(True, False)
        body = ttk.Frame(pop, style="Panel.TFrame", padding=(SPACE_XL, SPACE_L))
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Aller à la page", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text=f"Page actuelle : {self.page_no + 1} sur {format_count(pc)}   ·   "
                  f"{plural(self.total, 'photo')}, {PAGE_SIZE} par page",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, SPACE_M))
        var = tk.StringVar(value=str(self.page_no + 1))
        row = ttk.Frame(body, style="Panel.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Numéro de page", style="Panel.TLabel").pack(side="left", padx=(0, SPACE_S))
        spin = ttk.Spinbox(row, from_=1, to=pc, textvariable=var, width=8)
        spin.pack(side="left")
        ttk.Label(row, text=f"sur {format_count(pc)}", style="Muted.TLabel").pack(side="left", padx=(SPACE_S, 0))
        scale = ttk.Scale(body, from_=1, to=pc, orient="horizontal",
                          command=lambda v: var.set(str(int(round(float(v))))))
        scale.set(self.page_no + 1)
        scale.pack(fill="x", pady=(SPACE_M, 0))
        ends = ttk.Frame(body, style="Panel.TFrame")
        ends.pack(fill="x")
        ttk.Label(ends, text="1", style="Small.TLabel").pack(side="left")
        ttk.Label(ends, text=format_count(pc), style="Small.TLabel").pack(side="right")

        def go(n=None):
            try:
                target = int(n if n is not None else str(var.get()).replace("\u202f", "").replace(" ", ""))
            except ValueError:
                spin.focus_set()
                return
            pop.destroy()
            self.goto_page(target)
        foot = ttk.Frame(pop, style="Footer.TFrame", padding=(SPACE_XL, SPACE_M))
        foot.pack(side="bottom", fill="x")
        ttk.Button(foot, text="Aller", style="Accent.TButton", command=go).pack(side="right")
        ttk.Button(foot, text="Annuler", command=pop.destroy).pack(side="right", padx=(0, SPACE_S))
        ttk.Button(foot, text="Première page", command=lambda: go(1)).pack(side="left")
        ttk.Button(foot, text="Dernière page", command=lambda: go(pc)).pack(side="left", padx=(SPACE_S, 0))
        pop.bind("<Return>", lambda e: go())
        pop.bind("<KP_Enter>", lambda e: go())
        pop.bind("<Escape>", lambda e: pop.destroy())
        widen_window(pop, 560)
        spin.focus_set()
        spin.selection_range(0, "end")

    def open_stats(self) -> None:
        if self.photos is None or self.total_photos() == 0:
            messagebox.showinfo("Statistiques", "Ouvrez d'abord une bibliothèque ou un dossier.", parent=self.root)
            return
        StatsWindow(self)

    # -- V4 : carnets de voyages ------------------------------------------------------------------
    def open_voyages(self, new_from: str = "") -> None:
        w = getattr(self, "_voyage_win", None)
        if w is None or not w.win.winfo_exists():
            w = self._voyage_win = VoyageWindow(self)
        else:
            w.win.lift()
        if new_from:
            w.new_voyage(new_from)

    def voyage_items(self, photos: list) -> list[dict]:
        """Références des photos pour un voyage : portée, clé, chemin, date de prise de vue, coordonnées
        (EXIF, sinon base Photos) et ligne de réglages. Vidéos exclues. Lecture de l'index seulement."""
        photos = [p for p in photos if not p.is_video]
        metas = self.meta_records([self.meta_key(p) for p in photos])
        lib_gps = {}
        if self.mode == MODE_LIBRARY:
            lib_gps = {k: (la, lo) for k, _i, la, lo, _n in self.library_gps()}
        out = []
        for p in photos:
            ref = self.photo_ref(p)
            mk = self.meta_key(p)
            m = metas.get(mk, {})
            lat, lon = m.get("gps_lat"), m.get("gps_lon")
            if lat is None and mk in lib_gps:
                lat, lon = lib_gps[mk]
            ts = m.get("taken") or storage.apple_to_unix(p.date)
            ref.update(ts=ts, lat=lat, lon=lon, exif=voyagelib.exif_line(m),
                       caption=p.caption if p.caption and p.caption != os.path.splitext(p.filename)[0] else "")
            out.append(ref)
        return out

    def export_voyage(self, vid: int, fmt: str, dest: str, parent, done: Optional[Callable] = None) -> None:
        """Génère le carnet (HTML : dest est un dossier à créer ; sinon le fichier) dans un thread.
        Les photos sont copiées en taille réduite sans métadonnées ; rien n'est écrit dans les sources."""
        v = self.projets.get(vid)
        if v is None:
            return
        try:
            mexport.check_destination(dest, self._protected_roots())
        except (OSError, ValueError) as exc:
            messagebox.showerror("Carnet de voyage", str(exc), parent=parent)
            return
        days = self.projets.days(vid)            # lu ici : la connexion appartient au fil Tk
        opts = v["options"]
        tile_dir = os.path.join(CACHE_DIR, "tuiles")
        places = lieuxlib.is_installed(PLACES_DIR)
        pal = ds.PALETTES["light"]
        app = self

        def work(task):
            place_of = None
            if places and opts.get("stops", True):
                gaz = getattr(app, "_gazetteer", None) or lieuxlib.Gazetteer(PLACES_DIR)
                app._gazetteer = gaz

                def place_of(lat, lon):
                    res = gaz.nearest(lat, lon)
                    return res[0] if res else None

            def progress(done, total, text):
                task.done, task.total, task.text = done, total, text
            r = doclib.carnet.export(v, days, fmt, dest, tile_dir, place_of, progress, task.cancel,
                                     colors={"accent": pal["accent_fill"], "text_color": pal["text"],
                                             "muted": pal["muted"]})
            return r["path"], r["prepared"], r["photos"], r["maps"]

        def finished(res, error):
            if error is not None:
                messagebox.showerror("Carnet de voyage", f"Le carnet n'a pas pu être créé :\n{error}", parent=parent)
                return
            path, n_ok, n_all, maps = res
            miss = n_all - n_ok
            self._set_status(f"Carnet « {v['name']} » créé : {safe_text(path)}"
                             + (f" — {plural(miss, 'photo introuvable', 'photos introuvables')}" if miss else ""))
            if done:
                done(path)
        TaskDialog(self, parent, "Carnet de voyage", f"Création du carnet « {v['name']} »", work, finished,
                   icon="file")

    def open_exif_explorer(self) -> None:
        """V4 : explorateur EXIF (une seule fenêtre)."""
        if self.photos is None or self.total_photos() == 0:
            messagebox.showinfo("Explorateur EXIF", "Ouvrez d'abord une bibliothèque ou un dossier.", parent=self.root)
            return
        w = getattr(self, "_exif_win", None)
        if w is not None and w.win.winfo_exists():
            w.win.lift()
            return
        self._exif_win = ExifExplorerWindow(self)

    # -- doublons -------------------------------------------------------------------------------
    def _dup_results_path(self) -> str:
        if self.mode == MODE_LIBRARY:
            return os.path.join(self.cache.cache_dir, "doublons.json")
        h = hashlib.sha1((self.library.root or "collections").encode("utf-8", "surrogateescape")).hexdigest()[:16]
        return os.path.join(FOLDER_CACHE_DIR, f"doublons-{h}.json")

    def find_duplicates(self) -> None:
        if self.photos is None or self.total_photos() == 0:
            messagebox.showinfo("Doublons", "Ouvrez d'abord une bibliothèque ou un dossier.", parent=self.root)
            return
        scope = "selection" if len(self.selection) >= 2 else "source"
        if scope == "source" and not self._view_is_whole_source() and self.total >= 2:
            ans = messagebox.askyesnocancel("Doublons", f"Analyser seulement la vue affichée ({plural(self.total, 'photo')}) ?"
                                            f"\n\nNon : toute la source ({plural(self.total_photos(), 'photo')}).",
                                            parent=self.root)
            if ans is None:
                return
            scope = "view" if ans else "source"
        photos = [p for p in self.scope_photos(scope) if not p.is_video]
        lib = self.library
        idx = self.meta_index()
        metas = self.meta_records([self.meta_key(p) for p in photos])
        entries = []
        for p in photos:
            mk = self.meta_key(p)
            m = metas.get(mk, {})
            entries.append(dupes.Entry(key=mk, path="", size=m.get("file_size") or p.size or 0, width=m.get("width"),
                                       height=m.get("height"), date=storage.apple_to_unix(p.date),
                                       label=p.filename))
        # Autres bibliothèques récentes dont les empreintes sont déjà calculées (lecture de leur cache)
        others = []
        for root in self.settings.recent:
            root = os.path.abspath(root)
            if root == self.library.root:
                continue
            mp = os.path.join(library_cache_dir(root), "metadata.sqlite3")
            if os.path.isfile(mp):
                try:
                    c = sqlite3.connect(osutil.sqlite_uri(mp), uri=True)
                    n = c.execute("SELECT COUNT(*) FROM photo_meta WHERE sha256 IS NOT NULL").fetchone()[0]
                    c.close()
                except sqlite3.Error:
                    n = 0
                if n:
                    others.append((root, mp, n))
        if others and not messagebox.askyesno(
                "Doublons entre bibliothèques",
                "Comparer aussi avec les autres bibliothèques récentes dont les empreintes sont déjà calculées ?\n\n"
                + "\n".join(f"• {os.path.basename(r)} ({format_count(n)} fichiers)" for r, _m, n in others)
                + "\n\nSeul leur cache est lu ; ces bibliothèques ne sont pas modifiées.", parent=self.root):
            others = []
        cached = {}
        if os.path.isfile(self.meta_path()):
            try:
                con = idx.connect()
                cached = {r[0]: (r[1], r[2], r[3]) for r in con.execute(
                    "SELECT key, sha256, phash, hash_sig FROM photo_meta WHERE sha256 IS NOT NULL")}
                con.close()
            except sqlite3.Error:
                cached = {}

        def work(task):
            task.total = len(entries)
            task.text = "Recherche des fichiers…"
            pending = []
            for e, p in zip(entries, photos):
                if task.cancel.is_set():
                    return None
                e.path = resolve_photo_file(lib, p, True) or ""
                sig = storage.file_signature(e.path) if e.path else None
                c = cached.get(e.key)
                if c and sig and c[2] == sig:
                    e.sha256, e.phash = c[0], c[1]
                if not e.size and sig:
                    e.size = int(sig.split(":")[0])
                if e.path and not e.width:      # dimensions lues dans l'en-tête (lecture seule, rapide)
                    try:
                        with Image.open(e.path) as im:
                            e.width, e.height = im.size
                    except Exception:
                        pass
            usable = [e for e in entries if e.path]
            for root, mp, _n in others:
                task.text = f"Lecture des empreintes de « {os.path.basename(root)} »…"
                try:
                    c = sqlite3.connect(osutil.sqlite_uri(mp), uri=True)
                    rows = c.execute("SELECT key, path, file_size, width, height, sha256, phash, taken "
                                     "FROM photo_meta WHERE sha256 IS NOT NULL").fetchall()
                    c.close()
                except sqlite3.Error:
                    continue
                for k, path, size, w, h, sha, ph, taken in rows:
                    if path and os.path.isfile(path):
                        usable.append(dupes.Entry(key=f"ext:{root}|{k}", path=path, size=size or 0, width=w,
                                                  height=h, date=taken, sha256=sha, phash=ph,
                                                  label=f"[{os.path.basename(root)}] {os.path.basename(path)}"))

            def prog(d, n):
                task.done = d
                task.text = f"Empreintes : {format_count(d)} / {format_count(n)} fichiers (lecture seule)"

            def hashed(e):
                pending.append((e.key, storage.file_signature(e.path), e.sha256, e.phash))
                if len(pending) >= 200:
                    try:
                        idx.set_hashes(pending[:])
                    except sqlite3.Error:
                        pass
                    pending.clear()
            bad = dupes.hash_entries([e for e in usable if not e.key.startswith("ext:")], True, prog, task.cancel,
                                     hashed)
            if pending:
                try:
                    idx.set_hashes(pending)
                except sqlite3.Error:
                    pass
            if task.cancel.is_set():
                return None
            task.text = "Regroupement…"
            rep = dupes.find_groups(usable)
            rep.unreadable = bad + (len(entries) - len(usable))
            return rep

        def done(rep, error):
            if error is not None:
                messagebox.showerror("Doublons", f"Analyse impossible :\n{error}", parent=self.root)
                return
            if rep is None:
                self._set_status("Recherche de doublons annulée (les empreintes calculées sont conservées).")
                return
            try:
                path = self._dup_results_path()
                storage.assert_outside(path, self._protected_roots())
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path + ".tmp", "w", encoding="utf-8") as fh:
                    json.dump({"time": time.time(), "analysed": rep.analysed,
                               "groups": [g.to_json() for g in rep.groups]}, fh)
                os.replace(path + ".tmp", path)
            except (OSError, PermissionError):
                pass
            c = rep.counts()
            self._set_status(f"Doublons : {c[dupes.IDENTICAL]} groupe(s) identiques, {c[dupes.NEAR]} quasi-identiques, "
                             f"{c[dupes.SIMILAR]} proches sur {format_count(rep.analysed)} fichiers.")
            DuplicatesWindow(self, rep)

        TaskDialog(self, self.root, "Doublons", f"Recherche des doublons parmi {plural(len(entries), 'photo')}",
                   work, done, icon="copy")

    def _view_is_whole_source(self) -> bool:
        if self.view.kind in ("empty", "timeline", "all"):
            return True
        if self.mode == MODE_FOLDER and self.view.kind == "folder":
            f = self.folder
            return not (f.subdir or f.only is not None or f.query or f.date_range is not None)
        return False

    def open_last_duplicates(self) -> None:
        path = self._dup_results_path()
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            messagebox.showinfo("Doublons", "Aucun résultat enregistré pour cette source : lancez d'abord une recherche.",
                                parent=self.root)
            return
        rep = dupes.Report([dupes.Group.from_json(g) for g in data.get("groups", [])], data.get("analysed", 0))
        DuplicatesWindow(self, rep, saved_at=data.get("time"))

    # -- comparaison, carte, diaporama ------------------------------------------------------
    def compare_selection(self) -> None:
        photos = self.selected_photos()
        if len(photos) != 2:
            messagebox.showinfo("Comparer", "Sélectionnez exactement deux photos (Ctrl+clic).", parent=self.root)
            return
        items = []
        for p in photos:
            path, _o = self.library.find_display_file(p, for_thumbnail=False)
            if not path:
                messagebox.showwarning("Comparer", f"Fichier introuvable : {p.filename}", parent=self.root)
                return
            items.append((p.label, path, self.meta_key(p)))
        CompareWindow(self, items)

    def map_points(self) -> Optional[tuple]:
        """(points, photos pas encore analysées, points venant de la base Photos) ; None si rien à montrer.
        Date d'un point : date de prise de vue EXIF, sinon date de l'index."""
        if self.photos is None or self.mode == MODE_COLLECTIONS:
            messagebox.showinfo("Carte", "Ouvrez une bibliothèque ou un dossier.", parent=self.root)
            return None
        total, analysed, _ex = self.metadata_coverage()
        lib_gps = self.library_gps() if self.mode == MODE_LIBRARY else []
        if analysed == 0 and not lib_gps:
            if messagebox.askyesno("Carte", "Les coordonnées GPS viennent de l'analyse des métadonnées, qui n'a pas "
                                   "encore été faite pour cette source.\n\nLancer l'analyse maintenant ?",
                                   parent=self.root):
                self.analyze_metadata(done=self.open_map)
            return None
        try:
            con = self.meta_index().connect()
            places = {}
            for r in con.execute("SELECT key, value FROM apple_terms WHERE kind = 'place'"):
                places.setdefault(r[0], r[1])
            rows = con.execute("SELECT key, photo_id, gps_lat, gps_lon, path, taken FROM photo_meta "
                               "WHERE gps_lat IS NOT NULL").fetchall()
            con.close()
        except sqlite3.Error as exc:
            messagebox.showerror("Carte", str(exc), parent=self.root)
            return None
        dates: dict = {}
        if self.mode == MODE_LIBRARY:
            try:
                for pid, guid, d in self.con.execute("SELECT id, guid, date FROM photos WHERE date IS NOT NULL"):
                    dates[guid or f"id:{pid}"] = storage.apple_to_unix(d)
            except (sqlite3.Error, AttributeError):
                pass
            allowed = None
        else:
            allowed = set()
            for ph in self.folder.photos:
                k = path_key(ph.image_path)
                allowed.add(k)
                if ph.date is not None:
                    dates[k] = storage.apple_to_unix(ph.date)
        points = []
        for r in rows:
            if allowed is not None and r[0] not in allowed:
                continue
            points.append(geo.Point(r[0], r[1], r[2], r[3], os.path.basename(r[4] or ""), places.get(r[0], ""),
                                    r[5] or dates.get(r[0])))
        # Coordonnées de la base Photos : complètent l'EXIF (originaux restés dans iCloud, EXIF sans GPS…)
        have = {p.key for p in points}
        extra = [geo.Point(k, pid, lat, lon, name, places.get(k, ""), dates.get(k))
                 for k, pid, lat, lon, name in lib_gps if k not in have]
        return points + extra, total - analysed, len(extra)

    def open_map(self, focus: Optional[dict] = None, restrict: Optional[tuple] = None) -> None:
        """Carte (une seule fenêtre). focus : photos proches d'une photo ; restrict : (libellé, clés)."""
        win = getattr(self, "_map_win", None)
        if win is not None and win.win.winfo_exists():
            win.win.deiconify()
            win.win.lift()
            if focus is not None:
                win.set_focus(focus)
            elif restrict is not None:
                win.set_restrict(*restrict)
            return
        data = self.map_points()
        if data is None:
            return
        points, missing, from_library = data
        self._map_win = GeoWindow(self, points, missing, from_library=from_library, focus=focus, restrict=restrict)

    def map_around(self, p: Photo, parent=None) -> None:
        """Carte : photos prises à moins de N km de cette photo (et à quelques jours d'elle, réglable)."""
        parent = parent or self.root
        key = self.meta_key(p)
        name = p.filename or p.label
        ts = storage.apple_to_unix(p.date) if p.date is not None else None
        rec = self.meta_records([key]).get(key) if key else None
        if rec and rec.get("taken"):
            ts = rec["taken"]
        gps = (rec["gps_lat"], rec["gps_lon"]) if rec and rec.get("gps_lat") is not None else None
        if gps is None and self.mode == MODE_LIBRARY and p.source != "folder":
            gps = self.photo_library_gps(p.id)

        def go(lat_lon):
            if not lat_lon:
                messagebox.showinfo("Photos proches", f"{name} n'a pas de coordonnées GPS : impossible de la placer "
                                    "sur la carte.", parent=parent)
                return
            self.open_map(focus={"key": key, "lat": float(lat_lon[0]), "lon": float(lat_lon[1]), "ts": ts,
                                 "name": name})
        if gps is not None:
            go(gps)
            return
        path = self.source_file(p, original=True)           # pas encore analysée : lecture de l'EXIF du fichier
        if not path:
            go(None)
            return
        self._set_status(f"Lecture des coordonnées de {safe_text(os.path.basename(path))}…")

        def done(data, error):
            self._set_status("")
            go((data or {}).get("gps") if error is None else None)
        self._run_background(lambda: read_exif(path), done)

    def map_of_view(self, route: bool = False) -> None:
        """Carte des seules photos de la vue affichée (album, événement, résultat…) ; route : avec l'itinéraire."""
        photos = self.scope_photos("view")
        if not photos:
            messagebox.showinfo("Carte", "Aucune photo dans la vue affichée.", parent=self.root)
            return
        self.open_map(restrict=(f"Vue « {self.view.title or 'affichée'} »", {self.meta_key(p) for p in photos}))
        win = getattr(self, "_map_win", None)
        if route and win is not None and win.win.winfo_exists():
            win.route_var.set(True)
            win.win.after(300, win._route_changed)

    def _on_title_click(self, _e=None) -> None:
        pv = getattr(self, "_place_view", None)
        if pv and self.title_label.cget("text") == pv["title"]:
            if pv.get("focus"):
                self.open_map(focus=pv["focus"])
            else:
                self.open_map(restrict=(pv["title"], pv["keys"]))

    def photo_library_gps(self, photo_id: int) -> Optional[tuple]:
        try:
            r = self.con.execute("SELECT lat, lon FROM photo_gps WHERE photo_id = ?", (photo_id,)).fetchone()
        except (sqlite3.Error, AttributeError):
            return None
        return (r[0], r[1]) if r else None

    def library_gps(self) -> list[tuple]:
        """(clé, id, lat, lon, nom) des coordonnées tenues par la bibliothèque (Photos 5+), index local."""
        try:
            rows = self.con.execute("SELECT g.photo_id, p.guid, g.lat, g.lon, p.filename FROM photo_gps g "
                                    "JOIN photos p ON p.id = g.photo_id").fetchall()
        except (sqlite3.Error, AttributeError):
            return []
        return [(guid or f"id:{pid}", pid, lat, lon, name or "") for pid, guid, lat, lon, name in rows]

    def start_slideshow(self, scope: str = "") -> None:
        if not scope:
            scope = "selection" if len(self.selection) > 1 else "view"
        photos = self.scope_photos(scope)
        if not photos:
            messagebox.showinfo("Diaporama", "Aucune photo à afficher : ouvrez un album, un dossier ou sélectionnez "
                                "des photos.", parent=self.root)
            return
        start = 0
        if scope == "view" and self.hover_index is not None:
            start = self.page_no * PAGE_SIZE + self.hover_index
        SlideshowWindow(self, photos, start)

    # -- mots-clés Apple ------------------------------------------------------------------------
    def import_apple_terms(self) -> None:
        if self.mode != MODE_LIBRARY or self.photos is None:
            messagebox.showinfo("Informations Apple", "Disponible pour une bibliothèque iPhoto ou Photos ouverte.",
                                parent=self.root)
            return
        if not self.library.is_available():
            messagebox.showwarning("Informations Apple", "Bibliothèque inaccessible (disque débranché ?).",
                                   parent=self.root)
            return
        root, workdir, protected = self.library.root, self.cache.cache_dir, self._protected_roots()
        idx = self.meta_index()

        def work(task):
            task.text = "Lecture des bases Apple (copiées dans le cache, jamais ouvertes sur place)…"
            res = applemeta.import_terms(root, workdir, protected)
            idx.replace_terms("keyword", res.keywords)
            idx.replace_terms("person", res.persons)
            idx.replace_terms("place", res.places)
            return res

        def done(res, error):
            if error is not None:
                messagebox.showerror("Informations Apple", f"Lecture impossible :\n{error}", parent=self.root)
                return
            self._attach_meta()
            rows = [("#", "Résultat"), ("Importé", res.summary()),
                    ("Bases lues", ", ".join(res.sources) or "aucune")]
            if res.notes:
                rows += [("#", "Remarques")] + [("•", n) for n in res.notes]
            rows += [("#", "Utilisation"), ("Recherche avancée", "critères « Mot-clé Apple », « Personne », « Lieu »"),
                     ("Visionneuse", "affichés sous la photo"),
                     ("Fiabilité", "lecture expérimentale : schéma détecté, non vérifié sur toutes les versions")]
            InfoDialog(self, self.root, "Informations Apple", "Mots-clés, personnes et lieux", res.summary(), rows,
                       icon="tag")
            self._set_status("Informations Apple : " + res.summary())

        TaskDialog(self, self.root, "Informations Apple", "Import des mots-clés, personnes et lieux", work, done,
                   icon="tag", cancellable=False)

    # -- dossiers récents, favoris, surveillance ------------------------------------------------
    def _rebuild_folder_menus(self) -> None:
        for menu, lst, empty in ((self.m_recent_folders, self.settings.recent_folders, "(aucun dossier récent)"),
                                 (self.m_fav_folders, self.settings.folder_favorites, "(aucun dossier favori)")):
            menu.delete(0, "end")
            if menu is self.m_fav_folders:
                menu.add_command(label="Ajouter le dossier ouvert aux favoris", command=self.add_folder_favorite)
                menu.add_command(label="Retirer le dossier ouvert des favoris", command=self.remove_folder_favorite)
                menu.add_separator()
            if not lst:
                menu.add_command(label=empty, state="disabled")
            for path in lst:
                label = os.path.basename(path.rstrip("/")) or path
                menu.add_command(label=f"{safe_text(label)}   —   {safe_text(os.path.dirname(path))}",
                                 command=lambda p=path: self.open_folder_path(p))

    def open_folder_path(self, path: str) -> None:
        if not os.path.isdir(path):
            messagebox.showerror("Dossier inaccessible", f"Ce dossier n'existe pas ou n'est plus accessible :\n"
                                 f"{safe_text(path)}\n\nLe disque est peut-être débranché.", parent=self.root)
            return
        if self.mode != MODE_FOLDER:
            self.set_mode(MODE_FOLDER, restore=False)
            if self.mode != MODE_FOLDER:
                return
        self.open_folder(path)

    def add_folder_favorite(self) -> None:
        root = self.folder.root
        if not root:
            messagebox.showinfo("Dossiers favoris", "Ouvrez d'abord un dossier.", parent=self.root)
            return
        if root not in self.settings.folder_favorites:
            self.settings.folder_favorites.append(root)
            self.settings.save()
        self._rebuild_folder_menus()
        self._set_status(f"« {safe_text(os.path.basename(root))} » ajouté aux dossiers favoris.")

    def remove_folder_favorite(self) -> None:
        root = self.folder.root
        if root in self.settings.folder_favorites:
            self.settings.folder_favorites.remove(root)
            self.settings.save()
            self._rebuild_folder_menus()

    def _folder_snapshot(self, scanner: "FolderScanner") -> str:
        """Compare avec la dernière visite (instantané dans le cache) ; renvoie un résumé."""
        try:
            new = folderlib.entries_signature(scanner.entries)
            old, when, rec = folderlib.load_snapshot(FOLDER_CACHE_DIR, scanner.root)
            folderlib.save_snapshot(FOLDER_CACHE_DIR, scanner.root, new, scanner.recursive,
                                    {e[0]: e[3] for e in scanner.entries})
            self._folder_sig = new
        except (OSError, PermissionError, ValueError):
            return ""
        if old is None or rec != scanner.recursive:
            return ""
        d = folderlib.compare(old, new)
        if d.empty:
            return ""
        return f"Depuis la dernière visite : {d.summary()}"

    def toggle_folder_watch(self) -> None:
        self.settings.folder_watch = bool(self.watch_var.get())
        self.settings.save()
        self._set_status("Surveillance du dossier activée (vérification toutes les 30 s, sans rien modifier)."
                         if self.settings.folder_watch else "Surveillance du dossier désactivée.")

    def _watch_tick(self) -> None:
        """Toutes les 5 s : disque de la source ; toutes les 30 s : dossier surveillé (passif)."""
        try:
            self._watch_disk()
            self._watch_count += 1
            if (self._watch_count % 6 == 0 and self.settings.folder_watch and self.mode == MODE_FOLDER
                    and self.folder.root and self._scanner is None and not self._watch_busy):
                self._watch_folder()
        finally:
            self.root.after(5000, self._watch_tick)

    def _watch_folder(self) -> None:
        root, recursive, old = self.folder.root, self.folder.recursive, dict(self._folder_sig or {})
        self._watch_busy = True

        def work():
            sc = FolderScanner(root, recursive)
            sc.run()
            return folderlib.compare(old, folderlib.entries_signature(sc.entries))

        def done(d, error):
            self._watch_busy = False
            if error is None and d is not None and not d.empty and self.folder.root == root:
                self._set_status(f"Le dossier a changé : {d.summary()} — appuyez sur F5 pour actualiser.")
        self._run_background(work, done)

    def _watch_disk(self) -> None:
        if self.mode != MODE_LIBRARY or self._building or not self.library.root:
            return
        avail = self.library.is_available()
        if self._disk_ok is None:
            self._disk_ok = avail
            return
        if avail == self._disk_ok:
            return
        self._disk_ok = avail
        self._update_source_indicator()
        if not avail:
            self.loader.cancel_pending()
            self.stop_offline_thumbs()
            self._set_status("⚠ Bibliothèque déconnectée : l'index reste consultable, les originaux ne sont plus "
                             "accessibles. Rebranchez le disque : la reprise est automatique.")
        else:
            self._set_status("Bibliothèque de nouveau accessible : les fichiers sont relus.")
            self.start_offline_thumbs()
            if self.page_photos and self.view.kind != "timeline":
                self.load_page()

    # -- maintenance et diagnostic -------------------------------------------------------------
    def show_diagnostic(self) -> None:
        rows = [("#", "Dépendances")]
        for d in depcheck.check():
            state = "présent" if d.available else ("ABSENT" if d.required else "absent (facultatif)")
            rows.append((d.name, f"{state} — {d.role} ({d.detail})"
                         + ("" if d.available else f" — paquet : {d.package}"), "" if d.available or not d.required else "warn"))

        def size_of(path):
            total = 0
            for dp, _dn, fn in os.walk(path):
                for f in fn:
                    try:
                        total += os.path.getsize(os.path.join(dp, f))
                    except OSError:
                        pass
            return total
        rows += [("#", "Stockage local (jamais dans les sources)"),
                 ("Cache", f"{CACHE_DIR} — {format_size(size_of(CACHE_DIR))}"),
                 ("Préférences", CONFIG_PATH), ("Favoris et tags", ANNOTATIONS_PATH),
                 ("Albums virtuels", self.collections.path)]
        rows.append(("#", "Source courante"))
        if self.mode == MODE_LIBRARY:
            meta = self.cache.read_meta()
            rows += [("Bibliothèque", self.library.root), ("Type", self.library.kind or "inconnu"),
                     ("Accessible", "oui" if self.library.is_available() else "non (disque débranché ?)",
                      "" if self.library.is_available() else "warn"),
                     ("Index", f"{meta.get('photo_count', '?')} photos, construit le "
                               f"{meta.get('built_at', '—').replace('T', ' à ')}")]
        else:
            rows += [("Dossier", self.library.root or "—")]
        total, analysed, with_exif = self.metadata_coverage()
        rows.append(("Métadonnées analysées", f"{format_count(analysed)} / {format_count(total)} (dont "
                                               f"{format_count(with_exif)} avec EXIF)"))
        try:
            missing = self.collections.missing_refs()
            albums = self.collections.albums()
            rows += [("#", "Collections"), ("Albums virtuels", format_count(sum(1 for a in albums if a.kind == "manual"))),
                     ("Collections intelligentes", format_count(sum(1 for a in albums if a.kind == "smart"))),
                     ("Recherches enregistrées", format_count(len(self.collections.searches()))),
                     ("Références introuvables", format_count(len(missing)), "warn" if missing else "")]
        except (sqlite3.Error, OSError, RuntimeError) as exc:
            rows.append(("Collections", f"illisibles : {exc}", "warn"))
        InfoDialog(self, self.root, "Diagnostic", "Diagnostic d'iphotor", f"iphotor {APP_VERSION}", rows, icon="info")

    def clean_obsolete_caches(self) -> None:
        """Supprime les caches de bibliothèques qui n'existent plus et ne sont pas récentes (cache seulement)."""
        keep = {os.path.abspath(p) for p in self.settings.recent} | {self.library.root}
        victims = []
        try:
            names = os.listdir(CACHE_DIR)
        except OSError:
            names = []
        for name in names:
            d = os.path.join(CACHE_DIR, name)
            idx = os.path.join(d, "index.sqlite3")
            if not os.path.isfile(idx):
                continue
            try:
                c = sqlite3.connect(osutil.sqlite_uri(idx), uri=True)
                root = dict(c.execute("SELECT key, value FROM meta").fetchall()).get("library_root", "")
                c.close()
            except sqlite3.Error:
                root = ""
            if root and root not in keep and not os.path.exists(root):
                victims.append((d, root))
        if not victims:
            messagebox.showinfo("Caches obsolètes", "Aucun cache obsolète : chaque cache correspond à une bibliothèque "
                                "récente ou encore présente.", parent=self.root)
            return
        if not messagebox.askyesno("Caches obsolètes", "Supprimer les caches (index et miniatures) de ces "
                                   "bibliothèques introuvables ?\n\n" + "\n".join(r for _d, r in victims[:15])
                                   + "\n\nLes bibliothèques elles-mêmes ne sont pas concernées.", parent=self.root):
            return
        for d, _r in victims:
            if storage.is_inside(d, CACHE_DIR) and os.path.realpath(d) != os.path.realpath(CACHE_DIR):
                shutil.rmtree(d, ignore_errors=True)
        self._set_status(f"{plural(len(victims), 'cache obsolète supprimé', 'caches obsolètes supprimés')}.")

    # -- menus -------------------------------------------------------------------
    def clear_thumb_cache(self) -> None:
        what = ("Les dossiers consultés ne sont pas concernés." if self.mode == MODE_FOLDER
                else "La bibliothèque iPhoto n'est pas concernée.")
        if self.mode == MODE_LIBRARY:
            what += ("\n\nSans elles, les photos n'auront plus d'aperçu quand le disque sera débranché. "
                     "La préparation automatique des vignettes sera désactivée (menu Fichier).")
        if messagebox.askyesno("Vider le cache",
                               "Supprimer les miniatures enregistrées dans le cache local ?\n"
                               f"({self.cache.thumb_dir})\n\n{what}",
                               parent=self.root):
            self.loader.cancel_pending()
            if self.mode == MODE_LIBRARY:
                self.stop_offline_thumbs()
                if self.settings.offline_thumbs:
                    self.settings.offline_thumbs = False      # sinon elles seraient aussitôt refaites
                    self.offline_var.set(False)
                    self.settings.save()
            try:
                self.cache.clear_thumbnails()
            except (PermissionError, OSError) as exc:
                messagebox.showerror("Cache", f"Impossible de vider le cache :\n{exc}", parent=self.root)
                return
            self.load_page()
            self._set_status("Cache des miniatures vidé.")

    def show_cache_info(self) -> None:
        count, size = self.cache.thumbnails_size()
        if self.mode == MODE_FOLDER:
            messagebox.showinfo(
                "Cache local",
                f"Dossier du cache : {self.cache.cache_dir}\n\n"
                f"Miniatures en cache : {format_count(count)} ({size / 1e6:.1f} Mo)\n\n"
                f"Dossier consulté : {safe_text(self.library.root) or '—'}\n"
                f"Images trouvées : {format_count(len(self.folder.photos))}\n"
                "Le dossier consulté n'est jamais modifié.",
                parent=self.root)
            return
        meta = self.cache.read_meta()
        idx_size = os.path.getsize(self.cache.index_path) if os.path.isfile(self.cache.index_path) else 0
        messagebox.showinfo(
            "Cache local",
            f"Dossier : {self.cache.cache_dir}\n\n"
            f"Index : {idx_size / 1e6:.1f} Mo (construit le {meta.get('built_at', '—').replace('T', ' à ')})\n"
            f"Photos indexées : {format_count(int(meta.get('photo_count', 0) or 0))}\n"
            f"Miniatures en cache : {format_count(count)} ({size / 1e6:.1f} Mo)\n\n"
            f"Bibliothèque : {self.library.root}\n"
            f"Accessible : {'oui' if self.library.is_available() else 'non'}",
            parent=self.root)

    def show_shortcuts(self) -> None:
        messagebox.showinfo(
            "Raccourcis clavier",
            "Fenêtre principale :\n"
            "  Ctrl+O : ouvrir une autre bibliothèque\n  Ctrl+Maj+O : ouvrir un dossier\n"
            "  Ctrl+F : rechercher\n  F5 : recharger\n  F9 : réduire ou déplier le panneau latéral\n  Ctrl+, : réglages\n  Page préc. / Page suiv. : changer de page\n"
            "  Ctrl+Maj+S : copier l'album, l'événement ou le dossier sélectionné\n  Ctrl+Q : quitter\n\n"
            "Sur la vignette survolée (ou dans la visionneuse) :\n"
            "  Ctrl+C : copier l'image dans le presse-papiers\n  Ctrl+Maj+C : copier le chemin du fichier\n"
            "  Ctrl+S : copier vers un dossier\n  F : ajouter aux favoris / retirer\n  T : tags\n"
            "  I : informations EXIF (dans la visionneuse : panneau d'informations)\n  N : note\n  B : panier d'export\n"
            "  M : photos proches sur la carte\n  Espace : aperçu plein écran (Espace ou Échap pour revenir)\n"
            "  Clic droit : menu de la photo\n\n"
            "Visionneuse :\n"
            "  ← / → (ou Espace) : photo précédente / suivante\n  Début / Fin : première / dernière photo\n"
            "  R : tourner l'affichage d'un quart de tour (le fichier n'est pas modifié)\n"
            "  I : afficher ou masquer le panneau d'informations\n"
            "  F11 : plein écran\n  M : photos proches sur la carte\n  Échap : fermer",
            parent=self.root)

    def show_about(self) -> None:
        messagebox.showinfo(
            "À propos",
            f"iphotor {APP_VERSION}\n\nExplorateur en lecture seule de bibliothèques iPhoto / Photos\n"
            "et de dossiers d'images.\n"
            "Les bibliothèques et les dossiers consultés ne sont jamais modifiés : l'index et les\n"
            f"miniatures sont stockés dans\n{CACHE_DIR}\n\n"
            f"Favoris et tags :\n{ANNOTATIONS_PATH}",
            parent=self.root)

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def quit(self) -> None:
        if self._scanner is not None:
            self._scanner.cancel()
        for st in self._mode_states.values():
            if st.get("loader") is not None and st["loader"] is not self.loader:
                st["loader"].shutdown()
        for parts in (self._hist_parts, self._fhist_parts, self._coll_parts):
            if parts is not None and parts[2] is not self.loader:
                parts[2].shutdown()
        self.loader.shutdown()
        self._close_db()
        self.annotations.close()
        self.collections.close()
        try:
            self.projets.close()
        except Exception:
            pass
        try:   # annule les rappels after() en attente (pas d'erreur Tcl après la fermeture)
            for job in self.root.tk.splitlist(self.root.tk.call("after", "info")):
                self.root.tk.call("after", "cancel", job)
        except tk.TclError:
            pass
        self.root.destroy()
        # V3 (A19) : les images et polices Tk prises dans des cycles de références sont libérées ici, par le
        # fil principal. Sinon le ramasse-miettes peut s'en charger plus tard depuis un fil de travail (vignettes,
        # indexation) et leur destructeur appelle Tcl hors du fil principal : « main thread is not in main loop ».
        gc.collect()


# ---------------------------------------------------------------------------
# Vérification de cohérence (ligne de commande)
# ---------------------------------------------------------------------------

def verify(library: LibraryManager, cache: CacheManager, sample: int = 300) -> int:
    """Contrôle les relations albums / dossiers / événements / photos de l'index."""
    import random
    con = cache.connect()
    meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
    library.set_mac_root(meta.get("archive_path", ""))
    am = AlbumManager(con)
    pm = PhotoManager(con)
    problems = 0
    print(f"Index : {cache.index_path} (construit le {meta.get('built_at')})")
    print(f"Photos : {meta.get('photo_count')}  Albums (toutes catégories) : {meta.get('album_count')}  "
          f"Rolls : {meta.get('roll_count')}")

    kinds: dict[str, int] = {}
    for a in am.all():
        kinds[a.kind] = kinds.get(a.kind, 0) + 1
    print("Répartition :", ", ".join(f"{k}={v}" for k, v in sorted(kinds.items())))

    # 1. Parents : doivent exister et être des dossiers
    bad_parent = [a for a in am.all() if a.parent_id is not None and
                  (am.get(a.parent_id) is None or am.get(a.parent_id).kind != KIND_FOLDER)]
    print(f"[1] Albums dont le parent n'est pas un dossier existant : {len(bad_parent)}")
    problems += len(bad_parent)

    # Parents référencés dans le XML mais absents (liens coupés à l'indexation)
    raw_orphans = con.execute(
        "SELECT COUNT(*) FROM albums WHERE parent_id IS NOT NULL AND parent_id NOT IN (SELECT id FROM albums)"
    ).fetchone()[0]
    print(f"[2] Références Parent orphelines : {raw_orphans}")
    problems += raw_orphans

    # 3. Homonymes : chacun doit garder son identifiant et son contenu propre
    by_name: dict[tuple[str, str], list[Album]] = {}
    for a in am.all():
        if a.kind in (KIND_ALBUM, KIND_FOLDER, KIND_SMART, KIND_EVENT):
            by_name.setdefault((a.kind, a.name), []).append(a)
    dups = {k: v for k, v in by_name.items() if len(v) > 1}
    print(f"[3] Noms partagés par plusieurs albums/dossiers/événements : {len(dups)} noms, "
          f"{sum(len(v) for v in dups.values())} entrées distinctes (identifiées par AlbumId)")
    shown = 0
    for (kind, name), items in sorted(dups.items(), key=lambda kv: -len(kv[1])):
        if shown >= 8:
            break
        shown += 1
        print(f"     « {name} » ({kind}) :")
        for a in items:
            n = con.execute("SELECT COUNT(*) FROM album_photos WHERE album_id=?", (a.id,)).fetchone()[0]
            print(f"        AlbumId {a.id:>6}  {n:>5} photos  dans : {am.path_label(a) or '(racine)'}")
            if n != a.photo_count:
                problems += 1
                print("        !! nombre de photos incohérent")

    # 4. Contenu des dossiers : les photos d'un dossier doivent provenir de ses sous-albums
    folder_issues = 0
    for f in (a for a in am.all() if a.kind == KIND_FOLDER):
        desc = []
        stack = [f.id]
        while stack:
            cur = stack.pop()
            for ch in am.children(cur):
                desc.append(ch.id)
                if ch.kind == KIND_FOLDER:
                    stack.append(ch.id)
        if not desc:
            continue
        q = ("SELECT COUNT(*) FROM album_photos WHERE album_id=? AND photo_id NOT IN "
             f"(SELECT photo_id FROM album_photos WHERE album_id IN ({','.join('?' * len(desc))}))")
        extra = con.execute(q, [f.id] + desc).fetchone()[0]
        if extra:
            folder_issues += 1
    print(f"[4] Dossiers contenant des photos absentes de leurs sous-albums : {folder_issues}")

    # 5. Événements <-> Rolls <-> photos
    ev_no_roll = con.execute("SELECT COUNT(*) FROM albums WHERE kind='event' AND roll_id IS NULL").fetchone()[0]
    mismatch = con.execute(
        "SELECT COUNT(*) FROM album_photos ap JOIN albums e ON e.id=ap.album_id AND e.kind='event' "
        "JOIN photos p ON p.id=ap.photo_id WHERE p.roll_id != e.roll_id").fetchone()[0]
    photos_no_event = con.execute(
        "SELECT COUNT(*) FROM photos p WHERE NOT EXISTS (SELECT 1 FROM albums e WHERE e.kind='event' AND e.roll_id=p.roll_id)"
    ).fetchone()[0]
    print(f"[5] Événements sans Roll correspondant : {ev_no_roll}")
    print(f"    Photos d'un événement rattachées à un autre Roll : {mismatch}")
    print(f"    Photos sans événement : {photos_no_event}")
    problems += ev_no_roll + mismatch

    # 6. Références de photos inexistantes (ignorées à l'indexation)
    print(f"[6] Références KeyList vers des photos inexistantes (ignorées) : {meta.get('stale_keys')}")
    dangling = con.execute(
        "SELECT COUNT(*) FROM album_photos WHERE photo_id NOT IN (SELECT id FROM photos)").fetchone()[0]
    print(f"    Liens album→photo invalides dans l'index : {dangling}")
    problems += dangling

    # 7. Fichiers sur le disque (échantillon)
    if library.is_available():
        ids = [r[0] for r in con.execute("SELECT id FROM photos")]
        random.seed(1)
        pick = random.sample(ids, min(sample, len(ids)))
        ok_orig = ok_disp = 0
        for pid in pick:
            p = pm.get(pid)
            ok_orig += library.original_exists(p)
            path, _o = library.find_display_file(p, for_thumbnail=True)
            ok_disp += path is not None
        print(f"[7] Échantillon de {len(pick)} photos : original présent {ok_orig}, "
              f"aperçu affichable {ok_disp}")
        # Chemins avec caractères accentués (normalisation Unicode HFS+)
        acc = [r[0] for r in con.execute("SELECT id FROM photos WHERE image_path GLOB '*[^ -~]*' LIMIT 200")]
        ok_acc = sum(library.original_exists(pm.get(pid)) for pid in acc)
        print(f"    Chemins non ASCII testés : {len(acc)}, trouvés : {ok_acc}")
    else:
        print("[7] Bibliothèque inaccessible : vérification des fichiers ignorée.")

    con.close()
    print()
    print("Résultat :", "cohérent ✔" if problems == 0 else f"{problems} anomalie(s) détectée(s)")
    return 0 if problems == 0 else 1


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description="Explorateur en lecture seule d'une bibliothèque iPhoto.")
    ap.add_argument("--bibliotheque", "-b", default=None,
                    help="chemin de la bibliothèque iPhoto (défaut : la dernière ouverte, "
                         f"sinon {DEFAULT_LIBRARY})")
    ap.add_argument("--reindexer", action="store_true", help="reconstruire l'index local")
    ap.add_argument("--diagnostic", action="store_true",
                    help="dépendances facultatives et emplacements des données (sans interface graphique)")
    ap.add_argument("--verifier", action="store_true",
                    help="vérifier la cohérence de l'index (sans interface graphique)")
    args = ap.parse_args()

    migrate_legacy_cache()
    settings = Settings()
    root_path = (args.bibliotheque or os.environ.get("IPHOTOR_LIBRARY")
                 or settings.last_library or DEFAULT_LIBRARY)
    library = LibraryManager(root_path)
    try:
        cache = CacheManager(library)
        cache.ensure_dirs()
    except (PermissionError, OSError) as exc:
        print(f"Erreur : impossible de préparer le cache local : {exc}", file=sys.stderr)
        return 2

    if args.diagnostic:
        print(f"iphotor {APP_VERSION} — diagnostic\n")
        for line in depcheck.report_lines():
            print("  " + line)
        print(f"\n  Cache            : {CACHE_DIR}\n  Préférences      : {CONFIG_PATH}\n"
              f"  Favoris et tags  : {ANNOTATIONS_PATH}\n"
              f"  Albums virtuels  : {os.path.join(storage.data_root(), vcoll.DB_NAME)}")
        col_path = os.path.join(storage.data_root(), vcoll.DB_NAME)
        if os.path.isfile(col_path):
            try:
                col = vcoll.Collections(col_path)
                print(f"  Albums virtuels : {len(col.albums('manual'))}, intelligents : {len(col.albums('smart'))}, "
                      f"références introuvables : {len(col.missing_refs())}")
                col.close()
            except Exception as exc:
                print(f"  Collections illisibles : {exc}")
        else:
            print("  Aucun album virtuel créé pour l'instant.")
        return 0

    if args.verifier or (args.reindexer and tk is None):
        if args.reindexer or not cache.is_valid():
            if not library.is_available():
                if not cache.index_exists():
                    print(library.unavailable_message(), file=sys.stderr)
                    return 2
                print("Bibliothèque inaccessible : utilisation de l'index existant.")
            else:
                stats = cache.build(progress=print)
                print(stats)
        if args.verifier:
            return verify(library, cache)
        return 0

    if tk is None or Image is None or ImageTk is None:
        missing = []
        if tk is None:
            missing.append("python3-tk")
        if Image is None:
            missing.append("python3-pil")
        if ImageTk is None:
            missing.append("python3-pil.imagetk")
        print("Dépendances manquantes : " + ", ".join(missing) + "\n"
              "Installez-les avec :\n  sudo apt install " + " ".join(missing), file=sys.stderr)
        return 3

    root = tk.Tk(className="iphotor")
    first = settings.is_first_launch() and not (args.bibliotheque or os.environ.get("IPHOTOR_LIBRARY"))
    MainWindow(root, library, cache, settings=settings, force_reindex=args.reindexer,
               show_home=settings.home_startup or first)

    def report_callback_exception(exc, val, tb):
        traceback.print_exception(exc, val, tb)
        try:
            messagebox.showerror("Erreur inattendue",
                                 f"Une erreur inattendue s'est produite :\n{val}\n\n"
                                 "L'application continue de fonctionner.", parent=root)
        except Exception:
            pass

    root.report_callback_exception = report_callback_exception
    root.mainloop()
    gc.collect()        # V3 (A19) : voir MainWindow.quit
    gc.disable()        # l'application se termine : plus aucun destructeur Tk depuis un fil de travail
    return 0


if __name__ == "__main__":
    sys.exit(main())
