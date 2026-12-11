"""Search and replace (QET's Ctrl+F panel, "Rechercher / Remplacer").

Scopes, as in QET:
    folio      title block fields of each folio (title, author, folio,
               plant, locmach, indexrev, date, filename...)
    element    element informations (label, function, location,
               manufacturer...) of every element kind
    conductor  conductor properties (num, function, tension_protocol,
               conductor_color, conductor_section, cable, bus)
    text       independent texts (<inputs><input text=...>) on folios

search() only reads. replace() changes every hit in one go and returns
the before/after list for the audit trail (the pipeline makes it a
single Revision, like QET's "Remplacer tout" is one undo step).
"""

from __future__ import annotations

import html
import re
from typing import Optional

from .infos import FOLIO_INFO_KEYS, POTENTIAL_PROPERTY_KEYS
from .model import Project, QetParseError
from .potentials import conductor_property, set_conductor_property

SCOPES = ("folio", "element", "conductor", "text")
_TAG_RE = re.compile(r"<[^>]+>")


def _matcher(query: str, regex: bool, case_sensitive: bool, whole_word: bool):
    flags = 0 if case_sensitive else re.IGNORECASE
    pattern = query if regex else re.escape(query)
    if whole_word:
        pattern = rf"\b{pattern}\b"
    try:
        return re.compile(pattern, flags)
    except re.error as exc:
        raise QetParseError(f"invalid regular expression: {exc}") from exc


def _plain(text: str) -> str:
    """Visible text of a QET rich-text (Qt HTML) independent text."""
    text = text or ""
    if "<html" in text or "<!DOCTYPE" in text or "<body" in text:
        body = text.split("<body", 1)[1].split(">", 1)[1] if "<body" in text else text
        return html.unescape(_TAG_RE.sub("", body)).strip()
    return text


def _iter_fields(project: Project, scopes, keys: Optional[list]):
    """Yields (hit_dict_base, getter, setter)."""
    for d in project.diagrams:
        if "folio" in scopes:
            fields = ["title"] + [k for k in FOLIO_INFO_KEYS if k != "title"]
            for k in fields:
                if keys and k not in keys:
                    continue
                get = (lambda d=d: d.title) if k == "title" else (lambda d=d, k=k: d.attrs.get(k, ""))

                def put(v, d=d, k=k):
                    if k == "title":
                        d.title = v
                    else:
                        d.attrs[k] = v

                yield {"entity": "Folio", "id": d.id, "diagram_id": d.id, "field": k}, get, put
        if "element" in scopes:
            for dev in d.devices:
                for k in list(dev.informations):
                    if keys and k not in keys:
                        continue

                    def put(v, dev=dev, k=k):
                        dev.informations = {**dev.informations, k: v}

                    yield (
                        {"entity": "Device", "id": dev.id, "diagram_id": d.id, "field": k, "reference": dev.reference},
                        (lambda dev=dev, k=k: dev.informations.get(k, "")),
                        put,
                    )
        if "conductor" in scopes:
            for c in d.conductors:
                for k in POTENTIAL_PROPERTY_KEYS:
                    if keys and k not in keys:
                        continue
                    yield (
                        {"entity": "Conductor", "id": c.id, "diagram_id": d.id, "field": k},
                        (lambda c=c, k=k: conductor_property(c, k)),
                        (lambda v, c=c, k=k: set_conductor_property(c, k, v)),
                    )
        if "text" in scopes:
            for child in d.passthrough_children:
                if child.tag != "inputs":
                    continue
                for n, inp in enumerate(child):
                    if inp.tag != "input":
                        continue
                    yield (
                        {"entity": "Text", "id": f"{d.id}:text:{n}", "diagram_id": d.id, "field": "text"},
                        (lambda inp=inp: inp.get("text", "")),
                        (lambda v, inp=inp: inp.set("text", v)),
                    )


def search(
    project: Project,
    query: str,
    scopes: Optional[list] = None,
    fields: Optional[list] = None,
    regex: bool = False,
    case_sensitive: bool = False,
    whole_word: bool = False,
    limit: int = 500,
) -> list:
    scopes = scopes or list(SCOPES)
    bad = [s for s in scopes if s not in SCOPES]
    if bad:
        raise QetParseError(f"unknown search scope(s): {bad}; valid: {list(SCOPES)}")
    rx = _matcher(query, regex, case_sensitive, whole_word)
    hits = []
    for base, get, _ in _iter_fields(project, scopes, fields):
        raw = get() or ""
        value = _plain(raw) if base["entity"] == "Text" else raw
        if rx.search(value):
            hits.append({**base, "value": value})
            if len(hits) >= limit:
                break
    return hits


def replace(
    project: Project,
    query: str,
    replacement: str,
    scopes: Optional[list] = None,
    fields: Optional[list] = None,
    regex: bool = False,
    case_sensitive: bool = False,
    whole_word: bool = False,
) -> list:
    scopes = scopes or list(SCOPES)
    rx = _matcher(query, regex, case_sensitive, whole_word)
    changes = []
    for base, get, put in _iter_fields(project, scopes, fields):
        old = get() or ""
        if base["entity"] == "Text" and not rx.search(_plain(old)):
            continue
        # a literal search replaces literally: backslashes / \g<0> in the
        # replacement are only template syntax when regex=True
        new = rx.sub(replacement if regex else (lambda m: replacement), old)
        if new != old:
            put(new)
            changes.append({**base, "before": old if base["entity"] != "Text" else _plain(old),
                            "after": new if base["entity"] != "Text" else _plain(new)})
    return changes
