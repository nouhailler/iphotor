# Anomalies — suivi pendant la V3

Une ligne par anomalie connue, préexistante ou découverte pendant la V3. « Préexistante » : présente
dans la 2.17.0 (vérifié sur les captures ou la suite de tests de référence du 24/12).

| # | Anomalie | Origine | État | Étape prévue |
|---|---|---|---|---|
| A1 | `test_lib.test_stats` lit l'ancien format des statistiques (`KeyError: 'cameras'`) | préexistante (2.10) | ouverte | 7 |
| A2 | Accueil : débordement en 900x560 | préexistante (2.5) | **ne se reproduit plus** : 31/31 le 24/12 | — |
| A3 | `test_gui_21` : « barre d'outils étroite : icônes seules » | préexistante | ouverte (vue aussi sur Xwayland le 24/12) | 3 |
| A4 | `test_gui_21` : « Photos 5+ : albums et favoris » cherche « Italie » au mauvais niveau | préexistante (2.6) | ouverte | 7 |
| A5 | Fabrication Windows : module absent de `sys.modules` avant `exec_module` | préexistante (2.5) | ouverte (cause confirmée) | 7 |
| A6 | *Albums intelligents* recréé ouvert à chaque modification | préexistante | ouverte | 3 |
| A7 | HiDPI : tuiles, icônes de barre d'outils et pastilles à l'échelle 1 | préexistante | **en partie corrigée** à l'étape 2 (marges et marges internes des styles) | 3 |
| A8 | `TileStore.prune` jamais appelé | préexistante | ouverte | 6 |
| A9 | Captures de `docs/`, de l'accueil et du tutoriel antérieures à la 2.6 | préexistante | ouverte | 7 |
| A10 | Versions 2.7 à 2.17 publiées sans essai complet | préexistante | ouverte | 7 |
| A11 | **Accueil en thème sombre aux couleurs du thème clair** (titre illisible, capture absente) quand le thème change pendant que l'accueil est caché | préexistante (visible sur `captures/avant/*/02_accueil_sombre.png`) | **corrigée** à l'étape 2 (`show_home` redessine une page marquée « à redessiner ») | 2 |
| A12 | `regression_gui` : 4 vérifications supposent la pagination par 100 (défilement continu par défaut depuis la 2.15) | préexistante (2.15) | ouverte : adapter le test (passer explicitement en pagination), sans retirer de vérification | 7 |
| A13 | `test_gui_v2` s'arrête sur `KeyError: 'cameras'` (statistiques 2.10) : environ 29 vérifications ne sont plus exécutées | préexistante (2.10) | ouverte | 7 |
| A14 | `test_gui_21` s'arrête sur l'espion d'`open_map` qui ne connaît pas l'argument `focus` (2.11) ; attend 13 boutons de barre d'outils (11 depuis *Audit ▾*) | préexistante (2.11, 2.15) | ouverte | 7 |
| A15 | Carte : barre de défilement horizontale non thémée (claire en thème sombre) | préexistante (captures avant) | ouverte | 6 |
| A16 | Carte : libellé de la case « Fond de carte » coupé en « Fond d » à 1366 px | préexistante (captures avant) | ouverte | 6 |
| A17 | Vignettes hors ligne : « cannot identify image file » sur la photo 33 de la démonstration (fichier volontairement illisible des tests) | attendu (donnée de test) | sans objet | — |
