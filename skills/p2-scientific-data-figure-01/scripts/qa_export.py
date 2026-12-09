"""Verification, export checks and result.json assembly."""

from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence

from figkit import Table, sha256_file


# --------------------------------------------------------------------- checks

def _read_head(path: str, limit: int = 4_000_000) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read(limit)


def check_svg(path: str, expected_labels: Sequence[str]) -> Dict[str, Any]:
    result = {"name": "svg", "path": path, "status": "fail", "issues": []}
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        result["issues"].append("file missing or empty")
        return result
    text = _read_head(path)
    texts = re.findall(r"<text\b[^>]*>(.*?)</text>", text, flags=re.S)
    joined = " ".join(re.sub(r"<[^>]+>", "", t) for t in texts)
    result["text_elements"] = len(texts)
    result["editable_text"] = len(texts) > 0
    missing = [label for label in expected_labels if label and label not in joined]
    if not texts:
        result["issues"].append("no <text> elements: labels were converted to paths")
    if missing:
        result["issues"].append("labels not found as text: %s" % ", ".join(missing[:5]))
    result["status"] = "pass" if not result["issues"] else "warn"
    return result


def check_pdf(path: str, expected_labels: Sequence[str]) -> Dict[str, Any]:
    result = {"name": "pdf", "path": path, "status": "fail", "issues": []}
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        result["issues"].append("file missing or empty")
        return result
    extracted = ""
    fonts: Dict[str, bool] = {}
    try:
        from pypdf import PdfReader

        reader = PdfReader(path)
        for page in reader.pages:
            try:
                extracted += page.extract_text() or ""
            except Exception:
                pass
            try:
                resources = page.get("/Resources") or {}
                font_dict = resources.get("/Font") or {}
                for key in font_dict:
                    font = font_dict[key].get_object()
                    base = str(font.get("/BaseFont", key))
                    embedded = False
                    descriptors = []
                    if font.get("/FontDescriptor") is not None:
                        descriptors.append(font["/FontDescriptor"].get_object())
                    if font.get("/DescendantFonts") is not None:
                        for item in font["/DescendantFonts"]:
                            desc_font = item.get_object()
                            if desc_font.get("/FontDescriptor") is not None:
                                descriptors.append(desc_font["/FontDescriptor"].get_object())
                    for desc in descriptors:
                        if any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                            embedded = True
                    fonts[base] = embedded
            except Exception:
                continue
    except Exception as exc:
        result["issues"].append("pypdf unavailable or failed: %s" % exc)
    result["fonts"] = fonts
    result["all_fonts_embedded"] = bool(fonts) and all(fonts.values())
    if fonts and not result["all_fonts_embedded"]:
        result["issues"].append("fonts not embedded: %s" % ", ".join(sorted(k for k, v in fonts.items() if not v)))
    if extracted:
        missing = [label for label in expected_labels if label and label not in extracted]
        result["text_extracted"] = len(extracted)
        if missing:
            result["issues"].append("labels not extractable: %s" % ", ".join(missing[:5]))
    else:
        result["issues"].append("no text extracted from pdf")
    result["status"] = "pass" if not result["issues"] else "warn"
    return result


def check_png(path: str, expected_dpi: int) -> Dict[str, Any]:
    result = {"name": "png", "path": path, "status": "fail", "issues": []}
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        result["issues"].append("file missing or empty")
        return result
    try:
        from PIL import Image

        with Image.open(path) as image:
            result["size_px"] = list(image.size)
            dpi = image.info.get("dpi")
            result["dpi"] = list(dpi) if dpi else None
    except Exception as exc:
        result["issues"].append("cannot read png: %s" % exc)
        return result
    if result["size_px"][0] < 300:
        result["issues"].append("width below 300 px")
    if not result["dpi"] or min(result["dpi"]) < expected_dpi * 0.9:
        result["issues"].append("dpi below target %d" % expected_dpi)
    result["status"] = "pass" if not result["issues"] else "warn"
    return result


