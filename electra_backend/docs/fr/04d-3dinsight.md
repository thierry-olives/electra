# EtapX 3DInsight

EtapX 3DInsight est le module d'**analyse des implantations 3D**. Il est destiné à l'identification automatique des équipements industriels, assistée par IA. Il s'ajoute à EtapX Schematic, EtapX Catalog et EtapX Model.

Ouvrez-le depuis le nom du produit dans la barre de titre (**EtapX Schematic ▾ › EtapX 3DInsight**). La barre de titre et ses menus restent ; le bandeau et l'éditeur laissent la place à la vue 3D.

## Importer une maquette GLB

Le module lit les maquettes au format **GLB** (glTF 2.0 binaire, extension `.glb`), exporté par la plupart des logiciels de CAO et de maquette numérique.

- Cliquez **Importer un GLB…** et choisissez le fichier, ou **glissez-déposez** le fichier `.glb` sur le module.
- Le fichier est conservé dans la base, avec un résumé (arborescence, dimensions, nombre de triangles).
- Si un projet est choisi dans la liste **Projet** (en haut à gauche), la maquette importée lui est associée (voir plus bas).
- Taille maximale : 200 Mo. Seuls les fichiers `.glb` sont acceptés ; un fichier qui n'est pas un glTF 2.0 binaire valide est refusé avec un message.

La colonne de gauche liste les maquettes importées : cliquez une maquette pour l'ouvrir ; **✎** la renomme, **×** la supprime (après confirmation). La dernière maquette ouverte est rouverte au prochain passage dans le module.

## Associer une maquette à un projet EtapX Schematic

Une maquette peut être associée à **un projet** d'EtapX Schematic : l'implantation 3D d'une installation va avec ses schémas.

- **Liste Projet** (colonne de gauche) : **Tous les projets**, un projet, ou **Sans projet**. En arrivant d'EtapX Schematic, elle se place sur le projet ouvert dans l'éditeur ; la liste des maquettes ne montre alors que les maquettes de ce projet. S'il n'y en a pas, le nombre de maquettes des autres projets est indiqué.
- **Importer un GLB…** associe la nouvelle maquette au projet choisi dans la liste (rien si **Tous les projets** ou **Sans projet**).
- **Projet associé** (panneau de droite, section Maquette) : choisissez un autre projet pour déplacer la maquette, ou **Aucun** pour la détacher. Avec **Tous les projets**, chaque maquette affiche le nom de son projet.
- **Ouvrir dans EtapX Schematic** ouvre le projet associé dans l'éditeur. En revenant à EtapX Schematic par le sélecteur de modules, c'est aussi le projet de la maquette affichée qui est ouvert.

Une maquette associée à un projet mis à la corbeille reste associée (signalé « corbeille ») ; si le projet est supprimé définitivement, la maquette est conservée, sans projet.

## La vue 3D

| Action | Souris |
|---|---|
| Tourner autour de la maquette | glisser (bouton gauche) |
| Déplacer la vue | glisser avec le bouton droit, ou Maj + glisser |
| Zoomer | molette |
| Sélectionner un objet | clic |
| Cadrer un objet | double-clic sur l'objet (sur le vide : toute la maquette) |

**Vue d'ensemble** recadre toute la maquette ; **Grille** affiche ou masque la grille au sol (au niveau du point le plus bas de la maquette). L'objet sélectionné est surligné en orange, avec tous ses sous-objets.

Les unités sont celles de glTF : le **mètre**, axe **Y vers le haut**.

## Visite à l'intérieur de la maquette

Le bouton **Visite** (en haut de la vue, ou touche **V**) passe en visite à hauteur d'homme : vous êtes placé là où regardait l'orbite, sur le sol de la maquette, les yeux à **1,70 m**, regard horizontal. **Orbite** (ou **V**, ou **Échap**) revient à la rotation autour de la maquette, autour de ce que vous regardiez.

