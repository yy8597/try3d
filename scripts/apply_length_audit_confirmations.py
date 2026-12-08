"""Apply A1/A2/B1/C1 decisions to frozen V15; keep lengths provisional."""
import copy
import json
import math
import shutil
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw
from refine_recognition import wall_mask, draw_refined
from calibrate_dimensions import font, metric_geometry
from confirm_calibration import draw_overlay
import bind_wall_dimensions as binding

ROOT=Path(__file__).resolve().parents[1]
RAW='A1 W14墙体不影响另一次房间的计算，但w08-l的左侧要从窗口内侧开始算；A2 w08-r 厚度统一，右端以左侧厚度为准；B1 不动；C1 W01 扣除窗体厚度'


def apply(baseline):
    result=copy.deepcopy(baseline);walls={w['id']:w for w in result['walls']}
    sx=result['calibration']['scales']['x']['mm_per_pixel']
    window=next(w for w in result['windows'] if w['id']=='N04')
    window_inner=window['box'][2]
    events=[]
    for wid in ('W08-L','W01'):
        wall=walls[wid];old=copy.deepcopy(wall);right=wall['box'][2]
        wall.update(length_mm_candidate=(right-window_inner)*sx,
            length_mm_estimate_rounded=round((right-window_inner)*sx),
            length_status='estimated_pending_confirmation',length_scope_confirmed=True,
            length_span_x_px=[window_inner,right],length_material_extent_mm_candidate=(right-wall['box'][0])*sx,
            length_basis='N04_inner_face_to_existing_right_endpoint',
            length_scope_source='A1' if wid=='W08-L' else 'C1')
        if wid=='W08-L':
            wall['length_basis']='N04_inner_face_to_W14_right_plane_semantic_split_without_deducting_W14'
            wall['length_scope_note']='W14 does not shorten the opposite room face; room assignment remains pending.'
        events.append(dict(id=wid,action='length_scope_only',before=old,after=copy.deepcopy(wall)))
    wall=walls['W08-R'];old=copy.deepcopy(wall)
    # Preserve both horizontal endpoints; only remove top/bottom projections at right end.
    x1,y1,x2,y2=wall['body_box'];x1=wall['box'][0];x2=wall['box'][2]
    wall.update(box=[x1,y1,x2,y2],polygon=[[x1,y1],[x2,y1],[x2,y2],[x1,y2]],
        body_box=[x1,y1,x2,y2],thickness_px=y2-y1,geometry_type='polygon',
        method='user_confirmed_uniform_W08_R_thickness',
        length_mm_candidate=(x2-x1)*sx,length_mm_estimate_rounded=round((x2-x1)*sx),
        length_status='estimated_pending_confirmation',length_span_x_px=[x1,x2],
        length_basis='existing_endpoints_preserved_only_thickness_normalized')
    wall.pop('corner_box',None)
    wall['provenance'].update(latest_request='A2 right thickness follows left body',
        right_corner_shape_superseded_version=16,uniform_thickness_scope_confirmed=True,
        exact_pixel_coordinates_confirmed=False)
    events.append(dict(id='W08-R',action='uniform_thickness_keep_full_length',before=old,after=copy.deepcopy(wall)))
    result['manual_correction_history'].append(dict(version=15,changes=copy.deepcopy(result['manual_corrections'])))
    result.update(version=16,baseline='output/v15-w05-net-length/recognition.json',
        revision_type='length_audit_user_decisions_and_uniform_W08_R_thickness',manual_corrections=events)
    parent=next(g for g in result['wall_groups'] if g['id']=='W08')
    parent.update(current_extent_box=[244,464.5,719,491],current_extent_revision=16,
        current_extent_note='Metadata only; W08-R uniform thickness supersedes V8 protruding corner. Source snapshot unchanged.')
    decisions=dict(A1=dict(status='resolved',wall_id='W08-L',start='N04 inner face',end='existing split at x329',deduct_W14=False),
        A2=dict(status='resolved',wall_id='W08-R',uniform_thickness_px=y2-y1,keep_right_x=x2,shorten_length=False),
        B1=dict(status='resolved',wall_id='W20',action='keep_exactly_unchanged'),
        C1=dict(status='resolved',wall_id='W01',start='N04 inner face',right='existing x363',confirm_1200=False))
    result['length_audit_confirmation']=dict(source='user_conversation',raw_reply=RAW,decisions=decisions,
        numeric_lengths_confirmed=False,pixel_scale_changed=False,
        room_model_note='W14 affects faces differently; this revision does not assign rooms or calculate room areas.')
    result['calibration'].update(pixel_geometry_revision=16,unchanged_pixel_geometry=False,
        geometry_change='Only W08-R right-end protrusions removed; body thickness26.5px and full x span retained.')
    previous=result['metric_geometry_candidate'];geometry=metric_geometry(result,result['calibration']['scales'])
    geometry.update(unit_confirmed=True,status=previous['status'])
    for q in geometry['walls']:
        oldq=next(w for w in previous['walls'] if w['id']==q['id'])
        q.update({k:v for k,v in oldq.items() if k not in ('box_mm_candidate','polygon_mm_candidate')})
        current=walls[q['id']]
        q.update({k:v for k,v in current.items() if k.startswith('length')})
    result['metric_geometry_candidate']=geometry
    assoc=result['dimension_associations'];result['dimension_associations_history_v15']=copy.deepcopy(assoc)
    assoc['faces'],assoc['corners']=binding.material_catalog(result)
    faces={f['id']:f for f in assoc['faces']};changes=[]
    def refresh(selected,point,axis):
        if selected is None:return None
        oldid=selected['face_id']
        if selected['object_id']=='W08-R':
            choices=[f for f in faces.values() if f['object_id']=='W08-R' and f['axis']==axis
                     and abs(f['coordinate_px']-selected['coordinate_px'])<=4]
        else:
            choices=[faces[oldid]] if oldid in faces else []
        new=binding.match_endpoint(point,axis,choices)['selected']
        if new is None:return None
        # Keep decision metadata, refresh coordinates, anchors, vertex references and score.
        return {**selected,**new,'geometry_rechecked_version':16}
    for record in assoc['measurements']:
        modified=False
        for i,endpoint in enumerate(record['endpoints']):
            point=record['tick_endpoints_px'][i];selected=endpoint['selected']
            affected=selected and selected['object_id']=='W08-R'
            if affected:
                endpoint['selected']=refresh(selected,point,record['axis']);modified=True
                if endpoint['selected'] is None:
                    endpoint['status']='unmatched'
                    endpoint['reasons']=sorted(set(endpoint['reasons']+['missing_wall_face']))
            elif selected:
                selected['coplanar_face_refs']=[f for f in selected.get('coplanar_face_refs',[]) if f in faces]
            alternatives=[]
            for alt in endpoint['alternatives']:
                if alt['object_id']=='W08-R':
                    alt=refresh(alt,point,record['axis']);modified=True
                else:alt['coplanar_face_refs']=[f for f in alt.get('coplanar_face_refs',[]) if f in faces]
                if alt:alternatives.append(alt)
            endpoint['alternatives']=alternatives
        if modified:
            record['geometry_rechecked_version']=16;changes.append(record['id'])
            selected=[e['selected'] for e in record['endpoints']]
            if len(selected)==2 and all(selected):
                span=abs(selected[1]['coordinate_px']-selected[0]['coordinate_px'])
                mm=span*result['calibration']['scales'][record['axis']]['mm_per_pixel']
                record.update(associated_span_px=round(span,3),associated_span_mm_candidate=round(mm,2))
                if record['value_mm'] is not None:record['residual_mm']=round(record['value_mm']-mm,2)
            else:
                for key in ('associated_span_px','associated_span_mm_candidate','residual_mm'):record.pop(key,None)
            record['geometry_binding_status']='rechecked_candidate_not_confirmed'
    assoc.update(baseline=result['baseline'],geometry_source_label='V16',
                 status='W08_R_geometry_rechecked_prior_semantic_decisions_preserved')
    result['length_audit_confirmation']['rechecked_measurement_ids']=changes
    return result


