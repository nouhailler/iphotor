<p align="center">
  <img src="packaging/iphotor.svg" alt="Logo d'iphotor" width="96" height="96">
</p>

<h1 align="center">iphotor</h1>

<p align="center">
  <strong>Explorateur en lecture seule de bibliothèques iPhoto et Photos, et de dossiers d'images</strong>
</p>

<p align="center">
  <a href="../../releases"><img alt="Version 5.0.0" src="https://img.shields.io/badge/version-5.0.0-3978D5"></a>
  <a href="LICENSE"><img alt="Licence MIT" src="https://img.shields.io/badge/licence-MIT-2E7D32"></a>
  <img alt="Debian 13" src="https://img.shields.io/badge/Debian-13-A81D33?logo=debian&logoColor=white">
  <img alt="Windows : archive indisponible" src="https://img.shields.io/badge/Windows-archive%20indisponible-lightgrey?logo=windows&logoColor=white">
  <img alt="Python 3.10 ou plus" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Interface Tkinter" src="https://img.shields.io/badge/interface-Tkinter%20%2F%20ttk-555555">
  <img alt="Lecture seule" src="https://img.shields.io/badge/biblioth%C3%A8que-lecture%20seule-2E7D32">
  <img alt="Hors ligne" src="https://img.shields.io/badge/r%C3%A9seau-aucun-2E7D32">
  <img alt="V4 « espaces photographiques »" src="https://img.shields.io/badge/V4-espaces%20photographiques-2E7D32">
</p>

<p align="center">
  <img src="docs/captures/v2/00_barre_outils.png" alt="Fenêtre principale d'iphotor" width="820">
</p>

iphotor est une application de bureau Python/Tkinter. Elle permet de parcourir sous Debian 13, **en
lecture seule**, une ancienne bibliothèque iPhoto (iPhoto 9.x) ou une bibliothèque de l'app Photos
(1 à 10), ainsi que **n'importe quel dossier d'images** de l'ordinateur ou d'un disque externe.

- 🔒 **Rien n'est jamais modifié** dans la bibliothèque ni dans le dossier consulté.
- 📴 **Tout reste sur l'ordinateur** : aucun compte, aucune photo envoyée. Internet ne sert qu'au fond
  de la carte (tuiles OpenStreetMap mises en cache, désactivable), aux téléchargements demandés de
  GeoNames ou du modèle de recherche visuelle, et — sur confirmation — à une recherche Wikipédia
  pour le contexte de la première diapo (seul le nom du lieu saisi est envoyé).
- 🗂️ **Le classement d'origine est conservé** : albums, dossiers, événements, légendes,
  commentaires et notes.
- 📋 **Partage** : les photos peuvent être copiées dans le presse-papiers ou vers un dossier.
- ⭐ **Organisation** : favoris, tags et notes personnelles, sans toucher aux photos.
- 🔎 **Analyse** : recherche avancée, chronologie, doublons, statistiques, carte et EXIF.
- 🧳 **Publication** *(V4)* : carnets de voyages et catalogues exportés en HTML, ODT, Word
  et PDF, toujours dans de nouveaux fichiers.
- 🖼 **Recherche visuelle locale** *(V4)* : retrouver les photos qui se ressemblent, sans
  rien envoyer.
- 🎬 **Vidéo d'un voyage** *(4.1)* : un itinéraire ou un carnet de voyage en
  vidéo MP4 (carte, journées, photos, légendes), avec `ffmpeg`.
- 🧭 **Parcours GPX, KML, KMZ** *(4.1.1)* : l'itinéraire de la carte enregistré pour un GPS, une
  application de randonnée ou Google Earth.
- 📍 **Mini-carte EXIF** *(4.1.1)* : la position d'une photo d'un coup d'œil, dans sa fenêtre EXIF.
- 🗺️ **Préparation des tuiles de la vidéo** *(4.1.2)* : téléchargement des tuiles manquantes sur
  confirmation, avec progression et annulation, dans le dialogue de vidéo.
- 📖 **Contexte Wikipédia sur la première diapo** *(4.1.3)* : recherche confirmée du nom saisi,
  relecture, cache local et attribution de l’article, sans réseau pendant l’export.
- 📍 **Vignette de parcours sur les photos** *(4.1.4)* : carte du jour en bas à droite avec le repère
  GPS de la photo, sans téléchargement pendant l’export.
- ⏳ **Sablier pendant la création de la vidéo** *(4.1.5)* : le bouton « Créer la vidéo… » signale
  le traitement et se désactive jusqu’à la fin, à l’annulation ou en cas d’erreur.
- 📍 **Coordonnées GPS des JPEG** *(5.0)* : sur demande, pour une photo, une sélection ou d'après un
  parcours GPX, avec sauvegarde vérifiée, vérification complète et restauration exacte ; les
  bibliothèques restent en lecture seule.
- 🔎 **Villes par leurs autres noms** *(prévue pour la 5.0.1)* : « Venise », « Londres », « Anvers »
  trouvent *Venice*, *London*, *Antwerpen* dans la recherche de villes hors ligne.
- 🌓 **Thèmes** : sombre « Photo Library Studio » (par défaut au premier lancement) et clair.
- 📜 **Logiciel libre** : le code source d'iphotor est distribué sous [licence MIT](#licence).

