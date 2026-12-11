"""EtapX 3DInsight: GLB reading / summary (insight3d.py) and the /insight/models API."""

import json
import os
import struct
import sys
import tempfile
import urllib.error
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.importer import import_qet_file
from electra_backend.insight3d import analyse_glb, read_glb
from electra_backend.store import Store

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_sample import build_sample_glb, build_variant_glb  # noqa: E402


def test_summary_tree_transforms_and_boxes():
    s = analyse_glb(build_sample_glb())
    by = {n["index"]: n for n in s["nodes"]}
    assert s["roots"] == [0] and s["counts"]["nodes"] == 8 and s["counts"]["meshes"] == 6
    assert s["counts"]["triangles"] == 72 and s["counts"]["mesh_nodes"] == 6 and s["counts"]["materials"] == 5
    assert s["size"] == [20.0, 2.2, 12.0] and s["units"] == "m" and s["up"] == "+Y"
    assert by[6]["name"] == "Pompe"  # unnamed node: the mesh name
    assert by[3]["children"] == [4, 5, 6] and by[3]["subtree_triangles"] == 36 and by[3]["bbox"] is None
    # cabinet: translation only
    assert by[2]["bbox"] == [[-6.6, 0.0, -4.25], [-5.4, 2.0, -3.75]]
    # motor: inside the skid turned 45 deg about Y -> centre (2 - 0.6 cos45, 0.4, 0.6 sin45)
    lo, hi = by[5]["bbox"]
    c = [(lo[k] + hi[k]) / 2 for k in range(3)]
    assert abs(c[0] - (2 - 0.6 * 0.70710678)) < 1e-5 and abs(c[1] - 0.4) < 1e-6 and abs(c[2] - 0.6 * 0.70710678) < 1e-5
    assert by[7]["bbox"] == [[3.0, 0.35, 1.9], [7.0, 0.55, 2.1]]  # node matrix
    assert by[5]["materials"] == [2] and s["materials"][2]["name"] == "Bleu moteur"
    assert s["unsupported"] == []



def test_exporter_variants_quantised_bounds_and_textures():
    s = analyse_glb(build_variant_glb())
    by = {n["name"]: n for n in s["nodes"]}
    assert s["counts"]["triangles"] == 48 and all(by[k]["triangles"] == 12 for k in "ABCD")
    assert by["D"]["bbox"] == [[2.5, 0.0, -0.5], [3.5, 1.0, 0.5]]  # normalised uint16 -> [0, 1]
    assert s["bbox"] == [[-3.5, 0.0, -0.5], [3.5, 1.0, 0.5]]
    assert s["counts"]["textures"] == 1 and s["unsupported"] == [] and "KHR_mesh_quantization" in s["extensions_required"]

def test_compressed_geometry_is_reported_and_bad_files_refused():
    s = analyse_glb(build_sample_glb(["KHR_draco_mesh_compression"]))
    assert s["unsupported"] and "Draco" in s["unsupported"][0]
    for bad in (b"", b"glTF" + b"\0" * 30, b"PK\3\4" + b"\0" * 40):
        with pytest.raises(ApiError):
            analyse_glb(bad)
    glb = bytearray(build_sample_glb())
    struct.pack_into("<I", glb, 4, 1)  # glTF 1.0
    with pytest.raises(ApiError):
        read_glb(bytes(glb))


@pytest.fixture
def server():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    httpd = serve(store, port=0)
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    store.close()


def _req(url, data=None, method=None, headers=None):
    r = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def test_models_api_upload_list_get_rename_delete(server):
    glb = build_sample_glb()
    st, _, body = _req(f"{server}/insight/models", glb, "POST", {"X-File-Name": "atelier%20d%C3%A9mo.glb"})
    m = json.loads(body)["model"]
    assert st == 200 and m["name"] == "atelier démo.glb" and m["size"] == len(glb) and m["summary"]["counts"]["triangles"] == 72
    models = json.loads(_req(f"{server}/insight/models")[2])["models"]
    assert [x["id"] for x in models] == [m["id"]] and models[0]["counts"]["nodes"] == 8
    st, h, data = _req(f"{server}/insight/models/{m['id']}/glb")
    assert st == 200 and data == glb and h["Content-Type"] == "model/gltf-binary"
    got = json.loads(_req(f"{server}/insight/models/{m['id']}")[2])["model"]
    assert got["summary"]["size"] == [20.0, 2.2, 12.0]
    st, _, _ = _req(f"{server}/insight/models/{m['id']}", json.dumps({"name": "Atelier"}).encode(), "POST",
                    {"Content-Type": "application/json"})
    assert st == 200 and json.loads(_req(f"{server}/insight/models")[2])["models"][0]["name"] == "Atelier"
    assert _req(f"{server}/insight/models/{m['id']}", method="DELETE")[0] == 200
    assert json.loads(_req(f"{server}/insight/models")[2])["models"] == []
    assert _req(f"{server}/insight/models/{m['id']}")[0] == 404


