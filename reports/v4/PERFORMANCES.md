# V4 — Performances (étape 1)

Outil : `tests/perf.py`, sans interface. Il crée des bibliothèques synthétiques dans un dossier temporaire, à partir d'images générées et non de photos privées. Mesure faite le 24/12/2026 sur Linux x86_64 avec Python 3.13.5.

Le fichier `tests/perf-resultats.json`, réécrit par l'outil, a été remis dans son état d'origine (mesure 1 000 / 10 000 / 50 000 / 100 000 de novembre). Les valeurs ci-dessous viennent de la sortie de la mesure.

## Mesures sans interface

| Photos | Indexation | Page | Recherche | Recherche avancée (5 critères) | Chronologie | Statistiques | Doublons | Mémoire |
|---|---|---|---|---|---|---|---|---|
| 10 000 | 0,30 s | 0,3 ms | 0,9 ms | 0,4 ms | 13 ms | 34 ms | 0,10 s | 95 Mo |
| 50 000 | 1,46 s | 1,1 ms | 5,3 ms | 13 ms | 67 ms | 0,21 s | 1,68 s | 236 Mo |
| 100 000 | 2,83 s | 1,2 ms | 11 ms | 24 ms | 0,13 s | 0,36 s | 5,64 s | 418 Mo |

Lecture de fichiers réels (1 000 fichiers) :

| Opération | Temps par fichier |
|---|---|
| EXIF | 0,09 ms |
| SHA-256 | 0,03 ms |
| empreinte perceptuelle | 1,33 ms |

## Comparaison avec la mesure de référence (27/11/2026, 2.x)

| Photos | Indexation avant → V4 | Statistiques avant → V4 | Doublons avant → V4 |
|---|---|---|---|
| 10 000 | 0,94 → 0,30 s | 0,11 → 0,03 s | 0,27 → 0,10 s |
| 50 000 | 4,4 → 1,5 s | 0,56 → 0,21 s | 3,0 → 1,7 s |
| 100 000 | 8,9 → 2,8 s | 1,1 → 0,36 s | 10,1 → 5,6 s |

**Interprétation honnête** : tous les temps baissent d'un facteur 2 à 3, y compris la lecture EXIF d'un seul fichier (0,31 → 0,09 ms). Or l'étape 1 n'a modifié aucun de ces calculs. La baisse vient donc de l'état de la machine au moment des mesures (charge, fréquence du processeur, cache disque), pas d'une optimisation. La seule conclusion valable est l'**absence de régression**.

## Points chauds

- **Doublons** : la croissance est plus que linéaire (0,10 s → 1,7 s → 5,6 s). C'est le calcul le plus lent à 100 000 photos. Il s'exécute dans un thread avec une fenêtre de progression, donc l'interface ne se bloque pas. Une piste pour une étape ultérieure, si on le souhaite : un index par préfixe d'empreinte (BK-tree ou découpage en bandes).
- **Mémoire** : 418 Mo à 100 000 photos, pour le processus de mesure, qui contient l'index et les objets Photo. C'est acceptable. À revoir avec la carte et beaucoup de points, ce qui reste à mesurer.

## Mesures d'interface : reportées à la fin

`tests/perf_gui.py` mesure désormais aussi :

- le **dessin de la grille** (A22) : médiane de 5 dessins de la même page, `dessin_grille_ms` ;
- le **redessin après redimensionnement** : `redimension_ms`.

Ces mesures s'ajoutent à l'ouverture jusqu'à la première page, au chargement des vignettes, à la page suivante, à la chronologie et à la mémoire. Le script sera lancé avec les suites d'interface :

```bash
python3 tests/perf_gui.py 10000 50000 100000
```
