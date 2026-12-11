"""EtapX Catalog equipment catalog (equipment.py + /parts API): classes, CRUD, search, imports
(CSV / XLSX / BMEcat / ETIM xChange JSON), labels, and the link with a schematic element.
The sample files are built in parts_samples.py (ETIM codes there are fictitious: EC999..., EF999...)."""

import json
import os
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.equipment import CLASSES, guess_class, part_fields, read_file
from electra_backend.importer import import_qet_file
from electra_backend.store import Store

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts_samples import BMECAT, CSV_FR, ETIM_JSON, XLSX_ROWS, qet_collection, xlsx  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture
def server():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    pid = import_qet_file(store, os.path.join(HERE, "fixtures", "qet_features.qet"))
    httpd = serve(store, port=0)
    yield f"http://127.0.0.1:{httpd.server_address[1]}", pid, store
    httpd.shutdown()
    store.close()


def _req(url, data=None, method=None, headers=None, raw=False):
    body = data if raw or data is None else json.dumps(data).encode()
    h = dict(headers or {})
    if body is not None and not raw:
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=body, method=method or ("POST" if body is not None else "GET"), headers=h)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _import(base, name, data, dry=True, fmt="auto", mapping=None):
    h = {"X-File-Name": urllib.parse.quote(name)}
    if mapping is not None:
        h["X-Mapping"] = urllib.parse.quote(json.dumps(mapping))
    return _req(f"{base}/parts/import?format={fmt}&dry_run={'1' if dry else '0'}", data, "POST", h, raw=True)


def test_classes_have_characteristics_and_iec_letters():
    ids = [c["id"] for c in CLASSES]
    assert len(ids) == len(set(ids)) >= 20 and ids[-1] == "other"
    for c in CLASSES[:-1]:
        assert c["iec"] and c["fr"] and c["en"] and c["chars"]
        assert all({"key", "fr", "en", "type"} <= set(ch) for ch in c["chars"])
    assert guess_class("Disjoncteur 1P+N 16A courbe C") == "breaker"
    assert guess_class("Motorschutzschalter 6-10 A") == "motor_breaker"
    assert guess_class("Leistungsschütz 3-polig") == "contactor"
    assert guess_class("Inductive proximity sensor") == "sensor"
    assert guess_class("Widget") == "other"


def test_crud_search_facets(server):
    base, _, _ = server
    st, r = _req(f"{base}/parts", {"manufacturer": "Exemple Elec", "reference": "DJ-C16-1N", "designation": "Disjoncteur 16 A",
                                   "class_id": "breaker", "chars": {"in": {"value": "16", "unit": "A"}, "curve": "C", "poles": "1P+N"}})
    assert st == 200 and r["part"]["iec_class"] == "Q" and r["part"]["chars"]["curve"] == {"value": "C", "unit": ""}
    pid = r["part"]["id"]
    assert _req(f"{base}/parts", {"manufacturer": "exemple elec ", "reference": "dj-c16-1n"})[0] == 400  # same reference
    for bad in ({"manufacturer": "X"}, {"manufacturer": "X", "reference": "Y", "class_id": "spaceship"},
                {"manufacturer": "X", "reference": "Y", "colour": "red"}, {"manufacturer": "X", "reference": "Y", "datasheet_url": "javascript:alert(1)"}):
        assert _req(f"{base}/parts", bad)[0] == 400
    _req(f"{base}/parts", {"manufacturer": "Autre", "reference": "CT-9", "designation": "Contacteur 9 A", "class_id": "contactor"})
    s = _req(f"{base}/parts?q=16%20disjoncteur")[1]
    assert [p["reference"] for p in s["parts"]] == ["DJ-C16-1N"] and s["all"] == 2
    s = _req(f"{base}/parts?class=contactor")[1]
    assert s["total"] == 1 and s["classes"] == {"breaker": 1, "contactor": 1}
    assert {m["name"] for m in _req(f"{base}/parts")[1]["manufacturers"]} == {"Exemple Elec", "Autre"}
    st, r = _req(f"{base}/parts/{pid}", {"designation": "Disjoncteur 1P+N 16 A C", "chars": {"in": {"value": "16", "unit": "A"}, "icu": {"value": "6", "unit": "kA"}}})
    assert st == 200 and r["part"]["designation"].endswith("C") and set(r["part"]["chars"]) == {"in", "icu"}
    g = _req(f"{base}/parts/{pid}")[1]
    assert g["fields"]["manufacturer_reference"] == "DJ-C16-1N" and g["fields"]["current_rating"] == "16 A" and g["fields"]["category"] == "Disjoncteur"
    assert _req(f"{base}/parts/{pid}", method="DELETE")[0] == 200 and _req(f"{base}/parts/{pid}")[0] == 404


