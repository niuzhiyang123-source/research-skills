"""Source-preserving native edits by slide index and shape ID/name.

Edit plan: {"edits":[{"slide_index":2,"shape_id":3,"text":"..."}],
            "evidence":[{"path":"paper.pdf","page":2,"quote":"..."}]}.
Only declared text/table cells or notes change. Original files stay untouched.
"""
from __future__ import annotations
import argparse, copy, json, os
from pathlib import Path
from pptx import Presentation
from slide_core import (artifact, build_result, check_deck, diff_deck, load_case,
                        render_pptx, sha256, write_json)
from evidence import check_evidence


def patch(source, edit_plan, target):
    if Path(source).resolve()==Path(target).resolve():
        raise ValueError('output must differ from the original deck')
    prs=Presentation(source);actions=[];before=[s.part.blob for s in prs.slides]
    modified=set()
    for change in edit_plan.get('edits',[]):
        index=change['slide_index']-1
        if not 0<=index<len(prs.slides):raise ValueError('slide index out of range')
        slide=prs.slides[index]
        if 'speaker_notes' in change:
            slide.notes_slide.notes_text_frame.text=change['speaker_notes']
        else:
            shapes=[s for s in slide.shapes if (s.shape_id==change['shape_id'] if 'shape_id' in change else s.name==change.get('shape_name'))]
            if len(shapes)!=1:raise ValueError('shape selector must identify exactly one object')
            shape=shapes[0]
            if 'cell' in change:
                if not shape.has_table:raise ValueError('selected shape is not a native table')
                row,column=change['cell'];frame=shape.table.cell(row,column).text_frame
                if row<0 or column<0:raise ValueError('table cell indices must be nonnegative')
            else:
                if not shape.has_text_frame:raise ValueError('selected shape has no editable text')
                frame=shape.text_frame
            # Preserve the first paragraph's style; reuse its first run for a
            # single replacement. Rich multiline edits require explicit review.
            first=frame.paragraphs[0]
            style=copy.deepcopy(first._p.pPr) if first._p.pPr is not None else None
            run_style=copy.deepcopy(first.runs[0]._r.rPr) if first.runs and first.runs[0]._r.rPr is not None else None
            frame.clear();paragraph=frame.paragraphs[0]
            if style is not None:
                if paragraph._p.pPr is not None:paragraph._p.remove(paragraph._p.pPr)
                paragraph._p.insert(0,style)
            run=paragraph.add_run();run.text=str(change['text'])
            if run_style is not None:run._r.insert(0,run_style)
        modified.add(index);actions.append(dict(change))
    if not actions:raise ValueError('no edits requested')
    for i,slide in enumerate(prs.slides):
        if i not in modified and slide.part.blob!=before[i]:raise ValueError('undeclared slide changed')
    Path(target).parent.mkdir(parents=True,exist_ok=True);prs.save(target)
    return actions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',default='/input');p.add_argument('--source',required=True)
    p.add_argument('--edits',required=True);p.add_argument('--output',default='/app/output')
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    meta=load_case(args.input)
    try:
        spec=json.loads(Path(args.edits).read_text(encoding='utf-8'))
        target=str(out/'deck_edited.pptx');original_hash=sha256(args.source)
        actions=patch(args.source,spec,target)
        if sha256(args.source)!=original_hash:raise ValueError('original source changed')
        prs=Presentation(target)
        allowed={e['slide_index'] for e in actions}
        plan={'slides':[{'slide_id':'s%03d'%(i+1),'role':'content','title':s.shapes.title.text if s.shapes.title else '',
                         'bullets':[],'evidence':spec.get('evidence',[]) if i+1 in allowed else []} for i,s in enumerate(prs.slides)]}
        render=render_pptx(target,str(out/'office_work'),str(out))
        checks=check_deck(target,plan,render,args.input)
        evidence=check_evidence(plan,args.input)
        diff=diff_deck(args.source,target)
        allowed={e['slide_index'] for e in actions}
        actual={e['slide_index'] for e in diff['changed_slides']}
        checks.append({'name':'edit_scope','status':'pass' if actual<=allowed else 'fail','changed':sorted(actual),'allowed':sorted(allowed)})
        checks.append({'name':'evidence_mapping','status':evidence['status'],'issues':evidence['issues']})
        write_json(str(out/'revision_diff.json'),dict(diff,requested_actions=actions))
        write_json(str(out/'slide_evidence_map.json'),dict(evidence,parent_deck=args.source,parent_sha256=original_hash,unchanged_pages=[i+1 for i in range(len(prs.slides)) if i+1 not in allowed]))
        write_json(str(out/'qa_report.json'),{'checks':checks,'render':render})
        okay=all(c['status']=='pass' for c in checks)
        files=[artifact(target,'editable_presentation',str(out))]
        if render.get('pdf'):files.append(artifact(render['pdf'],'native_export_pdf',str(out)))
        files.extend(artifact(f,'preview_png',str(out)) for f in render.get('preview_png',[]))
        ctx={'status':'success' if okay else 'partial','summary':'Source-preserving edits and native export',
             'artifacts':files,'sources':[{'path':args.source,'sha256':original_hash}],
             'evidence_map':'slide_evidence_map.json','changes':actions,'versions':diff,
             'uncertainty':[c for c in checks if c['status']!='pass'],
             'limitations':['Technical checks do not prove source entailment or scientific quality'],
             'deck':{'path':'deck_edited.pptx','slides':len(prs.slides)},'render':render,'qa':checks}
        write_json(str(out/'result.json'),build_result(meta['case_id'],meta['contract'],ctx))
        print(json.dumps({'status':ctx['status'],'changed_slides':sorted(actual)}));return 0 if okay else 1
    except Exception as exc:
        write_json(str(out/'result.json'),build_result(meta['case_id'],meta['contract'],{'status':'failed','summary':str(exc),'artifacts':[],'uncertainty':[str(exc)],'changes':[]}))
        print(str(exc));return 2


if __name__=='__main__':raise SystemExit(main())
