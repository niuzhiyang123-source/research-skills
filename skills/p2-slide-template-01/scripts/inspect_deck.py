"""Read original deck content, native object kinds and evidence before mapping."""
import argparse,json
from pathlib import Path
from pptx import Presentation
from slide_core import sha256,template_report,write_json

def inspect(path):
    prs=Presentation(path)
    def record(shape):
        item={'id':shape.shape_id,'name':shape.name,'type':str(shape.shape_type),
              'bounds_in':[v/914400 for v in (shape.left,shape.top,shape.width,shape.height)]}
        if shape.is_placeholder:item['placeholder_idx']=shape.placeholder_format.idx
        if shape.has_text_frame:item['text']=shape.text
        if shape.has_table:item['table']=[[c.text for c in row.cells] for row in shape.table.rows]
        if shape.has_chart:
            chart=shape.chart
            item['chart']={'categories':[c.label for c in chart.plots[0].categories],
                           'series':[{'name':s.name,'values':list(s.values)} for s in chart.series]}
        if hasattr(shape,'image'):
            item['image']={'sha256':__import__('hashlib').sha256(shape.image.blob).hexdigest(),'extension':shape.image.ext,'size_px':list(shape.image.size)}
        if hasattr(shape,'shapes'):item['children']=[record(s) for s in shape.shapes]
        return item
    return {'path':str(path),'sha256':sha256(path),'template':template_report(path),
            'slides':[{'slide_index':i+1,'layout':s.slide_layout.name,'objects':[record(x) for x in s.shapes],
                       'notes':s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''} for i,s in enumerate(prs.slides)]}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();write_json(a.output,inspect(a.source));print('Source deck indexed')
