# Audit du design — iphotor 2.17.0 (avant la V3)

Relevé dans le code le 24 décembre 2026 (numéros de ligne de `iphotor.py` à la 2.17.0).

## 1. Organisation actuelle de l'écran principal

```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ Barre supérieure (Panel.TFrame)                                                      │
│  logo 28 px · « iphotor » │ [Accueil] │ [Bibliothèque│Dossier│Collections] │ Ouvrir ▾ │
│                                   … champ de recherche · portée ▾ · [Rechercher] · ☾ │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ Barre d'outils (Toolbar.TFrame, icône au-dessus du libellé, masquable)              │
│  Recherche · Chronologie · Carte · Statistiques · Audit ▾ · Diaporama · Exporter ·    │
│  Panier · Album virtuel · Infos Apple                                                │
├───────────────────────┬──────────────────────────────────────────────────────────────┤
│ Panneau gauche        │ En-tête de vue (Header.TFrame) : titre, sous-titre, tri,     │
│  « PHOTOTHÈQUE »      │   Précédent / Page n / Suivant                               │
│  Treeview             │ Légende des pastilles (canevas, masquable)                   │
│  (3 arbres : tree,    │ Grille (tk.Canvas) : cartes arrondies, vignettes, légendes,  │
│   ftree, ctree)       │   pastilles, commandes au survol, pastille de défilement     │
│  Bandeau rouge des    │                                                              │
│  fichiers introuvables│                                                              │
├───────────────────────┴──────────────────────────────────────────────────────────────┤
│ Barre d'état (Footer.TFrame) : message · sélection · 🖼 taille (curseur) · 🔒 Lecture seule │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

- Le corps est un `tk.PanedWindow` horizontal (séparateur de 5 px) ; panneau gauche : largeur
  initiale `px(320)`, minimum `px(220)`.
- La page d'accueil (`HomePage`) remplace `body_pane` et masque la barre d'outils.
- La barre supérieure range à droite (thème, recherche) avant la gauche, qui est prioritaire à
  l'affichage ; les boutons de mode ont deux libellés (`_labels`), long et court.

## 2. Composants graphiques existants

| Composant | Mise en œuvre | Réutilisable |
|---|---|---|
| Palettes | `PALETTES["light"]`, `PALETTES["dark"]` (≈ 45 rôles), `COLORS` modifié en place | oui : base du design system V3 |
| Typographie | `setup_fonts` : une famille (`pick_font_family` dans `FONT_FAMILIES`), tailles 8 à 16 pt | oui |
| Espacements | `SPACE_XS…SPACE_XL` = 4, 8, 12, 16, 24 px (non mis à l'échelle par `px()` partout) | oui, à compléter |
| Mise à l'échelle | `UI_SCALE` (= `Xft.dpi / 96`), `px()`, `fit_window`, `grow_to_content`, `widen_window` | oui |
| Éléments arrondis ttk | `Theme._element_images` / `_create_elements` : boutons, champs, cases, barres de défilement dessinés par Pillow (`rounded_image`), repeints par `PhotoImage.paste` | oui |
| Icônes | `_Pen` + `draw_icon` (grille 24, suréchantillonnage) ; `Icons.get(nom, taille, rôle)` | oui |
| Styles ttk | une quarantaine : `Panel.TFrame` (74 emplois), `Muted.TLabel` (31), `Panel.TLabel` (21), `Title.TLabel`, `Small.TLabel`, `Ghost.TButton`, `Section.TLabel`, `Footer.TFrame`, `Accent.TButton`, `Icon.TButton`, `Segment.Toolbutton`, `Sidebar.Treeview`, `Item.Treeview`, `Search.*`, `Chip.TLabel`… | oui |
| Grille | `tk.Canvas`, cartes et fonds partagés par état (`_custom`), coins arrondis appliqués aux miniatures | oui, cœur de la refonte |
| Info-bulles | `Tooltip` (Toplevel sans décor) ; bulle de vignette `_show_tile_tip` | oui |
| Dialogues | `_Dialog` (base), `TaskDialog` (progression), `InfoDialog`, `TextDialog` ; 122 appels à `messagebox` | partiellement : les `messagebox` gardent l'aspect du système |
| Fenêtres | 19 `tk.Toplevel` : visionneuse, carte, statistiques, doublons, comparaison, nuages, diaporama, recherche avancée, export, copie, tags, notes, EXIF… | à harmoniser |
| Menus | 20 `tk.Menu` (barre de menus, *Ouvrir ▾*, *Audit ▾*, menus du clic droit) | couleurs Tk seulement |

Inventaire des widgets : ttk : 108 `Label`, 102 `Frame`, 67 `Button`, 19 `Separator`,
16 `Checkbutton`, 15 `Scrollbar`, 15 `Combobox`, 13 `Radiobutton`, 9 `Treeview`, 8 `Entry`,
3 `Progressbar`, 2 `Scale`, 2 `Menubutton`, 1 `Spinbox`, 1 `Notebook`. Tk : 20 `Menu`,
19 `Toplevel`, 13 `Canvas`, 10 `Label`, 6 `Frame`, 3 `PanedWindow`, 1 `Text`, 1 `Listbox`.

## 3. Couleurs

| Rôle | Clair | Sombre actuel | Sombre proposé (V3) |
|---|---|---|---|
| Fond (`bg`) | `#F5F6F8` | `#171A21` | `#151922` |
| Panneaux (`panel`) | `#FFFFFF` | `#202530` | `#222B38` |
| Cartes (`card`) | `#FFFFFF` | `#272E3A` | `#1B222D` (fond secondaire) |
| Surfaces interactives (`button`) | `#FFFFFF` | `#2A313D` | `#2B3645` |
| Bordures (`card_border`, `button_border`) | `#E3E6EB` / `#D5DAE1` | `#2E3644` / `#384150` | `#394657` |
| Texte | `#202631` | `#EDF1F7` | `#F1F4F8` |
| Texte secondaire (`muted`) | `#646F7F` | `#A0AABA` | `#A5B1C0` |
| Accent | `#3978D5` | `#6AA6FF` (fond des boutons : `#3370CF`) | `#4B9BE8` (voir § 6, contraste) |
| Alerte (`video`) | `#D97F16` | `#F2A145` | `#E5A34B` |
| Erreur (`missing`) | `#CF3F3B` | `#F06A64` | `#E16B70` |
| Visionneuse (`viewer_bg`) | `#1D2026` | `#111318` | à aligner sur `#151922` ou plus sombre |

