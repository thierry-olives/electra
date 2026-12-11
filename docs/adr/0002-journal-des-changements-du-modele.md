# Le modèle est stocké comme un journal des changements, pas comme des copies

Les révisions de schéma sont des copies complètes du `.qet` ; pour le **modèle**, on enregistre au
contraire chaque changement (objet ou relation, contribution, ajout / modification / suppression, état
avant et après, auteur, source, commande) dans un journal en ajout seulement, plus un état courant
matérialisé pour la lecture. Le rapport des changements, le rapport d'impact et les conflits entre
contributions demandent tous de savoir qui a changé quoi, et un modèle de milliers de câbles ne peut
pas être recopié à chaque modification.

## Considered Options

- **Copie complète du modèle à chaque version** (comme `revisions`) — écarté : les rapports et la
  détection de conflits devraient recalculer des différences entre copies, et le coût grandit avec la
  taille du modèle.
- **Une table par type d'objet** — écarté : chaque environnement définit ses propres sous-catégories
  (`x_…`) ; les objets sont dans une table générique typée.

## Consequences

- Tant qu'aucun projet n'est publié, tous les projets écrivent directement dans le modèle commun ; le
  figeage des contributions commence à la première publication.
- Toute écriture dans le modèle est journalisée (auteur, source, commande d'origine quand il y en a une) ;
  l'approbation et l'annulation via le pipeline de commandes viendront avec les lots suivants.
- Le modèle d'un projet se lit à partir des objets dont le projet d'origine est dans la même hiérarchie :
  déplacer un projet sous un autre parent déplace sa contribution avec lui.
- Le schéma d'une fonction est généré dans le `.qet` de son projet d'origine ; les révisions scellées
  du schéma (`integrity.py`) restent telles quelles.
