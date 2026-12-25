# Captures avant / après — iphotor V4

Date : 25/12/2026 (étape 7).

## Méthode

Toutes les images sont des **captures réelles**. Aucune n'est retouchée ni composée.

- **Application** : la vraie application, lancée par `tests/gui_harness.py`. Le profil est isolé, et la photothèque de démonstration est générée par `tests/fixtures.py` : aucune photo personnelle.
- **Écran** : un écran X virtuel Xephyr de la taille exacte demandée. Une taille différente est refusée.
- **Carte** : hors ligne, aucune tuile téléchargée.
- **Thèmes** : chaque écran existe en clair et en sombre (`_clair`, `_sombre`).

Deux séries :

| Série | Code | Outil |
|---|---|---|
| **avant** | étiquette `v3.0.0`, extraite par `git archive` dans un dossier temporaire | `reports/v3/outils/capturer_v3.py`, l'outil de la V3, sans modification |
| **après** | 4.0.0, code de l'étape 7 | `reports/v4/outils/capturer_v4.py` : les écrans 01 à 10 de la V3, dans le même ordre, plus les écrans 11 à 16 des espaces V4 |

Pour refaire une série :

```bash
Xephyr :40 -screen 1920x1080 -ac -br -noreset &
DISPLAY=:40 python3 reports/v4/outils/capturer_v4.py reports/v4/captures/apres/1920x1080 1920x1080
```

Pour l'échelle HiDPI, ajouter `IPHOTOR_SCALE=1.5` dans l'environnement. Pour la série « avant », extraire l'étiquette (`git archive v3.0.0 | tar -x -C <dossier>`), puis lancer dans ce dossier, sur le même écran :

```bash
IPHOTOR_V3_CAPTURE=1 python3 reports/v3/outils/capturer_v3.py <sortie> 1920x1080
```

## Séries produites

| Dossier | Images | Erreurs |
|---|---|---|
| `captures/avant/1366x768` | 20 (écrans 01 à 10 × 2 thèmes) | 0 |
| `captures/avant/1920x1080` | 20 | 0 |
| `captures/apres/1366x768` | 32 (01 à 16 × 2 thèmes) | 0 |
| `captures/apres/1920x1080` | 32 | 0 |
| `captures/avant/1920x1080-echelle150` | 20 (écran HiDPI simulé : `IPHOTOR_SCALE=1.5`) | 0 |
| `captures/apres/1920x1080-echelle150` | 32 | 0 |

Total : **156 images**. Les trois séries « après » ont été refaites en dernier, après la correction
des onglets en thème sombre (A34, vue sur la première série). Elles montrent donc le code final.

## Écrans

| N° | Écran | Avant (3.0.0) | Après (4.0.0) |
|---|---|---|---|
| 01 | écran principal, *Toutes les photos* | ✔ | ✔ : groupes ANALYSE, CARTOGRAPHIE et PUBLICATION complétés |
| 02 | accueil | ✔ | ✔ |
| 03 | visionneuse | ✔ | ✔ |
| 04 | carte | ✔ | ✔ : choix *Classer par : Lieux / Journées* |
| 05 | statistiques | ✔ | ✔ : barre de filtres Année / Appareil / Format / Lieu (étape 1) ; « Avec objectif connu » passe de 0 % à 80 % grâce au schéma 3 des métadonnées |
| 06 | recherche avancée | ✔ | ✔ : compte en direct, « Ajouter un groupe » |
| 07 | mode dossier | ✔ | ✔ |
| 08 | mode Collections | ✔ | ✔ |
| 09 | sélection d'une page | ✔ | ✔ |
| 10 | panneau latéral réduit | ✔ | ✔ |
| 11 | collection intelligente : groupe OU dans un ET, compte en direct | — | ✔ (V4, A) |
| 12 | explorateur EXIF : appareils, couverture des champs, évolution par année | — | ✔ (V4, B) |
| 13 | carnets de voyages : journées, distances, contenu du carnet | — | ✔ (V4, C) |
| 14 | carte par journées : itinéraire d'une journée, bande de photos, *Créer le carnet…* | — | ✔ (V4, C et D) |
| 15 | catalogues : photos, modèle, champs, options | — | ✔ (V4, D) |
| 16 | recherche visuelle : 24 photos les plus proches, avec leur pourcentage (empreinte intégrée) | — | ✔ (V4, E) |

## Ce que les captures montrent, et ne montrent pas

- **Contrôle à l'œil** : j'ai regardé les écrans 05 (paire avant / après), 04 (paire), 11 à 16 en clair, 16 en sombre, 01 avant / après en HiDPI, 13 et 15 en HiDPI sombre, et les onglets de l'écran 15 dans les deux thèmes après la correction A34.
  - Les textes sont lisibles, sans chevauchement, et les fenêtres remplissent l'écran.
  - Les données affichées sont celles de la démonstration : 147 photos, 4 appareils, 5 journées de voyage.
- **Statistiques à 1366 × 768** : la barre de filtres décale le graphique « Photos par année ». La barre de 2010, courte, sort alors du cadre visible. Elle apparaît après défilement, et dans la série 1920 × 1080. Ce n'est pas une donnée perdue.
- **Cartes** : sans fond, puisque la carte est hors ligne pendant les captures.
- **Recherche visuelle** : les captures utilisent l'empreinte intégrée. DINOv2 n'est pas capturé : le modèle n'est pas fourni avec le dépôt, et l'outil de capture ne télécharge rien.
- **Écrans non couverts** : la page d'une photo (pages ODT, une photo par page), les fenêtres d'export et d'aperçu PDF, la comparaison EXIF, le dialogue de téléchargement du modèle.
- **Windows** : aucune capture, faute de machine. L'archive Windows n'a pas été fabriquée à cette étape (voir `ANOMALIES_RESTANTES.md`).

Les images de `docs/captures/` (README, guide) datent de la 2.x et ne sont **pas** remplacées automatiquement. La série « après » est disponible pour cela, si l'auteur le souhaite.
