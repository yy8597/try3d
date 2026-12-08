"""Exact orthogonal cell decomposition for provisional V17 floor regions.

Analysis closures are distinct from active walls. No furniture or parent groups
participate. Areas use continuous source coordinates, not rendered pixel counts.
"""
import copy
import hashlib
import json
from collections import defaultdict,deque
from pathlib import Path
import shutil
import cv2
import numpy as np
from PIL import Image,ImageDraw
from calibrate_dimensions import font

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/'references/rooms/v17-room-hypotheses.json'


def polygon(q):
    if q.get('polygon'):return q['polygon']
    a,b,c,d=q['box'];return [[a,b],[c,b],[c,d],[a,d]]


def inside(points,x,y):
    result=np.zeros(np.broadcast_shapes(x.shape,y.shape),bool)
    for (a,b),(c,d) in zip(points,points[1:]+points[:1]):
        if b==d:continue
        cross=((b>y)!=(d>y)) & (x<(c-a)*(y-b)/(d-b)+a)
        result^=cross
    return result


def gap_closures(objects,tolerance=2):
    gaps=[]
    for i,a in enumerate(objects):
        for b in objects[i+1:]:
            x1,y1,x2,y2=a['box'];u1,v1,u2,v2=b['box']
            for axis in ('x','y'):
                if axis=='x':lo=max(y1,v1);hi=min(y2,v2);scale=min(y2-y1,v2-v1);ends=sorted([(x1,x2),(u1,u2)])
                else:lo=max(x1,u1);hi=min(x2,u2);scale=min(x2-x1,u2-u1);ends=sorted([(y1,y2),(v1,v2)])
                gap=ends[1][0]-ends[0][1]
                if 0<gap<=tolerance and hi-lo>=max(5,scale*.6):
                    box=[ends[0][1],lo,ends[1][0],hi] if axis=='x' else [lo,ends[0][1],hi,ends[1][0]]
                    gaps.append(dict(id=f"GAP-{len(gaps)+1:02}",box=box,related_object_ids=[a['id'],b['id']],
                        gap_px=gap,counts_as_wall=False,status='analysis_only_microgap_seal'))
    return gaps


def rings_for(label,labels,xs,ys):
    edges=set();h,w=labels.shape
    for row,col in np.argwhere(labels==label):
        for neighbor,edge in [((row-1,col),((col,row),(col+1,row))),
                              ((row,col+1),((col+1,row),(col+1,row+1))),
                              ((row+1,col),((col+1,row+1),(col,row+1))),
                              ((row,col-1),((col,row+1),(col,row)))]:
            r,c=neighbor
            if not (0<=r<h and 0<=c<w and labels[r,c]==label):edges.add(edge)
    outgoing=defaultdict(set)
    for a,b in edges:outgoing[a].add(b)
    def direction(a,b):return 0 if b[0]>a[0] else 1 if b[1]>a[1] else 2 if b[0]<a[0] else 3
    rings=[]
    while edges:
        start,nextp=min(edges);path=[start];a,b=start,nextp
        while True:
            edges.remove((a,b));outgoing[a].remove(b);path.append(b)
            if b==start:break
            olddir=direction(a,b);options=outgoing[b]
            if not options:raise ValueError('Open analysis contour')
            nxt=min(options,key=lambda p:{1:0,0:1,3:2,2:3}[(direction(b,p)-olddir)%4])
            a,b=b,nxt
        points=[[float(xs[c]),float(ys[r])] for c,r in path[:-1]]
        simple=[]
        for i,p in enumerate(points):
            prev=points[i-1];nxt=points[(i+1)%len(points)]
            if (prev[0]==p[0]==nxt[0]) or (prev[1]==p[1]==nxt[1]):continue
            simple.append(p)
        simple.append(simple[0]);signed=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(simple,simple[1:]))/2
        rings.append(dict(role='exterior' if signed>0 else 'hole',points_px=simple,signed_area_px2=signed))
    return rings


