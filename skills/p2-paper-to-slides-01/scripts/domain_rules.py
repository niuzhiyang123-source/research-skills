"""Paper narrative and note distinctions; no inference about scientific findings."""

from __future__ import annotations
from typing import Any, Dict, List

ALIASES = {
    "problem": {"problem", "research_question", "study_question", "background", "gap", "hypothesis", "问题", "研究问题"},
    "method": {"method", "methods", "methodology", "approach", "experiment", "study_design", "方法", "实验"},
    "result": {"result", "results", "evidence", "finding", "findings", "analysis", "结果", "证据"},
    "limitation": {"limitation", "limitations", "boundary", "future_work", "限制", "局限"},
    "conclusion": {"conclusion", "conclusions", "takeaway", "takeaways", "limitation", "limits", "结论"},
}


def audit_deck(plan: Dict[str, Any], input_root: str, deck_path: str, render: Dict[str, Any]) -> List[Dict[str, Any]]:
    roles = [str(s.get("role", "")).lower() for s in plan.get("slides", [])]
    coverage = {}
    for category, alternatives in ALIASES.items():
        coverage[category] = [i + 1 for i, role in enumerate(roles) if role in alternatives]
    issues = []
    if plan.get("paper_type", "research").lower() not in {"review", "survey", "commentary"}:
        for required in ("problem", "method", "result"):
            if not coverage[required]:
                issues.append("research narrative has no role in %s" % required)
    if not coverage["limitation"] and not coverage["conclusion"]:
        issues.append("no limitation or conclusion role")
    mapping = [{"slide_index": i, "slide_id": s.get("slide_id"), "role": s.get("role"), "title": s.get("title"),
                "source_ids": [e.get("source_id") for e in s.get("evidence", [])],
                "has_figure": bool(s.get("visual"))}
               for i, s in enumerate(plan.get("slides", []), 1)]
    redundant = []
    for slide in plan.get("slides", []):
        notes = slide.get("speaker_notes", {})
        narrative = notes.get("narrative", "") if isinstance(notes, dict) else notes
        for item in slide.get("bullets", []):
            bullet = item.get("text") if isinstance(item, dict) else item
            if narrative and narrative.strip() == str(bullet).strip():
                redundant.append(slide.get("slide_id"))
    return [
        {"name": "paper_narrative_coverage", "status": "fail" if issues else "pass",
         "coverage": coverage, "issues": issues,
         "note": "role labels organize evidence; they do not validate the original article's scientific claims"},
        {"name": "speaker_logic_separated", "status": "fail" if redundant else "pass", "redundant_notes": redundant},
        {"name": "paper_to_slide_mapping", "status": "pass", "pages": mapping},
    ]
