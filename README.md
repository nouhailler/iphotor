<p align="center">
  <img src="packaging/iphotor.svg" alt="Logo d'iphotor" width="96" height="96">
</p>

<h1 align="center">iphotor</h1>

<p align="center">
  <strong>Explorateur en lecture seule de bibliothèques iPhoto et Photos, et de dossiers d'images</strong>
</p>

<p align="center">
  <a href="../../releases"><img alt="Version 2.17.0" src="https://img.shields.io/badge/version-2.17.0-3978D5"></a>
  <img alt="Debian 13" src="https://img.shields.io/badge/Debian-13-A81D33?logo=debian&logoColor=white">
  <img alt="Windows : archive indisponible" src="https://img.shields.io/badge/Windows-archive%20indisponible-lightgrey?logo=windows&logoColor=white">
  <img alt="Python 3.10 ou plus" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Interface Tkinter" src="https://img.shields.io/badge/interface-Tkinter%20%2F%20ttk-555555">
  <img alt="Lecture seule" src="https://img.shields.io/badge/biblioth%C3%A8que-lecture%20seule-2E7D32">
  <img alt="Hors ligne" src="https://img.shields.io/badge/r%C3%A9seau-aucun-2E7D32">
</p>

<p align="center">
  <img src="docs/captures/v2/00_barre_outils.png" alt="Fenêtre principale d'iphotor" width="820">
</p>

iphotor est une application de bureau Python/Tkinter. Elle permet de parcourir sous Debian 13, **en
lecture seule**, une ancienne bibliothèque iPhoto (iPhoto 9.x) ou une bibliothèque de l'app Photos
(1 à 10), ainsi que **n'importe quel dossier d'images** de l'ordinateur ou d'un disque externe.

- 🔒 **Rien n'est jamais modifié** dans la bibliothèque ni dans le dossier consulté.
- 📴 **Tout reste sur l'ordinateur** : aucun compte, aucun serveur. Internet ne sert qu'au fond de
  la carte (tuiles OpenStreetMap mises en cache), désactivable.
- 🗂️ **Le classement d'origine est conservé** : albums, dossiers, événements, légendes,
  commentaires et notes.
- 📋 **Partage** : les photos peuvent être copiées dans le presse-papiers ou vers un dossier.
- ⭐ **Organisation** : favoris, tags et notes personnelles, sans toucher aux photos.
- 🔎 **Analyse** : recherche avancée, chronologie, doublons, statistiques, carte et EXIF.
- 🌓 **Thèmes** : clair (par défaut) et sombre.

> [!NOTE]
> Version actuelle : **2.17.0**. Les nouveautés en détail sont dans le
> [guide des fonctionnalités](docs/guide-fonctionnalites.md), l'historique dans
> [CHANGELOG.md](CHANGELOG.md). Le contexte, les contraintes, la structure des bibliothèques et
> **ce qu'il reste à faire** sont dans [CONTEXT.md](CONTEXT.md).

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

<a id="nouveautes"></a>

## ✨ Nouveautés

### 🆕 Version 2.9 — aller à une page, nuages de mots-clés et de commentaires

- 🔢 **Aller à une page** : un clic sur « Page 28 / 848 » (ou Ctrl+G) ouvre un numéro de page et un
  curseur ; Ctrl+Début et Ctrl+Fin vont à la première et à la dernière page.
- ☁ **Nuages de mots-clés et de commentaires** (*Outils*, Ctrl+K) : les mots des titres et des noms
  d'événements, les tags et les mots-clés Apple, en plus gros quand ils sont plus fréquents ;
  les commentaires, chacun pris comme un tout et compté une seule fois. Un clic affiche les photos.
- 🔍 **Écrans HiDPI** : l'agrandissement du texte est lu dans le réglage du bureau (`Xft.dpi`), et
  chaque fenêtre s'ajuste à son contenu.
- 🏷 **Vignettes lisibles** (2.9.1) : titre, date et nom du fichier sur trois lignes, sans
  chevauchement ; une bulle au survol donne toutes les informations de la photo.
- 📂 **Historique des dossiers** (2.17.0) : toutes les images de tous les dossiers déjà ouverts,
  par date (Ctrl+Maj+H) ; clic : l'image, ou le dossier à brancher.
