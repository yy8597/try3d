"""Audit dimension evidence and export a provisional image-to-mm transform.

The interface is export(baseline_dir, output_dir, config_path): source pixel geometry
and OCR are immutable; all bindings, suggestions and metric candidates are separate.
Configured image bands are explicit human input. Tick coordinates and robust fits
come from pixels, never from forcing tick distances to agree with OCR values.
"""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import math
import shutil

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'
COLORS = {'consistent': '#46dc9c', 'review': '#ffca59', 'conflict': '#ff6474'}


def detect_ticks(image, bands):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    neutral = cv2.inRange(hsv, (0, 0, 30), (179, 85, 255))
    detected = []
    for spec in bands:
        axis, p = spec['axis'], spec['line_px']
        work = neutral if axis == 'x' else neutral.T
        a, b = spec['range_px']
        # Ignore the continuous baseline; count protruding grey ticks/extension lines.
        score = (np.count_nonzero(work[p-7:p-2, a:b], axis=0)
                 + np.count_nonzero(work[p+2:p+7, a:b], axis=0))
        clusters = []
        for q in np.flatnonzero(score >= 3) + a:
            if not clusters or q > clusters[-1][-1] + 7:
                clusters.append([int(q)])
            else:
                clusters[-1].append(int(q))
        ticks = [round(float(np.mean(q)), 3) for q in clusters]
        detected.append({**spec, 'ticks_px': ticks,
                         'method': 'neutral_protrusion_clusters',
                         'status': 'detected_unverified'})
    return detected


def bind_dimensions(dimensions, bands):
    bindings = []
    for d in dimensions:
        x1, y1, x2, y2 = d['box']
        coordinate = y1 if d['side'] in ('top', 'bottom') else x1
        band = next((b for b in bands if b['text_side'] == d['side']
                     and b['text_band_px'][0] <= coordinate < b['text_band_px'][1]), None)
        record = {'dimension_id': d['id'], 'ocr_status': d['status'],
                  'value_mm_candidate': d.get('value_mm_candidate'),
                  'user_confirmed': False, 'structure_binding': 'unassigned'}
        if band is None:
            record.update(status='unbound', reason='dimension_line_outside_image_or_search_band')
            bindings.append(record)
            continue
        center = (x1+x2)/2 if band['axis'] == 'x' else (y1+y2)/2
        ticks = band['ticks_px']
        left, right = [q for q in ticks if q < center], [q for q in ticks if q > center]
        # Borrow a tick only if two text boxes in THIS band compete for the same
        # interval, leaving a visible parallel-band tick between their centers.
        # Adding every nearby parallel tick would incorrectly split total lengths.
        siblings = [b for b in bands if b['axis'] == band['axis']
                    and b['text_side'] == band['text_side'] and b['id'] != band['id']]
        inferred = []
        if left and right:
            lo0, hi0 = max(left), min(right)
            competitors = []
            for other in dimensions:
                if other['id'] == d['id'] or other['side'] != d['side']:
                    continue
                ox1, oy1, ox2, oy2 = other['box']
                oc = oy1 if band['axis'] == 'x' else ox1
                mid = (ox1+ox2)/2 if band['axis'] == 'x' else (oy1+oy2)/2
                if band['text_band_px'][0] <= oc < band['text_band_px'][1] and lo0 < mid < hi0:
                    competitors.append(mid)
            for other_center in competitors:
                options = [q for sibling in siblings for q in sibling['ticks_px']
                           if min(center,other_center) < q < max(center,other_center)
                           and all(abs(q-t) > 7 for t in ticks)]
                if options:
                    q = min(options,key=lambda q:abs(q-(center+other_center)/2))
                    ticks = sorted(ticks+[q]); inferred.append(q)
            left, right = [q for q in ticks if q < center], [q for q in ticks if q > center]
        if not left or not right:
            record.update(status='unbound', reason='no_visible_bracketing_ticks', band_id=band['id'])
        else:
            lo, hi = max(left), min(right)
            p = band['line_px']
            endpoints = [[lo, p], [hi, p]] if band['axis'] == 'x' else [[p, lo], [p, hi]]
            label_width = x2-x1 if band['axis'] == 'x' else y2-y1
            record['whole_label_binding_valid'] = not (label_width > 1.5*(hi-lo) and len(str(d.get('resolved_text_candidate',''))) >= 5)
            record.update(status='inferred_cross_band' if lo in inferred or hi in inferred else 'detected_unverified',
                          axis=band['axis'], band_id=band['id'], endpoints_px=endpoints,
                          span_px=round(hi-lo, 3), endpoint_uncertainty_px=2,
                          method='bracketing_text_center_between_nearest_ticks')
        bindings.append(record)
    return bindings


