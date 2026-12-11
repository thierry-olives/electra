"""A tiny stdlib-only JSON HTTP API over CommandPipeline, plus static
file serving for the visual frontend in electra_backend/static/.

No FastAPI/uvicorn: this session's network access does not reach PyPI,
and qet_parser's own philosophy is to stay dependency-free, so this
follows suit rather than blocking on an install that can't happen here.
Swapping this module for FastAPI later is a thin, mechanical change --
pipeline.py, store.py and drc.py do not know this module exists.

The frontend is served from the SAME origin as the JSON API (both on
http://host:port/) specifically so the browser page can `fetch()` the
API with no CORS configuration needed -- this is what lets a plain
static HTML/JS page act as a real client of a real backend instead of
either being a client-only toy or fighting cross-origin restrictions.

Routes:
    GET  /                                    -> static/index.html
    GET  /app.js, /i18n.js, /dock.js, /catalog_module.js, /warehouse_module.js, /insight_module.js, /styles.css -> static assets
    POST /projects                            {"qet_xml": "...", "title": "..."}
                                               -> {project_id, head_revision_id}
    GET  /projects                            -> list of {id, title, head_revision_id}
    GET  /projects/{id}                       -> get_project
    GET  /projects/{id}/export[?format=&diagram_id=&revision_id=]
                                               -> format=qet (default): head revision as .qet XML
                                                  format=svg&diagram_id=: one folio as SVG
                                                  format=dxf&diagram_id=: one folio as DXF (R12)
                                                  format=dwg&diagram_id=: one folio as DWG (needs a
                                                  DXF->DWG converter, see cad_export.py; 501 otherwise)
                                                  format=bom|nomenclature|wiring|conductors|
                                                  summary|terminals|references: CSV (";")
    GET  /tools                               -> the tool catalog with descriptions + param schema
    GET  /projects?include_archived=1         -> also list projects in the recycle bin
    POST /projects/{id}/rename                {"title": "..."}
    DELETE /projects/{id}                     -> move to the recycle bin (reversible)
    POST /projects/{id}/restore               -> back from the recycle bin
    DELETE /projects/{id}?permanent=1         -> purge (only from the recycle bin)
    POST /projects/{id}/tools/{tool_name}     {"params": {...}, "actor": {...},
                                                "intent_text": "...", "dry_run": bool,
                                                "based_on_revision": "...",
                                                "override_justification": "..."}
                                               -> standard {ok, data, warnings, errors,
                                                  command_id, revision_id, status}
    GET  /projects/{id}/history[?entity_id=]
    POST /projects/{id}/tools/reject_change    {"params": {"command_id": "..."}} -- decline a proposal

  EtapX Catalog -- function library (not tied to a project, see function_library.py):
    GET    /library                           -> {families, functions} (reference + user)
    GET    /library/functions/{id}[?fragment=1]
    POST   /library/functions                 {kind: variant|fragment, name, family, ...} -> create
    POST   /library/functions/{id}            {name?, family?, description?, params?, ...} -> update
    DELETE /library/functions/{id}
    POST   /library/packs/{name}/import       -> add a ready-made pack (e.g. qet_examples) to the user library
    GET    /library/operations[?env_id=]      -> {categories, operations} (manufacturing operations: defaults + the
                                                 organisation's; manufacturing_ops.py); with env_id: those the environment uses
    POST   /library/operations                {category: mechanical|electrical|assembly, name, description?} -> create
    POST   /library/operations/{id}           {category?, name?, description?} -> update;  DELETE /library/operations/{id}
    POST   /library/functions/{id}/preview    {params?} -> {folios: [{title, svg}], summary...}, drawn on a
                                               scratch project (nothing stored, no project touched)

  EtapX 3DInsight -- 3D layout models (glTF 2.0 binary, see insight3d.py):
    GET    /insight/models[?project_id=|none] -> {models: [{id, name, size, project_id, project_title, counts, ...}]}
    POST   /insight/models[?project_id=]      raw .glb body + X-File-Name header -> {model: {id, name, size, project_id, summary}}
    GET    /insight/models/{id}               -> {model: {..., summary}} (node tree, bounding boxes...)
    GET    /insight/models/{id}/glb           the .glb file
    GET    /insight/models/{id}/classes[?live=1] -> {source "environment"|"default", env, count, classes {index: [domain, kind, rule]}}:
                                               the classes validated on the model (none: unclassified: true); live=1: what
                                               the rules give today
    POST   /insight/models/{id}               {"name"?, "project_id"?: id | null, "views"?: [...], "links"?: [{node, name, model_id}]} -> rename /
                                               associate with a project / replace the viewpoints (guided tour)
    DELETE /insight/models/{id}               (refused while the model is locked by its lifecycle: released...)
    POST   /warehouse/projects/{id}/reset     {sync?: bool} -> the whole model reset, from the highest-level project only:
                                               every 3D mock-up of the hierarchy as below (all refused if one is locked)
                                               {projects, models: [...], totals}
    POST   /insight/models/{id}/reset         {sync?: bool} -> the model as if no rule had been applied: classes validated,
                                               functions / locations created from its scene (those in use kept), codes
                                               chosen -- and with sync its synchronisations; refused while it is locked:
                                               {objects, deleted, kept, aliases, syncs}

  EtapX Model -- installations "=" / locations "+" of a project (see warehouse.py):
    GET    /warehouse/projects/{id}/locations[?scope=own] -> the project's functions / locations and those of its
                                               sub-projects (merged by code: own, project_id, projects, total_devices;
                                               sub_projects); scope=own: the project's only
                                               {plants: [{code, label, description, model, declared, devices,
                                               locations: [...]}], totals}
    POST   /warehouse/projects/{id}/locations/create  {kind: plant|location, code, plant?, label?, description?, model_id?}
    POST   /warehouse/projects/{id}/locations/update  {kind, code, plant?, changes: {code?, plant?, label?,
                                               description?, model_id? (a 3DInsight model, null detaches)}, confirm?}
    POST   /warehouse/projects/{id}/locations/delete  {kind, code, plant?, reassign_to?: {code, plant?}, confirm?}
    POST   /warehouse/projects/{id}/locations/delete_many {items: [{kind, code}], reassign_to?: {plant?, location?},
                                               keep_used?, confirm?} -> {deleted, kept, changes}: a selection
    GET    /warehouse/projects/{id}/members           -> the 3D objects of each existing function / location of the
                                               project and its sub-projects (tree of EtapX Model): {members: {plant|location:
                                               {code: [{name, index, kind, domain, model_id, project_id, location?, function?}]}}}
    POST   /warehouse/projects/{id}/identify          {} -> functions / locations identified from the project's 3D
                                               scene (proposal, nothing written): {items, unrecognized, counts}
    POST   /warehouse/projects/{id}/conformity-report {format: pdf|html|xlsx|csv|json, lang?, author?} -> the conformity
           report of its 3D mock-up with the standards of its analysis, as a file (conformity_report.py)
    POST   /warehouse/projects/{id}/identify/apply    {keys?: [item key], codes?: {key: code}, lang?} -> creates them
                                               (origin reference / project, 3D object, proposal kept);
                                               locations/update changes.reference_id picks a reference function
                                               renaming / reassigning a code in use goes through the pipeline tool
                                               rename_function_location; without confirm -> 400 APPROVAL_REQUIRED

    POST   /warehouse/projects/{id}/generate/plan {location? | codes?, overrides?} -> what would be drawn from the
                                               functions' reference recipes (nothing written): {groups, skipped, counts}
    POST   /warehouse/projects/{id}/generate      {location? | codes?, overrides?} -> pipeline tool generate_from_functions:
                                               ONE command held for approval (commit with /commit), devices tied to = / +

  EtapX Manufacturing -- what the workshop needs to build the cabinets (see manufacturing.py), read-only
  on the schematic, grouped by location "+" (?location= filters one; empty = devices with no location):
    GET    /manufacturing/projects/{id}/overview     -> {locations, bom, wiring, labels, orders (totals)}
    GET    /manufacturing/projects/{id}/bom          -> {locations: [{code, label, lines, quantity, missing}], totals}
    GET    /manufacturing/projects/{id}/wiring       -> {wires: [from -> to, section, ferrules, length], totals}
    GET    /manufacturing/projects/{id}/labels[?kinds=wire,terminal,device] -> {labels: [{kind, text, location, count}], totals}
    GET    /manufacturing/projects/{id}/orders       -> {orders, totals}
    POST   /manufacturing/projects/{id}/orders       {location, title?, assignee?, due?, comment?, steps?} -> order (OF-0001)
    GET    /manufacturing/orders/{oid}               -> {order, bom, wiring, labels} (scope at the head revision)
    POST   /manufacturing/orders/{oid}               {title?, status?: todo|in_progress|checked, assignee?, due?,
                                               comment?, steps?, location?, resync?} -> order
    DELETE /manufacturing/orders/{oid}
    GET    /manufacturing/projects/{id}/settings     -> {lengths: {location: m}, location_prefix}; POST to change
    GET    /manufacturing/projects/{id}/operations   -> the manufacturing operations of the project's environment
    GET    /manufacturing/projects/{id}/export?view=bom|wiring|labels|orders -> CSV (";")

  EtapX Trace v1 -- published versions and verification (see trace/service.py); never changes the model:
    GET    /trace/projects                       -> {projects: [{id, title, releases, last_release_at}]}
    GET    /trace/projects/{id}                  -> {project, releases, revisions (sealed, short fingerprint), objects}
    GET    /trace/projects/{id}/releases         -> {releases}
    POST   /trace/projects/{id}/releases         {object_code, version_label, revision_id?, comment?, user, confirm?}
                                               without confirm -> {needs_confirm, preview}; DRC errors -> {blocked}
    GET    /trace/projects/{id}/integrity[?deep=1] -> integrity.verify_project (seals, chain, snapshots if deep)
    GET    /trace/releases/{rid}                 -> {release, header, event, checks, chain, later_revisions}
    GET    /trace/releases/{rid}/proof           -> self-contained proof (JSON download)
    GET    /trace/releases/{rid}/documents/{n}   -> reference document regenerated from the revision (checked)
    POST   /trace/verify                         {text} | {data: base64, name} -> {found, ok, matches, proof}

  EtapX Catalog -- equipment catalog (the domain model's Part, see equipment.py):
    GET    /parts[?q=&class=&manufacturer=&limit=&offset=] -> {parts, total, all, classes: {id: n}, manufacturers}
    GET    /parts/classes                     -> {classes: [{id, iec, fr, en, chars: [{key, fr, en, type, unit, values?}]}]}
    GET    /parts/{id}                        -> {part, labels: {code: label}, fields: what select_component writes}
    POST   /parts                             {manufacturer, reference, designation?, class_id?, chars?, ...} -> create
    POST   /parts/{id}                        {fields...} -> update;  DELETE /parts/{id}
    POST   /parts/import[?format=auto|csv|xlsx|bmecat|etim-json&dry_run=1&sheet=]
                                              raw file body + X-File-Name (+ X-Mapping: JSON {column index: field})
                                              -> {format, rows, created, updated, errors, sample, headers, mapping, sheets}
    POST   /parts/labels                      raw CSV body (code;label) + X-File-Name -> {count}
    GET    /parts/qet-collection              -> {path, exists}: the QElectroTech elements folder (BDD/elements, or
                                              ELECTRA_QET_ELEMENTS)
    POST   /parts/qet-collection[?dry_run=1]  its manufacturer articles (20_manufacturers_articles, WEG library)
                                              -> {scanned, articles, created, updated, sample}
    POST   /parts/harvest[?dry_run=1]         references already used in the projects, library functions and examples
                                              -> {created, updated, rows, sample: [{..., _origins}]}

  Object lifecycles (see lifecycle.py; edited in EtapX Manage):
    GET    /lifecycles                        -> {lifecycles, assignments, types, conditions, categories}
    POST   /lifecycles                        {name, description, states: [{label, key?, category, color, initial,
                                              final, locked}], transitions: [{from, to, kind?, label, comment_required,
                                              conditions}]} -> create
    GET|POST|DELETE /lifecycles/{lc}          get / update {name?, description?, states?, transitions?} / delete
    POST   /lifecycles/{lc}/duplicate         {name?}
    POST   /lifecycles/assign                 {object_type, lifecycle_id ('' = the type's own status)}
    POST   /lifecycles/states                 {refs: [...]} -> {states: {ref: {key, label, color, ...}}}
    GET    /lifecycles/objects/{ref}          -> state, transitions with their checks, history (ref = kind:id)
    POST   /lifecycles/objects/{ref}/transition {transition | to, comment?, actor?} (promote / demote)

  EtapX Manage -- project management (see manage.py):
    GET    /manage/dashboard[?archived=1]     -> {projects: [{id, title, meta, model: {folios, devices, drc}, tasks, ...}]}
    GET    /manage/projects/{id}              -> {project: indicators, items: [...], history: [...]}
    POST   /manage/projects/{id}/meta         {status?, client?, affair?, manager?, start_date?, due_date?, description?}
    POST   /manage/projects/{id}/items        {kind: task|milestone|deliverable, title, ...} -> create
    POST   /manage/items/{item_id}            {fields...} -> update;  DELETE /manage/items/{item_id}
    (restoring a revision of the history: POST /projects/{id}/tools/rollback_change)
    POST   /manage/projects/{id}/actions      {actions: [...]} -> apply management actions (manage.validate_actions:
                                              add_project / add_sub_project {ref, title, type, parent, fields}, items
                                              with project = ref, from_template, save/update/delete_template...);
                                              ?dry_run=1 -> the checked list only. {id} = "-" for no current project
    Project structure templates (a project tree saved under a name):
    GET    /manage/templates                  -> {templates: [{id, name, description, root_title, counts}]}
    POST   /manage/templates                  {project_id, name, description?, include_items?, replace?} | {structure, name, ...}
                                              a name already used -> 400 STRUCTURAL_CONFLICT, unless replace: true
    GET    /manage/templates/{tid}            -> {template: {..., structure}}
    POST   /manage/templates/{tid}            {name?, description?, structure?} -> update;  DELETE /manage/templates/{tid}
    POST   /manage/templates/{tid}/instantiate {title?, code?, parent_id?, start_date?} -> {project_id, created}

  Annotations on any object (annotations.py, annotations_bcf.py) -- ref = "kind:id" (device:{uuid}, folio:2, node:{m3d}#3...):
    GET    /annotations?project_id=&target=&within=&status=open|done|...&type=&mine=&orphan=&q=&viewer=
                                              -> {annotations: [{..., resolved, orphan, modified_since, via}], totals}
    POST   /annotations                       {project_id, target, type, body, title?, priority?, assignee?, due_date?,
                                               visibility?, context?, author?} -> {annotation}
    GET    /annotations/{id}?viewer=          -> {annotation: {..., events, replies, tasks, equivalents}}
    POST   /annotations/{id}                  {status?, type?, priority?, assignee?, due_date?, title?, body?, author?}
    POST   /annotations/{id}/replies          {body, author?, status?};  POST /annotations/{id}/task -> EtapX Manage task
    DELETE /annotations/{id}                  soft delete (kept in the history)
    GET    /annotations/summary?project_id=   -> {by_ref, by_folio, by_code, totals};  ?scope=projects -> {by_project}
    GET    /annotations/inbox?viewer=&name=&since=   -> {items: assigned | reply | mention, now}
    GET    /annotations/report?project_id=&format=html|csv&status=&type=&lang=
    GET    /annotations/export.bcf?project_id=  BCF 3.0 zip;  POST /annotations/import?project_id= raw .bcf body
    GET    /objects/resolve?project_id=&ref=  -> {object: {exists, label, views, equivalents}}
    GET    /objects/links?project_id=&target= | POST /objects/links {project_id, a, b} | DELETE /objects/links/{id}

  The model (model.py) -- one per hierarchy of projects, at its highest-level project (GLOSSARY.md):
    GET    /model/projects/{pid}?kinds=a,b&deleted=1 -> {model: {root_project_id, projects, counts, objects, relations}}
    GET    /model/projects/{pid}/objects/{oid}      -> {object: {..., relations, history}}
    GET    /model/projects/{pid}/objects?link=m3d:<mock-up>:<node> (or links=a,b,...: the first one in the model)
                                                    -> {object: {..., relations, history, related} | null, link}
    GET    /model/projects/{pid}/changes?own=1&since=&limit= -> {root_project_id, changes} (journal, newest first)
    POST   /model/projects/{pid}/changes {changes: [{op: add|modify|delete, object: {kind, data, ref?} | {id, data?, kind?}}
             | {op, relation: {kind, source, target, data?} | {id, data?}}], source?, author?} ("@ref": an object added before)
    POST   /model/projects/{pid}/update {mockup_id?} -> "Mise à jour du modèle" from the digital mock-ups of the hierarchy
             (lot 2: also run after each identification, synchronisation, reset) -> {mockups, totals}
    GET    /model/projects/{pid}/impacts?status=open|closed|all -> {impacts: [{id, mockup_id, items: [{n, op, before, after, by}]}]}
    POST   /model/projects/{pid}/impacts/{id} {decisions: {n: apply|keep} | all: apply|keep} -> the gaps decided
  EtapX Admin (admin.py) -- environments, users, roles, audit, all in the database:
    GET    /admin/overview | /admin/referentials | /admin/audit?kind=&target=&limit= | /admin/whoami?email=
    GET    /admin/roles | POST {name, description?, rights?: {module: level}, copy_of?, author?}
    GET    /admin/roles/{id} | POST {name?, description?, rights?, version?, author?} | DELETE (not given to anyone)
    GET    /admin/environments | POST {code, name, kind?, settings?, is_template?, from_template? (id or code of a template), author?}
           from_template: kind and settings copied from the template (not its contact / notes; the template is unchanged)
           settings.tag_rules {iec_explicit, keywords, rules: [{kind, match, pattern, code, mnemonic, reference_id, note, enabled}]}
    POST   /admin/tag-rules/test {tag_rules, names: [...] | project_id}: how the tags are read (nothing saved)
    GET    /admin/environments/{id} | POST {code?, name?, kind?, status?, settings?, is_template?, version?, author?} | DELETE (empty only)
    GET    /admin/projects | GET /admin/projects/{project_id} (environment + sub-projects, for EtapX Manage)
    POST   /admin/projects/{project_id} {env_id ("" = none), descendants?: true (all its sub-projects), author?}
    GET    /admin/users?env_id=&q= | POST {email, name?, memberships: [{env_id, role}], author?}
    GET    /admin/users/{id} | POST {email?, name?, status?, memberships?, version?, author?} | DELETE

  Agent 6 -- AI assistant:
    POST /projects                            {"new": {"title", "author"?, "client"?}} -> empty native project
    GET  /assistant/status                    -> {backend: "claude"|"offline", model, recipes}
    POST /assistant/sessions                  {"project_id"?, "user"?} -> session
    GET  /assistant/sessions/{sid}            -> session + transcript
    POST /assistant/sessions/{sid}/messages   {"text": "..."} -> {reply, steps, proposals, committed, project_id}
    POST /assistant/sessions/{sid}/proposals/{command_id}/apply | /reject
    GET  /assistant/settings                  -> backend / model / whether a key is configured (never the key)
    POST /assistant/settings                  {"api_key"?, "clear_key"?, "model"?, "backend"?, "test"?}
    POST /assistant/settings/test             {"target": "anthropic"|"litellm"|"whisper", ...} -> reachability / key check
    POST /assistant/sessions/{sid}/attachments  raw file body + X-File-Name header -> {id, name, kind, size}
    GET  /assistant/attachments/{id}          the file (images/PDF inline, others as download)
    POST /assistant/transcribe                raw audio body (Content-Type audio/*) -> {"text"} via the Whisper server

  Organisations (tenancy.py; server started with a platform, the default of `cli serve`): every route
  needs a session cookie and sees the database of the session's organisation only.
    GET  /auth/status | /auth/me              setup needed? / the account, its organisation and organisations
    POST /auth/setup {email, name, password}  the first account (platform admin), only when there is none
    POST /auth/login {email, password, org_id?} | /auth/switch {org_id} | /auth/logout | /auth/password {old, new}
    GET|POST /platform/orgs[/{org_id}], /platform/users[/{usr_id}], GET /platform/audit   (platform admins)
    GET|POST /platform/settings {signup_enabled, trial_days}   self-service sign-up on / off, trial length
    POST /auth/signup {org_name, name, email, password}  self-service (when enabled): a new organisation on trial,
                                               its first account is its administrator; session opened
    GET  /auth/join?token= | POST /auth/join {token, name?, password}  join an organisation from its invitation
    GET  /org/members                          the members of my organisation and the pending invitations
    POST /org/members/invite {email, role} | POST|DELETE /org/members/{usr_id} {role} | POST /org/invites/{id}/resend
    DELETE /org/invites/{id}                   (organisation administrators): invite, change role, remove, revoke
    A trial that has ended: the organisation's data stays readable, every change answers 403 TRIAL_EXPIRED.
    GET|POST /feedback[...]                   collaborative space: requests / bugs, votes, lifecycle (feedback.py)
    Rights (step 2): every route needs the EtapX Admin right of its module (_required_right), checked by the
    server: organisation admins have them all, members those of their EtapX Admin roles (default: engineer).
    GET /shares?project_id= | POST /shares {project_id, email, role, include_subprojects, expires_at}
    POST|DELETE /shares/{shr_id}             share a project with accounts of other organisations (Manage write)
    POST /auth/guest {share_id} | /auth/leave  open a project shared with me / back to my organisation; a guest
                                               reaches that project (and its sub-projects) only (_guest_gate)
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

from .pipeline import CommandPipeline
from .store import Store

_PROJECT_TOOL_RE = re.compile(r"^/projects/([^/]+)/tools/([^/]+)$")
_PROJECT_RE = re.compile(r"^/projects/([^/]+)$")
_PROJECT_HISTORY_RE = re.compile(r"^/projects/([^/]+)/history$")
_PROJECT_EXPORT_RE = re.compile(r"^/projects/([^/]+)/export$")
_PROJECT_ACTION_RE = re.compile(r"^/projects/([^/]+)/(rename|restore)$")
_LIBRARY_FN_RE = re.compile(r"^/library/functions/([^/]+)$")
_LIBRARY_OPS_RE = re.compile(r"^/library/operations(?:/(op\.[a-z_]+\.[a-z_]+|mop_[0-9a-f]{12}))?$")
def zipfile_error():
    import zipfile

    return zipfile.BadZipFile


_PARTS_RE = re.compile(r"^/parts(?:/(classes|import|labels|harvest|qet-collection|part_[0-9a-f]{12}))?$")
_MANAGE_TPL_RE = re.compile(r"^/manage/templates(?:/(tpl_[0-9a-f]{12})(?:/(instantiate))?)?$")
_LIFECYCLE_RE = re.compile(r"^/lifecycles(?:/(lc_[0-9a-f]{12})(?:/(duplicate))?|/(assign|states)|/objects/(.+?)(?:/(transition))?)?$")
_S2Z_RE = re.compile(r"^/manage/files/(pf_[0-9a-f]{12})/s2z(?:/([^/]+))?$")  # SEE Schematic Studio viewer
_MANAGE_RE = re.compile(r"^/manage/(?:projects(?:/([^/]+)(?:/(meta|items|files))?)?|items/(mi_[0-9a-f]{12})|files/(pf_[0-9a-f]{12})|dashboard)$")
_INSIGHT_RE = re.compile(r"^/insight/models/(m3d_[0-9a-f]{12})(/glb|/classes|/enrichment|/reset)?$")
_WAREHOUSE_RE = re.compile(r"^/warehouse/projects/([^/]+)/(?:locations(?:/(create|update|delete_many|delete))?|(identify)(?:/(apply))?"
                           r"|(generate)(?:/(plan|distribution))?|(members)(?:/(progress))?|(mounted3d)|(reset)|(conformity-report))$")
_TRACE_RE = re.compile(r"^/trace/(?:(projects)(?:/([^/]+)(?:/(releases|integrity))?)?|releases/(rel_[0-9a-f]{12})"
                       r"(?:/(proof|documents)(?:/(\d{1,4}))?)?|(verify))$")
_MANUFACTURING_RE = re.compile(r"^/manufacturing/(?:projects/([^/]+)/(overview|bom|wiring|labels|orders|settings|export|operations)|orders/(mo_[0-9a-f]{12}))$")
# annotations on any object (annotations.py) and the "same object" links between representations
# the model (model.py): GET the model of a project's hierarchy | GET/POST its journal | GET an object
_MODEL_RE = re.compile(r"^/model/projects/([^/]+)(?:/(changes|objects|impacts|update)(?:/(mo_[0-9a-f]{12}|mi_[0-9a-f]{12}))?)?$")
_ADMIN_RE = re.compile(r"^/admin/(overview|roles|audit|referentials|whoami|projects|environments|users|tag-rules)(?:/((?:env|usr)_[0-9a-f]{12}|proj_[0-9a-f]{12}|[A-Za-z0-9_-]{1,64}))?$")
_ANNOT_RE = re.compile(r"^/annotations(?:/(summary|inbox|report|export\.bcf|import|an_[0-9a-f]{12})(?:/(replies|task|verify))?)?$")
_OBJECTS_RE = re.compile(r"^/objects/(?:(resolve)|links(?:/(ol_[0-9a-f]{12}))?)$")
_LIBRARY_PREVIEW_RE = re.compile(r"^/library/functions/([^/]+)/preview$")
_SESSION_RE = re.compile(r"^/assistant/sessions/([^/]+)$")
_SESSION_MSG_RE = re.compile(r"^/assistant/sessions/([^/]+)/messages$")
_SESSION_ATT_RE = re.compile(r"^/assistant/sessions/([^/]+)/attachments$")
_SESSION_ATT_PF_RE = re.compile(r"^/assistant/sessions/([^/]+)/attachments/from-project-file$")
_ATTACHMENT_RE = re.compile(r"^/assistant/attachments/([^/]+)$")
_SESSION_DECIDE_RE = re.compile(r"^/assistant/sessions/([^/]+)/proposals/([^/]+)/(apply|reject)$")

STATIC_DIR = Path(__file__).parent / "static"
MAX_JSON_BODY = 20 * 1024 * 1024  # a JSON request body larger than this is refused (413)


class _HttpError(Exception):
    """A request that cannot be served: answered as JSON with this status."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def content_disposition(disposition: str, filename: str) -> str:
    """RFC 6266 / 5987: an ASCII fallback filename plus filename*=UTF-8''...;
    CR, LF and quotes never reach the header."""
    from urllib.parse import quote

    clean = re.sub(r'[\r\n"\\]', "", filename or "") or "download"
    ascii_name = re.sub(r"[^A-Za-z0-9._ ()+-]", "_", clean)
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(clean, safe='')}"
_STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/components.css": ("components.css", "text/css; charset=utf-8"),  # shared UI components (DESIGN.md at the repository root)
    "/xselect.js": ("xselect.js", "application/javascript; charset=utf-8"),  # themed project pickers (DESIGN.md)
    "/i18n.js": ("i18n.js", "application/javascript; charset=utf-8"),
    "/version.js": ("version.js", "application/javascript; charset=utf-8"),  # product version (YY).nn.yy.zzzz, bottom left: generated (version.py)
    "/dock.js": ("dock.js", "application/javascript; charset=utf-8"),
    "/docs.js": ("docs.js", "application/javascript; charset=utf-8"),
    "/titlebar.js": ("titlebar.js", "application/javascript; charset=utf-8"),
    "/catalog_module.js": ("catalog_module.js", "application/javascript; charset=utf-8"),  # EtapX Catalog
    "/warehouse_module.js": ("warehouse_module.js", "application/javascript; charset=utf-8"),  # EtapX Model
    "/insight_module.js": ("insight_module.js", "application/javascript; charset=utf-8"),  # EtapX 3DInsight
    "/manage_module.js": ("manage_module.js", "application/javascript; charset=utf-8"),  # EtapX Manage
    "/manufacturing_module.js": ("manufacturing_module.js", "application/javascript; charset=utf-8"),  # EtapX Manufacturing
    "/trace_module.js": ("trace_module.js", "application/javascript; charset=utf-8"),  # EtapX Trace
    "/equipment_module.js": ("equipment_module.js", "application/javascript; charset=utf-8"),  # EtapX Catalog: equipment
    "/operations_module.js": ("operations_module.js", "application/javascript; charset=utf-8"),  # EtapX Catalog: manufacturing operations
    "/autoconnect.js": ("autoconnect.js", "application/javascript; charset=utf-8"),
    "/annotations.js": ("annotations.js", "application/javascript; charset=utf-8"),  # annotations on any object
    "/admin_module.js": ("admin_module.js", "application/javascript; charset=utf-8"),  # EtapX Admin
    "/lifecycle.js": ("lifecycle.js", "application/javascript; charset=utf-8"),  # object lifecycles
    "/s2z_viewer.html": ("s2z_viewer.html", "text/html; charset=utf-8"),  # SEE Schematic Studio: .s2z viewer
    "/login.html": ("login.html", "text/html; charset=utf-8"),  # organisations: sign-in / first account (tenancy.py)
    "/platform.html": ("platform.html", "text/html; charset=utf-8"),  # organisations and accounts (platform admins)
    "/org.html": ("org.html", "text/html; charset=utf-8"),  # the members of my organisation (its administrators invite)
    "/feedback.html": ("feedback.html", "text/html; charset=utf-8"),  # collaborative space: requests and bugs (feedback.py)
    "/feedback.js": ("feedback.js", "application/javascript; charset=utf-8"),  # its list / sheet (also in platform.html)
    "/auth.js": ("auth.js", "application/javascript; charset=utf-8"),  # the session in the app (account, organisation)
    "/share.js": ("share.js", "application/javascript; charset=utf-8"),  # share a project with other organisations
    "/assistant.js": ("assistant.js", "application/javascript; charset=utf-8"),  # Agent 6
    "/assistant_settings.js": ("assistant_settings.js", "application/javascript; charset=utf-8"),
    "/assistant_voice.js": ("assistant_voice.js", "application/javascript; charset=utf-8"),
    "/assistant_files.js": ("assistant_files.js", "application/javascript; charset=utf-8"),
    "/assistant_dashboard.js": ("assistant_dashboard.js", "application/javascript; charset=utf-8"),
    # A curated, REAL subset of the QElectroTech element library (see
    # static/symbols_catalog.json's build script for scope/licensing) --
    # not hand-drawn approximations. Served as a plain static asset so the
    # frontend can fetch() it once and search it client-side.
    "/symbols_catalog.json": ("symbols_catalog.json", "application/json; charset=utf-8"),
}


