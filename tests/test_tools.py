"""Every QET-derived tool through the full CommandPipeline (validation
-> scratch-copy mutation -> DRC -> commit policy -> Revision in SQLite),
plus the HTTP export routes and the /tools catalog."""

import json
import os
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.catalog import MUTATION_TOOLS, QUERY_TOOLS, TOOLS
from electra_backend.handlers import MUTATION_HANDLERS, QUERY_HANDLERS
from electra_backend.importer import import_qet_file
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "qet_features.qet")
K1 = "{k1-0000-0000-0000-000000000002}"
C1 = "{c1-0000-0000-0000-000000000005}"
S1 = "{s1-0000-0000-0000-000000000001}"
H1 = "{h1-0000-0000-0000-000000000006}"
R1 = "{r1-0000-0000-0000-000000000003}"
R2 = "{r2-0000-0000-0000-000000000004}"


@pytest.fixture
def rig():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, FIXTURE)
    yield store, pipeline, pid
    store.close()


def run(rig, tool, params=None, **kw):
    store, pipeline, pid = rig
    return pipeline.execute(pid, tool, params or {}, **kw)


def test_every_catalog_tool_has_a_handler():
    assert QUERY_TOOLS == set(QUERY_HANDLERS)
    assert MUTATION_TOOLS == set(MUTATION_HANDLERS)
    assert all(t.description for t in TOOLS.values())


@pytest.mark.parametrize("tool,params", [
    ("get_device", {"device_id": K1}),
    ("get_bom", {"group_by": "part"}),
    ("get_nomenclature", {}),
    ("get_summary", {}),
    ("get_wiring_list", {}),
    ("list_potentials", {}),
    ("get_potential", {"conductor_id": "3-4"}),
    ("get_conductor_list", {}),
    ("list_folios", {}),
    ("get_folio", {"diagram_id": "2"}),
    ("get_grid_position", {"diagram_id": "1", "x": 100, "y": 145}),
    ("get_project_properties", {}),
    ("list_element_types", {"link_type": "master"}),
    ("list_references", {}),
    ("get_function_location_tree", {}),
    ("get_xrefs", {}),
    ("get_folio_reports", {}),
    ("get_terminal_strips", {}),
    ("search", {"query": "K1"}),
    ("list_autonum_rules", {}),
    ("trace_impact", {"device_id": K1}),
    ("find_device", {"link_type": "terminal"}),
])
def test_query_tools(rig, tool, params):
    r = run(rig, tool, params)
    assert r["ok"], r["errors"]
    assert r["data"]


def test_query_values(rig):
    assert run(rig, "get_grid_position", {"diagram_id": "1", "x": 100, "y": 145})["data"]["xref"] == "1-B2"
    dev = run(rig, "get_device", {"device_id": C1})["data"]
    assert dev["effective_label"] == "K1" and dev["master_id"] == K1 and dev["position"] == "2-B3"
    impact = run(rig, "trace_impact", {"device_id": K1})["data"]
    assert set(impact["diagram_ids"]) == {"1", "2"}
    assert {d["id"] for d in impact["linked_devices"]} == {C1}
    assert run(rig, "list_element_types", {"link_type": "slave"})["data"][0]["name"] == "Contact NO"


def test_query_validation_errors(rig):
    assert run(rig, "get_device", {"device_id": "nope"})["errors"][0]["code"] == "NOT_FOUND"
    assert run(rig, "get_bom", {"group_by": "zzz"})["errors"][0]["code"] == "VALIDATION_ERROR"
    assert run(rig, "search", {"query": "x", "scopes": ["bad"]})["errors"][0]["code"] == "VALIDATION_ERROR"
    assert run(rig, "search", {"query": 3})["errors"][0]["code"] == "VALIDATION_ERROR"


def test_mutation_commits_a_revision_and_is_rollbackable(rig):
    store, pipeline, pid = rig
    head0 = store.get_head_revision_id(pid)
    r = run(rig, "set_element_info", {"device_id": K1, "informations": {"function": "Moteur pompe", "location": "+CAB2"}})
    assert r["status"] == "committed"
    assert run(rig, "get_device", {"device_id": K1})["data"]["informations"]["function"] == "Moteur pompe"
    pipeline.rollback_change(pid, head0)
    assert "function" not in run(rig, "get_device", {"device_id": K1})["data"]["informations"]


def test_element_info_validation(rig):
    r = run(rig, "set_element_info", {"device_id": K1, "informations": {"colour_of_mood": "x"}})
    assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"
    r = run(rig, "set_element_info", {"device_id": K1, "informations": {"quantity": "deux"}})
    assert not r["ok"]
    assert run(rig, "set_element_info", {"device_id": K1, "informations": {"colour_of_mood": "x"}, "allow_custom": True})["ok"]


def test_select_component_and_update_device(rig):
    r = run(rig, "select_component", {"device_id": H1, "part": {"manufacturer": "ABB", "manufacturer_reference": "CL2-502G"}, "validate": True})
    assert r["status"] == "committed" and r["data"]["status"] == "validated"
    r = run(rig, "update_device", {"device_id": H1, "x": 260, "orientation": 1, "freeze_label": True})
    assert r["ok"] and run(rig, "get_device", {"device_id": H1})["data"]["freeze_label"] is True
    assert not run(rig, "update_device", {"device_id": H1, "orientation": 7})["ok"]


def test_conductor_properties_propagate(rig):
    r = run(rig, "set_conductor_properties", {"conductor_id": "3-4", "properties": {"conductor_section": "2.5", "function": "24V"}})
    assert r["status"] == "committed" and set(r["data"]["updated_conductors"]) == {"3-4", "0-1"}
    pot = run(rig, "get_potential", {"conductor_id": "0-1"})["data"]
    assert pot["properties"]["conductor_section"] == "2.5"


