"""EtapX Admin (admin.py): customer environments, users and roles, project placement, audit,
deterministic rules (unique codes / e-mails, last administrator, optimistic concurrency)."""

import json
import os
import urllib.error
import urllib.request

import pytest

from electra_backend import admin as AD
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


def test_environment_settings_audit_and_concurrency(store):
    env = AD.create_environment(store, {"code": "acme-fr", "name": "ACME France", "author": ME,
                                        "settings": {"units": "metric", "standard": "iec", "contact_email": "it@acme.fr"}})
    assert env["code"] == "ACME-FR" and env["status"] == "active" and env["version"] == 1
    assert env["settings"]["language"] == "fr" and env["settings"]["contact_email"] == "it@acme.fr"
    with pytest.raises(ApiError):  # codes are unique, whatever the case
        AD.create_environment(store, {"code": "Acme-Fr", "name": "Other"})
    with pytest.raises(ApiError):
        AD.create_environment(store, {"code": "ACME US", "name": "spaces are not allowed"})
    with pytest.raises(ApiError):
        AD.update_environment(store, env["id"], {"settings": {"standard": "nope"}})
    env2 = AD.update_environment(store, env["id"], {"settings": {"standard": "iec_nfpa", "modules": ["design"]}, "version": 1, "author": ME})
    assert env2["version"] == 2 and env2["settings"]["standard"] == "iec_nfpa"
    assert env2["settings"]["modules"] == ["design", "admin"]  # EtapX Admin cannot be switched off from inside
    # a second administrator saves from the version he loaded before: refused, nothing changed
    with pytest.raises(ApiError) as e:
        AD.update_environment(store, env["id"], {"name": "Stale", "version": 1})
    assert e.value.code == "CONCURRENT_MODIFICATION"
    assert AD.get_environment(store, env["id"])["name"] == "ACME France"
    log = AD.audit(store, {"target": env["id"]})["entries"]
    assert [x["action"] for x in log] == ["updated", "created"]
    assert log[0]["actor"]["email"] == ME["email"] and log[0]["data"]["settings.standard"] == {"from": "iec", "to": "iec_nfpa"}


def test_projects_are_placed_and_an_environment_holding_some_is_not_deleted(store):
    pid = import_qet_file(store, FIXTURE)
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    AD.place_project(store, pid, {"env_id": env["id"], "author": ME})
    assert AD.project_environment(store, pid)["code"] == "ACME"
    assert AD.get_environment(store, env["id"])["projects"] == 1
    with pytest.raises(ApiError) as e:
        AD.delete_environment(store, env["id"], {})
    assert e.value.code == "STRUCTURAL_CONFLICT"
    AD.update_environment(store, env["id"], {"status": "archived"})
    other = AD.create_environment(store, {"code": "BETA", "name": "Beta"})
    AD.update_environment(store, other["id"], {"status": "archived"})
    with pytest.raises(ApiError):  # an archived environment takes no new project
        AD.place_project(store, pid, {"env_id": other["id"]})
    AD.place_project(store, pid, {"env_id": ""})
    assert AD.project_environment(store, pid) is None
    assert AD.delete_environment(store, env["id"], {})["deleted"] == env["id"]
    # a project deleted for good leaves no placement behind
    AD.place_project(store, pid, {"env_id": AD.create_environment(store, {"code": "GAMMA", "name": "G"})["id"]})
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.conn.execute("SELECT COUNT(*) FROM admin_project_env").fetchone()[0] == 0


def test_users_roles_and_the_last_administrator(store):
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    boss = AD.create_user(store, {"email": "Boss@Acme.fr", "name": "Boss", "memberships": [{"env_id": env["id"], "role": "admin"}]})
    assert boss["email"] == "boss@acme.fr" and boss["memberships"][0]["role"] == "admin"
    with pytest.raises(ApiError):
        AD.create_user(store, {"email": "BOSS@acme.fr"})  # one account per e-mail
    with pytest.raises(ApiError):
        AD.create_user(store, {"email": "not-an-email"})
    eng = AD.create_user(store, {"email": "eng@acme.fr", "memberships": [{"env_id": env["id"], "role": "engineer"}]})
    # the only administrator cannot leave while someone else is active in the environment
    with pytest.raises(ApiError) as e:
        AD.update_user(store, boss["id"], {"status": "disabled"})
    assert e.value.code == "STRUCTURAL_CONFLICT"
    with pytest.raises(ApiError):
        AD.update_user(store, boss["id"], {"memberships": [{"env_id": env["id"], "role": "viewer"}]})
    with pytest.raises(ApiError):
        AD.delete_user(store, boss["id"], {})
    # name another administrator first: then it is fine
    AD.update_user(store, eng["id"], {"memberships": [{"env_id": env["id"], "role": "admin"}]})
    assert AD.update_user(store, boss["id"], {"status": "disabled"})["status"] == "disabled"
    assert AD.get_environment(store, env["id"])["admins"] == 1
    assert AD.whoami(store, "ENG@acme.fr")["user"]["id"] == eng["id"]
    assert [u["email"] for u in AD.list_users(store, {"q": "acme"})["users"]][0] == "eng@acme.fr"  # active first
    r = AD.roles()
    assert r["roles"][0]["id"] == "admin" and next(x for x in r["roles"] if x["id"] == "viewer")["rights"]["design"] == "read"


def test_admin_http_api(store):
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
        st, r = call("POST", "/admin/environments", {"code": "ACME", "name": "ACME", "author": ME})
        assert st == 200 and r["environment"]["code"] == "ACME"
        eid = r["environment"]["id"]
        st, r = call("POST", f"/admin/environments/{eid}", {"name": "ACME SA", "version": 7})
        assert st == 409 and r["errors"][0]["code"] == "CONCURRENT_MODIFICATION"
        st, r = call("POST", "/admin/users", {"email": "a@acme.fr", "memberships": [{"env_id": eid, "role": "admin"}]})
        assert st == 200
        st, r = call("GET", "/admin/overview")
        assert r["environments"] == {"active": 1} and r["users"] == {"active": 1}
        st, r = call("GET", "/admin/referentials")
        assert st == 200 and r["drc"]["rules"] and r["functions"]["reference"] > 0
        st, r = call("GET", "/admin/audit?limit=10")
        assert [e["action"] for e in r["entries"]] == ["created", "created"]
        st, r = call("DELETE", f"/admin/environments/{eid}", {})
        assert st == 409  # still a member
        st, r = call("GET", "/admin/environments/env_000000000000")
        assert st == 404
        st, r = call("POST", "/admin/roles", {"id": "wiring", "names": {"fr": "Câbleur", "en": "Wiring"}, "copy_of": "viewer", "author": ME})
        assert st == 200 and r["role"]["rights"]["design"] == "read"
        rid = r["role"]["id"]
        st, r = call("POST", f"/admin/roles/{rid}", {"rights": {"design": "write"}, "version": 1})
        assert st == 200 and r["role"]["version"] == 2
        st, r = call("GET", "/admin/roles")
        assert [x["id"] for x in r["roles"]][0] == "admin" and rid in [x["id"] for x in r["roles"]]
        st, r = call("DELETE", "/admin/roles/admin", {})
        assert st == 409
        st, r = call("DELETE", f"/admin/roles/{rid}", {})
        assert st == 200
        st, r = call("GET", "/admin/projects/proj_000000000000")
        assert st == 404
    finally:
        httpd.shutdown()


