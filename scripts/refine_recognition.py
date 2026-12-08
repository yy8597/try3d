"""Second-pass geometric and OCR refinement. No manually supplied object coordinates."""
from pathlib import Path
import argparse, copy, json, math, re, subprocess
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from recognize_plan import runs, line_segments, rectangle, render

ROOT=Path(__file__).resolve().parents[1]

def text_regions(mask, roi):
    """Locate oriented exterior dimension labels before asking OCR to read them."""
    h,w=mask.shape;x,y,r,b=roi
    sections=[('top',mask[:max(0,y-10),:],0,0,False),('bottom',mask[min(h,b+12):,:],0,min(h,b+12),False),
              ('left',mask[y:b+1,:max(0,x-15)],0,y,True),('right',mask[y:b+1,min(w,r+15):],min(w,r+15),y,True)]
    regions=[]
    for side,part,ox,oy,rotated in sections:
        ph,pw=part.shape
        work=cv2.rotate(part,cv2.ROTATE_90_CLOCKWISE) if rotated else part
        # Fill small gaps between glyph strokes only for finding text rows.
        active=np.count_nonzero(work,axis=1)>=5
        rows=runs(active)
        merged=[]
        for a,b in rows:
            if merged and a-merged[-1][1]<=3:merged[-1]=(merged[-1][0],b)
            else:merged.append((a,b))
        for a,b in merged:
            if not 8<=b-a<=30:continue
            band=work[a:b]
            columns=runs(np.any(band>0,axis=0));groups=[]
            for c,d in columns:
                if groups and c-groups[-1][1]<6:groups[-1]=(groups[-1][0],d)
                else:groups.append((c,d))
            for c,d in groups:
                if d-c<17 or np.count_nonzero(band[:,c:d])<35:continue
                if rotated:box=[ox+a,oy+ph-d,ox+b,oy+ph-c]
                else:box=[ox+c,oy+a,ox+d,oy+b]
                box=[int(v) for v in box]
                clipped=box[0]<=1 or box[1]<=1 or box[2]>=w-1 or box[3]>=h-1
                regions.append({'box':box,'side':side,'rotation':rotated,'mask':band[:,c:d].copy(),'clipped':clipped})
    return regions

