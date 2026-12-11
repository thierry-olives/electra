"""EtapX 3DInsight: a model (GLB) enriched with the SEE 3D data (.s3d) of the same project (raw_sync.py)."""
import json
import os
import struct
import tempfile
import urllib.error
import urllib.request

import pytest

from electra_backend.errors import ApiError

from electra_backend import manage as G
from electra_backend import raw_sync as R
from electra_backend.api import serve
from electra_backend.importer import import_qet_file
from electra_backend.store import Store

HERE = os.path.dirname(os.path.abspath(__file__))

# two wires (GLB frame: Y up, mm) and the same paths in the S3D frame (Z up): (x, y, z) -> (x, z, -y)
WIRE_A = [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 50.0, 0.0)]
WIRE_B = [(0.0, 0.0, -300.0), (0.0, 120.0, -300.0)]
RED, BLUE = (255, 0, 0, 255), (0, 0, 255, 255)


def _glb(wire_ids=False, see=False, routes=False, route_group=False):
    """Root > [device Id 10 (a box), device Id 11 (a box), wire A (lines, red), wire B (lines, blue)];
    wire_ids: wire A carries the conductor's identifier on its mesh (extras.Id, as SEE exports), wire B none."""
    blobs, views, accs, meshes = [], [], [], []

    def add(raw, comp, typ, count, extra=None):
        off = sum(len(b) for b in blobs)
        pad = (-len(raw)) % 4
        blobs.append(raw + b"\0" * pad)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw)})
        a = {"bufferView": len(views) - 1, "componentType": comp, "type": typ, "count": count}
        a.update(extra or {})
        accs.append(a)
        return len(accs) - 1

    def vec3(pts):
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        return add(b"".join(struct.pack("<3f", *p) for p in pts), 5126, "VEC3", len(pts), {"min": lo, "max": hi})

    tri = [(0, 0, 0), (10, 0, 0), (0, 10, 0)]
    for _ in range(2):
        meshes.append({"primitives": [{"attributes": {"POSITION": vec3(tri)}, "mode": 4}]})
    for pts, col in ((WIRE_A, RED), (WIRE_B, BLUE)):
        seg = [p for i in range(len(pts) - 1) for p in (pts[i], pts[i + 1])]
        c = add(b"".join(struct.pack("<4B", *col) for _ in seg), 5121, "VEC4", len(seg), {"normalized": True})
        meshes.append({"primitives": [{"attributes": {"POSITION": vec3(seg), "COLOR_0": c}, "mode": 1}]})
    if wire_ids:
        meshes[2]["extras"] = {"Id": "g-a", "SourceId": 101}
    if see:  # SEE's own data on the objects (as a SEE export): devices and wires
        meshes[2]["extras"] = {"type": "SeeDbWire", "Id": "g-a", "SourceName": "=CAB+L1-Q1:1", "TargetName": "=CAB+L1-X1:1", "Color": "RD", "CrossSection": "1.5", "Number": ""}
        meshes[3]["extras"] = {"type": "SeeDbWire", "Id": "g-b", "SourceName": "=CAB+L1-Q1:2", "TargetName": "=CAB+L1-X1:2", "Color": "BU", "CrossSection": "1.5", "Number": ""}
    rmesh = []
    if routes:  # SEE's cable route paths: 3 segments of 2 points (RoutePathData), the first two end to end
        for seg in (((0, 0, 0), (0, 0, 500)), ((0, 0, 500), (300, 0, 500)), ((900, 0, 0), (900, 0, 200))):
            meshes.append({"primitives": [{"attributes": {"POSITION": vec3(list(seg))}, "indices": add(struct.pack("<2H", 0, 1), 5123, "SCALAR", 2), "mode": 1}],
                           "extras": {"type": "RoutePathData", "SegregationCode": "HV" if not rmesh else "", "ExtraLengthType": 1, "Frozen": False}})
            rmesh.append(len(meshes) - 1)
    nodes = [{"name": "Root", "children": [1, 2, 3, 4] + [5 + k for k in range(len(rmesh))]},
             {"name": "guid-a", "extras": {"Id": 10, "FullTag": "=CAB+L1-Q1", **({"type": "SeeDbEquipment", "ComponentType": "$MotorOverloadSwitch"} if see else {})}, "mesh": 0},
             {"name": "guid-b", "extras": {"Id": 11, "FullTag": "=CAB+L1-X1", **({"type": "SeeDbEquipment", "ComponentType": "$Rail"} if see else {})}, "mesh": 1},
             {"mesh": 2}, {"mesh": 3}]
    nodes += [{"mesh": m, "extras": {"S3D": {"statutAssociation": "sans_correspondance_S3D"}}} for m in rmesh]
    if route_group:  # a route path exported as a group (older SEE exports): a $RoutePath node, 2 bare lines apart
        g = len(nodes)
        nodes[0]["children"].append(g)
        nodes.append({"name": "36e76f00-guid", "extras": {"Id": 60, "ComponentType": "$RoutePath", "SegregationCode": "LV"}, "children": [g + 1, g + 2]})
        for seg in (((0, 900, 0), (0, 900, 100)), ((500, 900, 0), (500, 900, 100))):
            meshes.append({"primitives": [{"attributes": {"POSITION": vec3(list(seg))}, "mode": 1}]})
            nodes.append({"mesh": len(meshes) - 1})
    binary = b"".join(blobs)
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes, "meshes": meshes,
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    js = json.dumps(doc).encode()
    js += b" " * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(binary), 0x004E4942) + binary)


