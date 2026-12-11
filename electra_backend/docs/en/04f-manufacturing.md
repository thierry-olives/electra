# EtapX Manufacturing

EtapX Manufacturing prepares the build of a project's cabinets: manufacturing bill of materials, wiring list, labels and manufacturing orders. All the data comes from the schematic (the latest revision of the project) and is grouped by **location (+)**, usually a cabinet. The module never changes the schematic: corrections are made in EtapX Schematic.

## Open EtapX Manufacturing

Click the product name in the title bar (**EtapX Schematic ▾**) and choose **EtapX Manufacturing**. The title bar and its menus stay; the toolbar and the editor give way to the manufacturing views.

- **Left column**: the **project**, the list of **views** and the **locations** (with their device and wire counts). Choosing a location filters every view; **All** shows them all.
- **Centre**: the chosen view, its totals at the top and the **Export CSV** button.
- **etap assistant** on the right, as in the other modules.

A device's location is its own, else its folio's (title block "location" field). Devices with no location are grouped under **(no location)**.

## Manufacturing bill of materials

One line per part and per location: quantity, manufacturer, reference, designation, supplier and the labels of the devices concerned.

- Quantities are summed (the device's "quantity" field, 1 by default). Auxiliary parts 1 to 4 of a device count as separate lines.
- Devices excluded from the BOM, folio reports and slave contacts are not counted.
- An orange dot marks a line **without a manufacturer reference**: it cannot be ordered as is. Fill in the reference in EtapX Schematic or pick a part in EtapX Catalog.

## Wiring list

Wire by wire: number, from (device:terminal), to, section, colour, cable and folio.

- **Ferrules**: for each end, the ferrule size from the section (e.g. `1.5 mm²`). When two wires land on the same terminal, the ferrule is a **twin** one (`2 x 1.5 mm²`). The ferrule count per size is shown at the top.
- **Length**: set a default length for the location (**Default length (m)** field). It applies to the wires that stay inside the location; the total wire length to cut is shown.
- A wire whose two ends are in two different locations is flagged **leaves the cabinet**: it goes through a terminal strip or a cable.
- Wires without a number or a section are counted at the top of the view: number them in EtapX Schematic (conductor auto-numbering) before starting the build.

## Labels

The markers to print, per location:

- **Wires**: one marker per end of a numbered wire (two per wire);
- **Terminals**: one marker per terminal of a strip (e.g. `XE:2`);
- **Devices**: one marker per device. The **Prefix with location** option gives `+CAB1-K1` instead of `K1`.

Tick the kinds you want. **Print** opens a label sheet; **Export CSV** gives one row per label (kind, location, text), the format label-printer software expects.

## Manufacturing orders

One manufacturing order (MO) per cabinet or location, numbered automatically (`OF-0001`, `OF-0002`…).

- **+ Manufacturing order**: choose the location, then fill in the title, assignee, due date and a comment.
- **Steps**: mechanical assembly, wiring, marking and test by default. Tick them as you go: the progress (%) updates.
- The **manufacturing operations** of the project's environment (EtapX Catalog › Operations, chosen in EtapX Admin) can be read with `GET /manufacturing/projects/{id}/operations`; they do not replace these steps yet.
- **Status**: to do, in progress or checked. Each status change is recorded in the order's history.
- An order's card shows what it covers: BOM lines, wires and labels of its location.
- **Schematic changed**: the order keeps the schematic revision it was made from. If the project changes afterwards, a badge says so. Review the changes, then click **Take the revision into account**; the badge goes away.
- **Delete** removes the order after confirmation. The schematic is not touched.

## AI assistant

The etap assistant reads the module's views: it can answer "how many twin ferrules for +CAB1?" or "which lines have no reference?". It explains and proposes; schematic corrections are made in EtapX Schematic and go through the revision history.
