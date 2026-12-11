# QElectroTech → Electra: feature coverage

This file lists QElectroTech's feature areas and says, for each one, what Electra does with it.

**Where the feature list comes from.** The QET source tree (`qelectrotech-source-mirror`, master of 2026-09-28, v0.200.1-dev) and its ChangeLogs. Key names such as `elementInformations` keys and conductor attributes were copied from `qetinformation.cpp`, `conductorproperties.cpp` and `assignvariables.cpp`, not reconstructed from memory.

**How it was checked.** Everything marked "Done" has tests on `tests/fixtures/qet_features.qet`. It has also been run against the 24 example projects shipped with QET. Set `QET_EXAMPLES_DIR` to include that corpus in the tests.

**How to call it.** Every mutation goes through `CommandPipeline`: validation → scratch copy → DRC → commit policy → Revision. The LLM never touches the data directly.

**Status values:**
- **Done**: implemented and tested.
- **Read-only**: the data is read and kept on round-trip, but cannot be edited.
- **Out of scope**: not implemented. The reason is given in the table.

## Parser fixes found while testing against real files

These are bugs in the earlier `qet_parser`. They affected real QET projects.

| Problem | Before | Now |
|---|---|---|
| Top-level `<titleblocktemplates>`, `<usage>` and `<terminal_strips>` | **Silently dropped** on export. For example, the embedded title-block templates of `industrial.qet` were lost. | Kept verbatim, in their original place. |
| QET ≥ 0.9 conductor ends written as `element1="{uuid}" terminal1="{terminal uuid}"` | **692 conductors in 6 of the 24 examples were left unresolved**. The DRC and every query ignored them. | Terminal uuids are resolved from the element definitions. On all 24 files, 100 % of conductors resolve, and they are written back in their original form. |
| Element kind (master, slave, report, terminal…) | Unknown. Only guessed from the file name. | Read from the embedded collection's `link_type` and `kindInformations`. |
| Instance missing terminals that its definition has | Its conductors could not be resolved. | The missing terminals are created from the definition, as QET does. |
| Electra `status` and `part_id` | Lost at every Revision, because the snapshot is a `.qet` file. | Kept in `electra_status` and `electra_part_id` attributes. |

## Feature matrix

