"""Canonical QElectroTech information keys, copied from the QET source
(sources/qetinformation.cpp, conductorproperties.cpp, bordertitleblock /
titleblockproperties), so validation and exports use the exact names a
real .qet file carries -- never invented ones.
"""

from __future__ import annotations

# QETInformation::elementInfoKeys()
ELEMENT_INFO_KEYS = [
    "formula",
    "label",
    "plant",            # installation, "=" in IEC 81346 designations
    "location",         # location, "+"
    "comment",
    "function",
    "auxiliary1", "description_auxiliary1", "designation_auxiliary1",
    "manufacturer_auxiliary1", "manufacturer_reference_auxiliary1",
    "machine_manufacturer_reference_auxiliary1", "supplier_auxiliary1",
    "quantity_auxiliary1", "unity_auxiliary1",
    "auxiliary2", "description_auxiliary2", "designation_auxiliary2",
    "manufacturer_auxiliary2", "manufacturer_reference_auxiliary2",
    "machine_manufacturer_reference_auxiliary2", "supplier_auxiliary2",
    "quantity_auxiliary2", "unity_auxiliary2",
    "auxiliary3", "description_auxiliary3", "designation_auxiliary3",
    "manufacturer_auxiliary3", "manufacturer_reference_auxiliary3",
    "machine_manufacturer_reference_auxiliary3", "supplier_auxiliary3",
    "quantity_auxiliary3", "unity_auxiliary3",
    "auxiliary4", "description_auxiliary4", "designation_auxiliary4",
    "manufacturer_auxiliary4", "manufacturer_reference_auxiliary4",
    "machine_manufacturer_reference_auxiliary4", "supplier_auxiliary4",
    "quantity_auxiliary4", "unity_auxiliary4",
    "description",
    "designation",
    "manufacturer",
    "manufacturer_reference",
    "machine_manufacturer_reference",
    "supplier",
    "quantity",
    "unity",
    # newer QET ("smart device BOM", dev branch) -- accepted, not required
    "model", "category", "voltage_rating", "current_rating", "notes",
    "width", "height", "depth",
    "exclude_from_bom",
    # PLC (dev branch)
    "plc_type", "plc_address", "plc_function", "plc_comment", "plc_crossref",
    "plc_tc", "plc_t1", "plc_t2", "plc_t3", "plc_t4",
]

# Numeric-validated keys (QET dev branch: ^[0-9]+$|^[0-9]*\.[0-9]{1,2}$)
NUMERIC_INFO_KEYS = {"quantity", "width", "height", "depth"}

# QETInformation::diagramInfoKeys() -- the <diagram> attributes a folio's
# title block reads.
FOLIO_INFO_KEYS = [
    "title", "author", "date", "filename", "folio", "plant", "locmach",
    "indexrev", "version", "display_folio", "auto_page_num",
]

# Border (grid) attributes on <diagram> and <newdiagrams><border>
BORDER_KEYS = ["cols", "colsize", "rows", "rowsize", "displaycols", "displayrows"]

# Conductor properties (ConductorProperties::toXml attributes)
CONDUCTOR_PROPERTY_KEYS = [
    "type",              # multi | single
    "num",
    "formula",
    "function",
    "tension_protocol",
    "conductor_color",   # the wire colour as *data* (e.g. "BU", "BK")
    "conductor_section", # e.g. "1.5"
    "cable",
    "bus",
    "color",             # drawing colour (#rrggbb)
    "bicolor", "color2", "dash-size",
    "condsize",          # drawing thickness
    "style",             # line style
    "displaytext", "onetextperfolio", "numsize", "text_color",
    "vertirotatetext", "horizrotatetext",
    "horizontal-alignment", "vertical-alignment",
    "freezeLabel",
    "userx", "usery",    # wire-number text moved by hand (folio coordinates)
]

# Properties QET propagates across a whole potential when you edit one
# conductor ("apply to all conductors of this potential").
POTENTIAL_PROPERTY_KEYS = [
    "num", "formula", "function", "tension_protocol", "conductor_color",
    "conductor_section", "cable", "bus",
]

# Title block variables (QETInformation::titleblockInfoKeys), %{key}
TITLEBLOCK_VARIABLES = [
    "author", "date", "title", "filename", "plant", "locmach", "indexrev",
    "version", "folio", "folio-id", "folio-total", "previous-folio-num",
    "next-folio-num", "projecttitle", "projectpath", "projectfilename",
    "saveddate", "saveddate-eu", "saveddate-us", "savedtime",
    "savedfilename", "savedfilepath",
]

# Element kinds that are not physical parts (excluded from BOM, like
# QET's nomenclature export does).
NON_BOM_LINK_TYPES = {"slave", "next_report", "previous_report", "thumbnail"}

TRUE_VALUES = {"true", "1", "yes", "on"}


def is_true(value) -> bool:
    return str(value or "").strip().lower() in TRUE_VALUES


def validate_element_info(key: str, value: str, allow_custom: bool = False):
    """Returns an error message, or None."""
    if key not in ELEMENT_INFO_KEYS and not allow_custom:
        return f"unknown element information key '{key}' (pass allow_custom=true for a custom key)"
    if key in NUMERIC_INFO_KEYS and value not in ("", None):
        import re

        v = str(value).replace(",", ".")
        if not re.match(r"^[0-9]+$|^[0-9]*\.[0-9]{1,2}$", v):
            return f"'{key}' must be a number (got '{value}')"
    return None
