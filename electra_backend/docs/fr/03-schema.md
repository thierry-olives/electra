# Dessiner un schéma

## Placer un symbole

1. Cherchez le symbole dans la **Palette de symboles** (par exemple « disjoncteur », « contacteur », « moteur triphasé »). La recherche fonctionne dans toutes les langues.
2. Cliquez la vignette, saisissez la désignation (par exemple `KM1`) et validez.
3. Le symbole reste accroché à la souris (aperçu sur la grille) : cliquez sur le folio pour le poser. **Espace** (ou R) le fait pivoter avant de le poser, **Maj+clic** le pose et continue avec la désignation suivante (KM1, KM2…), **Échap** annule.

La palette contient plus de 1 500 symboles réels (IEC 60617 et génériques), avec leurs vraies bornes.

## Sélectionner, déplacer, pivoter

- **Clic** : sélectionne un élément ou un fil. **Maj / Ctrl + clic** : ajoute ou retire de la sélection. **Glisser dans le vide** : sélection par cadre. **Ctrl+A** : tout sélectionner. **Échap** : désélectionner.
- **Glisser** un élément le déplace, aligné sur la grille de 10 px ; un groupe sélectionné se déplace d'un bloc. Les fils dont les deux extrémités font partie du groupe sont translatés tels qu'ils sont dessinés ; un fil dont une seule extrémité bouge est retracé. Les **flèches** déplacent aussi (Maj = 50 px).
- **Espace** fait pivoter de 90°.
- **Ctrl+D** duplique avec la désignation suivante (K1 → K2). **Ctrl+C / Ctrl+X / Ctrl+V** copient, coupent et collent, y compris entre folios et projets.
- **Suppr** supprime la sélection (annulable).

## Connecter des bornes

Mode **Connecter** : cliquez une première borne, puis une seconde. Une borne verte est raccordée, une rouge est libre.

### Auto-connexion

Activez le bouton **Auto-connexion** (à côté de Connecter) :

- en mode Connecter, **un seul clic** sur une borne libre la relie à la borne libre alignée qui lui fait face (même verticale ou même horizontale). S'il n'y en a pas, la connexion classique en deux clics démarre ;
- en déplaçant ou en ajoutant un symbole, ses bornes libres sont reliées automatiquement aux bornes alignées en face, jusqu'à 300 unités.

Chaque connexion automatique passe par le même contrôle qu'une connexion manuelle et reste annulable.

### Raccorder une borne au milieu d'un fil (dérivation)

En mode **Connecter**, cliquez la borne, puis cliquez directement sur le fil (ou le fil d'abord, puis la borne). Une **jonction** (point noir) est posée sur le fil, calée sur la grille ou dans l'alignement de la borne ; le fil est coupé en deux en gardant son tracé, son numéro et ses propriétés ; la borne est reliée à la jonction. Les trois fils sont au même potentiel. Le tout est une seule modification, annulable.

L'apparence des jonctions se règle dans **Affichage → Jonctions** : point plein (par défaut), petit point, cercle vide, ou masquées. Ce réglage ne change que l'affichage à l'écran : la jonction et le potentiel restent dans le projet.

### Supprimer un fil

Cliquez le fil puis **Suppr**, ou utilisez le bouton de l'Inspecteur.

Une jonction devenue inutile est nettoyée automatiquement : s'il ne lui reste qu'un fil, elle est supprimée avec ce fil ; s'il lui en reste deux, ils sont refondus en un seul fil (tracé et numéro conservés). Cela vaut aussi quand vous supprimez un élément ou une sélection.

## Déplacer la référence et les textes d'un élément

Sélectionnez **un seul** élément : ses textes (repère, et toute information affichée) s'entourent d'un cadre en pointillés. **Glissez un texte** pour le déplacer ; l'élément ne bouge pas. Dans l'Inspecteur, la section **Textes affichés** permet de changer la taille d'un texte, de le masquer, d'**afficher une autre information** (fonction, localisation, commentaire, référence fabricant…) ou un texte libre (`%{function}` reprend une information), et de **réinitialiser**. Les positions sont enregistrées dans le fichier du projet (textes dynamiques) et suivent la duplication et le copier-coller.

## Textes et formes

Mode **Texte** : cliquez sur le folio pour placer un texte. Menu **Forme** : ligne, rectangle ou ellipse, tracés par cliquer-glisser.

## Zoom et navigation

Boutons − / + / Ajuster / Contenu / 1:1, ou **Ctrl + molette**. Déplacement de la vue : molette, bouton du milieu ou **Alt + glisser**. Le bouton ▦ affiche ou masque les limites des cases. L'indicateur en bas à droite donne la case (par exemple `B3`) et les coordonnées sous le curseur.

## Le cartouche

Double-cliquez le cartouche en bas du folio (ou ▦ dans l'explorateur) pour éditer titre, auteur, date, indice de révision, installation, localisation, numéro de folio et champs personnalisés.

## Éditer, créer et supprimer un symbole

- Sélectionnez un élément puis **✎ Éditer le symbole** dans l'Inspecteur : l'éditeur de symbole s'ouvre. Outils : sélection, ligne, rectangle, ellipse, arc, polygone (double-clic pour finir), texte, texte dynamique (repère, fonction…), borne (R pour la tourner). Molette pour zoomer, Alt+glisser pour déplacer la vue, Ctrl+Z / Ctrl+Y, Suppr.
- **Fenêtre de l'éditeur** : redimensionnable par ses bords et ses coins, déplaçable par sa barre de titre ; ⤢ (ou double-clic sur la barre de titre) l'agrandit à tout l'écran. Taille et position sont retenues.
- **Grille** (bouton ▦ Grille) : afficher / masquer (G), style lignes ou points, pas de la grille, ligne principale tous les N pas ; **magnétisme** (M) au pas de la grille ou à un pas choisi (0,5 à 10). L'option *Bornes sur la grille du folio (10)* place les bornes sur des multiples de 10 pour que les fils s'y raccordent sur le schéma. Les flèches déplacent la partie sélectionnée d'un pas (Maj : ×10). Réglages retenus.
- À droite : nom (fr / en), type (simple, maître, esclave, borne, renvoi…) et ses caractéristiques (bobine / protection, contact NO / NC…), propriétés de la partie sélectionnée (coordonnées, style de trait, remplissage, couleur, orientation et nom des bornes).
- **Enregistrer** met à jour tous les éléments qui utilisent ce symbole ; leurs fils restent sur les bornes conservées. Supprimer une borne raccordée demande confirmation.
- **Enregistrer sous…** crée une copie (et peut l'attribuer à l'élément sélectionné).
- Dans la palette, **Symboles du projet** : + Nouveau symbole, ＋ placer, ✎ éditer, 🗑 supprimer (seulement s'il n'est plus utilisé).

## Propriétés d'un fil

Sélectionnez un fil : l'Inspecteur affiche les propriétés du fil — numéro, fonction, tension / protocole, couleur et section, câble, bus, formule, figer le numéro ; texte (afficher, un texte par potentiel, taille, couleur, rotation) ; apparence (unifilaire / multifilaire, couleur, épaisseur, tirets ou tiret-point, bicolore). Le numéro d'un fil sélectionné se déplace en le glissant. « Appliquer à tout le potentiel » vaut pour les informations ; une seconde case l'étend au texte et à l'apparence.

Un fil qui relierait deux bornes d'un même élément sans sortir de son contour (court-circuit de l'élément) est refusé.
