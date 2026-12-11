"""Editable presentation primitives shared by the P2 presentation skills.

Self-contained helpers only: python-pptx for the editable deck and matplotlib for
an explicitly-labelled preview fallback when an Office renderer is unavailable.
No scientific statements are generated here; all content is supplied in a plan.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: str, data: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def iter_files(root: str) -> List[str]:
    output = []
    if not os.path.isdir(root):
        return output
    for directory, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
        for name in sorted(files):
            if not name.startswith("."):
                output.append(os.path.join(directory, name))
    return output


def load_case(root: str) -> Dict[str, Any]:
    path = os.path.join(root, "case.json")
    data = {}
    if os.path.isfile(path):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            data = {"parse_error": str(exc)}
    return {"case_id": str(deep_find(data, ["case_id", "caseId", "id"]) or Path(root).name),
            "contract": deep_find(data, ["output_contract", "outputContract"]),
            "constraints": deep_find(data, ["constraints", "slide_constraints"]),
            "data": data}


def deep_find(data: Any, names: Sequence[str]) -> Any:
    wanted = {n.lower() for n in names}
    if isinstance(data, dict):
        for key, value in data.items():
            if key.lower() in wanted:
                return value
        for value in data.values():
            found = deep_find(value, names)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = deep_find(item, names)
            if found is not None:
                return found
    return None


def artifact(path: str, role: str, output_root: str) -> Dict[str, Any]:
    try:
        relative = os.path.relpath(path, output_root).replace("\\", "/")
        if relative.startswith(".."):
            relative = path
    except ValueError:
        relative = path
    return {"path": relative, "abs_path": path, "role": role, "format": Path(path).suffix.lstrip(".").lower(),
            "bytes": os.path.getsize(path) if os.path.isfile(path) else 0,
            "sha256": sha256(path) if os.path.isfile(path) else None}


def build_result(case_id, contract, context):
    from format_rules import build_result as checked_result
    return checked_result(case_id, contract, context)


def text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def slide_evidence(slide: Dict[str, Any]) -> List[Dict[str, Any]]:
    evidence = list(slide.get("evidence", []))
    for bullet in slide.get("bullets", []):
        if isinstance(bullet, dict) and bullet.get("evidence"):
            items = bullet["evidence"] if isinstance(bullet["evidence"], list) else [bullet["evidence"]]
            evidence.extend(x for x in items if isinstance(x, dict))
    return evidence


def validate_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    errors, warnings = [], []
    slides = plan.get("slides", [])
    maximum = int(plan.get("max_slides", 30) or 30)
    if not slides:
        errors.append("no slides specified")
    if len(slides) > maximum:
        errors.append("slide count %d exceeds limit %d" % (len(slides), maximum))
    ids = [text(s.get("slide_id", "")) for s in slides]
    if any(not i for i in ids) or len(ids) != len(set(ids)):
        errors.append("slide_id values must be non-empty and unique")
    evidence_record_count = 0
    for i, slide in enumerate(slides, 1):
        if not text(slide.get("title")):
            errors.append("slide %d has no page-level title" % i)
        if not text(slide.get("role")):
            warnings.append("slide %d has no narrative role" % i)
        bullets = slide.get("bullets", [])
        if len(bullets) > 6:
            warnings.append("slide %d exceeds six bullet recommendation" % i)
        for item in bullets:
            raw = item.get("text") if isinstance(item, dict) else item
            if len(text(raw)) > 180:
                warnings.append("slide %d has a long bullet; rephrase to a page-level claim" % i)
        evidence = slide_evidence(slide)
        evidence_record_count += len(evidence)
        if not evidence and i > 1:
            warnings.append("slide %d has no source locator" % i)
        for locator in evidence:
            if not locator.get("path") and not locator.get("locator"):
                warnings.append("slide %d has an incomplete source locator" % i)
        notes = slide.get("speaker_notes", "")
        if isinstance(notes, dict):
            notes_text = " ".join(text(v) for v in notes.values())
        else:
            notes_text = text(notes)
        if not notes_text and slide.get("role") not in {"cover", "title"}:
            warnings.append("slide %d has no speaker notes" % i)
        visual = slide.get("visual")
        if visual and not visual.get("asset_path") and not visual.get("source_id"):
            warnings.append("slide %d visual has neither asset nor source id" % i)
    for locator in plan.get("external_evidence", []):
        if not locator.get("verified"):
            warnings.append("external source %s has not been verified" % locator.get("path", "unknown"))
    return {"valid": not errors, "errors": errors, "warnings": warnings,
            "slide_count": len(slides), "evidence_count": evidence_record_count,
            "max_slides": maximum}


def find_template(input_root: str, explicit: Optional[str] = None) -> Optional[str]:
    if explicit:
        if not os.path.isfile(explicit):
            raise FileNotFoundError("explicit template does not exist: " + explicit)
        return explicit
    candidates = [p for p in iter_files(input_root) if p.lower().endswith(".pptx") and not Path(p).name.startswith("~$")]
    if len(candidates) > 1:
        raise ValueError("multiple PPTX files found; select the actual template explicitly")
    return candidates[0] if candidates else None


def select_layout(prs: Any, slide_plan: Dict[str, Any]) -> Any:
    master_index=int(slide_plan.get('master_index',0))
    if not 0<=master_index<len(prs.slide_masters):raise ValueError('Requested master index out of range')
    layouts=prs.slide_masters[master_index].slide_layouts
    name = text(slide_plan.get("layout_name", ""))
    if name:
        for layout in layouts:
            if layout.name == name:
                return layout
        raise ValueError("requested template layout is missing: " + name)
    if slide_plan.get("layout_index") is not None:
        index = int(slide_plan["layout_index"])
        if 0 <= index < len(layouts):
            return layouts[index]
        raise ValueError("requested layout index is out of range")
    role = text(slide_plan.get("role", "")).lower()
    if role in {"title", "cover", "封面"}:
        for layout in layouts:
            if "title slide" in layout.name.lower() or "封面" in layout.name:
                return layout
    for layout in layouts:
        if "title and content" in layout.name.lower() or "标题和内容" in layout.name:
            return layout
    return layouts[min(1, len(layouts) - 1)]


def remove_generated_shapes(slide: Any) -> None:
    for shape in list(slide.shapes):
        if getattr(shape, "name", "").startswith("SG_") or getattr(shape, "name", "").startswith("SGV_"):
            shape._element.getparent().remove(shape._element)


def _body_shape(slide: Any) -> Optional[Any]:
    from pptx.enum.shapes import PP_PLACEHOLDER
    for shape in slide.placeholders:
        if shape.placeholder_format.type in {PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.OBJECT}:
            return shape
    return None


def _borders(shape: Any, rgb: str = "DCE5EF") -> None:
    from pptx.dml.color import RGBColor
    from pptx.util import Pt
    shape.line.color.rgb = RGBColor.from_string(rgb)
    shape.line.width = Pt(0.6)


def add_item(slide: Any, item: Any, name: str) -> Any:
    item.name = name
    return item


def add_text_box(slide: Any, x: float, y: float, w: float, h: float, content: str,
                 font_size: float = 16, color: str = "222222", bold: bool = False,
                 name: str = "SG_text", font: Optional[str] = None) -> Any:
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    box = add_item(slide, slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)), name)
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.05)
    frame.margin_right = Inches(0.05)
    paragraph = frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = content
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    if font:
        run.font.name = font
    return box


def _notes(notes: Any) -> str:
    if isinstance(notes, dict):
        sections = [("Narrative", notes.get("narrative")), ("Transition", notes.get("transition")),
                    ("Backup / Q&A", notes.get("backup")), ("Uncertainty", notes.get("uncertainty"))]
        return "\n".join("%s: %s" % (label, text(value)) for label, value in sections if text(value))
    return text(notes)


def populate_slide(slide: Any, slide_plan: Dict[str, Any], input_root: str, theme: Dict[str, Any],
                   keep_placeholders: bool) -> Dict[str, Any]:
    """Populate title/body without replacing the deck master and theme."""
    from pptx.util import Inches
    sx, sy = theme.get("_width",13.333)/13.333, theme.get("_height",7.5)/7.5
    theme=dict(theme)
    slots=slide_plan.get('placeholder_map',{})
    if len(set(slots.values()))!=len(slots):raise ValueError('each content role requires a distinct placeholder')
    def slot(role):
        if role not in slots:return None
        found=next((p for p in slide.placeholders if p.placeholder_format.idx==int(slots[role])),None)
        if found is None:raise ValueError('requested placeholder idx is unavailable: '+str(slots[role]))
        return found
    title_shape=slot('title') if 'title' in slots else slide.shapes.title
    title = text(slide_plan["title"])
    if title_shape is not None:
        title_shape.text = title
        if not keep_placeholders:
            from pptx.util import Pt
            for paragraph in title_shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    run.font.size=Pt(32 if role_is_cover(slide_plan) else 28)
        title_shape.text_frame.word_wrap = True
    else:
        add_text_box(slide, 0.65*sx, 0.35*sy, 12*sx, 0.72*sy, title, 24 if len(title) > 38 else 28,
                     theme.get("primary", "2166AC"), True, "SG_title", theme.get("title_font"))
    visual = slide_plan.get("visual")
    has_visual = bool(visual and visual.get("asset_path")) or bool(slide_plan.get("table"))
    body = slot('body') if 'body' in slots else (_body_shape(slide) if keep_placeholders else None)
    if 'visual' in slots:
        v=slot('visual');theme['_visual_bounds']=[a/914400 for a in (v.left,v.top,v.width,v.height)]
        if body is not None and v.shape_id==body.shape_id:raise ValueError('body and visual cannot occupy the same slot')
    if role_is_cover(slide_plan):
        from pptx.enum.shapes import PP_PLACEHOLDER
        body = next((p for p in slide.placeholders if p.placeholder_format.type==PP_PLACEHOLDER.SUBTITLE),body)
    body_x, body_y, body_w, body_h = .72*sx,1.55*sy,(5.6 if has_visual else 11.65)*sx,4.55*sy
    bullets = slide_plan.get("bullets", [])
    if body is not None:
        body_x,body_y,body_w,body_h = [v/914400 for v in (body.left,body.top,body.width,body.height)]
        if has_visual and 'visual' not in slots:
            body.left,body.top,body.width,body.height=map(Inches,(body_x,body_y,body_w*.47,body_h))
        frame = body.text_frame
        frame.clear()
        frame.word_wrap = True
    else:
        box = add_item(slide, slide.shapes.add_textbox(Inches(body_x), Inches(body_y), Inches(body_w), Inches(body_h)), "SG_body")
        frame = box.text_frame
        frame.clear()
        frame.word_wrap = True
        frame.margin_left = Inches(0.07)
        frame.margin_right = Inches(0.07)
    for idx, bullet in enumerate(bullets):
        raw = bullet.get("text") if isinstance(bullet, dict) else bullet
        paragraph = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
        paragraph.text = ("" if body is not None and keep_placeholders else "• ") + text(raw)
        paragraph.level = int(bullet.get("level", 0)) if isinstance(bullet, dict) else 0
        paragraph.space_after = Inches(0.10)
        font = paragraph.runs[0].font if paragraph.runs else None
        if font is not None:
            from pptx.util import Pt
            if not keep_placeholders:
                font.size = Pt(theme.get("body_font_size", 22))
            if theme.get("body_font") and not keep_placeholders:
                font.name = theme["body_font"]
    claim = text(slide_plan.get("claim", ""))
    if claim and role_is_cover(slide_plan) and body is None:
        add_text_box(slide, .72*sx,4.8*sy,11.7*sx,1.2*sy,claim,18,theme.get("muted","666666"),False,"SG_claim",theme.get("body_font"))
    visual_status = "none"
    if visual and visual.get("asset_path"):
        visual_status = insert_visual(slide, visual, input_root, theme)
    table_records=[]
    if slide_plan.get("table"):
        table_records=insert_source_table(slide,slide_plan["table"],input_root,theme)
    locators = slide_evidence(slide_plan)
    if locators:
        footer = "; ".join(text(e.get("locator", e.get("ref", e.get("path", "source")))) for e in locators[:2])
        add_text_box(slide,.72*sx,6.95*sy,11.6*sx,.25*sy,footer,7.5 if len(footer)>120 else 8.5,
                     theme.get("muted", "666666"), False, "SG_source", theme.get("body_font"))
    notes = _notes(slide_plan.get("speaker_notes"))
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    return {"visual_status": visual_status, "evidence_refs": len(locators), "speaker_notes_chars": len(notes),
            "layout": slide.slide_layout.name,"table_cells":table_records,"placeholder_map":slots}


def role_is_cover(slide_plan: Dict[str, Any]) -> bool:
    return text(slide_plan.get("role", "")).lower() in {"title", "cover", "封面"}


def insert_visual(slide: Any, visual: Dict[str, Any], input_root: str, theme: Dict[str, Any]) -> str:
    from pptx.util import Inches
    from PIL import Image
    sx,sy=theme.get("_width",13.333)/13.333,theme.get("_height",7.5)/7.5
    path = visual["asset_path"]
    if not os.path.isabs(path):
        path = os.path.join(input_root, path)
    if not os.path.isfile(path):
        add_text_box(slide, 6.65, 1.55, 5.85, 1.0, "图像不可用：" + visual["asset_path"], 14, "B2182B", False, "SG_missing_visual")
        return "missing_asset"
    try:
        width_px, height_px = Image.open(path).size
        bx,by,bw,bh=theme.get('_visual_bounds',[6.7*sx,1.6*sy,5.75*sx,4.75*sy])
        target_w, target_h = bw,bh-(.4*sy if visual.get('caption') else 0)
        scale = min(target_w / width_px, target_h / height_px)
        w, h = width_px * scale, height_px * scale
        x=bx+(target_w-w)/2
        y=by+(target_h-h)/2
        picture = slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w), height=Inches(h))
        picture.name = "SGV_picture"
        if visual.get("caption"):
            add_text_box(slide,bx,by+bh-.35*sy,bw,.35*sy,text(visual["caption"]),9,
                         theme.get("muted", "666666"), False, "SGV_caption", theme.get("body_font"))
        return "inserted_sourced_asset"
    except Exception as exc:
        return "asset_error:%s" % exc


def insert_source_table(slide, spec, root, theme):
    """Native editable table, with exact source strings and cell provenance."""
    import csv
    from pptx.util import Inches, Pt
    path=spec["path"] if os.path.isabs(spec["path"]) else os.path.join(root,spec["path"])
    with open(path,encoding="utf-8-sig",newline="") as fh:
        rows=list(csv.DictReader(fh))
    selected=spec["rows"];columns=spec["columns"]
    if not selected or any(type(r) is not int or r<2 or r>len(rows)+1 for r in selected):
        raise ValueError("invalid table source record indices")
    sx,sy=theme["_width"]/13.333,theme["_height"]/7.5
    bx,by,bw,bh=theme.get('_visual_bounds',[6.7*sx,2*sy,5.7*sx,3.8*sy])
    shape=slide.shapes.add_table(len(selected)+1,len(columns),Inches(bx),Inches(by),Inches(bw),Inches(min(bh,(len(selected)+1)*.65*sy)))
    shape.name="SGV_source_table"
    table=shape.table;cells=[]
    for c,key in enumerate(columns):
        table.cell(0,c).text=key
    for r,source_row in enumerate(selected,1):
        for c,key in enumerate(columns):
            value=rows[source_row-2][key];table.cell(r,c).text=value
            cells.append({"path":spec["path"],"row":source_row,"column":key,"raw_value":value,"sha256":sha256(path)})
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.text_frame.paragraphs:
                for run in paragraph.runs:run.font.size=Pt(16)
    return cells


def build_deck(plan: Dict[str, Any], input_root: str, output_path: str,
               template_path: Optional[str] = None, base_deck: Optional[str] = None) -> Dict[str, Any]:
    from pptx import Presentation
    if base_deck or template_path:
        prs = Presentation(base_deck or template_path)
    else:
        prs = Presentation()
        prs.slide_width = int(13.333 * 914400)
        prs.slide_height = int(7.5 * 914400)
    theme = dict(plan.get("theme", {}))
    theme.update(_width=prs.slide_width/914400,_height=prs.slide_height/914400)
    if not base_deck:
        # A template's sample pages are not scientific content for the new talk.
        for item in list(prs.slides._sldIdLst):
            prs.part.drop_rel(item.rId)
            prs.slides._sldIdLst.remove(item)
    # Accept a real starting deck for editing, but never regenerate its master/theme.
    existing_slides = list(prs.slides)
    reports = []
    for index, slide_plan in enumerate(plan.get("slides", [])):
        if index < len(existing_slides):
            slide = existing_slides[index]
            if slide_plan.get("action") == "keep":
                reports.append({"slide_index":index+1,"slide_id":slide_plan["slide_id"],"layout":slide.slide_layout.name,"action":"kept"})
                continue
            remove_generated_shapes(slide)
        else:
            slide = prs.slides.add_slide(select_layout(prs, slide_plan))
        report = populate_slide(slide, slide_plan, input_root, theme, bool(template_path))
        if plan.get('footer_policy'):
            from native_adapt import footer
            report['footers']=footer(slide,plan['footer_policy'],index+1)
        report["slide_index"] = index + 1
        report["slide_id"] = slide_plan["slide_id"]
        reports.append(report)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    prs.save(output_path)
    return {"path": output_path, "slides": reports, "template_path": template_path,
            "master_preserved": bool(template_path),
            "dimensions_in": [prs.slide_width / 914400, prs.slide_height / 914400]}


def template_report(path: str) -> Dict[str, Any]:
    from pptx import Presentation
    prs = Presentation(path)
    layouts = []
    for idx, layout in enumerate(prs.slide_layouts):
        placeholders = []
        for shape in layout.placeholders:
            placeholders.append({"index": shape.placeholder_format.idx, "type": str(shape.placeholder_format.type),
                                 "name": shape.name, "bounds_in": [round(v / 914400, 3) for v in (shape.left, shape.top, shape.width, shape.height)]})
        layouts.append({"index": idx, "name": layout.name, "placeholders": placeholders})
    masters=[]
    for master_index,master in enumerate(prs.slide_masters):
        masters.append({'master_index':master_index,'part':str(master.part.partname),
                        'layouts':[{'index':i,'name':layout.name,'part':str(layout.part.partname),
                                    'placeholders':[{'idx':p.placeholder_format.idx,'type':str(p.placeholder_format.type),
                                                     'bounds_in':[round(v/914400,3) for v in (p.left,p.top,p.width,p.height)]} for p in layout.placeholders]}
                                   for i,layout in enumerate(master.slide_layouts)]})
    return {"path": path, "sha256": sha256(path), "width_in": prs.slide_width / 914400,
            "height_in": prs.slide_height / 914400, "slide_count": len(prs.slides),
            "master_count": len(prs.slide_masters), "layouts": layouts, "masters":masters}


def find_office() -> Optional[str]:
    env = os.environ.get("SOFFICE_PATH")
    if env and os.path.isfile(env):
        return env
    for command in ("soffice", "libreoffice", "soffice.exe"):
        found = shutil.which(command)
        if found:
            return found
    for candidate in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                      "/usr/bin/soffice", "/opt/libreoffice/program/soffice"):
        if os.path.isfile(candidate):
            return candidate
    return None


def render_pptx(pptx_path: str, work_dir: str, output_root: str) -> Dict[str, Any]:
    """Require an actual Office rendering, never call a fallback the native export."""
    office = find_office()
    if not office:
        if os.name == "nt":
            helper=str(Path(__file__).with_name("render_powerpoint.py"))
            try:
                proc=subprocess.run([sys.executable,"-B",helper,"--input-deck",os.path.abspath(pptx_path),"--output",os.path.abspath(output_root)],capture_output=True,timeout=150)
                if proc.returncode == 0:
                    return json.loads(proc.stdout.decode("utf-8-sig",errors="replace"))
                try:
                    report=json.loads(proc.stdout.decode('utf-8-sig',errors='replace'))
                    report['returncode']=proc.returncode
                    return report
                except (ValueError,UnicodeError):
                    pass
                return {"renderer":"powerpoint","native_export":False,"error":proc.stderr.decode("utf-8",errors="replace")[-1500:]}
            except Exception as exc:
                return {"renderer":"powerpoint","native_export":False,"error":str(exc)}
        return {"renderer": None, "native_export": False,
                "error": "no LibreOffice/PowerPoint renderer found; use environment office-renderer or provide SOFFICE_PATH"}
    os.makedirs(work_dir, exist_ok=True)
    command = [office,"-env:UserInstallation="+Path(work_dir).resolve().as_uri(),"--headless", "--convert-to", "pdf", "--outdir", output_root, pptx_path]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=120,
                                   env=os.environ.copy())
        target = os.path.splitext(os.path.join(output_root, os.path.basename(pptx_path)))[0] + ".pdf"
        return {"renderer": "libreoffice", "native_export": completed.returncode == 0 and os.path.isfile(target), "command": command,
                "returncode": completed.returncode, "stdout": completed.stdout[-1000:], "stderr": completed.stderr[-1000:],
                "pdf": target if os.path.isfile(target) else None}
    except Exception as exc:
        return {"renderer": "libreoffice", "native_export": False, "error": str(exc), "command": command}


def preview_fallback(plan: Dict[str, Any], output_path: str, max_pages: Optional[int] = None) -> Dict[str, Any]:
    """Render the shared plan as a PDF preview; not a PowerPoint/native export."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle
    from matplotlib import font_manager
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    slide_text = json.dumps(plan["slides"], ensure_ascii=False)
    needs_chinese = any("\u3400" <= c <= "\u9fff" for c in slide_text)
    family = next((f for f in ("Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei", "SimHei", "Noto Sans SC") if f in fonts), "DejaVu Sans")
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": [family, "DejaVu Sans"], "axes.unicode_minus": False})
    pngs = []
    with PdfPages(output_path) as pdf:
        for idx, slide in enumerate(plan.get("slides", [])):
            if max_pages and idx >= max_pages:
                break
            fig = plt.figure(figsize=(13.333, 7.5))
            ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 13.333); ax.set_ylim(7.5, 0); ax.axis("off")
            title_size = 21 if len(slide["title"]) > 42 else 25
            ax.text(0.72, 0.75, slide["title"], fontsize=title_size, color="#2166AC", fontweight="bold", va="center")
            has_visual = bool(slide.get("visual", {}).get("asset_path"))
            x, width = 0.85, 5.1 if has_visual else 11.5
            y = 1.55
            for item in slide.get("bullets", [])[:7]:
                raw = item.get("text") if isinstance(item, dict) else item
                wrapped = _wrap(raw, 47 if has_visual else 106)
                for line_no, line in enumerate(wrapped):
                    if y > 6.4:
                        break
                    ax.text(x, y, "• " if line_no == 0 else "  ", fontsize=11.5, color="#2166AC", va="top")
                    ax.text(x + 0.3, y, line, fontsize=11.5, color="#222222", va="top", linespacing=1.35)
                    y += 0.42
                y += 0.14
            if has_visual:
                ax.add_patch(Rectangle((6.65, 1.45), 5.78, 4.8, edgecolor="#DCE5EF", facecolor="#F7FBFF", lw=0.7))
                ax.text(9.54, 3.8, "源图像预览见 PPTX", fontsize=11, color="#666666", ha="center", va="center")
            locators = slide_evidence(slide)
            if locators:
                footer = "; ".join(text(e.get("locator", e.get("ref", e.get("path", "")))) for e in locators[:2])
                ax.text(0.75, 7.05, footer[:160], fontsize=7, color="#666666", va="center")
            fig.canvas.draw()
            pdf.savefig(fig)
            png = str(Path(output_path).with_name("slide_%02d.png" % (idx + 1)))
            fig.savefig(png, dpi=120)
            pngs.append(png)
            plt.close(fig)
    return {"preview_pdf": output_path, "preview_png": pngs, "native_export": False, "font": family,
            "note": "preview rendered from slide plan, not a PowerPoint export; check native-office PDF before submission"}


