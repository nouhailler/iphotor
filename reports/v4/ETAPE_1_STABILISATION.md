# V4 — Étape 1 : stabilisation et perfectionnement de la V3

Date : 24/12/2026. Base : 3.0.0 (`cd26287`). Rien n'est commité.

## 1. Fiabilité

| N° | Problème | Correction | État |
|---|---|---|---|
| A5 | La fabrication Windows échoue : `make_icon` charge `iphotor.py` sans l'inscrire dans `sys.modules`, et `dataclasses` (Python 3.12) échoue. | `packaging/build_windows.py` : le module est inscrit dans `sys.modules` avant `exec_module`. | corrigé ; à confirmer par la CI Windows au prochain envoi |
| A25 | La CI Windows affichait l'étape « Tests de l'interface » en succès malgré des échecs. | `windows.yml` : les étapes de tests passent en `pwsh`, relèvent `$LASTEXITCODE` après chaque suite, puis échouent à la fin si une suite a échoué. `test_design.py` est ajouté aux tests unitaires et le banc de fermeture aux tests d'interface. YAML validé. | corrigé ; à confirmer par la CI |
| A6 | La section *Albums intelligents* revenait ouverte à chaque modification. | `refresh_smart_entries` mémorise l'état ouvert ou replié des sections avant de les recréer. | corrigé |
| A23 | Test D3 obsolète : depuis la 2.7, la visionneuse garde la vignette en cache quand le disque est débranché. | Le test attend la fin du chargement. Il accepte soit la vignette conservée avec « Fichier introuvable », soit le message « pas connecté ». | test réparé |
| A24 | Test A24 trop rapide : la fenêtre de tâche et la fenêtre d'information ont le même préfixe de titre. | Le test attend le message final de la barre d'état. | test réparé |
| A19 | Message `main thread is not in main loop` à la fermeture, de façon intermittente. | Nouveau banc `tests/fermeture_gui.py`, qui ouvre et ferme l'application dans un processus séparé selon 4 scénarios : repos, vignettes, analyse, visionneuse avec carte. Il est appelé par `run_tests.sh` et par la CI. L'audit statique ne trouve aucun appel Tk dans les 15 cibles de threads. | banc écrit, à lancer avec les tests d'interface |
| A8 | `TileStore.prune` n'est jamais appelé. | Choix confirmé : aucun effacement automatique, pour garder la consultation hors ligne. Le cache est désormais visible et peut être vidé à la demande (§ 4). | traité |

## 2. Modèle commun des fenêtres secondaires

La nouvelle classe `StudioWindow` (dans `iphotor.py`) ne crée pas de nouveau design system. Elle reprend les styles, les couleurs (`COLORS`), `Icons` et `px()` de la V3. Elle fournit :

- un en-tête avec icône, titre, sous-titre adaptatif et actions à droite ;
- un corps ;
- un pied optionnel avec une aide à gauche et des actions à droite ;
- la touche Échap pour fermer ;
- la taille de chaque fenêtre, mémorisée dans les réglages (`window_sizes`).

Les fenêtres reprises sont :

- **Statistiques** ;
- **Doublons** ;
- **Recherche avancée** ;
- **Nuages de mots** ;
- **Comparer** ;
- **Informations EXIF**.

La carte avait déjà été harmonisée en V3 : elle est inchangée.

## 3. Ergonomie

### Statistiques
- Une barre de filtres visibles propose Année, Appareil, Format et Lieu, avec un bouton « Tout afficher ». Les listes sont remplies à partir des statistiques de toute la portée.
- Ces filtres et les clics sur les graphiques utilisent les mêmes filtres. Les puces et les listes restent donc synchronisées.
- Chaque carte EXIF affiche sa couverture réelle, par exemple « Renseigné pour N des M photos analysées (x %) ». Elle couvre les objectifs, l'ISO, les focales, les ouvertures, les vitesses et les dimensions. Aucune valeur n'est estimée.

### Doublons
- Un filtre par niveau de ressemblance.
- Une planche-contact (jusqu'à 6 images numérotées) quand un groupe est sélectionné.
- Une comparaison directe des deux premières images du groupe ou des deux images sélectionnées.
- Un bouton « Afficher le groupe dans la grille ».
- Le rappel « iphotor ne supprime jamais de fichier ».

### Chronologie
- Les tuiles d'année et de mois affichent aussi le nombre de jours de prise de vue (« 312 photos · 14 jours »).
- Aux niveaux mois et jours :
  - les boutons ‹ › mènent à la période voisine qui contient des photos, y compris d'une année à l'autre ; une infobulle nomme la période visée ;
  - le bouton « Voir les N photos » ouvre toute l'année ou tout le mois dans la grille, sans descendre jusqu'au jour.
- La partie hors interface est dans `iphotorlib/timeline.py` : `active_days` et `adjacent`.

### Recherche avancée
- La fenêtre suit le nouveau modèle.
- La présentation des critères (groupes ET/OU) est reportée à l'étape 2, comme prévu au plan.

## 4. Carte en haute densité et cache des tuiles
- Nouvelle option « Tuiles nettes sur écran haute densité » dans Réglages › Carte, active à partir d'une échelle de 150 %.
- Avec cette option, chaque tuile affichée est composée des 4 tuiles du zoom suivant (512 px), puis ramenée à la taille d'affichage. Les tuiles ne sont donc plus agrandies et floues.
- Tant que les tuiles du zoom suivant ne sont pas arrivées, la tuile agrandie sert d'attente.
- L'option est désactivée par défaut, parce qu'elle télécharge 4 fois plus de tuiles par zone. Elle s'applique aussi à une carte déjà ouverte.
- Réglages › Carte affiche aussi la taille du cache des tuiles (nombre de tuiles, octets) et un bouton « Vider le cache des tuiles… » avec confirmation.
- Le vidage ne touche qu'au dossier `tuiles` du cache d'iphotor. Un garde-fou vérifie le nom du dossier et son appartenance à `CACHE_DIR`.

## 5. Garanties
- Aucune écriture dans les sources consultées.
- Aucune nouvelle dépendance.
- Aucune suppression de photo.
- La seule suppression ajoutée concerne les tuiles du cache d'iphotor, sur demande explicite.

## 6. Ce qui reste
- Vérification par l'interface (suites GUI, banc de fermeture, mesures `perf_gui.py`) : reportée à la fin, comme décidé. Voir `VALIDATION_GUI.md`.
- Archive Windows : aucune annonce tant que la CI n'a pas construit et essayé l'exécutable.
- Captures avant / après : à faire avec les tests d'interface. Aucune capture n'a été fabriquée.
