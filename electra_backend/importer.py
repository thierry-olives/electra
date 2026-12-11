from qet_parser.parser import parse_file

from .store import Store


def import_qet_file(store: Store, path: str, title: str = None) -> str:
    """Parse a .qet file (via qet_parser, already validated against real
    QElectroTech files) and seed it as revision 0 of a new project."""
    project = parse_file(path)
    return store.create_project(title or project.title, project)
