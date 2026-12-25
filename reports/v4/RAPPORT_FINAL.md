# Rapport final — iphotor V4 « espaces photographiques » (4.0.0)

Date : 25/12/2026. Étapes 0 à 7 du cahier des charges (`CAHIER_DES_CHARGES_V4.md`), menées du 24 au 25/12/2026. L'auteur a validé chaque étape avant la suivante.

| Document | Contenu |
|---|---|
| `MATRICE_FINALE.md` | état réel de chaque fonction, avec la preuve |
| `TESTS_FINAL.md` | toutes les exécutions du 25/12, chiffres compris |
| `ANOMALIES_RESTANTES.md` | anomalies corrigées, ouvertes, limites |
| `CAPTURES_AVANT_APRES.md` | 156 captures réelles, 3.0.0 et 4.0.0 |
| `exemples/` | documents réellement exportés (carnet et catalogues, 4 formats) |

## 1. Ce qui a été livré

| Étape | Commit | Contenu |
|---|---|---|
| 0 | `566cfda` | audit, architecture cible, plan, matrice de départ |
| 1 | `f74bfa6` | stabilisation de la V3 : `StudioWindow`, statistiques, doublons, chronologie, carte HiDPI, cache des tuiles, A5, A6, A19, A23 à A25 |
| 2 | `be61e53` | collections intelligentes (groupes, lieux, zone GPS, compte en direct, duplication) ; explorateur EXIF |
| 3 | `19940e7` | carnets de voyages et moteur de documents (HTML, ODT, DOCX, PDF) |
| 4 | `3f151d6` | catalogues (6 modèles), carte par journées, plage horaire, carnet depuis la carte, une photo par page |
| 5 | `4b98afa` | recherche visuelle locale (empreinte intégrée, DINOv2 facultatif) |
| 6 | `25ccde2` | licence MIT, documentation, dépendances et licences tierces |
| 7 | non commité | audit final, corrections (A26 à A29, A32), variante DINOv2 uint8, `test_gui_v4`, captures, rapports, version 4.0.0 |

## 2. Fonctionnalités terminées et testées

Un test automatique a réussi le 25/12/2026, et souvent l'auteur les a aussi essayées. Le détail est dans `MATRICE_FINALE.md`.

- **Stabilisation de la V3**
  - fenêtres secondaires sur un modèle commun ;
  - statistiques à filtres visibles ;
  - doublons côte à côte ;
  - chronologie navigable ;
  - tuiles nettes en HiDPI ;
  - cache des tuiles visible et vidable ;
  - aucune erreur Tk à la fermeture (A19) ;
  - dessin de la grille mesuré (A22).
- **Collections intelligentes**
  - critères ET / OU et groupes imbriqués ;
  - lieux (pays, région, ville), zone GPS, flash, programme, fabricant d'objectif ;
  - compte en direct, exact (comparé à une requête SQL directe) ;
  - mise à jour à l'ouverture, duplication ;
  - migration sans perte des collections antérieures.
- **Explorateur EXIF**
  - 9 champs, couverture réelle de chaque champ, évolution par année ;
  - comparaison de deux valeurs ;
  - passage aux photos dans la grille.
- **Carnets de voyages**
  - journées, arrêts, distances, photos sans GPS ;
  - textes, légendes, ordre, exclusion ;
  - création depuis la sélection, une vue ou la carte (journées, plage horaire) ;
  - exports HTML autonome, ODT et DOCX éditables, PDF ;
  - copies sans métadonnées.
- **Catalogues**
  - 6 modèles, 13 champs jamais inventés ;
  - couverture, colonnes, orientation, pied, numérotation ;
  - réordonner, exclure, légendes propres ;
  - 4 formats hors ligne ;
  - photo introuvable signalée.
- **Recherche visuelle**
  - facultative, locale, sans aucun appel réseau ;
  - index séparé, interrompu puis repris sans recalcul ;
  - recherche depuis une photo ou une image du disque ;
  - suppression de l'index seul ;
  - modèle téléchargé vérifié par SHA-256 ;
  - DINOv2 avec l'onnxruntime de pip **et** celui de Debian (variante uint8 automatique).
- **Licence** : texte MIT identique au texte officiel, titulaire `contact@swinux.ch` tel que demandé, README, paquet Debian (DEP-5), licences tierces documentées.
- **Lecture seule** : vérifiée par empreinte de chaque fichier des sources dans toutes les suites d'interface. Aucune différence.

## 3. Fonctionnalités implémentées mais non testées

