"""Sample manufacturer product-data files for the equipment catalog tests (built here, not real
manufacturer data): CSV with French headers, a minimal .xlsx, BMEcat 2005 with ETIM features,
ETIM xChange-like JSON."""

import io
import json
import zipfile

CSV_FR = (
    "Fabricant;Référence;Désignation;Catégorie;EAN;Courant assigné (A);Pôles;Courbe\n"
    "Exemple Elec;DJ-C16-1N;Disjoncteur 1P+N 16 A courbe C;Disjoncteur;3700000000016;16;1P+N;C\n"
    "Exemple Elec;DJ-C20-1N;Disjoncteur 1P+N 20 A courbe C;Disjoncteur;3700000000023;20;1P+N;C\n"
    "Exemple Elec;CT-9A-24V;Contacteur 9 A bobine 24 V DC;;3700000000030;;;\n"
    ";;ligne sans référence;;;;;\n"
).encode("utf-8")


def xlsx(rows, sheet="Produits"):
    """A minimal .xlsx (shared strings for text, numbers inline)."""
    strings = []

    def sidx(v):
        if v not in strings:
            strings.append(v)
        return strings.index(v)

    def col(i):
        s = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s = chr(65 + r) + s
        return s

    sheet_rows = []
    for ri, row in enumerate(rows, 1):
        cells = []
        for ci, v in enumerate(row):
            ref = f"{col(ci)}{ri}"
            if isinstance(v, (int, float)):
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            elif v != "":
                cells.append(f'<c r="{ref}" t="s"><v>{sidx(v)}</v></c>')
        sheet_rows.append(f'<row r="{ri}">{"".join(cells)}</row>')
    m = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
    files = {
        "[Content_Types].xml": '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        "xl/workbook.xml": f'<?xml version="1.0"?><workbook xmlns="{m}" xmlns:r="{r}"><sheets><sheet name="Notes" sheetId="1" r:id="rId1"/>'
                           f'<sheet name="{sheet}" sheetId="2" r:id="rId2"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                      '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0"?><worksheet xmlns="{m}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>notes</t></is></c></row></sheetData></worksheet>',
        "xl/worksheets/sheet2.xml": f'<?xml version="1.0"?><worksheet xmlns="{m}"><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>',
        "xl/sharedStrings.xml": f'<?xml version="1.0"?><sst xmlns="{m}">{"".join(f"<si><t>{esc(s)}</t></si>" for s in strings)}</sst>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return buf.getvalue()


XLSX_ROWS = [["Manufacturer", "Part number", "Short description", "Category", "Rated current (A)", "Coil voltage"],
             ["Demo Automation", "RL-2CO-24", "Relay 2 CO 24 V DC", "Relay", "", "24 V DC"],
             ["Demo Automation", "PS-24-5", "Power supply 24 V 5 A", "", 5, ""]]

BMECAT = """<?xml version="1.0" encoding="UTF-8"?>
<BMECAT version="2005" xmlns="http://www.bmecat.org/bmecat/2005">
  <HEADER><SUPPLIER><SUPPLIER_NAME>Demo Distribution</SUPPLIER_NAME></SUPPLIER></HEADER>
  <T_NEW_CATALOG>
    <PRODUCT>
      <SUPPLIER_PID>DD-1001</SUPPLIER_PID>
      <PRODUCT_DETAILS>
        <DESCRIPTION_SHORT>Contacteur 3P 18 A AC-3</DESCRIPTION_SHORT>
        <DESCRIPTION_LONG>Contacteur tripolaire, bobine 230 V AC</DESCRIPTION_LONG>
        <INTERNATIONAL_PID type="gtin">4000000000017</INTERNATIONAL_PID>
        <MANUFACTURER_PID>K3-18-230</MANUFACTURER_PID>
        <MANUFACTURER_NAME>Demo Switchgear</MANUFACTURER_NAME>
      </PRODUCT_DETAILS>
      <PRODUCT_FEATURES>
        <REFERENCE_FEATURE_SYSTEM_NAME>ETIM-9.0</REFERENCE_FEATURE_SYSTEM_NAME>
        <REFERENCE_FEATURE_GROUP_ID>EC999001</REFERENCE_FEATURE_GROUP_ID>
        <FEATURE><FNAME>EF999001</FNAME><FVALUE>18</FVALUE><FUNIT>EU570448</FUNIT></FEATURE>
        <FEATURE><FNAME>EF999002</FNAME><FVALUE>EV999001</FVALUE></FEATURE>
      </PRODUCT_FEATURES>
      <MIME_INFO><MIME><MIME_TYPE>application/pdf</MIME_TYPE><MIME_SOURCE>https://example.com/k3-18.pdf</MIME_SOURCE><MIME_PURPOSE>data_sheet</MIME_PURPOSE></MIME></MIME_INFO>
    </PRODUCT>
    <PRODUCT>
      <SUPPLIER_PID>DD-1002</SUPPLIER_PID>
      <PRODUCT_DETAILS><DESCRIPTION_SHORT>Borne de passage 2,5 mm²</DESCRIPTION_SHORT><MANUFACTURER_PID>TB-2.5</MANUFACTURER_PID>
        <MANUFACTURER_NAME>Demo Terminals</MANUFACTURER_NAME></PRODUCT_DETAILS>
    </PRODUCT>
  </T_NEW_CATALOG>
</BMECAT>""".encode("utf-8")

ETIM_JSON = json.dumps({"CatalogueId": "demo", "Supplier": [{"SupplierName": "Demo Sensors", "Product": [
    {"ProductIdentification": {"ManufacturerProductNumber": "IND-M18-PNP", "ProductGtin": ["5000000000013"]},
     "ProductDetails": {"ProductDescriptions": [{"DescriptionLanguage": "en-GB", "MinimalProductDescription": "Inductive sensor M18 PNP"},
                                                {"DescriptionLanguage": "fr-FR", "MinimalProductDescription": "Détecteur inductif M18 PNP"}]},
     "EtimClassification": [{"EtimReleaseVersion": "9.0", "EtimClassCode": "EC999002",
                             "EtimFeatures": [{"EtimFeatureCode": "EF999010", "EtimValueNumeric": 8, "EtimUnitCode": "EU570036"},
                                              {"EtimFeatureCode": "EF999011", "EtimValueLogical": True}]}]}]}]}).encode("utf-8")


def qet_collection(root):
    """A small QElectroTech-like elements folder (synthetic files with the real structure)."""
    import os

    def elmt(rel, names, infos, kind=""):
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        n = "".join(f'<name lang="{l}">{v}</name>' for l, v in names.items())
        i = "".join(f'<elementInformation show="1" name="{k}">{v}</elementInformation>' for k, v in infos.items())
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'<definition type="element" width="80" height="60" link_type="simple"><uuid uuid="{{00000000-0000-0000-0000-000000000000}}"/>'
                    f'<names>{n}</names>{kind}<elementInformations>{i}</elementInformations><informations>Author: test</informations>'
                    f'<description><line x1="0" y1="0" x2="10" y2="10"/></description></definition>')

    elmt("10_electric/20_manufacturers_articles/schneider_electric/gv2/gv2me08.elmt",
         {"fr": "GV2ME08", "en": "Magneto-thermal circuit breaker GV"}, {"manufacturer": "SCHNEIDER", "designation": "GV2ME08", "comment": "2.5-4A"},
         '<kindInformations><kindInformation name="type">protection</kindInformation></kindInformations>')
    elmt("10_electric/20_manufacturers_articles/hager/03-disjoncteur_diff/adc840F.elmt",
         {"fr": "Disjoncteur différentiel C40A 30mA"}, {"manufacturer": "Hager", "designation": "ADC840F"})
    elmt("10_electric/20_manufacturers_articles/wago/wago-750-553.elmt", {"en": "Wago 750-553", "fr": "Wago 750-553"}, {})
    elmt("10_electric/20_manufacturers_articles/johson_controls/jc_ps-9101.elmt",
         {"fr": "Préssostat différentiel PS-9101"}, {"manufacturer": "Johnson Controls", "designation": "PS-9101"})
    # the same product drawn twice (power part + auxiliary block): one catalog entry
    elmt("10_electric/20_manufacturers_articles/schneider_electric/gv2/gv2me08_aux.elmt",
         {"fr": "GV2ME08"}, {"manufacturer": "Schneider Electric", "designation": "GV2ME08"})
    elmt("10_electric/biblioteca_qeletrotech_WEG/fonte/pss24.elmt", {"pt": "Fonte"},
         {"manufacturer": "WEG", "designation": "PSS24 W - 3,0", "description": "FONTE CHAVEADA 24VCC / 5A"})
    # a generic symbol: not a product
    elmt("10_electric/10_allpole/120_contacts/no.elmt", {"fr": "Contact NO"}, {})
    return root