def _s3d():
    def segs(pts):
        z = [(x, -z_, y) for x, y, z_ in pts]  # GLB (Y up) -> S3D (Z up)
        return [{"X1": z[i][0], "Y1": z[i][1], "Z1": z[i][2], "X2": z[i + 1][0], "Y2": z[i + 1][1], "Z2": z[i + 1][2]} for i in range(len(z) - 1)]

    def a(**kw):
        return [{"name": k, "value": v} for k, v in kw.items()]
    return json.dumps({
        "Version": 3.0,
        "DeviceTypes": [{"id": 1, "label": "$Rail"}, {"id": 2, "label": "$MotorOverloadSwitch"}],
        "Devices": [{"name": "10", "label": "=CAB+L1-Q1", "Parent": "11", "deviceType": 2, "Extremities": [{"name": "101", "label": "1"}],
                     "attributes": a(**{"$Manufacturer$Component Data#Manufacturer": "SCHNEIDER ELECTRIC", "[$Tag]": "Q1",
                                        "$=$Component Data$Aspects#Function": "=CAB", "$+$Component Data$Aspects#Location": "+L1"})},
                    {"name": "11", "label": "=CAB+L1-X1", "Parent": "0", "deviceType": 1, "attributes": []},
                    {"name": "99", "label": "=CAB+L1-Z9", "Parent": "0", "deviceType": 1, "attributes": []}],  # not in the GLB
        "Harnesses": [{"name": "H1", "label": "Wires", "Branches": [
            {"name": "g-a", "label": "=CAB+L1-Q1:1 / =CAB+L1-X1:1", "Segments": segs(WIRE_A),
             "attributes": a(From="=CAB+L1-Q1:1", To="=CAB+L1-X1:1", Color="RD", Gauge="1.50", Length="150", NameOfPathway="=CAB+L1U100;")},
            {"name": "g-b", "label": "=CAB+L1-Q1:2 / =CAB+L1-X1:2", "Segments": segs(WIRE_B),
             "attributes": a(From="=CAB+L1-Q1:2", To="=CAB+L1-X1:2", Color="BU", Gauge="1.50", Length="120")}]}],
    }).encode("utf-8-sig")


@pytest.fixture
def server():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    pid = import_qet_file(store, os.path.join(HERE, "fixtures", "simple_motor_circuit.qet"))
    G.set_meta(store, pid, {"category": "installation"})
    httpd = serve(store, port=0)
    yield f"http://127.0.0.1:{httpd.server_address[1]}", pid, store
    httpd.shutdown()
    store.close()


def _req(url, data=None, method=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, method=method or ("POST" if body else "GET"),
                               headers={"Content-Type": "application/json"} if body else {})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_parse_and_match_offline():
    s, m = R.parse_s3d(_s3d()), R.read_model(_glb())
    assert [d["label"] for d in s["devices"]] == ["=CAB+L1-Q1", "=CAB+L1-X1", "=CAB+L1-Z9"]
    assert s["devices"][0]["attrs"]["Manufacturer"] == "SCHNEIDER ELECTRIC" and s["devices"][0]["type"] == "MotorOverloadSwitch"
    assert m["devices"] == {"10": 1, "11": 2} and [w["node"] for w in m["wires"]] == [3, 4]
    assert m["wires"][0]["colour"] == [255, 0, 0]
    frame, scale, pairs, stats = R.match_wires(s["branches"], m["wires"])
    assert frame == "z-up -> y-up" and scale == 1.0 and [(b, w) for b, w, _ in pairs] == [(0, 0), (1, 1)] and stats["gap_max"] < 2.0


def test_preview_apply_show_remove(server):
    base, pid, store = server
    model = G.add_document(store, pid, "armoire.glb", "model/gltf-binary", _glb(), "raw_3d")["model_id"]
    src = G.add_document(store, pid, "SEE3DData.s3d", "application/json", _s3d(), "raw_other")["id"]
    st, c = _req(f"{base}/insight/sync?project_id={pid}")
    assert st == 200 and [m["id"] for m in c["models"]] == [model] and [s["id"] for s in c["sources"]] == [src] and c["syncs"] == []
    # preview: nothing written
    st, p = _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": src, "what": ["devices", "wires"]})
    assert st == 200, p
    assert p["stats"]["devices"]["matched"] == 2 and p["stats"]["devices"]["only_source"] == ["=CAB+L1-Z9"]
    assert p["stats"]["wires"]["matched"] == 2 and p["stats"]["wires"]["frame"] == "z-up -> y-up" and not p["stats"]["wires"]["colour_warnings"]
    assert _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"] == {}
    # apply: the objects get their data
    st, a = _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["devices", "wires"]})
    assert st == 200 and a["written"] == 4
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    assert nodes["1"]["name"] == "=CAB+L1-Q1" and ["mounted_on", "=CAB+L1-X1"] in nodes["1"]["fields"] and nodes["1"]["source"] == "SEE3DData.s3d"
    assert nodes["3"]["kind"] == "wire" and nodes["3"]["from"] == "=CAB+L1-Q1:1" and ["colour", "RD"] in nodes["3"]["fields"]
    assert nodes["4"]["to"] == "=CAB+L1-X1:2"
    assert len(_req(f"{base}/insight/sync?project_id={pid}")[1]["syncs"]) == 1
    # devices only: the wires' data go
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["devices"]})
    assert sorted(_req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]) == ["1", "2"]
    # removed by hand; applied again then the source file deleted in EtapX Manage: gone with it
    assert _req(f"{base}/insight/sync/remove", {"model_id": model, "source_id": src})[0] == 200
    assert _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"] == {}
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src})
    G.delete_document(store, src)
    assert _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"] == {} and _req(f"{base}/insight/sync?project_id={pid}")[1]["syncs"] == []


