"""Build EtapX_AI_architecture.pptx (2 slides, OOXML by hand, stdlib only) + an HTML preview of the same layout.

Usage: python -I build_pptx.py <out_dir>
"""
import html
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EMU = 12700  # per point
W, H = 960, 540

NAVY, INK, MUTED, WHITE = "122642", "212529", "606870", "FFFFFF"
C = {
    "front": ("E8F1FC", "4285D6"), "api": ("ECECFA", "6862C8"), "orch": ("FFF3E0", "DE8C1E"),
    "llm": ("F6E8FA", "A050BE"), "tools": ("E6F6EC", "2E965A"), "data": ("EEF0F2", "6E7882"),
    "human": ("FFECEC", "CD4646"), "plain": ("FFFFFF", "A0A0A0"),
}
ARROW, DOT, LE, BUL, DASH = "→", "·", "≤", "•", "—"

# ------------------------------------------------------------------ layout model
# element kinds:
#  ("box", x, y, w, h, fill, line, paragraphs, opts)   paragraphs = [(text, size, bold, color, align)]
#  ("arrow", x1, y1, x2, y2, color, weight)


def para(text, size, bold=False, color=INK, align="ctr"):
    return (text, size, bold, color, align)


def box(x, y, w, h, style, title, body="", size=9, anchor="ctr", align="ctr", title_size=None, geom="roundRect",
        dash=False, bullets=None, line_w=1.25):
    fill, line = C[style] if isinstance(style, str) else style
    ps = [para(title, title_size or size + 1, True, INK, align)]
    if body:
        ps.append(para(body, size, False, INK, align))
    for b in bullets or []:
        ps.append(para(BUL + " " + b, size, False, INK, "l"))
    return ("box", x, y, w, h, fill, line, ps, {"anchor": anchor, "geom": geom, "dash": dash, "line_w": line_w})


def label(x, y, w, h, text, size, color=INK, bold=False, align="l"):
    return ("box", x, y, w, h, None, None, [para(text, size, bold, color, align)], {"anchor": "t", "geom": "rect"})


def arrow(x1, y1, x2, y2, color=MUTED, weight=1.75):
    return ("arrow", x1, y1, x2, y2, color, weight)


def header(title, subtitle):
    return [("box", 0, 0, W, 56, NAVY, None, [], {"anchor": "t", "geom": "rect"}),
            label(24, 4, 900, 32, title, 22, WHITE, True),
            label(24, 33, 900, 18, subtitle, 11, "BECDE1")]


LX, LW, BX, BW = 16, 92, 116, 830


def band(y, h, style, name):
    fill, line = C[style]
    return ("box", LX, y, LW, h, line, None, [para(n, 10, True, WHITE) for n in name.split("\n")],
            {"anchor": "ctr", "geom": "roundRect"})


def row(y, h, style, items, size=8):
    out, g = [], 8
    total = sum(i[2] for i in items)
    x = BX
    for t, b, wt in items:
        w = (BW - g * (len(items) - 1)) * wt / total
        out.append(box(x, y, w, h, style, t, b, size=size))
        x += w + g
    return out


MCP = ("E3F4F7", "1A8A9E")  # MCP layer colour
C["mcp"] = MCP


