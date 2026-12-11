"""Lot 0 (E1): canonical JSON (RFC 8785), Merkle, fingerprints of the model. No database."""

import math
import os
from pathlib import Path

import pytest

from electra_backend import integrity as I

EA = ('<element uuid="{A}" type="embed://k.elmt" x="100" y="50" z="0" orientation="0">'
      '<terminals><terminal id="1" x="0" y="0" orientation="0"/></terminals>'
      '<elementInformations><elementInformation name="label">K1</elementInformation></elementInformations>'
      '</element>')
EA_REORDERED = EA.replace('<element uuid="{A}" type="embed://k.elmt" x="100" y="50" z="0" orientation="0">',
                          '<element x="100" orientation="0" z="0" y="50" type="embed://k.elmt" uuid="{A}">')
EB = '<element uuid="{B}" type="embed://q.elmt" x="200" y="50" orientation="0"/>'
COND = ('<conductor element1="{A}" terminal1="1" element2="{B}" terminal2="1" num="12">'
        '<segment orientation="horizontal" length="100"/></conductor>')
COND2 = '<conductor terminal1="7" terminal2="8" num="13"/>'


def qet(elements=(EA, EB), conds=(COND,), sep=""):
    return (f'<project title="Demo">{sep}<diagram order="1" title="F1">{sep}<elements>{sep}'
            + sep.join(elements) + f'{sep}</elements>{sep}<conductors>' + "".join(conds)
            + '</conductors></diagram></project>')


def roots(xml):
    return I.snapshot_roots(xml)[1]


def test_canonical_json_sorts_keys():
    assert I.canonical_bytes({"b": 1, "a": [1, 2]}) == b'{"a":[1,2],"b":1}'


@pytest.mark.parametrize("f,s", [(1.0, "1"), (0.1, "0.1"), (-0.0, "0"), (1e21, "1e+21"),
                                 (1e20, "100000000000000000000"), (1e-7, "1e-7"),
                                 (0.000001, "0.000001"), (123.456, "123.456"), (-2.5, "-2.5"),
                                 (5e-324, "5e-324"), (1.7976931348623157e308, "1.7976931348623157e+308")])
def test_numbers_follow_ecmascript(f, s):
    assert I.canonical_bytes(f).decode() == s


def test_non_finite_and_unsafe_integers_are_refused():
    with pytest.raises(ValueError):
        I.canonical_bytes(math.nan)
    with pytest.raises(TypeError):
        I.canonical_bytes(2 ** 60)
    with pytest.raises(TypeError):
        I.canonical_bytes({1: "x"})


def test_string_escapes():
    assert I.canonical_bytes('a"\\\n\x01é') == '"a\\"\\\\\\n\\u0001é"'.encode()


def test_keys_sorted_by_utf16_code_units():
    text = I.canonical_bytes({"￿": 1, "\U0001F600": 2}).decode()
    assert text.index("\U0001F600") < text.index("￿")


def test_fingerprints_are_prefixed_and_short_form():
    h = I.hash_obj({"a": 1})
    assert h.startswith("sha256:") and len(h) == 7 + 64
    assert I.short(h) == h[7:19] and I.short(None) == ""


def test_formatting_and_attribute_order_do_not_change_fingerprints():
    base = roots(qet())
    assert roots(qet(sep="\n    ")) == base
    assert roots(qet(elements=(EA_REORDERED, EB))) == base


def test_element_and_conductor_order_do_not_change_fingerprints():
    assert roots(qet(elements=(EB, EA))) == roots(qet())
    assert roots(qet(conds=(COND, COND2))) == roots(qet(conds=(COND2, COND)))


def test_label_change_is_electrical_not_layout():
    a, b = roots(qet()), roots(qet(elements=(EA.replace(">K1<", ">K2<"), EB)))
    assert a["state_root"] != b["state_root"] and a["layout_root"] == b["layout_root"]


def test_wire_number_change_is_electrical():
    assert roots(qet(conds=(COND.replace('num="12"', 'num="13"'),)))["state_root"] != roots(qet())["state_root"]


def test_rewiring_is_electrical():
    assert roots(qet(conds=(COND.replace('terminal2="1"', 'terminal2="2"'),)))["state_root"] != \
        roots(qet())["state_root"]


def test_moving_a_symbol_is_layout_not_electrical():
    a, b = roots(qet()), roots(qet(elements=(EA.replace('x="100"', 'x="120"', 1), EB)))
    assert a["state_root"] == b["state_root"] and a["layout_root"] != b["layout_root"]


def test_segment_change_is_layout_only():
    a, b = roots(qet()), roots(qet(conds=(COND.replace('length="100"', 'length="90"'),)))
    assert a["state_root"] == b["state_root"] and a["layout_root"] != b["layout_root"]


def test_entity_keys():
    d = "/project/diagram[order=1]"
    assert set(I.snapshot_entities(qet())) == {
        "/project", d, f"{d}/element[uuid={{A}}]", f"{d}/element[uuid={{B}}]",
        f"{d}/conductor[ends={{A}}:1|{{B}}:1]"}


def test_unreadable_snapshot_raises():
    with pytest.raises(I.IntegrityError):
        I.snapshot_roots("<project>")


def test_merkle_proofs():
    for n in (1, 2, 3, 7, 16):
        leaves = {f"k{i}": I.hash_obj(i) for i in range(n)}
        root = I.merkle_root(leaves)
        for k, h in leaves.items():
            assert I.verify_merkle_proof(k, h, I.merkle_proof(leaves, k), root)
    leaves = {f"k{i}": I.hash_obj(i) for i in range(7)}
    assert not I.verify_merkle_proof("k3", I.hash_obj(99), I.merkle_proof(leaves, "k3"), I.merkle_root(leaves))
    assert not I.verify_merkle_proof("k3", leaves["k3"], [{"side": "L", "hash": "bad"}], I.merkle_root(leaves))
    assert I.merkle_root({}) == I.EMPTY_ROOT


def _corpus():
    here = Path(__file__).resolve().parent
    env = os.environ.get("ELECTRA_QET_CORPUS")
    dirs = [Path(env)] if env else [here / "fixtures", here.parent / "examples"]
    return sorted(f for d in dirs if d.is_dir() for f in d.glob("**/*.qet"))


@pytest.mark.parametrize("path", _corpus(), ids=lambda p: p.name)
def test_writer_is_stable_on_the_corpus(path):
    """Loading then writing a .qet twice gives the same fingerprints (the snapshot the store keeps)."""
    from qet_parser.exporter import to_string
    from qet_parser.parser import parse_string

    once = to_string(parse_string(path.read_text(encoding="utf-8")))
    twice = to_string(parse_string(once))
    assert roots(once) == roots(twice)
    assert I.snapshot_entities(once) == I.snapshot_entities(twice)