def test_folio_tools(rig):
    r = run(rig, "create_diagram", {"title": "Puissance", "position": 0, "fields": {"author": "TO"}})
    assert r["status"] == "committed" and r["data"]["id"] == "1" and r["data"]["renumbered"] == {"1": "2", "2": "3"}
    assert [f["title"] for f in run(rig, "list_folios")["data"]] == ["Puissance", "Commande", "Signalisation"]
    assert run(rig, "update_folio", {"diagram_id": "1", "fields": {"indexrev": "B"}, "custom_fields": {"approved": "QA"}})["ok"]
    assert run(rig, "duplicate_diagram", {"diagram_id": "2"})["data"]["device_count"] == 4
    assert run(rig, "move_diagram", {"diagram_id": "3", "position": 0})["ok"]
    d = run(rig, "delete_diagram", {"diagram_id": "1"})
    assert d["status"] == "pending_approval"  # always major
    assert rig[1].commit_change(rig[2], d["command_id"])["ok"]
    assert len(run(rig, "list_folios")["data"]) == 3


def test_project_properties_tool(rig):
    r = run(rig, "set_project_properties", {"properties": {"client": "ETAP SAS"}, "title": "Armoire A1"})
    assert r["ok"] and r["data"]["title"] == "Armoire A1"
    assert run(rig, "get_folio", {"diagram_id": "1"})["data"]["titleblock_variables"]["client"] == "ETAP SAS"


def test_xref_and_report_tools(rig):
    new = run(rig, "create_device", {"diagram_id": "1", "qet_type": "embed://import/demo/bobine.elmt", "x": 300, "y": 300, "label": "K2"})
    k2 = new["data"]["id"]
    assert new["data"]["link_type"] == "master"
    bad = run(rig, "link_master_slave", {"master_id": k2, "slave_ids": [C1]})
    assert bad["errors"][0]["code"] == "STRUCTURAL_CONFLICT"
    ok = run(rig, "link_master_slave", {"master_id": k2, "slave_ids": [C1], "replace": True})
    assert ok["status"] == "committed"
    assert run(rig, "get_device", {"device_id": C1})["data"]["effective_label"] == "K2"
    assert run(rig, "unlink_devices", {"device_id": R1})["ok"]
    assert any(w["rule_id"] == "report.unlinked" for w in run(rig, "link_folio_reports", {"report_a": R1, "report_b": R2})["warnings"]) is False
    assert run(rig, "get_folio_reports")["data"][0]["linked_to"] == R2


def test_delete_device_removes_its_links(rig):
    r = run(rig, "delete_device", {"device_id": K1, "cascade": True})
    assert rig[1].commit_change(rig[2], r["command_id"])["ok"]
    assert K1 not in run(rig, "get_device", {"device_id": C1})["data"]["linked_device_uuids"]


def test_small_autonumber_commits_large_one_needs_approval(rig):
    r = run(rig, "autonumber_devices", {"rule": "Equipment", "link_types": ["simple", "master"]})
    assert r["status"] == "committed" and len(r["data"]["renamed"]) == 3
    # 12 new devices -> >10 renames -> bulk change held for approval
    for i in range(12):
        run(rig, "create_device", {"diagram_id": "2", "qet_type": "embed://import/demo/voyant.elmt", "x": 100 + 40 * i, "y": 500})
    big = run(rig, "autonumber_devices", {"formula": "H%sequ_1", "link_types": ["simple"], "diagram_ids": ["2"]})
    assert big["status"] == "pending_approval"
    assert rig[1].commit_change(rig[2], big["command_id"])["ok"]


def test_autonumber_conductors_tool(rig):
    r = run(rig, "autonumber_conductors", {"rule": "Wire"})
    assert r["status"] == "committed"
    nums = {w["conductor_id"]: w["wire_number"] for w in run(rig, "get_wiring_list")["data"]}
    assert nums["3-4"] == nums["0-1"]


def test_rules_folios_strips_search_replace_clean(rig):
    assert run(rig, "save_autonum_rule", {"context": "conductor", "title": "Fil", "formula": "W%sequ_1",
                                          "parts": [{"type": "unit", "value": 1, "increase": 1}]})["ok"]
    assert "Fil" in [r["title"] for r in run(rig, "list_autonum_rules")["data"]["conductor"]]
    assert run(rig, "autonumber_folios", {"formula": "%sequ_1", "start": 10})["ok"]
    assert [f["folio_label"] for f in run(rig, "list_folios")["data"]] == ["10", "11"]
    assert len(run(rig, "renumber_terminal_strip", {"strip": "X1", "new_name": "XT"})["data"]["renamed"]) == 2
    assert run(rig, "get_terminal_strips", {"strip": "XT"})["data"][0]["terminal_count"] == 2
    rep = run(rig, "search_replace", {"query": "Schneider", "replacement": "SE", "scopes": ["element"]})
    assert rep["status"] == "committed" and rep["data"]["replaced"] == 4
    clean = run(rig, "clean_project")
    assert clean["status"] == "pending_approval"
    assert rig[1].commit_change(rig[2], clean["command_id"])["ok"]
    assert all("inutilise" not in t["type_uri"] for t in run(rig, "list_element_types")["data"])


