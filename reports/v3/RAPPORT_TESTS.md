# Rapport de tests — iphotor V3

Environnement : Debian 13, Python 3.13.5, Pillow 12.2.0, Tk 8.6 ; suites d'interface lancées sur
un écran virtuel Xwayland 1600x1000. **Correction (étape 3)** : ce Xwayland est « rootful » et
s'affiche comme une fenêtre sur le bureau de l'auteur pendant l'exécution ; l'affirmation précédente
(« aucune fenêtre sur le bureau ») était fausse. Les tests n'écrivent rien en dehors de leur profil
temporaire ; seule la fenêtre est visible. Lanceur :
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

## 2 bis. Après l'étape 3 (écran principal)

Journal : `tests/suite-etape3.log`.

| Suite | Référence 2.17.0 | Étape 3 | Écart |
|---|---|---|---|
| `test_lib.py` | 24/25 | 24/25 | aucun (A1) |
| `test_core.py`, `test_osutil.py`, `test_photos_versions.py`, `test_design.py` | 6/6, 13/13, 8/8, — | 6/6, 13/13, 8/8, 8/8 | aucun |
| `regression_gui.py` | 45/49 | 45/49 | aucun (A12) |
| `test_gui_v2.py` | 38/39 exécutées | 38/39 exécutées | aucun (même arrêt A13, `KeyError: 'cameras'`) |
| `test_gui_21.py` | 37/41 exécutées | 37/41 exécutées | aucun (mêmes échecs A3, A4, mêmes 13 boutons attendus, même arrêt A14) |
| `test_accueil.py` | 31/31 | 31/31 | aucun |
| `--verifier` | cohérent | cohérent | aucun |

**Sondes sur les parties non exécutées.** Les arrêts A13 et A14 empêchent ≈ 30 vérifications
d'interface de tourner, justement dans la zone modifiée par l'étape 3. Pour les exécuter sans toucher
aux tests du dépôt, deux **copies hors dépôt** ont été lancées (dossier temporaire de la session), où
seule la cause de l'arrêt est neutralisée : la clé `cameras` de l'ancien format des statistiques
(`test_gui_v2`) et l'espion d'`open_map` qui refusait l'argument `focus` (`test_gui_21`). Aucune
vérification n'y est retirée ni assouplie.

| Sonde | Résultat | Échecs |
|---|---|---|
| copie de `test_gui_v2.py` | **67/67** | aucun — dont « LECTURE SEULE : sources inchangées » (empreintes SHA-256 des sources avant / après) |
| copie de `test_gui_21.py` | **41/44** | les trois attentes périmées déjà connues (13 boutons, barre étroite à 900 px, niveau d'« Italie ») |

« Barre étroite : icônes seules » (A3) : le test réduit la barre à 900 px et attend les icônes seules ;
depuis que la barre compte 11 commandes (2.15), les libellés courts tiennent dans 900 px et la barre
les garde, ce qui est le comportement voulu. Le test est à adapter à l'étape 7 (largeur plus faible),
pas le programme.

**Conclusion** : l'étape 3 n'introduit aucune régression mesurée, y compris dans les parcours que la
suite officielle n'exécutait plus.

Incident : `RuntimeError: main thread is not in main loop` à la fermeture de l'application de test,
après les captures, vu deux fois sur le code de l'étape 3 à une échelle différente de 1 (2 et 1,5),
pas sur la 2.17.0 à l'échelle 1,5, et pas à chaque passage. Cause non établie (un fil qui touche Tk
pendant la fermeture ?) : noté A19, à examiner. La recherche de la trace complète a été interrompue à
la demande de l'auteur (fin de session).

**Non fait à l'étape 3, à la demande de l'auteur (arrêt des tests)** : mesure du temps de dessin de la
grille avant / après (critère ≤ 50 ms ; script prêt mais non lancé) et trace complète de A19.

## 2 ter. Étapes 4 à 6 (accueil, visionneuse, modules secondaires) : aucun test exécuté

À la demande de l'auteur (24/12), aucun test n'est lancé pendant les étapes 4 à 6 : il essaie
lui-même chaque paquet, et toutes les suites, mesures (A22), vérifications d'A19 et captures « après »
sont reportées à la fin de l'étape 7. Étape 6 : compilation, noms des classes `ThemedMessagebox` et `SettingsWindow`, attributs de
`MainWindow` utilisés. À vérifier en priorité à l'étape 7 : que les bancs d'essai valident toujours les
boîtes de message (désormais thémées). Étape 5 : compilation, noms et attributs de `PhotoViewer`, contraste
de la palette de la visionneuse (calcul). Étape 4, vérifié seulement : compilation (`py_compile`) d'`iphotor.py`,
`iphotorlib/accueil.py` et `tests/test_accueil.py`, et absence de nom inconnu dans le code ajouté.
Vérifications ajoutées à `test_accueil.py` (5), **non lancées**.

