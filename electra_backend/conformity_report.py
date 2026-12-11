"""Conformity report of a project's digital mock-up with the standards of its analysis (EtapX Model).

The analysis is run again (scene_identify.identify, the standards chosen for the project) and laid out as a standard
report: product and version, organisation, project, environment, mock-up, date, the person who ran it, a reference,
the general status, one line per standard, the deviations by check and what cannot be read in a 3D model.

Formats (user request 2026-12-10, "exporté sous différentes extensions standard dont le pdf"): pdf, html, xlsx, csv,
json -- written with the standard library only (a small PDF / XLSX writer below). The report texts exist in French
and English (the messages of the checks do); the other languages get the English report.

Status, as on screen (warehouse_module.js): per standard red = an error, orange = warnings only (respected with
warnings), green = none, grey = nothing of it readable in a 3D model; the general status follows the same rule.
"""
from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import io
import json
import re
import zipfile
from html import escape
from typing import Optional

from . import errors as E
from .errors import ApiError

FORMATS = {"pdf": "application/pdf", "html": "text/html; charset=utf-8",
           "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
           "csv": "text/csv; charset=utf-8", "json": "application/json; charset=utf-8"}

T = {
    "fr": {"title": "Rapport de conformité du modèle", "product": "Produit", "module": "Module", "org": "Organisation",
           "project": "Projet", "top": "Projet de plus haut niveau", "env": "Environnement", "mockup": "Maquette numérique",
           "date": "Date", "by": "Établi par", "ref": "Référence", "norms": "Normes analysées", "summary": "Synthèse",
           "status": "Statut général", "warnings": "Avertissements", "infos": "Informations", "errors": "Erreurs",
           "by_norm": "Résultat par norme", "code": "Norme", "ntitle": "Intitulé", "trade": "Métier", "nstatus": "Statut",
           "details": "Écarts par contrôle", "check": "Contrôle", "severity": "Gravité", "object": "Objet",
           "location": "Localisation", "message": "Constat", "none": "Aucun écart.", "out": "Hors maquette 3D",
           "out_help": "Ces exigences ne se lisent pas dans une maquette 3D : à vérifier par ailleurs.",
           "disclaimer": "Contrôles EtapX inspirés des normes : ils ne valent pas certification. Les écarts ne bloquent pas la "
                         "validation ; ils sont signalés pour être corrigés dans la maquette ou le projet.",
           "page": "Page {p} / {n}", "none_norm": "aucune norme choisie",
           "st": {"ok": "Respect des normes", "warn": "Respect des normes avec avertissements", "ko": "Non-respect des normes",
                  "na": "Non vérifiable dans la maquette", "empty": "Modèle vide"},
           "scope": "Périmètre", "scope_v": "{o} objet(s), {l} localisation(s) de l'interprétation de la maquette{d}", "scope_d": " du {d}",
           "empty": "La maquette n'a pas été interprétée depuis sa réinitialisation : le modèle est vide, rien à contrôler. "
                    "Lancez « Interprétation de la maquette numérique », puis relancez le rapport.",
           "nst": {"ok": "Respectée", "warn": "Avec avertissements", "ko": "Non respectée", "na": "Non vérifiable", "empty": "Modèle vide"},
           "sev": {"error": "Erreur", "warning": "Avertissement", "info": "Information"}},
    "en": {"title": "Model conformity report", "product": "Product", "module": "Module", "org": "Organisation",
           "project": "Project", "top": "Highest-level project", "env": "Environment", "mockup": "Digital mock-up",
           "date": "Date", "by": "Run by", "ref": "Reference", "norms": "Standards analysed", "summary": "Summary",
           "status": "General status", "warnings": "Warnings", "infos": "Information", "errors": "Errors",
           "by_norm": "Result per standard", "code": "Standard", "ntitle": "Title", "trade": "Trade", "nstatus": "Status",
           "details": "Deviations by check", "check": "Check", "severity": "Severity", "object": "Object",
           "location": "Location", "message": "Finding", "none": "No deviation.", "out": "Outside the 3D model",
           "out_help": "These requirements cannot be read in a 3D model: to be checked elsewhere.",
           "disclaimer": "EtapX checks inspired by the standards: they are not a certification. The deviations do not block "
                         "the validation; they are reported to be corrected in the model or the project.",
           "page": "Page {p} / {n}", "none_norm": "no standard chosen",
           "st": {"ok": "Standards respected", "warn": "Standards respected with warnings", "ko": "Standards not respected",
                  "na": "Not checkable in the model", "empty": "Empty model"},
           "scope": "Scope", "scope_v": "{o} object(s), {l} location(s) of the interpretation of the mock-up{d}", "scope_d": " of {d}",
           "empty": "The mock-up has not been interpreted since its reset: the model is empty, nothing to check. "
                    "Run \"Interpretation of the digital mock-up\", then run the report again.",
           "nst": {"ok": "Respected", "warn": "With warnings", "ko": "Not respected", "na": "Not checkable", "empty": "Empty model"},
           "sev": {"error": "Error", "warning": "Warning", "info": "Information"}},
}
COLOURS = {"empty": (0x9E, 0x9E, 0x9E), "ok": (0x2E, 0x7D, 0x32), "warn": (0xEF, 0x8A, 0x00), "ko": (0xC6, 0x28, 0x28), "na": (0x9E, 0x9E, 0x9E),
           "warning": (0xEF, 0x8A, 0x00), "info": (0x1E, 0x6F, 0xD0), "error": (0xC6, 0x28, 0x28)}


