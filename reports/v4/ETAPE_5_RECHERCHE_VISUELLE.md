# V4 — Étape 5 : recherche visuelle locale (module E)

Date : 24/12/2026. Paquet d'essai prévu : `3.0.0+v4etape5`. Rien n'est commité tant que l'étape n'est pas
validée.

## 1. Ce qui a été fait

La recherche visuelle retrouve des photos qui se ressemblent sans connaître leur nom, leur date ou leur
lieu. Elle est **entièrement locale et facultative** : désactivée par défaut, sans effet sur le démarrage,
et sans aucune transmission de photo ou d'empreinte.

| Exigence du cahier des charges | Réalisation |
|---|---|
| Embeddings et moteur de similarité local | Vecteurs unitaires, similarité cosinus ; numpy si présent, sinon Python pur |
| Sans API externe, hors ligne, sans GPU | Calcul sur le processeur ; seul le modèle DINOv2 est téléchargé, une fois, sur demande |
| Facultatif, démarrage non ralenti | Réglage *Activer la recherche visuelle* (désactivé par défaut) ; `numpy` et `onnxruntime` importés seulement à l'usage |
| Indexation distincte de l'index photographique | Fichier `visuel.sqlite3` à part, dans le cache d'iphotor |
| Arrière-plan, progressif, interruptible, reprise | Fil à part ; enregistrement par paquets de 40 ; *Arrêter* ; reprise sans recalcul |
| Nouvelles images, réindexation | Signature du fichier (taille et date) comparée ; *Tout réindexer* |
| Fichiers indisponibles, formats non pris en charge | Enregistrés comme échecs, avec leur motif ; *Voir les photos non analysées* |
| Recherche depuis une photo | *Photo sélectionnée*, ou clic droit › *Photos ressemblantes…* |
| Recherche depuis une image externe | *Image sur le disque…* : lue, jamais importée ni ajoutée à l'index |
| Nombre de résultats, exclure la source | 12, 24, 48 ou 96 résultats ; case *Exclure la photo source* |
| Indicateur de similarité compréhensible | Pourcentage et appréciation (*identique ou presque*, *très proche*, *proche*, *ressemblance*, *lointaine*) |
| Page dédiée, état, progression, arrêt | Fenêtre Photo Library Studio *Recherche visuelle* |
| Supprimer l'index seul | *Supprimer l'index visuel…* : efface ce seul fichier, aucune photo |
| Explication du fonctionnement local | Encadré *Fonctionnement* de la page, guide |

## 2. Architecture

- **`iphotorlib/visuel.py`** (sans Tk) :
  - empreinte de niveau 1 ;
  - classe `Dino` (niveau 2) et `Embedder` ;
  - `install_model`, téléchargement vérifié ;
  - `VisualIndex`, la base SQLite ;
  - `build`, l'indexation reprenable ;
  - `search`, qui renvoie un `Result` ;
  - `similarity`.
- **`iphotor.py`** :
  - fenêtre `VisualWindow` ;
  - méthodes de l'application `open_visual`, `visual_similar`, `visual_index`, `visual_index_start` (un seul travail à la fois, dans un fil) et `visual_search` (dans un fil) ;
  - réglages `visual_enabled` et `visual_model` ;
  - entrée du menu *Outils*, lanceur `run:visual` (groupe *ANALYSE*), entrée du menu contextuel des photos.
- **`iphotorlib/deps.py`** : `numpy` et `onnxruntime` apparaissent comme facultatifs dans le diagnostic. Ils sont détectés sans être importés.
- **Lecture des photos** :
  - la vignette de 400 px du cache d'iphotor si elle existe, sinon le fichier affiché ;
  - ouverture en lecture seule et décodage réduit (`load_pil_image`, qui gère aussi le HEIC et le RAW) ;
  - la signature de changement est celle du fichier de la photo.