def export():
    source=ROOT/'output/v15-w05-net-length';out=ROOT/'output/v16-length-confirmed'
    baseline=json.loads((source/'recognition.json').read_text());result=apply(baseline)
    out.mkdir(parents=True,exist_ok=True)
    repairs=cv2.imread(str(source/'wall-additions.png'),0)
    union=wall_mask(result['walls'],(result['image_size'][1],result['image_size'][0]))|repairs
    old=cv2.imread(str(source/'wall-union.png'),0)
    allowed=np.zeros_like(old);cv2.rectangle(allowed,(694,461),(719,495),255,-1)
    assert not np.any((old!=union)&(allowed==0))
    assert not np.any(union>old)
    assert np.count_nonzero(old!=union)>0
    cv2.imwrite(str(out/'wall-union.png'),union);shutil.copy2(source/'wall-additions.png',out/'wall-additions.png')
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    draw_overlay(out,result)
    binding.COLORS.update(reference_only='#899ba8',confirmed_interpretation='#75d5f6',user_confirmed_segment_length='#75d5f6')
    binding.REASONS['historical_edge_dependency']='旧转角参考'
    binding.render(out,result,result['dimension_associations'],out)
    for name,offset in [('structure',95),('overlay',95),('dimensions',95),('calibration-overlay',130),('association-overlay',150)]:
        im=Image.open(out/f'{name}.png');dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,offset-2),fill='#101921')
        dr.text((22,12),'V16 窗内侧计长；W08-R右端厚度与主体统一',font=font(24),fill='white')
        dr.text((22,51),'W08-L不扣W14；W20保持；W01扣窗侧厚度。长度为估算，口径已确认。',font=font(18),fill='#c8dce9')
        if offset>=130:dr.text((22,89),'W05≈829、厚130与W11-R=2140等既有数据保留；未进行房间面积计算。',font=font(17),fill='#ffd16f')
        for wid,y in [('W01',135),('W08-L',515)]:
            w=next(w for w in result['walls'] if w['id']==wid);a,b=w['length_span_x_px'];yy=y+offset
            dr.line((a,yy,b,yy),fill='#75d5f6',width=3)
            for x in (a,b):dr.line((x,yy-5,x,yy+5),fill='#75d5f6',width=2)
            dr.text((b+14,yy-12),f"{wid} ≈{w['length_mm_estimate_rounded']} mm",font=font(16),fill='#75d5f6')
        im.save(out/f'{name}.png')
    original=Image.open(source/'structure.png').crop((0,95,1574,1034))
    revised=Image.open(out/'structure.png').crop((0,95,1574,1034))
    regions=[('A1 W08-L：窗内侧起算，不扣W14',(210,425,530,585)),
             ('A2 W08-R：保留右端，厚度统一',(590,430,745,515)),
             ('B1 W20：保持不动',(845,420,950,515)),
             ('C1 W01：扣窗侧厚度',(210,125,565,245))]
    sheet=Image.new('RGB',(1250,1010),'#101921');dr=ImageDraw.Draw(sheet)
    for i,(title,region) in enumerate(regions):
        top=i*250
        dr.text((18,top+8),title,font=font(22),fill='white')
        for j,(im,label) in enumerate([(original,'V15'),(revised,'V16')]):
            tile=im.crop(region)
            factor=min(530/tile.width,195/tile.height)
            tile=tile.resize((round(tile.width*factor),round(tile.height*factor)))
            sheet.paste(tile,(20+j*620,top+45));dr.text((545+j*620,top+50),label,font=font(20),fill='#75d5f6')
    sheet.save(out/'confirmation-details.png')
    for name,data in [('recognition',result),('dimension-associations',result['dimension_associations']),('calibration',result['calibration']),('wall-corrections',result['manual_corrections']),('length-confirmations',result['length_audit_confirmation'])]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    summary=dict(version=16,W08_L_estimated_mm=next(w for w in result['walls'] if w['id']=='W08-L')['length_mm_candidate'],
        W01_estimated_mm=next(w for w in result['walls'] if w['id']=='W01')['length_mm_candidate'],
        W08_R_uniform_thickness_px=26.5,W08_R_right_x=719,W20_unchanged=True,
        removed_corner_material_pixels=int(np.count_nonzero(old!=union)),active_walls=len(result['walls']))
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    (out/'review.md').write_text('''# V16 长度口径答复落实

- A1：W08-L从N04窗内侧x=250.5计至原分界x=329，不扣W14；长度约845mm，估算待确认。房间归属仍待确认，不据此计算房间面积。
- A2：W08-R保留x329–719完整长度，约4198mm；右端上下凸出取消，统一y464.5–491、厚26.5px。厚度沿用主体像素值，未新增毫米实测确认；不采用原审核3929mm缩短建议。
- B1：W20完全保持，不采用1243mm建议。
- C1：W01从N04窗内侧x=250.5计至原右端x=363，约1211mm估算待确认；不另扣右端2px，不自动确认为1200mm。

W08-L/W01仅改长度统计范围，实体几何保留。W08-R修改实体轮廓，右端位置、共用属性、房间待确认状态和父子关系保留；父墙组范围元数据已同步。旧凸角轮廓在历史记录中保留。比例、原始OCR、尺寸数字确认、W05/W19与W11-R=2140等保持。

毫米候选及墙边/顶点目录已刷新，涉及W08-R的端点和备选重新检查；不把口径确认当成所有数值和像素坐标确认。四个审核问题均已落实。

[前后局部图](confirmation-details.png) · [完整叠加图](association-overlay.png) · [最新数据](recognition.json) · [确认依据](length-confirmations.json)

复现：`.venv312/bin/python scripts/apply_length_audit_confirmations.py`。输入冻结V15结果，输出独立V16，不覆盖历史审核材料。
''')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':export()
