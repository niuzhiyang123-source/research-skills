"""Execute native source-deck adaptation and truthful page-level delivery."""
import json
from pathlib import Path
import time
from pptx import Presentation
from native_adapt import adapt
from slide_core import write_json,artifact,sha256,render_pptx,check_deck,template_report
from domain_rules import audit_deck
from format_rules import audit_format,build_result


def execute(args):
    root=Path(args.input).resolve();out=Path(args.output).resolve();work=Path(args.work).resolve()
    if out.is_relative_to(root) or work.is_relative_to(root):raise ValueError('Work/output must be outside read-only input')
    if not args.plan or not args.template:raise ValueError('Native adaptation requires explicit plan and target template')
    source=Path(args.source_deck).resolve(strict=True);template=Path(args.template).resolve(strict=True)
    out.mkdir(parents=True,exist_ok=True);work.mkdir(parents=True,exist_ok=True)
    meta=__import__('slide_core').load_case(str(root));start=time.time()
    plan=json.loads(Path(args.plan).read_text(encoding='utf-8-sig'));plan['template_path']=str(template)
    src=Presentation(source)
    for i,spec in enumerate(plan.get('slides',[]),1):
        original=src.slides[spec.get('source_slide',i)-1]
        original_title=original.shapes.title.text if original.shapes.title is not None else ''
        if spec.get('title') and spec['title']!=original_title:raise ValueError('Format-only mode cannot silently rewrite source title')
        spec.setdefault('title',original_title);spec.setdefault('slide_id','s%03d'%i);spec.setdefault('role','cover' if i==1 else 'source_page')
        spec.setdefault('speaker_notes',original.notes_slide.notes_text_frame.text if original.has_notes_slide else '')
    constraints=meta.get('constraints') or {}
    if isinstance(constraints,dict) and constraints.get('slide_count') and len(plan['slides'])!=constraints['slide_count']:
        raise ValueError('Fixed slide count differs from native source roster')
    deck=out/('deck_'+plan.get('version',args.version)+'.pptx')
    if deck in {source,template}:raise ValueError('Output would overwrite source/template')
    report=adapt(source,template,plan,str(deck))
    write_json(str(out/'adaptation_report.json'),report)
    write_json(str(work/'template_report.json'),template_report(str(template)))
    render=render_pptx(str(deck),str(work/'office_home'),str(out))
    checks=check_deck(str(deck),plan,render,str(root))+audit_deck(plan,str(root),str(deck),render)+audit_format(str(deck),plan)
    if any(s.get('evidence') for s in plan['slides']):
        from evidence import check_evidence
        paper_audit=check_evidence(plan,str(root))
        checks.append({'name':'supplied_paper_evidence','status':paper_audit['status'],'issues':paper_audit['issues']})
    loss=[{'slide':s['slide_index'],'missing':s['missing_content']} for s in report['slides'] if s['missing_content']]
    checks.append({'name':'native_source_content_conservation','status':'fail' if loss else 'pass','issues':loss,
                   'scope':'Original text, table strings, native chart data, images and notes; source deck is not independently verified paper evidence.'})
    note_loss=[i for i,(s,t) in enumerate(zip(src.slides,Presentation(deck).slides),1) if s.has_notes_slide and (not t.has_notes_slide or s.notes_slide.notes_text_frame.text!=t.notes_slide.notes_text_frame.text)]
    checks.append({'name':'original_notes_conservation','status':'fail' if note_loss else 'pass','issues':note_loss})
    uncertainty=[str(x) for c in checks if c['status']!='pass' for x in c.get('issues',[c.get('small_text',c['name'])])]+[str(x) for x in report['limitations']]
    reviewed=plan.get('review',{}).get('status')=='reviewed'
    coverage=plan.get('coverage',[])
    if not reviewed:uncertainty.append('Scientific/page-purpose review not recorded')
    if not coverage or any(x.get('status')!='complete' for x in coverage):uncertainty.append('Six task elements/actual contract coverage incomplete')
    good=all(c['status']=='pass' for c in checks) and reviewed and bool(coverage) and not uncertainty
    status='success' if good else 'partial'
    write_json(str(out/'qa_report.json'),{'checks':checks,'render':render})
    write_json(str(out/'deck_plan.json'),plan)
    evidence={'case_id':meta['case_id'],'source_sha256':sha256(source),'template_sha256':sha256(template),
              'slides':[{'slide_index':i,'source_slide':s['source_slide'],'source_objects':s['objects'],
                         'original_material':s['source_content'],'paper_evidence':spec.get('evidence',[])} for i,(s,spec) in enumerate(zip(report['slides'],plan['slides']),1)]}
    write_json(str(out/'slide_evidence_map.json'),evidence)
    files=[(deck,'editable_presentation'),(out/'adaptation_report.json','content_and_slot_mapping'),(out/'slide_evidence_map.json','evidence'),(out/'qa_report.json','qa'),(out/'deck_plan.json','plan')]
    if render.get('pdf'):files.append((Path(render['pdf']),'native_pdf'))
    for p in render.get('preview_png',[]):files.append((Path(p),'native_preview'))
    ctx={'status':status,'summary':'Native source objects adapted to actual target template','deck':{'path':deck.name,'slides':len(plan['slides'])},
         'sources':[{'path':str(source),'sha256':sha256(source)},{'path':str(template),'sha256':sha256(template)}],
         'artifacts':[artifact(str(p),role,str(out)) for p,role in files], 'uncertainty':uncertainty,
         'changes':[{'action':'native_template_adaptation','source_slide':s['source_slide'],'target_slide':s['slide_index'],'objects':s['objects']} for s in report['slides']],
         'qa':{'checks':checks},'render':render,'coverage':coverage}
    result=build_result(meta['case_id'],meta['contract'],ctx,plan.get('contract_values'))
    write_json(str(out/'result.json'),result)
    write_json(str(out/'run_manifest.json'),{'source':sha256(source),'template':sha256(template),'duration_s':time.time()-start,'native_export':render.get('native_export'),'mode':'native_source_adaptation'})
    print(json.dumps({'status':result['status'],'case_status':result['case_status'],'checks':{c['name']:c['status'] for c in checks},'uncertainty':uncertainty},ensure_ascii=False))
    return 1 if any(c['status']=='fail' for c in checks) else 0