- **Base `visuel.sqlite3`** : tables `vectors(key, model, sig, dim, vec, updated)` et `failures(key, model, sig, reason)`, schéma versionné par `PRAGMA user_version`. Chaque modèle a ses vecteurs : on peut passer de l'un à l'autre sans rien perdre. Le chemin est contrôlé par `assert_outside`.

### Modèle de niveau 1 : empreinte visuelle intégrée
Vecteur de 153 valeurs, calculé avec Pillow seul :
- disposition des couleurs (4 × 4 cases, YCbCr centré) ;
- histogramme teinte × saturation × luminosité (8 × 3 × 3, racine carrée) ;
- orientation des contours (8 directions sur 2 × 2 zones, plus la densité de contours).

Chaque bloc est normalisé et pondéré.

### Modèle de niveau 2 : DINOv2
| | |
|---|---|
| Modèle | DINOv2 ViT-S/14 (Meta AI), `facebook/dinov2-small` |
| Licence | **Apache 2.0** (fiche du modèle : `license: apache-2.0`) |
| Fichier | `onnx/model_int8.onnx` de `onnx-community/dinov2-small` (conversion ONNX, quantification int8) |
| Adresse | `https://huggingface.co/onnx-community/dinov2-small/resolve/main/onnx/model_int8.onnx` |
| Taille, empreinte | 24 446 700 octets, SHA-256 `dfce54a839b491f395c516350ebb4a78f947e9170a6beac0f2bc5638e0f09d61`, vérifiés avant installation |
| Emplacement | `~/.cache/photoexplorer_iphoto/modeles/dinov2-small-int8.onnx` |
| Prétraitement | Côté court ramené à 256 px (bicubique), recadrage central 224 × 224, normalisation ImageNet (`preprocessor_config.json` du modèle) |
| Vecteur | Jeton de classe de `last_hidden_state`, normalisé : 384 valeurs |
| Exécution | `onnxruntime`, `CPUExecutionProvider`, la moitié des cœurs (4 au plus) |

**Choix de la version int8.** Elle est 3,6 fois plus petite que la version fp32 (88,5 Mo) et plus rapide sur cette machine : 155 ms contre 283 ms par image en mesure brute. La qualité est la même sur le jeu de test.

**Choix du jeton de classe seul.** Sur le jeu de test, la moyenne des autres jetons, ou leur concaténation avec le jeton de classe, ne retrouvent pas plus de variantes (25/32 dans les trois cas). Le jeton seul donne un vecteur deux fois plus petit.

### Pourcentage de similarité
Le pourcentage est relatif à la source. 100 % correspond à une image identique ; 0 % à une photo aussi éloignée que la photo médiane de la source par rapport à la requête : `(score − médiane) / (1 − médiane)`.

Un seuil fixe trompait : avec DINOv2, des images générées sans rapport obtenaient plus de 90 %, et ce seuil n'aurait pas tenu non plus sur de vraies photos. « Identique ou presque » s'applique à partir d'un cosinus de 0,985 (empreinte) ou 0,97 (DINOv2).

## 3. Jeu de démonstration (`tests/demo_visuel.py`)
Toutes les images sont **générées par le script** : domaine public, aucune photo réelle ni photo de l'utilisateur.
- **Familles de scènes** : 6 (collines, mer, ville, forêt, nuit, fleurs), avec 6 images différentes chacune.
- **Formats et tailles** : JPEG, PNG, WEBP, TIFF et BMP, en paysage, portrait et carré, de 240 à 1024 px.
- **Variantes** de 4 images de base, soit 32 en tout :
  - copie exacte en PNG, copie en WEBP ;
  - réduction à 240 px, recompression JPEG très forte (qualité 12) ;
  - recadrage à 80 %, miroir, luminosité +25 %, rotation de 4°.
- **Fichier tronqué** (`abime.jpg`) pour vérifier la gestion des échecs.

## 4. Pertinence (jeu de démonstration, 70 fichiers)

