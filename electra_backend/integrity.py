"""Cryptographic integrity of EtapX Schematic (Electra) -- lot 0 (E1 to E4).

Hashes what is deterministic:
- the model state, from snapshot_qet put in canonical form: Merkle root of the electrical content
  ("state_root") and of the layout ("layout_root"), one leaf per project / folio / element / conductor;
- the diff of the revision;
- the DRC result, bound to the fingerprint of the rule set (drc.py + RULESET_VERSION);
- a public projection of the command: pseudonymous actor, salted commitment to the intent text and to the
  override justification, AI provenance.

Every committed revision gets a sealed header (seal_json) and a revision_hash that includes the hash of its
parent: altering a revision or one of its ancestors is detectable (verify_project / verify_chain).
Nothing is signed (lot 3) nor anchored outside the database (lot 4). Canonical JSON = RFC 8785 (JCS).
Standard library only: the independent verifier of EtapX Trace imports this module without the rest of Electra.
"""

from __future__ import annotations

import contextlib
import contextvars
import functools
import hashlib
import hmac
import json
import math
import os
import re
import time
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

HASH_PREFIX = "sha256:"
REVISION_FORMAT = "electra.revision/1"
COMMAND_FORMAT = "electra.command/1"


class IntegrityError(Exception):
    """Sealing or verification impossible (missing parent, unreadable state...)."""


# --------------------------------------------------------------- canonical JSON (RFC 8785)

_ESC = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def canonical_bytes(obj: Any) -> bytes:
    return _enc(obj).encode("utf-8")


def canonical_text(obj: Any) -> str:
    return _enc(obj)


def _enc(o: Any) -> str:
    if o is None:
        return "null"
    if o is True:
        return "true"
    if o is False:
        return "false"
    if isinstance(o, int):
        if abs(o) > 2 ** 53:
            raise TypeError("integer outside the IEEE-754 safe range: store it as a string")
        return str(o)
    if isinstance(o, float):
        return _es_number(o)
    if isinstance(o, str):
        return _es_string(o)
    if isinstance(o, (list, tuple)):
        return "[" + ",".join(_enc(x) for x in o) + "]"
    if isinstance(o, dict):
        if not all(isinstance(k, str) for k in o):
            raise TypeError("object keys must be strings")
        items = sorted(o.items(), key=lambda kv: kv[0].encode("utf-16-be"))  # RFC 8785: UTF-16 code units
        return "{" + ",".join(_es_string(k) + ":" + _enc(v) for k, v in items) + "}"
    raise TypeError(f"type not canonicalizable: {type(o).__name__}")