def test_roles_are_created_by_the_organisation(store):
    seeded = AD.roles(store)["roles"]
    assert [r["id"] for r in seeded] == ["admin", "lead", "engineer", "reviewer", "viewer"]  # starting roles, seeded once
    assert seeded[0]["system"] and seeded[0]["rights"]["admin"] == "admin"
    assert seeded[2]["names"]["fr"] == "Ingénieur" and seeded[2]["names"]["de"] == "Ingenieur" and seeded[2]["names"]["ja"]
    # a new role: an ID chosen here, a name in every language, the rights of Engineer then adjusted
    names = {"fr": "Câbleur", "en": "Wiring technician", "de": "Verdrahter", "es": "Cableador", "it": "Cablatore", "ja": "配線技術者", "zh": "布线技术员"}
    r = AD.create_role(store, {"id": "Wiring_Tech", "names": names, "description": "Atelier", "copy_of": "engineer",
                               "rights": {"design": "read", "manufacturing": "write", "trace": "none"}, "author": ME})
    assert r["id"] == "wiring_tech" and r["names"] == names and r["name"] == "Câbleur"
    assert r["rights"]["design"] == "read" and r["rights"]["catalog"] == "write" and r["rights"]["trace"] == "none"  # none = no access
    assert r["rights"]["admin"] == "none" and not r["builtin"]
    with pytest.raises(ApiError):  # IDs are unique
        AD.create_role(store, {"id": "wiring_tech", "names": {"en": "Other"}})
    with pytest.raises(ApiError):  # and well-formed
        AD.create_role(store, {"id": "9 bad id", "names": {"en": "Other"}})
    with pytest.raises(ApiError):  # names are unique per language, whatever the case
        AD.create_role(store, {"id": "other", "names": {"en": "wiring TECHNICIAN"}})
    with pytest.raises(ApiError):  # a name is required
        AD.create_role(store, {"id": "other", "names": {}})
    with pytest.raises(ApiError):
        AD.create_role(store, {"id": "other", "names": {"xx": "Nope"}})
    with pytest.raises(ApiError):
        AD.create_role(store, {"id": "other", "names": {"en": "Bad"}, "rights": {"design": "everything"}})
    with pytest.raises(ApiError):
        AD.create_role(store, {"id": "other", "names": {"en": "Bad"}, "rights": {"nope": "read"}})
    # it can be given to someone; then it cannot be deleted
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    u = AD.create_user(store, {"email": "w@acme.fr", "memberships": [{"env_id": env["id"], "role": "wiring_tech"}]})
    assert u["memberships"][0]["role"] == "wiring_tech"
    with pytest.raises(ApiError):
        AD.create_user(store, {"email": "x@acme.fr", "memberships": [{"env_id": env["id"], "role": "no_such_role"}]})
    with pytest.raises(ApiError) as e:
        AD.delete_role(store, "wiring_tech", {})
    assert e.value.code == "STRUCTURAL_CONFLICT"
    # the ID never changes; names (per language), description and rights do, with optimistic concurrency, traced
    with pytest.raises(ApiError):
        AD.update_role(store, "wiring_tech", {"id": "wiring"})
    r2 = AD.update_role(store, "wiring_tech", {"names": {"en": "Wireman"}, "rights": {"trace": "write"}, "version": 1, "author": ME})
    assert r2["version"] == 2 and r2["names"]["en"] == "Wireman" and r2["names"]["fr"] == "Câbleur" and r2["members"] == 1
    with pytest.raises(ApiError) as e:
        AD.update_role(store, "wiring_tech", {"description": "Stale", "version": 1})
    assert e.value.code == "CONCURRENT_MODIFICATION"
    log = AD.audit(store, {"kind": "role"})["entries"]
    assert [x["action"] for x in log] == ["updated", "created"]
    assert log[0]["data"]["rights.trace"] == {"from": "none", "to": "write"} and log[0]["data"]["names.en"] == {"from": "Wiring technician", "to": "Wireman"}
    # the starting roles are the organisation's: renamed, deleted when unused; Administrator stays
    assert AD.update_role(store, "viewer", {"names": {"fr": "Consultation"}})["names"]["fr"] == "Consultation"
    assert AD.delete_role(store, "reviewer", {})["deleted"] == "reviewer"
    with pytest.raises(ApiError):
        AD.delete_role(store, "admin", {})
    with pytest.raises(ApiError):
        AD.update_role(store, "admin", {"rights": {"design": "read"}})
    assert AD.update_role(store, "admin", {"names": {"en": "Admin"}})["names"]["en"] == "Admin"
    # seeding happens once: a deleted starting role does not come back with the next start
    AD.ensure_schema(store.conn)
    assert "reviewer" not in [x["id"] for x in AD.roles(store)["roles"]]


def test_the_publication_right_of_a_role_is_yes_or_no(store):
    """User decision 2026-12-08: a Yes / No publication right per role, apart from the rights per module."""
    pub = {r["id"]: r["publish"] for r in AD.roles(store)["roles"]}
    assert pub == {"admin": True, "lead": True, "engineer": False, "reviewer": False, "viewer": False}
    assert AD.can_publish(store, "lead") and not AD.can_publish(store, "engineer") and not AD.can_publish(store, "nope")
    # a new role: No, or the right of the role it starts from, or what is given
    assert AD.create_role(store, {"id": "r1", "names": {"en": "R1"}})["publish"] is False
    assert AD.create_role(store, {"id": "r2", "names": {"en": "R2"}, "copy_of": "lead"})["publish"] is True
    r3 = AD.create_role(store, {"id": "r3", "names": {"en": "R3"}, "copy_of": "lead", "publish": False})
    assert r3["publish"] is False and r3["rights"]["design"] == "write" and "publish" not in r3["rights"]
    with pytest.raises(ApiError):
        AD.create_role(store, {"id": "r4", "names": {"en": "R4"}, "publish": "yes"})
    # changed, traced; the rights per module untouched
    e = AD.update_role(store, "engineer", {"publish": True, "author": ME})
    assert e["publish"] is True and e["rights"]["design"] == "write" and AD.can_publish(store, "engineer")
    assert AD.audit(store, {"kind": "role"})["entries"][0]["data"] == {"publish": {"from": False, "to": True}}
    assert AD.update_role(store, "engineer", {"rights": {"trace": "write"}})["publish"] is True  # kept
    # the Administrator always may
    with pytest.raises(ApiError):
        AD.update_role(store, "admin", {"publish": False})
    assert AD.update_role(store, "admin", {"publish": True})["publish"] is True


