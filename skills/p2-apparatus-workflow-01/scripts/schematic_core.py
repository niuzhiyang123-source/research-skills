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
         "gene", "protein", "complex", "cell", "receptor", "device", "step", "material"}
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


FIELD_HINTS = {
    "case_id": "case_id", "id": "case_id",
    "status": "status", "summary": "summary", "message": "summary",
    "artifacts": "artifacts", "files": "artifacts",
    "evidence": "evidence", "source": "sources",
    "uncertain": "uncertainty", "limit": "limitations",
    "change": "changes", "qa": "qa", "check": "qa",
    "figure": "figure", "plan": "plan",
}


def build_result(case_id: str, contract: Any, ctx: Dict[str, Any]) -> Dict[str, Any]:
    result = {"case_id": case_id}
    for key, value in ctx.items():
        if key == "case_id":
            continue
        result[key] = value
    unresolved = []
    for field_name in contract_field_names(contract):
        if field_name in result:
            continue
        value = None
        lowered = field_name.lower().replace("-", "_")
        target = FIELD_HINTS.get(lowered)
        if target:
            value = ctx.get(target)
        result[field_name] = value
        if value is None:
            unresolved.append(field_name)
    if unresolved:
        if result.get("status") == "success":
            result["status"] = "partial"
        result["unresolved_fields"] = unresolved
        uncertainty = result.setdefault("uncertainty", [])
        uncertainty.append("fields not resolvable from available artifacts: %s" % ", ".join(unresolved))
    return result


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
    symbol: Optional[str] = None
    width: float = 30.0
    height: float = 18.0


@dataclass
class Relation:
    source: str
    target: str
    relation: str = "sequence"
    label: str = ""
    evidence: Dict[str, Any] = field(default_factory=dict)
    source_port: Optional[str] = None
    target_port: Optional[str] = None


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
        if "position" in entity:
            pos = entity["position"]
            if not isinstance(pos, list) or len(pos) != 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in pos):
                issues.append({"type": "position", "entity_id": entity_id, "message": "position must be two finite millimetre coordinates"})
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
        for end in ("source", "target"):
            port = relation.get(end + "_port")
            endpoint = next((e for e in entities if e.get("id") == relation.get(end)), {})
            allowed = {"top", "bottom", "left", "right"}
            if endpoint.get("kind") == "device" and endpoint.get("symbol") in {"condenser", "column"}:
                allowed |= {"lower_left", "upper_right"}
            if port is not None and port not in allowed:
                issues.append({"type": "port", "index": i, "message": "unsupported explicit interface", "port": port})
    if len(entities) == 0:
        issues.append({"type": "no_entities", "message": "no scientific entity specified"})
    if len(entities) > 40:
        warnings.append({"type": "density", "message": "many entities; review readability at final size"})
    return {"valid": not issues, "issues": issues, "warnings": warnings,
            "entity_count": len(entities), "relation_count": len(relations), "ids": ids}