- 🕘 **Historique** (2.16.0) : toutes les photos de toutes les bibliothèques déjà ouvertes, par
  date (Ctrl+H) ; clic : la photo, ou le nom de la bibliothèque à brancher.
- 🔖 **Légende des pastilles** (2.15.1) au-dessus de la grille ; les menus *Ouvrir ▾* et
  *Audit ▾* se referment de nouveau d'un clic ailleurs.
- 🗂 **Écran principal allégé** (2.15.0) : menus *Ouvrir ▾* et *Audit ▾*, défilement continu,
  pastilles RAW / GPS, commandes au survol (📍 M, favori, sélection), Espace en plein écran,
  fichiers introuvables comptés et retrouvables, lecture seule expliquée.
- 🧹 **Itinéraire nettoyé** (2.14.0) : tracé par arrêts, détail selon le zoom, puces J1…Jn, lecture
  du voyage, survol croisé carte ↔ vignettes, groupes plus discrets, fond atténué.
- 🧭 **Itinéraire sur la carte** (2.13.0) : photos reliées dans l'ordre de prise de vue, une couleur
  et un repère par jour, flèches, distance ; pour un groupe, une période au jour près, un lieu ou un
  album.
- 🏘 **Noms de lieux sur la carte** (2.12.0) : accordéon pays › région › ville au lieu des coordonnées
  (GeoNames, téléchargé une fois puis hors ligne) ; à la fermeture d'une photo, zoom sur son
  emplacement avec sa vignette et les photos autour.
- 📍 **Photos proches sur la carte** (2.11.0) : touche M sur une photo → photos à moins de 1 km et
  à ± 7 jours (réglables, ou toutes les années pour voir un lieu évoluer) ; retour à la carte par le
  titre « Lieu : … » ; filtre de période et couleurs selon l'année.
- 📊 **Statistiques refaites** (2.10.0) : tableau de bord lisible en cartes, filtrage croisé au clic,
  qualité de l'index, santé de la photothèque (doublons, rafales, RAW + JPEG), export de l'instantané.
- 🗺 **Carte refaite** (2.9.2) : fond OpenStreetMap (désactivable), zoom et déplacement, vignettes au
  survol et au clic, photo en grand avec son emplacement sur le disque ; bibliothèques déjà ouvertes
  et jamais ouvertes distinguées dans *Ouvrir une bibliothèque*.

> [!WARNING]
> La 2.17.0 est publiée pour essai : elle n'a pas encore été essayée dans l'application ni
> couverte par les tests. Voir [🗺 13. État du projet](#etat).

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
  GeoNames téléchargés une fois, ≈ 10 Mo, puis recherche hors ligne) ; à la fermeture d'une photo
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
| `libimage-exiftool-perl` | *facultatif* : informations EXIF des fichiers HEIC |
| `python3-pillow-heif` | *facultatif* : HEIC via Pillow (affichage et EXIF) |
| `rawpy` (pip) | *facultatif* : développement des RAW sans aperçu intégré |

> [!TIP]
> *Aide › Diagnostic* (ou `iphotor --diagnostic`) indique les modules facultatifs présents.
> `plistlib`, `sqlite3`, `threading`… font partie de la bibliothèque standard. Aucune nouvelle
> dépendance obligatoire depuis la version 2.

<a id="installation"></a>

## 💾 3. Installation

### 🐧 Debian 13

#### Option A : paquet .deb (recommandé)

Téléchargez `iphotor_2.17.0_all.deb` depuis la [page des releases](../../releases), puis :

```bash
sudo apt install ./iphotor_2.17.0_all.deb
```

`apt` installe automatiquement les dépendances. L'application apparaît dans le menu
(« iphotor ») et se lance aussi avec la commande `iphotor`. Pour la désinstaller :

```bash
sudo apt remove iphotor
```

Pour reconstruire le paquet depuis les sources : `./packaging/build-deb.sh` (résultat dans
`dist/`).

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

Gardez le dossier `iphotorlib/` à côté de `iphotor.py` : il contient la logique des
fonctionnalités de la version 2. Aucune connexion Internet ni serveur n'est nécessaire.

### 🪟 Windows 10 / 11

