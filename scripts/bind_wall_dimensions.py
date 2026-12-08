"""Associate dimension evidence to exposed V8 wall faces without changing geometry.

export() preserves source evidence; contours describe exposed material only. A
coordinate projection is a candidate association, never a traced extension line
or user confirmation. Opening envelopes and inferred corner patches are explicit.
"""
from pathlib import Path
import argparse, copy, json, math, shutil
import cv2
import numpy as np
from PIL import Image,ImageDraw
from calibrate_dimensions import ROOT,font
from refine_recognition import wall_mask

COLORS={'clear_candidate':'#52dda5','needs_review':'#ffc35b','unmatched':'#ff6f83'}
REASONS={'ocr_review':'剩余读数疑点','missing_wall_face':'缺少墙边对应','opening_envelope':'仅对应门窗外包边界',
         'inferred_corner_patch':'对应自动补全转角','multiple_face_planes':'附近存在不同墙边平面',
         'large_coordinate_offset':'刻度与墙边偏差较大','cross_band_ticks':'刻度借自平行标注带',
         'component_split_candidate':'330/240 分段端点仍为候选','cropped_total_line':'总长尺寸线被裁切，结构外包范围仅供参考',
         'value_span_conflict':'数值与关联墙边跨度冲突','missing_numeric_value':'缺少有效数值','distant_projection':'投影距离较远，具体墙段需复核'}


def polygon(q):
    if q.get('polygon'):return q['polygon']
    a,b,c,d=q['box'];return [[a,b],[c,b],[c,d],[a,d]]


def material_catalog(result):
    h,w=result['image_size'][1],result['image_size'][0]
    material=wall_mask(result['walls'],(h,w))
    for q in result['wall_repairs']:
        cv2.fillPoly(material,[np.rint(np.array(q['polygon'])).astype(np.int32)],255)
    faces=[];corners=[]
    objects=[('wall',q) for q in result['walls']]+[('repair',q) for q in result['wall_repairs']]
    for kind,q in objects:
        points=polygon(q)
        for i,p in enumerate(points):
            corners.append({'id':f"K-{q['id']}-{i+1:02}",'object_id':q['id'],'source_kind':kind,'point_px':p,
                            'status':'source_geometry_vertex','user_confirmed':False})
        for i,(p,t) in enumerate(zip(points,points[1:]+points[:1])):
            dx,dy=t[0]-p[0],t[1]-p[1]
            if abs(dx)>0.01 and abs(dy)>0.01:continue
            axis='x' if abs(dx)<0.01 else 'y'  # normal coordinate: x for vertical face
            fixed=float(p[0] if axis=='x' else p[1]);lo,hi=sorted([p[1],t[1]] if axis=='x' else [p[0],t[0]])
            if hi-lo<2:continue
            sample=np.linspace(lo+0.25,hi-0.25,max(2,int(math.ceil(hi-lo))))
            flags=[]
            for variable in sample:
                x,y=(fixed,variable) if axis=='x' else (variable,fixed)
                neighbors=[(x-2,y),(x+2,y)] if axis=='x' else [(x,y-2),(x,y+2)]
                occupied=[]
                for xx,yy in neighbors:
                    xx,yy=int(round(xx)),int(round(yy))
                    occupied.append(0<=xx<w and 0<=yy<h and material[yy,xx]>0)
                flags.append(occupied[0]!=occupied[1])
            # Exclude internal seams even when objects touch or overlap.
            runs=[]
            for j,flag in enumerate(flags):
                if flag and (j==0 or not flags[j-1]):start=j
                if flag and (j==len(flags)-1 or not flags[j+1]):runs.append((start,j))
            for n,(start,end) in enumerate(runs):
                aa=lo if start==0 else float(sample[start]);bb=hi if end==len(sample)-1 else float(sample[end])
                if bb-aa<2:continue
                endpoints=[[fixed,aa],[fixed,bb]] if axis=='x' else [[aa,fixed],[bb,fixed]]
                vertices=[c['id'] for c in corners if c['object_id']==q['id'] and
                          any(np.linalg.norm(np.array(c['point_px'])-np.array(e))<1 for e in endpoints)]
                faces.append({'id':f"F-{q['id']}-{i+1:02}-{n+1}",'object_id':q['id'],'source_kind':kind,
                              'axis':axis,'coordinate_px':fixed,'endpoints_px':endpoints,'corner_ids':vertices,
                              'corner_points':[{"id":c['id'],"point_px":c['point_px']} for c in corners if c['id'] in vertices],
                              'role':'exposed_material_face','user_confirmed':False})
    # Opening boxes are not solid wall faces, and must never gain that status by proximity.
    for key in ('windows','doors'):
        for q in result[key]:
            points=polygon(q)
            for i,(p,t) in enumerate(zip(points,points[1:]+points[:1])):
                axis='x' if p[0]==t[0] else 'y'
                faces.append({'id':f"O-{q['id']}-{i+1:02}",'object_id':q['id'],'source_kind':key,
                              'axis':axis,'coordinate_px':p[0] if axis=='x' else p[1],
                              'endpoints_px':[p,t],'corner_ids':[], 'role':'opening_envelope_only','user_confirmed':False})
    return faces,corners