def _with_access(prev, access: str):
    """A filter of the answer of GET /projects/{id}: + access (read | write: may the session edit the
    schematic) so that EtapX Schematic hides its editing tools when it may not."""
    def f(payload):
        payload = prev(payload) if prev else payload
        return dict(payload, access=access) if isinstance(payload, dict) else payload
    return f


def _hide_projects(hidden: set):
    """A filter of JSON answers: entries of projects the session may not see are removed (a project,
    an object with its project_id, a key that is a project id), down to three levels."""
    def is_hidden(x) -> bool:
        return isinstance(x, dict) and (x.get("project_id") in hidden or x.get("id") in hidden)

    def strip(x, depth=0):
        if depth > 3:
            return x
        if isinstance(x, list):
            return [strip(i, depth + 1) for i in x if not is_hidden(i)]
        if isinstance(x, dict):
            return {k: strip(v, depth + 1) for k, v in x.items() if k not in hidden}
        return x
    return lambda payload: strip(payload) if hidden else payload


# organisations, step 2: the right a route needs (EtapX Admin rights: none < read < write < admin)
_RIGHT_OF_SEGMENT = {"projects": "design", "tools": "design", "parts": "catalog", "library": "catalog", "warehouse": "warehouse",
                     "insight": "insight", "manage": "manage", "manufacturing": "manufacturing", "trace": "trace",
                     "admin": "admin", "annotations": "annotations", "objects": "annotations",
                     "model": "warehouse"}  # the model (model.py): the right of EtapX Model
_POST_READS = ("/lifecycles/states", "/trace/verify", "/assistant/sessions", "/insight/sync/preview")  # POST, but they change nothing


def _is_write(path: str, method: str) -> bool:
    """A request that changes something (POST / DELETE... except the reads sent as POST)."""
    return method != "GET" and path not in _POST_READS and not re.match(r"^/library/functions/[^/]+/preview$", path) \
        and not re.match(r"^/warehouse/projects/[^/]+/conformity-report$", path)  # a report: it changes nothing


def _required_right(path: str, method: str):
    """-> ((right keys, any of them), level) | None (no check: help, session, static files)."""
    seg = path.split("/")[1] if path.startswith("/") else ""
    write = _is_write(path, method)
    m = _PROJECT_TOOL_RE.match(path)
    if m and method == "POST":
        from .handlers import QUERY_HANDLERS

        return ("design",), ("read" if m.group(2) in QUERY_HANDLERS else "write")
    if seg == "assistant":
        if path.startswith("/assistant/settings") and method != "GET":
            return ("admin",), "write"
        if _SESSION_DECIDE_RE.match(path) and path.endswith("/apply"):
            return ("design", "manage"), "write"
        return ("design", "manage"), "read"
    if seg == "lifecycles":
        if path.startswith("/lifecycles/objects/"):
            return ("manage",), ("write" if write else "read")
        return (("admin",), "write") if write else (("manage",), "read")
    key = _RIGHT_OF_SEGMENT.get(seg)
    if key is None:
        return None
    return (key,), ("write" if write else "read")


# organisations (tenancy.py): pages that need a session (else: the sign-in page); every other static
# file (scripts, styles, symbols) holds no data and is served to anyone
_SESSION_PAGES = {"/", "/index.html", "/s2z_viewer.html", "/platform.html", "/feedback.html", "/org.html"}