def slide1():
    """End-to-end layered architecture."""
    els = header(f"EtapX AI architecture {DOT} end-to-end view",
                 f"Front {ARROW} API {ARROW} agent orchestration {ARROW} LLM backends {ARROW} MCP tools registry "
                 f"{ARROW} engines {ARROW} data   (pure Python standard library: no AI SDK, no agent framework)")
    bands = [
        ("front", "Front\n(static JS)", [
            ("Chat panel", f"assistant.js {DOT} turns, steps, proposals, Apply / Reject", 1.3),
            ("Voice", f"assistant_voice.js {DOT} MediaRecorder {ARROW} WAV", 1),
            ("Attachments", f"assistant_files.js {DOT} image, PDF, xlsx, docx, .qet", 1.1),
            ("Dashboard cards", f"assistant_dashboard.js {DOT} deterministic, no LLM", 1),
            ("Settings", f"assistant_settings.js {DOT} backend, model, key, tests", 1)]),
        ("api", "API\n(api.py)", [
            ("/assistant/* (stdlib ThreadingHTTPServer)",
             f"sessions {DOT} messages {DOT} proposals/{{id}}/apply|reject {DOT} attachments {DOT} transcribe {DOT} settings", 2.1),
            ("AuthN / AuthZ", f"session cookie (sha256 token) {DOT} per-module rights: read design|manage, "
                              f"apply = write, settings = admin", 1.8),
            ("Multi-tenancy", "one SQLite Store + Assistant per organisation; guest = shared project only", 1.3)]),
        ("orch", "Agent\norchestration", [
            ("Assistant.send()", "replays history (per backend format), builds context: project, module, UI language", 1.2),
            ("make_backend (auto)", f"Anthropic key {ARROW} Claude; LiteLLM URL + model {ARROW} LiteLLM; else offline", 1.05),
            ("Tool-use loop", f"{LE} 12 rounds per turn {DOT} tool results truncated at 12,000 chars", 0.95),
            ("ToolExecutor", f"dispatch + guardrails {DOT} actor = agent on behalf of user {DOT} intent text {DOT} "
                             f"PROPOSAL_PENDING", 1.3),
            ("System prompt", "prompts.py (FR rules) + context; SHA fingerprint kept as provenance", 1)]),
        ("llm", "LLM\nbackends", [
            ("ClaudeBackend", f"Anthropic Messages API, tool_use, urllib {DOT} default claude-sonnet-5-5, "
                              f"max_tokens 4096", 1.3),
            ("OpenAICompatBackend", f"LiteLLM /v1/chat/completions {DOT} function calling, tool_choice auto", 1.2),
            ("OfflinePlanner", "rule-based FR/EN planner, same tool calls, no LLM", 1),
            ("Whisper STT", "OpenAI-compatible /audio/transcriptions or whisper.cpp /inference", 1.1)]),
        ("mcp", "MCP\nlayer", [
            ("Tools registry", f"catalog.TOOLS: Tool(kind, params, major, description) {DOT} 101 domain tools "
                               f"+ 7 control tools", 1.35),
            ("Discovery", f"GET /tools {ARROW} name, kind, major, description, param schema (108 entries)", 1.15),
            ("Invocation", f"POST /projects/{{id}}/tools/{{name}} {ARROW} {{ok, data, warnings, errors, command_id, "
                           f"revision_id, status}}", 1.35),
            ("Agent tool set", f"126 tools {ARROW} Anthropic tool schema / OpenAI functions; human-only tools "
                               f"never exposed", 1.2)]),
        ("tools", "Engines", [
            (f"Recipes {ARROW} generator", "25 parameterised circuits: LLM picks recipe + params, code places "
                                         "and wires", 1.3),
            ("CommandPipeline", f"schema {ARROW} invariants {ARROW} DRC {ARROW} commit policy {ARROW} revision", 1.35),
            ("DRC", "deterministic rules, suggested_fix = ready-to-run tool call", 1),
            ("search_docs", "TF-IDF over user-guide sections (no embeddings)", 1)]),
        ("data", "Data", [
            ("Organisation SQLite DB", f"projects, commands, revisions {DOT} assistant_sessions / messages / "
                                       f"attachments", 1.5),
            ("Integrity (lot 0)", f"chained, sealed revisions {DOT} AI provenance: backend, model, prompt hash, "
                                  f"session, approved_by", 1.45),
            ("assistant.json", "outside the DB; API key DPAPI-encrypted, never returned by the API", 1.15),
            ("Platform DB", "orgs, accounts (scrypt), sessions, audit", 0.9)]),
    ]
    y, h, gap = 64, 53, 8.5
    ax = BX + BW / 2
    for i, (s, name, items) in enumerate(bands):
        els.append(band(y, h, s, name))
        els.extend(row(y, h, s, items))
        if i < len(bands) - 1:
            els.append(arrow(LX + LW / 2, y + h, LX + LW / 2, y + h + gap, NAVY, 1.5))
        y += h + gap
    els.append(label(16, 512, 930, 18, "MCP layer = MCP-equivalent tool registry with discovery and invocation over "
                                       "HTTP/JSON (not the MCP JSON-RPC transport). Counts measured in the code, "
                                       "December 2026. Sources: see the note delivered with this deck.", 8, MUTED))
    return els


