# Rapport d'implémentation — iphotor V3 « Photo Library Studio »

Un chapitre par étape. Rien n'est commité sans l'accord de l'auteur.

## Étape 1 — Audit (24/12/2026)

Rapports : `ETAT_INITIAL.md`, `AUDIT_FONCTIONNEL.md`, `AUDIT_DESIGN.md`, `DESIGN_SYSTEM.md`,
`CAHIER_DES_CHARGES_V3.md`. Aucun fichier du programme modifié.

## Étape 2 — Design system (24/12/2026)

Décisions de l'auteur appliquées : thème sombre par défaut au premier lancement, captures et tests de
référence avant toute modification, un commit par étape sur accord.

### 1. Références « avant »

- 42 captures réelles de la 2.17.0 (`captures/avant/`) : 7 écrans × 2 thèmes × 3 tailles annoncées,
  par le nouvel outil `reports/v3/outils/capturer_v3.py`. **Correction (étape 3)** : seules celles en
  1366 × 768 avaient la bonne taille ; les deux autres séries (1536 × 928 en réalité) ont été refaites
  (voir `CAPTURES_AVANT_APRES.md`).
- Suite de tests complète sur la 2.17.0 : `tests/suite-2.17.0-avant.log` (bilan dans
  `RAPPORT_TESTS.md`).

### 2. Fichiers ajoutés

| Fichier | Contenu |
|---|---|
| `iphotorlib/design.py` | **Photo Library Studio Design System** : palettes `STUDIO_DARK` et `STUDIO_LIGHT` (tous les rôles 2.x, plus les rôles V3 `bg2`, `surface`, `surface_hover`, `surface_pressed`, `border`, `accent2`, `warning`, `error`, `error_on_surface`, `overlay`, `on_overlay`, `on_error`, `map_*`, `slideshow_*`), `DEFAULT_THEME`, `YEAR_STOPS`, `FONT_FAMILIES`, `TYPE_SCALE`, `TK_NAMED_FONTS`, `SPACE`, `RADIUS`, `ICON`, `CONTROL_H`, `SIDEBAR`, `GRID`, calcul de contraste WCAG (`contrast`, `contrast_failures`), `missing_roles`. Sans Tkinter. |
| `tests/test_design.py` | 8 tests : rôles identiques dans les deux thèmes, couleurs hexadécimales, **règles de contraste** des deux thèmes, couleurs validées par l'auteur inchangées, aucun texte sous 9 pt, **chaque rôle `COLORS[...]` cité par `iphotor.py` existe**, thème par défaut valide. Ajoutés à `tests/run_tests.sh`. |
| `reports/v3/outils/capturer_v3.py` | captures réelles sur écran virtuel (Xwayland), photothèque de démonstration, carte hors ligne |

### 3. Modifications d'`iphotor.py`

| Zone | Changement |
|---|---|
| Import | `from iphotorlib import design as ds` |
| `PALETTES`, `THEMES`, `COLORS`, `FONT_FAMILIES` | lus dans `ds` (les 32 lignes de palettes écrites dans `iphotor.py` sont supprimées) |
| `SPACE_XS…SPACE_XL` | valeurs de `ds.SPACE`, **remises à l'échelle par `px()` dans `setup_fonts`** avant la construction de l'interface : les marges suivent enfin l'écran HiDPI |
| `setup_fonts` | polices nommées de Tk et échelle typographique lues dans `ds` ; plus aucun texte en 8 pt (pastilles et intitulés en 9 pt), titre de vue 15 pt, titres 18 pt ; nouvelles clés `display`, `h2`, `label` |
| `Settings` | thème par défaut `ds.DEFAULT_THEME` (« dark ») : seulement sans réglage enregistré ; un thème déjà choisi est conservé |
| `Theme.apply` | les marges internes (`padding`) des 20 styles concernés passent par `px()` |
| `Tooltip` | bulle sur `surface`, texte `text`, liseré `border` (au lieu du texte inversé) |
| Couleurs écrites en dur | **77 → 11** : il ne reste que le blanc et le noir dessinés dans les icônes et pastilles-images, et le dégradé du logo. Remplacées : visionneuse (2), comparaison (4), carte (31 : groupes, contours, légende, repères, attribution, années via `ds.YEAR_STOPS`), diaporama (7), fenêtre principale (13 : pastilles `overlay`, texte `on_overlay`, compteur des introuvables `on_error`). `pill_image` n'a plus de couleur en valeur par défaut. |
| `GeoWindow.GROUP_FILL`, `SINGLE_FILL` | supprimées, remplacées par `COLORS["map_group"]`, `COLORS["map_single"]` |
| `show_home` | **correction A11** : redessine l'accueil s'il a été marqué « à redessiner » pendant qu'il était caché |
| Compteur des introuvables | texte `on_error` (sombre sur le rouge du thème sombre : blanc = 3,2 de contraste) |

