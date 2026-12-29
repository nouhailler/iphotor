# Audit pour l'écriture des coordonnées GPS (V5)

> [!NOTE]
> Phase 0, **29/12/2026**, sur la 4.1.5 (commit `75a4b38`), **sans modification du code**. Ce
> document examine l'existant ([`EXISTING_READ_ONLY_ARCHITECTURE.md`](EXISTING_READ_ONLY_ARCHITECTURE.md))
> à la lumière du cahier des charges et des **décisions de l'auteur du 29/12** (CONTEXT § 8.12) :
> - **JPEG du mode dossier seulement** ;
> - **bibliothèques iPhoto / Photos jamais touchées** ;
> - **recherche d'adresse en ligne** ;
> - **tests à la fin**, avec des `.deb` d'essai en cours de route ;
> - **sauvegardes sur le disque du dossier**, dans un espace dédié ;
> - **pas de Windows ni de macOS** pour l'instant ;
> - **version V5**.

## 1. Fonctionnalités existantes

### 1.1 Existantes et vérifiées

Vérifiées par la suite complète du 28/12/2026 sur la 4.1.5, aucun échec (CONTEXT § 8.11).

| Fonction | Preuve |
|---|---|
| Lecture seule des sources pendant l'analyse, l'indexation, les vignettes, les exports | `snapshot()` / `diff()` des suites unitaires et d'interface : sources inchangées octet pour octet |
| Garde-fou `storage.assert_outside` / `export.check_destination` | `test_lib`, `test_v4`, `test_parcours` (`test_refus_dans_une_source`), `test_video` |
| Lecture EXIF et GPS par Pillow (JPEG générés) | `test_v4`, `test_core` |
| Index des métadonnées incrémental (`taille:mtime`) | `test_lib`, `test_v4` |
| Mode dossier : analyse, cache, instantanés | `test_gui_v2`, `test_gui_21`, `regression_gui` |
| Carte, mini-carte EXIF, tuiles en cache | `test_gui_v4`, `test_video` (`test_mini_carte_d_un_point`) |
| Appel d'un outil externe sans shell, avec délai | `test_video` (ffmpeg) |

### 1.2 Existantes mais non vérifiées

| Fonction | Pourquoi |
|---|---|
| Repli de lecture par `exiftool` (`_read_exif_tool`) | aucun test ; ExifTool absent de la CI et, jusqu'au 28/12, de la machine de l'auteur |
| Lecture sur des bibliothèques Apple réelles de chaque génération | testé sur des bases synthétiques seulement (CONTEXT § 9) |
| Comportement sur disques HFS+, exFAT, NTFS montés sous Linux | jamais essayé de façon systématique |
| Liens symboliques et liens physiques dans les dossiers explorés | aucun test |

## 2. Essai de faisabilité d'ExifTool (29/12, hors dépôt)

Essai fait dans le dossier temporaire de la session, sur un JPEG **généré** (640 × 420, EXIF
`Make`, `Model`, `Orientation=6`, `DateTimeOriginal`), avec ExifTool **13.25** :

```bash
exiftool -q -n -o gps.jpg -GPSLatitude=45.8992 -GPSLatitudeRef=N \
         -GPSLongitude=-6.1294 -GPSLongitudeRef=W source.jpg
```

| Vérification | Résultat |
|---|---|
| Code de retour | 0 |
| Source inchangée (`sha256sum -c`) | ✅ « Réussi » |
| Coordonnées relues par ExifTool | 45,8992 N ; 6,1294 W |
| Coordonnées relues **indépendamment par Pillow** (IFD `0x8825`) | `N (45, 53, 57.12)`, `W (6, 7, 45.84)` |
| `Make`, `Model`, `Orientation`, `DateTimeOriginal` | conservés |
| Pixels décodés (Pillow) | **identiques** |
| Flux compressé (à partir du marqueur `FFDA`) | **identique** octet pour octet |
| `-o` vers un fichier qui existe déjà | **refusé** (code 1, « already exists ») |
| **Champ ajouté sans être demandé** | **`GPSVersionID = 2.3.0.0`**, créé avec le bloc GPS |

Conséquences :
- `-o <temporaire>` permet d'écrire **sans jamais ouvrir l'original en écriture**, puis de
  vérifier avant de remplacer.
- La précision est de 0,01″ (environ 0,3 m).
- `GPSVersionID` est exigé par la norme EXIF dès qu'un bloc GPS existe. C'est une « nécessité
  technique » au sens du § 5.3 du cahier, à documenter et à faire accepter par l'auteur.

