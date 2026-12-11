"""Synoptic folios (synoptiques) generated from the project data.

Two block diagrams are derived from the multi-line schematic:

* ``architecture`` -- one block per LOCATION (IEC 81346 "+": cabinet,
  desk, field...), from the element information ``location`` or, when an
  element has none, its folio's location (``locmach``);
* ``function`` -- one block per FUNCTION / installation ("="), from the
  element information ``plant`` or its folio's ``plant``.

The links between blocks are the electrical potentials that join
elements of two blocks (computed by potentials.py: wires, junctions and
folio reports are followed), with the number of conductors, the cable
names, sections and wire numbers carried by those wires.

The synoptic is drawn on its own folio as QET texts and shapes (the
folio's <inputs> / <shapes>): it adds no element and no wire, so it
changes neither the bill of materials, the wiring lists nor the DRC. It
is a derived view: ``generate_synoptic`` on an existing synoptic folio
redraws it from the current schematic.

The third synoptic, the distribution synoptic (single-line, sources ->
main board -> sub-boards -> loads), is generated from a description by
electra_backend.distribution.generator (cascade of distribution folios
linked by folio reports).

The folio is marked with two folio properties that QElectroTech keeps:
``etap_synoptic`` = the kind, ``etap_synoptic_map`` = the block rectangles
("key@x,y,w,h;..."), so the web editor can make the blocks clickable.
"""

from __future__ import annotations

import re
from typing import Optional

from . import annotations, folio
from .model import Project, QetParseError

KIND_FIELD = "etap_synoptic"
MAP_FIELD = "etap_synoptic_map"
POS_FIELD = "etap_synoptic_pos"   # boxes moved by the user: "key@x,y;..."
KINDS = {
    #            element info, folio attr, prefix, title
    "architecture": ("location", "locmach", "+", "Synoptique d'architecture"),
    "function": ("plant", "plant", "=", "Synoptique fonctionnel"),
}
NO_KEY = ""
_NOT_EQUIPMENT = {"next_report", "previous_report", "thumbnail"}

BLOCK_W, BLOCK_GAP, PAD = 190.0, 60.0, 8.0
LINE_H, TITLE_SIZE, TEXT_SIZE, LINK_SIZE = 14.0, 13, 10, 9
MAX_REFS = 8


def synoptic_kind(diagram) -> Optional[str]:
    k = folio.folio_custom_fields(diagram).get(KIND_FIELD)
    return k if k in KINDS else None


def _natural(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s or "")]


def _is_equipment(dev) -> bool:
    from .potentials import is_connection_element

    return dev.link_type not in _NOT_EQUIPMENT and not is_connection_element(dev)


def _source_diagrams(project: Project) -> list:
    """The folios the synoptic is computed from: the multi-line schematic
    (not the distribution diagram, which shows the same equipment again,
    nor other synoptics)."""
    from .distribution import is_distribution

    plain = [d for d in project.diagrams if not synoptic_kind(d) and not is_distribution(d)]
    if any(d.devices for d in plain):
        return plain
    return [d for d in project.diagrams if not synoptic_kind(d)]


def block_key(project: Project, dev, kind: str) -> str:
    info, attr, prefix, _ = KINDS[kind]
    v = (dev.informations.get(info) or "").strip()
    if not v:
        v = (project._diagram_of(dev.diagram_id).attrs.get(attr) or "").strip()
    if v and v[0] not in "+=-":  # an IEC 81346 aspect sign already given is kept
        v = prefix + v
    return v