| QET area | QET feature | Electra tool(s) / module | Status |
|---|---|---|---|
| **Project** | Project properties / variables (`%{key}`) | `get_project_properties`, `set_project_properties` · `folio.py` | Done |
| | Clean project (remove unused elements) | `clean_project` (major) · `collection.py` | Done |
| | Embedded element collection | `list_element_types` · `collection.py` | Done (read) |
| **Folios** | Add / delete / reorder / duplicate a folio | `create_diagram`, `delete_diagram` (major), `move_diagram`, `duplicate_diagram` | Done |
| | New-folio defaults (`<newdiagrams>` border, inset, conductor) | applied by `create_diagram` | Done |
| | Title block fields (title, author, date, folio, plant, locmach, indexrev…) | `update_folio`, `get_folio`, `list_folios` | Done |
| | Custom folio fields (`<diagram><properties>`) | `update_folio(custom_fields=…)` | Done |
| | Title block variables (`%{folio-id}`, `%{folio-total}`, `%{previous-folio-num}`, `%{projecttitle}`…) | `get_folio` → `titleblock_variables` | Done |
| | Title block template editor (cells, logos) | the templates are kept verbatim | Read-only |
| **Grid** | Border (cols, rows, sizes, headers), position → cell ("B3"), cell → rectangle | `get_grid_position`, `update_folio` · `folio.py` (port of `BorderTitleBlock`) | Done |
| **Elements** | Element informations (label, function, plant `=`, location `+`, comment, manufacturer, manufacturer_reference, supplier, quantity, unity, auxiliary1-4, description, designation…) | `set_element_info` (keys and numeric fields validated), `get_device` | Done |
| | Label prefix, freeze label | `update_device(prefix, freeze_label)` | Done |
| | Move / rotate | `update_device(x, y, orientation)` | Done |
| | Place a symbol from the collection (real terminals, kind, default infos) | `create_device` | Done |
| | Part selection / material data | `select_component` | Done |
| | Element editor (drawing primitives) | primitives are read for the SVG rendering | Read-only |
| **Element types** | simple, master, slave, next/previous report, terminal, thumbnail | `link_type` on every device, `find_device(link_type=…)` | Done |
| **Cross-references** | Master ↔ slave links (coil, protection, commutator) | `link_master_slave`, `unlink_devices`, `get_xrefs` · `links.py` | Done |
| | XRef display formats (`master_label` / `slave_label`, default `%f-%l%c`) | `get_xrefs` → `position`, `slave_reference_text` | Done |
| | A slave shows its master's label | `effective_label` in every table | Done |
| | One master per slave; `max_slaves` | STRUCTURAL_CONFLICT + DRC `xref.slave_multiple_masters` | Done |
| **Folio reports** | Pair a next report with a previous report (different folios, opposite kinds) | `link_folio_reports`, `get_folio_reports` | Done |
| | Report label (`<report label="%f-%l%c">`) | `report_text` | Done |
| | The potential continues across the report | `potentials.py` | Done |
| **Conductors** | Properties: num, function, tension_protocol, conductor_color, conductor_section, cable, bus, type single/multi, colour… | `set_conductor_properties` | Done |
| | "Apply to the whole potential" | `propagate=true` (default). Drawing properties stay on the one wire. | Done |
| | Potentials (equipotentials) | `list_potentials`, `get_potential` | Done |
| | Segments / conductor path | kept verbatim and used for the SVG | Read-only |
| **Auto-numbering** | Formulas: `%F %f %id %total %M %LM %l %c %prefix %{info} %{void} %wf %wv %wc %ws` | `formula.py` (port of `AssignVariables`) | Done |
| | Sequences unit / ten / hundred, per folio (`%sequ_N %seqt_N %seqh_N %sequf_N…`), start and increment | `autonum.py` | Done |
| | Stored rules (element / conductor / folio contexts) | `list_autonum_rules`, `save_autonum_rule` | Done |
| | Number the elements | `autonumber_devices` (bulk) | Done |
| | Number the conductors, one number per potential | `autonumber_conductors` (bulk) | Done |
| | Folio labels | `autonumber_folios` | Done |
| | Frozen labels left alone | `include_frozen=false` (default) | Done |
| **Terminal strips** | Strip view: terminals in order, each side's wire and destination | `get_terminal_strips` · `terminal_strips.py` | Done |
| | Renumber a strip | `renumber_terminal_strip` (bulk) | Done |
| | Bridges, levels, physical grouping (0.100 `<terminal_strips>` editor) | kept verbatim | Read-only |
| **Search / replace** | Folios, elements, conductors, independent texts. Regex, case, whole word, field filter. | `search`, `search_replace` (bulk, one Revision) | Done |
| **Tables** | Nomenclature | `get_nomenclature` | Done |
| | "Format as bill of materials" (grouping, quantities, auxiliaries, `exclude_from_bom`) | `get_bom(group_by="part")` | Done |
| | Summary (folio list) | `get_summary` | Done |
| | Wiring list (from/to) | `get_wiring_list` | Done |
| | Conductor numbers | `get_conductor_list` | Done |
| | References, `=` / `+` tree | `list_references`, `get_function_location_tree` | Done |
| **Exports** | .qet | `GET /projects/{id}/export` | Done |
| | SVG of a folio (border, grid, title block, QET symbols, conductors along their segments, texts) | `GET …/export?format=svg&diagram_id=` · `render_svg.py` | Done |
| | CSV (bom, nomenclature, wiring, terminals, conductors, summary, references) | `GET …/export?format=…` | Done |
| | PDF / DXF / PNG / print | Out of scope: needs a rendering engine. PDF and PNG can be made from the SVG. | Out of scope |
| **DRC (QET-derived)** | Unresolved conductor end | `connectivity.unresolved_conductor` (error, fix: `disconnect`) | Done |
| | Slave without a master / with several masters / dangling link | `xref.*`, `links.dangling_link` (fix: `unlink_devices`) | Done |
| | Unlinked folio report | `report.unlinked` | Done |
| | Several numbers on one potential / one number on several potentials | `numbering.*` (fix: `set_conductor_properties`) | Done |
| | Element outside the grid | `layout.outside_border` (info) | Done |
| | Duplicate designation | existing rule, now with a fix (`rename_reference` to the next free label) | Done |
| **Qt UI** | Graphics editor, element editor, title-block editor, undo view, shortcuts, scripting (JS), EPLAN .edz import, DXF → element | Out of scope for the backend. Undo/redo is covered by Revision + `rollback_change`. | Out of scope |

## Commit policy for the new tools

- **Always major** (the pipeline holds them until `commit_change`): `delete_device`, `delete_diagram`, `clean_project`.
- **Bulk tools**: `autonumber_*`, `renumber_terminal_strip`, `search_replace` and `set_conductor_properties`. They need approval when they change more than 10 entities. You can check the result first with `dry_run`.
- **DRC errors**: only errors **introduced by the change** block it. Errors that were already in the project are reported as `preexisting_errors` but do not block the edit. Without this, one old duplicate designation in an imported QET project would block every edit.

## Web editor: QElectroTech editing actions

This inventory lists the actions of QET's diagram editor, taken from its source code (the labels of `qetdiagrameditor.cpp`, `diagramview.cpp` and the property dialogs). Each action is compared with what the web interface offers.

The **Test** column names the browser test in `tests/e2e/test_ui.py` that checks the action automatically. It drives Chromium like a user would, then checks the result through the API.

