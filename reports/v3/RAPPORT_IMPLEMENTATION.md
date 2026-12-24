# Rapport d'implémentation — iphotor V3 « Photo Library Studio »

Un chapitre par étape. Rien n'est commité sans l'accord de l'auteur.

## Étape 1 — Audit (24/12/2026)

Rapports : `ETAT_INITIAL.md`, `AUDIT_FONCTIONNEL.md`, `AUDIT_DESIGN.md`, `DESIGN_SYSTEM.md`,
`CAHIER_DES_CHARGES_V3.md`. Aucun fichier du programme modifié.

## Étape 2 — Design system (24/12/2026)

Décisions de l'auteur appliquées : thème sombre par défaut au premier lancement, captures et tests de
référence avant toute modification, un commit par étape sur accord.

### 1. Références « avant »

- 42 captures réelles de la 2.17.0 (`captures/avant/`) : 7 écrans × 2 thèmes × 3 tailles annoncées,
  par le nouvel outil `reports/v3/outils/capturer_v3.py`. **Correction (étape 3)** : seules celles en
  1366 × 768 avaient la bonne taille ; les deux autres séries (1536 × 928 en réalité) ont été refaites
  (voir `CAPTURES_AVANT_APRES.md`).
- Suite de tests complète sur la 2.17.0 : `tests/suite-2.17.0-avant.log` (bilan dans
  `RAPPORT_TESTS.md`).

### 2. Fichiers ajoutés

| Fichier | Contenu |
|---|---|
| `iphotorlib/design.py` | **Photo Library Studio Design System** : palettes `STUDIO_DARK` et `STUDIO_LIGHT` (tous les rôles 2.x, plus les rôles V3 `bg2`, `surface`, `surface_hover`, `surface_pressed`, `border`, `accent2`, `warning`, `error`, `error_on_surface`, `overlay`, `on_overlay`, `on_error`, `map_*`, `slideshow_*`), `DEFAULT_THEME`, `YEAR_STOPS`, `FONT_FAMILIES`, `TYPE_SCALE`, `TK_NAMED_FONTS`, `SPACE`, `RADIUS`, `ICON`, `CONTROL_H`, `SIDEBAR`, `GRID`, calcul de contraste WCAG (`contrast`, `contrast_failures`), `missing_roles`. Sans Tkinter. |
| `tests/test_design.py` | 8 tests : rôles identiques dans les deux thèmes, couleurs hexadécimales, **règles de contraste** des deux thèmes, couleurs validées par l'auteur inchangées, aucun texte sous 9 pt, **chaque rôle `COLORS[...]` cité par `iphotor.py` existe**, thème par défaut valide. Ajoutés à `tests/run_tests.sh`. |
| `reports/v3/outils/capturer_v3.py` | captures réelles sur écran virtuel (Xwayland), photothèque de démonstration, carte hors ligne |

### 3. Modifications d'`iphotor.py`

| Zone | Changement |
|---|---|
| Import | `from iphotorlib import design as ds` |
| `PALETTES`, `THEMES`, `COLORS`, `FONT_FAMILIES` | lus dans `ds` (les 32 lignes de palettes écrites dans `iphotor.py` sont supprimées) |
| `SPACE_XS…SPACE_XL` | valeurs de `ds.SPACE`, **remises à l'échelle par `px()` dans `setup_fonts`** avant la construction de l'interface : les marges suivent enfin l'écran HiDPI |
| `setup_fonts` | polices nommées de Tk et échelle typographique lues dans `ds` ; plus aucun texte en 8 pt (pastilles et intitulés en 9 pt), titre de vue 15 pt, titres 18 pt ; nouvelles clés `display`, `h2`, `label` |
| `Settings` | thème par défaut `ds.DEFAULT_THEME` (« dark ») : seulement sans réglage enregistré ; un thème déjà choisi est conservé |
| `Theme.apply` | les marges internes (`padding`) des 20 styles concernés passent par `px()` |
| `Tooltip` | bulle sur `surface`, texte `text`, liseré `border` (au lieu du texte inversé) |
| Couleurs écrites en dur | **77 → 11** : il ne reste que le blanc et le noir dessinés dans les icônes et pastilles-images, et le dégradé du logo. Remplacées : visionneuse (2), comparaison (4), carte (31 : groupes, contours, légende, repères, attribution, années via `ds.YEAR_STOPS`), diaporama (7), fenêtre principale (13 : pastilles `overlay`, texte `on_overlay`, compteur des introuvables `on_error`). `pill_image` n'a plus de couleur en valeur par défaut. |
| `GeoWindow.GROUP_FILL`, `SINGLE_FILL` | supprimées, remplacées par `COLORS["map_group"]`, `COLORS["map_single"]` |
| `show_home` | **correction A11** : redessine l'accueil s'il a été marqué « à redessiner » pendant qu'il était caché |
| Compteur des introuvables | texte `on_error` (sombre sur le rouge du thème sombre : blanc = 3,2 de contraste) |