> [!WARNING]
> **Archive indisponible pour le moment** : la fabrication automatique de l'exécutable échoue
> depuis la 2.5.0, aucune archive Windows n'est jointe aux releases 2.5.0 à 2.17.0. En attendant,
> la version Python fonctionne sous Windows (`python iphotor.py`, avec Pillow installé).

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
**Collections** (albums virtuels), les boutons *Ouvrir une bibliothèque…* et *Ouvrir un
dossier…*, et le champ de recherche. Quand la fenêtre est étroite, ces boutons n'affichent plus
que leur icône (une info-bulle rappelle leur rôle). Le titre de la vue et la pagination se
trouvent au-dessus de la grille.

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
- **Historique de toutes les bibliothèques** (2.16, *Ouvrir ▾ › Historique*, *Fichier*, Ctrl+H,
  ou *Collections › Historique*) : toutes les photos de toutes les bibliothèques déjà ouvertes,
  des plus récentes aux plus anciennes, avec une entrée par année et le nom de la bibliothèque
  sous chaque vignette. Il est lu dans les index locaux d'iphotor, donc disponible disque
  débranché (vignettes déjà en cache). Un clic ouvre la photo si sa bibliothèque est accessible ;
  sinon un message donne le nom et l'emplacement de la bibliothèque à brancher et à ouvrir.
  Clic droit : *Ouvrir sa bibliothèque* ; sur l'entrée *Historique* : *Relire l'historique*.
- **Historique des dossiers** (2.17, *Ouvrir ▾*, *Fichier*, Ctrl+Maj+H, ou *Collections ›
  Historique des dossiers*) : toutes les images de tous les dossiers déjà ouverts, des plus
  récentes aux plus anciennes (date EXIF si les métadonnées ont été lues, sinon date du fichier),
  une entrée par année. Il vient des listes qu'iphotor garde à chaque visite d'un dossier (pour
  signaler les changements) : les dossiers ouverts avant cette version y figurent. Vignettes du
  cache, aussi disque débranché. Un clic ouvre l'image si son disque est branché ; sinon un
  message donne le dossier à ouvrir. Clic droit : *Ouvrir son dossier*.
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

### 📂 Mode « Explorer un dossier »

- **Ouvrir un dossier** : bouton *Ouvrir un dossier…* de la barre du haut, *Fichier › Ouvrir un
  dossier…* ou Ctrl+Maj+O. Le sélecteur de dossiers de Tk s'ouvre ; le dossier choisi est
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
- **Grille** : 100 images par page, avec le nom du fichier, la date de modification et la taille
  sous chaque miniature. Le survol affiche le chemin complet dans la barre d'état.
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
- Le bouton « Ouvrir ↗ » de la visionneuse passe le fichier à `xdg-open`, et le bouton ▶ d'une
  vidéo la passe à VLC (ou au lecteur par défaut). Le fichier est alors ouvert par une autre
  application, en lecture.
- Les copies lisent les fichiers sources et écrivent uniquement dans le dossier de destination
  choisi. Celui-ci ne peut pas se trouver dans une bibliothèque ou dans le dossier consulté.
- Les favoris et les tags ne sont pas écrits dans les photos ni dans la bibliothèque.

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
│   │   └── thumbs/                     vignettes 200 px générées à la demande
│   │       ├── 00/ … ff/               répartition par identifiant de photo
│   │       └── <id>_<horodatage>.jpg
│   └── Autre_bibliotheque-9876543210/
│       └── …
└── dossiers/
    └── thumbs/                         vignettes des dossiers explorés (mode « Explorer un dossier »)
        ├── 00/ … ff/
        └── <empreinte du chemin, de la taille et de la date>.jpg
