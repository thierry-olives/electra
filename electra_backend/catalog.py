"""The agent-facing tool catalog (Electra domain model spec S4), now
covering QElectroTech's functional feature set (see
FEATURES_QET.md for the QET feature -> tool mapping).

Each entry: Tool(kind, params, major, description)
- kind: "query" (read-only, no Command/Revision) or "mutation".
- params: {name: (type, required)} for the schema/type validation step
  (S3.2 step 1) -- deliberately simple, enough to catch the "wrong
  type" / "missing param" mistakes an LLM tool-caller makes.
- major: True -> always pending_approval, ignoring dry_run (S4.1).
  Bulk tools are *dynamically* major: the pipeline holds them for
  approval when they touch more than BULK_THRESHOLD entities
  (handlers report their change count).
- description: what an LLM tool-caller sees (GET /tools).

Control tools (run_drc, commit_change, rollback_change,
get_change_history) live on the pipeline itself, not here.
"""

from __future__ import annotations

from collections import namedtuple

Tool = namedtuple("Tool", "kind params major description")

BULK_THRESHOLD = 10

S, B, I, D, L = str, bool, int, dict, list
N = (int, float)

TOOLS = {
    # ================================================================ query
    "get_project": Tool("query", {}, False, "Project summary: title, folio list, counts."),
    "find_device": Tool("query", {"type": (S, False), "reference_pattern": (S, False), "diagram_id": (S, False),
                                  "text": (S, False), "link_type": (S, False)}, False,
                        "Find devices by simplified type, label substring, folio, free text or link_type "
                        "(simple/master/slave/next_report/previous_report/terminal)."),
    "get_device": Tool("query", {"device_id": (S, True)}, False,
                       "Full detail of one device: element informations, kind, terminals, grid position, "
                       "connections, cross-reference links."),
    "find_terminal": Tool("query", {"device_id": (S, False), "unconnected_only": (B, False)}, False, "List terminals."),
    "find_unconnected_terminals": Tool("query", {}, False, "Every terminal with no conductor."),
    "find_connections": Tool("query", {"device_id": (S, False), "terminal": (D, False)}, False,
                             "Conductors touching a device or one terminal {device_id, terminal_id}."),
    "get_bom": Tool("query", {"group_by": (S, False)}, False,
                    "Bill of materials. group_by='part' ('format as BOM': grouped by manufacturer + "
                    "reference, quantities summed, auxiliaries expanded, exclude_from_bom honoured), or the "
                    "legacy symbol groupings 'type_guess' (default) / 'qet_type'."),
    "get_nomenclature": Tool("query", {"include_non_bom": (B, False), "columns": (L, False)}, False,
                             "One row per element with its informations, folio and position (nomenclature)."),
    "get_summary": Tool("query", {}, False, "Folio list table ('sommaire'): folio, title, author, date, plant..."),
    "get_wiring_list": Tool("query", {"diagram_id": (S, False)}, False,
                            "From/to wiring list: wire number, potential, both ends (label, terminal, position), "
                            "function, voltage, colour, section, cable."),
    "list_potentials": Tool("query", {"diagram_id": (S, False)}, False,
                            "Electrical potentials (nets across conductors and linked folio reports) with their "
                            "shared properties and a consistency flag."),
    "get_potential": Tool("query", {"conductor_id": (S, True)}, False, "The potential one conductor belongs to."),
    "get_conductor_list": Tool("query", {}, False, "Distinct wire numbers per potential (conductor number export)."),
    "list_folios": Tool("query", {}, False, "Every folio with title block fields, border/grid, custom fields."),
    "get_folio": Tool("query", {"diagram_id": (S, True)}, False,
                      "One folio with its resolved title block variables (%{folio-id}, %{projecttitle}...)."),
    "get_folio_layout": Tool("query", {"diagram_id": (S, True)}, False,
                             "Folio geometry for drawing: border/grid, each device's position, rotation, symbol "
                             "primitives and terminal points, each conductor's polyline (scene coordinates)."),
    "get_grid_position": Tool("query", {"diagram_id": (S, True), "x": (N, True), "y": (N, True)}, False,
                              "Grid cell ('B3') of a scene point (folio grid convention)."),
    "get_project_properties": Tool("query", {}, False, "Project variables (usable as %{name} in formulas/title blocks)."),
    "list_element_types": Tool("query", {"link_type": (S, False), "text": (S, False)}, False,
                               "Symbols available in the project's embedded collection (type URI to pass to "
                               "create_device, link type, terminals, default informations)."),
    "list_references": Tool("query", {}, False, "Every designation with its own/effective label (slaves show their master's)."),
    "get_function_location_tree": Tool("query", {}, False, "IEC 81346 tree: '=' plant -> '+' location -> devices."),
    "get_xrefs": Tool("query", {}, False,
                      "Cross-references: each master (coil/protection/commutator) with its linked slave "
                      "contacts, their positions (%f-%l%c) and NO/NC counts."),
    "get_folio_reports": Tool("query", {}, False, "Folio reports (off-page arrows) with the position of their partner."),
    "get_terminal_strips": Tool("query", {"strip": (S, False)}, False,
                                "Terminal strips (borniers) rebuilt from terminal elements: terminals in order, "
                                "and per side the wire, cable and destination."),
    "search": Tool("query", {"query": (S, True), "scopes": (L, False), "fields": (L, False), "regex": (B, False),
                             "case_sensitive": (B, False), "whole_word": (B, False), "limit": (I, False)}, False,
                   "Search folios, element informations, conductor properties and independent texts."),
    "list_autonum_rules": Tool("query", {}, False, "Stored numbering rules (element / conductor / folio contexts)."),
    "trace_impact": Tool("query", {"device_id": (S, False), "conductor_id": (S, False)}, False,
                         "What a change would touch: potentials, connected devices, linked masters/slaves/"
                         "reports, folios."),

    "copy_devices": Tool("query", {"device_ids": (L, True)}, False,
                         "Ctrl+C: serialize a selection (devices, wires between them, their links, symbol "
                         "definitions) into a clipboard fragment for paste_devices -- works across projects."),
    # --------------------------------------------- Agent 6: schematic generation
    "list_recipes": Tool("query", {}, False,
                         "Standard circuits the generator can draw (direct-on-line starter, reversing starter, "
                         "24 VDC supply, lighting...) with their parameters and defaults."),
    "list_library_symbols": Tool("query", {"text": (S, False)}, False,
                                 "Real EtapX Schematic symbols available for generation, by role (coil, pb_no, motor_3ph...), "
                                 "with type URI, designation prefix and port names."),

    # ============================================================= mutation
    "generate_circuit": Tool("mutation", {"recipe": (S, False), "params": (D, False), "circuits": (L, False),
                                          "diagram_id": (S, False), "folio_fields": (D, False)}, True,
                             "Draw complete standard circuit(s) from recipes (see list_recipes): new folio(s), real "
                             "symbols, next free designations, master/slave cross-references, wiring with conductor "
                             "properties -- in ONE revision. Either recipe (+ params, optional diagram_id of an empty "
                             "folio) or circuits: [{recipe, params}, ...]. Always needs approval; previewable."),
    "generate_from_functions": Tool("mutation", {"location": (S, False), "codes": (L, False), "overrides": (D, False),
                                                 "groups": (L, False)}, True,
                                    "EtapX Model -> schematic: draw the schematics of the project's functions "
                                    "('=') that are not drawn yet, from their reference function's recipe -- every function of "
                                    "a location (location: '+TGBT-A'), a list (codes: ['=FDR11', ...]) or all of them. Identical "
                                    "feeders of a location are drawn together (4 per folio); every drawn device carries its "
                                    "function and location; the main device takes the designation read on the 3D object "
                                    "when free. overrides: {recipe_id: {param: value}} (e.g. {'feeder_breaker': {'rating': 250, "
                                    "'section': '95'}}). Functions without a reference function or whose reference has no "
                                    "schematic are skipped. ONE revision, always needs approval."),
    "insert_fragment": Tool("mutation", {"fragment": (D, True), "title": (S, False), "function_id": (S, False),
                                         "function_name": (S, False)}, True,
                            "EtapX Catalog: insert a schematic saved in the function library (an electra-fragment/1 "
                            "from copy_devices) on a NEW folio, at its original positions -- symbols imported, "
                            "labels kept when free else next free designation. Always needs approval; previewable."),
    "merge_diagrams": Tool("mutation", {"diagram_ids": (L, True), "title": (S, False), "share_supply": (B, False)}, True,
                           "Merge folios: the content of every listed folio (elements, conductors, texts, shapes) is "
                           "placed side by side on the FIRST one, whose grid is widened as needed; the emptied folios "
                           "are removed and the others renumbered (returned mapping). Cross-references are kept. "
                           "share_supply=true keeps ONE network supply (L1-L2-L3-PE / L-N) and re-attaches the "
                           "other copies' wires to it as a common bus. Needs approval."),
    "embed_symbol": Tool("mutation", {"role": (S, True)}, False,
                         "Embed one library symbol (list_library_symbols) in the project so create_device gets its "
                         "real terminals. create_device also does this automatically for a library type URI."),
    "create_device": Tool("mutation", {"diagram_id": (S, True), "qet_type": (S, True), "x": (N, False), "y": (N, False),
                                       "z": (N, False), "orientation": (I, False), "n_terminals": (I, False),
                                       "label": (S, False), "parent_device_id": (S, False),
                                       "informations": (D, False)}, False,
                          "Place a symbol. A qet_type from list_element_types gets its real terminals and kind."),
    "connect": Tool("mutation", {"terminal_a": (D, True), "terminal_b": (D, True), "allow_internal": (B, False)}, False,
                    "Draw a conductor between {device_id, terminal_id} and {device_id, terminal_id}. A wire joining "
                    "two terminals of the same element inside its outline (a short) is refused unless "
                    "allow_internal=true (a jumper drawn on purpose)."),
    "disconnect": Tool("mutation", {"conductor_id": (S, True)}, False,
                       "Remove one conductor. A junction it leaves with a single wire is removed (with that wire); "
                       "with two wires, they are merged back into one."),
    "delete_device": Tool("mutation", {"device_id": (S, True), "cascade": (B, False)}, True,
                          "Delete a device (cascade=true also removes its conductors). Always needs approval."),
    "rename_reference": Tool("mutation", {"device_id": (S, True), "new_designation": (S, True)}, False,
                             "Change a device's label/designation."),
    "duplicate_device": Tool("mutation", {"device_id": (S, True), "dx": (N, False), "dy": (N, False),
                                          "diagram_id": (S, False), "label": (S, False)}, False,
                             "Copy a device (same symbol, orientation, informations) at an offset "
                             "(default +40 px right), with the next free designation (K1 -> K2). "
                             "Conductors and cross-reference links are not copied."),
    "delete_devices": Tool("mutation", {"device_ids": (L, True), "cascade": (B, False)}, True,
                           "Delete a selection of devices (and, cascade=true by default, their conductors) "
                           "in one revision. Needs approval."),
    "duplicate_devices": Tool("mutation", {"device_ids": (L, True), "dx": (N, False), "dy": (N, False)}, False,
                              "Copy a selection at an offset: devices, the conductors between them and their "
                              "mutual cross-reference links; next free designations."),
    "get_device_texts": Tool("query", {"device_id": (S, True)}, False,
                             "Texts displayed next to an element (its reference/label, function, comment, free "
                             "texts...): id, source (info|user|composite), info_name, shown value, position in element "
                             "coordinates (x, y) and on the folio (scene_x, scene_y), rotation, font size. "
                             "id 'default:label' = the label at its default place (no saved position yet)."),
    "move_device_text": Tool("mutation", {"device_id": (S, True), "text_id": (S, True), "x": (N, False), "y": (N, False),
                                          "dx": (N, False), "dy": (N, False), "scene_x": (N, False),
                                          "scene_y": (N, False), "rotation": (N, False)}, False,
                             "Move one displayed text of an element (e.g. its reference). text_id = a text id "
                             "from get_device_texts, or an information name ('label', 'function'...). Give dx/dy "
                             "(offset on the folio, +x right, +y down), scene_x/scene_y (folio point) or x/y "
                             "(element coordinates, turn with the element); optional rotation in degrees."),
    "add_device_text": Tool("mutation", {"device_id": (S, True), "info_name": (S, False), "text": (S, False),
                                         "x": (N, False), "y": (N, False), "size": (N, False),
                                         "rotation": (N, False)}, False,
                            "Display one more text next to an element: an element information (info_name: "
                            "function, location, plant, comment, designation, manufacturer, "
                            "manufacturer_reference...) or a free text (text; '%{function}' variables make it "
                            "follow the element's informations). Placed under the last text unless x/y given."),
    "update_device_text": Tool("mutation", {"device_id": (S, True), "text_id": (S, True), "size": (N, False),
                                            "text": (S, False)}, False,
                               "Change a displayed text's font size, or the content of a free text."),
    "delete_device_text": Tool("mutation", {"device_id": (S, True), "text_id": (S, True)}, False,
                               "Stop displaying one text of an element (the information itself is kept)."),
    "reset_device_texts": Tool("mutation", {"device_id": (S, True)}, False,
                               "Back to the default text layout of an element: only its label, at the default place."),
    "generate_distribution": Tool("mutation", {"title": (S, False), "diagram_id": (S, False), "source": (D, False),
                                               "incomer": (D, False), "busbar": (D, False), "feeders": (L, True),
                                               "conductors": (S, False)}, True,
                                  "Draw a DISTRIBUTION DIAGRAM (single-line) on a new folio (or an empty one): "
                                  "source {designation, rating, cable, kind:'transformer'|'none'} -> incomer "
                                  "{designation, rating, kind:'breaker'|'rcd'|'fuse'|'switch'} -> busbar {name, "
                                  "voltage} -> feeders [{designation, protection:'breaker'|'rcd'|'fuse'|'switch', "
                                  "rating, cable, section, conductors:'3P+N+PE'..., starter: true|false (contactor + "
                                  "thermal relay, default for motors), contactor, thermal, thermal_setting, load: "
                                  "{kind:'subpanel'|'motor'|'lighting'|'heating'|'load', designation, description, "
                                  "power, plus for a sub-board (kind 'subpanel'): feeders [...same shape...], incomer, busbar, title -> "
                                  "CASCADE: each sub-board gets its own distribution folio fed through linked folio "
                                  "reports, up to 3 levels}}]. The folio is marked as a distribution diagram, linked by designation to "
                                  "the schematic folios. Nothing is sized: give the values (indicative, to be checked "
                                  "by the engineer). Needs approval."),
    "set_folio_type": Tool("mutation", {"diagram_id": (S, True), "type": (S, True), "conductors": (S, False)}, False,
                           "Mark a folio as a distribution diagram (type='distribution': single-line overview, "
                           "linked by designation to the schematic folios -- Q2 there is Q2 here, not a duplicate) "
                           "or back to a schematic folio (type='schematic'). conductors='3P+N+PE'... also turns "
                           "every wire of the folio into a single-line wire with those conductors."),
    "get_xref_settings": Tool("query", {}, False,
                              "Cross-reference display settings per master type (coil, protection, commutator): "
                              "displayhas cross|contacts, snapto bottom|label, offset, master_label / slave_label "
                              "formats, showpowerctc, prefixes."),
    "set_xref_settings": Tool("mutation", {"type": (S, True), "settings": (D, True)}, False,
                              "Change how cross-references are drawn for one master type (coil, protection, "
                              "commutator), in the project properties: settings = {displayhas: 'cross'|'contacts', "
                              "snapto: 'bottom'|'label', offset, master_label, slave_label, showpowerctc, "
                              "powerprefix, delayprefix, switchprefix, showterminalname}."),
    "list_project_symbols": Tool("query", {}, False,
                                 "Symbols (element definitions) embedded in the project: uri, name, link type, "
                                 "terminal count, number of elements using it, user-made or not."),
    "get_symbol": Tool("query", {"uri": (S, True)}, False,
                       "One embedded symbol as editable parts (symbol editor): names, link_type, "
                       "kind_informations, default_informations, parts [{tag: line|rect|ellipse|circle|arc|polygon|"
                       "text|dynamic_text|input|terminal, attrs: {...symbol attributes...}, inner?}], uses."),
    "save_symbol": Tool("mutation", {"uri": (S, True), "symbol": (D, True), "drop_connections": (B, False)}, False,
                        "Save an edited symbol (same shape as get_symbol: names, link_type, kind_informations, parts). "
                        "Width / height / hotspot are recomputed; every element using it follows (terminals matched "
                        "by uuid keep their wires; removing a wired terminal needs drop_connections=true)."),
    "create_symbol": Tool("mutation", {"name": (S, True), "symbol": (D, False), "copy_of": (S, False)}, False,
                          "Create a new symbol in the project (import/user/...): from `symbol` parts, as a copy of "
                          "an existing one (copy_of = its uri, 'save as'), or a starter box with two terminals. "
                          "Returns its uri (place it with create_device qet_type=uri)."),
    "delete_symbol": Tool("mutation", {"uri": (S, True)}, False,
                          "Delete an embedded symbol no element uses any more."),
    "change_device_symbol": Tool("mutation", {"device_id": (S, True), "uri": (S, True)}, False,
                                 "Give one element another embedded symbol (its wires stay on the terminals of the "
                                 "same rank)."),
    "embed_catalog_symbol": Tool("mutation", {"uri": (S, True)}, False,
                                 "Embed in the project the definition of a symbol placed from the web symbol catalog "
                                 "(embed://import/<library path>) so it can be edited; its elements take the real "
                                 "terminal positions."),
    "move_synoptic_block": Tool("mutation", {"diagram_id": (S, True), "block": (S, True), "x": (N, True), "y": (N, True)}, False,
                                "Move one box of a synoptic folio (its top-left corner to x, y, snapped to 10); the "
                                "links are re-routed and the layout is kept when the synoptic is redrawn."),
    "generate_synoptic": Tool("mutation", {"kind": (S, False), "diagram_id": (S, False), "title": (S, False),
                                           "position": (I, False), "reset_layout": (B, False)}, False,
                              "Draw a SYNOPTIC folio derived from the schematic: kind 'architecture' (one block per "
                              "location '+', e.g. cabinets) or 'function' (one block per installation / function '='); "
                              "links = potentials shared by two blocks, with conductor count, cables and sections. "
                              "Drawing only (texts and shapes): no element, no wire, BOM and DRC unchanged. On a new "
                              "folio (appended, or at `position`), or redraws an existing synoptic folio (diagram_id) "
                              "from the current schematic (boxes moved by the user stay where they are, unless reset_layout). For the DISTRIBUTION synoptic use generate_distribution "
                              "(cascade of boards: a feeder load {kind:'subpanel', designation, feeders:[...]} gets its "
                              "own folio linked by folio reports)."),
    "get_synoptic": Tool("query", {"kind": (S, False), "diagram_id": (S, False), "block": (S, False)}, False,
                         "Synoptic data: with kind, the blocks and links the schematic gives (no drawing); with "
                         "diagram_id, the clickable blocks of a synoptic folio; with diagram_id + block, where that "
                         "block's elements are (folios, devices)."),
    "get_cad_export_info": Tool("query", {"diagram_id": (S, False)}, False,
                                "CAD export of a folio: the DXF and DWG download URLs and whether a DXF->DWG converter "
                                "(ODA File Converter / LibreDWG) is installed on the server. The DXF is always available."),
    "get_distribution_links": Tool("query", {}, False,
                                   "Distribution diagram <-> schematic folios: per designation, the devices on each "
                                   "side, status linked / missing_in_schematic / missing_in_distribution, and the "
                                   "characteristics that differ (designation, manufacturer, references...)."),
    "get_counterparts": Tool("query", {"device_id": (S, True)}, False,
                             "The device(s) representing the same item on the other kind of folio (distribution "
                             "diagram <-> schematic)."),
    "set_conductor_singleline": Tool("mutation", {"conductor_id": (S, False), "conductor_ids": (L, False),
                                                  "conductors": (S, False), "phases": (I, False), "neutral": (B, False),
                                                  "pe": (B, False), "pen": (B, False), "single": (B, False)}, False,
                                     "Single-line (unifilaire) representation of wires, as on a distribution diagram: "
                                     "conductors = '3P+N+PE', '3P+PE', '3P+N', '3P', '3P+PEN', 'P+N+PE', 'P+N', 'P+PEN', "
                                     "'2P+PE' or '2P' (or phases 0-3 + neutral / pe / pen). The wire is drawn as one line "
                                     "with single-line marks (one stroke per conductor, dot = neutral, bar = PE). "
                                     "single=false turns the wires back to multi-line."),
    "connect_to_conductor": Tool("mutation", {"terminal": (D, True), "conductor_id": (S, True), "x": (N, False),
                                              "y": (N, False), "allow_internal": (B, False)}, False,
                                 "Branch a terminal onto the MIDDLE of an existing wire (T-junction): a junction dot "
                                 "is placed on the wire at (x, y) -- snapped to the grid along the wire, default: the "
                                 "point of the wire nearest to the terminal --, the wire is split in two at the dot "
                                 "(both halves keep its number, properties and drawn path) and the terminal "
                                 "({device_id, terminal_id}) is wired to the dot. Same potential for the 3 wires. "
                                 "A junction later left with one wire is removed, with two wires they are merged back."),
    "move_devices": Tool("mutation", {"moves": (L, True)}, False,
                         "Move/rotate several devices in one revision: [{device_id, x, y, orientation?}]."),
    "paste_devices": Tool("mutation", {"diagram_id": (S, True), "fragment": (D, True), "x": (N, False), "y": (N, False),
                                       "dx": (N, False), "dy": (N, False)}, False,
                          "Ctrl+V: paste a fragment from copy_devices onto a folio (at x,y or at an offset). "
                          "Missing symbols are imported; labels kept when free, else next free designation."),
    "add_text": Tool("mutation", {"diagram_id": (S, True), "x": (N, True), "y": (N, True), "text": (S, True),
                                  "size": (N, False)}, False, "Add an independent text on a folio."),
    "update_text": Tool("mutation", {"text_id": (S, True), "text": (S, False), "x": (N, False), "y": (N, False),
                                     "size": (N, False)}, False, "Edit / move an independent text."),
    "delete_text": Tool("mutation", {"text_id": (S, True)}, False, "Delete an independent text."),
    "add_shape": Tool("mutation", {"diagram_id": (S, True), "type": (S, True), "x1": (N, True), "y1": (N, True),
                                   "x2": (N, True), "y2": (N, True), "color": (S, False), "width": (N, False)}, False,
                      "Add a Line, Rectangle or Ellipse on a folio."),
    "update_shape": Tool("mutation", {"shape_id": (S, True), "x1": (N, False), "y1": (N, False), "x2": (N, False),
                                      "y2": (N, False), "color": (S, False), "width": (N, False)}, False,
                         "Move / resize / restyle a shape."),
    "delete_shape": Tool("mutation", {"shape_id": (S, True)}, False, "Delete a shape."),
    "reset_conductors": Tool("mutation", {"diagram_id": (S, False), "conductor_ids": (L, False)}, False,
                             "Réinitialiser les conducteurs: drop saved wire paths so they are re-routed."),
    "update_device": Tool("mutation", {"device_id": (S, True), "x": (N, False), "y": (N, False),
                                       "orientation": (I, False), "prefix": (S, False), "freeze_label": (B, False),
                                       "status": (S, False)}, False,
                          "Move/rotate a device, set its label prefix, freeze its label, set draft/validated/obsolete."),
    "set_element_info": Tool("mutation", {"device_id": (S, True), "informations": (D, True),
                                          "allow_custom": (B, False)}, False,
                             "Set element informations (function, location, plant, comment, manufacturer, "
                             "quantity, auxiliary1..4...). Empty value clears."),
    "rename_function_location": Tool("mutation", {"kind": (S, True), "old": (S, True), "new": (S, True),
                                                  "plant": (S, False), "new_plant": (S, False), "all_plants": (B, False)}, False,
                                     "Rename a function / system (kind 'plant', IEC 81346 '=' aspect, stored in the 'plant' field) or "
                                     "a location (kind 'location', '+' aspect: building, room, cabinet) on every element and "
                                     "folio title block using it. A location is renamed for every function with "
                                     "all_plants=true, else only within function 'plant' (new_plant moves it). Renaming into "
                                     "an existing code merges. Bulk: held for approval above the bulk threshold."),
    "select_component": Tool("mutation", {"device_id": (S, True), "part": (D, True), "part_id": (S, False),
                                          "validate": (B, False)}, False,
                             "Assign a part (manufacturer, manufacturer_reference, designation, supplier...)."),
    "set_conductor_properties": Tool("mutation", {"conductor_id": (S, True), "properties": (D, True),
                                                  "propagate": (B, False), "apply_all": (B, False)}, False,
                                     "Conductor properties. Data: num, formula, freezeLabel, function, "
                                     "tension_protocol, conductor_color (wire colour code, e.g. BU), conductor_section, "
                                     "cable, bus. Drawing: color (#rrggbb), condsize (thickness), style ('line-style: "
                                     "dashed;' / 'line-style: dashdotted' / ''), bicolor ('true'/'false') + color2 + "
                                     "dash-size. Text: displaytext ('1'/'0'), numsize, text_color, horizrotatetext, "
                                     "vertirotatetext, onetextperfolio ('1': one number per potential on a folio), "
                                     "userx/usery (text moved by hand). propagate=true (default) applies the data "
                                     "keys to the whole potential; apply_all=true the drawing / text keys too."),
    "create_diagram": Tool("mutation", {"title": (S, False), "position": (I, False), "fields": (D, False)}, False,
                           "Add a folio (new-folio defaults from the project), optionally at a position."),
    "delete_diagram": Tool("mutation", {"diagram_id": (S, True)}, True, "Delete a folio and its content. Needs approval."),
    "clear_diagram": Tool("mutation", {"diagram_id": (S, True)}, True,
                          "Empty a folio: remove all its devices and conductors (title block kept). "
                          "Needs approval; undo with rollback_change."),
    "move_diagram": Tool("mutation", {"diagram_id": (S, True), "position": (I, True)}, False,
                         "Reorder folios (0-based position). Folio ids follow the new order."),
    "duplicate_diagram": Tool("mutation", {"diagram_id": (S, True), "title": (S, False)}, False,
                              "Copy a folio with its devices, conductors and internal links."),
    "update_folio": Tool("mutation", {"diagram_id": (S, True), "fields": (D, False), "custom_fields": (D, False)}, False,
                         "Edit title block fields (title, author, date, folio, plant, locmach, indexrev...), "
                         "border (cols, rows, colsize, rowsize) or custom folio fields."),
    "get_new_folio_defaults": Tool("query", {}, False,
                                   "Defaults every new folio starts from ('Nouveaux folios'): border "
                                   "(cols, rows, colsize, rowsize), title block (author, date, plant, locmach, "
                                   "indexrev, folio...) and conductor defaults."),
    "set_new_folio_defaults": Tool("mutation", {"border": (D, False), "inset": (D, False), "conductors": (D, False)},
                                   False,
                                   "Change the new-folio defaults (border, title block 'inset', conductors). "
                                   "Existing folios are unchanged; use update_folio for them."),
    "set_project_properties": Tool("mutation", {"properties": (D, False), "title": (S, False)}, False,
                                   "Set project variables / project title (null value deletes a variable)."),
    "link_master_slave": Tool("mutation", {"master_id": (S, True), "slave_ids": (L, True), "replace": (B, False)}, False,
                              "Cross-reference: link slave contacts to a master (coil/protection/commutator)."),
    "link_folio_reports": Tool("mutation", {"report_a": (S, True), "report_b": (S, True)}, False,
                               "Pair a next_report with a previous_report on another folio."),
    "unlink_devices": Tool("mutation", {"device_id": (S, True), "other_id": (S, False)}, False,
                           "Remove a cross-reference / report link (or all links of the device)."),
    "autonumber_devices": Tool("mutation", {"formula": (S, False), "rule": (S, False), "device_ids": (L, False),
                                            "diagram_ids": (L, False), "link_types": (L, False),
                                            "only_unlabeled": (B, False), "include_frozen": (B, False),
                                            "start": (I, False)}, False,
                               "Label devices from a formula (%f %F %l %c %M %LM %prefix %{info} %sequ_1 "
                               "%seqt_1 %sequf_1...) or a stored rule. Bulk: >10 changes need approval."),
    "autonumber_conductors": Tool("mutation", {"formula": (S, False), "rule": (S, False), "diagram_ids": (L, False),
                                               "only_unnumbered": (B, False), "include_frozen": (B, False),
                                               "start": (I, False)}, False,
                                  "Number wires, one number per potential. Formula variables "
                                  "include %wf %wv %wc %ws. Bulk: >10 changes need approval."),
    "autonumber_folios": Tool("mutation", {"formula": (S, False), "start": (I, False), "diagram_ids": (L, False)}, False,
                              "Set folio labels from a formula (default %sequ_1)."),
    "save_autonum_rule": Tool("mutation", {"context": (S, True), "title": (S, True), "formula": (S, True),
                                           "parts": (L, False), "make_current": (B, False)}, False,
                              "Store a numbering rule in the project (element/conductor/folio)."),
    "renumber_terminal_strip": Tool("mutation", {"strip": (S, True), "start": (I, False), "separator": (S, False),
                                                 "new_name": (S, False)}, False,
                                    "Renumber a terminal strip's terminals in drawing order (X1:1, X1:2...)."),
    "search_replace": Tool("mutation", {"query": (S, True), "replacement": (S, True), "scopes": (L, False),
                                        "fields": (L, False), "regex": (B, False), "case_sensitive": (B, False),
                                        "whole_word": (B, False)}, False,
                           "Replace text across folios, element informations, conductor properties and texts "
                           "in one revision. Bulk: >10 changes need approval."),
    "clean_project": Tool("mutation", {}, True, "Remove unused symbols from the embedded collection. Needs approval."),
}

