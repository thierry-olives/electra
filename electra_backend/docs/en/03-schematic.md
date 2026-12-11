# Drawing a schematic

## Place a symbol

1. Search the **Symbol palette** (for example "circuit breaker", "contactor", "three-phase motor"). Search works in every language.
2. Click the tile, enter the designation (for example `KM1`) and confirm.
3. The symbol stays attached to the mouse (preview on the grid): click on the folio to drop it. **Space** (or R) rotates it before dropping, **Shift+click** drops it and keeps placing with the next designation (KM1, KM2…), **Esc** cancels.

The palette holds more than 1,500 real symbols (IEC 60617 and generic) with their real terminals.

## Select, move, rotate

- **Click** selects an element or a wire. **Shift / Ctrl + click** adds to or removes from the selection. **Drag on empty space**: box selection. **Ctrl+A**: select all. **Esc**: deselect.
- **Drag** an element to move it, snapped to the 10 px grid; a selected group moves together. Wires whose two ends belong to the group are translated as drawn; a wire with only one moving end is re-routed. **Arrow keys** move too (Shift = 50 px).
- **Space** rotates by 90°.
- **Ctrl+D** duplicates with the next designation (K1 → K2). **Ctrl+C / Ctrl+X / Ctrl+V** copy, cut and paste, also between folios and projects.
- **Del** deletes the selection (undoable).

## Connect terminals

**Connect** mode: click a first terminal, then a second one. A green terminal is connected, a red one is free.

### Auto-connect

Turn on the **Auto-connect** button (next to Connect):

- in Connect mode, **one click** on a free terminal links it to the aligned free terminal facing it (same vertical or horizontal line). If there is none, the usual two-click connection starts;
- when you move or add a symbol, its free terminals are linked automatically to aligned facing terminals up to 300 units away.

Each automatic connection goes through the same checks as a manual one and can be undone.

### Branch a terminal onto the middle of a wire

In **Connect** mode, click the terminal, then click right on the wire (or the wire first, then the terminal). A **junction** (black dot) is placed on the wire, snapped to the grid or in line with the terminal; the wire is split in two, keeping its path, number and properties; the terminal is wired to the junction. The three wires share one potential. It is a single, undoable change.

How junctions look is set in **Display → Junctions**: filled dot (default), small dot, hollow circle, or hidden. This only changes the on-screen display: the junction and the potential stay in the project.

### Delete a wire

Click the wire then **Del**, or use the Inspector button.

A junction that no longer branches anything is tidied automatically: left with one wire, it is removed with that wire; left with two, they are merged back into one wire (path and number kept). This also applies when you delete an element or a selection.

## Move an element's reference and texts

Select **one** element: its texts (reference, and any displayed information) get a dashed frame. **Drag a text** to move it; the element stays put. In the Inspector, **Displayed texts** lets you change a text's size, hide it, **show another information** (function, location, comment, manufacturer reference…) or a free text (`%{function}` follows an information), and **reset**. Positions are saved in the project file (dynamic texts) and follow duplication and copy/paste.

## Texts and shapes

**Text** mode: click on the folio to place a text. **Shape** menu: line, rectangle or ellipse, drawn by click-and-drag.

## Zoom and navigation

Buttons − / + / Fit / Content / 1:1, or **Ctrl + wheel**. Pan: wheel, middle button or **Alt + drag**. The ▦ button shows or hides the cell boundaries. The indicator at the bottom right shows the cell (for example `B3`) and the coordinates under the pointer.

## Title block

Double-click the title block at the bottom of the folio (or ▦ in the explorer) to edit title, author, date, revision index, plant, location, folio number and custom fields.

## Edit, create and delete a symbol

- Select an element, then **✎ Edit symbol** in the Inspector: the symbol editor opens. Tools: select, line, rectangle, ellipse, arc, polygon (double-click to finish), text, dynamic text (reference, function…), terminal (R rotates it). Wheel zoom, Alt+drag to pan, Ctrl+Z / Ctrl+Y, Del.
- **Editor window**: resize it by its edges and corners, move it by its title bar; ⤢ (or double-click the title bar) maximizes it. Size and position are remembered.
- **Grid** (▦ Grid button): show / hide (G), lines or dots, grid step, a major line every N steps; **snapping** (M) to the grid step or to a chosen step (0.5 to 10). *Terminals on the folio grid (10)* keeps terminals on multiples of 10 so wires connect to them on the schematic. Arrow keys move the selected part by one step (Shift: ×10). Settings are remembered.
- On the right: name (fr / en), type (simple, master, slave, terminal, report…) and its characteristics, properties of the selected part (coordinates, line style, filling, colour, terminal orientation and name).
- **Save** updates every element using the symbol; their wires stay on the kept terminals. Removing a wired terminal asks for confirmation.
- **Save as…** makes a copy (and can give it to the selected element).
- In the palette, **Project symbols**: + New symbol, ＋ place, ✎ edit, 🗑 delete (only when unused).

## Wire properties

Select a wire: the Inspector shows the wire properties — number, function, voltage / protocol, colour and section, cable, bus, formula, freeze number; text (show, one text per potential, size, colour, rotation); look (single / multi-line, colour, thickness, dashed or dash-dot, bicolour). Drag the number of a selected wire to move it.

A wire joining two terminals of the same element without leaving its outline (a short) is refused.