def make_handler(pipeline: CommandPipeline, store: Store, assistant=None, platform=None):
    """platform (tenancy.Platform): organisations mode -- every request is signed in (cookie) and sees
    the database of its organisation only; store / pipeline then stand for that organisation's ones.
    Without it: one database, no sign-in (tests, single-user installs started with --no-auth)."""
    _assistant = [assistant]
    from .trace import service as _trace_service

    tenants = requests_ = None
    if platform is None:
        _trace_service.migrate(store)  # EtapX Trace: explicit migration of the trace_* tables at server start
    else:
        from . import tenancy as TN

        tenants = TN.Tenants(platform, assistant)  # one Store / pipeline / assistant per organisation
        from . import feedback as FB

        requests_ = FB.Requests(platform)  # collaborative space: feature requests / bugs (platform database)
        from .assistant import agent as _agent

        _agent.SCOPE_HOOK = TN.guest_scope  # a guest's assistant: its shared project only, within its role
        store = TN.Proxy(lambda: TN.current().store)
        pipeline = TN.Proxy(lambda: TN.current().pipeline)

    def get_assistant():
        if tenants is not None:
            return TN.current().get_assistant()
        if _assistant[0] is None:
            from .assistant.agent import Assistant

            _assistant[0] = Assistant(store, pipeline)
        return _assistant[0]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # quieter test output
            pass

        def _send_json(self, status: int, payload: dict, headers: Optional[dict] = None):
            if status == 200 and getattr(self, "_resp_filter", None) is not None:
                payload = self._resp_filter(payload)  # organisations: projects this session may not see are removed
            self._last_status = status
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _send_text(self, status: int, text: str, content_type: str, filename: str = None):
            body = text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if filename:
                self.send_header("Content-Disposition", content_disposition("attachment", filename))
            else:
                # Served files (index.html/app.js/styles.css) are re-read from
                # disk on every request (see do_GET below) specifically so
                # editing them takes effect without restarting the server --
                # but with no cache headers at all, browsers apply their own
                # heuristic caching and can serve a stale copy on a plain
                # reload. This is dev-loop-only software (see README, "Why no
                # web framework"), so unconditionally disabling caching here
                # is the right trade-off, not a real production concern.
                self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict:
            if getattr(self, "_json_cache", None) is not None:  # already read (organisations: the guest gate)
                return self._json_cache
            body = self._raw_cache if getattr(self, "_raw_cache", None) is not None else self._read_json_body_raw()
            if tenants is not None and TN.current_me() is not None:
                me = TN.current_me()  # the author of a change is the signed-in account, not what the page sends
                name = me["user"]["name"] or me["user"]["email"]
                if me.get("guest"):
                    own = (me.get("home_org") or (me.get("orgs") or [{}])[0]).get("name") or "externe"
                    name = f"{name} ({own}, invité)"
                for key in ("actor", "author"):
                    if isinstance(body.get(key), dict):
                        body[key] = dict(body[key], name=name, email=me["user"]["email"])
            self._json_cache = body
            return body

        def _read_json_body_raw(self) -> dict:
            if getattr(self, "_raw_cache", None) is not None:  # already read (organisations: routing, shared states)
                return self._raw_cache
            try:
                length = int(self.headers.get("Content-Length", 0) or 0)
            except ValueError:
                raise _HttpError(400, "VALIDATION_ERROR", "invalid Content-Length")
            if length < 0:
                raise _HttpError(400, "VALIDATION_ERROR", "invalid Content-Length")
            if length > MAX_JSON_BODY:
                self.close_connection = True  # the body is not read
                raise _HttpError(413, "PAYLOAD_TOO_LARGE", f"request body larger than {MAX_JSON_BODY // (1024 * 1024)} MB")
            if length == 0:
                return {}
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except (UnicodeDecodeError, ValueError):
                raise _HttpError(400, "VALIDATION_ERROR", "invalid JSON body")
            if not isinstance(body, dict):
                raise _HttpError(400, "VALIDATION_ERROR", "JSON object expected")
            self._raw_cache = body  # read once (organisations: the request may be routed before its handler reads it)
            return body

        # ---- organisations: sign-in, the session's organisation, platform administration ----------------
        def _cookie_token(self) -> Optional[str]:
            from http.cookies import SimpleCookie

            try:
                c = SimpleCookie(self.headers.get("Cookie") or "")
            except Exception:  # noqa: BLE001 — a malformed header: no session
                return None
            m = c.get(TN.COOKIE)
            return m.value if m else None

        def _same_origin(self) -> bool:
            origin = self.headers.get("Origin")
            return not origin or urlparse(origin).netloc == (self.headers.get("Host") or "")

        def _session_cookie(self, token: Optional[str]) -> dict:
            if token:
                return {"Set-Cookie": f"{TN.COOKIE}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={TN.SESSION_TTL}"}
            return {"Set-Cookie": f"{TN.COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"}

        def _redirect(self, location: str):
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _api_error(self, exc, headers=None):
            status = {"UNAUTHENTICATED": 401, "FORBIDDEN": 403, "NOT_FOUND": 404}.get(exc.code, 400)
            return self._send_json(status, {"ok": False, "errors": [exc.to_dict()]}, headers)

        def _gate(self) -> bool:
            """Before every route in organisations mode: True = go on, bound to the session's organisation."""
            from .errors import ApiError

            parsed = urlparse(self.path)
            path, method = parsed.path, self.command
            if method != "GET" and not self._same_origin():
                self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "cross-origin request refused"}]})
                return False
            token = self._cookie_token()
            if path.startswith("/auth/"):
                try:
                    self._auth(path, method, token)
                except ApiError as exc:
                    self._api_error(exc)
                return False
            if path in _STATIC_FILES and path not in _SESSION_PAGES:
                return True  # code, styles, symbols: no data
            me = platform.resolve(token)
            if me is None:
                if method == "GET" and path in _SESSION_PAGES:
                    from urllib.parse import quote

                    nxt = path + (("?" + parsed.query) if parsed.query else "")
                    self._redirect("/login.html" + ("" if nxt == "/" else "?next=" + quote(nxt, safe="")))
                else:
                    self._send_json(401, {"ok": False, "errors": [{"code": "UNAUTHENTICATED", "message": "connexion requise"}]},
                                    self._session_cookie(None) if token else None)
                return False
            if path == "/feedback" or path.startswith("/feedback/"):  # every account, guests too (feedback.py)
                try:
                    self._feedback(path, method, parsed.query, me)
                except ApiError as exc:
                    if exc.code == "CONCURRENT_MODIFICATION":
                        self._send_json(409, {"ok": False, "errors": [exc.to_dict()]})
                    else:
                        self._api_error(exc)
                return False
            if path.startswith("/platform/"):
                if not me["user"]["platform_admin"]:
                    self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "administrateurs de la plateforme seulement"}]})
                    return False
                try:
                    self._platform_api(path, method, me)
                except ApiError as exc:
                    self._api_error(exc)
                return False
            if path == "/platform.html" and not me["user"]["platform_admin"]:
                self._redirect("/")
                return False
            tenant = tenants.get(me["org"]["id"])
            TN.bind(tenant, me)
            if path in _STATIC_FILES:  # the application's pages: their data comes through the routes below
                return True
            if path == "/org/members" or path.startswith("/org/"):  # the members of my organisation (not as a guest)
                try:
                    self._org_members(path, method, me)
                except ApiError as exc:
                    self._api_error(exc)
                return False
            if _is_write(path, method) and platform.read_only(me["org"]["id"]):  # a trial that has ended
                self._send_json(403, {"ok": False, "errors": [{"code": "TRIAL_EXPIRED", "message":
                                "période d'essai terminée : vos données restent consultables ; contactez ETAP pour vous abonner "
                                "ou prolonger l'essai"}]})
                return False
            if me.get("guest"):  # a project shared by another organisation: that project only
                return self._guest_gate(parsed, method, me, tenant.store)
            routed = self._route_shared(parsed, method, me, tenant)
            if routed is not None:  # a project shared with this account by another organisation
                return routed
            me["rights"] = TN.rights_for(tenant.store, me)
            if path == "/shares" or path.startswith("/shares/"):
                try:
                    self._shares(path, method, parsed.query, me, tenant.store)
                except ApiError as exc:
                    self._api_error(exc)
                return False
            rights = me["rights"]
            scope = TN.member_scope(tenant.store, me)  # environments of EtapX Admin: projects it may see
            if scope is not None:
                pid = self._project_of(parsed, tenant.store)
                if pid and pid in scope["hidden"]:
                    self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "introuvable"}]})
                    return False
                env = scope["env_of"].get(pid) if pid else None
                if env in scope["env_rights"]:
                    rights = scope["env_rights"][env]  # the role of the project's environment
                if scope["hidden"]:
                    self._resp_filter = _hide_projects(scope["hidden"])
            if method == "GET" and path == "/manage/dashboard" and TN.LEVEL_RANK.get(rights.get("manage", "none"), 0) >= 1:
                prev0, org_id = self._resp_filter, me["org"]["id"]

                def add_counts(payload, prev=prev0):  # « shared with N people » on my projects
                    payload = prev(payload) if prev else payload
                    if isinstance(payload, dict) and isinstance(payload.get("projects"), list):
                        counts = self._shares_out_counts(org_id, payload["projects"])
                        if counts:
                            payload = dict(payload, projects=[dict(p, shares_out=counts[p["id"]]) if p.get("id") in counts else p
                                                              for p in payload["projects"]])
                    return payload
                self._resp_filter = add_counts
            if method == "GET" and path in ("/projects", "/manage/dashboard"):
                extra = self._shared_rows(path, parse_qs(parsed.query), me, tenant)
                if extra:  # the projects shared with this account, listed with its own (marked « shared »)
                    prev = self._resp_filter

                    def add(payload, prev=prev, extra=extra):
                        payload = prev(payload) if prev else payload
                        if isinstance(payload, dict) and isinstance(payload.get("projects"), list):
                            have = {p.get("id") for p in payload["projects"] if isinstance(p, dict)}
                            payload = dict(payload, projects=payload["projects"] + [x for x in extra if x["id"] not in have])
                        return payload
                    self._resp_filter = add
            if method == "POST" and path == "/lifecycles/states":
                extra = self._shared_states(me, tenant)
                if extra:  # the states of objects of projects shared with this account (their organisation's lifecycles)
                    prev = self._resp_filter

                    def add_states(payload, prev=prev, extra=extra):
                        payload = prev(payload) if prev else payload
                        if isinstance(payload, dict) and isinstance(payload.get("states"), dict):
                            payload = dict(payload, states={**extra, **payload["states"]})
                        return payload
                    self._resp_filter = add_states
            if method == "GET" and re.fullmatch(r"/projects/[^/]+", path):
                can = TN.LEVEL_RANK.get(rights.get("design", "none"), 0) >= TN.LEVEL_RANK["write"]
                self._resp_filter = _with_access(self._resp_filter, "write" if can else "read")
            need = _required_right(path, method)
            if need is not None:
                keys, level = need
                have = max((TN.LEVEL_RANK.get(rights.get(k, "none"), 0) for k in keys), default=0)
                if have < TN.LEVEL_RANK[level]:
                    self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN",
                                                                    "message": f"droit insuffisant : {' / '.join(keys)} ({level})"}]})
                    return False
            return True

        def _project_of(self, parsed, st) -> Optional[str]:
            """The project a request is about (path, ?project_id=, or the owner of the object it names)."""
            path = parsed.path
            m = re.match(r"^/(?:manage/|warehouse/|trace/|manufacturing/|model/)?projects/([^/]+)", path) or re.match(r"^/admin/projects/(proj_[0-9a-f]{12})", path)
            if m:
                return m.group(1)

            def owner(table, oid):
                with st._lock:
                    try:
                        r = st.conn.execute(f"SELECT project_id FROM {table} WHERE id=?", (oid,)).fetchone()
                    except Exception:  # noqa: BLE001 — table not created yet
                        return None
                return r[0] if r else None
            m = re.match(r"^/manage/(items|files)/((?:mi|pf)_[0-9a-f]{12})", path)
            if m:
                return owner("manage_items" if m.group(1) == "items" else "project_files", m.group(2))
            m = re.match(r"^/annotations/(an_[0-9a-f]{12})", path)
            if m:
                return owner("annotations", m.group(1))
            m = re.match(r"^/insight/models/(m3d_[0-9a-f]{12})", path)
            if m:
                return owner("insight_models", m.group(1))
            m = re.match(r"^/assistant/sessions/([^/]+)", path)
            if m:  # a conversation of the AI assistant: its project
                return owner("assistant_sessions", m.group(1))
            m = re.match(r"^/lifecycles/objects/(.+?)(?:/transition)?$", path)
            if m:
                from urllib.parse import unquote

                kind, _, oid = unquote(m.group(1)).partition(":")
                if kind in ("project", "folio"):
                    return oid.partition("/")[0]
                if kind == "object":
                    kind, oid = "model", oid.partition("/")[0]
                tbl = {"item": "manage_items", "annotation": "annotations", "model": "insight_models",
                       "function": "fl_nodes", "location": "fl_nodes"}.get(kind)
                return tbl and owner(tbl, oid)
            pid = parse_qs(parsed.query).get("project_id", [None])[0]
            return pid or None

        # ---- projects shared with this account by other organisations, reached from its own session --------
        _OBJECT_PATH = re.compile(r"^/(?:manage/(?:items|files)/|annotations/an_|insight/models/m3d_|lifecycles/objects/|assistant/sessions/[^/]+)")

        @staticmethod
        def _share_allowed(sh, st) -> set:
            """The projects a share opens (its project, its sub-projects if included), out of the recycle bin."""
            from . import manage as G

            allowed = {sh["project_id"]}
            if sh["include_subprojects"]:
                try:
                    allowed |= set(G._descendants(st, sh["project_id"]))
                except Exception:  # noqa: BLE001 — project deleted meanwhile
                    pass
            return allowed & {p["id"] for p in st.list_projects(include_archived=False, include_manage=True)}

        def _route_shared(self, parsed, method: str, me: dict, tenant):
            """A request about a project of another organisation shared with this account: served by that
            organisation's database, as its guest (the share's role) for this request only. None = not one."""
            path = parsed.path
            pid = self._project_of(parsed, tenant.store)
            body_pid = path in ("/annotations", "/assistant/sessions") and method == "POST"
            if not pid and not body_pid and not self._OBJECT_PATH.match(path):
                return None
            if pid:
                try:
                    tenant.store.project_title(pid)
                    return None  # a project of the session's organisation
                except Exception:  # noqa: BLE001 — not here
                    pass
            shares = platform.received_share_rows(me["user"]["id"], me["org"]["id"])
            if not shares:
                return None
            if body_pid:
                pid = str(self._read_json_body_raw().get("project_id") or "") or None
            for sh in shares:
                t = tenants.get(sh["owner_org_id"])
                p = self._project_of(parsed, t.store) if (not pid or self._OBJECT_PATH.match(path)) else pid
                if p and p in self._share_allowed(sh, t.store):
                    gme = platform.guest_me(me, sh)
                    TN.bind(t, gme)
                    return self._guest_gate(parsed, method, gme, t.store)
            return None

        def _shared_rows(self, path: str, qs: dict, me: dict, tenant) -> list:
            """The rows of the projects shared with this account (GET /projects, /manage/dashboard), each with
            shared = {share_id, role, org, shared_by}; a project reached by several shares: the highest role."""
            from . import manage as G

            rows = {}
            shares = platform.received_share_rows(me["user"]["id"], me["org"]["id"])
            for sh in shares:
                t = tenants.get(sh["owner_org_id"])
                st = t.store
                try:
                    allowed = self._share_allowed(sh, st)
                    if not allowed:
                        continue
                    TN.bind(t, platform.guest_me(me, sh))
                    if path == "/manage/dashboard":
                        found = G.dashboard(st, only=allowed)  # the shared projects only, not the whole organisation
                    else:
                        found = []
                        manage = qs.get("include_manage", ["0"])[0] in ("1", "true")
                        for p in st.list_projects(include_archived=False, include_manage=True):
                            if p["id"] not in allowed:
                                continue
                            meta = G.get_meta(st, p["id"])
                            p["type"] = meta.get("type") or "design"
                            p["parent_id"] = meta.get("parent_id") or ""
                            p["category"] = meta.get("category") or ""
                            if manage or p["type"] != "manage":
                                found.append(p)
                except Exception:  # noqa: BLE001 — one organisation unavailable: the others still list
                    continue
                finally:
                    TN.bind(tenant, me)
                tag = {"share_id": sh["id"], "role": sh["role"], "org": {"code": sh["org_code"], "name": sh["org_name"]},
                       "shared_by": sh["created_by"], "project_id": sh["project_id"]}
                for p in found:
                    if p.get("parent_id") not in allowed:
                        p["parent_id"] = ""
                    p["env"] = None
                    p["shared"] = tag
                    old = rows.get(p["id"])
                    if old is None or TN.SHARE_RANK.get(sh["role"], 0) > TN.SHARE_RANK.get(old["shared"]["role"], 0):
                        rows[p["id"]] = p
            return list(rows.values())

        @staticmethod
        def _ref_project(st, ref) -> Optional[str]:
            """The project of a lifecycle object reference (project:, folio:, item:, annotation:, model:)."""
            kind, _, oid = str(ref or "").partition(":")
            if kind == "project":
                return oid
            if kind == "folio":
                return oid.partition("/")[0]
            if kind == "object":  # object:<3D model id>/<kind>/<name>: the project of the model
                kind, oid = "model", oid.partition("/")[0]
            table = {"item": "manage_items", "annotation": "annotations", "model": "insight_models",
                     "function": "fl_nodes", "location": "fl_nodes"}.get(kind)  # a function / location (EtapX Model)
            if not table:
                return None
            with st._lock:
                try:
                    r = st.conn.execute(f"SELECT project_id FROM {table} WHERE id=?", (oid,)).fetchone()
                except Exception:  # noqa: BLE001 — table not created yet
                    return None
            return r[0] if r else None

        def _shared_states(self, me: dict, tenant) -> dict:
            """POST /lifecycles/states: the refs that belong to shared projects, read in their organisation."""
            from . import lifecycle as LC

            shares = platform.received_share_rows(me["user"]["id"], me["org"]["id"])
            if not shares:
                return {}
            refs = self._read_json_body_raw().get("refs")
            refs = [str(r) for r in refs if isinstance(r, str)] if isinstance(refs, list) else []
            out = {}
            for sh in shares:
                t = tenants.get(sh["owner_org_id"])
                try:
                    allowed = self._share_allowed(sh, t.store)
                    mine = [r for r in refs if r not in out and self._ref_project(t.store, r) in allowed]
                    if mine:
                        TN.bind(t, platform.guest_me(me, sh))
                        out.update(LC.states_for(t.store, mine))
                except Exception:  # noqa: BLE001 — one organisation unavailable: the others still answer
                    continue
                finally:
                    TN.bind(tenant, me)
            return out

        def _sweep_shares(self):
            """After a deletion: the shares of projects that no longer exist end (their guests leave)."""
            me = TN.current_me()
            if not me or me.get("guest"):
                return
            st = TN.current().store
            for s in platform.list_shares(me["org"]["id"]):
                try:
                    st.project_title(s["project_id"])
                except Exception:  # noqa: BLE001 — purged
                    platform.revoke_share(me["org"]["id"], s["id"], me["user"]["email"])

        # ---- a guest (project shared by another organisation): only that project and its sub-projects
        def _guest_gate(self, parsed, method: str, me: dict, st) -> bool:
            from . import manage as G
            from .handlers import QUERY_HANDLERS

            path, g = parsed.path, me["guest"]
            qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            rank = TN.SHARE_RANK.get(g["role"], 0)
            allowed = {g["project_id"]}
            if g["include_subprojects"]:
                try:
                    allowed |= set(G._descendants(st, g["project_id"]))
                except Exception:  # noqa: BLE001 — project deleted meanwhile
                    pass
            every = {p["id"] for p in st.list_projects(include_archived=True, include_manage=True)}
            live = {p["id"] for p in st.list_projects(include_archived=False, include_manage=True)}
            allowed &= live  # a project in the recycle bin is not shared any more
            self._resp_filter = _hide_projects(every - allowed)  # no other project shows up in an answer
            write = method != "GET"

            def hidden():
                self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "introuvable"}]})
                return False

            def ok_if(role):
                if rank >= TN.SHARE_RANK[role]:
                    return True
                self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": f"rôle d'invité insuffisant ({g['role']})"}]})
                return False

            def owner(table, oid):
                with st._lock:
                    try:
                        r = st.conn.execute(f"SELECT project_id FROM {table} WHERE id=?", (oid,)).fetchone()
                    except Exception:  # noqa: BLE001 — table not created yet
                        return None
                return r[0] if r else None

            def ref_project(ref):
                kind, _, oid = str(ref or "").partition(":")
                if kind == "project":
                    return oid
                if kind == "folio":
                    return oid.partition("/")[0]
                return {"item": lambda: owner("manage_items", oid), "annotation": lambda: owner("annotations", oid),
                        "model": lambda: owner("insight_models", oid)}.get(kind, lambda: None)()

            if path.startswith("/docs") or (path == "/assistant/status" and not write):
                return True
            # the AI assistant, on the shared project only (agent.py: SCOPE_HOOK limits its tools to it and to the role)
            if path == "/assistant/sessions" and method == "POST":
                return True if self._read_json_body().get("project_id") in allowed else hidden()
            m = re.match(r"^/assistant/sessions/([^/]+)(?:/.*)?$", path)
            if m:
                return True if owner("assistant_sessions", m.group(1)) in allowed else hidden()
            if path == "/projects" and not write:  # the shared projects only
                projects = [p for p in st.list_projects(include_archived=False, include_manage=True) if p["id"] in allowed]
                for p in projects:
                    meta = G.get_meta(st, p["id"])
                    p["type"] = meta.get("type") or "design"
                    p["parent_id"] = meta.get("parent_id") if meta.get("parent_id") in allowed else ""
                    p["category"] = meta.get("category") or ""
                self._send_json(200, {"projects": projects})
                return False
            if path == "/manage/dashboard" and not write:
                rows = [p for p in G.dashboard(st) if p["id"] in allowed]
                for p in rows:
                    if p.get("parent_id") not in allowed:
                        p["parent_id"] = ""
                self._send_json(200, {"ok": True, "projects": rows})
                return False
            m = re.match(r"^/projects/([^/]+)(/.*)?$", path)
            if m:
                if m.group(1) not in allowed:
                    return hidden()
                sub = m.group(2) or ""
                if not write:
                    if not sub:  # EtapX Schematic: may this guest edit the schematic?
                        self._resp_filter = _with_access(self._resp_filter, "write" if rank >= TN.SHARE_RANK["editor"] else "read")
                    return True
                if sub.startswith("/tools/"):
                    return True if sub.split("/")[2] in QUERY_HANDLERS else ok_if("editor")
                self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "réservé à l'organisation du projet"}]})
                return False  # rename, restore, delete...
            m = re.match(r"^/manage/projects/([^/]+)(?:/(meta|items|files|actions))?$", path)
            if m:
                if m.group(1) not in allowed:
                    return hidden()
                if not write:
                    return True
                if method == "DELETE" or not m.group(2):
                    self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "réservé à l'organisation du projet"}]})
                    return False
                return ok_if("contributor")
            m = re.match(r"^/manage/(items|files)/((?:mi|pf)_[0-9a-f]{12})(/s2z(?:/[^/]+)?)?$", path)
            if m:
                if owner("manage_items" if m.group(1) == "items" else "project_files", m.group(2)) not in allowed:
                    return hidden()
                return True if not write else ok_if("contributor")
            if path == "/annotations" or path == "/annotations/summary":
                if not write:
                    return True if qs.get("project_id") in allowed else hidden()
                if path == "/annotations":
                    body = self._read_json_body()
                    if body.get("project_id") not in allowed:
                        return hidden()
                    return ok_if("commenter")
                return hidden()
            m = re.match(r"^/annotations/(an_[0-9a-f]{12})(?:/(replies|task|verify))?$", path)
            if m:
                if owner("annotations", m.group(1)) not in allowed:
                    return hidden()
                return True if not write else ok_if("commenter")
            if path == "/lifecycles" and not write:
                return True
            if path == "/lifecycles/states" and method == "POST":
                body = self._read_json_body()
                refs = body.get("refs") if isinstance(body.get("refs"), list) else []
                body["refs"] = [r for r in refs if ref_project(r) in allowed]  # the others: as if they did not exist
                return True
            m = re.match(r"^/lifecycles/objects/(.+?)(/transition)?$", path)
            if m:
                from urllib.parse import unquote

                if ref_project(unquote(m.group(1))) not in allowed:
                    return hidden()
                return True if not write else ok_if("contributor")
            if path == "/insight/models" and not write:
                return True if qs.get("project_id") in allowed else hidden()
            m = re.match(r"^/insight/models/(m3d_[0-9a-f]{12})(?:/glb|/classes)?$", path)
            if m and not write:
                return True if owner("insight_models", m.group(1)) in allowed else hidden()
            m = re.match(r"^/(?:trace|manufacturing|warehouse)/projects/([^/]+)(?:/.*)?$", path)
            if m and not write:
                return True if m.group(1) in allowed else hidden()
            return hidden()

        # ---- shares of the organisation's projects (owner side) -----------------------------------------
        def _shares(self, path: str, method: str, query: str, me: dict, st):
            """GET /shares?project_id= ; POST /shares {project_id, email, role, include_subprojects, expires_at} ;
            POST /shares/{id} {role, include_subprojects, expires_at} ; DELETE /shares/{id} (revoke)."""
            from .errors import ApiError

            org, actor = me["org"]["id"], me["user"]["email"]
            lv = TN.LEVEL_RANK.get(me["rights"].get("manage", "none"), 0)
            if lv < TN.LEVEL_RANK["read"] or (method != "GET" and lv < TN.LEVEL_RANK["write"]):
                raise ApiError("FORBIDDEN", "droit insuffisant : manage")
            m = re.match(r"^/shares(?:/(shr_[0-9a-f]{12})(/resend)?)?$", path)
            if not m:
                raise ApiError("NOT_FOUND", "no such route")
            sid = m.group(1)
            if sid and m.group(2) and method == "POST":  # a new invitation link (and e-mail)
                return self._send_json(200, {"ok": True, "share": self._invite_out(platform.resend_invite(org, sid, actor), me)})
            if not sid and method == "GET":
                q = parse_qs(query)
                pid = q.get("project_id", [None])[0]
                shares = platform.list_shares(org, pid)
                if pid and q.get("effective", ["0"])[0] in ("1", "true"):
                    shares += self._inherited_shares(org, pid, st)  # + those of its parents « with sub-projects »
                return self._send_json(200, {"ok": True, "shares": shares,
                                             "share_out": platform.get_org(org)["share_out"], "roles": list(TN.SHARE_ROLES)})
            if not sid and method == "POST":
                body = self._read_json_body()
                pid = str(body.get("project_id") or "")
                try:
                    title = st.project_title(pid)
                except Exception:  # noqa: BLE001
                    raise ApiError("NOT_FOUND", f"no such project: {pid}") from None
                return self._send_json(200, {"ok": True, "share": self._invite_out(platform.create_share(org, pid, title, body, actor), me)})
            if sid and method == "POST":
                return self._send_json(200, {"ok": True, "share": platform.update_share(org, sid, self._read_json_body(), actor)})
            if sid and method == "DELETE":
                platform.revoke_share(org, sid, actor)
                return self._send_json(200, {"ok": True})
            raise ApiError("NOT_FOUND", "no such route")

        @staticmethod
        def _ancestors(st, pid: str) -> list:
            """The parents of a project (nearest first), from EtapX Manage's meta.parent_id."""
            from . import manage as G

            out, seen, cur = [], {pid}, pid
            while True:
                try:
                    par = G.get_meta(st, cur).get("parent_id") or ""
                except Exception:  # noqa: BLE001 — deleted meanwhile
                    break
                if not par or par in seen:
                    break
                out.append(par)
                seen.add(par)
                cur = par
            return out

        def _inherited_shares(self, org: str, pid: str, st) -> list:
            out = []
            for a in self._ancestors(st, pid):
                for s in platform.list_shares(org, a):
                    if s["include_subprojects"]:
                        out.append(dict(s, inherited_from={"id": a, "title": s["project_title"]}))
            return out

        def _shares_out_counts(self, org: str, rows: list) -> dict:
            """For the dashboard: per project, the people (and their organisations) it is shared with, directly
            or through a parent shared « with sub-projects »."""
            by_pid = {}
            for s in platform.list_shares(org):
                by_pid.setdefault(s["project_id"], []).append(s)
            parent = {r.get("id"): r.get("parent_id") or "" for r in rows if isinstance(r, dict)}
            out = {}
            for pid in parent:
                people, orgs, cur, first, seen = set(), set(), pid, True, set()
                while cur and cur not in seen:
                    seen.add(cur)
                    for s in by_pid.get(cur, []):
                        if first or s["include_subprojects"]:
                            people.add(s["grantee"]["email"])
                            orgs.add((s["grantee"]["org"] or {}).get("code") or "")
                    cur, first = parent.get(cur, ""), False
                if people:
                    out[pid] = {"people": len(people), "orgs": sorted(o for o in orgs if o), "external": "" in orgs}
            return out

        def _public_base(self) -> str:
            import os

            base = os.environ.get("ETAPX_PUBLIC_URL") or self.headers.get("Origin") or f"http://{self.headers.get('Host') or 'localhost'}"
            return base.rstrip("/")

        def _org_members(self, path: str, method: str, me: dict):
            """/org/members (GET: every member), invite / role / remove / resend / revoke (organisation admins)."""
            from urllib.parse import quote

            from .errors import ApiError

            if me.get("guest"):
                raise ApiError("FORBIDDEN", "réservé aux membres de l'organisation")
            org, actor = me["org"]["id"], me["user"]["email"]
            if path == "/org/members" and method == "GET":
                return self._send_json(200, {"ok": True, **platform.list_members(org), "me": me["user"]["id"],
                                             "admin": me.get("role") == "admin", "mail_configured": TN.mail_configured()})
            if me.get("role") != "admin":
                raise ApiError("FORBIDDEN", "réservé aux administrateurs de l'organisation")

            def invite_out(out: dict) -> dict:
                token = out.pop("invite_token", None)
                if not token:
                    return out
                link = f"{self._public_base()}/login.html?join={quote(token)}"
                sent, error = TN.send_member_invitation(out["invite"]["email"], link, me["org"]["name"], out["invite"]["role"],
                                                        me["user"]["name"] or actor)
                return dict(out, invite_url=link, mailed=sent, mail_error=error, mail_configured=TN.mail_configured())

            if path == "/org/members/invite" and method == "POST":
                return self._send_json(200, {"ok": True, **invite_out(platform.invite_member(org, self._read_json_body(), actor))})
            m = re.match(r"^/org/members/(usr_[0-9a-f]{12})$", path)
            if m and method == "POST":
                return self._send_json(200, {"ok": True, "member": platform.set_member_role(org, m.group(1), str(self._read_json_body().get("role") or ""), actor)})
            if m and method == "DELETE":
                platform.remove_member(org, m.group(1), actor)
                return self._send_json(200, {"ok": True})
            m = re.match(r"^/org/invites/(oinv_[0-9a-f]{12})(/resend)?$", path)
            if m and method == "POST" and m.group(2):
                return self._send_json(200, {"ok": True, **invite_out(platform.resend_member_invite(org, m.group(1), actor))})
            if m and method == "DELETE" and not m.group(2):
                platform.revoke_member_invite(org, m.group(1), actor)
                return self._send_json(200, {"ok": True})
            return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})

        def _invite_out(self, share: dict, me: dict) -> dict:
            """A share waiting for its person: the invitation link (shown once to who shares) and its e-mail."""
            token = share.pop("invite_token", None)
            if not token:
                return share
            from urllib.parse import quote

            link = f"{self._public_base()}/login.html?invite={quote(token)}"
            info = {"org": me["org"], "project_title": share["project_title"], "role": share["role"]}
            sent, error = TN.send_invitation(share["grantee"]["email"], link, info, me["user"]["name"] or me["user"]["email"])
            return dict(share, invite_url=link, mailed=sent, mail_error=error, mail_configured=TN.mail_configured())

        def _auth(self, path: str, method: str, token: Optional[str]):
            """/auth/status | me (GET), /auth/setup | login | switch | logout | password (POST)."""
            if path == "/auth/status" and method == "GET":
                me = platform.resolve(token)
                return self._send_json(200, {"ok": True, "setup_needed": platform.setup_needed(), "signed_in": me is not None,
                                             **{k: v for k, v in platform.settings().items() if k in ("signup_enabled", "trial_days")}})
            if path == "/auth/me" and method == "GET":
                me = platform.resolve(token)
                if me is None:
                    return self._send_json(401, {"ok": False, "setup_needed": platform.setup_needed(),
                                                 "errors": [{"code": "UNAUTHENTICATED", "message": "connexion requise"}]})
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))})
            if path == "/auth/shares" and method == "GET":  # the projects shared with me (new = not notified yet)
                me = platform.resolve(token)
                if me is None:
                    return self._send_json(401, {"ok": False, "errors": [{"code": "UNAUTHENTICATED", "message": "connexion requise"}]})
                home = "" if me.get("guest") else me["org"]["id"]
                return self._send_json(200, {"ok": True, "shared": [x for x in platform.received_shares(me["user"]["id"])
                                                                    if not home or x["org"]["code"] != me["org"]["code"]]})
            if path == "/auth/invite" and method == "GET":  # the invitation page (the link's token is the proof)
                tok = parse_qs(urlparse(self.path).query).get("token", [""])[0]
                return self._send_json(200, {"ok": True, "invite": platform.invite_info(tok)})
            if path == "/auth/join" and method == "GET":  # an organisation's invitation (the link's token is the proof)
                tok = parse_qs(urlparse(self.path).query).get("token", [""])[0]
                return self._send_json(200, {"ok": True, "join": platform.join_info(tok)})
            if method != "POST":
                return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
            body = self._read_json_body()
            if path == "/auth/shares/seen":
                me = platform.resolve(token)
                if me is None:
                    return self._send_json(401, {"ok": False, "errors": [{"code": "UNAUTHENTICATED", "message": "connexion requise"}]})
                platform.mark_shares_seen(me["user"]["id"], body.get("ids"))
                return self._send_json(200, {"ok": True})
            if path == "/auth/invite":  # accepted: account created (or signed in), share attached, session opened
                tok, me = platform.accept_invite(str(body.get("token") or ""), body)
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))}, self._session_cookie(tok))
            if path == "/auth/signup":  # self-service: a new organisation on trial (when enabled)
                tok, me = platform.signup(body)
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))}, self._session_cookie(tok))
            if path == "/auth/join":  # joined an organisation from its invitation: account created (or signed in)
                tok, me = platform.accept_join(str(body.get("token") or ""), body)
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))}, self._session_cookie(tok))
            if path == "/auth/setup":
                platform.setup(body)
                tok, me = platform.login(body.get("email"), body.get("password"))
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))}, self._session_cookie(tok))
            if path == "/auth/login":
                tok, me = platform.login(body.get("email"), body.get("password"), body.get("org_id") or None)
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))}, self._session_cookie(tok))
            if path == "/auth/switch":
                me = platform.switch(token, str(body.get("org_id") or ""))
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(me))})
            if path == "/auth/guest":  # open a project shared with this account by another organisation
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(platform.enter_share(token, str(body.get("share_id") or ""))))})
            if path == "/auth/leave":  # back to one's own organisation
                return self._send_json(200, {"ok": True, "me": TN.public_me(self._with_rights(platform.leave_share(token)))})
            if path == "/auth/logout":
                platform.logout(token)
                return self._send_json(200, {"ok": True}, self._session_cookie(None))
            if path == "/auth/password":
                platform.change_password(token, body.get("old"), body.get("new"))
                return self._send_json(200, {"ok": True})
            return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})

        def _with_rights(self, me: dict) -> dict:
            """The rights of the session (shown by the interface; the server checks them on every request)."""
            if me.get("guest"):
                rank = TN.SHARE_RANK.get(me["guest"]["role"], 0)
                me["rights"] = {"design": "write" if rank >= 4 else "read", "manage": "write" if rank >= 3 else "read",
                                "annotations": "write" if rank >= 2 else "read"}
            else:
                me["rights"] = TN.rights_for(tenants.get(me["org"]["id"]).store, me)
            return me

        def _feedback(self, path: str, method: str, query: str, me: dict):
            """Collaborative space (feedback.py), in the platform database:
            GET /feedback?scope&kind&product&state&visibility&org&text&sort | GET /feedback/meta | GET /feedback/updates?since=
            POST /feedback {kind, title, description, product, severity, visibility}
            GET|POST /feedback/{req_id} | POST /feedback/{req_id}/vote {vote} | .../transition {to, comment} | .../comment {comment}"""
            from . import feedback as FB

            if path == "/feedback" and method == "GET":
                q = {k: v[0] for k, v in parse_qs(query).items()}
                return self._send_json(200, {"ok": True, **requests_.list(me, q)})
            if path == "/feedback" and method == "POST":
                return self._send_json(200, {"ok": True, "request": requests_.create(me, self._read_json_body())})
            if path == "/feedback/meta" and method == "GET":
                return self._send_json(200, {"ok": True, "kinds": list(FB.KINDS), "products": list(FB.PRODUCTS),
                                             "severities": [s for s in FB.SEVERITIES if s], "visibilities": list(FB.VISIBILITIES),
                                             "lifecycle": FB.lifecycle(), "admin": requests_.is_admin(me), "origin": requests_.origin(me)})
            if path == "/feedback/updates" and method == "GET":
                since = parse_qs(query).get("since", ["0"])[0]
                try:
                    since = float(since)
                except ValueError:
                    since = 0.0
                return self._send_json(200, {"ok": True, "updates": requests_.updates_for(me, since)})
            m = re.match(r"^/feedback/(req_[0-9a-f]{12})(?:/(vote|transition|comment))?$", path)
            if not m:
                return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
            rid, action = m.group(1), m.group(2)
            if method == "GET" and not action:
                return self._send_json(200, {"ok": True, "request": requests_.get(rid, me)})
            if method != "POST":
                return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})
            body = self._read_json_body()
            if action == "vote":
                out = requests_.vote(rid, me, bool(body.get("vote", True)))
            elif action == "transition":
                out = requests_.transition(rid, me, body)
            elif action == "comment":
                out = requests_.comment(rid, me, body)
            else:
                out = requests_.update(rid, me, body)
            return self._send_json(200, {"ok": True, "request": out})

        def _platform_api(self, path: str, method: str, me: dict):
            """Platform administrators: /platform/orgs[/{id}], /platform/users[/{id}], /platform/audit, /platform/settings."""
            actor = me["user"]["email"]
            if path == "/platform/settings":
                if method == "GET":
                    return self._send_json(200, {"ok": True, "settings": platform.settings()})
                if method == "POST":
                    return self._send_json(200, {"ok": True, "settings": platform.update_settings(self._read_json_body(), actor)})
            m = re.match(r"^/platform/(orgs|users|audit)(?:/([a-z]+_[0-9a-f]{12}))?$", path)
            if not m:
                return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
            what, oid = m.group(1), m.group(2)
            if what == "audit" and method == "GET" and not oid:
                return self._send_json(200, {"ok": True, "entries": platform.list_audit()})
            if what == "orgs":
                if method == "GET":
                    return self._send_json(200, {"ok": True, "org": platform.get_org(oid)} if oid else {"ok": True, "orgs": platform.list_orgs()})
                if method == "POST":
                    body = self._read_json_body()
                    org = platform.update_org(oid, body, actor) if oid else platform.create_org(body, actor)
                    return self._send_json(200, {"ok": True, "org": org})
            if what == "users":
                if method == "GET":
                    return self._send_json(200, {"ok": True, "user": platform.get_user(oid)} if oid else {"ok": True, "users": platform.list_users()})
                if method == "POST":
                    body = self._read_json_body()
                    user = platform.update_user(oid, body, actor) if oid else platform.create_user(body, actor)
                    return self._send_json(200, {"ok": True, "user": user})
            return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})

        def _guarded(self, method):
            """Every route: a bad request answers 4xx JSON, an unexpected
            error 500 JSON -- never a dropped connection."""
            self._json_cache = None  # one request at a time on a kept-alive connection
            self._resp_filter, self._last_status, self._raw_cache = None, 0, None
            import time as _time

            t0 = _time.perf_counter()
            try:
                if tenants is not None and not self._gate():
                    return
                method()
                if tenants is not None and self.command == "DELETE" and self._last_status == 200:
                    self._sweep_shares()
            except _HttpError as exc:
                self._send_json(exc.status, {"ok": False, "errors": [{"code": exc.code, "message": exc.message}]})
            except (BrokenPipeError, ConnectionResetError):
                raise
            except Exception as exc:
                import traceback

                traceback.print_exc()
                try:
                    self._send_json(500, {"ok": False, "errors": [{"code": "INTERNAL", "message": exc.__class__.__name__}]})
                except OSError:
                    pass
            finally:
                if tenants is not None:
                    TN.unbind()
                took = _time.perf_counter() - t0
                if took > 1.0:  # a slow answer is written in the server console (to find what is slow)
                    import sys

                    print(f"[lent] {took:.1f} s  {self.command} {self.path[:160]}", file=sys.stderr, flush=True)

        def do_POST(self):
            self._guarded(self._do_post)

        def do_GET(self):
            self._guarded(self._do_get)

        def do_DELETE(self):
            self._guarded(self._do_delete)

        def _do_post(self):
            parsed = urlparse(self.path)
            if parsed.path == "/projects":
                body = self._read_json_body()
                from qet_parser.model import QetParseError

                title = body.get("title")
                if title is not None and not isinstance(title, str):
                    raise _HttpError(400, "VALIDATION_ERROR", "title must be a string")
                for key in ("qet_xml", "qet_path"):
                    if key in body and not isinstance(body[key], str):
                        raise _HttpError(400, "VALIDATION_ERROR", f"{key} must be a string")
                try:
                    if isinstance(body.get("new"), dict):
                        from qet_parser.native import new_project

                        spec = body["new"]
                        project = new_project(str(spec.get("title", "")), author=str(spec.get("author") or ""),
                                              properties={"client": spec["client"]} if spec.get("client") else None)
                    elif "qet_xml" in body:
                        from qet_parser.parser import parse_string as _parse

                        project = _parse(body["qet_xml"])
                    elif "qet_path" in body:
                        from qet_parser.parser import parse_file as _parse

                        project = _parse(body["qet_path"])
                    else:
                        project = None
                except (QetParseError, OSError) as exc:
                    return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
                if project is None:
                    return self._send_json(
                        400,
                        {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "need new, qet_xml or qet_path"}]},
                    )
                project_id = store.create_project(title or project.title or "", project)
                return self._send_json(
                    200, {"project_id": project_id, "head_revision_id": store.get_head_revision_id(project_id)}
                )

            if _ANNOT_RE.match(parsed.path) or _OBJECTS_RE.match(parsed.path):
                return self._annotations(parsed.path, "POST", parsed.query)
            if _ADMIN_RE.match(parsed.path):
                return self._admin(parsed.path, "POST", parsed.query)
            if parsed.path.startswith("/assistant/"):
                return self._assistant_post(parsed.path)
            if parsed.path == "/insight/models" or _INSIGHT_RE.match(parsed.path) or parsed.path.startswith("/insight/sync/"):
                return self._insight(parsed.path, "POST", parsed.query)
            if _MODEL_RE.match(parsed.path):
                return self._model(parsed.path, "POST", parsed.query)
            if _WAREHOUSE_RE.match(parsed.path):
                return self._warehouse(parsed.path, "POST")
            if _MANUFACTURING_RE.match(parsed.path):
                return self._manufacturing(parsed.path, "POST", parsed.query)
            if _TRACE_RE.match(parsed.path):
                return self._trace(parsed.path, "POST", parsed.query)
            if _LIFECYCLE_RE.match(parsed.path):
                return self._lifecycle(parsed.path, "POST", parsed.query)
            if _MANAGE_RE.match(parsed.path) or _MANAGE_TPL_RE.match(parsed.path) or re.match(r"^/manage/projects/[^/]+/actions$", parsed.path):
                return self._manage(parsed.path, "POST", parsed.query)
            if _PARTS_RE.match(parsed.path):
                return self._parts(parsed.path, "POST", parsed.query)

            if parsed.path == "/library/functions" or _LIBRARY_FN_RE.match(parsed.path):
                return self._library_write(parsed.path, "POST")
            if _LIBRARY_OPS_RE.match(parsed.path):
                return self._library_ops(parsed.path, "POST", parsed.query)
            m = _LIBRARY_PREVIEW_RE.match(parsed.path)
            if m:
                from . import function_library as L
                from .errors import ApiError

                body = self._read_json_body()
                try:
                    return self._send_json(200, {"ok": True, **L.preview(store, m.group(1), body.get("params"))})
                except ApiError as exc:
                    return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            m = re.match(r"^/library/packs/([\w-]+)/import$", parsed.path)
            if m:
                from . import function_library as L
                from .errors import ApiError

                try:
                    return self._send_json(200, {"ok": True, **L.import_pack(store, m.group(1))})
                except ApiError as exc:
                    return self._send_json(404, {"ok": False, "errors": [exc.to_dict()]})

            m = _PROJECT_ACTION_RE.match(parsed.path)
            if m:
                from .errors import ApiError

                body = self._read_json_body()
                try:
                    if m.group(2) == "rename":
                        store.rename_project(m.group(1), str(body.get("title", "")))
                    else:
                        store.restore_project(m.group(1))
                except ApiError as exc:
                    return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
                return self._send_json(200, {"ok": True})

            m = _PROJECT_TOOL_RE.match(parsed.path)
            if m:
                project_id, tool_name = m.group(1), m.group(2)
                body = self._read_json_body()
                params = body.get("params")
                if params is None:
                    params = {}
                if not isinstance(params, dict):
                    raise _HttpError(400, "VALIDATION_ERROR", "params must be an object")
                if tool_name == "run_drc":
                    result = pipeline.run_drc_tool(project_id, params.get("scope"))
                elif tool_name in ("commit_change", "rollback_change", "reject_change"):
                    key = "revision_id" if tool_name == "rollback_change" else "command_id"
                    if not isinstance(params.get(key), str):
                        return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": f"missing required param: {key}"}]})
                    fn = {"commit_change": pipeline.commit_change, "rollback_change": pipeline.rollback_change,
                          "reject_change": pipeline.reject_change}[tool_name]
                    result = fn(project_id, params[key])
                elif tool_name in ("undo", "redo"):
                    result = getattr(pipeline, tool_name)(project_id)
                elif tool_name == "get_nav_state":
                    from .errors import ApiError

                    try:
                        store.get_head_revision_id(project_id)
                        result = {"ok": True, "data": store.nav_counts(project_id), "warnings": [], "errors": []}
                    except ApiError as exc:
                        result = {"ok": False, "data": None, "warnings": [], "errors": [exc.to_dict()]}
                elif tool_name == "get_change_history":
                    result = pipeline.get_change_history(project_id, entity_id=params.get("entity_id"))
                else:
                    if tool_name == "generate_from_functions" and not params.get("groups"):
                        from . import twin_generation as TG
                        from .errors import ApiError

                        try:  # {location | codes} -> the groups to draw, read from the twin (fl_nodes)
                            params = TG.resolve(store, project_id, params)
                        except ApiError as exc:
                            return self._send_json(400, {"ok": False, "errors": [exc.to_dict()]})
                    result = pipeline.execute(
                        project_id,
                        tool_name,
                        params,
                        actor=body.get("actor"),
                        intent_text=body.get("intent_text", ""),
                        based_on_revision=body.get("based_on_revision"),
                        dry_run=body.get("dry_run", False),
                        override_justification=body.get("override_justification"),
                    )
                return self._send_json(_status_of(result, tool_name), result)

            return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})

        def _assistant_post(self, path):
            from qet_parser.model import QetParseError

            from .errors import ApiError

            if path.startswith("/assistant/settings"):
                return self._assistant_settings_post(path)
            if path == "/assistant/transcribe":
                return self._assistant_transcribe()
            m = _SESSION_ATT_RE.match(path)
            if m:
                return self._assistant_attach(m.group(1))
            body = self._read_json_body()
            try:
                a = get_assistant()
                if path == "/assistant/sessions":
                    return self._send_json(200, {"ok": True, "session": a.open_session(body.get("project_id"), body.get("user"))})
                m = _SESSION_MSG_RE.match(path)
                if m:
                    return self._send_json(200, {"ok": True, **a.send(m.group(1), body.get("text"), body.get("attachments"),
                                                                        ui_lang=body.get("lang"), origin=body.get("origin"),
                                                                        module=body.get("module"))})
                m = _SESSION_ATT_PF_RE.match(path)
                if m:  # a project document (EtapX Manage) joined to the next message
                    from . import manage as G

                    doc = G.get_document(store, str(body.get("file_id") or ""), with_data=True)
                    return self._send_json(200, {"ok": True, "attachment": a.add_attachment(m.group(1), doc["name"], doc["mime"], doc["data"])})
                m = _SESSION_DECIDE_RE.match(path)
                if m:
                    out = a.decide(m.group(1), m.group(2), m.group(3) == "apply")
                    return self._send_json(200 if out["result"].get("ok") else 400, {"ok": out["result"].get("ok"), **out})
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            except QetParseError as exc:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
            return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})

        def _same_origin_json(self) -> bool:
            """The settings routes change a credential: only this page may call
            them. A JSON content type forces a CORS preflight (which this server
            never grants) and a foreign Origin is refused outright."""
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            origin = self.headers.get("Origin")
            host = self.headers.get("Host") or ""
            if ctype != "application/json":
                return False
            if origin and urlparse(origin).netloc != host:
                return False
            return True

        def _assistant_attach(self, session_id):
            """A file joined to the next message. The custom X-File-Name header
            forces a CORS preflight (never granted), and a foreign Origin is refused."""
            from urllib.parse import unquote

            from .assistant import attachments as A
            from .errors import ApiError

            origin = self.headers.get("Origin")
            fname = self.headers.get("X-File-Name")
            if not fname or (origin and urlparse(origin).netloc != (self.headers.get("Host") or "")):
                return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin upload with X-File-Name only"}]})
            length = int(self.headers.get("Content-Length", 0) or 0)
            if length <= 0 or length > A.MAX_UPLOAD_BYTES:
                # read (and drop) the body first: answering before it is sent resets the connection
                # and the browser only says « Failed to fetch »
                left = length
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    left -= len(chunk)
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR",
                                                                        "message": f"fichier vide ou > {A.MAX_UPLOAD_BYTES // (1024 * 1024)} Mo"}]})
            data = self.rfile.read(length)
            try:
                att = get_assistant().add_attachment(session_id, unquote(fname), self.headers.get("Content-Type") or "", data)
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            return self._send_json(200, {"ok": True, "attachment": att})

        def _insight(self, path: str, method: str, query: str = ""):
            """EtapX 3DInsight models (see insight3d.py and the route list above)."""
            from urllib.parse import unquote

            from . import insight3d as I
            from .errors import ApiError

            def err(exc):
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})

            try:
                qs = parse_qs(query)
                if path == "/insight/models":
                    if method == "GET":
                        # the raw 3D files of EtapX Manage not handled yet (put there before, or by another server)
                        from . import manage as G_
                        G_.sync_raw_3d(store)
                        return self._send_json(200, {"ok": True, "models": store.list_insight_models(qs.get("project_id", [None])[0])})
                    origin = self.headers.get("Origin")
                    fname = self.headers.get("X-File-Name")
                    if not fname or (origin and urlparse(origin).netloc != (self.headers.get("Host") or "")):
                        return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin upload with X-File-Name only"}]})
                    length = int(self.headers.get("Content-Length", 0) or 0)
                    if length <= 0 or length > I.MAX_BYTES:
                        return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR",
                                                                                "message": f"fichier vide ou > {I.MAX_BYTES // (1024 * 1024)} Mo"}]})
                    data = self.rfile.read(length)
                    summary = I.analyse_glb(data)
                    name = unquote(fname).strip()[:200] or "modele.glb"
                    ipid = qs.get("project_id", [None])[0] or None
                    if ipid:  # for a project: a raw 3D file of EtapX Manage, the model reads it (kept once)
                        from . import manage as G_
                        doc = G_.add_document(store, ipid, name, "model/gltf-binary", data, "raw_3d", any_type=True)
                        return self._send_json(200, {"ok": True, "model": store.get_insight_model(doc["model_id"])})
                    return self._send_json(200, {"ok": True, "model": store.add_insight_model(name, data, summary, None)})
                # synchronisation of the raw data of a project: a model enriched with another raw file (.s3d)
                if path.startswith("/insight/sync"):
                    from . import raw_sync as RS
                    if path == "/insight/sync" and method == "GET":
                        pid_q = qs.get("project_id", [""])[0]
                        if not pid_q:
                            return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "project_id required"}]})
                        return self._send_json(200, {"ok": True, **RS.candidates(store, pid_q)})
                    sub_s = path[len("/insight/sync/"):] if path.startswith("/insight/sync/") else ""
                    if method == "POST" and sub_s in ("preview", "apply", "remove"):
                        body = self._read_json_body()
                        mid_s, src_s = str(body.get("model_id") or ""), str(body.get("source_id") or "")
                        if not mid_s or not src_s:
                            return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "model_id and source_id required"}]})
                        if sub_s != "preview":  # a released model: not synchronised again nor its sync removed
                            from . import warehouse as W

                            W.ensure_model_unlocked(store, mid_s)
                        if sub_s == "remove":
                            RS.remove(store, mid_s, src_s)
                            return self._send_json(200, {"ok": True})
                        fn = RS.preview if sub_s == "preview" else RS.apply
                        return self._send_json(200, {"ok": True, **fn(store, mid_s, src_s, body.get("what"))})
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
                m = _INSIGHT_RE.match(path)
                if not m:
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
                if m.group(2) == "/reset":  # the model as if no rule had been applied (user request 2026-12-05)
                    if method != "POST":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "POST only"}]})
                    from . import warehouse as W

                    body = self._read_json_body()
                    return self._send_json(200, {"ok": True, **W.reset_model(store, m.group(1), bool(body.get("sync")))})
                if m.group(2) == "/enrichment":  # the data given to its objects by the synchronised raw files
                    from . import raw_sync as RS
                    store.get_insight_model(m.group(1))  # 404 first
                    return self._send_json(200, {"ok": True, "nodes": RS.enrichment(store, m.group(1))})
                mid, glb = m.group(1), m.group(2) == "/glb"
                if m.group(2) == "/classes":  # classes of the objects by the environment's rules (TREE filter)
                    if method != "GET":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "GET only"}]})
                    from . import scene_identify as SI
                    return self._send_json(200, {"ok": True, **SI.model_classes(store, mid, live=qs.get("live", [""])[0] in ("1", "true"))})
                if method == "GET" and glb:
                    mdl = store.get_insight_model(mid, with_data=True)
                    return self._send_bytes(mdl["data"], "model/gltf-binary", mdl["name"], inline=True)
                if glb:
                    return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "GET only"}]})
                if method == "GET":
                    return self._send_json(200, {"ok": True, "model": store.get_insight_model(mid)})
                if method == "DELETE":
                    if store.get_insight_model(mid).get("managed"):
                        return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR",
                            "message": "maquette gérée dans EtapX Manage (Données brutes 3D du projet) : elle s'y supprime"}]})
                    from . import warehouse as W

                    W.ensure_model_unlocked(store, mid)
                    store.delete_insight_model(mid)
                    return self._send_json(200, {"ok": True})
                body = self._read_json_body()
                if not any(k in body for k in ("name", "project_id", "views", "links")):
                    return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "name, project_id, views or links required"}]})
                mdl = store.update_insight_model(
                    mid, name=str(body["name"]) if "name" in body else None,
                    project_id=(body["project_id"] or None) if "project_id" in body else ...,
                    views=I.clean_views(body["views"]) if "views" in body else None,
                    links=I.clean_links(body["links"]) if "links" in body else None)
                return self._send_json(200, {"ok": True, "model": mdl})
            except ApiError as exc:
                return err(exc)

        def _model(self, path: str, method: str, query: str = ""):
            """The model (model.py): one per hierarchy of projects, read and changed from any of its projects."""
            from . import model as MD
            from . import warehouse as W
            from .errors import ApiError

            qs = {k: v[0] for k, v in parse_qs(query).items()}
            pid, what, oid = _MODEL_RE.match(path).groups()
            ok = lambda data: self._send_json(200, {"ok": True, **data})
            try:
                if method == "GET" and not what:
                    kinds = [k for k in (qs.get("kinds") or "").split(",") if k]
                    try:  # the schematics of the hierarchy in the model (written again only when they changed)
                        with store._lock:
                            _, hier = MD.hierarchy(store.conn, pid)
                        for p in hier:
                            W.ensure_schematic(store, p)
                    except ApiError:
                        pass
                    out = MD.view(store, pid, kinds or None, qs.get("deleted") in ("1", "true"))
                    try:  # the names of the sub-categories of the organisation (x_...), for the "Objects" tab of EtapX Model
                        from . import scene_identify as SI

                        out["kind_names"] = {k["id"]: k for ks in (SI.project_tag_rules(store, pid).get("kinds") or {}).values() for k in ks}
                    except Exception:  # noqa: BLE001 -- no environment / rules: the ids
                        out["kind_names"] = {}
                    return ok({"model": out})
                if method == "GET" and what == "objects" and not oid and (qs.get("link") or qs.get("links")):
                    # a 3D object of EtapX 3DInsight -- links=a,b,c: the first one in the model (the node clicked, then its
                    # parents: a click on a piece of an object shows the object, user report 2026-12-11)
                    got, link = MD.object_by_links(store, pid, (qs.get("links") or qs.get("link") or "").split(","))
                    return ok({"object": got, "link": link})
                if method == "GET" and what == "objects" and oid:
                    return ok({"object": MD.get_object(store, pid, oid)})
                if method == "GET" and what == "changes" and not oid:
                    return ok(MD.changes(store, pid, qs.get("own") in ("1", "true"), int(qs.get("since") or 0), int(qs.get("limit") or 200)))
                if method == "POST" and what == "changes" and not oid:
                    return ok(MD.apply_changes(store, pid, self._read_json_body()))
                if method == "POST" and what == "update" and not oid:  # "Mise à jour du modèle" (lot 2)
                    b = self._read_json_body()
                    W.refresh_hierarchy(store, pid)  # what the interpretation says of the validated objects, the schematics
                    return ok(MD.update(store, pid, str(b.get("mockup_id") or ""), "update",
                                        b.get("author") if isinstance(b.get("author"), dict) else None))
                if method == "GET" and what == "impacts" and not oid:
                    return ok(MD.impacts(store, pid, qs.get("status") or "open"))
                if method == "POST" and what == "impacts" and oid:
                    return ok(MD.decide(store, pid, oid, self._read_json_body()))
                return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})
            except ApiError as exc:
                status = {"NOT_FOUND": 404, "CONCURRENT_MODIFICATION": 409, "STRUCTURAL_CONFLICT": 409}.get(exc.code, 400)
                return self._send_json(status, {"ok": False, "errors": [exc.to_dict()]})
            except ValueError as exc:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})

        def _admin(self, path: str, method: str, query: str = ""):
            """EtapX Admin (admin.py): environments, users, roles, project placement, audit."""
            from . import admin as AD
            from .errors import ApiError

            qs = {k: v[0] for k, v in parse_qs(query).items()}
            m = _ADMIN_RE.match(path)
            what, oid = m.group(1), m.group(2)
            bad = lambda: self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})
            ok = lambda data: self._send_json(200, {"ok": True, **data})
            try:
                if what == "roles":
                    if not oid:
                        if method == "GET":
                            return ok(AD.roles(store))
                        if method == "POST":
                            return ok({"role": AD.create_role(store, self._read_json_body())})
                        return bad()
                    if method == "GET":
                        return ok({"role": AD.get_role(store, oid)})
                    if method == "POST":
                        return ok({"role": AD.update_role(store, oid, self._read_json_body())})
                    if method == "DELETE":
                        return ok(AD.delete_role(store, oid, self._read_json_body()))
                    return bad()
                if what == "tag-rules" and oid == "propose":  # rules proposed from a project's synchronised model (nothing saved)
                    if method != "GET" or not qs.get("project_id"):
                        return bad()
                    from . import raw_sync as RS
                    return ok(RS.propose_rules(store, qs["project_id"], qs.get("lang") or "fr"))
                if what == "tag-rules":  # {tag_rules, names | project_id}: how the tags are read (nothing saved)
                    if method != "POST" or oid not in (None, "test"):
                        return bad()
                    return ok(AD.tag_rules_test(store, self._read_json_body()))
                if what in ("overview", "audit", "referentials", "whoami"):
                    if method != "GET" or oid:
                        return bad()
                    if what == "overview":
                        return ok(AD.overview(store))
                    if what == "audit":
                        return ok(AD.audit(store, qs))
                    if what == "whoami":
                        return ok(AD.whoami(store, qs.get("email", "")))
                    return ok(AD.referentials(store))
                if what == "projects":
                    if not oid:
                        return ok(AD.list_projects(store)) if method == "GET" else bad()
                    if method == "GET":  # the project sheet of EtapX Manage
                        return ok(AD.project_placement(store, oid))
                    if method == "POST":  # {env_id ("" = out of any environment), descendants?}
                        return ok(AD.place_project(store, oid, self._read_json_body()))
                    return bad()
                if what == "environments":
                    if not oid:
                        if method == "GET":
                            return ok(AD.list_environments(store))
                        if method == "POST":
                            return ok({"environment": AD.create_environment(store, self._read_json_body())})
                        return bad()
                    if method == "GET":
                        return ok({"environment": AD.get_environment(store, oid)})
                    if method == "POST":
                        return ok({"environment": AD.update_environment(store, oid, self._read_json_body())})
                    if method == "DELETE":
                        return ok(AD.delete_environment(store, oid, self._read_json_body()))
                    return bad()
                # users
                if not oid:
                    if method == "GET":
                        return ok(AD.list_users(store, qs))
                    if method == "POST":
                        return ok({"user": AD.create_user(store, self._read_json_body())})
                    return bad()
                if method == "GET":
                    return ok({"user": AD.get_user(store, oid)})
                if method == "POST":
                    return ok({"user": AD.update_user(store, oid, self._read_json_body())})
                if method == "DELETE":
                    return ok(AD.delete_user(store, oid, self._read_json_body()))
                return bad()
            except ApiError as exc:
                status = {"NOT_FOUND": 404, "CONCURRENT_MODIFICATION": 409, "STRUCTURAL_CONFLICT": 409}.get(exc.code, 400)
                return self._send_json(status, {"ok": False, "errors": [exc.to_dict()]})

        def _annotations(self, path: str, method: str, query: str = ""):
            """Annotations on any object + object resolution / links (annotations.py)."""
            from . import annotations as A
            from .errors import ApiError

            qs = {k: v[0] for k, v in parse_qs(query).items()}
            bad = lambda: self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})
            try:
                m = _OBJECTS_RE.match(path)
                if m:
                    if m.group(1):  # GET /objects/resolve?project_id=&ref=
                        if method != "GET":
                            return bad()
                        kind, oid = A.parse_ref(qs.get("ref"))
                        pid = qs.get("project_id") or None
                        with store._lock:
                            ctx = {}
                            res = A.resolve(store, pid, kind, oid, ctx)
                            res["equivalents"] = [A.resolve(store, pid, *r.split(":", 1), ctx)
                                                  for r in A.equivalents(store, pid, kind, oid, ctx)]
                        return self._send_json(200, {"ok": True, "object": res})
                    if m.group(2):
                        if method != "DELETE":
                            return bad()
                        return self._send_json(200, {"ok": True, **A.unlink(store, m.group(2))})
                    if method == "GET":
                        return self._send_json(200, {"ok": True, **A.links(store, qs.get("project_id"), qs.get("target"))})
                    if method == "POST":
                        return self._send_json(200, {"ok": True, **A.link(store, self._read_json_body())})
                    return bad()
                m = _ANNOT_RE.match(path)
                what, sub = m.group(1), m.group(2)
                if what is None:
                    if method == "GET":
                        return self._send_json(200, {"ok": True, **A.list_annotations(store, qs)})
                    if method == "POST":
                        return self._send_json(200, {"ok": True, "annotation": A.create(store, self._read_json_body())})
                    return bad()
                if what == "summary":
                    if method != "GET":
                        return bad()
                    if qs.get("scope") == "projects":  # counters per project (EtapX Manage, project lists)
                        return self._send_json(200, {"ok": True, "by_project": A.project_counts(store)})
                    return self._send_json(200, {"ok": True, **A.summary(store, qs.get("project_id") or None, qs.get("viewer", ""))})
                if what in ("report", "export.bcf", "import"):  # annotations_bcf.py
                    from . import annotations_bcf as B

                    pid = qs.get("project_id") or ""
                    if what == "import":
                        if method != "POST":
                            return bad()
                        length = int(self.headers.get("Content-Length", 0) or 0)
                        if length <= 0 or length > B.MAX_IMPORT:
                            return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "BCF file expected (max 50 MB)"}]})
                        data = self.rfile.read(length)
                        return self._send_json(200, {"ok": True, **B.import_bcf(store, pid, data, {"name": qs.get("user", "")})})
                    if method != "GET":
                        return bad()
                    if what == "export.bcf":
                        blob = B.export_bcf(store, pid, qs.get("status", ""))
                        name = f"{store.project_title(pid) or 'project'}-annotations.bcf"
                        self.send_response(200)
                        self.send_header("Content-Type", "application/octet-stream")
                        self.send_header("Content-Length", str(len(blob)))
                        self.send_header("Content-Disposition", content_disposition("attachment", name))
                        self.end_headers()
                        self.wfile.write(blob)
                        return None
                    text, ctype, fname = B.report(store, pid, qs.get("format", "html"), qs.get("status", ""), qs.get("type", ""), qs.get("lang", "fr"))
                    return self._send_text(200, text, ctype, filename=fname if qs.get("format") == "csv" else None)
                if what == "inbox":
                    if method != "GET":
                        return bad()
                    try:
                        since = float(qs.get("since") or 0)
                    except ValueError:
                        since = 0.0
                    return self._send_json(200, {"ok": True, **A.inbox(store, qs.get("viewer", ""), qs.get("name", ""), since)})
                if sub == "verify":  # the person checks the assistant's change: ok -> closed, not ok -> open
                    if method != "POST":
                        return bad()
                    return self._send_json(200, {"ok": True, "annotation": A.verify_ai_change(store, what, self._read_json_body())})
                if sub == "task":
                    if method != "POST":
                        return bad()
                    return self._send_json(200, {"ok": True, **A.to_task(store, what, self._read_json_body())})
                if sub == "replies":
                    if method != "POST":
                        return bad()
                    return self._send_json(200, {"ok": True, "annotation": A.reply(store, what, self._read_json_body())})
                if method == "GET":
                    return self._send_json(200, {"ok": True, "annotation": A.get(store, what, qs.get("viewer", ""))})
                if method == "POST":
                    return self._send_json(200, {"ok": True, "annotation": A.update(store, what, self._read_json_body())})
                if method == "DELETE":
                    body = self._read_json_body()
                    return self._send_json(200, {"ok": True, **A.delete(store, what, body.get("author"))})
                return bad()
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})

        def _warehouse(self, path: str, method: str, query: str = ""):
            """EtapX Model installations / locations (see warehouse.py and the route list above)."""
            from . import warehouse as W
            from .errors import ApiError

            m = _WAREHOUSE_RE.match(path)
            pid, action = m.group(1), m.group(2)
            try:
                if m.group(11):  # the conformity report of the mock-up with its standards (conformity_report.py)
                    from . import conformity_report as CR

                    if method != "POST":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "POST"}]})
                    body = self._read_json_body()  # author: the signed-in account (organisations mode)
                    fmt = str(body.get("format") or "pdf").lower()
                    if fmt not in CR.FORMATS:
                        raise ApiError("VALIDATION_ERROR", "format : " + " | ".join(CR.FORMATS))
                    me = TN.current_me() if tenants is not None else None
                    org = ((me or {}).get("org") or {}).get("name") or ""
                    rep = CR.build(store, pid, str(body.get("lang") or "fr"), body.get("author") if isinstance(body.get("author"), dict) else None, org)
                    return self._send_bytes(CR.render(rep, fmt), CR.FORMATS[fmt], CR.filename(rep, fmt), False)
                if m.group(10):  # the whole model reset, from the highest-level project (every 3D mock-up of the hierarchy)
                    if method != "POST":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "POST"}]})
                    body = self._read_json_body()
                    return self._send_json(200, {"ok": True, **W.reset_hierarchy(store, pid, bool((body or {}).get("sync")))})
                if m.group(9):  # "Mounted on" computed by EtapX 3DInsight at the loading of the model, stored (2026-11-16)
                    from . import scene_hierarchy as SH

                    if method == "GET":
                        rec = SH.stored3d(store, pid)
                        # manual: the "Mounted on" typed by hand (EtapX 3DInsight panel, analysis) -- they win over the rules
                        return self._send_json(200, {"ok": True, "model_id": rec.get("model_id"), "version": rec.get("version"),
                                                     "count": len(rec.get("mounted") or {}),
                                                     "manual": SH.manual(store, pid).get("mounted") or {}})
                    try:
                        body = self._read_json_body()
                        if isinstance(body, dict) and isinstance(body.get("manual"), dict) and "model_id" not in body:
                            # {manual: {"object:12": "U105"}} -- "" removes the value typed by hand (user 2026-11-16)
                            cur = SH.save_manual(store, pid, {"mounted": body["manual"]})
                            return self._send_json(200, {"ok": True, "manual": cur.get("mounted") or {}})
                        return self._send_json(200, {"ok": True, **SH.save_stored3d(store, pid, body)})
                    except ValueError as exc:
                        return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
                if m.group(7):  # the 3D objects of each function / location (tree of EtapX Model)
                    if method != "GET":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "GET"}]})
                    if m.group(8):  # the progress of that analysis (the progress bar of "Re-run the analysis")
                        return self._send_json(200, {"ok": True, "progress": W.members_progress(pid)})
                    # ?refresh=1: the analysis of the scene run again ("Re-run the analysis" of the tree)
                    fresh = (parse_qs(query or "").get("refresh") or [""])[0] in ("1", "true")
                    return self._send_json(200, {"ok": True, **W.scene_members(store, pid, refresh=fresh)})
                if m.group(5):  # schematics drawn from the twin's functions (twin_generation.py)
                    from . import twin_generation as TG

                    if method != "POST":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "POST"}]})
                    body = self._read_json_body()
                    if m.group(6) == "distribution":  # single-line of a switchboard, read from the twin
                        spec = TG.resolve_distribution(store, pid, body)
                        r = pipeline.execute(pid, "generate_distribution", spec,
                                             actor={"kind": "user", "session_id": None, "on_behalf_of_user": body.get("user"),
                                                    "module": "warehouse"},
                                             intent_text=body.get("intent") or "Générer le schéma de distribution depuis le jumeau numérique")
                        return self._send_json(200 if r.get("ok") else 400, r)
                    if m.group(6):
                        return self._send_json(200, {"ok": True, **TG.plan(store, pid, body.get("location"), body.get("codes"),
                                                                           body.get("overrides"))})
                    params = TG.resolve(store, pid, body)
                    r = pipeline.execute(pid, "generate_from_functions", params,
                                         actor={"kind": "user", "session_id": None, "on_behalf_of_user": body.get("user"),
                                                "module": "warehouse"},
                                         intent_text=body.get("intent") or "Générer les schémas depuis le jumeau numérique")
                    return self._send_json(200 if r.get("ok") else 400, r)
                if m.group(3):  # functions / locations identified from the 3D scene (scene_identify.py)
                    from . import scene_identify as SI

                    if method != "POST":
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "POST"}]})
                    body = self._read_json_body()
                    out = SI.apply(store, pid, body) if m.group(4) else SI.identify(store, pid, body.get("lang") or "fr",
                                                                                     body.get("norms") if isinstance(body.get("norms"), list) else None)
                    if not m.group(4) and ((out.get("scene") or {}).get("model") or {}).get("id"):
                        SI.mark_analysed(store, pid, out["scene"]["model"]["id"])  # the conformity report follows it
                    return self._send_json(200, {"ok": True, **out})
                if method == "GET" and not action:
                    W.warm_members(store, pid)  # the tree's analysis prepared in the background (2026-11-16)
                    own = "own" in parse_qs(query or "").get("scope", [])  # ?scope=own: without the sub-projects
                    return self._send_json(200, {"ok": True, **(W.list_locations(store, pid) if own
                                                                else W.list_locations_tree(store, pid))})
                if method != "POST" or not action:
                    return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "GET list, POST create|update|delete"}]})
                body = self._read_json_body()
                if action == "create":
                    out = {"node": W.create(store, pid, body)}
                elif action == "update":
                    out = W.update(store, pipeline, pid, body)
                elif action == "delete_many":  # a selection of functions and locations
                    out = W.delete_many(store, pipeline, pid, body)
                else:
                    out = W.delete(store, pipeline, pid, body)
                return self._send_json(200, {"ok": True, **out})
            except ApiError as exc:
                status = 404 if exc.code == "NOT_FOUND" else 409 if exc.code == "STRUCTURAL_CONFLICT" else 400
                return self._send_json(status, {"ok": False, "errors": [exc.to_dict()]})

        def _manufacturing(self, path: str, method: str, query: str = ""):
            """EtapX Manufacturing (see manufacturing.py and the route list above)."""
            from . import manufacturing as F
            from .errors import ApiError

            m = _MANUFACTURING_RE.match(path)
            pid, view, oid = m.group(1), m.group(2), m.group(3)
            qs = parse_qs(query, keep_blank_values=True)
            loc = qs["location"][0] if "location" in qs else None
            nope = lambda allowed: self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": allowed}]})
            try:
                if oid:
                    if method == "GET":
                        return self._send_json(200, {"ok": True, **F.order_scope(store, oid)})
                    if method == "POST":
                        body = self._read_json_body()
                        return self._send_json(200, {"ok": True, "order": F.update_order(store, oid, body, body.get("user") or "")})
                    if method == "DELETE":
                        F.delete_order(store, oid)
                        return self._send_json(200, {"ok": True})
                    return nope("GET, POST, DELETE")
                if view == "orders" and method == "POST":
                    body = self._read_json_body()
                    return self._send_json(200, {"ok": True, "order": F.create_order(store, pid, body, body.get("user") or "")})
                if view == "settings" and method == "POST":
                    return self._send_json(200, {"ok": True, "settings": F.set_settings(store, pid, self._read_json_body())})
                if method != "GET":
                    return nope("GET")
                if view == "export":
                    text, name = F.export_csv(store, pid, qs.get("view", ["bom"])[0], loc)
                    return self._send_text(200, text, "text/csv; charset=utf-8", name)
                if view == "overview":
                    out = F.overview(store, pid)
                elif view == "bom":
                    out = F.bom(store, pid, loc)
                elif view == "wiring":
                    out = F.wiring(store, pid, loc)
                elif view == "labels":
                    kinds = [k for k in qs.get("kinds", [""])[0].split(",") if k] or None
                    out = F.labels(store, pid, loc, kinds)
                elif view == "orders":
                    out = F.list_orders(store, pid, loc)
                elif view == "operations":
                    from . import manufacturing_ops as MO

                    out = MO.for_project(store, pid)
                else:
                    out = {"settings": F.get_settings(store, pid)}
                return self._send_json(200, {"ok": True, **out})
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})

        def _trace(self, path: str, method: str, query: str = ""):
            """EtapX Trace v1 (see trace/service.py and the route list above). The two POST routes accept only
            a same-origin JSON request (publishing is a decision of the person using this page)."""
            from .errors import ApiError
            from .trace import service as T

            m = _TRACE_RE.match(path)
            projects, pid, sub, rid, rsub, n, verify = m.groups()
            qs = parse_qs(query)
            nope = lambda allowed: self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": allowed}]})
            try:
                if method == "POST":
                    if not ((verify or (pid and sub == "releases")) and self._same_origin_json()):
                        if verify or (pid and sub == "releases"):
                            return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin JSON request required"}]})
                        return nope("GET")
                    body = self._read_json_body()
                    if verify:
                        return self._send_json(200, {"ok": True, **T.verify(store, body)})
                    out = T.publish_release(store, pid, body)
                    return self._send_json(200, {"ok": True, **out})
                if method != "GET" or verify:
                    return nope("POST" if verify else "GET")
                if rid and rsub == "proof":
                    data = json.dumps(T.proof(store, rid), ensure_ascii=False, indent=2)
                    return self._send_text(200, data, "application/json; charset=utf-8", f"preuve-{rid}.json")
                if rid and rsub == "documents":
                    if n is None:
                        return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "document number missing"}]})
                    data, mime, name = T.release_document(store, rid, int(n))
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Content-Disposition", content_disposition("attachment", name))
                    self.end_headers()
                    self.wfile.write(data)
                    return None
                if rid:
                    return self._send_json(200, {"ok": True, **T.release_detail(store, rid)})
                if pid and sub == "releases":
                    return self._send_json(200, {"ok": True, **T.list_releases(store, pid)})
                if pid and sub == "integrity":
                    deep = qs.get("deep", ["0"])[0] in ("1", "true")
                    return self._send_json(200, {"ok": True, "report": T.integrity_report(store, pid, deep)})
                if pid:
                    return self._send_json(200, {"ok": True, **T.project_overview(store, pid)})
                return self._send_json(200, {"ok": True, **T.list_projects(store)})
            except ApiError as exc:
                status = 404 if exc.code == "NOT_FOUND" else 409 if exc.code == "STRUCTURAL_CONFLICT" else \
                    500 if exc.code == "INTERNAL" else 400
                return self._send_json(status, {"ok": False, "errors": [exc.to_dict()]})

        def _parts(self, path: str, method: str, query: str = ""):
            """EtapX Catalog equipment catalog (see equipment.py and the route list above)."""
            from urllib.parse import unquote

            from . import equipment as Q
            from .errors import ApiError

            m = _PARTS_RE.match(path)
            if not m:
                return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
            sub = m.group(1)
            qs = parse_qs(query)
            one = lambda k, d="": qs.get(k, [d])[0]
            try:
                if sub is None and method == "GET":
                    return self._send_json(200, {"ok": True, **Q.search(store, one("q"), one("class"), one("manufacturer"),
                                                                        int(one("limit", "100") or 100), int(one("offset", "0") or 0))})
                if sub == "classes" and method == "GET":
                    return self._send_json(200, {"ok": True, "classes": Q.CLASSES})
                if sub and sub.startswith("part_"):
                    if method == "GET":
                        part = Q.get(store, sub)
                        return self._send_json(200, {"ok": True, "part": part, "labels": Q.labels(store, list(part.get("chars") or {}) + [part.get("etim_class", "")]),
                                                     "fields": Q.part_fields(part)})
                    if method == "DELETE":
                        Q.delete(store, sub)
                        return self._send_json(200, {"ok": True})
                    if method == "POST":
                        return self._send_json(200, {"ok": True, "part": Q.update(store, sub, self._read_json_body())})
                if sub is None and method == "POST":
                    return self._send_json(200, {"ok": True, "part": Q.create(store, self._read_json_body())})
                if sub == "qet-collection" and method in ("GET", "POST"):  # QElectroTech manufacturer articles
                    import os

                    root = Q.default_qet_elements_dir()
                    if method == "GET":
                        return self._send_json(200, {"ok": True, "path": root, "exists": os.path.isdir(root)})
                    res = Q.qet_collection_items(root)
                    dry = one("dry_run", "1") not in ("0", "false")
                    stats = Q.import_items(store, res["items"], "collection", dry_run=dry)
                    return self._send_json(200, {"ok": True, "dry_run": dry, "format": "qet", "path": root, "scanned": res["scanned"],
                                                 "articles": res["articles"], "sample": res["items"][:300], **stats})
                if sub == "harvest" and method == "POST":  # references already used in the projects
                    items = Q.harvest(store)
                    dry = one("dry_run", "1") not in ("0", "false")
                    stats = Q.import_items(store, items, "projets", dry_run=dry)
                    return self._send_json(200, {"ok": True, "dry_run": dry, "format": "projects", "sample": items[:200], **stats})
                if sub in ("import", "labels") and method == "POST":
                    origin = self.headers.get("Origin")
                    fname = self.headers.get("X-File-Name")
                    if not fname or (origin and urlparse(origin).netloc != (self.headers.get("Host") or "")):
                        return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin upload with X-File-Name only"}]})
                    length = int(self.headers.get("Content-Length", 0) or 0)
                    if length <= 0 or length > Q.MAX_IMPORT_BYTES:
                        return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "fichier vide ou trop gros"}]})
                    data = self.rfile.read(length)
                    name = unquote(fname)
                    if sub == "labels":
                        return self._send_json(200, {"ok": True, "count": Q.import_labels(store, data)})
                    mapping = None
                    if self.headers.get("X-Mapping"):
                        try:
                            mapping = json.loads(unquote(self.headers["X-Mapping"]))
                        except ValueError:
                            return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "X-Mapping: JSON attendu"}]})
                        if not isinstance(mapping, dict):
                            return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "X-Mapping: objet attendu"}]})
                    res = Q.read_file(name, data, one("format", "auto"), mapping, one("sheet"))
                    dry = one("dry_run", "1") not in ("0", "false")
                    stats = Q.import_items(store, res["items"], f"import:{name[:120]}", dry_run=dry)
                    return self._send_json(200, {"ok": True, "dry_run": dry, "format": res["format"], "headers": res["headers"],
                                                 "mapping": res["mapping"], "sheets": res["sheets"], "sheet": res["sheet"],
                                                 "sample": res["items"][:10], **stats})
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            except (ValueError, KeyError, SyntaxError, zipfile_error()) as exc:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": f"fichier illisible : {exc}"}]})
            return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})

        def _lifecycle(self, path: str, method: str, query: str = ""):
            """Object lifecycles (see lifecycle.py and the route list above)."""
            from urllib.parse import unquote

            from . import lifecycle as LC
            from .errors import ApiError

            m = _LIFECYCLE_RE.match(path)
            lid, dup, sub, ref, tr_ = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
            ref = unquote(ref) if ref else None
            try:
                body = self._read_json_body() if method == "POST" else {}
                if not lid and not sub and not ref:
                    if method == "GET":
                        return self._send_json(200, {"ok": True, **LC.overview(store)})
                    if method == "POST":
                        return self._send_json(200, {"ok": True, "lifecycle": LC.create_lifecycle(store, body)})
                if lid and dup and method == "POST":
                    return self._send_json(200, {"ok": True, "lifecycle": LC.duplicate_lifecycle(store, lid, body.get("name"))})
                if lid and not dup:
                    if method == "GET":
                        return self._send_json(200, {"ok": True, "lifecycle": LC.get_lifecycle(store, lid)})
                    if method == "POST":
                        return self._send_json(200, {"ok": True, "lifecycle": LC.update_lifecycle(store, lid, body)})
                    if method == "DELETE":
                        LC.delete_lifecycle(store, lid)
                        return self._send_json(200, {"ok": True})
                if sub == "assign" and method == "POST":
                    return self._send_json(200, {"ok": True, "assignments": LC.assign(store, body.get("object_type"), body.get("lifecycle_id") or None)})
                if sub == "states" and method == "POST":
                    return self._send_json(200, {"ok": True, "states": LC.states_for(store, list(body.get("refs") or []))})
                if ref and not tr_ and method == "GET":
                    return self._send_json(200, {"ok": True, "object": LC.transitions_of(store, ref)})
                if ref and tr_ and method == "POST":
                    return self._send_json(200, {"ok": True, "object": LC.apply_transition(
                        store, ref, transition=body.get("transition"), to=body.get("to"), comment=body.get("comment") or "",
                        actor=body.get("actor") if isinstance(body.get("actor"), dict) else None)})
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            except ValueError as exc:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
            return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})

        def _manage(self, path: str, method: str, query: str = ""):
            """EtapX Manage (see manage.py and the route list above)."""
            from . import manage as G
            from .errors import ApiError

            nf = {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]}
            ms = _S2Z_RE.match(path)
            if ms:  # SEE Schematic Studio: a .s2z document read for the viewer, or one of its images
                from urllib.parse import unquote

                if method != "GET":
                    return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})
                try:
                    if ms.group(2):
                        data, mime = G.s2z_entry(store, ms.group(1), unquote(ms.group(2)))
                        return self._send_bytes(data, mime, unquote(ms.group(2)), True)
                    return self._send_json(200, {"ok": True, "s2z": G.s2z_view(store, ms.group(1))})
                except ApiError as exc:
                    return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            mt = _MANAGE_TPL_RE.match(path)
            ma = re.match(r"^/manage/projects/([^/]+)/actions$", path)
            if mt or ma:
                try:
                    if ma and method == "POST":  # the same actions as the assistant's proposals, applied directly
                        body = self._read_json_body()
                        cur = "" if ma.group(1) == "-" else ma.group(1)
                        if parse_qs(query).get("dry_run", ["0"])[0] in ("1", "true"):
                            return self._send_json(200, {"ok": True, "checked": G.validate_actions(store, cur, body.get("actions"))})
                        return self._send_json(200, {"ok": True, "applied": G.apply_actions(store, cur, body.get("actions"))})
                    tid, sub = (mt.group(1), mt.group(2)) if mt else (None, None)
                    if mt and not tid and method == "GET":
                        return self._send_json(200, {"ok": True, "templates": G.list_templates(store)})
                    if mt and not tid and method == "POST":
                        body = self._read_json_body()
                        return self._send_json(200, {"ok": True, "template": G.save_template(
                            store, str(body.get("project_id") or ""), body.get("name"), body.get("description") or "",
                            body.get("include_items", True) is not False, body.get("structure"),
                            replace=body.get("replace") is True)})
                    if tid and not sub and method == "GET":
                        return self._send_json(200, {"ok": True, "template": G.get_template(store, tid)})
                    if tid and not sub and method == "POST":
                        return self._send_json(200, {"ok": True, "template": G.update_template(store, tid, self._read_json_body())})
                    if tid and not sub and method == "DELETE":
                        G.delete_template(store, tid)
                        return self._send_json(200, {"ok": True})
                    if tid and sub == "instantiate" and method == "POST":
                        body = self._read_json_body()
                        return self._send_json(200, {"ok": True, **G.instantiate_template(
                            store, tid, body.get("title"), str(body.get("parent_id") or ""), body.get("start_date") or None,
                            body.get("code") or None)})
                except ApiError as exc:
                    return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
                except ValueError as exc:
                    return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
                return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})
            m = _MANAGE_RE.match(path)
            if not m:
                return self._send_json(404, nf)
            pid, sub, item, doc = m.group(1), m.group(2), m.group(3), m.group(4)
            try:
                # project documents: raw upload (same origin, X-File-Name), list, download, delete
                if pid and sub == "files" and method == "POST":
                    from urllib.parse import unquote

                    origin = self.headers.get("Origin")
                    fname = self.headers.get("X-File-Name")
                    if not fname or (origin and urlparse(origin).netloc != (self.headers.get("Host") or "")):
                        return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin upload with X-File-Name only"}]})
                    length = int(self.headers.get("Content-Length", 0) or 0)
                    if length <= 0 or length > G.MAX_DOC_BYTES:
                        # read (and drop) the body first: answering before it is sent resets the connection
                        # and the browser only says « Failed to fetch »
                        left = length
                        while left > 0:
                            chunk = self.rfile.read(min(left, 1 << 20))
                            if not chunk:
                                break
                            left -= len(chunk)
                        return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR",
                                                                                "message": f"fichier vide ou > {G.MAX_DOC_BYTES // (1024 * 1024)} Mo"}]})
                    data = self.rfile.read(length)
                    # X-File-Source: raw_3d / raw_schematic / raw_other (content of an engineering project) / attached
                    return self._send_json(200, {"ok": True, "document": G.add_document(store, pid, unquote(fname),
                                                                                         self.headers.get("Content-Type") or "", data,
                                                                                         self.headers.get("X-File-Source") or "attached")})
                if pid and sub == "files" and method == "GET":
                    return self._send_json(200, {"ok": True, "documents": G.list_documents(store, pid)})
                if doc and method == "POST":  # {source}: the document moved to another source
                    return self._send_json(200, {"ok": True, "document": G.set_document_source(store, doc, self._read_json_body().get("source"))})
                if doc and method == "GET":
                    d = G.get_document(store, doc, with_data=True)
                    inline = d["kind"] in ("pdf", "image")
                    return self._send_bytes(d["data"], d["mime"] if inline else "application/octet-stream", d["name"], inline)
                if doc and method == "DELETE":
                    G.delete_document(store, doc)
                    return self._send_json(200, {"ok": True})
                if path == "/manage/projects" and method == "POST":  # a project created from EtapX Manage
                    body = self._read_json_body()
                    return self._send_json(200, {"ok": True, "project": G.create_project(
                        store, body.get("title"), body.get("type") or "manage", str(body.get("parent_id") or ""),
                        {k: body[k] for k in ("code", "twin", "see", "client", "affair", "manager", "status", "category") if body.get(k)})})
                if path == "/manage/dashboard" and method == "GET":
                    arch = parse_qs(query).get("archived", ["0"])[0] in ("1", "true")
                    return self._send_json(200, {"ok": True, "projects": G.dashboard(store, include_archived=arch)})
                if pid and not sub and method == "GET":
                    items = G.mark_current_versions(store, pid, G.list_items(store, pid))
                    from . import lifecycle as LC

                    lcs = LC.states_for(store, [f"item:{i['id']}" for i in items])
                    for i in items:
                        i["lifecycle"] = lcs.get(f"item:{i['id']}")
                    return self._send_json(200, {"ok": True, "project": G.project_indicators(store, pid, items), "items": items,
                                                 "history": G.history(store, pid), "documents": G.list_documents(store, pid)})
                if pid and sub == "meta" and method == "POST":
                    return self._send_json(200, {"ok": True, "meta": G.set_meta(store, pid, self._read_json_body())})
                if pid and sub == "items" and method == "POST":
                    body = self._read_json_body()
                    kind = body.pop("kind", None)
                    return self._send_json(200, {"ok": True, "item": G.add_item(store, pid, kind, body)})
                if item and method == "POST":
                    return self._send_json(200, {"ok": True, "item": G.update_item(store, item, self._read_json_body())})
                if item and method == "DELETE":
                    G.delete_item(store, item)
                    return self._send_json(200, {"ok": True})
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            except ValueError as exc:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
            return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": method}]})

        def _send_bytes(self, data: bytes, mime: str, filename: str, inline: bool):
            from urllib.parse import quote

            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "sandbox")
            self.send_header("Content-Disposition", content_disposition("inline" if inline else "attachment", filename))
            self.end_headers()
            self.wfile.write(data)

        def _assistant_transcribe(self):
            """Dictation: the page records audio, this server forwards it to the
            configured Whisper server (so its token never reaches the browser)."""
            from .assistant import settings as S

            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            origin = self.headers.get("Origin")
            if not ctype.startswith("audio/") or (origin and urlparse(origin).netloc != (self.headers.get("Host") or "")):
                return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin audio only"}]})
            length = int(self.headers.get("Content-Length", 0) or 0)
            if length <= 0 or length > 25 * 1024 * 1024:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "audio vide ou > 25 Mo"}]})
            audio = self.rfile.read(length)
            try:
                r = S.transcribe(audio, ctype)
            except Exception as exc:
                return self._send_json(500, {"ok": False, "errors": [{"code": "INTERNAL", "message": exc.__class__.__name__}]})
            if not r["ok"]:
                return self._send_json(502 if r["code"] not in ("NO_URL", "EMPTY") else 400,
                                       {"ok": False, "errors": [{"code": r["code"], "message": r["message"]}]})
            return self._send_json(200, {"ok": True, "text": r["text"]})

        def _assistant_settings_post(self, path):
            from .assistant import settings as S
            from .assistant.agent import LlmError

            if not self._same_origin_json():
                return self._send_json(403, {"ok": False, "errors": [{"code": "FORBIDDEN", "message": "same-origin JSON only"}]})
            try:
                body = self._read_json_body()
            except ValueError:
                return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "invalid JSON"}]})
            if path == "/assistant/settings/test":
                target = body.get("target") or "anthropic"
                if target == "litellm":
                    test = S.test_litellm(body.get("url") or None, body.get("token") or None, body.get("model") or None)
                elif target == "whisper":
                    test = S.test_whisper(body.get("url") or None, body.get("api") or None, body.get("token") or None,
                                          body.get("model") or None, body.get("language") or None)
                else:
                    test = S.test_key(body.get("api_key") or None)
                return self._send_json(200, {"ok": True, "test": test})
            if path != "/assistant/settings":
                return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
            # Each secret is checked on its own: one the provider explicitly refuses is not stored,
            # but it no longer blocks the rest of the form (a browser that autofills an old key into
            # the Anthropic field used to make every LiteLLM token save fail).
            refused = []
            new_key = body.get("api_key") or None
            if new_key and body.get("test"):
                check = S.test_key(new_key)
                if check["code"] in ("HTTP_401", "MALFORMED"):
                    refused.append({"field": "api_key", "test": check})
                    new_key = None
            lite = body.get("litellm") if isinstance(body.get("litellm"), dict) else None
            lite_token = (lite or {}).get("token") or None
            if lite_token and body.get("test"):
                check = S.test_litellm(lite.get("url") or None, lite_token, None)
                if check["code"] in ("HTTP_401", "MALFORMED"):
                    refused.append({"field": "litellm_token", "test": check})
                    lite_token = None
            wh = body.get("whisper") if isinstance(body.get("whisper"), dict) else None
            try:
                S.update(api_key=new_key, clear_key=bool(body.get("clear_key")),
                         model=body.get("model"), backend=body.get("backend"))
                if lite is not None:
                    S.update_litellm(url=lite.get("url"), token=lite_token,
                                     clear_token=bool(lite.get("clear_token")), model=lite.get("model"))
                if wh is not None:
                    S.update_whisper(url=wh.get("url"), api=wh.get("api"), token=wh.get("token") or None,
                                     clear_token=bool(wh.get("clear_token")), model=wh.get("model"),
                                     language=wh.get("language"))
                status = get_assistant().reconfigure()
                if tenants is not None:  # the settings are the server's: the other organisations rebuild theirs
                    tenants.forget_assistants(TN.current())
            except (ValueError, LlmError, OSError) as exc:
                return self._send_json(400, {"ok": False, "settings": S.public_view(),
                                             "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
            except Exception as exc:  # never drop the connection on a settings save (the UI would only see "Failed to fetch")
                return self._send_json(500, {"ok": False, "errors": [{"code": "INTERNAL", "message": exc.__class__.__name__}]})
            out = {"ok": True, "settings": S.public_view(), "status": status}
            if refused:
                out["refused"] = refused
            elif body.get("test"):
                chosen = status.get("backend")
                out["test"] = S.test_litellm() if chosen == "litellm" else S.test_key() if new_key or chosen == "claude" else None
                if out["test"] is None:
                    out.pop("test")
            return self._send_json(200, out)

        def _library_ops(self, path, method, query=""):
            """Manufacturing operations of EtapX Catalog (manufacturing_ops.py)."""
            from . import manufacturing_ops as MO
            from .errors import ApiError

            oid = _LIBRARY_OPS_RE.match(path).group(1)
            try:
                if method == "GET":
                    env_id = parse_qs(query).get("env_id", [""])[0]
                    if oid:
                        return self._send_json(200, {"ok": True, "operation": MO.get(store, oid)})
                    if env_id:
                        return self._send_json(200, {"ok": True, "categories": MO.categories(), **MO.for_environment(store, env_id)})
                    return self._send_json(200, {"ok": True, **MO.list_catalog(store)})
                if method == "DELETE":
                    if not oid:
                        return self._send_json(405, {"ok": False, "errors": [{"code": "METHOD_NOT_ALLOWED", "message": "GET, POST"}]})
                    return self._send_json(200, {"ok": True, **MO.delete(store, oid)})
                body = self._read_json_body()
                op = MO.update(store, oid, body) if oid else MO.create(store, body)
                return self._send_json(200, {"ok": True, "operation": op})
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})

        def _library_write(self, path, method):
            from . import function_library as L
            from .errors import ApiError

            try:
                m = _LIBRARY_FN_RE.match(path)
                if method == "DELETE":
                    L.delete(store, m.group(1))
                    return self._send_json(200, {"ok": True})
                body = self._read_json_body()
                if not isinstance(body, dict):
                    return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": "JSON object expected"}]})
                fn = L.update(store, m.group(1), body) if m else L.create(store, body)
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            return self._send_json(200, {"ok": True, "function": fn})

        def _do_delete(self):
            from .errors import ApiError

            parsed = urlparse(self.path)
            if _LIBRARY_FN_RE.match(parsed.path):
                return self._library_write(parsed.path, "DELETE")
            if _LIBRARY_OPS_RE.match(parsed.path):
                return self._library_ops(parsed.path, "DELETE", parsed.query)
            if _ANNOT_RE.match(parsed.path) or _OBJECTS_RE.match(parsed.path):
                return self._annotations(parsed.path, "DELETE", parsed.query)
            if _ADMIN_RE.match(parsed.path):
                return self._admin(parsed.path, "DELETE", parsed.query)
            if _INSIGHT_RE.match(parsed.path):
                return self._insight(parsed.path, "DELETE")
            if _MANUFACTURING_RE.match(parsed.path):
                return self._manufacturing(parsed.path, "DELETE", parsed.query)
            if _LIFECYCLE_RE.match(parsed.path):
                return self._lifecycle(parsed.path, "DELETE", parsed.query)
            if _MANAGE_RE.match(parsed.path) or _MANAGE_TPL_RE.match(parsed.path):
                return self._manage(parsed.path, "DELETE", parsed.query)
            if _PARTS_RE.match(parsed.path):
                return self._parts(parsed.path, "DELETE", parsed.query)
            m = _PROJECT_RE.match(parsed.path)
            if not m:
                return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})
            permanent = parse_qs(parsed.query).get("permanent", ["0"])[0] in ("1", "true")
            try:
                (store.purge_project if permanent else store.archive_project)(m.group(1))
            except ApiError as exc:
                return self._send_json(404 if exc.code == "NOT_FOUND" else 400, {"ok": False, "errors": [exc.to_dict()]})
            return self._send_json(200, {"ok": True, "archived": not permanent, "purged": permanent})

        def _do_get(self):
            parsed = urlparse(self.path)

            if parsed.path == "/version.js":  # generated, not a file: the vintage is the current year
                from .version import version_js

                return self._send_text(200, version_js(), _STATIC_FILES["/version.js"][1])
            if parsed.path in _STATIC_FILES:
                filename, content_type = _STATIC_FILES[parsed.path]
                file_path = STATIC_DIR / filename
                if not file_path.exists():
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "frontend not built"}]})
                return self._send_text(200, file_path.read_text(encoding="utf-8"), content_type)

            if parsed.path == "/insight/models" or parsed.path.startswith("/insight/models/") or parsed.path == "/insight/sync":
                return self._insight(parsed.path, "GET", parsed.query)
            if _ANNOT_RE.match(parsed.path) or _OBJECTS_RE.match(parsed.path):
                return self._annotations(parsed.path, "GET", parsed.query)
            if _ADMIN_RE.match(parsed.path):
                return self._admin(parsed.path, "GET", parsed.query)
            if _MODEL_RE.match(parsed.path):
                return self._model(parsed.path, "GET", parsed.query)
            if _WAREHOUSE_RE.match(parsed.path):
                return self._warehouse(parsed.path, "GET", parsed.query)
            if _MANUFACTURING_RE.match(parsed.path):
                return self._manufacturing(parsed.path, "GET", parsed.query)
            if _TRACE_RE.match(parsed.path):
                return self._trace(parsed.path, "GET", parsed.query)
            if _LIFECYCLE_RE.match(parsed.path):
                return self._lifecycle(parsed.path, "GET", parsed.query)
            if parsed.path.startswith("/manage/"):
                return self._manage(parsed.path, "GET", parsed.query)
            if parsed.path == "/parts" or parsed.path.startswith("/parts/"):
                return self._parts(parsed.path, "GET", parsed.query)

            # ---- Electra documentation (user guide + technical reference) and its search
            if parsed.path == "/docs" or parsed.path.startswith("/docs/"):
                from . import docs as D

                qs = parse_qs(parsed.query)
                lang = qs.get("lang", ["fr"])[0]
                if parsed.path == "/docs":
                    return self._send_json(200, {"ok": True, "docs": D.list_docs(lang)})
                if parsed.path == "/docs/search":
                    try:
                        limit = int(qs.get("limit", ["8"])[0] or 8)
                    except ValueError:
                        limit = 8
                    hits = D.search(qs.get("q", [""])[0], lang, limit)
                    return self._send_json(200, {"ok": True, "results": [{k: h[k] for k in (
                        "doc_id", "doc_title", "heading", "anchor", "section", "score", "snippet")} for h in hits]})
                m = re.match(r"^/docs/page/([\w.-]+)$", parsed.path)
                doc = D.get_doc(m.group(1), lang) if m else None
                if not doc:
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such page"}]})
                return self._send_json(200, {"ok": True, "doc": doc})

            if _LIBRARY_OPS_RE.match(parsed.path):
                return self._library_ops(parsed.path, "GET", parsed.query)
            if parsed.path == "/library":
                from . import function_library as L

                return self._send_json(200, {"ok": True, **L.list_all(store)})
            m = _LIBRARY_FN_RE.match(parsed.path)
            if m:
                from . import function_library as L
                from .errors import ApiError

                try:
                    with_fragment = parse_qs(parsed.query).get("fragment", ["0"])[0] in ("1", "true")
                    return self._send_json(200, {"ok": True, "function": L.get_function(store, m.group(1), with_fragment)})
                except ApiError as exc:
                    return self._send_json(404, {"ok": False, "errors": [exc.to_dict()]})

            if parsed.path == "/projects":
                qs = parse_qs(parsed.query)
                archived = qs.get("include_archived", ["0"])[0] in ("1", "true")
                if qs.get("include_manage", ["0"])[0] in ("1", "true"):
                    # every project with its type (EtapX 3DInsight associates models with management projects too)
                    from . import manage as G

                    projects = store.list_projects(include_archived=archived, include_manage=True)
                    for p in projects:  # type and parent: the project tree of EtapX Manage (sub-projects)
                        meta = G.get_meta(store, p["id"])
                        p["type"] = meta.get("type") or "design"
                        p["parent_id"] = meta.get("parent_id") or ""
                        # its project type (EtapX 3DInsight lists the installation engineering projects) and its
                        # customer environment (EtapX Admin), shown for information
                        p["category"] = meta.get("category") or ""
                        p["env"] = G._env_of(store, p["id"])
                    return self._send_json(200, {"projects": projects})
                return self._send_json(200, {"projects": store.list_projects(include_archived=archived)})

            m = re.match(r"^/projects/([^/]+)/print$", parsed.path)
            if m:
                try:  # ?revision_id=: print a frozen state (EtapX Manage versions)
                    project = store.load_project(m.group(1), revision_id=parse_qs(parsed.query).get("revision_id", [None])[0])
                except Exception as exc:
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": str(exc)}]})
                from qet_parser.model import QetParseError

                try:
                    page = print_page(project, parse_qs(parsed.query).get("diagram_id", [None])[0])
                except QetParseError as exc:
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": str(exc)}]})
                return self._send_text(200, page, "text/html; charset=utf-8")

            m = _ATTACHMENT_RE.match(parsed.path)
            if m:
                from .errors import ApiError

                try:
                    att = store.get_assistant_attachment(m.group(1), with_data=True)
                except ApiError as exc:
                    return self._send_json(404, {"ok": False, "errors": [exc.to_dict()]})
                inline = att["kind"] in ("image", "pdf")
                return self._send_bytes(att["data"], att["mime"] if inline else "application/octet-stream", att["name"], inline)

            if parsed.path == "/assistant/settings":
                from .assistant import settings as S

                return self._send_json(200, {"ok": True, "settings": S.public_view(), "status": get_assistant().status()})

            if parsed.path == "/assistant/dashboard":
                from .assistant import dashboard
                from .errors import ApiError

                qs = parse_qs(parsed.query)
                pid = qs.get("project_id", [None])[0] or None
                try:
                    return self._send_json(200, {"ok": True, **dashboard.build(store, pid, lang=qs.get("lang", ["fr"])[0], module=qs.get("module", [None])[0])})
                except ApiError as exc:
                    return self._send_json(404, {"ok": False, "errors": [exc.to_dict()]})

            if parsed.path == "/assistant/status":
                return self._send_json(200, {"ok": True, **get_assistant().status()})

            m = _SESSION_RE.match(parsed.path)
            if m:
                from .errors import ApiError

                try:
                    sess = store.get_assistant_session(m.group(1))
                except ApiError as exc:
                    return self._send_json(404, {"ok": False, "errors": [exc.to_dict()]})
                return self._send_json(200, {"ok": True, "session": sess, "transcript": get_assistant().transcript(m.group(1))})

            if parsed.path == "/tools":
                from .catalog import describe

                return self._send_json(200, {"tools": describe()})

            m = _PROJECT_EXPORT_RE.match(parsed.path)
            if m:
                query = parse_qs(parsed.query)
                fmt = query.get("format", ["qet"])[0]
                try:
                    project = store.load_project(m.group(1), revision_id=query.get("revision_id", [None])[0])
                except Exception as exc:
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": str(exc)}]})
                try:
                    body, ctype, fname = export_project(project, fmt, query.get("diagram_id", [None])[0])
                except RuntimeError as exc:  # cad_export: no DWG converter / conversion failed
                    code = getattr(exc, "code", "EXPORT_FAILED")
                    return self._send_json(501 if code == "CONVERTER_MISSING" else 500,
                                           {"ok": False, "errors": [{"code": code, "message": str(exc)}]})
                except (ValueError, KeyError) as exc:
                    return self._send_json(400, {"ok": False, "errors": [{"code": "VALIDATION_ERROR", "message": str(exc)}]})
                except Exception as exc:  # QetParseError (unknown diagram...)
                    return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": str(exc)}]})
                if isinstance(body, bytes):  # DWG
                    return self._send_bytes(body, ctype, fname, inline=False)
                # inline for SVG so the browser can display it; attachment otherwise
                return self._send_text(200, body, ctype, filename=None if fmt == "svg" else fname)

            m = _PROJECT_HISTORY_RE.match(parsed.path)
            if m:
                query = parse_qs(parsed.query)
                entity_id = query.get("entity_id", [None])[0]
                from .errors import ApiError

                try:
                    store.get_head_revision_id(m.group(1))
                except ApiError as exc:
                    return self._send_json(404, {"ok": False, "errors": [exc.to_dict()]})
                result = pipeline.get_change_history(m.group(1), entity_id=entity_id)
                return self._send_json(200 if result["ok"] else 400, result)

            m = _PROJECT_RE.match(parsed.path)
            if m:
                result = pipeline.execute(m.group(1), "get_project", {})
                return self._send_json(_status_of(result, "get_project"), result)

            return self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "message": "no such route"}]})

    return Handler


