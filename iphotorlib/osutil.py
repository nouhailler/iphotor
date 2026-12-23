"""Différences entre systèmes (Linux, Windows, macOS) regroupées en un seul endroit.

- dossiers de l'application : variables XDG si elles sont définies (Linux, tests), sinon
  %LOCALAPPDATA% / %APPDATA% sous Windows et ~/.cache, ~/.config, ~/.local/share ailleurs ;
- ouverture d'un fichier, d'un dossier ou d'une adresse avec l'application par défaut ;
- comparaison de chemins pour le garde-fou de lecture seule (casse ignorée sous Windows) ;
- URI SQLite d'un chemin (lettres de lecteur, espaces, « # » et « ? » compris) ;
- disques où chercher des bibliothèques ;
- copie d'une image dans le presse-papiers de Windows (format CF_DIB).

Aucun import de Tkinter : module testable seul.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import urllib.request
from typing import Optional

IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"

# Noms réservés par Windows (interdits comme nom de fichier, quelle que soit l'extension)
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


# -- dossiers de l'application ----------------------------------------------------------
def _home_dir(xdg_var: str, posix_default: str, win_var: str) -> str:
    v = os.environ.get(xdg_var)
    if v:
        return v
    if IS_WINDOWS:
        return os.environ.get(win_var) or os.path.join(os.path.expanduser("~"), "AppData",
                                                       "Local" if win_var == "LOCALAPPDATA" else "Roaming")
    return os.path.expanduser(posix_default)


def cache_home() -> str:
    """Caches (index, miniatures) : reconstructibles, donc hors profil itinérant sous Windows."""
    return _home_dir("XDG_CACHE_HOME", "~/.cache", "LOCALAPPDATA")


def config_home() -> str:
    return _home_dir("XDG_CONFIG_HOME", "~/.config", "APPDATA")


def data_home() -> str:
    """Données de l'utilisateur (favoris, tags, notes, albums virtuels)."""
    return _home_dir("XDG_DATA_HOME", "~/.local/share", "APPDATA")


# -- chemins -----------------------------------------------------------------------------
def canonical(path: str) -> str:
    """Chemin résolu (liens compris) et normalisé pour la comparaison (casse ignorée sous Windows)."""
    return os.path.normcase(os.path.realpath(path))


def is_inside(path: str, directory: str) -> bool:
    """path est-il dans directory (ou égal) ? Sert au garde-fou de lecture seule : en cas de doute
    (chemin illisible), répond « non » et c'est l'appelant qui décide ; voir storage.assert_outside."""
    if not path or not directory:
        return False
    try:
        p, d = canonical(path), canonical(directory)
    except (OSError, ValueError):
        return False
    return contains(p, d, os.sep)


def contains(p: str, d: str, sep: str) -> bool:
    """p (chemin canonique) est-il d ou sous d ? « C:\\Lib2 » n'est pas dans « C:\\Lib » ; une racine
    (« / », « c:\\ ») contient tout son volume."""
    if p == d:
        return True
    base = d.rstrip(sep)
    if not base or (len(base) == 2 and base[1] == ":"):     # « / » ou « c: » : racine du volume
        return p.startswith(base + sep) or p == base
    return p.startswith(base + sep)


def local_path(path: str) -> str:
    """Normalise les séparateurs sous Windows (« D:\\Lib/Masters/x.jpg » → « D:\\Lib\\Masters\\x.jpg »)."""
    return os.path.normpath(path) if IS_WINDOWS and path else path


def sqlite_uri(path: str, mode: str = "ro", immutable: bool = False) -> str:
    """URI « file: » d'un fichier SQLite, valide avec une lettre de lecteur, des espaces, « # » ou « ? »."""
    url = urllib.request.pathname2url(os.path.abspath(path))
    if IS_WINDOWS and not url.startswith("//"):
        url = "///" + url.lstrip("/")
    query = f"mode={mode}" + ("&immutable=1" if immutable else "")
    return f"file:{url}?{query}"


def safe_windows_name(name: str) -> str:
    """Évite les noms réservés de Windows (CON, NUL, COM1…) : « CON.jpg » → « CON_.jpg »."""
    stem, ext = os.path.splitext(name)
    if stem.split(".")[0].upper() in WINDOWS_RESERVED:
        return f"{stem}_{ext}"
    return name


