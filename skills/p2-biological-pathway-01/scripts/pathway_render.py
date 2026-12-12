"""Editable biological glyphs, constrained layout, matched legends and real exports."""
import math
from pathlib import Path
import re
import warnings
from schematic_core import configure_matplotlib, text_lines, _text_extent_px
from bio_rules import group_key

COLORS = {'protein': '#2166AC', 'receptor': '#B2182B', 'gene': '#762A83', 'rna': '#762A83',
          'complex': '#762A83', 'compound': '#9C6500', 'entity': '#9C6500',
          'process': '#1B7837', 'output': '#1B7837', 'cell': '#555555'}
STYLES = {'activation': ('#444444', '-', '-|>'), 'inhibition': ('#B2182B', '-', '-[,widthB=0.7,lengthB=0'),
          'binding': ('#1B7837', ':', '-'), 'association': ('#777777', ':', '-'),
          'phosphorylation': ('#B2182B', '-', '-|>'), 'ubiquitination': ('#762A83', '-.', '-|>'),
          'translocation': ('#2166AC', '--', '-|>'), 'recruitment': ('#1B7837', '-', '-|>'),
          'conversion': ('#444444', '-', '-|>'), 'transcription': ('#762A83', '-', '-|>')}


def glyph(ax, kind, x, y, w, h, color, fill='#F7FBFF', gid=None):
    from matplotlib.patches import FancyBboxPatch, Ellipse, Rectangle
    if kind in {'compound', 'entity', 'cell'}:
        patch = Ellipse((x, y), w, h, facecolor=fill, edgecolor=color, linewidth=.85)
    elif kind in {'gene', 'rna', 'process', 'output'}:
        patch = Rectangle((x-w/2, y-h/2), w, h, facecolor=fill, edgecolor=color, linewidth=.85)
    else:
        radius = min(w, h)/2 if kind == 'receptor' else 2
        patch = FancyBboxPatch((x-w/2, y-h/2), w, h, boxstyle=f'round,pad=0,rounding_size={radius}',
                              facecolor=fill, edgecolor=color, linewidth=.85)
    patch.set_gid(gid)
    ax.add_patch(patch)
    if kind == 'complex':
        inner = FancyBboxPatch((x-w/2+1, y-h/2+1), w-2, h-2, boxstyle='round,pad=0,rounding_size=1',
                               facecolor='none', edgecolor=color, linewidth=.5)
        inner.set_gid((gid or 'glyph') + '_inner')
        ax.add_patch(inner)
    if kind in {'gene', 'rna'}:
        line, = ax.plot([x-w/2+1, x+w/2-1], [y+h/2-1, y+h/2-1], color=color, linewidth=.6)
        line.set_gid((gid or 'glyph') + '_baseline')


def topology(plan):
    ids = [e['id'] for e in plan['entities']]
    edges = [(r['source'], r['target']) for r in plan.get('relations', [])
             if r['relation'] not in {'binding', 'association'} and r.get('role') != 'feedback']
    try:
        import networkx as nx
        graph = nx.DiGraph()
        graph.add_nodes_from(ids)
        graph.add_edges_from(edges)
        components = list(nx.strongly_connected_components(graph))
        condensed = nx.condensation(graph, components)
        depth = {}
        for n in nx.topological_sort(condensed):
            depth[n] = max((depth[p]+1 for p in condensed.predecessors(n)), default=0)
        return {eid: depth[condensed.graph['mapping'][eid]] for eid in ids}, {
            'engine': 'networkx', 'cyclic_components': [sorted(c) for c in components if len(c)>1]}
    except ImportError:
        # Honest fallback: bounded relaxation; preserve scientific edges unchanged.
        levels = {eid: 0 for eid in ids}
        for _ in ids:
            before = dict(levels)
            for a, b in edges:
                levels[b] = min(len(ids)-1, max(levels[b], before[a]+1))
            if levels == before:
                break
        return levels, {'engine': 'bounded_fallback', 'note': 'Install networkx for SCC layout; review cycles manually'}


