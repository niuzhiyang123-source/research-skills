"""Environment probe for the data-figure skill.

    python -B scripts/doctor.py [--input /input] [--output /app/output]

Prints JSON and never raises: a missing optional dependency is reported, not fatal.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from figkit import iter_files, rel  # noqa: E402
from render import available_fonts, CJK_FONTS  # noqa: E402

REQUIRED = ("matplotlib", "numpy")
OPTIONAL = ("openpyxl", "PIL", "pypdf", "fontTools", "xlrd", "odf")


def probe(input_root: str = "/input", output_root: str = "/app/output") -> Dict[str, Any]:
    modules: Dict[str, Any] = {}
    for name in REQUIRED + OPTIONAL:
        try:
            module = __import__(name)
            modules[name] = getattr(module, "__version__", "ok")
        except Exception as exc:
            modules[name] = "missing (%s)" % type(exc).__name__

    fonts = available_fonts()
    cjk = [f for f in CJK_FONTS if f in fonts]

    writable: Dict[str, bool] = {}
    for path in (output_root, os.path.join(os.path.dirname(output_root.rstrip("/\\")) or "/", "outputs")):
        try:
            os.makedirs(path, exist_ok=True)
            probe_file = os.path.join(path, ".write_probe")
            with open(probe_file, "w", encoding="utf-8") as fh:
                fh.write("ok")
            os.remove(probe_file)
            writable[path] = True
        except Exception:
            writable[path] = False

    inputs: List[str] = []
    if os.path.isdir(input_root):
        inputs = [rel(p, input_root) for p in iter_files(input_root)][:50]

    notes: List[str] = []
    if not cjk:
        notes.append("no CJK font detected; Chinese labels may render as boxes")
    if not any(writable.values()):
        notes.append("no writable output directory; pass --output to a writable path")
    missing_required = [n for n in REQUIRED if str(modules.get(n, "")).startswith("missing")]
    if missing_required:
        notes.append("missing required module(s): %s" % ", ".join(missing_required))
    if not inputs:
        notes.append("no input file found under %s" % input_root)

    return {
        "ready": not missing_required and any(writable.values()),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "modules": modules,
        "cjk_fonts": cjk,
        "cjk_available": bool(cjk),
        "writable": writable,
        "input_root": input_root,
        "input_files": inputs,
        "notes": notes,
    }


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="Probe the runtime for the data-figure skill.")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args(argv)
    report = probe(args.input, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
