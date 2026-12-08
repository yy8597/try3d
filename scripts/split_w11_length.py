"""Partition W11 by a confirmed right-hand length, keeping solid geometry unchanged."""
import copy,json,math,shutil
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from apply_wall_corrections import ROOT
from refine_recognition import wall_mask,draw_refined
from calibrate_dimensions import metric_geometry,font
from confirm_calibration import draw_overlay
import bind_wall_dimensions as binding


def split(baseline,right_mm=2140):
    result=copy.deepcopy(baseline)
    parent=next(w for w in result['walls'] if w['id']=='W11')
    source_wall=copy.deepcopy(parent)
    a,b,c,d=parent['box'];scale=result['calibration']['scales']['x']['mm_per_pixel']
    cut=c-right_mm/scale
    if not a<cut<c:raise ValueError('Confirmed right length does not fit the source wall')
    children=[]
    for i,(qid,lo,hi) in enumerate([('W11-L',a,cut),('W11-R',cut,c)]):
        child=copy.deepcopy(parent)
        child.update(id=qid,box=[lo,b,hi,d],parent_wall_id='W11',segment_index=i,
                     sibling_wall_ids=['W11-R' if i==0 else 'W11-L'],
                     method='user_confirmed_right_length_partition',
                     segment_role='remaining_left' if i==0 else 'confirmed_right_length')
        child['provenance'].update(source='K1 user reply: w11 拆成左右两端，右侧长度 2140，其余算左侧',
              split_x_px=cut,pixel_split_source='confirmed length / V6 estimated scale from current W11 right endpoint',
              pixel_coordinate_confirmed=False)
        if i==1:child.update(length_mm_confirmed=right_mm,length_confirmation_source='K1')
        else:child.update(length_mm_candidate=(cut-a)*scale,length_status='remainder_estimated_from_pixel_scale')
        children.append(child)
    result['walls']=[child for w in result['walls'] for child in (children if w['id']=='W11' else [w])]
    group={'id':'W11','record_type':'continuous_wall_group','active_geometry':False,
           'source_version':11,'source_wall':source_wall,'segment_ids':['W11-L','W11-R'],
           'continuity':'continuous','split_reference':{'type':'confirmed_right_segment_length',
               'right_endpoint_x_px':c,'right_length_mm':right_mm,'scale_mm_per_px':scale,'split_x_px':cut},
           'usage':'Metadata only; count child geometry once. The split is not a physical corner or joint.'}
    result['wall_groups'].append(group)
    result['wall_connections'].append({'id':'J-W11-L-R','relation':'continuous_semantic_partition',
        'wall_group_id':'W11','related_segment_ids':['W11-L','W11-R'],
        'split_x_px':cut,'physical_corner':False,'status':'user_specified'})
    result['superseded_wall_ids']=sorted(set(result.get('superseded_wall_ids',[]))|{'W11'})
    history=copy.deepcopy(result['manual_correction_history'])
    if result.get('manual_corrections'):history.append({'version':11,'changes':copy.deepcopy(result['manual_corrections'])})
    event={'id':'W11','action':'split','before':source_wall,'after_segments':copy.deepcopy(children),
           'reason':'K1 confirmed right 2140mm, remaining length left; keep flat material and original parent.'}
    result.update(version=12,revision_type='W11_confirmed_right_length_partition',
         baseline='output/v11-kitchen-endpoints/recognition.json',manual_corrections=[event],manual_correction_history=history,
         w11_confirmation={'source':'user_conversation','K1':'w11 拆成左右两端，右侧长度 2140，其余算左侧',
                            'K2':'不恢复凸起','right_endpoint_interpretation':'Current W11 segment right end x=1387; not W22 inner face x=1385.'})
    for dim in result['dimensions']:
        if dim['id'] in ('S10','S19'):
            dim['confirmation']={'dimension_id':dim['id'],'status':'user_confirmed_numeric','value_mm':right_mm,
                  'source':'K1 W11 right segment length','endpoint_binding_confirmed':False}
            dim['wall_segment_binding']={'wall_id':'W11-R','status':'user_confirmed_segment_length',
                                        'exact_pixel_coordinates_confirmed':False}
        elif dim['id']=='S74':
            dim['applicability']={'status':'reference_only','use_as_current_wall_constraint':False,
                                 'reason':'K2 no restoration of former stepped structure','source':'K2'}
    cal=result['calibration'];cal['numeric_confirmations']=[copy.deepcopy(q['confirmation']) for q in result['dimensions'] if q.get('confirmation')]
    cal.update(pixel_geometry_revision=12,unchanged_pixel_geometry=True,
               geometry_change='Semantic W11 partition only; material mask unchanged from V11.')
    for entry in cal['dimension_bindings']:
        if entry['dimension_id'] in ('S10','S19'):
            entry['numeric_value_confirmed']=True
            entry['wall_segment_constraint']={'wall_id':'W11-R','length_mm':right_mm,'user_confirmed':True}
        if entry['dimension_id']=='S74':entry['applicability']=next(q['applicability'] for q in result['dimensions'] if q['id']=='S74')
    for issue in cal['issues']:
        if issue['dimension_id'] in ('S10','S19','S74'):
            issue.update(resolved=True,resolution_scope='K1_segment_constraint' if issue['dimension_id']!='S74' else 'K2_reference_only')
    result['metric_geometry_candidate']=metric_geometry(result,cal['scales'])
    result['metric_geometry_candidate'].update(unit_confirmed=True,status='provisional_scale_with_confirmed_W11_R_length')
    result['dimension_associations_history_v11']=copy.deepcopy(result['dimension_associations'])
    assoc=result['dimension_associations'];old_faces={f['id']:f for f in assoc['faces']}
    assoc['faces'],assoc['corners']=binding.material_catalog(result)
    new_faces={f['id']:f for f in assoc['faces']}
    # Rebind old W11 references to the correct active child; preserve all earlier
    # decisions instead of rerunning automatic matching and losing user semantics.
    def remap(selected,point,axis):
        if selected is None:return None
        if selected['object_id']!='W11':
            selected['coplanar_face_refs']=[fid for fid in selected.get('coplanar_face_refs',[]) if fid in new_faces]
            return selected
        owner='W11-L' if selected['anchor_point_px'][0]<cut else 'W11-R'
        candidates=[f for f in assoc['faces'] if f['object_id']==owner and f['axis']==axis
                    and abs(f['coordinate_px']-selected['coordinate_px'])<.01]
        if not candidates:raise ValueError(f'Cannot rebind active W11 reference to {owner}')
        matched=binding.match_endpoint(point,axis,candidates)['selected']
        assert matched is not None
        return {**selected,**matched,'previous_object_id':'W11'}
    for record in assoc['measurements']:
        for index,endpoint in enumerate(record['endpoints']):
            point=record['tick_endpoints_px'][index]
            endpoint['selected']=remap(endpoint['selected'],point,record['axis'])
            endpoint['alternatives']=[remap(q,point,record['axis']) for q in endpoint['alternatives']]
        qid=record['dimension_id']
        if qid in ('S10','S19'):
            record['endpoint_projection_history_v11']=copy.deepcopy(record['endpoints'])
            record.update(status='user_confirmed_segment_length',numeric_confirmed=True,value_mm=right_mm,
                 semantic_interpretation_confirmed=True,review_reasons=[],endpoints=[],
                 current_segment_constraint={'wall_id':'W11-R','wall_group_id':'W11','length_mm':right_mm,
                   'user_confirmed':True,'start_limit_ref':'LIMIT-W11-CUT','end_limit_ref':'LIMIT-W11-RIGHT',
                   'exact_pixel_coordinates_confirmed':False,'interpretation':'Length of the right W11 segment, not necessarily kitchen clear width.'})
            record.pop('issue_id',None);record.pop('focus_confirmation_id',None)
            if 'applicability_candidate' in record:record['applicability_candidate_history_v11']=record.pop('applicability_candidate')
        elif qid=='S74':
            record.update(status='reference_only',applicability={'status':'reference_only','use_as_current_wall_constraint':False,'source':'K2'},
                          reference_geometry_candidates=copy.deepcopy(record['endpoints']),endpoints=[],review_reasons=[])
            record.pop('issue_id',None);record.pop('focus_confirmation_id',None);record.pop('applicability_candidate',None)
    assoc['segment_limits']=[{'id':'LIMIT-W11-CUT','wall_group_id':'W11','coordinate_x_px':cut,
                              'physical_corner':False,'source':'derived_from_confirmed_length_and_estimated_scale'},
                             {'id':'LIMIT-W11-RIGHT','wall_group_id':'W11','coordinate_x_px':c,
                              'physical_corner':False,'source':'current_W11_right_extent'}]
    assoc['segment_constraints']=[copy.deepcopy(r['current_segment_constraint']) for r in assoc['measurements'] if r.get('current_segment_constraint')]
    for question in assoc['focus_confirmation_questions']:
        question.update(status='resolved',user_response=result['w11_confirmation'][question['id']],
                        resolution='W11 right length 2140' if question['id']=='K1' else '700 reference only; no raised geometry')
    assoc['issues']=[q for q in assoc['issues'] if q['measurement_id'] not in ('S10','S19','S74')]
    assoc.update(baseline='output/v11-kitchen-endpoints/recognition.json',geometry_source_label='V12',
                 status='K1_K2_resolved_remaining_coordinate_candidates')
    return result,cut,event