def partition(baseline,config):
    config=copy.deepcopy(config)
    material=baseline['walls']+baseline['wall_repairs'];windows=baseline['windows']
    gaps=gap_closures(material+windows)
    sources=material+windows+config['closure_exclusions']+gaps
    points=[p for q in sources for p in polygon(q)]+config['outer_envelope']['polygon_px']
    xs={p[0] for p in points};ys={p[1] for p in points}
    for b in config['virtual_boundaries']:
        if b['axis']=='x':xs.add(b['coordinate_px']);ys.update(b['span_px'])
        else:ys.add(b['coordinate_px']);xs.update(b['span_px'])
    xs=np.array(sorted(xs));ys=np.array(sorted(ys));cx=(xs[:-1]+xs[1:])/2;cy=(ys[:-1]+ys[1:])/2
    x,y=np.meshgrid(cx,cy);weights=np.diff(ys)[:,None]*np.diff(xs)[None,:]
    domain=inside(config['outer_envelope']['polygon_px'],x,y)
    categories=np.zeros(x.shape,np.uint8)
    for value,objects in [(1,material),(2,windows),(3,config['closure_exclusions']),(4,gaps)]:
        for q in objects:categories[(categories==0)&inside(polygon(q),x,y)]=value
    free=domain&(categories==0)
    block_right=np.zeros(free.shape,bool);block_down=np.zeros(free.shape,bool)
    for b in config['virtual_boundaries']:
        a,c=b['span_px'];coordinate=b['coordinate_px']
        if b['axis']=='x':
            col=int(np.searchsorted(xs,coordinate))-1
            if 0<=col<free.shape[1]-1:block_right[(cy>a)&(cy<c),col]=True
        else:
            row=int(np.searchsorted(ys,coordinate))-1
            if 0<=row<free.shape[0]-1:block_down[row,(cx>a)&(cx<c)]=True
    labels=np.zeros(free.shape,np.int32);component=0;h,w=free.shape
    for rr,cc in np.argwhere(free):
        if labels[rr,cc]:continue
        component+=1;queue=deque([(rr,cc)]);labels[rr,cc]=component
        while queue:
            row,col=queue.popleft()
            for nr,nc,blocked in [(row,col+1,block_right[row,col]),(row+1,col,block_down[row,col]),
                  (row,col-1,block_right[row,col-1] if col>0 else True),
                  (row-1,col,block_down[row-1,col] if row>0 else True)]:
                if not blocked and 0<=nr<h and 0<=nc<w and free[nr,nc] and labels[nr,nc]==0:
                    labels[nr,nc]=component;queue.append((nr,nc))
    sx=baseline['calibration']['scales']['x']['mm_per_pixel'];sy=baseline['calibration']['scales']['y']['mm_per_pixel'];factor=sx*sy/1e6
    assigned={};rooms=[]
    for spec in config['rooms']:
        px,py=spec['seed_px'];row=np.searchsorted(ys,py,side='right')-1;col=np.searchsorted(xs,px,side='right')-1
        label=int(labels[row,col]);assert label>0,f"Seed not floor: {spec['id']}"
        assert label not in assigned,f"Partition failed: {spec['id']} shares component with {assigned[label]}"
        assigned[label]=spec['id'];rings=rings_for(label,labels,xs,ys)
        area=float(weights[labels==label].sum());assert abs(sum(q['signed_area_px2'] for q in rings)-area)<1e-6
        for ring in rings:ring['points_mm_candidate']=[[round(a*sx,6),round(b*sy,6)] for a,b in ring['points_px']]
        rooms.append({**spec,'status':'candidate_pending_boundary_confirmation','component_label':label,
            'rings':rings,'area_px2':area,'floor_area_m2_candidate':area*factor,
            'area_basis':'inside_face_floor_including_allocated_thresholds_excluding_walls_and_window_envelopes',
            'numeric_area_confirmed':False})
    # Trace each closed ring edge back to walls, windows, virtual lines or analysis closures.
    support_sources=[('wall',q) for q in baseline['walls']]+[('repair',q) for q in baseline['wall_repairs']]+[('window_envelope',q) for q in windows]+[('analysis_closure',q) for q in config['closure_exclusions']]+[('analysis_microgap',q) for q in gaps]
    support_sources.append(('candidate_outer_envelope',dict(id='OUTER',polygon=config['outer_envelope']['polygon_px'])))
    adjacency=[]
    for room in rooms:
        segments=[]
        for ring_index,ring in enumerate(room['rings']):
            for a,b in zip(ring['points_px'],ring['points_px'][1:]):
                axis='x' if a[0]==b[0] else 'y';normal=0 if axis=='x' else 1;variable=1-normal
                fixed=a[normal];lo,hi=sorted([a[variable],b[variable]]);refs=[]
                for kind,obj in support_sources:
                    poly=polygon(obj)
                    for c,d in zip(poly,poly[1:]+poly[:1]):
                        if abs(c[normal]-fixed)>1e-8 or abs(d[normal]-fixed)>1e-8:continue
                        qlo,qhi=sorted([c[variable],d[variable]]);left=max(lo,qlo);right=min(hi,qhi)
                        if right-left<=1e-8:continue
                        ref=dict(source_kind=kind,object_id=obj['id'],overlap_span_px=[left,right]);refs.append(ref)
                        if kind=='wall':
                            center=(obj['box'][normal]+obj['box'][normal+2])/2
                            side=('negative_' if fixed<center else 'positive_')+axis
                            adjacency.append(dict(wall_id=obj['id'],side=side,room_id=room['id'],span_px=[left,right],
                                status='candidate_pending_room_boundary_confirmation'))
                for boundary in config['virtual_boundaries']:
                    if boundary['axis']!=axis or abs(boundary['coordinate_px']-fixed)>1e-8:continue
                    left=max(lo,boundary['span_px'][0]);right=min(hi,boundary['span_px'][1])
                    if right>left:refs.append(dict(source_kind='virtual_partition',object_id=boundary['id'],overlap_span_px=[left,right],review_id=boundary.get('review_id')))
                segments.append(dict(ring_index=ring_index,endpoints_px=[a,b],support_refs=refs,status='candidate_supported' if refs else 'unexplained_boundary_candidate'))
        room['boundary_segments']=segments
    unassigned=[dict(component_label=k,area_px2=float(weights[labels==k].sum()),
                     floor_area_m2_candidate=float(weights[labels==k].sum())*factor,
                     status='unassigned_floor_fragment',rings=rings_for(k,labels,xs,ys)) for k in range(1,component+1) if k not in assigned]
    ledger={name:float(weights[domain&(categories==v)].sum())*factor for v,name in [(1,'active_wall_and_repair_footprint_m2'),
      (2,'window_envelope_nonfloor_m2'),(3,'explicit_closure_exclusion_m2'),(4,'microgap_exclusion_m2')]}
    ledger.update(envelope_area_m2_candidate=float(weights[domain].sum())*factor,
        assigned_floor_area_m2_candidate=sum(q['floor_area_m2_candidate'] for q in rooms),
        unassigned_floor_area_m2_candidate=sum(q['floor_area_m2_candidate'] for q in unassigned))
    assert abs(ledger['envelope_area_m2_candidate']-sum(v for k,v in ledger.items() if k!='envelope_area_m2_candidate'))<1e-8
    model=dict(status='provisional_not_surveyed',source_version=16,method='exact_axis_aligned_cell_decomposition_and_connected_components',
      scale_mm_per_px=dict(x=sx,y=sy),area_scale_m2_per_px2=factor,assumptions=config,
      microgap_closures=gaps,wall_room_adjacency_candidate=adjacency,rooms=rooms,unassigned_fragments=unassigned,area_ledger=ledger,
      threshold_policy='zero_area_virtual_lines_partition_floor; no door boxes subtracted; hypothetical midpoint split pending confirmation',
      material_rule='active walls and remaining repair polygons counted once; parent groups ignored; furniture ignored; window envelopes excluded as aperture boundary assumptions, not converted to walls',
      limitations=['All boundaries and scales remain provisional; not legal building area or purchase quantity.',
                  'Fixtures/cabinets are not solid structure; their footprints remain floor.',
                  'Sensitivity scenarios quantify only selected boundary changes, not a statistical uncertainty interval.'])
    return model,dict(xs=xs,ys=ys,labels=labels,categories=categories,domain=domain,component_rooms=assigned)


