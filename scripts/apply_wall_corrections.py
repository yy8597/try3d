"""Apply explicit user wall corrections to the preserved automatic V2 result."""
from pathlib import Path
import argparse,copy,json
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from refine_recognition import draw_refined,wall_mask

ROOT=Path(__file__).resolve().parents[1]
# Image-pixel edits transcribed from the user's annotated screenshots; not automatic detections.
CORRECTIONS=[
 {'id':'W11','box':[1135,658.0,1387,684.5],'group':'kitchen','reason':'Flatten the raised entry-side patch and extend W11 left along the same plane.'},
 {'id':'W17','box':[694.0,184,719.0,341],'group':'bathroom','reason':'Extend W17 down behind D02 to the upper bathroom partition.'},
 {'id':'W18','remove':True,'group':'bathroom','reason':'Remove the wall explicitly identified as no longer present.'},
 {'id':'W19','box':[879.0,183,905.5,348],'group':'bathroom','reason':'Include the lower inferred section in W19.'},
 {'id':'W05','box':[802,339.0,880,348.0],'group':'bathroom','reason':'Include the light-green extension on the left in W05.'},
 {'id':'W20','box':[879.0,349,905.5,490.5],'group':'bathroom','reason':'Include the full lower wall and corner down to the W09 junction.'},
 {'id':'W23','box':[694.0,349,719.0,391],'axis':'v','add':True,'group':'bathroom','reason':'Add the short wall below D02, aligned with W17.'},
]