def measurements(result):
    by_id={b['dimension_id']:b for b in result['calibration']['dimension_bindings']}
    unresolved={q['dimension_id'] for q in result['calibration']['issues'] if not q['resolved']}
    bands=result['calibration']['bands'];records=[]
    for d in result['dimensions']:
        b=by_id[d['id']];conf=d.get('confirmation',{})
        values=conf.get('components_mm') or [conf.get('value_mm',d.get('value_mm_candidate'))]
        for component,value in enumerate(values):
            record={'id':d['id']+(f'.{component+1}' if len(values)>1 else ''),'dimension_id':d['id'],
                    'component_index':component if len(values)>1 else None,'side':d['side'],
                    'value_mm':value,'numeric_confirmed':bool(conf),'source_text_box_px':d['box'],
                    'axis':'x' if d['side'] in ('top','bottom') else 'y','review_reasons':[],
                    'user_confirmed':False,'method':'coordinate_projection_to_exposed_face_candidates'}
            if d['id'] in unresolved and not conf:record['review_reasons'].append('ocr_review')
            if value is None:record['review_reasons'].append('missing_numeric_value')
            points=copy.deepcopy(b.get('endpoints_px'))
            if len(values)>1:
                band=next(x for x in bands if x['id']==b['band_id'])
                lo,hi=d['box'][0]-3,d['box'][2]+3
                ticks=[t for t in band['ticks_px'] if lo<=t<=hi]
                points=[[ticks[component],band['line_px']],[ticks[component+1],band['line_px']]] if len(ticks)==3 else None
                record['review_reasons'].append('component_split_candidate')
                record['endpoint_source']='detected_three_ticks_for_confirmed_two_values'
            elif b['status']=='inferred_cross_band':record['review_reasons'].append('cross_band_ticks')
            elif points is None and d['id']!='S21':
                # Recover only directly observed parallel-band brackets, without using the value.
                center=sum(d['box'][i] for i in (0,2))/2 if record['axis']=='x' else sum(d['box'][i] for i in (1,3))/2
                alternatives=[]
                for band in bands:
                    if band['text_side']!=d['side']:continue
                    low=[v for v in band['ticks_px'] if v<center];high=[v for v in band['ticks_px'] if v>center]
                    if low and high:alternatives.append((min(high)-max(low),max(low),min(high),band))
                if alternatives:
                    _,a,c,band=min(alternatives,key=lambda v:v[0]);p=band['line_px']
                    points=[[a,p],[c,p]] if record['axis']=='x' else [[p,a],[p,c]]
                    record['review_reasons'].append('cross_band_ticks')
                    record['endpoint_source']=band['id']
            if d['id']=='S21':
                # No dimension line or ticks are visible; propose overall material extent only.
                extent=[min(q['box'][0] for q in result['walls']),max(q['box'][2] for q in result['walls'])]
                points=[[extent[0],result['image_size'][1]-1],[extent[1],result['image_size'][1]-1]]
                record['review_reasons'].append('cropped_total_line')
                record['endpoint_source']='overall_active_wall_extent_not_observed_ticks'
            record['tick_endpoints_px']=points
            records.append(record)
    return records


