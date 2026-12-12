"""Source-preserving native-object migration into a real target template.

No scientific paraphrasing: rich text, tables, charts/workbooks, pictures and
groups travel as native OOXML. Relationship graphs are copied with unique part
names. Source hyperlinks to other slides need an explicit roster adapter.
"""
import copy
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
from lxml import etree as ET
from pptx import Presentation
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.util import Inches

EMU=914400


def validate_native_parts(path):
    """Cheap fail-closed checks for corruption Python's parser can otherwise read."""
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.startswith(('ppt/slides/','ppt/slideLayouts/','ppt/slideMasters/')) or not name.endswith('.xml'):continue
            root=ET.fromstring(archive.read(name))
            for body in root.iter(qn('p:txBody')):
                tags=[e.tag for e in body]
                if not tags or tags[0]!=qn('a:bodyPr') or qn('a:lstStyle') in tags and tags.index(qn('a:lstStyle'))!=1:
                    raise ValueError('Invalid OOXML text-body child order: '+name)
            for style in root.iter(qn('a:lstStyle')):
                tags=[e.tag for e in style]
                if len(tags)!=len(set(tags)):raise ValueError('Duplicate native paragraph style level: '+name)


class PartCopier:
    def __init__(self, package):
        self.package=package;self.memo={};self.used={str(p.partname) for p in package.iter_parts()};self.counter=0

    def copy(self, source):
        if source in self.memo:return self.memo[source]
        name=Path(str(source.partname));directory=str(name.parent).replace('\\','/')
        while True:
            self.counter+=1;new=f'{directory}/adapted_{self.counter}{name.suffix}'
            if new not in self.used:break
        self.used.add(new)
        part=Part.load(PackURI(new),source.content_type,self.package,source.blob)
        self.memo[source]=part
        mapping={}
        for rel in source.rels.values():
            if rel.reltype.endswith(('/slide','/slideMaster','/slideLayout')):
                raise ValueError('Cross-slide/master dependency requires explicit native adapter: '+rel.reltype)
            target=rel.target_ref if rel.is_external else self.copy(rel.target_part)
            mapping[rel.rId]=part.rels._add_relationship(rel.reltype,target,rel.is_external)
        if mapping and (name.suffix.lower() in {'.xml','.vml'}):
            root=ET.fromstring(part.blob)
            rewrite_relationships(root,mapping)
            part._blob=ET.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
        return part


def rewrite_relationships(element,mapping):
    for node in element.iter():
        for key,value in list(node.attrib.items()):
            if value in mapping and ('relationships}' in key or key.endswith('}relid')):
                node.set(key,mapping[value])


def iter_shapes(shapes):
    for shape in shapes:
        yield shape
        if hasattr(shape,'shapes'):yield from iter_shapes(shape.shapes)


def content_signature(slide):
    """Scientific text, table strings, chart values and image bytes, not style."""
    result={'text':[],'tables':[],'charts':[],'images':[]}
    for shape in iter_shapes(slide.shapes):
        if shape.has_text_frame and shape.text.strip():result['text'].append(shape.text)
        if shape.has_table:result['tables'].append([[c.text for c in row.cells] for row in shape.table.rows])
        if shape.has_chart:
            chart=shape.chart
            try:categories=[c.label for c in chart.plots[0].categories]
            except (AttributeError,ValueError):categories=[]
            result['charts'].append({'categories':categories,'series':[{'name':s.name,'values':list(s.values),
                                     **({'x_values':list(s.x_values)} if hasattr(s,'x_values') else {})} for s in chart.series]})
        if hasattr(shape,'image'):result['images'].append(hashlib.sha256(shape.image.blob).hexdigest())
    return result


def slot(slide,idx):
    value=next((s for s in slide.placeholders if s.placeholder_format.idx==idx),None)
    if value is None:raise ValueError('Target placeholder idx not found: '+str(idx))
    return value


