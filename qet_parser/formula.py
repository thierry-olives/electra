"""QET label formulas -- port of autoNum/AssignVariables.

Variables (same replacement order as AssignVariables' constructor, so
"%F" is handled before "%f" and "%LM" before "%l"):

    %F      folio label (the "folio" title block field, resolved)
    %f %id  folio index (1-based)
    %total  folio count
    %M      folio "plant" field          %LM   folio "locmach" field
    %l      row letter of the item       %c    column number of the item
    %prefix element label prefix
    %{key}  any element information / conductor property / project
            variable (label, function, location, conductor_section...)
    %{void} nothing
    %wf %wv %wc %ws   conductor function / tension_protocol /
                      conductor_color / conductor_section
    %sequ_N %seqt_N %seqh_N         Nth unit / ten / hundred sequence
    %sequf_N %seqtf_N %seqhf_N      same, restarted on every folio
    %seqa_N                         Nth alphabetic sequence (A, B, ...)
"""

from __future__ import annotations

import re
from typing import Optional

_SEQ_RE = re.compile(r"%seq(u|t|h|uf|tf|hf|a)_(\d+)")


def assign_position_variables(fmt: str, project, diagram, pos: Optional[dict]) -> str:
    from .folio import folio_index, folio_label

    s = fmt
    s = s.replace("%F", folio_label(project, diagram))
    s = s.replace("%total", str(len(project.diagrams)))
    idx = str(folio_index(project, diagram) + 1)
    s = s.replace("%id", idx)
    s = s.replace("%f", idx)
    s = s.replace("%LM", diagram.attrs.get("locmach", ""))
    s = s.replace("%M", diagram.attrs.get("plant", ""))
    s = s.replace("%l", pos["row"] if pos else "")
    s = s.replace("%c", str(pos["column"]) if pos else "")
    return s


def alpha(n: int) -> str:
    """1 -> A, 26 -> Z, 27 -> AA."""
    out = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(ord("A") + r) + out
    return out or "A"


def format_seq(kind: str, value: int) -> str:
    if kind in ("t", "tf"):
        return f"{value:02d}"
    if kind in ("h", "hf"):
        return f"{value:03d}"
    if kind == "a":
        return alpha(value)
    return str(value)


def evaluate(
    formula: str,
    project,
    diagram,
    x: float = 0.0,
    y: float = 0.0,
    informations: Optional[dict] = None,
    prefix: str = "",
    conductor_props: Optional[dict] = None,
    sequences: Optional[dict] = None,
) -> str:
    """Resolve a formula for one item. `sequences` maps (kind, N) -> the
    integer to substitute for %seq<kind>_N (autonum.py supplies it)."""
    from .folio import grid_position, project_properties

    s = formula or ""
    variables = {}
    variables.update(project_properties(project))
    variables.update(conductor_props or {})
    variables.update(informations or {})
    s = s.replace("%{void}", "")
    s = re.sub(r"%\{([^}]+)\}", lambda m: str(variables.get(m.group(1), "")), s)
    cp = conductor_props or {}
    s = s.replace("%wf", cp.get("function", ""))
    s = s.replace("%wv", cp.get("tension_protocol", ""))
    s = s.replace("%wc", cp.get("conductor_color", ""))
    s = s.replace("%ws", cp.get("conductor_section", ""))
    s = s.replace("%prefix", prefix or "")
    seqs = sequences or {}
    s = _SEQ_RE.sub(lambda m: format_seq(m.group(1), seqs.get((m.group(1), int(m.group(2))), 0)), s)
    pos = grid_position(diagram, x, y)
    return assign_position_variables(s, project, diagram, pos)


def sequence_slots(formula: str) -> list:
    """[(kind, N), ...] in order of first appearance."""
    out = []
    for m in _SEQ_RE.finditer(formula or ""):
        key = (m.group(1), int(m.group(2)))
        if key not in out:
            out.append(key)
    return out
