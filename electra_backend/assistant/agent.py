"""The AI assistant (Agent 6): conversation -> tool calls -> pipeline.

    User ─► Assistant.send() ─► backend (Claude API | offline planner)
                                   │  tool_use {name, input}
                                   ▼
                              ToolExecutor ─► CommandPipeline.execute()
                                   │            (validation → invariants → DRC → policy → revision)
                                   ▼
                        tool_result ─► backend ─► reply + proposals to approve

Guardrails enforced HERE (in code, not in the prompt):
* the LLM only sees the catalog tools plus create_project / list_projects;
  commit_change, reject_change and rollback_change are NOT exposed --
  approving a proposal is a human action (UI → /assistant/.../apply);
* every call carries actor = {kind: "agent", session_id, on_behalf_of_user}
  and the user's message as intent_text, so the history shows who asked
  for what;
* while a proposal of this session is pending, further mutations are
  refused (PROPOSAL_PENDING): they would be based on a head the pending
  revision is not part of, and committing it would then fail;
* a turn is capped at MAX_STEPS tool rounds.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable, Optional

from qet_parser.native import new_project
from qet_parser.model import QetParseError

from .. import catalog
from .. import integrity  # lot 0: AI provenance sealed with the revisions
from ..errors import ApiError
from ..pipeline import CommandPipeline
from ..store import Store
from . import recipes
from .prompts import SYSTEM_PROMPT

MAX_STEPS = 12

from . import lang as _L  # noqa: E402  (messages added to replies, in the reply language)
RESULT_CHARS = 12000
PROJECT_FREE_TOOLS = {"create_project", "list_projects", "get_portfolio", "list_recipes", "list_library_symbols",
                      "import_attachment", "read_attachment", "search_docs", "propose_management_changes", "propose_project_structure",
                      "get_project_templates", "get_lifecycles", "get_object_lifecycle", "propose_lifecycle_changes"}
HUMAN_ONLY = {"commit_change", "reject_change", "rollback_change"}

# Organisations: a request made as a guest (a project shared by another organisation) -> the assistant
# works on that project only, within the share's role. Set by api.serve (tenancy.guest_scope):
# () -> None (no limit) | {"projects": set of project ids, "rank": 1 viewer .. 4 editor, "role"}.
SCOPE_HOOK = None
GUEST_DENIED = {"create_project", "get_portfolio", "propose_project_structure", "get_project_templates",
                "propose_lifecycle_changes", "import_attachment", "get_locations", "propose_location_changes",
                "identify_scene_functions"}  # other projects, or data of the whole organisation
GUEST_NEEDS = {"propose_annotations": 2, "work_on_annotation": 2, "propose_management_changes": 3,
               "generate_distribution_from_twin": 4}  # share rank: commenter 2, contributor 3, editor 4


def _guest_scope():
    try:
        return SCOPE_HOOK() if SCOPE_HOOK else None
    except Exception:  # noqa: BLE001 — no request context: no limit to apply
        return None

_JSON_TYPES = {str: "string", bool: "boolean", int: "integer", dict: "object", list: "array"}


# ------------------------------------------------------------------ tools


def _change_text(name: str, params: dict, data) -> str:
    """One line for the annotation's history: what a committed change did."""
    d = data if isinstance(data, dict) else {}
    if d.get("old_designation") and d.get("new_designation"):
        return f"{d['old_designation']} renommé en {d['new_designation']}"
    if d.get("summary"):
        return str(d["summary"])
    shown = {k: v for k, v in (params or {}).items() if not k.endswith("_id") and not isinstance(v, (dict, list))}
    desc = catalog.TOOLS[name].description.split(".")[0] if name in catalog.TOOLS else name
    return desc + (f" ({', '.join(f'{k} = {v}' for k, v in shown.items())})" if shown else "")


