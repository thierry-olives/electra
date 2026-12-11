"""Folio -> DXF (AutoCAD R12, ASCII), headless and dependency-free.

The DXF is the open exchange format of AutoCAD; it is also the input of
the DWG conversion (electra_backend/cad_export.py). QElectroTech itself
exports DXF (createdxf.cpp, AC1006, scale 1, y axis flipped against the
sheet height); this writer follows the same conventions so a drawing
exported by Electra lands where QET's would, and adds what a CAD user
expects:

* one BLOCK per symbol definition and one INSERT per element (rotated
  like the element), so the symbols stay symbols in AutoCAD;
* layers: CADRE (border, grid headers), CARTOUCHE (title block),
  SYMBOLES (inserts), TEXTES_ELEMENTS (label / informations),
  CONDUCTEURS, NUMEROS_FILS, REFERENCES_CROISEES, ANNOTATIONS;
* QET line styles (dashed, dotted, dash-dotted) as line types, QET
  colours as the nearest AutoCAD colour index.

Units: 1 drawing unit = 1 QET scene unit (as QET's DXF export). Y is
flipped (DXF y goes up): y_dxf = sheet height - y_qet.

Ellipses and elliptical arcs (R12 has no ELLIPSE entity) are written as
polylines; circles and circular arcs as CIRCLE / ARC.
"""

from __future__ import annotations

import math
import re
from typing import Optional

from .folio import COLUMNS_HEADER_HEIGHT, MARGIN, ROWS_HEADER_WIDTH, border_of, folio_label, inside_border_rect, row_letter
from .model import Project

TITLEBLOCK_HEIGHT = 50.0
TEXT_RATIO = 0.72          # DXF text height (cap height) for a QET font size
LAYERS = {  # name: AutoCAD colour index
    "CADRE": 7, "CARTOUCHE": 7, "SYMBOLES": 7, "TEXTES_ELEMENTS": 5, "CONDUCTEURS": 7,
    "NUMEROS_FILS": 8, "REFERENCES_CROISEES": 3, "ANNOTATIONS": 7, "BORNES": 1,
}
LTYPES = {  # name: (description, pattern) -- pattern in drawing units
    "CONTINUOUS": ("Solid line", []),
    "DASHED": ("Dashed __ __ __", [4.0, -2.0]),
    "DOTTED": ("Dotted . . . .", [0.0, -2.0]),
    "DASHDOT": ("Dash dot __ . __ .", [4.0, -2.0, 0.0, -2.0]),
}
_QET_LTYPE = {"normal": "CONTINUOUS", "dashed": "DASHED", "dotted": "DOTTED", "dashdotted": "DASHDOT"}
_ACI = {  # colour index: rgb
    1: (255, 0, 0), 2: (255, 255, 0), 3: (0, 255, 0), 4: (0, 255, 255), 5: (0, 0, 255), 6: (255, 0, 255),
    7: (0, 0, 0), 8: (128, 128, 128), 9: (192, 192, 192), 30: (255, 127, 0), 34: (127, 63, 0), 210: (127, 0, 127),
}
_NAMED = {"black": 7, "white": 7, "red": 1, "yellow": 2, "green": 3, "cyan": 4, "blue": 5, "magenta": 6, "gray": 8,
          "grey": 8, "lightgray": 9, "orange": 30, "brown": 34, "purple": 210}