def test_import_csv_preview_then_upsert(server):
    base, _, _ = server
    st, r = _import(base, "tarif.csv", CSV_FR)
    assert st == 200 and r["dry_run"] and r["format"] == "csv" and r["created"] == 3 and r["updated"] == 0
    assert r["mapping"]["0"] == "manufacturer" and r["mapping"]["1"] == "reference" and r["mapping"]["5"] == "char:Courant assigné (A)"
    assert r["sample"][0]["chars"]["Courant assigné"] == {"value": "16", "unit": "A"} and r["sample"][0]["class_id"] == "breaker"
    # no category in the file: the class is proposed from the designation
    assert r["sample"][2]["class_id"] == "contactor" and r["sample"][2]["_class_guessed"] and r["sample"][2]["reference"] == "CT-9A-24V"
    assert _req(f"{base}/parts")[1]["all"] == 0  # dry run: nothing stored
    st, r = _import(base, "tarif.csv", CSV_FR, dry=False)
    assert r["created"] == 3 and len(r["errors"]) == 0
    s = _req(f"{base}/parts?q=CT-9A")[1]["parts"][0]
    assert s["class_id"] == "contactor" and s["source"] == "import:tarif.csv"
    # a class chosen by hand is kept by a re-import (a guessed class never replaces it); characteristics are merged
    _req(f"{base}/parts/{s['id']}", {"class_id": "relay", "chars": {"coil_voltage": "24 V DC"}})
    st, r = _import(base, "tarif.csv", CSV_FR, dry=False)
    assert r["created"] == 0 and r["updated"] == 3
    s = _req(f"{base}/parts/{s['id']}")[1]["part"]
    assert s["class_id"] == "relay" and s["chars"]["coil_voltage"]["value"] == "24 V DC"
    # explicit mapping: ignore a column
    st, r = _import(base, "tarif.csv", CSV_FR, mapping={"0": "manufacturer", "1": "reference", "2": "designation"})
    assert r["updated"] == 3 and r["sample"][0]["chars"] == {}


def test_import_xlsx_bmecat_etim_and_labels(server):
    base, _, _ = server
    st, r = _import(base, "produits.xlsx", xlsx(XLSX_ROWS), dry=False)
    # without a sheet name: the sheet with the data ("Notes" comes first in the workbook)
    assert st == 200 and r["format"] == "xlsx" and r["created"] == 2 and r["sheets"] == ["Notes", "Produits"] and r["sheet"] == "Produits"
    st, r = _req(f"{base}/parts/import?format=xlsx&dry_run=0&sheet=Produits", xlsx(XLSX_ROWS), "POST", {"X-File-Name": "produits.xlsx"}, raw=True)
    assert r["updated"] == 2 and r["sample"][1]["chars"]["Rated current"] == {"value": "5", "unit": "A"}
    assert _req(f"{base}/parts/import?format=xlsx&sheet=Nope", xlsx(XLSX_ROWS), "POST", {"X-File-Name": "p.xlsx"}, raw=True)[0] == 400
    relay = _req(f"{base}/parts?q=RL-2CO-24")[1]["parts"][0]
    assert relay["class_id"] == "relay" and relay["chars"]["Coil voltage"]["value"] == "24 V DC"
    st, r = _import(base, "catalogue.xml", BMECAT, dry=False)
    assert st == 200 and r["format"] == "bmecat" and r["created"] == 2
    k3 = _req(f"{base}/parts?q=K3-18-230")[1]["parts"][0]
    assert k3["manufacturer"] == "Demo Switchgear" and k3["etim_class"] == "EC999001" and k3["ean"] == "4000000000017"
    assert k3["chars"]["EF999001"] == {"value": "18", "unit": "EU570448"} and k3["class_id"] == "contactor"
    assert k3["datasheet_url"] == "https://example.com/k3-18.pdf" and k3["supplier_reference"] == "DD-1001"
    st, r = _import(base, "etim.json", ETIM_JSON, dry=False)
    assert st == 200 and r["format"] == "etim-json" and r["created"] == 1
    ind = _req(f"{base}/parts?q=IND-M18")[1]["parts"][0]
    assert ind["designation"] == "Détecteur inductif M18 PNP" and ind["class_id"] == "sensor" and ind["chars"]["EF999011"]["value"] == "oui"
    # labels for the codes
    st, r = _req(f"{base}/parts/labels", "code;label\nEF999001;Courant assigné AC-3\nEC999001;Contacteur (code fictif)\n".encode(), "POST",
                 {"X-File-Name": "labels.csv"}, raw=True)
    assert st == 200 and r["count"] == 2
    lab = _req(f"{base}/parts/{k3['id']}")[1]["labels"]
    assert lab == {"EF999001": "Courant assigné AC-3", "EC999001": "Contacteur (code fictif)"}
    # refused files
    assert _import(base, "x.xml", b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY a 'b'>]><BMECAT/>")[0] == 400
    assert _import(base, "x.xml", b"<root/>")[0] == 400
    assert _import(base, "x.xlsx", b"PK\x03\x04garbage")[0] == 400
    assert _import(base, "x.json", b"{not json")[0] == 400
    assert _req(f"{base}/parts/import", b"a;b", "POST", {}, raw=True)[0] == 403


