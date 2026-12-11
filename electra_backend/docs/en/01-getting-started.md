# Getting started with EtapX Schematic

EtapX Schematic is a browser-based electrical schematic editor. Every change goes through a controlled pipeline: command → electrical model → design rule check (DRC) → revision. Everything is traced and can be undone from the **History**.

## Create a project

1. Click **New project** in the toolbar.
2. Enter the title and, if needed, the author, customer, plant (=), location (+) and project variables (one per line, `name=value`).
3. Pick the folio grid: Standard (17 × 8 cells), Compact (12 × 6), Wide (24 × 10) or Custom.
4. Click **Create**: the project opens with a first folio.

You can also ask the **AI assistant**: "Create a project "Pump station" with two 7.5 kW direct-on-line motor starters".

## Import an existing project

Click **Import** and pick a `.qet` project file. The original file is never modified: EtapX Schematic works on a copy. Use **Export** to get the modified file back.

## The explorer

The explorer lists projects and their folios.

- Click a project to open it, a folio to display it.
- **Double-click** a folio (or **F2** for the open folio) to rename it in place: Enter confirms, Esc cancels.
- A folio's **⋯** menu renames, moves, duplicates, clears or deletes it, and edits its title block.
- **+ New folio** adds a folio to the open project.
- Deleting a project moves it to the **Recycle bin**, where it can be restored (↺). A project's ✕ in the bin deletes it permanently; the 🗑 button on the Recycle bin row empties the whole bin at once (irreversible, after confirmation).

## Saving

There is no Save button: every accepted change creates a revision that is stored immediately. Major changes (deletions, bulk edits, assistant proposals) wait for your confirmation in a banner before they are applied.
