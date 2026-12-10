"""Actual material extraction helpers: no fixed-paper labels or invented data.

    python -B scripts/materials.py --input /input --output /app/work/material_index.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slide_core import iter_files, sha256, write_json  # noqa


def read_file(path: str) -> List[Dict[str, Any]]:
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        return [{"page": idx, "locator": "PDF page %d" % idx, "text": page.extract_text() or ""}
                for idx, page in enumerate(PdfReader(path).pages, 1)]
    if suffix == ".docx":
        with zipfile.ZipFile(path) as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
        paras = []
        for paragraph in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
            paras.append("".join(node.text or "" for node in paragraph.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")))
        return [{"page": None, "locator": "DOCX paragraphs", "text": "\n".join(paras)}]
    if suffix == ".pptx":
        from pptx import Presentation
        pages = []
        for i, slide in enumerate(Presentation(path).slides, 1):
            lines = [shape.text for shape in slide.shapes if hasattr(shape, "text") and shape.text]
            pages.append({"page": i, "locator": "PPTX slide %d" % i, "text": "\n".join(lines)})
        return pages
    if suffix in {".md", ".txt", ".tex", ".json", ".csv", ".tsv"}:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        return [{"page": None, "locator": "line %d" % idx, "text": line}
                for idx, line in enumerate(text.splitlines(), 1) if line.strip()]
    return []


def index_material(root: str) -> Dict[str, Any]:
    records, warnings = [], []
    files = [p for p in iter_files(root) if Path(p).name not in {"case.json", "task.md", "task.txt", "deck_plan.json"}]
    for path in files:
        if Path(path).suffix.lower() in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".svg"}:
            records.append({"source_id": "src_%03d" % (len(records) + 1), "path": path,
                            "relative_path": os.path.relpath(path, root).replace("\\", "/"), "type": "figure_asset",
                            "locator": Path(path).name, "text": "", "sha256": sha256(path)})
            continue
        try:
            pages = read_file(path)
        except Exception as exc:
            warnings.append({"path": path, "error": str(exc)})
            continue
        for page_idx, section in enumerate(pages, 1):
            text = section["text"]
            unreadable = bool(text) and text.count("�") / len(text) > 0.12
            if unreadable:
                warnings.append({"path": path, "page": section.get("page"), "issue": "text largely unreadable"})
            matches = re.findall(r"(?:Fig(?:ure)?|表|图|Table)\s*[A-Z]?\d+[a-zA-Z]?", text)
            records.append({"source_id": "src_%03d" % (len(records) + 1), "path": path,
                            "relative_path": os.path.relpath(path, root).replace("\\", "/"),
                            "type": "text", "page": section.get("page"), "locator": section["locator"],
                            "text": text[:8000], "text_chars": len(text), "mentions": sorted(set(matches)),
                            "readability": "unreadable" if unreadable else ("text" if text.strip() else "empty"),
                            "sha256": sha256(path)})
    return {"root": root, "source_count": len(records), "sources": records, "warnings": warnings,
            "task_text": (Path(root, "task.md").read_text(encoding="utf-8", errors="replace") if Path(root, "task.md").is_file() else "")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = index_material(os.path.abspath(args.input))
    write_json(args.output, result)
    print(json.dumps({"output": args.output, "source_count": result["source_count"], "warnings": result["warnings"]}, ensure_ascii=False))
    return 0 if not result["warnings"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
