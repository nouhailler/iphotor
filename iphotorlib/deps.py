"""Diagnostic des dépendances obligatoires et facultatives."""

from __future__ import annotations

import importlib
import shutil
from dataclasses import dataclass

from . import osutil


@dataclass
class Dep:
    name: str
    role: str
    available: bool
    detail: str
    required: bool = False
    package: str = ""


def _module(name: str) -> tuple[bool, str]:
    try:
        m = importlib.import_module(name)
        return True, str(getattr(m, "__version__", getattr(m, "VERSION", "")) or "présent")
    except Exception as exc:
        return False, type(exc).__name__


def _light(name: str, dist: str) -> tuple[bool, str]:
    """Présence d'un module sans l'importer (onnxruntime est lourd à charger)."""
    import importlib.util
    try:
        if importlib.util.find_spec(name) is None:
            return False, "absent"
    except (ImportError, ValueError):
        return False, "absent"
    try:
        from importlib.metadata import version
        return True, version(dist)
    except Exception:
        return True, "présent"


def _visual() -> list[Dep]:
    """V4 : recherche visuelle, niveau 2 (DINOv2) ; le niveau 1 n'a besoin que de Pillow."""
    ok_np, v_np = _light("numpy", "numpy")
    ok_ort, v_ort = _light("onnxruntime", "onnxruntime")
    pkg_np = "pip : numpy" if osutil.IS_WINDOWS else "python3-numpy"
    return [Dep("numpy", "recherche visuelle DINOv2 (calcul des vecteurs, recherche rapide)", ok_np, v_np, False, pkg_np),
            Dep("onnxruntime", "recherche visuelle DINOv2 (modèle exécuté sur le processeur)", ok_ort, v_ort, False,
                "pip : onnxruntime" if osutil.IS_WINDOWS else "python3-onnxruntime")]


def _programs() -> list[Dep]:
    """Programmes externes facultatifs : LibreOffice (V4, PDF des carnets et catalogues) et ffmpeg (4.1, vidéo)."""
    out = []
    try:
        from .documents import pdf
        p = pdf.find_soffice()
    except Exception:
        p = None
    out.append(Dep("LibreOffice", "export PDF des carnets et des catalogues", p is not None, p or "absent", False,
                   "libreoffice.org (Program Files\\LibreOffice)" if osutil.IS_WINDOWS else "libreoffice-writer"))
    try:
        from . import video
        p = video.find_ffmpeg()
    except Exception:
        p = None
    out.append(Dep("ffmpeg", "vidéo d'un itinéraire ou d'un carnet (MP4)", p is not None, p or "absent", False,
                   "winget install Gyan.FFmpeg (ou ffmpeg.org)" if osutil.IS_WINDOWS else "ffmpeg"))
    return out


def check() -> list[Dep]:
    out = []
    ok, v = _module("tkinter")
    out.append(Dep("Tkinter", "interface graphique", ok, v, True, "python3-tk"))
    ok, v = _module("PIL")
    out.append(Dep("Pillow", "lecture des images, EXIF, miniatures, empreintes", ok, v, True, "python3-pil"))
    ok, v = _module("PIL.ImageTk")
    out.append(Dep("Pillow ImageTk", "affichage des images", ok, v, True, "python3-pil.imagetk"))
    if osutil.IS_WINDOWS:
        return out + _windows_extras() + _programs() + _visual()
    heif_gdk = False
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        heif_gdk = any("heif" in f.get_name().lower() or "avif" in f.get_name().lower()
                       for f in GdkPixbuf.Pixbuf.get_formats())
        gdk_detail = "chargeur HEIF présent" if heif_gdk else "GdkPixbuf présent, chargeur HEIF absent"
    except Exception as exc:
        gdk_detail = type(exc).__name__
    out.append(Dep("GdkPixbuf + heif-gdk-pixbuf", "affichage des HEIC", heif_gdk, gdk_detail, False,
                   "python3-gi gir1.2-gdkpixbuf-2.0 heif-gdk-pixbuf"))
    ok, v = _module("pillow_heif")
    out.append(Dep("pillow-heif", "HEIC (affichage et EXIF) via Pillow", ok, v, False, "python3-pillow-heif"))
    ok, v = _module("rawpy")
    out.append(Dep("rawpy", "développement des RAW sans aperçu intégré", ok, v, False, "pip : rawpy"))
    for tool, role, pkg in (("exiftool", "EXIF des HEIC et formats rares ; V5 : nécessaire pour modifier les coordonnées GPS des JPEG",
                             "libimage-exiftool-perl"),
                            ("wl-copy", "copie d'image dans le presse-papiers (Wayland)", "wl-clipboard"),
                            ("xclip", "copie d'image dans le presse-papiers (X11)", "xclip"),
                            ("xdg-open", "ouvrir un fichier, un dossier, OpenStreetMap", "xdg-utils")):
        p = shutil.which(tool)
        out.append(Dep(tool, role, p is not None, p or "absent", False, pkg))
    return out + _programs() + _visual()


def _windows_extras() -> list[Dep]:
    out = []
    ok, v = _module("pillow_heif")
    out.append(Dep("pillow-heif", "HEIC (affichage et EXIF) via Pillow", ok, v, False, "pip : pillow-heif"))
    ok, v = _module("rawpy")
    out.append(Dep("rawpy", "développement des RAW sans aperçu intégré", ok, v, False, "pip : rawpy"))
    p = shutil.which("exiftool")
    out.append(Dep("exiftool", "EXIF des HEIC et formats rares", p is not None, p or "absent", False,
                   "exiftool.org (exiftool.exe dans le PATH)"))
    out.append(Dep("Presse-papiers", "copie d'image (format DIB de Windows)", True, "intégré", False, ""))
    out.append(Dep("Ouverture des fichiers", "application par défaut, navigateur", True, "intégré (Windows)",
                   False, ""))
    return out


def report_lines() -> list[str]:
    lines = []
    for d in check():
        mark = "✔" if d.available else ("✘" if d.required else "–")
        need = "obligatoire" if d.required else "facultatif"
        lines.append(f"{mark} {d.name:<28} {need:<12} {d.role} ({d.detail})"
                     + ("" if d.available else f" — paquet : {d.package}"))
    return lines