def test_wires_by_identifier_then_by_path(server):
    base, pid, store = server
    model = G.add_document(store, pid, "armoire.glb", "model/gltf-binary", _glb(wire_ids=True), "raw_3d")["model_id"]
    src = G.add_document(store, pid, "SEE3DData.s3d", "", _s3d(), "raw_other")["id"]
    w = _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": src, "what": ["wires"]})[1]["stats"]["wires"]
    assert w["matched"] == 2 and w["by_id"] == 1 and w["by_path"] == 1
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["wires"]})
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    assert nodes["3"]["by"] == "id" and nodes["3"]["from"] == "=CAB+L1-Q1:1" and nodes["4"]["by"] == "path"


def test_rules_proposed_from_the_synchronised_model(server):
    """EtapX Admin: rules proposed from a project's synchronised model; the rules read its sync.* properties."""
    from electra_backend import scene_identify as SI

    base, pid, store = server
    assert _req(f"{base}/admin/tag-rules/propose?project_id={pid}")[0] == 400  # nothing synchronised yet
    model = G.add_document(store, pid, "armoire.glb", "model/gltf-binary", _glb(), "raw_3d")["model_id"]
    src = G.add_document(store, pid, "SEE3DData.s3d", "", _s3d(), "raw_other")["id"]
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src})
    # the synchronised data are properties of the objects for the rules
    props = SI.model_props(store, store.get_insight_model(model))
    assert props[1]["sync.type"] == "MotorOverloadSwitch" and props[1]["sync.tag"] == "=CAB+L1-Q1" and props[1]["sync.mounted_on"] == "=CAB+L1-X1"
    assert props[1]["sync.attr.Manufacturer"] == "SCHNEIDER ELECTRIC" and props[3]["sync.kind"] == "wire"
    st, p = _req(f"{base}/admin/tag-rules/propose?project_id={pid}")
    assert st == 200, p
    by = {(r["domain"], r["kind"]): r for r in p["rules"]}
    assert by[("mechanic", "rail")]["pattern"] == "^(?:Rail)$" and by[("mechanic", "rail")]["prop"] == "sync.type"
    assert by[("electric", "equipment")]["pattern"] == "^(?:MotorOverloadSwitch)$" and by[("electric", "equipment")]["code_prop"] == "sync.tag"
    assert p["hierarchy"]["mounted"] == {"enabled": True, "prop": "sync.mounted_on"} and p["wires"] == 2 and p["sources"] == ["SEE3DData.s3d"]
    assert SI.clean_tag_rules({"rules": p["rules"]})["rules"]  # valid as saved by the editor
    # the wires: a rule on sync.kind, code = their synchronised name; an unnamed GLB wire is named by its data
    w = by[("electric", "wire")]
    assert w["prop"] == "sync.kind" and w["pattern"] == "^wire$" and w["code_prop"] == "sync.name"
    named = SI.sync_named([{"index": 3, "name": ""}, {"index": 4, "name": ""}], {3: props[3]})
    assert named[0]["name"] == props[3]["sync.name"] and named[1]["name"] == ""
    # a category proposed besides the standard kinds (to tick in EtapX Admin): MotorOverloadSwitch -> Protections
    cat = {c["id"]: c for c in p["categories"]}["x_protection"]
    assert cat["domain"] == "electric" and cat["label"] == "Protections" and cat["names"]["en"] == "Protective devices"
    assert cat["rule"]["kind"] == "x_protection" and cat["rule"]["pattern"] == "^(?:MotorOverloadSwitch)$"
    assert cat["base"] == {"MotorOverloadSwitch": ["electric", "equipment"]} and cat["objects"] == 1


def test_cable_rule_wins_over_a_wire_rule_placed_before():
    """A Cable rule saved after the Wire rule still takes the cores of a cable (the Wire rule would take them first)."""
    from electra_backend import scene_identify as SI

    tr_ = SI.clean_tag_rules({"rules": [
        {"domain": "electric", "kind": "equipment", "match": "regex", "prop": "sync.type", "pattern": "^Component$"},
        {"domain": "electric", "kind": "wire", "match": "regex", "prop": "sync.kind", "pattern": "^wire$", "code": "prop", "code_prop": "sync.name"},
        {"domain": "electric", "kind": "cable", "match": "regex", "prop": "sync.cable", "pattern": ".", "code": "prop", "code_prop": "sync.cable"}]})
    core = {"sync.kind": "wire", "sync.name": "-W1 · 1", "sync.cable": "-W1"}
    wire = {"sync.kind": "wire", "sync.name": "=A-Q1:1 / =A-X1:1"}
    r1, r2 = SI._object_rule("", tr_, {}, core), SI._object_rule("", tr_, {}, wire)
    assert r1[2]["kind"] == "cable" and r1[1] == 3 and r2[2]["kind"] == "wire" and r2[1] == 2
    assert [i for i, _ in SI._cable_first(SI._domain_rules(tr_, "electric"))] == [1, 3, 2]