def layout(plan, font, legend_rows):
    levels, top = topology(plan)
    groups = [dict(g) for g in plan.get('groups', [])]
    for i, g in enumerate(groups):
        if not g.get('region'):
            members = len(g.get('members', []))
            g['region'] = {'x_mm': 8+i*57, 'y_mm': 20, 'width_mm': 52, 'height_mm': max(55, members*24+10)}
    right = max((g['region']['x_mm']+g['region']['width_mm'] for g in groups), default=0)
    width = float(plan.get('layout', {}).get('width_mm', max(180, right+8, (max(levels.values(), default=0)+1)*40+16)))
    entries = []
    ranks = {}
    for e in plan['entities']:
        key = levels[e['id']]
        ranks.setdefault(key, []).append(e['id'])
    for e in plan['entities']:
        label = e['label'] + ('\n'+e['detail'] if e.get('detail') else '')
        group = next((g for g in groups if e['id'] in g.get('members', [])), None)
        w = float(e.get('width_mm', 28))*float(e.get('size_scale', 1))
        h0 = float(e.get('height_mm', 13))*float(e.get('size_scale', 1))
        lines = []
        for line in label.splitlines():
            lines += text_lines(line, w-4, 7.2, font)
        h = max(h0, len(lines)*3.4+5)
        if e.get('position'):
            x, y = e['position']['x_mm'], e['position']['y_mm']
        elif group:
            region = group['region']
            ordered = sorted(group.get('members', []), key=lambda k: (levels.get(k, 0), k))
            group_levels=sorted(set(levels.get(k,0) for k in ordered))
            if (region['width_mm']-12)/max(1,len(group_levels))>=w+5:
                column=group_levels.index(levels[e['id']])
                same=[k for k in ordered if levels.get(k,0)==levels[e['id']]]
                j,n=same.index(e['id']),len(same)
                x=region['x_mm']+6+(column+.5)*(region['width_mm']-12)/len(group_levels)
            else:
                j,n=ordered.index(e['id']),len(ordered)
                x=region['x_mm']+region['width_mm']/2
            y = region['y_mm']+8+(j+.5)*(region['height_mm']-12)/max(1,n)
        else:
            same = ranks[levels[e['id']]]
            x = 9+(width-18)*(levels[e['id']]+.5)/(max(levels.values(), default=0)+1)
            y = 26+same.index(e['id'])*24
        entries.append({**e, 'x': float(x), 'y': float(y), 'w': w, 'h': h, 'lines': lines,
                        'font_size': 7.2, 'group': group_key(group) if group else None})
    bottom = max([e['y']+e['h']/2 for e in entries]+[g['region']['y_mm']+g['region']['height_mm'] for g in groups]+[40])
    height = max(float(plan.get('layout', {}).get('height_mm', 0)), bottom+12+legend_rows*7)
    return entries, groups, {'width_mm': width, 'height_mm': height, 'content_bottom': bottom, **top}


def border(node, x, y):
    dx, dy = x-node['x'], y-node['y']
    if dx == dy == 0:
        return node['x'], node['y']
    if node['kind'] in {'compound', 'entity', 'cell'}:
        scale = 1/math.sqrt((dx/(node['w']/2))**2+(dy/(node['h']/2))**2)
    else:
        scale = min(node['w']/2/abs(dx) if dx else float('inf'), node['h']/2/abs(dy) if dy else float('inf'))
    return node['x']+scale*dx, node['y']+scale*dy