def copy_text(source,target,copier=None):
    """Keep runs, symbols, emphasis, paragraph levels; use target theme fonts."""
    tx=copy.deepcopy(source.text_frame._txBody)
    if copier:
        relations={}
        for node in tx.iter():
            for key,value in node.attrib.items():
                if 'relationships}' not in key or value not in source.part.rels:continue
                rel=source.part.rels[value]
                if rel.reltype.endswith('/slide'):raise ValueError('Text hyperlink needs explicit source-to-target slide mapping')
                child=rel.target_ref if rel.is_external else copier.copy(rel.target_part)
                relations[value]=target.part.rels._add_relationship(rel.reltype,child,rel.is_external)
        rewrite_relationships(tx,relations)
    for node in tx.iter():
        if node.tag in {qn('a:rPr'),qn('a:defRPr'),qn('a:endParaRPr')}:
            node.attrib.pop('sz',None)
            for child in list(node):
                if child.tag in {qn('a:latin'),qn('a:ea'),qn('a:cs')}:
                    node.remove(child)
                elif child.tag==qn('a:solidFill'):
                    rgb=child.find(qn('a:srgbClr'))
                    if rgb is not None and rgb.get('val','').upper() in {'000000','111111','222222','333333','444444','555555','666666','777777','888888','FFFFFF'}:
                        node.remove(child)
    old=target.text_frame._txBody
    # Preserve the target container's text box geometry/margins, not source ones.
    for position,tag in enumerate(('a:bodyPr','a:lstStyle')):
        old_child=old.find(qn(tag));new_child=tx.find(qn(tag))
        if new_child is not None:tx.remove(new_child)
        if old_child is not None:tx.insert(position,copy.deepcopy(old_child))
    old.getparent().replace(old,tx)


def transfer_shape(source,target,copier,bounds,id_map):
    element=copy.deepcopy(source.element)
    relationships={}
    for node in element.iter():
        for key,value in node.attrib.items():
            if 'relationships}' not in key or value not in source.part.rels:continue
            rel=source.part.rels[value]
            if rel.reltype.endswith('/slide'):
                raise ValueError('Internal slide hyperlink requires explicit destination mapping')
            child=rel.target_ref if rel.is_external else copier.copy(rel.target_part)
            relationships[value]=target.part.rels._add_relationship(rel.reltype,child,rel.is_external)
    rewrite_relationships(element,relationships)
    next_id=max([s.shape_id for s in iter_shapes(target.shapes)]+[1])+1
    for node in element.iter(qn('p:cNvPr')):
        id_map[node.get('id')]=str(next_id)
        node.set('id',str(next_id));next_id+=1
    # A source placeholder idx must not accidentally bind to another target slot.
    for ph in element.iter(qn('p:ph')):ph.getparent().remove(ph)
    target.shapes._spTree.insert_element_before(element,'p:extLst')
    shape=target.shapes[-1]
    shape.left,shape.top,shape.width,shape.height=map(int,bounds)
    return shape


def footer(slide,policy,index):
    if not policy:return []
    from pptx.enum.shapes import PP_PLACEHOLDER as PH
    records=[]
    for owner in (slide.slide_layout,slide.slide_layout.slide_master):
        for source in owner.placeholders:
            kind=source.placeholder_format.type
            if kind not in {PH.FOOTER,PH.SLIDE_NUMBER}:continue
            if kind==PH.FOOTER and not policy.get('text'):continue
            if kind==PH.SLIDE_NUMBER and not policy.get('show_slide_number'):continue
            if any(s.name=='TA_footer_'+str(kind) for s in slide.shapes):continue
            element=copy.deepcopy(source.element)
            element.find('.//'+qn('p:cNvPr')).set('id',str(max(s.shape_id for s in iter_shapes(slide.shapes))+1))
            slide.shapes._spTree.insert_element_before(element,'p:extLst');shape=slide.shapes[-1]
            shape.name='TA_footer_'+str(kind)
            # Materialize inherited geometry before detaching placeholder semantics.
            shape.left,shape.top,shape.width,shape.height=source.left,source.top,source.width,source.height
            shape.text=str(index) if kind==PH.SLIDE_NUMBER else policy['text']
            if policy.get('font_size_pt'):
                from pptx.util import Pt
                for paragraph in shape.text_frame.paragraphs:
                    paragraph.font.size=Pt(policy['font_size_pt'])
            records.append(shape.name)
    return records


def painted_bounds(shape):
    """Axis-aligned envelope of the rotated object, in slide EMUs."""
    import math
    angle=math.radians(shape.rotation or 0)
    c,s=abs(math.cos(angle)),abs(math.sin(angle))
    w,h=shape.width*c+shape.height*s,shape.width*s+shape.height*c
    return shape.left+(shape.width-w)/2,shape.top+(shape.height-h)/2,w,h