| Action | Clavier / souris |
|---|---|
| Avancer / reculer | Z ou W, ↑ / S, ↓ (touches physiques : ZQSD sur un clavier AZERTY, WASD sur un QWERTY) |
| Pas de côté | Q ou A, ← / D, → |
| Monter / descendre | R, Page↑ / F, Page↓ |
| Plus vite (× 3) | Maj, en même temps |
| Regarder autour | glisser (bouton gauche) |
| Se décaler (côté, hauteur) | glisser avec le bouton droit |
| Un pas en avant / en arrière | molette |
| Aller à un point | double-clic : sur un sol, vous vous y placez (yeux à 1,70 m) ; sur un mur ou un objet, vous vous arrêtez 1 m devant |
| Sélectionner un objet | clic |

La **vitesse** (0,5 à 12 m/s, 1,4 m/s par défaut : la marche) se règle dans la liste à côté des boutons. Il n'y a pas de collision : on peut traverser les murs (pour marcher sur les sols et être arrêté par les murs, utilisez le **Personnage**, ci-dessous).

Les déplacements de la caméra sont **animés** : cadrage d'un objet, vue d'ensemble, passage en visite, aller à un point, points de vue (ils sont instantanés si le système demande de réduire les animations).

## Se promener avec un personnage

Le bouton **Personnage** (ou touche **P**) pose un personnage dans la scène : un message vous invite à **cliquer sur un sol** de la maquette (ou sur la grille autour) ; il s'y place, tourné dans la direction de la caméra, et vous voyez par ses yeux, à **1,70 m** du sol. **Échap** annule la pose.

Contrairement à la visite libre, le déplacement prend le personnage comme référence :

- il **marche sur les sols** de la maquette : il monte les marches jusqu'à 40 cm, suit un escalier ou une rampe, et **tombe** s'il passe le bord d'une plateforme ;
- il est **arrêté par les murs et les objets** (genoux, hanches, poitrine, tête) et glisse le long d'eux ;
- **1re personne** (vue par ses yeux) ou **3e personne** (vue de dos, la caméra se rapproche quand un mur est entre lui et elle) : bouton à côté des modes, ou touche **C** ;
- la liste **Yeux** règle la hauteur des yeux (1,50 à 1,90 m, 1,70 m par défaut, mémorisée sur ce poste) ; la taille du personnage suit.

| Action | Clavier / souris |
|---|---|
| Avancer / reculer | Z ou W, ↑ / S, ↓ |
| Tourner (le personnage pivote, il marche toujours droit devant lui) | Q ou A, ← / D, → |
| Courir (× 2,5) | Maj, en même temps |
| Regarder en haut / en bas | R / F (ou Page↑ / Page↓) ; laser masqué : aussi glisser |
| Aller à un point | laser masqué, ou Ctrl maintenu : double-clic sur un sol — le personnage y est placé aussitôt |
| Distance de la caméra (3e personne) | molette ; en 1re personne, laser masqué : un pas |
| Replacer le personnage | **P**, ou **Personnage** quand on est déjà avec lui |

En **Orbite**, le personnage reste visible dans la scène (avec un anneau bleu et une flèche au sol indiquant sa direction) ; **Personnage** ramène la caméra à lui. **Visite** part de ses yeux. Un point de vue enregistré depuis le personnage est rejoué en visite, depuis le même œil. Le personnage n'est pas enregistré avec la maquette : il disparaît quand on change de modèle.

### Regarder, toucher un objet : étiquette, liasse de schémas, maquette détaillée

Dès que le personnage **regarde un objet à moins de 6 m** (en 1re personne : là où vous regardez, ou un peu plus bas ; en 3e personne : droit devant lui), l'objet est **sélectionné** (surligné en orange, détails dans le panneau de droite) et une **étiquette** apparaît avec son nom, son chemin dans l'arborescence et les raccourcis disponibles (bordure en pointillés tant qu'il est à distance). S'il arrive contre l'objet, à portée de bras, il **lève la main droite** vers lui.

| Raccourci | Action |
|---|---|
| **L**, clic molette ou Entrée | ouvre la **liasse des schémas électriques** du projet associé |
| **G** | ouvre la **maquette 3D détaillée de l'objet** (ex. l'export EPLAN d'une armoire de l'implantation) |
| **Retour arrière** (⌫) ou bouton **← maquette** | revient à la maquette précédente, le personnage à l'endroit où il était |

Les lignes de l'étiquette sont aussi cliquables.