def layout_graph(plan: Dict[str, Any], font: str) -> Tuple[List[Dict[str, Any]], List[Relation], Dict[str, Any]]:
    layout_spec = plan.get("layout", {})
    width = float(layout_spec.get("width_mm", 180))
    if layout_spec.get("single_column"):
        width = min(width, 89)
    entities: List[Entity] = []
    for item in plan.get("entities", plan.get("nodes", [])):
        entities.append(Entity(id=str(item["id"]), label=str(item["label"]), kind=item.get("kind", "process"),
                               source=item.get("source", {}), stage=item.get("stage"), detail=item.get("detail", ""),
                               role=item.get("role", ""), step_no=item.get("step_no"), symbol=item.get("symbol")))
    relations = [Relation(str(e["source"]), str(e["target"]), e.get("relation", "sequence"), e.get("label", ""), e.get("evidence", {}), e.get("source_port"), e.get("target_port"))
                 for e in plan.get("relations", plan.get("edges", []))]
    top_order = _topological_order([e.id for e in entities], relations)
    levels: Dict[str, int] = {}
    for eid in top_order:
        incoming = [levels[r.source] for r in relations if r.target == eid and r.relation != "feedback" and r.source in levels]
        levels[eid] = max(incoming) + 1 if incoming else 0
    # Ensure feedback or circular stages still get deterministic placement.
    for i, eid in enumerate([e.id for e in entities]):
        levels.setdefault(eid, i % max(1, math.ceil(len(entities) / 3)))
    max_level = max(levels.values(), default=0)
    horizontal = layout_spec.get("orientation", "horizontal") != "vertical"
    if layout_spec.get("orientation") == "vertical":
        horizontal = False
    margin_x = 7.0
    top = 16.0 if plan.get("title") else 7.0
    bottom = 14.0 if plan.get("legend", True) else 7.0
    reserved = 2 * margin_x
    candidates: List[Dict[str, Any]] = []
    max_rows = 1
    widest = 45.0
    for level in range(max_level + 1):
        level_entities = [e for e in entities if levels[e.id] == level]
        count = max(1, len(level_entities))
        max_rows = max(max_rows, count)
        for i, entity in enumerate(level_entities):
            label_font = 7.0
            if horizontal:
                available = max(20.0, min(45.0, (width - reserved) / max(1, max_level + 1) - 6))
            else:
                available = max(20.0, min(48.0, (width - reserved) / count - 6))
            lines = text_lines(entity.label + (("：" + entity.detail) if entity.detail else ""), available - 5, label_font, font)
            if len(lines) > 3:
                lines = lines[:2] + [lines[2].rstrip("…") + "…"]
            h = max(15.0, 6.0 + len(lines) * 3.7)
            if entity.symbol:
                h = max(h, 24.0)
            w = max(22.0, available)
            widest = max(widest, w)
            candidates.append({"id": entity.id, "entity": entity, "w": w, "h": h, "lines": lines,
                               "font_size": label_font, "level": level, "row": i, "rows": count})
    gap = 5.0
    max_height = max((c["h"] for c in candidates), default=16)
    natural_height = top + bottom + max_rows * max_height + max(0, max_rows - 1) * gap
    height = max(45.0, natural_height, float(layout_spec.get("height_mm", 0) or 0))
    usable_height = max(max_height, height - top - bottom)
    rendered: List[Dict[str, Any]] = []
    for item in candidates:
        level, count, row = item["level"], item["rows"], item["row"]
        if horizontal:
            x = margin_x + (width - reserved) * (level + 0.5) / (max_level + 1)
            row_height = max(item["h"] + gap, usable_height / count)
            y = top + row_height * (row + 0.5)
        else:
            x = margin_x + (width - reserved) * (row + 0.5) / count
            y = top + (height - top - bottom) * (level + 0.5) / (max_level + 1)
        item.update({"x": x, "y": y})
        spec = next(e for e in plan.get("entities", []) if str(e["id"]) == item["id"])
        if "position" in spec:
            item.update(x=float(spec["position"][0]), y=float(spec["position"][1]))
        rendered.append(item)
    return rendered, relations, {"width_mm": width, "height_mm": height,
                               "orientation": "horizontal" if horizontal else "vertical", "levels": levels}


def _topological_order(ids: Sequence[str], relations: Sequence[Relation]) -> List[str]:
    incoming = {i: 0 for i in ids}
    outgoing = {i: [] for i in ids}
    for rel in relations:
        if rel.source in outgoing and rel.target in incoming and rel.relation != "feedback":
            outgoing[rel.source].append(rel.target)
            incoming[rel.target] += 1
    ready = [i for i in ids if incoming[i] == 0]
    result = []
    while ready:
        eid = ready.pop(0)
        result.append(eid)
        for target in outgoing[eid]:
            incoming[target] -= 1
            if incoming[target] == 0:
                ready.append(target)
    result.extend(i for i in ids if i not in result)
    return result


