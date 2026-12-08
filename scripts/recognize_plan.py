"""Automatic CAD-screenshot recognition experiment; all geometry stays in image pixels."""
from pathlib import Path
import argparse, json, re, subprocess
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

def runs(values):
    a = np.r_[False, values, False].astype(np.int8)
    return list(zip(np.where(np.diff(a)==1)[0], np.where(np.diff(a)==-1)[0]))

def line_segments(mask, axis, minimum=30):
    work = mask if axis == 'h' else mask.T
    opened = cv2.morphologyEx(work, cv2.MORPH_OPEN, np.ones((1,minimum),np.uint8))
    out=[]
    for p,row in enumerate(opened):
        for a,b in runs(row>0):
            if b-a<minimum: continue
            match=next((t for t in reversed(out) if p-t['p']<=4 and abs(t['a']-a)<=4 and abs(t['b']-(b-1))<=4),None)
            if match is not None:
                match['p']=(match['p']+p)/2
            else:
                out.append({'axis':axis,'p':float(p),'a':int(a),'b':int(b-1)})
    return out

def rectangle(s, p2=None):
    p=s['p']; q=p if p2 is None else p2
    return [s['a'],min(p,q),s['b'],max(p,q)] if s['axis']=='h' else [min(p,q),s['a'],max(p,q),s['b']]

