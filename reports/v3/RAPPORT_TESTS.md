# Rapport de tests — iphotor V3

Environnement : Debian 13, Python 3.13.5, Pillow 12.2.0, Tk 8.6 ; suites d'interface lancées sur
un écran virtuel Xwayland 1600x1000 (aucune fenêtre sur le bureau de l'auteur). Lanceur :
`tests/run_tests.sh`. Journaux complets dans `reports/v3/tests/`.

## 1. Référence : 2.17.0 avant la V3 (24/12/2026)

Journal : `tests/suite-2.17.0-avant.log`. Premier passage complet de la suite depuis la 2.6.0.

| Suite | Résultat | Échecs |
|---|---|---|
| Compilation | ✔ | — |
| `test_lib.py` (25) | 24/25 | `test_stats` : `KeyError: 'cameras'` (format 2.10) — A1 |
| `test_core.py` (6) | 6/6 | — |
| `test_osutil.py` (13) | 13/13 | — |
| `test_photos_versions.py` (8) | 8/8 | — |
| `regression_gui.py` (49) | 45/49 | « 100 photos par page, 2 pages », « vignettes chargées en arrière-plan », « page suivante », « visionneuse : changement de page synchronisé » : le test suppose la pagination, or le défilement continu est le réglage par défaut depuis la 2.15 — A12 |
| `test_gui_v2.py` (68) | 38/39 **exécutées** | arrêt sur `KeyError: 'cameras'` dans le parcours des statistiques : les ≈ 29 vérifications suivantes ne tournent pas — A13 |
| `test_gui_21.py` (45) | 37/41 exécutées | « 13 boutons » (11 depuis *Audit ▾* et *À propos*), « barre étroite : icônes seules » (A3), « Photos 5+ : albums et favoris » (A4), arrêt sur l'espion d'`open_map` sans argument `focus` (2.11) — A14 |
| `test_accueil.py` (31) | **31/31** | (le débordement en 900x560, A2, ne se reproduit plus) |
| `--verifier` (démo) | cohérent ✔ | — |

**Lecture** : aucun échec ne vient d'une erreur du programme ; tous viennent de tests restés à une
version antérieure (statistiques 2.10, carte 2.11, défilement continu et barre d'outils 2.15,
panneau 2.6). Deux d'entre eux **interrompent** leur parcours : une partie de la non-régression V2 et
2.1 n'est donc plus vérifiée depuis la 2.10. Réparation prévue à l'étape 7, sans retirer ni
assouplir de vérification.

Vérification de lecture seule (empreintes des sources avant / après) : réussie dans `test_accueil.py`
(« LECTURE SEULE : sources inchangées ») ; celle de `test_gui_v2.py` n'est pas atteinte (arrêt A13).

## 2. Après l'étape 2 (design system)

Journal : `tests/suite-etape2.log` (suite complète, puis nouveau passage de `regression_gui.py`
ajouté à la fin).

| Suite | Référence 2.17.0 | Étape 2 | Écart |
|---|---|---|---|
| `test_lib.py` | 24/25 | 24/25 | aucun (A1) |
| `test_core.py`, `test_osutil.py`, `test_photos_versions.py` | 6/6, 13/13, 8/8 | 6/6, 13/13, 8/8 | aucun |
| **`test_design.py`** (nouveau) | — | **8/8** | |
| `regression_gui.py` | 45/49 | 44/49, puis **45/49** | voir ci-dessous |
| `test_gui_v2.py` | 38/39 exécutées | 38/39 exécutées | aucun (A13) |
| `test_gui_21.py` | 37/41 exécutées | 37/41 exécutées | aucun (A3, A4, A14) |
| `test_accueil.py` | 31/31 | 31/31 | aucun |
| `--verifier` | cohérent | cohérent | aucun |

**Seul écart : « thème sombre »** (`regression_gui.py`). La vérification comparait le fond sombre à
la valeur 2.x écrite dans le test (`#171A21`) ; le design system le passe volontairement à `#151922`
(palette validée par l'auteur). Le test compare désormais à `PALETTES["dark"]["bg"]` **et** vérifie
que cette valeur est bien `#151922` : il contrôle toujours que la palette est appliquée, que la grille
est recolorée et que le réglage est enregistré. Après adaptation : 45/49, comme la référence.

**Conclusion** : l'étape 2 n'introduit aucune régression mesurable par la suite existante.

## 3. Tests ajoutés par la V3

| Fichier | Tests | Résultat |
|---|---|---|
| `tests/test_design.py` | 8 (rôles, couleurs, contraste WCAG des deux thèmes, palette validée, tailles ≥ 9 pt, rôles cités par `iphotor.py` présents, thème par défaut) | 8/8 |

## 4. Tests graphiques demandés par le cahier des charges

Captures réelles à 1366x768, 1920x1080 et 2560x1600 (HiDPI simulé par `IPHOTOR_SCALE=2`) :
`CAPTURES_AVANT_APRES.md`. L'écran HiDPI réel de l'auteur (3072x1920, `Xft.dpi` 192) reste à
vérifier par l'auteur lui-même.