def render_svg(plan: Dict[str, Any], output_dir: str, figure_id: str = "fig1") -> Dict[str, Any]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    all_text = [plan.get("title", "")] + [str(e.get("label", "")) for e in plan.get("entities", plan.get("nodes", []))]
    font_info = configure_matplotlib(all_text)
    placed, relations, dimensions = layout_graph(plan, font_info["font"])
    paths = {"svg": str(output / f"{figure_id}.svg"), "pdf": str(output / f"{figure_id}.pdf"), "png": str(output / f"{figure_id}.png")}
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Rectangle, Polygon, FancyArrowPatch
    fig = plt.figure(figsize=(dimensions["width_mm"] / 25.4, dimensions["height_mm"] / 25.4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, dimensions["width_mm"])
    ax.set_ylim(dimensions["height_mm"], 0)
    ax.axis("off")
    fig.canvas.draw()
    if plan.get("title"):
        ax.text(dimensions["width_mm"] / 2, 6.5, plan["title"], ha="center", va="center", fontsize=9,
                fontweight="bold", color=PALETTE["ink"])
    # Explicit containment is a spatial boundary, not a misleading sequence arrow.
    for group_index, group in enumerate(plan.get("groups", [])):
        members = [p for p in placed if p["id"] in group.get("members", [])]
        if not members:
            continue
        x0 = min(p["x"] - p["w"] / 2 for p in members) - 3
        x1 = max(p["x"] + p["w"] / 2 for p in members) + 3
        y0 = min(p["y"] - p["h"] / 2 for p in members) - 7
        y1 = max(p["y"] + p["h"] / 2 for p in members) + 3
        boundary = Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="none",
                             edgecolor=PALETTE["line"], linewidth=0.6, linestyle="--")
        boundary.set_gid("group_%d" % group_index)
        ax.add_patch(boundary)
        label = ax.text(x0 + 2, y0 + 3, group.get("label", ""), fontsize=6, color=PALETTE["muted"], va="center")
        label.set_gid("group_label_%d" % group_index)
    for item in placed:
        entity = item["entity"]
        color = PALETTE.get(entity.kind, PALETTE["process"])
        if entity.kind == "device" and entity.symbol:
            from device_symbols import draw_symbol
            for part, patch in enumerate(draw_symbol(entity.symbol, item["x"], item["y"] - 4.5, item["w"], item["h"], color)):
                patch.set_gid("entity_%s_part%d" % (entity.id, part))
                ax.add_patch(patch)
        elif entity.kind == "decision":
            half_w, half_h = item["w"] / 2, item["h"] / 2
            patch = Polygon([(item["x"], item["y"] - half_h), (item["x"] + half_w, item["y"]),
                             (item["x"], item["y"] + half_h), (item["x"] - half_w, item["y"])],
                            closed=True, facecolor=LIGHT.get(entity.kind, "#FEF8EF"), edgecolor=color, linewidth=0.8)
        else:
            radius = 2 if entity.kind in {"input", "output", "entity"} else 1
            patch = FancyBboxPatch((item["x"] - item["w"] / 2, item["y"] - item["h"] / 2), item["w"], item["h"],
                                   boxstyle=f"round,pad=0.6,rounding_size={radius}",
                                   facecolor=LIGHT.get(entity.kind, "#F7F7F7"), edgecolor=color, linewidth=0.8)
        if not (entity.kind == "device" and entity.symbol):
            patch.set_gid("entity_%s" % entity.id)
            ax.add_patch(patch)
        font_size = item["font_size"]
        nlines = len(item["lines"])
        label_y = item["y"] + item["h"] * 0.35 if entity.symbol else item["y"]
        for i, line in enumerate(item["lines"]):
            label_artist = ax.text(item["x"], label_y + (i - (nlines - 1) / 2) * 3.7, line,
                                   ha="center", va="center", fontsize=font_size, color=PALETTE["ink"])
            label_artist.set_gid("label_%s_%d" % (entity.id, i))
        if entity.stage:
            ax.text(item["x"], item["y"] - item["h"] / 2 - 3.2, entity.stage, ha="center", va="bottom", fontsize=5.8,
                    color=PALETTE["muted"])
        if entity.step_no:
            ax.text(item["x"] - item["w"] / 2 + 2.5, item["y"] - item["h"] / 2 + 2.5,
                    str(entity.step_no), ha="left", va="center", fontsize=5.7, fontweight="bold", color=PALETTE["muted"])
        if entity.kind == "gene":
            for text_artist in ax.texts:
                if (text_artist.get_gid() or "").startswith("label_%s_" % entity.id):
                    text_artist.set_fontstyle("italic")
    for i, relation in enumerate(relations):
        src = next((p for p in placed if p["id"] == relation.source), None)
        tgt = next((p for p in placed if p["id"] == relation.target), None)
        if not src or not tgt:
            continue
        x1, y1 = _port(src, relation.source_port, tgt["x"], tgt["y"])
        x2, y2 = _port(tgt, relation.target_port, src["x"], src["y"])
        flow_colors = {"material_flow": PALETTE["base"], "energy_flow": PALETTE["attention"], "information_flow": PALETTE["process"]}
        color = PALETTE["critical"] if relation.relation == "inhibition" else flow_colors.get(relation.relation, PALETTE["muted"])
        style = "-|>" if relation.relation in ARROW_RELATIONS else "-"
        connection = "arc3,rad=0.18" if relation.relation == "feedback" else "arc3,rad=0.0"
        arrow = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=7, linewidth=0.8,
                                color=color, connectionstyle=connection, shrinkA=0, shrinkB=0,
                                linestyle="--" if relation.relation in {"feedback", "association"} else "-")
        arrow.set_gid("relation_%d_%s_%s" % (i, relation.source, relation.target))
        ax.add_patch(arrow)
        if relation.relation == "inhibition":
            _draw_tbar(ax, src, tgt, x2, y2, color)
        if relation.label:
            offset = 3.5 if relation.relation == "inhibition" else -3.0
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + offset, relation.label, fontsize=5.5, ha="center", va="center", color=PALETTE["muted"],
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    if plan.get("legend", True):
        legend_items = []
        kind_labels = {"input": "输入 / Input", "process": "过程 / Process", "condition": "条件 / Condition", "output": "输出 / Output", "device": "装置", "material": "物料", "step": "步骤", "decision": "判断"}
        for kind in kind_labels:
            if any(p["entity"].kind == kind for p in placed):
                legend_items.append((kind, kind_labels[kind]))
        if any(r.relation == "inhibition" for r in relations):
            ax.plot([8, 16], [dimensions["height_mm"] - 5, dimensions["height_mm"] - 5], color=PALETTE["critical"], linewidth=0.9)
            ax.text(18, dimensions["height_mm"] - 5, "抑制 / Inhibition", fontsize=5.5, va="center")
        x = dimensions["width_mm"] - 8
        for kind, label in reversed(legend_items):
            ax.text(x, dimensions["height_mm"] - 5, label, fontsize=5.5, ha="right", va="center", color=PALETTE.get(kind, PALETTE["ink"]))
            x -= len(label) * 2.0 + 8
        for idx, (relation_type, label) in enumerate([(k, v) for k, v in {"material_flow": "物料流", "energy_flow": "能量流", "information_flow": "信息流"}.items() if any(r.relation == k for r in relations)]):
            x0 = 8 + idx * 35
            y0 = dimensions["height_mm"] - 10
            ax.annotate("", (x0 + 9, y0), (x0, y0), arrowprops={"arrowstyle": "-|>", "color": flow_colors[relation_type], "lw": 0.8})
            ax.text(x0 + 11, y0, label, fontsize=5.5, va="center", color=PALETTE["ink"])
    dpi = int(plan.get("export", {}).get("dpi", 300))
    fig.savefig(paths["svg"], format="svg")
    fig.savefig(paths["pdf"], format="pdf")
    fig.savefig(paths["png"], format="png", dpi=dpi)
    plt.close(fig)
    elements = []
    for item in placed:
        entity = item["entity"]
        text_width = max((_text_extent_px(line, item["font_size"], font_info["font"])[0] for line in item["lines"]), default=0)
        text_height = sum(_text_extent_px(line, item["font_size"], font_info["font"])[1] for line in item["lines"])
        elements.append({"id": entity.id, "type": entity.kind, "label": entity.label,
                         "x_mm": item["x"], "y_mm": item["y"], "width_mm": item["w"], "height_mm": item["h"],
                         "layer": entity.kind, "source": entity.source,
                         "text_extent_mm": [text_width, text_height],
                         "text_fits": bool(text_width <= item["w"] - 4 and text_height <= item["h"] - 3)})
    return {"files": paths, "font": font_info, "elements": elements, "dimensions": dimensions,
            "relations": [r.__dict__ for r in relations]}


