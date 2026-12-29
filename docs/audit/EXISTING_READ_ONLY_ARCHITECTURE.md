# iphotor — architecture actuelle en lecture seule

> [!NOTE]
> Phase 0 du chantier V5 « READ ONLY / WRITE et GPS Geotagging » (cahier des charges :
> [`reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md`](../../reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md)).
> Audit du **29/12/2026** sur la **4.1.5** (`main`, commit `75a4b38`), **sans aucune modification du
> code**. Ce document décrit l'existant ; l'analyse pour l'écriture est dans
> [`WRITE_ARCHITECTURE_AUDIT.md`](WRITE_ARCHITECTURE_AUDIT.md), le plan dans
> [`WRITE_IMPLEMENTATION_PLAN.md`](WRITE_IMPLEMENTATION_PLAN.md).
>
> Les numéros de ligne renvoient à `iphotor.py` à ce commit ; ils bougeront.

## 1. Vue d'ensemble

| Élément | Constat |
|---|---|
| Langage | Python 3 (≥ 3.10 d'après le paquet), un seul processus, aucun serveur |
| Interface | Tkinter / ttk, design system maison (`iphotorlib/design.py`, `StudioWindow`, `_Dialog`, `Theme`) |
| Programme | `iphotor.py` (**22 349 lignes**, 69 classes : modèle, analyse, interface) |
| Logique sans Tk | paquet `iphotorlib/` (**37 modules**, ≈ 9 700 lignes), testable seul |
| Distribution | paquet Debian `iphotor_X.Y.Z_all.deb` (`packaging/build-deb.sh`) ; exécutable Windows PyInstaller fabriqué par la CI mais jamais joint à une release |
| Plateformes visées | Debian 13 (principale) ; Windows et macOS prévus par `osutil`, non déployés |

### Modes de consultation

| Constante | Mode | Source des photos |
|---|---|---|
| `MODE_LIBRARY` | bibliothèque iPhoto (`AlbumData.xml`), Photos 1 à 4 (`photos.db`, `Library.apdb`), Photos 5 à 10 (`database/Photos.sqlite`) | `LibraryManager`, `XMLParser`, `PhotosDBParser`, `iphotorlib/photos5.py` |
| `MODE_FOLDER` | dossier indépendant (« Explorer un dossier ») | `FolderScanner`, `FolderBrowser`, `FolderLibrary` |
| `MODE_COLLECTIONS` | albums virtuels (références vers plusieurs sources) | `CollectionBrowser`, `CollectionLibrary` |
| — | historiques (toutes les bibliothèques, dossiers) | `HistoryLibrary`, `FolderHistoryLibrary` |

## 2. Dépendances

| Dépendance | Statut | Rôle |
|---|---|---|
| `python3-tk`, `python3-pil`, `python3-pil.imagetk` | **obligatoires** (`Depends`) | interface, lecture des images, EXIF, miniatures |
| `xdg-utils`, GdkPixbuf + `heif-gdk-pixbuf`, `fonts-inter` | `Recommends` | ouverture externe, HEIC, police |
| **`libimage-exiftool-perl`** | `Suggests` | **repli de lecture EXIF** (HEIC, formats rares) ; **13.25 installé chez l'auteur le 28/12** |
| `ffmpeg`, `libreoffice-writer`, `python3-pillow-heif`, `python3-numpy`, `python3-onnxruntime`, `wl-clipboard`, `xclip` | `Suggests` | vidéo, PDF, HEIC, recherche visuelle, presse-papiers |

Diagnostic à l'exécution : `iphotorlib/deps.py` (*Aide › Diagnostic*), qui repère déjà `exiftool`.

## 3. Moteur de lecture seule

### 3.1 Règle

CONTEXT.md, § 2, point 1 : « Lecture seule absolue sur la bibliothèque » et sur les dossiers
explorés. Elle repose sur le code, car les disques HFS+ sont souvent montés en écriture.

### 3.2 Garde-fous existants (vérifiés dans le code)

| Garde-fou | Où | Comportement |
|---|---|---|
| `osutil.canonical()` / `osutil.is_inside()` | `iphotorlib/osutil.py` | `realpath` (liens résolus), `normcase` ; « C:\\Lib2 » n'est pas dans « C:\\Lib » ; en cas de doute, répond « non » |
| `storage.assert_outside(path, protected)` | `iphotorlib/storage.py` | `PermissionError` si la cible est dans une source protégée ; implémentation unique, réutilisée partout |
| `LibraryManager.assert_outside()` | `iphotor.py` l. 454 | refuse toute écriture dans la bibliothèque |
| `FolderLibrary.assert_outside()` | l. 2315 | refuse toute écriture dans le dossier consulté |
| `CollectionLibrary` / `HistoryLibrary.assert_outside()` | l. 2366, 2391 | sources protégées et dossiers des éléments |
| `MainWindow._protected_roots()` | l. 18377 | racines de la bibliothèque ouverte, des bibliothèques des autres modes et du dossier ouvert |
| `export.check_destination(path, protected)` | `iphotorlib/export.py` | garde-fou + dossier existant + `os.access(W_OK)` ; utilisé par exports, parcours, vidéo |
| `storage.source_ro_uri()` / `open_source_db()` | `iphotorlib/storage.py` | SQLite Apple ouverte en `mode=ro&immutable=1`, ou copiée dans le cache (`SourceDBCopy`) |
| `MainWindow._ro_reason()` | l. 19541 | état affiché « lecture seule » (statvfs `ST_RDONLY`, `os.access`) |
| Visionneuse `rotate()` | l. 5034 | tourne l'**affichage** seulement ; message « le fichier n'est pas modifié » |

### 3.3 Écritures existantes : jamais dans les sources

Toutes les écritures actuelles vont dans le cache, les données de l'utilisateur ou une destination
choisie, avec fichier temporaire puis `os.replace` :
- index (`l. 1153`) ;
- métadonnées ;
- vignettes ;
- instantanés (`folders.py`) ;
- tuiles (`tiles.py`) ;
- GeoNames (`lieux.py`) ;
- nuages ;
- modèle visuel ;
- Wikipédia ;
- exports (`export.py`) ;
- parcours GPX (`parcours.py`, `mkstemp` + `os.replace`) ;
- vidéo (`video.py`, fichier `.partiel` renommé).

`CopyTask` lit les sources et refuse toute destination située dans une source, sans jamais remplacer
un fichier existant.

## 4. Accès aux fichiers et aux bibliothèques

- **Mode dossier** : `FolderScanner.run()` (l. 2160) n'utilise que `os.scandir()` et `stat()`.
  - Il **ignore les entrées cachées** (nom en « . », dont les `._xxx` macOS).
  - Il ignore les **liens symboliques vers des dossiers** (`is_dir(follow_symlinks=False)`).
  - En revanche, il **suit les liens symboliques vers des fichiers** (`e.is_file()`).
  - Extensions retenues : `FOLDER_IMAGE_EXTS` (l. 2071), qui comprend JPEG, PNG, GIF, BMP, TIFF, HEIC, RAW…
- **Mode bibliothèque** : chemins macOS convertis (`to_linux`). L'original ou la version affichée
  sont trouvés par `resolve_photo_file()` (l. 3115). Les originaux sont **à l'intérieur** du paquet
  de la bibliothèque (`Masters/`, `originals/`…).
- **Type de bibliothèque** : `library_kind(path)` (l. 1391) reconnaît `AlbumData.xml`,
  `database/Photos.sqlite`, `photos.db` / `Library.apdb` et les noms en `.photoslibrary`.
  `find_libraries()` les cherche sur les disques.
- **Ouverture d'un dossier** : `open_folder()` (l. 16312) vérifie l'existence et le droit de lecture,
  mais **ne vérifie pas** que le dossier n'est pas situé dans une bibliothèque Apple (constat
  important pour l'écriture, voir l'audit).

