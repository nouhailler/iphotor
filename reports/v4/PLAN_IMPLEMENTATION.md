# Plan de réalisation — V4

Une étape à la fois, avec bilan et accord de l'auteur avant la suivante ; un commit par étape validée,
sur accord ; aucun push, paquet Debian, étiquette ni release sans accord explicite.

**Tests.** Règle de travail de l'auteur depuis la V3 : pas de longues suites de tests pendant le
développement ; seulement compilation et contrôles statiques, l'auteur essayant lui-même les paquets
d'essai. Le cahier des charges V4 demande pourtant des tests réellement exécutés à chaque étape. Le
plan propose donc :
- tests **sans interface** des nouveaux modules `iphotorlib/` écrits avec chaque étape (rapides,
  quelques secondes) ;
- suites **d'interface** exécutées par la CI Windows à chaque push, et sous Linux à l'étape 7 ;
- l'auteur arbitre (voir la question en fin de document).

## Étape 0 — Audit (fait)

`AUDIT_INITIAL.md`, `MATRICE_FONCTIONNALITES.md`, `ARCHITECTURE_CIBLE.md`, ce plan,
`DEPENDANCES_ET_LICENCES.md`.

## Étape 1 — Stabilisation et perfectionnement de la V3 (chantier 1)

1. **Fiabilité** : A5 (fabrication Windows, une ligne) ; A25 (CI stricte) ; A23 et A24 analysés et
   corrigés (code ou test périmé, sans affaiblir le test) ; A19 (fermetures répétées, fermeture
   pendant une analyse) ; A6.
2. **Gabarit des fenêtres secondaires** (`iphotorlib/ui/fenetre.py`) : en-tête, actions principales /
   secondaires, panneaux, tableaux ; position et taille mémorisées. Appliqué à Statistiques,
   Doublons, Recherche avancée, Comparaison, EXIF, puis Carte et Albums virtuels.
3. **Ergonomie** : statistiques (hiérarchie, filtres visibles, données manquantes), doublons (groupes
   comparés côte à côte, navigation, rappel « aucune suppression »), recherche avancée (présentation
   des critères), chronologie (périodes, accès direct).
4. **HiDPI de la carte** : tuiles du zoom z+1 recomposées (nettes) ou agrandies selon l'échelle ;
   marqueurs, traits et étiquettes à l'échelle ; gestion du cache des tuiles dans Réglages (taille,
   vidage manuel, aucun effacement automatique).
5. **Performances** : outil de mesure de l'ouverture, de la grille (A22), de la mémoire ; mesures
   avant / après sur 10 000, 50 000, 100 000 photos ; optimisations ciblées.
6. Captures avant (3.0.0) et après, tailles et thèmes.

Livrables : `ETAPE_1_STABILISATION.md`, `PERFORMANCES.md`, `VALIDATION_GUI.md`.

## Étape 2 — Collections intelligentes et explorateur EXIF (A, B)

1. `search.py` : groupes de conditions (format rétrocompatible), champs pays / région / ville,
   format, zone GPS, album / dossier d'origine ; `metadata.py` schéma v3 (flash, programme
   d'exposition, fabricant d'objectif) avec relecture progressive ; `photo_place`.
2. Constructeur de règles : groupes ET / OU lisibles, opérateurs selon le type, compte de résultats
   en direct ; duplication ; migration sans perte.
3. `exifexplorer.py` + fenêtre : appareils, objectifs, focales, ouvertures, ISO, vitesses, flash ;
   évolutions par année ; comparaisons ; couverture des champs ; clic → photos.
4. Jeu de démonstration enrichi (appareils, objectifs, pays, EXIF incomplets) dans
   `tests/fixtures.py`.

Livrable : `ETAPE_2_COLLECTIONS_EXIF.md`, tests, captures réelles.

## Étape 3 — Carnet de voyages et documents (C)

1. `voyage.py` (calcul extrait de `GeoWindow._build_route`, que la carte réutilise ensuite) ;
   `projets.sqlite3`.
2. Création depuis période, sélection, collection, pays, itinéraire de la carte ; photos sans GPS
   gardées dans leur journée.
3. Éditeur du carnet et aperçu.
4. `documents/` : HTML, ODT, DOCX (bibliothèque standard), PDF (décision de dépendance) ; carte figée
   depuis les tuiles en cache.
5. Deux voyages de démonstration ; contrôles des documents (ODT et DOCX ouverts et reconvertis par
   LibreOffice en mode sans affichage, HTML sans ressource distante, PDF lisible).

Livrable : `ETAPE_3_CARNET_VOYAGE.md`, exemples réels.

## Étape 4 — Catalogues (D)

Six modèles sur le moteur de l'étape 3 ; sources (collection, album, itinéraire, voyage, période,
jour, pays, sélection) ; champs au choix ; aperçu fidèle ; réordonner, exclure, légendes propres.
Livrable : `ETAPE_4_CATALOGUES.md`, exemples.

## Étape 5 — Recherche visuelle (E)

Après accord sur les dépendances : niveau 1 sans dépendance, niveau 2 ONNX facultatif ; index
reprenable ; page dédiée ; jeu d'images à similarités connues ; mesures CPU et mémoire ; vérification
de l'absence de trafic réseau pendant l'indexation et la recherche.
Livrable : `ETAPE_5_RECHERCHE_VISUELLE.md`.

## Étape 6 — Licence et documentation

`LICENSE` MIT (titulaire confirmé), badge, section Licence, paquet Debian (`copyright`), guide des
fonctionnalités, installation Debian et Windows, captures.

## Étape 7 — Audit final

Suites complètes Linux et Windows ; `RAPPORT_FINAL.md`, `MATRICE_FINALE.md`, `TESTS_FINAL.md`,
`ANOMALIES_RESTANTES.md`, `CAPTURES_AVANT_APRES.md`.

## Ordre et volume

Les étapes 2 à 5 sont chacune comparables à la V3 entière. Ordre recommandé : 1 → 2 → 3 → 4 → 6 → 5
→ 7, la recherche visuelle venant en dernier car elle seule dépend d'un choix de dépendance et
d'un modèle à télécharger ; la licence peut être faite à tout moment dès que le titulaire est
confirmé.

## Décisions demandées à l'auteur

1. **Titulaire des droits** à inscrire dans `LICENSE` (le dépôt ne l'établit pas).
2. **PDF** : dépendance facultative `python3-reportlab` (BSD), ou conversion par LibreOffice si
   installé, ou écrivain PDF maison sans dépendance (voir `DEPENDANCES_ET_LICENCES.md`).
3. **Recherche visuelle** : accord sur `onnxruntime` + `numpy` facultatifs et un modèle DINOv2
   téléchargé à la demande.
4. **Tests pendant le développement** : tests sans interface à chaque étape, ou tout à la fin.
5. Version visée : **4.0.0** à la fin, avec paquets d'essai `3.0.0+v4etapeN` entre-temps.

### Réponses de l'auteur (24/12/2026)

| Question | Décision |
|---|---|
| Titulaire des droits | ligne exacte : `Copyright (c) 2026 contact@swinux.ch` (confirmée, sans nom ajouté) |
| PDF | **conversion par LibreOffice** quand il est installé (option b) ; sinon le bouton PDF explique ce qui manque |
| Recherche visuelle | accord : `onnxruntime` + `numpy` facultatifs, modèle DINOv2 téléchargé à la demande |
| Tests | tests sans interface à chaque étape ; suites d'interface à la fin |
| Version | 4.0.0 à la fin ; paquets d'essai `3.0.0+v4etapeN` entre-temps |