def fit_axis(bindings, axis, params):
    candidates = [b for b in bindings if b.get('axis') == axis
                  and b['status'] == 'detected_unverified'
                  and b['ocr_status'] == 'unverified_consensus'
                  and b.get('span_px', 0) >= params['minimum_fit_span_px']
                  and b['value_mm_candidate'] is not None]
    # Repeated annotations of the same physical interval are one fit constraint.
    unique = []
    for b in candidates:
        coords = [q[0 if axis == 'x' else 1] for q in b['endpoints_px']]
        duplicate = next((q for q in unique if q['value_mm_candidate'] == b['value_mm_candidate']
                          and max(abs(a-c) for a, c in zip(coords, q['_coords'])) <= 4), None)
        if duplicate:
            b['fit_role'] = 'duplicate_check_only'
            b['duplicate_of'] = duplicate['dimension_id']
        else:
            b['_coords'] = coords
            unique.append(b)
    if len(unique) < 3:
        raise ValueError(f'Insufficient independent {axis} calibration constraints')
    initial = float(np.median([b['value_mm_candidate']/b['span_px'] for b in unique]))
    inliers = [b for b in unique if abs(b['value_mm_candidate']-initial*b['span_px'])
               / b['value_mm_candidate'] <= params['fit_relative_tolerance']]
    if len(inliers) < 3:
        raise ValueError(f'Insufficient {axis} robust inliers')
    # Least squares through the origin after robust rejection, fitting mm = s*px.
    scale = sum(b['span_px']*b['value_mm_candidate'] for b in inliers) / sum(b['span_px']**2 for b in inliers)
    for b in unique:
        b['fit_role'] = 'inlier' if b in inliers else 'outlier'
        b.pop('_coords', None)
    ratios = [b['value_mm_candidate']/b['span_px'] for b in inliers]
    return {'mm_per_pixel': scale, 'pixels_per_meter': 1000/scale,
            'independent_inliers': [b['dimension_id'] for b in inliers],
            'rejected_ids': [b['dimension_id'] for b in unique if b not in inliers],
            'inlier_ratio_range': [min(ratios), max(ratios)],
            'rms_residual_mm': math.sqrt(np.mean([(scale*b['span_px']-b['value_mm_candidate'])**2 for b in inliers])),
            'range_note': 'Observed inlier spread, not a statistical confidence interval.'}


def audit(dimensions, bindings, scales, params):
    issues = []
    for d, b in zip(dimensions, bindings):
        reasons = []
        if b.get('fit_role') == 'outlier':
            reasons.append('scale_fit_outlier')
        if d['status'] == 'ambiguous':
            reasons.append('ocr_ambiguous')
        if b.get('whole_label_binding_valid') is False:
            reasons.append('multi_span_label')
        if b['status'] != 'detected_unverified':
            reasons.append(b['status'])
        value = b.get('value_mm_candidate')
        if b.get('span_px'):
            predicted = b['span_px']*scales[b['axis']]['mm_per_pixel']
            tolerance = max(2*params['endpoint_uncertainty_px']*scales[b['axis']]['mm_per_pixel'],
                            (value or 0)*params['fit_relative_tolerance'])
            b.update(predicted_mm=round(predicted, 2), tolerance_mm=round(tolerance, 2))
            if value is not None:
                residual = value-predicted
                b.update(residual_mm=round(residual, 2), relative_residual=round(residual/value, 5))
                if abs(residual) > tolerance:
                    reasons.append('scale_value_conflict')
            if b['span_px'] < params['minimum_fit_span_px']:
                b.setdefault('fit_role', 'short_span_check_only')
        if value is None:
            reasons.append('missing_numeric_value')
        b['review_reasons'] = reasons
        b['review_status'] = ('conflict' if 'scale_value_conflict' in reasons
                              else 'review' if reasons else 'consistent')
        # Numeric alternatives remain proposals; they never overwrite source OCR.
        alternatives = sorted({int(q) for q in d.get('normalized_reading_candidates', []) if str(q).isdigit() and 0 < int(q) <= 20000})
        suggestions = [q for q in alternatives if b.get('predicted_mm') is not None
                       and abs(q-b['predicted_mm']) <= b.get('tolerance_mm', 0)]
        if suggestions:
            b['scale_consistent_ocr_alternatives_mm'] = suggestions
        if reasons:
            issue = {'id': f'C{len(issues)+1:02}', 'dimension_id': d['id'],
                     'severity': b['review_status'], 'box_px': d['box'],
                     'raw_readings': d.get('readings', []), 'reasons': reasons,
                     'candidate_mm': value, 'predicted_mm': b.get('predicted_mm'),
                     'suggestions_mm': suggestions, 'resolved': False}
            b['issue_id'] = issue['id']; issues.append(issue)
    return issues


