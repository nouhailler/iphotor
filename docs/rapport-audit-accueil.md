# Page d'accueil intégrée : rapport d'audit et architecture retenue

Statut : **audit terminé, rien n'est encore implémenté.**

## 1. Audit

- **Structure.** `iphotor.py` (environ 11 100 lignes) contient toute l'interface : `Theme`, `Icons`,
  `draw_icon`, `rounded_image`, `MainWindow` et les fenêtres. Le paquet `iphotorlib/` contient la
  logique sans Tkinter, testable seule (c'est une règle du projet).
- **Version.** `APP_VERSION` dans `iphotor.py` est la source unique. `build-deb.sh`,
  `build_windows.py` et le workflow Windows la lisent par expression régulière.
- **Fenêtre principale.** `MainWindow._build_ui` construit, de haut en bas : la barre
  supérieure (`self.topbar` : logo, segment des modes `mode_buttons`, boutons
  `btn_open_lib` et `btn_open_dir`, recherche, thème), puis `topbar_sep`, la barre d'outils
  (`self.toolbar`, masquable, réglage `toolbar`), la barre d'état (en bas) et le corps
  (`self.body_pane`, un PanedWindow avec l'arborescence et la grille sur un Canvas).
- **Modes.** `set_mode()` sauvegarde et restaure l'état de chaque mode (`_MODE_ATTRS`).
  `_apply_mode_widgets()` affiche les widgets propres au mode courant.
- **Actions réelles à réutiliser :**
  - `open_library_dialog()` (LibraryDialog, puis `switch_library`) ;
  - `open_folder_dialog()`, puis `open_folder` ;
  - `open_advanced_search`, `_select_tree_entry("timeline")`, `open_map`, `open_stats` ;
  - `find_duplicates`, `analyze_metadata`, `start_slideshow`, `ExportDialog`, `new_valbum` ;
  - `toolbar_basket`, `show_cache_info`, `show_diagnostic`.
- **Thèmes.** `PALETTES` (clair et sombre) et `COLORS` (palette courante, modifiée en place).
  `set_theme()` repeint les images ttk, les icônes (`Icons.refresh`) et les images
  `_custom_images`, puis appelle `_apply_tk_colors()` (le fond d'un Canvas suit `COLORS["bg"]`).
- **Composants réutilisables.** Styles ttk : `Accent.TButton`, `TButton`, `Ghost.TButton`,
  `Segment.Toolbutton`, `Panel.TFrame`, etc. Autres : `rounded_image()` (carte arrondie avec
  ombre), `draw_icon()` (icônes au trait sur une grille 24, sans icône « maison » ni
  « bouclier »), `draw_logo()`, `setup_fonts()` et `Tooltip`.
- **Démarrage.** `main()` ouvre `--bibliotheque`, sinon `$IPHOTOR_LIBRARY`, sinon
  `settings.last_library`, sinon `DEFAULT_LIBRARY`. Si la bibliothèque est introuvable et
  qu'aucun index n'existe, `start()` ouvre LibraryDialog après 400 ms.
- **Mise en page selon la largeur.** `_on_root_resize` choisit l'un des 3 niveaux de
  compacité, et `_layout_toolbar` réduit les libellés de la barre d'outils.
- **Tests.** `tests/run_tests.sh` et `tests/gui_harness.py` (environnement XDG isolé,
  bibliothèque de démonstration générée par `fixtures.py`). Le banc d'essai construit
  `MainWindow` directement, sans passer par `main()`. Le workflow Windows lance aussi les tests
  d'interface.
- **Empaquetage.** Le `.deb` n'installe que `iphotorlib/*.py`, et PyInstaller utilise
  `--collect-submodules iphotorlib`. **Toute ressource image devra donc être ajoutée
  explicitement** : une boucle d'installation dans `build-deb.sh`, `--add-data` dans
  `build_windows.py`.
- **Captures.** `docs/captures/v2/*.png` sont de vraies captures de la bibliothèque de
  démonstration (données synthétiques, sans chemin personnel).
- **Formats.** Les formats affichés en mode dossier sont listés dans `FOLDER_IMAGE_EXTS` : JPEG,
  PNG, GIF, BMP, TIFF, RAW (CR2, NEF, ARW, DNG, PEF, SRW) et HEIC. Pour le HEIC, il faut
  GdkPixbuf avec heif-gdk-pixbuf ou pillow-heif sous Debian ; pillow-heif est inclus dans
  l'exécutable Windows. Pour les RAW, c'est l'aperçu JPEG intégré qui est affiché ; rawpy est
  facultatif. Les vidéos ont une vignette et se lisent dans le lecteur du système.
- **Modification non commitée trouvée avant ce travail :** `tests/test_gui_21.py` (focus avant
  la touche 1). Elle n'a pas été touchée.

## 2. Architecture retenue (à implémenter)

1. **`iphotorlib/accueil.py`** (sans Tkinter) : contenu de la page (textes, avantages, quatre
   familles de fonctionnalités avec une clé d'action facultative, compatibilité, formats avec
   leurs dépendances facultatives, garanties de confidentialité, plateformes) et
   `asset_path()`. Testable dans `test_lib.py`.
2. **`iphotorlib/assets/accueil-clair.jpg` et `accueil-sombre.jpg`** : vraies captures de la
   démonstration, chargées seulement à l'affichage. Si elles manquent, la page s'affiche sans
   capture.
3. **Classe `HomePage` dans `iphotor.py`** : un Canvas défilant dessiné comme la grille (cartes
   `rounded_image` mises en cache par taille, texte retouré avec `width`, boutons ttk placés par
   `create_window`). Elle est redessinée, avec un délai, au redimensionnement (3, 2 ou 1
   colonnes) et lors d'un changement de thème (appel depuis `set_theme`). Ses sections :
   Hero, Pourquoi, Fonctionnalités, Compatibilité, Confidentialité, Plateformes, Appel à
   l'action, puis un pied de page avec la case « Afficher au démarrage ».
4. **Intégration dans `MainWindow` :**
   - un bouton « Accueil » (nouvelle icône `home`) dans la barre supérieure, et des entrées
     dans Affichage et Aide ;
   - `show_home()` masque `body_pane` et la barre d'outils puis affiche la page ;
     `_leave_home()` les rétablit ;
   - `_leave_home()` est appelé dans `set_mode`, `switch_library`, `open_folder`, `do_search`,
     `_select_tree_entry`, `show_ids` et `show_keys_in_grid`, ainsi que par les boutons des
     modes ;
   - `toggle_toolbar` ne réaffiche pas la barre d'outils tant que l'accueil est visible ;
   - `start()` n'ouvre plus LibraryDialog automatiquement quand l'accueil est visible.
5. **Démarrage :** l'accueil s'affiche au premier lancement (aucune bibliothèque ni aucun
   dossier récent) ou si le nouveau réglage `home_startup` est activé. Ce choix est fait dans
   `main()` et transmis par `MainWindow(show_home=False)`, ce qui laisse le banc d'essai
   inchangé. La bibliothèque se charge quand même en arrière-plan, et la restauration de la
   dernière bibliothèque n'est pas modifiée.
6. **Raccourcis :** aucun raccourci existant n'est modifié.
7. **Tests prévus (`tests/test_accueil.py`) :**
   - affichage et retour à l'explorateur ;
   - boutons reliés aux vraies actions (`askdirectory` simulé) ;
   - thèmes clair et sombre ;
   - tailles 900×560, 1280×800 et 1920×1080 sans débordement (boîtes englobantes) ;
   - raccourcis toujours liés et `last_library` intacte ;
   - empreinte des fichiers sources identique avant et après.
8. **Documentation :** README, CHANGELOG, CONTEXT, et ajout des ressources à l'empaquetage.
