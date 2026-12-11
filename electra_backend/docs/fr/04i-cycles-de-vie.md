# Cycles de vie des objets

Un **cycle de vie** est une suite d'**états** et les **transitions** permises entre eux (promouvoir ▲ / rétrograder ▼). Il s'édite dans **EtapX Admin → Cycles de vie** (liste, affectations, bouton « Ouvrir l'éditeur ») et s'**affecte à un type d'objet** : projets et sous-projets, tâches, jalons, livrables, versions, annotations, matériel du catalogue, fonctions de bibliothèque, fonctions / installations (=), localisations (+), maquettes 3D, folios.

## Ce que change l'affectation

- Le statut du type **est** l'état du cycle : il ne se modifie plus par le menu Statut mais par **Promouvoir / Rétrograder**.
- Chaque état a une **catégorie** (Nouveau, En cours, En revue, Terminé, Annulé) : le statut d'origine suit (un projet « Terminé » est Livré, une tâche Terminée…) ; compteurs, retards et filtres continuent de fonctionner.
- À l'affectation, l'état de chaque objet est déduit de son statut actuel. Retirer le cycle rend au type son statut propre.

## Éditeur

- Liste des cycles (Nouveau, Dupliquer, Supprimer), nom, description, **diagramme** (promotions en bleu, rétrogradations en orange, pointillé = contrôles ou commentaire).
- L'éditeur est une fenêtre **déplaçable** (par sa barre de titre).
- **Langue des libellés** : celle de l'interface (menu de la barre de titre). Nom, description et libellés des états et des transitions se saisissent dans chacune des 7 langues (fr, en, de, es, it, ja, zh) en changeant la langue de l'interface ; la colonne Langues indique combien sont renseignées. Une langue sans libellé affiche le libellé par défaut (le français, sinon le premier saisi). Les cinq cycles fournis sont traduits. Pastilles, menus, historique et éditeur suivent la langue de l'interface.
- **Diagramme modifiable** : glisser un état pour le déplacer ; glisser la poignée (point) d'une relation pour la courber ; double-clic sur la poignée : forme par défaut ; **Disposition automatique** remet les états en ligne. Positions et courbures sont enregistrées avec le cycle. **Sélection** : cliquer un état ou une relation dans le diagramme sélectionne sa ligne dans le tableau (mise en évidence, défilement, libellé prêt à saisir) ; cliquer une ligne du tableau la met en évidence dans le diagramme.
- **États** : **ID** (lettres, chiffres, _ . - ; proposé d'après le libellé pour un nouvel état), libellé, couleur, catégorie, initial, final, **verrouillé** (objet en lecture seule tant qu'il est dans cet état ; il peut encore être déplacé), ordre. Changer l'ID d'un état : les objets dans cet état et leur historique le suivent.
- **Transitions** : **ID** (vide = automatique `t_<de>__<vers>`, qui suit les ID des états), de, vers, sens, libellé, commentaire obligatoire, **contrôles** : aucune annotation ouverte, toutes les tâches terminées, jalons atteints, livrables approuvés, au moins une version, aucune erreur DRC, sous-projets finalisés, responsable / échéance / indice de révision renseignés, matériel complet. « Transitions standard » crée promotions et rétrogradations entre états successifs.
- **Affectation aux types d'objets** : un cycle par type. Elle se fait dans l'onglet **Affectation aux types d'objets**, ou directement sur la page d'un cycle : la section **Appliquer ce cycle aux objets** liste les types (**Objets métier** : matériel, fonctions de bibliothèque, fonctions / installations, localisations, maquettes 3D, folios ; **Gestion de projet** ; **Annotations**) avec le cycle que chacun suit ; cocher un type le fait suivre ce cycle (après confirmation, il quitte son cycle actuel), le décocher lui rend son statut propre. La liste des cycles indique les types qui utilisent chacun.

Cinq cycles sont fournis : Projet — standard, Tâche — simple, Document — approbation, Objet métier — validation, Annotation — revue.

## Utilisation

- **Fiche projet** : bandeau État avec les boutons de transition (grisés avec la raison si un contrôle échoue), historique (qui, quand, commentaire).
- **Listes** (projets, tâches, jalons, livrables, versions) : la pastille d'état ; un clic ouvre le menu Promouvoir / Rétrograder.
- **Annotations, matériel, fonctions, localisations, maquettes 3D, folios** : bandeau État au-dessus des annotations de l'objet.
- **EtapX Model** : le statut des fonctions et localisations sur leurs tuiles, dans l'Inspecteur et dans l'arbre (clic → Promouvoir / Rétrograder).
- **Objets métier du jumeau numérique** (13/11/2026) : les types des règles de tag — équipements, borniers, bornes, câbles, fils, connecteurs (Électrique), rails, plaques de montage, chemins de câbles (Mécanique), accessoires — peuvent suivre un cycle de vie (groupe « Objets métier du jumeau numérique » de la page d'un cycle). Chaque objet a alors son statut, affiché et modifiable dans l'arbre d'EtapX Model. Référence : `object:<maquette 3D>/<type>/<nom>` ; un objet est reconnu par son nom dans la maquette, son statut ne suit donc pas une maquette réimportée sous un autre identifiant.
- **Assistant IA** : `get_lifecycles`, `get_object_lifecycle`, `propose_lifecycle_changes` (créer / modifier / affecter un cycle, promouvoir / rétrograder un objet) — rien n'est appliqué sans votre accord ; une transition bloquée est expliquée par ses contrôles.
- **API** : `GET|POST /lifecycles`, `GET|POST|DELETE /lifecycles/{id}`, `POST /lifecycles/assign`, `POST /lifecycles/states`, `GET /lifecycles/objects/{ref}`, `POST /lifecycles/objects/{ref}/transition`.