def _wrap(value: str, width: int) -> List[str]:
    words = text(value)
    lines = []
    current = ""
    units = 0.0
    for ch in words:
        weight = 2.0 if ord(ch) > 255 else 1.0
        if units + weight > width and current:
            lines.append(current)
            current, units = "", 0.0
        current += ch
        units += weight
    if current:
        lines.append(current)
    return lines or [""]


def check_deck(pptx_path: str, plan: Dict[str, Any], render: Dict[str, Any], input_root: Optional[str]=None) -> List[Dict[str, Any]]:
    from pptx import Presentation
    prs = Presentation(pptx_path)
    expected = len(plan.get("slides", []))
    slide_texts = []
    notes_present = 0
    missing_notes=[]
    off_page = []
    for i, slide in enumerate(prs.slides, 1):
        texts = []
        for shape in slide.shapes:
            if shape.left < 0 or shape.top < 0 or shape.left + shape.width > prs.slide_width + 5000 or shape.top + shape.height > prs.slide_height + 5000:
                off_page.append({"slide": i, "shape": shape.name})
            if hasattr(shape, "text"):
                texts.append(shape.text)
        slide_texts.append("\n".join(texts))
        if slide.notes_slide.notes_text_frame.text.strip():
            notes_present += 1
        elif i<=len(plan['slides']) and not role_is_cover(plan['slides'][i-1]):
            missing_notes.append(i)
    missing_titles = [s["title"] for i,s in enumerate(plan["slides"]) if i>=len(slide_texts) or s["title"] not in slide_texts[i]]
    render_pass = bool(render.get("native_export") or render.get("preview_pdf"))
    return [
        {"name": "pptx_open_and_edit", "status": "pass" if os.path.getsize(pptx_path) > 1000 and len(prs.slides) == expected else "fail",
         "slide_count": len(prs.slides), "bytes": os.path.getsize(pptx_path)},
        {"name": "page_content", "status": "pass" if not missing_titles else "fail", "missing_titles": missing_titles},
        {"name": "speaker_notes", "status": "pass" if not missing_notes else "warn", "with_notes": notes_present,"missing_noncover_pages":missing_notes},
        {"name": "geometry", "status": "pass" if not off_page else "fail", "off_page": off_page},
        {"name": "template_binding", "status": "pass", "native_master": len(prs.slide_masters),
         "layouts_used": sorted(set(s.slide_layout.name for s in prs.slides))},
        {"name": "render_delivery", "status": "fail" if render.get("text_overflow") else ("pass" if render.get("native_export") else ("warn" if render_pass else "fail")),
         "native_export": bool(render.get("native_export")), "note": render.get("note", render.get("error", ""))},
    ] + [check_native_render(pptx_path,plan,render),check_source_tables(prs,plan,input_root)]


