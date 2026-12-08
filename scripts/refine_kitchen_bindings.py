"""Explain 2140/700 endpoints using obsolete image edges, without restoring walls."""
from pathlib import Path
import copy,json,math,shutil
import cv2,numpy as np
from PIL import Image,ImageDraw
from calibrate_dimensions import ROOT,font
import bind_wall_dimensions as binding


def detect_old_vertical(image,mask,tick_x,roi):
    """Find a visible neutral vertical run near a tick, independent of its value."""
    hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
    neutral=cv2.inRange(hsv,(0,0,110),(179,90,255))
    a,b,c,d=roi;candidates=[]
    for x in range(max(a,int(tick_x)-3),min(c,int(tick_x)+4)):
        active=neutral[b:d+1,x]>0
        starts=np.flatnonzero(np.diff(np.r_[False,active,False].astype(np.int8))==1)
        ends=np.flatnonzero(np.diff(np.r_[False,active,False].astype(np.int8))==-1)-1
        for start,end in zip(starts,ends):
            if end-start+1<4:continue
            lo,hi=int(start+b),int(end+b)
            support=float(np.mean(mask[lo:hi+1,x]>0))
            candidates.append({'coordinate_px':x,'endpoints_px':[[x,lo],[x,hi]],
                               'visible_run_px':hi-lo+1,'current_material_support_fraction':support,
                               'score':abs(x-tick_x)-min(hi-lo+1,20)*.03})
    if not candidates:raise ValueError('No independent original-image edge found')
    chosen=min(candidates,key=lambda q:q['score']);chosen.pop('score')
    return {**chosen,'status':'historical_image_edge_candidate_not_current_wall',
            'image_threshold':{'min_value':110,'max_saturation':90},'search_roi_px':roi,
            'user_confirmed':False,'use_as_current_wall':False}


def corroborate_duplicates(records):
    """Use same-side, same-interval and same-object repeated confirmed values.

    This is corroboration only. It never creates a user numeric confirmation or
    repairs coordinates. Opposite sides or different targets are not merged.
    """
    evidence=[]
    def owners(record):
        return [e['selected']['object_id'] if e['selected'] else None for e in record['endpoints']]
    for record in records:
        if record['numeric_confirmed'] or record['status']=='reference_only':continue
        sources=[]
        for other in records:
            if not other['numeric_confirmed'] or other['status']=='reference_only':continue
            if record['side']!=other['side'] or record['value_mm']!=other['value_mm']:continue
            if None in owners(record) or owners(record)!=owners(other):continue
            a,b=record.get('tick_endpoints_px'),other.get('tick_endpoints_px')
            if not a or not b:continue
            axis=0 if record['axis']=='x' else 1
            if max(abs(p[axis]-q[axis]) for p,q in zip(a,b))<=4:sources.append(other['id'])
        if sources:
            entry={'measurement_id':record['id'],'confirmed_source_ids':sources,
                   'value_mm':record['value_mm'],'scope':'duplicate_corroboration_not_user_confirmation'}
            record['duplicate_corroboration']=entry;evidence.append(entry)
            record['review_reasons']=[r for r in record['review_reasons'] if r!='ocr_review']
            if record['status']=='needs_review' and not record['review_reasons']:
                record['status']='clear_candidate'
    return evidence