def test_preexisting_drc_errors_do_not_block_unrelated_edits(rig):
    # create a real duplicate designation, override it in
    r = run(rig, "rename_reference", {"device_id": H1, "new_designation": "S1"})
    assert r["status"] == "pending_approval"
    run(rig, "rename_reference", {"device_id": H1, "new_designation": "S1"}, override_justification="test")
    # an unrelated edit on another device is not held hostage by it
    r = run(rig, "set_element_info", {"device_id": K1, "informations": {"comment": "ok"}})
    assert r["status"] == "committed"
    # ...but the duplicate is still reported, with a runnable fix
    drc = rig[1].run_drc_tool(rig[2])["data"]["findings"]
    dup = next(f for f in drc if f["rule_id"] == "naming.duplicate_designation")
    fix = dup["suggested_fix"]
    assert fix["tool"] == "rename_reference"
    assert run(rig, fix["tool"], fix["params"])["status"] == "committed"


def test_dry_run_on_new_tools(rig):
    store, pipeline, pid = rig
    head = store.get_head_revision_id(pid)
    r = run(rig, "update_folio", {"diagram_id": "1", "fields": {"title": "X"}}, dry_run=True)
    assert r["status"] == "proposed" and store.get_head_revision_id(pid) == head
    assert pipeline.commit_change(pid, r["command_id"])["ok"]


# ---- HTTP -----------------------------------------------------------------------


@pytest.fixture
def server():
    store = Store(":memory:")
    httpd = serve(store, port=0)
    yield httpd
    httpd.shutdown()
    store.close()


def _req(httpd, path, body=None):
    host, port = httpd.server_address[:2]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://{host}:{port}{path}", data=data, method="POST" if body is not None else "GET",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.headers.get("Content-Type"), resp.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type"), exc.read().decode()


def test_http_tools_catalog_and_exports(server):
    code, _, body = _req(server, "/tools")
    tools = {t["name"]: t for t in json.loads(body)["tools"]}
    assert code == 200 and "autonumber_conductors" in tools and tools["delete_diagram"]["major"]
    assert tools["search"]["params"]["query"] == {"type": "string", "required": True}

    with open(FIXTURE, encoding="utf-8") as f:
        _, _, body = _req(server, "/projects", {"qet_xml": f.read()})
    pid = json.loads(body)["project_id"]

    code, ctype, svg = _req(server, f"/projects/{pid}/export?format=svg&diagram_id=2")
    assert code == 200 and ctype.startswith("image/svg+xml") and svg.startswith("<svg")
    for fmt, header in [("bom", "manufacturer;"), ("wiring", "conductor_id;"), ("nomenclature", "label;"),
                        ("summary", "folio;"), ("terminals", "strip;"), ("conductors", "potential;"),
                        ("references", "reference;")]:
        code, ctype, csv = _req(server, f"/projects/{pid}/export?format={fmt}")
        assert code == 200 and ctype.startswith("text/csv") and csv.startswith(header), fmt
    code, _, qet = _req(server, f"/projects/{pid}/export")
    assert code == 200 and "<titleblocktemplates>" in qet
    assert _req(server, f"/projects/{pid}/export?format=pdf")[0] == 400
    assert _req(server, f"/projects/{pid}/export?format=svg&diagram_id=99")[0] == 404

    code, _, body = _req(server, f"/projects/{pid}/tools/autonumber_conductors", {"params": {"rule": "Wire"}})
    assert code == 200 and json.loads(body)["status"] == "committed"
    code, _, body = _req(server, f"/projects/{pid}/tools/commit_change", {"params": {}})
    assert code == 400
    assert _req(server, "/projects", {"qet_xml": "<nope"})[0] == 400


# ---- explorer: clear folio, recycle bin -------------------------------------


def test_clear_diagram_is_major_and_reversible(rig):
    store, pipeline, pid = rig
    head = store.get_head_revision_id(pid)
    r = run(rig, "clear_diagram", {"diagram_id": "2"})
    assert r["status"] == "pending_approval"
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    assert run(rig, "find_device", {"diagram_id": "2"})["data"] == []
    assert C1 not in run(rig, "get_device", {"device_id": K1})["data"]["linked_device_uuids"]
    assert len(run(rig, "list_folios")["data"]) == 2  # the folio itself stays
    pipeline.rollback_change(pid, head)
    assert len(run(rig, "find_device", {"diagram_id": "2"})["data"]) == 4


def test_project_recycle_bin(tmp_path):
    store = Store(str(tmp_path / "e.sqlite"))
    pid = import_qet_file(store, FIXTURE)
    store.rename_project(pid, "Armoire A1")
    assert store.list_projects()[0]["title"] == "Armoire A1"
    with pytest.raises(Exception):
        store.purge_project(pid)  # not in the bin yet
    store.archive_project(pid)
    assert store.list_projects() == []
    assert store.list_projects(include_archived=True)[0]["archived_at"]
    store.restore_project(pid)
    assert store.list_projects()[0]["id"] == pid
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.list_projects(include_archived=True) == []
    store.close()


def test_http_project_routes(server):
    with open(FIXTURE, encoding="utf-8") as f:
        _, _, body = _req(server, "/projects", {"qet_xml": f.read()})
    pid = json.loads(body)["project_id"]
    assert _req(server, f"/projects/{pid}/rename", {"title": "Nouveau"})[0] == 200
    host, port = server.server_address[:2]

    def delete(path):
        req = urllib.request.Request(f"http://{host}:{port}{path}", method="DELETE")
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status
        except urllib.error.HTTPError as exc:
            return exc.code

    assert delete(f"/projects/{pid}?permanent=1") == 400  # must go to the bin first
    assert delete(f"/projects/{pid}") == 200
    assert json.loads(_req(server, "/projects")[2])["projects"] == []
    assert json.loads(_req(server, "/projects?include_archived=1")[2])["projects"][0]["title"] == "Nouveau"
    assert _req(server, f"/projects/{pid}/restore", {})[0] == 200
    assert delete(f"/projects/{pid}") == 200 and delete(f"/projects/{pid}?permanent=1") == 200
    assert delete("/projects/nope") == 404


