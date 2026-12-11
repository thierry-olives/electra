"""EtapX Manufacturing: bill of materials, wiring list, labels and manufacturing orders,
read from the electrical model and grouped by location "+" (see manufacturing.py)."""

import json
import os
import urllib.error
import urllib.request

import pytest

from qet_parser.folio import create_diagram
from qet_parser.native import new_project

from electra_backend import manufacturing as M
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store

HERE = os.path.dirname(__file__)
EXAMPLES = os.path.join(HERE, "..", "examples")


def _project():
    """Folio +CAB1: Q1 (Schneider ref, qty 1) -> K1 (no reference), K2 = same part as Q1;
    M1 has its own location +CAB2. Wires: 101 Q1:1-K1:1 (1.5), 102 K1:2-M1:1 (2.5, leaves +CAB1),
    103 Q1:1-K2:1 (twin ferrule on Q1:1), one unnumbered wire K2:2-M1:2."""
    p = new_project("Fab test")
    d, _ = create_diagram(p, "Puissance", fields={"locmach": "+CAB1", "plant": "=A1"})
    ref = {"manufacturer": "Schneider", "manufacturer_reference": "GV2ME10", "designation": "Disjoncteur moteur"}
    q1 = p.create_device(d.id, "placeholder_q", label="Q1", informations=dict(ref))
    k1 = p.create_device(d.id, "placeholder_k", label="K1", informations={"designation": "Contacteur"})
    k2 = p.create_device(d.id, "placeholder_q", label="Q2", informations=dict(ref, quantity="2"))
    m1 = p.create_device(d.id, "placeholder_m", label="M1", informations={"location": "+CAB2",
                                                                         "manufacturer": "ABB", "manufacturer_reference": "M2BAX"})
    q1.terminals[0].max_connections = 2  # two wires on Q1:1 (twin ferrule)
    for a, b, num, sec in ((q1.terminals[0], k1.terminals[0], "101", "1,5"), (k1.terminals[1], m1.terminals[0], "102", "2.5 mm²"),
                           (q1.terminals[0], k2.terminals[0], "103", "1.5"), (k2.terminals[1], m1.terminals[1], "", "")):
        c = p.connect(a, b)
        c.num = num
        if sec:
            c.attrs["conductor_section"] = sec
    return p


@pytest.fixture
def env():
    store = Store(":memory:")
    pid = store.create_project("Fab test", _project())
    yield store, pid


def test_locations_and_bom_grouped_by_location(env):
    store, pid = env
    locs = M.locations(store, pid)
    assert [(l["code"], l["devices"]) for l in locs] == [("+CAB1", 3), ("+CAB2", 1)]
    b = M.bom(store, pid)
    cab1, cab2 = b["locations"]
    assert cab1["code"] == "+CAB1" and cab2["code"] == "+CAB2"
    gv = next(l for l in cab1["lines"] if l["manufacturer_reference"] == "GV2ME10")
    assert gv["quantity"] == 3 and gv["labels"] == ["Q1", "Q2"] and gv["has_part_reference"]
    assert cab1["missing"] == 1  # K1 has no manufacturer reference
    assert b["totals"] == {"lines": 3, "quantity": 5, "missing": 1, "locations": 2}
    only = M.bom(store, pid, "+CAB2")["locations"]
    assert [l["code"] for l in only] == ["+CAB2"] and only[0]["lines"][0]["manufacturer"] == "ABB"


def test_wiring_list_ferrules_lengths_and_leaving_wires(env):
    store, pid = env
    w = M.wiring(store, pid)
    nums = [x["wire_number"] for x in w["wires"]]
    assert nums == ["101", "102", "103", ""]  # numbered first, natural order
    w101 = w["wires"][0]
    assert (w101["from_label"], w101["to_label"]) == ("Q1", "K1")
    assert w101["ferrule_from"] == "2 x 1.5 mm²" and w101["ferrule_to"] == "1.5 mm²"  # Q1:1 carries 101 and 103
    w102 = w["wires"][1]
    assert w102["leaves_location"] and w102["to_location"] == "+CAB2" and w102["ferrule_to"] == "2.5 mm²"
    t = w["totals"]
    assert t["wires"] == 4 and t["unnumbered"] == 1 and t["leaving"] == 2 and t["no_section"] == 1
    assert {"ferrule": "2 x 1.5 mm²", "count": 2} in t["ferrules"]
    # a default length per location gives the cut length of the wires that stay inside it
    M.set_settings(store, pid, {"lengths": {"+CAB1": "0,8"}})
    w = M.wiring(store, pid, "+CAB1")
    assert [x["length_m"] for x in w["wires"]] == [0.8, None, 0.8, None]
    assert w["totals"]["length_m"] == 1.6
    with pytest.raises(ApiError):
        M.set_settings(store, pid, {"lengths": {"+CAB1": "long"}})


