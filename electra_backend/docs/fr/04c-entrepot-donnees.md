# EtapX Model

EtapX Model est le module des **données des projets** : fonctions (=), localisations (+) et arbre fonctionnel. Son interface est celle d'EtapX Catalog.

## Fonction ou localisation ?

La norme IEC 81346 décrit chaque appareil sous des **aspects indépendants** :

| Préfixe | Aspect | Question | Exemples |
|---|---|---|---|
| `=` | **Fonction** | À quoi sert l'appareil ? | `=POMPAGE`, `=REFROID`, `=ECLAIRAGE` |
| `+` | **Localisation** | Où est-il monté ? | `+TGBT`, `+CAB1`, `+SALLE-UPS` |
| `-` | Produit | Qu'est-ce que c'est ? | `-K1`, `-Q1` |

`=POMPAGE+CAB1-K1` se lit : le contacteur K1 de la fonction « pompage », monté dans l'armoire CAB1.

- Une **armoire, une salle ou un bâtiment est toujours une localisation (+)**, jamais une fonction.
- Une fonction peut avoir des appareils dans plusieurs localisations, et une localisation peut contenir des appareils de plusieurs fonctions. Les deux listes sont donc indépendantes.
- Dans les fichiers de projet `.qet`, la fonction est enregistrée dans le champ « Installation » des éléments et des cartouches.

## Ouvrir EtapX Model

Cliquez sur le nom du produit dans la barre de titre (**EtapX Schematic ▾**) puis choisissez **EtapX Model**. Le module, l'onglet et la disposition utilisés en dernier sont rouverts au prochain démarrage.

- **Panneau de gauche** (« Données du projet »). Comme le panneau des fonctions d'EtapX Catalog, il se replie (▾), se détache (⧉ ou double-clic sur son titre) et s'ancre à gauche ou à droite par glisser-déposer. Il contient :
  - le **projet**, choisi dans le même explorateur que dans EtapX 3DInsight (▣ projet schématique, ○ projet non schématique, sous-projets sous leur parent) ;
    - Un projet qui a des sous-projets est **replié par défaut** et se **déplie / plie** : cliquez sur le triangle (›) devant son nom, sans le choisir, ou utilisez → / ← au clavier. Replié, il affiche le nombre de projets masqués (+6). Les boutons en haut de la liste **déplient tout** ou **plient tout**.
    - Les projets dépliés sont mémorisés dans ce navigateur et valent pour tous les sélecteurs de projet. À l'ouverture de la liste, les parents du projet courant se déplient pour qu'il reste visible, et le filtre montre toutes les correspondances, même dans un projet replié.
  - trois **onglets** : **Fonctions**, **Localisations** et **Arbre** ;
  - la recherche ;
  - les catégories de l'onglet.
- **Zone centrale** : les fiches (cartes), le bouton **Nouvelle fonction** / **Nouvelle localisation** et la scène 3D du projet.
- **Panneau de droite**, à onglets comme celui d'EtapX Schematic :
  - **Inspecteur** : la fiche de la fonction ou de la localisation sélectionnée. Il s'ouvre dès que vous cliquez une carte.
  - **etap AI assistant** : l'assistant (voir plus bas), aussi ouvert par le bouton **etap AI assistant** en haut de la page.
  - × ferme le panneau. Les colonnes se redimensionnent (double-clic pour rétablir).

## Fonctions et localisations

