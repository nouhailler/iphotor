# Audit initial — iphotor 3.0.0, avant la V4

Audit fait le 24/12/2026 sur le dépôt `nouhailler/iphotor`, branche `main`, commit `cd26287`
(étiquette `v3.0.0`). Aucun fichier du programme n'a été modifié pour cet audit.

Sources lues : `README.md`, `CONTEXT.md`, `CHANGELOG.md`, les rapports `reports/v3/`, les modules
`iphotorlib/`, la structure d'`iphotor.py` (analyse syntaxique), les schémas SQLite, `packaging/`,
`.github/workflows/windows.yml`, les résultats des dernières exécutions de la CI Windows.

## 1. Vue d'ensemble

| Élément | État |
|---|---|
| Langage, interface | Python 3.10+, Tkinter / ttk, Pillow ; aucune autre dépendance obligatoire |
| Taille | `iphotor.py` : 18 060 lignes ; `iphotorlib/` : 20 modules, 4 547 lignes |
| Historique | 43 commits ; versions 1.0 à 2.17 puis 3.0.0 (V3 « Photo Library Studio ») |
| Distribution | paquet Debian (`packaging/build-deb.sh`) publié ; **archive Windows jamais produite** depuis la 2.5.0 |
| Licence | **aucune** : le paquet Debian déclare `License: none`, le README dit « aucune licence n'est encore précisée par l'auteur », GitHub n'en détecte aucune |
| Tests | 9 suites (`tests/run_tests.sh`) + mesures (`tests/perf.py`, `perf_gui.py`) |

## 2. Architecture actuelle

### 2.1 Répartition du code

`iphotor.py` concentre toute l'interface et une partie de la logique. Plus grandes définitions :

| Définition | Lignes | Rôle |
|---|---|---|
| `MainWindow` | 6 973 | fenêtre principale, navigation, grille, menus, commandes |
| `GeoWindow` | 1 775 | carte, tuiles, groupes, itinéraire par jour, lecture, lieux |
| `PhotoViewer` | 872 | visionneuse |
| `HomePage` | 786 | accueil en tableau de bord |
| `StatsWindow` | 721 | statistiques en cartes, filtrage croisé |
| `Theme` | 359 | styles ttk, éléments arrondis dessinés par Pillow |
| `PhotosDBParser` | 289 | Photos 1 à 4 |
| `AdvancedSearchDialog` | 288 | recherche avancée, création d'albums intelligents |
| `CacheManager` | 262 | index SQLite par bibliothèque, vignettes |
| `CompareWindow` | 240 | comparaison de deux photos |
| `SettingsWindow` | 181 | fenêtre Réglages (V3) |
| `DuplicatesWindow` | 155 | doublons |

`iphotorlib/` ne contient **aucun code Tkinter** (règle respectée depuis la 2.0) : c'est la partie
testable sans affichage.

| Module | Rôle | Réutilisable pour la V4 |
|---|---|---|
| `search.py` | critères JSON (`match` all/any + règles) compilés en SQL sur l'index local ; 34 champs ; opérateurs par type | **moteur des collections intelligentes** (A) |
| `collections.py` | albums virtuels, albums intelligents (`kind='smart'`, critères JSON), recherches enregistrées ; base utilisateur versionnée avec sauvegarde avant migration | **stockage des collections** (A) |
| `metadata.py` | index EXIF incrémental (signature taille + date), reprenable, annulable : appareil, objectif, focale, ouverture, pose, ISO, dimensions, GPS, date | **source de l'explorateur EXIF** (B) |
| `stats.py` | facettes, comptes, filtrage croisé, graphiques en données (sans Tk) | **explorateur EXIF** (B) |
| `timeline.py` | périodes année / mois / jour | chronologie, voyages (C) |
| `geo.py` | points, groupes, distance (haversine), projection | voyages (C) |
| `lieux.py` | GeoNames hors ligne : ville, région, pays d'une position | critères de lieu (A), voyages (C), catalogues (D) |
| `tiles.py` | tuiles OpenStreetMap 256 px, cache disque, 2 connexions | HiDPI de la carte (chantier 1) |
| `duplicates.py` | SHA-256, pHash, regroupement sans comparer toutes les paires | base de la recherche visuelle de niveau 1 (E) |
| `export.py` | CSV / JSON, galerie HTML statique, garde-fou de destination | base du générateur de documents (C, D) |
| `storage.py` | emplacements, `assert_outside`, ouverture en lecture seule des bases Apple, bases utilisateur versionnées | toutes les nouvelles bases |
| `design.py` | design system (palettes, typographie, espacements, contraste) | tous les nouveaux écrans |
| `accueil.py`, `nuages.py`, `applemeta.py`, `photos5.py`, `folders.py`, `osutil.py`, `deps.py` | accueil, nuages, mots-clés Apple, Photos 5 à 10, dossiers, portabilité, diagnostic | — |

