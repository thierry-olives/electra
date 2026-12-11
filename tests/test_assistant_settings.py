"""Agent 6 -- assistant settings: API key entered from the UI, stored
outside the database, never returned, hot-swapped into the assistant."""

import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from electra_backend.api import serve
from electra_backend.assistant import settings as S
from electra_backend.assistant.agent import Assistant, ClaudeBackend
from electra_backend.assistant.offline import OfflinePlanner
from electra_backend.store import Store

KEY = "sk-ant-api03-TESTKEY-not-a-real-one_0123456789"


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ELECTRA_ASSISTANT_BACKEND", raising=False)
    monkeypatch.delenv("ELECTRA_LLM_MODEL", raising=False)
    return tmp_path / "cfg"


class FakeModels:
    """GET /v1/models: 200 for KEY, 401 otherwise."""

    def __init__(self):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                ok = self.headers.get("x-api-key") == KEY and self.path.startswith("/v1/models")
                body = b'{"data":[]}' if ok else b'{"type":"error","error":{"type":"authentication_error"}}'
                self.send_response(200 if ok else 401)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"


def test_key_is_cleaned_stored_outside_the_db_and_takes_precedence(cfg, monkeypatch):
    assert S.effective()["api_key"] is None and S.effective()["backend"] == "auto"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-from-env")
    assert S.effective()["key_source"] == "env"
    S.update(api_key=f' "{KEY}"\n', model="claude-test-model")
    e = S.effective()
    assert e["api_key"] == KEY and e["key_source"] == "settings" and e["model"] == "claude-test-model"
    assert S.config_path().parent == cfg
    view = S.public_view()
    assert view["key_configured"] is True and KEY not in json.dumps(view)
    S.update(clear_key=True)
    assert S.effective()["key_source"] == "env"
    with pytest.raises(ValueError):
        S.update(api_key="has a space")
    with pytest.raises(ValueError):
        S.update(backend="gpt")


def test_make_backend_follows_the_settings(cfg):
    a = Assistant(Store(":memory:"))
    assert a.backend.name == "offline"
    S.update(api_key=KEY)
    assert a.reconfigure()["backend"] == "claude" and isinstance(a.backend, ClaudeBackend)
    assert a.backend.api_key == KEY
    S.update(backend="offline")
    assert a.reconfigure()["backend"] == "offline"
    S.update(backend="claude", clear_key=True)
    st = a.reconfigure()  # incomplete choice: stays usable offline and says why
    assert st["backend"] == "offline" and "no Anthropic API key" in st["warning"]
    # an injected backend (tests) is never replaced
    fixed = Assistant(Store(":memory:"), backend=OfflinePlanner())
    S.update(backend="auto", api_key=KEY)
    assert fixed.reconfigure()["backend"] == "offline"


def test_test_key_uses_the_models_endpoint(cfg):
    fake = FakeModels()
    try:
        assert S.test_key(KEY, base_url=fake.url)["ok"] is True
        bad = S.test_key("sk-ant-wrong", base_url=fake.url)
        assert bad["ok"] is False and bad["code"] == "HTTP_401" and "refusée" in bad["message"]
        assert S.test_key(None)["code"] == "NO_KEY"
        assert S.test_key(KEY, base_url="http://127.0.0.1:9")["code"] == "UNREACHABLE"
    finally:
        fake.httpd.shutdown()


# --------------------------------------------------------------------- HTTP


@pytest.fixture
def server(cfg):
    store = Store(":memory:")
    httpd = serve(store, port=0, assistant=Assistant(store))
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _req(url, body=None, headers=None, method=None):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    h = {"Content-Type": "application/json"} if body is not None else {}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def test_http_settings_never_return_the_key_and_switch_the_backend(server, monkeypatch):
    fake = FakeModels()
    monkeypatch.setenv("ELECTRA_LLM_BASE_URL", fake.url)
    try:
        code, text = _req(server + "/assistant/settings")
        assert code == 200 and json.loads(text)["settings"]["key_configured"] is False
        code, text = _req(server + "/assistant/settings", {"api_key": KEY, "test": True, "backend": "auto"})
        out = json.loads(text)
        assert code == 200 and out["status"]["backend"] == "claude" and out["test"]["ok"] is True
        assert KEY not in text
        for path in ("/assistant/settings", "/assistant/status"):
            assert KEY not in _req(server + path)[1]
        assert json.loads(_req(server + "/assistant/status")[1])["key_source"] == "settings"
        code, text = _req(server + "/assistant/settings", {"api_key": "sk-ant-refused", "test": True})
        assert code == 200 and json.loads(text)["refused"][0]["field"] == "api_key"
        assert S.effective()["api_key"] == KEY  # the refused key did not replace the good one
        code, text = _req(server + "/assistant/settings/test", {"api_key": "sk-ant-bad"})
        assert json.loads(text)["test"]["code"] == "HTTP_401"
        code, text = _req(server + "/assistant/settings", {"clear_key": True})
        assert json.loads(text)["status"]["backend"] == "offline"
    finally:
        fake.httpd.shutdown()


def test_http_settings_refuse_cross_site_and_non_json_requests(server):
    # a foreign page cannot change the key: wrong Origin, or a "simple" text/plain POST
    code, _ = _req(server + "/assistant/settings", {"api_key": KEY}, headers={"Origin": "https://evil.example"})
    assert code == 403
    code, _ = _req(server + "/assistant/settings", json.dumps({"api_key": KEY}).encode(),
                   headers={"Content-Type": "text/plain"})
    assert code == 403
    assert json.loads(_req(server + "/assistant/settings")[1])["settings"]["key_configured"] is False
    code, text = _req(server + "/assistant/settings", {"backend": "gpt"})
    assert code == 400


def test_malformed_keys_are_explained_not_sent(cfg):
    for bad, word in (("sk-ant-api03\u2013abc", "non standard"), ("sk-ant-a\u00a0b", "espaces"), ("sk ant", "espaces")):
        t = S.test_key(bad, base_url="http://127.0.0.1:9")
        assert t["code"] == "MALFORMED" and word in t["message"]
        with pytest.raises(ValueError, match=word):
            S.update(api_key=bad)


def test_http_malformed_key_gets_a_clear_answer(server):
    code, text = _req(server + "/assistant/settings", {"api_key": "sk-ant-api03\u2013TEST", "test": True})
    out = json.loads(text)
    assert code == 200 and out["refused"][0]["test"]["code"] == "MALFORMED" and out["settings"]["key_configured"] is False
    code, text = _req(server + "/assistant/settings/test", {"api_key": "sk-ant-\u201cx\u201d"})
    assert code == 200 and json.loads(text)["test"]["code"] == "MALFORMED"


def test_secret_read_back_failure_is_loud(monkeypatch, tmp_path):
    """A secret that cannot be decrypted again is refused at save time (not lost at next start)."""
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(S, "_unprotect", lambda entry: None)
    with pytest.raises(OSError):
        S.update_litellm(url="http://gw.local", token="sk-abc123", model="m")
    assert not (tmp_path / "assistant.json").exists() or "token" not in (tmp_path / "assistant.json").read_text()


def test_unreadable_litellm_token_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("ELECTRA_LITELLM_TOKEN", raising=False)
    S.update_litellm(url="http://gw.local", token="sk-abc123", model="m")
    assert S.public_view()["litellm"]["token_configured"] is True
    monkeypatch.setattr(S, "_unprotect", lambda entry: None)  # e.g. DPAPI blob from another Windows account
    v = S.public_view()["litellm"]
    assert v["token_configured"] is False and v["token_unreadable"] is True
