# État initial — iphotor avant la V3 « Photo Library Studio »

Relevé du 24 décembre 2026, avant toute modification du code. Toutes les valeurs ci-dessous ont été
lues dans le dépôt et sur le poste de l'auteur (Debian 13), pas recopiées de la documentation.

## 1. Version réellement présente

| Élément | Valeur relevée |
|---|---|
| `APP_VERSION` (`iphotor.py`, ligne 152) | **2.17.0** |
| Dernière étiquette | `v2.17.0` (commit `f4d94a9`) |
| Branche | `main`, à jour avec `origin/main` |
| Derniers commits | `4961b91`, `b5fd1c4` : documentation seulement (aucun changement de code depuis `v2.17.0`) |
| Arbre de travail | propre (aucune modification en attente) |

La version de référence 2.17.0 indiquée dans le cahier des charges est donc confirmée.

## 2. Structure du dépôt

| Chemin | Rôle | Taille |
|---|---|---|
| `iphotor.py` | application complète : modèle, interface Tkinter, fenêtres | 16 423 lignes |
| `iphotorlib/` | logique sans Tkinter (21 modules) | ≈ 4 900 lignes |
| `iphotorlib/assets/` | captures de la page d'accueil (`accueil-clair.png`, `accueil-sombre.png`…) | — |
| `tests/` | 13 fichiers (unitaires, interface, mesures, données de démonstration) | ≈ 3 300 lignes |
| `packaging/` | `build-deb.sh`, `build_windows.py`, `iphotor.desktop`, `iphotor.svg` | — |
| `docs/` | guides, rapports (audit 1.x, modernisation 1.5, V2, tests), captures | — |
| `video/` | tutoriel : scénario, capture des écrans réels, description | — |
| `.github/workflows/windows.yml` | tests et fabrication Windows | — |
| `dist/` | paquets `.deb` construits (non suivis par git) | — |

Modules de `iphotorlib/` : `accueil`, `applemeta`, `collections`, `deps`, `duplicates`, `export`,
`folders`, `geo`, `lieux`, `metadata`, `nuages`, `osutil`, `photos5`, `search`, `stats`, `storage`,
`tiles`, `timeline` (plus `__init__`).

Classes principales de `iphotor.py` (relevées par `grep '^class'`) : `Photo`, `Album`,
`LibraryManager`, `XMLParser`, `PhotosDBParser`, `CacheManager`, `Settings`, `AlbumManager`, `View`,
`PhotoManager`, `ThumbnailLoader`, `OfflineThumbPreparer`, `FolderScanner`, `FolderBrowser`,
`FolderLibrary`, `CollectionBrowser`, `CollectionLibrary`, `HistoryLibrary`, `HistoryThumbCache`,
`HistoryBrowser`, `FolderHistoryBrowser`, `FolderThumbCache`, `FolderHistoryLibrary`,
`FolderHistoryThumbCache`, `Annotations`, `CopyTask`, `_Pen`, `Icons`, `Theme`, `Tooltip`,
`PhotoViewer`, `LibraryDialog`, `_Dialog`, `TagDialog`, `ExifDialog`, `CopyDialog`, `CopyProgress`,
`TaskDialog`, `TextDialog`, `NoteDialog`, `AlbumChooserDialog`, `InfoDialog`, `AdvancedSearchDialog`,
`ExportDialog`, `CloudCanvas`, `NuagesWindow`, `StatsWindow`, `DuplicatesWindow`, `CompareWindow`,
`ThumbFeeder`, `GeoWindow`, `SlideshowWindow`, `HomePage`, `MainWindow` (classe de 6 240 lignes,
de la ligne 9971 à la fin).

## 3. Tests existants

| Suite | Forme | Nombre | Dernier résultat connu |
|---|---|---|---|
| Compilation (`py_compile`) | tous les `.py` | — | ✔ à chaque version (dernière : 2.17.0) |
| `tests/test_lib.py` | `unittest` | 25 tests | 25/25 en 2.0 ; **`test_stats` échouera** (format des statistiques changé en 2.10) |
| `tests/test_core.py` | `unittest` | 6 tests | réussis en 2.5 |
| `tests/test_osutil.py` | `unittest` | 13 tests | réussis en 2.5 |
| `tests/test_photos_versions.py` | `unittest` | 2 tests (plusieurs générations de Photos) | réussis en 2.2 |
| `tests/regression_gui.py` | vérifications d'interface | 47 vérifications (49 en 2.6) | 49/49 le 21/12 (après la 2.6 « sous-dossiers ») |
| `tests/test_gui_v2.py` | parcours V2 | 68 vérifications | 67/67 le 21/12 |
| `tests/test_gui_21.py` | améliorations 2.1 à 2.4 | 45 vérifications | 1 échec probable (albums Photos 5+ rangés dans un dossier depuis la 2.6), 1 échec vu sur Xephyr seulement (barre étroite) |
| `tests/test_accueil.py` | page d'accueil | 5 tests, 30 vérifications | 1 échec antérieur à la 2.6 (débordement en 900x560) |
| `tests/perf.py`, `perf_gui.py` | mesures | — | résultats 2.0 dans `docs/rapport-tests.md` |
| `iphotor.py --verifier` | cohérence de l'index de démonstration | — | « cohérent » en 2.0 |