def test_models_api_refuses_bad_uploads(server):
    # not a GLB
    st, _, body = _req(f"{server}/insight/models", b"hello world, not a model", "POST", {"X-File-Name": "x.glb"})
    assert st == 400 and b"GLB" in body
    # no file name, or another origin
    assert _req(f"{server}/insight/models", build_sample_glb(), "POST")[0] == 403
    assert _req(f"{server}/insight/models", build_sample_glb(), "POST",
                {"X-File-Name": "x.glb", "Origin": "http://evil.example"})[0] == 403
    assert json.loads(_req(f"{server}/insight/models")[2])["models"] == []


def test_models_are_associated_with_a_project():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    here = os.path.dirname(os.path.abspath(__file__))
    pid = import_qet_file(store, os.path.join(here, "fixtures", "qet_features.qet"))
    other = import_qet_file(store, os.path.join(here, "fixtures", "simple_motor_circuit.qet"))
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        glb = build_sample_glb()
        # import straight into a project
        st, _, body = _req(f"{base}/insight/models?project_id={pid}", glb, "POST", {"X-File-Name": "a.glb"})
        a = json.loads(body)["model"]
        assert st == 200 and a["project_id"] == pid and a["project_title"] == store.project_title(pid)
        b = json.loads(_req(f"{base}/insight/models", glb, "POST", {"X-File-Name": "b.glb"})[2])["model"]
        assert b["project_id"] is None
        # unknown project: refused, nothing stored
        assert _req(f"{base}/insight/models?project_id=proj_000000000000", glb, "POST", {"X-File-Name": "c.glb"})[0] == 404
        ids = lambda q: [m["id"] for m in json.loads(_req(f"{base}/insight/models{q}")[2])["models"]]
        assert ids(f"?project_id={pid}") == [a["id"]] and ids("?project_id=none") == [b["id"]] and len(ids("")) == 2
        # a model of a project is a raw 3D file of EtapX Manage: its file kept there only, once
        assert a["managed"] and not b["managed"]
        assert store.conn.execute("SELECT COUNT(*) FROM insight_model_data WHERE model_id=?", (a["id"],)).fetchone()[0] == 0
        assert _req(f"{base}/insight/models/{a['id']}/glb")[2] == glb
        post = lambda mid, d: _req(f"{base}/insight/models/{mid}", json.dumps(d).encode(), "POST", {"Content-Type": "application/json"})
        # name, project and deletion of such a model: in EtapX Manage only
        assert post(a["id"], {"name": "Atelier"})[0] == 400 and post(a["id"], {"project_id": None})[0] == 400
        assert _req(f"{base}/insight/models/{a['id']}", method="DELETE")[0] == 400
        assert post(a["id"], {"views": []})[0] == 200  # its viewpoints are 3DInsight's
        # a model without a project: associated with one, its file moves into EtapX Manage
        assert post(b["id"], {"project_id": "proj_000000000000"})[0] == 404
        st, _, body = post(b["id"], {"project_id": other})
        mb = json.loads(body)["model"]
        assert st == 200 and mb["project_id"] == other and mb["managed"] and ids(f"?project_id={other}") == [b["id"]]
        assert store.conn.execute("SELECT COUNT(*) FROM insight_model_data WHERE model_id=?", (b["id"],)).fetchone()[0] == 0
        assert _req(f"{base}/insight/models/{b['id']}/glb")[2] == glb
        # recycle bin: the association stays (flagged); purge: the model goes with the project's documents
        store.archive_project(pid)
        m = json.loads(_req(f"{base}/insight/models/{a['id']}")[2])["model"]
        assert m["project_id"] == pid and m["project_archived"] is True
        store.purge_project(pid)
        assert _req(f"{base}/insight/models/{a['id']}")[0] == 404
    finally:
        httpd.shutdown()
        store.close()


def test_existing_database_gets_the_project_column():
    import sqlite3
    path = os.path.join(tempfile.mkdtemp(), "old.sqlite")
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE insight_models (id TEXT PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL, "
                "data BLOB NOT NULL, summary_json TEXT NOT NULL, created_at REAL NOT NULL)")
    con.execute("INSERT INTO insight_models VALUES ('m3d_000000000001', 'old.glb', 1, x'00', '{}', 0)")
    con.commit()
    con.close()
    store = Store(path)
    assert store.list_insight_models()[0]["project_id"] is None
    store.close()


def test_model_files_move_out_of_the_models_table():
    """The .glb bytes live in insight_model_data: an older database's files move there on opening,
    unchanged, and insight_models keeps only light columns (reading them no longer walks the files)."""
    import sqlite3
    path = os.path.join(tempfile.mkdtemp(), "old.sqlite")
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE insight_models (id TEXT PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL, "
                "data BLOB NOT NULL, summary_json TEXT NOT NULL, created_at REAL NOT NULL)")
    con.execute("INSERT INTO insight_models VALUES ('m3d_000000000001', 'old.glb', 3, x'010203', '{}', 0)")
    con.commit()
    con.close()
    store = Store(path)
    assert store.get_insight_model("m3d_000000000001", with_data=True)["data"] == b"\x01\x02\x03"
    assert store.conn.execute("SELECT length(data) FROM insight_models").fetchone()[0] == 0
    store.close()
    store = Store(path)  # reopened: nothing left to move, the file is still there
    assert store.get_insight_model("m3d_000000000001", with_data=True)["data"] == b"\x01\x02\x03"
    # a new model: its file apart too; deleted: its file goes with it
    m = store.add_insight_model("new.glb", b"\x04\x05", {})
    assert store.get_insight_model(m["id"], with_data=True)["data"] == b"\x04\x05"
    store.delete_insight_model(m["id"])
    assert store.conn.execute("SELECT COUNT(*) FROM insight_model_data WHERE model_id=?", (m["id"],)).fetchone()[0] == 0
    store.close()


