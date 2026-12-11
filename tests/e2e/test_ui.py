"""End-to-end browser tests of the web editor: one test per QElectroTech
editing feature (see FEATURES_QET.md, "Interface" grid).

Run:   PYTHONPATH=. pytest -q tests/e2e      (needs `pip install playwright`
       and `playwright install chromium`; skipped when Playwright is absent)

Each test starts a real server on a temporary database loaded with
tests/fixtures/qet_features.qet, drives Chromium like a user (clicks,
drags, shortcuts), then checks the result through the HTTP API -- so a
feature only passes if it really changed the model through the pipeline.
"""

import json
import os
import shutil
import tempfile
import urllib.request

import pytest

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

from electra_backend.api import serve
from electra_backend.importer import import_qet_file
from electra_backend.store import Store

HERE = os.path.dirname(os.path.dirname(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "qet_features.qet")
MOTOR = os.path.join(HERE, "fixtures", "simple_motor_circuit.qet")
K1 = "{k1-0000-0000-0000-000000000002}"
S1 = "{s1-0000-0000-0000-000000000001}"
C1 = "{c1-0000-0000-0000-000000000005}"
H1 = "{h1-0000-0000-0000-000000000006}"
R1 = "{r1-0000-0000-0000-000000000003}"
CHROMIUM = os.environ.get("ELECTRA_CHROMIUM") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)


class UI:
    def __init__(self, page, base, pid):
        self.page, self.base, self.pid = page, base, pid
        self.prompt_answer = None
        self.errors = []

    # --- API helpers (ground truth) ---
    def api(self, tool, params=None):
        data = json.dumps({"params": params or {}}).encode()
        req = urllib.request.Request(f"{self.base}/projects/{self.pid}/tools/{tool}", data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())

    def device(self, did):
        return self.api("get_device", {"device_id": did})["data"]

    def refs(self, diagram_id="1"):
        return sorted(d["reference"] for d in self.api("find_device", {"diagram_id": diagram_id})["data"])

    # --- page helpers ---
    def wait(self, ms=700):
        self.page.wait_for_timeout(ms)

    def status(self):
        return self.page.inner_text("#status-bar")

    def screen(self, x, y):
        return self.page.evaluate(
            "([x,y])=>{const s=document.getElementById('canvas');const p=s.createSVGPoint();p.x=x;p.y=y;"
            "const q=p.matrixTransform(s.getScreenCTM());return [q.x,q.y]}", [x, y])

    def click_scene(self, x, y, **kw):
        sx, sy = self.screen(x, y)
        self.page.mouse.click(sx, sy, **kw)

    def drag_scene(self, x0, y0, x1, y1):
        a, b = self.screen(x0, y0), self.screen(x1, y1)
        self.page.mouse.move(*a)
        self.page.mouse.down()
        self.page.mouse.move(*b, steps=8)
        self.page.mouse.up()

    def select(self, ref):
        self.page.click(f'.device-row:has-text("{ref}")')
        self.wait(500)

    def confirm_banner(self):
        self.page.click("#pending-area button.primary")
        self.wait(1200)

    def folio(self, title):
        self.page.locator(".ex-folio", has_text=title).first.locator(".ex-name").click()
        self.wait(1200)

    def row_action(self, cls, text, title_start):
        row = self.page.locator(cls, has_text=text).first
        row.hover()
        row.locator(".ex-more").click()
        row.locator(f'.ex-menu-item[title^="{title_start}"]').click()
        self.wait(1500)

    def selected_refs(self):
        return sorted(e.inner_text().split("\n")[0] for e in self.page.query_selector_all(".device-row.selected"))


@pytest.fixture
def ui():
    if sync_playwright is None:
        pytest.skip("playwright not installed")
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "e2e.sqlite"))
    import_qet_file(store, MOTOR)
    pid = import_qet_file(store, FIXTURE)  # newest project = opened first
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    with sync_playwright() as p:
        browser = p.chromium.launch(**({"executable_path": CHROMIUM} if CHROMIUM else {}))
        page = browser.new_page(viewport={"width": 1500, "height": 950})
        u = UI(page, base, pid)
        page.on("pageerror", lambda e: u.errors.append(str(e)))
        page.on("dialog", lambda d: d.accept(u.prompt_answer if (d.type == "prompt" and u.prompt_answer is not None) else (d.default_value or "")) if d.type == "prompt" else d.accept())
        page.goto(base + "/")
        page.wait_for_timeout(2500)
        yield u
        assert not u.errors, u.errors
        browser.close()
    httpd.shutdown()
    store.close()
    shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- display


def test_folio_frame_titleblock_and_explorer(ui):
    svg = ui.page.text_content("#canvas")
    assert "Commande" in svg and "20260928" in svg  # title block fields drawn
    assert ui.page.query_selector("g.titleblock") and ui.page.query_selector(".folio-border")
    names = [e.inner_text() for e in ui.page.query_selector_all(".ex-project .ex-name")]
    assert "qet_features" in names and "simple_motor_circuit" in names
    assert len(ui.page.query_selector_all("g.device-box")) == 4


def test_zoom_and_coordinates(ui):
    before = ui.page.inner_text("#zoom-label")
    ui.page.click("#zoom-in")
    ui.wait(300)
    assert ui.page.inner_text("#zoom-label") != before
    ui.page.click("#zoom-fit")
    ui.wait(300)
    assert ui.page.inner_text("#zoom-label") == before
    sx, sy = ui.screen(100, 145)
    ui.page.mouse.move(sx, sy)
    assert ui.page.inner_text("#coords").startswith("B2")
    ui.page.keyboard.down("Control")
    ui.page.mouse.wheel(0, -300)
    ui.page.keyboard.up("Control")
    ui.wait(300)
    assert ui.page.inner_text("#zoom-label") != before
    ui.page.click("#btn-grid")
    assert "no-grid" in (ui.page.get_attribute("#canvas", "class") or "")


# ---------------------------------------------------------------- devices


def test_select_drag_rotate_duplicate(ui):
    ui.select("K1")
    assert ui.page.input_value("#pos-x") == "100"
    ui.drag_scene(100, 145, 200, 145)  # drag the coil 100 px right
    ui.wait(1200)
    assert ui.device(K1)["x"] == 200
    ui.page.keyboard.press("Space")
    ui.wait(1200)
    assert ui.device(K1)["orientation"] == 1
    ui.page.keyboard.press("Control+d")
    ui.wait(1500)
    assert "K2" in ui.refs()


def test_multi_selection_delete_and_duplicate(ui):
    ui.drag_scene(60, 40, 160, 175)  # rubber band around S1 + K1
    ui.wait(500)
    assert ui.selected_refs() == ["K1", "S1"]
    ui.page.keyboard.press("Control+d")
    ui.wait(1500)
    assert {"S2", "K2"} <= set(ui.refs())
    ui.page.keyboard.press("Delete")
    ui.wait(1000)
    ui.confirm_banner()
    assert "S2" not in ui.refs() and "K2" not in ui.refs()
    ui.page.click("#canvas", position={"x": 20, "y": 20})
    ui.page.keyboard.press("Control+a")
    assert len(ui.selected_refs()) == 4
    ui.page.keyboard.press("Control+i")
    assert ui.selected_refs() == []
    ui.select("S1")
    ui.page.click('.device-row:has-text("X1:1")', modifiers=["Control"])
    assert ui.selected_refs() == ["S1", "X1:1"]
    ui.page.keyboard.press("Escape")
    assert ui.selected_refs() == []


def test_arrows_align_and_group_rotation(ui):
    ui.select("S1")
    ui.page.keyboard.press("ArrowRight")
    ui.page.keyboard.press("ArrowRight")
    ui.wait(1500)
    assert ui.device(S1)["x"] == 120
    ui.page.click('.device-row:has-text("X1:1")', modifiers=["Control"])
    ui.page.click('button[data-al="left"]')
    ui.wait(1500)
    assert ui.device(S1)["x"] == ui.api("find_device", {"reference_pattern": "X1:1"})["data"][0]["x"] == 120
    ui.page.click('button[data-al="rotate"]')
    ui.wait(1500)
    assert ui.device(S1)["orientation"] == 1


def test_element_informations_and_status(ui):
    ui.select("K1")
    ui.wait(800)
    ui.page.fill('[data-info="function"]', "Pompe P1")
    ui.page.fill('[data-info="location"]', "+CAB2")
    ui.page.select_option("[data-status]", "validated")
    ui.page.click("text=Enregistrer les informations")
    ui.wait(1500)
    d = ui.device(K1)
    assert d["informations"]["function"] == "Pompe P1" and d["informations"]["location"] == "+CAB2"
    assert d["status"] == "validated"


def test_cross_reference_linking_and_report_navigation(ui):
    r = ui.api("create_device", {"diagram_id": "1", "qet_type": "embed://import/demo/bobine.elmt", "x": 400, "y": 400, "label": "K5"})
    ui.page.reload()
    ui.wait(2500)
    ui.select("K5")
    ui.wait(1000)
    # C1 is already linked to K1: only free slaves are offered to a master -> link via the slave instead
    ui.folio("Signalisation")
    ui.page.click('.device-row:has-text("(sans nom)") >> nth=1')  # the NO contact (2nd unnamed row)
    ui.wait(1200)
    sel = ui.page.locator("#panel-inspector select").last
    sel.select_option(label=[o for o in sel.locator("option").all_inner_texts() if o.startswith("K5")][0])
    ui.wait(1500)
    assert ui.device(C1)["linked_device_uuids"] == [r["data"]["id"]]
    # double-click on the next report of folio 1 jumps to its partner on folio 2
    ui.folio("Commande")
    sx, sy = ui.screen(400, 145)
    ui.page.mouse.dblclick(sx, sy)
    ui.wait(2000)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Signalisation")


# ---------------------------------------------------------------- conductors


def test_wire_select_edit_propagate_and_delete(ui):
    ui.click_scene(250, 185)  # horizontal run of the K1 -> report wire
    ui.wait(600)
    assert "Propriétés du conducteur" in ui.page.inner_text("#panel-inspector")
    ui.page.fill('[data-cond="conductor_section"]', "2.5")
    ui.page.fill('[data-cond="num"]', "W7")
    ui.page.click("#panel-inspector button.primary")
    ui.wait(1500)
    pot = ui.api("get_potential", {"conductor_id": "0-1"})["data"]  # the same potential on folio 2
    assert pot["properties"]["conductor_section"] == "2.5" and pot["properties"]["num"] == "W7"
    ui.click_scene(250, 185)
    ui.wait(500)
    ui.page.keyboard.press("Delete")
    ui.wait(1500)
    assert len(ui.api("find_connections", {"device_id": K1})["data"]) == 1


def test_connect_mode(ui):
    ui.page.click('.mode-btn[data-mode="connect"]')
    h = ui.api("get_folio_layout", {"diagram_id": "1"})["data"]
    xt = next(d for d in h["devices"] if d["label"] == "X1:1")
    s1 = next(d for d in h["devices"] if d["label"] == "S1")
    a, b = s1["terminals"][0]["point"], xt["terminals"][0]["point"]
    ui.click_scene(*a)
    ui.wait(300)
    ui.click_scene(*b)
    ui.wait(1500)
    assert len(ui.api("find_connections", {"device_id": S1})["data"]) == 2


# ---------------------------------------------------------------- history & clipboard


def test_undo_redo(ui):
    ui.select("S1")
    ui.page.keyboard.press("ArrowDown")
    ui.wait(1500)
    assert ui.device(S1)["y"] == 75
    ui.page.keyboard.press("Control+z")
    ui.wait(1500)
    assert ui.device(S1)["y"] == 65
    ui.page.click("#btn-redo")
    ui.wait(1500)
    assert ui.device(S1)["y"] == 75


def test_copy_paste_to_other_folio_and_cut(ui):
    ui.drag_scene(60, 40, 160, 175)
    ui.wait(400)
    ui.page.keyboard.press("Control+c")
    ui.wait(800)
    ui.folio("Signalisation")
    ui.page.mouse.move(*ui.screen(600, 400))
    ui.page.keyboard.press("Control+v")
    ui.wait(1500)
    refs2 = ui.refs("2")
    assert "S2" in refs2 and "K2" in refs2
    k2 = next(d for d in ui.api("find_device", {"diagram_id": "2"})["data"] if d["reference"] == "K2")
    assert len(ui.api("find_connections", {"device_id": k2["id"]})["data"]) == 1  # wire copied too
    # cut H1 and paste it back: keeps its label
    ui.select("H1")
    ui.page.keyboard.press("Control+x")
    ui.wait(1000)
    ui.confirm_banner()
    assert "H1" not in ui.refs("2")
    ui.page.keyboard.press("Control+v")
    ui.wait(1500)
    assert "H1" in ui.refs("2")


# ---------------------------------------------------------------- texts & shapes


def test_texts_and_shapes(ui):
    ui.prompt_answer = "Armoire A1"
    ui.page.click('.mode-btn[data-mode="text"]')
    ui.click_scene(600, 600)
    ui.wait(1500)
    texts = ui.api("get_folio_layout", {"diagram_id": "1"})["data"]["texts"]
    t = next(x for x in texts if x["text"] == "Armoire A1")
    ui.page.locator(".free-text", has_text="Armoire A1").click()
    ui.wait(500)
    ui.page.fill("#ann-text", "Armoire principale A1")
    ui.page.click("#panel-inspector button.primary")
    ui.wait(1500)
    assert any(x["text"] == "Armoire principale A1" for x in ui.api("get_folio_layout", {"diagram_id": "1"})["data"]["texts"])
    ui.page.select_option("#shape-mode", "Rectangle")
    ui.drag_scene(500, 300, 700, 400)
    ui.wait(1500)
    shapes = ui.api("get_folio_layout", {"diagram_id": "1"})["data"]["shapes"]
    assert shapes and shapes[0]["type"] == "Rectangle" and shapes[0]["x2"] == 700
    ui.page.locator(".free-text", has_text="Armoire principale A1").click()
    ui.page.keyboard.press("Delete")
    ui.wait(1500)
    assert not any(x["text"] == "Armoire principale A1" for x in ui.api("get_folio_layout", {"diagram_id": "1"})["data"]["texts"])


# ---------------------------------------------------------------- folios & project


def test_explorer_folio_actions(ui):
    ui.prompt_answer = "Puissance"
    ui.page.click("text=+ Nouveau folio")
    ui.wait(1500)
    assert [f["title"] for f in ui.api("list_folios")["data"]] == ["Commande", "Signalisation", "Puissance"]
    ui.row_action(".ex-folio", "Puissance", "Monter")
    assert [f["title"] for f in ui.api("list_folios")["data"]][1] == "Puissance"
    ui.row_action(".ex-folio", "Signalisation", "Vider")
    ui.confirm_banner()
    sig = next(f for f in ui.api("list_folios")["data"] if f["title"] == "Signalisation")
    assert sig["device_count"] == 0
    ui.row_action(".ex-folio", "Puissance", "Supprimer le folio")
    ui.confirm_banner()
    assert "Puissance" not in [f["title"] for f in ui.api("list_folios")["data"]]


def test_titleblock_border_and_project_properties(ui):
    ui.page.dblclick("g.titleblock")
    ui.wait(800)
    ui.page.fill('[data-tb="author"]', "T. Olives")
    ui.page.fill('[data-bd="cols"]', "20")
    ui.page.click("text=Enregistrer le cartouche")
    ui.wait(1500)
    f = ui.api("get_folio", {"diagram_id": "1"})["data"]
    assert f["fields"]["author"] == "T. Olives" and f["border"]["cols"] == 20
    assert "T. Olives" in ui.page.text_content("#canvas")
    ui.row_action(".ex-project", "qet_features", "Propriétés du projet")
    ui.page.fill("#pp-vars", "client=ETAP SAS\nsite=Paris")
    ui.page.click("#panel-inspector button.primary")
    ui.wait(1500)
    props = ui.api("get_project_properties")["data"]["properties"]
    assert props["client"] == "ETAP SAS" and props["site"] == "Paris" and "savedfilename" not in props


def test_recycle_bin(ui):
    ui.row_action(".ex-project", "simple_motor_circuit", "Supprimer le projet")
    assert "Corbeille (1)" in ui.page.inner_text(".ex-bin")
    ui.page.click(".ex-bin")
    ui.page.click('button[title="Restaurer"]')
    ui.wait(1500)
    assert "Corbeille (0)" in ui.page.inner_text(".ex-bin")


# ---------------------------------------------------------------- QET tools


def test_drc_navigation_and_one_click_fix(ui):
    # force a duplicate designation in, with an override through the HTTP body
    data = json.dumps({"params": {"device_id": H1, "new_designation": "S1"}, "override_justification": "test"}).encode()
    urllib.request.urlopen(urllib.request.Request(f"{ui.base}/projects/{ui.pid}/tools/rename_reference", data=data,
                                                  method="POST", headers={"Content-Type": "application/json"}))
    ui.page.click("#btn-drc")
    ui.wait(1000)
    finding = ui.page.locator(".finding", has_text="naming.duplicate_designation").first
    finding.click()
    ui.wait(1500)
    assert ui.page.query_selector(".device-row.selected")
    ui.page.click("#btn-drc")  # the click above switched to the Inspector
    ui.wait(1000)
    finding = ui.page.locator(".finding", has_text="naming.duplicate_designation").first
    finding.locator(".fix-btn").click()
    ui.wait(2000)
    assert ui.device(H1)["reference"] != "S1" or ui.device(S1)["reference"] != "S1"


def test_drc_locate_marker_navigation(ui):
    # a duplicate designation spread over two folios: S1 (folio 1) and H1 renamed S1 (Signalisation)
    data = json.dumps({"params": {"device_id": H1, "new_designation": "S1"}, "override_justification": "test"}).encode()
    urllib.request.urlopen(urllib.request.Request(f"{ui.base}/projects/{ui.pid}/tools/rename_reference", data=data,
                                                  method="POST", headers={"Content-Type": "application/json"}))
    ui.page.click("#btn-drc")
    ui.wait(1200)
    finding = ui.page.locator(".finding", has_text="naming.duplicate_designation").first
    pills = finding.locator(".locate-pill")
    assert pills.count() == 2
    assert pills.nth(0).inner_text().startswith("F") and "·" in pills.nth(0).inner_text()
    assert ui.page.locator(".ex-badge").count() >= 1  # defect count per folio in the explorer
    zoom_before = ui.page.inner_text("#zoom-label")
    folio_before = ui.page.locator(".ex-folio.current .ex-name").inner_text()
    # jump to the element that is NOT on the current folio
    target = None
    for i in range(2):
        if i:
            ui.page.click("#btn-drc")  # locating opened the Inspector
            ui.wait(1200)
        pills.nth(i).click()
        ui.wait(1500)
        if ui.page.locator(".ex-folio.current .ex-name").inner_text() != folio_before:
            target = i
            break
    assert target is not None, "no pill opened the other folio"
    assert ui.page.query_selector("#canvas .drc-marker")
    assert ui.page.inner_text("#zoom-label") != zoom_before
    assert ui.selected_refs() == ["S1"]
    bar = ui.page.inner_text("#marker-bar")
    assert "/" in bar and "Repère en double" in bar
    idx = bar.split("Défaut")[1].strip().split("/")[0].strip()
    # Tab goes to the next defect (possibly on another folio), Shift+Tab comes back
    ui.page.locator("#canvas").hover()
    ui.page.keyboard.press("Tab")
    ui.wait(1500)
    assert ui.page.inner_text("#marker-bar").split("Défaut")[1].strip().split("/")[0].strip() != idx
    ui.page.keyboard.press("Shift+Tab")
    ui.wait(1500)
    assert ui.page.inner_text("#marker-bar").split("Défaut")[1].strip().split("/")[0].strip() == idx
    ui.page.keyboard.press("Escape")
    ui.wait(400)
    assert not ui.page.query_selector("#canvas .drc-marker")
    assert not ui.page.query_selector("#marker-bar")


def test_new_project_wizard(ui):
    ui.page.click("#btn-new-project")
    ui.wait(400)
    assert ui.page.query_selector("#np-backdrop")
    ui.page.click("#np-create")  # empty title is refused
    ui.wait(300)
    assert "obligatoire" in ui.page.inner_text("#np-error")
    ui.page.fill("#np-title", "Station pompage 3")
    ui.page.fill("#np-author", "TO")
    ui.page.fill("#np-client", "ETAP")
    ui.page.fill("#np-plant", "A1")
    ui.page.fill("#np-locmach", "CAB1")
    ui.page.select_option("#np-folio", "F%id")
    ui.page.select_option("#np-preset", "custom")
    ui.page.fill("#np-cols", "12")
    ui.page.fill("#np-rows", "6")
    ui.page.click(".np-modal details summary")
    ui.page.fill("#np-vars", "affaire=2026-114")
    ui.page.fill("#np-folios", "Page de garde\nPuissance\nCommande")
    assert "3 folios" in ui.page.inner_text("#np-folios-hint")
    ui.page.click("#np-create")
    ui.wait(2500)
    assert not ui.page.query_selector("#np-backdrop")
    assert ui.page.locator(".ex-project.current .ex-name").inner_text() == "Station pompage 3"
    names = ui.page.locator(".ex-folio:not(.ex-add) .ex-name").all_inner_texts()
    for n in ("1. Page de garde", "2. Puissance", "3. Commande"):
        assert n in names, names
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Page de garde")
    pid = ui.page.evaluate("state.projectId")
    def call(tool, params=None):
        data = json.dumps({"params": params or {}}).encode()
        req = urllib.request.Request(f"{ui.base}/projects/{pid}/tools/{tool}", data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    folios = call("list_folios")["data"]
    assert [f["title"] for f in folios] == ["Page de garde", "Puissance", "Commande"]
    assert [f["folio_label"] for f in folios] == ["F1", "F2", "F3"]
    assert folios[0]["border"]["cols"] == 12 and folios[0]["border"]["rows"] == 6
    assert folios[1]["fields"]["plant"] == "A1" and folios[1]["fields"]["author"] == "TO"
    props = call("get_project_properties")["data"]["properties"]
    assert props.get("client") == "ETAP" and props.get("affaire") == "2026-114"
    # a folio added later gets the project's defaults too
    assert call("create_diagram", {"title": "Borniers"})["data"]["border"]["cols"] == 12
    # the explorer row opens the same wizard
    ui.page.locator(".ex-add-project").click()
    ui.wait(300)
    assert ui.page.query_selector("#np-backdrop")
    ui.page.keyboard.press("Escape")
    ui.wait(300)
    assert not ui.page.query_selector("#np-backdrop")


def test_functions_panel_tiles(ui):
    ui.page.click('.panel-tab[data-panel="qet"]')
    ui.wait(300)
    assert ui.page.locator("#panel-qet .qp-tile").count() == 8  # + Unifilaire ↔ Multifilaire, Arbre = / +
    assert ui.page.locator("#panel-qet .qp-sec").count() == 3
    ui.page.locator('.qp-tile[data-qet="wiring"]').click()
    ui.wait(1000)
    assert "on" in ui.page.get_attribute('.qp-tile[data-qet="wiring"]', "class")
    assert ui.page.query_selector("#qet-output table")
    ui.page.fill("#qet-search-q", "H1")
    ui.page.press("#qet-search-q", "Enter")  # Enter = search
    ui.wait(1000)
    assert "H1" in ui.page.inner_text("#qet-output")
    ui.page.evaluate("setPref('lang','en')")
    ui.wait(300)
    assert ui.page.inner_text('.qp-tile[data-qet="strips"]').strip() == "Terminal strips"
    assert ui.page.inner_text("#panel-qet .qp-sec >> nth=2").strip().lower() == "numbering"
    ui.page.evaluate("setPref('lang','fr')")


def test_rename_folio(ui):
    def titles():
        return [f["title"] for f in ui.api("list_folios")["data"]]
    # double-click on the folio name -> inline field, Enter saves
    name = ui.page.locator(".ex-folio", has_text="Signalisation").first.locator(".ex-name")
    name.dblclick()
    ui.wait(600)
    inp = ui.page.locator(".ex-folio input.ex-rename")
    assert inp.count() == 1 and inp.input_value() == "Signalisation"
    inp.fill("Signalisation voyants")
    inp.press("Enter")
    ui.wait(1500)
    assert "Signalisation voyants" in titles()
    assert ui.page.locator(".ex-folio .ex-name", has_text="Signalisation voyants").count() == 1
    # Escape cancels, an empty title is refused
    ui.page.keyboard.press("F2")
    ui.wait(400)
    inp = ui.page.locator(".ex-folio input.ex-rename")
    inp.fill("xxx")
    inp.press("Escape")
    ui.wait(600)
    assert "xxx" not in titles()
    ui.page.keyboard.press("F2")
    ui.wait(400)
    inp = ui.page.locator(".ex-folio input.ex-rename")
    inp.fill("   ")
    inp.press("Enter")
    ui.wait(600)
    assert "Signalisation voyants" in titles()
    # from the row menu, and the title block follows
    ui.row_action(".ex-folio", "Commande", "Renommer")
    ui.wait(400)
    inp = ui.page.locator(".ex-folio input.ex-rename")
    inp.fill("Commande moteur")
    inp.press("Enter")
    ui.wait(1500)
    assert "Commande moteur" in titles()
    ui.api("undo")
    assert "Commande" in titles()


def test_move_element_label_by_drag(ui):
    def label_pos():
        t = ui.api("get_device_texts", {"device_id": K1})["data"][0]
        return t["scene_x"], t["scene_y"]
    x0, y0 = label_pos()
    kb = ui.device(K1)
    ui.select("K1")
    ui.wait(800)
    txt = ui.page.locator(f'#canvas .dev-text.editable[data-device-id="{K1}"]').first
    assert txt.count() == 1
    assert ui.page.locator("#canvas .dev-text-frame").count() >= 1
    assert ui.page.locator(".dt-section .dt-row").count() == 1  # Inspector: displayed texts
    b = txt.bounding_box()
    sx, sy = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    # 40 folio units to the left, 20 down, whatever the zoom
    p0 = ui.page.evaluate("([x,y])=>{const s=document.getElementById('canvas');const p=s.createSVGPoint();p.x=x;p.y=y;"
                          "const q=p.matrixTransform(s.getScreenCTM().inverse());return [q.x,q.y]}", [sx, sy])
    tx, ty = ui.screen(p0[0] - 40, p0[1] + 20)
    ui.page.mouse.move(sx, sy)
    ui.page.mouse.down()
    ui.page.mouse.move((sx + tx) / 2, (sy + ty) / 2, steps=4)
    ui.page.mouse.move(tx, ty, steps=4)
    ui.page.mouse.up()
    ui.wait(1500)
    x1, y1 = label_pos()
    assert abs((x1 - x0) + 40) < 1.5 and abs((y1 - y0) - 20) < 1.5, (x0, y0, x1, y1)
    k1 = ui.device(K1)
    assert (k1["x"], k1["y"]) == (kb["x"], kb["y"])  # the element itself did not move
    # show one more information from the Inspector
    ui.select("K1")
    ui.wait(800)
    ui.page.select_option(".dt-section select", "function")
    ui.wait(1500)
    assert [t["info_name"] for t in ui.api("get_device_texts", {"device_id": K1})["data"]] == ["label", "function"]
    ui.api("undo")
    ui.api("undo")
    assert abs(label_pos()[0] - x0) < 0.01


def test_drag_whole_selection_translates_wires(ui):
    did = ui.device(K1)["diagram_id"]
    def wires():
        return {c["id"]: c["points"] for c in ui.api("get_folio_layout", {"diagram_id": did})["data"]["conductors"]}
    before = wires()
    k = ui.device(K1)
    ui.page.locator("#canvas").click(position={"x": 5, "y": 5})
    ui.page.keyboard.press("Control+a")
    ui.wait(500)
    ui.drag_scene(k["x"], k["y"], k["x"] + 100, k["y"] + 50)
    ui.wait(1800)
    k2 = ui.device(K1)
    dx, dy = k2["x"] - k["x"], k2["y"] - k["y"]
    assert (dx, dy) != (0, 0)
    after = wires()
    for cid, pts in before.items():
        if pts:
            assert after[cid] == [[x + dx, y + dy] for x, y in pts], cid


def test_branch_a_terminal_onto_a_wire(ui):
    X1 = "{x1-0000-0000-0000-000000000007}"
    n0 = len(ui.api("find_connections")["data"])
    ui.page.click('.mode-btn[data-mode="connect"]')
    ui.wait(300)
    tp = ui.page.evaluate("(id)=>state.terminalPos[id+':5']", X1)
    ui.click_scene(tp["x"], tp["y"])          # pick X1's top terminal
    ui.wait(500)
    assert "wire-target" in (ui.page.get_attribute("#canvas", "class") or "")
    ui.click_scene(243, 185)                  # then click on the wire 3-4
    ui.wait(1800)
    wires = ui.api("find_connections")["data"]
    assert len(wires) == n0 + 2
    lay = ui.api("get_folio_layout", {"diagram_id": ui.device(X1)["diagram_id"]})["data"]
    assert any(d["qet_type"].endswith("bod.elmt") for d in lay["devices"])
    assert any(X1 in (w["device1_id"], w["device2_id"]) for w in wires)
    # Affichage > Jonctions: hidden on screen, still in the project
    assert ui.page.locator("#canvas .junction-dot").first.is_visible()
    ui.page.evaluate("document.getElementById('prefs-menu').hidden = false")
    ui.page.select_option("#pref-junction", "hidden")
    ui.wait(300)
    assert not ui.page.locator("#canvas .junction-dot").first.is_visible()
    ui.page.select_option("#pref-junction", "filled")
    ui.page.keyboard.press("Escape")
    ui.api("undo")
    assert len(ui.api("find_connections")["data"]) == n0


def test_distribution_folio_singleline_and_counterparts(ui):
    # folio 2 becomes a distribution diagram, its wires single-line 3P+N+PE
    assert ui.api("set_folio_type", {"diagram_id": "2", "type": "distribution", "conductors": "3P+N+PE"})["ok"]
    # same designation on both kinds of folio: linked, not a duplicate
    assert ui.api("rename_reference", {"device_id": H1, "new_designation": "K1"})["ok"]
    ui.page.reload()
    ui.wait(1800)
    assert ui.page.locator(".ex-folio .ex-kind", has_text="Distribution").count() == 1
    ui.folio("Signalisation")
    assert ui.page.locator("#canvas .sl-mark").count() > 0  # single-line marks drawn
    ui.select("K1")
    ui.wait(1200)
    go = ui.page.locator(".cp-section .cp-go")
    assert go.count() == 1 and "K1" in go.inner_text()
    go.click()
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Commande")
    assert ui.selected_refs() == ["K1"]


def test_symbol_editor_edit_create_place(ui):
    ui.select("K1")
    ui.wait(1200)
    ui.page.locator(".se-entry button").click()
    ui.wait(800)
    assert ui.page.query_selector("#se-backdrop")
    # add a terminal (tool B), then save: K1 follows (3 terminals, wires kept)
    ui.page.locator('.se-tool[data-tool="terminal"]').click()
    box = ui.page.locator("#se-canvas").bounding_box()
    ui.page.mouse.click(box["x"] + box["width"] * 0.8, box["y"] + box["height"] / 2)
    ui.wait(300)
    assert "terminal" in ui.page.inner_text(".se-list")
    n_wires = len(ui.api("find_connections")["data"])
    ui.page.click("#se-save")
    ui.wait(1800)
    assert not ui.page.query_selector("#se-backdrop")
    assert len(ui.device(K1)["terminals"]) == 3 and len(ui.api("find_connections")["data"]) == n_wires
    # a new symbol from the palette: draw a rectangle, save and place it
    ui.page.evaluate("(() => { const a = ['Capteur maison', 'B1']; window.prompt = () => a.shift(); })()")
    ui.page.click("#ps-new")
    ui.wait(1200)
    ui.page.locator('.se-tool[data-tool="rect"]').click()
    box = ui.page.locator("#se-canvas").bounding_box()
    ui.page.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.3)
    ui.page.mouse.down()
    ui.page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.6, steps=5)
    ui.page.mouse.up()
    ui.wait(300)
    ui.page.click("#se-place")
    ui.wait(1500)
    ui.page.mouse.move(*ui.screen(600, 420))  # the new symbol follows the mouse
    ui.wait(200)
    assert ui.page.locator("#canvas #place-ghost").count() == 1
    ui.click_scene(600, 420)
    ui.wait(2000)
    syms = {s["name"]: s for s in ui.api("list_project_symbols")["data"]}
    assert "Capteur maison" in syms and syms["Capteur maison"]["uses"] == 1
    b1 = [d for d in ui.api("find_device")["data"] if d["reference"] == "B1"]
    assert b1 and b1[0]["qet_type"] == syms["Capteur maison"]["uri"]
    parts = ui.api("get_symbol", {"uri": syms["Capteur maison"]["uri"]})["data"]["parts"]
    assert [p["tag"] for p in parts].count("rect") == 2  # starter box + the drawn one