### 4. Autres fichiers

| Fichier | Changement |
|---|---|
| `packaging/build-deb.sh` | `fonts-inter` ajouté aux *Recommends* (police Inter si l'utilisateur l'accepte ; repli inchangé) |
| `tests/run_tests.sh` | lance `test_design.py` |
| `tests/regression_gui.py` | « thème sombre » compare le fond à `PALETTES["dark"]["bg"]` et vérifie qu'il vaut `#151922` (la valeur 2.x `#171A21` y était écrite) |

### 5. Contraste : valeurs ajustées par rapport à la palette validée

| Rôle | Valeur validée | Valeur retenue | Raison |
|---|---|---|---|
| Remplissage des boutons principaux | `#4B9BE8` | `#2F78C8` (survol `#2E6FB8`) | blanc sur `#4B9BE8` = 2,9 ; sur `#2F78C8` = 4,5 |
| Erreur sur une surface | `#E16B70` | `#F08A8F` (`error_on_surface`) | 3,8 → 5,1 ; `#E16B70` reste l'erreur sur fond |
| Contour des champs | `#394657` | `#6A7B93` (`field_border`) | 1,5 → 3,3 (seuil 3 d'un contour de commande) |
| Thème clair, boutons principaux | `#3978D5` | `#3672CF` | défaut ancien : blanc 4,4 → 4,7 |

`#4B9BE8` reste l'accent pour le texte, les contours de sélection et le focus.

### 6. Ce que l'étape 2 ne change pas encore

La disposition de l'écran principal, la grille, l'accueil, la visionneuse et les fenêtres
secondaires gardent leur organisation : ce sont les étapes 3 à 6. Le thème sombre change peu en
apparence (la palette 2.x était proche) ; le changement visible viendra de l'étape 3.

## Étape 3 — Écran principal (24/12/2026)

Toutes les fonctions existantes restent à leur place et sous leur nom : attributs, iid du panneau,
clés de la barre d'outils (`toolbar_buttons`), raccourcis et menus sont inchangés. Seuls changent la
disposition et l'apparence, plus quelques commandes ajoutées.

### 1. Barre supérieure

| Élément | Changement |
|---|---|
| **Indicateur de source** (nouveau) | à droite d'*Ouvrir ▾* : pastille verte (`accent2`) « *nom* · branchée » ou orange (`warning`) « · débranchée » ; « Collections · locales » ; info-bulle avec le chemin ; clic : détail de la lecture seule (`explain_read_only`). Mis à jour au changement de mode ou de source et par la veille du disque (`_watch_disk`). |
| Recherche | la portée n'est plus une liste à côté du champ mais un petit menu **dans** le champ (« Partout ▾ » / « Album ▾ ») ; même variable `scope_var`, mêmes valeurs, même recherche |
| **⚙ Réglages** (nouveau) | menu : thème, panneau réduit, barre d'outils, légende des pastilles, en-têtes de mois, défilement continu, surveillance du dossier, vignettes hors ligne, informations sur le cache, raccourcis, diagnostic (mêmes variables que le menu *Affichage* : les deux restent synchrones). La fenêtre *Réglages* complète est prévue à l'étape 6. |

### 2. Panneau latéral

| Élément | Changement |
|---|---|
| **Groupes** | intitulés EXPLORER, ORGANISATION, EMPLACEMENTS, COLLECTIONS, ANALYSE, CARTOGRAPHIE, insérés **au même niveau** que les rubriques (`grp:…`), sans enfants : la hiérarchie, les iid et l'accordéon sont inchangés. `_regroup_sidebar` range les rubriques de premier niveau sous leur groupe après chaque changement du panneau (chargement, recherche, favoris et tags, albums intelligents, recherches enregistrées, résultats de recherche avancée). Collections : HISTORIQUES et COLLECTIONS. |
| **Lanceurs** | lignes `run:…` qui appellent les fonctions existantes : *Albums virtuels et panier*, *Statistiques*, *Doublons*, *Comparaison*, *Carte*, *Itinéraire de la vue*. Ni les intitulés ni les lanceurs ne prennent la sélection : un clic sur un lanceur lance la fonction, et au clavier (↑ ↓) la sélection saute à la rubrique voisine. |
| Rubrique active | fond `accent_soft` et **barre d'accent** à gauche (élément ttk `Iph.Sidebar.mark`, style `Sidebar.Treeview.Row`) ; rubriques en graisse normale (les intitulés de groupe portent la hiérarchie) |
| **Repli** (nouveau) | bouton en haut du panneau, menu *Affichage › Panneau latéral réduit*, menu ⚙, touche **F9** : le panneau devient une colonne d'icônes (toutes les photos, chronologie, favoris, albums, dossiers, statistiques, doublons, carte, collections). Choix enregistré (`sidebar_collapsed`). |

### 3. Barre d'outils

- Quatre groupes : **Consultation** (Recherche avancée, Chronologie, Carte, Diaporama),
  **Organisation** (Album virtuel, Panier, Infos Apple), **Analyse** (Statistiques, Audit ▾),
  **Partage** (Exporter) ; *À propos* à droite.
- **Contextuelle** : les commandes sans objet dans le mode courant sont masquées (et restent inactives,
  comme avant) : *Infos Apple* hors bibliothèque, *Chronologie* et *Carte* en mode Collections.
- Nouveau bouton **Plus (⋯)** : nuages de mots, vue et itinéraire sur la carte, derniers doublons,
  analyse des métadonnées, import Apple, historiques, raccourcis.
- Les trois dispositions selon la largeur (icône + libellé, libellé court, icône seule) sont conservées.

### 4. Grille

- **En-têtes de période** : quand les photos affichées se suivent dans l'ordre chronologique (croissant
  ou décroissant), la grille est coupée en groupes « Février 2009 » ; chaque groupe commence une
  rangée. Si les mois sont trop épars (moins de 3 photos par groupe en moyenne), groupes par année.
  Rien ne change pour un ordre non chronologique (ordre d'un album, tri par nom), pour la chronologie
  et pour des photos sans date. Réglage `grid_sections` (*Affichage › En-têtes de mois dans la grille*).
  Géométrie : `_tile_origin`, `_index_at`, `_index_near_y`, `_content_height` tiennent compte des
  en-têtes ; défilement continu (groupes prolongés au chargement), pagination, zones cliquables des
  pastilles, bulle, Ctrl+clic, Maj+clic et position de défilement en dépendent sans autre changement.
- Vignettes **sans cadre** au repos ; contour au survol ; contour d'accent et coche à la sélection
  (inchangés).

### 5. Barre d'état

De gauche à droite : message, **disponibilité de la source** (pastille ; clic : détail), **nombre de
photos de la vue** (et page en pagination ; « Indexation en cours… » pendant l'indexation), **panier**
(clic : ouvre le panier), **sélection** (en clair), taille des vignettes, *Lecture seule*.

### 6. HiDPI (anomalie A7, en partie)

Les icônes (`Icons`) sont maintenant dessinées à `px(taille)` : sur un écran HiDPI, icônes de la barre
d'outils, du panneau, des menus et des boutons suivent l'échelle ; flèches du panneau aussi. Les quatre
appels qui passaient déjà `px()` ont été corrigés pour éviter un double agrandissement. Restent à
l'échelle 1 : pastilles dessinées sur les vignettes, tuiles de la carte (étape 6).

### 7. Autres

- Nouvelles icônes : `gear`, `more`, `sidebar`, `route`.
- `toolbar_basket` et le panier de la barre d'état passent par la nouvelle `open_basket`.
- Aide *Raccourcis clavier* : F9 ajoutée.
- Outil de captures : vérifie la taille réelle de l'écran virtuel (voir `CAPTURES_AVANT_APRES.md`) ;
  écrans 08 (Collections), 09 (sélection), 10 (panneau réduit) ajoutés.

## Étape 4 — Accueil en tableau de bord (24/12/2026)

À la demande de l'auteur, **aucun test n'a été exécuté pendant cette étape** (il essaie lui-même le
paquet ; tous les tests sont reportés à la fin de l'étape 7). Seule la syntaxe a été vérifiée
(`py_compile`, et une recherche statique des noms inconnus dans le code ajouté).

### 1. Tableau de bord en tête de l'accueil

`HomePage._draw_dashboard`, dessiné avant la présentation existante :

- **En-tête** : source ouverte (pastille verte « branchée » ou orange « débranchée », nom), titre
  « Votre photothèque, autrement. », sous-titre « Explorez, organisez et redécouvrez vos
  photographies. », boutons *Explorer mes photos*, *Ouvrir une bibliothèque*, *Explorer un dossier*.
  Messages selon l'état : indexation en cours, source débranchée, aucune source.
- **Photo du jour** : une vraie photo de la source, choisie parmi les favoris (sinon parmi les
  photos les plus récentes), différente chaque jour. Elle est lue **uniquement dans le cache des
  vignettes d'iphotor** (400 px de préférence) : aucun original n'est ouvert, aucune vignette n'est
  fabriquée. Un clic l'ouvre dans une visionneuse détachée (comme celle de la carte : la grille ne
  bouge pas). Sans source : visuel d'accueil (logo).
- **Chiffres** : Photos, Albums, Événements, Favoris (mode dossier : Photos, Dossiers, Favoris,
  Tags), lus dans les **compteurs déjà affichés par le panneau latéral** (`_sidebar_count`) : aucun
  calcul supplémentaire. Chaque carte mène à la rubrique correspondante.
- **Accès rapides** (`accueil.QUICK`) : Toutes les photos, Chronologie, Recherche avancée,
  Statistiques, Carte, Doublons, Albums, Historiques. Chacun appelle une fonction existante
  (`home_action` ; nouvelles clés `all`, `albums`, `history`). *Albums* est masqué en mode dossier,
  *Chronologie* et *Albums* en mode Collections.
- **Photos récentes** : une rangée de vignettes du cache (les photos datées les plus récentes :
  une requête `LIMIT 60` sur l'index, ou `heapq.nlargest` sur la liste du dossier), avec leur date ;
  un clic ouvre la visionneuse sur cette suite ; lien *Toutes les photos ›*.
- **Sources récentes** : 4 bibliothèques (`Settings.recent`, état par `library_state` : index local
  existant, jamais ouverte, inaccessible, illisible) et 4 dossiers (`recent_folders`) ; la source
  ouverte porte « Ouverte ». Un clic ouvre la source (`switch_library`, `open_folder_path`).
- Les cartes sont cliquables sur toute leur surface, avec un fond et un contour d'accent au survol.

Les textes de présentation (avantages, fonctionnalités, compatibilité, formats, confidentialité,
plateformes) restent en dessous, sous l'intitulé *Découvrir iphotor · Présentation* ; la barre de
liens interne y mène toujours.

### 2. Données (`MainWindow.home_data`)

Relues à chaque affichage de l'accueil, à la fin du remplissage du panneau (indexation terminée,
changement de source) et quand les favoris changent (`_home_refresh` → `HomePage.invalidate`) ;
un simple redimensionnement réutilise les données déjà lues. Une erreur pendant la lecture ne casse
pas la page : le tableau de bord se réduit (trace dans le terminal).

**Lecture seule** : le tableau de bord lit l'index et le cache d'iphotor, les réglages et l'état de
présence des sources (`os.path.isdir`, `library_state`) ; il n'écrit nulle part.

### 3. Autres modifications

- `_rail_go` : *Événements* et *Tags* s'ouvrent comme *Albums* (branche dépliée) ; en mode dossier,
  c'est l'arborescence du dossier qui est utilisée (auparavant toujours celle de la bibliothèque).
- `tests/test_accueil.py` : 5 vérifications ajoutées (tableau de bord en tête, source affichée,
  chiffres = compteurs du panneau, photos lues dans le cache uniquement, sources issues des
  réglages) ; les nouvelles clés d'action entrent dans la vérification existante « chaque action est
  reliée à une méthode réelle ». **Non exécuté** (étape 7).

### 4. Anomalie A19 (erreur à la fermeture)

Examinée par lecture du code (sans exécution, à la demande de l'auteur). L'étape 3 n'ajoute aucun
fil de travail ni aucun appel Tk depuis un fil ; elle ajoute en revanche des images et des variables
Tk. Cause la plus probable : le ramasse-miettes de Python libère des objets Tk pris dans des cycles
de références depuis un fil de travail (vignettes, indexation) une fois la boucle principale
terminée ; leur destructeur appelle alors Tcl hors du fil principal. Correctif : `gc.collect()` dans
`MainWindow.quit` après `root.destroy()`, puis `gc.collect()` et `gc.disable()` après
`root.mainloop()` dans `main`. **À confirmer à l'étape 7** (l'erreur était intermittente).

### 5. Reporté

- A22 (mesure du temps de dessin de la grille) : avec tous les tests, à l'étape 7.
- Captures de l'étape 4 : non faites (tests et captures à l'étape 7).

## Étape 5 — Visionneuse (24/12/2026)

Comme à l'étape 4, **aucun test exécuté** (demande de l'auteur) ; vérifié : compilation, absence de
nom inconnu et d'attribut lu sans être défini dans `PhotoViewer`, contraste des couleurs de la
visionneuse (calcul WCAG : texte 15,9 et 14,5 ; texte secondaire 8,1 et 7,3 ; accent 6,0 et 5,4 ; sur
la barre et sur le panneau).

