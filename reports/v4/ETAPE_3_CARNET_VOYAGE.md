# V4 — Étape 3 : carnets de voyages et moteur de documents

Date : 24/12/2026. Base : `be61e53` (étape 2). Rien n'est commité.

## 1. Voyages (`iphotorlib/voyage.py`, `iphotorlib/projets.py`)

### Journées, arrêts, distances
- `build_days` range les photos par jour de prise de vue. L'ordre choisi par l'utilisateur est conservé à l'intérieur d'une journée.
- Le **numéro de jour suit le calendrier** : le 5 juillet est le « Jour 3 » d'un voyage commencé le 3, même sans photo le 4.
- Les photos sans date forment une dernière section, « Sans date ».
- **Arrêts** : photos à moins de 50 m et de 30 minutes d'écart. L'algorithme est celui de l'itinéraire de la carte : `GeoWindow._aggregate` appelle maintenant `voyage.aggregate`, ce qui évite une seconde implémentation.
- **Distance** : somme à vol d'oiseau des écarts entre arrêts successifs, indiquée comme telle.
- **Photo sans coordonnées** : elle reste dans sa journée, sans position sur la carte. Elle n'est ni écartée ni déplacée.
- `exif_line` fournit une ligne de réglages lisible, par exemple « Canon EOS 450D · 50 mm · f/2,8 · 1/125 s · ISO 200 ».

### Stockage
- Nouvelle base personnelle `projets.sqlite3`, dans le dossier de données d'iphotor, ouverte par `storage.open_user_db`. Elle est donc versionnée, avec une sauvegarde `.bak-vN` avant chaque migration, et refusée à l'intérieur d'une source protégée (`assert_outside`).
- Tables :
  - `voyages` : nom, texte de présentation, options JSON ;
  - `voyage_photos` : référence, date, coordonnées, position, légende, écartée, ligne EXIF ;
  - `voyage_jours` : titre et récit par journée.
- Un voyage ne contient que des **références**. Légendes et textes ne sont jamais écrits dans les photos.

## 2. Moteur de documents (`iphotorlib/documents/`)
Il est commun aux carnets (étape 3) et prévu pour les catalogues (étape 4). Il n'ajoute aucune dépendance : tout passe par la bibliothèque standard et Pillow.

| Module | Rôle |
|---|---|
| `modele.py` | Modèle neutre : `Document` → `Section` → `Block` (titre, paragraphe, grille de photos, image, tableau de faits, note), A4, marges de 2 cm |
| `images.py` | Copie réduite d'une photo : ouverte en lecture seule, redressée selon l'EXIF, enregistrée en JPEG **sans aucune métadonnée** (ni EXIF ni GPS) |
| `html.py` | `index.html` + dossier `images/`. CSS intégrée, mise en page d'impression A4, **aucune ressource distante** |
| `odt.py` | OpenDocument écrit avec `zipfile` : `mimetype` en premier et non compressé, manifeste, styles nommés (Titre, Titre 1/2, Corps, Légende…), page A4 |
| `docx.py` | Office Open XML : images DrawingML intégrées, tableaux sans bordure, saut de page avant chaque journée, styles nommés |
| `pdf.py` | Conversion par LibreOffice (`soffice --headless`) avec un profil temporaire. Si LibreOffice est absent, l'entrée PDF est grisée et un message l'explique |
| `carnet.py` | Voyage → `Document` (présentation, une section par journée) et `export()` complet |

Les lignes d'une grille de photos ne se coupent pas d'une page à l'autre (`keep-together` en ODT, `cantSplit` en DOCX). Sans cela, une légende pouvait passer seule sur la page suivante ; le défaut a été vu dans le premier rendu, puis corrigé.

## 3. Carte figée (`iphotorlib/cartefixe.py`)
- Image composée uniquement à partir des tuiles OpenStreetMap **déjà en cache** (`CACHE_DIR/tuiles`). **Aucun téléchargement** n'a lieu pendant l'export.
- Une zone jamais affichée dans la carte d'iphotor apparaît en fond uni. Le carnet porte alors la note « Fond de carte incomplet… ».
- Contenu : tracé par journée en couleur, liaisons pointillées entre journées, départ et arrivée cerclés.
- L'attribution « © les contributeurs d'OpenStreetMap » est inscrite sur l'image dès qu'une tuile est utilisée, et rappelée dans le pied du carnet (ODbL).
- Le carnet contient une carte du voyage entier (1 800 × 1 100 px) et une carte par journée (1 700 × 680 px, soit environ 6,8 cm de haut sur la page).

## 4. Interface (`iphotor.py`)
- **Fenêtre *Carnets de voyages*** (`VoyageWindow`, une `StudioWindow` : taille mémorisée, styles existants, aucun nouveau composant de design). Accès : *Outils › Carnets de voyages…* et *Carnets de voyages* dans le groupe CARTOGRAPHIE du panneau latéral.
- **Colonnes** :
  - à gauche, la liste des voyages, avec *Renommer…* et *Supprimer…* (confirmation ; aucune photo supprimée) ;
  - au centre, la présentation du carnet, puis les journées dépliables avec leurs photos (écartées en gris, « sans position ») ;
  - à droite, le détail de l'élément choisi.
- **Détail** :
  - Présentation : résumé, texte d'introduction, options (cartes, noms des arrêts, réglages des photos, 1 à 3 photos par ligne), *Ajouter des photos…* ;
  - Journée : titre facultatif, récit, *Voir ces photos dans la grille* ;
  - Photo : aperçu (chargé dans un thread), date, coordonnées, réglages, légende, *Écarter*, *Plus tôt / Plus tard*, *Retirer du voyage*.
