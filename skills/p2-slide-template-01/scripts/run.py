"""Generate an editable slide deck, page evidence map and inspectable preview.

    python -B scripts/run.py --input /input --plan /app/work/deck_plan.json
    python -B scripts/run.py --stage plan --input /input --work /app/work

Requires a source-reviewed plan for a completed scientific presentation. Without
one, an explicitly marked draft and partial status are produced. PDF fallback is
from the same plan and never claimed as a native Office rendering.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slide_core import (  # noqa
    artifact, build_deck, build_result, check_deck, diff_deck, find_template,
    iter_files, load_case, mirror, preview_fallback, render_pptx, sha256,
    validate_plan, write_json,
)
from materials import index_material  # noqa
from make_plan import make_plan  # noqa

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def fail(output: str, case_id: str, contract: Any, message: str) -> int:
    result = build_result(case_id, contract, {"status": "failed", "summary": message,
                                            "artifacts": [], "sources": [], "uncertainty": [message],
                                            "changes": [], "limitations": ["no usable presentation plan"],
                                            "qa": {"failed": 1}, "deck": {"slides": 0}})
    write_json(os.path.join(output, "result.json"), result)
    print(message)
    return 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--plan", default=None)
    parser.add_argument("--template", default=None)
    parser.add_argument("--source-deck",default=None,help="Preserve original native content while migrating to actual target template")
    parser.add_argument("--base-deck", default=None, help="original deck to preserve and diff when editing")
    parser.add_argument("--stage", choices=["plan", "render", "auto"], default="auto")
    parser.add_argument("--max-slides", type=int, default=8)
    parser.add_argument("--title", default="科研汇报")
    parser.add_argument("--preview", choices=["auto", "always", "never"], default="auto")
    parser.add_argument("--version", default="v001")
    parser.add_argument("--no-mirror", action="store_true")
    args = parser.parse_args()
    if args.source_deck:
        from adapt_workflow import execute
        try:
            return execute(args)
        except Exception as exc:
            meta=load_case(args.input)
            return fail(args.output,meta["case_id"],meta["contract"],"native adaptation failed: "+str(exc))
    started = time.time()
    input_root = os.path.abspath(args.input)
    output_root = os.path.abspath(args.output)
    work = os.path.abspath(args.work)
    for directory in (output_root, work):
        os.makedirs(directory, exist_ok=True)
    meta = load_case(input_root)
    try:
        template = find_template(input_root, args.template)
    except (ValueError,OSError) as exc:
        return fail(output_root,meta["case_id"],meta["contract"],str(exc))
    if args.base_deck and not os.path.isfile(args.base_deck):
        return fail(output_root, meta["case_id"], meta["contract"], "requested base deck does not exist")
    if not template:
        return fail(output_root,meta["case_id"],meta["contract"],"A real target template is required for template adaptation")
    if args.base_deck and os.path.realpath(args.base_deck)!=os.path.realpath(template):
        return fail(output_root,meta["case_id"],meta["contract"],"Different source deck and target template: extract a source-bound content plan and rebuild on target template; --base-deck only edits within the same template")
    plan_path = args.plan or os.path.join(work, "deck_plan.json")
    material_index_path = os.path.join(work, "material_index.json")
    write_json(material_index_path, index_material(input_root))
    if template:
        from slide_core import template_report
        write_json(os.path.join(work, "template_report.json"), template_report(template))
    if args.plan:
        if not os.path.isfile(args.plan):
            return fail(output_root, meta["case_id"], meta["contract"], "plan file does not exist: " + args.plan)
        try:
            plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        except Exception as exc:
            return fail(output_root, meta["case_id"], meta["contract"], "invalid plan JSON: %s" % exc)
        mode = "source_reviewed_plan"
    else:
        plan = make_plan(input_root, args.max_slides, args.title)
        mode = "draft_from_sources"
        write_json(plan_path, plan)
    plan["version"] = args.version if args.version != "v001" else plan.get("version", args.version)
    if template:
        plan["template_path"] = template
    if args.stage == "plan":
        validation=validate_plan(plan)
        print(json.dumps({"stage": "plan", "plan": plan_path, "validation": validation}, ensure_ascii=False))
        return 0 if validation["valid"] else 2
    constraints=meta.get("constraints")
    if isinstance(constraints,dict):
        if isinstance(constraints.get("max_slides"),int):
            plan["max_slides"]=min(plan.get("max_slides",constraints["max_slides"]),constraints["max_slides"])
        if isinstance(constraints.get("slide_count"),int) and len(plan.get("slides",[]))!=constraints["slide_count"]:
            return fail(output_root,meta["case_id"],meta["contract"],"fixed slide_count differs from plan")
    validation = validate_plan(plan)
    if not validation["valid"]:
        return fail(output_root, meta["case_id"], meta["contract"], "invalid plan: " + "; ".join(validation["errors"]))
    # Contract-filled partial early, before expensive office conversion.
    write_json(os.path.join(work, "plan_validation.json"), validation)
    deck_path = os.path.join(output_root, "deck_%s.pptx" % plan["version"])
    if any(p and os.path.realpath(p)==os.path.realpath(deck_path) for p in (template,args.base_deck)):
        return fail(output_root,meta["case_id"],meta["contract"],"output must not overwrite original template or starting deck")
    try:
        build = build_deck(plan, input_root, deck_path, template, args.base_deck)
    except Exception as exc:
        return fail(output_root, meta["case_id"], meta["contract"], "PPTX generation failed: %s" % exc)
    print("editable deck: %s (%d slides)" % (deck_path, validation["slide_count"]))
    render = render_pptx(deck_path, os.path.join(work, "office_home"), output_root)
    if not render.get("native_export") and args.preview != "never":
        fallback_pdf = os.path.join(output_root, "slides_preview.pdf")
        fallback = preview_fallback(plan, fallback_pdf)
        render.update(fallback)
    render_files = [render.get("pdf"), render.get("preview_pdf")]

    plan_copy = os.path.join(output_root, "deck_plan.json")
    write_json(plan_copy, plan)
    evidence_map_path = os.path.join(output_root, "slide_evidence_map.json")
    mapping = {"case_id": meta["case_id"], "deck_version": plan["version"],
               "template": {"path": template, "sha256": sha256(template) if template else None},
               "slides": [{**s, "slide_index": i + 1,
                           "evidence": [dict(e, source_exists=os.path.isfile(os.path.join(input_root, e["path"])) if e.get("path") and not os.path.isabs(e["path"]) else (os.path.isfile(e["path"]) if e.get("path") else None)) for e in s.get("evidence", [])]}
                          for i, s in enumerate(plan.get("slides", []))]}
    from evidence import check_evidence
    evidence_audit = check_evidence(plan, input_root)
    mapping["evidence_audit"] = evidence_audit
    mapping["source_table_cells"]=[{"slide_index":s["slide_index"],"cells":s.get("table_cells",[])} for s in build["slides"] if s.get("table_cells")]
    write_json(evidence_map_path, mapping)
    diff = diff_deck(args.base_deck, deck_path)
    diff_path = os.path.join(output_root, "revision_diff.json")
    write_json(diff_path, diff)
    checks = check_deck(deck_path, plan, render, input_root)
    checks.append({"name": "evidence_mapping", "status": evidence_audit["status"],
                   "count": validation["evidence_count"], "matched_quotes": evidence_audit["matched_quotes"],
                   "issues": validation["warnings"] + evidence_audit["issues"]})
    if os.path.isfile(os.path.join(os.path.dirname(__file__), "domain_rules.py")):
        from domain_rules import audit_deck
        checks.extend(audit_deck(plan, input_root, deck_path, render))
    from format_rules import audit_format
    checks.extend(audit_format(deck_path,plan))
    passed = sum(c["status"] == "pass" for c in checks)
    warned = sum(c["status"] == "warn" for c in checks)
    failed = sum(c["status"] == "fail" for c in checks)
    qa_path = os.path.join(output_root, "qa_report.json")
    write_json(qa_path, {"checks": checks, "passed": passed, "warned": warned, "failed": failed,
                         "plan_validation": validation, "render": render})
    artifacts = [artifact(deck_path, "editable_presentation", output_root),
                 artifact(evidence_map_path, "slide_evidence_map", output_root),
                 artifact(plan_copy, "slide_plan", output_root),
                 artifact(diff_path, "revision_record", output_root),
                 artifact(qa_path, "qa_report", output_root)]
    if render.get("native_export") and render.get("pdf"):
        artifacts.append(artifact(render["pdf"], "native_export_pdf", output_root))
    elif render.get("preview_pdf"):
        artifacts.append(artifact(render["preview_pdf"], "preview_pdf_not_native_office", output_root))
    for png in render.get("preview_png", [])[:20]:
        artifacts.append(artifact(png, "preview_png", output_root))
    sources = [{"path": os.path.relpath(p, input_root).replace("\\", "/"), "sha256": sha256(p),
                "bytes": os.path.getsize(p)} for p in iter_files(input_root) if os.path.getsize(p) < 50_000_000]
    uncertainty = list(validation["warnings"])
    if not render.get("native_export"):
        uncertainty.append(render.get("error", "") or "no native Office export; preview is generated from plan")
        uncertainty.append("preview is not a native PowerPoint/LibreOffice rendering and does not certify final template appearance")
    if not template:
        uncertainty.append("no input template attached; default PowerPoint master used, institution-specific compliance not claimed")
    status = "partial" if failed or warned or validation["warnings"] or mode == "draft_from_sources" or str(plan.get("status","")).startswith("draft") or not render.get("native_export") else "success"
    context = {
        "status": status,
        "summary": "%d slides, %d source references, %d/%d checks pass" % (validation["slide_count"], validation["evidence_count"], passed, len(checks)),
        "artifacts": artifacts,
        "sources": sources,
        "evidence_map": os.path.basename(evidence_map_path),
        "deck": {"path": os.path.basename(deck_path), "slides": validation["slide_count"], "version": plan["version"],
                 "masters": build["master_preserved"], "editable": True,
                 "layout_reports": build["slides"], "dimensions_in": build["dimensions_in"]},
        "template": {"provided": bool(template), "path": template, "sha256": sha256(template) if template else None},
        "render": render,
        "versions": {"current": plan["version"], "diff": os.path.basename(diff_path),
                     "before": diff["before_sha256"], "after": diff["after_sha256"]},
        "uncertainty": uncertainty,
        "limitations": ["technical file and geometry checks do not certify the scientific quality of the presentation",
                        "no paper result, chart or note was generated beyond the supplied plan"],
        "changes": [{"action": "generated_editable_deck", "reason": "source-reviewed slide plan" if mode == "source_reviewed_plan" else "material-indexed draft"},
                    {"action": "Inserted supplied visual assets" if any(s.get("visual") for s in plan["slides"]) else "No visual assets inserted", "reason": "preserve source figure identity"},
                    {"action": "recorded_evidence_and_revision", "changed_slide_count": len(diff["changed_slides"])}],
        "qa": {"passed": passed, "warned": warned, "failed": failed, "report": os.path.basename(qa_path)},
        "self_check": {
            "paper_narrative": {"slide_count": validation["slide_count"], "roles": [s.get("role") for s in plan["slides"]]},
            "page_structure": {"titles": [s["title"] for s in plan["slides"]]},
            "figure_references": {"count": validation["evidence_count"], "map": os.path.basename(evidence_map_path)},
            "speaker_logic": {"notes_present": next((c.get("with_notes") for c in checks if c["name"] == "speaker_notes"), 0)},
            "template_constraints": {"master_preserved": bool(template)},
            "export_render": {"native": bool(render.get("native_export")), "preview": bool(render.get("preview_pdf"))},
        },
    }
    from format_rules import build_result as checked_result
    result = checked_result(meta["case_id"], meta["contract"], context,plan.get('contract_values'))
    result_path = os.path.join(output_root, "result.json")
    write_json(result_path, result)
    manifest_path = os.path.join(output_root, "run_manifest.json")
    write_json(manifest_path, {"case_id": meta["case_id"], "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
                               "duration_s": round(time.time() - started, 2), "python": sys.version.split()[0],
                               "platform": platform.platform(), "plan": plan_path, "mode": mode,
                               "render_native": bool(render.get("native_export")), "artifacts": artifacts, "inputs": sources})
    if not args.no_mirror:
        mirrored = mirror([result_path, qa_path, plan_copy, evidence_map_path, diff_path, manifest_path, deck_path] + render_files + render.get("preview_png", []), output_root)
        if mirrored:
            print("mirrored files to %s" % mirrored)
    print("checks: %d pass, %d warn, %d fail" % (passed, warned, failed))
    print("renderer: %s" % ("native Office" if render.get("native_export") else "plan preview fallback"))
    print("outputs: %s" % output_root)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
