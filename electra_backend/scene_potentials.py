"""Equipotentials of the digital twin (EtapX Admin, Electric > Equipotentials; user request 2026-11-10).

The wires / cables of a 3D model carry in their tags what is needed to compute the potentials:
"FIL_1713_+ARMX/090x1-1.A:1_vers_+ARMX/091x2-3.B:2" = the wire number 1713, from the terminal A:1 of the
device 090x1-1 in the location +ARMX, to the terminal B:2 of 091x2-3. As EtapX Schematic does on the schematic
(qet_parser/potentials.py), the wires that touch are one potential and a potential never runs THROUGH a
device (the two sides of a contactor pole are two potentials) -- deterministic, nothing written.

Rules of the organisation (tag_rules.potentials, numbered P1, P2... in their order), by kind:
    number     reads the wire number: group "num" of a regular expression (or the whole match)
    endpoints  reads the two ends: groups "from" and "to" (device:terminal, optionally +LOCATION/...)
    bridge     recognises a bridge / shunt / jumper / comb: its ends (groups from / to, else the
               endpoints rules) are joined
    name       gives a name to the potential of the wires it matches ("PE", "L1", "+24V"...)
For a kind with no rule of the organisation, the default rule of that kind applies (DEFAULT_RULES), as for
the classification rules (scene_identify.project_tag_rules).

Options:
    same_number  (P3) two segments with the same wire number are one potential
    feedthrough  (P6) the two sides of a terminal of a terminal strip ("X1:5.A" / "X1:5.B") are one
                 potential (a terminal strip: IEC letter X, or an object classified as a terminal strip)
Always (P4): two wires on the same terminal are one potential.

Checks (reported, never corrected): several wire numbers in one potential, a wire with less than two ends
read, an end whose device is not in the model, a protective earth joined to a live conductor.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Optional

KINDS = ("number", "endpoints", "bridge", "name")
MATCH = ("prefix", "suffix", "contains", "regex")
LETTER = "P"
DEFAULT_OPTIONS = {"same_number": True, "feedthrough": True}

# the default rules, kind by kind (used for a kind with no rule of the organisation)
DEFAULT_RULES = [
    {"kind": "number", "match": "regex", "pattern": r"^(?:FIL|FILS|WIRE|W|CBL|CABLE|C)[ _-]?(?P<num>\d+[A-Z]?)(?![A-Za-z0-9])", "note": "", "name": ""},
    {"kind": "endpoints", "match": "regex",
     "pattern": r"(?P<from>[+=-]?[^\s_]+?)[ _]+(?:vers|to|a|à|->|-->)[ _]+(?P<to>[+=-]?[^\s_]+)\s*$", "note": "", "name": ""},
    {"kind": "bridge", "match": "regex", "pattern": r"(?<![a-z])(?:pont|ponts|shunt|shunts|jumper|jumpers|peigne|peignes|bridge|bridges|strap)(?![a-z])",
     "note": "", "name": ""},
]
# conductor names recognised in a tag when no "name" rule matched (exact tokens)
BUILTIN_NAMES = ("PEN", "PE", "N", "L1", "L2", "L3", "0V", "+24V", "-24V", "24V", "+48V", "48V", "+12V", "12V", "+5V")
_LIVE = {"L1", "L2", "L3", "N", "+24V", "24V", "-24V", "+48V", "48V", "+12V", "12V", "+5V"}
_TERMINAL_SIDE = re.compile(r"^(?P<t>\d+[A-Z0-9]*?)(?:[.:\-_](?:A|B|IN|OUT|E|S|1|2)|')$")


def _ascii(v) -> str:
    return unicodedata.normalize("NFKD", str(v or "")).encode("ascii", "ignore").decode().lower()


def clean(raw) -> dict:
    """Validated settings {same_number, feedthrough, rules: [{kind, match, pattern, name, note, enabled}]}
    (raises ValueError with a readable message)."""
    if raw in (None, ""):
        return {**DEFAULT_OPTIONS, "rules": []}
    if not isinstance(raw, dict):
        raise ValueError("tag_rules.potentials must be an object {same_number, feedthrough, rules}")
    unknown = [k for k in raw if k not in ("same_number", "feedthrough", "rules")]
    if unknown:
        raise ValueError(f"tag_rules.potentials: unknown field(s) {unknown}")
    rules = raw.get("rules") or []
    if not isinstance(rules, list) or len(rules) > 100:
        raise ValueError("tag_rules.potentials.rules: a list of 100 rules at most")
    out = []
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            raise ValueError(f"potential rule P{i}: an object expected")
        kind, match = r.get("kind") or "number", r.get("match") or "regex"
        if kind not in KINDS:
            raise ValueError(f"potential rule P{i}: kind must be one of {', '.join(KINDS)}")
        if match not in MATCH:
            raise ValueError(f"potential rule P{i}: match must be one of {', '.join(MATCH)}")
        pattern = str(r.get("pattern") or "").strip()
        if not pattern or len(pattern) > 300:
            raise ValueError(f"potential rule P{i}: a pattern (300 characters at most) is required")
        if match == "regex":
            try:
                rx = re.compile(pattern, re.I)
            except re.error as exc:
                raise ValueError(f"potential rule P{i}: invalid regular expression ({exc})")
            if kind == "endpoints" and not {"from", "to"} <= set(rx.groupindex):
                raise ValueError(f"potential rule P{i}: an endpoints rule needs the groups (?P<from>…) and (?P<to>…)")
        elif kind == "endpoints":
            raise ValueError(f"potential rule P{i}: an endpoints rule is a regular expression with the groups from and to")
        name = " ".join(str(r.get("name") or "").split())[:30]
        if kind == "name" and not name:
            raise ValueError(f"potential rule P{i}: give the name of the potential (PE, L1, +24V…)")
        out.append({"kind": kind, "match": match, "pattern": pattern, "name": name if kind == "name" else "",
                    "note": str(r.get("note") or "").strip()[:200], "enabled": r.get("enabled", True) is not False})
    return {"same_number": raw.get("same_number", True) is not False, "feedthrough": raw.get("feedthrough", True) is not False,
            "rules": out}


def _hit(rule: dict, tag: str):
    """(matched, match object or None) of one rule on a tag (case-insensitive)."""
    if rule["match"] == "regex":
        m = re.search(rule["pattern"], tag, re.I) or re.search(rule["pattern"], _ascii(tag), re.I)
        return (m is not None), m
    low, pat = tag.lower(), rule["pattern"].lower()
    ok = {"prefix": low.startswith(pat), "suffix": low.endswith(pat), "contains": pat in low or pat in _ascii(tag)}[rule["match"]]
    return ok, None


def effective_rules(settings: Optional[dict]) -> list:
    """The rules of the organisation (numbered P1...) and, for a kind with none, the default rule of that kind
    (number 0 = default)."""
    s = settings or {}
    own = [(i, r) for i, r in enumerate(s.get("rules") or [], 1) if r.get("enabled", True)]
    covered = {r["kind"] for _, r in own}
    return own + [(0, r) for r in DEFAULT_RULES if r["kind"] not in covered]


def _split_end(end: str) -> dict:
    """"+ARMX/090x1-1.A:1" -> {location "+ARMX", device "090X1-1", terminal "A:1"}."""
    e = (end or "").strip().strip(",;").upper()
    loc = ""
    if e[:1] in "+=" and "/" in e:
        loc, e = e.split("/", 1)
    m = re.match(r"^(?P<dev>[^.:]+)[.:](?P<term>.+)$", e)
    dev, term = (m.group("dev"), m.group("term")) if m else (e, "")
    return {"location": loc, "device": dev, "terminal": term}


def compute(names: list, settings: Optional[dict] = None, classes: Optional[list] = None) -> dict:
    """The equipotentials of a model (its tags `names`; `classes`: the classification of each tag, as
    scene_identify.explain_all gives it -- used for the terminal strips and the devices of the model).
    {potentials: [{id, name, name_via, numbers, wires [{tag, num, from, to}], terminals, devices, locations,
    why [{fr, en}], issues [{code, fr, en}]}], wires, bridges, issues, rules [{n, kind}]}."""
    s = {**DEFAULT_OPTIONS, **(settings or {})}
    rules = effective_rules(s)
    classes = classes or [{} for _ in names]
    strips = {str(c.get("code") or "").upper() for c in classes if c.get("kind") == "terminal_strip" and c.get("code")}

    def ends_of(tag, rule_m=None):
        if rule_m is not None and {"from", "to"} <= set(rule_m.re.groupindex) and rule_m.group("from"):
            return rule_m.group("from"), rule_m.group("to"), None
        for n, r in rules:
            if r["kind"] != "endpoints":
                continue
            ok, m = _hit(r, tag)
            if ok and m is not None and m.group("from"):
                return m.group("from"), m.group("to"), n
        return None, None, None

    def strip_device(dev):
        d = dev.lstrip("-")
        return bool(re.match(r"^X\d", d)) or dev in strips or d in strips

    def term_key(end):
        p = _split_end(end)
        t, side = p["terminal"], ""
        if s["feedthrough"] and t and strip_device(p["device"]):
            m = _TERMINAL_SIDE.match(t)
            if m:
                t, side = m.group("t"), p["terminal"]
        return f"{p['location']}/{p['device']}:{t}", p, side

    wires, bridges = [], []
    for k, tag in enumerate(names):
        tag = (tag or "").strip()
        if not tag:  # (a wire tag may also carry designations: "FIL_1_+ARMX/..." is read whatever its class)
            continue
        b = next(((n, m) for n, r in rules if r["kind"] == "bridge" for ok, m in [_hit(r, tag)] if ok), None)
        if b:
            f, t, en = ends_of(tag, b[1])
            bridges.append({"tag": tag, "rule": b[0], "from": f, "to": t, "ends_rule": en})
            continue
        num, nrule = "", None
        for n, r in rules:
            if r["kind"] != "number":
                continue
            ok, m = _hit(r, tag)
            if ok:
                num = ((m.group("num") if m is not None and "num" in m.re.groupindex else (m.group(1) if m is not None and m.re.groups else (m.group(0) if m else "")))
                       or "").strip().upper()
                nrule = n
                break
        f, t, en = ends_of(tag)
        is_conductor = (classes[k] or {}).get("kind") in ("wire", "cable")
        if num or f or is_conductor:
            wires.append({"tag": tag, "num": num, "num_rule": nrule, "from": f or "", "to": t or "", "ends_rule": en})

    # union-find over the wires ("w:<i>"), the terminals ("t:<key>"), the numbers ("n:<num>")
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    term_wires, num_wires, sides, why = {}, {}, {}, []
    for i, w in enumerate(wires):
        find(f"w:{i}")
        for end in (w["from"], w["to"]):
            if not end:
                continue
            key, p, side = term_key(end)
            union(f"w:{i}", f"t:{key}")
            term_wires.setdefault(key, []).append(i)
            if side:
                sides.setdefault(key, set()).add(p["terminal"])
        if w["num"] and s["same_number"]:
            union(f"w:{i}", f"n:{w['num']}")
        if w["num"]:
            num_wires.setdefault(w["num"], []).append(i)
    for b in bridges:
        if b["from"] and b["to"]:
            ka, kb = term_key(b["from"])[0], term_key(b["to"])[0]
            union(f"t:{ka}", f"t:{kb}")

    groups = {}
    for i, _w in enumerate(wires):
        groups.setdefault(find(f"w:{i}"), []).append(i)

    model_text = " ".join((n or "").upper() for k, n in enumerate(names)
                          if (classes[k] or {}).get("kind") not in ("wire", "cable")
                          and not any(n == w["tag"] for w in wires) and not any(n == b["tag"] for b in bridges))
    name_rules = [(n, r) for n, r in rules if r["kind"] == "name"]
    out = []
    for root, idx in groups.items():
        ws = [wires[i] for i in idx]
        terms = sorted({term_key(e)[0] for w in ws for e in (w["from"], w["to"]) if e})
        parts = [_split_end(e) for w in ws for e in (w["from"], w["to"]) if e]
        devices = sorted({p["device"] for p in parts if p["device"]})
        locations = sorted({p["location"] for p in parts if p["location"]})
        numbers = sorted({w["num"] for w in ws if w["num"]})
        reasons = []
        for key in terms:
            n_on = [i for i in term_wires.get(key, []) if i in idx]
            if len(n_on) > 1:
                reasons.append({"fr": f"même borne {key.lstrip('/')} ({len(n_on)} fils)", "en": f"same terminal {key.lstrip('/')} ({len(n_on)} wires)"})
            if key in sides and len(sides[key]) > 1:
                reasons.append({"fr": f"borne traversante {key.lstrip('/')} ({' / '.join(sorted(sides[key]))})",
                                "en": f"feed-through terminal {key.lstrip('/')} ({' / '.join(sorted(sides[key]))})"})
        if s["same_number"]:
            for num in numbers:
                n_on = [i for i in num_wires.get(num, []) if i in idx]
                if len(n_on) > 1:
                    reasons.append({"fr": f"même numéro de fil {num} ({len(n_on)} tronçons)", "en": f"same wire number {num} ({len(n_on)} segments)"})
        for b in bridges:
            if b["from"] and b["to"] and term_key(b["from"])[0] in terms:
                reasons.append({"fr": f"pont « {b['tag']} » : {b['from']} ↔ {b['to']}", "en": f"bridge “{b['tag']}”: {b['from']} ↔ {b['to']}"})
        # the name: a "name" rule (first in order matching a wire), else a conductor name in the tags, else the
        # most frequent wire number
        name, via = "", ""
        for n, r in name_rules:
            if any(_hit(r, w["tag"])[0] for w in ws):
                name, via = r["name"], f"P{n}" if n else "default"
                break
        found = set()
        for w in ws:
            toks = set(re.split(r"[\s_/|,;()\[\]]+", w["tag"].upper())) | ({w["num"]} if w["num"] else set())
            found |= {x for x in BUILTIN_NAMES if x in toks}
        if not name and found:
            name, via = sorted(found, key=BUILTIN_NAMES.index)[0], "builtin"
        if not name and numbers:
            name, via = Counter(w["num"] for w in ws if w["num"]).most_common(1)[0][0], "number"
        issues = []
        if len(numbers) > 1:
            issues.append({"code": "numbers", "fr": f"plusieurs numéros de fil : {', '.join(numbers)}", "en": f"several wire numbers: {', '.join(numbers)}"})
        for w in ws:
            if not (w["from"] and w["to"]):
                issues.append({"code": "ends", "fr": f"fil « {w['tag']} » : moins de deux extrémités lues", "en": f"wire “{w['tag']}”: less than two ends read"})
        if model_text:
            for d in devices:
                if d and d.lstrip("-") not in model_text:
                    issues.append({"code": "device", "fr": f"appareil {d} introuvable dans la maquette", "en": f"device {d} not found in the model"})
        names_here = found | ({name} if name else set())
        if names_here & {"PE", "PEN"} and names_here & _LIVE - ({"N"} if "PEN" in names_here else set()):
            issues.append({"code": "pe", "fr": f"terre de protection reliée à {', '.join(sorted(names_here & _LIVE))}",
                           "en": f"protective earth joined to {', '.join(sorted(names_here & _LIVE))}"})
        out.append({"name": name, "name_via": via, "numbers": numbers, "terminals": [t.lstrip("/") for t in terms],
                    "devices": devices, "locations": locations,
                    "wires": [{"tag": w["tag"], "num": w["num"], "from": w["from"], "to": w["to"]} for w in ws],
                    "why": reasons, "issues": issues})
    out.sort(key=lambda p: (not p["name"], _natural(p["name"]), _natural(p["wires"][0]["tag"])))
    for i, p in enumerate(out, 1):
        p["id"] = f"P{i:03d}"
        if not p["name"]:
            p["name"], p["name_via"] = p["id"], "id"
    return {"potentials": out, "wires": len(wires), "bridges": len(bridges),
            "issues": sum(len(p["issues"]) for p in out),
            "rules": [{"n": n, "kind": r["kind"], "default": n == 0} for n, r in rules]}


def _natural(v: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(v or "").upper())]
