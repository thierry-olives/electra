# Journal des versions EtapX

Version affichée : (AA).nn.yy.zzzz — AA millésime (année civile, automatique), nn version majeure,
yy évolution fonctionnelle, zzzz correctif. Les numéros sont incrémentés automatiquement au démarrage
du serveur (electra_backend/version.py) à partir des lignes ci-dessous.

Chaque livraison ajoute UNE ligne sous « À venir », avec son type :

- `[structure]` changement de la structure des données (schéma de la base) → version majeure
- `[fonction]` nouvelle fonctionnalité ou évolution fonctionnelle → évolution (yy)
- `[correctif]` correction de bug uniquement → correctif (zzzz)

Un changement de schéma de base est aussi détecté automatiquement, même sans ligne `[structure]`.

## À venir

## (26).18.0.1 — 2026-12-11

- [correctif] EtapX 3DInsight : un clic sur une pièce d'un objet montre tout de suite l'objet du modèle (son parent), sans second clic ; un bornier déduit de ses bornes se sélectionne depuis « Dans le modèle » ; le type affiche le nom de la sous-catégorie

## (26).18.0.0 — 2026-12-11

- [structure] Libre-service : inscription d'une nouvelle organisation en essai depuis la page de connexion (« Essayer gratuitement », fermée par défaut, ouverte par l'administrateur plateforme dans Paramètres ou par ETAPX_SELF_SIGNUP, durée réglable, 30 jours par défaut) ; page « Membres de l'organisation » où son administrateur invite ses collègues (lien valable 14 jours, envoyé par e-mail si un serveur SMTP est configuré), change leur rôle et les retire ; puce « Essai · n j » dans la barre de titre ; un essai terminé laisse les données consultables et refuse toute modification (TRIAL_EXPIRED) jusqu'à prolongation ou abonnement, réglés par l'administrateur plateforme (base plateforme : colonnes plan / trial_ends, table platform_org_invites)

## (26).17.1.0 — 2026-12-11

- [fonction] Toute interprétation alimente le modèle : à la validation, les objets de la maquette y sont reliés à leur fonction, leur localisation et leur support comme l'interprétation les rattache (et les localisations entre elles) ; le schéma y entre aussi ; l'Arbre d'EtapX Model devient une vue du modèle, avec la liste des objets comme 3ᵉ vue (l'onglet Objets disparaît) ; EtapX 3DInsight montre ce que le modèle dit de l'objet sélectionné ; les chemins de câbles aux segments de même nom entrent dans le modèle

## (26).17.0.0 — 2026-12-11

- [structure] Structure des données modifiée (détectée automatiquement)

## (26).16.0.0 — 2026-12-11

- [structure] Structure des données modifiée (détectée automatiquement)

## (26).15.8.0 — 2026-12-11

- [fonction] EtapX Model : onglet « Objets » — les objets du modèle autres que fonctions et localisations (appareils, bornes, fils, câbles, rails, sous-catégories…) avec leur type, code, projet d'origine et relations, filtrés par type et par la recherche, et un bouton « 3D » qui montre l'objet dans EtapX 3DInsight ; GET /model/projects/{id} donne aussi les noms des sous-catégories (7 langues)

## (26).15.7.2 — 2026-12-11

- [correctif] EtapX Model, rapport de conformité : il reprend ce que la dernière interprétation de la maquette a calculé (sans attendre la validation) ; après une réinitialisation, il reste « Modèle vide » jusqu'à la prochaine interprétation ; le rapport indique la date de cette interprétation

## (26).15.7.1 — 2026-12-11

- [correctif] EtapX Model, rapport de conformité : il porte sur le modèle (objets validés, localisations existantes) et non plus sur toute la maquette ; un modèle réinitialisé ou jamais validé donne « Modèle vide », sans écart ; le périmètre (objets, localisations) figure dans le rapport

## (26).15.7.0 — 2026-12-10

- [fonction] EtapX Model : bouton « Rapport de conformité » — l'analyse est relancée avec les normes du projet et mise en forme (produit et version, organisation, projet, environnement, maquette, date, personne qui le lance, référence, statut général, résultat par norme, écarts par contrôle, exigences hors maquette), exportable en PDF, HTML, Excel (.xlsx), CSV et JSON (nouveau `conformity_report.py`, route POST /warehouse/projects/{id}/conformity-report, droit de lecture) ; le statut n'est plus répété sur le titre « Conformité aux normes » (7 langues)

