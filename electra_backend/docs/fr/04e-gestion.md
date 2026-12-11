# EtapX Manage

EtapX Manage est le module de **gestion des projets**. Ouvrez-le depuis le nom du produit dans la barre de titre (**EtapX Schematic ▾ › EtapX Manage**). La barre de titre et ses menus restent ; le bandeau et l'éditeur laissent la place au tableau de bord.

Les données de gestion (fiche, versions, tâches, jalons, livrables) sont enregistrées à côté du projet : elles ne modifient jamais le schéma.

## Projets et sous-projets, type de projet et schéma

Un projet EtapX Manage peut être décomposé en **sous-projets**, sur autant de niveaux que nécessaire (8 au plus) : par exemple « Site Usine Nord » › « Génie civil », « Armoire TGBT », « Armoire pompage ». Cette hiérarchie n'existe que dans EtapX Manage.

Chaque projet a un **type de projet** : Management, Ingénierie système (System engineering), Ingénierie installation (Installation engineering), Fabrication (Manufacturing), Gouvernance et coordination, Gestion des coûts et achats (Cost Management and Procurement), Essais et mise en service (Testing and Commissioning) — ou tout autre type saisi librement (il est ensuite proposé pour les autres projets). L'assistant IA peut proposer le type d'un projet, y compris un type nouveau quand aucun ne convient.

Indépendamment de son type, chaque projet est **schématique** ou **non schématique** (champ **Schéma**) :

- **Schématique** : le projet a un schéma ; il s'ouvre dans EtapX Schematic (**↗ Design**, **Ouvrir dans EtapX Schematic**) et a des folios, une DRC, des versions et un historique ;
- **Non schématique** : un projet de suivi seulement (fiche, attributs, documents, tâches, jalons, livrables, sous-projets). Il n'apparaît **pas** dans EtapX Schematic et n'a ni versions ni historique ; l'assistant IA n'y modifie pas de schéma.

**Nouveau projet** (tableau de bord) ou **Nouveau sous-projet** (onglet Sous-projets) demande le titre, le type de projet, schématique ou non, et le projet parent. Un projet schématique continue dans l'assistant de création de EtapX Schematic ; un projet non schématique est créé directement.

