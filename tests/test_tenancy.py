"""Organisations (tenancy.py): each organisation has its own database, every request is signed in,
a user of organisation A never reaches the data of organisation B."""

import http.cookiejar
import json
import urllib.error
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.tenancy import Platform


@pytest.fixture
def platform_server(tmp_path):
    platform = Platform(str(tmp_path / "etapx-platform.sqlite"), legacy_db=str(tmp_path / "electra.sqlite"))
    httpd = serve(None, port=0, platform=platform)
    yield httpd, platform
    httpd.shutdown()


def client(httpd):
    host, port = httpd.server_address[0], httpd.server_address[1]
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(method, path, body=None, headers=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"http://{host}:{port}{path}", data=data, method=method,
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with opener.open(req) as resp:
                raw = resp.read()
                return resp.status, json.loads(raw) if raw[:1] in (b"{", b"[") else raw
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            return exc.code, json.loads(raw) if raw[:1] == b"{" else raw
    return call


def _setup(httpd):
    admin = client(httpd)
    st, out = admin("POST", "/auth/setup", {"name": "Admin", "email": "admin@etap.com", "password": "secret-123"})
    assert st == 200 and out["me"]["org"]["code"] == "ETAP" and out["me"]["user"]["platform_admin"]
    return admin


def test_nothing_without_a_session(platform_server):
    httpd, _ = platform_server
    anon = client(httpd)
    assert anon("GET", "/projects")[0] == 401
    assert anon("GET", "/manage/dashboard")[0] == 401
    st, out = anon("GET", "/auth/status")
    assert st == 200 and out["setup_needed"] is True
    assert anon("GET", "/app.js")[0] == 200  # code, no data
    _setup(httpd)
    st, out = anon("POST", "/auth/setup", {"name": "X", "email": "x@x.com", "password": "secret-123"})
    assert st == 403  # the first account is created once only


def test_an_organisation_never_sees_another_ones_data(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    st, out = admin("POST", "/projects", {"new": {"title": "Projet ETAP"}})
    etap_pid = out["project_id"]
    st, out = admin("POST", "/platform/orgs", {"code": "ACME", "name": "Acme"})
    acme = out["org"]["id"]
    st, out = admin("POST", "/platform/users", {"email": "bob@acme.com", "name": "Bob", "password": "bob-secret-1",
                                                "memberships": [{"org_id": acme, "role": "admin"}]})
    assert st == 200
    bob = client(httpd)
    assert bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "wrong-pass"})[0] == 401
    st, out = bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    assert st == 200 and out["me"]["org"]["code"] == "ACME"
    assert bob("GET", "/projects")[1]["projects"] == []
    assert bob("GET", f"/projects/{etap_pid}")[0] == 404          # not « forbidden »: it does not exist here
    assert bob("GET", f"/manage/projects/{etap_pid}")[0] == 404
    etap = admin("GET", "/auth/me")[1]["me"]["org"]["id"]
    assert bob("POST", "/auth/switch", {"org_id": etap})[0] == 403
    assert bob("GET", "/platform/orgs")[0] == 403
    bob("POST", "/projects", {"new": {"title": "Projet ACME"}})
    assert [p["title"] for p in admin("GET", "/projects")[1]["projects"]] == ["Projet ETAP"]
    assert [p["title"] for p in bob("GET", "/projects")[1]["projects"]] == ["Projet ACME"]