QUERY_TOOLS = {name for name, t in TOOLS.items() if t.kind == "query"}
MUTATION_TOOLS = {name for name, t in TOOLS.items() if t.kind == "mutation"}
CONTROL_TOOLS = {
    "run_drc": "Run the deterministic rules engine; params {scope?: {device_id|diagram_id|revision_id}}.",
    "commit_change": "Commit a pending_approval or dry_run command: params {command_id}.",
    "rollback_change": "Restore an earlier committed revision as a new revision: params {revision_id}.",
    "get_change_history": "Command/revision history, optionally for one entity.",
    "undo": "Ctrl+Z: return to the state before the last change (as a new revision).",
    "redo": "Ctrl+Y: re-apply the last undone change.",
    "get_nav_state": "How many undo / redo steps are available.",
}


def _type_name(t) -> str:
    if isinstance(t, tuple):
        return "number"
    return {str: "string", bool: "boolean", int: "integer", dict: "object", list: "array"}.get(t, t.__name__)


def describe() -> list:
    """Catalog as JSON-able dicts (what GET /tools returns)."""
    out = []
    for name, t in TOOLS.items():
        out.append({
            "name": name,
            "kind": t.kind,
            "major": t.major,
            "description": t.description,
            "params": {p: {"type": _type_name(tp), "required": req} for p, (tp, req) in t.params.items()},
        })
    for name, desc in CONTROL_TOOLS.items():
        out.append({"name": name, "kind": "control", "major": False, "description": desc, "params": {}})
    return out