## 5. Identité des photos

| Contexte | Identité | Remarque |
|---|---|---|
| Bibliothèque | `Photo.id` (entier de l'index), `guid` ; clé de métadonnées « GUID » ou « id:N » | |
| Dossier | **le chemin absolu** (`Photo.image_path`), avec `size` et `mod_date` | aucune empreinte de contenu |
| Album virtuel | `Photo.ref = (portée, clé)` de la photo d'origine | **`source = "folder"` pour tous les éléments, y compris ceux qui viennent d'une bibliothèque** (`CollectionBrowser.load_items`) |

## 6. Extraction EXIF et GPS

- `read_exif(path)` (l. 2863) : Pillow (`getexif`, IFD Exif `0x8769`, GPS `0x8825`), conversion
  degrés-minutes-secondes par `_gps_degrees()` (l. 2842). Repli **`_read_exif_tool()`** (l. 2998) :
  `subprocess.run([exiftool, "-json", "-G1", "-s", "--", path], timeout=30)`, arguments séparés,
  sans shell.
- `metadata.extract(path)` (`iphotorlib/metadata.py`) : dimensions, appareil, objectif, date,
  **`gps_lat`, `gps_lon`, `gps_alt`**, orientation, empreintes ; signature **`taille:mtime`** (secondes).
- Fenêtre EXIF : `MainWindow.show_exif()` (l. 18354) → `ExifDialog` (l. 5801), avec la mini-carte
  du point (`ExifDialog._inset`, `cartefixe.point_map`, 4.1.1).
- Carte : `GeoWindow` (tuiles OSM en cache, itinéraire, `map_around`), points tirés de
  `photo_meta.gps_lat/gps_lon`.

## 7. Caches et bases

| Fichier | Contenu | Clé / signature |
|---|---|---|
| `~/.cache/photoexplorer_iphoto/bibliotheques/<nom>-<empreinte>/index.sqlite3` | index d'une bibliothèque | taille / date d'`AlbumData.xml` ou de la base |
| `…/metadata.sqlite3` (bibliothèque) et `…/dossiers/metadata.sqlite3` | `photo_meta` (EXIF, **GPS**, empreintes `sha256`, `phash`), `photo_place` (lieu GeoNames par clé), `apple_terms` | `sig = "taille:mtime"` ; `EXTRACT_VERSION = 3`, `SCHEMA_VERSION = 3` |
| `…/dossiers/thumbs/` | vignettes des dossiers | `sha1(chemin|taille|mtime)` |
| `…/dossiers/instantanes/<sha1 du chemin>.json` | liste des images d'un dossier (changements, historique) | taille, date |
| `…/visuel.sqlite3` | vecteurs de la recherche visuelle | taille et date du fichier |
| `…/lieux/lieux.sqlite3`, `…/tuiles/`, `…/wikipedia/wikipedia.json` | GeoNames, tuiles OSM, textes Wikipédia | — |
| `~/.local/share/iphotor/` | `annotations.sqlite3` (favoris, tags), `collections.sqlite3`, `projets.sqlite3` (carnets, catalogues), `nuages.sqlite3`, modèles | données de l'utilisateur |
| `~/.config/iphotor/config.json` | préférences (`Settings`) | — |

## 8. Accès réseau existants

Tous sont dans `iphotorlib/` (`urllib`), ont un délai et une taille de réponse limitée, et passent
par une action de l'utilisateur ou un réglage désactivable :
- `tiles.py` : `tile.openstreetmap.org`, deux connexions, cache ;
- `lieux.py` : `download.geonames.org`, sur confirmation ;
- `visuel.py` : `huggingface.co`, SHA-256 vérifiée ;
- `wikipedia.py` : `fr.wikipedia.org`, nom confirmé, réponse ≤ 1 Mo, délai de 20 s, cache relu.

Ce dernier est **le modèle à suivre pour une recherche d'adresse**.

## 9. Tests et validation

- `tests/run_tests.sh` :
  - compilation ;
  - 11 suites unitaires (`test_lib`, `test_core`, `test_osutil`, `test_design`, `test_v4`,
    `test_carnets`, `test_catalogues`, `test_visuel`, `test_video`, `test_parcours`,
    `test_photos_versions`) ;
  - 7 suites d'interface sous X (`regression_gui`, `test_gui_v2`, `test_gui_21`, `test_accueil`,
    `test_gui_v4`, `test_gui_video`, `fermeture_gui`) ;
  - vérification de cohérence d'un index de démonstration.

  Le script renvoie toujours 0 (anomalie A37) : il faut lire chaque ligne.