def _status_of(result: dict, tool_name: str = "") -> int:
    """HTTP status of a tool result: 200, or from the first error code."""
    if result.get("ok"):
        return 200
    code = (result.get("errors") or [{}])[0].get("code")
    if code == "CONCURRENT_MODIFICATION":
        return 409
    if code == "NOT_FOUND" and tool_name not in ("undo", "redo"):  # "nothing to undo" is not a missing resource
        return 404
    if code == "INTERNAL":
        return 500
    return 400


def print_page(project, diagram_id=None) -> str:
    """Every folio (or one) as SVG, one per landscape page, then the
    browser's print dialog: "Imprimer" / "Exporter en PDF" without a PDF
    library (Microsoft Print to PDF / Enregistrer au format PDF)."""
    import html as _html

    from qet_parser.render_svg import render_folio_svg

    ids = [diagram_id] if diagram_id else [d.id for d in project.diagrams]
    pages = "".join(f'<section class="page">{render_folio_svg(project, i)}</section>' for i in ids)
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>" + _html.escape(project.title or "Projet") + "</title>"
        "<style>@page{size:A4 landscape;margin:8mm}body{margin:0}.page{page-break-after:always;display:flex;"
        "justify-content:center}.page svg{width:100%;height:auto;max-height:190mm}@media screen{body{background:#888}"
        ".page{background:#fff;margin:12px auto;max-width:1100px;box-shadow:0 1px 6px #0005}}</style></head>"
        "<body>" + pages + "<script>window.addEventListener('load',()=>setTimeout(()=>window.print(),300))</script>"
        "</body></html>"
    )