def test_xrefs_drawn_and_conductor_editor(ui):
    # K1 (coil) shows its contact's position; clicking it jumps to C1 on folio 2
    link = ui.page.locator("#canvas .xref-master text.xref-link").first
    assert link.text_content().startswith("2-B3")
    link.click()
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Signalisation")
    assert ui.page.locator("#canvas .xref-slave text", has_text="(1-B2)").count() == 1
    # conductor editor: dashed red line, saved and drawn
    ui.folio("Commande")
    ui.page.evaluate("selectConductor('3-4')")
    ui.wait(600)
    ui.page.select_option('[data-cond="style"]', "line-style: dashed;")
    ui.page.fill('[data-cond="condsize"]', "2")
    ui.page.locator("#panel-inspector button.primary").click()
    ui.wait(1500)
    line = ui.page.locator('#canvas .conductor-line[data-cid="3-4"]')
    assert line.evaluate("e => e.style.strokeDasharray") and line.evaluate("e => e.style.strokeWidth") == "2"
    w = next(c for c in ui.api("find_connections")["data"] if c["id"] == "3-4")
    assert w["attrs"]["style"] == "line-style: dashed;" and w["attrs"]["condsize"] == "2"


def test_search_jumps_to_result(ui):
    ui.page.click('.panel-tab[data-panel="qet"]')
    ui.page.fill("#qet-search-q", "H1")
    ui.page.click("#qet-search-go")
    ui.wait(1000)
    ui.page.locator("#qet-output tbody tr").first.click()
    ui.wait(2000)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Signalisation")
    assert ui.selected_refs() == ["H1"]


def test_numbering_preview_then_apply(ui):
    ui.page.click('.panel-tab[data-panel="qet"]')
    ui.page.click("#qet-autonum-cond")
    ui.wait(1000)
    ui.page.click("#num-preview")
    ui.wait(1200)
    assert "→" in ui.page.inner_text("#num-result")
    before = [w["wire_number"] for w in ui.api("get_wiring_list")["data"]]
    assert before == ["1", "", "2", "3", "3"]  # preview changed nothing
    ui.page.click("#num-apply")
    ui.wait(1500)
    nums = {w["conductor_id"]: w["wire_number"] for w in ui.api("get_wiring_list")["data"]}
    assert nums["3-4"] == nums["0-1"] and nums["1-2"] == "101"


def test_terminal_strip_renumber(ui):
    ui.page.click('.panel-tab[data-panel="qet"]')
    ui.page.click('[data-qet="strips"]')
    ui.wait(1000)
    ui.page.click('[data-renum="X1"]')
    ui.wait(1500)
    assert ui.api("get_terminal_strips", {"strip": "X1"})["data"][0]["terminal_count"] == 2


def test_palette_add_symbol(ui):
    tile = ui.page.query_selector(".palette-tile")
    if tile is None:
        pytest.skip("symbols_catalog.json not present")
    tile.click()
    ui.page.fill("#add-label", "Q9")
    ui.page.click("#add-confirm")
    ui.wait(500)
    assert "Q9" not in ui.refs()  # not placed yet: attached to the mouse
    ui.page.mouse.move(*ui.screen(523, 331))
    ui.wait(200)
    assert ui.page.locator("#canvas #place-ghost").count() == 1  # preview under the cursor
    ui.page.keyboard.press("Space")  # rotate before placing
    ui.click_scene(523, 331)
    ui.wait(1500)
    q9 = next(d for d in ui.api("find_device")["data"] if d["reference"] == "Q9")
    dev = ui.device(q9["id"])
    assert (dev["x"], dev["y"], dev["orientation"]) == (520, 330, 1)  # where clicked, on the grid
    assert ui.page.locator("#canvas #place-ghost").count() == 0
    # Shift+click places and keeps placing, with the next designation; Escape stops
    tile.click()
    ui.page.fill("#add-label", "Q10")
    ui.page.click("#add-confirm")
    ui.wait(300)
    sx, sy = ui.screen(700, 330)
    ui.page.mouse.move(sx, sy)
    ui.page.keyboard.down("Shift")
    ui.page.mouse.click(sx, sy)
    ui.page.keyboard.up("Shift")
    ui.wait(1500)
    ui.click_scene(800, 330)
    ui.wait(1500)
    assert {"Q10", "Q11"} <= set(ui.refs())
    tile.click()
    ui.page.click("#add-confirm")
    ui.wait(300)
    ui.page.keyboard.press("Escape")
    n = len(ui.refs())
    ui.click_scene(900, 500)
    ui.wait(800)
    assert len(ui.refs()) == n
    # a catalog drop is embedded like a QET drop: its symbol can be edited
    ui.select("Q9")
    ui.wait(1200)
    assert ui.page.locator(".se-entry button").count() == 1
    ui.page.locator(".se-entry button").click()
    ui.wait(800)
    assert ui.page.query_selector("#se-backdrop")
    assert "terminal" in ui.page.inner_text(".se-list")


def test_print_and_exports(ui):
    with urllib.request.urlopen(f"{ui.base}/projects/{ui.pid}/print") as r:
        page = r.read().decode()
    assert page.count("<svg") == 2
    with urllib.request.urlopen(f"{ui.base}/projects/{ui.pid}/export?format=wiring") as r:
        assert r.read().decode().startswith("conductor_id;")


def test_inspector_layout_like_etap_design_tab(ui):
    # identity card, action tiles, compact position row (Enter / rotation apply)
    ui.select("K1")
    ui.wait(1200)
    assert ui.page.locator("#panel-inspector .ix-head .ix-thumb svg").count() == 1
    assert ui.page.locator("#panel-inspector .ix-tiles .qp-tile").count() == 6
    assert "Maître" in ui.page.inner_text("#panel-inspector .ix-chips")
    ui.page.fill("#ix-ref", "K7")
    ui.page.press("#ix-ref", "Enter")
    ui.wait(1500)
    assert ui.device(K1)["reference"] == "K7"
    ui.select("K7")
    ui.wait(1000)
    ui.page.select_option("#pos-rot", "1")
    ui.wait(1500)
    assert ui.device(K1)["orientation"] == 1
    ui.page.fill("#pos-x", "120")
    ui.page.press("#pos-x", "Enter")
    ui.wait(1500)
    assert ui.device(K1)["x"] == 120


def test_symbol_editor_window_resize_and_grid(ui):
    ui.select("K1")
    ui.wait(1200)
    ui.page.locator(".se-entry button").click()
    ui.wait(800)
    win = lambda: ui.page.evaluate("(() => { const r = document.querySelector('.se-win').getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()")  # noqa: E731
    x, y, w, h = win()
    # resize from the bottom-right corner, then move by the title bar
    c = ui.page.locator(".se-rz-se").bounding_box()
    ui.page.mouse.move(c["x"] + 5, c["y"] + 5)
    ui.page.mouse.down()
    ui.page.mouse.move(c["x"] - 300, c["y"] - 200, steps=6)
    ui.page.mouse.up()
    x2, y2, w2, h2 = win()
    assert abs((w - w2) - 305) < 8 and abs((h - h2) - 205) < 8 and (x2, y2) == (x, y)
    t = ui.page.locator(".se-head strong").bounding_box()
    ui.page.mouse.move(t["x"] + 4, t["y"] + 4)
    ui.page.mouse.down()
    ui.page.mouse.move(t["x"] + 84, t["y"] + 44, steps=5)
    ui.page.mouse.up()
    x3, y3, w3, h3 = win()
    assert abs(x3 - x2 - 80) < 3 and abs(y3 - y2 - 40) < 3 and (w3, h3) == (w2, h2)
    ui.page.click("#se-max")
    assert win()[2] == 1500
    ui.page.click("#se-max")
    assert abs(win()[2] - w3) < 2
    # grid: step, major lines, dots; snapping follows the grid step
    ui.page.click("#se-grid-btn")
    ui.page.fill("#se-g-step", "2")
    ui.page.press("#se-g-step", "Enter")
    ui.page.select_option("#se-g-style", "dots")
    assert ui.page.locator("#se-pat-min circle").count() == 4
    prefs = json.loads(ui.page.evaluate("localStorage.getItem('etapx.symbolEditor')"))
    assert prefs["grid"] == 2 and prefs["style"] == "dots" and prefs["win"]["w"] == round(w3)
    assert ui.page.evaluate("seSnap(7.3)") == 8 and ui.page.evaluate("seSnap(7.3, seTermStep())") == 10
    ui.page.uncheck("#se-g-snap")
    assert ui.page.evaluate("seSnap(7.33)") == 7.3
    ui.page.keyboard.press("Escape")
    ui.page.click("#se-cancel")
    ui.wait(300)
    assert not ui.page.query_selector("#se-backdrop")


def test_symbol_editor_panel_and_explorer_language(ui):
    ui.select("K1")
    ui.wait(1200)
    ui.page.locator(".se-entry button").click()
    ui.wait(800)
    panel = ui.page.locator("#se-panel")
    assert panel.locator(".ix-head .se-thumb").count() == 1 and panel.locator(".se-li").count() == 5
    ui.page.locator(".se-li", has_text="Borne").last.click()
    ui.page.locator('[data-orient="e"]').click()
    ui.wait(200)
    assert ui.page.evaluate("SE.data.parts[SE.sel].attrs.orientation") == "e"
    assert "on" in (ui.page.get_attribute('[data-orient="e"]', "class") or "")
    ui.page.fill('#se-panel [data-attr="x"]', "10")
    ui.page.press('#se-panel [data-attr="x"]', "Tab")
    assert ui.page.evaluate("SE.data.parts[SE.sel].attrs.x") == "10"
    ui.page.evaluate("setPref('lang', 'en')")
    ui.wait(300)
    assert "ELEMENT TYPE" in panel.inner_text().upper() and "Terminal" in panel.inner_text()
    ui.page.evaluate("closeSymbolEditor()")
    assert "+ New project" in ui.page.inner_text(".ex-add-project")


def test_cad_export_dxf_and_dwg_fallback(ui):
    assert ui.page.locator("#cad-export option").count() == 3
    with ui.page.expect_download() as dl:
        ui.page.select_option("#cad-export", "dxf")
    d = dl.value
    assert d.suggested_filename.endswith(".dxf") and "F1" in d.suggested_filename
    assert open(d.path(), "rb").read().startswith(b"  0\nSECTION")
    if not __import__("electra_backend.cad_export", fromlist=["x"]).converter_info()["available"]:
        # no DWG converter here: the user is offered the DXF (dialog accepted by the fixture)
        with ui.page.expect_download() as dl2:
            ui.page.select_option("#cad-export", "dwg")
        assert dl2.value.suggested_filename.endswith(".dxf")


def test_singleline_multiline_navigation(ui):
    assert ui.api("set_folio_type", {"diagram_id": "2", "type": "distribution"})["ok"]
    assert ui.api("rename_reference", {"device_id": H1, "new_designation": "K1"})["ok"]
    ui.page.reload()
    ui.wait(1800)
    ui.folio("Signalisation")
    # a ⇄ badge on the linked element; a click jumps to its counterpart, flashed
    badge = ui.page.locator(f'#canvas .dn-badge[data-id="{H1}"]')
    assert badge.count() == 1 and "missing" not in (badge.get_attribute("class") or "")
    badge.click()
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Commande")
    assert ui.selected_refs() == ["K1"] and ui.page.locator("#canvas .dn-flash").count() == 1
    # the way back
    assert "Signalisation" in ui.page.inner_text("#dn-back")
    ui.page.keyboard.press("Alt+ArrowLeft")
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Signalisation")
    assert not ui.page.query_selector("#dn-back")
    # U: from the selected element to its counterpart, then (nothing selected) back to the distribution folio
    ui.select("K1")
    ui.page.keyboard.press("u")
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Commande")
    ui.page.keyboard.press("Escape")
    ui.wait(300)
    ui.page.mouse.click(*ui.screen(900, 600))
    ui.wait(300)
    ui.page.keyboard.press("u")
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Signalisation")
    # the table of links in the EtapX Schematic tab
    ui.page.click('.panel-tab[data-panel="qet"]')
    ui.page.click('.qp-tile[data-dn="1"]')
    ui.wait(800)
    row = ui.page.locator(".dn-table tr", has_text="K1")
    assert row.count() == 1 and row.locator(".dn-place").count() == 2
    row.locator(".dn-place").nth(1).click()
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Commande")


def test_singleline_badges_can_be_hidden(ui):
    assert ui.api("set_folio_type", {"diagram_id": "2", "type": "distribution"})["ok"]
    assert ui.api("rename_reference", {"device_id": H1, "new_designation": "K1"})["ok"]
    ui.page.reload()
    ui.wait(1800)
    assert ui.page.locator("#canvas .dn-badge").count() > 0
    ui.page.evaluate("document.getElementById('prefs-menu').hidden = false")  # Preferences menu
    ui.page.select_option("#pref-dn-badges", "hidden")
    ui.page.evaluate("document.getElementById('prefs-menu').hidden = true")
    ui.wait(300)
    assert ui.page.locator("#canvas .dn-badge").count() == 0
    ui.page.reload()
    ui.wait(1800)
    assert ui.page.locator("#canvas .dn-badge").count() == 0  # remembered
    ui.page.mouse.click(*ui.screen(900, 600))
    ui.page.keyboard.press("Shift+U")
    ui.wait(300)
    assert ui.page.locator("#canvas .dn-badge").count() > 0 and ui.page.input_value("#pref-dn-badges") == "shown"


def test_synoptic_folios(ui):
    assert ui.api("set_element_info", {"device_id": S1, "informations": {"location": "+PUP1"}})["ok"]
    ui.page.reload()
    ui.wait(1800)
    ui.page.click(".ex-add-syn")
    ui.page.locator("#dn-menu button").first.click()  # architecture
    ui.wait(1800)
    cur = ui.page.locator(".ex-folio.current")
    assert "Synoptique" in cur.inner_text()
    assert "+PUP1" in ui.page.text_content("#canvas") and "+CAB1" in ui.page.text_content("#canvas")
    assert ui.page.locator("#canvas .syn-hot rect").count() == 2
    # a block opens the folio(s) of its elements, with them selected
    ui.page.locator("#canvas .syn-hot rect").nth(1).click()  # +PUP1: S1 only, on folio 1
    ui.wait(1500)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Commande")
    assert ui.selected_refs() == ["S1"]
    # back, then the synoptic follows the schematic (redraw from the ⋯ menu)
    ui.page.keyboard.press("Alt+ArrowLeft")
    ui.wait(1500)
    assert ui.api("set_element_info", {"device_id": K1, "informations": {"location": "+CAB9"}})["ok"]
    ui.row_action(".ex-folio.current", "Synoptique", "Redessiner")
    assert "+CAB9" in ui.page.text_content("#canvas") and ui.page.locator("#canvas .syn-hot rect").count() == 3


def test_synoptic_boxes_can_be_dragged(ui):
    assert ui.api("set_element_info", {"device_id": S1, "informations": {"location": "+PUP1"}})["ok"]
    r = ui.api("generate_synoptic", {"kind": "architecture"})
    did = r["data"]["diagram_id"]
    ui.page.reload()
    ui.wait(1800)
    ui.page.locator(".ex-folio", has_text="Synoptique").first.locator(".ex-name").click()
    ui.wait(1500)
    blk = next(b for b in ui.api("get_synoptic", {"diagram_id": did})["data"]["blocks"] if b["key"] == "+PUP1")
    ui.drag_scene(blk["x"] + 50, blk["y"] + 40, blk["x"] + 50 - 200, blk["y"] + 40 + 260)
    ui.wait(1800)
    moved = next(b for b in ui.api("get_synoptic", {"diagram_id": did})["data"]["blocks"] if b["key"] == "+PUP1")
    assert (moved["x"], moved["y"]) == (blk["x"] - 200, blk["y"] + 260)
    assert ui.page.locator(".ex-folio.current .ex-name").inner_text().endswith("Synoptique d'architecture")  # no jump
    ui.row_action(".ex-folio.current", "Synoptique", "Remettre")
    back = next(b for b in ui.api("get_synoptic", {"diagram_id": did})["data"]["blocks"] if b["key"] == "+PUP1")
    assert back["y"] == blk["y"]


# ---------------------------------------------------------------- EtapX Catalog module


def open_catalog(ui):
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="catalog"]')
    ui.wait(1200)


def cards(ui):
    return [c.get_attribute("data-fn") for c in ui.page.query_selector_all(".cat-card")]


def test_module_switcher_catalog_and_back(ui):
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Schematic"
    ui.page.click("#tbar-module")
    assert [e.get_attribute("data-module") for e in ui.page.query_selector_all(".tbar-mod-item")] == ["manage", "catalog", "insight", "design", "warehouse", "manufacturing"]
    ui.page.click("#tbar-module")
    open_catalog(ui)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Catalog"
    assert ui.page.is_visible("#catalog-view") and not ui.page.is_visible("#toolbar") and not ui.page.is_visible("#canvas")
    assert ui.page.inner_text(".tbar-tagline").startswith("Catalogue de fonctions électriques")
    # two tabs: the reference functions (default) and the typical schematics (the user's own)
    tab_n = lambda g: int(ui.page.inner_text(f'.cat-tab[data-cat-tab="{g}"] em'))
    assert ui.page.get_attribute('.cat-tab[data-cat-tab="ref"]', "aria-selected") == "true"
    assert ui.page.inner_text('.cat-tab[data-cat-tab="ref"]').startswith("Fonctions")
    assert ui.page.inner_text("#cat-new") == "Nouvelle fonction" and ui.page.is_visible("#cat-only-schema")
    assert ui.page.inner_text('.cat-tab[data-cat-tab="mine"]').startswith("Schémas types")
    ref_cards = cards(ui)
    assert {"ref.dol_starter", "ref.star_delta_starter", "ref.soft_starter", "ref.ups"} <= set(ref_cards)
    assert all(c.startswith("ref.") for c in ref_cards) and len(ref_cards) == tab_n("ref") >= 70
    assert ui.page.inner_text("#cat-title") == "Fonctions"
    # family counts follow the tab (and the filters); first row = all the families of the tab
    fams = lambda: {e.get_attribute("data-cat"): int(e.inner_text().split("\n")[-1])
                    for e in ui.page.query_selector_all(".cat-cat.fam")}
    assert sum(fams().values()) == tab_n("ref") == int(ui.page.inner_text('.cat-cat[data-cat=""] em'))
    ui.page.click('.cat-cat[data-cat="motors"]')
    assert len(cards(ui)) == fams()["motors"] and all(c.startswith("ref.") for c in cards(ui))
    assert all(t == "Moteurs et entraînements" for t in ui.page.eval_on_selector_all(
        ".cat-card .cat-chip", "els => els.map(e => e.textContent)"))
    assert ui.page.inner_text("#cat-title") == "Fonctions · Moteurs et entraînements"
    ui.page.check("#cat-only-schema")
    assert "ref.soft_starter" not in cards(ui) and "ref.star_delta_starter" in cards(ui)
    ui.page.uncheck("#cat-only-schema")
    # the typical schematics: the EtapX Catalog examples pack, no reference function
    ui.page.click('.cat-tab[data-cat-tab="mine"]')
    assert ui.page.get_attribute('.cat-tab[data-cat-tab="mine"]', "aria-selected") == "true"
    mine = cards(ui)
    assert len(mine) == tab_n("mine") >= 40 and not any(c.startswith("ref.") for c in mine)
    assert sum(fams().values()) == tab_n("mine") and ui.page.inner_text("#cat-title") == "Schémas types"
    # no "with a schematic only" filter there, and the creation button says "typical schematic"
    assert not ui.page.is_visible("#cat-only-schema")
    assert ui.page.inner_text("#cat-new") == "Nouveau schéma type"
    ui.page.click('.cat-tab[data-cat-tab="ref"]')
    ui.page.check("#cat-only-schema")
    ui.page.click('.cat-tab[data-cat-tab="mine"]')
    assert len(cards(ui)) == tab_n("mine") == len(mine)  # the filter does not apply to the typical schematics
    ui.page.click('.cat-tab[data-cat-tab="ref"]')
    ui.page.uncheck("#cat-only-schema")
    assert ui.page.inner_text("#cat-new") == "Nouvelle fonction"
    ui.page.fill("#cat-search", "24 VDC")
    assert "ref.psu_24vdc" in cards(ui)
    # back to the editor
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(700)
    assert ui.page.is_visible("#toolbar") and ui.page.is_visible("#canvas") and not ui.page.is_visible("#catalog-view")
    assert ui.page.inner_text(".tbar-tagline").startswith("Conception électrique intelligente")


def test_catalog_preview_by_default_then_insert_a_standard_function(ui):
    folios_before = len(ui.api("list_folios")["data"])
    open_catalog(ui)
    ui.page.click('.cat-card[data-fn="ref.psu_24vdc"]')
    ui.wait(1500)
    # the preview is shown as soon as the sheet opens, without changing the project
    assert ui.page.query_selector_all("#cat-thumbs img")
    assert len(ui.api("list_folios")["data"]) == folios_before
    ui.page.fill("#cat-f-psu_current", "10")
    ui.wait(1500)
    assert ui.page.query_selector_all("#cat-thumbs img")  # refreshed with the new value
    ui.page.click("#cat-insert")
    ui.wait(1500)
    assert "1 folio" in ui.page.inner_text("#cat-result")
    assert len(ui.api("list_folios")["data"]) == folios_before + 1
    ui.page.click("#cat-open")
    ui.wait(1500)
    assert ui.page.is_visible("#canvas")
    assert any("24" in e.inner_text() for e in ui.page.query_selector_all(".ex-folio"))  # explorer reloaded
    assert any(r["command"] and r["command"]["tool_name"] == "generate_circuit"
               for r in json.loads(urllib.request.urlopen(f"{ui.base}/projects/{ui.pid}/history").read())["data"]["history"])


def test_catalog_preview_holds_no_pending_change(ui):
    open_catalog(ui)
    ui.page.click('.cat-card[data-fn="ref.lighting_circuit"]')
    ui.wait(1500)
    assert ui.page.query_selector_all("#cat-thumbs img")
    hist = json.loads(urllib.request.urlopen(f"{ui.base}/projects/{ui.pid}/history").read())["data"]["history"]
    assert not any(r["command"] and r["command"]["tool_name"] == "generate_circuit" for r in hist)
    assert all(f["title"] != "Éclairage" for f in ui.api("list_folios")["data"])


def test_catalog_columns_are_resizable(ui):
    open_catalog(ui)
    assert ui.page.evaluate("window.electraCatalogDock.state().mode") == "left"
    ui.page.click('.cat-card[data-fn="ref.dol_starter"]')
    ui.wait(800)
    width = lambda sel: ui.page.eval_on_selector(sel, "e => Math.round(e.getBoundingClientRect().width)")
    for split, col, delta, grow in (("side", ".cat-side", 120, 120), ("detail", "#cat-detail", -100, 100)):
        before = width(col)
        box = ui.page.query_selector(f'.cat-split[data-split="{split}"]').bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + 200
        ui.page.mouse.move(x, y)
        ui.page.mouse.down()
        ui.page.mouse.move(x + delta / 2, y)
        ui.page.mouse.move(x + delta, y)
        ui.page.mouse.up()
        assert abs(width(col) - (before + grow)) <= 3, (split, before, width(col))
    saved = ui.page.evaluate("JSON.parse(localStorage.getItem('electra.catalog.cols'))")
    assert set(saved) == {"side", "detail"}
    ui.page.dblclick('.cat-split[data-split="side"]')
    assert width(".cat-side") == 240


def test_catalog_target_project_next_to_insert(ui):
    open_catalog(ui)
    # no project choice in the functions panel any more
    assert not ui.page.query_selector(".cat-dock #cat-project")
    ui.page.click('.cat-card[data-fn="ref.psu_24vdc"]')
    ui.wait(800)
    # the target project is chosen in the function sheet, next to "Insert into the project"
    assert ui.page.query_selector(".cat-insert-row #cat-insert") and ui.page.query_selector(".cat-insert-row #cat-project")
    assert ui.page.input_value("#cat-project") == ui.pid
    assert "Projet cible" in ui.page.inner_text(".cat-insert-proj")


def test_catalog_functions_panel_is_dockable(ui):
    open_catalog(ui)
    box = lambda sel: ui.page.query_selector(sel).bounding_box()
    view = box("#catalog-view")
    assert ui.page.inner_text(".cat-dock .dock-title").upper() == "FONCTIONS"
    assert abs(box(".cat-dock")["x"] - view["x"]) <= 2  # docked on the left by default
    # collapse / expand
    ui.page.click('.cat-dock [data-act="collapse"]')
    assert not ui.page.is_visible("#cat-categories")
    ui.page.click('.cat-dock [data-act="collapse"]')
    assert ui.page.is_visible("#cat-categories")
    # float, then back
    ui.page.click('.cat-dock [data-act="float"]')
    assert ui.page.evaluate("window.electraCatalogDock.state().mode") == "float"
    assert ui.page.eval_on_selector(".cat-dock", "e => getComputedStyle(e).position") == "fixed"
    assert box(".cat-main")["x"] - view["x"] <= 2  # the grid takes the whole width
    ui.page.dblclick(".cat-dock .dock-title")
    assert ui.page.evaluate("window.electraCatalogDock.state().mode") == "left"
    # drag the header to the right edge: docked on the right
    h = box(".cat-dock .dock-head")
    x, y = h["x"] + 40, h["y"] + h["height"] / 2
    ui.page.mouse.move(x, y)
    ui.page.mouse.down()
    ui.page.mouse.move(x + 200, y + 60)
    ui.page.mouse.move(view["x"] + view["width"] - 10, y + 60)
    ui.page.mouse.up()
    st = ui.page.evaluate("window.electraCatalogDock.state()")
    assert st["mode"] == "right"
    d = box(".cat-dock")
    assert abs(d["x"] + d["width"] - (view["x"] + view["width"])) <= 2 and box(".cat-main")["x"] < d["x"]
    assert ui.page.evaluate("JSON.parse(localStorage.getItem('electra.catalog.dock')).mode") == "right"
    # docked on the right, its splitter widens it to the left
    sp = box('.cat-split[data-split="side"]')
    sx, sy = sp["x"] + sp["width"] / 2, sp["y"] + 200
    ui.page.mouse.move(sx, sy)
    ui.page.mouse.down()
    ui.page.mouse.move(sx - 50, sy)
    ui.page.mouse.move(sx - 100, sy)
    ui.page.mouse.up()
    assert abs(box(".cat-dock")["width"] - (d["width"] + 100)) <= 3
    ui.page.dblclick('.cat-split[data-split="side"]')
    # still usable there: tabs and families
    ui.page.click('.cat-tab[data-cat-tab="mine"]')
    assert cards(ui) and not any(c.startswith("ref.") for c in cards(ui))
    # the design-side dock manager does not take it over
    assert not ui.page.query_selector("#sidebar-left .cat-dock")
    ui.page.evaluate("window.electraCatalogDock.reset()")


