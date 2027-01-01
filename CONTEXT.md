# CONTEXT — iphotor

Ce document décrit le **contexte, les contraintes et les connaissances techniques** du projet.
Il sert de point de départ à toute personne (ou assistant) qui reprend le développement.

## 1. Pourquoi ce projet

iPhoto et les premières versions de l'app Photos n'existent que sous macOS. Leurs
bibliothèques, souvent conservées sur un disque externe, deviennent difficiles à consulter
depuis Linux. iphotor permet de les parcourir sous Debian en conservant leur organisation
(albums, dossiers, événements, légendes, commentaires, notes), **sans jamais les modifier**.
Depuis la version 1.3, il sert aussi de visionneuse pour n'importe quel dossier d'images
(mode « Explorer un dossier »), avec les mêmes garanties de lecture seule.
La version 1.4 ajoute la copie (presse-papiers, dossier de destination), les favoris, les
tags et l'affichage des informations EXIF. La version 1.5 modernise toute l'interface
(design system, icônes, thème clair et sombre) sans changer le comportement : voir
`docs/rapport-modernisation-design.md`.
La version 2.0 ajoute l'exploration et l'analyse : sélection multiple, recherche avancée,
chronologie, albums virtuels et intelligents, doublons, comparaison, statistiques, carte hors
ligne, diaporama, export. Voir `docs/architecture-v2.md` et `docs/rapport-final-v2.md`.
La version 2.1 ajoute une lecture partielle expérimentale des bibliothèques Photos 5+
(`iphotorlib/photos5.py`), le zoom dans la visionneuse, la taille de vignettes réglable, le tri,
le défilement continu, les notes personnelles, le panier d'export, la copie renommée/convertie
et la galerie HTML.
La version 2.2 complète la lecture des bibliothèques Photos 5 à 10 : version lue dans
`Z_METADATA` (`PLModelVersion` : 13xxx = Photos 5 … 18xxx = Photos 10), originaux restés dans
iCloud (aperçu `resources/derivatives`), photothèque partagée, photos masquées écartées,
mots-clés et personnes dans `applemeta`. Tests : `tests/test_photos_versions.py`.
La version 2.3 y ajoute les lieux : `ZADDITIONALASSETATTRIBUTES.ZREVERSELOCATIONDATA` est une
archive NSKeyedArchiver (PLRevGeoLocationInfo) décodée par `applemeta.unarchive` (plistlib, objets
→ dict, aucune classe instanciée) ; libellé tiré de `postalAddress` (_city, _state, _country), à
défaut de `mapItem.sortedPlaceInfos`. Les coordonnées `ZASSET.ZLATITUDE/ZLONGITUDE` (−180 = aucune)
vont dans la table `photo_gps` de l'index (schéma 6) et complètent les GPS EXIF de la carte.
La version 2.4 ajoute une barre d'outils (`MainWindow._toolbar_spec` / `_build_toolbar`) : boutons
« icône au-dessus du libellé » groupés, mise en page choisie par mesure de la largeur requise
(`_layout_toolbar` : libellés, libellés courts, icônes seules), états selon le mode
(`_update_toolbar`), masquable (réglage `toolbar`).
La version 2.5 ajoute Windows : tout ce qui dépend du système passe par `iphotorlib/osutil.py`
(dossiers, ouverture externe, lecteurs, presse-papiers, URI SQLite, comparaison de chemins pour le
garde-fou). L'exécutable est construit par `packaging/build_windows.py` (PyInstaller, `--windowed`)
dans `.github/workflows/windows.yml`, qui lance aussi toute la suite de tests sous Windows.
Toujours en 2.5, une page d'accueil intégrée (`HomePage`) : contenu dans `iphotorlib/accueil.py`, dessin
sur un Canvas défilant comme la grille, affichée à la place de `body_pane` (`MainWindow.show_home` /
`leave_home`). Captures réelles dans `iphotorlib/assets/` (ajoutées explicitement au `.deb` et à
PyInstaller, qui n'embarquent sinon que les `.py`).
La version 2.6 fait du panneau gauche un accordéon (`_on_tree_click`, `_accordion_open`) : un clic
déplie ou replie une ligne et referme ses voisines. *Toutes les photos* se déplie par année et par mois
(`_fill_all_dates`, au premier dépliage, d'après `timeline`) ; *Albums* suit la hiérarchie des
dossiers d'albums (iid `a:N:tree` pour un dossier, `a:N:flat` pour un album, comme avant) ;
*Dossiers* montre les dossiers du disque des originaux (`_read_disk_dirs`, d'après l'index seul,
préfixe `Masters` / `originals` retiré ; iid `d:N`). Vues de ces branches : `_branch_view`. En mode
dossier, ouvrir un dossier inclut toujours ses sous-dossiers.
Les versions 2.7 à 2.17 (toutes publiées le 23 décembre 2026, à la demande de l'auteur après chaque
essai) ont ajouté, dans l'ordre :
- **2.7** : vignettes de toute la bibliothèque préparées en arrière-plan (`OfflineThumbPreparer`)
  pour la consultation disque débranché ; dernier emplacement connu dans la visionneuse.
- **2.8 / 2.8.1 / 2.9.0** : fenêtre maximisée, mise à l'échelle HiDPI (`UI_SCALE` = `Xft.dpi / 96`,
  `px()`, `fit_window`, `grow_to_content`), lecture des vidéos avec VLC.
- **2.9.0** : aller à une page (Ctrl+G) ; nuages de mots-clés et de commentaires
  (`iphotorlib/nuages.py`, `NuagesWindow`). **2.9.1** : légendes des vignettes sur trois lignes,
  bulle d'informations au survol.
- **2.9.2** : carte sur fond OpenStreetMap (`iphotorlib/tiles.py`, `GeoWindow` réécrite) — première
  connexion réseau d'iphotor, demandée par l'auteur et désactivable ; bibliothèques déjà ouvertes et
  jamais ouvertes distinguées.
- **2.10** : statistiques refaites (`iphotorlib/stats.py`, `StatsWindow` en cartes, filtrage croisé).
- **2.11** : photos proches d'une photo sur la carte (touche M, rayon et écart de dates réglables).
- **2.12** : noms de lieux GeoNames hors ligne (`iphotorlib/lieux.py`), retour sur la carte après
  une photo.
- **2.13 / 2.14** : itinéraire sur la carte (par jour, par arrêts, selon le zoom, lecture, survol
  croisé).
- **2.15 / 2.15.1** : écran principal allégé (*Ouvrir ▾*, *Audit ▾*), défilement continu par
  défaut, pastilles et commandes au survol, Espace / R / F11, fichiers introuvables comptés et
  retrouvables, lecture seule expliquée, légende des pastilles, menus qui se referment.
- **2.16** : historique de toutes les bibliothèques déjà ouvertes (essayé par l'auteur : « tout
  marche »). **2.17** : historique des dossiers déjà ouverts.
- **3.0** : V3 « Photo Library Studio » (refonte graphique sombre, § 8.9).
- **4.0 (publiée le 25/12)** : V4 « espaces photographiques » : stabilisation de la V3,
  collections intelligentes enrichies, explorateur EXIF, carnets de voyages, catalogues, recherche
  visuelle locale, licence MIT. **Tout est au § 8.10**.
- **4.1.0 (publiée le 26/12)** : vidéo MP4 d'un itinéraire ou d'un carnet de voyage (ffmpeg
  facultatif), page de choix des photos, zoom visible dans la visionneuse ; 5 étapes d'après
  `reports/v4.1/CAHIER_DES_CHARGES_EXPORT_VIDEO.md` (§ 8.11).
- **4.1.1 (publiée le 26/12)** : vidéo affinée (zoom détaillé gardé, tuiles
  agrandies, nombre exact de photos, parcours final, texte de présentation, option décochée), parcours
  GPX / KML / KMZ, journées sous chaque lieu de la carte, mini-carte du point GPS dans la fenêtre EXIF
  (§ 8.11).
- **4.1.2 (publiée le 27/12)** : bouton **« Préparer les tuiles… »** dans le dialogue de vidéo pour
  télécharger sur confirmation les tuiles exactes manquantes du plan, avec progression et annulation
  (§ 8.11).
- **4.1.3 (publiée le 27/12)** : bouton **« Contexte Wikipédia… »** pour une recherche confirmée du
  nom saisi, la relecture d'un extrait français et son cache local sur la première diapo ; choix du
  zoom maximal des cartes et préchargement allégé (§ 8.11).
- **4.1.4 (publiée le 28/12)** : vignette du parcours du jour en bas à droite de chaque photo en mode
  carte, avec repère GPS réel, réutilisation de la carte du jour et attribution OpenStreetMap (§ 8.11).
- **4.1.5 (publiée le 28/12)** : sablier sur le bouton **« Créer la vidéo… »** pendant les réglages et
  la fabrication, avec désactivation et restauration à la fin, à l’annulation ou en cas d’erreur (§ 8.11).
- **5.0.0 (publiée le 30/12)** : V5 « READ ONLY / WRITE et GPS Geotagging ». Seule exception à la
  lecture seule : sur demande, les **coordonnées GPS des JPEG d'un dossier exploré** (une photo, une
  sélection, ou un parcours GPX enregistré pendant la prise de vue), avec sauvegarde vérifiée,
  vérification complète, historique, reprise et restauration exacte ; code d'écriture isolé dans
  `iphotorlib/ecriture/` ; recherche de villes **hors ligne** (GeoNames) au lieu de Nominatim (§ 8.12).
- **5.0.1 (prévue le 02/01/2027)** : recherche de villes par leurs **autres noms** (« Venise » →
  *Venice*), base des villes version 2 ; déjà commitée et poussée le 01/01 (`193807c`), pas encore
  publiée (§ 8.12, « Recherche de villes par leurs autres noms »).
