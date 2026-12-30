# Sécurité du mode WRITE

> Ce que le mode WRITE refuse, pourquoi, et comment c'est vérifié. Résultats :
> [WRITE_TEST_RESULTS](../testing/WRITE_TEST_RESULTS.md).

## 1. Menaces et réponses

| Menace | Réponse | Code | Test |
|---|---|---|---|
| Chemin hors du dossier ouvert, `..`, caractère nul | chemin réel (`realpath`) sous la racine réelle | `HORS_RACINE`, `FICHIER_ABSENT` | `Securite.test_traversee_de_chemin` |
| Lien symbolique (le fichier, un dossier parent, même vers l'intérieur) | aucun composant du chemin n'est un lien | `LIEN_SYMBOLIQUE` | `Securite.test_liens_symboliques` |
| Lien physique (le même contenu sous un autre nom) | `st_nlink == 1` | `LIEN_PHYSIQUE` | `Securite.test_lien_physique` |
| Bibliothèque Apple, même ouverte comme dossier | tout parent jusqu'à la racine du disque : suffixes `.photoslibrary`, `.photolibrary`, `.migratedphotolibrary`, `.aplibrary`, nom commençant par `iPhoto Library`, `AlbumData.xml`, `database/Photos.sqlite`, `photos.db` ou `Library.apdb` ; dans le doute (dossier illisible), refus | `BIBLIOTHEQUE_APPLE` | `Fonctionnels.test_bibliotheques_apple_refusees` |
| Bibliothèque ou source consultée connue | contexte `protected` | `SOURCE_PROTEGEE` | `Fonctionnels.test_fichiers_non_autorises` |
| Mode bibliothèque, album virtuel | `mode_folder` et racine exigés | `MODE_NON_DOSSIER` | idem |
| Sauvegarde modifiée par erreur | marqueur `.iphotor-sauvegardes` au-dessus du fichier | `DOSSIER_SAUVEGARDE` | `Securite.test_sauvegardes_jamais_modifiables` |
| Fichier d'un autre propriétaire, sans droit, dossier non inscriptible | droits vérifiés à l'inspection | `PROPRIETAIRE`, `PERMISSION` | `Fonctionnels.test_fichier_et_dossier_en_lecture_seule` |
| Disque monté en lecture seule | `statvfs` | `DISQUE_LECTURE_SEULE` | `DisquePlein.test_disque_monte_en_lecture_seule` |
| Format non validé, extension trompeuse | contenu (`FF D8 FF`, Pillow `JPEG`) **et** extension `.jpg`/`.jpeg`/`.jpe` | `FORMAT_NON_VALIDE` | `Formats.*` |
| Fichier remplacé, ou modifié sans changer ni taille ni date, entre l'inspection et l'écriture | empreinte : périphérique, inode, taille, `mtime_ns`, SHA-256 | `FICHIER_MODIFIE` | `Securite.test_fichier_remplace_entre_inspection_et_ecriture`, `test_contenu_change_sans_changer_taille_ni_date` |
| Modification concurrente pendant l'écriture | empreinte recontrôlée avant et après la vérification, et juste avant `os.replace` | `FICHIER_MODIFIE` | `Securite.test_modification_concurrente_pendant_l_ecriture` |
| Écriture d'ExifTool qui change autre chose que le GPS | vérification complète du temporaire avant tout remplacement | `VERIFICATION_ECHEC` | `Fonctionnels.test_verification_du_temporaire_en_echec` |
| Écriture sans sauvegarde | la sauvegarde précède toujours l'appel d'ExifTool ; aucun paramètre ne la désactive | `SAUVEGARDE_DOSSIER`, `SAUVEGARDE_ECHEC` | `Securite.test_sauvegarde_ne_peut_pas_etre_contournee` |
| Écriture sans confirmation | `confirmed=True` exigé | `CONFIRMATION_ABSENTE` | `Fonctionnels.test_refuser_sans_confirmation` |
| Jeton inventé ou expiré | jeton tiré au hasard, gardé par le service, 30 min | `JETON_INCONNU` | `Securite.test_jeton_inconnu_ou_expire` |
| Disque plein | place vérifiée avant la copie ; retour en arrière si la copie échoue | `DISQUE_PLEIN` | `DisquePlein.*` |
| Coupure brutale | statuts au journal avec `pid` ; reprise au démarrage, sur preuve | `INTERROMPUE` | `InterruptionBrutale.*` |
| Sauvegarde altérée | SHA-256 de la sauvegarde contrôlé avant toute restauration | `SAUVEGARDE_INVALIDE` | `Securite.test_sauvegarde_alteree_pas_de_restauration` |
| GPX piégé (entités XML) | `DOCTYPE` et `ENTITY` refusés avant l'analyse ; taille et nombre de points bornés | `GpxError` | `tests/test_gpxsync.py` |

## 2. Appel d'ExifTool

- `subprocess.run([...])` **sans shell**, liste d'arguments fixe, `--` avant le chemin ;
- valeurs numériques formatées par iphotor (jamais un texte saisi) ;
- `-o <temporaire>` : ExifTool crée un nouveau fichier, il n'ouvre jamais l'original en écriture ;
- délai : 10 s (version), 60 s (lecture), 120 s (écriture) ;
- version 13.0 au moins ; 13.25 testée.

## 3. Ce que le mode WRITE ne fait pas

- aucune connexion Internet (recherche de villes hors ligne ; tuiles de carte seulement si
  l'utilisateur les a permises dans les réglages, comme avant la V5) ;
- aucune suppression de photo ; aucune suppression de sauvegarde ;
- aucune modification d'un autre champ que les coordonnées GPS ;
- aucune écriture déclenchée par un événement extérieur : toujours un geste et une confirmation.

## 4. Limites connues

- Un programme qui modifie la photo **pendant** la fraction de seconde entre le dernier contrôle et
  `os.replace` n'est pas détectable par un contrôle d'empreinte. La vérification finale compare le
  fichier remplacé à la sauvegarde : une différence passe l'opération en `RECOVERY_REQUIRED`, et la
  sauvegarde permet de restaurer.
- Les droits sont ceux de l'utilisateur : iphotor ne protège pas contre un autre programme du même
  utilisateur.
- Un fichier en cours de synchronisation (Nextcloud, Dropbox…) peut être réécrit par le client de
  synchronisation après coup ; ce cas n'est pas testé.
