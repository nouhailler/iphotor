# V4 — Étape 4 : générateur de catalogues

Date : 24/12/2026. Base : `19940e7` (étape 3). Rien n'est commité.

## 1. Moteur de documents étendu (`iphotorlib/documents/`)
Les catalogues reposent sur le moteur de l'étape 3. Les ajouts servent aux deux usages et ne changent pas le rendu des carnets (`test_carnets` reste vert).

**Mise en page**
- **Orientation** : `Document.landscape` (A4 paysage). Largeur et hauteur utiles sont calculées par le document (`text_w`, `text_h`) et non plus fixées.
- **Pied de page** : `page_footer`, répété sur chaque page.
  - ODT : pied de la page maîtresse.
  - DOCX : partie `word/footer1.xml`, déclarée dans `[Content_Types].xml` et les relations.
- **Numéros de page** (`page_numbers`) :
  - ODT : `<text:page-number>` ;
  - DOCX : champ `PAGE` ;
  - HTML : `@page` à l'impression.
- **Introduction** (`Document.intro`), placée après la couverture.
- **Section sans titre** : elle peut porter un saut de page sans titre vide.

**Photos**
- **Titre** (`Image.title`), en gras au-dessus de la légende.
- **Hauteur réglable** des photos d'une grille (`Block.max_h`), pour la taille des vignettes.
- **Disposition éditoriale** (`Block.style = "editorial"`) : chaque photo, avec son titre au-dessus et son texte dessous, est une ligne de tableau insécable. Elle ne se coupe jamais d'une page à l'autre.
- **Fiche** (`Block.kind = "sheet"`) : la photo à gauche, ses informations à droite.
- **Enchaînements** : la photo et la note gardent le paragraphe suivant sur la même page (`keep-with-next` / `keepNext`).

**`sortie.py`** regroupe ce que les deux exports partagent : dossier de travail supprimé à la fin, copies sans métadonnées, cartes figées et écriture au format demandé. `carnet.export` l'utilise désormais.

## 2. Catalogues (`iphotorlib/documents/catalogue.py`, `iphotorlib/projets.py`)

### Champs
Treize champs, choisis un par un : titre, légende, date et heure, lieu, pays et ville, appareil, objectif, focale, ouverture, vitesse, ISO, dimensions, nom du fichier.

Leurs valeurs sont formatées pour être lisibles sans libellé, par exemple « 35 mm (≈ 56 mm en 24 × 36) », « f/8 », « 1/250 s », « ISO 100 » ou « 1400 × 930 px ».

**Rien n'est inventé** :
- un champ inconnu est omis dans les grilles, et marqué « non renseigné » dans les fiches techniques ;
- un nom de fichier n'est pas pris pour un titre ;
- la légende est celle du catalogue, sinon le commentaire de la bibliothèque ;
- le lieu est le nom de lieu Apple, sinon les coordonnées ;
- pays et ville viennent du cache `photo_place`, sinon du GeoNames local s'il est installé.

### Modèles