def test_function_without_schematic_says_so(ui):
    open_catalog(ui)
    ui.page.click('.cat-card[data-fn="ref.soft_starter"]')
    assert "Sans schéma" in ui.page.inner_text("#cat-detail")
    assert not ui.page.query_selector("#cat-thumbs") and not ui.page.query_selector("#cat-insert")
    assert "IEC 60947-4-2" in ui.page.inner_text("#cat-detail")


def test_variant_of_a_standard_function_create_edit_delete(ui):
    open_catalog(ui)
    ui.page.click('.cat-card[data-fn="ref.dol_starter"]')
    # a reference function is read-only: badge, note, no edit section
    detail = ui.page.inner_text("#cat-detail")
    assert "Lecture seule" in detail and "Paramètres pour l’insertion".upper() in detail.upper()
    assert not ui.page.query_selector("#cat-edit")
    ui.page.fill("#cat-f-power_kw", "11")
    ui.page.click("#cat-save-variant")
    ui.page.fill("#fn-name", "Convoyeur 11 kW")
    ui.page.click("#fn-ok")
    ui.wait(1000)
    lib = json.loads(urllib.request.urlopen(f"{ui.base}/library").read())
    mine = [f for f in lib["functions"] if f["name"] == "Convoyeur 11 kW"]
    assert len(mine) == 1 and mine[0]["kind"] == "variant" and mine[0]["defaults"]["power_kw"] == 11
    assert ui.page.input_value("#cat-f-power_kw") == "11"  # the new variant is selected
    assert "Lecture seule" not in ui.page.inner_text("#cat-detail") and ui.page.query_selector("#cat-edit")
    ui.page.fill("#cat-e-name", "Convoyeur principal")
    ui.page.click("#cat-e-save")
    ui.wait(800)
    assert "Convoyeur principal" in ui.page.inner_text("#cat-detail h3")
    ui.page.click("#cat-e-del")  # confirm() accepted by the fixture
    ui.wait(800)
    lib = json.loads(urllib.request.urlopen(f"{ui.base}/library").read())
    assert not [f for f in lib["functions"] if f["id"] == mine[0]["id"]]


def test_save_a_selection_as_function_and_insert_it_elsewhere(ui):
    ui.drag_scene(60, 40, 160, 175)  # rubber band around S1 + K1
    ui.wait(500)
    ui.page.click(".sel-save-fn")
    ui.page.fill("#fn-name", "Commande bouton + bobine")
    ui.page.select_option("#fn-family", "control")
    ui.page.click("#fn-ok")
    ui.wait(1000)
    assert "EtapX Catalog" in ui.page.inner_text("#status-bar")
    ui.page.click(".cat-status-link")  # "Voir dans EtapX Catalog"
    ui.wait(1500)
    assert "Commande bouton + bobine" in ui.page.inner_text("#cat-detail h3")
    folios = len(ui.api("list_folios")["data"])
    assert ui.page.query_selector_all("#cat-thumbs img")  # preview shown by default
    ui.page.click("#cat-insert")
    ui.wait(1500)
    new = ui.api("list_folios")["data"]
    assert len(new) == folios + 1
    assert sorted(ui.refs(new[-1]["id"])) == ["K2", "S2"]  # labels taken -> next free designations


def open_warehouse(ui):
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="warehouse"]')
    ui.wait(1200)


def test_functional_tree_in_data_warehouse_and_etap_design_panel(ui):
    # the tree is no longer in EtapX Catalog
    open_catalog(ui)
    assert not ui.page.query_selector('[data-cat-view="tree"]') and not ui.page.query_selector("#cat-tree-body")
    # third module: EtapX Model, same title bar, no editor toolbar
    open_warehouse(ui)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Model"
    assert ui.page.is_visible("#warehouse-view") and not ui.page.is_visible("#catalog-view")
    assert not ui.page.is_visible("#toolbar") and not ui.page.is_visible("#canvas")
    assert ui.page.is_visible("#tbar-module") and ui.page.inner_text(".tbar-tagline").startswith("Modèle électrique du projet")
    assert "Arbre" in ui.page.inner_text("#wh-views")
    ui.page.click('[data-wh-view="tree"]')
    ui.wait(500)
    text = ui.page.inner_text("#wh-tree-body")
    assert "=A1" in text and "+CAB1" in text
    ui.page.fill("#wh-search", "K1")
    assert {e.inner_text().split("\n")[0] for e in ui.page.query_selector_all("#wh-tree-body .fl-dev strong")} == {"K1"}
    ui.page.click('#wh-tree-body .fl-dev[data-dev="%s"]' % K1)
    ui.wait(1500)
    assert ui.page.is_visible("#canvas") and ui.page.inner_text("#tbar-module-name") == "EtapX Schematic"
    assert ui.page.query_selector(".device-row.selected") is not None
    # same tree in the EtapX Schematic panel of the editor
    ui.page.click('.panel-tab[data-panel="qet"]')
    ui.page.click('[data-qet="tree"]')
    ui.wait(800)
    assert "+CAB1" in ui.page.inner_text("#qet-output")
    ui.page.click('#qet-output .fl-dev[data-dev="%s"]' % H1)
    ui.wait(1500)
    assert "H1" in ui.selected_refs()


def test_save_selection_under_the_active_function(ui):
    # the function open in EtapX Catalog is the "active" one
    open_catalog(ui)
    ui.page.click('.cat-card[data-fn="ref.soft_starter"]')
    ui.wait(500)
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1200)
    ui.drag_scene(60, 40, 160, 175)  # S1 + K1
    ui.wait(500)
    assert "→" in ui.page.inner_text(".sel-save-fn")  # the tile names the active function
    ui.page.click(".sel-save-fn")
    assert ui.page.is_checked('input[name="fn-target"][value="active"]')
    assert ui.page.input_value("#fn-ref") == "ref.soft_starter" and ui.page.input_value("#fn-name")
    ui.page.click("#fn-ok")
    ui.wait(1000)
    lib = json.loads(urllib.request.urlopen(f"{ui.base}/library").read())
    mine = [f for f in lib["functions"] if f.get("reference_id") == "ref.soft_starter" and f["kind"] == "fragment"]
    assert len(mine) == 1 and mine[0]["has_schema"]
    size0 = mine[0]["fragment_size"]
    # that function is now active: a new selection replaces its schematic
    ui.page.click(".cat-status-link")
    ui.wait(1500)
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1200)
    ui.page.keyboard.press("Control+a")
    ui.wait(500)
    ui.page.click(".sel-save-fn")
    assert "Remplacer" in ui.page.inner_text(".fn-target")
    ui.page.click("#fn-ok")
    ui.wait(1000)
    lib = json.loads(urllib.request.urlopen(f"{ui.base}/library").read())
    again = [f for f in lib["functions"] if f.get("reference_id") == "ref.soft_starter" and f["kind"] == "fragment"]
    assert len(again) == 1 and again[0]["id"] == mine[0]["id"] and again[0]["fragment_size"] > size0
    # "Nouvelle fonction" is still possible
    ui.page.click(".sel-save-fn")
    ui.page.check('input[name="fn-target"][value="new"]')
    assert ui.page.input_value("#fn-name") == "" and ui.page.is_visible("#fn-family")
    ui.page.click("#fn-cancel")


def test_data_warehouse_is_remembered_and_follows_the_project(ui):
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Model" and ui.page.is_visible("#warehouse-view")
    opts = ui.page.eval_on_selector_all("#wh-project option", "els => els.map(e => e.textContent)")
    assert {"▣\u00a0qet_features", "▣\u00a0simple_motor_circuit"} <= set(opts)  # the 3DInsight project explorer
    ui.page.select_option("#wh-project", label="▣\u00a0simple_motor_circuit")
    ui.wait(800)
    ui.page.click('[data-wh-view="tree"]')
    ui.wait(400)
    assert "+CAB1" not in ui.page.inner_text("#wh-tree-body")
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1500)
    assert ui.page.is_visible("#canvas")  # back to the editor, on the project chosen in the warehouse
    assert ui.page.input_value("#project-select") == ui.page.evaluate("state.projectId")


def test_data_warehouse_project_explorer_like_3dinsight(ui):
    # a non-schematic EtapX Manage project with the opened project as its sub-project
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    dc = post("/manage/projects", {"title": "DC-001", "type": "manage"})["project"]["id"]
    post(f"/manage/projects/{ui.pid}/meta", {"parent_id": dc})
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    assert ui.page.eval_on_selector("#wh-project optgroup", "g => g.label") == "Projets (▣ schématique · ○ non schématique)"
    texts = ui.page.eval_on_selector_all("#wh-project option", "els => els.map(e => e.textContent)")
    i_dc = next(i for i, t in enumerate(texts) if "DC-001" in t)
    assert texts[i_dc].startswith("○") and "non schématique" in texts[i_dc]
    assert texts[i_dc + 1] == "\u00a0\u00a0\u00a0\u00a0└\u00a0▣\u00a0qet_features"  # the sub-project under its parent
    ui.page.select_option("#wh-project", dc)
    ui.wait(900)
    ui.page.click('[data-wh-view="tree"]')
    ui.wait(300)
    tree = ui.page.inner_text("#wh-tree-body")  # no schematic of its own: the tree of its sub-project
    assert "=A1" in tree and "Sous-projet : qet_features" in tree
    # installations can be created on a non-schematic project
    ui.page.click('[data-wh-view="plants"]')
    ui.page.click("#wh-new")
    ui.page.fill("#fn-code", "=DC")
    ui.page.click("#fn-ok")
    ui.wait(700)
    assert "=DC" in ui.page.inner_text("#wh-grid")  # a function of a non-schematic project
    # back to EtapX Schematic: a non-schematic project does not open in the editor
    assert ui.page.evaluate("window.electraWarehouse.projectId()") is None
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(1000)
    in_texts = ui.page.eval_on_selector_all("#in-project option", "els => els.map(e => e.textContent)")
    assert [t for t in in_texts if "DC-001" in t or "qet_features" in t or "simple_motor" in t] == texts  # same explorer