def test_duplicate_device(rig):
    r = run(rig, "duplicate_device", {"device_id": K1})
    assert r["status"] == "committed", r["errors"]
    new = run(rig, "get_device", {"device_id": r["data"]["id"]})["data"]
    src = run(rig, "get_device", {"device_id": K1})["data"]
    assert new["reference"] == "K2" and new["link_type"] == "master"
    assert new["x"] == src["x"] + 40 and new["y"] == src["y"]
    assert new["informations"]["manufacturer_reference"] == "LC1D09"
    assert [t["name"] for t in new["terminals"]] == ["A1", "A2"]
    assert new["connections"] == [] and new["linked_device_uuids"] == []
    r2 = run(rig, "duplicate_device", {"device_id": K1, "dx": 0, "dy": 80})
    assert run(rig, "get_device", {"device_id": r2["data"]["id"]})["data"]["reference"] == "K3"
    other = run(rig, "duplicate_device", {"device_id": H1, "diagram_id": "1"})
    assert other["data"]["diagram_id"] == "1"


def test_selection_tools(rig):
    store, pipeline, pid = rig
    # duplicate S1 + K1 together: the wire between them is copied, K1's link to C1 is not
    r = run(rig, "duplicate_devices", {"device_ids": [S1, K1], "dx": 200, "dy": 0})
    assert r["status"] == "committed", r["errors"]
    new_s, new_k = r["data"]["mapping"][S1], r["data"]["mapping"][K1]
    assert [d["reference"] for d in r["data"]["created"]] == ["S2", "K2"]
    wires = run(rig, "find_connections", {"device_id": new_k})["data"]
    assert len(wires) == 1 and {wires[0]["device1_id"], wires[0]["device2_id"]} == {new_s, new_k}
    assert wires[0]["num"] == "1" and wires[0]["conductor_section"] == "0.75"
    assert run(rig, "get_device", {"device_id": new_k})["data"]["linked_device_uuids"] == []
    # move both in one revision
    m = run(rig, "move_devices", {"moves": [{"device_id": new_s, "x": 500, "y": 100}, {"device_id": new_k, "x": 500, "y": 180}]})
    assert m["status"] == "committed"
    assert run(rig, "get_device", {"device_id": new_k})["data"]["y"] == 180
    # delete the selection: one pending revision, then committed
    d = run(rig, "delete_devices", {"device_ids": [new_s, new_k]})
    assert d["status"] == "pending_approval" and d["data"]["devices"] == 2 and d["data"]["conductors"] == 1
    assert pipeline.commit_change(pid, d["command_id"])["ok"]
    refs = [x["reference"] for x in run(rig, "find_device", {"diagram_id": "1"})["data"]]
    assert "S2" not in refs and "K2" not in refs
    # delete a master with its slave in one go: no dangling link left
    d2 = run(rig, "delete_devices", {"device_ids": [K1, C1]})
    assert pipeline.commit_change(pid, d2["command_id"])["ok"]
    assert not any(f["rule_id"] == "links.dangling_link" for f in pipeline.run_drc_tool(pid)["data"]["findings"])
    assert not run(rig, "delete_devices", {"device_ids": ["nope"]})["ok"]


# ---- undo / redo ---------------------------------------------------------------


def test_undo_redo_stack(rig):
    store, pipeline, pid = rig
    run(rig, "rename_reference", {"device_id": K1, "new_designation": "KA1"})
    run(rig, "rename_reference", {"device_id": K1, "new_designation": "KA2"})
    ref = lambda: run(rig, "get_device", {"device_id": K1})["data"]["reference"]
    assert ref() == "KA2"
    assert pipeline.undo(pid)["ok"] and ref() == "KA1"
    assert pipeline.undo(pid)["ok"] and ref() == "K1"
    assert not pipeline.undo(pid)["ok"]  # back at the import
    assert pipeline.redo(pid)["ok"] and ref() == "KA1"
    # a new change clears the redo stack
    run(rig, "rename_reference", {"device_id": K1, "new_designation": "KB"})
    assert not pipeline.redo(pid)["ok"]
    assert pipeline.undo(pid)["ok"] and ref() == "KA1"
    # a change committed after approval is undoable too
    d = run(rig, "delete_device", {"device_id": H1, "cascade": True})
    pipeline.commit_change(pid, d["command_id"])
    assert pipeline.undo(pid)["ok"]
    assert run(rig, "get_device", {"device_id": H1})["ok"]


# ---- clipboard, texts, shapes, reset, print --------------------------------------


def test_copy_paste_same_project_and_cut_keeps_labels(rig):
    store, pipeline, pid = rig
    frag = run(rig, "copy_devices", {"device_ids": [S1, K1]})["data"]
    assert frag["format"] == "electra-fragment/1" and len(frag["conductors"]) == 1
    r = run(rig, "paste_devices", {"diagram_id": "2", "fragment": frag, "x": 500, "y": 400})
    assert r["status"] == "committed", r["errors"]
    refs = sorted(d["reference"] for d in r["data"]["created"])
    assert refs == ["K2", "S2"]
    new_k = r["data"]["mapping"][K1]
    assert len(run(rig, "find_connections", {"device_id": new_k})["data"]) == 1
    assert run(rig, "get_device", {"device_id": new_k})["data"]["diagram_id"] == "2"
    # cut = copy + delete; paste then keeps the original labels
    frag2 = run(rig, "copy_devices", {"device_ids": [H1]})["data"]
    d = run(rig, "delete_devices", {"device_ids": [H1]})
    pipeline.commit_change(pid, d["command_id"])
    r2 = run(rig, "paste_devices", {"diagram_id": "1", "fragment": frag2, "dx": 0, "dy": 0})
    assert r2["data"]["created"][0]["reference"] == "H1"


