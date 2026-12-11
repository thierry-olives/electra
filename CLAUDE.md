# EtapX — contexte pour Claude

L'utilisateur écrit en français : répondre en français.

## Vision produit : le modèle d'abord

Le **modèle** (base des objets métier et de leurs relations, appelé aussi « jumeau numérique ») est
l'unique source de vérité. Les schémas électriques sont un **résultat** (output), pas une saisie
(input) — même s'ils restent affichables et éditables.

1. **Un seul modèle, lié au projet de plus haut niveau** (le **projet racine**, sans projet parent).
   Aucun sous-projet n'a de modèle, même s'il a lui-même des sous-projets ; il n'y a pas de sous-modèle : chaque projet de la hiérarchie apporte une **contribution** (objets
   ajoutés, modifiés, supprimés) et chaque objet garde son **projet d'origine**.
2. **Entrées** — une étude (PDF, document, prompt…) et/ou une maquette numérique (GLB, S3D…).
   En cas d'écart entre les sources : on produit un **rapport d'impact** et **l'utilisateur décide**
   (jamais d'arbitrage automatique silencieux).
3. **Structure** — dans le modèle on identifie les **fonctions (=)** et les **localisations (+)**
   (IEC 81346). Liaisons et potentiels sont des objets du modèle à part entière.
4. **Schémas générés** — chaque fonction identifiée est instanciée à partir du schéma type d'une
   fonction existante de la bibliothèque. Une **modification faite dans un schéma généré remonte dans
   le modèle** (aller-retour, pas une vue figée).
5. **Fonction inconnue** — elle est **créée** dans le modèle, **signalée**, et reste **sans schéma**.
6. **Identité** — un objet reste le même d'une version à l'autre (renommé, modifié : même objet).
7. **Versions** — tant qu'un projet est en cours (jamais publié), il n'a pas de version : on travaille
   dans son brouillon. Ensuite, publication projet par projet (une **transition du cycle de vie** du
   projet, conditionnée par le contrôle final et le droit de publication) : chaque projet publie sa
   contribution ; un projet peut modifier ou supprimer librement un objet créé par un autre projet ;
   une version du projet racine fige les versions des contributions qu'elle intègre (comme une
   configuration) — sans les sous-projets encore en cours — et le modèle ne change pas tant que le
   projet racine ne publie pas une nouvelle version. Deux contributions en conflit (ex. l'une modifie un câble, l'autre le supprime) : rapport
   d'impact, l'utilisateur tranche — rien n'est écrasé en silence. Toute modification d'un état publié
   crée une **nouvelle version**, avec un **rapport des changements**. Une publication fige aussi les
   schémas générés, après un **contrôle final** — bloquants : erreurs DRC, rapports d'impact ouverts,
   schémas non régénérés depuis le dernier changement, objets non identifiés ; avertissements :
   fonctions sans schéma, annotations ouvertes. Publier demande le **droit de publication** (Oui / Non
   dans la définition d'un rôle).
8. **Environnement** — toute une hiérarchie de projets est dans un seul environnement.

Vocabulaire : voir `GLOSSARY.md`. Décisions d'architecture : `docs/adr/`. Conception en cours : `docs/conception/modele.md`. « Modèle » désigne toujours la base des
objets ; les points de départ réutilisables sont des **gabarits** (d'environnement, de projet).

Conséquences pour le code :
- toute écriture (schéma, règle, synchronisation, import d'étude) passe par le modèle et reste
  traçable — c'est ce qui permet le rapport des changements et le rapport d'impact ;
- une version publiée n'est jamais modifiée en place : on travaille dans une nouvelle version.

## Règles de travail

- **Serveur** : `python -m electra_backend.cli serve --db electra.sqlite --port 8765` (stdlib Python) ;
  il se recharge à chaque modification et **publie une version** à partir des lignes du CHANGELOG.
- **CHANGELOG.md** : chaque livraison ajoute UNE ligne sous « ## À venir », typée `[structure]`
  (schéma de base → version majeure), `[fonction]` (évolution) ou `[correctif]` (bug seulement).
  Un changement de schéma de base est aussi détecté automatiquement : n'en faire que si nécessaire.
- **Interface en 7 langues** : fr, en, de, es, it, ja, zh.
- **Base réelle** : ne jamais modifier `electra.sqlite` pour tester. Travailler sur une copie
  (ex. `C:\Temp\…`), ou lancer un serveur de test sans connexion :
  `serve(Store(copie_ou_":memory:"), port=8799)` depuis `electra_backend.api`.
  Lecture seule possible : `sqlite3.connect("file:electra.sqlite?mode=ro", uri=True)`.
- **Navigateur** : ne jamais saisir de mot de passe sur la page de connexion du serveur réel.
- **Tests** : `python -m pytest tests -q --basetemp=/c/Temp/<dossier> -p no:cacheprovider`.
  Le test Polonez de `test_integrity` échoue déjà ; quelques tests de traçabilité / annotations
  sont parfois instables et passent relancés seuls.
- Le dossier n'est pas un dépôt Git : rien à commiter.