def analyse(project: Project, kind: str) -> dict:
    """{"kind", "blocks": [{key, label, devices, refs, strips, folios}],
    "links": [{a, b, potentials, wires, cables, sections, nums}]}."""
    from .potentials import compute_potentials

    if kind not in KINDS:
        raise QetParseError(f"kind must be one of {sorted(KINDS)}")
    sources = _source_diagrams(project)
    src_ids = {d.id for d in sources}
    order = {d.id: i for i, d in enumerate(project.diagrams)}
    blocks: dict = {}
    term_block: dict = {}
    for d in sources:
        for dev in d.devices:
            if not _is_equipment(dev):
                continue
            key = block_key(project, dev, kind)
            b = blocks.setdefault(key, {"key": key, "devices": [], "refs": [], "strips": set(), "folios": []})
            b["devices"].append(dev.id)
            ref = dev.reference or ""
            if dev.link_type == "terminal" or "/130_terminals" in (dev.qet_type or ""):
                if ref:
                    b["strips"].add(ref.split(":")[0])
            elif ref and dev.link_type != "slave":
                b["refs"].append(ref)
            if d.id not in b["folios"]:
                b["folios"].append(d.id)
            for t in dev.terminals:
                term_block[(d.id, t.id)] = key
    pairs: dict = {}
    for pot in compute_potentials(project):
        keys = sorted({term_block[t] for t in pot["terminals"] if t in term_block})
        if len(keys) < 2:
            continue
        conds = [c for c in pot["conductors"] if c.diagram_id in src_ids]
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                link = pairs.setdefault((a, b), {"a": a, "b": b, "potentials": 0, "wires": 0, "cables": set(),
                                                 "sections": set(), "nums": set()})
                link["potentials"] += 1
                link["wires"] += len(conds)
                for c in conds:
                    if c.cable:
                        link["cables"].add(c.cable)
                    if c.attrs.get("conductor_section"):
                        link["sections"].add(c.attrs["conductor_section"])
                    if c.num:
                        link["nums"].add(c.num)
    out_blocks = []
    for b in blocks.values():
        b["folios"].sort(key=lambda i: order.get(i, 0))
        b["refs"] = sorted(dict.fromkeys(b["refs"]), key=_natural)
        b["strips"] = sorted(b["strips"], key=_natural)
        b["label"] = b["key"] or ("(sans localisation)" if kind == "architecture" else "(sans fonction)")
        out_blocks.append(b)
    # blocks: keyed ones in natural order, the "no key" block last
    out_blocks.sort(key=lambda b: (b["key"] == NO_KEY, _natural(b["key"])))
    links = []
    for link in pairs.values():
        links.append({**link, "cables": sorted(link["cables"], key=_natural), "sections": sorted(link["sections"], key=_natural),
                      "nums": sorted(link["nums"], key=_natural)})
    links.sort(key=lambda l: (_natural(l["a"]), _natural(l["b"])))
    return {"kind": kind, "blocks": out_blocks, "links": links}


def _folio_names(project: Project, ids: list) -> str:
    return ", ".join(folio.folio_label(project, project._diagram_of(i)) for i in ids)


def _link_label(link: dict) -> str:
    parts = []
    if link["cables"]:
        parts.append(", ".join(link["cables"][:3]) + ("…" if len(link["cables"]) > 3 else ""))
    parts.append(f"{link['potentials']} cond.")
    if link["sections"]:
        parts.append(" / ".join(f"{s} mm²" for s in link["sections"][:3]))
    return " · ".join(parts)


def _clear_drawing(diagram) -> None:
    for tag in ("inputs", "shapes"):
        node = next((c for c in diagram.passthrough_children if c.tag == tag), None)
        if node is not None:
            for child in list(node):
                node.remove(child)


