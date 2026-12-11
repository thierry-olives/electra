"""Collaborative space (feedback.py): requests / bugs from every organisation, public or private, votes
(taken back at will), a lifecycle moved by the platform administrators, the origin of every request."""

from tests.test_tenancy import _setup, client, platform_server  # noqa: F401 (fixture)


def _acme_user(admin, httpd, email="bob@acme.com", name="Bob"):
    st, out = admin("POST", "/platform/orgs", {"code": "ACME", "name": "Acme"}) if not hasattr(_acme_user, "org") else (200, None)
    if out:
        _acme_user.org = out["org"]["id"]
    st, out = admin("POST", "/platform/users", {"email": email, "name": name, "password": "bob-secret-1",
                                                "memberships": [{"org_id": _acme_user.org, "role": "member"}]})
    assert st == 200, out
    c = client(httpd)
    assert c("POST", "/auth/login", {"email": email, "password": "bob-secret-1"})[0] == 200
    return c


def test_requests_votes_visibility_and_lifecycle(platform_server):
    httpd, platform = platform_server
    if hasattr(_acme_user, "org"):
        del _acme_user.org
    admin = _setup(httpd)
    bob = _acme_user(admin, httpd)
    eve = _acme_user(admin, httpd, "eve@acme.com", "Eve")
    anon = client(httpd)
    assert anon("GET", "/feedback")[0] == 401

    st, meta = bob("GET", "/feedback/meta")
    assert st == 200 and meta["admin"] is False and meta["origin"]["org_code"] == "ACME" and "design" in meta["products"]
    assert bob("POST", "/feedback", {"kind": "feature", "title": "", "product": "design"})[0] == 400
    assert bob("POST", "/feedback", {"kind": "feature", "title": "X", "product": "nope"})[0] == 400
    st, out = bob("POST", "/feedback", {"kind": "feature", "title": "Export PDF multi-folios", "description": "…", "product": "design", "visibility": "public"})
    assert st == 200, out
    pub = out["request"]
    assert pub["number"] == 1 and pub["state"] == "submitted" and pub["author"]["org"]["code"] == "ACME" and pub["author"]["name"] == "Bob"
    assert pub["author"]["email"] == "bob@acme.com"  # the author sees its own e-mail
    st, out = bob("POST", "/feedback", {"kind": "bug", "title": "Crash à l'import", "product": "manage", "severity": "major", "visibility": "private"})
    priv = out["request"]
    assert priv["severity"] == "major" and priv["number"] == 2

    # another account: the public one only, without the author's e-mail
    lst = eve("GET", "/feedback")[1]["requests"]
    assert [r["id"] for r in lst] == [pub["id"]] and "email" not in lst[0]["author"]
    assert eve("GET", f"/feedback/{priv['id']}")[0] == 404
    assert eve("POST", f"/feedback/{priv['id']}/vote", {"vote": True})[0] == 404
    # the platform administrator: everything, with e-mails
    lst = admin("GET", "/feedback")[1]["requests"]
    assert {r["id"] for r in lst} == {pub["id"], priv["id"]} and all("email" in r["author"] for r in lst)
    assert admin("GET", "/feedback?visibility=private")[1]["requests"][0]["id"] == priv["id"]
    assert admin("GET", "/feedback?org=ACME&kind=bug")[1]["requests"][0]["id"] == priv["id"]
    assert admin("GET", "/feedback?text=%232")[1]["requests"][0]["id"] == priv["id"]

    # votes: once per account, taken back; a private request takes none
    r = eve("POST", f"/feedback/{pub['id']}/vote", {"vote": True})[1]["request"]
    assert r["votes"] == 1 and r["voted"]
    r = eve("POST", f"/feedback/{pub['id']}/vote", {"vote": True})[1]["request"]
    assert r["votes"] == 1  # still one
    admin("POST", f"/feedback/{pub['id']}/vote", {"vote": True})
    assert bob("GET", f"/feedback/{pub['id']}")[1]["request"]["votes"] == 2
    r = eve("POST", f"/feedback/{pub['id']}/vote", {"vote": False})[1]["request"]
    assert r["votes"] == 1 and not r["voted"]
    assert bob("POST", f"/feedback/{priv['id']}/vote", {"vote": True})[0] == 400
    assert eve("GET", "/feedback?scope=voted")[1]["requests"] == []

    # edits: the author only, while submitted; nobody else
    assert eve("POST", f"/feedback/{pub['id']}", {"title": "Hack"})[0] == 403
    r = bob("POST", f"/feedback/{pub['id']}", {"title": "Export PDF de tous les folios"})[1]["request"]
    assert r["title"] == "Export PDF de tous les folios"
    assert bob("POST", f"/feedback/{pub['id']}", {"title": "old", "version": 1})[0] == 409  # concurrent modification

    # lifecycle: the administrators move it; the author withdraws only
    assert bob("POST", f"/feedback/{pub['id']}/transition", {"to": "under_review"})[0] == 403
    assert admin("POST", f"/feedback/{pub['id']}/transition", {"to": "done"})[0] == 400       # not a transition
    r = admin("POST", f"/feedback/{pub['id']}/transition", {"to": "accepted", "comment": "Prévu au lot 3"})[1]["request"]
    assert r["state"] == "accepted" and r["category"] == "in_progress"
    assert bob("POST", f"/feedback/{pub['id']}", {"title": "trop tard"})[0] == 403             # being worked on
    r = bob("POST", f"/feedback/{pub['id']}", {"visibility": "public", "title": r["title"]})[1]["request"]  # unchanged: fine
    assert admin("POST", f"/feedback/{priv['id']}/transition", {"to": "rejected"})[0] == 400   # a comment is required
    admin("POST", f"/feedback/{pub['id']}/transition", {"to": "in_progress"})
    r = admin("POST", f"/feedback/{pub['id']}/transition", {"to": "done"})[1]["request"]
    assert r["final"] and not r["can_vote"]
    assert eve("POST", f"/feedback/{pub['id']}/vote", {"vote": True})[0] == 400                # closed: no new vote
    assert admin("POST", f"/feedback/{pub['id']}/vote", {"vote": False})[1]["request"]["votes"] == 0  # taken back anyway
    r = bob("POST", f"/feedback/{priv['id']}/transition", {"to": "withdrawn"})[1]["request"]
    assert r["state"] == "withdrawn"
    hist = bob("GET", f"/feedback/{pub['id']}")[1]["request"]["history"]
    assert [h["action"] for h in hist][:2] == ["created", "edited"] and any(h["comment"] == "Prévu au lot 3" for h in hist)

    # the author is told (title bar): changes made by others
    ups = bob("GET", "/feedback/updates?since=0")[1]["updates"]
    assert {u["to"] for u in ups if u["action"] == "transition"} >= {"accepted", "done"}
    # sorted by votes, filters by state, the platform log
    assert admin("GET", "/feedback?state=open")[1]["requests"] == []
    assert len(admin("GET", "/feedback?state=closed")[1]["requests"]) == 2
    acts = [a["action"] for a in platform.list_audit()]
    assert "request.create" in acts and "request.transition" in acts
    # the page
    assert bob("GET", "/feedback.html")[0] in (200, 404)  # served when the file exists


def test_a_vision_of_the_product(platform_server):
    httpd, _ = platform_server
    admin = _setup(httpd)
    st, meta = admin("GET", "/feedback/meta")
    assert "vision" in meta["kinds"] and meta["products"][0] == "global"
    st, out = admin("POST", "/feedback", {"kind": "vision", "title": "EtapX, jumeau numérique de bout en bout", "product": "global",
                                          "severity": "major", "visibility": "public"})
    assert st == 200 and out["request"]["kind"] == "vision" and out["request"]["severity"] == ""  # severity: bugs only
    assert admin("POST", f"/feedback/{out['request']['id']}/vote", {"vote": True})[1]["request"]["votes"] == 1
    assert [r["kind"] for r in admin("GET", "/feedback?kind=vision")[1]["requests"]] == ["vision"]
