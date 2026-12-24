# Audit fonctionnel — iphotor 2.17.0 (avant la V3)

Matrice des fonctions présentes au 24 décembre 2026. Chaque ligne a été retrouvée **dans le code**
(nom de classe ou de méthode, entrée de menu, raccourci). La documentation n'a servi qu'à
construire la liste, pas de preuve.

## Catégories

| N° | Catégorie | Sens retenu ici |
|---|---|---|
| **1** | Fonctionnelle et vérifiée | code présent et relié à l'interface ; vérifié en fonctionnement par un test automatisé réussi ou par un essai de l'auteur |
| **2** | Implémentée, non vérifiée | code présent et relié à l'interface ; jamais exécuté par un test ni essayé en détail |
| **3** | Partielle | une partie de la fonction manque (précisé) |
| **4** | Simulée ou purement visuelle | élément affiché sans véritable action |
| **5** | Non implémentée | demandée ou annoncée, absente du code |

« Test » renvoie aux suites de `tests/` ; « essai » à un essai de l'auteur rapporté dans CONTEXT.md.
Aucune fonction de catégorie 4 n'a été trouvée : chaque bouton, entrée de menu et carte cliquable
examinés appelle une méthode réelle.

## 1. Sources et ouverture

| Fonction | Où dans le code | Cat. | Preuve / remarque |
|---|---|---|---|
| Bibliothèque iPhoto 9.x (`AlbumData.xml`) | `XMLParser`, `LibraryManager` | 1 | tests 1.x et V2, usage courant de l'auteur (84 716 photos) |
| Photos 1 à 4 (`photos.db`, `Library.apdb`) | `PhotosDBParser` | 1 | tests ; essai 2.6.0 par l'auteur |
| Photos 5 à 10 (`Photos.sqlite`) | `iphotorlib/photos5.py` | 1 | `test_photos_versions.py`, bases synthétiques seulement |
| Plusieurs bibliothèques, récentes, détectées | `LibraryDialog`, `find_libraries`, `library_state` | 1 | tests ; couleurs déjà ouvertes / jamais ouvertes (2.9.2) : cat. 2 |
| Mode « Explorer un dossier », sous-dossiers | `FolderScanner`, `FolderBrowser`, `open_folder` | 1 | `regression_gui.py` 49/49 |
| Dossiers récents et favoris | menus *Dossiers récents*, *Dossiers favoris* | 1 | tests V2 |
| Surveillance du dossier ouvert (30 s) | `toggle_folder_watch` | 2 | |
| Changements depuis la dernière visite | `_folder_snapshot`, `folders.compare` | 1 | `test_lib` (instantanés) |
| Reconnexion d'un disque externe | `_watch_disk` | 2 | simulé par renommage dans les tests seulement |
| Menu *Ouvrir ▾* | `_post_open_menu` | 1 | essai 2.15 / 2.15.1 |

