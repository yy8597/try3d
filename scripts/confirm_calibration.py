"""Apply explicit conversational confirmations without rewriting OCR or pixel geometry."""
from pathlib import Path
import copy
import json
import shutil
from PIL import Image, ImageDraw
from calibrate_dimensions import ROOT, dimension_chains, duplicate_checks, font


def export():
    source=ROOT/'output/v6-calibrated'
    out=ROOT/'output/v7-confirmed'
    evidence=json.loads((ROOT/'references/calibration/user-confirmations.json').read_text())
    original=json.loads((source/'recognition.json').read_text())
    result=copy.deepcopy(original)
    scalar=evidence['scalar_values_mm'];components=evidence['component_values_mm']
    records={}
    for d in result['dimensions']:
        qid=d['id']
        if qid in scalar or qid in components:
            record={'dimension_id':qid,'status':'user_confirmed_numeric',
                    'source':'references/calibration/user-confirmations.json',
                    'endpoint_binding_confirmed':False}
            if qid in scalar:record['value_mm']=scalar[qid]
            else:record.update(components_mm=components[qid],component_endpoint_bindings_confirmed=False)
            records[qid]=record
            d['confirmation']=copy.deepcopy(record)
    calibration=result['calibration']
    calibration.update(unit_confirmed=True,unit_evidence='Explicit user confirmation; see confirmation evidence.',
                       measurement_basis=evidence['measurement_basis'],measurement_basis_confirmed=True,
                       measurement_basis_note=evidence['measurement_basis_note'],
                       green_small_box_hint=evidence['green_small_box_hint'],
                       status='numeric_confirmations_recorded_endpoint_bindings_pending',
                       numeric_confirmations=list(records.values()),
                       scale_note='V6 estimated scales retained; numeric confirmation does not confirm detected tick coordinates. No geometry deformation applied.')
    for b in calibration['dimension_bindings']:
        qid=b['dimension_id']
        # The legacy flag referred to the whole binding. Keep it false and make
        # numeric and endpoint confirmations explicit and independent.
        b['numeric_value_confirmed']=qid in records
        b['endpoint_binding_confirmed']=False
        if qid in records:b['numeric_confirmation']=copy.deepcopy(records[qid])
    calibration['issue_history_v6']=copy.deepcopy(calibration['issues'])
    for issue in calibration['issues']:
        qid=issue['dimension_id'];issue['initial_reasons']=copy.deepcopy(issue['reasons'])
        if qid not in records:continue
        issue['numeric_confirmation']=copy.deepcopy(records[qid])
        reasons=[q for q in issue['reasons'] if q not in ('ocr_ambiguous','missing_numeric_value','scale_value_conflict')]
        if qid in scalar and issue.get('predicted_mm') is not None:
            b=next(b for b in calibration['dimension_bindings'] if b['dimension_id']==qid)
            tolerance=max(4*calibration['scales'][b['axis']]['mm_per_pixel'],scalar[qid]*0.02)
            if abs(scalar[qid]-issue['predicted_mm'])>tolerance:reasons.append('confirmed_value_endpoint_mismatch')
        issue.update(reasons=reasons,resolved=not reasons,
                     resolution_scope='numeric_only_endpoints_unconfirmed',
                     severity='review' if reasons else 'resolved')
    issue_map={q['dimension_id']:q for q in calibration['issues']}
    effective_bindings=copy.deepcopy(calibration['dimension_bindings'])
    for b in calibration['dimension_bindings']:
        issue=issue_map.get(b['dimension_id'])
        b['review_status_v6']=b['review_status']
        b['review_reasons_v6']=copy.deepcopy(b['review_reasons'])
        if issue:
            b['review_status']='resolved' if issue['resolved'] else issue['severity']
            b['review_reasons']=copy.deepcopy(issue['reasons'])
        if b['dimension_id'] in scalar and b.get('predicted_mm') is not None:
            b['confirmed_residual_mm']=round(scalar[b['dimension_id']]-b['predicted_mm'],2)
    for b in effective_bindings:
        if b['dimension_id'] in scalar:b['value_mm_candidate']=scalar[b['dimension_id']]
    calibration['duplicate_dimension_checks_v6']=copy.deepcopy(calibration['duplicate_dimension_checks'])
    calibration['duplicate_dimension_checks']=duplicate_checks(effective_bindings)
    # Use component sums ONLY for chain arithmetic. A pair of dimensions is not
    # converted into a single confirmed measurement or a fabricated split point.
    chain_input=copy.deepcopy(original['dimensions'])
    for d in chain_input:
        if d['id'] in scalar:d['value_mm_candidate']=scalar[d['id']]
        if d['id'] in components:d['value_mm_candidate']=sum(components[d['id']])
    calibration['chain_checks_v6']=copy.deepcopy(calibration['chain_checks'])
    calibration['chain_checks']=dimension_chains(chain_input)
    for chain in calibration['chain_checks']:
        chain['value_source']='confirmed_values_and_remaining_ocr_candidates'
        chain['note']='Confirmed component values are summed only for chain arithmetic; unconfirmed chain membership and remaining OCR values still need review.'
    calibration['global_confirmations']=[
        'Specific dimension ticks still need association to individual wall faces.',
        'Green small boxes are general wall corner hints; individual regions are not all confirmed.',
        'Component split endpoints for S09/S18, occluded endpoints and remaining OCR readings need review.',
        'Room boundaries, heights, CH/LD semantics and opening hosts remain unconfirmed.']
    result.update(version=7,revision_type='user_confirmed_dimension_values_and_wall_face_basis',
                  baseline='output/v6-calibrated/recognition.json',confirmation_evidence=evidence)
    result['metric_geometry_candidate']['unit_confirmed']=True
    result['metric_geometry_candidate']['status']='provisional_endpoint_and_wall_face_bindings_unconfirmed'
    # All original OCR fields remain intact; only a separate confirmation field is added.
    for before,after in zip(original['dimensions'],result['dimensions']):
        assert before=={k:v for k,v in after.items() if k!='confirmation'}
    for key in ('walls','doors','windows','wall_repairs','wall_groups','wall_connections','manual_corrections','manual_correction_history'):
        assert result[key]==original[key],key
    assert result['calibration']['scales']==original['calibration']['scales']
    out.mkdir(parents=True,exist_ok=True)
    for filename in ('structure.png','wall-union.png','wall-additions.png','dimension-review.png'):
        shutil.copy2(source/filename,out/filename)
    for name,data in [('recognition',result),('calibration',calibration),('confirmations',evidence)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    draw_overlay(out,result)
    unresolved=[q for q in calibration['issues'] if not q['resolved']]
    lines=['# 第七轮尺寸确认记录','',
           '用户已确认毫米单位、墙面边缘之间的标注口径、总尺寸与前述建议数字。绿色小框一般为墙体转角；这是总体线索，不把每个小框自动确认成独立结构。','',
           '墙边到墙边不等于所有尺寸都是房间净尺寸；内侧边、外侧边及跨墙厚区间需逐条关联。','',
           '## 已确认数值','','| 尺寸框 | 毫米值 |','| --- | --- |']
    for qid,record in records.items():
        value=record.get('value_mm') if 'value_mm' in record else ' + '.join(map(str,record['components_mm']))
        lines.append(f'| {qid} | {value} |')
    lines+=['','S09、S18 的 330、240 是两个数值，尚未确定其各自像素端点。原 OCR 继续保留在尺寸原字段；人工确认另见 `confirmation`。',
            '',f"原 34 处疑点中，{34-len(unresolved)} 处数字疑点已解决，{len(unresolved)} 处仍有读数或绑定问题。所有具体墙边/端点关联仍未获逐项确认。",'',
            '## 尺寸链复核','','| 尺寸链 | 当前和 mm | 总长 mm | 差值 mm |','| --- | ---: | ---: | ---: |']
    for chain in calibration['chain_checks']:
        lines.append(f"| {chain['id']} | {chain['sum_mm_candidate']} | {chain['total_mm_candidate']} | {chain['delta_mm']} |")
    lines+=['','成对读数在链中仅算术相加。未确认的 OCR 和尺寸链成员仍是候选，算术相符不等于所有组成项都已确认。',
            '','## 剩余疑点','','| 原编号 | 尺寸框 | 待处理原因 |','| --- | --- | --- |']
    for q in unresolved:lines.append(f"| {q['id']} | {q['dimension_id']} | {', '.join(q['reasons'])} |")
    lines+=['','## 文件与复现','',
            '[确认后叠加图](calibration-overlay.png) · [完整数据](recognition.json) · [确认依据](confirmations.json) · [第六轮原始疑点裁片](../v6-calibrated/calibration-review.png)',
            '', '```sh','.venv312/bin/python scripts/confirm_calibration.py','```','',
            '横向 10.765341826 mm/px、纵向 10.761702151 mm/px 沿用 V6 拟合候选。没有把总长反推到未确认的像素端点，也没有改变墙体或执行三维。','']
    (out/'review.md').write_text('\n'.join(lines))
    summary={'version':7,'confirmed_dimension_regions':len(records),'resolved_numeric_issues':34-len(unresolved),
             'remaining_issue_regions':len(unresolved),'arithmetically_consistent_chains':sum(q['delta_mm']==0 for q in calibration['chain_checks']),
             'unit_confirmed':True,'measurement_basis':'wall_face_to_wall_face','pixel_geometry_unchanged':True}
    (out/'confirmation-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def draw_overlay(out,result):
    base=Image.open(out/'structure.png').convert('RGB')
    image=Image.new('RGB',(base.width,base.height-95+130),'#101921')
    image.paste(base.crop((0,95,base.width,base.height)),(0,130));dr=ImageDraw.Draw(image)
    dr.text((22,14),'V7 已确认：毫米单位 · 墙面边缘之间 · 总尺寸与指定数字',font=font(25),fill='white')
    dr.text((22,54),'亮绿：已确认数值   黄色：剩余疑点   灰色：其他候选；具体墙边/端点关联仍待核对',font=font(19),fill='#d8e3ee')
    dr.text((22,91),'绿色小框一般为墙体转角；比例沿用 V6，墙体几何不变。顶部图例偏移 130px。',font=font(18),fill='#ffca59')
    issues={q['dimension_id']:q for q in result['calibration']['issues'] if not q['resolved']}
    for d in result['dimensions']:
        a,b,c,e=d['box'];b+=130;e+=130
        color='#61f5a3' if 'confirmation' in d else '#ffca59' if d['id'] in issues else '#8197a4'
        dr.rectangle((a-2,b-2,c+2,e+2),outline=color,width=2)
        if 'confirmation' in d:
            conf=d['confirmation'];text=str(conf['value_mm']) if 'value_mm' in conf else '+'.join(map(str,conf['components_mm']))
            if not d['rotation']:
                size=14
                while size>7 and dr.textlength(text,font=font(size))>c-a+3:size-=1
                dr.rectangle((a,b,c,e),fill='#101921');dr.text((a,b-2),text,font=font(size),fill=color)
            else:
                width,height=int(e-b+1),int(c-a+1)
                patch=Image.new('RGB',(width,height),'#101921');pd=ImageDraw.Draw(patch)
                size=13
                while size>7 and pd.textlength(text,font=font(size))>width:size-=1
                pd.text((0,-2),text,font=font(size),fill=color)
                image.paste(patch.rotate(90,expand=True),(int(a),int(b)))
    image.save(out/'calibration-overlay.png')


if __name__=='__main__':
    export()