L'essai couvre un seul fichier simple. Il ne vaut pas validation : il n'y avait pas de MakerNotes,
pas de profil ICC réel, pas de fichier d'appareil.

## 3. Composants

### 3.1 Réutilisables tels quels

- `osutil.canonical`, `osutil.is_inside`, `storage.assert_outside` : appartenance à une racine,
  après résolution des liens.
- `library_kind()` : repérer une bibliothèque Apple.
- Lecture GPS : `metadata.extract()`, `read_exif()`, `_gps_degrees()`. Elle sert de **second
  lecteur indépendant** d'ExifTool pour la vérification.
- Modèle d'appel externe : `_read_exif_tool()` et `video._ffmpeg_cmd()` (liste d'arguments, `--`,
  délai, pas de shell).
- Modèle d'accès réseau confirmé : `wikipedia.py` (nom confirmé, délai, taille limitée, User-Agent,
  cache) et `tiles.py`.
- `tests/helpers.py` : `write_jpeg`, `snapshot`, `diff`. `tests/fixtures.py` : `exif_for(gps=)`.
- Design system : `_Dialog`, `StudioWindow`, `TaskDialog`, `Tooltip`, `px()`, `COLORS`.
- Mini-carte `cartefixe.point_map` ; tuiles `tiles.py`.

### 3.2 À adapter