def check_native_render(pptx_path,plan,render):
    if not render.get("native_export"):
        return {"name":"native_pdf_and_template","status":"warn","issues":["Native rendering unavailable; preview is not proof of PPTX appearance"]}
    issues=[];fonts=[]
    try:
        from pypdf import PdfReader
        reader=PdfReader(render["pdf"])
        if len(reader.pages)!=len(plan['slides']):issues.append('PDF page count differs from original contract/plan')
        normalize=lambda s:re.sub(r'\s+','',s)
        for i,p in enumerate(reader.pages):
            if i<len(plan['slides']) and normalize(plan['slides'][i]['title']) not in normalize(p.extract_text() or ''):
                issues.append('PDF title missing or unreadable at page %d'%(i+1))
            table=p['/Resources'].get('/Font')
            if table:
                for value in table.get_object().values():
                    obj=value.get_object()
                    for desc in obj.get('/DescendantFonts',[obj]):
                        fd=desc.get_object().get('/FontDescriptor');fd=fd.get_object() if fd else {}
                        fonts.append({'name':str(obj.get('/BaseFont')),'embedded':any(k in fd for k in ('/FontFile','/FontFile2','/FontFile3'))})
        if fonts and not all(f['embedded'] for f in fonts):issues.append('PDF font embedding incomplete')
        if plan.get('template_path'):
            from pptx import Presentation
            original=Presentation(plan['template_path']);built=Presentation(pptx_path)
            if original.slide_width!=built.slide_width or original.slide_height!=built.slide_height:issues.append('template canvas changed')
            if [m.part.blob for m in original.slide_masters]!=[m.part.blob for m in built.slide_masters]:issues.append('native slide masters changed')
        if not render.get('preview_png'):
            import fitz
            pdf=fitz.open(render['pdf']);images=[]
            for i,page in enumerate(pdf):
                path=str(Path(render['pdf']).parent/('slide_%02d.png'%(i+1)));page.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(path);images.append(path)
            render['preview_png']=images
    except Exception as exc:
        issues.append(str(exc))
    return {'name':'native_pdf_and_template','status':'fail' if issues else 'pass','issues':issues,'fonts':fonts}


