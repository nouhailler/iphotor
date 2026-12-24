"""Modèle de document commun aux écrivains HTML, ODT, DOCX (et PDF par l'ODT).

Document → Sections → Blocs. Les images sont des fichiers JPEG ou PNG déjà préparés (copies réduites
dans un dossier de travail) : les écrivains ne lisent jamais les originaux.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

PAGE_W_CM = 21.0          # A4 portrait
PAGE_H_CM = 29.7
MARGIN_CM = 2.0
TEXT_W_CM = PAGE_W_CM - 2 * MARGIN_CM      # 17 cm
GAP_CM = 0.4
MAX_PHOTO_H_CM = 12.0


@dataclass
class Image:
    path: str                       # fichier préparé (JPEG / PNG)
    width: int                      # pixels du fichier préparé
    height: int
    caption: str = ""
    detail: str = ""                # ligne secondaire (réglages EXIF, lieu…)
    alt: str = ""

    def size_cm(self, max_w: float, max_h: float = MAX_PHOTO_H_CM) -> tuple[float, float]:
        """Taille d'affichage (cm) en gardant les proportions, dans max_w × max_h."""
        if self.width <= 0 or self.height <= 0:
            return max_w, max_w * 0.66
        k = min(max_w / self.width, max_h / self.height)
        return round(self.width * k, 2), round(self.height * k, 2)


@dataclass
class Block:
    kind: str                       # heading | paragraph | photos | image | facts | note
    text: str = ""
    level: int = 2                  # heading : 1 ou 2
    images: list = field(default_factory=list)     # photos : liste d'Image ; image : une seule
    per_row: int = 2
    rows: list = field(default_factory=list)       # facts : [(libellé, valeur)]


@dataclass
class Section:
    title: str
    subtitle: str = ""
    blocks: list = field(default_factory=list)
    page_break: bool = True         # nouvelle page avant la section (sauf la première)


@dataclass
class Document:
    title: str
    subtitle: str = ""
    sections: list = field(default_factory=list)
    accent: str = "#3672CF"         # couleur d'accent (design system, thème clair)
    text_color: str = "#202631"
    muted: str = "#646F7F"
    footer: str = ""                # mention en bas (attribution des cartes, date de création…)
    author: str = "iphotor"
    lang: str = "fr-FR"
    cover: Optional[Image] = None   # image de couverture (carte ou photo)


def photo_width_cm(per_row: int) -> float:
    n = max(1, per_row)
    return round((TEXT_W_CM - GAP_CM * (n - 1)) / n, 2)


def chunks(items: list, n: int) -> list:
    n = max(1, n)
    return [items[i:i + n] for i in range(0, len(items), n)]
