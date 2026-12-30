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
# Étape 2 : sauvegardes et restauration
SAUVEGARDE_DOSSIER = "SAUVEGARDE_DOSSIER"        # dossier de sauvegarde absent, refusé ou à choisir
SAUVEGARDE_NON_DEDIE = "SAUVEGARDE_NON_DEDIE"      # dossier non vide : proposer « Sauvegardes iphotor »
SAUVEGARDE_ECHEC = "SAUVEGARDE_ECHEC"            # la copie n'a pas pu être faite ou vérifiée
SAUVEGARDE_INVALIDE = "SAUVEGARDE_INVALIDE"      # sauvegarde absente, incomplète ou altérée
DISQUE_PLEIN = "DISQUE_PLEIN"
RESTAURATION_ECHEC = "RESTAURATION_ECHEC"
CONFIRMATION_ABSENTE = "CONFIRMATION_ABSENTE"
# Étape 3 : écriture GPS
VERIFICATION_ECHEC = "VERIFICATION_ECHEC"        # le fichier écrit ne passe pas la vérification
ECRITURE_ECHEC = "ECRITURE_ECHEC"
# Étape 5 : historique et reprise
INTERROMPUE = "INTERROMPUE"                      # opération coupée (arrêt d'iphotor ou de l'ordinateur)
TEMPORAIRE = "TEMPORAIRE"                        # fichier temporaire d'iphotor laissé par une coupure


class WriteRefused(Exception):
    """Demande refusée par le mode WRITE. Rien n'a été modifié."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return self.message