def test_the_s3d_is_the_reference_completion_is_chosen(server):
    """The S3D is the reference: the objects of the model it does not describe are reported, created only when asked
    (marked "from the model", the same form: the rules stay the same); without any S3D, the model is its own source."""
    base, pid, store = server
    model = G.add_document(store, pid, "armoire.glb", "model/gltf-binary", _glb(see=True), "raw_3d")["model_id"]
    d = json.loads(_s3d().decode("utf-8-sig"))
    d["Harnesses"][0]["Branches"] = d["Harnesses"][0]["Branches"][:1]  # an S3D missing wire B
    src = G.add_document(store, pid, "SEE3DData.s3d", "", json.dumps(d).encode(), "raw_other")["id"]
    w = _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": src})[1]["stats"]["wires"]
    assert w["matched"] == 1 and w["only_model"] == 1 and w["from_glb"] == 0  # reported, not created
    st_, a = _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["devices", "wires", "complete"]})
    assert st_ == 200 and a["stats"]["wires"]["from_glb"] == 1 and "complete" in a["what"]
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    assert nodes["4"]["origin"] == "model" and nodes["4"]["name"] == "=CAB+L1-Q1:2 / =CAB+L1-X1:2" and nodes["3"].get("origin") is None
    # the same name and kind as a synchronised wire: the rules read the same properties
    assert nodes["4"]["kind"] == nodes["3"]["kind"] == "wire" and nodes["3"]["name"] == "=CAB+L1-Q1:1 / =CAB+L1-X1:1"
    # no S3D at all: the model's own data, chosen explicitly
    _req(f"{base}/insight/sync/remove", {"model_id": model, "source_id": src})
    st_, a = _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": "model"})
    assert st_ == 200 and a["stats"]["model_source"] and a["stats"]["devices"]["from_glb"] == 2 and a["stats"]["wires"]["from_glb"] == 2
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    assert nodes["1"]["name"] == "=CAB+L1-Q1" and ["type", "MotorOverloadSwitch"] in nodes["1"]["fields"] and nodes["1"]["origin"] == "model"
    assert [x["source_id"] for x in _req(f"{base}/insight/sync?project_id={pid}")[1]["syncs"]] == ["model"]


def test_route_paths_joined_into_paths(server):
    """SEE's cable route paths (RoutePathData, in the model only): reported apart -- no incoherence --, created with the
    completion only, the segments that touch one path ("RP1": its segments one object)."""
    from electra_backend import scene_identify as SI

    base, pid, store = server
    g = R.read_model(_glb(see=True, routes=True))
    assert [r["node"] for r in g["routes"]] == [5, 6, 7] and not any(w["node"] >= 5 for w in g["wires"])
    assert sorted(map(sorted, R.join_routes(g["routes"]))) == [[0, 1], [2]]
    model = G.add_document(store, pid, "chemins.glb", "model/gltf-binary", _glb(see=True, routes=True), "raw_3d")["model_id"]
    src = G.add_document(store, pid, "SEE3DData.s3d", "", _s3d(), "raw_other")["id"]
    s = _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": src})[1]["stats"]
    assert s["routes"] == {"segments": 3, "paths": 2, "from_glb": 0} and s["wires"]["only_model"] == 0
    a = _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["devices", "wires", "complete"]})[1]
    assert a["stats"]["routes"]["from_glb"] == 3
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    assert [nodes[k]["name"] for k in ("5", "6", "7")] == ["RP1 · 1", "RP1 · 2", "RP2"]
    assert nodes["5"]["kind"] == "route" and nodes["5"]["origin"] == "model" and ["type", "RoutePath"] in nodes["5"]["fields"]
    assert ["tag", "RP1"] in nodes["6"]["fields"] and ["SegregationCode", "HV"] in nodes["5"]["fields"]
    # the route paths' category (Electrical), its rule on the type: the code (tag) is the path
    assert R._subcat_of("RoutePath")[1] == "x_route_paths"
    out = SI._grouped_strips([{"index": i, "name": f"RP1 · {i}", "kind": "x_route_paths", "code": "RP1", "status": "new", "key": f"o:{i}",
                               "justification": "", "justification_en": ""} for i in (5, 6)], {})
    assert len(out) == 1 and out[0]["key"] == "route:RP1" and len(out[0]["members"]) == 2


def test_a_route_path_exported_as_a_group(server):
    """A route path exported as a group -- a "$RoutePath" node (known by the S3D as "RoutePath", its tag empty) over bare
    lines --: its lines are its segments, not wires, one path even apart; the group named as the others ("RP…"), not by
    its GUID (user report 2026-12-04: "Simple example Digital Twin")."""
    base, pid, store = server
    data = _glb(see=True, routes=True, route_group=True)
    g = R.read_model(data)
    assert [r["node"] for r in g["routes"]] == [5, 6, 7, 9, 10] and not any(w["node"] >= 9 for w in g["wires"])
    assert g["routes"][3]["data"]["group"] == 8 and g["routes"][3]["data"]["SegregationCode"] == "LV"
    assert sorted(map(sorted, R.join_routes(g["routes"]))) == [[0, 1], [2], [3, 4]]
    model = G.add_document(store, pid, "groupe.glb", "model/gltf-binary", data, "raw_3d")["model_id"]
    j = json.loads(_s3d().decode("utf-8-sig"))  # the S3D knows the group: a device "RoutePath", its tag empty
    j["DeviceTypes"].append({"id": 3, "label": "$RoutePath"})
    j["Devices"].append({"name": "60", "label": "", "Parent": "0", "deviceType": 3, "attributes": []})
    src = G.add_document(store, pid, "SEE3DData.s3d", "", json.dumps(j).encode("utf-8-sig"), "raw_other")["id"]
    a = _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["devices", "wires", "complete"]})[1]
    assert a["stats"]["routes"] == {"segments": 5, "paths": 3, "from_glb": 5}
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    code = next(v for k, v in nodes["9"]["fields"] if k == "tag")
    assert code.startswith("RP") and next(v for k, v in nodes["10"]["fields"] if k == "tag") == code
    assert ["SegregationCode", "LV"] in nodes["9"]["fields"]
    assert nodes["8"]["name"] == code and ["tag", code] in nodes["8"]["fields"] and ["type", "RoutePath"] in nodes["8"]["fields"]
    # without the completion (no segment created), the group is named after its path all the same
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src, "what": ["devices", "wires"]})
    nodes = _req(f"{base}/insight/models/{model}/enrichment")[1]["nodes"]
    assert nodes["8"]["name"] == code and "9" not in nodes


