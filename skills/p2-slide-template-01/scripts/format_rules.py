"""Template/slot/content auditing, including inherited font sizes."""
from pptx.oxml.ns import qn


def effective_size(shape,paragraph,run,slide):
    if run.font.size:return run.font.size.pt,'run'
    if paragraph.font.size:return paragraph.font.size.pt,'paragraph'
    level=paragraph.level+1
    owners=[shape]
    if shape.is_placeholder:
        owners += [s for s in slide.slide_layout.placeholders if s.placeholder_format.idx==shape.placeholder_format.idx]
    for owner in owners:
        if not owner.has_text_frame:continue
        node=owner.text_frame._txBody.find(qn('a:lstStyle'))
        if node is not None:
            found=node.find(qn('a:lvl%dpPr'%level))
            if found is not None:
                found=found.find(qn('a:defRPr'))
                if found is not None and found.get('sz'):return int(found.get('sz'))/100,'placeholder/listStyle'
        if owner is not shape:
            for p in owner.text_frame.paragraphs:
                if p.font.size:return p.font.size.pt,'layout/paragraph'
                for r in p.runs:
                    if r.font.size:return r.font.size.pt,'layout/run'
    styles=slide.slide_layout.slide_master.element.find(qn('p:txStyles'))
    if styles is not None:
        title=slide.shapes.title is not None and shape.shape_id==slide.shapes.title.shape_id
        style='titleStyle' if title else 'bodyStyle' if shape.is_placeholder else 'otherStyle'
        node=styles.find(qn('p:'+style))
        if node is not None:
            node=node.find(qn('a:lvl%dpPr'%level))
            if node is not None:
                node=node.find(qn('a:defRPr'))
                if node is not None and node.get('sz'):return int(node.get('sz'))/100,'master/'+style
    return None,'unresolved'


def audit_format(path,plan):
    from pptx import Presentation
    prs=Presentation(path);small=[];unknown=[];overlap=[];slots=[]
    floor=float(plan.get('format_rules',{}).get('min_body_pt',16))
    title_floor=float(plan.get('format_rules',{}).get('min_title_pt',24))
    for i,(slide,spec) in enumerate(zip(prs.slides,plan['slides']),1):
        requested=spec.get('placeholder_map',{})
        existing={s.placeholder_format.idx:s for s in slide.placeholders}
        if len(set(requested.values()))!=len(requested):slots.append({'slide':i,'issue':'roles share one placeholder'})
        if 'title' in requested and (slide.shapes.title is None or slide.shapes.title.placeholder_format.idx!=requested['title']):
            slots.append({'slide':i,'issue':'actual title not bound to requested slot'})
        for shape in slide.shapes:
            if not shape.has_text_frame or not shape.text.strip():continue
            threshold=8 if shape.name.startswith(('SG_source','TA_footer')) else 9 if shape.name=='SGV_caption' else title_floor if (slide.shapes.title is not None and shape.shape_id==slide.shapes.title.shape_id) else floor
            for p in shape.text_frame.paragraphs:
                for run in p.runs:
                    if not run.text.strip():continue
                    size,basis=effective_size(shape,p,run,slide)
                    if size is None:unknown.append({'slide':i,'shape':shape.name,'basis':basis})
                    elif size<threshold:small.append({'slide':i,'shape':shape.name,'size_pt':size,'minimum':threshold,'basis':basis})
            if slide.shapes.title is not None and shape.shape_id!=slide.shapes.title.shape_id and not shape.name.startswith('TA_footer'):
                title=slide.shapes.title
                dx=min(title.left+title.width,shape.left+shape.width)-max(title.left,shape.left)
                dy=min(title.top+title.height,shape.top+shape.height)-max(title.top,shape.top)
                if dx>10000 and dy>10000:overlap.append({'slide':i,'shapes':[title.name,shape.name]})
    return [{'name':'effective_typography','status':'fail' if small else 'warn' if unknown else 'pass','small_text':small,'unresolved':unknown},
            {'name':'actual_slot_mapping','status':'fail' if slots else 'pass','issues':slots},
            {'name':'title_content_separation','status':'fail' if overlap else 'pass','issues':overlap}]


def build_result(case_id,contract,context,explicit=None):
    result={'case_id':case_id,**context}
    result.update({k:v for k,v in (explicit or {}).items() if k not in {'case_id','status','case_status','uncertainty','sources'}})
    result['case_id']=case_id
    if isinstance(contract,dict):
        specs=contract.get('properties',{}) if contract.get('type')=='object' else contract
    else:specs={(x if isinstance(x,str) else x.get('name',x.get('key',x.get('field','')))):({} if isinstance(x,str) else x) for x in contract or []}
    errors=[]
    types={'string':str,'integer':int,'number':(int,float),'array':list,'list':list,'object':dict,'boolean':bool}
    for key,spec in specs.items():
        if key not in result or result[key] is None:
            result.setdefault(key,None);errors.append(key);continue
        kind=spec.get('type') if isinstance(spec,dict) else spec
        if isinstance(kind,str) and kind in types and (not isinstance(result[key],types[kind]) or kind in {'integer','number'} and isinstance(result[key],bool)):
            errors.append(key)
        elif isinstance(spec,dict) and spec.get('type'):
            try:
                import jsonschema
                jsonschema.validate(result[key],spec)
            except ImportError:pass
            except Exception:errors.append(key)
    if errors and result.get('status')=='success':result['status']='partial'
    result['case_status']='complete' if result.get('status')=='success' else 'incomplete'
    result['contract_validation']={'status':'fail' if errors else 'pass','unresolved':errors}
    result['missing_information']=[{'field':k,'reason':'Explicit value or correct type required'} for k in errors]
    return result