- **Origine** : chaque carte (et l'inspecteur) indique d'où vient la fonction ou la localisation : **Schéma** (le code est porté par des appareils ou des cartouches de folio), **Digital twin** (identifiée depuis le jumeau numérique : la scène 3D du projet), **Création** (créée à la main ici), **Assistant IA** (proposition de l'etap AI assistant validée) ou **Autre** (origine non enregistrée : créée avant le 10/11/2026, par une annotation ou un import). Une même fiche peut en avoir plusieurs, par exemple Schéma et Digital twin. Pour les fiches antérieures, une fonction issue d'une proposition 3D ou une localisation associée à un objet 3D compte comme Digital twin.
- **Projets inclus** : sous le message, une ligne par projet de la vue (sous-projets en retrait) : son nom, sa scène 3D (ou « Aucune scène 3D »), ce qu'il contient (appareils, fonctions, localisations — seulement ce qui existe, sinon « Vide »), et les boutons **Identifier** (s'il a sa propre scène) et **Ouvrir** (sous-projet). Si des appareils existent sans fonction ni localisation, un message le précise, aussi dans l'onglet Arbre.
- **Chargement** : un indicateur s'affiche pendant le chargement. Si le projet et ses sous-projets n'ont aucune fonction ni localisation, le message **Aucune fonction ni localisation** l'indique en une phrase, suivi des actions qui remplissent les listes : **Interprétation de la maquette numérique** (celle du projet, sinon celle du premier sous-projet qui en a une), **Nouvelle fonction** / **Nouvelle localisation** et **etap AI assistant** (ouvre l'assistant). Une erreur de chargement s'affiche comme telle, avec **Réessayer**, au lieu d'une liste vide.
- **Projet et sous-projets** : un projet affiche ses propres fonctions et localisations, et celles de tous ses sous-projets, à toute profondeur (par exemple un projet data center non schématique, son jumeau numérique et son projet schématique). Le sous-titre indique le nombre de sous-projets inclus.
  - Un même code présent dans plusieurs projets n'apparaît qu'une fois. L'inspecteur liste les projets qui l'utilisent, avec leurs appareils et folios.
  - Une fonction ou une localisation définie seulement dans un sous-projet porte le badge **Sous-projet : …** et une bordure en pointillés. Elle se modifie et se supprime aussi d'ici (✏️ / 🗑, sélection multiple) : l'action s'applique au sous-projet qui la contient, après une confirmation qui le nomme. **Ouvrir le sous-projet** y mène.
  - Catégories **Ce projet** et une catégorie par sous-projet. La recherche trouve aussi le nom du sous-projet.
  - L'onglet Arbre ajoute l'arbre des sous-projets schématiques. Un clic sur un appareil ouvre son projet dans EtapX Schematic.
  - Sans scène 3D propre, le bandeau indique les scènes des sous-projets, et **Ouvrir dans 3DInsight** ouvre la scène du projet de chaque objet.