def match_endpoint(point,axis,faces):
    component=0 if axis=='x' else 1
    options=[]
    for face in faces:
        if face['axis']!=axis:continue
        error=abs(face['coordinate_px']-point[component])
        if error>6:continue
        # Nearest exposed end toward the outside dimension band. Record the full
        # face so co-planar, disconnected parts are not silently merged into a wall.
        anchor=min(face['endpoints_px'],key=lambda p:abs(p[1-component]-point[1-component]))
        gap=abs(anchor[1-component]-point[1-component])
        penalty={'wall':0,'repair':0.4,'windows':0.8,'doors':1.4}[face['source_kind']]
        options.append({'face_id':face['id'],'object_id':face['object_id'],'source_kind':face['source_kind'],
                        'role':face['role'],'anchor_point_px':anchor,'corner_ids':[c['id'] for c in face.get('corner_points',[]) if np.linalg.norm(np.array(c['point_px'])-np.array(anchor))<1],
                        'coordinate_error_px':round(error,3),'projection_gap_px':round(gap,3),
                        'coordinate_px':face['coordinate_px'],'score':error+gap*.004+penalty})
    options.sort(key=lambda q:q['score'])
    if not options:return {'status':'unmatched','selected':None,'alternatives':[],'reasons':['missing_wall_face']}
    selected=options[0];reasons=[]
    if selected['source_kind'] in ('windows','doors'):reasons.append('opening_envelope')
    if selected['source_kind']=='repair':reasons.append('inferred_corner_patch')
    if selected['projection_gap_px']>350:reasons.append('distant_projection')
    if selected['coordinate_error_px']>3:reasons.append('large_coordinate_offset')
    if any(abs(q['coordinate_px']-selected['coordinate_px'])>3 and q['score']-selected['score']<1.5 for q in options[1:]):
        reasons.append('multiple_face_planes')
    # Only actual face endpoint vertices coincident with this anchor are associated corners.
    selected['anchor_type']='source_polygon_vertex' if selected['corner_ids'] else 'exposed_fragment_end'
    selected['coplanar_face_refs']=[q['face_id'] for q in options if abs(q['coordinate_px']-selected['coordinate_px'])<=3]
    return {'status':'needs_review' if reasons else 'clear_candidate','selected':selected,
            'alternatives':options[1:7],'reasons':reasons,'extension_line_traced':False,'user_confirmed':False}


def associate(result):
    faces,corners=material_catalog(result);records=measurements(result)
    for record in records:
        points=record['tick_endpoints_px']
        record['endpoints']=[match_endpoint(p,record['axis'],faces) for p in points] if points else []
        for endpoint in record['endpoints']:record['review_reasons']+=endpoint['reasons']
        if len(record['endpoints'])!=2:record['review_reasons'].append('missing_wall_face')
        matches=[q['selected'] for q in record['endpoints'] if q['selected']]
        if len(matches)==2:
            span=abs(matches[1]['coordinate_px']-matches[0]['coordinate_px'])
            estimate=span*result['calibration']['scales'][record['axis']]['mm_per_pixel']
            record.update(associated_span_px=round(span,3),associated_span_mm_candidate=round(estimate,2))
            if record['value_mm'] is not None:
                residual=record['value_mm']-estimate
                tolerance=max(4*result['calibration']['scales'][record['axis']]['mm_per_pixel'],record['value_mm']*.02)
                record['residual_mm']=round(residual,2)
                if abs(residual)>tolerance:record['review_reasons'].append('value_span_conflict')
        record['review_reasons']=sorted(set(record['review_reasons']))
        record['status']='unmatched' if 'missing_wall_face' in record['review_reasons'] else 'needs_review' if record['review_reasons'] else 'clear_candidate'
    issues=[]
    for record in records:
        if record['status']=='clear_candidate':continue
        record['issue_id']=f'Q{len(issues)+1:02}'
        issues.append({'id':record['issue_id'],'measurement_id':record['id'],'dimension_id':record['dimension_id'],
                       'status':record['status'],'reasons':record['review_reasons'],'resolved':False})
    return {'baseline':'output/v8-w08-corner/recognition.json','status':'automatic_associations_unconfirmed',
            'method':'exposed_face_coordinate_projection','coordinate_tolerance_px':6,'distant_projection_threshold_px':350,
            'limitations':['Projection does not prove a visible continuous extension line.',
                          'Opening envelopes are not confirmed wall faces.',
                          'Numeric confirmation is independent from face/corner association.',
                          'Co-planar alternatives remain separate objects; no room or geometry edits.'],
            'faces':faces,'corners':corners,'measurements':records,'issues':issues}


