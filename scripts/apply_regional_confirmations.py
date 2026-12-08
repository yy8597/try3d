"""Apply regional user decisions to V9, add E1 wall and re-evaluate associations."""
import copy,json,shutil
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from apply_wall_corrections import ROOT,apply_corrections,comparison
from refine_recognition import draw_refined
from calibrate_dimensions import metric_geometry,dimension_chains,font
from confirm_calibration import draw_overlay
import bind_wall_dimensions as binding


def apply(baseline,evidence):
    addition=evidence['wall_addition']
    changes=[{'id':addition['id'],'box':addition['box_px'],'axis':'v','add':True,'group':'E1',
              'reason':'User confirmed E1 is a solid wall with sliding-door space to its left.'}]
    result,union,repair_mask,events=apply_corrections(baseline,changes,version=10,
                       baseline_ref='output/v9-associated/recognition.json',erase_repair_ids=())
    result['revision_type']='regional_confirmations_and_E1_wall'
    wall=next(q for q in result['walls'] if q['id']=='W24')
    wall['provenance'].update(source='regional review E1 user confirmation',
                             pixel_coordinates_source=addition['coordinates_source'],
                             solid_wall_semantic_confirmed=True)
    events[0]['after']=copy.deepcopy(wall)
    for q in result['wall_repairs']:
        if q['id'] in ('R01','R02'):
            q.update(wall_material_confirmed=True,semantic_confirmation_source='regional review E2',
                     pixel_coordinates_confirmed=False)
    result['regional_confirmation_evidence']=evidence
    result['sliding_door_references']=[{'id':'SD01','adjacent_wall_id':'W24','side':'negative_x',
        'type':'sliding_door_space','semantic_confirmed':True,'source':'regional review E1',
        'symbol_box_px_candidate':[685,629,692,759],'opening_width_mm':None,'clearance_polygon':None,
        'counts_as_wall':False,'geometry_status':'symbol_location_only_opening_and_clearance_extents_pending'}]
    scalar=evidence['new_scalar_confirmations_mm']
    for d in result['dimensions']:
        if d['id'] in scalar:
            d['confirmation']={'dimension_id':d['id'],'status':'user_confirmed_numeric',
                'value_mm':scalar[d['id']],'source':'references/calibration/regional-confirmations.json',
                'endpoint_binding_confirmed':False}
        if d['id'] in evidence['non_constraint_dimensions']:
            d['applicability']={'status':'reference_only','use_as_current_wall_constraint':False,
                'reason':evidence['non_constraint_dimensions'][d['id']],
                'source':'references/calibration/regional-confirmations.json'}
    cal=result['calibration']
    cal['numeric_confirmations']=[copy.deepcopy(d['confirmation']) for d in result['dimensions'] if d.get('confirmation')]
    cal['regional_confirmation_source']='references/calibration/regional-confirmations.json'
    cal.update(unchanged_pixel_geometry=False,pixel_geometry_revision=10,
               geometry_change='Added W24 solid wall. Sliding-door symbol reference is excluded from material.')
    dims={d['id']:d for d in result['dimensions']}
    for b in cal['dimension_bindings']:
        d=dims[b['dimension_id']]
        if d.get('confirmation'):
            b['numeric_value_confirmed']=True;b['numeric_confirmation']=copy.deepcopy(d['confirmation'])
        if d.get('applicability'):b['applicability']=copy.deepcopy(d['applicability'])
    cal['issues_before_regional_confirmation']=copy.deepcopy(cal['issues'])
    for issue in cal['issues']:
        d=dims[issue['dimension_id']]
        if d.get('applicability'):
            issue.update(resolved=True,resolution_scope='not_a_current_wall_constraint',applicability=d['applicability'])
        elif d['id'] in scalar:
            remaining=[reason for reason in issue['reasons'] if reason not in ('ocr_ambiguous','missing_numeric_value')]
            issue.update(reasons=remaining,resolved=not remaining,resolution_scope='numeric_only',numeric_confirmation=d['confirmation'])
    chain_input=copy.deepcopy(result['dimensions'])
    for d in chain_input:
        conf=d.get('confirmation',{})
        if 'value_mm' in conf:d['value_mm_candidate']=conf['value_mm']
        if 'components_mm' in conf:d['value_mm_candidate']=sum(conf['components_mm'])
    cal['chain_checks']=dimension_chains(chain_input)
    for chain in cal['chain_checks']:
        chain['non_constraint_dimension_ids']=[qid for qid in chain['dimension_ids'] if qid in evidence['non_constraint_dimensions']]
        chain['use_as_current_geometry_constraint']=False
        chain['note']='Arithmetic reference only; the chain may include removed/flattened structures and unconfirmed memberships.'
    result['metric_geometry_candidate']=metric_geometry(result,cal['scales'])
    result['metric_geometry_candidate'].update(unit_confirmed=True,status='provisional_pixel_geometry_with_regional_semantics')
    result['dimension_associations_history_v9']=copy.deepcopy(baseline['dimension_associations'])
    assoc=binding.associate(result)
    assoc.update(baseline='output/v9-associated/recognition.json',geometry_source_label='V10',
                 status='regional_semantics_confirmed_pixel_bindings_pending')
    old={m['id']:m for m in baseline['dimension_associations']['measurements']}
    faces=assoc['faces']
    def force_face(record,index,owner,coordinate):
        candidates=[f for f in faces if f['object_id']==owner and f['axis']==record['axis'] and abs(f['coordinate_px']-coordinate)<.01]
        assert candidates,(record['id'],owner,coordinate)
        point=record['tick_endpoints_px'][index]
        record['endpoints'][index]=binding.match_endpoint(point,record['axis'],candidates)
    for record in assoc['measurements']:
        qid=record['dimension_id'];prior=old.get(record['id'])
        record.pop('issue_id',None)
        if prior and prior.get('issue_id'):record['prior_v9_issue_id']=prior['issue_id']
        if qid in evidence['non_constraint_dimensions']:
            record.update(status='reference_only',applicability=dims[qid]['applicability'],
                          reference_geometry_candidates=record['endpoints'],endpoints=[],
                          review_reasons=[],user_confirmed=False,semantic_interpretation_confirmed=True)
            continue
        semantic=[]
        if qid in ('S23','S24'):
            force_face(record,0,'W01',182);force_face(record,1,'W08-L',464.5);semantic.append('A2')
        if qid in ('S26','S27'):
            force_face(record,0,'W08-L',464.5);force_face(record,1,'W08-L',491);semantic.append('A2')
        if qid in ('S73','S76'):
            owner='N02' if qid=='S73' else 'N03';window=next(q for q in result['windows'] if q['id']==owner)
            force_face(record,0,owner,window['box'][0]);force_face(record,1,owner,window['box'][2]);semantic.append('C1')
        reasons=[q for q in record['review_reasons'] if q not in ('missing_wall_face','opening_envelope','inferred_corner_patch','multiple_face_planes','distant_projection','large_coordinate_offset','value_span_conflict')]
        if record['numeric_confirmed']:reasons=[q for q in reasons if q not in ('ocr_review','missing_numeric_value')]
        for endpoint in record['endpoints']:
            selected=endpoint['selected']
            if not selected:reasons.append('missing_wall_face');continue
            endpoint_reasons=copy.deepcopy(endpoint['reasons'])
            if selected['object_id'] in ('R01','R02'):
                endpoint_reasons=[q for q in endpoint_reasons if q!='inferred_corner_patch']
                selected['wall_material_semantic_confirmed']=True
            if selected['object_id']=='N04' and abs(selected['coordinate_px']-250.5)<1:
                endpoint_reasons=[q for q in endpoint_reasons if q not in ('opening_envelope','distant_projection')]
                selected['semantic_role']='room_side_wall_face_continuation_candidate';semantic.append('A1')
            if semantic and any(q in semantic for q in ('A2','C1')):
                endpoint_reasons=[q for q in endpoint_reasons if q not in ('opening_envelope','distant_projection','multiple_face_planes')]
            reasons+=endpoint_reasons
        matches=[e['selected'] for e in record['endpoints'] if e['selected']]
        if len(matches)==2:
            span=abs(matches[1]['coordinate_px']-matches[0]['coordinate_px'])
            estimate=span*cal['scales'][record['axis']]['mm_per_pixel']
            record.update(associated_span_px=round(span,3),associated_span_mm_candidate=round(estimate,2))
            if record['value_mm'] is not None:
                residual=record['value_mm']-estimate;record['residual_mm']=round(residual,2)
                if abs(residual)>max(4*cal['scales'][record['axis']]['mm_per_pixel'],record['value_mm']*.02):reasons.append('value_span_conflict')
        record['review_reasons']=sorted(set(reasons))
        if semantic:
            record.update(semantic_interpretation_confirmed=True,regional_question_refs=sorted(set(semantic)),
                          exact_endpoint_coordinates_confirmed=False)
        record['status']='unmatched' if 'missing_wall_face' in reasons else 'needs_review' if reasons else 'confirmed_interpretation' if semantic else 'clear_candidate'
    assoc['issues']=[]
    for record in assoc['measurements']:
        if record['status'] not in ('needs_review','unmatched'):continue
        record['issue_id']=f"T{len(assoc['issues'])+1:02}"
        assoc['issues'].append({'id':record['issue_id'],'measurement_id':record['id'],
                'prior_v9_issue_id':record.get('prior_v9_issue_id'),'reasons':record['review_reasons'],
                'status':record['status'],'resolved':False})
    result['dimension_associations']=assoc
    return result,union,repair_mask,events


