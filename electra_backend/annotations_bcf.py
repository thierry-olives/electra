"""Annotations out of / into EtapX: BCF 3.0 (BIM Collaboration Format, buildingSMART) and a
printable report.

BCF export (one .bcf zip per project)
    bcf.version, extensions.xml (the topic types / statuses / priorities used), project.bcfp,
    then one folder per annotation: markup.bcf (Topic: title, type, status, priority, author,
    dates, assignee, description, labels, comments) and, for an annotation made in EtapX
    3DInsight with a camera, viewpoint.bcfv (perspective camera + the selected component).
    The EtapX object reference travels in the component's AuthoringToolId and in a label
    "etapx:<kind>:<id>", so a round trip finds the object again. Coordinates: glTF is Y-up,
    BCF / IFC Z-up -- (x, y, z) glTF = (x, -z, y) BCF. A viewpoint is a camera of the 3D view
    as EtapX draws it (approximate in other tools when the model is placed differently).

BCF import
    A topic already imported (same Guid) only gets its new comments; a new topic becomes an
    annotation on the object named by its component / label when it exists in the project,
    else on the project (the title says which object it was about). Unknown types / statuses
    map to note / open.

Report
    HTML (printable: the browser's "Print / Save as PDF") or CSV (semicolon, UTF-8 with BOM,
    opens in Excel): the annotations of a project grouped by object, with their status,
    assignee, due date and replies.
"""

from __future__ import annotations

import csv
import io
import json
import math
import time
import uuid
import zipfile
from datetime import datetime, timezone
from html import escape
from xml.etree import ElementTree as ET

from . import annotations as A
from . import errors as E
from .errors import ApiError

TYPE_TO_BCF = {"note": "Note", "question": "Question", "review": "Remark", "issue": "Issue", "decision": "Decision", "action": "Action"}
BCF_TO_TYPE = {v.lower(): k for k, v in TYPE_TO_BCF.items()} | {"comment": "note", "request": "question", "error": "issue",
                                                                "warning": "issue", "fault": "issue", "clash": "issue", "inquiry": "question"}
STATUS_TO_BCF = {"open": "Open", "in_progress": "In Progress", "resolved": "Resolved", "closed": "Closed"}
BCF_TO_STATUS = {v.lower(): k for k, v in STATUS_TO_BCF.items()} | {"active": "open", "reopened": "open", "done": "resolved"}
PRIO_TO_BCF = {"low": "Low", "normal": "Normal", "high": "High"}
MAX_IMPORT = 50 * 1024 * 1024


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ts(text: str) -> float:
    try:
        return datetime.fromisoformat((text or "").replace("Z", "+00:00")).timestamp()
    except ValueError:
        return time.time()


def _sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items() if v is not None})
    if text is not None:
        el.text = str(text)
    return el


def _xml(root) -> bytes:
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8")


def _person(p: dict) -> str:
    return (p or {}).get("email") or (p or {}).get("name") or "unknown"