### 2.2 Données

| Base | Emplacement | Nature | Contenu |
|---|---|---|---|
| `index.sqlite3` | cache de chaque bibliothèque | reconstructible | `photos`, `albums`, `album_photos`, `photo_gps`, `meta` ; index sur date, rouleau, album |
| `metadata.sqlite3` | cache de chaque bibliothèque ; un commun pour les dossiers | reconstructible | `photo_meta` (schéma v2 : EXIF, GPS, dimensions, SHA-256, pHash), `apple_terms`, `info` |
| `annotations.sqlite3` | données utilisateur | **personnelle** | `favorites`, `tags`, `notes` (portée + clé) |
| `collections.sqlite3` | données utilisateur | **personnelle** | `albums` (manuels et intelligents), `items`, `searches` ; migrations versionnées, sauvegarde avant migration |
| `lieux.sqlite3` | cache | téléchargée à la demande | villes GeoNames > 1 000 hab., régions, pays |
| `tuiles/z/x/y.png` | cache | téléchargées à l'affichage | fond OpenStreetMap |
| `settings.json` | configuration | préférences | |

Champs **absents** de l'index et demandés par la V4 : flash, mode / programme d'exposition, lieu
nommé (pays / région / ville) par photo, fabricant de l'objectif. Ils demandent une évolution du
schéma de `metadata.sqlite3` (base de cache : migration sans risque pour les données personnelles,
mais relecture des fichiers pour remplir les nouveaux champs).

### 2.3 Lecture seule

Garanties en place et vérifiées par les tests (empreintes SHA-256 avant / après dans
`regression_gui`, `test_gui_v2`, `test_gui_21`) :
- `LibraryManager.assert_outside`, `FolderLibrary.assert_outside`, `storage.assert_outside` sur
  toute écriture ;
- bases Apple ouvertes en `mode=ro` ou copiées (`storage.SourceDBCopy`) ;
- exports : `export.check_destination` refuse une destination à l'intérieur d'une source.

Toute nouvelle écriture de la V4 (voyages, catalogues, index visuel, documents) doit passer par ces
mêmes fonctions.

## 3. Résultats de tests disponibles

### 3.1 Linux (poste de l'auteur, 24/12/2026, code 3.0.0)

Tests sans interface : tous réussis (`test_lib` 25/25, `test_core` 6/6, `test_osutil` 13/13,
`test_design` 8/8, `test_photos_versions` 8/8, `--verifier` cohérent). Suites d'interface : arrêtées
à la demande de l'auteur avant la réparation des tests périmés (voir `reports/v3/RAPPORT_TESTS.md`).

### 3.2 Windows (CI GitHub Actions, exécution 51615478894, commit `cd26287`)

**Les suites d'interface réparées à l'étape 7 de la V3 y ont réellement tourné :**

| Suite | Résultat |
|---|---|
| `test_osutil` | 13/13 |
| `test_lib`, `test_core`, `test_photos_versions` | 25/25, 6/6, 8/8 |
| `regression_gui` | **49/49** (A12 confirmée réparée) |
| `test_gui_v2` | **65/67** — 2 échecs (ci-dessous) ; A13 réparée : la suite va jusqu'au bout |
| `test_gui_21` | **44/44** (A3, A4, A14 confirmées réparées) |
| `test_accueil` | **36/36** (dont les 5 vérifications du tableau de bord) |
| Fabrication de l'exécutable | **échec** (A5, ci-dessous) |

Deux échecs nouveaux à analyser (`test_gui_v2`, Windows) :
- **A23** « D3 visionneuse : message clair au lieu d'une erreur » : disque débranché, la visionneuse
  a une image (`viewer.pil` non vide). Probablement la vignette du cache affichée depuis la 2.7
  (photo introuvable : vignette + dernier emplacement) : test périmé ou régression, à trancher.