| Composant | Adaptation |
|---|---|
| `ExifDialog` | bouton « Localisation GPS… », actif seulement si le service déclare le fichier modifiable |
| `GeoWindow` / `cartefixe` | carte avec **marqueur déplaçable** : le rendu des tuiles existe, mais pas de marqueur glissable réutilisable hors de `GeoWindow` |
| `MetadataIndex` (`metadata.py`) | après écriture, **mise à jour explicite** de l'entrée de la photo et de son `photo_place` (voir risque R7) |
| Instantanés, vignettes, index visuel | se recalculent seuls si taille ou date changent ; à vérifier après écriture |
| CONTEXT § 2, point 1 | réécrire la règle de lecture seule pour le seul mode WRITE (décision de l'auteur) |
| `deps.py`, `build-deb.sh` | ExifTool devient la dépendance du mode WRITE : WRITE désactivé proprement s'il manque |

### 3.3 À créer

- **Paquet `iphotorlib/ecriture/`**, le Write Service, **seul code autorisé à écrire dans un original** :
  - autorisation et contrôle des chemins ;
  - ExifTool ;
  - sauvegardes ;
  - GPS : conversion et validation ;
  - géocodage en ligne ;
  - journal.
- **Journal des opérations** : manifestes JSON à côté des sauvegardes, et un index central dans
  `~/.local/share/iphotor/`, pour l'historique et la reprise des opérations interrompues.
- **Dialogue « Localisation GPS »**, dans `iphotor.py`, qui ne fait qu'appeler le service.
- **Tests** à la fin (décision de l'auteur) : sécurité, intégrité, restauration, non-régression.

## 4. Constats importants pour la sécurité

| # | Constat | Conséquence |
|---|---|---|
| C1 | `open_folder()` accepte un dossier **situé dans une bibliothèque Apple** (par exemple `iPhoto Library/Masters`, `….photoslibrary/originals`) | le service doit remonter **tous les parents** du fichier et refuser dès qu'un parent est une bibliothèque (`library_kind`, `AlbumData.xml`, `database/`, `.photoslibrary`, `iPhoto Library`) |
| C2 | Dans les albums virtuels, **`Photo.source = "folder"` pour tous les éléments**, y compris ceux d'une bibliothèque | `source == "folder"` **ne suffit pas** : n'autoriser que le **mode dossier** (`MODE_FOLDER`) et un fichier sous `FolderLibrary.root` |
| C3 | `FolderScanner` **suit les liens symboliques vers des fichiers** | refuser tout fichier dont le chemin ou un composant est un lien (`os.path.islink`, `realpath ≠ abspath`) |
| C4 | Les entrées cachées (« . ») sont ignorées par l'analyse | une sauvegarde et un fichier temporaire **cachés** ne seront jamais indexés comme photos |
| C5 | La signature des caches est `taille:mtime` à la seconde | une modification de GPS peut garder la même taille, et **l'auteur a décidé de conserver la date** (29/12) : sans mise à jour explicite, l'index garderait l'ancienne position. La mise à jour de la photo modifiée est donc obligatoire |
| C6 | L'identité d'une photo de dossier est son chemin, sans empreinte | le service prend sa propre empreinte : périphérique, inode, taille, `mtime_ns`, SHA-256 |
| C7 | Rien n'écrit aujourd'hui dans une source ; tous les garde-fous servent à **refuser** | le service ne doit pas « percer » ces garde-fous : il garde son propre contrôle, et les garde-fous actuels restent tels quels pour tout le reste |
| C8 | `iphotor` ne lit l'EXIF par ExifTool qu'en repli | la vérification après écriture se fait avec **deux lecteurs** : ExifTool et Pillow |

## 5. Risques techniques

| # | Risque | Mesure proposée |
|---|---|---|
| R1 | Écrire dans une bibliothèque Apple par le mode dossier | constat C1 : refus par remontée des parents, et test dédié |
| R2 | Lien symbolique ou chemin détourné (`../`) | `realpath`, appartenance à la racine ouverte, refus des liens |
| R3 | **Lien physique** (`st_nlink > 1`) : remplacer le fichier casserait le lien ou modifierait l'autre nom | **refus** en V5 |
| R4 | Fichier modifié par un autre programme entre la lecture et l'écriture | empreinte prise à l'inspection, recontrôlée juste avant le remplacement ; refus si elle a changé |
| R5 | Sauvegarde impossible : disque plein, racine du disque non inscriptible, disque en lecture seule | aucune écriture sans sauvegarde vérifiée ; message clair |
| R6 | Interruption (coupure, disque débranché) pendant le remplacement | temporaire dans le même dossier puis `os.replace` (atomique sur un même système de fichiers POSIX, **pas garanti** sur tous les systèmes montés : exFAT, NTFS-3G, réseau) ; statut `RECOVERY_REQUIRED` détecté au démarrage |
| R7 | Caches périmés après écriture (constat C5) | mise à jour de `photo_meta` et `photo_place` pour cette clé, rafraîchissement de la fiche et de la carte |
| R8 | Propriétaire, droits, attributs étendus perdus au remplacement | copie des droits (`copymode`) ; **refus si le fichier n'appartient pas à l'utilisateur** (le remplacement changerait le propriétaire) ; attributs étendus : à vérifier |
| R9 | ExifTool réécrit plus que demandé (`GPSVersionID`, ordre des blocs, MakerNotes) | liste blanche des champs modifiés, comparaison avant / après de **tous** les autres champs (`exiftool -j -G1 -a`), pixels et flux compressé comparés |
| R10 | Recherche d'adresse : envoi de données à un service tiers | seule l'adresse saisie est envoyée, sur confirmation ; ni photo ni position ; politique d'usage du service (débit, User-Agent, attribution) à respecter |
| R11 | Place disque : une copie complète par modification | **toutes gardées** (décision du 29/12) ; nettoyage à la main seulement, sur confirmation ; place libre vérifiée avant la copie |
| R12 | Disque des sauvegardes débranché | historique conservé, restauration indisponible tant que le disque manque, et affichée comme telle |
| R13 | Grand fichier (JPEG de plus de 50 Mo) | délai ExifTool adapté ; SHA-256 en flux |

## 6. Incompatibilités avec l'existant

| Sujet | Existant | Cahier des charges | Résolution |
|---|---|---|---|
| Règle fondatrice | « Lecture seule absolue », « ne jamais modifier un original … coordonnée » | écriture dans l'original | **décision de l'auteur du 29/12** : levée pour le seul mode WRITE |
| Réseau | « pas de dépendance Internet supplémentaire » | recherche d'adresse | **décision de l'auteur du 29/12** : vraie adresse en ligne acceptée |
| Tests | tests à la fin | tests réels à chaque phase | **décision de l'auteur** : à la fin, avec `.deb` d'essai |
| « Côté serveur » | pas de serveur | contrôles côté serveur | contrôles refaits dans le service (`iphotorlib/ecriture/`), jamais confiés à l'interface |
| Formats | lecture de JPEG, TIFF, HEIC, RAW | écriture JPEG d'abord | **JPEG seul** en V5 ; tout autre format refusé, même avec la bonne extension |
| Emplacement des sauvegardes | données hors des sources | « distinct des répertoires indexés » | **décisions de l'auteur** : sur le disque du dossier, **dossier choisi une fois** par disque, refusé s'il est dans le dossier ouvert ou dans une bibliothèque ; les photos d'un dossier de sauvegarde ne sont jamais modifiables |
| Noms des opérations | snake_case | camelCase | snake_case, correspondance documentée |
| Plateformes | Windows prévu par `osutil` | — | Linux seul en V5 (décision de l'auteur) ; le service refuse d'écrire ailleurs |