## (26).15.6.0 — 2026-12-10

- [fonction] EtapX Model, normes de l'analyse : des avertissements seuls ne rendent plus une norme non respectée — statut orange « Respect des normes avec avertissements » ; le rouge « Non-respect des normes » est réservé aux erreurs (7 langues)

## (26).15.5.0 — 2026-12-10

- [fonction] EtapX Model, normes de l'analyse : statut général « Respect des normes » (vert, aucun avertissement) / « Non-respect des normes » (rouge) sur les normes et la conformité ; par norme, statut ✔ / ✖, avertissements en orange, informations en bleu ; la liste des normes ne s'affiche à côté du titre que section fermée (7 langues)

## (26).15.4.0 — 2026-12-10

- [fonction] EtapX Model, normes de l'analyse : chaque norme cochée porte un drapeau rouge (nombre d'avertissements), vert (aucun) ou gris (rien de lisible dans la maquette 3D), avec ses informations à part (7 langues)

## (26).15.3.0 — 2026-12-10

- [fonction] EtapX Model, interprétation de la maquette numérique : le filtre cherche aussi dans les titres des groupes et des domaines (« Localisations » affiche tout le groupe), le compteur indique le nombre d'éléments affichés, et une info-bulle explique où le filtre cherche (7 langues)

## (26).15.2.1 — 2026-12-10

- [correctif] EtapX Model : la réinitialisation d'une maquette numérique vide le modèle de ses objets, même quand ses synchronisations S3D sont gardées ; les objets synchronisés y reviennent à la prochaine validation (« Par règles » / interprétation de la maquette)

## (26).15.2.0 — 2026-12-10

- [fonction] EtapX Model, interprétation de la maquette numérique : « Conformité aux normes » devient une section repliable, avec des cases pour filtrer les avertissements et les informations ; la case « Masquer les éléments existants ou validés » indique combien d'éléments elle masque et se grise quand tout est nouveau (7 langues)

## (26).15.1.0 — 2026-12-10

- [fonction] EtapX Admin : « Droit de publication » Oui / Non par rôle (Oui par défaut pour Administrateur et Responsable de projet, toujours Oui pour Administrateur, changement inscrit au journal) ; EtapX Trace : les « versions publiées » deviennent les « versions scellées du schéma » (« Sceller une version du schéma »), pour ne pas les confondre avec la future publication du modèle (7 langues, aide en ligne mise à jour)

## (26).15.0.0 — 2026-12-09

- [structure] Modèle, lot 2 « Mise à jour du modèle » : les maquettes numériques (classes validées par les règles, données des synchronisations S3D) écrivent leurs objets et leurs relations (monté sur, fait partie de, situé dans, relie) dans le modèle, après chaque identification, synchronisation, réinitialisation ou suppression, et à la demande (bouton « Mettre à jour le modèle » d'EtapX Model) ; un objet que d'autres ont modifié depuis n'est pas écrasé : l'écart va dans un rapport d'impact (nouvelle table `model_impacts`) où l'on choisit « Appliquer » ou « Garder le modèle » ; EtapX Admin : « Analyse du jumeau numérique » devient « Mise à jour du modèle » (7 langues)

## (26).14.1.0 — 2026-12-09

- [fonction] EtapX Model : « Réinitialiser tout le modèle » depuis le projet de plus haut niveau — toutes les maquettes numériques de la hiérarchie sont réinitialisées d'un coup (option : synchronisations aussi ; rien n'est fait si l'une d'elles est verrouillée par son cycle de vie) (7 langues)

## (26).14.0.0 — 2026-12-08

- [structure] Le modèle (lot 1, fondation — voir GLOSSARY.md, docs/adr/0001 et 0002) : un seul modèle par hiérarchie de projets, lié au projet de plus haut niveau ; nouvelles tables model_objects, model_relations et model_changes (journal de chaque changement : qui, quand, source, avant → après) ; chaque projet de la hiérarchie y apporte sa contribution et chaque objet garde son projet d'origine ; les fonctions et localisations d'EtapX Model (fl_nodes) y sont recopiées et suivies ; API /model/projects/{id} (modèle, objets avec historique, journal, changements) sous le droit EtapX Model

