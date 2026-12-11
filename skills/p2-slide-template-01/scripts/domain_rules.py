"""Native master/layout integrity and fallback disclosure for PPTX adaptation."""

from __future__ import annotations

import hashlib
import os
import zipfile
from typing import Any, Dict, List

from pptx import Presentation

from slide_core import find_template, sha256


def native_parts(path: str) -> Dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        return {name: hashlib.sha256(archive.read(name)).hexdigest()
                for name in archive.namelist()
                if (name.startswith("ppt/slideMasters/") or name.startswith("ppt/slideLayouts/")
                    or name.startswith("ppt/theme/")) and name.endswith(".xml")}


def audit_deck(plan: Dict[str, Any], input_root: str, deck_path: str, render: Dict[str, Any]) -> List[Dict[str, Any]]:
    template = find_template(input_root, plan.get("template_path"))
    if not template:
        return [{"name": "native_template_adaptation", "status": "warn",
                 "issues": ["no supplied PPTX template; generic editable deck is not an institution-specific adaptation"]}]
    original, adapted = native_parts(template), native_parts(deck_path)
    changed = [name for name in original if adapted.get(name) != original[name]]
    added = [name for name in adapted if name not in original]
    prs = Presentation(deck_path)
    before = Presentation(template)

    assigned_names = [layout.name for master in prs.slide_masters for layout in master.slide_layouts]
    invalid_slots=[]
    for spec in plan.get('slides',[]):
        master=spec.get('master_index',0);idx=spec.get('layout_index')
        if not 0<=master<len(prs.slide_masters) or idx is not None and not 0<=idx<len(prs.slide_masters[master].slide_layouts):
            invalid_slots.append({'master_index':master,'layout_index':idx})
    image_issues=[]
    layout_issues=[]
    for i,spec in enumerate(plan.get('slides',[])):
        if i<len(prs.slides) and ('layout_name' in spec or 'layout_index' in spec):
            from slide_core import select_layout
            expected=select_layout(prs,spec)
            if prs.slides[i].slide_layout.part.partname!=expected.part.partname:
                layout_issues.append({'slide':i+1,'expected':expected.name,'actual':prs.slides[i].slide_layout.name})
        visual=spec.get('visual')
        if visual:
            path=visual.get('asset_path','')
            absolute=path if os.path.isabs(path) else os.path.join(input_root,path)
            if not path or not os.path.isfile(absolute) or i>=len(prs.slides) or not any(s.name=='SGV_picture' for s in prs.slides[i].shapes):
                image_issues.append({'slide':i+1,'asset':path,'issue':'requested source visual missing or not inserted'})
    small_text = []
    for i, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for paragraph in shape.text_frame.paragraphs:
                if not paragraph.text.strip():
                    continue
                for run in paragraph.runs:
                    if run.font.size and run.font.size.pt < (8 if shape.name == "SG_source" else (9 if shape.name == "SGV_caption" else 12)):
                        small_text.append({"slide": i, "shape": shape.name, "size_pt": run.font.size.pt})
    footer_issues=[]
    policy=plan.get('footer_policy',{})
    for i,slide in enumerate(prs.slides,1):
        if policy.get('text') and not any(s.name.startswith('TA_footer_FOOTER') and s.text==policy['text'] for s in slide.shapes if s.has_text_frame):
            footer_issues.append({'slide':i,'missing':'target footer text'})
        if policy.get('show_slide_number') and not any(s.name.startswith('TA_footer_SLIDE_NUMBER') and s.text==str(i) for s in slide.shapes if s.has_text_frame):
            footer_issues.append({'slide':i,'missing':'target slide number'})
    return [
        {"name": "native_template_adaptation", "status": "fail" if changed or invalid_slots or image_issues else "pass",
         "original_master_layout_parts": len(original), "changed_master_parts": changed,
         "new_layout_parts": added, "invalid_slot_indices": invalid_slots,
         "visual_issues":image_issues,
         "template_path": template, "template_sha256": sha256(template), "before_slides": len(before.slides)},
        {"name": "native_layout_mapping", "status": "fail" if layout_issues else "pass", "issues":layout_issues,
         "used_layouts": sorted(set(s.slide_layout.name for s in prs.slides)),
         "available_layouts": assigned_names,
         "note": "native layouts are used; source roles are checked separately"},
        {"name": "font_size_floor", "status": "fail" if small_text else "pass", "small_text": small_text,
         "note": "this checks explicit small run sizes; native rendering must confirm substituted font fitting"},
        {'name':'requested_native_footer','status':'fail' if footer_issues else 'pass','issues':footer_issues},
    ]