def test_data_warehouse_shows_the_sub_projects_functions_and_locations(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    dc = post("/manage/projects", {"title": "Data Center", "type": "manage"})["project"]["id"]
    post(f"/manage/projects/{ui.pid}/meta", {"parent_id": dc})
    post(f"/warehouse/projects/{dc}/locations/create", {"kind": "location", "code": "+SITE", "label": "Site"})
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    ui.page.select_option("#wh-project", dc)
    ui.wait(1200)
    ui.page.click('[data-wh-view="plants"]')
    assert "1 sous-projet(s)" in ui.page.inner_text("#wh-sub")
    card = '#wh-grid .cat-card[data-code="=A1"]'  # a function of the sub-project: edited here, in its sub-project
    assert "Sous-projet : qet_features" in ui.page.inner_text(card) and "6 appareil(s)" in ui.page.inner_text(card)
    assert ui.page.query_selector(card + ' [data-act="pick"]') and ui.page.query_selector(card + ' [data-act="edit"]')
    ui.page.click(card)
    ui.wait(300)
    assert ui.page.query_selector("#wh-act-edit") and "Définie dans le sous-projet « qet_features » : Modifier et Supprimer s’appliquent à ce sous-projet" in ui.page.inner_text("#wh-detail")
    # categories: this project / each sub-project
    ui.page.click('[data-wh-view="locs"]')
    assert sorted(c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")) == ["+CAB1", "+SITE"]
    ui.page.click('#wh-categories [data-cat="p:own"]')
    assert [c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")] == ["+SITE"]
    assert ui.page.query_selector('#wh-grid .cat-card[data-code="+SITE"] [data-act="edit"]')  # its own: editable
    ui.page.click(f'#wh-categories [data-cat="p:{ui.pid}"]')
    assert [c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")] == ["+CAB1"]
    # the search also finds the sub-project's ones; "Ouvrir le sous-projet" switches to it
    ui.page.click('#wh-categories [data-cat=""]')
    ui.page.fill("#wh-search", "cab1")
    ui.page.press("#wh-search", "Enter")
    ui.wait(300)
    ui.page.click('#wh-detail [data-open-project]')
    ui.wait(1500)
    assert ui.page.input_value("#wh-project") == ui.pid
    assert ui.page.query_selector('#wh-grid .cat-card[data-code="+CAB1"] [data-act="edit"]')  # editable there


def test_sub_project_records_are_edited_and_deleted_from_the_parent(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    def own_locs(pid):
        with urllib.request.urlopen(f"{ui.base}/warehouse/projects/{pid}/locations?scope=own") as r:
            return {l["code"]: l for l in json.loads(r.read())["locations"]}

    parent = post("/manage/projects", {"title": "KSU parent", "type": "manage"})["project"]["id"]
    twin = post("/manage/projects", {"title": "Twin child", "type": "manage"})["project"]["id"]
    post(f"/manage/projects/{twin}/meta", {"parent_id": parent})
    for code in ("+ARMA", "+ARMB", "+ARMC"):
        post(f"/warehouse/projects/{twin}/locations/create", {"kind": "location", "code": code})
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    ui.page.select_option("#wh-project", parent)
    ui.wait(1500)
    ui.page.click('[data-wh-view="locs"]')
    card = lambda c: f'#wh-grid .cat-card[data-code="{c}"]'
    # edit: the modal names the sub-project, the change is written there
    ui.page.click(card("+ARMA") + ' [data-act="edit"]')
    assert "sous-projet « Twin child »" in ui.page.inner_text("#fn-backdrop")
    ui.page.fill("#wh-e-label", "Armoire A")
    ui.page.click("#fn-ok")
    ui.wait(1200)
    assert own_locs(twin)["+ARMA"]["label"] == "Armoire A" and "+ARMA" not in own_locs(parent)
    # delete one, after a confirmation naming the sub-project
    ui.page.click(card("+ARMB") + ' [data-act="del"]')
    assert "sous-projet « Twin child »" in ui.page.inner_text("#fn-backdrop")
    ui.page.click("#fn-ok")
    ui.wait(1200)
    assert "+ARMB" not in own_locs(twin) and not ui.page.query_selector(card("+ARMB"))
    # delete a selection
    ui.page.click(card("+ARMA") + ' [data-act="pick"]')
    ui.page.click(card("+ARMC") + ' [data-act="pick"]')
    ui.page.click("#wh-sel-del")
    assert "Twin child" in ui.page.inner_text("#fn-backdrop")
    ui.page.click("#fn-ok")
    ui.wait(1500)
    assert not set(own_locs(twin)) & {"+ARMA", "+ARMC"}


def test_data_warehouse_says_when_there_is_no_data(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    empty = post("/manage/projects", {"title": "Empty project", "type": "manage"})["project"]["id"]
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    ui.page.select_option("#wh-project", empty)
    ui.wait(1200)
    ui.page.click('[data-wh-view="plants"]')
    text = ui.page.inner_text("#wh-grid")
    assert "Aucune fonction ni localisation" in text and "« Empty project » n’a pas encore de fonction (=) ni de localisation (+)." in text
    # the actions that fill the lists, then the projects included (one row per project, only what it holds)
    assert ui.page.is_visible("#wh-grid [data-empty-new]") and ui.page.inner_text("#wh-grid [data-empty-ai]").strip() == "etap AI assistant"
    assert ui.page.inner_text('#wh-diag .wh-prow[data-pid="%s"] .wh-prow-stats' % empty) == "Vide"
    assert ui.page.inner_text('#wh-diag .wh-prow[data-pid="%s"] .wh-prow-scene' % empty) == "Aucune scène 3D"
    ui.page.click("#wh-grid [data-empty-new]")
    assert ui.page.is_visible("#fn-code")
    ui.page.click("#fn-cancel")
    ui.page.click('[data-wh-view="locs"]')
    assert "Aucune fonction ni localisation" in ui.page.inner_text("#wh-grid")
    # a failure is shown as such, with a retry -- not as an empty project
    ui.page.route("**/warehouse/projects/*/locations", lambda route: route.fulfill(
        status=500, content_type="application/json", body=json.dumps({"ok": False, "errors": [{"code": "X", "message": "boom"}]})))
    ui.page.select_option("#wh-project", ui.pid)
    ui.wait(1200)
    assert "Impossible de charger les fonctions et localisations : boom" in ui.page.inner_text("#wh-grid")
    ui.page.unroute("**/warehouse/projects/*/locations")
    ui.page.click("#wh-retry")
    ui.wait(1200)
    assert ui.page.query_selector('#wh-grid .cat-card[data-code="+CAB1"]')


def test_data_warehouse_explains_devices_without_codes(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    with urllib.request.urlopen(f"{ui.base}/projects") as r:
        motor = next(p["id"] for p in json.loads(r.read())["projects"] if p["title"] == "simple_motor_circuit")
    dc = post("/manage/projects", {"title": "DC parent", "type": "manage"})["project"]["id"]
    post(f"/manage/projects/{motor}/meta", {"parent_id": dc})  # a schematic whose devices carry no = / + code
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    ui.page.select_option("#wh-project", dc)
    ui.wait(1500)
    ui.page.click('[data-wh-view="plants"]')
    grid = ui.page.inner_text("#wh-grid")
    n = int(ui.page.inner_text('[data-wh-view="tree"] em'))
    assert n > 0 and "Aucune fonction ni localisation" in grid
    assert f"{n} appareil(s) dans les schémas, mais aucun ne porte de fonction (=) ni de localisation (+)" in grid
    rows = ui.page.eval_on_selector_all("#wh-diag .wh-prow", "rs => rs.map(r => [r.querySelector('.wh-prow-name strong').innerText.trim(), r.querySelector('.wh-prow-stats').innerText.trim()])")
    assert rows[0][0] == "DC parent" and rows[1] == ["simple_motor_circuit", f"{n} appareil(s)"]
    ui.page.click('[data-wh-view="tree"]')
    ui.wait(1500)
    assert f"Ces {n} appareil(s) n’ont ni fonction (=) ni localisation (+)" in ui.page.inner_text("#wh-tree-body")
    ui.page.click('[data-wh-view="plants"]')
    ui.page.click(f'#wh-diag [data-diag-open="{motor}"]')
    ui.wait(1500)
    assert ui.page.input_value("#wh-project") == motor


def test_project_explorer_folds_and_unfolds(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    root = post("/manage/projects", {"title": "Fold Root", "type": "manage"})["project"]["id"]
    child = post("/manage/projects", {"title": "Fold Child", "type": "manage"})["project"]["id"]
    leaf = post("/manage/projects", {"title": "Fold Leaf", "type": "manage"})["project"]["id"]
    post(f"/manage/projects/{child}/meta", {"parent_id": root})
    post(f"/manage/projects/{leaf}/meta", {"parent_id": child})
    open_warehouse(ui)
    ui.page.evaluate("localStorage.removeItem('electra.xselect.unfolded')")
    ui.page.reload()
    ui.wait(2500)
    btn = "#warehouse-view .x-select"
    row = lambda v: f'.x-select-pop .x-select-opt[data-v="{v}"]'
    visible = lambda: ui.page.eval_on_selector_all(".x-select-pop .x-select-opt", "els => els.map(e => e.dataset.v)")
    ui.page.click(btn)
    ui.wait(200)
    # folded by default: a project with sub-projects shows a twisty and how many projects it hides
    assert root in visible() and child not in visible() and leaf not in visible()
    assert ui.page.get_attribute(row(root), "aria-expanded") == "false" and ui.page.inner_text(row(root) + " .x-select-n") == "+2"
    # clicking the twisty unfolds one level without choosing the project; the levels indent the rows
    cur = ui.page.evaluate("document.getElementById('wh-project').value")
    ui.page.click(row(root) + " .x-select-tw")
    ui.wait(150)
    assert ui.page.query_selector(".x-select-pop") is not None and ui.page.evaluate("document.getElementById('wh-project').value") == cur
    assert child in visible() and leaf not in visible() and ui.page.get_attribute(row(root), "aria-expanded") == "true"
    ui.page.click(row(child) + " .x-select-tw")
    ui.wait(150)
    assert leaf in visible() and ui.page.get_attribute(row(leaf), "aria-level") == "3"
    assert ui.page.query_selector(row(leaf) + " .x-select-tw.none") is not None
    ui.page.keyboard.press("Escape")
    # remembered after a reload
    ui.page.reload()
    ui.wait(2500)
    ui.page.click(btn)
    ui.wait(200)
    assert child in visible() and leaf in visible()
    # keyboard: <- folds the active node, -> unfolds it
    ui.page.hover(row(root))
    ui.page.focus(".x-select-pop .x-select-list")
    ui.page.keyboard.press("ArrowLeft")
    ui.wait(100)
    assert root in visible() and child not in visible()
    ui.page.keyboard.press("ArrowRight")
    ui.wait(100)
    assert child in visible() and leaf in visible()
    # fold all / unfold all
    ui.page.click('.x-select-fa[data-all="1"]')
    ui.wait(100)
    assert child not in visible() and root in visible()
    ui.page.click('.x-select-fa[data-all="0"]')
    ui.wait(100)
    assert leaf in visible()
    ui.page.click('.x-select-fa[data-all="1"]')
    ui.wait(100)
    # the filter shows every match, folded or not
    if ui.page.query_selector(".x-select-filter"):
        ui.page.fill(".x-select-filter", "Fold Leaf")
        ui.wait(100)
        assert visible() == [leaf]
        ui.page.fill(".x-select-filter", "")
        ui.wait(100)
        assert leaf not in visible()
    ui.page.keyboard.press("Escape")
    # the current project stays visible: its folded ancestors open when the list opens
    ui.page.select_option("#wh-project", leaf)
    ui.wait(1200)
    ui.page.click(btn)
    ui.wait(200)
    assert leaf in visible() and ui.page.get_attribute(row(leaf), "aria-selected") == "true"
    ui.page.keyboard.press("Escape")
    assert ui.page.evaluate("window.electraXSelect.unfolded()") == []


def _wh_locs(ui):
    with urllib.request.urlopen(f"{ui.base}/warehouse/projects/{ui.pid}/locations") as r:
        return json.loads(r.read())


def _wh_fns(ui):
    return {p["code"]: p for p in _wh_locs(ui)["plants"]}


def _wh_locs_by_code(ui):
    return {l["code"]: l for l in _wh_locs(ui)["locations"]}


def _upload_glb(ui, project_id):
    data = open(os.path.join(HERE, "fixtures", "atelier_demo.glb"), "rb").read()
    req = urllib.request.Request(f"{ui.base}/insight/models?project_id={project_id}", data=data, method="POST",
                                 headers={"Content-Type": "model/gltf-binary", "X-File-Name": "atelier_demo.glb"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())["model"]


def test_data_warehouse_has_the_catalog_ui(ui):
    open_warehouse(ui)
    # the catalog's layout: dockable panel with tabs and categories, cards, detail panel
    assert ui.page.is_visible("#warehouse-view .cat-dock .dock-head")
    tabs = ui.page.eval_on_selector_all("#wh-views .cat-tab", "els => els.map(e => [e.dataset.whView, e.textContent])")
    assert [t[0] for t in tabs] == ["plants", "locs", "tree"]
    assert tabs[0][1].startswith("Fonctions") and tabs[1][1].startswith("Localisations")  # IEC 81346 terms
    ui.page.click('[data-wh-view="plants"]')
    ui.wait(400)
    assert "à quoi servent les appareils" in ui.page.inner_text("#wh-sub").lower()
    assert ui.page.query_selector('#wh-grid .cat-card[data-code="=A1"]') is not None
    cats = ui.page.inner_text("#wh-categories")
    assert "Toutes les fonctions" in cats and "Utilisées dans le schéma" in cats and "Présentes dans +CAB1" in cats
    # the dock panel can dock right, like the catalog's
    ui.page.evaluate("window.electraWarehouse.dock.set('right')")
    assert "dock-right" in ui.page.get_attribute("#warehouse-view", "class")
    ui.page.evaluate("window.electraWarehouse.dock.set('left')")
    # right panel with tabs, like the editor's: "Inspecteur" opens on a card, "etap AI assistant" next to it
    assert "right-on" not in ui.page.get_attribute("#warehouse-view", "class")
    ui.page.click('#wh-grid .cat-card[data-code="=A1"]')
    ui.wait(300)
    assert "right-on" in ui.page.get_attribute("#warehouse-view", "class")
    assert ui.page.inner_text("#wh-rtab-inspector") == "Inspecteur" and "on" in ui.page.get_attribute("#wh-rtab-inspector", "class")
    assert ui.page.is_visible("#wh-detail") and "+CAB1" in ui.page.inner_text("#wh-cross")
    ui.page.click("#wh-rtab-ai")  # the assistant tab, same panel
    ui.wait(1200)
    assert ui.page.is_visible("#wh-ai-slot #panel-assistant") and not ui.page.is_visible("#wh-detail")
    ui.page.click('#wh-grid .cat-card[data-code="=A1"]')  # selecting a card brings the inspector back
    ui.wait(300)
    assert ui.page.is_visible("#wh-detail") and not ui.page.is_visible("#wh-ai-slot")
    ui.page.click("#wh-close")  # × of the record: no selection, the inspector stays
    assert "Sélectionnez une fonction ou une localisation" in ui.page.inner_text("#wh-detail")
    ui.page.click("#wh-right-close")  # × of the panel
    assert "right-on" not in ui.page.get_attribute("#warehouse-view", "class")
    # locations tab: independent of the functions; a category per function present
    ui.page.click('[data-wh-view="locs"]')
    ui.wait(300)
    assert "où les appareils sont montés" in ui.page.inner_text("#wh-sub").lower()
    assert "Contenant =A1" in ui.page.inner_text("#wh-categories")
    assert ui.page.query_selector('#wh-grid .cat-card[data-code="+CAB1"]') is not None


def test_data_warehouse_a_location_holds_several_functions(ui):
    ui.api("set_element_info", {"device_id": H1, "informations": {"plant": "=SECOURS"}})
    open_warehouse(ui)
    ui.page.click('[data-wh-view="locs"]')
    ui.page.click('#wh-grid .cat-card[data-code="+CAB1"]')
    ui.wait(300)
    cross = ui.page.inner_text("#wh-cross")
    assert "=A1" in cross and "=SECOURS" in cross  # one cabinet, two functions
    ui.page.click('#wh-cross [data-goto="=SECOURS"]')  # to the function
    ui.wait(300)
    assert ui.page.evaluate("window.electraWarehouse.state().tab") == "plants"
    assert "+CAB1" in ui.page.inner_text("#wh-cross")


def test_data_warehouse_create_edit_delete_functions_and_locations(ui):
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    # create a function (modal, like "Nouvelle fonction" in the catalog), with its definition
    ui.page.click("#wh-new")
    assert ui.page.inner_text("#fn-title") == "Nouvelle fonction"
    assert "à quoi servent les appareils" in ui.page.inner_text("#fn-backdrop")
    ui.page.fill("#fn-code", "=REFROID")
    ui.page.fill("#fn-label", "Refroidissement")
    ui.page.click("#fn-ok")
    ui.wait(700)
    assert _wh_fns(ui)["=REFROID"]["label"] == "Refroidissement"
    assert "=REFROID" in ui.page.inner_text("#wh-detail")  # the new one is shown
    # create a location: no function to choose (independent aspects)
    ui.page.click('[data-wh-view="locs"]')
    ui.page.click("#wh-new")
    assert not ui.page.query_selector("#fn-plant")
    ui.page.fill("#fn-code", "+TGBT")
    ui.page.click("#fn-ok")
    ui.wait(700)
    assert "+TGBT" in _wh_locs_by_code(ui)
    # edit (Modifier, in the inspector): label, no change to the schematic
    ui.page.click('#wh-grid .cat-card[data-code="+CAB1"]')
    ui.wait(300)
    ui.page.click("#wh-act-edit")
    assert ui.page.inner_text("#fn-title") == "Modifier la localisation +CAB1"
    assert not ui.page.query_selector("#wh-e-ref")  # a location has no reference function
    ui.page.fill("#wh-e-label", "Armoire 1")
    ui.page.click("#fn-ok")
    ui.wait(700)
    assert _wh_locs_by_code(ui)["+CAB1"]["label"] == "Armoire 1" and not ui.page.query_selector("#fn-backdrop")
    # rename a location in use: confirmation, then a pipeline revision on the elements
    ui.page.click("#wh-act-edit")
    ui.page.fill("#wh-e-code", "+CAB9")
    ui.page.click("#fn-ok")
    ui.wait(600)
    assert "6 appareil(s) et 2 folio(s)" in ui.page.inner_text("#fn-backdrop")
    ui.page.click("#fn-ok")
    ui.wait(900)
    tree = ui.api("get_function_location_tree")["data"]["plants"]
    assert [(p["plant"], [l["location"] for l in p["locations"]]) for p in tree] == [("=A1", ["+CAB9"])]
    # delete a location in use: its elements are reassigned first (modal)
    ui.page.click("#wh-act-del")
    ui.wait(400)
    ui.page.select_option("#wh-del-target", "+TGBT")
    ui.page.click("#fn-ok")
    ui.wait(1000)
    locs = _wh_locs_by_code(ui)
    assert "+CAB9" not in locs and locs["+TGBT"]["devices"] == 6
    # edit a function from its card (pencil): label, description and a reference function of the catalogue
    ui.page.click('[data-wh-view="plants"]')
    card = '#wh-grid .cat-card[data-code="=REFROID"]'
    ui.page.hover(card)
    ui.page.click(card + ' [data-act="edit"]')
    ui.wait(600)
    assert ui.page.inner_text("#fn-title") == "Modifier la fonction =REFROID"
    ui.page.fill("#wh-e-desc", "Groupe froid de l'atelier")
    ui.page.click("#fn-ok")
    ui.wait(700)
    fn = _wh_fns(ui)["=REFROID"]
    assert fn["description"] == "Groupe froid de l'atelier" and fn["origin"] == ""
    ui.page.click("#wh-act-edit")
    ui.wait(400)
    ui.page.select_option("#wh-e-ref", "ref.hvac_unit_feeder")
    ui.page.click("#fn-ok")
    ui.wait(700)
    fn = _wh_fns(ui)["=REFROID"]
    assert fn["origin"] == "reference" and fn["label"] == "Alimentation groupe CVC / pompe à chaleur"
    # rename a function not in use: no confirmation
    ui.page.click("#wh-act-edit")
    ui.page.fill("#wh-e-code", "=FROID")
    ui.page.click("#fn-ok")
    ui.wait(700)
    assert "=FROID" in _wh_fns(ui) and "=REFROID" not in _wh_fns(ui)
    # delete a function without devices, from its card (bin): confirmation in a modal
    card = '#wh-grid .cat-card[data-code="=FROID"]'
    ui.page.hover(card)
    ui.page.click(card + ' [data-act="del"]')
    ui.wait(400)
    assert ui.page.inner_text("#fn-title") == "Supprimer la fonction =FROID"
    ui.page.click("#fn-ok")
    ui.wait(800)
    assert "=FROID" not in _wh_fns(ui)
    # a function in use: reassignment of its devices to another function
    ui.page.click('#wh-grid .cat-card[data-code="=A1"]')
    ui.wait(300)
    ui.page.click("#wh-act-del")
    ui.wait(400)
    assert ui.page.query_selector("#wh-del-target") is None and "créez-en une" in ui.page.inner_text("#fn-backdrop")
    ui.page.click("#fn-cancel")
    assert "=A1" in _wh_fns(ui)


def test_data_warehouse_uses_the_project_3d_scene(ui):
    # no GLB to pick: the 3D scene is the model associated with the project
    open_warehouse(ui)
    ui.page.click('[data-wh-view="locs"]')
    assert "Aucune scène 3D" in ui.page.inner_text("#wh-scene-bar")
    model = _upload_glb(ui, ui.pid)
    ui.page.click('[data-wh-view="locs"]')  # re-render after a reload of the data
    open_warehouse(ui)
    assert "atelier_demo.glb" in ui.page.inner_text("#wh-scene-bar")
    assert not ui.page.query_selector("#warehouse-view input[type=file]")  # nothing to pick
    # +CAB1 is shown on the object named like it, found automatically
    ui.page.click('#wh-grid .cat-card[data-code="+CAB1"]')
    ui.wait(300)
    assert "=A1+CAB1 Armoire électrique" in ui.page.inner_text("#wh-scene")
    loc = _wh_locs_by_code(ui)["+CAB1"]
    assert loc["object"]["auto"]
    # another object can be chosen (Modifier)
    ui.page.click("#wh-act-edit")
    ui.page.select_option("#wh-e-object", "Moteur M1")
    ui.page.click("#fn-ok")
    ui.wait(700)
    assert _wh_locs_by_code(ui)["+CAB1"]["object"]["name"] == "Moteur M1"
    # "Ouvrir dans 3DInsight" opens the project's model, on that object
    ui.page.click("#wh-scene-show")
    ui.wait(1800)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX 3DInsight"
    st = ui.page.evaluate("window.electraInsight.state()")
    assert st["modelId"] == model["id"] and st["selected"] is not None


def test_data_warehouse_identifies_functions_from_the_3d_scene(ui):
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    assert not ui.page.is_visible("#wh-identify")  # no 3D scene yet
    _upload_glb(ui, ui.pid)
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    assert ui.page.inner_text("#wh-identify") == "Identifier depuis la scène 3D"
    ui.page.click("#wh-identify")
    ui.wait(1200)
    modal = ui.page.locator(".wh-id-modal")
    assert "Skid pompe P1" in modal.inner_text() and "Spécifique projet" in modal.inner_text()
    assert "Pompe commandée par niveaux (70 %)" in modal.inner_text()
    assert ui.page.is_checked('.wh-id-row[data-key="plant:3"] .wh-id-check')
    assert ui.page.is_disabled('.wh-id-row[data-key="location:2"] .wh-id-check')  # +CAB1 already on its object
    assert "=PU1" not in _wh_fns(ui)  # a proposal: nothing written yet
    ui.page.fill('.wh-id-row[data-key="plant:3"] .wh-id-code', "=POMPAGE")
    ui.page.click("#wh-id-ok")
    ui.wait(1500)
    # the analysis is in the page (not a pop-up): shown again with the new statuses, then closed
    assert ui.page.is_visible("#wh-analysis") and not ui.page.is_visible("#wh-grid")
    ui.page.click("#wh-id-close2")
    assert not ui.page.is_visible("#wh-analysis") and ui.page.is_visible("#wh-grid")
    fn = _wh_fns(ui)["=POMPAGE"]
    assert fn["origin"] == "project" and fn["object"]["name"] == "Skid pompe P1"
    assert _wh_locs_by_code(ui)["+ATELIER"]["object"]["name"] == "Atelier"
    card = ui.page.locator('#wh-grid .cat-card[data-code="=POMPAGE"]')
    # linked to its 3D object: the "Digital twin" chip opens it (no separate "3D" chip, user 2026-11-13)
    assert "Spécifique projet" in card.inner_text() and card.locator(".wh-src-chip.scene3d[data-scene]").count() == 1
    assert card.locator(".wh-3d").count() == 0
    # the origin of the identification on the cards: 3D scene / schematic
    assert ui.page.get_attribute('#wh-grid .cat-card[data-code="=POMPAGE"] .wh-src-chip', "data-src") == "scene3d"
    assert "Digital twin" in ui.page.inner_text('#wh-grid .cat-card[data-code="=POMPAGE"] .wh-src')
    # the inspector keeps the proposal: justification + reference functions to choose from
    card.click()
    ui.wait(400)
    assert "proposition (scène 3d)" in ui.page.inner_text("#wh-prop").lower()
    assert "spécifique au projet" in ui.page.inner_text("#wh-prop .wh-prop-why")
    ui.page.click('#wh-cands [data-ref="ref.booster_pump"]')
    ui.wait(1200)
    fn = _wh_fns(ui)["=POMPAGE"]
    assert fn["origin"] == "reference" and fn["label"] == "Surpresseur sur pressostat"
    assert "Référence" in ui.page.inner_text('#wh-grid .cat-card[data-code="=POMPAGE"]')
    ui.page.click('#wh-categories [data-cat="ref"]')
    assert [c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")] == ["=POMPAGE"]


def test_identification_dialog_lists_every_domain_with_multiple_selection(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    env = post("/admin/environments", {"code": "IDDOM", "name": "IDDOM", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "equipment", "match": "prefix", "pattern": "moteur"},
        {"domain": "mechanic", "kind": "accessory", "match": "prefix", "pattern": "châssis"},
        {"domain": "system", "kind": "function", "match": "contains", "pattern": "pompe"}]}}})
    env_id = (env.get("environment") or env)["id"]
    post(f"/admin/projects/{ui.pid}", {"env_id": env_id})
    try:
        _upload_glb(ui, ui.pid)
        open_warehouse(ui)
        ui.page.click('[data-wh-view="plants"]')
        ui.page.click("#wh-identify")
        ui.wait(1500)
        m = ui.page.locator(".wh-id-modal")
        # three domains, each with its groups, every item with its justification
        assert [d.get_attribute("data-dom") for d in ui.page.query_selector_all(".wh-id-dom")][:3] == ["system", "electric", "mechanic"]
        motor = '.wh-id-dom[data-dom="electric"] .wh-id-row:has-text("Moteur M1")'
        chassis = '.wh-id-dom[data-dom="accessory"] .wh-id-row:has-text("Châssis")'
        assert ui.page.is_visible(motor) and ui.page.is_visible(chassis)
        assert "E1" in ui.page.inner_text(motor) and "Fonction : =" in ui.page.inner_text(motor)
        ui.page.click(motor + " .wh-id-why summary")
        assert "règle d'analyse des tags E1" in ui.page.inner_text(motor + " .wh-id-why p")
        # the proposal: the new items are checked; the counter and the button follow the selection
        assert ui.page.is_checked(motor + " .wh-id-check") and ui.page.is_checked(chassis + " .wh-id-check")
        n0 = int(ui.page.inner_text("#wh-id-ok").split("(")[1].rstrip(")"))
        assert n0 >= 3
        # a group box deselects the whole group; a click on the row checks it again
        ui.page.click('.wh-id-dom[data-dom="accessory"] .wh-id-grp .wh-id-gchk')
        assert not ui.page.is_checked(chassis + " .wh-id-check")
        ui.page.click(chassis + " strong")
        assert ui.page.is_checked(chassis + " .wh-id-check")
        # none / all / the proposal, and Shift+click ranges
        ui.page.click('[data-id-act="none"]')
        assert ui.page.inner_text("#wh-id-ok").endswith("(0)")
        boxes = ui.page.query_selector_all(".wh-id-row:not([hidden]) .wh-id-check:not([disabled])")
        boxes[0].click()
        boxes[-1].click(modifiers=["Shift"])
        assert all(b.is_checked() for b in ui.page.query_selector_all(".wh-id-row .wh-id-check:not([disabled])"))
        ui.page.click('[data-id-act="prop"]')
        assert ui.page.inner_text("#wh-id-ok").endswith(f"({n0})")
        # the filter
        ui.page.fill("#wh-id-q", "moteur")
        ui.wait(100)
        assert ui.page.is_visible(motor) and not ui.page.is_visible('.wh-id-row[data-key="location:0"]')
        assert not ui.page.is_visible(chassis)
        ui.page.fill("#wh-id-q", "")
        # validate: the objects are recorded as validated, the functions / locations created
        ui.page.click("#wh-id-ok")
        ui.wait(1500)
        assert "objet(s) validé(s)" in ui.page.inner_text("#warehouse-view")
        ui.page.click("#wh-identify")
        ui.wait(1500)
        assert "Déjà validé" in ui.page.inner_text(motor)
        assert not ui.page.is_checked(motor + " .wh-id-check")
        ui.page.check("#wh-id-hideold")
        assert not ui.page.is_visible(motor)
        ui.page.click("#wh-id-close2")
    finally:
        post(f"/admin/projects/{ui.pid}", {"env_id": ""})


def test_identification_proposal_can_be_associated_with_another_known_code(ui):
    _upload_glb(ui, ui.pid)
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    ui.page.click("#wh-identify")
    ui.wait(1500)
    row = '.wh-id-row[data-key="plant:3"]'
    assert ui.page.input_value(row + " .wh-id-code") == "=PU1"
    # the list of the known codes: existing in the project, other proposals of this analysis
    ui.page.click(row + " .wh-id-assoc")
    groups = ui.page.eval_on_selector_all(row + " .wh-id-assoc optgroup", "gs => gs.map(g => [g.label, [...g.children].map(o => o.value)])")
    assert ["Existantes dans le projet", ["=A1"]] in groups
    ui.page.select_option(row + " .wh-id-assoc", "=A1")
    assert ui.page.input_value(row + " .wh-id-code") == "=A1" and ui.page.is_checked(row + " .wh-id-check")
    assert "Associée à =A1" in ui.page.inner_text(row + " .wh-id-assoc-done")
    # back to the proposal
    ui.page.select_option(row + " .wh-id-assoc", "")
    assert ui.page.input_value(row + " .wh-id-code") == "=PU1" and not ui.page.is_visible(row + " .wh-id-assoc-done")
    ui.page.select_option(row + " .wh-id-assoc", "=A1")
    ui.page.click("#wh-id-ok")
    ui.wait(1500)
    fns = _wh_fns(ui)
    assert "=PU1" not in fns and fns["=A1"]["object"]["name"] == "Skid pompe P1"
    # remembered: the next identification proposes =A1 for that object, and says why
    ui.page.click("#wh-identify")
    ui.wait(1500)
    assert ui.page.input_value(row + " .wh-id-code") == "=A1" and "Déjà associée" in ui.page.inner_text(row)
    ui.page.click("#wh-id-close2")


def test_tree_shows_the_identified_3d_objects_by_function_or_location(ui):
    def post(path, body):
        req = urllib.request.Request(ui.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    _upload_glb(ui, ui.pid)
    post(f"/warehouse/projects/{ui.pid}/identify/apply", {"lang": "fr"})  # +ATELIER, =PU1 created from the 3D scene
    # the locations "in progress": their objects are attached to them (rule 2026-11-13: no status, nothing attached)
    lc = post("/lifecycles", {"name": "Loc tree e2e", "states": [{"key": "wip", "label": "En cours", "category": "in_progress", "initial": True}],
                              "transitions": []})
    post("/lifecycles/assign", {"object_type": "location", "lifecycle_id": (lc.get("lifecycle") or lc)["id"]})
    open_warehouse(ui)
    ui.page.evaluate("localStorage.removeItem('electra.wh.treeMode')")
    ui.page.reload()
    ui.wait(2500)
    ui.page.click('[data-wh-view="tree"]')
    ui.wait(1500)
    body = "#wh-tree-body"
    # by function: =PU1 -> +ATELIER -> its 3D objects (the skid, the motor...), next to the schematic's =A1 -> +CAB1 -> devices
    pu1 = ui.page.locator(body + ' > details.fl-big:has(> summary .fl-code:text-is("=PU1"))')
    assert "+ATELIER" in pu1.inner_text() and "Skid pompe P1" in pu1.inner_text() and "Objet 3D" in pu1.inner_text()
    assert "Digital twin" in pu1.locator("summary").first.inner_text()  # origin of the record
    # the leaves are classified: objects carrying the code, components, schematic devices...
    groups = ui.page.eval_on_selector_all(body + " .fl-grp", "gs => gs.map(g => g.dataset.group)")
    assert {"object", "component", "devices"} <= set(groups)
    assert not ui.page.query_selector(body + " .wh-tree-none")  # nothing left unattached here
    a1 = ui.page.locator(body + ' > details.fl-big:has(> summary .fl-code:text-is("=A1"))')
    assert "+CAB1" in a1.inner_text() and "K1" in a1.inner_text()
    assert "Appareils du schéma" in a1.inner_text() and "Objets 3D portant le code" in pu1.inner_text()
    # by location: +ATELIER -> its own object and =PU1 with its objects; +CAB1 -> =A1 -> devices
    ui.page.click('[data-tree-mode="loc"]')
    ui.wait(300)
    at = ui.page.locator(body + ' > details.fl-big:has(> summary .fl-code:text-is("+ATELIER"))')
    assert "Atelier" in at.inner_text() and "=PU1" in at.inner_text() and "Skid pompe P1" in at.inner_text()
    # (+CAB1 may be shown inside the location it is included in -- hierarchical location, 2026-11-16)
    cab = ui.page.locator(body + ' details.fl-big:has(> summary .fl-code:text-is("+CAB1"))').first
    assert "=A1" in cab.inner_text() and "K1" in cab.inner_text()
    assert ui.page.evaluate("localStorage.getItem('electra.wh.treeMode')") == "loc"
    # the search filters the objects too; a 3D object opens EtapX 3DInsight
    ui.page.fill("#wh-search", "skid")
    ui.wait(300)
    assert [b.inner_text().split("\n")[0].strip() for b in ui.page.query_selector_all(body + " .fl-obj")] == ["Skid pompe P1"]
    ui.page.fill("#wh-search", "")
    ui.page.click('[data-tree-mode="fn"]')
    post("/lifecycles/assign", {"object_type": "location", "lifecycle_id": ""})


def test_tree_terminal_strip_shows_all_its_terminals_in_the_tree_and_in_3d(ui):
    model = _upload_glb(ui, ui.pid)
    strip = {"name": "X1", "index": 4, "kind": "terminal_strip", "domain": "electric", "count": 2, "model_id": model["id"],
             "project_id": ui.pid, "function": "", "parts": [{"index": 4, "name": "Châssis"}, {"index": 5, "name": "Moteur M1"},
                                                              {"index": 99, "name": "X1:3"}]}
    body = json.dumps({"ok": True, "truncated": False, "members": {"plant": {}, "none": [], "location": {"+CAB1": [
        strip, {"name": "Moteur M1", "index": 5, "kind": "terminal", "domain": "electric", "model_id": model["id"], "project_id": ui.pid}]}}})
    ui.page.route("**/warehouse/projects/*/members", lambda route: route.fulfill(status=200, content_type="application/json", body=body))
    try:
        open_warehouse(ui)
        ui.page.evaluate("localStorage.setItem('electra.wh.treeMode', 'loc')")
        ui.page.reload()
        ui.wait(2500)
        ui.page.click('[data-wh-view="tree"]')
        ui.wait(1500)
        li = "#wh-tree-body .fl-strip"
        assert ui.page.inner_text(li + " > .fl-obj").startswith("X1")
        assert "Description inconnue" in ui.page.inner_text(li + " > .fl-obj")  # no Description: said (2026-11-16)
        # its terminals are listed inside it (and not a second time on their own)
        ui.page.click(li + " .fl-parts > summary")
        assert [b.inner_text().split("\n")[0].strip() for b in ui.page.query_selector_all(li + " .fl-parts .fl-obj")] == ["Moteur M1", "X1:3"]
        assert not ui.page.query_selector('#wh-tree-body .fl-grp[data-group="terminal"]')
        # the whole strip at once in 3D: every terminal highlighted
        ui.page.click(li + " > .fl-obj")
        ui.wait(2500)
        assert ui.page.evaluate("window.electraInsight.group()") == [4, 5]  # the objects of the model (X1:3 absent)
        assert ui.page.evaluate("window.electraInsight.state().selected") == 4
        assert sorted(ui.page.eval_on_selector_all(".in-node.on", "els => els.map(e => +e.dataset.node)")) == [4, 5]  # its tree rows too
        # one terminal of the strip: that terminal only (user 2026-11-13)
        ui.page.evaluate("window.electraSetModule('warehouse')")
        ui.wait(1200)
        if not ui.page.is_visible(li + " .fl-parts .fl-obj"):
            ui.page.click(li + " .fl-parts > summary")
        ui.page.click(li + ' .fl-parts .fl-obj[data-obj-index="5"]')
        ui.wait(2500)
        assert ui.page.evaluate("window.electraInsight.group()") == []
        assert ui.page.evaluate("window.electraInsight.state().selected") == 5
        assert ui.page.eval_on_selector_all(".in-node.on", "els => els.map(e => +e.dataset.node)") == [5]
    finally:
        ui.page.unroute("**/warehouse/projects/*/members")
        ui.page.evaluate("localStorage.removeItem('electra.wh.treeMode')")
        ui.page.evaluate("window.electraSetModule('warehouse')")


def test_lifecycle_is_applied_to_business_objects_from_its_own_page(ui):
    def get(path):
        with urllib.request.urlopen(ui.base + path) as r:
            return json.loads(r.read())

    ov = get("/lifecycles")
    ov = ov.get("overview", ov)
    bo = next(l for l in ov["lifecycles"] if l["name"].startswith("Objet métier"))
    ui.page.on("dialog", lambda d: d.accept())
    ui.page.evaluate("id => window.electraLifecycle.openEditor({ lifecycle: id })", bo["id"])
    ui.wait(800)
    box = "#lcx-apply"
    # the object types, business objects first, each with its current lifecycle
    assert "objets métier" in ui.page.inner_text(box + ' .lcx-apply-g[data-group="business"]').lower()
    assert ui.page.query_selector(box + ' [data-apply="part"]') and ui.page.query_selector(box + ' [data-apply="location"]')
    ui.page.check(box + ' [data-apply="part"]')
    ui.wait(800)
    ov2 = get("/lifecycles")
    ov2 = ov2.get("overview", ov2)
    assert ov2["assignments"].get("part") == bo["id"]
    assert ui.page.is_checked(box + ' [data-apply="part"]')
    card = f'#lcx-list [data-lid="{bo["id"]}"]'
    assert "Matériel du catalogue" in ui.page.inner_text(card)  # the list says where it is used
    ui.page.uncheck(box + ' [data-apply="part"]')
    ui.wait(800)
    ov3 = get("/lifecycles")
    ov3 = ov3.get("overview", ov3)
    assert not ov3["assignments"].get("part")
    ui.page.click("#lcx-close")


def test_tree_reports_business_objects_without_a_valid_location_by_reason(ui):
    mk = lambda name, reason: {"name": name, "index": None, "kind": "terminal_strip", "domain": "electric", "model_id": "m", "project_id": ui.pid,
                               "function": "", "location": reason.get("location", ""), "reason": reason}
    none = [mk("BORNIER_A", {"code": "no_tag"}), mk("BORNIER_B_+ARMX", {"code": "missing", "location": "+ARMX"}),
            mk("BORNIER_C_+CAB1", {"code": "state", "location": "+CAB1", "state": "Brouillon", "labels": {"fr": "Brouillon"}})]
    body = json.dumps({"ok": True, "truncated": False, "members": {"plant": {}, "location": {}, "none": none}})
    ui.page.route("**/warehouse/projects/*/members", lambda route: route.fulfill(status=200, content_type="application/json", body=body))
    try:
        open_warehouse(ui)
        ui.page.reload()
        ui.wait(2500)
        ui.page.click('[data-wh-view="tree"]')
        ui.wait(1500)
        node = "#wh-tree-body .wh-tree-none"
        assert "Objets non rattachés à une localisation" in ui.page.inner_text(node)
        whys = ui.page.eval_on_selector_all(node + " .wh-why > summary .wh-why-lbl", "els => els.map(e => e.innerText.trim())")
        assert whys == ["Localisation +CAB1 : « Brouillon » — au moins « En cours » requis",
                        "Localisation +ARMX inexistante dans le projet", "Aucune localisation (+) dans le tag"]
    finally:
        ui.page.unroute("**/warehouse/projects/*/members")


def test_data_warehouse_locations_identified_in_the_ui_language(ui):
    _upload_glb(ui, ui.pid)
    ui.page.evaluate("setPref('lang', 'en')")
    try:
        open_warehouse(ui)
        ui.page.click('[data-wh-view="locs"]')
        ui.page.click("#wh-identify")
        ui.wait(1200)
        row = ui.page.locator('.wh-id-row[data-key="location:0"]')
        assert "Workshop" in row.inner_text() and ui.page.input_value('.wh-id-row[data-key="location:0"] .wh-id-code') == "+WORKSHOP"
        ui.page.click("#wh-id-ok")
        ui.wait(1500)
        loc = _wh_locs_by_code(ui)["+WORKSHOP"]
        assert loc["label"] == "Workshop" and loc["object"]["name"] == "Atelier"
    finally:
        ui.page.evaluate("setPref('lang', 'fr')")


def test_data_warehouse_delete_a_selection(ui):
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    for code in ("=B1", "=B2"):
        ui.page.click("#wh-new")
        ui.page.fill("#fn-code", code)
        ui.page.click("#fn-ok")
        ui.wait(600)
    ui.page.click('[data-wh-view="locs"]')
    for code in ("+L1", "+TGBT"):
        ui.page.click("#wh-new")
        ui.page.fill("#fn-code", code)
        ui.page.click("#fn-ok")
        ui.wait(600)
    assert not ui.page.is_visible("#wh-selbar")
    # tick cards in both tabs: the selection spans functions and locations
    ui.page.hover('#wh-grid .cat-card[data-code="+L1"]')
    ui.page.click('#wh-grid .cat-card[data-code="+L1"] [data-act="pick"]')
    ui.page.click('#wh-grid .cat-card[data-code="+CAB1"]', modifiers=["Control"])
    assert "2 sélectionné(s)" in ui.page.inner_text("#wh-selbar")
    ui.page.click('[data-wh-view="plants"]')
    ui.page.click("#wh-sel-all")
    assert "5 sélectionné(s)" in ui.page.inner_text("#wh-selbar")
    ui.page.click('#wh-grid .cat-card[data-code="=A1"] [data-act="pick"]')  # untick the function in use
    ui.page.click('#wh-grid .cat-card[data-code="=B2"]', modifiers=["Control"])
    bar = ui.page.inner_text("#wh-selbar")
    assert "3 sélectionné(s)" in bar and "1 fonction(s), 2 localisation(s)" in bar
    ui.page.click("#wh-sel-del")
    ui.wait(300)
    assert ui.page.inner_text("#fn-title") == "Supprimer 3 élément(s)"
    assert "+TGBT" in ui.page.inner_text("#wh-sel-to-location")  # +CAB1 is used: reassign or keep
    ui.page.select_option("#wh-sel-to-location", "+TGBT")
    ui.page.click("#fn-ok")
    ui.wait(1500)
    fns, locs = _wh_fns(ui), _wh_locs_by_code(ui)
    assert "=B1" not in fns and "=B2" in fns and "+L1" not in locs and "+CAB1" not in locs
    assert locs["+TGBT"]["devices"] == 6 and "3 élément(s) supprimé(s)" in ui.page.inner_text("#wh-msg")
    assert not ui.page.is_visible("#wh-selbar")


def test_data_warehouse_search(ui):
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    for kind, code, label in (("plants", "=POMPAGE", "Station de pompage"), ("locs", "+LOCAL-POMPES", "Local des pompes"),
                              ("locs", "+TGBT", "Tableau général")):
        ui.page.click(f'[data-wh-view="{kind}"]')
        ui.page.click("#wh-new")
        ui.page.fill("#fn-code", code)
        ui.page.fill("#fn-label", label)
        ui.page.click("#fn-ok")
        ui.wait(600)
    ui.page.click('[data-wh-view="plants"]')
    assert ui.page.get_attribute("#wh-search", "placeholder") == "Rechercher une fonction ou une localisation…"
    # "/" focuses the search; accents and case ignored; every word must match; both tabs counted
    ui.page.click("#wh-title")
    ui.page.keyboard.press("/")
    assert ui.page.evaluate("document.activeElement.id") == "wh-search"
    ui.page.keyboard.type("POMPÉS")
    ui.wait(200)
    assert [c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")] == []
    assert "1 résultat(s) dans l’onglet Localisations" in ui.page.inner_text("#wh-search-sum")
    assert ui.page.inner_text('[data-wh-view="locs"] em') == "1/3"
    ui.page.fill("#wh-search", "pomp")
    ui.wait(200)
    assert [c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")] == ["=POMPAGE"]
    assert "pomp" in ui.page.inner_html('#wh-grid .cat-card[data-code="=POMPAGE"] mark').lower()
    assert ui.page.inner_text('[data-wh-view="plants"] em') == "1/2" and ui.page.inner_text('[data-wh-view="locs"] em') == "1/3"
    ui.page.fill("#wh-search", "local pompes")  # every word
    ui.wait(200)
    ui.page.click("#wh-search-sum [data-goto-tab]")  # the result is in the other tab
    ui.wait(200)
    assert [c.get_attribute("data-code") for c in ui.page.query_selector_all("#wh-grid .cat-card")] == ["+LOCAL-POMPES"]
    # Enter opens the first result in the inspector; a linked code is found too (=A1 -> +CAB1)
    ui.page.fill("#wh-search", "=a1")
    ui.page.press("#wh-search", "Enter")
    ui.wait(300)
    assert "+CAB1" in ui.page.inner_text("#wh-detail h3")
    ui.page.fill("#wh-search", "zzz")
    ui.wait(200)
    assert "Aucune fonction ni localisation ne correspond à « zzz »" in ui.page.inner_text("#wh-grid")
    ui.page.press("#wh-search", "Escape")  # clears
    assert ui.page.input_value("#wh-search") == "" and len(ui.page.query_selector_all("#wh-grid .cat-card")) == 3


def test_data_warehouse_ai_assistant(ui):
    open_warehouse(ui)
    ui.page.click('[data-wh-view="plants"]')
    ui.page.click("#wh-ai-toggle")
    ui.wait(1500)
    assert ui.page.is_visible("#wh-ai-slot #panel-assistant") and "on" in ui.page.get_attribute("#wh-rtab-ai", "class")
    assert "fonctions (=" in ui.page.inner_text("#panel-assistant .ai-welcome")
    ui.page.fill("#ai-input", "Crée la fonction =REFROID « Refroidissement »")
    ui.page.keyboard.press("Enter")
    ui.wait(2500)
    assert "=REFROID" not in _wh_fns(ui)  # a proposal only
    ui.page.locator("#panel-assistant button", has_text="Appliquer").last.click()
    ui.wait(1500)
    assert _wh_fns(ui)["=REFROID"]["label"] == "Refroidissement"
    assert ui.page.query_selector('#wh-grid .cat-card[data-code="=REFROID"]') is not None  # the cards follow
    # leaving the module gives the panel back to the editor
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1200)
    assert not ui.page.query_selector("#wh-ai-slot #panel-assistant")


def test_3dinsight_module(ui):
    ui.page.click("#tbar-module")
    item = ui.page.locator('.tbar-mod-item[data-module="insight"]')
    assert "EtapX 3DInsight" in item.inner_text()
    assert "Module d'analyse des implantations 3D et d'identification automatique des équipements industriels." in item.inner_text()
    item.click()
    ui.wait(800)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX 3DInsight"
    assert ui.page.inner_text(".tbar-tagline") == "Analyse et compréhension d'une implantation 3D, assisté par IA"
    assert ui.page.is_visible("#insight-view") and not ui.page.is_visible("#toolbar") and not ui.page.is_visible("#canvas")
    assert not ui.page.is_visible("#catalog-view") and not ui.page.is_visible("#warehouse-view")
    assert "Aucune implantation 3D" in ui.page.inner_text("#insight-view")
    assert "Importer un GLB" in ui.page.inner_text("#in-import")
    ui.page.reload()
    ui.wait(2500)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX 3DInsight"  # remembered
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1200)
    assert ui.page.is_visible("#canvas") and not ui.page.is_visible("#insight-view")


def test_3dinsight_import_glb_view_select_delete(ui):
    import sys
    sys.path.insert(0, HERE)
    from glb_sample import build_sample_glb

    glb = os.path.join(tempfile.mkdtemp(), "atelier.glb")
    with open(glb, "wb") as f:
        f.write(build_sample_glb())
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(800)
    # only .glb files
    txt = os.path.join(os.path.dirname(glb), "notes.txt")
    with open(txt, "w") as f:
        f.write("x")
    ui.page.set_input_files("#in-file", txt)
    ui.wait(300)
    assert "glb" in ui.page.inner_text("#in-status")
    ui.page.set_input_files("#in-file", glb)
    ui.wait(2500)
    st = ui.page.evaluate("window.electraInsight.state()")
    assert st["models"] == 1 and st["modelId"] and not st["error"]
    if not st["gl"]:
        pytest.skip("no WebGL2 in this browser")
    assert st["triangles"] == 72
    assert "atelier.glb" in ui.page.inner_text("#in-models")
    detail = ui.page.inner_text("#in-detail")
    assert "20.00 m × 2.20 m × 12.00 m" in detail and "Moteur M1" in detail and "=A1+CAB1 Armoire électrique" in detail
    # the model is drawn: the centre of the view hits an object (the floor at least)
    box = ui.page.query_selector("#in-canvas").bounding_box()
    assert ui.page.evaluate(f"window.electraInsight.pickAt({box['width'] / 2}, {box['height'] / 2})") is not None
    # select in the tree: dimensions and path of that object
    ui.page.click('#in-tree [data-node="5"]')
    sel = ui.page.inner_text("#in-sel")
    assert "Moteur M1" in sel and "Atelier › Skid pompe P1 › Moteur M1" in sel and "Bleu moteur" in sel
    # double-click frames it: the camera targets the motor
    ui.page.dblclick('#in-tree [data-node="5"]')
    ui.wait(900)  # animated camera move
    tgt = ui.page.evaluate("window.electraInsight.state().cam.target")
    assert abs(tgt[0] - 1.5757) < 0.01 and abs(tgt[1] - 0.4) < 0.01
    # framed on the motor, a click in the centre of the view picks the motor
    assert ui.page.evaluate(f"window.electraInsight.pickAt({box['width'] / 2}, {box['height'] / 2})") == 5
    ui.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    ui.wait(200)
    assert ui.page.evaluate("window.electraInsight.state().selected") == 5
    # tree filter
    ui.page.fill("#in-tree-search", "pompe")
    names = [e.inner_text() for e in ui.page.query_selector_all("#in-tree .in-node-name")]
    assert "Pompe" in names and "Skid pompe P1" in names and "Sol" not in names
    # kept on the server: reopened after a reload
    ui.page.reload()
    ui.wait(3000)
    assert ui.page.evaluate("window.electraInsight.state().triangles") == 72
    # delete (confirm() accepted by the fixture)
    ui.page.hover("#in-models .in-model")
    ui.page.click("#in-models [data-del]")
    ui.wait(800)
    assert ui.page.evaluate("window.electraInsight.state().models") == 0
    assert "Aucune implantation 3D" in ui.page.inner_text("#insight-view")


def test_3dinsight_draws_exporter_variants(ui):
    import sys
    sys.path.insert(0, HERE)
    from glb_sample import build_variant_glb

    glb = os.path.join(tempfile.mkdtemp(), "variantes.glb")
    with open(glb, "wb") as f:
        f.write(build_variant_glb())
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(800)
    ui.page.set_input_files("#in-file", glb)
    ui.wait(2500)
    st = ui.page.evaluate("window.electraInsight.state()")
    if not st["gl"]:
        pytest.skip("no WebGL2 in this browser")
    assert st["triangles"] == 48 and not st["error"]
    assert "textures ne sont pas affichées" in ui.page.inner_text("#in-detail")
    # each box (interleaved, no normals, uint32 indices, quantised) is drawn where the summary says
    box = ui.page.query_selector("#in-canvas").bounding_box()
    for node in (1, 2, 3, 4):
        ui.page.dblclick(f'#in-tree [data-node="{node}"]')
        ui.wait(900)  # animated camera move
        assert ui.page.evaluate(f"window.electraInsight.pickAt({box['width'] / 2}, {box['height'] / 2})") == node, node


def test_3dinsight_model_associated_with_a_project(ui):
    import sys
    sys.path.insert(0, HERE)
    from glb_sample import build_sample_glb

    glb = os.path.join(tempfile.mkdtemp(), "atelier.glb")
    with open(glb, "wb") as f:
        f.write(build_sample_glb())
    projects = json.loads(urllib.request.urlopen(f"{ui.base}/projects").read())["projects"]
    motor = next(p["id"] for p in projects if p["id"] != ui.pid)
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(800)
    # the project open in EtapX Schematic is the filter; an import is associated with it
    assert ui.page.input_value("#in-project") == ui.pid
    assert "sera associée à « qet_features »" in ui.page.inner_text("#in-import-into")
    ui.page.set_input_files("#in-file", glb)
    ui.wait(2500)
    st = ui.page.evaluate("window.electraInsight.state()")
    assert st["projectId"] == ui.pid and ui.page.input_value("#in-model-project") == ui.pid
    # another project: no model there, the others are pointed out
    ui.page.select_option("#in-project", motor)
    ui.wait(800)
    assert "Aucune maquette associée à ce projet" in ui.page.inner_text("#in-models")
    assert "1 autre(s) maquette(s)" in ui.page.inner_text("#in-models")
    # all projects: the model shows its project; associate it with the other project
    ui.page.select_option("#in-project", "all")
    ui.wait(2000)
    assert "qet_features" in ui.page.inner_text("#in-models .in-model-proj")
    ui.page.select_option("#in-model-project", motor)
    ui.wait(800)
    assert ui.page.evaluate("window.electraInsight.state().projectId") == motor
    lst = json.loads(urllib.request.urlopen(f"{ui.base}/insight/models?project_id={motor}").read())["models"]
    assert len(lst) == 1 and lst[0]["name"] == "atelier.glb"
    # open the associated project in EtapX Schematic
    ui.page.click("#in-open-design")
    ui.wait(2000)
    assert ui.page.is_visible("#canvas") and ui.page.evaluate("state.projectId") == motor
    # back to 3DInsight: that project's models
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(2000)
    assert ui.page.input_value("#in-project") == motor and "atelier.glb" in ui.page.inner_text("#in-models")
    # detach: "No project"
    ui.page.select_option("#in-model-project", "")
    ui.wait(800)
    assert ui.page.evaluate("window.electraInsight.state().projectId") is None
    assert ui.page.input_value("#in-project") == "none" and "atelier.glb" in ui.page.inner_text("#in-models")
    assert not ui.page.query_selector("#in-open-design")


def test_3dinsight_walk_views_tour_and_animations(ui):
    import sys
    sys.path.insert(0, HERE)
    from glb_sample import build_sample_glb

    glb = os.path.join(tempfile.mkdtemp(), "atelier.glb")
    with open(glb, "wb") as f:
        f.write(build_sample_glb())
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(800)
    ui.page.set_input_files("#in-file", glb)
    ui.wait(2500)
    if not ui.page.evaluate("window.electraInsight.state()")["gl"]:
        pytest.skip("no WebGL2 in this browser")
    nav = lambda: ui.page.evaluate("window.electraInsight.nav()")
    assert nav()["mode"] == "orbit" and nav()["anim"]["count"] == 3
    # no camera in this file: said so, rather than an empty list
    assert ui.page.is_visible("#in-cams-none") and "aucune caméra" in ui.page.inner_text("#in-cams-none")
    # --- visit mode: eyes 1.70 m above the floor (the slab top, y = 0), level look
    ui.page.click("#in-mode-walk")
    ui.wait(1300)
    n = nav()
    assert n["mode"] == "walk" and abs(n["eye"][1] - 1.7) < 0.02 and abs(n["pitch"]) < 1e-6
    assert ui.page.is_visible("#in-speed") and "avancer" in ui.page.inner_text("#in-help")
    # walk forward with the keyboard (Z on AZERTY = KeyW): the eye moves along the view direction
    ui.page.focus("#in-canvas")
    e0, yaw = n["eye"], n["yaw"]
    ui.page.keyboard.down("KeyW")
    ui.wait(600)
    ui.page.keyboard.up("KeyW")
    e1 = nav()["eye"]
    import math
    dx, dz = e1[0] - e0[0], e1[2] - e0[2]
    assert math.hypot(dx, dz) > 0.3 and abs(e1[1] - e0[1]) < 1e-6
    assert dx * -math.sin(yaw) + dz * -math.cos(yaw) > 0.9 * math.hypot(dx, dz)  # straight ahead
    # R goes up
    ui.page.keyboard.down("KeyR")
    ui.wait(300)
    ui.page.keyboard.up("KeyR")
    assert nav()["eye"][1] > 1.75
    # double-click on the floor: go and stand there, eyes at 1.70 m
    box = ui.page.query_selector("#in-canvas").bounding_box()
    ui.page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.85)
    ui.wait(1200)
    assert abs(nav()["eye"][1] - 1.7) < 0.02 and math.hypot(*(nav()["eye"][k] - e1[k] for k in (0, 2))) > 0.2
    # --- viewpoints saved with the model
    ui.prompt_answer = "Entrée atelier"
    ui.page.click("#in-view-add")
    ui.wait(800)
    walk_eye = nav()["eye"]
    ui.page.keyboard.press("Escape")  # back to orbit
    ui.wait(300)
    assert nav()["mode"] == "orbit"
    ui.page.click("#in-fit")
    ui.wait(900)
    ui.prompt_answer = "Vue générale"
    ui.page.click("#in-view-add")
    ui.wait(800)
    model = json.loads(urllib.request.urlopen(f"{ui.base}/insight/models").read())["models"][0]
    views = json.loads(urllib.request.urlopen(f"{ui.base}/insight/models/{model['id']}").read())["model"]["views"]
    assert [v["name"] for v in views] == ["Entrée atelier", "Vue générale"] and [v["mode"] for v in views] == ["walk", "orbit"]
    # going to a viewpoint: animated, restores the mode and the camera
    ui.page.click('#in-views-sec [data-view="0"]')
    ui.wait(150)
    assert nav()["moving"]
    ui.wait(1200)
    n = nav()
    assert n["mode"] == "walk" and all(abs(n["eye"][k] - walk_eye[k]) < 0.01 for k in range(3))
    # reorder, then the guided tour goes through them in order
    ui.page.click('#in-views-sec [data-vact="down"][data-i="0"]')
    ui.wait(600)
    assert "Vue générale" in ui.page.inner_text("#in-views-sec li:first-child")
    ui.page.click("#in-tour")
    ui.wait(300)
    assert nav()["touring"] == 0 and nav()["mode"] == "orbit"
    ui.wait(4200)
    assert nav()["touring"] == 1 and nav()["mode"] == "walk"
    ui.page.click("#in-tour")  # stop
    assert nav()["touring"] is None
    # --- animations of the file: the motor slides from x = -0.6 to 0.4 (local) at t = 1 s
    assert ui.page.is_visible("#in-anim")
    world_x = lambda: ui.page.evaluate("window.electraInsight.nodeWorld(5)")[12]
    rest = world_x()
    ui.page.select_option("#in-anim-sel", "0")
    ui.page.evaluate("window.electraInsight.setAnimTime(1)")
    moved = world_x()
    assert abs((moved - rest) - 1.0 * math.cos(math.radians(45))) < 1e-3  # the skid is turned 45 deg
    assert "1.0 / 2.0 s" in ui.page.inner_text("#in-anim-t")
    # cubic spline: the cabinet is at y = 1.5 at t = 2 s, 1.25 half-way (zero tangents)
    ui.page.select_option("#in-anim-sel", "2")
    ui.page.evaluate("window.electraInsight.setAnimTime(1)")
    assert abs(ui.page.evaluate("window.electraInsight.nodeWorld(2)")[13] - 1.25) < 1e-4
    # play: time runs, the pump turns
    ui.page.select_option("#in-anim-sel", "-1")
    ui.page.click("#in-anim-play")
    # the clock runs with the frames: give a slow (software-rendered, loaded) machine up to 5 s
    for _ in range(25):
        ui.wait(200)
        a = nav()["anim"]
        if a["time"] > 0.3:
            break
    assert a["playing"] and a["time"] > 0.3 and a["duration"] == 4
    ui.page.evaluate("window.electraInsight.playAnim(false)")  # (software rendering in CI: avoid clicking while it renders)
    assert not nav()["anim"]["playing"]
    assert ui.page.get_attribute("#in-anim-play", "title") == "Lecture"
    # the picked object follows the animation: framed at rest, the motor is no longer at its rest place at t = 1
    ui.page.evaluate("window.electraInsight.setAnimTime(0)")
    ui.page.dblclick('#in-tree [data-node="5"]')
    ui.wait(900)
    assert ui.page.evaluate(f"window.electraInsight.pickAt({box['width'] / 2}, {box['height'] / 2})") == 5
    ui.page.evaluate("window.electraInsight.setAnimTime(1)")
    assert ui.page.evaluate(f"window.electraInsight.pickAt({box['width'] / 2}, {box['height'] / 2})") != 5


def test_manage_dashboard_sheet_tasks_deliverables_history(ui):
    ui.page.click("#tbar-module")
    item = ui.page.locator('.tbar-mod-item[data-module="manage"]')
    assert "EtapX Manage" in item.inner_text()
    item.click()
    ui.wait(1500)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Manage"
    assert ui.page.is_visible("#manage-view") and not ui.page.is_visible("#canvas")
    rows = ui.page.query_selector_all("#mg-table [data-pid]")
    assert len(rows) == 2
    cur = ui.page.query_selector(f'#mg-table tr.current[data-pid="{ui.pid}"]')
    assert cur and "qet_features" in cur.inner_text() and "Brouillon" in cur.inner_text()
    # sheet: properties
    cur.click()
    ui.wait(1200)
    assert "qet_features" in ui.page.inner_text(".mg-sheet-title") and ui.page.is_visible(".mg-kpis")
    ui.page.select_option("#mg-f-status", "in_progress")
    ui.page.fill("#mg-f-client", "Usine Nord")
    ui.page.fill("#mg-f-affair", "AF-2026-014")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(800)
    assert "Enregistré" in ui.page.inner_text("#mg-msg") and "En cours" in ui.page.inner_text(".mg-sheet-title")
    # milestone + task (late) + deliverable
    ui.page.click('.mg-tab[data-tab="miles"]')
    ui.page.fill("#mg-n-title", "Validation client")
    ui.page.fill("#mg-n-due", "2026-01-15")
    ui.page.click("#mg-add button[type=submit]")
    ui.wait(700)
    ui.page.click('.mg-tab[data-tab="tasks"]')
    ui.page.fill("#mg-n-title", "Schéma de puissance")
    ui.page.fill("#mg-n-assignee", "Paul")
    ui.page.fill("#mg-n-due", "2026-01-10")
    ui.page.select_option("#mg-n-ms", index=1)
    ui.page.click("#mg-add button[type=submit]")
    ui.wait(700)
    assert ui.page.query_selector("#mg-pane tr.late") and "en retard" in ui.page.inner_text(".mg-kpis")
    ui.page.check('#mg-pane tr[data-kind="task"] input[type=checkbox]')
    ui.wait(700)
    assert ui.page.query_selector('#mg-pane tr.done[data-kind="task"]') and not ui.page.query_selector("#mg-pane tr.late")
    ui.page.click('.mg-tab[data-tab="dels"]')
    ui.page.fill("#mg-n-title", "Dossier de folios")
    ui.page.click("#mg-add button[type=submit]")
    ui.wait(700)
    ui.page.select_option('#mg-pane tr[data-kind="deliverable"] select[data-f="status"]', "issued")
    ui.wait(700)
    assert ui.page.input_value('#mg-pane tr[data-kind="deliverable"] input[data-f="issued_date"]')  # dated automatically
    ui.page.click("#mg-pane [data-nextrev]")
    ui.wait(700)
    assert ui.page.input_value('#mg-pane tr[data-kind="deliverable"] input[data-f="revision"]') == "B"
    assert ui.page.input_value('#mg-pane tr[data-kind="deliverable"] select[data-f="status"]') == "todo"
    # history: change the schematic, then restore the import
    assert ui.api("rename_reference", {"device_id": K1, "new_designation": "K10"})["ok"]
    ui.page.click('.mg-tab[data-tab="history"]')
    ui.page.click("#mg-back")
    ui.wait(800)
    ui.page.click(f'#mg-table [data-pid="{ui.pid}"]')
    ui.wait(1000)
    ui.page.click('.mg-tab[data-tab="history"]')
    assert len(ui.page.query_selector_all("#mg-pane tbody tr")) == 2
    ui.page.click("#mg-pane [data-restore]")  # confirm() accepted by the fixture
    ui.wait(1500)
    assert "restaurée" in ui.page.inner_text("#mg-msg") and len(ui.page.query_selector_all("#mg-pane tbody tr")) == 3
    assert "K1" in ui.refs() and "K10" not in ui.refs()
    # dashboard follows; filter by status
    ui.page.click("#mg-back")
    ui.wait(800)
    row = ui.page.inner_text(f'#mg-table [data-pid="{ui.pid}"]')
    assert "Usine Nord" in row and "AF-2026-014" in row and "En cours" in row
    # client and affair have their own columns
    heads = ui.page.locator("#mg-table thead th").all_inner_texts()
    cells = ui.page.locator(f'#mg-table [data-pid="{ui.pid}"] td').all_inner_texts()
    assert cells[heads.index("CLIENT")] == "Usine Nord" and cells[heads.index("N° D'AFFAIRE")] == "AF-2026-014"
    assert cells[0] == "qet_features"
    ui.page.select_option("#mg-filter", "in_progress")
    assert len(ui.page.query_selector_all("#mg-table [data-pid]")) == 1


def test_equipment_catalog_tab_create_import_and_assign(ui):
    import sys
    sys.path.insert(0, HERE)
    from parts_samples import CSV_FR

    open_catalog(ui)
    ui.page.click('.cat-tab[data-cat-tab="parts"]')
    ui.wait(1000)
    assert ui.page.get_attribute('.cat-tab[data-cat-tab="parts"]', "aria-selected") == "true"
    assert ui.page.inner_text("#cat-title") == "Catalogue d'équipements" and "vide" in ui.page.inner_text("#cat-grid")
    assert not ui.page.is_visible("#cat-only-schema") and ui.page.inner_text("#cat-new") == "Nouvel équipement"
    assert "Disjoncteur" in ui.page.inner_text("#cat-categories") and "Contacteur" in ui.page.inner_text("#cat-categories")
    # create: the class brings its characteristics
    ui.page.click("#cat-new")
    ui.wait(500)
    ui.page.fill("#eq-f-manufacturer", "Exemple Elec")
    ui.page.fill("#eq-f-reference", "DJ-C16-1N")
    ui.page.select_option("#eq-f-class_id", "breaker")
    ui.wait(200)
    ui.page.fill("#eq-f-designation", "Disjoncteur 1P+N 16 A")
    ui.page.fill("#eq-ch-in", "16")
    ui.page.select_option("#eq-ch-curve", "C")
    ui.page.click("#eq-add-char")
    ui.page.fill(".eq-xrow .eq-xk", "Couleur")
    ui.page.fill(".eq-xrow .eq-xv", "blanc")
    ui.page.click("#fn-ok")
    ui.wait(1000)
    detail = ui.page.inner_text("#cat-detail")
    assert "Exemple Elec DJ-C16-1N" in detail and "Courant assigné In" in detail and "16 A" in detail and "blanc" in detail
    assert ui.page.inner_text('.cat-tab[data-cat-tab="parts"] em') == "1"
    # import a CSV: preview first (nothing stored), then import
    csvf = os.path.join(tempfile.mkdtemp(), "tarif.csv")
    with open(csvf, "wb") as f:
        f.write(CSV_FR)
    ui.page.click("#eq-import")
    ui.wait(400)
    ui.page.set_input_files("#eq-file", csvf)
    ui.wait(1200)
    prev = ui.page.inner_text("#eq-prev")
    assert "CSV" in prev and "2 nouvelle(s) référence(s), 1 mise(s) à jour" in prev
    assert "Contacteur" in ui.page.inner_text("#eq-prev table")  # class proposed from the designation
    assert ui.page.input_value('#eq-prev select[data-col="1"]') == "reference"
    assert len(json.loads(urllib.request.urlopen(f"{ui.base}/parts").read())["parts"]) == 1
    ui.page.click("#fn-ok")
    ui.wait(1200)
    assert len(ui.page.query_selector_all("#cat-grid [data-part]")) == 3
    # filters: class, search
    ui.page.click('#cat-categories [data-eqcls="breaker"]')
    ui.wait(600)
    assert len(ui.page.query_selector_all("#cat-grid [data-part]")) == 2
    ui.page.click('#cat-categories [data-eqcls="breaker"]')
    ui.page.fill("#cat-search", "CT-9A")
    ui.wait(800)
    rows = ui.page.query_selector_all("#cat-grid [data-part]")
    assert len(rows) == 1 and "CT-9A-24V" in rows[0].inner_text()
    ui.page.fill("#cat-search", "")
    ui.wait(600)
    # EtapX Schematic: assign a catalog part to K1 from the inspector
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1200)
    ui.select("K1")
    ui.wait(1200)
    assert ui.page.is_visible("#eq-ix-pick")
    ui.page.click("#eq-ix-pick")
    ui.wait(800)
    ui.page.fill("#eq-pick-q", "DJ-C16")
    ui.wait(900)
    ui.page.click("#eq-pick-list [data-assign]")
    ui.wait(1500)
    info = ui.device(K1)["informations"]
    assert info["manufacturer"] == "Exemple Elec" and info["manufacturer_reference"] == "DJ-C16-1N" and info["current_rating"] == "16 A"
    assert ui.device(K1)["part_id"].startswith("part_")
    ui.select("K1")
    ui.wait(1200)
    assert "Exemple Elec DJ-C16-1N" in ui.page.inner_text(".eq-ix") and "catalogue" in ui.page.inner_text(".eq-ix")


def test_equipment_collect_references_from_projects(ui):
    open_catalog(ui)
    ui.page.click('.cat-tab[data-cat-tab="parts"]')
    ui.wait(1000)
    ui.page.click("#eq-harvest2")  # from the empty catalog
    ui.wait(1200)
    txt = ui.page.inner_text("#eq-hv")
    assert "LC1D09" in txt and "GV2-ME22" in txt and "projet qet_features" in txt and "Disjoncteur moteur" in txt
    ui.page.click("#fn-ok")
    ui.wait(1500)
    assert len(ui.page.query_selector_all("#cat-grid [data-part]")) >= 19
    ui.page.click('#cat-categories [data-eqcls="motor_breaker"]')
    ui.wait(600)
    assert len(ui.page.query_selector_all("#cat-grid [data-part]")) == 4


def test_equipment_import_qet_collection_articles(ui):
    import sys
    sys.path.insert(0, HERE)
    from parts_samples import qet_collection

    root = qet_collection(os.path.join(tempfile.mkdtemp(), "elements"))
    old = os.environ.get("ELECTRA_QET_ELEMENTS")
    os.environ["ELECTRA_QET_ELEMENTS"] = root
    try:
        open_catalog(ui)
        ui.page.click('.cat-tab[data-cat-tab="parts"]')
        ui.wait(1000)
        ui.page.click("#eq-qet2")
        ui.wait(1200)
        txt = ui.page.inner_text("#eq-hv")
        assert "GV2ME08" in txt and "Disjoncteur moteur" in txt and "5 nouvelle(s)" in txt and "6 symbole(s)" in txt
        ui.page.click("#fn-ok")
        ui.wait(1500)
        assert len(ui.page.query_selector_all("#cat-grid [data-part]")) == 5
        ui.page.fill("#cat-search", "GV2ME08")
        ui.wait(800)
        ui.page.click("#cat-grid [data-part]")
        ui.wait(800)
        d = ui.page.inner_text("#cat-detail")
        assert "Symbole" in d and "gv2me08.elmt" in d
        assert "Source des données" in d and "© The QElectroTech team" in d and "CC-BY 3.0" in d and "2.5-4A" in d
    finally:
        if old is None:
            os.environ.pop("ELECTRA_QET_ELEMENTS", None)
        else:
            os.environ["ELECTRA_QET_ELEMENTS"] = old


def test_equipment_list_pages_beyond_300(ui):
    # 750 references: the list shows 300 at a time, "show more" appends, "show all" loads the rest
    rows = ["Fabricant;Référence;Désignation"] + [f"Exemple Elec;REF-{i:04d};Contacteur {i}" for i in range(750)]
    data = "\n".join(rows).encode("utf-8")
    req = urllib.request.Request(f"{ui.base}/parts/import?dry_run=0", data=data, method="POST",
                                 headers={"X-File-Name": "big.csv", "Content-Type": "text/csv"})
    with urllib.request.urlopen(req) as r:
        assert json.loads(r.read())["created"] == 750
    open_catalog(ui)
    ui.page.click('.cat-tab[data-cat-tab="parts"]')
    ui.wait(1200)
    rows_ = lambda: len(ui.page.query_selector_all("#cat-grid [data-part]"))
    assert rows_() == 300
    assert "300 équipement(s) affiché(s) sur 750" in ui.page.inner_text("#cat-grid")
    assert ui.page.inner_text("#eq-more") == "Afficher 300 de plus"
    ui.page.click("#eq-more")
    ui.wait(1200)
    assert rows_() == 600 and ui.page.inner_text("#eq-more") == "Afficher 150 de plus"
    ui.page.click("#eq-all")
    ui.wait(1500)
    assert rows_() == 750 and not ui.page.query_selector("#eq-more")
    assert "REF-0749" in ui.page.inner_text("#cat-grid")
    # a new search starts again from the first page
    ui.page.fill("#cat-search", "REF-07")
    ui.wait(900)
    assert rows_() == 50 and not ui.page.query_selector("#eq-more")


def _to_manage(ui):
    ui.page.click("#tbar-module")
    ui.page.locator('.tbar-mod-item[data-module="manage"]').click()
    ui.wait(1500)


def test_manage_new_and_open_in_design(ui):
    _to_manage(ui)
    assert ui.page.inner_text("#mg-new") == "Nouveau projet" and not ui.page.query_selector("#mg-import")
    # "New project" comes first in the header actions
    assert ui.page.evaluate("document.querySelector('.mg-head-actions').firstElementChild.id") == "mg-new"
    # new project: title + type (EtapX Schematic by default), then the EtapX Schematic wizard, then the sheet in Manage
    ui.page.click("#mg-new")
    ui.wait(400)
    ui.page.fill("#mg-new-t", "Poste HTA 2")
    ui.page.click("#mg-new-form button[type=submit]")
    ui.wait(500)
    assert ui.page.is_visible("#np-backdrop") and ui.page.input_value("#np-title") == "Poste HTA 2"
    ui.page.click("#np-create")
    ui.wait(2500)
    assert not ui.page.query_selector("#np-backdrop") and ui.page.is_visible("#manage-view")
    assert "Poste HTA 2" in ui.page.inner_text(".mg-sheet-title") and "Projet créé" in ui.page.inner_text("#mg-msg")
    ui.page.click("#mg-back")
    ui.wait(800)
    assert len(ui.page.query_selector_all("#mg-table [data-pid]")) == 3
    # open any project in EtapX Schematic straight from the dashboard
    row = ui.page.locator("#mg-table tr", has_text="Poste HTA 2")
    pid = row.get_attribute("data-pid")
    row.locator("[data-open]").click()
    ui.wait(2000)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Schematic" and ui.page.evaluate("state.projectId") == pid
    assert ui.page.locator(".ex-project.current .ex-name").inner_text() == "Poste HTA 2"


def test_manage_project_actions_from_design(ui):
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1500)
    # title + variables (EtapX Schematic's "Propriétés du projet") sit above the description, in the same form:
    # no section of their own, one Save for everything
    assert ui.page.is_visible("#mg-p-title") and ui.page.input_value("#mg-p-title") == "qet_features"
    assert not ui.page.query_selector("#mg-p-save") and "Propriétés du projet" not in ui.page.inner_text("#mg-pane")
    labels = ui.page.locator("#mg-form .mg-field > span").all_inner_texts()
    assert labels.index("Titre du projet") < labels.index("Présentation du projet")
    assert not ui.page.query_selector("#mg-p-vars")  # the variables stay in EtapX Schematic's project properties
    ui.page.fill("#mg-f-client", "Usine Sud")
    ui.page.fill("#mg-p-title", "Armoire A1")
    # project attributes, like the characteristics of an equipment: name / value / unit rows
    assert labels.index("Présentation du projet") < labels.index("Attributs du projet")  # attributes after the overview
    ui.page.click("#mg-attr-add")
    ui.page.click("#mg-attr-add")
    rows = ui.page.locator("#mg-attr-rows .mg-attr")
    assert rows.count() == 2
    rows.nth(0).locator(".mg-attr-n").fill("Tension")
    rows.nth(0).locator(".mg-attr-v").fill("400")
    rows.nth(0).locator(".mg-attr-u").fill("V")
    rows.nth(1).locator(".mg-attr-n").fill("IP")
    rows.nth(1).locator(".mg-attr-v").fill("54")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1800)
    assert "Enregistré" in ui.page.inner_text("#mg-msg") and "Armoire A1" in ui.page.inner_text(".mg-sheet-title")
    assert ui.page.input_value("#mg-f-client") == "Usine Sud"
    rows = ui.page.locator("#mg-attr-rows .mg-attr")
    assert rows.count() == 2 and rows.nth(0).locator(".mg-attr-u").input_value() == "V"
    # delete one, save: the other stays
    rows.nth(1).locator("[data-attrdel]").click()
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    meta = json.loads(urllib.request.urlopen(f"{ui.base}/manage/projects/{ui.pid}").read())["project"]["meta"]
    assert meta["attributes"] == [{"name": "Tension", "value": "400", "unit": "V"}]
    ui.page.click("#mg-p-clean")
    ui.wait(1200)
    assert "Projet nettoyé" in ui.page.inner_text("#mg-msg")
    assert not ui.page.query_selector("#mg-p-export") and not ui.page.query_selector("#mg-p-archive")
    # a project in the recycle bin (from EtapX Schematic): restore, delete permanently
    urllib.request.urlopen(urllib.request.Request(f"{ui.base}/projects/{ui.pid}", method="DELETE")).read()
    ui.page.evaluate(f"electraManage.openSheet('{ui.pid}')")
    ui.wait(1200)
    assert "Corbeille" in ui.page.inner_text(".mg-sheet-title") and not ui.page.query_selector("#mg-p-title")
    ui.page.click("#mg-p-restore")
    ui.wait(1200)
    assert "Projet restauré" in ui.page.inner_text("#mg-msg") and ui.page.is_visible("#mg-p-title")
    urllib.request.urlopen(urllib.request.Request(f"{ui.base}/projects/{ui.pid}", method="DELETE")).read()
    ui.page.evaluate(f"electraManage.openSheet('{ui.pid}')")
    ui.wait(1200)
    ui.page.click("#mg-p-purge")
    ui.wait(1500)
    assert ui.page.is_visible("#mg-dash") and "supprimé" in ui.page.inner_text("#mg-dmsg")
    assert len(ui.page.query_selector_all("#mg-table [data-pid]")) == 1


def test_manage_versions(ui):
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="versions"]')
    ui.wait(300)
    assert "Aucune version" in ui.page.inner_text("#mg-pane") and ui.page.input_value("#mg-v-label") == "A"
    ui.page.fill("#mg-v-title", "Émis pour approbation")
    ui.page.click("#mg-vadd button[type=submit]")
    ui.wait(1500)
    assert "Version A créée" in ui.page.inner_text("#mg-msg")
    row = ui.page.locator('#mg-pane tr[data-kind="version"]')
    assert row.count() == 1 and "État actuel" in row.inner_text() and "Émise" in row.locator("select").inner_text()
    assert "Version A" in ui.page.inner_text(".mg-sheet-title") and "à jour" in ui.page.inner_text(".mg-kpis")
    rev = ui.page.locator("[data-vprint]").get_attribute("data-vprint")
    # the model changes: the version is no longer the current state
    k1 = ui.api("find_device", {"reference_pattern": "K1"})["data"][0]["id"]
    assert ui.api("rename_reference", {"device_id": k1, "new_designation": "K10"})["ok"]
    ui.page.click('.mg-tab[data-tab="sheet"]')
    ui.page.click('.mg-tab[data-tab="versions"]')
    ui.page.click("#mg-back")
    ui.wait(1000)
    assert "modifiée" in ui.page.locator(f'#mg-table tr[data-pid="{ui.pid}"]').inner_text()
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1200)
    assert "modifié depuis la version A" in ui.page.inner_text("#mg-pane") and ui.page.input_value("#mg-v-label") == "B"
    assert "État actuel" not in ui.page.inner_text("#mg-pane")
    href = ui.page.locator('#mg-pane a[download]').get_attribute("href")
    assert href.endswith(f"revision_id={rev}")
    # copy the version into a new project
    ui.page.click("[data-vcopy]")
    ui.wait(2000)
    assert "créé à partir de la version A" in ui.page.inner_text("#mg-msg")
    # restore the version: K10 is back to K1 (a new revision)
    ui.page.click("[data-vrestore]")
    ui.wait(2000)
    assert "Version A restaurée" in ui.page.inner_text("#mg-msg") and "État actuel" in ui.page.inner_text("#mg-pane")
    assert "à jour" in ui.page.inner_text(".mg-kpis") and not ui.page.query_selector("[data-vrestore]")
    assert ui.api("find_device", {"reference_pattern": "K10"})["data"] == []
    # edit the version inline
    ui.page.select_option('#mg-pane tr[data-kind="version"] select[data-f="status"]', "approved")
    ui.wait(1000)
    ui.page.click("#mg-back")
    ui.wait(1000)
    names = [r.inner_text() for r in ui.page.query_selector_all("#mg-table [data-pid]")]
    assert any("— A" in n for n in names), names


def test_design_back_to_the_module_that_opened_it(ui):
    assert not ui.page.is_visible("#tbar-back")  # started in EtapX Schematic
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1200)
    ui.page.click('.mg-tab[data-tab="versions"]')
    ui.page.click("#mg-open-design")
    ui.wait(1500)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Schematic"
    assert ui.page.is_visible("#tbar-back") and ui.page.inner_text("#tbar-back") == "EtapX Manage"
    assert ui.page.get_attribute("#tbar-back", "title") == "Revenir à EtapX Manage"
    ui.page.click("#tbar-back")
    ui.wait(1500)
    # back on the same project sheet, same tab
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Manage" and ui.page.is_visible("#mg-sheet")
    assert ui.page.evaluate("electraManage.state()") == {"pid": ui.pid, "tab": "versions", "projects": 2}
    assert not ui.page.is_visible("#tbar-back")
    # from the catalog too
    ui.page.click("#tbar-module")
    ui.page.locator('.tbar-mod-item[data-module="catalog"]').click()
    ui.wait(1200)
    ui.page.click("#tbar-module")
    ui.page.locator('.tbar-mod-item[data-module="design"]').click()
    ui.wait(1200)
    assert ui.page.inner_text("#tbar-back") == "EtapX Catalog"
    ui.page.click("#tbar-back")
    ui.wait(1200)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Catalog"


def test_manage_delete_project_with_confirmation(ui):
    _to_manage(ui)
    row = f'#mg-table tr[data-pid="{ui.pid}"]'
    assert ui.page.get_attribute(f"{row} [data-delp]", "title") == "Supprimer le projet (corbeille, restaurable)"
    # cancelled: nothing happens
    ui.page.evaluate("window.__c = window.confirm; window.__asked = ''; window.confirm = (m) => { window.__asked = m; return false; }")
    ui.page.click(f"{row} [data-delp]")
    ui.wait(600)
    assert "qet_features" in ui.page.evaluate("window.__asked") and "corbeille" in ui.page.evaluate("window.__asked")
    assert ui.page.query_selector(row) and not ui.page.is_visible("#mg-sheet")
    ui.page.evaluate("window.confirm = window.__c")
    # confirmed: to the recycle bin (restorable)
    ui.page.click(f"{row} [data-delp]")
    ui.wait(1200)
    assert not ui.page.query_selector(row) and "Projet mis à la corbeille" in ui.page.inner_text("#mg-dmsg")
    ui.page.check("#mg-arch")
    ui.wait(1000)
    assert "Corbeille" in ui.page.inner_text(row) and not ui.page.query_selector(f"{row} [data-open]")
    assert ui.page.get_attribute(f"{row} [data-delp]", "title") == "Supprimer définitivement"
    # from the recycle bin: permanently
    ui.page.click(f"{row} [data-delp]")
    ui.wait(1200)
    assert not ui.page.query_selector(row) and "supprimé définitivement" in ui.page.inner_text("#mg-dmsg")
    assert len(ui.page.query_selector_all("#mg-table [data-pid]")) == 1


def _docx_bytes(paragraphs):
    import io
    import zipfile

    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
                                        f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


class _ScriptedLLM:
    """Stands in for the LLM: reads the management data and the joined document, then proposes a schedule."""
    name = "claude"  # shown as an LLM engine
    model = "test"
    history_role = "llm"

    def run(self, history, user_text, execute, context):
        execute("get_project_management", {})
        texts = user_text if isinstance(user_text, list) else [{"type": "text", "text": user_text}]
        self.last = texts
        r = execute("propose_management_changes", {"summary": "Planning tiré du cahier des charges", "actions": [
            {"op": "set_meta", "fields": {"client": "SOREL", "due_date": "2026-12-15"}},
            {"op": "add_milestone", "title": "Mise en service", "due_date": "2026-12-15"},
            {"op": "add_task", "title": "Schéma de puissance", "assignee": "Paul", "milestone": "Mise en service"}]})
        return ("Voici ma proposition : vérifiez-la puis cliquez Appliquer." if r.get("ok") else str(r)), []


def test_manage_documents_and_ai_assistant(tmp_path):
    if sync_playwright is None:
        pytest.skip("playwright not installed")
    from electra_backend.assistant.agent import Assistant

    store = Store(str(tmp_path / "ai.sqlite"))
    pid = import_qet_file(store, FIXTURE)
    llm = _ScriptedLLM()
    httpd = serve(store, port=0, assistant=Assistant(store, backend=llm))
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    cdc = tmp_path / "Cahier des charges.docx"
    cdc.write_bytes(_docx_bytes(["Client SOREL", "Mise en service le 15/12/2026"]))
    dwg = tmp_path / "plan.dwg"
    dwg.write_bytes(b"AC1027")
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**({"executable_path": CHROMIUM} if CHROMIUM else {}))
            page = browser.new_page(viewport={"width": 1600, "height": 1000})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: d.accept())
            page.goto(base + "/")
            page.wait_for_timeout(2500)
            page.evaluate("try { localStorage.removeItem('electra.manage.ai') } catch (e) {}")
            page.click("#tbar-module")
            page.locator('.tbar-mod-item[data-module="manage"]').click()
            page.wait_for_timeout(1500)
            page.click(f'#mg-table tr[data-pid="{pid}"]')
            page.wait_for_timeout(1500)
            # documents: attach two files (any format is kept)
            assert "Aucun document" in page.inner_text("#mg-docs")
            page.set_input_files("#mg-doc-file", [str(cdc), str(dwg)])
            page.wait_for_timeout(2000)
            assert "2 document(s) joint(s)" in page.inner_text("#mg-msg")
            rows = page.locator("#mg-docs tr[data-doc]")
            assert rows.count() == 2 and "Cahier des charges.docx" in rows.nth(0).inner_text()
            assert rows.nth(0).locator("[data-analyze]").count() == 1 and rows.nth(1).locator("[data-analyze]").count() == 0
            href = rows.nth(0).locator("a").get_attribute("href")
            assert href.startswith("/manage/files/pf_")
            # the assistant is closed; "Analyser" opens it beside the sheet and hands the document over
            assert not page.is_visible("#mg-ai-dock")
            rows.nth(0).locator("[data-analyze]").click()
            page.wait_for_timeout(3000)
            assert page.is_visible("#mg-ai-dock") and page.locator("#mg-ai-dock #panel-assistant").count() == 1
            log = page.inner_text("#ai-log")
            assert "Analyse le document « Cahier des charges.docx »" in log and "Cahier des charges.docx" in log
            assert any(b.get("type") == "attachment" for b in llm.last)  # the document reached the model
            card = page.locator("#mg-ai-dock .ai-proposal")
            assert card.count() == 1 and "Planning tiré du cahier des charges" in card.inner_text()
            assert "Ajouter le jalon « Mise en service »" in card.inner_text()
            # nothing changed before Apply
            assert page.input_value("#mg-f-client") == ""
            card.locator("button.primary").click()
            page.wait_for_timeout(2000)
            assert "Modifications de l'assistant appliquées" in page.inner_text("#mg-msg")
            assert page.input_value("#mg-f-client") == "SOREL" and page.locator("#mg-ai-dock #panel-assistant").count() == 1
            page.click('.mg-tab[data-tab="tasks"]')
            page.wait_for_timeout(600)
            assert "Schéma de puissance" in page.input_value('#mg-pane tr[data-kind="task"] input[data-f="title"]')
            # the Manage chips; closing gives the panel back to the editor
            assert "Quelles tâches sont en retard ?" in page.inner_text("#ai-suggestions")
            page.click("#mg-ai-close")
            page.wait_for_timeout(500)
            assert not page.is_visible("#mg-ai-dock")
            assert page.evaluate("document.getElementById('panel-assistant').parentElement.id") == "sidebar-right"
            page.click("#mg-ai-toggle")
            page.wait_for_timeout(800)
            page.evaluate("electraSetModule('design')")
            page.wait_for_timeout(1500)
            assert page.evaluate("document.getElementById('panel-assistant').parentElement.id") == "sidebar-right"
            assert page.evaluate("window.aiHost") is None
            # the document can be deleted
            page.evaluate("electraSetModule('manage')")
            page.wait_for_timeout(1500)
            page.click('.mg-tab[data-tab="sheet"]')
            page.wait_for_timeout(600)
            page.locator("#mg-docs [data-docdel]").nth(1).click()
            page.wait_for_timeout(1200)
            assert page.locator("#mg-docs tr[data-doc]").count() == 1 and "Document supprimé" in page.inner_text("#mg-msg")
            browser.close()
    finally:
        httpd.shutdown()
        store.close()
    assert not errors, errors


