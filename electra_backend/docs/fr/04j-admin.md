# EtapX Admin

EtapX Admin regroupe les réglages de l'organisation : les **environnements clients**, les **utilisateurs** et leurs **rôles**, le rangement des **projets**, les **référentiels** de l'entreprise, l'**assistant IA** et le **journal d'audit**. Tout est enregistré dans la base de données de l'application, partagée par tous les utilisateurs.

Les préférences personnelles (thème, langue, affichage du bandeau) ne sont pas ici : elles restent dans la roue dentée **Paramètres** de la barre de titre.

## Ouvrir EtapX Admin

Cliquez sur le nom du produit dans la barre de titre (**EtapX Schematic ▾**) puis choisissez **EtapX Admin**. Les sections sont à gauche ; la liste de la section au centre ; la fiche de l'élément choisi à droite.

## Pas encore de connexion

L'application n'a pas encore de connexion (IdP / SSO) : les rôles sont **déclarés**, pas appliqués. N'importe qui peut encore ouvrir chaque module. Le journal d'audit enregistre l'identité saisie dans la barre de titre (avatar), qui n'est pas vérifiée.

## Environnements clients

Un environnement par client, ou pour un usage interne, une démonstration, des tests. Ses réglages s'appliquent à ses projets :

| Réglage | Valeurs |
|---|---|
| Code | 2 à 32 caractères, lettres, chiffres, - ou _ (ex. `ACME-FR`) ; unique |
| Type | Client, Interne, Démo, Test |
| Statut | Actif, Suspendu, Archivé |
| Langue par défaut | Français, English, Deutsch, Español, Italiano, 日本語, 中文 |
| Unités | Métriques (mm, mm²), Impériales (in, AWG) |
| Normes | IEC / EN, NFPA 79 / UL, IEC + NFPA |
| Repérage | IEC 81346 (=, +, -), DIN 40719, Libre |
| Hébergement des données | Europe, États-Unis, Asie-Pacifique, Sur site |
| Contact, e-mail du contact, notes | texte libre |
| Modules ouverts | les modules EtapX proposés à ce client (EtapX Admin reste toujours ouvert) |
| Assistant IA autorisé | oui / non |

**+ Nouvel environnement** ouvre une fiche vide ; **Créer** l'enregistre. Dans la fiche d'un environnement existant, les modifications ne sont envoyées qu'avec **Enregistrer** (**Annuler** revient à la version enregistrée, Ctrl+Entrée enregistre). La fiche liste aussi ses membres et ses projets.

- **Archiver** : l'environnement reste consultable mais ne reçoit plus de nouveau projet.
- **Supprimer** : seulement s'il est vide (aucun projet, aucun membre).

Si deux administrateurs modifient la même fiche en même temps, le second à enregistrer est prévenu : la fiche est rechargée avec la version de l'autre, sans rien écraser.

Les réglages sont enregistrés et tracés. Leur prise en compte par les autres modules (normes et règles DRC, unités, modules ouverts) viendra dans un prochain lot.

### Analyse des tags de la maquette numérique