def tool_definitions() -> list:
    """Catalog -> Anthropic tool schema (name, description, input_schema)."""
    tools = [
        {"name": "create_project",
         "description": "Create a new, empty EtapX Schematic project and make it the "
                        "conversation's current project. Then add folios/circuits.",
         "input_schema": {"type": "object", "properties": {
             "title": {"type": "string"}, "author": {"type": "string"},
             "client": {"type": "string", "description": "Customer name, stored as project variable %{client}"}},
             "required": ["title"]}},
        {"name": "list_projects", "description": "Existing projects (id, title).",
         "input_schema": {"type": "object", "properties": {}}},
        {"name": "open_project", "description": "Make an existing project the conversation's current project.",
         "input_schema": {"type": "object", "properties": {"project_id": {"type": "string"}}, "required": ["project_id"]}},
        {"name": "import_attachment",
         "description": "Open a .qet file attached by the user as a NEW EtapX Schematic project (the original file is not "
                        "modified) and make it the conversation's current project.",
         "input_schema": {"type": "object", "properties": {"attachment_id": {"type": "string"},
                                                           "title": {"type": "string"}}, "required": ["attachment_id"]}},
        {"name": "read_attachment",
         "description": "Read more of a long text attachment (txt/csv/xlsx/docx/qet summary) from a character offset.",
         "input_schema": {"type": "object", "properties": {"attachment_id": {"type": "string"},
                                                           "offset": {"type": "integer"}}, "required": ["attachment_id"]}},
        {"name": "search_docs",
         "description": "Search the EtapX Schematic documentation (user guide + technical reference) and return the most "
                        "relevant sections with their text. Use it for any question about HOW TO USE EtapX Schematic "
                        "(interface, panels, themes, connect / auto-connect, DRC, exports, shortcuts, assistant...). "
                        "Answer from the returned text only and name the page(s) used.",
         "input_schema": {"type": "object", "properties": {
             "query": {"type": "string", "description": "The question or its key words"},
             "lang": {"type": "string", "enum": ["fr", "en"], "description": "Documentation language (default fr)"},
             "limit": {"type": "integer"}}, "required": ["query"]}},
        # EtapX Manage: project management data (manage.py) -- read freely, change only through a
        # proposal that the person applies (same rule as the schematic)
        {"name": "get_portfolio",
         "description": "Every active project of EtapX Manage in a compact form (EtapX Manage dashboard): id, title, project "
                        "type, schematic or not, parent, status, client, affair, manager, due date, version, tasks (open / "
                        "overdue), next milestone, deliverables, DRC errors. To look at or change one project, call "
                        "open_project with its id, then get_project_management / propose_management_changes.",
         "input_schema": {"type": "object", "properties": {}}},
        {"name": "propose_project_structure",
         "description": "Create, MOVE (change the parent), reorder, rename, delete or restore PROJECTS and SUB-PROJECTS "
                        "(parent / child hierarchy, any depth) in EtapX Manage, with their "
                        "milestones, tasks and deliverables, in ONE proposal that the person applies (nothing is applied "
                        "before). Actions (op): add_project {ref, title, type = the DATA TYPE: 'manage' (default, no "
                        "schematic) | 'design' (EtapX Schematic schematic) | 'twin' (digital twin: a 3D model opened in EtapX 3DInsight) | 'see' (SEE Schematic Studio: SEE Electrical .s2z files shown in the HTML viewer), "
                        "fields {code (unique project code, e.g. ELEC-001), status, client, affair, manager, start_date, due_date, category, description}} "
                        "= a top-level project; add_sub_project {ref, title, type, parent (the ref of a project created "
                        "earlier in this list, or the id of the current project or of one of its sub-projects; default: "
                        "the current project), fields}; add_milestone {project, title, due_date}; add_task {project, "
                        "title, assignee, due_date, milestone (title)}; add_deliverable {project, title, type}; set_meta "
                        "{project, fields}; from_template {template, title, parent, start_date} (see "
                        "get_project_templates). " "MOVE / RENAME / DELETE existing projects: move_project {project, parent (new parent: id or title; '' = top level), position (optional, 0 = first among the new siblings; same parent = reorder)}; rename_project {project, title} (management projects); archive_project {project, include_sub_projects (default true)} = recycle bin, restorable; restore_project {project}. project / parent: a ref of this list, a project id, a project code or a unique project title. "
                        "project / parent = a ref of this list or an existing project id. "
                        "Example: [{op:'add_sub_project', ref:'L1', title:'Lot 1'}, {op:'add_sub_project', ref:'L11', "
                        "parent:'L1', title:'Armoire A1', type:'design'}, {op:'add_milestone', project:'L1', title:'Études'}]. "
                        "[needs human approval]",
         "input_schema": {"type": "object", "properties": {
             "summary": {"type": "string", "description": "One sentence: what the proposal does (in the reply language)"},
             "actions": {"type": "array", "items": {"type": "object", "properties": {
                 "op": {"type": "string", "enum": ["add_project", "add_sub_project", "add_milestone", "add_task",
                                                   "add_deliverable", "set_meta", "from_template", "move_project",
                                                   "rename_project", "archive_project", "restore_project"]},
                 "position": {"type": "integer"},
                 "ref": {"type": "string"}, "parent": {"type": "string"}, "project": {"type": "string"},
                 "title": {"type": "string"}, "type": {"type": "string"}, "fields": {"type": "object"}},
                 "required": ["op"]}}}, "required": ["actions"]}},
        {"name": "get_lifecycles",
         "description": "Object LIFECYCLES (EtapX Manage): each lifecycle = ordered states {key, label, category (new | "
                        "in_progress | review | done | cancelled), initial, final, locked} and transitions {id, from, to, kind "
                        "(promote | demote), label, comment_required, conditions}; which object type uses which lifecycle "
                        "(assignments: project, task, milestone, deliverable, version, annotation, part, libfn, function, "
                        "location, model, folio); the deterministic conditions a transition may require. When a type has a "
                        "lifecycle, its status IS the lifecycle state: it changes only by a transition (promote / demote).",
         "input_schema": {"type": "object", "properties": {}}},
        {"name": "get_object_lifecycle",
         "description": "The lifecycle state of one object and the transitions possible from it, each with its checks (ok / "
                        "blocking detail) and its history. ref = 'project:<id>' | 'item:<task/milestone/deliverable/version id>' | "
                        "'annotation:<id>' | 'part:<id>' | 'libfn:<id>' | 'function:<fl id>' | 'location:<fl id>' | "
                        "'model:<id>' | 'folio:<project id>/<folio id>'. Explain a blocked transition from its checks.",
         "input_schema": {"type": "object", "properties": {"ref": {"type": "string"}}, "required": ["ref"]}},
        {"name": "propose_lifecycle_changes",
         "description": "Propose lifecycle changes; nothing is applied before the person clicks Apply. Actions (op): "
                        "create_lifecycle {name, description, states: [{label, category, color (#rrggbb), initial, final, "
                        "locked}], transitions: [{from, to (state labels or keys), kind (promote | demote, default by order), "
                        "label, comment_required, conditions: [keys of get_lifecycles.conditions]}]}; update_lifecycle "
                        "{lifecycle (id or name), name?, description?, states?, transitions?}; delete_lifecycle {lifecycle}; "
                        "assign {object_type, lifecycle (id or name; '' = back to the type's own status)}; transition {ref, "
                        "to (target state label or key), comment} = PROMOTE / DEMOTE an object (checked: blocked transitions are "
                        "refused with the reason). [needs human approval]",
         "input_schema": {"type": "object", "properties": {
             "summary": {"type": "string"},
             "actions": {"type": "array", "items": {"type": "object", "properties": {
                 "op": {"type": "string", "enum": ["create_lifecycle", "update_lifecycle", "delete_lifecycle", "assign", "transition"]}},
                 "required": ["op"]}}}, "required": ["actions"]}},
        {"name": "get_project_templates",
         "description": "EtapX Manage project structure templates (a project tree saved under a name: the project, its "
                        "sub-projects at every level and their milestones / tasks / deliverables, dates as day offsets from "
                        "the start). Without template: the list (id, name, description, root_title, counts). With template "
                        "(id or name): that template with its structure. To use, save, change or delete one: "
                        "propose_management_changes with from_template / save_template / update_template / delete_template.",
         "input_schema": {"type": "object", "properties": {"template": {"type": "string"}}}},
        {"name": "get_project_management",
         "description": "Management data of the current project (EtapX Manage): sheet (status, client, affair, project "
                        "manager, dates, description, attributes [{name, value, unit}]), indicators, tasks, milestones, deliverables, versions (with ids) and "
                        "the project documents (id, name, kind, has_text). Read it before proposing management changes.",
         "input_schema": {"type": "object", "properties": {}}},
        {"name": "read_project_document",
         "description": "Read the text of a project document (EtapX Manage) from a character offset: docx, xlsx and text "
                        "files. A PDF or an image has no text here: it reaches you as an attachment when the person clicks "
                        "« Analyser » on the document (ask them to).",
         "input_schema": {"type": "object", "properties": {"document_id": {"type": "string"},
                                                           "offset": {"type": "integer"}}, "required": ["document_id"]}},
        {"name": "propose_management_changes",
         "description": "Propose changes to the project's management data (EtapX Manage). Nothing is applied: the person "
                        "reviews the list and clicks Apply. One call = one proposal; group everything in it. Actions (op): "
                        "set_meta {fields: {code (the project code, e.g. DC-001, unique), twin ('1' = the project is a digital twin: "
                        "a 3D model opened in EtapX 3DInsight, no schematic; a project is schematic OR digital twin OR SEE), see ('1' = SEE Schematic Studio: "
                        "the project's SEE Electrical .s2z documents open in the HTML viewer), status, client, affair, version (version number typed in the sheet), category (project type: a "
                        "preset key of allowed.category_presets, or a new type name when none fits), manager, start_date, due_date, "
                        "description (HTML: p, b, i, u, h2, h3, ul/ol/li, a), attributes: [{name, "
                        "value, unit}] (the project attributes; the list replaces the current one: include the ones to keep)}}; "
                        "add_milestone {title, due_date, note}; add_task {title, assignee, due_date, status, note, milestone "
                        "(title of an existing milestone or of one added earlier in the same proposal)}; add_deliverable "
                        "{title, type, revision, status, note}; update_item {id, fields}; delete_item {id}; create_version "
                        "{label, title, status, author} (freezes the current schematic). "
                        "PROJECT STRUCTURE (projects and sub-projects, at any depth, in ONE proposal): add_project {ref, title, "
                        "type = the data type ('manage' default | 'design' = EtapX Schematic schematic | 'twin' = digital twin, 3D model in "
                        "EtapX 3DInsight | 'see' = SEE Schematic Studio, .s2z viewer), fields {same "
                        "keys as set_meta}} creates a top-level project; add_sub_project {ref, title, type, parent, fields} "
                        "creates a sub-project; parent = the ref of a project created earlier in the proposal, or the id of the "
                        "current project or of one of its sub-projects (default: the current project). ref = a short name of "
                        "your choice (e.g. 'lot1') used by the later actions. set_meta, add_milestone, add_task and "
                        "add_deliverable take an optional project = such a ref or such an id (default: the current project), "
                        "so a single proposal can create a project, its sub-projects and their milestones, tasks and "
                        "deliverables. On the dashboard (no current project) only add_project and actions on the projects "
                        "it creates are possible. "
                        "TEMPLATES (see get_project_templates): from_template {template (id or name), title (of the new "
                        "project), code (optional), parent (optional: ref or id, to create it as a sub-project; default: a top-level project), "
                        "start_date (default today; the template's dates are shifted from it), ref (optional, for later "
                        "actions)} creates the whole tree of the template; save_template {name, description, project "
                        "(default: the current project), include_items (default true), replace (true to overwrite a "
                        "template of the same name: ask the person first)} saves an existing project's tree as a "
                        "template; update_template {template, name, description, structure (the full tree, same form as "
                        "get_project_templates)}; delete_template {template}. " "MOVE / RENAME / DELETE existing projects: move_project {project, parent (new parent: id or title; '' = top level), position (optional, 0 = first among the new siblings; same parent = reorder)}; rename_project {project, title} (management projects); archive_project {project, include_sub_projects (default true)} = recycle bin, restorable; restore_project {project}. project / parent: a ref of this list, a project id, a project code or a unique project title. "
                        "Dates YYYY-MM-DD; statuses and "
                        "deliverable types: see 'allowed' in get_project_management. [needs human approval]",
         "input_schema": {"type": "object", "properties": {
             "summary": {"type": "string", "description": "One sentence: what the proposal does (in the reply language)"},
             "actions": {"type": "array", "items": {"type": "object", "properties": {
                 "op": {"type": "string", "enum": ["set_meta", "add_task", "add_milestone", "add_deliverable",
                                                   "update_item", "delete_item", "create_version",
                                                   "add_project", "add_sub_project", "from_template",
                                                   "save_template", "update_template", "delete_template",
                                                   "move_project", "rename_project", "archive_project", "restore_project"]},
                 "ref": {"type": "string"}, "parent": {"type": "string"}, "project": {"type": "string"}},
                 "required": ["op"]}}}, "required": ["actions"]}},
        # Annotations on any object (annotations.py) -- read freely, create / reply / reassign only
        # through a proposal that the person applies; resolving or closing stays a human decision
        {"name": "get_annotations",
         "description": "Annotations of the current project: notes, questions, review remarks, reservations (type 'issue'), "
                        "decisions and actions attached to any object (the project, a folio, a device, a conductor, a function "
                        "=, a location +, a 3D object...). Each row: id, type, status (open / in_progress / resolved / closed), "
                        "priority, on (the object and its folio), text, author, assignee, due_date, replies, flags (orphan = the "
                        "object no longer exists, overdue, modified_since = the object changed after the annotation). Filters: "
                        "status ('open' default, 'all', or one status), type, q (text), target (a designation like 'K1', a code "
                        "'=A1' / '+CAB1', a folio title, or 'device:<id>'), include_contents (with target: also what it contains, "
                        "e.g. the devices of a location or of a folio).",
         "input_schema": {"type": "object", "properties": {
             "status": {"type": "string"}, "type": {"type": "string", "enum": ["note", "question", "review", "issue", "decision", "action"]},
             "q": {"type": "string"}, "target": {"type": "string"}, "include_contents": {"type": "boolean"}}}},
        {"name": "propose_annotations",
         "description": "Propose annotations to the person: nothing is written until they click Apply. Actions (op): create "
                        "{target (designation 'K1', code '=A1' / '+CAB1', folio title, 'project' or 'device:<id>'), type (note | "
                        "question | review | issue | decision | action), text, title, priority (low | normal | high), assignee, "
                        "due_date YYYY-MM-DD}; reply {id, text}; update {id, changes: {status (open | in_progress only), type, "
                        "priority, assignee, due_date, title}}. You never resolve or close an annotation: the person does. Use it "
                        "to turn DRC findings into reservations, to record a decision, or to ask a question on an object. "
                        "[needs human approval]",
         "input_schema": {"type": "object", "properties": {
             "summary": {"type": "string", "description": "One sentence: what the proposal does (in the reply language)"},
             "actions": {"type": "array", "items": {"type": "object", "properties": {
                 "op": {"type": "string", "enum": ["create", "reply", "update"]}, "id": {"type": "string"},
                 "target": {"type": "string"}, "type": {"type": "string"}, "text": {"type": "string"}, "title": {"type": "string"},
                 "priority": {"type": "string"}, "assignee": {"type": "string"}, "due_date": {"type": "string"},
                 "changes": {"type": "object"}}, "required": ["op"]}}}, "required": ["actions"]}},
        {"name": "work_on_annotation",
         "description": "Start working on one annotation (usually an open 'action'): returns what it asks (text, the object "
                        "it is on, its folio, replies). Call it BEFORE the schematic change that carries the annotation out: "
                        "that change is then linked to the annotation (its history records the change and its revision, and "
                        "it goes 'in progress' once applied). To process the actions of the project: get_annotations "
                        "{type: 'action'}, then for each, in order: work_on_annotation, then the schematic tool(s). Only ONE "
                        "change can await approval at a time: when a proposal is pending, stop and tell the person what is "
                        "next. If an action cannot be done with the tools (unclear, outside the schematic), say so and "
                        "propose a reply on it with propose_annotations. Never resolve or close an annotation.",
         "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
        # EtapX Model: functions (=) and locations (+) -- read freely, change only through
        # a proposal that the person applies
        {"name": "get_locations",
         "description": "Functions / systems (IEC 81346 '=' aspect: what a device is for; "
                        "kind 'plant') and locations ('+' aspect: where a device is mounted: building, room, cabinet) of the "
                        "current project (EtapX Model). The two lists are independent: a function can have "
                        "devices in several locations and a location can hold devices of several functions (each entry "
                        "lists the other aspect with device counts). For each: code, label, description, declared (has a "
                        "record) or only used in the schematic, number of devices and folios, and the object of the "
                        "project's 3D scene that shows it (scene_object); scene = the project's 3D model (.glb), "
                        "scene_objects = its object names; sub_projects = the codes of its sub-projects (read only: changes are "
                        "made in each sub-project). A cabinet, a room or a building is a location, never a "
                        "function. Read it before proposing changes.",
         "input_schema": {"type": "object", "properties": {}}},
        {"name": "propose_location_changes",
         "description": "Propose changes to the functions (kind 'plant', code like '=PUMPING') and locations (kind "
                        "'location', code like '+CAB1') of the current project. Nothing is applied: the person reviews "
                        "the list and clicks Apply. One call = one proposal; group everything in it. Actions (op): "
                        "create {kind, code, label, description}; update {kind, code, changes: {code (rename; devices "
                        "and folios using it are updated through a revision), label, description, scene_node (name of an "
                        "object of scene_objects; '' = automatic)}}; delete {kind, code, reassign_to: {code} (another "
                        "one of the same kind; required when devices or folios use it)}; identify {keys: [item keys of "
                        "identify_scene_functions], lang (same as identify_scene_functions)} creates the functions / locations identified from the 3D scene, "
                        "linked to their 3D object, with their proposal (justification, candidate reference functions); "
                        "update changes.reference_id picks a reference function for a function. [needs human approval]",
         "input_schema": {"type": "object", "properties": {
             "summary": {"type": "string", "description": "One sentence: what the proposal does (in the reply language)"},
             "actions": {"type": "array", "items": {"type": "object", "properties": {
                 "op": {"type": "string", "enum": ["create", "update", "delete", "identify"]},
                 "keys": {"type": "array", "items": {"type": "string"}}, "lang": {"type": "string"},
                 "kind": {"type": "string", "enum": ["plant", "location"]},
                 "code": {"type": "string"}, "label": {"type": "string"},
                 "description": {"type": "string"}, "changes": {"type": "object"}, "reassign_to": {"type": "object"}},
                 "required": ["op"]}}}, "required": ["actions"]}},
        {"name": "generate_distribution_from_twin",
         "description": "Draw the distribution diagram (single-line) of a switchboard location of the twin, e.g. "
                        "'+TGBT-A': its feeders are the feeder functions located in it, with the designations of their 3D "
                        "objects (Q11...), its source the transformer function of the same path. Use it BEFORE "
                        "generate_from_functions: the wiring schematics then reuse the same designations. overrides "
                        "(texts shown on the diagram): rating of the feeders ('250 A'), source_rating ('1600 kVA'), "
                        "incomer (designation), incomer_rating. One proposal, applied by the person. [needs human approval]",
         "input_schema": {"type": "object", "properties": {
             "location": {"type": "string", "description": "Location code (+TGBT-A) or its name"},
             "overrides": {"type": "object", "properties": {
                 "rating": {"type": "string"}, "source_rating": {"type": "string"},
                 "incomer": {"type": "string"}, "incomer_rating": {"type": "string"}}}},
             "required": ["location"]}},
        {"name": "identify_scene_functions",
         "description": "Identify functions (=) and locations (+) from the objects of the project's 3D scene (.glb), "
                        "with deterministic rules on the object names and tree (nothing is written). Each item: key, kind, "
                        "code, label, status (new / exists / linked), object, origin ('reference' = a reference function "
                        "of the catalogue found with certainty, taken as is; 'project' = specific to the project), "
                        "candidates (reference functions that may match, with score and reason), location of a function, "
                        "justification. To create them, call propose_location_changes with one action "
                        "{op: 'identify', keys: [item keys]} (the person applies it); afterwards the person can pick one "
                        "of the candidates (update changes.reference_id).",
         "input_schema": {"type": "object", "properties": {
             "lang": {"type": "string", "description": "Language of the labels of the locations created (the reply language: fr, en, de, es, it, ja, zh); give the same lang in the identify action"}}}},
        # EtapX Manufacturing: what the workshop needs to build the cabinets -- read only
        {"name": "get_manufacturing",
         "description": "Manufacturing data of the current project (EtapX Manufacturing), read from the schematic and "
                        "grouped by location ('+', usually a cabinet). view: 'overview' (locations with device / wire "
                        "counts, totals of each view), 'bom' (manufacturing bill of materials: one line per part and "
                        "location, missing_reference = no manufacturer reference), 'wiring' (wire by wire: from / to "
                        "device:terminal and location, section, colour, cable, ferrule of each end -- '2 x 1.5 mm²' is a "
                        "twin ferrule, two wires on one terminal --, cut length when a default length is set, "
                        "leaves_location = the wire leaves the cabinet), 'labels' (markers to print: wire ends, terminals, "
                        "devices, with counts), 'orders' (manufacturing orders OF-0001...: status todo / in_progress / "
                        "checked, steps, progress, stale = the schematic changed since the order). location filters one "
                        "location ('' = devices with no location). Read only: corrections are made in the schematic.",
         "input_schema": {"type": "object", "properties": {
             "view": {"type": "string", "enum": ["overview", "bom", "wiring", "labels", "orders"]},
             "location": {"type": "string", "description": "A location code such as +CAB1; omit for all"}}}},
        {"name": "run_drc", "description": catalog.CONTROL_TOOLS["run_drc"],
         "input_schema": {"type": "object", "properties": {"scope": {"type": "object"}}}},
        {"name": "get_change_history", "description": catalog.CONTROL_TOOLS["get_change_history"],
         "input_schema": {"type": "object", "properties": {"entity_id": {"type": "string"}}}},
    ]
    for name, t in catalog.TOOLS.items():
        props, required = {}, []
        for p, (tp, req) in t.params.items():
            props[p] = {"type": "number"} if isinstance(tp, tuple) else {"type": _JSON_TYPES.get(tp, "string")}
            if req:
                required.append(p)
        if name == "generate_circuit":
            props["recipe"]["enum"] = list(recipes.RECIPES)
            props["params"]["description"] = "Recipe parameters, see list_recipes (defaults apply when omitted)."
            props["circuits"] = {"type": "array", "description": "Several circuits in one proposal",
                                 "items": {"type": "object", "properties": {
                                     "recipe": {"type": "string", "enum": list(recipes.RECIPES)},
                                     "params": {"type": "object"}}, "required": ["recipe"]}}
        if name == "generate_from_functions":
            props["codes"]["items"] = {"type": "string"}
            props["groups"] = {"type": "array", "description": "Internal: resolved from location / codes; do not fill it",
                               "items": {"type": "object"}}
        schema = {"type": "object", "properties": props}
        if required:
            schema["required"] = required
        desc = t.description + (" [needs human approval]" if t.major else "")
        tools.append({"name": name, "description": desc, "input_schema": schema})
    return tools


def _prompt_hash() -> str:
    from . import prompts

    return integrity.file_digest(prompts.__file__)


_PROMPT_HASH = None


def _provenance(backend, session_id, **extra) -> dict:
    """Lot 0 (E3): which assistant proposed a change. ClaudeBackend / OpenAICompatBackend: model + fingerprint
    of the system prompt; OfflinePlanner: deterministic planner of this engine version."""
    global _PROMPT_HASH
    from .offline import OfflinePlanner

    if _PROMPT_HASH is None:
        _PROMPT_HASH = _prompt_hash()
    offline = isinstance(backend, OfflinePlanner)
    return {"source": "assistant", "backend": type(backend).__name__,
            "model": None if offline else getattr(backend, "model", None),
            "prompt_hash": None if offline else _PROMPT_HASH,
            "planner_version": integrity.engine_version() if offline else None,
            "session_id": session_id, **extra}


class ToolExecutor:
    def __init__(self, pipeline: CommandPipeline, store: Store, session: dict, intent_text: str, turn: dict):
        self.pipeline, self.store, self.session, self.intent, self.turn = pipeline, store, session, intent_text, turn

    @property
    def actor(self):
        return {"kind": "agent", "session_id": self.session["id"], "on_behalf_of_user": self.session.get("user")}

    def _guest_check(self, name, params, scope):
        """A guest: only its shared project(s), only what its role allows. None = go on."""
        allowed, rank = scope["projects"], scope["rank"]
        if name in GUEST_DENIED:
            return _err("FORBIDDEN", f"{name}: not available on a project shared by another organisation (guest access, "
                                     f"role {scope['role']}) — this conversation covers the shared project only")
        if name == "list_projects":
            return {"ok": True, "data": [p for p in self.store.list_projects() if p["id"] in allowed], "errors": [], "warnings": []}
        if name == "open_project":
            return None if params.get("project_id") in allowed else _err("NOT_FOUND", f"no such project: {params.get('project_id')}")
        if self.session.get("project_id") not in allowed:
            return _err("FORBIDDEN", "guest access: open the shared project first (open_project)")
        need = GUEST_NEEDS.get(name, 4 if name in catalog.TOOLS and catalog.TOOLS[name].kind == "mutation" else 0)
        if rank < need:
            return _err("FORBIDDEN", f"{name}: the role « {scope['role']} » of this shared project does not allow it "
                                     "(viewer reads; commenter + annotations; contributor + management; editor + schematic)")
        return None

    def pending_proposals(self) -> list:
        return [p for p in self.turn["open_proposals"] if self._status(p["command_id"]) in ("pending_approval", "proposed")]

    def _status(self, command_id):
        try:
            return self.store.get_command(command_id)["status"]
        except ApiError:
            return None

    def __call__(self, name: str, params: Optional[dict]) -> dict:
        params = dict(params or {})
        step = {"tool": name, "input": params}
        try:
            result = self._dispatch(name, params)
        except (ApiError, QetParseError) as exc:
            err = exc.to_dict() if isinstance(exc, ApiError) else {"code": "VALIDATION_ERROR", "message": str(exc)}
            result = {"ok": False, "data": None, "errors": [err], "warnings": []}
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            # a malformed tool input from the model is reported to it, never aborts the whole turn
            result = _err("VALIDATION_ERROR", f"invalid input for {name}: {exc.__class__.__name__}: {exc}")
        step.update(ok=bool(result.get("ok")), status=result.get("status"), command_id=result.get("command_id"),
                    revision_id=result.get("revision_id"), summary=_summary(name, result))
        self.turn["steps"].append(step)
        return result

    def _dispatch(self, name, params):
        if name in HUMAN_ONLY:
            return _err("FORBIDDEN", f"{name} is a human action: ask the user to use the Apply / Reject / "
                                     "History controls")
        scope = _guest_scope()
        if scope is not None:
            refused = self._guest_check(name, params, scope)
            if refused is not None:
                return refused
        if name == "create_project":
            return self._create_project(params)
        if name in ("import_attachment", "read_attachment"):
            return self._attachment_tool(name, params)
        if name == "search_docs":
            return self._search_docs(params)
        if name == "get_portfolio":
            from .. import manage as G

            return {"ok": True, "data": G.portfolio(self.store), "errors": [], "warnings": []}
        if name in ("get_lifecycles", "get_object_lifecycle", "propose_lifecycle_changes"):
            return self._lifecycle_tool(name, params)
        if name == "get_project_templates":
            from .. import manage as G

            t = params.get("template")
            return {"ok": True, "data": G.get_template(self.store, t) if t else {"templates": G.list_templates(self.store)},
                    "errors": [], "warnings": []}
        if name == "list_projects":
            return {"ok": True, "data": self.store.list_projects(), "errors": [], "warnings": []}
        if name == "open_project":
            pid = params.get("project_id")
            self.store.get_head_revision_id(pid)  # raises NOT_FOUND
            self._set_project(pid)
            return {"ok": True, "data": {"project_id": pid, "title": self.store.project_title(pid)}, "errors": [], "warnings": []}

        pid = self.session.get("project_id")
        if pid is None and name not in PROJECT_FREE_TOOLS:
            return _err("NO_PROJECT", "no current project: call create_project or open_project first")
        if name in ("list_recipes", "list_library_symbols") and pid is None:
            from ..handlers import QUERY_HANDLERS
            from qet_parser.native import new_project as _np

            return {"ok": True, "data": QUERY_HANDLERS[name](_np("scratch"), params), "errors": [], "warnings": []}
        if name in ("get_project_management", "read_project_document", "propose_management_changes",
                    "propose_project_structure"):
            return self._manage_tool(pid or "", "propose_management_changes" if name == "propose_project_structure" else name, params)
        if name in ("get_locations", "propose_location_changes", "identify_scene_functions"):
            return self._warehouse_tool(pid, name, params)
        if name in ("get_annotations", "propose_annotations"):
            return self._annotation_tool(pid, name, params)
        if name == "work_on_annotation":
            from .. import annotations as A

            data = A.start_work(self.store, pid, str(params.get("id") or ""))
            self.turn["annotation_id"] = data["id"]  # the next changes of the turn carry this annotation out
            return {"ok": True, "data": data, "errors": [], "warnings": []}
        if name == "get_manufacturing":
            from .. import manufacturing as F

            loc = params.get("location")
            return {"ok": True, "data": F.compact(self.store, pid, params.get("view") or "overview",
                                                  None if loc is None else str(loc)), "errors": [], "warnings": []}
        if name == "run_drc":
            return self.pipeline.run_drc_tool(pid, params.get("scope"))
        if name == "get_change_history":
            r = self.pipeline.get_change_history(pid, entity_id=params.get("entity_id"))
            if r.get("ok"):  # keep it short for the model
                r["data"] = {"history": [_history_row(h) for h in r["data"]["history"][:30]]}
            return r
        if name == "generate_distribution_from_twin":
            from .. import twin_generation as TG

            # the switchboard's single-line read from the twin -> the pipeline tool generate_distribution
            name, params = "generate_distribution", TG.resolve_distribution(self.store, pid, params)
        if name not in catalog.TOOLS:
            return _err("VALIDATION_ERROR", f"unknown tool: {name}")

        if name == "generate_from_functions" and not params.get("groups"):
            from .. import twin_generation as TG

            params = {**TG.resolve(self.store, pid, params)}  # {location | codes} -> the groups to draw
        is_mutation = catalog.TOOLS[name].kind == "mutation"
        if is_mutation:
            from .. import manage as G

            if G.project_type(self.store, pid) == "manage":
                return _err("NO_SCHEMATIC", "this is a management-only project (EtapX Manage): it has no schematic. "
                                            "Use the management tools, or work on one of its EtapX Schematic sub-projects")
            pending = self.pending_proposals()
            if pending:
                return _err("PROPOSAL_PENDING",
                            f"proposal {pending[0]['command_id']} ({pending[0]['tool']}) awaits the user's approval; "
                            "no further change until it is applied or rejected")
        result = self.pipeline.execute(pid, name, params, actor=self.actor, intent_text=self.intent)
        if is_mutation and result.get("ok"):
            aid = self.turn.get("annotation_id")
            if result.get("status") in ("pending_approval", "proposed"):
                self.turn["proposals"].append(self._proposal(pid, name, params, result))
                if aid:  # applied (or not) by the person: the annotation's history says so (Assistant.decide)
                    self.turn["proposals"][-1]["annotation_id"] = aid
                self.turn["open_proposals"].append(self.turn["proposals"][-1])
            elif result.get("status") == "committed":
                self.turn["committed"].append(result.get("revision_id"))
                if aid:  # a minor change, committed at once: recorded on the annotation now
                    from .. import annotations as A

                    A.record_ai_change(self.store, aid, _change_text(name, params, result.get("data")),
                                       result.get("revision_id"), True, self.session.get("id", ""))
        return result

    # ---- EtapX Manage

    def _manage_tool(self, pid, name, params):
        from .. import manage as G

        if name == "get_project_management":
            return {"ok": True, "data": G.snapshot(self.store, pid), "errors": [], "warnings": []}
        if name == "read_project_document":
            doc = G.get_document(self.store, str(params.get("document_id") or ""), with_data=True)
            if doc["project_id"] != pid:
                return _err("NOT_FOUND", "no such document in the current project")
            text = doc.get("text") or ""
            if not text:
                return _err("NO_TEXT", f"« {doc['name']} » ({doc['kind']}) has no readable text here: ask the person to "
                                       "click « Analyser » on this document in EtapX Manage (it is then joined to the message)")
            from .attachments import MAX_TEXT_CHARS

            off = params.get("offset") or 0
            if not isinstance(off, int) or off < 0:
                return _err("VALIDATION_ERROR", "offset must be a positive integer")
            chunk = text[off:off + MAX_TEXT_CHARS]
            return {"ok": True, "data": {"name": doc["name"], "offset": off, "total": len(text), "text": chunk,
                                         "next_offset": off + len(chunk) if off + len(chunk) < len(text) else None},
                    "errors": [], "warnings": []}
        # propose_management_changes: validated now, applied only by the person (Assistant.decide)
        actions = params.get("actions")
        checked = G.validate_actions(self.store, pid, actions)
        import uuid as _uuid

        prop = {"project_id": pid, "command_id": f"mgp_{_uuid.uuid4().hex[:12]}", "revision_id": None,
                "tool": "propose_management_changes", "kind": "manage", "params": {"actions": actions},
                "status": "pending_approval",
                "summary": params.get("summary") or f"{len(checked)} modification(s) de la gestion du projet",
                "summary_en": params.get("summary") or f"{len(checked)} project management change(s)",
                "notes": [c["fr"] for c in checked], "notes_en": [c["en"] for c in checked],
                "errors": [], "warnings": [], "previews": []}
        self.turn["proposals"].append(prop)
        return {"ok": True, "status": "pending_approval", "command_id": prop["command_id"],
                "data": {"summary": prop["summary"], "changes": prop["notes"],
                         "next": "the person reviews the proposal and clicks Apply or Reject in EtapX Manage"},
                "errors": [], "warnings": []}

    # ---- object lifecycles (EtapX Manage)

    def _lifecycle_tool(self, name, params):
        from .. import lifecycle as LC

        if name == "get_lifecycles":
            return {"ok": True, "data": LC.compact(self.store), "errors": [], "warnings": []}
        if name == "get_object_lifecycle":
            return {"ok": True, "data": LC.transitions_of(self.store, str(params.get("ref") or "")), "errors": [], "warnings": []}
        actions = params.get("actions")
        checked = LC.validate_ai_actions(self.store, actions)
        import uuid as _uuid

        prop = {"project_id": self.session.get("project_id") or "", "command_id": f"lcp_{_uuid.uuid4().hex[:12]}",
                "revision_id": None, "tool": "propose_lifecycle_changes", "kind": "lifecycle", "params": {"actions": actions},
                "status": "pending_approval",
                "summary": params.get("summary") or f"{len(checked)} modification(s) de cycle de vie",
                "summary_en": params.get("summary") or f"{len(checked)} lifecycle change(s)",
                "notes": [c["fr"] for c in checked], "notes_en": [c["en"] for c in checked],
                "errors": [], "warnings": [], "previews": []}
        self.turn["proposals"].append(prop)
        return {"ok": True, "status": "pending_approval", "command_id": prop["command_id"],
                "data": {"summary": prop["summary"], "changes": prop["notes"],
                         "next": "the person reviews the proposal and clicks Apply or Reject"}, "errors": [], "warnings": []}

    # ---- EtapX Model

    def _warehouse_tool(self, pid, name, params):
        from .. import warehouse as W

        if name == "get_locations":
            return {"ok": True, "data": W.compact(self.store, pid), "errors": [], "warnings": []}
        if name == "identify_scene_functions":
            from .. import scene_identify as SI

            p = SI.identify(self.store, pid, params.get("lang") or "fr")
            keep = ("key", "kind", "code", "label", "status", "origin", "reference_id", "location", "functions",
                    "components", "justification")
            items = [{**{k: it.get(k) for k in keep}, "object": (it.get("object") or {}).get("name"),
                      "candidates": [{"id": c["id"], "name": c["name"], "score": c["score"], "why": c["why"]}
                                     for c in it["candidates"]]} for it in p["items"]]
            return {"ok": True, "data": {"scene": p["scene"], "items": items, "unrecognized": p["unrecognized"][:50],
                                         "counts": p["counts"], "threshold": p["threshold"]}, "errors": [], "warnings": []}
        actions = params.get("actions")
        checked = W.validate_actions(self.store, pid, actions)
        import uuid as _uuid

        prop = {"project_id": pid, "command_id": f"whp_{_uuid.uuid4().hex[:12]}", "revision_id": None,
                "tool": "propose_location_changes", "kind": "warehouse", "params": {"actions": actions},
                "status": "pending_approval",
                "summary": params.get("summary") or f"{len(checked)} modification(s) des fonctions / localisations",
                "summary_en": params.get("summary") or f"{len(checked)} function / location change(s)",
                "notes": [c["fr"] for c in checked], "notes_en": [c["en"] for c in checked],
                "errors": [], "warnings": [], "previews": []}
        self.turn["proposals"].append(prop)
        return {"ok": True, "status": "pending_approval", "command_id": prop["command_id"],
                "data": {"summary": prop["summary"], "changes": prop["notes"],
                         "next": "the person reviews the proposal and clicks Apply or Reject in EtapX Model"},
                "errors": [], "warnings": []}

    # ---- annotations on any object

    def _annotation_tool(self, pid, name, params):
        from .. import annotations as A

        if name == "get_annotations":
            return {"ok": True, "data": A.compact(self.store, pid, params), "errors": [], "warnings": []}
        actions = params.get("actions")
        checked = A.validate_ai_actions(self.store, pid, actions)
        import uuid as _uuid

        prop = {"project_id": pid, "command_id": f"anp_{_uuid.uuid4().hex[:12]}", "revision_id": None,
                "tool": "propose_annotations", "kind": "annotations", "params": {"actions": actions},
                "status": "pending_approval",
                "summary": params.get("summary") or f"{len(checked)} annotation(s) proposée(s)",
                "summary_en": params.get("summary") or f"{len(checked)} annotation(s) proposed",
                "notes": [c["fr"] for c in checked], "notes_en": [c["en"] for c in checked],
                "errors": [], "warnings": [], "previews": []}
        self.turn["proposals"].append(prop)
        return {"ok": True, "status": "pending_approval", "command_id": prop["command_id"],
                "data": {"summary": prop["summary"], "changes": prop["notes"],
                         "next": "the person reviews the proposal and clicks Apply or Reject"},
                "errors": [], "warnings": []}

    # ---- documentation

    def _search_docs(self, params):
        from .. import docs as D

        try:
            limit = max(1, min(int(params.get("limit") or 4), 20))
        except (TypeError, ValueError):
            limit = 4
        lang = params.get("lang") if isinstance(params.get("lang"), str) else "fr"
        hits = D.search(str(params.get("query") or ""), lang or "fr", limit)
        refs = self.turn.setdefault("doc_refs", [])
        for h in [h for h in hits if h["score"] >= 0.4 * hits[0]["score"]][:3]:  # sources shown under the reply
            ref = {k: h[k] for k in ("doc_id", "doc_title", "heading", "anchor")}
            if ref not in refs:
                refs.append(ref)
        return {"ok": True, "data": [{k: h[k] for k in ("doc_id", "doc_title", "heading", "anchor", "text")} for h in hits],
                "errors": [], "warnings": []}

    # ---- attachments

    def load_attachment(self, attachment_id: str) -> tuple:
        """-> (metadata, bytes) of an attachment of THIS session (cached for the turn)."""
        cache = self.turn.setdefault("_att_cache", {})
        if attachment_id not in cache:
            att = self.store.get_assistant_attachment(attachment_id, with_data=True)
            if att["session_id"] != self.session["id"]:
                raise ApiError("NOT_FOUND", f"no such attachment in this conversation: {attachment_id}")
            cache[attachment_id] = (att, att.pop("data"))
        return cache[attachment_id]

    def _attachment_tool(self, name, params):
        att, data = self.load_attachment(str(params.get("attachment_id") or ""))
        if name == "read_attachment":
            from .attachments import MAX_TEXT_CHARS

            text = att.get("text") or ""
            off = params.get("offset") or 0
            if not isinstance(off, int) or off < 0:
                return _err("VALIDATION_ERROR", "offset must be a positive integer")
            chunk = text[off:off + MAX_TEXT_CHARS]
            return {"ok": True, "data": {"name": att["name"], "offset": off, "total": len(text), "text": chunk,
                                         "next_offset": off + len(chunk) if off + len(chunk) < len(text) else None},
                    "errors": [], "warnings": []}
        if att["kind"] != "qet":
            return _err("VALIDATION_ERROR", f"{att['name']} is not a .qet project")
        from qet_parser.parser import parse_bytes

        project = parse_bytes(data)
        title = (params.get("title") or project.title or att["name"].rsplit(".", 1)[0]).strip()
        pid = self.store.create_project(title, project)
        cmd = self.store.insert_command(pid, self.actor, self.intent, "import_attachment",
                                        {"attachment_id": att["id"], "name": att["name"]}, None, status="committed")
        self.store.attach_command_to_revision(self.store.get_head_revision_id(pid), cmd)
        self._set_project(pid)
        self.turn["committed"].append(self.store.get_head_revision_id(pid))
        return {"ok": True, "status": "committed", "command_id": cmd, "revision_id": self.store.get_head_revision_id(pid),
                "data": {"project_id": pid, "title": title, "folios": len(project.diagrams),
                         "summary": f"projet « {title} » importé ({len(project.diagrams)} folio(s))"},
                "errors": [], "warnings": []}

    def _create_project(self, params):
        title = params.get("title")
        props = {"client": params["client"]} if params.get("client") else None
        project = new_project(title if isinstance(title, str) else "", author=params.get("author") or "",
                              properties=props)
        pid = self.store.create_project(project.title, project)
        cmd = self.store.insert_command(pid, self.actor, self.intent, "create_project", params, None, status="committed")
        self.store.attach_command_to_revision(self.store.get_head_revision_id(pid), cmd)
        self._set_project(pid)
        self.turn["committed"].append(self.store.get_head_revision_id(pid))
        return {"ok": True, "status": "committed", "command_id": cmd,
                "revision_id": self.store.get_head_revision_id(pid),
                "data": {"project_id": pid, "title": project.title, "folios": []}, "errors": [], "warnings": []}

    def _set_project(self, pid):
        self.session["project_id"] = pid
        self.store.set_assistant_session_project(self.session["id"], pid)
        self.turn["project_id"] = pid

    def _proposal(self, pid, name, params, result):
        rev = self.store.get_pending_revision_for_command(result["command_id"])
        data = result.get("data") or {}
        folios = [f["id"] for f in data.get("folios", [])] if isinstance(data, dict) else []
        if not folios and isinstance(data, dict) and data.get("target_id"):
            folios = [data["target_id"]]  # merge_diagrams: preview the merged folio
        if not folios and rev is not None:
            try:
                folios = [d.id for d in self.store.load_project(pid, rev["id"]).diagrams][:1]
            except ApiError:
                folios = []
        rev_id = rev["id"] if rev else None
        return {
            "project_id": pid,
            "command_id": result["command_id"],
            "revision_id": rev_id,
            "tool": name,
            "params": params,
            "status": result.get("status"),
            "summary": (data.get("summary") if isinstance(data, dict) else None) or _summary(name, result),
            "notes": data.get("notes", []) if isinstance(data, dict) else [],
            # English versions (the card shows them when the UI is not French)
            "summary_en": (data.get("summary_en") if isinstance(data, dict) else None) or _summary_en(name, data),
            "notes_en": (data.get("notes_en") or data.get("notes", [])) if isinstance(data, dict) else [],
            "errors": result.get("errors", []),
            "warnings": result.get("warnings", []),
            "previews": [{"diagram_id": f, "title": _folio_title(data, f),
                          "url": f"/projects/{pid}/export?format=svg&diagram_id={f}&revision_id={rev_id}"}
                         for f in folios] if rev_id else [],
        }


def _folio_title(data, fid):
    for f in (data.get("folios", []) if isinstance(data, dict) else []):
        if f["id"] == fid:
            return f["title"]
    return f"Folio {fid}"


def _err(code, message):
    return {"ok": False, "data": None, "errors": [{"code": code, "message": message}], "warnings": []}


def _summary(name, result) -> str:
    if not result.get("ok"):
        e = (result.get("errors") or [{}])[0]
        return f"{e.get('code', 'ERROR')}: {e.get('message', '')}"
    data = result.get("data")
    if isinstance(data, dict) and data.get("summary"):
        return data["summary"]
    if isinstance(data, list):
        return f"{len(data)} résultat(s)"
    if isinstance(data, dict) and "findings" in data:
        return f"{len(data['findings'])} anomalie(s)"
    return result.get("status") or "ok"


def compact(result: dict) -> str:
    text = json.dumps(result, ensure_ascii=False, default=str)
    if len(text) > RESULT_CHARS:
        text = text[:RESULT_CHARS] + f'... [truncated, {len(text)} chars; narrow the query]'
    return text


# --------------------------------------------------------------- backends


def expand_attachments(messages: list, fmt: str, load: Optional[Callable]) -> list:
    """Replace neutral {"type": "attachment", "id"} blocks by provider blocks
    (history keeps only the ids; bytes are loaded at request time)."""
    from .attachments import to_anthropic, to_openai

    conv = to_anthropic if fmt == "anthropic" else to_openai
    out = []
    for m in messages:
        c = m.get("content")
        if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "attachment" for b in c):
            blocks = []
            for b in c:
                if isinstance(b, dict) and b.get("type") == "attachment":
                    try:
                        att, data = load(b["id"]) if load else (None, None)
                    except ApiError:
                        att = None
                    blocks.extend(conv(att, data) if att else [{"type": "text", "text": f"[pièce jointe {b['id']} indisponible]"}])
                else:
                    blocks.append(b)
            m = {**m, "content": blocks}
        out.append(m)
    return out