def refine(baseline,image,material):
    result=copy.deepcopy(baseline);assoc=result['dimension_associations']
    result['dimension_associations_history_v10']=copy.deepcopy(assoc)
    assoc['baseline']='output/v10-regional-confirmed/recognition.json'
    assoc['duplicate_corroboration']=corroborate_duplicates(assoc['measurements'])
    records={r['id']:r for r in assoc['measurements']}
    features=[]
    for fid,mid,index in [('OLD-2140','S10',0),('OLD-700','S74',1)]:
        tick=records[mid]['tick_endpoints_px'][index]
        feature=detect_old_vertical(image,material,tick[0],[1128,638,1192,657])
        feature.update(id=fid,measurement_axis='x',flattened_wall_id='W11',
                       interpretation='Original stepped-kitchen edge in area flattened by prior user correction; exact dimension applicability pending.')
        assert feature['current_material_support_fraction']<.2
        features.append(feature)
    assoc['historical_image_features']=features
    for mid,index,fid,question in [('S10',0,'OLD-2140','K1'),('S19',0,'OLD-2140','K1'),('S74',1,'OLD-700','K2')]:
        record=records[mid];feature=next(f for f in features if f['id']==fid)
        record['review_reasons_v10']=copy.deepcopy(record['review_reasons'])
        record.update(status='historical_endpoint_review',issue_id=question,focus_confirmation_id=question,
                      review_reasons=['historical_edge_dependency'],
                      applicability_candidate={'status':'pending_user_decision','use_as_current_wall_constraint':False,
                           'reason':'Missing current endpoint aligns with an original stepped edge removed by flattening.'})
        record['endpoints'][index]['historical_feature_ref']=fid
        record['endpoints'][index]['current_wall_match_confirmed']=False
        record['historical_endpoint_candidate']={'endpoint_index':index,'feature_id':fid,
             'coordinate_error_px':round(abs(feature['coordinate_px']-record['tick_endpoints_px'][index][0]),3)}
        selected=record['endpoints'][1-index]['selected']
        if selected:
            span=abs(selected['coordinate_px']-feature['coordinate_px'])
            record['historical_span_mm_candidate']=round(span*result['calibration']['scales']['x']['mm_per_pixel'],2)
    questions=[
      {'id':'K1','dimension_ids':['S10','S19'],'value_mm':2140,'status':'pending',
       'question':'2140左端是否仍指旧凹凸右端S2？若该结构已取消，2140是否也仅保留旧图参考？',
       'recommendation':'建议作为旧结构参考；右端对应W22靠厨房侧墙边较明确。若仍适用现状，请明确左端是P1门外侧参照还是P2厨房侧参照。',
       'alternatives':[{'id':'S2','x_px':features[0]['coordinate_px'],'meaning':'原凹凸右端，现已拉平，不是当前墙边'},
                       {'id':'P1','x_px':1196.5,'meaning':'原图移门靠外侧灰线，构件性质/有效范围待确认'},
                       {'id':'P2','x_px':1208,'meaning':'厨房侧门框/洞口参照线，非新实体墙'},
                       {'id':'R','x_px':1385,'meaning':'W22靠厨房侧墙边候选'}],
       'image':'focus-2140.png'},
      {'id':'K2','dimension_ids':['S74'],'value_mm':700,'status':'pending',
       'question':'700右端是否是旧凹凸的第一处转角S1？拉平后是否与330/240一样仅供旧图参考？',
       'recommendation':'建议是。左端接近N02右洞口/W06左端，右端原图短竖边已不在当前轮廓中；不要为了700把W11改出凸起。',
       'image':'focus-700.png'}]
    assoc['focus_confirmation_questions']=questions
    active=[]
    for record in assoc['measurements']:
        if record['status'] not in ('needs_review','unmatched','historical_endpoint_review'):continue
        active.append({'id':record['issue_id'],'measurement_id':record['id'],
                       'reasons':record['review_reasons'],'status':record['status'],'resolved':False})
    assoc['issues']=active
    assoc.update(geometry_source_label='V10 unchanged',status='historical_dependencies_identified_applicability_pending')
    result.update(version=11,revision_type='kitchen_endpoint_historical_dependency_audit',
                  baseline='output/v10-regional-confirmed/recognition.json')
    return result


def crop_panel(canvas,source,box,xy,scale,title,marks):
    crop=source.crop(box).resize((round((box[2]-box[0])*scale),round((box[3]-box[1])*scale)))
    d=ImageDraw.Draw(crop)
    for label,(px,py),(ox,oy),color in marks:
        x=(px-box[0])*scale;y=(py-box[1])*scale;xx=x+ox;yy=y+oy
        d.ellipse((x-4,y-4,x+4,y+4),outline=color,width=2);d.line((x,y,xx,yy+10),fill=color,width=1)
        width=d.textlength(label,font=font(17));d.rectangle((xx-3,yy-2,xx+width+4,yy+23),fill='#101921')
        d.text((xx,yy),label,font=font(17),fill=color)
    canvas.paste(crop,xy);dr=ImageDraw.Draw(canvas);dr.text((xy[0],xy[1]-24),title,font=font(16),fill='#b7cbdc')


