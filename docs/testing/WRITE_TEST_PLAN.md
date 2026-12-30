# Plan de tests du mode WRITE (5.0)

> Cahier des charges, § 8. Résultats : [WRITE_TEST_RESULTS](WRITE_TEST_RESULTS.md).

## 1. Règles

- **Fichiers réels sur le disque, ExifTool réel.** Aucun mock ne remplace une écriture. Quelques
  fonctions sont remplacées le temps d'un test **pour provoquer une panne** (erreur d'ExifTool,
  modification concurrente, vérification falsifiée) ; ces tests complètent les autres sans les
  remplacer.
- **JPEG générés** (`tests/helpers.scene`, Pillow, ExifTool) : aucune photo privée.
- **Coupure réelle** : un processus qui écrit est tué par `SIGKILL` à trois moments.
- **Disque plein réel** : `tmpfs` de 3 Mo monté dans un espace de noms utilisateur
  (`unshare -r -m`), sans droits d'administrateur ; disque en lecture seule : le même, remonté en
  lecture seule par liaison.
- Les fichiers non sélectionnés sont vérifiés par leur empreinte complète (`helpers.snapshot` :
  SHA-256, taille, date).

## 2. Fichiers

| Fichier | Contenu | Lancement |
|---|---|---|
| `tests/test_write_gps.py` | service, sans interface : fonctionnels, intégrité, sécurité, coupures, disque plein, formats, architecture | `python3 -m unittest discover -s tests -p "test_write_gps.py"` |
| `tests/test_gpxsync.py` | calcul des positions d'après un parcours GPX, essai `--gpx` | `python3 tests/test_gpxsync.py` |
| `tests/test_gui_write.py` | interface : une photo, recherche de villes hors ligne (base fictive), une sélection, reprise, historique, fiche, restauration | `python3 tests/test_gui_write.py` (écran) |
| `tests/test_gui_gpx.py` | fenêtre GPX, lecture seule | `python3 tests/test_gui_gpx.py` (écran) |
| `tests/test_gui_gpx_ecriture.py` | fenêtre GPX, validation et enregistrement | `python3 tests/test_gui_gpx_ecriture.py` (écran) |

Tous sont lancés par `tests/run_tests.sh`, avec la suite existante (non-régression). Les tests
d'interface demandent un affichage : un écran virtuel suffit (`Xephyr :96 -screen 1500x950`,
puis `DISPLAY=:96`). Captures facultatives : `IPHOTOR_CAPTURES=<dossier>`.

## 3. Correspondance avec le cahier des charges

### Jeu de fichiers (§ 8)

| Demandé | Couvert par |
|---|---|
| JPEG sans GPS, avec GPS, EXIF complet, orientation, MakerNotes | variantes `plain`, `gps`, `full`, `vignette`, `noexif`, `gray`, `progressive` |
| TIFF, HEIC, DNG | refus vérifié (`Formats.test_formats_non_valides_refuses`) ; HEIC : en-tête seul, pas d'échantillon réel |
| RAW de plusieurs constructeurs | **non couvert** : aucun échantillon disponible ; format refusé |

### Tests fonctionnels

| Demandé | Test |
|---|---|
| Ajouter des coordonnées | `Fonctionnels.test_ajouter_des_coordonnees`, `test_gui_write` |
| Modifier des coordonnées existantes | `Fonctionnels.test_modifier_des_coordonnees_existantes` |
| Annuler | `Fonctionnels.test_annuler_apres_previsualisation` ; confirmation refusée dans `test_gui_write` |
| Refuser | `Fonctionnels.test_refuser_sans_confirmation` |
| Coordonnées invalides | `Fonctionnels.test_coordonnees_invalides` (91, −90,0001, 180,5, −181, texte, NaN, infini, altitude) |
| Fichier non autorisé | `Fonctionnels.test_fichiers_non_autorises`, `test_bibliotheques_apple_refusees` |
| Fichier non sélectionné | `Fonctionnels.test_fichiers_non_selectionnes_inchanges` ; photos non retenues dans les tests d'interface |
| Fichier en lecture seule | `Fonctionnels.test_fichier_et_dossier_en_lecture_seule` ; `test_gui_write` |
| Restaurer | `Fonctionnels.test_restaurer_l_original`, `test_restaurer_un_fichier_modifie_depuis` ; historique dans `test_gui_write` |
| Erreur pendant l'écriture | `Fonctionnels.test_erreur_d_exiftool_pendant_l_ecriture`, `test_verification_du_temporaire_en_echec`, `test_echec_apres_le_remplacement_puis_restauration` |

### Tests d'intégrité (pour chaque variante de JPEG)

`Integrite.test_integrite_de_chaque_variante` : 1. SHA-256 de la sauvegarde ; 2. GPS relu par
ExifTool et par Pillow ; 3. métadonnées non ciblées identiques, orientation, MakerNotes octet pour
octet ; 4. pixels décodés, dimensions, mode, profil ICC et flux compressé identiques ; 5. lisibilité
(Pillow `verify`, ExifTool sans erreur) ; 6. restauration exacte (SHA-256).

### Tests de sécurité

| Demandé | Test |
|---|---|
| Traversée de chemin | `Securite.test_traversee_de_chemin` |
| Lien symbolique | `Securite.test_liens_symboliques` (et `test_lien_physique`) |
| Fichier remplacé entre lecture et écriture | `Securite.test_fichier_remplace_entre_inspection_et_ecriture`, `test_contenu_change_sans_changer_taille_ni_date` |
| Modification externe concurrente | `Securite.test_modification_concurrente_pendant_l_ecriture` |
| Permission insuffisante | `Fonctionnels.test_fichier_et_dossier_en_lecture_seule`, `DisquePlein.test_disque_monte_en_lecture_seule` |
| Sauvegarde impossible | `Securite.test_sauvegarde_impossible_ou_refusee` |
| Disque plein | `DisquePlein.test_place_insuffisante_avant_la_copie`, `test_disque_plein_pendant_la_copie` |
| Interruption brutale | `InterruptionBrutale.*` (après la sauvegarde, temporaire écrit, après le remplacement, fichier altéré, programme vivant) |
| Tentative de désactivation de la sauvegarde | `Securite.test_sauvegarde_ne_peut_pas_etre_contournee` |
| Tentative de modification sans confirmation | `Fonctionnels.test_refuser_sans_confirmation`, `Securite.test_refus_journalises` |

### Géolocalisation par un parcours GPX

`tests/test_gpxsync.py` (heures, segments, changements d'heure, conseil de décalage, fichiers
piégés, `--gpx` sans aucun fichier créé), `tests/test_gui_gpx.py` (fenêtre, lecture seule),
`tests/test_gui_gpx_ecriture.py` (validation, écriture, origine au manifeste, arrêt, restauration).
