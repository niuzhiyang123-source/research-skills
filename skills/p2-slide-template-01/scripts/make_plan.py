"""Create a conservative skeleton and actual material index for a slide plan.

This does not infer scientific results. The agent must replace the skeleton with
source-checked page-level claims, visual references and non-redundant notes.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slide_core import find_template, template_report, write_json  # noqa
from materials import index_material  # noqa


def make_plan(root: str, maximum: int = 8, title: str = "科研汇报（草稿）") -> Dict[str, Any]:
    index = index_material(root)
    source = [s for s in index["sources"] if s.get("readability") == "text" and s.get("text", "").strip()]
    top = [*source, *[s for s in index["sources"] if s.get("type") == "figure_asset"]][:5]
    slides = [{"slide_id": "s001", "role": "cover", "title": title, "claim": "", "bullets": [], "evidence": [],
               "speaker_notes": {"narrative": "说明本次报告范围；材料与页级内容尚未完成独立复核", "transition": "先进入研究主线", "backup": ""}}]
    for idx, record in enumerate(top, 1):
        if len(slides) >= maximum:
            break
        source_id = record["source_id"]
        quote = record.get("text", "").splitlines()[0][:90]
        locator = "%s, %s" % (record["relative_path"], record.get("locator", ""))
        slides.append({"slide_id": "s%03d" % (idx + 1), "role": "draft_material_page",
                       "title": "材料定位：%s" % (record.get("locator") or source_id),
                       "claim": "", "bullets": [{"text": "待依据源材料撰写页级主张", "evidence": [{"source_id": source_id, "path": record["relative_path"], "locator": locator, "quote": quote}]}],
                       "evidence": [{"source_id": source_id, "path": record["relative_path"], "locator": locator}],
                       "speaker_notes": {"narrative": "解释本页证据在主线中的作用，避免重复正文", "transition": "按研究问题与证据链继续", "backup": "补充原材料定位，不补造数值"}})
    if not slides[1:]:
        slides.append({"slide_id": "s002", "role": "limitations", "title": "材料不足，尚未形成汇报", "claim": "",
                       "bullets": ["未找到可读取的研究材料；不补造研究背景、结果或结论"], "evidence": [],
                       "speaker_notes": {"narrative": "说明材料缺口及补齐材料的最小条件", "transition": "待补全后继续", "backup": ""}})
    return {"deck_id": "draft_deck", "title": title, "version": "v001", "status": "draft_needs_agent_verification",
            "audience": "待从 task / case 确定", "duration_minutes": 10, "max_slides": maximum,
            "theme": {"primary": "2166AC", "muted": "666666", "body_font_size": 17},
            "slides": slides,
            "source_index": index,
            "limitations": ["draft skeleton is not a scientific presentation; source review required"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", required=True)
    parser.add_argument("--template", default=None)
    parser.add_argument("--max-slides", type=int, default=8)
    parser.add_argument("--title", default="科研汇报（草稿）")
    args = parser.parse_args()
    plan = make_plan(args.input, args.max_slides, args.title)
    template = find_template(args.input, args.template)
    if template:
        plan["template"] = template_report(template)
    write_json(args.output, plan)
    print(json.dumps({"plan": args.output, "slide_count": len(plan["slides"]), "status": plan["status"],
                      "source_count": plan["source_index"]["source_count"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