def slide2():
    """One agent turn: loop, MCP tools registry, guardrails."""
    els = header(f"Agent turn, MCP tools registry & guardrails",
                 f"What happens on POST /assistant/sessions/{{sid}}/messages {DOT} the LLM proposes, the pipeline "
                 f"validates, a human commits")
    # flow (left part)
    y1, y2, y3, bh = 74, 168, 272, 62
    # row 1
    els.append(box(16, y1, 128, bh, "front", "1. Front", "text, dictation (Whisper) or files", size=9))
    els.append(box(160, y1, 190, bh, "orch", "2. Assistant.send()", "history + context; integrity.provenance() scope "
                                                                     "opened for the turn", size=9))
    els.append(box(366, y1, 238, bh, "llm", "3. LLM backend.run()", f"Claude / LiteLLM / offline {DOT} system prompt "
                                                                      f"+ 126 tool schemas", size=9))
    els.append(arrow(145, y1 + bh / 2, 159, y1 + bh / 2))
    els.append(arrow(351, y1 + bh / 2, 365, y1 + bh / 2))
    # row 2: loop
    els.append(box(352, y2, 252, bh + 10, "mcp", f"4. MCP call {DOT} tool_use {ARROW} ToolExecutor",
                   f"guest scope {DOT} PROPOSAL_PENDING {DOT} bad input returned to the LLM, never raised", size=9))
    els.append(box(16, y2, 320, bh + 10, "mcp", "5. Tools registry dispatch",
                   f"query {ARROW} read result {DOT} mutation {ARROW} CommandPipeline {DOT} recipes {ARROW} generator",
                   size=9))
    els.append(arrow(540, y1 + bh + 1, 540, y2 - 1))
    els.append(arrow(351, y2 + 36, 337, y2 + 36))
    els.append(arrow(420, y2 - 1, 420, y1 + bh + 1, MUTED, 1.25))
    els.append(label(306, y1 + bh + 4, 112, 26, f"tool_result {DOT} loop {LE} 12", 8, MUTED, False, "r"))
    # row 3: pipeline + approval
    els.append(box(16, y3, 180, 78, "tools", "6. CommandPipeline", f"schema {ARROW} invariants {ARROW} DRC {ARROW} "
                                                                     "commit policy", size=9))
    els.append(box(212, y3, 186, 78, "human", "7. Pending proposal", "major tool, bulk > 10 entities or new DRC errors "
                                                                        f"{ARROW} pending_approval", size=9))
    els.append(box(414, y3, 190, 78, "data", "8. Human Apply / Reject", f"POST .../apply {ARROW} sealed revision "
                                                                          "+ AI provenance (approved_by: user)", size=9))
    els.append(arrow(106, y2 + bh + 11, 106, y3 - 1))
    els.append(arrow(197, y3 + 39, 211, y3 + 39))
    els.append(arrow(399, y3 + 39, 413, y3 + 39))
    # registry panel (right)
    els.append(box(620, 70, 324, 290, "mcp", "MCP tools registry (catalog.py)", size=10.5, title_size=13, anchor="t",
                   align="l", bullets=[
                       "Tool(kind, params, major, description): 39 query, 62 mutation, 7 control (run_drc, "
                       "commit / rollback, history, undo / redo, nav)",
                       "Discovery: GET /tools returns the 108 entries with a typed param schema",
                       "Invocation: POST /projects/{id}/tools/{name} with params, actor, intent_text, dry_run, "
                       "based_on_revision",
                       "Same envelope for agents and UI: {ok, data, warnings, errors, command_id, revision_id, status}",
                       "Agent view: 101 domain + 23 assistant tools + run_drc, get_change_history = 126, emitted as "
                       "Anthropic tools or OpenAI functions",
                       "10 tools flagged major: always held for human approval"]))
    # bottom row
    els.append(box(16, 368, 300, 118, "human", "Guardrails in code, not in the prompt", size=8.5, title_size=10.5,
                   anchor="t", align="l", bullets=[
                       "commit / reject / rollback never exposed to the LLM",
                       "one pending proposal blocks further mutations",
                       "every call: actor = agent on behalf of user + intent text",
                       "guest: shared project only, rights by share role"]))
    els.append(box(326, 368, 300, 118, "data", "Traceability & observability", size=8.5, title_size=10.5,
                   anchor="t", align="l", bullets=[
                       "full transcript in assistant_messages (per backend format)",
                       "provenance sealed with the revision: model, prompt hash, planner version",
                       "no metrics / tracing / logging stack found"]))
    els.append(box(636, 368, 308, 118, "plain", "Not found in the code", size=8.5, title_size=10.5, anchor="t",
                   align="l", dash=True, bullets=[
                       "MCP JSON-RPC transport (stdio / SSE) or MCP SDK",
                       "embeddings, vector DB",
                       "response streaming",
                       "AI SDK or agent framework (LangChain etc.)"]))
    els.append(label(16, 496, 930, 30, "Design choice: the LLM chooses tools and parameters; deterministic code "
                                       "(recipes, pipeline, DRC) produces and checks the model; a person commits. "
                                       "Sources: see the note delivered with this deck.", 9, MUTED))
    return els