def render(out,result,association,baseline_dir):
    base=Image.open(baseline_dir/'structure.png').convert('RGB')
    im=Image.new('RGB',(base.width,base.height-95+150),'#101921');im.paste(base.crop((0,95,base.width,base.height)),(0,150))
    layer=Image.new('RGBA',im.size);dr=ImageDraw.Draw(layer)
    for r in association['measurements']:
        color=COLORS[r['status']];rgb=tuple(bytes.fromhex(color[1:]))
        a,b,c,d=r['source_text_box_px'];dr.rectangle((a-1,b+149,c+1,d+151),outline=(*rgb,220),width=1)
        points=r['tick_endpoints_px']
        if points:
            dr.line([(x,y+150) for x,y in points],fill=(*rgb,210),width=1)
            for p,endpoint in zip(points,r['endpoints']):
                x,y=p;y+=150;dr.ellipse((x-2,y-2,x+2,y+2),fill=(*rgb,255))
                selected=endpoint['selected']
                if selected:
                    xx,yy=selected['anchor_point_px'];yy+=150
                    length=math.hypot(xx-x,yy-y)
                    for distance in np.arange(0,length,12):
                        a0=distance/max(length,1);a1=min(1,(distance+4)/max(length,1))
                        dr.line((x+(xx-x)*a0,y+(yy-y)*a0,x+(xx-x)*a1,y+(yy-y)*a1),fill=(*rgb,80),width=1)
                    dr.ellipse((xx-3,yy-3,xx+3,yy+3),outline=(*rgb,255),width=1)
    im=Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB');dr=ImageDraw.Draw(im)
    dr.text((22,14),'V9 尺寸 → 墙边 / 转角关联候选',font=font(27),fill='white')
    dr.text((22,55),'绿：较明确候选   黄：读数或关联需复核   红：缺少结构对应；圆点为墙边锚点，虚线为投影候选',font=font(18),fill='#d8e3ee')
    dr.text((22,92),'端点匹配未获逐项确认；墙体、数值确认与比例保留 V8。Q 编号见局部核对图和 review.md。',font=font(17),fill='#ffc35b')
    dr.text((22,120),'原图坐标不变；本图顶部增加 150px。总长 S21 仅参考结构外包范围，不代表检出了尺寸线。',font=font(16),fill='#a5b9ca')
    # Display effective confirmed values; source OCR survives in JSON and raw crops.
    for d in result['dimensions']:
        conf=d.get('confirmation')
        if not conf:continue
        a,b,c,e=d['box'];b+=150;e+=150
        text=str(conf['value_mm']) if 'value_mm' in conf else '+'.join(map(str,conf['components_mm']))
        vertical=d['rotation'];width=int(e-b+1) if vertical else int(c-a+1)
        height=int(c-a+1) if vertical else int(e-b+1)
        patch=Image.new('RGB',(width,height),'#101921');pd=ImageDraw.Draw(patch);size=13
        while size>7 and pd.textlength(text,font=font(size))>width:size-=1
        pd.text((0,-2),text,font=font(size),fill='#b4ffd9')
        im.paste(patch.rotate(90,expand=True) if vertical else patch,(int(a),int(b)))
    for r in association['measurements']:
        if 'issue_id' not in r:continue
        a,b,c,d=r['source_text_box_px'];side=r['side']
        if side=='top':x,y=(a+c)/2-10,(1 if b<50 else 106)+150
        elif side=='bottom':x,y=(a+c)/2-10,(806 if b<860 else 908)+150
        elif side=='left':x,y=185,(b+d)/2+145
        else:x,y=1400,(b+d)/2+145
        if r['component_index'] is not None:x+=(-12 if r['component_index']==0 else 12)
        dr.rectangle((x,y,x+28,y+12),fill='#101921');dr.text((x,y),r['issue_id'],font=font(9),fill=COLORS[r['status']])
    im.save(out/'association-overlay.png')
    # Each card shows the original dimension crop and a wall/corner context crop.
    original=Image.open(result['image']).convert('RGB');cols=3;cw,ch=520,300
    review=[r for r in association['measurements'] if 'issue_id' in r]
    sheet=Image.new('RGB',(cw*cols,80+ch*math.ceil(len(review)/cols)),'#101921');dr=ImageDraw.Draw(sheet)
    dr.text((20,15),f"V{result.get('version',9)} 关联疑点：原尺寸裁片、结构锚点和原因",font=font(26),fill='white')
    dr.text((20,50),'所有 Q 项仍为候选；裁片下方列出端点对象，完整坐标和备选墙边见 JSON。',font=font(16),fill='#a5b9ca')
    structure=base.crop((0,95,base.width,base.height))
    for i,r in enumerate(review):
        x=i%cols*cw;y=80+i//cols*ch;color=COLORS[r['status']]
        dr.rectangle((x+5,y+5,x+cw-5,y+ch-5),outline=color,width=1)
        value=str(r['value_mm']) if r['value_mm'] is not None else '缺值'
        dr.text((x+14,y+12),f"{r['issue_id']}  {r['id']}  {value} mm",font=font(19),fill=color)
        a,b,c,d=r['source_text_box_px'];crop=original.crop((max(0,a-8),max(0,b-3),min(original.width,c+8),min(original.height,d+3)))
        if r['axis']=='y':crop=crop.rotate(-90,expand=True)
        crop=crop.resize((crop.width*2,crop.height*2));crop.thumbnail((480,50));sheet.paste(crop,(x+15,y+42))
        matched=[q['selected'] for q in r['endpoints']]
        for j,q in enumerate(matched):
            xx=x+15+j*250
            if q:
                px,py=q['anchor_point_px'];box=(int(px-65),int(py-38),int(px+65),int(py+38))
                context=structure.crop(box).resize((234,105));sheet.paste(context,(xx,y+102))
                pd=ImageDraw.Draw(sheet);cx=xx+(px-box[0])*234/130;cy=y+102+(py-box[1])*105/76
                pd.ellipse((cx-4,cy-4,cx+4,cy+4),outline=color,width=2)
                dr.text((xx,y+211),f"{j+1}: {q['object_id']}  偏差 {q['coordinate_error_px']:.1f}px",font=font(13),fill='#d8e3ee')
            else:dr.text((xx,y+137),f'端点{j+1}：无墙边对应',font=font(16),fill=color)
        reasons='；'.join(REASONS[q] for q in r['review_reasons'])
        chunks=[reasons[k:k+29] for k in range(0,len(reasons),29)]
        for j,line in enumerate(chunks[:3]):dr.text((x+15,y+237+j*17),line,font=font(13),fill=color)
    sheet.save(out/'association-review.png')