- **Aperçu** avant génération, pour les carnets et les catalogues : la fenêtre ouverte n'est pas contrôlée automatiquement. Le document qu'elle montre est, lui, testé.
- **Archive Windows** : fabriquée et essayée automatiquement par la CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`), qui a ensuite échoué sur un contrôle d'interface propre à la photothèque de démonstration sous Windows (A36, corrigé). La CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) réussit entièrement. Jamais essayée à la main : non jointe à la release 4.0.0.
- **Recherche de LibreOffice sous Windows** : écrite (`Program Files`), jamais essayée.

## 4. Fonctionnalités partielles

- **Recherche visuelle sur une vraie photothèque.**
  - L'empreinte intégrée réussit sur le jeu généré : 98,9 % de la même famille de scène parmi les 5 premiers résultats.
  - L'auteur la juge pourtant « très très approximative » sur sa photothèque de 83 000 photos.
  - La pertinence réelle de DINOv2 n'est pas mesurée ; l'auteur l'indexe en ce moment.
  - Le cahier des charges demande des résultats pertinents « sur le jeu de test » : c'est atteint. Sur des photos réelles, c'est une limite, pas une garantie.
- **Cartes des documents** : seulement les tuiles déjà en cache, par choix (aucun téléchargement pendant un export).
- **Aperçu fidèle des catalogues** : l'aperçu est le PDF final, mais un DOCX relu par LibreOffice peut compter une page de plus.
- **Informations des catalogues** : copiées à l'ajout, non mises à jour par une analyse faite après coup.

## 5. Fonctionnalités reportées ou écartées

- **Recherche par mots** (« plage », « chat ») : il faudrait un modèle texte-image de type CLIP, écarté par la décision sur les dépendances.
- **Recherche visuelle DINOv2 sous Windows** : l'archive n'embarque ni numpy ni onnxruntime.
- **Remplacement des captures de `docs/`** et du tutoriel vidéo (A9) : hors périmètre ; une série réelle 4.0.0 est disponible.

## 6. Anomalies restantes

Le détail est dans `ANOMALIES_RESTANTES.md`. Aucune anomalie ouverte ne touche à la lecture seule ni ne fait perdre de données.

- **A5** (moyenne) : archive Windows fabriquée et essayée par la CI, qui réussit entièrement ; essai à la main à faire avant de la joindre à une release.
- **A35** (basse) : `test_gui_v2` échoue parfois sur un contrôle sous Linux (2 fois sur 8).
- **A37** (basse) : `run_tests.sh` renvoie toujours le code 0.
- **A30** (basse) : bruit « Schema error » de l'onnxruntime de Debian sur la sortie d'erreur.
- **A31** (basse) : un index DINOv2 int8 n'est pas réutilisé avec la variante uint8 (réindexation si l'on change d'onnxruntime).
- **A9** (basse) : captures de `docs/` anciennes.
- **A33** (basse) : couleur d'accent d'un groupe après un changement de thème.

## 7. Limitations connues

- Indexation visuelle de 100 000 photos : environ 20 minutes (empreinte) et environ 3 heures (DINOv2), interrompable.
- Doublons : croissance plus que linéaire, 5,6 s à 100 000 photos, en arrière-plan.
- PDF : nécessite LibreOffice.
- Nouveaux champs EXIF : une nouvelle analyse est nécessaire une fois sur une photothèque analysée avant la V4.
- *Plus tôt / Plus tard* : n'agit que dans une journée.

## 8. Critères d'acceptation (§ 10 du cahier des charges)

**✔** : rempli, preuve citée. **◐** : rempli en partie. **✘** : non rempli.

### Qualité et stabilité

| Critère | | Preuve |
|---|---|---|
| Les fonctionnalités antérieures sont conservées | ✔ | `regression_gui` 49/49, `test_gui_v2` 67/67, `test_gui_21` 44/44, `test_accueil` 36/36 ; captures 01 à 10 avant / après |
| Les tests existants passent | ✔ | `run_tests.sh` sur le code final : code 0, 120 tests et 250 contrôles d'interface |
| Les tests GUI sont réellement exécutés | ✔ | 6 suites d'interface (dont le banc de fermeture) sur écran Xephyr, journaux du 25/12 |
| Les anomalies connues sont corrigées ou documentées | ✔ | `ANOMALIES_RESTANTES.md` |
| Les performances sont mesurées | ✔ | `PERFORMANCES.md` (sans interface), `TESTS_FINAL.md` § 4 (interface, jusqu'à 100 000 photos), `ETAPE_5` § 5 (recherche visuelle) |
| L'interface reste réactive pendant les traitements lourds | ✔ | analyse, indexation visuelle, exports, doublons : threads avec progression et arrêt ; `test_gui_v4` F1 (arrêt puis reprise pendant l'indexation) |
| Debian est validé | ✔ | toutes les suites sous Debian 13 ; suites sans interface sur la pile Debian pure (Pillow 11.1, onnxruntime 1.21) ; paquets d'essai installés par l'auteur aux étapes 1 à 5. Le paquet 4.0.0 reste à fabriquer. |
| Windows est validé si la distribution Windows est annoncée | ✔ | l'archive Windows **n'est pas annoncée** (README, accueil : « en préparation »). Sous Windows (CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`)) : tests unitaires réussis, exécutable fabriqué et essayé, un contrôle d'interface en échec (A36, corrigé) ; CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) entièrement réussie. |

