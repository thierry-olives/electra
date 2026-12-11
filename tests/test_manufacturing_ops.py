"""Manufacturing operations (manufacturing_ops.py): the default operations of EtapX Catalog by trade
(mechanical, electrical, assembly), the organisation's own, and the list each environment uses
(taken from the catalog, some removed, some of its own added)."""

import json
import os
import urllib.error
import urllib.request

import pytest

from electra_backend import admin as AD
from electra_backend import manufacturing_ops as MO
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.importer import import_qet_file
from electra_backend.store import Store

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "qet_features.qet")
ME = {"name": "Thierry", "email": "thierry@example.com"}


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def _req(url, data=None, method=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_default_operations_cover_the_three_trades_and_are_read_only(store):
    cat = MO.list_catalog(store)
    assert [c["id"] for c in cat["categories"]] == ["mechanical", "electrical", "assembly"]
    ops = cat["operations"]
    by_cat = {c: [o for o in ops if o["category"] == c] for c in MO.CATEGORIES}
    assert all(len(v) >= 8 for v in by_cat.values())
    ids = [o["id"] for o in ops]
    assert len(ids) == len(set(ids)) and all(i.startswith("op." + o["category"] + ".") for i, o in zip(ids, ops))
    assert all(o["name"] and o["name_en"] and o["description"] and o["description_en"] and not o["editable"] for o in ops)
    with pytest.raises(ApiError):
        MO.update(store, "op.electrical.power_wiring", {"name": "x"})
    with pytest.raises(ApiError):
        MO.delete(store, "op.electrical.power_wiring")


def test_organisation_operations_are_created_edited_and_deleted(store):
    op = MO.create(store, {"category": "mechanical", "name": " Peinture des retouches ", "description": "RAL 7035", "author": ME})
    assert op["id"].startswith("mop_") and op["name"] == "Peinture des retouches" and op["editable"] and op["author"] == "Thierry"
    assert op["id"] in [o["id"] for o in MO.list_catalog(store)["operations"]]
    op = MO.update(store, op["id"], {"category": "assembly", "name": "Retouches peinture"})
    assert (op["category"], op["name"], op["description"]) == ("assembly", "Retouches peinture", "RAL 7035")
    for bad in ({"category": "paint", "name": "x"}, {"category": "assembly", "name": "  "}, {"category": "assembly", "name": "x" * 200}):
        with pytest.raises(ApiError):
            MO.create(store, bad)
    assert MO.delete(store, op["id"]) == {"environments": []}
    with pytest.raises(ApiError) as e:
        MO.get(store, op["id"])
    assert e.value.code == "NOT_FOUND"


def test_an_environment_takes_removes_and_adds_operations(store):
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "author": ME})
    # never chosen: the default operations of the catalog
    r = MO.for_environment(store, env["id"])
    assert r["configured"] is False and len(r["operations"]) == len(MO.DEFAULTS)
    mine = MO.create(store, {"category": "electrical", "name": "Test du relais de sécurité"})
    items = [{"op": "op.mechanical.din_rails"}, {"op": "op.electrical.power_wiring"}, {"op": mine["id"]},
             {"op": "op.electrical.power_wiring"},  # twice: kept once
             {"category": "assembly", "name": "Photo de l'armoire pour le client"}]
    env = AD.update_environment(store, env["id"], {"settings": {"operations": {"items": items}}, "version": env["version"], "author": ME})
    saved = env["settings"]["operations"]["items"]
    assert [i.get("op") for i in saved[:3]] == ["op.mechanical.din_rails", "op.electrical.power_wiring", mine["id"]]
    assert len(saved) == 4 and saved[3]["id"].startswith("eop_")
    r = MO.for_environment(store, env["id"])
    assert r["configured"] and [o["origin"] for o in r["operations"]] == ["reference", "reference", "catalog", "environment"]
    assert r["operations"][3]["name"] == "Photo de l'armoire pour le client"
    # unknown catalog id / bad category: refused, nothing saved
    for bad in ({"items": [{"op": "op.mechanical.nope"}]}, {"items": [{"category": "x", "name": "y"}]}, {"items": "all"}):
        with pytest.raises(ApiError):
            AD.update_environment(store, env["id"], {"settings": {"operations": bad}, "version": env["version"]})
    # the audit names the change
    log = AD.audit(store, {"kind": "environment"})["entries"]
    assert "settings.operations" in log[0]["data"]
    # a catalog operation deleted later: the environment no longer shows it, the deletion says who used it
    assert MO.delete(store, mine["id"])["environments"] == [{"id": env["id"], "code": "ACME", "name": "ACME"}]
    r = MO.for_environment(store, env["id"])
    assert len(r["operations"]) == 3 and r["missing"] == [mine["id"]]
    # back to the defaults
    env = AD.update_environment(store, env["id"], {"settings": {"operations": None}, "version": env["version"]})
    assert MO.for_environment(store, env["id"])["configured"] is False


def test_a_project_gets_the_operations_of_its_environment(store):
    pid = import_qet_file(store, FIXTURE)
    assert MO.for_project(store, pid)["environment"] is None
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    AD.place_project(store, pid, {"env_id": env["id"], "author": ME})
    AD.update_environment(store, env["id"], {"settings": {"operations": {"items": [{"op": "op.assembly.kitting"}]}}, "version": env["version"]})
    r = MO.for_project(store, pid)
    assert r["environment"]["code"] == "ACME" and [o["id"] for o in r["operations"]] == ["op.assembly.kitting"]


def test_http_routes(store):
    pid = import_qet_file(store, FIXTURE)
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    AD.place_project(store, pid, {"env_id": env["id"], "author": ME})
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        st, r = _req(f"{base}/library/operations")
        assert st == 200 and len(r["operations"]) == len(MO.DEFAULTS) and len(r["categories"]) == 3
        st, r = _req(f"{base}/library/operations", {"category": "assembly", "name": "Contrôle client", "author": ME})
        assert st == 200
        oid = r["operation"]["id"]
        st, r = _req(f"{base}/library/operations/{oid}", {"description": "En présence du client"})
        assert st == 200 and r["operation"]["description"] == "En présence du client"
        st, r = _req(f"{base}/library/operations/op.assembly.kitting", {"name": "x"})
        assert st == 400
        st, r = _req(f"{base}/library/operations/op.assembly.kitting")
        assert st == 200 and r["operation"]["name"] == "Préparation du kit"
        st, r = _req(f"{base}/admin/environments/{env['id']}", {"settings": {"operations": {"items": [{"op": oid}]}}, "version": env["version"]})
        assert st == 200
        st, r = _req(f"{base}/library/operations?env_id={env['id']}")
        assert st == 200 and r["configured"] and [o["id"] for o in r["operations"]] == [oid]
        st, r = _req(f"{base}/manufacturing/projects/{pid}/operations")
        assert st == 200 and r["environment"]["code"] == "ACME" and r["operations"][0]["name"] == "Contrôle client"
        st, r = _req(f"{base}/library/operations/{oid}", method="DELETE")
        assert st == 200 and r["environments"][0]["code"] == "ACME"
        st, r = _req(f"{base}/library/operations/{oid}")
        assert st == 404
        st, r = _req(f"{base}/admin/referentials")
        assert st == 200 and r["operations"]["reference"] == len(MO.DEFAULTS) and r["operations"]["user"] == 0
    finally:
        httpd.shutdown()
