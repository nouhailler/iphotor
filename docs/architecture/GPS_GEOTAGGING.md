# Coordonnées GPS : une photo, une sélection, un parcours GPX

Toutes les écritures passent par `WriteService.write_gps_metadata`
([WRITE_SERVICE](WRITE_SERVICE.md)), une photo après l'autre, chacune avec sa sauvegarde et sa
vérification.

## 1. Champs écrits

| Champ | Écrit |
|---|---|
| `GPSLatitude`, `GPSLatitudeRef` (N/S) | toujours |
| `GPSLongitude`, `GPSLongitudeRef` (E/W) | toujours |
| `GPSAltitude`, `GPSAltitudeRef` (0 au-dessus, 1 au-dessous du niveau de la mer) | sur demande |
| `GPSVersionID` | ajouté par ExifTool **seulement** quand la photo n'avait pas de bloc GPS (accepté par l'auteur, 29/12/2026) |

Aucun autre champ n'est modifié ; la vérification le prouve à chaque écriture. La **date de
modification du fichier est conservée** (décision de l'auteur) ; les caches d'iphotor de la photo
sont donc relus explicitement (`MetadataIndex.refresh_one`), puisque leur signature `taille:mtime`
ne change pas.

Conversion (`gps.py`) : saisie décimale (`45,8992` ou `45.8992`) ou en degrés-minutes-secondes
(`45° 53′ 57″ N`, `O` pour Ouest) ; latitude dans [-90, 90], longitude dans [-180, 180],
altitude de −12 000 à 100 000 m ; valeurs finies seulement. ExifTool écrit les secondes au centième
(≈ 0,3 m).

## 2. Une photo : « Localisation GPS »

Visionneuse (bouton « Localisation GPS » au-dessus de « Toutes les informations EXIF ») ou fenêtre
EXIF, en mode dossier. Trois temps, chacun confirmé à l'écran :
1. **choisir** la position : clic sur la carte (tuiles OpenStreetMap du cache, ou fond désactivé),
   glisser le marqueur, zoom (+, −, molette, double-clic), recherche d'une ville **hors ligne**
   (base GeoNames du cache), saisie, collage « lat, lon », « Reprendre la dernière position » ;
   repères des autres photos du dossier déjà localisées ;
2. **valider** : prévisualisation obligatoire (champs, ancienne et nouvelle valeur) ; toute
   modification après coup annule la validation ;
3. **enregistrer** : confirmation (« Le fichier original sera modifié », « Une copie de sauvegarde
   sera créée dans … »), écriture vérifiée, fenêtre rouverte avec la position relue dans le
   fichier.

Une photo refusée ouvre la même fenêtre, avec « Ce fichier reste en lecture seule » et la raison.

## 3. Une sélection : bouton « GPS » de la barre de sélection

Même saisie et même carte ; **une même position** pour toutes les photos choisies (500 au plus).
Chaque photo est inspectée ; les refus sont motivés ligne par ligne ; les photos déjà localisées
sont laissées telles quelles, sauf si on décoche la case. Un échec ne touche que sa photo. « Arrêter »
s'arrête après la photo en cours.

## 4. Un parcours GPX : *Outils › Géolocaliser avec un parcours GPX…*

Pour un dossier entier, ou la sélection (bouton « GPX »). Calcul dans `iphotorlib/gpxsync.py`, sans
interface et sans aucune écriture.

**Heures.** Un GPX est en temps universel (UTC) ; un décalage écrit dans le fichier est respecté ;
une heure sans indication est lue comme UTC (norme GPX). L'appareil enregistre l'heure locale sans
fuseau (`DateTimeOriginal`, avec `SubSecTimeOriginal`) :
- si l'appareil a noté son décalage (`OffsetTimeOriginal`), il est utilisé (case cochée par
  défaut) ;
- sinon le fuseau choisi, « Europe/Paris » par défaut, heure d'été comprise ;
- le **décalage de l'appareil** (`+1:00:00` s'il retardait d'une heure) corrige une horloge en
  avance ou en retard ;
- l'heure en double de la nuit du passage à l'heure d'hiver, et l'heure qui n'existe pas la nuit du
  passage à l'heure d'été, ne sont pas tranchées : la photo est « heure ambiguë », non localisée.

**Positions.**
- *Interpolée* : entre deux points d'un même segment séparés de 5 minutes au plus (réglable),
  proportionnellement à l'heure (antiméridien compris) ;
- *point le plus proche* : avant le départ, après l'arrivée, autour d'une pause ou d'un trou, à
  2 minutes au plus (réglable) ;
- *hors parcours* au-delà ; jamais d'interpolation d'un segment à l'autre.
- Si un décalage d'une ou deux heures place nettement plus de photos sur le parcours, iphotor le
  propose (« Appliquer ce décalage ») : appareil resté à l'heure d'hiver, ou réglé sur un autre pays.

**Fichiers GPX.** GPX 1.0 et 1.1, traces (`trk/trkseg/trkpt`) et itinéraires (`rte/rtept`) ;
200 Mo et 5 millions de points au plus ; toute déclaration `DOCTYPE` ou `ENTITY` est refusée
(fichiers piégés). Le GPX n'est jamais modifié.

**Trois temps.** ① réglages (recalcul immédiat) ; ② « Valider ces positions » : chaque fichier
inspecté par le service, sans rien écrire ; tout changement de réglage annule la validation ;
③ « Enregistrer dans les originaux… » après confirmation, une photo après l'autre, 500 au plus,
« Arrêter » possible. Par défaut, les photos déjà localisées sont laissées et l'altitude du parcours
n'est pas écrite. L'origine est notée au journal et au manifeste (parcours, méthode, écart, fuseau,
décalage) et affichée dans l'historique : « Coordonnées GPS (parcours GPX) ».

**Essai sans interface, en lecture seule** :
`iphotor --gpx PARCOURS.gpx DOSSIER [--decalage +1:00:00] [--fuseau Europe/Paris]` affiche les
propositions et le bilan ; aucun fichier n'est créé (ni cache, ni réglages).

## 5. Limites

- Apple Photos ne voit pas ces modifications : les bibliothèques ne sont jamais modifiées, et un
  JPEG exporté puis modifié reste un fichier indépendant.
- Recherche de villes : depuis la base version 2 (après la 5.0.0), aussi par les autres noms de GeoNames
  (« Genève » trouve *Geneva (Genève)*) ; la ville reste affichée sous son nom GeoNames.
- Pas de recherche d'adresse en ligne (décision de l'auteur, après lecture de la politique d'usage
  de Nominatim).
