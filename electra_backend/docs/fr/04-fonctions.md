# Fonctions d'ingénierie

## Contrôle des règles (DRC)

Le bouton **DRC** lance le contrôle du projet. Les anomalies s'affichent dans l'onglet DRC, avec une pastille par élément concerné (par exemple `F2 · B3`, ou `F1 · fil 102`).

- Un clic sur une anomalie ou sur une pastille ouvre le bon folio, zoome sur l'élément, le sélectionne et l'entoure d'une **marque** colorée selon la gravité (rouge : erreur, orange : avertissement, bleu : info) avec le nom du défaut ; un fil est surligné.
- La barre affichée en haut du schéma (« Défaut 2 / 4 ») permet de passer au défaut **précédent / suivant** (‹ ›, ou **Tab / Maj+Tab**, y compris d'un folio à l'autre) et de **Corriger**. **Échap** ou un clic ailleurs ferme la marque.
- **Corriger** applique la correction proposée quand elle est déterministe.
- Dans l'explorateur, une pastille sur chaque folio donne son nombre de défauts (rouge s'il y a des erreurs) ; un clic dessus va au premier.

Règles contrôlées, entre autres : borne non raccordée, désignation en double, élément sans référence fabricant, extrémité de conducteur non résolue, esclave sans maître ou avec plusieurs maîtres, renvoi de folio non relié, numérotation incohérente d'un potentiel, élément hors grille.

Seules les erreurs **introduites par une modification** la bloquent. Vous pouvez valider malgré tout en donnant une justification (dérogation tracée).

## Nomenclature et exports

- **Nomenclature** : liste regroupée par fabricant et référence.
- **Exports CSV** (séparateur `;`) : nomenclature regroupée, liste des éléments, liste de câblage, borniers, numéros de conducteurs, sommaire des folios, repères.
- **Exporter** : télécharge le projet au format `.qet`.
- **Rendu SVG** : rendu fidèle du folio courant.
- **Export CAO** (DWG / DXF) : exporte le folio affiché pour AutoCAD. Le **DXF** (R12) est toujours disponible : chaque symbole devient un bloc inséré à sa place (avec sa rotation), un calque par type d'objet (CADRE, CARTOUCHE, SYMBOLES, TEXTES_ELEMENTS, CONDUCTEURS, NUMEROS_FILS, REFERENCES_CROISEES, ANNOTATIONS), 1 unité DXF = 1 unité du dessin. Le **DWG** est produit à partir de ce DXF par un convertisseur installé sur le serveur : *ODA File Converter* (gratuit, Open Design Alliance) ou *dxf2dwg* de LibreDWG ; chemin réglable par `ELECTRA_ODA_CONVERTER` / `ELECTRA_DXF2DWG`, version par `ELECTRA_DWG_VERSION` (ACAD2018 par défaut). Sans convertisseur, le DXF est proposé à la place (AutoCAD l'ouvre et peut l'enregistrer en DWG). Les remplissages des symboles ne sont pas exportés (contours seulement).
- **Imprimer / PDF** : tous les folios, via l'impression du navigateur.

## Onglet des fonctions avancées

Le dernier onglet du panneau de droite regroupe :

- **Renvois croisés** : liens maître / esclave (bobine et contacts), avec leur position.
- **Renvois de folio** : liaisons entre flèches de renvoi « suivant » et « précédent ».
- **Câblage** : liste de/vers de chaque fil.
- **Borniers** : bornes de chaque bornier et raccordements de chaque côté ; renumérotation.
- **Potentiels** : ensembles de fils au même potentiel, et cohérence de leur numéro.
- **Recherche / remplacement** : repères, fonctions, numéros de fil ; le remplacement se fait en une seule révision.
- **Numérotation** : numérotation automatique des éléments (formule `%prefix%sequ_1` par défaut) et des conducteurs (un numéro par potentiel), avec aperçu.

## Historique, annulation

- **↶ / ↷** ou **Ctrl+Z / Ctrl+Y** : annuler / rétablir.
- **Historique** : liste des révisions ; « Revenir à cette révision » restaure un état antérieur (ce retour est lui-même une révision).

## Modifications en attente de validation