## (26).13.5.0 — 2026-12-06

- [fonction] EtapX 3DInsight : l'arborescence des objets peut s'ancrer dans une colonne à gauche de la scène (bouton ⇤, ou glisser la fenêtre flottante contre le bord gauche), en plus de l'inspecteur et de la fenêtre flottante ; colonne redimensionnable par sa bordure, choix et largeur mémorisés par le navigateur.

## (26).13.4.1 — 2026-12-05

- [correctif] EtapX Model et EtapX 3DInsight se mettent à jour l'un l'autre sans rechargement (F5) : une réinitialisation ou une validation (« Par règles », interprétation) dans l'un relit la maquette dans l'autre

## (26).13.4.0 — 2026-12-05

- [fonction] EtapX Model : l'arbre lit la maquette comme l'explorateur de 3DInsight — seuls les objets validés (« Par règles » / interprétation) y sont rattachés, aucun après une réinitialisation ; bouton « Réinitialiser » sous « Interprétation de la maquette numérique », identique à celui de 3DInsight

## (26).13.3.0 — 2026-12-05

- [fonction] EtapX 3DInsight : l'explorateur lit la maquette — il montre les classes validées sur ses objets, et non plus un recalcul en direct des règles ; une maquette jamais classifiée ou réinitialisée n'a aucune classe (pas même celles par défaut) jusqu'à « Par règles », qui valide désormais aussi les objets classifiés par les règles (en plus des fonctions / localisations choisies) ; `GET /insight/models/{id}/classes?live=1` donne toujours ce que les règles donnent aujourd'hui

## (26).13.2.0 — 2026-12-05

- [fonction] EtapX 3DInsight : bouton « Réinitialiser » (à côté de « Par règles ») qui remet une maquette comme si aucune règle ne lui avait été appliquée — classes validées, fonctions / localisations créées depuis sa scène (celles utilisées par un appareil ou un folio sont conservées), codes choisis — et, en option, ses synchronisations pour repartir de zéro (`POST /insight/models/{id}/reset`) ; une maquette en release (état verrouillé de son cycle de vie) ne peut être ni réinitialisée, ni synchronisée, ni supprimée
- [fonction] Identification de la scène 3D : les règles des objets (Mécanique, Accessoire, Électromécanique, Électrique) s'appliquent d'abord à tous les objets ; les fonctions et localisations ensuite — un objet classifié est assigné à la fonction / localisation que donnent son repère ou ses propriétés, seul un objet qu'aucune règle d'objet ne reconnaît peut être lui-même une fonction / localisation

## (26).13.1.0 — 2026-12-05

- [fonction] EtapX 3DInsight : un accessoire monté sur l'appareil dont il porte le repère (ex. bloc de contacts auxiliaires GVAE11 « =CAB+L1-Q1 » monté sur le disjoncteur =CAB+L1-Q1) s'affiche sous cet appareil, « =CAB+L1-Q1 · GVAE11 — Accessoire », au lieu d'un second =CAB+L1-Q1 ; il n'est plus compté dans une catégorie à part et le repère désigne l'appareil (fils, tenants / aboutissants)

## (26).13.0.1 — 2026-12-04

- [correctif] EtapX 3DInsight : un cheminement de câbles exporté par SEE comme un groupe (nœud « $RoutePath » sur des lignes nues) est reconnu comme les autres — ses lignes deviennent ses segments (et non plus des fils), il est nommé RPn comme les autres et non plus par son GUID
- [fonction] EtapX 3DInsight : les cheminements de câbles de la partie électrique s'appellent désormais « Chemins théoriques » (Theoretical paths), pour ne plus les confondre avec les cheminements mécaniques (goulottes) ; ils sont masqués par défaut dans la maquette (leur œil les affiche) et leur nombre de segments ne compte plus le nœud groupe

## (26).13.0.0 — 2026-12-02