- **Création** (`NewVoyageDialog`) à partir de la sélection ou de la vue affichée : période de la chronologie, collection, album, recherche par pays ou par période, itinéraire… Les vidéos sont ignorées. Un nom est proposé à partir du titre de la vue ou de la période.
- **Coordonnées** : `voyage_items` prend la date et le GPS dans l'index des métadonnées, puis, à défaut, dans la base Photos (`library_gps`). Rien n'est lu dans les sources au-delà de ce que font déjà les index.
- **Export** (`export_voyage`) :
  - dans un thread, avec `TaskDialog` annulable ;
  - destination vérifiée par `export.check_destination`, qui refuse une destination à l'intérieur d'une source ;
  - HTML : un nouveau dossier « Carnet - nom », jamais un dossier existant (`unique_path`) ;
  - PDF : par un ODT temporaire ;
  - les fichiers intermédiaires sont supprimés à la fin.
- ***Aperçu*** : page web générée dans un dossier temporaire, puis ouverte dans le navigateur.
- **Noms des arrêts** : Gazetteer GeoNames local, s'il est installé ; sinon les arrêts sont simplement omis.
- **Paquet Debian** : `build-deb.sh` copie maintenant les sous-paquets (`iphotorlib/documents/`). Pour Windows, `build_windows.py` les inclut déjà (`--collect-submodules iphotorlib`).

## 5. Jeu de démonstration et exemples réels
`tests/demo_carnets.py <dossier>` crée deux voyages à partir d'**images générées**. Aucune photo réelle n'est utilisée.

- **« Savoie, juillet 2010 »** : 3 journées géolocalisées, textes, légendes, réglages EXIF, une photo écartée.
- **« Provence »** : 2 journées dont deux photos sans coordonnées, une photo sans date, 3 photos par ligne.

Le script exporte ensuite les 8 documents (2 voyages × 4 formats). Mesures sur cette machine, cache de tuiles vide :

| | Voyage 1 | Voyage 2 |
|---|---|---|
| Photos dans le carnet | 8 / 9 (1 écartée) | 6 / 6 |
| PDF | 4 pages A4, 308 Ko | 4 pages A4, 188 Ko |
| ODT / DOCX | 208 Ko / 212 Ko | — |
| Relecture par LibreOffice de l'ODT et du DOCX | 4 pages chacun | — |
| Occurrences de « http » dans `index.html` | 0 | 0 |

- **Durée totale des 8 exports** : 3,5 s.
- **Copies des photos** : 0 balise EXIF.
- **Rendu** : les pages PDF ont été rendues en images et vérifiées à l'œil (titres, grilles, légendes sous leurs photos, sauts de page, section « Sans date »). L'ODT et le DOCX donnent la même mise en page.

## 6. Tests (sans interface, lancés à cette étape)

| Suite | Résultat |
|---|---|
| `py_compile` (tout), `ruff` F821 (noms non définis) | OK |
| `test_lib` | OK |
| `test_core`, `test_photos_versions` | cohérent ✔ |
| `test_design` | OK |
| `test_osutil` | OK (1 ignoré, propre à Windows) |
| `test_v4` | 18 tests, OK |
| **`test_carnets`** (nouveau) | **12 tests, OK** |

Les 12 tests de `test_carnets.py` couvrent :

- les journées : numérotation selon le calendrier, arrêts, photos sans GPS gardées dans leur jour, « Sans date », période ;
- la ligne EXIF ;
- `projets` : création, absence de doublon à l'ajout, légende, photo écartée, récit, ordre, options par défaut conservées, renommage, retrait, suppression ;
- le refus d'une base placée dans une source ;
- la copie sans métadonnées, avec l'original vérifié intact (SHA-256) ;
- la carte hors ligne (cache vide, puis une tuile ajoutée) ;
- le HTML sans ressource distante, avec un texte bien échappé ;
- l'ODT (`mimetype` en premier et non compressé, XML bien formés, 3 images) ;
- le DOCX (XML bien formés, 3 médias) ;
- la conversion par LibreOffice de l'ODT et du DOCX en PDF ;
- le PDF sans LibreOffice (erreur claire, aucun fichier créé) ;
- les deux voyages de démonstration exportés dans tous les formats, avec les sources inchangées.

`test_carnets` est ajouté à `run_tests.sh` et à la CI Windows. La CI n'a pas encore tourné, puisque rien n'est poussé.

Deux de ces tests ont d'abord échoué :

- **Numérotation des jours** : le module numérotait les jours à la suite. J'ai choisi la numérotation selon le calendrier, plus juste pour un carnet, et le test l'exige.
- **Construction sans photo** : le test appelait la construction sans aucune photo préparée. Il fournit maintenant les photos et vérifie aussi le cas vide.

## 7. Reste à faire
- **Interface** : non essayée à cette étape, comme convenu. Points à regarder :
  - création depuis la sélection et depuis une vue ;
  - édition des textes : l'enregistrement a lieu en changeant d'élément ou en fermant la fenêtre ;
  - *Plus tôt / Plus tard* ;
  - aperçu et export dans les 4 formats ;
  - thème sombre ;
  - *Voir ces photos dans la grille* en mode bibliothèque et en mode dossier.
- **Cartes** : leur qualité dépend des tuiles déjà vues dans la carte d'iphotor. Pour un fond complet, il faut parcourir la zone dans la carte avant l'export.
- **Ordre des photos** : *Plus tôt / Plus tard* agit à l'intérieur d'une journée. On ne déplace pas une photo d'un jour à l'autre : sa date de prise de vue fait foi.
- **Windows** : la recherche de LibreOffice couvre `Program Files` ; c'est à vérifier sur une vraie machine.
