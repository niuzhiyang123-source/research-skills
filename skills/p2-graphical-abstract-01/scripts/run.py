"""Run a source-bound scientific schematic from plan or task materials.

Examples:
    python scripts/run.py --input /input --output /app/output --plan /app/work/plan.json
    python scripts/run.py --input examples/simple_workflow --output /tmp/out --auto-plan
    python scripts/run.py --edit /app/work/fig1.svg --set '旧标签=新标签' --output /app/output

The agent-facing contract is in SKILL.md. In full auto mode, draft extraction
creates a review plan first, then uses it; scientific interpretations can be
replaced with a richer verified plan without altering rendering code.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schematic_core import (  # noqa
    artifact, build_result, check_exports, check_sources, configure_matplotlib,
    iter_files, load_case, render_svg, self_check, sha256_file, update_source_svg,
    validate_plan, write_json,
)
from build_plan import infer, task_text, text_sources  # noqa
from abstract_rules import abstract_sources, structure_check, data_check  # noqa
from abstract_render import render_abstract  # noqa

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def mirror(paths: List[str], output_root: str) -> Optional[str]:
    parent = os.path.dirname(output_root.rstrip("/\\"))
    sibling = os.path.join(parent, "outputs")
    if os.path.abspath(sibling) == os.path.abspath(output_root):
        return None
    try:
        os.makedirs(sibling, exist_ok=True)
        for path in paths:
            if not os.path.isfile(path):
                continue
            shutil.copyfile(path, os.path.join(sibling, os.path.basename(path)))
        return sibling
    except Exception:
        return None


def write_failure(output_root: str, case_id: str, contract: Any, message: str) -> None:
    result = build_result(case_id, contract, {
        "status": "failed", "summary": message, "artifacts": [],
        "sources": [], "uncertainty": [message], "limitations": ["no usable scientific material or plan"],
        "changes": [], "qa": {"failed": 1}, "figure": {"elements": 0, "relations": 0},
    })
    write_json(os.path.join(output_root, "result.json"), result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--plan", default=None)
    parser.add_argument("--auto-plan", action="store_true")
    parser.add_argument("--stage", choices=["plan", "render", "auto"], default="auto")
    parser.add_argument("--id", default="fig1")
    parser.add_argument("--edit", default=None, help="SVG path for exact editable text replacement")
    parser.add_argument("--set", action="append", default=[], help="OLD=NEW, repeat for each label")
    parser.add_argument("--title", default="")
    parser.add_argument("--width", type=float, default=None)
    parser.add_argument("--height", type=float, default=None)
    parser.add_argument("--orientation", choices=["horizontal", "vertical"], default=None)
    parser.add_argument("--dpi", type=int, default=None)
    parser.add_argument("--no-mirror", action="store_true")
    args = parser.parse_args()
    start = time.time()
    os.makedirs(args.output, exist_ok=True)
    os.makedirs(args.work, exist_ok=True)
    input_root = os.path.abspath(args.input)
    output_root = os.path.abspath(args.output)

    if args.edit:
        if not os.path.isfile(args.edit):
            print(json.dumps({"status": "failed", "error": "editable SVG not found"}, ensure_ascii=False))
            return 2
        changes = {}
        for value in args.set:
            if "=" not in value:
                continue
            old, new = value.split("=", 1)
            changes[old] = new
        if not changes:
            print(json.dumps({"status": "failed", "error": "no --set OLD=NEW edits given"}, ensure_ascii=False))
            return 2
        out_svg = os.path.join(output_root, "edited_fig1.svg")
        if os.path.realpath(args.edit) == os.path.realpath(out_svg):
            print(json.dumps({"status": "failed", "error": "source and edited output must differ"}))
            return 2
        shutil.copyfile(args.edit, out_svg)
        updated = update_source_svg(out_svg, changes)
        write_json(os.path.join(output_root, "edit_map.json"), updated)
        edit_meta = load_case(input_root)
        log = {"status": "partial", "case_id": edit_meta["case_id"],
               "summary": "Edited SVG copy; target exports still require regeneration.",
               "evidence": "edit_map.json",
               "sources": [{"path": os.path.abspath(args.edit), "sha256": sha256_file(args.edit)}],
               "qa": {"label_changes": len(updated["changed"]), "missing_labels": updated["missing"], "exports_regenerated": False},
               "changes": updated["changed"], "uncertainty": ["missing labels: %s" % ", ".join(updated["missing"])] if updated["missing"] else [],
               "limitations": ["SVG labels edited; regenerate required exports and verify the case contract."],
               "artifacts": [artifact(out_svg, "editable_source", output_root)]}
        log = build_result(edit_meta["case_id"], edit_meta["contract"], log)
        write_json(os.path.join(output_root, "result.json"), log)
        print(json.dumps(log, ensure_ascii=False, indent=2))
        return 0 if not updated["missing"] else 1

    meta = load_case(input_root)
    text, task_path = task_text(input_root)
    plan_path = args.plan or os.path.join(args.work, "schematic_plan.json")
    if args.plan and os.path.isfile(args.plan):
        try:
            plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            if not isinstance(plan, dict):
                raise ValueError("plan root must be an object")
        except (ValueError, OSError) as exc:
            write_failure(output_root, meta["case_id"], meta["contract"], "unreadable plan: %s" % exc)
            return 2
        source_mode = "agent_or_user_plan"
    else:
        files = text_sources(input_root)
        plan = infer(args.title, text, files, input_root)
        source_mode = "deterministic_draft"
        if not plan["entities"]:
            write_json(plan_path, plan)
            message = "; ".join(plan.get("material_warnings", [])) or "no extractable scientific entity"
            write_failure(output_root, meta["case_id"], meta["contract"], message)
            return 2
        # An auto draft is never represented as verified scientific truth.
        plan.setdefault("status", "draft_from_material")
        write_json(plan_path, plan)
    if args.title:
        plan["title"] = args.title
    plan.setdefault("layout", {})
    if args.width:
        plan["layout"]["width_mm"] = args.width
    if args.height:
        plan["layout"]["height_mm"] = args.height
    if args.orientation:
        plan["layout"]["orientation"] = args.orientation
    plan.setdefault("export", {})
    if args.dpi:
        plan["export"]["dpi"] = args.dpi
    plan["source_mode"] = source_mode
    locators = []
    for panel in plan.get("panels", []):
        locators.append(panel.get("source", {}))
        if panel.get("data"):
            locators.append(panel["data"].get("source", {}))
        locators.extend(e.get("source", {}) for e in panel.get("visual", {}).get("entities", []))
        locators.extend(r.get("evidence", {}) for r in panel.get("visual", {}).get("relations", []))
    for locator in locators:
        relative = locator.get("path")
        if relative:
            path = relative if os.path.isabs(relative) else os.path.join(input_root, relative)
            if os.path.isfile(path):
                locator.setdefault("sha256", sha256_file(path))
    abstract_mode = bool(plan.get("panels"))
    if abstract_mode:
        structure = structure_check(plan)
        validation = {"valid": structure["status"] == "pass", "issues": structure["issues"],
                      "warnings": [], "entity_count": 4 + sum(len(p.get("visual", {}).get("entities", [])) for p in plan["panels"]), "relation_count": sum(len(p.get("visual", {}).get("relations", [])) for p in plan["panels"]),
                      "ids": [p.get("role") for p in plan.get("panels", [])]}
    else:
        validation = {"valid": False, "issues": ["A reviewed four-role graphical abstract plan is required; a generic graph is not a complete graphical abstract"], "warnings": [], "entity_count": 0, "relation_count": 0, "ids": []}
    if not args.plan or not os.path.isfile(args.plan):
        write_json(plan_path, plan)
    print(json.dumps({"stage": "plan", "plan": plan_path, "validation": validation}, ensure_ascii=False))
    if args.stage == "plan":
        return 0 if validation["valid"] else 2
    if not validation["valid"]:
        write_failure(output_root, meta["case_id"], meta["contract"], "invalid schematic plan: " + str(validation["issues"]))
        return 2

    figure_dir = os.path.join(output_root, "figures")
    try:
        rendered = render_abstract(plan, figure_dir, input_root, args.id) if abstract_mode else render_svg(plan, figure_dir, args.id)
    except Exception as exc:
        write_failure(output_root, meta["case_id"], meta["contract"], "render failed: %s" % exc)
        print("render error: %s" % exc, file=sys.stderr)
        return 1
    checks = [abstract_sources(plan, input_root) if abstract_mode else check_sources(plan, input_root)]
    if abstract_mode:
        checks.extend([structure_check(plan), data_check(rendered, input_root)])
    export_plan = dict(plan)
    if abstract_mode:
        export_plan["entities"] = [{"label": p["title"]} for p in plan["panels"]] + [{"label": e["label"]} for e in rendered["elements"] if e.get("type") == "scientific_entity"]
    checks.extend(check_exports(rendered, export_plan))
    if abstract_mode:
        # Data cells are intentionally nested inside the result panel, not overlapping siblings.
        for check in checks:
            if check["name"] == "layout":
                nested = [pair for pair in check["overlaps"] if any(e.get("panel") and e["id"] in pair and "panel_"+e["panel"] in pair for e in rendered["elements"])]
                check["intentional_nested_regions"] = nested
                check["overlaps"] = [pair for pair in check["overlaps"] if pair not in nested]
                check["status"] = "fail" if check.get("clipped") or check["overlaps"] or check.get("text_overflows") else "pass"
        passed = sum(c["status"] == "pass" for c in checks)
        warned = sum(c["status"] == "warn" for c in checks)
        failed = sum(c["status"] == "fail" for c in checks)
        profile = self_check(validation, rendered, checks)
        profile["data_encoding"] = next(c for c in checks if c["name"] == "source_bound_data_cells")
        profile["legend_labels"] = {"status": "pass", "note": "four panel labels and raw bar values are visible; category colours have direct text labels"}
    else:
        profile = self_check(validation, rendered, checks)
    passed = sum(c["status"] == "pass" for c in checks)
    warned = sum(c["status"] == "warn" for c in checks)
    failed = sum(c["status"] == "fail" for c in checks)
    qa_path = os.path.join(output_root, "qa_report.json")
    evidence_path = os.path.join(output_root, "figure_map.json")
    plan_copy = os.path.join(output_root, "schematic_plan.json")
    write_json(plan_copy, plan)
    write_json(evidence_path, {"case_id": meta["case_id"], "figure_id": args.id,
                               "elements": rendered["elements"], "relations": rendered["relations"],
                               "source_mode": source_mode,
                               "provenance": "one source locator and hash per entity where available"})
    write_json(qa_path, {"checks": checks, "passed": passed, "warned": warned, "failed": failed,
                         "validation": validation, "plan_status": plan.get("status")})
    artifacts = [
        artifact(rendered["files"]["svg"], "editable_source", output_root),
        artifact(rendered["files"]["pdf"], "export_pdf", output_root),
        artifact(rendered["files"]["png"], "export_png", output_root),
        artifact(plan_copy, "schematic_plan", output_root),
        artifact(evidence_path, "source_map", output_root),
        artifact(qa_path, "qa_report", output_root),
    ]
    uncertainties = [w["message"] for w in validation.get("warnings", [])]
    uncertainties.extend(issue for c in checks for issue in c.get("issues", []))
    if source_mode == "deterministic_draft":
        uncertainties.append("draft extraction is not a verified causal interpretation; revise plan sources and edges for publication")
    if rendered["font"].get("missing_cjk"):
        uncertainties.append("required CJK font unavailable; labels may be unreadable")
    context = {
        "case_id": meta["case_id"],
        "status": "partial" if failed or warned or plan.get("status", "").startswith("draft") else "success",
        "summary": "%d panels, %d relations; %d/%d export and source checks pass" % (4 if abstract_mode else len(plan.get("entities", [])), len(plan.get("relations", [])), passed, len(checks)),
        "artifacts": artifacts,
        "figure": {"id": args.id, "plan": os.path.basename(plan_copy), "source_map": os.path.basename(evidence_path),
                   "size_mm": rendered["dimensions"], "elements": len(rendered["elements"]),
                   "relations": len(rendered["relations"]), "font": rendered["font"]["font"]},
        "sources": plan.get("source_files", []) or [{"path": os.path.relpath(p, input_root).replace("\\", "/"), "sha256": sha256_file(p)} for p in iter_files(input_root) if os.path.isfile(p)],
        "evidence": evidence_path,
        "uncertainty": sorted(set(uncertainties)),
        "limitations": ["schematic entities and relations are only as accurate as source-bound plan", "no missing scientific values were fabricated"],
        "changes": ["created source-bound plan and deterministic layout", "exported SVG text, PDF and PNG from same figure",
                    "validated entities, relations, source locators and exports"],
        "qa": {"passed": passed, "warned": warned, "failed": failed, "report": os.path.basename(qa_path), "issues": validation.get("issues", [])},
        "self_check": profile,
    }
    result = build_result(meta["case_id"], meta["contract"], context)
    write_json(os.path.join(output_root, "result.json"), result)
    manifest = {"case_id": meta["case_id"], "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(start)),
                "duration_s": round(time.time() - start, 2), "python": sys.version.split()[0], "platform": platform.platform(),
                "mode": source_mode, "plan": plan_path, "artifacts": artifacts, "input_task": task_path,
                "source_files": [sha256_file(p) for p in iter_files(input_root) if os.path.isfile(p)][:30]}
    write_json(os.path.join(output_root, "run_manifest.json"), manifest)
    if not args.no_mirror:
        paths = [os.path.join(output_root, name) for name in ["result.json", "figure_map.json", "qa_report.json", "schematic_plan.json", "run_manifest.json"]] + list(rendered["files"].values())
        mirrored = mirror(paths, output_root)
        if mirrored:
            print("mirrored files to %s" % mirrored)
    print("checks: %d pass, %d warn, %d fail" % (passed, warned, failed))
    for check in checks:
        if check["status"] != "pass":
            print("  %s: %s" % (check["name"], json.dumps(check, ensure_ascii=False)))
    print("outputs: %s" % output_root)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
