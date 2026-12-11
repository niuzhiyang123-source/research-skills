"""Shared source-bound schematic engine for scientific diagrams.

It deliberately separates content from rendering: tasks supply a plan with
scientific entities and relations; this module validates, lays out, exports and
verifies the result. Rendered assets use fixed semantic hex colors adapted from
the project academic-figure-skill palette; no source material is embedded here.
"""

from __future__ import annotations

import hashlib
import html
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

PALETTE = {
    "base": "#2166AC",
    "process": "#1B7837",
    "attention": "#F1A340",
    "result": "#762A83",
    "critical": "#B2182B",
    "muted": "#666666",
    "light": "#F7F7F7",
    "ink": "#222222",
    "line": "#999999",
    "input": "#2166AC",
    "output": "#1B7837",
    "stage": "#F1A340",
    "condition": "#762A83",
    "entity": "#2166AC",
    "compound": "#F1A340",
    "measurement": "#1B7837",
    "gene": "#762A83",
    "protein": "#2166AC",
    "complex": "#762A83",
    "cell": "#666666",
    "receptor": "#B2182B",
    "device": "#2166AC",
    "step": "#1B7837",
    "material": "#F1A340",
}
LIGHT = {
    key: "#F7FBFF" for key in PALETTE
}
LIGHT.update({"process": "#F0F7EE", "result": "#F5EFF8", "critical": "#FCF0F0",
              "attention": "#FEF8EF", "condition": "#F5EFF8"})
KINDS = {"process", "decision", "entity", "input", "output", "stage", "group", "condition",
         "gene", "protein", "complex", "cell", "receptor", "rna", "compound", "device", "step", "material"}
RELATIONS = {"sequence", "feedback", "activation", "inhibition", "contains", "parallel",
             "measures", "input", "output", "association", "conversion", "promotes",
             "binding", "phosphorylation", "ubiquitination", "translocation",
             "material_flow", "energy_flow", "information_flow", "assembly"}
ARROW_RELATIONS = {"sequence", "feedback", "activation", "measures", "input", "output",
                   "conversion", "promotes", "phosphorylation", "ubiquitination", "translocation",
                   "material_flow", "energy_flow", "information_flow", "assembly"}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def deep_find(obj: Any, keys: Sequence[str]) -> Any:
    wanted = {k.lower() for k in keys}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in wanted:
                return v
        for v in obj.values():
            found = deep_find(v, keys)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = deep_find(v, keys)
            if found is not None:
                return found
    return None


