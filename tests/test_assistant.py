"""Agent 6 -- AI assistant: native projects, symbol library, recipes,
generator, generate_circuit through the pipeline, the assistant loop
(offline planner and Claude backend against a fake Messages API), and
the HTTP routes."""

import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from electra_backend.api import serve
from electra_backend.assistant import generator, library, recipes
from electra_backend.assistant.agent import Assistant, ClaudeBackend, tool_definitions
from electra_backend.assistant.offline import OfflinePlanner
from electra_backend.drc import run_drc
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser import links, potentials
from qet_parser.exporter import to_string
from qet_parser.layout import conductor_points, terminal_scene_point
from qet_parser.model import QetParseError
from qet_parser.native import embed_definition, new_project
from qet_parser.parser import parse_string


def _reload(p):
    return parse_string(to_string(p))


def _by_label(p, label):
    return [d for _, d in p._all_devices() if d.reference == label]


# ------------------------------------------------------------ native project


def test_new_project_round_trips_and_accepts_folios():
    p = new_project("Armoire A1", author="TO", properties={"client": "ETAP"})
    q = _reload(p)
    assert q.title == "Armoire A1" and q.version == "0.100.0" and q.diagrams == []
    from qet_parser import folio

    d, _ = folio.create_diagram(q, "Puissance")
    assert d.id == "1" and d.attrs["cols"] == "17" and d.attrs["author"] == "TO"
    assert folio.project_properties(_reload(q))["client"] == "ETAP"


def test_new_project_rejects_empty_title():
    with pytest.raises(QetParseError, match="invalid project title"):
        new_project("  ")


def test_embed_definition_is_idempotent_and_gives_real_terminals():
    p = new_project("t")
    sym = library.get("coil")
    uri = embed_definition(p, sym.path, library.definition_xml("coil"))
    assert uri == sym.type_uri
    assert embed_definition(p, sym.path, library.definition_xml("coil")) == uri
    assert to_string(p).count('name="bobine3.elmt"') == 1
    from qet_parser import folio

    folio.create_diagram(p, "f")
    dev = p.create_device("1", uri, x=100, y=100, label="KM1")
    assert dev.link_type == "master" and [t.name for t in dev.terminals] == ["A1", "A2"]
    assert all(t.uuid for t in dev.terminals) and all(t.max_connections == 2 for t in dev.terminals)
    with pytest.raises(QetParseError, match="invalid library path"):
        embed_definition(p, "../etc/passwd.elmt", "<definition/>")


# ------------------------------------------------------------------ library


def test_every_library_symbol_parses_and_has_its_ports():
    for role in library.SYMBOLS:
        ports = library.ports(role)
        assert ports, role
    assert library.port_index("motor_3ph", "U1") != library.port_index("motor_3ph", "W1")
    assert library.ports("aux_no")["13"] == library.ports("aux_no")["in1"]
    with pytest.raises(QetParseError, match="no port"):
        library.port_index("coil", "Z9")


# ------------------------------------------------------------------ recipes


@pytest.mark.parametrize("recipe_id", list(recipes.RECIPES))
def test_each_recipe_generates_a_drc_clean_qet_valid_schematic(recipe_id):
    p = new_project("t")
    out = generator.generate(p, recipe_id, {})
    q = _reload(p)
    n_dev = sum(len(d.devices) for d in q.diagrams)
    n_cond = sum(len(d.conductors) for d in q.diagrams)
    assert n_dev == len(out["data"]["devices"]) and n_cond == out["data"]["conductor_count"] > 0
    assert [f for f in run_drc(q) if f.severity in ("error", "warning")] == []
    # every generated conductor carries a saved path that really ends on terminal 2
    for d in q.diagrams:
        terms = {t.id: (dev, t) for dev in d.devices for t in dev.terminals}
        for c in d.conductors:
            assert any(ch.tag == "segment" for ch in c.passthrough_children)
            pts = conductor_points(c, terms)
            end = terminal_scene_point(*terms[c.terminal2_id])
            assert abs(pts[-1][0] - end[0]) < 0.01 and abs(pts[-1][1] - end[1]) < 0.01


