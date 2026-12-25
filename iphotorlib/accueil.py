"""Contenu de la page d'accueil intégrée (sans Tkinter).

La page elle-même (`HomePage`, dans iphotor.py) ne fait que dessiner ce contenu. Chaque
fonctionnalité peut porter une clé d'action : l'interface la relie à une méthode réelle de la
fenêtre principale (voir `MainWindow._home_actions`). Une clé inconnue de l'interface n'affiche
aucun lien : la page ne propose jamais d'action fictive.

Les textes décrivent le comportement réel d'iphotor : lecture seule, aucun serveur, formats
selon les dépendances facultatives présentes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

HERO_TITLE = "Toutes vos photos. Une seule application."
HERO_SUBTITLE = ("Explorez, retrouvez, comparez et organisez vos souvenirs photographiques, qu'ils proviennent "
                 "d'anciennes bibliothèques Apple ou de simples dossiers sur votre ordinateur.")
HERO_POINTS = (
    "Bibliothèques iPhoto et Photos lues sans macOS",
    "Lecture seule : vos originaux ne sont jamais modifiés",
    "Tout reste sur votre ordinateur, sans compte",
)

# V3 (étape 4) : tableau de bord en tête de l'accueil
DASH_TITLE = "Votre photothèque, autrement."
DASH_SUBTITLE = "Explorez, organisez et redécouvrez vos photographies."
DASH_EMPTY = ("Ouvrez une bibliothèque iPhoto ou Photos, ou explorez un dossier d'images : vos photos, vos "
              "albums et vos sources récentes apparaîtront ici.")

# Accès rapides : (clé d'action, icône, titre, précision). Chaque clé est reliée à une fonction réelle
# (MainWindow.home_action) ; une clé indisponible dans la vue courante n'est pas dessinée.
QUICK = (
    ("all", "photos", "Toutes les photos", "La grille complète"),
    ("timeline", "event", "Chronologie", "Années, mois, jours"),
    ("search", "search", "Recherche avancée", "Critères combinés"),
    ("stats", "chart", "Statistiques", "Dates, appareils, formats"),
    ("map", "pin", "Carte", "Photos géolocalisées"),
    ("duplicates", "duplicate", "Doublons", "Copies et photos proches"),
    ("albums", "album", "Albums", "Hiérarchie d'origine"),
    ("history", "refresh", "Historiques", "Photos déjà vues"),
)

CTA_TITLE = "Vos souvenirs méritent d'être retrouvés."
CTA_TEXT = ("Ouvrez votre ancienne photothèque Apple ou explorez simplement un dossier d'images. Iphotor vous "
            "aide à retrouver et à organiser vos photographies, tout en préservant vos fichiers originaux.")

PRIVACY_TITLE = "Vos souvenirs restent sur votre ordinateur."
PRIVACY_TEXT = ("Iphotor lit les bibliothèques originales et travaille avec ses propres index et caches locaux. "
                "Il ne modifie pas les bases de données Apple.")


@dataclass(frozen=True)
class Item:
    icon: str
    title: str
    text: str
    action: Optional[str] = None      # clé d'action réelle (MainWindow._home_actions)
    action_label: str = ""


@dataclass(frozen=True)
class Family:
    key: str
    name: str
    tagline: str
    icon: str
    color: str                         # rôle de couleur de la palette (accent, success, video, favorite)
    items: tuple = field(default_factory=tuple)


WHY = (
    Item("photos", "Retrouvez vos anciennes photos",
         "Explorez vos bibliothèques iPhoto et Apple Photos, même les anciennes versions."),
    Item("lock", "Gardez le contrôle de vos fichiers",
         "Iphotor consulte vos bibliothèques en lecture seule. Les originaux ne sont jamais modifiés."),
    Item("library", "Centralisez vos sources",
         "Parcourez plusieurs bibliothèques et dossiers sans devoir déplacer vos photos."),
    Item("cloud_off", "Travaillez localement",
         "Aucun compte ni serveur. Internet ne sert qu'au fond de la carte (OpenStreetMap), désactivable."),
    Item("search", "Retrouvez facilement vos souvenirs",
         "Recherche multicritère, chronologie, tags, favoris et albums intelligents."),
    Item("chart", "Analysez votre collection",
         "Détection des doublons, statistiques, métadonnées EXIF et géolocalisation."),
)

FAMILIES = (
    Family("explorer", "Explorer", "Parcourir vos photothèques et vos dossiers", "search", "accent", (
        Item("library", "Bibliothèques iPhoto et Photos",
             "iPhoto 9.x et Photos 1 à 10, albums, dossiers et événements conservés.",
             "open_library", "Ouvrir"),
        Item("folder_open", "Exploration de dossiers",
             "N'importe quel dossier d'images, sous-dossiers compris.", "open_folder", "Ouvrir"),
        Item("search", "Recherche avancée",
             "Dates, appareil, objectif, ISO, tags, notes, lieux : critères combinés.", "search", "Rechercher"),
        Item("event", "Chronologie",
             "Vos photos par année, par mois puis par jour.", "timeline", "Afficher"),
        Item("photos", "Visionneuse avec zoom",
             "Plein écran, zoom à la molette, déplacement et touches 0 et 1."),
        Item("album", "Albums et événements",
             "La hiérarchie d'origine de la photothèque, homonymes distingués.", "library_mode", "Afficher"),
    )),
    Family("analyser", "Analyser", "Comprendre et nettoyer votre collection", "chart", "success", (
        Item("duplicate", "Détection des doublons",
             "Copies exactes et photos proches. Rien n'est jamais supprimé.", "duplicates", "Rechercher"),
        Item("compare", "Comparaison de deux photos",
             "Deux photos sélectionnées côte à côte, avec leurs métadonnées."),
        Item("scan", "Analyse des métadonnées EXIF",
             "Appareil, réglages, dimensions et GPS, dans un index local.", "analyze", "Analyser"),
        Item("chart", "Statistiques photographiques",
             "Répartitions par date, appareil, objectif, format.", "stats", "Ouvrir"),
        Item("pin", "Carte des photos géolocalisées",
             "Carte OpenStreetMap des photos qui ont des coordonnées, avec zoom et vignettes.", "map", "Ouvrir"),
    )),
    Family("organiser", "Organiser", "Classer sans toucher aux originaux", "album", "favorite", (
        Item("heart", "Favoris", "Marquez vos photos préférées d'un clic ou de la touche F."),
        Item("tag", "Tags et notes personnelles", "Mots-clés et commentaires, enregistrés à part."),
        Item("album_add", "Albums virtuels",
             "Des photos de plusieurs sources réunies, sans aucune copie.", "new_valbum", "Créer"),
        Item("smart", "Albums intelligents",
             "Une recherche enregistrée qui se met à jour toute seule.", "search", "Créer"),
        Item("check", "Sélection multiple et actions groupées",
             "Ctrl+clic, Maj+clic : favoris, tags, copie, export en une fois."),
        Item("basket", "Panier d'export", "Rassemblez des photos au fil de l'eau, exportez-les ensuite.",
             "basket", "Ouvrir"),
    )),
    Family("partager", "Partager et exporter", "Emporter vos photos ailleurs", "export", "video", (
        Item("folder_arrow", "Copie sécurisée vers un dossier",
             "Vers l'emplacement de votre choix, sans jamais écraser un fichier."),
        Item("file", "Export CSV et JSON", "Les métadonnées de la sélection, de la vue ou de la source.",
             "export", "Exporter"),
        Item("export", "Galerie HTML", "Une galerie autonome, consultable dans un navigateur.",
             "export", "Créer"),
        Item("play", "Diaporama plein écran", "Intervalle réglable, ordre chronologique ou aléatoire.",
             "slideshow", "Lancer"),
        Item("copy", "Copie renommée et conversion",
             "Noms selon un motif, conversion en JPEG et taille maximale."),
    )),
)

LIBRARIES = (
    Item("photos", "iPhoto 9.x", "AlbumData.xml : albums, événements, dossiers, légendes et notes."),
    Item("library", "Photos 1 à 4", "macOS 10.10 à 10.14 : albums, dossiers, moments, favoris."),
    Item("library", "Photos 5 à 10", "macOS 10.15 et suivants : version détectée, iCloud, photothèque "
                                     "partagée, mots-clés, personnes et lieux. Vérifié sur des "
                                     "bibliothèques de test."),
    Item("folder_open", "Dossiers classiques", "N'importe quel dossier d'images, disque interne ou externe."),
)

# (formats, prise en charge, remarque sur les dépendances)
FORMATS = (
    ("JPEG, PNG, BMP, GIF, TIFF", "Natif",
     "Décodés par Pillow, inclus dans toutes les installations."),
    ("HEIC / HEIF", "Facultatif",
     "Debian : heif-gdk-pixbuf (recommandé par le paquet) ou python3-pillow-heif. "
     "Windows : pillow-heif est inclus dans l'exécutable."),
    ("RAW : CR2, NEF, ARW, DNG, PEF, SRW", "Aperçu intégré",
     "L'aperçu JPEG contenu dans le fichier est affiché ; rawpy (facultatif) développe les RAW sans aperçu."),
    ("Vidéos : MOV, MP4, AVI, MPG", "Vignette",
     "Vignette dans la grille ; la lecture se fait dans le lecteur vidéo du système."),
)

PRIVACY = (
    "Lecture seule des bibliothèques sources",
    "Aucune modification des originaux",
    "Aucune suppression de photos",
    "Aucune photo envoyée (seul le fond de carte est téléchargé)",
    "Aucune synchronisation cloud",
    "Index et miniatures conservés localement",
    "Favoris, tags et notes enregistrés séparément des photothèques",
    "Copies réalisées uniquement vers un emplacement que vous choisissez",
)

PLATFORMS = (
    ("Debian 13", (
        "Installation par le paquet .deb",
        "Lancement depuis le menu des applications",
        "Ou depuis le terminal : iphotor",
    )),
    ("Windows 10 / 11", (
        "Archive iphotor.exe en préparation (pas encore publiée)",
        "En attendant : py iphotor.py, avec Pillow",
        "Logiciel libre, licence MIT",
    )),
)

SECTIONS = (
    ("why", "Pourquoi Iphotor ?"),
    ("features", "Fonctionnalités"),
    ("compat", "Compatibilité"),
    ("privacy", "Confidentialité"),
    ("platforms", "Plateformes"),
)


def action_keys() -> set[str]:
    """Toutes les clés d'action utilisées par le contenu."""
    keys = {"open_library", "open_folder", "features"}
    keys.update(k for k, *_rest in QUICK)
    for fam in FAMILIES:
        keys.update(i.action for i in fam.items if i.action)
    return keys


def capture_path(theme: str) -> Optional[str]:
    """Capture réelle de l'interface (bibliothèque de démonstration) pour le thème, si elle existe."""
    for name in (f"accueil-{'sombre' if theme == 'dark' else 'clair'}.png", "accueil-clair.png"):
        path = os.path.join(ASSETS_DIR, name)
        if os.path.isfile(path):
            return path
    return None


def version_line(version: str, platform: str) -> str:
    return f"Version {version}  ·  {platform}"