def test_roles_of_the_first_version_get_names_in_every_language(store):
    # a database from the first version: one `name` column, no names_json
    store.conn.execute("DROP TABLE admin_roles")
    store.conn.execute("CREATE TABLE admin_roles (id TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '', "
                       "rights_json TEXT NOT NULL DEFAULT '{}', builtin INTEGER NOT NULL DEFAULT 0, position INTEGER NOT NULL DEFAULT 0, "
                       "version INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL, updated_at REAL NOT NULL)")
    store.conn.execute("INSERT INTO admin_roles VALUES ('admin', '', '', '{}', 1, 10, 1, 0, 0)")
    store.conn.execute("INSERT INTO admin_roles VALUES ('rol_0123456789ab', 'Câbleur', '', '{}', 0, 60, 1, 0, 0)")
    AD.ensure_schema(store.conn)
    roles = {r["id"]: r for r in AD.roles(store)["roles"]}
    assert roles["admin"]["names"]["de"] == "Administrator"
    assert roles["rol_0123456789ab"]["names"] == {lg: "Câbleur" for lg in AD.LANGUAGES}


def test_a_project_is_placed_with_all_its_sub_projects(store):
    from electra_backend import manage as G
    root = G.create_project(store, "Usine")["id"]
    child = G.create_project(store, "Ligne 1", parent_id=root)["id"]
    grandchild = G.create_project(store, "Armoire A", parent_id=child)["id"]
    other = G.create_project(store, "Autre")["id"]
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    # the project alone
    r = AD.place_project(store, root, {"env_id": env["id"], "author": ME})
    assert r["changed"] == [root]
    pl = AD.project_placement(store, root)
    assert pl["env_id"] == env["id"] and pl["sub_projects"] == 2 and pl["sub_projects_elsewhere"] == 2
    # with its children and grandchildren
    r = AD.place_project(store, root, {"env_id": env["id"], "descendants": True, "author": ME})
    assert sorted(r["changed"]) == sorted([child, grandchild]) and r["projects"] == 3
    assert AD.project_environment(store, grandchild)["code"] == "ACME"
    assert AD.project_placement(store, root)["sub_projects_elsewhere"] == 0
    assert AD.project_environment(store, other) is None
    log = AD.audit(store, {"target": grandchild})["entries"]
    assert log[0]["data"]["via"] == "Usine"
    # out of any environment, the whole tree
    AD.place_project(store, root, {"env_id": "", "descendants": True})
    assert all(AD.project_environment(store, x) is None for x in (root, child, grandchild))


def test_tag_rules_of_an_environment_are_validated_and_tested(store):
    rules = {"iec_explicit": False, "rules": [
        {"kind": "location", "match": "prefix", "pattern": "LOC-", "note": "bâtiments et salles"},
        {"kind": "function", "match": "regex", "pattern": r"^F_(?P<code>[A-Z]+\d+)", "mnemonic": "pu"},
        {"kind": "component", "match": "suffix", "pattern": "_MTR"},
        {"kind": "ignore", "match": "contains", "pattern": "dummy", "enabled": True}]}
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"designation": "free", "tag_rules": rules}})
    tr_ = env["settings"]["tag_rules"]
    assert tr_["iec_explicit"] is False and tr_["keywords"] is True and len(tr_["rules"]) == 4
    assert tr_["rules"][1]["mnemonic"] == "PU" and tr_["rules"][0]["code"] == "tag"
    # grouped by domain: a "component" rule of the first version is an electrical equipment now
    assert [(x["domain"], x["kind"]) for x in tr_["rules"]] == [("system", "location"), ("system", "function"),
                                                                 ("system", "ignore"), ("electric", "equipment")]
    for bad in ({"rules": [{"kind": "nope", "pattern": "x"}]}, {"rules": [{"match": "regex", "pattern": "(unclosed"}]},
                {"rules": [{"pattern": ""}]}, {"rules": [{"kind": "function", "pattern": "x", "reference_id": "ref.nope"}]},
                {"rules": [{"domain": "mechanic", "kind": "location", "pattern": "x"}]}, {"rules": [{"domain": "nope", "pattern": "x"}]},
                {"other": 1}):
        with pytest.raises(ApiError):
            AD.update_environment(store, env["id"], {"settings": {"tag_rules": bad}})
    # an environment of the first version has the default reading
    old = AD.create_environment(store, {"code": "OLD", "name": "Old"})
    assert old["settings"]["tag_rules"] == {"iec_explicit": True, "keywords": True, "rules": []}
    # the test box: how some tags are read, nothing saved
    r = AD.tag_rules_test(store, {"tag_rules": tr_, "names": ["LOC-B12 Salle pompes", "F_PU101 pompe", "P101_MTR", "dummy",
                                                               "Pompe 3", "=A1+CAB1 Armoire", "Xyz"]})
    got = [(x["kind"], x["code"], x["via"]) for x in r["results"]]
    # the default (built-in) rules apply kind by kind, only where the environment has no rule: here a location
    # rule and a function rule exist, so the keywords no longer make "Pompe 3" a function nor "Armoire" a location
    assert got == [("location", "+LOC-B12", "rule"), ("function", "=PU101", "rule"), ("equipment", "P101_MTR", "rule"),
                   ("ignore", "", "rule"), ("unrecognized", "", ""), ("unrecognized", "", ""), ("unrecognized", "", "")]
    assert r["counts"]["function"] == 1 and r["total"] == 7
    # no rule: the default reading (IEC 81346, then the built-in keywords and cable names)
    d = AD.tag_rules_test(store, {"tag_rules": {"rules": []}, "names": ["Pompe 3", "Câble TGBT"]})["results"]
    assert (d[0]["kind"], d[0]["via"]) == ("function", "keyword") and d[1]["via"] == "cable"
    # a wire rule only: the other kinds keep their default rules (a cable name, a pump keyword)
    d = AD.tag_rules_test(store, {"tag_rules": {"rules": [{"domain": "electric", "kind": "wire", "match": "prefix", "pattern": "W_"}]},
                                  "names": ["W_12", "FIL_3", "Câble TGBT", "Pompe 3"]})["results"]
    assert [(x["kind"], x["via"]) for x in d] == [("wire", "rule"), ("unrecognized", ""), ("cable", "cable"), ("function", "keyword")]
    assert AD.tag_rules_test(store, {"names": ["=A1+CAB1 Armoire"]})["results"][0]["code"] == "+CAB1"  # default: IEC read
    with pytest.raises(ApiError):
        AD.tag_rules_test(store, {"tag_rules": {"rules": [{"match": "regex", "pattern": "("}]}, "names": ["x"]})


