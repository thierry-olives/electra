# Engineering features

## Design rule check (DRC)

The **DRC** button checks the project. Findings are listed in the DRC tab, with one pill per element concerned (for example `F2 · B3`, or `F1 · wire 102`).

- Clicking a finding or a pill opens the right folio, zooms on the element, selects it and circles it with a **marker** coloured by severity (red: error, orange: warning, blue: info) and the defect name; a wire is highlighted.
- The bar at the top of the schematic ("Defect 2 / 4") goes to the **previous / next** defect (‹ ›, or **Tab / Shift+Tab**, across folios too) and offers **Fix**. **Esc** or a click elsewhere closes the marker.
- **Fix** applies the suggested fix when it is deterministic.
- In the explorer, a badge on each folio gives its number of defects (red when there are errors); click it to go to the first one.

Checked rules include: unconnected terminal, duplicate designation, element without a manufacturer reference, unresolved conductor end, slave without a master or with several masters, unlinked folio report, inconsistent potential numbering, element outside the grid.

Only errors **introduced by a change** block it. You can still approve it with a justification (a traced override).

## Bill of materials and exports

- **BOM**: parts grouped by manufacturer and reference.
- **CSV exports** (`;` separator): grouped BOM, element list, wiring list, terminal strips, conductor numbers, folio summary, references.
- **Export**: downloads the project as `.qet`.
- **SVG render**: faithful rendering of the current folio.
- **CAD export** (DWG / DXF): exports the displayed folio for AutoCAD. **DXF** (R12) is always available: each symbol becomes a block inserted in place (with its rotation), one layer per kind of object (CADRE, CARTOUCHE, SYMBOLES, TEXTES_ELEMENTS, CONDUCTEURS, NUMEROS_FILS, REFERENCES_CROISEES, ANNOTATIONS), 1 DXF unit = 1 drawing unit. **DWG** is produced from that DXF by a converter installed on the server: *ODA File Converter* (free, Open Design Alliance) or LibreDWG's *dxf2dwg*; path set by `ELECTRA_ODA_CONVERTER` / `ELECTRA_DXF2DWG`, version by `ELECTRA_DWG_VERSION` (ACAD2018 by default). Without a converter the DXF is offered instead (AutoCAD opens it and can save it as DWG). Symbol fills are not exported (outlines only).
- **Print / PDF**: all folios, through the browser's print dialog.

## Advanced features tab

The last tab of the right panel groups:

- **Cross-references**: master / slave links (coil and contacts) with their position.
- **Folio reports**: links between "next" and "previous" report arrows.
- **Wiring**: from/to list of every wire.
- **Terminal strips**: terminals of each strip and the connections on each side; renumbering.
- **Potentials**: sets of wires at the same potential and the consistency of their number.
- **Search / replace**: references, functions, wire numbers; replacing is done in one revision.
- **Numbering**: automatic numbering of elements (formula `%prefix%sequ_1` by default) and conductors (one number per potential), with a preview.

## History and undo

- **↶ / ↷** or **Ctrl+Z / Ctrl+Y**: undo / redo.
- **History**: list of revisions; "Revert to this revision" restores an earlier state (the revert is itself a revision).

## Changes awaiting approval

Major changes (deleting an element or a folio, cleaning the project, bulk edits of more than 10 items, assistant proposals) show a banner: **Confirm** applies them, otherwise they stay pending.

## Cross-references

Under each master (coil, protection, commutator) linked to contacts, the **cross** (NO contacts left, NC right) or the **contact comb** shows each contact's position; under each contact, its master's position, e.g. `(1-B2)`. Click a position to go to the element. Settings (cross / contacts, bottom of the folio / under the element, offset, `%f-%l%c` formats, power contacts, prefixes): **⚙ Project properties → Cross-references**.

## Single-line ↔ multi-line navigation

The distribution diagram (single-line) and the multi-line folios are linked by **designation**: Q2 on one and Q2 on the other are the same device.

- **⇄ badge** on every element present on both diagrams: click it to go there (on several folios, a small menu lets you pick). Orange badge: characteristics differ (designation, manufacturer…); dashed "?" badge: missing from the other diagram. To hide or show the badges: **Display preferences › ⇄ single-line / multi-line badges**, or **Shift+U** (remembered).
- **U key**: the selected element → its counterpart; nothing selected → the folio of the other kind sharing the most designations with the open folio.
- **← Back** (bottom-left of the folio) or **Alt+←**: back where you came from, same view.
- The element arrived at is selected, centred and highlighted with a halo.
- **EtapX Schematic › Single-line ↔ Multi-line** tab: table of every designation with its position on each diagram (clickable) and its status (linked, differences, missing).
- In the Inspector, the "On the multi-line / distribution diagram" section leads to the same place.

## Synoptics

Explorer › **+ Synoptic…** (under the open project's folios):

- **Architecture synoptic**: one block per location "+" (cabinet, desk, field…), from each element's *Location* information or else its folio's. Each block shows its element count, main designations, terminal strips and folios.
- **Functional synoptic**: the same per function / installation "=" (*Installation* information).
- The **links** between blocks are the potentials joining elements of two blocks (wires, junctions and folio reports followed), with the conductor count, cables and sections.
- The synoptic is drawn on its own folio (*Synoptic* tag) as texts and shapes: no element and no wire are added, so the BOM, wiring lists and DRC are unchanged. After changing the schematic: folio ⋯ › **Redraw the synoptic**.
- **Movable blocks**: drag a block to place it (10 grid); the links are re-routed automatically (side to side when the blocks are next to each other, top / bottom when one is above the other, through a lane under the row when they are aligned). The layout is kept when the synoptic is redrawn; folio ⋯ › **Rearrange the blocks** puts everything back on one row.
- Clicking a block opens the folio of its elements (or offers a choice when they are on several folios) with them selected; "← Back" or Alt+← returns to the synoptic.
- **Distribution synoptic** (single-line, main board → sub-boards): described to the AI assistant (the menu pre-fills a sample request). A feeder whose load is a sub-board with its own feeders gets its own distribution folio, fed through a pair of linked folio reports (3 levels at most). Designations not given inside a sub-board are prefixed by its own (TD1-Q0, TD1-Q1, TD1-KM2…).

## EtapX Catalog: function catalog

The **EtapX Catalog** module (product name in the title bar › EtapX Catalog) is the function library, shared by every project: about 80 IEC standard functions (21 of them with a generated, configurable schematic), your variants and schematics saved from a selection, and 43 EtapX Catalog examples; each function is shown in a preview, then inserted into the project as one revision. See the [EtapX Catalog](04b-catalog) page. The IEC 81346 functional tree is in the **EtapX Data Warehouse** module ([EtapX Data Warehouse](04c-data-warehouse)).