def draw_plan(baseline,model,grid):
    original=Image.open(baseline['image']).convert('RGBA');layer=Image.new('RGBA',original.size);dr=ImageDraw.Draw(layer)
    xs,ys,labels=grid['xs'],grid['ys'],grid['labels']
    for room in model['rooms']:
        color=room['color'];rgb=tuple(int(color[i:i+2],16) for i in (1,3,5))
        for row,col in np.argwhere(labels==room['component_label']):
            dr.rectangle((xs[col],ys[row],xs[col+1],ys[row+1]),fill=(*rgb,65))
        for ring in room['rings']:dr.line([tuple(p) for p in ring['points_px']],fill=(*rgb,255),width=2)
    im=Image.alpha_composite(original,layer).convert('RGB');dr=ImageDraw.Draw(im)
    for q in model['assumptions']['closure_exclusions']:
        a,b,c,d=q['box'];dr.rectangle((a,b,c,d),outline='#ff647c',width=2)
    for boundary in model['assumptions']['virtual_boundaries']:
        a,b=boundary['span_px'];c=boundary['coordinate_px']
        for lo in np.arange(a,b,9):
            hi=min(lo+5,b);line=(c,lo,c,hi) if boundary['axis']=='x' else (lo,c,hi,c)
            dr.line(line,fill='white',width=3)
    for room in model['rooms']:
        x,y=room['label_px'];lines=[room['id'].replace('ROOM-','R')+' '+room['name'],f"≈{room['floor_area_m2_candidate']:.2f} m2"]
        for j,text in enumerate(lines):
            width=dr.textlength(text,font=font(17));xx=x-width/2;yy=y+j*24
            box=dr.textbbox((xx,yy),text,font=font(17));dr.rectangle((box[0]-4,box[1]-3,box[2]+4,box[3]+3),fill='#101921')
            dr.text((xx,yy),text,font=font(17),fill=room['color'])
    result=Image.new('RGB',(im.width,im.height+140),'#101921');result.paste(im,(0,140));dr=ImageDraw.Draw(result)
    dr.text((22,12),'V17 房间分区与地面面积候选：边界待确认',font=font(25),fill='white')
    dr.text((22,52),'白虚线＝虚拟分区；红框＝仅分析封口；实体墙沿用V16，家具不扣面积。',font=font(18),fill='#c8dce9')
    total=model['area_ledger']['assigned_floor_area_m2_candidate'];dr.text((22,88),f'六区域合计约{total:.2f}平方米；按内侧地面口径，非建筑面积。原图坐标需减去顶部140px。',font=font(18),fill='#ffd16f')
    return result


