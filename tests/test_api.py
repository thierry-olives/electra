import json
import os
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.store import Store

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "simple_motor_circuit.qet")


@pytest.fixture
def server():
    store = Store(":memory:")
    httpd = serve(store, port=0)  # port 0 -> OS picks a free ephemeral port
    yield httpd
    httpd.shutdown()
    store.close()


def _url(httpd, path):
    host, port = httpd.server_address[0], httpd.server_address[1]
    return f"http://{host}:{port}{path}"


def _post(httpd, path, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(_url(httpd, path), data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def _get(httpd, path):
    req = urllib.request.Request(_url(httpd, path), method="GET")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_import_then_get_project_over_http(server):
    with open(FIXTURE, encoding="utf-8") as f:
        qet_xml = f.read()

    status, body = _post(server, "/projects", {"qet_xml": qet_xml, "title": "motor demo"})
    assert status == 200
    project_id = body["project_id"]
    assert body["head_revision_id"]

    status, body = _get(server, f"/projects/{project_id}")
    assert status == 200
    assert body["ok"]
    assert body["data"]["device_count"] == 4


def test_create_device_then_commit_over_http(server):
    with open(FIXTURE, encoding="utf-8") as f:
        qet_xml = f.read()
    _, body = _post(server, "/projects", {"qet_xml": qet_xml})
    project_id = body["project_id"]

    status, find_result = _post(server, f"/projects/{project_id}/tools/find_device", {"params": {"reference_pattern": "Q1"}})
    diagram_id = None
    status, get_result = _get(server, f"/projects/{project_id}")
    # diagram_id isn't exposed on get_project; fetch it via find_device on any device instead
    status, devices = _post(server, f"/projects/{project_id}/tools/find_device", {"params": {}})
    assert status == 200
    diagram_id = devices["data"][0]["diagram_id"]

    status, result = _post(
        server,
        f"/projects/{project_id}/tools/create_device",
        {"params": {"diagram_id": diagram_id, "qet_type": "embed://x.elmt", "label": "H200"}},
    )
    assert status == 200
    assert result["ok"]
    assert result["status"] == "committed"

    status, history = _get(server, f"/projects/{project_id}/history")
    assert status == 200
    assert len(history["data"]["history"]) >= 2  # seed revision + the new one


def test_unknown_route_is_404(server):
    status, body = _get(server, "/not-a-real-route")
    assert status == 404