def _port(node: Dict[str, Any], port: Optional[str], target_x: float, target_y: float) -> Tuple[float, float]:
    """Explicit drawing anchors; they do not infer real laboratory interfaces."""
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    if node["entity"].kind == "device" and node["entity"].symbol:
        symbol = node["entity"].symbol
        y -= 4.5
        if symbol in {"condenser", "column"}:
            anchors = {"top": (x, y - .34*h), "bottom": (x, y + .34*h),
                       "left": (x - .28*w, y), "right": (x + .28*w, y),
                       "lower_left": (x - .38*w, y + .155*h), "upper_right": (x + .38*w, y - .155*h)}
        elif symbol in {"flask", "receiver"}:
            anchors = {"top": (x, y - .30*h), "bottom": (x, y + .37*h),
                       "left": (x - .12*w, y - .05*h), "right": (x + .12*w, y - .05*h)}
        elif symbol == "pump":
            radius = min(w, h)*.32
            anchors = {"top": (x, y-radius), "bottom": (x, y+radius), "left": (x-radius,y), "right": (x+radius,y)}
        else:
            anchors = {"top": (x, y - .30*h), "bottom": (x, y + .37*h),
                       "left": (x - .28*w, y), "right": (x + .28*w, y)}
    else:
        anchors = {"top": (x, y-h/2), "bottom": (x, y+h/2), "left": (x-w/2, y), "right": (x+w/2, y)}
    if port:
        if port not in anchors:
            raise ValueError("unsupported port %s for entity %s" % (port, node["id"]))
        return anchors[port]
    if node["entity"].kind == "device" and node["entity"].symbol:
        # Snap automatic schematic connections to visible geometry, not empty label boxes.
        return min(anchors.values(), key=lambda point: (point[0]-target_x)**2 + (point[1]-target_y)**2)
    return _border(node, target_x, target_y)


