"""EtapX platform (control plane): organisations, accounts, memberships, sessions.

Each ORGANISATION (a customer) has its own database -- a Store of its own: its projects, schematics,
documents, annotations, Data Warehouse, 3DInsight models, assistant conversations, EtapX Admin
settings... Nothing of an organisation is in another one's database, so a user signed in to
organisation A cannot reach the data of organisation B: the server opens, for every request, the
database of the organisation of the session (api.py), never one named by the browser.

This database (etapx-platform.sqlite (tenancy.py), next to the organisations' ones) holds only:
    platform_orgs         id org_..., code (unique), name, status (active | suspended), db_path
    platform_users        id usr_..., e-mail (unique, lower case), name, password (scrypt), status
                          (active | disabled), platform_admin (ETAP: creates organisations and accounts)
    platform_memberships  (user, organisation) -> role (admin | member)
    platform_sessions     sha256(token) -> user, organisation, expiry (the cookie holds the token)
    platform_audit        who, when, what (organisations, accounts, sign-in / out, switch)

First start on an existing installation: the existing database becomes the organisation « ETAP »
(nothing is copied or moved). The first account is created from the sign-in page (setup) and is a
platform administrator, member (admin) of every organisation existing then.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS platform_orgs (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    db_path TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS platform_users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL DEFAULT '',
    pwd TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    platform_admin INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    last_login REAL
);
CREATE TABLE IF NOT EXISTS platform_memberships (
    user_id TEXT NOT NULL,
    org_id TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member',
    created_at REAL NOT NULL,
    PRIMARY KEY (user_id, org_id)
);
CREATE TABLE IF NOT EXISTS platform_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    org_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    last_seen REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS platform_sessions_user ON platform_sessions(user_id);
CREATE TABLE IF NOT EXISTS platform_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    actor TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT '',
    target TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS platform_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS platform_shares (
    id TEXT PRIMARY KEY,
    owner_org_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    project_title TEXT NOT NULL DEFAULT '',
    grantee_user_id TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'viewer',
    include_subprojects INTEGER NOT NULL DEFAULT 1,
    expires_at REAL,
    status TEXT NOT NULL DEFAULT 'active',
    created_by TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS platform_shares_project ON platform_shares(owner_org_id, project_id);
CREATE INDEX IF NOT EXISTS platform_shares_grantee ON platform_shares(grantee_user_id);
CREATE TABLE IF NOT EXISTS platform_org_invites (
    id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    email TEXT NOT NULL COLLATE NOCASE,
    role TEXT NOT NULL DEFAULT 'member',
    token_hash TEXT,
    expires_at REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_by TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS platform_org_invites_org ON platform_org_invites(org_id, status);
"""
# columns added after the first version (organisations, step 2)
_ADDED_COLUMNS = (("platform_sessions", "share_id", "TEXT"), ("platform_orgs", "share_out", "INTEGER NOT NULL DEFAULT 1"),
                  ("platform_orgs", "share_in", "INTEGER NOT NULL DEFAULT 1"),
                  # invitations by e-mail (a person without an account): status 'pending' until accepted
                  ("platform_shares", "invite_email", "TEXT NOT NULL DEFAULT ''"), ("platform_shares", "invite_hash", "TEXT"),
                  ("platform_shares", "invite_expires", "REAL"),
                  ("platform_shares", "notified_at", "REAL"),  # the person was told (a notification in EtapX)
                  # self-service (user request 2026-12-11): an organisation on trial or subscribed; existing ones
                  # are « subscribed » (nothing changes for them)
                  ("platform_orgs", "plan", "TEXT NOT NULL DEFAULT 'subscribed'"), ("platform_orgs", "trial_ends", "REAL"))
INVITE_TTL = 14 * 24 * 3600  # an invitation link is valid 14 days (« Resend » makes a new one)

# ---- self-service: sign-up with a trial, members invited by their organisation's administrator -------
# Sign-up is OFF by default: a platform administrator turns it on (platform.html, « Paramètres ») or the
# environment does (ETAPX_SELF_SIGNUP=1). A trial organisation whose trial has ended keeps its data, readable:
# every change is refused (api.py, TRIAL_EXPIRED) until a platform administrator extends the trial or marks the
# organisation subscribed. No payment here (a later step).
PLANS = ("trial", "subscribed")
TRIAL_DAYS = 30
DAY = 24 * 3600

# ---- sharing a project with accounts of other organisations (step 2) -------------------------------
# The project stays in its organisation's database: the guest's session is bound to that organisation
# but limited to the shared project (and its sub-projects when the share says so); see api.py _guest_gate.
SHARE_ROLES = ("viewer", "commenter", "contributor", "editor")
SHARE_RANK = {r: i + 1 for i, r in enumerate(SHARE_ROLES)}

ROLES = ("admin", "member")              # role in an organisation (organisation admin / member)
ORG_STATUSES = ("active", "suspended")
USER_STATUSES = ("active", "disabled")
SESSION_TTL = 7 * 24 * 3600               # a session lasts 7 days at most...
SESSION_IDLE = 24 * 3600                  # ...and ends after 24 h without any request
COOKIE = "etapx_session"
_CODE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _bad(msg: str):
    raise ApiError("VALIDATION_ERROR", msg)


def _now() -> float:
    return time.time()