Il n'y a pas d'accent secondaire : la palette V3 en ajoute un (`#42BFA0`, vert d'eau).

**Couleurs écrites en dur hors palette : 77.** Elles se trouvent surtout :
- dans la carte (`GeoWindow`) : `YEAR_STOPS` (5 couleurs d'années), `GROUP_FILL` `#4A5A8C`,
  `SINGLE_FILL` `#2C3A55`, contours `#FFFFFF`, segments hors cadre `#666666`, attribution `#333333`
  sur `#FFFFFF`, repères `#222222`, `#111111` ;
- dans la comparaison (`CompareWindow`) : textes et rideau `#FFFFFF` ;
- dans la visionneuse : libellés et notes `#FFFFFF`, icône d'erreur `#6E7887` ;
- dans les icônes (`#FFFFFF` des coches et pastilles) et le dégradé du logo (`#7FB2FF`, `#1E3F7A`) ;
- dans le bandeau des introuvables : pastille `fg="#FFFFFF"`.
Le blanc sur une image ou une pastille colorée est légitime ; le reste devra passer par des rôles du
design system (rôles « carte » et « superposition »).

## 4. Polices et tailles

| Clé (`self.fonts`) | Taille | Graisse | Emploi |
|---|---|---|---|
| `base` (TkDefaultFont) | 10 pt | normale | texte courant, menus |
| `small`, `small_bold` | 9 pt | normale, grasse | légendes de vignettes, barre d'état |
| `bold` | 10 pt | grasse | titres de cartes |
| `caption`, `badge` | 8 pt | grasse | pastilles, intitulés de section |
| `big` | 12 pt | normale | |
| `title`, `brand` | 13 pt | grasse | titre de vue, nom de l'application |
| `h1` | 16 pt | grasse | titres de l'accueil |

Constats :
- **8 pt** pour les pastilles et les intitulés de section est en dessous du seuil de confort, même
  agrandi par `Xft.dpi` ; le cahier des charges demande d'éviter les textes trop petits.
- Une seule famille, sans police à chiffres tabulaires pour les compteurs ; Inter est absente du poste.
- La hiérarchie est courte (10 → 13 → 16) : peu de différence entre titre de vue et sous-titre.

## 5. Espacements et proportions

- Échelle de 4 / 8 / 12 / 16 / 24 px, mais elle n'est pas appliquée partout par `px()` : les
  `padding=(SPACE_L, …)` restent en pixels bruts alors que les tailles de fenêtres et de colonnes sont
  mises à l'échelle. Sur l'écran de l'auteur (`UI_SCALE` = 2), les marges paraissent donc deux fois
  plus serrées que prévu.
- Grille : carte = vignette + 24 px de large, + 12 px + hauteur de légende en hauteur ; l'écart entre
  cartes est fixe.
- Les fenêtres secondaires sont dimensionnées par `fit_window` (94 % × 90 % de l'écran au plus).

## 6. Thèmes clair et sombre

- Changement de thème : `COLORS` est modifié en place, les éléments ttk et les icônes sont repeints
  (`Theme.apply`, `Icons.refresh`), les widgets Tk sont recolorés par `_apply_tk_colors` (marqueur
  `_panel` pour ceux qui gardent la couleur du panneau).
- **Contraste de la palette V3** (calcul WCAG fait pendant l'audit) :

  | Paire | Rapport | Seuil | Verdict |
  |---|---|---|---|
  | Texte `#F1F4F8` sur fond `#151922` | 15,9 | 4,5 | ✅ |
  | Texte secondaire `#A5B1C0` sur surface `#2B3645` | 5,6 | 4,5 | ✅ |
  | Accent `#4B9BE8` (texte) sur panneau `#222B38` | 4,9 | 4,5 | ✅ |
  | **Blanc sur accent `#4B9BE8`** (bouton principal) | **2,9** | 4,5 | ❌ |
  | Blanc sur `#2F78C8` (accent assombri) | 4,5 | 4,5 | ✅ |
  | Fond `#151922` sur accent `#4B9BE8` (texte sombre) | 6,0 | 4,5 | ✅ |
  | **Erreur `#E16B70` sur surface `#2B3645`** | **3,8** | 4,5 | ❌ (✅ sur fond et fond secondaire) |
  | Bordure `#394657` sur panneau `#222B38` | 1,5 | 3 (contour d'un champ) | ❌ pour les champs ; ✅ comme simple séparateur |

  Conséquences : l'accent `#4B9BE8` sert au texte, aux contours de sélection et aux indicateurs ;
  les boutons principaux prennent un **remplissage d'accent assombri** (`#2F78C8`) avec texte blanc ;
  l'erreur sur une surface interactive passe à `#F08A8F` (5,1) ; les champs reçoivent une bordure
  propre `#6A7B93` (3,3 sur le panneau). Détails dans `DESIGN_SYSTEM.md`.

## 7. Problèmes d'homogénéité relevés

1. **Visionneuse** : fenêtre (`Toplevel`) au fond `COLORS["panel"]`, seul le canevas est sombre ; les
   neuf actions sont des boutons à libellé sous la photo ; les EXIF s'ouvrent dans une autre fenêtre.
   Peu immersive.
2. **Accueil** : page de présentation (textes de `accueil.py`, captures figées de 2.5), pas un tableau
   de bord : aucun chiffre, aucune photo réelle de l'utilisateur.
3. **Barre supérieure chargée** : marque, Accueil, trois modes, Ouvrir ▾, recherche, portée,
   bouton *Rechercher*, thème ; pas d'indicateur de la source ouverte, pas d'accès aux réglages.
4. **Panneau gauche** : un seul intitulé (« PHOTOTHÈQUE ») et des rubriques de même poids ;
   carte, statistiques, doublons ne sont accessibles que par la barre d'outils.
5. **Menus Tk** (barre de menus, menus contextuels) : couleurs du système, ni arrondis ni icônes
   homogènes ; impossible à styler par ttk.
6. **`messagebox`** (122 appels) : aspect du système, non thémé.
7. **Carte et comparaison** : couleurs en dur, panneaux de commandes denses (deux barres de filtres
   et d'itinéraire), petite surface de carte en fenêtre réduite.
8. **Pastilles et intitulés en 8 pt** ; icônes de la barre d'outils non mises à l'échelle HiDPI.
9. **Marges non mises à l'échelle** (§ 5).

## 8. Contraintes Tkinter

| Contrainte | Conséquence pour la V3 |
|---|---|
| ttk ne gère ni ombres, ni transparence, ni dégradés | tout effet passe par des images Pillow (déjà le cas : `rounded_image`) |
| `tk.Menu` n'est pas stylable par ttk | menus : seulement couleurs de fond, de texte et de survol (`activebackground`) ; ou menus « maison » en `Toplevel` (risque : 2.15.1 a montré la fragilité des menus déroulants) |
| `messagebox` est natif sous X11 (Tk) | remplacer par des dialogues `_Dialog` thémés, un à un, sans changer les textes ni les réponses |
| Canvas : pas d'anticrénelage des formes | dessiner les formes arrondies dans des images Pillow (déjà le cas pour les cartes) |
| `padding` d'un style ignoré par `ttk.Frame` | le passer au widget (règle déjà connue, CONTEXT § 6) |
| Polices : pas d'embarquement possible par Tk sans installation | Inter seulement si installée ; repli système |
| Coût du dessin : 100 cartes ≈ 35 ms | toute décoration de la grille doit rester une image partagée par état |

## 9. Composants à refondre et conflits possibles

| Composant | Refonte | Conflit avec une fonction existante |
|---|---|---|
| Palette sombre | nouvelles valeurs, rôles ajoutés | aucun, si les noms de rôles sont conservés |
| Barre supérieure | indicateur de source, accès réglages, recherche compacte | les tests cherchent `btn_open`, `mode_buttons`, `search_entry`, `btn_theme` : garder ces attributs |
| Panneau gauche groupé (EXPLORER, ORGANISATION…) | intitulés de groupe, rubrique active marquée | les iid (`all`, `sec:albums`, `d:N`, `hist`, `fhist`…) sont utilisés par les tests et la vidéo : **ne pas les renommer** ; l'accordéon referme les voisines « du même niveau » : des groupes ajoutés comme nouveaux niveaux changeraient ce comportement |
| Barre d'outils contextuelle | commandes selon la vue | `_toolbar_spec` / `_layout_toolbar` / `_update_toolbar` : garder le mécanisme à trois dispositions |
| Grille | en-têtes de période, survol, sélection plus visibles | défilement continu et pagination (`page_label`, Ctrl+G) ; cache des cartes par état ; zones `_hot` |
| Accueil | tableau de bord à données réelles | `test_accueil.py` vérifie les actions et l'absence de débordement ; ne lire que des données déjà en mémoire ou des index existants |
| Visionneuse | plein cadre sombre, panneau EXIF escamotable | raccourcis (Espace, R, F11, F, T, N, I, M, 0, 1), `detached` (visionneuse de la carte), `on_close`, `quick` |
| Dialogues | `_Dialog` partout | 122 `messagebox` : textes et valeurs de retour inchangés |
| Carte | surface agrandie, panneaux repliables | itinéraire, lecture, survol croisé, groupes : rien ne doit disparaître |
