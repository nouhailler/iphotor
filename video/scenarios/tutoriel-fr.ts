// Tutoriel complet d'iphotor (≈ 8 min 30). Les cibles sont définies dans video/capture/parcours.py.

export default ({
  id: 'tutoriel-fr',
  video: {
    title: 'iphotor : le tutoriel complet', language: 'fr', voiceEnabled: true,
    resolution: { width: 1920, height: 1080 }, fps: 30,
    clock: '2026-12-15T10:30:00+01:00',
    intro: {
      title: 'iphotor, le tutoriel', tagline: 'Retrouver, trier et comprendre ses anciennes photos',
      narration: 'Vos anciennes photos dorment dans une photothèque Apple, ou dans des dossiers ? Dans ce tutoriel, vous apprendrez à les parcourir, à les retrouver, à les organiser et à les partager avec iphotor, sans jamais toucher aux originaux.',
    },
    outro: {
      title: 'À vous de jouer',
      bullets: ['Vos originaux ne sont jamais modifiés', 'Chronologie et recherche pour tout retrouver', 'Tags et albums virtuels, sans copie', 'Statistiques, carte et doublons en local', 'Disponible pour Debian et Windows'],
      narration: 'Retenez l’essentiel. Iphotor lit vos photothèques sans les modifier. La chronologie et la recherche retrouvent vos souvenirs, les albums virtuels les organisent, et tout reste sur votre ordinateur. Iphotor existe pour Debian et pour Windows. Bonne exploration !',
    },
  },
  scenario: {
    name: 'tutoriel-fr', label: 'Tutoriel complet',
    steps: [
      // « navigate » par cible = vrai clic ; contrairement à « click », le cadre est effacé quand l'écran change.
      // 1. Découvrir iphotor
      { type: 'highlight', target: 'accueil-promesse', narrate: 'Voici la page d’accueil. Iphotor ouvre les anciennes bibliothèques iPhoto et Photos d’Apple, sans avoir besoin d’un Mac.', video: { chapter: 'Découvrir iphotor', transition: 'fade' } },
      { type: 'highlight', target: 'accueil-points', narrate: 'Deux garanties importantes : vos originaux sont ouverts en lecture seule, et rien ne quitte votre ordinateur.', video: { zoom: 1.25, readingPause: 500 } },
      { type: 'highlight', target: 'accueil-ouvrir', narrate: 'Ce bouton ouvre une photothèque Apple, même copiée sur un disque externe.', video: { zoom: 1.3 } },
      { type: 'highlight', target: 'accueil-dossier', narrate: 'Vous n’en avez pas ? Explorez simplement un dossier d’images.', video: { zoom: 1.3 } },
      { type: 'highlight', target: 'accueil-explorer', narrate: 'Une photothèque de démonstration est déjà ouverte.' },
      { type: 'navigate', target: 'accueil-explorer', narrate: 'Entrons.' },

      // 2. Parcourir sa photothèque
      { type: 'highlight', target: 'biblio-panneau', narrate: 'À gauche, le panneau reprend votre classement d’origine : albums, événements et dossiers.', video: { chapter: 'Parcourir sa photothèque', transition: 'fade' } },
      { type: 'highlight', target: 'biblio-barre', narrate: 'En haut, la barre d’outils réunit les fonctions principales : explorer, analyser, partager, organiser.' },
      { type: 'navigate', target: 'biblio-albums', narrate: 'Déplions les albums. Chacun affiche son nombre de photos.' },
      { type: 'navigate', target: 'albums-bord', narrate: 'Un clic sur Littoral, et la grille ne montre plus que ses vingt-quatre photos.' },
      { type: 'navigate', target: 'littoral-trier', narrate: 'La liste Trier change l’ordre d’affichage : par date, par note ou par nom.' },
      { type: 'navigate', target: 'tri-note', narrate: 'Choisissons les meilleures notes d’abord. Les photos les mieux étoilées passent en tête.' },
      { type: 'navigate', target: 'trie-taille', narrate: 'En bas à droite, ce curseur agrandit les vignettes, pratique pour juger une image sans l’ouvrir.' },

      // 3. Regarder une photo
      { type: 'navigate', target: 'grand-photo', narrate: 'Un clic sur une vignette ouvre la visionneuse.', video: { chapter: 'Regarder une photo', transition: 'fade' } },
      { type: 'highlight', target: 'photo-legende', narrate: 'Sous la photo, vous lisez sa légende, sa date, sa note et son événement.' },
      { type: 'navigate', target: 'photo-suivante', narrate: 'Les flèches font défiler l’album. Celles du clavier fonctionnent aussi.' },
      { type: 'highlight', target: 'photo-favori', narrate: 'Une photo vous plaît ?' },
      { type: 'navigate', target: 'photo-favori', narrate: 'Marquez-la comme favorite. Ce choix est enregistré à part, jamais dans la photothèque.' },
      { type: 'navigate', target: 'photo-zoom', narrate: 'La molette de la souris agrandit l’image, pour vérifier la netteté d’un détail.' },
      { type: 'navigate', target: 'photo-infos', narrate: 'Le bouton Infos ouvre la fiche technique du fichier.' },
      { type: 'highlight', target: 'infos-resume', narrate: 'Vous y trouvez l’appareil, le temps de pose, l’ouverture, la sensibilité et la focale. De quoi comprendre comment une photo a été réussie.', video: { zoom: 1.3, readingPause: 900 } },
      { type: 'navigate', target: 'infos-fermer', narrate: 'Refermons cette fiche.' },
      { type: 'navigate', target: 'photo-fermer', narrate: 'Puis la visionneuse, pour revenir à la grille.' },

      // 4. Remonter le temps
      { type: 'highlight', target: 'retour-chronologie', narrate: 'Vous vous souvenez de l’époque, mais pas de l’album ?', video: { chapter: 'Remonter le temps', transition: 'fade' } },
      { type: 'navigate', target: 'retour-chronologie', narrate: 'Ouvrez la chronologie.' },
      { type: 'highlight', target: 'annees-toutes', narrate: 'Chaque année a sa carte, avec son nombre de photos. La plus riche porte un badge.' },
      { type: 'navigate', target: 'annees-2011', narrate: 'Ouvrons deux mille onze.' },
      { type: 'highlight', target: 'mois-tous', narrate: 'Les douze mois apparaissent. Les mois grisés ne contiennent aucune photo.' },
      { type: 'highlight', target: 'mois-aout', narrate: 'Août est le mois le plus fourni.' },
      { type: 'navigate', target: 'mois-aout', narrate: 'Cliquons dessus.' },
      { type: 'highlight', target: 'jours-premier', narrate: 'Un seul jour contient des photos : le cinq août.' },
      { type: 'navigate', target: 'jours-premier', narrate: 'Un dernier clic les affiche toutes.' },
      { type: 'highlight', target: 'jour-retour', narrate: 'Le bouton Retour remonte d’un niveau, du jour vers le mois, puis l’année.', video: { zoom: 1.3 } },

      // 5. Rechercher
      { type: 'navigate', target: 'jour-tout', narrate: 'Revenons à toutes les photos, pour faire une recherche.', video: { chapter: 'Rechercher', transition: 'fade' } },
      { type: 'type', target: 'recherche-champ', text: 'phare', narrate: 'Tapez un mot dans la barre de recherche, par exemple : phare.', video: { zoom: 1.25 } },
      { type: 'navigate', target: 'recherche-lancer', narrate: 'Iphotor trouve cinq photos dont la légende contient ce mot.' },
      { type: 'navigate', target: 'trouve-avancee', narrate: 'Pour une question plus précise, passez à la recherche avancée.' },
      { type: 'navigate', target: 'avancee-ajouter', narrate: 'Chaque ligne est un critère. On en ajoute autant que nécessaire.' },
      { type: 'highlight', target: 'criteres-liste', narrate: 'Ici, nous cherchons les photos prises entre deux mille neuf et deux mille onze, notées au moins trois étoiles.', video: { zoom: 1.25, readingPause: 600 } },
      { type: 'highlight', target: 'criteres-et-ou', narrate: 'Avec ET, une photo doit remplir tous les critères. Avec OU, un seul suffit.', video: { zoom: 1.25 } },
      { type: 'navigate', target: 'criteres-lancer', narrate: 'Lançons la recherche : dix photos correspondent.' },
      { type: 'highlight', target: 'resultats-enregistrer', narrate: 'Cette recherche vous resservira ?' },
      { type: 'navigate', target: 'resultats-enregistrer', narrate: 'Enregistrez-la.' },
      { type: 'type', target: 'nom-recherche-champ', text: 'Mieux notées', narrate: 'Donnez-lui un nom parlant.', video: { zoom: 1.25 } },
      { type: 'navigate', target: 'nom-recherche-ok', narrate: 'Un clic sur Enregistrer, et c’est fait.' },
      { type: 'highlight', target: 'enregistree-panneau', narrate: 'Elle apparaît maintenant dans le panneau, prête à être relancée d’un clic.', video: { zoom: 1.25 } },

      // 6. Organiser sans rien déplacer
      { type: 'highlight', target: 'enregistree-tout', narrate: 'Passons au classement.', video: { chapter: 'Organiser sans rien déplacer', transition: 'fade' } },
      { type: 'navigate', target: 'enregistree-tout', narrate: 'Revenons à toutes les photos.' },
      { type: 'navigate', target: 'choix-photo', narrate: 'Maintenez la touche Contrôle et cliquez sur plusieurs photos. Elles sont encadrées en bleu.' },
      { type: 'highlight', target: 'choix-barre', narrate: 'Une barre d’actions apparaît. Tout ce qu’elle propose s’applique aux quatre photos à la fois.', video: { zoom: 1.2 } },
      { type: 'navigate', target: 'choix-tag', narrate: 'Ajoutons un tag, c’est-à-dire un mot-clé personnel.' },
      { type: 'type', target: 'tags-champ', text: 'montagne', narrate: 'Écrivons : montagne.', video: { zoom: 1.2 } },
      { type: 'navigate', target: 'tags-ok', narrate: 'Les quatre photos portent désormais ce tag, et vous pourrez les retrouver grâce à lui.' },
      { type: 'navigate', target: 'etiquetees-album', narrate: 'Réunissons-les aussi dans un album virtuel.' },
      { type: 'type', target: 'album-champ', text: 'Mes sommets', narrate: 'Un album virtuel ne contient que des références : aucun fichier n’est copié ni déplacé.', video: { zoom: 1.2 } },
      { type: 'navigate', target: 'album-ok', narrate: 'Validons la création de l’album.' },
      { type: 'navigate', target: 'album-collections', narrate: 'Vos albums virtuels se trouvent dans Collections.' },
      { type: 'highlight', target: 'collections-photos', narrate: 'Voici nos quatre photos. Le même album peut réunir des images de plusieurs photothèques et de plusieurs dossiers.', video: { readingPause: 400 } },

      // 7. Analyser sa collection
      { type: 'navigate', target: 'collections-retour', narrate: 'Retournons dans la bibliothèque pour mieux connaître notre collection.', video: { chapter: 'Analyser sa collection', transition: 'fade' } },
      { type: 'navigate', target: 'analyse-lancer', narrate: 'Lancez d’abord l’analyse. Iphotor lit les informations enregistrées par l’appareil dans chaque fichier.' },
      { type: 'highlight', target: 'analyse-statut', narrate: 'La barre d’état confirme la fin de l’analyse. La prochaine fois, seuls les fichiers nouveaux ou modifiés seront lus.' },
      { type: 'navigate', target: 'analyse-stats', narrate: 'Les statistiques sont maintenant disponibles.' },
      { type: 'highlight', target: 'stats-chiffres', narrate: 'D’un coup d’œil : le nombre de photos, la taille totale et la part d’images géolocalisées.' },
      { type: 'navigate', target: 'stats-suite', narrate: 'Plus bas, des graphiques montrent vos appareils, vos sensibilités ISO et vos focales les plus utilisés.', video: { readingPause: 900 } },
      { type: 'navigate', target: 'stats-fermer', narrate: 'Fermons, et voyons où ces photos ont été prises.' },
      { type: 'navigate', target: 'carte-ouvrir', narrate: 'La carte regroupe les photos qui possèdent des coordonnées GPS.' },
      { type: 'highlight', target: 'carte-plan', narrate: 'Elle est volontairement simple : des points, dessinés sur votre ordinateur. Aucune position n’est envoyée sur Internet.' },
      { type: 'navigate', target: 'carte-lieu', narrate: 'Choisissez un lieu dans la liste : il est mis en évidence sur la carte.' },
      { type: 'highlight', target: 'carte-grille', narrate: 'Ce bouton affiche alors ses photos dans la grille.', video: { zoom: 1.25 } },
      { type: 'navigate', target: 'carte-fermer', narrate: 'Fermons la carte.' },

      // 8. Doublons et comparaison
      { type: 'navigate', target: 'dossier-ouvrir', narrate: 'Iphotor sait aussi explorer un simple dossier. Celui-ci contient quelques copies inutiles.', video: { chapter: 'Doublons et comparaison', transition: 'fade' } },
      { type: 'navigate', target: 'dossier-doublons', narrate: 'Lançons la recherche de doublons.' },
      { type: 'highlight', target: 'doublons-liste', narrate: 'Les résultats sont classés : fichiers identiques, images presque identiques, puis photos simplement proches.', video: { readingPause: 500 } },
      { type: 'navigate', target: 'doublons-paire', narrate: 'Sélectionnons les deux fichiers du premier groupe, au contenu identique.' },
      { type: 'navigate', target: 'doublons-comparer', narrate: 'Puis cliquons sur Comparer.' },
      { type: 'highlight', target: 'comparer-images', narrate: 'Les deux photos s’affichent côte à côte. Le zoom et les déplacements sont synchronisés.' },
      { type: 'highlight', target: 'comparer-tableau', narrate: 'Le tableau compare la taille, la date et les réglages. Iphotor ne supprime jamais rien : c’est vous qui décidez.', video: { readingPause: 500 } },
      { type: 'navigate', target: 'comparer-fermer', narrate: 'Fermons la comparaison.' },
      { type: 'navigate', target: 'doublons-fermer', narrate: 'Puis la liste des doublons.' },

      // 9. Partager et régler
      { type: 'highlight', target: 'partage-groupe', narrate: 'Dernière étape : partager. Le diaporama affiche vos photos en plein écran, et le panier rassemble celles que vous voulez emporter.', video: { chapter: 'Partager et régler', transition: 'fade', zoom: 1.2 } },
      { type: 'navigate', target: 'partage-exporter', narrate: 'Ouvrons l’export.' },
      { type: 'highlight', target: 'export-formats', narrate: 'CSV crée une liste pour votre tableur. JSON s’adresse plutôt aux programmes.', video: { zoom: 1.25 } },
      { type: 'navigate', target: 'export-galerie', narrate: 'La galerie HTML fabrique une page à ouvrir dans un navigateur, avec des images réduites. Idéal pour la famille.' },
      { type: 'highlight', target: 'export-fermer', narrate: 'Nous n’exporterons rien aujourd’hui.' },
      { type: 'navigate', target: 'export-fermer', narrate: 'Annulons.' },
      { type: 'navigate', target: 'theme-bouton', narrate: 'Enfin, ce bouton bascule vers le thème sombre, plus reposant le soir.' },
      { type: 'highlight', target: 'sombre-grille', narrate: 'Vos photos ressortent mieux, et votre choix est conservé au prochain lancement.' },
    ],
  },
})