def mark_split(path,cut,header):
    im=Image.open(path).convert('RGB');dr=ImageDraw.Draw(im)
    y1,y2=658+header,684.5+header
    dr.line((cut,y1-7,cut,y2+7),fill='#ffd16f',width=3)
    y=y1-17
    dr.line((cut,y,1387,y),fill='#75d5f6',width=2)
    dr.text((cut+35,y-28),'W11-R = 2140 mm',font=font(17),fill='#75d5f6')
    dr.text((1110,y2+8),'W11-L ≈ 573 mm（估算）',font=font(14),fill='#ffd16f')
    im.save(path)


def export():
    source=ROOT/'output/v11-kitchen-endpoints';out=ROOT/'output/v12-w11-split'
    baseline=json.loads((source/'recognition.json').read_text());result,cut,event=split(baseline)
    out.mkdir(parents=True,exist_ok=True)
    old=cv2.imread(str(source/'wall-union.png'),0);repairs=cv2.imread(str(source/'wall-additions.png'),0)
    union=wall_mask(result['walls'],old.shape)|repairs
    assert np.array_equal(old,union),'Partition changed material'
    assert not any(f['axis']=='x' and abs(f['coordinate_px']-cut)<1e-6 for f in result['dimension_associations']['faces'])
    for old_wall in baseline['walls']:
        if old_wall['id']!='W11':assert old_wall==next(w for w in result['walls'] if w['id']==old_wall['id'])
    for key in ('doors','windows','wall_repairs','sliding_door_references'):
        assert result[key]==baseline[key],key
    for filename in ('wall-union.png','wall-additions.png'):shutil.copy2(source/filename,out/filename)
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    for name in ('structure','overlay','dimensions'):
        p=out/f'{name}.png';im=Image.open(p);dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,90),fill='#101921')
        dr.text((22,14),'V12 W11：右段2140mm，其余归左段；保持平墙',font=font(25),fill='white')
        dr.text((22,54),'W11父墙只保留关系；分界不是新增转角或缝隙。K2不恢复凸起。',font=font(18),fill='#c8dce9');im.save(p)
        if name!='dimensions':mark_split(p,cut,95)
    draw_overlay(out,result)
    p=out/'calibration-overlay.png';im=Image.open(p);dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,130),fill='#101921')
    dr.text((22,14),'V12 W11-R长度已确认2140mm；W11-L为其余段',font=font(25),fill='white')
    dr.text((22,58),'左段约573mm由像素比例估计；保持实体轮廓不变，不恢复旧凸起。',font=font(18),fill='#ffd16f');im.save(p)
    mark_split(p,cut,130)
    binding.COLORS.update(reference_only='#899ba8',confirmed_interpretation='#75d5f6',user_confirmed_segment_length='#75d5f6',historical_endpoint_review='#c7a1ff')
    binding.REASONS['historical_edge_dependency']='依赖旧转角'
    binding.render(out,result,result['dimension_associations'],out)
    p=out/'association-overlay.png';im=Image.open(p);dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,148),fill='#101921')
    dr.text((22,14),'V12 K1已落实：W11左右分段，右段2140mm',font=font(25),fill='white')
    dr.text((22,54),'黄色分界仅为墙段划分；K2已确认不恢复凸起，700仅作参考。',font=font(18),fill='#ffd16f')
    dr.text((22,91),'左段约573mm为当前比例估算；父墙W11不重复计量。剩余T编号为其他关联疑点。',font=font(17),fill='#c8dce9')
    dr.text((22,122),'顶部偏移150px；分段边界不作为暴露墙面或新增转角。',font=font(16),fill='#9fb8cb');im.save(p)
    # Above structure rendering already has 95px markers; newly drawn dimensions are
    # shown once on the current 150px overlay too.
    mark_split(p,cut,150)
    crop=Image.open(out/'calibration-overlay.png').crop((1085,735,1430,865)).resize((1035,390))
    crop.save(out/'w11-split-detail.png')
    for name,data in [('recognition',result),('dimension-associations',result['dimension_associations']),
                      ('calibration',result['calibration']),('wall-corrections',[event]),('K1-K2-confirmations',result['w11_confirmation'])]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    left=next(w for w in result['walls'] if w['id']=='W11-L')
    counts={status:sum(m['status']==status for m in result['dimension_associations']['measurements']) for status in binding.COLORS}
    summary={'version':12,'walls':len(result['walls']),'repairs':len(result['wall_repairs']),
      'wall_groups':len(result['wall_groups']),'split_x_px':cut,'right_mm_confirmed':2140,
      'left_mm_candidate':left['length_mm_candidate'],'material_mask_unchanged':True,
      'status_counts':counts,'confirmed_numeric_regions':sum(bool(d.get('confirmation')) for d in result['dimensions'])}
    (out/'split-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    (out/'review.md').write_text('''# V12 W11分段与K2确认

K1按用户要求：W11按右端起算2140mm拆为W11-R，余下归W11-L。K2不恢复凸起，700仅作旧图参考。

- 当前W11右端为x=1387，按横向比例10.765341826 mm/px倒算，分界x=1188.213929。这里使用墙段自身右端，不将旧图W22内侧x=1385冒充同一端点。
- W11-L范围[1135,658,1188.213929,684.5]，余长约572.87mm是比例估计，未确认成570或其他实测数。
- W11-R范围[1188.213929,658,1387,684.5]，长度2140mm是用户确认值。像素位置仍受比例估计影响。
- W11改为非活动连续父墙组，两子段计量一次。分段不产生物理转角、缝隙或新增实体墙面。
- S10/S19现在绑定W11-R墙段长度，不再作为厨房净宽或旧转角到W22内侧的测量。语义分界保存在segment_limits，暴露墙面目录不增加分界面。
- 700作为reference_only；旧图特征保留追溯，不恢复凸起。

[局部图](w11-split-detail.png) · [完整叠加图](association-overlay.png) · [完整数据](recognition.json) · [拆分摘要](split-summary.json)

```sh
.venv312/bin/python scripts/split_w11_length.py
```

墙体实体掩膜与V11逐像素一致，其他墙体、门窗、补全和移门参考保持不变。原始OCR和历史关联保留。除K1/K2之外的关联疑点继续保留，见[局部裁片](association-review.png)。
''')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':export()