def test_paste_into_another_project_imports_symbols(rig):
    store, pipeline, pid = rig
    frag = run(rig, "copy_devices", {"device_ids": [K1]})["data"]
    other = import_qet_file(store, os.path.join(os.path.dirname(__file__), "fixtures", "simple_motor_circuit.qet"))
    diag = store.load_project(other).diagrams[0].id
    r = pipeline.execute(other, "paste_devices", {"diagram_id": diag, "fragment": frag, "x": 400, "y": 300})
    assert r["status"] == "committed", r["errors"]
    assert "embed://import/demo/bobine.elmt" in r["data"]["imported_types"]
    new = pipeline.execute(other, "get_device", {"device_id": r["data"]["created"][0]["id"]})["data"]
    assert new["link_type"] == "master" and new["reference"] == "K2"  # K1 exists there
    assert pipeline.execute(other, "list_element_types", {"link_type": "master"})["data"]
    assert not run(rig, "paste_devices", {"diagram_id": "1", "fragment": {"x": 1}})["ok"]


def test_texts_shapes_reset_and_layout(rig):
    t = run(rig, "add_text", {"diagram_id": "1", "x": 300, "y": 500, "text": "Alimentation 24 V", "size": 12})
    assert t["status"] == "committed"
    tid = t["data"]["text_id"]  # fixture already has one text on folio 1
    assert run(rig, "update_text", {"text_id": tid, "text": "Alim 24 V DC", "x": 320})["ok"]
    s = run(rig, "add_shape", {"diagram_id": "1", "type": "Rectangle", "x1": 50, "y1": 50, "x2": 300, "y2": 250})
    sid = s["data"]["shape_id"]
    assert run(rig, "update_shape", {"shape_id": sid, "x2": 320, "color": "#ff0000"})["ok"]
    lay = run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]
    assert any(x["text"] == "Alim 24 V DC" and x["x"] == 320 and x["size"] == 12 for x in lay["texts"])
    assert lay["shapes"][0]["type"] == "Rectangle" and lay["shapes"][0]["x2"] == 320 and lay["shapes"][0]["color"] == "#ff0000"
    assert not run(rig, "add_shape", {"diagram_id": "1", "type": "Star", "x1": 0, "y1": 0, "x2": 1, "y2": 1})["ok"]
    assert run(rig, "delete_text", {"text_id": tid})["ok"] and run(rig, "delete_shape", {"shape_id": sid})["ok"]
    assert run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]["shapes"] == []
    r = run(rig, "reset_conductors", {"diagram_id": "1"})
    assert r["ok"] and r["data"]["reset"] == 2


def test_http_print_page(server):
    with open(FIXTURE, encoding="utf-8") as f:
        _, _, body = _req(server, "/projects", {"qet_xml": f.read()})
    pid = json.loads(body)["project_id"]
    code, ctype, page = _req(server, f"/projects/{pid}/print")
    assert code == 200 and ctype.startswith("text/html") and page.count("<svg") == 2 and "window.print" in page
    code, _, body = _req(server, f"/projects/{pid}/tools/undo", {"params": {}})
    assert code == 400  # nothing to undo right after import


def test_device_text_tools_through_the_pipeline_and_the_assistant(rig):
    r = run(rig, "get_device_texts", {"device_id": K1})
    assert r["ok"] and r["data"][0]["id"] == "default:label"
    x0, y0 = r["data"][0]["scene_x"], r["data"][0]["scene_y"]
    r = run(rig, "move_device_text", {"device_id": K1, "text_id": "label", "dx": -20, "dy": 15})
    assert r["ok"] and r["status"] == "committed", r
    assert (r["data"]["scene_x"], r["data"]["scene_y"]) == (x0 - 20, y0 + 15)
    r = run(rig, "add_device_text", {"device_id": K1, "info_name": "manufacturer_reference"})
    assert r["ok"] and r["data"]["info_name"] == "manufacturer_reference"
    lay = run(rig, "get_folio_layout", {"diagram_id": run(rig, "get_device", {"device_id": K1})["data"]["diagram_id"]})
    k1 = next(d for d in lay["data"]["devices"] if d["id"] == K1)
    assert [t["info_name"] for t in k1["texts"]] == ["label", "manufacturer_reference"]
    assert k1["texts"][0]["scene_x"] == x0 - 20
    r = run(rig, "move_device_text", {"device_id": K1, "text_id": "comment", "dx": 1})
    assert not r["ok"]
    r = run(rig, "reset_device_texts", {"device_id": K1})
    assert r["ok"] and r["data"][0]["default"]
    # the AI assistant sees the same tools (numbers typed as numbers)
    from electra_backend.assistant.agent import tool_definitions

    defs = {d["name"]: d for d in tool_definitions()}
    for name in ("get_device_texts", "move_device_text", "add_device_text", "update_device_text",
                 "delete_device_text", "reset_device_texts"):
        assert name in defs
    assert defs["move_device_text"]["input_schema"]["properties"]["dx"]["type"] == "number"


X1 = "{x1-0000-0000-0000-000000000007}"


