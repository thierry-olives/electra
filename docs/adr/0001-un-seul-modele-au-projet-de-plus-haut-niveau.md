# Un seul modèle, lié au projet de plus haut niveau ; les schémas en sont générés

EtapX part du **modèle** (base des objets métier et de leurs relations) et non des schémas, à l'inverse
de la CAO électrique classique : les schémas sont générés à partir des fonctions identifiées dans le
modèle, et une modification faite dans un schéma généré remonte dans le modèle. Il n'y a qu'**un seul
modèle**, lié au projet de plus haut niveau (le projet racine, sans projet parent) ; aucun sous-projet
n'a de modèle, même s'il a lui-même des sous-projets. Chaque projet y apporte une
**contribution** (ajouts, modifications, suppressions, y compris d'objets créés par un autre projet) et
chaque objet garde son projet d'origine. Les versions se publient projet par projet : une version du
projet racine fige les versions des contributions qu'elle intègre, comme une configuration, et ignore
les projets encore en cours ; tant qu'un projet n'a jamais été publié, il n'a qu'un brouillon sans
version. Ainsi chaque équipe avance à son rythme tout en gardant une seule vérité pour l'installation.

## Considered Options

- **Un modèle par projet, le modèle global étant leur assemblage** — écarté : un câble ou un potentiel
  reliant deux sous-projets n'aurait pas de propriétaire naturel.
- **Publier le projet racine publie toute la hiérarchie d'un bloc** — écarté : un changement dans un
  seul sous-projet forcerait une nouvelle version de tout le reste.
- **Schémas saisis, modèle déduit des schémas** (l'approche historique d'EtapX : une révision est une
  copie du `.qet`) — écarté : l'étude et la maquette numérique doivent pouvoir créer le modèle avant
  tout schéma.

## Consequences

- Deux contributions en conflit ne s'écrasent jamais : un rapport d'impact les soumet à l'utilisateur.
- Toute une hiérarchie de projets est dans un seul environnement (les règles d'analyse doivent être les
  mêmes pour tout le modèle).
- La publication est une transition du cycle de vie du projet, conditionnée par le contrôle final et
  par le droit de publication du rôle.