### 4. Autres fichiers

| Fichier | Changement |
|---|---|
| `packaging/build-deb.sh` | `fonts-inter` ajouté aux *Recommends* (police Inter si l'utilisateur l'accepte ; repli inchangé) |
| `tests/run_tests.sh` | lance `test_design.py` |
| `tests/regression_gui.py` | « thème sombre » compare le fond à `PALETTES["dark"]["bg"]` et vérifie qu'il vaut `#151922` (la valeur 2.x `#171A21` y était écrite) |

### 5. Contraste : valeurs ajustées par rapport à la palette validée

| Rôle | Valeur validée | Valeur retenue | Raison |
|---|---|---|---|
| Remplissage des boutons principaux | `#4B9BE8` | `#2F78C8` (survol `#2E6FB8`) | blanc sur `#4B9BE8` = 2,9 ; sur `#2F78C8` = 4,5 |
| Erreur sur une surface | `#E16B70` | `#F08A8F` (`error_on_surface`) | 3,8 → 5,1 ; `#E16B70` reste l'erreur sur fond |
| Contour des champs | `#394657` | `#6A7B93` (`field_border`) | 1,5 → 3,3 (seuil 3 d'un contour de commande) |
| Thème clair, boutons principaux | `#3978D5` | `#3672CF` | défaut ancien : blanc 4,4 → 4,7 |

`#4B9BE8` reste l'accent pour le texte, les contours de sélection et le focus.

### 6. Ce que l'étape 2 ne change pas encore

La disposition de l'écran principal, la grille, l'accueil, la visionneuse et les fenêtres
secondaires gardent leur organisation : ce sont les étapes 3 à 6. Le thème sombre change peu en
apparence (la palette 2.x était proche) ; le changement visible viendra de l'étape 3.

## Étape 3 — Écran principal (24/12/2026)

Toutes les fonctions existantes restent à leur place et sous leur nom : attributs, iid du panneau,
clés de la barre d'outils (`toolbar_buttons`), raccourcis et menus sont inchangés. Seuls changent la
disposition et l'apparence, plus quelques commandes ajoutées.

### 1. Barre supérieure

| Élément | Changement |
|---|---|
| **Indicateur de source** (nouveau) | à droite d'*Ouvrir ▾* : pastille verte (`accent2`) « *nom* · branchée » ou orange (`warning`) « · débranchée » ; « Collections · locales » ; info-bulle avec le chemin ; clic : détail de la lecture seule (`explain_read_only`). Mis à jour au changement de mode ou de source et par la veille du disque (`_watch_disk`). |
| Recherche | la portée n'est plus une liste à côté du champ mais un petit menu **dans** le champ (« Partout ▾ » / « Album ▾ ») ; même variable `scope_var`, mêmes valeurs, même recherche |
| **⚙ Réglages** (nouveau) | menu : thème, panneau réduit, barre d'outils, légende des pastilles, en-têtes de mois, défilement continu, surveillance du dossier, vignettes hors ligne, informations sur le cache, raccourcis, diagnostic (mêmes variables que le menu *Affichage* : les deux restent synchrones). La fenêtre *Réglages* complète est prévue à l'étape 6. |

### 2. Panneau latéral

| Élément | Changement |
|---|---|
| **Groupes** | intitulés EXPLORER, ORGANISATION, EMPLACEMENTS, COLLECTIONS, ANALYSE, CARTOGRAPHIE, insérés **au même niveau** que les rubriques (`grp:…`), sans enfants : la hiérarchie, les iid et l'accordéon sont inchangés. `_regroup_sidebar` range les rubriques de premier niveau sous leur groupe après chaque changement du panneau (chargement, recherche, favoris et tags, albums intelligents, recherches enregistrées, résultats de recherche avancée). Collections : HISTORIQUES et COLLECTIONS. |
| **Lanceurs** | lignes `run:…` qui appellent les fonctions existantes : *Albums virtuels et panier*, *Statistiques*, *Doublons*, *Comparaison*, *Carte*, *Itinéraire de la vue*. Ni les intitulés ni les lanceurs ne prennent la sélection : un clic sur un lanceur lance la fonction, et au clavier (↑ ↓) la sélection saute à la rubrique voisine. |
| Rubrique active | fond `accent_soft` et **barre d'accent** à gauche (élément ttk `Iph.Sidebar.mark`, style `Sidebar.Treeview.Row`) ; rubriques en graisse normale (les intitulés de groupe portent la hiérarchie) |
| **Repli** (nouveau) | bouton en haut du panneau, menu *Affichage › Panneau latéral réduit*, menu ⚙, touche **F9** : le panneau devient une colonne d'icônes (toutes les photos, chronologie, favoris, albums, dossiers, statistiques, doublons, carte, collections). Choix enregistré (`sidebar_collapsed`). |

### 3. Barre d'outils

- Quatre groupes : **Consultation** (Recherche avancée, Chronologie, Carte, Diaporama),
  **Organisation** (Album virtuel, Panier, Infos Apple), **Analyse** (Statistiques, Audit ▾),
  **Partage** (Exporter) ; *À propos* à droite.
- **Contextuelle** : les commandes sans objet dans le mode courant sont masquées (et restent inactives,
  comme avant) : *Infos Apple* hors bibliothèque, *Chronologie* et *Carte* en mode Collections.
- Nouveau bouton **Plus (⋯)** : nuages de mots, vue et itinéraire sur la carte, derniers doublons,
  analyse des métadonnées, import Apple, historiques, raccourcis.
- Les trois dispositions selon la largeur (icône + libellé, libellé court, icône seule) sont conservées.

### 4. Grille

- **En-têtes de période** : quand les photos affichées se suivent dans l'ordre chronologique (croissant
  ou décroissant), la grille est coupée en groupes « Février 2009 » ; chaque groupe commence une
  rangée. Si les mois sont trop épars (moins de 3 photos par groupe en moyenne), groupes par année.
  Rien ne change pour un ordre non chronologique (ordre d'un album, tri par nom), pour la chronologie
  et pour des photos sans date. Réglage `grid_sections` (*Affichage › En-têtes de mois dans la grille*).
  Géométrie : `_tile_origin`, `_index_at`, `_index_near_y`, `_content_height` tiennent compte des
  en-têtes ; défilement continu (groupes prolongés au chargement), pagination, zones cliquables des
  pastilles, bulle, Ctrl+clic, Maj+clic et position de défilement en dépendent sans autre changement.
- Vignettes **sans cadre** au repos ; contour au survol ; contour d'accent et coche à la sélection
  (inchangés).

### 5. Barre d'état

De gauche à droite : message, **disponibilité de la source** (pastille ; clic : détail), **nombre de
photos de la vue** (et page en pagination ; « Indexation en cours… » pendant l'indexation), **panier**
(clic : ouvre le panier), **sélection** (en clair), taille des vignettes, *Lecture seule*.

### 6. HiDPI (anomalie A7, en partie)

Les icônes (`Icons`) sont maintenant dessinées à `px(taille)` : sur un écran HiDPI, icônes de la barre
d'outils, du panneau, des menus et des boutons suivent l'échelle ; flèches du panneau aussi. Les quatre
appels qui passaient déjà `px()` ont été corrigés pour éviter un double agrandissement. Restent à
l'échelle 1 : pastilles dessinées sur les vignettes, tuiles de la carte (étape 6).

### 7. Autres

- Nouvelles icônes : `gear`, `more`, `sidebar`, `route`.
- `toolbar_basket` et le panier de la barre d'état passent par la nouvelle `open_basket`.
- Aide *Raccourcis clavier* : F9 ajoutée.
- Outil de captures : vérifie la taille réelle de l'écran virtuel (voir `CAPTURES_AVANT_APRES.md`) ;
  écrans 08 (Collections), 09 (sélection), 10 (panneau réduit) ajoutés.