def focus_figures(out,result):
    raw=Image.open(result['image']).convert('RGB')
    base=Image.open(out/'structure.png').convert('RGB');structure=base.crop((0,95,base.width,base.height))
    features={f['id']:f for f in result['dimension_associations']['historical_image_features']}
    for key in ('2140','700'):
        canvas=Image.new('RGB',(1120,820),'#101921');dr=ImageDraw.Draw(canvas)
        dr.text((22,16),f'K{1 if key=="2140" else 2}：{key} 起止参照核对',font=font(27),fill='white')
        dr.text((22,57),'左：原图   右：当前结构（看绿色轮廓）；白线底图与橙色S仍属旧图。',font=font(19),fill='#ffd180')
        if key=='2140':
            marks=[('S2旧端',(1187,650),(-95,15),'#ffb76b'),('P1',(1196.5,570),(-65,-25),'#76d2fa'),
                   ('P2',(1208,590),(20,15),'#76d2fa'),('R',(1385,600),(-38,-10),'#8befba')]
            crop_panel(canvas,raw,(1105,455,1420,705),(22,125),1.65,'原凹凸、门框与右侧墙面',marks)
            crop_panel(canvas,structure,(1105,455,1420,705),(580,125),1.65,'W11已平整；S2位置不再有转角',marks)
            crop_panel(canvas,raw,(1120,825,1420,910),(22,595),1.5,'两排2140原标注与起止刻度',[])
            dr.text((520,595),'建议：2140先作为旧结构参考。',font=font(21),fill='#ffd180')
            dr.text((520,638),'若仍量现状，请选左端P1或P2；',font=font(19),fill='#c8dce9')
            dr.text((520,676),'两者都不能自动当作新增实体墙。',font=font(19),fill='#c8dce9')
        else:
            marks=[('L洞口侧',(1078,477),(12,-35),'#8befba'),('S1旧端',(1143,655),(-105,-25),'#ffb76b')]
            crop_panel(canvas,raw,(1050,445,1240,690),(22,125),2.25,'左端L与旧凹凸转角S1',marks)
            crop_panel(canvas,structure,(1050,445,1240,690),(600,125),2.25,'当前平墙：没有S1竖向边',marks)
            crop_panel(canvas,raw,(1050,65,1210,105),(22,715),2.5,'700原始尺寸带',[])
            dr.text((520,716),'建议：随已取消的凹凸结构，',font=font(20),fill='#ffd180')
            dr.text((520,751),'700仅保留旧图参考。',font=font(20),fill='#ffd180')
        dr.text((22,790),'仅提出待确认判断；未改变墙体、比例或既有确认数字。',font=font(16),fill='#9fb8cb')
        canvas.save(out/f'focus-{key}.png')