def test_switch_suspend_logout(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    me = admin("GET", "/auth/me")[1]["me"]
    acme = admin("POST", "/platform/orgs", {"code": "ACME", "name": "Acme"})[1]["org"]["id"]
    admin("POST", f"/platform/users/{me['user']['id']}", {"memberships": [{"org_id": me["org"]["id"], "role": "admin"},
                                                                          {"org_id": acme, "role": "member"}]})
    st, out = admin("POST", "/auth/switch", {"org_id": acme})
    assert st == 200 and out["me"]["org"]["code"] == "ACME" and len(out["me"]["orgs"]) == 2
    assert admin("GET", "/projects")[1]["projects"] == []
    # a request from another site is refused (the session cookie alone is not enough)
    assert admin("POST", "/projects", {"new": {"title": "x"}}, {"Origin": "http://evil.example"})[0] == 403
    admin("POST", "/auth/switch", {"org_id": me["org"]["id"]})
    admin("POST", f"/platform/orgs/{acme}", {"status": "suspended"})
    assert admin("POST", "/auth/switch", {"org_id": acme})[0] == 403
    assert admin("POST", "/auth/logout", {})[0] == 200
    assert admin("GET", "/projects")[0] == 401


def test_the_last_platform_admin_stays(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    uid = admin("GET", "/auth/me")[1]["me"]["user"]["id"]
    st, out = admin("POST", f"/platform/users/{uid}", {"platform_admin": False})
    assert st == 400


# ---- step 2: rights applied by the server, shares with other organisations -------------------------

def _org_with_bob(admin, code="ACME", role="admin"):
    org = admin("POST", "/platform/orgs", {"code": code, "name": code.title()})[1]["org"]["id"]
    admin("POST", "/platform/users", {"email": f"bob@{code.lower()}.com", "name": "Bob", "password": "bob-secret-1",
                                      "memberships": [{"org_id": org, "role": role}]})
    return org


def test_rights_of_a_member_come_from_its_etapx_admin_roles(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    etap = admin("GET", "/auth/me")[1]["me"]["org"]["id"]
    admin("POST", "/platform/users", {"email": "eve@etap.com", "name": "Eve", "password": "eve-secret-1",
                                      "memberships": [{"org_id": etap, "role": "member"}]})
    eve = client(httpd)
    st, out = eve("POST", "/auth/login", {"email": "eve@etap.com", "password": "eve-secret-1"})
    assert out["me"]["rights"]["admin"] == "none" and out["me"]["rights"]["design"] == "write"  # default: engineer
    assert eve("GET", "/admin/overview")[0] == 403
    assert eve("GET", "/projects")[0] == 200
    # an EtapX Admin account with the role « viewer » in an environment: read only
    env = admin("POST", "/admin/environments", {"code": "MAIN", "name": "Main", "kind": "internal"})[1]["environment"]["id"]
    admin("POST", "/admin/users", {"email": "eve@etap.com", "name": "Eve", "memberships": [{"env_id": env, "role": "viewer"}]})
    assert eve("GET", "/projects")[0] == 200
    assert eve("POST", "/projects", {"new": {"title": "x"}})[0] == 403
    assert eve("GET", "/auth/me")[1]["me"]["rights"]["design"] == "read"


def test_the_author_is_the_signed_in_account(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    st, out = admin("POST", "/annotations", {"project_id": pid, "target": f"project:{pid}", "title": "t", "body": "b",
                                             "author": {"name": "Someone else", "email": "fake@x.com"}})
    assert st == 200, out
    assert "admin@etap.com" in json.dumps(out["annotation"]) and "fake@x.com" not in json.dumps(out["annotation"])


def test_a_project_shared_with_another_organisation(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    shared = admin("POST", "/projects", {"new": {"title": "Partagé"}})[1]["project_id"]
    secret = admin("POST", "/projects", {"new": {"title": "Secret"}})[1]["project_id"]
    _org_with_bob(admin)
    st, out = admin("POST", "/shares", {"project_id": shared, "email": "bob@acme.com", "role": "commenter"})
    assert st == 200 and out["share"]["role"] == "commenter", out
    sid = out["share"]["id"]
    assert admin("POST", "/shares", {"project_id": shared, "email": "admin@etap.com"})[0] == 400  # a member, not a guest
    bob = client(httpd)
    me = bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})[1]["me"]
    assert [s["project_title"] for s in me["shared"]] == ["Partagé"]
    st, out = bob("POST", "/auth/guest", {"share_id": sid})
    assert st == 200 and out["me"]["guest"]["project_id"] == shared and out["me"]["org"]["code"] == "ETAP"
    assert [p["title"] for p in bob("GET", "/projects")[1]["projects"]] == ["Partagé"]
    assert bob("GET", f"/projects/{shared}")[0] == 200
    for url in (f"/projects/{secret}", f"/manage/projects/{secret}", f"/projects/{secret}/history", "/admin/overview",
                "/manage/templates", "/shares", "/parts", "/assistant/dashboard"):
        assert bob("GET", url)[0] == 404, url
    assert [p["title"] for p in bob("GET", "/manage/dashboard")[1]["projects"]] == ["Partagé"]
    assert bob("POST", f"/projects/{shared}/tools/add_folio", {"params": {}})[0] == 403    # commenter: no schematic edit
    st, out = bob("POST", "/annotations", {"project_id": shared, "target": f"project:{shared}", "title": "Question", "body": "?",
                                           "author": {"name": "Bob", "email": "bob@acme.com"}})
    assert st == 200 and "invité" in json.dumps(out["annotation"], ensure_ascii=False)
    assert bob("POST", "/annotations", {"project_id": secret, "target": f"project:{secret}", "title": "x", "body": "x"})[0] == 404
    # back home, then revoked: the share is gone
    assert bob("POST", "/auth/leave", {})[1]["me"]["org"]["code"] == "ACME"
    bob("POST", "/auth/guest", {"share_id": sid})
    admin("DELETE", f"/shares/{sid}")
    assert bob("GET", "/projects")[0] == 401
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    assert bob("POST", "/auth/guest", {"share_id": sid})[0] == 404


def test_sharing_can_be_forbidden_for_an_organisation(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    etap = admin("GET", "/auth/me")[1]["me"]["org"]["id"]
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    _org_with_bob(admin)
    admin("POST", f"/platform/orgs/{etap}", {"share_out": False})
    assert admin("POST", "/shares", {"project_id": pid, "email": "bob@acme.com"})[0] == 403


# ---- step 2 (continued): environments, receiving policy, shares of a deleted project ---------------

def test_a_member_only_sees_the_projects_of_its_environments(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    etap = admin("GET", "/auth/me")[1]["me"]["org"]["id"]
    env_a = admin("POST", "/admin/environments", {"code": "ENV-A", "name": "A", "kind": "internal"})[1]["environment"]["id"]
    env_b = admin("POST", "/admin/environments", {"code": "ENV-B", "name": "B", "kind": "internal"})[1]["environment"]["id"]
    pa = admin("POST", "/projects", {"new": {"title": "In A"}})[1]["project_id"]
    pb = admin("POST", "/projects", {"new": {"title": "In B"}})[1]["project_id"]
    admin("POST", f"/admin/projects/{pa}", {"env_id": env_a})
    admin("POST", f"/admin/projects/{pb}", {"env_id": env_b})
    admin("POST", "/platform/users", {"email": "eve@etap.com", "name": "Eve", "password": "eve-secret-1",
                                      "memberships": [{"org_id": etap, "role": "member"}]})
    admin("POST", "/admin/users", {"email": "eve@etap.com", "name": "Eve", "memberships": [{"env_id": env_a, "role": "engineer"}]})
    eve = client(httpd)
    eve("POST", "/auth/login", {"email": "eve@etap.com", "password": "eve-secret-1"})
    titles = [p["title"] for p in eve("GET", "/projects")[1]["projects"]]
    assert "In A" in titles and "In B" not in titles
    assert eve("GET", f"/projects/{pa}")[0] == 200
    assert eve("GET", f"/projects/{pb}")[0] == 404
    assert eve("GET", f"/manage/projects/{pb}")[0] == 404
    assert "In B" not in json.dumps(eve("GET", "/manage/dashboard")[1], ensure_ascii=False)
    # the admin of the organisation sees everything
    assert {"In A", "In B"} <= {p["title"] for p in admin("GET", "/projects")[1]["projects"]}


def test_an_organisation_can_refuse_shared_projects(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    acme = _org_with_bob(admin)
    sid = admin("POST", "/shares", {"project_id": pid, "email": "bob@acme.com"})[1]["share"]["id"]
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    assert bob("POST", "/auth/guest", {"share_id": sid})[0] == 200
    admin("POST", f"/platform/orgs/{acme}", {"share_in": False})
    assert bob("GET", "/projects")[0] == 401                    # the guest session ended
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    assert bob("POST", "/auth/guest", {"share_id": sid})[0] in (403, 404)
    pid2 = admin("POST", "/projects", {"new": {"title": "P2"}})[1]["project_id"]
    assert admin("POST", "/shares", {"project_id": pid2, "email": "bob@acme.com"})[0] == 403


def test_deleting_a_project_revokes_its_shares(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    _org_with_bob(admin)
    sid = admin("POST", "/shares", {"project_id": pid, "email": "bob@acme.com"})[1]["share"]["id"]
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    assert bob("POST", "/auth/guest", {"share_id": sid})[0] == 200
    assert admin("DELETE", f"/projects/{pid}")[0] == 200          # archived: the guest no longer sees it
    assert bob("GET", "/projects")[1]["projects"] == []
    assert admin("DELETE", f"/projects/{pid}?permanent=1")[0] == 200
    assert all(s["id"] != sid for s in admin("GET", "/shares")[1].get("shares", []))
    assert bob("GET", "/projects")[0] == 401


def test_shared_projects_are_listed_and_opened_from_my_own_session(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    shared = admin("POST", "/projects", {"new": {"title": "Partagé"}})[1]["project_id"]
    secret = admin("POST", "/projects", {"new": {"title": "Secret"}})[1]["project_id"]
    _org_with_bob(admin)
    admin("POST", "/shares", {"project_id": shared, "email": "bob@acme.com", "role": "commenter"})
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    mine = bob("POST", "/projects", {"new": {"title": "Projet ACME"}})[1]["project_id"]
    rows = bob("GET", "/projects")[1]["projects"]
    assert {p["title"] for p in rows} == {"Projet ACME", "Partagé"}
    tag = next(p for p in rows if p["id"] == shared)["shared"]
    assert tag["org"]["code"] == "ETAP" and tag["role"] == "commenter"
    assert "shared" not in next(p for p in rows if p["id"] == mine)
    dash = bob("GET", "/manage/dashboard")[1]["projects"]
    assert {p["title"] for p in dash} == {"Projet ACME", "Partagé"}
    # opened without leaving my organisation: served by ETAP's database, with the share's role
    assert bob("GET", f"/projects/{shared}")[0] == 200
    assert bob("GET", f"/manage/projects/{shared}")[0] == 200
    assert bob("GET", f"/projects/{secret}")[0] == 404
    assert bob("POST", f"/projects/{shared}/tools/add_folio", {"params": {}})[0] == 403
    st, out = bob("POST", "/annotations", {"project_id": shared, "target": f"project:{shared}", "title": "Q", "body": "?",
                                           "author": {"name": "x", "email": "x@x.com"}})
    assert st == 200 and "Acme, invité" in json.dumps(out["annotation"], ensure_ascii=False)
    an = out["annotation"]["id"]
    assert bob("GET", f"/annotations/{an}")[0] == 200
    assert bob("GET", "/auth/me")[1]["me"]["org"]["code"] == "ACME"   # still at home
    assert bob("GET", f"/projects/{mine}")[0] == 200
    # the owner sees the guest's comment, not Bob's own project
    assert {p["title"] for p in admin("GET", "/projects")[1]["projects"]} == {"Partagé", "Secret"}
    # EtapX Schematic: read only below « editor »; the AI assistant works on the shared project (in its organisation)
    assert bob("GET", f"/projects/{shared}")[1]["access"] == "read"
    assert bob("GET", f"/projects/{mine}")[1]["access"] == "write"
    st, out = bob("POST", "/assistant/sessions", {"project_id": shared})
    sid_ = out["session"]["id"]
    assert st == 200 and bob("GET", f"/assistant/sessions/{sid_}")[0] == 200
    st, out = bob("POST", f"/assistant/sessions/{sid_}/messages", {"text": "liste les projets", "lang": "fr"})
    assert st == 200 and "Secret" not in json.dumps(out, ensure_ascii=False), out


# ---- invitations by e-mail, notifications, the AI assistant of a guest --------------------------------

def test_an_invitation_by_email_creates_the_guest_account(platform_server):
    httpd, platform = platform_server
    admin = _setup(httpd)
    pid = admin("POST", "/projects", {"new": {"title": "Invité"}})[1]["project_id"]
    admin("POST", "/projects", {"new": {"title": "Secret"}})
    st, out = admin("POST", "/shares", {"project_id": pid, "email": "Carla@Ext.com", "role": "commenter"})
    assert st == 200 and out["share"]["status"] == "pending" and "/login.html?invite=" in out["share"]["invite_url"], out
    assert out["share"]["mailed"] is False and "invite_token" not in out["share"]
    assert admin("POST", "/shares", {"project_id": pid, "email": "carla@ext.com"})[0] == 400  # already invited
    token = out["share"]["invite_url"].split("invite=")[1]
    anon = client(httpd)
    st, info = anon("GET", f"/auth/invite?token={token}")
    assert st == 200 and info["invite"]["email"] == "carla@ext.com" and info["invite"]["has_account"] is False
    # a new link: the old one stops working
    new = admin("POST", f"/shares/{out['share']['id']}/resend")[1]["share"]["invite_url"].split("invite=")[1]
    assert anon("GET", f"/auth/invite?token={token}")[0] == 404
    assert anon("POST", "/auth/invite", {"token": new, "name": "Carla", "password": "short"})[0] == 400
    st, out = anon("POST", "/auth/invite", {"token": new, "name": "Carla", "password": "carla-secret-1"})
    assert st == 200 and out["me"]["guest"]["project_id"] == pid and out["me"]["orgs"] == []
    assert [p["title"] for p in anon("GET", "/projects")[1]["projects"]] == ["Invité"]
    assert anon("POST", "/auth/invite", {"token": new, "password": "carla-secret-1"})[0] == 404  # used once
    # later: a plain sign-in brings it back to its shared project
    carla = client(httpd)
    st, out = carla("POST", "/auth/login", {"email": "carla@ext.com", "password": "carla-secret-1"})
    assert st == 200 and out["me"]["guest"]["project_id"] == pid
    assert admin("GET", f"/shares?project_id={pid}")[1]["shares"][0]["status"] == "active"


def test_an_invitation_waits_for_an_account_created_later(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    admin("POST", "/shares", {"project_id": pid, "email": "bob@acme.com", "role": "viewer"})
    _org_with_bob(admin)  # the platform creates Bob's account: the invitation becomes his share
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    assert [p["title"] for p in bob("GET", "/projects")[1]["projects"]] == ["P"]


def test_a_new_share_is_notified_once(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    _org_with_bob(admin)
    sid = admin("POST", "/shares", {"project_id": pid, "email": "bob@acme.com"})[1]["share"]["id"]
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    fresh = [x for x in bob("GET", "/auth/shares")[1]["shared"] if x["new"]]
    assert [x["id"] for x in fresh] == [sid]
    bob("POST", "/auth/shares/seen", {"ids": [sid]})
    assert not any(x["new"] for x in bob("GET", "/auth/shares")[1]["shared"])
    assert client(httpd)("GET", "/auth/shares")[0] == 401


def test_the_assistant_of_a_guest_stays_on_the_shared_project(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    shared = admin("POST", "/projects", {"new": {"title": "Partagé"}})[1]["project_id"]
    secret = admin("POST", "/projects", {"new": {"title": "Secret"}})[1]["project_id"]
    _org_with_bob(admin)
    admin("POST", "/shares", {"project_id": shared, "email": "bob@acme.com", "role": "commenter"})
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    st, out = bob("POST", "/assistant/sessions", {"project_id": shared})
    assert st == 200, out
    assert bob("POST", "/assistant/sessions", {"project_id": secret})[0] == 404
    # the tools themselves (agent.py), as the guest scope sets them
    from electra_backend.assistant import agent as AG
    from electra_backend.pipeline import CommandPipeline
    from electra_backend.store import Store

    st_ = Store(":memory:")
    turn = {"steps": [], "proposals": [], "committed": [], "project_id": None, "open_proposals": []}
    ex = AG.ToolExecutor(CommandPipeline(st_), st_, {"id": "chat_x", "project_id": "proj_a"}, "t", turn)
    old = AG.SCOPE_HOOK
    AG.SCOPE_HOOK = lambda: {"projects": {"proj_a"}, "rank": 2, "role": "commenter"}
    try:
        assert ex("create_project", {"title": "x"})["errors"][0]["code"] == "FORBIDDEN"
        assert ex("get_portfolio", {})["errors"][0]["code"] == "FORBIDDEN"
        assert ex("open_project", {"project_id": "proj_b"})["errors"][0]["code"] == "NOT_FOUND"
        assert ex("propose_management_changes", {"actions": []})["errors"][0]["code"] == "FORBIDDEN"   # contributor
        mut = next(n for n, t in AG.catalog.TOOLS.items() if t.kind == "mutation")
        assert ex(mut, {})["errors"][0]["code"] == "FORBIDDEN"                                         # editor
    finally:
        AG.SCOPE_HOOK = old


def test_lifecycle_states_of_shared_projects(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    lc = next(l["id"] for l in admin("GET", "/lifecycles")[1]["lifecycles"] if "Projet" in l["name"])
    admin("POST", "/lifecycles/assign", {"object_type": "project", "lifecycle_id": lc})
    pid = admin("POST", "/projects", {"new": {"title": "P"}})[1]["project_id"]
    _org_with_bob(admin)
    admin("POST", "/shares", {"project_id": pid, "email": "bob@acme.com"})
    bob = client(httpd)
    bob("POST", "/auth/login", {"email": "bob@acme.com", "password": "bob-secret-1"})
    states = bob("POST", "/lifecycles/states", {"refs": [f"project:{pid}"]})[1]["states"]
    assert f"project:{pid}" in states


def test_a_project_shows_who_it_is_shared_with(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    parent = admin("POST", "/projects", {"new": {"title": "Parent"}})[1]["project_id"]
    child = admin("POST", "/projects", {"new": {"title": "Enfant"}})[1]["project_id"]
    admin("POST", f"/manage/projects/{child}/meta", {"parent_id": parent})
    _org_with_bob(admin)
    admin("POST", "/shares", {"project_id": parent, "email": "bob@acme.com", "role": "viewer", "include_subprojects": True})
    admin("POST", "/shares", {"project_id": child, "email": "eve@ext.com", "role": "editor"})
    out = admin("GET", f"/shares?project_id={child}&effective=1")[1]["shares"]
    by = {s["grantee"]["email"]: s for s in out}
    assert set(by) == {"bob@acme.com", "eve@ext.com"}
    assert by["bob@acme.com"]["inherited_from"]["id"] == parent and by["bob@acme.com"]["grantee"]["org"]["code"] == "ACME"
    assert by["eve@ext.com"]["status"] == "pending" and by["eve@ext.com"]["grantee"]["org"] is None
    rows = {p["id"]: p for p in admin("GET", "/manage/dashboard")[1]["projects"]}
    assert rows[parent]["shares_out"] == {"people": 1, "orgs": ["ACME"], "external": False}
    assert rows[child]["shares_out"]["people"] == 2 and rows[child]["shares_out"]["external"] is True


# ---- self-service: sign-up with a trial, members invited by their organisation (user request 2026-12-11) ----
def test_sign_up_is_closed_until_a_platform_admin_opens_it(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    anon = client(httpd)
    assert anon("GET", "/auth/status")[1]["signup_enabled"] is False
    body = {"org_name": "Acme Industrie", "name": "Claire", "email": "claire@acme.com", "password": "claire-pass-1"}
    st, out = anon("POST", "/auth/signup", body)
    assert st == 403
    assert client(httpd)("POST", "/platform/settings", {"signup_enabled": True})[0] == 401  # not signed in
    st, out = admin("POST", "/platform/settings", {"signup_enabled": True, "trial_days": 30})
    assert st == 200 and out["settings"]["signup_enabled"] and out["settings"]["trial_days"] == 30
    assert anon("GET", "/auth/status")[1]["signup_enabled"] is True
    st, out = anon("POST", "/auth/signup", body)
    assert st == 200
    me = out["me"]
    assert me["org"]["code"] == "ACME-INDUSTRIE" and me["role"] == "admin" and not me["user"]["platform_admin"]
    assert me["org"]["plan"] == "trial" and me["org"]["trial_days_left"] == 30 and not me["org"]["read_only"]
    assert anon("GET", "/projects")[1]["projects"] == []          # its own, empty database
    assert anon("GET", "/platform/orgs")[0] == 403                 # not a platform administrator
    # the same e-mail cannot sign up twice; a second « Acme Industrie » gets its own code
    assert client(httpd)("POST", "/auth/signup", body)[0] == 400
    st, out = client(httpd)("POST", "/auth/signup", dict(body, email="other@acme.com"))
    assert st == 200 and out["me"]["org"]["code"] == "ACME-INDUSTRIE-2"


def test_an_org_admin_invites_a_colleague_who_joins(platform_server):
    httpd, platform = platform_server
    admin = _setup(httpd)
    admin("POST", "/platform/settings", {"signup_enabled": True})
    claire = client(httpd)
    claire("POST", "/auth/signup", {"org_name": "Acme", "name": "Claire", "email": "claire@acme.com", "password": "claire-pass-1"})
    st, out = claire("POST", "/org/members/invite", {"email": "marc@acme.com", "role": "member"})
    assert st == 200 and out["invite"]["status"] == "pending" and "?join=" in out["invite_url"] and out["mailed"] is False
    link_token = out["invite_url"].split("join=")[1]
    st, out = claire("GET", "/org/members")
    assert [m["email"] for m in out["members"]] == ["claire@acme.com"] and [i["email"] for i in out["invites"]] == ["marc@acme.com"]
    marc = client(httpd)
    st, out = marc("GET", f"/auth/join?token={link_token}")
    assert st == 200 and out["join"]["org"]["name"] == "Acme" and out["join"]["has_account"] is False
    assert marc("POST", "/auth/join", {"token": link_token, "name": "", "password": "marc-pass-12"})[0] == 400  # a name
    st, out = marc("POST", "/auth/join", {"token": link_token, "name": "Marc", "password": "marc-pass-12"})
    assert st == 200 and out["me"]["org"]["name"] == "Acme" and out["me"]["role"] == "member"
    assert marc("POST", "/auth/join", {"token": link_token, "name": "Marc", "password": "marc-pass-12"})[0] == 404  # used once
    # a member sees the list but cannot invite; the admin changes roles, never leaving the organisation without admin
    assert marc("GET", "/org/members")[0] == 200
    assert marc("POST", "/org/members/invite", {"email": "x@acme.com"})[0] == 403
    members = {m["email"]: m for m in claire("GET", "/org/members")[1]["members"]}
    assert claire("POST", f"/org/members/{members['claire@acme.com']['id']}", {"role": "member"})[0] == 400
    assert claire("POST", f"/org/members/{members['marc@acme.com']['id']}", {"role": "admin"})[1]["member"]["role"] == "admin"
    assert claire("DELETE", f"/org/members/{members['marc@acme.com']['id']}")[0] == 200
    assert marc("GET", "/projects")[0] == 401                       # its session in Acme ended
    # an existing account is added at once; an invitation can be revoked
    st, out = claire("POST", "/org/members/invite", {"email": "admin@etap.com", "role": "member"})
    assert st == 200 and out["added"]["email"] == "admin@etap.com"
    st, out = claire("POST", "/org/members/invite", {"email": "zoe@acme.com"})
    assert claire("DELETE", f"/org/invites/{out['invite']['id']}")[0] == 200
    assert client(httpd)("GET", "/auth/join?token=" + out["invite_url"].split("join=")[1])[0] == 404


def test_an_ended_trial_is_read_only_until_extended(platform_server):
    httpd, platform = platform_server
    admin = _setup(httpd)
    admin("POST", "/platform/settings", {"signup_enabled": True})
    claire = client(httpd)
    st, out = claire("POST", "/auth/signup", {"org_name": "Acme", "name": "Claire", "email": "claire@acme.com", "password": "claire-pass-1"})
    org = out["me"]["org"]["id"]
    st, out = claire("POST", "/projects", {"new": {"title": "Essai"}})
    assert st == 200
    with platform._lock:  # the trial ended yesterday
        platform.conn.execute("UPDATE platform_orgs SET trial_ends=? WHERE id=?", (__import__("time").time() - 86400, org))
        platform.conn.commit()
    me = claire("GET", "/auth/me")[1]["me"]
    assert me["org"]["read_only"] is True and me["org"]["trial_days_left"] == 0
    assert len(claire("GET", "/projects")[1]["projects"]) == 1          # still readable
    st, out = claire("POST", "/projects", {"new": {"title": "Encore"}})
    assert st == 403 and out["errors"][0]["code"] == "TRIAL_EXPIRED"
    # the platform administrator extends it, or marks the organisation subscribed
    st, out = admin("POST", f"/platform/orgs/{org}", {"trial_days": 15})
    assert st == 200 and out["org"]["plan"] == "trial" and out["org"]["trial_days_left"] == 15
    assert claire("POST", "/projects", {"new": {"title": "Encore"}})[0] == 200
    st, out = admin("POST", f"/platform/orgs/{org}", {"plan": "subscribed"})
    assert out["org"]["plan"] == "subscribed" and out["org"]["read_only"] is False