> **Mesuré au début de l'étape 2 (24/12, avec l'accord de l'auteur)** : la suite complète a été
> relancée sur la 2.17.0. Bilan dans `RAPPORT_TESTS.md` § 1 : aucun échec dû au programme ; tests
> restés aux versions 2.6 à 2.15 (A1, A3, A4, A12 à A14), dont deux qui interrompent leur parcours.
> Le débordement de l'accueil (A2) ne se reproduit plus.

Au moment de l'audit, **la suite complète n'avait pas été relancée depuis la 2.6.0.** Les fonctions des versions 2.7 à 2.17
n'ont aucun test automatisé. Conformément à la méthode convenue avec l'auteur, les tests ne sont pas
lancés pendant l'audit : ils le seront à l'étape 7 (consolidation), quand l'auteur le demandera.

## 4. Dépendances

| Type | Paquets |
|---|---|
| Obligatoires (`Depends` du `.deb`) | `python3 (>= 3.10)`, `python3-tk`, `python3-pil`, `python3-pil.imagetk` |
| Recommandées | `xdg-utils`, `python3-gi`, `gir1.2-gdkpixbuf-2.0`, `gir1.2-gtk-3.0`, `heif-gdk-pixbuf` |
| Suggérées | `wl-clipboard`, `xclip`, `libimage-exiftool-perl`, `python3-pillow-heif` |
| Poste de l'auteur | Python 3.13.5, Pillow 12.2.0, Tk 8.6 |
| Réseau | tuiles OpenStreetMap (carte, désactivable), téléchargement GeoNames (sur confirmation) |

**Police Inter : absente** du poste de l'auteur (`fc-list` ne trouve qu'une police de forme
CustomTkinter). `FONT_FAMILIES` la cite en premier, puis Segoe UI, Cantarell, Noto Sans, Ubuntu,
Open Sans, DejaVu Sans, Liberation Sans : sous GNOME, Cantarell est retenue. Aucune police n'est
embarquée dans le paquet.

## 5. État du packaging

| Cible | État |
|---|---|
| 🐧 Debian (`packaging/build-deb.sh`) | ✅ fonctionne ; `iphotor_2.17.0_all.deb` publié dans la release `v2.17.0` |
| 🪟 Windows (`.github/workflows/windows.yml`) | ❌ l'étape PyInstaller échoue depuis la 2.5.0 ; les trois dernières exécutions (23/12) sont en échec |
| Description du paquet Debian | parle encore de « Photos 1 à 4 » (Photos 5 à 10 pris en charge depuis la 2.2) |

## 6. Anomalies préexistantes connues

Aucune n'est corrigée pendant l'audit ; elles sont listées ici pour ne pas être confondues avec des
régressions de la V3.

| # | Anomalie | Source |
|---|---|---|
| A1 | `test_stats` lit l'ancien format des statistiques | CONTEXT § 8.2 |
| A2 | Accueil : un texte déborde de 75 px en 900x560 (déjà en 2.5.0) | CONTEXT § 8.3 |
| A3 | Barre d'outils étroite : échec vu sur Xephyr, à confirmer | CONTEXT § 8.3 |
| A4 | Test Photos 5+ : « Italie » cherché au mauvais niveau depuis l'accordéon | CONTEXT § 8.2 |
| A5 | Fabrication Windows : module absent de `sys.modules` avant `exec_module` (cause confirmée le 23/12) | CONTEXT § 8.4 |
| A6 | *Albums intelligents* recréé ouvert à chaque modification de favori ou de tag | CONTEXT § 8.7 |
| A7 | HiDPI : tuiles, icônes de la barre d'outils et des pastilles restent à l'échelle 1 | CONTEXT § 8.8 |
| A8 | `TileStore.prune` jamais appelé (le cache des tuiles grandit sans limite) | CONTEXT § 8.8 |
| A9 | Captures de `docs/`, de l'accueil et du tutoriel antérieures à la 2.6 | CONTEXT § 8.5 |
| A10 | Versions 2.7, 2.9.0, 2.9.1, 2.9.2, 2.10 à 2.12, 2.14 et 2.17 : publiées sans essai complet par l'auteur | CONTEXT § 8.0 |

## 7. Captures « avant »

Aucune capture d'écran n'a été prise pendant l'audit. Elles se feront au début de l'étape 2, avec le
pilote existant (`video/capture/parcours.py`, qui pilote la vraie application sur un écran virtuel
Xephyr et la photothèque de démonstration de `tests/fixtures.py`). Elles pourront aussi être refaites
plus tard à partir de l'étiquette `v2.17.0` (dans un arbre de travail séparé). Les captures réelles
déjà présentes (`docs/captures/v2/`, avant la 2.6) ne représentent plus l'état actuel.