def test_labels_wire_ends_devices_and_location_prefix(env):
    store, pid = env
    lb = M.labels(store, pid)
    wire = {(r["location"], r["text"]): r["count"] for r in lb["labels"] if r["kind"] == "wire"}
    assert wire[("+CAB1", "101")] == 2 and wire[("+CAB1", "102")] == 1 and wire[("+CAB2", "102")] == 1
    assert lb["totals"]["wire"] == 6 and lb["totals"]["device"] == 4
    M.set_settings(store, pid, {"location_prefix": True})
    texts = [r["text"] for r in M.labels(store, pid, "+CAB1", ["device"])["labels"]]
    assert texts == ["+CAB1-K1", "+CAB1-Q1", "+CAB1-Q2"]


def test_terminal_labels_from_a_real_project():
    store = Store(":memory:")
    from qet_parser.parser import parse_file

    pid = store.create_project("industrial", parse_file(os.path.join(EXAMPLES, "industrial.qet")))
    lb = M.labels(store, pid, kinds=["terminal"])
    assert lb["totals"]["terminal"] > 0 and lb["totals"]["wire"] == 0
    assert all(r["kind"] == "terminal" for r in lb["labels"])


def test_orders_lifecycle_and_stale_after_a_change(env):
    store, pid = env
    o = M.create_order(store, pid, {"location": "+CAB1", "title": "Armoire 1", "due": "2026-11-02"}, "thierry")
    assert o["number"] == "OF-0001" and o["status"] == "todo" and o["progress"] == 0 and not o["stale"]
    assert [s["key"] for s in o["steps"]] == list(M.DEFAULT_STEPS)
    o2 = M.create_order(store, pid, {"location": "+CAB2"})
    assert o2["number"] == "OF-0002"
    steps = [dict(s, done=i < 2) for i, s in enumerate(o["steps"])]
    o = M.update_order(store, o["id"], {"steps": steps, "status": "in_progress"}, "thierry")
    assert o["progress"] == 50 and o["status"] == "in_progress"
    assert [h["event"] for h in o["history"]] == ["created", "status"]
    with pytest.raises(ApiError):
        M.update_order(store, o["id"], {"status": "shipped"})
    with pytest.raises(ApiError):
        M.update_order(store, o["id"], {"due": "02/11/2026"})
    # the schematic changes (a committed revision): the order says so until resync
    pl = CommandPipeline(store)
    dev = M._load(store, pid).diagrams[0].devices[1]
    r = pl.execute(pid, "rename_reference", {"device_id": dev.id, "new_designation": "K10"})
    assert r["ok"]
    if r.get("status") != "committed" and r.get("command_id"):
        pl.commit_change(pid, r["command_id"])
    assert M.get_order(store, o["id"])["stale"]
    o = M.update_order(store, o["id"], {"resync": True})
    assert not o["stale"]
    scope = M.order_scope(store, o["id"])
    assert scope["bom"]["lines"] == 2 and scope["wiring"]["wires"] == 4
    assert M.list_orders(store, pid)["totals"] == {"orders": 2, "todo": 1, "in_progress": 1, "checked": 0, "stale": 1}
    M.delete_order(store, o2["id"])
    with pytest.raises(ApiError):
        M.get_order(store, o2["id"])


def test_csv_exports(env):
    store, pid = env
    text, name = M.export_csv(store, pid, "labels", "+CAB2")
    assert name == "Fab_test-fab-labels-CAB2.csv"
    lines = text.strip().splitlines()
    assert lines[0] == "kind;location;text" and lines.count("wire;+CAB2;102") == 1
    text, _ = M.export_csv(store, pid, "bom")
    assert "GV2ME10" in text and text.splitlines()[0].startswith("location;quantity")
    with pytest.raises(ApiError):
        M.export_csv(store, pid, "nope")