def test_tag_rules_test_on_the_3d_model_of_a_project(store):
    from electra_backend.insight3d import analyse_glb

    pid = import_qet_file(store, FIXTURE)
    data = open(os.path.join(HERE, "fixtures", "atelier_demo.glb"), "rb").read()
    store.add_insight_model("atelier.glb", data, analyse_glb(data), pid)
    r = AD.tag_rules_test(store, {"project_id": pid, "tag_rules": {"rules": [{"kind": "ignore", "match": "prefix", "pattern": "sol"}]}})
    got = {x["name"]: x for x in r["results"]}
    assert r["source"] == "model" and got["Sol"]["kind"] == "ignore" and got["Skid pompe P1"]["kind"] == "function"
    assert got["Moteur M1"]["kind"] == "component" and got["Moteur M1"]["via"] == "parent"  # under its function, as identify does
    with pytest.raises(ApiError):
        AD.tag_rules_test(store, {"project_id": import_qet_file(store, FIXTURE)})  # no 3D model


def test_tags_are_read_as_iec_81346_first_then_refined_by_the_rules(store):
    """=FUNC+ARM15: IEC 81346 first (the function =FUNC, the location +ARM15), then each part goes through the
    rules of its kind: a location regex dropping the digits gives the location +ARM; the function stays =FUNC."""
    rules = {"iec_explicit": True, "keywords": True,
             "rules": [{"kind": "location", "match": "regex", "pattern": r"(?<=\+)[^\d]+", "code": "tag"}]}
    r = AD.tag_rules_test(store, {"tag_rules": rules, "names": ["=FUNC+ARM15", "=PU1", "LOC12"]})["results"]
    a, b, c = r
    assert (a["kind"], a["code"], a["codes"], a["via"], a["iec"]) == (
        "location", "+ARM", {"function": "=FUNC", "location": "+ARM"}, "iec+rule", ["=FUNC", "+ARM15"])
    assert a["rules"] == [{"n": 1, "kind": "location", "part": "+ARM15", "code": "+ARM"}]
    # one result per part, each with how it was found (one row each in the test box of EtapX Admin)
    loc, fn = a["aspects"]
    assert (loc["kind"], loc["code"], loc["part"], loc["via"], loc["rule"]["n"]) == ("location", "+ARM", "+ARM15", "iec+rule", 1)
    assert (fn["kind"], fn["code"], fn["part"], fn["via"], fn["rule"]) == ("function", "=FUNC", "=FUNC", "iec", None)
    assert [x["kind"] for x in b["aspects"]] == ["function"] and c["aspects"] == []
    assert (b["kind"], b["code"], b["via"]) == ("function", "=PU1", "iec")  # read by IEC, no rule for its part
    assert c["kind"] == "unrecognized" and c["iec"] == []
    # the default reading keeps both parts
    d = AD.tag_rules_test(store, {"names": ["=FUNC+ARM15"]})["results"][0]
    assert d["codes"] == {"function": "=FUNC", "location": "+ARM15"} and d["via"] == "iec"
    # a rule per part: the function rule only sees "=FUNC", the location rule only "+ARM15"
    two = {"rules": [{"kind": "function", "match": "regex", "pattern": r"^=?(?P<code>[A-Z]{2})"},
                     {"kind": "location", "match": "regex", "pattern": r"[A-Z]+"}]}
    t = AD.tag_rules_test(store, {"tag_rules": two, "names": ["=FUNC+ARM15"]})["results"][0]
    assert t["codes"] == {"function": "=FU", "location": "+ARM"} and [x["part"] for x in t["rules"]] == ["=FUNC", "+ARM15"]
    # starts with / contains: the rule recognises the part, its code is the part as is
    p = AD.tag_rules_test(store, {"tag_rules": {"rules": [{"kind": "location", "match": "prefix", "pattern": "ARM"}]},
                                  "names": ["=FUNC+ARM15"]})["results"][0]
    assert p["codes"] == {"function": "=FUNC", "location": "+ARM15"} and p["via"] == "iec+rule"
    # IEC 81346 not read: the rule works on the whole tag
    n = AD.tag_rules_test(store, {"tag_rules": {**rules, "iec_explicit": False}, "names": ["=FUNC+ARM15"]})["results"][0]
    assert (n["code"], n["codes"]["function"], n["via"], n["iec"]) == ("+ARM", "", "rule", [])



def test_tag_rules_by_domain_system_electric_mechanic(store):
    """System: locations and functions; Electric: equipments, terminal strips, cables, wires, connectors;
    Mechanic: rails, mounting plates, ducts, accessories. Same mechanism; an electrical / mechanical object
    is never a function nor a location, its tag still gives its function / location (IEC parts)."""
    rules = {"rules": [
        {"domain": "system", "kind": "location", "match": "regex", "pattern": r"(?<=\+)[^\d]+"},
        {"domain": "electric", "kind": "terminal_strip", "match": "regex", "pattern": r"-(?P<code>X\d+)", "note": "borniers"},
        {"domain": "electric", "kind": "equipment", "match": "regex", "pattern": r"-(?P<code>[KQ]\d+)"},
        {"domain": "mechanic", "kind": "rail", "match": "contains", "pattern": "DIN"},
        {"domain": "mechanic", "kind": "mounting_plate", "match": "prefix", "pattern": "PLAQUE"}]}
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"tag_rules": rules}})
    assert [x["domain"] for x in env["settings"]["tag_rules"]["rules"]] == ["system", "electric", "electric", "mechanic", "mechanic"]
    r = {x["name"]: x for x in AD.tag_rules_test(store, {"tag_rules": rules, "names": [
        "=FUNC+ARM16-X1", "=PU1-K3", "Rail DIN 35", "PLAQUE_01", "=FUNC+ARM16", "Câble TGBT"]})["results"]}
    x1 = r["=FUNC+ARM16-X1"]
    assert (x1["domain"], x1["kind"], x1["code"], x1["iec"]) == ("electric", "terminal_strip", "X1", ["=FUNC", "+ARM16", "-X1"])
    assert [(a["kind"], a["code"], a["part"]) for a in x1["aspects"]] == [
        ("terminal_strip", "X1", "-X1"), ("location", "+ARM", "+ARM16"), ("function", "=FUNC", "=FUNC")]
    assert x1["aspects"][0]["rule"]["domain"] == "electric" and x1["aspects"][0]["rule"]["n"] == 1  # rule E1
    assert (r["=PU1-K3"]["kind"], r["=PU1-K3"]["code"]) == ("equipment", "K3")
    assert r["=PU1-K3"]["codes"]["function"] == "=PU1"  # "-K3" is the product aspect, not part of the function code
    assert (r["Rail DIN 35"]["domain"], r["Rail DIN 35"]["kind"]) == ("mechanic", "rail")
    assert (r["PLAQUE_01"]["kind"], r["PLAQUE_01"]["aspects"][0]["rule"]["n"]) == ("mounting_plate", 2)  # rule M2
    assert (r["=FUNC+ARM16"]["kind"], r["=FUNC+ARM16"]["code"]) == ("location", "+ARM")  # the System rules as before
    assert (r["Câble TGBT"]["domain"], r["Câble TGBT"]["kind"], r["Câble TGBT"]["via"]) == ("electric", "cable", "cable")


