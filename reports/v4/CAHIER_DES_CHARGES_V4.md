# Cahier des charges V4 (texte de l'auteur)

Texte remis par l'auteur le 24/12/2026, reproduit tel quel, sans retouche. Les décisions prises ensuite
sont dans `PLAN_IMPLEMENTATION.md` (« Réponses de l'auteur ») et dans `CONTEXT.md` § 8.10.

---

```text
iPHOTOR V4 — PERFECTIONNEMENT PHOTO LIBRARY STUDIO ET NOUVEAUX ESPACES PHOTOGRAPHIQUES
Dépôt : https://github.com/nouhailler/iphotor
1. OBJECTIF GÉNÉRAL
Faire évoluer iPhotor depuis sa version 3.0.0 vers une version V4 plus aboutie, en conservant son identité Photo Library Studio.
Cette évolution comporte deux volets complémentaires :
CHANTIER 1 — Priorité 2 : perfectionnement de l'expérience utilisateur

* Harmonisation des fenêtres secondaires.
* Amélioration de l'ergonomie des statistiques, doublons, recherche avancée et chronologie.
* Correction des problèmes HiDPI, notamment sur la cartographie.
* Amélioration des performances sur les grandes photothèques.
* Consolidation de la compatibilité Debian et Windows.
* Validation complète des fonctionnalités de la V3.

CHANTIER 2 — Priorité 3 : nouveaux espaces photographiques
A. Collections intelligentes enrichies.
B. Explorateur photographique EXIF.
C. Carnet de voyages photographique.
D. Générateur de catalogues photographiques.
E. Recherche visuelle locale.
CHANTIER 3 — Identification du logiciel libre

* Déclarer officiellement iPhotor comme logiciel libre sous licence MIT.
* Ajouter la licence au dépôt et mettre à jour les informations de présentation et de distribution.

L'objectif n'est pas de transformer iPhotor en logiciel de retouche ou de gestion de fichiers. Il doit rester un explorateur, un outil d'analyse et de valorisation des photothèques existantes.
2. RÈGLES ABSOLUES DE DÉVELOPPEMENT
2.1. Préserver l'existant
Avant toute modification :

1. Examiner intégralement le dépôt et son historique récent.
2. Lire `README.md`, `CONTEXT.md`, `CHANGELOG.md`, les rapports de la V3 et la documentation.
3. Examiner l'architecture Python/Tkinter et les modules existants.
4. Identifier les fonctions déjà disponibles, même si elles sont imparfaites ou peu visibles.
5. Identifier les dépendances, les formats de données et les mécanismes de cache.
6. Établir une cartographie des fonctions réutilisables pour chaque évolution.

Interdiction de réécrire l'application ou de remplacer les mécanismes existants sans justification technique démontrée.
Conserver autant que possible :

* Le moteur Python et l'interface Tkinter/ttk.
* Les modules de `iphotorlib/`.
* Le système d'indexation SQLite.
* Les caches et les mécanismes de génération des vignettes.
* Le système de préférences.
* Le Design System Photo Library Studio.
* Les fonctions de lecture des bibliothèques iPhoto et Apple Photos.
* Les fonctions du mode dossier.
* Les fonctionnalités de recherche, de carte, de chronologie et d'itinéraire.
* Les mécanismes de favoris, tags et notes.
* Les fonctions d'export et de copie.

Toute évolution doit être compatible avec les bibliothèques déjà prises en charge.
2.2. Garantie absolue de lecture seule
C'est le principe fondamental d'iPhotor.
Aucune nouvelle fonctionnalité ne doit modifier :

* Les bibliothèques iPhoto.
* Les bibliothèques Apple Photos.
* Les dossiers d'images explorés.
* Les fichiers photographiques originaux.
* Les métadonnées intégrées aux photographies.
* Les fichiers annexes présents dans les photothèques.

Les nouveaux modules peuvent écrire exclusivement dans les espaces de travail internes d'iPhotor :

* Index SQLite.
* Cache.
* Préférences.
* Collections et recherches enregistrées.
* Annotations personnelles.
* Données de projets de voyage.
* Documents et fichiers exportés explicitement par l'utilisateur.

Toute opération d'export doit produire un nouveau fichier dans un emplacement choisi par l'utilisateur.
Ne jamais modifier un original pour lui ajouter une légende, un tag, une coordonnée ou une métadonnée.
2.3. Fonctionnement local et confidentialité

* Aucun compte utilisateur.
* Aucun serveur distant.
* Aucune transmission de photographies vers un service externe.
* Aucun recours obligatoire à une API payante.
* Fonctionnement hors ligne pour toutes les fonctions qui ne nécessitent pas explicitement un fond cartographique distant.
* Les nouvelles fonctionnalités doivent être utilisables localement.
* Les téléchargements éventuels de modèles ou de ressources doivent être facultatifs, explicites et documentés.

La recherche visuelle doit notamment être entièrement locale.
2.4. Règles de qualité

* Ne pas supprimer de tests existants pour faire passer une suite.
* Ne pas considérer une fonction comme terminée parce que son interface existe.
* Ne pas présenter une simulation comme une fonctionnalité opérationnelle.
* Ne pas annoncer une compatibilité qui n'a pas été testée.
* Ne pas introduire de régression sur les bibliothèques existantes.
* Ne pas multiplier les dépendances lourdes sans nécessité.
* Privilégier une architecture modulaire et des traitements asynchrones.
* Préserver la réactivité de l'interface Tkinter.
* Documenter les éventuelles limitations.

3. CHANTIER 1 — PRIORITÉ 2 : PERFECTIONNEMENT DE LA V3
3.1. Harmonisation des fenêtres secondaires
Reprendre les fenêtres et modules secondaires afin qu'ils appartiennent réellement au même environnement Photo Library Studio.
Fenêtres à examiner en priorité :

* Statistiques.
* Doublons.
* Recherche avancée.
* Chronologie.
* Comparaison de photographies.
* Informations EXIF.
* Cartographie.
* Itinéraires.
* Albums virtuels et collections.

Objectifs :

* Harmoniser les titres, les barres d'outils, les boutons et les panneaux.
* Appliquer les mêmes règles de typographie, d'espacement, de contraste et de couleurs.
* Améliorer la hiérarchie visuelle.
* Clarifier les actions principales et secondaires.
* Éviter les fenêtres surchargées.
* Améliorer les tableaux, les filtres et les zones de résultats.
* Rendre les fenêtres redimensionnables lorsque cela apporte un bénéfice.
* Conserver les préférences pertinentes d'une ouverture à l'autre.
* Garantir la cohérence des thèmes clair et sombre.

Les fenêtres doivent donner l'impression d'appartenir à une application unique et non à plusieurs outils indépendants.
Ne pas modifier uniquement les couleurs : améliorer également l'organisation des informations et les interactions.
3.2. Amélioration de l'ergonomie des modules existants
Statistiques

* Clarifier la présentation des indicateurs.
* Améliorer les graphiques et les tableaux.
* Faciliter les filtres par période, appareil, format et lieu lorsque les données sont disponibles.
* Permettre de passer des statistiques aux photographies correspondantes.
* Distinguer les données disponibles des données manquantes.

Doublons

* Clarifier les groupes de doublons.
* Améliorer la comparaison visuelle.
* Faciliter la navigation entre les fichiers concernés.
* Distinguer les doublons exacts des ressemblances éventuelles.
* Rappeler explicitement qu'iPhotor ne supprime pas les originaux.

Recherche avancée

* Améliorer la présentation des critères.
* Faciliter la combinaison des filtres.
* Rendre les résultats plus lisibles.
* Permettre de sauvegarder une recherche sous forme de collection intelligente.

Chronologie

* Améliorer la lecture des périodes.
* Faciliter la navigation entre années, mois et jours.
* Permettre le passage direct vers les photographies correspondantes.
* Harmoniser la chronologie avec les futurs modules de voyage et de catalogue.

3.3. Correction HiDPI de la cartographie
Corriger les problèmes de mise à l'échelle des tuiles cartographiques.
Le fonctionnement doit rester cohérent sur :

* Écrans standards.
* Écrans HiDPI.
* Échelles 125 %, 150 % et 200 %.
* Fenêtres redimensionnées.

Examiner la gestion des tuiles OpenStreetMap de 256 px et adapter leur affichage sans dégrader leur netteté.
Préserver :

* Le cache cartographique.
* La consultation hors ligne des zones déjà téléchargées.
* La possibilité de désactiver le fond cartographique.
* Le fonctionnement des marqueurs et des itinéraires.

Ne pas supprimer automatiquement les tuiles anciennes sans mécanisme de gestion du cache clairement expliqué.
3.4. Performances des grandes photothèques
Effectuer des essais avec plusieurs volumes de photographies.
Objectifs :

* Réduire le temps d'ouverture des bibliothèques.
* Améliorer le chargement des grandes grilles.
* Préserver le défilement fluide.
* Limiter les consommations mémoire.
* Éviter les blocages de l'interface.
* Optimiser les requêtes SQLite.
* Exploiter les index existants.
* Éviter les recalculs inutiles des métadonnées.
* Maintenir la génération des vignettes en arrière-plan.

Les traitements lourds doivent être exécutés hors du thread graphique, avec une remontée des résultats compatible avec Tkinter.
Prévoir des indicateurs de progression et une possibilité d'annulation lorsque cela est pertinent.
Réaliser des mesures comparatives avant/après.
3.5. Fiabilité et compatibilité
Traiter les problèmes identifiés dans les rapports de la V3.
En particulier :

* Réexécuter les suites de tests GUI après les corrections précédemment effectuées.
* Vérifier l'anomalie intermittente `RuntimeError: main thread is not in main loop`.
* Mesurer le temps de dessin de la grille.
* Réaliser de véritables captures d'écran après les modifications.
* Vérifier le comportement sur plusieurs tailles de fenêtres.
* Tester les thèmes clair et sombre.
* Vérifier la fermeture normale et la fermeture pendant un traitement.

Compatibilité Windows
Examiner le problème PyInstaller déjà identifié autour de `sys.modules` et de `exec_module`.
Corriger la fabrication de l'exécutable Windows si cela est possible sans dégrader Debian.
Mettre en place ou réparer les tests automatisés Windows.
Ne pas annoncer une archive Windows disponible avant qu'elle ait réellement été construite et testée.
4. CHANTIER 2 — PRIORITÉ 3 : NOUVEAUX ESPACES PHOTOGRAPHIQUES
Les cinq fonctionnalités ci-dessous doivent être conçues comme des modules cohérents, intégrés à Photo Library Studio.
Elles doivent réutiliser les données déjà indexées et les fonctionnalités existantes.
A. COLLECTIONS INTELLIGENTES ENRICHIES
Objectif
Faire évoluer les albums intelligents et les collections existantes vers un véritable système de collections dynamiques multicritères.
L'utilisateur doit pouvoir créer une collection en combinant plusieurs critères.
Critères disponibles

* Période : date de prise de vue, année, mois, intervalle personnalisé.
* Appareil photographique.
* Objectif.
* Focale ou plage de focales.
* Ouverture.
* ISO.
* Lieu : pays, région, ville ou coordonnées GPS.
* Format : JPEG, RAW, PNG, TIFF, HEIC, vidéo, etc.
* Dimensions et orientation.
* Favoris.
* Tags.
* Notes personnelles.
* Présence ou absence de coordonnées GPS.
* Présence ou absence de métadonnées EXIF.
* Album ou dossier d'origine.
* Autres critères déjà disponibles dans l'index.

Constructeur de règles
Créer une interface visuelle permettant de combiner les critères :

* Toutes les conditions doivent être respectées (ET).
* Au moins une condition doit être respectée (OU).
* Possibilité de combiner plusieurs groupes de conditions.
* Opérateurs adaptés au type de données : égal à, différent de, contient, supérieur à, inférieur à, entre, avant, après, est renseigné, etc.

L'interface doit rester compréhensible pour un utilisateur non technique.
Fonctionnement

* Affichage immédiat du nombre de résultats estimé.
* Actualisation automatique lorsque les données pertinentes changent.
* Enregistrement des recherches.
* Modification des règles après création.
* Duplication d'une collection.
* Renommage et suppression de la collection virtuelle.
* Accès direct aux photographies correspondantes.
* Possibilité de créer une collection à partir d'une recherche avancée existante.

Les collections doivent être virtuelles : elles ne déplacent ni ne copient les photographies.
Les règles et paramètres doivent être conservés localement.
Compatibilité
Examiner les albums intelligents existants et les enrichir plutôt que créer un second moteur de collections.
Prévoir une migration sans perte des collections déjà enregistrées.
B. EXPLORATEUR PHOTOGRAPHIQUE EXIF
Objectif
Créer un véritable espace d'analyse des équipements photographiques et des pratiques de prise de vue.
Cet espace doit permettre de comprendre comment une photothèque a été constituée et comment les habitudes photographiques ont évolué au fil du temps.
Données à exploiter

* Appareils photographiques.
* Fabricants et modèles.
* Objectifs.
* Focales.
* Ouvertures.
* Vitesses d'obturation.
* Sensibilités ISO.
* Modes d'exposition, lorsque disponibles.
* Dates de prise de vue.
* Formats et dimensions.
* Orientation.
* Flash, lorsque disponible.

Ne jamais inventer une valeur manquante.
Distinguer les données EXIF absentes, inconnues et réellement renseignées.
Tableau de bord photographique
Créer un espace présentant notamment :
Appareils

* Liste des appareils utilisés.
* Nombre de photographies par appareil.
* Répartition par année.
* Première et dernière utilisation.
* Évolution de l'utilisation des appareils.

Objectifs

* Liste des objectifs identifiés.
* Nombre de photographies par objectif.
* Répartition par période.
* Comparaison des objectifs utilisés.

Focales

* Répartition des focales.
* Plages de focales les plus utilisées.
* Évolution des habitudes de cadrage.
* Possibilité de distinguer les focales fixes et les zooms lorsque les données le permettent.

Ouvertures

* Répartition des ouvertures.
* Ouvertures les plus utilisées.
* Comparaison par appareil et objectif.

ISO

* Répartition des sensibilités.
* Évolution des sensibilités utilisées.
* Analyse des conditions de prise de vue, sans prétendre déduire des conditions non présentes dans les données.

Visualisations
Prévoir :

* Graphiques chronologiques.
* Histogrammes.
* Répartitions.
* Tableaux comparatifs.
* Filtres croisés.
* Navigation directe vers les photographies.

Permettre de filtrer par période, appareil, objectif, focale et lieu.
Interaction avec iPhotor
Un clic sur une valeur statistique doit permettre d'afficher les photographies correspondantes.
Exemple : cliquer sur un appareil doit afficher toutes les photographies prises avec celui-ci.
Le module doit utiliser en priorité l'index existant et ne pas relire inutilement tous les fichiers à chaque ouverture.
C. CARNET DE VOYAGES PHOTOGRAPHIQUE
Objectif
Créer un espace permettant de reconstituer visuellement les voyages à partir des photographies, des dates et des coordonnées GPS.
Ce module doit associer :

* Carte.
* Chronologie.
* Itinéraires.
* Photographies.
* Informations EXIF.
* Lieux et journées de voyage.

Création d'un voyage
L'utilisateur doit pouvoir créer un voyage à partir :

* D'une période.
* D'un ensemble de photographies sélectionnées.
* D'une collection intelligente.
* D'un pays ou d'une zone géographique.
* D'un itinéraire existant.

Il doit également pouvoir nommer le voyage, ajouter une description et compléter les informations personnelles du carnet.
Organisation du voyage
Présenter les photographies selon leur ordre chronologique et géographique.
Fonctionnalités attendues :

* Carte du voyage.
* Itinéraire reliant les lieux de prise de vue.
* Regroupement par journées.
* Chronologie des photographies.
* Distances entre les étapes, en précisant leur mode de calcul.
* Affichage des lieux connus.
* Galerie photographique par journée.
* Navigation croisée entre carte, chronologie et photographies.
* Ajout de titres, légendes et commentaires personnels au carnet.

Les photos sans coordonnées GPS doivent rester accessibles dans le voyage. Ne pas leur attribuer artificiellement une position.
Les regroupements géographiques doivent être configurables et ne pas produire des itinéraires incohérents à partir de simples coordonnées isolées.
Édition du carnet
Avant toute génération, proposer une véritable interface de préparation et de modification du rapport.
L'utilisateur doit pouvoir :

* Modifier le titre du voyage.
* Ajouter une introduction.
* Modifier les titres des journées.
* Ajouter des descriptions.
* Modifier les légendes.
* Choisir les photographies à inclure.
* Modifier l'ordre de présentation.
* Choisir les cartes et les vues cartographiques à intégrer.
* Sélectionner les informations EXIF à afficher.
* Choisir le modèle graphique.
* Prévisualiser le résultat.

Les modifications du carnet doivent être stockées dans les données internes d'iPhotor, jamais dans les originaux.
Génération des documents
Formats obligatoires :

1. HTML autonome : consultable hors ligne, avec ses images et ressources locales nécessaires.
2. PDF : document paginé prêt à consulter ou imprimer.
3. ODT : document modifiable avec LibreOffice et les traitements de texte compatibles.
4. DOCX : document Word modifiable.

Le rapport doit être préparé à partir du contenu validé dans l'éditeur.
Les formats ODT et DOCX doivent être de véritables documents éditables, et non des images ou des PDF simplement renommés.
Les images nécessaires à la consultation hors ligne doivent être intégrées ou copiées dans un dossier d'export autonome, selon le format.
Prévoir une gestion des chemins et des ressources qui ne dépende pas du cache interne d'iPhotor après export.
D. GÉNÉRATEUR DE CATALOGUES PHOTOGRAPHIQUES
Objectif
Créer un générateur de catalogues permettant de présenter et de partager une sélection de photographies sous forme de documents structurés.
Le catalogue doit pouvoir être construit à partir :

* D'une collection.
* D'un album.
* D'un itinéraire.
* D'un voyage.
* D'une période.
* D'un jour.
* D'un pays.
* D'une sélection manuelle.

Informations affichables
Pour chaque photographie, prévoir les champs disponibles :

* Vignette ou photographie.
* Titre.
* Légende.
* Date et heure.
* Lieu.
* Pays et ville.
* Appareil.
* Objectif.
* Focale.
* Ouverture.
* ISO.
* Dimensions.
* Nom du fichier, si l'utilisateur le souhaite.

L'utilisateur doit pouvoir choisir précisément les métadonnées à afficher.
Ne jamais inventer les informations manquantes.
Modèles de présentation
Proposer plusieurs modèles :

1. Catalogue classique : grille de photographies, légendes et dates.
2. Catalogue éditorial : grandes photographies, textes et mise en page aérée.
3. Catalogue chronologique : classement par année, mois, jour.
4. Catalogue géographique : classement par pays, région et ville.
5. Catalogue de voyage : organisation par étapes et itinéraires.
6. Catalogue technique : photographies et informations EXIF détaillées.

Les modèles doivent être visuellement cohérents avec l'identité Photo Library Studio.
Prévoir des options de personnalisation :

* Titre et sous-titre.
* Texte d'introduction.
* Pied de page.
* Numérotation.
* Taille des vignettes.
* Nombre de colonnes.
* Orientation portrait ou paysage.
* Couverture.
* Choix des informations affichées.

Formats d'export

* HTML autonome et consultable hors ligne.
* PDF.
* ODT modifiable.
* DOCX modifiable.

Les documents ODT et DOCX doivent être exploitables dans LibreOffice et Microsoft Word.
Prévisualisation
Avant la génération :

* Présenter un aperçu.
* Permettre de modifier le contenu.
* Permettre de changer de modèle.
* Permettre de réordonner les photographies.
* Permettre d'exclure certaines photographies.
* Permettre de modifier les légendes du catalogue.

La génération ne doit jamais modifier les photographies originales.
E. RECHERCHE VISUELLE LOCALE
Objectif
Ajouter une recherche par similarité visuelle entièrement locale et facultative.
L'utilisateur doit pouvoir retrouver des photographies visuellement proches sans devoir connaître leur nom, leur date ou leur lieu.
Exemples :

* Retrouver des photographies ressemblant à une image sélectionnée.
* Identifier des images visuellement proches dans une grande photothèque.
* Retrouver différentes prises de vue d'une même scène.
* Rechercher des images présentant une composition ou un environnement similaire.

Architecture
Étudier une solution de recherche visuelle fondée sur des représentations vectorielles d'images (embeddings) et un moteur de similarité local.
Examiner les solutions open source adaptées à une application Python de bureau.
La solution doit :

* Fonctionner sans API externe.
* Ne transmettre aucune photographie.
* Pouvoir fonctionner hors ligne après installation des éventuels modèles.
* Être facultative.
* Ne pas rendre le démarrage d'iPhotor plus lent pour les utilisateurs qui ne l'activent pas.
* Ne pas imposer de GPU.
* Pouvoir fonctionner sur CPU, avec une consommation mémoire raisonnable.

Étudier notamment la possibilité d'utiliser un modèle léger de type CLIP ou équivalent, en vérifiant ses contraintes de licence, sa taille et ses dépendances.
Ne pas imposer un modèle trop lourd à la configuration minimale.
Indexation visuelle
Créer un mécanisme d'indexation distinct de l'index photographique classique.
Il doit :

* Calculer les représentations visuelles en arrière-plan.
* Enregistrer les résultats localement.
* Réutiliser les calculs déjà effectués.
* Détecter les nouvelles images.
* Permettre une réindexation.
* Permettre l'interruption et la reprise.
* Gérer les fichiers indisponibles.
* Gérer les formats non pris en charge.
* Ne pas modifier les originaux.

L'indexation doit être progressive et ne pas bloquer l'interface.
Recherche
Deux modes principaux :
1. Recherche à partir d'une photographie

* Sélectionner une photo.
* Calculer ou récupérer son embedding.
* Afficher les photographies les plus proches.
* Proposer un réglage du nombre de résultats.
* Permettre d'exclure la photo source.
* Afficher un indicateur de similarité compréhensible.

2. Recherche à partir d'une image externe

* Choisir une image depuis le disque.
* L'analyser localement.
* Retrouver les images similaires dans la photothèque.
* Ne jamais importer ou modifier automatiquement l'image source.

Interface et confidentialité
Prévoir :

* Une page dédiée dans Photo Library Studio.
* Une indication claire de l'état de l'indexation.
* Une progression visible.
* Une commande d'arrêt.
* Un réglage pour activer ou désactiver la fonctionnalité.
* Une possibilité de supprimer uniquement l'index visuel interne.
* Une explication claire du fonctionnement local.

La suppression de l'index visuel ne doit jamais supprimer de photographies.
Tests
Préparer un jeu d'images de démonstration permettant de vérifier réellement :

* La recherche d'une image identique.
* La recherche d'images très proches.
* La recherche d'images représentant une scène similaire.
* Le classement des résultats.
* Le comportement sur des images de tailles et de formats différents.

Ne pas prétendre que la recherche sémantique est parfaite : documenter ses limites et les cas où les résultats sont moins pertinents.
5. LICENCE MIT — IDENTIFICATION COMME LOGICIEL LIBRE
Déclarer officiellement iPhotor comme logiciel libre sous licence MIT.
Actions obligatoires

1. Ajouter un fichier `LICENSE` à la racine du dépôt.
2. Utiliser le texte officiel de la licence MIT.
3. Vérifier l'identité du titulaire des droits à inscrire dans l'en-tête de copyright. Ne pas inventer un titulaire.
4. Si l'information n'est pas établie dans le dépôt, utiliser un emplacement clairement signalé à faire confirmer avant publication.
5. Ajouter un badge MIT dans le README.
6. Ajouter une section « Licence » dans le README.
7. Préciser que le code source est distribué sous licence MIT.
8. Mettre à jour les informations de présentation du projet.
9. Vérifier les licences des dépendances et des modèles éventuellement intégrés.
10. Documenter les éventuelles ressources tierces qui possèdent leurs propres conditions d'utilisation.

La licence MIT doit concerner le code d'iPhotor. Ne pas présenter automatiquement les bibliothèques tierces, modèles, photographies de démonstration ou ressources externes comme étant sous licence MIT.
Ne pas publier une attribution de copyright non vérifiée.
6. INTÉGRATION DANS L'INTERFACE PHOTO LIBRARY STUDIO
Les nouveaux modules doivent être accessibles depuis l'interface principale existante.
Examiner la navigation actuelle et proposer une organisation cohérente.
Organisation fonctionnelle envisagée :
EXPLORER

* Toutes les photos.
* Albums.
* Dossiers.
* Chronologie.

ORGANISATION

* Favoris.
* Tags.
* Notes.
* Collections intelligentes.

EMPLACEMENTS

* Lieux.
* Historiques.

ANALYSE

* Statistiques.
* Doublons.
* Comparaison.
* Explorateur EXIF.
* Recherche visuelle.

CARTOGRAPHIE

* Carte.
* Itinéraires.
* Carnets de voyages.

PUBLICATION

* Catalogues.
* Exports.
* Rapports.

Cette organisation est une proposition à confronter à la navigation réellement présente dans le dépôt.
Ne pas surcharger le panneau latéral. Les modules secondaires peuvent être accessibles par des sous-menus ou des lanceurs.
Cohérence graphique
Respecter le Design System existant :

* Thème sombre Photo Library Studio.
* Thème clair.
* Palette et typographie centralisées.
* Icônes homogènes.
* Espacements cohérents.
* Fenêtres HiDPI.
* Messages et boîtes de dialogue thémés.
* Navigation et raccourcis cohérents.

Ne pas créer un nouveau design system parallèle.
7. ARCHITECTURE ET DONNÉES
Avant d'ajouter des tables ou des fichiers de configuration :

1. Examiner les schémas SQLite actuels.
2. Identifier les données déjà indexées.
3. Identifier les données qui peuvent être recalculées.
4. Définir les nouvelles données réellement nécessaires.
5. Préparer les migrations de schéma.
6. Garantir la compatibilité avec les index existants.

Prévoir des modules distincts et testables pour :

* Le moteur de collections intelligentes.
* L'analyse EXIF.
* Les projets de voyages.
* Le générateur de documents.
* L'indexation visuelle.
* La recherche par similarité.

Ne pas concentrer toutes les nouvelles fonctionnalités dans `iphotor.py`.
Si ce fichier contient encore une part excessive de la logique d'interface, organiser une modularisation progressive, sans réécriture globale.
Les données de projets, les réglages et les index doivent être séparés des bibliothèques sources.
Prévoir des mécanismes de sauvegarde ou de récupération des données personnelles internes d'iPhotor lorsque cela est pertinent.
8. PLAN DE RÉALISATION IMPOSÉ
Ne pas tenter d'implémenter toutes les fonctionnalités en une seule modification massive.
Travailler par étapes, avec validation à chaque étape.
Étape 0 — Audit préalable
Produire :

* `reports/v4/AUDIT_INITIAL.md`
* `reports/v4/MATRICE_FONCTIONNALITES.md`
* `reports/v4/ARCHITECTURE_CIBLE.md`
* `reports/v4/PLAN_IMPLEMENTATION.md`
* `reports/v4/DEPENDANCES_ET_LICENCES.md`

La matrice doit distinguer :

* Déjà fonctionnel et testé.
* Déjà implémenté mais non vérifié.
* Partiellement implémenté.
* À améliorer.
* Absent.
* Non réalisable sans dépendance ou évolution architecturale.

Pour chaque fonctionnalité demandée, indiquer précisément ce qui existe déjà et ce qu'il faut réellement développer.
Étape 1 — Stabilisation et perfectionnement de la V3
Traiter le chantier 1 :

* Harmonisation des fenêtres.
* Ergonomie des modules existants.
* HiDPI.
* Performances.
* Fiabilité.
* Tests GUI.
* Compatibilité Debian et Windows.
* Captures avant/après.

Produire :

* `reports/v4/ETAPE_1_STABILISATION.md`
* `reports/v4/PERFORMANCES.md`
* `reports/v4/VALIDATION_GUI.md`

Étape 2 — Collections intelligentes et explorateur EXIF
Implémenter les modules A et B.
Valider leur fonctionnement avec de vraies données EXIF et des collections de démonstration.
Produire :

* `reports/v4/ETAPE_2_COLLECTIONS_EXIF.md`
* Tests unitaires et fonctionnels correspondants.
* Captures d'écran réelles.

Étape 3 — Carnet de voyages et génération de documents
Implémenter le module C.
Valider les quatre formats d'export :

* HTML.
* PDF.
* ODT.
* DOCX.

Vérifier que les documents sont autonomes ou accompagnés de toutes les ressources nécessaires, consultables hors ligne et modifiables lorsqu'il s'agit de formats éditables.
Produire :

* `reports/v4/ETAPE_3_CARNET_VOYAGE.md`
* Des exemples réels de rapports.
* Des tests d'ouverture et de cohérence des documents générés.

Étape 4 — Générateur de catalogues
Implémenter le module D.
Créer plusieurs modèles graphiques et valider les exports HTML, PDF, ODT et DOCX.
Produire :

* `reports/v4/ETAPE_4_CATALOGUES.md`
* Des exemples de catalogues.
* Des tests de génération et de consultation hors ligne.

Étape 5 — Recherche visuelle locale
Implémenter le module E après validation de l'architecture et des dépendances.
Ne pas rendre cette fonctionnalité obligatoire.
Produire :

* `reports/v4/ETAPE_5_RECHERCHE_VISUELLE.md`
* Une documentation du modèle utilisé.
* Des mesures de performance CPU et mémoire.
* Des tests de pertinence sur le jeu de démonstration.
* Une vérification explicite de l'absence de transmission réseau des images.

Étape 6 — Licence et documentation

* Ajouter la licence MIT après vérification du titulaire des droits.
* Mettre à jour README, CONTEXT et CHANGELOG.
* Actualiser le guide des fonctionnalités.
* Documenter les nouveaux modules.
* Documenter les dépendances et leurs licences.
* Mettre à jour les instructions d'installation Debian et Windows.
* Mettre à jour les captures d'écran.

Étape 7 — Audit final
Produire :

* `reports/v4/RAPPORT_FINAL.md`
* `reports/v4/MATRICE_FINALE.md`
* `reports/v4/TESTS_FINAL.md`
* `reports/v4/ANOMALIES_RESTANTES.md`
* `reports/v4/CAPTURES_AVANT_APRES.md`

La matrice finale doit préciser le statut réel de chaque fonctionnalité.
9. JEU DE DONNÉES DE DÉMONSTRATION ET TESTS EN CONDITIONS RÉELLES
Préparer un jeu de démonstration réaliste, utilisable sans accès à une photothèque personnelle.
Il doit comporter :

* Plusieurs appareils photographiques.
* Plusieurs objectifs.
* Différentes focales et ouvertures.
* Différentes sensibilités ISO.
* Plusieurs années de prises de vue.
* Des photographies géolocalisées.
* Des photographies sans GPS.
* Plusieurs pays et villes.
* Plusieurs formats d'image.
* Des favoris, tags et notes.
* Des images visuellement similaires.
* Des images volontairement différentes.
* Des données EXIF incomplètes.

Ce jeu doit permettre de tester toutes les nouvelles fonctionnalités.
Pour le carnet de voyages, préparer au moins deux voyages de démonstration comprenant plusieurs journées et lieux.
Pour les catalogues, préparer des sélections variées permettant de tester les différents modèles.
Pour la recherche visuelle, constituer un petit jeu d'images dont les relations de similarité sont connues.
Utiliser des images libres de droits ou générées spécifiquement pour les tests. Documenter leur provenance et leur licence.
Ne pas utiliser de photographies privées de l'utilisateur comme données de démonstration.
Si un dépôt GitHub de démonstration distinct est utile, proposer une structure et demander validation avant d'en dépendre.
10. CRITÈRES D'ACCEPTATION
La V4 ne pourra être considérée comme terminée que si les conditions suivantes sont réunies.
Qualité et stabilité

* Les fonctionnalités antérieures sont conservées.
* Les tests existants passent.
* Les tests GUI sont réellement exécutés.
* Les anomalies connues sont corrigées ou documentées.
* Les performances sont mesurées.
* L'interface reste réactive pendant les traitements lourds.
* Debian est validé.
* Windows est validé si la distribution Windows est annoncée comme opérationnelle.

Collections intelligentes

* Plusieurs critères peuvent être combinés.
* Les conditions ET/OU fonctionnent.
* Les recherches peuvent être sauvegardées.
* Les collections se mettent à jour.
* Les résultats correspondent aux critères.
* Les collections antérieures sont préservées.

Explorateur EXIF

* Les appareils et objectifs sont identifiés.
* Les statistiques par focale, ouverture et ISO sont exactes.
* Les évolutions temporelles sont consultables.
* Les données manquantes sont correctement gérées.
* Un clic sur une statistique affiche les photographies concernées.

Carnet de voyages

* Les voyages peuvent être créés à partir de sélections ou de périodes.
* Carte, itinéraires et chronologie sont cohérents.
* Les journées sont consultables.
* Le contenu du rapport est modifiable avant génération.
* Les exports HTML, PDF, ODT et DOCX fonctionnent.
* Les documents exportés sont autonomes ou accompagnés de leurs ressources.
* Les documents ODT et DOCX sont réellement éditables.

Catalogues

* Plusieurs modèles sont disponibles.
* Les informations sont configurables.
* Les photographies peuvent être réordonnées et exclues.
* La prévisualisation correspond au document final.
* Les quatre formats d'export sont opérationnels.
* Les documents sont consultables hors ligne.

Recherche visuelle

* La fonctionnalité est facultative.
* L'indexation est locale.
* Les recherches produisent des résultats pertinents sur le jeu de test.
* L'indexation peut être interrompue et reprise.
* L'application reste utilisable pendant l'indexation.
* Aucune photographie n'est envoyée à un service externe.

Licence

* Le fichier `LICENSE` contient la licence MIT officielle.
* Le titulaire des droits est correctement identifié.
* Le README indique clairement la licence.
* Les licences des dépendances et modèles tiers sont documentées.

Lecture seule

* Les originaux sont strictement inchangés.
* Les bibliothèques sources sont strictement inchangées.
* Les dossiers explorés sont strictement inchangés.
* Les exports sont réalisés dans des emplacements distincts.
* Les tests de non-modification des sources sont réussis.

11. LIVRABLE FINAL ATTENDU
À la fin du développement, fournir :

1. Une application iPhotor V4 fonctionnelle.
2. Une interface Photo Library Studio cohérente et finalisée.
3. Les collections intelligentes enrichies.
4. L'explorateur photographique EXIF.
5. Le carnet de voyages photographique.
6. Le générateur de catalogues.
7. La recherche visuelle locale facultative.
8. La licence MIT et les informations associées.
9. La documentation mise à jour.
10. Les tests automatisés.
11. Le jeu de données de démonstration.
12. Des exemples de rapports et de catalogues exportés.
13. Des captures d'écran réelles.
14. Un rapport final précis.

Le rapport final doit distinguer clairement :

* Les fonctionnalités terminées et testées.
* Les fonctionnalités implémentées mais non testées.
* Les fonctionnalités partielles.
* Les fonctionnalités reportées.
* Les anomalies restantes.
* Les limitations connues.

Ne jamais annoncer qu'une fonctionnalité est terminée sans preuve vérifiable.
12. CONSIGNE FINALE À CODEX
Commence par l'audit complet du dépôt actuel.
Ne modifie aucun code avant d'avoir produit la cartographie de l'existant et le plan de réalisation.
Ensuite, avance étape par étape.
Préserve les acquis de la V3, son identité Photo Library Studio, son fonctionnement local et sa garantie absolue de lecture seule.
Privilégie la qualité, la cohérence, la fiabilité et l'utilité réelle des fonctionnalités plutôt que la quantité de nouveautés.
Le résultat attendu est un véritable studio photographique local, capable d'explorer, d'analyser, de retrouver, de raconter et de présenter une photothèque, sans jamais prendre le contrôle des fichiers originaux.
```