def _req(url, data=None, method=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            body = r.read().decode("utf-8")
            return r.status, (json.loads(body) if r.headers.get("Content-Type", "").startswith("application/json") else body)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_http_routes(env):
    store, pid = env
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}/manufacturing"
    try:
        st, ov = _req(f"{base}/projects/{pid}/overview")
        assert st == 200 and ov["bom"]["lines"] == 3 and ov["orders"]["orders"] == 0
        st, b = _req(f"{base}/projects/{pid}/bom?location=%2BCAB2")
        assert [l["code"] for l in b["locations"]] == ["+CAB2"]
        st, lb = _req(f"{base}/projects/{pid}/labels?kinds=wire")
        assert lb["totals"]["device"] == 0 and lb["totals"]["wire"] == 6
        st, o = _req(f"{base}/projects/{pid}/orders", {"location": "+CAB1", "title": "A1"})
        assert st == 200 and o["order"]["number"] == "OF-0001"
        oid = o["order"]["id"]
        st, o = _req(f"{base}/orders/{oid}", {"status": "checked"})
        assert o["order"]["status"] == "checked"
        st, sc = _req(f"{base}/orders/{oid}")
        assert sc["order"]["id"] == oid and "bom" in sc
        st, s = _req(f"{base}/projects/{pid}/settings", {"lengths": {"+CAB1": 1}})
        assert s["settings"]["lengths"] == {"+CAB1": 1.0}
        st, csv = _req(f"{base}/projects/{pid}/export?view=orders")
        assert st == 200 and csv.startswith("number;location") and "OF-0001" in csv
        st, e = _req(f"{base}/orders/{oid}", {"status": "nope"})
        assert st == 400
        st, _ = _req(f"{base}/orders/{oid}", method="DELETE")
        assert st == 200
        st, e = _req(f"{base}/orders/{oid}")
        assert st == 404
        st, e = _req(f"{base}/projects/proj_nope/bom")
        assert st == 404
    finally:
        httpd.shutdown()


def test_assistant_reads_the_manufacturing_views(env, monkeypatch):
    from electra_backend.assistant.agent import Assistant, tool_definitions

    tools = {t["name"]: t for t in tool_definitions()}
    assert "get_manufacturing" in tools and "twin ferrule" in tools["get_manufacturing"]["description"]
    store, pid = env
    M.create_order(store, pid, {"location": "+CAB1", "title": "Armoire 1"})
    a = Assistant(store, CommandPipeline(store))
    if a.backend.name != "offline":  # the offline planner (no LLM) answers deterministically
        from electra_backend.assistant.offline import OfflinePlanner

        a.backend = OfflinePlanner()
    sid = a.open_session(pid, "u")["id"]
    out = a.send(sid, "Combien d'embouts pour +CAB1 ?", module="manufacturing")
    assert "2 x 1.5 mm² × 2" in out["reply"] and out["steps"][0]["tool"] == "get_manufacturing"
    out = a.send(sid, "Quelles lignes de la nomenclature n'ont pas de référence ?", module="manufacturing")
    assert "1 sans référence" in out["reply"] and "K1" in out["reply"]
    out = a.send(sid, "Où en sont les ordres de fabrication ?", module="manufacturing")
    assert "OF-0001" in out["reply"] and "à faire" in out["reply"]
    out = a.send(sid, "How many labels to print?", ui_lang="en", module="manufacturing")
    assert "Labels to print: 10" in out["reply"]
    # nothing was changed: the views are read only
    assert not any(s["tool"] != "get_manufacturing" for t in [out] for s in t["steps"])
    # outside the module, the same words are not taken for manufacturing questions
    out = a.send(sid, "Combien d'embouts pour +CAB1 ?", module="design")
    assert not any(s["tool"] == "get_manufacturing" for s in out["steps"])


def test_concurrent_requests_share_the_store_safely(env):
    """api.py serves each request on its own thread, all on one sqlite connection."""
    import threading

    store, pid = env
    M.create_order(store, pid, {"location": "+CAB1"})
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}/manufacturing/projects/{pid}"
    bad = []

    def hit(path):
        for _ in range(8):
            st, _r = _req(base + path)
            if st != 200:
                bad.append((path, st))

    try:
        ts = [threading.Thread(target=hit, args=(p,)) for p in ("/orders", "/settings", "/overview", "/bom", "/labels", "/wiring") * 2]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    finally:
        httpd.shutdown()
    assert not bad