| QET action | Electra (interface) | Shortcut | Test |
|---|---|---|---|
| Selection mode | "Sélection" button | Esc | all |
| Select an element / a conductor | click | | select_drag_rotate…, wire_select… |
| Rubber-band selection, Ctrl+click | drag on an empty area; Ctrl/Shift+click | | multi_selection… |
| Select all / Deselect all / Invert selection | | Ctrl+A / Esc / Ctrl+I | multi_selection… |
| Move (mouse) | drag, snapped to the 10 px grid; a group moves together | | select_drag…, arrows_align… |
| Move with the arrow keys | | arrows (Shift = 50 px) | arrows_align… |
| Rotate / Rotate the group | Inspector, selection "Pivoter" | Space | select_drag…, arrows_align… |
| Align left / right / top / bottom, Center H / V, Align to grid | selection panel | | arrows_align… |
| Duplicate / Configure duplication | Inspector (free spot, next designation) | Ctrl+D | select_drag…, multi_selection… |
| Copy / Cut / Paste (also between folios and between projects) | Inspector / selection panel | Ctrl+C / Ctrl+X / Ctrl+V | copy_paste… |
| Delete | Inspector | Del | multi_selection…, wire_select… |
| Undo / Redo | ↶ ↷ buttons | Ctrl+Z / Ctrl+Y | undo_redo |
| Edit the selected item (element properties) | double-click → Inspector: informations, status | double-click | element_informations… |
| Cross-reference (link master / contacts) | Inspector "Référence croisée" (link, unlink, go to) | | cross_reference… |
| Folio report (link, go to the linked report) | Inspector; double-click on the report | double-click | cross_reference… |
| Conductor properties (no., function, voltage, colour, section, cable, type), "apply to the potential" | Inspector (conductor) | | wire_select… |
| Connect terminals | "Connecter" mode | | connect_mode |
| Reset conductors | Inspector (one wire), QET panel (whole folio) | | (API test) |
| Add a text field | "T Texte" mode; edit, move, delete | Del | texts_and_shapes |
| Add a line / rectangle / ellipse | "Forme…" menu; edit, move, delete | Del | texts_and_shapes |
| Zoom in / out / fit / on content / no zoom; pan | toolbar, Ctrl+wheel, wheel, middle button or Alt+drag | Ctrl+ + / Ctrl+ − / Ctrl+0 | zoom_and_coordinates |
| Show cell boundaries | ▦ button | | zoom_and_coordinates |
| Position in the grid (status bar) | "B3 · x y" indicator | | zoom_and_coordinates |
| Add / delete / move / duplicate a folio | Explorer (⋯ menu) | | explorer_folio_actions |
| Folio properties (title block, border, custom fields) | explorer ▦ or double-click on the title block | | titleblock_border… |
| Project properties (title, variables), Clean project | explorer ⚙ | | titleblock_border… |
| Previous / next project | Explorer | | folio_frame… |
| Search / replace; Go to an element | QET panel; click on a result | | search_jumps… |
| Automatic numbering (rules, formulas, preview) | QET panel "Numérotation…" | | numbering_preview… |
| Automatic terminal numbering | QET panel > Borniers > "Renuméroter" | | terminal_strip… |
| Run the DRC, go to the item, apply the fix | DRC tab: click, "Corriger" | | drc_navigation… |
| Print / Export to PDF | "Imprimer / PDF" button (all folios, via the browser) | | print_and_exports |
| Export CSV, wiring list, conductor names | "Exports CSV…" menu | | print_and_exports |
| Insert an element (palette) | symbol palette | | palette_add_symbol |
| Rename a folio | explorer: double-click, ⋯ > "Renommer le folio", or F2 | F2 | rename_folio |
| New project (title, author, client, title block, frame, first folios) | "Nouveau projet" / explorer "+ Nouveau projet" | | new_project_wizard |
| DRC: locate a defect (folio + zoom + marker), previous / next, folio badges | DRC tab pills, marker bar | Tab / Shift+Tab, Esc | drc_locate_marker… |
| Move a whole selection, wires translated as drawn | drag / arrows on a selection | | drag_whole_selection… |
| Move an element's texts (reference, informations), show / hide an information | select one element, drag its text; Inspector "Textes affichés" | | move_element_label… |
| Branch a terminal onto the middle of a wire (junction, wire split) | Connect mode: terminal then wire | | branch_a_terminal… |
| Junction tidy-up (1 wire left: removed; 2 wires: merged back) | automatic on wire / element deletion | | (test_tools) |
| Junction appearance (filled, small, hollow, hidden) | Affichage > Jonctions | | branch_a_terminal… |

### Not in the web editor (and why)

- **Images, PDF pages, Bézier curves, polylines:** the XML is kept intact, but these items are not editable yet.
- **Summary and bill-of-materials tables drawn on a folio:** available as CSV and in the QET panel instead.
- **Groups of texts, depth (z-order):** little use outside QET's own editor.
- **Terminal-strip plan (drawn on a folio), bridges and levels:** the XML is kept intact.
- **Element editor, title-block template editor, JS scripting, EPLAN import:** these are separate tools in QET.
- **Windowed / tabbed view, command palette, repeat last command:** conveniences specific to the Qt application.
