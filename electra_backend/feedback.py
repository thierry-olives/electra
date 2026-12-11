"""EtapX collaborative space: feature requests and bug reports (platform level, every organisation).

A request is written by a signed-in account (from the account menu of the title bar, page /feedback.html)
and kept in the PLATFORM database (etapx-platform.sqlite), not in an organisation's one: the platform
administrators (ETAP) handle the requests of every organisation in one list (/platform.html → Requests).

    platform_requests        id req_..., number (#1, #2... for people), kind (feature | bug | vision), title, description,
                             product (an EtapX module, the platform, the AI assistant, other), severity (bugs),
                             visibility (public | private), state (lifecycle below), votes (count), origin
                             (author account, name, e-mail, organisation id / code / name — copied when written),
                             version (optimistic concurrency), created / updated
    platform_request_votes   (request, account): one vote per account, taken back at will
    platform_request_events  history: created, edited, visibility, transition (from → to, comment), by whom

Rules (deterministic, here — not in the interface):
- a PRIVATE request is seen by its author and the platform administrators only; a PUBLIC one by every
  signed-in account (the author's e-mail is shown to the administrators only);
- every account may vote once for a public request that is still open (not in a final state) and take its
  vote back (also once closed); a private request takes no vote;
- the author edits its request (title, description, product, kind, severity) while it is « submitted »,
  and changes its visibility at any time; an administrator may change everything;
- states change by the transitions of the lifecycle only: the administrators move a request along it;
  the author may withdraw its request while nobody works on it yet. A refusal or a duplicate needs a
  comment (shown to the people who see the request).
"""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import Optional

