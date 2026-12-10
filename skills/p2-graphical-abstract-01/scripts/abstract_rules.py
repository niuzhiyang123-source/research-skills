"""Four-role and selected-cell checks for a Graphical Abstract."""

from __future__ import annotations

import csv
import os
import math
from typing import Any, Dict

from schematic_core import check_sources

ROLES = ("problem", "method", "result", "conclusion")


def abstract_sources(plan: Dict[str, Any], input_root: str) -> Dict[str, Any]:
    entities = [{"id": "panel_%s" % p.get("role"), "source": p.get("source", {})} for p in plan.get("panels", [])]
    relations = []
    for panel in plan.get("panels", []):
        entities.extend(panel.get("visual", {}).get("entities", []))
        relations.extend(panel.get("visual", {}).get("relations", []))
    if next((p.get("data") for p in plan.get("panels", []) if p.get("data")), None):
        data = next(p["data"] for p in plan["panels"] if p.get("data"))
        entities.append({"id": "chart_source", "source": data["source"]})
    return check_sources({"entities": entities, "relations": relations}, input_root)


def structure_check(plan: Dict[str, Any]) -> Dict[str, Any]:
    roles = [p.get("role") for p in plan.get("panels", [])]
    issues = []
    layout = plan.get("layout", {})
    if layout.get("width_mm", 200) < 120 or layout.get("height_mm", 126) < 90:
        issues.append("this renderer needs at least 120 x 90 mm; use a native custom layout for smaller required formats")
    if set(roles) != set(ROLES) or len(roles) != len(ROLES):
        issues.append("exactly one problem, method, result and conclusion panel required")
    for panel in plan.get("panels", []):
        if not panel.get("title") or not panel.get("source", {}).get("path"):
            issues.append("panel title or source missing: %s" % panel.get("role", "unknown"))
        if panel.get("role") == "result" and not panel.get("data") and not panel.get("claim"):
            issues.append("result panel requires an actual sourced chart or source-bound qualitative result")
        if not panel.get("claim"):
            issues.append("panel needs a source-bound claim: %s" % panel.get("role"))
        visual = panel.get("visual")
        if visual:
            if panel.get("data") or panel.get("role") == "conclusion":
                issues.append("use separate source-reviewed drawing for mixed data/visual or conclusion diagrams")
            nodes = visual.get("entities", [])
            ids = [e.get("id") for e in nodes]
            if not nodes or len(ids) != len(set(ids)):
                issues.append("visual entity IDs must be present and unique")
            for e in nodes:
                pos=e.get("position",[.5,.5])
                if not e.get("label") or not e.get("source", {}).get("path") or len(pos)!=2 or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in pos):
                    issues.append("invalid visual label/source/normalized position")
            for r in visual.get("relations", []):
                if r.get("source") not in ids or r.get("target") not in ids or r.get("relation") not in {"sequence","activation","inhibition","association","binding","feedback","conversion","translocation"} or not r.get("evidence", {}).get("path"):
                    issues.append("visual relationship requires valid endpoints, supported semantics and evidence")
    return {"name": "abstract_narrative_structure", "status": "fail" if issues else "pass",
            "roles": roles, "issues": issues}


def data_check(rendered: Dict[str, Any], input_root: str) -> Dict[str, Any]:
    cells = [element for element in rendered["elements"] if element.get("type") == "raw_numeric_display"]
    issues = []
    for cell in cells:
        locator = cell["source"]
        path = locator["path"]
        path = path if os.path.isabs(path) else os.path.join(input_root, path)
        try:
            with open(path, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            actual = rows[locator["row"] - 2][locator["column"]]
            if actual != cell["raw_value"] or float(actual) != cell["value"]:
                issues.append("source mismatch at data row %s" % locator["row"])
            if rows[locator["row"] - 2][cell["category_column"]] != cell["category"]:
                issues.append("category/value pairing mismatch at row %s" % locator["row"])
        except Exception as exc:
            issues.append("data source check failed at row %s: %s" % (locator["row"], exc))
    return {"name": "source_bound_data_cells", "status": "fail" if issues else "pass",
            "checked_cells": len(cells), "issues": issues,
            "note": "every plotted bar is checked against its actual source row/column; no statistics are inferred"}