Le détail de chaque version (ce qui a été fait, ce qui reste à vérifier, ce qui n'a pas été fait)
est au § 8.1, la liste d'ensemble au § 8.0.

### Historique : ce qui a été fait

| Version | Date | Commit | Contenu |
|---|---|---|---|
| 1.0.0 – 1.2.0 | 23/11/2026 | `5925be5` | explorateur en lecture seule iPhoto 9.x et Photos 1 à 4 ; index SQLite, vignettes, recherche, plusieurs bibliothèques |
| 1.3.0 | 23/11/2026 | `5ed2983` | mode « Explorer un dossier » |
| 1.4.0 | 23/11/2026 | `244783f` | copies (presse-papiers, dossier), favoris, tags, EXIF |
| 1.5.0 | 27/11/2026 | `69c29fc` | design system, icônes dessinées, thèmes clair et sombre |
| 2.0.0 | 27/11/2026 | `e195b25` | sélection multiple, recherche avancée, chronologie, albums virtuels, doublons, statistiques, carte, diaporama, export |
| 2.1.0 | 28/11/2026 | `1c43455` | Photos 5+ (expérimental), zoom, notes, panier, export renommé, galerie HTML, défilement continu |
| 2.2.0 | 28/11/2026 | `87a1223` | Photos 5 à 10 : version détectée, iCloud, photothèque partagée, mots-clés, personnes |
| 2.3.0 | 28/11/2026 | `5466265` | lieux et coordonnées GPS de Photos 5 à 10 |
| 2.4.0 | 28/11/2026 | `8d4ee4c` | barre d'outils |
| 2.5.0 | 05/12/2026 | `1e60e20` | portage Windows (`osutil`, PyInstaller, GitHub Actions), page d'accueil intégrée |
| — | 15/12/2026 | `108de78` | tutoriel vidéo : scénario, capture des écrans réels, description YouTube (`video/`) |
| — | 21/12/2026 | `f1fb53d` | mode dossier : sous-dossiers toujours inclus à l'ouverture |
| 2.6.0 | 21/12/2026 | `d152557` | panneau gauche en accordéon ; release GitHub avec le `.deb` (pas d'archive Windows) |
| — | 21-22/12/2026 | `20544f8` et suivants | documentation : état du projet, reste à faire, README remis en forme |
| 2.7.0 | 23/12/2026 | `3c5ba90` | vignettes conservées hors ligne, dernier emplacement connu dans la visionneuse ; release GitHub avec le `.deb` |
| 2.8.0 | 23/12/2026 | `215ef36` | fenêtre maximisée, mise à l'échelle HiDPI (`UI_SCALE`), accueil pleine largeur, lecture des vidéos avec VLC ; release GitHub avec le `.deb` |
| 2.8.1 | 23/12/2026 | `bc5fdc8` | accueil sur toute la largeur, boîtes de message et petites fenêtres à l'échelle ; release GitHub avec le `.deb` |
| — | 23/12/2026 | `9f83c64` | échelle lue dans `Xft.dpi`, fenêtres ajustées à leur contenu |
| 2.9.0 | 23/12/2026 | `e31e53e` | aller à une page, nuages de mots-clés et de commentaires (`iphotorlib/nuages.py`) ; release GitHub avec le `.deb` |
| 2.9.1 | 23/12/2026 | `8faab81` | légendes des vignettes sur trois lignes mesurées sur le texte, bulle d'informations au survol ; release GitHub avec le `.deb` |
| 2.9.2 | 23/12/2026 | `cd74b2a` | carte OpenStreetMap (zoom, vignettes, visionneuse), emplacement disque et albums dans la visionneuse, liste des bibliothèques en couleurs ; release GitHub avec le `.deb` |
| 2.10.0 | 23/12/2026 | `5734b2a` | statistiques refaites (cartes, filtrage croisé, qualité de l'index, santé, export) ; release GitHub avec le `.deb` |
| 2.11.0 | 23/12/2026 | `6bdf5e8` | photos proches sur la carte (rayon, écart de dates), retour à la carte depuis le titre « Lieu », vue sur la carte, période et couleurs par année ; release GitHub avec le `.deb` |
| 2.12.0 | 23/12/2026 | `7ab1e9d` | noms de lieux GeoNames hors ligne (accordéon pays › région › ville), retour sur la carte après une photo ; release GitHub avec le `.deb` |
| 2.13.0 | 23/12/2026 | `ddb57a8` | itinéraire sur la carte (une étape par jour), période au jour près, itinéraire de la vue affichée ; release GitHub avec le `.deb` |
| 2.14.0 | 23/12/2026 | `7dd7ed9` | itinéraire par arrêts et selon le zoom, puces J1…Jn, lecture, survol croisé, groupes discrets et fusionnés, fond atténué ; release GitHub avec le `.deb` |
| 2.15.0 | 23/12/2026 | `640c7ab` | menus Ouvrir et Audit, défilement continu par défaut, légendes non répétées, pastilles RAW / GPS, commandes au survol, Espace, R, compteur du panier, fichiers introuvables comptés et retrouvables, lecture seule expliquée ; release GitHub avec le `.deb` |
| 2.15.1 | 23/12/2026 | `271024c` | légende des pastilles, aide au survol des pastilles, menus qui se referment au clic extérieur ; release GitHub avec le `.deb` |
| 2.16.0 | 23/12/2026 | `00633a6` | historique de toutes les bibliothèques déjà ouvertes (index locaux, par date, par année) ; release GitHub avec le `.deb` |
| 2.17.0 | 23/12/2026 | `f4d94a9` | historique des dossiers (instantanés de chaque visite, par date, par année), date exacte des fichiers dans les instantanés ; release GitHub avec le `.deb` |
| 3.0.0 | 24/12/2026 | voir `git log` | V3 « Photo Library Studio » : thème sombre, écran principal, accueil en tableau de bord, visionneuse, Réglages, boîtes thémées (§ 8.9, `reports/v3/`) ; release GitHub avec le `.deb` |
| 4.0.0 | 25/12/2026 | étapes `566cfda` à `25ccde2`, puis l'étape 7 | V4 « espaces photographiques » : collections intelligentes, explorateur EXIF, carnets de voyages, catalogues, recherche visuelle locale, licence MIT (§ 8.10, `reports/v4/`)  ; publiée le 25/12 (`.deb` seul, pas d'archive Windows) |
| 4.1.0 | 26/12/2026 | `c244d21` à `739021d`, publication `9c8a540` | Vidéo d'un itinéraire ou d'un carnet (MP4, ffmpeg facultatif), choix des photos, zoom visible dans la visionneuse, encodeur limité à 8 fils (`reports/v4.1/`) ; étiquette `v4.1.0`, release avec le `.deb` seul (pas d'archive Windows) |
| 4.1.1 | 26/12/2026 | `114f8cb`, `855b12d`, publication `5e9d38e` | Vidéo affinée, parcours GPX / KML / KMZ, journées sous chaque lieu, mini-carte EXIF (§ 8.11) ; étiquette `v4.1.1`, release avec le `.deb` seul (pas d'archive Windows) |
| 4.1.2 | 27/12/2026 | `99e861d` | Préparation des tuiles de la vidéo dans le dialogue (§ 8.11) ; étiquette `v4.1.2`, release avec le `.deb` seul (pas d'archive Windows) |
| 4.1.3 | 27/12/2026 | `33b9871` | Contexte Wikipédia sur la première diapo, zoom maximal des cartes et préchargement allégé (§ 8.11) ; étiquette `v4.1.3`, release avec le `.deb` seul (pas d'archive Windows) |
| 4.1.4 | 28/12/2026 | `7383e5b` | Vignette de parcours sur les photos en mode carte (§ 8.11) ; étiquette `v4.1.4`, release avec le `.deb` seul (pas d'archive Windows) |
| 4.1.5 | 28/12/2026 | `2d2b353` | Sablier pendant la création de la vidéo (§ 8.11) ; étiquette `v4.1.5`, release avec le `.deb` seul (pas d'archive Windows) |
| 5.0.0 | 30/12/2026 | `5a7c85a` à `e2f3036`, préparation `736dc3b`, documentation `6693205` | Mode WRITE : coordonnées GPS des JPEG du mode dossier (une photo, une sélection, un parcours GPX), sauvegardes, historique, reprise (§ 8.12) ; étiquette `v5.0.0`, release avec le `.deb` seul (pas d'archive Windows) |
| — (5.0.1 prévue) | 01/01/2027 | `193807c` | Recherche de villes par leurs autres noms (« Venise »), base des villes version 2, bouton « Mettre à jour la liste des villes… », `tests/test_lieux.py` (§ 8.12) ; commitée et poussée, **pas encore publiée** |
| — | 01/01/2027 | commit de ce jour | documentation : README, CONTEXT, CHANGELOG remis à jour avant la 5.0.1 (état, reste à faire complet) |
| — (V4 étape 0) | 24/12/2026 | `566cfda` | audit initial, matrice, architecture cible, plan, dépendances et licences (`reports/v4/`) |
| — (V4 étape 1) | 24/12/2026 | `f74bfa6` | stabilisation de la V3 : `StudioWindow`, statistiques filtrables, doublons, chronologie, tuiles nettes HiDPI, cache des tuiles, A5, A6, A19, A23, A24, A25 |
| — (V4 étape 2) | 24/12/2026 | `be61e53` | collections intelligentes à groupes, lieux nommés, métadonnées schéma 3, explorateur EXIF |
| — (V4 étape 3) | 24/12/2026 | `19940e7` | carnets de voyages, `projets.sqlite3`, moteur de documents HTML / ODT / DOCX / PDF, carte figée |
| — (V4 étape 4) | 24/12/2026 | `3f151d6` | catalogues (6 modèles), carte par journées, plage horaire, carnet depuis la carte, 1 photo par page centrée |
| — (V4 étape 5) | 24/12/2026 | voir `git log` | recherche visuelle locale (empreinte intégrée, DINOv2 facultatif), README / CONTEXT / CHANGELOG mis à jour, cahier des charges V4 rangé dans `reports/v4/` |
| — | 23/12/2026 | `b5fd1c4` et suivant | documentation : README (historiques, raccourcis clavier, cache, nouveautés regroupées), CONTEXT (récit 2.7 à 2.17, vue d'ensemble du reste à faire, demandes non faites), CHANGELOG ; état « essayé » des versions aligné entre README et CONTEXT |

Détail du travail des 21 et 22 décembre 2026 (après la 2.5.0) :

- **Mode dossier, sous-dossiers toujours inclus** (`f1fb53d`) : `open_folder(path, recursive=True)`.
  Toute ouverture (dialogue, dossiers récents ou favoris, retour dans le mode, démarrage) inclut les
  sous-dossiers et recoche la case. Seuls la case (`_on_recursive_toggle`) et F5 (`reload_current`)
  passent la valeur de la case. Le réglage `folder_recursive` a été retiré de `Settings` : une ancienne
  clé dans `config.json` est simplement ignorée. Tests adaptés : `regression_gui.py` (44 images dès
  l'ouverture, 11 case décochée, F5 garde le choix, réouverture à 44), `test_gui_v2.py` et
  `video/capture/parcours.py` (plus besoin de cocher la case). Cette partie-là a été testée :
  `regression_gui.py` 49/49 et `test_gui_v2.py` 67/67 réussies.
- **Panneau gauche en accordéon** (`d152557`, version 2.6.0) : décrit ci-dessus et au § 6 (règle
  « Panneau gauche »). Colonne des nombres élargie (`count_w`, mesurée sur « 888 888 » en gras) :
  un nombre à quatre chiffres perdait son dernier chiffre. *Dossiers* affichait 0 sur une photothèque
  Photos sans dossiers d'albums : il montre désormais les dossiers du disque (quelques dizaines pour une
  photothèque de quelques milliers de photos, de la forme `Masters/AAAA/MM/JJ/AAAAMMJJ-hhmmss`). **Non testé** :
  ni lancé dans l'application, ni couvert par les tests (voir § 8).
- **Publication** : version 2.6.0 (`APP_VERSION`, README, CHANGELOG), `.deb` construit par
  `packaging/build-deb.sh`, étiquette `v2.6.0`, release GitHub publiée avec
  `iphotor_2.6.0_all.deb` (SHA-256 `e7c04d3e944bcca6fe653072ef3eac7d9d00bceae7f6e8b3f1d6985270afc882`).
- **Documentation** : README remis en forme (badges, icônes, sommaire, encadrés, tableaux), capture
  manquante remplacée (`docs/captures/v2/14_accueil.png` n'a jamais existé : la page d'accueil est
  dans `iphotorlib/assets/accueil-clair.png`), deux titres de version abîmés du CHANGELOG réparés
  (2.0.0 et 1.5.0), cette section et la liste « Reste à faire ».

- **Vignettes hors ligne et dernier emplacement connu** (23 décembre, version 2.7.0, publiée pour essai, non testée) : demande
  de l'auteur après essai de la 2.6.0 disque débranché. Les seules vignettes visibles hors ligne
  étaient celles déjà affichées une fois (cache rempli au fil de la navigation). Ajouts :
  `OfflineThumbPreparer` (classe placée après `ThumbnailLoader`) prépare en arrière-plan la vignette
  200 px de chaque photo absente du cache : propre connexion SQLite en lecture seule
  (`osutil.sqlite_uri`), lots de 400 photos, pause tant que la grille charge (`busy()` = futures du
  `ThumbnailLoader` en cours), arrêt si la bibliothèque devient inaccessible ou sur `cancel()`, fichier
  temporaire propre au fil puis `os.replace`, écriture sous `assert_outside`. Lancée par `_open_db`
  (`start_offline_thumbs`) et au rebranchement (`_watch_disk`) ; arrêtée par `_close_db`, au
  débranchement et par *Vider le cache des miniatures* (qui désactive aussi le réglage). Réglage
  `offline_thumbs` (défaut : vrai), menu *Fichier*. Bilan dans la barre d'état (`_poll_offline`).
  Visionneuse : `PhotoViewer._cached_thumbnail` (cache `_400`, sinon 200 px, agrandi à 900 px) et
  `last_known_location()` (bibliothèque, chemins du fichier et de l'original) affiché par
  `info_where` ; les messages de la file de la visionneuse ont un 6e champ facultatif (`where`).

### Méthode de travail convenue

- Les tests ne se lancent pas au fil des modifications : ils se font **à la fin**, quand l'auteur le
  demande. Une modification non testée est signalée comme telle (README, CHANGELOG, ici).
- Les suites d'interface ouvrent des fenêtres : elles peuvent tourner sur des écrans virtuels
  (`Xephyr :11`, `:12`…, un par suite, en parallèle) ; un échec vu seulement sur écran virtuel doit être
  confirmé sur l'écran réel avant d'être corrigé.
- Commits en français, sur `main`, poussés sur GitHub ; une release = étiquette `vX.Y.Z` + `.deb`
  joint ; l'archive Windows est jointe automatiquement par le workflow quand il réussit.
- **Cycle d'une demande** (suivi du 23 décembre, versions 2.7 à 2.17) :
  1. l'auteur décrit ce qu'il veut, souvent avec une capture d'écran de l'essai précédent ;
  2. le code est écrit et vérifié par `python3 -m py_compile` seulement (plus, au besoin, une mesure
     en lecture seule sur les vraies données, par exemple la durée d'un chargement) ;
  3. README, CHANGELOG (section `## [Non publié]`) et ce fichier (nouveau § 8.1 « … (priorité 1,
     non publié) ») sont mis à jour ;
  4. sur l'accord de l'auteur (« Oui, fais le .deb ») : `APP_VERSION` dans `iphotor.py` ;
     CHANGELOG `## [X.Y.Z] — date` avec « Problèmes connus » ; README (badge, « Version actuelle »,
     ligne des nouveautés, avertissement « publiée pour essai », noms du `.deb`, « releases 2.5.0
     à X.Y.Z », tableau d'état) ; ici (ligne du tableau ci-dessus, titre du § 8, titre du § 8.1) ;
     `sh packaging/build-deb.sh` ; `dpkg-deb -f dist/iphotor_X.Y.Z_all.deb Version` ; `sha256sum` ;
     commit ; `git tag -a vX.Y.Z -m "iphotor X.Y.Z"` ; `git push origin main` puis l'étiquette ;
     `gh release create vX.Y.Z dist/iphotor_X.Y.Z_all.deb` avec des notes (Nouveautés,
     Installation, Problèmes connus, SHA-256) ;
  5. l'auteur installe (`sudo apt install ./dist/iphotor_X.Y.Z_all.deb`) et essaie ; la ligne
     « Notification … `_apt` … Permission non accordée » d'apt est sans conséquence.
- **V3 « Photo Library Studio »** (depuis le 24/12/2026) : règles propres, fixées par le cahier des
  charges de l'auteur — **aucun commit, push, paquet Debian ni release sans son accord explicite** ;
  une étape à la fois (7 étapes), avec bilan et accord avant la suivante ; refonte graphique sans
  perte de fonction ; rapports dans `reports/v3/`. Captures réelles : `reports/v3/outils/capturer_v3.py`.
- **V4 « espaces photographiques »** (depuis le 24/12/2026) : mêmes règles que la V3 (accord explicite
  pour chaque commit, push, paquet, étiquette, release ; une étape à la fois avec bilan et accord) ;
  rapports dans `reports/v4/`. Paquets d'essai : `IPHOTOR_DEB_VERSION=3.0.0+v4etapeN sh
  packaging/build-deb.sh` (suffixes b, c, d… pour les reprises d'une étape), vérifiés avant remise
  (version, `cmp` du programme et de chaque module, import). **Tests** : décision de l'auteur, tests
  sans interface à chaque étape, **aucun test d'interface pendant le développement** (« cela prend trop
  de temps et de jetons, et c'est redondant avec mes propres essais ») ; toutes les suites d'interface
  à l'étape 7. L'auteur essaie lui-même chaque paquet et revient avec ses demandes (souvent une
  capture) : elles sont traitées dans l'étape en cours (exemple : étape 4 b, c, d).
- **4.1 et 4.1.1** (depuis le 25/12/2026) : mêmes règles que la V4. Un cahier des charges validé
  (`reports/v4.1/`), 5 étapes une à une, chacune essayée par l'auteur sur un paquet d'essai
  (`4.0.0+v41etapeN`, puis `4.1.0+v411essaiN` pour la 4.1.1) avant le commit. Tests **à la fin**
  seulement (pendant le développement : compilation, ruff et, au besoin, un court essai rendu en image
  et regardé). Les retours de l'auteur arrivent souvent groupés, avec des captures : chaque point est
  traité, puis un nouveau paquet d'essai. Une version (numéro, CHANGELOG daté, `.deb`) peut être
  demandée sans release : l'étiquette et la release GitHub restent soumises à un accord explicite.
- **V5 et après** (depuis le 29/12/2026) : mêmes règles. Une étape à la fois ; à chaque étape un
  paquet d'essai (`IPHOTOR_DEB_VERSION=5.0.0~v5etapeN sh packaging/build-deb.sh`, puis
  `5.0.0~v5gpxA`… ; après une version publiée, suffixe `+` : `5.0.0+villes1`), vérifié avant remise
  (version, modules identiques au dépôt, import) ; l'auteur l'installe
  (`sudo apt install ./dist/….deb`) et l'essaie, souvent avec des captures. Puis **« commite »** et
  **« pousse »** arrivent comme **deux demandes séparées** : ne jamais pousser sur un « commite », ne
  jamais faire de commit non demandé. Tests **à la fin** (contrôles rapides ciblés hors dépôt pendant le
  développement, rendus permanents à la fin). **Aucun numéro de version dans les textes de
  l'interface** tant que la version suivante n'est pas décidée (exemple corrigé le 01/01 :
  « d'avant la 5.0.1 » → « ancien format (version 1) »). Téléchargements (exemple : GeoNames pour
  mesurer sur la vraie liste) seulement avec l'accord de l'auteur, dans le dossier temporaire de la
  session, jamais dans le dépôt. Jamais de photo privée de l'auteur : JPEG et GPX générés.
  L'auteur éteint son ordinateur le soir : tout ce qui doit survivre va dans le dépôt ou ici.
- Le mot « essayé » est réservé à ce que l'auteur a lui-même vérifié dans l'application ;
  « publié pour essai » veut dire construit et publié, sans essai.

## 2. Contraintes non négociables

1. **Lecture seule absolue sur la bibliothèque.** Rien n'est modifié, déplacé, renommé,
   supprimé ni créé dans la bibliothèque. Les disques HFS+ sont souvent montés en écriture :
   la protection repose donc sur le code.
   - Les fichiers sont ouverts uniquement en `"rb"`.
   - `LibraryManager.assert_outside()` refuse toute écriture dont la cible se trouverait
     dans la bibliothèque.
   - Une base SQLite de la bibliothèque n'est jamais ouverte sur place. Elle est copiée dans
     le cache (voir § 4), ou ouverte en `mode=ro&immutable=1`.
   La même règle vaut pour les dossiers explorés (`FolderLibrary.assert_outside()`).
   Les copies (`CopyTask`) lisent les sources et refusent toute destination située dans une
   bibliothèque ou un dossier consulté ; elles ne remplacent jamais un fichier existant.
   Les favoris et les tags ne sont jamais écrits dans les photos ni dans la bibliothèque.
   En 2.0, toute nouvelle écriture (index des métadonnées, collections, exports, instantanés,
   résultats de doublons) passe par `storage.assert_outside()`. Les bases Apple lues par
   `applemeta` sont copiées dans le cache (`storage.SourceDBCopy`). Aucune suppression de photo
   n'est jamais proposée, même pour les doublons.
   - **Seule exception, le mode WRITE de la V5** (décision de l'auteur du 29/12/2026, § 8.12).
     Seul le paquet `iphotorlib/ecriture/` peut modifier un fichier photographique, et seulement :
     - les coordonnées GPS (latitude, longitude, références ; altitude sur demande ;
       `GPSVersionID` si la photo n'avait pas de bloc GPS) ;
     - d'**un JPEG reconnu par son contenu**, **ouvert par *Explorer un dossier***, choisi par
       l'utilisateur, sous la racine ouverte ;
     - sans lien symbolique ni lien physique, appartenant à l'utilisateur ;
     - **hors de toute bibliothèque iPhoto / Photos / Aperture**, repérée en remontant tous les
       parents ;
     - après prévisualisation et confirmation explicite, et après une **sauvegarde complète
       vérifiée** (SHA-256) dans un dossier de sauvegarde choisi pour ce disque ;
     - avec vérification après écriture et restauration exacte possible.

     L'interface ne fait que transmettre une demande : le service refait tous ses contrôles.
     Tout le reste d'iphotor, y compris les garde-fous ci-dessus, est inchangé et reste en
     lecture seule. Les bibliothèques Apple et leurs bases ne sont jamais modifiées.
     *État depuis la 5.0.0 (30/12/2026)* : écriture, sauvegardes, vérification, historique, reprise
     et restauration faits et testés (`tests/test_write_gps.py`, `tests/test_gui_write.py`, suites
     GPX) ; JPEG seulement, Linux seulement (refus `PLATEFORME` ailleurs).
2. **Caches hors bibliothèque :** `~/.cache/photoexplorer_iphoto/bibliotheques/<nom>-<empreinte>/`,
   un dossier par bibliothèque, et `…/dossiers/thumbs/` pour les dossiers explorés ; aussi
   `…/dossiers/instantanes/` (liste des images de chaque dossier ouvert : changements et historique
   des dossiers), `…/dossiers/metadata.sqlite3`, `…/lieux/lieux.sqlite3` (GeoNames) et `…/tuiles/`
   (OpenStreetMap) et `…/wikipedia/wikipedia.json` (textes Wikipédia relus). Si le
   dossier exploré contient le cache, les vignettes ne sont pas enregistrées. Les préférences
   sont dans `~/.config/iphotor/config.json`. Les favoris et les tags, qui sont des données de
   l'utilisateur et non un cache, sont dans `~/.local/share/iphotor/annotations.sqlite3` ; les
   albums virtuels, albums intelligents et recherches enregistrées dans `collections.sqlite3`
   (même dossier, schéma versionné, sauvegarde `*.bak-v<N>` avant migration). L'index des
   métadonnées (`metadata.sqlite3`) est un cache, dans le dossier de la bibliothèque.
   V4 : carnets de voyages et catalogues dans `~/.local/share/iphotor/projets.sqlite3` (données de
   l'utilisateur, versionnées) ; index visuel `visuel.sqlite3` dans le dossier de cache de la
   bibliothèque, ou `…/dossiers/visuel.sqlite3` ; modèle DINOv2 dans `…/modeles/`.
3. **Pile technique :** Python 3, Tkinter/ttk, Pillow, plistlib, sqlite3. GdkPixbuf est
   facultatif, pour le HEIC et le presse-papiers. Aucun serveur. Connexions réseau : seulement
   les tuiles du fond de carte (`tile.openstreetmap.org`, depuis la 2.9.2, demandé par l'auteur,
   désactivable par la case de la carte ou le réglage `map_tiles`) et le téléchargement de GeoNames
   (`download.geonames.org`, 2.12, sur confirmation, une fois ; depuis le 01/01/2027, une seconde fois
   si l'auteur accepte « Mettre à jour la liste des villes… », même fichier) ; V4 : téléchargement du modèle DINOv2
   (`huggingface.co`, `onnx-community/dinov2-small`, 24 Mo, SHA-256 vérifiée, sur demande, une fois).
   4.1.3 : recherche Wikipédia (`fr.wikipedia.org`) sur confirmation du nom saisi, avec cache
   local après relecture. Hors cette demande explicite, aucune photo, aucun nom de fichier ni donnée
   personnelle ne sont envoyés ; cette demande n'envoie que le nom de lieu saisi. La zone regardée sur
   la carte est connue du serveur de tuiles. **Pas de géocodage en ligne** : Nominatim a été écarté
   par l'auteur le 29/12 (politique d'usage) ; la recherche de villes de la V5 est hors ligne.
4. **Fichiers :** `iphotor.py` (existant et interface) et le paquet `iphotorlib/` (logique des
   fonctions 2.0, sans Tkinter, testable seul ; installé dans `/usr/share/iphotor/`).
5. **Interface et messages en français.**
6. **Robustesse :** une photo manquante ou illisible ne doit jamais arrêter l'application.
7. **Confidentialité :** le dépôt ne contient aucune donnée personnelle. Pas de nom de
   bibliothèque réelle, de nom d'album ni de chemin de disque. Les exemples restent génériques.
8. **Règles ajoutées par le cahier des charges V4** (`reports/v4/CAHIER_DES_CHARGES_V4.md`) :
   aucune fonction ne modifie les bibliothèques, les dossiers, les originaux, **les métadonnées
   intégrées** ni les fichiers annexes ; tout export produit **un nouveau fichier** dans un
   emplacement choisi ; jamais de légende, tag, coordonnée ou métadonnée ajoutée à un original ;
   aucun compte, aucun serveur, aucune photo transmise ; recherche visuelle entièrement locale et
   facultative ; pas de nouveau design system parallèle ; pas de réécriture sans justification ; ne pas
   publier une attribution de copyright non vérifiée ; ne pas annoncer d'archive Windows avant
   qu'elle soit construite **et** essayée ; jeu de démonstration sans photo privée ; ne jamais annoncer
   une fonction terminée sans preuve ; ne pas supprimer ni affaiblir un test ; jamais de capture
   fabriquée.

## 3. Format iPhoto (AlbumData.xml)

Une bibliothèque iPhoto 9.x contient `AlbumData.xml` (plist XML), ainsi que `Masters/`
(originaux), `Previews/` (versions développées), `Thumbnails/` et `Database/` (bases
internes, non utilisées). Le XML peut dépasser 100 Mo. `plistlib` le lit en une dizaine de
secondes, une seule fois grâce à l'index.

### Clés principales

- **`Archive Path`** : chemin macOS de la bibliothèque (`/Volumes/<disque>/<bibliothèque>`),
  utilisé pour convertir les chemins vers Linux.
- **`List of Albums`** : albums de tous types, avec `AlbumId`, `AlbumName`, `Album Type`,
  `Parent`, `KeyList`/`KeyListString`, `PhotoCount` et `GUID`.
- **`List of Rolls`** : événements, avec `RollID`, `ProjectUuid`, `RollName` et `KeyList`.
- **`Master Image List`** : photos, avec `Caption`, `Comment`, `Rating`, `Roll`, `ImagePath`,
  `OriginalPath`, `ThumbPath`, `MediaType` et les dates `…AsTimerInterval`.

### Types d'albums (`Album Type`)

| Type            | Traitement dans iphotor                               |
|-----------------|-------------------------------------------------------|
| `Regular`       | album consultable (`KIND_ALBUM`)                      |
| `Event`         | événement (`KIND_EVENT`), section « Événements »      |
| `Folder`        | dossier d'albums (`KIND_FOLDER`), rangé sous « Albums » depuis la 2.6 (avant : section « Dossiers ») |
| `Smart`         | album intelligent : liste figée telle qu'exportée     |
| `99`            | « Photos » = toutes les photos (`KIND_ALL`)           |
| `Flagged`, `Special Month`, … | albums spéciaux                         |

### Points non évidents

- **Événements et Rolls :** l'`AlbumId` d'un album `Event` est **différent** du `RollID`
  correspondant, et le champ `Roll` des photos pointe sur `RollID`. La correspondance fiable
  est **`Event.GUID` = `Roll.ProjectUuid`**.
- **Dossiers :** un `Folder` a sa propre `KeyList`, qui agrège les photos de ses sous-albums.
  Elle contient souvent des **clés obsolètes** (photos supprimées depuis), qu'il faut ignorer.
- **Parents :** `Parent` pointe vers un `Folder`. Les dossiers peuvent s'imbriquer sur
  plusieurs niveaux. Les événements n'ont pas de parent.
- **Homonymes :** plusieurs albums peuvent porter le même nom, y compris dans le même dossier.
  L'identité d'un album repose donc **toujours sur `AlbumId`**. Dans l'interface, les homonymes
  sont distingués par la date et l'heure de leur première photo.
- **Chemins :**
  - `ImagePath` pointe vers `Masters/`, ou vers `Previews/` quand la photo a été développée
    (elle a alors un `OriginalPath`).
  - Pour les RAW, `ImagePath` est le JPEG de `Previews`, et c'est lui qui est affiché.
  - Les vidéos ont un `ThumbPath` en JPEG.
- **Dates :** `DateAsTimerInterval` est exprimé en secondes depuis le 2001-01-01, en heure
  locale de la prise de vue.
- **Caption :** souvent identique pour toute une série, ou égale au nom de fichier sans
  extension. Dans ce dernier cas, c'est le nom de fichier qui est affiché.
- **Extension :** une bibliothèque iPhoto peut porter l'extension `.photolibrary` tout en
  gardant cette structure.

## 4. Format Photos 1 à 4 (macOS 10.10 à 10.14)

Le schéma n'est pas documenté par Apple ; le projet libre `osxphotos` est une bonne référence.

- **Base :** `database/photos.db` (schémas récents) ou `database/Library.apdb` (premiers
  schémas). Ce sont des tables `RK*` héritées d'Aperture. Photos 5 et suivantes utilisent
  `database/Photos.sqlite` (Core Data), un format entièrement différent, lu par `iphotorlib/photos5.py` (version détectée, voir § 1).
- **Journal WAL :** `photos.db-wal` peut contenir des écritures pas encore reportées dans la
  base, que le mode `immutable=1` ignorerait. La base et son journal sont donc **copiés dans
  le cache**, lus depuis la copie, puis la copie est supprimée.
- **Correspondances :**
  - `RKVersion` est la photo telle que vue dans Photos (une ligne par photo). `RKMaster` est
    le fichier original, relié par `RKVersion.masterId`.
  - `RKVersion.name` sert de légende, et `extendedDescription` de commentaire (souvent des
    espaces seuls).
  - `imageDate` est en UTC ; on lui ajoute `imageTimeZoneOffsetSeconds` pour obtenir l'heure locale.
  - Les photos affichées sont celles avec `isInTrash = 0` et `showInLibrary = 1`. `type = 8`
    désigne une vidéo.
- **Albums et dossiers :**
  - Albums utilisateur : `RKAlbum` avec `albumSubclass = 3`, `albumType = 1` et `isMagic = 0`.
    Le type 8 correspond à un diaporama, le type 9 à un projet. Le contenu est dans
    `RKAlbumVersion`, et l'ordre dans `RKCustomSortOrder`.
  - Dossiers : `RKFolder` avec `isMagic = 0` et `folderType = 1`. La hiérarchie passe par
    `parentFolderUuid`. `TopLevelAlbums` est la racine.
  - Les identifiants `RKFolder`, `RKMoment` et `RKAlbum` sont numérotés séparément : dans
    l'index, on leur ajoute 10 000 000 (dossiers), 20 000 000 (moments) ou 30 000 000 (spéciaux).
  - Les photos favorites (`isFavorite`) forment l'album spécial « Favoris ».
- **Moments :** la table `RKMoment` joue le rôle des événements. Le lieu est dans
  `reverseLocationData` (bplist : `compoundNames.sortedNames`), mais il est souvent vide. Les
  moments d'un même jour portant le même nom sont fusionnés.
- **Fichiers générés par Photos** (le chemin dérive de l'identifiant `id`) :
  - Miniatures : `resources/proxies/derivatives/{(id>>8)&255:02x}/{(id>>16)&255:02x}/{id:x}/{adjustmentUuid}_thumb_{id:x}.jpg`.
  - Rendus pleine taille : `resources/media/{version|master}/…/fullsizeoutput_{rid:x}.jpeg`,
    où `rid` est le `modelId` de `RKModelResource` (`resourceType = 4`, `attachedModelType`
    vaut 2 pour une version retouchée, 1 pour un original RAW).
  - Les premiers schémas n'ont ni `derivatives` ni `RKModelResource`. Les miniatures sont
    alors générées depuis les originaux. Pour les RAW, on utilise l'aperçu JPEG intégré.
  - Dans ces premiers schémas, les fichiers `Previews/…/<uuid de version>/…jpg` servent
    notamment d'images de couverture des vidéos.
- **Fichiers référencés :** un original avec `fileIsReference = 1` se trouve hors de la
  bibliothèque, sur le Mac d'origine. On affiche à la place le rendu JPEG ou la miniature.

## 5. Formats d'image

- **HEIC :** décodé par GdkPixbuf avec le chargeur `heif-gdk-pixbuf`, aucun paquet Debian ne
  fournissant le module `pillow-heif`.
- **RAW au format TIFF** (CR2, NEF, ARW, DNG, PEF, SRW) : l'aperçu JPEG pleine taille intégré
  est extrait. Les répertoires TIFF (IFD et SubIFD) sont parcourus, et seul un JPEG décodable
  est retenu (baseline ou progressif ; le JPEG sans perte des données RAW est écarté).
  L'orientation EXIF du RAW est ensuite appliquée.
- **Disques HFS+ sous Linux :** certains dossiers peuvent renvoyer des erreurs d'entrée/sortie
  (limite du pilote `hfsplus`). Toutes les vérifications d'existence tolèrent ces erreurs, et
  un autre fichier de la photo prend le relais.

## 6. Architecture

```
iphotor.py
├── LibraryManager   format de la bibliothèque, chemins macOS → Linux, existence (NFC/NFD), choix du fichier affichable
├── XMLParser        bibliothèques iPhoto : plistlib → dictionnaires normalisés (champs absents tolérés)
├── PhotosDBParser   bibliothèques Photos 1 à 4 (tables RK*) → mêmes dictionnaires que XMLParser
├── CacheManager     construction de l'index SQLite, validité (taille + date des fichiers source), cache des vignettes
│                    (un dossier par bibliothèque : library_cache_dir())
├── Settings         préférences ~/.config/iphotor/config.json (dernière bibliothèque, récentes)
├── find_libraries() détection des bibliothèques sur les disques (profondeur et durée limitées)
├── AlbumManager     albums, dossiers, événements, chemins parents, recherche par nom
├── PhotoManager     requêtes paginées par vue (toutes, album, année, recherche)
├── ThumbnailLoader  4 threads : cache local → miniature de la bibliothèque → image ; résultats via une queue
├── OfflineThumbPreparer  (2.7) vignettes de toute la bibliothèque en arrière-plan, pour la consultation hors ligne
├── load_pil_image() JPEG/PNG/… (Pillow), HEIC (GdkPixbuf), RAW (aperçu intégré)
├── PALETTES/COLORS  design system : palettes claire et sombre ; COLORS = palette courante, modifiée en place
├── Theme            styles ttk (clam) + éléments arrondis (images Pillow, regénérées par paste au changement de thème)
├── Icons            icônes au trait dessinées par draw_icon() (grille 24, suréchantillonnage), cache de PhotoImage
├── PhotoViewer      fenêtre de visualisation (chargement dans un thread, redimensionnement)
├── LibraryDialog    fenêtre « Ouvrir une bibliothèque » (récentes, détectées, parcourir)
├── FolderScanner    mode dossier : recherche des images (os.scandir, thread, annulable, erreurs tolérées)
├── FolderBrowser    mode dossier : filtre (sous-dossier, nom), tri ; même interface que PhotoManager
├── FolderLibrary    mode dossier : équivalent de LibraryManager (fichier affichable, garde-fou d'écriture)
├── FolderThumbCache mode dossier : vignettes dans …/dossiers/thumbs/, clé = chemin + taille + date
├── Annotations      favoris et tags (annotations.sqlite3) ; clé = (portée, GUID) pour une bibliothèque,
│                    (« fichiers », chemin absolu) pour un dossier exploré : photo_scope_key()
├── read_exif()      EXIF via Pillow (IFD0, Exif, GPS), repli sur exiftool (HEIC) ; résumé en français
├── copy_png_to_clipboard()  image → presse-papiers : wl-copy, xclip, ou processus GTK auxiliaire
├── CopyTask         copie dans un thread : résolution des fichiers, espace libre, noms uniques, annulation
├── TagDialog, ExifDialog, CopyDialog, CopyProgress   fenêtres des nouvelles actions
├── MainWindow       arborescence + grille sur un Canvas + recherche + pagination + changement de bibliothèque
│                    + barre des modes (set_mode sauvegarde et restaure l'état de chaque mode)
├── CollectionBrowser, CollectionLibrary   source « Collections » (albums virtuels), sur le modèle du mode dossier
├── load_history(), HistoryBrowser, HistoryLibrary, HistoryThumbCache
│                    (2.16) historique des bibliothèques : index du cache réunis ; vignettes du cache d'origine
├── load_folder_history(), FolderHistoryBrowser, FolderHistoryLibrary, FolderHistoryThumbCache
│                    (2.17) historique des dossiers : instantanés réunis ; Photo fabriquées à l'affichage
├── TaskDialog, AdvancedSearchDialog, ExportDialog, StatsWindow, DuplicatesWindow, CompareWindow,
│   GeoWindow, SlideshowWindow, InfoDialog   fenêtres de la version 2
│   (StatsWindow refaite en 2.10 ; GeoWindow refaite en 2.9.2, puis photos proches, lieux, itinéraire)
├── CloudCanvas, NuagesWindow   (2.9) nuages de mots-clés et de commentaires
├── ThumbFeeder      (2.9.2) vignettes de la carte, dans un fil (cache puis fichier si le disque est branché)
├── Tooltip          info-bulles
├── StudioWindow     (V4) modèle commun des fenêtres secondaires : en-tête (icône, titre, sous-titre, actions),
│                    corps, pied (aide, actions), Échap, taille mémorisée (`window_sizes`)
├── ExifExplorerWindow  (V4) explorateur EXIF
├── VoyageWindow, NewVoyageDialog, CarnetFromMapDialog   (V4) carnets de voyages, création depuis la carte
├── CatalogueWindow, NewCatalogueDialog   (V4) catalogues
├── VisualWindow     (V4) recherche visuelle (index, modèle, recherche, résultats)
├── SettingsWindow   (V3) réglages (Ctrl+,)
├── HomePage         page d'accueil (2.5) : Canvas défilant, cartes rounded_image en cache, boutons ttk
│                    (create_window), redessinée à la largeur et au thème ; actions = MainWindow.home_action()
└── verify()         contrôle de cohérence en ligne de commande (--verifier)

iphotorlib/          logique de la version 2 (aucune dépendance à Tkinter)
├── storage          emplacements, garde-fou d'écriture, copie des bases sources, migrations
├── metadata         index des métadonnées incrémental (EXIF, dimensions, GPS, empreintes)
├── search           critères multicritère → SQL (index + metadata attachée ; table mémoire en mode dossier)
├── timeline         agrégation année / mois / jour
├── collections      albums virtuels, intelligents, recherches enregistrées
├── duplicates       SHA-256, pHash, regroupement multi-index + fenêtre temporelle
├── photos5          Photos 5 à 10 (Photos.sqlite) : version et tables Core Data détectées, base copiée dans le cache
├── stats          (refait en 2.10) facettes, marques globales (doublons, rafales, RAW + JPEG), graphiques, export
├── export (CSV/JSON, motifs de noms, galerie HTML), geo (points, distances), applemeta, deps
├── folders        instantanés des dossiers (signature, comparaison, save_snapshot, iter_snapshots en 2.17)
├── osutil         (2.5) tout ce qui dépend du système (Linux / Windows), lecteur vidéo (2.8)
├── nuages         (2.9) base des nuages (nuages.sqlite3), découpage en mots, mots outils
├── tiles          (2.9.2) tuiles OpenStreetMap : Web Mercator, TileStore (2 fils, cache, échecs mis de côté)
├── lieux          (2.12) GeoNames : téléchargement, lieux.sqlite3, Gazetteer (ville la plus proche), pays en français
├── wikipedia      (4.1.3) API française sur confirmation, extrait court, cache JSON relu
├── design         (V3) Photo Library Studio Design System : palettes, typographie, espacements, rayons, contraste
├── accueil          contenu de la page d'accueil (textes, familles, formats, garanties) ; assets/ : captures
├── exifexplorer   (V4) couverture, répartition, évolution par année, comparaison (sur les enregistrements des statistiques)
├── voyage         (V4) journées (numéro selon le calendrier), arrêts (50 m / 30 min, partagé avec la carte), distances, ligne EXIF
├── projets        (V4) projets.sqlite3 : voyages, photos, journées ; catalogues
├── cartefixe      (V4) carte figée composée des seules tuiles en cache (aucun téléchargement), attribution OSM ;
│                  4.1 : view / coverage / fond sans tracé (route=False) / zoom imposé ; 4.1.1 : upscale=True
│                  (tuile absente → partie agrandie d'une tuile moins détaillée, _ancestor / _upscaled, au plus
│                  UPSCALE_DOWN = 4 niveaux), point_map (mini-carte d'un point + encart zoom 7)
├── video          (4.1) export vidéo : Plan / Segment (title, overview, daytitle, daymap, leg, photo, route, end),
│                  make_plan(days, opts, title, place_name, exclude, intro, wiki), Renderer (composition, 2 fils de
│                  préparation), render_video (ffmpeg par tube, libx264 8 fils, fichier .partiel), find_ffmpeg
├── parcours       (4.1.1) parcours de la carte en GPX 1.1, KML 2.2 ou KMZ ; write() : garde-fou, fichier temporaire
├── documents/     (V4) moteur de documents sans dépendance :
│   ├── modele     Document → Section → Block (A4 portrait / paysage, pied, numéros, page « photo »)
│   ├── images     copies réduites redressées, sans aucune métadonnée
│   ├── html, odt, docx   écrivains (bibliothèque standard) ; pdf : conversion de l'ODT par LibreOffice
│   ├── sortie     export commun (dossier de travail, copies, cartes, format)
│   └── carnet, catalogue   voyage → Document ; 6 modèles de catalogue, 13 champs
└── visuel         (V4) recherche visuelle : empreinte 153 valeurs (Pillow), DINOv2 (onnxruntime), VisualIndex,
                   build reprenable, search (numpy ou Python pur), pourcentage relatif à la médiane
```

Tests : `tests/run_tests.sh` (unitaires `test_lib.py`, `test_core.py`, `test_osutil.py`,
`test_photos_versions.py`, `test_design.py` (V3), `test_v4.py`, `test_carnets.py`, `test_catalogues.py`,
`test_visuel.py` (V4), `test_video.py` (4.1, 27 tests), `test_parcours.py` (4.1.1) ; interface
`test_gui_v4.py` (V4), `test_gui_video.py` (4.1) ; mesures `mesure_video.py` (4.1) ; banc de fermeture `fermeture_gui.py` (V4) ; démonstrations `demo_carnets.py`,
`demo_catalogues.py`, `demo_visuel.py`, mesures `mesure_visuel.py` (V4) ; interface `regression_gui.py` (1.x), `test_gui_v2.py` (2.0), `test_gui_21.py`
(2.1 à 2.4, Photos 5+), `test_accueil.py` (2.5) ; mesures `perf.py` / `perf_gui.py` ; banc d'essai
`gui_harness.py` / `helpers.py` ; données générées par `fixtures.py`). Le workflow Windows lance les
mêmes suites sous Windows.

Autres dossiers : `packaging/` (`build-deb.sh`, `build_windows.py`, `iphotor.desktop`, `iphotor.svg`),
`.github/workflows/windows.yml`, `docs/` (guides, rapports, captures), `video/` (tutoriel, § 1).

### Règles de conception

- **Threads :** Tk n'est manipulé **que** dans le thread principal. Les threads de travail
  produisent des images PIL déposées dans une `queue.Queue`, que le thread principal vide via
  `after()`. Chaque page porte un numéro de *génération* : les résultats d'une page qui n'est
  plus affichée sont ignorés.
- **SQLite :** une connexion par thread. L'indexation écrit dans `index.sqlite3.tmp`, puis
  le fichier est renommé de façon atomique (`os.replace`).
- **Dénormalisation :** `photos.event_name` est stocké directement. Une jointure vers
  `albums` sans index rendait l'affichage d'une page plus de mille fois plus lent.
- **Chemins dans l'index :** pour iPhoto, ce sont les chemins macOS d'origine, convertis à
  l'affichage. Pour Photos, ce sont des chemins relatifs à la racine de la bibliothèque.
- **Mémoire :** au plus 100 vignettes et une seule image en grand. Le décodage JPEG est
  réduit avec `Image.draft()`.
- **Mode dossier :** il réutilise la grille, `ThumbnailLoader` et `PhotoViewer` par
  *duck typing* : `FolderBrowser` remplace `PhotoManager`, `FolderLibrary` remplace
  `LibraryManager` et `FolderThumbCache` remplace `CacheManager`. Les images sont des objets
  `Photo` avec `source = "folder"`. Changer de mode échange ces objets (`_MODE_ATTRS`), sans
  rien recharger. Les noms de fichiers qui ne sont pas de l'UTF-8 valide passent par
  `safe_text()` pour l'affichage, et le vrai chemin est conservé pour la lecture.
- **Favoris et tags :** une vue `View("keys", keys=…)` sélectionne les photos par GUID
  (`json_each`) ; en mode dossier, `FolderBrowser.only` filtre par chemin. Les entrées
  « Mes favoris » et « Tags » de l'arborescence sont recréées après chaque modification
  (`_refresh_annotations_tree`), sans recharger la vue courante sauf si c'est l'une d'elles.
- **Presse-papiers :** Tk ne sait copier que du texte. L'image est convertie en PNG, puis
  confiée à `wl-copy` ou `xclip`, sinon à un petit processus Python/GTK (X11, donc aussi
  XWayland) qui garde l'image jusqu'à ce qu'une autre application prenne le presse-papiers.
- **Design system :** aucune couleur en dur dans les widgets : tout passe par `COLORS`
  (jamais en valeur par défaut d'un paramètre, évaluée une seule fois). Les éléments ttk sont
  des images créées une fois (`element_create`) puis repeintes avec `PhotoImage.paste()` lors
  d'un changement de thème ; les icônes aussi (`Icons.refresh`). Les images composées de la
  grille (cartes, badges) passent par `MainWindow._custom()`.
- **Grille :** les cartes, le fond des miniatures et les badges sont des images partagées
  (une par état), ce qui garde le dessin d'une page rapide. Les coins arrondis des miniatures
  sont appliqués dans le thread Tk à la création du PhotoImage (masque mis en cache par taille).
  Le dessin des 100 cartes prend environ 35 ms.
- **Frames ttk :** l'option `padding` d'un style n'est pas appliquée aux `ttk.Frame` ; la passer
  au widget (sinon les enfants recouvrent le fond arrondi).
- **Page d'accueil :** elle remplace `body_pane` (et masque la barre d'outils) sans rien recharger.
  Tout ce qui affiche quelque chose dans l'explorateur appelle `leave_home()` (`set_mode`,
  `switch_library`, `open_folder`, `do_search`, `_select_tree_entry`, `show_ids`, `show_keys_in_grid`) ;
  le chargement initial de la bibliothèque, lui, ne la quitte pas. Une clé d'action du contenu sans
  méthode dans `home_action()` n'affiche aucun lien. Affichée au démarrage seulement si `main()` le
  demande (premier lancement ou réglage `home_startup`) : le banc d'essai des tests n'est pas concerné.
- **Panneau gauche (2.6) :** identifiants des lignes de l'arborescence de la bibliothèque :

  | iid | Ligne | Vue (`_on_tree_select`) |
  |---|---|---|
  | `all` | Toutes les photos | `View("all")` ; enfant provisoire `all:lazy` remplacé au premier dépliage |
  | `ty:<année>`, `tm:<année>:<mois>` | année, mois | `View("date")` par `_branch_view` (bornes `timeline._bounds`) |
  | `tu` | Sans date | `View("ids")` des photos sans date exploitable |
  | `sec:albums`, `a:<id>:tree`, `a:<id>:flat` | Albums, dossier d'albums, album | `View("album")` ; les iid `a:N:flat` des albums n'ont pas changé (tests, vidéo) |
  | `sec:events`, `y:<année>`, `a:<id>:ev` | Événements | inchangé |
  | `sec:folders`, `d:<n>` | Dossiers du disque | `View("ids", query=chemin)` ; `_disk_nodes[iid]` = morceaux du chemin, `_disk_dirs` = {morceaux : ids} |

  `_on_tree_click` (relâchement du bouton, `tree` et `ftree`) bascule l'ouverture d'une ligne qui a des
  enfants, sauf la flèche (gérée par Tk), `search` et la racine `f:` du mode dossier. `_accordion_open`
  (aussi sur `<<TreeviewOpen>>`, donc flèche et clavier) remplit `all`, referme les voisines (sauf
  `search` et `f:`) et, pour les dossiers du disque, ouvre d'un coup une suite de dossiers uniques.
  La sélection, elle, passe toujours par `<<TreeviewSelect>>`. `_copy_spec` et `_on_tree_menu`
  connaissent `ty:`, `tm:`, `tu` et `d:` (un dossier du disque est copié avec ses sous-dossiers).
  Albums : `add_children` trie dossiers puis albums par nom (`normalize_text`) ; un album dont le
  parent est inattendu est ajouté à la racine de *Albums* pour ne jamais être perdu.
- **Historiques (2.16, 2.17) :** vues `View("history", year=…, query="lib" | "dir")` du mode
  Collections. `open_history(year, reload, kind)` charge une fois par session (`_history`,
  `_fhistory`, dans un `TaskDialog`), puis `_enter_history(kind, h)` remplace bibliothèque, cache et
  chargeur par ceux de l'historique (`_hist_parts`, `_fhist_parts`, créés à la première ouverture) et
  garde ceux des albums virtuels dans `_coll_parts` ; `_leave_history` les remet. `_history` est remis
  à zéro au changement de bibliothèque, `_fhistory` après chaque analyse de dossier. Panneau
  *Collections* : iid `hist`, `hist:<année>`, `hist:0` (sans date), `fhist`, `fhist:<année>`,
  `fhist:0`. Clic : `_history_click` (bibliothèque : `LibraryManager(racine).is_available()` ;
  dossier : `os.path.isfile`), `open_history_library`, `open_history_folder`. `FolderHistoryBrowser`
  n'a volontairement pas d'attribut `photos` : analyse des métadonnées et statistiques ignorent cette vue.
- **Menus contextuels (2.15.1) :** jamais de `grab_release()` après `tk_popup` (sous X11 il empêche
  la fermeture du menu au clic extérieur). `_popup_under(menu, widget)` = `tk_popup`.
- **Widgets Tk du panneau :** `_apply_tk_colors` recolore les `tk.Frame` avec la couleur des
  séparateurs ; marquer `_panel = True` ceux qui doivent garder la couleur du panneau.
- **Version du schéma :** `INDEX_SCHEMA_VERSION`. À incrémenter à chaque modification du
  schéma, ce qui force la reconstruction de l'index.

## 7. Ordres de grandeur (Debian 13, disque USB)

| Opération                                          | Durée       |
|----------------------------------------------------|-------------|
| Lecture d'un AlbumData.xml d'environ 100 Mo        | ≈ 10 s      |
| Index d'une bibliothèque d'environ 100 000 photos  | ≈ 15 s      |
| Index d'une bibliothèque de quelques milliers de photos | < 1 s  |
| Page de 100 photos (requête)                       | < 0,1 s     |
| Recherche dans toute la photothèque                | ≈ 0,3 s     |
| 100 vignettes, cache vide                          | quelques s  |
| 100 vignettes depuis le cache local                | ≈ 0,1 s     |
| Historique des dossiers : 6 instantanés, 495 904 images (60 Mo de JSON) | 1,4 s, pic ≈ 300 Mo |
| Historique des bibliothèques : 7 index, 95 665 photos | quelques s (non mesuré) |
| Vignettes hors ligne : ≈ 15 Ko par photo           | ≈ 1,3 Go pour 85 000 photos |
| Base GeoNames (`lieux.sqlite3`), version 1         | ≈ 8 Mo      |
| Base GeoNames version 2 (avec 289 895 autres noms) : construction | 17 Mo, ≈ 2,7 s |
| Recherche d'une ville (« venise »), base version 2 | ≈ 25 ms (≈ 0,5 s la première fois) |

<a id="reste-a-faire"></a>

## 8. Reste à faire (état au 1er janvier 2027 au soir : 5.0.0 publiée, 5.0.1 prévue le 02/01)

> **📌 Pour reprendre (02/01/2027) — à lire en premier**
>
> **Où en est le dépôt (01/01/2027 au soir)**
> - `main` = `origin/main` après le commit de documentation de ce soir ; dernière étiquette `v5.0.0`
>   (sur `736dc3b`) ; `APP_VERSION = "5.0.0"` dans `iphotor.py`.
> - Commité et poussé **mais pas publié** : `193807c`, recherche de villes par leurs autres noms
>   (CHANGELOG, section `## [Non publié] — … (prévue pour la 5.0.1)` ; détail au § 8.12).
> - Paquet d'essai `dist/iphotor_5.0.0+villes1_all.deb` (783 216 octets, identique au dépôt :
>   49 modules) : installé et essayé par l'auteur le 01/01 (« J'ai essayé, commite »). `dist/` n'est
>   pas suivi par git.
> - Base des villes de l'auteur (`~/.cache/photoexplorer_iphoto/lieux/lieux.sqlite3`) : version 1
>   (8 Mo) avant l'essai ; passée en version 2 seulement s'il a accepté « Mettre à jour la liste des
>   villes… » pendant l'essai (non consigné, sans importance pour la publication).
> - Liste GeoNames réelle téléchargée le 01/01 avec l'accord de l'auteur dans le dossier temporaire de
>   la session (`cities1000.zip`, 11 136 118 octets) : **perdue à l'extinction**, à ne pas
>   considérer comme disponible.
> - **CI Windows du 01/01 sur `193807c` en échec** (run 53184537107) : `test_gui_v2`, 66/67,
>   contrôle « aucune erreur Tk pendant les parcours » : `TypeError: StudioWindow.__init__.<locals>.
>   <lambda>() missing 1 required positional argument: 'e'`, entre la comparaison de deux photos et
>   le diagnostic. Les trois `lambda e:` du constructeur de `StudioWindow` (`<Configure>` du
>   sous-titre, `<Escape>`, `<Configure>` du pied) n'ont pas changé depuis la 5.0.0, dont la CI
>   (`main` et `v5.0.0`, 30/12) réussissait, et `193807c` ne touche pas ce code : **probablement
>   intermittent** (comme l'échec de `test_gui_v2` sous Windows le 25/12, § 8.11 point 13, et A35).
>   La CI du push de ce soir dira s'il revient.
>
> **Ce qu'il faut faire le 02/01 : la 5.0.1** (demande de l'auteur : « la 5.0.1 c'est pour
> demain »). Chaque point d'arrêt (commit, push, étiquette, release) attend le mot de l'auteur,
> comme toujours.
> 1. **CI Windows** : lire le résultat du run du push du 01/01 au soir (`gh run list --limit 3`).
>    Réussi → l'échec du 01/01 était intermittent, le noter. Échoué sur la même erreur → chercher
>    qui appelle une de ces `lambda` sans argument (un `bind` dont le script est rappelé à la main,
>    `event_generate` pendant la destruction, `after`) ; corriger dans le code, **jamais en
>    affaiblissant le test**.
> 2. **Suite complète** `tests/run_tests.sh` (écrans virtuels Xephyr ; elle renvoie toujours 0 :
>    lire chaque ligne, A37). Pas relancée en entier depuis la 5.0.0. Attendu : tout réussi, dont
>    `test_lieux` 11/11 (nouveau) et `test_gui_write` 56/56.
> 3. **Préparer la 5.0.1** (sur l'accord de l'auteur, comme « Prépare la 5.0.0 ») :
>    - `APP_VERSION = "5.0.1"` dans `iphotor.py` ;
>    - CHANGELOG : `## [Non publié] — …` devient `## [5.0.1] — 2027-01-02 — recherche de villes par
>      leurs autres noms`, avec une ligne « Publiée le … » et le SHA-256 une fois connus ; retirer
>      « prévue pour la 5.0.1 » et la ligne sur la CI si elle est réglée ;
>    - README : badge `version-5.0.1` ; encadré « Version actuelle » ; section `v501` (« prévue » →
>      « publiée », lien de release) ; puce « Villes par leurs autres noms » ; lignes « Paquet
>      Debian », « Recherche de villes » et « Prochaines étapes » de l'état du projet ; « releases
>      2.5.0 à 5.0.1 » de l'avertissement Windows ; ligne `test_lieux` du tableau des tests ;
>    - `docs/guide-fonctionnalites.md` : rien à changer (déjà décrit, sans numéro) ; vérifier ;
>    - `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md` § 11 et § 12 : « un nom par ville (pas
>      de noms français alternatifs) » et « Noms alternatifs de GeoNames » ne sont plus vrais ;
>      ajouter une ligne datée plutôt que réécrire le rapport de la 5.0.0 ;
>    - `packaging/build-deb.sh` : paragraphe de la description si l'auteur le souhaite (facultatif) ;
>    - ici : ligne 5.0.1 du tableau historique, titre du § 8, ce bloc, § 8.0, § 8.12 ;
>    - `sh packaging/build-deb.sh` → `dist/iphotor_5.0.1_all.deb` ; vérifier `dpkg-deb -f … Version`,
>      modules identiques au dépôt, `sha256sum` ; `python3 iphotor.py --diagnostic` ou diagnostic du
>      paquet : « iphotor 5.0.1 ».
> 4. **« Commite »** (message du genre « Version 5.0.1 : recherche de villes par leurs autres
>    noms »), puis **« Pousse »** : deux demandes séparées.
> 5. **« Publie »** : `git tag -a v5.0.1 -m "iphotor 5.0.1"` sur le commit de préparation, `git push
>    origin v5.0.1`, `gh release create v5.0.1 dist/iphotor_5.0.1_all.deb` avec des notes en
>    français (Nouveautés, Installation — `sudo apt install ./iphotor_5.0.1_all.deb`, mise à jour
>    de la liste des villes proposée dans la fenêtre —, Problèmes connus, SHA-256). **`.deb` seul,
>    pas d'archive Windows** (jamais annoncée tant qu'elle n'a pas été essayée à la main). Vérifier
>    la release (dernière, ni brouillon ni préversion ; champs `gh release view --json
>    tagName,isDraft,isPrerelease,assets`) et le SHA-256 après téléchargement.
> 6. Documentation « 5.0.1 publiée » (CHANGELOG, README, ici), puis commit et push sur demande ;
>    mémoire de l'assistant à jour.
>
> **Ensuite, tout ce qui reste (détail dans les sections indiquées ; rien n'est commencé)**
> - **Essais de l'auteur** : géolocalisation par un **parcours GPX réel** sur ses photos (copie d'un
>   petit dossier d'abord) ; versions 2.7 à 2.17 marquées « pas essayé » (§ 8.0) ; historique des
>   dossiers (2.17) ; recherche visuelle DINOv2 sur ses 83 000 photos (ses retours passent avant
>   toute autre évolution).
> - **Tests** (§ 8.2, § 8.3, § 8.11) : suites d'interface des 4.1.1 à 4.1.5 ; tests des fonctions
>   2.6 à 2.17 ; réécrire `test_lib.py::test_stats` (anciennes clés, 2.10) ; A37 (`run_tests.sh`
>   renvoie toujours 0 : le faire échouer quand une suite échoue) ; A35 (`test_gui_v2` intermittent) ;
>   § 8.3 à clore : `test_accueil` (36/36) et `test_gui_21` (44/44 puis 45/45) réussissent dans les
>   suites complètes du 25/12 et du 28/12 ; test automatique de la fenêtre de choix du dossier de
>   sauvegarde (V5) ; carte avec vraies tuiles jamais testée automatiquement ; mettre à jour
>   `docs/rapport-tests.md`.
> - **Décisions de l'auteur en attente** (§ 8.11, points 15 à 17) : licence CC BY-SA 4.0 sur la diapo
>   Wikipédia ; consigner au § 2 la connexion Wikipédia ou ajouter un réglage qui la coupe ;
>   politique d'usage des tuiles OSM (préchargement de 1 000 tuiles, zoom 17).
> - **Mode WRITE, suites possibles** (§ 8.12, rapport final § 11 et § 12) : autres formats (TIFF,
>   HEIC, DNG, RAW) seulement après validation sur de vrais fichiers ; Windows et macOS (« à voir
>   tout à la fin ») ; dossiers synchronisés (Nextcloud, Dropbox) non essayés ; MakerNotes
>   d'appareils réels vus seulement chez l'auteur (Nikon) ; « Lecture seule · par conception » de la
>   barre d'état reformulé à l'étape 5, à relire ; icône d'un bouton inactif en damier (style
>   existant) ; nettoyage des sauvegardes à la main seulement (décision de l'auteur).
> - **Villes** : régions et noms de lieux du panneau toujours en nom GeoNames (les noms français
>   demanderaient `alternateNames`, trop gros : écarté par l'auteur le 01/01) ; affichage « Venice
>   (Venise) » gardé tel quel.
> - **Windows** (§ 8.4, § 8.11 point 3) : ffmpeg dans la CI, essai à la main de l'archive et de la
>   vidéo, puis seulement joindre l'archive (variable `JOINDRE_ARCHIVE_WINDOWS` = `oui`) et remettre
>   la section Windows du README ; la page d'accueil (`iphotorlib/accueil.py`) et la narration de la
>   vidéo annoncent encore Windows.
> - **Vidéo 4.1.x** (§ 8.11, points 4 à 14, 18 à 20) : HiDPI à l'échelle 2, mémoire d'ffmpeg
>   (742 Mo en 1080p), mesures sur de vraies photos, option « photos sans coordonnées » du carnet,
>   journées sous les régions, mini-carte sans zoom, tuiles agrandies des cartes figées, fuseau des
>   parcours exportés, numérotation des journées, sablier sous Windows, vignette de parcours en 720p
>   et en portrait.
> - **Captures et tutoriel vidéo** (§ 8.5), **documentation** (§ 8.6 : relire ce qui manque au guide
>   pour les 2.9 à 2.17, page d'accueil, notes de la release v2.6.0).
> - **Demandes anciennes de l'auteur** (§ 8.8) et **pistes** (§ 9).
> - Avertissements de dépréciation vus dans la CI (sans effet aujourd'hui) :
>   `Image.getdata` (`iphotorlib/duplicates.py:51`, retiré dans Pillow 14, prévu le 15/10/2027) et
>   `datetime.utcnow()` (`iphotorlib/storage.py:24` et `:34`) ; fichiers non fermés dans
>   `tests/test_lib.py` et `tests/test_carnets.py`.
>
> **Historique de la V5 (29/12/2026 au 01/01/2027)** : phase 0 (audit et plan, `docs/audit/`) ;
> étapes 1 (`5a7c85a`), 2 (`9a88694`), 3 (`1322c1a`), 4 (`5bc25a4`, villes hors ligne, Nominatim
> écarté), commentaires des photos dans la vidéo (`1af7221`), 5 (`5d240d3`), GPX A (`bd31aaf`),
> B (`323a8ac`), C (`305be2e`), 6 (`e2f3036`) ; 5.0.0 (`736dc3b`, `6693205`) ; autres noms des villes
> (`193807c`). Cahier des charges : `reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md` ; suivi
> complet : § 8.12 ; rapport final : `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md`.
>
> **Pour reprendre (01/01/2027)** :
> - **Recherche de villes par leurs autres noms** faite le 01/01 (demande de l'auteur : « Villes en
>   français », approche « noms alternatifs » choisie) : colonne `alternatenames` de cities1000, base
>   version 2 (table `alias`), base version 1 toujours lue, bouton « Mettre à jour la liste des villes… ».
>   Mesuré sur la vraie liste (téléchargée avec l'accord de l'auteur dans le dossier temporaire de la
>   session) : 289 895 autres noms, base de 17 Mo, recherche ≈ 25 ms. `test_lieux` 11/11,
>   `test_gui_write` 56/56. Paquet d'essai `5.0.0+villes1` essayé par l'auteur le 01/01, puis commité et poussé (`193807c`) ; aucune nouvelle version (5.0.1 prévue le 02/01).
>   Vraies régions et villes en français partout : écarté (fichier alternateNames trop gros).
>
> **Pour reprendre (30/12/2026, V5)** :
> - **5.0.0 publiée le 30/12** à la demande de l'auteur : étiquette `v5.0.0` sur `736dc3b`, release avec
>   `iphotor_5.0.0_all.deb` seul (SHA-256 `a86d4d03…3033`, vérifié après téléchargement). Suivi complet de la V5 : § 8.12 ; rapport final :
>   `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md`.
> - Encore à essayer par l'auteur : la géolocalisation par un parcours GPX sur son propre GPX et ses
>   photos (sur une copie d'un petit dossier d'abord).
>
> **Pour reprendre (28/12/2026, après la 4.1.5)** :
> - **Dépôt local à jour** avec GitHub le 28/12 (`main` = `origin/main`, étiquettes jusqu'à `v4.1.5`).
>   Les 4.1.2 à 4.1.5 ont été faites **dans d'autres sessions, avec un autre assistant** (commits
>   signés « Generated by Mistral Vibe ») ; elles ont été récupérées ici par un `git pull --ff-only`,
>   sans fusion. Leurs essais par l'auteur ne sont pas consignés dans ce dépôt ; l'auteur indique le
>   28/12 avoir « déjà validé tout ».
> - **Suite complète relancée le 28/12 sur la 4.1.5** : tout réussi, aucun « ÉCHEC » (§ 8.11,
>   « Résultats des tests (28/12/2026, 4.1.5) »). Pendant cette suite, les tests d'interface ont
>   ouvert des exports dans Firefox ; **corrigé le même jour** dans `tests/gui_harness.py` (§ 8.11,
>   point 2 de « Ce qui reste à faire »).
> - **Rien n'est en cours** ; aucune nouvelle version après la 4.1.5. La suite (§ 8.11) se fait sur
>   demande, avec la méthode habituelle : paquet d'essai, essai de l'auteur, puis commit.
> - **4.1.5 publiée le 28/12** à la demande de l'auteur : étiquette `v4.1.5`, release avec le `.deb`
>   seul, sablier pendant la création de la vidéo ; essai graphique ciblé et tests vidéo/V4 vérifiés.
> - **4.1.4 publiée le 28/12** à la demande de l'auteur : étiquette `v4.1.4`, release avec le `.deb`
>   seul, vignette de parcours sur les photos ; tests vidéo et MP4 hors ligne vérifiés.
> - **4.1.3 publiée le 27/12** à la demande de l'auteur : étiquette `v4.1.3`, release avec le `.deb`
>   seul, contexte Wikipédia, zoom des cartes et préchargement allégé ; tests vidéo et essai graphique
>   ciblé vérifiés.
> - **4.1.2 publiée le 27/12** à la demande de l'auteur : étiquette `v4.1.2`, release avec le `.deb`
>   seul, bouton **« Préparer les tuiles… »** et tests vidéo/interface vérifiés.
> - **4.1.1 publiée le 26/12** à la demande de l'auteur : étiquette `v4.1.1` sur `5e9d38e`, release
>   avec `iphotor_4.1.1_all.deb` seul (pas d'archive Windows), vérifié après téléchargement.
> - **4.1.0 publiée** le 26/12 : étiquette `v4.1.0` sur `9c8a540`, release avec
>   `iphotor_4.1.0_all.deb` seul (SHA-256 `0278ced9…6f48`, vérifié après téléchargement).
> - **Tout le suivi de la 4.1, de la 4.1.1, de la 4.1.2, de la 4.1.3, de la 4.1.4 et de la 4.1.5, et ce qui reste à faire : § 8.11.**
>   Tests 4.1.1 du 26/12 ; 4.1.2 : `test_video` (28 tests) et `test_gui_video` (19/19) le 27/12 ;
>   4.1.3 : `test_video` (35 tests) et essai graphique ciblé ; 4.1.4 : `test_video` (38 tests) et MP4
>   hors ligne avec vignettes ; 4.1.5 : `test_video` (38 tests), `test_v4` (21 tests) et essai graphique
>   ciblé du sablier (10/10) (§ 8.11).
> - La V4 (4.0.0) reste au § 8.10 ; la CI Windows réussit entièrement depuis le correctif A36 ;
>   l'archive Windows n'est jointe à aucune release tant qu'elle n'a pas été essayée à la main
>   (variable de dépôt `JOINDRE_ARCHIVE_WINDOWS` = `oui` pour la joindre).
> - L'auteur indexe ses 83 000 photos avec DINOv2 pour juger la recherche visuelle (l'empreinte
>   intégrée lui a paru « très très approximative ») : ses retours éventuels passent avant toute autre
>   évolution.

Par ordre de priorité. Chaque point dit ce qu'il faut faire et comment savoir que c'est fini.

### 8.0 Vue d'ensemble

| Priorité | Sujet | Version | État | Détail |
|---|---|---|---|---|
| 1 | **Publier la 5.0.1** (recherche de villes par leurs autres noms) : CI Windows, suite complète, version, `.deb`, étiquette, release | 5.0.1 | **prévue le 02/01/2027** ; code commité et poussé (`193807c`) | bloc « Pour reprendre (02/01/2027) » ci-dessus |
| 1 | CI Windows du 01/01 en échec (`test_gui_v2`, erreur Tk dans `StudioWindow`) | — | probablement intermittent, à vérifier | bloc ci-dessus |
| 1 | Essai de la géolocalisation par un parcours GPX réel | 5.0.0 | à faire par l'auteur | § 8.12 |
| 1 | Accordéon du panneau gauche | 2.6.0 | essayé en partie (années, événements, compteurs) | § 8.1 |
| 1 | Vignettes hors ligne, dernier emplacement connu | 2.7.0 | publié, pas essayé | § 8.1 bis |
| 1 | Plein écran, HiDPI, vidéos | 2.8.0 → 2.9.0 | essayé en 2.8.0 et 2.8.1 (corrigé depuis), dernière correction pas essayée | § 8.1 ter |
| 1 | Aller à une page, nuages | 2.9.0 | publié, pas essayé | § 8.1 quater |
| 1 | Légendes des vignettes, bulle de survol | 2.9.1 | publié, pas essayé | § 8.1 quinquies |
| 1 | Carte OpenStreetMap, liste des bibliothèques | 2.9.2 | publié, pas essayé | § 8.1 sexies |
| 1 | Statistiques refaites | 2.10.0 | publié, pas essayé ; `test_stats` à réécrire | § 8.1 septies |
| 1 | Photos proches, période | 2.11.0 | publié, pas essayé | § 8.1 octies |
| 1 | Noms de lieux GeoNames | 2.12.0 | publié, pas essayé | § 8.1 nonies |
| 1 | Itinéraire | 2.13.0 | essayé (captures de Vieste → 2.14) | § 8.1 decies |
| 1 | Itinéraire nettoyé, lecture | 2.14.0 | publié, pas essayé en détail | § 8.1 undecies |
| 1 | Écran principal allégé, pastilles, raccourcis | 2.15.0 | essayé (retours → 2.15.1) | § 8.1 duodecies |
| 1 | Légende des pastilles, menus | 2.15.1 | utilisé par l'auteur sans remarque, pas vérifié point par point | § 8.1 terdecies |
| 1 | Historique des bibliothèques | 2.16.0 | ✅ essayé : « tout marche » | § 8.1 quaterdecies |
| 1 | Historique des dossiers | 2.17.0 | installé, pas encore essayé | § 8.1 quindecies |
| 1 | Suite de tests : relancer, réparer, écrire les tests 2.6 à 2.17 | — | à faire sur demande | § 8.2 |
| 2 | Échecs de tests connus (accueil 900x560, barre étroite) | — | réussis dans les suites complètes du 25/12 et du 28/12 : à clore | § 8.3 |
| 2 | Version Windows (PyInstaller) | — | correctif appliqué (V4 étape 1) ; CI réussie du 25/12 au 30/12 ; archive à essayer à la main | § 8.4 |
| 3 | Captures et tutoriel vidéo | — | à refaire | § 8.5 |
| 3 | Guide des fonctionnalités, description du paquet, notes de release | — | à compléter | § 8.6 |
| — | Points à surveiller | — | — | § 8.7 |
| — | Demandes de l'auteur pas encore faites | — | à proposer | § 8.8 |
| 1 | **V3 « Photo Library Studio »** | 3.0.0 | publiée ; étapes essayées par l'auteur sur les paquets d'essai ; suites d'interface à relancer | § 8.9 |
| 1 | **V4 « espaces photographiques »** | 4.0.0 | publiée le 25/12 (`.deb` ; archive Windows à essayer à la main) | § 8.10 |
| 1 | **Export vidéo d'un itinéraire** | 4.1.0 | 5 étapes commitées (`c244d21` à `739021d`) ; **publiée le 26/12** (`.deb` seul) | § 8.11, `reports/v4.1/` |
| 1 | **Vidéo affinée, parcours GPX / KML / KMZ, journées sous les lieux, mini-carte EXIF** | 4.1.1 | essayée par l'auteur (`v411essai1`, `v411essai2`), toutes les suites réussies ; **publiée le 26/12** (`.deb` seul) | § 8.11 |
| 1 | **Préparation des tuiles de la vidéo** | 4.1.2 | bouton ajouté et vérifié ; **publiée le 27/12** (`.deb` seul) | § 8.11 |
| 1 | **Contexte Wikipédia, zoom des cartes et préchargement allégé** | 4.1.3 | recherche confirmée, relecture, cache et tests vidéo vérifiés ; **publiée le 27/12** (`.deb` seul) | § 8.11 |
| 1 | **Vignette de parcours sur les photos** | 4.1.4 | repère GPS, photos sans GPS et MP4 hors ligne vérifiés ; **publiée le 28/12** (`.deb` seul) | § 8.11 |
| 1 | **Sablier pendant la création de la vidéo** | 4.1.5 | réglages, tâche, annulation, erreur et carte réouverte vérifiés ; **publiée le 28/12** (`.deb` seul) | § 8.11 |
| 1 | **READ ONLY / WRITE et GPS Geotagging** (V5) | 5.0.0 | étapes 1 à 6 et GPX faites ; **publiée le 30/12** (`.deb` seul) | § 8.12, `reports/write-gps/`, `docs/reports/` |
| 1 | Recherche de villes par leurs autres noms (« Venise ») | 5.0.1 (prévue) | faite le 01/01/2027, paquet d'essai `5.0.0+villes1` essayé par l'auteur ; commitée et poussée (`193807c`) ; à publier le 02/01 | § 8.12 |
| 2 | Mode WRITE : autres formats, Windows / macOS, test du choix du dossier de sauvegarde, dossiers synchronisés | après 5.0.1 | pistes, rien de commencé | § 8.12 |
| 1 | Suite complète sur la 4.1.5 | 4.1.5 | **tout réussi le 28/12** | § 8.11 |
| 1 | Tests d'interface : ne plus ouvrir les exports dans le navigateur | — | **corrigé le 28/12** (`gui_harness.OPENED`) | § 8.11 |
| 2 | Suites d'interface des nouveautés 4.1.1 à 4.1.5 (parcours, journées, mini-carte, tuiles, Wikipédia, zoom, sablier) | 4.1.1–4.1.5 | essais ciblés hors dépôt seulement | § 8.11 |
| 2 | Licence du texte Wikipédia sur la diapo ; politique d'usage des tuiles OSM (préchargement, zoom 17) | 4.1.2–4.1.3 | à décider par l'auteur | § 8.11 |

### 8.1 Essayer la 2.6.0 dans l'application (priorité 1)

L'accordéon n'a **jamais été lancé** : le code compile et le `.deb` se construit, c'est tout.
Installer `iphotor_2.6.0_all.deb` (release v2.6.0) et vérifier, sur une photothèque iPhoto, une
photothèque Photos 1 à 4, une Photos 5+ et en mode dossier :

- [ ] démarrage sans erreur (terminal : `iphotor`, aucune trace Python) ;
- [ ] *Toutes les photos* : un clic affiche toutes les photos et déplie les années (les plus récentes
      d'abord), puis les mois ; *Sans date* s'il y a des photos sans date ; un second clic replie ;
- [ ] année et mois affichent les bonnes photos (comparer avec la *Chronologie*) ;
- [ ] *Albums* : dossiers d'albums puis albums triés par nom, homonymes distingués, aucun album
      manquant (le nombre en face d'*Albums* = nombre d'albums affichés) ;
- [ ] *Dossiers* : dossiers du disque (`2017 › 07 › 14 …`), compteurs justes, une suite de dossiers
      uniques s'ouvre d'un clic, un clic sur un dossier montre ses photos et celles des sous-dossiers,
      le sous-titre affiche le chemin ; photos référencées hors bibliothèque regroupées sous leur
      dernier dossier commun ;
- [ ] accordéon : ouvrir une rubrique referme les autres du même niveau (y compris *Albums
      intelligents* et *Tags*) ; flèche, double-clic et touches ← → se comportent bien ;
- [ ] *Résultats* d'une recherche : ne se replie pas au clic ;
- [ ] clic droit › *Copier « … » vers un dossier…* sur une année, un mois, *Sans date* et un dossier
      du disque (structure des sous-dossiers conservée) ;
- [ ] nombres à 4 à 6 chiffres non coupés, en thème clair et sombre, panneau étroit et large ;
- [ ] mode dossier : un clic sur un sous-dossier le déplie et affiche ses images, la racine ne se
      replie pas ; la case *Inclure les sous-dossiers* et F5 se comportent comme décrit au § 1 ;
- [ ] **grande bibliothèque** (environ 85 000 photos, 200 dossiers d'albums, 1 300 albums) : mesurer
      le temps d'ouverture (`_read_disk_dirs` et `add_children` tournent à chaque chargement de
      l'index), le premier dépliage de *Toutes les photos* (`_timeline_data`) et le clic sur la racine
      d'un gros dossier du disque (`View("ids")` de dizaines de milliers d'identifiants via
      `json_each`). Si c'est lent : calcul paresseux de *Dossiers* (comme `all:lazy`) ou requête SQL
      par préfixe de chemin.

Fini quand : tout est coché, ou les défauts trouvés sont corrigés et revérifiés.

L'auteur a installé et ouvert la 2.6.0 le 23/12 sur une photothèque Photos 1 à 4, disque débranché :
démarrage, *Toutes les photos* dépliée par année, *Événements* dépliés et compteurs complets
(nombres à quatre chiffres entiers) fonctionnent. Le reste de la liste ci-dessus est à vérifier.

### 8.1 bis Vignettes hors ligne et dernier emplacement connu (priorité 1, version 2.7.0)

Publiée en 2.7.0 à la demande de l'auteur pour qu'il l'essaie (`iphotor_2.7.0_all.deb`, release
v2.7.0). À vérifier :

- [ ] bibliothèque branchée : la préparation démarre seule, ne ralentit pas visiblement la grille,
      le bilan s'affiche dans la barre d'état à la fin ; la relance ne refait rien (vignettes déjà là) ;
- [ ] débrancher le disque pendant la préparation : arrêt propre, message ; rebrancher : reprise ;
- [ ] disque débranché : toutes les vues (*Toutes les photos*, *Chronologie*, *Mes favoris*, *Albums*,
      *Événements*, *Dossiers*) montrent une vignette pour chaque photo (sauf vidéos sans miniature) ;
- [ ] visionneuse, disque débranché : vignette agrandie, mention « vignette conservée par iphotor »,
      dernier emplacement connu sous la photo ; *Chemin* copie bien le chemin ;
- [ ] fichier supprimé, disque branché : même affichage avec « Fichier introuvable sur le disque » ;
- [ ] *Fichier › Conserver les vignettes…* : décocher arrête, recocher relance ; *Vider le cache des
      miniatures* prévient et désactive le réglage ;
- [ ] grande bibliothèque (environ 85 000 photos) : durée de la première préparation (lecture du
      disque USB), taille du cache (environ 15 Ko par photo, soit environ 1,3 Go), aucun blocage de
      l'interface ; vérifier que la lecture des métadonnées ou les doublons ne sont pas trop ralentis.
- Tests à écrire : `OfflineThumbPreparer` (vignettes créées hors de la bibliothèque, aucune écriture
  dans la bibliothèque, saut des vignettes existantes, arrêt sur `cancel()` et sur bibliothèque
  inaccessible), `last_known_location` (iPhoto, Photos, original hors bibliothèque, dossier),
  `_cached_thumbnail`.
- Limites connues : *Collections* (albums virtuels) et mode dossier gardent une vignette seulement si
  la taille et la date du fichier sont connues (clé du cache des dossiers : chemin + taille + date) ;
  une image d'album virtuel devenue introuvable n'a donc pas d'aperçu. Le mode dossier ne peut de
  toute façon pas lister un dossier débranché.

### 8.1 ter Plein écran, écrans HiDPI et lecture des vidéos (priorité 1, version 2.8.0)

Demande de l'auteur le 23/12 en essayant la 2.7.0 : fenêtre en plein écran, utiliser la largeur de
l'écran (accueil et autres fenêtres, qu'il fallait étirer), lire les vidéos avec VLC ou le lecteur
par défaut. Cause trouvée : son bureau (Wayland, écran 3072x1920) déclare `Xft.dpi: 192`. Les polices
en points sont donc rendues deux fois plus grandes, alors que `tk scaling` reste à 96 ppp et que
toutes les dimensions fixes en pixels (fenêtres, marges, largeur de l'accueil, hauteur des lignes)
restaient à l'échelle 1.

Fait (écrit, compile, **pas encore essayé**) :
- `measure_ui_scale` compare la hauteur de ligne d'une police de 10 pt à celle de la même police à
  13 px (arrondi au quart, entre 1 et 3) ; `UI_SCALE` est fixé dans `setup_fonts`. `px(v)` met une
  dimension à l'échelle ; `fit_window(win, w, h, min_w, min_h)` dimensionne une fenêtre secondaire
  (limitée à 94 % x 90 % de l'écran).
- Fenêtre principale maximisée (`maximize_window` : `-zoomed` sous Linux, `state("zoomed")` sous
  Windows), taille de repli 90 % de l'écran.
- Mis à l'échelle : les 7 fenêtres à taille fixe, les minimums de la visionneuse et de la carte,
  les `wraplength`, les largeurs de colonnes des listes et des panneaux, `rowheight` et `indent` des
  arbres, la fenêtre de suggestion des tags, les pastilles de la visionneuse.
- Accueil : `MAX_W` passe à 1 440 (avant mise à l'échelle) ; les 188 constantes de `redraw` ont été
  converties par un script (module `tokenize`) en `px(...)`, sauf nombres de colonnes, diviseurs et
  multiplicateurs ; les aides (`_box`, `_chip`, `_icon`, `_button`, `_buttons`, `_section_head`,
  `_capture`) aussi. La ligne de version est placée sous le titre mesuré (elle le chevauchait).
- Vidéos : `osutil.video_player()` / `open_video()` (VLC, y compris `Program Files\VideoLAN` sous
  Windows, sinon `open_external`) ; visionneuse : bouton ▶ au centre (`play_overlay`, étiquette
  `play`), touche Entrée, `_video_file` (original d'abord, extension vidéo de préférence).

À vérifier :
- [ ] démarrage maximisé ; restaurer la fenêtre donne 90 % de l'écran ;
- [ ] accueil large, sans chevauchement, en clair et en sombre, puis fenêtre réduite (1, 2, 3 colonnes) ;
- [ ] chaque fenêtre secondaire s'ouvre assez grande (recherche avancée, doublons, statistiques,
      carte, albums virtuels, diagnostic, informations EXIF, copie, tags, notes) ;
- [ ] listes : texte non coupé en hauteur ; panneau gauche plus large ;
- [ ] vidéo : ▶ et Entrée lancent VLC ; double-clic sur ▶ ne zoome pas ; vidéo introuvable : message ;
- [ ] sur un écran ordinaire (Xft.dpi 96, ou Windows à 100 %) : `UI_SCALE` = 1, rien ne change ;
- [ ] tests à adapter : ceux qui vérifient des tailles en pixels (accueil 900x560, barre d'outils).

Retour de l'auteur sur la 2.8.0 (23/12) : l'accueil restait une colonne centrale et les fenêtres
modales restaient « rikiki ». Corrigé en 2.8.1 (pas encore essayé) :
- accueil : plus de largeur maximale, `cw = W - 2 * pad` ;
- `apply_ui_scale` (appelée par `setup_fonts`) : `tk scaling` porté à `UI_SCALE * 96 / 72` (vérifié :
  ne change pas la taille des polices quand Xft.dpi agrandit déjà le texte, mais double les dimensions
  en pouces des dialogues de Tk) et `*Dialog.msg.wrapLength` / `*Dialog.dtl.wrapLength` à `px(560)`
  (les `messagebox` d'*À propos*, des confirmations et des erreurs, environ 100 appels) ;
- `widen_window(win, min_w)` : largeur minimale des fenêtres dimensionnées par leur contenu
  (`_Dialog._grab` : 620 ; `CopyProgress`, `TaskDialog` : 560).

Retour de l'auteur sur la 2.8.1 (23/12, capture de la *Recherche avancée*) : il fallait encore étirer
les fenêtres. Cause : `measure_ui_scale` comparait 10 pt à -13 px, mais avec Xft.dpi le bureau agrandit
aussi les polices en pixels (36 px de hauteur de ligne pour -13 px) : `UI_SCALE` valait 1, et seule la
largeur maximale de l'accueil avait changé. Corrigé (commit `9f83c64`, publié en 2.9.0, pas encore essayé) :
- `_xft_dpi()` lit `xrdb -query` ; `UI_SCALE = Xft.dpi / 96` (2 ici, vérifié) ; à défaut, hauteur de
  ligne d'une police de 10 pt divisée par `10 * tk scaling * 1,36` ; `IPHOTOR_SCALE` force la valeur ;
- `grow_to_content(win, w, h)`, lancé par `fit_window` après construction : la fenêtre prend au moins
  `winfo_reqwidth/reqheight` (taille naturelle du contenu), 94 % x 90 % de l'écran au plus, recentrée ;
  `widen_window` tient aussi compte de la hauteur.
- Attention : avec `UI_SCALE` à 2, tout ce qui a été mis à l'échelle en 2.8.0 double réellement pour la
  première fois (hauteur des lignes, colonnes, panneau gauche, accueil) : à vérifier visuellement.
- Les icônes (`icons.get(nom, 16)`) restent à leur taille en pixels, hors accueil : petites à côté du texte.

### 8.1 quater Aller à une page, nuages (priorité 1, version 2.9.0)

Demande de l'auteur le 23/12 (bibliothèque de 84 716 photos, 848 pages) : aller à une page précise ;
nuage de mots-clés (titre de la photo, nom de l'événement, tags) ; commentaires récupérés sans
doublon, stockés, et présentés en nuage, chacun comme un tout, sans servir au nuage de mots.
Fait (écrit, compile, **pas encore essayé**) :
- `goto_page`, `goto_page_dialog` (numéro, `ttk.Spinbox`, `ttk.Scale`, première et dernière page),
  clic sur `page_label`, Ctrl+G, Ctrl+Début, Ctrl+Fin ; rien en défilement continu (message).
- `iphotorlib/nuages.py` (sans Tk) : `build_store` lit l'index en lecture seule et écrit
  `nuages.sqlite3` dans le cache (fichier `.part` puis `os.replace`) ; signature = version + taille +
  date de l'index ; `words_of` (lettres seules, au moins 3, élisions françaises retirées, mots outils
  FR/EN et `img`, `dsc`, `pict`…) ; titre ignoré s'il vaut le nom du fichier ; commentaire ignoré
  s'il est identique au titre ; `merge_terms` fusionne tag et mot de même forme normalisée.
- `MainWindow.cloud_data` : tags lus dans le fil Tk (la connexion des annotations y appartient), le
  reste dans `_run_background` ; clés `guid` / `id:N` converties en identifiants via l'index.
- `CloudCanvas` (étiquettes en lignes, centrées verticalement, survol, clic) et `NuagesWindow`
  (deux onglets, filtre, tri ; 500 mots-clés et 400 commentaires les plus fréquents au plus ;
  commentaires coupés à 70 caractères dans le nuage, texte entier dans la barre du bas) ; clic →
  `show_ids` (entrée « Nuage : … » dans le panneau gauche).

À vérifier :
- [ ] 848 pages : Ctrl+G, curseur, Première / Dernière, Ctrl+Fin ; saisie invalide sans erreur ;
- [ ] temps de préparation des nuages sur la grande bibliothèque (une fois, puis lecture du fichier) ;
- [ ] pertinence des mots (mots outils à compléter ?), fusion tag/mot, mots-clés Apple ;
- [ ] commentaires identiques bien regroupés ; clic → bonnes photos ;
- [ ] mode dossier et collections : message (les nuages ne portent que sur une bibliothèque) ;
- [ ] tests à écrire : `words_of`, `build_store` sur la photothèque de démonstration, `goto_page`.

### 8.1 quinquies Légendes de la grille et bulle de survol (priorité 1, version 2.9.1)

Retour de l'auteur sur la 2.9.0 (23/12, capture de *Toutes les photos*) : titre, date et nom de fichier
se superposaient sous les vignettes (la 2e ligne était à +19 px, le texte mesure 37 px de haut ici).
Demande : garder les informations sous la vignette, plus d'espace entre les rangées, et tout afficher
au survol dans une bulle. Fait (écrit, compile, **pas encore essayé**) :
- `_caption_height()` : légende = marge + ligne `font` + 2 lignes `font_small`, d'après `metrics`;
  `tile_h = thumb + 12 + _caption_height()` ; `set_thumb_size` est rappelée après `_setup_style`
  (les polices n'existent pas avant) ; clé du cache des cartes avec `tile_h`.
- `_draw_tile` : titre / date / fichier (et taille en mode dossier) sur trois lignes ; pastilles à la
  hauteur du texte ; `_draw_period` (chronologie) idem.
- Bulle : `_on_canvas_motion` programme `_show_tile_tip` après 650 ms (seulement à la souris, pas au
  clavier) ; `Toplevel` sans décor près du pointeur, recadré dans l'écran ; `_hide_tile_tip` au
  changement de vignette, au clic, au défilement, à `_clear_grid`, quand la souris entre dans la bulle.
- À vérifier : lisibilité en clair et sombre, tailles de vignettes 100 à 400, chronologie, mode
  dossier ; la bulle ne reste jamais affichée (changement de page, fermeture de vue).

### 8.1 sexies Liste des bibliothèques, carte OpenStreetMap (priorité 1, version 2.9.2)

Demandes de l'auteur le 23/12 : distinguer dans *Ouvrir une bibliothèque* celles déjà chargées dans
iphotor de celles jamais ouvertes ; garder la carte (analyse en cours sur 84 716 photos) consultable
disque débranché, avec les vignettes. Constat : la carte n'a jamais lu la bibliothèque (coordonnées
dans `metadata.sqlite3` du cache, dessin local, `open_map` sans test de disponibilité) ; elle n'avait
simplement pas de vignettes. Fait (écrit, compile, **pas encore essayé**) :
- `library_state(root)` → (`indexed` | `new` | `missing` | `invalid`, texte) ; « déjà ouverte · N
  photos · index du JJ/MM/AAAA » (date du fichier `index.sqlite3`) ; `library_status` l'enveloppe.
- `LibraryDialog._add` : étiquettes `current` (vert, coche), `indexed` (texte, coche), `new` (orange
  `video`, gras, « (nouvelle) »), `disabled` (gris) ; légende sous le titre.
- Carte : remplacée ensuite (voir ci-dessous).
- À vérifier : couleurs en thème sombre.

Retour de l'auteur sur la carte (capture, 44 857 photos géolocalisées) : il faut un fond OpenStreetMap,
pouvoir zoomer (cercles empilés), une bulle de vignettes 40 × 40 au survol (une dizaine, défilement
pour le reste), rester dans iphotor au clic (zoom + vignettes 100 × 100), puis la photo en grand avec
ses détails et son emplacement sur le disque. Fait (écrit, compile, **pas encore essayé**) :
- **Changement de principe** : iphotor n'utilisait jamais Internet. Le fond de carte télécharge des
  tuiles depuis `tile.openstreetmap.org` (donc la zone regardée est connue du serveur). Demandé
  explicitement par l'auteur ; désactivable (case dans la carte, réglage `map_tiles`, vrai par
  défaut) ; textes de l'accueil (`accueil.py` : point du héros, carte « Travaillez localement »,
  fonction *Carte*, liste *Confidentialité*) et du README corrigés en conséquence.
- `iphotorlib/tiles.py` (sans Tk) : Web Mercator (`to_world`, `from_world`, `fit_zoom`), `TileStore`
  (2 fils, `LifoQueue` : tuiles les plus récentes d'abord, `forget_pending` au zoom, échec mis de côté
  2 min, `User-Agent: iphotor/<version> (+https://github.com/nouhailler/iphotor)`, contrôle de la
  signature PNG, écriture `.part` puis `os.replace`, `prune` pour les tuiles de plus de 30 jours, pas
  encore appelé). Règles OSM respectées : identification, cache, pas de téléchargement massif,
  attribution affichée.
- `GeoWindow` réécrite : tuiles agrandies `k = min(2, UI_SCALE)` (lisibles en HiDPI), centre `cx, cy`
  en pixels « monde », glisser = `canvas.move` puis redessin au relâchement ; groupes par cases de
  `px(60)` à l'écran ; `ThumbFeeder` (fil : cache puis fichier si disque branché) ; bulle `Toplevel`
  (5 colonnes, 2 rangées visibles, défilement) gardée tant que la souris est dessus
  (`winfo_containing`) ; `open_group` → zoom + `select_points` → bandeau 100 px ; `open_photo` →
  `PhotoViewer` propre à la carte (`detached` : ne déplace pas la grille, ne prévient pas
  `viewer_closed`) ; liste de gauche conservée (*Liste par* zone / secteur / lieu).
- `PhotoViewer._location_text` : « Sur le disque : chemin (original sinon fichier) · Albums : dossier ›
  album » (albums et albums intelligents, 6 au plus).
- À vérifier : fluidité du glisser et du zoom avec 45 000 points ; tuiles en HiDPI ; hors ligne (zones
  déjà vues, message) ; bulle qui ne reste pas affichée ; visionneuse de la carte ; mode dossier ;
  test `test_accueil.py` (8 éléments de confidentialité, inchangé) ; appeler `prune` de temps en temps.

Non traité : largeur des tuiles et taille des vignettes (200 px par défaut, réglable), icônes de la barre
d'outils et des badges, et les autres dessins en pixels du canvas restent à l'échelle 1 (la hauteur des
légendes et des pastilles suit le texte depuis le § 8.1 quinquies).

### 8.1 septies Statistiques refaites (priorité 1, version 2.10.0)

Retour de l'auteur (capture) : textes qui se chevauchent, graphiques par année et par mois serrés à
gauche, JPG qui écrase les autres extensions, focales « dans le désordre » (en fait déjà croissantes :
50–84 mm a juste plus de photos que 35–49 mm), compteurs ambigus, 1979 isolé sur l'axe. Liste
d'améliorations demandées : filtrage croisé, qualité de l'index, export, santé (doublons, rafales,
RAW + JPEG), technique (boîtier × objectif, ouvertures, vitesses, orientation, format, évolution dans
le temps), temps et lieux (jour × heure, lieux, années blanches), stockage (volume par année et par
appareil, distribution des tailles). Fait (écrit, compile, **pas encore essayé**) :
- `iphotorlib/stats.py` réécrit : `facets(r)` (gardées dans `r["_f"]`), `prepare(records)` (marques
  globales : `dup`, `burst`/`burst_id`, `rawpair`, `suspect`, calculées une fois sur toute la portée
  pour rester justes quand l'écran est filtré), `compute(records, extra, suspect_years)`,
  `matches(r, filtres)`, `snapshot` / `export_text` (md, csv, json). Graphiques = listes de
  `{label, value, flt}` ; `flt` = facettes de la ligne. Années isolées : ≤ 0,1 % des photos (au moins
  3) et à 5 ans ou plus de toute autre année. Rafale : même appareil et dimensions, ≥ 3 vues espacées
  de ≤ 2 s (date EXIF sinon date de l'index). Paire RAW + JPEG : même chemin sans extension.
- `build_records(photos, for_stats=True)` ajoute `sha256`, le premier lieu Apple (`kind = 'place'`)
  et `_i` (position dans la liste de photos). `compute_stats` lit aussi `photo_meta(key, updated)`
  pour la dernière analyse et le nombre de photos (hors vidéos) jamais analysées.
- `StatsWindow` réécrite (canevas) : `_round_rect`, `fit_text`, `mix_color` ; cartes `_card` (titre,
  note, corps `hbar` / `vbar` / `heat` / `matrix` / `health`), paires de même hauteur ; zones
  cliquables `("hit", "hN")` (fond `bgN` surligné au survol), infobulle dessinée dans le canevas ;
  filtres `(facette, valeur, libellé)`, une valeur par facette, recalcul en arrière-plan ; `show_in_grid`
  via `show_ids` (positions dans `folder.photos` en mode dossier). `draw_bars` supprimé.
- **Test à adapter** : `tests/test_lib.py::test_stats` lit les anciennes clés (`cameras`, `iso`,
  `years` en couples) ; il échouera tant qu'il n'est pas réécrit sur `s["charts"]`.
- À vérifier : lisibilité en HiDPI ; temps de calcul et de filtrage sur 84 000 photos ; thème
  sombre (couleurs des cartes de chaleur) ; mode dossier ; export.

### 8.1 octies Photos proches, retour à la carte, période (priorité 1, version 2.11.0)

Demande de l'auteur : depuis le titre « Lieu : … » de la grille revenir à la carte ; depuis n'importe
quelle photo (bibliothèque ou dossier) afficher les photos proches (rayon ≈ 1 km réglable) et prises à
± 1 semaine (réglable) ; la date doit être une variable de la carte pour superposer des photos prises
à des années d'écart (évolution du paysage). Fait (écrit, compile, **pas encore essayé**) :
- Date : l'auteur parlait de *GPSDateStamp*, qui n'est pas conservé ; on prend `photo_meta.taken`
  (date EXIF de prise de vue), sinon la date de l'index. `geo.Point.date`, `geo.distance_km`.
- `MainWindow.map_points()` (ancien corps d'`open_map`, plus les dates), `open_map(focus, restrict)`
  (fenêtre unique `_map_win`), `map_around(p)` (coordonnées : `photo_meta`, `photo_gps`, sinon
  `read_exif` du fichier en arrière-plan), `map_of_view()`, `_on_title_click` + `_place_view` (mémorisé
  par `GeoWindow.show_grid`).
- `GeoWindow` : barre de filtres (période, couleurs selon l'année, contexte « Autour de … » avec rayon
  et écart de dates, ou « Vue … », bouton *Toute la carte*) ; `visible` = points filtrés (liste de
  gauche et groupes) ; `_apply_filters`, `set_focus`, `set_restrict`, `_fit_focus`, `_draw_focus`
  (cercle en pointillés, losange), `_year_color` / `_draw_legend` ; `_photos_for` trie par date ;
  bandeau avec une étiquette par année.
- Réglages : `map_radius_km` (1), `map_days` (7, 0 = toutes les années), `map_year_colors`.
- Entrées : touche M (grille, visionneuse), menu de la photo, bouton *Carte* de la visionneuse, fenêtre
  *Informations*, Outils › *Vue affichée sur la carte*.
- À vérifier : photo non analysée (lecture de l'EXIF) ; disque débranché ; mode dossier ; vitesse du
  filtre sur 45 000 points ; visionneuse de la carte qui appelle M.

### 8.1 nonies Noms de lieux, retour sur la carte (priorité 1, version 2.12.0)

Retour de l'auteur : à la fermeture d'une photo ouverte depuis la carte, zoomer sur son endroit avec
sa vignette et dire s'il y a d'autres photos autour ; remplacer les coordonnées par des noms, liste en
accordéon pays › région › ville. Fait (écrit, compile, **pas encore essayé** ; recherche vérifiée sur
une base d'essai de 4 villes) :
- Choix : **GeoNames hors ligne** plutôt que Nominatim (géocodage en ligne : coordonnées envoyées,
  1 requête/s, des heures pour 45 000 photos). `iphotorlib/lieux.py` (sans Tk) : `install` (télécharge
  `cities1000.zip`, `admin1CodesASCII.txt`, `countryInfo.txt`, construit `lieux.sqlite3` via `.part`
  puis `os.replace`), `is_installed`, `Gazetteer` (grille de 0,2°, anneaux jusqu'à 40 km, cache
  arrondi au millième), `COUNTRY_FR` (244 pays en français). `PLACES_DIR` = `<cache>/lieux`.
  Téléchargement par `GeoWindow.install_places` (confirmation, `TaskDialog`), jamais automatique.
- `GeoWindow.load_places` (arrière-plan : `nearest` pour chaque point → `_names`), `_rebuild_names`
  (accordéon, nœuds `P0`, `P0.1`, `P0.1.2`, `ISO` pour les lieux isolés), `_group_name` à partir des
  noms, survol « Près de … », `open_group(pts, name, zoom_in)`.
- `PhotoViewer.on_close(photo)` (visionneuse de la carte) → `GeoWindow._viewer_closed` : zoom ≥ 17,
  `highlight` (vignette 110 px par `ThumbFeeder`, nom, date, lieu, nombre de photos visibles dans le
  rayon réglé et le même jour), `_draw_highlight` (tag `hl`), clic → `set_focus`.
- Non fait : noms des régions en français (GeoNames `alternateNames` est trop gros) ; mise à jour de
  la base GeoNames (re-télécharger : supprimer `lieux/`).
- À vérifier : vrai téléchargement GeoNames et durée de `load_places` sur 45 000 points ; frontières
  (ville la plus proche dans le pays voisin) ; la vignette quand le disque est débranché.

### 8.1 decies Itinéraire sur la carte (priorité 1, version 2.13.0, essayé : retours → 2.14.0)

Demande de l'auteur : recréer l'itinéraire parcouru (« avec GPSDateStamp ou d'autres infos EXIF »),
en lignes ou pointillés entre les photos, pour un groupe de photos, une période ou une région. Fait
(écrit, compile, **pas encore essayé**) :
- Ordre : `Point.date` (date EXIF de prise de vue, sinon date de l'index) — GPSDateStamp n'est pas
  conservé et n'apporterait que l'heure UTC du GPS. Pas de trace GPS réelle : le trajet relie les
  photos, à vol d'oiseau.
- `GeoWindow` : case `route_var` ; `_build_route` (source : `sel_points`, sinon `visible` ; photos
  datées triées ; une étape par jour calendaire local ; km par haversine ; plafond `ROUTE_MAX`
  = 30 000) ; `_draw_route` (points espacés d'au moins 4 px à l'écran, trait blanc dessous + trait
  coloré en tirets, flèches tous les 140 px, repères `daymark`/`dayN`, carré d'arrivée, tirets fins
  entre deux jours) ; `_open_day` (`open_group(..., keep_route=True)`) ; `_update_route_label` (barre
  des filtres, à droite).
- Période : `_parse_when` (aaaa, mm/aaaa, jj/mm/aaaa ; début ou fin de période), `_period` renvoie
  des horodatages ; champs éditables (Entrée, sortie du champ).
- `MainWindow.map_of_view(route=True)` + Outils › *Itinéraire de la vue affichée*.
- À vérifier : lisibilité du tracé sur un voyage de plusieurs jours ; décalages horaires entre dates
  EXIF (heure locale de l'appareil) ; performances avec plusieurs milliers de points.

### 8.1 undecies Itinéraire nettoyé, groupes, lecture (priorité 1, version 2.14.0)

Retour de l'auteur sur la 2.13 (captures de Vieste) avec une liste détaillée : filtrer par jour,
agréger en arrêts, chevrons espacés, segments hors cadre atténués, fond désaturé, groupes moins
voyants et sans chevauchement, photo isolée distincte, survol croisé carte ↔ bandeau, lecture,
légende J1…Jn cliquable, interrupteurs, distance plus claire, calculs hors du dessin, niveaux de
détail selon le zoom. Fait (écrit, compile, **pas encore essayé**) :
- `_build_route` : par jour, `raw` (chaque photo), `stops` (`_aggregate` 50 m / 30 min), `towns`
  (1,5 km, vue < zoom 12), `km` entre arrêts, `ids` ; `_day_of` (id(point) → jour). Calculé une fois
  par changement de sélection ou de filtre, jamais au dessin.
- `_draw_route` : niveau `towns` / `stops` / `raw` selon le zoom et la case *Arrêts* ; segments dans le
  cadre en polylignes (`_route_polyline` : trait blanc + tirets colorés + chevrons espacés), hors cadre
  en tirets fins d'1 px ; points d'arrêt si les groupes sont masqués ; `_play_t` coupe le trajet.
- `route_bar` (sous la barre des filtres, seulement avec l'itinéraire) : puces (`isolate_day`),
  interrupteurs `lines_var`, `arrows_var`, `groups_var`, `stops_var`, bouton *Lecture*
  (`toggle_play`, `_play_step` toutes les 700 ms, `_draw_play`).
- `_draw_groups` : couleur ardoise `GROUP_FILL` / jour dominant / année, `_group_radius` borné,
  fusion des cercles qui se chevauchent (3 passes), point plein pour une photo, anneau de sélection
  seulement hors itinéraire.
- Bandeau : `_strip_xs`, `_strip_keys`, `_strip_day_x` ; étiquettes de jour colorées et cliquables ;
  `_strip_enter` (repère `hovermark` sur la carte), `_mark_strip_keys` (cadres `thumbmark`).
- Fond : `ImageEnhance` (couleur 0,3, luminosité 1,06), réglage `map_tiles_muted`. Bulle : coin haut
  opposé au groupe.
- Non fait : agrégation dans SQLite (inutile : calcul en mémoire, une fois par sélection) ; vitesse
  de lecture réglable.
- À vérifier : lisibilité à Vieste au zoom 17 ; fluidité de la lecture ; coût de la fusion des
  groupes sur 45 000 points en vue monde.

### 8.1 duodecies Écran principal allégé, badges, raccourcis (priorité 1, version 2.15.0, essayé : retours → 2.15.1)

Retour de l'auteur sur la 2.14 (capture de la grille « Cáceres ») : décongestionner l'en-tête,
fichiers introuvables avec nombre et actions, défilement fluide, badges RAW / GPS / favori,
légendes non répétées, cases au survol, raccourcis (Espace, F, R), compteur du panier, raison de la
lecture seule, rendre la touche M visible. Fait (écrit, compile, **pas encore essayé**) :
- En-tête : `btn_open` + `_post_open_menu` (bibliothèque, dossier, récentes) ; barre d'outils :
  clé `audit` + `_post_audit_menu` (doublons, comparer, analyser, introuvables, retrouver) ;
  `_update_basket_count` (sans créer le panier), appelé par `_update_toolbar`, `add_to_basket`,
  `_populate_ctree`.
- Panneau : `missing_bar` (bas du panneau), `_update_missing_bar`, `_start_missing_check` (thread,
  une fois par bibliothèque, arrêt si on change de bibliothèque), `_poll_missing_check`,
  `_missing_menu`, `relocate_missing` (os.walk du dossier choisi, nom puis taille, album virtuel de
  références `FILES_SCOPE`).
- Lecture seule : `_ro_reason` (statvfs ST_RDONLY, os.access W_OK), `_update_ro_label`,
  `explain_read_only` (InfoDialog). Pas de « Nettoyer » : iphotor ne peut pas retirer une photo
  d'une bibliothèque ; la liste se copie pour le faire dans iPhoto / Photos.
- Grille : `Settings.continuous` vrai par défaut (clé `continuous_215` pour ne basculer qu'une
  fois) ; `_show_scroll_pos` (pastille `scroll_pill`) ; `_caption_mode` / `_cap_hide` /
  `_caption_height(hide)` / `common_label` ; `_draw_tile` refait : `_format_badge`, `_gps_keys`
  (clés géolocalisées, relues si `metadata.sqlite3` change), `badge_uncheck`, zones cliquables
  `_hot` traitées dans `_on_canvas_click` ; `_set_hover` redessine les deux vignettes ;
  `HOVER_KEYS` dans la barre d'état.
- Clavier : `_quick_look` (Espace) ; visionneuse `set_fullscreen`, `quick`, `rotate` (R, affichage
  seulement, réappliquée à l'image haute définition), F11 ; `_apply_tk_colors` recolore les
  widgets Tk marqués `_panel`.
- Non fait : rotation dans la grille ; RAW+JPG en mode dossier (paires de fichiers voisins).
- À vérifier : fluidité du survol (redessin de deux vignettes) ; durée de la vérification des
  introuvables sur un disque lent ; Espace quand le focus est dans une liste déroulante.

### 8.1 terdecies Légende des pastilles, menus qui se referment (priorité 1, version 2.15.1)

Retour de l'auteur sur la 2.15 : sens des pastilles inconnu ; menus *Ouvrir ▾* et *Audit ▾*
restant ouverts par-dessus les autres fenêtres. Fait (écrit, compile, **pas encore essayé**) :
- Menus : plus de `grab_release()` après `tk_popup` (sous X11 il supprimait la fermeture au clic
  extérieur) ; corrigé dans `_popup_under` et dans les cinq menus du clic droit.
- `legend_bar` (canevas au-dessus de la grille), `_draw_tile_legend` (pastilles réelles, retour à
  la ligne selon la largeur, *Masquer ×*), `show_tile_legend`, réglage `tile_legend`, entrée du
  menu *Affichage*.
- `HOT_HELP` et `_hot_hint` : rôle de la pastille survolée dans la barre d'état.
- À vérifier : fermeture des menus au clic extérieur et par Échap ; légende sur deux lignes en
  fenêtre étroite ; thème sombre.

### 8.1 quaterdecies Historique de toutes les bibliothèques (priorité 1, version 2.16.0, essayé : « tout marche »)

Demande de l'auteur : la somme de tout ce qui a été ouvert, classée par date ; clic : la photo si la
bibliothèque est ouverte, sinon le nom de la bibliothèque à ouvrir. Fait (écrit, compile ;
**essayé par l'auteur** en 2.16.0, « tout marche ») :
- `load_history` lit chaque `bibliotheques/*/index.sqlite3` complet au schéma courant (racine :
  `meta.library_root`, chemins convertis avec `archive_path`) ; tri date décroissante, sans date à
  la fin ; `years`. Sur le poste de l'auteur : 7 index, 95 665 photos.
- `HistoryBrowser` (FolderBrowser, `origin[i] = (cache_dir, id d'origine, racine)`, `no_date`),
  `HistoryLibrary` (`to_linux` identité, garde-fou sur toutes les racines), `HistoryThumbCache`
  (miniature `thumbs/xx/<id>_<mod_date>.jpg` du cache de la bibliothèque d'origine).
- Vue `View("history", year=…)` en mode Collections ; `_enter_history` / `_leave_history`
  échangent bibliothèque, cache et chargeur avec ceux des albums virtuels ; `photo.ref` = portée de
  la bibliothèque + GUID : favoris et tags d'origine reconnus.
- Clic : `_history_click` (bibliothèque accessible → visionneuse ; sinon message + `open_history_library`).
- Historique gardé pour la session (`_history`), remis à zéro au changement de bibliothèque.
- Non fait : dossiers indépendants dans l'historique ; filtre par bibliothèque.
- À vérifier : durée du premier chargement (≈ 96 000 photos) ; vignettes disque débranché ;
  passage historique → album virtuel → historique.

### 8.1 quindecies Historique des dossiers (priorité 1, version 2.17.0)

Demande de l'auteur : le même historique pour les dossiers. Fait (écrit, compile, `.deb` installé
par l'auteur, **pas encore essayé** dans l'interface ; chargement mesuré : 495 904 images en 1,4 s,
pic 300 Mo) :
- Source : les instantanés `dossiers/instantanes/*.json` (déjà écrits à chaque visite pour signaler
  les changements) ; `folders.iter_snapshots` ; `save_snapshot(…, mtimes)` ajoute la date exacte.
- `load_folder_history` : réunion par chemin, date EXIF (`dossiers/metadata.sqlite3`, `taken`) sinon
  date du fichier, tri décroissant, `years`, `roots`.
- `FolderHistoryBrowser` : lignes compactes, `Photo` fabriquées dans `page` / `get` (pas d'attribut
  `photos` : analyse et statistiques ignorent cette vue).
- `FolderHistoryLibrary` (CollectionLibrary, `_dirs` = dossiers ouverts) et
  `FolderHistoryThumbCache` (relit `st_mtime` si l'instantané n'a que la seconde).
- `open_history(kind="dir")`, `View("history", query="dir")`, `_enter_history(kind, h)`,
  entrées `fhist` / `fhist:<année>`, `open_history_folder`, `_fhistory` remis à zéro après chaque
  analyse de dossier.
- Non fait : regrouper par dossier ; vignettes jamais calculées et disque débranché (icône).
- Clic : `_history_click` branche sur `p.source == "folder"` : fichier présent → visionneuse ;
  dossier présent sans le fichier → « déplacé, renommé ou supprimé » ; dossier absent → proposition
  d'`open_history_folder` (passe en mode dossier et ouvre le dossier parent, sous-dossiers compris).
  Menu de la photo : *Ouvrir son dossier « … »*. Panneau : *Relire l'historique (dossiers ouverts
  depuis)*. Raccourci Ctrl+Maj+H (`<Control-H>`), entrées *Ouvrir ▾* et *Fichier*.
- Limite : les instantanés d'avant la 2.17 n'ont que la date à la seconde ; la clé du cache des
  vignettes utilise la date exacte, relue sur le disque s'il est branché. Disque débranché, ces
  vignettes ne sont retrouvées qu'après une nouvelle visite du dossier.
- À vérifier :
  - [ ] Ctrl+Maj+H, *Ouvrir ▾*, *Fichier*, entrée *Collections* : la vue s'ouvre, sous-titre (nombre
        d'images, nombre de dossiers ouverts) ;
  - [ ] défilement continu dans 496 000 images (fluidité, pastille de position) ;
  - [ ] années et *Sans date* : bons nombres, bonnes images ;
  - [ ] vignettes disque branché (calculées si absentes) et débranché (cache) ;
  - [ ] clic disque branché → visionneuse, ← → parcourent l'historique ; disque débranché → message ;
  - [ ] *Ouvrir son dossier* ; *Relire l'historique* après l'ouverture d'un nouveau dossier ;
  - [ ] passage historique des dossiers → historique des bibliothèques → album virtuel → retour ;
  - [ ] favoris et tags posés en mode dossier visibles dans l'historique (même clé de chemin) ;
  - [ ] mémoire de l'application après ouverture (≈ 300 Mo au chargement).

### 8.2 Relancer et compléter la suite de tests (priorité 1)

`tests/run_tests.sh` n'a pas tourné depuis l'accordéon. À faire à la fin, sur demande (voir
« Méthode de travail »). Attendu :

- **`test_gui_21.py`, « Photos 5+ : albums et favoris » va très probablement échouer** : il cherche
  « Italie » parmi les enfants directs de `sec:albums`, or dans `tests/fixtures.py` « Italie » est dans
  le dossier « Voyages » (`ZPARENTFOLDER = 2`), donc désormais sous `a:<id>:tree`. Corriger le test en
  parcourant les descendants de `sec:albums`. La ligne `app.tree.item("sec:folders", open=True)` du même
  test est devenue sans objet (inoffensive).
- `regression_gui.py`, `test_gui_v2.py` : sélectionnent `a:12:flat` (« Littoral », dans le dossier
  « Voyages ») ; `selection_set` fonctionne sur une ligne repliée, ils devraient passer.
- **Nouveaux tests à écrire** pour la 2.6 : `_read_disk_dirs` (préfixes `Masters` / `originals`,
  chemins macOS `/Volumes/…`, chemins relatifs Photos, photos hors bibliothèque, « (racine) ») ;
  `_fill_all_dates` (ordre des années, mois sans photo absents, *Sans date*) ; `_branch_view` (bornes
  des mois, décembre) ; `_accordion_open` (voisines refermées, suite de dossiers uniques) ;
  `_on_tree_click` ; `_copy_spec` pour `ty:`, `tm:`, `tu`, `d:` ; arborescence *Albums* (tri, homonymes,
  albums orphelins jamais perdus, total = `len(albums_flat())`) ; largeur de la colonne des nombres.
- **`tests/test_lib.py::test_stats` échouera** (2.10) : il lit les anciennes clés (`cameras`, `iso`,
  `years` en couples) ; le réécrire sur `s["charts"]`, `facets`, `prepare`, `matches`, `snapshot`.
- **Tests à écrire pour les versions 2.7 à 2.17** (aucun n'existe) :
  - 2.7 : `OfflineThumbPreparer` (rien d'écrit dans la bibliothèque, vignettes existantes sautées,
    arrêt sur `cancel()` et bibliothèque inaccessible), `last_known_location`, `_cached_thumbnail` ;
  - 2.8 : `measure_ui_scale` / `_xft_dpi` (valeur forcée par `IPHOTOR_SCALE`), `px`, `fit_window` ;
  - 2.9 : `goto_page` ; `nuages.words_of`, `merge_terms`, `build_store` sur la photothèque de
    démonstration ; `CloudCanvas` (placement) ;
  - 2.9.2 : `tiles.to_world` / `from_world` / `fit_zoom`, `TileStore` sans réseau (cache, échec mis de
    côté), `library_state` ;
  - 2.10 : `stats.prepare` (doublons, rafales, paires RAW + JPEG, années isolées), `compute`, filtrage ;
  - 2.11 : `geo.distance_km`, filtre rayon / écart de dates, `map_around` ;
  - 2.12 : `lieux.Gazetteer` sur une petite base (ville la plus proche, frontière, cache) ;
  - 2.13 / 2.14 : `_build_route` (une étape par jour, `_aggregate` 50 m / 30 min, `towns`, km),
    `_parse_when` ;
  - 2.15 : `_caption_mode` / `common_label`, zones `_hot`, `relocate_missing` (album virtuel, rien
    d'écrit dans la source), `_ro_reason`, `continuous_215` ;
  - 2.16 : `load_history` (index incomplet ou d'un autre schéma ignoré, tri, années), clic selon la
    disponibilité ;
  - 2.17 : `save_snapshot` avec `mtimes`, `iter_snapshots` (fichier abîmé ignoré),
    `load_folder_history` (réunion par chemin, date exacte préférée, date EXIF), `FolderHistoryBrowser`
    (filtres année / sans date / recherche, `page`, `get`), `FolderHistoryThumbCache.thumb_cache_path`.
- Mettre à jour `docs/rapport-tests.md` avec les résultats.

Fini quand : `tests/run_tests.sh` passe entièrement, sur l'écran réel et dans le workflow Windows.

### 8.3 Corriger les échecs de tests connus (priorité 2)

> **Depuis** : les deux suites en cause réussissent dans les suites complètes du 25/12/2026
> (`test_accueil` 36/36, `test_gui_21` 44/44) et du 28/12 (`test_gui_21` 45/45) : ces deux points
> sont à clore après un dernier regard sur l'écran réel.

- **`test_accueil.py`, « accueil 900x560 : aucun élément ne déborde »** : un élément `text` de la page
  d'accueil va de x = 785 à 963 pour une largeur de 888 px (environ 75 px de trop), en haut de page
  (y = 26 à 59). Échec **antérieur à la 2.6** : il existe aussi sur le code de la 2.5.0. Corriger la mise
  en page étroite de `HomePage` (retour à la ligne ou réduction de ce texte).
- **`test_gui_21.py`, « barre d'outils étroite : icônes seules »** : vu en échec sur un écran virtuel
  Xephyr ; la comparaison avec l'écran réel et avec le code de la 2.5.0 a été interrompue. Refaire la
  comparaison : si l'échec n'existe que sur Xephyr, l'expliquer (polices, taille d'écran) ; sinon
  corriger `_layout_toolbar`.

### 8.4 Réparer la version Windows (priorité 2)

- L'étape « Fabrication de l'exécutable » de `.github/workflows/windows.yml` échoue depuis la 2.5.0
  (`AttributeError: 'NoneType' object has no attribute '__dict__'`, dans `dataclasses._is_type`). Les
  tests Windows passent ; seul PyInstaller échoue. Tous les pushs sur `main` sont donc en échec.
- Cause probable : `packaging/build_windows.py`, lignes 66 à 69, charge `iphotor.py` par
  `importlib.util.spec_from_file_location` / `module_from_spec` / `exec_module` **sans** inscrire le
  module dans `sys.modules` avant `exec_module` ; or `@dataclass` (avec `from __future__ import
  annotations`) cherche son module dans `sys.modules`. Correctif : `sys.modules[spec.name] = mod`
  juste avant `spec.loader.exec_module(mod)`.
- **Cause confirmée le 23/12** (sous Linux) : charger `iphotor.py` de cette façon pour mesurer
  l'historique des dossiers a donné exactement la même erreur ; ajouter `sys.modules['ip'] = m` avant
  `exec_module` l'a fait disparaître.
- **V4, étape 1** : le correctif est appliqué (`packaging/build_windows.py` inscrit le module dans
  `sys.modules`), et la CI fait maintenant échouer le workflow quand une suite échoue (A25). Il n'a
  encore tourné sur aucun push : la CI du premier push des commits V4 dira si la fabrication passe.
- Ensuite : faire passer le workflow, puis publier la version suivante (étiquette `vX.Y.Z`) pour que
  l'archive `iphotor-X.Y.Z-windows-x64.zip` soit jointe automatiquement (le workflow ne joint l'archive que sur une
  étiquette). Ou joindre à la main une archive aux releases existantes.
- **Depuis le 25/12/2026** : la CI Windows réussit entièrement (fabrication, essai de l'exécutable,
  toutes les suites), y compris sur `main` et `v5.0.0` le 30/12. Exception : run du 01/01/2027 sur
  `193807c`, un contrôle de `test_gui_v2` en échec (bloc « Pour reprendre (02/01/2027) »). Le mode
  WRITE refuse Windows (`PLATEFORME`). Reste : **essayer l'archive à la main** avant de la joindre.
- Quand l'archive existe : remettre le badge et la section Windows du README, retirer l'avertissement,
  vérifier la page d'accueil (`iphotorlib/accueil.py`, plateformes « Windows 10 / 11 ») et la narration
  de la vidéo (« Disponible pour Debian et Windows »), qui annoncent Windows comme disponible.

### 8.5 Refaire les captures et le tutoriel vidéo (priorité 3)

- Le panneau gauche a changé (albums rangés dans leurs dossiers, *Dossiers* du disque, accordéon).
  `docs/captures/v2/*.png`, `iphotorlib/assets/accueil-*.png` (capture de l'interface dans la page
  d'accueil) et les écrans du tutoriel montrent l'ancien panneau.
- Vidéo : relancer `python3 video/capture/capturer.py`, vérifier les cibles de
  `video/capture/parcours.py` (`biblio-panneau`, `biblio-albums`, `albums-bord` : « Littoral » est
  maintenant dans « Voyages », le parcours ouvre déjà les enfants de *Albums*), adapter la narration de
  `video/scenarios/tutoriel-fr.ts` (« albums, événements et dossiers », clic sur les albums), puis
  refaire la vidéo avec video-studio et mettre à jour `video/tutoriel-fr.youtube.txt`.

### 8.6 Documentation encore à compléter (priorité 3)

- `docs/guide-fonctionnalites.md` : ajouter les sections 2.6 à 2.17 (accordéon et *Dossiers* du disque,
  vignettes hors ligne, HiDPI et vidéos, aller à une page et nuages, carte OpenStreetMap, statistiques,
  photos proches, lieux, itinéraire, écran principal et pastilles, historiques) et mettre à jour la
  ligne « Panneau latéral » des repères.
- Page d'accueil (`iphotorlib/accueil.py`) : elle ne présente pas encore les fonctions 2.9 à 2.17
  (itinéraire, historiques, nuages, photos proches…) ; ses captures datent d'avant la 2.6.
- ~~Description du paquet Debian : mentionner Photos 5 à 10~~ : fait (« Photos 1 à 10 », paragraphe
  du mode WRITE ajouté pour la 5.0.0).
- Guide : les sections 18 à 22 (panneau, historiques, visionneuse, nuages, V4) ont été ajoutées
  depuis ; relire ce qui manque encore pour les 2.9.2 à 2.14 (carte OSM, statistiques, photos
  proches, lieux, itinéraire), en partie dans les sections 6 et 9.
- Notes de la release v2.6.0 sur GitHub : ajouter les problèmes connus (non testé, pas d'archive
  Windows), comme dans le CHANGELOG.

### 8.7 Points à surveiller

- ~~*Albums intelligents* recréé ouvert à chaque modification~~ : corrigé à l'étape 1 de la V4 (A6,
  `refresh_smart_entries` garde l'état des sections). La rubrique s'appelle désormais *Collections
  intelligentes*.
- Une seule ouverture à la fois par niveau peut gêner sur *Événements* (années) ou *Albums* ; si
  l'auteur le souhaite, rendre la fermeture des voisines facultative.
- Dans *Dossiers*, un dossier hors bibliothèque qui porterait le même nom qu'un dossier de la
  bibliothèque serait fusionné avec lui (même clé de chemin) ; rare, à corriger si cela se présente
  (préfixer les chemins hors bibliothèque).
- Les photos dont seul l'aperçu (`Previews/`, `resources/`) a un chemin apparaissent sous ce dossier
  d'aperçu dans *Dossiers*.

### 8.8 Demandes de l'auteur pas encore faites

Tout ce qui a été demandé ou envisagé pendant les versions 2.7 à 2.17 et laissé de côté :

| Sujet | Origine | Ce qu'il faudrait faire |
|---|---|---|
| Rotation dans la grille | 2.15 (touche R) | appliquer la rotation de l'affichage aussi à la vignette, et la mémoriser par photo (fichier d'iphotor, jamais la photo) |
| RAW+JPG en mode dossier | 2.15 (pastilles) | repérer les paires de fichiers voisins de même nom (`IMG_1.CR2` + `IMG_1.JPG`) |
| « Nettoyer » les fichiers introuvables | 2.15 | impossible en lecture seule : iphotor copie la liste ; envisager un album virtuel des introuvables |
| Filtre par bibliothèque dans l'historique | 2.16 | sous-entrées par bibliothèque, ou filtre dans la vue |
| Regrouper l'historique des dossiers par dossier | 2.17 | sous-entrées par dossier ouvert (`roots`) |
| Vignettes jamais calculées, disque débranché | 2.17 | aujourd'hui la vignette d'erreur habituelle ; une icône dédiée « jamais affichée » serait plus claire |
| Historiques réunis | 2.16 / 2.17 | une seule vue « tout ce qui a été vu » (bibliothèques et dossiers), si l'auteur le souhaite |
| Noms des régions en français | 2.12 | GeoNames `alternateNames` est trop gros ; table réduite aux régions (admin1). Le 01/01/2027, l'auteur a choisi les « noms alternatifs » de `cities1000` pour la **recherche** de villes (5.0.1) ; l'affichage des villes et des régions reste en nom GeoNames |
| Mise à jour de GeoNames | 2.12 | **en partie fait le 01/01/2027** : « Mettre à jour la liste des villes… » dans la fenêtre *Localisation GPS*, proposé seulement pour une base de l'ancien format ; pas de mise à jour pour une base déjà à jour (aujourd'hui : supprimer `lieux/` du cache) |
| Purge des vieilles tuiles | 2.9.2 | V4 étape 1 : taille du cache et vidage manuel dans Réglages › Carte ; purge automatique écartée volontairement (consultation hors ligne) |
| Vitesse de lecture de l'itinéraire réglable | 2.14 | aujourd'hui 700 ms par étape |
| Mise à l'échelle HiDPI des dessins du canevas | 2.9.2 | icônes et pastilles faites en V3 ; tuiles : option « Tuiles nettes » (V4 étape 1, désactivée par défaut) ; marqueurs et traits de la carte à vérifier à l'étape 7 |
| Écart de fuseau horaire des dates EXIF | 2.13 | les dates EXIF sont l'heure locale de l'appareil ; l'itinéraire d'un voyage entre fuseaux peut être mal ordonné |
| Trace GPS réelle | 2.13 | l'itinéraire relie les photos à vol d'oiseau ; l'**export** GPX / KML / KMZ existe depuis la 4.1.1 ; depuis la 5.0.0, un GPX enregistré est **lu pour géolocaliser** les JPEG d'un dossier (*Outils › Géolocaliser avec un parcours GPX…*) ; le **tracer sous l'itinéraire** de la carte reste une autre fonction |

### 8.9 V3 « Photo Library Studio » (publiée en 3.0.0 le 24/12/2026)

Demande de l'auteur du 24/12/2026 : refonte graphique et ergonomique complète, ambiance sombre, sans
perte de fonction (cahier des charges en 13 parties, traduit dans
`reports/v3/CAHIER_DES_CHARGES_V3.md`). Tout le suivi est dans `reports/v3/` :

| Document | Contenu |
|---|---|
| `ETAT_INITIAL.md` | version, dépôt, tests, dépendances, paquets, anomalies préexistantes |
| `AUDIT_FONCTIONNEL.md` | chaque fonction classée (vérifiée / non vérifiée / partielle / simulée / absente) |
| `AUDIT_DESIGN.md` | disposition, composants, couleurs, polices, contraintes Tkinter, conflits possibles |
| `DESIGN_SYSTEM.md` | jetons et composants de *Photo Library Studio* |
| `CAHIER_DES_CHARGES_V3.md` | étapes 2 à 7, nouvelles fonctions, critères, risques, décisions |
| `RAPPORT_IMPLEMENTATION.md` | ce qui a été fait, étape par étape |
| `RAPPORT_TESTS.md` | suite de référence (2.17.0) et suites après chaque étape |
| `CAPTURES_AVANT_APRES.md` | captures réelles avant / pendant / après |
| `ANOMALIES_RESTANTES.md` | A1 à A22, état et étape prévue |

Étapes :
1. ✅ Audit (24/12).
2. ✅ Design system (24/12) : `iphotorlib/design.py`, thème sombre « Studio » par défaut au premier
   lancement, échelle typographique sans 8 pt, marges HiDPI, 66 couleurs en dur remplacées, info-bulles,
   correction de l'accueil sombre (A11), `tests/test_design.py`, `fonts-inter` recommandé.
   Commité (`538273b`).
3. ✅ Écran principal (24/12) : indicateur de source, portée de recherche dans le champ, menu ⚙ ;
   panneau groupé (intitulés `grp:…` et lanceurs `run:…` au même niveau, rangés par
   `_regroup_sidebar` ; iid inchangés), rubrique active à barre d'accent, repli en colonne d'icônes
   (F9, `sidebar_collapsed`) ; barre d'outils en 4 groupes, contextuelle (`_pack_toolbar`), bouton
   Plus ; en-têtes de mois dans la grille (`grid_sections`, géométrie `_sec_*`) ; barre d'état
   complète ; icônes à l'échelle HiDPI. Suite : mêmes résultats que la 2.17.0 ; sondes hors dépôt
   sur les parties non exécutées : 67/67 et 41/44 (3 attentes périmées). Commité et poussé.
   Paquet d'essai `iphotor_2.17.0+v3etape3_all.deb` (`IPHOTOR_DEB_VERSION`), installé et jugé bon
   par l'auteur.
4. ✅ Accueil en tableau de bord (24/12) : `HomePage._draw_dashboard` (source, photo du jour lue dans
   le cache des vignettes, chiffres repris du panneau via `_sidebar_count`, accès rapides
   `accueil.QUICK`, photos récentes, sources récentes), données `MainWindow.home_data` relues par
   `HomePage.invalidate` ; présentation conservée sous *Découvrir iphotor* ; A19 : correctif probable
   (`gc.collect()` à la fermeture). **Aucun test exécuté** (demande de l'auteur : tous les tests à la
   fin de l'étape 7, A22 compris) ; 5 vérifications ajoutées à `test_accueil.py`, non lancées.
   Commité (`ced474e`).
5. ✅ Visionneuse (24/12) : fenêtre sombre dans les deux thèmes (`ds.VIEWER`, styles `Viewer*` /
   `VPanel*`), barre supérieure posée sur la photo qui s'efface après 2 s (`_wake_bar`, `_sleep_bar`),
   boutons Diaporama et Rotation (`EXTRA_ACTIONS`), panneau d'informations à droite (touche I,
   `toggle_panel`, `_fill_panel`, `Settings.viewer_panel`) avec lieu GeoNames si installé ; la touche I
   ouvre le panneau, la fenêtre EXIF complète reste accessible. **Aucun test exécuté.**
   Commité (`dfd3045`).
6. ✅ Modules secondaires (24/12) : `ThemedMessagebox` (le nom `messagebox` du module désigne cette
   boîte thémée, même interface ; fenêtre `.iphotor_messageboxN`, boutons `ok`/`yes`/`no`/`cancel`
   enfants directs, reconnus par les bancs d'essai comme une `tk_messageBox`), fenêtre
   `SettingsWindow` (Ctrl+,, mêmes variables que les menus), A15 et A16 corrigées, A7 sauf les tuiles
   de la carte, A8 laissée (offline). Disposition des statistiques, doublons, recherche avancée,
   chronologie non retravaillée. Légende des pastilles : largeur réelle des pastilles (22 px logiques,
   `badge_size`), retour HiDPI de l'auteur. Commité (`615860c`).
7. ✅ Consolidation (24/12) : suite d'interface lancée puis **arrêtée à la demande de l'auteur** (il
   fait lui-même les tests d'interface avec le paquet) ; avant l'arrêt, mêmes résultats que la 2.17.0
   (`regression_gui` 45/49 dont la lecture seule, `test_gui_v2` 38/39, `test_gui_21` 37/41, échecs
   tous dus aux tests périmés) et boîtes thémées validées par les bancs d'essai. Tests périmés réparés
   sans retirer de vérification (A1, A3, A4, A12, A13, A14) ; tests sans interface : tous OK
   (`test_lib` 25/25). `reports/v3/MATRICE_FONCTIONNALITES.md` écrite. Non faits : captures
   « après », mesure A22, confirmation d'A19, suites d'interface après réparation.

Décisions de l'auteur (24/12) : thème sombre par défaut au premier lancement ; groupes du panneau en
intitulés au même niveau ; captures et tests de référence au début de l'étape 2 ; un commit par étape,
sur accord.
### 8.10 V4 « espaces photographiques » (4.0.0, terminée le 25/12/2026)

Demande de l'auteur du 24/12/2026 (cahier des charges écrit pour Codex, repris ici) : faire passer
iphotor de la 3.0.0 à une V4 « studio photographique local » qui explore, analyse, retrouve, raconte
et présente une photothèque **sans jamais toucher aux originaux**. Texte complet et inchangé :
`reports/v4/CAHIER_DES_CHARGES_V4.md`. Tout le suivi est dans `reports/v4/`.

**Trois chantiers** : (1) perfectionner la V3 (fenêtres, ergonomie, HiDPI, performances, fiabilité,
tests GUI, Debian et Windows, captures) ; (2) cinq nouveaux espaces : A collections intelligentes
enrichies, B explorateur EXIF, C carnet de voyages, D catalogues, E recherche visuelle locale
facultative ; (3) licence MIT.

#### Décisions de l'auteur (24/12/2026)

| Question | Décision |
|---|---|
| Titulaire des droits | ligne exacte, à inscrire **telle quelle** : `Copyright (c) 2026 contact@swinux.ch` |
| PDF | conversion de l'ODT par **LibreOffice** quand il est installé ; sinon l'entrée PDF est grisée avec une explication |
| Recherche visuelle | `onnxruntime` + `numpy` **facultatifs**, modèle **DINOv2** téléchargé à la demande |
| Tests | tests **sans interface** à chaque étape ; **suites d'interface à la fin** (étape 7) ; l'auteur essaie lui-même chaque paquet |
| Version | **4.0.0** à la fin ; paquets d'essai `3.0.0+v4etapeN` entre-temps |
| Ordre des étapes | 0 → 1 → 2 → 3 → 4 → **5 → 6** → 7 (le plan de l'étape 0 proposait 6 avant 5 ; l'auteur a préféré la recherche visuelle d'abord, la documentation ensuite) |

#### Fichiers de suivi (`reports/v4/`)

| Fichier | Contenu |
|---|---|
| `CAHIER_DES_CHARGES_V4.md` | texte de l'auteur, tel quel |
| `AUDIT_INITIAL.md` | état de la 3.0.0, tests Linux et Windows, anomalies A5 à A25 à l'entrée |
| `MATRICE_FONCTIONNALITES.md` | chaque fonction demandée : existante, partielle, absente… (état de départ) |
| `ARCHITECTURE_CIBLE.md` | découpage, données, traitements longs, recherche visuelle, navigation |
| `PLAN_IMPLEMENTATION.md` | étapes 0 à 7, décisions demandées et réponses de l'auteur |
| `DEPENDANCES_ET_LICENCES.md` | licences actuelles, propositions PDF et recherche visuelle |
| `ETAPE_1_STABILISATION.md`, `PERFORMANCES.md`, `VALIDATION_GUI.md` | étape 1 |
| `ETAPE_2_COLLECTIONS_EXIF.md` | étape 2 |
| `ETAPE_3_CARNET_VOYAGE.md` | étape 3 |
| `ETAPE_4_CATALOGUES.md` | étape 4, avec les reprises 5 bis à 5 quinquies (demandes de l'auteur pendant l'essai) |
| `ETAPE_5_RECHERCHE_VISUELLE.md` | étape 5 : modèle, mesures, pertinence, absence de réseau |
| `ETAPE_6_LICENCE_DOCUMENTATION.md` | étape 6 : licence MIT et sa diffusion, documentation, points relevés pour l'étape 7 |
| `RAPPORT_FINAL.md` | étape 7 : terminé et testé / non testé / partiel / reporté / anomalies / limites ; critères du § 10 (46 sur 47, 1 en partie) ; livrables du § 11 |
| `MATRICE_FINALE.md` | état réel de chaque fonction de la matrice de départ, avec la preuve (test ou essai) |
| `TESTS_FINAL.md` | exécutions du 25/12 : `run_tests.sh` complet (code 0, 294 s sur le code final), pile Debian pure, `perf_gui` |
| `ANOMALIES_RESTANTES.md` | A26 à A33 : corrigées, ouvertes, limites, non vérifié |
| `CAPTURES_AVANT_APRES.md` | captures réelles 3.0.0 / 4.0.0 (`captures/`, outil `outils/capturer_v4.py`) |
| `exemples/` | carnet et catalogues réellement exportés (images générées) |

#### Étapes faites

| Étape | Commit | Paquet d'essai | État |
|---|---|---|---|
| 0. Audit et plan | `566cfda` | — | ✅ validée |
| 1. Stabilisation de la V3 | `f74bfa6` | `3.0.0+v4etape1` | ✅ validée par l'auteur |
| 2. Collections intelligentes, explorateur EXIF | `be61e53` | `3.0.0+v4etape2` | ✅ validée par l'auteur |
| 3. Carnets de voyages, documents | `19940e7` | `3.0.0+v4etape3` | ✅ validée par l'auteur |
| 4. Catalogues ; carte par journées, plage horaire, 1 photo par page | `3f151d6` | `3.0.0+v4etape4` à `4d` | ✅ validée par l'auteur (« C'est bon, commite ») |
| 5. Recherche visuelle locale | `4b98afa` (avec README, CONTEXT, CHANGELOG) | `3.0.0+v4etape5` (637 408 octets, 35 modules vérifiés) | ✅ essayée par l'auteur (empreinte jugée « très très approximative » sur 83 000 photos ; DINOv2 en cours d'indexation) |
| 6. Licence MIT et documentation | `25ccde2` | — (aucun paquet construit) | ✅ commitée et poussée sur accord (« Commite et pousse ») |
| 7. Audit final, 4.0.0 | `73e88c2`, `9f90e1b` | `4.0.0` publié (release v4.0.0) | ✅ faite le 25/12 (`RAPPORT_FINAL.md`) |

**Étape 1 — stabilisation** (`ETAPE_1_STABILISATION.md`) :
- A5 (fabrication Windows : `sys.modules` avant `exec_module`), A25 (CI : `pwsh`, `$LASTEXITCODE`
  relevé après chaque suite, échec final si une suite échoue ; `test_design` et `fermeture_gui` ajoutés),
  A6 (sections gardent leur état), A23 / A24 (tests réparés sans affaiblissement), A19 (banc
  `tests/fermeture_gui.py`, 4 scénarios), A8 (pas d'effacement automatique, vidage manuel).
- `StudioWindow` appliquée à Statistiques, Doublons, Recherche avancée, Nuages, Comparer, EXIF.
- Statistiques : barre de filtres Année / Appareil / Format / Lieu synchronisée avec les puces et
  les clics ; couverture réelle sous chaque carte EXIF.
- Doublons : filtre de niveau, planche-contact (6 images), comparaison, « Afficher le groupe »,
  rappel « aucune suppression ».
- Chronologie : nombre de jours de prise de vue, ‹ › vers la période voisine, « Voir les N photos »
  (`timeline.active_days`, `timeline.adjacent`).
- Carte : « Tuiles nettes sur écran haute densité » (tuiles du zoom suivant recomposées ; désactivé par
  défaut, 4 fois plus de téléchargements) ; Réglages › Carte : taille du cache et vidage confirmé.
- Mesures sans interface (`tests/perf.py`) : aucune régression ; doublons plus que linéaires
  (5,6 s à 100 000 photos), piste BK-tree si besoin.

**Étape 2 — collections et EXIF** (`ETAPE_2_COLLECTIONS_EXIF.md`) :
- `search.py` : groupes imbriqués (3 niveaux, `MAX_DEPTH`), ancien format lu tel quel ; champs pays,
  région, ville, latitude, longitude (« entre »), fabricant d'objectif, flash (inconnu ≠ « non »),
  programme d'exposition ; `describe`, `iter_rules`, `uses_fields`.
- `photo_place` dans `metadata.sqlite3`, rempli localement par GeoNames (`fill_places`), seulement
  quand une recherche utilise pays / région / ville.
- Métadonnées schéma 3 (`flash`, `exposure_program`, `lens_make`, `xv`) : migration v2 → v3 **sans
  perte** et relecture progressive (une nouvelle analyse relit une fois les photos).
- Interface : éditeur de groupes, compte en direct (0,7 s), *Albums intelligents* renommé
  **Collections intelligentes** (données et iid `smart:N` inchangés), *Dupliquer…*.
- Explorateur EXIF (`exifexplorer.py`, `ExifExplorerWindow`) : 9 champs avec couverture, tableau des
  valeurs, évolution par année (barres à 100 %), *Voir les photos*, *Comparer*.
- Jeu de démonstration enrichi (`tests/fixtures.py`) : objectifs, flash, programme, EXIF incomplets.

**Étape 3 — carnets de voyages** (`ETAPE_3_CARNET_VOYAGE.md`) :
- `voyage.py`, `projets.py` (`projets.sqlite3` : `voyages`, `voyage_photos`, `voyage_jours`) ; un
  voyage ne contient que des références.
- Moteur `iphotorlib/documents/` (modèle, images sans métadonnées, HTML, ODT, DOCX, PDF par
  LibreOffice), `cartefixe.py` (tuiles en cache seulement, attribution OSM).
- `VoyageWindow` (*Outils › Carnets de voyages…*, groupe CARTOGRAPHIE) : liste, présentation,
  journées, photos ; légendes, récits, écarter, plus tôt / plus tard ; aperçu ; export dans un thread
  (`export.check_destination`, nouveau dossier pour le HTML).
- `build-deb.sh` copie les sous-paquets (`iphotorlib/*/*.py`).

**Étape 4 — catalogues et reprises** (`ETAPE_4_CATALOGUES.md`) :
- Moteur étendu : paysage, pied de page, numéros de page, introduction, titres de photo, hauteur
  réglable, disposition éditoriale insécable, fiches, `sortie.py`.
- `catalogue.py` : 13 champs (rien d'inventé : un champ inconnu est omis ou « non renseigné »),
  6 modèles (classique, éditorial, chronologique, géographique, voyage, technique), options
  (colonnes, vignettes, orientation, couverture, numérotations, cartes).
- `CatalogueWindow` (*Outils › Catalogues…*, groupe **PUBLICATION**) : photos réordonnables (Alt+↑/↓,
  Début, Fin, Trier), écarter (Suppr), retirer, ajouter ; 3 onglets ; création depuis la sélection,
  une vue ou un voyage ; aperçu = PDF tiré du même ODT (sinon HTML).
- Reprises demandées par l'auteur pendant l'essai :
  - 4b : « Itinéraire de la vue » réparé (chronologie : `timeline_photos`, `map_by_days`) ; carte
    **classée par journées** (année › mois › jour, villes du jour) ; clic sur un jour = itinéraire et
    photos ; *Créer le carnet…* depuis la carte (`CarnetFromMapDialog`, `voyage_from_map`).
  - 4c : **plage horaire** dans la journée (de … à …, passage de minuit géré) ; option **« 1 photo par
    page (grande) »** du carnet (`carnet.PER_PAGE`).
  - 4d : en ODT (et DOCX, HTML imprimé), photo **centrée verticalement** sur une page maîtresse
    « Photo » aux marges réduites (1,5 cm haut et bas, 1 cm côtés, photo jusqu'à 19 × 24,1 cm en A4).

**Étape 5 — recherche visuelle** (`ETAPE_5_RECHERCHE_VISUELLE.md`) :
- `iphotorlib/visuel.py` ; fenêtre `VisualWindow` ; *Outils › Recherche visuelle…*, lanceur du groupe
  ANALYSE, clic droit › *Photos ressemblantes…* (si activée) ; réglages `visual_enabled` (faux par
  défaut) et `visual_model` (`signature` ou `dinov2`).
- Deux modèles : **empreinte intégrée** (153 valeurs, Pillow seul) et **DINOv2 ViT-S/14 int8**
  (Meta, Apache 2.0, conversion `onnx-community/dinov2-small`, 24 446 700 octets, SHA-256
  `dfce54a8…0f09d61`, jeton de classe 384 valeurs, CPU, 4 fils au plus).
- Index séparé `visuel.sqlite3` (tables `vectors`, `failures`), paquets de 40, arrêt et reprise,
  fichiers modifiés recalculés, introuvables et illisibles listés, *Tout réindexer*, *Supprimer l'index
  visuel…* ; lecture des vignettes 400 px du cache si possible.
- Recherche depuis une photo ou une image du disque (jamais importée) ; 12 à 96 résultats ; exclure la
  source ; pourcentage relatif à la médiane des scores + appréciation.
- `deps.py` : numpy et onnxruntime dans le diagnostic (détectés sans import) ; paquet Debian :
  `python3-numpy`, `python3-onnxruntime` en *Suggests*.
- Résultats (jeu généré de 70 fichiers) : empreinte 28/32 variantes, DINOv2 25/32 ; même famille dans
  les 5 premiers : 98,9 % / 99,5 %. Mesures (500 images) : 12 ms / 103 ms par image, 41 / 139 Mo au
  plus haut ; recherche dans 100 000 vecteurs : 23 / 38 ms avec numpy, 0,56 / 0,75 s sans.
- **0 appel réseau** (sondes sur les sockets) et parcours complet de l'application sous `unshare -rn`
  (sans réseau) réussi ; sources inchangées (empreinte SHA-256 de chaque fichier).
- Tests : `test_visuel.py` 12 tests OK (le test DINOv2 est sauté si le modèle est absent).

#### Étape 5 : ce que l'auteur doit essayer (paquet `3.0.0+v4etape5`)

Installer : `sudo apt install ./dist/iphotor_3.0.0+v4etape5_all.deb` ; pour DINOv2 :
`sudo apt install python3-onnxruntime python3-numpy`, puis *Télécharger le modèle (24 Mo)…*.
Points à regarder (jamais vus à l'écran : la capture est refusée sous Wayland) : disposition de la
page en thème clair et sombre ; activation ; progression, *Arrêter* puis reprise sur une grande
bibliothèque ; *Voir les photos non analysées* ; recherche depuis la sélection et par clic droit ;
*Image sur le disque…* ; nombre de résultats et « Exclure la photo source » ; clic sur un résultat
(visionneuse) ; *Afficher dans la grille* ; changement de modèle ; *Supprimer l'index visuel…* ;
pertinence sur de vraies photos (le jeu de test est synthétique). Ses retours se traitent dans
l'étape 5 (paquets `v4etape5b`…), puis commit sur son accord.

#### Étape 6 — licence et documentation (faite le 25/12, commitée `25ccde2`)

Faits : points 1 à 7 et 9 ci-dessous (`ETAPE_6_LICENCE_DOCUMENTATION.md`) ; `LICENSE` exact ;
README (badge, § 14 Licence, installation, Windows par Python) ; `copyright` DEP-5 vérifié par
génération à part ; `LICENSE.txt` et `LICENCES-TIERS.txt` dans l'archive Windows ; *À propos* ; guide
(§ 6 carte et § 9 statistiques réécrits, § 18 à 23 ajoutés) ; `DEPENDANCES_ET_LICENCES.md` réécrit ;
accueil : Windows n'annonce plus d'exécutable. **Reporté à l'étape 7** : point 8 (captures réelles).
Le texte d'origine de l'étape :

1. `LICENSE` à la racine : **texte officiel MIT**, première ligne de copyright exactement
   `Copyright (c) 2026 contact@swinux.ch`, sans rien ajouter.
2. README : badge MIT, section « Licence » (le **code** d'iphotor est sous MIT ; les dépendances, le
   modèle DINOv2 (Apache 2.0), GeoNames (CC BY 4.0), les tuiles OpenStreetMap (ODbL, © contributeurs
   OSM) et les images de démonstration ont leurs propres conditions et ne sont pas présentés comme
   MIT) ; remplacer la ligne de pied « aucune licence n'est encore en vigueur ».
3. Paquet Debian : fichier `copyright` (format DEP-5) dans `packaging/build-deb.sh`, licence MIT ;
   vérifier la description (elle parle encore de « Photos 1 à 4 », § 8.6) ; Windows : joindre
   `LICENSE` à l'archive (`build_windows.py`).
4. `reports/v4/DEPENDANCES_ET_LICENCES.md` à compléter : chaque dépendance (Pillow, numpy,
   onnxruntime, LibreOffice, GdkPixbuf, pillow-heif, exiftool, rawpy, VLC…) et chaque ressource
   (DINOv2, GeoNames, OSM, polices Inter) avec sa licence et son usage.
5. `docs/guide-fonctionnalites.md` : relire les sections V4 (collections, EXIF, carnets, carte par
   journées, catalogues, recherche visuelle sont écrites) ; ajouter les sections 2.6 à 2.17 toujours
   manquantes (§ 8.6) ; ligne « Panneau latéral » des repères (groupes PUBLICATION, lanceurs V4).
6. Installation Debian et Windows dans le README : dépendances facultatives V4 (LibreOffice, numpy,
   onnxruntime), Windows sans numpy ni onnxruntime (empreinte seule), aucune archive annoncée tant
   que la CI ne l'a pas construite et essayée.
7. Page d'accueil (`iphotorlib/accueil.py`) : présenter les espaces V4 si l'auteur le souhaite.
8. Captures : **réelles uniquement**, faites à l'étape 7 avec les tests d'interface (outil
   `reports/v3/outils/capturer_v3.py` ; sous Wayland, `PIL.ImageGrab` échoue : passer par l'écran
   virtuel Xwayland/Xephyr comme en V3).
9. README, CONTEXT, CHANGELOG à jour ; rapport d'étape `reports/v4/ETAPE_6_LICENCE_DOCUMENTATION.md`.

#### Étape 7 — audit final (faite le 25/12/2026, non commitée)

**Ce qui a été fait** (détail dans `reports/v4/RAPPORT_FINAL.md` et `TESTS_FINAL.md`) :
- `APP_VERSION = "4.0.0"` ; README, CHANGELOG (`## [4.0.0] — 2026-12-25`), CONTEXT à jour.
- **A26** : `test_gui_v2` restait bloqué après B7 (dialogue « Album intelligent » renommé « Collection
  intelligente » à l'étape 2) : c'était la cause des CI Windows arrêtées à 40 min (journal du
  25/12 : dernier contrôle B7, puis 38 min sans rien). Test corrigé (67/67 en 40 s) ;
  `gui_harness.on_modal` signale désormais un échec et ferme le dialogue modal au lieu de bloquer.
- **A27** : `windows.yml` fabrique et essaie l'exécutable **avant** les tests d'interface (limite propre
  de 25 min, travail à 60 min) ; l'archive n'est jointe à une release que si tout réussit. Pas encore
  exécutée (pas de push).
- **A28** : DINOv2 int8 ne s'ouvre pas avec l'onnxruntime 1.21 de Debian (`ConvInteger(10)`).
  `iphotorlib/visuel.py` : `DINO_VARIANTS` (int8 préférée, uint8 de secours, SHA-256 chacune),
  `usable_variant`, `index_key` (`dinov2` / `dinov2-u8` : vecteurs non mélangés, cosinus médian 0,984
  entre les deux) ; `install_model` télécharge la variante suivante si la première ne s'ouvre pas.
  Téléchargement de `model_uint8.onnx` approuvé par l'auteur. Test `test_variante_compatible`.
  L'index int8 de l'auteur (onnxruntime de pip) reste valable.
- **A29** : `perf_gui.py` forcé en pagination (il attendait toujours la limite en défilement continu).
- **A32** : légende des statistiques « partie foncée » → « partie grise » (fausse en thème sombre).
- **A34** : onglets `ttk.Notebook` (Catalogues, Nuages) stylés par le thème (ils restaient gris clair de Tk,
  texte blanc, en thème sombre) — vu sur les captures.
- Nouvelle suite **`tests/test_gui_v4.py`** (42 contrôles), ajoutée à `run_tests.sh` et à la CI ;
  `run_tests.sh` compile aussi `iphotorlib/*/*.py`.
- `run_tests.sh` complet sur Xephyr, sur le code final : code 0 en 294 s (120 tests, 250 contrôles d'interface) ;
  suites sans interface aussi réussies sur la **pile Debian pure** (`python3 -S` +
  `PYTHONPATH=/usr/lib/python3/dist-packages` : Pillow 11.1, numpy 2.2.4, onnxruntime 1.21).
  Attention : Pillow 12.2 est dans `/usr/local`, `python3 -s` ne l'écarte pas.
- `perf_gui` : 100 000 photos → première page 0,34 s, dessin de la grille 15 ms (A22), 252 Mo.
- Captures réelles 3.0.0 / 4.0.0 (Xephyr de taille exacte) ; exemples exportés dans `reports/v4/exemples/`.

**Fait ensuite** : commit `73e88c2` et push (25/12). La CI Windows 51821807141 a réussi la fabrication et
l'essai de l'exécutable (A5, A26, A27 confirmés), puis échoué sur `test_gui_v2` D3 : la démo générée
sous Windows enregistre des chemins en « \\ » que `to_linux` ne rattachait pas (A36, corrigé, avec
`test_rattachement` dans `test_core`). Relevés aussi : A35 (`test_gui_v2` parfois en échec sous Linux,
2 fois sur 8) et A37 (`run_tests.sh` renvoie toujours 0).

**Publication (25/12)** : CI Windows 51825237036 entièrement réussie après A36 ; `.deb` 4.0.0
fabriqué et vérifié ; étiquette `v4.0.0` et release avec le `.deb` seul. L'auteur a choisi de ne pas
joindre l'archive Windows avant un essai à la main : l'étape « Joindre l'archive » de la CI attend
désormais la variable de dépôt `JOINDRE_ARCHIVE_WINDOWS` = `oui`. README mis à jour (phrase
« Tant que la release… » retirée).

Plan d'origine de l'étape (pour mémoire) :

Relevé le 25/12 (à traiter ici) : la **CI Windows** du push du 24/12 (exécution 51677503442) a
réussi compilation, portabilité et **tests unitaires**, puis les **tests d'interface** ont été annulés
à la limite de 40 min : une suite bloque sous Windows (fenêtre restée ouverte ?) et la fabrication
n'a pas été tentée. Chercher la suite en cause (journal de l'étape), limiter le temps par suite,
envisager la fabrication avant les tests d'interface. Vérifier aussi **DINOv2 avec
`python3-onnxruntime` 1.21 de Debian** (`python3 -s`, le modèle mesuré à l'étape 5 tournait sous
onnxruntime 1.24.3 de pip) et les essais avec Pillow 11.1 de Debian (le poste de l'auteur charge
Pillow 12.2 et onnxruntime 1.24.3 de pip).

1. **Toutes les suites** sous Linux : `tests/run_tests.sh` complet, y compris `regression_gui.py`,
   `test_gui_v2.py`, `test_gui_21.py`, `test_accueil.py`, `fermeture_gui.py 3` (A19), `perf_gui.py
   10000 50000 100000` (A22 : dessin de la grille ≤ 50 ms, mémoire) ; les suites d'interface de la
   V3 n'ont pas été relancées après leurs réparations (A3, A4, A12, A13, A14).
2. **Tests d'interface des espaces V4**, à écrire et lancer (aucun n'existe) : éditeur de groupes et
   compte en direct, duplication ; explorateur EXIF (double-clic, comparaison, thèmes) ; carnets
   (création depuis la sélection, une vue, la carte ; textes ; plus tôt / plus tard ; aperçu ; 4
   formats) ; carte par journées et plage horaire ; catalogues (création, réordonnancement multiple,
   modèles, aperçu, 4 formats) ; recherche visuelle (banc `gui_harness`, déjà essayé par script
   pendant l'étape 5) ; **non-modification des sources** à chaque parcours (`helpers.snapshot()`).
3. **CI Windows** : pousser, vérifier que les tests passent et que la fabrication de l'exécutable
   réussit (A5) ; essayer l'archive avant toute annonce ; LibreOffice sous Windows (`Program Files`).
4. Captures **avant (3.0.0) / après (V4)**, en thèmes clair et sombre, tailles 1366, 1920 et HiDPI.
5. Rapports : `RAPPORT_FINAL.md` (terminé et testé / implémenté non testé / partiel / reporté /
   anomalies / limites), `MATRICE_FINALE.md` (statut réel de chaque fonction du cahier des charges),
   `TESTS_FINAL.md`, `ANOMALIES_RESTANTES.md`, `CAPTURES_AVANT_APRES.md`.
6. Vérifier un par un les **critères d'acceptation** du § 10 du cahier des charges (qualité,
   collections, EXIF, carnet, catalogues, recherche visuelle, licence, lecture seule).
7. Sur accord : `APP_VERSION = "4.0.0"`, README (badge, « Version actuelle », retrait des
   avertissements « en cours »), CHANGELOG `## [4.0.0]`, CONTEXT, `.deb` 4.0.0, commit, étiquette
   `v4.0.0`, push, release GitHub avec le `.deb` (et l'archive Windows seulement si elle est
   construite et essayée).

#### Limites et points connus de la V4 (à reporter dans `ANOMALIES_RESTANTES.md`)

- Le trait d'accent des groupes de l'éditeur de collections garde l'ancienne couleur si le thème
  change fenêtre ouverte (jusqu'à la réouverture).
- Les nouveaux champs EXIF (flash, programme, fabricant d'objectif) n'apparaissent qu'après une
  nouvelle analyse des métadonnées.
- Carnets et catalogues : les informations des photos sont **figées à l'ajout** (retirer puis
  rajouter pour les mettre à jour ; une commande « Relire les informations » pourra suivre) ; *Plus
  tôt / Plus tard* agit dans une journée seulement ; les cartes figées dépendent des tuiles déjà vues
  (fond uni et note « Fond de carte incomplet » sinon) ; un DOCX relu par LibreOffice peut compter
  une page de plus que le PDF (tiré de l'ODT).
- Recherche visuelle : pas de recherche par mots (il faudrait un modèle texte-image de type CLIP,
  écarté) ; l'empreinte intégrée ne reconnaît pas le sujet et réagit aux forts changements de
  luminosité ; DINOv2 sensible aux recadrages forts, aux rotations et aux fortes compressions ;
  pertinence mesurée seulement sur un jeu synthétique ; tous les vecteurs de la source sont chargés en
  mémoire (154 Mo pour 100 000 photos avec DINOv2) ; Windows : empreinte seule (archive sans numpy ni
  onnxruntime).
- Dates EXIF en heure locale de l'appareil : la plage horaire et les journées d'un voyage entre
  fuseaux peuvent être décalées (§ 8.8).
- ~~`run_tests.sh` ne compilait pas `iphotorlib/documents/*.py`~~ (corrigé à l'étape 7) ; ruff signale un import inutile préexistant (`cartefixe`) et deux variables
  inutilisées (`h`, `t`).
- Le jeu de démonstration de la recherche visuelle, des carnets et des catalogues est entièrement
  généré (aucune photo réelle) : documenté dans chaque rapport d'étape.

### 8.11 Export vidéo (4.1.0) et ses suites (4.1.1 à 4.1.5)

#### 4.1.5 (publiée le 28/12) : sablier du bouton « Créer la vidéo… »

- `GeoWindow.make_video()` active le sablier dès le clic, avant le dialogue de réglages ; l’annulation
  du dialogue ou une erreur avant la fabrication le restaure immédiatement. `MainWindow.make_video()`
  conserve l’état pendant la tâche `TaskDialog`, puis le restaure dans son callback `finished`, avant
  les messages de succès, d’annulation ou d’erreur.
- Le bouton est désactivé pendant le traitement pour éviter les lancements multiples. Une carte
  ouverte ou recréée pendant la tâche reprend le sablier ; la fermeture de la carte ne provoque pas
  d’erreur Tk. La version 4.1.5 est publiée avec le `.deb` seul.
- Vérifications : essai graphique ciblé **10/10** (réglages, tâche factice, annulation, erreur,
  carte fermée/reouverte) ; `test_video` (**38 tests**), `test_v4` (**21 tests**), compilation et
  `git diff --check`.

#### 4.1.4 (publiée le 28/12) : vignette de parcours sur les photos

- En mode **Carte et photos**, `_photo_vignette()` compose en bas à droite une miniature du parcours
  du jour avec un repère à la position GPS réelle de la photo. Le fond et le tracé sont mis en cache
  par journée ; seule la miniature avec repère est copiée pour chaque photo.
- `_photo_map_points()` ajoute deux extrémités GPS aux points de cadrage de la journée, sans les
  traiter comme des arrêts. Les calculs `required_tiles`/`coverage` utilisent ce cadrage ; la vignette
  réutilise la ressource de carte, sans lecture de tuiles supplémentaire pendant le rendu. L'export
  ne télécharge rien. Les photos sans GPS gardent le parcours sans repère ; le mode diaporama seul
  n'a pas de vignette. L'attribution OpenStreetMap est conservée.
- Vérifications : `test_video` (38 tests), dont rendu avec repère, photo sans GPS, diaporama et MP4
  hors ligne avec vignettes.

#### 4.1.3 (publiée le 27/12) : contexte Wikipédia, zoom des cartes et préchargement allégé

- Le préchargement réutilise les tuiles moins détaillées déjà en cache via `upscale`, puis ne
  télécharge que les tuiles exactes encore indisponibles. Le dialogue distingue la durée du MP4 du
  temps réseau.
- Nouveau choix mémorisable **Zoom des cartes** : automatique (16 maximum), 15, 16 ou 17. Le zoom est
  un plafond de détail, pas un zoom forcé des séquences.
- **Contexte Wikipédia** : `wikipedia.py` interroge `fr.wikipedia.org` seulement après confirmation
  du nom saisi, conserve les deux premiers paragraphes sans titres de sections et raccourcit le texte.
  Le résultat est relu avant insertion, puis enregistré dans `wikipedia/wikipedia.json`. La diapo
  remplace la période redondante par le texte, le titre de l'article, son URL et « extrait raccourci ».
  Aucune coordonnée GPS n'est envoyée ; `make_plan(wiki=)` et le rendu n'effectuent aucun appel réseau.
- Vérifications des préchargements et du zoom : 45 tests ciblés non graphiques, `test_video` (30 tests)
  et essai du dialogue avec zoom 15 et préchargement allégé (6/6).
- Vérifications du contexte : 5 tests ciblés, `test_video` (35 tests) et essai graphique du bouton,
  des deux confirmations, de la relecture, du cache et de la propagation au plan.

#### 4.1.2 (publiée le 27/12) : préparation des tuiles de la vidéo

- Le dialogue de vidéo propose **« Préparer les tuiles… »** : `video.required_tiles()` calcule les
  tuiles exactes de la vue d'ensemble et des journées, puis `tiles.preload_tiles()` télécharge sur
  confirmation seulement les manquantes (deux connexions au maximum, annulation, limite de 1 000).
- Le bouton affiche la progression et recalcule les absentes pour les réglages actuels. L'export
  vidéo reste hors ligne ; le préchargement est une action séparée.
- Vérifications du 27/12 : 43 tests ciblés non graphiques, `test_video` (28 tests) et
  `test_gui_video` (19/19), plus un essai du bouton avec téléchargement simulé (4/4).

#### Ce qui a été fait

**4.1.0 (publiée le 26/12/2026)** — cahier des charges `reports/v4.1/CAHIER_DES_CHARGES_EXPORT_VIDEO.md`,
validé le 25/12 (« Oui, toutes »), 5 étapes :

| Étape | Contenu | Commit | Essai |
|---|---|---|---|
| 1 | `iphotorlib/video.py` (plan, composition, ffmpeg, arrêt, fichier partiel) ; `cartefixe` (fond sans tracé, `view`, `coverage`) | `c244d21` | — |
| 2 | « Créer la vidéo… » de la carte, `VideoDialog`, page « Photos de la vidéo » (`VideoPickDialog`, cases à décocher, demande de l'auteur après des photos « parasites »), fabrication en arrière-plan (`TaskDialog`), bilan, confirmation en quittant | `fc89192` | `v41etape2`, `v41etape2b` |
| 3 | Vidéo d'un carnet (« Exporter… › Vidéo (MP4)… » : ordre, titres et textes des journées, légendes, photos écartées absentes) ; diaporama seul, musique ; **zoom visible dans la visionneuse** (demande de l'auteur : boutons − / niveau / +, vue d'ensemble cliquable) | `7e411c3` | `v41etape3` |
| 4 | `Suggests: ffmpeg, libreoffice-writer` ; recherche d'`ffmpeg` sous Windows (`_windows_candidates` : à côté de l'exe, Program Files, WinGet, Chocolatey, Scoop, `C:\ffmpeg`) ; *Aide › Diagnostic* ; documentation | `ad2ffab` | `v41etape4` |
| 5 | `test_video.py`, `test_gui_video.py`, `mesure_video.py`, vidéo d'exemple `reports/v4.1/exemple/`, `RAPPORT_FINAL.md` (8 critères sur 9, HiDPI en partie) | `739021d` | — |
| Publication | libx264 limité à 8 fils (décision de l'auteur : pic mémoire d'ffmpeg 1 150 → 742 Mo, 92,1 → 93,5 s pour 3 min de 1080p) ; étiquette `v4.1.0`, release | `9c8a540` | paquet `4.1.0` |

**4.1.1 (publiée le 26/12/2026)** — demandes de l'auteur après ses essais de la 4.1.0 :

| Demande | Réalisation | Où dans le code |
|---|---|---|
| Option « photos sans coordonnées » décochée par défaut | `VideoDialog.nogps` à `False` | `iphotor.py`, `VideoDialog.__init__` |
| Texte de présentation du carnet sur l'image de titre | `make_plan(intro=)` (durée + 0,3 s par mot, 8 s au plus, 6 lignes) ; `_card_title` | `video.py` ; `video_from_carnet` lit `projets.get(vid)["description"]` |
| Éviter les cartes en fond uni | **1er essai abandonné** (`cached_zoom`, commit `114f8cb` : baisser le zoom au niveau du cache rendait les déplacements indécelables, capture de l'auteur à Peschici). **Solution gardée** : zoom détaillé de la 4.1.0, tuile absente remplacée par la partie agrandie (bicubique) d'une tuile moins détaillée du cache | `cartefixe.render(upscale=True)`, `coverage(upscale=True)`, `_ancestor`, `_upscaled` ; zoom stocké dans le plan (`data["zoom"]`) |
| Nombre exact de photos dans la vidéo | stats de l'image de titre recalculées après exclusions : photos retenues, journées, période, distance ; photo de fond parmi les retenues | fin de `make_plan` |
| Parcours complet à la fin, sans les cercles | séquence `route` (4 s, `ROUTE_S`) avant `end`, mêmes journées que la vue d'ensemble, tracé seul | `make_plan`, `_overview_frame(final)` |
| Export du parcours GPX, KML, KMZ | bouton « Parcours… » de la barre de l'itinéraire ; un `trkseg` / `LineString` par journée (heure de chaque point, UTC), arrêts en `wpt` / `Placemark` ; ni photo ni chemin ; garde-fou `check_destination`, fichier temporaire puis `os.replace` ; dossier mémorisé (`Settings.route_dir`) | `iphotorlib/parcours.py`, `GeoWindow.export_route` |
| Journées comme clé de filtrage d'un lieu | classement *Lieux* : une ville photographiée plusieurs jours a un nœud par journée (« samedi 23 mars 2012 · 92 ») ; clic → itinéraire de ce seul jour | `GeoWindow._rebuild_names` (iid `….dN`) |
| Mini-carte contextuelle (inset) des données EXIF-GPS | en haut de la fenêtre EXIF : vue locale (zoom 16, sinon 13, sinon 10, tuiles agrandies au besoin), repère, encart régional zoom 7 avec un cadre rouge, attribution ; clic → `map_around` | `cartefixe.point_map`, `ExifDialog._inset` |

Tests de la 4.1.1 : `test_parcours.py` (4 tests) ; `test_video.py` passe de 21 à 27 tests ; les deux
sont dans `run_tests.sh` et la CI Windows. Essai scripté dans l'application à 1366 × 768 (bouton
« Parcours… » visible en entier, trois formats écrits, journées sous un lieu avec des noms simulés,
fenêtre EXIF avec sa mini-carte, sources inchangées, aucune erreur Tk). **Toutes les suites réussies
le 26/12** (résultats au § 8.11, « Résultats des tests »).

#### Résultats des tests (28/12/2026, 4.1.5)

Suite complète relancée sur la 4.1.5 récupérée de GitHub : `sh tests/run_tests.sh` sous Xephyr
(1600 × 1000), Debian 13, en 328 s. Le script renvoie toujours 0 (A37) : chaque ligne a été lue,
aucun « ÉCHEC ». Jusque-là, les 4.1.2 à 4.1.5 n'avaient été vérifiées que par des tests ciblés.

| Suite | Résultat |
|---|---|
| `test_lib`, `test_core`, `test_osutil`, `test_design`, **`test_v4`** | 25, 7, 13 (1 ignoré), 8, **21** OK |
| `test_carnets`, `test_catalogues`, `test_visuel` | 12, 17, 13 (1 ignoré) OK |
| **`test_video`** (38), `test_parcours` (4), `test_photos_versions` (8) | OK |
| Non-régression 1.x, parcours V2, 2.1, accueil | 49/49, 67/67, 44/44, 36/36 |
| Espaces V4, export vidéo 4.1, fermetures | 42/42, 19/19, 12/12 |
| Cohérence de l'index (démo) | cohérent |

CI Windows : réussie sur `main` et sur chaque étiquette de `v4.1.2` à `v4.1.5` (27 et 28/12).

**Incident pendant la suite** : la fenêtre Xephyr a montré Firefox sur « Fichier introuvable »
(`/tmp/iphotor-gui-…/destination/galerie/index.html`), avec d'autres onglets « Album : Littoral ».
Cause : après un export (galerie HTML de `test_gui_21`, albums), iphotor ouvre le résultat par
`osutil.open_external` → `xdg-open` → navigateur par défaut du système (Firefox chez l'auteur, avec
son profil). Les suites ne neutralisent pas cette ouverture, et le dossier temporaire est effacé à
la fin du test. Aucun test n'a échoué pour autant. **Corrigé le 28/12** (point 2 ci-dessous).

#### Résultats des tests (26/12/2026, 4.1.1)

`sh tests/run_tests.sh` sous Xephyr (1600 × 1000), Debian 13, en 333 s. Le script renvoie toujours 0
(A37) : chaque ligne a été lue, aucun « ÉCHEC ».

| Suite | Résultat |
|---|---|
| `test_lib`, `test_core`, `test_osutil`, `test_design`, `test_v4` | 25, 7, 13 (1 ignoré), 8, 18 OK |
| `test_carnets`, `test_catalogues`, `test_visuel` | 12, 17, 13 (1 ignoré) OK |
| **`test_video`** (27), **`test_parcours`** (4), `test_photos_versions` (8) | OK |
| Non-régression 1.x, parcours V2, 2.1, accueil | 49/49, 67/67, 44/44, 36/36 |
| Espaces V4, export vidéo 4.1, fermetures | 42/42, 19/19, 12/12 |
| Cohérence de l'index (démo) | cohérent |

#### Ce qui reste à faire (dans l'ordre conseillé)

1. ~~Publier la 4.1.1~~ : fait le 26/12 (étiquette `v4.1.1`, release avec le `.deb` seul).
2. ~~Tests d'interface sans navigateur~~ : **fait le 28/12**. À l'import, `tests/gui_harness.py`
   remplace `osutil.open_external` et `osutil.open_video` (iphotor les appelle par le module, aux
   14 endroits de `iphotor.py`) par des fonctions qui notent la cible dans `gui_harness.OPENED` sans
   rien lancer, sous Linux comme sous Windows (`os.startfile`). Toutes les suites d'interface
   importent ce module. `test_gui_21` vérifie que l'ouverture de la galerie est demandée
   (45 contrôles). Vérifié avec un faux `xdg-open` et un faux `vlc` en tête du `PATH`, qui notaient
   chaque appel : aucun appel pendant `test_gui_21` (45/45), `test_gui_v4` (42/42), `test_gui_video`
   (19/19) et la non-régression (49/49) ; aucun navigateur lancé. Non relancées après la
   correction : `test_gui_v2`, accueil, fermetures (elles importent le même module). Les autres
   suites peuvent désormais vérifier leurs ouvertures avec `OPENED`.
2 bis. **Suites d'interface des nouveautés 4.1.1 à 4.1.5** : ajouter à `test_gui_video.py` (ou une
   nouvelle suite) l'export du parcours depuis la carte, les journées sous un lieu (noms de lieux
   simulés ou petit dictionnaire GeoNames de test), la fenêtre EXIF avec sa mini-carte, le parcours
   final et le nombre de photos dans une vraie vidéo (4.1.1) ; le bouton *Préparer les tuiles…*
   avec téléchargement simulé (4.1.2) ; *Contexte Wikipédia…* avec `fetch` simulé, ses deux
   confirmations et le cache, et le choix du zoom mémorisé (4.1.3) ; le sablier, l'annulation et la
   carte rouverte (4.1.5). `test_gui_video` (19 contrôles) n'en touche aucun : seuls des essais
   ciblés hors dépôt ont été faits.
3. **Windows** : la fabrication d'une vidéo n'a jamais été essayée sous Windows (ffmpeg absent de la
   machine de la CI : les 6 tests de fabrication y sont ignorés). Installer ffmpeg dans le workflow
   (`choco install ffmpeg` ou `winget`) pour les lancer, puis essayer à la main. L'archive Windows
   reste à essayer à la main avant d'être jointe à une release.
4. **HiDPI à l'échelle 2** : dialogue de la vidéo, page de choix des photos, mini-carte EXIF (taille
   `px(320) × px(200)`, `scale=UI_SCALE`) jamais essayés à l'échelle 2.
5. **Mémoire d'ffmpeg** : 742 Mo en 1080p à 8 fils, toujours au-delà de l'objectif de 500 Mo du cahier
   des charges ; pistes : 4 fils (629 Mo, plus lent), `-rc-lookahead` plus court, preset `fast`.
6. **Mesures sur de vraies photos** (4 à 8 Mo, HEIC, RAW) : les mesures du rapport portent sur des
   photos générées légères.
7. **Dialogue « Créer le carnet… » de la carte** : son option « photos sans coordonnées » est encore
   cochée par défaut (seule celle de la vidéo a été décochée) ; à aligner si l'auteur le souhaite.
8. **Journées sous les lieux** : faites au niveau de la ville seulement (pas des régions ni des pays),
   et seulement quand la ville a plusieurs jours ; à étendre si l'auteur le demande.
9. **Mini-carte EXIF** : pas de zoom ni de déplacement ; rendue dans le fil de l'interface (quelques
   tuiles lues, rapide) ; fond uni si la zone n'a jamais été affichée dans la carte.
10. **Tuiles agrandies** : floues au-delà de 2 niveaux ; zoomer une fois sur la journée dans la carte
    d'iphotor met les tuiles nettes en cache. Les cartes figées des carnets et catalogues n'utilisent
    pas encore `upscale` (elles gardent le fond uni) : à proposer.
11. **Parcours exporté** : heures écrites en UTC à partir des dates d'iphotor (l'heure EXIF est l'heure
    locale de l'appareil : même réserve de fuseau qu'au § 8.8) ; pas d'altitude (non tenue dans
    l'index de la carte) ; c'est l'ordre des photos, pas une trace enregistrée.
12. **Numérotation des journées** sur une longue période (« Jour 1 », « Jour 110 ») : règle des carnets
    gardée telle quelle ; à revoir si l'auteur le souhaite.
13. Anomalies antérieures toujours ouvertes : A35 (échecs intermittents de `test_gui_v2`), A37
    (`run_tests.sh` renvoie toujours 0 : lire chaque ligne) ; CI Windows du 25/12 sur `main` : un
    contrôle de `test_gui_v2` a échoué une fois (renommage du faux disque refusé par Windows, fichier
    sans doute encore ouvert), réussi sur l'étiquette au même moment : intermittent, à surveiller.
14. Pistes du cahier des charges laissées hors périmètre (§ 11) : extraits des vidéos de la
    photothèque, montage à la main, voix off, autres formats que MP4, publication en ligne.
15. **Licence du texte Wikipédia (4.1.3)** : la diapo affiche « Source : Wikipédia — *titre* (extrait
    raccourci) · *URL* », sans nommer la licence (CC BY-SA 4.0, citée seulement dans le README). Un
    extrait raccourci est une adaptation : à faire valider par l'auteur (ajout de « CC BY-SA 4.0 »
    sur la diapo, mention dans le bilan de la vidéo), sans publier d'attribution non vérifiée.
16. **Wikipédia et la règle « pas de dépendance Internet supplémentaire »** : la recherche est une
    nouvelle connexion (`fr.wikipedia.org`), sur confirmation seulement, et l'export reste hors
    ligne. Décision prise dans une autre session ; la consigner telle quelle au § 2 si l'auteur la
    confirme, ou prévoir un réglage qui la désactive comme `map_tiles`.
17. **Politique d'usage des tuiles OpenStreetMap (4.1.2, 4.1.3)** : le préchargement télécharge
    jusqu'à 1 000 tuiles d'un coup (deux connexions), et le zoom maximal propose 17. La politique
    d'OSM restreint le téléchargement en masse et le préchargement aux zooms élevés : à vérifier sur
    le texte en vigueur, puis abaisser la limite ou retirer 17 si besoin.
18. **Sablier (4.1.5)** : essayé sous Linux seulement ; à voir sous Windows et à l'échelle 2.
19. **Vignette de parcours (4.1.4)** : taille fixe, non essayée en 720p ni au format portrait ;
    position en bas à droite possiblement sur la légende d'une photo : à regarder sur une vraie vidéo.
20. **Paquets des 4.1.2 à 4.1.5** : publiés par l'autre session ; leurs SHA-256 ne sont consignés
    que dans les notes de release. L'archive Windows n'est toujours jointe à aucune release.

### 8.12 Programme du 29/12/2026 : READ ONLY / WRITE et GPS Geotagging

**Origine.** Remis par l'auteur le 28/12/2026 au soir, avec la consigne : « ne commence rien ce
soir, si demain j'oublie rappelle-moi ce que l'on doit faire ». Cahier des charges complet, texte de
l'auteur : `reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md` (rédigé « pour Codex » ; à appliquer
ici tel quel, en l'adaptant à la pile réelle : Python, Tkinter, `iphotorlib/`).

**Objectif.** Garder la lecture seule comme mode normal, et ajouter un mode WRITE séparé,
explicitement demandé, limité aux fichiers choisis un par un. Première fonction : **ajouter ou
corriger les coordonnées GPS EXIF** d'une photo (carte avec marqueur déplaçable, recherche d'un lieu,
saisie latitude / longitude, altitude facultative), **dans le fichier original**, après une
**sauvegarde vérifiée** (SHA-256), avec relecture après écriture et **restauration exacte**. JPEG
d'abord ; TIFF, HEIC, DNG / RAW seulement après validation ; vidéos hors périmètre. Moteur prévu :
ExifTool, appelé sans shell.

**Phases, dans l'ordre imposé** (aucune ne commence si la précédente échoue) :

| Phase | Contenu | Livrables |
|---|---|---|
| **0 — demain** | **Audit complet du dépôt, aucune modification du code** : architecture, dépendances, moteur lecture seule, accès aux fichiers, identité des photos, chemins et permissions, EXIF, caches, bases, bibliothèques Apple, tests, installation | `docs/audit/WRITE_ARCHITECTURE_AUDIT.md`, `docs/audit/EXISTING_READ_ONLY_ARCHITECTURE.md`, `docs/audit/WRITE_IMPLEMENTATION_PLAN.md` ; présenter conclusions et plan **avant** toute implémentation |
| 1 | Séparation READ ONLY / Write Service ; contrôle strict des chemins (chemin réel, racine autorisée, `../`, liens symboliques, fichier inchangé) ; contrat `inspect`, `preview`, `backup`, `write`, `verify`, `restore`, `history` ; ExifTool sans shell, délai, version | tests de sécurité |
| 2 | Gestionnaire de sauvegardes : copie complète vérifiée (taille, SHA-256), manifeste JSON, hors des dossiers indexés ; écriture dans un temporaire puis remplacement contrôlé ; restauration octet pour octet | tests : disque plein, permission, verrou, interruption, modification externe |
| 3 | Section « Localisation GPS » de la fiche photo ; conversions décimal / DMS, références N/S/E/O, altitude ; seuls `GPSLatitude(Ref)`, `GPSLongitude(Ref)` (et l'altitude sur demande) ; prévisualisation et confirmation obligatoires ; 13 étapes d'écriture | |
| 4 | Protection des bibliothèques Apple (jamais `Photos.sqlite`, ni bases, ni aperçus) ; formats activés seulement s'ils sont testés, détection par le contenu ; pixels, orientation, ICC, MakerNotes préservés | |
| 5 | Historique dans la fiche et vue globale ; statuts `PENDING`, `BACKUP_CREATED`, `WRITING`, `VERIFIED`, `FAILED`, `RESTORED`, `RECOVERY_REQUIRED` | |
| Fin | 8 documents (`docs/architecture/`, `docs/security/`, `docs/testing/`, `docs/compatibility/`), README, CHANGELOG, guide ; rapport `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md` avec la matrice à quatre états | |

**Ce que l'on sait déjà (relevé le 28/12, sans audit).**
- iphotor lit déjà l'EXIF avec Pillow et, en repli, avec `exiftool` s'il est présent
  (`_read_exif_tool`, `iphotor.py`, `subprocess.run([tool, "-json", "-G1", "-s", "--", path])`).
  **ExifTool 13.25 installé par l'auteur le 28/12** (`libimage-exiftool-perl`, Debian 13).
- Garde-fous existants à réutiliser ou à contourner explicitement : `assert_outside()`,
  `mexport.check_destination`, `app._protected_roots()`, `osutil.is_inside`.
- La carte (`GeoWindow`, tuiles OSM en cache) et la mini-carte EXIF (`cartefixe.point_map`,
  `ExifDialog._inset`) peuvent servir de base au marqueur ; GeoNames local (villes de plus de
  1 000 habitants) peut servir à la recherche d'un lieu.

**Décisions de l'auteur (29/12/2026, avant la phase 0)** — elles remplacent les « points à
trancher » du 28/12 :

| # | Sujet | Décision |
|---|---|---|
| 1 | Règle « lecture seule absolue » (§ 2, point 1) | **Réécrite pour le seul mode WRITE.** Tout le reste d'iphotor reste en lecture seule. Le § 2 sera réécrit quand le mode WRITE existera (phase 1) ; d'ici là, la règle s'applique entièrement |
| 2 | Bibliothèques iPhoto / Photos | **Jamais touchées.** Première version : **JPEG du mode dossier seulement** |
| 3 | Recherche d'un lieu | **Vraie adresse, en ligne** : nouvelle connexion Internet acceptée par l'auteur (service à choisir dans le plan, sur demande explicite, comme Wikipédia) |
| 4 | Tests | **À la fin, comme d'habitude.** Des `.deb` d'essai sont produits en cours de développement ; l'auteur essaie tout au long. Aucune fonction n'est annoncée terminée sans preuve |
| 5 | Sauvegardes | **Sur le disque où se trouve le dossier, dans un espace dédié aux sauvegardes des JPEG** (emplacement exact proposé dans le plan de la phase 0) |
| 6 | Windows, macOS | **Pas de déploiement pour l'instant** ; à voir tout à la fin |
| 7 | Numéro de version | **V5** (évolution majeure) : 5.0.0 à la fin du chantier |
| 8 | « Contrôle côté serveur » | iphotor n'a pas de serveur : module Python séparé, seul à écrire, qui refait tous ses contrôles (proposition, à valider dans le plan) |
| 9 | Noms des opérations | snake_case en Python (`inspect_writable_file`…), correspondance avec le cahier documentée |
| 10 | Fichiers d'essai | jamais de photos privées de l'auteur ; JPEG générés (Pillow + ExifTool) |

**Phase 0 faite le 29/12/2026, sans aucune modification du code.** Rapports :
- [`docs/audit/EXISTING_READ_ONLY_ARCHITECTURE.md`](docs/audit/EXISTING_READ_ONLY_ARCHITECTURE.md) : l'existant ;
- [`docs/audit/WRITE_ARCHITECTURE_AUDIT.md`](docs/audit/WRITE_ARCHITECTURE_AUDIT.md) : ce qui est vérifié ou non,
  les composants, les constats C1 à C8, les risques R1 à R13, les incompatibilités ;
- [`docs/audit/WRITE_IMPLEMENTATION_PLAN.md`](docs/audit/WRITE_IMPLEMENTATION_PLAN.md) : l'architecture
  `iphotorlib/ecriture/`, le contrat, les sauvegardes, l'écriture, l'interface, 6 étapes avec un
  `.deb` d'essai chacune, les tests à la fin.

Constats principaux :
- **C1** : le mode dossier accepte un dossier situé dans une bibliothèque Apple ;
- **C2** : les albums virtuels marquent tous leurs éléments `source = "folder"` ;
- **C3** : l'analyse suit les liens symboliques vers des fichiers ;
- **C5** : les caches sont signés par `taille:mtime`.

Essai de faisabilité d'ExifTool 13.25 hors dépôt, sur un JPEG généré :
- `-o` écrit un nouveau fichier sans toucher la source ;
- pixels et flux compressé identiques, autres champs conservés ;
- `GPSVersionID` ajouté d'office.

**Réponses de l'auteur du 29/12** (plan, § 9) :
1. sauvegardes dans un **dossier choisi une fois** par disque, sur le même disque que la photo, hors
   du dossier ouvert et des bibliothèques ;
2. `GPSVersionID` **accepté** ;
3. **date de modification conservée**, donc mise à jour explicite des caches de la photo ;
4. géocodage par **Nominatim** — remplacé le 29/12 (étape 4) par une recherche de villes **hors ligne**
   (GeoNames), décision de l'auteur après lecture de la politique d'usage de Nominatim ;
5. **toutes les sauvegardes gardées**, nettoyage à la main seulement ;
6. **refus** des liens physiques, des fichiers d'un autre propriétaire et des albums virtuels.

**Étape 1 faite le 29/12/2026**, essayée par l'auteur (bouton et fenêtre vus sur une vraie photo),
commitée et poussée (`5a7c85a`) : paquet `iphotorlib/ecriture/` (`erreurs`,
`gps`, `exiftool`, `autorisation`, `journal`, `service`), **sans aucune fonction d'écriture** ; bouton
**« Localisation GPS… »** dans la fenêtre EXIF (`ExifDialog`) → `MainWindow.gps_location()` →
`GpsLocationDialog`, qui montre le résultat de l'inspection ; § 2, point 1, réécrit ; diagnostic ;
paquet d'essai `iphotor_5.0.0~v5etape1_all.deb`.

Contrôle rapide hors dépôt, sur des JPEG générés (pas de suite de tests, conformément à la règle de
l'auteur) :
- acceptés : JPEG sans GPS (« GPSVersionID ajouté » annoncé), JPEG avec GPS (45,8992, -6,1294 relus) ;
- refusés avec le bon code : lien symbolique, lien physique, PNG nommé `.jpg`, JPEG dans un dossier
  `iPhoto Library` (`AlbumData.xml`), `../`, mode autre que dossier, latitude 91, `nan`, `abc`,
  fichier modifié après l'inspection (`FICHIER_MODIFIE`), jeton inventé (`JETON_INCONNU`) ;
- contenus des fichiers inchangés (SHA-256) ; refus journalisés.

**Étape 2 faite le 29/12/2026**, commitée et poussée (`9a88694`) : sauvegardes et restauration (plan, § 4).
- `iphotorlib/ecriture/sauvegarde.py` :
  - `check_backup_root` : même disque (`st_dev`), hors du dossier ouvert, hors bibliothèques Apple
    et sources consultées, pas de lien, disque inscriptible, **espace dédié** (vide ou déjà marqué),
    sinon `SAUVEGARDE_NON_DEDIE` ;
  - `make_dedicated` crée « Sauvegardes iphotor », après confirmation de l'auteur dans l'interface ;
  - `ensure_marker` pose `.iphotor-sauvegardes` ; `autorisation.backup_root_above` refuse alors
    tout fichier situé sous un marqueur (`DOSSIER_SAUVEGARDE`), même si les réglages sont perdus ;
  - `create` : `AAAA/MM/<op>/original.jpg` et `manifeste.json` (version 1 : photo, sauvegarde,
    `metadata_before`, `planned`, `after` = None jusqu'à l'étape 3, `restorations`) ;
    `O_EXCL`, `fsync`, renommage, relecture du SHA-256, retour en arrière en cas d'échec, place
    libre vérifiée ;
  - `verify`, `plan_restore` (`identical`, `matches_written`, `changed_since`) et `restore`
    (temporaire `.iphotor-restauration-<op>.jpg` dans le dossier de la photo, `chmod` et `utime`
    d'origine, `os.replace`, SHA-256 final égal à l'original).
- Nouveaux codes : `SAUVEGARDE_DOSSIER`, `SAUVEGARDE_NON_DEDIE`, `SAUVEGARDE_ECHEC`,
  `SAUVEGARDE_INVALIDE`, `DISQUE_PLEIN`, `RESTAURATION_ECHEC`, `CONFIRMATION_ABSENTE`.
- `service` : `backup_root_for`, `check_backup_root`, `adopt_backup_root`, `create_backup`
  (journal `PENDING` → `BACKUP_CREATED` → `VERIFIED`, ou `FAILED`), `backups_of`, `plan_restore`,
  `restore_original(plan, confirmed=True)` (`RESTORED` ; restauration notée au manifeste ; les
  jetons du fichier sont annulés, car son inode change).
- `Settings.write_backup_dirs` : un dossier par disque, remplacé par `remember_backup_root` ;
  un dossier dont le disque est débranché reste retenu. `_write_context` passe ces dossiers au
  contrôle.
- `GpsLocationDialog` : lignes « Dossier de sauvegarde » et « Sauvegardes de ce fichier », boutons
  « Créer une sauvegarde » et « Restaurer… » (dernière sauvegarde disponible). Le premier usage
  demande le dossier : explication, `askdirectory`, puis proposition de « Sauvegardes iphotor » si
  le dossier n'est pas vide. Après chaque opération, la fenêtre est rouverte avec une nouvelle
  inspection.

Contrôle rapide hors dépôt (JPEG générés, journal séparé) :
- refus du dossier de sauvegarde avec la bonne raison : dans le dossier ouvert, parent du dossier
  ouvert, autre disque (`/dev/shm`), dans une `iPhoto Library`, absent, lien, non vide
  (`SAUVEGARDE_NON_DEDIE`) ;
- acceptés : dossier vide ; « Sauvegardes iphotor » créé en 700 ;
- sauvegarde : SHA-256 identique, fichier en 600 ; photo intacte (contenu, date, inode) ;
  statut `VERIFIED` ;
- une sauvegarde ouverte en mode dossier reste non modifiable ;
- restauration : sans confirmation → `CONFIRMATION_ABSENTE` ; date, droits et contenu de
  l'original rétablis ; ancien jeton annulé ;
- après une modification extérieure, `changed_since` est vrai et la restauration rend l'original ;
  un fichier modifié entre la vérification et le remplacement → `FICHIER_MODIFIE`, sans
  temporaire laissé ;
- refusés : sauvegarde altérée ou manifeste absent (`SAUVEGARDE_INVALIDE`), photo modifiée entre
  l'inspection et la sauvegarde (`FICHIER_MODIFIE`, rien laissé dans le dossier de sauvegarde) ;
- fenêtre construite dans un écran virtuel : boutons, sauvegarde, réouverture, restauration, sans
  erreur Tk. Le choix du dossier au premier usage (`askdirectory`) est à essayer par l'auteur.

**Étape 3 faite le 29/12/2026** (pas encore commitée) : écriture GPS et dialogue (plan, § 5 et § 6).
- `exiftool.write_gps(tool, src, dst, point)` :
  `-q -q -n -o <dst> -GPSLatitude=… -GPSLatitudeRef=N|S -GPSLongitude=… -GPSLongitudeRef=E|W
  [-GPSAltitude=… -GPSAltitudeRef=0|1] -- <src>` ; délai de 120 s.
- `verification.verify(before, after, point, meta_before)` :
  - GPS relu par ExifTool (`gps_of`) et par Pillow (`getexif().get_ifd(0x8825)`), tolérance de
    1e-5° et de 5 cm ;
  - comparaison de toutes les clés `-j -G1 -a -n` ; `System:`, `ExifTool:` et `SourceFile`
    ignorés ; liste blanche `GPS_FIELDS`, `ALT_FIELDS`, `COMPOSITE_GPS`, et `CREATED_IF_ABSENT`
    seulement si la clé était absente ;
  - `jpeg_parts` : segments avant le SOS, sauf APP1 EXIF, et flux à partir du SOS, comparés octet
    pour octet ;
  - pixels (`tobytes`), taille, mode, ICC.

  Essai du 29/12 sur ExifTool 13.25, sur trois JPEG générés : seuls changent les champs GPS et
  composites ; pour un JPEG sans EXIF, ExifTool ajoute aussi `File:ExifByteOrder` et
  `IFD0:ResolutionUnit`, `XResolution`, `YResolution` et `YCbCrPositioning`.
- `service.write_gps_metadata(ticket_id, lat, lon, alt, backup_root, confirmed)` (ordre du plan,
  § 5) :
  - temporaire `.iphotor-ecriture-<op>.jpg` dans le dossier de la photo ;
  - `create_backup(kind="gps", final_status=BACKUP_CREATED)`, puis `WRITING` ;
  - échec avant `os.replace` : `FAILED`, temporaire supprimé, original intact ; après :
    `RECOVERY_REQUIRED` ;
  - manifeste `after` : SHA-256, taille, mtime, GPS, champs, vérification ; jetons du fichier
    annulés ;
  - renvoie `WriteResult`.

  `verify_gps_metadata` expose la vérification.
- `MetadataIndex.refresh_one(key, photo_id, path)` : relecture forcée, `sha256`, `phash` et
  `hash_sig` remis à NULL, ligne `photo_place` supprimée (recalculée par `fill_places`).
  `MainWindow.refresh_written_photo(p)` l'appelle, sans Tk, dans le thread de l'écriture ou de la
  restauration.
- `PinMap` (nouvelle classe, avant `GpsLocationDialog`) : carte légère reprenant la géométrie et
  les tuiles de `MapWindow` (même cache, même User-Agent, réglage `map_tiles` respecté), avec
  deux marqueurs (actuel en gris, nouveau en accent). Clic, glisser le marqueur, glisser la carte,
  molette.
- `GpsLocationDialog` refaite (960 × 660) : saisie à gauche (`parse_coordinate` + `validate`),
  carte à droite, puis lignes Fichier, Dossier de sauvegarde et Sauvegardes. Toute saisie annule
  la prévisualisation. `save()` demande le dossier si besoin, puis une confirmation avec les deux
  phrases du plan, et lance l'écriture en arrière-plan. La fenêtre est rouverte (nouvelle
  inspection) après une écriture, une erreur ou une restauration. Le bouton « Créer une
  sauvegarde » de l'étape 2 est retiré.

Contrôle rapide hors dépôt (JPEG générés : avec GPS, sans GPS, sans EXIF) :
- sans confirmation : `CONFIRMATION_ABSENTE` ; latitude 95 : `COORDONNEES` ; fichier intact ;
- écriture réussie dans les trois cas, statut `VERIFIED` :
  - GPS relu par ExifTool et Pillow ;
  - date et droits conservés ;
  - sauvegarde égale à l'original, et manifeste `after` égal au fichier ;
  - aucun temporaire laissé ;
  - ancien jeton annulé ;
- restauration : rend l'original exact (`matches_written` vrai, statut `RESTORED`) ;
- refusés, original intact et aucun temporaire laissé :
  - fichier modifié après l'inspection (`FICHIER_MODIFIE`) ;
  - écriture falsifiée qui change aussi `Model` (`VERIFICATION_ECHEC`, `FAILED`) ;
  - écriture falsifiée qui change un pixel (`VERIFICATION_ECHEC`) ;
- cache : après l'écriture, une analyse normale garde l'ancienne latitude (signature identique :
  C5 confirmé) ; `refresh_one` lit la nouvelle ;
- fenêtre dans un écran virtuel, fond de carte désactivé (aucun téléchargement) :
  - « Enregistrer » est inactif avant la prévisualisation ;
  - un clic sur la carte remplit les champs ;
  - une saisie en degrés-minutes-secondes est acceptée ;
  - la prévisualisation montre les deux phrases ; toute modification l'annule ;
  - une latitude de 91 est refusée ;
  - écriture vérifiée, réouverture, restauration, sans erreur Tk.

  Mise en page vérifiée sur une capture de l'écran virtuel.

**Non essayés par Claude** : la carte avec ses vraies tuiles, le choix du dossier au premier
usage, et l'écriture sur un JPEG réel d'appareil photo, avec ses MakerNotes. C'est l'essai de
l'auteur, sur des JPEG **choisis par lui et non privés** (plan, § 7).

Points relevés pour la suite :
- la barre d'état affichait toujours « Lecture seule · par conception » : reformulée à l'étape 5 ;
- l'icône d'un bouton inactif apparaît en damier (style existant) ;
- les sauvegardes d'écritures refusées par la vérification sont gardées, comme toutes les autres.

**Essai de l'auteur, 29/12, et corrections (paquet `5.0.0~v5etape3.1`, pas encore commitées)** :
- sur un JPEG Nikon (`DSCN2195.JPG`), l'écriture a été **refusée par la vérification**, original
  intact : « champ modifié sans raison : IFD1:ThumbnailOffset (8704 → 5054) ;
  PreviewIFD:PreviewImageStart (19017 → 9698) ». ExifTool déplace la vignette et l'aperçu en
  réécrivant l'EXIF ; reproduit sur un JPEG généré avec une vignette. Correction dans
  `verification.py` : ces pointeurs (`POINTER_TAGS`) sont admis **seulement si** l'image qu'ils
  désignent, dans le même groupe, est relue identique (`exiftool.embedded_images`, SHA-256 de
  chaque image incorporée). Le rapport note `moved` et `embedded_identical` ;
- demande de l'auteur : « zoomer sur la carte directement pour positionner l'image » sans passer
  par Google Maps. Ajouts :
  - boutons + et − sur la carte, double-clic et touches ;
  - repères des autres photos du dossier déjà géolocalisées (`MainWindow.folder_gps_points`,
    lecture du cache) ;
  - carte centrée sur la voisine la plus proche dans le temps ;
  - collage « lat, lon ».

  La vraie réponse est la recherche d'adresse (étape 4) ;
- demande de l'auteur : « créer directement le dossier de sauvegarde depuis iphotor ». Nouvelle
  fenêtre `BackupRootDialog` : emplacement proposé (`sauvegarde.suggest_parent` : racine du
  disque externe, sinon dossier personnel, sinon dossier qui contient le dossier ouvert),
  vérification pendant la saisie, « Créer ce dossier » ou « Utiliser plutôt un dossier
  existant… » ; bouton « Dossier de sauvegarde… » dans la fenêtre GPS.

Contrôle rapide du 29/12 (écran virtuel, sans fond de carte), 22 contrôles sur 22 :
- JPEG à vignette : écriture vérifiée ; `ThumbnailOffset` déplacé et contrôlé ; vignette identique ;
- refusés : vignette remplacée en même temps que les coordonnées ; pointeur déplacé sans image
  relue ;
- carte : boutons, molette et double-clic réels (xdotool), touche − ; voisines lues dans le cache ;
  centrage sur la plus proche dans le temps ;
- collage « , » et « ; » ; « 45,8992 » n'est pas coupé ;
- dossier de sauvegarde : proposition, refus du dossier ouvert pendant la saisie, création en 700
  avec marqueur, dossier retenu pour le disque ;
- contrôle rapide de l'étape 3 refait : résultats inchangés.

Encore à essayer par l'auteur : le même JPEG Nikon, la carte avec ses vraies tuiles, et la
proposition d'emplacement sur son disque.

**Second essai de l'auteur, 29/12** (`DSCN2274.JPG`, sans coordonnées), deux demandes ; paquet
`5.0.0~v5etape3.2`, pas encore commité :
- « garder en mémoire la position précédente, sinon on doit de nouveau tout zoomer » : vue de la
  carte retenue (`Settings.gps_map_view`, enregistrée à la fermeture de la fenêtre) et dernière
  position enregistrée (`Settings.gps_last`, bouton « Reprendre la dernière position ») ;
- « des boutons de confirmation ou de validation… sinon on ne sait pas si ce que l'on a
  sélectionné est pris en compte » : colonne de gauche en trois temps (① choisir, ② valider,
  ③ enregistrer), chacun confirmé en vert (style `Success.TLabel`, ajouté à la table des styles
  existante) ou expliqué ; confirmation en tête de la fenêtre rouverte après l'enregistrement ou la
  restauration (`gps_location(note=…)`).

Contrôle rapide (écran virtuel) : 13 contrôles sur 13 (états des trois temps, annulation de la
validation, confirmation après l'enregistrement, vue et dernière position retenues puis relues
après redémarrage, reprise) ; le contrôle précédent refait : 22 sur 22.

**Troisième essai de l'auteur, 29/12**, trois demandes ; paquet `5.0.0~v5etape3.3`, pas encore
commité :
- « reprendre le bouton de Localisation GPS directement sur la photo au-dessus du bouton "Toutes
  les informations EXIF" » : `PhotoViewer.btn_panel_gps` (mode dossier, hors vidéos) ;
- « proposer par défaut l'ancienne localisation » : `gps_last` mis dans les champs à l'ouverture
  d'une photo sans coordonnées (à valider puis enregistrer) ;
- « une sélection multiple … et proposer une localisation GPS avec la dernière géolocalisation
  par défaut » : bouton « GPS » de la barre de sélection, `MainWindow.gps_location_batch`,
  `GpsBatchDialog` (hérite de la saisie et de la carte de `GpsLocationDialog` ; formulaire commun
  `_choice_form`). Le service n'a pas changé : chaque photo reçoit son jeton, sa sauvegarde et son
  écriture vérifiée, l'une après l'autre ; au plus 500 photos ; les photos déjà géolocalisées
  sont laissées telles quelles par défaut. `MainWindow.gps_files_changed` fait relire les
  visionneuses ouvertes (`PhotoViewer.forget_file`) et redessine les vignettes.

Contrôle rapide (écran virtuel) : 20 contrôles sur 20 (bouton de la visionneuse et sa place,
position proposée, sans position : dernière vue ; lot de 4 photos dont une déjà géolocalisée :
inspection, validation, option, écriture de 3, coordonnées relues par ExifTool, 4ᵉ intacte octet
pour octet, dates conservées, sauvegardes, pastilles des vignettes, visionneuse relue). Contrôles
précédents refaits : 22 sur 22, et 13 sur 13 ; dans ce dernier, « photo suivante : carte sur la
dernière vue » devient « dernière position proposée », à la demande de l'auteur.

**Quatrième essai de l'auteur, 29/12**, trois demandes ; paquet `5.0.0~v5etape3.4`, pas encore
commité :
- « indique les raccourcis clavier … sur la page … fais de même partout où il y a des raccourcis » :
  ligne « Au clavier » de la légende des vignettes (`MainWindow.GRID_KEYS`, lien « Tous les
  raccourcis… » → `show_shortcuts`, complété) ; `PhotoViewer.KEYS_HINT` sous la photo ; lignes
  d'aide dans la carte, le catalogue et la note ; « F » dans l'aide du diaporama ;
- « proposer un bouton pour désélectionner » : `btn_sel_clear` « Tout désélectionner (Échap) »,
  texte gardé même quand la barre passe en icônes ;
- carte du dossier sans les fonctions d'itinéraire : rangée `GeoWindow.route_offer`, visible
  quand « Itinéraire » n'est pas coché ; `_with_route` coche l'itinéraire puis lance l'action.

Contrôle rapide (écran virtuel) : 12 sur 12 (ligne des raccourcis et lien, bouton de
désélection et son effet, raccourcis de la visionneuse, rangée de la carte en mode dossier,
itinéraire de 2 jours affiché, rangée rétablie, lecture lancée depuis la rangée, aide de la
carte) ; contrôles précédents refaits : 22, 13 et 20 sur autant.

**Étape 4, 29/12** ; paquet `5.0.0~v5etape4`, pas encore commité. La politique d'usage de
Nominatim (operations.osmfoundation.org/policies/nominatim) a été relue avant de commencer. Elle
fixe une requête par seconde au plus, pour l'ensemble des utilisateurs d'une application. Elle
demande un User-Agent propre, l'attribution, un cache, et interdit la saisie semi-automatique.
Elle exige aussi que l'OSMF puisse couper le service d'une application « sans mise à jour du
logiciel ». Enfin, le code écrit par une IA engage le développeur. Question posée à l'auteur :
il a choisi **« Hors ligne seulement »**. La recherche de villes utilise donc la base GeoNames du
cache (`lieux.Gazetteer.search`), avec le champ « Chercher une ville » au-dessus de la carte des
deux fenêtres GPS (`GpsLocationDialog._search_row`, hérité par `GpsBatchDialog`). Le
téléchargement de la base est partagé (`MainWindow.install_places`). Limite : un seul nom par
ville dans la base actuelle ; les noms français (« Genève ») demanderaient les noms alternatifs
de GeoNames, donc une nouvelle version de la base.

Contrôle rapide (écran virtuel, base de villes fictive, rien téléchargé) : 19 sur 19 :
- liste absente : téléchargement proposé ;
- accents et « st » ; « Paris, Texas » (Entrée) ; ordre par population ;
- clic qui centre la carte, double-clic qui choisit la position ;
- aucun résultat ; fenêtre de la sélection ;
- refus : PNG, PNG nommé `.jpg`, faux JPEG, lien symbolique, bibliothèque Apple, hors mode dossier.

Essai sur la vraie base GeoNames du cache de l'auteur (lecture seule) : environ 30 ms par
recherche, 0,7 s pour la première.

Contrôles précédents refaits : 13, 20 et 12 sur autant. Dans celui de l'étape 3.1, les attentes
fixes après les événements réels (molette, double-clic, touche) ont été remplacées par « au plus
3 s, jusqu'à ce que la condition soit vraie ». Les mêmes vérifications passent à 22 sur 22, trois
fois de suite ; elles échouaient au hasard avec la fenêtre agrandie.

**Étape 5, 30/12** (paquet `5.0.0~v5etape5`, commitée et poussée le 30/12, `5d240d3`) :
- `iphotorlib/ecriture/historique.py` (sans Tk) : `entries`, `modifications_of`, libellés ;
  `mark_interrupted` (processus mort, autre démarrage, ou opération sans `pid` : d'avant
  l'étape 5) ; `diagnose` (SHA-256 du fichier comparés à la sauvegarde et à l'état écrit,
  temporaires `.iphotor-ecriture-<op>.jpg` / `.iphotor-restauration-<op>.jpg`) ; `settle` (état
  prouvé seulement) ; `stash_temp` (renommage vers le dossier de l'opération, même disque) ;
- `journal` : `pid` et `boot` à la création d'une opération, `get`, `events` ;
- `service` : `validate_interrupted` (vérification complète contre la sauvegarde, date comprise ;
  échec → reste `RECOVERY_REQUIRED`), `recovery_context` (racine = dossier du fichier) ;
- interface : `WriteHistoryWindow`, `WriteRecoveryWindow`, `MainWindow.check_write_recovery`
  (1,5 s après le démarrage, en arrière-plan ; rien n'est créé sans journal),
  `restore_write_backup`, `_recovery_context` (les dossiers explorés qui contiennent la photo ne
  la protègent pas ; les bibliothèques, si), `update_write_recovery_label` ;
  `PhotoViewer._write_rows` et `btn_panel_hist` ; `_ro_reason` « sauf GPS sur demande » en mode
  dossier ; `_update_ro_label` appelé à la fin du chargement d'un dossier (il ne l'était pas :
  le texte restait celui du mode d'avant).

Contrôles rapides (JPEG générés, jamais de photo privée) :
- 23 scénarios sans fenêtre : programme vivant laissé, programme mort ou opération ancienne
  marqués ; fichier écrit validé, fichier altéré refusé puis restauré exactement ; original intact
  prouvé, temporaire rangé ; restauration interrompue mais faite ; fichier introuvable laissé à
  vérifier ; bibliothèque Apple et sauvegarde refusées par le contexte de reprise ; aucune
  sauvegarde effacée ;
- 23 contrôles dans l'écran virtuel : fenêtre ouverte au démarrage (une opération classée seule,
  deux à décider), validation, rangement du temporaire, barre d'état, historique global et
  détail, fiche de la visionneuse, historique d'un fichier, restauration depuis l'historique
  (SHA-256 de l'original) et fiche relue ; captures regardées ;
- démarrage sans journal : aucune fenêtre, aucun fichier créé ; fenêtre « Lecture seule » ;
- lint inchangé (28 sur `iphotor.py`), nouveau module propre.

**Géolocalisation par un parcours GPX, 30/12** (demande de l'auteur, avant l'étape 6) :
l'auteur enregistre un parcours GPX pendant qu'il photographie, GPS et appareil réglés à la même
heure (heure française). iphotor doit proposer une latitude et une longitude pour chaque photo
d'un dossier. Plan accepté :
- **A** : calcul, sans interface et sans écriture ;
- **B** : écran « Géolocaliser avec un parcours GPX… » (tableau, carte, décalage), en lecture seule ;
- **C** : enregistrement par `WriteService.write_gps_metadata`, une photo après l'autre, en trois
  temps confirmés ; historique « GPS (parcours GPX) ».

Choix retenus :
- fuseau « Europe/Paris » avec l'heure d'été, plus un décalage réglable ;
- interpolation jusqu'à 5 min entre deux points, point le plus proche jusqu'à 2 min ;
- altitude du GPX non écrite par défaut ;
- photos déjà localisées laissées telles quelles ;
- 500 photos au plus par passage ;
- seuls les JPEG sont modifiés.

**Étape A, 30/12** (paquet `5.0.0~v5gpxA`, commitée le 30/12, `bd31aaf`) :
- `iphotorlib/gpxsync.py` : `read_gpx` (GPX 1.0 / 1.1, `trk` et `rte`, `DOCTYPE` / `ENTITY`
  refusés, 200 Mo au plus), `parse_gpx_time` (Z, décalage, fractions ; sans indication : UTC),
  `read_photo_time` (Pillow : `DateTimeOriginal`, `SubSecTimeOriginal`, `OffsetTimeOriginal`),
  `to_utc` (zoneinfo, `fold` 0 et 1 comparés : heure en double ou inexistante → `AMBIGUE`),
  `locate` (bisection par segment ; interpolation linéaire, antiméridien compris ; point le plus
  proche), `propose`, `offset_hint`, `report_lines`, `photos_in` (fichiers cachés, temporaires
  et dossiers de sauvegarde d'iphotor ignorés) ;
- `iphotor.py` : `gpx_trial` et les options `--gpx`, `--decalage`, `--fuseau`, traitées avant
  toute préparation du cache ou des réglages.

Contrôles rapides (GPX et JPEG générés) : 51 sur 51.
- Couverts :
  - heure d'été et d'hiver, fractions de seconde, `OffsetTimeOriginal` prioritaire ;
  - point exact, pause entre segments, trou dans un segment, avant le début ;
  - nuits du changement d'heure ;
  - appareil en retard d'une heure, avec le conseil de décalage puis la correction ;
  - GPX 1.0 avec itinéraire, antiméridien ;
  - fichiers piégés ou mal formés ;
  - essai en ligne de commande sans aucun fichier créé, photos et GPX inchangés (SHA-256).
- Parcours de 200 000 points (17 Mo) lu en 0,9 s ; 2 000 positions en 0,01 s.
- Lint inchangé.

**Étape B, 30/12** (paquet `5.0.0~v5gpxB`, commitée le 30/12, `323a8ac`) :
- `GpxGeotagWindow` (StudioWindow « gpx_geotag ») et `MainWindow.gpx_geotag(selection)` : menu
  Outils et bouton « GPX » de la barre de sélection (mode dossier) ; une seule fenêtre à la fois ;
- en-têtes des photos lus une fois en arrière-plan (`gpxsync.read_photo`), GPX lu en arrière-plan ;
  recalcul 250 ms après chaque réglage ;
- `GpxTrackMap(PinMap)` : `PinMap._overlay` (crochet de dessin, vide par défaut) et
  `PinMap.no_tiles_text` ajoutés ; un clic choisit le rond le plus proche (10 px), il ne place
  rien ;
- `Settings.gpx_last`, `Settings.gpx_opts` (lus avec bornes) ; style `Warn.TLabel` (palette
  existante, couleur « warning »).

Contrôles rapides (écran virtuel, JPEG et GPX générés) : 34 sur 34.
- Couverts :
  - refus hors mode dossier ;
  - 12 propositions et leurs méthodes, position interpolée exacte, remarque « déjà localisée » ;
  - ronds et parcours sur la carte ; bilan ;
  - ligne → marqueur, clic réel sur un rond → ligne ;
  - décalage −2 h puis conseil et « Appliquer ce décalage » ;
  - décalage illisible signalé, tolérance 0, fuseau UTC ;
  - bouton « GPX » de la sélection, une seule fenêtre ;
  - réglages enregistrés ;
  - photos et GPX inchangés (SHA-256) ; aucune erreur Tk.
- Défaut trouvé sur les captures et corrigé : le conseil de décalage était caché derrière son
  cadre.
- « Localisation GPS » (même carte) revérifiée : 4 sur 4.
- Contrôles de l'étape A : 51 sur 51. Lint inchangé.

**Étape C, 30/12** (paquet `5.0.0~v5gpxC`, commitée le 30/12, `305be2e` ; A, B et C poussées le 30/12) :
- `GpxGeotagWindow` :
  - `validate` (inspection et `preview_gps_change` de chaque candidate, en arrière-plan) ;
  - `save` (dossiers de sauvegarde par disque, confirmation, `write_gps_metadata` une par une,
    `refresh_written_photo`, en-tête relu, `gps_files_changed`) ;
  - `_key` (réglages figés à la validation) et `_invalidate` (`keep_rows` garde les motifs de
    refus) ;
  - colonne « Enregistrement » et ligne de détail sous le tableau ;
  - la fermeture pendant l'écriture arrête après la photo en cours ;
- `MainWindow.gpx_geotag` passe les couples (chemin, photo) : le contexte d'écriture vient de la
  photo ; une nouvelle fenêtre est refusée pendant un enregistrement ;
- `service._clean_origin` ; `historique.Entry.origin`, `origin_text`, libellé « Coordonnées GPS
  (parcours GPX) » ; ligne « Origine » dans l'historique et dans la fiche.

Contrôles rapides (écran virtuel, JPEG et GPX générés, ExifTool 13.25 réel) : 28 sur 28.
- Avant l'écriture :
  - « Enregistrer » inactif avant la validation ;
  - 6 photos prêtes ; laissées : déjà localisée, PNG, hors parcours ; refusée : lien physique,
    avec son motif ;
  - un changement de réglage annule la validation.
- Écriture :
  - coordonnées relues par ExifTool égales aux positions proposées, sans altitude ;
  - date conservée ;
  - photos non retenues et GPX inchangés (SHA-256) ;
  - 6 sauvegardes, origine dans le manifeste, sauvegarde égale à l'original ;
  - historique « Coordonnées GPS (parcours GPX) » ;
  - nouvelle validation : seule la photo à lien physique reste, refusée.
- Second passage :
  - altitude écrite, photos déjà localisées comprises ;
  - « Arrêter » respecté ;
  - restauration exacte d'une photo ;
  - aucun temporaire laissé ; aucune erreur Tk.
- Défaut trouvé et corrigé : sans fichier modifiable, les motifs de refus étaient effacés alors
  que le message y renvoyait.
- Contrôles des étapes A et B refaits : 51 et 34 ; « Localisation GPS » 4 sur 4 ; suites
  existantes `regression_gui` 49 sur 49 et `test_gui_v4` 42 sur 42. Lint inchangé.

**Étape 6, 30/12** (tests, documentation, rapport final ; paquet `5.0.0~v5etape6`, commitée et poussée
le 30/12, `e2f3036`) :
- tests permanents, ExifTool réel, JPEG générés :
  - `tests/test_write_gps.py` (45, sans interface) : fonctionnels, intégrité de 7 variantes, sécurité,
    coupures réelles (`SIGKILL` d'un processus qui écrit, à trois moments), disque plein réel
    (`unshare -r -m` puis tmpfs de 3 Mo), disque en lecture seule (montage par liaison remonté en
    lecture seule), formats, séparation READ ONLY / WRITE ;
  - `tests/test_gui_write.py` (50) : une photo, recherche de villes (base fictive), une sélection,
    reprise, historique, fiche, restauration ; les contrôles d'interface des étapes 3 et 4 n'avaient pas été gardés ;
  - `tests/test_gpxsync.py` (51), `tests/test_gui_gpx.py` (34), `tests/test_gui_gpx_ecriture.py`
    (28) : contrôles rapides des étapes A, B et C rendus permanents ;
  - tous dans `tests/run_tests.sh` ;
- défauts trouvés et corrigés :
  - JPEG à l'extension trompeuse (`.png`, `.jfif`, sans extension) accepté puis refusé par ExifTool :
    refusé dès l'inspection (`autorisation.JPEG_EXTENSIONS`) ;
  - modification concurrente signalée comme « vérification en échec » : empreinte contrôlée avant
    la vérification du temporaire (`service.write_gps_metadata`) ;
  - `test_design` en échec depuis l'étape 4 (`5bc25a4`) : une ville nommée `c`, pris par le test pour
    une palette ; variable renommée `city`, test inchangé ;
  - dans les tests eux-mêmes, deux comparaisons toujours vraies, corrigées avant le premier passage
    complet ;
- suite complète (`tests/run_tests.sh`, code 0) : tout réussi sauf `test_design` (corrigé, relancé : 8 sur 8) ;
- documents du cahier (§ 10 et § 12) : `docs/architecture/`, `docs/security/`, `docs/testing/`,
  `docs/compatibility/`, `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md` ; README.

**Version 5.0.0, préparée et publiée le 30/12** (à la demande de l'auteur) :
`APP_VERSION = "5.0.0"`, CHANGELOG `[5.0.0]`, Nouveautés et état du projet dans le README, guide sans
« en développement », description du paquet, `dist/iphotor_5.0.0_all.deb`. Étiquette annotée `v5.0.0` sur
`736dc3b`, release « iphotor 5.0.0 » avec le `.deb` seul (SHA-256 `a86d4d032ede04570d3647c8d0e9184bef308aca731e5a4491263cb05dd73033`, identique après
téléchargement ; pas d'archive Windows) ; diagnostic du paquet : « iphotor 5.0.0 ». Documentation
« publiée » : `6693205`. CI Windows réussie sur `main` et sur `v5.0.0`.

**Recherche de villes par leurs autres noms, 01/01/2027** (après la 5.0.0 ; paquet d'essai
`5.0.0+villes1`, essayé par l'auteur, commité et poussé `193807c` ; **à publier en 5.0.1 le 02/01**) :
- *Origine* : l'auteur demande « Villes en français » (« Venise » ne trouvait rien : la base n'avait
  que le nom GeoNames, « Venice »). Deux approches proposées ; choisie : **« Noms alternatifs »**
  (colonne `alternatenames` du `cities1000` déjà téléchargé). Écartée : les vrais noms français
  partout (fichier `alternateNames` de GeoNames, plusieurs centaines de Mo).
- `iphotorlib/lieux.py` :
  - `DB_VERSION = "2"`, `COMPATIBLE_VERSIONS = ("1", "2")`, `DOWNLOAD_SIZE = "≈ 11 Mo"` ;
  - table `alias(city INTEGER, name TEXT, norm TEXT)` (`city` = rowid de la ville, insérée avec un
    rowid explicite) ; `has_aliases(cache_dir)` ; `is_installed` accepte les deux versions ;
  - `aliases(name, alternatenames)` : alphabet latin seulement (`_latin` : points de code < 0x250
    ou 0x1E00–0x1EFF), au moins une majuscule (écarte « lun dun »), pas de nom tout en majuscules
    de 4 caractères ou moins (codes d'aéroport « MUC »), différent du nom de la ville une fois
    normalisé ; entre deux graphies de même forme normalisée (« Bale », « Bâle »), celle qui a le
    plus de caractères non ASCII ;
  - `Gazetteer` : rowid en `c[6]` des tuples de la grille, `self.path`, `self.has_aliases` ;
    `search` cherche les noms en mémoire (`_names`) et les autres noms par SQLite
    (`instr(norm, ?)`), garde la meilleure correspondance de chaque ville, trie par (rang,
    −population, nom avant autre nom, forme normalisée) ; chaque résultat a une clé `alias`
    (`None` si la correspondance est sur le nom).
- `iphotor.py`, `GpsLocationDialog._search_row` (hérité par `GpsBatchDialog`) : bulle d'aide ;
  `update_btn` « Mettre à jour la liste des villes… » montré par `_refresh_update_btn` seulement si
  la base est installée **et** sans autres noms ; `_update_places` → `install_places(win, done,
  update=True)` ; `_city_label` « Venice (Venise) » ; colonnes `#0` 230 px et `where` 200 px ;
  `_show_cities` : message « Aucune ville » selon la base (version 1 : « Mettez à jour la liste des
  villes pour chercher aussi « Venise », « Londres »… ») ; `_city_selected` reprend le libellé.
  `MainWindow.install_places(parent, on_done=None, update=False)` : texte d'introduction « Votre
  liste des villes est d'un ancien format : … L'ancienne reste utilisée jusqu'à la fin du
  téléchargement. » **Aucun numéro de version dans ces textes** (corrigé avant le commit).
- Tests : `tests/test_lieux.py` (11 tests, nouveau, dans `run_tests.sh`) : faux zip GeoNames servi
  par un `urllib.request.urlopen` simulé ; filtre, doublons, accents, installation, recherche par
  autre nom, priorité du nom, ordre par population, filtre de pays, ville la plus proche, base
  version 1, version inconnue. Avec la recherche des autres noms désactivée, 5 tests échouent
  (vérifié : les tests mordent). `tests/test_gui_write.py` : Venice (rowid 5, « Venise »,
  « Venezia »), IT.20 Veneto, IT Italy ajoutés au jeu ; 6 contrôles de plus (56) : pas de bouton sur
  une base à jour, « venise » → « Venice (Venise) », note de la carte, base version 1 (message et
  bouton), mise à jour refusée (« non ») qui garde la version 1, version du jeu rétablie.
- Mesures sur la vraie liste (téléchargée avec l'accord de l'auteur dans le dossier temporaire de la
  session, base construite hors ligne avec un faux fichier admin1) : 289 895 autres noms pour
  172 675 villes ; base 17 Mo, construite en 2,7 s ; recherche ≈ 25 ms (≈ 0,5 s la première, qui
  construit `_names`, comme avant). « venise » → Venice (Venise) ; « Londres » → London ; Anvers,
  Mayence, Aix-la-Chapelle, Lisbonne, Moscou, Varsovie trouvées ; « cologne » → Köln d'abord ;
  « genève » → Geneva. Premier essai : « Basel (Bale) » → règle des accents ajoutée → « Basel
  (Bâle) ». Capture de contrôle regardée (liste des résultats correcte).
- Suites relancées le 01/01 : `test_lieux` 11/11, `test_gui_write` 56/56, `test_gpxsync` 51/51,
  `test_gui_gpx` 34/34, `regression_gui` 49/49, `test_v4`, `test_lib`, `test_core`, `test_design`,
  `test_write_gps` réussis. **Suite complète non relancée.**
- Documentation du commit : CHANGELOG (`[Non publié]`), guide (ligne *Localisation GPS*), README
  (≈ 11 Mo), `docs/architecture/GPS_GEOTAGGING.md` (ligne des limites), ce fichier.
- Limites : villes affichées sous leur nom GeoNames suivi de l'autre nom ; régions et lieux du
  panneau inchangés ; langue des autres noms inconnue (GeoNames ne la donne pas dans `cities1000`) ;
  base version 1 sans « Venise » tant qu'elle n'est pas mise à jour ; rapport final de la V5 (§ 11 et
  § 12) encore écrit pour la 5.0.0.

**Reste à faire de la V5 après la 5.0.1** (aucun n'est commencé ; d'après le rapport final, § 11 et
§ 12, et les essais) :
1. **Essai par l'auteur d'un parcours GPX réel** sur ses propres photos (copie d'un petit dossier
   d'abord) : seule partie de la V5 qu'il n'a pas essayée.
2. Autres formats (TIFF, HEIC, DNG, RAW) : seulement après validation sur de vrais fichiers ;
   aujourd'hui refusés (`Formats`), aucun échantillon réel.
3. Test automatique de la fenêtre de choix du dossier de sauvegarde au premier usage (le test
   fournit le dossier).
4. Carte avec ses vraies tuiles : jamais vérifiée par les tests (écran virtuel sans tuiles) ;
   utilisée par l'auteur.
5. MakerNotes d'appareils réels : vues seulement sur les JPEG Nikon de l'auteur ; dossiers
   synchronisés (Nextcloud, Dropbox) non essayés.
6. Windows et macOS : « à voir tout à la fin » (décision 6 du 29/12) ; refus `PLATEFORME`.
7. Fenêtre de quelques millisecondes entre le dernier contrôle d'empreinte et le remplacement
   (couverte par la vérification finale et la sauvegarde) : connue, acceptée.
8. Points relevés à l'étape 3 : libellé de la barre d'état (reformulé à l'étape 5, à relire),
   icône d'un bouton inactif en damier, sauvegardes des écritures refusées gardées comme les autres.

**Commentaire des photos dans la vidéo, 29/12** (demande de l'auteur, hors programme V5) ;
paquet `5.0.0~v5etape4.1`, pas encore commité :
- zone de texte sous chaque photo de `VideoPickDialog` (`texts`, `_store` à chaque frappe ;
  `comments` rendu même après « Retour ») ;
- `VideoDialog.comments`, lus et enregistrés par `video_comments_load` / `video_comments_save`
  (`DATA_DIR/commentaires-video.json`, clé = `videolib.item_id`), puis passés à
  `make_video(comments=…)` par la carte et par les carnets ;
- `video.make_plan(comments=…)` : texte normalisé dans `Segment.data["comment"]`, durée
  `comment_seconds` ; `Renderer._with_comment` ajoute le cadre au-dessus du bandeau.

Contrôles rapides :
- vraie vidéo 720p fabriquée avec ffmpeg à partir de JPEG générés ; image extraite et regardée :
  commentaire en bas, au-dessus de la date, vignette au-dessus ; durées 3 / 9,5 / 3 s ;
- fenêtre « Photos de la vidéo » dans l'écran virtuel : 11 sur 11 (zones, « Continuer… »,
  réouverture, frappes réelles puis « Retour », fichier et relecture, commentaire vidé, plan) ;
  sources intactes (SHA-256) ;
- contrôles précédents refaits : 20, 12 et 19 sur autant.

**Ancienne prévision de l'étape 4, remplacée** : recherche d'adresse en ligne (Nominatim : relire
sa politique d'usage), et vérification à la main des refus (bibliothèques Apple, formats).

<a id="pistes"></a>

## 9. Pistes pour les versions suivantes

- Valider l'import des mots-clés, personnes et lieux Apple (`applemeta`) sur des bibliothèques
  réelles de chaque génération (testé seulement sur des bases synthétiques).
- Photos 5 à 10 (`photos5.py`) : valider sur des bibliothèques réelles de chaque version de macOS
  (testé sur des bases synthétiques, y compris les fiches de lieux et le GPS) ; albums
  intelligents, albums partagés.
- Lecture vidéo intégrée (aujourd'hui : lecteur système).
- Import d'une trace GPX enregistrée (randonnée, vélo), tracée sous l'itinéraire des photos et
  utilisable par la vidéo (4.1.1 : export seulement ; 5.0 : lue pour géolocaliser les photos d'un
  dossier, § 8.12).
- Cartes figées des carnets et catalogues avec les tuiles agrandies de la 4.1.1 (`upscale=True`).
- Critères des albums intelligents d'iPhoto (bases `Database/`).
- ~~Géocodage hors ligne des coordonnées GPS~~ : fait en 2.12 (GeoNames, villes de plus de
  1 000 habitants).
- Indexation incrémentale de l'index des photos lui-même.
- Villes et régions affichées en français (carte, panneau des lieux) : demanderait le fichier
  `alternateNames` de GeoNames (très gros) ou une table réduite ; la **recherche** par les autres
  noms est faite (5.0.1, prévue).
- Recherche d'adresse en ligne : écartée par l'auteur le 29/12/2026 (politique d'usage de
  Nominatim) ; à ne reprendre que sur sa demande.
- Tester la déconnexion d'un disque en conditions réelles (simulée par renommage dans les tests).