def adapt(source_path,template_path,plan,output):
    from slide_core import select_layout,sha256
    validate_native_parts(source_path);validate_native_parts(template_path)
    source=Presentation(source_path);target=Presentation(template_path)
    for item in list(target.slides._sldIdLst):
        target.part.drop_rel(item.rId);target.slides._sldIdLst.remove(item)
    pages=plan.get('slides',[])
    if not pages:raise ValueError('Explicit complete slide/layout mapping required')
    indices=[p.get('source_slide',i+1) for i,p in enumerate(pages)]
    if indices!=list(range(1,len(source.slides)+1)) and not plan.get('authorized_roster_change'):
        raise ValueError('Format adaptation must preserve complete source roster unless task authorizes a changed roster')
    copier=PartCopier(target.part.package);reports=[];limitations=[]
    for i,spec in enumerate(pages,1):
        source_index=spec.get('source_slide',i)
        if type(source_index) is not int or not 1<=source_index<=len(source.slides):raise ValueError('Invalid source slide')
        old=source.slides[source_index-1]
        new=target.slides.add_slide(select_layout(target,spec))
        mapping=spec.get('placeholder_map',{})
        if len(set(mapping.values()))!=len(mapping):raise ValueError('Title/body/visual roles must use distinct target placeholder idx values')
        title=slot(new,int(mapping['title'])) if 'title' in mapping else new.shapes.title
        if old.shapes.title is not None and title is None:raise ValueError('No target title placeholder')
        if old.shapes.title is not None:copy_text(old.shapes.title,title,copier)
        objects=[s for s in old.shapes if old.shapes.title is None or s.shape_id!=old.shapes.title.shape_id]
        # All source objects travel unless task explicitly identifies omissions.
        omissions={int(x['shape_id']):x for x in spec.get('omit_objects',[]) if x.get('reason')}
        if omissions and not plan.get('authorized_content_omissions'):
            raise ValueError('Object omission needs explicit task authorization, not only a layout convenience')
        objects=[s for s in objects if s.shape_id not in omissions]
        explicit=spec.get('object_map',{})
        candidates=[p for p in new.placeholders if title is None or p.shape_id!=title.shape_id]
        if 'content_bounds_in' in spec:
            dest=[v*EMU for v in spec['content_bounds_in']]
        elif 'body' in mapping:
            body=slot(new,int(mapping['body']));dest=[body.left,body.top,body.width,body.height]
        elif candidates:
            left=min(p.left for p in candidates);top=min(p.top for p in candidates)
            dest=[left,top,max(p.left+p.width for p in candidates)-left,max(p.top+p.height for p in candidates)-top]
        else:raise ValueError('No target content placeholder; declare actual safe content_bounds_in')
        if objects:
            boxes=[painted_bounds(obj) for obj in objects]
            x0=min(b[0] for b in boxes);y0=min(b[1] for b in boxes)
            sw=max(x+w for x,y,w,h in boxes)-x0
            sh=max(y+h for x,y,w,h in boxes)-y0
            scale=min(dest[2]/max(1,sw),dest[3]/max(1,sh))
        else:x0=y0=0;scale=1;sw=sh=0
        # Only reflow an unassigned text/picture pair. Never split annotated
        # composites, connectors, groups or explicit placeholder assignments.
        shifts={}
        if len(objects)==2 and not explicit:
            pic=next((o for o in objects if o.shape_type==13 and o.rotation),None)
            txt=next((o for o in objects if o.has_text_frame and o.text.strip()),None)
            if pic is not None and txt is not None:
                px,py,pw,ph=painted_bounds(pic)
                tx,ty,tw,th=painted_bounds(txt)
                gap=EMU*.15
                if px<tx+tw and tx<px+pw and py<ty+th and ty<py+ph:
                    first,second=(pic,txt) if py+ph/2<ty+th/2 else (txt,pic)
                    _,fy,_,fh=painted_bounds(first)
                    shifts[second.shape_id]=fy+fh+gap-painted_bounds(second)[1]
                    y0=fy
                    sh=ph+th+gap
                    scale=min(dest[2]/max(1,sw),dest[3]/sh)
        transferred=[];id_map={}
        if old.shapes.title is not None:id_map[str(old.shapes.title.shape_id)]=str(title.shape_id)
        for shape in objects:
            rule=explicit.get(str(shape.shape_id),{})
            if 'placeholder_idx' in rule:
                box=slot(new,int(rule['placeholder_idx']))
                if rule.get('mode')=='text':
                    if not shape.has_text_frame or not box.has_text_frame:raise ValueError('Text mapping needs two text frames')
                    copy_text(shape,box,copier)
                    id_map[str(shape.shape_id)]=str(box.shape_id)
                    transferred.append({'source_shape':shape.shape_id,'target_shape':box.shape_id,'mode':'inherited_text'})
                    continue
                _,_,pw,ph=painted_bounds(shape)
                s=min(box.width/max(1,pw),box.height/max(1,ph))
                bounds=[box.left+(box.width-shape.width*s)/2,box.top+(box.height-shape.height*s)/2,shape.width*s,shape.height*s]
            else:
                bounds=[dest[0]+(dest[2]-sw*scale)/2+(shape.left-x0)*scale,
                        dest[1]+(dest[3]-sh*scale)/2+(shape.top+shifts.get(shape.shape_id,0)-y0)*scale,shape.width*scale,shape.height*scale]
            copied=transfer_shape(shape,new,copier,bounds,id_map)
            object_scale=bounds[2]/max(1,shape.width)
            # Keep explicit typography size relative to uniform geometry scaling.
            for node in copied.element.iter():
                if node.tag in {qn('a:rPr'),qn('a:defRPr'),qn('a:endParaRPr')}:
                    if node.get('sz') and not hasattr(shape,'shapes'):node.set('sz',str(round(int(node.get('sz'))*object_scale)))
                    for child in list(node):
                        if child.tag in {qn('a:latin'),qn('a:ea'),qn('a:cs')}:
                            node.remove(child)
                    for child in list(node):
                        if child.tag!=qn('a:solidFill'):continue
                        rgb=child.find(qn('a:srgbClr'))
                        neutral=rgb is not None and rgb.get('val','').upper() in {'000000','111111','222222','333333','444444','555555','666666','777777','888888','FFFFFF'}
                        if neutral or spec.get('apply_theme_text_color') is True:
                            node.remove(child)
            transferred.append({'source_shape':shape.shape_id,'target_shape':copied.shape_id,'mode':'native_object','scale':object_scale})
        for element in new.element.iter():
            if element.tag in {qn('a:stCxn'),qn('a:endCxn')}:
                if element.get('id') not in id_map:raise ValueError('Connector refers to omitted/unmapped source shape')
                element.set('id',id_map[element.get('id')])
        # Remove only unfilled target content placeholders; keep filled title/text slots.
        used={x['target_shape'] for x in transferred}
        for shape in list(new.placeholders):
            if (title is None or shape.shape_id!=title.shape_id) and shape.shape_id not in used:
                shape.element.getparent().remove(shape.element)
        if old.has_notes_slide:new.notes_slide.notes_text_frame.text=old.notes_slide.notes_text_frame.text
        if old.element.find(qn('p:timing')) is not None:limitations.append({'slide':i,'issue':'Source animation timeline not migrated; native content retained'})
        notes=footer(new,plan.get('footer_policy'),i)
        reports.append({'slide_index':i,'source_slide':source_index,'source_title':old.shapes.title.text if old.shapes.title is not None else '',
                        'layout':new.slide_layout.name,'objects':transferred,'omissions':list(omissions.values()),'footers':notes,
                        'source_content':content_signature(old)})
    target.save(output)
    validate_native_parts(output)
    actual=Presentation(output)
    for report,slide in zip(reports,actual.slides):
        report['target_content']=content_signature(slide)
        a,b=report['source_content'],report['target_content']
        from collections import Counter
        missing={}
        for key in a:
            before=Counter(json.dumps(x,sort_keys=True,ensure_ascii=False) for x in a[key])
            after=Counter(json.dumps(x,sort_keys=True,ensure_ascii=False) for x in b[key])
            missing[key]=list((before-after).elements())
        report['missing_content']={k:v for k,v in missing.items() if v}
    return {'source_sha256':sha256(source_path),'template_sha256':sha256(template_path),
            'source_slides':len(source.slides),'target_slides':len(actual.slides),'slides':reports,'limitations':limitations}
