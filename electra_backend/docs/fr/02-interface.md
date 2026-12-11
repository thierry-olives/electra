# L'interface

## Modules : EtapX Schematic et EtapX Catalog

Le nom du produit dans la barre de titre (**EtapX Schematic ▾**) est un sélecteur de module. Un clic ouvre le menu des modules :

- **EtapX Manage** : la gestion des projets — tableau de bord de tous les projets, création et import de projets, fiche projet, versions, tâches, jalons, livrables et historique des modifications (voir [EtapX Manage](04e-gestion)).
- **EtapX Schematic** : l'éditeur schématique (bandeau, folios, symboles, câblage).
- **EtapX Catalog** : la bibliothèque de fonctions (fonctions standard IEC, vos fonctions, exemples EtapX Catalog). Le bandeau et l'éditeur laissent la place au catalogue (voir [EtapX Catalog](04b-catalogue)).
- **EtapX Model** : les données des projets, à commencer par l'arbre fonctionnel IEC 81346. La barre de titre et ses menus restent ; le bandeau et l'éditeur laissent la place aux vues de données (voir [EtapX Model](04c-entrepot-donnees)).
- **EtapX 3DInsight** : analyse et compréhension d'une implantation 3D, assistée par IA — module d'analyse des implantations 3D et d'identification automatique des équipements industriels. Il importe les maquettes 3D au format GLB et les affiche en 3D avec leur arborescence ; l'identification automatique n'est pas encore disponible (voir [EtapX 3DInsight](04d-3dinsight)).
- **EtapX Manufacturing** : la préparation de la fabrication des armoires — nomenclature de fabrication, liste de câblage (embouts, longueurs), étiquettes et ordres de fabrication, par localisation (+). Lu dans le schéma, sans le modifier (voir [EtapX Manufacturing](04f-fabrication)).
- **EtapX Admin** : les réglages de l'organisation — environnements clients, utilisateurs et rôles, rangement des projets, référentiels, assistant IA, journal d'audit (voir [EtapX Admin](04j-admin)).

Le module utilisé en dernier est rouvert au prochain démarrage (mémorisé dans ce navigateur).

Quand on arrive dans EtapX Schematic depuis un autre module (par exemple **Ouvrir dans EtapX Schematic** dans EtapX Manage), un bouton **‹ nom du module** apparaît à droite du sélecteur : il ramène à ce module, là où on l'avait laissé.

## Le bandeau

Le bandeau regroupe les commandes principales : Nouveau projet, Importer, Annuler / Rétablir, les modes d'édition (Sélection, Symbole, Connecter, Auto-connexion, Texte, Forme), le zoom, la DRC, la Nomenclature, l'Historique, les exports et l'impression.

Le bouton **Documentation** ouvre cette documentation. La roue dentée **Paramètres** de la barre de titre ouvre les préférences. Le bouton **Annotations** (bulle) ouvre les annotations du projet courant, dans tous les modules (voir [Annotations](04h-annotations)).

La **cloche** ouvre les notifications (messages de l'application de la session ; les avertissements et erreurs allument le compteur). Comme le panneau Annotations, c'est une fenêtre flottante : glissez son en-tête pour la déplacer, tirez le coin en bas à droite pour la redimensionner, double-cliquez sur l'en-tête pour la remettre sous la cloche. Elle reste ouverte pendant que vous travaillez ; × ou Échap la ferme. Position et taille sont retenues par le navigateur.

## Préférences d'affichage (thème, langue)

Pour changer de thème, de langue ou de mode d'affichage du bandeau, cliquez la roue dentée **Paramètres** dans la barre de titre. Elle est disponible dans EtapX Schematic comme dans EtapX Catalog :

- **Affichage du bandeau** : Texte, Icônes + texte, ou Icônes seules. En mode Icônes, chaque bouton garde une infobulle. (EtapX Schematic uniquement.)
- **Thème** : Clair, Sombre, ou Charte etap (fond noir, cartes anthracite, accents rouge etap, colonnes séparées par un liseré rouge).
- **Langue** : français, anglais, allemand, espagnol, italien, japonais, chinois (chaque langue avec son drapeau). Les noms des symboles de la palette et les textes du catalogue suivent la langue.
- **Réinitialiser la disposition des panneaux** : remet les panneaux et les largeurs de colonnes par défaut. (EtapX Schematic uniquement.)

Ces préférences sont mémorisées dans votre navigateur.

## Panneaux dockables

L'**Explorateur**, la **Palette de symboles** et les **Composants du folio** sont des panneaux :

- **Déplacer** : glissez l'en-tête du panneau. Il suit la souris et peut être déposé dans la colonne de gauche, dans une **deuxième colonne à gauche** (une bande en pointillés apparaît pendant le glisser), dans la colonne de droite, ou n'importe où sur l'écran pour en faire une fenêtre flottante.
- **Réordonner** : redéposez un panneau dans sa colonne ; une ligne colorée montre la position d'insertion.
- **Ancrer / détacher** : double-cliquez l'en-tête ou utilisez le bouton ⧉.
- **Replier** : bouton ▾.
- Une fenêtre flottante se redimensionne par son coin inférieur droit.

## Colonnes redimensionnables

Glissez la limite entre une colonne et le schéma pour changer sa largeur ; double-cliquez-la pour revenir à la largeur par défaut. L'onglet Assistant IA garde sa propre largeur.

## Panneau de droite

Onglets : **Assistant IA**, **Inspecteur** (propriétés de l'élément ou du fil sélectionné), **DRC**, **Nomenclature**, **Historique** et le dernier onglet, celui des **fonctions avancées** ( renvois, câblage, borniers, potentiels, cartouche, recherche, numérotation).
