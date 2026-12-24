# Captures avant / après — iphotor V3

Toutes les images sont des **captures réelles** de l'application, prises par
`reports/v3/outils/capturer_v3.py` : vraie application, photothèque de démonstration générée par
`tests/fixtures.py` (aucune donnée personnelle), écran X virtuel (Xwayland), carte hors ligne.

Pour refaire une série :

```bash
python3 reports/v3/outils/capturer_v3.py reports/v3/captures/<série>/1920x1080 1920x1080
```

(troisième argument facultatif : facteur HiDPI, par exemple `2`).

## Écrans capturés

| N° | Écran |
|---|---|
| 01 | écran principal, *Toutes les photos* |
| 02 | accueil |
| 03 | visionneuse (première photo) |
| 04 | carte (sans fond OpenStreetMap) |
| 05 | statistiques |
| 06 | recherche avancée |
| 07 | mode dossier |

Chaque écran existe en thème clair et sombre (`_clair`, `_sombre`).

## Séries

| Série | Dossier | Code | Tailles |
|---|---|---|---|
| **Avant** | `captures/avant/` | 2.17.0 | `1366x768` (pris le 24/12 avant toute modification) ; `1920x1080` et `1920x1080-echelle150` (`IPHOTOR_SCALE=1.5`), refaits à l'étape 3 depuis une copie de travail temporaire de l'étiquette `v2.17.0` |
| Étape 2 | `captures/etape2/` | design system branché | 1366x768 |
| Étape 3 | `captures/etape3/` | écran principal | 1366x768, 1920x1080, 1920x1080-echelle150 |
| Après | `captures/apres/` | **non faites** : l'auteur a arrêté les tests d'interface à l'étape 7 et vérifie lui-même l'interface avec le paquet ; l'outil `outils/capturer_v3.py` reste prêt (`python3 reports/v3/outils/capturer_v3.py <série> <taille>`) | — |

**Correction (étape 3).** Les séries « avant » annoncées à l'étape 2 en `1920x1080` et
`2560x1600-hidpi` faisaient en réalité **1536 × 928 px** : l'écran virtuel Xwayland ne dépasse pas la
taille de l'écran réel, et le compositeur agrandit la fenêtre. Les fenêtres étaient donc coupées. Ces
deux séries ont été supprimées et refaites. L'outil mesure désormais l'écran obtenu : il refuse une
taille trop petite et, quand l'écran est plus grand (1920 × 1160 ici), il garde la fenêtre d'iphotor à
la taille demandée et recadre l'image sur 1920 × 1080 depuis le coin supérieur gauche. Une taille de
2560 × 1600 n'est pas réalisable sur ce poste ; le HiDPI est simulé par l'échelle 1,5 sur 1920 × 1080
(anomalie A21). L'écran réel de l'auteur (3072 × 1920, échelle 2) reste à vérifier par lui.

Écrans 08 (Collections), 09 (sélection de la page) et 10 (panneau réduit, nouveauté de l'étape 3)
ajoutés à l'étape 3 ; 10 n'existe pas dans la série « avant ».

## Constats sur la série « avant »

- `02_accueil_sombre` (les trois tailles) : titre illisible et capture absente — anomalie A11,
  corrigée à l'étape 2 (comparer avec `captures/etape2/1366x768/02_accueil_sombre.png`).
- `04_carte_*` : barre de défilement horizontale non thémée (A15), libellé « Fond d » coupé (A16).

## Étape 2

Différences visibles par rapport à la série « avant » : accueil sombre réparé, info-bulles sur
surface sombre, boutons principaux un peu plus foncés, pastilles et intitulés en 9 pt, titre de vue
plus grand. L'organisation des écrans ne change qu'à partir de l'étape 3.