> [!NOTE]
> Version actuelle : **5.0.0**, publiée le 30/12/2026 (coordonnées GPS des JPEG, sur la série 4.1
> « vidéo d'un voyage » et la V4 « espaces photographiques »). Les nouveautés en détail sont dans le
> [guide des fonctionnalités](docs/guide-fonctionnalites.md), l'historique dans
> [CHANGELOG.md](CHANGELOG.md). Le contexte, les contraintes, la structure des bibliothèques et
> **ce qu'il reste à faire** sont dans [CONTEXT.md](CONTEXT.md).
>
> **Prochaine version : 5.0.1**, prévue le 02/01/2027 : recherche de villes par leurs autres noms
> (« Venise »), déjà dans le dépôt depuis le 01/01 ([détail](#v501)).
>
> La **V4 « espaces photographiques »** est terminée : 7 étapes, toutes les suites de tests réussies
> le 25/12/2026, rapport final dans [reports/v4/RAPPORT_FINAL.md](reports/v4/RAPPORT_FINAL.md).

## 📑 Sommaire

- [✨ Nouveautés](#nouveautes)
- [🗂 1. Formats pris en charge](#formats)
- [📦 2. Dépendances](#dependances)
- [💾 3. Installation](#installation)
- [🚀 4. Lancement](#lancement)
- [🧭 5. Utilisation](#utilisation)
- [🔒 6. Règle de lecture seule](#lecture-seule)
- [🗃 7. Organisation du cache](#cache)
- [🛠 8. Choix techniques](#choix-techniques)
- [⚠ 9. Messages d'erreur](#erreurs)
- [✅ 10. Vérification de cohérence](#verification)
- [🧪 11. Tests](#tests)
- [🎬 12. Tutoriel vidéo](#video)
- [🗺 13. État du projet](#etat)
- [📜 14. Licence](#licence)

<a id="nouveautes"></a>

## ✨ Nouveautés

<a id="v501"></a>

### 🔎 Version 5.0.1 (prévue le 02/01/2027) — villes par leurs autres noms

> [!NOTE]
> **Pas encore publiée** : le code est dans le dépôt depuis le 01/01/2027 (`193807c`) et a été essayé
> par l'auteur sur un paquet d'essai. La version 5.0.1 (numéro, `.deb`, release) est prévue pour le
> 02/01/2027.

| | Nouveauté | Où |
|---|---|---|
| 🔎 | **« Chercher une ville » trouve aussi les autres noms** : « Venise » → *Venice (Venise)*, « Londres », « Anvers », « Mayence », « Aix-la-Chapelle », « Bâle », « Cologne » (Köln d'abord, la plus peuplée) | fenêtres *Localisation GPS* (une photo, une sélection) |
| 🔄 | **« Mettre à jour la liste des villes… »** : proposé seulement si la liste déjà téléchargée est de l'ancien format (sans les autres noms) ; même téléchargement GeoNames (≈ 11 Mo), après confirmation ; l'ancienne liste reste utilisée jusqu'à la fin | même fenêtre, sous le champ de recherche |

Les autres noms viennent du fichier GeoNames déjà utilisé (colonne `alternatenames` de
`cities1000`) : aucun nouveau fichier ni nouvelle connexion. GeoNames n'y indique pas la langue :
iphotor garde les noms en alphabet latin qui commencent par une majuscule, sans codes d'aéroport ni
translittérations, et préfère la graphie accentuée (« Bâle » plutôt que « Bale »). Sur la vraie
liste : 289 895 autres noms pour 172 675 villes, base de 17 Mo (8 Mo avant), recherche en 25 ms
environ. Les villes restent affichées sous leur nom GeoNames, suivi du nom trouvé.

<a id="v50"></a>

### 📍 Version 5.0 — coordonnées GPS des JPEG (mode WRITE)

> [!NOTE]
> **5.0.0 publiée le 30/12/2026** ([release v5.0.0](../../releases/tag/v5.0.0), paquet Debian seul). La lecture seule reste le mode normal. Sur
> demande, iphotor écrit les **coordonnées GPS** des **JPEG d'un dossier exploré**, et rien d'autre.
> Les bibliothèques iPhoto / Photos (même ouvertes comme dossier), les autres formats, les liens et
> les sauvegardes restent en lecture seule. Nécessite ExifTool : `sudo apt install libimage-exiftool-perl`.

| | Nouveauté | Où |
|---|---|---|
| 📍 | **Une photo** : carte (clic, glisser, zoom), recherche de villes **hors ligne**, saisie décimale ou en degrés, dernière position | visionneuse ou fenêtre EXIF › « Localisation GPS » |
| 🗂 | **Une sélection** : une même position pour toutes, photos déjà localisées laissées | barre de sélection › « GPS » |
| 🥾 | **Un parcours GPX** : une position par photo d'après son heure (interpolée, point le plus proche), fuseau, décalage de l'appareil et conseil de décalage | *Outils › Géolocaliser avec un parcours GPX…*, ou « GPX » de la sélection |
| 🛡 | Prévisualisation, confirmation, **sauvegarde vérifiée** (SHA-256), écriture dans un nouveau fichier, **vérification complète** (pixels compris), date conservée | à chaque écriture |
| 🕘 | **Historique des modifications** et **restauration exacte** ; reprise des opérations interrompues | *Outils › Historique des modifications*, fiche de la visionneuse |

> [!TIP]
> **Tests** : 5 nouvelles suites (mode WRITE sans interface : 45 tests ; interface : 50 ; GPX : 51, 34
> et 28), ExifTool réel, coupures et disque plein réels. Suite complète du 30/12/2026 : un seul échec (`test_design`,
> ancien), corrigé et relancé avec succès. Architecture, sécurité,
> formats et résultats : [rapport final](docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md).

### 🎞️ La série 4.1 en un coup d'œil

| Version | Date | Nouveauté principale | Paquet |
|---|---|---|---|
| [⏳ 4.1.5](#v415) | 28/12/2026 | sablier du bouton « Créer la vidéo… » | ✅ release v4.1.5 |
| [📍 4.1.4](#v414) | 28/12/2026 | vignette du parcours du jour sur chaque photo | ✅ release v4.1.4 |
| [📖 4.1.3](#v413) | 27/12/2026 | contexte Wikipédia, zoom maximal des cartes, préchargement allégé | ✅ release v4.1.3 |
| [🗺️ 4.1.2](#v412) | 27/12/2026 | préparation des tuiles de la vidéo | ✅ release v4.1.2 |
| [🧭 4.1.1](#v411) | 26/12/2026 | parcours GPX / KML / KMZ, mini-carte EXIF, vidéo affinée | ✅ release v4.1.1 |
| [🎬 4.1.0](#v41) | 26/12/2026 | vidéo MP4 d'un itinéraire ou d'un carnet | ✅ release v4.1.0 |

> [!TIP]
> **Suite complète de tests réussie le 28/12/2026 sur la 4.1.5** : 11 suites unitaires et 7 suites
> d'interface, aucun échec ([détail](#tests)). Paquet Debian seul dans chaque release : l'archive
> Windows n'a pas encore été essayée à la main.

<a id="v415"></a>

### ⏳ Version 4.1.5 — sablier pendant la création de la vidéo

> [!NOTE]
> **4.1.5 publiée le 28/12/2026** (paquet Debian seul). Le bouton **« Créer la vidéo… »** affiche un
> sablier et se désactive pendant les réglages puis la fabrication, pour signaler que la demande est
> prise en compte et éviter les lancements multiples. L’icône et l’état normal reviennent à la fin,
> à l’annulation ou en cas d’erreur.

| | Nouveauté | Où | État |
|---|---|---|---|
| ⏳ | **Sablier de création** : bouton désactivé pendant le traitement, restauration à la fin, à l’annulation ou en cas d’erreur, y compris après réouverture de la carte | carte › *Créer la vidéo…* | ✅ |

<a id="v414"></a>

### 📍 Version 4.1.4 — vignette de parcours sur les photos

> [!NOTE]
> **4.1.4 publiée le 28/12/2026** (paquet Debian seul). En mode **Carte et photos**, chaque photo
> porte en bas à droite une vignette du parcours du jour avec un repère à sa position GPS réelle.
> La vignette réutilise la carte du jour déjà préparée, sans téléchargement pendant l’export.

| | Nouveauté | Où | État |
|---|---|---|---|
| 📍 | **Vignette de parcours** : carte du jour en bas à droite, repère GPS de la photo, photos sans GPS sans repère inventé, attribution OpenStreetMap | photos d’une vidéo « Carte et photos » | ✅ |

<a id="v413"></a>

### 📖 Version 4.1.3 — contexte Wikipédia, zoom des cartes et préchargement allégé

> [!NOTE]
> **4.1.3 publiée le 27/12/2026** (paquet Debian seul). La première diapo peut afficher un court
> extrait Wikipédia relu, avec son attribution. Le dialogue permet aussi de limiter le zoom des cartes
> et de ne télécharger que les tuiles encore inutilisables. La fabrication du MP4 reste hors ligne.

| | Nouveauté | Où | État |
|---|---|---|---|
| 📖 | **Contexte Wikipédia** : nom saisi avec confirmation, extrait français relu, cache local, titre et URL de l'article sur la diapo | dialogue de la vidéo › *Contexte Wikipédia…* | ✅ |
| 🗺️ | **Zoom maximal des cartes** : automatique (16 maximum), 15, 16 ou 17, mémorisable | dialogue de la vidéo › *Zoom* | ✅ |
| ⚡ | **Préchargement allégé** : réutilisation des tuiles agrandies déjà en cache, puis téléchargement des seules tuiles manquantes | dialogue de la vidéo › *Préparer les tuiles…* | ✅ |

<a id="v412"></a>

### 🗺️ Version 4.1.2 — préparation des tuiles de la vidéo

> [!NOTE]
> **4.1.2 publiée le 27/12/2026** (paquet Debian seul). Le bouton **« Préparer les tuiles… »** du
> dialogue de vidéo calcule les tuiles exactes du plan et les télécharge sur confirmation, avec
> progression et annulation. L'export reste ensuite hors ligne.

| | Nouveauté | Où | État |
|---|---|---|---|
| 🗺️ | **Préparation des tuiles de la vidéo** : tuiles exactes de la vue d'ensemble et des journées, téléchargement des manquantes sur demande, limite de 1 000 tuiles | dialogue de la vidéo › *Préparer les tuiles…* | ✅ |

<a id="v411"></a>

### 🧭 Version 4.1.1 — vidéo affinée, parcours, mini-carte

> [!NOTE]
> Demandes de l'auteur après ses essais de la 4.1.0, essayées sur les paquets d'essai
> `4.1.0+v411essai1` et `4.1.0+v411essai2`. Toutes les suites de tests réussissent, avec une nouvelle
> suite `test_parcours` et 6 tests de plus dans `test_video`. **4.1.1 publiée le 26/12/2026** (paquet
> Debian seul).

| | Nouveauté | Où | État |
|---|---|---|---|
| 🧭 | **Parcours en GPX, KML ou KMZ** : un tracé par journée (heure de chaque point), les arrêts en points de passage ; ni photo ni chemin de fichier dans le fichier | carte, itinéraire affiché › *Parcours…* | ✅ |
| 📅 | **Journées sous chaque lieu** : une ville photographiée plusieurs jours se déplie en ses journées ; un clic trace l'itinéraire de ce seul jour | carte › *Classer par : Lieux* | ✅ |
| 📍 | **Mini-carte du point GPS** : vue locale détaillée et encart régional (un cadre rouge situe la vue) ; un clic ouvre la carte | fenêtre EXIF (<kbd>I</kbd>) d'une photo géolocalisée | ✅ |
| 🔍 | **Zoom détaillé gardé** dans la vidéo : le trajet d'une photo à l'autre reste lisible ; une tuile absente est remplacée par une tuile moins détaillée agrandie, au lieu d'un fond uni | cartes de la vidéo | ✅ |
| 🔢 | **Nombre exact de photos** sur l'image de titre (photos décochées exclues), avec les journées, la période et la distance de la vidéo | image de titre | ✅ |
| 🏁 | **Parcours complet à la fin** de la vidéo, sans les points des arrêts | avant l'image de fin | ✅ |
| 📝 | **Texte de présentation du carnet** sur l'image de titre, avec le temps de le lire | vidéo d'un carnet | ✅ |
| ☐ | « Ajouter les photos sans coordonnées » **décochée par défaut** (elle faisait entrer des photos prises ailleurs le même jour) | dialogue de la vidéo | ✅ |

> [!IMPORTANT]
> Un parcours est un **nouveau fichier**, à l'endroit que vous choisissez ; iphotor refuse de
> l'écrire dans une photothèque ou un dossier exploré. Il relie les photos dans l'ordre : ce n'est
> pas une trace GPS enregistrée. La mini-carte et les cartes de la vidéo n'utilisent que les tuiles
> **déjà en cache** pendant la fabrication : rien n'est téléchargé pendant l'export.

<a id="v41"></a>

### 🎬 Version 4.1 — vidéo d'un voyage

> [!NOTE]
> Développée étape par étape d'après
> [reports/v4.1/CAHIER_DES_CHARGES_EXPORT_VIDEO.md](reports/v4.1/CAHIER_DES_CHARGES_EXPORT_VIDEO.md).
> Les étapes 1 à 4 ont été essayées par l'auteur sur des paquets d'essai ; l'étape 5 (tests, mesures,
> vidéo d'exemple) est faite : [rapport final](reports/v4.1/RAPPORT_FINAL.md),
> [vidéo d'exemple](reports/v4.1/exemple/itineraire-demo.mp4) fabriquée sur la photothèque de
> démonstration. **4.1.0 publiée le 26/12/2026** (paquet Debian seul).

| | Nouveauté | Où | État |
|---|---|---|---|
| 🎬 | **Vidéo d'un itinéraire** : titre, carte du voyage, puis pour chaque journée un intertitre, la carte du jour qui avance d'arrêt en arrêt et les photos (zoom lent, bandeau date, heure, lieu) | carte, itinéraire affiché › *Créer la vidéo…* | ✅ étape 2 |
| 🧳 | **Vidéo d'un carnet** : ordre du carnet, titres et textes des journées, légendes ; photos écartées absentes | carnet › *Exporter… › Vidéo (MP4)…* | ✅ étape 3 |
| ☑ | **Choix des photos** avant la fabrication : toutes les photos dans l'ordre de la vidéo, une case à décocher sous chacune | *Choisir les photos…* | ✅ étape 2 |
| 🎵 | Diaporama seul (sans carte), musique facultative (répétée si elle est trop courte), 1080p ou 720p | dialogue de la vidéo | ✅ étape 3 |
| 🔍 | **Zoom visible dans la visionneuse** : boutons − / niveau / +, vue d'ensemble de la photo zoomée | barre de la visionneuse | ✅ étape 3 |

> [!IMPORTANT]
> La vidéo est un **nouveau fichier** MP4, à l'endroit que vous choisissez. Les photos ne sont ni
> copiées ni modifiées. Pendant la fabrication, la carte n'utilise que les tuiles **déjà en cache** :
> rien n'est téléchargé pendant l'export. Le préchargement **« Préparer les tuiles… »**, s'il est
> utilisé, est une action séparée et confirmée.
> `ffmpeg` est nécessaire : `sudo apt install ffmpeg` (Debian) ou `winget install Gyan.FFmpeg`
> (Windows). Sans lui, iphotor explique comment l'installer.

<a id="v4"></a>

### 🧭 Version 4.0 — espaces photographiques

> [!NOTE]
> Étapes 1 à 5 essayées par l'auteur sur des paquets d'essai `3.0.0+v4etapeN`, étape 6 (licence et
> documentation) commitée avec son accord, puis un audit
> final (étape 7) : 120 tests unitaires et 250 contrôles d'interface réussis, 156 captures réelles,
> exemples de documents exportés. Ce qui reste partiel ou limité est écrit noir sur blanc dans
> [reports/v4/RAPPORT_FINAL.md](reports/v4/RAPPORT_FINAL.md) et
> [ANOMALIES_RESTANTES.md](reports/v4/ANOMALIES_RESTANTES.md).

| | Espace | Où le trouver | État |
|---|---|---|---|
| 🛠 | **Stabilisation de la V3** : fenêtres secondaires sur un modèle commun, filtres visibles des statistiques, doublons côte à côte, chronologie navigable (‹ › et « Voir les N photos »), tuiles nettes en HiDPI, cache des tuiles visible et vidable | Statistiques, Doublons, Chronologie, Réglages › Carte | ✅ étape 1 |
| 🧠 | **Collections intelligentes** : groupes ET / OU imbriqués, pays, région, ville, zone GPS, flash, programme d'exposition, fabricant d'objectif, compte en direct, duplication | panneau *Collections intelligentes* | ✅ étape 2 |
| 📷 | **Explorateur EXIF** : appareils, objectifs, focales, ouvertures, ISO, vitesses, flash ; évolution par année ; comparaison de deux valeurs ; couverture réelle de chaque champ | *Outils › Explorateur EXIF*, groupe ANALYSE | ✅ étape 2 |
| 🧳 | **Carnets de voyages** : journées, arrêts, distances, récits, légendes, cartes figées tirées du cache ; export HTML, ODT, Word, PDF ; « 1 photo par page » centrée | *Outils › Carnets de voyages…*, groupe CARTOGRAPHIE | ✅ étape 3 |
| 🗺 | **Carte par journées** : année › mois › jour, itinéraire d'une journée, **plage horaire**, *Créer le carnet…* directement depuis la carte | carte › *Classer par : Journées* | ✅ étape 4 |
| 📚 | **Catalogues** : 6 modèles (classique, éditorial, chronologique, géographique, voyage, technique), 13 champs au choix, couverture, numérotation, aperçu fidèle | *Outils › Catalogues…*, groupe PUBLICATION | ✅ étape 4 |
| 🖼 | **Recherche visuelle locale** : photos ressemblantes depuis une photo ou une image du disque ; empreinte intégrée, ou DINOv2 facultatif (numpy + onnxruntime, modèle de 24 Mo téléchargé une fois) ; index séparé, reprenable ; avec l'onnxruntime de Debian, la variante uint8 du modèle est choisie automatiquement | *Outils › Recherche visuelle…*, groupe ANALYSE, clic droit › *Photos ressemblantes…* | ✅ étape 5 ⚠ l'empreinte intégrée reste approximative sur de vraies photos ; DINOv2, qui reconnaît le contenu, est en cours d'essai sur une vraie photothèque |
| 📜 | **Licence MIT** ([LICENSE](LICENSE)), guide complété (2.6 à 2.17, V3, V4), dépendances et licences, installation Debian et Windows | [📜 14. Licence](#licence), *Aide › À propos* | ✅ étape 6 |
| ✅ | **Audit final** : toutes les suites de tests, nouvelle suite d'interface V4, CI Windows débloquée, captures réelles avant / après, exemples exportés, rapports finaux | [reports/v4/](reports/v4/) | ✅ étape 7 |

> [!IMPORTANT]
> Mêmes garanties qu'avant : aucune écriture dans les photothèques, les dossiers explorés, les
> originaux ni leurs métadonnées. Carnets et catalogues ne contiennent que des **références** ; leurs
> exports sont de **nouveaux fichiers** dans un dossier choisi, avec des copies réduites **sans EXIF
> ni GPS**. La recherche visuelle calcule tout sur l'ordinateur : aucune photo ni empreinte n'est
> envoyée (vérifié sans réseau, voir `reports/v4/ETAPE_5_RECHERCHE_VISUELLE.md`).

Mode d'emploi complet : [guide des fonctionnalités](docs/guide-fonctionnalites.md).

### 🎨 Version 3.0 — Photo Library Studio

- 🌑 **Thème sombre professionnel** (par défaut au premier lancement ; le thème déjà choisi est
  gardé), typographie et espacements revus, icônes nettes sur les écrans HiDPI.
- 🧭 **Écran principal** : source active toujours visible, panneau latéral par groupes (Explorer,
  Organisation, Emplacements, Collections, Analyse, Cartographie) repliable en colonne d'icônes
  (<kbd>F9</kbd>), barre d'outils en quatre groupes, **en-têtes de mois** dans la grille.
- 🏠 **Accueil en tableau de bord** : photo du jour, chiffres, accès rapides, photos et sources
  récentes.
- 🖼 **Visionneuse sombre** : barre discrète qui s'efface, **panneau d'informations** (<kbd>I</kbd>),
  diaporama et rotation en un clic.
- ⚙ **Fenêtre Réglages** (<kbd>Ctrl</kbd>+<kbd>,</kbd>) et boîtes de message aux couleurs du thème.
- 🔒 Mêmes fonctions et même lecture seule que la 2.17 : rien n'est écrit dans les photothèques ni
  dans les dossiers explorés. Suivi complet dans [reports/v3/](reports/v3/).

### 🆕 Versions 2.16 et 2.17 — historiques

| | Historique des bibliothèques (2.16) | Historique des dossiers (2.17) |
|---|---|---|
| ⌨ Ouvrir | *Ouvrir ▾*, *Fichier*, <kbd>Ctrl</kbd>+<kbd>H</kbd> | *Ouvrir ▾*, *Fichier*, <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>H</kbd> |
| 📚 Contenu | toutes les photos de toutes les bibliothèques déjà ouvertes | toutes les images de tous les dossiers déjà ouverts |
| 📅 Ordre | des plus récentes aux plus anciennes, une entrée par année | idem (date EXIF si connue, sinon date du fichier) |
| 🖱 Clic | la photo, ou le nom de la bibliothèque à brancher | l'image, ou le dossier à brancher |
| 🔌 Hors ligne | vignettes du cache, disque débranché | idem |

> [!WARNING]
> La 2.17.0 est publiée pour essai : installée par l'auteur, pas encore essayée dans
> l'application ni couverte par les tests. Voir [🗺 13. État du projet](#etat).

### 🗂 Version 2.15 — écran principal allégé

- 🧭 **En-tête allégé** : menus *Ouvrir ▾* (bibliothèque, dossier, récentes, historiques) et
  *Audit ▾* (doublons, comparaison, analyse, fichiers introuvables).
- 🔴 **Fichiers introuvables** comptés en bas du panneau, avec *Afficher* et *Retrouver…*.
- 📜 **Défilement continu** par défaut, avec une pastille de position (mois, année, rang).
- 🔖 **Pastilles** RAW, RAW+JPG, VIDÉO, 📍 GPS, note et favori ; au survol : case de sélection,
  cœur et **📍 M** (photos proches sur la carte). Une **légende des pastilles** (2.15.1) au-dessus
  de la grille en donne le sens.
- ⌨ **Raccourcis** : <kbd>Espace</kbd> aperçu plein écran, <kbd>R</kbd> rotation de l'affichage,
  <kbd>F11</kbd> plein écran, <kbd>M</kbd> carte, <kbd>F</kbd> favori (voir [⌨ raccourcis](#raccourcis)).
- 🔒 **Lecture seule expliquée** dans la barre d'état ; compteur du panier.
- 🪟 Les menus se referment de nouveau d'un clic ailleurs (2.15.1).

### 🧭 Versions 2.13 et 2.14 — itinéraire sur la carte

- 🧭 **Itinéraire** (2.13) : photos reliées dans l'ordre de prise de vue, une couleur et un repère
  par jour (J1, J2…), flèches, distance à vol d'oiseau ; pour un groupe, une période au jour près,
  un lieu ou un album (*Outils › Itinéraire de la vue affichée*).
- 🧹 **Itinéraire nettoyé** (2.14) : tracé par arrêts (50 m, 30 min), détail selon le zoom, puces
  J1…Jn pour isoler un jour, ▶ lecture du voyage, survol croisé carte ↔ vignettes, groupes plus
  discrets et fusionnés, fond de carte atténué.

### 🗺 Versions 2.9 à 2.12 — carte, statistiques, lieux

- 🔢 **Aller à une page** (2.9.0) : clic sur « Page 28 / 848 » ou <kbd>Ctrl</kbd>+<kbd>G</kbd> ;
  <kbd>Ctrl</kbd>+<kbd>Début</kbd> / <kbd>Ctrl</kbd>+<kbd>Fin</kbd>.
- ☁ **Nuages de mots-clés et de commentaires** (2.9.0, *Outils*, <kbd>Ctrl</kbd>+<kbd>K</kbd>) :
  mots des titres et des événements, tags, mots-clés Apple ; commentaires pris chacun comme un tout.
- 🔍 **Écrans HiDPI** (2.9.0) : agrandissement lu dans `Xft.dpi`, fenêtres ajustées au contenu.
- 🏷 **Vignettes lisibles** (2.9.1) : titre, date et nom du fichier sur trois lignes ; bulle
  d'informations au survol.
- 🗺 **Carte refaite** (2.9.2) : fond OpenStreetMap (désactivable), zoom, déplacement, vignettes au
  survol et au clic, photo en grand avec son emplacement sur le disque ; bibliothèques déjà ouvertes
  et jamais ouvertes distinguées dans *Ouvrir une bibliothèque*.
- 📊 **Statistiques refaites** (2.10.0) : tableau de bord en cartes, filtrage croisé au clic,
  qualité de l'index, santé (doublons, rafales, RAW + JPEG), export de l'instantané.
- 📍 **Photos proches** (2.11.0) : touche <kbd>M</kbd> → photos à moins de 1 km et à ± 7 jours
  (réglables, ou toutes les années pour voir un lieu évoluer) ; retour à la carte par le titre
  « Lieu : … » ; filtre de période, couleurs selon l'année.
- 🏘 **Noms de lieux** (2.12.0) : accordéon pays › région › ville (GeoNames, téléchargé une fois
  puis hors ligne) ; à la fermeture d'une photo, zoom sur son emplacement avec les photos autour.

### Version 2.8 — plein écran, écrans HiDPI, vidéos

- 🖥 **Plein écran** : la fenêtre s'ouvre maximisée, et l'accueil occupe toute sa largeur (2.8.1).
- 🔍 **Écrans HiDPI** : quand le bureau agrandit le texte, les fenêtres, colonnes et marges
  s'agrandissent avec lui, boîtes de message comprises (2.8.1).
- ▶ **Vidéos** : la visionneuse lit la vidéo avec VLC (ou le lecteur par défaut) d'un clic sur ▶
  ou avec la touche Entrée.

### Version 2.7 — consultation hors ligne

- 🖼 **Vignettes conservées hors ligne** : disque branché, iphotor garde en arrière-plan une
  vignette de chaque photo. Disque débranché, toutes les vues montrent un aperçu de chaque photo.
- 📍 **Photo introuvable** : la visionneuse affiche sa vignette et le **dernier emplacement
  connu** du fichier (bibliothèque, chemin du fichier et de l'original), pour le retrouver vite.

> [!WARNING]
> La 2.7.0 a été publiée pour essai : elle n'a pas encore été essayée dans l'application ni
> couverte par les tests. Voir [🗺 13. État du projet](#etat).

### Version 2.6 — panneau gauche en accordéon

- 🪗 **Accordéon** : un clic sur une rubrique la déplie ou la replie. En ouvrir une referme les
  autres du même niveau.
- 📅 **Toutes les photos** se déplie par année, puis par mois.
- 📚 **Albums** : les albums sont rangés dans leurs dossiers d'albums, comme dans iPhoto ou Photos.
- 📁 **Dossiers** : les dossiers du disque où se trouvent les originaux (par exemple
  `2017 › 07 › 14`), avec leurs sous-dossiers.
- 📂 **Mode dossier** : ouvrir un dossier affiche toujours ses images et celles de tous ses
  sous-dossiers.
- 🔢 Les nombres à partir de 1 000 ne sont plus coupés dans le panneau gauche.

> [!WARNING]
> La 2.6.0 a été essayée par l'auteur (accordéon, années, événements), pas encore couverte par les tests. Voir
> [🗺 13. État du projet](#etat).

<details>
<summary><strong>Versions précédentes (2.0 à 2.5)</strong></summary>

**Version 2.5** : version **Windows** (exécutable autonome, sans Python à installer) et
**page d'accueil intégrée** (bouton *Accueil*) qui présente l'application et donne accès à ses
fonctions.

<p align="center">
  <img src="iphotorlib/assets/accueil-clair.png" alt="Page d'accueil d'iphotor" width="620">
</p>

**Version 2.4** : barre d'outils regroupant les fonctions principales (explorer, analyser,
partager, organiser), adaptée à la largeur de la fenêtre.

**Version 2.3** : lieux géocodés et coordonnées GPS de la base Photos sur la carte.

**Version 2.2** : bibliothèques Photos 5 à 10 (version détectée, originaux restés dans iCloud,
photothèque partagée, mots-clés et personnes).

**Version 2.1** : bibliothèques Photos 5+ (expérimental), zoom dans la visionneuse, taille des
vignettes réglable, tri et défilement continu, filtre « Fichiers introuvables », recherche
`#tag`, notes personnelles, panier d'export, copie renommée et convertie, galerie HTML.

**Version 2.0** (détails : [guide des fonctionnalités](docs/guide-fonctionnalites.md)) :
- sélection multiple (Ctrl+clic, Maj+clic) et actions groupées ;
- recherche avancée multicritère (dates, appareil, objectif, ISO, GPS, tags…), recherches
  enregistrées et albums intelligents ;
- chronologie par année, mois et jour ;
- albums virtuels regroupant des photos de plusieurs sources, sans copie ;
- détection des doublons (sans jamais rien supprimer) et comparaison de photos ;
- statistiques en tableau de bord : indicateurs, qualité de l'index, photos par année (sur toute la
  largeur, part géolocalisée), habitudes jour × heure, périodes sans photos, appareils (nombre et
  volume), appareil principal par année, boîtier × objectif, ISO, focales, ouvertures, vitesses,
  orientation, format, tailles (médiane, P90, plus gros fichiers), doublons exacts, rafales, paires
  RAW + JPEG, dates à vérifier ; un clic sur une barre filtre tout l'écran, puis *Voir ces photos* ;
  échelle logarithmique ; export d'un instantané en Markdown, CSV ou JSON ;
- carte des photos géolocalisées sur fond OpenStreetMap (zoom à la molette, déplacement
  à la souris, groupes recalculés selon le zoom, vignettes au survol et sous la carte, photo en grand
  avec son emplacement sur le disque ; consultable disque débranché) ; **photos proches** d'une photo
  (touche M, menu de la photo, visionneuse, fenêtre *Informations*) dans un rayon et un écart de dates
  réglables, ou à la même place toutes années confondues pour voir le paysage évoluer ; filtre de
  période, couleurs selon l'année, vignettes rangées par année ; vue affichée sur la carte ; retour à
  la carte en cliquant le titre « Lieu : … » de la grille ; **lieux par pays › région › ville** (noms
  GeoNames téléchargés une fois, ≈ 11 Mo, puis recherche hors ligne) ; à la fermeture d'une photo
  ouverte depuis la carte, zoom sur son emplacement avec sa vignette et le nombre de photos autour ;
  **itinéraire** : les photos reliées dans l'ordre de prise de vue, une couleur et un repère par jour
  (J1, J2…), flèches de sens, distance à vol d'oiseau, pour la carte filtrée, une période au jour
  près, un lieu ou un groupe, ou un album (*Outils › Itinéraire de la vue affichée*) ; tracé par
  arrêts (50 m, 30 min), détail selon le zoom, puces J1…Jn pour isoler un jour, lecture du voyage
  photo par photo, survol croisé carte ↔ vignettes, fond de carte atténué ;
  diaporama, export CSV / JSON ;
- dossiers récents et favoris, surveillance des disques externes, diagnostic.

</details>

<a id="formats"></a>

## 🗂 1. Formats pris en charge

| Élément | Prise en charge |
|---|---|
| 🍎 Bibliothèque iPhoto (9.x) | ✅ via `AlbumData.xml` |
| 🖼 Bibliothèque Photos 1 à 4 (macOS 10.10 à 10.14) | ✅ via `database/photos.db` ou `Library.apdb` |
| 🖼 Bibliothèque Photos 5 à 10 (macOS 10.15 à 15) | ✅ via `Photos.sqlite` (version détectée) : photos, vidéos, albums, dossiers, favoris, moments, photothèque partagée, mots-clés, personnes, lieux, coordonnées GPS ; originaux iCloud montrés par leur aperçu local. Vérifié sur des bibliothèques de test |
| 📷 JPEG, PNG, BMP, GIF, TIFF | ✅ |
| 📱 HEIC (iPhone) | ✅ si les paquets HEIC facultatifs sont installés |
| 🎞 RAW (CR2, NEF, ARW, DNG, PEF, SRW) | ✅ JPEG généré par iPhoto/Photos, sinon aperçu intégré au fichier, sinon `rawpy` (facultatif) |
| 🎬 Vidéos (MOV, MP4, AVI, MPG…) | ⚠ vignette seulement ; lecture avec l'application par défaut |
| 📂 Dossier quelconque | ✅ mode « Explorer un dossier » : JPG, PNG, GIF, BMP, TIFF, RAW, HEIC |

<a id="dependances"></a>

## 📦 2. Dépendances

| Paquet Debian | Rôle |
|---|---|
| `python3` (≥ 3.10) | interpréteur (Debian 13 : 3.13) |
| `python3-tk` | interface graphique Tkinter / ttk |
| `python3-pil` | Pillow, décodage des images |
| `python3-pil.imagetk` | affichage des images Pillow dans Tk |
| `python3-gi`, `gir1.2-gdkpixbuf-2.0`, `heif-gdk-pixbuf` | *facultatifs* : photos HEIC (iPhone) |
| `gir1.2-gtk-3.0`, ou `wl-clipboard` / `xclip` | *facultatifs* : copier une image dans le presse-papiers |
| `libimage-exiftool-perl` | *facultatif* : informations EXIF des fichiers HEIC ; **nécessaire au mode WRITE** (coordonnées GPS des JPEG, 5.0), version 13 ou plus |
| `python3-pillow-heif` | *facultatif* : HEIC via Pillow (affichage et EXIF) |
| `rawpy` (pip) | *facultatif* : développement des RAW sans aperçu intégré |
| `libreoffice-writer` | *facultatif* (V4) : export PDF des carnets et des catalogues (conversion de l'ODT) |
| `python3-numpy` | *facultatif* (V4) : recherche visuelle plus rapide ; nécessaire à DINOv2 |
| `python3-onnxruntime` | *facultatif* (V4) : modèle DINOv2 de la recherche visuelle (Meta, Apache 2.0, 24 Mo téléchargés à la demande) |
| `ffmpeg` | *facultatif* (4.1) : vidéo MP4 d'un itinéraire ou d'un carnet (appelé comme programme externe) |

> [!TIP]
> *Aide › Diagnostic* (ou `iphotor --diagnostic`) indique les modules facultatifs présents.
> `plistlib`, `sqlite3`, `threading`… font partie de la bibliothèque standard. Aucune nouvelle
> dépendance obligatoire depuis la version 2. Les documents ODT et Word sont écrits sans dépendance
> (bibliothèque standard et Pillow).

<a id="installation"></a>

## 💾 3. Installation

### 🐧 Debian 13

#### Option A : paquet .deb (recommandé)

Téléchargez le paquet `iphotor_<version>_all.deb` de la [dernière release](../../releases/latest),
puis, dans le dossier du téléchargement :

```bash
sudo apt install ./iphotor_*_all.deb
```

`apt` installe automatiquement les dépendances. L'application apparaît dans le menu
(« iphotor ») et se lance aussi avec la commande `iphotor`. Pour la désinstaller :

```bash
sudo apt remove iphotor
```

Pour reconstruire le paquet depuis les sources : `./packaging/build-deb.sh` (résultat dans
`dist/`). La licence est installée dans `/usr/share/doc/iphotor/` (`copyright`, `LICENSE`).

#### Modules facultatifs (Debian)

| Pour… | Commande |
|---|---|
| 🖼 Photos HEIC (iPhone) | `sudo apt install python3-gi gir1.2-gdkpixbuf-2.0 heif-gdk-pixbuf` (installés avec le paquet, recommandés) |
| 📄 Export **PDF** des carnets et catalogues (V4) | `sudo apt install libreoffice-writer` |
| 🎬 **Vidéo** d'un itinéraire ou d'un carnet (4.1) | `sudo apt install ffmpeg` |
| 🔍 Recherche visuelle **DINOv2** (V4) | `sudo apt install python3-onnxruntime python3-numpy`, puis dans iphotor : *Outils › Recherche visuelle…* › *Télécharger le modèle (24 Mo)…* |
| ▶ Lecture des vidéos | `sudo apt install vlc` (sinon le lecteur par défaut) |
| 🏷 EXIF des fichiers HEIC, 📍 **coordonnées GPS des JPEG** (mode WRITE, 5.0) | `sudo apt install libimage-exiftool-perl` |

Le paquet iphotor les cite en `Suggests` (LibreOffice et ffmpeg depuis la 4.1). Sans ces modules,
iphotor fonctionne : l'entrée PDF est grisée, la vidéo explique comment installer ffmpeg et la
recherche visuelle propose l'empreinte intégrée. *Aide › Diagnostic* indique ce qui est présent.

#### Option B : script seul

```bash
sudo apt install python3-tk python3-pil python3-pil.imagetk
```

Facultatif, pour les photos HEIC :

```bash
sudo apt install python3-gi gir1.2-gdkpixbuf-2.0 heif-gdk-pixbuf
```

```bash
chmod +x iphotor.py
```

Gardez le dossier `iphotorlib/` (avec ses sous-dossiers `documents/` et `assets/`) à côté de
`iphotor.py` : il contient la logique des fonctionnalités des versions 2 à 4. Aucun serveur n'est
nécessaire ; Internet ne sert qu'au fond de carte, aux téléchargements faits sur demande et, sur
confirmation, à la recherche Wikipédia du contexte de la diapo. Les modules facultatifs sont les
mêmes que ci-dessus.

### 🪟 Windows 10 / 11

> [!WARNING]
> **Archive en préparation** : aucune archive Windows n'est jointe aux releases 2.5.0 à 5.0.0.
> Depuis la V4, la CI fabrique l'exécutable et l'essaie automatiquement avec succès, mais il n'a pas
> encore été essayé à la main sous Windows ; il ne sera joint à une release qu'après cet essai.
> En attendant, la version Python fonctionne sous Windows :
>
> ```powershell
> py -m pip install pillow
> py iphotor.py
> ```
>
> Facultatif : `py -m pip install numpy onnxruntime` pour la recherche visuelle DINOv2,
> `pillow-heif` pour les HEIC ; LibreOffice installé dans `Program Files` pour l'export PDF ;
> `ffmpeg` pour la vidéo (4.1) : `winget install Gyan.FFmpeg`.

Une fois l'archive disponible : téléchargez `iphotor-<version>-windows-x64.zip` depuis la
[page des releases](../../releases), décompressez-le, puis double-cliquez sur
`iphotor\iphotor.exe`. Python n'est pas nécessaire.

- 🛡 **Avertissement au premier lancement** : l'exécutable n'est pas signé ; Windows affiche
  « Windows a protégé votre ordinateur ». Cliquez sur *Informations complémentaires*, puis
  *Exécuter quand même*.
- 💽 **Disques formatés pour Mac** (HFS+, APFS) : Windows ne les lit pas sans logiciel
  supplémentaire. Copiez la bibliothèque sur un disque NTFS ou exFAT, ou utilisez un pilote
  qui lit ces formats.
- 📁 **Données d'iphotor** : cache dans `%LOCALAPPDATA%\photoexplorer_iphoto`, préférences,
  favoris, tags et albums virtuels dans `%APPDATA%\iphotor`. La lecture seule est garantie de la
  même façon que sous Linux (comparaison des chemins sans tenir compte de la casse, comme
  Windows).
- ⚙ L'exécutable est fabriqué et testé sur une machine Windows de GitHub
  (`.github/workflows/windows.yml`) ; pour le construire soi-même :
  `packaging\build_windows.py`.
- 📜 L'archive contient `LICENSE.txt` (licence MIT d'iphotor) et `LICENCES-TIERS.txt` (Python,
  Tcl/Tk, Pillow et ses bibliothèques, PyInstaller, ressources utilisées à la demande).
- 🔍 L'archive n'embarque ni numpy ni onnxruntime : la recherche visuelle y propose l'empreinte
  intégrée seulement. LibreOffice, s'il est installé, sert à l'export PDF.
- 🎬 L'archive n'embarque pas `ffmpeg` (4.1). iphotor le cherche dans le `PATH`, à côté
  d'`iphotor.exe`, dans `Program Files\ffmpeg\bin`, `C:\ffmpeg\bin` et dans les dossiers de winget,
  Chocolatey et Scoop. Cette recherche n'a pas encore été essayée sous Windows.

<a id="lancement"></a>

## 🚀 4. Lancement

```bash
./iphotor.py
```

| Option | Effet |
|---|---|
| `--bibliotheque CHEMIN` (`-b`) | bibliothèque à ouvrir (défaut : la dernière ouverte, sinon `~/Pictures/iPhoto Library`) |
| `--reindexer` | force la reconstruction de l'index au démarrage |
| `--verifier` | contrôle de cohérence albums/dossiers/événements/photos, sans interface |
| `--diagnostic` | dépendances facultatives et emplacements des données, sans interface |
| `--gpx PARCOURS.gpx DOSSIER` | position proposée pour chaque photo du dossier d'après un parcours GPX, sans interface et sans rien écrire (5.0) ; avec `--decalage` (horloge de l'appareil, par exemple `-1:00:00`) et `--fuseau` (défaut `Europe/Paris`) |

La variable d'environnement `IPHOTOR_LIBRARY` peut aussi indiquer le chemin.

> [!NOTE]
> À la **première ouverture** d'une bibliothèque, son index est construit : de moins d'une
> seconde pour quelques milliers de photos à une quinzaine de secondes pour une bibliothèque
> d'environ 100 000 photos. Les ouvertures suivantes sont immédiates. Si aucune bibliothèque
> n'est trouvée au démarrage, la fenêtre « Ouvrir une bibliothèque » s'affiche. Au **tout
> premier lancement**, c'est la page d'accueil qui s'affiche (voir § 5).

<a id="utilisation"></a>

## 🧭 5. Utilisation

La barre du haut propose trois sources : **Bibliothèque iPhoto**, **Explorer un dossier** et
**Collections** (albums virtuels et historiques), le menu **Ouvrir ▾** (bibliothèque, dossier,
récentes, historiques) et le champ de recherche. La barre d'outils regroupe les fonctions
(chronologie, recherche avancée, carte, statistiques, *Audit ▾*, panier…) ; quand la fenêtre est
étroite, ses boutons n'affichent plus que leur icône (une info-bulle rappelle leur rôle). Le titre
de la vue se trouve au-dessus de la grille.

🏠 **Accueil** (2.5) : le bouton *Accueil*, à gauche des trois sources (ou *Affichage ›
Accueil*, *Aide › Accueil d'iphotor*), affiche une page de présentation dans la même fenêtre : à
quoi sert iphotor, ses fonctionnalités en quatre familles, les bibliothèques et formats pris en
charge (avec les dépendances facultatives), les garanties de confidentialité, les plateformes et
la version. Ses boutons lancent les vraies actions : *Ouvrir une photothèque*, *Explorer un
dossier*, recherche avancée, chronologie, doublons, statistiques, carte, diaporama, export…
L'explorateur garde son état : un clic sur une source, sur *Explorer mes photos* ou à nouveau sur
*Accueil* y ramène. L'accueil s'affiche au premier lancement ; la case *Afficher cet accueil au
démarrage* le montre à chaque fois. La page ne lit ni base de données ni miniature et ne demande
aucune connexion.

🌓 **Thème** : *Affichage › Thème sombre*, ou le bouton lune / soleil en haut à droite. Le choix
est mémorisé dans `~/.config/iphotor/config.json`. Chaque mode garde son état (sélection, page,
recherche, position dans la grille) quand on passe de l'un à l'autre.

### 📚 Mode « Bibliothèque iPhoto »

- **Plusieurs bibliothèques** : *Fichier › Ouvrir une bibliothèque…* (Ctrl+O) affiche les
  bibliothèques récentes et celles détectées sur les disques montés (`/media/<utilisateur>`,
  `/mnt`, `~/Images`…), avec leur état, en couleur : en vert la bibliothèque actuelle, en noir
  avec une coche celles déjà ouvertes (indexées, avec la date de l'index), en orange et en gras
  celles jamais ouvertes, en gris celles inaccessibles. Le bouton *Parcourir…* permet de
  choisir un dossier à la main. *Fichier › Bibliothèques récentes* donne un accès direct.
  Chaque bibliothèque a son propre index et son propre cache de miniatures, et l'application
  rouvre la dernière bibliothèque utilisée.
- **Bibliothèques Photos** (`.photoslibrary`, Photos 1 à 4) : elles s'ouvrent comme les
  bibliothèques iPhoto. Les albums et dossiers créés par l'utilisateur sont repris, les
  « moments » de Photos deviennent les événements (un par jour et par lieu), et les photos
  marquées favorites forment l'album « Favoris ». Les bibliothèques Photos 5 à 10 (macOS 10.15
  à 15, base `Photos.sqlite`) s'ouvrent aussi : la version est détectée, les photos dont
  l'original n'est que dans iCloud sont montrées par leur aperçu local, les photos masquées ne
  sont pas affichées.
- **Panneau gauche en accordéon** (2.6) : un clic sur une ligne affiche ses photos et la déplie
  ou la replie ; en ouvrir une referme les autres du même niveau.

  | Rubrique | Contenu | Une fois dépliée |
  |---|---|---|
  | 🖼 *Toutes les photos* | toute la photothèque, par date de prise de vue | une entrée par année (les plus récentes d'abord), puis par mois ; *Sans date* s'il y a lieu |
  | 📅 *Chronologie* | frise par année, mois et jour | — |
  | ❤ *Mes favoris*, 🏷 *Tags* | photos marquées dans iphotor | un tag par ligne |
  | 📚 *Albums* | l'arborescence d'origine (iPhoto ou Photos) | dossiers d'albums puis albums, triés par nom ; les homonymes au même endroit sont distingués par la date de leur première photo |
  | 🗓 *Événements* | regroupés par année | cliquer sur une année affiche toutes ses photos |
  | 📁 *Dossiers* | les dossiers du disque où se trouvent les originaux | sous-dossiers ; un clic affiche les photos du dossier et de tous ses sous-dossiers ; une suite de dossiers uniques (`2017 › 07 › 14`) s'ouvre d'un seul clic |
  | ⚠ *Fichiers introuvables* | vérifie la présence de chaque fichier | — |

  En bas du panneau, un bandeau rouge donne le **nombre de fichiers introuvables** (vérifié en
  arrière-plan à l'ouverture de la bibliothèque) avec *Afficher*, *Retrouver…* (recherche par nom
  dans un autre dossier ou disque ; les fichiers retrouvés sont rassemblés dans un album virtuel,
  la bibliothèque n'est pas modifiée) et *⋯* (revérifier, copier la liste).

- **Grille** : défilement continu par défaut (2.15) ; en défilant, une pastille près de la
  barre indique le mois, l'année et le rang de la première photo visible. La pagination par 100
  reste disponible (*Affichage › Défilement continu* décoché) : boutons *Précédent / Suivant*,
  Page préc. / Page suiv., Ctrl+G pour aller à une page, Ctrl+Début et Ctrl+Fin.
  Sous chaque vignette : titre, date et nom du fichier ; une ligne identique pour toutes les
  photos de la vue (même légende, même jour) n'est pas répétée mais indiquée une fois sous le
  titre. Sur la photo : **VIDÉO**, **RAW** ou **RAW+JPG**, une épingle si elle est géolocalisée,
  la note et le favori. **Au survol** : une case pour la sélectionner, un cœur pour le favori et
  une pastille **📍 M** qui ouvre ses photos proches sur la carte ; la barre d'état rappelle les
  touches (**M** carte, **Espace** aperçu plein écran, **F** favori). Une **légende des
  pastilles** au-dessus de la grille montre chacune avec son sens (*Masquer ×*, ou *Affichage ›
  Légende des pastilles des vignettes*) ; survoler une pastille cliquable affiche aussi son rôle
  dans la barre d'état. Une bulle donne toutes les
  informations (date et heure, événement, note, tags, commentaire). Un bandeau rouge « Fichier
  introuvable » signale une photo absente du disque.
- **En-tête allégé** (2.15) : *Ouvrir ▾* regroupe bibliothèque, dossier et bibliothèques
  récentes ; *Audit ▾* regroupe doublons, comparaison, analyse des métadonnées et fichiers
  introuvables ; le bouton *Panier* affiche le nombre de photos du panier.
- **Lecture seule** : la barre d'état dit pourquoi (*par conception*, *disque verrouillé* ou
  *sans droit d'écriture*) ; un clic détaille ce qu'iphotor écrit (ses propres fichiers) et ce
  qu'il ne modifie jamais. Il n'y a pas de mode écriture.
- **Visionneuse** (clic sur une vignette) : photo ajustée à la fenêtre sans déformation,
  légende, commentaire, date, note, nom de fichier et événement. Une mention indique l'origine
  de l'image (version retouchée, rendu du RAW, aperçu intégré, miniature). Navigation ← / →,
  Début / Fin, Échap pour fermer. Elle parcourt toute la vue courante, pas seulement la page.
  **R** tourne l'affichage d'un quart de tour (le fichier n'est pas modifié), **F11** passe en
  plein écran ; ouverte par **Espace** depuis la grille, elle s'affiche en plein écran et Espace
  la referme.
  **Vidéo** : un clic sur ▶ au centre de l'aperçu, ou la touche Entrée, la lit avec VLC s'il est
  installé, sinon avec le lecteur vidéo par défaut du système.
  **Photo introuvable** (disque débranché, fichier déplacé) : la vignette conservée par iphotor
  s'affiche en grand, avec en dessous le **dernier emplacement connu** (nom et chemin de la
  bibliothèque, chemin du fichier et de l'original).
- 🖼 **Consultation hors ligne** : tant que la bibliothèque est branchée, iphotor prépare en
  arrière-plan la vignette de chaque photo (sans gêner l'affichage, arrêt si le disque est
  débranché, reprise au rebranchement). Débranchée, la bibliothèque reste ainsi consultable avec un
  aperçu de chaque photo dans toutes les vues. Réglage : *Fichier › Conserver les vignettes de
  toute la bibliothèque (hors ligne)* (activé par défaut). Ordre de grandeur : environ 15 Ko par
  photo, soit environ 1,3 Go pour 85 000 photos, dans le cache (§ 7).
- **Recherche** (Ctrl+F, puis Entrée) : insensible à la casse **et aux accents** (`ete` trouve
  `Été`). Elle porte sur la légende, le commentaire, le nom de fichier et le nom d'événement des
  photos, et sur les noms d'albums, de dossiers et d'événements, qui apparaissent sous le nœud
  « Résultats » de l'arborescence. Portée : toute la photothèque ou l'album sélectionné.

<a id="historiques"></a>

### 🕘 Historiques (bibliothèques et dossiers)

Deux vues du mode *Collections* rassemblent tout ce qu'iphotor a déjà vu, **des plus récentes aux
plus anciennes**, avec une entrée par année (et *Sans date*) dans le panneau gauche. Elles sont lues
dans les fichiers d'iphotor seulement : aucune bibliothèque ni aucun dossier n'est relu pour les
afficher, et elles restent consultables disque débranché (vignettes déjà en cache).

| | 🕘 Historique des bibliothèques (2.16) | 📂 Historique des dossiers (2.17) |
|---|---|---|
| Ouvrir | *Ouvrir ▾*, *Fichier*, <kbd>Ctrl</kbd>+<kbd>H</kbd>, *Collections › Historique des bibliothèques* | *Ouvrir ▾*, *Fichier*, <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>H</kbd>, *Collections › Historique des dossiers* |
| Source | l'index de chaque bibliothèque déjà ouverte | la liste d'images gardée à chaque visite d'un dossier (les dossiers ouverts avant la 2.17 y figurent) |
| Date | date de prise de vue de l'index | date EXIF si les métadonnées ont été lues, sinon date du fichier |
| Sous la vignette | le nom de la bibliothèque | le nom du dossier parent |
| Clic, source branchée | la photo s'ouvre dans la visionneuse | l'image s'ouvre dans la visionneuse |
| Clic, source absente | message : nom et emplacement de la bibliothèque à brancher, puis à ouvrir | message : dossier et emplacement à brancher, avec l'offre de l'ouvrir ; « déplacé, renommé ou supprimé » si le dossier est là mais pas le fichier |
| Clic droit sur une vignette | *Ouvrir sa bibliothèque* | *Ouvrir son dossier « … »* |
| Clic droit sur l'entrée | *Relire l'historique* (bibliothèques ouvertes depuis) | *Relire l'historique* (dossiers ouverts depuis) |
| Ordre de grandeur (poste de l'auteur) | 7 bibliothèques, 95 665 photos | 6 dossiers, 495 904 images, chargées en 1,4 s |

> [!NOTE]
> Disque débranché, l'historique des dossiers ne retrouve les vignettes des dossiers visités avant
> la 2.17 qu'après une nouvelle visite (la date exacte des fichiers, qui sert de clé au cache des
> vignettes, n'était pas encore gardée).

### 📂 Mode « Explorer un dossier »

- **Ouvrir un dossier** : *Ouvrir ▾ › Un dossier d'images…*, *Fichier › Ouvrir un dossier…* ou
  Ctrl+Maj+O. Le sélecteur de dossiers de Tk s'ouvre ; le dossier choisi est
  analysé en arrière-plan, puis ses images s'affichent en grille. Le dernier dossier ouvert est
  rouvert au retour dans ce mode.
- **Formats** : JPG, JPEG, PNG, GIF, BMP et TIFF. Les fichiers et dossiers cachés (dont les
  fichiers `._*` laissés par macOS sur les disques externes) sont ignorés, ainsi que les liens
  symboliques vers des dossiers.
- **Sous-dossiers inclus** (2.6) : ouvrir un dossier affiche ses images et celles de tous ses
  sous-dossiers. Le panneau gauche affiche l'arborescence des sous-dossiers qui contiennent des
  images ; un clic sur un sous-dossier n'affiche que ses images (et celles de ses propres
  sous-dossiers). Décocher *Inclure les sous-dossiers* limite l'affichage au dossier lui-même,
  jusqu'à la prochaine ouverture d'un dossier.
- **Tri** : par nom (ordre naturel : `IMG_2` avant `IMG_10`), par date de modification ou par
  taille, dans les deux sens. Le tri choisi est mémorisé.
- **Recherche** (Ctrl+F, puis Entrée) : sur le nom de fichier, insensible à la casse et aux
  accents, dans le dossier ou le sous-dossier sélectionné.
- **Grille** : la même que pour les bibliothèques (défilement continu, pastilles, survol), avec le
  nom du fichier, la date de modification et la taille sous chaque miniature. Le survol affiche le
  chemin complet dans la barre d'état.
- **Changements depuis la dernière visite** : iphotor garde la liste des images de chaque dossier
  ouvert (dans son cache) et signale les images ajoutées, modifiées ou disparues. Ces listes
  alimentent aussi l'[historique des dossiers](#historiques).
- **Visionneuse** (clic sur une miniature) : la même que pour les bibliothèques, avec navigation
  précédente / suivante sur toutes les images de la vue. Elle affiche le dossier, la date de
  modification, la taille, les **dimensions** et le **chemin d'accès** de l'image.
- **F5** (ou *Fichier › Recharger*) relance l'analyse du dossier, en gardant le choix de la case
  *Inclure les sous-dossiers*.

### 📋 Copier, favoris, tags et EXIF (dans les deux modes)

Un **clic droit** sur une vignette, ou les boutons de la visionneuse, donnent accès aux actions
suivantes. Les raccourcis s'appliquent à la photo affichée dans la visionneuse, ou à la vignette
survolée par le pointeur dans la fenêtre principale.

| Action | Raccourci | Effet |
|---|---|---|
| 📋 Copier l'image | <kbd>Ctrl</kbd>+<kbd>C</kbd> | place l'image dans le presse-papiers ; elle se colle (Ctrl+V) dans un traitement de texte, un logiciel de retouche, une messagerie… |
| 🔗 Copier le chemin du fichier | <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>C</kbd> | copie le chemin d'accès du fichier, sous forme de texte |
| 📤 Copier vers un dossier… | <kbd>Ctrl</kbd>+<kbd>S</kbd> | copie le fichier de la photo dans le dossier choisi |
| ❤ Ajouter aux favoris / retirer | <kbd>F</kbd> | la photo apparaît dans « Mes favoris » ; un cœur s'affiche sur sa vignette |
| 🏷 Tags… | <kbd>T</kbd> | cocher des tags existants ou en créer (séparés par des virgules) |
| ℹ Informations EXIF… | <kbd>I</kbd> | appareil, objectif, date de prise de vue, temps de pose, ouverture, ISO, focale, flash, orientation, coordonnées GPS… puis toutes les balises par groupe |

- **Copier un élément du panneau gauche** : clic droit sur l'élément › *Copier « … » vers un
  dossier…*, ou *Fichier › Copier l'élément sélectionné vers un dossier…* (Ctrl+Maj+S).
  Fonctionne pour un album, un événement, un dossier, une année d'événements, *Toutes les
  photos*, une année ou un mois de *Toutes les photos* (2.6), un dossier du disque (2.6), les
  résultats d'une recherche, *Mes favoris* et un tag.
  - Un sous-dossier portant le nom de l'album est créé (option décochable).
  - Un **dossier d'albums** est copié avec sa structure : un sous-dossier par album ou
    sous-dossier. Un **dossier du disque** garde aussi ses sous-dossiers.
  - Une **année d'événements** donne un sous-dossier par événement.
  - En mode « Explorer un dossier », un dossier est copié avec ses sous-dossiers (seules les
    images affichées par iphotor sont copiées).
- **Fichier copié** (bibliothèques) : la *version affichée* (retouchée si elle existe) ou le
  *fichier original* (tel que sorti de l'appareil, RAW compris).
- **Sécurité des copies** : un fichier existant n'est jamais remplacé (« IMG_0001 (2).jpg »),
  la date de modification d'origine est conservée, et les noms incompatibles avec les clés USB
  (FAT, exFAT) sont corrigés. Une copie vers une bibliothèque ou vers le dossier consulté est
  refusée. L'espace libre est vérifié avant de commencer. La copie se fait en arrière-plan, avec
  une barre de progression et un bouton *Annuler*. Les photos introuvables (disque débranché)
  sont signalées à la fin.
- **Mes favoris et Tags** : deux entrées du panneau gauche, sous *Toutes les photos* (ou sous le
  dossier ouvert). Un clic affiche les photos correspondantes ; un clic droit sur un tag permet
  de le renommer ou de le retirer de toutes les photos. Les favoris et les tags sont propres à
  chaque bibliothèque ; ceux des dossiers explorés sont liés au chemin des fichiers. Ils sont
  enregistrés par iphotor (voir § 7) : **la bibliothèque n'est pas modifiée**, et les favoris ou
  mots-clés définis autrefois dans iPhoto ne sont pas touchés.
- **EXIF** : lus dans le fichier original. Le bouton *Copier le texte* copie toutes les
  informations ; *Voir sur une carte* ouvre la position GPS dans OpenStreetMap (navigateur).
  Pour les fichiers HEIC, installez `exiftool` (paquet `libimage-exiftool-perl`).

<a id="raccourcis"></a>

### ⌨ Raccourcis clavier

| Où | Touche | Effet |
|---|---|---|
| 🪟 Partout | <kbd>Ctrl</kbd>+<kbd>O</kbd> / <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>O</kbd> | ouvrir une bibliothèque / un dossier |
| | <kbd>Ctrl</kbd>+<kbd>H</kbd> / <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>H</kbd> | historique des bibliothèques / des dossiers |
| | <kbd>Ctrl</kbd>+<kbd>F</kbd> / <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>F</kbd> | rechercher / recherche avancée |
| | <kbd>Ctrl</kbd>+<kbd>K</kbd> | nuages de mots-clés et de commentaires |
| | <kbd>Ctrl</kbd>+<kbd>A</kbd> | sélectionner la page |
| | <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>S</kbd> | copier l'élément du panneau gauche vers un dossier |
| | <kbd>F5</kbd> | relire le dossier exploré |
| | <kbd>Ctrl</kbd>+<kbd>,</kbd> | réglages (V3) |
| | <kbd>Ctrl</kbd>+<kbd>Q</kbd> | quitter |
| 🔢 Pagination (défilement continu décoché) | <kbd>Ctrl</kbd>+<kbd>G</kbd>, <kbd>Page préc.</kbd> / <kbd>Page suiv.</kbd>, <kbd>Ctrl</kbd>+<kbd>Début</kbd> / <kbd>Ctrl</kbd>+<kbd>Fin</kbd> | aller à une page, page précédente / suivante, première / dernière |
| 🖼 Vignette survolée ou visionneuse | <kbd>Espace</kbd> | aperçu plein écran (Espace referme) |
| | <kbd>M</kbd> | photos proches sur la carte |
| | <kbd>F</kbd> · <kbd>T</kbd> · <kbd>N</kbd> · <kbd>I</kbd> | favori · tags · note personnelle · informations EXIF (dans la visionneuse : panneau d'informations, d'où s'ouvre la fenêtre complète) |
| | <kbd>Ctrl</kbd>+<kbd>C</kbd> / <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>C</kbd> / <kbd>Ctrl</kbd>+<kbd>S</kbd> | copier l'image / son chemin / vers un dossier |
| 🔍 Visionneuse | <kbd>←</kbd> <kbd>→</kbd>, <kbd>Début</kbd> <kbd>Fin</kbd> | photo précédente / suivante, première / dernière |
| | <kbd>R</kbd> · <kbd>F11</kbd> | tourner l'affichage d'un quart de tour · plein écran |
| | <kbd>0</kbd> · <kbd>1</kbd> | ajuster à la fenêtre · taille réelle |
| | <kbd>Entrée</kbd> · <kbd>Échap</kbd> | lire la vidéo · fermer |
| 🗺 Carte | <kbd>+</kbd> / <kbd>-</kbd>, molette | zoom |
| 🎞 Diaporama | <kbd>Espace</kbd> · <kbd>I</kbd> · <kbd>L</kbd> · <kbd>F</kbd> | pause · informations · boucle · plein écran |

<a id="lecture-seule"></a>

## 🔒 6. Règle de lecture seule

> [!IMPORTANT]
> iphotor ne modifie, ne déplace, ne renomme et ne supprime **jamais** rien dans une bibliothèque
> ou dans un dossier consulté. Cette protection repose sur le code, car les disques HFS+ sont
> souvent montés en écriture.

- Tous les fichiers de la bibliothèque sont ouverts en mode `rb` uniquement.
- Rien n'est jamais écrit dans la bibliothèque : un garde-fou (`LibraryManager.assert_outside`)
  refuse toute écriture dont la cible se trouverait dans la bibliothèque.
- Les bases SQLite internes d'iPhoto (`Database/`) ne sont pas utilisées.
- La base d'une bibliothèque Photos n'est jamais ouverte sur place : elle est copiée, avec son
  journal WAL, dans le dossier de cache, lue depuis cette copie, puis la copie est supprimée.
- Les dossiers explorés sont traités de la même façon : seules la liste des fichiers
  (`os.scandir`) et leur lecture sont utilisées, et un garde-fou (`FolderLibrary.assert_outside`)
  refuse toute écriture dans le dossier consulté. Rien n'y est jamais déplacé ni supprimé.
- Le panneau *Dossiers* (2.6) est calculé à partir de l'index seul : il ne relit pas le disque.
- Les **historiques** (2.16, 2.17) ne lisent que les fichiers d'iphotor (index des bibliothèques,
  listes d'images des dossiers) ; le garde-fou couvre toutes les bibliothèques et tous les dossiers
  qu'ils contiennent.
- La **rotation** (touche R) ne tourne que l'affichage : le fichier n'est pas modifié.
- Le bouton « Ouvrir ↗ » de la visionneuse passe le fichier à `xdg-open`, et le bouton ▶ d'une
  vidéo la passe à VLC (ou au lecteur par défaut). Le fichier est alors ouvert par une autre
  application, en lecture.
- Les copies lisent les fichiers sources et écrivent uniquement dans le dossier de destination
  choisi. Celui-ci ne peut pas se trouver dans une bibliothèque ou dans le dossier consulté.
- Les favoris et les tags ne sont pas écrits dans les photos ni dans la bibliothèque.
- **Seule exception, la V5 (mode WRITE)** : sur demande, photo par photo, iphotor écrit les
  **coordonnées GPS** d'un **JPEG d'un dossier exploré**, après une prévisualisation, une
  confirmation et une **sauvegarde vérifiée** ; il vérifie ensuite que rien d'autre n'a changé,
  pixels compris, et l'original peut être restauré à l'octet près. Les bibliothèques iPhoto et
  Photos (même ouvertes comme dossier), les autres formats, les liens, les albums virtuels et les
  sauvegardes restent en lecture seule. Détail :
  [docs/architecture/READ_ONLY_WRITE.md](docs/architecture/READ_ONLY_WRITE.md).
- **V4** : collections, voyages, catalogues et index visuel sont des fichiers d'iphotor. Légendes,
  récits et titres ne sont jamais écrits dans les photos. Un export crée toujours un nouveau fichier
  (ou un nouveau dossier) hors des sources, avec des copies réduites sans métadonnées. Une image
  choisie sur le disque pour la recherche visuelle est seulement lue, jamais importée. Supprimer un
  voyage, un catalogue ou l'index visuel ne supprime aucune photo.

<a id="cache"></a>

## 🗃 7. Organisation du cache

Tout est stocké dans `~/.cache/photoexplorer_iphoto/` (ou `$XDG_CACHE_HOME/photoexplorer_iphoto/`),
avec **un dossier par bibliothèque** :

```
~/.cache/photoexplorer_iphoto/
├── bibliotheques/
│   ├── iPhoto_Library-0123456789/      <nom>-<empreinte du chemin>
│   │   ├── index.sqlite3               index des photos, albums, dossiers, événements (≈ 120 Mo)
│   │   ├── nuages.sqlite3              commentaires uniques et mots des titres et événements (nuages)
│   │   ├── metadata.sqlite3            métadonnées lues dans les photos (EXIF, GPS, lieux nommés, empreintes)
│   │   ├── visuel.sqlite3              (V4) index de la recherche visuelle, effaçable seul
│   │   └── thumbs/                     vignettes 200 px générées à la demande
│   │       ├── 00/ … ff/               répartition par identifiant de photo
│   │       └── <id>_<horodatage>.jpg
│   └── Autre_bibliotheque-9876543210/
│       └── …
├── dossiers/
│   ├── thumbs/                         vignettes des dossiers explorés (mode « Explorer un dossier »)
│   │   ├── 00/ … ff/
│   │   └── <empreinte du chemin, de la taille et de la date>.jpg
│   ├── instantanes/                    liste des images de chaque dossier ouvert (changements, historique)
│   │   └── <empreinte du dossier>.json
│   ├── metadata.sqlite3                métadonnées lues dans les images des dossiers (EXIF, GPS…)
│   └── visuel.sqlite3                  (V4) index de la recherche visuelle des dossiers
├── lieux/
│   └── lieux.sqlite3                   noms de lieux GeoNames (≈ 17 Mo avec les autres noms des villes, ≈ 8 Mo dans l'ancien format ; téléchargés à la demande)
├── modeles/                            (V4) modèle DINOv2 téléchargé sur demande (≈ 24 Mo)
├── wikipedia/                          textes Wikipédia relus, `wikipedia.json`
└── tuiles/                             fond de carte OpenStreetMap (<zoom>/<x>/<y>.png)
```

Ordres de grandeur sur le poste de l'auteur : bibliothèques 1,3 Go (vignettes hors ligne de
≈ 95 000 photos comprises), dossiers 412 Mo, lieux 8 Mo, tuiles 19 Mo.

Les vignettes des dossiers explorés sont repérées par le chemin, la taille et la date de
modification du fichier : une image modifiée obtient une nouvelle vignette. Si le dossier exploré
contient lui-même le cache (par exemple tout le dossier personnel), les vignettes ne sont pas
enregistrées, pour ne rien écrire dans le dossier consulté.

| Fichier | Contenu |
|---|---|
| ⚙ `~/.config/iphotor/config.json` | préférences : dernière bibliothèque, liste des récentes, dernier dossier exploré, dossiers récents et favoris, tri, thème, dernier dossier de destination des copies, préparation des vignettes hors ligne (`offline_thumbs`)… (l'option des sous-dossiers n'y est plus enregistrée depuis la 2.6) |
| ❤ `~/.local/share/iphotor/annotations.sqlite3` | favoris, tags et notes (ou `$XDG_DATA_HOME/iphotor/`) : ce ne sont pas des caches, ils ne sont pas effacés quand on vide le cache. Pour les sauvegarder, copiez ce fichier |
| 📚 `~/.local/share/iphotor/collections.sqlite3` | albums virtuels, collections intelligentes et recherches enregistrées |
| 🧳 `~/.local/share/iphotor/projets.sqlite3` | (V4) carnets de voyages et catalogues : références des photos, légendes, textes, réglages ; versionné, sauvegarde `.bak-vN` avant migration |

Le cache unique de la version 1.0.0 est déplacé automatiquement dans le dossier de sa
bibliothèque au premier lancement.

- **index.sqlite3** contient les tables :
  - `photos` : métadonnées et chemins macOS d'origine,
  - `albums` : albums, dossiers, événements, avec `AlbumId`, `Parent` et le type d'origine,
  - `album_photos` : contenu ordonné de chaque album,
  - `photo_gps` : coordonnées GPS lues dans la base Photos,
  - `meta` : taille et date des fichiers source, version du schéma.
- **nuages.sqlite3** (*Outils › Nuages*) : chaque commentaire différent, une seule fois, avec les
  photos qui le portent (`comments`, `comment_photos`), et les mots des titres et des noms
  d'événements (`words`, `word_photos`). Recalculé quand l'index change. Les commentaires ne sont
  jamais découpés en mots.
- **Validité** : à chaque ouverture, la taille et la date de modification des fichiers source
  (`AlbumData.xml` pour iPhoto, base et journal WAL pour Photos) sont comparées à celles
  enregistrées. L'index n'est reconstruit qu'en cas de différence (ou via *Fichier ›
  Reconstruire l'index*). La reconstruction se fait dans un fichier temporaire, remplacé à la
  fin : l'ancien index reste valable en cas d'échec.
- **Vignettes** : le cache est rempli au fil de la navigation à partir des miniatures de la
  bibliothèque (`ThumbPath` pour iPhoto, `resources/proxies/derivatives` pour Photos), ou à
  défaut de l'image elle-même. Le nom de fichier inclut la date de modification de la photo.
  Les vignettes déjà en cache restent visibles même quand le disque est débranché.
  *Fichier › Vider le cache des miniatures* les supprime sans toucher à la bibliothèque, et
  désactive leur préparation automatique (sinon elles seraient aussitôt refaites).
- **Instantanés des dossiers** (`dossiers/instantanes/`) : un fichier JSON par dossier ouvert
  (racine, date, sous-dossiers inclus ou non, taille et date de chaque fichier, et depuis la 2.17 sa
  date exacte). Ils servent à signaler les changements et à l'historique des dossiers : les
  supprimer vide cet historique.
- 🧹 Supprimer tout le dossier `~/.cache/photoexplorer_iphoto/` est sans risque : il sera
  recréé (l'historique des dossiers repart de zéro, celui des bibliothèques se reconstitue en les
  rouvrant). *Fichier › Vider le cache des miniatures* ne concerne que la bibliothèque ouverte.

<a id="choix-techniques"></a>

## 🛠 8. Choix techniques

- **Chemins** : les chemins macOS du XML (`/Volumes/<disque>/<bibliothèque>/…`, valeur
  « Archive Path ») sont convertis vers l'emplacement réel de la bibliothèque sous Linux.
  L'existence de chaque fichier est vérifiée, avec tolérance aux formes Unicode NFC/NFD
  (disques HFS+).
- **Fichier affiché (iPhoto)** : `ImagePath` en priorité (pour les RAW CR2, c'est le JPEG de
  `Previews`), puis `OriginalPath`, puis `ThumbPath`.
- **Fichier affiché (Photos)** : rendu de la version retouchée (`resources/media/version`),
  sinon rendu JPEG du RAW (`resources/media/master`), sinon l'original (`Masters/`). Les
  miniatures viennent de `resources/proxies/derivatives`. La base (`database/photos.db` ou
  `Library.apdb`) est **copiée dans le cache avec son journal WAL** avant d'être lue : elle
  n'est jamais ouverte dans la bibliothèque.
- **RAW** : quand aucun JPEG n'existe, iphotor affiche l'aperçu JPEG pleine taille intégré au
  fichier RAW (CR2, NEF, ARW, DNG, PEF, SRW). Les données RAW elles-mêmes ne sont pas décodées.
- **HEIC** : décodé par GdkPixbuf (paquets `python3-gi`, `gir1.2-gdkpixbuf-2.0`,
  `heif-gdk-pixbuf`, recommandés par le paquet .deb).
- **Événements** : les albums de type `Event` sont reliés aux `List of Rolls` par `GUID` =
  `ProjectUuid`. Le champ `Roll` des photos pointe sur `RollID`, qui est différent de
  l'`AlbumId` de l'événement.
- **Identité des albums** : toujours par `AlbumId`, jamais par nom. Les doublons de clés et les
  clés de photos inexistantes (fréquentes dans les `KeyList` de dossiers) sont ignorés.
  `KeyListString` est pris en charge comme alternative à `KeyList`.
- **Dossiers du disque** (2.6) : chemin de l'original (à défaut, du fichier affiché) lu dans
  l'index ; le préfixe de la bibliothèque et le dossier `Masters` ou `originals` sont retirés.
  Les photos référencées hors de la bibliothèque sont regroupées à partir de leur dernier
  dossier commun.
- **Interface** : Tkinter et ttk (thème `clam` personnalisé). Les couleurs viennent d'une
  palette centrale (`PALETTES`, clair et sombre) ; les boutons, champs et cases arrondis et
  toutes les icônes sont dessinés par Pillow au démarrage : aucune ressource externe, aucune
  dépendance supplémentaire.
- **Historiques** (2.16, 2.17) : l'historique des bibliothèques lit chaque `index.sqlite3`
  complet du cache ; celui des dossiers réunit les instantanés par chemin. Ils remplacent le temps
  de l'affichage la bibliothèque, le cache des vignettes et le chargeur de la grille (*duck
  typing*, comme le mode dossier). Les photos de l'historique des dossiers ne sont fabriquées
  qu'à l'affichage : ≈ 500 000 lignes compactes en mémoire.
- **Carte** : tuiles OpenStreetMap téléchargées par deux fils et mises en cache (`iphotorlib/tiles.py`),
  désactivables ; noms de lieux GeoNames hors ligne (`iphotorlib/lieux.py`), téléchargés une fois
  sur demande. Depuis le 01/01/2027 (5.0.1, prévue), la base (version 2) garde aussi les autres noms
  des villes (table `alias`, tirée de la colonne `alternatenames`) ; une base version 1 reste lue.
- **Wikipédia (4.1.3)** : `iphotorlib/wikipedia.py` interroge `fr.wikipedia.org` seulement après
  confirmation du nom saisi ; le texte relu est mis en cache dans `wikipedia/wikipedia.json`. Le rendu
  et l'export vidéo n'effectuent aucune requête.
- **Performances** : pagination SQL (`LIMIT/OFFSET`), vignettes chargées par 4 threads,
  décodage JPEG réduit (`draft`), images de la page précédente libérées à chaque changement de
  page, une seule image en grand en mémoire. Les années et mois de *Toutes les photos* ne sont
  calculés qu'au premier dépliage.

<a id="erreurs"></a>

## ⚠ 9. Messages d'erreur

| Situation | Comportement |
|---|---|
| 🔌 Disque externe débranché | message « Bibliothèque inaccessible » ; si un index existe, navigation possible dans toutes les vues, avec les vignettes conservées ; la visionneuse montre la vignette et le dernier emplacement connu du fichier |
| Photo déplacée ou supprimée | bandeau « Fichier introuvable » sur la vignette, message dans la visionneuse |
| Miniature absente | repli sur `ImagePath`, sinon placeholder « Aucun aperçu » |
| Image illisible ou corrompue | placeholder « Image illisible », message dans la visionneuse |
| Entrée XML incomplète | valeurs par défaut, entrée ignorée si l'identifiant manque |
| Album vide | « Cet album ne contient aucune photo. » |
| AlbumData.xml ou base Photos endommagé | message d'erreur ; l'index précédent est conservé |
| Bibliothèque Photos plus récente que Photos 10 | ouverte avec un avertissement (schéma non vérifié) |
| Photo HEIC sans paquets HEIC | miniature de la bibliothèque si elle existe, sinon vignette « Image introuvable » |
| RAW sans JPEG ni aperçu intégré | « Format RAW sans aperçu JPEG exploitable » |
| Dossier illisible sur le disque (erreur d'entrée/sortie) | repli sur un autre fichier de la photo, sans interrompre l'application |
| Dossier exploré inexistant ou sans droit de lecture | message « Dossier inaccessible » |
| Sous-dossier inaccessible pendant l'analyse | ignoré ; listé sous « ⚠ Dossiers inaccessibles » dans le panneau gauche, avec la raison |
| Dossier exploré sans image | « Aucune image (JPG, PNG, GIF, BMP, TIFF) dans ce dossier. » |
| Copie vers une bibliothèque ou le dossier consulté | refusée, avec un message |
| Destination sans droit d'écriture ou trop petite | refusée avant le début de la copie |
| Fichier à copier introuvable | ignoré ; listé dans le bilan de fin de copie |
| Presse-papiers indisponible | message proposant d'installer `wl-clipboard` ou `xclip`, ou de copier le chemin |
| EXIF illisible (HEIC sans exiftool, format inconnu) | message dans la fenêtre « Informations » |
| Historique : bibliothèque de la photo débranchée | message avec le nom et l'emplacement de la bibliothèque à brancher et à ouvrir |
| Historique : dossier de l'image débranché | message avec le dossier et son emplacement ; proposition de réessayer de l'ouvrir |
| Historique : image disparue d'un dossier présent | « déplacée, renommée ou supprimée depuis la dernière visite » |
| Tuiles de carte indisponibles (hors ligne) | zones déjà vues affichées depuis le cache ; ailleurs le fond reste vide, les photos restent placées |

<a id="verification"></a>

## ✅ 10. Vérification de cohérence

```bash
./iphotor.py --verifier
```

```bash
./iphotor.py --verifier -b "/chemin/vers/Ma photothèque.photoslibrary"
```

Le contrôle porte sur :
- les parents des albums, qui doivent être des dossiers existants ;
- le contenu des dossiers ;
- la correspondance entre chaque photo et son événement ;
- les références à des photos inexistantes ;
- la présence des fichiers, sur un échantillon de photos.

Il affiche aussi les noms partagés par plusieurs albums, pour vérifier que chacun garde son propre
contenu. Le code de sortie vaut 0 si tout est cohérent, 1 sinon.

<a id="tests"></a>

## 🧪 11. Tests

```bash
./tests/run_tests.sh
```

| Partie | Fichier |
|---|---|
| Compilation | tous les `.py` |
| Tests unitaires d'`iphotorlib` et du cœur | `tests/test_lib.py`, `tests/test_core.py`, `tests/test_osutil.py` |
| Bibliothèques Photos 5 à 10 | `tests/test_photos_versions.py` |
| Non-régression des fonctions 1.x | `tests/regression_gui.py` |
| Parcours utilisateurs de la version 2 | `tests/test_gui_v2.py` |
| Améliorations 2.1 à 2.4 | `tests/test_gui_21.py` |
| Page d'accueil (actions réelles, modes, thèmes, tailles de fenêtre, raccourcis, lecture seule) | `tests/test_accueil.py` |
| Design system (V3) | `tests/test_design.py` |
| Fermeture sans erreur Tk, 4 scénarios (V4) | `tests/fermeture_gui.py` |
| Collections à groupes, explorateur EXIF, lieux, migration des métadonnées (V4) ; préchargement des tuiles et annulation (4.1.2) — 21 tests | `tests/test_v4.py` |
| Carnets de voyages et documents HTML / ODT / DOCX / PDF (V4) | `tests/test_carnets.py`, démonstration `tests/demo_carnets.py` |
| Catalogues et mise en page (V4) | `tests/test_catalogues.py`, démonstration `tests/demo_catalogues.py` |
| Recherche visuelle : pertinence, reprise, lecture seule, absence de réseau (V4) | `tests/test_visuel.py`, jeu `tests/demo_visuel.py`, mesures `tests/mesure_visuel.py` |
| Export vidéo : plan, composition, MP4, arrêt, lecture seule, absence de réseau, tuiles nécessaires, contexte Wikipédia, zoom maximal, vignettes de parcours (4.1 à 4.1.4) — 38 tests | `tests/test_video.py`, interface `tests/test_gui_video.py`, mesures `tests/mesure_video.py` |
| Parcours GPX, KML, KMZ : validité, contenu, nouveau fichier seul, refus d'écrire dans une source (4.1.1) | `tests/test_parcours.py` |
| Base des villes GeoNames : autres noms (filtre, doublons, accents), installation, recherche, ancienne base version 1 (5.0.1, prévue) — 11 tests, sans réseau | `tests/test_lieux.py` |
| Mode WRITE (5.0) : sécurité, intégrité, sauvegardes, restauration, coupures, disque plein, formats — ExifTool réel | `tests/test_write_gps.py`, interface `tests/test_gui_write.py` ; plan [docs/testing/WRITE_TEST_PLAN.md](docs/testing/WRITE_TEST_PLAN.md) |
| Géolocalisation par un parcours GPX (5.0) : heures, segments, changements d'heure, enregistrement | `tests/test_gpxsync.py`, interface `tests/test_gui_gpx.py`, `tests/test_gui_gpx_ecriture.py` |
| Contrôle de cohérence sur la photothèque de démonstration | `iphotor.py --verifier` |

Les tests travaillent dans un dossier temporaire, sur une photothèque de démonstration générée
(`tests/fixtures.py`) : les données réelles ne sont jamais touchées. Les tests d'interface
nécessitent un affichage. Résultats et performances mesurées :
[docs/rapport-tests.md](docs/rapport-tests.md).

> [!NOTE]
> État au 25 décembre 2026 (4.0.0), sous Debian 13 : `tests/run_tests.sh` réussit en entier
> (294 s) — 120 tests unitaires et 250 contrôles d'interface (`regression_gui` 49/49,
> `test_gui_v2` 67/67, `test_gui_21` 44/44, `test_accueil` 36/36, `test_gui_v4` 42/42,
> fermetures 12/12), index cohérent. `test_gui_v2` échoue parfois sur un contrôle (2 exécutions
> sur 8, contrôle différent à chaque fois : A35). Les suites sans interface réussissent aussi avec les seuls
> paquets Debian (Pillow 11.1, onnxruntime 1.21). Détail et performances jusqu'à 100 000 photos :
> [reports/v4/TESTS_FINAL.md](reports/v4/TESTS_FINAL.md). Les fonctions 2.7 à 2.17 n'ont toujours
> pas de tests dédiés.
>
> Depuis : suite complète du 28/12/2026 sur la 4.1.5 réussie ; suite complète du 30/12/2026 sur la
> 5.0.0 réussie après correction de `test_design` (les 5 suites du mode WRITE et du GPX comprises).
> Le 01/01/2027, seules les suites touchées par la recherche de villes ont été relancées
> (`test_lieux` 11/11, `test_gui_write` 56/56, `test_gpxsync`, `test_gui_gpx`, `regression_gui`, suites
> sans interface) : la suite complète est à relancer avant la 5.0.1.

<a id="video"></a>

## 🎬 12. Tutoriel vidéo

Le dossier `video/` prépare un tutoriel complet en français (environ 8 min 30), filmé avec
video-studio sur la photothèque de démonstration :

| Fichier | Rôle |
|---|---|
| `video/scenarios/tutoriel-fr.ts` | scénario : étapes, narration, chapitres |
| `video/capture/parcours.py` | pilote la vraie application et capture chaque écran avec ses zones cibles |
| `video/capture/capturer.py`, `modele.html` | produit `video/rejoueur/` (écrans réels + cibles `data-demo-id`) |
| `video/video.config.ts` | configuration video-studio (thème, prononciations) |
| `video/tutoriel-fr.youtube.txt` | description YouTube |

Pour refaire les écrans après une évolution d'iphotor :

```bash
python3 video/capture/capturer.py
```

> [!NOTE]
> Les écrans actuels montrent le panneau gauche d'avant la 2.6 : ils sont à refaire.

<a id="etat"></a>

## 🗺 13. État du projet

| Sujet | État |
|---|---|
| 🐧 Paquet Debian | ✅ 5.0.0 publié le 30/12 dans la [release v5.0.0](../../releases/tag/v5.0.0) (paquet Debian seul) ; 5.0.1 prévue le 02/01/2027 |
| 🪗 Panneau gauche en accordéon | ✅ essayé par l'auteur sur une photothèque Photos (captures du 23/12) ; reste à vérifier en détail |
| 🖼 Vignettes hors ligne, dernier emplacement connu | ⚠ publié en 2.7.0 pour essai, **pas encore essayé** |
| 🖥 Plein écran, écrans HiDPI, lecture des vidéos | ⚠ 2.8.0 essayée par l'auteur (accueil et boîtes de message trop étroits), corrigé en 2.8.1 puis 2.9.0 (échelle lue dans Xft.dpi, fenêtres ajustées au contenu), **pas encore essayé** |
| 🔢 Aller à une page, ☁ nuages | ⚠ publié en 2.9.0 pour essai, **pas encore essayé** |
| 🏷 Légendes des vignettes, bulle de survol | ⚠ publié en 2.9.1 pour essai, **pas encore essayé** |
| 🗺 Carte OpenStreetMap, liste des bibliothèques | ⚠ publié en 2.9.2 pour essai, **pas encore essayé** |
| 📊 Statistiques refaites, filtrage croisé, export | ⚠ publié en 2.10.0 pour essai, **pas encore essayé** |
| 📍 Photos proches, retour à la carte, période | ⚠ publié en 2.11.0 pour essai, **pas encore essayé** |
| 🏘 Noms de lieux (pays › région › ville), retour après une photo | ⚠ publié en 2.12.0 pour essai, **pas encore essayé** |
| 🧭 Itinéraire sur la carte, période au jour près | ✅ essayé par l'auteur en 2.13.0 (captures d'un voyage) ; retours pris en compte en 2.14.0 |
| 🧹 Itinéraire nettoyé, lecture, survol croisé | ⚠ publié en 2.14.0 pour essai, **pas encore essayé en détail** |
| 🗂 Écran principal allégé, pastilles, raccourcis | ✅ essayé par l'auteur en 2.15.0 ; retours (légende, menus) pris en compte en 2.15.1 |
| 🔖 Légende des pastilles, menus qui se referment | ⚠ publié en 2.15.1, utilisé par l'auteur sans remarque, **pas vérifié point par point** |
| 🕘 Historique de toutes les bibliothèques | ✅ essayé par l'auteur en 2.16.0 |
| 📂 Historique des dossiers | ⚠ publié en 2.17.0 pour essai, installé par l'auteur, **pas encore essayé** |
| 🎨 V3 « Photo Library Studio » (refonte graphique sombre) | ✅ publiée en **3.0.0** (7 étapes, chacune essayée par l'auteur sur un paquet d'essai) ; suivi dans [reports/v3/](reports/v3/) |
| 🛠 V4 étape 1 : stabilisation de la V3 | ✅ validée par l'auteur (paquet d'essai) ; suites d'interface à l'étape 7 |
| 🧠 V4 étape 2 : collections intelligentes, explorateur EXIF | ✅ validée par l'auteur (paquet d'essai) |
| 🧳 V4 étape 3 : carnets de voyages, documents | ✅ validée par l'auteur (paquet d'essai) |
| 📚 V4 étape 4 : catalogues, carte par journées, plage horaire, 1 photo par page | ✅ validée par l'auteur (paquets `v4etape4` à `v4etape4d`) |
| 🖼 V4 étape 5 : recherche visuelle locale | ✅ essayée par l'auteur (83 000 photos) : empreinte intégrée jugée très approximative ; DINOv2 en cours d'indexation |
| 📜 V4 étape 6 : licence MIT, documentation | ✅ commitée avec l'accord de l'auteur |
| ✅ V4 étape 7 : audit final, tous les tests, 4.0.0 | ✅ faite le 25/12 : [RAPPORT_FINAL.md](reports/v4/RAPPORT_FINAL.md) (46 critères d'acceptation sur 47 remplis, 1 en partie) |
| 📄 Documentation (README, CONTEXT, CHANGELOG, guide) | ✅ à jour au 01/01/2027 (5.0.0 et recherche de villes par leurs autres noms) ; captures réelles 4.0.0 dans [reports/v4/captures/](reports/v4/captures/) ; images de `docs/captures/` encore en 2.x |
| 🧪 Suite de tests | ✅ **suite complète réussie le 28/12 sur la 4.1.5** (11 suites unitaires, 7 d'interface, index cohérent) ; ⚠ les nouveautés 4.1.2 à 4.1.5 n'ont pas de suite d'interface ; ✅ depuis le 28/12, les tests d'interface n'ouvrent plus aucun navigateur ni lecteur ; détail : 4.1.5 : `test_video` (38 tests), `test_v4` (21 tests) et essai graphique ciblé du sablier (10/10) ; 4.1.4 : `test_video` (38 tests), `test_v4` (21 tests) et MP4 hors ligne avec vignettes ; 4.1.3 : `test_video` (35 tests) et essai graphique du dialogue Wikipédia ; 4.1.2 : `test_video` (28 tests) et `test_gui_video` (19/19) ; ⚠ tests 2.7 à 2.17 à écrire |
| 🪟 Exécutable Windows | ⚠ fabrication en échec depuis la 2.5.0 ; correctif appliqué à l'étape 1 de la V4. Les CI des 24 et 25/12 se bloquaient sur un test d'interface périmé (`test_gui_v2`, corrigé à l'étape 7) ; la CI fabrique désormais l'exécutable avant les tests d'interface. Depuis le 25/12, la CI Windows réussit entièrement (fabrication, essai de l'exécutable, toutes les suites d'interface). L'archive n'a pas encore été essayée à la main : elle n'est jointe ni à la release 4.0.0 ni à la 4.1.0. La CI du 26/12 (4.1) réussit aussi, comme celles des 4.1.2 à 4.1.5 (27 et 28/12, `main` et étiquettes) ; la fabrication de la vidéo n'y est pas essayée (ffmpeg absent de la machine de GitHub). CI de la 5.0.0 (30/12) réussie ; ⚠ CI du 01/01 (`193807c`) en échec sur un contrôle de `test_gui_v2` (erreur Tk dans `StudioWindow`, code inchangé depuis la 5.0.0 : probablement intermittent, à vérifier avant la 5.0.1) |
| 🎬 Tutoriel vidéo et captures | ⚠ à refaire (panneau gauche modifié) |
| 🎬 4.1 étape 1 : module de fabrication vidéo | ✅ commitée (`c244d21`) |
| 🗺 4.1 étape 2 : « Créer la vidéo… » depuis la carte, choix des photos | ✅ validée par l'auteur (paquets `v41etape2`, `v41etape2b`) |
| 🧳 4.1 étape 3 : vidéo d'un carnet, textes et légendes ; zoom de la visionneuse | ✅ validée par l'auteur (paquet `v41etape3`) |
| 📦 4.1 étape 4 : paquet Debian (`Suggests`), ffmpeg sous Windows, documentation | ✅ validée par l'auteur (paquet `v41etape4`) |
| 🧪 4.1 étape 5 : tests, mesures, vidéo d'exemple, 4.1.0 | ✅ faite le 26/12 : [RAPPORT_FINAL.md](reports/v4.1/RAPPORT_FINAL.md) (8 critères sur 9 remplis, 1 en partie) ; ffmpeg limité à 8 fils ; **publiée le 26/12** |
| 🧭 4.1.1 : parcours GPX / KML / KMZ, journées sous les lieux, mini-carte EXIF, vidéo affinée | ✅ essayée par l'auteur (paquets `v411essai1`, `v411essai2`), toutes les suites réussies ; **publiée le 26/12** (paquet Debian seul) |
| 🗺️ 4.1.2 : préparation des tuiles de la vidéo | ✅ bouton ajouté, tests vidéo et interface réussis ; **publiée le 27/12** (paquet Debian seul) |
| 📖 4.1.3 : contexte Wikipédia, zoom des cartes et préchargement allégé | ✅ recherche confirmée, relecture et cache local ; tests vidéo et essai graphique ciblé ; **publiée le 27/12** (paquet Debian seul) ; ⚠ licence du texte non nommée sur la diapo |
| 📍 4.1.4 : vignette de parcours sur les photos | ✅ repère GPS, photos sans GPS, diaporama et MP4 hors ligne vérifiés ; **publiée le 28/12** (paquet Debian seul) |
| ⏳ 4.1.5 : sablier pendant la création de la vidéo | ✅ réglages, tâche, annulation, erreur et carte réouverte vérifiés par essai graphique ciblé ; **publiée le 28/12** (paquet Debian seul) |
| 🧪 Série 4.1 : suite complète | ✅ tous les tests réussis le 28/12 sur la 4.1.5 (aucune nouvelle version) |
| 📍 V5 étapes 1 à 5 : mode WRITE, coordonnées GPS d'une photo et d'une sélection, sauvegardes, historique, reprise | ✅ chaque étape livrée en paquet d'essai, puis commitée à la demande de l'auteur ; écriture essayée par l'auteur sur ses JPEG Nikon |
| 🥾 V5 : géolocalisation par un parcours GPX | ✅ trois étapes (calcul, aperçu, enregistrement) ; ⚠ pas encore essayée par l'auteur sur son propre parcours |
| 🧪 V5 étape 6 : tests, documents, rapport final | ✅ faite le 30/12 : [rapport final](docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md) ; suite complète réussie après correction de `test_design` |
| 🔎 Recherche de villes par leurs autres noms (« Venise ») | ✅ faite, essayée par l'auteur (paquet `5.0.0+villes1`), commitée et poussée le 01/01/2027 (`193807c`) ; `test_lieux` 11/11, `test_gui_write` 56/56 ; ⏳ à publier en 5.0.1 le 02/01 ; ⚠ suite complète pas relancée depuis la 5.0.0 |

### 🔜 Prochaines étapes, en bref

1. 🔎 **Publier la 5.0.1 le 02/01/2027** (recherche de villes par leurs autres noms) : vérifier
   d'abord la CI Windows (échec du 01/01 sur `test_gui_v2`) et relancer la suite complète, puis
   numéro de version, CHANGELOG daté, `.deb`, étiquette `v5.0.1` et release, chaque étape sur
   l'accord de l'auteur.
2. 🥾 Essayer la géolocalisation par un parcours GPX sur un vrai parcours et de vraies photos de
   l'auteur (sur la copie d'un petit dossier d'abord).
3. 🧪 Écrire les suites d'interface des 4.1.1 à 4.1.5 ; réécrire `test_stats` ; faire échouer
   `run_tests.sh` quand une suite échoue (A37).
4. 📖 Nommer la licence du texte Wikipédia (CC BY-SA 4.0) sur la diapo, après décision de l'auteur.
5. 🗺️ Confronter le préchargement des tuiles et le zoom 17 à la politique d'usage des tuiles
   d'OpenStreetMap.
6. 🪟 Windows : ffmpeg dans la CI, essai à la main de la vidéo et de l'archive ; le mode WRITE reste
   Linux seulement.
7. 📍 Mode WRITE : autres formats (TIFF, HEIC, DNG, RAW) seulement après validation sur de vrais
   fichiers ; test automatique du choix du dossier de sauvegarde.
8. 🖥 HiDPI à l'échelle 2, mémoire d'ffmpeg, mesures sur de vraies photos.

La liste complète et détaillée des prochaines étapes est dans
[CONTEXT.md › Reste à faire](CONTEXT.md#reste-a-faire).

<a id="licence"></a>

## 📜 14. Licence

iphotor est un **logiciel libre**. Son code source (`iphotor.py`, `iphotorlib/`, les tests, les
scripts de `packaging/` et la documentation du dépôt) est distribué sous **licence MIT** :

```
Copyright (c) 2026 contact@swinux.ch
```

Le texte complet est dans le fichier [LICENSE](LICENSE). En résumé : chacun peut utiliser, copier,
modifier, fusionner, publier, distribuer, sous-licencier et vendre des copies du logiciel, à
condition de conserver la mention de copyright et le texte de la licence ; le logiciel est fourni
« tel quel », sans garantie.

> [!IMPORTANT]
> La licence MIT ne concerne **que le code d'iphotor**. Les bibliothèques, modèles, données et
> services ci-dessous gardent leurs propres conditions ; ils ne sont pas inclus dans le dépôt (sauf
> mention contraire) et ne sont pas placés sous licence MIT.

| Élément | Usage dans iphotor | Licence ou conditions |
|---|---|---|
| Python, Tkinter | langage, interface | PSF, licence Tcl/Tk (type BSD) |
| Pillow | images, EXIF, vignettes | MIT-CMU (HPND) |
| PyGObject, GdkPixbuf, heif-gdk-pixbuf | HEIC (facultatif) | LGPL |
| pillow-heif, rawpy | HEIC, RAW (facultatifs) | BSD-3 (libheif : LGPL), MIT (LibRaw : LGPL / CDDL) |
| exiftool | EXIF des HEIC (facultatif) | Artistic / GPL (Perl) |
| numpy, onnxruntime | recherche visuelle (facultatifs) | BSD-3, MIT |
| Modèle **DINOv2** ViT-S/14 (Meta AI), conversion ONNX `onnx-community/dinov2-small` | recherche visuelle, téléchargé à la demande, jamais inclus | **Apache 2.0** |
| LibreOffice | export PDF (facultatif, appelé comme programme externe) | MPL 2.0 |
| Police Inter | typographie (recommandée, non incluse) | SIL Open Font License 1.1 |
| Fond de carte **OpenStreetMap** | carte, cartes figées des carnets et catalogues | données © les contributeurs d'OpenStreetMap, **ODbL** ; politique d'usage des tuiles |
| **GeoNames** | noms de lieux hors ligne, téléchargés à la demande | **CC BY 4.0** |
| **Wikipédia** | extraits raccourcis relus pour la première diapo, avec article et URL | texte **[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)** ; mention « extrait raccourci » sur la diapo |
| PyInstaller | fabrication de l'exécutable Windows | GPL 2 avec exception (l'exécutable n'est pas soumis à la GPL) |

- Les **images de démonstration** et de test (`tests/fixtures.py`, `tests/demo_*.py`) sont
  **générées par les scripts** : aucune photographie réelle n'est incluse.
- Les **captures d'écran** du dépôt (`docs/captures/`, `reports/`, `iphotorlib/assets/`) ont été
  faites sur la photothèque de démonstration générée.
- Les documents exportés par iphotor (carnets, catalogues, galeries) contiennent **vos** photos :
  ils vous appartiennent et ne sont pas concernés par la licence d'iphotor. Ceux qui contiennent une
  carte portent la mention « © les contributeurs d'OpenStreetMap ». Une diapo avec un contexte
  Wikipédia porte le titre de l'article, son URL et la mention « extrait raccourci ».

Détail des dépendances, versions et sources :
[reports/v4/DEPENDANCES_ET_LICENCES.md](reports/v4/DEPENDANCES_ET_LICENCES.md).

---

<p align="center">
  iphotor — logiciel libre sous <a href="LICENSE">licence MIT</a> · Copyright (c) 2026 contact@swinux.ch
</p>