class ClaudeBackend:
    """Anthropic Messages API tool-use loop, stdlib only (urllib).

    Configuration (environment):
      ANTHROPIC_API_KEY      required
      ELECTRA_LLM_MODEL      default claude-sonnet-5-5
      ELECTRA_LLM_BASE_URL   default https://api.anthropic.com (tests point it at a fake server)
    """

    name = "claude"
    history_role = "llm"  # Anthropic-format messages in assistant_messages

    def __init__(self, api_key: str, model: Optional[str] = None, base_url: Optional[str] = None,
                 max_tokens: int = 4096, timeout: float = 120.0):
        # tolerate the usual copy/paste accidents: spaces, newline, quotes kept by `set VAR="..."` on Windows
        self.api_key = (api_key or "").strip().strip('"').strip("'").strip()
        self.max_tokens, self.timeout = max_tokens, timeout
        self.model = model or os.environ.get("ELECTRA_LLM_MODEL") or "claude-sonnet-5-5"
        self.base_url = (base_url or os.environ.get("ELECTRA_LLM_BASE_URL") or "https://api.anthropic.com").rstrip("/")

    def _post(self, payload: dict) -> dict:
        req = urllib.request.Request(
            self.base_url + "/v1/messages", data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"content-type": "application/json", "x-api-key": self.api_key,
                     "anthropic-version": "2023-06-01"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:500]
            if exc.code == 401:
                raise LlmError(
                    "clé API refusée (HTTP 401 invalid x-api-key). Vérifiez ANTHROPIC_API_KEY : clé complète "
                    "« sk-ant-... » créée dans la Claude Console (console.anthropic.com > API Keys), non révoquée, "
                    "sans guillemets ni espaces, définie dans le terminal AVANT de lancer « serve » "
                    "(ou relancez avec --assistant offline)") from exc
            if exc.code == 403:
                raise LlmError(f"accès refusé (HTTP 403) : clé sans droit sur le modèle {self.model} ou organisation "
                               f"sans crédit API. Détail : {body}") from exc
            if exc.code == 404:
                raise LlmError(f"modèle introuvable (HTTP 404) : '{self.model}'. Définissez ELECTRA_LLM_MODEL. "
                               f"Détail : {body}") from exc
            raise LlmError(f"LLM API HTTP {exc.code}: {body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LlmError(f"LLM API unreachable: {exc}") from exc

    def run(self, history: list, user_text: str, execute: Callable, context: str) -> tuple:
        """-> (reply_text, new_messages). history/new_messages are Anthropic-format messages."""
        messages = list(history) + [{"role": "user", "content": user_text}]
        new = [messages[-1]]
        tools = tool_definitions()
        reply = ""
        for _ in range(MAX_STEPS):
            resp = self._post({"model": self.model, "max_tokens": self.max_tokens,
                               "system": SYSTEM_PROMPT + "\n\nContexte courant : " + context,
                               "tools": tools,
                               "messages": expand_attachments(messages, "anthropic", getattr(execute, "load_attachment", None))})
            content = resp.get("content", [])
            msg = {"role": "assistant", "content": content}
            messages.append(msg)
            new.append(msg)
            texts = [b.get("text", "") for b in content if b.get("type") == "text"]
            if texts:
                reply = "\n".join(t for t in texts if t)
            if resp.get("stop_reason") != "tool_use":
                break
            results = []
            for block in content:
                if block.get("type") != "tool_use":
                    continue
                out = execute(block["name"], block.get("input") or {})
                results.append({"type": "tool_result", "tool_use_id": block["id"], "content": compact(out),
                                "is_error": not out.get("ok")})
            msg = {"role": "user", "content": results}
            messages.append(msg)
            new.append(msg)
        else:
            reply = (reply + "\n\n" if reply else "") + _L.msg("max_steps", getattr(execute, "reply_lang", "fr"))
            # keep user/assistant alternation valid for the next turn
            msg = {"role": "assistant", "content": [{"type": "text", "text": reply}]}
            messages.append(msg)
            new.append(msg)
        return reply, new


class LlmError(Exception):
    pass


def openai_tools() -> list:
    """Same catalog, OpenAI function-calling shape (what LiteLLM expects)."""
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                              "parameters": t["input_schema"]}} for t in tool_definitions()]


