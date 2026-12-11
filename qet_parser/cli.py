"""python -m qet_parser.cli <file.qet> [--bom] [--unconnected] [--export out.qet]

Manual smoke-testing tool, per the Agent 3 design notes.
"""

from __future__ import annotations

import argparse
import sys

from .exporter import write_file
from .model import QetParseError
from .parser import parse_file


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="qet_parser")
    ap.add_argument("file", help="path to a .qet project file")
    ap.add_argument("--bom", action="store_true", help="print the bill of materials")
    ap.add_argument(
        "--unconnected", action="store_true", help="list unconnected terminals"
    )
    ap.add_argument("--export", metavar="OUT.qet", help="re-export the parsed project")
    args = ap.parse_args(argv)

    try:
        project = parse_file(args.file)
    except QetParseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    info = project.get_project()
    print(
        f"{info['title']} (v{info['version']}): "
        f"{info['diagram_count']} diagram(s), {info['device_count']} device(s), "
        f"{info['conductor_count']} conductor(s), {info['terminal_count']} terminal(s)"
    )

    if args.bom:
        print("\n-- BOM --")
        for row in project.get_bom():
            print(f"  {row['group']:20s} x{row['quantity']}")

    if args.unconnected:
        print("\n-- unconnected terminals --")
        for t in project.find_unconnected_terminals():
            print(f"  device={t.device_id} terminal={t.id} ({t.name}/{t.number})")

    if args.export:
        write_file(project, args.export)
        print(f"\nexported -> {args.export}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
