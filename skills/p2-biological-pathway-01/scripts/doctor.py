"""Probe required rendering and source-reader dependencies.

    python scripts/doctor.py --input /input --output /app/output
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from schematic_core import iter_files, read_text  # noqa: E402


def probe(input_root: str, output_root: str) -> dict:
    modules = {}
    for name in ("matplotlib", "numpy", "PIL", "pypdf", "openpyxl", "networkx", "pymupdf", "jsonschema", "cairosvg"):
        try:
            module = __import__(name)
            modules[name] = getattr(module, "__version__", "available")
        except Exception as exc:
            modules[name] = "missing: %s" % type(exc).__name__
    writable = {}
    for path in (output_root, os.path.join(os.path.dirname(output_root.rstrip("/\\")), "outputs")):
        try:
            os.makedirs(path, exist_ok=True)
            marker = os.path.join(path, ".doctor_probe")
            Path(marker).write_text("ok", encoding="utf-8")
            os.remove(marker)
            writable[path] = True
        except Exception:
            writable[path] = False
    files = [os.path.relpath(p, input_root).replace("\\", "/") for p in iter_files(input_root)]
    required_missing = [name for name in ("matplotlib", "numpy") if str(modules[name]).startswith("missing")]
    notes = []
    if not files:
        notes.append("no input files discovered")
    for path in list(files):
        full = os.path.join(input_root, path)
        if Path(full).suffix.lower() in {".pdf", ".docx", ".xlsx", ".xlsm"}:
            text = read_text(full)
            if text.startswith("["):
                notes.append(text[:120])
    return {"ready": not required_missing and any(writable.values()), "python": sys.version.split()[0],
            "platform": platform.platform(), "modules": modules, "writable": writable,
            "input_root": input_root, "input_files": files, "notes": notes}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()
    result = probe(os.path.abspath(args.input), os.path.abspath(args.output))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
