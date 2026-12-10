"""Audience, timing, selection and source-backed question rehearsal."""

from __future__ import annotations

import os
import re
import math
from typing import Any, Dict, List

from slide_core import write_json, load_case
from evidence import full_text
from evidence import check_evidence


def audit_deck(plan: Dict[str, Any], input_root: str, deck_path: str, render: Dict[str, Any]) -> List[Dict[str, Any]]:
    output = os.path.dirname(deck_path)
    slides = list(plan.get("slides", []))
    goal = plan.get("report_goal")
    audience = plan.get("audience_profile", plan.get("audience"))
    goal_problem = []
    if not goal:
        goal_problem.append("missing explicit report_goal")
    if isinstance(audience, str):
        audience = {"role": audience}
    for field in ("role", "prior_knowledge", "concerns"):
        if not audience or not audience.get(field):
            goal_problem.append("missing audience_profile.%s" % field)
    times = [{"slide_id": s.get("slide_id"), "role": s.get("role"), "seconds": s.get("seconds")} for s in slides]
    speech_pacing = 0.0
    time_issues = []
    def seconds(value, label, positive=False):
        try:
            number=float(value)
            if not math.isfinite(number) or number<0 or (positive and number==0):raise ValueError()
            return number
        except (ValueError,TypeError):
            time_issues.append(label+' must be a finite '+('positive' if positive else 'nonnegative')+' number')
            return 0.0
    for s in slides:
        speech_pacing += seconds(s.get('seconds'),'slide '+str(s.get('slide_id')),True)
    qa_seconds = seconds(plan.get("qa_seconds",0),'qa_seconds')
    transition_seconds=seconds(plan.get('transition_seconds',0),'transition_seconds')
    budget_seconds = seconds(plan.get("duration_minutes"),'duration_minutes',True) * 60
    include_qa=plan.get('time_budget_includes_qa',True)
    if not isinstance(include_qa,bool):time_issues.append('time_budget_includes_qa must be boolean')
    if budget_seconds <= 0:
        time_issues.append("missing duration_minutes")
    charged=speech_pacing+transition_seconds+(qa_seconds if include_qa else 0)
    if charged > budget_seconds + 0.1:
        time_issues.append("speech plus questions exceeds audience time budget")
    constraints=load_case(input_root).get('constraints')
    if isinstance(constraints,dict):
        if constraints.get('duration_minutes') is not None and budget_seconds!=seconds(constraints['duration_minutes'],'fixed duration',True)*60:
            time_issues.append('duration differs from fixed input constraint')
        if isinstance(constraints.get('audience'),str) and constraints['audience']!=((audience or {}).get('role')):
            goal_problem.append('audience differs from fixed input constraint')
    roles = [str(s.get("role", "")).lower() for s in slides]
    for category in ("problem", "method", "result"):
        if category not in roles and plan.get("paper_type", "research") not in {"review", "commentary"}:
            goal_problem.append("research narrative lacks role=" + category)
    if not any(r in {"limitation", "conclusion"} for r in roles):
        goal_problem.append("no evidence-bound conclusion or limitation page")

    qa = plan.get("q_and_a", [])
    evidence_issues = []
    selection_issues=[]
    ids={s.get('slide_id') for s in slides}
    source_ids={e.get('source_id') for s in slides for e in s.get('evidence',[]) if e.get('source_id')}
    if not plan.get('selection_policy') or not plan.get('inclusions'):
        selection_issues.append('missing explicit selection policy or inclusions')
    for item in plan.get('inclusions',[]):
        if item.get('slide_id') not in ids or item.get('source_id') not in source_ids or not item.get('purpose'):
            selection_issues.append('inclusion lacks valid source, slide or purpose')
    for item in plan.get('exclusions',[]):
        if not item.get('topic') or not item.get('reason'):
            selection_issues.append('exclusion lacks topic or reason')
    if not qa:
        evidence_issues.append("no anticipated questions with linked evidence")
    for item in qa:
        refs = item.get("evidence", [])
        audited=check_evidence({'slides':[{'slide_id':item.get('id'),'evidence':refs}]},input_root)
        evidence_issues.extend(audited['issues'])
        if not item.get("question") or not item.get("short_answer"):
            evidence_issues.append("incomplete question/answer: %s" % item.get("id", "unknown"))
        if not refs and not item.get("unknown"):
            evidence_issues.append("unsupported answer: %s" % item.get("id"))
        for ref in refs:
            path = ref.get("path", "")
            absolute = path if os.path.isabs(path) else os.path.join(input_root, path)
            if not os.path.isfile(absolute):
                evidence_issues.append("missing Q&A source: " + str(path))
                continue
            try:actual = full_text(absolute)
            except Exception as exc:
                evidence_issues.append('unreadable Q&A source: '+str(exc));continue
            normalize = lambda s: re.sub(r"\s+", "", str(s))
            quote = ref.get("quote", "")
            if quote and normalize(quote) not in normalize(actual):
                evidence_issues.append("Q&A quote not found: %s / %s" % (item.get("id"), path))
        for sid in item.get("supporting_slide_ids", []):
            if not any(s.get("slide_id") == sid for s in slides):
                evidence_issues.append("unknown supporting slide: %s/%s" % (item.get("id"), sid))

    files = {
        "talk_structure.json": {"report_goal": goal, "audience_profile": audience,
                                "narrative_order": [{"slide_id": s.get("slide_id"), "role": s.get("role"), "title": s.get("title"), "seconds": s.get("seconds")} for s in slides],
                                "speaker_notes": {s.get("slide_id"): s.get("speaker_notes") for s in slides}},
        "content_selection.json": {"selection_policy": plan.get("selection_policy", {}),
                                   "inclusions": plan.get("inclusions", []), "exclusions": plan.get("exclusions", []),
                                   "sources_by_slide": {s.get("slide_id"): s.get("evidence", []) for s in slides}},
        "timing_plan.json": {"duration_seconds": budget_seconds, "speech_seconds": speech_pacing,
                             "seconds_by_slide": times, "qa_seconds": qa_seconds,
                             "transition_seconds":transition_seconds,'time_budget_includes_qa':include_qa,
                             "reserve_seconds": budget_seconds - charged,'timing_kind':'planned allocation, not measured rehearsal'},
        "qa_cards.json": {"questions": qa, "answering_rule": "only source-supported answers; unknowns remain unknown until evidence is supplied"},
    }
    paths = []
    for name, data in files.items():
        path = os.path.join(output, name)
        write_json(path, data)
        paths.append(path)
    return [
        {"name": "audience_and_narrative", "status": "warn" if goal_problem else "pass", "issues": goal_problem},
        {"name": "talk_timing", "status": "fail" if time_issues else "pass", "issues": time_issues,
         "speech_seconds": speech_pacing, "qa_seconds": qa_seconds, "budget_seconds": budget_seconds},
        {'name':'content_selection','status':'fail' if selection_issues else 'pass','issues':selection_issues},
        {"name": "qa_evidence", "status": "fail" if evidence_issues else "pass", "question_count": len(qa), "issues": evidence_issues,
         "support_files": paths},
    ]


def main() -> int:
    import argparse
    import json
    import sys
    from pathlib import Path
    parser = argparse.ArgumentParser(description="Create audience/timing/Q&A dossier and checks without editing source files")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--plan", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    os.makedirs(args.output, exist_ok=True)
    checks = audit_deck(data, args.input, os.path.join(args.output, "talk_structure_only"), {})
    report = {"checks": checks, "failed": sum(c["status"] == "fail" for c in checks),
              "warned": sum(c["status"] == "warn" for c in checks)}
    write_json(os.path.join(args.output, "talk_structure_qa.json"), report)
    print(json.dumps(report, ensure_ascii=False))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