SLIDES = [slide1(), slide2()]

# ------------------------------------------------------------------ OOXML
NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
HDR = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


def e(v):
    return int(round(v * EMU))


def fill_xml(color):
    return f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>' if color else "<a:noFill/>"


def sp_xml(i, el):
    _, x, y, w, h, fill, line, ps, o = el
    ln = (f'<a:ln w="{e(o.get("line_w", 1.25))}">{fill_xml(line)}'
          f'{"<a:prstDash val=\"dash\"/>" if o.get("dash") else ""}</a:ln>') if line else "<a:ln><a:noFill/></a:ln>"
    geom = o.get("geom", "roundRect")
    av = '<a:gd name="adj" fmla="val 12000"/>' if geom == "roundRect" else ""
    paras = []
    for k, (text, size, bold, color, align) in enumerate(ps):
        spc = '<a:spcBef><a:spcPts val="500"/></a:spcBef>' if align == "l" and k > 0 and len(ps) > 2 else ""
        paras.append(f'<a:p><a:pPr algn="{align}">{spc}</a:pPr><a:r><a:rPr lang="en-US" sz="{int(size * 100)}" '
                     f'b="{1 if bold else 0}" dirty="0">{fill_xml(color)}<a:latin typeface="Segoe UI"/>'
                     f'<a:cs typeface="Segoe UI"/></a:rPr><a:t>{escape(text)}</a:t></a:r></a:p>')
    if not paras:
        paras = ['<a:p><a:endParaRPr lang="en-US"/></a:p>']
    ins = 'lIns="63500" tIns="38100" rIns="63500" bIns="38100"' if fill else 'lIns="25400" tIns="12700" rIns="25400" bIns="12700"'
    if o.get("anchor") == "t" and fill:
        ins = 'lIns="127000" tIns="101600" rIns="101600" bIns="63500"'
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Shape {i}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(x)}" y="{e(y)}"/><a:ext cx="{e(w)}" cy="{e(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="{geom}"><a:avLst>{av}</a:avLst></a:prstGeom>{fill_xml(fill)}{ln}</p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" {ins} anchor="{o.get("anchor", "ctr")}" rtlCol="0"><a:noAutofit/></a:bodyPr>'
            f'<a:lstStyle/>{"".join(paras)}</p:txBody></p:sp>')


def cxn_xml(i, el):
    _, x1, y1, x2, y2, color, weight = el
    return (f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{i}" name="Arrow {i}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(min(x1, x2))}" y="{e(min(y1, y2))}"/>'
            f'<a:ext cx="{e(abs(x2 - x1))}" cy="{e(abs(y2 - y1))}"/></a:xfrm>'
            f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
            f'<a:ln w="{e(weight)}">{fill_xml(color)}<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>')