def apply_corrections(baseline, corrections=CORRECTIONS, version=3, baseline_ref='output/v2/recognition.json', erase_repair_ids=('R06',)):
    result=copy.deepcopy(baseline);walls={q['id']:q for q in result['walls']};h,w=baseline['image_size'][1],baseline['image_size'][0]
    overridden=np.zeros((h,w),np.uint8);events=[]
    def mask_box(box):
        a,b,c,d=map(lambda v:int(round(v)),box);cv2.rectangle(overridden,(a,b),(c,d),255,-1)
    for change in corrections:
        qid=change['id'];old=copy.deepcopy(walls.get(qid));event={**change,'before':old}
        if old:mask_box(old['box'])
        if change.get('remove'):
            assert qid in walls;del walls[qid]
        else:
            if not change.get('add'):assert old is not None,qid
            box=change['box'];axis=old['axis'] if old else change['axis']
            walls[qid]={**(old or {}),'id':qid,'box':box,'axis':axis,
                        'thickness_px':round(box[3]-box[1] if axis=='h' else box[2]-box[0],2),
                        'status':'user_corrected_image','method':'user_annotated_wall_correction',
                        'provenance':{'source':'2026-12-07 user annotated screenshots','reason':change['reason'],
                                      'metric_dimensions_confirmed':False}}
            mask_box(box)
        if change.get('merged_from') and qid in walls:walls[qid]['merged_from']=change['merged_from']
        event['after']=copy.deepcopy(walls.get(qid));events.append(event)
    # The entire original raised patch is superseded by the flat W11 rectangle.
    for repair_id in erase_repair_ids:
        old_patch=next(q for q in baseline['wall_repairs'] if q['id']==repair_id)
        mask_box(old_patch['box'])
    repairs=[];repair_mask=np.zeros((h,w),np.uint8)
    for q in baseline['wall_repairs']:
        patch=np.zeros((h,w),np.uint8);cv2.fillPoly(patch,[np.array(q['polygon'],np.int32)],255)
        patch[overridden>0]=0
        contours,_=cv2.findContours(patch,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for i,contour in enumerate(contours):
            if cv2.contourArea(contour)<20:continue
            a,b,ww,hh=cv2.boundingRect(contour)
            repairs.append({**q,'id':q['id'] if len(contours)==1 else f"{q['id']}.{i+1}",
                            'box':[a,b,a+ww-1,b+hh-1],'polygon':contour[:,0,:].tolist()})
            cv2.drawContours(repair_mask,[contour],-1,255,-1)
    active_ids={q['id'].split('.')[0] for q in repairs}
    absorbed={q['id'].split('.')[0] for q in baseline['wall_repairs']}-active_ids
    prior_history=copy.deepcopy(baseline.get('manual_correction_history',[]))
    if baseline.get('manual_corrections'):prior_history.append({'version':baseline['version'],'changes':baseline['manual_corrections']})
    result.update({'version':version,'revision_type':'manual_wall_correction','walls':list(walls.values()),'wall_repairs':repairs,
                   'manual_corrections':events,'manual_correction_history':prior_history,
                   'superseded_automatic_repair_ids':sorted(set(baseline.get('superseded_automatic_repair_ids',[]))|absorbed),
                   'removed_wall_ids':sorted(set(baseline.get('removed_wall_ids',[]))|{e['id'] for e in events if e.get('remove')}),
                   'baseline':baseline_ref})
    # Proposals are historical V2 evidence, not active corrected geometry.
    if 'wall_repair_proposals' in result:result['automatic_repair_proposals_v2']=result.pop('wall_repair_proposals')
    union=wall_mask(result['walls'],(h,w))|repair_mask
    return result,union,repair_mask,events

def comparison(before_dir,out,events,before_label='V2 AUTOMATIC',after_label='V3 USER CORRECTIONS'):
    before=Image.open(before_dir/'structure.png').convert('RGB');after=Image.open(out/'structure.png').convert('RGB')
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',22)
    canvas=Image.new('RGB',(before.width*2,before.height+48),(15,19,25));dr=ImageDraw.Draw(canvas)
    dr.text((20,10),before_label,font=font,fill='white');dr.text((before.width+20,10),after_label,font=font,fill='white')
    canvas.paste(before,(0,48));canvas.paste(after,(before.width,48));canvas.save(out/'comparison.png')
    groups=[]
    for group in dict.fromkeys(e['group'] for e in events):
        boxes=[state['box'] for e in events if e['group']==group for state in [e.get('before'),e.get('after')] if state]
        a=min(q[0] for q in boxes)-20;b=min(q[1] for q in boxes)-20;c=max(q[2] for q in boxes)+20;d=max(q[3] for q in boxes)+20
        groups.append((group,(max(0,int(a)),max(95,int(b+95)),min(before.width,int(c)),min(before.height,int(d+95)))))
    strips=[]
    for group,box in groups:
        a=before.crop(box);b=after.crop(box);scale=min(2.2,730/a.width);size=(int(a.width*scale),int(a.height*scale))
        a=a.resize(size);b=b.resize(size);strip=Image.new('RGB',(max(1000,a.width*2+60),a.height+55),(15,19,25));dr=ImageDraw.Draw(strip)
        dr.text((15,10),f'{group.upper()} - {before_label}',font=font,fill='white');dr.text((strip.width//2+15,10),after_label,font=font,fill='white')
        strip.paste(a,(15,50));strip.paste(b,(strip.width//2+15,50));strips.append(strip)
    sheet=Image.new('RGB',(max(q.width for q in strips),sum(q.height for q in strips)+15),(15,19,25));yy=0
    for strip in strips:sheet.paste(strip,(0,yy));yy+=strip.height
    sheet.save(out/'correction-details.png')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--baseline',type=Path,default=ROOT/'output/v2');parser.add_argument('--output',type=Path,default=ROOT/'output/v3-corrected');args=parser.parse_args()
    baseline=json.loads((args.baseline/'recognition.json').read_text());args.output.mkdir(parents=True,exist_ok=True)
    result,union,repairs,events=apply_corrections(baseline)
    (args.output/'recognition.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    (args.output/'wall-corrections.json').write_text(json.dumps(events,ensure_ascii=False,indent=2))
    cv2.imwrite(str(args.output/'wall-union.png'),union);cv2.imwrite(str(args.output/'wall-additions.png'),repairs)
    draw_refined(Path(result['image']),args.output,result,result['wall_repairs'])
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',23)
    for name in ['overlay','structure','dimensions']:
        path=args.output/f'{name}.png';im=Image.open(path).convert('RGB');dr=ImageDraw.Draw(im)
        dr.rectangle((0,0,im.width,42),fill=(15,19,25));dr.text((22,12),'V3 USER WALL CORRECTIONS - IMAGE COORDINATES',font=font,fill='white')
        dr.rectangle((1070,45,im.width,82),fill=(15,19,25))
        im.save(path)
    comparison(args.baseline,args.output,events)
    print(json.dumps({'walls':len(result['walls']),'edits':len(events),'remaining_automatic_repairs':len(result['wall_repairs']),'output':str(args.output)},indent=2))