def test_assign_a_catalog_part_to_an_element(server):
    base, pid, store = server
    part = _req(f"{base}/parts", {"manufacturer": "Demo Switchgear", "reference": "K3-9-24DC", "designation": "Contacteur 9 A",
                                  "class_id": "contactor", "chars": {"ie_ac3": {"value": "9", "unit": "A"}}})[1]["part"]
    g = _req(f"{base}/parts/{part['id']}")[1]
    k1 = _req(f"{base}/projects/{pid}/tools/find_device", {"params": {"reference_pattern": "K1"}})[1]["data"][0]["id"]
    st, r = _req(f"{base}/projects/{pid}/tools/select_component", {"params": {"device_id": k1, "part": g["fields"], "part_id": part["id"]}})
    assert r.get("ok"), r
    dev = _req(f"{base}/projects/{pid}/tools/get_device", {"params": {"device_id": k1}})[1]["data"]
    info = dev.get("informations") or {}
    assert info.get("manufacturer") == "Demo Switchgear" and info.get("manufacturer_reference") == "K3-9-24DC"
    assert dev.get("part_id") == part["id"]
    assert part_fields(part)["current_rating"] == "9 A"


def test_read_file_detects_formats():
    assert read_file("a.csv", CSV_FR)["format"] == "csv"
    assert read_file("a.bin", BMECAT)["format"] == "bmecat"
    assert read_file("a.bin", ETIM_JSON)["format"] == "etim-json"
    assert read_file("a.bin", xlsx(XLSX_ROWS))["format"] == "xlsx"


def test_harvest_references_used_in_projects_and_examples(server):
    base, pid, store = server
    st, r = _req(f"{base}/parts/harvest", {}, "POST")
    assert st == 200 and r["dry_run"] and r["created"] == r["rows"] >= 19 and _req(f"{base}/parts")[1]["all"] == 0
    by = {(x["manufacturer"], x["reference"]): x for x in r["sample"]}
    assert by[("Schneider", "LC1D09")]["class_id"] == "contactor" and "projet qet_features" in by[("Schneider", "LC1D09")]["_origins"]
    assert by[("Schneider", "XB4BA31")]["designation"] == "Bouton poussoir vert" and by[("Schneider", "XB4BA31")]["class_id"] == "control_unit"
    assert by[("Schneider Electric", "GV2-ME22")]["class_id"] == "motor_breaker"  # from the element's comment
    assert by[("Schneider Electric", "C60ND1A")]["class_id"] == "breaker"         # from the symbol
    assert by[("Shelly Europe Ltd.", "Shelly Pro 3EM 120A")]["class_id"] == "meter"
    st, r = _req(f"{base}/parts/harvest?dry_run=0", {}, "POST")
    assert r["created"] >= 19
    p = _req(f"{base}/parts?q=LC1D09")[1]["parts"][0]
    assert p["source"] == "projets"
    # twice: nothing new
    assert _req(f"{base}/parts/harvest?dry_run=0", {}, "POST")[1]["created"] == 0


def test_qet_collection_manufacturer_articles(server):
    base, _, _ = server
    root = qet_collection(os.path.join(tempfile.mkdtemp(), "elements"))
    old = os.environ.get("ELECTRA_QET_ELEMENTS")
    os.environ["ELECTRA_QET_ELEMENTS"] = root
    try:
        assert _req(f"{base}/parts/qet-collection")[1] == {"ok": True, "path": root, "exists": True}
        st, r = _req(f"{base}/parts/qet-collection", {}, "POST")
        assert st == 200 and r["dry_run"] and r["scanned"] == 7 and r["articles"] == 6 and r["rows"] == 5 and r["created"] == 5
        by = {(x["manufacturer"], x["reference"]): x for x in r["sample"]}
        gv = by[("Schneider Electric", "GV2ME08")]  # "SCHNEIDER" and "Schneider Electric": one manufacturer
        assert gv["class_id"] == "motor_breaker" and gv["designation"] == "Magneto-thermal circuit breaker GV"
        assert gv["chars"]["Remarque"]["value"] == "2.5-4A" and len(gv["_symbols"]) == 2
        assert gv["symbol"] == "10_electric/20_manufacturers_articles/schneider_electric/gv2/gv2me08.elmt"
        assert by[("Hager", "ADC840F")]["class_id"] == "rcd"
        assert by[("WAGO", "750-553")]["class_id"] == "plc"
        assert by[("Johnson Controls", "PS-9101")]["class_id"] == "sensor"
        assert by[("WEG", "PSS24 W - 3,0")]["class_id"] == "power_supply"
        st, r = _req(f"{base}/parts/qet-collection?dry_run=0", {}, "POST")
        assert r["created"] == 5
        p = _req(f"{base}/parts?q=GV2ME08")[1]["parts"][0]
        assert p["source"] == "collection" and p["symbol"].endswith("gv2me08.elmt")
        assert p["attribution"] == "Collection QElectroTech — © The QElectroTech team — licence CC-BY 3.0"
        os.environ["ELECTRA_QET_ELEMENTS"] = os.path.join(root, "missing")
        assert _req(f"{base}/parts/qet-collection", {}, "POST")[0] == 404
    finally:
        if old is None:
            os.environ.pop("ELECTRA_QET_ELEMENTS", None)
        else:
            os.environ["ELECTRA_QET_ELEMENTS"] = old
