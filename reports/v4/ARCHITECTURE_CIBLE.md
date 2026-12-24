# Architecture cible — V4

Principe : **étendre, ne pas réécrire**. Le moteur Python / Tkinter, les modules `iphotorlib/`, les
index SQLite, les caches, les préférences et le design system Photo Library Studio restent en place.
Les nouveautés s'ajoutent en modules séparés ; `iphotor.py` ne reçoit que le raccordement
(menus, lanceurs, appels).

## 1. Découpage proposé

```
iphotor.py                       interface existante (inchangée sauf raccordements)
iphotorlib/                      logique SANS Tkinter, testable sans affichage
  search.py           (étendu)   groupes de conditions, champs lieu / format / origine
  collections.py      (étendu)   duplication ; migration v2 rétrocompatible
  metadata.py         (étendu)   schéma v3 : flash, programme d'exposition, fabricant d'objectif
  lieux.py            (étendu)   lieu nommé par photo (cache photo_place)
  exifexplorer.py     (nouveau)  analyses B : séries temporelles, première / dernière utilisation,
                                 comparaisons, couverture des champs (renseigné / absent / non analysé)
  voyage.py           (nouveau)  modèle de voyage, journées, arrêts, distances (extrait de GeoWindow)
  projets.py          (nouveau)  base voyages + catalogues (données personnelles, versionnée)
  documents/          (nouveau)  modèle de document commun + écrivains
    modele.py                    Document → Sections → Blocs (titre, texte, photo, grille, carte, tableau EXIF)
    html.py                      HTML autonome (dossier + images copiées, aucune ressource distante)
    odt.py                       ODT (OpenDocument, zip + XML, bibliothèque standard)
    docx.py                      DOCX (Office Open XML, zip + XML, bibliothèque standard)
    pdf.py                       PDF (voir DEPENDANCES_ET_LICENCES.md, décision à prendre)
    modeles_graphiques.py        6 modèles de catalogue + modèle de carnet, couleurs du design system
  cartefixe.py        (nouveau)  image de carte composée depuis les tuiles en cache (pour les documents)
  visuel/             (nouveau, facultatif)
    index.py                     index visuel incrémental, reprenable (même mécanique que metadata.py)
    descripteurs.py              niveau 1 sans modèle (pHash + histogrammes) ; niveau 2 modèle ONNX
    recherche.py                 similarité cosinus (numpy), classement, score lisible
iphotorlib/ui/        (nouveau)  fenêtres Tk des nouveaux espaces
  socle.py                       accès au thème, aux icônes, à px(), aux boîtes thémées, fournis
                                 par iphotor.py au démarrage (injection, pas d'import circulaire)
  fenetre.py                     gabarit commun des fenêtres secondaires (en-tête, actions, panneaux)
  collections_ui.py, exif_ui.py, voyage_ui.py, catalogue_ui.py, visuel_ui.py
```

### Pourquoi `iphotorlib/ui/` et une injection

`iphotor.py` est installé comme programme (`/usr/bin/iphotor`) : les nouveaux modules ne peuvent pas
l'importer. Les fondations graphiques (`Theme`, `Icons`, `COLORS`, `px`, `messagebox` thémée,
`Tooltip`) restent dans `iphotor.py` (aucun déplacement massif) et sont **passées** une fois à
`iphotorlib.ui.socle.lier(...)`. Une modularisation plus poussée (déplacer `Theme` et `Icons` dans
`iphotorlib/ui/`) pourra suivre, fenêtre par fenêtre, si elle se justifie.

Conséquences sur la distribution :
- `packaging/build-deb.sh` copie aujourd'hui `iphotorlib/*.py` à plat : à étendre aux
  sous-dossiers ;
- `build_windows.py` utilise déjà `--collect-submodules iphotorlib` (sous-paquets inclus).

## 2. Données

