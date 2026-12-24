# Matrice des fonctionnalités — V3 « Photo Library Studio »

Pour chaque fonction de l'audit (`AUDIT_FONCTIONNEL.md`, iphotor 2.17.0) : son état avant, ce que la
V3 en a fait, et comment c'est vérifié à la fin de l'étape 7 (24/12/2026).

**Légende de la vérification :**
- **Auto** : vérifié par un test automatique qui a réussi.
- **Auto (partiel)** : la suite d'interface a été lancée sur le code des étapes 1 à 6, puis arrêtée à
  la demande de l'auteur, après `regression_gui`, `test_gui_v2` et `test_gui_21`. Leurs résultats
  sont identiques à ceux de la 2.17.0 (45/49, 38/39, 37/41) ; les échecs sont tous des tests
  périmés, réparés ensuite, mais pas relancés.
- **Auteur** : vérifié par l'auteur sur les paquets d'essai, ou à vérifier par lui avec le paquet
  final (il fait lui-même les tests d'interface).
- **Code** : relu, non exécuté.

Catégories de l'audit : 1 = vérifiée, 2 = non vérifiée, 3 = partielle, 5 = absente.

## 1. Sources et ouverture

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Bibliothèques iPhoto, Photos 1 à 4, Photos 5 à 10 | 1 | inchangé (lecture) ; indicateur de source dans la barre supérieure | Auto (unitaires, Photos 5 à 10 : OK) ; Auto (partiel) |
| Plusieurs bibliothèques, récentes, détectées | 1 | aussi dans *Sources récentes* de l'accueil (état de chacune) | Auto (partiel) ; accueil : Auteur |
| Mode dossier, sous-dossiers, récents, favoris | 1 | inchangé ; dossiers récents sur l'accueil | Auto (partiel) |
| Surveillance du dossier (30 s) | 2 | aussi dans la fenêtre Réglages | Auteur |
| Reconnexion d'un disque | 2 | pastille orange « débranchée » en haut et en bas, message de l'accueil | Code ; Auteur |
| Menu *Ouvrir ▾* | 1 | inchangé | Auto (partiel) |

## 2. Navigation et organisation

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Panneau gauche en accordéon | 1 | rangé sous des intitulés de groupe (EXPLORER, ORGANISATION…), mêmes identifiants ; lanceurs Statistiques, Doublons, Comparaison, Carte, Itinéraire, Collections | Auto (partiel) ; Auteur (étape 3 jugée bonne) |
| Réduction du panneau gauche | 3 | **ajoutée** : colonne d'icônes (bouton, F9, Réglages) | Auteur |
| Albums, dossiers d'albums, événements, dossiers du disque | 1–2 | inchangés ; *Événements* et *Tags* se déplient depuis l'accueil et la colonne d'icônes | test A4 réparé, non relancé ; Auteur |
| Chronologie, introuvables, favoris, tags, notes | 1 | inchangés | Auto (partiel) |
| Albums virtuels, intelligents, panier, historiques | 1–2 | panier dans la barre d'état ; Historiques dans les accès rapides de l'accueil | Auto (partiel) ; Auteur |

## 3. Grille

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Grille, défilement continu, pagination, taille 100–400 | 1–2 | vignettes sans cadre ; taille aussi dans Réglages | Auto (partiel ; la pagination, A12, réparée non relancée) |
| Groupement temporel | 5 | **ajouté** : en-têtes de mois ou d'année (réglable) | Auteur ; mesure de temps A22 non faite |
| Sélection multiple, pastilles, commandes au survol | 1 | pastilles à l'échelle HiDPI (22 px logiques) ; légende sans chevauchement | Auto (partiel) ; Auteur (retour HiDPI corrigé) |
| Légende des pastilles, bulle au survol | 2 | légende recalculée sur la taille réelle des pastilles | Auteur |
| Vignettes en arrière-plan, hors ligne | 1–2 | hors ligne aussi dans Réglages | Auto (partiel) |

## 4. Visionneuse

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Navigation, zoom, plein écran, aperçu rapide, vidéo | 1–2 | fenêtre sombre dans les deux thèmes ; barre supérieure qui s'efface après 2 s ; zoom affiché en bas à droite | Auto (partiel : `regression_gui`, `test_gui_21` ouvrent la visionneuse) ; Auteur |
| Actions Favori, Tags, Note, Carte, Copier, Chemin, Copier vers, Ouvrir | 1 | icônes avec info-bulles ; mêmes raccourcis | Auto (partiel) ; Auteur |
| Panneau EXIF escamotable | 5 | **ajouté** (touche I) ; la fenêtre EXIF complète reste accessible | Auteur |
| Diaporama depuis la visionneuse | 3 | **ajouté** (bouton) | Auteur |
| Rotation (R) | 2 | aussi en bouton | Auteur |
| Photo introuvable, emplacement, albums | 2 | conservés sous la photo ; dernier emplacement dans le panneau | Code ; Auteur |

## 5. Recherche et analyse

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Recherche simple, portée | 1 | portée dans un menu du champ (« Partout ▾ ») | Auto (partiel) |
| Recherche avancée, analyse des métadonnées, doublons, comparaison | 1 | inchangés (disposition non retravaillée) ; boîtes de message thémées | Auto (partiel) |
| Statistiques | 2 | inchangées ; tests réparés (A1 : OK ; A13 : non relancé) | Auto (`test_lib.test_stats` : OK) ; Auteur |
| Nuages, propriétés, diagnostic | 1–2 | Diagnostic aussi dans Réglages | Auto (partiel) |

## 6. Carte

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Carte, groupes, fond OpenStreetMap, fond atténué | 1–2 | en-tête sans libellé coupé (A16) ; barre horizontale thémée (A15) ; fond réglable aussi dans Réglages | Auteur |
| Photos proches, lieux GeoNames, itinéraire, lecture | 1–2 | inchangés ; le lieu GeoNames apparaît aussi dans le panneau de la visionneuse | Auteur |
| Purge des vieilles tuiles | 3 | **laissée** volontairement (A8 : préserver l'affichage hors ligne) | — |
| Tuiles HiDPI | — | non faites (256 px à toutes les échelles) | — |

## 7. Partage, export, copie

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Copier l'image, le chemin, vers un dossier ; copie renommée et convertie | 1 | inchangés ; boîtes de message thémées | Auto (partiel : « Copie terminée » validée par le banc d'essai) |
| Export CSV / JSON, galerie HTML | 1 | inchangés | Auto (partiel) |
| Diaporama | 1 | réglages (durée, boucle, informations, ordre) aussi dans Réglages ; lancé depuis la visionneuse | Auto (partiel) ; Auteur |

## 8. Interface générale

| Fonction | Avant | V3 | Vérification |
|---|---|---|---|
| Thèmes clair et sombre | 1 | palette sombre « Studio » ; sombre par défaut au premier lancement seulement | Auto (`test_design` 8/8 ; contrôle « Thème sombre » de `regression_gui`) |
| Barre d'outils adaptative | 1 | 4 groupes, contextuelle, bouton Plus | Auto (partiel) ; tests A3 et A14 réparés, non relancés |
| Accueil | 1 | **tableau de bord** en tête (photo du jour, chiffres, accès rapides, récentes, sources) ; présentation conservée plus bas | `test_accueil` : 5 vérifications ajoutées, non lancées ; Auteur (étape 4 jugée bonne) |
| Indicateur de la source active | 3 | **ajouté** (barre supérieure et barre d'état) | Auteur |
| Fenêtre de préférences | 5 | **ajoutée** : Réglages (⚙, *Édition*, Ctrl+,) | Code ; Auteur |
| Boîtes de message | (système) | **thémées**, même interface | Auto (partiel : validées par les bancs d'essai) |
| HiDPI | 1–2 | marges, icônes, pastilles, boutons de la visionneuse à l'échelle | Auteur (écran 3072 × 1920) |
| Raccourcis clavier | 1 | ajoutés : F9, Ctrl+, ; I dans la visionneuse = panneau | Auto (partiel) ; aide mise à jour |

## 9. Garanties

| Garantie | V3 | Vérification |
|---|---|---|
| Lecture seule des sources (`assert_outside`) | aucune écriture ajoutée : le tableau de bord lit l'index, le cache des vignettes et les réglages ; le panneau EXIF lit le fichier en lecture seule | Auto (partiel : `regression_gui` « LECTURE SEULE : bibliothèque et dossier strictement inchangés » réussi ; les vérifications équivalentes de `test_gui_v2` et `test_gui_21` n'ont pas été atteintes, ces suites s'arrêtant sur A13 et A14, réparées depuis) ; Code |
| Aucune suppression de photo | aucune | Code |
| Aucune nouvelle connexion Internet | aucune (le lieu GeoNames n'est utilisé que si la liste est déjà installée) | Code |
