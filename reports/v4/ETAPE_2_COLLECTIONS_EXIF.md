# V4 — Étape 2 : collections intelligentes et explorateur EXIF

Date : 24/12/2026. Base : `f74bfa6` (étape 1). Rien n'est commité.

## 1. Collections intelligentes enrichies (chantier A)

### Moteur (`iphotorlib/search.py`)
- **Groupes imbriqués** : un élément de `rules` peut être lui-même un groupe `{"match", "rules"}`.
  - Exemple : « (Canon OU Nikon) ET ISO > 1600 ».
  - Profondeur limitée à 3 niveaux (`MAX_DEPTH`). Au-delà, un message d'erreur s'affiche ; rien n'est tronqué en silence.
  - Un groupe vide est neutre : il est ignoré.
- **Compatibilité** : l'ancien format (liste plate) se lit et s'exécute tel quel. Aucune migration de `collections.sqlite3` n'est nécessaire, car les critères sont du JSON.
- **Nouveaux champs** :
  - Lieux : **pays**, **région**, **ville**, **latitude** et **longitude** (une zone GPS s'écrit avec « entre ») ;
  - Photo : **fabricant de l'objectif**, **flash déclenché**, **programme d'exposition**.
  - « Flash : non » ne retient que les photos où le flash est connu et non déclenché : un flash inconnu n'est jamais compté comme « non ».
  - Les champs déjà présents couvrent le format (extension, type, RAW), l'album d'origine (bibliothèque) et le sous-dossier (dossier).
- **Résumé lisible** : `describe` met les groupes entre parenthèses.
- **Outils** : `iter_rules` et `uses_fields`.

### Lieux nommés (`photo_place`)
- Une table de cache `photo_place(key, lat, lon, ville, région, pays)` est ajoutée dans `metadata.sqlite3`.
- Elle est remplie localement par `MetadataIndex.fill_places`, à l'aide du Gazetteer GeoNames déjà utilisé par la carte. Aucune requête réseau n'est faite.
- Le calcul est incrémental : il ne reprend que les photos nouvelles ou dont les coordonnées ont changé, et retire les entrées devenues sans GPS.
- Pour Photos 5 et suivants, les coordonnées tenues par la bibliothèque (`photo_gps`) servent quand l'EXIF n'en a pas.
- Le remplissage n'a lieu que lorsqu'une recherche utilise Pays, Région ou Ville, dans le thread de la recherche.
- Si les noms de lieux ne sont pas installés, un avertissement l'explique ; aucun téléchargement n'est lancé automatiquement.

### Interface
- **Éditeur de groupes** :
  - *Ajouter un groupe* crée un bloc signalé par un trait d'accent, avec son propre choix ET / OU, ses critères, ses sous-groupes et un bouton pour le retirer.
  - Les anciens critères se chargent à plat, comme avant.
- **Compte en direct** : le nombre de photos correspondantes s'affiche à droite de la ligne « Afficher les photos qui… ».
  - Il est recalculé 0,7 s après la dernière saisie, en arrière-plan.
  - Les résultats périmés sont ignorés.
  - Un critère incomplet affiche son message (par exemple « Valeur manquante pour… »).
- La requête est désormais construite par `MainWindow.search_job`, qui sert à la recherche et au compte en direct.
- **Renommage visible** : *Albums intelligents* devient **Collections intelligentes**, dans le panneau, les menus, les fenêtres et le diagnostic.
  - Les données et les identifiants (`smart:N`) ne changent pas.
  - Les albums intelligents *Apple* importés gardent leur nom d'origine.
- **Duplication** : clic droit › *Dupliquer…* crée une copie sous un nouveau nom, puis ouvre l'éditeur. L'originale reste intacte.
  - `Collections.duplicate` copie aussi les références d'un album manuel, dans le même ordre, mais jamais les photos.

## 2. Métadonnées : schéma 3 et relecture progressive (`iphotorlib/metadata.py`)
- Nouvelles colonnes :
  - `flash` (bit 0 de la balise 0x9209) ;
  - `exposure_program` (0x8822, de 0 à 8) ;
  - `lens_make` (0xA433) ;
  - `xv`, qui indique la version de l'extraction.
- **Migration v2 → v3 sans perte** (`MIGRATE_2_3`, `migrate_file`).
  - Avant, un changement de version de schéma *effaçait* la base de cache, avec les empreintes de doublons et les termes Apple importés. Ce n'est plus le cas pour v2 → v3.
  - `attach_meta` migre aussi la base avant toute recherche.
- **Relecture progressive** : une entrée lue par une extraction plus ancienne (`xv` < 3) est relue à la prochaine analyse, même si le fichier n'a pas changé. Les empreintes sont conservées quand la signature du fichier est identique.
- La lecture des sources est inchangée : en-têtes seulement, avec Pillow, en lecture seule. `test_relecture_progressive` vérifie que la source est identique bit à bit après l'analyse.

## 3. Explorateur EXIF (chantier B)
- **Module sans Tk** `iphotorlib/exifexplorer.py` :
  - `coverage` ;
  - `explore` : répartition, part, première et dernière utilisation, effectifs par année ;
  - `evolution` : part par année des 6 valeurs principales ;
  - `matching` ;
  - `compare` : effectifs, période, réglages typiques de deux valeurs.
- **Données** : il réutilise les enregistrements et le cache des statistiques (`compute_stats`). Aucun fichier n'est relu et rien n'est recalculé si les statistiques sont déjà à jour. Les enregistrements portent désormais `flash`, `exposure_program` et `lens_make`.
- **Fenêtre `ExifExplorerWindow`** (modèle `StudioWindow`) :
  - en-tête : portée et *Analyser…* ;
  - à gauche, les 9 champs avec leur couverture en pourcentage ;
  - à droite, le tableau des valeurs (photos, part, première et dernière utilisation) et le graphique d'évolution par année (barres empilées à 100 %, légende) ;
  - *Voir les photos* (ou double-clic) envoie les photos dans la grille ;
  - *Comparer* fonctionne avec deux valeurs sélectionnées.
- **Accès** : *Outils › Explorateur EXIF*, ou le lanceur *Explorateur EXIF* dans la rubrique ANALYSE du panneau latéral.
- **Honnêteté des données** : aucune valeur n'est estimée. Le programme « non défini » (0) est compté comme inconnu. Le titre indique toujours « connu pour N des M photos analysées ».

## 4. Jeu de démonstration
Dans `tests/fixtures.py`, les EXIF générés portent maintenant un objectif, un fabricant d'objectif, un flash et un programme selon l'appareil. Une photo sur cinq garde des EXIF incomplets. Le jeu ne contient aucune photo réelle.

## 5. Tests (sans interface, lancés à cette étape)

| Suite | Résultat |
|---|---|
| `py_compile` (tout) | OK |
| `test_lib` | 25 tests, OK |
| `test_core` | cohérent ✔ |
| `test_design` | 8 tests, OK |
| `test_photos_versions` | cohérent ✔ |
| `test_osutil` | 13 tests, OK (1 ignoré, propre à Windows) |
| **`test_v4`** (nouveau) | **18 tests, OK** |

Les 18 tests de `test_v4.py` couvrent :

- la migration v2 → v3, qui conserve les empreintes et les termes Apple ;
- la migration avant `ATTACH` ;
- la relecture progressive sans écriture dans la source ;
- l'extraction du flash, du programme et du fabricant d'objectif ;
- les EXIF incomplets ;
- l'ancien format de critères ;
- un groupe OU dans un ET, avec son résumé ;
- le groupe vide ;
- « flash non », qui exclut le flash inconnu ;
- la profondeur maximale ;
- les lieux (pays, ville, coordonnées de la bibliothèque, aucun recalcul inutile) ;
- la zone GPS ;
- la couverture, la répartition, l'évolution, l'ordre naturel et la comparaison de l'explorateur ;
- la duplication des collections ;
- la chronologie et les tuiles de l'étape 1, dont le vidage qui ne touche qu'aux `.png`.

`test_v4` est ajouté à `run_tests.sh` et à la CI Windows.

`test_design` a d'abord échoué : il cherche les rôles de couleur cités dans le code, et une variable locale de la nouvelle fenêtre ressemblait à un rôle de couleur. J'ai corrigé le nom de la variable, pas le test.

## 6. Reste à faire
- **Suites d'interface et captures réelles** : à la fin, comme décidé. Points à regarder :
  - l'éditeur de groupes (ajout, retrait, rechargement d'une collection) ;
  - le compte en direct ;
  - la duplication ;
  - l'explorateur EXIF (sélection, double-clic, comparaison, graphique) en thèmes clair et sombre.
- **Limite connue** : le trait d'accent des groupes est un `tk.Frame` coloré à la création. Si l'on change de thème alors que la fenêtre est ouverte, il garde l'ancienne couleur jusqu'à sa réouverture.
- **Analyse à relancer une fois** : sur une photothèque déjà analysée, les nouveaux champs (flash, programme, fabricant d'objectif) n'apparaissent qu'après une nouvelle analyse. Elle relit une fois les photos concernées.