def aci(color) -> Optional[int]:
    """AutoCAD colour index of a QET colour (name or #rrggbb); None = by layer."""
    c = str(color or "").strip().lower()
    if not c or c in ("none", "black", "#000", "#000000"):
        return None
    if c in _NAMED:
        return _NAMED[c]
    m = re.fullmatch(r"#?([0-9a-f]{6})", c)
    if not m:
        return None
    r, g, b = (int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    if max(r, g, b) < 40:
        return None
    return min(_ACI, key=lambda k: sum((a - b) ** 2 for a, b in zip(_ACI[k], (r, g, b))))


def _num(v) -> str:
    s = f"{float(v):.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _text_value(s) -> str:
    # DXF R12 text: one line, ASCII-safe (\U+XXXX for the rest, AutoCAD's own escape)
    s = str(s or "").replace("\r", " ").replace("\n", " ")
    return "".join(ch if 32 <= ord(ch) < 127 else f"\\U+{ord(ch):04X}" for ch in s)


def _style_of(style: str) -> dict:
    d = dict(kv.split(":", 1) for kv in (style or "").split(";") if ":" in kv)
    return {k.strip(): v.strip() for k, v in d.items()}


def _f(el, k, default=0.0) -> float:
    try:
        return float(el.get(k, default))
    except (TypeError, ValueError):
        return default


class DxfWriter:
    """Collects entities in a y-down (QET) frame and writes DXF R12."""

    def __init__(self, sheet_height: float):
        self.h = sheet_height
        self.blocks: dict = {}   # name -> list of entity code lists (local, already y-up)
        self.entities: list = []
        self.extmax = (0.0, 0.0)

    # --- coordinates ---
    def Y(self, y):
        return self.h - y

    # --- entity builders (take y-UP coordinates) ---
    @staticmethod
    def _common(layer, color=None, ltype=None):
        out = [(8, layer)]
        if ltype and ltype != "CONTINUOUS":
            out.append((6, ltype))
        if color is not None:
            out.append((62, color))
        return out

    def line(self, x1, y1, x2, y2, layer, color=None, ltype=None):
        return [(0, "LINE")] + self._common(layer, color, ltype) + [
            (10, _num(x1)), (20, _num(y1)), (30, "0"), (11, _num(x2)), (21, _num(y2)), (31, "0")]

    def polyline(self, pts, layer, closed=False, color=None, ltype=None):
        if len(pts) < 2:
            return []
        out = [(0, "POLYLINE")] + self._common(layer, color, ltype) + [(66, 1), (10, "0"), (20, "0"), (30, "0"), (70, 1 if closed else 0)]
        for x, y in pts:
            out += [(0, "VERTEX"), (8, layer), (10, _num(x)), (20, _num(y)), (30, "0")]
        out += [(0, "SEQEND"), (8, layer)]
        return out

    def circle(self, cx, cy, r, layer, color=None, ltype=None):
        return [(0, "CIRCLE")] + self._common(layer, color, ltype) + [(10, _num(cx)), (20, _num(cy)), (30, "0"), (40, _num(r))]

    def arc(self, cx, cy, r, a0, a1, layer, color=None, ltype=None):
        return [(0, "ARC")] + self._common(layer, color, ltype) + [
            (10, _num(cx)), (20, _num(cy)), (30, "0"), (40, _num(r)), (50, _num(a0 % 360)), (51, _num(a1 % 360))]

    def text(self, x, y, value, height, layer, rotation=0.0, halign=0, valign=0, color=None):
        value = _text_value(value)
        if not value.strip():
            return []
        out = [(0, "TEXT")] + self._common(layer, color) + [
            (10, _num(x)), (20, _num(y)), (30, "0"), (40, _num(max(0.5, height))), (1, value), (7, "STANDARD")]
        if rotation:
            out.append((50, _num(rotation % 360)))
        if halign or valign:
            out += [(72, halign), (11, _num(x)), (21, _num(y)), (31, "0"), (73, valign)]
        return out

    # --- QET geometry, local y-down -> y-up ---
    def qet_primitive(self, p, layer, flip=lambda y: -y, dx=0.0):
        """One QET definition primitive (ElementTree node) -> entities.
        `flip` maps a QET y to the target y (block: -y; scene: H - y)."""
        tag = p.tag
        st = _style_of(p.get("style", ""))
        color = aci(st.get("color", "black"))
        ltype = _QET_LTYPE.get(st.get("line-style", "normal"), "CONTINUOUS")
        if st.get("line-weight") == "none" and tag != "text":
            return []
        F = lambda x, y: (x + dx, flip(y))  # noqa: E731
        if tag == "line":
            (a, b), (c, d) = F(_f(p, "x1"), _f(p, "y1")), F(_f(p, "x2"), _f(p, "y2"))
            return self.line(a, b, c, d, layer, color, ltype)
        if tag == "rect":
            x, y, w, h = _f(p, "x"), _f(p, "y"), _f(p, "width"), _f(p, "height")
            return self.polyline([F(x, y), F(x + w, y), F(x + w, y + h), F(x, y + h)], layer, True, color, ltype)
        if tag in ("ellipse", "circle"):
            if tag == "circle":
                d = _f(p, "diameter")
                x, y, w, h = _f(p, "x"), _f(p, "y"), d, d
            else:
                x, y, w, h = _f(p, "x"), _f(p, "y"), _f(p, "width"), _f(p, "height")
            cx, cy = F(x + w / 2, y + h / 2)
            if abs(w - h) < 1e-6:
                return self.circle(cx, cy, w / 2, layer, color, ltype)
            return self.polyline(_ellipse_pts(cx, cy, w / 2, h / 2, 0, 360), layer, True, color, ltype)
        if tag == "arc":
            x, y, w, h = _f(p, "x"), _f(p, "y"), _f(p, "width"), _f(p, "height")
            start, span = _f(p, "start"), _f(p, "angle")
            cx, cy = F(x + w / 2, y + h / 2)
            a0, a1 = (start, start + span) if span >= 0 else (start + span, start)
            if abs(w - h) < 1e-6:
                return self.arc(cx, cy, w / 2, a0, a1, layer, color, ltype)
            return self.polyline(_ellipse_pts(cx, cy, w / 2, h / 2, a0, a1), layer, False, color, ltype)
        if tag == "polygon":
            pts, i = [], 1
            while p.get(f"x{i}") is not None:
                pts.append(F(_f(p, f"x{i}"), _f(p, f"y{i}")))
                i += 1
            return self.polyline(pts, layer, p.get("closed") != "false", color, ltype)
        if tag == "text":
            size = _f(p, "size", 9) or 9
            m = re.match(r"[^,]*,(\d+(?:\.\d+)?)", p.get("font", ""))
            if m:
                size = float(m.group(1))
            x, y = F(_f(p, "x"), _f(p, "y"))
            return self.text(x, y, p.get("text"), size * TEXT_RATIO, layer, -_f(p, "rotation"), color=aci(p.get("color")))
        return []

    # --- output ---
    def write(self) -> str:
        out = []
        add = lambda code, value: out.append(f"{code:>3}\n{value}\n")  # noqa: E731
        for code, value in [(0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1009"), (9, "$INSBASE"), (10, "0"), (20, "0"), (30, "0"),
                            (9, "$EXTMIN"), (10, "0"), (20, "0"), (30, "0"),
                            (9, "$EXTMAX"), (10, _num(self.extmax[0])), (20, _num(self.extmax[1])), (30, "0"),
                            (9, "$LIMMIN"), (10, "0"), (20, "0"), (9, "$LIMMAX"), (10, _num(self.extmax[0])), (20, _num(self.extmax[1])),
                            (9, "$LTSCALE"), (40, "1"), (0, "ENDSEC")]:
            add(code, value)
        # tables: line types, layers, text style
        add(0, "SECTION"); add(2, "TABLES")  # noqa: E702
        add(0, "TABLE"); add(2, "LTYPE"); add(70, len(LTYPES))  # noqa: E702
        for name, (desc, pattern) in LTYPES.items():
            add(0, "LTYPE"); add(2, name); add(70, 0); add(3, desc); add(72, 65); add(73, len(pattern))  # noqa: E702
            add(40, _num(sum(abs(x) for x in pattern)))
            for x in pattern:
                add(49, _num(x))
        add(0, "ENDTAB")
        add(0, "TABLE"); add(2, "LAYER"); add(70, len(LAYERS) + 1)  # noqa: E702
        for name, color in [("0", 7)] + list(LAYERS.items()):
            add(0, "LAYER"); add(2, name); add(70, 0); add(62, color); add(6, "CONTINUOUS")  # noqa: E702
        add(0, "ENDTAB")
        add(0, "TABLE"); add(2, "STYLE"); add(70, 1)  # noqa: E702
        add(0, "STYLE"); add(2, "STANDARD"); add(70, 0); add(40, "0"); add(41, "1"); add(50, "0"); add(71, 0)  # noqa: E702
        add(42, "2.5"); add(3, "txt"); add(4, "")  # noqa: E702
        add(0, "ENDTAB")
        add(0, "ENDSEC")
        # blocks: one per symbol
        add(0, "SECTION"); add(2, "BLOCKS")  # noqa: E702
        for name, ents in self.blocks.items():
            for code, value in [(0, "BLOCK"), (8, "0"), (2, name), (70, 0), (10, "0"), (20, "0"), (30, "0"), (3, name)]:
                add(code, value)
            for code, value in ents:
                add(code, value)
            add(0, "ENDBLK"); add(8, "0")  # noqa: E702
        add(0, "ENDSEC")
        add(0, "SECTION"); add(2, "ENTITIES")  # noqa: E702
        for code, value in self.entities:
            add(code, value)
        add(0, "ENDSEC")
        add(0, "EOF")
        return "".join(out)


def _ellipse_pts(cx, cy, rx, ry, a0, a1, step=7.5):
    n = max(4, int(math.ceil(abs(a1 - a0) / step)))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _block_name(qet_type: str, used: dict) -> str:
    base = re.sub(r"\.elmt$", "", (qet_type or "symbole").replace("embed://", "").split("/")[-1])
    base = re.sub(r"[^A-Za-z0-9_\-]", "_", base).upper()[:28] or "SYMBOLE"
    name, n = base, 1
    while name in used.values():
        n += 1
        name = f"{base}_{n}"
    used[qet_type] = name
    return name


def render_folio_dxf(project: Project, diagram_id: str) -> str:
    """The folio as a DXF R12 drawing (see the module docstring)."""
    from .element_texts import list_device_texts
    from .layout import get_folio_layout

    d = project._diagram_of(diagram_id)
    L = get_folio_layout(project, diagram_id)
    b = border_of(d)
    left, top, w, h = inside_border_rect(d)
    width = w + (left - MARGIN)
    sheet_w = MARGIN + width + MARGIN
    sheet_h = top + h + TITLEBLOCK_HEIGHT + MARGIN
    X = DxfWriter(sheet_h)
    X.extmax = (sheet_w, sheet_h)
    Y = X.Y
    E = X.entities

    def rect(x, y, rw, rh, layer):
        E.extend(X.polyline([(x, Y(y)), (x + rw, Y(y)), (x + rw, Y(y + rh)), (x, Y(y + rh))], layer, True))

    # border and grid headers
    rect(MARGIN, MARGIN, width, h + (top - MARGIN), "CADRE")
    if b["displaycols"]:
        for i in range(b["cols"]):
            x = left + i * b["colsize"]
            rect(x, MARGIN, b["colsize"], COLUMNS_HEADER_HEIGHT, "CADRE")
            E.extend(X.text(x + b["colsize"] / 2, Y(MARGIN + COLUMNS_HEADER_HEIGHT / 2), str(i + 1), 9 * TEXT_RATIO, "CADRE", halign=1, valign=2))
    if b["displayrows"]:
        for j in range(b["rows"]):
            y = top + j * b["rowsize"]
            rect(MARGIN, y, ROWS_HEADER_WIDTH, b["rowsize"], "CADRE")
            E.extend(X.text(MARGIN + ROWS_HEADER_WIDTH / 2, Y(y + b["rowsize"] / 2), row_letter(j + 1), 9 * TEXT_RATIO, "CADRE", halign=1, valign=2))
    # title block (same generic strip as the SVG export)
    ty = top + h
    a = d.attrs
    x = MARGIN
    for name, val, frac in [("Titre", d.title, 0.34), ("Auteur", a.get("author", ""), 0.14), ("Date", a.get("date", ""), 0.12),
                            ("Installation", a.get("plant", ""), 0.12), ("Localisation", a.get("locmach", ""), 0.1),
                            ("Indice", a.get("indexrev", ""), 0.06), ("Folio", folio_label(project, d), 0.12)]:
        cw = width * frac
        rect(x, ty, cw, TITLEBLOCK_HEIGHT, "CARTOUCHE")
        E.extend(X.text(x + 4, Y(ty + 12), name, 7 * TEXT_RATIO, "CARTOUCHE", color=8))
        E.extend(X.text(x + 4, Y(ty + 32), val, 11 * TEXT_RATIO, "CARTOUCHE"))
        x += cw

    # symbols: one block per definition, one insert per element
    names: dict = {}
    for dev in d.devices:
        definition = project.definition_of(dev)
        if dev.qet_type not in names:
            bname = _block_name(dev.qet_type, names)
            ents = []
            if definition is not None and definition.xml is not None:
                desc = definition.xml.find("description")
                for prim in (desc if desc is not None else []):
                    ents += X.qet_primitive(prim, "0")
            else:  # no definition: the placeholder box of the SVG export
                ents += X.polyline([(-15, 15), (15, 15), (15, -15), (-15, -15)], "0", True, 8, "DASHED")
            X.blocks[bname] = ents
        E.extend([(0, "INSERT"), (8, "SYMBOLES"), (2, names[dev.qet_type]), (10, _num(dev.x)), (20, _num(Y(dev.y))), (30, "0")]
                 + ([(50, _num((-90 * (dev.orientation % 4)) % 360))] if dev.orientation % 4 else []))
        # displayed texts (label, informations) where the canvas shows them
        for tx in list_device_texts(project, dev):
            if tx["value"]:
                E.extend(X.text(tx["scene_x"] + 3, Y(tx["scene_y"] + 3), tx["value"], tx["size"] * TEXT_RATIO,
                                "TEXTES_ELEMENTS", -tx["rotation"], halign=0, valign=3))

    # conductors: path, look, number, single-line marks
    for c in L["conductors"]:
        pts = c.get("points")
        if not pts:
            continue
        look = c.get("look") or {}
        color = aci(look.get("color"))
        ltype = {"dashed": "DASHED", "dashdotted": "DASHDOT"}.get(look.get("line"), "CONTINUOUS")
        E.extend(X.polyline([(px, Y(py)) for px, py in pts], "CONDUCTEURS", False, color, ltype))
        tx = c.get("text") or {}
        if tx.get("show") and tx.get("value"):
            E.extend(X.text(tx["x"], Y(tx["y"]), tx["value"], (tx.get("size") or 7) * TEXT_RATIO, "NUMEROS_FILS",
                            -(tx.get("rotation") or 0), halign=1, valign=2, color=aci(tx.get("color"))))
        for m in c.get("marks") or []:
            if m.get("t") == "line":
                E.extend(X.line(m["x1"], Y(m["y1"]), m["x2"], Y(m["y2"]), "CONDUCTEURS", color))
            elif "cx" in m:
                E.extend(X.circle(m["cx"], Y(m["cy"]), m["r"], "CONDUCTEURS", color))

    # cross-references
    for item in L.get("xrefs") or []:
        for p in item["prims"]:
            if p["t"] == "line":
                E.extend(X.line(p["x1"], Y(p["y1"]), p["x2"], Y(p["y2"]), "REFERENCES_CROISEES"))
            elif p["t"] == "polyline":
                E.extend(X.polyline([(px, Y(py)) for px, py in p["pts"]], "REFERENCES_CROISEES"))
            elif p["t"] == "arc":
                rx, ry = p["w"] / 2, p["h"] / 2
                cx, cy = p["x"] + rx, Y(p["y"] + ry)
                a0, a1 = (p["start"], p["start"] + p["angle"]) if p["angle"] >= 0 else (p["start"] + p["angle"], p["start"])
                E.extend(X.arc(cx, cy, rx, a0, a1, "REFERENCES_CROISEES") if abs(rx - ry) < 1e-6
                         else X.polyline(_ellipse_pts(cx, cy, rx, ry, a0, a1), "REFERENCES_CROISEES"))
            elif p["t"] == "text":
                hal = {"start": 0, "middle": 1, "end": 2}.get(p.get("anchor", "start"), 0)
                E.extend(X.text(p["x"], Y(p["y"]), p["text"], p.get("size", 5) * TEXT_RATIO, "REFERENCES_CROISEES", halign=hal))

    # free texts and shapes of the folio
    for t in L.get("texts") or []:
        for k, line in enumerate(str(t["text"]).splitlines() or [""]):
            E.extend(X.text(t["x"], Y(t["y"] + 10 + 11 * k), line, t["size"] * TEXT_RATIO, "ANNOTATIONS", -(t.get("rotation") or 0)))
    for s in L.get("shapes") or []:
        x1, y1, x2, y2 = s["x1"], s["y1"], s["x2"], s["y2"]
        col = aci(s.get("color"))
        if s["type"] == "Line":
            E.extend(X.line(x1, Y(y1), x2, Y(y2), "ANNOTATIONS", col))
        elif s["type"] == "Rectangle":
            E.extend(X.polyline([(x1, Y(y1)), (x2, Y(y1)), (x2, Y(y2)), (x1, Y(y2))], "ANNOTATIONS", True, col))
        elif s["type"] == "Ellipse":
            E.extend(X.polyline(_ellipse_pts((x1 + x2) / 2, Y((y1 + y2) / 2), abs(x2 - x1) / 2, abs(y2 - y1) / 2, 0, 360), "ANNOTATIONS", True, col))
    return X.write()
