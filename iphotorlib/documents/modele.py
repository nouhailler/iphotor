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
PHOTO_SIDE_CM = 1.0       # V4 : pages « une photo par page » : marges gauche / droite réduites…
PHOTO_TOP_CM = 1.5        # … et haut / bas
MAX_PHOTO_H_CM = 12.0


@dataclass
class Image:
    path: str                       # fichier préparé (JPEG / PNG)
    width: int                      # pixels du fichier préparé
    height: int
    caption: str = ""
    detail: str = ""                # ligne secondaire (réglages EXIF, lieu…)
    alt: str = ""
    title: str = ""                 # V4 étape 4 : titre en gras au-dessus de la légende
    facts: list = field(default_factory=list)      # fiche : [(libellé, valeur)] (bloc « sheet »)

    def size_cm(self, max_w: float, max_h: float = MAX_PHOTO_H_CM) -> tuple[float, float]:
        """Taille d'affichage (cm) en gardant les proportions, dans max_w × max_h."""
        if self.width <= 0 or self.height <= 0:
            return max_w, max_w * 0.66
        k = min(max_w / self.width, max_h / self.height)
        return round(self.width * k, 2), round(self.height * k, 2)


@dataclass
class Block:
    kind: str                       # heading | paragraph | photos | image | facts | note | sheet
    text: str = ""
    level: int = 2                  # heading : 1 ou 2
    images: list = field(default_factory=list)     # photos : liste d'Image ; image : une seule
    per_row: int = 2
    rows: list = field(default_factory=list)       # facts : [(libellé, valeur)]
    max_h: float = 0.0              # hauteur maximale des photos (cm) ; 0 : valeur par défaut
    style: str = ""                 # photos : « editorial » = titre au-dessus, texte courant dessous


@dataclass
class Section:
    title: str                      # vide : pas de titre (la section suit le texte d'introduction)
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
    landscape: bool = False         # V4 étape 4 : A4 paysage
    page_numbers: bool = False      # numéros de page (ODT, DOCX, PDF, impression du HTML)
    page_footer: str = ""           # texte répété en bas de chaque page
    intro: str = ""                 # texte d'introduction (après le titre et la couverture)

    @property
    def page_w(self) -> float:
        return PAGE_H_CM if self.landscape else PAGE_W_CM

    @property
    def page_h(self) -> float:
        return PAGE_W_CM if self.landscape else PAGE_H_CM

    @property
    def text_w(self) -> float:
        return round(self.page_w - 2 * MARGIN_CM, 2)

    @property
    def text_h(self) -> float:
        return round(self.page_h - 2 * MARGIN_CM, 2)

    def photo_h(self, per_row: int, max_h: float = 0.0) -> float:
        """Hauteur maximale d'une photo de grille : réglée par le bloc, sinon selon le nombre de colonnes ;
        toujours bornée par la hauteur utile de la page (légende comprise)."""
        h = max_h or (12.0 if per_row <= 1 else 9.0 if per_row == 2 else 6.5 if per_row == 3 else 5.0)
        return min(h, self.text_h - 4.0)


    @property
    def photo_page_w(self) -> float:
        """V4 : largeur utile d'une page « une photo par page » (marges latérales réduites)."""
        return round(self.page_w - 2 * PHOTO_SIDE_CM, 2)

    @property
    def photo_page_h(self) -> float:
        return round(self.page_h - 2 * PHOTO_TOP_CM, 2)

    def page_photo_h(self) -> float:
        """V4 : hauteur maximale d'une photo seule sur sa page, la légende et ses détails tenant en dessous."""
        return round(self.photo_page_h - 2.6, 2)

    def photo_top_space(self, img: "Image", photo_h: float) -> float:
        """V4 : espace au-dessus d'une photo seule sur sa page pour que la photo et sa légende soient
        centrées verticalement (estimation de la hauteur de la légende, avec une marge de sécurité)."""
        free = self.photo_page_h - photo_h - caption_h_cm(img, self.photo_page_w) - 0.2
        return round(max(0.05, free / 2 - 0.3), 2)


def caption_h_cm(img: "Image", width_cm: float) -> float:
    """Hauteur approximative (cm) de la légende d'une photo : titre, légende, détails."""
    def lines(text: str, char_cm: float) -> int:
        per = max(10, int(width_cm / char_cm))
        return sum(max(1, -(-len(part) // per)) for part in text.split("\n"))
    h = 0.0
    if img.title:
        h += 0.1 + 0.45 * lines(img.title, 0.21)
    if img.caption:
        h += 0.4 + 0.45 * lines(img.caption, 0.2)
    if img.detail:
        h += 0.4 * lines(img.detail, 0.18)
    return h


def photo_width_cm(per_row: int, text_w: float = TEXT_W_CM) -> float:
    n = max(1, per_row)
    return round((text_w - GAP_CM * (n - 1)) / n, 2)


def chunks(items: list, n: int) -> list:
    n = max(1, n)
    return [items[i:i + n] for i in range(0, len(items), n)]