def export():
    source=ROOT/'output/v16-length-confirmed';out=ROOT/'output/v17-floor-regions';out.mkdir(exist_ok=True)
    path=source/'recognition.json';digest=hashlib.sha256(path.read_bytes()).hexdigest()
    baseline=json.loads(path.read_text());config=json.loads(CONFIG.read_text());model,grid=partition(baseline,config)
    sensitivities=[]
    for question in config['reviews']:
        alt=question['alternative'];alternate=copy.deepcopy(config)
        if 'merge_room_ids' in alt:
            by={r['id']:r for r in model['rooms']};area=sum(by[k]['floor_area_m2_candidate'] for k in alt['merge_room_ids'])
            sensitivities.append(dict(review_id=question['id'],alternative=question['alternative_label'],merged_area_m2_candidate=area,total_area_change_m2=0))
            continue
        if 'omit_closure_id' in alt:alternate['closure_exclusions']=[q for q in alternate['closure_exclusions'] if q['id']!=alt['omit_closure_id']]
        else:
            next(b for b in alternate['virtual_boundaries'] if b['id']==alt['boundary_id'])['coordinate_px']=alt['coordinate_px']
        revised,_=partition(baseline,alternate)
        sensitivities.append(dict(review_id=question['id'],alternative=question['alternative_label'],
            room_area_changes_m2={a['id']:b['floor_area_m2_candidate']-a['floor_area_m2_candidate'] for a,b in zip(model['rooms'],revised['rooms'])},
            total_area_change_m2=revised['area_ledger']['assigned_floor_area_m2_candidate']-model['area_ledger']['assigned_floor_area_m2_candidate']))
    model['boundary_sensitivity_scenarios']=sensitivities
    result=copy.deepcopy(baseline);result.update(version=17,baseline='output/v16-length-confirmed/recognition.json',
        revision_type='candidate_room_partition_and_floor_area_only',floor_plan_candidate=model)
    for k,v in baseline.items():
        if k not in ('version','baseline','revision_type'):assert result[k]==v
    shutil.copy2(source/'wall-union.png',out/'wall-union.png');shutil.copy2(source/'wall-additions.png',out/'wall-additions.png')
    plan=draw_plan(baseline,model,grid);plan.save(out/'room-overlay.png')
    fragment_im=Image.open(baseline['image']).convert('RGB');fd=ImageDraw.Draw(fragment_im)
    for i,fragment in enumerate(model['unassigned_fragments'],1):
        points=[p for ring in fragment['rings'] for p in ring['points_px']]
        a=min(p[0] for p in points);b=min(p[1] for p in points);c=max(p[0] for p in points);d=max(p[1] for p in points)
        fd.rectangle((a-3,b-3,c+3,d+3),outline='#ff647c',width=2)
        fd.text((a-8,b-22),str(i),font=font(15),fill='#ff647c')
        fragment['review_index']=i
    fragment_im.save(out/'topology-fragments.png')
    original=Image.open(baseline['image']).convert('RGB');annotated=plan.crop((0,140,1574,1079))
    for question in config['reviews']:
        box=question['roi'];tiles=[]
        for im in [original,annotated]:
            tile=im.crop(box);factor=min(530/tile.width,650/tile.height);tile=tile.resize((round(tile.width*factor),round(tile.height*factor)));tiles.append(tile)
        sheet=Image.new('RGB',(1120,max(t.height for t in tiles)+90),'#101921');dr=ImageDraw.Draw(sheet)
        dr.text((18,10),question['id']+' '+question['title'],font=font(24),fill='white')
        dr.text((18,47),'原图',font=font(17),fill='#c8dce9');dr.text((575,47),'候选闭合与分区（非新增实体墙）',font=font(17),fill='#ffd16f')
        sheet.paste(tiles[0],(18,80));sheet.paste(tiles[1],(575,80));sheet.save(out/f"{question['id']}-boundary.png")
    result['floor_plan_candidate']['input_provenance']=dict(source_sha256=digest,hypotheses_file=str(CONFIG.relative_to(ROOT)),hypotheses_sha256=hashlib.sha256(CONFIG.read_bytes()).hexdigest())
    for name,data in [('recognition',result),('floor-regions',model),('boundary-review',config['reviews'])]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    # Closed polygon rings are also available as a coordinate-explicit GeoJSON-style artifact.
    features=[]
    for room in model['rooms']:
        rings=room['rings'];exteriors=[r for r in rings if r['role']=='exterior'];assert len(exteriors)==1
        features.append(dict(type='Feature',properties={k:room[k] for k in ('id','name','status','floor_area_m2_candidate')},
            geometry=dict(type='Polygon',coordinates=[exteriors[0]['points_mm_candidate']]+[r['points_mm_candidate'] for r in rings if r['role']=='hole'])))
    (out/'room-polygons-mm.json').write_text(json.dumps(dict(type='FeatureCollection',coordinate_system='local_image_top_left_mm_y_down_not_geographic',features=features),ensure_ascii=False,indent=2))
    lines=['# V17 房间内轮廓与地面面积候选','',
      'V16实体墙、尺寸、门窗及此前确认逐字段保留。新增6个候选区域、5组边界问题。以下面积不是实测或建筑面积，均依赖当前比例与待确认封口。家具、洗手台、洗衣机不作为墙体扣除。','',
      '![分区总图](room-overlay.png)','','| 区域 | 候选地面面积 m² | 依赖确认 |','| --- | ---: | --- |']
    for room in model['rooms']:lines.append(f"| {room['id']} {room['name']} | {room['floor_area_m2_candidate']:.2f} | {', '.join(room['review_ids'])} |")
    ledger=model['area_ledger'];lines+=['',f"六区合计约 **{ledger['assigned_floor_area_m2_candidate']:.2f}m²**；未归属碎片共{len(model['unassigned_fragments'])}处、{ledger['unassigned_floor_area_m2_candidate']:.4f}m²，单独保留，不藏入房间面积。",'',
      '白虚线只划分地面，无实体面积；红框只在分析中封口，不写回活动墙。窗外包带不计地面，代表采用窗内侧计量假设，不代表窗被变为实体墙。门槛默认按虚拟线分配，未扣整个门符号框。','', '## 需要逐项确认','']
    by={q['review_id']:q for q in sensitivities}
    names={r['id']:r['name'] for r in model['rooms']}
    for q in config['reviews']:
        lines += [f"### {q['id']} {q['title']}",'',f"![{q['id']}]({q['id']}-boundary.png)",'',q['recommendation'],'', '替代口径：'+q['alternative_label']+'。']
        scenario=by[q['id']]
        if 'merged_area_m2_candidate' in scenario:lines += [f"合并后约{scenario['merged_area_m2_candidate']:.2f}m²，合计不变。",'']
        else:
            effects=[f"{names[k]} {v:+.3f}m²" for k,v in scenario['room_area_changes_m2'].items() if abs(v)>.00001]
            lines += ['面积变化：'+'；'.join(effects)+f"；总面积变化{scenario['total_area_change_m2']:+.3f}m²。",'']
    lines+=['## 未归属墙角碎片','','![碎片位置](topology-fragments.png)','','| 编号 | 范围px | 候选面积m² |','| --- | --- | ---: |']
    for fragment in model['unassigned_fragments']:
        points=[p for ring in fragment['rings'] for p in ring['points_px']]
        bbox=[min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]
        lines.append(f"| {fragment['review_index']} | {bbox} | {fragment['floor_area_m2_candidate']:.5f} |")
    lines+=['', '这些碎片位于既有转角补全的细小外缘，暂不归入任何房间；不以外包框直接补满，后续可单独做端点吸附核对。','', '## 计算与数据口径','',
      '- 从活动墙、补全多边形、窗内侧假设和独立候选封口构造正交坐标单元；虚拟边界阻断连通关系，通过区域种子提取六个连通区域。不是用家具轮廓手描房间。',
      '- 对浮点像素坐标精确分格、求闭合外环/孔环，面积为坐标多边形面积乘横纵比例乘积；不使用画线宽度或像素掩膜数量算面积。',
      f"- 自动分析封合≤2px的小缺口共{len(model['microgap_closures'])}处；明示封口3处，见floor-regions.json。所有封口仅作候选分析，不修改墙体。",
      '- W14只占实际墙体位置，卧室轮廓不因另一侧的W14扣长；W08/W11非活动父组不参与占地。W24计实体，SD01只保留符号参考。',
      '- D01/D03门符号是候选；未把其框当真实净洞口。D02与W17现状墙矛盾，不自动切出门。未凭旧700或330/240恢复凸起。',
      '- 各备选口径的面积变化是敏感性对照，不是误差置信区间；比例误差和所有端点不确定性尚未量化。','',
      '[完整数据](recognition.json) · [区域与面积明细](floor-regions.json) · [毫米闭合轮廓](room-polygons-mm.json)','',
      '复现：`.venv312/bin/python scripts/partition_floor_regions.py`。结构掩膜与V16字节一致，旧识别字段保持；检查闭环面积、区域无重叠、种子唯一归属及面积收支守恒。']
    (out/'review.md').write_text('\n'.join(lines)+'\n')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    print(json.dumps(dict(rooms=[dict(id=q['id'],name=q['name'],m2=q['floor_area_m2_candidate']) for q in model['rooms']],
        ledger=ledger,unassigned_fragments=len(model['unassigned_fragments']),microgap_closures=len(model['microgap_closures'])),ensure_ascii=False,indent=2))


if __name__=='__main__':export()