def test_manage_rename_project(ui):
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1500)
    # in the sheet: ✎ turns the title into a field; Escape cancels, Enter saves
    assert ui.page.get_attribute("#mg-ren", "title") == "Renommer le projet"
    ui.page.click("#mg-ren")
    ui.page.fill("#mg-ren-input", "Annulé")
    ui.page.press("#mg-ren-input", "Escape")
    ui.wait(400)
    assert ui.page.inner_text("#mg-title-h") == "qet_features"
    ui.page.click("#mg-ren")
    ui.page.fill("#mg-ren-input", "Armoire pompage P3")
    ui.page.press("#mg-ren-input", "Enter")
    ui.wait(1800)
    assert ui.page.inner_text("#mg-title-h") == "Armoire pompage P3" and "Projet renommé" in ui.page.inner_text("#mg-msg")
    assert ui.page.input_value("#mg-p-title") == "Armoire pompage P3"  # the model's title follows
    assert ui.api("get_project_properties")["data"]["title"] == "Armoire pompage P3"
    # from the dashboard (dialog)
    ui.page.click("#mg-back")
    ui.wait(1000)
    assert "Armoire pompage P3" in ui.page.inner_text(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.prompt_answer = "Armoire P3 — rév. B"
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"] [data-renp]')
    ui.wait(1800)
    assert "Armoire P3 — rév. B" in ui.page.inner_text(f'#mg-table tr[data-pid="{ui.pid}"]')
    assert "Projet renommé" in ui.page.inner_text("#mg-dmsg") and not ui.page.is_visible("#mg-sheet")
    # EtapX Schematic shows the new title
    titles = json.loads(urllib.request.urlopen(f"{ui.base}/projects").read())["projects"]
    assert any(p["id"] == ui.pid and p["title"] == "Armoire P3 — rév. B" for p in titles)


def test_manage_project_hierarchy_and_types(ui):
    _to_manage(ui)
    # a management project (no schematic): created here, never listed in EtapX Schematic
    ui.page.click("#mg-new")
    ui.wait(400)
    ui.page.fill("#mg-new-t", "Site Usine Nord")
    ui.page.check('input[name="mg-new-type"][value="manage"]')
    ui.page.click("#mg-new-form button[type=submit]")
    ui.wait(1800)
    assert "Site Usine Nord" in ui.page.inner_text(".mg-sheet-title") and ui.page.query_selector(".mg-sheet-title .mg-sch.off")
    assert not ui.page.query_selector("#mg-open-design")  # no schematic: no EtapX Schematic
    tabs = ui.page.locator(".mg-tab").all_inner_texts()
    assert not any("Versions" in t or "Historique" in t for t in tabs) and any("Sous-projets" in t for t in tabs)
    assert "Folios" not in ui.page.inner_text(".mg-kpis") and not ui.page.query_selector("#mg-p-title")
    site = ui.page.evaluate("electraManage.state().pid")
    titles = [p["title"] for p in json.loads(urllib.request.urlopen(f"{ui.base}/projects").read())["projects"]]
    assert "Site Usine Nord" not in titles
    # a management sub-project, from the Sous-projets tab
    ui.page.click('.mg-tab[data-tab="subs"]')
    ui.page.click("#mg-sub-new")
    ui.wait(400)
    assert ui.page.input_value("#mg-new-parent") == site
    ui.page.fill("#mg-new-t", "Génie civil")
    ui.page.check('input[name="mg-new-type"][value="manage"]')
    ui.page.click("#mg-new-form button[type=submit]")
    ui.wait(1800)
    assert "Site Usine Nord" in ui.page.inner_text(".mg-crumbs") and "Génie civil" in ui.page.inner_text(".mg-crumbs")
    # attach the existing EtapX Schematic project under the site
    ui.page.click('.mg-crumbs a[data-goto]')
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="subs"]')
    ui.page.select_option("#mg-sub-pick", ui.pid)
    ui.page.click("#mg-sub-attach")
    ui.wait(1500)
    assert "Projet rattaché" in ui.page.inner_text("#mg-msg")
    rows = ui.page.locator("#mg-pane tr[data-sub]")
    assert rows.count() == 2 and rows.locator("[data-subopen]").count() == 1  # only the Design one opens in the editor
    # the dashboard is a tree; Σ on the parent; collapse hides the sub-projects
    ui.page.click("#mg-back")
    ui.wait(1200)
    order = [r.get_attribute("data-pid") for r in ui.page.query_selector_all("#mg-table tr[data-pid]")]
    assert order.index(site) < order.index(ui.pid)
    assert ui.page.locator(f'#mg-table tr[data-pid="{site}"] [data-open]').count() == 0
    assert ui.page.locator(f'#mg-table tr[data-pid="{ui.pid}"] [data-open]').count() == 1
    # no sub-project count in the row (space): it is the tooltip of the name
    assert "sous-projet" not in ui.page.inner_text(f'#mg-table tr[data-pid="{site}"]')
    assert ui.page.get_attribute(f'#mg-table tr[data-pid="{site}"] .c-project strong', "title") == "2 sous-projet(s)"
    ui.page.click(f'#mg-table tr[data-pid="{site}"] [data-twisty]')
    ui.wait(300)
    assert not ui.page.query_selector(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.page.click(f'#mg-table tr[data-pid="{site}"] [data-twisty]')
    ui.wait(300)
    # the parent can be changed from the Fiche; a loop is refused
    ui.page.click(f'#mg-table tr[data-pid="{site}"]')
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="sheet"]')
    opts = ui.page.locator("#mg-f-parent option").all_inner_texts()
    assert not any("Génie civil" in o for o in opts) and not any("Site Usine Nord" in o for o in opts)
    # the Design project made a management project: confirmed, then it leaves EtapX Schematic's list
    ui.page.evaluate(f"electraManage.openSheet('{ui.pid}')")
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="sheet"]')
    ui.page.select_option("#mg-f-type", "manage")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1800)
    assert ui.page.query_selector(".mg-sheet-title .mg-sch.off") and not ui.page.query_selector("#mg-open-design")
    ids = [p["id"] for p in json.loads(urllib.request.urlopen(f"{ui.base}/projects").read())["projects"]]
    assert ui.pid not in ids
    # and back
    ui.page.select_option("#mg-f-type", "design")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1800)
    assert ui.page.query_selector("#mg-open-design")
    # detach from the site
    ui.page.select_option("#mg-f-parent", "")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    assert not ui.page.query_selector(".mg-crumbs")


