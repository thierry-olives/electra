# EtapX Manufacturing

EtapX Manufacturing prépare la fabrication des armoires d'un projet : nomenclature de fabrication, liste de câblage, étiquettes et ordres de fabrication. Toutes les données viennent du schéma (la dernière révision du projet) et sont regroupées par **localisation (+)**, en général une armoire. Le module ne modifie jamais le schéma : les corrections se font dans EtapX Schematic.

## Ouvrir EtapX Manufacturing

Cliquez sur le nom du produit dans la barre de titre (**EtapX Schematic ▾**) puis choisissez **EtapX Manufacturing**. La barre de titre et ses menus restent ; le bandeau et l'éditeur laissent la place aux vues de fabrication.

- **Colonne de gauche** : le **projet**, la liste des **vues** et les **localisations** (avec le nombre d'appareils et de fils). Choisir une localisation filtre toutes les vues ; **Toutes** les affiche toutes.
- **Zone centrale** : la vue choisie, avec ses totaux en haut et le bouton **Exporter CSV**.
- **Assistant etap** à droite, comme dans les autres modules.

La localisation d'un appareil est la sienne, sinon celle de son folio (champ « localisation » du cartouche). Les appareils sans localisation sont regroupés sous **(sans localisation)**.

## Nomenclature de fabrication

Une ligne par article et par localisation : quantité, fabricant, référence, désignation, fournisseur et repères des appareils concernés.

- Les quantités sont additionnées (champ « quantité » de l'appareil, 1 par défaut). Les articles auxiliaires 1 à 4 d'un appareil comptent comme des lignes à part.
- Les appareils exclus de la nomenclature, les renvois de folio et les contacts esclaves ne sont pas comptés.
- Un point orange signale une ligne **sans référence fabricant** : elle ne peut pas être commandée telle quelle. Complétez la référence dans EtapX Schematic ou choisissez un article dans EtapX Catalog.

## Liste de câblage

Fil par fil : numéro, origine (appareil:borne), destination, section, couleur, câble et folio.

- **Embouts** : pour chaque extrémité, la taille de l'embout d'après la section (ex. `1.5 mm²`). Quand deux fils arrivent sur la même borne, l'embout est **double** (`2 x 1.5 mm²`). Le total des embouts par taille est affiché en haut.
- **Longueur** : indiquez une longueur par défaut pour la localisation (champ **Longueur par défaut (m)**). Elle s'applique aux fils qui restent dans la localisation ; le total de fil à couper est affiché.
- Un fil dont les deux extrémités sont dans deux localisations différentes est signalé **sort de l'armoire** : il passe par un bornier ou un câble.
- Les fils sans numéro ou sans section sont comptés en haut de la vue : numérotez-les dans EtapX Schematic (numérotation automatique des conducteurs) avant de lancer la fabrication.

## Étiquettes

Les repères à imprimer, par localisation :

- **Fils** : un repère par extrémité de fil numéroté (deux par fil) ;
- **Bornes** : un repère par borne de bornier (ex. `XE:2`) ;
- **Appareils** : un repère par appareil. L'option **Préfixer par la localisation** donne `+CAB1-K1` au lieu de `K1`.

Cochez les types voulus. **Imprimer** ouvre une planche d'étiquettes ; **Exporter CSV** donne une ligne par étiquette (type, localisation, texte), au format attendu par les logiciels d'imprimantes d'étiquettes.

## Ordres de fabrication

Un ordre de fabrication (OF) par armoire ou localisation, numéroté automatiquement (`OF-0001`, `OF-0002`…).

- **+ Ordre de fabrication** : choisissez la localisation, puis renseignez le titre, le responsable, l'échéance et un commentaire.
- **Étapes** : montage mécanique, câblage, repérage et contrôle par défaut. Cochez-les au fur et à mesure : l'avancement (%) se met à jour.
- Les **opérations de fabrication** de l'environnement du projet (EtapX Catalog › Opérations, choisies dans EtapX Admin) sont lisibles par `GET /manufacturing/projects/{id}/operations` ; elles ne remplacent pas encore ces étapes.
- **Statut** : à faire, en cours ou contrôlé. Chaque changement de statut est tracé dans l'historique de l'ordre.
- La fiche d'un ordre affiche ce qu'il couvre : lignes de nomenclature, fils et étiquettes de sa localisation.
- **Schéma modifié** : l'ordre retient la révision du schéma au moment de sa création. Si le projet change ensuite, un badge le signale. Vérifiez les changements puis cliquez sur **Prendre en compte la révision** ; le badge disparaît.
- **Supprimer** retire l'ordre après confirmation. Le schéma n'est pas touché.

## Assistant IA

L'assistant etap lit les vues du module : il peut répondre à « combien d'embouts doubles pour +CAB1 ? » ou « quelles lignes n'ont pas de référence ? ». Il explique et propose ; les corrections du schéma se font dans EtapX Schematic et passent par l'historique des révisions.