### 1. Fenêtre sombre dans les deux thèmes

- Nouvelle palette fixe `ds.VIEWER` (`iphotorlib/design.py`), tirée du thème sombre : barres
  `#151922`, panneau `#1B222D`, fond de la photo `viewer_bg`.
- Styles dédiés (`Theme`) : `Viewer.TFrame`, `VPanel.TFrame`, `Viewer*.TLabel`, `VPanel*.TLabel`,
  boutons `ViewerIcon.TButton`, `VPanelIcon.TButton`, `VPanel.TButton` (éléments arrondis dessinés sur
  les fonds sombres, état « sélectionné » pour le bouton du panneau). Les icônes de la visionneuse
  sont dessinées en couleurs fixes : elles restent lisibles en thème clair.
- Les informations sous la photo (titre, détails, commentaire, emplacement, albums, note, dernier
  emplacement connu) sont conservées, sur fond sombre.

### 2. Barre supérieure discrète

- Posée sur la photo (`place`) : ‹ ›, position *Photo n sur N*, nom du fichier, actions en icônes avec
  info-bulles (raccourcis rappelés), ✕.
- Elle **s'efface après 2 s sans mouvement de souris** et revient au moindre mouvement ; elle reste
  tant que la souris est dessus. La photo ne bouge pas quand elle apparaît ou disparaît.