def test_connect_to_conductor_splits_the_wire_and_tidies_the_junction(rig):
    wires0 = {c["id"]: c for c in run(rig, "find_connections", {})["data"]}
    run(rig, "set_conductor_properties", {"conductor_id": "3-4", "properties": {"num": "102", "conductor_section": "2.5"},
                                          "propagate": False})
    r = run(rig, "connect_to_conductor", {"terminal": {"device_id": X1, "terminal_id": "5"}, "conductor_id": "3-4",
                                           "x": 243, "y": 187})
    assert r["ok"] and r["status"] == "committed", r
    assert r["data"]["point"] == [250.0, 185.0]  # in line with X1 (straight branch)
    halves = r["data"]["conductors"]
    assert [h["num"] for h in halves] == ["102", "102", "102"]
    assert all(h["conductor_section"] == "2.5" for h in halves)
    wires = {c["id"]: c for c in run(rig, "find_connections", {})["data"]}
    assert "3-4" not in wires and len(wires) == len(wires0) + 2
    lay = run(rig, "get_folio_layout", {"diagram_id": run(rig, "get_device", {"device_id": X1})["data"]["diagram_id"]})["data"]
    pts = {c["id"]: c["points"] for c in lay["conductors"]}
    assert pts[halves[0]["id"]] == [[100.0, 165.0], [100.0, 185.0], [248.0, 185.0]]  # drawn path kept
    assert pts[halves[1]["id"]] == [[252.0, 185.0], [400.0, 185.0], [400.0, 125.0]]
    # one potential through the junction: no "duplicate wire number" DRC warning,
    # and a property set on one wire reaches the other two
    drc = rig[1].run_drc_tool(rig[2])["data"]["findings"]
    assert not [f for f in drc if f["rule_id"] == "numbering.duplicate_wire_number" and "'102'" in f["message"]], drc
    run(rig, "set_conductor_properties", {"conductor_id": halves[2]["id"], "properties": {"conductor_color": "BU"}})
    got = {c["id"]: c for c in run(rig, "find_connections", {})["data"]}
    assert all(got[h["id"]]["conductor_color"] == "BU" for h in halves)
    # deleting the branch merges the two halves back into one wire, junction gone
    r = run(rig, "disconnect", {"conductor_id": r["data"]["branch_id"]})
    assert r["ok"] and r["data"]["junctions"][0]["action"] == "merged"
    wires = {c["id"]: c for c in run(rig, "find_connections", {})["data"]}
    assert len(wires) == len(wires0)
    merged = wires[r["data"]["junctions"][0]["conductor_id"]]
    assert merged["num"] == "102"
    lay = run(rig, "get_folio_layout", {"diagram_id": lay["diagram_id"]})["data"]
    assert {c["id"]: c["points"] for c in lay["conductors"]}[merged["id"]] == [[100.0, 165.0], [100.0, 185.0], [400.0, 185.0], [400.0, 125.0]]
    assert not any(d["qet_type"].endswith("bod.elmt") for d in lay["devices"])
    # removing one HALF leaves a pass-through junction: merged too (X1 -> far end)
    r = run(rig, "connect_to_conductor", {"terminal": {"device_id": X1, "terminal_id": "5"}, "conductor_id": merged["id"]})
    h1, h2, br = r["data"]["conductors"]
    r = run(rig, "disconnect", {"conductor_id": h1["id"]})
    assert r["data"]["junctions"][0]["action"] == "merged"
    # a junction left with ONE wire is removed with it (both other ends deleted at once)
    r = run(rig, "connect_to_conductor", {"terminal": {"device_id": X1, "terminal_id": "6"}, "conductor_id": "1-2"})
    assert r["ok"], r
    h1, h2, br = r["data"]["conductors"]
    r = run(rig, "delete_devices", {"device_ids": [S1, X1]})
    assert r["status"] == "pending_approval", r
    store, pipeline, pid = rig
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    lay = run(rig, "get_folio_layout", {"diagram_id": lay["diagram_id"]})["data"]
    assert not any(d["qet_type"].endswith("bod.elmt") for d in lay["devices"])
    assert h2["id"] not in {c["id"] for c in lay["conductors"]}
    # errors
    assert not run(rig, "connect_to_conductor", {"terminal": {"device_id": X1, "terminal_id": "5"}, "conductor_id": "nope"})["ok"]


DIST_SPEC = {
    "title": "Schéma de distribution TGBT",
    "source": {"designation": "T1", "rating": "630 kVA 20 kV/400 V", "cable": "3x240+N120+PE120"},
    "incomer": {"designation": "Q0", "rating": "1000 A"},
    "busbar": {"name": "JdB TGBT", "voltage": "400 V"},
    "feeders": [
        {"designation": "Q1", "rating": "63 A", "cable": "5G16", "load": {"kind": "subpanel", "designation": "TD1"}},
        {"designation": "Q2", "rating": "32 A", "cable": "4G6", "load": {"kind": "motor", "designation": "M2", "power": "15 kW"}},
        {"designation": "Q3", "protection": "rcd", "rating": "40 A 30 mA", "load": {"kind": "lighting", "designation": "E1"}},
    ],
}