def _es_string(s: str) -> str:
    out = ['"']
    for ch in s:
        if ch in _ESC:
            out.append(_ESC[ch])
        elif ord(ch) < 0x20:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _es_number(f: float) -> str:
    """Number in ECMAScript form (Number.prototype.toString), required by RFC 8785."""
    if not math.isfinite(f):
        raise ValueError("NaN / Infinity cannot be canonicalized")
    if f == 0:
        return "0"
    sign = "-" if f < 0 else ""
    _, digits, exp = Decimal(repr(abs(f))).as_tuple()
    raw = "".join(map(str, digits))
    ds = raw.rstrip("0")
    exp += len(raw) - len(ds)
    k, n = len(ds), exp + len(ds)
    if k <= n <= 21:
        s = ds + "0" * (n - k)
    elif 0 < n <= 21:
        s = ds[:n] + "." + ds[n:]
    elif -6 < n <= 0:
        s = "0." + "0" * (-n) + ds
    else:
        e = n - 1
        s = ds[0] + ("." + ds[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + s


def digest(data: bytes) -> str:
    return HASH_PREFIX + hashlib.sha256(data).hexdigest()


def hash_obj(obj: Any) -> str:
    return digest(canonical_bytes(obj))


def file_digest(path) -> str:
    """Fingerprint of a source file, line endings normalized (same value on Windows and Linux)."""
    return digest(Path(path).read_bytes().replace(b"\r\n", b"\n"))


def short(h: Optional[str], n: int = 12) -> str:
    """Short form shown in the interface and printed on documents: sha256:41ab… -> 41ab0c9e7d11."""
    return h[len(HASH_PREFIX):len(HASH_PREFIX) + n] if isinstance(h, str) and h.startswith(HASH_PREFIX) else ""


def _raw(h: str) -> bytes:
    if not isinstance(h, str) or not h.startswith(HASH_PREFIX):
        raise IntegrityError(f"invalid fingerprint: {h!r}")
    return bytes.fromhex(h[len(HASH_PREFIX):])


# ------------------------------------------------------------------------- Merkle

def _leaf(key: str, h: str) -> bytes:
    return hashlib.sha256(b"\x00" + canonical_bytes([key, h])).digest()


def _node(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


EMPTY_ROOT = HASH_PREFIX + hashlib.sha256(b"\x02").hexdigest()


def _levels(leaves: dict) -> tuple:
    keys = sorted(leaves, key=lambda k: k.encode("utf-8"))
    level = [_leaf(k, leaves[k]) for k in keys]
    levels = [level]
    while len(level) > 1:
        # odd node promoted as is (no duplication: no CVE-2012-2459 style ambiguity)
        level = [_node(level[i], level[i + 1]) if i + 1 < len(level) else level[i]
                 for i in range(0, len(level), 2)]
        levels.append(level)
    return keys, levels


def merkle_root(leaves: dict) -> str:
    if not leaves:
        return EMPTY_ROOT
    _, levels = _levels(leaves)
    return HASH_PREFIX + levels[-1][0].hex()


def merkle_proof(leaves: dict, key: str) -> list:
    keys, levels = _levels(leaves)
    try:
        idx = keys.index(key)
    except ValueError:
        raise KeyError(key) from None
    proof = []
    for level in levels[:-1]:
        sib = idx ^ 1
        if sib < len(level):
            proof.append({"side": "L" if sib < idx else "R", "hash": HASH_PREFIX + level[sib].hex()})
        idx //= 2
    return proof


def verify_merkle_proof(key: str, entity_hash: str, proof: list, root: str) -> bool:
    try:
        acc = _leaf(key, entity_hash)
        for step in proof:
            sib = _raw(step["hash"])
            acc = _node(sib, acc) if step["side"] == "L" else _node(acc, sib)
    except (IntegrityError, KeyError, TypeError, ValueError):
        return False
    return hmac.compare_digest(HASH_PREFIX + acc.hex(), root or "")


# -------------------------------------------------- canonical form of the model (.qet snapshot)

# Entities = Merkle leaves. Terminals are part of their element.
ENTITY_TAGS = frozenset({"project", "diagram", "element", "conductor"})
IDENTITY_ATTRS = ("uuid", "id", "order", "name")
# Out of the electrical fingerprint, covered by layout_root (decision E1, to confirm).
GEOMETRY_ATTRS = frozenset({"x", "y", "z", "orientation", "rotation"})
GEOMETRY_TAGS = frozenset({"segment"})
# Attributes written by the serializer with no meaning (to complete if the corpus test shows one).
VOLATILE_ATTRS: frozenset = frozenset()


def _identity(el) -> Optional[str]:
    for a in IDENTITY_ATTRS:
        v = el.get(a)
        if v:
            return f"{a}={v}"
    if el.tag == "conductor":  # no uuid in older files: a wire is identified by its two ends
        ends = sorted(f"{el.get(f'element{i}', '')}:{el.get(f'terminal{i}', '')}" for i in (1, 2))
        if any(e != ":" for e in ends):
            return "ends=" + "|".join(ends)
    return None


def _text(t: Optional[str]) -> str:
    return "" if t is None or not t.strip() else t  # indentation ignored, real text kept


def _canon(el, mode: str, whole: bool = False) -> dict:
    attrs = {k: v for k, v in el.attrib.items() if k not in VOLATILE_ATTRS}
    whole = whole or (mode == "layout" and el.tag in GEOMETRY_TAGS)
    if mode == "semantic":
        attrs = {k: v for k, v in attrs.items() if k not in GEOMETRY_ATTRS}
    elif not whole:
        attrs = {k: v for k, v in attrs.items() if k in GEOMETRY_ATTRS}
    text = _text(el.text) if (mode == "semantic" or whole) else ""
    pairs = [(ch, _canon(ch, mode, whole)) for ch in el
             if ch.tag not in ENTITY_TAGS and not (mode == "semantic" and ch.tag in GEOMETRY_TAGS)]
    ids = [(ch.tag, _identity(ch)) for ch, _ in pairs]
    if pairs and all(i[1] for i in ids) and len(set(ids)) == len(ids):
        pairs = [p for _, p in sorted(zip(ids, pairs), key=lambda z: z[0])]
    return {"t": el.tag, "a": attrs, "x": text, "c": [c for _, c in pairs]}


def _nested_entities(el):
    for ch in el:
        if ch.tag in ENTITY_TAGS:
            yield ch
        else:
            yield from _nested_entities(ch)


def _entity_key(el, parent_key: str, seen: dict) -> str:
    ident = _identity(el)
    base = f"{parent_key}/{el.tag}" + (f"[{ident}]" if ident else "")
    n = seen.get(base, 0)
    seen[base] = n + 1
    return base if (ident and n == 0) else f"{base}#{n}"


def _walk(el, parent_key: str, out: dict, seen: dict) -> None:
    key = _entity_key(el, parent_key, seen) if parent_key else "/" + el.tag  # the root is unique
    out[key] = {"semantic": hash_obj(_canon(el, "semantic")), "layout": hash_obj(_canon(el, "layout"))}
    for child in _nested_entities(el):
        _walk(child, key, out, seen)


def snapshot_entities(xml_text: str) -> dict:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise IntegrityError(f"unreadable snapshot: {exc}") from exc
    out: dict = {}
    _walk(root, "", out, {})
    return out


def snapshot_roots(xml_text: str) -> tuple:
    ents = snapshot_entities(xml_text)
    roots = {
        "state_root": merkle_root({k: v["semantic"] for k, v in ents.items()}),
        "layout_root": merkle_root({k: v["layout"] for k, v in ents.items()}),
        "entity_count": len(ents),
    }
    return ents, roots


# ------------------------------------------------------------------ DRC (E4)

DRC_VOLATILE_KEYS = frozenset({"id", "drc_result_id", "created_at", "duration_ms", "elapsed_ms", "timestamp"})


def normalize_drc(result: Any) -> Any:
    def norm(o):
        if isinstance(o, dict):
            return {k: norm(v) for k, v in o.items()}
        if isinstance(o, list):
            items = [norm(x) for x in o]
            if items and all(isinstance(x, dict) for x in items):
                items.sort(key=canonical_bytes)  # the order of the findings has no meaning
            return items
        return o

    if isinstance(result, dict):
        result = {k: v for k, v in result.items() if k not in DRC_VOLATILE_KEYS}
    return norm(result)


@functools.lru_cache(maxsize=1)
def drc_ruleset() -> dict:
    from . import drc

    return {"ruleset_version": getattr(drc, "RULESET_VERSION", None), "ruleset_hash": file_digest(drc.__file__)}


@functools.lru_cache(maxsize=1)
def engine_version() -> str:
    try:
        from importlib.metadata import version

        return version("electra-backend")
    except Exception:  # not installed: read pyproject.toml next to the package
        pass
    try:
        text = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8")
        m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
        return m.group(1) if m else "unknown"
    except OSError:
        return "unknown"


# ------------------------------------------------- pseudonyms, intent, provenance (E3)

_KEYS: dict = {}


def _db_path(conn) -> Optional[str]:
    for row in conn.execute("PRAGMA database_list"):
        if row[1] == "main":
            return row[2] or None
    return None


def _pseudonym_key(conn) -> bytes:
    env = os.environ.get("ELECTRA_INTEGRITY_KEY")
    if env:
        return bytes.fromhex(env)
    path = _db_path(conn)
    if not path:
        return _KEYS.setdefault(":memory:", os.urandom(32))
    if path not in _KEYS:
        kp = Path(path).with_name("electra-integrity.key")
        key = os.urandom(32)
        try:
            # created with restricted rights from the start (never readable by others, even briefly)
            fd = os.open(str(kp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as f:
                f.write(key.hex())
        except FileExistsError:
            key = bytes.fromhex(kp.read_text(encoding="ascii").strip())
        _KEYS[path] = key
    return _KEYS[path]


def actor_ref(conn, identity: Optional[str]) -> Optional[str]:
    if not identity:
        return None
    mac = hmac.new(_pseudonym_key(conn), identity.strip().lower().encode("utf-8"), hashlib.sha256)
    return "act_" + mac.hexdigest()[:24]


_PROVENANCE: contextvars.ContextVar = contextvars.ContextVar("electra_integrity_provenance", default=None)


@contextlib.contextmanager
def provenance(**info):
    """Around pipeline.execute() in the assistant: the provenance is bound to the command it creates."""
    token = _PROVENANCE.set({k: v for k, v in info.items() if v is not None})
    try:
        yield
    finally:
        _PROVENANCE.reset(token)


def capture_provenance(conn, command_id: Optional[str]) -> None:
    info = _PROVENANCE.get()
    if info and command_id:
        conn.execute(
            "INSERT OR IGNORE INTO integrity_command_provenance(command_id, provenance_json, captured_at) "
            "VALUES (?,?,?)", (command_id, canonical_text(info), time.time()))


def _fetch_dict(conn, sql: str, args=()) -> Optional[dict]:
    cur = conn.execute(sql, args)
    row = cur.fetchone()
    if row is None:
        return None
    return dict(zip([c[0] for c in cur.description], tuple(row)))


def _maybe_json(v):
    if isinstance(v, bytes):
        v = v.decode("utf-8")
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _actor_identity(actor) -> tuple:
    if actor is None:
        return None, None, None
    if isinstance(actor, dict):
        ident = actor.get("on_behalf_of_user") or actor.get("user") or actor.get("email") or actor.get("name")
        return actor.get("kind"), ident, actor.get("approved_by")
    return None, str(actor), None


def _salt(conn, command_id: str, create: bool) -> Optional[bytes]:
    row = conn.execute("SELECT salt FROM integrity_command_secrets WHERE command_id=?", (command_id,)).fetchone()
    if row is not None:
        return row[0]
    if not create:
        return None
    salt = os.urandom(32)
    conn.execute("INSERT INTO integrity_command_secrets(command_id, salt) VALUES (?,?)", (command_id, salt))
    return salt


def _commitment(salt: Optional[bytes], text: Optional[str], label: str) -> Optional[str]:
    if not text or salt is None:
        return None
    return "hmac-sha256:" + hmac.new(salt, (label + "\x00" + text).encode("utf-8"), hashlib.sha256).hexdigest()


def command_projection(conn, command_id: str, *, create_salt: bool = True) -> Optional[dict]:
    """Public projection of a command: what is sealed. No e-mail, no clear intent text."""
    d = _fetch_dict(conn, "SELECT * FROM commands WHERE id=?", (command_id,))
    if d is None:
        return None
    kind, ident, approved_by = _actor_identity(_maybe_json(d.get("actor_json")))
    intent, override = d.get("intent_text") or None, d.get("override_justification") or None
    salt = _salt(conn, command_id, create_salt) if (intent or override) else None
    prov = conn.execute("SELECT provenance_json FROM integrity_command_provenance WHERE command_id=?",
                        (command_id,)).fetchone()
    return {
        "v": COMMAND_FORMAT,
        "command_id": command_id,
        "tool_name": d.get("tool_name"),
        "params": _maybe_json(d.get("params_json")),
        "based_on_revision": d.get("based_on_revision"),
        "actor_kind": kind,
        "actor_ref": actor_ref(conn, ident),
        "approved_by": approved_by,
        "intent_commitment": _commitment(salt, intent, "intent"),
        "override_commitment": _commitment(salt, override, "override"),
        "provenance": json.loads(prov[0]) if prov else None,
    }


# ------------------------------------------------------------------ schema

_REVISION_COLUMNS = {
    "parent_hash": "TEXT", "state_root": "TEXT", "layout_root": "TEXT", "diff_hash": "TEXT",
    "command_hash": "TEXT", "drc_hash": "TEXT", "ruleset_hash": "TEXT", "engine_version": "TEXT",
    "actor_ref": "TEXT", "revision_hash": "TEXT", "seal_json": "TEXT", "command_public_json": "TEXT",
    "sealed_at": "REAL", "backfilled": "INTEGER NOT NULL DEFAULT 0",
}


def ensure_schema(conn) -> None:
    """Additive migration (nullable columns + 2 tables): the code before lot 0 ignores them."""
    have = {r[1] for r in conn.execute("PRAGMA table_info(revisions)")}
    if not have:
        raise IntegrityError("table revisions missing: call ensure_schema after the store schema")
    for col, decl in _REVISION_COLUMNS.items():
        if col not in have:
            conn.execute(f"ALTER TABLE revisions ADD COLUMN {col} {decl}")
    conn.execute("CREATE TABLE IF NOT EXISTS integrity_command_secrets ("
                 "command_id TEXT PRIMARY KEY, salt BLOB NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS integrity_command_provenance ("
                 "command_id TEXT PRIMARY KEY, provenance_json TEXT NOT NULL, captured_at REAL NOT NULL)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS revisions_revision_hash "
                 "ON revisions(revision_hash) WHERE revision_hash IS NOT NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS revisions_parent ON revisions(parent_revision_id)")


def purge_project(conn, project_id: str) -> None:
    """Call BEFORE deleting the commands of the project (the salts follow their commands)."""
    for table in ("integrity_command_secrets", "integrity_command_provenance"):
        conn.execute(f"DELETE FROM {table} WHERE command_id IN (SELECT id FROM commands WHERE project_id=?)",
                     (project_id,))


# ------------------------------------------------------------------ sealing (E2)

_UNSEALABLE = frozenset({"proposed", "pending_approval", "rejected"})


def _loads(text):
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError as exc:
        raise IntegrityError(f"unreadable JSON: {exc}") from exc


def seal_revision(conn, revision_id: str, *, backfilled: bool = False) -> str:
    """Seals a committed revision (idempotent). Unsealed ancestors (databases older than lot 0) are sealed
    first, marked "backfilled". Does not commit: the caller is in its transaction, under store._lock."""
    row = _fetch_dict(conn, "SELECT * FROM revisions WHERE id=?", (revision_id,))
    if row is None:
        raise IntegrityError(f"unknown revision: {revision_id}")
    if row.get("revision_hash"):
        return row["revision_hash"]
    if row.get("status") in _UNSEALABLE:
        raise IntegrityError(f"revision {revision_id} is {row['status']}: not sealed")
    ancestors, pid, seen = [], row.get("parent_revision_id"), {revision_id}
    while pid:
        if pid in seen:
            raise IntegrityError(f"cycle in the ancestry of {revision_id}")
        seen.add(pid)
        p = _fetch_dict(conn, "SELECT * FROM revisions WHERE id=?", (pid,))
        if p is None:
            raise IntegrityError(f"revision {revision_id}: parent {pid} not found")
        if p.get("revision_hash"):
            break
        if p.get("status") in _UNSEALABLE:
            raise IntegrityError(f"parent {pid} is {p['status']}")
        ancestors.append(p)
        pid = p.get("parent_revision_id")
    for anc in reversed(ancestors):
        _seal_row(conn, anc, backfilled=True)
    return _seal_row(conn, row, backfilled=backfilled)


def _seal_row(conn, row: dict, *, backfilled: bool) -> str:
    parent_hash = None
    if row.get("parent_revision_id"):
        p = conn.execute("SELECT revision_hash FROM revisions WHERE id=?", (row["parent_revision_id"],)).fetchone()
        if p is None or not p[0]:
            raise IntegrityError(f"parent of {row['id']} not sealed")
        parent_hash = p[0]
    if not row.get("snapshot_qet"):
        raise IntegrityError(f"revision {row['id']} without snapshot")
    _, roots = snapshot_roots(row["snapshot_qet"])
    projection = command_projection(conn, row["command_id"]) if row.get("command_id") else None
    if backfilled:  # the rules in force at the time are unknown: claim nothing
        ruleset, engine = {"ruleset_version": None, "ruleset_hash": None}, None
    else:
        ruleset, engine = drc_ruleset(), engine_version()
    drc = {"result_hash": hash_obj(normalize_drc(_loads(row.get("drc_result_json")))),
           **ruleset, "engine_version": engine}
    header = {
        "v": REVISION_FORMAT,
        "project_id": row["project_id"],
        "revision_id": row["id"],
        "parent_revision_id": row.get("parent_revision_id"),
        "parent_hash": parent_hash,
        "state_root": roots["state_root"],
        "layout_root": roots["layout_root"],
        "entity_count": roots["entity_count"],
        "diff_hash": hash_obj(_loads(row.get("diff_json"))),
        "command_id": row.get("command_id"),
        "command_hash": hash_obj(projection) if projection is not None else None,
        "actor_ref": projection.get("actor_ref") if projection else None,
        "drc": drc,
        "created_at": row.get("created_at"),
        "sealed_at": time.time(),
        "backfilled": backfilled,
    }
    rh = hash_obj(header)
    cur = conn.execute(
        "UPDATE revisions SET parent_hash=?, state_root=?, layout_root=?, diff_hash=?, command_hash=?, "
        "drc_hash=?, ruleset_hash=?, engine_version=?, actor_ref=?, revision_hash=?, seal_json=?, "
        "command_public_json=?, sealed_at=?, backfilled=? WHERE id=? AND revision_hash IS NULL",
        (parent_hash, header["state_root"], header["layout_root"], header["diff_hash"], header["command_hash"],
         drc["result_hash"], drc["ruleset_hash"], engine, header["actor_ref"], rh, canonical_text(header),
         canonical_text(projection) if projection is not None else None,
         header["sealed_at"], 1 if backfilled else 0, row["id"]))
    if cur.rowcount != 1:
        raise IntegrityError(f"revision {row['id']} sealed concurrently")
    return rh


def reseal_root(conn, revision_id: str) -> Optional[str]:
    """A project created then given its command (assistant create_project / import): the root revision was
    sealed without command. Resealed only while nothing is built on it (no child revision)."""
    row = _fetch_dict(conn, "SELECT id, status, revision_hash FROM revisions WHERE id=?", (revision_id,))
    if row is None or row["status"] != "committed":
        return None
    if conn.execute("SELECT 1 FROM revisions WHERE parent_revision_id=? LIMIT 1", (revision_id,)).fetchone():
        return row["revision_hash"]
    conn.execute("UPDATE revisions SET revision_hash=NULL, seal_json=NULL WHERE id=?", (revision_id,))
    return seal_revision(conn, revision_id)


def seal_all(conn, project_id: Optional[str] = None) -> int:
    """Backfill of an existing database. Preferably with the server stopped."""
    sql = ("SELECT id FROM revisions WHERE revision_hash IS NULL "
           "AND status NOT IN ('proposed','pending_approval','rejected')")
    args: tuple = ()
    if project_id:
        sql += " AND project_id=?"
        args = (project_id,)
    ids = [r[0] for r in conn.execute(sql + " ORDER BY created_at, rowid", args)]
    for rid in ids:
        seal_revision(conn, rid, backfilled=True)
    conn.commit()
    return len(ids)


# ------------------------------------------------------------------ verification

def _problem(rid, code, message) -> dict:
    return {"revision_id": rid, "code": code, "message": message}


def _verify_row(conn, row: dict, deep: bool, warnings: list) -> list:
    rid, out = row["id"], []
    if not row.get("revision_hash") or not row.get("seal_json"):
        return [_problem(rid, "UNSEALED", "committed revision without seal")]
    try:
        header = json.loads(row["seal_json"])
    except ValueError:
        return [_problem(rid, "SEAL_ALTERED", "seal_json unreadable")]
    if hash_obj(header) != row["revision_hash"]:
        out.append(_problem(rid, "SEAL_ALTERED", "seal_json no longer matches revision_hash"))
    if (header.get("revision_id"), header.get("project_id"), header.get("parent_revision_id"),
            header.get("command_id")) != (rid, row.get("project_id"), row.get("parent_revision_id"),
                                          row.get("command_id")):
        out.append(_problem(rid, "IDENTITY_ALTERED", "identifiers of the revision changed"))
    drc = header.get("drc") or {}
    for col, val in (("parent_hash", header.get("parent_hash")), ("state_root", header.get("state_root")),
                     ("layout_root", header.get("layout_root")), ("diff_hash", header.get("diff_hash")),
                     ("command_hash", header.get("command_hash")), ("actor_ref", header.get("actor_ref")),
                     ("drc_hash", drc.get("result_hash")), ("ruleset_hash", drc.get("ruleset_hash"))):
        if row.get(col) != val:
            out.append(_problem(rid, "COLUMN_ALTERED", f"column {col} changed"))
    if not deep:
        return out
    try:
        _, roots = snapshot_roots(row.get("snapshot_qet") or "")
        if roots["state_root"] != header.get("state_root"):
            out.append(_problem(rid, "STATE_ALTERED", "the model no longer matches state_root"))
        if roots["layout_root"] != header.get("layout_root"):
            out.append(_problem(rid, "LAYOUT_ALTERED", "the layout no longer matches layout_root"))
    except IntegrityError as exc:
        out.append(_problem(rid, "STATE_UNREADABLE", str(exc)))
    try:
        if hash_obj(_loads(row.get("diff_json"))) != header.get("diff_hash"):
            out.append(_problem(rid, "DIFF_ALTERED", "the diff was changed"))
        if hash_obj(normalize_drc(_loads(row.get("drc_result_json")))) != drc.get("result_hash"):
            out.append(_problem(rid, "DRC_ALTERED", "the DRC result was changed"))
    except IntegrityError as exc:
        out.append(_problem(rid, "DATA_UNREADABLE", str(exc)))
    stored = row.get("command_public_json")
    if header.get("command_hash"):
        try:
            saved = json.loads(stored) if stored else None
        except ValueError:
            saved = None
        if saved is None or hash_obj(saved) != header["command_hash"]:
            out.append(_problem(rid, "COMMAND_ALTERED", "command projection changed"))
        elif header.get("command_id"):
            live = command_projection(conn, header["command_id"], create_salt=False)
            if live is None:
                warnings.append(_problem(rid, "COMMAND_MISSING", "command row missing"))
            else:
                for k in ("intent_commitment", "override_commitment"):
                    if live.get(k) is None:  # salt erased: not comparable
                        saved.pop(k, None)
                        live.pop(k, None)
                if live != saved:
                    warnings.append(_problem(rid, "COMMAND_DRIFT",
                                             "the commands table differs from the sealed projection "
                                             "(alteration, or pseudonymization key changed)"))
    return out


def _verify_link(conn, row: dict) -> list:
    if not row.get("seal_json"):
        return []
    try:
        header = json.loads(row["seal_json"])
    except ValueError:
        return []
    pid = row.get("parent_revision_id")
    if not pid:
        return [] if header.get("parent_hash") is None else \
            [_problem(row["id"], "BROKEN_LINK", "parent_hash without parent")]
    parent = conn.execute("SELECT revision_hash FROM revisions WHERE id=?", (pid,)).fetchone()
    if parent is None:
        return [_problem(row["id"], "MISSING_PARENT", f"parent {pid} deleted")]
    if parent[0] != header.get("parent_hash"):
        return [_problem(row["id"], "BROKEN_LINK", f"parent {pid} no longer matches parent_hash")]
    return []


def verify_project(conn, project_id: str, *, deep: bool = True) -> dict:
    proj = _fetch_dict(conn, "SELECT head_revision_id FROM projects WHERE id=?", (project_id,))
    if proj is None:
        raise IntegrityError(f"unknown project: {project_id}")
    head = proj["head_revision_id"]
    ids = [r[0] for r in conn.execute(
        "SELECT id FROM revisions WHERE project_id=? AND status NOT IN ('proposed','pending_approval','rejected') "
        "ORDER BY created_at, rowid", (project_id,))]
    problems, warnings, backfilled = [], [], 0
    for rid in ids:
        row = _fetch_dict(conn, "SELECT * FROM revisions WHERE id=?", (rid,))
        problems += _verify_row(conn, row, deep, warnings) + _verify_link(conn, row)
        backfilled += 1 if row.get("backfilled") else 0
    if head and head not in ids:
        problems.append(_problem(head, "HEAD_NOT_COMMITTED", "the head does not point to a committed revision"))
    return {"ok": not problems, "project_id": project_id, "head_revision_id": head, "checked": len(ids),
            "backfilled": backfilled, "problems": problems, "warnings": warnings}


def verify_chain(conn, revision_id: str, *, deep: bool = True) -> dict:
    """Checks a revision and all its ancestry (basis of verify_document in lot 1)."""
    problems, warnings, seen, rid, n = [], [], set(), revision_id, 0
    while rid:
        if rid in seen:
            problems.append(_problem(rid, "CYCLE", "cycle in the ancestry"))
            break
        seen.add(rid)
        row = _fetch_dict(conn, "SELECT * FROM revisions WHERE id=?", (rid,))
        if row is None:
            problems.append(_problem(rid, "MISSING", "revision not found"))
            break
        if row.get("status") in _UNSEALABLE:
            problems.append(_problem(rid, "NOT_COMMITTED", f"revision is {row['status']}"))
            break
        problems += _verify_row(conn, row, deep, warnings) + _verify_link(conn, row)
        rid, n = row.get("parent_revision_id"), n + 1
    return {"ok": not problems, "revision_id": revision_id, "checked": n,
            "problems": problems, "warnings": warnings}


def get_fingerprint(conn, revision_id: str, entity_key: Optional[str] = None) -> dict:
    row = _fetch_dict(conn, "SELECT * FROM revisions WHERE id=?", (revision_id,))
    if row is None:
        raise IntegrityError(f"unknown revision: {revision_id}")
    header = json.loads(row["seal_json"]) if row.get("seal_json") else {}
    res = {"revision_id": revision_id, "project_id": row.get("project_id"), "status": row.get("status"),
           "revision_hash": row.get("revision_hash"), "short": short(row.get("revision_hash")),
           "parent_hash": header.get("parent_hash"), "state_root": header.get("state_root"),
           "layout_root": header.get("layout_root"), "entity_count": header.get("entity_count"),
           "drc": header.get("drc"), "sealed_at": header.get("sealed_at"),
           "backfilled": bool(row.get("backfilled"))}
    if entity_key:
        ents = snapshot_entities(row["snapshot_qet"])
        if entity_key not in ents:
            raise IntegrityError(f"unknown entity: {entity_key}")
        leaves = {k: v["semantic"] for k, v in ents.items()}
        res["entity"] = {"key": entity_key, "hash": leaves[entity_key], "proof": merkle_proof(leaves, entity_key)}
    return res
