# Rapport d'implémentation — iphotor V3 « Photo Library Studio »

Un chapitre par étape. Rien n'est commité sans l'accord de l'auteur.

## Étape 1 — Audit (24/12/2026)

Rapports : `ETAT_INITIAL.md`, `AUDIT_FONCTIONNEL.md`, `AUDIT_DESIGN.md`, `DESIGN_SYSTEM.md`,
`CAHIER_DES_CHARGES_V3.md`. Aucun fichier du programme modifié.

## Étape 2 — Design system (24/12/2026)

Décisions de l'auteur appliquées : thème sombre par défaut au premier lancement, captures et tests de
référence avant toute modification, un commit par étape sur accord.

### 1. Références « avant »

- 42 captures réelles de la 2.17.0 (`captures/avant/`) : 7 écrans × 2 thèmes × 3 tailles d'écran,
  par le nouvel outil `reports/v3/outils/capturer_v3.py`.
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