def test_objects_are_read_after_the_system_rules_in_the_order_of_the_rules(store):
    """System first (locations, functions); then the Mechanic, Accessory, Electric rules in the order of their numbers: an
    object already qualified is no longer seen by the next rules. {Location(+)} = the name of a location found,
    written in any language of the interface."""
    rules = {"rules": [
        {"domain": "system", "kind": "location", "match": "regex", "pattern": r"(?<=\+)[^\d]+"},
        {"domain": "system", "kind": "location", "match": "regex", "pattern": "^ATELIER$"},
        {"domain": "electric", "kind": "terminal_strip", "match": "contains", "pattern": "_X"},
        {"domain": "electric", "kind": "equipment", "match": "prefix", "pattern": "{Localisation(+)}"},
        {"domain": "mechanic", "kind": "rail", "match": "prefix", "pattern": "{Ort(+)}_RAIL"}]}
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"tag_rules": rules}})
    saved = env["settings"]["tag_rules"]["rules"]
    assert [x["pattern"] for x in saved][3:] == ["{location}", "{location}_RAIL"]  # stored language-free
    names = ["=FUNC+ARM16", "ARM16_K1", "ARM16_X2", "ATELIER", "ATELIER_RAIL", "Q5"]
    r = {x["name"]: x for x in AD.tag_rules_test(store, {"tag_rules": {"rules": saved}, "names": names})["results"]}
    assert (r["=FUNC+ARM16"]["kind"], r["=FUNC+ARM16"]["code"]) == ("location", "+ARM")      # S1
    assert (r["ATELIER"]["kind"], r["ATELIER"]["via"]) == ("location", "rule")              # S2: not an equipment
    k1 = r["ARM16_K1"]                                                                       # E2: starts with a location
    assert (k1["kind"], k1["rule"]["domain"], k1["rule"]["n"], k1["rule"]["value"]) == ("equipment", "electric", 2, "ARM")
    assert (r["ARM16_X2"]["kind"], r["ARM16_X2"]["rule"]["n"]) == ("terminal_strip", 1)    # E1 first: E2 no longer sees it
    assert r["ATELIER_RAIL"]["kind"] == "rail"  # M1 (mechanic) before E2 (electric, last since 2026-11-14)
    assert r["Q5"]["kind"] == "unrecognized"
    # placeholders: any language, only in Electric / Mechanic rules, known names only
    from electra_backend import scene_identify as SI
    assert SI.canon_placeholders("{Location(+)}_{Fonction(=)}") == "{location}_{function}"
    assert SI.canon_placeholders("{Ubicación(+)}") == "{location}" and SI.canon_placeholders(r"[A-Z]{2}\d{1,3}") == r"[A-Z]{2}\d{1,3}"
    for bad in ({"domain": "system", "kind": "location", "pattern": "{Location(+)}"}, {"domain": "electric", "kind": "equipment", "pattern": "{Toto}"}):
        with pytest.raises(ApiError):
            AD.update_environment(store, env["id"], {"settings": {"tag_rules": {"rules": [bad]}}})
    # a regular expression with a placeholder
    rx = {"rules": [{"domain": "electric", "kind": "equipment", "match": "regex", "pattern": r"^{Location(+)}_(?P<code>K\d+)"}]}
    x = AD.tag_rules_test(store, {"tag_rules": rx, "names": ["+ARM16", "ARM16_K1"]})["results"][1]
    assert (x["kind"], x["code"]) == ("equipment", "K1")


def test_equipotentials_of_the_digital_twin(store):
    """Electric > Equipotentials (user request 2026-11-10): the wires that touch are one potential (P4), the
    segments of one wire number too (P3), a bridge joins two terminals (P5), the two sides of a terminal of a
    terminal strip are one potential (P6), a name rule names it (P7); checks reported, nothing corrected."""
    names = [
        "FIL_1713_+ARMX/090x1-1.A:1_vers_+ARMX/X1:5.A",   # P2 default: ends read from "..._vers_..."
        "FIL_1713_+ARMX/X1:5.B_vers_+ARMX/091x2-3.B:2",   # same number + feed-through terminal X1:5
        "FIL_1714_+ARMX/091x2-3.B:2_vers_+ARMX/092-K4:13",  # same terminal 091x2-3.B:2 as the previous wire
        "FIL_20_+ARMX/X1:7_vers_+ARMX/092-K4:14",         # another potential (K4 13 -> 14: never through a device)
        "PONT_+ARMX/X1:7_+ARMX/X1:8",                      # a bridge: X1:7 <-> X1:8
        "FIL_21_+ARMX/X1:8_vers_+ARMX/093-Q1:2",
        "FIL_PE_+ARMX/PE:1_vers_+ARMX/093-Q1:PE",
        "FIL_30",                                           # one end read: reported
        "090x1-1", "091x2-3", "092-K4", "093-Q1", "X1", "PE"]
    rules = {"potentials": {"rules": [
        {"kind": "bridge", "match": "regex", "pattern": r"^PONT_(?P<from>\S+?)_(?P<to>\S+)$"},
        {"kind": "name", "match": "contains", "pattern": "FIL_PE", "name": "PE"}]}}
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"tag_rules": rules}})
    assert env["settings"]["tag_rules"]["potentials"]["same_number"] is True
    r = AD.tag_rules_test(store, {"tag_rules": env["settings"]["tag_rules"], "names": names})["potentials"]
    pots = {p["name"]: p for p in r["potentials"]}
    a = next(p for p in r["potentials"] if "1713" in p["numbers"])
    assert sorted(a["numbers"]) == ["1713", "1714"] and len(a["wires"]) == 3
    assert any("borne traversante" in w["fr"] for w in a["why"]) and any("même numéro de fil 1713" in w["fr"] for w in a["why"])
    assert any(i["code"] == "numbers" for i in a["issues"])  # 1713 and 1714 in one potential
    b = next(p for p in r["potentials"] if "20" in p["numbers"])
    assert sorted(b["numbers"]) == ["20", "21"] and any("pont" in w["fr"] for w in b["why"])  # joined by the bridge
    assert not any(t.endswith("K4:13") for t in b["terminals"])  # never through the device K4
    assert "PE" in pots and pots["PE"]["name_via"] == "P2"
    loose = next(p for p in r["potentials"] if p["wires"][0]["tag"] == "FIL_30")
    assert any(i["code"] == "ends" for i in loose["issues"])
    assert r["wires"] == 7 and r["bridges"] == 1
    # options off: no merge by number, no feed-through
    r2 = AD.tag_rules_test(store, {"tag_rules": {"potentials": {"same_number": False, "feedthrough": False}}, "names": names[:2]})["potentials"]
    assert len(r2["potentials"]) == 2
    # validation
    for bad in ({"rules": [{"kind": "endpoints", "match": "regex", "pattern": "x"}]}, {"rules": [{"kind": "name", "pattern": "x"}]},
                {"rules": [{"kind": "nope", "pattern": "x"}]}, {"other": 1}):
        with pytest.raises(ApiError):
            AD.update_environment(store, env["id"], {"settings": {"tag_rules": {"potentials": bad}}})
    # a device not found in the model is reported
    r3 = AD.tag_rules_test(store, {"names": ["FIL_1_+A/K9:1_vers_+A/K8:2", "K8"]})["potentials"]["potentials"][0]
    assert any(i["code"] == "device" and "K9" in i["fr"] for i in r3["issues"])


