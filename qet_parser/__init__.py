"""qet_parser — .qet <-> Electra electrical domain model.

Schema validated against real QElectroTech project files from the
upstream repository (github.com/qelectrotech/qelectrotech-source-mirror,
examples/*.qet), not just reconstructed from memory. See
xml_schema.py for the provenance note on each tag/attribute.
"""

from .model import (
    Project,
    Diagram,
    Device,
    Terminal,
    Conductor,
    QetParseError,
)

__all__ = [
    "Project",
    "Diagram",
    "Device",
    "Terminal",
    "Conductor",
    "QetParseError",
]
