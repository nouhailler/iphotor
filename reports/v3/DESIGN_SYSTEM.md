# Photo Library Studio Design System

Système graphique unique de la V3 d'iphotor. Statut : **proposition**, à valider par l'auteur avant
l'étape 2 (aucun code n'est encore modifié).

## 1. Principes

1. **La photo d'abord** : l'interface est sombre et neutre pour que les images ressortent ; les
   couleurs vives sont réservées à l'état (sélection, alerte, erreur) et à l'accent.
2. **Un seul endroit pour chaque valeur** : couleurs, polices, tailles, espacements, rayons sont des
   jetons nommés. Aucune fenêtre ne définit sa propre couleur ni sa propre taille.
3. **Mise à l'échelle partout** : chaque dimension en pixels passe par `px()` (HiDPI).
4. **Sobriété** : pas d'effet décoratif gratuit ; une ombre légère seulement pour ce qui flotte
   (menus, bulles, panneau EXIF).
5. **Aucun changement de comportement** : le design system ne touche qu'à l'apparence.

## 2. Emplacement dans le code

| Élément | Emplacement proposé | Raison |
|---|---|---|
| Jetons (palettes, échelles typographiques, espacements, rayons) | nouveau module `iphotorlib/design.py`, sans Tkinter | testable seul, comme le reste d'`iphotorlib` ; relu par `iphotor.py` |
| `PALETTES`, `COLORS`, `SPACE_*` dans `iphotor.py` | conservés comme noms, alimentés par `design.py` | aucun appel existant à modifier |
| Styles ttk | classe `Theme` (existante), complétée | déjà centralisée et repeinte au changement de thème |
| Images d'éléments (boutons, champs, cartes, pastilles) | `rounded_image`, `Theme._element_images`, `MainWindow._custom` | mécanisme existant, rapide |
| Icônes | `draw_icon`, `Icons` | inchangé ; tailles reprises de l'échelle du § 5 |

## 3. Couleurs

### 3.1 Thème sombre « Studio » (nouveau, d'après la palette validée)

