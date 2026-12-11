# EtapX Catalog

EtapX Catalog est un module de l'application, à côté de l'éditeur schématique EtapX Schematic. C'est la **bibliothèque de fonctions**, commune à tous les projets de la base :

- les **fonctions de référence** : les fonctions standard d'une installation électrique IEC, avec ou sans schéma ;
- les **schémas types** (vos fonctions) : variantes, schémas enregistrés depuis une sélection, exemples EtapX Catalog ;
- le **catalogue d'équipements** : le matériel des fabricants, par classe, avec ses caractéristiques (voir plus bas).

L'arbre fonctionnel (IEC 81346) est dans le module [EtapX Model](04c-entrepot-donnees).

## Ouvrir EtapX Catalog

Cliquez le nom du produit dans la barre de titre (**EtapX Schematic ▾**), puis choisissez **EtapX Catalog**. Le bandeau et l'éditeur laissent la place au catalogue, et la barre de titre affiche « Catalogue de fonctions électriques, assisté par l'IA. ». Pour revenir à l'éditeur, rouvrez le même menu et choisissez **EtapX Schematic**.

Le module utilisé en dernier est rouvert au prochain démarrage (mémorisé dans ce navigateur).

La barre de titre reste disponible dans les deux modules : **Documentation**, **Notifications**, **Paramètres** (roue dentée) et **Identité**.

## L'écran du catalogue

- **Panneau Fonctions** (à gauche par défaut) : quatre onglets — **Équipements** et **Opérations** sont décrits plus bas —, **Fonctions** (les fonctions de référence, fournies avec EtapX, en lecture seule) et **Schémas types** (vos variantes, vos schémas et les exemples), avec leur nombre ; puis la recherche, la case **Avec schéma uniquement** (onglet **Fonctions** seulement : les schémas types ont tous un schéma), **Toutes les familles** et les 12 familles. Le nombre affiché pour chaque famille dépend de l'onglet, de la case **Avec schéma uniquement** et de la recherche ; un second clic sur une famille la désélectionne. Ouvrir une fonction (lien, fonction rattachée…) affiche son onglet.
- Le panneau Fonctions est **ancrable**, comme la palette de symboles d'EtapX Schematic : glissez son en-tête pour le détacher (fenêtre flottante, redimensionnable par son coin) et déposez-le près du bord gauche ou droit du catalogue pour l'y ancrer ; **double-clic** sur l'en-tête ou bouton **⧉** : détacher / ancrer ; **▾** : replier / déplier. Ancré à droite, sa poignée l'élargit vers la gauche. La disposition est mémorisée dans ce navigateur.
- **Zone centrale** : les cartes des fonctions et le bouton de création : **Nouvelle fonction** dans l'onglet Fonctions, **Nouveau schéma type** dans l'onglet Schémas types (mêmes choix : variante, depuis une sélection, exemples).
- **Panneau de droite** : la fiche de la fonction sélectionnée, ses paramètres, l'aperçu, le **projet cible** à côté de **Insérer dans le projet** et, pour vos fonctions, la section **Modifier la fonction**.