def test_3dinsight_opens_on_the_glb_camera(ui):
    import math
    import sys
    sys.path.insert(0, HERE)
    from glb_sample import build_sample_glb

    glb = os.path.join(tempfile.mkdtemp(), "atelier_cams.glb")
    with open(glb, "wb") as f:
        f.write(build_sample_glb(cameras=True))
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(800)
    ui.page.set_input_files("#in-file", glb)
    ui.wait(2500)
    if not ui.page.evaluate("window.electraInsight.state()")["gl"]:
        pytest.skip("no WebGL2 in this browser")
    st = lambda: ui.page.evaluate("window.electraInsight.state()")
    nav = lambda: ui.page.evaluate("window.electraInsight.nav()")
    cams = ui.page.evaluate("window.electraInsight.cameras()")
    assert [c["name"] for c in cams] == ["Entrée atelier", "Vue de dessus"] and cams[1]["ortho"]
    # the model opens on its first camera: eye, direction and vertical field of view of the GLB
    n, c = nav(), st()["cam"]
    assert all(abs(a - b) < 1e-3 for a, b in zip(n["eye"], [0, 2, 12])), n["eye"]
    assert abs(n["yaw"]) < 1e-6 and abs(n["pitch"]) < 1e-6 and abs(c["fov"] - 0.5) < 1e-6
    # the cameras are listed with the viewpoints; the plan view looks down, oriented by the camera's up axis
    assert "caméras du modèle" in ui.page.inner_text("#in-views-sec").lower()
    ui.page.click('#in-views-sec [data-cam="1"]')
    ui.wait(1500)
    n, c = nav(), st()["cam"]
    assert abs(n["pitch"] - 1.55) < 1e-6 and abs(c["fov"] - 0.8) < 1e-6
    assert abs(math.atan2(math.sin(n["yaw"]), math.cos(n["yaw"]))) < 1e-6  # screen up = world -Z, as in the GLB
    # fit all keeps the lens; a saved viewpoint stores it
    ui.page.click('#in-views-sec [data-cam="0"]')
    ui.wait(1500)
    ui.prompt_answer = "Comme la caméra"
    ui.page.click("#in-view-add")
    ui.wait(1000)
    views = ui.page.evaluate("window.electraInsight.state()")
    mid = views["modelId"]
    saved = json.loads(urllib.request.urlopen(f"{ui.base}/insight/models/{mid}").read())["model"]["views"]
    assert saved[-1]["name"] == "Comme la caméra" and abs(saved[-1]["fov"] - 0.5) < 1e-4


def test_manage_assistant_same_panel_as_design(ui):
    # in EtapX Schematic: the etap AI assistant tab and its dashboard
    ui.page.click('.panel-tab[data-panel="assistant"]')
    ui.wait(1500)
    assert ui.page.is_visible("#panel-assistant .aid") and "folio(s)" in ui.page.inner_text("#panel-assistant .aid")
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1200)
    assert "etap AI assistant" in ui.page.inner_text("#mg-ai-toggle")
    ui.page.click("#mg-ai-toggle")
    ui.wait(2500)
    # the same panel, branding and dashboard, now about the project's management
    assert "etap AI assistant" in ui.page.inner_text("#mg-ai-dock > header")
    aid = ui.page.locator("#mg-ai-dock #panel-assistant .aid")
    assert aid.is_visible()
    txt = aid.inner_text()
    assert "Tâches :" in txt and "Compléter la fiche projet" in txt and "Résume l'avancement du projet" in txt
    assert "folio(s)" in txt  # an EtapX Schematic project: its schematic too
    # a recommended action sends its prompt to the assistant
    ui.page.locator("#mg-ai-dock .aid-row", has_text="Préparer le planning").click()
    ui.wait(2500)
    assert "Propose des jalons et des tâches" in ui.page.inner_text("#ai-log")
    # back in EtapX Schematic: the panel and its dashboard are the editor's again
    ui.page.click("#tbar-module")
    ui.page.locator('.tbar-mod-item[data-module="design"]').click()
    ui.wait(3000)
    assert ui.page.evaluate("document.getElementById('panel-assistant').parentElement.id") == "sidebar-right"
    ui.page.click("#aid-toggle") if ui.page.query_selector("#aid-toggle") else None
    data = ui.page.evaluate("fetch('/assistant/dashboard?project_id=' + state.projectId).then(r => r.json())")
    assert not any(i["id"].startswith("mg_") for i in data["insights"])


def test_manage_assistant_column_resizable(ui):
    _to_manage(ui)
    ui.page.evaluate("try { localStorage.removeItem('electra.manage.aiWidth') } catch (e) {}")
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1200)
    ui.page.click("#mg-ai-toggle")
    ui.wait(1500)
    width = lambda: ui.page.evaluate("document.getElementById('mg-ai-dock').getBoundingClientRect().width")
    assert abs(width() - 400) < 2
    box = ui.page.locator("#mg-ai-grip").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    ui.page.mouse.move(x, y)
    ui.page.mouse.down()
    ui.page.mouse.move(x - 150, y, steps=6)
    ui.page.mouse.up()
    ui.wait(300)
    assert abs(width() - 550) < 3
    # remembered: still 550 after the sheet is drawn again
    ui.page.click('.mg-tab[data-tab="tasks"]')
    ui.wait(500)
    assert abs(width() - 550) < 3
    assert ui.page.evaluate("localStorage.getItem('electra.manage.aiWidth')") == "550"
    # not narrower than 300 px; double-click: back to the default
    box = ui.page.locator("#mg-ai-grip").bounding_box()
    x = box["x"] + box["width"] / 2
    ui.page.mouse.move(x, y)
    ui.page.mouse.down()
    ui.page.mouse.move(x + 600, y, steps=6)
    ui.page.mouse.up()
    ui.wait(300)
    assert abs(width() - 300) < 3
    ui.page.dblclick("#mg-ai-grip")
    ui.wait(300)
    assert abs(width() - 400) < 2


def test_manage_project_overview_rich_text(ui):
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="sheet"]')
    ed = "#mg-f-description"
    assert ui.page.get_attribute(ed, "contenteditable") == "true"
    assert ui.page.locator(ed).bounding_box()["height"] >= 255  # larger by default
    titles = ui.page.locator(".mg-rte-bar [data-rte]").evaluate_all("bs => bs.map(b => b.title)")
    assert "Gras (Ctrl+B)" in titles and "Liste à puces" in titles and "Lien" in titles
    # a heading, a bold word, a list: the toolbar
    ui.page.click(ed)
    ui.page.click('[data-rte="h2"]')
    ui.page.keyboard.type("Contexte")
    ui.page.keyboard.press("Enter")
    ui.page.click('[data-rte="p"]')
    ui.page.keyboard.type("Armoire ")
    ui.page.keyboard.press("Control+b")
    ui.page.keyboard.type("TGBT")
    ui.page.keyboard.press("Control+b")
    ui.page.keyboard.press("Enter")
    ui.page.click('[data-rte="insertUnorderedList"]')
    ui.page.keyboard.type("Lot 1")
    ui.page.keyboard.press("Enter")
    ui.page.keyboard.type("Lot 2")
    assert "on" in ui.page.get_attribute('[data-rte="insertUnorderedList"]', "class")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    meta = json.loads(urllib.request.urlopen(f"{ui.base}/manage/projects/{ui.pid}").read())["project"]["meta"]
    d = meta["description"]
    assert "<h2>Contexte</h2>" in d and ("<b>TGBT</b>" in d or "<strong>TGBT</strong>" in d) and "<li>Lot 1</li>" in d and "<li>Lot 2</li>" in d
    # shown back formatted
    assert ui.page.locator(f"{ed} h2").inner_text() == "Contexte" and ui.page.locator(f"{ed} li").count() == 2
    # stored HTML is whitelisted (server side): no script, no handler, no javascript: link
    req = urllib.request.Request(f"{ui.base}/manage/projects/{ui.pid}/meta", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"description": '<p onclick="x()">Hi</p><script>alert(1)</script><a href="javascript:alert(1)">l</a>'}).encode())
    d = json.loads(urllib.request.urlopen(req).read())["meta"]["description"]
    assert d == "<p>Hi</p><a>l</a>"


def test_manage_typed_version_number(ui):
    _to_manage(ui)
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="sheet"]')
    ui.page.fill("#mg-f-version", "V2.1")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    assert ui.page.input_value("#mg-f-version") == "V2.1" and "Version V2.1" in ui.page.inner_text(".mg-sheet-title")
    ui.page.click("#mg-back")
    ui.wait(1000)
    assert "V2.1" in ui.page.inner_text(f'#mg-table tr[data-pid="{ui.pid}"]')
    # a frozen version (Versions tab) takes precedence in the dashboard and the title
    urllib.request.urlopen(urllib.request.Request(f"{ui.base}/manage/projects/{ui.pid}/items", method="POST",
                           headers={"Content-Type": "application/json"}, data=json.dumps({"kind": "version", "label": "B"}).encode())).read()
    ui.page.evaluate("electraSetModule('design')")
    ui.wait(800)
    _to_manage(ui)
    row = ui.page.inner_text(f'#mg-table tr[data-pid="{ui.pid}"]')
    assert "B" in row.split() and "V2.1" not in row


def test_3dinsight_associates_management_projects(ui):
    import sys
    sys.path.insert(0, HERE)
    from glb_sample import build_sample_glb

    req = urllib.request.Request(f"{ui.base}/manage/projects", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"title": "Site Usine Nord", "type": "manage"}).encode())
    site = json.loads(urllib.request.urlopen(req).read())["project"]["id"]
    glb = os.path.join(tempfile.mkdtemp(), "site.glb")
    with open(glb, "wb") as f:
        f.write(build_sample_glb())
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(800)
    ui.page.set_input_files("#in-file", glb)
    ui.wait(2500)
    # both kinds of project, told apart by group
    groups = ui.page.locator("#in-model-project optgroup").evaluate_all("gs => gs.map(g => [g.label, g.children.length])")
    assert groups == [["Projets schématiques (EtapX Schematic)", 2], ["Projets non schématiques", 1]], groups
    assert ui.page.locator("#in-project optgroup").count() == 2
    ui.page.select_option("#in-model-project", site)
    ui.wait(1500)
    st = ui.page.evaluate("window.electraInsight.state()")
    assert st["projectId"] == site
    # a management project has no schematic: no "Open in EtapX Schematic", a note instead
    assert not ui.page.query_selector("#in-open-design") and "Projet non schématique" in ui.page.inner_text(".in-assoc")
    # and the module switcher does not take it to the editor
    ui.page.click("#tbar-module")
    ui.page.locator('.tbar-mod-item[data-module="design"]').click()
    ui.wait(1500)
    assert ui.page.evaluate("state.projectId") != site
    # with an EtapX Schematic project, the button is back
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="insight"]')
    ui.wait(1500)
    ui.page.select_option("#in-model-project", ui.pid)
    ui.wait(1500)
    assert ui.page.query_selector("#in-open-design")