def _guid(aid: str) -> str:
    """A stable GUID per annotation (BCF wants UUIDs)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"etapx:annotation:{aid}"))


# ---------------------------------------------------------------------- export

def export_bcf(store, project_id: str, status: str = "") -> bytes:
    with store._lock:
        title = store.project_title(project_id)
    rows = A.list_annotations(store, {"project_id": project_id, "status": status, "limit": 2000})["annotations"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        v = ET.Element("Version", {"VersionId": "3.0"})
        _sub(v, "DetailedVersion", "3.0")
        z.writestr("bcf.version", _xml(v))
        ext = ET.Element("Extensions")
        tt = _sub(ext, "TopicTypes")
        for x in TYPE_TO_BCF.values():
            _sub(tt, "TopicType", x)
        ts = _sub(ext, "TopicStatuses")
        for x in STATUS_TO_BCF.values():
            _sub(ts, "TopicStatus", x)
        pr = _sub(ext, "Priorities")
        for x in PRIO_TO_BCF.values():
            _sub(pr, "Priority", x)
        z.writestr("extensions.xml", _xml(ext))
        pi = ET.Element("ProjectInfo")
        p = _sub(pi, "Project", ProjectId=str(uuid.uuid5(uuid.NAMESPACE_URL, f"etapx:project:{project_id}")))
        _sub(p, "Name", title)
        z.writestr("project.bcfp", _xml(pi))
        for a in rows:
            full = A.get(store, a["id"])
            g = _guid(a["id"])
            m = ET.Element("Markup")
            t = _sub(m, "Topic", Guid=g, TopicType=TYPE_TO_BCF.get(a["type"], "Note"), TopicStatus=STATUS_TO_BCF.get(a["status"], "Open"))
            label = a["resolved"].get("label") or a["target_label"]
            _sub(t, "Title", (a["title"] or (a["body"].splitlines() or [""])[0])[:200] or label)
            _sub(t, "Priority", PRIO_TO_BCF.get(a["priority"], "Normal"))
            labels = _sub(t, "Labels")
            _sub(labels, "Label", f"etapx:{a['target']}")
            _sub(labels, "Label", f"etapx-object:{a['target_kind']} {label}")
            _sub(t, "CreationDate", _iso(a["created_at"]))
            _sub(t, "CreationAuthor", _person(a["author"]))
            _sub(t, "ModifiedDate", _iso(a["updated_at"]))
            if a["due_date"]:
                _sub(t, "DueDate", f"{a['due_date']}T00:00:00Z")
            if a["assignee"]:
                _sub(t, "AssignedTo", a["assignee"])
            _sub(t, "Description", a["body"])
            comments = _sub(t, "Comments")
            for r in full["replies"]:
                c = _sub(comments, "Comment", Guid=str(uuid.uuid5(uuid.NAMESPACE_URL, f"etapx:reply:{a['id']}:{r['id']}")))
                _sub(c, "Date", _iso(r["at"]))
                _sub(c, "Author", _person(r["author"]))
                _sub(c, "Comment", r["body"])
            ctx = a.get("context") or {}
            vp_xml = _viewpoint(a, ctx)
            if vp_xml is not None:
                vps = _sub(t, "Viewpoints")
                vp = _sub(vps, "ViewPoint", Guid=str(uuid.uuid5(uuid.NAMESPACE_URL, f"etapx:vp:{a['id']}")))
                _sub(vp, "Viewpoint", "viewpoint.bcfv")
                z.writestr(f"{g}/viewpoint.bcfv", vp_xml)
            z.writestr(f"{g}/markup.bcf", _xml(m))
    return buf.getvalue()


def _viewpoint(a: dict, ctx: dict):
    """A perspective camera + the annotated component, for an annotation on a 3D object."""
    if a["target_kind"] not in ("node", "model"):
        return None
    vi = ET.Element("VisualizationInfo", {"Guid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"etapx:vi:{a['id']}"))})
    comps = _sub(vi, "Components")
    sel = _sub(comps, "Selection")
    _sub(sel, "Component", AuthoringToolId=a["target"])
    cam = ctx.get("cam") if isinstance(ctx.get("cam"), dict) else None
    if cam and isinstance(cam.get("target"), list) and len(cam["target"]) == 3:
        try:
            yaw, pitch, dist = float(cam.get("yaw", 0)), float(cam.get("pitch", 0)), float(cam.get("dist", 10))
            tx, ty, tz = (float(x) for x in cam["target"])
            d = (math.cos(pitch) * math.sin(yaw), math.sin(pitch), math.cos(pitch) * math.cos(yaw))
            eye = (tx + dist * d[0], ty + dist * d[1], tz + dist * d[2])
            fwd = (-d[0], -d[1], -d[2])
            up = (0.0, 1.0, 0.0)
            z = lambda v: (v[0], -v[2], v[1])  # noqa: E731 -- glTF Y-up -> BCF Z-up
            pc = _sub(vi, "PerspectiveCamera")
            for tag, vec in (("CameraViewPoint", z(eye)), ("CameraDirection", z(fwd)), ("CameraUpVector", z(up))):
                e = _sub(pc, tag)
                for k, val in zip("XYZ", vec):
                    _sub(e, k, f"{val:.6f}")
            _sub(pc, "FieldOfView", f"{math.degrees(float(cam.get('fov', 0.8))):.2f}")
            _sub(pc, "AspectRatio", "1.6")
        except (TypeError, ValueError):
            pass
    return _xml(vi)


# ---------------------------------------------------------------------- import

def _text(el, tag) -> str:
    x = el.find(tag)
    return (x.text or "").strip() if x is not None and x.text else ""


def import_bcf(store, project_id: str, data: bytes, author: dict = None) -> dict:
    if len(data) > MAX_IMPORT:
        raise ApiError(E.VALIDATION_ERROR, "BCF file larger than 50 MB")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ApiError(E.VALIDATION_ERROR, "not a BCF file (zip expected)")
    with store._lock:
        store._require_project(project_id)
        known = {}
        for r in store.conn.execute("SELECT id, context_json FROM annotations WHERE project_id=? AND deleted_at IS NULL", (project_id,)).fetchall():
            g = json.loads(r["context_json"] or "{}").get("bcf_guid")
            if g:
                known[g] = r["id"]
            known.setdefault(_guid(r["id"]), r["id"])  # our own export coming back
    created, updated, comments = 0, 0, 0
    names = [n for n in z.namelist() if n.endswith("/markup.bcf")]
    for name in names[:2000]:
        try:
            root = ET.fromstring(z.read(name))
        except ET.ParseError:
            continue
        t = root.find("Topic")
        if t is None:
            continue
        guid = t.get("Guid") or name.split("/")[0]
        replies = []
        cs = t.find("Comments")
        for c in list(cs if cs is not None else []) + root.findall("Comment"):  # BCF 3.0 (in Topic) / 2.1 (in Markup)
            body = _text(c, "Comment")
            if body:
                replies.append({"guid": c.get("Guid") or "", "author": _text(c, "Author"), "date": _text(c, "Date"), "body": body})
        if guid in known:
            aid = known[guid]
            evs = [e for e in A.get(store, aid)["events"] if e["kind"] == "reply"]
            seen = {e["data"].get("bcf_comment") for e in evs}  # comments imported before
            ours = {str(uuid.uuid5(uuid.NAMESPACE_URL, f"etapx:reply:{aid}:{e['id']}")) for e in evs}  # our replies, exported
            for r in replies:
                if not r["guid"] or r["guid"] in seen or r["guid"] in ours:
                    continue
                with store._lock:
                    A._event(store, aid, "reply", {"name": r["author"], "email": r["author"] if "@" in r["author"] else ""},
                             {"body": r["body"], "bcf_comment": r["guid"]})
                    store.conn.commit()
                comments += 1
            st = BCF_TO_STATUS.get((t.get("TopicStatus") or "").lower())
            if st and st != A.get(store, aid)["status"]:
                A.update(store, aid, {"status": st, "author": author or {"name": "BCF"}})
                updated += 1
            continue
        target = None
        for vp in [n for n in z.namelist() if n.startswith(name.split("/")[0] + "/") and n.endswith(".bcfv")]:
            try:
                vr = ET.fromstring(z.read(vp))
            except ET.ParseError:
                continue
            for comp in vr.iter("Component"):
                if comp.get("AuthoringToolId"):
                    target = comp.get("AuthoringToolId")
                    break
        lbls = t.find("Labels")
        for lb in list(lbls if lbls is not None else []) + t.findall("Labels"):
            txt = (lb.text or "").strip()
            if not target and txt.startswith("etapx:") and ":" in txt[6:]:
                target = txt[6:]
        title = _text(t, "Title")
        about = ""
        ref = f"project:{project_id}"
        if target:
            try:
                k, i = A.parse_ref(target)
                if A.resolve(store, project_id, k, i)["exists"]:
                    ref = A.ref_str(k, i)
                else:
                    about = target
            except ApiError:
                about = target
        due = _text(t, "DueDate")[:10]
        body = _text(t, "Description") or title
        a = A.create(store, {
            "project_id": project_id, "target": ref, "type": BCF_TO_TYPE.get((t.get("TopicType") or "").lower(), "note"),
            "status": BCF_TO_STATUS.get((t.get("TopicStatus") or "").lower(), "open"),
            "priority": {"high": "high", "low": "low", "critical": "high"}.get(_text(t, "Priority").lower(), "normal"),
            "title": title[:200], "body": body + (f"\n\n(BCF: {about})" if about else ""),
            "assignee": _text(t, "AssignedTo")[:200], "due_date": due if len(due) == 10 and due[4] == "-" else "",
            "context": {"module": "bcf", "bcf_guid": guid},
            "author": {"name": _text(t, "CreationAuthor") or "BCF", "email": _text(t, "CreationAuthor") if "@" in _text(t, "CreationAuthor") else ""}})
        with store._lock:
            for r in replies:
                A._event(store, a["id"], "reply", {"name": r["author"]}, {"body": r["body"], "bcf_comment": r["guid"]})
            store.conn.commit()
        comments += len(replies)
        created += 1
    return {"created": created, "updated": updated, "comments": comments, "topics": len(names)}


# ---------------------------------------------------------------------- report

def report(store, project_id: str, fmt: str = "html", status: str = "", typ: str = "", lang: str = "fr") -> tuple:
    """-> (text, content_type, filename)."""
    q = {"project_id": project_id, "status": status, "limit": 2000}
    if typ:
        q["type"] = typ
    rows = A.list_annotations(store, q)["annotations"]
    with store._lock:
        title = store.project_title(project_id)
    en = lang != "fr"
    L = {
        "type": {"fr": {"note": "Note", "question": "Question", "review": "Remarque de revue", "issue": "Réserve", "decision": "Décision",
                        "action": "Action"}, "en": {"note": "Note", "question": "Question", "review": "Review remark", "issue": "Reservation",
                                                   "decision": "Decision", "action": "Action"}},
        "status": {"fr": {"open": "Ouverte", "in_progress": "En cours", "resolved": "Résolue", "closed": "Fermée"},
                   "en": {"open": "Open", "in_progress": "In progress", "resolved": "Resolved", "closed": "Closed"}},
        "kind": {"fr": {"project": "Projet", "folio": "Folio", "device": "Appareil", "conductor": "Conducteur", "function": "Fonction",
                        "location": "Localisation", "model": "Modèle 3D", "node": "Objet 3D", "part": "Matériel", "libfn": "Fonction",
                        "item": "Gestion", "file": "Document"},
                 "en": {"project": "Project", "folio": "Folio", "device": "Device", "conductor": "Conductor", "function": "Function",
                        "location": "Location", "model": "3D model", "node": "3D object", "part": "Part", "libfn": "Function",
                        "item": "Management", "file": "Document"}},
    }
    g = "en" if en else "fr"
    cols = (["Object", "Folio", "Type", "Status", "Priority", "Text", "Author", "Assignee", "Due date", "Replies", "Created", "Flags"] if en else
            ["Objet", "Folio", "Type", "Statut", "Priorité", "Texte", "Auteur", "Destinataire", "Échéance", "Réponses", "Créée", "Signalements"])

    def flags(a):
        out = []
        if a["orphan"]:
            out.append("orphan" if en else "orpheline")
        if a["overdue"]:
            out.append("overdue" if en else "en retard")
        if a.get("modified_since"):
            out.append("object changed" if en else "objet modifié")
        return ", ".join(out)

    def line(a):
        obj = f"{L['kind'][g].get(a['target_kind'], a['target_kind'])} {a['resolved'].get('label') or a['target_label']}"
        return [obj, a["resolved"].get("folio_title", "") if a["target_kind"] != "folio" else "", L["type"][g].get(a["type"], a["type"]),
                L["status"][g].get(a["status"], a["status"]), a["priority"], (a["title"] + " — " if a["title"] else "") + a["body"],
                A.who_text(a["author"]), a["assignee"], a["due_date"], str(a["reply_count"]),
                time.strftime("%Y-%m-%d", time.localtime(a["created_at"])), flags(a)]

    rows.sort(key=lambda a: (a["target_kind"] != "project", a["resolved"].get("folio_title", ""), a["target_label"], a["created_at"]))
    stamp = time.strftime("%Y-%m-%d")
    base = f"{title or 'project'}-annotations-{stamp}"
    if fmt == "csv":
        out = io.StringIO()
        w = csv.writer(out, delimiter=";")
        w.writerow(cols)
        for a in rows:
            w.writerow(line(a))
        return "﻿" + out.getvalue(), "text/csv; charset=utf-8", base + ".csv"
    head = ("Annotations report" if en else "Rapport des annotations")
    filt = " · ".join(x for x in ((L["status"][g].get(status) if status in L["status"][g] else ("open" if en else "ouvertes") if status == "open"
                                   else ("done" if en else "terminées") if status == "done" else ""),
                                  L["type"][g].get(typ, "")) if x)
    counts = {}
    for a in rows:
        counts[a["type"]] = counts.get(a["type"], 0) + 1
    summary = ", ".join(f"{n} {L['type'][g][k].lower()}" for k, n in sorted(counts.items(), key=lambda kv: -kv[1]))
    trs = "".join("<tr class='s-{s}'>{c}</tr>".format(s=escape(a["status"]), c="".join(f"<td>{escape(v)}</td>" for v in line(a))) for a in rows)
    html = f"""<!doctype html><html lang="{g}"><head><meta charset="utf-8"><title>{escape(head)} — {escape(title)}</title>
<style>body{{font:12px/1.4 system-ui,sans-serif;margin:24px;color:#111}}h1{{font-size:18px;margin:0}}.meta{{color:#555;margin:4px 0 16px}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:4px 6px;vertical-align:top;text-align:left}}
th{{background:#f2f4f7}}tr.s-resolved td,tr.s-closed td{{color:#666}}td:nth-child(6){{white-space:pre-wrap;max-width:360px}}
@media print{{body{{margin:8mm}}}}</style></head><body>
<h1>{escape(head)} — {escape(title)}</h1><p class="meta">{escape(stamp)}{(' · ' + escape(filt)) if filt else ''} · {len(rows)} annotation(s){(' : ' + escape(summary)) if summary else ''}</p>
<table><thead><tr>{''.join(f'<th>{escape(c)}</th>' for c in cols)}</tr></thead><tbody>{trs}</tbody></table></body></html>"""
    return html, "text/html; charset=utf-8", base + ".html"