def test_a_model_reset_as_if_no_rule_had_been_applied(server, monkeypatch):
    """A model reset (user request 2026-12-05): its classes validated, the functions / locations created from its scene,
    the codes chosen and -- with sync -- its synchronisations go; refused, as its deletion and its synchronisation,
    while the model is locked by its lifecycle (released)."""
    from electra_backend import lifecycle as LC
    from electra_backend import scene_identify as SI

    base, pid, store = server
    doc = G.add_document(store, pid, "raz.glb", "model/gltf-binary", _glb(see=True), "raw_3d")
    model = doc["model_id"]
    src = G.add_document(store, pid, "SEE3DData.s3d", "", _s3d(), "raw_other")["id"]
    assert _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src})[0] == 200
    cl = _req(f"{base}/insight/models/{model}/classes")[1]  # the explorer reads the model: never classified, no class
    assert cl["unclassified"] is True and cl["classes"] == {} and "unclassified" not in _req(f"{base}/insight/models/{model}/classes?live=1")[1]
    store.set_library_meta(SI._objects_key(pid), json.dumps({"model_id": model, "objects": {"1": {"name": "guid-a", "domain": "electric", "kind": "equipment"}}}))
    store.set_library_meta(SI._aliases_key(pid), json.dumps({"location": {"+A": "+L1"}, "plant": {}}))
    now = 1.0
    with store._lock:
        store.conn.execute("INSERT INTO fl_nodes(id, project_id, kind, code, source, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                           ("fl_raz1", pid, "location", "+RAZ", "scene3d", now, now))
        store.conn.execute("INSERT INTO fl_nodes(id, project_id, kind, code, source, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                           ("fl_raz2", pid, "location", "+KEEP", "", now, now))
        store.conn.commit()
    # released: nothing changes
    monkeypatch.setattr(LC, "is_locked", lambda st, ref: ref == f"model:{model}")
    for url, body, method in ((f"{base}/insight/models/{model}/reset", {"sync": True}, None),
                              (f"{base}/insight/sync/apply", {"model_id": model, "source_id": src}, None),
                              (f"{base}/insight/sync/remove", {"model_id": model, "source_id": src}, None)):
        code, r = _req(url, body, method)
        assert code >= 400 and r["errors"][0]["code"] == "STRUCTURAL_CONFLICT", (url, r)
    with pytest.raises(ApiError) as exc:  # its raw 3D file (EtapX Manage), the model with it: not deleted
        G.delete_document(store, doc["id"])
    assert exc.value.code == "STRUCTURAL_CONFLICT" and store.get_insight_model(model)
    assert SI.validated_objects(store, pid, model) and R.enrichment(store, model)
    monkeypatch.setattr(LC, "is_locked", lambda st, ref: False)
    # the classification only: the synchronised data stay
    code, r = _req(f"{base}/insight/models/{model}/reset", {})
    assert code == 200 and r["objects"] == 1 and r["aliases"] == 1 and r["deleted"] == [{"kind": "location", "code": "+RAZ"}] and r["syncs"] == 0
    assert not SI.validated_objects(store, pid, model) and R.enrichment(store, model)
    assert store.conn.execute("SELECT code FROM fl_nodes WHERE project_id=?", (pid,)).fetchall()[-1][0] == "+KEEP"
    # unclassified until "By rules" validates objects again: no class at all (not even the viewer's defaults)
    code, cl = _req(f"{base}/insight/models/{model}/classes")
    assert code == 200 and cl["reset"] is True and cl["classes"] == {}
    store.set_library_meta(SI._objects_key(pid), json.dumps({"model_id": model, "objects": {"1": {"name": "guid-a"}}}))  # as apply writes it
    code, cl = _req(f"{base}/insight/models/{model}/classes")
    assert code == 200 and not cl.get("reset")
    # with its synchronisations: from scratch
    code, r = _req(f"{base}/insight/models/{model}/reset", {"sync": True})
    assert code == 200 and r["syncs"] == 1 and not R.enrichment(store, model)


def test_a_generic_type_is_told_apart_by_its_terminals():
    """SEE's generic type "$Mechanical": a distribution block with terminals (LGY410028 of KSU POWER PLANT) is an electrical
    device, a support without terminals a mechanical part -- the type alone cannot tell them (property sync.type_conn)."""
    blk = R._glb_device_entry({"deviceLabel": "+ARM065XR16", "ComponentType": "$Mechanical",
                               "Connections": [{"Text": "L1"}, {"Text": "N"}]})
    sup = R._glb_device_entry({"deviceLabel": "U107", "ComponentType": "$Mechanical"})
    assert R.type_conn(blk) == "Mechanical/terminals" and R.type_conn(sup) == "Mechanical/no-terminals"
    assert ["terminals", "L1, N"] in blk["fields"] and R.generic_type("$Mechanical") and not R.generic_type("Rail")
    assert R._rule_of_type("Mechanical") == ("electric", "equipment") and R._subcat_of("Mechanical") is None


def test_all_objects_recognised_from_all_their_data(server):
    """The proposed rules read ALL the data of an object -- descriptions, SEE class, type, terminals -- not its type alone
    (user request 2026-12-01: a "Component" is a breaker, a contactor, a fan...); Electromechanical is a domain of its own;
    a type that says what the object is (a terminal, an indicator) keeps it."""
    import json as J

    from electra_backend import scene_identify as SI

    base, pid, store = server
    model = G.add_document(store, pid, "ksu.glb", "model/gltf-binary", _glb(see=True), "raw_3d")["model_id"]
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": "model"})

    def dev(tag, typ, desc, cls="", term=True):
        f = [["tag", tag], ["type", typ], ["EquipmentDescription", desc], ["EquipmentClass", cls]] + ([["terminals", "1, 2"]] if term else [])
        return {"kind": "device", "name": tag, "fields": [x for x in f if x[1]], "attrs": {}, "terminals": [{"label": "1"}] if term else []}
    objs = {10: dev("+A-P16", "Component", "COMPTEUR HORAIRE, MOUVEMENT A MOTEUR SYNCHRONE 100V-50Hz", "MESURE"),
            11: dev("+A-M18", "Component", "CLIMASYS CV - VENTILATEUR 85m3/h 230V - IP54", "ARMOIRE"),
            12: dev("+A-Q1", "Component", "ACTI9, IC60N DISJONCTEUR 1P 6A COURBE C", "DISJIND"),
            13: dev("+A-Q2", "Component", "DISJONCTEUR iC60N 2P 4A", "DISJIND"),
            14: dev("+A-Q3", "Component", "ACTI9, IOF CONTACT AUXILIAIRE OF", "DISJIND"),
            15: dev("+A-KA1", "Component", "CONTACTEUR AUXILIAIRE 2F/2O", "CONTAUX"),
            16: dev("+A-E2", "Component", "PLATINE CHARGEUR DE BATTERIE SHUNT 50A", "ELECTRO"),
            17: dev("+A-H1", "SignalDevice", "VOYANT MOTEUR EN MARCHE", "UCS"),
            18: dev("+A-X1:1", "Terminal", "BJ A COUTEAU DE SECTIONNEMENT", "BDJ"),
            19: dev("+A-G1", "Component", "GRILLE DE VENTILATION", "ARMOIRE", term=False),
            20: dev("+A-V1", "Component", "PONT DE DIODE 15A", "ELECTRO"),
            21: dev("+A-Q4", "Component", "ACTI9, IC60N DISJONCTEUR 2P 10A COURBE C", "DISJIND")}
    with store._lock:
        store.conn.execute("DELETE FROM model_enrichment WHERE model_id=?", (model,))
        store.conn.executemany("INSERT INTO model_enrichment(model_id, source_id, node, kind, name, data_json) VALUES (?,?,?,?,?,?)",
                               [(model, "model", n, e["kind"], e["name"], J.dumps(e)) for n, e in objs.items()])
        store.conn.commit()
    st_, p = _req(f"{base}/admin/tag-rules/propose?project_id={pid}")
    assert st_ == 200, p
    rules = list(p["rules"])
    kinds = {}
    for c in p["categories"]:  # every category ticked, as EtapX Admin adds them: one block per domain, in the proposed order
        kinds.setdefault(c["domain"], []).append({"id": c["id"], "label": c["label"]})
    for d in kinds:
        at = next((i for i, r in enumerate(rules) if r["domain"] == d), len(rules))
        rules[at:at] = [dict(r, kind=c["id"]) for c in p["categories"] if c["domain"] == d for r in c["rules"]]
    tr_ = SI.clean_tag_rules({"rules": rules, "kinds": kinds})
    props = R.sync_props(store, model)
    names = [o["name"] for o in objs.values()]
    got = {n: (c.get("object") or {}).get("kind") for n, c in zip(objs, SI.classify_all(names, tr_, [props[n] for n in objs]))}
    dom = {n: (c.get("object") or {}).get("domain") for n, c in zip(objs, SI.classify_all(names, tr_, [props[n] for n in objs]))}
    assert dom[10] == dom[11] == "electromech" and got[10] == got[11] == "electromech"  # the hour counter, the fan
    assert got[12] == got[13] == got[14] == "x_protection"  # the breakers; their auxiliary contact by its SEE class
    assert got[15] == "x_relays" and got[16] == "x_power"  # a contactor, a battery charger (all "Component")
    assert got[17] == "x_hmi" and got[18] == "terminal"  # their type says what they are: an indicator, a terminal
    assert got[19] != "electromech" and got[20] == "equipment"  # no terminals: no device; nothing in its data: equipment
    em = [r for r in p["rules"] if r["domain"] == "electromech"]
    assert em and all(any(c["prop"] == "sync.terminals" for c in r["more"]) for r in em)
    prot = next(c for c in p["categories"] if c["id"] == "x_protection")
    assert prot["by"]["EquipmentClass"] == {"DISJIND": 4}  # 3 breakers of 4: the class of the auxiliary contact


def test_see_wires_known_by_the_glb_only():
    """A SEE wire drawn as a tube, its data on the mesh (KSU POWER PLANT: 229 wires, 1 in the S3D): a wire entry of its own;
    a wire whose label is a tag of another aspect ("BL1", harness "Wires") is not a core of a cable."""
    e = R._glb_wire_entry({"Id": "w-1", "SourceName": "+ARM420A03:CAN:H", "TargetName": "+ARM422A03:CAN:H", "Color": "BK",
                           "CrossSection": "1", "Length": "211", "Number": "_1", "PartNumber": "LiYCY 1x1"})
    assert e["kind"] == "wire" and e["name"] == "+ARM420A03:CAN:H / +ARM422A03:CAN:H" and e["by"] == "glb"
    assert ["colour", "BK"] in e["fields"] and ["gauge", "1"] in e["fields"] and e["from"] == "+ARM420A03:CAN:H"
    b = {"label": "BL1", "harness": "H1", "harness_label": "Wires", "harness_type": "See3DPanel", "attrs": {"From": "+A:1", "To": "+B:2"}}
    w = R._wire_entry(b)
    assert w["cable"] == "" and w["name"] == "BL1" and R.cable_of(w) == ""


def test_cores_of_a_cable_are_one_cable():
    """The cores of a cable (same code "-W1") make ONE cable of n cores in the interpretation, not n cables."""
    from electra_backend import scene_identify as SI

    def obj(i, kind, code):
        return {"index": i, "name": f"{code} · {i}", "kind": kind, "code": code, "status": "new", "key": f"o:{i}",
                "justification": "", "justification_en": ""}
    out = SI._grouped_strips([obj(1, "cable", "-W1"), obj(2, "cable", "-W1"), obj(3, "cable", "-W2"), obj(4, "wire", "-W1")], {})
    assert [(o["kind"], o["code"], len(o.get("members") or [])) for o in out] == [("cable", "-W1", 2), ("cable", "-W2", 0), ("wire", "-W1", 0)]
    assert out[0]["key"] == "cable:W1" and "2 conducteurs" in out[0]["justification"]


def test_cable_cores_known_by_their_cable():
    """A SEE cable (harness type See3DPanelCable): its branches are its cores, named "-W1 · 1", with the cable's tag."""
    d = json.loads(_s3d().decode("utf-8-sig"))
    d["HarnessTypes"] = [{"id": 205, "name": "See3DPanel"}, {"id": 206, "name": "See3DPanelCable"}]
    d["Harnesses"][0]["harnessType"] = 205
    d["Harnesses"].append({"name": "-W1", "label": "Cable1", "harnessType": 206, "attributes": [{"name": "PartNumber", "value": "YMVK"},
                                                                                       {"name": "InternalID", "value": "cab-1"}, {"name": "To", "value": "=F1+L2-M1"}],
                           "Branches": [{"name": "c1", "label": "1", "Segments": d["Harnesses"][0]["Branches"][0]["Segments"],
                                         "attributes": [{"name": "From", "value": "=CAB+L1-X1:1:b"}, {"name": "To", "value": "=F1+L2-M1:U1"}]}]})
    s = R.parse_s3d(json.dumps(d).encode())
    plain, core = s["branches"][0], s["branches"][2]
    assert plain["harness_type"] == "See3DPanel" and core["harness_type"] == "See3DPanelCable"
    w, c = R._wire_entry(plain), R._wire_entry(core)
    assert w["cable"] == "" and R.cable_of(w) == ""
    assert c["name"] == "-W1 · 1" and c["cable"] == "-W1" and ["cable_part", "YMVK"] in c["fields"] and R.cable_of(c) == "-W1"
    # synchronised before: the cable read in the core's name and harness
    old = {k: v for k, v in c.items() if k != "cable"}
    old["fields"] = [f for f in c["fields"] if f[0] not in ("cable", "cable_part")]
    assert R.cable_of(old) == "-W1"
    # the cable itself (its sheath in the GLB, same identifier): an entry of its own, known as the cable
    assert s["cables"] == [{"label": "-W1", "harness_label": "Cable1", "id": "cab-1", "attrs": s["cables"][0]["attrs"], "cores": ["1"]}]
    ce = R._cable_entry(s["cables"][0])
    assert ce["kind"] == "cable" and ce["name"] == "-W1" and ["cores", "1"] in ce["fields"] and ["to", "=F1+L2-M1"] in ce["fields"]
    assert R.cable_of(ce) == "-W1"


def test_categories_proposed_for_the_s3d_types():
    from electra_backend import raw_sync as R

    sub = lambda t: (R._subcat_of(t) or (None, None))[1]
    assert sub("LeftDoor") == sub("RightDoor") == "x_doors" and sub("EndStop") == "x_end_stops"
    assert sub("GlandPlate") == "x_gland_plates" and sub("EndSepPlate") == "x_end_plates" and sub("Marking") == "x_markings"
    assert sub("TouchPanel") == "x_hmi" and sub("Relay Coil") == sub("ControlRelay") == "x_relays" and sub("PLC Main") == "x_plc"
    assert sub("Terminal") is None and sub("Mounting Plate") is None and sub("Cabinet") is None and sub("RoutePath") == "x_route_paths"  # route paths: a category of their own
    assert all(set(c[3]) == {"fr", "en", "de", "es", "it", "ja", "zh"} for c in R.SUBCATS)
    assert sub("Door") == "x_doors"  # a door modelled as a "Mounting Plate": found by its FunctionalDescription
    # "duct" at a word start only; many types: several rules, each pattern within the 200 characters of a rule
    assert R._rule_of_type("Semiconductor") == ("electric", "equipment") and R._rule_of_type("Cable duct") == ("mechanic", "duct")
    types = [f"VeryLongDeviceTypeName{i:02d}" for i in range(30)]
    parts = R._type_chunks(types)
    assert len(parts) > 1 and sum(map(len, parts)) == 30 and all(len(R._type_pattern(p)) <= R.PATTERN_MAX for p in parts)


def test_identify_functions_and_locations_read_in_the_objects_properties(server, monkeypatch):
    """The function / location of an object read in its synchronised IEC aspects (System rules on sync.attr.Function /
    sync.attr.Location): proposed even though no object IS that function or location, the object being a component."""
    from electra_backend import scene_identify as SI

    base, pid, store = server
    model = G.add_document(store, pid, "armoire.glb", "model/gltf-binary", _glb(), "raw_3d")["model_id"]
    src = G.add_document(store, pid, "SEE3DData.s3d", "", _s3d(), "raw_other")["id"]
    _req(f"{base}/insight/sync/apply", {"model_id": model, "source_id": src})
    p = _req(f"{base}/admin/tag-rules/propose?project_id={pid}")[1]
    assert ("system", "function") in {(r["domain"], r["kind"]) for r in p["rules"]} and ("system", "location") in {(r["domain"], r["kind"]) for r in p["rules"]}
    orig = SI.project_tag_rules

    def rules(st, project_id):
        r = dict(orig(st, project_id))
        r["rules"] = SI.clean_tag_rules({"rules": p["rules"]})["rules"]
        r["covered"] = sorted(SI._covered(r))
        return r
    monkeypatch.setattr(SI, "project_tag_rules", rules)
    res = SI.identify(store, pid)
    items = {(i["kind"], i["code"]): i for i in res["items"]}
    assert ("location", "+L1") in items and ("plant", "=CAB") in items
    fn = items[("plant", "=CAB")]
    assert fn["location"] == "+L1" and fn["components"] == ["=CAB+L1-Q1"] and fn["object"] is None
    q1 = next(o for o in res["objects"] if o.get("code") == "=CAB+L1-Q1")
    assert q1["function"] == "=CAB"
    # with the norms checked too: a location read in a property has no 3D object of its own (was a TypeError)
    from electra_backend import scene_norms as SN
    res2 = SI.identify(store, pid, norms=[n[0] for n in SN.NORMS])
    assert ("location", "+L1") in {(i["kind"], i["code"]) for i in res2["items"]}


def test_terminal_strips_by_tag_and_by_assembly_id():
    """A terminal's strip: its tag before the number, and SEE's assembly group (AssemblyId) -- the same groups."""
    assert R._attrs([{"name": "$AssemblyId$Component Data#Assembly Group Name", "value": "=F1+L1-X0"}]) == \
        {"Assembly Group Name": "=F1+L1-X0", "AssemblyId": "=F1+L1-X0"}  # by its label and by its internal name
    assert R.strip_of_tag("=CAB+L1-X0:PE") == "=CAB+L1-X0" and R.strip_of_tag("=CAB+L1-Q1") == ""
    dev = lambda tag, asm: {"label": tag, "type": "SingleLayerTerminal", "attrs": {"AssemblyId": asm}}  # noqa: E731
    same = R.compare_strips([dev("=CAB+L1-X0:1", "=F1+L1-X0"), dev("=CAB+L1-X0:2", "=F1+L1-X0"), dev("=CAB+L1-X1:1", "=F1+L1-X1")])
    assert same["by_tag"] == same["by_assembly"] == 2 and same["same_grouping"] is True
    assert same["codes"] == [["=CAB+L1-X0", "=F1+L1-X0"], ["=CAB+L1-X1", "=F1+L1-X1"]] and same["terminals"]["=CAB+L1-X0"] == 2
    diff = R.compare_strips([dev("=CAB+L1-X0:1", "=F1+L1-X0"), dev("=CAB+L1-X0:2", "=F1+L1-X9")])
    assert diff["same_grouping"] is False
    entry = R._device_entry({"label": "=CAB+L1-X0:1", "type": "SingleLayerTerminal", "parent": "0", "attrs": {"AssemblyId": "=F1+L1-X0"}, "terminals": []}, {})
    assert ["strip", "=CAB+L1-X0"] in entry["fields"] and ["strip_assembly", "=F1+L1-X0"] in entry["fields"]


def test_a_regular_expression_in_a_plain_text_rule_is_refused():
    """« ^(?:Cabinet)$ » in a « starts with » rule never matches (compared as plain text): refused with a clear message."""
    from electra_backend import scene_identify as SI

    for match in ("prefix", "suffix", "contains"):
        with pytest.raises(ValueError, match="regular expression"):
            SI.clean_tag_rules({"rules": [{"domain": "mechanic", "kind": "rail", "prop": "sync.type", "match": match, "pattern": "^(?:Cabinet)$"}]})
    with pytest.raises(ValueError, match="condition 2"):  # the conditions after the rule's own: 2, 3...
        SI.clean_tag_rules({"rules": [{"domain": "mechanic", "kind": "rail", "match": "contains", "pattern": "RAIL",
                                       "more": [{"op": "and", "match": "prefix", "pattern": "^X\\d"}]}]})
    for ok in ("Cabinet", "+ARM", "=PU", "A$B", "X_1"):  # plain text: accepted
        SI.clean_tag_rules({"rules": [{"domain": "mechanic", "kind": "rail", "match": "prefix", "pattern": ok}]})
    assert SI.clean_tag_rules({"rules": [{"domain": "mechanic", "kind": "rail", "match": "regex", "pattern": "^(?:Cabinet)$"}]})["rules"]


def test_refused(server):
    base, pid, store = server
    model = G.add_document(store, pid, "armoire.glb", "model/gltf-binary", _glb(), "raw_3d")["model_id"]
    pdf = G.add_document(store, pid, "offre.pdf", "application/pdf", b"%PDF-1.4", "attached")["id"]
    other = import_qet_file(store, os.path.join(HERE, "fixtures", "qet_features.qet"))
    G.set_meta(store, other, {"category": "installation"})
    far = G.add_document(store, other, "autre.s3d", "", _s3d(), "raw_other")["id"]
    assert _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": pdf})[0] == 400  # not a .s3d
    assert _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": far})[0] == 400  # another project
    assert _req(f"{base}/insight/sync/preview", {"model_id": model})[0] == 400
    assert _req(f"{base}/insight/sync/preview", {"model_id": model, "source_id": far, "what": ["nothing"]})[0] == 400