La bibliothèque ne dépend pas du projet : le **projet cible**, choisi dans la fiche à côté du bouton **Insérer dans le projet** (par défaut celui ouvert dans l'éditeur), sert seulement à l'insertion. S'il n'y a aucun projet, créez-en ou importez-en un d'abord dans EtapX Schematic.

## Les fonctions de référence

Environ 80 fonctions standard, en 12 familles : arrivée et distribution, protections, mise à la terre et liaisons, moteurs et entraînements, éclairage, prises et circuits dédiés, chauffage-ventilation-climatisation, sécurité machine et des personnes, commande et signalisation, automatisme-mesure-communication, alimentations de secours, énergie et comptage.

Chaque fiche donne la description, la **classe IEC 81346-2** de l'objet principal (lettre Q, K, F, M, T…, indicative), les **composants types** et les **normes** concernées (IEC 60364, IEC 60204-1, IEC 60947…).

Chaque carte porte un badge :

- **Schéma disponible** : la fonction a un générateur et un formulaire de paramètres ;
- **Sans schéma** : la fonction est listée pour la classification ; vous pouvez lui rattacher votre propre schéma (voir plus bas).

| Fonction à schéma généré | Famille | Paramètres principaux |
|---|---|---|
| Démarrage direct | Moteurs | puissance, tension, nombre de départs, tension de commande, voyant, fonction, disposition |
| Inverseur de sens de marche | Moteurs | puissance, tension, nombre de départs, tension de commande, fonction, disposition |
| Démarrage étoile-triangle | Moteurs | puissance (4 à 55 kW), tension, tension de commande, temporisation, voyant, fonction |
| Moteur deux vitesses (Dahlander) | Moteurs | puissances petite / grande vitesse, tension, tension de commande, fonction |
| Variateur de fréquence | Moteurs | puissance, tension, contacteur de ligne, tension de commande, fonction |
| Moteur monophasé | Moteurs | puissance (0,09 à 3 kW), fonction |
| Pompe commandée par niveaux | Moteurs | puissance, tension, tension de commande, voyant, fonction |
| Arrivée générale | Arrivée | calibre, section |
| Transformateur de commande | Commande | primaire 400 / 230 V, secondaire 230 / 24 VAC, puissance (VA) |
| Alimentation 24 VDC | Commande | courant (A) |
| Circuit prises de courant 230 V | Prises | nombre de prises, calibre, titre |
| Prise triphasée | Prises | calibre, titre |
| Circuit d'éclairage | Éclairage | nombre de lampes, titre |
| Éclairage par télérupteur | Éclairage | nombre de boutons, nombre de lampes, titre |
| Chauffage avec thermostat | CVC | nombre de résistances, puissance, titre |
| Ventilation d'armoire | CVC | consigne du thermostat |
| Arrêt d'urgence | Sécurité | nombre d'arrêts d'urgence, tension de commande |
| Signalisation de défaut | Commande | tension de commande |
| Entrées TOR automate | Automatisme | nombre de voies, type de capteur, titre |
| Sorties TOR automate | Automatisme | nombre de voies, type de charge, titre |
| Électrovannes | Automatisme | nombre, tension (24 VDC / 230 VAC), titre |

**Disposition** (démarrage direct) : *2 folios par moteur*, ou *folios regroupés* (jusqu'à 4 moteurs sur un folio puissance commun avec une seule arrivée, et un folio de commande).

L'arrêt d'urgence est un schéma de principe : la fonction de sécurité réelle doit être conçue et validée (ISO 13849-1 / IEC 62061, IEC 60204-1), en général avec un module de sécurité certifié.

### Déductible du jumeau numérique

Chaque fonction de référence porte l'attribut **Déductible du jumeau** : peut-on savoir, à partir du jumeau numérique (la maquette 3D du projet), que cette fonction existe ?

| Valeur | Signification | Exemples |
|---|---|---|
| **Oui** (12) | Un objet de la maquette suffit : l'équipement ou les terminaux sont visibles. Puissance et calibre restent à préciser. | Transformateur HTA/BT, ASI, groupe CVC, borne de recharge, luminaires, prises |
| **Partiel** (26) | On voit la charge, pas la façon dont elle est alimentée ou commandée. | Une pompe, mais pas son démarrage (direct, étoile-triangle, variateur) ; des luminaires, mais pas leur commande ; un tableau, mais pas son arrivée ; arrêt d'urgence ou barrière immatérielle seulement si la machine est détaillée |
| **Non** (40) | Contenu d'un tableau ou circuit invisible dans un jumeau : il faut le tirer d'un schéma existant, d'une liste importée, du CCTP ou d'une déclaration. | Départs disjoncteur, différentiels, parafoudres, mise à la terre, commande, automatisme, comptage |

La carte de chaque fonction affiche une pastille **Oui / Partiel / Non** (survolez-la pour la raison), la fiche indique la raison, et la liste **Jumeau : toutes / déductibles / partielles / non déductibles**, sous la case **Avec schéma uniquement**, filtre les fonctions. Les variantes héritent de l'attribut de leur fonction de référence. « Schéma de distribution (unifilaire) » est noté **Non** : c'est un document, pas une fonction de l'installation.

Ce classement est un jugement d'ingénierie, indicatif : il est à confirmer par vos experts métier.

## Schémas types (mes fonctions)

L'onglet **Schémas types** regroupe ce que vous avez ajouté à la bibliothèque, pour tous les projets :

- **Ma variante** : une fonction à schéma généré, enregistrée avec votre nom, votre famille et vos valeurs par défaut ;
- **Mon schéma** : un morceau de schéma enregistré depuis une sélection dans EtapX Schematic ;
- **EtapX Catalog** : 43 fonctions tirées de projets d'exemple (arrivées, alimentations, arrêts d'urgence, modules d'automate, éclairages de l'habitat, tableaux domestiques, inverseur de sources, photovoltaïque…). Elles sont importées une seule fois, à la première ouverture du catalogue ; si vous en supprimez, **Nouvelle fonction › Importer « Exemples EtapX Catalog »** les rajoute.

### Créer une fonction

- **Variante** : sur une fonction à schéma généré, réglez les paramètres puis **Enregistrer comme variante…** ; donnez un nom, une famille et une description. Ou bien **Nouvelle fonction › Variante d'une fonction standard**.
- **Depuis une sélection** : dans EtapX Schematic, sélectionnez les éléments (rectangle de sélection ou Ctrl+clic), puis **Enregistrer comme fonction** dans l'Inspecteur. Les fils et renvois entre les éléments sélectionnés sont conservés, ainsi que les définitions des symboles. Choisissez la famille et, si vous voulez, la **fonction de référence** qu'elle réalise : elle apparaît alors aussi dans la fiche de cette fonction (**Mes fonctions rattachées**). Un lien **Voir dans EtapX Catalog** s'affiche dans la barre d'état.
  - **Fonction active** : si une fonction est ouverte dans EtapX Catalog quand vous revenez dans EtapX Schematic, la tuile l'indique (→ nom) et la fenêtre propose d'**enregistrer sous cette fonction** (choix par défaut) : une fonction standard ou une variante reçoit le schéma comme fonction rattachée (nom, famille et fonction de référence pré-remplis) ; un schéma type enregistré depuis une sélection voit son **schéma remplacé** (nom, famille et description inchangés). Choisissez **Nouvelle fonction** pour le formulaire libre. Fermer la fiche dans EtapX Catalog désactive la fonction active.

### Modifier ou supprimer

- **Modifier la fonction** (dans la fiche) : nom, famille, fonction de référence, classe IEC 81346-2, description, puis **Enregistrer**.
- Sur une variante, **Enregistrer ces valeurs** remplace ses valeurs par défaut par celles du formulaire.
- **Supprimer** retire la fonction de la bibliothèque. Les projets où elle a été insérée ne changent pas.

Les fonctions de référence ne se modifient pas : leur fiche porte le badge **Lecture seule**, et leurs **Paramètres pour l'insertion** servent seulement à l'aperçu et à l'insertion. Pour conserver des valeurs, enregistrez une variante.

## Catalogue d'équipements (onglet Équipements)

Le troisième onglet du panneau Fonctions, **Équipements**, est le catalogue du **matériel électrique des fabricants** : une fiche par référence fabricant, commune à tous les projets.

- **Classes** (colonne de gauche) : disjoncteur, disjoncteur moteur, différentiel, interrupteur-sectionneur, fusible, contacteur, relais, relais temporisé, relais thermique, variateur, démarreur progressif, alimentation, transformateur, automate / module d'E/S, bouton et commutateur, voyant, compteur, parafoudre, borne, prise / connecteur, câble, moteur, capteur, coffret / armoire, autre. Chaque classe porte sa lettre **IEC 81346-2** (indicative) et ses **caractéristiques** (par exemple pour un disjoncteur : courant assigné, pôles, courbe, pouvoir de coupure, tension, largeur en modules).
- **Liste** : fabricant, référence, désignation, classe et principales caractéristiques. La recherche du panneau porte sur la référence, la désignation, la description, l'EAN et les valeurs des caractéristiques ; la liste **Tous les fabricants** filtre par fabricant.
- **Fiche** (panneau de droite) : toutes les caractéristiques, l'EAN, les classes ETIM / ECLASS, le fournisseur, l'origine (saisie ou fichier importé) et le lien vers la fiche technique ; **Modifier** et **Supprimer**.
- **Nouvel équipement** : fabricant, référence, classe (ses caractéristiques s'affichent alors à remplir), désignation, description, autres caractéristiques libres (nom, valeur, unité), EAN, fournisseur, classes ETIM / ECLASS, cycle de vie (commercialisé / obsolète) et URL de la fiche technique. Un même couple fabricant + référence n'existe qu'une fois.

### Articles fabricants de la collection de symboles

**Import collection** lit les symboles d'**articles fabricants** de la collection de symboles installée avec l'application : dossier `BDD/elements` du projet (ou le dossier indiqué par la variable d'environnement `ELECTRA_QET_ELEMENTS`). Sont lus le dossier `10_electric/20_manufacturers_articles` (un sous-dossier par fabricant : Schneider Electric, Legrand, Hager, WAGO, WEG, Eaton, Phoenix Contact…) et les bibliothèques de fabricants (WEG) ; les symboles génériques ne sont pas des produits et sont ignorés.

Pour chaque symbole : le **fabricant** (champ « fabricant » du symbole, sinon le nom du dossier ; « SCHNEIDER » et « Schneider Electric » sont regroupés), la **référence** (champ « désignation » du symbole, sinon la référence lue dans le nom), la **désignation** (nom du symbole), la description et le commentaire (par exemple la plage de réglage « 2.5-4A » d'un GV2ME08). La classe est proposée d'après le nom, le dossier et le type du symbole. Un produit dessiné par plusieurs symboles (partie puissance, contacts auxiliaires) ne donne qu'un équipement. Chaque équipement garde le **chemin de son symbole** (affiché dans sa fiche).

Un aperçu précède l'import ; un nouvel import met à jour les références sans les dupliquer. Ces articles portent surtout une identification (fabricant, référence, désignation) : les caractéristiques techniques détaillées restent à compléter. **Licence** : les symboles de cette collection sont sous licence **CC-BY 3.0**, qui demande de citer leurs auteurs. Chaque équipement importé porte donc la mention de licence exigée, affichée dans sa fiche (**Source des données**). Un nouvel import l'ajoute aux équipements importés auparavant.

### Récupérer les références déjà utilisées dans les projets

**Récupérer depuis les projets…** (barre de l'onglet, ou bouton du catalogue vide) collecte les références fabricant déjà saisies sur les éléments de **tous les projets** (révision actuelle), de vos **fonctions** et des **exemples EtapX Catalog** : fabricant, référence, désignation, description, fournisseur, tensions et courants assignés. La classe est proposée d'après la désignation, puis d'après le commentaire et le **symbole** de l'élément (un symbole de disjoncteur donne « Disjoncteur », « GV2 » un disjoncteur moteur…) : vérifiez-la. Un aperçu indique, pour chaque référence, où elle a été trouvée ; **Importer** l'ajoute au catalogue (une référence déjà présente est mise à jour, jamais dupliquée). Une référence sans fabricant est rangée sous « (fabricant non renseigné) ».

### Importer les données des fabricants

**Importer…** lit un fichier de données produits que vous avez téléchargé depuis votre espace fabricant ou distributeur :

| Format | Contenu repris |
|---|---|
| CSV / texte, Excel (.xlsx) | une ligne par produit ; la **correspondance des colonnes** est proposée d'après les en-têtes (fabricant, référence, désignation, EAN…) et modifiable ; les autres colonnes deviennent des caractéristiques (« Courant (A) » donne l'unité A). Pour un classeur, la feuille la plus remplie est lue (au choix). |
| BMEcat XML (1.2 et 2005) | fabricant, référence, désignations, EAN, référence fournisseur, classe et caractéristiques ETIM ou ECLASS, fiche technique |
| ETIM xChange (JSON) | référence, GTIN, désignations (en français si disponibles), classe et caractéristiques ETIM. La lecture est tolérante : à valider sur les fichiers réels de vos fournisseurs. |

Un **aperçu** est toujours affiché avant l'import : format détecté, nombre de lignes, nouvelles références, mises à jour et lignes refusées, et les premières lignes. **Importer** ajoute les nouvelles références et met à jour celles déjà connues (même fabricant + référence) : les champs présents dans le fichier remplacent les anciens, les caractéristiques sont fusionnées. Quand le fichier ne donne pas de classe, une classe est **proposée** d'après la désignation ; une classe choisie à la main n'est jamais remplacée par une classe proposée.

Les fichiers ETIM et BMEcat désignent les caractéristiques par des **codes** (EF…, EC…, EV…). **Importer un dictionnaire de libellés** (CSV : code ; libellé), par exemple un export du modèle ETIM, affiche leurs noms.

**Ce qu'il est possible de récupérer chez les fabricants.** Les grands fabricants (Schneider Electric, Siemens, ABB, Legrand, Hager, Phoenix Contact, WAGO, Eaton…) publient leurs données produits dans des formats d'échange standards (ETIM, BMEcat, ECLASS, FAB-DIS en France), mais le plus souvent via des **espaces partenaires, des comptes distributeurs ou des plateformes de données sous contrat** ; les conditions d'utilisation varient et encadrent souvent la réutilisation. EtapX ne télécharge donc rien automatiquement et ne collecte pas les sites des fabricants : vous importez les fichiers obtenus avec votre propre compte. Le modèle de classification **ETIM** est librement téléchargeable (licence ODC-BY, attribution requise) ; **ECLASS** est sous licence payante. Faites vérifier par votre service juridique les conditions de réutilisation propres à chaque source.

### Affecter un équipement à un élément (EtapX Schematic)

Dans l'Inspecteur d'un élément, la section **Matériel** indique l'équipement affecté (fabricant, référence, désignation ; « Équipement du catalogue » s'il vient du catalogue). **Choisir dans le catalogue…** ouvre la recherche (texte et classe) ; **Affecter** écrit sur l'élément le fabricant, la référence fabricant, la désignation, la description, le fournisseur, la catégorie et, si le catalogue les connaît, les tensions et courants assignés — en une seule révision, annulable. La nomenclature du projet reprend ces informations.

## Opérations de fabrication (onglet Opérations)

Ce que fait l'atelier pour construire une armoire, classé par métier : **Mécanique** (enveloppe, plaque de montage, rails, goulottes, jeu de barres, ventilation), **Électrique** (préparation des fils, sertissage, câblage puissance et commande, raccordements, repérage, essais) et **Assemblage** (kit, montage des appareils et des borniers, étiquetage, contrôle final, dossier, expédition).

- **Opérations par défaut** : une trentaine d'opérations fournies avec EtapX, pour ne pas partir de zéro. Elles sont en lecture seule ; **Créer une opération à partir de celle-ci** en fait une copie modifiable. Les essais cités (isolement, essai diélectrique…) sont les vérifications usuelles ; leur contenu exact relève de la norme applicable (IEC 61439-1 pour les ensembles).
- **Opérations de l'organisation** : **Nouvelle opération** (nom, métier, description). Dans la fiche, **Modifier** change le nom, le métier ou la description ; **Supprimer** la retire du catalogue après confirmation. Les environnements qui l'utilisaient ne la montrent plus ; le message les nomme.
- Le panneau de gauche filtre par métier ; la recherche porte sur le nom et la description.

Chaque environnement client choisit ensuite ses opérations dans **EtapX Admin › Règles › Fabrication › Opérations de fabrication** (lien en bas de la fiche).

## Aperçu et insertion d'une fonction

1. Cliquez une carte : le panneau de droite affiche sa fiche et, pour une fonction avec schéma, son **Aperçu** : les folios qu'elle produirait, générés sans rien changer au projet cible (clic = agrandir), avec le résumé et les notes de dimensionnement.
2. Réglez les **paramètres** : l'aperçu se met à jour automatiquement (**Valeurs par défaut** les remet à zéro).
3. **Insérer dans le projet** ajoute la fonction au projet cible en une seule révision, après contrôle DRC. Si le DRC trouve des erreurs, rien n'est inséré et les erreurs sont affichées ; les avertissements sont signalés après l'insertion.
4. **Ouvrir dans EtapX Schematic** revient à l'éditeur sur le premier folio créé.

Les repères (Q, KM, F, M…) sont attribués à la suite de ceux déjà utilisés dans le projet. Un schéma enregistré est posé sur un nouveau folio, à ses positions d'origine ; un repère déjà pris reçoit le suivant libre.

## Traçabilité et annulation

Une fonction insérée passe par le même circuit que toute autre modification : commande structurée, contrôle DRC, puis révision. Elle apparaît dans l'**Historique** de l'éditeur et s'annule comme n'importe quelle modification.

Les valeurs de dimensionnement (calibres, sections, réglages) sont indicatives et restent à vérifier par l'ingénieur.

## Thème, langue et préférences

La roue dentée **Paramètres** de la barre de titre ouvre les préférences dans les deux modules :

- **Thème** : Clair, Sombre ou Charte etap ; le catalogue suit le thème choisi.
- **Langue** : français, anglais, allemand, espagnol, italien, japonais, chinois ; le catalogue suit la langue (les textes non encore traduits s'affichent en anglais).

L'affichage du bandeau, l'aspect des jonctions et la réinitialisation des panneaux ne concernent que l'éditeur : ces réglages sont masqués dans EtapX Catalog.

## Avec l'assistant IA

L'assistant IA de l'éditeur peut générer les mêmes circuits types à partir d'une demande en langage courant, par exemple : « Ajoute un démarrage étoile-triangle pour un ventilateur de 22 kW ». Voir [Assistant IA](05-assistant-ia).