def generate_synoptic(project: Project, kind: str, diagram_id: Optional[str] = None, title: Optional[str] = None,
                      position: Optional[int] = None, reset_layout: bool = False) -> dict:
    """Draw (or redraw) a synoptic folio. Returns {"diagram_id", "blocks",
    "links", "created"}."""
    data = analyse(project, kind)
    if not data["blocks"]:
        raise QetParseError("the project has no element to summarise (place elements on the schematic folios first)")
    created = False
    if diagram_id:
        d = project._diagram_of(diagram_id)
        if d.devices or d.conductors:
            raise QetParseError("STRUCTURAL_CONFLICT: a synoptic is drawn on its own folio; this folio has elements "
                                "(use a new folio or an existing synoptic folio)")
        if title:
            d.title = title
    else:
        d, _ = folio.create_diagram(project, title or KINDS[kind][3], position=position)
        created = True
    _clear_drawing(d)

    blocks, links = data["blocks"], data["links"]
    # block heights: title, counts, references, strips, folios
    contents = []
    for b in blocks:
        lines = [f"{len(b['devices'])} élément(s)"]
        refs = b["refs"]
        if refs:
            lines.append(", ".join(refs[:MAX_REFS]) + (f" … (+{len(refs) - MAX_REFS})" if len(refs) > MAX_REFS else ""))
        if b["strips"]:
            lines.append("Borniers : " + ", ".join(b["strips"]))
        lines.append("Folios : " + _folio_names(project, b["folios"]))
        contents.append(lines)
    wrap = int((BLOCK_W - 2 * PAD) / (TEXT_SIZE * 0.55))
    wrapped = [[seg for line in lines for seg in _wrap(line, wrap)] for lines in contents]
    block_h = max(70.0, max(30 + LINE_H * len(w) + PAD for w in wrapped))

    # positions: the boxes the user moved keep their place (POS_FIELD), the
    # others go on one row, left to right
    n = len(blocks)
    lane_h = 22.0
    saved = {} if reset_layout else synoptic_positions(d)
    b = folio.border_of(d)
    need_w = 2 * 40 + n * BLOCK_W + (n - 1) * BLOCK_GAP
    if b["cols"] * b["colsize"] < need_w and not saved:
        d.attrs["cols"] = str(int(need_w / b["colsize"]) + 1)
    left, top, w, _h = folio.inside_border_rect(d)
    x0 = round((left + max(40.0, (w - (n * BLOCK_W + (n - 1) * BLOCK_GAP)) / 2)) / 10) * 10  # on the 10 grid,
    y0 = round((top + 60.0) / 10) * 10                                                           # like moved boxes
    rects = {}
    for i, blk in enumerate(blocks):
        x, y = saved.get(blk["key"], (x0 + i * (BLOCK_W + BLOCK_GAP), y0))
        rects[blk["key"]] = (x, y, BLOCK_W, block_h)

    annotations.add_text(project, d.id, left + 20, top + 15, d.title or KINDS[kind][3], 14)
    for blk, lines in zip(blocks, wrapped):
        x, y, bw, bh = rects[blk["key"]]
        annotations.add_shape(project, d.id, "Rectangle", x, y, x + bw, y + bh, "#1f4e8c", 2)
        annotations.add_shape(project, d.id, "Line", x, y + 26, x + bw, y + 26, "#1f4e8c", 1)
        annotations.add_text(project, d.id, x + PAD, y + 4, blk["label"], TITLE_SIZE)
        for k, line in enumerate(lines):
            annotations.add_text(project, d.id, x + PAD, y + 30 + k * LINE_H, line, TEXT_SIZE)

    # links. Boxes on the same row: down to a lane under the row, across, up
    # (never through the boxes in between). Otherwise a Z: side to side when
    # the boxes are apart horizontally, bottom to top when one is above the other.
    routes, side_count = [], {}
    for link in links:
        A, B = rects[link["a"]], rects[link["b"]]
        if abs(A[1] - B[1]) < 1e-6:
            route = ("lane", link, "s", "s")
        elif A[0] + A[2] <= B[0] or B[0] + B[2] <= A[0]:
            route = ("h", link, "e" if A[0] < B[0] else "w", "w" if A[0] < B[0] else "e")
        else:
            route = ("v", link, "s" if A[1] < B[1] else "n", "n" if A[1] < B[1] else "s")
        side_count[(link["a"], route[2])] = side_count.get((link["a"], route[2]), 0) + 1
        side_count[(link["b"], route[3])] = side_count.get((link["b"], route[3]), 0) + 1
        routes.append(route)
    side_used: dict = {}

    def port(key, side):
        x, y, bw, bh = rects[key]
        side_used[(key, side)] = side_used.get((key, side), 0) + 1
        f = side_used[(key, side)] / (side_count[(key, side)] + 1)
        return {"s": (x + bw * f, y + bh), "n": (x + bw * f, y), "e": (x + bw, y + bh * f), "w": (x, y + bh * f)}[side]

    lanes: dict = {}
    bottom = max(y + bh for x, y, bw, bh in rects.values())
    right = max(x + bw for x, y, bw, bh in rects.values())
    order = {blk["key"]: i for i, blk in enumerate(blocks)}
    routes.sort(key=lambda r: (r[0] != "lane", abs(order[r[1]["a"]] - order[r[1]["b"]])))
    line = lambda x1, y1, x2, y2: annotations.add_shape(project, d.id, "Line", x1, y1, x2, y2, "#000000", 1.5)  # noqa: E731
    for kind_r, link, sa, sb in routes:
        (ax, ay), (bx, by) = port(link["a"], sa), port(link["b"], sb)
        label = _link_label(link)
        if kind_r == "lane":
            row_y = rects[link["a"]][1]
            row_bottom = max(y + bh for x, y, bw, bh in rects.values() if abs(y - row_y) < 1e-6)
            lanes[row_y] = lanes.get(row_y, 0) + 1
            ly = row_bottom + 40 + (lanes[row_y] - 1) * lane_h
            line(ax, ay, ax, ly), line(ax, ly, bx, ly), line(bx, ly, bx, by)
            annotations.add_text(project, d.id, min(ax, bx) + 6, ly - 13, label, LINK_SIZE)
            bottom = max(bottom, ly)
        elif kind_r == "h":
            mx = (ax + bx) / 2
            line(ax, ay, mx, ay), line(mx, ay, mx, by), line(mx, by, bx, by)
            annotations.add_text(project, d.id, min(ax, mx) + 4, ay - 13, label, LINK_SIZE)
        else:
            my = (ay + by) / 2
            line(ax, ay, ax, my), line(ax, my, bx, my), line(bx, my, bx, by)
            annotations.add_text(project, d.id, min(ax, bx) + 6, my - 13, label, LINK_SIZE)
    note_y = bottom + 30
    if not links:
        annotations.add_text(project, d.id, left + 20, note_y, "Aucune liaison électrique entre ces blocs.", TEXT_SIZE)
        note_y += 20
    annotations.add_text(project, d.id, left + 20, note_y,
                         "Synoptique généré depuis le schéma (" + ("localisations « + »" if kind == "architecture"
                                                                  else "fonctions « = »")
                         + ", liaisons = potentiels communs). Blocs déplaçables ; régénérer après modification du schéma.", 9)
    # the folio grows to hold the drawing
    if b["cols"] * b["colsize"] < right - left + 40:
        d.attrs["cols"] = str(int((right - left + 40) / b["colsize"]) + 1)
    if b["rows"] * b["rowsize"] < note_y - top + 40:
        d.attrs["rows"] = str(int((note_y - top + 40) / b["rowsize"]) + 1)
    folio.set_folio_custom_fields(d, {
        KIND_FIELD: kind,
        MAP_FIELD: ";".join(f"{k}@{x:g},{y:g},{bw:g},{bh:g}" for k, (x, y, bw, bh) in rects.items()),
        POS_FIELD: (";".join(f"{k}@{x:g},{y:g}" for k, (x, y) in saved.items() if k in rects) or None),
    })
    return {"diagram_id": d.id, "created": created, "blocks": len(blocks), "links": len(links), "analysis": data}


