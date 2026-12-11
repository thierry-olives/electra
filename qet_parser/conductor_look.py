"""How a conductor looks, as QElectroTech draws it (ConductorProperties):
colour, thickness, dashed / dash-dotted line, bicolour (second colour in
dashes), and its number text (shown or not, size, colour, rotation on
horizontal / vertical segments, one text per potential and folio, or
where the user moved it: userx / usery)."""

from __future__ import annotations

from .singleline import _middle_segment


def _f(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _on(v, default=True):
    if v is None or v == "":
        return default
    return str(v).lower() in ("1", "true", "yes")


def appearance(c) -> dict:
    a = c.attrs
    style = (a.get("style") or "").replace(" ", "")
    line = "dashed" if "dashed" in style else "dashdotted" if "dashdotted" in style else "solid"
    return {
        "color": a.get("color") or "#000000",
        "width": _f(a.get("condsize"), 1.0) or 1.0,
        "line": line,
        "bicolor": _on(a.get("bicolor"), False),
        "color2": a.get("color2") or "#000000",
        "dash": _f(a.get("dash-size"), 1.0) or 1.0,
    }


def _length(points):
    return sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in zip(points, points[1:]))


def text_placement(conductors_points: list, potential_of: dict) -> dict:
    """{conductor id: {"show", "value", "x", "y", "rotation", "size", "color",
    "moved"}} for the conductors of one folio. conductors_points is
    [(Conductor, points)]; potential_of maps a conductor id to its
    potential id (for "one text per folio")."""
    out = {}
    shown_for_potential = {}
    # "one text per folio": the longest conductor of the potential carries it
    longest = {}
    for c, pts in conductors_points:
        if pts and _on(c.attrs.get("onetextperfolio"), False):
            pid = potential_of.get(c.id)
            if pid is not None and (pid not in longest or _length(pts) > longest[pid][1]):
                longest[pid] = (c.id, _length(pts))
    for c, pts in conductors_points:
        a = c.attrs
        show = bool(c.num) and _on(a.get("displaytext"), True) and bool(pts)
        if show and _on(a.get("onetextperfolio"), False):
            pid = potential_of.get(c.id)
            if pid is not None and longest.get(pid, (c.id,))[0] != c.id:
                show = False
            shown_for_potential[pid] = True
        size = _f(a.get("numsize"), 7.0) or 7.0
        x = y = rot = None
        moved = a.get("userx") not in (None, "") and a.get("usery") not in (None, "")
        if moved:
            x, y = _f(a.get("userx"), 0.0), _f(a.get("usery"), 0.0)
        seg = _middle_segment(pts) if pts else None
        horizontal = True
        if seg is not None:
            (ax, ay), (bx, by) = seg
            horizontal = abs(ay - by) < 0.01
            if not moved:
                mx, my = (ax + bx) / 2, (ay + by) / 2
                # QET Conductor::posForText: above a horizontal segment,
                # beside a vertical one
                x, y = (mx, my - 2) if horizontal else (mx - 2, my)
        rot = _f(a.get("horizrotatetext" if horizontal else "vertirotatetext"), 0.0 if horizontal else 270.0)
        out[c.id] = {"show": show, "value": c.num, "x": None if x is None else round(x, 2),
                     "y": None if y is None else round(y, 2), "rotation": rot, "size": size,
                     "color": a.get("text_color") or "#000000", "moved": moved, "horizontal": horizontal}
    return out