def export():
    source=ROOT/'output/v10-regional-confirmed';out=ROOT/'output/v11-kitchen-endpoints'
    baseline=json.loads((source/'recognition.json').read_text())
    image=cv2.imread(str(Path(baseline['image'])));material=cv2.imread(str(source/'wall-union.png'),0)
    result=refine(baseline,image,material);assoc=result['dimension_associations']
    for key in baseline:
        if key not in ('version','revision_type','baseline','dimension_associations'):
            assert result[key]==baseline[key],key
    out.mkdir(parents=True,exist_ok=True)
    for filename in ('wall-union.png','wall-additions.png','structure.png','calibration-overlay.png','calibration.json','regional-confirmations.json'):
        shutil.copy2(source/filename,out/filename)
    binding.COLORS.update(reference_only='#899ba8',confirmed_interpretation='#75d5f6',historical_endpoint_review='#c7a1ff')
    binding.REASONS['historical_edge_dependency']='端点依赖已拉平的旧转角，现状适用性待确认'
    binding.render(out,result,assoc,out)
    p=out/'association-overlay.png';im=Image.open(p);dr=ImageDraw.Draw(im)
    dr.rectangle((0,0,im.width,148),fill='#101921')
    dr.text((22,14),'V11：2140 / 700 找到旧转角参照，现状适用性待确认',font=font(25),fill='white')
    dr.text((22,55),'紫K1/K2：依赖旧转角   蓝：解释已确认   灰：参考   黄：其他关联需复核',font=font(18),fill='#c8dce9')
    dr.text((22,93),'现状墙体和比例保留V10；原图旧白线不算当前实体，不恢复凸起。',font=font(18),fill='#ffd180')
    dr.text((22,122),'顶部偏移150px；两个问题见focus-2140.png / focus-700.png。',font=font(16),fill='#9fb8cb');im.save(p)
    focus_figures(out,result)
    for name,data in [('recognition',result),('dimension-associations',assoc),('focus-questions',assoc['focus_confirmation_questions'])]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    counts={status:sum(r['status']==status for r in assoc['measurements']) for status in binding.COLORS}
    summary={'version':11,'status_counts':counts,'historical_reference_features':assoc['historical_image_features'],
             'corroborated_duplicate_records':len(assoc['duplicate_corroboration']),
             'focus_questions':2,'current_endpoint_missing_focus_records':3,
             'pixel_geometry_numbers_and_scale_unchanged':True}
    (out/'endpoint-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    lines=['# V11 厨房2140与700端点核对','',
           '原缺失的3条端点记录找到了原图旧凹凸竖边参照；这不等于已匹配到当前墙边。未移动墙体，未恢复凸起，未确认新适用性。','',
           '## K1：2140','','![2140](focus-2140.png)','',
           '右端对应W22靠厨房侧墙边候选x=1385。左端刻度约x=1188，与原凹凸右端短竖边S2（约x=1187）接近；该竖边位于已拉平区域。原图另有P1约x=1196.5、P2约x=1208两条门口参照线，都不能自动当实体墙。','',
           '**请确认：2140是否也仅保留为旧结构参考？建议是。若仍适用于现状，请说明左端取P1还是P2，或其他位置。**','',
           '## K2：700','','![700](focus-700.png)','',
           '左端接近N02右洞口/W06左端x=1078。右端刻度约x=1143，原图在此存在旧凹凸第一处短竖边S1；现状W11平整，没有该竖边。','',
           '**请确认：700是否随原凹凸结构取消约束，仅保留旧图参考？建议是。**','',
           '## 证据与边界','','| 特征 | x像素 | 原图竖边y范围 | 当前材料覆盖比例 |','| --- | ---: | --- | ---: |']
    for f in assoc['historical_image_features']:
        lines.append(f"| {f['id']} | {f['coordinate_px']} | {f['endpoints_px']} | {f['current_material_support_fraction']:.2f} |")
    lines+=['','旧竖边通过原图中性色连续像素检测，坐标选择未使用2140/700数值反推；仍是原图特征解释候选。材料覆盖只辅助证明它不在当前轮廓中，不是独立的建筑语义证明。',
            '', '同侧、相同刻度区间、相同两端对象且数值相同的重复标注，新增与人工确认值的交叉佐证；只移除可佐证的OCR疑点，不生成新的人工确认。','',
            '## 剩余关联','','| 编号 | 尺寸 | 状态 | 原因 |','| --- | --- | --- | --- |']
    for r in assoc['measurements']:
        if r['status'] not in ('needs_review','unmatched','historical_endpoint_review'):continue
        lines.append(f"| {r['issue_id']} | {r['id']} | {r['status']} | {'；'.join(binding.REASONS[q] for q in r['review_reasons'])} |")
    lines+=['','[完整叠加图](association-overlay.png) · [剩余疑点裁片](association-review.png) · [完整数据](recognition.json) · [两个待确认问题](focus-questions.json)',
            '', '```sh','.venv312/bin/python scripts/refine_kitchen_bindings.py','```','']
    (out/'review.md').write_text('\n'.join(lines))
    print(json.dumps({'version':11,'status_counts':counts,'duplicate_corroborations':len(assoc['duplicate_corroboration']),
                       'legacy_features':assoc['historical_image_features']},ensure_ascii=False,indent=2))


if __name__=='__main__':export()
