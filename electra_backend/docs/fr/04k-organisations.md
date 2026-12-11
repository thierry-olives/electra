# Organisations et connexion

EtapX sépare les données de chaque **organisation** (un client) : chaque organisation a **sa propre base de données**. Un utilisateur connecté à l'organisation A ne voit et ne peut atteindre aucune donnée de l'organisation B — projets, schémas, documents, annotations, Data Warehouse, maquettes 3D, conversations de l'assistant IA, réglages d'EtapX Admin. Un identifiant d'une autre organisation répond « introuvable ».

## Connexion

- Chaque personne a un **compte** (e-mail + mot de passe) et se connecte sur la page de connexion. Sans session, l'application renvoie vers cette page.
- Un compte peut appartenir à **plusieurs organisations** : après la connexion, choisissez-en une. Pour en changer : cliquez sur le nom de l'organisation (à gauche de l'avatar, dans la barre de titre) puis choisissez-la dans la liste. L'application se recharge avec les données de l'autre organisation.
- Le même menu permet de **changer son mot de passe** et de **se déconnecter**.
- Une session dure 7 jours au plus et se termine après 24 h sans activité.

## Premier démarrage

À la première ouverture après la mise à jour, la page **Premier compte** demande le nom, l'e-mail et le mot de passe de l'administrateur de la plateforme. Les données existantes forment l'organisation **ETAP** (rien n'est déplacé : la base `electra.sqlite` devient celle d'ETAP) et ce compte en est administrateur.

## Administration de la plateforme

Réservée aux administrateurs de la plateforme (menu du compte › **Administration de la plateforme**) :

- **Organisations** : créer une organisation (code unique, ex. `ACME`, et nom) — sa base est créée dans le dossier `orgs` à côté d'`electra.sqlite` ; renommer ; **suspendre** (ses utilisateurs sont déconnectés et ne peuvent plus s'y connecter).
- **Comptes** : créer un compte (e-mail, nom, mot de passe), lui donner un rôle par organisation (**Administrateur** ou **Membre**), le désactiver, réinitialiser son mot de passe, le nommer administrateur de la plateforme (il en reste toujours au moins un).
- **Journal** : connexions, échecs, changements d'organisation, créations et modifications.

Les organisations, comptes et sessions sont enregistrés dans `etapx-platform.sqlite`, à côté d'`electra.sqlite`.

## Droits appliqués par le serveur

Chaque requête est vérifiée selon les droits du compte dans son organisation (module : Aucun accès, Lecture, Écriture, Administration) :