def synoptic_positions(diagram) -> dict:
    """{block key: (x, y)} of the boxes the user placed."""
    out = {}
    for item in (folio.folio_custom_fields(diagram).get(POS_FIELD) or "").split(";"):
        if "@" in item:
            key, xy = item.rsplit("@", 1)
            try:
                x, y = (float(v) for v in xy.split(","))
            except ValueError:
                continue
            out[key] = (x, y)
    return out


def move_block(project: Project, diagram_id: str, key: str, x: float, y: float) -> dict:
    """Place one box of a synoptic folio at (x, y) -- snapped to 10, kept
    inside the frame -- and redraw the synoptic (links follow)."""
    d = project._diagram_of(diagram_id)
    kind = synoptic_kind(d)
    if not kind:
        raise QetParseError("not a synoptic folio")
    if key not in {b["key"] for b in synoptic_map(d)}:
        raise QetParseError(f"no block {key!r} on this synoptic")
    left, top, w, h = folio.inside_border_rect(d)
    x = max(left + 5, round(float(x) / 10) * 10)
    y = max(top + 30, round(float(y) / 10) * 10)
    pos = synoptic_positions(d)
    # the boxes not moved yet keep their current place too: the layout is now the user's
    for b in synoptic_map(d):
        pos.setdefault(b["key"], (b["x"], b["y"]))
    before = pos.get(key)
    pos[key] = (x, y)
    folio.set_folio_custom_fields(d, {POS_FIELD: ";".join(f"{k}@{px:g},{py:g}" for k, (px, py) in pos.items())})
    res = generate_synoptic(project, kind, diagram_id)
    return {"before": before, "after": (x, y), **res}


def synoptic_map(diagram) -> list:
    """The clickable blocks of a synoptic folio: [{key, x, y, w, h}]."""
    raw = folio.folio_custom_fields(diagram).get(MAP_FIELD) or ""
    out = []
    for item in raw.split(";"):
        if "@" not in item:
            continue
        key, rect = item.rsplit("@", 1)
        try:
            x, y, w, h = (float(v) for v in rect.split(","))
        except ValueError:
            continue
        out.append({"key": key, "x": x, "y": y, "w": w, "h": h})
    return out


def block_targets(project: Project, kind: str, key: str) -> dict:
    """Where a block's elements are now: {folios: [{id, label, title,
    count}], devices: [ids]} (live, not the drawing)."""
    blk = next((b for b in analyse(project, kind)["blocks"] if b["key"] == key), None)
    if blk is None:
        return {"key": key, "folios": [], "devices": []}
    count = {}
    for did in blk["devices"]:
        dev = project._find_device_by_id(did)
        count[dev.diagram_id] = count.get(dev.diagram_id, 0) + 1
    return {"key": key, "label": blk["label"], "devices": blk["devices"],
            "folios": [{"id": i, "label": folio.folio_label(project, project._diagram_of(i)),
                        "title": project._diagram_of(i).title, "count": count.get(i, 0)} for i in blk["folios"]]}


def _wrap(text: str, width: int) -> list:
    words, out, cur = text.split(" "), [], ""
    for wd in words:
        if cur and len(cur) + 1 + len(wd) > width:
            out.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    if cur:
        out.append(cur)
    return out or [""]
