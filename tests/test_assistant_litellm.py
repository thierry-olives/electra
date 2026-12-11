"""Agent 6 v0.3.2 -- LiteLLM gateway (OpenAI-compatible tool calling) and
Whisper dictation, both configured from the settings screen."""

import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from electra_backend.api import serve
from electra_backend.assistant import settings as S
from electra_backend.assistant.agent import Assistant, OpenAICompatBackend, openai_tools
from electra_backend.store import Store

TOKEN = "sk-q05-LITELLM-virtual-key-for-tests"


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", str(tmp_path / "cfg"))
    for v in ("ANTHROPIC_API_KEY", "ELECTRA_ASSISTANT_BACKEND", "ELECTRA_LITELLM_URL", "ELECTRA_LITELLM_TOKEN",
              "ELECTRA_LITELLM_MODEL", "ELECTRA_WHISPER_URL", "ELECTRA_WHISPER_TOKEN"):
        monkeypatch.delenv(v, raising=False)
    return tmp_path


class FakeGateway:
    """One server playing LiteLLM (/v1/models, /v1/chat/completions, /v1/audio/transcriptions)
    and whisper.cpp (/inference). Chat replies follow a script."""

    def __init__(self, script=None):
        self.script, self.requests = list(script or []), []
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _reply(self, code, obj):
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _authorized(self):
                return self.headers.get("Authorization") == f"Bearer {TOKEN}"

            def do_GET(self):
                fake.requests.append({"path": self.path, "headers": dict(self.headers)})
                if not self._authorized():
                    return self._reply(401, {"error": {"message": "Authentication Error"}})
                self._reply(200, {"data": [{"id": "claude-sonnet"}, {"id": "gpt-4o"}]})

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                rec = {"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "raw": raw}
                fake.requests.append(rec)
                if self.path in ("/v1/audio/transcriptions", "/inference"):
                    ok_form = b'name="file"; filename="dictee.wav"' in raw and b"RIFF" in raw
                    if self.path == "/v1/audio/transcriptions":
                        ok_form = ok_form and b'name="model"' in raw and self._authorized()
                    return self._reply(200 if ok_form else 400, {"text": " Ajoute un départ moteur direct 4 kW "})
                if not self._authorized():
                    return self._reply(401, {"error": {"message": "Authentication Error"}})
                body = json.loads(raw)
                rec["body"] = body
                self._reply(200, fake.script.pop(0)(body))

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"


def _call(name, args, i):
    return lambda body: {"choices": [{"finish_reason": "tool_calls", "message": {
        "role": "assistant", "content": None,
        "tool_calls": [{"id": i, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}}]}


def _text(t):
    return lambda body: {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": t}}]}


def test_litellm_and_whisper_settings_are_stored_and_never_shown(cfg):
    S.update_litellm(url="https://litellm.example.com/", token=f' "{TOKEN}" ', model="claude-sonnet")
    S.update_whisper(url="http://whisper:8000", api="whispercpp", token="sk-whisper-token", language="fr")
    e = S.effective()
    assert e["litellm"] == {"url": "https://litellm.example.com", "model": "claude-sonnet", "token": TOKEN,
                            "token_source": "settings", "token_unreadable": False}
    assert e["whisper"]["api"] == "whispercpp" and e["whisper"]["token"] == "sk-whisper-token"
    view = json.dumps(S.public_view())
    assert TOKEN not in view and "sk-whisper-token" not in view
    assert S.public_view()["litellm"]["configured"] and S.public_view()["whisper"]["configured"]
    S.update_litellm(clear_token=True)
    assert S.effective()["litellm"]["token"] is None and S.effective()["litellm"]["url"]
    with pytest.raises(ValueError, match="URL invalide"):
        S.update_litellm(url="ftp://x")
    with pytest.raises(ValueError):
        S.update_whisper(api="azure")


def test_auto_backend_prefers_claude_then_litellm_then_offline(cfg):
    a = Assistant(Store(":memory:"))
    assert a.backend.name == "offline"
    S.update_litellm(url="http://gw", token=TOKEN, model="gpt-4o")
    assert a.reconfigure()["backend"] == "litellm" and a.backend.endpoint == "http://gw/v1/chat/completions"
    S.update(api_key="sk-ant-api03-" + "x" * 90)
    assert a.reconfigure()["backend"] == "claude"
    S.update(backend="litellm")
    assert a.reconfigure()["backend"] == "litellm"
    assert OpenAICompatBackend("http://gw/v1", None, "m").endpoint == "http://gw/v1/chat/completions"


def test_test_litellm_checks_token_and_model(cfg):
    gw = FakeGateway()
    try:
        ok = S.test_litellm(gw.url, TOKEN, "claude-sonnet")
        assert ok["ok"] and ok["models"] == ["claude-sonnet", "gpt-4o"]
        assert S.test_litellm(gw.url, TOKEN, "mistral")["code"] == "UNKNOWN_MODEL"
        bad = S.test_litellm(gw.url, "sk-wrong", None)
        assert bad["code"] == "HTTP_401" and "jeton refusé" in bad["message"]
        assert S.test_litellm("http://127.0.0.1:9", TOKEN, None)["code"] == "UNREACHABLE"
        assert gw.requests[0]["path"] == "/v1/models"
    finally:
        gw.httpd.shutdown()


def test_internal_litellm_bypasses_a_corporate_web_proxy(cfg, monkeypatch):
    """HTTPS_PROXY pointing at a cloud web filter must not swallow a LiteLLM
    hosted on the internal network (it answered an HTML 403 'Cannot Connect')."""
    for v in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(v, raising=False)
    for v in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.setenv(v, "http://127.0.0.1:9")  # nothing listens there
    assert S._is_internal_host("127.0.0.1") and S._is_internal_host("10.50.1.2")
    assert not S._is_internal_host("8.8.8.8") and not S._is_internal_host(None)
    gw = FakeGateway([_text("Bonjour")])
    try:
        assert S.test_litellm(gw.url, TOKEN, "claude-sonnet")["ok"]
        reply = OpenAICompatBackend(gw.url, TOKEN, "claude-sonnet")._post({"model": "claude-sonnet", "messages": []})
        assert reply["choices"][0]["message"]["content"] == "Bonjour"
    finally:
        gw.httpd.shutdown()


def test_html_error_pages_are_explained_not_pasted(cfg):
    from electra_backend.assistant.agent import LlmError

    answers = {"GET": (403, "text/html", b"<html>Cannot Connect</html>"),
               "POST": (404, "text/html", b"<html><img src='404.svg'></html>")}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self):
            code, ctype, body = answers[self.command]
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = _send

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self._send()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        assert S.test_litellm(url, TOKEN, None)["code"] == "PROXY_BLOCKED"
        backend = OpenAICompatBackend(url, TOKEN, "claude-sonnet-4-5")
        with pytest.raises(LlmError) as err:
            backend._post({"model": "claude-sonnet-4-5", "messages": []})
        assert "<html" not in str(err.value) and "claude-sonnet-4-5" in str(err.value)
        answers["POST"] = (429, "application/json",
                           b'{"error":{"message":"No deployments available for selected model"}}')
        with pytest.raises(LlmError, match="aucun déploiement"):
            backend._post({"model": "claude-sonnet-4-5", "messages": []})
    finally:
        httpd.shutdown()


def test_litellm_tool_loop_goes_through_the_pipeline(cfg):
    gw = FakeGateway([
        _call("create_project", {"title": "Convoyeur"}, "c1"),
        _call("generate_circuit", {"recipe": "dol_starter", "params": {"power_kw": 4}}, "c2"),
        _call("commit_change", {"command_id": "x"}, "c3"),  # human-only: refused
        lambda body: {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c4", "type": "function", "function": {"name": "list_recipes", "arguments": "{not json"}}]}}]},
        _text("Proposition prête : vérifiez puis cliquez Appliquer."),
        _text("Bien noté."),
    ])
    try:
        store = Store(":memory:")
        a = Assistant(store, backend=OpenAICompatBackend(gw.url, TOKEN, "claude-sonnet"))
        s = a.open_session(user="u@etap.com")
        turn = a.send(s["id"], "Crée un projet Convoyeur avec un départ direct 4 kW")
        assert turn["backend"] == "litellm" and turn["reply"].startswith("Proposition prête")
        assert [x["tool"] for x in turn["steps"]] == ["create_project", "generate_circuit", "commit_change"]
        assert turn["steps"][2]["summary"].startswith("FORBIDDEN")
        assert turn["proposals"][0]["status"] == "pending_approval"
        first = gw.requests[0]
        assert first["path"] == "/v1/chat/completions" and first["headers"]["authorization"] == f"Bearer {TOKEN}"
        body = first["body"]
        assert body["model"] == "claude-sonnet" and body["messages"][0]["role"] == "system"
        names = {t["function"]["name"] for t in body["tools"]}
        assert "generate_circuit" in names and not names & {"commit_change", "reject_change", "rollback_change"}
        # tool results are "tool" messages paired with their call id; bad JSON arguments are reported, not executed
        msgs = gw.requests[4]["body"]["messages"]
        tool_msgs = [m for m in msgs if m["role"] == "tool"]
        assert [m["tool_call_id"] for m in tool_msgs] == ["c1", "c2", "c3", "c4"]
        assert "invalid JSON arguments" in tool_msgs[-1]["content"]
        # the human decision reaches the next LiteLLM turn; history stays in OpenAI format
        a.decide(s["id"], turn["proposals"][0]["command_id"], True)
        a.send(s["id"], "merci")
        nxt = gw.requests[5]["body"]["messages"]
        assert any("[Décision utilisateur]" in (m.get("content") or "") for m in nxt if m["role"] == "user")
        assert all(m["role"] in ("system", "user", "assistant", "tool") for m in nxt)
    finally:
        gw.httpd.shutdown()


def test_openai_tool_schema_mirrors_the_catalog():
    tools = openai_tools()
    assert all(t["type"] == "function" and t["function"]["parameters"]["type"] == "object" for t in tools)


@pytest.mark.parametrize("api,path", [("openai", "/v1/audio/transcriptions"), ("whispercpp", "/inference")])
def test_transcribe_forwards_wav_as_multipart(cfg, api, path):
    gw = FakeGateway()
    try:
        S.update_whisper(url=gw.url, api=api, token=TOKEN if api == "openai" else None)
        r = S.transcribe(S._silent_wav(), "audio/wav")
        assert r == {"ok": True, "code": "OK", "text": "Ajoute un départ moteur direct 4 kW"}
        req = gw.requests[-1]
        # default language "auto": the server detects the spoken language
        assert req["path"] == path
        assert (b'name="language"' not in req["raw"]) if api == "openai" else (b'name="language"\r\n\r\nauto' in req["raw"])
        S.update_whisper(language="fr")
        S.transcribe(S._silent_wav(), "audio/wav")
        assert b'name="language"\r\n\r\nfr' in gw.requests[-1]["raw"]
        assert S.test_whisper()["ok"]
    finally:
        gw.httpd.shutdown()


# --------------------------------------------------------------------- HTTP


@pytest.fixture
def server(cfg):
    store = Store(":memory:")
    httpd = serve(store, port=0, assistant=Assistant(store))
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _req(url, data=None, ctype="application/json", headers=None):
    body = None if data is None else (data if isinstance(data, bytes) else json.dumps(data).encode())
    h = {"Content-Type": ctype} if data is not None else {}
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, headers=h, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_http_litellm_settings_switch_engine_and_dictation(server):
    gw = FakeGateway()
    try:
        code, out = _req(server + "/assistant/settings", {"backend": "litellm", "test": True,
                                                          "litellm": {"url": gw.url, "token": "sk-refused", "model": "gpt-4o"}})
        assert code == 200 and out["refused"][0]["field"] == "litellm_token"
        assert out["settings"]["litellm"]["token_configured"] is False
        # regression: a refused (e.g. browser-autofilled) Anthropic key must not block the LiteLLM token
        code, out = _req(server + "/assistant/settings", {"backend": "litellm", "test": True, "api_key": "sk-ant-old\u2013autofilled",
                                                          "litellm": {"url": gw.url, "token": TOKEN, "model": "gpt-4o"}})
        assert code == 200 and [r["field"] for r in out["refused"]] == ["api_key"]
        assert out["settings"]["litellm"]["token_configured"] is True and out["settings"]["key_configured"] is False
        code, out = _req(server + "/assistant/settings", {"backend": "litellm", "test": True,
                                                          "litellm": {"url": gw.url, "token": TOKEN, "model": "gpt-4o"},
                                                          "whisper": {"url": gw.url, "api": "whispercpp"}})
        assert code == 200 and out["status"]["backend"] == "litellm" and out["test"]["ok"]
        assert out["status"]["whisper_configured"] is True
        text = json.dumps(out)
        assert TOKEN not in text
        code, st = _req(server + "/assistant/status")
        assert st["backend"] == "litellm" and st["model"] == "gpt-4o"
        code, t = _req(server + "/assistant/settings/test", {"target": "litellm"})
        assert t["test"]["ok"]
        code, t = _req(server + "/assistant/settings/test", {"target": "whisper"})
        assert t["test"]["ok"]
        code, r = _req(server + "/assistant/transcribe", S._silent_wav(), "audio/wav")
        assert code == 200 and r["text"] == "Ajoute un départ moteur direct 4 kW"
        # a foreign page cannot use the dictation relay, nor post non-audio to it
        code, _ = _req(server + "/assistant/transcribe", S._silent_wav(), "audio/wav", {"Origin": "https://evil.example"})
        assert code == 403
        code, _ = _req(server + "/assistant/transcribe", b"x", "text/plain")
        assert code == 403
    finally:
        gw.httpd.shutdown()
