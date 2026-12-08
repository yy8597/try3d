"""Reproduce the second set of user-annotated wall edits from preserved V3."""
from pathlib import Path
import json
import cv2
from PIL import Image,ImageDraw,ImageFont
from apply_wall_corrections import ROOT,apply_corrections,comparison
from refine_recognition import draw_refined

CORRECTIONS=[
 {'id':'W07','remove':True,'merge_into':'W08','group':'bedroom','reason':'Merge W07 into W08, retaining the W08 identifier.'},
 {'id':'W08','box':[244,464.5,695,491.0],'merged_from':['W07','W08'],'group':'bedroom','reason':'Merge the bedroom lower wall segments and extend to the marked blue endpoint.'},
 {'id':'W14','box':[303.0,492,329.0,580],'group':'bedroom','reason':'Extend down to the top of the N05 window, following the vertical blue marker.'},
 {'id':'W13','box':[719,773.0,1028,799.5],'group':'dining','reason':'Extend left to the marked blue endpoint, preserving the right endpoint and wall thickness.'},
]

if __name__=='__main__':
    before=ROOT/'output/v3-corrected';out=ROOT/'output/v4-corrected';out.mkdir(parents=True,exist_ok=True)
    baseline=json.loads((before/'recognition.json').read_text())
    result,union,repairs,events=apply_corrections(baseline,CORRECTIONS,version=4,baseline_ref='output/v3-corrected/recognition.json',erase_repair_ids=())
    for name,data in [('recognition',result),('wall-corrections',events)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    cv2.imwrite(str(out/'wall-union.png'),union);cv2.imwrite(str(out/'wall-additions.png'),repairs)
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',23)
    for name in ['overlay','structure','dimensions']:
        path=out/f'{name}.png';im=Image.open(path).convert('RGB');dr=ImageDraw.Draw(im)
        dr.rectangle((0,0,im.width,42),fill=(15,19,25));dr.text((22,12),'V4 USER WALL CORRECTIONS - IMAGE COORDINATES',font=font,fill='white')
        dr.rectangle((1070,45,im.width,82),fill=(15,19,25));im.save(path)
    comparison(before,out,events,before_label='V3 BEFORE',after_label='V4 CORRECTED')
    print(json.dumps({'walls':len(result['walls']),'remaining_automatic_repairs':len(result['wall_repairs']),'output':str(out)},indent=2))
