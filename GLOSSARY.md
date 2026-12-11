# EtapX

EtapX conçoit des installations électriques à partir de leur **modèle** : les schémas en sont un
résultat, pas la saisie.

## Le modèle et ses sources

**Modèle** :
La base unique des **objets métier** d'une installation et de leurs **relations**, rattachée au
**projet racine** ; elle fait foi pour toute l'installation.
_Éviter_ : jumeau numérique, modèle global, sous-modèle, bloc

**Projet racine** :
Le projet de plus haut niveau, qui n'a aucun projet parent ; il porte le seul **modèle** de tous ses
sous-projets, à tous les niveaux. Un sous-projet qui a lui-même des sous-projets n'est pas un projet
racine et n'a pas de modèle.
_Éviter_ : projet parent (quand on parle du projet qui porte le modèle)

**Contribution** :
Ce qu'un projet de la hiérarchie apporte au **modèle** : des **objets métier** et **relations** ajoutés,
modifiés ou supprimés.

**Projet d'origine** :
Le projet dont la **contribution** a créé un **objet métier**.
_Éviter_ : propriétaire

**Objet métier** :
Un élément de l'installation décrit dans le **modèle** : **localisation**, **fonction**, équipement,
bornier, borne, câble, fil, connecteur, rail, plaque de montage, goulotte, accessoire, **liaison** ou
**potentiel**. Il reste le même objet d'une version à l'autre, même si sa désignation ou ses
caractéristiques changent.
_Éviter_ : objet 3D, nœud, composant (quand on parle du modèle)

**Relation** :
Un lien orienté entre deux **objets métier** (par exemple un équipement monté sur un rail, situé dans
une **localisation**, ou faisant partie d'une **fonction**).

**Maquette numérique** :
Une représentation 3D de l'installation (GLB, S3D…), source possible d'une **contribution**.
_Éviter_ : modèle 3D

**Étude** :
Un document ou une demande décrivant l'installation (PDF, document, prompt…), source possible d'une
**contribution**.

**Mise à jour du modèle** :
La lecture d'une **maquette numérique** ou d'une **étude** pour en tirer une **contribution**.
_Éviter_ : analyse du jumeau numérique

## Structure

**Fonction** :
Un **objet métier** qui dit à quoi sert une partie de l'installation (désignation « = » IEC 81346).

**Localisation** :
Un **objet métier** qui dit où se trouve une partie de l'installation (désignation « + » IEC 81346).
_Éviter_ : emplacement, lieu

**Liaison** :
Un **objet métier** qui relie électriquement deux points de raccordement (par exemple un fil d'une
borne à une autre).

**Potentiel** :
Un **objet métier** regroupant les points de l'installation reliés électriquement entre eux.
_Éviter_ : équipotentielle

## Versions

**Brouillon** :
L'état modifiable d'une **contribution** ou du **modèle**, en attente de publication ; un projet qui n'a
jamais été publié n'a qu'un brouillon, sans version.

**Version publiée** :
Un état figé d'une **contribution**, ou du **modèle** avec les versions des **contributions** qu'il
intègre, et les schémas générés à ce moment-là ; publié après le **contrôle final**, il ne change
plus : toute modification ouvre le **brouillon** de la version suivante.
_Éviter_ : release

**Contrôle final** :
La vérification d'un **brouillon** et de ses schémas qui précède sa publication ; certains écarts
bloquent la publication, d'autres sont des avertissements.

**Version scellée du schéma** :
Une révision d'un schéma figée et vérifiable par empreinte (EtapX Trace) ; elle ne fige pas le
**modèle**.
_Éviter_ : version publiée (pour un schéma seul)

**Droit de publication** :
Le droit, accordé ou non par un rôle, de publier une **version publiée**.

**Rapport des changements** :
La liste des différences entre une **version publiée** et la précédente.

**Rapport d'impact** :
La liste des écarts entre une source (**étude**, **maquette numérique**, schéma, autre **contribution**)
et le **modèle**, soumise à l'utilisateur qui décide.

## Gabarits

**Gabarit** :
Un point de départ réutilisable (d'environnement ou de projet) dont on crée une copie.
_Éviter_ : modèle (d'environnement, de projet), template (en français)
