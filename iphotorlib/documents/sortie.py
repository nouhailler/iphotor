"""Étapes communes à tous les exports de documents (carnets, catalogues) : dossier de travail,
copies réduites des photos, cartes figées, écriture au format demandé. Le dossier de travail est
toujours supprimé à la fin ; seule la destination choisie par l'utilisateur reçoit un fichier."""

from __future__ import annotations

import os
import shutil
import tempfile
from typing import Callable, Optional

from . import docx as docx_w, html as html_w, images, odt as odt_w, pdf as pdf_w
from .modele import Document


class Travail:
    """Dossier de travail temporaire et progression (annulable) d'un export."""

    def __init__(self, progress: Optional[Callable[[int, int, str], None]] = None, cancel=None,
                 prefix: str = "iphotor-doc-"):
        self.progress = progress
        self.cancel = cancel
        self.dir = tempfile.mkdtemp(prefix=prefix)
        self.total = 1

    def step(self, done: int, text: str) -> None:
        if self.cancel is not None and self.cancel.is_set():
            raise RuntimeError("Export annulé.")
        if self.progress:
            self.progress(done, self.total, text)

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def prepare_photos(self, photos: list, max_px: int) -> dict:
        """Copies réduites, sans métadonnées : {(portée, clé): (chemin, largeur, hauteur)}. Une photo
        illisible ou introuvable est simplement absente du résultat (l'appelant le signale)."""
        out = {}
        for i, p in enumerate(photos):
            self.step(i, f"Préparation des photos : {i + 1} / {len(photos)}")
            dest = os.path.join(self.dir, "photos", f"{i:05d}.jpg")
            wh = images.prepare(p.get("path") or "", dest, max_px)
            if wh:
                out[(p["scope"], p["key"])] = (dest, wh[0], wh[1])
        return out

    def map(self, name: str, days: list, tile_dir: str, size: tuple) -> Optional[dict]:
        """Carte figée (tuiles en cache seulement) : {"path", "w", "h", "tiles", "missing"} ou None."""
        from .. import cartefixe
        r = cartefixe.render(days, tile_dir, size, scale=1.6)
        if r is None:
            return None
        path = os.path.join(self.dir, "cartes", f"{name or 'x'}.png")
        w, h = cartefixe.save(r, path)
        return {"path": path, "w": w, "h": h, "tiles": r["tiles"], "missing": r["missing"]}

    def write(self, doc: Document, fmt: str, dest: str) -> str:
        """Écrit le document au format fmt : HTML dans le dossier dest (créé, jamais réutilisé), sinon le
        fichier dest. PDF : ODT intermédiaire converti par LibreOffice."""
        self.step(self.total - 1, "Écriture du document…")
        if fmt == "html":
            os.makedirs(dest, exist_ok=False)
            return html_w.write(doc, dest)
        if fmt == "odt":
            return odt_w.write(doc, dest)
        if fmt == "docx":
            return docx_w.write(doc, dest)
        if fmt == "pdf":
            self.step(self.total - 1, "Conversion en PDF par LibreOffice…")
            return pdf_w.convert(odt_w.write(doc, os.path.join(self.dir, "document.odt")), dest)
        raise ValueError(f"Format inconnu : {fmt}")
