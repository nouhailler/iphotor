# V4 — Validation de l'interface (étape 1)

Les tests sont répartis ainsi, comme décidé le 24/12/2026 : tests sans interface à chaque étape, suites d'interface à la fin.

## Lancé à l'étape 1 (Linux, Debian 13)

| Vérification | Résultat |
|---|---|
| `py_compile` (application, `iphotorlib`, tests) | OK |
| `test_lib` | 25 tests, OK |
| `test_core` | cohérent ✔ |
| `test_design` | 8 tests, OK |
| `test_photos_versions` | cohérent ✔ |
| `test_osutil` | 13 tests, OK (1 ignoré, propre à Windows) |
| `windows.yml` (lecture YAML) | OK |
| `tests/perf.py` (sans interface) | voir `PERFORMANCES.md` |

## Non lancé : à faire à la fin

| Suite | Ce qu'elle couvre pour l'étape 1 |
|---|---|
| `regression_gui.py` | non-régression générale |
| `test_gui_v2.py` | A23 et A24 (tests réparés, à confirmer en réel) |
| `test_gui_21.py`, `test_accueil.py` | fenêtres reprises dans `StudioWindow` |
| `fermeture_gui.py 3` | A19 : aucun message Tk à la fermeture |
| `perf_gui.py 10000 50000 100000` | A22 : dessin de la grille, ouverture, mémoire |
| CI Windows | A5 (fabrication puis essai de l'exécutable) et A25 (échecs remontés) |

## Points à regarder dans le paquet d'essai

- Statistiques : la barre de filtres (Année, Appareil, Format, Lieu) doit rester synchronisée avec les puces et les clics sur les graphiques. Les notes « Renseigné pour… » doivent figurer sous les cartes EXIF.
- Doublons : filtre de niveau, planche-contact, comparaison, et taille de fenêtre conservée à la réouverture.
- Chronologie : au niveau mois ou jours, les boutons ‹ › et « Voir les N photos ». Le bouton Retour doit revenir au bon niveau.
- Carte, si l'écran est à 150 % ou plus : l'option « Tuiles nettes » dans Réglages, puis le vidage du cache.
- Fermer chaque fenêtre secondaire avec Échap.
