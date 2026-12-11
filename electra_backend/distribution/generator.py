"""Generate a distribution diagram (schéma de distribution, single-line).

From a structured description -- source, incomer, busbar, feeders --
this draws, on one folio marked as a distribution diagram:

    source (transformer)            T1   630 kVA 20 kV / 400 V
      | 3P+N+PE
    incomer                         Q0   1000 A
      |
    ===o=====o=====o=====o===       busbar (junction dots joined by wires)
       |     |     |     |
      Q1    Q2    Q3    Q4          protection per feeder (breaker, RCD, fuse, switch)
       |    KM2                     optional starter: contactor + thermal relay
       |    F2
      TD1   M2    E1    CVC         load: sub-panel, motor, lighting, heating, generic

Every wire is a single-line conductor with its conductors (3P+N+PE...),
the cable name goes in the wire number, and each device gets its
designation plus a "designation" text (rating / description). Nothing is
sized here: ratings, cables and powers are what the caller gives (the
assistant's values are indicative and must be checked by the engineer).

Symbols: real QElectroTech elements (official collection, commit
b50bdd8d, 2026-09-28), vendored unmodified under ``symbols/<role>.elmt``
(their library path is kept in SYMBOLS and in the embed URI) with the
collection's ELEMENTS.LICENSE.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from qet_parser import distribution, element_texts, folio, singleline
from qet_parser.junctions import JUNCTION_PATH, JUNCTION_TYPE, JUNCTION_XML
from qet_parser.layout import terminal_scene_point
from qet_parser.model import Project, QetParseError
from qet_parser.native import embed_definition

SYMBOLS_DIR = Path(__file__).parent / "symbols"
_SP = "10_electric/11_singlepole/"
SYMBOLS = {
    "transformer": _SP + "330_transformers_power_supplies/10_transformers/transformator_3f_gt_1.elmt",
    "breaker": _SP + "200_fuses_protective_gears/11_circuit_breakers/disjoncteur1.elmt",
    "rcd": _SP + "200_fuses_protective_gears/50_residual_current_circuit_breaker/ddr1.elmt",
    "switch": _SP + "200_fuses_protective_gears/20_disconnecting_switches/sectionneur1.elmt",
    "fuse": _SP + "200_fuses_protective_gears/10_fuses/fusible.elmt",
    "contactor": "10_electric/91_en_60617/en_60617_07/en_60617_07_13/en_60617_07_13_02.elmt",
    "thermal": _SP + "200_fuses_protective_gears/30_thermal_relays/relais_therm1.elmt",
    "motor": _SP + "500_home_installation/30_architectural/moteur.elmt",
    "lighting": _SP + "500_home_installation/30_architectural/lampe.elmt",
    "heating": _SP + "500_home_installation/20_home_appliances/appareil_de_chauffage.elmt",
    "subpanel": _SP + "500_home_installation/30_architectural/coffret_de_repartition2.elmt",
}
PROTECTIONS = ("breaker", "rcd", "fuse", "switch")
LOADS = ("subpanel", "motor", "lighting", "heating", "load")
# orientation index of each side (0 n, 1 e, 2 s, 3 w)
N, E, S, W = 0, 1, 2, 3
GRID = 10


def _snap(v):
    return round(v / GRID) * GRID


def _embed(project, kind):
    if kind in ("report_in", "report_out"):  # folio reports: from the assistant's vendored library
        from electra_backend.assistant import library

        sym = library.get(kind)
        return embed_definition(project, sym.path, library.definition_xml(kind))
    path = SYMBOLS[kind]  # path in the QET collection (the embed URI keeps it)
    f = SYMBOLS_DIR / f"{kind}.elmt"  # vendored flat: symbols/<role>.elmt
    if not f.exists():
        raise QetParseError(f"distribution symbol missing: {path}")
    return embed_definition(project, path, f.read_text(encoding="utf-8"))


def _terminal(dev, side):
    """The instance terminal facing `side` once the device is rotated."""
    for t in dev.terminals:
        if (t.orientation + dev.orientation) % 4 == side:
            return t
    raise QetParseError(f"symbol {dev.qet_type} has no terminal facing {'nesw'[side]}")


class _Builder:
    def __init__(self, project: Project, diagram):
        self.p, self.d = project, diagram
        self.created, self.wires = [], []

    def place(self, kind, x, y_top, label="", infos=None, orientation=0, align_side=N):
        """Create a symbol so that its `align_side` terminal lands on (x, y_top)."""
        if kind == "junction":  # a dot centred on (x, y_top)
            embed_definition(self.p, JUNCTION_PATH, JUNCTION_XML)
            dev = self.p.create_device(self.d.id, JUNCTION_TYPE, x=_snap(x), y=_snap(y_top))
            self.created.append(dev)
            return dev
        uri = _embed(self.p, kind)
        dev = self.p.create_device(self.d.id, uri, x=0, y=0, orientation=orientation, label=label or None,
                                   informations=dict(infos or {}))
        t = _terminal(dev, align_side)
        tx, ty = terminal_scene_point(dev, t)
        dev.x, dev.y = _snap(x - tx), _snap(y_top - ty)
        self.created.append(dev)
        return dev

    def wire(self, a, side_a, b, side_b, conductors=None, num="", section="", size=None):
        c = self.p.connect(_terminal(a, side_a), _terminal(b, side_b))
        c.id = f"{c.terminal1_id}-{c.terminal2_id}"
        if conductors == "bus":
            singleline.set_singleline(c, phases=0, neutral=False, ground=False, pen=False)
        elif conductors:
            singleline.set_singleline(c, conductors)
        if num:
            c.num = num
        if section:
            c.attrs["conductor_section"] = str(section)
        if size:
            c.attrs["condsize"] = str(size)
        self.wires.append(c)
        return c

    def bottom(self, dev):
        return terminal_scene_point(dev, _terminal(dev, S))


MAX_DEPTH = 3


def _check_spec(spec, where="spec") -> None:
    """Shape of a (sub-)board description: objects where objects are expected."""
    if not isinstance(spec, dict):
        raise QetParseError(f"invalid {where}: expected an object")
    for key in ("source", "incomer", "busbar"):
        if spec.get(key) is not None and not isinstance(spec[key], dict):
            raise QetParseError(f"invalid {where}.{key}: expected an object")
    feeders = spec.get("feeders")
    if feeders is not None and not isinstance(feeders, list):
        raise QetParseError(f"invalid {where}.feeders: expected a list")
    for i, f in enumerate(feeders or []):
        if not isinstance(f, dict):
            raise QetParseError(f"invalid {where}.feeders[{i}]: expected an object")
        if f.get("load") is not None and not isinstance(f["load"], dict):
            raise QetParseError(f"invalid {where}.feeders[{i}].load: expected an object")
        if (f.get("load") or {}).get("feeders"):
            _check_spec(f["load"], f"{where}.feeders[{i}].load")


def _given_designations(spec: dict) -> set:
    """Every designation written in the spec (sub-boards included): defaults must avoid them."""
    out = {(spec.get(k) or {}).get("designation") for k in ("source", "incomer")}
    for f in spec.get("feeders") or []:
        out |= {f.get("designation"), f.get("contactor"), f.get("thermal"), (f.get("load") or {}).get("designation")}
        if (f.get("load") or {}).get("feeders"):
            out |= _given_designations(f["load"])
    return {d for d in out if isinstance(d, str) and d}


def _free(refs, preferred: str, prefix: str) -> str:
    """`preferred` (T1, Q0...) when free on the distribution side, else the next free <prefix>n."""
    if preferred not in refs.used:
        refs.used.add(preferred)
        return preferred
    return refs.next(prefix)


def generate_distribution(project: Project, spec: dict, diagram_id: Optional[str] = None, _depth: int = 0,
                          _parent_report=None, _refs=None) -> dict:
    """Build the distribution diagram. Returns {"diagram_id", "devices",
    "conductors", "feeders", "diagram_ids", "children"}.

    Cascade (distribution synoptic: main board -> sub-boards): a feeder
    whose load is a sub-panel with its own "feeders" gets its own
    distribution folio, fed through a pair of linked folio reports
    (going arrow under the sub-panel, coming arrow on top of the
    sub-board's folio), up to MAX_DEPTH levels. The sub-board's spec is
    the load itself: designation, feeders, and optionally incomer,
    busbar, title, conductors. Designations not given inside a sub-board
    are prefixed by its own (TD1-Q0, TD1-Q1...) so they stay unique."""
    _check_spec(spec)
    feeders = spec.get("feeders") or []
    if not isinstance(feeders, list) or not feeders:
        raise QetParseError("give at least one feeder")
    if _refs is None:
        # default designations (T1, Q0, TD1...) never repeat one already used on the distribution
        # side of the project (the schematic side legitimately shows the same Q2 / KM2 / F2)
        from electra_backend.assistant.recipes import RefAllocator

        dist = distribution.distribution_diagram_ids(project)
        _refs = RefAllocator({dev.reference for dg, dev in project._all_devices()
                              if dev.reference and dg.id in dist} | _given_designations(spec))
    if len(feeders) > 24:
        raise QetParseError("STRUCTURAL_CONFLICT: at most 24 feeders on one distribution diagram")
    # the folio: given, or a new one
    if diagram_id:
        d = project._diagram_of(diagram_id)
        if d.devices:
            raise QetParseError("STRUCTURAL_CONFLICT: the folio is not empty; use a new or an empty folio")
    else:
        d, _ = folio.create_diagram(project, spec.get("title") or "Schéma de distribution")
    distribution.set_folio_kind(project, d.id, distribution.DISTRIBUTION)
    pitch = 120
    cols_needed = int(((len(feeders) + 1) * pitch + 200) / 60) + 1
    b = folio.border_of(d)
    if b["cols"] * b["colsize"] < cols_needed * 60:
        d.attrs["cols"] = str(max(b["cols"], cols_needed))
    if b["rows"] * b["rowsize"] < 880:
        d.attrs["rows"] = str(max(b["rows"], int(880 / b["rowsize"]) + 1))
    left, top, w, _h = folio.inside_border_rect(d)

    B = _Builder(project, d)
    xs = [_snap(left + 140 + i * pitch) for i in range(len(feeders))]
    x_in = _snap((xs[0] + xs[-1]) / 2) if len(xs) > 1 else xs[0]
    if x_in in xs:
        x_in += 60 if len(xs) % 2 == 1 else 0
    y = top + 40
    src = spec.get("source") or {}
    inc = spec.get("incomer") or {}
    bus = spec.get("busbar") or {}
    net = spec.get("conductors") or "3P+N+PE"
    upstream = None
    if _parent_report is not None:  # sub-board: fed from the parent folio through a folio report
        upstream = B.place("report_in", x_in, y, orientation=1, align_side=S)
        y += 60
    elif src.get("kind", "transformer") != "none":
        upstream = B.place("transformer", x_in, y, src.get("designation") or _free(_refs, "T1", "T"),
                           {"designation": src.get("rating", ""), "description": src.get("description", "")})
        y = B.bottom(upstream)[1] + 90  # room for the cable name
    q0 = B.place(inc.get("kind", "breaker") if inc.get("kind") in PROTECTIONS else "breaker", x_in, y,
                 inc.get("designation") or _free(_refs, "Q0", "Q"), {"designation": inc.get("rating", ""), "description": inc.get("description", "")})
    if upstream is not None:
        B.wire(upstream, S, q0, N, net, num=src.get("cable", ""), section=src.get("section", ""))
    y_bus = _snap(max(B.bottom(q0)[1] + 50, top + 330))
    # busbar: junction dots joined by wires, the incomer dropped on its own dot
    stops = sorted(set(xs + [x_in]))
    dots = {}
    for x in stops:
        dots[x] = B.place("junction", x, y_bus)
    for xa, xb in zip(stops, stops[1:]):
        B.wire(dots[xa], E, dots[xb], W, "bus", size=3)
    B.wire(q0, S, dots[x_in], N, net)
    if bus.get("name") or bus.get("voltage"):
        dots[stops[-1]].informations["description"] = " ".join(x for x in (bus.get("name"), bus.get("voltage")) if x)

    out_feeders = []
    for x, f in zip(xs, feeders):
        prot = f.get("protection", "breaker")
        if prot not in PROTECTIONS:
            raise QetParseError(f"protection must be one of {PROTECTIONS}")
        load = f.get("load") or {}
        lkind = load.get("kind", "load")
        if lkind not in LOADS:
            raise QetParseError(f"load kind must be one of {LOADS}")
        cond = f.get("conductors") or ("3P+PE" if lkind == "motor" else "P+N+PE" if lkind == "lighting" else net)
        yy = y_bus + 50
        q = B.place(prot, x, yy, f.get("designation", ""), {"designation": f.get("rating", ""),
                                                             "description": f.get("description", "")})
        B.wire(dots[x], S, q, N, cond)
        last = q
        starter = []
        if f.get("starter") or (lkind == "motor" and f.get("starter") is None):
            yy = B.bottom(last)[1] + 40
            km = B.place("contactor", x, yy, f.get("contactor", "") or _swap_prefix(f.get("designation", ""), "KM"))
            B.wire(last, S, km, N, cond)
            yy = B.bottom(km)[1] + 30
            fr = B.place("thermal", x, yy, f.get("thermal", "") or _swap_prefix(f.get("designation", ""), "F"),
                         {"designation": f.get("thermal_setting", "")})
            B.wire(km, S, fr, N, cond)
            last = fr
            starter = [km.reference, fr.reference]
        y_load = _snap(max(B.bottom(last)[1] + 70, y_bus + 330))
        kind = "subpanel" if lkind == "load" else lkind
        if kind == "subpanel" and load.get("feeders") and not load.get("designation"):
            load = dict(load, designation=_refs.next("TD"))  # the sub-board's name, shown on both folios
        ld = B.place(kind, x, y_load, load.get("designation", ""),
                     {"designation": " ".join(v for v in (load.get("description", ""), load.get("power", "")) if v)},
                     orientation=1 if kind == "subpanel" else 0)
        B.wire(last, S, ld, N, cond, num=f.get("cable", ""), section=f.get("section", ""))
        child = None
        if kind == "subpanel" and load.get("feeders"):
            if _depth + 1 >= MAX_DEPTH:
                raise QetParseError(f"STRUCTURAL_CONFLICT: at most {MAX_DEPTH} levels of distribution boards")
            # the sub-board continues on its own folio: going arrow under the sub-panel
            free = [t for t in ld.terminals if (t.orientation + ld.orientation) % 4 == S]
            if not free:
                raise QetParseError("the sub-panel symbol has no terminal to continue from")
            tx, ty = terminal_scene_point(ld, free[0])
            rep_out = B.place("report_out", tx, ty + 40, orientation=1, align_side=N)
            c = project.connect(free[0], _terminal(rep_out, N))
            c.id = f"{c.terminal1_id}-{c.terminal2_id}"
            singleline.set_singleline(c, cond)
            B.wires.append(c)
            child = (load, rep_out, cond)
        out_feeders.append({"protection": q.reference, "starter": starter, "load": ld.reference, "conductors": cond,
                            "_child": child})

    # show ratings / descriptions under the designations
    for dev in B.created:
        if dev.qet_type == JUNCTION_TYPE:
            continue
        for info in ("designation", "description"):
            if dev.informations.get(info):
                element_texts.add_device_text(project, dev.id, info_name=info)
    if _parent_report is not None:
        from qet_parser.links import link_folio_reports

        link_folio_reports(project, _parent_report.id, upstream.id)
    # sub-boards, each on its own folio (after this one)
    ids, children = [d.id], []
    for fd in out_feeders:
        child = fd.pop("_child")
        if child is None:
            continue
        load, rep_out, cond = child
        des = load.get("designation") or _refs.next("TD")
        sub = {"title": load.get("title") or f"Distribution {des}", "conductors": load.get("conductors") or cond,
               "source": {"kind": "none"},
               "incomer": {"kind": "switch", "designation": f"{des}-Q0", **(load.get("incomer") or {})},
               "busbar": {"name": des, **(load.get("busbar") or {})},
               "feeders": [dict(sf, designation=sf.get("designation") or f"{des}-Q{i + 1}",
                                load=dict(sf.get("load") or {}, designation=(sf.get("load") or {}).get("designation")
                                          or f"{des}-{'M' if (sf.get('load') or {}).get('kind') == 'motor' else 'E'}{i + 1}"))
                           for i, sf in enumerate(load["feeders"])]}
        res = generate_distribution(project, sub, None, _depth + 1, rep_out, _refs)
        fd["sub_board"] = {"designation": des, "diagram_id": res["diagram_id"], "feeders": res["feeders"]}
        ids += res["diagram_ids"]
        children.append(res)
    return {"diagram_id": d.id, "devices": B.created, "conductors": B.wires, "feeders": out_feeders,
            "diagram_ids": ids, "children": children}


def _swap_prefix(ref: str, prefix: str) -> str:
    """Q2 -> KM2 / F2: the starter of feeder Q2."""
    import re

    head, sep, last = (ref or "").rpartition("-")  # TD1-Q2 -> TD1-KM2 (sub-board prefix kept)
    m = re.match(r"^[A-Za-z]+(\d+.*)$", last)
    return (head + sep if sep else "") + prefix + m.group(1) if m else ""