def test_manage_project_types(ui):
    _to_manage(ui)
    # a type chosen in the new-project dialog (a preset, shown in the UI language, stored by key)
    ui.page.click("#mg-new")
    ui.wait(400)
    ui.page.fill("#mg-new-t", "Coordination chantier")
    opts = ui.page.locator("#mg-new-cat-list option").evaluate_all("os => os.map(o => o.value)")
    assert opts[:7] == ["Management", "Ingénierie système", "Ingénierie installation", "Fabrication", "Gouvernance et coordination",
                        "Gestion des coûts et achats", "Essais et mise en service"]
    ui.page.fill("#mg-new-cat", "Gouvernance et coordination")
    ui.page.check('input[name="mg-new-type"][value="manage"]')
    ui.page.click("#mg-new-form button[type=submit]")
    ui.wait(1800)
    title = ui.page.inner_text(".mg-sheet-title")
    assert "Gouvernance et coordination" in title and "schématique" not in title.lower()
    assert ui.page.get_attribute(".mg-sheet-title .mg-sch", "title").startswith("Non schématique")
    pid = ui.page.evaluate("electraManage.state().pid")
    meta = json.loads(urllib.request.urlopen(f"{ui.base}/manage/projects/{pid}").read())["project"]["meta"]
    assert meta["category"] == "governance" and meta["type"] == "manage"
    # a type typed in English maps to the preset (the former name « Engineering » too); any other text is a custom type
    ui.page.click('.mg-tab[data-tab="sheet"]')
    ui.page.fill("#mg-f-category", "Engineering")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    assert ui.page.input_value("#mg-f-category") == "Ingénierie système"
    ui.page.fill("#mg-f-category", "Installation engineering")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    assert ui.page.input_value("#mg-f-category") == "Ingénierie installation"
    ui.page.fill("#mg-f-category", "Mise en conformité CEM")
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1500)
    meta = json.loads(urllib.request.urlopen(f"{ui.base}/manage/projects/{pid}").read())["project"]["meta"]
    assert meta["category"] == "Mise en conformité CEM"
    # the dashboard shows the type and the schematic flag; the custom type is offered for the next projects
    ui.page.click("#mg-back")
    ui.wait(1000)
    assert "Mise en conformité CEM" in ui.page.inner_text(f'#mg-table tr[data-pid="{pid}"] .c-type')
    # the schematic flag is a boolean icon in its own column (tooltip carries the text)
    assert ui.page.get_attribute(f'#mg-table tr[data-pid="{pid}"] .c-schematic .mg-sch', "data-schematic") == "false"
    assert ui.page.get_attribute(f'#mg-table tr[data-pid="{ui.pid}"] .c-schematic .mg-sch', "data-schematic") == "true"
    assert ui.page.get_attribute(f'#mg-table tr[data-pid="{ui.pid}"] .c-schematic .mg-sch', "title").startswith("Schématique")
    ui.page.fill("#mg-search", "conformité")
    ui.wait(300)
    assert ui.page.locator("#mg-table tr[data-pid]").count() == 1
    ui.page.fill("#mg-search", "")
    ui.page.click("#mg-new")
    ui.wait(400)
    assert "Mise en conformité CEM" in ui.page.locator("#mg-new-cat-list option").evaluate_all("os => os.map(o => o.value)")
    ui.page.click("#mg-new-cancel")


def test_manage_dashboard_assistant(ui):
    _to_manage(ui)
    ui.page.evaluate("try { localStorage.removeItem('electra.manage.ai') } catch (e) {}")
    assert "etap AI assistant" in ui.page.inner_text("#mg-ai-toggle-d") and not ui.page.is_visible("#mg-ai-dock-d")
    ui.page.click("#mg-ai-toggle-d")
    ui.wait(2500)
    # the same panel, beside the project list, about every project
    assert ui.page.is_visible("#mg-ai-dock-d") and ui.page.locator("#mg-ai-dock-d #panel-assistant").count() == 1
    assert ui.page.is_visible("#mg-table")
    aid = ui.page.inner_text("#mg-ai-dock-d .aid")
    assert "projet(s) actif(s)" in aid and "Résume l'état du portefeuille" in aid
    ui.page.locator("#mg-ai-dock-d .aid-row", has_text="Résume l'état du portefeuille").click()
    ui.wait(2500)
    assert "projet(s) actif(s)" in ui.page.inner_text("#ai-log")  # offline answer from the portfolio
    # into a project sheet: the panel follows, about that project; back: the portfolio again
    ui.page.click(f'#mg-table tr[data-pid="{ui.pid}"]')
    ui.wait(2500)
    assert ui.page.locator("#mg-ai-dock #panel-assistant").count() == 1 and "Tâches :" in ui.page.inner_text("#mg-ai-dock .aid")
    ui.page.click("#mg-back")
    ui.wait(2500)
    assert ui.page.locator("#mg-ai-dock-d #panel-assistant").count() == 1 and "projet(s) actif(s)" in ui.page.inner_text("#mg-ai-dock-d .aid")
    # closing gives it back to the editor
    ui.page.click("#mg-ai-close-d")
    ui.wait(500)
    assert not ui.page.is_visible("#mg-ai-dock-d")
    assert ui.page.evaluate("document.getElementById('panel-assistant').parentElement.id") == "sidebar-right"


def test_manage_dashboard_columns_toggle(ui):
    _to_manage(ui)
    heads = lambda: ui.page.locator("#mg-table thead th").evaluate_all("ts => ts.map(t => t.className)")
    assert "c-client" in heads() and "c-schematic" in heads()
    n = len(heads())
    ui.page.click("#mg-cols")
    assert ui.page.is_visible("#mg-cols-pop")
    labels = ui.page.locator("#mg-cols-pop label").all_inner_texts()
    assert "Client" in labels and "Schéma" in labels and not any("Projet" == l.strip() for l in labels)
    ui.page.uncheck('#mg-cols-pop [data-col="client"]')
    ui.page.uncheck('#mg-cols-pop [data-col="devices"]')
    ui.wait(200)
    assert "c-client" not in heads() and "c-devices" not in heads() and len(heads()) == n - 2
    row = ui.page.locator(f'#mg-table tr[data-pid="{ui.pid}"] td').count()
    assert row == n - 2  # the cells follow the headers
    assert "(" in ui.page.inner_text("#mg-cols")  # count of visible columns
    # outside click closes; the choice is remembered after a reload
    ui.page.click("#mg-title")
    assert not ui.page.is_visible("#mg-cols-pop")
    ui.page.reload()
    _to_manage(ui)
    assert "c-client" not in heads() and "c-devices" not in heads()
    ui.page.click("#mg-cols")
    ui.page.click("#mg-cols-all")
    ui.wait(200)
    assert len(heads()) == n and ui.page.is_disabled("#mg-cols-all")


def open_manufacturing(ui):
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="manufacturing"]')
    ui.wait(1200)


def _mf(ui):
    return ui.page.evaluate("window.electraManufacturing.state()")


def test_manufacturing_module(ui):
    ui.page.click("#tbar-module")
    item = ui.page.locator('.tbar-mod-item[data-module="manufacturing"]')
    assert "EtapX Manufacturing" in item.inner_text() and "ordres de fabrication" in item.inner_text()
    item.click()
    ui.wait(1200)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Manufacturing"
    assert ui.page.inner_text(".tbar-tagline").startswith("Préparation de la fabrication des armoires")
    assert ui.page.is_visible("#manufacturing-view") and not ui.page.is_visible("#toolbar") and not ui.page.is_visible("#canvas")
    assert not ui.page.is_visible("#warehouse-view") and not ui.page.is_visible("#catalog-view")
    # the project of the editor, its location +CAB1 in the side panel, the BOM by default
    st = _mf(ui)
    assert st["projectId"] == ui.pid and st["view"] == "bom"
    assert [l["code"] for l in st["overview"]["locations"]] == ["+CAB1"]
    assert "+CAB1" in ui.page.inner_text("#mf-locs")
    assert "LC1D09" in ui.page.inner_text("#mf-body") and ui.page.query_selector("tr.mf-missing")  # X1 terminals: no reference
    assert ui.page.inner_text('[data-mf-view="bom"] em') == "5"
    # wiring list: twin ferrule on K1, default length per location
    ui.page.click('[data-mf-view="wiring"]')
    ui.wait(700)
    assert "0.75 mm²" in ui.page.inner_text("#mf-body") and "Embouts" in ui.page.inner_text("#mf-tools")
    assert ui.page.query_selector("#mf-len") is None  # no location chosen yet
    ui.page.click('#mf-locs [data-loc="+CAB1"]')
    ui.wait(700)
    assert _mf(ui)["loc"] == "+CAB1"
    ui.page.fill("#mf-len", "0.8")
    ui.page.click("#mf-len-save")
    ui.wait(900)
    assert _mf(ui)["settings"]["lengths"] == {"+CAB1": 0.8}
    assert _mf(ui)["data"]["totals"]["length_m"] == 4.0
    # labels: the kinds can be unticked; the location prefix is a setting
    ui.page.click('[data-mf-view="labels"]')
    ui.wait(700)
    assert _mf(ui)["data"]["totals"]["total"] == 13
    ui.page.uncheck('#mf-tools [data-kind="wire"]')
    ui.wait(700)
    assert _mf(ui)["data"]["totals"] == {"wire": 0, "terminal": 2, "device": 3, "total": 5}
    ui.page.check("#mf-prefix")
    ui.wait(700)
    assert "+CAB1-K1" in ui.page.inner_text("#mf-body")
    ui.page.check('#mf-tools [data-kind="wire"]')
    ui.wait(500)
    # manufacturing orders: create one for +CAB1, tick steps, change status
    ui.page.click('[data-mf-view="orders"]')
    ui.wait(700)
    assert "Aucun ordre de fabrication" in ui.page.inner_text("#mf-body")
    ui.page.click("#mf-new")
    ui.wait(300)
    ui.page.fill("#mf-n-title", "Armoire de commande")
    ui.page.fill("#mf-n-assignee", "Atelier")
    ui.page.click("#fn-ok")
    ui.wait(1200)
    st = _mf(ui)
    assert st["sel"] and st["rightOpen"] and st["rtab"] == "inspector"
    assert "OF-0001" in ui.page.inner_text("#mf-body") and "OF-0001" in ui.page.inner_text("#mf-detail")
    assert "5 fil(s)" in ui.page.inner_text("#mf-o-scope")
    ui.page.check('#mf-detail [data-step="0"]')
    ui.wait(800)
    ui.page.check('#mf-detail [data-step="1"]')
    ui.wait(800)
    assert "50 %" in ui.page.inner_text("#mf-detail")
    ui.page.select_option("#mf-o-status", "in_progress")
    ui.page.click("#mf-o-save")
    ui.wait(900)
    o = _mf(ui)["data"]["orders"][0]
    assert o["status"] == "in_progress" and o["progress"] == 50 and not o["stale"]
    # the schematic changes in EtapX Schematic: the order says so, until the revision is taken into account
    r = ui.api("rename_reference", {"device_id": K1, "new_designation": "K7"})
    assert r["ok"] and r.get("status") == "committed", r
    ui.page.click('[data-mf-view="bom"]')
    ui.wait(500)
    ui.page.click('[data-mf-view="orders"]')
    ui.wait(900)
    assert "Schéma modifié" in ui.page.inner_text("#mf-body")
    ui.page.click(".mf-order")
    ui.wait(900)
    ui.page.click("#mf-resync")
    ui.wait(1000)
    assert not _mf(ui)["data"]["orders"][0]["stale"]
    # the etap AI assistant, docked on the right, with the module's own welcome
    ui.page.click("#mf-ai-toggle")
    ui.wait(600)
    assert ui.page.is_visible("#mf-ai-slot #panel-assistant")
    assert ui.page.evaluate("window.aiHost && window.aiHost.module") == "manufacturing"
    # leaving the module gives the assistant back to the editor
    ui.page.click("#tbar-module")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(1000)
    assert not ui.page.query_selector("#mf-ai-slot #panel-assistant")
    assert ui.page.evaluate("window.aiHost") is None


# ---------------------------------------------------------------- annotations on any object (annotations.js)


def _annot_api(ui, method, path, body=None):
    req = urllib.request.Request(ui.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def test_annotate_a_device_marker_drawer_reply_and_resolve(ui):
    ui.page.evaluate("localStorage.setItem('electra.identity', JSON.stringify({name: 'Thierry Olives', email: 't@etap.com'}))")
    ui.page.reload()  # the identity is read when the page loads
    ui.wait(2500)
    ui.page.click('.device-row:has-text("S1")')
    ui.wait(800)
    assert ui.page.is_visible("#panel-inspector .an-sec")
    ui.page.click("#panel-inspector .an-sec-add")
    ui.page.click(".an-pill.t-issue")
    ui.page.fill("#an-m-text", "Calibre à confirmer")
    ui.page.click("#an-m-save")
    ui.wait(1200)
    assert len(ui.page.query_selector_all("#canvas .an-mark")) == 1
    assert ui.page.inner_text("#tbar-annot .an-badge") == "1"
    assert "Calibre à confirmer" in ui.page.inner_text("#panel-inspector .an-sec")
    # the marker opens the panel on that object; the card opens the detail
    ui.page.click("#canvas .an-mark")
    ui.wait(1000)
    assert ui.page.is_visible("#an-drawer") and "S1" in ui.page.inner_text("#an-drawer .an-target-filter")
    ui.page.click(".an-card")
    ui.wait(800)
    ui.page.fill("#an-reply", "16 A confirmé")
    ui.page.click("#an-reply-res")
    ui.wait(1000)
    a = _annot_api(ui, "GET", f"/annotations?project_id={ui.pid}")["annotations"][0]
    assert a["status"] == "resolved" and a["reply_count"] == 1 and a["author"]["name"] == "Thierry Olives"
    assert ui.page.query_selector("#tbar-annot .an-badge").is_hidden()
    # a folio-level annotation: nothing selected -> the inspector shows the folio's section, the explorer a counter
    ui.page.keyboard.press("Escape")
    _annot_api(ui, "POST", "/annotations", {"project_id": ui.pid, "target": "folio:1", "type": "review", "body": "Cartouche"})
    ui.page.evaluate("window.electraAnnot.refresh()")
    ui.wait(1000)
    assert ui.page.query_selector(".ex-folio .an-chip") is not None


def test_annotation_follows_the_object_into_other_modules_and_review(ui):
    _annot_api(ui, "POST", "/annotations", {"project_id": ui.pid, "target": "location:+CAB1", "type": "question", "body": "Place ?"})
    _annot_api(ui, "POST", "/annotations", {"project_id": ui.pid, "target": f"device:{S1}", "type": "issue", "body": "Calibre"})
    ui.page.evaluate("window.electraAnnot.refresh()")
    ui.wait(800)
    # EtapX Model: counter on the location card, section with "include what it contains"
    ui.page.evaluate("window.electraSetModule('warehouse')")
    ui.wait(2000)
    ui.page.click('[data-wh-view="locs"]')
    ui.wait(600)
    assert ui.page.query_selector('#warehouse-view .cat-card[data-code="+CAB1"] .an-chip') is not None
    ui.page.click('#warehouse-view .cat-card[data-code="+CAB1"]')
    ui.wait(1000)
    sec = "#wh-detail .an-sec"
    assert "Place ?" in ui.page.inner_text(sec) and "Calibre" not in ui.page.inner_text(sec)
    ui.page.check(f"{sec} .an-sub-chk")
    ui.wait(800)
    assert "Calibre" in ui.page.inner_text(sec)
    # review mode: each annotation opens in its object's module
    ui.page.evaluate("window.electraAnnot.open({})")
    ui.wait(1000)
    ui.page.click("#an-review")
    ui.wait(2000)
    assert ui.page.inner_text(".an-rv-pos") == "1 / 2"
    ui.page.click('[data-rv="1"]')
    ui.wait(2000)
    assert ui.page.inner_text(".an-rv-pos") == "2 / 2"
    modules = {ui.page.evaluate("document.body.dataset.module")}
    ui.page.click('[data-rv="-1"]')
    ui.wait(2000)
    modules.add(ui.page.evaluate("document.body.dataset.module"))
    assert modules == {"warehouse", "design"}
    ui.page.click('[data-rv="stop"]')
    assert ui.page.query_selector("#an-review-bar") is None


def test_edit_an_annotation_and_process_the_actions_with_ai(ui):
    a = _annot_api(ui, "POST", "/annotations", {"project_id": ui.pid, "target": f"device:{K1}", "type": "action", "body": "renomme K1 en KM101"})["annotation"]
    ui.page.evaluate("window.electraAnnot.open({})")
    ui.wait(1200)
    # edit from the list: the pencil opens the sheet in edit mode
    ui.page.hover(".an-card")
    ui.page.click(".an-card .an-card-edit")
    ui.wait(800)
    assert ui.page.is_visible("#an-e-body")
    ui.page.fill("#an-e-title", "Repérage")
    ui.page.select_option('#an-detail select[data-f="priority"]', "high")
    ui.wait(400)
    # nothing is sent before Save
    got = _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]
    assert got["title"] == "" and got["priority"] != "high"
    assert ui.page.is_visible("#an-savebar") and ui.page.is_disabled("#an-reply-go")
    ui.page.click("#an-save")
    ui.wait(800)
    got = _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]
    assert got["title"] == "Repérage" and got["priority"] == "high"
    assert [e["kind"] for e in got["events"]].count("edited") == 1  # one save, one history entry
    assert not ui.page.is_visible("#an-savebar")
    # back to the list: the open actions can be handed to the assistant
    ui.page.click("#an-back")
    ui.wait(1000)
    assert ui.page.is_visible("#an-ai-all")
    ui.page.click("#an-ai-all")
    ui.wait(3000)
    assert "KM101" in ui.page.inner_text("#ai-log")
    got = _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]
    assert got["status"] == "in_progress" and "KM101" in got["replies"][-1]["body"]
    assert "KM101" in [d["reference"] for d in ui.api("find_device")["data"]]
    # the assistant asks whether the result is OK: yes -> the annotation is closed
    ui.wait(800)
    assert ui.page.is_visible("#ai-log .an-check-card")
    ui.page.click("#ai-log .an-check-card .an-check-ok")
    ui.wait(1000)
    assert _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]["status"] == "closed"
    assert "clôturée" in ui.page.inner_text("#ai-log .an-check-card")


def test_annotation_changes_wait_for_save_and_annotations_can_be_hidden(ui):
    a = _annot_api(ui, "POST", "/annotations", {"project_id": ui.pid, "target": f"device:{K1}", "type": "note", "body": "Repère"})["annotation"]
    ui.page.evaluate(f"window.electraAnnot.open({{id: '{a['id']}'}})")
    ui.wait(1000)
    ui.page.select_option('#an-detail select[data-f="status"]', "resolved")
    ui.wait(300)
    assert _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]["status"] == "open"
    ui.page.click("#an-cancel")  # cancel: back to what is saved
    ui.wait(600)
    assert ui.page.input_value('#an-detail select[data-f="status"]') == "open" and not ui.page.is_visible("#an-savebar")
    # leaving with unsaved changes asks first (the fixture accepts: the changes are discarded)
    asked = []
    ui.page.on("dialog", lambda d: asked.append(d.type))
    ui.page.select_option('#an-detail select[data-f="status"]', "resolved")
    ui.page.click("#an-back")
    ui.wait(600)
    assert "confirm" in asked and not ui.page.is_visible("#an-savebar")
    assert _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]["status"] == "open"
    ui.page.evaluate(f"window.electraAnnot.open({{id: '{a['id']}'}})")
    ui.wait(1000)
    ui.page.select_option('#an-detail select[data-f="status"]', "resolved")
    ui.page.click("#an-save")
    ui.wait(800)
    assert _annot_api(ui, "GET", f"/annotations/{a['id']}")["annotation"]["status"] == "resolved"
    ui.page.evaluate("window.electraAnnot.close()")
    # show / hide mode: the eye of the title bar
    ui.page.evaluate("window.electraAnnot.refresh()")
    ui.wait(800)
    assert ui.page.query_selector("#canvas g.an-layer") is not None
    ui.page.click("#tbar-annot-eye")
    ui.wait(300)
    assert ui.page.query_selector("#canvas g.an-layer") is None
    assert ui.page.evaluate("document.body.classList.contains('an-off')")
    assert ui.page.evaluate("window.electraAnnot.visible()") is False
    ui.page.keyboard.press("Alt+Shift+A")
    ui.wait(300)
    assert ui.page.query_selector("#canvas g.an-layer") is not None and ui.page.evaluate("window.electraAnnot.visible()")


def test_annotations_panel_is_a_window_moved_by_its_header(ui):
    ui.page.evaluate("localStorage.removeItem('electra.annot.pop')")
    ui.page.evaluate("window.electraAnnot.open({})")
    ui.wait(600)
    before = ui.page.locator("#an-drawer").bounding_box()
    head = ui.page.locator("#an-drawer .an-head strong").bounding_box()
    ui.page.mouse.move(head["x"] + 40, head["y"] + 8)
    ui.page.mouse.down()
    ui.page.mouse.move(head["x"] - 260, head["y"] + 150, steps=6)
    ui.page.mouse.up()
    ui.wait(300)
    after = ui.page.locator("#an-drawer").bounding_box()
    assert after["x"] < before["x"] - 200 and after["y"] > before["y"] + 100
    # remembered: closed and opened again, it comes back where it was left
    ui.page.evaluate("window.electraAnnot.close(); window.electraAnnot.open({})")
    ui.wait(400)
    again = ui.page.locator("#an-drawer").bounding_box()
    assert abs(again["x"] - after["x"]) < 2 and abs(again["y"] - after["y"]) < 2
    # double-click on the header: back to its place under the title bar
    ui.page.dblclick("#an-drawer .an-head strong")
    ui.wait(300)
    home = ui.page.locator("#an-drawer").bounding_box()
    assert abs(home["x"] - before["x"]) < 2 and abs(home["y"] - before["y"]) < 2
    ui.page.evaluate("window.electraAnnot.close()")


def test_notifications_window_moves_stays_open_and_comes_back_home(ui):
    ui.page.evaluate("localStorage.removeItem('electra.notif.pop'); window.electraNotify('Contrôle terminé', 'warn')")
    ui.page.click("#tbar-notif")
    ui.wait(300)
    pop = "#titlebar .tbar-notif-pop"
    assert ui.page.is_visible(pop) and "Contrôle terminé" in ui.page.inner_text(pop)
    before = ui.page.locator(pop).bounding_box()
    head = ui.page.locator(f"{pop} .tbar-pop-head strong").bounding_box()
    ui.page.mouse.move(head["x"] + 20, head["y"] + 6)
    ui.page.mouse.down()
    ui.page.mouse.move(head["x"] - 300, head["y"] + 200, steps=6)
    ui.page.mouse.up()
    ui.wait(300)
    after = ui.page.locator(pop).bounding_box()
    assert after["x"] < before["x"] - 250 and after["y"] > before["y"] + 150
    ui.page.mouse.click(300, 700)  # working elsewhere: it stays open
    ui.wait(200)
    assert ui.page.is_visible(pop)
    ui.page.click(f'{pop} [data-act="close"]')
    assert not ui.page.is_visible(pop)
    ui.page.click("#tbar-notif")  # opened again where it was left
    ui.wait(300)
    again = ui.page.locator(pop).bounding_box()
    assert abs(again["x"] - after["x"]) < 2 and abs(again["y"] - after["y"]) < 2
    ui.page.dblclick(f"{pop} .tbar-pop-head strong")
    ui.wait(300)
    home = ui.page.locator(pop).bounding_box()
    assert abs(home["x"] - before["x"]) < 2 and abs(home["y"] - before["y"]) < 2
    ui.page.keyboard.press("Escape")


def test_admin_environment_user_project_and_audit(ui):
    ui.page.evaluate("localStorage.setItem('electra.identity', JSON.stringify({name: 'Thierry Olives', email: 't@etap.com'}))")
    ui.page.reload()
    ui.wait(2000)
    ui.page.evaluate("window.electraSetModule('admin', {noReturn: true})")
    ui.wait(600)
    assert ui.page.inner_text("#tbar-module-name") == "EtapX Admin"
    # a customer environment, created from its sheet
    ui.page.click('[data-sec="environments"]')
    ui.wait(300)
    ui.page.click("#ad-new")
    ui.page.fill('#ad-form input[name="code"]', "acme-fr")
    ui.page.fill('#ad-form input[name="name"]', "ACME France")
    ui.page.select_option('#ad-form select[name="standard"]', "iec_nfpa")
    ui.page.click("#ad-save")
    ui.wait(800)
    envs = _annot_api(ui, "GET", "/admin/environments")["environments"]
    assert [(e["code"], e["settings"]["standard"]) for e in envs] == [("ACME-FR", "iec_nfpa")]
    eid = envs[0]["id"]
    # changed fields wait for Save
    ui.page.select_option('#ad-form select[name="units"]', "imperial")
    ui.wait(200)
    assert ui.page.is_visible("#ad-savebar")
    assert _annot_api(ui, "GET", f"/admin/environments/{eid}")["environment"]["settings"]["units"] == "metric"
    ui.page.click("#ad-save")
    ui.wait(800)
    assert _annot_api(ui, "GET", f"/admin/environments/{eid}")["environment"]["settings"]["units"] == "imperial"
    # projects are no longer filed from EtapX Admin, but from their sheet in EtapX Manage
    assert not ui.page.query_selector("#ad-env-addproj") and not ui.page.query_selector('[data-sec="projects"]')
    ui.page.evaluate("window.electraSetModule('manage', {noReturn: true})")
    ui.wait(1200)
    ui.page.evaluate(f"electraManage.openSheet('{ui.pid}')")
    ui.wait(1500)
    ui.page.click('.mg-tab[data-tab="sheet"]')
    ui.wait(500)
    ui.page.select_option("#mg-f-env", eid)
    ui.page.click("#mg-form button[type=submit]")
    ui.wait(1200)
    assert "Environnement enregistré" in ui.page.inner_text("#mg-msg")
    assert next(p for p in _annot_api(ui, "GET", "/admin/projects")["projects"] if p["id"] == ui.pid)["env_code"] == "ACME-FR"
    ui.page.evaluate("window.electraSetModule('admin', {noReturn: true})")
    ui.wait(600)
    # a role of the organisation, created from the Engineer's rights
    ui.page.click('[data-sec="roles"]')
    ui.wait(500)
    ui.page.click("#ad-new")
    ui.page.fill('#ad-form input[name="role_id"]', "cableur")
    ui.page.fill('#ad-form input[name="role_name"]', "Câbleur")  # the Name, in the current language (fr)
    ui.page.select_option('#ad-form select[name="copy_of"]', "engineer")
    ui.page.select_option('#ad-form select[name="r_design"]', "read")
    ui.page.select_option('#ad-form select[name="r_trace"]', "none")  # "Aucun accès"
    ui.page.click("#ad-save")
    ui.wait(800)
    role = next(r for r in _annot_api(ui, "GET", "/admin/roles")["roles"] if r["id"] == "cableur")
    assert role["names"]["fr"] == "Câbleur" and not role["names"]["en"]  # the other languages are optional
    assert role["rights"]["design"] == "read" and role["rights"]["catalog"] == "write" and role["rights"]["trace"] == "none"
    assert ui.page.input_value('#ad-form input[name="role_id"]') == "cableur" and ui.page.get_attribute('#ad-form input[name="role_id"]', "readonly") is not None
    assert "Aucun accès" in ui.page.inner_text("#ad-body .ad-matrix")
    # the Name changes, the ID stays: memberships and the log are not touched
    ui.page.fill('#ad-form input[name="role_name"]', "Câbleur atelier")
    ui.page.click("#ad-save")
    ui.wait(800)
    role = next(r for r in _annot_api(ui, "GET", "/admin/roles")["roles"] if r["id"] == "cableur")
    assert role["names"]["fr"] == "Câbleur atelier" and role["version"] == 2
    assert "câbleur" in ui.page.inner_text("#ad-body .ad-matrix").lower()  # headers are upper-cased by the style
    # a user, administrator of the environment
    ui.page.click('[data-sec="users"]')
    ui.wait(400)
    ui.page.click("#ad-new")
    ui.page.fill('#ad-form input[name="email"]', "julie@acme.fr")
    ui.page.fill('#ad-form input[name="name"]', "Julie Dupont")
    ui.page.click("#ad-ms-add")
    ui.page.select_option('#ad-ms select[name="m_role"]', "admin")
    ui.page.click("#ad-save")
    ui.wait(800)
    users = _annot_api(ui, "GET", "/admin/users")["users"]
    assert [(u["email"], u["memberships"][0]["role"]) for u in users] == [("julie@acme.fr", "admin")]
    # the audit log: every change, by the identity of the title bar
    ui.page.click('[data-sec="audit"]')
    ui.wait(500)
    log = ui.page.inner_text("#ad-body")
    assert "Thierry Olives" in log and "ACME France" in log and "Julie Dupont" in log and "imperial" in log and "Câbleur" in log
    ui.page.evaluate("window.electraSetModule('design', {noReturn: true})")