def export():
    source=ROOT/'output/v9-associated';out=ROOT/'output/v10-regional-confirmed'
    baseline=json.loads((source/'recognition.json').read_text())
    evidence=json.loads((ROOT/'references/calibration/regional-confirmations.json').read_text())
    result,union,repairs,events=apply(baseline,evidence)
    old=cv2.imread(str(source/'wall-union.png'),0)
    allowed=np.zeros_like(old);cv2.rectangle(allowed,(694,637),(719,773),255,-1)
    assert not np.any(old>union) and not np.any((old!=union)&(allowed==0))
    assert union[700,705]>0 and union[700,688]==old[700,688]==0
    assert not any(q['id']=='W18' for q in result['walls'])
    for key in ('doors','windows','wall_groups','wall_connections','confirmation_evidence'):
        assert result[key]==baseline[key],key
    for before,after in zip(baseline['dimensions'],result['dimensions']):
        for key,value in before.items():
            if key!='confirmation':assert after[key]==value,(before['id'],key)
    for wall in baseline['walls']:assert wall==next(q for q in result['walls'] if q['id']==wall['id'])
    out.mkdir(parents=True,exist_ok=True)
    cv2.imwrite(str(out/'wall-union.png'),union);cv2.imwrite(str(out/'wall-additions.png'),repairs)
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    for name in ('structure','overlay','dimensions'):
        p=out/f'{name}.png';im=Image.open(p);dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,90),fill='#101921')
        dr.text((22,14),'V10：已纳入E1实体墙 W24；落实分区域确认',font=font(25),fill='white')
        dr.text((22,53),'左侧移门空间不填墙；卫生间构件、已拉平结构的尺寸仅作参考。',font=font(18),fill='#c7d9e8')
        # Mark the observed sliding-door symbol, not an inferred solid or full opening.
        if name!='dimensions':
            a,b,c,d=result['sliding_door_references'][0]['symbol_box_px_candidate']
            dr.rectangle((a,b+95,c,d+95),outline='#59c7f7',width=2)
            dr.text((a-60,b+95),'SD01',font=font(14),fill='#59c7f7')
        im.save(p)
    draw_overlay(out,result)
    p=out/'calibration-overlay.png';im=Image.open(p);dr=ImageDraw.Draw(im)
    dr.rectangle((0,0,im.width,130),fill='#101921');dr.text((22,14),'V10 已确认区域解释与数字，E1实体墙已补入',font=font(25),fill='white')
    dr.text((22,55),'亮绿数字已确认；原始OCR保留。墙边解释与精确像素端点确认分开记录。',font=font(19),fill='#c7d9e8')
    dr.text((22,93),'W24为实体墙，左侧移门空间不计墙；原凹凸结构和卫生间构件尺寸仅供参考。',font=font(17),fill='#ffc35b');im.save(p)
    binding.COLORS.update(reference_only='#899ba8',confirmed_interpretation='#75d5f6')
    binding.render(out,result,result['dimension_associations'],out)
    p=out/'association-overlay.png';im=Image.open(p);dr=ImageDraw.Draw(im)
    dr.rectangle((0,0,im.width,148),fill='#101921')
    dr.text((22,14),'V10 尺寸关联：已落实分区域确认，补入 W24 实体墙',font=font(25),fill='white')
    dr.text((22,54),'绿：较明确候选  蓝：解释已确认、坐标仍待核对  灰：参考尺寸，不约束现状墙体',font=font(18),fill='#c7d9e8')
    dr.text((22,91),'黄/红 T编号：剩余算法或关联疑点；SD01仅为移门符号参考，不计入实体墙。',font=font(18),fill='#ffc35b')
    dr.text((22,121),'顶部偏移150px。原OCR保留；不新增卫生间短墙，不恢复已拉平的凹凸结构。',font=font(16),fill='#a9bed0');im.save(p)
    comparison(source,out,events,before_label='V9 BEFORE',after_label='V10 E1 SOLID WALL')
    for name,data in [('recognition',result),('dimension-associations',result['dimension_associations']),
                      ('calibration',result['calibration']),('regional-confirmations',evidence),('wall-corrections',events)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    counts={status:sum(m['status']==status for m in result['dimension_associations']['measurements']) for status in binding.COLORS}
    summary={'version':10,'walls':len(result['walls']),'repairs':len(result['wall_repairs']),
             'confirmed_numeric_regions':sum(bool(d.get('confirmation')) for d in result['dimensions']),
             'status_counts':counts,'added_wall_mask_pixels':int(np.count_nonzero((union>0)&(old==0))),
             'arithmetically_consistent_reference_chains':sum(c['delta_mm']==0 for c in result['calibration']['chain_checks']),
             'sliding_door_references':1,'door_opening_geometry_confirmed':False}
    (out/'regional-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    lines=['# 第十轮分区域确认与 E1 实体墙','',
           '用户明确答复 B1/D1/E1，其他按建议接受；原始答复与范围见 [regional-confirmations.json](regional-confirmations.json)。',
           '', '- 卫生间马桶边短墙保持移除；干区洗手台、洗衣机不是墙。不根据尺寸补回 W18。本次 B1 是原图标记处的解释，不推断用户另行删除 W05。',
           '- 330/240 属原凹凸结构，现已平整；连同 C2 指定的250/460/2380作为参考，不约束现状墙体。',
           '- E1 新增 W24 `[694,637,719,773]`，用户确认实体性质；精确像素边界仍为按原图录入。左侧 SD01 只记录移门符号位置，实际开口宽度及活动范围未知，不填墙。',
           '- A1/A2 墙边解释、C1 两窗洞口宽度、B2=1960、D2五处缺字及 E2 两角墙体性质已记录。数字和语义确认不等于精确像素坐标确认。',
           '',f"当前 {summary['walls']} 个活动墙段、{summary['repairs']} 处补全，{summary['confirmed_numeric_regions']} 个文字区域含数值确认。所有6条尺寸链仅作算术参考，不据此恢复已失效结构。",'',
           '## 当前关联状态','','| 状态 | 数量 |','| --- | ---: |']
    for status,n in counts.items():lines.append(f'| {status} | {n} |')
    lines+=['','## 剩余 T 编号','','| 编号 | 尺寸 | 原 V9 编号 | 原因 |','| --- | --- | --- | --- |']
    for issue in result['dimension_associations']['issues']:
        lines.append(f"| {issue['id']} | {issue['measurement_id']} | {issue['prior_v9_issue_id']} | {'；'.join(binding.REASONS[r] for r in issue['reasons'])} |")
    lines+=['','[墙体补入对比](correction-details.png) · [关联叠加图](association-overlay.png) · [剩余疑点局部图](association-review.png) · [完整数据](recognition.json)',
            '', '```sh','.venv312/bin/python scripts/apply_regional_confirmations.py','```','',
            '验证：新增像素仅位于W24框内；移门符号未变成墙；其他墙段、门窗、父墙关系和OCR证据保留。','']
    (out/'review.md').write_text('\n'.join(lines))
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':export()