def write_review(out,association):
    lines=['# 第九轮尺寸—墙边与转角关联','',
           '基于 V8，单位及墙边到墙边口径已确认。以下均为自动关联候选，用户没有逐项确认墙边或端点。墙体、原始 OCR、已确认数字及比例不变。','',
           '尺寸刻度保持标注轴向坐标，沿垂直方向投影，匹配 6px 内暴露的实体边；内部重叠边和 W08 分段接缝不作为实体墙面。门窗外包框单列，自动补全转角也单列。虚线只表示投影，没有验证完整尺寸延长线。','',
           '## 剩余疑点','','| Q编号 | 尺寸 | 毫米值 | 两端对应对象 | 按墙边跨度 mm | 原因 |','| --- | --- | ---: | --- | ---: | --- |']
    for r in association['measurements']:
        if 'issue_id' not in r:continue
        refs=['未匹配' if not e['selected'] else e['selected']['object_id'] for e in r['endpoints']]
        lines.append(f"| {r['issue_id']} | {r['id']} | {r['value_mm']} | {' → '.join(refs)} | {r.get('associated_span_mm_candidate')} | {'；'.join(REASONS[q] for q in r['review_reasons'])} |")
    lines+=['','## 全部关联候选','','| 尺寸 | 数值 mm | 状态 | 两端墙边 ID |','| --- | ---: | --- | --- |']
    for r in association['measurements']:
        refs=['未匹配' if not e['selected'] else e['selected']['face_id'] for e in r['endpoints']]
        lines.append(f"| {r['id']} | {r['value_mm']} | {r['status']} | {' → '.join(refs)} |")
    lines+=['','## 读取方式与复现','',
            '`dimension_associations.faces` 保存带原对象引用的暴露边；`corners` 保存几何顶点，`measurements[].endpoints` 保存选择、备选、偏差和锚点。自动补全顶点仍为候选，父墙组不生成实体边。',
            '', 'S09、S18 的确认数值分别展开为 .1=330、.2=240。端点来自图像中三个刻度，仍未确认分段关联。S19/S20 可借同侧平行标注带刻度提出关联，但保留跨带疑点。S21 因尺寸线裁切，只提出墙体外包范围参考，不参与重新拟合。',
            '', '已确认数值与已确认几何关联分开；尺寸链算术相符不能解决端点语义。右侧无对应结构的刻度，不补回已删除 W18，也不将家具边当墙体。',
            '', '[关联叠加图](association-overlay.png) · [疑点局部核对图](association-review.png) · [关联数据](dimension-associations.json) · [完整数据](recognition.json)',
            '', '```sh','.venv312/bin/python scripts/bind_wall_dimensions.py','```','']
    (out/'review.md').write_text('\n'.join(lines))


