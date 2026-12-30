# Résultats des tests du mode WRITE (30/12/2026)

> Plan : [WRITE_TEST_PLAN](WRITE_TEST_PLAN.md). Rapport : [WRITE_IMPLEMENTATION_FINAL_REPORT](../reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md).

## 1. Environnement

- Debian 13, Python 3.13.5, Pillow 12.2.0, **ExifTool 13.25** (`libimage-exiftool-perl`) ;
- tests d'interface dans un écran virtuel (`Xephyr :96 -screen 1500x950`), sans tuiles de carte ;
- JPEG et GPX **générés** par les tests ; aucune photo de l'auteur.

## 2. Commandes et résultats

```bash
DISPLAY=:96 sh tests/run_tests.sh
```

Suite complète, lancée le 30/12/2026 (code de sortie 0), puis reprise des deux fichiers corrigés :

| Partie | Résultat |
|---|---|
| Compilation de tous les modules et tests | OK |
| Tests unitaires existants (`test_lib`, `test_core`, `test_osutil`, `test_design`, `test_v4`, `test_carnets`, `test_catalogues`, `test_visuel`, `test_video`, `test_parcours`) | 158 tests ; **1 échec** dans `test_design` (voir § 4), corrigé ; `test_design` relancé : 8 sur 8 |
| Bibliothèques Photos 5 à 10 | 8 tests, OK |
| **`tests/test_gpxsync.py`** | **51 / 51** |
| **`tests/test_write_gps.py`** | **45 tests, OK** (22 s) |
| Non-régression 1.x (`regression_gui`) | 49 / 49 |
| Parcours V2 | 67 / 67 |
| Améliorations 2.1 | 45 / 45 |
| Page d'accueil (2.5) | 36 / 36 (et 5 tests) |
| Espaces V4 | 42 / 42 |
| Export vidéo (4.1) | 19 / 19 |
| **`tests/test_gui_write.py`** | 46 / 46 dans la suite ; **50 / 50** relancé seul, avec les 4 contrôles de la recherche de villes ajoutés ensuite |
| **`tests/test_gui_gpx.py`** | **34 / 34** |
| **`tests/test_gui_gpx_ecriture.py`** | **28 / 28** |
| Fermetures (V4) | 12 / 12 |
| Cohérence de l'index (démo) | cohérent |

Lint (`ruff check`) : 28 avertissements sur `iphotor.py`, tous antérieurs ; nouveaux tests sans
avertissement.

## 3. `tests/test_write_gps.py` en détail

```bash
python3 -m unittest -v tests.test_write_gps
```

| Classe | Tests | Résultat |
|---|---|---|
| `Fonctionnels` | ajouter ; modifier ; annuler après la prévisualisation ; refuser sans confirmation ; 10 coordonnées invalides (écriture et prévisualisation) ; fichiers non autorisés ; 5 formes de bibliothèque Apple ; fichiers non sélectionnés inchangés ; fichier et dossier en lecture seule ; restaurer ; restaurer un fichier modifié depuis ; erreur d'ExifTool ; vérification du temporaire en échec ; échec après le remplacement puis restauration | OK |
| `Integrite` | 7 variantes × 6 contrôles du cahier ; contenu de la variante complète ; vignette déplacée mais identique | OK |
| `Securite` | traversée ; liens symboliques (fichier, dossier, interne) ; lien physique ; fichier remplacé ; contenu changé sans changer ni taille ni date ; modification concurrente ; sauvegarde impossible ou refusée (5 cas) ; sauvegarde non contournable ; sauvegardes jamais modifiables ; jeton inconnu ou expiré ; sauvegarde altérée ; sans ExifTool ; refus journalisés | OK |
| `InterruptionBrutale` | `SIGKILL` après la sauvegarde, avec le temporaire écrit, après le remplacement ; validation refusée d'un fichier altéré puis restauration ; programme vivant laissé | OK |
| `DisquePlein` | place insuffisante avant la copie ; disque plein pendant la copie ; disque en lecture seule | OK (tmpfs réel dans un espace de noms utilisateur) |
| `Formats` | TIFF, PNG, WebP, BMP, GIF, TIFF nommé `.jpg`, en-tête HEIC, DNG refusés ; extensions trompeuses refusées dès l'inspection ; 5 extensions JPEG acceptées ; JPEG tronqué jamais remplacé | OK |
| `Architecture` | seul `exiftool.py` écrit avec ExifTool ; aucun module de lecture n'importe l'écriture ; l'interface n'écrit que par le service | OK |

Chaque test vérifie aussi l'état des fichiers par SHA-256 : original intact après un refus ou un
échec, aucune sauvegarde créée quand rien ne doit l'être, aucun temporaire laissé.

## 4. Défauts trouvés par ces tests, et corrigés

| Défaut | Effet | Correction |
|---|---|---|
| Un JPEG nommé `.png`, `.jfif` ou sans extension était accepté par l'inspection | ExifTool refusait ensuite d'écrire (original intact), mais la fenêtre GPX l'annonçait « À enregistrer » | refus dès l'inspection, « Renommez-le en .jpg » (`autorisation.JPEG_EXTENSIONS`) |
| Modification de l'original pendant l'écriture | refusée, original de l'autre programme préservé, mais message « vérification en échec » | empreinte contrôlée avant la vérification du temporaire : « fichier modifié » |
| `test_design` : rôle de couleur `lat`, `lon`, `name` introuvable | depuis l'étape 4 (`5bc25a4`) : une ville s'appelait `c`, nom que le test réserve aux palettes | variable renommée `city` ; test inchangé |

Dans les tests eux-mêmes, deux comparaisons toujours vraies (`sha(x) == sha(x)`) ont été vues à la
relecture et corrigées avant le premier passage complet.

## 5. Non couvert

- MakerNotes d'un vrai appareil (les tests utilisent un bloc opaque) ; essais de l'auteur seulement.
- HEIC, DNG, RAW réels : aucun échantillon ; ces formats restent refusés.
- Carte avec ses vraies tuiles ; fenêtre de choix du dossier de sauvegarde au premier usage.
- Dossiers synchronisés, disques réseau, systèmes de fichiers FAT / exFAT.
