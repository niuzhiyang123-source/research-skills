"""Entry point: read the case, plan the figure, render it, verify and report.

Usage (platform paths shown; local paths work the same way):

    python -B scripts/run.py --stage plan
    python -B scripts/run.py --stage render --plan /app/work/plan.json
    python -B scripts/run.py --stage auto

Exit codes: 0 = complete, 1 = partial (some panels or checks failed), 2 = cannot proceed.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from figkit import (  # noqa: E402
    Table,
    infer_plan,
    iter_files,
    load_case,
    load_tables,
    read_text,
    rel,
    sha256_file,
    deep_find,
)
from qa_export import (  # noqa: E402
    artifact_entry,
    build_result,
    check_evidence,
    check_grayscale,
    check_overflow,
    check_pdf,
    check_png,
    check_svg,
    check_units,
    self_check,
    write_json,
)
from render import render_figure  # noqa: E402
from figkit import PALETTES  # noqa: E402


def log(message: str) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(message, flush=True)


def find_task_text(input_root: str) -> str:
    chunks: List[str] = []
    priority = ["task.md", "task.txt", "instructions.md", "prompt.md", "README.md"]
    for name in priority:
        path = os.path.join(input_root, name)
        if os.path.isfile(path):
            chunks.append(read_text(path))
    if not chunks:
        for path in iter_files(input_root):
            if path.lower().endswith((".md", ".txt")) and os.path.getsize(path) < 200_000:
                chunks.append(read_text(path))
    return "\n\n".join(chunks)


def infer_size(task_text: str, constraints: Any) -> Tuple[List[float], int]:
    size = [180.0, 110.0]
    dpi = 300
    lowered = task_text.lower()
    single = any(word in lowered for word in ("single column", "单栏", "1 column", "one column"))
    double = any(word in lowered for word in ("double column", "双栏", "two column", "full width"))
    if single and not double:
        size = [88.0, 70.0]
    explicit = re.search(r"(\d{2,3})\s*(?:mm)?\s*[x\u00d7]\s*(\d{2,3})\s*mm", task_text)
    if explicit:
        width, height = float(explicit.group(1)), float(explicit.group(2))
        if 40 <= width <= 250 and 30 <= height <= 250:
            size = [width, height]
    else:
        match = re.search(r"(\d{2,3})\s*mm", task_text)
        if match:
            width = float(match.group(1))
            if 40 <= width <= 250:
                size[0] = width
                if double:
                    size[1] = round(width * 0.62, 1)
    match = re.search(r"(\d{3,4})\s*dpi", lowered)
    if match:
        dpi = int(match.group(1))
    if isinstance(constraints, dict):
        for key in ("size_mm", "size", "figure_size"):
            value = constraints.get(key)
            if isinstance(value, (list, tuple)) and len(value) == 2:
                size = [float(value[0]), float(value[1])]
        if isinstance(constraints.get("dpi"), (int, float)):
            dpi = int(constraints["dpi"])
    return size, dpi


def summarize_plan(plan: Dict[str, Any]) -> str:
    lines = ["figure: %s" % plan.get("figure_id", "fig1")]
    for panel in plan.get("panels", []):
        lines.append(
            "  panel %s: kind=%s table=%s x=%s y=%s series=%s error=%s"
            % (
                panel.get("panel_id"),
                panel.get("kind"),
                panel.get("table"),
                panel.get("x"),
                ",".join(panel.get("y", [])),
                panel.get("series"),
                panel.get("error"),
            )
        )
    for note in plan.get("rationale", []):
        lines.append("  why: %s" % note)
    return "\n".join(lines)


def register_tables(tables: Sequence[Table]) -> Dict[str, Table]:
    registry: Dict[str, Table] = {}
    for idx, table in enumerate(tables):
        key = table.id
        if key in registry:
            key = "%s_%d" % (key, idx)
            table.id = key
        registry[key] = table
    return registry


def mirror(paths: Sequence[str], output_root: str) -> Optional[str]:
    """Mirror result files into a sibling 'outputs' directory when present.

    The verifier accepts several output roots; writing to the declared one and
    mirroring into the sibling keeps both conventions satisfied.
    """
    parent = os.path.dirname(os.path.abspath(output_root.rstrip("/\\")))
    sibling = os.path.join(parent, "outputs")
    if os.path.abspath(sibling) == os.path.abspath(output_root):
        return None
    try:
        os.makedirs(sibling, exist_ok=True)
        for path in paths:
            target = os.path.join(sibling, os.path.basename(path))
            shutil.copyfile(path, target)
        return sibling
    except Exception:
        return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build an auditable scientific data figure.")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--stage", choices=["auto", "plan", "render"], default="auto")
    parser.add_argument("--plan", default=None)
    parser.add_argument("--style", default=None, help="JSON file with palette/size_mm/dpi/font overrides")
    parser.add_argument("--size", default=None, help="WIDTHxHEIGHT in mm")
    parser.add_argument("--dpi", type=int, default=None)
    parser.add_argument("--no-mirror", action="store_true")
    args = parser.parse_args(argv)

    started = time.time()
    input_root = os.path.abspath(args.input)
    output_root = os.path.abspath(args.output)
    work_root = os.path.abspath(args.work)
    os.makedirs(output_root, exist_ok=True)
    os.makedirs(work_root, exist_ok=True)

    files = iter_files(input_root) if os.path.isdir(input_root) else []
    if not files:
        log("ERROR: no input files under %s" % input_root)
        return 2

    meta = load_case(input_root)
    case_id = meta["case_id"]
    task_text = find_task_text(input_root)
    size, dpi = infer_size(task_text, meta.get("constraints"))
    if args.size:
        width, _, height = args.size.partition("x")
        size = [float(width), float(height or 110)]
    if args.dpi:
        dpi = args.dpi

    data_files = [p for p in files if os.path.splitext(p)[1].lower() in {".csv", ".tsv", ".xlsx", ".xlsm", ".json"}]
    tables = load_tables(data_files)
    registry = register_tables(tables)
    log("case: %s" % case_id)
    log("inputs: %d files, %d table(s)" % (len(files), len(registry)))
    for table in registry.values():
        log("  table %s: %d rows, %d numeric columns (%s)"
            % (table.id, len(table.rows), len(table.numeric_columns()), rel(table.path, input_root)))

    plan_path = args.plan or os.path.join(work_root, "plan.json")
    if args.plan and os.path.isfile(args.plan):
        with open(args.plan, "r", encoding="utf-8") as fh:
            plan = json.load(fh)
        log("plan: loaded %s" % args.plan)
    else:
        plan = infer_plan(list(registry.values()), task_text, case_id, size)
        plan["style"]["dpi"] = dpi
        write_json(plan_path, plan)
        log("plan: inferred -> %s" % plan_path)

    plan.setdefault("style", {})
    plan["style"]["size_mm"] = plan["style"].get("size_mm") or size
    plan["style"]["dpi"] = plan.get("style", {}).get("dpi") or dpi
    if args.style and os.path.isfile(args.style):
        with open(args.style, "r", encoding="utf-8") as fh:
            overrides = json.load(fh)
        allowed = {"palette", "size_mm", "dpi", "font"}
        plan["style"].update({k: v for k, v in overrides.items() if k in allowed})
        log("style: applied %s" % ", ".join(sorted(allowed & set(overrides))))
    if args.size:
        plan["style"]["size_mm"] = size
    if args.dpi:
        plan["style"]["dpi"] = dpi
    log(summarize_plan(plan))

    if args.stage == "plan":
        log("stage=plan: inspect or edit %s, then run --stage render" % plan_path)
        return 0

    if not plan.get("panels"):
        result = build_result(
            case_id,
            meta.get("contract"),
            {
                "status": "failed",
                "summary": "No tabular input could be read; no figure was produced.",
                "artifacts": [],
                "uncertainty": ["no numeric table found under %s" % input_root],
                "limitations": ["cannot plot without source data"],
                "changes": [],
                "qa": {"passed": 0, "warned": 0, "failed": 1},
            },
        )
        write_json(os.path.join(output_root, "result.json"), result)
        log("ERROR: no numeric table found; result.json marks the failure")
        return 2

    plan_copy = os.path.join(output_root, "figure_plan.json")
    write_json(plan_copy, plan)

    figure_dir = os.path.join(output_root, "figures")
    render_report = render_figure(plan, registry, figure_dir, all_text=task_text)
    log("rendered: %s" % ", ".join(os.path.basename(p) for p in render_report["files"].values()))

    labels = []
    for panel in plan["panels"]:
        labels.append(panel.get("x_label") or "")
        if panel.get("kind") == "heatmap":
            labels.extend(panel.get("y") or [])
        else:
            labels.append(panel.get("y_label") or "")
    svg_check = check_svg(render_report["files"]["svg"], labels)
    pdf_check = check_pdf(render_report["files"]["pdf"], labels)
    png_check = check_png(render_report["files"]["png"], int(plan["style"]["dpi"]))
    evidence_check = check_evidence(render_report["elements"], plan["panels"])
    units_check = check_units(plan["panels"])
    palette = PALETTES.get(plan["style"].get("palette", "okabe_ito"), PALETTES["okabe_ito"])
    used_colors = 1
    for panel in plan["panels"]:
        series_name = panel.get("series")
        table = registry.get(panel.get("table"))
        if series_name and table is not None:
            used_colors = max(used_colors, len(table.distinct(series_name)))
    gray_check = check_grayscale(palette[:used_colors], secondary=used_colors >= 4)
    overflow_check = check_overflow(render_report["clipped_text"])

    checks = [svg_check, pdf_check, png_check, evidence_check, units_check, gray_check, overflow_check]
    passed = sum(1 for c in checks if c["status"] == "pass")
    warned = sum(1 for c in checks if c["status"] == "warn")
    failed = sum(1 for c in checks if c["status"] == "fail")

    qa_path = os.path.join(output_root, "qa_report.json")
    write_json(qa_path, {"checks": checks, "passed": passed, "warned": warned, "failed": failed})

    evidence_path = os.path.join(output_root, "figure_map.json")
    write_json(
        evidence_path,
        {
            "figure": plan.get("figure_id", "fig1"),
            "case_id": case_id,
            "panels": render_report["panels"],
            "elements": render_report["elements"],
            "notes": [
                "each element records the source table, data row and column",
                "row numbers are 1-based over data rows after the header",
            ],
        },
    )

    artifacts = [
        artifact_entry(render_report["files"]["svg"], "editable_source", root=output_root),
        artifact_entry(render_report["files"]["pdf"], "export_pdf", root=output_root),
        artifact_entry(render_report["files"]["png"], "export_png", root=output_root),
        artifact_entry(evidence_path, "evidence_map", root=output_root),
        artifact_entry(plan_copy, "figure_plan", root=output_root),
        artifact_entry(qa_path, "qa_report", root=output_root),
    ]
    sources = [
        {"path": rel(path, input_root), "sha256": sha256_file(path), "bytes": os.path.getsize(path)}
        for path in files
        if os.path.getsize(path) < 50_000_000
    ]

    manifest_path = os.path.join(output_root, "run_manifest.json")
    manifest = {
        "case_id": case_id,
        "command": " ".join(sys.argv),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "duration_s": round(time.time() - started, 2),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "plan": os.path.basename(plan_copy),
        "artifacts": artifacts,
        "inputs": sources,
    }
    write_json(manifest_path, manifest)
    artifacts.append(artifact_entry(manifest_path, "run_manifest", root=output_root))

    uncertainty: List[str] = list(render_report["warnings"])
    missing_cells = 0
    for table in registry.values():
        numeric_names = {c["name"] for c in table.numeric_columns()}
        for ri, row in enumerate(table.rows):
            for name in numeric_names:
                raw = row.get(name)
                if raw is not None and str(raw).strip() and table.parsed[ri].get(name) is None:
                    missing_cells += 1
    if missing_cells:
        uncertainty.append("%d numeric cell(s) carried no parsable value and were skipped" % missing_cells)
    if render_report["failed_panels"]:
        uncertainty.append("panels failed: %s" % json.dumps(render_report["failed_panels"], ensure_ascii=False))
    if warned:
        uncertainty.append("%d checks returned warnings; see qa_report.json" % warned)
    if not evidence_check.get("with_source"):
        uncertainty.append("no element could be traced to a source column")

    limitations = []
    if meta.get("constraints"):
        limitations.append("layout follows the task text; constraints object used where readable")
    limitations.append("statistical tests are not performed; error bars show source values only")

    ctx = {
        "status": "success" if not failed and not render_report["failed_panels"] else "partial",
        "summary": "%d panel(s), %d traced elements, %d/%d checks passed."
        % (len(plan["panels"]), len(render_report["elements"]), passed, len(checks)),
        "artifacts": artifacts,
        "figure": {
            "plan": os.path.basename(plan_copy),
            "evidence_map": os.path.basename(evidence_path),
            "panels": len(plan["panels"]),
            "size_mm": plan["style"]["size_mm"],
            "dpi": plan["style"]["dpi"],
            "font": render_report.get("font"),
        },
        "evidence_map": os.path.basename(evidence_path),
        "sources": sources,
        "uncertainty": uncertainty,
        "limitations": limitations,
        "changes": [
            "inferred figure plan from task text and table shape: %s" % "; ".join(plan.get("rationale", [])),
            "rendered with matplotlib; SVG keeps text as <text>, PDF embeds fonts",
            "exported SVG, PDF and PNG from the same figure object",
        ],
        "qa": {"passed": passed, "warned": warned, "failed": failed, "report": os.path.basename(qa_path)},
        "self_check": self_check(svg_check, pdf_check, evidence_check, units_check, overflow_check, plan["panels"]),
        "output_root": output_root,
    }

    result_path = os.path.join(output_root, "result.json")
    result = build_result(case_id, meta.get("contract"), ctx)
    if result.get("unresolved_fields") and result.get("status") == "success":
        result["status"] = "partial"
    write_json(result_path, result)

    if not args.no_mirror:
        mirrored = mirror(
            [result_path, qa_path, evidence_path, plan_copy, manifest_path]
            + list(render_report["files"].values()),
            output_root,
        )
        if mirrored:
            log("mirrored result files to %s" % mirrored)

    log("checks: %d pass, %d warn, %d fail" % (passed, warned, failed))
    for check in checks:
        if check["status"] != "pass":
            log("  %s: %s" % (check["name"], "; ".join(check.get("issues", []))[:300]))
    log("outputs: %s" % output_root)

    if failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