| Mesure | Empreinte intégrée | DINOv2 |
|---|---|---|
| Copie exacte jugée « identique ou presque » | 4 / 4 | 3 / 4 |
| Variantes parmi les 8 premiers résultats | 28 / 32 | 25 / 32 |
| Même famille de scène parmi les 5 premiers (variantes exclues) | 98,9 % | 99,5 % |
| Variantes manquées | les 3 éclaircies, 1 rotation | 2 recadrages, 2 recompressions fortes, 2 rotations, 1 réduction |

Les variantes manquées sont dépassées par d'autres images de la même famille, très proches puisque générées par le même procédé. La copie que DINOv2 ne juge pas identique (`mer-2`, cosinus 0,967) vient de la compression JPEG de l'original : ses fines lignes de vagues ont des défauts que la copie PNG n'a pas.

**Limite du jeu.** Des scènes générées sont bien plus simples que de vraies photos. Les chiffres valent pour ce jeu et ne promettent rien sur une photothèque réelle. En particulier, la reconnaissance du sujet par DINOv2 (animal, intérieur, visage…) n'est pas mesurée ici.

## 5. Performances (`tests/mesure_visuel.py`)
Machine de mesure : 16 processeurs, Debian 13, Python 3.13. Jeu : 500 images JPEG de 1024 × 683, générées. Chaque modèle est mesuré dans son propre processus.

