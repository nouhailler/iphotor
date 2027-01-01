# Guide des fonctionnalités d'iphotor

Ce guide présente les fonctions des versions 2 à 4 : exploration et analyse (version 2), écran
principal, carte, historiques et consultation hors ligne (2.6 à 2.17), interface *Photo Library
Studio* (V3) et espaces de la V4 (collections, explorateur EXIF, carnets de voyages, catalogues,
recherche visuelle ; V4 en cours de développement). Les fonctions des versions 1.x (navigation,
visionneuse, favoris, tags, EXIF, copies, thèmes) sont décrites dans le [README](../README.md).

Rien de ce qui est décrit ici ne modifie une bibliothèque, un dossier exploré ou une photo : toutes
les données d'iphotor (index, caches, collections, carnets, catalogues, index visuel) sont dans ses
propres fichiers.

Toutes les captures ont été faites sur une photothèque de démonstration générée.

![Barre d'outils](captures/v2/00_barre_outils.png)

## Repères dans l'interface

| Où | Quoi |
|---|---|
| **Bouton Accueil** (2.5, V3) | Tableau de bord : source active, photo du jour, chiffres, accès rapides, photos et sources récentes ; la présentation d'iphotor reste sous *Découvrir iphotor*. Aussi *Affichage › Accueil* et *Aide › Accueil d'iphotor* |
| **Barre supérieure** (2.15, V3) | *Ouvrir ▾* (bibliothèque, dossier, récentes, historiques), *Audit ▾* (doublons, comparaison, analyse, fichiers introuvables), indicateur de la source active (branchée ou débranchée ; clic : détail de la lecture seule), portée de la recherche dans le champ, **⚙ Réglages** (Ctrl+,) |
| **Sélecteur de la barre supérieure** | Trois sources : **Bibliothèque**, **Dossier**, **Collections** (albums virtuels) |
| **Barre d'outils** (2.4) | Les fonctions principales en un clic, en quatre groupes : *Explorer* (recherche avancée, chronologie, carte, statistiques), *Analyser* (doublons, comparer, analyser les métadonnées), *Partager* (diaporama, exporter, panier), *Organiser* (album virtuel, infos Apple) ; *À propos* à droite. Libellés raccourcis puis icônes seules quand la fenêtre est étroite (info-bulles). Boutons grisés quand ils sont sans objet. *Affichage › Barre d'outils* la masque. |
| **Panneau latéral** (2.6, V3, V4) | Rubriques en accordéon (§ 18), rangées par groupes : EXPLORER (recherche, toutes les photos, chronologie, favoris), ORGANISATION (albums, événements, tags), EMPLACEMENTS (dossiers, fichiers introuvables), COLLECTIONS (collections intelligentes, recherches enregistrées, albums virtuels), ANALYSE (*Statistiques*, *Explorateur EXIF*, *Recherche visuelle*, *Doublons*, *Comparaison*), CARTOGRAPHIE (*Carte*, *Itinéraire de la vue*, *Carnets de voyages*), PUBLICATION (*Catalogues*). <kbd>F9</kbd> le replie en colonne d'icônes |
| **Menu Édition** | Sélection : page, vue entière, inverser, tout désélectionner, ajouter à un album virtuel, propriétés |
| **Menu Outils** | Recherche avancée, carte, vue affichée sur la carte, itinéraire de la vue, statistiques, explorateur EXIF (V4), recherche visuelle (V4), carnets de voyages (V4), catalogues (V4), nuages, doublons, comparaison, diaporama, export, album virtuel, analyse des métadonnées, import des informations Apple |
| **Menu Affichage** | Thème sombre, chronologie, surveillance du dossier ouvert |
| **Menu Fichier** | Ouvrir, historiques des bibliothèques et des dossiers (§ 19), dossiers récents et favoris, vignettes hors ligne, cache des miniatures, nettoyage des caches obsolètes |
| **Menu Aide** | Diagnostic (dépendances, dont les facultatives de la V4, stockage, état de la source), raccourcis clavier, *À propos* (version, emplacements, licence MIT, attributions) |

---

## 1. Sélection multiple et actions groupées

![Sélection multiple](captures/v2/01_selection_multiple.png)

| Geste | Effet |
|---|---|
| **Ctrl + clic** | Ajoute la photo à la sélection, ou l'en retire |
| **Maj + clic** | Sélectionne toutes les photos entre la dernière photo cliquée et celle-ci, même sur plusieurs pages |
| **Ctrl + A** | Sélectionne toute la page |
| *Édition › Sélectionner toute la vue* | Sélectionne toutes les photos de l'album, de l'événement ou de la recherche |
| **Échap** | Tout désélectionne |
| Clic simple | Ouvre la visionneuse, comme avant |

Les photos sélectionnées sont encadrées en bleu et portent une coche. Le nombre de photos
sélectionnées s'affiche en bas à droite. La sélection est conservée quand on change de page ou
d'album ; elle est vidée quand on change de bibliothèque, de dossier ou de source.

La **barre de sélection**, au-dessus de la grille, propose les actions suivantes :
- ajouter aux favoris, ou retirer ;
- ajouter un ou plusieurs tags, ou retirer un tag ;
- ajouter à un album virtuel ;
- copier les fichiers vers un dossier, avec les mêmes garanties qu'en 1.4 : aucun fichier écrasé, sources intactes, progression, annulation ;
- exporter les métadonnées ;
- afficher les propriétés communes ;
- comparer deux photos ;
- lancer un diaporama ;
- **GPS** (5.0 ; mode dossier seulement) : donner la même position GPS à toutes les photos sélectionnées (JPEG, 500 au plus). La fenêtre « Localisation GPS de la sélection » vérifie chaque fichier et dit lequel est prêt, déjà géolocalisé ou refusé, et pourquoi. Elle propose la dernière position enregistrée et suit les mêmes trois temps que pour une photo : ① choisir, ② valider, ③ enregistrer. Par défaut, les photos qui ont déjà des coordonnées ne sont pas modifiées. Après confirmation, chaque photo est sauvegardée, écrite et vérifiée l'une après l'autre ; un échec ne touche que sa photo, et « Arrêter » s'arrête après la photo en cours. La liste donne ensuite l'état de chacune.

Quand la fenêtre est étroite, les boutons n'affichent plus que leur icône ; leur info-bulle donne leur rôle. Le bouton **« Tout désélectionner (Échap) »**, à droite, garde son texte (« Désélectionner » quand la place manque).

Les raccourcis de la grille sont rappelés sous la légende des vignettes, sur la ligne « Au clavier » : Ctrl+clic, Maj+clic, Ctrl+A, Échap, Espace, F T N I M B sur la vignette survolée, Page préc. / suiv. Le lien « Tous les raccourcis… » ouvre la liste complète (*Aide › Raccourcis clavier*). La visionneuse, la carte, le catalogue et la note affichent de même leurs raccourcis. *Affichage › Légende des vignettes et raccourcis clavier* masque ou rétablit la légende.

## 2. Analyse des métadonnées

Les critères photographiques (appareil, objectif, ISO, dimensions, GPS…), les statistiques, la
carte et les doublons s'appuient sur un **index des métadonnées**. Il se construit avec
*Outils › Analyser les métadonnées*, ou à la demande depuis la recherche, les statistiques ou la carte.

L'analyse fonctionne ainsi :
- **Lecture seule** : seuls les en-têtes des fichiers sont lus.
- **Incrémentale** : une seconde analyse ne relit que les fichiers ajoutés ou modifiés.
- **Annulable et reprenable** : interrompue, elle repart là où elle s'était arrêtée.
- **Progression affichée**, avec le temps restant estimé.

Une photo non encore analysée n'est **jamais** comptée comme « sans GPS » ou « sans EXIF » : la
recherche et les statistiques indiquent combien de photos restent à analyser.

## 3. Recherche avancée

![Recherche avancée](captures/v2/02_recherche_avancee.png)

*Outils › Recherche avancée…* (**Ctrl+Maj+F**).

Chaque ligne est un critère. On peut en ajouter autant qu'on veut, et choisir de les combiner
par **ET** (tous) ou par **OU** (au moins un). Les dates se saisissent au format `AAAA-MM-JJ` ou
`JJ/MM/AAAA`. Les nombres acceptent `2,8`, `f/2.8` ou `1/125`.

**Groupes (V4)** : *Ajouter un groupe* crée un bloc de critères combinés entre eux par ET ou par OU,
signalé par un trait de couleur. On écrit ainsi « (Canon **ou** Nikon) **et** ISO > 1600 ». Un
groupe peut en contenir un autre (trois niveaux au plus). Le nombre de photos correspondantes
s'affiche en haut à droite et se met à jour pendant la saisie. Les anciennes recherches
enregistrées et collections intelligentes s'ouvrent telles quelles.

| Famille | Critères |
|---|---|
| Général | nom du fichier, extension, type (photo/vidéo), légende, commentaire, événement, album, sous-dossier (mode dossier), tag, favori, note, mot-clé / personne / lieu Apple (après import) |
| Dates | date (le, avant, après, entre, année, mois, jour), date de prise de vue EXIF |
| Photo | largeur, hauteur, résolution (Mpx), orientation, ratio, taille du fichier, fabricant, modèle, objectif, focale (réelle ou 24×36), ouverture, temps de pose, ISO ; V4 : fabricant de l'objectif, flash déclenché, programme d'exposition |
| Lieux (V4) | pays, région, ville (noms de lieux GeoNames installés depuis la carte, calculés localement), latitude et longitude (zone GPS avec « entre ») |
| Autres | présence de coordonnées GPS, fichier RAW, présence de métadonnées EXIF |

Les champs ajoutés en V4 (flash, programme, fabricant de l'objectif) sont lus lors de la prochaine
analyse des métadonnées : les photos déjà analysées sont relues une fois, sans tout reconstruire.

Un critère qui n'existe pas pour la source ouverte n'est pas proposé. Par exemple, l'événement
ou la note n'existent pas pour un simple dossier : ces critères sont listés sous le formulaire.

Les résultats s'affichent dans la grille, avec le nombre de photos. L'entrée **Recherche
avancée** du panneau latéral permet d'y revenir. Les critères restent en mémoire : la fenêtre
s'ouvre avec les derniers utilisés.

![Résultats](captures/v2/03_resultats_recherche.png)

- **Enregistrer… › Enregistrer comme recherche** : la recherche apparaît dans *Recherches
  enregistrées* (panneau latéral) et dans le bouton *Recherches enregistrées* de la fenêtre.
- **Enregistrer… › Créer une collection intelligente** : voir § 5.

## 4. Chronologie

![Chronologie](captures/v2/04_chronologie_annees.png)

Entrée **Chronologie** du panneau latéral, dans les modes Bibliothèque et Dossier :
- **Années** : nombre de photos, photo représentative, périodes sans photo (« 2013 – 2015 »),
  années les plus riches, photos sans date exploitable.
- Clic sur une année : les **12 mois**, y compris les mois vides, grisés.
- Clic sur un mois : les **jours** ayant des photos.
- Clic sur un jour : ses photos dans la grille.

Le bouton **Retour** remonte d'un niveau. Le sous-titre indique les jours les plus riches de la
photothèque. Les miniatures sont chargées au fur et à mesure, comme dans la grille. Les dates
manquantes ou aberrantes (avant 1900, ou dans le futur) sont regroupées dans « Date inconnue ».

![Mois](captures/v2/05_chronologie_mois.png)

## 5. Albums virtuels et collections intelligentes

![Album virtuel](captures/v2/09_album_virtuel.png)

Un **album virtuel** regroupe des photos de plusieurs bibliothèques et dossiers, sans copier ni
déplacer aucun fichier : il ne contient que des références.

| Action | Comment |
|---|---|
| Créer, ajouter des photos | Sélection › **Album virtuel** (album existant ou nouveau), ou *Outils › Nouvel album virtuel* |
| Consulter | Source **Collections** (sélecteur de la barre supérieure) |
| Renommer, supprimer, propriétés | Clic droit sur l'album |
| Retirer des photos | Clic droit sur une photo, ou sélection › *Retirer de l'album* |
| Réorganiser | Sélection › flèches ‹ › |
| Retrouver des photos introuvables | Clic droit › *Retrouver les photos introuvables…* : chemin remplacé si le disque a changé de nom, sinon recherche par nom **et** taille dans le dossier choisi |
| Diaporama, copie, export | Clic droit sur l'album |

Supprimer un album virtuel ne supprime **aucune** photo. Les favoris et tags posés dans
Collections sont ceux de la photo d'origine.

Une **collection intelligente** (appelée *album intelligent* avant la V4) est un nom associé à
des critères de recherche, groupes ET / OU compris. Elle se recalcule à chaque ouverture : une
photo ajoutée aux favoris ou analysée y apparaît automatiquement. Elle se crée depuis la
recherche avancée et figure dans le panneau latéral. Le clic droit permet de modifier ses
critères, de la renommer, de la **dupliquer** (V4 : copie à modifier, l'originale reste
intacte) ou de la supprimer. Aucune de ces actions ne touche aux photos.

## 6. Carte des photos géolocalisées

![Carte](captures/v2/07_carte.png)

*Outils › Carte des photos géolocalisées*, ou *Carte* dans le groupe CARTOGRAPHIE. Les photos ayant
des coordonnées GPS (index des métadonnées, ou base Photos pour les bibliothèques Photos 5 à 10)
apparaissent en groupes recalculés selon le zoom. La carte fonctionne aussi disque débranché : elle
ne lit que l'index et le cache des vignettes.

**Fond de carte (2.9.2).** Tuiles OpenStreetMap téléchargées pour les zones affichées et gardées
dans le cache : une zone déjà vue reste visible hors ligne. La case *Fond de carte OpenStreetMap* (ou
le réglage correspondant) s'en passe ; la case *atténué* éclaircit le fond. Seule la zone regardée
est connue du serveur de tuiles ; aucune photo, aucune coordonnée de photo n'est envoyée. Réglages ›
Carte (V4) : *Tuiles nettes sur écran haute densité* (tuiles du zoom suivant recomposées, 4 fois plus
de téléchargements, désactivé par défaut), taille du cache et *Vider le cache des tuiles…*.

| Geste | Effet |
|---|---|
| Molette, double-clic, + / −, boutons | Zoom autour de la souris ; *Tout voir* recadre |
| Glisser | Déplacer la carte |
| Survol d'un groupe | Bulle de vignettes, dans l'ordre chronologique |
| Clic sur un groupe | Zoom sur le groupe et vignettes dans le bandeau sous la carte |
| Clic sur une vignette | La photo dans une visionneuse propre à la carte ; à sa fermeture, la carte se recentre sur la dernière photo vue et propose les photos proches |

**Noms de lieux (2.12).** Le bouton de la carte télécharge **une fois** les noms GeoNames (villes de
plus de 1 000 habitants, régions, pays ; CC BY 4.0, ≈ 8 Mo). La liste de gauche devient alors un
accordéon **pays › région › ville** ; le lieu d'une photo est la ville la plus proche à moins de 40 km,
sinon « Lieux isolés ». La recherche est locale. Sans ces noms, la liste est rangée par zone, secteur
ou lieu, avec les noms Apple quand la bibliothèque en a (§ 10) : iphotor n'invente pas de lieu.

**Filtres (2.11, 2.13).** Période *du … au …* (année, mois ou jour : 2012, 03/2012, 20/03/2012),
couleurs selon l'année avec légende, vignettes rangées par année. *Outils › Vue affichée sur la
carte* ne montre que l'album, l'événement ou le résultat affiché.

**Photos proches (2.11).** Touche **M** sur une vignette ou dans la visionneuse (aussi la pastille
📍 M au survol) : la carte se centre sur la photo, trace le cercle de recherche et ne garde que les
photos à moins de 1 km (100 m à 50 km) prises à ± 7 jours (± 1 jour à ± 1 an, ou toutes les années).
Dans la grille, le titre « Lieu : … » se clique pour revenir à la carte.

**Itinéraire (2.13, 2.14).** Tant que la case n'est pas cochée, une rangée « Itinéraire des photos datées, jour par jour » propose *Afficher l'itinéraire*, *▶ Lecture*, *Parcours…*, *Créer la vidéo…* et *Créer le carnet…* : un clic coche l'itinéraire puis lance l'action (5.0, utile en mode dossier). Case *Itinéraire* : les photos datées de la sélection (ou de toute la
carte filtrée) sont reliées dans l'ordre, une couleur par jour, avec des repères J1, J2…, des chevrons
de sens et la distance à vol d'oiseau. Le trajet relie des **arrêts** (photos à moins de 50 m et
30 min l'une de l'autre ; case *Arrêts* pour le tracé brut) ; le détail s'adapte au zoom. Les puces
J1…Jn isolent un jour, *Tous* les rétablit ; interrupteurs *Lignes*, *Flèches*, *Groupes* ;
**Lecture** fait avancer le trajet photo par photo ; le survol d'une vignette du bandeau montre sa
position, et inversement. L'itinéraire n'est pas une trace GPS réelle : il relie les photos.

| Bouton | Effet |
|---|---|
| *Afficher les photos dans la grille* | Photos du groupe choisi |
| *Copier les coordonnées* | Coordonnées du groupe dans le presse-papiers |
| *Ouvrir dans OpenStreetMap…* | Ouvre le navigateur après confirmation explicite, car la position est alors envoyée au site |
| *Parcours…* (4.1.1, barre de l'itinéraire) | Enregistre le parcours des jours affichés (plage horaire comprise) en **GPX**, **KML** ou **KMZ** (Google Earth), selon l'extension choisie : un tracé par journée, avec l'heure de chaque point, et les arrêts en points de passage. Le fichier ne contient ni photo ni chemin de fichier |

**Journées et carnet depuis la carte (V4).** Au-dessus de la liste de gauche, *Classer par* propose
*Lieux* ou *Journées*. Avec *Journées*, la liste range les photos géolocalisées par année, mois et jour,
avec les villes traversées si les noms de lieux sont installés. Avec *Lieux* (4.1.1), une ville
photographiée plusieurs jours se déplie en ses journées : un clic sur l'une d'elles trace
l'itinéraire de ce seul jour sur place. Un clic sur un jour trace son
itinéraire et met ses photos dans le bandeau ; un clic sur un mois ou une année trace tous ses jours,
et les puces J1, J2… isolent un jour. *Heures : de … à …*, dans la barre de l'itinéraire, limite
le jour à une plage horaire (14, 14:30 ou 14h30 ; une plage peut passer minuit) : itinéraire, bandeau
et carnet ne gardent que ces photos. **Créer le carnet…**, dans la barre de l'itinéraire, crée un
carnet de voyage avec les jours affichés (le jour isolé, ou tous). On peut y ajouter les photos sans
coordonnées prises ces jours-là. La fenêtre *Carnets de voyages* s'ouvre alors sur ce carnet : textes,
légendes, puis *Exporter…* en ODT, PDF ou Word, une journée par page.

**Itinéraire de la vue** (groupe CARTOGRAPHIE du panneau latéral) trace l'itinéraire des photos
affichées dans la grille : un album, un jour, une collection, un résultat de recherche… Dans la
chronologie, il porte sur l'année ou le mois affiché. Sans photo affichée, il ouvre la carte rangée
par *Journées*. Seules les photos **géolocalisées** apparaissent ; leurs coordonnées viennent de
l'analyse des métadonnées (*Outils*) ou de la bibliothèque Photos.

### Carnets de voyages (V4)

*Outils › Carnets de voyages…*, ou *Carnets de voyages* dans le groupe CARTOGRAPHIE du panneau
latéral. Un voyage réunit des photos par **journée**, avec vos textes et vos légendes. Il ne
contient que des **références** : aucune photo n'est copiée ni modifiée dans les sources.

1. Affichez ou sélectionnez les photos du voyage : un jour ou un mois de la chronologie, une
   collection, un album, une recherche par pays ou par période, les photos d'un itinéraire de la
   carte…
2. *Nouveau voyage…* : choisissez la sélection ou la vue affichée, puis donnez un nom. Les
   vidéos sont ignorées.
3. Les photos sont rangées par jour de prise de vue. Le numéro suit le calendrier : le 5 juillet
   est le « Jour 3 » d'un voyage commencé le 3, même sans photo le 4. Les photos sans date forment
   une dernière section, « Sans date ».

| Élément | Ce qu'on y règle |
|---|---|
| *Présentation du carnet* | Texte d'introduction ; cartes, noms des arrêts, réglages des photos ; 1, 2 ou 3 photos par ligne, ou **1 photo par page** (centrée, marges réduites, copie plus nette) ; *Ajouter des photos…* |
| Une journée | Titre facultatif et récit (une ligne vide sépare deux paragraphes) ; *Voir ces photos dans la grille* |
| Une photo | Légende du carnet ; *Écarter cette photo du carnet* ; *Plus tôt / Plus tard* (ordre dans la journée) ; *Retirer du voyage* |

Textes et légendes sont enregistrés dans `projets.sqlite3`, dans le dossier de données d'iphotor,
jamais dans les photos. Supprimer un voyage ne supprime aucune photo.

**Arrêts et distances.** Les photos prises à moins de 50 m et 30 minutes d'écart forment un arrêt.
La distance d'une journée est la somme, à vol d'oiseau, des écarts entre arrêts successifs. Une
photo sans coordonnées reste dans sa journée, sans position sur la carte. Les noms des arrêts
viennent de la liste locale des villes (GeoNames), si elle a été téléchargée depuis la carte.

**Export.** *Aperçu* ouvre le carnet en page web dans le navigateur (copie temporaire).
*Exporter…* propose quatre formats :

| Format | Résultat |
|---|---|
| Page web (HTML) | Un dossier « Carnet - nom » : `index.html` et un dossier `images`. Aucune ressource distante ; imprimable en A4 |
| ODT | Document LibreOffice / OpenOffice, A4 |
| DOCX | Document Word, A4 |
| PDF | Produit par LibreOffice à partir de l'ODT ; grisé si LibreOffice n'est pas installé |

Les photos du carnet sont des **copies réduites** (1 400 à 2 000 pixels), redressées et **sans
métadonnées** : ni EXIF ni coordonnées GPS. Les cartes du carnet sont composées uniquement à partir
des tuiles **déjà en cache** : rien n'est téléchargé pendant l'export. Une zone jamais affichée
dans la carte d'iphotor apparaît en fond uni, avec une note dans le carnet. L'attribution
« © les contributeurs d'OpenStreetMap » figure sur les cartes et dans le pied du carnet.

### Vidéo d'un itinéraire ou d'un carnet (4.1)

Une vidéo MP4 du voyage, fabriquée sur l'ordinateur. Elle demande le programme `ffmpeg`
(`sudo apt install ffmpeg` sous Debian, `winget install Gyan.FFmpeg` sous Windows). Sans lui, la
commande reste visible et explique comment l'installer.

**Deux entrées, un même dialogue :**

| Depuis | Commande | Ce que reprend la vidéo |
|---|---|---|
| La carte | itinéraire affiché › *Créer la vidéo…* | les journées montrées (ou une seule), la plage horaire, les arrêts ; en option (décochée par défaut), les photos sans coordonnées prises ces jours-là |
| Un carnet de voyage | *Exporter… › Vidéo (MP4)…* | l'ordre du carnet, son nom et son texte de présentation, les titres et textes des journées, les légendes ; les photos écartées restent absentes |

**Contenu de la vidéo :**
1. le titre, la période et une photo en fond ; le nombre de photos, de journées et la distance
   sont ceux de la vidéo (photos décochées exclues) ; avec un carnet, son texte de présentation,
   avec le temps de le lire ;
2. la carte du voyage, avec le tracé de chaque journée ;
3. pour chaque journée :
   - un intertitre : « Jour 3 », la date, les villes et la distance ; avec un carnet, le titre et le texte du jour, avec le temps de les lire ;
   - la carte du jour, qui avance d'arrêt en arrêt ;
   - les photos de chaque arrêt ;
4. le parcours complet sur la carte du voyage, sans les points des arrêts (4.1.1) ;
5. une image de fin, avec l'attribution OpenStreetMap.

Chaque photo porte un bandeau discret : date, heure, lieu (si les noms de lieux sont installés) et
légende du carnet. Les vidéos de la photothèque sont représentées par une image tirée du fichier.

**Réglages** (mémorisés) :
- contenu : carte et photos, ou diaporama seul ;
- taille : 1080p ou 720p ; 25 ou 30 images par seconde ;
- durée par photo : 2 à 8 s ; fondu : 0 à 1 s ;
- photos par arrêt : toutes, ou au plus N ;
- zoom lent et bandeau ;
- musique : un fichier audio de votre choix, répété s'il est trop court, avec un fondu à la fin.
  Vous restez responsable des droits sur cette musique.

Le dialogue affiche la durée estimée et le nombre de tuiles de carte absentes du cache. L'export ne
télécharge rien : les cartes gardent leur zoom détaillé, et une tuile absente du cache est remplacée
par la partie agrandie d'une tuile moins détaillée qui s'y trouve (jusqu'à quatre niveaux au-dessus),
plus floue mais à sa place (4.1.1). Une zone jamais affichée dans la carte apparaît en fond uni.

> **Nouveautés 4.1.3 :** préchargement allégé, choix du zoom maximal des cartes et contexte Wikipédia.

Le bouton **« Préparer les tuiles… »** calcule les tuiles de la vue d'ensemble et des journées, puis
télécharge sur confirmation seulement celles encore inutilisables : ni la tuile exacte ni un ancêtre
`upscale` disponible (deux connexions au maximum, annulation possible, limite de 1 000 tuiles). Il
recalcule ensuite les absentes pour les réglages actuels.

Le choix **Zoom** du dialogue est mémorisable : **Auto (16 maximum)**, **15**, **16** ou **17**. Un zoom
plus faible réduit le nombre de tuiles et le temps de téléchargement, au prix d'une carte moins
détaillée ; un zoom plus élevé améliore la netteté mais peut allonger le préchargement. La durée
affichée concerne le MP4, pas le temps réseau. Zoomer et afficher les zones dans la carte reste aussi
possible.

**Contexte Wikipédia (4.1.3).** Le bouton **« Contexte Wikipédia… »** propose un nom de lieu,
souvent déduit localement du titre. Vous pouvez le corriger ; une confirmation précise que seul ce nom
est envoyé à `fr.wikipedia.org` — jamais les coordonnées GPS, les photos ou les chemins. Le court
extrait français est affiché pour relecture avant insertion, puis enregistré dans
`wikipedia/wikipedia.json`. Sur la première diapo, il remplace la période redondante et affiche le
titre de l'article, son URL et la mention « extrait raccourci ». La recherche est une action séparée ;
la fabrication du MP4 n'utilise que le texte déjà relu et reste hors ligne.

**Vignette de parcours (4.1.4).** En mode **Carte et photos**, chaque photo porte en bas à droite
une petite carte du parcours du jour, avec un repère à sa position GPS réelle. La vignette réutilise
la carte du jour déjà préparée ; l'export ne télécharge rien. Les photos sans coordonnées conservent
le parcours sans repère inventé. La vignette est placée au-dessus du bandeau pour ne pas masquer les
légendes, et l'attribution OpenStreetMap reste visible. Elle n'est pas ajoutée en diaporama seul.

**Choix des photos.** *Choisir les photos…* montre toutes les photos dans l'ordre exact de la vidéo,
groupées par journée. Chacune a une case cochée en dessous : décochez celles qui ne doivent pas y
figurer. Un clic sur la vignette fait de même. *Retour* garde vos choix ; *Continuer…* demande où
enregistrer le fichier.

**Commentaire d'une photo (5.0).** Sous chaque case, une zone de texte libre reçoit un commentaire
facultatif. Dans la vidéo, il s'écrit en bas de la photo, centré dans un cadre sombre, au-dessus du
bandeau (date, lieu), sur quatre lignes au plus ; la vignette de carte se place au-dessus. Une
photo commentée reste à l'écran le temps de lire son commentaire (jusqu'à 9,5 s) ; sinon, la durée
par photo choisie. Tab passe à la photo suivante. Les commentaires sont gardés même après *Retour*,
et d'une vidéo à l'autre, dans les données d'iphotor (`commentaires-video.json`) : ils ne sont
jamais écrits dans les photos.

**Fabrication.** Elle se fait en arrière-plan, avec la progression et le temps restant. *Annuler*
ne laisse aucun fichier. Le bilan donne la durée, la taille, les photos illisibles et les tuiles
absentes, avec *Ouvrir la vidéo* et *Ouvrir le dossier*. Quitter iphotor pendant une fabrication
demande une confirmation.

**Sablier du bouton (4.1.5).** Dès le clic sur **« Créer la vidéo… »**, le bouton affiche un
petit sablier et se désactive pendant les réglages puis la fabrication. Cela signale que la demande
est prise en compte et évite de lancer plusieurs exports. L’icône et l’état normal reviennent à la
fin, à l’annulation ou en cas d’erreur ; une carte fermée puis recréée pendant la tâche reprend le
même état.

La vidéo est un **nouveau fichier**, dans le dossier que vous choisissez : les photos ne sont ni
copiées ni modifiées. Pendant la fabrication, rien n'est envoyé ni téléchargé ; un éventuel
préchargement des tuiles ou une recherche Wikipédia a été demandé séparément.

### Catalogues (V4)

*Outils › Catalogues…*, ou *Catalogues* dans le groupe PUBLICATION du panneau latéral. Un catalogue
présente une sélection de photos sous forme de document. Il ne contient que des **références** :
aucune photo n'est copiée ni modifiée dans les sources.

*Nouveau catalogue…* part de l'une de ces sources :
- **la sélection** ;
- **la vue affichée** : collection, album, période ou jour de la chronologie, recherche par pays,
  photos d'un itinéraire de la carte… ;
- **un voyage** des carnets de voyages, avec ses légendes.

On y choisit aussi l'un des six modèles :

| Modèle | Présentation |
|---|---|
| Classique | Grille de photos avec légendes et dates |
| Éditorial | Grandes photos, titre au-dessus, texte dessous, mise en page aérée |
| Chronologique | Une partie par année, puis mois et jours |
| Géographique | Une partie par pays, puis régions et villes ; « Lieu inconnu » pour le reste |
| Voyage | Une étape par journée, arrêts, cartes des étapes |
| Technique | Une fiche par photo : la photo et ses informations EXIF détaillées |

**Photos** (colonne du milieu). La liste suit l'ordre du document :
- *↑ ↓* (ou Alt+↑ / Alt+↓), *Début*, *Fin* et *Trier* changent l'ordre ;
- *Écarter / reprendre* (ou Suppr) retire une photo du document en la gardant dans le catalogue ;
- *Retirer…* l'enlève du catalogue.

Plusieurs photos peuvent être sélectionnées à la fois.

**Onglet *Mise en page*** :
- modèle ;
- titre, sous-titre, introduction et pied de page (répété en bas de chaque page) ;
- nombre de colonnes et taille des vignettes ;
- portrait ou paysage ;
- page de couverture ;
- numérotation des photos et des pages.

Changer de modèle reprend ses colonnes, sa taille de vignettes et ses informations. Les textes,
l'orientation et la couverture sont conservés.

**Onglet *Informations*** : les informations affichées pour chaque photo, parmi titre, légende, date et
heure, lieu, pays et ville, appareil, objectif, focale, ouverture, vitesse, ISO, dimensions et nom du
fichier. Une information inconnue n'est **jamais inventée** : elle est omise, ou marquée « non
renseigné » dans les fiches du modèle Technique.

**Onglet *Photo*** : aperçu, informations connues, **légende propre au catalogue** (gardée par iphotor,
jamais écrite dans la photo) et *Utiliser comme couverture*.

**Aperçu** produit le document tel qu'il sera exporté, dans un dossier temporaire : le PDF si
LibreOffice est installé, sinon la page web. **Exporter…** propose les mêmes formats que les
carnets : page web autonome, ODT, DOCX et PDF. Les photos y sont des copies réduites, sans
métadonnées.

## 7. Comparaison

![Comparaison](captures/v2/08_comparaison.png)

Sélectionnez deux photos (Ctrl+clic) puis **Comparer**. La comparaison se lance aussi depuis la
fenêtre des doublons.

**Côte à côte** :
- zoom (molette) et déplacement (glisser) synchronisés ;
- boutons *Ajuster* et *100 %* ;
- *Inverser* les deux photos.

**Rideau** : une seule image dont la séparation se déplace à la souris.

Le tableau du bas compare fichier, dimensions, dates, taille, appareil, objectif et réglages ;
les différences sont en bleu. Les images sont chargées à une taille adaptée à l'écran, au plus
2 600 px, pour ménager la mémoire.

## 8. Doublons

![Doublons](captures/v2/10_doublons.png)

*Outils › Rechercher les doublons…*. L'analyse porte sur la sélection (si au moins 2 photos sont
sélectionnées), sinon sur la vue ou sur toute la source. Trois niveaux :

| Niveau | Signification |
|---|---|
| **Contenu identique** | Empreinte SHA-256 égale : même fichier, quel que soit son nom ou son emplacement |
| **Quasi-identiques** | Empreinte visuelle à 6 bits d'écart ou moins sur 64 : même image redimensionnée, recompressée ou légèrement retouchée |
| **Photos proches** | Jusqu'à 12 bits d'écart, entre photos voisines dans le temps : même série de prises de vue. Ce ne sont **pas** des doublons. |

**Aucune suppression n'est proposée.** On peut :
- prévisualiser une photo ;
- en comparer deux ;
- afficher le groupe dans la grille ;
- **copier les versions retenues** vers un dossier choisi.

Les empreintes calculées sont conservées : une nouvelle analyse est bien plus rapide. Les
derniers résultats se rouvrent avec *Outils › Derniers résultats de doublons*.

### Recherche visuelle (V4)

*Outils › Recherche visuelle…*, panneau latéral (*ANALYSE*), ou clic droit sur une photo ›
*Photos ressemblantes…*. Elle retrouve des photos qui se ressemblent sans connaître leur nom, leur
date ou leur lieu : une même photo recadrée ou recompressée, les prises d'une même scène, des
ambiances ou des paysages voisins.

**Tout est calculé sur l'ordinateur.** Aucune photo ni aucune empreinte n'est envoyée. La fonction
est **désactivée par défaut** (case *Activer la recherche visuelle*) : tant qu'elle l'est, rien n'est
calculé et iphotor démarre comme avant.

| Modèle | Ce qu'il compare | Besoin |
|---|---|---|
| *Empreinte visuelle (intégrée)* | couleurs, disposition, contours | rien de plus que Pillow |
| *DINOv2 (modèle local)* | contenu de l'image : rapproche aussi des scènes semblables | modules facultatifs `onnxruntime` et `numpy` (Debian : `sudo apt install python3-onnxruntime python3-numpy`) ; modèle de 24 Mo téléchargé une fois (*Télécharger le modèle…*), vérifié par son empreinte SHA-256. Modèle DINOv2 de Meta, licence Apache 2.0 |

1. **Indexer** : iphotor calcule l'empreinte de chaque photo, en arrière-plan ; l'application reste
   utilisable. *Arrêter* interrompt ; le prochain *Indexer* reprend où il s'était arrêté et ne
   recalcule que les photos nouvelles ou modifiées. *Tout réindexer* recommence ; *Voir les photos
   non analysées* montre les fichiers introuvables ou dans un format non pris en charge.
2. **Chercher** : *Photo sélectionnée* (la photo choisie dans la grille) ou *Image sur le disque…*
   (n'importe quelle image, qui n'est que lue et jamais importée). Réglages : nombre de résultats,
   *Exclure la photo source*.
3. Chaque résultat porte un **pourcentage** et une appréciation : 100 % pour une image identique,
   0 % pour une photo aussi éloignée que la photo « moyenne » de la source. *Identique ou presque*,
   *très proche*, *proche*, *ressemblance*, *lointaine*. Clic : la photo en grand ;
   *Afficher dans la grille* : les résultats comme une vue.

L'index visuel est un fichier à part dans le cache d'iphotor (`visuel.sqlite3`, à côté de l'index
des métadonnées). *Supprimer l'index visuel…* n'efface que ce fichier : **aucune photo n'est
supprimée ni modifiée**.

**Limites.** L'empreinte intégrée ne comprend pas le sujet : deux plages de couleurs différentes
peuvent l'échapper, une photo éclaircie ou retournée peut descendre dans le classement. DINOv2
reconnaît mieux les scènes, mais n'est pas une recherche par mots (on ne peut pas taper « chat ») ;
il est plus lent (environ 0,1 s par photo, plusieurs cœurs du processeur). Sur une vraie photothèque,
l'empreinte intégrée reste approximative : pour retrouver des scènes, préférez DINOv2.

**onnxruntime de Debian.** La version de Debian 13 (1.21) ne sait pas exécuter la variante int8 du
modèle. *Télécharger le modèle…* installe alors la variante uint8 (même modèle, même taille),
choisie automatiquement, avec son propre index. Si vous changez d'onnxruntime (pip ou Debian), il
faudra peut-être réindexer.

## 9. Statistiques

![Statistiques](captures/v2/06_statistiques.png)

*Outils › Statistiques*. La portée se choisit : source entière, vue affichée ou sélection.

L'écran (refait en 2.10) présente des cartes en deux colonnes : *Dans le temps*, *Technique photo*,
*Stockage*, *Santé de la photothèque*.

- **Indicateurs** : photos, vidéos, RAW ; tailles totale, médiane et P90 ; part géolocalisée ;
  photos sans date, sans EXIF ; dates à vérifier ; fichiers sans taille connue.
- **Graphiques** : photos par année (part géolocalisée en foncé, échelle logarithmique au choix) et
  par mois ; jour de la semaine × heure ; périodes sans photos ; lieux ; appareils, appareil principal
  de chaque année, boîtier × objectif ; ISO, focales, ouvertures, vitesses ; orientation, format,
  extensions (photos et vidéos séparées), tailles, plus gros fichiers.
- **Santé de la photothèque** : doublons exacts, rafales, paires RAW + JPEG, dates à vérifier.
- **Filtrage croisé** : un clic sur une barre, une case ou un indicateur filtre tout l'écran ; les
  filtres se cumulent (pastilles, ✕ pour en retirer un). La barre de filtres (V4) propose aussi
  Année, Appareil, Format et Lieu, et *Tout afficher*. *Voir ces N photos dans la grille*.
- **Couverture** (V4) : sous chaque carte EXIF, « Renseigné pour N des M photos analysées ». Aucune
  valeur n'est estimée.
- **Qualité de l'index** : part analysée, avec EXIF, GPS, objectif, dimensions, empreinte ; date de
  la dernière analyse.
- **Exporter…** : instantané en Markdown, CSV ou JSON.

Tout est calculé à partir de l'index local, sans relire les fichiers. Le résultat est mis en
cache tant que rien ne change.

### Explorateur EXIF (V4)

*Outils › Explorateur EXIF*, ou *Explorateur EXIF* dans la rubrique ANALYSE du panneau latéral.
- À gauche, les champs : appareils, objectifs, fabricants d'objectifs, focales, ouvertures, ISO,
  vitesses, flash, programmes d'exposition. Chacun indique sa **couverture**, c'est-à-dire la part
  des photos analysées où il est renseigné.
- À droite, la répartition du champ choisi : nombre de photos, part, mois de **première** et de
  **dernière** utilisation. En dessous, l'**évolution par année** des valeurs principales.
- Double-clic sur une valeur (ou *Voir les photos*) : ses photos dans la grille.
- Deux valeurs sélectionnées (Ctrl+clic), puis *Comparer* : effectifs, période d'utilisation et
  réglages typiques (focales, ouvertures, ISO, vitesses, flash) de chacune.

Aucune valeur n'est estimée : une donnée absente reste inconnue, et le titre indique combien de
photos analysées ont la donnée.

## 10. Mots-clés, personnes et lieux des bibliothèques Apple

*Outils › Importer mots-clés, personnes et lieux Apple…* (mode Bibliothèque). Les bases Apple
qui contiennent ces informations sont **copiées dans le cache** puis lues ; elles ne sont jamais
ouvertes sur place :
- `Library.apdb`, `Properties.apdb` et `Faces.db` pour iPhoto 9.x ;
- `photos.db` pour Photos 1 à 4 ;
- `Photos.sqlite` pour Photos 5 à 10 (mots-clés, personnes et lieux : « ville, région, pays » calculés par Photos).

Les tables sont détectées : une information absente est ignorée, rien n'est inventé.

Les termes importés :
- s'affichent sous la photo dans la visionneuse ;
- servent de critères dans la recherche avancée ;
- donnent leurs noms aux lieux de la carte.

Cette lecture est **expérimentale** : elle a été vérifiée sur des bases de test reproduisant les
schémas connus, pas sur des bibliothèques réelles de toutes les versions.

## 11. Diaporama

*Outils › Diaporama*. Il porte sur la sélection (si plusieurs photos sont sélectionnées) ou sur
la vue ; il se lance aussi par clic droit sur un album virtuel. Il s'ouvre en plein écran et les
images sont adaptées à l'écran, avec préchargement de la suivante.

| Touche | Effet |
|---|---|
| Espace | Pause / reprise |
| ← → (ou clic gauche / droit) | Photo précédente / suivante |
| + / − | Intervalle (1 à 60 s, mémorisé) |
| I | Informations sur la photo |
| L | Boucle |
| F | Plein écran |
| Échap | Quitter |

L'ordre aléatoire se règle avec la clé `slideshow_order` (`"random"`) de `config.json`.

## 12. Export des métadonnées

![Export](captures/v2/11_export.png)

*Outils › Exporter les métadonnées…*. L'export est aussi accessible depuis la barre de sélection
et le clic droit sur un album virtuel.

On choisit :
- la portée : sélection, vue ou source entière ;
- le format : **CSV** (séparateur « ; », UTF-8, pour un tableur) ou **JSON** ;
- les champs à exporter.

Le fichier n'est écrit qu'à l'emplacement choisi, et jamais dans une source.

## 13. Dossiers

| Fonction | Où |
|---|---|
| **Dossiers récents** | *Fichier › Dossiers récents* |
| **Dossiers favoris** | *Fichier › Dossiers favoris* : ajouter ou retirer le dossier ouvert |
| **Changements depuis la dernière visite** | À l'ouverture d'un dossier, la barre d'état indique le nombre d'images nouvelles, disparues ou modifiées |
| **Surveillance** | *Affichage › Surveiller le dossier ouvert* : relit la liste des fichiers toutes les 30 s et signale un changement ; F5 actualise. Facultative, et passive : aucun fichier n'est modifié, aucun processus ne reste en arrière-plan après fermeture |

Les fichiers RAW (CR2, NEF, ARW, DNG, PEF, SRW) et HEIC sont maintenant affichés en mode dossier.
Un format qui ne peut pas être décodé est signalé sur sa vignette.

## 14. Disques externes

Une bibliothèque sur disque externe est surveillée toutes les 5 s. Si le disque disparaît :
- la barre d'état le signale ;
- l'index reste consultable ;
- les vignettes en cache restent visibles ;
- la visionneuse affiche un message clair.

Au retour du disque, les fichiers sont relus automatiquement. Aucun chemin n'est supposé valide
simplement parce qu'il figure dans l'index : l'existence est vérifiée à chaque accès.

## 15. Maintenance et diagnostic

- **Aide › Diagnostic** : dépendances obligatoires et facultatives, emplacements et tailles du
  stockage local, état de la source, couverture des métadonnées, références introuvables des
  albums virtuels.
- **Fichier › Nettoyer les caches obsolètes…** : supprime l'index et les miniatures des
  bibliothèques qui n'existent plus et ne sont pas récentes. Seul le cache est concerné.
- **Ligne de commande** :
  - `iphotor --diagnostic` : nouveau ;
  - `--verifier`, `--reindexer`, `--bibliotheque` : inchangés.

---

## 16. Nouveautés de la version 2.2 : Photos 5 à 10

| Fonction | Où / comment |
|---|---|
| **Version détectée** | la version de Photos (5 à 10) et de macOS est lue dans la base ; elle s'affiche dans la liste des bibliothèques (« Photos 8 · indexée ») et dans *Aide › À propos de la photothèque*. Une version plus récente que Photos 10 s'ouvre avec un avertissement. |
| **Originaux dans iCloud** | avec « Optimiser le stockage », l'original n'est pas sur le Mac : iphotor affiche l'aperçu local de Photos. Album spécial « Originaux dans iCloud » ; une photo sans original ni aperçu apparaît dans « Fichiers introuvables ». |
| **Photothèque partagée** | Photos 8 et plus : album spécial « Photothèque partagée ». |
| **Photos masquées** | non affichées, comme dans Photos ; leur nombre est indiqué dans *Aide › À propos de la photothèque*. |
| **Mots-clés, personnes et lieux** | *Outils › Importer mots-clés, personnes et lieux Apple…* lit `ZKEYWORD`, `ZPERSON`, `ZDETECTEDFACE` et, depuis la 2.3, les lieux géocodés par Photos (`ZREVERSELOCATIONDATA`) : « Lyon, Auvergne-Rhône-Alpes, France ». |
| **Description** | reprise comme commentaire de la photo. |
| **Coordonnées GPS (2.3)** | la position enregistrée par Photos complète celle des EXIF : la carte montre aussi les photos dont l'original est resté dans iCloud, et s'ouvre avant toute analyse des métadonnées. La fenêtre d'informations d'une photo l'affiche quand le fichier n'a pas de GPS. |
| **Live Photos, RAW+JPEG** | déjà un seul élément dans ces bases : une seule vignette par photo. |
| **Non lus** | albums intelligents, albums partagés, souvenirs. |

Le format d'Apple n'est pas documenté : la lecture a été vérifiée sur une bibliothèque de test
par version, pas sur toutes les bibliothèques réelles.

## 17. Nouveautés de la version 2.1

| Fonction | Où / comment |
|---|---|
| **Bibliothèques Photos 5 et suivantes** (macOS 10.15+) | *Ouvrir une bibliothèque…* : première lecture (photos, vidéos, albums, dossiers, favoris, moments → événements), complétée en 2.2 (voir § 16). |
| **Zoom dans la visionneuse** | molette ou + / − ; **0** ajuste ; **1** ou **double-clic** = 100 % ; glisser pour se déplacer. Au-delà de la résolution chargée, le fichier est relu en pleine résolution (aperçu RAW compris) pour juger la netteté. |
| **Taille des vignettes** | curseur en bas à droite (100 à 400 px), mémorisé. Au-delà de 200 px, un cache de vignettes 400 px est utilisé. |
| **Tri (bibliothèque)** | liste « Trier » au-dessus de la grille : ordre de la vue, date (anciennes / récentes d'abord), note, nom. |
| **Défilement continu** | *Affichage › Défilement continu* : plus de pages ; les photos se chargent en défilant, seules les vignettes proches de la zone visible restent en mémoire. |
| **Fichiers introuvables** | entrée du panneau gauche (bibliothèque) : vérifie la présence de chaque fichier et affiche les photos manquantes ; clic droit : revérifier, copier la liste des chemins. Utile avant de débrancher un disque. |
| **Recherche par tag** | taper `#` puis le début du tag dans la barre de recherche : liste d'autocomplétion (↑ ↓ Entrée). `tag:nom` fonctionne aussi. |
| **Notes personnelles** | touche **N**, bouton *Note* de la visionneuse ou clic droit. Stockées dans `annotations.sqlite3` (jamais dans la photo), affichées sous la photo, critère « Note personnelle » de la recherche avancée, champ de l'export. |
| **Renommer un tag** | clic droit sur le tag › *Renommer le tag…* ; un nom existant fusionne les deux tags. |
| **Panier d'export** | touche **B**, bouton *Panier* de la barre de sélection ou clic droit : photos de plusieurs albums, bibliothèques et dossiers. *Collections › Panier d'export* › clic droit : tout copier, exporter, diaporama, vider (les photos ne sont jamais touchées). |
| **Copie renommée et convertie** | fenêtre *Copier vers un dossier* : motif de nom (`{date}`, `{AAAA}`, `{MM}`, `{JJ}`, `{heure}`, `{legende}`, `{nom}`, `{compteur:3}`), conversion en JPEG (HEIC, PNG, TIFF, RAW…), réduction à une taille maximale. EXIF conservé, orientation appliquée, aucun écrasement. |
| **Galerie HTML** | *Exporter les métadonnées* › format *Galerie HTML* : un nouveau dossier avec `index.html`, miniatures et images réduites (les originaux ne sont pas copiés). Thème clair / sombre automatique. |
| **Doublons entre bibliothèques** | *Rechercher les doublons* propose d'inclure les autres bibliothèques récentes dont les empreintes sont déjà calculées (seul leur cache est lu). La « fusion » consiste à copier les versions retenues : rien n'est supprimé. |
| **À propos de la photothèque** | *Aide › À propos de la photothèque* : contenu, période couverte, appareils détectés (EXIF), plus grandes photos et plus gros fichiers. |

---

## 18. Panneau latéral, grille et écran principal (2.6 à 2.15, V3)

| Fonction | Où / comment |
|---|---|
| **Accordéon** (2.6) | Un clic sur une rubrique la déplie ou la replie et referme ses voisines. *Toutes les photos* se déplie par année puis par mois ; *Albums* suit la hiérarchie des dossiers d'albums ; *Dossiers* montre les dossiers du disque qui contiennent les originaux. Clic droit : copier la branche vers un dossier |
| **Groupes et repli** (V3) | Rubriques rangées par groupes (EXPLORER, ORGANISATION, EMPLACEMENTS, COLLECTIONS, ANALYSE, CARTOGRAPHIE, PUBLICATION) ; la rubrique active porte une barre d'accent ; <kbd>F9</kbd> replie le panneau en colonne d'icônes |
| **Mode dossier** (2.6) | Ouvrir un dossier montre toujours ses sous-dossiers ; décocher *Inclure les sous-dossiers* limite l'affichage au dossier en cours |
| **Défilement continu** (2.15) | Par défaut ; une pastille indique le mois, l'année et le rang pendant le défilement. En mode pages : clic sur « Page n / N » ou <kbd>Ctrl</kbd>+<kbd>G</kbd> pour aller à une page, <kbd>Ctrl</kbd>+<kbd>Début</kbd> / <kbd>Fin</kbd> (2.9) |
| **En-têtes de mois** (V3) | La grille est découpée par mois de prise de vue |
| **Légendes** (2.9.1, 2.15) | Titre, date et fichier sur trois lignes mesurées ; une légende commune à toute la vue n'est écrite qu'une fois, sous le titre |
| **Bulle d'informations** (2.9.1) | Au survol prolongé d'une vignette : titre, date, fichier, événement, note, tags, début du commentaire |
| **Pastilles** (2.15, 2.15.1) | Format (RAW, RAW+JPG), épingle GPS, note, vidéo, « Fichier introuvable » ; au survol : case de sélection, cœur favori, 📍 M (photos proches). Légende au-dessus de la grille (*Masquer ×*, ou *Affichage › Légende des pastilles des vignettes*) |
| **Raccourcis** (2.15) | <kbd>Espace</kbd> : la photo survolée en plein écran ; <kbd>M</kbd> : photos proches ; <kbd>N</kbd> : note ; <kbd>B</kbd> : panier ; <kbd>F</kbd> : favori. Liste complète : *Aide › Raccourcis clavier* |
| **Fichiers introuvables** (2.15) | Comptés en bas du panneau (vérification en arrière-plan) : *Afficher*, *Retrouver…* (par nom, et par taille si elle est connue, dans un dossier choisi ; résultat dans un album virtuel « Retrouvés — … »), *⋯* (revérifier, copier la liste) |
| **Lecture seule expliquée** (2.15, 5.0) | Raison dans la barre d'état (par conception, disque verrouillé, sans droit d'écriture), détail au clic. En mode dossier, sur un disque inscriptible : « Lecture seule · sauf GPS sur demande » (V5). Le détail donne la seule exception (coordonnées GPS d'un JPEG du mode dossier, sur demande, avec sauvegarde vérifiée), le journal des modifications et les dossiers de sauvegarde |
| **Thèmes et réglages** (V3) | Thème sombre *Photo Library Studio* par défaut au premier lancement, thème clair au choix ; fenêtre **Réglages** (<kbd>Ctrl</kbd>+<kbd>,</kbd>) : thème, panneau, barre d'outils, grille, carte, cache |
| **Écrans haute densité** (2.8, 2.9) | Fenêtre maximisée ; échelle lue dans `Xft.dpi` (ou variable `IPHOTOR_SCALE`) ; fenêtres secondaires ajustées à leur contenu |

## 19. Consultation hors ligne et historiques (2.7, 2.16, 2.17)

**Vignettes hors ligne (2.7).** Quand la bibliothèque est branchée, iphotor prépare en arrière-plan
la vignette de chaque photo qui n'en a pas encore (*Fichier › Conserver les vignettes de toute la
bibliothèque (hors ligne)*, activé par défaut). Disque débranché, toutes les vues montrent donc un
aperçu. Si une photo est introuvable, la visionneuse affiche la vignette conservée et le **dernier
emplacement connu** (bibliothèque, chemin du fichier et de l'original).

**Historique des bibliothèques (2.16).** *Ouvrir ▾*, *Fichier* ou <kbd>Ctrl</kbd>+<kbd>H</kbd>,
rubrique *Historique des bibliothèques* de la source *Collections* : toutes les photos de toutes les
bibliothèques déjà ouvertes, des plus récentes aux plus anciennes, une entrée par année. Les
vignettes viennent du cache de chaque bibliothèque, même disque débranché. Clic : la photo si sa
bibliothèque est accessible, sinon son nom et son emplacement, avec l'offre de l'ouvrir. Clic
droit : *Ouvrir sa bibliothèque* ; sur l'entrée : *Relire l'historique*.

**Historique des dossiers (2.17).** *Ouvrir ▾*, *Fichier* ou <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>H</kbd> :
les images de tous les dossiers déjà ouverts, d'après la liste gardée à chaque visite (date EXIF si
connue, sinon date du fichier). Clic : l'image si elle est accessible, sinon son dossier et son
emplacement. Clic droit : *Ouvrir son dossier*.

Les historiques ne lisent que les fichiers d'iphotor ; ils ne relisent aucune bibliothèque.

## 20. Visionneuse (2.7, 2.8, 2.15, V3, 4.1)

| Fonction | Où / comment |
|---|---|
| **Fenêtre sombre** (V3) | Dans les deux thèmes ; la barre supérieure, posée sur la photo, s'efface après 2 s |
| **Panneau d'informations** (V3) | Touche <kbd>I</kbd> : date, appareil, réglages, dimensions, lieu (GeoNames si installé) ; la fenêtre EXIF complète reste accessible |
| **Mini-carte de la fenêtre EXIF** (4.1.1) | Pour une photo géolocalisée, en haut de la fenêtre EXIF : vue locale détaillée centrée sur le point et, en encart, la région, avec un cadre rouge qui situe la vue. Tuiles déjà en cache seulement, rien n'est téléchargé ; une zone jamais affichée dans la carte reste en fond uni. Un clic ouvre la carte d'iphotor autour de la photo |
| **Localisation GPS…** (5.0) | Bouton de la fenêtre EXIF, et du panneau d'informations de la visionneuse (au-dessus de « Toutes les informations EXIF… »). Il dit si le fichier pourra recevoir des coordonnées GPS : JPEG reconnu par son contenu et nommé `.jpg`, `.jpeg` ou `.jpe` (un JPEG nommé `.png` ou `.jfif` est refusé : ExifTool ne sait pas l'écrire ; il suffit de le renommer), ouvert par *Explorer un dossier*, hors de toute bibliothèque iPhoto / Photos et de tout dossier de sauvegarde, sans lien symbolique ni lien physique, appartenant à l'utilisateur, disque inscriptible, ExifTool 13 ou plus. Sinon, il en donne la raison. **Étape 3** : la nouvelle position se choisit sur la carte ou dans les champs. Sur la carte : un clic place le point, le marqueur se fait glisser ; on zoome à la molette, par double-clic, avec les boutons + et − ou les touches + et −. Les autres photos du dossier déjà géolocalisées y figurent en petits ronds. Une photo sans coordonnées ouvre la carte sur la photo géolocalisée prise le plus près dans le temps. **« Chercher une ville »**, au-dessus de la carte, trouve une ville sans connexion, dans la liste GeoNames du cache (villes de plus de 1 000 habitants, par leur nom GeoNames ou un autre nom connu : « Venise » trouve *Venice (Venise)*, « Londres », « Anvers » ; « Paris, Texas » pour préciser ; iphotor propose de la télécharger une fois, ≈ 11 Mo, si elle manque, et de la mettre à jour si elle est de l'ancien format, sans les autres noms) : un clic centre la carte sur la ville, un double-clic prend son centre comme position. Il n'y a pas de recherche d'adresse en ligne. Dans les champs : décimal ou degrés-minutes-secondes, avec l'altitude au choix ; on peut aussi y coller « 45.8992, 6.1294 » copié depuis un site de cartes. La carte rouvre sur la dernière vue utilisée. Une photo sans coordonnées reçoit par défaut la dernière position enregistrée, qu'il reste à valider ; « Reprendre la dernière position » la remet à tout moment. La fenêtre suit trois temps, chacun confirmé à l'écran : ① choisir la position (« ✓ Position choisie »), ② « Valider cette position » (« ✓ Position validée », avec les champs qui seront modifiés), ③ « Enregistrer dans l'original… ». Après l'enregistrement, la fenêtre rouverte confirme l'écriture en tête. **« Enregistrer dans l'original… »** demande une confirmation, puis copie la photo dans le dossier de sauvegarde de son disque. La première fois, iphotor propose de créer « Sauvegardes iphotor » à un emplacement qui convient ; le bouton « Dossier de sauvegarde… » permet d'en changer et écrit les coordonnées ; le fichier écrit est vérifié (coordonnées relues par deux lecteurs ; autres métadonnées, vignette et aperçus incorporés, pixels identiques). La date du fichier est conservée. **« Restaurer… »** remet la dernière sauvegarde, après confirmation |
| **Historique des modifications** (5.0) | *Outils › Historique des modifications…* liste toutes les opérations d'iphotor sur les photos, les plus récentes d'abord : date, opération, fichier, statut, coordonnées avant et après, sauvegarde. Le détail donne les champs écrits, le message, le chemin de la sauvegarde ; un double-clic ajoute les étapes successives. « Restaurer l'original… » remet le fichier d'avant l'opération choisie, après vérification de la sauvegarde et confirmation, même si son dossier n'est pas ouvert. « Afficher aussi les refus » montre les demandes refusées (rien n'avait été modifié). Statuts : *Vérifiée*, *Échec, original intact*, *Original restauré*, *À vérifier* (en rouge). Dans la visionneuse, le panneau d'informations d'une photo modifiée indique la date, les champs, l'avant et l'après, la vérification, la sauvegarde et si une restauration est possible, avec le bouton « Historique des modifications… » de ce fichier ; « Localisation GPS… » a aussi un bouton « Historique… » |
| **Géolocaliser avec un parcours GPX** (5.0) | En mode dossier, *Outils › Géolocaliser avec un parcours GPX…* (toutes les photos du dossier), ou le bouton « GPX » de la barre de sélection (les photos sélectionnées). On choisit le fichier GPX enregistré pendant la prise de vue ; le dernier est repris à l'ouverture suivante. Pour chaque photo, iphotor lit l'heure de prise de vue et la cherche dans le parcours : position **interpolée** entre deux points d'un même segment, **point le plus proche** (avant le départ, après l'arrivée, autour d'une pause), **hors parcours**, **sans date**, ou **heure ambiguë** (nuit du changement d'heure). Trois temps, comme « Localisation GPS » : **① régler**, avec un recalcul immédiat : fuseau de l'appareil (« Europe/Paris » par défaut, heure d'été comprise), **décalage de l'appareil** (+1:00:00 s'il retardait d'une heure), décalage horaire noté par l'appareil, tolérances (interpolation jusqu'à 5 min entre deux points, point le plus proche à 2 min). Si un décalage d'une ou deux heures place nettement plus de photos sur le parcours, iphotor le propose (« Appliquer ce décalage »). **② « Valider ces positions »** vérifie chaque fichier sans rien écrire (JPEG du dossier, droits, liens, ExifTool) ; les photos déjà géolocalisées sont laissées telles quelles, sauf si on décoche la case, et l'altitude du parcours n'est écrite que si on coche « Écrire aussi l'altitude du parcours ». Tout changement de réglage annule la validation. **③ « Enregistrer dans les originaux… »** demande une confirmation, puis traite les photos une par une : sauvegarde vérifiée, écriture de sa propre position, vérification complète, date du fichier conservée (500 photos au plus par passage ; « Arrêter » s'arrête après la photo en cours). La colonne « Enregistrement » donne le résultat de chaque photo, et la ligne sous le tableau le texte complet de la ligne choisie. L'historique des modifications indique « Coordonnées GPS (parcours GPX) », avec le nom du parcours, la méthode et l'écart. La carte montre le parcours (trait vert) et les positions proposées (ronds) ; un clic sur une ligne ou sur un rond relie les deux. Le GPX n'est jamais modifié. Sans interface, en lecture seule : `iphotor --gpx PARCOURS.gpx DOSSIER [--decalage …] [--fuseau …]` |
| **Opérations à vérifier** (5.0) | Si iphotor ou l'ordinateur s'arrête pendant une écriture, l'opération passe au démarrage suivant à l'état *À vérifier* : rien n'est supposé intact. Chaque fichier est relu et comparé à sa sauvegarde (SHA-256). Quand l'empreinte prouve l'état (original intact, écriture déjà vérifiée, restauration faite), l'opération est classée seule et la fenêtre « Opérations à vérifier » le dit. Sinon, elle propose : « Vérifier et valider » (le fichier est comparé à la sauvegarde comme après une écriture : coordonnées, autres métadonnées, pixels, date), « Restaurer l'original… », et « Ranger le fichier temporaire » quand la coupure a laissé un temporaire d'iphotor dans le dossier de la photo (il est déplacé à côté de la sauvegarde ; rien n'est supprimé). « Plus tard » la referme ; elle revient au démarrage suivant, et la barre d'état affiche « N opérations à vérifier », cliquable. Un fichier introuvable (disque débranché) reste à vérifier |
| **Diaporama, rotation** (V3, 2.15) | Boutons de la barre ; <kbd>R</kbd> tourne l'**affichage** d'un quart de tour (le fichier n'est pas modifié) ; <kbd>F11</kbd> plein écran |
| **Emplacement** (2.9.2) | Ligne « Sur le disque : … · Albums : dossier › album » |
| **Vidéos** (2.8) | Bouton ▶ ou <kbd>Entrée</kbd> : lecture avec VLC s'il est installé, sinon le lecteur par défaut ; le fichier est seulement lu |
| **Photo introuvable** (2.7) | Vignette conservée et dernier emplacement connu |
| **Photos proches** (2.11) | <kbd>M</kbd> |
| **Zoom** (2.1, visible depuis la 4.1) | Boutons − / niveau / + de la barre ; le niveau bascule entre « Ajusté » et 100 %. Aussi : molette, double-clic, <kbd>+</kbd> <kbd>−</kbd> <kbd>0</kbd> <kbd>1</kbd>. Faites glisser la photo pour vous déplacer ; la photo est chargée en pleine résolution. Quand elle est zoomée, une vue d'ensemble en bas à droite montre la partie affichée ; un clic dedans y déplace la vue |

## 21. Nuages de mots-clés et de commentaires (2.9)

*Outils › Nuages de mots-clés et de commentaires…* (<kbd>Ctrl</kbd>+<kbd>K</kbd>, bibliothèques).
L'onglet *Mots-clés et tags* réunit les mots des titres et des événements, les tags et les mots-clés
Apple importés, en taille selon le nombre de photos (mots outils écartés). L'onglet *Commentaires*
liste chaque commentaire différent, une seule fois, avec son nombre de photos. Filtre, tri par
fréquence ou alphabétique ; un clic affiche les photos dans la grille. Les données sont dans
`nuages.sqlite3`, dans le cache de la bibliothèque.

## 22. Doublons et chronologie : ajouts de la V4 (étape 1)

- **Doublons** : filtre par niveau de ressemblance ; planche-contact (jusqu'à 6 images numérotées)
  du groupe choisi ; comparaison des deux premières images ou des deux sélectionnées ; *Afficher le
  groupe dans la grille*. Rappel : iphotor ne supprime jamais de fichier.
- **Chronologie** : chaque année et chaque mois indiquent aussi leur nombre de jours de prise de vue ;
  aux niveaux mois et jours, ‹ › mènent à la période voisine qui contient des photos, et *Voir les N
  photos* ouvre toute l'année ou tout le mois dans la grille.
- **Fenêtres secondaires** : en-tête, actions et pied communs ; <kbd>Échap</kbd> ferme ; la taille de
  chaque fenêtre est mémorisée.

## 23. Licence

iphotor est un logiciel libre : son code est distribué sous **licence MIT** (fichier `LICENSE`,
`Copyright (c) 2026 contact@swinux.ch`). Les dépendances, le modèle DINOv2, les noms GeoNames et le
fond OpenStreetMap gardent leurs propres conditions : voir la section *Licence* du
[README](../README.md#licence).