def test_dol_starter_is_wired_like_a_direct_on_line_starter():
    p = new_project("t")
    generator.generate(p, "dol_starter", {"power_kw": 5.5})
    q = _reload(p)
    assert [d.title for d in q.diagrams] == ["Puissance M1", "Commande M1"]
    km = _by_label(q, "KM1")[0]
    f1 = _by_label(q, "F1")[0]
    # coil is the master of the 3 power poles (folio 1) and the 13-14 hold contact (folio 2)
    slaves = [d for _, d in q._all_devices() if d.link_type == "slave" and links.master_of(q, d) is km]
    assert sorted(s.diagram_id for s in slaves) == ["1", "2"]
    assert any(links.master_of(q, d) is f1 for _, d in q._all_devices() if d.link_type == "slave")
    # self-hold: start button and KM1 13-14 are in parallel (same two potentials)
    s_start = next(d for _, d in q._all_devices() if d.informations.get("function") == "Marche")
    aux = next(s for s in slaves if s.diagram_id == "2")
    pots = potentials.compute_potentials(q)

    def pot(dev, t):
        return next(i for i, x in enumerate(pots) if (dev.diagram_id, t.id) in x["terminals"])

    assert {pot(s_start, t) for t in s_start.terminals} == {pot(aux, t) for t in aux.terminals}
    # indicative sizing is written as such, never as a compliance statement
    assert "à vérifier" in f1.informations["comment"]
    motor = _by_label(q, "M1")[0]
    assert "5,5 kW" in motor.informations["description"]


def test_reversing_starter_swaps_two_phases_and_interlocks():
    p = new_project("t")
    generator.generate(p, "reversing_starter", {})
    q = _reload(p)
    pots = potentials.compute_potentials(q)
    km1, km2 = _by_label(q, "KM1")[0], _by_label(q, "KM2")[0]
    poles = {links.master_of(q, d).reference: d for _, d in q._all_devices()
             if d.diagram_id == "1" and d.link_type == "slave"}
    f1 = _by_label(q, "F1")[0]

    def pot(dev, idx):
        t = dev.terminals[idx]
        return next(i for i, x in enumerate(pots) if (dev.diagram_id, t.id) in x["terminals"])

    out = [library.port_index("contactor_power_3p", f"out{n}") for n in (1, 2, 3)]
    f_in = [library.port_index("thermal_relay_3p", f"in{n}") for n in (1, 2, 3)]
    assert [pot(poles["KM1"], i) for i in out] == [pot(f1, i) for i in f_in]
    assert [pot(poles["KM2"], i) for i in out] == [pot(f1, i) for i in reversed(f_in)]
    # each coil branch goes through the OTHER contactor's NC contact
    nc = [d for _, d in q._all_devices() if d.qet_type == library.get("aux_nc").type_uri]
    assert sorted(links.master_of(q, d).reference for d in nc) == ["KM1", "KM2"]
    for d in nc:
        other = km2 if links.master_of(q, d) is km1 else km1
        coil_a1 = pot(other, library.port_index("coil", "A1"))
        assert coil_a1 == pot(d, library.port_index("aux_nc", "22"))


def test_designations_continue_after_existing_ones():
    p = new_project("t")
    generator.generate(p, "dol_starter", {})
    out = generator.generate(p, "dol_starter", {"count": 2})
    assert {"KM2", "KM3", "M2", "M3"} <= set(out["data"]["labels"])
    assert [f for f in run_drc(_reload(p)) if f.rule_id == "naming.duplicate_designation"] == []


def test_recipe_parameters_are_validated():
    p = new_project("t")
    with pytest.raises(QetParseError, match="outside"):
        generator.generate(p, "dol_starter", {"power_kw": 500})
    with pytest.raises(QetParseError, match="invalid parameter"):
        generator.generate(p, "dol_starter", {"colour": "red"})
    with pytest.raises(QetParseError, match="unknown recipe"):
        generator.generate(p, "star_delta", {})
    assert recipes.section_for(recipes.motor_current(7.5, 400)) == "2.5"


