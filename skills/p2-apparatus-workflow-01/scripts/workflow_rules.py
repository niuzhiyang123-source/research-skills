"""Consistency checks specific to apparatus, material flow and route figures."""

from __future__ import annotations

import re
from typing import Any, Dict, List


def check_workflow(plan: Dict[str, Any]) -> Dict[str, Any]:
    entities = plan.get("entities", [])
    relations = plan.get("relations", [])
    issues: List[str] = []
    warnings: List[str] = []
    step_ids = [str(e["id"]) for e in entities if e.get("step_no") is not None]
    numbers: List[int] = []
    ordered_ids: List[str] = []
    for entity in entities:
        if entity.get("step_no") is None:
            continue
        match = re.search(r"\d+", str(entity["step_no"]))
        if match:
            numbers.append(int(match.group()))
            ordered_ids.append(str(entity["id"]))
        else:
            issues.append("step number is not numeric: %s" % entity["step_no"])
    if len(numbers) != len(set(numbers)):
        issues.append("duplicate step numbers")
    if plan.get("diagram_type") in {"workflow", "technical_route", "apparatus_and_route"} and not step_ids:
        warnings.append("workflow has no explicit step numbers; check against source procedure")
    devices = [str(e["id"]) for e in entities if e.get("kind") == "device"]
    connected = {str(r.get("source")) for r in relations} | {str(r.get("target")) for r in relations}
    disconnected = [device for device in devices if device not in connected]
    if len(devices) > 1 and disconnected:
        issues.append("device(s) with no stated interface: %s" % ", ".join(disconnected))
    flow_types = {"material_flow", "energy_flow", "information_flow"}
    number_by_id = dict(zip(ordered_ids, numbers))
    for idx, relation in enumerate(relations):
        if relation.get("relation") == "sequence":
            start = number_by_id.get(str(relation.get("source")))
            end = number_by_id.get(str(relation.get("target")))
            if start is not None and end is not None and start >= end:
                issues.append("sequence arrow contradicts step numbers at index %d; an explicit loop must use feedback" % idx)
        if relation.get("relation") in flow_types and relation.get("source") == relation.get("target"):
            issues.append("self-directed material/energy/information edge at index %d" % idx)
    return {"name": "workflow_consistency", "status": "fail" if issues else ("warn" if warnings else "pass"),
            "step_count": len(step_ids), "step_order": ordered_ids, "device_count": len(devices),
            "unconnected_devices": disconnected, "issues": issues + warnings}
