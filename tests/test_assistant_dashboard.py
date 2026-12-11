"""Agent 6 v0.3.6 -- assistant dashboard (suggested queries, key insights,
recommended actions, quick prompts): deterministic, read-only."""

import json
import threading
import urllib.request

from electra_backend.api import serve
from electra_backend.assistant import dashboard
from electra_backend.assistant.agent import Assistant
from electra_backend.assistant.generator import generate
from electra_backend.assistant.offline import OfflinePlanner
from electra_backend.store import Store
from qet_parser.native import new_project


def _project(store, *recipes):
    p = new_project("Station")
    for r, params in recipes:
        generate(p, r, params)
    return store.create_project("Station", p)


def test_no_project():
    d = dashboard.build(Store(":memory:"), None)
    assert d["project"] is None
    assert d["insights"][0]["id"] == "no_project"
    assert d["actions"][0]["prompt"].startswith("Crée un projet")
    assert all(q["prompt"] for q in d["quick"])


def test_project_insights_actions_queries():
    store = Store(":memory:")
    pid = _project(store, ("dol_starter", {"power_kw": 7.5}), ("dol_starter", {"power_kw": 7.5}), ("psu_24vdc", {}))
    d = dashboard.build(store, pid)
    ids = [i["id"] for i in d["insights"]]
    assert ids[0] == "content" and d["insights"][0]["params"]["folios"] >= 2
    assert any(i in ids for i in ("drc_ok", "drc_warnings", "drc_errors"))
    power = next(i for i in d["insights"] if i["id"] == "power")
    assert power["params"]["motors"] == 2 and power["params"]["contactors"] >= 2
    assert {"motors", "count_km", "folios", "potentials"} <= {q["id"] for q in d["queries"]}
    # two power folios -> merge suggested (the v0.3.3 feature)
    assert any(a["id"] == "merge_power" for a in d["actions"])
    for a in d["actions"]:
        assert a.get("prompt") or a.get("scroll")
    # read-only: no revision, no command created
    assert store.conn.execute("SELECT COUNT(*) FROM commands").fetchone()[0] == 0


def test_drc_findings_become_actions():
    store = Store(":memory:")
    p = new_project("Doublons")
    generate(p, "dol_starter", {"power_kw": 4})
    generate(p, "dol_starter", {"power_kw": 4})
    km = [dev for _, dev in p._all_devices() if dev.reference.startswith("KM")]
    km[1].informations["label"] = km[0].reference  # force a duplicate designation
    pid = store.create_project("Doublons", p)
    d = dashboard.build(store, pid)
    act = [a for a in d["actions"] if a["id"] == "drc_rule" and a["params"]["rule"] == "naming.duplicate_designation"]
    assert act and act[0]["tone"] in ("bad", "warn") and "DRC" in act[0]["prompt"]
    assert any(q["id"] == "why_drc" for q in d["queries"])


def test_prompts_are_understood_offline():
    """Every quick prompt / action prompt does something with the offline planner (no HELP fallback)."""
    from electra_backend.assistant.offline import HELP

    store = Store(":memory:")
    a = Assistant(store, backend=OfflinePlanner())
    pid = _project(store, ("dol_starter", {"power_kw": 4}), ("dol_starter", {"power_kw": 4}))
    d = dashboard.build(store, pid)
    for item in d["quick"] + [x for x in d["actions"] if x.get("prompt")]:
        sess = a.open_session(pid)
        turn = a.send(sess["id"], item["prompt"])
        if item["id"] in ("number_wires",):
            continue  # needs the LLM backend (autonumber tool)
        assert turn["reply"] != HELP, item


def test_http_route():
    store = Store(":memory:")
    pid = _project(store, ("lighting", {"lamps": 2}))
    httpd = serve(store, port=0, assistant=Assistant(store, backend=OfflinePlanner()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        r = json.load(urllib.request.urlopen(f"{base}/assistant/dashboard?project_id={pid}"))
        assert r["ok"] and r["project"]["id"] == pid and r["insights"]
        r = json.load(urllib.request.urlopen(f"{base}/assistant/dashboard"))
        assert r["ok"] and r["project"] is None
        js = urllib.request.urlopen(f"{base}/assistant_dashboard.js").read()
        assert b"aid." in js
    finally:
        httpd.shutdown()