CSV_EXPORTS = {
    "bom": "bill_of_materials",
    "nomenclature": "nomenclature",
    "wiring": "wiring_list",
    "conductors": "conductor_list",
    "summary": "summary",
    "references": "reference_list",
}


def export_project(project, fmt: str, diagram_id: str = None):
    """-> (text, content_type, filename). QET's export formats that make
    sense headless: .qet, folio SVG, and the CSV tables."""
    from qet_parser import tables

    base = project.title or "project"
    if fmt == "qet":
        from qet_parser.exporter import to_string

        return to_string(project), "application/xml; charset=utf-8", f"{base}.qet"
    if fmt in ("dxf", "dwg"):  # CAD: DXF written here, DWG through a converter (cad_export)
        from qet_parser.render_dxf import render_folio_dxf

        did = diagram_id or (project.diagrams[0].id if project.diagrams else None)
        if did is None:
            raise ValueError("project has no folio")
        d = project._diagram_of(did)
        name = f"{base}-{folio_file_part(project, d)}"
        dxf = render_folio_dxf(project, did)
        if fmt == "dxf":
            return dxf, "application/dxf", f"{name}.dxf"
        from .cad_export import dxf_to_dwg

        return dxf_to_dwg(dxf, name), "application/acad", f"{name}.dwg"
    if fmt == "svg":
        from qet_parser.render_svg import render_folio_svg

        did = diagram_id or (project.diagrams[0].id if project.diagrams else None)
        if did is None:
            raise ValueError("project has no folio")
        return render_folio_svg(project, did), "image/svg+xml; charset=utf-8", f"{base}-{did}.svg"
    if fmt == "terminals":
        from qet_parser.terminal_strips import terminal_strips

        rows = []
        for strip in terminal_strips(project):
            for t in strip["terminals"]:
                for i, side in enumerate(t["sides"]):
                    for c in side["connections"] or [{}]:
                        rows.append({"strip": strip["strip"], "terminal": t["number"], "label": t["label"],
                                     "type": t["type"], "side": "AB"[i] if i < 2 else str(i),
                                     "wire_number": c.get("wire_number", ""), "cable": c.get("cable", ""),
                                     "to": f"{c.get('to_label', '')}:{c.get('to_terminal', '')}" if c else "",
                                     "position": t["position"]})
        return tables.to_csv(rows), "text/csv; charset=utf-8", f"{base}-terminals.csv"
    if fmt in CSV_EXPORTS:
        rows = getattr(tables, CSV_EXPORTS[fmt])(project)
        return tables.to_csv(rows), "text/csv; charset=utf-8", f"{base}-{fmt}.csv"
    raise ValueError(f"unknown export format '{fmt}'; use qet, svg, dxf, dwg, terminals or {sorted(CSV_EXPORTS)}")


def folio_file_part(project, d) -> str:
    """'F3-Commande' -- the folio number and title, safe for a file name."""
    import re as _re

    idx = project.diagrams.index(d) + 1 if d in project.diagrams else 0
    title = _re.sub(r"[^A-Za-z0-9_-]+", "_", (d.title or "").strip())[:40].strip("_")
    return f"F{idx}" + (f"-{title}" if title else "")


def serve(store: Store, host: str = "127.0.0.1", port: int = 8765, assistant=None, platform=None) -> ThreadingHTTPServer:
    """Starts a server on a background thread and returns it (call
    .shutdown() to stop). Port 0 lets the OS pick a free port -- read it
    back from the returned server's .server_address."""
    pipeline = CommandPipeline(store)
    handler = make_handler(pipeline, store, assistant, platform)
    httpd = ThreadingHTTPServer((host, port), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    httpd._electra_thread = thread  # for tests that want to join() on shutdown
    return httpd
