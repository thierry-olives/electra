"""Every literal .qet XML tag/attribute name used by this package, in one
place, per the Agent 3 design notes ("if the real schema disagrees, the
fix should be localized to this file").

Provenance: validated on 2026-09-22 against real project files from
github.com/qelectrotech/qelectrotech-source-mirror (examples/*.qet,
commit 852f581), not reconstructed from memory alone. Confirmed against
examples/perceuse.qet, examples/industrial.qet, examples/schema_indus.qet.
This superseded an earlier provisional version of this file written
without access to real files or the upstream source (see the caveat in
claude/agent3-qet-parser-design.md in the Electra project).

Anything NOT listed here as a "known" attribute is treated as opaque and
round-tripped verbatim by parser.py/exporter.py rather than dropped.
"""

# --- <project> ---------------------------------------------------------
TAG_PROJECT = "project"
ATTR_PROJECT_TITLE = "title"
ATTR_PROJECT_VERSION = "version"

# direct children of <project> that we pass through byte-for-byte
# (order preserved) because they are not part of the Electra domain
# model's structural truth: user-facing preferences / cosmetic defaults
# / the embedded symbol collection.
TAG_PROPERTIES = "properties"
TAG_NEWDIAGRAMS = "newdiagrams"
TAG_COLLECTION = "collection"

# --- <diagram> (a.k.a. "folio") -----------------------------------------
TAG_DIAGRAM = "diagram"
ATTR_DIAGRAM_TITLE = "title"
ATTR_DIAGRAM_ORDER = "order"
# every other <diagram> attribute (cols, rows, colsize, rowsize, author,
# date, plant, locmach, indexrev, version, folio, freezeNewElement, ...)
# is real (confirmed on real files) but not modeled structurally by
# Electra's Diagram entity yet -- kept as passthrough attributes.

# children of <diagram> that are opaque/passthrough, preserved in
# original order relative to each other, emitted before <elements>:
TAG_DEFAULTCONDUCTOR = "defaultconductor"
TAG_IMAGES = "images"

TAG_ELEMENTS = "elements"
TAG_CONDUCTORS = "conductors"

# --- <element> (a.k.a. "device" in the Electra model) -------------------
TAG_ELEMENT = "element"
ATTR_ELEMENT_TYPE = "type"          # e.g. "embed://import/elements/VOYANTS/Voyant Vert.elmt"
ATTR_ELEMENT_UUID = "uuid"
ATTR_ELEMENT_X = "x"
ATTR_ELEMENT_Y = "y"
ATTR_ELEMENT_Z = "z"
ATTR_ELEMENT_ORIENTATION = "orientation"
ATTR_ELEMENT_PREFIX = "prefix"
ATTR_ELEMENT_FREEZE_LABEL = "freezeLabel"

TAG_TERMINALS = "terminals"
TAG_TERMINAL = "terminal"
ATTR_TERMINAL_ID = "id"             # document-local, NOT a stable identity (see model.py docstring)
ATTR_TERMINAL_NAME = "name"
ATTR_TERMINAL_NUMBER = "number"
ATTR_TERMINAL_X = "x"
ATTR_TERMINAL_Y = "y"
ATTR_TERMINAL_ORIENTATION = "orientation"
ATTR_TERMINAL_NAME_HIDDEN = "nameHidden"

# <element><elementInformations><elementInformation name="...">value</...>
# This is the real source of an element's designation/label/function
# metadata -- confirmed on examples/industrial.qet. Electra's Reference
# entity (free_text scheme) is derived from informations["label"].
TAG_ELEMENT_INFORMATIONS = "elementInformations"
TAG_ELEMENT_INFORMATION = "elementInformation"
ATTR_INFO_NAME = "name"
INFO_KEY_LABEL = "label"
INFO_KEY_FUNCTION = "function"
INFO_KEY_PLANT = "plant"
INFO_KEY_LOCATION = "location"

# <element><links_uuids><link_uuid uuid="..."/></links_uuids> -- links a
# device to other devices (e.g. a coil to its auxiliary contact blocks).
# Confirmed on examples/industrial.qet.
TAG_LINKS_UUIDS = "links_uuids"
TAG_LINK_UUID = "link_uuid"
ATTR_LINK_UUID = "uuid"

# opaque/passthrough children of <element>, preserved verbatim in order:
TAG_INPUTS = "inputs"
TAG_DYNAMIC_TEXTS = "dynamic_texts"
TAG_TEXTS_GROUPS = "texts_groups"

# --- <conductor> (Electra: Connection + Conductor, merged for MVP) -----
TAG_CONDUCTOR = "conductor"
ATTR_CONDUCTOR_TERMINAL1 = "terminal1"   # document-local terminal id, resolved against <terminal id=...>
ATTR_CONDUCTOR_TERMINAL2 = "terminal2"
# QET >= 0.9 uuid-form endpoints: element1/element2 = element uuid, and
# then terminal1/terminal2 hold the *definition* terminal uuid.
ATTR_CONDUCTOR_ELEMENT1 = "element1"
ATTR_CONDUCTOR_ELEMENT2 = "element2"
ATTR_CONDUCTOR_TYPE = "type"             # e.g. "multi", "single"
ATTR_CONDUCTOR_NUM = "num"               # the wire number shown on the schematic
ATTR_CONDUCTOR_CABLE = "cable"
ATTR_CONDUCTOR_COLOR = "color"
ATTR_CONDUCTOR_SECTION = "conductor_section"

# opaque/passthrough children of <conductor>, preserved verbatim:
TAG_SEGMENT = "segment"
TAG_SEQUENTIAL_NUMBERS = "sequentialNumbers"

# Attributes on <conductor> confirmed real but not modeled structurally
# (styling/rendering, kept as passthrough): condsize, userx, usery,
# vertical-alignment, horizrotatetext, bicolor, bus, dash-size, numsize,
# horizontal-alignment, function, conductor_color, text_color, color2,
# tension_protocol, displaytext, formula, vertirotatetext, freezeLabel,
# onetextperfolio.