## 2. Navigation et organisation

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Panneau gauche en accordéon | `_on_tree_click`, `_accordion_open` | 1 | essai 2.6.0 en partie (années, événements) ; reste de la liste § 8.1 : cat. 2 |
| Toutes les photos par année et mois, *Sans date* | `_fill_all_dates`, `_branch_view` | 1 | essai 2.6.0 |
| Albums et dossiers d'albums (hiérarchie) | `add_children` (`a:N:tree`, `a:N:flat`) | 2 | test Photos 5+ à adapter (A4) |
| Événements par année | `y:<année>`, `a:<id>:ev` | 1 | essai 2.6.0 |
| Dossiers du disque des originaux | `_read_disk_dirs` (`d:N`) | 2 | |
| Chronologie (année, mois, jour) | `timeline`, `_draw_period` | 1 | tests V2 |
| Fichiers introuvables : entrée, bandeau, compteur | `_update_missing_bar`, `_start_missing_check` | 1 | essai 2.15 (capture de l'auteur) |
| *Retrouver…* les introuvables | `relocate_missing` | 2 | |
| Favoris, tags, notes personnelles | `Annotations`, `TagDialog`, `NoteDialog` | 1 | tests 1.4 / 2.1 |
| Albums virtuels | `iphotorlib/collections.py`, `CollectionBrowser` | 1 | tests V2 |
| Albums intelligents, recherches enregistrées | `collections`, `refresh_smart_entries` | 1 | tests V2 |
| Panier d'export, compteur | `add_to_basket`, `_update_basket_count` | 1 | tests 2.1 ; compteur (2.15) : cat. 2 |
| Historique des bibliothèques | `load_history`, `HistoryBrowser` | 1 | essai 2.16.0 : « tout marche » |
| Historique des dossiers | `load_folder_history`, `FolderHistoryBrowser` | 2 | chargement mesuré (495 904 images en 1,4 s), pas essayé dans l'interface |
| Mots-clés, personnes, lieux Apple | `applemeta`, *Importer mots-clés…* | 1 | tests sur bases synthétiques |

## 3. Grille de vignettes

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Grille sur Canvas, cartes arrondies | `_draw_tile`, `MainWindow._custom` | 1 | |
| Défilement continu (défaut depuis 2.15) | `Settings.continuous`, `_show_scroll_pos` | 1 | essai 2.15 |
| Pagination, aller à une page (Ctrl+G, Ctrl+Début/Fin) | `goto_page`, `goto_page_dialog` | 2 | |
| Taille des vignettes 100 à 400 px | `thumb_scale`, `set_thumb_size` | 1 | tests 2.1 |
| Tri (bibliothèque et dossier) | `LIB_SORTS`, `folder_sort` | 1 | tests |
| Sélection multiple Ctrl+clic, Maj+clic, menus Édition | gestion des clics (`event.state & 0x0001`), `select_page` | 1 | tests V2 |
| Pastilles RAW, RAW+JPG, VIDÉO, GPS, note, favori | `_format_badge`, `_gps_keys` | 1 | essai 2.15 |
| RAW+JPG en mode dossier | — | **5** | paires de fichiers voisins non repérées (CONTEXT § 8.8) |
| Commandes au survol (case, cœur, 📍 M) | zones `_hot`, `_on_canvas_click` | 1 | essai 2.15 |
| Légende des pastilles, aide au survol | `legend_bar`, `HOT_HELP` | 2 | |
| Légendes non répétées | `_caption_mode`, `common_label` | 1 | essai 2.15 |
| Bulle d'informations au survol | `_show_tile_tip` | 2 | |
| Vignettes en arrière-plan (4 fils) | `ThumbnailLoader` | 1 | tests |
| Vignettes hors ligne de toute la bibliothèque | `OfflineThumbPreparer` | 2 | publié en 2.7, pas essayé |
| Groupement temporel dans la grille | — | **5** | la grille n'a pas d'en-têtes de mois / d'année ; seule la pastille de défilement indique la période |
| Rotation dans la grille | — | **5** | R ne tourne que la visionneuse |

## 4. Visionneuse

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Visionneuse, navigation ← → Début Fin | `PhotoViewer` | 1 | tests 1.x |
| Actions Favori, Tags, Note, Infos, Carte, Copier, Chemin, Copier vers, Ouvrir | `PhotoViewer.ACTIONS` | 1 | tests 1.4 ; *Carte* (2.11) : cat. 2 |
| Zoom (molette, 0, 1) | `zoom_fit`, `zoom_actual` | 1 | tests 2.1 |
| Rotation de l'affichage (R) | `rotate` | 2 | |
| Plein écran (F11), aperçu rapide (Espace) | `set_fullscreen`, `_quick_look` | 2 | |
| Lecture vidéo (▶, Entrée) | `osutil.open_video`, `_video_file` | 2 | |
| Photo introuvable : vignette + dernier emplacement | `_cached_thumbnail`, `last_known_location` | 2 | |
| Emplacement disque et albums de la photo | `_location_text` | 2 | |
| Panneau EXIF latéral escamotable | — | **5** | les EXIF s'ouvrent dans une fenêtre séparée (`ExifDialog`) ; la visionneuse a une ligne d'informations sous la photo |
| Diaporama depuis la visionneuse | — | **3** | diaporama disponible par la barre d'outils et *Outils*, pas de bouton dans la visionneuse |

## 5. Recherche et analyse

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Recherche simple (accents, #tag, portée) | `do_search` | 1 | tests |
| Recherche avancée multicritère | `AdvancedSearchDialog`, `iphotorlib/search.py` | 1 | tests V2 |
| Analyse des métadonnées (EXIF, GPS, empreintes) | `iphotorlib/metadata.py` | 1 | tests |
| Doublons (exacts, pHash, séries), derniers résultats | `DuplicatesWindow`, `duplicates.py` | 1 | tests V2 ; aucune suppression proposée |
| Comparaison de deux photos | `compare_selection`, `CompareWindow` | 1 | tests V2 |
| Statistiques (cartes, filtrage croisé, export) | `StatsWindow`, `stats.py` (2.10) | 2 | refaites en 2.10, pas essayées ; `test_stats` obsolète |
| Nuages de mots-clés et de commentaires | `NuagesWindow`, `nuages.py` | 2 | |
| Propriétés de la sélection | menu *Édition* | 1 | tests V2 |
| Diagnostic | `show_diagnostic` | 1 | tests V2 |

## 6. Carte

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Carte des photos géolocalisées, groupes | `GeoWindow` | 1 | essai 2.13 (captures) |
| Fond OpenStreetMap, cache, désactivable | `tiles.TileStore`, `map_tiles` | 1 | essai 2.13 (fond visible sur les captures) |
| Fond atténué | `map_tiles_muted` | 2 | |
| Vignettes au survol et au clic, photo en grand | `ThumbFeeder`, `open_group`, `open_photo` | 2 | |
| Photos proches (M), rayon, écart de dates | `map_around`, `set_focus` | 2 | |
| Noms de lieux GeoNames (pays › région › ville) | `lieux.Gazetteer`, `load_places` | 2 | |
| Itinéraire par jour, arrêts, détail selon le zoom | `_build_route`, `_draw_route` | 1 | essai 2.13 ; nettoyage 2.14 : cat. 2 |
| Lecture du voyage, survol croisé | `toggle_play`, `_strip_enter` | 2 | |
| Vue affichée sur la carte, itinéraire de la vue | `map_of_view` | 2 | |
| Purge des vieilles tuiles | `TileStore.prune` | **3** | écrite, jamais appelée |

## 7. Partage, export, copie

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Copier l'image (presse-papiers), le chemin | `copy_png_to_clipboard` | 1 | tests 1.4 |
| Copier vers un dossier, élément du panneau | `CopyTask`, `CopyDialog` | 1 | tests, vérification de lecture seule |
| Copie renommée et convertie | `copy_pattern`, `copy_convert`, `copy_max_side` | 1 | tests 2.1 |
| Export CSV / JSON | `ExportDialog`, `export.py` | 1 | tests V2 |
| Galerie HTML | `ExportDialog` (« Galerie HTML ») | 1 | tests 2.1 |
| Diaporama | `SlideshowWindow` | 1 | tests V2 |

## 8. Interface générale

| Fonction | Où | Cat. | Remarque |
|---|---|---|---|
| Thèmes clair et sombre, mémorisés | `PALETTES`, `Theme`, `toggle_theme` | 1 | tests 1.5 |
| Barre d'outils adaptative (libellé, court, icône) | `_layout_toolbar` | 1 | tests 2.4 ; échec Xephyr à confirmer (A3) |
| Menu *Audit ▾* | `_post_audit_menu` | 1 | essai 2.15 |
| Page d'accueil | `HomePage`, `accueil.py` | 1 | `test_accueil.py` |
| Accueil en tableau de bord (photos réelles, compteurs, récentes) | — | **5** | l'accueil actuel est une page de présentation statique (textes, captures, boutons d'action) |
| HiDPI (`UI_SCALE`) | `measure_ui_scale`, `px`, `fit_window` | 1 | essais 2.8.0 / 2.8.1 ; correction 2.9.0 : cat. 2 |
| Fenêtre maximisée | `maximize_window` | 1 | essai 2.8 |
| Lecture seule expliquée | `_ro_reason`, `explain_read_only` | 2 | |
| Raccourcis clavier (liste dans *Aide*) | menu *Aide › Raccourcis clavier* | 1 | tests 1.x pour les principaux |
| Fenêtre de préférences | — | **5** | les réglages sont des cases des menus *Fichier* et *Affichage* et de la carte ; il n'existe pas de dialogue *Préférences* |
| Réduction du panneau gauche | — | **3** | le séparateur (`tk.PanedWindow`) se déplace, mais aucun bouton ne replie le panneau |
| Indicateur de la source active | — | **3** | le titre de la vue et la barre d'état l'indiquent ; pas d'indicateur dédié dans la barre supérieure |

## 9. Garanties

| Garantie | Où | Cat. | Preuve |
|---|---|---|---|
| Lecture seule des bibliothèques et dossiers | `LibraryManager.assert_outside`, `FolderLibrary.assert_outside`, `storage.assert_outside` | 1 | empreintes SHA-256 avant / après dans les tests V2 |
| Bases Apple jamais ouvertes sur place | `storage.SourceDBCopy` | 1 | tests |
| Écritures dans le cache, la configuration et les données d'iphotor seulement | `storage` | 1 | tests |
| Aucune photo envoyée en ligne | tuiles et GeoNames : téléchargement seul | 1 | lecture du code de `tiles.py` et `lieux.py` |

## 10. Conséquences pour la V3

- Les fonctions de catégorie 2 sont nombreuses (versions 2.7 à 2.17) : la V3 touchera à des écrans
  dont le fonctionnement actuel n'a jamais été vérifié. Une régression y serait difficile à
  distinguer d'un défaut ancien. Il faut donc des **captures avant** et, idéalement, la suite de tests
  relancée sur la 2.17.0 avant les grandes modifications de l'écran principal.
- Les fonctions de catégorie 5 que le cahier des charges demande (panneau EXIF de la visionneuse,
  accueil en tableau de bord, groupement temporel de la grille, préférences, réduction du panneau)
  sont de **vraies nouvelles fonctions**, pas un simple habillage : elles sont listées comme telles
  dans `CAHIER_DES_CHARGES_V3.md`.