# -- ouverture avec l'application par défaut ------------------------------------------------
def open_external(target: str) -> None:
    """Ouvre un fichier, un dossier ou une URL avec l'application par défaut du système (OSError sinon)."""
    if IS_WINDOWS:
        os.startfile(target)        # type: ignore[attr-defined]
        return
    cmd = ["open", target] if IS_MAC else ["xdg-open", target]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def video_player() -> Optional[str]:
    """Chemin de VLC s'il est installé (lit tous les formats des photothèques Apple), sinon None."""
    found = shutil.which("vlc")
    if found:
        return found
    if IS_WINDOWS:
        for base in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
            exe = os.path.join(base, "VideoLAN", "VLC", "vlc.exe") if base else ""
            if exe and os.path.isfile(exe):
                return exe
    return None


def open_video(path: str) -> str:
    """Lit une vidéo avec VLC s'il est installé, sinon avec le lecteur par défaut ; renvoie son nom.

    Le fichier est seulement lu : le lecteur est lancé à part, iphotor ne l'attend pas.
    """
    vlc = video_player()
    if vlc:
        subprocess.Popen([vlc, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, **({} if IS_WINDOWS else {"start_new_session": True}))
        return "VLC"
    open_external(path)
    return "le lecteur vidéo par défaut"


def opener_name() -> str:
    return "Windows" if IS_WINDOWS else ("open" if IS_MAC else "xdg-open")


# -- disques où chercher des bibliothèques ------------------------------------------------
def windows_drives(include_network: bool = False) -> list[str]:
    """Lecteurs présents (« C:\\ », « E:\\ »…), sans lecteurs optiques ni, par défaut, réseau (lents)."""
    if not IS_WINDOWS:
        return []
    try:
        import ctypes
        k32 = ctypes.windll.kernel32           # type: ignore[attr-defined]
        mask = k32.GetLogicalDrives()
        out = []
        for i in range(26):
            if not mask & (1 << i):
                continue
            root = f"{chr(65 + i)}:\\"
            kind = k32.GetDriveTypeW(root)     # 2 amovible, 3 fixe, 4 réseau, 5 optique, 6 RAM
            if kind in (2, 3, 6) or (include_network and kind == 4):
                out.append(root)
        return out
    except (OSError, AttributeError):
        return [f"{c}:\\" for c in "CDEFGHIJ" if os.path.isdir(f"{c}:\\")]


def search_roots() -> list[str]:
    """Dossiers à explorer pour trouver des bibliothèques iPhoto / Photos."""
    home = os.path.expanduser("~")
    if IS_WINDOWS:
        roots = [os.path.join(home, "Pictures"), os.path.join(home, "Images")]
        roots += [d for d in windows_drives() if os.path.splitdrive(home)[0].upper() + "\\" != d.upper()]
        roots.append(home)
    else:
        user = os.environ.get("USER") or os.path.basename(home)
        roots = [f"/media/{user}", f"/run/media/{user}", "/mnt", "/Volumes",
                 os.path.join(home, "Images"), os.path.join(home, "Pictures"), home]
    seen, out = set(), []
    for r in roots:
        k = os.path.normcase(r)
        if k not in seen and os.path.isdir(r):
            seen.add(k)
            out.append(r)
    return out


# -- presse-papiers Windows ----------------------------------------------------------------
def png_to_dib(png: bytes) -> bytes:
    """PNG → DIB (BMP sans son en-tête de fichier de 14 octets), format CF_DIB du presse-papiers."""
    from PIL import Image
    with Image.open(io.BytesIO(png)) as im:
        img = im.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "BMP")
    return buf.getvalue()[14:]


def windows_copy_image(png: bytes) -> None:
    """Place l'image dans le presse-papiers de Windows (CF_DIB). OSError en cas d'échec."""
    if not IS_WINDOWS:
        raise OSError("presse-papiers Windows indisponible sur ce système")
    import ctypes
    from ctypes import wintypes
    dib = png_to_dib(png)
    user32 = ctypes.WinDLL("user32", use_last_error=True)     # type: ignore[attr-defined]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    CF_DIB, GMEM_MOVEABLE = 8, 0x0002
    h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(dib))
    if not h:
        raise OSError("mémoire insuffisante pour le presse-papiers")
    p = kernel32.GlobalLock(h)
    if not p:
        kernel32.GlobalFree(h)
        raise OSError("presse-papiers : verrouillage impossible")
    ctypes.memmove(p, dib, len(dib))
    kernel32.GlobalUnlock(h)
    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(h)
        raise OSError("presse-papiers occupé par une autre application")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(CF_DIB, h):
            kernel32.GlobalFree(h)
            raise OSError("le presse-papiers a refusé l'image")
    finally:
        user32.CloseClipboard()


def platform_label() -> str:
    if IS_WINDOWS:
        return "Windows"
    return "macOS" if IS_MAC else "Linux"


def frozen_dir() -> Optional[str]:
    """Dossier des ressources d'un exécutable PyInstaller, sinon None."""
    return getattr(sys, "_MEIPASS", None)
