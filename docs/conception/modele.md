# Conception du modèle — stockage et mise en œuvre

Vocabulaire : `GLOSSARY.md`. Décisions : `docs/adr/0001`, `docs/adr/0002`. Ce document décrit la mise en
œuvre prévue ; le code reste la référence une fois écrit.

## Décisions de conception (2026-12-08)

- **A** — tant qu'aucun projet n'est publié, tous les projets écrivent directement dans le modèle commun
  (chacun voit le travail des autres) ; le figeage des contributions commence à la première publication.
- **B** — le schéma d'une fonction est généré dans le `.qet` de son **projet d'origine**.
- **C** — les « versions publiées » actuelles d'EtapX Trace (révision de schéma scellée) coexistent avec
  la publication du modèle et changent de nom (proposé : « version scellée du schéma »).

## Tables (esquisse, changement `[structure]`)

| Table | Contenu |
|---|---|
| `models` | un modèle par projet de plus haut niveau (`root_project_id`) |
| `model_objects` | identité stable d'un objet métier : `id`, `model_id`, `kind` (types standard + sous-catégories `x_…`), `origin_project_id`, `created_at` |
| `model_relations` | identité d'une relation : `id`, `model_id`, `kind` (monté sur, situé dans, fait partie de, relie…), `source_id`, `target_id`, `origin_project_id` |
| `model_changes` | journal en ajout seulement : `seq`, `model_id`, objet ou relation, `project_id` (contribution), `op` (add / modify / delete), `before_json`, `after_json`, auteur, source (maquette, étude, schéma, saisie), `command_id`, `contribution_version` (vide = brouillon) |
| `model_state` | état courant matérialisé de chaque objet / relation (lecture rapide) |
| `model_contribution_versions` | version publiée d'une contribution : projet, numéro, date, auteur, révisions de schéma figées |
| `model_versions` | version publiée du modèle (projet de plus haut niveau) : numéro, versions de contributions intégrées, contrôle final, date, auteur |

Migration : les `fl_nodes` (fonctions, localisations) deviennent des objets du modèle.

## Lots proposés

1. **Fondation** (fait, version (26).14.0.0 : `electra_backend/model.py`, `tests/test_model.py` ; la table `models`
   et les versions viendront avec le lot 3, le modèle étant déduit de la hiérarchie) — tables, API de lecture / écriture via le pipeline, migration des `fl_nodes`, mode
   « tout en cours » (A) ; pas encore de publication.
2. **Mise à jour du modèle** (fait, version (26).15.0.0 : `model.update_from_mockup`, `tests/test_model_update.py`) —
   l'identification de la maquette numérique et la synchronisation S3D écrivent des objets et relations dans le
   modèle (source `model3d`, lien `m3d:<maquette>:<nœud>`, origine = projet de la maquette), avec rapport d'impact.
   Règle de l'écart : un objet dont le dernier changement vient de la maquette est modifié / supprimé directement ;
   un objet modifié depuis par une autre source ou un autre projet ne l'est pas — le changement proposé va dans le
   rapport d'impact ouvert de la maquette (`model_impacts`, un seul ouvert, remplacé à chaque mise à jour).
   « Appliquer » écrit le changement (refusé si l'objet a encore changé depuis le rapport) ; « Garder » ferme
   l'écart, qui n'est plus proposé tant que l'objet ne change pas. Relations déduites : `part_of` / `located_in`
   (aspects = et + du code), `mounted_on` (S3D), `part_of` borne → bornier, `connects` fil → borne ou appareil.
   Une maquette réinitialisée ne donne plus rien au modèle, même si ses synchronisations sont gardées, jusqu'à la
   prochaine validation de ses objets (décision 2026-12-10).
   Toute interprétation alimente le modèle, **après validation** (décision 2026-12-11) : les relations d'un objet
   validé sont celles que l'interprétation calcule (`warehouse.refresh_attachments`, gardées dans `scene_attach:<projet>` :
   volume qui le contient, objet parent, « Monté sur », règles de tags ; bornes d'un bornier ; « Inclus dans » entre
   localisations), à défaut les aspects = et + du code. Le schéma de chaque projet entre dans le modèle sans validation
   (`model.sync_schematic`, source `schematic`, lien `sch:<projet>:<appareil>` ; une fonction / localisation qu'il nomme
   et que le modèle n'a pas devient un objet `schfl:`). L'Arbre d'EtapX Model est une vue du modèle
   (`warehouse.model_members`), la liste des objets en est la 3ᵉ vue, et EtapX 3DInsight lit le modèle de l'objet
   sélectionné (`GET /model/projects/{pid}/objects?link=m3d:<maquette>:<nœud>`).
3. **Publication** — versions de contributions, version du modèle figeant leurs versions, contrôle
   final (bloquants / avertissements), droit de publication des rôles, transition du cycle de vie,
   rapport des changements, conflits entre contributions.
4. **Schémas** — génération depuis le modèle dans le `.qet` du projet d'origine, et remontée des
   modifications du schéma dans le modèle.
5. **Étude** — lecture d'un PDF / document / prompt en contribution, avec rapport d'impact.

Déjà décidés, indépendants : « Analyse du jumeau numérique » → « Mise à jour du modèle » (fait, 15.0.0) ; modèles
d'environnement / de projet → gabarits ; un seul environnement par hiérarchie ; droit de publication
Oui / Non dans les rôles (fait, `admin.can_publish`) ; renommage des versions de Trace en « versions scellées du
schéma » (fait).