- `tests/helpers.py` :
  - `write_jpeg()` génère des JPEG avec EXIF ;
  - `snapshot()` / `diff()` prennent l'**empreinte SHA-256 de toutes les sources** avant et après :
    c'est la preuve de lecture seule utilisée par les suites.
- `tests/fixtures.py` : bibliothèques synthétiques (iPhoto, Photos 1 à 10), photos avec GPS
  (`exif_for(..., gps=)`, `GPS_SPOTS`). Aucune photo réelle.
- `tests/gui_harness.py` : environnement isolé (`XDG_*` dans un dossier temporaire) ; depuis le
  28/12, ouvertures externes neutralisées (`OPENED`).
- CI Windows (`.github/workflows/windows.yml`) : suites unitaires, fabrication et essai de l'exe.
- **Dernière exécution complète** : 28/12/2026 sur la 4.1.5, tout réussi (CONTEXT § 8.11).

## 10. Installation et distribution

`packaging/build-deb.sh` :
- installe `/usr/bin/iphotor` et `/usr/share/iphotor/iphotorlib/` ;
- installe la documentation dans `/usr/share/doc/iphotor/` ;
- installe l'icône et l'entrée de bureau ;
- prend la version dans `APP_VERSION`, ou dans `IPHOTOR_DEB_VERSION` pour les paquets d'essai.

Aucun service ni démon. Releases GitHub avec le `.deb` seul.