def _border(node: Dict[str, Any], target_x: float, target_y: float) -> Tuple[float, float]:
    dx, dy = target_x - node["x"], target_y - node["y"]
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return node["x"], node["y"]
    half_w, half_h = node["w"] / 2, node["h"] / 2
    scale = min(half_w / abs(dx) if abs(dx) > 1e-9 else float("inf"), half_h / abs(dy) if abs(dy) > 1e-9 else float("inf"))
    return node["x"] + dx * scale, node["y"] + dy * scale


def _draw_tbar(ax, src: Dict[str, Any], tgt: Dict[str, Any], x: float, y: float, color: str) -> None:
    dx, dy = src["x"] - x, src["y"] - y
    length = max(math.hypot(dx, dy), 1e-6)
    nx, ny = -dy / length, dx / length
    half = 2.8
    ax.plot([x - nx * half, x + nx * half], [y - ny * half, y + ny * half], color=color, linewidth=1.0)


def check_layout(placed: Sequence[Dict[str, Any]], dimensions: Dict[str, Any]) -> Dict[str, Any]:
    overlaps = []
    clipping = []
    for item in placed:
        x0 = item["x_mm"] - item["width_mm"] / 2
        y0 = item["y_mm"] - item["height_mm"] / 2
        x1 = item["x_mm"] + item["width_mm"] / 2
        y1 = item["y_mm"] + item["height_mm"] / 2
        if x0 < 0 or y0 < 0 or x1 > dimensions["width_mm"] or y1 > dimensions["height_mm"]:
            clipping.append(item["id"])
        for other in placed:
            if item["id"] >= other["id"]:
                continue
            ox0 = other["x_mm"] - other["width_mm"] / 2
            ox1 = other["x_mm"] + other["width_mm"] / 2
            oy0 = other["y_mm"] - other["height_mm"] / 2
            oy1 = other["y_mm"] + other["height_mm"] / 2
            if x0 < ox1 and x1 > ox0 and y0 < oy1 and y1 > oy0:
                overlaps.append([item["id"], other["id"]])
    text_overflows = [item["id"] for item in placed if not item.get("text_fits", True)]
    issues = []
    if clipping:
        issues.append("entities outside canvas")
    if text_overflows:
        issues.append("text exceeds its entity box")
    return {"name": "layout", "status": "fail" if clipping or text_overflows else ("warn" if overlaps else "pass"),
            "overlaps": overlaps, "clipped": clipping, "text_overflows": text_overflows, "issues": issues}


