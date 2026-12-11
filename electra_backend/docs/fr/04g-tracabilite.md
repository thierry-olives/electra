# EtapX Trace

EtapX Trace porte le fil numérique d'un projet, de la conception à la maintenance. Cette première version couvre deux usages : **sceller une version** d'un schéma et **vérifier** qu'un document ou une empreinte correspond bien à une version scellée. Ne pas confondre avec la publication du modèle, qui viendra plus tard. Le module lit le schéma sans jamais le modifier : les corrections se font dans EtapX Schematic.

## Empreintes et révisions scellées

Chaque modification validée dans EtapX Schematic crée une révision. Chaque révision validée est **scellée** : EtapX Schematic calcule une empreinte (SHA-256) de son contenu électrique, de sa mise en page, de la modification faite et du contrôle des règles. Le sceau inclut l'empreinte de la révision précédente. Les révisions forment donc une chaîne : modifier une révision ancienne casse tous les maillons qui suivent, et le contrôle le détecte.

- **Contenu électrique** : appareils, repères, bornes, fils et leurs numéros. Déplacer un symbole ne le change pas.
- **Mise en page** : positions des symboles et tracé des fils.
- L'empreinte courte (12 caractères, ex. `41ab0c9e7d11`) est celle affichée dans l'interface et imprimée sur les documents.

Les révisions créées avant la mise en place des empreintes sont scellées après coup et marquées **rattrapée**. Leur empreinte prouve l'état à la date du rattrapage, pas à leur date d'origine.

Le valideur et l'auteur des modifications n'apparaissent pas en clair dans le sceau : ils y figurent sous un pseudonyme. Le texte des demandes faites à l'assistant n'y figure que sous forme d'engagement chiffré.

## Ouvrir EtapX Trace

Cliquez sur le nom du produit dans la barre de titre (**EtapX Schematic ▾**) puis choisissez **EtapX Trace**.

- **Colonne de gauche** : le **projet**, les deux vues (**Versions** et **Vérifier**) et la liste des versions scellées du schéma du projet.
- **Zone centrale** : la vue choisie.
- **Inspecteur** à droite : le détail de la version sélectionnée.

## Versions scellées du schéma

Une version fige une révision du schéma sous un nom, par exemple `ARM-001-V1` :

- **Objet** : le repère de l'ensemble livré (armoire, tableau), par exemple `ARM-001` ;
- **Version** : `V1`, `V2`… (la suivante est proposée).

Les totaux en haut indiquent le nombre de versions et de révisions, la dernière version et l'état d'**intégrité** de la chaîne. **Contrôle complet** recalcule les empreintes de toutes les révisions du projet à partir de leur contenu.

Sous les versions, le tableau des **révisions validées** donne pour chacune sa date, la modification faite, son empreinte courte et, si elle a été scellée, le nom de sa version.

### Sceller une version du schéma

1. Cliquez sur **Sceller une version du schéma**, ou sur **Sceller** en face d'une révision.
2. Indiquez l'objet, la version, la révision (la révision actuelle par défaut), votre nom de valideur et, si besoin, un commentaire.
3. Cliquez sur **Aperçu**. EtapX Trace vérifie toute la chaîne de la révision, lance le contrôle complet des règles et génère les documents de référence.
4. Si tout est correct, cliquez sur **Sceller**.

Le scellement est refusé si la chaîne est altérée ou si le contrôle des règles trouve une erreur : corrigez le schéma dans EtapX Schematic, puis scellez la nouvelle révision. Une version scellée ne peut plus être modifiée ni supprimée. Une même version ne peut pas être scellée deux fois.

### Documents de référence

Chaque version liste ses documents de référence : le fichier du projet et un SVG par folio. Ils sont régénérés à partir de la révision scellée et sont identiques octet pour octet à ceux du scellement. Leur empreinte est enregistrée dans la version. **Télécharger** fournit le document. Si la révision ou le générateur a changé depuis, le téléchargement est refusé plutôt que de livrer un document différent.

### Inspecteur

Pour la version sélectionnée :

- **Contrôles** : empreinte de la version, événement de scellement, lien avec la révision et chaîne des révisions ;
- **Empreintes** complètes (bouton **Copier**) : version, révision, contenu électrique, mise en page, règles de contrôle ;
- **Documents de référence** ;
- **Dossier de preuve** : un fichier JSON qui contient la version, le sceau de la révision et l'événement de scellement. Chaque empreinte peut être recalculée hors d'EtapX ;
- un rappel indique si des révisions ont été validées depuis cette version.

## Vérifier un document

La vue **Vérifier** répond à la question : « ce document correspond-il à une version scellée ? »

- **Déposez un fichier** : un folio SVG, le fichier du projet ou un dossier de preuve (`.json`).
- Ou **saisissez une empreinte** : complète (`sha256:…`), courte (au moins 8 caractères, par exemple celle imprimée sur un document) ou l'identifiant d'une version (`rel_…`).

Le résultat indique :

- **Authentique** : le fichier correspond à une version, un document ou une révision, et la chaîne est intacte ;
- **Altération détectée** : une correspondance existe, mais la chaîne ou la preuve ne se vérifie plus ;
- **Inconnu** : rien ne correspond. Un seul octet modifié suffit à changer l'empreinte.

Un fichier de projet qui n'est pas identique octet pour octet est comparé par son **contenu électrique** : un même schéma réenregistré est reconnu.

## Limites de cette version

- **Signatures** : les versions ne sont pas encore signées. Le nom du valideur est enregistré, mais la signature électronique arrive avec un lot ultérieur. Les versions sont marquées **Non signée**.
- **Ancrage** : aucun horodatage externe pour l'instant. Les versions sont marquées **Non ancrée**.
- **Périmètre** : une version couvre tout le projet. Le scellement d'une seule armoire d'un projet plus grand viendra plus tard.
- Les exemplaires physiques, le journal des interventions, les écarts et les outils de l'assistant pour EtapX Trace viendront avec les lots suivants.

## Outils en ligne de commande

Serveur arrêté et base sauvegardée, l'administrateur peut sceller les révisions anciennes et contrôler un projet :

```
python -m electra_backend.integrity_cli --db electra.sqlite backfill
python -m electra_backend.integrity_cli --db electra.sqlite verify --project <id>
```

Le code de sortie vaut 0 si tout est intact, 1 si une altération est détectée et 2 en cas d'erreur. Le fichier `electra-integrity.key`, créé à côté de la base, contient la clé des pseudonymes : il doit être sauvegardé, mais jamais partagé.
