"""Build a synthetic original deck and a distinct native target template."""
import argparse,json
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree as ET
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from PIL import Image,ImageDraw


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
 folder=Path(a.output);folder.mkdir(parents=True,exist_ok=True)
 source=Presentation();source.slide_width=Inches(10);source.slide_height=Inches(7.5)
 titles=['Question and method','Results and native data','Limits and interpretation']
 notes=['Synthetic question; compare the same test split.','Synthetic values only; MAE units are illustrative.','No causal or real-world claim is supported.']
 for i,title in enumerate(titles):
  slide=source.slides.add_slide(source.slide_layouts[5]);slide.shapes.title.text=title
  slide.notes_slide.notes_text_frame.text=notes[i]
  if i==0:
   box=slide.shapes.add_textbox(Inches(.7),Inches(1.7),Inches(8.5),Inches(1.4))
   box.text='Does covariate X reduce MAE on the same test split?\nMethod: compare baseline and adjusted model.'
   image=Image.new('RGB',(600,200),'white');draw=ImageDraw.Draw(image)
   draw.rectangle((20,40,160,160),outline='navy',width=3);draw.line((160,100,400,100),fill='navy',width=3);draw.rectangle((400,40,560,160),outline='navy',width=3)
   image.save(folder/'method.png');slide.shapes.add_picture(str(folder/'method.png'),Inches(1.2),Inches(3.4),width=Inches(7.5))
  elif i==1:
   data=CategoryChartData();data.categories=['Baseline','Adjusted'];data.add_series('MAE',[4.2,3.1])
   slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,Inches(.6),Inches(1.5),Inches(5.6),Inches(4.5),data)
   table=slide.shapes.add_table(3,2,Inches(6.5),Inches(2),Inches(3),Inches(2.4)).table
   for row,values in enumerate([['Model','MAE'],['Baseline','4.20'],['Adjusted','3.10']]):
    for col,value in enumerate(values):
     table.cell(row,col).text=value
     for run in table.cell(row,col).text_frame.paragraphs[0].runs:run.font.size=Pt(18)
   continue
  else:
   box=slide.shapes.add_textbox(Inches(.8),Inches(2),Inches(8.4),Inches(3))
   box.text='Observed MAE decreases from 4.2 to 3.1.\nLimitation: synthetic data and one fixed split.\nNo causal or real-world claim is supported.'
  for para in box.text_frame.paragraphs:
   for run in para.runs:run.font.size=Pt(24)
 source.save(folder/'source.pptx')
 target=Presentation();target.slide_width=Inches(13.333);target.slide_height=Inches(7.5)
 # Configure real native layout defaults, not a slide-local fake template image.
 for layout in target.slide_layouts:
  for shape in layout.placeholders:
   if shape.has_text_frame:
    paragraph=shape.text_frame.paragraphs[0]
    paragraph.font.name='Arial';paragraph.font.size=Pt(30 if shape.placeholder_format.idx==0 else 20)
    lst=shape.text_frame._txBody.find(qn('a:lstStyle'))
    level=lst.find(qn('a:lvl1pPr'))
    if level is None:
     level=OxmlElement('a:lvl1pPr');lst.insert(0,level)
    props=level.find(qn('a:defRPr'))
    if props is None:
     props=OxmlElement('a:defRPr');level.append(props)
    props.set('sz','3000' if shape.placeholder_format.idx==0 else '2000')
 theme=target.slide_masters[0].part.part_related_by(RT.THEME)
 xml=ET.fromstring(theme.blob);ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
 for node in xml.findall('.//a:fontScheme/*/a:latin',ns):node.set('typeface','Arial')
 xml.find('.//a:clrScheme/a:accent1/a:srgbClr',ns).set('val','1F4E79')
 theme._blob=ET.tostring(xml,xml_declaration=True,encoding='UTF-8',standalone=True)
 target.save(folder/'target.pptx')
 (folder/'case.json').write_text(json.dumps({'case_id':'synthetic-native-template','constraints':{'slide_count':3},'output_contract':{'case_id':'string','status':'string','artifacts':'list','sources':'list','qa':'object'}}),encoding='utf-8')
 print('Synthetic source and actual target template created; not official benchmark material.')


if __name__=='__main__':main()