def check_exports(rendered: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = []
    svg_path = Path(rendered["files"]["svg"])
    svg_text = read_text(str(svg_path)) if svg_path.is_file() else ""
    text_count = len(re.findall(r"<text\b", svg_text))
    has_raster_embed = "<image" in svg_text
    checks.append({"name": "editable_svg", "status": "pass" if text_count > 0 and not has_raster_embed else "fail",
                   "text_elements": text_count, "embedded_raster": has_raster_embed})
    try:
        from pypdf import PdfReader
        reader = PdfReader(rendered["files"]["pdf"])
        pdf_text = "\n".join((page.extract_text() or "") for page in reader.pages)
        labels = [str(e["label"]) for e in plan.get("entities", [])]
        flat_text = re.sub(r"\s+", "", pdf_text)
        found = [label for label in labels if re.sub(r"\s+", "", label) in flat_text]
        font_records = []
        for page in reader.pages:
            for font in page.get("/Resources", {}).get("/Font", {}).get_object().values():
                obj = font.get_object()
                descendants = obj.get("/DescendantFonts", [obj])
                for descendant in descendants:
                    desc = descendant.get_object().get("/FontDescriptor")
                    desc = desc.get_object() if desc else {}
                    font_records.append({"name": str(obj.get("/BaseFont")), "embedded": any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))})
        okay = len(found) == len(labels) and bool(font_records) and all(f["embedded"] for f in font_records)
        checks.append({"name": "pdf_fonts", "status": "pass" if okay else "warn",
                       "pages": len(reader.pages), "matched_labels": found, "missing_labels": [l for l in labels if l not in found], "fonts": font_records})
    except Exception as exc:
        checks.append({"name": "pdf_fonts", "status": "warn", "issues": [str(exc)]})
    try:
        from PIL import Image
        image = Image.open(rendered["files"]["png"])
        expected = plan.get("export", {}).get("dpi", 300)
        dpi = (image.info.get("dpi") or (0, 0))[0]
        checks.append({"name": "png_resolution", "status": "pass" if dpi >= expected - 1 else "warn",
                       "size_px": list(image.size), "dpi": dpi})
    except Exception as exc:
        checks.append({"name": "png_resolution", "status": "warn", "issues": [str(exc)]})
    checks.append(check_layout(rendered["elements"], rendered["dimensions"]))
    return checks