*(Écran désactivé pour l'instant : L et G ouvrent directement la visionneuse de folios et la maquette.)* **L'écran du personnage** : en mode Personnage, **L** (liasse) et **G** (maquette de l'objet) n'ouvrent plus directement la visionneuse : un **grand écran** (type TV ou écran de projection) apparaît dans la scène, devant le personnage, légèrement sur sa droite et en hauteur, tourné vers lui. Il affiche :
- pour **L** : le folio de la liasse du projet associé. Pour changer de folio : les **flèches rondes ◀ ▶** sur les côtés de l'écran ou les boutons **◀ ▶** de son bandeau (clic), la **molette** sur l'écran, ou les touches **N** / **B** ;
- pour **G** : la maquette 3D détaillée de l'objet, qui tourne lentement.

**Un clic ailleurs sur l'écran** ouvre la visionneuse comme avant : la visionneuse de folios (sur le folio affiché), ou la maquette elle-même (bouton **←** pour revenir). Le pointeur sur l'écran : le cadre devient bleu et le laser s'y arrête. **Échap** ferme l'écran ; une nouvelle commande L ou G le remplace. L'écran reste à sa place quand le personnage se déplace.

**Champ de vision** (activé par défaut, mémorisé sur ce poste) :
- un **laser rouge** part du personnage (à côté de sa tête, ou sous vos yeux en 1re personne) vers l'objet regardé, avec un point d'impact ; sans objet regardé à moins de 6 m, il est pâle et va jusqu'à 6 m ;
- la **zone vue** est dessinée au sol en bleu translucide : 60° d'ouverture (30° de chaque côté), 6 m de profondeur, coupée par les murs ;
- les **noms des autres objets vus** dans cette zone (jusqu'à 8, les plus proches) s'affichent en petites étiquettes ; l'objet visé par le laser garde la grande étiquette avec les raccourcis.

**Clavier pour le personnage, souris pour le laser** : les flèches / ZQSD sont réservées au déplacement du personnage, la **souris** au laser. Laser affiché, le laser va des yeux du personnage vers le point sous le pointeur (un objet placé entre les deux arrête le faisceau) et suit le pointeur pendant la marche ; glisser ne fait pas tourner le personnage ; un clic sélectionne l'objet. **Ctrl** maintenu : la souris agit sur la **scène** et non plus sur le laser (qui reste où il était) — glisser pour faire tourner le personnage et regarder en haut / en bas, double-clic pour le placer aussitôt en un point, molette pour avancer / reculer d'un pas (en 1re comme en 3e personne) ; le curseur devient une main. Ctrl relâché : la souris dirige de nouveau le laser. Le laser porte à 15 m ; l'objet visé reçoit la grande étiquette (L : liasse, G : maquette). Pointeur hors de la vue : le laser revient dans l'axe du regard.

**Laser masqué** (touche **X**) : la souris sert alors au déplacement du personnage — glisser pour le faire tourner et regarder en haut / en bas, double-clic pour le placer aussitôt en un point, molette pour un pas (1re personne) ; l'étiquette revient à l'objet regardé.

**Afficher / masquer le laser** : touche **X**. **Finesse du laser** : liste **Finesse laser** (1, 3, 8, 16 ou 30 mm, mémorisée sur ce poste) ou touches **+** / **−** ; à distance, le faisceau garde au moins un pixel d'épaisseur pour rester visible. **Maj + X** (ou le bouton **🔦 Champ de vision**) affiche ou masque la zone au sol et les petites étiquettes.

**Liasse** : la visionneuse affiche tous les folios du **projet schématique associé à la maquette** (panneau de droite, « Projet associé »), dans l'ordre :

- liste des folios à gauche ; **◀ ▶** ou les flèches du clavier pour passer d'un folio à l'autre ;
- molette pour zoomer sur le folio ; une fois zoomé, **glisser avec le bouton droit (ou la molette enfoncée)** pour le déplacer — le bouton gauche ne le déplace pas ; double-clic ou **Ajuster** pour revenir à la vue entière ;
- la fenêtre se **déplace** en glissant sa barre de titre et se **redimensionne** par son coin en bas à droite (position et taille mémorisées sur ce poste) ; **⛶** ou un double-clic sur sa barre la passe en plein écran et inversement ;
- **Imprimer / PDF** met tous les folios en page (A3 paysage, un par page) : choisissez « Enregistrer au format PDF » dans la fenêtre d'impression pour obtenir le PDF de la liasse ;
- **Échap** ou **×** ferme la visionneuse.

Si la maquette n'est associée à aucun projet, ou si elle est associée à un projet sans schéma, la visionneuse le dit et n'affiche pas de folio.

**Maquette détaillée** : un objet est relié à une autre maquette de la base
- **automatiquement** si une maquette porte le même nom que l'objet ou que l'un de ses parents (ex. objet « Armoire_TGBT » ↔ maquette « Armoire TGBT.glb ») ;
- sinon **manuellement** : **G** sur un objet non relié ouvre la liste des maquettes de la base (avec recherche) ; choisissez-en une, la liaison est enregistrée avec la maquette (partagée) et la maquette détaillée s'ouvre. Pour changer ou supprimer une liaison : **Maj + G** rouvre cette liste (bouton **Délier**).

L'enregistrement des liaisons avec la maquette demande un serveur EtapX à jour (redémarré) ; sinon la liaison est gardée sur ce poste seulement et un message le signale.

### Aller à un objet ou à une localisation

Le champ **📍 Aller à…** de la barre d'outils (maquette ouverte) accepte le **nom d'un objet** de la maquette (liste de suggestions pendant la saisie) ou le **repère d'une localisation** d'EtapX Model liée à cette maquette (+TO, =A1…, ou son libellé) :
- **Entrée** (ou 📍) : le personnage est **placé devant** l'objet, du côté le plus proche, sur le sol, tourné vers lui et le regard sur l'objet (le mode Personnage s'active au besoin) ;
- **Maj+Entrée** (ou 🚶) : le personnage **y va à pied**. Un chemin est calculé sur le sol à son niveau, en contournant les obstacles, puis suivi avec les collisions habituelles ; à l'arrivée il se tourne vers l'objet. Une touche de déplacement interrompt la marche. S'il n'y a pas de chemin à pied (autre niveau, trop loin, passage trop étroit), il est placé directement.

Les mêmes actions sont proposées pour l'**objet sélectionné** (clic dans la vue ou dans l'arborescence) : boutons **📍 Placer devant** et **🚶 Y aller** dans le panneau de droite. Pour aller à un point quelconque du sol : double-clic (laser masqué, ou Ctrl maintenu).

### Axe vertical et unités du fichier

Le format glTF prévoit l'axe **Y vers le haut** et le **mètre**, mais beaucoup de fichiers ne le respectent pas : exports **Z vers le haut** (trimesh, certains logiciels de CAO) ou en **millimètres** (armoires et machines exportées depuis la CAO). Une maquette mal orientée apparaît couchée (la grille est verticale) et le personnage ne peut pas s'y poser ; une maquette en millimètres paraît 1000 fois trop grande, et le personnage y est minuscule.

La visionneuse **détecte** l'axe vertical (d'après une caméra du fichier, sinon d'après l'orientation des surfaces horizontales) et les unités (une maquette de plus de 100 unités de haut est considérée en millimètres). Le résultat est affiché en haut du panneau de droite, listes **Axe vertical** (Auto, Y, Z) et **Unités** (Auto, m, cm, mm, pouce, pied) : si la détection se trompe, choisissez la bonne valeur, la maquette est rechargée. Ce choix est mémorisé par maquette sur ce poste. Les dimensions et positions affichées sont alors en mètres, dans le repère corrigé. Les points de vue enregistrés avant un changement de repère ne correspondent plus et sont à refaire.

## Masquer des objets, isoler, rayons X

- **Masquer** : l'œil 👁 au début de chaque ligne de l'arborescence masque l'objet et tout ce qu'il contient (un bâtiment, un faux plafond, une armoire…) ; les lignes masquées sont grisées et barrées, un nouveau clic sur l'œil les réaffiche. **🙈 Masquer** dans l'objet sélectionné (touche **H**) fait de même. **Tout afficher** (sous le filtre de l'arborescence, ou dans le bandeau en haut à gauche de la vue, ou **Maj+H**) réaffiche tout. Un objet masqué ne gêne plus non plus le personnage, les clics ni le laser. Les objets masqués sont retenus pour chaque maquette sur ce poste ; le fichier GLB n'est jamais modifié.
- **◎ Isoler** (touche **I**) : seul l'objet sélectionné reste affiché.
- **🩻 Rayons X** (touche **J**) : le reste de la maquette devient transparent et grisé, l'objet sélectionné reste en couleur — on suit un fil à travers les armoires, les chemins de câbles et les murs.
- Isoler et Rayons X suivent la sélection ; un bandeau en haut à gauche de la vue le rappelle, **×** ou **Échap** revient à la vue normale.
- **🔀 Tenant / aboutissant** passe automatiquement en rayons X pendant que ses vues sont ouvertes, pour voir le cheminement du fil de bout en bout.

## Projets schématiques et non schématiques

Une maquette peut être associée à n'importe quel projet : la liste **Projet associé** (et le filtre des projets) les regroupe en **Projets schématiques (EtapX Schematic)** et **Projets non schématiques** (projets de suivi de EtapX Manage). Pour un projet non schématique, **Ouvrir dans EtapX Schematic** n'est pas proposé : il n'a pas de schéma.

## Maquettes d'un projet et de ses sous-projets

Comme dans EtapX Model, choisir un projet dans le filtre **Projet** montre ses maquettes **et celles de ses sous-projets** (à tous les niveaux). Quand il y en a plusieurs, l'écran central passe en **Toutes les maquettes** : une zone par projet, dans l'ordre de l'arborescence (le projet, puis ses sous-projets en retrait, marqués **Sous-projet**), et dans chaque zone une carte par maquette avec son aperçu.

- **Choisir un autre projet** dans le filtre change les maquettes affichées.
- **Cliquer une maquette** l'ouvre et **active son projet** : le filtre passe sur ce projet, et l'assistant IA et les annotations travaillent sur lui.
- Le bouton **Toutes les maquettes** (sous **Importer un GLB…**, quand la liste compte au moins deux maquettes) affiche ou ferme ces zones ; × revient à la maquette ouverte.

Les aperçus sont calculés dans le navigateur à l'ouverture des zones, puis gardés pendant la session.

## Caméras enregistrées dans le GLB

Si le fichier contient des caméras (glTF `cameras`, posées par le logiciel d'export : vue de présentation, vue de dessus…), la maquette s'ouvre sur **la première caméra** : même position, même direction et même angle de champ vertical. Toutes les caméras sont listées sous **Caméras du modèle** (📷) ; un clic y ramène la vue. Une caméra orthographique (vue de dessus, de face…) est rendue en perspective avec un cadrage équivalent. L'inclinaison latérale (roulis) d'une caméra n'est pas reproduite : la vue garde la verticale. Un point de vue enregistré (**+ Vue**) garde aussi l'angle de champ. Sans caméra dans le fichier, la maquette s'ouvre en vue d'ensemble, comme avant.

## Points de vue et visite guidée

La section **Points de vue** du panneau de droite garde des vues de la maquette, enregistrées avec elle (communes à tous les utilisateurs de la base) :

- **+ Vue** enregistre la position actuelle de la caméra (en orbite ou en visite) sous un nom ;
- un clic sur un point de vue y amène la caméra, en douceur, dans le bon mode ;
- **↑ / ↓** changent l'ordre, **✎** renomme, **×** supprime ;
- **▶ Visite guidée** enchaîne les points de vue dans l'ordre (déplacement animé puis pause de 1,5 s sur chacun) ; **Arrêter**, un clic dans la vue ou une touche de déplacement l'interrompent.

## Animations contenues dans le fichier

Si le GLB contient des animations (porte qui s'ouvre, convoyeur, machine qui tourne…), une barre apparaît en bas de la vue :

- la liste choisit une animation, ou **Toutes les animations** en même temps ;
- **▶ / ⏸** lance ou met en pause, le curseur place l'animation à un instant donné ; **En boucle** la relance à la fin ;
- les objets animés restent sélectionnables à leur position du moment.

Sont joués les déplacements, rotations et changements d'échelle des objets (interpolations linéaire, par paliers et spline cubique). Les déformations (squelettes, morphing) ne sont pas jouées. Sans animation lancée, la maquette est dans sa position de repos.

## Le panneau de droite

- **Maquette** : projet associé, fichier, taille, dimensions hors tout (L × H × P), nombre de nœuds, maillages, triangles, matériaux, animations et logiciel d'origine.
- **Points de vue** : voir plus haut.
- **Arborescence** : les objets (nœuds) du fichier avec leur nom et leur nombre de triangles ; un nœud sans nom prend le nom de son maillage. Le champ **Filtrer les objets…** garde les objets dont le nom contient le texte, avec leurs parents ; les objets trouvés sont en gras. **Entrée** localise le premier objet trouvé.
- **Localiser un objet** : un clic dans l'arborescence sélectionne l'objet et le localise dans la vue 3D : la caméra le cadre (vue orbite, avec un peu de contexte autour), il **clignote** en jaune quelques secondes et un **repère pulsant avec son nom** l'entoure, visible même s'il est caché derrière d'autres objets. La case **🎯 Zoomer sur l'objet choisi** (sous le filtre) désactive le cadrage : l'objet clignote seulement. En mode Visite ou Personnage, la caméra ne bouge pas : l'objet clignote et le repère le montre. Le bouton **🎯 Localiser** de l'objet sélectionné refait la même chose ; double-clic = cadrer serré.
- **Tenant / aboutissant d'un câble** : un câble, un fil ou un chemin de câbles sélectionné, le bouton **🔀 Tenant / aboutissant** de l'objet sélectionné ouvre deux vues à droite de la scène, chacune zoomée de près sur le point de connexion d'une extrémité (le bout du fil, vu de côté sans obstacle devant), tandis que la vue principale cadre tout le cheminement (repères **Tenant** en vert et **Aboutissant** en rouge). Chaque vue indique l'équipement le plus proche de son extrémité (« près de « Armoire TGBT A » »). Dans une vue : molette = zoom, glisser = tourner autour de l'extrémité, double-clic = recentrer. **⇄** inverse tenant et aboutissant, **×** ferme les deux vues. Les extrémités sont les deux points les plus éloignés **en suivant le câble** (pas à vol d'oiseau) : un câble qui monte au chemin de câbles, le longe puis redescend près de son départ est bien traité ; les morceaux séparés d'un même objet sont raccordés. Le titre donne la longueur approximative le long du câble. Si une extrémité est fausse, **📍** dans sa vue puis un clic sur le bon point dans la vue principale la corrige. Le sens tenant → aboutissant est une proposition, à inverser au besoin.
- **Objet sélectionné** : nom, chemin dans l'arborescence, dimensions et centre (x, y, z en mètres), triangles et matériaux. La section **Dans le modèle** dit ce que le modèle (EtapX Model) sait de l'objet : son type, ses relations (fait partie de la fonction, situé dans la localisation, monté sur, relie — et dans l'autre sens : comprend, contient, supporte, relié par ; un clic sur un objet de la maquette le sélectionne), son projet d'origine et son historique. Un clic sur une pièce d'un objet (un de ses maillages) montre l'objet du modèle auquel elle appartient (ligne **Objet du modèle**). En bleu, les objets de la maquette (un clic les sélectionne) ; en noir, ceux qui n'y ont pas de nœud (fonction, localisation, autre maquette, appareil du schéma). Un objet non validé (« Par règles » / « Identifier ») ou d'une maquette réinitialisée n'y est pas.

Chaque chapitre (**Maquette**, **Points de vue**, **Caméras du modèle**, **Arborescence**, **Objet sélectionné**, **Annotations**) se plie ou se déplie d'un clic sur son titre ; le navigateur retient ce choix.

## Limites actuelles

- L'**identification automatique des équipements** (IA) n'est pas encore disponible : l'arborescence et les noms viennent du fichier.
- Les **textures** ne sont pas affichées : chaque objet prend la couleur de base de son matériau.
- La géométrie **compressée** (Draco, meshopt) ne peut pas être affichée : le panneau le signale. Réexportez la maquette sans compression.
- Seuls les triangles sont dessinés (pas les lignes ni les points) ; la transparence n'est pas rendue.
- L'affichage 3D demande un navigateur avec **WebGL2** (navigateurs récents).
