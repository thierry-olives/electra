"""EtapX Admin: an environment marked as a template, and new environments created from it."""

import json
import urllib.error
import urllib.request

import pytest

from electra_backend import admin as AD
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.store import Store

ME = {"name": "Admin", "email": "admin@example.com"}
TAG_RULES = {"kinds": {"electric": [{"label": "Disjoncteurs"}]},
             "rules": [{"domain": "electric", "kind": "x_disjoncteurs", "match": "prefix", "pattern": "Q"}]}


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def _template(store):
    env = AD.create_environment(store, {"code": "TPL-RAIL", "name": "Modèle ferroviaire", "kind": "internal", "author": ME,
                                        "settings": {"language": "de", "standard": "iec_nfpa", "designation": "free",
                                                     "modules": ["design", "insight"], "ai_enabled": False, "tag_rules": TAG_RULES,
                                                     "contact_name": "Jean", "contact_email": "jean@example.com", "notes": "le modèle"}})
    assert env["is_template"] is False
    return AD.update_environment(store, env["id"], {"is_template": True, "version": env["version"], "author": ME})


def test_an_environment_is_marked_and_unmarked_as_a_template(store):
    tpl = _template(store)
    assert tpl["is_template"] is True and tpl["version"] == 2
    assert "template" not in tpl["settings"]  # a mark, not a setting
    assert [e["is_template"] for e in AD.list_environments(store)["environments"]] == [True]
    # saving the settings alone (the sheet, the rules editor) keeps the mark
    tpl = AD.update_environment(store, tpl["id"], {"settings": {"units": "imperial"}, "version": 2})
    assert tpl["is_template"] is True and tpl["settings"]["units"] == "imperial"
    log = AD.audit(store, {"target": tpl["id"]})["entries"]
    assert log[1]["data"]["is_template"] == {"from": False, "to": True}
    tpl = AD.update_environment(store, tpl["id"], {"is_template": False})
    assert tpl["is_template"] is False
    with pytest.raises(ApiError):  # only a template is the starting point of a new environment
        AD.create_environment(store, {"code": "ACME", "name": "ACME", "from_template": tpl["id"]})
    # created directly as a template
    assert AD.create_environment(store, {"code": "TPL2", "name": "T2", "is_template": True})["is_template"] is True


def test_a_new_environment_is_created_from_a_template(store):
    tpl = _template(store)
    before = store.conn.execute("SELECT * FROM admin_environments WHERE id=?", (tpl["id"],)).fetchone()
    env = AD.create_environment(store, {"code": "acme-rail", "name": "ACME Rail", "from_template": "tpl-rail", "author": ME,
                                        "settings": {"language": "fr", "contact_email": "it@acme.fr"}})
    assert env["id"] != tpl["id"] and env["code"] == "ACME-RAIL" and env["name"] == "ACME Rail"
    assert env["is_template"] is False and env["kind"] == "internal" and env["version"] == 1 and env["status"] == "active"
    s, t = env["settings"], tpl["settings"]
    # the settings of the template, then those given here; never its contact nor its notes
    assert s["language"] == "fr" and s["contact_email"] == "it@acme.fr" and s["contact_name"] == "" and s["notes"] == ""
    assert (s["standard"], s["designation"], s["ai_enabled"]) == ("iec_nfpa", "free", False)
    assert s["modules"] == t["modules"] == ["design", "insight", "admin"]
    assert s["tag_rules"] == t["tag_rules"] and s["tag_rules"]["kinds"]["electric"][0]["id"] == "x_disjoncteurs"
    assert env["members"] == 0 and env["projects"] == 0
    # the template is not changed by the copy
    assert dict(store.conn.execute("SELECT * FROM admin_environments WHERE id=?", (tpl["id"],)).fetchone()) == dict(before)
    # the copy is independent: changing its rules leaves those of the template
    AD.update_environment(store, env["id"], {"settings": {"tag_rules": {"rules": []}}})
    assert AD.get_environment(store, tpl["id"])["settings"]["tag_rules"] == t["tag_rules"]
    log = AD.audit(store, {"target": env["id"]})["entries"]
    assert log[-1]["action"] == "created" and log[-1]["data"]["from_template"] == {"id": tpl["id"], "code": "TPL-RAIL"}
    # a new code is required, and an unknown template is refused
    with pytest.raises(ApiError):
        AD.create_environment(store, {"code": "TPL-RAIL", "name": "copie", "from_template": tpl["id"]})
    with pytest.raises(ApiError) as e:
        AD.create_environment(store, {"code": "OTHER", "name": "x", "from_template": "env_000000000000"})
    assert e.value.code == "NOT_FOUND"
    # the kind given wins over the template's
    assert AD.create_environment(store, {"code": "DEMO", "name": "d", "kind": "demo", "from_template": tpl["id"]})["kind"] == "demo"


def test_environment_templates_over_http(store):
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    try:
        st, r = call("POST", "/admin/environments", {"code": "TPL", "name": "Modèle", "settings": {"tag_rules": TAG_RULES}})
        tid = r["environment"]["id"]
        st, r = call("POST", f"/admin/environments/{tid}", {"is_template": True, "version": 1})
        assert st == 200 and r["environment"]["is_template"] is True
        st, r = call("POST", "/admin/environments", {"code": "NEW", "name": "Nouveau", "from_template": tid})
        assert st == 200 and r["environment"]["settings"]["tag_rules"]["kinds"] and not r["environment"]["is_template"]
        st, r = call("GET", "/admin/environments")
        assert {e["code"]: e["is_template"] for e in r["environments"]} == {"TPL": True, "NEW": False}
        assert next(e for e in r["environments"] if e["code"] == "TPL")["version"] == 2  # unchanged by the copy
        st, r = call("POST", "/admin/environments", {"code": "BAD", "name": "x", "from_template": "NEW"})
        assert st == 400
    finally:
        httpd.shutdown()
