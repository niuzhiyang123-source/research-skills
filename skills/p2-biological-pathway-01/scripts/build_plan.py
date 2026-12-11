"""Create or repair a source-bound schematic plan.

    python scripts/build_plan.py --input /input --output /app/work/plan.json
    python scripts/build_plan.py --material notes.txt --output plan.json
    python scripts/build_plan.py --validate --input /input --output /app/work/plan.json

The deterministic extractor is a scaffold: for scientific figures, an agent should
read the actual paper/material and revise entities, relations and source locators
before rendering. Every entity editable plan must have a real source locator.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schematic_core import (  # noqa
    iter_files, load_case, normalize_id, read_text, sha256_file,
    source_locator, validate_plan, write_json,
)


def task_text(input_root: str) -> Tuple[str, str]:
    path = os.path.join(input_root, "task.md")
    if os.path.isfile(path):
        return read_text(path), path
    for name in ("task.txt", "instructions.md", "prompt.md"):
        candidate = os.path.join(input_root, name)
        if os.path.isfile(candidate):
            return read_text(candidate), candidate
    return "", path


def text_sources(input_root: str) -> List[str]:
    suffixes = {".md", ".txt", ".tex", ".json", ".csv", ".tsv", ".pdf", ".docx", ".xlsx", ".xlsm"}
    files = iter_files(input_root, suffixes)
    return [p for p in files if Path(p).name not in {"task.md", "task.txt", "instructions.md", "prompt.md", "case.json", "schematic_plan.json"}]


def find_source(query: str, files: Sequence[str], input_root: str) -> Dict[str, Any]:
    normalized = query.lower().strip()
    best: Tuple[int, str, str, int] | None = None
    for path in files:
        text = read_text(path)
        if normalized and normalized in text.lower():
            start = text.lower().index(normalized)
            score = len(query) + 10
            if best is None or score > best[0]:
                quote = text.splitlines()[text[:start].count("\n")][:200] if text else ""
                best = (score, path, quote, start)
        if best is None and normalized and normalized in Path(path).name.lower():
            best = (1, path, Path(path).name, 0)
    if best:
        return source_locator(best[1], input_root, best[2], best[3])
    if files:
        return source_locator(files[0], input_root, "source file supplied; exact term span not found", None)
    return {"path": "missing_material", "quote": "no material found", "char_start": None, "sha256": None}


def parse_entities_json(data: Any, input_root: str, files: Sequence[str]) -> List[Dict[str, Any]]:
    raw = data if isinstance(data, list) else data.get("entities", data.get("nodes", []))
    entities = []
    used = set()
    for i, item in enumerate(raw):
        if isinstance(item, str):
            item = {"label": item}
        label = str(item.get("label", item.get("name", item.get("text", "")))).strip()
        if not label:
            continue
        eid = normalize_id(str(item.get("id", label)))
        base = eid
        count = 2
        while eid in used:
            eid = f"{base}_{count}"
            count += 1
        used.add(eid)
        source = item.get("source") or find_source(label, files, input_root)
        entities.append({"id": eid, "label": label, "kind": item.get("kind", item.get("type", "process")),
                         "detail": item.get("detail", ""), "stage": item.get("stage"),
                         "source": source})
    return entities


def parse_relations_json(data: Any, entities: Sequence[Dict[str, Any]], input_root: str, files: Sequence[str]) -> List[Dict[str, Any]]:
    raw = data if isinstance(data, list) else data.get("relations", data.get("edges", []))
    ids = {e["id"] for e in entities}
    by_label = {e["label"].lower(): e["id"] for e in entities}
    result = []
    for i, item in enumerate(raw):
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            source, target, relation, label = item[0], item[1], "sequence", item[2] if len(item) > 2 else ""
        elif isinstance(item, dict):
            source = item.get("source", item.get("from", item.get("src", "")))
            target = item.get("target", item.get("to", item.get("dst", "")))
            relation = item.get("relation", item.get("type", "sequence"))
            label = item.get("label", "")
        else:
            continue
        source = str(source)
        target = str(target)
        source = source if source in ids else by_label.get(source.lower(), normalize_id(source))
        target = target if target in ids else by_label.get(target.lower(), normalize_id(target))
        result.append({"source": source, "target": target, "relation": relation, "label": str(label),
                       "evidence": (item.get("evidence") if isinstance(item, dict) else None) or find_source(f"{source} {target}", files, input_root)})
    return result


def infer(title: str, text: str, files: Sequence[str], input_root: str) -> Dict[str, Any]:
    """Generic conservative scaffold: the first text lines become candidate steps.

    It does not invent gene names, concentrations, time points, concentrations or
    causal arrows. Sentence-level causal markers are extracted only when explicit.
    """
    material = next((p for p in files if p.lower().endswith((".md", ".txt", ".tex"))), None)
    if not files:
        return {"title": title, "entities": [], "relations": [], "layout": {},
                "sources": [], "material_warnings": ["no source material supplied; task wording alone is not a scientific source"],
                "rationale": ["instructions alone must not be converted into invented scientific entities"]}
    if material:
        raw = read_text(material)
    else:
        raw = text
    raw = raw.replace("\r", "")
    if raw and raw.count("�") / len(raw) > 0.12:
        return {"title": title, "entities": [], "relations": [], "layout": {}, "sources": [],
                "material_warnings": ["text extraction is largely unreadable; use the provided PDF renderer/OCR and inspect the original page"],
                "rationale": ["refuse to treat replacement glyphs as scientific labels"]}
    entities = []
    for candidate in files:
        if candidate.lower().endswith(".json"):
            try:
                data = json.loads(read_text(candidate))
                entities = parse_entities_json(data, input_root, files)
                if entities:
                    relations = parse_relations_json(data, entities, input_root, files)
                    return {"title": title or data.get("title", ""), "entities": entities, "relations": relations,
                            "layout": {"width_mm": data.get("width_mm", 180), "orientation": data.get("orientation", "horizontal")},
                            "sources": [{"path": os.path.relpath(p, input_root), "sha256": sha256_file(p)} for p in files]}
            except Exception:
                continue
    # Keep explicit heading/list items rather than noun extraction inventions.
    candidates = []
    for line in raw.splitlines():
        clean = re.sub(r"^\s*(?:[-*+] |\d+[.)] |#{1,6} )", "", line).strip()
        if 2 <= len(clean) <= 48 and not clean.startswith(("#", "任务", "请", "要求", "目标")):
            candidates.append(clean)
        if len(candidates) >= 7:
            break
    if not candidates:
        candidates = [raw[:35].strip() or "未提供实体"]
    used = set()
    for i, label in enumerate(candidates):
        eid = f"step_{i + 1}"
        entities.append({"id": eid, "label": label, "kind": "process", "source": source_locator(material or "", input_root, label) if material else {}})
    relations = []
    # Text order does not support biological causality. Agent supplies verified edges.
    return {"title": title, "entities": entities, "relations": relations,
            "layout": {"width_mm": 180, "orientation": "horizontal"},
            "sources": [{"path": os.path.relpath(p, input_root), "sha256": sha256_file(p)} for p in files],
            "status": "draft_from_material", "rationale": ["Candidate labels only; no causal edges inferred from text order"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="/input")
    parser.add_argument("--material", action="append", default=[])
    parser.add_argument("--output", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--require-sources", action="store_true")
    parser.add_argument("--allow-empty", action="store_true", help="write a validation report without failing")
    args = parser.parse_args()
    input_root = os.path.abspath(args.input)
    text, task_path = task_text(input_root)
    if args.material:
        files = [os.path.abspath(p) for p in args.material]
    else:
        files = text_sources(input_root)
    if os.path.isfile(args.output) and args.validate:
        plan = json.loads(Path(args.output).read_text(encoding="utf-8"))
    else:
        plan = infer(args.title, text, files, input_root)
        plan.setdefault("version", 1)
        plan["source_files"] = [{"path": p, "sha256": sha256_file(p)} for p in files]
        plan["task_source"] = task_path
        plan["status"] = "draft_needs_agent_verification"
        write_json(args.output, plan)
    report = validate_plan(plan, require_sources=args.require_sources)
    report["plan"] = args.output
    report["files"] = files
    report["plan_status"] = plan.get("status", "draft")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["valid"] or args.allow_empty else 2


if __name__ == "__main__":
    raise SystemExit(main())