## 2 quater. Étape 7 (consolidation, 24/12/2026)

### Suite d'interface lancée puis arrêtée

La suite complète a été lancée sur le code des étapes 1 à 6 (écran virtuel Xwayland 1536 × 928),
puis **arrêtée à la demande de l'auteur**, qui fait lui-même les tests d'interface avec le paquet. Avant
l'arrêt (`tests/suite-etape7.log`, interrompu pendant `test_accueil`) :

| Suite | 2.17.0 | Étapes 1 à 6 | Échecs |
|---|---|---|---|
| `regression_gui` | 45/49 | **45/49** | les 4 de A12 (pagination), rien d'autre ; « LECTURE SEULE : bibliothèque et dossier strictement inchangés » réussi |
| `test_gui_v2` | 38/39, arrêt | **38/39, arrêt** | A13 (`KeyError 'cameras'`) |
| `test_gui_21` | 37/41, arrêt | **37/41, arrêt** | A14 (13 boutons, espion de la carte), A3, A4 |
| `test_accueil` | 31/31 | non terminé | — |

Aucune régression sur ce qui a été exécuté. Les **boîtes de message thémées** (étape 6) ont été
reconnues et validées par les bancs d'essai (`regression_gui` valide les boîtes « Copie terminée »),
comme les boîtes d'origine.

### Tests périmés réparés (sans retirer de vérification)

| Anomalie | Test | Réparation |
|---|---|---|
| A1 | `test_lib.test_stats` | lit le format des statistiques de la 2.10 (`charts`) ; mêmes valeurs attendues (Canon EOS 450D : 8, ISO 101–200 : 1, 10 photos datées) |
| A13 | `test_gui_v2` | idem (`s["charts"]["cameras"]`) : l'arrêt disparaît, les ~29 vérifications suivantes s'exécuteront |
| A14 | `test_gui_21` | l'espion de `GeoWindow` accepte `focus` et `restrict` (2.11) ; « 13 boutons » remplacé par la **liste exacte** des 11 commandes (vérification plus stricte qu'un nombre) |
| A3 | `test_gui_21` | « barre étroite : icônes seules » vérifiée à 600 px au lieu de 900 (à 900 px les libellés courts tiennent désormais : la barre a raison de les garder) |
| A4 | `test_gui_21` | « Italie » cherché dans tous les niveaux d'*Albums* (il est dans le dossier d'albums *Voyages*) |
| A12 | `regression_gui` | ce parcours de la 1.x choisit explicitement la pagination par 100 (`settings.continuous = False`) ; le défilement continu reste le défaut, vérifié ailleurs |

### Tests sans interface (après les réparations)

`tests/suite-etape7-sans-interface.log` :

| Test | Résultat |
|---|---|
| Compilation (`iphotor.py`, `iphotorlib`, `tests`) | OK |
| `test_lib` | **25/25** (24/25 avant : A1 réparée) |
| `test_core` | 6/6 |
| `test_osutil` | 13/13 (1 ignoré : Windows) |
| `test_design` | 8/8 |
| `test_photos_versions` | 8/8 |
| `--verifier` (démo) | cohérent |

### Non exécuté à l'étape 7 (tests d'interface faits par l'auteur)

- Suites d'interface après les réparations (`regression_gui`, `test_gui_v2`, `test_gui_21`,
  `test_accueil` avec ses 5 vérifications du tableau de bord) : à lancer par l'auteur
  (`./tests/run_tests.sh`).
- Captures « après » et mesure du temps de dessin de la grille (A22).
- Confirmation du correctif d'A19 (erreur intermittente à la fermeture).

## 3. Tests ajoutés par la V3

| Fichier | Tests | Résultat |
|---|---|---|
| `tests/test_design.py` | 8 (rôles, couleurs, contraste WCAG des deux thèmes, palette validée, tailles ≥ 9 pt, rôles cités par `iphotor.py` présents, thème par défaut) | 8/8 |

## 4. Tests graphiques demandés par le cahier des charges

Captures réelles à 1366x768, 1920x1080 et 1920x1080 à l'échelle 1,5 (HiDPI simulé par
`IPHOTOR_SCALE=1.5` ; 2560x1600 irréalisable ici) : `CAPTURES_AVANT_APRES.md`. L'écran HiDPI réel de l'auteur (3072x1920, `Xft.dpi` 192) reste à
vérifier par l'auteur lui-même.