def _status(e: int, w: int, checkable: bool = True) -> str:
    return "ko" if e else "warn" if w else "ok" if checkable else "na"


# ---------------------------------------------------------------------------------------------------- the content
def build(store, project_id: str, lang: str = "fr", author: Optional[dict] = None, org: str = "",
          norms: Optional[list] = None, now: Optional[_dt.datetime] = None) -> dict:
    """The report of a project (its analysis run now) -> a plain dict, the same for every format."""
    from . import admin as AD
    from . import model as MD
    from . import scene_identify as SI
    from . import scene_norms as SN
    from .version import product_version

    lg = "fr" if lang == "fr" else "en"
    title = store.project_title(project_id)  # 404 first
    # what the last interpretation of the mock-up computed (user decision 2026-12-11); reset and not interpreted since,
    # or never interpreted (and nothing validated): an empty model, nothing to check
    r = SI.identify(store, project_id, lg, norms, potentials=False)
    cf = r.get("conformity")
    if not r.get("scene") or not (r["scene"].get("model") or {}).get("id"):
        raise ApiError(E.VALIDATION_ERROR, "ce projet n'a pas de maquette numérique (scène 3D)")
    mid = r["scene"]["model"]["id"]
    mark = SI.analysed(store, project_id, mid)
    validated = sum(1 for o in r.get("objects") or [] if o.get("status") == "validated")
    empty = not mark and not validated
    if empty:
        cf = None
    scope = {"objects": 0 if empty else len(r.get("objects") or []), "locations": 0 if empty else
             sum(1 for i in r.get("items") or [] if i["kind"] == "location"), "empty": empty,
             "analysed_at": _dt.datetime.fromtimestamp(mark["at"]).astimezone().isoformat(timespec="seconds") if mark else ""}
    catalog = {n["id"]: (t["name"], n) for t in SN.catalog(lg)["trades"] for n in t["norms"]}
    per = {}
    for f in (cf or {}).get("findings") or []:
        for c in f.get("norms") or []:
            p = per.setdefault(c, {"e": 0, "w": 0, "i": 0})
            p["e" if f["severity"] == "error" else "w" if f["severity"] == "warning" else "i"] += 1
    norm_rows = []
    for nid in r["norms"]["selected"]:
        if nid not in catalog:
            continue
        trade, n = catalog[nid]
        p = per.get(n["code"], {"e": 0, "w": 0, "i": 0})
        norm_rows.append({"id": nid, "code": n["code"], "title": n["title"], "trade": trade,
                          "status": "na" if scope["empty"] else _status(p["e"], p["w"], bool(n["checks"])), "errors": p["e"], "warnings": p["w"], "infos": p["i"]})
    findings = [{"check": f["title"] if lg == "fr" else f.get("title_en") or f["title"], "norms": ", ".join(f.get("norms") or []),
                 "severity": f["severity"], "object": ((f.get("object") or {}).get("name") or ""), "location": f.get("location") or "",
                 "message": f["message"] if lg == "fr" else f.get("message_en") or f["message"]}
                for f in (cf or {}).get("findings") or []]
    counts = {"errors": sum(1 for f in findings if f["severity"] == "error"),
              "warnings": sum(1 for f in findings if f["severity"] == "warning"),
              "infos": sum(1 for f in findings if f["severity"] == "info")}
    with store._lock:
        try:
            root = MD.hierarchy(store.conn, project_id)[0]
        except Exception:  # noqa: BLE001 -- no hierarchy: the project itself
            root = project_id
    env = None
    try:
        from . import scene_identify as _si
        env = _si._project_env(store, project_id)
    except Exception:  # noqa: BLE001
        env = None
    now = now or _dt.datetime.now().astimezone()
    who = author or {}
    rep = {
        "lang": lg, "product": "EtapX", "version": product_version(), "module": "EtapX Model",
        "organisation": org or "", "project": {"id": project_id, "title": title},
        "top_project": {"id": root, "title": store.project_title(root) if root != project_id else title},
        "environment": ({"code": env.get("code", ""), "name": env.get("name", "")} if env else None),
        "mockup": {"id": r["scene"]["model"]["id"], "name": r["scene"]["model"].get("name", "")},
        "date": now.isoformat(timespec="seconds"), "author": {"name": who.get("name") or "", "email": who.get("email") or ""},
        "status": "empty" if scope["empty"] else _status(counts["errors"], counts["warnings"]) if cf else "na", "counts": counts,
        "scope": {"objects": scope["objects"], "locations": scope["locations"], "analysed_at": scope["analysed_at"]},
        "norms": norm_rows, "findings": findings,
        "out_of_model": [{"code": o["code"], "message": o["message"] if lg == "fr" else o.get("message_en") or o["message"]}
                         for o in (cf or {}).get("out_of_model") or []],
    }
    digest = hashlib.sha256(json.dumps({k: rep[k] for k in ("project", "mockup", "date", "norms", "findings")},
                                       sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:8].upper()
    rep["reference"] = f"CR-{now:%Y%m%d-%H%M}-{digest}"
    return rep


def _ident_rows(rep: dict) -> list:
    t = T[rep["lang"]]
    env = rep["environment"]
    rows = [(t["product"], f"{rep['product']} {rep['version']}"), (t["module"], rep["module"])]
    if rep["organisation"]:
        rows.append((t["org"], rep["organisation"]))
    rows.append((t["project"], rep["project"]["title"]))
    if rep["top_project"]["id"] != rep["project"]["id"]:
        rows.append((t["top"], rep["top_project"]["title"]))
    if env:
        rows.append((t["env"], " — ".join(x for x in (env["code"], env["name"]) if x)))
    rows += [(t["mockup"], rep["mockup"]["name"]),
             (t["scope"], t["scope_v"].format(o=rep["scope"]["objects"], l=rep["scope"]["locations"], d=t["scope_d"].format(
                 d=_date_text(rep, rep["scope"]["analysed_at"])) if rep["scope"]["analysed_at"] else "")), (t["date"], _date_text(rep)),
             (t["by"], " — ".join(x for x in (rep["author"]["name"], rep["author"]["email"]) if x) or "—"),
             (t["ref"], rep["reference"]), (t["norms"], ", ".join(n["code"] for n in rep["norms"]) or t["none_norm"])]
    return rows


def _date_text(rep: dict, iso: str = "") -> str:
    d = _dt.datetime.fromisoformat(iso or rep["date"])
    return d.strftime("%d/%m/%Y %H:%M") if rep["lang"] == "fr" else d.strftime("%Y-%m-%d %H:%M")


def _norm_status_text(rep: dict, n: dict) -> str:
    return T[rep["lang"]]["nst"][n["status"]]


def filename(rep: dict, fmt: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", rep["project"]["title"]).strip("_")[:60] or "projet"
    return f"{rep['reference']}_{safe}.{fmt}"


# ---------------------------------------------------------------------------------------------------- the formats
def render(rep: dict, fmt: str) -> bytes:
    if fmt not in FORMATS:
        raise ApiError(E.VALIDATION_ERROR, "format : " + " | ".join(FORMATS))
    return {"pdf": _pdf, "html": _html, "xlsx": _xlsx, "csv": _csv, "json": _json}[fmt](rep)


def _json(rep: dict) -> bytes:
    return json.dumps(rep, ensure_ascii=False, indent=2).encode("utf-8")


def _csv(rep: dict) -> bytes:
    """The deviations, one per line (Excel: ";" and a BOM), the identification as comment lines first."""
    t, out = T[rep["lang"]], io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    w.writerow([t["title"]])
    for k, v in _ident_rows(rep):
        w.writerow([k, v])
    w.writerow([t["status"], t["st"][rep["status"]]])
    if rep["status"] == "empty":
        w.writerow([t["empty"]])
    w.writerow([])
    w.writerow([t["code"], t["ntitle"], t["trade"], t["nstatus"], t["errors"], t["warnings"], t["infos"]])
    for n in rep["norms"]:
        w.writerow([n["code"], n["title"], n["trade"], _norm_status_text(rep, n), n["errors"], n["warnings"], n["infos"]])
    w.writerow([])
    w.writerow([t["check"], t["code"], t["severity"], t["object"], t["location"], t["message"]])
    for f in rep["findings"]:
        w.writerow([f["check"], f["norms"], t["sev"][f["severity"]], f["object"], f["location"], f["message"]])
    return ("\ufeff" + out.getvalue()).encode("utf-8")


def _html(rep: dict) -> bytes:
    """A printable page (A4), the same layout as the PDF."""
    t = T[rep["lang"]]
    col = lambda k: "#%02x%02x%02x" % COLOURS[k]  # noqa: E731
    badge = lambda k, txt: f'<span class="b" style="background:{col(k)}">{escape(txt)}</span>'  # noqa: E731
    ident = "".join(f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>" for k, v in _ident_rows(rep))
    norms = "".join(f"<tr><td><b>{escape(n['code'])}</b></td><td>{escape(n['title'])}</td><td>{escape(n['trade'])}</td>"
                    f"<td>{badge(n['status'], _norm_status_text(rep, n))}</td><td class='n'>{n['errors']}</td>"
                    f"<td class='n'>{n['warnings']}</td><td class='n'>{n['infos']}</td></tr>" for n in rep["norms"])
    groups = {}
    for f in rep["findings"]:
        groups.setdefault((f["check"], f["norms"]), []).append(f)
    det = "".join(
        f"<h3>{escape(c)} <small>{escape(ns)}</small> <span class='cnt'>{len(fs)}</span></h3><table class='t'><tr><th>{t['severity']}</th>"
        f"<th>{t['object']}</th><th>{t['location']}</th><th>{t['message']}</th></tr>"
        + "".join(f"<tr><td>{badge(f['severity'], t['sev'][f['severity']])}</td><td>{escape(f['object'])}</td>"
                  f"<td>{escape(f['location'])}</td><td>{escape(f['message'])}</td></tr>" for f in fs) + "</table>"
        for (c, ns), fs in groups.items()) or f"<p>{t['none']}</p>"
    out = "".join(f"<li><b>{escape(o['code'])}</b> — {escape(o['message'])}</li>" for o in rep["out_of_model"])
    c = rep["counts"]
    page = f"""<!doctype html><html lang="{rep['lang']}"><head><meta charset="utf-8"><title>{escape(t['title'])} — {escape(rep['project']['title'])}</title>
<style>@page{{size:A4;margin:16mm}}body{{font:12px/1.45 Helvetica,Arial,sans-serif;color:#222;max-width:900px;margin:24px auto;padding:0 16px}}
header{{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px solid #1e3a5f;padding-bottom:6px}}
header h1{{font-size:20px;margin:0;color:#1e3a5f}}header .p{{font-weight:700;color:#1e3a5f}}h2{{font-size:15px;color:#1e3a5f;border-bottom:1px solid #ccd;padding-bottom:2px;margin-top:22px}}
h3{{font-size:13px;margin:14px 0 4px}}h3 small{{color:#777;font-weight:400}}.cnt{{background:#eee;border-radius:8px;padding:0 6px;font-size:11px}}
table{{border-collapse:collapse;width:100%}}.id th{{text-align:left;width:32%;color:#555;font-weight:600;padding:3px 6px;background:#f4f6f9}}.id td{{padding:3px 6px}}
.id tr{{border-bottom:1px solid #e4e7ec}}.t th{{background:#1e3a5f;color:#fff;text-align:left;padding:4px 6px;font-size:11px}}.t td{{padding:3px 6px;border-bottom:1px solid #e4e7ec;vertical-align:top}}
.n{{text-align:right}}.b{{color:#fff;border-radius:9px;padding:1px 8px;font-size:11px;font-weight:600;white-space:nowrap}}.st{{font-size:15px;padding:4px 12px}}
.k{{display:flex;gap:18px;margin:8px 0}}.k div{{border:1px solid #dde;border-radius:6px;padding:6px 12px}}.k b{{font-size:18px;display:block}}
.disc{{color:#666;font-size:11px;border-top:1px solid #ccd;margin-top:20px;padding-top:6px}}</style></head><body>
<header><div><div class="p">EtapX</div><h1>{escape(t['title'])}</h1></div><div>{escape(rep['reference'])}<br>{escape(_date_text(rep))}</div></header>
<table class="id">{ident}</table>
<h2>{t['summary']}</h2><p>{t['status']} : {badge(rep['status'], t['st'][rep['status']]).replace('class="b"', 'class="b st"')}</p>
{f"<p><b>{escape(t['empty'])}</b></p>" if rep['status'] == 'empty' else ''}
<div class="k"><div><b style="color:{col('error')}">{c['errors']}</b>{t['errors']}</div><div><b style="color:{col('warning')}">{c['warnings']}</b>{t['warnings']}</div>
<div><b style="color:{col('info')}">{c['infos']}</b>{t['infos']}</div></div>
<h2>{t['by_norm']}</h2><table class="t"><tr><th>{t['code']}</th><th>{t['ntitle']}</th><th>{t['trade']}</th><th>{t['nstatus']}</th>
<th>{t['errors']}</th><th>{t['warnings']}</th><th>{t['infos']}</th></tr>{norms}</table>
<h2>{t['details']}</h2>{det}
{f"<h2>{t['out']}</h2><p>{t['out_help']}</p><ul>{out}</ul>" if out else ""}
<p class="disc">{escape(t['disclaimer'])}<br>{escape(rep['product'])} {escape(rep['version'])} — {escape(rep['module'])}</p></body></html>"""
    return page.encode("utf-8")


# ---- XLSX (Office Open XML, two sheets: the report, the deviations) -----------------------------------------------
def _xlsx(rep: dict) -> bytes:
    t = T[rep["lang"]]
    sheet1 = [[t["title"]], []] + [[k, v] for k, v in _ident_rows(rep)] + [[t["status"], t["st"][rep["status"]]],
              [t["errors"], rep["counts"]["errors"]], [t["warnings"], rep["counts"]["warnings"]], [t["infos"], rep["counts"]["infos"]], [],
              [t["code"], t["ntitle"], t["trade"], t["nstatus"], t["errors"], t["warnings"], t["infos"]]] + \
        [[n["code"], n["title"], n["trade"], _norm_status_text(rep, n), n["errors"], n["warnings"], n["infos"]] for n in rep["norms"]] + \
        ([[], [t["out"]]] + [[o["code"], o["message"]] for o in rep["out_of_model"]] if rep["out_of_model"] else []) + [[], [t["disclaimer"]]]
    sheet2 = [[t["check"], t["code"], t["severity"], t["object"], t["location"], t["message"]]] + \
        [[f["check"], f["norms"], t["sev"][f["severity"]], f["object"], f["location"], f["message"]] for f in rep["findings"]]

    def cell_ref(r, c):
        s = ""
        c += 1
        while c:
            c, m = divmod(c - 1, 26)
            s = chr(65 + m) + s
        return f"{s}{r + 1}"

    def sheet_xml(rows, widths, bold_rows):
        x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
             "<cols>" + "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths)) + "</cols><sheetData>"]
        for ri, row in enumerate(rows):
            x.append(f'<row r="{ri + 1}">')
            for ci, v in enumerate(row):
                st = ' s="1"' if ri in bold_rows else ""
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    x.append(f'<c r="{cell_ref(ri, ci)}"{st}><v>{v}</v></c>')
                else:
                    x.append(f'<c r="{cell_ref(ri, ci)}" t="inlineStr"{st}><is><t xml:space="preserve">{escape(str(v))}</t></is></c>')
            x.append("</row>")
        x.append("</sheetData></worksheet>")
        return "".join(x)

    head1 = {0, next(i for i, row in enumerate(sheet1) if row[:1] == [t["code"]])}
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        f'<sheet name="{escape(t["summary"][:31])}" sheetId="1" r:id="rId1"/><sheet name="{escape(t["details"][:31])}" sheetId="2" r:id="rId2"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
        '<cellXfs count="2"><xf fontId="0"/><xf fontId="1" applyFont="1"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": sheet_xml(sheet1, [30, 60, 26, 34, 10, 14, 14], head1),
        "xl/worksheets/sheet2.xml": sheet_xml(sheet2, [40, 26, 16, 30, 16, 90], {0}),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


# ---- PDF (A4, Helvetica, WinAnsi; a small writer: text, filled boxes, lines, page numbers) ------------------------
# Helvetica / Helvetica-Bold widths (1/1000 em) of the characters 32..126 (Adobe AFM); others: 556
_HW = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
       556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
       667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556,
       556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_HBW = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
        556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
        667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611,
        611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
_W, _H, _M = 595.28, 841.89, 42.0  # A4 in points, margin


def _win(s: str) -> str:
    """The text in WinAnsi (cp1252), what cannot be written replaced; typographic signs kept where they exist."""
    s = str(s).replace("\u202f", " ").replace("\u2009", " ").replace("\u26a0", "!").replace("\u2139", "i").replace("\u2714", "").replace("\u2716", "")
    return s.encode("cp1252", "replace").decode("cp1252")


def _tw(s: str, size: float, bold: bool = False) -> float:
    w = _HBW if bold else _HW
    return sum(w[ord(c) - 32] if 32 <= ord(c) <= 126 else 556 for c in s) * size / 1000


def _wrap(s: str, width: float, size: float, bold: bool = False) -> list:
    out = []
    for para in _win(s).split("\n"):
        line = ""
        for word in para.split(" "):
            cand = (line + " " + word) if line else word
            if _tw(cand, size, bold) <= width:
                line = cand
                continue
            if line:
                out.append(line)
            while _tw(word, size, bold) > width:  # a word longer than the column: cut it
                k = max(1, int(len(word) * width / max(_tw(word, size, bold), 1)))
                out.append(word[:k])
                word = word[k:]
            line = word
        out.append(line)
    return out or [""]


class _Pdf:
    def __init__(self, footer):
        self.pages, self.ops, self.y, self.footer = [], [], 0.0, footer
        self.new_page()

    def new_page(self):
        if self.ops:
            self.pages.append(self.ops)
        self.ops, self.y = [], _H - _M

    def need(self, h):
        if self.y - h < _M + 18:
            self.new_page()

    @staticmethod
    def _esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def text(self, x, y, s, size=10, bold=False, rgb=(0x22, 0x22, 0x22)):
        r, g, b = (c / 255 for c in rgb)
        self.ops.append(f"BT /{'F2' if bold else 'F1'} {size} Tf {r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {y:.2f} Td ({self._esc(_win(s))}) Tj ET")

    def rect(self, x, y, w, h, rgb, fill=True):
        r, g, b = (c / 255 for c in rgb)
        self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} {'rg' if fill else 'RG'} {x:.2f} {y:.2f} {w:.2f} {h:.2f} re {'f' if fill else 'S'}")

    def line(self, x1, y1, x2, y2, rgb=(0xCC, 0xCC, 0xDD), w=0.5):
        r, g, b = (c / 255 for c in rgb)
        self.ops.append(f"{w} w {r:.3f} {g:.3f} {b:.3f} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def badge(self, x, y, s, key, size=8.5):
        w = _tw(_win(s), size, True) + 10
        self.rect(x, y - 3, w, size + 5, COLOURS[key])
        self.text(x + 5, y, s, size, True, (255, 255, 255))
        return w

    def heading(self, s):
        self.need(90)  # a title is not left alone at the bottom of a page
        self.y -= 16
        self.text(_M, self.y, s, 13, True, (0x1E, 0x3A, 0x5F))
        self.y -= 5
        self.line(_M, self.y, _W - _M, self.y, (0x1E, 0x3A, 0x5F), 0.8)
        self.y -= 12

    def para(self, s, size=9.5, rgb=(0x44, 0x44, 0x44)):
        for ln in _wrap(s, _W - 2 * _M, size):
            self.need(size + 3)
            self.text(_M, self.y, ln, size, False, rgb)
            self.y -= size + 3

    def table(self, cols, header, rows, badge_col=None, size=8.5):
        """cols: widths (sum = page width); rows: lists of strings; badge_col: (index, [status key per row])."""
        lh = size + 2.5

        def head():
            self.need(lh + 6)
            self.rect(_M, self.y - 4, _W - 2 * _M, lh + 4, (0x1E, 0x3A, 0x5F))
            x = _M
            for w, hcell in zip(cols, header):
                self.text(x + 3, self.y, hcell, size, True, (255, 255, 255))
                x += w
            self.y -= lh + 5
        head()
        for ri, row in enumerate(rows):
            cells = [_wrap(v, w - 6, size) for w, v in zip(cols, row)]
            h = max(len(c) for c in cells) * lh + 3
            if self.y - h < _M + 18:
                self.new_page()
                head()
            x = _M
            for ci, (w, lines) in enumerate(zip(cols, cells)):
                if badge_col and ci == badge_col[0]:
                    self.badge(x + 3, self.y, lines[0] if len(lines) == 1 else row[ci], badge_col[1][ri], size - 0.5)
                else:
                    for k, ln in enumerate(lines):
                        self.text(x + 3, self.y - k * lh, ln, size)
                x += w
            self.y -= h
            self.line(_M, self.y + lh - 2, _W - _M, self.y + lh - 2, (0xE4, 0xE7, 0xEC))

    def bytes(self) -> bytes:
        self.pages.append(self.ops)
        n = len(self.pages)
        objs = ["<< /Type /Catalog /Pages 2 0 R >>", None,
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
        kids = []
        for i, ops in enumerate(self.pages):
            foot = self.footer(i + 1, n)
            ops = ops + [f"BT /F1 7.5 Tf 0.45 0.45 0.45 rg {_M:.2f} 24 Td ({self._esc(_win(foot[0]))}) Tj ET",
                         f"BT /F1 7.5 Tf 0.45 0.45 0.45 rg {_W - _M - _tw(_win(foot[1]), 7.5):.2f} 24 Td ({self._esc(_win(foot[1]))}) Tj ET"]
            stream = "\n".join(ops).encode("cp1252", "replace")
            objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
            objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_W} {_H}] /Contents {len(objs)} 0 R "
                        f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>")
            kids.append(f"{len(objs)} 0 R")
        objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {n} >>"
        out, offs = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
        for i, o in enumerate(objs):
            offs.append(len(out))
            body = o if isinstance(o, bytes) else o.encode("latin-1")
            out += f"{i + 1} 0 obj\n".encode() + body + b"\nendobj\n"
        x = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
        out += "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
        out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()
        return bytes(out)


def _pdf(rep: dict) -> bytes:
    t = T[rep["lang"]]
    pdf = _Pdf(lambda p, n: (f"{rep['product']} {rep['version']} — {t['title']} — {rep['reference']}", t["page"].format(p=p, n=n)))
    # title block
    pdf.text(_M, pdf.y, "EtapX", 11, True, (0x1E, 0x3A, 0x5F))
    ref = rep["reference"]
    pdf.text(_W - _M - _tw(ref, 9), pdf.y, ref, 9, False, (0x55, 0x55, 0x55))
    pdf.y -= 20
    pdf.text(_M, pdf.y, t["title"], 18, True, (0x1E, 0x3A, 0x5F))
    pdf.y -= 9
    pdf.rect(_M, pdf.y, _W - 2 * _M, 2.2, (0x1E, 0x3A, 0x5F))
    pdf.y -= 16
    for k, v in _ident_rows(rep):  # the identification block
        lines = _wrap(v, _W - 2 * _M - 170, 9.5)
        pdf.need(len(lines) * 12.5 + 2)
        pdf.rect(_M, pdf.y - 4 - (len(lines) - 1) * 12.5, 160, len(lines) * 12.5 + 1, (0xF4, 0xF6, 0xF9))
        pdf.text(_M + 5, pdf.y, k, 9.5, True, (0x55, 0x55, 0x55))
        for i, ln in enumerate(lines):
            pdf.text(_M + 170, pdf.y - i * 12.5, ln, 9.5)
        pdf.y -= len(lines) * 12.5 + 1.5
    # summary
    pdf.heading(t["summary"])
    pdf.text(_M, pdf.y, t["status"] + " :", 10.5, True)
    pdf.badge(_M + _tw(_win(t["status"] + " :"), 10.5, True) + 14, pdf.y, t["st"][rep["status"]], rep["status"], 10.5)
    pdf.y -= 24
    if rep["status"] == "empty":
        pdf.para(t["empty"], 10, (0x33, 0x33, 0x33))
        pdf.y -= 8
    x = _M
    for key, lab, n in (("error", t["errors"], rep["counts"]["errors"]), ("warning", t["warnings"], rep["counts"]["warnings"]),
                        ("info", t["infos"], rep["counts"]["infos"])):
        pdf.rect(x, pdf.y - 8, 130, 30, (0xDD, 0xDD, 0xEE), fill=False)
        pdf.text(x + 8, pdf.y + 6, str(n), 15, True, COLOURS[key])
        pdf.text(x + 8, pdf.y - 4, lab, 8.5, False, (0x55, 0x55, 0x55))
        x += 140
    pdf.y -= 24
    # per standard
    pdf.heading(t["by_norm"])
    w = _W - 2 * _M
    pdf.table([w * .13, w * .33, w * .19, w * .2, w * .05, w * .05, w * .05],
              [t["code"], t["ntitle"], t["trade"], t["nstatus"], "E", "!", "i"],
              [[n["code"], n["title"], n["trade"], _norm_status_text(rep, n), str(n["errors"]), str(n["warnings"]), str(n["infos"])]
               for n in rep["norms"]], badge_col=(3, [n["status"] for n in rep["norms"]]))
    pdf.y -= 4
    pdf.para(f"E = {t['errors']} · ! = {t['warnings']} · i = {t['infos']}", 8, (0x77, 0x77, 0x77))
    # deviations by check
    pdf.heading(t["details"])
    groups = {}
    for f in rep["findings"]:
        groups.setdefault((f["check"], f["norms"]), []).append(f)
    if not groups:
        pdf.para(t["none"])
    for (c, ns), fs in groups.items():
        pdf.need(40)
        pdf.y -= 4
        pdf.text(_M, pdf.y, f"{c}  ({len(fs)})", 10, True)
        pdf.text(_M + _tw(_win(f"{c}  ({len(fs)})"), 10, True) + 8, pdf.y, ns, 8.5, False, (0x77, 0x77, 0x77))
        pdf.y -= 14
        pdf.table([w * .16, w * .22, w * .14, w * .48], [t["severity"], t["object"], t["location"], t["message"]],
                  [[t["sev"][f["severity"]], f["object"], f["location"], f["message"]] for f in fs],
                  badge_col=(0, [f["severity"] for f in fs]))
    if rep["out_of_model"]:
        pdf.heading(t["out"])
        pdf.para(t["out_help"])
        pdf.y -= 3
        for o in rep["out_of_model"]:
            pdf.para(f"{o['code']} — {o['message']}", 9, (0x33, 0x33, 0x33))
            pdf.y -= 2
    pdf.y -= 8
    pdf.need(30)
    pdf.line(_M, pdf.y + 6, _W - _M, pdf.y + 6)
    pdf.para(t["disclaimer"], 8.5, (0x66, 0x66, 0x66))
    return pdf.bytes()