def test_generate_on_existing_folio_requires_it_empty():
    p = new_project("t")
    from qet_parser import folio

    folio.create_diagram(p, "")
    generator.generate(p, "lighting", {"lamps": 2}, diagram_id="1")
    assert len(p.diagrams) == 1 and p.diagrams[0].title == "Éclairage"
    with pytest.raises(QetParseError, match="not empty"):
        generator.generate(p, "lighting", {}, diagram_id="1")
    with pytest.raises(QetParseError, match="draws 2 folios"):
        generator.generate(p, "dol_starter", {}, diagram_id="1")


# ----------------------------------------------------------- pipeline tools


@pytest.fixture
def rig():
    store = Store(":memory:")
    pid = store.create_project("Native", new_project("Native"))
    return store, CommandPipeline(store), pid


def test_generate_circuit_is_one_major_revision_with_preview_and_rollback(rig):
    store, pipeline, pid = rig
    head0 = store.get_head_revision_id(pid)
    r = pipeline.execute(pid, "generate_circuit", {"circuits": [{"recipe": "dol_starter"}, {"recipe": "psu_24vdc"}]})
    assert r["ok"] and r["status"] == "pending_approval" and store.get_head_revision_id(pid) == head0
    pending = store.get_pending_revision_for_command(r["command_id"])
    assert len(store.load_project(pid, pending["id"]).diagrams) == 3  # previewable before approval
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    assert len(store.load_project(pid).diagrams) == 3
    back = pipeline.rollback_change(pid, head0)
    assert back["ok"] and store.load_project(pid).diagrams == []


def test_reject_change_keeps_the_declined_proposal_in_history(rig):
    store, pipeline, pid = rig
    r = pipeline.execute(pid, "generate_circuit", {"recipe": "lighting"})
    assert pipeline.reject_change(pid, r["command_id"])["ok"]
    assert store.get_command(r["command_id"])["status"] == "rejected"
    assert not pipeline.commit_change(pid, r["command_id"])["ok"]
    assert any(h["status"] == "rejected" for h in pipeline.get_change_history(pid)["data"]["history"])


def test_create_device_auto_embeds_a_library_symbol(rig):
    store, pipeline, pid = rig
    pipeline.execute(pid, "create_diagram", {"title": "f"})
    r = pipeline.execute(pid, "create_device", {"diagram_id": "1", "qet_type": library.get("lamp").type_uri,
                                                "x": 100, "y": 100, "label": "H9"})
    assert r["status"] == "committed" and len(r["data"]["terminals"]) == 2
    syms = pipeline.execute(pid, "list_library_symbols", {"text": "voyant"})["data"]
    assert syms[0]["role"] == "lamp" and syms[0]["embedded"] is True
    assert pipeline.execute(pid, "embed_symbol", {"role": "coil"})["status"] == "committed"


def test_generate_circuit_param_errors_are_validation_errors(rig):
    _, pipeline, pid = rig
    r = pipeline.execute(pid, "generate_circuit", {})
    assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"
    r = pipeline.execute(pid, "generate_circuit", {"recipe": "dol_starter", "params": {"power_kw": -1}})
    assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"


# ------------------------------------------------------ assistant (offline)


@pytest.fixture
def assistant():
    store = Store(":memory:")
    return Assistant(store, backend=OfflinePlanner())