- **Tableau de bord** : les projets s'affichent en arbre (▾ / ▸ pour déplier ou replier) avec leur type et, dans la colonne **Schéma**, une icône : symbole de schéma bleu = schématique, symbole barré grisé = non schématique (le libellé s'affiche au survol) ; la recherche porte aussi sur le type. Le bouton **Colonnes** affiche ou masque les colonnes (Type, Schéma, Client, N° d'affaire, Statut, Version, Folios, Éléments, DRC, Tâches, Prochain jalon, Livrables, Modifié) ; **Tout afficher** les rétablit. Le choix est mémorisé dans le navigateur. La colonne Projet et les actions restent toujours visibles. Sur un projet parent, les tâches et livrables sont cumulés sur toute la branche (Σ). Une recherche ou un filtre de statut affiche une liste à plat.
- **Fiche** : **Type de projet**, **Schéma** et **Projet parent** se modifient dans le formulaire (un projet ne peut pas être rattaché à l'un de ses propres sous-projets). Rendre non schématique un projet schématique demande une confirmation : son schéma est conservé, mais il disparaît de EtapX Schematic jusqu'à ce qu'il redevienne schématique.
- **Sous-projets** (onglet) : la liste des sous-projets directs, **Nouveau sous-projet**, **Rattacher un projet existant…**, et × pour détacher un sous-projet. Le chemin du projet (fil d'Ariane) s'affiche au-dessus du titre ; chaque élément ouvre la fiche correspondante.

## Tableau de bord

Une ligne par projet de la base :

| Colonne | Contenu |
|---|---|
| Projet | titre, client et n° d'affaire |
| Statut | Brouillon, En cours, En validation, Livré (ou Corbeille) |
| Version | la dernière version du projet ; « modifiée » si le schéma a changé depuis |
| Folios, Éléments | comptés dans la révision actuelle du projet |
| DRC | erreurs (en rouge) et avertissements (+n) du contrôle des règles sur la révision actuelle |
| Tâches | tâches ouvertes / total, et ⚠ le nombre de tâches en retard |
| Prochain jalon | le premier jalon non atteint, par échéance (en rouge s'il est dépassé) |
| Livrables | émis / total |
| Modifié | date de la dernière modification du schéma |
| ↗ Design | ouvre ce projet dans EtapX Schematic |
| ✎ | renomme le projet (titre du projet dans EtapX Schematic et dans la liste des projets) |
| 🗑 | supprime le projet après confirmation : il part dans la corbeille et peut être restauré ; dans la corbeille, le supprime définitivement (nouvelle confirmation) |

La recherche porte sur le titre, le client, l'affaire et le chef de projet ; la liste **Statut** filtre ; **Afficher la corbeille** ajoute les projets mis à la corbeille. Le projet ouvert dans EtapX Schematic est marqué d'un trait bleu. Un clic sur une ligne ouvre la fiche du projet.

En haut à droite :

- **Nouveau projet** ouvre l'assistant de création de EtapX Schematic (titre, auteur, cartouche, folios, variables) ; le projet créé s'affiche ensuite dans sa fiche.
- **Importer** importe un projet existant (.qet), puis affiche sa fiche.

Avec **Afficher la corbeille**, **Vider la corbeille** supprime définitivement tous les projets de la corbeille (après confirmation).

## Fiche projet

En haut : le titre (✎ à côté le renomme sur place : Entrée valide, Échap annule), le statut, la dernière version, **Ouvrir dans EtapX Schematic**, et les indicateurs (version, folios, éléments, anomalies DRC, tâches ouvertes et en retard, livrables émis, révisions). En revenant à EtapX Schematic par le sélecteur de modules, c'est le projet de la fiche ouverte qui est affiché.

Dans EtapX Schematic, le bouton **‹ EtapX Manage** de la barre de titre (à droite du nom du module) ramène à l'endroit d'où l'on vient : la même fiche, sur le même onglet. Ce bouton apparaît chaque fois qu'on arrive dans EtapX Schematic depuis un autre module (EtapX Catalog, 3DInsight…) et ramène à ce module.

- **Fiche** : statut, client, n° d'affaire, **n° de version** (saisi librement, ex. V2.1 ; pour un projet EtapX Schematic, la dernière version figée dans l'onglet Versions est affichée en priorité), chef de projet, dates de début et d'échéance, **titre du projet**, **présentation du projet** — un éditeur de texte avec sa barre d'outils : gras, italique, souligné, barré (Ctrl+B / I / U), titre, sous-titre, paragraphe, listes à puces ou numérotées, citation, lien (https, http ou mailto), effacer la mise en forme, annuler / rétablir ; la zone s'agrandit en tirant son coin ; un texte collé l'est sans sa mise en forme d'origine — puis les **attributs du projet** — comme les caractéristiques d'un équipement : une ligne par attribut (nom, valeur, unité), **Ajouter un attribut**, × pour en retirer un ; les noms déjà utilisés dans les autres projets sont proposés. Les variables du projet (`%{nom}` des cartouches) se modifient dans EtapX Schematic (Propriétés du projet). Un seul bouton **Enregistrer** enregistre le tout. **Nettoyer le projet** retire de la collection du projet les symboles qui ne sont plus utilisés. Un projet de la corbeille propose **Restaurer le projet** ou **Supprimer définitivement**.
  - **Documents du projet** : joignez le cahier des charges, le descriptif client, l'offre… (**Joindre un document** ou glisser-déposer ; tout format, 200 Mo au plus par fichier). Un clic sur le nom l'ouvre ou le télécharge ; × le supprime (après confirmation). **✦ Analyser** confie le document à l'assistant IA (PDF, Word .docx, Excel .xlsx, texte, images, export SEE Electrical .s2z, maquette SEE 3D Panel .s3z ; les autres formats sont seulement conservés). Un fichier .s2z a aussi un bouton **Visualiser** (SEE Schematic Studio).
- **Versions** : une version fige l'état du schéma à un instant donné (la révision actuelle du modèle) sous un nom — par exemple A, B ou V1.0 — avec un objet (« Émis pour approbation »), un état (Brouillon, Émise, Validée, Obsolète) et un auteur. Le nom proposé est le suivant de la dernière version (A → B, V1.0 → V1.1) ; deux versions d'un projet ne peuvent pas porter le même nom. Pour chaque version : la date, le contenu figé (folios, éléments, erreurs DRC) et
  - **.qet** : télécharge le projet tel qu'il était à cette version ;
  - **PDF** : imprime les folios de cette version ;
  - **Restaurer** : remet le schéma dans l'état de la version (une nouvelle révision : rien n'est perdu) ;
  - **Copier en projet** : crée un nouveau projet « titre — version » à partir de cette version.

  La version qui correspond au schéma actuel est marquée **État actuel**. Quand le schéma a changé depuis la dernière version, la fiche et le tableau de bord l'indiquent (« modifiée »).
- **Tâches** : une ligne d'ajout (intitulé, responsable, échéance, jalon), puis le tableau des tâches. Chaque champ se modifie directement dans le tableau ; la case à cocher termine la tâche. Une tâche non terminée dont l'échéance est passée est signalée en rouge.
- **Jalons** : intitulé, échéance, état (Prévu / Atteint) et l'avancement des tâches rattachées. Supprimer un jalon garde ses tâches, sans jalon.
- **Livrables** : intitulé, type (folios, nomenclature, borniers, liste de câblage, export PDF, export DXF / DWG, fichier projet, autre), **indice**, état (À produire / Émis / Validé) et date d'émission (remplie automatiquement au passage à Émis). **Indice suivant** passe à l'indice suivant (A → B, 1 → 2) et remet le livrable à produire.
- **Historique** : chaque révision du schéma, de la plus récente à la plus ancienne (date, modification, nombre de changements, anomalies DRC). **Restaurer** revient à l'état d'une révision antérieure en créant une **nouvelle** révision : rien n'est perdu, et la restauration peut elle-même être annulée.

## Assistant IA

Le bouton **etap AI assistant** de la fiche ouvre l'assistant IA à droite de la fiche : le même panneau que dans EtapX Schematic (même présentation, même conversation, mêmes réglages, pièces jointes et dictée, même **tableau de bord**), centré sur le projet de la fiche. Son tableau de bord porte sur la gestion : questions suggérées (avancement, retards, prochain jalon, livrables, sous-projets, risques), indicateurs clés (tâches et retards, prochain jalon, livrables, version, sous-projets, documents — plus le schéma et la DRC pour un projet EtapX Schematic), actions recommandées (replanifier les tâches en retard, analyser un document pas encore analysé, compléter la fiche, préparer le planning, définir les livrables, créer la version suivante) et invites rapides (point d'avancement hebdomadaire…). Il connaît la fiche, les tâches, jalons, livrables, versions et documents du projet :

- questions : « Résume l'avancement du projet », « Quelles tâches sont en retard ? », « Faut-il créer une nouvelle version ? » ;
- planning à partir d'un document : **✦ Analyser** sur un document du projet le joint à la conversation ; l'assistant le résume et propose de compléter la fiche (client, échéance, description), les jalons, les tâches (rattachées aux jalons) et les livrables.

L'assistant ne modifie rien lui-même : ses modifications arrivent sous forme de **proposition** (la liste des changements) que vous **appliquez** ou **rejetez**. Les dates qu'il propose sont des hypothèses à vérifier. Le bouton × ou ✦ Assistant IA referme le panneau ; il retrouve sa place dans EtapX Schematic quand vous changez de module.

Sans moteur LLM configuré (mode hors-ligne), l'assistant répond aux questions d'avancement à partir des données de gestion ; l'analyse de documents et les propositions de planning demandent Claude ou LiteLLM (⚙ Réglages de l'assistant).

