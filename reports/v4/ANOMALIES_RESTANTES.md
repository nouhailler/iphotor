# Anomalies restantes et limites connues — iphotor 4.0.0

Date : 25/12/2026 (étape 7). Ce document recense ce qui **n'est pas réglé** à la sortie de la V4.

Aucune de ces anomalies ne touche à la règle de lecture seule. Toutes les vérifications de non-modification des sources réussissent.

## 1. Anomalies corrigées à l'étape 7

| N° | Problème | Correction | Preuve |
|---|---|---|---|
| A26 | `test_gui_v2` se bloquait après « B7 » : il attendait un dialogue « Album intelligent », renommé « Collection intelligente » à l'étape 2. C'est la cause de l'arrêt de la CI Windows au bout de 40 minutes (exécutions du 24/12 et du 25/12 : dernier contrôle « B7 », puis plus rien pendant 38 minutes). | Le test attend le nouveau titre. `on_modal` (banc d'essai) ne bloque plus : si le dialogue attendu n'arrive pas, il enregistre un **échec** et ferme le dialogue modal ouvert à la place. Aucune vérification n'a été retirée. | `test_gui_v2` : 67/67 en 40 s au lieu de 1 800 s puis arrêt. Sous Windows (CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`)) : plus de blocage, 66/67 (voir A36) |
| A27 | CI Windows : une suite d'interface bloquée consommait toute la limite du travail, et l'exécutable n'était jamais fabriqué (A5 jamais confirmé). | `windows.yml` : fabrication et essai de l'exécutable **avant** les tests d'interface ; limite de 25 minutes propre aux tests d'interface ; limite du travail portée à 60 minutes. L'archive n'est jointe à une release que si tous les tests réussissent. | CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`) : exécutable fabriqué et essayé (diagnostic, indexation de la démo), archive de 28 Mo produite ; les six suites d'interface ont ensuite tourné en 5 minutes |
| A28 | DINOv2 (modèle int8) ne se charge pas avec l'onnxruntime 1.21 de Debian : `NOT_IMPLEMENTED ConvInteger(10)`. | Deux variantes du même modèle : int8 (préférée) et uint8, choisie automatiquement quand int8 ne s'ouvre pas. Chacune a son empreinte SHA-256 et sa clé d'index (`dinov2`, `dinov2-u8`) : leurs vecteurs ne se mélangent pas (cosinus médian de 0,984 entre les deux). | `test_visuel` 13/13 avec onnxruntime 1.21 (Debian) et 1.24.3 (pip) ; `test_variante_compatible` |
| A32 | Statistiques, thème sombre : la légende disait « partie foncée : photos géolocalisées », alors que cette partie (couleur secondaire) est plus claire que la barre en thème sombre. Déjà présent en 3.0.0 (captures « avant »). | « partie grise : photos géolocalisées », juste dans les deux thèmes. | relu dans le code ; texte non vérifié par un test |
| A34 | Onglets (`ttk.Notebook` des fenêtres Catalogues et Nuages) jamais stylés par le thème : en thème sombre, onglets gris clair de Tk avec un texte blanc, presque illisibles. Vu sur les captures de l'étape 7. | Styles `TNotebook` et `TNotebook.Tab` ajoutés au thème, avec ses couleurs existantes (pied, panneau, texte, texte atténué) ; aucun nouveau design system. | captures « après » refaites (écran 15, thème sombre) |
| A36 | Windows, `test_gui_v2` D3 (disque externe débranché) : la visionneuse affichait la vraie photo au lieu de la vignette conservée. La photothèque de démonstration générée sous Windows enregistre des chemins séparés par « \ », et `to_linux` ne rattachait à l'emplacement réel de la bibliothèque que les chemins continuant par « / » (cas des vraies photothèques Apple). La copie « sur disque externe » lisait donc les fichiers de la démo d'origine, restée en place. | `to_linux` accepte aussi « \ » après la racine enregistrée ; `set_mac_root` retire un « \ » final. Rien ne change pour les chemins « / ». | `test_core` : nouveau `test_rattachement` ; suite complète sous Linux sans régression. Sous Windows : CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`), `test_gui_v2` 67/67 et toutes les autres suites réussies |
| A29 | `tests/perf_gui.py` attendait toujours 60 s puis 30 s : il supposait la pagination par 100, alors que le défilement continu est réglé par défaut depuis la 2.15. C'est la même cause qu'A12 en V3. | La mesure force la pagination, comme `regression_gui`. | mesures du § 4 de `TESTS_FINAL.md` |

## 2. Anomalies ouvertes

| N° | Gravité | Problème | Contournement, piste |
|---|---|---|---|
| A5 | moyenne | **Archive Windows** : fabriquée et essayée automatiquement pour la première fois par la CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`) ; le correctif de `build_windows.py` (étape 1) est donc confirmé. La CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) réussit **entièrement**, tests d'interface compris (après A36). Reste : l'archive n'a jamais été essayée à la main. | Non jointe à la release 4.0.0 (décision de l'auteur, 25/12) : l'étape « Joindre l'archive » de la CI ne s'exécute que si la variable de dépôt `JOINDRE_ARCHIVE_WINDOWS` vaut `oui`. Sous Windows : `py iphotor.py`, avec Pillow. |
| A35 | basse | `test_gui_v2` sous Linux échoue parfois sur un contrôle : 2 exécutions sur 8 le 25/12 (une fois B0, la barre d'état montrait le survol d'une vignette par le pointeur de Xephyr ; une fois « aucune erreur Tk », un `TypeError` dans le `<Configure>` du pied de `StudioWindow`, appelé sans argument). Les 6 autres exécutions, avec et sans le correctif A36, font 67/67. Cause non trouvée. | Relancer la suite. Piste : origine de l'appel sans événement du `<Configure>`. |
| A37 | basse | `tests/run_tests.sh` renvoie le code 0 même quand une suite échoue : chaque suite est filtrée par `grep`, dont seul le code compte. | Lire la sortie (lignes « ÉCHEC », « FAILED », « RÉSULTAT »). La CI Windows, elle, contrôle le code de chaque suite (A25). |
| A30 | basse | Avec l'onnxruntime 1.21 de Debian, chaque ouverture du modèle écrit environ 570 lignes « Schema error: Trying to register schema… » sur la sortie d'erreur. C'est un défaut du paquet Debian, sans effet sur les résultats. | Invisible depuis le menu des applications. Visible seulement si iphotor est lancé depuis un terminal. |
| A31 | basse | Un index DINOv2 construit avec la variante int8 (onnxruntime de pip) n'est pas réutilisé avec la variante uint8 (onnxruntime de Debian), et inversement. | Voulu, car les vecteurs diffèrent légèrement. Si l'on change d'onnxruntime, il faut réindexer. L'index existant reste sur le disque. |
| A9 | basse | Les captures de `docs/captures/` (README, guide) et le tutoriel vidéo datent de la 2.x. | Une série réelle de la 4.0.0 existe dans `reports/v4/captures/apres/`. Le remplacement est à décider par l'auteur. |
| A33 | basse | Collections intelligentes : le trait d'accent d'un groupe garde la couleur de l'ancien thème si l'on change de thème alors que la fenêtre est ouverte. | Rouvrir la fenêtre. |

