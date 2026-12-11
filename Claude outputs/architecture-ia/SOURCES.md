# Architecture IA d'EtapX : sources et points à confirmer

Livrable : `EtapX_AI_architecture.pptx`, 2 slides en anglais pour un public technique R&D :
1. vue de bout en bout, en couches ;
2. un tour d'agent, le registre d'outils MCP et les garde-fous.

## Pourquoi « MCP » sur les slides

Comme demandé, l'équivalent de MCP présent dans le code est nommé « MCP », avec son registre d'outils (tools registry) :

| Rôle façon MCP | Dans EtapX | Source |
|---|---|---|
| Registre d'outils | `catalog.TOOLS` : `Tool(kind, params, major, description)`, 101 outils métier, plus 7 outils de contrôle (`CONTROL_TOOLS`) | `catalog.py:1-16`, `:31`, `:386` |
| Découverte (`tools/list`) | `GET /tools` → `catalog.describe()` : nom, kind, major, description, schéma typé des paramètres (108 entrées : 39 query, 62 mutation, 7 control) | `api.py:31`, `:2550-2553` ; `catalog.py:403-415` |
| Appel (`tools/call`) | `POST /projects/{id}/tools/{name}` avec `{params, actor, intent_text, dry_run, based_on_revision, override_justification}` → enveloppe standard `{ok, data, warnings, errors, command_id, revision_id, status}` | `api.py:37-43`, `:1375` ; `pipeline.py:1-20` |
| Outils vus par l'agent | 126 = 101 outils du catalogue + 23 outils propres à l'assistant + `run_drc` et `get_change_history`, au format Anthropic (`tool_definitions`) ou OpenAI (`openai_tools`) | `assistant/agent.py:87-383`, `:959-962` |
| Outils réservés à l'humain | `commit_change`, `reject_change`, `rollback_change` ne sont jamais exposés au LLM | `assistant/agent.py:50` |
| Validation obligatoire | 10 outils `major` ; un lot de plus de 10 entités (`BULK_THRESHOLD`) | `catalog.py:26` ; `pipeline.py:9-14` |

**Réserve, écrite en bas de la slide 1 :** c'est un équivalent fonctionnel, pas le protocole MCP. On n'y trouve ni transport JSON-RPC (stdio ou SSE), ni SDK MCP, ni négociation de capacités. Les outils sont exposés en HTTP/JSON maison, et le LLM les reçoit dans le prompt de chaque appel API.

**Chiffres mesurés le 04/12/2026 :** `len(catalog.describe())` = 108, `len(tool_definitions())` = 126, et 25 outils de `tool_definitions()` sont absents de `catalog.TOOLS`.
Base : code de `electra-backend` lu le 04/12/2026. Ce n'est pas un dépôt git, donc aucun commit de référence.
Les chemins sont relatifs à `electra_backend/`. Aucun secret, aucune clé ni aucun identifiant ne figure sur les slides.

## Sources par brique

