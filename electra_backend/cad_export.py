"""Folio -> DWG, through a DXF -> DWG converter installed on the server.

DWG is AutoDesk's closed binary format: no free library writes it from
Python. Electra writes the folio as DXF itself (qet_parser.render_dxf,
dependency-free) and, for DWG, hands that DXF to a converter found on the
machine, in this order:

1. ODA File Converter (Open Design Alliance, free download; the reference
   DXF <-> DWG converter): ``ELECTRA_ODA_CONVERTER`` = path to
   ODAFileConverter(.exe), or found on the PATH / in its default install
   folders;
2. LibreDWG's ``dxf2dwg`` (GPL; DWG writing is still marked experimental
   upstream): ``ELECTRA_DXF2DWG`` or on the PATH.

Nothing is downloaded or installed by Electra. Without a converter the
DWG export answers a clear error (CONVERTER_MISSING) and the DXF export
stays available -- AutoCAD, BricsCAD, DraftSight, LibreCAD... open DXF
directly and can save it as DWG.

``ELECTRA_DWG_VERSION`` picks the DWG version written by ODA (default
ACAD2018; e.g. ACAD2013, ACAD2010, ACAD2007, ACAD2004, ACAD2000).
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import tempfile

ODA_VERSIONS = ("ACAD9", "ACAD10", "ACAD12", "ACAD13", "ACAD14", "ACAD2000", "ACAD2004", "ACAD2007", "ACAD2010",
                "ACAD2013", "ACAD2018")
TIMEOUT_S = 120


class ConverterMissing(RuntimeError):
    code = "CONVERTER_MISSING"


class ConversionFailed(RuntimeError):
    code = "CONVERSION_FAILED"


def _oda_path():
    env = os.environ.get("ELECTRA_ODA_CONVERTER")
    if env:
        return env if os.path.isfile(env) else None
    for name in ("ODAFileConverter", "ODAFileConverter.exe"):
        p = shutil.which(name)
        if p:
            return p
    patterns = [r"C:\Program Files\ODA\ODAFileConverter*\ODAFileConverter.exe",
                r"C:\Program Files (x86)\ODA\ODAFileConverter*\ODAFileConverter.exe",
                "/usr/bin/ODAFileConverter", "/opt/ODAFileConverter*/ODAFileConverter",
                "/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter"]
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]  # newest version folder
    return None


def _dxf2dwg_path():
    env = os.environ.get("ELECTRA_DXF2DWG")
    if env:
        return env if os.path.isfile(env) else None
    return shutil.which("dxf2dwg")


def converter_info() -> dict:
    """Which DWG converter is available (for the UI and the assistant)."""
    oda, lib = _oda_path(), _dxf2dwg_path()
    if oda:
        return {"available": True, "converter": "ODA File Converter", "path": oda}
    if lib:
        return {"available": True, "converter": "LibreDWG dxf2dwg", "path": lib}
    return {"available": False, "converter": None, "path": None,
            "hint": "Installez ODA File Converter (gratuit, opendesign.com) ou LibreDWG (dxf2dwg) sur le serveur, "
                    "ou indiquez son chemin dans ELECTRA_ODA_CONVERTER. Le DXF reste disponible et s'ouvre dans AutoCAD."}


def dxf_to_dwg(dxf_text: str, basename: str = "folio") -> bytes:
    """Convert a DXF drawing to DWG bytes with the available converter."""
    oda, lib = _oda_path(), _dxf2dwg_path()
    if not oda and not lib:
        raise ConverterMissing(converter_info()["hint"])
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in basename)[:60] or "folio"
    with tempfile.TemporaryDirectory(prefix="electra_dwg_") as tmp:
        src, dst = os.path.join(tmp, "in"), os.path.join(tmp, "out")
        os.makedirs(src)
        os.makedirs(dst)
        dxf = os.path.join(src, safe + ".dxf")
        with open(dxf, "w", encoding="ascii", errors="replace", newline="\r\n") as f:
            f.write(dxf_text)
        if oda:
            version = os.environ.get("ELECTRA_DWG_VERSION", "ACAD2018")
            if version not in ODA_VERSIONS:
                version = "ACAD2018"
            # ODAFileConverter <in dir> <out dir> <version> <DWG|DXF> <recurse 0|1> <audit 0|1> [filter]
            cmd = [oda, src, dst, version, "DWG", "0", "1", "*.DXF"]
        else:
            cmd = [lib, "-y", "-o", os.path.join(dst, safe + ".dwg"), dxf]
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT_S, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ConversionFailed(f"the DWG converter did not run: {exc}") from exc
        out = [os.path.join(dst, n) for n in os.listdir(dst) if n.lower().endswith(".dwg")]
        if not out or os.path.getsize(out[0]) == 0:
            msg = (res.stderr or res.stdout or b"").decode("utf-8", "replace").strip()[:400]
            raise ConversionFailed(f"the DWG converter produced no file{': ' + msg if msg else ''}")
        with open(out[0], "rb") as f:
            return f.read()
