"""EtapX Admin: customer environments, users and roles, project placement, audit log.

Everything lives in the database (no state in memory): the target is a multi-user cloud
service where several server instances share one database.

Objects
    environment  a customer (or internal / demo / test) environment: code, name, kind,
                 status, settings (language, units, standard, designation, data region,
                 contact, enabled modules, AI allowed). Projects are placed in one.
    user         a person (e-mail = identity), active or disabled, with memberships:
                 [{env_id, role}] -- one role per environment.
    role         created by the organisation (admin_roles): an ID chosen at creation and never
                 changed afterwards (memberships point to it), a name in every language of the
                 application (names: {fr, en, de, es, it, ja, zh}), a description, rights per module
                 (none = no access / read / write / admin) + annotations. Five starting roles are seeded once
                 (admin, lead, engineer, reviewer, viewer); all but "admin" can be renamed, changed or
                 deleted. "admin" is the system role: full rights, never deleted (last-admin rule).
    audit        every administrative change: who, when, what, before -> after.

Rules (deterministic, enforced here, not in the UI)
    - environment codes and user e-mails are unique (case-insensitive);
    - an environment holding projects or members cannot be deleted (archive it instead);
    - an environment keeps at least one active administrator while it has active members;
    - role IDs are unique and immutable; names are unique per language (case-insensitive);
      a role given to someone cannot be deleted;
    - a project is placed from EtapX Manage, optionally with all its sub-projects (every level);
    - optimistic concurrency: a write may carry the `version` it was based on; a different
      current version answers CONCURRENT_MODIFICATION (two administrators, two tabs).

Not yet (lot 2 / 3): sign-in (IdP / SSO) -- until then the roles are declared, not
enforced, and the actor of the audit log is the identity entered in the title bar.
"""

from __future__ import annotations

import json
import re
import secrets
import time
from typing import Optional