def check_source_tables(prs,plan,input_root):
    import csv
    issues=[];checked=0
    for i,spec in enumerate(plan['slides']):
        if not spec.get('table'):continue
        table=next((s.table for s in prs.slides[i].shapes if s.has_table and s.name=='SGV_source_table'),None)
        if table is None:
            issues.append('source table missing at page %d'%(i+1));continue
        if len(table.rows)!=len(spec['table']['rows'])+1 or len(table.columns)!=len(spec['table']['columns']):
            issues.append('table dimensions differ at page %d'%(i+1))
        if [table.cell(0,c).text for c in range(len(table.columns))]!=spec['table']['columns']:
            issues.append('table headers differ at page %d'%(i+1))
        try:
            source=spec['table'];path=source['path']
            if not os.path.isabs(path):path=os.path.join(input_root or '',path)
            with open(path,encoding='utf-8-sig',newline='') as fh:rows=list(csv.DictReader(fh))
            for r,source_row in enumerate(source['rows'],1):
                for c,column in enumerate(source['columns']):
                    if table.cell(r,c).text!=rows[source_row-2][column]:
                        issues.append('native cell differs from source at slide %d row %d column %s'%(i+1,source_row,column))
        except Exception as exc:issues.append('table source verification failed: '+str(exc))
        checked+=1
    return {'name':'native_source_tables','status':'fail' if issues else 'pass','tables':checked,'issues':issues}