| | Empreinte intégrée | DINOv2 (int8) |
|---|---|---|
| Indexation de 500 images | 6,2 s, soit 12 ms par image | 51,4 s, soit 103 ms par image |
| Temps processeur | 5,6 s (0,9 cœur) | 126 s (2,5 cœurs en moyenne) |
| Mémoire au départ, puis au plus haut | 29 Mo, puis 41 Mo | 29 Mo, puis 139 Mo |
| Chargement du modèle | — | 0,3 s |
| Seconde passe (rien n'a changé) | 0,0 s, les 500 réutilisées | 0,0 s, les 500 réutilisées |
| Taille de l'index | 0,38 Mo (1,2 ko par photo) | 1,06 Mo (2,1 ko par photo) |
| Recherche dans les 500 | 0,4 ms | 0,5 ms |

Recherche dans **100 000** vecteurs aléatoires :

| | 153 valeurs (empreinte) | 384 valeurs (DINOv2) |
|---|---|---|
| Avec numpy | 23 ms (61 Mo en mémoire) | 38 ms (154 Mo) |
| Python pur, sans numpy | 0,56 s | 0,75 s |

Dans l'application, sur la bibliothèque de démonstration (147 photos) :
- l'empreinte indexe tout en environ 1 s ;
- DINOv2 indexe tout en 7 à 21 s selon la charge de la machine ;
- l'interface reste utilisable pendant l'indexation.

Extrapolation : pour 100 000 photos, l'empreinte prendrait environ 20 minutes et DINOv2 environ 3 heures, sans compter la lecture des fichiers. Les deux s'interrompent et reprennent.

## 6. Absence de trafic réseau
Trois vérifications :
1. **Sondes** : pendant les mesures et dans `test_visuel.py`, les fonctions réseau de Python (`socket.connect`, `connect_ex`, `sendto`, `create_connection`, `getaddrinfo`) sont remplacées par des sondes qui comptent et refusent chaque appel. Résultat : **0 appel**, pour l'indexation comme pour la recherche, avec les deux modèles.
2. **Espace de noms sans réseau** : les mesures et le parcours complet de l'application ont tourné sous `unshare -rn`, dans un espace qui n'a que l'interface `lo`, désactivée. Une requête vers huggingface.co y échoue (« Temporary failure in name resolution »). Le parcours complet comprend :
   - l'activation ;
   - l'indexation avec l'empreinte, l'arrêt puis la reprise ;
   - la recherche depuis une photo, puis depuis une image du disque ;
   - l'indexation et la recherche avec DINOv2 ;
   - la suppression de l'index.

   Tout a fonctionné à l'identique.
3. **Code** : le seul accès réseau du module est `install_model`, appelé uniquement par le bouton *Télécharger le modèle…*, après confirmation. Il n'envoie qu'une requête GET vers l'adresse du modèle, avec l'en-tête `User-Agent` d'iphotor, et ne transmet aucune donnée.

## 7. Lecture seule
- Avant et après le parcours complet, les sources de démonstration (bibliothèque et dossier) ont la même empreinte : SHA-256, taille et date de chaque fichier.
- `test_visuel.py` vérifie qu'indexer ne modifie aucun fichier, que l'image externe n'est ni modifiée ni ajoutée à l'index, et que supprimer l'index ne touche à aucune image.

## 8. Tests
- **`tests/test_visuel.py`** : 12 tests, ajoutés à `run_tests.sh` et au flux Windows. Ils couvrent :
  - l'empreinte : stable, unitaire, sur tous les formats ;
  - le pourcentage lisible ;
  - la lecture seule ;
  - l'arrêt et la reprise, un fichier modifié recalculé, un fichier disparu signalé, la réindexation ;
  - la suppression de l'index seul ;
  - la pertinence et le classement ;
  - les mêmes résultats avec numpy et en Python pur ;
  - l'image externe ;
  - l'absence d'appel réseau ;
  - le refus d'un modèle à l'empreinte SHA-256 fausse ;
  - la pertinence de DINOv2, testée seulement si le modèle est présent (`IPHOTOR_VISUEL_MODELES`).
- **Résultats** : `test_visuel` OK, 12 tests, dont DINOv2 avec le modèle présent ; sans le modèle, 11 OK et 1 test sauté. `test_design` et `test_lib` OK.

## 8 bis. Ajout de l'étape 7 : variante uint8 pour l'onnxruntime de Debian

Le modèle int8 décrit ici ne s'ouvre pas avec `python3-onnxruntime` 1.21 de Debian (`ConvInteger(10)` non implémenté). Depuis l'étape 7, `visuel.py` connaît deux variantes du même modèle : int8 (préférée) et uint8 (secours, SHA-256 vérifiée, index `dinov2-u8` séparé). Le détail est dans `ANOMALIES_RESTANTES.md` (A28) et dans `DEPENDANCES_ET_LICENCES.md` § 5. Les mesures de ce rapport sont celles de l'int8, avec onnxruntime 1.24.3.

**Retour de l'auteur (25/12)** : sur sa photothèque de 83 000 photos, l'empreinte intégrée lui paraît « très très approximative ». Il indexe avec DINOv2 pour comparer.

## 9. Reste à faire, limites
- **Interface** : à essayer avec le paquet. J'ai seulement piloté la page par script, sans regarder l'écran (la capture d'image est refusée sous Wayland). Points à vérifier :
  - la disposition de la page, en thème clair et en thème sombre ;
  - la progression pendant une longue indexation ;
  - le menu contextuel *Photos ressemblantes…* ;
  - la sélection d'une image sur le disque.
- **Windows** : l'archive n'embarque ni numpy ni onnxruntime. Seule l'empreinte intégrée y est disponible, avec la recherche en Python pur (environ 0,6 s pour 100 000 photos). DINOv2 sous Windows reste à essayer.
- **Ce que la recherche ne fait pas** :
  - pas de recherche par mots (« chat », « plage ») : il faudrait un modèle texte-image de type CLIP, écarté par la décision sur les dépendances ;
  - l'empreinte intégrée ne reconnaît pas le sujet et réagit à un fort changement de luminosité ;
  - DINOv2 est sensible aux recadrages forts et aux rotations.
- **Grandes bibliothèques** : la recherche charge tous les vecteurs de la source en mémoire (154 Mo pour 100 000 photos avec DINOv2). Un index approché n'a pas semblé nécessaire à cette taille.