- Groupes : Favori, Tags, Note, Carte · **Rotation**, **Diaporama** (nouveaux) · Copier, Chemin,
  Copier vers…, Ouvrir · Informations.
- Le pourcentage de zoom passe en bas à droite (la barre couvre le haut de la photo).
- Flèches ‹ › sur les bords de la photo : inchangées.

### 3. Panneau d'informations escamotable

- À droite, ouvert ou fermé par la touche **I** ou le bouton *Informations* ; le choix est mémorisé
  (`Settings.viewer_panel`).
- Champs, seulement s'ils sont réellement lus : nom, date (ou date de prise de vue EXIF), appareil,
  objectif, focale, ouverture, vitesse, ISO, dimensions, format, GPS (fichier, sinon position tenue par
  Photos), **lieu** (ville la plus proche, si la liste GeoNames est déjà installée ; rien n'est
  téléchargé), emplacement sur le disque.
- Lecture par `read_exif` en arrière-plan, une fois par fichier (mémoire de 60 fichiers) ; une
  réponse arrivée après un changement de photo est ignorée.
- Boutons *Toutes les informations EXIF…* (fenêtre complète existante) et *Photos proches sur la
  carte* (si GPS).
- Fichier introuvable : nom, date et dernier emplacement connu, avec un message.