def slide_xml(els):
    body = "".join(sp_xml(i + 2, el) if el[0] == "box" else cxn_xml(i + 2, el) for i, el in enumerate(els))
    return (HDR + f'<p:sld {NS}><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/>'
            '</p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/>'
            f'<a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>{body}</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


THEME = HDR + '''<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="EtapX"><a:themeElements>
<a:clrScheme name="EtapX"><a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1><a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1>
<a:dk2><a:srgbClr val="122642"/></a:dk2><a:lt2><a:srgbClr val="EEF0F2"/></a:lt2><a:accent1><a:srgbClr val="4285D6"/></a:accent1>
<a:accent2><a:srgbClr val="DE8C1E"/></a:accent2><a:accent3><a:srgbClr val="2E965A"/></a:accent3><a:accent4><a:srgbClr val="A050BE"/></a:accent4>
<a:accent5><a:srgbClr val="6862C8"/></a:accent5><a:accent6><a:srgbClr val="CD4646"/></a:accent6><a:hlink><a:srgbClr val="0563C1"/></a:hlink>
<a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme>
<a:fontScheme name="EtapX"><a:majorFont><a:latin typeface="Segoe UI"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
<a:minorFont><a:latin typeface="Segoe UI"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>
<a:fmtScheme name="EtapX"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>
<a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>'''

EMPTY_TREE = ('<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
              '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>'
              '</a:xfrm></p:grpSpPr></p:spTree></p:cSld>')
MASTER = (HDR + f'<p:sldMaster {NS}>' + EMPTY_TREE.replace('<p:cSld>', '<p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>') +
          '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
          'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
          '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
LAYOUT = HDR + f'<p:sldLayout {NS} type="blank" preserve="1">' + EMPTY_TREE.replace('<p:cSld>', '<p:cSld name="Blank">') + \
    '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'

REL = '<Relationship Id="{}" Type="http://schemas.openxmlformats.org/{}" Target="{}"/>'


def rels(*items):
    return (HDR + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(REL.format(*i) for i in items) + "</Relationships>")


OD = "officeDocument/2006/relationships/"


def write_pptx(path):
    n = len(SLIDES)
    ct = (HDR + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
          '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
          '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
          '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
          + "".join(f'<Override PartName="/ppt/slides/slide{k}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
                    for k in range(1, n + 1)) + "</Types>")
    pres = (HDR + f'<p:presentation {NS} saveSubsetFonts="1">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>'
            + "".join(f'<p:sldId id="{255 + k}" r:id="rId{k + 1}"/>' for k in range(1, n + 1)) +
            f'</p:sldIdLst><p:sldSz cx="{e(W)}" cy="{e(H)}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
    pres_rels = rels(("rId1", OD + "slideMaster", "slideMasters/slideMaster1.xml"),
                     *[(f"rId{k + 1}", OD + "slide", f"slides/slide{k}.xml") for k in range(1, n + 1)],
                     (f"rId{n + 2}", OD + "theme", "theme/theme1.xml"))
    core = (HDR + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>EtapX AI architecture</dc:title></cp:coreProperties>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels(("rId1", OD + "officeDocument", "ppt/presentation.xml"),
                                       ("rId2", "package/2006/relationships/metadata/core-properties", "docProps/core.xml")))
        z.writestr("docProps/core.xml", core)
        z.writestr("ppt/presentation.xml", pres)
        z.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        z.writestr("ppt/theme/theme1.xml", THEME)
        z.writestr("ppt/slideMasters/slideMaster1.xml", MASTER)
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels",
                   rels(("rId1", OD + "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", OD + "theme", "../theme/theme1.xml")))
        z.writestr("ppt/slideLayouts/slideLayout1.xml", LAYOUT)
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels",
                   rels(("rId1", OD + "slideMaster", "../slideMasters/slideMaster1.xml")))
        for k, els in enumerate(SLIDES, 1):
            z.writestr(f"ppt/slides/slide{k}.xml", slide_xml(els))
            z.writestr(f"ppt/slides/_rels/slide{k}.xml.rels",
                       rels(("rId1", OD + "slideLayout", "../slideLayouts/slideLayout1.xml")))


# ------------------------------------------------------------------ HTML preview (same layout, 1 pt = 1 px * scale)
def write_preview(path, scale=1.5):
    out = ['<html><head><meta charset="utf-8"><style>body{margin:0;background:#888;font-family:"Segoe UI"}'
           '.s{position:relative;background:#fff;margin:12px;overflow:hidden}.b{position:absolute;box-sizing:border-box;'
           'display:flex;flex-direction:column;overflow:hidden}.b p{margin:0;white-space:pre-wrap}</style></head><body>']
    for els in SLIDES:
        out.append(f'<div class="s" style="width:{W * scale}px;height:{H * scale}px">')
        svg = []
        for el in els:
            if el[0] == "box":
                _, x, y, w, h, fill, line, ps, o = el
                anchor = {"t": "flex-start", "ctr": "center"}[o.get("anchor", "ctr")]
                pad = (8 * scale, 7 * scale) if (o.get("anchor") == "t" and fill) else ((3 * scale, 5 * scale) if fill else (1, 2))
                style = (f"left:{x * scale}px;top:{y * scale}px;width:{w * scale}px;height:{h * scale}px;justify-content:{anchor};"
                         f"padding:{pad[0]}px {pad[1]}px;background:{'#' + fill if fill else 'transparent'};"
                         f"border:{(str(1.25 * scale) + 'px ' + ('dashed' if o.get('dash') else 'solid') + ' #' + line) if line else 'none'};"
                         f"border-radius:{(min(w, h) * 0.12 * scale) if o.get('geom') == 'roundRect' else 0}px")
                inner = "".join(
                    f'<p style="font-size:{s * scale}px;font-weight:{700 if b else 400};color:#{c};text-align:'
                    f'{"left" if a == "l" else "center"};{"margin-top:" + str(5 * scale) + "px" if a == "l" and k and len(ps) > 2 else ""}">'
                    f'{html.escape(t)}</p>' for k, (t, s, b, c, a) in enumerate(ps))
                out.append(f'<div class="b" style="{style}">{inner}</div>')
            else:
                _, x1, y1, x2, y2, color, wt = el
                svg.append(f'<line x1="{x1 * scale}" y1="{y1 * scale}" x2="{x2 * scale}" y2="{y2 * scale}" '
                           f'stroke="#{color}" stroke-width="{wt * scale}" marker-end="url(#m{color})"/>')
        markers = "".join(f'<marker id="m{c}" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">'
                          f'<path d="M0,0 L6,3 L0,6 z" fill="#{c}"/></marker>' for c in {MUTED, NAVY})
        out.append(f'<svg style="position:absolute;left:0;top:0" width="{W * scale}" height="{H * scale}">'
                   f'<defs>{markers}</defs>{"".join(svg)}</svg></div>')
    out.append("</body></html>")
    Path(path).write_text("".join(out), encoding="utf-8")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    write_pptx(out / "EtapX_AI_architecture.pptx")
    write_preview(out / "_build" / "preview.html")
    print("ok", out / "EtapX_AI_architecture.pptx")
