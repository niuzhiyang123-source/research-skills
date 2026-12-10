"""Create a small editable example PPTX template from a text theme specification.

The generated binary belongs in a working directory, not in the text submission
package. This is a layout demo, not an official institutional template.

    python -B scripts/make_template.py --spec templates/theme.example.json --output /tmp/demo.pptx
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.util import Inches, Pt

from slide_core import template_report, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", default=None)
    args = parser.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    prs = Presentation()
    prs.slide_width = Inches(spec.get("width_in", 13.333))
    prs.slide_height = Inches(spec.get("height_in", 7.5))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    # Configure existing native layouts. python-pptx has no supported public
    # add_slide_layout method; raw master XML cloning would weaken portability.
    for index, definition in enumerate(spec.get("layouts", [])):
        layout = prs.slide_layouts[definition.get("layout_index", index)]
        layout.name = definition["name"]
        for shape in definition.get("placeholders", []):
            placeholder = layout.placeholders.get(int(shape["idx"]))
            if placeholder is None:
                raise ValueError("base layout %s has no placeholder idx=%s" % (layout.name, shape["idx"]))
            placeholder.left, placeholder.top, placeholder.width, placeholder.height = map(
                Inches, (shape["x"], shape["y"], shape["w"], shape["h"]))
            placeholder.name = shape.get("name", shape.get("title", "content"))
            if placeholder.has_text_frame:
                paragraph = placeholder.text_frame.paragraphs[0]
                paragraph.text = shape.get("prompt", "")
                if paragraph.runs:
                    run = paragraph.runs[0]
                    run.font.name = spec["font"]
                    run.font.size = Pt(shape.get("font_size", 18))
                    run.font.color.rgb = RGBColor.from_string(
                        spec["primary"] if shape.get("type") in {"TITLE", "CENTER_TITLE"} else spec["ink"])
    prs.save(args.output)
    report = template_report(args.output)
    write_json(args.report or str(Path(args.output).with_suffix(".template.report.json")), report)
    print(json.dumps({"template": args.output, "masters": report["master_count"], "layouts": len(report["layouts"]), "layout_definitions": [i["name"] for i in report["layouts"]]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