def test_model_summaries_move_out_and_lists_use_the_key_figures():
    """A model's summary (every scene node: up to tens of MB) moves to insight_model_summary; the list
    of models reads only the key figures (brief_json), the model itself still has its full summary."""
    import json as _json
    import sqlite3
    path = os.path.join(tempfile.mkdtemp(), "old.sqlite")
    sm = {"counts": {"triangles": 72}, "size": [20.0, 2.2, 12.0], "animations": [{"n": 1}],
          "nodes": [{"index": 0, "name": "TGBT"}]}
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE insight_models (id TEXT PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL, "
                "data BLOB NOT NULL, summary_json TEXT NOT NULL, created_at REAL NOT NULL)")
    con.execute("INSERT INTO insight_models VALUES ('m3d_000000000001', 'old.glb', 1, x'00', ?, 0)", (_json.dumps(sm),))
    con.commit()
    con.close()
    store = Store(path)
    assert store.conn.execute("SELECT summary_json FROM insight_models").fetchone()[0] == "{}"
    row = store.list_insight_models()[0]
    assert row["counts"] == {"triangles": 72} and row["size_m"] == [20.0, 2.2, 12.0] and row["animations"] == 1
    assert store.get_insight_model("m3d_000000000001")["summary"] == sm
    store.close()
    store = Store(path)  # reopened: nothing moves twice
    assert store.get_insight_model("m3d_000000000001")["summary"] == sm
    m = store.add_insight_model("new.glb", b"\x01", sm)
    assert store.get_insight_model(m["id"])["summary"] == sm and store.list_insight_models()[0]["counts"] == sm["counts"]
    store.set_insight_summary(m["id"], {"counts": {"triangles": 1}})
    assert store.get_insight_model(m["id"])["summary"] == {"counts": {"triangles": 1}}
    store.delete_insight_model(m["id"])
    assert store.conn.execute("SELECT COUNT(*) FROM insight_model_summary WHERE model_id=?", (m["id"],)).fetchone()[0] == 0
    store.close()


def test_models_version_counter_moves_on_every_change():
    store = Store()
    n = lambda: store.conn.execute("SELECT n FROM insight_models_version").fetchone()[0]  # noqa: E731
    n0 = n()
    m = store.add_insight_model("a.glb", b"\x00", {})
    n1 = n()
    store.update_insight_model(m["id"], views=[])
    n2 = n()
    store.delete_insight_model(m["id"])
    assert n0 < n1 < n2 < n()
    store.close()


def test_animations_summary_and_viewpoints_api(server):
    s = analyse_glb(build_sample_glb())
    assert [(a["name"], a["duration"], a["nodes"], a["paths"]) for a in s["animations"]] == [
        ("Va-et-vient moteur", 2.0, [5], ["translation"]), ("Rotation pompe", 4.0, [6], ["rotation"]),
        ("Levage armoire", 2.0, [2], ["translation"])]
    m = json.loads(_req(f"{server}/insight/models", build_sample_glb(), "POST", {"X-File-Name": "a.glb"})[2])["model"]
    assert m["views"] == [] and json.loads(_req(f"{server}/insight/models")[2])["models"][0]["animations"] == 3
    post = lambda d: _req(f"{server}/insight/models/{m['id']}", json.dumps(d).encode(), "POST", {"Content-Type": "application/json"})
    views = [{"id": "a", "name": "Entrée", "mode": "walk", "target": [1, 1.7, 2], "dist": 0.05, "yaw": 0.3, "pitch": 0},
             {"name": "", "target": [0, 0, 0], "dist": 30, "yaw": 1, "pitch": 0.5, "mode": "bogus"}]
    st, _, body = post({"views": views})
    got = json.loads(body)["model"]["views"]
    assert st == 200 and [v["name"] for v in got] == ["Entrée", "Vue 2"] and [v["mode"] for v in got] == ["walk", "orbit"]
    assert json.loads(_req(f"{server}/insight/models/{m['id']}")[2])["model"]["views"] == got
    for bad in ({"views": "x"}, {"views": [{"target": [0, 0]}]}, {"views": [{"target": [0, 0, 0], "dist": 0}]},
                {"views": [{"target": [0, 0, "a"]}]}, {"views": [{"target": [0, 0, 0]}] * 201}):
        assert post(bad)[0] == 400
    assert json.loads(_req(f"{server}/insight/models/{m['id']}")[2])["model"]["views"] == got  # unchanged