def read_tiles(regions, output, stem, soft=False):
    """Batch OCR isolated labels; associate results with their source image boxes."""
    cols=4;cw=410;ch=140;rows=math.ceil(len(regions)/cols)
    canvas=np.full((max(1,rows)*ch,cols*cw),255,np.uint8)
    for i,q in enumerate(regions):
        ink=255-q['soft_mask' if soft else 'mask'];scale=min(5,(cw-50)/ink.shape[1],(ch-36)/ink.shape[0])
        tile=cv2.resize(ink,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        # A tiny dilation after enlargement strengthens broken CAD glyph strokes.
        if not soft:tile=cv2.erode(tile,np.ones((2,2),np.uint8))
        xx=(i%cols)*cw+25;yy=(i//cols)*ch+20
        q['_tile_transform']=[xx,yy,scale]
        canvas[yy:yy+tile.shape[0],xx:xx+tile.shape[1]]=tile
    path=output/f'{stem}.png';cv2.imwrite(str(path),canvas)
    p=subprocess.run(['swift',str(ROOT/'scripts/ocr.swift'),str(path)],capture_output=True,text=True,check=True)
    raw=json.loads(p.stdout);(output/f'{stem}.json').write_text(json.dumps(raw,indent=2))
    grouped={i:[] for i in range(len(regions))}
    for item in raw:
        x,y,w,h=item['box'];cx=(x+w/2)*canvas.shape[1];cy=(y+h/2)*canvas.shape[0]
        idx=int(cy//ch)*cols+int(cx//cw)
        if idx in grouped:grouped[idx].append((x,item['text'],item['confidence'],item.get('characters',[])))
    for i,q in enumerate(regions):
        texts=sorted(grouped[i]);q['raw_text']=' '.join(t[1] for t in texts);q['ocr_confidence']=min((t[2] for t in texts),default=0)
        xx,yy,scale=q['_tile_transform'];q['character_boxes']=[]
        for t in texts:
            for glyph in t[3]:
                a,b,c,d=glyph['box'];q['character_boxes'].append({'text':glyph['text'],'box':[(a*canvas.shape[1]-xx)/scale,(b*canvas.shape[0]-yy)/scale,((a+c)*canvas.shape[1]-xx)/scale,((b+d)*canvas.shape[0]-yy)/scale]})
    return regions

def refine_dimensions(mask, soft_ink, roi, output, prior):
    regions=text_regions(mask,roi)
    for q in regions:
        a,b,c,d=q['box'];tile=soft_ink[b:d,a:c]
        q['soft_mask']=cv2.rotate(tile,cv2.ROTATE_90_CLOCKWISE) if q['rotation'] else tile
    initial=read_tiles(regions,output,'dimension-tiles-initial')
    split=[];retained=[];events=[]
    for q in initial:
        ink=q['mask'];height,width=ink.shape
        text=q['raw_text'];digits=re.sub(r'\D','',text)
        # Six-digit values in a housing plan are suspect, but never split by numeric value alone.
        # Require a six-glyph-sized region and an image-column valley around its center.
        suspect=not q['clipped'] and width>=52 and width/height>3.2 and (len(digits)>=6 or width/height>3.6)
        if not suspect:retained.append(q);continue
        profile=np.count_nonzero(ink,axis=0)
        middle=width/2
        chars=[g for g in q.get('character_boxes',[]) if g['text'].isdigit()]
        if len(chars)==6 and len(set(round(g['box'][0],1) for g in chars))>=5:
            proposed=(chars[2]['box'][2]+chars[3]['box'][0])/2
            if abs(proposed-middle)<=5:middle=proposed
        choices=range(max(10,int(middle-5)),min(width-10,int(middle+6)))
        cut=min(choices,key=lambda k:profile[k]+.6*abs(k-middle))
        valley=profile[cut]<=max(2,height*.16)
        # A cut passing through visible strokes is not a resolved split.
        if len(digits)==6 and width/height<3.5:valley=False
        if not valley:retained.append(q);continue
        event={'parent_box':q['box'],'parent_raw_text':text,'cut_column':int(cut),'reason':'six_glyph_width_and_low_ink_valley','child_boxes':[]}
        for lo,hi in [(0,cut),(cut,width)]:
            cropped=ink[:,lo:hi];ys,xs=np.where(cropped>0)
            if len(xs)==0:continue
            left,right=int(xs.min())+lo,int(xs.max())+lo+1;top,bottom=int(ys.min()),int(ys.max())+1
            a,b,c,d=q['box']
            box=[a+top,d-right,a+bottom,d-left] if q['rotation'] else [a+left,b+top,a+right,b+bottom]
            child={**q,'box':box,'mask':ink[top:bottom,left:right].copy(),'soft_mask':q['soft_mask'][top:bottom,left:right].copy(),'split_from':q['box'],'split_method':event['reason']}
            split.append(child);event['child_boxes'].append(box)
        events.append(event)
    read_tiles(split,output,'dimension-tiles-split') if split else None
    all_regions=retained+split
    binary_readings={id(q):q['raw_text'] for q in all_regions}
    read_tiles(all_regions,output,'dimension-tiles-soft',soft=True)
    ds=[]
    for q in all_regions:
        raw=q['raw_text'];binary=binary_readings[id(q)];clean=raw.strip(' ,.;:')
        numeric=bool(re.fullmatch(r'\d{2,5}',clean))
        status='unverified' if numeric and not q['clipped'] else 'ambiguous'
        # Use independent original-image readings only when they cover one isolated label.
        readings=[raw.strip(' ,.;:'),binary.strip(' ,.;:')]
        a,b,c,d=q['box']
        for old in prior['dimensions']:
            e,f,g,j=old['box'];inter=max(0,min(c,g)-max(a,e))*max(0,min(d,j)-max(b,f))
            if inter/max(1,(c-a)*(d-b))>.7 and (g-e)*(j-f)<1.8*(c-a)*(d-b):
                readings.extend([old['raw_text'].strip(' ,.;:')]+[v.strip(' ,.;:') for v in old.get('alternative_readings',[])])
        normalized=[]
        for value in readings[:2]:
            stripped=value.strip(' ,.;:•)(')
            if re.fullmatch(r'[0-9IlOo|]{2,5}',stripped):
                normalized.append(stripped.translate(str.maketrans({'I':'1','l':'1','|':'1','O':'0','o':'0'})))
        votes={v:readings.count(v) for v in set(readings) if re.fullmatch(r'\d{2,5}',v)}
        preferred=max(votes,key=votes.get) if votes else clean
        if votes and (votes[preferred]>=2 or not re.fullmatch(r'\d{2,5}',clean)):clean=preferred
        # Prefer a three-glyph reading over a missing-stroke two-digit reading when box width supports it.
        estimated=int(round(q['mask'].shape[1]/max(1,q['mask'].shape[0]*.64)))
        compatible=[v for v in normalized if len(v)==estimated]
        if compatible and len(clean)!=estimated and len(set(compatible))==1:clean=compatible[0]
        numeric=bool(re.fullmatch(r'\d{2,5}',clean))
        if len(set(readings))>1:status='ambiguous'
        if votes and votes[preferred]>=2 and list(votes.values()).count(votes[preferred])==1 and not q['clipped']:
            status='unverified_consensus'
        if q.get('split_from') and not (votes and votes.get(clean,0)>=2):status='ambiguous'
        ds.append({k:v for k,v in q.items() if k not in ['mask','soft_mask','_tile_transform','character_boxes']}|{'raw_text':raw,'binary_raw_text':binary,'readings':readings,'normalized_reading_candidates':normalized,'resolved_text_candidate':clean,'status':status,
                  'value_mm_candidate':int(clean) if numeric else None,'binding':'unassigned','method':'isolated_dimension_tile'})
    ds.sort(key=lambda q:(q['side'],q['box'][1],q['box'][0]))
    for i,q in enumerate(ds):q['id']=f'S{i+1:02}'
    return ds,events

def wall_mask(walls,shape):
    m=np.zeros(shape,np.uint8)
    for q in walls:
        if q.get('polygon'):
            cv2.fillPoly(m,[np.rint(np.array(q['polygon'])).astype(np.int32)],255)
        else:
            a,b,c,d=map(lambda v:int(round(v)),q['box']);cv2.rectangle(m,(a,b),(c,d),255,-1)
    return m

def refine_walls(bgr, baseline):
    hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV);h,w=hsv.shape[:2];x,y,r,b=baseline['building_roi']
    neutral=cv2.inRange(hsv,np.array([0,0,75]),np.array([179,75,255]))
    neutral[:y]=0;neutral[b+1:]=0;neutral[:,:x]=0;neutral[:,r+1:]=0
    # OCR text strokes are not architectural edges, including notes beside furniture.
    text_path=ROOT/'output/ocr-original.json'
    text_boxes=json.loads(text_path.read_text()) if text_path.exists() else []
    text_mask=np.zeros((h,w),np.uint8)
    for q in text_boxes:
        a,bb,c,d=q['box'];aa=int(a*w)-4;yy=int(bb*h)-4;cc=int((a+c)*w)+4;dd=int((bb+d)*h)+4
        cv2.rectangle(text_mask,(max(0,aa),max(0,yy)),(min(w-1,cc),min(h-1,dd)),255,-1)
    neutral[text_mask>0]=0
    red=cv2.inRange(hsv,np.array([0,110,70]),np.array([12,255,255]))|cv2.inRange(hsv,np.array([165,110,70]),np.array([179,255,255]))
    # Close <=3px gaps along a line, without connecting separate parallel sides.
    hs=cv2.morphologyEx(neutral,cv2.MORPH_CLOSE,np.ones((1,4),np.uint8))
    vs=cv2.morphologyEx(neutral,cv2.MORPH_CLOSE,np.ones((4,1),np.uint8))
    segs=line_segments(hs,'h',8)+line_segments(vs,'v',8)
    original=wall_mask(baseline['walls'],(h,w));current=original.copy()
    nearest=cv2.distanceTransform(255-original,cv2.DIST_L2,3)
    dominant=float(np.median([q['thickness_px'] for q in baseline['walls'] if q['thickness_px']>15]))
    opening_mask=np.zeros((h,w),np.uint8)
    for q in baseline['doors']+baseline['windows']:
        a,b,c,d=q['box']
        if q['axis']=='h':b-=dominant;d+=dominant
        else:a-=dominant;c+=dominant
        cv2.rectangle(opening_mask,(max(0,int(a)),max(0,int(b))),(min(w-1,int(c)),min(h-1,int(d))),255,-1)
    proposals=[]
    for s in segs:
        for t in segs:
            if s['axis']!=t['axis']:continue
            thick=t['p']-s['p'];lo=max(s['a'],t['a']);hi=min(s['b'],t['b'])
            if not (6<=thick<=dominant*1.55 and hi-lo>=8):continue
            box=rectangle({**s,'a':lo,'b':hi},t['p']);a,b,c,d=map(lambda v:int(round(v)),box)
            if c<=a or d<=b:continue
            interior=neutral[b+2:d-1,a+2:c-1]
            if interior.size and np.mean(interior>0)>.28:continue
            if np.mean(red[b:d+1,a:c+1]>0)>.12:continue
            if nearest[b:d+1,a:c+1].min()>dominant+4:continue
            if thick<14:
                # Thin partitions need both ends to connect; suppress free-standing radiator rails.
                if s['axis']=='h':ends=[nearest[b:d+1,max(0,a-4):a+5],nearest[b:d+1,c-4:min(w,c+5)]]
                else:ends=[nearest[max(0,b-4):b+5,a:c+1],nearest[d-4:min(h,d+5),a:c+1]]
                if any(e.size==0 or e.min()>dominant+5 for e in ends):continue
            proposal=np.zeros((h,w),np.uint8);cv2.rectangle(proposal,(a,b),(c,d),255,-1)
            proposal[(opening_mask>0)|(text_mask>0)]=0
            added=(proposal>0)&(original==0)
            if np.count_nonzero(added)<30:continue
            proposals.append({'box':box,'method':'short_parallel_edges','edge_length_px':int(hi-lo),'thickness_px':round(thick,1)})
            current|=proposal
    # Repair junctions and collinear gaps only if at least one boundary is visible in the image.
    walls=baseline['walls']
    for i,q in enumerate(walls):
        a,b,c,d=q['box']
        for t in walls[i+1:]:
            e,f,g,j=t['box']
            if q['axis']!=t['axis']:continue
            if q['axis']=='h' and abs(b-f)<3 and abs(d-j)<3:
                start,end=(c,e) if a<e else (g,a);box=[start,min(b,f),end,max(d,j)]
            elif q['axis']=='v' and abs(a-e)<3 and abs(c-g)<3:
                start,end=(d,f) if b<f else (j,b);box=[min(a,e),start,max(c,g),end]
            else:continue
            if not 2<end-start<=dominant*3:continue
            aa,bb,cc,dd=map(lambda v:int(round(v)),box)
            if q['axis']=='h':edges=[neutral[max(0,bb-2):bb+3,aa:cc+1],neutral[dd-2:min(h,dd+3),aa:cc+1]];coverage=max(np.mean(np.any(edge>0,axis=0)) for edge in edges)
            else:edges=[neutral[bb:dd+1,max(0,aa-2):aa+3],neutral[bb:dd+1,cc-2:min(w,cc+3)]];coverage=max(np.mean(np.any(edge>0,axis=1)) for edge in edges)
            if coverage<.85:
                if q['axis']=='h':
                    junction=np.any(original[max(0,bb-int(dominant)):min(h,dd+int(dominant)+1),aa:cc+1]>0,axis=0)
                    image_support=np.any(edges[0]>0,axis=0)|np.any(edges[1]>0,axis=0)
                else:
                    junction=np.any(original[bb:dd+1,max(0,aa-int(dominant)):min(w,cc+int(dominant)+1)]>0,axis=1)
                    image_support=np.any(edges[0]>0,axis=1)|np.any(edges[1]>0,axis=1)
                if coverage<.25 or np.mean(junction|image_support)<.9:continue
                coverage=float(np.mean(junction|image_support))
            proposal=np.zeros((h,w),np.uint8);cv2.rectangle(proposal,(aa,bb),(cc,dd),255,-1);proposal[(opening_mask>0)|(text_mask>0)]=0
            if np.count_nonzero(proposal)<20:continue
            current|=proposal;proposals.append({'box':box,'method':'collinear_gap_with_visible_boundary','edge_coverage':round(float(coverage),3)})
    # At an L/T junction, the inner side ends at the other wall. Recover the corner
    # rectangle from perpendicular strips, requiring visible outer edges.
    for horizontal in [q for q in walls if q['axis']=='h']:
        a,b,c,d=horizontal['box']
        for vertical in [q for q in walls if q['axis']=='v']:
            e,f,g,j=vertical['box']
            gapx=max(a-g,e-c,0);gapy=max(b-j,f-d,0)
            if gapx>3 or gapy>3:continue
            aa,bb,cc,dd=map(lambda v:int(round(v)),[e,b,g,d])
            top=neutral[max(0,bb-2):bb+3,aa:cc+1];bottom=neutral[dd-2:min(h,dd+3),aa:cc+1]
            left=neutral[bb:dd+1,max(0,aa-2):aa+3];right=neutral[bb:dd+1,cc-2:min(w,cc+3)]
            horizontal_support=max(np.mean(np.any(top>0,axis=0)),np.mean(np.any(bottom>0,axis=0)))
            vertical_support=max(np.mean(np.any(left>0,axis=1)),np.mean(np.any(right>0,axis=1)))
            if min(horizontal_support,vertical_support)<.75:continue
            proposal=np.zeros((h,w),np.uint8);cv2.rectangle(proposal,(aa,bb),(cc,dd),255,-1)
            proposal[(opening_mask>0)|(text_mask>0)]=0
            if np.count_nonzero((proposal>0)&(current==0))<20:continue
            current|=proposal;proposals.append({'box':[e,b,g,d],'method':'perpendicular_junction_visible_outer_edges',
                                              'horizontal_edge_coverage':round(float(horizontal_support),3),'vertical_edge_coverage':round(float(vertical_support),3)})
    # Architectural edge lines are barriers. Keep proposed material reachable from
    # known wall interiors without crossing those edges; this preserves stepped corners.
    barrier=cv2.dilate(neutral,np.ones((3,3),np.uint8))
    free=((current>0)&(barrier==0)).astype(np.uint8)
    seeds=(cv2.erode(original,np.ones((5,5),np.uint8))>0)&(free>0)
    n,labels,stats,_=cv2.connectedComponentsWithStats(free)
    accepted=np.zeros((h,w),np.uint8)
    for k in range(1,n):
        component=labels==k
        if np.any(seeds[component]):accepted[component]=255
    accepted=cv2.dilate(accepted,np.ones((3,3),np.uint8))
    current=original|cv2.bitwise_and(accepted,current)
    # Remove isolated additions; keep only repairs attached to the baseline network.
    n,labels,stats,_=cv2.connectedComponentsWithStats(current)
    for k in range(1,n):
        component=labels==k
        if not np.any(original[component]):current[component]=0
    additions=cv2.subtract(current,original)
    # Export repair polygons rather than bounding boxes that could fill unrelated empty areas.
    contours,_=cv2.findContours(additions,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    repairs=[]
    for contour in contours:
        if cv2.contourArea(contour)<20:continue
        xa,ya,ww,hh=cv2.boundingRect(contour)
        repairs.append({'id':f'R{len(repairs)+1:02}','box':[xa,ya,xa+ww-1,ya+hh-1],
                        'polygon':contour[:,0,:].tolist(),'status':'inferred_candidate','method':'image_supported_geometric_repair'})
    return repairs,proposals,additions,current,neutral

def draw_refined(image_path,output,result,repairs):
    render(image_path,output,result)
    color=(180,255,60)
    for name in ['overlay','structure']:
        image=Image.open(output/f'{name}.png').convert('RGBA');layer=Image.new('RGBA',image.size);dr=ImageDraw.Draw(layer)
        for repair in repairs:
            polygon=[(x,y+95) for x,y in repair['polygon']]
            dr.polygon(polygon,fill=(*color,105));dr.line(polygon+[polygon[0]],fill=(*color,255),width=2)
        image=Image.alpha_composite(image,layer);dr=ImageDraw.Draw(image)
        font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',13)
        dr.text((1080,51),f'V2: {len(repairs)} inferred repair patches',fill=color,font=font)
        image.convert('RGB').save(output/f'{name}.png')

    # Display candidate readings alongside preserved raw OCR, including disagreements.
    regions=result['dimensions'];cols=4;cw=380;ch=110
    sheet=Image.new('RGB',(cols*cw,70+math.ceil(len(regions)/cols)*ch),(20,24,30));dr=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',13)
    heading=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',23)
    dr.text((16,15),'V2 DIMENSIONS - raw OCR / candidate (all unverified)',font=heading,fill='white')
    base=Image.open(image_path).convert('RGB')
    for i,q in enumerate(regions):
        x=(i%cols)*cw;y=70+(i//cols)*ch;a,b,c,d=q['box']
        crop=base.crop((max(0,a-3),max(0,b-2),min(base.width,c+3),min(base.height,d+2)))
        if q.get('rotation'):crop=crop.rotate(-90,expand=True)
        crop=crop.resize((crop.width*2,crop.height*2));crop.thumbnail((cw-25,43));sheet.paste(crop,(x+10,y))
        color=(255,175,60) if q['status']=='ambiguous' else (245,95,220)
        raw=q['raw_text'] or '(empty)';candidate=q.get('resolved_text_candidate') or '(empty)'
        dr.text((x+10,y+46),f"{q['id']} raw: {raw} | binary: {q.get('binary_raw_text','')}",font=font,fill=(185,190,200))
        dr.text((x+10,y+67),f"candidate: {candidate} / {q['status']}",font=font,fill=color)
    sheet.save(output/'dimension-review.png')

def comparison(image_path,baseline,refined,out,repairs,split_events):
    fontpath='/System/Library/Fonts/Supplemental/Arial.ttf';font=ImageFont.truetype(fontpath,23);small=ImageFont.truetype(fontpath,16)
    # Whole-plan comparison preserves identical scale and framing.
    old=Image.open(baseline/'overlay.png').convert('RGB');new=Image.open(refined/'overlay.png').convert('RGB')
    canvas=Image.new('RGB',(old.width*2,old.height+55),(16,20,26));dr=ImageDraw.Draw(canvas)
    dr.text((20,13),'V1 - BEFORE',font=font,fill='white');dr.text((old.width+20,13),'V2 - AFTER (lime: inferred wall repairs)',font=font,fill='white')
    canvas.paste(old,(0,55));canvas.paste(new,(old.width,55));canvas.save(out/'comparison.png')
    # Choose detailed views from the largest OCR splits and wall repairs, automatically.
    base=Image.open(image_path).convert('RGB');width,height=base.size
    boxes=[]
    for event in split_events:
        a,b,c,d=event['parent_box'];boxes.append(('DIMENSION SPLIT',[max(0,a-25),max(0,b-18),min(width,c+25),min(height,d+18)]))
    for repair in sorted(repairs,key=lambda q:cv2.contourArea(np.array(q['polygon'],np.int32)),reverse=True)[:5]:
        a,b,c,d=repair['box'];boxes.append(('WALL REPAIR',[max(0,a-45),max(0,b-35),min(width,c+45),min(height,d+35)]))
    rows=math.ceil(len(boxes)/2);cw=760;ch=240
    sheet=Image.new('RGB',(cw*2,60+ch*rows),(16,20,26));dr=ImageDraw.Draw(sheet)
    dr.text((18,16),'DETAIL COMPARISON: V1 left / V2 right in each panel',font=font,fill='white')
    for i,(label,box) in enumerate(boxes):
        col=i%2;row=i//2;x=col*cw;y=60+row*ch
        dr.text((x+12,y+5),label,font=small,fill=(180,255,60))
        a,b,c,d=box;cropbox=(int(a),int(b+95),int(c),int(d+95))
        for j,im in enumerate([old,new]):
            crop=im.crop(cropbox);crop.thumbnail((cw//2-22,ch-45));scale=min((cw//2-22)/crop.width,(ch-45)/crop.height,3)
            crop=crop.resize((int(crop.width*scale),int(crop.height*scale)))
            sheet.paste(crop,(x+j*cw//2+10,y+35))
    sheet.save(out/'comparison-details.png')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('image',type=Path);p.add_argument('--baseline',type=Path,default=ROOT/'output/v1');p.add_argument('--output',type=Path,default=ROOT/'output/v2');args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True);baseline=json.loads((args.baseline/'recognition.json').read_text())
    bgr=cv2.imread(str(args.image));hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV)
    cyan=cv2.inRange(hsv,np.array([70,45,65]),np.array([105,255,255]))
    soft_ink=np.clip((np.minimum(bgr[:,:,0],bgr[:,:,1]).astype(float)-bgr[:,:,2].astype(float))*3,0,255).astype(np.uint8)
    dimensions,splits=refine_dimensions(cyan,soft_ink,baseline['building_roi'],out,baseline)
    repairs,proposals,additions,union,neutral=refine_walls(bgr,baseline)
    refined_result=copy.deepcopy(baseline);refined_result.update({'version':2,'dimensions':dimensions,'dimension_splits':splits,'wall_repairs':repairs,'wall_repair_proposals':proposals})
    refined_result['limitations']+=['Wall repair polygons are inferred candidates, not confirmed wall material.','Split labels remain unverified; no accuracy claim without ground truth.']
    (out/'recognition.json').write_text(json.dumps(refined_result,ensure_ascii=False,indent=2))
    cv2.imwrite(str(out/'wall-additions.png'),additions);cv2.imwrite(str(out/'wall-union.png'),union);cv2.imwrite(str(out/'neutral-mask.png'),neutral)
    draw_refined(args.image,out,refined_result,repairs)
    comparison(args.image,args.baseline,out,out,repairs,splits)
    print(json.dumps({'dimension_regions':len(dimensions),'ambiguous':sum(q['status']=='ambiguous' for q in dimensions),'split_groups':len(splits),'wall_repair_patches':len(repairs),'added_wall_pixels':int(np.count_nonzero(additions))},indent=2))