def test_offline_assistant_creates_project_and_proposes_all_circuits_at_once(assistant):
    s = assistant.open_session(user="thierry.olives@etap.com")
    turn = assistant.send(s["id"], "Crée un projet « Station de pompage » avec deux départs moteurs directs 7,5 kW "
                                   "et une alimentation 24 VDC")
    pid = turn["project_id"]
    assert assistant.store.project_title(pid) == "Station de pompage"
    assert [x["tool"] for x in turn["steps"]] == ["create_project", "generate_circuit"]
    (prop,) = turn["proposals"]
    assert prop["status"] == "pending_approval" and len(prop["previews"]) == 5
    assert prop["previews"][0]["url"].endswith(f"revision_id={prop['revision_id']}")
    cmd = assistant.store.get_command(prop["command_id"])
    actor = json.loads(cmd["actor_json"])
    assert actor == {"kind": "agent", "session_id": s["id"], "on_behalf_of_user": "thierry.olives@etap.com"}
    assert "Station de pompage" in cmd["intent_text"]
    # nothing is in the project until the person applies it
    assert assistant.store.load_project(pid).diagrams == []
    blocked = assistant.send(s["id"], "renomme KM1 en KM101")
    assert "PROPOSAL_PENDING" in blocked["reply"] or "Je ne trouve pas" in blocked["reply"]
    assert assistant.decide(s["id"], prop["command_id"], True)["result"]["ok"]
    assert len(assistant.store.load_project(pid).diagrams) == 5
    assert "KM1, KM2" in assistant.send(s["id"], "combien de contacteurs ?")["reply"]
    ren = assistant.send(s["id"], "renomme KM1 en KM101")
    assert ren["committed"] and "KM101" in ren["reply"]
    assert "0 erreur" in assistant.send(s["id"], "lance la DRC")["reply"]


def test_offline_assistant_never_guesses(assistant):
    s = assistant.open_session()
    turn = assistant.send(s["id"], "fais un truc sympa")
    assert turn["steps"] == [] and "Je peux" in turn["reply"]
    turn = assistant.send(s["id"], "ajoute un départ moteur direct 4 kW")
    assert turn["steps"][0]["summary"].startswith("NO_PROJECT")


def test_decide_only_accepts_this_sessions_proposals(assistant):
    s1, s2 = assistant.open_session(), assistant.open_session()
    t = assistant.send(s1["id"], 'Crée un projet "A" avec un éclairage')
    from electra_backend.errors import ApiError

    with pytest.raises(ApiError):
        assistant.decide(s2["id"], t["proposals"][0]["command_id"], True)


# ------------------------------------------------------ assistant (Claude API)


class FakeClaude:
    """Scripted stand-in for POST /v1/messages; records the requests."""

    def __init__(self, script):
        self.script, self.requests = list(script), []
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append({"headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                out = json.dumps(fake.script.pop(0)(body)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"


def _tool_use(name, inp, i="t1"):
    return lambda body: {"stop_reason": "tool_use", "content": [
        {"type": "text", "text": "Je m'en occupe."}, {"type": "tool_use", "id": i, "name": name, "input": inp}]}


def _text(t):
    return lambda body: {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}]}


def test_claude_backend_tool_loop_goes_through_the_pipeline():
    fake = FakeClaude([
        _tool_use("create_project", {"title": "Convoyeur"}, "t1"),
        _tool_use("generate_circuit", {"recipe": "reversing_starter", "params": {"power_kw": 2.2}}, "t2"),
        _tool_use("commit_change", {"command_id": "whatever"}, "t3"),  # must be refused: human-only
        _text("Proposition prête : vérifiez l'aperçu puis cliquez Appliquer."),
        _text("Très bien."),
    ])
    try:
        store = Store(":memory:")
        a = Assistant(store, backend=ClaudeBackend("sk-test", model="claude-test", base_url=fake.url))
        s = a.open_session(user="u@etap.com")
        turn = a.send(s["id"], "Crée un projet Convoyeur avec un inverseur 2,2 kW")
        assert turn["reply"].startswith("Proposition prête")
        assert [x["tool"] for x in turn["steps"]] == ["create_project", "generate_circuit", "commit_change"]
        assert turn["steps"][2]["summary"].startswith("FORBIDDEN")
        assert turn["proposals"][0]["status"] == "pending_approval"
        req = fake.requests[0]
        assert req["headers"]["x-api-key"] == "sk-test" and req["headers"]["anthropic-version"] == "2023-06-01"
        assert req["body"]["model"] == "claude-test" and "Tu ne modifies JAMAIS" in req["body"]["system"]
        names = {t["name"] for t in req["body"]["tools"]}
        assert {"generate_circuit", "create_project", "connect", "run_drc"} <= names
        assert not names & {"commit_change", "reject_change", "rollback_change"}
        # tool results are sent back, paired with their tool_use ids
        last = fake.requests[3]["body"]["messages"][-1]
        assert last["role"] == "user" and last["content"][0]["tool_use_id"] == "t3"
        assert last["content"][0]["is_error"] is True
        # the human decision is fed back to the model on the next turn
        a.decide(s["id"], turn["proposals"][0]["command_id"], True)
        a.send(s["id"], "merci")
        msgs = fake.requests[4]["body"]["messages"]
        assert any("[Décision utilisateur]" in m["content"] for m in msgs if isinstance(m["content"], str))
        roles = [m["role"] for m in msgs]
        assert all(x != y for x, y in zip(roles, roles[1:]))  # strict alternation
    finally:
        fake.httpd.shutdown()