- **administrateur de l'organisation** (rôle donné dans l'administration de la plateforme) : tous les droits ;
- **membre** : les droits de ses rôles EtapX Admin — compte de même e-mail dans **EtapX Admin › Utilisateurs**, avec un rôle par environnement (le plus élevé de ses rôles s'applique) ; un compte EtapX Admin désactivé n'a plus accès ;
- membre sans compte EtapX Admin : les droits du rôle **Ingénieur**.

Une action sans le droit nécessaire est refusée (« droit insuffisant »). L'auteur enregistré d'une modification ou d'une annotation est toujours le compte connecté.

## Partager un projet avec une autre organisation

Dans la fiche d'un projet (EtapX Manage), **Partager** ouvre la liste des personnes invitées (droit Écriture sur Manage) :

- inviter une personne d'une autre organisation par son **e-mail** : si elle a déjà un compte, le projet lui est partagé aussitôt ; sinon elle reçoit une **invitation** (voir plus bas) ;
- choisir son **rôle** : **Lecteur** (consulte), **Commentateur** (+ annotations), **Contributeur** (+ tâches, jalons, livrables, documents, états du cycle de vie), **Éditeur** (+ modifie le schéma) ;
- avec ou sans les **sous-projets**, jusqu'à une **date** ou sans limite ;
- modifier ou **révoquer** à tout moment : la session de l'invité sur ce projet se termine aussitôt.

Le projet ne quitte jamais votre organisation. L'invité l'ouvre depuis son menu de compte (**Partagés avec moi**) ; la barre de titre affiche alors « Invité · organisation ». Il ne voit que ce projet (et ses sous-projets si le partage les inclut) : vos autres projets, votre catalogue, EtapX Admin, les modèles et l'assistant IA lui restent inaccessibles. **Revenir à mon organisation** le ramène chez lui. Ses annotations portent la mention « invité » avec son organisation.

Un administrateur de la plateforme peut interdire le partage pour une organisation (fiche de l'organisation) : ses projets ne peuvent plus être partagés et les invités en cours sont déconnectés. Chaque partage, modification, révocation et ouverture est tracé dans le journal de la plateforme.

## Avec qui mon projet est partagé

- La fiche d'un projet partagé (EtapX Manage) affiche un cadre **Partagé avec** : les personnes regroupées par **organisation** (« Sans organisation » pour une invitation en attente ou un compte externe), avec leur rôle, la date limite, et « via « … » » quand le partage vient d'un projet parent partagé avec ses sous-projets. « Gérer » ouvre le dialogue de partage.
- Dans le tableau de bord, une pastille en pointillés violets avec le nombre de personnes marque mes projets partagés ; survolez-la pour voir les organisations.

## Projets partagés avec moi

- Les projets qu'une autre organisation vous a partagés apparaissent **avec les vôtres** : dans le tableau de bord d'EtapX Manage et dans l'explorateur d'EtapX Schematic. Vous restez dans votre organisation.
- Ils portent une **marque violette** avec le code de l'organisation qui les a partagés (par exemple ETAP). Survolez-la pour voir l'organisation et votre rôle. Deux cases à côté de « Afficher la corbeille », **Mes projets** et **Partagés avec moi**, affichent ou masquent chaque origine, indépendamment du filtre des statuts ; l'arborescence (projet, sous-projets) est conservée.
- Ouverts, ils sont lus et modifiés dans la base de l'organisation propriétaire, selon votre rôle d'invité. En dessous d'« éditeur », EtapX Schematic les ouvre en lecture seule (outils d'édition masqués). Ils ne se suppriment pas, ne se renomment pas, ne se partagent pas et ne se déplacent pas sous un de vos projets.
- Un nouveau partage arrive en **notification** (cloche de la barre de titre) : « ETAP a partagé avec vous le projet … ». Un clic ouvre le projet dans EtapX Manage. Chaque partage n'est notifié qu'une fois.
- L'**assistant IA** fonctionne sur un projet partagé, dans l'organisation propriétaire, limité à ce projet (et ses sous-projets partagés) et à votre rôle : un lecteur consulte, un commentateur propose des annotations, un contributeur des changements de gestion, un éditeur des changements du schéma. Il ne voit ni le portefeuille ni les autres projets de cette organisation.

## Inviter une personne sans compte

- Partager vers un e-mail sans compte crée une **invitation en attente**. Le dialogue affiche le **lien d'invitation** (valable 14 jours) à copier ; « Renvoyer l'invitation » en crée un nouveau (l'ancien ne marche plus).
- Si le serveur a un serveur d'e-mail configuré, l'invitation part aussi **par e-mail**. Variables d'environnement : `ETAPX_SMTP_HOST` (obligatoire), `ETAPX_SMTP_PORT` (587), `ETAPX_SMTP_USER`, `ETAPX_SMTP_PASSWORD`, `ETAPX_SMTP_FROM`, `ETAPX_SMTP_TLS` (`starttls`, `ssl` ou `none`), et `ETAPX_PUBLIC_URL` (adresse du serveur dans le lien).
- La personne ouvre le lien, indique son nom et choisit un mot de passe : son compte est créé **sans organisation** et ouvre directement le projet partagé. Si elle a déjà un compte, elle saisit son mot de passe pour accepter. Si son organisation crée son compte plus tard, l'invitation lui est rattachée automatiquement.

## Environnements, politique d'accueil, suppression

- **Environnements** : un membre qui n'est pas administrateur de l'organisation ne voit que les projets placés dans ses environnements (EtapX Admin › Utilisateurs) et ceux qui ne sont placés dans aucun environnement. Les autres n'apparaissent dans aucune liste et répondent « introuvable ». Sur un projet, ses droits sont ceux de son rôle dans l'environnement de ce projet.
- **Accepter les projets partagés** (fiche de l'organisation, plateforme) : décoché, les utilisateurs de cette organisation ne peuvent plus recevoir de partage ; leurs sessions d'invité en cours se terminent.
- **Suppression** : un projet archivé n'est plus visible des invités ; supprimé définitivement, ses partages sont révoqués.
- **Interface** : les modules sans accès ne sont plus proposés ; sans droit d'écriture dans Gestion (ou en invité), les boutons créer / importer / supprimer sont masqués.

## Limites de cette étape

- EtapX Schematic masque ses outils d'édition en lecture seule ; ailleurs, quelques boutons peuvent rester affichés (le serveur refuse l'action).
- La connexion par l'annuaire de l'entreprise (SSO / OIDC) et les clés IA par organisation viendront ensuite ; aujourd'hui les réglages de l'assistant IA sont ceux du serveur, communs à toutes les organisations.
- Démarrage sans connexion (une seule base, comme avant) : `python -m electra_backend.cli serve --no-auth`.