```

Les vignettes des dossiers explorés sont repérées par le chemin, la taille et la date de
modification du fichier : une image modifiée obtient une nouvelle vignette. Si le dossier exploré
contient lui-même le cache (par exemple tout le dossier personnel), les vignettes ne sont pas
enregistrées, pour ne rien écrire dans le dossier consulté.

| Fichier | Contenu |
|---|---|
| ⚙ `~/.config/iphotor/config.json` | préférences : dernière bibliothèque, liste des récentes, dernier dossier exploré, dossiers récents et favoris, tri, thème, dernier dossier de destination des copies, préparation des vignettes hors ligne (`offline_thumbs`)… (l'option des sous-dossiers n'y est plus enregistrée depuis la 2.6) |
| ❤ `~/.local/share/iphotor/annotations.sqlite3` | favoris, tags et notes (ou `$XDG_DATA_HOME/iphotor/`) : ce ne sont pas des caches, ils ne sont pas effacés quand on vide le cache. Pour les sauvegarder, copiez ce fichier |
| 📚 `~/.local/share/iphotor/collections.sqlite3` | albums virtuels, albums intelligents et recherches enregistrées |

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
- 🧹 Supprimer tout le dossier `~/.cache/photoexplorer_iphoto/` est sans risque : il sera
  recréé. *Fichier › Vider le cache des miniatures* ne concerne que la bibliothèque ouverte.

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
| Contrôle de cohérence sur la photothèque de démonstration | `iphotor.py --verifier` |

Les tests travaillent dans un dossier temporaire, sur une photothèque de démonstration générée
(`tests/fixtures.py`) : les données réelles ne sont jamais touchées. Les tests d'interface
nécessitent un affichage. Résultats et performances mesurées :
[docs/rapport-tests.md](docs/rapport-tests.md).

> [!CAUTION]
> État au 22 décembre 2026 : la suite n'a pas été relancée depuis le panneau en accordéon
> (2.6.0). Trois vérifications d'interface sont en échec ou le seront probablement : débordement
> de l'accueil en 900x560, barre d'outils étroite, albums Photos 5+ désormais rangés dans leur
> dossier. Détail dans [CONTEXT.md](CONTEXT.md), section « Reste à faire ».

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
| 🐧 Paquet Debian 2.17.0 | ✅ publié dans la [release v2.17.0](../../releases) |
| 🪗 Panneau gauche en accordéon | ✅ essayé par l'auteur sur une photothèque Photos (captures du 23/12) ; reste à vérifier en détail |
| 🖼 Vignettes hors ligne, dernier emplacement connu | ⚠ publié en 2.7.0 pour essai, **pas encore essayé** |
| 🖥 Plein écran, écrans HiDPI, lecture des vidéos | ⚠ 2.8.0 essayée par l'auteur (accueil et boîtes de message trop étroits), corrigé en 2.8.1 puis 2.9.0 (échelle lue dans Xft.dpi, fenêtres ajustées au contenu), **pas encore essayé** |
| 🔢 Aller à une page, ☁ nuages | ⚠ publié en 2.9.0 pour essai, **pas encore essayé** |
| 🏷 Légendes des vignettes, bulle de survol | ⚠ publié en 2.9.1 pour essai, **pas encore essayé** |
| 🗺 Carte OpenStreetMap, liste des bibliothèques | ⚠ publié en 2.9.2 pour essai, **pas encore essayé** |
| 📊 Statistiques refaites, filtrage croisé, export | ⚠ publié en 2.10.0 pour essai, **pas encore essayé** |
| 📍 Photos proches, retour à la carte, période | ⚠ publié en 2.11.0 pour essai, **pas encore essayé** |
| 🏘 Noms de lieux (pays › région › ville), retour après une photo | ⚠ publié en 2.12.0 pour essai, **pas encore essayé** |
| 🧭 Itinéraire sur la carte, période au jour près | ⚠ publié en 2.13.0 pour essai, **pas encore essayé** |
| 🧹 Itinéraire nettoyé, lecture, survol croisé | ⚠ publié en 2.14.0 pour essai, **pas encore essayé** |
| 🗂 Écran principal allégé, pastilles, raccourcis | ⚠ publié en 2.15.0 pour essai, **pas encore essayé** |
| 🔖 Légende des pastilles, menus qui se referment | ⚠ publié en 2.15.1 pour essai, **pas encore essayé** |
| 🕘 Historique de toutes les bibliothèques | ✅ essayé par l'auteur en 2.16.0 |
| 📂 Historique des dossiers | ⚠ publié en 2.17.0 pour essai, **pas encore essayé** |
| 🧪 Suite de tests | ⚠ à relancer ; 3 vérifications d'interface à corriger ou adapter |
| 🪟 Exécutable Windows | ❌ fabrication en échec depuis la 2.5.0 (cause probable identifiée) |
| 🎬 Tutoriel vidéo et captures | ⚠ à refaire (panneau gauche modifié) |

La liste complète et détaillée des prochaines étapes est dans
[CONTEXT.md › Reste à faire](CONTEXT.md#reste-a-faire).

---

<p align="center">
  Licence : aucune licence n'est encore précisée par l'auteur.
</p>