# ---- passwords: scrypt, a random salt per account -------------------------------------------------
def hash_password(pwd: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pwd.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${h.hex()}"


def check_password(pwd: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, h = stored.split("$")
        if algo != "scrypt":
            return False
        got = hashlib.scrypt(pwd.encode("utf-8"), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=len(h) // 2)
        return hmac.compare_digest(got.hex(), h)
    except (ValueError, TypeError):
        return False


def _password(v) -> str:
    v = str(v or "")
    if len(v) < 8 or len(v) > 200:
        _bad("mot de passe : 8 caractères au moins")
    return v


def _tok(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def plan_of(r) -> dict:
    """The plan of an organisation row: {plan, trial_ends, trial_days_left, read_only}. read_only = a trial that
    has ended (its data stays readable; changes are refused until the trial is extended or subscribed)."""
    plan = (r["plan"] if "plan" in r.keys() else None) or "subscribed"
    ends = r["trial_ends"] if "trial_ends" in r.keys() else None
    if plan != "trial":
        return {"plan": plan, "trial_ends": None, "trial_days_left": None, "read_only": False}
    left = (ends or 0) - _now()
    return {"plan": "trial", "trial_ends": ends, "trial_days_left": max(0, int(-(-left // DAY))), "read_only": left <= 0}


def _plan_fields(body: dict, r=None) -> tuple:
    """(plan, trial_ends) from a body: plan « trial » | « subscribed »; trial_ends (epoch seconds) or trial_days
    (from now). Moving to trial without a date gives TRIAL_DAYS days."""
    plan = body.get("plan", r["plan"] if r is not None else "subscribed") or "subscribed"
    if plan not in PLANS:
        _bad(f"formule : {list(PLANS)}")
    if plan != "trial":
        return plan, None
    ends = r["trial_ends"] if r is not None and r["plan"] == "trial" else None
    if body.get("trial_days") not in (None, ""):
        try:
            days = int(body["trial_days"])
        except (TypeError, ValueError):
            _bad("durée de l'essai : un nombre de jours")
        if not 1 <= days <= 365:
            _bad("durée de l'essai : 1 à 365 jours")
        ends = _now() + days * DAY
    elif body.get("trial_ends") not in (None, ""):
        try:
            ends = float(body["trial_ends"])
        except (TypeError, ValueError):
            _bad("fin de l'essai : une date")
    return plan, ends if ends is not None else _now() + TRIAL_DAYS * DAY


def _code_from_name(name: str) -> str:
    """An organisation code from its name: ACME Industrie → ACME-INDUSTRIE (A-Z, 0-9, -; 2 to 24 characters)."""
    import unicodedata

    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z0-9]+", "-", s).strip("-")[:24].strip("-")
    return s if len(s) >= 2 else "ORG"


class Platform:
    """The control plane. open_store(org) gives the Store of an organisation (cached, one per org)."""

    def __init__(self, path: str, legacy_db: Optional[str] = None, data_dir: Optional[str] = None):
        self.path = str(path)
        self.data_dir = Path(data_dir or Path(self.path).resolve().parent)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self.conn.executescript(SCHEMA)
            for table, col, decl in _ADDED_COLUMNS:
                if col not in {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()}:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
            self.conn.commit()
        if legacy_db and not self.conn.execute("SELECT 1 FROM platform_orgs LIMIT 1").fetchone():
            # first start: the existing database becomes the organisation ETAP (nothing is moved)
            self._insert_org("ETAP", "ETAP", str(Path(legacy_db).resolve()) if legacy_db != ":memory:" else legacy_db)
            self.audit("", "org.migrated", "org", "ETAP", {"db": legacy_db})

    # ---- audit ------------------------------------------------------------------------------------
    def audit(self, actor: str, action: str, kind: str = "", target: str = "", data: Optional[dict] = None) -> None:
        with self._lock:
            self.conn.execute("INSERT INTO platform_audit (at, actor, action, kind, target, data_json) VALUES (?,?,?,?,?,?)",
                              (_now(), actor or "", action, kind, target, json.dumps(data or {}, ensure_ascii=False)))
            self.conn.commit()

    def list_audit(self, limit: int = 200) -> list:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM platform_audit ORDER BY id DESC LIMIT ?", (max(1, min(int(limit), 1000)),)).fetchall()
        return [dict(r, data=json.loads(r["data_json"] or "{}")) for r in rows]

    # ---- organisations ----------------------------------------------------------------------------
    def _insert_org(self, code: str, name: str, db_path: str) -> str:
        oid, now = f"org_{uuid.uuid4().hex[:12]}", _now()
        with self._lock:
            self.conn.execute("INSERT INTO platform_orgs (id, code, name, status, db_path, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                              (oid, code, name, "active", db_path, now, now))
            self.conn.commit()
        return oid

    def _org_row(self, org_id: str):
        with self._lock:
            r = self.conn.execute("SELECT * FROM platform_orgs WHERE id=?", (org_id,)).fetchone()
        if r is None:
            raise ApiError("NOT_FOUND", f"no such organisation: {org_id}")
        return r

    def _org_view(self, r) -> dict:
        with self._lock:
            n = self.conn.execute("SELECT COUNT(*) FROM platform_memberships m JOIN platform_users u ON u.id=m.user_id "
                                  "WHERE m.org_id=? AND u.status='active'", (r["id"],)).fetchone()[0]
        return {"id": r["id"], "code": r["code"], "name": r["name"], "status": r["status"], "members": n,
                "share_out": bool(r["share_out"]), "share_in": bool(r["share_in"]), "created_at": r["created_at"], "updated_at": r["updated_at"],
                **plan_of(r)}

    def list_orgs(self) -> list:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM platform_orgs ORDER BY name COLLATE NOCASE").fetchall()
        return [self._org_view(r) for r in rows]

    def get_org(self, org_id: str) -> dict:
        return self._org_view(self._org_row(org_id))

    def create_org(self, body: dict, actor: str = "") -> dict:
        code = str(body.get("code") or "").strip().upper()
        if not _CODE.match(code):
            _bad("code : 2 à 32 caractères A-Z, 0-9, - et _ (ex. ACME)")
        name = str(body.get("name") or "").strip()
        if not name or len(name) > 120:
            _bad("nom requis (120 caractères au plus)")
        with self._lock:
            if self.conn.execute("SELECT 1 FROM platform_orgs WHERE code=?", (code,)).fetchone():
                _bad(f"le code « {code} » est déjà utilisé")
        folder = self.data_dir / "orgs"
        folder.mkdir(parents=True, exist_ok=True)
        db_path = folder / f"{code.lower()}.sqlite"
        if db_path.exists():
            _bad(f"une base existe déjà pour {code} : {db_path}")
        oid = self._insert_org(code, name, str(db_path))
        for flag in ("share_out", "share_in"):
            if body.get(flag) is False:
                with self._lock:
                    self.conn.execute(f"UPDATE platform_orgs SET {flag}=0 WHERE id=?", (oid,))
                    self.conn.commit()
        self.audit(actor, "org.create", "org", code, {"name": name})
        return self.get_org(oid)

    def update_org(self, org_id: str, body: dict, actor: str = "") -> dict:
        r = self._org_row(org_id)
        name = str(body.get("name", r["name"]) or "").strip()
        if not name or len(name) > 120:
            _bad("nom requis (120 caractères au plus)")
        status = body.get("status", r["status"])
        if status not in ORG_STATUSES:
            _bad(f"statut : {list(ORG_STATUSES)}")
        share_out = bool(body.get("share_out", bool(r["share_out"])))
        share_in = bool(body.get("share_in", bool(r["share_in"])))
        plan, trial_ends = _plan_fields(body, r)
        with self._lock:
            self.conn.execute("UPDATE platform_orgs SET name=?, status=?, share_out=?, share_in=?, plan=?, trial_ends=?, updated_at=? WHERE id=?",
                              (name, status, 1 if share_out else 0, 1 if share_in else 0, plan, trial_ends, _now(), org_id))
            if not share_in:  # its users may no longer open projects of other organisations
                self.conn.execute("DELETE FROM platform_sessions WHERE share_id IS NOT NULL AND user_id IN "
                                  "(SELECT user_id FROM platform_memberships WHERE org_id=?)", (org_id,))
            if status != "active":  # a suspended organisation: its sessions end now (its guests' too)
                self.conn.execute("DELETE FROM platform_sessions WHERE org_id=?", (org_id,))
            if not share_out:  # sharing forbidden: the guests of its projects leave them now
                self.conn.execute("DELETE FROM platform_sessions WHERE org_id=? AND share_id IS NOT NULL", (org_id,))
            self.conn.commit()
        self.audit(actor, "org.update", "org", r["code"], {"name": name, "status": status, "share_out": share_out, "share_in": share_in,
                                                          "plan": plan, "trial_ends": trial_ends})
        return self.get_org(org_id)

    def org_db_path(self, org_id: str) -> str:
        return self._org_row(org_id)["db_path"]

    # ---- accounts ---------------------------------------------------------------------------------
    def _user_row(self, uid: str):
        with self._lock:
            r = self.conn.execute("SELECT * FROM platform_users WHERE id=?", (uid,)).fetchone()
        if r is None:
            raise ApiError("NOT_FOUND", f"no such user: {uid}")
        return r

    def _user_view(self, r) -> dict:
        with self._lock:
            ms = self.conn.execute("SELECT m.org_id, m.role, o.code, o.name, o.status FROM platform_memberships m "
                                   "JOIN platform_orgs o ON o.id=m.org_id WHERE m.user_id=? ORDER BY o.name COLLATE NOCASE", (r["id"],)).fetchall()
        return {"id": r["id"], "email": r["email"], "name": r["name"], "status": r["status"], "platform_admin": bool(r["platform_admin"]),
                "has_password": bool(r["pwd"]), "last_login": r["last_login"], "created_at": r["created_at"],
                "memberships": [{"org_id": m["org_id"], "role": m["role"], "code": m["code"], "name": m["name"], "status": m["status"]} for m in ms]}

    def list_users(self) -> list:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM platform_users ORDER BY name COLLATE NOCASE, email").fetchall()
        return [self._user_view(r) for r in rows]

    def get_user(self, uid: str) -> dict:
        return self._user_view(self._user_row(uid))

    def _memberships(self, raw) -> list:
        if raw is None:
            return []
        if not isinstance(raw, list):
            _bad("memberships : liste [{org_id, role}]")
        out, seen = [], set()
        for m in raw:
            if not isinstance(m, dict):
                _bad("memberships : liste [{org_id, role}]")
            oid, role = str(m.get("org_id") or ""), m.get("role") or "member"
            self._org_row(oid)
            if role not in ROLES:
                _bad(f"rôle : {list(ROLES)}")
            if oid not in seen:
                seen.add(oid)
                out.append((oid, role))
        return out

    def _set_memberships(self, uid: str, ms: list) -> None:
        now = _now()
        self.conn.execute("DELETE FROM platform_memberships WHERE user_id=?", (uid,))
        for oid, role in ms:
            self.conn.execute("INSERT INTO platform_memberships (user_id, org_id, role, created_at) VALUES (?,?,?,?)", (uid, oid, role, now))
        # a session in an organisation the account no longer belongs to ends
        keep = [o for o, _ in ms]
        marks = ",".join("?" * len(keep)) or "''"
        self.conn.execute("DELETE FROM platform_sessions WHERE user_id=? AND org_id NOT IN (" + marks + ")", (uid, *keep))

    def create_user(self, body: dict, actor: str = "") -> dict:
        email = str(body.get("email") or "").strip().lower()
        if not _EMAIL.match(email) or len(email) > 200:
            _bad("adresse e-mail invalide")
        name = str(body.get("name") or "").strip()[:120]
        pwd = _password(body.get("password"))
        ms = self._memberships(body.get("memberships"))
        uid, now = f"usr_{uuid.uuid4().hex[:12]}", _now()
        with self._lock:
            if self.conn.execute("SELECT 1 FROM platform_users WHERE email=?", (email,)).fetchone():
                _bad(f"un compte existe déjà pour {email}")
            self.conn.execute("INSERT INTO platform_users (id, email, name, pwd, status, platform_admin, created_at, updated_at) "
                              "VALUES (?,?,?,?,?,?,?,?)", (uid, email, name, hash_password(pwd), "active", 1 if body.get("platform_admin") else 0, now, now))
            self._set_memberships(uid, ms)
            self.conn.commit()
        self._attach_invites(uid, email)  # projects that were waiting for this e-mail
        self.audit(actor, "user.create", "user", email, {"platform_admin": bool(body.get("platform_admin")), "orgs": [o for o, _ in ms]})
        return self.get_user(uid)

    def _admins_left(self, except_uid: str) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM platform_users WHERE platform_admin=1 AND status='active' AND id<>?", (except_uid,)).fetchone()[0]

    def update_user(self, uid: str, body: dict, actor: str = "") -> dict:
        r = self._user_row(uid)
        name = str(body.get("name", r["name"]) or "").strip()[:120]
        status = body.get("status", r["status"])
        if status not in USER_STATUSES:
            _bad(f"statut : {list(USER_STATUSES)}")
        admin = bool(body.get("platform_admin", bool(r["platform_admin"])))
        with self._lock:
            if r["platform_admin"] and (not admin or status != "active") and not self._admins_left(uid):
                _bad("il faut au moins un administrateur de la plateforme actif")
            pwd = hash_password(_password(body["password"])) if body.get("password") else r["pwd"]
            self.conn.execute("UPDATE platform_users SET name=?, status=?, platform_admin=?, pwd=?, updated_at=? WHERE id=?",
                              (name, status, 1 if admin else 0, pwd, _now(), uid))
            if "memberships" in body:
                self._set_memberships(uid, self._memberships(body.get("memberships")))
            if status != "active" or body.get("password"):
                self.conn.execute("DELETE FROM platform_sessions WHERE user_id=?", (uid,))
            self.conn.commit()
        self.audit(actor, "user.update", "user", r["email"], {k: body[k] for k in ("name", "status", "platform_admin") if k in body}
                   | ({"password": "changed"} if body.get("password") else {}) | ({"memberships": body["memberships"]} if "memberships" in body else {}))
        return self.get_user(uid)

    # ---- setup: the first account -----------------------------------------------------------------
    def setup_needed(self) -> bool:
        with self._lock:
            return not self.conn.execute("SELECT 1 FROM platform_users LIMIT 1").fetchone()

    def setup(self, body: dict) -> dict:
        """The first account (only when there is none): platform admin, admin of every organisation."""
        with self._lock:
            if not self.setup_needed():
                raise ApiError("FORBIDDEN", "setup already done")
            if not self.conn.execute("SELECT 1 FROM platform_orgs LIMIT 1").fetchone():
                self.create_org({"code": str(body.get("org_code") or "ETAP"), "name": str(body.get("org_name") or "ETAP")})
            orgs = [r["id"] for r in self.conn.execute("SELECT id FROM platform_orgs").fetchall()]
            return self.create_user(dict(body, platform_admin=True, memberships=[{"org_id": o, "role": "admin"} for o in orgs]), actor="setup")

    # ---- sessions ---------------------------------------------------------------------------------
    def login(self, email: str, password: str, org_id: Optional[str] = None) -> tuple:
        """-> (token, me). Wrong e-mail or password: one message for both (nothing is revealed)."""
        email = str(email or "").strip().lower()
        with self._lock:
            r = self.conn.execute("SELECT * FROM platform_users WHERE email=?", (email,)).fetchone()
        ok = bool(r) and r["status"] == "active" and check_password(str(password or ""), r["pwd"] or "")
        if not r:
            check_password("x" * 8, hash_password("decoy-password"))  # same time with or without an account
        if not ok:
            self.audit(email, "auth.failed", "user", email)
            raise ApiError("UNAUTHENTICATED", "e-mail ou mot de passe incorrect")
        token, me = self._open_session(r["id"], email, org_id)  # no organisation: the guest of its first share
        self.audit(email, "auth.login", "org", me["org"]["code"] if me else "?")
        return token, me

    def _active_orgs(self, uid: str) -> list:
        with self._lock:
            rows = self.conn.execute("SELECT o.*, m.role FROM platform_memberships m JOIN platform_orgs o ON o.id=m.org_id "
                                     "WHERE m.user_id=? AND o.status='active' ORDER BY o.name COLLATE NOCASE", (uid,)).fetchall()
        return [{"id": o["id"], "code": o["code"], "name": o["name"], "role": o["role"]} for o in rows]

    def _last_org(self, uid: str, orgs: list) -> dict:
        with self._lock:
            r = self.conn.execute("SELECT value FROM platform_meta WHERE key=?", (f"last_org:{uid}",)).fetchone()
        return next((o for o in orgs if r and o["id"] == r["value"]), orgs[0])

    def resolve(self, token: Optional[str]) -> Optional[dict]:
        """The session of a cookie token -> {token_hash, user, org, role, orgs} | None (expired, revoked...)."""
        if not token:
            return None
        th, now = _tok(token), _now()
        with self._lock:
            s = self.conn.execute("SELECT * FROM platform_sessions WHERE token_hash=?", (th,)).fetchone()
            if s is None or s["expires_at"] < now or s["last_seen"] < now - SESSION_IDLE:
                return None
            u = self.conn.execute("SELECT * FROM platform_users WHERE id=?", (s["user_id"],)).fetchone()
            if u is None or u["status"] != "active":
                return None
            if s["share_id"]:  # a guest in a project shared by another organisation
                return self._resolve_guest(s, u, th, now)
            m = self.conn.execute("SELECT m.role, o.* FROM platform_memberships m JOIN platform_orgs o ON o.id=m.org_id "
                                  "WHERE m.user_id=? AND m.org_id=?", (s["user_id"], s["org_id"])).fetchone()
            if m is None or m["status"] != "active":
                return None
            if now - s["last_seen"] > 60:
                self.conn.execute("UPDATE platform_sessions SET last_seen=? WHERE token_hash=?", (now, th))
                self.conn.commit()
        return {"token_hash": th,
                "user": {"id": u["id"], "email": u["email"], "name": u["name"], "platform_admin": bool(u["platform_admin"])},
                "org": {"id": m["id"], "code": m["code"], "name": m["name"], **plan_of(m)}, "role": m["role"], "guest": None,
                "orgs": self._active_orgs(u["id"]), "shared": self.received_shares(u["id"]), "expires_at": s["expires_at"]}

    def _resolve_guest(self, s, u, th, now) -> Optional[dict]:
        sh = self._active_share(s["share_id"], u["id"])
        if sh is None:  # revoked, expired, sharing forbidden by its organisation: no session any more
            return None
        if now - s["last_seen"] > 60:
            self.conn.execute("UPDATE platform_sessions SET last_seen=? WHERE token_hash=?", (now, th))
            self.conn.commit()
        return {"token_hash": th,
                "user": {"id": u["id"], "email": u["email"], "name": u["name"], "platform_admin": False},
                "org": {"id": sh["owner_org_id"], "code": sh["org_code"], "name": sh["org_name"]}, "role": "guest",
                "guest": self._guest_of(sh),
                "orgs": self._active_orgs(u["id"]), "shared": self.received_shares(u["id"]), "expires_at": s["expires_at"]}

    @staticmethod
    def _guest_of(sh) -> dict:
        return {"share_id": sh["id"], "project_id": sh["project_id"], "project_title": sh["project_title"],
                "role": sh["role"], "include_subprojects": bool(sh["include_subprojects"])}

    def received_share_rows(self, user_id: str, home_org_id: str = "") -> list:
        """The shares open to this account now, with their owner organisation (the projects of another
        organisation it may reach from its own session); a share of its own organisation is left out."""
        with self._lock:
            ids = [r["id"] for r in self.conn.execute(
                "SELECT id FROM platform_shares WHERE grantee_user_id=? AND status='active' ORDER BY created_at", (user_id,)).fetchall()]
        out = []
        for sid in ids:
            sh = self._active_share(sid, user_id)
            if sh is not None and sh["owner_org_id"] != home_org_id:
                out.append(sh)
        return out

    def guest_me(self, me: dict, sh) -> dict:
        """The identity of a request about a shared project, made from the account's own session: a guest
        of the owner organisation for that request only (rights = the share's role)."""
        return dict(me, org={"id": sh["owner_org_id"], "code": sh["org_code"], "name": sh["org_name"]}, role="guest",
                    guest=self._guest_of(sh), home_org=me["org"], rights=None)

    def switch(self, token: str, org_id: str) -> dict:
        me = self.resolve(token)
        if me is None:
            raise ApiError("UNAUTHENTICATED", "session expirée")
        if not any(o["id"] == org_id for o in me["orgs"]):
            raise ApiError("FORBIDDEN", "organisation non accessible pour ce compte")
        with self._lock:
            self.conn.execute("UPDATE platform_sessions SET org_id=?, share_id=NULL WHERE token_hash=?", (org_id, me["token_hash"]))
            self.conn.execute("INSERT OR REPLACE INTO platform_meta (key, value) VALUES (?, ?)", (f"last_org:{me['user']['id']}", org_id))
            self.conn.commit()
        out = self.resolve(token)
        self.audit(me["user"]["email"], "auth.switch", "org", out["org"]["code"], {"from": me["org"]["code"]})
        return out

    def logout(self, token: Optional[str]) -> None:
        if not token:
            return
        me = self.resolve(token)
        with self._lock:
            self.conn.execute("DELETE FROM platform_sessions WHERE token_hash=?", (_tok(token),))
            self.conn.commit()
        if me:
            self.audit(me["user"]["email"], "auth.logout", "org", me["org"]["code"])

    def change_password(self, token: str, old: str, new: str) -> None:
        me = self.resolve(token)
        if me is None:
            raise ApiError("UNAUTHENTICATED", "session expirée")
        r = self._user_row(me["user"]["id"])
        if not check_password(str(old or ""), r["pwd"] or ""):
            raise ApiError("VALIDATION_ERROR", "mot de passe actuel incorrect")
        with self._lock:
            self.conn.execute("UPDATE platform_users SET pwd=?, updated_at=? WHERE id=?", (hash_password(_password(new)), _now(), r["id"]))
            self.conn.execute("DELETE FROM platform_sessions WHERE user_id=? AND token_hash<>?", (r["id"], me["token_hash"]))
            self.conn.commit()
        self.audit(r["email"], "user.password", "user", r["email"])

    # ---- self-service settings (platform administrators) ------------------------------------------
    def _meta(self, key: str, default: str = "") -> str:
        with self._lock:
            r = self.conn.execute("SELECT value FROM platform_meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def settings(self) -> dict:
        env = str(os.environ.get("ETAPX_SELF_SIGNUP") or "").lower() in ("1", "true", "yes", "on")
        try:
            days = int(self._meta("trial_days", str(TRIAL_DAYS)))
        except ValueError:
            days = TRIAL_DAYS
        return {"signup_enabled": env or self._meta("signup_enabled") == "1", "signup_forced_by_env": env, "trial_days": days,
                "mail_configured": mail_configured()}

    def update_settings(self, body: dict, actor: str = "") -> dict:
        changes = {}
        if "signup_enabled" in body:
            changes["signup_enabled"] = "1" if body["signup_enabled"] else "0"
        if "trial_days" in body:
            try:
                days = int(body["trial_days"])
            except (TypeError, ValueError):
                _bad("durée de l'essai : un nombre de jours")
            if not 1 <= days <= 365:
                _bad("durée de l'essai : 1 à 365 jours")
            changes["trial_days"] = str(days)
        with self._lock:
            for k, v in changes.items():
                self.conn.execute("INSERT OR REPLACE INTO platform_meta (key, value) VALUES (?, ?)", (k, v))
            self.conn.commit()
        self.audit(actor, "platform.settings", "platform", "", changes)
        return self.settings()

    def read_only(self, org_id: str) -> bool:
        """True when the organisation's trial has ended (every change is refused, api.py)."""
        try:
            return plan_of(self._org_row(org_id))["read_only"]
        except ApiError:
            return False

    # ---- sign-up: a new organisation on trial, its first account is its administrator ---------------
    def signup(self, body: dict) -> tuple:
        """Self-service sign-up (when enabled): the organisation (on trial), its database, the account (admin of
        it, not a platform administrator). -> (session token, me)."""
        st = self.settings()
        if not st["signup_enabled"]:
            raise ApiError("FORBIDDEN", "l'inscription en libre-service n'est pas ouverte sur ce serveur : contactez ETAP")
        org_name = str(body.get("org_name") or "").strip()
        if not org_name or len(org_name) > 120:
            _bad("nom de l'organisation requis (120 caractères au plus)")
        name = str(body.get("name") or "").strip()[:120]
        if not name:
            _bad("indiquez votre nom")
        email = str(body.get("email") or "").strip().lower()
        if not _EMAIL.match(email) or len(email) > 200:
            _bad("adresse e-mail invalide")
        pwd = _password(body.get("password"))
        with self._lock:
            if self.conn.execute("SELECT 1 FROM platform_users WHERE email=?", (email,)).fetchone():
                _bad("un compte existe déjà pour cette adresse : connectez-vous (votre administrateur peut vous inviter dans une autre organisation)")
            base, code, i = _code_from_name(org_name), None, 1
            while code is None:
                cand = base if i == 1 else f"{base[:28]}-{i}"
                if not self.conn.execute("SELECT 1 FROM platform_orgs WHERE code=?", (cand,)).fetchone() \
                        and not (self.data_dir / "orgs" / f"{cand.lower()}.sqlite").exists():
                    code = cand
                i += 1
        org = self.create_org({"code": code, "name": org_name}, actor=email)
        ends = _now() + st["trial_days"] * DAY
        uid, now = f"usr_{uuid.uuid4().hex[:12]}", _now()
        with self._lock:
            self.conn.execute("UPDATE platform_orgs SET plan='trial', trial_ends=?, updated_at=? WHERE id=?", (ends, now, org["id"]))
            self.conn.execute("INSERT INTO platform_users (id, email, name, pwd, status, platform_admin, created_at, updated_at) "
                              "VALUES (?,?,?,?,?,?,?,?)", (uid, email, name, hash_password(pwd), "active", 0, now, now))
            self.conn.execute("INSERT INTO platform_memberships (user_id, org_id, role, created_at) VALUES (?,?,?,?)", (uid, org["id"], "admin", now))
            self.conn.commit()
        self._attach_invites(uid, email)
        self.audit(email, "org.signup", "org", code, {"name": org_name, "trial_days": st["trial_days"]})
        return self._open_session(uid, email, org["id"])

    # ---- members of an organisation (its administrators manage them) ------------------------------
    def _invite_view(self, r) -> dict:
        expired = r["status"] == "pending" and r["expires_at"] < _now()
        return {"id": r["id"], "email": r["email"], "role": r["role"], "status": "expired" if expired else r["status"],
                "expires_at": r["expires_at"], "created_by": r["created_by"], "created_at": r["created_at"]}

    def list_members(self, org_id: str) -> dict:
        with self._lock:
            ms = self.conn.execute("SELECT u.id, u.email, u.name, u.status, u.last_login, m.role, m.created_at FROM platform_memberships m "
                                   "JOIN platform_users u ON u.id=m.user_id WHERE m.org_id=? ORDER BY u.name COLLATE NOCASE, u.email", (org_id,)).fetchall()
            inv = self.conn.execute("SELECT * FROM platform_org_invites WHERE org_id=? AND status='pending' ORDER BY created_at DESC", (org_id,)).fetchall()
        return {"org": self.get_org(org_id),
                "members": [{"id": m["id"], "email": m["email"], "name": m["name"], "status": m["status"], "role": m["role"],
                             "last_login": m["last_login"], "since": m["created_at"]} for m in ms],
                "invites": [self._invite_view(r) for r in inv]}

    def _org_admins_left(self, org_id: str, except_uid: str) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM platform_memberships m JOIN platform_users u ON u.id=m.user_id "
                                 "WHERE m.org_id=? AND m.role='admin' AND u.status='active' AND u.id<>?", (org_id, except_uid)).fetchone()[0]

    def invite_member(self, org_id: str, body: dict, actor: str = "") -> dict:
        """An administrator adds a person: an existing account becomes a member at once; otherwise an invitation
        (link valid 14 days) waits for the person, who creates its account from it.
        -> {"added": member} | {"invite": invite, "invite_token": token (once)}."""
        org = self._org_row(org_id)
        email = str(body.get("email") or "").strip().lower()
        if not _EMAIL.match(email) or len(email) > 200:
            _bad("adresse e-mail invalide")
        role = body.get("role") or "member"
        if role not in ROLES:
            _bad(f"rôle : {list(ROLES)}")
        now = _now()
        with self._lock:
            u = self.conn.execute("SELECT * FROM platform_users WHERE email=?", (email,)).fetchone()
            if u is not None and self.conn.execute("SELECT 1 FROM platform_memberships WHERE user_id=? AND org_id=?", (u["id"], org_id)).fetchone():
                _bad(f"{email} est déjà membre de {org['name']}")
            if u is not None:
                if u["status"] != "active":
                    _bad(f"le compte {email} est désactivé")
                self.conn.execute("INSERT INTO platform_memberships (user_id, org_id, role, created_at) VALUES (?,?,?,?)", (u["id"], org_id, role, now))
                self.conn.execute("UPDATE platform_org_invites SET status='revoked', token_hash=NULL, updated_at=? "
                                  "WHERE org_id=? AND email=? AND status='pending'", (now, org_id, email))
                self.conn.commit()
                self.audit(actor, "org.member.add", "org", org["code"], {"email": email, "role": role})
                return {"added": next(m for m in self.list_members(org_id)["members"] if m["id"] == u["id"])}
            token, iid = secrets.token_urlsafe(24), f"oinv_{uuid.uuid4().hex[:12]}"
            self.conn.execute("UPDATE platform_org_invites SET status='revoked', token_hash=NULL, updated_at=? "
                              "WHERE org_id=? AND email=? AND status='pending'", (now, org_id, email))  # one invitation per person
            self.conn.execute("INSERT INTO platform_org_invites (id, org_id, email, role, token_hash, expires_at, status, created_by, created_at, updated_at) "
                              "VALUES (?,?,?,?,?,?,?,?,?,?)", (iid, org_id, email, role, _tok(token), now + INVITE_TTL, "pending", actor, now, now))
            self.conn.commit()
            r = self.conn.execute("SELECT * FROM platform_org_invites WHERE id=?", (iid,)).fetchone()
        self.audit(actor, "org.member.invite", "org", org["code"], {"email": email, "role": role})
        return {"invite": self._invite_view(r), "invite_token": token}

    def _org_invite(self, org_id: str, iid: str):
        with self._lock:
            r = self.conn.execute("SELECT * FROM platform_org_invites WHERE id=? AND org_id=?", (iid, org_id)).fetchone()
        if r is None or r["status"] != "pending":
            raise ApiError("NOT_FOUND", f"no pending invitation: {iid}")
        return r

    def resend_member_invite(self, org_id: str, iid: str, actor: str = "") -> dict:
        r = self._org_invite(org_id, iid)
        token, now = secrets.token_urlsafe(24), _now()
        with self._lock:
            self.conn.execute("UPDATE platform_org_invites SET token_hash=?, expires_at=?, updated_at=? WHERE id=?", (_tok(token), now + INVITE_TTL, now, iid))
            self.conn.commit()
            r = self.conn.execute("SELECT * FROM platform_org_invites WHERE id=?", (iid,)).fetchone()
        self.audit(actor, "org.member.invite", "org", self._org_row(org_id)["code"], {"email": r["email"], "resent": True})
        return {"invite": self._invite_view(r), "invite_token": token}

    def revoke_member_invite(self, org_id: str, iid: str, actor: str = "") -> None:
        r = self._org_invite(org_id, iid)
        with self._lock:
            self.conn.execute("UPDATE platform_org_invites SET status='revoked', token_hash=NULL, updated_at=? WHERE id=?", (_now(), iid))
            self.conn.commit()
        self.audit(actor, "org.member.revoke_invite", "org", self._org_row(org_id)["code"], {"email": r["email"]})

    def set_member_role(self, org_id: str, uid: str, role: str, actor: str = "") -> dict:
        if role not in ROLES:
            _bad(f"rôle : {list(ROLES)}")
        with self._lock:
            m = self.conn.execute("SELECT role FROM platform_memberships WHERE user_id=? AND org_id=?", (uid, org_id)).fetchone()
            if m is None:
                raise ApiError("NOT_FOUND", f"not a member: {uid}")
            if m["role"] == "admin" and role != "admin" and not self._org_admins_left(org_id, uid):
                _bad("l'organisation doit garder au moins un administrateur")
            self.conn.execute("UPDATE platform_memberships SET role=? WHERE user_id=? AND org_id=?", (role, uid, org_id))
            self.conn.commit()
        self.audit(actor, "org.member.role", "org", self._org_row(org_id)["code"], {"user": self._user_row(uid)["email"], "role": role})
        return next(x for x in self.list_members(org_id)["members"] if x["id"] == uid)

    def remove_member(self, org_id: str, uid: str, actor: str = "") -> None:
        with self._lock:
            m = self.conn.execute("SELECT role FROM platform_memberships WHERE user_id=? AND org_id=?", (uid, org_id)).fetchone()
            if m is None:
                raise ApiError("NOT_FOUND", f"not a member: {uid}")
            if m["role"] == "admin" and not self._org_admins_left(org_id, uid):
                _bad("l'organisation doit garder au moins un administrateur")
            self.conn.execute("DELETE FROM platform_memberships WHERE user_id=? AND org_id=?", (uid, org_id))
            self.conn.execute("DELETE FROM platform_sessions WHERE user_id=? AND org_id=? AND share_id IS NULL", (uid, org_id))
            self.conn.commit()
        self.audit(actor, "org.member.remove", "org", self._org_row(org_id)["code"], {"user": self._user_row(uid)["email"]})

    # ---- joining an organisation from an invitation link ------------------------------------------
    def _join_row(self, token: str):
        with self._lock:
            r = self.conn.execute("SELECT i.*, o.code AS org_code, o.name AS org_name, o.status AS org_status FROM platform_org_invites i "
                                  "JOIN platform_orgs o ON o.id=i.org_id WHERE i.token_hash=? AND i.status='pending'", (_tok(str(token or "")),)).fetchone()
        if r is None or r["expires_at"] < _now() or r["org_status"] != "active":
            raise ApiError("NOT_FOUND", "invitation introuvable ou expirée : demandez-en une nouvelle")
        return r

    def join_info(self, token: str) -> dict:
        r = self._join_row(token)
        with self._lock:
            u = self.conn.execute("SELECT 1 FROM platform_users WHERE email=? AND status='active'", (r["email"],)).fetchone()
        return {"email": r["email"], "org": {"code": r["org_code"], "name": r["org_name"]}, "role": r["role"],
                "invited_by": r["created_by"], "has_account": u is not None}

    def accept_join(self, token: str, body: dict) -> tuple:
        """The invited person joins: its account (created here when it has none) becomes a member with the
        invitation's role; the session opens in that organisation. -> (session token, me)."""
        r = self._join_row(token)
        email = r["email"]
        with self._lock:
            u = self.conn.execute("SELECT * FROM platform_users WHERE email=?", (email,)).fetchone()
        if u is not None:
            if u["status"] != "active" or not check_password(str(body.get("password") or ""), u["pwd"] or ""):
                self.audit(email, "auth.failed", "user", email)
                raise ApiError("UNAUTHENTICATED", "mot de passe incorrect")
            uid = u["id"]
        else:
            name = str(body.get("name") or "").strip()[:120]
            if not name:
                _bad("indiquez votre nom")
            pwd, uid, now = _password(body.get("password")), f"usr_{uuid.uuid4().hex[:12]}", _now()
            with self._lock:
                self.conn.execute("INSERT INTO platform_users (id, email, name, pwd, status, platform_admin, created_at, updated_at) "
                                  "VALUES (?,?,?,?,?,?,?,?)", (uid, email, name, hash_password(pwd), "active", 0, now, now))
                self.conn.commit()
            self.audit(email, "user.create", "user", email, {"joined": r["org_code"]})
            self._attach_invites(uid, email)
        now = _now()
        with self._lock:
            self.conn.execute("INSERT OR IGNORE INTO platform_memberships (user_id, org_id, role, created_at) VALUES (?,?,?,?)", (uid, r["org_id"], r["role"], now))
            self.conn.execute("UPDATE platform_org_invites SET status='accepted', token_hash=NULL, updated_at=? WHERE id=?", (now, r["id"]))
            self.conn.commit()
        self.audit(email, "org.member.join", "org", r["org_code"], {"role": r["role"]})
        return self._open_session(uid, email, r["org_id"])

    # ---- shares: a project of an organisation opened to accounts of other organisations --------------
    def _share_row(self, sid: str):
        with self._lock:
            r = self.conn.execute("SELECT * FROM platform_shares WHERE id=?", (sid,)).fetchone()
        if r is None:
            raise ApiError("NOT_FOUND", f"no such share: {sid}")
        return r

    def _active_share(self, sid: str, user_id: str):
        """The share if it opens its project to this account now (active, not expired, organisation active
        and allowing shares) -> row with org_code / org_name, else None."""
        with self._lock:
            r = self.conn.execute("SELECT s.*, o.code AS org_code, o.name AS org_name, o.status AS org_status, o.share_out "
                                  "FROM platform_shares s JOIN platform_orgs o ON o.id=s.owner_org_id WHERE s.id=?", (sid,)).fetchone()
        if (r is None or r["grantee_user_id"] != user_id or r["status"] != "active" or r["org_status"] != "active"
                or not r["share_out"] or (r["expires_at"] and r["expires_at"] < _now()) or not self._accepts_shares(user_id)):
            return None
        return r

    def _accepts_shares(self, user_id: str) -> bool:
        """False when one of the account's organisations refuses projects shared by other organisations."""
        with self._lock:
            return not self.conn.execute("SELECT 1 FROM platform_memberships m JOIN platform_orgs o ON o.id=m.org_id "
                                         "WHERE m.user_id=? AND o.share_in=0", (user_id,)).fetchone()

    def _share_view(self, r) -> dict:
        with self._lock:
            u = self.conn.execute("SELECT email, name FROM platform_users WHERE id=?", (r["grantee_user_id"],)).fetchone()
            o = self.conn.execute("SELECT code, name FROM platform_orgs WHERE id=?", (r["owner_org_id"],)).fetchone()
            g = self.conn.execute("SELECT o.code, o.name FROM platform_memberships m JOIN platform_orgs o ON o.id=m.org_id "
                                  "WHERE m.user_id=? ORDER BY o.name LIMIT 1", (r["grantee_user_id"],)).fetchone()
        expired = bool(r["expires_at"] and r["expires_at"] < _now())
        status = "expired" if r["status"] == "active" and expired else r["status"]
        if status == "pending" and (r["invite_expires"] or 0) < _now():
            status = "invite_expired"
        return {"id": r["id"], "project_id": r["project_id"], "project_title": r["project_title"], "role": r["role"],
                "include_subprojects": bool(r["include_subprojects"]), "expires_at": r["expires_at"],
                "status": status, "invite_expires": r["invite_expires"] if r["status"] == "pending" else None,
                "grantee": {"id": r["grantee_user_id"], "email": u["email"] if u else r["invite_email"], "name": u["name"] if u else "",
                            "org": {"code": g["code"], "name": g["name"]} if g else None},
                "owner_org": {"id": r["owner_org_id"], "code": o["code"] if o else "", "name": o["name"] if o else ""},
                "created_by": r["created_by"], "created_at": r["created_at"], "updated_at": r["updated_at"]}

    def _share_fields(self, body: dict, base=None) -> tuple:
        role = body.get("role", base["role"] if base else "viewer")
        if role not in SHARE_ROLES:
            _bad(f"rôle : {list(SHARE_ROLES)}")
        subs = bool(body.get("include_subprojects", bool(base["include_subprojects"]) if base else True))
        exp = body.get("expires_at", base["expires_at"] if base else None)
        if exp in ("", None):
            exp = None
        else:
            try:
                exp = float(exp)
            except (TypeError, ValueError):
                _bad("expires_at : un horodatage (secondes) ou vide")
            if exp < _now():
                _bad("la date d'expiration est passée")
        return role, subs, exp

    def list_shares(self, org_id: str, project_id: Optional[str] = None) -> list:
        with self._lock:
            sql, args = "SELECT * FROM platform_shares WHERE owner_org_id=? AND status IN ('active', 'pending')", [org_id]
            if project_id:
                sql += " AND project_id=?"
                args.append(project_id)
            rows = self.conn.execute(sql + " ORDER BY created_at", args).fetchall()
        return [self._share_view(r) for r in rows]

    def create_share(self, org_id: str, project_id: str, project_title: str, body: dict, actor: str = "") -> dict:
        org = self._org_row(org_id)
        if not org["share_out"]:
            raise ApiError("FORBIDDEN", "le partage avec d'autres organisations est désactivé pour cette organisation")
        email = str(body.get("email") or "").strip().lower()
        if not _EMAIL.match(email) or len(email) > 200:
            _bad("adresse e-mail invalide")
        with self._lock:
            u = self.conn.execute("SELECT * FROM platform_users WHERE email=?", (email,)).fetchone()
        if u is not None and u["status"] != "active":
            _bad(f"le compte {email} est désactivé")
        if u is not None:
            with self._lock:
                if self.conn.execute("SELECT 1 FROM platform_memberships WHERE user_id=? AND org_id=?", (u["id"], org_id)).fetchone():
                    _bad(f"{email} est membre de {org['name']} : ses droits viennent de son rôle, pas d'un partage")
            if not self._accepts_shares(u["id"]):
                raise ApiError("FORBIDDEN", f"l'organisation de {email} n'accepte pas les projets partagés par d'autres organisations")
        with self._lock:
            if self.conn.execute("SELECT 1 FROM platform_shares WHERE owner_org_id=? AND project_id=? AND status IN ('active', 'pending') "
                                 "AND (grantee_user_id=? OR invite_email=?)", (org_id, project_id, u["id"] if u else "-", email)).fetchone():
                _bad(f"le projet est déjà partagé avec {email}")
        role, subs, exp = self._share_fields(body)
        sid, now = f"shr_{uuid.uuid4().hex[:12]}", _now()
        token = None if u is not None else secrets.token_urlsafe(24)  # no account yet: an invitation
        with self._lock:
            self.conn.execute("INSERT INTO platform_shares (id, owner_org_id, project_id, project_title, grantee_user_id, role, "
                              "include_subprojects, expires_at, status, created_by, created_at, updated_at, invite_email, invite_hash, "
                              "invite_expires) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (sid, org_id, project_id, project_title[:200], u["id"] if u else "", role, 1 if subs else 0, exp,
                               "active" if u else "pending", actor, now, now, email, _tok(token) if token else None,
                               now + INVITE_TTL if token else None))
            self.conn.commit()
        self.audit(actor, "share.create" if u else "share.invite", "project", f"{org['code']}/{project_id}",
                   {"to": email, "role": role, "subprojects": subs, "expires_at": exp})
        out = self._share_view(self._share_row(sid))
        if token:
            out["invite_token"] = token  # once, for the link (only its hash is kept)
        return out

    def resend_invite(self, org_id: str, sid: str, actor: str = "") -> dict:
        """A new invitation link for a share still waiting for its person (the old link stops working)."""
        r = self._share_row(sid)
        if r["owner_org_id"] != org_id or r["status"] != "pending":
            raise ApiError("NOT_FOUND", f"no pending invitation: {sid}")
        token, now = secrets.token_urlsafe(24), _now()
        with self._lock:
            self.conn.execute("UPDATE platform_shares SET invite_hash=?, invite_expires=?, updated_at=? WHERE id=?",
                              (_tok(token), now + INVITE_TTL, now, sid))
            self.conn.commit()
        self.audit(actor, "share.invite", "project", r["project_id"], {"share": sid, "to": r["invite_email"], "resent": True})
        return dict(self._share_view(self._share_row(sid)), invite_token=token)

    def _invite_row(self, token: str):
        with self._lock:
            r = self.conn.execute("SELECT s.*, o.code AS org_code, o.name AS org_name FROM platform_shares s JOIN platform_orgs o "
                                  "ON o.id=s.owner_org_id WHERE s.invite_hash=? AND s.status='pending'", (_tok(str(token or "")),)).fetchone()
        if r is None or (r["invite_expires"] or 0) < _now():
            raise ApiError("NOT_FOUND", "invitation introuvable ou expirée : demandez-en une nouvelle")
        return r

    def invite_info(self, token: str) -> dict:
        """What the invitation page shows (no session needed: the link is the proof)."""
        r = self._invite_row(token)
        with self._lock:
            u = self.conn.execute("SELECT 1 FROM platform_users WHERE email=? AND status='active'", (r["invite_email"],)).fetchone()
        return {"email": r["invite_email"], "org": {"code": r["org_code"], "name": r["org_name"]}, "project_title": r["project_title"],
                "role": r["role"], "invited_by": r["created_by"], "has_account": u is not None}

    def accept_invite(self, token: str, body: dict) -> tuple:
        """The invited person accepts: its account (created here when it has none, with no organisation of its
        own) gets the share. -> (session token, me)."""
        r = self._invite_row(token)
        email = r["invite_email"]
        with self._lock:
            u = self.conn.execute("SELECT * FROM platform_users WHERE email=?", (email,)).fetchone()
        if u is not None:
            if u["status"] != "active" or not check_password(str(body.get("password") or ""), u["pwd"] or ""):
                self.audit(email, "auth.failed", "user", email)
                raise ApiError("UNAUTHENTICATED", "mot de passe incorrect")
            uid = u["id"]
        else:
            name = str(body.get("name") or "").strip()[:120]
            if not name:
                _bad("indiquez votre nom")
            pwd, uid, now = _password(body.get("password")), f"usr_{uuid.uuid4().hex[:12]}", _now()
            with self._lock:
                self.conn.execute("INSERT INTO platform_users (id, email, name, pwd, status, platform_admin, created_at, updated_at) "
                                  "VALUES (?,?,?,?,?,?,?,?)", (uid, email, name, hash_password(pwd), "active", 0, now, now))
                self.conn.commit()
            self.audit(email, "user.create", "user", email, {"invited": r["id"]})
        with self._lock:
            if self.conn.execute("SELECT 1 FROM platform_memberships WHERE user_id=? AND org_id=?", (uid, r["owner_org_id"])).fetchone():
                _bad(f"{email} est membre de {r['org_name']} : ses droits viennent de son rôle, pas d'un partage")
        if not self._accepts_shares(uid):
            raise ApiError("FORBIDDEN", "votre organisation n'accepte pas les projets partagés par d'autres organisations")
        self._attach_invites(uid, email)
        self.mark_shares_seen(uid, [r["id"]])  # accepted from its link: no notification for it
        self.audit(email, "share.accept", "project", f"{r['org_code']}/{r['project_id']}", {"share": r["id"]})
        return self._open_session(uid, email)

    def _attach_invites(self, uid: str, email: str) -> None:
        """Every invitation waiting for this e-mail goes to its account (an account is its e-mail)."""
        with self._lock:
            self.conn.execute("UPDATE platform_shares SET grantee_user_id=?, status='active', invite_hash=NULL, updated_at=? "
                              "WHERE status='pending' AND invite_email=?", (uid, _now(), email))
            self.conn.commit()

    def _open_session(self, uid: str, email: str, org_id: Optional[str] = None) -> tuple:
        """A new session: in one of the account's organisations, or — an account with none (a person invited
        on projects of other organisations) — as the guest of its first share."""
        orgs = self._active_orgs(uid)
        share_id = None
        if orgs:
            org = next((o for o in orgs if o["id"] == org_id), None) if org_id else None
            if org_id and org is None:
                raise ApiError("FORBIDDEN", "organisation non accessible pour ce compte")
            org = org or self._last_org(uid, orgs)
            org_id = org["id"]
        else:
            shares = self.received_share_rows(uid)
            if not shares:
                raise ApiError("FORBIDDEN", "ce compte n'appartient à aucune organisation active et n'a aucun projet partagé")
            org_id, share_id = shares[0]["owner_org_id"], shares[0]["id"]
        token, now = secrets.token_urlsafe(32), _now()
        with self._lock:
            self.conn.execute("DELETE FROM platform_sessions WHERE expires_at<? OR last_seen<?", (now, now - SESSION_IDLE))
            self.conn.execute("INSERT INTO platform_sessions (token_hash, user_id, org_id, share_id, created_at, expires_at, last_seen) "
                              "VALUES (?,?,?,?,?,?,?)", (_tok(token), uid, org_id, share_id, now, now + SESSION_TTL, now))
            self.conn.execute("UPDATE platform_users SET last_login=? WHERE id=?", (now, uid))
            if not share_id:
                self.conn.execute("INSERT OR REPLACE INTO platform_meta (key, value) VALUES (?, ?)", (f"last_org:{uid}", org_id))
            self.conn.commit()
        return token, self.resolve(token)

    def update_share(self, org_id: str, sid: str, body: dict, actor: str = "") -> dict:
        r = self._share_row(sid)
        if r["owner_org_id"] != org_id or r["status"] not in ("active", "pending"):
            raise ApiError("NOT_FOUND", f"no such share: {sid}")
        role, subs, exp = self._share_fields(body, r)
        with self._lock:
            self.conn.execute("UPDATE platform_shares SET role=?, include_subprojects=?, expires_at=?, updated_at=? WHERE id=?",
                              (role, 1 if subs else 0, exp, _now(), sid))
            self.conn.commit()
        self.audit(actor, "share.update", "project", r["project_id"], {"share": sid, "role": role, "subprojects": subs, "expires_at": exp})
        return self._share_view(self._share_row(sid))

    def revoke_share(self, org_id: str, sid: str, actor: str = "") -> None:
        r = self._share_row(sid)
        if r["owner_org_id"] != org_id:
            raise ApiError("NOT_FOUND", f"no such share: {sid}")
        with self._lock:
            self.conn.execute("UPDATE platform_shares SET status='revoked', updated_at=? WHERE id=?", (_now(), sid))
            self.conn.execute("DELETE FROM platform_sessions WHERE share_id=?", (sid,))  # the guest's session ends now
            self.conn.commit()
        self.audit(actor, "share.revoke", "project", r["project_id"], {"share": sid})

    def revoke_project_shares(self, org_id: str, project_id: str, actor: str = "") -> int:
        """The project is deleted: its shares end."""
        n = 0
        for s in self.list_shares(org_id, project_id):
            self.revoke_share(org_id, s["id"], actor)
            n += 1
        return n

    def received_shares(self, user_id: str) -> list:
        with self._lock:
            rows = self.conn.execute("SELECT id FROM platform_shares WHERE grantee_user_id=? AND status='active' ORDER BY created_at",
                                     (user_id,)).fetchall()
        out = []
        for r in rows:
            sh = self._active_share(r["id"], user_id)
            if sh is not None:
                out.append({"id": sh["id"], "project_id": sh["project_id"], "project_title": sh["project_title"], "role": sh["role"],
                            "org": {"code": sh["org_code"], "name": sh["org_name"]}, "expires_at": sh["expires_at"],
                            "include_subprojects": bool(sh["include_subprojects"]), "shared_by": sh["created_by"],
                            "new": not sh["notified_at"]})
        return out

    def mark_shares_seen(self, user_id: str, ids) -> None:
        """The person was notified of these shares (no new notification for them)."""
        ids = [str(i) for i in ids if isinstance(i, str)][:200] if isinstance(ids, list) else []
        if not ids:
            return
        with self._lock:
            self.conn.execute(f"UPDATE platform_shares SET notified_at=? WHERE grantee_user_id=? AND notified_at IS NULL "
                              f"AND id IN ({','.join('?' * len(ids))})", [_now(), user_id, *ids])
            self.conn.commit()

    def enter_share(self, token: str, sid: str) -> dict:
        """The session opens a project shared with this account (guest of its organisation)."""
        me = self.resolve(token)
        if me is None:
            raise ApiError("UNAUTHENTICATED", "session expirée")
        sh = self._active_share(sid, me["user"]["id"])
        if sh is None:
            raise ApiError("NOT_FOUND", "partage introuvable ou expiré")
        with self._lock:
            self.conn.execute("UPDATE platform_sessions SET org_id=?, share_id=? WHERE token_hash=?", (sh["owner_org_id"], sid, me["token_hash"]))
            self.conn.commit()
        self.audit(me["user"]["email"], "share.enter", "project", f"{sh['org_code']}/{sh['project_id']}", {"role": sh["role"]})
        return self.resolve(token)

    def leave_share(self, token: str) -> dict:
        me = self.resolve(token)
        if me is None:
            raise ApiError("UNAUTHENTICATED", "session expirée")
        if not me["orgs"]:
            raise ApiError("FORBIDDEN", "ce compte n'appartient à aucune organisation active")
        org = self._last_org(me["user"]["id"], me["orgs"])
        with self._lock:
            self.conn.execute("UPDATE platform_sessions SET org_id=?, share_id=NULL WHERE token_hash=?", (org["id"], me["token_hash"]))
            self.conn.commit()
        return self.resolve(token)


def public_me(me: dict) -> dict:
    return {k: me.get(k) for k in ("user", "org", "role", "orgs", "guest", "shared", "rights")}


# ---- rights of a member in its organisation (EtapX Admin roles, applied by the server) --------------
LEVELS = ("none", "read", "write", "admin")
LEVEL_RANK = {lv: i for i, lv in enumerate(LEVELS)}
DEFAULT_MEMBER_ROLE = "engineer"  # a member without an EtapX Admin account in its organisation


def _role_rights(store, role_ids) -> list:
    from . import admin as AD

    out = []
    with store._lock:
        for rid in role_ids:
            r = store.conn.execute("SELECT rights_json FROM admin_roles WHERE id=?", (rid,)).fetchone()
            if r is not None:
                out.append(json.loads(r["rights_json"] or "{}"))
            elif rid in AD.ROLES:
                out.append(dict(AD.ROLES[rid]))
    return out


def _max_rights(rights_list, keys) -> dict:
    return {k: max((rl.get(k, "none") for rl in rights_list), key=lambda lv: LEVEL_RANK.get(lv, 0), default="none") for k in keys}


def member_scope(store, me: dict) -> Optional[dict]:
    """A member with an EtapX Admin account: the projects it may see and its rights per project.
    -> None (no restriction: organisation admin, guest, member without account) or
       {hidden: {project ids placed in an environment it is not a member of}, env_of: {project: env},
        env_rights: {env: {right: level}}}.
    Projects placed in no environment stay visible to every member (with its highest rights)."""
    from . import admin as AD

    if me.get("role") == "admin" or me.get("guest"):
        return None
    with store._lock:
        u = store.conn.execute("SELECT * FROM admin_users WHERE email=? COLLATE NOCASE", (me["user"]["email"],)).fetchone()
        if u is None or u["status"] != "active":
            return None
        ms = {r["env_id"]: r["role"] for r in store.conn.execute("SELECT env_id, role FROM admin_memberships WHERE user_id=?", (u["id"],)).fetchall()}
        placed = {r["project_id"]: r["env_id"] for r in store.conn.execute("SELECT project_id, env_id FROM admin_project_env").fetchall()}
    return {"hidden": {p for p, e in placed.items() if e not in ms}, "env_of": placed,
            "env_rights": {e: _max_rights(_role_rights(store, [rid]), AD.RIGHT_KEYS) for e, rid in ms.items()}}


def rights_for(store, me: dict) -> dict:
    """{right key: level} of the session in its organisation:
    - organisation administrator (platform membership role admin): every right at "admin";
    - member: the rights of its EtapX Admin roles (account with the same e-mail in the organisation; the
      highest level of its roles, every environment together); a disabled account: no access; no
      account: the rights of the role « engineer »."""
    from . import admin as AD

    keys = AD.RIGHT_KEYS
    if me.get("role") == "admin":
        return {k: "admin" for k in keys}
    with store._lock:
        u = store.conn.execute("SELECT * FROM admin_users WHERE email=? COLLATE NOCASE", (me["user"]["email"],)).fetchone()
        if u is not None and u["status"] != "active":
            return {k: "none" for k in keys}
        role_ids = [r["role"] for r in store.conn.execute("SELECT role FROM admin_memberships WHERE user_id=?", (u["id"],)).fetchall()] if u else []
        rows = [store.conn.execute("SELECT rights_json FROM admin_roles WHERE id=?", (rid,)).fetchone() for rid in role_ids]
    rights_list = [json.loads(r["rights_json"] or "{}") for r in rows if r is not None]
    if not rights_list:
        base = AD.ROLES.get(DEFAULT_MEMBER_ROLE) or {}
        with store._lock:
            r = store.conn.execute("SELECT rights_json FROM admin_roles WHERE id=?", (DEFAULT_MEMBER_ROLE,)).fetchone()
        rights_list = [json.loads(r["rights_json"]) if r is not None else base]
    out = {}
    for k in keys:
        out[k] = max((rl.get(k, "none") for rl in rights_list), key=lambda lv: LEVEL_RANK.get(lv, 0))
    return out


def default_platform_path(db: str) -> str:
    """etapx-platform.sqlite next to the given database (ELECTRA_PLATFORM_DB overrides)."""
    if os.environ.get("ELECTRA_PLATFORM_DB"):
        return os.environ["ELECTRA_PLATFORM_DB"]
    return str(Path(db).resolve().parent / "etapx-platform.sqlite")


# ---- per-request organisation (api.py) -------------------------------------------------------------
_local = threading.local()


class Tenant:
    """The objects of one organisation: its Store, its command pipeline, its assistant."""

    def __init__(self, org_id: str, store, pipeline, assistant=None):
        self.org_id, self.store, self.pipeline = org_id, store, pipeline
        self._assistant = assistant
        self._alock = threading.Lock()

    def get_assistant(self):
        with self._alock:
            if self._assistant is None:
                from .assistant.agent import Assistant

                self._assistant = Assistant(self.store, self.pipeline)
            return self._assistant


class Tenants:
    """One Tenant per organisation, opened on its first request and kept (the Store keeps its connection)."""

    def __init__(self, platform: "Platform", assistant=None):
        self.platform = platform
        self._shared_assistant = assistant  # tests: one fake assistant for every organisation
        self._by_org = {}
        self._lock = threading.Lock()

    def get(self, org_id: str) -> Tenant:
        with self._lock:
            t = self._by_org.get(org_id)
            if t is None:
                from .pipeline import CommandPipeline
                from .store import Store
                from .trace import service as trace_service

                store = Store(self.platform.org_db_path(org_id))
                trace_service.migrate(store)  # EtapX Trace tables, as at server start in single mode
                t = Tenant(org_id, store, CommandPipeline(store), self._shared_assistant)
                self._by_org[org_id] = t
            return t

    def forget_assistants(self, keep: Optional[Tenant] = None) -> None:
        """The assistant settings changed (engine, key): the other organisations rebuild theirs."""
        with self._lock:
            for t in self._by_org.values():
                if t is not keep and self._shared_assistant is None:
                    t._assistant = None

    def close(self) -> None:
        with self._lock:
            for t in self._by_org.values():
                try:
                    t.store.close()
                except Exception:  # noqa: BLE001
                    pass
            self._by_org.clear()


def bind(tenant: Tenant, me: dict) -> None:
    _local.tenant, _local.me = tenant, me


def unbind() -> None:
    _local.tenant = _local.me = None


def current() -> Tenant:
    t = getattr(_local, "tenant", None)
    if t is None:
        raise RuntimeError("no organisation bound to this request")
    return t


def current_me() -> Optional[dict]:
    return getattr(_local, "me", None)


class Proxy:
    """Stands for the Store / pipeline of the organisation of the current request: the code of the
    modules is unchanged (store.conn, store._lock, store.load_project()...), each request sees only
    its organisation's objects."""

    __slots__ = ("_resolve",)

    def __init__(self, resolve):
        object.__setattr__(self, "_resolve", resolve)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "_resolve")(), name)

    def __setattr__(self, name, value):
        setattr(object.__getattribute__(self, "_resolve")(), name, value)


# ---- invitation e-mails (optional): an SMTP server given by the environment -------------------------
# ETAPX_SMTP_HOST (required to send), ETAPX_SMTP_PORT (587), ETAPX_SMTP_USER, ETAPX_SMTP_PASSWORD,
# ETAPX_SMTP_FROM (default: the user), ETAPX_SMTP_TLS = starttls (default) | ssl | none.
# Without ETAPX_SMTP_HOST nothing is sent: the person who shares copies the invitation link.
def mail_configured() -> bool:
    return bool(os.environ.get("ETAPX_SMTP_HOST"))


def send_invitation(to: str, link: str, info: dict, inviter: str = "") -> tuple:
    """-> (sent, error message or ""). Never raises: the share exists either way."""
    roles_fr = {"viewer": "lecteur", "commenter": "commentateur", "contributor": "contributeur", "editor": "éditeur"}
    org, title, role = info["org"]["name"], info["project_title"], info["role"]
    who = f" ({inviter})" if inviter else ""
    return _send_mail(to, f"{org} vous invite sur « {title} » — EtapX / {org} invites you to “{title}”",
                      f"Bonjour,\n\n{org}{who} partage avec vous le projet « {title} » dans EtapX (rôle : {roles_fr.get(role, role)}).\n"
                      f"Ouvrez ce lien pour l'accepter (et créer votre compte si vous n'en avez pas) — il est valable 14 jours :\n\n{link}\n\n"
                      f"Hello,\n\n{org}{who} shares the project “{title}” with you in EtapX (role: {role}).\n"
                      f"Open this link to accept it (and create your account if you have none) — valid for 14 days:\n\n{link}\n")


def send_member_invitation(to: str, link: str, org: str, role: str, inviter: str = "") -> tuple:
    """An organisation invites a person to become a member. -> (sent, error or ""); never raises."""
    who = f" ({inviter})" if inviter else ""
    role_fr = {"admin": "administrateur", "member": "membre"}.get(role, role)
    return _send_mail(to, f"Rejoignez {org} sur EtapX / Join {org} on EtapX",
                      f"Bonjour,\n\n{org}{who} vous invite à rejoindre son organisation dans EtapX (rôle : {role_fr}).\n"
                      f"Ouvrez ce lien pour accepter (et créer votre compte si vous n'en avez pas) — il est valable 14 jours :\n\n{link}\n\n"
                      f"Hello,\n\n{org}{who} invites you to join its organisation in EtapX (role: {role}).\n"
                      f"Open this link to accept (and create your account if you have none) — valid for 14 days:\n\n{link}\n")


def _send_mail(to: str, subject: str, text: str) -> tuple:
    if not mail_configured():
        return False, ""
    import smtplib
    from email.message import EmailMessage

    env = os.environ.get
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = env("ETAPX_SMTP_FROM") or env("ETAPX_SMTP_USER") or "etapx@localhost"
    msg["To"] = to
    msg.set_content(text)
    try:
        tls, port = (env("ETAPX_SMTP_TLS") or "starttls").lower(), int(env("ETAPX_SMTP_PORT") or (465 if (env("ETAPX_SMTP_TLS") or "").lower() == "ssl" else 587))
        cls = smtplib.SMTP_SSL if tls == "ssl" else smtplib.SMTP
        with cls(env("ETAPX_SMTP_HOST"), port, timeout=15) as smtp:
            if tls == "starttls":
                smtp.starttls()
            if env("ETAPX_SMTP_USER"):
                smtp.login(env("ETAPX_SMTP_USER"), env("ETAPX_SMTP_PASSWORD") or "")
            smtp.send_message(msg)
        return True, ""
    except Exception as exc:  # noqa: BLE001 — reported to the person who shares; the link still works
        return False, f"{exc.__class__.__name__}: {exc}"


def guest_scope() -> Optional[dict]:
    """The AI assistant of a request made as a guest (a project shared by another organisation): the projects
    it may reach and the share's role (assistant/agent.py SCOPE_HOOK). None = not a guest: no limit."""
    me = current_me()
    g = me.get("guest") if me else None
    if not g:
        return None
    from . import manage as G

    st = current().store
    allowed = {g["project_id"]}
    if g.get("include_subprojects"):
        try:
            allowed |= set(G._descendants(st, g["project_id"]))
        except Exception:  # noqa: BLE001 — deleted meanwhile
            pass
    live = {p["id"] for p in st.list_projects(include_archived=False, include_manage=True)}
    return {"projects": allowed & live, "rank": SHARE_RANK.get(g["role"], 0), "role": g["role"]}