def duplicate_checks(bindings):
    checks = []
    for i, a in enumerate(bindings):
        for b in bindings[i+1:]:
            if (a.get('axis') != b.get('axis') or not a.get('endpoints_px')
                    or not b.get('endpoints_px') or a.get('value_mm_candidate') is None
                    or b.get('value_mm_candidate') is None):
                continue
            component = 0 if a['axis'] == 'x' else 1
            if (max(abs(p[component]-q[component]) for p,q in zip(a['endpoints_px'],b['endpoints_px'])) <= 4
                    and a['value_mm_candidate'] != b['value_mm_candidate']):
                checks.append({'dimension_ids':[a['dimension_id'],b['dimension_id']],
                               'values_mm_candidate':[a['value_mm_candidate'],b['value_mm_candidate']],
                               'status':'near_same_interval_reading_conflict_unverified',
                               'endpoint_match_tolerance_px':4})
    return checks


def dimension_chains(dimensions):
    by_id = {d['id']: d for d in dimensions}
    specs = [
        ('top_outer', ['S56','S57','S58','S59','S60','S61','S62','S63','S64'], 'S21'),
        ('top_inner', ['S65','S66','S67','S68','S79','S69','S70','S71','S80','S72','S73','S74','S81','S75','S76','S77','S78'], 'S21'),
        ('bottom_inner', [f'S{i:02}' for i in range(1,12)], 'S21'),
        ('bottom_outer', [f'S{i:02}' for i in range(12,21)], 'S21'),
        ('left_inner', ['S22','S24','S26','S29','S31','S33','S35'], 'S25'),
        ('right_inner', ['S36','S38','S40','S42','S44','S47','S48','S50','S52','S55'], 'S45')]
    results = []
    for name, ids, total in specs:
        values = [by_id[q]['value_mm_candidate'] for q in ids]
        missing = [q for q, v in zip(ids, values) if v is None]
        summed = sum(values) if not missing else None
        reference = by_id[total]['value_mm_candidate']
        delta = summed-reference if summed is not None else None
        results.append({'id': name, 'dimension_ids': ids, 'total_reference_id': total,
                        'sum_mm_candidate': summed, 'total_mm_candidate': reference,
                        'delta_mm': delta, 'missing_numeric_ids': missing,
                        'status': 'arithmetic_consistent_unverified' if delta == 0 else 'needs_confirmation',
                        'note': 'Configured chain membership is an operator interpretation; total S21 is cropped. Arithmetic agreement is not a confirmation.'})
    return results


def metric_geometry(baseline, scales):
    sx, sy = [scales[a]['mm_per_pixel'] for a in ('x', 'y')]
    def box(values):
        return [round(v*(sx if i % 2 == 0 else sy), 3) for i, v in enumerate(values)]
    candidate = {'unit': 'mm', 'status': 'provisional_unit_and_bindings_unconfirmed',
                 'origin': 'original_image_top_left', 'transform': [[sx,0,0],[0,sy,0],[0,0,1]],
                 'wall_groups_included': False}
    for key in ('walls','doors','windows','wall_repairs'):
        candidate[key] = []
        for source in baseline[key]:
            q = {'id':source['id'], 'box_mm_candidate': box(source['box'])}
            if 'polygon' in source:
                q['polygon_mm_candidate'] = [[round(x*sx,3),round(y*sy,3)] for x,y in source['polygon']]
            candidate[key].append(q)
    return candidate


def font(size):
    return ImageFont.truetype(FONT, size)


