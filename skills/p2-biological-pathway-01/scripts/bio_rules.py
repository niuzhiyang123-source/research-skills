"""Biological nomenclature, interaction, region and data-contract validation."""

from __future__ import annotations

from typing import Any, Dict

BIOLOGICAL_KINDS = {"gene", "protein", "complex", "receptor", "cell"}
DIRECTIONAL = {"activation", "inhibition", "phosphorylation", "ubiquitination", "translocation"}


def check_biological_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    issues = []
    entities = {str(e.get("id")): e for e in plan.get("entities", [])}
    for eid, entity in entities.items():
        kind = entity.get("kind")
        if kind not in BIOLOGICAL_KINDS and entity.get("biological", False):
            issues.append("unknown biological entity type: %s/%s" % (eid, kind))
        if kind == "gene" and entity.get("render_style") == "regular":
            issues.append("gene %s uses regular label; gene symbols must use the declared italic style" % eid)
        if kind in {"gene", "protein"} and not entity.get("standard_id"):
            # IDs are not invented or looked up just to make a warning disappear.
            issues.append("canonical identifier missing for %s; verify source nomenclature" % eid)
    for i, relation in enumerate(plan.get("relations", [])):
        if relation.get("relation") in DIRECTIONAL and not relation.get("evidence", {}).get("quote"):
            issues.append("directional relation %d has no source quote" % i)
        if relation.get("relation") == "translocation":
            origin, target = relation.get("compartment_from"), relation.get("compartment_to")
            if not origin or not target:
                issues.append("translocation %d has no explicit compartment endpoints" % i)
            elif origin == target:
                issues.append("translocation %d has identical endpoints" % i)
            start = entities.get(relation.get("source"), {})
            end = entities.get(relation.get("target"), {})
            if start.get("kind") and end.get("kind") and start["kind"] != end["kind"]:
                issues.append("translocation %d changes entity type; use location states of the transported entity" % i)
            if start.get("standard_id") and end.get("standard_id") and start["standard_id"] != end["standard_id"]:
                issues.append("translocation %d changes the canonical identity" % i)
    for i, group in enumerate(plan.get("groups", [])):
        if not group.get("source", {}).get("path"):
            issues.append("compartment %d has no source" % i)
        region = group.get("region")
        if region:
            x0, y0 = region.get("x_mm", 0), region.get("y_mm", 0)
            x1, y1 = x0 + region.get("width_mm", 0), y0 + region.get("height_mm", 0)
            for eid in group.get("members", []):
                position = entities.get(eid, {}).get("position")
                if position:
                    if not (x0 <= position.get("x_mm", -1) <= x1 and y0 <= position.get("y_mm", -1) <= y1):
                        issues.append("%s declared in %s but center lies outside its region" % (eid, group.get("label")))
    for mapping in plan.get("data_mappings", []):
        if not mapping.get("source", {}).get("path") or not mapping.get("field"):
            issues.append("data encoding lacks source path or field")
        if mapping.get("visual_channel") not in {"color", "width", "size", "text"}:
            issues.append("no declared supported visual channel for data mapping")
        if mapping.get("visual_channel") in {"color", "width", "size"} and "renderer_implemented" not in mapping:
            issues.append("declared visual channel needs an actual renderer, not metadata only: %s" % mapping.get("visual_channel"))
    warnings = [x for x in issues if x.startswith("canonical")]
    failures = [x for x in issues if not x.startswith("canonical")]
    status = "fail" if failures or not entities else "warn" if warnings else "pass"
    return {"name": "biological_semantics", "status": status,
            "nomenclature_warnings": warnings,
            "issues": failures,
            "notes": issues, "biological_entity_count": sum(e.get("kind") in BIOLOGICAL_KINDS for e in entities.values()),
            "directed_relations": sum(e.get("relation") in DIRECTIONAL for e in plan.get("relations", [])),
            "compartments": len(plan.get("groups", [])), "data_mappings": len(plan.get("data_mappings", []))}
