"""PDF par conversion de l'ODT avec LibreOffice (décision du 24/12/2026 : aucune dépendance Python
ajoutée). LibreOffice est lancé sans interface, avec un profil temporaire (il ne touche pas au profil
de l'utilisateur et fonctionne même si LibreOffice est déjà ouvert), sur le seul fichier ODT produit
par iphotor. Aucune connexion réseau n'est nécessaire.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Optional

TIMEOUT = 300


class PdfUnavailable(RuntimeError):
    pass


def find_soffice() -> Optional[str]:
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    if sys.platform.startswith("win"):
        for base in (os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")):
            p = os.path.join(base, "LibreOffice", "program", "soffice.exe")
            if os.path.isfile(p):
                return p
    if sys.platform == "darwin":
        p = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
        if os.path.isfile(p):
            return p
    return None


def available() -> bool:
    return find_soffice() is not None


MISSING = ("Le PDF est produit en convertissant le document OpenDocument avec LibreOffice, qui n'est pas "
           "installé. Installez LibreOffice (paquet libreoffice-writer), ou exportez en ODT ou DOCX puis "
           "utilisez « Exporter en PDF » de votre traitement de texte.")


def convert(src: str, dest_pdf: str, timeout: int = TIMEOUT, fmt: str = "pdf") -> str:
    """Convertit src (ODT, DOCX…) en dest_pdf (ou au format fmt). Lève PdfUnavailable sans LibreOffice,
    RuntimeError si la conversion échoue."""
    exe = find_soffice()
    if exe is None:
        raise PdfUnavailable(MISSING)
    work = tempfile.mkdtemp(prefix="iphotor-pdf-")
    try:
        profile = os.path.join(work, "profil")
        out = os.path.join(work, "sortie")
        os.makedirs(out)
        uri = "file:///" + profile.replace("\\", "/").lstrip("/")
        cmd = [exe, f"-env:UserInstallation={uri}", "--headless", "--invisible", "--norestore",
               "--nolockcheck", "--convert-to", fmt, "--outdir", out, src]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=flags)
        except subprocess.TimeoutExpired:
            raise RuntimeError("LibreOffice n'a pas terminé la conversion à temps.") from None
        made = glob.glob(os.path.join(out, "*." + fmt.split(":")[0]))
        if not made:
            detail = (res.stderr or res.stdout or "").strip().splitlines()
            raise RuntimeError("La conversion par LibreOffice a échoué"
                               + (f" : {detail[-1]}" if detail else "."))
        shutil.move(made[0], dest_pdf + ".part")
        os.replace(dest_pdf + ".part", dest_pdf)
        return dest_pdf
    finally:
        shutil.rmtree(work, ignore_errors=True)
