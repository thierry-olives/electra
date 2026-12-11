# The interface

## Modules: EtapX Schematic and EtapX Catalog

The product name in the title bar (**EtapX Schematic ▾**) is a module switcher. A click opens the module menu:

- **EtapX Manage**: project management — dashboard of every project, project creation and import, project sheet, versions, tasks, milestones, deliverables and change history (see [EtapX Manage](04e-manage)).
- **EtapX Schematic**: the schematic editor (toolbar, folios, symbols, wiring).
- **EtapX Catalog**: the function library (IEC standard functions, your functions, EtapX Catalog examples). The toolbar and the editor give way to the catalog (see [EtapX Catalog](04b-catalog)).
- **EtapX Model**: the projects' data, starting with the IEC 81346 functional tree. The title bar and its menus stay; the toolbar and the editor give way to the data views (see [EtapX Model](04c-data-warehouse)).
- **EtapX 3DInsight**: analysis and understanding of a 3D layout, AI-assisted — 3D layout analysis and automatic identification of industrial equipment. It imports 3D models in GLB format and shows them in 3D with their tree; automatic identification is not available yet (see [EtapX 3DInsight](04d-3dinsight)).
- **EtapX Manufacturing**: cabinet build preparation — manufacturing bill of materials, wiring list (ferrules, lengths), labels and manufacturing orders, per location (+). Read from the schematic, never changing it (see [EtapX Manufacturing](04f-manufacturing)).
- **EtapX Admin**: the organisation's settings — customer environments, users and roles, where projects are filed, referentials, AI assistant, audit log (see [EtapX Admin](04j-admin)).

The module used last is reopened at the next start (stored in this browser).

When you arrive in EtapX Schematic from another module (for instance **Open in EtapX Schematic** in EtapX Manage), a **‹ module name** button appears right of the switcher: it takes you back to that module, where you left it.

## Toolbar

The toolbar holds the main commands: New project, Import, Undo / Redo, editing modes (Select, Symbol, Connect, Auto-connect, Text, Shape), zoom, DRC, Bill of materials, History, exports and printing.

The **Documentation** button opens this documentation. The **Settings** gear in the title bar opens the preferences. The **Annotations** button (speech bubble) opens the annotations of the current project, in every module (see [Annotations](04h-annotations)).

The **bell** opens the notifications (the application's messages of the session; warnings and errors light the counter). Like the Annotations panel, it is a floating window: drag its header to move it, pull the bottom-right corner to resize it, double-click the header to put it back under the bell. It stays open while you work; × or Esc closes it. Position and size are kept by the browser.

## Display preferences (theme, language)

To change the theme, the language or the toolbar display mode, click the **Settings** gear in the title bar. It is available in EtapX Schematic and in EtapX Catalog:

- **Toolbar display**: Text, Icons + text, or Icons only. In icon mode every button keeps a tooltip. (EtapX Schematic only.)
- **Theme**: Light, Dark, or etap brand (black background, charcoal cards, etap-red accents, columns separated by a thin red rule).
- **Language**: French, English, German, Spanish, Italian, Japanese, Chinese (each with its flag). Symbol names in the palette and the catalog texts follow the language.
- **Reset panel layout**: restores the default panels and column widths. (EtapX Schematic only.)

These preferences are saved in your browser.

## Dockable panels

The **Explorer**, **Symbol palette** and **Folio components** are panels:

- **Move**: drag the panel header. It follows the pointer and can be dropped in the left column, in a **second left column** (a dashed strip appears while dragging), in the right column, or anywhere on screen to make it a floating window.
- **Reorder**: drop a panel back in its column; a coloured line shows where it will be inserted.
- **Dock / float**: double-click the header or use the ⧉ button.
- **Collapse**: ▾ button.
- A floating window is resized from its bottom-right corner.

## Resizable columns

Drag the border between a column and the schematic to change its width; double-click it for the default width. The AI assistant tab keeps its own width.

## Right panel

Tabs: **AI assistant**, **Inspector** (properties of the selected element or wire), **DRC**, **BOM**, **History** and the last tab, the **advanced features** tab ( cross-references, wiring, terminal strips, potentials, title block, search, numbering).