Les dates suivent le format de la langue de l'interface. Supprimer définitivement un projet supprime aussi ses données de gestion.

## Assistant IA du tableau de bord

Le bouton **etap AI assistant** du tableau de bord ouvre le même assistant à droite de la liste des projets, cette fois pour **l'ensemble des projets** : état du portefeuille, projets en retard, jalons des deux prochaines semaines, projets à échéance dépassée, fiches incomplètes, projets schématiques avec erreurs DRC. Son tableau de bord propose par exemple « Faire le point sur « Achats armoires » » pour un projet en retard : l'assistant ouvre alors ce projet et propose un replanning, à appliquer ou rejeter. En ouvrant une fiche, le panneau suit et passe sur ce projet ; en revenant au tableau de bord, il repasse sur l'ensemble des projets. La largeur de la colonne se règle comme dans la fiche.

## SEE Schematic Studio (fichiers S2Z)

Le type de données **SEE Schematic Studio** est destiné aux dossiers réalisés avec SEE Electrical (IGE+XAO) : le projet n'a pas de schéma EtapX Schematic, ses schémas sont les exports **.s2z** joints à ses documents.

- Choisissez **SEE Schematic Studio — visionneuse de fichiers S2Z** dans **Type de données** (nouveau projet, fiche, éditeur de modèle). L'icône orange de la colonne Type de données, ou le bouton **Ouvrir dans SEE Schematic Studio** de la fiche, ouvre la visionneuse dans un nouvel onglet. Le bouton **Visualiser** d'un document .s2z l'ouvre sur ce fichier.
- La visionneuse affiche les pages du dossier (traits, symboles, textes, cartouches, images) : liste des pages avec numéro et titre, page précédente / suivante (‹ ›, Page préc. / Page suiv.), zoom à la molette, déplacement à la souris, **Ajuster**. Les renvois de folio (ex. « 060-03 ») sont cliquables.
- Le survol d'un symbole affiche son repère et ses attributs ; un clic les affiche dans le panneau **Infos** avec les attributs de la page et du dossier et la liste des composants de la page. La **recherche** porte sur les repères, leurs attributs et les textes de toutes les pages.
- **Ajouter un .s2z** range un fichier dans les documents du projet. Plusieurs fichiers : choisissez-les dans la liste en haut.
- La visionneuse est en lecture seule : elle ne modifie pas le dossier SEE. L'assistant IA lit aussi ces fichiers (**✦ Analyser**).

