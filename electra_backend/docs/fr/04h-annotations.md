# Annotations

Une annotation est une note, une question, une remarque de revue, une réserve, une décision ou une action attachée à **un objet** d'EtapX : le projet, un folio, un appareil, un conducteur, une fonction (=), une localisation (+), un modèle 3D ou un objet de la maquette, une fonction de bibliothèque, une référence matériel, un élément de gestion.

L'annotation appartient à l'objet, pas à une vue : chaque module qui montre l'objet montre ses annotations.

## Annoter un objet

- **EtapX Schematic** : sélectionnez un appareil ou un conducteur ; sans sélection, l'Inspecteur porte sur le folio affiché. La section **Annotations** de l'Inspecteur liste les annotations de l'objet ; **+ Annoter** en ajoute une.
- **EtapX 3DInsight** : sélectionnez un objet de la maquette (ou rien : le modèle) ; la section **Annotations** est sous l'objet sélectionné. Le point de vue de la caméra est enregistré avec l'annotation.
- **EtapX Model** : la fiche d'une fonction ou d'une localisation a la même section.
- **EtapX Catalog** : la fiche d'une fonction de bibliothèque ou d'une référence matériel aussi (objets partagés par tous les projets).
- **EtapX Manage** : la fiche d'un projet.

Dans la fenêtre d'annotation : le **type**, le **texte**, et sous **Plus d'options** un titre, la priorité, le destinataire, l'échéance et la visibilité (Équipe, Privée, Partageable client). Ctrl+Entrée enregistre.

L'auteur est l'identité saisie dans la barre de titre (avatar). Elle n'est pas vérifiée : il n'y a pas encore d'authentification.

| Type | Usage |
|---|---|
| Note | Information |
| Question | Demande de précision |
| Remarque de revue | Constat lors d'une revue de conception |
| Réserve | Non-conformité ou point bloquant à lever |
| Décision | Choix arrêté, à tracer |
| Action | Travail à faire (peut devenir une tâche EtapX Manage) |

Statuts : **Ouverte**, **En cours**, **Résolue**, **Fermée**.

## Voir les annotations

- **Marqueurs** : une bulle sur chaque appareil, conducteur ou folio annoté dans le schéma, une épingle sur chaque objet annoté de la maquette 3D. Pleine = au moins une annotation ouverte ; contour = toutes résolues. La couleur suit le **statut** : rouge = Ouverte, bleu = En cours, vert = Résolue, gris = Fermée ; quand un objet a plusieurs annotations, c'est le statut le plus urgent qui l'emporte (la légende est en haut du panneau). Les cartes et les pastilles suivent le même code ; le type reste écrit sur chaque carte. Un clic ouvre le panneau sur l'objet.
- **Compteurs** : dans l'explorateur des folios (annotations du folio et des objets dessinés dessus), la liste des composants, les cartes d'EtapX Model et du Catalog, le tableau de bord EtapX Manage.
- **Panneau Annotations** : le bouton bulle de la barre de titre, dans tous les modules. Son badge compte les annotations ouvertes du projet courant. Le panneau est une fenêtre flottante : glissez son en-tête pour la déplacer, tirez le coin en bas à droite pour la redimensionner ; double-clic sur l'en-tête pour la remettre sous la barre de titre. Position et taille sont retenues par le navigateur.
  - Portée : **Ce projet**, **Tous les projets**, **Objets partagés** (bibliothèque, matériel).
  - Filtres : statut, type, **À moi** (auteur ou destinataire), recherche.
  - **Afficher les annotations** : voir ci-dessous.

**Afficher / masquer les annotations** : le bouton œil de la barre de titre (ou Alt+Maj+A, ou la case du panneau) masque les annotations dans tous les modules : marqueurs du schéma et de la 3D, pastilles des listes et des cartes, sections de l'Inspecteur, boutons Réserve du DRC. Le bouton Annotations et son compteur restent visibles. Le réglage est retenu par le navigateur.

Un clic sur une annotation ouvre sa fiche : objet, **Ouvrir dans…** (le même objet dans EtapX Schematic, 3DInsight, EtapX Model…), texte, statut et champs modifiables, réponses, historique.

Pour modifier le titre ou le texte : **✎ Modifier** dans la fiche, ou le crayon qui apparaît au survol d'une annotation de la liste. Les modifications de la fiche (titre, texte, statut, type, priorité, visibilité, destinataire, échéance) ne sont pas enregistrées une à une : la barre **Modifications non enregistrées** apparaît, **Enregistrer** les applique en une fois (une seule entrée dans l'historique), **Annuler** revient à la version enregistrée. Ctrl+Entrée enregistre, Échap annule. Tant que des modifications sont en attente, répondre, créer une tâche ou traiter avec l'IA est désactivé, et quitter la fiche demande confirmation.

## Un objet, plusieurs représentations

