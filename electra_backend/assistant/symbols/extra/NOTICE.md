# Additional generator symbols

Each `.elmt` here is a symbol of the QElectroTech element library
(github.com/qelectrotech/qelectrotech-elements, same terms as
`../ELEMENTS.LICENSE`), rebuilt from Electra's web symbol catalog
(`static/symbols_catalog.json`: names, kind, terminals, drawing primitives)
with `qet_parser.element_editor.build_definition` -- the same path a symbol
dropped from the web palette takes. The type URI used in projects is the
upstream path (`library.Symbol.path`), so a symbol placed from the palette and
the same symbol placed by a recipe are one definition. Kept flat here (short
paths) on purpose.