- [structure] Nouveau domaine « Électromécanique », au même niveau qu'Électrique (moteurs, ventilateurs, vannes, compteurs horaires…) : règles d'analyse, EtapX Admin, explorateur 3DInsight, identification et arborescence.
- [fonction] Proposer des règles : les objets électriques sont reconnus par toutes leurs données — descriptions, classe SEE, type, bornes — et plus seulement par leur type (un « Component » est un disjoncteur, un contacteur, un chargeur…). Les règles proposées portent ces mots-clés et s'appliquent aux autres projets ; un type explicite (borne, voyant) garde la priorité.
- [correctif] EtapX Admin : les catégories cochées gardent l'ordre proposé, et une catégorie déjà présente peut recevoir ses nouvelles règles (seules les règles manquantes sont ajoutées).

## (26).12.25.1 — 2026-12-01

- [correctif] Proposer des règles : le type générique SEE « Mechanical » n'est plus classé en bloc. Un objet de ce type avec des bornes (ex. répartiteur LGY410028) est proposé comme équipement électrique, un objet sans bornes dans la nouvelle sous-catégorie « Pièces mécaniques » (propriété sync.type_conn) ; les bornes des équipements complétés depuis la maquette sont lues dans le GLB.

## (26).12.25.0 — 2026-12-01

- [fonction] Synchronisation des données brutes : les cheminements de câbles de la maquette (SEE « RoutePathData », absents du S3D par nature) sont signalés à part dans l'aperçu, sans avertissement d'incohérence, et créés avec « Compléter avec les données de la maquette » ; les segments qui se touchent forment un cheminement (RP1, RP2…), un seul objet avec ses segments dans l'interprétation, l'arborescence et l'explorateur 3DInsight.

## (26).12.24.1 — 2026-12-01

- [correctif] EtapX Admin › Règles › Analyse du jumeau numérique : « Proposer des règles » liste les projets de l'environnement qui ont une maquette synchronisée, quel que soit leur type (KSU POWER PLANT Digital Twin, typé Ingénierie système, n'apparaissait pas pour SOREL) — avec un message si aucun n'en a (7 langues) ; le testeur de règles liste aussi tout projet qui a une maquette 3D, plus seulement l'ingénierie installation

## (26).12.24.0 — 2026-12-01

- [fonction] Fenêtre « Synchroniser les données brutes » déplaçable : glisser par son titre ; double-clic sur le titre pour la recentrer ; position gardée tant que la page reste ouverte (7 langues)

## (26).12.23.0 — 2026-12-01

- [fonction] EtapX Admin : le menu de gauche se replie (bouton ‹ / ›) pour ne montrer que les icônes, le nom de chaque section en info-bulle, et sa largeur s'étire en faisant glisser son bord droit (double-clic : largeur par défaut) ; l'état et la largeur sont mémorisés dans le navigateur (7 langues)

## (26).12.22.0 — 2026-12-01

- [fonction] Synchronisation des données brutes déplacée d'EtapX 3DInsight vers EtapX Manage : bouton « Synchroniser les données brutes » dans l'en-tête du projet de plus haut niveau (premier parent), pour les maquettes 3D et fichiers SEE de tout l'arbre de projets (chacun avec son projet) ; plus de bouton dans 3DInsight (7 langues)

## (26).12.21.0 — 2026-12-01

- [fonction] EtapX Admin › Environnements : quand « Supprimer » est grisé, la fiche explique pourquoi (nombre de projets et de membres encore rattachés) et quoi faire — ranger les projets ailleurs depuis EtapX Manage, retirer l'environnement des appartenances des membres, ou l'archiver (7 langues) ; la règle de suppression ne change pas

## (26).12.20.0 — 2026-12-01

