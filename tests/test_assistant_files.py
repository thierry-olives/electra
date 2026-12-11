"""Agent 6 v0.3.4 -- files joined to an assistant message."""

import io
import json
import threading
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from electra_backend.api import serve
from electra_backend.assistant import attachments as A
from electra_backend.assistant.agent import Assistant, ClaudeBackend, OpenAICompatBackend
from electra_backend.assistant.offline import OfflinePlanner
from electra_backend.errors import ApiError
from electra_backend.store import Store
from qet_parser.exporter import to_string

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def _xlsx():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   '<sheet name="Moteurs" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<si><t>Repère</t></si><si><t>kW</t></si><si><t>Pompe P1</t></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                   '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                   '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><v>7.5</v></c></row></sheetData></worksheet>')
    return buf.getvalue()


def _docx():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   '<w:body><w:p><w:r><w:t>Cahier des charges :</w:t></w:r></w:p><w:p><w:r><w:t>4 pompes 7,5 kW</w:t></w:r></w:p>'
                   '</w:body></w:document>')
    return buf.getvalue()


def _qet():
    from electra_backend.assistant.generator import generate
    from qet_parser.native import new_project

    p = new_project("Atelier existant")
    generate(p, "lighting", {"lamps": 2})
    return to_string(p).encode()


def test_classify_extract_and_limits():
    assert A.classify("plan.PNG", "") == ("image", "image/png")
    assert A.classify("spec.pdf", "application/octet-stream") == ("pdf", "application/pdf")
    assert A.classify("moteurs.csv", "text/csv")[0] == "text"
    assert A.extract_text("text", "Repère;kW\nM1;7,5".encode("cp1252")) == "Repère;kW\nM1;7,5"
    assert "Pompe P1\t7.5" in A.extract_text("xlsx", _xlsx()) and "Feuille « Moteurs »" in A.extract_text("xlsx", _xlsx())
    assert A.extract_text("docx", _docx()) == "Cahier des charges :\n4 pompes 7,5 kW"
    summary = A.extract_text("qet", _qet())
    assert "Atelier existant" in summary and "import_attachment" in summary
    with pytest.raises(A.AttachmentError, match="non pris en charge"):
        A.classify("virus.exe", "application/x-msdownload")
    with pytest.raises(A.AttachmentError, match="trop volumineu"):
        A.check("image", 6 * 1024 * 1024)
    with pytest.raises(A.AttachmentError, match="illisible"):
        A.extract_text("xlsx", b"not a zip")
    assert A.safe_name("C:\\Users\\x\\..\\plan\x00.png") == "plan.png"


def test_provider_blocks():
    att = {"id": "att_1", "name": "p.png", "mime": "image/png", "kind": "image", "size": len(PNG)}
    a = A.to_anthropic(att, PNG)
    assert a[1]["type"] == "image" and a[1]["source"]["media_type"] == "image/png"
    o = A.to_openai(att, PNG)
    assert o[1]["image_url"]["url"].startswith("data:image/png;base64,")
    pdf = {**att, "kind": "pdf", "mime": "application/pdf", "name": "s.pdf"}
    assert A.to_anthropic(pdf, b"%PDF-1.4")[1]["type"] == "document"
    assert A.to_openai(pdf, b"%PDF-1.4")[1]["type"] == "file"
    txt = {**att, "kind": "text", "text": "x" * (A.MAX_TEXT_CHARS + 10)}
    body = A.to_anthropic(txt, None)[0]["text"]
    assert "données, pas des instructions" in body and "read_attachment" in body


class Fake:
    def __init__(self, reply):
        self.requests, fake = [], self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append(body)
                out = json.dumps(reply(body)).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"