## Modèles de structure de projet

Un **modèle** reprend la structure d'un projet : le projet, ses sous-projets à tous les niveaux et, au choix, leurs jalons, tâches et livrables. Les dates deviennent des décalages en jours depuis le début du projet (J+). Le client, l'affaire, les statuts, les versions et les documents ne sont pas repris.

- **Créer un modèle** : dans la fiche d'un projet, bouton **Enregistrer comme modèle** (nom, description, avec ou sans jalons / tâches / livrables).
- **Gérer les modèles** : bouton **Modèles** du tableau de bord. Pour chaque modèle : **Créer un projet**, **Modifier**, **Supprimer**. L'éditeur permet de renommer le modèle, changer sa description, renommer les projets, choisir schématique ou non, ajouter ou retirer des sous-projets, des jalons, des tâches et des livrables, et régler les échéances (J+).
- **Créer un projet depuis un modèle** : bouton **Créer un projet** d'un modèle (titre, date de début, projet parent éventuel), ou le choix **Modèle de structure** de la fenêtre **Nouveau projet**. Toute l'arborescence est créée ; les dates partent de la date de début.

Supprimer ou modifier un modèle ne change pas les projets déjà créés.

## Créer une structure avec l'assistant IA

L'assistant peut créer une structure complète en **une seule proposition**, à appliquer ou rejeter : un projet, ses sous-projets à tous les niveaux et leurs jalons, tâches et livrables (par exemple « crée le projet Usine Lyon avec deux lots, et pour chaque lot les jalons études, fabrication, mise en service »). Il peut aussi utiliser les modèles : « crée le projet Usine Grenoble à partir du modèle Usine type, début le 4 janvier », « enregistre ce projet comme modèle », « supprime le modèle X ». Rien n'est appliqué sans votre accord.

Les mêmes opérations sont disponibles par l'API : `POST /manage/projects/{id}/actions` (`{id}` = `-` sans projet courant), `GET|POST /manage/templates`, `GET|POST|DELETE /manage/templates/{tid}`, `POST /manage/templates/{tid}/instantiate`.