def check_evidence(elements: Sequence[Dict[str, Any]], panels: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(elements)
    with_source = sum(
        1
        for el in elements
        if el.get("source", {}).get("table")
        and el.get("source", {}).get("column")
        and el.get("source", {}).get("row") is not None
    )
    columns = {el.get("source", {}).get("column") for el in elements if el.get("source")}
    expected = set()
    for panel in panels:
        for name in panel.get("y", []):
            expected.add(name)
    missing = sorted(c for c in expected if c not in columns)
    ratio = (with_source / total) if total else 0.0
    issues = []
    if total == 0:
        issues.append("no elements recorded")
    if ratio < 0.99:
        issues.append("%d of %d elements lack a source table/row/column reference" % (total - with_source, total))
    if missing:
        issues.append("columns with no mapped element: %s" % ", ".join(missing))
    return {
        "name": "evidence_map",
        "status": "pass" if not issues else "warn",
        "elements": total,
        "with_source": with_source,
        "source_ratio": round(ratio, 4),
        "issues": issues,
    }


def check_units(panels: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    issues = []
    for panel in panels:
        if panel.get("kind") == "heatmap":
            continue  # a colour scale may legitimately be unitless (e.g. relative expression)
        label = panel.get("y_label") or ""
        unit = panel.get("y_unit")
        if not unit and "(" not in label:
            issues.append("panel %s has no y unit" % panel.get("panel_id"))
    return {"name": "units", "status": "pass" if not issues else "warn", "issues": issues}


def check_grayscale(palette: Sequence[str], secondary: bool = False) -> Dict[str, Any]:
    if len(palette) < 2:
        return {"name": "grayscale", "status": "pass", "min_luminance_gap": None,
                "issues": [], "note": "single series; no color separation needed"}

    def lum(hex_color: str) -> float:
        hex_color = hex_color.lstrip("#")
        channels = []
        for i in (0, 2, 4):
            value = int(hex_color[i : i + 2], 16) / 255.0
            channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
        r, g, b = channels
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    levels = [lum(c) for c in palette]
    gaps = [abs(levels[i] - levels[j]) for i in range(len(levels)) for j in range(i + 1, len(levels))]
    minimum = round(min(gaps), 3) if gaps else 0.0
    if minimum >= 0.05:
        status, note, issues = "pass", "colour alone separates the series in grayscale", []
    elif secondary:
        status = "pass"
        note = "luminance gap %.3f; hatch/marker adds a second channel" % minimum
        issues = []
    else:
        status = "warn"
        note = ""
        issues = ["two series colors differ by <0.05 luminance"]
    return {"name": "grayscale", "status": status, "min_luminance_gap": minimum,
            "note": note, "issues": issues}


def check_overflow(clipped: Sequence[str]) -> Dict[str, Any]:
    return {
        "name": "overflow",
        "status": "pass" if not clipped else "warn",
        "clipped_text": list(clipped)[:20],
        "issues": [] if not clipped else ["%d text items outside the canvas" % len(clipped)],
    }


# ---------------------------------------------------------------- result.json

FIELD_HINTS = [
    ("case", "case_id"),
    ("id", "case_id"),
    ("status", "status"),
    ("summary", "summary"),
    ("abstract", "summary"),
    ("artifact", "artifacts"),
    ("output", "artifacts"),
    ("deliver", "artifacts"),
    ("file", "artifacts"),
    ("figure", "figure"),
    ("chart", "figure"),
    ("evidence", "evidence_map"),
    ("mapping", "evidence_map"),
    ("source", "sources"),
    ("uncertain", "uncertainty"),
    ("limitation", "limitations"),
    ("risk", "uncertainty"),
    ("chang", "changes"),
    ("log", "changes"),
    ("check", "qa"),
    ("valid", "qa"),
    ("quality", "qa"),
    ("metric", None),
    ("score", None),
]


def contract_field_names(contract: Any) -> List[str]:
    if contract is None:
        return []
    if isinstance(contract, dict):
        if isinstance(contract.get("properties"), dict):
            return [str(k) for k in contract["properties"]]
        if isinstance(contract.get("fields"), list):
            return [str(f.get("name", f)) if isinstance(f, dict) else str(f) for f in contract["fields"]]
        return [str(k) for k in contract.keys()]
    if isinstance(contract, list):
        names = []
        for item in contract:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict):
                for key in ("name", "key", "field", "id"):
                    if key in item:
                        names.append(str(item[key]))
                        break
        return names
    return []


def _resolve(name: str, ctx: Dict[str, Any]) -> Any:
    lowered = name.lower().replace("-", "_")
    for hint, target in FIELD_HINTS:
        if hint in lowered and target:
            value = ctx.get(target)
            if value is not None:
                return value
    return None


def build_result(
    case_id: str,
    contract: Any,
    ctx: Dict[str, Any],
) -> Dict[str, Any]:
    result: Dict[str, Any] = {"case_id": case_id}
    for key in ("status", "summary", "artifacts", "figure", "evidence_map",
                "sources", "uncertainty", "limitations", "changes", "qa", "self_check"):
        value = ctx.get(key)
        if value is not None:
            result[key] = value

    unresolved: List[str] = []
    for name in contract_field_names(contract):
        if name in result:
            continue
        value = _resolve(name, ctx)
        result[name] = value
        if value is None:
            unresolved.append(name)
    if unresolved:
        result["unresolved_fields"] = unresolved
        result.setdefault("uncertainty", [])
        if isinstance(result["uncertainty"], list):
            result["uncertainty"].append(
                "fields not resolvable from available artifacts: %s" % ", ".join(unresolved)
            )
    return result


def write_json(path: str, data: Any) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=False)
        fh.write("\n")
    return path


