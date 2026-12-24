# Cahier des charges — iphotor V3 « Photo Library Studio »

Traduction du cahier des charges de l'auteur (24 décembre 2026) en travaux concrets, d'après
l'audit (`ETAT_INITIAL.md`, `AUDIT_FONCTIONNEL.md`, `AUDIT_DESIGN.md`). Statut : **à valider**.

## 1. Règles de travail retenues

| Règle | Application |
|---|---|
| Refonte graphique et ergonomique, pas réécriture | les classes et méthodes métier ne changent pas ; les nouvelles fonctions demandées (§ 3) s'ajoutent sans rien retirer |
| Tkinter / ttk / Pillow | pas de CustomTkinter, ttkbootstrap, Qt ni Electron ; aucune dépendance obligatoire nouvelle ; `fonts-inter` en *Recommends* seulement |
| Lecture seule | aucune écriture nouvelle hors du cache, de la configuration et des données d'iphotor ; `assert_outside` conservés |
| Pas de commit, de push, de paquet ni de release sans accord explicite | les modifications restent dans l'arbre de travail ; l'auteur décide de chaque commit |
| Tests | lancés à l'étape 7 (consolidation), à la demande de l'auteur, comme convenu ; aucun test affaibli |
| Une étape à la fois | chaque étape se termine par un bilan et l'accord de l'auteur avant la suivante |

## 2. Étapes

### Étape 1 — Audit ✅ (ce document et les trois rapports d'audit)

### Étape 2 — Design system

1. Captures **avant** de l'état 2.17.0 (pilote `video/capture/parcours.py`, écran virtuel Xephyr,
   photothèque de démonstration) : écran principal clair et sombre, accueil, visionneuse, carte,
   statistiques, doublons, recherche avancée, un dialogue.
2. Module `iphotorlib/design.py` : jetons de `DESIGN_SYSTEM.md` (palettes, typographie, espacements,
   rayons), sans Tkinter.
3. `PALETTES` alimenté par ce module ; thème sombre « Studio » ; nouveaux rôles (`accent2`,
   `surface`, `overlay`, `error_on_surface`…).
4. `setup_fonts` : nouvelle échelle (plus de 8 pt), Inter si présente.
5. `Theme` : styles et éléments arrondis repris avec les nouveaux états (§ 6 du design system) ;
   marges passées par `px()`.
6. Couleurs en dur (77) remplacées par des jetons, sauf blanc des icônes.
7. Menus Tk et info-bulles aux couleurs du thème.

Fini quand : les deux thèmes s'affichent sans couleur incohérente, aucune fonction n'a changé.

### Étape 3 — Écran principal (priorité visuelle)