| Base | Emplacement | Nature | Contenu nouveau |
|---|---|---|---|
| `metadata.sqlite3` | cache | reconstructible | schéma **v3** : `flash`, `exposure_program`, `lens_make` ; table `photo_place(key, city, region, country, cc)` |
| `collections.sqlite3` | données | **personnelle** | critères à groupes (JSON) ; anciens critères lus tels quels ; sauvegarde avant migration (mécanisme existant) |
| `projets.sqlite3` | données | **personnelle** | `voyages`, `voyage_jours`, `voyage_photos` (références + ordre + légende propre), `catalogues`, `catalogue_photos`, réglages de modèle (JSON) |
| `visuel.sqlite3` | cache | reconstructible | `vecteur(key, sig, modele, dim, data BLOB)`, `info` |

Règles :
- une photo est toujours désignée par une **référence** (portée + clé + chemin connu), comme dans
  `collections.py` : jamais de copie, jamais d'écriture dans la source ;
- légendes, titres, textes du carnet ou du catalogue : dans `projets.sqlite3`, jamais dans les
  originaux ni dans les bases Apple ;
- documents exportés : dans un dossier **choisi par l'utilisateur**, contrôlé par
  `export.check_destination` (refus d'une destination dans une source) ; images copiées dans ce
  dossier : le document ne dépend plus du cache d'iphotor ;
- sauvegarde des données personnelles : extension de la sauvegarde avant migration à
  `projets.sqlite3`, plus une commande « Sauvegarder mes données iphotor… » (copie des bases
  personnelles vers un dossier choisi).

## 3. Traitements longs

Mécanique existante réutilisée : `MainWindow._run_background` / `TaskDialog` (fil de travail,
résultats remontés par `after`), `threading.Event` pour l'annulation, lots validés dans SQLite pour la
reprise. S'applique à : remplissage de `photo_place`, relecture EXIF v3, comptage des collections,
génération des documents, index visuel.

## 4. Recherche visuelle (facultative)

- **Niveau 1, sans dépendance** : pHash (existant) + histogramme de couleurs + petite empreinte de
  luminance ; retrouve les images identiques, recadrées, recompressées, très proches.
- **Niveau 2, facultatif** : modèle DINOv2 *small* exporté en ONNX (≈ 88 Mo, ou ≈ 24 Mo en int8),
  exécuté par `onnxruntime` sur CPU, vecteurs de 384 nombres ; recherche par produit scalaire
  `numpy` sur tous les vecteurs (100 000 photos × 384 × 2 octets ≈ 77 Mo en float16 : pas besoin de
  FAISS). Modèle téléchargé **seulement à la demande**, empreinte SHA-256 vérifiée, stocké dans le
  cache. Rien n'est chargé au démarrage si la fonction est désactivée.
- Aucune image n'est envoyée : le seul accès réseau est le téléchargement du modèle, une fois.

## 5. Navigation

Proposition confrontée au panneau réel de la 3.0.0 :

| Groupe | 3.0.0 | V4 |
|---|---|---|
| EXPLORER | Toutes les photos, Chronologie, Favoris… | inchangé |
| ORGANISATION | favoris, tags, notes, albums | + *Collections intelligentes* (remplace l'entrée *Albums intelligents*, mêmes collections) |
| EMPLACEMENTS | dossiers, lieux | inchangé (+ historiques déjà présents) |
| ANALYSE | Statistiques, Doublons, Comparaison | + *Explorateur EXIF*, *Recherche visuelle* (lanceurs) |
| CARTOGRAPHIE | Carte, Itinéraire de la vue | + *Carnets de voyages* (liste des voyages dépliable) |
| PUBLICATION | — | **nouveau** : *Catalogues*, *Exports* (export CSV / JSON / galerie existants) |

Les modules ouvrent leur propre fenêtre (comme Statistiques ou la carte) : le panneau ne reçoit que
des lanceurs et, pour les voyages et collections, la liste dépliable.