### Collections intelligentes

| Critère | | Preuve |
|---|---|---|
| Plusieurs critères combinés | ✔ | `test_lib`, `test_v4`, `test_gui_v4` A1 |
| Conditions ET / OU | ✔ | `test_v4.test_groupe_ou_dans_et`, `test_gui_v4` A1 |
| Recherches sauvegardées | ✔ | `test_gui_v2` B7 (réutilisation de la recherche enregistrée) |
| Les collections se mettent à jour | ✔ | `test_gui_v4` A3 (réévaluée à l'ouverture) |
| Les résultats correspondent aux critères | ✔ | `test_gui_v4` A1 : compte égal à une requête SQL directe |
| Collections antérieures préservées | ✔ | `test_v4.test_v2_vers_v3_sans_perte`, `test_ancien_format` |

### Explorateur EXIF

| Critère | | Preuve |
|---|---|---|
| Appareils et objectifs identifiés | ✔ | `test_v4.test_repartition_et_evolution`, `test_gui_v4` B2 |
| Statistiques par focale, ouverture, ISO exactes | ✔ | `test_v4.test_repartition_et_evolution`, `test_ordre_naturel_et_comparaison` |
| Évolutions temporelles consultables | ✔ | évolution par année : test et capture 12 |
| Données manquantes correctement gérées | ✔ | `test_v4.test_couverture`, `test_exif_incomplets` |
| Clic sur une statistique → photos | ✔ | `test_gui_v4` B3 |

### Carnet de voyages

| Critère | | Preuve |
|---|---|---|
| Création à partir de sélections ou de périodes | ✔ | `test_gui_v4` C1 (sélection), D4 (journées de la carte) ; une période se crée en affichant la vue |
| Carte, itinéraires et chronologie cohérents | ✔ | `test_carnets.test_jours_arrets_et_photos_sans_gps`, `test_gui_v4` D2 et D3 |
| Journées consultables | ✔ | `test_gui_v4` C3, capture 13 |
| Contenu modifiable avant génération | ✔ | `test_carnets.test_crud_ordre_et_textes`, `test_gui_v4` C4 |
| Exports HTML, PDF, ODT, DOCX | ✔ | `test_carnets`, `test_gui_v4` (4 formats vérifiés) |
| Documents autonomes ou accompagnés de leurs ressources | ✔ | HTML sans adresse `http`, images dans le dossier ; ODT et DOCX avec images incluses |
| ODT et DOCX réellement éditables | ✔ | `test_relecture_libreoffice_et_pdf` (relus par LibreOffice) ; ouverts par l'auteur |

### Catalogues

| Critère | | Preuve |
|---|---|---|
| Plusieurs modèles | ✔ | 6 modèles, `test_tous_modeles_tous_formats` |
| Informations configurables | ✔ | 13 champs, `test_rien_n_est_invente` |
| Réordonner et exclure | ✔ | `test_ordre_exclusion_legendes`, `test_gui_v4` E2 et E3 |
| Prévisualisation conforme au document final | ◐ | l'aperçu est le PDF final ; un DOCX relu par LibreOffice peut compter une page de plus |
| Quatre formats opérationnels | ✔ | `test_formats`, `test_gui_v4` |
| Consultables hors ligne | ✔ | HTML sans ressource distante ; exemples dans `exemples/` |

### Recherche visuelle

| Critère | | Preuve |
|---|---|---|
| Facultative | ✔ | désactivée par défaut ; DINOv2 seulement si numpy et onnxruntime sont présents et le modèle téléchargé |
| Indexation locale | ✔ | `test_aucun_appel_reseau`, parcours sous `unshare -rn` |
| Résultats pertinents sur le jeu de test | ✔ | `test_pertinence_signature`, `test_pertinence_dinov2` ; `ETAPE_5` § 4. Sur des photos réelles : voir § 4 ci-dessus. |
| Indexation interrompue et reprise | ✔ | `test_interruption_reprise_et_changements`, `test_gui_v4` F1 |
| Application utilisable pendant l'indexation | ✔ | indexation dans un thread ; étape 5 et essai de l'auteur (83 000 photos) |
| Aucune photo envoyée à un service externe | ✔ | sondes réseau (0 appel) ; seul accès réseau : le téléchargement du modèle, sur demande, qui n'envoie aucune donnée |

### Licence

| Critère | | Preuve |
|---|---|---|
| `LICENSE` : licence MIT officielle | ✔ | comparé mot pour mot à un texte MIT de référence |
| Titulaire correctement identifié | ✔ | `Copyright (c) 2026 contact@swinux.ch`, formulation exacte demandée par l'auteur |
| README indique la licence | ✔ | badge, puce « Logiciel libre », § 14 |
| Licences des dépendances et modèles tiers documentées | ✔ | `DEPENDANCES_ET_LICENCES.md`, README § 14, `copyright` Debian, `LICENCES-TIERS.txt` |

### Lecture seule

| Critère | | Preuve |
|---|---|---|
| Originaux strictement inchangés | ✔ | empreinte SHA-256, taille et date de chaque fichier, avant et après, dans 5 suites d'interface (`regression_gui`, `test_gui_v2`, `test_gui_21`, `test_accueil`, `test_gui_v4`) et les tests unitaires des carnets, catalogues et de la recherche visuelle |
| Bibliothèques sources strictement inchangées | ✔ | idem, `AlbumData.xml` et bases SQLite comprises |
| Dossiers explorés strictement inchangés | ✔ | idem, dossier de démonstration |
| Exports dans des emplacements distincts | ✔ | `check_destination` refuse une destination dans une source (`test_carnets.test_refuse_une_base_dans_une_source`) |
| Tests de non-modification réussis | ✔ | tous, le 25/12 |

**Bilan des critères** : 46 sur 47 remplis, 1 en partie (aperçu des catalogues). La V4 répond aux critères d'acceptation. Trois réserves restent signalées : la pertinence de la recherche visuelle sur de vraies photos, l'archive Windows non annoncée (fabriquée par la CI, pas encore validée), et le paquet 4.0.0 à fabriquer.

## 9. Livrables (§ 11 du cahier des charges)

| N° | Livrable | État |
|---|---|---|
| 1 | Application V4 fonctionnelle | ✔ version 4.0.0 (code) ; paquet à fabriquer après accord |
| 2 | Interface Photo Library Studio cohérente | ✔ `StudioWindow`, captures |
| 3 | Collections intelligentes enrichies | ✔ |
| 4 | Explorateur EXIF | ✔ |
| 5 | Carnet de voyages | ✔ |
| 6 | Générateur de catalogues | ✔ |
| 7 | Recherche visuelle locale facultative | ✔ (pertinence réelle : voir § 4) |
| 8 | Licence MIT | ✔ |
| 9 | Documentation mise à jour | ✔ README, guide, CONTEXT, CHANGELOG |
| 10 | Tests automatisés | ✔ 120 tests, 250 contrôles d'interface (avec le contrôle « 0 panneau ») |
| 11 | Jeu de démonstration | ✔ `tests/fixtures.py`, `demo_carnets.py`, `demo_catalogues.py`, `demo_visuel.py` (images générées uniquement) |
| 12 | Exemples de rapports et de catalogues exportés | ✔ `reports/v4/exemples/` |
| 13 | Captures réelles | ✔ 156 images, `reports/v4/captures/` |
| 14 | Rapport final précis | ✔ ce document |

## 10. Ce qui attend l'accord de l'auteur

Rien de ce qui suit n'a été fait :

1. commit de l'étape 7 et envoi sur GitHub : **faits** le 25/12 (`73e88c2`). La CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`) confirme A26 et A27 ; elle a révélé A36, corrigé et envoyé ensuite ;
2. lecture de la CI qui suit le correctif A36 : **faite**, la CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) réussit entièrement ;
3. fabrication du paquet `iphotor_4.0.0_all.deb` : **faite** le 25/12, sur accord de l'auteur ;
4. étiquette `v4.0.0` et release GitHub avec le `.deb` : **faites** le 25/12. L'archive Windows n'y est pas jointe (décision de l'auteur : pas avant un essai à la main).