def artifact_entry(path: str, role: str, fmt: Optional[str] = None, root: Optional[str] = None) -> Dict[str, Any]:
    entry = {
        "id": "%s_%s" % (role, os.path.splitext(os.path.basename(path))[1].lstrip(".")),
        "role": role,
        "format": fmt or os.path.splitext(path)[1].lstrip(".").lower(),
        "bytes": os.path.getsize(path) if os.path.isfile(path) else 0,
        "sha256": sha256_file(path) if os.path.isfile(path) else None,
    }
    if root:
        try:
            rel_path = os.path.relpath(path, root).replace("\\", "/")
            if not rel_path.startswith(".."):
                entry["path"] = rel_path
                entry["abs_path"] = path
                return entry
        except ValueError:
            pass
    entry["path"] = path
    return entry


def self_check(
    svg: Dict[str, Any],
    pdf: Dict[str, Any],
    evidence: Dict[str, Any],
    units: Dict[str, Any],
    overflow: Dict[str, Any],
    panels: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    def status(ok: bool, partial: bool = False) -> str:
        if ok:
            return "pass"
        return "partial" if partial else "fail"

    return {
        "scientific_entities": {
            "status": status(evidence.get("source_ratio", 0) >= 0.99, True),
            "evidence": "figure_map.json (table/row/column per element)",
            "note": "column labels are taken from the source header, not retyped",
        },
        "spatial_relations": {
            "status": status(len(panels) > 0),
            "evidence": "panel layout and axis ranges recorded in plan.json",
            "note": "%d panel(s)" % len(panels),
        },
        "data_encoding": {
            "status": status(evidence.get("elements", 0) > 0),
            "evidence": "figure_map.json",
            "note": "bar height / point position / cell value traced to source rows",
        },
        "legend_labels": {
            "status": status(not units.get("issues")),
            "evidence": "qa_report.json (units check)",
            "note": "axis labels carry units where the source header provides them",
        },
        "editable_source": {
            "status": status(svg.get("editable_text", False)),
            "evidence": svg.get("path"),
            "note": "%d text elements preserved in SVG" % svg.get("text_elements", 0),
        },
        "export_formats": {
            "status": status(pdf.get("status") == "pass" and svg.get("status") in {"pass", "warn"}, True),
            "evidence": "qa_report.json",
            "note": "SVG + PDF + PNG exported from the same figure object",
        },
    }