def recognize(image_path, output):
    output.mkdir(parents=True,exist_ok=True)
    bgr=cv2.imread(str(image_path)); h,w=bgr.shape[:2]
    hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV)
    # Grey dimension lines are dimmer than architectural white lines in this screenshot.
    white=cv2.inRange(hsv,np.array([0,0,120]),np.array([179,65,255]))
    white[:int(h*.12)]=0; white[int(h*.89):]=0
    white[:,:int(w*.10)]=0; white[:,int(w*.93):]=0
    # Largest connected architectural contour gives the automatic crop, without hand-traced points.
    n,lab,stats,centers=cv2.connectedComponentsWithStats(white)
    valid=[i for i in range(1,n) if stats[i,4]>500 and stats[i,2]>.08*w and stats[i,3]>.12*h]
    if not valid: raise RuntimeError('No connected building outline detected')
    x=min(stats[i,0] for i in valid); y=min(stats[i,1] for i in valid)
    bw=max(stats[i,0]+stats[i,2] for i in valid)-x; bh=max(stats[i,1]+stats[i,3] for i in valid)-y
    roi=[int(x),int(y),int(x+bw-1),int(y+bh-1)]
    white[:y]=0; white[y+bh:]=0; white[:,:x]=0; white[:,x+bw:]=0
    segs=line_segments(white,'h')+line_segments(white,'v')
    walls=[]
    # Pair parallel sides; choose the closest side with enough common extent.
    for s in segs:
        choices=[]
        for t in segs:
            if t['axis']!=s['axis']: continue
            thick=t['p']-s['p']; a=max(s['a'],t['a']); b=min(s['b'],t['b'])
            if 9<=thick<=40 and b-a>=30:
                choices.append((thick,t,a,b))
        for thick,t,a,b in choices:
            if any(ct<thick-2 and ca<=a and cb>=b for ct,_,ca,cb in choices):continue
            mid=int(round((s['p']+t['p'])/2))
            inside=white[mid,a:b] if s['axis']=='h' else white[a:b,mid]
            if np.mean(inside>0)>.3: continue
            ss={**s,'a':a,'b':b}
            walls.append({'box':rectangle(ss,t['p']),'axis':s['axis'],'thickness_px':round(thick,1),
                          'status':'candidate','method':'parallel_white_edges'})
    # Merge collinear duplicates/fragments without spanning large unexplained gaps.
    merged=[]
    for q in sorted(walls,key=lambda q:(q['axis'],q['box'][1] if q['axis']=='h' else q['box'][0],q['box'][0] if q['axis']=='h' else q['box'][1])):
        a,b,c,d=q['box'];found=False
        for t in merged:
            e,f,g,j=t['box']
            if q['axis']!=t['axis']:continue
            same=(abs(b-f)<2 and abs(d-j)<2 and a<=g+5 and c>=e-5) if q['axis']=='h' else (abs(a-e)<2 and abs(c-g)<2 and b<=j+5 and d>=f-5)
            if same:t['box']=[min(a,e),min(b,f),max(c,g),max(d,j)];found=True;break
        if not found:merged.append(q)
    walls=merged
    for i,q in enumerate(walls):q['id']=f'W{i+1:02}'
    # Cyan parallel line bundles inside architectural bounds are window candidates.
    cyan=cv2.inRange(hsv,np.array([70,35,65]),np.array([105,255,255]))
    cyan_roi=cyan.copy(); cyan_roi[:y]=0; cyan_roi[y+bh:]=0; cyan_roi[:,:x]=0; cyan_roi[:,x+bw:]=0
    cs=line_segments(cyan_roi,'h',25)+line_segments(cyan_roi,'v',25)
    windows=[]; used=set()
    for i,s in enumerate(cs):
        if i in used: continue
        group=[(i,s)]+[(j,t) for j,t in enumerate(cs) if j!=i and t['axis']==s['axis'] and abs(t['p']-s['p'])<=32 and min(t['b'],s['b'])-max(t['a'],s['a'])>20]
        if len(group)<2: continue
        ps=[t['p'] for _,t in group]; a=max(t['a'] for _,t in group); b=min(t['b'] for _,t in group)
        if max(ps)-min(ps)<3 or b-a<25: continue
        # Must be close to an architectural white edge, not a free-floating colored symbol.
        box=rectangle({**s,'a':a,'b':b},max(ps)); box=rectangle({**s,'p':min(ps),'a':a,'b':b},max(ps))
        xa,ya,xb,yb=map(int,box)
        near=white[max(0,ya-12):min(h,yb+13),max(0,xa-12):min(w,xb+13)]
        if np.count_nonzero(near)<20: continue
        used.update(j for j,_ in group)
        windows.append({'id':f'N{len(windows)+1:02}','box':box,'axis':s['axis'],'status':'candidate','method':'cyan_parallel_bundle'})
    # Some CAD window symbols are grey rather than cyan: use tightly spaced aligned inner rails.
    neutral=cv2.inRange(hsv,np.array([0,0,32]),np.array([179,65,255]))
    neutral[:y]=0;neutral[y+bh:]=0;neutral[:,:x]=0;neutral[:,x+bw:]=0
    ns=line_segments(neutral,'h',30)+line_segments(neutral,'v',30)
    for s in ns:
        group=[t for t in ns if t['axis']==s['axis'] and abs(t['p']-s['p'])<=30 and abs(t['a']-s['a'])<7 and abs(t['b']-s['b'])<7]
        ps=sorted(t['p'] for t in group)
        if len(ps)<2 or ps[-1]-ps[0]<5 or ps[-1]-ps[0]>28:continue
        if len(ps)==2 and ps[-1]-ps[0]>12:continue
        box=rectangle({**s,'p':ps[0]},ps[-1])
        overlap=next((q for q in windows if q['axis']==s['axis'] and ((s['axis']=='v' and abs((box[0]+box[2]-q['box'][0]-q['box'][2])/2)<20 and min(box[3],q['box'][3])>max(box[1],q['box'][1])) or (s['axis']=='h' and abs((box[1]+box[3]-q['box'][1]-q['box'][3])/2)<20 and min(box[2],q['box'][2])>max(box[0],q['box'][0])))),None)
        if overlap:
            old=overlap['box'];overlap['box']=[min(box[0],old[0]),min(box[1],old[1]),max(box[2],old[2]),max(box[3],old[3])];continue
        windows.append({'box':box,'axis':s['axis'],'status':'candidate','method':'neutral_parallel_rails'})
    merged=[]
    for q in sorted(windows,key=lambda q:(q['axis'],q['box'][0],q['box'][1])):
        a,b,c,d=q['box']; target=None
        for t in merged:
            e,f,g,j=t['box']
            if q['axis']==t['axis'] and ((q['axis']=='v' and abs(a-e)<5 and abs(c-g)<5 and b<=j+15 and d>=f-15) or (q['axis']=='h' and abs(b-f)<5 and abs(d-j)<5 and a<=g+15 and c>=e-15)):
                target=t;break
        if target:target['box']=[min(a,e),min(b,f),max(c,g),max(d,j)]
        else:merged.append(q)
    windows=merged
    for i,q in enumerate(windows):q['id']=f'N{i+1:02}'
    # Bright yellow, elongated door leaves/jambs; furniture labels are dim and compact.
    yellow=cv2.inRange(hsv,np.array([18,90,130]),np.array([40,255,255]))
    yellow[:y]=0; yellow[y+bh:]=0; yellow[:,:x]=0; yellow[:,x+bw:]=0
    ys=line_segments(yellow,'h',25)+line_segments(yellow,'v',25)
    doors=[]
    for s in ys:
        box=rectangle(s); xa,ya,xb,yb=box
        if any(abs((xa+xb-d['box'][0]-d['box'][2])/2)<12 and abs((ya+yb-d['box'][1]-d['box'][3])/2)<12 for d in doors):continue
        doors.append({'id':f'D{len(doors)+1:02}','box':[xa-5,ya-5,xb+5,yb+5], 'axis':s['axis'],
                      'status':'candidate','method':'bright_yellow_elongated_symbol'})
    merged=[]
    for q in doors:
        a,b,c,d=q['box'];target=None
        for t in merged:
            e,f,g,j=t['box']
            if q['axis']==t['axis'] and ((q['axis']=='v' and abs((a+c-e-g)/2)<10 and b<=j+15 and d>=f-15) or (q['axis']=='h' and abs((b+d-f-j)/2)<10 and a<=g+15 and c>=e-15)):
                target=t;break
        if target:target['box']=[min(a,e),min(b,f),max(c,g),max(d,j)]
        else:merged.append(q)
    doors=merged
    for i,q in enumerate(doors):q['id']=f'D{i+1:02}'
    # Remove recognized openings from wall strips along the wall axis.
    clipped=[]
    for wall in walls:
        a,b,c,d=wall['box'];axis=wall['axis'];intervals=[(a,c)] if axis=='h' else [(b,d)]
        center=(b+d)/2 if axis=='h' else (a+c)/2
        thickness=(d-b) if axis=='h' else (c-a)
        for opening in windows+doors:
            if opening['axis']!=axis:continue
            e,f,g,j=opening['box'];ocenter=(f+j)/2 if axis=='h' else (e+g)/2
            if abs(ocenter-center)>thickness/2+10:continue
            low,high=(e,g) if axis=='h' else (f,j)
            remaining=[]
            for start,end in intervals:
                if high<=start or low>=end:remaining.append((start,end));continue
                if low-start>=8:remaining.append((start,low))
                if end-high>=8:remaining.append((high,end))
            intervals=remaining
        for start,end in intervals:
            clipped.append({**wall,'box':[start,b,end,d] if axis=='h' else [a,start,c,end]})
    walls=clipped
    for i,q in enumerate(walls):q['id']=f'W{i+1:02}'
    # OCR on a cyan-only enlarged image removes dimension-line and furniture interference.
    ocr_input=255-cyan
    ocr_input=cv2.resize(ocr_input,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
    ocr_path=output/'ocr-cyan.png'; cv2.imwrite(str(ocr_path),ocr_input)
    proc=subprocess.run(['swift',str(ROOT/'scripts/ocr.swift'),str(ocr_path)],capture_output=True,text=True,check=True)
    raw=json.loads(proc.stdout); (output/'ocr-cyan.json').write_text(json.dumps(raw,indent=2))
    rotated=cv2.rotate(ocr_input,cv2.ROTATE_90_CLOCKWISE)
    rotated_path=output/'ocr-cyan-rotated.png';cv2.imwrite(str(rotated_path),rotated)
    rp=subprocess.run(['swift',str(ROOT/'scripts/ocr.swift'),str(rotated_path)],capture_output=True,text=True,check=True)
    rotated_raw=json.loads(rp.stdout)
    # normalized clockwise inverse: x=y_rot, y=1-x_rot-width_rot.
    for q in rotated_raw:
        rx,ry,rw,rh=q['box']
        if rh<=rw: # upright OCR text in rotated input corresponds to vertical text in original
            raw.append({**q,'box':[ry,1-rx-rw,rh,rw]})
    dimensions=[]
    # Keep original OCR notes (CH/LD) separately; no inferred heights or units.
    original_proc=subprocess.run(['swift',str(ROOT/'scripts/ocr.swift'),str(image_path)],capture_output=True,text=True,check=True)
    original=json.loads(original_proc.stdout)
    (output/'ocr-original.json').write_text(json.dumps(original,indent=2))
    for item in raw:
        text=item['text'].strip()
        if not re.search(r'\d',text):continue
        bx,by,bww,bhh=item['box']; box=[bx*w,by*h,(bx+bww)*w,(by+bhh)*h]
        cx,cy=(box[0]+box[2])/2,(box[1]+box[3])/2
        if x+10<cx<x+bw-10 and y+10<cy<y+bh-10:continue
        clean=text.strip(' ,.;')
        numeric=bool(re.fullmatch(r'\d{2,5}',clean))
        # OCR confidence alone is not calibrated correctness; every value awaits confirmation.
        dimensions.append({'id':f'S{len(dimensions)+1:02}','box':box,'raw_text':text,
                           'value_mm_candidate':int(clean) if numeric else None,
                           'status':'unverified' if numeric else 'ambiguous',
                           'ocr_confidence':item['confidence'],'binding':'unassigned'})
    dedup=[]
    for q in dimensions:
        a,b,c,d=q['box']; target=None
        for t in dedup:
            e,f,g,j=t['box']; inter=max(0,min(c,g)-max(a,e))*max(0,min(d,j)-max(b,f))
            if inter/max(1,min((c-a)*(d-b),(g-e)*(j-f)))>.45:target=t;break
        if target:
            if target['raw_text']!=q['raw_text']:
                target.setdefault('alternative_readings',[]).append(q['raw_text']);target['status']='ambiguous'
        else:dedup.append(q)
    dimensions=dedup
    for q in dimensions:
        a,b,c,d=q['box']
        for o in original:
            ex,ey,ew,eh=o['box'];e,f,g,j=ex*w,ey*h,(ex+ew)*w,(ey+eh)*h
            inter=max(0,min(c,g)-max(a,e))*max(0,min(d,j)-max(b,f))
            if inter/max(1,min((c-a)*(d-b),(g-e)*(j-f)))>.5 and re.fullmatch(r'[0-9 ,.;]+',o['text']) and o['text'].strip(' ,.;')!=q['raw_text'].strip(' ,.;'):
                q.setdefault('alternative_readings',[]).append(o['text']);q['status']='ambiguous'
    for o in original:
        if not re.search(r'\d{2}',o['text']) or re.search(r'(CH|CE|LD|HE)',o['text'],re.I):continue
        bx,by,bww,bhh=o['box'];box=[bx*w,by*h,(bx+bww)*w,(by+bhh)*h]
        a,b,c,d=box;cx=(a+c)/2;cy=(b+d)/2
        if x<cx<x+bw and y<cy<y+bh:continue
        if any(max(0,min(c,t['box'][2])-max(a,t['box'][0]))*max(0,min(d,t['box'][3])-max(b,t['box'][1]))/max(1,(c-a)*(d-b))>.3 for t in dimensions):continue
        clean=o['text'].strip(' ,.;');numeric=bool(re.fullmatch(r'\d{2,5}',clean))
        dimensions.append({'box':box,'raw_text':o['text'],'value_mm_candidate':int(clean) if numeric else None,'status':'unverified' if numeric else 'ambiguous','ocr_confidence':o['confidence'],'binding':'unassigned'})
    for i,q in enumerate(dimensions):q['id']=f'S{i+1:02}'
    notes=[]
    for item in original:
        if re.search(r'(?:CH|CE|LD)',item['text'],re.I):
            bx,by,bww,bhh=item['box']
            notes.append({'box':[bx*w,by*h,(bx+bww)*w,(by+bhh)*h],'raw_text':item['text'],'status':'unverified_note'})
    result={'image':str(image_path),'image_size':[w,h],'building_roi':roi,'walls':walls,'doors':doors,'windows':windows,
            'dimensions':dimensions,'height_notes':notes,
            'limitations':['Image-specific color rules; candidates are not ground truth.',
             'No manual geometry, no verified metric scale, no dimension-to-wall associations.',
             'Window/door category inferred from drawing style; omissions remain possible.']}
    (output/'recognition.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    cv2.imwrite(str(output/'white-mask.png'),white)
    render(image_path,output,result)
    print(json.dumps({'roi':roi,'walls':len(walls),'doors':len(doors),'windows':len(windows),'dimension_regions':len(dimensions),'ambiguous_dimensions':sum(d['status']=='ambiguous' for d in dimensions)},indent=2))

def render(path,output,result):
    base=Image.open(path).convert('RGB'); w,h=base.size
    font_path='/System/Library/Fonts/Supplemental/Arial.ttf'
    font=ImageFont.truetype(font_path,13); titlefont=ImageFont.truetype(font_path,23)
    colors={'walls':(75,245,110),'doors':(255,165,40),'windows':(70,160,255),'dimensions':(245,95,220)}
    for name,keys in [('overlay',['walls','doors','windows','dimensions']),('structure',['walls','doors','windows']),('dimensions',['dimensions'])]:
        im=base.convert('RGBA'); layer=Image.new('RGBA',im.size); dr=ImageDraw.Draw(layer)
        for key in keys:
            for item in result[key]:
                box=item['box']; col=colors[key]
                if key=='dimensions':
                    col=(255,175,60) if item['status']=='ambiguous' else col
                    dr.rectangle(box,outline=(*col,240),width=2)
                else:
                    if key=='walls' and item.get('polygon'):
                        points=[tuple(p) for p in item['polygon']]
                        dr.polygon(points,fill=(*col,60))
                        dr.line(points+[points[0]],fill=(*col,245),width=2)
                    else:
                        dr.rectangle(box,fill=(*col,60),outline=(*col,245),width=2)
        if 'dimensions' in keys:
            for note in result['height_notes']:dr.rectangle(note['box'],outline=(245,95,220,240),width=2)
        im=Image.alpha_composite(im,layer); dr=ImageDraw.Draw(im)
        for key in keys:
            if key=='dimensions':continue
            for item in result[key]:
                a,b,c,d=item['box']; label=item['id']; col=colors[key]
                label_width=int(dr.textlength(label,font=font))+4
                px=max(2,min(w-label_width-2,int((a+c-label_width)/2))); py=max(0,int((b+d)/2)-8)
                dr.rectangle((px-2,py-1,px+label_width,py+16),fill=(10,15,20,245)); dr.text((px,py),label,font=font,fill=col)
        canvas=Image.new('RGB',(w,h+95),(15,19,25)); canvas.paste(im.convert('RGB'),(0,95)); dr=ImageDraw.Draw(canvas)
        dr.text((22,12),'AUTOMATIC FLOOR PLAN RECOGNITION - UNVERIFIED CANDIDATES',font=titlefont,fill='white')
        xpos=22
        for key in keys:
            label=f'{key.upper()} {len(result[key])}'
            dr.rectangle((xpos,52,xpos+14,66),fill=colors[key]);dr.text((xpos+21,51),label,font=font,fill='white');xpos+=185
        if 'dimensions' in keys:dr.text((xpos,51),'AMBER: ambiguous OCR; all values need review',font=font,fill=(255,175,60))
        canvas.save(output/f'{name}.png')
    # Enlarged side-by-side raw OCR crops: readable evidence rather than guessed corrections.
    ds=result['dimensions']; cols=4; cellw=380; cellh=92
    sheet=Image.new('RGB',(cols*cellw,70+((len(ds)+cols-1)//cols)*cellh),(20,24,30));dr=ImageDraw.Draw(sheet)
    dr.text((18,15),'DIMENSION OCR - raw readings, no manual corrections',font=titlefont,fill='white')
    for i,item in enumerate(ds):
        x0=(i%cols)*cellw;y0=70+(i//cols)*cellh
        a,b,c,d=item['box'];crop=base.crop((max(0,a-4),max(0,b-3),min(w,c+4),min(h,d+3)))
        if crop.height>crop.width*1.4:crop=crop.rotate(-90,expand=True)
        crop.thumbnail((cellw-24,42));crop=crop.resize((max(1,min(cellw-24,crop.width*2)),max(1,crop.height*2))) if crop.height<22 else crop
        sheet.paste(crop,(x0+10,y0+3))
        color=(255,175,60) if item['status']=='ambiguous' else (245,95,220)
        dr.text((x0+10,y0+51),f"{item['id']}: {item['raw_text']} [{item['status']}]",font=font,fill=color)
    sheet.save(output/'dimension-review.png')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('image',type=Path);p.add_argument('--output',type=Path,default=ROOT/'output');a=p.parse_args()
    recognize(a.image.resolve(),a.output.resolve())