def render(baseline_dir, out, baseline, bindings, issues, scales):
    original = Image.open(ROOT / '20261207-101707.jpg').convert('RGB')
    header = 130
    image = Image.new('RGB', (original.width, original.height+header), '#101921')
    # Latest structural overlay already has a 95px legend; replace it with calibration legend.
    structure = Image.open(baseline_dir/'structure.png').convert('RGB').crop((0,95,original.width,original.height+95))
    image.paste(structure, (0,header)); draw = ImageDraw.Draw(image)
    sx,sy = [scales[a]['mm_per_pixel'] for a in ('x','y')]
    draw.text((22,14), f'V6 尺寸标定候选  |  横向 {sx:.4f} mm/px  纵向 {sy:.4f} mm/px', font=font(25), fill='white')
    draw.text((22,53), '绿色：与比例相容（未确认）   黄色：读数/端点需复核   红色：读数与比例冲突', font=font(20), fill='#d8e3ee')
    draw.text((22,89), '单位暂按毫米；保留 V5 像素几何。C 编号对应局部核对图和 review.md；图上方增加 130px。', font=font(18), fill='#ffca59')
    by_id={d['id']: d for d in baseline['dimensions']}
    for b in bindings:
        color=COLORS[b['review_status']];d=by_id[b['dimension_id']]
        x1,y1,x2,y2=d['box'];draw.rectangle((x1-2,y1+header-2,x2+2,y2+header+2),outline=color,width=2)
        if 'endpoints_px' in b:
            points=[(q[0],q[1]+header) for q in b['endpoints_px']]
            draw.line(points,fill=color,width=1)
            for x,y in points:draw.ellipse((x-2,y-2,x+2,y+2),fill=color)
        if b.get('issue_id'):
            # Put ids outside text rows, with leaders, to preserve original digits.
            if d['side']=='top':tx,ty=(x1+x2)/2-12,(3 if y1<50 else 103)+header
            elif d['side']=='bottom':tx,ty=(x1+x2)/2-12,(807 if y1<860 else 908)+header
            elif d['side']=='left':tx,ty=185,(y1+y2)/2+header-7
            else:tx,ty=1400,(y1+y2)/2+header-7
            label=b['issue_id'];draw.rectangle((tx,ty,tx+32,ty+15),fill='#101921')
            draw.text((tx,ty),label,font=font(11),fill=color)
    image.save(out/'calibration-overlay.png')
    # Stable issue cards include the original unpainted crop, detected endpoint evidence and numbers.
    card_w,card_h,cols=520,215,3
    sheet=Image.new('RGB',(card_w*cols,90+card_h*math.ceil(len(issues)/cols)),'#101921');dr=ImageDraw.Draw(sheet)
    dr.text((20,16),'尺寸疑点局部核对：原图裁片 + 自动绑定证据',font=font(27),fill='white')
    dr.text((20,54),'黄色为待复核，红色为比例冲突；所有建议均未替换原始 OCR。',font=font(18),fill='#d8e3ee')
    binding_map={b['dimension_id']:b for b in bindings}
    for index,issue in enumerate(issues):
        x=(index%cols)*card_w;y=90+(index//cols)*card_h;color=COLORS[issue['severity']]
        dr.rectangle((x+5,y+5,x+card_w-5,y+card_h-5),outline=color,width=1)
        dr.text((x+15,y+12),f"{issue['id']}  {issue['dimension_id']}  {'比例冲突' if issue['severity']=='conflict' else '需要确认'}",font=font(19),fill=color)
        d=by_id[issue['dimension_id']];a,b,c,e=d['box']
        crop=original.crop((max(0,a-12),max(0,b-5),min(original.width,c+12),min(original.height,e+5)))
        if d['rotation']:crop=crop.rotate(-90,expand=True)
        crop.thumbnail((480,65));crop=crop.resize((min(480,crop.width*2),min(65,crop.height*2)))
        sheet.paste(crop,(x+15,y+43))
        raw=' / '.join(str(v) or '空' for v in issue['raw_readings'])
        dr.text((x+15,y+111),f'OCR：{raw}',font=font(16),fill='white')
        predicted=issue['predicted_mm'];pr=f'{predicted:.0f} mm' if predicted is not None else '未绑定端点'
        dr.text((x+15,y+137),f"{'局部跨度' if binding_map[d['id']].get('whole_label_binding_valid') is False else '比例估算'}：{pr}   OCR候选：{issue['candidate_mm']}",font=font(15),fill='#d8e3ee')
        suggestions=issue['suggestions_mm']
        reason='冲突；检查数字及两端界线' if issue['severity']=='conflict' else '核对数字、单位及标注范围'
        if suggestions:reason+=f'；相容候选 {suggestions}'
        dr.text((x+15,y+164),reason,font=font(14),fill=color)
        bind=binding_map[d['id']]
        dr.text((x+15,y+187),f"端点：{bind.get('status')}  跨度：{bind.get('span_px','—')} px",font=font(12),fill='#9fb0c1')
    sheet.save(out/'calibration-review.png')


def export(baseline_dir, out, config_path):
    baseline_path=baseline_dir/'recognition.json'
    baseline=json.loads(baseline_path.read_text());config=json.loads(config_path.read_text())
    image=cv2.imread(str(ROOT/config['image']))
    if image is None:raise ValueError('Source image missing')
    bands=detect_ticks(image,config['bands']);bindings=bind_dimensions(baseline['dimensions'],bands)
    scales={axis:fit_axis(bindings,axis,config['parameters']) for axis in ('x','y')}
    issues=audit(baseline['dimensions'],bindings,scales,config['parameters'])
    chains=dimension_chains(baseline['dimensions'])
    sx,sy=[scales[a]['mm_per_pixel'] for a in ('x','y')]
    anisotropy=abs(sx-sy)/((sx+sy)/2)
    calibration={'status':'provisional_pending_confirmation','method':'robust_axiswise_origin_fit',
                 'baseline_sha256':hashlib.sha256(baseline_path.read_bytes()).hexdigest(),
                 'source_image_sha256':hashlib.sha256((ROOT/config['image']).read_bytes()).hexdigest(),
                 'unit':'mm','unit_confirmed':False,'unit_evidence':'Assumption based on plan annotations, not a user-confirmed drawing unit.',
                 'scales':scales,'axis_relative_difference':anisotropy,
                 'anisotropy_status':'needs_review' if anisotropy>config['parameters']['anisotropy_review_threshold'] else 'no_large_axis_difference_detected',
                 'anisotropy_note':'Separate x/y candidates retained. Small differences can arise from rasterization and endpoint bias; no image deformation proven.',
                 'parameters':config['parameters'],'bands':bands,'dimension_bindings':bindings,
                 'issues':issues,'chain_checks':chains,'duplicate_dimension_checks':duplicate_checks(bindings),
                 'global_confirmations':['Confirm drawing unit is millimeters.', 'Confirm dimension ticks refer to wall faces or axes before geometry constraints.',
                                         'Review inferred/missing endpoints, OCR ambiguity and failed chains.',
                                         'Room boundaries, heights, CH/LD semantics and opening hosts remain unconfirmed.'],
                 'unchanged_pixel_geometry':True,'confirmed_metric_geometry':False}
    result=copy.deepcopy(baseline)
    result.update(version=6,revision_type='provisional_dimension_calibration',baseline=str(baseline_path.relative_to(ROOT)),
                  calibration=calibration,metric_geometry_candidate=metric_geometry(baseline,scales))
    # No original evidence or user correction can be silently changed by calibration.
    for key in baseline:
        if key not in ('version','revision_type','baseline'):
            assert result[key]==baseline[key],key
    for axis in ('x','y'):
        assert len(scales[axis]['independent_inliers'])>=3
    out.mkdir(parents=True,exist_ok=True)
    for name,data in [('recognition',result),('calibration',calibration)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    for name in ('wall-union.png','wall-additions.png','overlay.png','structure.png','dimension-review.png'):
        shutil.copy2(baseline_dir/name,out/name)
    render(baseline_dir,out,baseline,bindings,issues,scales)
    write_review(out,calibration)
    summary={'version':6,'scales':scales,'axis_difference_percent':anisotropy*100,
             'bound_dimensions':sum('span_px' in b for b in bindings),'multi_span_labels':sum(b.get('whole_label_binding_valid') is False for b in bindings),'dimension_count':len(bindings),
             'review_count':len(issues),'conflict_count':sum(q['severity']=='conflict' for q in issues),
             'failed_chains':sum(c['status']=='needs_confirmation' for c in chains),
             'pixel_geometry_and_ocr_unchanged':True}
    (out/'calibration-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return result


def write_review(out, calibration):
    lines=['# 第六轮尺寸标定疑点清单','',
           '基于 V5；单位暂按毫米，所有绑定及比例均待确认。没有修改像素墙体或 OCR 原始值。', '',
           '先确认图纸单位、尺寸端点是墙边还是轴线，再处理下列 C 编号。比例相容只说明数值相容，不代表人工确认。','',
           '## 比例估计','', '| 方向 | mm/px | 独立长跨度约束 | 拟合 RMS（mm） |','| --- | ---: | --- | ---: |']
    for axis,s in calibration['scales'].items():
        lines.append(f"| {axis} | {s['mm_per_pixel']:.6f} | {', '.join(s['independent_inliers'])} | {s['rms_residual_mm']:.2f} |")
    lines+=['','两方向差异为 {:.3f}%，小于 1% 提醒阈值；仍分别保留比例，不能据此认定截图存在拉伸。'.format(calibration['axis_relative_difference']*100),
            '', '## 逐项疑点', '', '| 编号 | 尺寸框 | 原始读数 | OCR候选 | 按跨度估计 mm | 需确认原因 | 相容 OCR 候选 |',
            '| --- | --- | --- | ---: | ---: | --- | --- |']
    labels={'multi_span_label':'文字跨多个尺寸，当前端点仅覆盖局部', 'scale_fit_outlier':'未通过拟合筛选，核对端点', 'ocr_ambiguous':'OCR有歧义','inferred_cross_band':'端点借自平行标注带','unbound':'端点未绑定',
            'scale_value_conflict':'数值与比例不符','missing_numeric_value':'缺少有效数值'}
    for q in calibration['issues']:
        lines.append(f"| {q['id']} | {q['dimension_id']} | {' / '.join(q['raw_readings'])} | {q['candidate_mm']} | {q['predicted_mm']} | {', '.join(labels.get(v,v) for v in q['reasons'])} | {q['suggestions_mm']} |")
    lines+=['', '## 近似同范围的读数冲突', '', '| 尺寸框 | 毫米候选 |', '| --- | --- |']
    for check in calibration['duplicate_dimension_checks']:
        lines.append(f"| {' / '.join(check['dimension_ids'])} | {check['values_mm_candidate']} |")
    lines+=['', '端点相差不超过 4px 时提出同范围候选，需人工确认是否标注同一物理区间。', '', '## 尺寸链算术检查', '', '| 尺寸链 | OCR候选和 mm | 总长候选 mm | 差值 mm | 状态 |','| --- | ---: | ---: | ---: | --- |']
    for c in calibration['chain_checks']:
        lines.append(f"| {c['id']} | {c['sum_mm_candidate']} | {c['total_mm_candidate']} | {c['delta_mm']} | {c['status']} |")
    lines+=['','尺寸链成员是本轮对图的显式解释，记录在脚本中，仍待复核；底部总长 S21 文字被裁切、尺寸线不在图内，不参与拟合。',
            '', '## 特别关注', '',
            '- S15：3430 与 3930 冲突，可结合 S04 同段标注及跨度核对；保留原读数。',
            '- S09、S18：330/240 粘连重叠；单个文字框跨多个尺寸，自动最近端点绑定无效，必须复核拆分。',
            '- S49：1910 候选与相邻同范围 S48 的 1810 不一致，需核对原字及端点。',
            '- S66、S67：顶侧内尺寸带缺少中间刻度，借用外尺寸带提出端点候选；不参与拟合。',
            '- S19、S20：右下角系统提示框遮挡附近刻度；端点缺失时不借助尺寸值推造端点。',
            '- CH/LD、净高、门窗高度和共用墙房间归属本轮不作推断。',
            '', '## 输出与复现', '',
            '[标定叠加图](calibration-overlay.png) · [局部疑点核对图](calibration-review.png) · [完整数据](recognition.json) · [标定证据](calibration.json)',
            '', '```sh', '.venv312/bin/python scripts/calibrate_dimensions.py', '```','']
    (out/'review.md').write_text('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,default=ROOT/'output/v5-split')
    parser.add_argument('--output',type=Path,default=ROOT/'output/v6-calibrated')
    parser.add_argument('--config',type=Path,default=ROOT/'references/calibration/bands.json')
    args=parser.parse_args()
    export(args.baseline.resolve(),args.output.resolve(),args.config.resolve())
