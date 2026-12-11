"""Single-line (unifilaire) conductors -- QElectroTech's "conducteur
unifilaire".

A conductor of type ``single`` stands for a whole circuit. QET stores how
many conductors it carries as attributes of the ``<conductor>`` element
(SingleLineProperties::toXml): ``phase`` (0..3), ``neutral``, ``ground``
(PE) and ``pen`` (neutral + PE combined, PEN), and draws small marks on
the conductor's middle segment: one oblique stroke per conductor, a
filled dot on the neutral's stroke, a bar across the PE's stroke.

``marks()`` reproduces QET's drawing (SingleLineProperties::draw,
24 x 24 box centred on the middle of the middle segment) as plain
primitives, used by the web canvas and the SVG / print rendering.
"""

from __future__ import annotations

from typing import Optional

from .model import Conductor, QetParseError

# name -> (phases, neutral, ground, pen)
PRESETS = {
    "3P+N+PE": (3, True, True, False),
    "3P+PE": (3, False, True, False),
    "3P+N": (3, True, False, False),
    "3P": (3, False, False, False),
    "3P+PEN": (3, True, True, True),
    "P+N+PE": (1, True, True, False),
    "P+N": (1, True, False, False),
    "P+PEN": (1, True, True, True),
    "2P+PE": (2, False, True, False),
    "2P": (2, False, False, False),
}
ATTRS = ("phase", "neutral", "ground", "pen")


def _b(v) -> bool:
    return str(v).lower() in ("1", "true", "yes", "on")


def get_singleline(cond: Conductor) -> Optional[dict]:
    """The single-line properties of a conductor, None for a multi-line one."""
    if cond.conductor_type != "single":
        return None
    a = cond.attrs
    try:
        phases = max(0, min(3, int(a.get("phase", 1) or 0)))
    except ValueError:
        phases = 1
    neutral, ground = _b(a.get("neutral", "false")), _b(a.get("ground", "false"))
    pen = neutral and ground and _b(a.get("pen", "false"))
    preset = next((k for k, v in PRESETS.items() if v == (phases, neutral, ground, pen)), None)
    return {"phases": phases, "neutral": neutral, "ground": ground, "pen": pen, "preset": preset}


def set_singleline(cond: Conductor, preset: Optional[str] = None, phases=None, neutral=None, ground=None,
                   pen=None, single: bool = True) -> dict:
    """Make a conductor single-line (with the given conductors) or back to
    multi-line (single=False). Returns the old values."""
    before = {"type": cond.conductor_type, **{k: cond.attrs.get(k) for k in ATTRS}}
    if not single:
        cond.conductor_type = "multi"
        for k in ATTRS:
            cond.attrs.pop(k, None)
        return before
    if preset is not None:
        key = str(preset).upper().replace(" ", "")
        if key not in PRESETS:
            raise QetParseError(f"unknown conductors preset: {preset} (known: {', '.join(PRESETS)})")
        phases, neutral, ground, pen = PRESETS[key]
    cur = get_singleline(cond) or {"phases": 1, "neutral": False, "ground": False, "pen": False}
    phases = cur["phases"] if phases is None else int(phases)
    if not 0 <= phases <= 3:
        raise QetParseError("STRUCTURAL_CONFLICT: phases must be 0, 1, 2 or 3")
    neutral = cur["neutral"] if neutral is None else bool(neutral)
    ground = cur["ground"] if ground is None else bool(ground)
    pen = cur["pen"] if pen is None else bool(pen)
    if pen and not (neutral and ground):
        raise QetParseError("STRUCTURAL_CONFLICT: a PEN conductor needs neutral and ground")
    cond.conductor_type = "single"
    cond.attrs["phase"] = str(phases)
    cond.attrs["neutral"] = "true" if neutral else "false"
    cond.attrs["ground"] = "true" if ground else "false"
    if pen:
        cond.attrs["pen"] = "true"
    else:
        cond.attrs.pop("pen", None)
    return before


def _middle_segment(points):
    """QET's Conductor::middleSegment: the segment holding the point at
    half the conductor's length."""
    if not points or len(points) < 2:
        return None
    segs = list(zip(points, points[1:]))
    total = sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in segs)
    half, run = total / 2.0, 0.0
    for a, b in segs:
        run += abs(b[0] - a[0]) + abs(b[1] - a[1])
        if run >= half:
            return a, b
    return segs[-1]


def marks(points, props: Optional[dict]) -> list:
    """Primitives for the single-line marks: {"t": "line", x1, y1, x2, y2}
    and {"t": "dot", cx, cy, r} in folio coordinates (empty list for a
    multi-line conductor)."""
    if not props:
        return []
    seg = _middle_segment(points)
    if seg is None:
        return []
    (ax, ay), (bx, by) = seg
    horizontal = abs(ay - by) < 0.01
    mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
    rx, ry, w, h = mx - 12.0, my - 12.0, 24.0, 24.0
    phases, neutral, ground, pen = props["phases"], props["neutral"], props["ground"], props["pen"]
    count = (1 if neutral else 0) + (1 if ground else 0) - (1 if pen else 0) + phases
    if count <= 0:
        return []
    base = w if horizontal else h
    inter = base / (count + 1)
    sw = base / 12.0
    out = []

    def r2(v):
        return round(v, 2)

    def ground_bar(cx, cy, size):
        half = size / 2.0
        if horizontal:
            out.append({"t": "line", "x1": r2(cx - half), "y1": r2(cy), "x2": r2(cx + half), "y2": r2(cy)})
        else:
            out.append({"t": "line", "x1": r2(cx), "y1": r2(cy - half), "x2": r2(cx), "y2": r2(cy + half)})

    for i in range(1, count + 1):
        if horizontal:
            p1 = (rx + i * inter + sw, ry + h * 0.75)
            p2 = (rx + i * inter - sw, ry + h * 0.25)
        else:
            p2 = (rx + w * 0.75, ry + i * inter - sw)
            p1 = (rx + w * 0.25, ry + i * inter + sw)
        out.append({"t": "line", "x1": r2(p1[0]), "y1": r2(p1[1]), "x2": r2(p2[0]), "y2": r2(p2[1])})
        if pen:
            if i == 1:
                # drawPen: neutral dot of diameter 1.5*sw, PE bar just beside it
                out.append({"t": "dot", "cx": r2(p2[0]), "cy": r2(p2[1]), "r": r2(sw * 1.5 / 2.0)})
                off = int(sw * 1.5 / 2.0) + 0.5
                gx, gy = (p2[0], p2[1] - off) if horizontal else (p2[0] + off, p2[1])
                ground_bar(gx, gy, 2.0 * sw)
        else:
            if ground and i == 1:
                ground_bar(p2[0], p2[1], sw * 2.0)
            elif neutral and ((i == 1 and not ground) or (i == 2 and ground)):
                out.append({"t": "dot", "cx": r2(p2[0]), "cy": r2(p2[1]), "r": r2(sw * 1.5 / 2.0)})
    return out