Les modifications majeures (suppression d'un élément ou d'un folio, nettoyage du projet, modifications en masse de plus de 10 éléments, propositions de l'assistant) affichent un bandeau : **Confirmer** les applique, ou elles restent en attente.

## Références croisées

Sous chaque maître (bobine, protection, commutateur) relié à des contacts s'affiche la **croix** (contacts NO à gauche, NF à droite) ou le **peigne de contacts**, avec la position de chaque contact ; sous chaque contact, la position de son maître, par exemple `(1-B2)`. Un clic sur une position va à l'élément. Le réglage (croix / contacts, en bas du folio / sous l'élément, décalage, formats `%f-%l%c`, contacts de puissance, préfixes) se fait dans **⚙ Propriétés du projet → Références croisées**.

## Navigation unifilaire ↔ multifilaire

Le schéma de distribution (unifilaire) et les folios multifilaires sont liés par **repère** : Q2 sur l'un et Q2 sur l'autre sont le même appareil.

- **Badge ⇄** sur chaque élément présent sur les deux schémas : un clic y emmène (s'il est sur plusieurs folios, un petit menu propose le folio). Badge orange : caractéristiques différentes (désignation, fabricant…) ; badge « ? » en pointillés : absent de l'autre schéma. Pour masquer ou réafficher les badges : menu **Préférences d'affichage › Badges ⇄ unifilaire / multifilaire**, ou **Maj+U** (réglage retenu).
- **Touche U** : l'élément sélectionné → son équivalent ; sans sélection → le folio de l'autre type qui partage le plus de repères avec le folio ouvert.
- **← Retour** (en bas à gauche du folio) ou **Alt+←** : revient d'où l'on vient, à la même vue.
- L'élément d'arrivée est sélectionné, centré et signalé par un halo.
- Onglet **EtapX Schematic › Unifilaire ↔ Multifilaire** : tableau de tous les repères avec leur position sur chaque schéma (cliquables) et leur état (lié, différences, absent).
- Dans l'Inspecteur, la section « Sur le schéma multifilaire / de distribution » mène au même endroit.

## Synoptiques

Explorateur › **+ Synoptique…** (sous les folios du projet ouvert) :

- **Synoptique d'architecture** : un bloc par localisation « + » (armoire, pupitre, terrain…), prise dans l'information *Localisation* de chaque élément ou, à défaut, dans celle de son folio. Chaque bloc indique le nombre d'éléments, les repères principaux, les borniers et les folios concernés.
- **Synoptique fonctionnel** : la même chose par fonction / installation « = » (information *Installation*).
- Les **liaisons** entre blocs sont les potentiels qui relient des éléments de deux blocs (fils, jonctions et renvois de folio suivis), avec le nombre de conducteurs, les câbles et les sections.
- Le synoptique est dessiné sur son propre folio (étiquette *Synoptique*) avec des textes et des formes : il n'ajoute ni élément ni fil, la nomenclature, les listes de câblage et la DRC ne changent pas. Après une modification du schéma : ⋯ du folio › **Régénérer le synoptique**.
- **Blocs déplaçables** : glissez un bloc pour le placer (pas de 10) ; les liaisons sont retracées automatiquement (par le côté si les blocs sont l'un à côté de l'autre, par le haut / bas s'ils sont l'un au-dessus de l'autre, par un couloir sous la rangée s'ils sont alignés). La disposition est conservée quand le synoptique est régénéré ; ⋯ du folio › **Réorganiser les blocs** remet tout sur une rangée.
- Un clic sur un bloc ouvre le folio de ses éléments (ou propose le choix s'ils sont sur plusieurs folios) et les sélectionne ; « ← Retour » ou Alt+← revient au synoptique.
- **Synoptique de distribution** (unifilaire, TGBT → tableaux divisionnaires) : décrit à l'assistant IA (le menu pré-remplit une demande type). Un départ dont la charge est un tableau divisionnaire avec ses propres départs obtient son propre folio de distribution, alimenté par une paire de renvois de folio liés (3 niveaux au plus). Les repères non précisés d'un tableau divisionnaire sont préfixés par le sien (TD1-Q0, TD1-Q1, TD1-KM2…).

## EtapX Catalog : catalogue de fonctions

Le module **EtapX Catalog** (nom du produit dans la barre de titre › EtapX Catalog) est la bibliothèque de fonctions, commune à tous les projets : environ 80 fonctions standard IEC (dont 21 à schéma généré et paramétrable), vos variantes et schémas enregistrés depuis une sélection, et 43 exemples EtapX Catalog ; chaque fonction s'affiche en aperçu puis s'insère dans le projet en une révision. Voir la page [EtapX Catalog](04b-catalogue). L'arbre fonctionnel IEC 81346 est dans le module **EtapX Data Warehouse** ([EtapX Data Warehouse](04c-entrepot-donnees)).