| Modèle | Construction |
|---|---|
| Classique | Une grille (3 colonnes par défaut) avec titre, légende et date |
| Éditorial | Photos grandes (2 par page en A4 portrait), titre au-dessus, légende en texte courant, ligne d'informations |
| Chronologique | Section par année, titre par mois, note par jour avec le nombre de photos ; « Sans date » à la fin |
| Géographique | Section par pays (ordre alphabétique), titre par région, note par ville ; « Lieu inconnu » pour les photos sans coordonnées ou loin de toute ville connue |
| Voyage | Section « Itinéraire » (carte d'ensemble), puis une section par journée avec sa carte, ses arrêts et sa grille. Les étapes sont **numérotées à la suite** : avec une numérotation selon le calendrier, une sélection couvrant deux années donnait « Étape 399 » |
| Technique | Une fiche par photo (deux par page), avec toutes les informations choisies |

### Options
- titre (le nom du catalogue), sous-titre (vide : période et nombre de photos), introduction, pied de page ;
- colonnes (1 à 4) et taille des vignettes (petites, moyennes, grandes) ;
- portrait ou paysage ;
- couverture (photo au choix, sinon la première) ;
- numérotation des photos (« 1. Titre », ou « N° 6 » sans titre) et des pages ;
- cartes du modèle Voyage, faites uniquement à partir des tuiles en cache.

Changer de modèle reprend ses colonnes, sa taille de vignettes et ses champs ; textes, orientation et couverture sont conservés.

### Stockage
`projets.sqlite3` passe au **schéma 2** avec les tables `catalogues` (nom, options JSON) et `catalogue_photos` (référence, date, coordonnées, position, légende, écartée, informations JSON connues à l'ajout).

La migration v1 → v2 conserve les voyages. La sauvegarde `projets.sqlite3.bak-v1` est faite avant, par le mécanisme existant `open_user_db` ; un test le vérifie.

Opérations disponibles :
- ajouter sans doublon ;
- réordonner (liste complète, ou déplacement borné) ;
- trier par date (photos sans date à la fin) ou par nom ;
- écarter, saisir une légende, retirer, renommer, dupliquer, supprimer.

Aucune ne touche aux photos.

## 3. Interface (`iphotor.py`)
- **Fenêtre *Catalogues*** (`CatalogueWindow`, une `StudioWindow` : taille mémorisée, styles et couleurs existants ; l'onglet reprend le `ttk.Notebook` de la fenêtre Nuages).
- **Accès** : *Outils › Catalogues…* et *Catalogues* dans le nouveau groupe **PUBLICATION** du panneau latéral, prévu par l'architecture cible.
- **Colonnes** :
  - **Catalogues** : liste, *Dupliquer*, *Supprimer…* (confirmation ; aucune photo supprimée).
  - **Photos** : numérotées dans l'ordre du document, les écartées en gris, la couverture signalée ; sélection multiple. Commandes : *↑ ↓* (Alt+↑ / Alt+↓), *Début*, *Fin*, *Trier* (date, nom), *Écarter / reprendre* (Suppr), *Retirer…*, *Ajouter…*.
  - **Réglages**, en trois onglets :
    - *Mise en page* : modèle et description, titre, sous-titre, pied de page, introduction, colonnes, vignettes, orientation, couverture, numérotations, cartes ;
    - *Informations* : les 13 champs ;
    - *Photo* : aperçu, informations connues, légende propre, *Utiliser comme couverture*.
- **Création** (`NewCatalogueDialog`) à partir de la sélection, de la vue affichée (collection, album, période, jour, pays, itinéraire…) ou d'un **voyage**. Pour un voyage, ses légendes sont reprises et le modèle Voyage est proposé.
- **Informations** (`catalogue_items`) : elles viennent des index existants (métadonnées, lieux Apple, cache `photo_place`, coordonnées de la base Photos). Rien n'est lu dans les sources au-delà.
- ***Aperçu*** : il produit le document tel qu'il sera exporté. C'est le **PDF tiré du même ODT** si LibreOffice est installé, la page web sinon. Il est créé dans un dossier temporaire et ouvert dans l'application par défaut.
- **Export** : dans un thread avec `TaskDialog` annulable. La destination est vérifiée par `export.check_destination`. Le HTML va dans un nouveau dossier « Catalogue - nom » ; le PDF passe par l'ODT et LibreOffice (entrée grisée sans LibreOffice).

## 4. Jeu de démonstration et exemples réels
`tests/demo_catalogues.py <dossier>` construit une sélection variée de **16 images générées**. Aucune photo réelle n'est utilisée.

- quatre pays (France, Suisse, Italie, Portugal), plusieurs régions et villes ;
- deux années, trois appareils dont un téléphone sans objectif ni vitesse, une photo sans EXIF ;
- une photo sans date, une photo sans coordonnées ni lieu.

Le script crée un catalogue par modèle, plus une variante « paysage » : 4 colonnes, sans couverture, photos numérotées, une photo écartée, une légende propre, une photo déplacée. Il exporte ensuite les 28 documents.

Mesures sur cette machine :

| Catalogue | PDF | Orientation | ODT | DOCX | HTML |
|---|---|---|---|---|---|
| Classique | 3 p. | portrait | 424 Ko | 424 Ko | 452 Ko |
| Éditorial | 9 p. | portrait | 424 Ko | 424 Ko | 452 Ko |
| Chronologique | 7 p. | portrait | 424 Ko | 424 Ko | 456 Ko |
| Géographique | 7 p. | portrait | 424 Ko | 424 Ko | 456 Ko |
| Voyage | 13 p. | portrait | 424 Ko | 424 Ko | 456 Ko |
| Technique | 10 p. | portrait | 424 Ko | 424 Ko | 460 Ko |
| Classique paysage | 3 p. | **paysage** | 392 Ko | 396 Ko | 420 Ko |

- **Durée totale des 28 exports** : 16 s, dont la majeure partie pour les 7 conversions PDF par LibreOffice.
- **Pages HTML contenant « http »** : 0 sur 7.
- **Copies des photos** : 0 balise EXIF sur les 111 images.
- **Relecture des DOCX par LibreOffice** :
  - technique : 10 pages, comme le PDF tiré de l'ODT ;
  - paysage : 4 pages, contre 3 pour le PDF tiré de l'ODT. Les tableaux Word ont des marges de cellule légèrement différentes ; le contenu est identique.
- **Contrôle à l'œil** : les pages PDF ont été rendues en images et regardées.
  - Trois défauts ont été vus, puis corrigés :
    - dans l'éditorial, une note passait seule en haut de page, puis il n'y avait plus qu'une photo par page ;
    - le modèle Voyage numérotait « Étape 399 » ;
    - l'introduction collait à la couverture.
  - Le rendu final : grilles et légendes alignées, fiches techniques lisibles, couverture, pied de page et numéros de page présents.

## 5. Tests (sans interface, lancés à cette étape)

| Suite | Résultat |
|---|---|
| `py_compile` (tout), `ruff` F821 (noms non définis) | OK |
| `test_lib`, `test_design`, `test_v4`, `test_carnets` | OK |
| `test_core`, `test_photos_versions` | cohérent ✔ |
| `test_osutil` | OK (1 ignoré, propre à Windows) |
| **`test_catalogues`** (nouveau) | **17 tests, OK** |

Les 17 tests de `test_catalogues.py` couvrent :

- **Valeurs** : rien n'est inventé (13 champs vides sur une photo inconnue) ; formats (date, focale équivalente, vitesse, dimensions, pays et ville) ; priorité de la légende ; lieu.
- **Changement de modèle** : textes et orientation conservés.
- **Migration v1 → v2** : voyages conservés, sauvegarde `.bak-v1`.
- **Ordre et légendes** : ordre initial, ajout sans doublon, déplacement borné, tri, réordonnancement partiel, exclusion, légende, retrait, suppression.
- **Chaque modèle** : couverture choisie, sections par année, par pays, étapes numérotées à la suite, fiches « non renseigné », numérotation éditoriale, photo introuvable signalée.
- **Mise en page** : ODT paysage avec pied de page et numéro de page ; DOCX paysage avec `footer1.xml` déclaré, champ PAGE et XML bien formés ; HTML paysage sans ressource distante.
- **Démonstration** : les 7 catalogues dans les 4 formats, avec les sources inchangées (SHA-256).
- **Relecture** des DOCX par LibreOffice.

`test_catalogues` est ajouté à `run_tests.sh` et à la CI Windows. La CI n'a pas tourné, puisque rien n'est poussé.

`test_design` a d'abord échoué : une variable de boucle `c` ressemblait à un rôle de couleur. J'ai renommé la variable, pas le test.

## 5 bis. Correction pendant l'essai : « Itinéraire de la vue »
Pendant l'essai du paquet `3.0.0+v4etape4`, l'utilisateur a signalé que ce lanceur ne semblait pas fonctionner. Je l'ai reproduit sur la bibliothèque de démonstration, en pilotant l'application par script dans un environnement isolé.

- **Cause** : dans la chronologie, la grille montre des cases d'années, de mois ou de jours, pas des photos. La vue comptait donc 0 photo, et le lanceur répondait « Aucune photo dans la vue affichée ».
- **Second défaut** : sur des photos sans coordonnées, la carte affichait « aucune photo datée », ce qui était faux.
- **Corrections** :
  - dans la chronologie, l'itinéraire porte sur les photos de l'année ou du mois affiché. La grille passe à « Photos de … », comme avec « Voir les N photos » ;
  - au niveau des années, un message invite à choisir une période ;
  - sans photo géolocalisée, la carte le dit et indique d'où viennent les coordonnées.
- **Vérification** : trois cas rejoués après correction. Chronologie au niveau des années : message. Chronologie 2011 : itinéraire de 2 jours et 17 photos. Vue de photos sans coordonnées : message juste. Le guide décrit maintenant ce lanceur.

## 5 ter. Demande pendant l'essai : itinéraire et carnet depuis la carte
L'utilisateur souhaite partir de la carte : cliquer sur une journée, voir son itinéraire et ses photos, puis en tirer un document exportable.

- **Liste par journées** : *Classer par Lieux / Journées*, au-dessus de la liste de la carte. Les photos y sont rangées par année, mois et jour, avec les villes traversées quand les noms de lieux sont installés.
- **Clic sur une période** : un jour, un mois ou une année trace l'itinéraire, cadre la carte et remplit le bandeau.
- **Bouton « Créer le carnet… »** dans la barre de l'itinéraire, pour les jours affichés.
  - Il crée un carnet de voyage avec les photos de l'itinéraire et, si on le demande, les photos sans coordonnées des mêmes jours.
  - Il ouvre ensuite « Carnets de voyages », d'où l'on exporte en ODT, PDF ou Word avec le moteur de l'étape 3.
  - Il n'écrit que dans `projets.sqlite3`.
- **Lanceur « Itinéraire de la vue »** : sans photo affichée, il ouvre la carte rangée par journées.
- **Vérification** : parcours rejoué sur la démo, en pilotant l'application par script.
  - Un clic sur le 18/04/2011 donne un itinéraire d'un jour, 6 photos, et le bouton est visible.
  - Le carnet compte 16 photos, dont 10 sans coordonnées.
  - Exports ODT, DOCX et PDF : le PDF fait 4 pages avec les photos.
  - Le lanceur depuis la chronologie ouvre la carte par journées.
  - Aucune erreur Tk ; `test_design` OK.

## 5 quater. Demandes pendant l'essai : plage horaire et une photo par page
- **Plage horaire sur la carte** : *Heures : de … à …*, dans la barre de l'itinéraire.
  - Elle accepte 14, 14:30 ou 14h30, et une plage peut passer minuit.
  - Elle limite l'itinéraire, le bandeau et le carnet créé, y compris les photos sans coordonnées ajoutées.
  - Une plage sans photo est refusée avec un message, et la plage précédente est gardée.
- **Carnet, « 1 photo par page (grande) »** : chaque photo commence une page, à la taille utile de la page moins la place de la légende (17 × 22,2 cm en A4 portrait).
  - Les copies réduites passent à 2 600 px de grand côté, au lieu de 1 400 ou 2 000.
  - Mise en œuvre : ODT (style de paragraphe `Photo page` avec saut de page), DOCX (`pageBreakBefore`), HTML (saut de page à l'impression).
- **Vérification** sur la démo (journée du 5 août 2011, 11 photos géolocalisées) :
  - avec la plage 11:00–15:49, l'itinéraire garde 5 photos ;
  - le carnet compte 17 photos, toutes dans la plage, dont 12 sans coordonnées ;
  - le PDF fait 19 pages : la présentation, l'en-tête du jour, puis 17 pages d'une photo chacune ;
  - exports ODT, DOCX et HTML produits ;
  - `test_carnets`, `test_catalogues` et `test_design` OK.

## 5 quinquies. Pages « une photo par page » : photo centrée, marges réduites
Demande après l'essai de l'ODT : centrer la photo sur la page et réduire les marges latérales.

- **Mise en page** : les pages de photos ont leur propre style de page.
  - Marges : 1 cm à gauche et à droite, 1,5 cm en haut et en bas, au lieu de 2 cm.
  - Taille maximale d'une photo : 19 × 24,1 cm en A4 portrait, au lieu de 17 × 22,2 cm.
- **Mise en œuvre** :
  - ODT : style de page « Photo », et les titres reviennent au style « Standard » ;
  - DOCX : section aux marges réduites ;
  - HTML : `@page photo` à l'impression.
- **Centrage vertical** : un paragraphe vide de hauteur exacte précède chaque photo. Sa hauteur est calculée d'après la hauteur de la photo et une estimation de sa légende. LibreOffice ignore le centrage vertical de page de Word (`w:vAlign`), d'où ce procédé.
- **Vérification** :
  - le PDF tiré de l'ODT et le DOCX relu par LibreOffice montrent des photos centrées ;
  - le PDF reste à 19 pages ; le DOCX en fait 20, la mention finale du carnet ayant sa propre page ;
  - les PDF des catalogues de démonstration ont le même nombre de pages qu'avant ;
  - `test_carnets`, `test_catalogues` et `test_design` OK.

## 6. Reste à faire
- **Interface** : non essayée à cette étape, comme convenu. Points à regarder :
  - création depuis la sélection, depuis une vue et depuis un voyage ;
  - réordonnancement à plusieurs photos ;
  - changement de modèle ;
  - enregistrement des textes : l'introduction en quittant le champ, la légende par Entrée ou en changeant de photo ;
  - aperçu PDF et export dans les 4 formats ;
  - thème sombre.
- **Informations figées à l'ajout** : elles sont copiées lors de l'ajout au catalogue. Une analyse des métadonnées faite après coup ne les met pas à jour : il faut retirer puis rajouter les photos. Une commande « Relire les informations » pourra suivre si le besoin se confirme.
- **Différence ODT / DOCX** : un document Word relu par LibreOffice peut compter une page de plus que le PDF, qui est tiré de l'ODT.