def render(plan, output, figure_id='fig1'):
    from matplotlib.patches import FancyArrowPatch, Rectangle
    all_text = [plan.get('title', '')]+[e['label']+e.get('detail','') for e in plan['entities']]+[g.get('label','') for g in plan.get('groups',[])]
    font = configure_matplotlib(all_text)
    import matplotlib.pyplot as plt
    plt.rcParams['svg.hashsalt']='biological-pathway-v2'
    kinds = list(dict.fromkeys(e['kind'] for e in plan['entities']))
    types = list(dict.fromkeys(r['relation'] for r in plan.get('relations', [])))
    data = plan.get('_rendered_data', [])
    data_legends = list({(m['field'],m['visual_channel'],str(m.get('domain')),m.get('unit','')):m for m in data}.values())
    extras = []
    if any(r.get('role') == 'feedback' for r in plan.get('relations', [])):
        extras.append('Feedback is labelled; line ends show effect')
    if any(r.get('certainty') == 'uncertain' for r in plan.get('relations', [])):
        extras.append('proposed: uncertain/inferred relation')
    rows = math.ceil((len(kinds)+len(types))/3)+len(extras)+len(data_legends)
    placed, groups, dims = layout(plan, font['font'], rows)
    width, height = dims['width_mm'], dims['height_mm']
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(width/25.4, height/25.4))
    ax = fig.add_axes([0,0,1,1]); ax.set_xlim(0,width); ax.set_ylim(height,0); ax.axis('off')
    fig.canvas.draw()
    if plan.get('title'):
        ax.text(width/2, 7, plan['title'], fontsize=9, ha='center', va='center', weight='bold').set_gid('figure_title')
    for i,g in enumerate(groups):
        r=g['region']; x,y,w,h=[r[k] for k in ('x_mm','y_mm','width_mm','height_mm')]
        if g.get('kind')=='membrane':
            coords = [([x,x],[y,y+h]),([x+w,x+w],[y,y+h])] if g.get('orientation','vertical')=='vertical' else [([x,x+w],[y,y]),([x,x+w],[y+h,y+h])]
            for j,(xx,yy) in enumerate(coords):
                ax.plot(xx,yy,color='#6A8FAF',linewidth=1.2,zorder=0)[0].set_gid(f'group_{i}_membrane_{j}')
        else:
            p=Rectangle((x,y),w,h,facecolor='#FCFCFC',edgecolor='#AAAAAA',linewidth=.6,linestyle='--',zorder=0)
            p.set_gid(f'group_{i}');ax.add_patch(p)
        ax.text(x+1,y-2,g.get('label',group_key(g)),fontsize=6.8,color='#555555').set_gid(f'group_label_{i}')
    byid={e['id']:e for e in placed}
    edge_records=[]; route_issues=[]
    for i,r in enumerate(plan.get('relations', [])):
        a,b=byid[r['source']],byid[r['target']]
        x1,y1=border(a,b['x'],b['y']);x2,y2=border(b,a['x'],a['y'])
        if r['source']==r['target']:
            x1,y1=a['x']-a['w']*.3,a['y']-a['h']/2
            x2,y2=a['x']+a['w']*.3,a['y']-a['h']/2
        color,dash,endpoint=STYLES[r['relation']]
        role=r.get('role'); curve=float(r.get('curvature',-1.5 if r['source']==r['target'] else .38 if role=='feedback' else 0))
        # Route explicit parallel edges separately without merging distinct claims.
        twins=[j for j,s in enumerate(plan.get('relations',[])) if s['source']==r['source'] and s['target']==r['target']]
        if len(twins)>1 and 'curvature' not in r:
            curve+=(twins.index(i)-(len(twins)-1)/2)*.25
        arrow=FancyArrowPatch((x1,y1),(x2,y2),arrowstyle=endpoint,mutation_scale=8,
                             color=color,linewidth=r.get('line_width',.9),linestyle=dash,
                             connectionstyle=f'arc3,rad={curve}',shrinkA=.5,shrinkB=.5,zorder=2)
        arrow.set_gid('edge_'+str(i));ax.add_patch(arrow)
        if math.hypot(x2-x1,y2-y1)<3:
            route_issues.append('Insufficient visible edge length: '+str(i))
        # Sample the actual Matplotlib quadratic in millimetres. Reversed
        # endpoints invert the normal, so opposite radii retrace the same path.
        def obstacles(rad):
            arrow.set_connectionstyle(f'arc3,rad={rad}')
            p0,p1,p2=arrow.get_path().vertices[:3]
            count=max(20,math.ceil(math.dist(p0,p1)+math.dist(p1,p2)))
            hits=set()
            for step in range(1,count):
                t=step/count
                x,y=(1-t)**2*p0+2*(1-t)*t*p1+t*t*p2
                if not (1<x<width-1 and 11<y<dims['content_bottom']+4):
                    hits.add('title, legend or canvas boundary')
                for other in placed:
                    if other['id'] in (a['id'],b['id']): continue
                    if abs(x-other['x'])<other['w']/2+2 and abs(y-other['y'])<other['h']/2+2:
                        hits.add('unrelated node '+other['id'])
            for prev in edge_records:
                pair=(prev['source'],prev['target'])
                if pair==(a['id'],b['id']) and abs(rad-prev['curvature'])<.12:
                    hits.add('coincident '+prev['id'])
                elif pair==(b['id'],a['id']) and abs(rad+prev['curvature'])<.12:
                    hits.add('coincident '+prev['id'])
            return hits
        hits=obstacles(curve)
        if hits and 'curvature' not in r and a is not b:
            for alt in (.22,-.22,.36,-.36,.5,-.5,.72,-.72):
                if not obstacles(alt):
                    curve,hits=alt,set()
                    break
            arrow.set_connectionstyle(f'arc3,rad={curve}')
        route_issues.extend(f'Edge {i} crosses {hit}' for hit in sorted(hits))
        vertices=arrow.get_path().vertices
        label=r.get('label','')
        if r.get('certainty')=='uncertain': label=(label+' (proposed)').strip()
        if role=='feedback' and 'feedback' not in label.lower() and '反馈' not in label:
            label=('feedback '+label).strip()
        if label:
            # Arc midpoint offset; move label with curvature rather than put it on nodes.
            midpoint=(vertices[0]+2*vertices[1]+vertices[2])/4 if len(vertices)>=3 else [(x1+x2)/2,(y1+y2)/2]
            lx,ly=midpoint[0],midpoint[1]-2
            ax.text(lx,ly,label,fontsize=6,ha='center',va='center',bbox={'facecolor':'white','edgecolor':'none','pad':.6},zorder=4).set_gid('edge_label_'+str(i))
        edge_records.append({**r,'id':'edge_'+str(i),'endpoint':endpoint,'color':color,'linestyle':dash,
                             'line_width':r.get('line_width',.9),'curvature':curve})
    for e in placed:
        color=COLORS.get(e['kind'],'#555555')
        glyph(ax,e['kind'],e['x'],e['y'],e['w'],e['h'],color,e.get('fill','#F7FBFF'),'entity_'+e['id'])
        from matplotlib.colors import to_rgb
        rgb=to_rgb(e.get('fill','#F7FBFF'))
        linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        luminance=sum(a*b for a,b in zip(linear,[.2126,.7152,.0722]))
        text_color='white' if luminance<.179 else '#111111'
        for i,line in enumerate(e['lines']):
            ax.text(e['x'],e['y']+(i-(len(e['lines'])-1)/2)*3.4,line,fontsize=e['font_size'],ha='center',va='center',
                    fontstyle='italic' if e['kind']=='gene' else 'normal',color=text_color,zorder=5).set_gid('label_'+e['id']+'_'+str(i))
    y0=dims['content_bottom']+10
    items=[(t,'edge') for t in types]+[(k,'node') for k in kinds]
    for i,(kind,category) in enumerate(items):
        x=5+(i%3)*(width-10)/3; y=y0+(i//3)*7
        if category=='edge':
            color,dash,endpoint=STYLES[kind]
            patch=FancyArrowPatch((x,y),(x+9,y),arrowstyle=endpoint,mutation_scale=7,color=color,linestyle=dash,linewidth=.9)
            patch.set_gid('legend_edge_'+kind);ax.add_patch(patch)
        else:
            glyph(ax,kind,x+4.5,y,8,4,COLORS.get(kind,'#555555'),gid='legend_node_'+kind)
        ax.text(x+11,y,kind,fontsize=5.8,va='center').set_gid('legend_label_'+kind)
    extra_y=y0+math.ceil(len(items)/3)*7
    for text in extras:
        ax.text(5,extra_y,text,fontsize=5.8,va='center');extra_y+=7
    for i,m in enumerate(data_legends):
        label=f"{m['field']} ({m.get('unit','') or 'unitless'}), {m['visual_channel']}"
        if m['visual_channel']=='color':
            from matplotlib import colormaps
            from matplotlib.colors import to_hex
            for j in range(30):
                ax.add_patch(Rectangle((5+j*.7,extra_y-1.5),.71,3,facecolor=to_hex(colormaps[m.get('cmap','viridis')](j/29)),edgecolor='none'))
            label+=f": {m['domain'][0]} to {m['domain'][1]}"
            x=29
        elif m['visual_channel'] in {'width','size'}:
            label+=f": domain={m['domain']}, range={m.get('range',[.7,2.2] if m['visual_channel']=='width' else [.85,1.2])}"
            x=5
        else:
            label+=': source values shown in nodes';x=5
        ax.text(x,extra_y,label,fontsize=5.5,va='center').set_gid('data_legend_'+str(i));extra_y+=7
    files={ext:str(output/(figure_id+'.'+ext)) for ext in ('svg','pdf','png')}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        for ext,path in files.items():
            fig.savefig(path,format=ext,dpi=int(plan.get('export',{}).get('dpi',300)),metadata={'Date':None} if ext=='svg' else None)
    plt.close(fig)
    geometry=[]; issues=list(dict.fromkeys(route_issues))
    for e in placed:
        if e['x']-e['w']/2<0 or e['x']+e['w']/2>width or e['y']-e['h']/2<0 or e['y']+e['h']/2>height:
            issues.append('Clipped node: '+e['id'])
        if max((_text_extent_px(t,e['font_size'],font['font'])[0] for t in e['lines']),default=0)>e['w']-3:
            issues.append('Overflow text: '+e['id'])
        group=next((g for g in groups if group_key(g)==e.get('group')),None)
        if group and group.get('kind')=='membrane' and e['kind']=='receptor':
            r=group['region']
            crosses=(e['x']-e['w']/2<=r['x_mm'] and e['x']+e['w']/2>=r['x_mm']+r['width_mm']) if group.get('orientation','vertical')=='vertical' else (e['y']-e['h']/2<=r['y_mm'] and e['y']+e['h']/2>=r['y_mm']+r['height_mm'])
            if not crosses: issues.append('Receptor does not span the declared membrane: '+e['id'])
        if group and group.get('kind')!='membrane':
            r=group['region']
            if not (r['x_mm']<=e['x']-e['w']/2 and e['x']+e['w']/2<=r['x_mm']+r['width_mm'] and r['y_mm']<=e['y']-e['h']/2 and e['y']+e['h']/2<=r['y_mm']+r['height_mm']):
                issues.append('Node crosses compartment boundary: '+e['id'])
        geometry.append({k:v for k,v in e.items() if k not in {'lines'}})
    for i,a in enumerate(placed):
        for b in placed[i+1:]:
            if abs(a['x']-b['x'])<(a['w']+b['w'])/2 and abs(a['y']-b['y'])<(a['h']+b['h'])/2:
                issues.append('Overlapping nodes: '+a['id']+'/'+b['id'])
    return {'files':files,'elements':geometry,'relations':edge_records,'groups':groups,'dimensions':dims,
            'data_mappings':data,'font':font,'issues':issues,'render_warnings':list(dict.fromkeys(str(w.message) for w in caught))}


def check_exports(rendered, plan):
    import xml.etree.ElementTree as ET
    from PIL import Image
    checks=[]
    svg=ET.parse(rendered['files']['svg']); ids=[e.get('id') for e in svg.iter() if e.get('id')]
    texts=[e for e in svg.iter() if e.tag.endswith('}text')]
    checks.append({'name':'editable_svg','status':'pass' if texts and len(ids)==len(set(ids)) else 'fail','texts':len(texts)})
    try:
        import fitz
        with fitz.open(rendered['files']['pdf']) as pdf:
            extracted=' '.join(p.get_text() for p in pdf)
            norm=lambda s: re.sub(r'\s+','',s)
            missing=[e['label'] for e in plan['entities'] if norm(e['label']) not in norm(extracted)]
            embedded=all(bool(pdf.extract_font(f[0])[3]) for p in pdf for f in p.get_fonts() if f[1]!='n/a')
            checks.append({'name':'pdf_text_fonts','status':'pass' if not missing and embedded else 'fail','missing_labels':missing,'embedded':embedded})
    except ImportError:
        from pypdf import PdfReader
        extracted=' '.join(p.extract_text() or '' for p in PdfReader(rendered['files']['pdf']).pages)
        missing=[e['label'] for e in plan['entities'] if re.sub(r'\s+','',e['label']) not in re.sub(r'\s+','',extracted)]
        checks.append({'name':'pdf_text_fonts','status':'warn' if not missing else 'fail','missing_labels':missing,'font_embedding':'not_checked_without_PyMuPDF'})
    with Image.open(rendered['files']['png']) as im:
        dpi=int(plan.get('export',{}).get('dpi',300)); w,h=im.size
        expected=[rendered['dimensions']['width_mm']/25.4*dpi,rendered['dimensions']['height_mm']/25.4*dpi]
        checks.append({'name':'png_dimensions','status':'pass' if abs(w-expected[0])<2 and abs(h-expected[1])<2 else 'fail','pixels':[w,h],'dpi':dpi})
    checks.append({'name':'layout','status':'fail' if rendered['issues'] else 'pass','issues':rendered['issues']})
    checks.append({'name':'render_fonts','status':'fail' if rendered['font'].get('missing_cjk') or any('Glyph' in w and 'missing' in w for w in rendered['render_warnings']) else 'pass','warnings':rendered['render_warnings']})
    return checks