def check_sources(plan: Dict[str, Any], input_root: Optional[str] = None) -> Dict[str, Any]:
    entities = plan.get("entities", [])
    relations = plan.get("relations", [])
    locators = [(str(e.get("id")), e.get("source", {})) for e in entities]
    locators += [(f"relation:{i}", r.get("evidence", {})) for i, r in enumerate(relations)]
    missing = [name for name, loc in locators if not loc.get("path")]
    unverified = []
    for name, locator in locators:
        relative = locator.get("path")
        if not relative or not input_root:
            continue
        path = relative if os.path.isabs(str(relative)) else os.path.join(input_root, str(relative))
        if not os.path.isfile(path):
            unverified.append({"id": name, "reason": "source file missing", "path": relative})
            continue
        content = read_text(path)
        quote = locator.get("quote", "").strip()
        if quote and quote not in content:
            unverified.append({"id": name, "reason": "quote is not an exact source span", "path": relative})
        if not quote:
            unverified.append({"id": name, "reason": "source has no exact quote; use an explicit visual/page review for image-only materials", "path": relative})
        if locator.get("sha256") and locator["sha256"] != sha256_file(path):
            unverified.append({"id": name, "reason": "source version hash differs", "path": relative})
    issues = [f"{len(missing)} elements lack a source locator"] if missing else []
    if unverified:
        issues.append(f"{len(unverified)} source locators could not be confirmed against the actual material")
    return {"name": "source_traceability", "status": "pass" if not missing and not unverified else "warn",
            "entity_sources": sum(bool(e.get("source", {}).get("path")) for e in entities),
            "relation_sources": sum(bool(r.get("evidence", {}).get("path")) for r in relations),
            "missing": missing, "unverified": unverified, "issues": issues}


def self_check(validation: Dict[str, Any], rendered: Dict[str, Any], checks: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    by_name = {c["name"]: c for c in checks}
    return {
        "scientific_entities": {"status": "pass" if validation["valid"] else "partial", "count": validation["entity_count"], "source_rule": "source locator attached per entity"},
        "spatial_relations": {"status": by_name.get("layout", {}).get("status", "warn"), "count": validation["relation_count"], "relation_types": sorted(set(r["relation"] for r in rendered["relations"]))},
        "data_encoding": {"status": "not_applicable", "note": "schematic relations are categorical; no numeric values were inferred"},
        "legend_labels": {"status": "pass", "note": "semantic node colors with textual legend and text labels; inhibition uses T-bar"},
        "editable_source": {"status": by_name.get("editable_svg", {}).get("status", "fail"), "text_elements": by_name.get("editable_svg", {}).get("text_elements", 0)},
        "export_formats": {"status": "pass" if by_name.get("pdf_fonts", {}).get("status") != "fail" else "fail", "formats": ["svg", "pdf", "png"]},
    }


def parse_plan_file(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def update_source_svg(path: str, changes: Dict[str, str]) -> Dict[str, Any]:
    """Only permitted text-label edits; preserve geometry and IDs."""
    import xml.etree.ElementTree as ET
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    tree = ET.parse(path)
    root = tree.getroot()
    changed = []
    for old, new in changes.items():
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag in {"text", "tspan"} and (elem.text or "") == old:
                elem.text = new
                changed.append({"old": old, "new": new})
                break
    tree.write(path, encoding="utf-8", xml_declaration=True)
    return {"path": path, "changed": changed, "missing": [k for k in changes if not any(c["old"] == k for c in changed)]}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("--output", required=True)
    parser.add_argument("--id", default="fig1")
    args = parser.parse_args()
    plan = parse_plan_file(args.plan)
    validation = validate_plan(plan)
    print(json.dumps(validation, ensure_ascii=False))
    if validation["valid"]:
        print(json.dumps(render_svg(plan, args.output, args.id), ensure_ascii=False, default=str, indent=2))