from . import errors as E
from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin_environments (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'client',
    status TEXT NOT NULL DEFAULT 'active',
    settings_json TEXT NOT NULL DEFAULT '{}',
    version INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS admin_environments_code ON admin_environments(code COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS admin_users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    version INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS admin_users_email ON admin_users(email COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS admin_memberships (
    user_id TEXT NOT NULL,
    env_id TEXT NOT NULL,
    role TEXT NOT NULL,
    PRIMARY KEY (user_id, env_id)
);
CREATE INDEX IF NOT EXISTS admin_memberships_env ON admin_memberships(env_id);
CREATE TABLE IF NOT EXISTS admin_project_env (
    project_id TEXT PRIMARY KEY,
    env_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS admin_project_env_env ON admin_project_env(env_id);
CREATE TABLE IF NOT EXISTS admin_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    actor_json TEXT NOT NULL DEFAULT '{}',
    action TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS admin_audit_target ON admin_audit(target_kind, target_id);
CREATE TABLE IF NOT EXISTS admin_roles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    names_json TEXT NOT NULL DEFAULT '{}',
    description TEXT NOT NULL DEFAULT '',
    rights_json TEXT NOT NULL DEFAULT '{}',
    builtin INTEGER NOT NULL DEFAULT 0,
    position INTEGER NOT NULL DEFAULT 0,
    version INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
"""

KINDS = ("client", "internal", "demo", "test")
ENV_STATUSES = ("active", "suspended", "archived")
USER_STATUSES = ("active", "disabled")
LANGUAGES = ("fr", "en", "de", "es", "it", "ja", "zh")
UNITS = ("metric", "imperial")
STANDARDS = ("iec", "nfpa", "iec_nfpa")
DESIGNATIONS = ("iec81346", "din40719", "free")
REGIONS = ("eu", "us", "apac", "onprem")
MODULES = ("design", "catalog", "warehouse", "insight", "manage", "manufacturing", "trace", "admin")
LEVELS = ("none", "read", "write", "admin")  # "none" = no access (shown "Aucun accès" / "No access")

# rights per module (+ "annotations": annotate any object). Declared until sign-in exists.
RIGHT_KEYS = MODULES + ("annotations",)
SYSTEM_ROLE = "admin"
_ALL = {m: "write" for m in MODULES}
# the starting roles, seeded once in admin_roles (then the organisation's own: renamed, changed, deleted)
ROLES = {
    "admin": {**{m: "admin" for m in MODULES}, "annotations": "admin"},
    "lead": {**_ALL, "admin": "read", "annotations": "admin"},
    "engineer": {**_ALL, "manage": "read", "trace": "read", "admin": "none", "annotations": "write"},
    "reviewer": {**{m: "read" for m in MODULES}, "admin": "none", "annotations": "write"},
    "viewer": {**{m: "read" for m in MODULES}, "admin": "none", "annotations": "read"},
}
ROLE_ORDER = ("admin", "lead", "engineer", "reviewer", "viewer")
# the publication right (user decision 2026-12-08): Yes / No per role, apart from the rights per module -- may publish
# the versions of the model and of the contributions (lot 3). Stored in rights_json under "publish" (true / false);
# a role made before it: the Administrator and the Project lead may publish, the others not. The Administrator always may.
PUBLISH_KEY = "publish"
PUBLISH_DEFAULT = {"admin": True, "lead": True}
# names of the starting roles in every language of the application (then edited by the organisation)
ROLE_NAMES = {
    "admin": {"fr": "Administrateur", "en": "Administrator", "de": "Administrator", "es": "Administrador", "it": "Amministratore", "ja": "管理者", "zh": "管理员"},
    "lead": {"fr": "Responsable de projet", "en": "Project lead", "de": "Projektleiter", "es": "Jefe de proyecto", "it": "Capo progetto", "ja": "プロジェクトリーダー", "zh": "项目负责人"},
    "engineer": {"fr": "Ingénieur", "en": "Engineer", "de": "Ingenieur", "es": "Ingeniero", "it": "Ingegnere", "ja": "エンジニア", "zh": "工程师"},
    "reviewer": {"fr": "Relecteur", "en": "Reviewer", "de": "Prüfer", "es": "Revisor", "it": "Revisore", "ja": "レビュー担当者", "zh": "审核员"},
    "viewer": {"fr": "Lecteur", "en": "Viewer", "de": "Betrachter", "es": "Lector", "it": "Lettore", "ja": "閲覧者", "zh": "查看者"},
}
_ROLE_ID = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")

DEFAULT_SETTINGS = {
    "language": "fr", "units": "metric", "standard": "iec", "designation": "iec81346", "region": "eu",
    "contact_name": "", "contact_email": "", "notes": "", "modules": list(MODULES), "ai_enabled": True,
    # how the tags of the digital twin (3D model) are read when they do not follow the designation
    # (scene_identify.clean_tag_rules): ordered rules, IEC 81346 "=" / "+" read or not, keywords after
    "tag_rules": {"iec_explicit": True, "keywords": True, "rules": []},
    # the manufacturing operations of the environment (manufacturing_ops.clean_env_operations): None = the
    # default operations of EtapX Catalog; else {items: [{op: catalog id} | {id: eop_..., category, name, description}]}
    "operations": None,
}

# environment templates: an environment marked as a template ("template": true in settings_json) is the
# starting point of new environments -- POST /admin/environments {from_template, code, name} copies its
# settings (standards, modules, tag rules and their sub-categories, operations...), never its members,
# projects, contact or notes; the template itself is not changed
TEMPLATE_KEY = "template"
TEMPLATE_NOT_COPIED = ("contact_name", "contact_email", "notes")

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CODE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(admin_roles)").fetchall()}
    if "names_json" not in cols:  # a database from the first version of the roles (one name)
        try:
            conn.execute("ALTER TABLE admin_roles ADD COLUMN names_json TEXT NOT NULL DEFAULT '{}'")
        except Exception:  # another server instance added it in the meantime
            pass
    now = time.time()
    seed = ROLE_ORDER if not conn.execute("SELECT 1 FROM admin_roles LIMIT 1").fetchone() else (SYSTEM_ROLE,)
    for rid in seed:  # INSERT OR IGNORE: safe with several server instances on one database
        conn.execute("INSERT OR IGNORE INTO admin_roles (id, name, names_json, description, rights_json, builtin, position, version, created_at, updated_at) "
                     "VALUES (?, '', ?, '', ?, 1, ?, 1, ?, ?)",
                     (rid, json.dumps(ROLE_NAMES[rid], ensure_ascii=False), json.dumps(ROLES[rid]), (ROLE_ORDER.index(rid) + 1) * 10, now, now))
    # roles without names (first version): the starting names, or the single name in every language
    for r in conn.execute("SELECT id, name, names_json FROM admin_roles").fetchall():
        if json.loads(r[2] or "{}"):
            continue
        names = {lg: r[1] for lg in LANGUAGES} if r[1] else dict(ROLE_NAMES.get(r[0], {lg: r[0] for lg in LANGUAGES}))
        conn.execute("UPDATE admin_roles SET names_json=? WHERE id=?", (json.dumps(names, ensure_ascii=False), r[0]))
    conn.commit()


def _now() -> float:
    return time.time()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def _bad(msg: str):
    raise ApiError(E.VALIDATION_ERROR, msg)


def _text(v, n: int, what: str, required: bool = False) -> str:
    if v is None:
        v = ""
    if not isinstance(v, str):
        _bad(f"{what} must be a string")
    v = v.strip()
    if required and not v:
        _bad(f"{what} is required")
    if len(v) > n:
        _bad(f"{what}: {n} characters at most")
    return v


def _choice(v, allowed, what: str):
    if v not in allowed:
        _bad(f"{what} must be one of: {', '.join(allowed)}")
    return v


def _actor(body: dict) -> dict:
    a = body.get("author") or body.get("actor") or {}
    if not isinstance(a, dict):
        a = {}
    return {"name": str(a.get("name") or "")[:120], "email": str(a.get("email") or "")[:200]}


def _env_code(store, env_id: str) -> str:
    if not env_id:
        return ""
    r = store.conn.execute("SELECT code FROM admin_environments WHERE id=?", (env_id,)).fetchone()
    return r[0] if r else env_id


def _names_label(names: dict, fallback: str) -> str:
    return names.get("fr") or names.get("en") or next((v for v in names.values() if v), "") or fallback


def _role_label(store, role_id: str) -> str:
    r = store.conn.execute("SELECT names_json FROM admin_roles WHERE id=?", (role_id,)).fetchone()
    return _names_label(json.loads(r[0] or "{}"), role_id) if r else role_id


def _ms_text(store, ms) -> list:
    """Memberships as the log shows them: "ACME:engineer"."""
    return [f"{_env_code(store, m['env_id'])}:{_role_label(store, m['role'])}" for m in ms]


def _audit(store, actor: dict, action: str, kind: str, tid: str, label: str, data: Optional[dict] = None) -> None:
    store.conn.execute("INSERT INTO admin_audit (at, actor_json, action, target_kind, target_id, label, data_json) VALUES (?,?,?,?,?,?,?)",
                       (_now(), json.dumps(actor, ensure_ascii=False), action, kind, tid, label[:200],
                        json.dumps(data or {}, ensure_ascii=False, default=str)))


def _check_version(row, body: dict) -> None:
    v = body.get("version")
    if v is not None and int(v) != int(row["version"]):
        raise ApiError(E.CONCURRENT_MODIFICATION,
                       f"changed by someone else in the meantime (version {row['version']}, yours {v}): reload it")


# ---------------------------------------------------------------------- environments

def _clean_settings(raw, base: dict, store=None) -> dict:
    if raw is None:
        return dict(base)
    if not isinstance(raw, dict):
        _bad("settings must be an object")
    s = dict(base)
    for k, v in raw.items():
        if k == "language":
            s[k] = _choice(v, LANGUAGES, "language")
        elif k == "units":
            s[k] = _choice(v, UNITS, "units")
        elif k == "standard":
            s[k] = _choice(v, STANDARDS, "standard")
        elif k == "designation":
            s[k] = _choice(v, DESIGNATIONS, "designation")
        elif k == "region":
            s[k] = _choice(v, REGIONS, "region")
        elif k in ("contact_name",):
            s[k] = _text(v, 120, k)
        elif k == "contact_email":
            v = _text(v, 200, k)
            if v and not _EMAIL.match(v):
                _bad("contact_email: not an e-mail address")
            s[k] = v
        elif k == "notes":
            s[k] = _text(v, 4000, k)
        elif k == "modules":
            if not isinstance(v, list) or any(m not in MODULES for m in v):
                _bad(f"modules: a list among {', '.join(MODULES)}")
            if "admin" not in v:
                v = list(v) + ["admin"]  # EtapX Admin cannot be switched off from inside itself
            s[k] = [m for m in MODULES if m in v]
        elif k == "ai_enabled":
            s[k] = bool(v)
        elif k == "tag_rules":
            from . import scene_identify as SI
            try:
                s[k] = SI.clean_tag_rules(v)
            except ValueError as exc:
                _bad(str(exc))
        elif k == "operations":
            from . import manufacturing_ops as MO
            s[k] = MO.clean_env_operations(v, store)
        else:
            _bad(f"unknown setting: {k}")
    return s


def _env_row(store, env_id: str):
    r = store.conn.execute("SELECT * FROM admin_environments WHERE id=?", (env_id,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"environment {env_id}")
    return r


def _env_settings(r) -> tuple:
    """-> (settings, is_template): the template mark is kept in settings_json ("template") but is not a
    setting (it is never copied to an environment created from the template)."""
    raw = json.loads(r["settings_json"] or "{}")
    tpl = bool(raw.pop(TEMPLATE_KEY, False))
    return {**DEFAULT_SETTINGS, **raw}, tpl


def _settings_json(settings: dict, is_template: bool) -> str:
    return json.dumps({**settings, **({TEMPLATE_KEY: True} if is_template else {})}, ensure_ascii=False)


def _env_view(store, r) -> dict:
    d = dict(r)
    d.pop("settings_json")
    d["settings"], d["is_template"] = _env_settings(r)
    q = store.conn.execute
    d["projects"] = q("SELECT COUNT(*) FROM admin_project_env pe JOIN projects p ON p.id=pe.project_id WHERE pe.env_id=?",
                      (r["id"],)).fetchone()[0]
    d["members"] = q("SELECT COUNT(*) FROM admin_memberships m JOIN admin_users u ON u.id=m.user_id WHERE m.env_id=? AND u.status='active'",
                     (r["id"],)).fetchone()[0]
    d["admins"] = q("SELECT COUNT(*) FROM admin_memberships m JOIN admin_users u ON u.id=m.user_id "
                    "WHERE m.env_id=? AND u.status='active' AND m.role='admin'", (r["id"],)).fetchone()[0]
    return d


def list_environments(store) -> dict:
    with store._lock:
        rows = store.conn.execute("SELECT * FROM admin_environments ORDER BY status='archived', name COLLATE NOCASE").fetchall()
        return {"environments": [_env_view(store, r) for r in rows]}


def get_environment(store, env_id: str) -> dict:
    with store._lock:
        env = _env_view(store, _env_row(store, env_id))
        env["member_list"] = [
            {"user_id": m["id"], "email": m["email"], "name": m["name"], "status": m["status"], "role": m["role"]}
            for m in store.conn.execute(
                "SELECT u.id, u.email, u.name, u.status, m.role FROM admin_memberships m JOIN admin_users u ON u.id=m.user_id "
                "WHERE m.env_id=? ORDER BY u.name COLLATE NOCASE, u.email", (env_id,)).fetchall()]
        env["project_list"] = [dict(p) for p in store.conn.execute(
            "SELECT p.id, p.title, p.archived_at FROM admin_project_env pe JOIN projects p ON p.id=pe.project_id "
            "WHERE pe.env_id=? ORDER BY p.title COLLATE NOCASE", (env_id,)).fetchall()]
        # the hierarchy of EtapX Manage (parent_id, order): the sheet shows the projects as a tree
        has_meta = store.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_meta'").fetchone()
        # the 3D models of each project, and those synchronised with raw data (raw_sync): the rule tester and
        # "Propose rules" list the projects that have them, whatever their type
        tables = {r[0] for r in store.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        models, synced = {}, set()
        if "insight_models" in tables:
            models = dict(store.conn.execute(
                "SELECT m.project_id, COUNT(*) FROM insight_models m JOIN admin_project_env pe ON pe.project_id=m.project_id "
                "WHERE pe.env_id=? GROUP BY m.project_id", (env_id,)).fetchall())
            if "model_syncs" in tables:
                synced = {r[0] for r in store.conn.execute(
                    "SELECT DISTINCT m.project_id FROM model_syncs s JOIN insight_models m ON m.id=s.model_id "
                    "JOIN admin_project_env pe ON pe.project_id=m.project_id WHERE pe.env_id=?", (env_id,))}
        for p in env["project_list"]:
            p["models"] = models.get(p["id"], 0)
            p["synced"] = p["id"] in synced
            m = store.conn.execute("SELECT data_json FROM project_meta WHERE project_id=?", (p["id"],)).fetchone() if has_meta else None
            try:
                d = json.loads(m[0]) if m else {}
            except (ValueError, TypeError):
                d = {}
            p["parent_id"] = d.get("parent_id") or ""
            p["order"] = d.get("order") if isinstance(d.get("order"), (int, float)) else None
            p["category"] = d.get("category") or ""  # project type (the rule tester: installation engineering only)
        return env


def _code(v) -> str:
    v = _text(v, 32, "code", required=True).upper()
    if not _CODE.match(v):
        _bad("code: 2 to 32 characters, letters A-Z, digits, - or _ (e.g. ACME, ACME-FR)")
    return v


def _template_row(store, ref):
    """The template an environment is created from: its id or its code (case-insensitive)."""
    if not isinstance(ref, str) or not ref.strip():
        _bad("from_template: the id or the code of an environment template")
    ref = ref.strip()
    r = store.conn.execute("SELECT * FROM admin_environments WHERE id=?", (ref,)).fetchone() or \
        store.conn.execute("SELECT * FROM admin_environments WHERE code=? COLLATE NOCASE", (ref,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"environment template {ref}")
    if not _env_settings(r)[1]:
        _bad(f"{r['code']} is not an environment template")
    return r


def create_environment(store, body: dict) -> dict:
    """A new environment; with from_template (id or code of a template): its kind and settings are those
    of the template (minus contact and notes), then the kind / settings given here."""
    actor = _actor(body)
    with store._lock:
        code = _code(body.get("code"))
        name = _text(body.get("name"), 160, "name", required=True)
        tpl = _template_row(store, body["from_template"]) if body.get("from_template") else None
        if tpl is not None:
            base = json.loads(json.dumps(_env_settings(tpl)[0]))  # a deep copy: the template never changes
            base.update({k: DEFAULT_SETTINGS[k] for k in TEMPLATE_NOT_COPIED})
        else:
            base = DEFAULT_SETTINGS
        kind = _choice(body.get("kind") or (tpl["kind"] if tpl is not None else "client"), KINDS, "kind")
        settings = _clean_settings(body.get("settings"), base, store)
        is_template = bool(body.get("is_template"))
        if store.conn.execute("SELECT 1 FROM admin_environments WHERE code=? COLLATE NOCASE", (code,)).fetchone():
            _bad(f"code {code} is already used")
        eid, now = _new_id("env"), _now()
        store.conn.execute("INSERT INTO admin_environments (id, code, name, kind, status, settings_json, version, created_at, updated_at) "
                           "VALUES (?,?,?,?, 'active', ?, 1, ?, ?)", (eid, code, name, kind, _settings_json(settings, is_template), now, now))
        data = {"kind": kind, "settings": settings}
        if tpl is not None:
            data["from_template"] = {"id": tpl["id"], "code": tpl["code"]}
        if is_template:
            data["is_template"] = True
        _audit(store, actor, "created", "environment", eid, f"{code} — {name}", data)
        store.conn.commit()
    return get_environment(store, eid)


def update_environment(store, env_id: str, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        r = _env_row(store, env_id)
        _check_version(r, body)
        cur, was_template = _env_settings(r)
        new = {"code": r["code"], "name": r["name"], "kind": r["kind"], "status": r["status"]}
        is_template = bool(body["is_template"]) if "is_template" in body else was_template
        if "code" in body:
            new["code"] = _code(body["code"])
            if new["code"].lower() != r["code"].lower() and store.conn.execute(
                    "SELECT 1 FROM admin_environments WHERE code=? COLLATE NOCASE AND id<>?", (new["code"], env_id)).fetchone():
                _bad(f"code {new['code']} is already used")
        if "name" in body:
            new["name"] = _text(body["name"], 160, "name", required=True)
        if "kind" in body:
            new["kind"] = _choice(body["kind"], KINDS, "kind")
        if "status" in body:
            new["status"] = _choice(body["status"], ENV_STATUSES, "status")
        settings = _clean_settings(body.get("settings"), cur, store)
        changes = {k: {"from": r[k], "to": v} for k, v in new.items() if v != r[k]}
        changes.update({f"settings.{k}": {"from": cur.get(k), "to": v} for k, v in settings.items() if v != cur.get(k)})
        if is_template != was_template:
            changes["is_template"] = {"from": was_template, "to": is_template}
        if changes:
            store.conn.execute("UPDATE admin_environments SET code=?, name=?, kind=?, status=?, settings_json=?, version=version+1, updated_at=? WHERE id=?",
                               (new["code"], new["name"], new["kind"], new["status"], _settings_json(settings, is_template), _now(), env_id))
            _audit(store, actor, "updated", "environment", env_id, f"{new['code']} — {new['name']}", changes)
            store.conn.commit()
    return get_environment(store, env_id)


def delete_environment(store, env_id: str, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        r = _env_row(store, env_id)
        env = _env_view(store, r)
        n_members = store.conn.execute("SELECT COUNT(*) FROM admin_memberships WHERE env_id=?", (env_id,)).fetchone()[0]
        if env["projects"] or n_members:
            raise ApiError(E.STRUCTURAL_CONFLICT,
                           f"{r['code']} still holds {env['projects']} project(s) and {n_members} member(s): move them or archive the environment")
        store.conn.execute("DELETE FROM admin_project_env WHERE env_id=?", (env_id,))  # placements of purged projects
        store.conn.execute("DELETE FROM admin_environments WHERE id=?", (env_id,))
        _audit(store, actor, "deleted", "environment", env_id, f"{r['code']} — {r['name']}")
        store.conn.commit()
    return {"deleted": env_id}


# ---------------------------------------------------------------------- projects in environments

def list_projects(store) -> dict:
    """Every project (schematic or management) with its environment."""
    with store._lock:
        rows = store.conn.execute(
            "SELECT p.id, p.title, p.archived_at, pe.env_id, e.code AS env_code, e.name AS env_name FROM projects p "
            "LEFT JOIN admin_project_env pe ON pe.project_id=p.id LEFT JOIN admin_environments e ON e.id=pe.env_id "
            "ORDER BY p.title COLLATE NOCASE").fetchall()
        return {"projects": [dict(r) for r in rows]}


def _sub_projects(store, project_id: str) -> list:
    """The sub-projects of a project at every level (EtapX Manage tree), in the bin or not."""
    from . import manage as G
    return sorted(G._descendants(store, project_id, include_archived=True))


def place_project(store, project_id: str, body: dict) -> dict:
    """Put a project in an environment (env_id), or out of any (env_id empty).
    descendants: true -> the same for all its sub-projects, children, grandchildren... (EtapX Manage)."""
    actor = _actor(body)
    with store._lock:
        p = store.conn.execute("SELECT id, title FROM projects WHERE id=?", (project_id,)).fetchone()
        if p is None:
            raise ApiError(E.NOT_FOUND, f"project {project_id}")
        env_id = body.get("env_id") or ""
        if not isinstance(env_id, str):
            _bad("env_id must be a string")
        if env_id:
            env = _env_row(store, env_id)
            if env["status"] == "archived":
                _bad(f"{env['code']} is archived: no new project in it")
        ids = [project_id] + (_sub_projects(store, project_id) if body.get("descendants") else [])
        changed = []
        for pid in ids:
            old = store.conn.execute("SELECT env_id FROM admin_project_env WHERE project_id=?", (pid,)).fetchone()
            old_id = old["env_id"] if old else ""
            if env_id == old_id:
                continue
            if env_id:
                store.conn.execute("INSERT INTO admin_project_env (project_id, env_id) VALUES (?, ?) "
                                   "ON CONFLICT(project_id) DO UPDATE SET env_id=excluded.env_id", (pid, env_id))
            else:
                store.conn.execute("DELETE FROM admin_project_env WHERE project_id=?", (pid,))
            data = {"environment": {"from": _env_code(store, old_id), "to": _env_code(store, env_id)}, "env_id": env_id}
            if pid != project_id:
                data["via"] = p["title"] or project_id  # placed with its parent project
            _audit(store, actor, "placed", "project", pid, store.project_title(pid) or pid, data)
            changed.append(pid)
        if changed:
            store.conn.commit()
    return {"project_id": project_id, "env_id": env_id, "changed": changed, "projects": len(ids)}


def project_placement(store, project_id: str) -> dict:
    """What EtapX Manage shows on a project sheet: its environment, the environments it can go to,
    and how its sub-projects are placed."""
    with store._lock:
        if store.conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone() is None:
            raise ApiError(E.NOT_FOUND, f"project {project_id}")
        cur = store.conn.execute("SELECT env_id FROM admin_project_env WHERE project_id=?", (project_id,)).fetchone()
        env_id = cur["env_id"] if cur else ""
        subs = _sub_projects(store, project_id)
        sub_envs = {}
        for pid in subs:
            r = store.conn.execute("SELECT env_id FROM admin_project_env WHERE project_id=?", (pid,)).fetchone()
            k = r["env_id"] if r else ""
            sub_envs[k] = sub_envs.get(k, 0) + 1
        envs = [{"id": r["id"], "code": r["code"], "name": r["name"], "status": r["status"]} for r in store.conn.execute(
            "SELECT id, code, name, status FROM admin_environments ORDER BY status='archived', name COLLATE NOCASE").fetchall()]
    # the environment that applies: its own, else that of its nearest parent project (EtapX Manage sub-projects)
    from . import scene_identify as SI
    eff = SI._project_env(store, project_id)
    effective = {"id": eff["id"], "code": eff.get("code", ""), "name": eff.get("name", ""), "status": eff.get("status", ""),
                 "inherited": eff["id"] != env_id} if eff else None
    return {"project_id": project_id, "env_id": env_id, "environments": envs, "sub_projects": len(subs),
            "sub_projects_elsewhere": sum(n for k, n in sub_envs.items() if k != env_id), "effective": effective}


def project_environment(store, project_id: str) -> Optional[dict]:
    """The environment of a project (its settings apply to it), or None."""
    with store._lock:
        r = store.conn.execute("SELECT e.* FROM admin_project_env pe JOIN admin_environments e ON e.id=pe.env_id WHERE pe.project_id=?",
                               (project_id,)).fetchone()
        return _env_view(store, r) if r else None


def purge_project(conn, project_id: str) -> None:
    conn.execute("DELETE FROM admin_project_env WHERE project_id=?", (project_id,))


# ---------------------------------------------------------------------- users

def _user_row(store, uid: str):
    r = store.conn.execute("SELECT * FROM admin_users WHERE id=?", (uid,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"user {uid}")
    return r


def _user_view(store, r) -> dict:
    d = dict(r)
    d["memberships"] = [dict(m) for m in store.conn.execute(
        "SELECT m.env_id, m.role, e.code AS env_code, e.name AS env_name FROM admin_memberships m "
        "JOIN admin_environments e ON e.id=m.env_id WHERE m.user_id=? ORDER BY e.name COLLATE NOCASE", (r["id"],)).fetchall()]
    return d


def list_users(store, q: Optional[dict] = None) -> dict:
    q = q or {}
    with store._lock:
        sql, args = "SELECT * FROM admin_users", []
        if q.get("env_id"):
            sql += " WHERE id IN (SELECT user_id FROM admin_memberships WHERE env_id=?)"
            args.append(q["env_id"])
        rows = store.conn.execute(sql + " ORDER BY status='disabled', name COLLATE NOCASE, email", args).fetchall()
        out = [_user_view(store, r) for r in rows]
    text = (q.get("q") or "").strip().lower()
    if text:
        out = [u for u in out if text in f"{u['name']} {u['email']} {' '.join(m['env_code'] for m in u['memberships'])}".lower()]
    return {"users": out}


def get_user(store, uid: str) -> dict:
    with store._lock:
        return _user_view(store, _user_row(store, uid))


def _clean_memberships(store, raw) -> list:
    if raw is None:
        return None
    if not isinstance(raw, list):
        _bad("memberships must be a list of {env_id, role}")
    out, seen = [], set()
    for m in raw:
        if not isinstance(m, dict):
            _bad("memberships must be a list of {env_id, role}")
        env_id = m.get("env_id") or ""
        _env_row(store, env_id)
        if env_id in seen:
            _bad("one role per environment")
        seen.add(env_id)
        role = m.get("role") or ""
        if not isinstance(role, str) or not store.conn.execute("SELECT 1 FROM admin_roles WHERE id=?", (role,)).fetchone():
            _bad(f"role {role!r} does not exist")
        out.append({"env_id": env_id, "role": role})
    return out


def _guard_last_admin(store, uid: str, new_status: str, new_memberships: Optional[list]) -> None:
    """An environment with active members keeps at least one active administrator."""
    cur = {m["env_id"]: m["role"] for m in store.conn.execute("SELECT env_id, role FROM admin_memberships WHERE user_id=?", (uid,)).fetchall()}
    after = cur if new_memberships is None else {m["env_id"]: m["role"] for m in new_memberships}
    for env_id, role in cur.items():
        if role != "admin":
            continue
        still = new_status == "active" and after.get(env_id) == "admin"
        if still:
            continue
        others = store.conn.execute(
            "SELECT COUNT(*) FROM admin_memberships m JOIN admin_users u ON u.id=m.user_id "
            "WHERE m.env_id=? AND m.role='admin' AND u.status='active' AND u.id<>?", (env_id, uid)).fetchone()[0]
        members = store.conn.execute(
            "SELECT COUNT(*) FROM admin_memberships m JOIN admin_users u ON u.id=m.user_id "
            "WHERE m.env_id=? AND u.status='active' AND u.id<>?", (env_id, uid)).fetchone()[0]
        if not others and members:
            code = store.conn.execute("SELECT code FROM admin_environments WHERE id=?", (env_id,)).fetchone()[0]
            raise ApiError(E.STRUCTURAL_CONFLICT, f"last administrator of {code}: name another administrator first")


def _set_memberships(store, uid: str, ms: list) -> None:
    store.conn.execute("DELETE FROM admin_memberships WHERE user_id=?", (uid,))
    for m in ms:
        store.conn.execute("INSERT INTO admin_memberships (user_id, env_id, role) VALUES (?,?,?)", (uid, m["env_id"], m["role"]))


def _email(v) -> str:
    v = _text(v, 200, "email", required=True).lower()
    if not _EMAIL.match(v):
        _bad("email: not an e-mail address")
    return v


def create_user(store, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        email = _email(body.get("email"))
        name = _text(body.get("name"), 120, "name")
        if store.conn.execute("SELECT 1 FROM admin_users WHERE email=? COLLATE NOCASE", (email,)).fetchone():
            _bad(f"{email} already has an account")
        ms = _clean_memberships(store, body.get("memberships")) or []
        uid, now = _new_id("usr"), _now()
        store.conn.execute("INSERT INTO admin_users (id, email, name, status, version, created_at, updated_at) VALUES (?,?,?, 'active', 1, ?, ?)",
                           (uid, email, name, now, now))
        _set_memberships(store, uid, ms)
        _audit(store, actor, "created", "user", uid, name or email, {"email": email, "memberships": _ms_text(store, ms)})
        store.conn.commit()
    return get_user(store, uid)


def update_user(store, uid: str, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        r = _user_row(store, uid)
        _check_version(r, body)
        new = {"email": r["email"], "name": r["name"], "status": r["status"]}
        if "email" in body:
            new["email"] = _email(body["email"])
            if new["email"] != r["email"].lower() and store.conn.execute(
                    "SELECT 1 FROM admin_users WHERE email=? COLLATE NOCASE AND id<>?", (new["email"], uid)).fetchone():
                _bad(f"{new['email']} already has an account")
        if "name" in body:
            new["name"] = _text(body["name"], 120, "name")
        if "status" in body:
            new["status"] = _choice(body["status"], USER_STATUSES, "status")
        ms = _clean_memberships(store, body.get("memberships"))
        _guard_last_admin(store, uid, new["status"], ms)
        changes = {k: {"from": r[k], "to": v} for k, v in new.items() if v != r[k]}
        if ms is not None:
            before = sorted((m["env_id"], m["role"]) for m in store.conn.execute(
                "SELECT env_id, role FROM admin_memberships WHERE user_id=?", (uid,)).fetchall())
            after = sorted((m["env_id"], m["role"]) for m in ms)
            if before != after:
                changes["memberships"] = {"from": _ms_text(store, [dict(env_id=e, role=ro) for e, ro in before]), "to": _ms_text(store, ms)}
                _set_memberships(store, uid, ms)
        if changes:
            store.conn.execute("UPDATE admin_users SET email=?, name=?, status=?, version=version+1, updated_at=? WHERE id=?",
                               (new["email"], new["name"], new["status"], _now(), uid))
            _audit(store, actor, "updated", "user", uid, new["name"] or new["email"], changes)
            store.conn.commit()
    return get_user(store, uid)


def delete_user(store, uid: str, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        r = _user_row(store, uid)
        _guard_last_admin(store, uid, "disabled", [])
        store.conn.execute("DELETE FROM admin_memberships WHERE user_id=?", (uid,))
        store.conn.execute("DELETE FROM admin_users WHERE id=?", (uid,))
        _audit(store, actor, "deleted", "user", uid, r["name"] or r["email"], {"email": r["email"]})
        store.conn.commit()
    return {"deleted": uid}


def whoami(store, email: str) -> dict:
    """The account matching the identity of the title bar (declared, not verified yet)."""
    email = (email or "").strip().lower()
    if not email:
        return {"user": None}
    with store._lock:
        r = store.conn.execute("SELECT * FROM admin_users WHERE email=? COLLATE NOCASE", (email,)).fetchone()
        return {"user": _user_view(store, r) if r else None}


# ---------------------------------------------------------------------- roles, audit, overview

def _role_row(store, rid: str):
    r = store.conn.execute("SELECT * FROM admin_roles WHERE id=?", (rid,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"role {rid}")
    return r


def _role_view(store, r) -> dict:
    d = dict(r)
    d.pop("name", None)  # first version (one name), replaced by names
    stored = json.loads(d.pop("names_json", None) or "{}")
    d["names"] = {lg: stored.get(lg, "") for lg in LANGUAGES}
    d["name"] = _names_label(d["names"], d["id"])
    rights = json.loads(d.pop("rights_json") or "{}")
    d["rights"] = {k: rights.get(k, "none") for k in RIGHT_KEYS}
    d["publish"] = _publish_of(d["id"], rights)
    d["builtin"], d["system"] = bool(d["builtin"]), d["id"] == SYSTEM_ROLE
    d["members"] = store.conn.execute("SELECT COUNT(*) FROM admin_memberships WHERE role=?", (r["id"],)).fetchone()[0]
    return d


def _publish_of(rid: str, rights: dict) -> bool:
    if rid == SYSTEM_ROLE:
        return True
    v = rights.get(PUBLISH_KEY)
    return PUBLISH_DEFAULT.get(rid, False) if v is None else bool(v)


def _clean_publish(v) -> bool:
    if not isinstance(v, bool):
        _bad("publish: true (Yes) or false (No)")
    return v


def can_publish(store, role_id: str) -> bool:
    """The publication right of a role (lot 3: who may publish a version of the model or of a contribution)."""
    with store._lock:
        r = store.conn.execute("SELECT id, rights_json FROM admin_roles WHERE id=?", (role_id,)).fetchone()
    return bool(r) and _publish_of(r["id"], json.loads(r["rights_json"] or "{}"))


def _clean_rights(raw, base: dict) -> dict:
    if raw is None:
        return dict(base)
    if not isinstance(raw, dict):
        _bad("rights must be an object {module: level}")
    out = dict(base)
    for k, v in raw.items():
        if k not in RIGHT_KEYS:
            _bad(f"rights: unknown module {k} (one of: {', '.join(RIGHT_KEYS)})")
        out[k] = _choice(v, LEVELS, f"rights.{k}")
    return out


def _role_names(store, raw, rid: Optional[str], base: Optional[dict] = None) -> dict:
    """{language: name} for every language of the application; at least one, unique per language."""
    if raw is None:
        return dict(base or {})
    if not isinstance(raw, dict):
        _bad("names must be an object {language: name}")
    unknown = [k for k in raw if k not in LANGUAGES]
    if unknown:
        _bad(f"names: unknown language(s) {unknown} (one of: {', '.join(LANGUAGES)})")
    out = dict(base or {})
    for lg in LANGUAGES:
        if lg in raw:
            out[lg] = _text(raw[lg], 80, f"names.{lg}")
    out = {lg: out.get(lg, "") for lg in LANGUAGES}
    if not any(out.values()):
        _bad("names: give the name of the role (at least in one language)")
    for row in store.conn.execute("SELECT id, names_json FROM admin_roles WHERE id<>?", (rid or "",)).fetchall():
        other = json.loads(row["names_json"] or "{}")
        for lg, v in out.items():
            if v and (other.get(lg) or "").strip().lower() == v.lower():
                _bad(f"names.{lg}: the role {row['id']} is already named {v}")
    return out


def roles(store=None) -> dict:
    """The organisation's roles (admin_roles), in their order."""
    out = {"modules": list(RIGHT_KEYS), "levels": list(LEVELS)}
    if store is None:  # compatibility: the starting catalogue
        return {"roles": [{"id": r, "names": ROLE_NAMES[r], "name": ROLE_NAMES[r]["fr"], "rights": ROLES[r], "builtin": True, "system": r == SYSTEM_ROLE,
                           "publish": PUBLISH_DEFAULT.get(r, False)} for r in ROLE_ORDER], **out}
    with store._lock:
        rows = store.conn.execute("SELECT * FROM admin_roles ORDER BY id<>?, position, created_at", (SYSTEM_ROLE,)).fetchall()
        return {"roles": [_role_view(store, r) for r in rows], **out}


def get_role(store, rid: str) -> dict:
    with store._lock:
        return _role_view(store, _role_row(store, rid))


def create_role(store, body: dict) -> dict:
    """A new role: id (chosen here, immutable), names in every language, description,
    rights (copied from `copy_of` when given, else no access)."""
    actor = _actor(body)
    with store._lock:
        rid = _text(body.get("id"), 32, "id", required=True).lower()
        if not _ROLE_ID.match(rid):
            _bad("id: 2 to 32 characters, lower-case letters a-z, digits, - or _, starting with a letter (e.g. wiring_tech)")
        if store.conn.execute("SELECT 1 FROM admin_roles WHERE id=?", (rid,)).fetchone():
            _bad(f"id {rid} is already used")
        raw = body.get("names")
        if raw is None and body.get("name"):  # one name: the same in every language
            raw = {lg: body["name"] for lg in LANGUAGES}
        names = _role_names(store, raw if raw is not None else {}, rid)
        desc = _text(body.get("description"), 400, "description")
        base, publish = {k: "none" for k in RIGHT_KEYS}, False
        if body.get("copy_of"):
            src = _role_row(store, body["copy_of"])
            src_rights = json.loads(src["rights_json"] or "{}")
            base = {**base, **{k: v for k, v in src_rights.items() if k in RIGHT_KEYS}}
            publish = _publish_of(src["id"], src_rights)
        rights = _clean_rights(body.get("rights"), base)
        if "publish" in body:
            publish = _clean_publish(body["publish"])
        rights[PUBLISH_KEY] = publish
        now = _now()
        pos = (store.conn.execute("SELECT COALESCE(MAX(position), 0) FROM admin_roles").fetchone()[0] or 0) + 10
        store.conn.execute("INSERT INTO admin_roles (id, name, names_json, description, rights_json, builtin, position, version, created_at, updated_at) "
                           "VALUES (?,'',?,?,?,0,?,1,?,?)", (rid, json.dumps(names, ensure_ascii=False), desc, json.dumps(rights), pos, now, now))
        _audit(store, actor, "created", "role", rid, f"{rid} — {_names_label(names, rid)}",
               {"names": names, "rights": {k: v for k, v in rights.items() if k != PUBLISH_KEY}, "publish": publish,
                **({"copy_of": body["copy_of"]} if body.get("copy_of") else {})})
        store.conn.commit()
    return get_role(store, rid)


def update_role(store, rid: str, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        r = _role_row(store, rid)
        _check_version(r, body)
        stored = json.loads(r["rights_json"] or "{}")
        cur = {k: "none" for k in RIGHT_KEYS}
        cur.update({k: v for k, v in stored.items() if k in RIGHT_KEYS})
        cur_pub = _publish_of(rid, stored)
        pub = _clean_publish(body["publish"]) if "publish" in body else cur_pub
        if rid == SYSTEM_ROLE and not pub:
            _bad("the Administrator role keeps every right, the publication right too")
        if "id" in body and body["id"] != rid:
            _bad("the ID of a role never changes (memberships and the log point to it): create another role")
        cur_names = json.loads(r["names_json"] or "{}")
        names = _role_names(store, body.get("names"), rid, cur_names)
        new = {"description": r["description"]}
        if "description" in body:
            new["description"] = _text(body["description"], 400, "description")
        rights = _clean_rights(body.get("rights"), cur)
        if rid == SYSTEM_ROLE and rights != cur:
            _bad("the Administrator role keeps every right (it is the one that manages EtapX Admin)")
        changes = {k: {"from": r[k], "to": v} for k, v in new.items() if v != r[k]}
        changes.update({f"names.{lg}": {"from": cur_names.get(lg, ""), "to": v} for lg, v in names.items() if v != cur_names.get(lg, "")})
        changes.update({f"rights.{k}": {"from": cur.get(k), "to": v} for k, v in rights.items() if v != cur.get(k)})
        if pub != cur_pub:
            changes["publish"] = {"from": cur_pub, "to": pub}
        if changes:
            store.conn.execute("UPDATE admin_roles SET names_json=?, description=?, rights_json=?, version=version+1, updated_at=? WHERE id=?",
                               (json.dumps(names, ensure_ascii=False), new["description"], json.dumps({**rights, PUBLISH_KEY: pub}), _now(), rid))
            _audit(store, actor, "updated", "role", rid, f"{rid} — {_names_label(names, rid)}", changes)
            store.conn.commit()
    return get_role(store, rid)


def delete_role(store, rid: str, body: dict) -> dict:
    actor = _actor(body)
    with store._lock:
        r = _role_row(store, rid)
        if rid == SYSTEM_ROLE:
            raise ApiError(E.STRUCTURAL_CONFLICT, "the Administrator role cannot be deleted")
        n = store.conn.execute("SELECT COUNT(*) FROM admin_memberships WHERE role=?", (rid,)).fetchone()[0]
        if n:
            raise ApiError(E.STRUCTURAL_CONFLICT, f"{rid} is given to {n} member(s): give them another role first")
        store.conn.execute("DELETE FROM admin_roles WHERE id=?", (rid,))
        _audit(store, actor, "deleted", "role", rid, f"{rid} — {_names_label(json.loads(r['names_json'] or '{}'), rid)}")
        store.conn.commit()
    return {"deleted": rid}


def audit(store, q: Optional[dict] = None) -> dict:
    q = q or {}
    sql, args = "SELECT * FROM admin_audit", []
    where = []
    if q.get("kind"):
        where.append("target_kind=?")
        args.append(q["kind"])
    if q.get("target"):
        where.append("target_id=?")
        args.append(q["target"])
    if where:
        sql += " WHERE " + " AND ".join(where)
    try:
        limit = max(1, min(int(q.get("limit") or 200), 1000))
    except (TypeError, ValueError):
        limit = 200
    with store._lock:
        rows = store.conn.execute(sql + " ORDER BY id DESC LIMIT ?", args + [limit]).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["actor"] = json.loads(d.pop("actor_json") or "{}")
        d["data"] = json.loads(d.pop("data_json") or "{}")
        out.append(d)
    return {"entries": out}


def tag_rules_test(store, body: dict) -> dict:
    """How tags are read with some rules (not saved): {results: [{name, kind, code, via, rule, keyword}], counts}.
    The tags: `names` (typed), else the objects of the 3D model of `project_id` (EtapX 3DInsight)."""
    from . import scene_identify as SI
    from . import scene_potentials as SP
    try:
        rules = SI.clean_tag_rules(body.get("tag_rules"))
    except ValueError as exc:
        _bad(str(exc))
    # as project_tag_rules: the default rules for each kind with no rule of its own (keywords setting unused)
    rules = {**rules, "keywords": True, "builtin": True}
    names = body.get("names")
    source = "names"
    if names is None and body.get("project_id"):
        from . import warehouse as W
        scene = W.project_scene(store, body["project_id"])
        if not scene:
            raise ApiError(E.NOT_FOUND, "no 3D model associated with this project (EtapX 3DInsight)")
        nodes = (store.get_insight_model(scene["model"]["id"]).get("summary") or {}).get("nodes") or []
        by_idx = {n["index"]: n for n in nodes}
        res, kind_of = [], {}
        named = [n for n in nodes if n.get("name")]
        pmap = SI.model_props(store, store.get_insight_model(scene["model"]["id"]))  # GLB properties of the objects
        read = SI.explain_all([n["name"] for n in named], rules, [pmap.get(n["index"]) for n in named])  # the whole model
        for n, x in zip(named, read):  # in the tree order: a parent is read before its children
            p = n.get("parent")
            while p is not None and p in by_idx and x["kind"] in ("function", "unrecognized") and x["via"] != "rule":
                if kind_of.get(p) == "function":  # under a recognised function: one of its components (as identify does)
                    x = {**x, "kind": "component", "code": "", "via": "parent", "parent": by_idx[p]["name"]}
                    break
                p = by_idx[p].get("parent")
            kind_of[n["index"]] = x["kind"]
            res.append(x)
        res = res[:2000]
        pots = SP.compute([x["name"] for x in res], rules.get("potentials"), res)  # Electric > Equipotentials
        return {"results": res, "counts": _tag_counts(res), "source": "model", "total": len(res), "potentials": pots,
                "model": scene["model"]["name"]}
    if not isinstance(names, list):
        _bad("names: a list of tags, or project_id")
    names = [str(x)[:300] for x in names if str(x or "").strip()][:2000]
    typed = [SI.parse_typed_props(x) for x in names]  # "K1 ; semantique.typeObjet=Equipement": a tag with its properties
    names, props = [t[0] for t in typed], [t[1] for t in typed]
    res = SI.explain_all(names, rules, props)  # the tags typed are read together, as a model
    for r, p in zip(res, props):
        if p:
            r["props"] = p
    pots = SP.compute(names, rules.get("potentials"), res)  # Electric > Equipotentials
    return {"results": res, "counts": _tag_counts(res), "source": source, "total": len(res), "potentials": pots}


def _tag_counts(res: list) -> dict:
    counts = {}
    for r in res:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    return counts


def overview(store) -> dict:
    with store._lock:
        q = store.conn.execute
        envs = q("SELECT status, COUNT(*) FROM admin_environments GROUP BY status").fetchall()
        users = q("SELECT status, COUNT(*) FROM admin_users GROUP BY status").fetchall()
        projects = q("SELECT COUNT(*) FROM projects WHERE archived_at IS NULL").fetchone()[0]
        placed = q("SELECT COUNT(*) FROM admin_project_env pe JOIN projects p ON p.id=pe.project_id WHERE p.archived_at IS NULL").fetchone()[0]
        last = q("SELECT at FROM admin_audit ORDER BY id DESC LIMIT 1").fetchone()
    return {"environments": {r[0]: r[1] for r in envs}, "users": {r[0]: r[1] for r in users},
            "projects": projects, "projects_placed": placed, "last_change": last[0] if last else None}


def referentials(store) -> dict:
    """What the organisation's work is built on, counted (read-only; edited in their modules)."""
    from . import drc
    from . import equipment
    from . import function_library as L
    from . import manage as G
    from . import manufacturing_ops as MO

    lib = L.list_all(store)
    fns = lib["functions"]
    rules = sorted({rid for rid in re.findall(r'rule_id="([^"]+)"', open(drc.__file__, encoding="utf-8").read())})
    return {
        "functions": {"reference": sum(1 for f in fns if not f.get("editable")), "user": sum(1 for f in fns if f.get("editable")),
                      "packs": lib.get("packs", [])},
        "parts": equipment.search(store, limit=1).get("total", 0),
        "templates": len(G.list_templates(store)),
        "drc": {"ruleset_version": drc.RULESET_VERSION, "rules": rules},
        "operations": {"reference": len(MO.DEFAULTS), "user": sum(1 for o in MO.list_catalog(store)["operations"] if o.get("editable"))},
    }
