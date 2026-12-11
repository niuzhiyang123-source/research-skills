"""Source-bound pathway CLI. Work and output are separate from read-only input."""
import argparse
import copy
import json
from pathlib import Path
import sys
import time
from schematic_core import load_case, write_json, artifact
from build_plan import infer, task_text, text_sources
from bio_rules import check_biological_plan
from pathway_io import apply_data, build_result, check_sources, digest, edit_svg, export_edited_svg, check_edit_exports
from pathway_render import render, check_exports


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',default='/input');p.add_argument('--output',default='/app/output')
    p.add_argument('--work',default='/app/work');p.add_argument('--plan')
    p.add_argument('--stage',choices=['plan','render','auto'],default='auto')
    p.add_argument('--id',default='fig1');p.add_argument('--edit');p.add_argument('--set',action='append',default=[])
    p.add_argument('--patch',help='JSON list of source-bound ID-targeted SVG set/remove patches')
    p.add_argument('--edit-review',help='Source-bound review JSON after inspecting edit and preview')
    p.add_argument('--contract-values',help='JSON object of explicit values for actual contract fields')
    p.add_argument('--no-mirror',action='store_true',help='Compatibility option; outputs are never mirrored')
    p.add_argument('--auto-plan',action='store_true',help='Draft only; never invent mechanism edges')
    args=p.parse_args();start=time.time()
    output=Path(args.output).resolve();work=Path(args.work).resolve();input_root=Path(args.input).resolve()
    if output.is_relative_to(input_root) or work.is_relative_to(input_root):
        p.error('Work/output must be outside read-only input')
    output.mkdir(parents=True,exist_ok=True);work.mkdir(parents=True,exist_ok=True)
    meta=load_case(str(input_root));case_id=meta['case_id']
    explicit=json.loads(Path(args.contract_values).read_text(encoding='utf-8-sig')) if args.contract_values else {}
    ctx={'status':'partial','case_status':'incomplete','artifacts':[],'sources':[], 'uncertainty':[], 'changes':[]}
    checks=[]
    try:
        if args.edit:
            changes={}
            for value in args.set:
                old,new=value.split('=',1);changes[old]=new
            patches=json.loads(Path(args.patch).read_text(encoding='utf-8-sig')) if args.patch else []
            if not changes and not patches: raise ValueError('Require --set OLD=NEW or --patch JSON')
            for patch in patches:
                source_check=check_sources({'entities':[{'id':patch['id'],'source':patch.get('evidence',{})}]},str(input_root))
                if source_check['status']!='pass': raise ValueError('Patch evidence is not verified: '+str(source_check['issues']))
            edited=output/'edited_fig1.svg'
            original=digest(args.edit)
            ctx.update(edit_svg(args.edit,edited,changes,patches))
            ctx['sources']=[{'path':str(args.edit),'sha256':original}]
            ctx['artifacts']=[artifact(str(edited),'editable_source',str(output))]
            try:
                files=export_edited_svg(edited)
                checks=[check_edit_exports(files)]
                ctx['artifacts']=[artifact(v,'editable_source' if k=='svg' else 'export_'+k,str(output)) for k,v in files.items()]
                # Source-preserving edit remains incomplete until scientific/task review.
                ctx['uncertainty'].append('Inspect edited preview, verify scientific edit and actual output contract; SVG geometry/IDs preserved.')
                ctx['export_status']='complete'
                if args.edit_review:
                    review=json.loads(Path(args.edit_review).read_text(encoding='utf-8-sig'))
                    if review.get('status')=='reviewed' and review.get('original_sha256')==original and review.get('changes')==ctx['changes'] and review.get('coverage') and all(c.get('status')=='complete' for c in review['coverage']) and all(c['status']=='pass' for c in checks):
                        ctx['status']='success';ctx['uncertainty']=[];ctx['coverage']=review['coverage']
                    else:
                        ctx['uncertainty'].append('Edit review does not match original hash/actual changes/coverage')
            except Exception as exc:
                ctx['uncertainty'].append('SVG saved; required PDF/PNG export incomplete: '+str(exc))
                ctx['export_status']='partial'
            if digest(args.edit)!=original: raise ValueError('Original SVG unexpectedly changed')
            ctx['uncertainty'] += [str(i) for c in checks for i in c.get('issues',[])]
            write_json(str(output/'edit_map.json'),{k:v for k,v in ctx.items() if k in {'changes','original_sha256','edited_sha256'}})
        else:
            if args.plan:
                plan=json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
            else:
                task,_=task_text(str(input_root));plan=infer('',task,text_sources(str(input_root)),str(input_root))
                plan['status']='draft_from_material'
                write_json(str(work/'schematic_plan.json'),plan)
            # Preserve input plan bytes: mappings and resolved anchors belong in output copy.
            plan=copy.deepcopy(plan)
            bio=check_biological_plan(plan);source=check_sources(plan,str(input_root))
            checks=[bio,source]
            write_json(str(output/'qa_report.json'),{'checks':checks})
            if args.stage=='plan':
                print(json.dumps({'checks':checks},ensure_ascii=False))
                return 1 if any(c['status']=='fail' for c in checks) else 0
            if bio['status']=='fail': raise ValueError('Invalid biological structure: '+str(bio['issues']))
            if not args.plan or plan.get('status')=='draft_from_material':
                raise ValueError('Draft saved for source reading; supply reviewed biological plan before rendering')
            plan=apply_data(plan,str(input_root))
            rendered=render(plan,output/'figures',args.id)
            checks+=check_exports(rendered,plan)
            ctx['sources']=source.get('verified',[])
            ctx['uncertainty']=[str(i) for c in checks for i in c.get('issues',[])]+bio['review_gaps']+plan.get('uncertainty',[])
            reviewed=plan.get('review',{}).get('status')=='reviewed'
            coverage=plan.get('coverage',[])
            if not reviewed:ctx['uncertainty'].append('Source-based scientific review not recorded')
            if not coverage or any(x.get('status')!='complete' for x in coverage):
                ctx['uncertainty'].append('Actual workorder coverage not complete')
            good=all(c['status']=='pass' for c in checks) and reviewed and bool(coverage) and not ctx['uncertainty']
            ctx['status']='success' if good else 'partial'
            ctx['parse']={'status':'ok' if source['status']=='pass' else 'partial'}
            ctx['export_status']='complete' if all(c['status']=='pass' for c in checks[2:]) else 'partial'
            ctx['summary']=plan.get('summary','Source-bound biological pathway figure; inspect evidence and QA.')
            ctx['changes']=plan.get('changes',[]);ctx['coverage']=coverage
            ctx['nomenclature_notes']=bio['nomenclature_warnings']
            ctx['figure']={'elements':len(rendered['elements']),'relations':len(rendered['relations'])}
            write_json(str(output/'schematic_plan.json'),plan)
            write_json(str(output/'figure_map.json'),{'case_id':case_id,**rendered})
            ctx['artifacts']=[artifact(v,'editable_source' if k=='svg' else 'export_'+k,str(output)) for k,v in rendered['files'].items()]
            ctx['artifacts'] += [artifact(str(output/name),role,str(output)) for name,role in [('schematic_plan.json','plan'),('figure_map.json','source_map'),('qa_report.json','qa')]]
            explicit={**plan.get('contract_values',{}),**explicit}
    except Exception as exc:
        ctx['status']='failed';ctx['uncertainty'].append(str(exc))
    write_json(str(output/'qa_report.json'),{'checks':checks,'scope':'Technical/source checks; scientific review remains source-dependent'})
    ctx['verification']={c['name']:c['status'] for c in checks}
    ctx['qa']={'report':'qa_report.json','checks':ctx['verification'],'passed':sum(c['status']=='pass' for c in checks),'failed':sum(c['status']=='fail' for c in checks)}
    result=build_result(case_id,meta['contract'],ctx,explicit)
    write_json(str(output/'result.json'),result)
    write_json(str(output/'run_manifest.json'),{'case_id':case_id,'duration_s':round(time.time()-start,3),
               'skill_version':'2.0','input_root':str(input_root),'plan_sha256':digest(args.plan) if args.plan else None,
               'artifacts':[{**a,'sha256':digest(output/a['path'])} for a in ctx['artifacts'] if (output/a['path']).is_file()]})
    print(json.dumps({'status':result['status'],'case_status':result['case_status'], 'checks':result['verification'],
                      'uncertainty':result['uncertainty'],'contract':result['contract_validation']},ensure_ascii=False))
    return 1 if result['status']=='failed' else 0


if __name__=='__main__':
    raise SystemExit(main())
