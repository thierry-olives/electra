# Démarrer avec EtapX Schematic

EtapX Schematic est un éditeur de schémas électriques dans le navigateur. Chaque modification passe par un pipeline contrôlé : commande → modèle électrique → contrôle des règles (DRC) → révision. Tout est tracé et annulable depuis l'**Historique**.

## Créer un projet

1. Cliquez **Nouveau projet** dans le bandeau.
2. Renseignez le titre, et si besoin l'auteur, le client, l'installation (=), la localisation (+) et des variables de projet (une par ligne, `nom=valeur`).
3. Choisissez le format de grille du folio : Standard (17 × 8 cases), Compact (12 × 6), Large (24 × 10) ou Personnalisé.
4. Cliquez **Créer** : le projet s'ouvre avec un premier folio.

Vous pouvez aussi demander à l'**Assistant IA** : « Crée un projet "Station de pompage" avec deux départs moteurs directs 7,5 kW ».

## Importer un projet existant

Cliquez **Importer** et choisissez un fichier projet `.qet`. Le fichier d'origine n'est jamais modifié : EtapX Schematic en crée une copie de travail. Pour récupérer le fichier modifié, utilisez **Exporter**.

## L'explorateur

L'explorateur liste les projets et leurs folios.

- Cliquez un projet pour l'ouvrir, un folio pour l'afficher.
- **Double-clic** sur un folio (ou **F2** pour le folio ouvert) le renomme sur place : Entrée valide, Échap annule.
- Le menu **⋯** d'un folio permet de le renommer, le déplacer, le dupliquer, le vider ou le supprimer, et d'éditer son cartouche.
- **+ Nouveau folio** ajoute un folio au projet ouvert.
- Supprimer un projet l'envoie dans la **Corbeille** : il reste restaurable (↺). Le bouton ✕ d'un projet de la corbeille le supprime définitivement, et le bouton 🗑 de la ligne Corbeille vide toute la corbeille en une fois (irréversible, après confirmation).

## Enregistrement

Il n'y a pas de bouton « Enregistrer » : chaque modification validée crée une révision stockée immédiatement. Les modifications majeures (suppression, modifications en masse, propositions de l'assistant) attendent votre confirmation dans un bandeau avant d'être appliquées.