def _glb_with_extras(path, extras: dict) -> bytes:
    """The GLB of path with glTF extras on the nodes named in extras ({node name: extras})."""
    import struct
    data = open(path, "rb").read()
    clen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + clen].decode("utf-8").rstrip(" \x00"))
    for n in doc.get("nodes") or []:
        if n.get("name") in extras:
            n["extras"] = extras[n["name"]]
    js = json.dumps(doc).encode("utf-8")
    js += b" " * (-len(js) % 4)
    rest = data[20 + clen:]
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + rest
    return struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body


def test_tag_rules_on_a_property_of_the_glb_objects(store):
    """A rule reads a property of the GLB object (glTF extras, dotted path) instead of its tag (2026-11-12):
    Electric > Equipment when semantique.typeObjet = "Equipement"."""
    from electra_backend import insight3d as I3
    from electra_backend import scene_identify as SI

    rule = {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "equipement",
            "prop": "extras.semantique.typeObjet", "note": "type sémantique"}
    clean = SI.clean_tag_rules({"rules": [rule]})
    assert clean["rules"][0]["prop"] == "semantique.typeObjet"  # "extras." is implicit
    with pytest.raises(ValueError):
        SI.clean_tag_rules({"rules": [{**rule, "domain": "system", "kind": "ignore"}]})  # an object to ignore: by its tag
    # the tags typed with their properties: "tag ; path=value"
    r = AD.tag_rules_test(store, {"tag_rules": {"rules": [rule]},
                                  "names": ["Pompe 12 ; Semantique.TypeObjet=Équipement", "Pompe 13 ; semantique.typeObjet=Rail", "Pompe 14"]})
    got = {x["name"]: x for x in r["results"]}
    assert got["Pompe 12"]["kind"] == "equipment" and got["Pompe 12"]["code"] == "Pompe 12"  # the code: its tag
    assert got["Pompe 12"]["rule"]["prop"] == "semantique.typeObjet" and got["Pompe 12"]["rule"]["prop_value"] == "Équipement"
    assert got["Pompe 12"]["props"] == {"Semantique.TypeObjet": "Équipement"}
    assert got["Pompe 13"]["kind"] != "equipment" and got["Pompe 14"]["kind"] != "equipment"
    # the properties of a GLB: node extras flattened (and those of its mesh)
    data = _glb_with_extras(os.path.join(HERE, "fixtures", "atelier_demo.glb"),
                            {"Sol": {"semantique": {"typeObjet": "Equipement", "tags": ["a", "b"]}, "poids": 12}})
    summary = I3.analyse_glb(data)
    sol = next(n for n in summary["nodes"] if n["name"] == "Sol")
    assert summary["props"] and sol["props"] == {"semantique.typeObjet": "Equipement", "semantique.tags": "a | b", "poids": "12"}
    assert I3.props_of_glb(data)[sol["index"]] == sol["props"]
    # on the model of a project -- also a model analysed before the properties were kept (read again from its GLB)
    pid = import_qet_file(store, FIXTURE)
    old = {**summary, "nodes": [{k: v for k, v in n.items() if k != "props"} for n in summary["nodes"]]}
    old.pop("props")
    store.add_insight_model("atelier.glb", data, old, pid)
    r = AD.tag_rules_test(store, {"project_id": pid, "tag_rules": {"rules": [rule]}})
    got = {x["name"]: x for x in r["results"]}
    assert got["Sol"]["kind"] == "equipment" and got["Sol"]["rule"]["prop_value"] == "Equipement"
    assert "propriété du jumeau numérique semantique.typeObjet" in SI._rule_text(got["Sol"]["rule"])


def test_a_tag_rule_in_error_is_named_as_on_its_card(store):
    """The error names the rule as its card does ("E2" = 2nd Electric rule), not by its rank in the list."""
    from electra_backend import scene_identify as SI

    rules = [{"domain": "system", "kind": "location", "pattern": "LOC"},
             {"domain": "electric", "kind": "equipment", "pattern": "K"},
             {"domain": "electric", "kind": "equipment", "pattern": ""}]
    with pytest.raises(ValueError, match=r"tag rule E2 \(electric\): a pattern"):
        SI.clean_tag_rules({"rules": rules})


def test_a_terminal_is_an_electrical_object_of_its_own(store):
    """Electric > Terminal (borne): recognised by its rules, a part of its terminal strip (not a device)."""
    from electra_backend import scene_identify as SI

    rules = SI.clean_tag_rules({"rules": [{"domain": "electric", "kind": "terminal", "match": "contains", "pattern": "$Terminal",
                                           "prop": "semantique.categorie"}]})
    c = SI.classify_all(["=FUNC+ARM-X1:3"], rules, [{"semantique.categorie": "Electrique $Terminal"}])[0]
    assert c["object"]["kind"] == "terminal" and c["skip"] and not c["component"] and c["object"]["code"] == "=FUNC+ARM-X1:3"