| Jeton | Valeur | Emploi | Contraste vérifié |
|---|---|---|---|
| `bg` | `#151922` | fond principal, grille | — |
| `bg2` | `#1B222D` | fond secondaire : en-tête de vue, cartes de la grille, barre d'état | — |
| `panel` | `#222B38` | panneau gauche, barres, dialogues | — |
| `surface` | `#2B3645` | boutons, champs, lignes survolées | — |
| `surface_hover` | `#33404F` | survol d'une surface | — |
| `surface_pressed` | `#3B495A` | bouton enfoncé | — |
| `border` | `#394657` | séparateurs, contours de carte | décoratif (1,5) |
| `field_border` | `#6A7B93` | contour d'un champ ou d'une case | 3,3 sur `panel` ✅ |
| `accent` | `#4B9BE8` | texte d'accent, lien, contour de sélection, indicateur actif, focus | 4,9 sur `panel` ✅ |
| `accent_fill` | `#2F78C8` | remplissage d'un bouton principal (texte blanc) | blanc 4,5 ✅ |
| `accent_fill_hover` | `#2E6FB8` | survol du bouton principal (s'assombrit : un éclaircissement passerait sous 4,5) | blanc 5,1 ✅ |
| `accent_soft` | `#1F3550` | fond de la rubrique active, de la sélection dans les listes (texte `text` dessus : 11,3 ✅ ; pas de texte `accent` dessus : 4,25) | |
| `accent2` | `#42BFA0` | accent secondaire : succès, disponibilité (« disque branché »), lecture | 6,3 sur `panel` ✅ |
| `text` | `#F1F4F8` | texte principal | 15,9 sur `bg` ✅ |
| `muted` | `#A5B1C0` | texte secondaire | 5,6 sur `surface` ✅ |
| `faint` | `#6F7C8D` | texte tertiaire (compteurs vides, indications) | 4,1 sur `bg` : réservé aux textes ≥ 11 pt |
| `warning` | `#E5A34B` | alerte, vidéo | 5,6 sur `surface` ✅ |
| `error` | `#E16B70` | erreur sur `bg` / `bg2` | 5,5 / 5,0 ✅ |
| `error_on_surface` | `#F08A8F` | erreur sur `surface` / `panel` | 5,1 / 5,9 ✅ |
| `favorite` | `#FF6B86` | cœur | inchangé |
| `star` | `#F7C445` | note | inchangé |
| `overlay` | `#0B0E13` à 70 % | fond des pastilles et commandes posées sur une photo | |
| `on_overlay` | `#FFFFFF` | texte sur une photo ou une pastille colorée | |
| `viewer_bg` | `#0E1117` | visionneuse, comparaison, diaporama | |
| `map_group` / `map_single` | `#4A5A8C` / `#2C3A55` | groupes de la carte (couleurs actuelles, deviennent des jetons) | |
| `year_stops` | 5 couleurs actuelles | couleurs d'années de la carte | |

Les ≈ 45 rôles actuels (`card`, `card_border`, `button`, `ghost_hover`, `row_hover`, `scroll_thumb`,
`separator`…) sont **gardés sous leur nom** et reçoivent une valeur dérivée des jetons ci-dessus :
aucun appel existant n'est cassé.

### 3.2 Thème clair (conservé)

Les valeurs actuelles de `PALETTES["light"]` restent. Les nouveaux jetons y reçoivent une valeur
équivalente (`accent2` `#17785F`, 5,0 sur le fond clair, `surface` `#F1F3F6`, `overlay` `#0B0E13` à 60 %, `viewer_bg`
`#151922` : la visionneuse reste sombre dans les deux thèmes, comme aujourd'hui).

### 3.3 Règles

- Aucune couleur en dur hors de `design.py`, sauf `#FFFFFF` / `#000000` dans les images d'icônes.
- Texte blanc seulement sur `accent_fill`, `overlay`, une photo ou une pastille colorée.
- Une couleur d'état (erreur, alerte) est toujours accompagnée d'une icône ou d'un mot : jamais la
  couleur seule.

## 4. Typographie

| Jeton | Taille (pt, avant mise à l'échelle) | Graisse | Emploi |
|---|---|---|---|
| `display` | 22 | grasse | titre de l'accueil |
| `h1` | 17 | grasse | titre de vue, titre d'une fenêtre |
| `h2` | 13 | grasse | titre de carte, de section |
| `body` | 10,5 → 10 ou 11 selon la famille | normale | texte courant, menus, listes |
| `body_strong` | idem | grasse (ou mi-grasse si disponible) | valeurs, rubrique active |
| `small` | 9,5 → 9 ou 10 | normale | légendes de vignettes, barre d'état |
| `label` | 9 | grasse, majuscules, espacement 0,6 px | intitulés de groupe (EXPLORER, ORGANISATION…) |
| `badge` | 9 | grasse | pastilles (au lieu de 8 aujourd'hui) |
| `numeric` | comme `h1` ou `body` | grasse | compteurs de l'accueil et des statistiques |

- Famille : **Inter** si elle est installée (paquet Debian `fonts-inter`, à mettre en
  *Recommends*), sinon l'ordre actuel de `FONT_FAMILIES`.
- Plus aucun texte en 8 pt.
- Sur HiDPI, les tailles en points sont déjà agrandies par le bureau (`Xft.dpi`) : elles ne passent pas
  par `px()`.

## 5. Espacements, rayons, tailles

| Échelle | Valeurs (px, puis `px()`) |
|---|---|
| Espacement | `xs` 4 · `s` 8 · `m` 12 · `l` 16 · `xl` 24 · `xxl` 32 |
| Rayons | `r_s` 4 (pastille, case) · `r_m` 8 (bouton, champ, vignette) · `r_l` 12 (carte, panneau flottant) |
| Icônes | 16 (listes, menus) · 20 (barre d'outils) · 24 (barre supérieure, visionneuse) |
| Hauteur de contrôle | 32 (bouton, champ) · 28 (compact) |
| Panneau gauche | 260 par défaut, 200 minimum, replié 52 (icônes seules) |
| Gouttière de la grille | 12 entre vignettes, 24 de marge |

Règle : **toutes** les marges (`padding`, `padx`, `pady`) passent par `px()`, ce qui corrige le
défaut actuel des marges trop serrées en HiDPI.

## 6. Composants et états

Chaque composant a six états : **normal**, **survol**, **actif** (enfoncé ou ouvert),
**sélectionné**, **désactivé**, **erreur**.

| Composant | Normal | Survol | Actif | Sélectionné | Désactivé | Erreur |
|---|---|---|---|---|---|---|
| Bouton principal (`Accent.TButton`) | `accent_fill`, texte blanc | `accent_fill_hover` | assombri 10 % | — | `surface`, texte `faint` | — |
| Bouton secondaire (`TButton`) | `surface`, bord `border` | `surface_hover` | `surface_pressed` | — | texte `faint` | bord `error` |
| Bouton icône / fantôme (`Icon.TButton`, `Ghost.TButton`) | transparent | `surface` | `surface_pressed` | fond `accent_soft`, icône `accent` | icône `faint` | — |
| Champ de recherche, champ (`Search.*`, `TEntry`, `TCombobox`) | `bg2`, bord `field_border` | bord `muted` | bord `accent` 2 px (focus) | — | texte `faint` | bord `error_on_surface` + message |
| Case, bouton radio | bord `field_border` | bord `muted` | — | `accent_fill` + coche blanche | `faint` | — |
| Segment (`Segment.Toolbutton` : modes) | transparent | `surface` | — | `surface` + texte `text` + trait `accent` | `faint` | — |
| Rubrique du panneau (`Sidebar.Treeview`) | texte `muted` | `surface` | — | fond `accent_soft`, barre `accent` à gauche, texte `text` gras | `faint` | texte `error` (introuvables) |
| Intitulé de groupe | `label`, couleur `faint` | — | — | — | — | — |
| Carte (accueil, statistiques) | `bg2`, bord `border`, `r_l` | bord `muted` (si cliquable) | — | bord `accent` | — | — |
| Vignette de la grille | sans cadre, `r_m` | relevée : contour `muted` 1 px, commandes visibles | — | contour `accent` 3 px + coche | voilée (fichier introuvable) | bandeau `error` |
| Pastille (RAW, VIDÉO, GPS…) | `overlay`, texte `on_overlay`, `badge` | — | — | — | — | VIDÉO : `warning` ; introuvable : `error` |
| Menu (`tk.Menu`) | `panel`, texte `text` | `accent_soft` | — | coche `accent` | `faint` | — |
| Info-bulle | `surface`, texte `text`, ombre légère | — | — | — | — | — |
| Dialogue (`_Dialog`) | fond `panel`, titre `h2`, boutons à droite (principal en dernier) | — | — | — | — | icône d'erreur + texte |
| État vide | icône 48 `faint`, titre `h2`, texte `muted`, bouton d'action réelle | — | — | — | — | — |
| Notification (barre d'état, bandeau) | `surface`, icône d'état | — | — | — | — | bandeau `error` (introuvables) |
| Barre de progression | rail `surface`, remplissage `accent` | — | — | — | — | remplissage `error` |

## 7. Disposition de référence de l'écran principal

```
┌ Barre supérieure (panel) ──────────────────────────────────────────────────────────────┐
│ ◉ iphotor  │ [Bibliothèque│Dossier│Collections]  ● Source : <nom> (branché)   🔍 Rechercher…  ⚙ ☾ │
├ Panneau (panel, repliable) ┬ Barre d'outils contextuelle (bg2) ────────────────────────┤
│ EXPLORER                    │ Consultation │ Organisation │ Analyse │ Partage    ⋯       │
│   Accueil                   ├ En-tête de vue (bg) : titre h1 · sous-titre · tri · position┤
│   Toutes les photos  84 716 │ Mars 2014 ───────────────────────────────────────────────  │
│   Chronologie               │ ▢ ▢ ▢ ▢ ▢ ▢ ▢ ▢   (grille, gouttière 12, vignettes r_m)     │
│ ORGANISATION                │ Février 2014 ─────────────────────────────────────────────  │
│   Albums · Événements …     │ ▢ ▢ ▢ ▢ ▢ ▢                                                 │
│ EMPLACEMENTS                │                                                            │
│ COLLECTIONS · ANALYSE · CARTE│                                                           │
│ ⚠ 12 fichiers introuvables  │                                                            │
├─────────────────────────────┴────────────────────────────────────────────────────────────┤
│ 84 716 photos · 3 sélectionnées · mars 2014 (1 204 / 84 716) · 🧺 5 · index à jour · 🔌 · 🔒 │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

## 8. Ce qui ne change pas

- Noms des rôles de `COLORS`, attributs de `MainWindow` utilisés par les tests et la vidéo,
  identifiants des lignes des arbres, raccourcis clavier, textes des messages.
- Mécanisme de repeinture au changement de thème (`Theme.apply`, `Icons.refresh`,
  `_apply_tk_colors`).
- Coût de dessin de la grille : décorations en images partagées par état.