def test_modules_as_a_list_or_tiles_from_the_launcher(ui):
    ui.page.evaluate("localStorage.removeItem('electra.modules.view')")
    ui.page.reload()
    ui.wait(1500)
    # the launcher button sits between the settings gear and the avatar
    order = ui.page.evaluate("[...document.querySelectorAll('.tbar-actions > .tbar-slot > button')].map((b) => b.id)")
    assert order.index("tbar-settings") < order.index("tbar-apps") < order.index("tbar-identity")
    ui.page.click("#tbar-apps")
    ui.wait(200)
    assert ui.page.is_visible(".tbar-mod-pop .tbar-mod-item") and not ui.page.query_selector(".tbar-mod-tile")
    ui.page.click('.tbar-mod-view[data-view="tiles"]')
    ui.wait(200)
    assert ui.page.is_visible('.tbar-mod-tile[data-module="catalog"]')
    assert ui.page.evaluate("localStorage.getItem('electra.modules.view')") == "tiles"
    ui.page.click('.tbar-mod-tile[data-module="catalog"]')
    ui.wait(800)
    assert ui.page.evaluate("document.body.dataset.module") == "catalog"
    # the product name opens the same choice, as tiles now; the settings menu offers it too
    ui.page.click("#tbar-module")
    ui.wait(200)
    assert ui.page.is_visible(".tbar-mod-tile")
    ui.page.keyboard.press("Escape")
    ui.page.click("#tbar-settings")
    ui.wait(200)
    assert ui.page.input_value("#pref-modules") == "tiles"
    ui.page.select_option("#pref-modules", "list")
    ui.page.keyboard.press("Escape")
    ui.page.click("#tbar-module")
    ui.wait(200)
    assert ui.page.is_visible(".tbar-mod-item") and not ui.page.query_selector(".tbar-mod-tile")
    ui.page.click('.tbar-mod-item[data-module="design"]')
    ui.wait(600)


def test_modules_palette_moves_and_comes_back_home(ui):
    ui.page.evaluate("localStorage.removeItem('electra.modules.pop')")
    ui.page.click("#tbar-apps")
    ui.wait(200)
    pop = ".tbar-mod-pop"
    before = ui.page.locator(pop).bounding_box()
    head = ui.page.locator(f"{pop} .tbar-pop-head strong").bounding_box()
    ui.page.mouse.move(head["x"] + 10, head["y"] + 6)
    ui.page.mouse.down()
    ui.page.mouse.move(head["x"] - 400, head["y"] + 150, steps=6)
    ui.page.mouse.up()
    ui.wait(200)
    after = ui.page.locator(pop).bounding_box()
    assert after["x"] < before["x"] - 350 and after["y"] > before["y"] + 100 and ui.page.is_visible(pop)
    # opened again (from the product name too): where it was left
    ui.page.keyboard.press("Escape")
    ui.page.click("#tbar-module")
    ui.wait(200)
    again = ui.page.locator(pop).bounding_box()
    assert abs(again["x"] - after["x"]) < 2 and abs(again["y"] - after["y"]) < 2
    # double-click on the header: back under its button
    ui.page.dblclick(f"{pop} .tbar-pop-head strong")
    ui.wait(200)
    home = ui.page.locator(pop).bounding_box()
    mod = ui.page.locator("#tbar-module").bounding_box()
    assert abs(home["x"] - mod["x"]) < 40 and home["y"] < 80
    ui.page.keyboard.press("Escape")


def test_copper_theme_and_admin_overview_to_do(ui):
    ui.page.click("#tbar-settings")
    ui.page.select_option("#pref-theme", "copper")
    ui.page.keyboard.press("Escape")
    assert ui.page.evaluate("document.documentElement.dataset.theme") == "copper"
    assert ui.page.evaluate("getComputedStyle(document.getElementById('titlebar')).backgroundColor") == "rgb(29, 34, 40)"
    ui.page.reload()  # saved for this browser
    ui.wait(1500)
    assert ui.page.evaluate("document.documentElement.dataset.theme") == "copper"
    # EtapX Admin: what needs doing comes first (an environment with a member and no administrator)
    env = _annot_api(ui, "POST", "/admin/environments", {"code": "THEME-T", "name": "Theme test"})["environment"]
    _annot_api(ui, "POST", "/admin/users", {"email": "solo@theme.test", "memberships": [{"env_id": env["id"], "role": "viewer"}]})
    ui.page.evaluate("window.electraSetModule('admin', {noReturn: true})")
    ui.wait(500)
    ui.page.evaluate("window.electraAdmin.setSection('overview')")
    ui.wait(700)
    assert "THEME-T" in ui.page.inner_text(".ad-todo-list")
    assert ui.page.query_selector(".ad-tiles") is None
    groups = ui.page.evaluate("[...document.querySelectorAll('#ad-sections .ad-group')].length")
    assert groups == 3
    ui.page.click(".ad-todo-list [data-todo]")
    ui.wait(600)
    assert ui.page.evaluate("window.electraAdmin.state().sheet") == "env"
    ui.page.evaluate("setPref('theme', 'light'); window.electraSetModule('design', {noReturn: true})")


def test_shared_components_are_loaded_and_give_modules_one_look(ui):
    # components.css is served and applies to the modules' own classes
    assert ui.page.evaluate("[...document.styleSheets].some((s) => (s.href || '').endsWith('/components.css'))")
    ui.page.evaluate("window.electraSetModule('trace', {noReturn: true})")
    ui.wait(800)
    h = ui.page.evaluate("getComputedStyle(document.getElementById('tc-check')).minHeight")
    assert h == "32px"
    stats = ui.page.evaluate("getComputedStyle(document.getElementById('tc-stats')).display")
    assert stats == "flex"  # one strip, not a grid of cards
    seg = ui.page.evaluate("getComputedStyle(document.querySelector('#trace-view .cat-tab.on')).backgroundColor")
    panel = ui.page.evaluate("getComputedStyle(document.querySelector('#trace-view .cat-main')).getPropertyValue('--panel').trim() || getComputedStyle(document.documentElement).getPropertyValue('--panel').trim()")
    assert seg != "rgb(37, 99, 235)"  # the active segment is raised, not filled with the accent
    ui.page.evaluate("window.electraSetModule('design', {noReturn: true})")


def test_project_picker_is_themed_filters_and_still_drives_the_module(ui):
    open_warehouse(ui)
    ui.wait(800)
    btn = "#warehouse-view .x-select"
    assert ui.page.is_visible(btn) and ui.page.get_attribute(btn, "aria-haspopup") == "listbox"
    ui.page.click(btn)
    ui.wait(200)
    assert ui.page.is_visible(".x-select-pop [role=listbox]")
    assert ui.page.query_selector(".x-select-pop .x-select-opt.on") is not None
    ui.page.keyboard.press("Escape")
    assert ui.page.query_selector(".x-select-pop") is None
    # a programmatic change of the native <select> repaints the button
    title = ui.page.evaluate("(() => { const s = document.getElementById('wh-project'); return s.options[s.selectedIndex].textContent; })()")
    name = title.replace("\u00a0", " ").strip().lstrip("└○▣ ").split(" — ")[0]
    assert name and name in ui.page.inner_text(btn)


def test_manufacturing_operations_in_catalog_and_per_environment(ui):
    """EtapX Catalog › Opérations: default operations by trade (read-only) and the organisation's own;
    EtapX Admin › Règles › Fabrication › Opérations: an environment takes, removes and adds its own."""
    open_catalog(ui)
    ui.page.click('.cat-tab[data-cat-tab="ops"]')
    ui.wait(800)
    assert ui.page.inner_text("#cat-title") == "Opérations de fabrication" and ui.page.inner_text("#cat-new") == "Nouvelle opération"
    side = ui.page.inner_text("#cat-categories")
    assert "Mécanique" in side and "Électrique" in side and "Assemblage" in side
    n0 = ui.page.locator("[data-op]").count()
    assert n0 >= 30 and ui.page.locator(".op-group").count() == 3
    # a default operation is read-only: no edit form, a copy can be made
    ui.page.click('[data-op="op.electrical.crimping"]')
    ui.wait(300)
    assert "Lecture seule" in ui.page.inner_text("#cat-detail") and not ui.page.locator("#op-edit").count()
    # the organisation's own: created, edited, filtered by trade
    ui.page.click("#cat-new")
    ui.page.fill("#op-n-name", "Retouches peinture")
    ui.page.select_option("#op-n-cat", "mechanical")
    ui.page.click("#fn-ok")
    ui.wait(800)
    assert ui.page.inner_text("#cat-detail h3") == "Retouches peinture" and "Organisation" in ui.page.inner_text("#cat-detail")
    ui.page.click("#op-edit summary")
    ui.page.fill("#op-e-name", "Retouches de peinture")
    ui.page.click("#op-e-save")
    ui.wait(600)
    assert ui.page.inner_text("#cat-detail h3") == "Retouches de peinture"
    assert ui.page.inner_text('.cat-tab[data-cat-tab="ops"] em') == str(n0 + 1)
    ops = _annot_api(ui, "GET", "/library/operations")["operations"]
    mine = next(o for o in ops if o["editable"])
    assert (mine["name"], mine["category"]) == ("Retouches de peinture", "mechanical")
    # an environment: the defaults until it chooses; remove one, add the organisation's, add its own
    env = _annot_api(ui, "POST", "/admin/environments", {"code": "ACME", "name": "ACME"})["environment"]
    ui.page.evaluate("window.electraSetModule('admin', {noReturn: true})")
    ui.wait(600)
    ui.page.evaluate("window.electraAdmin.setSection('rules_ops')")
    ui.wait(1000)
    assert "Fabrication" in ui.page.inner_text("#ad-title") and "par défaut" in ui.page.inner_text(".ad-ops-state")
    assert ui.page.locator(".ad-ops-list li[data-i]").count() == n0
    ui.page.locator('.ad-ops-col[data-cat="electrical"] [data-act="remove"]').first.click()
    ui.page.select_option('.ad-ops-col[data-cat="mechanical"] .ad-ops-add', mine["id"])
    ui.prompt_answer = "Photo de l'armoire"
    ui.page.click('.ad-ops-col[data-cat="assembly"] .ad-ops-own')
    ui.wait(300)
    assert ui.page.is_visible("#ad-rules-save")
    ui.page.click("#ad-rules-ok")
    ui.wait(800)
    items = _annot_api(ui, "GET", f"/admin/environments/{env['id']}")["environment"]["settings"]["operations"]["items"]
    assert len(items) == n0 + 1 and {"op": mine["id"]} in items
    assert any(i.get("name") == "Photo de l'armoire" and i["category"] == "assembly" for i in items)
    assert "op.electrical.wire_prep" not in [i.get("op") for i in items]
    eff = _annot_api(ui, "GET", f"/library/operations?env_id={env['id']}")
    assert eff["configured"] and [o["origin"] for o in eff["operations"]].count("environment") == 1


def test_status_of_a_location_is_changed_from_etapx_model(ui):
    """User 2026-11-13: change the status of a function / location (its lifecycle state) from EtapX Model."""
    open_warehouse(ui)
    ui.page.click('[data-wh-view="locs"]')
    ui.wait(800)
    card = '#wh-grid .cat-card[data-code="+CAB1"]'
    assert ui.page.inner_text(card + " .wh-lc").strip().startswith("Aucun statut")
    ui.page.click(card + " .wh-lc")  # no lifecycle on the locations: said, with the way to apply one
    ui.wait(400)
    assert "Aucun cycle de vie n’est affecté aux localisations" in ui.page.inner_text("body")
    ui.page.keyboard.press("Escape")
    ui.wait(300)
    ui.page.evaluate("""async () => {
      const post = (u, b) => fetch(u, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b)}).then(r => r.json());
      const lc = (await post("/lifecycles", {name: "Loc e2e", states: [
        {key: "draft", label: "Brouillon", category: "new", initial: true}, {key: "wip", label: "En cours", category: "in_progress"}],
        transitions: [{from: "draft", to: "wip", kind: "promote"}]})).lifecycle;
      await post("/lifecycles/assign", {object_type: "location", lifecycle_id: lc.id});
      await window.electraLifecycle.overview(true);
      document.dispatchEvent(new CustomEvent("electra:lifecycle", {detail: {ref: null}}));
    }""")
    ui.wait(1500)
    assert "Brouillon" in ui.page.inner_text(card + " .wh-lc")
    ui.page.click(card + " .wh-lc")
    ui.wait(600)
    ui.page.click(".lcx-menu .lcx-tr.promote")  # no comment required, no check: done at once, no dialog
    ui.wait(1500)
    assert not ui.page.is_visible(".lcx-form")
    assert "En cours" in ui.page.inner_text(card + " .wh-lc")
    ui.page.click(card)
    ui.wait(500)
    assert "En cours" in ui.page.inner_text("#wh-detail .wh-lc-facts")
    ui.page.evaluate("""fetch("/lifecycles/assign", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({object_type: "location", lifecycle_id: ""})})""")


def test_a_terminal_strip_selected_in_3d_brings_the_wires_of_all_its_terminals(ui):
    """User 2026-11-13: selecting a terminal strip (EtapX Model -> 3D), the wires leaving or arriving at ANY of its
    terminals are shown -- not only those of the first one."""
    from tests.test_warehouse import _glb_of

    glb = _glb_of([("+CAB", None, [("X1:1", None, []), ("X1:2", None, []), ("K1", None, []),
                                   ("FIL_1_+CAB-X1:1_vers_+CAB-K1:2", None, []), ("FIL_2_+CAB-K1:3_vers_+CAB-X1:2", None, [])])])
    req = urllib.request.Request(f"{ui.base}/insight/models?project_id={ui.pid}", data=glb, method="POST",
                                 headers={"Content-Type": "model/gltf-binary", "X-File-Name": "strip_wires.glb"})
    with urllib.request.urlopen(req) as r:
        model = json.loads(r.read())["model"]
    with urllib.request.urlopen(f"{ui.base}/insight/models/{model['id']}") as r:
        nodes = {n["name"]: n["index"] for n in json.loads(r.read())["model"]["summary"]["nodes"]}
    t1, t2 = nodes["X1:1"], nodes["X1:2"]
    ui.page.evaluate(f"window.electraInsight.show('{model['id']}', {t1}, [{t1}, {t2}])")
    ui.page.evaluate("window.electraSetModule('insight')")
    ui.wait(2500)
    # shown as a pick in the list of 3DInsight: its row highlighted and visible, the object ringed (user 2026-11-14)
    assert ui.page.is_visible(f'.in-tree .in-node.on[data-node="{t1}"]')
    assert ui.page.evaluate("window.electraInsight.state().selected") == t1
    wires = ui.page.eval_on_selector_all("#in-sel .in-conn", "els => els.map(e => e.textContent.trim())")
    assert sorted(wires) == ["FIL_1_+CAB-X1:1_vers_+CAB-K1:2", "FIL_2_+CAB-K1:3_vers_+CAB-X1:2"], wires
    # one terminal alone: its own wire only
    ui.page.evaluate(f"window.electraInsight.show('{model['id']}', {t2}, null)")
    ui.page.evaluate("window.electraSetModule('warehouse')")
    ui.page.evaluate("window.electraSetModule('insight')")
    ui.wait(2000)
    wires = ui.page.eval_on_selector_all("#in-sel .in-conn", "els => els.map(e => e.textContent.trim())")
    assert wires == ["FIL_2_+CAB-K1:3_vers_+CAB-X1:2"], wires


def test_tree_analysis_can_be_run_again(ui):
    _upload_glb(ui, ui.pid)
    open_warehouse(ui)
    ui.page.reload()
    ui.wait(2500)
    ui.page.click('[data-wh-view="tree"]')
    ui.wait(2000)
    # the analysis made slow, its progress said by the server: the progress bar shows it (user 2026-11-14)
    held = []  # the analysis request held until the bar has been seen
    ui.page.route("**/members/progress", lambda route: route.fulfill(status=200, content_type="application/json",
                  body=json.dumps({"ok": True, "progress": {"percent": 47, "step": "objects", "running": True}})))
    ui.page.route("**/members?refresh=1", lambda route: held.append(route))
    try:
        ui.page.click("#wh-rerun")
        ui.wait(1200)
        assert held and ui.page.is_visible("#wh-tree-body .wh-rerun-bar")
        txt = ui.page.inner_text("#wh-tree-body .wh-rerun-bar")
        assert "Analyse en cours" in txt and "Objets électriques" in txt and "%" not in txt  # in progress, no percentage
        assert ui.page.is_visible("#wh-tree-body .wh-rerun-bar .wh-spinner")
        held[0].continue_()
        ui.wait(2500)
        assert not ui.page.query_selector("#wh-tree-body .wh-rerun-bar")  # done: the bar is gone
        assert ui.page.is_visible("#wh-rerun") and not ui.page.is_disabled("#wh-rerun")
    finally:
        ui.page.unroute("**/members/progress")
        ui.page.unroute("**/members?refresh=1")


def test_tree_merges_the_objects_carrying_the_same_tag(ui):
    """User report 2026-11-16: two pieces of the connector "ARMC-10" make ONE tile, both shown together in 3D."""
    mk = lambda i: {"name": f"+ARMC-10__{i}", "label": "ARMC-10", "index": i, "kind": "connector", "domain": "electric", "model_id": "m",
                    "project_id": ui.pid, "function": "", "description": "CONNECTEUR CAN"}
    body = json.dumps({"ok": True, "truncated": False, "members": {"plant": {}, "none": [], "location": {"+CAB1": [mk(7), mk(8)]}}})
    ui.page.route("**/warehouse/projects/*/members", lambda route: route.fulfill(status=200, content_type="application/json", body=body))
    try:
        open_warehouse(ui)
        ui.page.evaluate("localStorage.setItem('electra.wh.treeMode', 'loc')")
        ui.page.reload()
        ui.wait(2500)
        ui.page.click('[data-wh-view="tree"]')
        ui.wait(1500)
        tiles = ui.page.query_selector_all('#wh-tree-body .fl-grp[data-group="connector"] .fl-obj')
        assert len(tiles) == 1 and tiles[0].get_attribute("data-obj-group") == "7,8" and "· 2" in tiles[0].inner_text()
        assert "CONNECTEUR CAN" in tiles[0].inner_text()  # the Description of its rule (2026-11-16)
        other = ui.page.query_selector_all('#wh-tree-body .fl-grp[data-group="connector"] .fl-obj-desc')
        assert other[0].inner_text() == "CONNECTEUR CAN"
    finally:
        ui.page.unroute("**/warehouse/projects/*/members")
        ui.page.evaluate("localStorage.removeItem('electra.wh.treeMode')")


def test_tree_nests_included_locations_and_mounted_objects(ui):
    """User request 2026-11-16: by location, +CAB1 is shown inside the location it is included in; a device mounted
    on a rail is shown inside the rail's tile."""
    mk = lambda name, kind, **k: {"name": name, "label": name, "index": k.pop("index"), "kind": kind, "domain": "electric", "model_id": "m",
                                  "project_id": ui.pid, "function": "", **k}
    body = json.dumps({"ok": True, "truncated": False, "parents": {"+CAB1": "+BAT"}, "kinds": {},
                       "members": {"plant": {}, "none": [], "location": {"+CAB1": [mk("RAIL_1", "rail", index=3, code="RAIL_1"),
                                                                                  mk("K9", "equipment", index=4, mounted_on="RAIL_1", mounted_kind="object"),
                                                                                  mk("U104", "equipment", index=6, mounted_on="Gc01.v__23", mounted_kind=""),
                                                                                  mk("U105", "equipment", index=7, mounted_on="Gc01.v__23", mounted_kind="")],
                                                                        "+BAT": [mk("PORTE", "equipment", index=5)]}}})
    ui.page.route("**/warehouse/projects/*/members", lambda route: route.fulfill(status=200, content_type="application/json", body=body))
    try:
        open_warehouse(ui)
        ui.page.click('[data-wh-view="locs"]')
        ui.page.click("#wh-new")
        ui.page.fill("#fn-code", "+BAT")
        ui.page.click("#fn-ok")
        ui.wait(800)
        ui.page.evaluate("localStorage.setItem('electra.wh.treeMode', 'loc')")
        ui.page.reload()
        ui.wait(2500)
        ui.page.click('[data-wh-view="tree"]')
        ui.wait(1500)
        bat = '#wh-tree-body > details.fl-big:has(> summary .fl-code:text-is("+BAT"))'
        assert ui.page.is_visible(bat + ' details.fl-inloc > summary .fl-code:text-is("+CAB1")')  # inside +BAT
        assert not ui.page.query_selector('#wh-tree-body > details.fl-big:has(> summary .fl-code:text-is("+CAB1"))')
        # the device folded inside its rail; unfolded, UNDER it, indented, same size (user request 2026-11-16)
        rail = ui.page.locator('#wh-tree-body li.fl-sup:has(> .fl-sup-head > .fl-obj[data-obj-index="3"])')
        on = rail.locator("> .fl-sub > .fl-subgrp li.fl-on")  # by category (user request 2026-11-16)
        assert not on.first.is_visible()
        rail.locator("> .fl-sup-head > .fl-sup-tg").click()
        assert on.first.is_visible() and "K9" in on.first.inner_text()
        assert rail.locator("> .fl-sub > .fl-subgrp").first.get_attribute("data-group") == "equipment"
        assert "Équipements" in rail.locator("> .fl-sub .fl-subgrp-lbl").first.inner_text()
        rb, ob = rail.locator("> .fl-sup-head > .fl-obj").bounding_box(), on.first.locator("> .fl-obj").bounding_box()
        assert ob["y"] > rb["y"] + rb["height"] - 1 and ob["x"] > rb["x"] + 10, (rb, ob)  # below, to the right
        assert abs(rb["width"] - ob["width"]) < 40 and abs(rb["height"] - ob["height"]) < 2, (rb, ob)
        assert ui.page.locator('#wh-tree-body .fl-grp[data-group="equipment"] > ul > li > .fl-obj[data-obj-index="4"]').count() == 0
        # a support no rule recognises (read by EtapX 3DInsight): its own tile, with what is mounted on it
        grp = '#wh-tree-body .fl-grp[data-group="support"]'
        sup = ui.page.locator(grp + ' li.fl-sup').first
        assert "Gc01.v__23" in sup.locator("> .fl-sup-head").inner_text()
        sup.locator("> .fl-sup-head > .fl-sup-tg").click()
        held = ui.page.locator(grp + ' li.fl-on').all_inner_texts()
        assert ui.page.locator(grp + ' li.fl-on:visible').count() == 2
        sup.locator("> .fl-sup-head > .fl-sup-tg").click()  # folded again
        assert ui.page.locator(grp + ' li.fl-on:visible').count() == 0
        assert any("U104" in t for t in held) and any("U105" in t for t in held)
        assert sup.locator("> .fl-sup-head > .fl-obj").get_attribute("data-obj-group") == "6,7"
    finally:
        ui.page.unroute("**/warehouse/projects/*/members")
        ui.page.evaluate("localStorage.removeItem('electra.wh.treeMode')")


def test_3dinsight_a_door_holds_only_what_touches_it_or_goes_through_it(ui):
    """User reports 2026-11-16: "R04 ne peut pas être mounted on MC-P2" (a bracket facing the door a few centimetres
    behind it), then "U103, U105, PL03 ont perdu Mounted on" (devices in the door, going through it)."""
    import sys
    sys.path.insert(0, os.path.join(HERE, ".."))
    from glb_sample import build_boxes_glb
    door = ("MC-P2__2", None, (0, 0, 0), {"semantique": {"libelle": "Porte droite"}}, [
        (None, (0.6, 0.8, 0.003), (0, 0, 0.30), None, []),        # the leaf
        (None, (0.6, 0.02, 0.04), (0, -0.10, 0.278), None, []),   # a return behind it
    ])
    glb = build_boxes_glb([("Armoire", None, (0, 0, 0), None, [
        door,
        ("R04-D__18", (0.05, 0.05, 0.22), (0.2, 0.2, 0.16), None, []),  # facing the leaf, 28 mm behind
        ("U105", None, (0, 0, 0), None, [                                # a named group of unnamed meshes (CAD export)
            (None, (0.2, 0.15, 0.06), (0, 0, 0.28), None, []),           # through the leaf, beside the return
        ]),
        ("PL03", (0.03, 0.03, 0.05), (-0.2, 0.25, 0.2735), None, []),   # against the leaf
    ])])
    req = urllib.request.Request(f"{ui.base}/insight/models?project_id={ui.pid}", data=glb, method="POST",
                                 headers={"Content-Type": "model/gltf-binary", "X-File-Name": "porte.glb"})
    with urllib.request.urlopen(req) as r:
        model = json.loads(r.read())["model"]
    with ui.page.expect_request(lambda r: "/mounted3d" in r.url and r.method == "POST", timeout=20000) as rq:
        ui.page.evaluate(f"window.electraInsight.show('{model['id']}', null, null)")
        ui.page.evaluate("window.electraSetModule('insight')")
    m = {str(k): v for k, v in rq.value.post_data_json["mounted"].items()}
    # nodes: 0 Armoire, 1 door, 2 leaf, 3 return, 4 R04, 5 U105 (group), 6 its mesh, 7 PL03
    assert m.get("4") != "MC-P2__2", m
    assert m.get("5") == "MC-P2__2" and m.get("7") == "MC-P2__2", m  # the group itself: what EtapX Model reads
    ui.page.evaluate("window.electraSetModule('warehouse')")


def test_3dinsight_stores_mounted_on_when_the_model_is_loaded(ui):
    """User decision 2026-11-16: no button -- when the model is loaded in EtapX 3DInsight, the "Mounted on" of its objects
    is computed (as the panel shows it) and stored with its project, once per model."""
    model = _upload_glb(ui, ui.pid)
    with ui.page.expect_request(lambda r: "/mounted3d" in r.url and r.method == "POST", timeout=20000):
        ui.page.evaluate(f"window.electraInsight.show('{model['id']}', null, null)")
        ui.page.evaluate("window.electraSetModule('insight')")
    ui.wait(800)
    with urllib.request.urlopen(f"{ui.base}/warehouse/projects/{ui.pid}/mounted3d") as r:
        got = json.loads(r.read())
    assert got["ok"] and got["model_id"] == model["id"] and got["version"] == 5
    ui.page.evaluate("window.electraSetModule('warehouse')")


def test_admin_mounting_rules_by_type(ui):
    """User rule 2026-11-16: "Mounted on" by type (equipment on rails, rails on mounting plates, cable channels and
    mounting plates on enclosures) by default; a rule of the environment wins for the types it names."""
    env = _annot_api(ui, "POST", "/admin/environments", {"code": "MOUNT", "name": "MOUNT"})["environment"]
    ui.page.evaluate("window.electraSetModule('admin', {noReturn: true})")
    ui.wait(600)
    ui.page.evaluate("window.electraAdmin.setSection('rules_twin')")
    ui.wait(1000)
    sel = ui.page.query_selector("#ad-rules-env, select[name='env']")
    if sel:
        ui.page.select_option("#ad-rules-env, select[name='env']", env["id"])
        ui.wait(600)
    assert "rail → mounting_plate, enclosure" in ui.page.inner_text(".ad-hk-def")
    assert ui.page.locator(".ad-hk-row").count() == 0
    ui.page.click(".ad-hk-add")
    ui.page.fill('.ad-hk-row [data-k="kinds"]', "rail")
    ui.page.fill('.ad-hk-row [data-k="on"]', "enclosure")
    ui.wait(300)
    ui.page.click("#ad-rules-ok")
    ui.wait(800)
    h = _annot_api(ui, "GET", f"/admin/environments/{env['id']}")["environment"]["settings"]["tag_rules"]["hierarchy"]
    assert h["mounted"]["kinds"] == [{"kinds": ["rail"], "on": ["enclosure"]}], h


def test_3dinsight_mounted_on_typed_by_hand(ui):
    """User request 2026-11-16: when "Mounted on" cannot be computed, the property is there all the same and a value
    can be typed by hand -- kept with the project, it wins over the calculation."""
    import sys
    sys.path.insert(0, os.path.join(HERE, ".."))
    from glb_sample import build_boxes_glb
    glb = build_boxes_glb([("Armoire", None, (0, 0, 0), None, [
        ("ARMOIRE_FOND", (0.8, 1.2, 0.004), (0, 0, 0), None, []),
        ("U103", (0.09, 0.04, 0.22), (2.0, 2.0, 2.0), None, []),  # far from everything: nothing computed
    ])])
    req = urllib.request.Request(f"{ui.base}/insight/models?project_id={ui.pid}", data=glb, method="POST",
                                 headers={"Content-Type": "model/gltf-binary", "X-File-Name": "hand.glb"})
    with urllib.request.urlopen(req) as r:
        model = json.loads(r.read())["model"]
    with ui.page.expect_request(lambda r: "/mounted3d" in r.url and r.method == "POST", timeout=20000):
        ui.page.evaluate(f"window.electraInsight.show('{model['id']}', 2, null)")
        ui.page.evaluate("window.electraSetModule('insight')")
    ui.wait(600)
    ui.page.evaluate("window.electraInsight.select(2)")
    ui.wait(300)
    assert "non calculé" in ui.page.evaluate("document.getElementById('in-mo-cell').textContent")
    type_in = """(v) => { document.querySelector('#in-mo-cell [data-mo-edit]').click(); const i = document.getElementById('in-mo-input');
        i.value = v; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); }"""  # the panel: in the inspector
    ui.page.evaluate(type_in, "ARMOIRE_FOND")
    ui.wait(600)
    with urllib.request.urlopen(f"{ui.base}/warehouse/projects/{ui.pid}/mounted3d") as r:
        got = json.loads(r.read())
    assert got["manual"].get("object:2") == "ARMOIRE_FOND", got
    txt = ui.page.evaluate("document.getElementById('in-mo-cell').textContent")
    assert "ARMOIRE_FOND" in txt and "saisi à la main" in txt, txt
    # empty: back to the calculation
    ui.page.evaluate(type_in, "")
    ui.wait(600)
    with urllib.request.urlopen(f"{ui.base}/warehouse/projects/{ui.pid}/mounted3d") as r:
        assert "object:2" not in json.loads(r.read())["manual"]
    ui.page.evaluate("window.electraSetModule('warehouse')")