def test_distribution_diagram_generation_links_and_drc(rig):
    store, pipeline, pid = rig
    r = run(rig, "generate_distribution", DIST_SPEC)
    assert r["status"] == "pending_approval", r  # major: needs approval
    assert [f["load"] for f in r["data"]["feeders"]] == ["TD1", "M2", "E1"]  # the proposal's preview
    assert r["data"]["feeders"][1]["starter"] == ["KM2", "F2"]  # motor: contactor + thermal relay
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    folios = run(rig, "get_project")["data"]["diagrams"]
    dist = [f for f in folios if f["kind"] == "distribution"]
    assert len(dist) == 1 and dist[0]["title"] == "Schéma de distribution TGBT"
    did = dist[0]["id"]
    lay = run(rig, "get_folio_layout", {"diagram_id": did})["data"]
    labels = {d["label"] for d in lay["devices"]}
    assert {"T1", "Q0", "Q1", "Q2", "Q3", "KM2", "F2", "TD1", "M2", "E1"} <= labels
    wires = lay["conductors"]
    assert all(w["points"] for w in wires) and all(w["type"] == "single" for w in wires)
    by_num = {w["num"]: w for w in wires if w["num"]}
    assert by_num["5G16"]["singleline"]["preset"] == "3P+N+PE" and by_num["4G6"]["singleline"]["preset"] == "3P+PE"
    assert len(by_num["5G16"]["marks"]) == 7  # 5 strokes + N dot + PE bar
    # the fixture's schematic folios have no Q1/Q2...: reported, not blocking
    drc = pipeline.run_drc_tool(pid)["data"]["findings"]
    missing = {f["message"].split(" ")[0] for f in drc if f["rule_id"] == "distribution.missing_in_schematic"}
    assert {"Q1", "Q2", "M2"} <= missing
    assert not [f for f in drc if f["rule_id"] == "naming.duplicate_designation" and "K1" not in f["message"] and "S1" in f["message"]]
    # same designation on a schematic folio: linked, not a duplicate; a differing characteristic is reported
    k1 = run(rig, "get_device", {"device_id": K1})["data"]
    assert run(rig, "rename_reference", {"device_id": K1, "new_designation": "Q2"})["ok"]
    run(rig, "set_element_info", {"device_id": K1, "informations": {"designation": "25 A"}})
    drc = pipeline.run_drc_tool(pid)["data"]["findings"]
    assert not [f for f in drc if f["rule_id"] == "naming.duplicate_designation" and "'Q2'" in f["message"]]
    mism = [f for f in drc if f["rule_id"] == "distribution.mismatch"]
    assert mism and "'32 A'" in mism[0]["message"] and "'25 A'" in mism[0]["message"]
    assert mism[0]["suggested_fix"]["tool"] == "set_element_info"
    cps = run(rig, "get_counterparts", {"device_id": K1})["data"]
    assert [c["reference"] for c in cps] == ["Q2"] and cps[0]["diagram_id"] == did
    links = {l["designation"]: l for l in run(rig, "get_distribution_links")["data"]}
    assert links["Q2"]["status"] == "linked" and links["Q1"]["status"] == "missing_in_schematic"
    # wire numbers on the distribution diagram name cables: no numbering warnings for them
    assert not [f for f in drc if f["rule_id"] == "numbering.duplicate_wire_number" and "5G16" in f["message"]]
    del k1


def test_singleline_tool_and_folio_type(rig):
    r = run(rig, "set_conductor_singleline", {"conductor_id": "3-4", "conductors": "3P+PEN"})
    assert r["ok"] and r["data"][0]["singleline"] == {"phases": 3, "neutral": True, "ground": True, "pen": True,
                                                      "preset": "3P+PEN"}
    lay = run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]
    w = next(c for c in lay["conductors"] if c["id"] == "3-4")
    assert w["type"] == "single" and len(w["marks"]) == 6  # 3 phases + PEN = 4 strokes, dot + bar on the PEN one
    assert not run(rig, "set_conductor_singleline", {"conductor_id": "3-4", "conductors": "7P"})["ok"]
    assert run(rig, "set_conductor_singleline", {"conductor_id": "3-4", "single": False})["data"][0]["singleline"] is None
    r = run(rig, "set_folio_type", {"diagram_id": "2", "type": "distribution", "conductors": "3P+N+PE"})
    assert r["ok"] and r["data"]["kind"] == "distribution"
    assert run(rig, "get_project")["data"]["diagrams"][1]["kind"] == "distribution"
    assert run(rig, "set_folio_type", {"diagram_id": "2", "type": "schematic"})["data"]["kind"] == "schematic"
    assert not run(rig, "set_folio_type", {"diagram_id": "2", "type": "nope"})["ok"]


def test_no_wire_inside_an_element_outline(rig):
    # X1:1 is a terminal: top and bottom face each other through its own box
    X1 = "{x1-0000-0000-0000-000000000007}"
    r = run(rig, "connect", {"terminal_a": {"device_id": X1, "terminal_id": "5"},
                             "terminal_b": {"device_id": X1, "terminal_id": "6"}})
    assert not r["ok"] and "short" in r["errors"][0]["message"], r
    assert not any(c["device1_id"] == X1 and c["device2_id"] == X1 for c in run(rig, "find_connections")["data"])
    # a jumper on purpose is still possible, and reported by the DRC
    r = run(rig, "connect", {"terminal_a": {"device_id": X1, "terminal_id": "5"},
                             "terminal_b": {"device_id": X1, "terminal_id": "6"}, "allow_internal": True})
    assert r["ok"], r
    drc = rig[1].run_drc_tool(rig[2])["data"]["findings"]
    f = [x for x in drc if x["rule_id"] == "connectivity.internal_short"]
    assert f and f[0]["suggested_fix"]["tool"] == "disconnect"


