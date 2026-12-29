"""Erreurs structurées du mode WRITE : un code stable et un message en français."""

from __future__ import annotations

# Codes stables (journal, tests, interface).
EXIFTOOL_ABSENT = "EXIFTOOL_ABSENT"
EXIFTOOL_VERSION = "EXIFTOOL_VERSION"
EXIFTOOL_ERREUR = "EXIFTOOL_ERREUR"
PLATEFORME = "PLATEFORME"
MODE_NON_DOSSIER = "MODE_NON_DOSSIER"
HORS_RACINE = "HORS_RACINE"
LIEN_SYMBOLIQUE = "LIEN_SYMBOLIQUE"
LIEN_PHYSIQUE = "LIEN_PHYSIQUE"
BIBLIOTHEQUE_APPLE = "BIBLIOTHEQUE_APPLE"
SOURCE_PROTEGEE = "SOURCE_PROTEGEE"
DOSSIER_SAUVEGARDE = "DOSSIER_SAUVEGARDE"
FICHIER_ABSENT = "FICHIER_ABSENT"
PAS_UN_FICHIER = "PAS_UN_FICHIER"
PROPRIETAIRE = "PROPRIETAIRE"
PERMISSION = "PERMISSION"
DISQUE_LECTURE_SEULE = "DISQUE_LECTURE_SEULE"
FORMAT_NON_VALIDE = "FORMAT_NON_VALIDE"
FICHIER_MODIFIE = "FICHIER_MODIFIE"
JETON_INCONNU = "JETON_INCONNU"
COORDONNEES = "COORDONNEES"


class WriteRefused(Exception):
    """Demande refusée par le mode WRITE. Rien n'a été modifié."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return self.message