def test_claude_backend_unreachable_is_reported_not_raised():
    store = Store(":memory:")
    a = Assistant(store, backend=ClaudeBackend("k", base_url="http://127.0.0.1:9"))
    s = a.open_session()
    turn = a.send(s["id"], "bonjour")
    assert "n'a pas répondu" in turn["reply"] and turn["steps"] == []


def test_tool_schemas_are_valid_json_schema_objects():
    for t in tool_definitions():
        assert t["input_schema"]["type"] == "object"
        for req in t["input_schema"].get("required", []):
            assert req in t["input_schema"]["properties"]


# --------------------------------------------------------------------- HTTP


@pytest.fixture
def server():
    store = Store(":memory:")
    httpd = serve(store, port=0, assistant=Assistant(store, backend=OfflinePlanner()))
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())


def _get(url, raw=False):
    with urllib.request.urlopen(url) as r:
        data = r.read()
        return data.decode() if raw else json.loads(data)


def test_http_assistant_flow(server):
    assert _get(server + "/assistant/status")["backend"] == "offline"
    assert "aiSend" in _get(server + "/assistant.js", raw=True)
    s = _post(server + "/assistant/sessions", {})["session"]
    turn = _post(server + f"/assistant/sessions/{s['id']}/messages", {"text": 'Crée un projet "Atelier" avec un éclairage 3 lampes'})
    assert turn["ok"] and turn["proposals"]
    svg = _get(server + turn["proposals"][0]["previews"][0]["url"], raw=True)
    assert svg.startswith("<svg") or "<svg" in svg[:200]
    out = _post(server + f"/assistant/sessions/{s['id']}/proposals/{turn['proposals'][0]['command_id']}/apply", {})
    assert out["ok"] and out["result"]["revision_id"]
    t = _get(server + f"/assistant/sessions/{s['id']}")["transcript"]
    assert [m["role"] for m in t] == ["user_text", "turn", "event"]
    new = _post(server + "/projects", {"new": {"title": "Vide"}})
    assert new["project_id"] and _get(server + f"/projects/{new['project_id']}")["data"]["title"] == "Vide"
    bad = _post(server + "/projects", {"new": {"title": ""}})
    assert bad["ok"] is False


def test_claude_backend_key_is_sanitized_and_401_is_explained():
    assert ClaudeBackend(' "sk-ant-abc" \n').api_key == "sk-ant-abc"

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = b'{"type":"error","error":{"type":"authentication_error","message":"invalid x-api-key"}}'
            self.send_response(401)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        a = Assistant(Store(":memory:"), backend=ClaudeBackend("bad", base_url=f"http://127.0.0.1:{httpd.server_address[1]}"))
        turn = a.send(a.open_session()["id"], "bonjour")
        assert "clé API refusée" in turn["reply"] and "--assistant offline" in turn["reply"]
    finally:
        httpd.shutdown()