- **A24** « mots-clés Apple importés et cherchables » : 148 résultats au lieu de 10. Recherche lancée
  avant la fin de l'import, ou régression : à reproduire sous Linux.

**Défaut de la CI** : l'étape « Tests de l'interface » est marquée réussie alors que `test_gui_v2`
échoue (PowerShell ne retient que le code de retour de la dernière commande). Les échecs passent
donc inaperçus dans le résumé GitHub.

### 3.3 Fabrication Windows (A5)

Cause **confirmée** dans le journal : `packaging/build_windows.py`, `make_icon` charge `iphotor.py`
par `importlib` sans l'inscrire dans `sys.modules` avant `exec_module` ; `dataclasses` (Python 3.12)
lit `sys.modules[cls.__module__]` et échoue (`'NoneType' object has no attribute '__dict__'`).
Correctif d'une ligne connu ; il faudra ensuite vérifier l'exécutable lui-même (étape « Essai de
l'exécutable » de la CI, jamais atteinte jusqu'ici).

### 3.4 Performances mesurées (2.x, `tests/perf.py`, `docs/rapport-tests.md`)

| Photos | Indexation | Page | Recherche | Statistiques | Doublons |
|---|---|---|---|---|---|
| 10 000 | 0,94 s | 1 ms | 5 ms | 0,11 s | 0,27 s |
| 50 000 | 4,4 s | 3 ms | 24 ms | 0,56 s | 3,0 s |
| 100 000 | 8,9 s | 5 ms | 51 ms | 1,1 s | 10,1 s |

Non mesurés : ouverture d'une bibliothèque déjà indexée, temps de dessin de la grille V3 (A22),
mémoire de la carte avec beaucoup de points, chargement des historiques dans l'interface.

## 4. Anomalies connues à l'entrée de la V4

| N° | Anomalie | Source |
|---|---|---|
| A5 | Fabrication Windows en échec (`sys.modules`) | V2.5, cause confirmée |
| A6 | *Albums intelligents* recréé ouvert à chaque modification | V3 |
| A7 | Tuiles de carte 256 px à toutes les échelles (petites en HiDPI) | V3 |
| A8 | `TileStore.prune` jamais appelé (choix : garder le hors ligne) | V3 |
| A9 | Captures `docs/` et tutoriel antérieurs à la 2.6 | V3 |
| A10 | Fonctions 2.7 à 2.17 sans tests dédiés | V3 |
| A19 | `main thread is not in main loop` à la fermeture, intermittent, correctif non confirmé | V3 |
| A22 | Temps de dessin de la grille non mesuré | V3 |
| A23, A24 | Échecs `test_gui_v2` sous Windows (ci-dessus) | nouveau |
| A25 | CI Windows : échecs de tests non remontés | nouveau |
| — | Disposition des statistiques, doublons, recherche avancée, chronologie non retravaillée en V3 | V3 |

## 5. Constats pour la V4

1. **Les fondations des modules A et B existent** : moteur de critères compilés en SQL, albums
   intelligents stockés, index EXIF, statistiques à facettes avec filtrage croisé. Il faut les
   enrichir (groupes de conditions, nouveaux champs, nouvelle présentation), pas les remplacer.
2. **Les modules C et D n'existent pas** : seuls existent l'itinéraire par jour de la carte (calcul
   dans `GeoWindow._build_route`, mêlé à l'interface) et une galerie HTML simple. Il faut un modèle
   de projet persistant et un générateur de documents (HTML, PDF, ODT, DOCX).
3. **Le module E n'existe pas** ; `duplicates.py` (pHash, regroupement) en est un point de départ
   pour les images quasi identiques, pas pour la similarité de scène.
4. **`iphotor.py` est trop gros** pour y ajouter cinq modules : les nouvelles fenêtres doivent vivre
   dans des fichiers séparés (voir `ARCHITECTURE_CIBLE.md`).
5. **Licence** : le titulaire des droits n'est établi nulle part dans le dépôt (seul l'identifiant
   GitHub et Git « nouhailler » apparaît) ; il doit être confirmé par l'auteur avant d'écrire
   `LICENSE`.
6. **La CI Windows est un atout** : elle exécute réellement les suites d'interface ; il faut la
   rendre stricte (A25) et réparer la fabrication (A5) avant d'annoncer quoi que ce soit pour Windows.