def test_a_rule_combines_conditions_with_and_or_and_parentheses(store):
    """An object rule with several conditions: AND before OR, parentheses (2026-11-12)."""
    from electra_backend import scene_identify as SI

    rule = {"domain": "electric", "kind": "terminal_strip", "match": "contains", "pattern": "$Terminal", "prop": "semantique.categorie", "lp": 1,
            "more": [{"op": "or", "match": "prefix", "pattern": "X", "rp": 1}, {"op": "and", "match": "contains", "pattern": ":"}]}
    rules = SI.clean_tag_rules({"rules": [rule]})
    names = ["A1", "B:2", "X1:3", "X2"]
    props = [{"semantique.categorie": "$Terminal"}, {"semantique.categorie": "$Terminal"}, {}, {}]
    got = {n: (c.get("object") or {}).get("kind") for n, c in zip(names, SI.classify_all(names, rules, props))}
    assert got == {"A1": None, "B:2": "terminal_strip", "X1:3": "terminal_strip", "X2": None}  # (prop OR X…) AND ":"
    # without the parentheses: prop OR (X… AND ":")
    flat = SI.clean_tag_rules({"rules": [{**rule, "lp": 0, "more": [{**rule["more"][0], "rp": 0}, rule["more"][1]]}]})
    got = {n: (c.get("object") or {}).get("kind") for n, c in zip(names, SI.classify_all(names, flat, props))}
    assert got == {"A1": "terminal_strip", "B:2": "terminal_strip", "X1:3": "terminal_strip", "X2": None}
    text = SI._rule_text(SI.classify_all(names, rules, props)[1]["rule"])
    assert text.startswith("(propriété du jumeau numérique semantique.categorie") and "OU commence par « X »)" in text and text.endswith("ET contient « : »")
    with pytest.raises(ValueError, match=r"E1 \(electric\): 1 « \( » not closed"):
        SI.clean_tag_rules({"rules": [{**rule, "more": [{**rule["more"][0], "rp": 0}, rule["more"][1]]}]})
    with pytest.raises(ValueError, match="condition 2: a pattern"):
        SI.clean_tag_rules({"rules": [{**rule, "more": [{"op": "or", "pattern": ""}]}]})


def test_the_code_of_an_object_is_a_property_of_the_digital_twin(store):
    """Code = the value of a Digital Twin property (object rules); without it, the tag."""
    from electra_backend import scene_identify as SI

    rule = {"domain": "electric", "kind": "terminal", "match": "contains", "pattern": "$Terminal", "prop": "semantique.categorie",
            "code": "prop", "code_prop": "extras.semantique.repere"}
    rules = SI.clean_tag_rules({"rules": [rule]})
    assert rules["rules"][0]["code_prop"] == "semantique.repere"
    r = AD.tag_rules_test(store, {"tag_rules": {"rules": [rule]}, "names": [
        "N12 ; semantique.categorie=$Terminal ; Semantique.Repere=X1:4", "N13 ; semantique.categorie=$Terminal"]})
    got = {x["name"]: x for x in r["results"]}
    assert got["N12"]["code"] == "X1:4" and got["N12"]["rule"]["code_value"] == "X1:4" and got["N13"]["code"] == "N13"
    with pytest.raises(ValueError, match="property giving the code is required"):
        SI.clean_tag_rules({"rules": [{**rule, "code_prop": ""}]})
    with pytest.raises(ValueError, match="Electric / Mechanic / Accessory"):  # an object to ignore: by its tag only
        SI.clean_tag_rules({"rules": [{"domain": "system", "kind": "ignore", "pattern": "L", "prop": "a.b"}]})
    # a location / function: also read in a Digital Twin property (user request 2026-11-14)
    loc = SI.clean_tag_rules({"rules": [{"domain": "system", "kind": "location", "match": "regex", "pattern": ".+", "prop": "semantique.localisation",
                                         "code": "prop", "code_prop": "semantique.localisation"}]})["rules"][0]
    assert loc["prop"] == "semantique.localisation" and loc["code_prop"] == "semantique.localisation"


