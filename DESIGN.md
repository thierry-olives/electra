# EtapX — design system

What every module of EtapX looks and behaves like. Read before writing UI code.

- **Tokens**: `electra_backend/static/styles.css` (one block per theme: light, dark, etap, copper).
- **Components**: `electra_backend/static/components.css` (`x-*` classes + aliases of the module classes).
- New UI uses the `x-*` classes. A module's own classes (`ad-`, `mg-`, `tc-`, `mf-`, `eq-`, `lcx-`, `cat-`…) are kept for layout only; their buttons, fields, tables, tabs, stats, badges and messages are mapped onto the components by `components.css`.

## Principles

EtapX is a working tool (Impeccable "Operate" mode): the person came to get a job done.

1. **Familiar first.** Standard controls (buttons, selects, tables, tabs). No invented affordances.
2. **One accent.** The accent colour marks only the primary action of an area, the current selection and focus. Never decoration.
3. **Density with air.** 13 px text, 32 px controls, 8–12 px gaps; more space above a heading than below it.
4. **States are designed.** Every interactive element has hover, focus (visible), active, disabled; every list has an empty state that says what to do; every error says how to recover.
5. **Nothing saved field by field** in a sheet: changes wait for **Save** (sticky save bar, Ctrl+Enter, Esc cancels, leaving asks).
6. **Motion conveys state only**: 120–200 ms, ease-out; `prefers-reduced-motion` turns it off.
7. **Accessible**: contrast ≥ 4.5:1 for text, labels on every field, `aria-label` on icon buttons, `aria-live` for messages, keyboard reachable.

Refused (Impeccable "craft floor"): rows of "big number" cards as a page structure, eyebrow labels above headings, gradient text, glass as decoration, coloured `border-left` > 1 px on list items, emoji as icons, monospace as a "technical" costume (only for codes, IDs, fingerprints, measurements).

## Tokens

| Token | Role |
|---|---|
| `--ink` / `--ink-soft` | text / secondary text (≥ 4.5:1 on every surface) |
| `--bg` / `--panel` / `--panel-2` / `--hover` / `--field` | page ground / work surface / second layer (docks, table heads) / hover / inputs |
| `--line` / `--btn-hover-line` | hairlines / hovered border |
| `--accent` / `--accent-soft` | primary action, selection, focus / selected background |
| `--ok`, `--warn`, `--error` (+ `-bg`) | states only |
| `--x-radius-sm` 4 · `--x-radius` 6 · `--x-radius-lg` 8 | badges · controls · containers |
| `--x-h` 32 · `--x-h-sm` 26 | control heights |
| `--x-focus` | focus halo of fields |
| `--x-badge-radius` | 10 px (pill) by default, 4 px in the copper theme |

## Components

| Component | Class | Notes |
|---|---|---|
| Button | `x-btn` (+ `primary`, `danger`, `ghost`, `sm`) | one `primary` per area; icon buttons carry `aria-label` |
| Field | `x-field` wrapping a label text + input/select/textarea | 32 px, focus = accent border + halo |
| Table | `x-table-wrap` > `x-table` | uppercase 10.5 px heads on `--panel-2`, tabular numbers, `.num` right-aligned, hover row |
| Segmented control | `x-segmented` > `button` (+ `.on`) | the active segment is raised (panel + hairline), not filled |
| Stats | `x-stats` > items with `strong` + label | one strip with dividers, never a row of cards |
| Badge | `x-badge` (+ `ok`, `warn`, `err`, `accent`) | state words, not decoration |
| Message | `x-msg` (+ `ok`, `warn`, `err`, `info`) | inline, `aria-live="polite"` on its container |
| Empty state | `x-empty` with a `strong` line and the next step | teaches, never just "nothing here" |
| Save bar | `x-savebar` > status text, `x-spacer`, Cancel, Save | sticky at the bottom of a sheet |
| Select | `xselect.js` enhances `select[id$="-project"]`, `.cat-project select`, `select[data-x-select]` | the native `<select>` stays (value, change); the list is drawn with the theme (groups, project tree, filter when > 8 options, keyboard ↑ ↓ Home End Enter Esc) — the OS list ignores the theme |

## Themes

- **Clair**, **Sombre**, **Charte etap**: as before; the components follow their tokens.
- **Cuivre** (`data-theme="copper"`): graphite title bar, warm paper ground, white schematic sheet, copper accent (#A04A16). Signature: the selection is a **copper junction dot on a 1 px conductor** (side menus, selected table rows). System fonts (works offline); monospace for codes only. Selection, caret, scrollbars and focus are themed.

## Checklist before shipping a screen

- [ ] Works in the 4 themes; contrast checked.
- [ ] Hover / focus-visible / disabled / loading / empty / error states.
- [ ] Labels on fields, `aria-label` on icon buttons, messages in `aria-live`.
- [ ] `…` not `...`, dates and numbers with `Intl` (the UI language), no `transition: all`.
- [ ] No row of big-number cards, no coloured left bar > 1 px, no emoji icon.
