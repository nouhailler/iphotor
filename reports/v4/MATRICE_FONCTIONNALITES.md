# Matrice des fonctionnalités demandées pour la V4 — état au départ (3.0.0)

Pour chaque fonctionnalité du cahier des charges V4 : ce qui existe déjà, ce qu'il faut réellement
développer. État au 24/12/2026, commit `cd26287`.

**Statuts**
- **F** — déjà fonctionnel et testé (test automatique réussi ou essai de l'auteur).
- **I** — déjà implémenté mais non vérifié.
- **P** — partiellement implémenté.
- **AM** — existe, à améliorer (ergonomie, présentation).
- **ABS** — absent.
- **DEP** — non réalisable sans nouvelle dépendance ou évolution d'architecture.

## Chantier 1 — Perfectionnement de la V3

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| Fenêtres secondaires harmonisées | AM | thème, boîtes de message, Réglages et visionneuse alignés en V3 ; statistiques, doublons, recherche avancée, comparaison, EXIF, carte gardent leur disposition 2.x | en-tête commun (titre, sous-titre, actions), barre d'actions principale / secondaire, panneaux, tableaux et filtres communs ; tailles et positions mémorisées |
| Statistiques : indicateurs, filtres, passage aux photos | AM | `StatsWindow` en cartes, filtrage croisé, clic → photos, export (2.10) ; non essayées en détail | hiérarchie des indicateurs, filtres période / appareil / format / lieu visibles, données manquantes distinguées |
| Doublons : groupes, comparaison, exacts / ressemblances | AM | `DuplicatesWindow` : exacts (SHA-256), quasi-identiques, proches (pHash), aucune suppression | présentation par groupe avec vignettes comparées, navigation fichier par fichier, rappel « aucune suppression » |
| Recherche avancée : critères, combinaison, résultats, collection | AM | `AdvancedSearchDialog` : règles ET / OU, enregistrer la recherche ou un album intelligent | présentation des critères ; groupes de conditions (avec A) |
| Chronologie : périodes, navigation, accès aux photos | F / AM | `timeline.py`, vue chronologie année / mois / jour (tests V2) | lecture des périodes, liens vers voyages et catalogues |
| HiDPI de la carte | P | tuiles 256 px affichées à l'échelle 1 (A7) ; cache, hors ligne, désactivation fonctionnent | tuiles agrandies au rapport d'échelle, ou niveau de zoom +1 recomposé (netteté) ; marqueurs et itinéraires à l'échelle |
| Gestion du cache des tuiles | P | `TileStore.prune` écrit, jamais appelé (A8, choix volontaire) | réglage explicite (taille, vidage manuel, âge), expliqué dans Réglages |
| Performances grandes photothèques | P | mesures 2.x jusqu'à 100 000 photos (indexation, recherche, statistiques, doublons) | mesures de l'ouverture, de la grille V3 (A22), de la mémoire ; optimisations ciblées ; progression et annulation là où il en manque |
| Suites d'interface réexécutées | P | exécutées sous Windows (CI) : 49/49, 65/67, 44/44, 36/36 ; pas sous Linux depuis la réparation | exécution Linux ; A23, A24 |
| A19 (`main thread is not in main loop`) | I | correctif probable en V3 (`gc.collect()` à la fermeture) | essais de fermeture répétés, fermeture pendant un traitement |
| Temps de dessin de la grille (A22) | ABS | — | mesure outillée |
| Captures réelles avant / après | P | outil `reports/v3/outils/capturer_v3.py`, séries « avant » 2.17 et étape 3 | séries 3.0.0 et V4 |
| Tailles de fenêtre, thèmes clair / sombre | P | captures V3 à 1366 et 1920 px, échelles 1 et 1,5 | vérification systématique des fenêtres secondaires |
| Fabrication Windows (A5) | ABS | cause confirmée (`sys.modules` dans `build_windows.py`) | correctif, puis essai réel de l'exécutable en CI |
| Tests Windows stricts (A25) | P | CI exécute toutes les suites | faire échouer l'étape quand une suite échoue |

## Chantier 2 — Nouveaux espaces

### A. Collections intelligentes enrichies

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| Combinaison de critères ET / OU | F | `search.compile_criteria`, `match` all / any (tests `test_lib`, V2) | — |
| Groupes de conditions imbriqués | ABS | une seule liste de règles | format `{"match", "rules", "groups"}` rétrocompatible ; compilation récursive |
| Période, date, année, mois, intervalle | F | champs `date`, `taken`, opérateurs le / avant / après / entre / année / mois | — |
| Appareil, objectif, focale, ouverture, ISO, pose | F | champs `make`, `model`, `lens`, `focal`, `focal35`, `aperture`, `exposure`, `iso` | plages prédéfinies (focales, ISO) dans l'interface |
| Lieu : pays, région, ville | ABS | GeoNames disponible (`lieux.Gazetteer`), seulement sur la carte | table de cache `photo_place` remplie à partir du GPS ; champs `country`, `region`, `city` |
| Coordonnées GPS (présence, zone) | P | `gps` oui / non | critère « dans un rayon de » ou « dans un rectangle » |
| Format (JPEG, RAW, HEIC, vidéo…) | P | `ext`, `raw`, `media` | champ « format » à choix |
| Dimensions, orientation | F | `width`, `height`, `megapixels`, `orientation`, `ratio` | — |
| Favoris, tags, notes personnelles | F | `favorite`, `tag`, `note` | — |
| EXIF présent / absent | F | `has_exif` | — |
| Album ou dossier d'origine | P | `album` (nom), `folder` (sous-dossier) | choix dans la liste des albums / dossiers |
| Nombre de résultats immédiat | ABS | — | comptage asynchrone pendant l'édition |
| Actualisation automatique | I | les albums intelligents sont réévalués à l'ouverture | réévaluation après analyse, annotation ou réindexation |
| Modifier, dupliquer, renommer, supprimer | P | modifier, renommer, supprimer (`smart_menu`) | dupliquer |
| Créer depuis une recherche avancée | F | « Enregistrer… › Album intelligent » | — |
| Migration des collections existantes | — | `collections.sqlite3` versionnée, sauvegarde avant migration | format des critères inchangé pour les anciens (lecture rétrocompatible) |

### B. Explorateur photographique EXIF

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| Appareils : liste, comptes | F | `stats` : `cameras`, `camera_bytes` | page dédiée |
| Appareils : par année, première / dernière utilisation, évolution | P | `main_camera` par année | tableau première / dernière date, courbes par année |
| Objectifs : liste, comptes, par période, comparaison | P | `lenses`, matrice appareil × objectif | répartition temporelle, comparaison |
| Focales : répartition, plages, évolution, fixes / zooms | P | `focal` par tranches | évolution par année ; fixe / zoom : **DEP** (déduit seulement du nom d'objectif ou de la variance des focales d'un même objectif ; à présenter comme une estimation, ou à ne pas faire) |
| Ouvertures : répartition, par appareil / objectif | P | `aperture` par tranches | comparaison croisée |
| ISO : répartition, évolution | P | `iso` par tranches | évolution par année |
| Vitesses d'obturation | P | `exposure` par tranches | — |
| Modes d'exposition, flash | ABS / DEP | non lus | évolution du schéma de `metadata.sqlite3` (v3) et relecture des fichiers |
| Absent / inconnu / renseigné distingués | P | `with_exif`, `without_exif`, `analysed` | par champ : renseigné / absent dans l'EXIF / fichier non analysé |
| Filtres croisés, clic → photos | F | `stats.matches`, filtrage croisé, `flt` vers la grille | — |
| Sans relire les fichiers à l'ouverture | F | l'index des métadonnées suffit | — |

### C. Carnet de voyages photographique

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| Itinéraire par jour, arrêts, distances | P | `GeoWindow._build_route` (jours, arrêts, villes, km à vol d'oiseau), lecture, survol croisé | extraire le calcul dans `iphotorlib/voyage.py` (sans Tk), testable |
| Lieux connus | P | GeoNames hors ligne | — |
| Voyage persistant (nom, description, journées) | ABS | — | base `voyages.sqlite3` (données utilisateur) |
| Création depuis période, sélection, collection, pays, itinéraire | ABS | les sources existent (chronologie, sélection, albums intelligents, carte) | assistant de création |
| Photos sans GPS dans le voyage | ABS | — | rattachées à leur journée, jamais positionnées |
| Éditeur du carnet (titres, textes, légendes, choix, ordre, cartes, EXIF, modèle, aperçu) | ABS | — | fenêtre d'édition |
| Exports HTML / PDF / ODT / DOCX | ABS / DEP | galerie HTML simple (`export.write_gallery`) | générateur de documents ; PDF : voir `DEPENDANCES_ET_LICENCES.md` |
| Carte figée dans le document | ABS | tuiles en cache | image de carte composée à partir des tuiles en cache (© OSM obligatoire) |

### D. Générateur de catalogues

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| Sources (collection, album, itinéraire, voyage, période, jour, pays, sélection) | P | toutes les vues existent dans l'application | passer la vue ou la sélection au générateur |
| Champs affichables au choix | ABS | les données existent (index, EXIF, lieux, légendes) | sélection des champs |
| 6 modèles | ABS | — | modèles sur le moteur commun avec C |
| Personnalisation (titre, intro, pied, numérotation, colonnes, orientation, couverture) | ABS | — | |
| Aperçu, réordonner, exclure, légendes propres au catalogue | ABS | — | stockées dans le projet de catalogue, jamais dans les photos |
| Exports HTML / PDF / ODT / DOCX | ABS / DEP | galerie HTML | moteur commun avec C |

### E. Recherche visuelle locale

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| Images identiques / quasi identiques | F | SHA-256 et pHash (`duplicates.py`, tests V2) | réutiliser dans la page de recherche visuelle |
| Scène ou composition similaire | DEP | — | modèle d'apprentissage local (embeddings) : dépendances facultatives `onnxruntime` + `numpy` + fichier de modèle |
| Index visuel séparé, progressif, reprenable | ABS | le modèle d'index EXIF (incrémental, signature, lots, annulation) est réutilisable | `visuel.sqlite3` dans le cache |
| Recherche depuis une photo / une image externe | ABS | — | page dédiée |
| Activer / désactiver, supprimer l'index seul | ABS | — | Réglages |
| Jeu de test à similarités connues | ABS | images synthétiques de `tests/fixtures.py` | jeu dédié, provenance documentée |

## Chantier 3 — Licence

| Fonction | Statut | Existant | À développer |
|---|---|---|---|
| `LICENSE` MIT | ABS | « License: none » dans le paquet | fichier, après confirmation du titulaire |
| Titulaire des droits | **non établi** | identifiant GitHub et Git « nouhailler » seulement | **à confirmer par l'auteur** |
| Badge et section Licence du README | ABS | mention « aucune licence » | |
| Licences des dépendances et ressources | P | OSM (ODbL) et GeoNames (CC BY 4.0) cités dans le code et l'interface | document complet (voir `DEPENDANCES_ET_LICENCES.md`) |

## Organisation de l'interface (section 6 du cahier des charges)

Navigation réelle de la 3.0.0 (panneau latéral) : EXPLORER, ORGANISATION, EMPLACEMENTS,
COLLECTIONS, ANALYSE, CARTOGRAPHIE (et HISTORIQUES en mode Collections), lanceurs Statistiques,
Doublons, Comparaison, Carte, Itinéraire de la vue, Albums virtuels et panier. La proposition du
cahier des charges est compatible : il manque le groupe **PUBLICATION** et les lanceurs Explorateur
EXIF, Recherche visuelle, Carnets de voyages, Catalogues. Détail dans `ARCHITECTURE_CIBLE.md` § 5.