Quand le **repérage** de l'environnement est **libre**, ou que les noms des objets du modèle 3D (tags) ne respectent pas la norme, les règles de **Gouvernance › Règles › Modèle › Mise à jour du modèle** (menu de gauche) disent comment les lire. La page montre en haut l'**environnement** dont on modifie les règles (une liste ; la fiche d'un environnement donne le nombre de règles actives et un lien vers cette page), les règles au centre, et le test des règles à droite ; les modifications sont envoyées avec **Enregistrer** (Annuler revient aux règles enregistrées). EtapX Data Warehouse l'applique dans **Identifier depuis la maquette** pour les projets de cet environnement.

Les règles sont classées par module : **Modèle** (EtapX Model : analyse du jumeau numérique) et **Fabrication** (EtapX Manufacturing : pas encore de règle).

- **Lire les désignations IEC 81346 dans les noms** : `=A1` est une fonction, `+CAB1` une localisation. À décocher si `=` ou `+` n'ont pas ce sens dans vos tags.
- **Puis appliquer les mots-clés intégrés** : pompe, armoire, salle, éclairage… après vos règles. À décocher pour ne reconnaître que ce que vos règles décrivent.
- **Ordre de lecture d'un tag** : 1) s'il peut être lu en **IEC 81346** (case cochée), la norme fait un premier découpage en parties — `=FUNC+ARM15` donne la partie fonction `=FUNC` et la partie localisation `+ARM15` ; 2) **chaque partie passe ensuite par les règles de sa nature** : une règle de localisation travaille sur `+ARM15`, une règle de fonction sur `=FUNC`, et ce que la règle extrait devient le code de la partie — avec l'expression régulière `(?<=\+)[^\d]+` (qui enlève les chiffres), on obtient la localisation `+ARM` et la fonction `=FUNC`. Une expression régulière voit la partie avec son signe (`+ARM15`) ; « commence par / finit par / contient » la voient sans (`ARM15`) et reconnaissent la partie telle quelle. Sans partie IEC, la règle travaille sur tout le tag ; 3) les mots-clés, si ni IEC ni une règle n'ont décidé.
- **Règles par domaine** — même mécanisme de définition dans chacun, règles numérotées par domaine (S1, E1, M1…), chaque domaine se plie :
  - **Système** : Localisation (+), Fonction (=), Objet à ignorer — appliquées à chaque partie IEC 81346 du tag (voir l'ordre de lecture ci-dessus) ;
  - **Électrique** : Équipement / appareil, Bornier, Câble, Fil, Connecteur — un objet électrique n'est jamais une fonction ni une localisation ; un équipement, un bornier, un connecteur sont des composants de la fonction au-dessus d'eux ; un câble ou un fil est écarté avec ce qu'il contient (les câbles reconnus d'office restent écartés) ;
  - **Mécanique** : Rail, Plaque de montage, Goulotte, Accessoire — écartés de l'identification des fonctions et localisations.
  - **Ordre d'application, sur toute la maquette** : 1) les règles **Système** (et la lecture IEC 81346) qualifient d'abord les localisations et les fonctions ; 2) puis les règles **Mécanique** (M1, M2…), **Accessoire** (A1, A2…) et enfin **Électrique** (E1, E2…), en dernier (règle du 14/11/2026 : une goulotte n'est plus prise par une règle « Équipement » large), dans l'ordre de leurs numéros, sur les objets pas encore qualifiés : la première règle qui correspond qualifie l'objet, qui n'est plus vu par les règles suivantes ; 3) ce qui reste prend la lecture par défaut (mots-clés des types sans règle). Un tag avec une partie produit IEC (`=FUNC+ARM16-X1`) n'est pas qualifié par le Système : il reste ouvert aux règles Électrique, sa fonction et sa localisation étant gardées comme contexte. En IEC 81346, `-X1` / `-K3` ne fait plus partie du code de la fonction ou de la localisation : `=PU1-K3` donne la fonction `=PU1`.
  - **`{Localisation(+)}` / `{Fonction(=)}` dans un motif** (règles Électrique et Mécanique) : le nom d'une des localisations / fonctions trouvées à l'étape 1 (leur code, avec ou sans signe, ou le nom de leur objet). Exemple : « commence par `{Localisation(+)}` » → tout objet dont le nom commence par celui d'une localisation est un équipement. Ils s'écrivent dans n'importe quelle langue de l'interface (`{Location(+)}`, `{Ort(+)}`, `{+}`…), sont enregistrés sans langue et réaffichés dans la langue de chacun ; les boutons `{Localisation}` / `{Fonction}` de la règle les insèrent. Dans une expression régulière ils valent « l'un de ces noms ». La justification indique la localisation qui a fait correspondre la règle.
  - **Propriété du jumeau numérique** (règles Électrique, Mécanique, Accessoire) : au lieu du tag, la règle peut lire une propriété de l'objet dans le GLB (extras glTF, chemin à points, majuscules ignorées). Exemple : « la propriété du jumeau numérique `semantique.typeObjet` contient `Equipement` » → Électrique › Équipement / appareil ; le code de l'objet reste son tag. Les modèles importés avant cette version sont relus depuis leur fichier. Dans le testeur, saisir les propriétés après le tag : `P101 ; semantique.typeObjet=Equipement`.
  - **Plusieurs conditions** (règles Électrique, Mécanique, Accessoire) : « + Condition (ET / OU) » ajoute une condition, sur le tag ou sur une propriété du jumeau numérique. ET passe avant OU ; les listes « ( » / « ) » de chaque condition ajoutent des parenthèses (un avertissement tant qu'elles ne sont pas équilibrées). Exemple : `(propriété semantique.categorie contient $Terminal OU commence par X) ET contient :`. Le code repris du tag vient de la première condition ; si elle n'est pas vraie, c'est le tag entier.
  - **Description** (toutes les règles, sur le même principe que le Code) : aucune, reprise du tag, ou la valeur d'une propriété du jumeau numérique (ex. `semantique.descriptionMateriel`). Elle s'affiche sous le repère, sur les tuiles d'EtapX Model, et devient la description d'une localisation / fonction identifiée.
  - **Code = propriété du jumeau numérique** (règles Électrique, Mécanique, Accessoire) : « Code : propriété du jumeau numérique » + le chemin de la propriété (ex. `semantique.repere`) → le code de l'objet est la valeur de cette propriété ; un objet sans cette propriété garde son tag. La justification indique la valeur reprise.
  - **Priorité aux propriétés du jumeau numérique** : un tag lu comme localisation / fonction par la lecture Système (norme IEC ou règle Système), par exemple `+ARMB05-0-15__1262` lu `+ARMB`, reste visible des règles Électrique / Mécanique / Accessoire qui lisent une propriété du jumeau numérique ; sa lecture IEC est gardée comme contexte.
  - **Bornier d'une borne** (règles Borne) : le champ « Bornier » est une expression régulière sur le tag de la borne ; le groupe `strip` (ou le 1er groupe) donne son bornier. Ex. `\+ARM(?P<strip>[A-Z]\d+-\d+)-` sur `+ARMB05-0-15__1262` → `B05-0`. « Identifier depuis la maquette » propose alors le bornier, une fois, avec ses bornes, si aucun objet de la maquette n'est ce bornier.
  - **Bornier formé de plusieurs objets** : les objets reconnus « Bornier » avec le même code (ex. code = propriété `semantique.groupeAssemblage` = `B05-0` sur chacune de ses pièces) forment **un seul** bornier proposé, avec la liste de ses objets. Le champ « Bornier » d'une règle Borne peut aussi être une **propriété du jumeau numérique** (ex. `semantique.groupeAssemblage`) au lieu d'une expression sur le tag.
  - « Identifier depuis la maquette » liste aussi les objets électriques et mécaniques reconnus (rien n'est créé pour eux).
- Dans chaque domaine, règles appliquées dans l'ordre (↑ ↓ pour les ranger) : la première qui correspond l'emporte. Chaque règle dit :
  - **Reconnaître comme** : un type du domaine (ci-dessus) ; une règle « Composant » d'avant devient Électrique › Équipement ;
  - **Si le tag** commence par, finit par, contient (sans tenir compte de la casse) ou correspond à une **expression régulière** ;
  - **Code** : repris du tag (le mot qui porte le motif, ou le groupe nommé `code` / le 1er groupe d'une expression régulière : `^F_(?P<code>[A-Z]+\d+)` donne `=PU101` pour `F_PU101`) ou généré (mnémonique + numéro) ;
  - pour une fonction : un **mnémonique** (ex. `PU`) et, au choix, la **fonction de référence** du catalogue à prendre ;
  - un commentaire, repris dans la justification de la proposition, et une case pour désactiver la règle sans la supprimer.
- **Tester les règles** : sur des tags saisis (un par ligne) ou sur la maquette 3D d'un projet de l'environnement, avec les règles affichées, même pas encore enregistrées. Le tableau montre, pour chaque tag, **une ligne pour la localisation et une ligne pour la fonction** trouvées, chacune avec son code et une petite icône de note ; en passant dessus (ou en y allant au clavier), une bulle affiche la justification : la partie IEC 81346, la règle appliquée (son motif) et le code obtenu, suivis du commentaire de la règle — par exemple « IEC 81346 : partie +ARM16 → règle 1 (expression régulière « (?<=\+)[^\d]+ ») → +ARM — type d'armoire ». Les tags ignorés, les composants et les tags non reconnus gardent une seule ligne.

Les règles sont enregistrées avec la fiche (**Enregistrer**) et tracées au journal. Un projet sans environnement garde la lecture par défaut.

- **Proposer des règles…** (barre du haut) : à partir de la maquette d'un projet **synchronisée** avec ses autres données brutes (EtapX 3DInsight › Synchroniser les données brutes, par exemple un GLB et le fichier `.s3d` de SEE Electrical). On choisit le projet ; ses objets sont regroupés par type (armoire, goulotte, rail, plaque, presse-étoupe, borne, appareil…) et une règle est proposée par type, avec le nombre d'objets reconnus et des exemples. Les règles lisent les **propriétés synchronisées** : `sync.type` (le type), `sync.tag` (le repère, qui devient le code), `sync.attr.Location`, `sync.attr.Equipment`…, ainsi que **H2 Monté sur** = `sync.mounted_on`. Rien n'est enregistré : les règles cochées s'ajoutent à l'éditeur, à relire puis **Enregistrer** (ou **Annuler**). Une règle déjà présente n'est pas cochée. Les fils synchronisés ne reçoivent pas de règle (l'identification écarte les fils) ; leurs données (de / vers, couleur, section…) s'affichent dans EtapX 3DInsight.

### Localisation hiérarchique

Deux règles, en bas de **Règles › Modèle › Mise à jour du modèle** :

- **H1 Inclus dans** (localisations) : une localisation est incluse dans une autre (salle dans un bâtiment, armoire dans une salle). Lue dans une **propriété du jumeau numérique** de type parent (ex. `semantique.parent`, qui donne le code ou le nom de la localisation qui la contient) et / ou, à défaut, dans l'**arborescence de la maquette 3D** (la localisation au-dessus).
- **H2 Monté sur** (objets métier et localisations) : sur quoi un objet ou une localisation est monté (appareil sur un rail, rail sur une plaque, armoire sur un socle). Lu dans une propriété du jumeau numérique (ex. `semantique.support`, nom ou code du support) et / ou dans l'arborescence 3D (l'élément parent).
- Dans EtapX Model, l'analyse montre pour chaque localisation **Incluse dans** et pour chaque objet **Monté sur**, avec leur origine (propriété, arborescence 3D, à la main). Chaque lien se **corrige à la main** : le choix est enregistré aussitôt pour le projet et l'emporte sur les règles. Une boucle (A dans B dans A) n'est jamais gardée.

### Équipotentielles (Électrique)

Le bloc **Électrique › Équipotentielles** calcule les équipotentielles à partir des tags des fils et câbles de la maquette, comme EtapX Schematic le fait sur le schéma : les fils qui se touchent forment un potentiel, et un potentiel ne traverse jamais un appareil (les deux côtés d'un pôle sont deux potentiels).

- **Règles** (P1, P2… dans l'ordre ; un type sans règle garde sa règle par défaut) :
  - **Numéro de fil** : le groupe `(?P<num>…)` d'une expression (défaut : `FIL_1713…`, `W12…`) ;
  - **Extrémités** : une expression avec `(?P<from>…)` et `(?P<to>…)` (appareil:borne, éventuellement `+LOC/…` ; défaut : `…_vers_…`, `…_to_…`) ;
  - **Pont / shunt / peigne** : reconnaît l'objet ; ses extrémités (groupes from / to, sinon les règles Extrémités) sont reliées (défaut : PONT, SHUNT, JUMPER, PEIGNE) ;
  - **Nom du potentiel** : le nom donné au potentiel des fils reconnus (PE, L1, +24V…).
- **Toujours** : deux fils sur la même borne forment un seul potentiel.
- **Options** : même numéro de fil = même potentiel ; borne de bornier traversante (ses deux côtés `X1:5.A` / `X1:5.B` = un potentiel ; bornier = lettre IEC X ou objet classé Bornier).
- **Nom** : règle Nom, sinon nom reconnu dans les tags (PE, PEN, N, L1, L2, L3, 0V, +24V…), sinon numéro de fil majoritaire, sinon P001….
- **Anomalies** signalées, jamais corrigées : plusieurs numéros de fil dans un potentiel, fil avec moins de deux extrémités lues, appareil introuvable dans la maquette, terre de protection reliée à une phase / un neutre / une tension.
- **Tester les règles** affiche les équipotentielles trouvées (potentiel, fils, bornes ; icônes : anomalies et justification — pourquoi les fils sont ensemble : même borne, même numéro, pont, borne traversante). « Identifier depuis la maquette » les renvoie aussi. Rien n'est écrit dans le modèle électrique.

### Opérations de fabrication

**Gouvernance › Règles › Fabrication › Opérations de fabrication** : les opérations que l'atelier réalise pour les projets d'un environnement, en trois colonnes (Mécanique, Électrique, Assemblage). Choisissez l'environnement en haut (la fiche d'un environnement donne aussi un lien vers cette page).

- Tant que l'environnement n'a rien choisi, il utilise les **opérations par défaut** du catalogue (EtapX Catalog › Opérations).
- **×** enlève une opération de l'environnement ; **↑ ↓** changent l'ordre dans le métier.
- **+ Ajouter depuis le catalogue…** reprend une opération du catalogue (par défaut ou de l'organisation) qui n'est pas déjà prise.
- **+ Opération propre à l'environnement** ajoute une opération qui n'existe que pour cet environnement (✎ la renomme).
- **Revenir aux opérations par défaut** abandonne la liste propre.
- Les modifications sont envoyées avec **Enregistrer** et tracées au journal d'audit (Annuler revient à la liste enregistrée). Une opération supprimée du catalogue disparaît des environnements qui l'utilisaient.

## Utilisateurs

Une personne = une adresse e-mail (unique), avec **un rôle par environnement**. **+ Ajouter un environnement** dans la fiche ajoute une ligne environnement + rôle. Un compte peut être **désactivé** (il reste dans le journal) ou supprimé.

Règle : un environnement qui a des membres actifs garde **au moins un administrateur actif**. Pour retirer le dernier administrateur, nommez-en d'abord un autre.

La **Vue d'ensemble** montre votre compte, retrouvé par l'e-mail de votre identité (barre de titre) ; **Créer mon compte** le crée s'il n'existe pas.

## Projets

Un projet se range dans un environnement depuis **EtapX Manage**, dans sa fiche : champ **Environnement client**, avec la case **Appliquer aussi à ses sous-projets, à tous les niveaux** (enfants, petits-enfants…). Le changement est enregistré avec **Enregistrer** et tracé ici, projet par projet. La Vue d'ensemble compte les projets rangés ; la fiche d'un environnement liste les siens.

## Rôles et droits

Les rôles sont ceux de l'organisation : la section **Rôles et droits** montre la matrice des droits par module (**Aucun accès**, Lecture, Écriture, Administration, plus les annotations) ; cliquez sur un rôle pour ouvrir sa fiche.

- **+ Nouveau rôle** : un **ID** (identifiant technique : a-z, chiffres, - ou _, ex. `cableur`), un **Nom**, saisi dans la langue courante de l'interface (comme le nom des états et des transitions des cycles de vie ; le badge n/7 indique les langues déjà renseignées, les autres sont facultatives et affichent à défaut le nom anglais puis le français), une description, et ses droits — **Partir des droits de** recopie ceux d'un rôle existant, à ajuster ensuite. Les noms sont uniques dans chaque langue.
- L'**ID ne change plus** après la création : les adhésions et le journal y font référence. Le Nom, lui, se modifie librement sans rien impacter. Pour un autre ID, créez un autre rôle.
- Fiche d'un rôle : noms, description et droits se modifient puis s'envoient avec **Enregistrer** (même principe que les autres fiches, avec la même protection contre deux modifications simultanées).
- **Supprimer** : seulement si le rôle n'est attribué à personne.
- Cinq rôles de départ sont créés à la première ouverture : Administrateur, Responsable de projet, Ingénieur, Relecteur, Lecteur. Ils se renomment, se modifient ou se suppriment comme les autres, sauf **Administrateur** : rôle système, tous les droits, toujours présent (seuls ses noms et sa description changent). C'est lui que compte la règle « au moins un administrateur actif ».

Chaque création, modification ou suppression de rôle figure au journal d'audit.

## Référentiels

Ce sur quoi s'appuie le travail de l'organisation, compté : fonctions de référence et fonctions de l'utilisateur, références matériel, modèles de projets, règles DRC (avec la version du jeu de règles) et bibliothèques. Chaque référentiel se modifie dans son module : **Ouvrir EtapX Catalog**, **Ouvrir EtapX Manage**.

## Assistant IA

Le moteur (automatique, Claude, LiteLLM, hors ligne), le modèle, et si une clé ou un jeton est configuré, sans jamais l'afficher. **Modifier les réglages de l'assistant** ouvre les réglages dans le panneau de l'assistant d'EtapX Schematic.

Aujourd'hui ces réglages sont enregistrés sur le serveur, hors de la base de données. Pour le cloud, les clés iront dans un coffre de secrets par environnement.

## Journal d'audit

Chaque modification faite dans EtapX Admin : quand, qui, l'action (création, modification, suppression, rangement), l'objet, et le détail avant → après. Le filtre en haut limite le journal aux environnements, aux utilisateurs, aux rôles ou aux projets. Le journal ne se modifie pas.