from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS platform_requests (
    id TEXT PRIMARY KEY,
    number INTEGER NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    product TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT '',
    visibility TEXT NOT NULL DEFAULT 'public',
    state TEXT NOT NULL,
    votes INTEGER NOT NULL DEFAULT 0,
    author_user_id TEXT NOT NULL,
    author_name TEXT NOT NULL DEFAULT '',
    author_email TEXT NOT NULL DEFAULT '',
    org_id TEXT NOT NULL DEFAULT '',
    org_code TEXT NOT NULL DEFAULT '',
    org_name TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS platform_requests_author ON platform_requests(author_user_id);
CREATE TABLE IF NOT EXISTS platform_request_votes (
    request_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    PRIMARY KEY (request_id, user_id)
);
CREATE TABLE IF NOT EXISTS platform_request_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL,
    at REAL NOT NULL,
    actor_user_id TEXT NOT NULL DEFAULT '',
    actor_name TEXT NOT NULL DEFAULT '',
    actor_admin INTEGER NOT NULL DEFAULT 0,
    action TEXT NOT NULL,
    from_state TEXT NOT NULL DEFAULT '',
    to_state TEXT NOT NULL DEFAULT '',
    comment TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS platform_request_events_req ON platform_request_events(request_id);
"""

KINDS = ("feature", "bug", "vision")  # vision: the author shares its view of where the product should go
VISIBILITIES = ("public", "private")
SEVERITIES = ("", "minor", "major", "critical", "blocking")
# what a request is about: EtapX as a whole (a vision, mostly), the modules of EtapX (admin.MODULES), the
# platform (account, organisations, sharing), the AI assistant, something else
PRODUCTS = ("global", "design", "catalog", "warehouse", "insight", "manage", "manufacturing", "trace", "admin",
            "platform", "assistant", "other")

# ---- the lifecycle of a request ---------------------------------------------------------------------
# category as in lifecycle.py (new | review | in_progress | done | cancelled); final = closed (no vote)
STATES = {
    "submitted":    {"category": "new",         "final": False, "initial": True},
    "under_review": {"category": "review",      "final": False},
    "accepted":     {"category": "in_progress", "final": False},
    "in_progress":  {"category": "in_progress", "final": False},
    "done":         {"category": "done",        "final": True},
    "rejected":     {"category": "cancelled",   "final": True},
    "duplicate":    {"category": "cancelled",   "final": True},
    "withdrawn":    {"category": "cancelled",   "final": True},
}
STATE_ORDER = tuple(STATES)
INITIAL = "submitted"
# (from, to): {by: admin | author, kind: promote | demote, comment: required?}
TRANSITIONS = {
    ("submitted", "under_review"): {"by": "admin", "kind": "promote"},
    ("submitted", "accepted"): {"by": "admin", "kind": "promote"},
    ("submitted", "rejected"): {"by": "admin", "kind": "promote", "comment": True},
    ("submitted", "duplicate"): {"by": "admin", "kind": "promote", "comment": True},
    ("submitted", "withdrawn"): {"by": "author", "kind": "promote"},
    ("under_review", "accepted"): {"by": "admin", "kind": "promote"},
    ("under_review", "rejected"): {"by": "admin", "kind": "promote", "comment": True},
    ("under_review", "duplicate"): {"by": "admin", "kind": "promote", "comment": True},
    ("under_review", "submitted"): {"by": "admin", "kind": "demote"},
    ("under_review", "withdrawn"): {"by": "author", "kind": "promote"},
    ("accepted", "in_progress"): {"by": "admin", "kind": "promote"},
    ("accepted", "under_review"): {"by": "admin", "kind": "demote"},
    ("accepted", "rejected"): {"by": "admin", "kind": "promote", "comment": True},
    ("in_progress", "done"): {"by": "admin", "kind": "promote"},
    ("in_progress", "accepted"): {"by": "admin", "kind": "demote"},
    ("done", "in_progress"): {"by": "admin", "kind": "demote", "comment": True},     # reopened
    ("rejected", "under_review"): {"by": "admin", "kind": "demote"},
    ("duplicate", "under_review"): {"by": "admin", "kind": "demote"},
    ("withdrawn", "submitted"): {"by": "admin", "kind": "demote"},
}
SORTS = ("votes", "recent", "updated", "number")
TITLE_MAX, TEXT_MAX, COMMENT_MAX = 160, 8000, 2000


def _bad(msg: str):
    raise ApiError("VALIDATION_ERROR", msg)


def _now() -> float:
    return time.time()


def lifecycle() -> dict:
    """The lifecycle of the requests (shown by the pages: states, transitions, who moves them)."""
    return {"initial": INITIAL, "states": [{"key": k, **v, "initial": bool(v.get("initial"))} for k, v in STATES.items()],
            "transitions": [{"from": f, "to": t, "by": d["by"], "kind": d["kind"], "comment_required": bool(d.get("comment"))}
                            for (f, t), d in TRANSITIONS.items()]}


class Requests:
    """Requests of the collaborative space, in the platform database (tenancy.Platform)."""

    def __init__(self, platform):
        self.platform = platform
        self.conn, self._lock = platform.conn, platform._lock
        with self._lock:
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    # ---- who is asking ----------------------------------------------------------------------------
    def origin(self, me: dict) -> dict:
        """The author of a request: the account and ITS organisation (a guest session is bound to the
        organisation that shared a project: the author's own organisation is its home one)."""
        user = me["user"]
        if not me.get("guest"):
            org = me["org"]
        elif me.get("home_org"):
            org = me["home_org"]
        else:
            orgs = me.get("orgs") or []
            org = self.platform._last_org(user["id"], orgs) if orgs else {"id": "", "code": "", "name": ""}
        return {"user_id": user["id"], "name": user.get("name") or "", "email": user.get("email") or "",
                "org_id": org.get("id") or "", "org_code": org.get("code") or "", "org_name": org.get("name") or ""}

    @staticmethod
    def is_admin(me: dict) -> bool:
        return bool(me and me["user"].get("platform_admin"))

    # ---- reading ----------------------------------------------------------------------------------
    def _row(self, rid: str):
        with self._lock:
            r = self.conn.execute("SELECT * FROM platform_requests WHERE id=?", (rid,)).fetchone()
        if r is None:
            raise ApiError("NOT_FOUND", f"no such request: {rid}")
        return r

    def _visible_row(self, rid: str, me: dict):
        r = self._row(rid)
        if r["visibility"] != "public" and r["author_user_id"] != me["user"]["id"] and not self.is_admin(me):
            raise ApiError("NOT_FOUND", f"no such request: {rid}")  # a private request does not exist for others
        return r

    def _view(self, r, me: dict, voted: Optional[bool] = None) -> dict:
        uid, admin = me["user"]["id"], self.is_admin(me)
        mine = r["author_user_id"] == uid
        if voted is None:
            with self._lock:
                voted = bool(self.conn.execute("SELECT 1 FROM platform_request_votes WHERE request_id=? AND user_id=?",
                                               (r["id"], uid)).fetchone())
        final = STATES.get(r["state"], {}).get("final", False)
        author = {"name": r["author_name"] or r["author_email"].split("@")[0], "org": {"id": r["org_id"], "code": r["org_code"], "name": r["org_name"]}}
        if admin or mine:
            author["email"] = r["author_email"]  # personal data: to the administrators and the author only
        return {"id": r["id"], "number": r["number"], "kind": r["kind"], "title": r["title"], "description": r["description"],
                "product": r["product"], "severity": r["severity"], "visibility": r["visibility"], "state": r["state"],
                "category": STATES.get(r["state"], {}).get("category", ""), "final": final,
                "votes": r["votes"], "voted": voted, "mine": mine, "author": author, "version": r["version"],
                "created_at": r["created_at"], "updated_at": r["updated_at"],
                "can_vote": r["visibility"] == "public" and not final,
                "can_edit": admin or (mine and r["state"] == INITIAL),
                "can_change_visibility": admin or mine,
                "transitions": self._allowed(r, me)}

    def _allowed(self, r, me: dict) -> list:
        admin, mine = self.is_admin(me), r["author_user_id"] == me["user"]["id"]
        return [{"to": t, "kind": d["kind"], "comment_required": bool(d.get("comment"))}
                for (f, t), d in TRANSITIONS.items() if f == r["state"] and ((d["by"] == "admin" and admin) or (d["by"] == "author" and mine))]

    def list(self, me: dict, q: Optional[dict] = None) -> dict:
        """The requests the session may see, filtered and sorted.
        q: scope (all | mine | public | voted), kind, product, state (a key or 'open' | 'closed'), visibility,
           org (code), text, sort (votes | recent | updated | number), limit."""
        q = q or {}
        uid, admin = me["user"]["id"], self.is_admin(me)
        where, args = [], []
        if not admin:
            where.append("(r.visibility='public' OR r.author_user_id=?)")
            args.append(uid)
        scope = q.get("scope") or "all"
        if scope == "mine":
            where.append("r.author_user_id=?")
            args.append(uid)
        elif scope == "public":
            where.append("r.visibility='public'")
        elif scope == "voted":
            where.append("v.user_id IS NOT NULL")
        for key, col, allowed in (("kind", "kind", KINDS), ("product", "product", PRODUCTS), ("visibility", "visibility", VISIBILITIES)):
            v = q.get(key)
            if v:
                if v not in allowed:
                    _bad(f"{key} : {list(allowed)}")
                where.append(f"r.{col}=?")
                args.append(v)
        st = q.get("state")
        if st in ("open", "closed"):
            keys = [k for k, d in STATES.items() if d["final"] == (st == "closed")]
            where.append("r.state IN (" + ",".join("?" * len(keys)) + ")")
            args += keys
        elif st:
            if st not in STATES:
                _bad(f"state : {list(STATES)} | open | closed")
            where.append("r.state=?")
            args.append(st)
        if q.get("org"):
            where.append("r.org_code=? COLLATE NOCASE")
            args.append(str(q["org"]))
        text = str(q.get("text") or "").strip()
        if text:
            m = re.fullmatch(r"#?(\d+)", text)
            if m:
                where.append("r.number=?")
                args.append(int(m.group(1)))
            else:
                like = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                where.append("(r.title LIKE ? ESCAPE '\\' OR r.description LIKE ? ESCAPE '\\' OR r.org_name LIKE ? ESCAPE '\\' OR r.author_name LIKE ? ESCAPE '\\')")
                args += [like] * 4
        sort = q.get("sort") or "votes"
        if sort not in SORTS:
            _bad(f"sort : {list(SORTS)}")
        order = {"votes": "r.votes DESC, r.updated_at DESC", "recent": "r.created_at DESC", "updated": "r.updated_at DESC",
                 "number": "r.number DESC"}[sort]
        limit = max(1, min(int(q.get("limit") or 500), 2000))
        sql = ("SELECT r.*, v.user_id AS my_vote FROM platform_requests r LEFT JOIN platform_request_votes v "
               "ON v.request_id=r.id AND v.user_id=? " + ("WHERE " + " AND ".join(where) if where else "") + f" ORDER BY {order} LIMIT ?")
        with self._lock:
            rows = self.conn.execute(sql, (uid, *args, limit)).fetchall()
        items = [self._view(r, me, voted=r["my_vote"] is not None) for r in rows]
        return {"requests": items, "counts": self.counts(me)}

    def counts(self, me: dict) -> dict:
        """Numbers per state / kind / product (what the session may see) — the administrators' filters."""
        uid, admin = me["user"]["id"], self.is_admin(me)
        cond, args = ("", ()) if admin else ("WHERE visibility='public' OR author_user_id=?", (uid,))
        out = {}
        with self._lock:
            for col in ("state", "kind", "product", "visibility"):
                out[col] = {r[0]: r[1] for r in self.conn.execute(f"SELECT {col}, COUNT(*) FROM platform_requests {cond} GROUP BY {col}", args).fetchall()}
            out["total"] = self.conn.execute(f"SELECT COUNT(*) FROM platform_requests {cond}", args).fetchone()[0]
            if admin:
                out["org"] = {r[0] or "—": r[1] for r in self.conn.execute("SELECT org_code, COUNT(*) FROM platform_requests GROUP BY org_code").fetchall()}
        return out

    def get(self, rid: str, me: dict) -> dict:
        r = self._visible_row(rid, me)
        out = self._view(r, me)
        with self._lock:
            ev = self.conn.execute("SELECT * FROM platform_request_events WHERE request_id=? ORDER BY id", (rid,)).fetchall()
        out["history"] = [{"at": e["at"], "action": e["action"], "from": e["from_state"], "to": e["to_state"], "comment": e["comment"],
                           "by": {"name": e["actor_name"], "admin": bool(e["actor_admin"])}, "data": json.loads(e["data_json"] or "{}")}
                          for e in ev]
        return out

    # ---- writing ----------------------------------------------------------------------------------
    def _event(self, rid: str, me: dict, action: str, frm: str = "", to: str = "", comment: str = "", data: Optional[dict] = None) -> None:
        self.conn.execute("INSERT INTO platform_request_events (request_id, at, actor_user_id, actor_name, actor_admin, action, from_state, "
                          "to_state, comment, data_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (rid, _now(), me["user"]["id"], me["user"].get("name") or me["user"].get("email") or "", 1 if self.is_admin(me) else 0,
                           action, frm, to, comment, json.dumps(data or {}, ensure_ascii=False)))

    @staticmethod
    def _fields(body: dict, base=None) -> dict:
        def pick(key, allowed, default):
            v = body.get(key, base[key] if base is not None else default)
            v = "" if v is None else str(v)
            if v not in allowed:
                _bad(f"{key} : {[a for a in allowed if a]}")
            return v

        title = str(body.get("title", base["title"] if base is not None else "") or "").strip()
        if not title:
            _bad("titre obligatoire")
        if len(title) > TITLE_MAX:
            _bad(f"titre : {TITLE_MAX} caractères au plus")
        desc = str(body.get("description", base["description"] if base is not None else "") or "").strip()
        if len(desc) > TEXT_MAX:
            _bad(f"description : {TEXT_MAX} caractères au plus")
        if not (body.get("product") or (base["product"] if base is not None else "")):
            _bad("produit concerné obligatoire")
        kind = pick("kind", KINDS, "feature")
        sev = pick("severity", SEVERITIES, "")
        return {"title": title, "description": desc, "kind": kind, "product": pick("product", PRODUCTS, ""),
                "severity": sev if kind == "bug" else "", "visibility": pick("visibility", VISIBILITIES, "public")}

    def create(self, me: dict, body: dict) -> dict:
        f = self._fields(body)
        o = self.origin(me)
        rid, now = f"req_{uuid.uuid4().hex[:12]}", _now()
        with self._lock:
            number = (self.conn.execute("SELECT MAX(number) FROM platform_requests").fetchone()[0] or 0) + 1
            self.conn.execute("INSERT INTO platform_requests (id, number, kind, title, description, product, severity, visibility, state, votes, "
                              "author_user_id, author_name, author_email, org_id, org_code, org_name, version, created_at, updated_at) "
                              "VALUES (?,?,?,?,?,?,?,?,?,0,?,?,?,?,?,?,1,?,?)",
                              (rid, number, f["kind"], f["title"], f["description"], f["product"], f["severity"], f["visibility"], INITIAL,
                               o["user_id"], o["name"], o["email"], o["org_id"], o["org_code"], o["org_name"], now, now))
            self._event(rid, me, "created", to=INITIAL, data={"visibility": f["visibility"]})
            self.conn.commit()
        self.platform.audit(o["email"], "request.create", "request", f"#{number}",
                            {"kind": f["kind"], "product": f["product"], "visibility": f["visibility"], "org": o["org_code"]})
        return self.get(rid, me)

    def _check_version(self, r, body: dict) -> None:
        v = body.get("version")
        if v is not None and int(v) != r["version"]:
            raise ApiError("CONCURRENT_MODIFICATION", "la demande a été modifiée entre-temps : rechargée")

    def update(self, rid: str, me: dict, body: dict) -> dict:
        """The author (while submitted: content; any time: visibility) or an administrator (everything)."""
        r = self._visible_row(rid, me)
        admin, mine = self.is_admin(me), r["author_user_id"] == me["user"]["id"]
        if not (admin or mine):
            raise ApiError("FORBIDDEN", "seul l'auteur ou un administrateur de la plateforme modifie une demande")
        self._check_version(r, body)
        f = self._fields(body, r)
        content = [k for k in ("title", "description", "kind", "product", "severity") if f[k] != r[k]]
        if content and not admin and r["state"] != INITIAL:
            raise ApiError("FORBIDDEN", "la demande est en cours de traitement : son contenu ne se modifie plus")
        if not content and f["visibility"] == r["visibility"]:
            return self.get(rid, me)
        with self._lock:
            self.conn.execute("UPDATE platform_requests SET title=?, description=?, kind=?, product=?, severity=?, visibility=?, "
                              "version=version+1, updated_at=? WHERE id=?",
                              (f["title"], f["description"], f["kind"], f["product"], f["severity"], f["visibility"], _now(), rid))
            if content:
                self._event(rid, me, "edited", data={k: {"from": r[k], "to": f[k]} for k in content if k != "description"} | (
                    {"description": "changed"} if "description" in content else {}))
            if f["visibility"] != r["visibility"]:
                self._event(rid, me, "visibility", data={"from": r["visibility"], "to": f["visibility"]})
            self.conn.commit()
        self.platform.audit(me["user"]["email"], "request.update", "request", f"#{r['number']}",
                            {"fields": content} | ({"visibility": f["visibility"]} if f["visibility"] != r["visibility"] else {}))
        return self.get(rid, me)

    def vote(self, rid: str, me: dict, on: bool) -> dict:
        """One vote per account for a public, open request; taken back at will (counted again from the votes)."""
        r = self._visible_row(rid, me)
        uid = me["user"]["id"]
        with self._lock:
            has = bool(self.conn.execute("SELECT 1 FROM platform_request_votes WHERE request_id=? AND user_id=?", (rid, uid)).fetchone())
            if on and not has:
                if r["visibility"] != "public":
                    _bad("une demande privée ne reçoit pas de vote")
                if STATES[r["state"]]["final"]:
                    _bad("la demande est close : plus de vote")
                self.conn.execute("INSERT INTO platform_request_votes (request_id, user_id, created_at) VALUES (?,?,?)", (rid, uid, _now()))
            elif not on and has:
                self.conn.execute("DELETE FROM platform_request_votes WHERE request_id=? AND user_id=?", (rid, uid))
            else:
                return self.get(rid, me)
            # the count is the number of votes (never +1 / -1 on a counter that could drift)
            self.conn.execute("UPDATE platform_requests SET votes=(SELECT COUNT(*) FROM platform_request_votes WHERE request_id=?) WHERE id=?", (rid, rid))
            self.conn.commit()
        return self.get(rid, me)

    def transition(self, rid: str, me: dict, body: dict) -> dict:
        r = self._visible_row(rid, me)
        to = str(body.get("to") or "")
        d = TRANSITIONS.get((r["state"], to))
        if d is None:
            _bad(f"transition impossible : {r['state']} → {to or '?'}")
        admin, mine = self.is_admin(me), r["author_user_id"] == me["user"]["id"]
        if (d["by"] == "admin" and not admin) or (d["by"] == "author" and not mine):
            raise ApiError("FORBIDDEN", "transition réservée " + ("aux administrateurs de la plateforme" if d["by"] == "admin" else "à l'auteur"))
        self._check_version(r, body)
        comment = str(body.get("comment") or "").strip()[:COMMENT_MAX]
        if d.get("comment") and not comment:
            _bad("un commentaire est obligatoire pour cette transition")
        with self._lock:
            self.conn.execute("UPDATE platform_requests SET state=?, version=version+1, updated_at=? WHERE id=?", (to, _now(), rid))
            self._event(rid, me, "transition", frm=r["state"], to=to, comment=comment, data={"kind": d["kind"]})
            self.conn.commit()
        self.platform.audit(me["user"]["email"], "request.transition", "request", f"#{r['number']}", {"from": r["state"], "to": to})
        return self.get(rid, me)

    def comment(self, rid: str, me: dict, body: dict) -> dict:
        """A comment without a change of state (the author or an administrator: an answer, a precision)."""
        r = self._visible_row(rid, me)
        if not (self.is_admin(me) or r["author_user_id"] == me["user"]["id"]):
            raise ApiError("FORBIDDEN", "seul l'auteur ou un administrateur de la plateforme commente une demande")
        text = str(body.get("comment") or "").strip()[:COMMENT_MAX]
        if not text:
            _bad("commentaire vide")
        with self._lock:
            self._event(rid, me, "comment", comment=text)
            self.conn.execute("UPDATE platform_requests SET updated_at=? WHERE id=?", (_now(), rid))
            self.conn.commit()
        return self.get(rid, me)

    def updates_for(self, me: dict, since: float) -> list:
        """Requests of the author changed by someone else since `since` (a notification in the title bar)."""
        uid = me["user"]["id"]
        with self._lock:
            rows = self.conn.execute(
                "SELECT r.id, r.number, r.title, e.to_state, e.action, e.at FROM platform_request_events e JOIN platform_requests r ON r.id=e.request_id "
                "WHERE r.author_user_id=? AND e.actor_user_id<>? AND e.at>? AND e.action IN ('transition','comment') ORDER BY e.id",
                (uid, uid, float(since or 0))).fetchall()
        return [{"id": r["id"], "number": r["number"], "title": r["title"], "action": r["action"], "to": r["to_state"], "at": r["at"]} for r in rows]