def export(baseline_dir,out):
    baseline=json.loads((baseline_dir/'recognition.json').read_text())
    association=associate(baseline);result=copy.deepcopy(baseline)
    result.update(version=9,revision_type='dimension_wall_face_association_candidates',
                  baseline=str((baseline_dir/'recognition.json').relative_to(ROOT)),dimension_associations=association)
    # No source geometry or numeric evidence is changed by candidate association.
    for key in baseline:
        if key not in ('version','revision_type','baseline'):assert result[key]==baseline[key],key
    out.mkdir(parents=True,exist_ok=True)
    for filename in ('wall-union.png','wall-additions.png','structure.png','calibration-overlay.png','calibration.json','confirmations.json'):
        shutil.copy2(baseline_dir/filename,out/filename)
    render(out,result,association,baseline_dir);write_review(out,association)
    for name,data in [('recognition',result),('dimension-associations',association)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    summary={'version':9,'source_dimensions':len(baseline['dimensions']),'measurement_records':len(association['measurements']),
             'faces':len(association['faces']),'geometry_vertices':len(association['corners']),
             'status_counts':{status:sum(r['status']==status for r in association['measurements']) for status in COLORS},
             'endpoints_matched':sum(e['selected'] is not None for r in association['measurements'] for e in r['endpoints']),
             'endpoint_count':sum(len(r['endpoints']) for r in association['measurements']),
             'pixel_geometry_and_numeric_evidence_unchanged':True}
    (out/'association-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,default=ROOT/'output/v8-w08-corner')
    parser.add_argument('--output',type=Path,default=ROOT/'output/v9-associated')
    args=parser.parse_args();export(args.baseline.resolve(),args.output.resolve())