def load_case(input_root: str) -> Dict[str, Any]:
    path = os.path.join(input_root, "case.json")
    data: Any = {}
    if os.path.isfile(path):
        raw = Path(path).read_text(encoding="utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            data = {"_parse_error": str(exc)}
    case_id = deep_find(data, ["case_id", "caseId", "id"])
    contract = deep_find(data, ["output_contract", "outputContract", "outputs"])
    constraints = deep_find(data, ["constraints", "export_constraints", "render_constraints"])
    return {
        "case": data,
        "case_id": str(case_id or Path(input_root).name),
        "contract": contract if isinstance(contract, (dict, list)) else None,
        "constraints": constraints,
    }


def contract_field_names(contract: Any) -> List[str]:
    if isinstance(contract, dict):
        return list(contract)
    if isinstance(contract, list):
        result = []
        for value in contract:
            if isinstance(value, str):
                result.append(value)
            elif isinstance(value, dict):
                for key in ("name", "key", "field", "id"):
                    if key in value:
                        result.append(str(value[key]))
                        break
        return result
    return []


def build_result(case_id, contract, ctx):
    from pathway_io import build_result as checked_result
    return checked_result(case_id, contract, ctx)


def write_json(path: str, data: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def artifact(path: str, role: str, output_root: Optional[str] = None) -> Dict[str, Any]:
    relative = path
    if output_root:
        try:
            candidate = os.path.relpath(path, output_root).replace("\\", "/")
            if not candidate.startswith(".."):
                relative = candidate
        except ValueError:
            pass
    return {"path": relative, "abs_path": path, "role": role,
            "format": Path(path).suffix.lstrip(".").lower(),
            "bytes": os.path.getsize(path) if os.path.isfile(path) else 0,
            "sha256": sha256_file(path) if os.path.isfile(path) else None}


def source_locator(path: str, input_root: str, quote: str = "", start: Optional[int] = None) -> Dict[str, Any]:
    return {"path": os.path.relpath(path, input_root).replace("\\", "/"),
            "quote": quote[:160], "char_start": start, "sha256": sha256_file(path)}


def has_cjk(text: str) -> bool:
    return any("\u3400" <= ch <= "\u9fff" for ch in text or "")


def normalize_id(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_]+", "_", value.strip()).strip("_")
    return value or "item"


def iter_files(root: str, suffixes: Optional[set] = None) -> List[str]:
    result = []
    if not os.path.isdir(root):
        return result
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted([d for d in dirs if not d.startswith(".") and d not in {"__pycache__", "node_modules"}])
        for name in sorted(files):
            if name.startswith("."):
                continue
            path = os.path.join(dirpath, name)
            if suffixes is None or Path(name).suffix.lower() in suffixes:
                result.append(path)
    return result


def read_text(path: str) -> str:
    """Read a real source file; PDF/Office text is extracted, never guessed."""
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
            return "\n".join((page.extract_text() or "") for page in PdfReader(path).pages)
        except Exception as exc:
            return "[PDF text extraction failed: %s]" % exc
    if suffix == ".docx":
        try:
            import zipfile
            import xml.etree.ElementTree as ET
            with zipfile.ZipFile(path) as archive:
                root = ET.fromstring(archive.read("word/document.xml"))
            paragraphs = []
            for para in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
                paragraphs.append("".join(node.text or "" for node in para.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")))
            return "\n".join(paragraphs)
        except Exception as exc:
            return "[DOCX text extraction failed: %s]" % exc
    if suffix in {".xlsx", ".xlsm"}:
        try:
            from openpyxl import load_workbook
            workbook = load_workbook(path, read_only=True, data_only=True)
            lines = []
            for sheet in workbook.worksheets:
                lines.append("[%s]" % sheet.title)
                for row in sheet.iter_rows(values_only=True):
                    lines.append("\t".join("" if value is None else str(value) for value in row))
            return "\n".join(lines)
        except Exception as exc:
            return "[XLSX extraction failed: %s]" % exc
    return Path(path).read_text(encoding="utf-8", errors="replace")


def configure_matplotlib(texts: Sequence[str] = ()) -> Dict[str, Any]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import fontManager, FontProperties
    candidates = ["Microsoft YaHei", "SimHei", "Noto Sans SC", "Noto Sans CJK SC",
                  "Source Han Sans SC", "WenQuanYi Zen Hei", "PingFang SC", "Arial", "Liberation Sans"]
    available = {f.name for f in fontManager.ttflist}
    selected = "DejaVu Sans"
    if any(has_cjk(t) for t in texts):
        for name in candidates:
            if name in available:
                selected = name
                break
    else:
        for name in ["Arial", "Liberation Sans", *candidates]:
            if name in available:
                selected = name
                break
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": [selected, "DejaVu Sans"],
                         "axes.unicode_minus": False, "pdf.fonttype": 42, "svg.fonttype": "none",
                         "savefig.facecolor": "white", "figure.facecolor": "white"})
    return {"font": selected, "missing_cjk": any(has_cjk(t) for t in texts) and selected in {"Arial", "Liberation Sans", "DejaVu Sans"}}


def hex_luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    channels = []
    for i in (0, 2, 4):
        channel = int(value[i:i + 2], 16) / 255
        channels.append(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@dataclass
class Entity:
    id: str
    label: str
    kind: str = "process"
    source: Dict[str, Any] = field(default_factory=dict)
    stage: Optional[str] = None
    detail: str = ""
    role: str = ""
    step_no: Optional[str] = None
    width: float = 30.0
    height: float = 18.0


@dataclass
class Relation:
    source: str
    target: str
    relation: str = "sequence"
    label: str = ""
    evidence: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Layout:
    width: float = 180.0
    height: float = 110.0
    orientation: str = "horizontal"


from functools import lru_cache


@lru_cache(maxsize=2048)
def _text_extent_px(text: str, font_size: float, font: str) -> Tuple[float, float]:
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(8, 3), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    text_obj = ax.text(0.5, 0.5, text, fontfamily=font, fontsize=font_size)
    fig.canvas.draw()
    bbox = text_obj.get_window_extent(fig.canvas.get_renderer())
    plt.close(fig)
    # Pixels at 100 dpi -> millimetres on the final page.
    return bbox.width / 100 * 25.4, bbox.height / 100 * 25.4


def text_lines(label: str, width_mm: float, font_size: float, font: str) -> List[str]:
    if not label:
        return [""]
    # Character-boundary wrap based on rendered width; handles long identifiers.
    lines: List[str] = []
    for raw_line in str(label).replace("\r", "").split("\n"):
        if not raw_line:
            lines.append("")
            continue
        remaining = raw_line.strip()
        while remaining:
            if len(lines) >= 6:
                break
            best = 1
            for count in range(1, len(remaining) + 1):
                candidate = remaining[:count]
                width, _ = _text_extent_px(candidate, font_size, font)
                if width <= width_mm:
                    best = count
                else:
                    break
            lines.append(remaining[:best])
            remaining = remaining[best:]
        if len(lines) >= 6:
            lines[-1] += "…"
    return lines or [""]


def validate_plan(plan: Dict[str, Any], require_sources: bool = False) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    entities = plan.get("entities") or plan.get("nodes") or []
    relations = plan.get("relations") or plan.get("edges") or []
    ids: List[str] = []
    for i, entity in enumerate(entities):
        entity_id = str(entity.get("id", "")).strip()
        label = str(entity.get("label", "")).strip()
        if not entity_id:
            issues.append({"type": "entity_id", "index": i, "message": "empty entity id"})
        if not label:
            issues.append({"type": "entity_label", "entity_id": entity_id, "message": "missing label"})
        if entity.get("kind", "process") not in KINDS:
            warnings.append({"type": "entity_kind", "entity_id": entity_id, "message": "unknown kind, rendered as process"})
        if require_sources and not entity.get("source"):
            warnings.append({"type": "entity_source", "entity_id": entity_id, "message": "no source locator"})
        if entity_id:
            ids.append(entity_id)
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        issues.append({"type": "duplicate_ids", "ids": duplicates})
    for i, relation in enumerate(relations):
        rel_type = relation.get("relation", "sequence")
        if rel_type not in RELATIONS:
            issues.append({"type": "relation_type", "index": i, "relation": rel_type})
        for key in ("source", "target"):
            if relation.get(key) not in ids:
                issues.append({"type": "relation_endpoint", "index": i, "key": key, "id": relation.get(key)})
        if require_sources and not relation.get("evidence"):
            warnings.append({"type": "relation_source", "index": i, "message": "no evidence locator"})
    if len(entities) == 0:
        issues.append({"type": "no_entities", "message": "no scientific entity specified"})
    if len(entities) > 40:
        warnings.append({"type": "density", "message": "many entities; review readability at final size"})
    return {"valid": not issues, "issues": issues, "warnings": warnings,
            "entity_count": len(entities), "relation_count": len(relations), "ids": ids}


def render_svg(plan, output_dir, figure_id='fig1'):
    from pathway_render import render
    return render(plan, output_dir, figure_id)


def check_sources(plan, input_root=None):
    from pathway_io import check_sources as checked_sources
    return checked_sources(plan, input_root)


def check_exports(rendered, plan):
    from pathway_render import check_exports as checked_exports
    return checked_exports(rendered, plan)