def test_conductor_look_text_and_xrefs(rig):
    # QET conductor properties: look and text, per wire or for the whole potential
    r = run(rig, "set_conductor_properties", {"conductor_id": "3-4", "properties": {
        "color": "#ff0000", "condsize": "2", "style": "line-style: dashed;", "bicolor": "true", "color2": "#00ff00",
        "dash-size": "3", "numsize": "9", "text_color": "#0000ff", "vertirotatetext": "90", "num": "102"}})
    assert r["ok"], r
    lay = run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]
    w = next(c for c in lay["conductors"] if c["id"] == "3-4")
    assert w["look"] == {"color": "#ff0000", "width": 2.0, "line": "dashed", "bicolor": True, "color2": "#00ff00", "dash": 3.0}
    assert w["text"]["show"] and w["text"]["size"] == 9.0 and w["text"]["color"] == "#0000ff"
    r = run(rig, "set_conductor_properties", {"conductor_id": "3-4", "properties": {"userx": "300", "usery": "190"},
                                              "propagate": False})
    w = next(c for c in run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]["conductors"] if c["id"] == "3-4")
    assert w["text"]["moved"] and (w["text"]["x"], w["text"]["y"]) == (300.0, 190.0)
    run(rig, "set_conductor_properties", {"conductor_id": "3-4", "properties": {"displaytext": "0"}})
    w = next(c for c in run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]["conductors"] if c["id"] == "3-4")
    assert not w["text"]["show"]
    assert not run(rig, "set_conductor_properties", {"conductor_id": "3-4", "properties": {"nope": "1"}})["ok"]
    # cross-references: K1 (coil, master) shows its contact C1 at the bottom of the folio, C1 shows "(1-B2)"
    xr = run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]["xrefs"]
    master = next(x for x in xr if x["device_id"] == K1)
    texts = [p for p in master["prims"] if p["t"] == "text"]
    assert texts and texts[0]["target"] == C1
    slave = next(x for x in run(rig, "get_folio_layout", {"diagram_id": "2"})["data"]["xrefs"] if x["device_id"] == C1)
    assert slave["prims"][0]["text"] == "(1-B2)" and slave["prims"][0]["target"] == K1
    # display settings: cross instead of contacts
    assert run(rig, "set_xref_settings", {"type": "coil", "settings": {"displayhas": "cross", "snapto": "label"}})["ok"]
    master = next(x for x in run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]["xrefs"] if x["device_id"] == K1)
    assert master["display"] == "cross" and len([p for p in master["prims"] if p["t"] in ("line", "polyline")]) == 6
    assert not run(rig, "set_xref_settings", {"type": "coil", "settings": {"displayhas": "bubbles"}})["ok"]
    svg = run(rig, "get_folio_layout", {"diagram_id": "1"})["ok"]
    assert svg


def test_catalog_symbol_is_embedded_for_editing(rig):
    # an element placed from the web catalog (no definition in the project,
    # placeholder terminals): the symbol is embedded on request, the element
    # takes the real terminals, and the symbol editor can open it
    import json
    from pathlib import Path

    cat = json.loads((Path(__file__).parents[1] / "electra_backend/static/symbols_catalog.json").read_text(encoding="utf-8"))
    entry = next(e for e in cat if len(e["terminals"]) == 2 and e["primitives"])
    uri = "embed://import/" + entry["id"]
    # legacy element: created before the catalog was embedded on drop
    r = run(rig, "create_device", {"diagram_id": "1", "qet_type": uri, "x": 400, "y": 400, "n_terminals": 2})
    assert r["ok"], r
    dev_id = r["data"]["id"]
    lay = run(rig, "get_folio_layout", {"diagram_id": "1"})["data"]
    d = next(x for x in lay["devices"] if x["id"] == dev_id)
    assert d["primitives"], "a catalog drop is now embedded like a QET drop"
    assert all(t["point"] for t in d["terminals"])
    sym = run(rig, "get_symbol", {"uri": uri})["data"]
    assert [p["tag"] for p in sym["parts"]].count("terminal") == 2
    # the explicit tool is idempotent once embedded
    r = run(rig, "embed_catalog_symbol", {"uri": uri})
    assert r["ok"] and r["data"]["embedded"] is False, r
    assert not run(rig, "embed_catalog_symbol", {"uri": "embed://import/nope/none.elmt"})["ok"]


def test_catalog_symbol_embed_for_old_placeholder_elements():
    from qet_parser import element_editor as EE
    from qet_parser.layout import get_folio_layout
    from qet_parser.parser import parse_file

    import json
    from pathlib import Path

    cat = json.loads((Path(__file__).parents[1] / "electra_backend/static/symbols_catalog.json").read_text(encoding="utf-8"))
    entry = next(e for e in cat if len(e["terminals"]) == 2 and e["primitives"])
    uri = "embed://import/" + entry["id"]
    from qet_parser import folio

    p = parse_file(FIXTURE)
    d, _ = folio.create_diagram(p, "F2")
    dev = p.create_device(d.id, uri, x=200, y=200, n_terminals=2)
    assert get_folio_layout(p, d.id)["devices"][0]["primitives"] is None
    res = EE.embed_from_catalog(p, uri, entry)
    assert res["embedded"] and res["instances"]["devices"] == 1 and res["instances"]["terminals_removed"] == 0
    lay = get_folio_layout(p, d.id)["devices"][0]
    assert lay["primitives"] and all(t["point"] for t in lay["terminals"])
    dt = p.definitions[uri].terminals
    assert [(t.x, t.y, t.uuid) for t in dev.terminals] == [(x.x, x.y, x.uuid) for x in dt]
    assert {t["orientation"] for t in entry["terminals"]} == {"nesw"[t.orientation] for t in dev.terminals}


def test_held_proposal_exposes_its_revision_for_preview(rig):
    """EtapX Catalog previews a generated function before committing it: a
    held (major) or dry-run result carries pending_revision_id, a revision
    that can be loaded/exported but is not the head."""
    store, pipeline, pid = rig
    head = store.get_head_revision_id(pid)
    r = run(rig, "generate_circuit", {"recipe": "psu_24vdc", "params": {"psu_current": 10}}, dry_run=True)
    assert r["ok"] and r["status"] == "pending_approval" and r["pending_revision_id"]
    assert store.get_head_revision_id(pid) == head
    held = store.load_project(pid, r["pending_revision_id"])
    assert len(held.diagrams) == len(store.load_project(pid).diagrams) + 1
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    assert store.get_head_revision_id(pid) != head


def test_function_location_tree_lists_function_and_folio_id(rig):
    tree = run(rig, "get_function_location_tree")["data"]["plants"]
    devs = [d for p in tree for loc in p["locations"] for d in loc["devices"]]
    assert all("function" in d and d["diagram_id"] for d in devs)