## 3. Limites connues (choix ou contraintes, pas des défauts)

### Recherche visuelle
- **Empreinte intégrée** : elle compare couleurs, disposition et contours. Elle ne reconnaît pas le sujet. Sur une vraie photothèque, l'auteur la juge « très très approximative » (essai du 25/12, 83 000 photos). Ses bons chiffres ne valent que pour le jeu de démonstration, fait d'images générées.
- **DINOv2** : il faut numpy, onnxruntime et un téléchargement unique de 24 Mo. Sa pertinence sur une vraie photothèque n'est **pas mesurée**. L'auteur indexe ses 83 000 photos pour en juger. Il est sensible aux recadrages forts et aux rotations.
- **Pas de recherche par mots** (« chat », « plage ») : elle demanderait un modèle texte-image de type CLIP, écarté par la décision sur les dépendances.
- **Temps d'indexation** : pour 100 000 photos, environ 20 minutes avec l'empreinte et environ 3 heures avec DINOv2 (extrapolation). L'indexation s'interrompt et reprend.
- **Windows** : l'archive n'embarquera ni numpy ni onnxruntime. Seule l'empreinte intégrée y sera disponible.

### Documents (carnets, catalogues)
- **Cartes** : elles n'utilisent que les tuiles déjà en cache. Pour un fond complet, il faut parcourir la zone dans la carte d'iphotor avant l'export.
- **PDF** : il faut LibreOffice (`soffice`). Sans lui, les formats HTML, ODT et DOCX restent disponibles. Sous Windows, la recherche de LibreOffice n'a pas été essayée.
- **Pages ODT et DOCX** : un DOCX relu par LibreOffice peut compter une page de plus que le PDF, qui est tiré de l'ODT (marges des tableaux Word).
- **Informations figées** : les informations d'un catalogue sont copiées à l'ajout des photos. Une analyse faite après coup ne les met pas à jour : il faut retirer puis rajouter les photos.
- **Ordre des photos** : *Plus tôt / Plus tard* agit dans une journée. La date de prise de vue fixe le jour.

### Dates et fuseaux horaires
- Les dates EXIF sont en heure locale de l'appareil. La plage horaire de la carte et les journées d'un voyage qui traverse des fuseaux peuvent donc être décalées.

### Collections et explorateur EXIF
- **Nouveaux champs** : sur une photothèque analysée avant la V4, flash, programme et fabricant d'objectif n'apparaissent qu'après une nouvelle analyse. Elle ne relit que les photos concernées.

### Performances
- **Doublons** : le calcul croît plus que linéairement (5,6 s à 100 000 photos). Il tourne dans un thread avec sa progression ; une indexation par bandes d'empreinte reste possible.
- **Mémoire de la recherche visuelle** : tous les vecteurs de la source sont chargés, soit 154 Mo pour 100 000 photos avec DINOv2.

## 4. Non vérifié à cette étape

- L'archive Windows à la main : la CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) la fabrique, l'essaie et réussit toutes les suites, mais personne ne l'a encore lancée sur un vrai poste Windows.
- Le paquet Debian 4.0.0 installé : il n'est pas encore fabriqué et attend l'accord de l'auteur.
- DINOv2 sous Windows, LibreOffice sous Windows.
- La pertinence de DINOv2 sur une photothèque réelle : c'est l'essai en cours chez l'auteur.