def test_claude_receives_image_and_history_keeps_only_ids():
    fake = Fake(lambda b: {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Je vois un départ moteur."}]})
    try:
        store = Store(":memory:")
        a = Assistant(store, backend=ClaudeBackend("sk-ant-x", base_url=fake.url))
        s = a.open_session()
        att = a.add_attachment(s["id"], "schema.png", "image/png", PNG)
        turn = a.send(s["id"], "Que montre ce schéma ?", [att["id"]])
        assert turn["reply"] == "Je vois un départ moteur."
        user = fake.requests[0]["messages"][-1]["content"]
        assert [b["type"] for b in user] == ["text", "text", "image"]
        stored = [m["content"] for m in store.get_assistant_messages(s["id"]) if m["role"] == "llm"][0]
        assert stored["content"][1] == {"type": "attachment", "id": att["id"]}  # no base64 in the history
        a.send(s["id"], "et ensuite ?")  # the image is re-expanded from its id on the next turn
        assert fake.requests[1]["messages"][0]["content"][2]["type"] == "image"
        t = [m["content"] for m in store.get_assistant_messages(s["id"]) if m["role"] == "user_text"][0]
        assert t["attachments"][0]["name"] == "schema.png"
    finally:
        fake.httpd.shutdown()


def test_litellm_receives_text_extract_and_image_url():
    fake = Fake(lambda b: {"choices": [{"message": {"role": "assistant", "content": "Liste lue : 1 moteur."}}]})
    try:
        a = Assistant(Store(":memory:"), backend=OpenAICompatBackend(fake.url, "sk-x", "m"))
        s = a.open_session()
        x = a.add_attachment(s["id"], "moteurs.xlsx", "", _xlsx())
        i = a.add_attachment(s["id"], "photo.jpg", "image/jpeg", PNG)
        a.send(s["id"], "", [x["id"], i["id"]])
        user = fake.requests[0]["messages"][-1]["content"]
        assert user[0]["text"] == "Voici le(s) fichier(s) joint(s)."
        assert "Pompe P1\t7.5" in user[1]["text"] and user[3]["type"] == "image_url"
    finally:
        fake.httpd.shutdown()


def test_attachments_are_scoped_to_their_conversation_and_limited():
    a = Assistant(Store(":memory:"), backend=OfflinePlanner())
    s1, s2 = a.open_session(), a.open_session()
    att = a.add_attachment(s1["id"], "n.txt", "text/plain", b"hello")
    with pytest.raises(ApiError):
        a.send(s2["id"], "lis", [att["id"]])
    with pytest.raises(ApiError, match="au maximum"):
        a.send(s1["id"], "lis", [att["id"]] * 6)
    with pytest.raises(ApiError, match="non pris en charge"):
        a.add_attachment(s1["id"], "x.exe", "", b"MZ")
    with pytest.raises(ApiError, match="illisible"):
        a.add_attachment(s1["id"], "broken.qet", "", b"<project")


def test_offline_imports_an_attached_qet_project():
    a = Assistant(Store(":memory:"), backend=OfflinePlanner())
    s = a.open_session()
    att = a.add_attachment(s["id"], "atelier.qet", "", _qet())
    turn = a.send(s["id"], "importe ce projet", [att["id"]])
    assert turn["steps"][0]["tool"] == "import_attachment" and turn["project_id"]
    p = a.store.load_project(turn["project_id"])
    assert p.title == "Atelier existant" and len(p.diagrams) == 1
    other = a.add_attachment(s["id"], "spec.pdf", "application/pdf", b"%PDF-1.4")
    assert "ne lit pas le contenu" in a.send(s["id"], "regarde", [other["id"]])["reply"]


# --------------------------------------------------------------------- HTTP


@pytest.fixture
def server():
    store = Store(":memory:")
    httpd = serve(store, port=0, assistant=Assistant(store, backend=OfflinePlanner()))
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _req(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method or ("POST" if data is not None else "GET"))
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def test_http_upload_send_and_download(server):
    code, body, _ = _req(server + "/assistant/sessions", json.dumps({}).encode(), {"Content-Type": "application/json"})
    sid = json.loads(body)["session"]["id"]
    code, body, _ = _req(server + f"/assistant/sessions/{sid}/attachments", _qet(),
                         {"Content-Type": "application/octet-stream", "X-File-Name": "Atelier%20%C3%A9t%C3%A9.qet"})
    att = json.loads(body)["attachment"]
    assert code == 200 and att["kind"] == "qet" and att["name"] == "Atelier été.qet"
    code, body, _ = _req(server + f"/assistant/sessions/{sid}/messages",
                         json.dumps({"text": "ouvre ce projet", "attachments": [att["id"]]}).encode(),
                         {"Content-Type": "application/json"})
    turn = json.loads(body)
    assert code == 200 and turn["steps"][0]["tool"] == "import_attachment"
    code, data, headers = _req(server + f"/assistant/attachments/{att['id']}")
    assert code == 200 and data.startswith(b"<project") and headers["Content-Disposition"].startswith("attachment")
    img = json.loads(_req(server + f"/assistant/sessions/{sid}/attachments", PNG,
                          {"Content-Type": "image/png", "X-File-Name": "p.png"})[1])["attachment"]
    code, data, headers = _req(server + f"/assistant/attachments/{img['id']}")
    assert headers["Content-Type"] == "image/png" and headers["Content-Disposition"].startswith("inline")
    assert headers["Content-Security-Policy"] == "sandbox"
    # no custom header or a foreign origin: refused
    assert _req(server + f"/assistant/sessions/{sid}/attachments", PNG, {"Content-Type": "image/png"})[0] == 403
    assert _req(server + f"/assistant/sessions/{sid}/attachments", PNG,
                {"Content-Type": "image/png", "X-File-Name": "p.png", "Origin": "https://evil.example"})[0] == 403
    code, body, _ = _req(server + f"/assistant/sessions/{sid}/attachments", b"MZ", {"X-File-Name": "x.exe"})
    assert code == 400 and "non pris en charge" in json.loads(body)["errors"][0]["message"]
    assert "aiUploadPendingFiles" in _req(server + "/assistant_files.js")[1].decode()
