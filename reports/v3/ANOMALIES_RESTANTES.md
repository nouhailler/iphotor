# Anomalies — suivi pendant la V3

Une ligne par anomalie connue, préexistante ou découverte pendant la V3. « Préexistante » : présente
dans la 2.17.0 (vérifié sur les captures ou la suite de tests de référence du 24/12).

| # | Anomalie | Origine | État | Étape prévue |
|---|---|---|---|---|
| A1 | `test_lib.test_stats` lit l'ancien format des statistiques (`KeyError: 'cameras'`) | préexistante (2.10) | **réparée à l'étape 7** : `test_lib` 25/25 | 7 |
| A2 | Accueil : débordement en 900x560 | préexistante (2.5) | **ne se reproduit plus** : 31/31 le 24/12 | — |
| A3 | `test_gui_21` : « barre d'outils étroite : icônes seules » | préexistante | **réparée à l'étape 7** (vérifiée à 600 px) ; non relancée (tests d'interface faits par l'auteur) | 7 |
| A4 | `test_gui_21` : « Photos 5+ : albums et favoris » cherche « Italie » au mauvais niveau | préexistante (2.6) | **réparée à l'étape 7** (tous les niveaux d'*Albums*) ; non relancée | 7 |
| A5 | Fabrication Windows : module absent de `sys.modules` avant `exec_module` | préexistante (2.5) | ouverte (cause confirmée) | 7 |
| A6 | *Albums intelligents* recréé ouvert à chaque modification | préexistante | ouverte | 3 |
| A7 | HiDPI : tuiles, icônes de barre d'outils et pastilles à l'échelle 1 | préexistante | **en grande partie corrigée** : marges (étape 2), icônes (étape 3), pastilles des vignettes, zones cliquables et boutons de la visionneuse (étape 6) ; reste : tuiles de la carte (256 px à toutes les échelles) | 7 ou suivante |
| A8 | `TileStore.prune` jamais appelé | préexistante | **laissée volontairement** (étape 6) : effacer les tuiles de plus de 30 jours supprimerait l'affichage hors ligne des zones déjà vues ; à trancher par l'auteur | — |
| A9 | Captures de `docs/`, de l'accueil et du tutoriel antérieures à la 2.6 | préexistante | ouverte | 7 |
| A10 | Versions 2.7 à 2.17 publiées sans essai complet | préexistante | ouverte | 7 |
| A11 | **Accueil en thème sombre aux couleurs du thème clair** (titre illisible, capture absente) quand le thème change pendant que l'accueil est caché | préexistante (visible sur `captures/avant/*/02_accueil_sombre.png`) | **corrigée** à l'étape 2 (`show_home` redessine une page marquée « à redessiner ») | 2 |
| A12 | `regression_gui` : 4 vérifications supposent la pagination par 100 (défilement continu par défaut depuis la 2.15) | préexistante (2.15) | **réparée à l'étape 7** (pagination choisie explicitement, aucune vérification retirée) ; non relancée | 7 |
| A13 | `test_gui_v2` s'arrête sur `KeyError: 'cameras'` (statistiques 2.10) : environ 29 vérifications ne sont plus exécutées | préexistante (2.10) | **réparée à l'étape 7** ; non relancée | 7 |
| A14 | `test_gui_21` s'arrête sur l'espion d'`open_map` qui ne connaît pas l'argument `focus` (2.11) ; attend 13 boutons de barre d'outils (11 depuis *Audit ▾*) | préexistante (2.11, 2.15) | **réparée à l'étape 7** (espion à jour, liste exacte des 11 commandes) ; non relancée | 7 |
| A15 | Carte : barre de défilement horizontale non thémée (claire en thème sombre) | préexistante (captures avant) | **corrigée à l'étape 6** (styles horizontaux thémés) | 6 |
| A16 | Carte : libellé de la case « Fond de carte » coupé en « Fond d » à 1366 px | préexistante (captures avant) | **corrigée à l'étape 6** (commandes placées avant le titre, sous-titre retourné à la largeur) | 6 |
| A17 | Vignettes hors ligne : « cannot identify image file » sur la photo 33 de la démonstration (fichier volontairement illisible des tests) | attendu (donnée de test) | sans objet | — |
| A18 | Outil de captures : les séries « 1920x1080 » et « 2560x1600-hidpi » de l'étape 2 faisaient en réalité 1536 × 928 px (Xwayland plafonné à la taille de l'écran réel, fenêtre agrandie par le compositeur) : fenêtres coupées, tailles mal annoncées | V3 (étape 2) | **corrigée à l'étape 3** : l'outil mesure l'écran obtenu, refuse une taille inexacte, recadre sur la taille demandée quand l'écran est plus grand ; séries refaites (voir `CAPTURES_AVANT_APRES.md`) | 3 |
| A19 | `RuntimeError: main thread is not in main loop` à la fermeture de l'application de test, vu deux fois sur le code de l'étape 3 à l'échelle 2 et 1,5, jamais sur la 2.17.0 ; intermittent | **peut-être V3 (étape 3)** | correctif probable à l'étape 4 (`gc.collect()` à la fermeture) ; **non confirmé** : pas revu pendant les tests partiels de l'étape 7 (la sortie des suites est filtrée) ; à surveiller par l'auteur | — |
| A22 | Mesure du temps de dessin de la grille (critère ≤ 50 ms) non faite après l'étape 3 | — | **non faite** : tests d'interface arrêtés à l'étape 7 à la demande de l'auteur ; script de mesure à écrire de nouveau si besoin | — |
| A20 | L'écran virtuel des tests et des captures (Xwayland « rootful ») s'affiche en fenêtre sur le bureau de l'auteur ; un affichage vraiment invisible demanderait un compositeur sans écran (par exemple `weston`, non installé) | environnement | ouverte (contournement possible sur accord de l'auteur) | — |
| A21 | Captures HiDPI à 2560 × 1600 et à la taille réelle de l'écran de l'auteur (3072 × 1920, échelle 2) impossibles ici (écran virtuel limité à 1920 × 1160) ; remplacées par 1920 × 1080 à l'échelle 1,5 | environnement | ouverte | 7 (ou vérification par l'auteur) |