def diff_deck(before_path: Optional[str], after_path: str) -> Dict[str, Any]:
    from pptx import Presentation
    after = Presentation(after_path)
    after_texts = [[shape.text for shape in s.shapes if hasattr(shape, "text") and shape.text] for s in after.slides]
    before_texts = []
    fingerprint=lambda s:hashlib.sha256(s.part.blob+(s.notes_slide.part.blob if s.has_notes_slide else b'')+b''.join(shape.image.blob for shape in s.shapes if hasattr(shape,'image'))).hexdigest()
    after_fingerprints=[fingerprint(s) for s in after.slides]
    before_fingerprints=[]
    if before_path:
        before = Presentation(before_path)
        before_texts = [[shape.text for shape in s.shapes if hasattr(shape, "text") and shape.text] for s in before.slides]
        before_fingerprints=[fingerprint(s) for s in before.slides]
    diff = []
    for idx, texts in enumerate(after_texts):
        old = before_texts[idx] if idx < len(before_texts) else []
        if idx>=len(before_fingerprints) or before_fingerprints[idx]!=after_fingerprints[idx]:
            diff.append({"slide_index": idx + 1, "before": old, "after": texts})
    return {"before": before_path, "after": after_path, "before_sha256": sha256(before_path) if before_path else None,
            "after_sha256": sha256(after_path), "changed_slides": diff, "unchanged_slides": len(after_texts) - len(diff)}


def mirror(paths: Sequence[str], output_root: str) -> Optional[str]:
    sibling = os.path.join(os.path.dirname(output_root.rstrip("/\\")), "outputs")
    if os.path.abspath(sibling) == os.path.abspath(output_root):
        return None
    try:
        os.makedirs(sibling, exist_ok=True)
        for path in paths:
            if os.path.isfile(path):
                shutil.copyfile(path, os.path.join(sibling, os.path.basename(path)))
        return sibling
    except Exception:
        return None