- [fonction] EtapX Admin › Environnements : un environnement peut être défini comme modèle (case « Modèle d'environnement », badge « Modèle » dans la liste) ; « Créer un environnement à partir de ce modèle », ou le choix du modèle dans « Nouvel environnement », recopie son type, ses normes, ses modules, ses règles d'analyse du jumeau numérique avec leurs sous-catégories et ses opérations de fabrication (ni membres, ni projets, ni contact, ni notes) sous un nouveau code et un nouveau nom — le modèle n'est pas modifié (7 langues)

## (26).12.19.1 — 2026-12-01

- [correctif] Cheminements de câbles (RoutePath de SEE, chemins théoriques des câbles) : proposés dans la catégorie Électrique (et non plus Mécanique) ; ni équipement ni composant d'une fonction à l'interprétation ; dans l'explorateur de 3DInsight, rangés sous Électrique à côté des Câbles et Fils (pas sous Équipements)

## (26).12.19.0 — 2026-12-01

- [fonction] Synchronisation GLB ↔ S3D : le S3D est la référence — l'aperçu signale les équipements et fils de la maquette qu'il ne décrit pas (avertissement « S3D non cohérent avec la maquette ») ; les compléter avec les données SEE de la maquette (équipements, fils, câbles) est une option à cocher, décochée par défaut ; nouvelle source « Données de la maquette (sans S3D) » ; les objets complétés ont la même forme que les objets synchronisés (mêmes règles) et sont marqués « depuis la maquette » (7 langues). Remplace le complément automatique de la version 12.18.2

## (26).12.18.2 — 2026-12-01

- [correctif] Synchronisation GLB ↔ S3D : les fils SEE dessinés en tubes (type SeeDbWire du GLB) sont reconnus ; ceux que le S3D ne décrit pas prennent leurs données du GLB (De / Vers, couleur, section, longueur, numéro, référence) — KSU POWER PLANT : 229 fils au lieu de 0 ; un fil dont le repère commence par « + » ou « - » n'est plus pris pour un conducteur de câble

## (26).12.18.1 — 2026-12-01

- [correctif] Assistant IA › LiteLLM / Whisper : un serveur du réseau interne est contacté en direct même si HTTPS_PROXY pointe vers un filtre web d'entreprise (qui répondait « Cannot Connect », HTTP 403) ; les pages d'erreur HTML (proxy, modèle indisponible côté LiteLLM, HTTP 429 « No deployments ») sont expliquées au lieu d'être collées dans la conversation

## (26).12.18.0 — 2026-12-01

- [fonction] EtapX 3DInsight › explorateur : quelle que soit l'organisation (Monté sur, Fonction), les objets de chaque niveau sont rangés sous l'en-tête de leur catégorie, dans l'ordre de l'arbre des catégories ; la gaine d'un câble SEE (type SeeDbCable du GLB) est reconnue comme son câble même sans synchronisation — elle ne figure plus dans « Non identifié »

## (26).12.17.1 — 2026-12-01

- [correctif] EtapX 3DInsight › Organiser par Catégorie : la liste suit la hiérarchie de l'arbre des catégories (Électrique › Équipements › Protections… › objets), la catégorie n'est plus répétée sur chaque ligne

## (26).12.17.0 — 2026-12-01

- [fonction] Synchronisation GLB ↔ S3D : le câble lui-même (sa gaine, nœud du GLB de même identifiant) est rapproché — repère, référence, De / Vers, longueur, conducteurs ; il rejoint son câble dans l'interprétation et l'explorateur (allumé avec ses conducteurs, non compté comme conducteur). EtapX Admin › Proposer des règles : catégorie « Cheminements de câbles » pour les RoutePath de SEE (7 langues). EtapX 3DInsight : le point d'informations du projet SEE n'est plus un objet non identifié — ses fonctions, localisations et références sont affichées dans la maquette

## (26).12.16.0 — 2026-11-30

- [fonction] EtapX 3DInsight : nouvel explorateur — arbre de catégories (Électrique › Équipements › sous-catégories, Borniers, Câbles, Fils ; Mécanique ; Accessoires ; Non identifié) avec cases à cocher pour la liste et œil par catégorie pour la maquette (visible → rayons X → masqué, option « le reste en rayons X ») ; liste organisée par Monté sur (armoire › plaque › rail › appareil, bornes sous leur bornier, conducteurs sous leur câble), Catégorie (domaine › catégorie), Fonction / localisation ou Fichier (arbre GLB) ; un objet cliqué en 3D est ouvert et montré dans la liste (7 langues). Colonne de gauche supprimée : projet, environnement, synchronisation et maquettes dans l'onglet Maquette 3D ; vues standard en barre horizontale en bas à droite de la vue 3D

## (26).12.15.2 — 2026-11-30

- [correctif] EtapX 3DInsight : l'arborescence placée à gauche suit directement la liste des maquettes (plus de bande vide sous une maquette seule)

## (26).12.15.1 — 2026-11-30

- [correctif] EtapX 3DInsight : l'arborescence placée dans l'inspecteur restait vide (les filtres de catégories, sur plusieurs lignes, prenaient toute la place) — sa liste garde au moins 180 px, l'inspecteur défile si besoin

## (26).12.15.0 — 2026-11-30

- [fonction] EtapX 3DInsight › Arborescence › Câbles : chaque câble en arborescence avec ses conducteurs (« 〰 -W1 — 4 conducteurs »), compté comme UN câble ; un câble cliqué sélectionne et cadre tous ses conducteurs ensemble (7 langues)

## (26).12.14.7 — 2026-11-30

- [correctif] EtapX Model › Arbre : un câble interprété est une tuile « -W1 » de 4 pièces (ses conducteurs 1 à 4, dépliables, allumés ensemble en 3D) — il n'en montrait qu'un conducteur

## (26).12.14.6 — 2026-11-30

- [correctif] Interprétation de la maquette numérique : les conducteurs d'un câble (même repère, « -W1 ») sont proposés comme UN câble de n conducteurs, et non un câble par conducteur

## (26).12.14.5 — 2026-11-30

- [correctif] EtapX Model › Arbre : un câble est une seule tuile à son repère (« -W1 », 4 pièces, allumées ensemble en 3D) au lieu d'un câble par conducteur

## (26).12.14.4 — 2026-11-30

- [correctif] Interprétation de la maquette numérique : une règle Câble placée après la règle Fil s'applique quand même en premier (les conducteurs d'un câble étaient pris par la règle Fil : le câble « -W1 » n'était pas interprété)

## (26).12.14.3 — 2026-11-30

- [correctif] EtapX Admin › Proposer des règles : une règle Câble ajoutée à un environnement qui a déjà une règle Fil est placée avant elle (sinon les conducteurs du câble restaient des fils et le câble n'apparaissait pas dans l'arbre d'EtapX Model)

## (26).12.14.2 — 2026-11-30

- [correctif] EtapX 3DInsight : les étiquettes des extrémités des fils ne répètent plus le nom des appareils affiché en noir sous eux — seule la borne reste (« =CAB+L1-Q1:5 » → « :5 », « =CAB+L1-X1:PE:a » → « :a »), aussi pour un fil sélectionné

## (26).12.14.1 — 2026-11-30

- [correctif] EtapX 3DInsight : le nom des appareils (en noir) est placé sous l'appareil, au milieu du bas de sa boîte à l'écran

## (26).12.14.0 — 2026-11-30

- [fonction] EtapX 3DInsight : étiquettes des extrémités des fils sans les mots Départ / Arrivée (la couleur suffit) ; le nom de l'appareil sélectionné et ceux des appareils à l'autre extrémité de ses fils (ou aux deux extrémités d'un fil sélectionné) restent affichés en noir tant que la sélection dure, décalés eux aussi s'ils se chevauchent

## (26).12.13.0 — 2026-11-30

- [fonction] EtapX 3DInsight : étiquettes Départ / Arrivée des fils d'un objet sélectionné plus courtes — le repère de l'appareil, de la borne ou du bornier sélectionné n'est plus répété (seule sa borne : « De · :1 »), ni l'équipement d'extrémité quand le repère le nomme déjà

## (26).12.12.0 — 2026-11-30

- [fonction] EtapX 3DInsight : les étiquettes Départ / Arrivée des extrémités des fils qui se chevauchent sont décalées automatiquement (vers le haut ou le bas, à la place libre la plus proche), reliées à leur point par un trait de leur couleur

## (26).12.11.0 — 2026-11-30

- [fonction] Câbles : les conducteurs d'un câble SEE (faisceau See3DPanelCable, « -W1 · 1 ») portent le repère et la référence de leur câble (sync.cable) ; EtapX Admin › Proposer des règles propose une règle Câble (code = repère du câble) avant la règle Fil. EtapX 3DInsight : un fil ou un câble se sélectionne sans zoomer (prioritaire sur les autres objets à une douzaine de pixels près) ; cases Tous / Départ / Arrivée pour voir les fils d'un équipement ; en rayons X, le halo ne souligne plus que les fils (le contour d'un équipement ne ressemble plus à un cheminement de câble)

## (26).12.10.0 — 2026-11-30

- [fonction] EtapX 3DInsight : fils synchronisés (S3D) reliés à leurs extrémités par leur De / Vers — un équipement, une borne ou un bornier sélectionné montre tous les fils qui en partent (vert) et y arrivent (rouge) ; un fil sélectionné, isolé ou en rayons X, est affiché avec l'équipement ou la borne entière à chaque extrémité (borne à plusieurs étages comprise)

## (26).12.9.0 — 2026-11-30

- [fonction] Fils synchronisés reconnus par les règles : un objet sans nom du GLB (les fils SEE) prend le nom de ses données synchronisées (repère, ou « De / Vers ») ; EtapX Admin › Proposer des règles propose une règle Fil (sync.kind = wire, code = sync.name)

## (26).12.8.2 — 2026-11-30

- [correctif] EtapX 3DInsight : après la sélection d'un bornier dans l'explorateur, un clic sur une de ses bornes la sélectionne seule (elle restait noyée dans la sélection du bornier)

## (26).12.8.1 — 2026-11-27

- [correctif] EtapX Admin › Proposer des règles : un projet aux nombreux types d'objets n'échoue plus (règle découpée en plusieurs, motif ≤ 200 caractères) ; une porte déclarée « Mounting Plate » est reconnue par sa description (FunctionalDescription / PartNumber), règle placée avant celles de son domaine ; « Semiconductor » n'est plus une goulotte

## (26).12.8.0 — 2026-11-27

- [fonction] EtapX Admin › Proposer des règles : catégories proposées d'après les types S3D (Portes, Butées, Cloisons, Capots, Repérage, Protections, Relais, Automates, Commande et signalisation, Alimentations, Capteurs…), à cocher : la sous-catégorie et sa règle sont ajoutées, ses types quittent la règle standard (7 langues)

## (26).12.7.0 — 2026-11-27

- [fonction] EtapX 3DInsight : catégorie Borniers — l'explorateur montre les borniers en arborescence avec leurs bornes (plus de filtre « Bornes » séparé) ; un bornier cliqué sélectionne et cadre toutes ses bornes ensemble, listées dans l'objet sélectionné (7 langues)

## (26).12.6.0 — 2026-11-27

- [fonction] Borniers depuis la synchronisation GLB ↔ S3D : bornier de chaque borne par son repère et par AssemblyId (comparés : mêmes regroupements), règle Borne proposée avec « Bornier = sync.strip » (une règle existante est complétée) ; borniers rangés dans la catégorie Borniers (3DInsight › Type d'objet, EtapX Model › Arbre avec leurs bornes, sans doublon) ; attributs S3D lus aussi par leur nom interne (AssemblyId, EquipmentDescription…)

## (26).12.5.1 — 2026-11-26

- [correctif] EtapX Model : l'interprétation de la maquette numérique échouait (« TypeError ») avec le contrôle des normes quand une localisation était lue dans une propriété des objets ; bouton « etap AI assistant » retiré de l'état vide (redondant)

## (26).12.5.0 — 2026-11-26

- [fonction] EtapX Admin : test et proposition de règles limités aux projets Ingénierie installation ; une règle « commence par / finit par / contient » dont le motif est une expression régulière est refusée avec un message explicite. EtapX Model : l'interprétation de la maquette numérique n'est plus répétée dans l'état vide ni la liste des projets, bouton sous l'environnement en style principal

## (26).12.4.0 — 2026-11-26

- [fonction] EtapX Model : « Identifier depuis la scène 3D » devient « Interprétation de la maquette numérique », placé sous le projet et son environnement, disponible quel que soit l'onglet (7 langues)

## (26).12.3.0 — 2026-11-26

- [fonction] Identification depuis la maquette : les fonctions et localisations lues dans une propriété des objets (règles Système sur propriété, ex. sync.attr.Function / sync.attr.Location) sont proposées même si aucun objet ne les porte, avec leurs composants ; la proposition de règles d'EtapX Admin ajoute ces deux règles Système

## (26).12.2.0 — 2026-11-26

- [fonction] EtapX Admin › Règles › Modèle › Analyse du jumeau numérique : « Proposer des règles… » depuis la maquette synchronisée d'un projet (une règle par type d'objet sur sync.type, code = sync.tag, H2 Monté sur = sync.mounted_on) ; les données synchronisées sont lisibles par les règles (propriétés sync.*), 7 langues

## (26).12.1.0 — 2026-11-26

- [fonction] EtapX 3DInsight : synchronisation des données brutes d'un projet — une maquette GLB enrichie par le fichier SEE 3D (.s3d) : équipements par identifiant (repère, type, monté sur, bornes, fabricant), fils et câbles par identifiant ou par tracé (de / vers, couleur, section, longueur, goulottes) ; aperçu avant application, GLB inchangé, données affichées sur l'objet

## (26).12.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — tables model_enrichment et model_syncs de la synchronisation des données brutes)

## (26).11.2.0 — 2026-11-26

- [fonction] EtapX 3DInsight : barre d'icônes des vues standard dans la vue 3D (face, arrière, gauche, droite, dessus, dessous, isométrique), 7 langues

## (26).11.1.0 — 2026-11-26

- [fonction] GLB stocké une seule fois : les maquettes EtapX 3DInsight d'un projet sont ses données brutes 3D d'EtapX Manage (ajout, nom, suppression dans Manage) ; maquettes existantes déplacées dans Manage. EtapX 3DInsight : plus d'import, de renommage, de suppression ni de « Toutes les maquettes » ; sélecteur limité aux projets Ingénierie installation, avec leur environnement ; orbite libre sur 3 axes (Ctrl + glisser : pivoter)

## (26).11.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — lien document Manage ↔ maquette 3DInsight, project_files.model_id)

## (26).10.3.0 — 2026-11-26

- [fonction] EtapX Manage : type « Ingénierie » renommé « Ingénierie système », nouveau type « Ingénierie installation » (7 langues) ; données brutes : schéma en ingénierie système, 3D en ingénierie installation, autres dans les deux

## (26).10.2.0 — 2026-11-26

- [fonction] EtapX Manage → EtapX 3DInsight : tous les GLB du projet sont proposés et le dernier ouvert pour ce projet est affiché automatiquement (à défaut, le plus récent)

## (26).10.1.0 — 2026-11-26

- [fonction] EtapX Manage : la limite de 50 documents par projet est affichée (compteur n / 50, signalée quand elle est atteinte)

## (26).10.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — colonne project_files.source de la 9.0.0)

## (26).9.0.0 — 2026-11-26

- [structure] EtapX Manage : source des documents d'un projet (project_files.source) — projets Ingénierie : Contenu (données brutes 3D / schéma / autres) et Autres (fichiers joints)

## (26).8.0.2 — 2026-11-26

- [correctif] EtapX 3DInsight : les fils et câbles des GLB dessinés en lignes (LINES / LINE_STRIP / LINE_LOOP) sont affichés (tubes fins, sélectionnables), ainsi que les couleurs par sommet (COLOR_0) et les bandes / éventails de triangles

## (26).8.0.1 — 2026-11-26

- [correctif] Versionnage : le CHANGELOG n'est plus écrasé quand il est relu pendant qu'un éditeur l'enregistre (lecture unique, écriture atomique)

## (26).8.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — activation de la migration de la 7.0.0)

## (26).7.0.0 — 2026-11-26

- [structure] Résumés des modèles 3D rangés à part (table insight_model_summary) + chiffres clés (brief_json) : liste des modèles 3D bien plus rapide

## (26).6.0.0 — 2026-11-26

- [structure] Fichiers des modèles 3D rangés à part (table insight_model_data) + compteur de modifications des modèles : chargement de Manage et des annotations bien plus rapide

## (26).5.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — étape intermédiaire de la 6.0.0)

## (26).4.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — étape intermédiaire de la 6.0.0)

## (26).3.0.0 — 2026-11-26

- [structure] Structure des données modifiée (détectée automatiquement — étape intermédiaire de la 6.0.0)

## (26).2.1.0 — 2026-11-26

- [fonction] Manage : bouton « Importer » (.qet) retiré du tableau de bord ; « Nouveau projet » placé en premier

## (26).2.0.0 — 2026-11-16

- [structure] Structure des données modifiée (détectée automatiquement)

## (26).1.2.0 — 2026-11-16

- [fonction] Incrémentation automatique du numéro de version : lignes typées de CHANGELOG.md + détection des changements de schéma

## (26).1.1.1 — 2026-11-16

- [fonction] Numéro de version (AA).nn.yy.zzzz affiché en bas à gauche de chaque page