def test_terminals_read_by_a_digital_twin_property_give_their_terminal_strip(store):
    """"+ARMB05-0-15__1262" (IEC: one location designation) with semantique.categorie = $Terminal: a terminal
    by the Electric rule reading the property; its terminal strip B05-0 is deduced from the terminals and
    proposed by the identification, validated once (2026-11-12)."""
    import struct
    from electra_backend import scene_identify as SI
    from electra_backend.insight3d import analyse_glb

    data = open(os.path.join(HERE, "fixtures", "atelier_demo.glb"), "rb").read()
    clen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + clen].decode("utf-8").rstrip(" \x00"))
    for i, nm in ((1, "+ARMB05-0-15__1262"), (7, "+ARMB05-0-16__1263")):
        doc["nodes"][i]["name"] = nm
        doc["nodes"][i]["extras"] = {"semantique": {"categorie": "$Terminal"}}
    js = json.dumps(doc).encode("utf-8")
    js += b" " * (-len(js) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + data[20 + clen:]
    glb = struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body
    pid = import_qet_file(store, FIXTURE)
    store.add_insight_model("armoire.glb", glb, analyse_glb(glb), pid)
    env = AD.create_environment(store, {"code": "B05", "name": "B05", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "terminal", "match": "contains", "pattern": "$Terminal", "prop": "semantique.categorie",
         "strip": r"\+ARM(?P<strip>[A-Z]\d+-\d+)-"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    objs = {o["key"]: o for o in p["objects"]}
    assert objs["object:1"]["kind"] == "terminal" and objs["object:1"]["strip"] == "B05-0"
    assert not any(i["code"].startswith("+ARMB05-0-1") for i in p["items"])  # no longer read as locations
    strip = objs["strip:B05-0"]
    assert strip["kind"] == "terminal_strip" and strip["code"] == "B05-0" and strip["deduced"] and strip["status"] == "new"
    assert [t["name"] for t in strip["terminals"]] == ["+ARMB05-0-15__1262", "+ARMB05-0-16__1263"]
    assert "déduit de ses 2 borne(s)" in strip["justification"]
    SI.apply(store, pid, {"keys": ["strip:B05-0"]})
    assert {o["key"]: o for o in SI.identify(store, pid)["objects"]}["strip:B05-0"]["status"] == "validated"
    with pytest.raises(ValueError, match="for the Terminal rules"):
        SI.clean_tag_rules({"rules": [{"domain": "electric", "kind": "equipment", "pattern": "K", "strip": "X"}]})


def test_a_digital_twin_property_rule_also_sees_a_tag_read_by_a_system_rule(store):
    """"+ARMB05-0-15__1262" is read "+ARMB" by a System location rule; its property semantique.categorie =
    $Terminal makes it a terminal of the strip B05-0 all the same (user report 2026-11-12)."""
    from electra_backend import scene_identify as SI

    rules = SI.clean_tag_rules({"rules": [
        {"domain": "system", "kind": "ignore", "match": "prefix", "pattern": "+ARMZ"},
        {"domain": "system", "kind": "location", "match": "regex", "pattern": r"(?<=\+)[^\d]+"},
        {"domain": "electric", "kind": "terminal", "match": "contains", "pattern": "$Terminal", "prop": "semantique.categorie",
         "strip": r"\+ARM(?P<strip>[A-Z]\d+-\d+)-"}]})
    names = ["+ARMB05-0-15__1262", "+ARMB05", "+ARMZ1-0-1"]
    props = [{"semantique.categorie": "$Terminal"}, {}, {"semantique.categorie": "$Terminal"}]
    t, cab, ign = SI.classify_all(names, rules, props)
    assert t["object"]["kind"] == "terminal" and t["object"]["strip"] == "B05-0"
    assert t["context"]["kind"] == "location"  # its System reading kept as context
    assert cab["kind"] == "location" and not cab.get("object")
    assert ign.get("skip") and not ign.get("object")  # ignored by a System rule: stays ignored


def test_the_objects_are_classified_first_the_functions_and_locations_last(store):
    """User request 2026-12-05: the object rules first, on every object -- a tag the System reading takes for a location
    ("+RAIL1": an IEC location, no product part) is the object an object rule recognises, assigned to that location;
    only what no object rule recognises is a location / function itself; a tag a System rule ignores stays ignored."""
    from electra_backend import scene_identify as SI

    rules = SI.clean_tag_rules({"rules": [
        {"domain": "mechanic", "kind": "rail", "match": "regex", "pattern": r"^\+RAIL\d+$"},
        {"domain": "system", "kind": "ignore", "match": "prefix", "pattern": "+RAILX"}]})
    rail, loc, ign = SI.classify_all(["+RAIL1", "+ARM16", "+RAILX2"], rules)
    assert rail["object"]["kind"] == "rail" and rail["context"]["kind"] == "location" and rail["context"]["explicit"]["+"] == "+RAIL1"
    assert loc["kind"] == "location" and not loc.get("object")  # no object rule: the location itself
    assert ign.get("skip") and not ign.get("object")


def test_the_electric_rules_apply_after_the_mechanic_and_accessory_rules(store):
    """User rule 2026-11-14: a broad Electric rule ("Component" -> equipment) no longer takes a cable duct that a
    Mechanic rule recognises: Mechanic, Accessory, then Electric last."""
    from electra_backend import scene_identify as SI

    rules = SI.clean_tag_rules({"rules": [
        {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "Component", "prop": "semantique.famille"},
        {"domain": "mechanic", "kind": "duct", "match": "contains", "pattern": "GOULOTTE", "prop": "semantique.descriptionMateriel"},
        {"domain": "accessory", "kind": "accessory", "match": "contains", "pattern": "BUTEE", "prop": "semantique.descriptionMateriel"}]})
    props = [{"semantique.famille": "Component", "semantique.descriptionMateriel": "GOULOTTE 60X80"},
             {"semantique.famille": "Component", "semantique.descriptionMateriel": "BUTEE D'ARRET"},
             {"semantique.famille": "Component", "semantique.descriptionMateriel": "PEIGNE DE RACCORDEMENT"}]
    got = SI.classify_all(["G03__22", "B1__4", "XR02"], rules, props)
    assert [c["object"]["kind"] for c in got] == ["duct", "accessory", "equipment"]


def test_a_rule_gives_the_description_of_its_objects(store):
    """User request 2026-11-16: a rule has a Description, on the same principle as the Code (none, the tag, a Digital
    Twin property); it is shown on the tiles of EtapX Model."""
    from electra_backend import scene_identify as SI

    rules = SI.clean_tag_rules({"rules": [
        {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "Component", "prop": "semantique.famille",
         "desc": "prop", "desc_prop": "extras.semantique.descriptionMateriel"},
        {"domain": "mechanic", "kind": "rail", "match": "prefix", "pattern": "RAIL", "desc": "tag"},
        {"domain": "system", "kind": "location", "match": "regex", "pattern": ".+", "prop": "semantique.localisation",
         "desc": "prop", "desc_prop": "semantique.libelleLocalisation"}]})
    by = {r["domain"]: r for r in rules["rules"]}
    assert by["electric"]["desc_prop"] == "semantique.descriptionMateriel" and by["mechanic"]["desc"] == "tag"
    with pytest.raises(ValueError, match="property giving the description"):
        SI.clean_tag_rules({"rules": [{"domain": "electric", "kind": "equipment", "pattern": "K", "desc": "prop"}]})
    got = SI.classify_all(["XR02", "RAIL_DIN_1", "Armoire"], rules,
                          [{"semantique.famille": "Component", "semantique.descriptionMateriel": "PEIGNE DE RACCORDEMENT"}, None,
                           {"semantique.localisation": "ARM", "semantique.libelleLocalisation": "Armoire principale"}])
    assert got[0]["object"]["description"] == "PEIGNE DE RACCORDEMENT"
    assert got[1]["object"]["description"] == "RAIL_DIN_1"
    assert got[2]["kind"] == "location" and got[2]["description"] == "Armoire principale"


def test_the_environment_says_which_projects_have_a_3d_model_and_a_synchronised_one(store):
    """The rule tester lists the projects with a 3D model, "Propose rules" those with a synchronised one,
    whatever the type of the project (not only installation engineering)."""
    import time as _t

    from electra_backend import raw_sync as RS
    from electra_backend.insight3d import analyse_glb

    env = AD.create_environment(store, {"code": "SOREL", "name": "Sorel"})
    with_model, synced, bare = (import_qet_file(store, FIXTURE) for _ in range(3))
    for pid in (with_model, synced, bare):
        AD.place_project(store, pid, {"env_id": env["id"]})
    data = open(os.path.join(HERE, "fixtures", "atelier_demo.glb"), "rb").read()
    store.add_insight_model("a.glb", data, analyse_glb(data), with_model)
    m = store.add_insight_model("b.glb", data, analyse_glb(data), synced)
    RS.ensure_schema(store.conn)
    store.conn.execute("INSERT INTO model_syncs(model_id, source_id, options_json, stats_json, applied_at) VALUES (?,?,?,?,?)",
                       (m["id"], "src_1", "{}", "{}", _t.time()))
    got = {p["id"]: (p["models"], p["synced"]) for p in AD.get_environment(store, env["id"])["project_list"]}
    assert got == {with_model: (1, False), synced: (1, True), bare: (0, False)}