class OpenAICompatBackend:
    """Chat Completions tool-calling loop against an OpenAI-compatible gateway
    -- a LiteLLM proxy -- stdlib only. Same guardrails as ClaudeBackend: the
    loop only ever calls ToolExecutor, which only ever calls the pipeline."""

    name = "litellm"
    history_role = "llm_openai"

    def __init__(self, base_url: str, token: Optional[str], model: str, max_tokens: int = 4096, timeout: float = 180.0):
        from .settings import clean_key, litellm_endpoint

        self.base_url, self.model, self.max_tokens, self.timeout = base_url, model, max_tokens, timeout
        self.token = clean_key(token) or None
        self.endpoint = litellm_endpoint(base_url, "/chat/completions")

    def _post(self, payload: dict) -> dict:
        headers = {"content-type": "application/json"}
        if self.token:
            headers["authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(self.endpoint, data=json.dumps(payload).encode("utf-8"), method="POST", headers=headers)
        from .settings import _proxy_block, http_open

        try:
            with http_open(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            if exc.code in (403, 407, 502, 503) and _proxy_block(exc):
                raise LlmError(f"LiteLLM : requête bloquée par un proxy ou filtre web (HTTP {exc.code}, page HTML reçue) : "
                               "vérifiez HTTPS_PROXY / NO_PROXY ou la connexion VPN") from exc
            if exc.code == 401:
                raise LlmError("jeton LiteLLM refusé (HTTP 401) : vérifiez le jeton dans Assistant IA > Réglages") from exc
            if exc.code == 429 and "no deployments available" in body.lower():
                raise LlmError(f"LiteLLM n'a aucun déploiement en état pour le modèle « {self.model} » (HTTP 429, en pause "
                               "après des erreurs du fournisseur) : problème côté proxy LiteLLM, réessayez plus tard "
                               "ou choisissez un autre modèle dans Assistant IA > Réglages") from exc
            if _proxy_block(exc):  # an HTML page, not LiteLLM's JSON: never paste markup into the chat
                raise LlmError(f"LiteLLM HTTP {exc.code} (page HTML au lieu de la réponse JSON) pour le modèle « {self.model} » : "
                               "le fournisseur derrière ce modèle est injoignable ou mal configuré côté LiteLLM ; "
                               "essayez un autre modèle ou prévenez l'administrateur du proxy") from exc
            if exc.code in (400, 404) and "model" in body.lower():
                raise LlmError(f"modèle « {self.model} » refusé par LiteLLM (HTTP {exc.code}). Détail : {body}") from exc
            raise LlmError(f"LiteLLM HTTP {exc.code}: {body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LlmError(f"LiteLLM injoignable : {exc}") from exc

    def run(self, history: list, user_text: str, execute: Callable, context: str) -> tuple:
        system = {"role": "system", "content": SYSTEM_PROMPT + "\n\nContexte courant : " + context}
        user = {"role": "user", "content": user_text}
        messages = [system] + list(history) + [user]
        new = [user]
        tools = openai_tools()
        reply = ""
        for _ in range(MAX_STEPS):
            resp = self._post({"model": self.model, "max_tokens": self.max_tokens,
                               "messages": expand_attachments(messages, "openai", getattr(execute, "load_attachment", None)),
                               "tools": tools, "tool_choice": "auto"})
            choice = (resp.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            calls = msg.get("tool_calls") or []
            out = {"role": "assistant", "content": msg.get("content") or (None if calls else "")}
            if calls:
                out["tool_calls"] = [{"id": c.get("id"), "type": "function",
                                      "function": {"name": c["function"]["name"],
                                                   "arguments": c["function"].get("arguments") or "{}"}} for c in calls]
            messages.append(out)
            new.append(out)
            if out["content"]:
                reply = out["content"]
            if not calls:
                break
            for c in out["tool_calls"]:
                try:
                    args = json.loads(c["function"]["arguments"] or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments must be a JSON object")
                    result = execute(c["function"]["name"], args)
                except ValueError as exc:
                    result = {"ok": False, "errors": [{"code": "VALIDATION_ERROR",
                                                       "message": f"invalid JSON arguments: {exc}"}]}
                tmsg = {"role": "tool", "tool_call_id": c["id"], "content": compact(result)}
                messages.append(tmsg)
                new.append(tmsg)
        else:
            reply = (reply + "\n\n" if reply else "") + _L.msg("max_steps", getattr(execute, "reply_lang", "fr"))
            out = {"role": "assistant", "content": reply}
            messages.append(out)
            new.append(out)
        return reply, new


def make_backend(kind: Optional[str] = None):
    """kind: 'claude' | 'offline' | None (from settings.py: UI settings, then
    environment; auto = Claude when an API key is available)."""
    from . import settings
    from .offline import OfflinePlanner

    conf = settings.effective()
    kind = (kind or conf["backend"] or "auto").lower()
    key, lite = conf["api_key"], conf["litellm"]
    lite_ready = bool(lite["url"] and lite["model"])
    if kind == "auto":
        kind = "claude" if key else "litellm" if lite_ready else "offline"
    if kind == "offline":
        return OfflinePlanner()
    if kind == "litellm":
        if not lite_ready:
            raise LlmError("moteur LiteLLM choisi mais URL ou modèle non configuré (Assistant IA > Réglages)")
        return OpenAICompatBackend(lite["url"], lite["token"], lite["model"])
    if not key:
        raise LlmError("backend 'claude' chosen but no Anthropic API key is configured "
                       "(Assistant IA > Réglages, or ANTHROPIC_API_KEY)")
    return ClaudeBackend(key, model=conf["model"])


# -------------------------------------------------------------- assistant


class Assistant:
    def __init__(self, store: Store, pipeline: Optional[CommandPipeline] = None, backend=None):
        self.store = store
        self.pipeline = pipeline or CommandPipeline(store)
        self._fixed_backend = backend is not None  # tests inject a backend: never replace it
        try:
            self.backend = backend or make_backend()
        except LlmError:
            from .offline import OfflinePlanner

            self.backend = OfflinePlanner()

    def reconfigure(self) -> dict:
        """Rebuild the backend after the settings changed (UI). Open
        sessions keep their history; the next turn uses the new backend."""
        warning = None
        if not self._fixed_backend:
            try:
                self.backend = make_backend()
            except LlmError as exc:  # e.g. LiteLLM chosen but not complete yet: stay usable, say why
                from .offline import OfflinePlanner

                self.backend, warning = OfflinePlanner(), str(exc)
        out = self.status()
        if warning:
            out["warning"] = warning
        return out

    def status(self) -> dict:
        b = self.backend
        from . import settings

        view = settings.public_view()
        return {"backend": b.name, "model": getattr(b, "model", None),
                "key_configured": view["key_configured"], "key_source": view["key_source"],
                "whisper_configured": view["whisper"]["configured"], "litellm_configured": view["litellm"]["configured"],
                "recipes": [{"id": r["id"], "name": r["name"]} for r in recipes.describe()]}

    def open_session(self, project_id: Optional[str] = None, user: Optional[str] = None) -> dict:
        if project_id:
            self.store.get_head_revision_id(project_id)
        sid = self.store.create_assistant_session(project_id, user, self.backend.name)
        return self.store.get_assistant_session(sid)

    def transcript(self, session_id: str) -> list:
        """UI view: one entry per user message / assistant turn."""
        return [m for m in self.store.get_assistant_messages(session_id) if m["role"] in ("user_text", "turn", "event")]

    def add_attachment(self, session_id: str, name: str, mime: str, data: bytes) -> dict:
        from . import attachments as A

        self.store.get_assistant_session(session_id)  # NOT_FOUND
        name = A.safe_name(name)
        try:
            kind, mime = A.classify(name, mime)
            A.check(kind, len(data))
            text = A.extract_text(kind, data)
        except A.AttachmentError as exc:
            raise ApiError("VALIDATION_ERROR", str(exc)) from None
        except Exception as exc:  # e.g. an invalid .qet: report, never crash the upload
            raise ApiError("VALIDATION_ERROR", f"fichier illisible : {exc}") from None
        return A.public(self.store.add_assistant_attachment(session_id, name, mime, kind, data, text))

    def send(self, session_id: str, text: str, attachments: Optional[list] = None,
             ui_lang: Optional[str] = None, origin: Optional[str] = None, module: Optional[str] = None) -> dict:
        """ui_lang: the UI language (fr/en/de/es/it); origin="ui" when the text comes from a
        button (dashboard, suggestion chip) rather than typed or dictated by the person."""
        from . import attachments as A
        from . import lang as L

        session = self.store.get_assistant_session(session_id)
        attachments = attachments or []
        if not isinstance(attachments, list) or len(attachments) > A.MAX_FILES_PER_MESSAGE:
            raise ApiError("VALIDATION_ERROR", f"{A.MAX_FILES_PER_MESSAGE} pièces jointes au maximum par message")
        atts = []
        for aid in attachments:
            att = self.store.get_assistant_attachment(str(aid))
            if att["session_id"] != session_id:
                raise ApiError("NOT_FOUND", f"no such attachment in this conversation: {aid}")
            atts.append(A.public(att))
        files_only = (not isinstance(text, str) or not text.strip()) and bool(atts)
        if files_only:
            text = L.msg("files_only", ui_lang if ui_lang in L.SUPPORTED else "fr")
        if not isinstance(text, str) or not text.strip():
            raise ApiError("VALIDATION_ERROR", "empty message")
        turn = {"steps": [], "proposals": [], "committed": [], "project_id": session.get("project_id"),
                "open_proposals": self._open_proposals(session_id)}
        execute = ToolExecutor(self.pipeline, self.store, session, text.strip(), turn)
        execute.attachments = atts
        ui_lang = ui_lang if ui_lang in L.SUPPORTED else None
        # the language to answer in: the message's own; a button's text follows the UI language
        reply_lang = (ui_lang or "fr") if (origin == "ui" or files_only) else L.resolve(text, ui_lang)
        execute.reply_lang = reply_lang
        user_content = ([{"type": "text", "text": text.strip()}] + [{"type": "attachment", "id": a["id"]} for a in atts]
                        if atts else text.strip())
        role = getattr(self.backend, "history_role", "llm")
        # each backend only replays the history written in its own message format
        history = [m["content"] for m in self.store.get_assistant_messages(session_id) if m["role"] == role]
        try:
            context = self._context(session, module) + _lang_context(ui_lang, origin, reply_lang)
            with integrity.provenance(**_provenance(self.backend, session_id)):  # lot 0 (E3)
                reply, new_messages = self.backend.run(history, user_content, execute, context)
        except LlmError as exc:
            reply, new_messages = L.msg("llm_error", reply_lang, err=exc), []
        self.store.append_assistant_message(session_id, "user_text", {"text": text.strip(), "attachments": atts})
        for m in new_messages:
            self.store.append_assistant_message(session_id, role, m)
        out = {"reply": reply, "backend": self.backend.name, "project_id": session.get("project_id"),
               "steps": turn["steps"], "proposals": turn["proposals"], "committed": turn["committed"],
               "doc_refs": turn.get("doc_refs", [])}
        self.store.append_assistant_message(session_id, "turn", out)
        return out

    def decide(self, session_id: str, command_id: str, approve: bool) -> dict:
        session = self.store.get_assistant_session(session_id)
        props = {p["command_id"]: p for p in self._open_proposals(session_id)}
        if command_id not in props:
            raise ApiError("NOT_FOUND", f"{command_id} is not a proposal of assistant session {session_id}")
        if props[command_id].get("kind") == "manage":
            return self._decide_manage(session, props[command_id], approve)
        if props[command_id].get("kind") == "lifecycle":
            return self._decide_lifecycle(session, props[command_id], approve)
        if props[command_id].get("kind") == "warehouse":
            return self._decide_warehouse(session, props[command_id], approve)
        if props[command_id].get("kind") == "annotations":
            return self._decide_annotations(session, props[command_id], approve)
        cmd = self.store.get_command(command_id)
        pid = cmd["project_id"]
        result = self.pipeline.commit_change(pid, command_id) if approve else self.pipeline.reject_change(pid, command_id)
        prop = props[command_id]
        if prop.get("annotation_id") and result.get("ok"):  # a change made for an annotation (an action)
            from .. import annotations as A

            A.record_ai_change(self.store, prop["annotation_id"], prop.get("summary") or cmd["tool_name"],
                               result.get("revision_id"), approve, session_id)
        event = {"command_id": command_id, "tool": cmd["tool_name"], "approved": approve, "ok": result.get("ok"),
                 "revision_id": result.get("revision_id"), "errors": result.get("errors", [])}
        self.store.append_assistant_message(session_id, "event", event)
        # tell the model what the human decided, so the next turn starts from the truth
        note = (f"[Décision utilisateur] Proposition {command_id} ({cmd['tool_name']}) "
                + ("APPLIQUÉE, révision " + str(result.get("revision_id")) if approve and result.get("ok")
                   else "REJETÉE" if not approve else "NON APPLIQUÉE : " + json.dumps(result.get("errors"), ensure_ascii=False)))
        self._append_llm_user_note(session_id, note)
        return {"result": result, "event": event, "project_id": pid, "session": session["id"]}

    def _decide_manage(self, session, prop, approve: bool) -> dict:
        """A management proposal (EtapX Manage): applied here, once, when the person clicks Apply."""
        from .. import manage as G

        cid, pid = prop["command_id"], prop["project_id"]
        if any(m["role"] == "event" and m["content"].get("command_id") == cid
               for m in self.store.get_assistant_messages(session["id"])):
            raise ApiError("VALIDATION_ERROR", "proposal already decided")
        if approve:
            try:
                applied = G.apply_actions(self.store, pid, prop["params"]["actions"])
                result = {"ok": True, "data": {"applied": applied}, "errors": [], "warnings": []}
            except ApiError as exc:
                result = {"ok": False, "data": None, "errors": [exc.to_dict()], "warnings": []}
        else:
            result = {"ok": True, "data": None, "errors": [], "warnings": []}
        event = {"command_id": cid, "tool": prop["tool"], "kind": "manage", "approved": approve, "ok": result["ok"],
                 "revision_id": None, "errors": result["errors"]}
        self.store.append_assistant_message(session["id"], "event", event)
        note = (f"[Décision utilisateur] Proposition de gestion {cid} "
                + ("APPLIQUÉE" if approve and result["ok"] else "REJETÉE" if not approve
                   else "NON APPLIQUÉE : " + json.dumps(result["errors"], ensure_ascii=False)))
        self._append_llm_user_note(session["id"], note)
        return {"result": result, "event": event, "project_id": pid, "session": session["id"]}

    def _decide_lifecycle(self, session, prop, approve: bool) -> dict:
        """A lifecycle proposal: applied here, once, when the person clicks Apply (checks run again)."""
        from .. import lifecycle as LC

        cid, pid = prop["command_id"], prop.get("project_id") or ""
        if any(m["role"] == "event" and m["content"].get("command_id") == cid
               for m in self.store.get_assistant_messages(session["id"])):
            raise ApiError("VALIDATION_ERROR", "proposal already decided")
        if approve:
            try:
                applied = LC.apply_ai_actions(self.store, prop["params"]["actions"],
                                              actor={"kind": "agent", "approved_by": "user", "name": "etap AI assistant"})
                result = {"ok": True, "data": {"applied": applied}, "errors": [], "warnings": []}
            except ApiError as exc:
                result = {"ok": False, "data": None, "errors": [exc.to_dict()], "warnings": []}
        else:
            result = {"ok": True, "data": None, "errors": [], "warnings": []}
        event = {"command_id": cid, "tool": prop["tool"], "kind": "lifecycle", "approved": approve, "ok": result["ok"],
                 "revision_id": None, "errors": result["errors"]}
        self.store.append_assistant_message(session["id"], "event", event)
        note = (f"[Décision utilisateur] Proposition de cycle de vie {cid} "
                + ("APPLIQUÉE" if approve and result["ok"] else "REJETÉE" if not approve
                   else "NON APPLIQUÉE : " + json.dumps(result["errors"], ensure_ascii=False)))
        self._append_llm_user_note(session["id"], note)
        return {"result": result, "event": event, "project_id": pid, "session": session["id"]}

    def _decide_warehouse(self, session, prop, approve: bool) -> dict:
        """A functions / locations proposal (EtapX Model): applied here, once, when the
        person clicks Apply. Renames of codes in use go through the pipeline (revisions)."""
        from .. import warehouse as W

        cid, pid = prop["command_id"], prop["project_id"]
        if any(m["role"] == "event" and m["content"].get("command_id") == cid
               for m in self.store.get_assistant_messages(session["id"])):
            raise ApiError("VALIDATION_ERROR", "proposal already decided")
        if approve:
            actor = {"kind": "agent", "session_id": session["id"], "on_behalf_of_user": session.get("user"),
                     "approved_by": "user"}
            try:
                with integrity.provenance(**_provenance(self.backend, session["id"], approved_by="user")):
                    applied = W.apply_actions(self.store, self.pipeline, pid, prop["params"]["actions"], actor)
                result = {"ok": True, "data": {"applied": applied}, "errors": [], "warnings": []}
            except ApiError as exc:
                result = {"ok": False, "data": None, "errors": [exc.to_dict()], "warnings": []}
        else:
            result = {"ok": True, "data": None, "errors": [], "warnings": []}
        event = {"command_id": cid, "tool": prop["tool"], "kind": "warehouse", "approved": approve, "ok": result["ok"],
                 "revision_id": None, "errors": result["errors"]}
        self.store.append_assistant_message(session["id"], "event", event)
        note = (f"[Décision utilisateur] Proposition fonctions / localisations {cid} "
                + ("APPLIQUÉE" if approve and result["ok"] else "REJETÉE" if not approve
                   else "NON APPLIQUÉE : " + json.dumps(result["errors"], ensure_ascii=False)))
        self._append_llm_user_note(session["id"], note)
        return {"result": result, "event": event, "project_id": pid, "session": session["id"]}

    def _decide_annotations(self, session, prop, approve: bool) -> dict:
        """An annotations proposal: applied here, once, when the person clicks Apply."""
        from .. import annotations as A

        cid, pid = prop["command_id"], prop["project_id"]
        if any(m["role"] == "event" and m["content"].get("command_id") == cid
               for m in self.store.get_assistant_messages(session["id"])):
            raise ApiError("VALIDATION_ERROR", "proposal already decided")
        if approve:
            try:
                applied = A.apply_ai_actions(self.store, pid, prop["params"]["actions"], {"session_id": session["id"]})
                result = {"ok": True, "data": {"applied": applied}, "errors": [], "warnings": []}
            except ApiError as exc:
                result = {"ok": False, "data": None, "errors": [exc.to_dict()], "warnings": []}
        else:
            result = {"ok": True, "data": None, "errors": [], "warnings": []}
        event = {"command_id": cid, "tool": prop["tool"], "kind": "annotations", "approved": approve, "ok": result["ok"],
                 "revision_id": None, "errors": result["errors"]}
        self.store.append_assistant_message(session["id"], "event", event)
        note = (f"[Décision utilisateur] Proposition d'annotations {cid} "
                + ("APPLIQUÉE" if approve and result["ok"] else "REJETÉE" if not approve
                   else "NON APPLIQUÉE : " + json.dumps(result["errors"], ensure_ascii=False)))
        self._append_llm_user_note(session["id"], note)
        return {"result": result, "event": event, "project_id": pid, "session": session["id"]}

    # ---- helpers

    def _open_proposals(self, session_id):
        out = []
        for m in self.store.get_assistant_messages(session_id):
            if m["role"] == "turn":
                out.extend(m["content"].get("proposals", []))
        return out

    def _append_llm_user_note(self, session_id, note):
        for role in ("llm", "llm_openai"):
            msgs = [m["content"] for m in self.store.get_assistant_messages(session_id) if m["role"] == role]
            if msgs and msgs[-1]["role"] == "assistant":
                self.store.append_assistant_message(session_id, role, {"role": "user", "content": note})
                self.store.append_assistant_message(session_id, role, {"role": "assistant", "content": "Noté."})

    def _context(self, session, module: Optional[str] = None) -> str:
        pid = session.get("project_id")
        where = (" La personne est dans EtapX Manage, sur la fiche de gestion de ce projet : ses questions portent "
                 "d'abord sur la gestion (fiche, planning, tâches, jalons, livrables, versions, documents) ; utilise "
                 "get_project_management et propose_management_changes (add_sub_project pour créer des sous-projets, à "
                 "tous niveaux, avec leurs jalons, tâches et livrables : project = ref ; modèles de structure : "
                 "get_project_templates, save_template pour enregistrer ce projet comme modèle, from_template).") if module == "manage" else ""
        if module == "warehouse":
            where = (" La personne est dans EtapX Model, sur les fonctions (=, à quoi sert un appareil : "
                     "système, fonction) et les localisations (+, où il est monté : "
                     "bâtiment, salle, armoire) de ce projet. Les deux sont indépendantes (IEC 81346) : une armoire est "
                     "toujours une localisation. Utilise get_locations, puis propose_location_changes pour créer, "
                     "modifier ou supprimer (rien n'est appliqué sans son accord). Pour identifier les fonctions et "
                     "localisations à partir de la scène 3D : identify_scene_functions, puis propose_location_changes "
                     "avec {op: 'identify', keys}. Pour dessiner les schémas des fonctions identifiées (« génère les schémas de "
                     "+TGBT-A ») : generate_from_functions {location} ou {codes} — une seule proposition, validée par la "
                     "personne. Le schéma de distribution (unifilaire) d'un tableau se dessine AVANT, depuis le jumeau : "
                     "generate_distribution_from_twin {location} ; les schémas de câblage reprennent ses désignations "
                     "(Q11 sur l'unifilaire = Q11 sur le folio de câblage). Les fonctions sans fonction de référence ou sans schéma sont signalées. La scène 3D est celle associée au "
                     "projet : ne demande pas de fichier GLB. Ne mentionne jamais le nom d'un autre logiciel.")
        if module == "manufacturing":
            where = (" La personne est dans EtapX Manufacturing, qui prépare la fabrication des armoires de ce projet : "
                     "nomenclature de fabrication, liste de câblage (embouts, longueurs), étiquettes et ordres de "
                     "fabrication, regroupés par localisation (+). Utilise get_manufacturing (view overview, bom, wiring, "
                     "labels ou orders, location pour une armoire). Ces vues sont en lecture seule : une correction "
                     "(référence manquante, fil sans numéro ou sans section) se fait dans le schéma, avec les outils de "
                     "EtapX Schematic, et passe par une proposition que la personne applique. Ne mentionne jamais le nom "
                     "d'un autre logiciel.")
        if module == "insight":
            where = (" La personne est dans EtapX 3DInsight : elle visite une maquette 3D (GLB) associée à ce projet "
                     "(implantation, armoires, machines) ; ses questions portent sur les appareils, folios et schémas du "
                     "projet qui correspondent aux objets de la maquette. La maquette est déjà chargée : ne demande pas de "
                     "fichier GLB. Ne mentionne jamais le nom d'un autre logiciel.")
        if module == "manage_portfolio" and _guest_scope() is not None:
            module = "manage"  # a guest: never the organisation's portfolio
        if module == "manage_portfolio":
            from .. import manage as G

            where = (" La personne est sur le TABLEAU DE BORD de EtapX Manage (tous les projets) : ses questions portent "
                     "sur l'ensemble des projets (avancement, retards, échéances, priorités, charge). Utilise get_portfolio ; "
                     "pour agir sur un projet, open_project puis get_project_management / propose_management_changes. "
                     "Pour créer une structure complète (projet, sous-projets à tous niveaux, jalons, tâches, livrables), "
                     "une seule proposition propose_management_changes avec add_project / add_sub_project (ref, parent) "
                     "puis les actions avec project = ref. Modèles de structure : get_project_templates, puis "
                     "from_template (créer un projet depuis un modèle), save_template, update_template, delete_template. "
                     "Portefeuille : " + G.portfolio_line(self.store) + ".")
        if not pid:
            return "aucun projet ouvert." + where
        r = self.pipeline.execute(pid, "get_project", {})
        d = r.get("data") or {}
        folios = ", ".join(f"{f.get('id')}:{f.get('title')}" for f in d.get("diagrams", []))
        out = (f"projet {pid} « {d.get('title')} », {d.get('device_count', 0)} symboles, "
               f"{d.get('conductor_count', 0)} conducteurs, folios [{folios}].")
        try:
            from .. import manage as G

            out += " Gestion (EtapX Manage) : " + G.summary_line(self.store, pid) + "."
        except ApiError:
            pass
        return out + where


def _lang_context(ui_lang, origin, reply_lang) -> str:
    from . import lang as L

    ui = L.NAMES.get(ui_lang or "fr")
    if origin == "ui":
        return (f" Langue de l'interface : {ui}. Ce message vient d'un bouton de l'interface : "
                f"réponds en {L.NAMES.get(reply_lang)}.")
    return (f" Langue de l'interface : {ui}. Réponds dans la langue du message de la personne "
            f"(détection automatique : {L.NAMES.get(reply_lang)} ; en cas de doute, la langue du message prime).")


def _history_row(h: dict) -> dict:
    """One revision, summarised: who, what (tool + intent), how much changed."""
    import json as _json
    from collections import Counter as _Counter

    cmd = h.get("command") or {}
    try:
        actor = _json.loads(cmd.get("actor_json") or "{}")
    except ValueError:
        actor = {}
    ops = _Counter((op.get("op"), op.get("entity")) for op in (h.get("diff") or []))
    return {"revision_id": h["revision_id"], "status": h["status"], "created_at": h["created_at"],
            "tool": cmd.get("tool_name"), "actor": actor.get("kind") or ("import" if not cmd else "user"),
            "intent": (cmd.get("intent_text") or "")[:160],
            "changes": [{"op": o, "entity": e, "count": n} for (o, e), n in sorted(ops.items(), key=lambda x: -x[1])],
            "renames": [f"{op['before'].get('designation')}→{op['after'].get('designation')}" for op in (h.get("diff") or [])
                        if op.get("entity") == "Reference" and isinstance(op.get("before"), dict)
                        and isinstance(op.get("after"), dict)][:5]}


def _summary_en(name, data):
    """English summary of a proposal whose tool gives none (merge, bulk edits...)."""
    if not isinstance(data, dict):
        return None
    if name == "merge_diagrams" and data.get("target_id"):
        sh = data.get("shared_supply") or {}
        return (f"Folios merged onto folio {data['target_id']} ({(data.get('cols') or {}).get('after')} columns); "
                f"{len(sh.get('removed_supplies', []))} duplicate supply(ies) replaced by a shared supply")
    return None
