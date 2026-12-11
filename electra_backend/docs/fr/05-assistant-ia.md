# L'Assistant IA

L'onglet **Assistant IA** permet de décrire en langage naturel ce que vous voulez faire.

## Ce qu'il sait faire

- Créer un projet, ajouter des folios.
- Dessiner des circuits types : départ moteur direct, inverseur de sens de marche, alimentation 24 VDC, éclairage. Plusieurs départs peuvent être regroupés sur un folio.
- Fusionner des folios, renommer un repère, lancer la DRC.
- Raccorder une borne au milieu d'un fil (« relie la borne 2 de Q1 au fil 102 ») : la jonction est créée et le fil coupé.
- Déplacer la référence d'un élément ou afficher une autre de ses informations (« décale le repère de K1 de 20 vers la gauche », « affiche la fonction de KM1 »).
- Répondre à des questions sur le projet : « combien de contacteurs ? », « bornes non raccordées », « nomenclature ».
- Dans EtapX Manage (bouton **✦ Assistant IA** de la fiche projet) : suivre l'avancement, analyser un document du projet et proposer la fiche, les jalons, les tâches et les livrables (voir [EtapX Manage](04e-gestion)).
- **Répondre à vos questions sur l'utilisation d'EtapX Schematic à partir de cette documentation.** La réponse cite les pages utilisées ; cliquez une source pour l'ouvrir.

## Propositions et validation

L'assistant ne modifie jamais les données directement. Les créations de circuits, suppressions et modifications en masse reviennent sous forme de **proposition** avec un aperçu des folios. Vous cliquez **Appliquer** ou **Rejeter**. Tout reste annulable depuis l'Historique.

Les valeurs de dimensionnement proposées (calibres, réglages thermiques, sections) sont **indicatives** : elles doivent être vérifiées par l'ingénieur.

## Moteur de l'assistant

Le bouton **Réglages** de l'assistant choisit le moteur :

- **Claude (API Anthropic)** : comprend les demandes libres, dans toutes les langues, et lit les pièces jointes. Nécessite une clé API.
- **Hors-ligne (règles)** : sans connexion ni clé ; comprend un ensemble de formulations en français. Il répond aussi aux questions sur la documentation.

La clé API est stockée sur le poste (chiffrée pour votre compte Windows quand c'est possible) et n'est jamais renvoyée au navigateur ni écrite dans les projets.

## Pièces jointes

Vous pouvez joindre des images de schémas, des PDF, des fichiers CSV, Excel ou Word, et des projets `.qet`. Leur contenu est traité comme une donnée, jamais comme une instruction. Un projet `.qet` joint peut être ouvert comme nouveau projet.