- **Rechercher** : le champ de recherche du panneau cherche à la fois les fonctions et les localisations. Il compare le code, le libellé, la description, l'objet 3D, la fonction de référence et les codes liés (une localisation est trouvée par les fonctions qu'elle contient). Les accents et les majuscules sont ignorés, et tous les mots tapés doivent être présents.
  - Les mots trouvés sont surlignés sur les cartes. Chaque onglet affiche son nombre de résultats (par exemple 1/3).
  - Si les résultats sont dans l'autre onglet, un lien **Afficher** y mène.
  - **/** place le curseur dans la recherche, **Entrée** ouvre le premier résultat dans l'inspecteur et **Échap** (ou ×) efface la recherche.
- **Onglets Fonctions et Localisations**. Ils listent les codes utilisés dans le schéma (par les appareils ou les cartouches des folios) et ceux créés ici. Catégories :
  - toutes ;
  - utilisées dans le schéma ;
  - sans appareil ;
  - visibles dans la scène 3D ;
  - puis une catégorie par code de l'autre aspect : « Présentes dans +CAB1 » pour les fonctions, « Contenant =POMPAGE » pour les localisations.
- Chaque carte affiche :
  - le code ;
  - le libellé ;
  - le nombre d'appareils ;
  - les codes de l'autre aspect ;
  - la mention **Sans fiche** si le code est utilisé dans le schéma sans avoir encore de fiche ;
  - le badge **3D** s'il est visible dans la scène.
- La fiche d'une fonction liste les **localisations où elle a des appareils**. Celle d'une localisation liste les **fonctions présentes**, avec le nombre d'appareils. Un clic ouvre la fiche correspondante.
- **Créer** : **Nouvelle fonction** ou **Nouvelle localisation** ouvre une fenêtre qui rappelle la définition, puis demande le code, le libellé et la description.
- **Modifier** : bouton **Modifier** en haut de l'inspecteur, ou crayon d'une carte (au survol). Une fenêtre donne le code, le libellé, la description, l'objet de la scène 3D et, pour une fonction, la **fonction de référence** (aucune = spécifique au projet ; les fonctions proposées par la scène 3D sont en tête). Cliquez ensuite sur **Enregistrer**.
  - Le libellé, la description, l'objet 3D et la fonction de référence ne touchent pas au schéma. Une fonction de référence choisie est reprise telle quelle : son nom et sa description remplacent le libellé et la description.
  - **Renommer** un code met à jour les appareils et cartouches qui l'utilisent. Une localisation est renommée pour toutes les fonctions, et les fonctions des appareils ne changent pas. Une fenêtre indique le nombre d'appareils et de folios concernés et demande confirmation. La modification passe par l'outil `rename_function_location` : une révision tracée, annulable dans EtapX Schematic.
- **Supprimer** : bouton **Supprimer** de l'inspecteur, ou corbeille d'une carte :
  - un code sans appareil est supprimé après confirmation, avec sa fiche (objet 3D et proposition compris) ;
  - un code encore utilisé demande un autre code du même aspect pour réaffecter ses appareils et folios, et sa fiche est fusionnée dans la cible.
- **Supprimer une sélection** : cochez des cartes (case en haut à gauche, ou Ctrl+clic), dans l'onglet Fonctions comme dans l'onglet Localisations. La sélection est conservée d'un onglet à l'autre. La barre de sélection indique le nombre de fonctions et de localisations cochées et propose **Tout sélectionner** (les cartes affichées), **Désélectionner** et **Supprimer la sélection**. La fenêtre de confirmation liste les éléments :
  - ceux sans appareil ni folio sont supprimés avec leur fiche ;
  - pour ceux encore utilisés, choisissez, par aspect, une fonction ou une localisation hors sélection vers laquelle réaffecter leurs appareils (une révision par code, annulable), ou **Ne pas les supprimer**.

Les fiches de localisations créées sous une installation par une version précédente sont converties au démarrage en localisations indépendantes. Une même localisation présente sous plusieurs installations est fusionnée en une seule.

## Scène 3D

Aucun fichier GLB n'est à choisir. La scène 3D est le modèle d'EtapX 3DInsight associé au projet, ou à défaut celui de son projet parent (sous-projets d'EtapX Manage). Le bandeau au-dessus des cartes l'indique. Si aucun modèle n'est associé, associez un `.glb` au projet dans EtapX 3DInsight.

- Chaque fonction et chaque localisation est montrée sur l'**objet de la scène** qui porte son nom. Il est trouvé automatiquement :
  1. un objet nommé comme le code ou le libellé ;
  2. sinon, un objet dont le nom contient le code, comme `=A1+CAB1 Armoire` pour `+CAB1`. Cet objet est l'armoire : il ne sert pas pour la fonction `=A1`.
- Vous pouvez choisir un autre objet dans **Modifier**, champ **Objet de la scène 3D**.
- **Ouvrir dans 3DInsight** (fiche, ou badge **3D** des cartes et de l'arbre) affiche la scène, avec l'objet sélectionné et cadré.

## Identifier les fonctions depuis la scène 3D

Le bouton **Interprétation de la maquette numérique** (sous le projet et son environnement, quel que soit l'onglet, quand le projet a une scène 3D) analyse les objets de la scène : leurs noms et leur arborescence. L'analyse suit des règles fixes : le même fichier donne toujours le même résultat. Rien n'est créé avant votre validation.

- **Localisations (+)** : un bâtiment, une salle, une zone, une armoire, un coffret ou un tableau (« Atelier », « TGBT », « Armoire 2 »), ou un nom qui contient `+CODE`. Plusieurs objets qui donnent le **même code** forment **une seule localisation** : avec une règle qui lit « +ARM491A01__64 », « +ARM420A03__107 »… comme `+ARM`, la fenêtre propose une fois `+ARM` (libellé « ARM ») et indique les objets 3D concernés. Le signe `+` est le préfixe IEC 81346 des localisations : il fait partie du code, pas du libellé.
- **Fonctions (=)** : un équipement reconnu par un mot-clé (pompe, onduleur, éclairage, borne de recharge, transformateur…), ou un nom qui contient `=CODE`. Les objets placés sous une fonction sont ses composants. Par exemple, le moteur d'un skid de pompe renforce les correspondances possibles.
- **Langue** : le libellé d'une localisation créée est dans la langue de l'interface. Un nom déjà dans cette langue est gardé tel quel. Sinon, le type de lieu est traduit et les repères sont conservés : en anglais, « Salle électrique 2 » devient « Electrical room 2 » (code `+ELECTRICAL-ROOM-2`). Les mots qui ne peuvent pas être traduits restent entre parenthèses avec le nom d'origine. Un sigle comme `TGBT` reste le code, et les codes restent en lettres latines (anglais pour le japonais et le chinois).
- **Câbles et fils ignorés** : un câble, un fil, une filerie ou un chemin de câbles (« Chemins de câbles », « CHEMIN_UPS_A_SEG0 », « Câble TGBT A - TD critique A »…) n'est jamais une fonction ni une localisation, pas plus que les objets placés dessous, même si son nom porte des désignations (« FIL_1713_+ARMX/…_vers_+ARMX/… ») ou si une règle d'analyse des tags de l'organisation le désignerait. Les noms collés, numérotés ou en majuscules sont reconnus (« WireRun_12 », « FIL_12 »), ainsi que les types et sections de câble (« H07V-K 2,5 mm² », « U1000 R2V »). La fenêtre d'identification les range dans les domaines **Électrique** (câbles, fils) et **Mécanique** (chemins de câbles).
- **Localisation d'une fonction** : la localisation la plus proche parmi les objets parents, sinon celle dont le volume contient l'objet.

Chaque fonction est comparée aux **fonctions de référence** d'EtapX Catalog :

| Résultat | Marque | Ce qui est créé |
|---|---|---|
| Une fonction de référence correspond avec certitude (85 % ou plus) | **Référence** | La fonction de référence, telle quelle : son nom et sa description |
| Aucune correspondance certaine | **Spécifique projet** | Une fonction propre au projet, nommée d'après l'objet |

La fenêtre liste **tous les objets identifiés, par domaine**, chacun avec son objet 3D, sa fonction ou sa localisation, et sa **justification** (règle ou mot-clé qui l'a reconnu) :

- **Système** : les localisations (+) et les fonctions (=). Ce sont elles qui sont créées ou complétées dans le modèle. Vous pouvez modifier leur code. Si une fonction cochée a une nouvelle localisation, celle-ci est créée en même temps. Un élément qui existe déjà est complété : son objet 3D et sa proposition sont ajoutés.
- **Électrique** : équipements, borniers, connecteurs, câbles, fils, regroupés par type.
- **Mécanique** : rails, plaques de montage, chemins de câbles et goulottes, accessoires.

Les objets électriques et mécaniques viennent des règles d'analyse des tags de l'environnement (EtapX Admin, numéro de règle E1, M1…) ou des règles par défaut. Les valider **enregistre leur classification** (ils apparaissent ensuite « Déjà validé ») ; rien n'est créé dans le modèle électrique.

**La sélection proposée** : les éléments nouveaux sont cochés ; ceux qui existent déjà ou sont validés ne le sont pas. Pour ajuster la sélection :

- **Tout sélectionner**, **Tout désélectionner**, **Sélection proposée** (revenir à la proposition) ;
- la case d'un **domaine** ou d'un **groupe** coche ou décoche tous ses éléments visibles (elle est partielle quand une partie seulement est cochée) ; le titre d'un groupe le plie ou le déplie (les groupes de plus de 150 éléments sont pliés à l'ouverture) ;
- un clic sur une ligne la coche ou la décoche ; **Maj+clic** coche ou décoche toute la plage depuis la ligne précédente ;
- le **filtre** (code, nom, objet 3D, règle, justification, et titres des groupes et des domaines : « Localisations » affiche tout le groupe) et **Masquer les éléments existants ou validés** (avec le nombre d'éléments masqués, grisé quand tout est nouveau) limitent la liste ; le compteur indique alors le nombre d'éléments affichés. Les boutons et les cases de groupe n'agissent que sur les éléments visibles ; la validation prend tous les éléments cochés, même masqués.

**Associer à** : pour une localisation ou une fonction du domaine Système, la liste **Associer à** propose les autres codes connus : ceux qui **existent dans le projet** et les **autres propositions de cette analyse**, ou **Autre code…** pour en saisir un. Par exemple, `+ARMBPC` (13 objets 3D) peut être associé à `+ARM_BPC` : la ligne est cochée et marquée « Associée à +ARM_BPC : sera validé ». À la validation, les objets 3D rejoignent `+ARM_BPC` (créée si besoin, ou complétée) et aucune fiche `+ARMBPC` n'est créée. Le choix est **retenu** : les identifications suivantes proposent directement `+ARM_BPC` pour ces objets, avec la mention « Choix précédent : +ARMBPC → +ARM_BPC ». **Revenir à la proposition de l'analyse** l'annule.

Le compteur indique le nombre d'éléments sélectionnés, et le bouton **Valider la sélection (N)** applique le tout.

Chaque élément créé est **associé à son objet 3D**. Une fonction et sa localisation apparaissent l'une dans l'autre avec la mention « prévue (scène 3D) », jusqu'à ce que des appareils les utilisent.

La **proposition** reste dans l'inspecteur de la fonction (section *Proposition (scène 3D)*). Elle contient la justification et les fonctions de référence qui peuvent correspondre, avec leur score.

- **Choisir** prend la fonction de référence telle quelle : la fonction devient **Référence**, et son libellé et sa description sont remplacés.
- **Aucune : spécifique au projet** annule ce choix.

Les catégories **Fonctions de référence** et **Spécifiques au projet** filtrent les cartes.

L'assistant le fait aussi : « Identifie les fonctions et localisations de la scène 3D ». Il liste ce qu'il a trouvé et prépare une proposition, appliquée seulement quand vous cliquez sur **Appliquer**.

### Liste des objets (onglet Arbre)

La vue **Liste des objets** de l'onglet **Arbre** (troisième bouton, à côté de **Par fonction** et **Par localisation**) liste les objets du modèle de la hiérarchie, hors fonctions et localisations : appareils du schéma, appareils, borniers, bornes, fils, câbles, rails, goulottes, accessoires et sous-catégories de l'organisation. Pour chacun : son type, son code ou nom, son projet d'origine et ses relations (fait partie de, situé dans, monté sur, relie). La colonne de gauche filtre par type, la recherche porte sur le code, le nom, le type et les relations. **3D** montre l'objet dans EtapX 3DInsight.

### Normes de l'analyse et conformité

En haut de l'analyse (affichée dans la page, à la place des cartes ; **Revenir aux fonctions / localisations** la ferme), **Normes de l'analyse** liste les normes par métier ; cochez celles de votre métier puis **Relancer l'analyse avec ces normes** (le choix est gardé pour les analyses suivantes du projet) :

| Métier | Normes |
|---|---|
| Électricien bâtiment | IEC 60364, IEC 60898, IEC 61008, NF C 15-100 |
| Câbleur d'armoires électriques | IEC 61439, IEC 60947, IEC 60445 |
| Automaticien industriel | IEC 60204-1, IEC 61131, IEC 62061 |
| Électrotechnicien | IEC 60034, IEC 60076, IEC 60909 |
| Ingénieur en sécurité électrique | IEC 61508, IEC 62305, IEC 60079 |

- **Vocabulaire** : les localisations et fonctions sont déduites de la norme, sans propriété particulière dans la maquette. Un nom resté non reconnu est lu avec le vocabulaire du métier (ex. « Logement A12 », « GTL » pour le bâtiment ; « pupitre », « boîte à boutons » pour l'automatisme ; « poste » pour l'électrotechnique) ; la justification le dit (« vocabulaire de NF C 15-100 »).
- **Conformité** : la section **Conformité aux normes** liste les écarts trouvés, par contrôle, en **avertissements** (⚠) et **informations** (ℹ). Ils **ne bloquent pas** la validation. Dans la liste des normes, chaque norme cochée porte un statut : **✔ vert** quand elle n'a aucun écart (seulement des informations : leur nombre en bleu, sans le vert), seulement son nombre d'avertissements en **orange** quand elle n'a que des avertissements (respectée, à vérifier), **✖ rouge** quand elle a une erreur, **— gris** quand rien de ce qu'elle demande ne se lit dans la maquette 3D ; ses avertissements sont comptés en **orange** (⚠) et ses informations en **bleu** (ℹ), qui ne la rendent pas non conforme. Le statut général, à côté des titres, est **Respect des normes** (vert, aucun avertissement), **Respect des normes avec avertissements** (orange) ou **Non-respect des normes** (rouge, au moins une erreur). Section fermée, la liste des normes choisies s'affiche à côté de son titre. Le bouton **📄 Rapport de conformité** (dans la section, ou sous le projet dans la colonne de gauche) relance l'analyse avec les normes choisies et reprend ce que la dernière **interprétation de la maquette** a calculé ; une maquette réinitialisée et pas réinterprétée depuis donne un rapport « Modèle vide » — et produit un rapport mis en forme : produit et version, organisation, projet (et projet de plus haut niveau), environnement, maquette, date, personne qui le lance, référence (CR-…), statut général, résultat par norme et écarts par contrôle. Formats : **PDF**, **HTML** (page imprimable), **Excel** (.xlsx), **CSV** (séparateur ;) et **JSON**. Le rapport est rédigé en français ou en anglais. La section se replie par son titre ; les cases **Avertissements** et **Informations** filtrent les écarts affichés. Contrôles : PE dans chaque armoire / tableau, couleurs des conducteurs (PE vert-jaune, N bleu) quand la maquette les donne, différentiel dans chaque tableau, lettre de la désignation selon l'IEC 81346-2 (disjoncteur `-Q`, bornier `-X`…), numérotation des bornes, arrêt d'urgence rouge, données des appareils (calibre, courbe, sensibilité, puissance, tension, SIL / PL, marquage Ex).
- **Hors maquette** : ce qu'une maquette 3D ne peut pas montrer est dit (ex. IEC 60909 : calcul de court-circuit à faire sur le réseau). Ces contrôles EtapX s'inspirent des normes et ne valent pas certification.

## Générer les schémas depuis le jumeau

Une fois les fonctions identifiées, leurs schémas peuvent être dessinés automatiquement. Chaque fonction rattachée à une **fonction de référence** qui a un schéma dans EtapX Catalog (départ protégé par disjoncteur, onduleur, inverseur de sources, alimentation CVC, éclairage…) est dessinée avec ce schéma.

Demandez-le à l'assistant :

- « Génère les schémas de +TGBT-A » : toutes les fonctions de cette localisation ;
- « Génère les schémas de =UPS1 =ATS1 » : ces fonctions seulement ;
- « Génère les schémas de toutes les fonctions du jumeau ».

Ce qui est produit :

- **Une seule proposition**, avec l'aperçu des folios. Rien n'est créé avant que vous cliquiez sur **Appliquer** ; c'est une seule révision, annulable en une fois.
- Les **départs identiques** d'une même localisation sont dessinés ensemble, 4 par folio.
- Chaque appareil dessiné porte **sa fonction (=) et sa localisation (+)** ; le cartouche des folios porte la localisation. La fonction n'est plus « prévue » : elle a ses appareils.
- L'appareil principal prend la **désignation lue sur l'objet 3D** quand elle est libre (« Disjoncteur Q11 » → Q11).
- Un groupe électrogène =GENn et son inverseur =ATSn donnent **un seul** schéma d'inverseur.

Ne sont pas dessinées, avec la raison : les fonctions déjà dessinées, les fonctions **spécifiques au projet** (choisissez d'abord une fonction de référence) et celles dont la fonction de référence n'a pas encore de schéma. Calibres, sections et puissances sont des valeurs par défaut ou indicatives, **à vérifier** ; vous pouvez les préciser dans la demande (« départs 250 A, section 95 mm² »).

## Générer le schéma de distribution depuis le jumeau

Dessinez le schéma de distribution (unifilaire) d'un tableau **avant** ses schémas de câblage. Demandez à l'assistant « Génère le schéma de distribution de +TGBT-A ». Vous pouvez préciser les calibres : « Génère le schéma de distribution de +TGBT-A, 1600 kVA, départs 250 A ».

Le schéma est lu dans le jumeau :

- les **départs** sont les fonctions de départ de la localisation (départs par disjoncteur, fusible ou différentiel), avec les désignations des objets 3D (Q11, Q12…) ;
- la **source** est le transformateur de la même voie (« Transformateur T1 (voie A) » pour +TGBT-A).

C'est une seule proposition, appliquée seulement quand vous cliquez sur **Appliquer**. Un schéma compte au plus 24 départs.

**Désignations communes.** Les schémas de câblage générés ensuite reprennent les désignations du schéma de distribution : Q11 sur l'unifilaire est Q11 sur le folio de câblage, le même appareil. Le DRC vérifie que les deux concordent (désignation, fabricant, référence, description).

## Arbre fonctionnel

L'onglet **Arbre** présente le projet selon l'IEC 81346, en lecture seule. C'est une **vue du modèle** : il ne recalcule rien, il lit les objets du modèle et leurs relations. Il contient toutes les fonctions et localisations du projet et de ses sous-projets, quelle que soit leur origine (schéma, digital twin, création, assistant IA), avec :

- les **appareils du schéma** : le schéma de chaque projet entre dans le modèle (un objet par appareil, relié à sa fonction et à sa localisation), sans validation, et y est réécrit à chaque changement du schéma ;
- les **objets 3D validés** (« Par règles » / « Identifier ») de chaque maquette numérique : à la validation, chaque objet entre dans le modèle relié comme l'interprétation le rattache — sa fonction (=), sa localisation (+) par le volume qui le contient, l'objet parent, « Monté sur » ou les règles de tags, son support, ses bornes s'il est un bornier — ; les localisations sont reliées entre elles (« Inclus dans »). Rien n'entre dans le modèle avant la validation. Seules les fonctions et localisations qui existent reçoivent leurs objets : une simple proposition de l'analyse n'apparaît pas.

**Mettre à jour le modèle** recalcule ces rattachements pour tous les objets déjà validés de la hiérarchie (utile pour des objets validés avant cette version) ; **Relancer l'analyse** de l'arbre fait de même. Une relation retirée du modèle déplace l'objet dans l'arbre ; une maquette réinitialisée en retire ses objets.

Trois vues, au choix (le choix est gardé dans ce navigateur) :

- **Par fonction (=)** : Fonction → Localisation → appareils et objets 3D ;
- **Par localisation (+)** : Localisation → Fonction → appareils et objets 3D. Les objets d'une localisation sans fonction sont listés directement sous elle ;
- **Liste des objets** : le tableau des objets du modèle (voir plus haut).

Autres points :

- Chaque fonction ou localisation affiche son libellé, son origine et, le cas échéant, son sous-projet. Au-delà de 30 éléments, **Afficher les N autres** déplie la suite.
- Les catégories filtrent par fonction ou par localisation, selon la hiérarchie.
- Un appareil sans fonction ou sans localisation prend celle de son folio ; sinon il est rangé sous « (sans fonction) » / « (sans localisation) ».
- La recherche filtre par repère, fonction, code ou nom d'objet 3D.
- Un clic sur un appareil ouvre EtapX Schematic sur cet appareil ; un clic sur un objet 3D l'ouvre dans EtapX 3DInsight.
- Le compteur de l'onglet additionne les appareils et les objets 3D.
- **Bornier** : un bornier affiche toutes ses bornes / pièces (« N borne(s) / pièce(s) », dépliable) ; elles ne sont pas répétées à part. Un clic sur le bornier ouvre EtapX 3DInsight sur **tout le bornier** : toutes ses bornes sont en surbrillance dans la scène et dans l'arborescence, et la vue les cadre ensemble. Un clic sur une borne ne montre qu'elle ; choisir un autre objet dans 3DInsight relâche le bornier.
- Les objets électriques et mécaniques (fils, borniers…) dont la fonction ou la localisation n'existe pas encore sont listés à la fin, sous **Objets non rattachés** : validez ou créez leur localisation dans l'analyse pour les ranger. Un bornier formé de plusieurs pièces, ou déduit de ses bornes, apparaît une fois, sous son code, avec son nombre de pièces ou de bornes. L'arbre lit tous les objets de la maquette (la fenêtre d'analyse en montre au plus 3000 par type).
- **Rattachement d'un objet métier à sa localisation** (règle du 13/11/2026) : un objet électrique ou mécanique (bornier, fil, équipement…) est rangé sous la localisation **nommée dans son tag** (première désignation `+…`, lue avec les règles de l'environnement : « =BORNIER_0VCC+ARMX/--1A__508 » → `+ARMX`), à condition que cette localisation **existe** dans le projet et soit **au moins « En cours »** dans son cycle de vie (catégorie En cours, En revue ou Terminé ; si les localisations ne suivent aucun cycle de vie, elles n'ont **aucun statut** et rien ne leur est rattaché). Sinon rien n'est bloqué : l'objet est signalé sous **Objets non rattachés à une localisation**, regroupé par raison — localisation sans statut ou pas encore « En cours » (avec son état et le lien **Changer le statut**), localisation inexistante, aucune localisation dans le tag. Une règle Électrique ou Mécanique s'applique aussi à un tag qui porte une désignation de localisation, dès qu'elle reconnaît le tag sans cette désignation (« +ARM491A01__64 » seul reste l'armoire).
- La même règle vaut pour les **objets 3D qui portent le code d'une localisation** (« +ARM491A01__64 » sous `+ARM`) : tant que la localisation n'est pas au moins « En cours », ils sont signalés et non rattachés (remarque du 13/11/2026).

### Statut d'une fonction ou d'une localisation

Chaque fonction et chaque localisation a un **statut** : l'état de son cycle de vie (Admin › Cycles de vie, ou la section « Appliquer ce cycle aux objets » de la page d'un cycle). Il est affiché sur la tuile, dans l'Inspecteur (ligne **Statut**) et dans l'arbre ; un clic ouvre le menu Promouvoir / Rétrograder (contrôles et commentaire de la transition, historique). Une fonction ou localisation venue du schéma ou du jumeau et pas encore enregistrée l'est au premier changement de statut. Sans cycle de vie affecté au type, la pastille indique **Aucun statut** et un clic propose d'en affecter un.

Dans l'arbre, les **objets métier du jumeau** (équipements, borniers, bornes, câbles, fils, connecteurs, rails, plaques de montage, chemins de câbles, accessoires) affichent aussi leur statut quand un cycle de vie est affecté à leur type ; un clic sur la pastille ouvre le même menu.
- Sous chaque nœud, les éléments sont **classés** : **Appareils du schéma**, **Objets 3D portant le code** (par exemple les armoires +ARM…), puis les objets du jumeau par type : **Équipements**, **Borniers**, **Connecteurs**, **Câbles**, **Fils**, **Rails**, **Plaques de montage**, **Chemins de câbles / goulottes**, **Accessoires**, **Composants**. Chaque groupe se plie et affiche son nombre (pliés à l'ouverture au-delà de 200). Un fil ou un câble qui n'est ni sous ni dans une localisation est rangé sous la localisation nommée dans son tag (« FIL_12_+ARMX/…_vers_+ARMY/… » → la première, `+ARMX` lue par les règles).

## Assistant IA

L'onglet **etap AI assistant** du panneau de droite (ou le bouton du même nom) affiche l'assistant. C'est le même panneau, la même conversation et les mêmes réglages que dans EtapX Schematic.

- Il connaît les fonctions et localisations du projet. Par exemple : « Quelles sont les fonctions et les localisations ? » ou « Quelles localisations ne sont pas visibles dans la scène 3D ? ».
- Il **propose** des créations, des modifications ou des suppressions avec réaffectation, par exemple « Crée la fonction =REFROID « Refroidissement » ». Rien n'est modifié avant que vous cliquiez sur **Appliquer**.
- Sans clé LLM, le mode hors-ligne comprend les demandes simples : lister, créer, renommer, supprimer. Le mot « fonction » doit alors être suivi d'un code en `=`, pour ne pas être confondu avec une fonction d'EtapX Catalog.