| Zone | Travaux | À préserver |
|---|---|---|
| Barre supérieure | marque ; segment des sources ; **indicateur de source active** (nom, branchée / débranchée, couleur `accent2` / `warning`) ; recherche compacte (portée dans un menu du champ) ; bouton **⚙ Réglages** ; thème | `btn_open` (Ouvrir ▾), `mode_buttons`, `search_entry`, `btn_theme`, adaptation à la largeur |
| Navigation latérale | **intitulés de groupe** EXPLORER, ORGANISATION, EMPLACEMENTS, COLLECTIONS, ANALYSE, CARTOGRAPHIE insérés comme lignes non sélectionnables **au même niveau** que les rubriques (pas d'imbrication : les iid, la hiérarchie et l'accordéon restent identiques) ; lignes « lanceurs » pour Statistiques, Doublons, Comparaison, Carte, Itinéraire (appellent les fonctions existantes) ; rubrique active marquée (fond `accent_soft`, barre d'accent) ; **bouton de repli** du panneau (icônes seules) | iid existants, compteurs, états ouverts / fermés, bandeau des introuvables et ses actions |
| Barre d'outils contextuelle | groupes Consultation / Organisation / Analyse / Partage ; commandes selon la vue (`_update_toolbar` étendu) ; le reste dans un menu ⋯ | trois dispositions de `_layout_toolbar`, raccourcis |
| Grille | **en-têtes de période** (mois / année) dans la grille quand la vue est triée par date ; gouttière régulière ; vignettes `r_m` sans cadre ; survol relevé ; sélection par contour d'accent + coche ; pastilles en 9 pt sur `overlay` | défilement continu et pagination, cache des cartes, chargement en arrière-plan, zones `_hot`, Ctrl+clic, Maj+clic, bulle, légende des pastilles, ≈ 35 ms par écran |
| Barre d'état | nombre de photos, sélection, position, panier, indexation, **disponibilité de la source**, lecture seule ; curseur de taille | messages existants (`_set_status`), clic sur *Lecture seule* |

### Étape 4 — Accueil

- En-tête « Votre photothèque, autrement. » / « Explorez, organisez et redécouvrez vos photographies. »
- Zone principale : **une photo réelle** de la source ouverte (vignette 400 px déjà en cache, choisie
  parmi les favoris puis les photos récentes) ; sans source : visuel d'accueil (logo), *Ouvrir une
  bibliothèque*, *Explorer un dossier*.
- Cartes chiffrées (photos, albums, événements, favoris) lues dans ce qui est déjà chargé
  (`AlbumManager`, compteurs du panneau, `Annotations`) : aucun nouveau calcul coûteux.
- Accès rapides vers les vraies fonctions (`home_action`) : Toutes les photos, Chronologie, Recherche
  avancée, Statistiques, Carte, Doublons, Albums, Historiques.
- Photos récentes : première page de *Toutes les photos* triée par date (index existant).
- Sources récentes : `Settings.recent`, `recent_folders`, avec `library_state` (disponibilité).
- Les textes de présentation actuels (`accueil.py` : pourquoi, familles, formats, confidentialité)
  restent accessibles plus bas ou dans *Aide*.
- `test_accueil.py` adapté aux nouvelles actions, sans réduire ses vérifications.

### Étape 5 — Visionneuse

- Fenêtre entièrement sombre (`viewer_bg`), photo plein cadre.
- Barre supérieure discrète (titre, position n / N, ✕), qui s'efface après 2 s d'inactivité et
  revient au mouvement.
- Flèches ‹ › sur les bords ; actions en barre d'icônes avec info-bulles (raccourcis rappelés),
  ajout de *Diaporama* et *Rotation*.
- **Panneau EXIF escamotable** à droite (touche I et bouton) : nom, date, appareil, objectif,
  focale, ouverture, vitesse, ISO, dimensions, format, GPS, lieu, emplacement sur le disque — seuls
  les champs réellement lus (`read_exif`, `_location_text`) ; la fenêtre *Informations EXIF*
  complète reste accessible depuis le panneau.
- Raccourcis inchangés ; visionneuse de la carte (`detached`, `on_close`) et aperçu rapide
  (`quick`) conservés ; la fermeture rend la grille dans son état.

### Étape 6 — Modules secondaires

Statistiques, carte (surface agrandie, barres de filtres et d'itinéraire repliables), doublons et
comparaison, recherche avancée (sections), chronologie, historiques, dialogues : jetons et composants
du design system. Les `messagebox` sont remplacés par un dialogue thémé à la même interface
(`askyesno`, `showinfo`, `showwarning`, `showerror` : mêmes textes, mêmes valeurs de retour).
Nouvelle fenêtre **Réglages** regroupant les réglages existants (thème, barre d'outils, légende,
défilement continu, vignettes hors ligne, surveillance du dossier, fond de carte) — les cases des
menus restent.

### Étape 7 — Consolidation

Suite de tests complète, anomalies connues A1 à A4 réparées (sans affaiblir un test), tests ajoutés
pour le design system et les nouvelles fonctions, captures **après**, rapports
`RAPPORT_IMPLEMENTATION.md`, `RAPPORT_TESTS.md`, `CAPTURES_AVANT_APRES.md`, `ANOMALIES_RESTANTES.md`,
`MATRICE_FONCTIONNALITES.md`, README, CONTEXT, CHANGELOG.

## 3. Nouvelles fonctions (catégorie 5 de l'audit)

| Fonction | Étape | Données utilisées |
|---|---|---|
| Indicateur de source active | 3 | `self.library`, `is_available()` |
| Groupes et lanceurs du panneau | 3 | rubriques existantes |
| Repli du panneau gauche | 3 | — |
| En-têtes de période dans la grille | 3 | dates déjà lues par la page |
| Accueil en tableau de bord | 4 | données déjà chargées, cache des vignettes |
| Panneau EXIF de la visionneuse | 5 | `read_exif` (déjà en arrière-plan) |
| Fenêtre Réglages | 6 | `Settings` |
| Dialogues thémés | 6 | — |

## 4. Critères d'acceptation

Ceux de la partie 13 du cahier de l'auteur, plus :
- aucune ligne de `tests/` retirée ni assouplie ;
- dessin d'un écran de grille ≤ 50 ms (mesure avant / après avec `perf_gui.py`) ;
- empreintes SHA-256 des sources identiques avant / après chaque parcours de test ;
- captures à 1920 × 1080, 1366 × 768 et sur l'écran HiDPI de l'auteur (3072 × 1920, `UI_SCALE` 2).

## 5. Risques

| Risque | Parade |
|---|---|
| Régression silencieuse dans des fonctions jamais vérifiées (catégorie 2) | captures avant ; relancer la suite sur la 2.17.0 avant l'étape 3 (si l'auteur l'accepte) |
| Accordéon perturbé par les groupes | groupes en lignes sœurs non sélectionnables, sans enfants ; `_on_tree_click` les ignore |
| Grille plus lente (en-têtes, survol) | images partagées par état, mesure à chaque étape |
| Menus déroulants qui ne se ferment plus (vu en 2.15.0) | garder `tk_popup` sans `grab_release` |
| `iphotor.py` (16 400 lignes) difficile à relire | changements par étape, une zone à la fois ; jetons dans un module à part |
| Tests d'interface qui cherchent des textes ou des attributs | conserver attributs et iid ; adapter les textes de test seulement quand un libellé change volontairement, en le disant |

## 6. Décisions attendues de l'auteur

1. **Thème par défaut** : le sombre « Studio » devient le thème par défaut **au premier lancement
   seulement** (un réglage déjà enregistré est respecté) ? Proposition : oui.
2. **Groupes du panneau** en intitulés au même niveau (proposé, sans risque pour l'accordéon) plutôt
   qu'en vraies rubriques repliables.
3. **Captures avant** et relance de la suite de tests sur la 2.17.0 au début de l'étape 2 :
   elles ouvrent des fenêtres Xephyr sur l'écran pendant quelques minutes.
4. **Commits** : un commit par étape validée, sur `main` (ou une branche `v3`) — à chaque fois sur
   accord explicite.