### 4. Diaporama et rotation

- *Diaporama* : les photos de la visionneuse (la vue de la grille, ou la suite de la carte ou de
  l'accueil), à partir de la photo affichée ; la visionneuse se ferme.
- *Rotation* : la fonction existante (touche R, affichage seulement, le fichier n'est pas modifié).

### 5. Comportements conservés

Raccourcis (← → Pg↑ Pg↓ Retour arrière, Espace, F11, R, Échap, Début, Fin, Ctrl+C, Ctrl+Maj+C,
Ctrl+S, F, T, N, M, + − 0 1, Entrée pour une vidéo), zoom à la molette, double-clic, déplacement,
menu contextuel, visionneuse détachée de la carte et de l'accueil (`detached`, `on_close`), aperçu
rapide (`quick`), retour de la grille à son état à la fermeture.

**Changement de comportement** : la touche **I** et le bouton *Informations* ouvrent désormais le
panneau au lieu de la fenêtre *Informations EXIF* ; celle-ci reste accessible depuis le panneau, le
menu contextuel et la grille.

## Étape 6 — Modules secondaires (24/12/2026)

**Aucun test exécuté** (demande de l'auteur) ; vérifié : compilation, absence de nom inconnu dans
les classes ajoutées, et existence de chaque attribut de `MainWindow` utilisé par la fenêtre
Réglages.

### 1. Boîtes de message thémées (`ThemedMessagebox`)

- Les 122 appels `messagebox.…` d'iphotor passent par une boîte aux couleurs du thème (pastille
  d'icône info / alerte / erreur, titre en gras, message, boutons *OK*, *Oui*, *Non*, *Annuler*, le
  bouton par défaut en accent). Aucun appel n'a été réécrit : le nom `messagebox` désigne désormais
  cet objet, qui a la **même interface** (`showinfo`, `showwarning`, `showerror`, `askyesno`,
  `askokcancel`, `askyesnocancel`) et les **mêmes valeurs de retour** ; les autres attributs viennent
  de `tkinter.messagebox`.
- Modale comme l'originale (le reste de l'application attend la réponse) ; une fenêtre déjà modale le
  redevient ensuite. Clavier : Entrée (bouton actif), Échap (Non / Annuler / OK), ← →.
- **Compatibilité avec les bancs d'essai** : la fenêtre s'appelle `.iphotor_messageboxN`, enfant de
  la racine, ses boutons `ok`, `yes`, `no`, `cancel` en sont des enfants directs, comme dans une
  `tk_messageBox` : `Harness._close_messageboxes` et `regression_gui.close_messageboxes` les
  reconnaissent et les valident de la même façon. **À vérifier à l'étape 7.**
- Sans fenêtre Tk (ou si le dessin échoue), la boîte d'origine est utilisée.

### 2. Fenêtre Réglages (`SettingsWindow`)

Ouverte par ⚙ › *Réglages…*, *Édition › Réglages…* ou **Ctrl+,** (une seule à la fois). Elle regroupe
les réglages existants, avec les **mêmes variables et commandes que les menus** (qui restent) :

| Section | Réglages |
|---|---|
| Apparence | thème sombre, barre d'outils, panneau latéral réduit, légende des pastilles, accueil au démarrage |
| Grille | en-têtes de mois, défilement continu, taille des vignettes (liée au curseur de la barre d'état) |
| Mode dossier | surveillance du dossier ouvert |
| Visionneuse | panneau d'informations ouvert (appliqué aussi à la visionneuse ouverte) |
| Diaporama | durée par photo (1 à 60 s), boucle, nom et date, ordre chronologique / aléatoire |
| Carte | fond OpenStreetMap, fond atténué (appliqués aussi à la carte ouverte) |
| Cache | vignettes hors ligne, *Informations sur le cache…* |

Pied : *Raccourcis clavier*, *Diagnostic*, *Fermer*. Contenu défilant (écrans de 768 px).

### 3. Anomalies

- **A15** corrigée : barres de défilement **horizontales** thémées (`Horizontal.TScrollbar`,
  `Grid.Horizontal.TScrollbar`) ; la bande de vignettes de la carte n'a plus de barre claire en
  thème sombre.
- **A16** corrigée : en-tête de la carte, les commandes de droite (fond de carte, atténué, liste par)
  sont placées avant le titre ; le sous-titre se retourne à la largeur restante : plus de « Fond d ».
- **A7** : pastilles des vignettes (sélection, favori), zones cliquables correspondantes et boutons
  ‹ › de la visionneuse à l'échelle de l'écran (pastilles rondes de 22 px logiques, à la hauteur des
  pastilles de texte ; la légende au-dessus de la grille mesure leur largeur réelle, ce qui corrige le
  chevauchement signalé par l'auteur sur son écran HiDPI). **Reste** : tuiles de la carte (256 px à toutes les
  échelles ; changer leur taille touche tout le calcul des coordonnées de la carte, reporté).
- **A8** (`TileStore.prune` jamais appelé) : **volontairement laissée**. Les tuiles de plus de
  30 jours sont déjà redemandées quand la connexion est là ; les effacer supprimerait l'affichage
  hors ligne des zones déjà vues, une fonction existante (priorité à la fonction, partie 13 du cahier
  de l'auteur). À trancher par l'auteur (par exemple un nettoyage au-delà d'un an).

### 4. Modules secondaires

Statistiques, doublons, comparaison, recherche avancée, chronologie et historiques utilisent déjà
les styles et les rôles de couleur du design system (étape 2) ; ils profitent des boîtes thémées et
des barres de défilement horizontales. Leur disposition n'a pas été retravaillée à cette étape
(sections de la recherche avancée, filtres repliables de la carte) : noté pour l'auteur.

## Étape 7 — Consolidation (24/12/2026)

- **Correctif après essai de l'auteur (étape 6)** : sur son écran HiDPI, les pastilles rondes de la
  légende (« Sur les vignettes : ») chevauchaient leur texte, la légende réservant 26 px fixes. Les
  pastilles rondes ont désormais un diamètre commun `MainWindow.badge_size()` (22 px logiques, à la
  hauteur des pastilles de texte) et la légende mesure leur largeur réelle (`img.width()`). Inclus
  dans le commit de l'étape 6.
- **Tests** : suite d'interface lancée puis arrêtée à la demande de l'auteur ; tests périmés réparés
  sans retirer de vérification ; tests sans interface tous réussis. Détail : `RAPPORT_TESTS.md`
  § 2 quater.
- **Matrice des fonctionnalités** : `MATRICE_FONCTIONNALITES.md`.
- **Non faits** : captures « après » (l'outil reste prêt), mesure A22, confirmation d'A19.
- **Lecture seule** : la V3 n'ajoute ni écriture dans les sources, ni suppression, ni accès réseau
  (relecture des étapes 3 à 6 ; contrôle « LECTURE SEULE » de `regression_gui` réussi sur le code
  de l'étape 6).