| Brique (slide) | Ce que montre le code | Source |
|---|---|---|
| Flux d'ensemble et garde-fous | user → Assistant.send → backend → ToolExecutor → CommandPipeline ; commit/reject/rollback non exposés au LLM ; PROPOSAL_PENDING ; MAX_STEPS | `assistant/agent.py:1-21`, `:43`, `:50` |
| Limite de 12 tours, résultats coupés | `MAX_STEPS = 12`, `RESULT_CHARS = 12000` | `assistant/agent.py:43`, `:46` |
| Front : chat | POST `/assistant/sessions/{id}/messages` | `static/assistant.js:294` |
| Front : voix | MediaRecorder → WAV → `/assistant/transcribe` | `static/assistant_voice.js:82-119` |
| Front : pièces jointes | POST `/assistant/sessions/{sid}/attachments` | `static/assistant_files.js:127` |
| Front : cartes du tableau de bord | calcul déterministe, aucun appel au LLM | `assistant/dashboard.py:1-12`, `:287` |
| Front : réglages | `static/assistant_settings.js:325` | `api.py:211-213` |
| Endpoints `/assistant/*` | liste des routes | `api.py:204-216`, `:275-280`, `:1428` |
| Serveur HTTP de la bibliothèque standard | `ThreadingHTTPServer` | `api.py:238` |
| Droits par module | lecture = design ou manage, apply = write, settings = admin | `api.py:379-395` |
| Authentification et multi-organisation | cookie de session (token haché en sha256), mots de passe scrypt, une base par organisation | `tenancy.py:1-16` ; `api.py:409-439` |
| Accès invité | outils limités au projet partagé et au rôle | `assistant/agent.py:52-67`, `:419-435` |
| Choix du moteur (auto) | Claude si clé → LiteLLM si URL et modèle → planificateur hors ligne | `assistant/agent.py:1056-1077` ; `assistant/settings.py:21-26` |
| ClaudeBackend | Messages API via urllib, `anthropic-version 2023-06-01`, modèle par défaut claude-sonnet-5-5, max_tokens 4096, boucle tool_use | `assistant/agent.py:870-954` ; `assistant/settings.py:40` |
| OpenAICompatBackend (LiteLLM) | `/v1/chat/completions`, `tool_choice auto`, jeton Bearer | `assistant/agent.py:959-1053` ; `assistant/settings.py:295-306`, `:428-431` |
| OfflinePlanner | règles déterministes FR/EN, mêmes outils, ne devine jamais une modification | `assistant/offline.py:1-10`, `:110-113` |
| Whisper (dictée) | API compatible OpenAI ou serveur whisper.cpp | `assistant/settings.py:42`, `:485-530` |
| Prompt système | règles non négociables, en français | `assistant/prompts.py:1-20` |
| Contexte passé au LLM | projet, module, langue de l'interface | `assistant/agent.py:1146-1194`, `:1349`, `:1411` |
| 126 outils LLM / 101 outils catalogue / 25 recettes | comptés en important le code (`len(tool_definitions())`, `len(catalog.TOOLS)`, `len(recipes.describe())`) | `assistant/agent.py:87` ; `catalog.py:1-16` ; `assistant/recipes.py:514-572` |
| Recettes → générateur | le LLM choisit la recette et les paramètres, le code place et câble | `assistant/recipes.py:1-20` ; `assistant/generator.py:1-10`, `:31` |
| CommandPipeline | validation → invariants → DRC → politique de commit → révision | `pipeline.py:1-20`, `:46` ; `drc.py:1-10` |
| search_docs | TF-IDF par section, sans embeddings | `docs.py:1-13`, `:207` ; `assistant/agent.py:700-715` |
| Pièces jointes envoyées au modèle | image et PDF en blocs natifs, xlsx/docx/csv convertis en texte, .qet résumé | `assistant/attachments.py:1-20`, `:454-478` |
| Stockage des conversations | tables `assistant_sessions`, `assistant_attachments`, `assistant_messages` | `store.py:85-110`, `:248-254`, `:829-859` |
| Provenance IA et intégrité | backend, modèle, hash du prompt, session, approved_by, scellés avec la révision | `assistant/agent.py:386-408`, `:1183`, `:1292` ; `integrity.py:1-12`, `:371-392` |
| Stockage de la clé | `assistant.json` hors base, chiffré DPAPI sous Windows, jamais renvoyé par l'API | `assistant/settings.py:1-26`, `:65-120` |
| Validation humaine | apply/reject par l'interface ; publication d'une version = action humaine | `api.py:210` ; `assistant/agent.py:1196-1335` ; `trace/service.py:1-15` |

## Absences constatées (recherche dans le code, à reconfirmer)

- **Embeddings et base vectorielle** : aucun. Le RAG documentaire repose sur du TF-IDF (`docs.py`).
- **Protocole MCP** : aucune occurrence de « mcp » dans les `.py`, `.js` et `.md` du dépôt. L'équivalent fonctionnel (registre, découverte, appel en HTTP) est décrit plus haut et nommé « MCP » sur les slides.
- **Streaming** : aucun ; les appels au LLM sont des POST synchrones.
- **SDK d'IA ou framework d'agents** : aucun ; uniquement urllib de la bibliothèque standard.
- **Observabilité** : aucune pile dédiée (métriques, traces, logs). `log_message` est même rendu silencieux (`api.py:442`). La traçabilité passe par les transcriptions en base et la provenance.

## À confirmer

1. **Modèle par défaut** : `claude-sonnet-5-5` est la valeur par défaut du code. Le modèle réellement configuré en production (réglages ou `ELECTRA_LLM_MODEL`) n'est pas connu.
2. **LiteLLM** : on ignore quel modèle se trouve derrière la passerelle et qui l'héberge. La slide dit seulement « company-hosted gateway » : c'est une hypothèse sur l'usage, le code ne fait qu'accepter une URL.
3. **Whisper** : on ignore quel serveur est déployé (faster-whisper, whisper.cpp, OpenAI).
4. **Pertinence de « Python standard library only »** : c'est vérifié pour la couche IA (urllib). `pyproject.toml` ne déclare aucune dépendance, mais je n'ai pas audité tout le projet.
5. **Les chiffres (126 / 101 / 25)** changent avec le code : ils sont mesurés le 04/12/2026.
6. **PPTX non ouvert dans PowerPoint** : le fichier est écrit directement en OOXML. Son XML est valide et la mise en page a été contrôlée sur un aperçu HTML équivalent, mais je ne l'ai pas ouvert dans PowerPoint. L'automatisation de PowerPoint bloquait, et deux PowerPoint étaient déjà ouverts de ton côté. Si PowerPoint propose une réparation, signale-le-moi.
7. **Pas de notes d'orateur** dans le PPTX : les sources sont dans ce fichier.

## Reconstruire

```
python -I "_build/build_pptx.py" "<ce dossier>"
```
Le script régénère aussi `_build/preview.html`, l'aperçu HTML de la même mise en page.