Un même objet peut apparaître dans plusieurs modules : une localisation (+CAB1) et l'armoire de la maquette 3D qui la montre, par exemple. Une annotation posée sur l'une est visible sur l'autre, avec la mention **via**.

- Le lien entre une fonction / localisation et son objet 3D vient d'EtapX Model.
- **Même objet que…** (section Annotations d'un appareil ou d'un objet 3D) relie un appareil du schéma et un objet de la maquette.

Dans la section d'un folio, d'une fonction, d'une localisation ou du projet, **Inclure les éléments contenus** ajoute les annotations des appareils et conducteurs qu'il contient.

## Ce que deviennent les annotations quand le projet change

- Une annotation ne modifie pas le schéma : elle ne crée pas de révision. Elle a son propre historique (création, modifications, statuts, réponses, suppression).
- Elle suit son objet : un appareil renommé (K1 → K5), un folio déplacé ou renuméroté, une fonction renommée gardent leurs annotations.
- **Objet modifié depuis** : l'objet a été modifié après l'annotation.
- **Objet supprimé** : ses annotations sont supprimées avec lui, il n'y a pas d'annotation orpheline. C'est vrai pour tous les objets : appareil, conducteur, folio, fonction, localisation, modèle 3D et ses objets, référence matériel, fonction de bibliothèque, élément de gestion, document. Les annotations supprimées restent dans l'historique ; annuler la suppression dans EtapX Schematic (Ctrl+Z) les fait revenir.
- Supprimer une annotation la retire des listes ; elle reste dans l'historique.

## Avec les autres outils

- **DRC** : chaque constatation qui désigne un élément a un bouton **Réserve** qui prépare une réserve sur cet élément.
- **EtapX Manage** : **Créer une tâche** (fiche d'une annotation) crée la tâche correspondante ; l'annotation passe en cours. Les indicateurs du projet comptent les annotations ouvertes et en retard.
- **Notifications** : la cloche signale une annotation qui vous est attribuée, une réponse à l'une des vôtres, une mention @nom.
- **Traiter les actions avec l'IA** : dans le panneau, le bouton **✦ Traiter les actions avec l'IA (n)** (portée Ce projet) confie à l'assistant les annotations de type **Action** ouvertes ; **✦ Traiter avec l'IA** dans la fiche d'une action ne confie que celle-là. L'assistant les prend une par une, de la plus ancienne à la plus récente : il lit l'action et l'objet visé, puis prépare la modification du schéma. Une modification importante attend votre **Appliquer** dans le panneau de l'assistant ; une modification simple (un renommage) est appliquée tout de suite et reste annulable (Ctrl+Z). Dans les deux cas, l'annotation reçoit une réponse signée par l'assistant (ce qui a été fait, la révision) et passe **En cours** ; une carte **À vérifier** apparaît alors dans le panneau de l'assistant (et un bandeau dans la fiche de l'annotation) : **✓ Oui, clôturer** ferme l'annotation, **✗ Non, rouvrir** la remet Ouverte (un commentaire facultatif est ajouté en réponse). Refuser ne défait pas la modification du schéma : annulez-la avec Ctrl+Z si besoin. Les annotations en attente de cette vérification sont signalées sur les cartes. Une action que l'assistant ne sait pas réaliser est signalée et passe à la suivante. Demandez ensuite « traite l'action suivante ». En mode hors ligne, seules les actions rédigées comme les demandes que l'assistant comprend sans IA sont réalisées (« renomme K1 en KM101 », « ajoute un éclairage avec 3 lampes »…) ; l'assistant Claude traite les demandes libres.
- **Assistant IA** : il lit les annotations (« quelles réserves sont ouvertes ? ») et peut en **proposer** (« ajoute une réserve sur K1 : … ») ; rien n'est enregistré avant **Appliquer**. Il ne résout ni ne ferme jamais une annotation.

## Mode revue

**▶ Mode revue** (panneau Annotations) parcourt les annotations de la liste affichée, une par une : chacune s'ouvre dans le module de son objet (schéma, 3D, EtapX Model…), avec sa fiche. La barre de revue : **Précédente**, **Suivante**, **Résoudre**, ×. Raccourcis : Alt+→ et Alt+←.

## Rapport et BCF

En bas du panneau (portée **Ce projet**) :

- **Rapport imprimable (PDF)** : tableau des annotations filtrées, à imprimer ou enregistrer en PDF depuis le navigateur.
- **Tableau (CSV / Excel)**.
- **Exporter BCF** / **Importer BCF…** : format d'échange BIM Collaboration Format 3.0 (buildingSMART). L'export contient une rubrique par annotation, ses réponses et, pour un objet 3D, un point de vue. À l'import, une rubrique déjà connue ne reçoit que ses nouveaux commentaires et son statut ; une nouvelle rubrique devient une annotation sur l'objet qu'elle désigne, sinon sur le projet.

Les points de vue BCF reprennent la caméra d'EtapX 3DInsight : ils peuvent être approximatifs dans un autre logiciel si la maquette y est placée autrement.
