"""V21: one dimension-constrained local metric frame for bathroom and dry zone.

Source pixels and active walls stay frozen. Candidate metric walls, closures,
room polygons and areas are solved together instead of editing area labels alone.
"""
import copy,json,shutil
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from calibrate_dimensions import font
from partition_floor_regions import partition,draw_plan

ROOT=Path(__file__).resolve().parents[1]
FRAME='BATH-DRY-LOCAL-MM'


def solve(baseline):
    result=copy.deepcopy(baseline);model=result['floor_plan_candidate']
    sx=1720/160;core=3050;bottom=3330;scale_y=core/(464.5-182)
    def x(px):return (px-719)*sx
    def y(py):return (py-182)*scale_y if py<=464.5 else core+(py-464.5)*280/26
    def box(coords):a,b,c,d=coords;return [x(a),y(b),x(c),y(d)]
    walls=[]
    by={w['id']:w for w in baseline['walls']}
    for wid in ['W17','W19','W05','W20','W23']:
        q=dict(id=wid,box=box(by[wid]['box']),source_wall_id=wid,status='local_metric_candidate_not_active_pixel_geometry')
        if wid=='W19':
            q.update(box=[1720,0,x(905.5),1960],length_mm_candidate=1960,length_deduction_mm_confirmed=130,length_deduction_wall_id='W05')
        if wid=='W05':
            q.update(box=[x(802),1960,x(905.5),2090],thickness_mm_confirmed=130,length_span_mm=[x(802),1720],length_mm_candidate=1720-x(802))
        if wid=='W20':q.update(box=[1720,2090,x(905.5),bottom],length_mm_candidate=1240)
        walls.append(q)
    portal_left=x(706.5);portal_top=y(391);portal_bottom=core
    envelope=[[0,0],[1720,0],[1720,bottom],[0,bottom],[0,portal_bottom],
              [portal_left,portal_bottom],[portal_left,portal_top],[0,portal_top]]
    slit=dict(id='CL-BATH-SLIT-MM',box=[x(694),y(341),0,y(349)],counts_as_wall=False,
              basis='V18 accepted floor-only seal; not a confirmed door opening')
    local_input=dict(walls=walls,wall_repairs=[],windows=[],calibration=dict(scales={a:dict(mm_per_pixel=1) for a in ['x','y']}))
    local_config=dict(outer_envelope=dict(polygon_px=envelope),closure_exclusions=[slit],
        virtual_boundaries=[dict(id='VB-BATH-DRY-MM',axis='y',coordinate_px=1960,span_px=[0,x(802)],review_id='U1')],
        rooms=[dict(id='ROOM-02',name='卫生间',seed_px=[800,900]),dict(id='ROOM-03',name='干区/过道',seed_px=[400,2600])])
    local_model,_=partition(local_input,local_config)
    regions=[]
    for q in local_model['rooms']:
        regions.append(dict(id=q['id'],name=q['name'],frame_id=FRAME,
            rings_mm=[dict(role=r['role'],points_mm=r['points_px'],signed_area_mm2=r['signed_area_px2']) for r in q['rings']],
            area_mm2=q['area_px2'],floor_area_m2_candidate=q['floor_area_m2_candidate'],status='unified_local_metric_candidate_pending_plane_confirmation'))
    ledger=copy.deepcopy(local_model['area_ledger'])
    walls_by_id={w['id']:w for w in walls}
    constraints=[
        dict(id='NET-WIDTH',value_mm=1720,source=['S69','S70','S71'],status='user_identified_net_dimension',residual_mm=0),
        dict(id='NET-BATH-HEIGHT',value_mm=1960,source=['S39'],status='user_confirmed_numeric_candidate_wall_plane_assignment',residual_mm=0),
        dict(id='W05-THICKNESS',value_mm=130,source='user W05 thickness',status='user_confirmed',residual_mm=0),
        dict(id='CORE-HEIGHT',value_mm=3050,source=['S23','S24'],status='candidate_coplanar_transfer_from_bedroom_top_and_W08_upper_to_W09_upper',residual_mm=0),
        dict(id='LOWER-BAND',value_mm=280,source=['S46','S47'],status='numeric_confirmed_specific_plane_pair_candidate',residual_mm=0)]
    endpoint=dict(dimension_id='S39',value_mm=1960,detected_ticks_px=[[1508,180],[1508,362]],
        tick_span_px=182,tick_span_mm_at_v6_scale=182*baseline['calibration']['scales']['y']['mm_per_pixel'],
        upper=dict(candidate_wall_ids=['W03','W04'],face='lower_interior_coplanar_face',image_face_y_px=182,tick_offset_px=2,metric_y_mm=0),
        lower=dict(candidate_wall_id='W05',face='upper_bathroom_side',image_face_y_px=335.92012655803364,
            original_white_edge_y_px=[339,340],tick_offset_px=335.92012655803364-362,metric_y_mm=1960,
            projected_candidate_y_px=182+1960/scale_y),
        status='upper_supported_lower_semantic_assignment_candidate_no_coincident_current_pixel_face',
        exact_pixel_endpoint_confirmation=False)
    issues=[dict(id='U1',title='1960下端未对上当前W05上边',status='needs_plane_assignment_confirmation',
        finding='Upper tick y180 is within2px of top inner wall y182. Lower tick y362 has no current W05 horizontal face there; W05 top is335.9201. Original white lines are339/340 and348.',
        recommendation='Use top interior plane Y0 and proposed W05 upper face Y1960 in local metric frame; keep source pixels and expose displacement instead of changing global scale.'),
      dict(id='U2',title='旧150与已确认130冲突，干区主体应为960',status='legacy_chain_conflict_kept_reference_only',
        finding='Old chain1960+150+940=3050. Confirmed W05 thickness130 gives1960+130+960=3050; do not impose150 and940 simultaneously.',
        recommendation='Keep130; use960 as derived candidate dry core depth. Legacy150/940 remain historical references, not confirmed current walls.'),
      dict(id='U3',title='毫米墙长变化与干区下界口径',status='metric_candidate_requires_review_pixel_B1_preserved',
        finding='W19 local length becomes1960; W20 fromY2090 to3330 becomes1240. Pixel W20 and its lower-face boundary remain unchanged; its old1522.78mm was an image estimate.',
        recommendation='Preserve accepted B1 lower boundary at W20/W09 lower plane, including280mm passage band. Dry main footprint includes side passage and half bedroom threshold, not simply1720*960.')]
    layout=dict(frame_id=FRAME,unit='mm',status='locally_consistent_candidate_global_registration_pending',
        origin=dict(description='Top inner wall plane and W17 right-side plane intersect',image_anchor_px=[719,182]),
        axis_directions=dict(x='right',y='down'),constraints=constraints,endpoint_audit=endpoint,
        projection=dict(x_mm_per_image_px=sx,y_core_mm_per_image_px=scale_y,
            image_y_knots=[182,464.5,490.5],local_y_knots_mm=[0,3050,3330],
            purpose='local evidence projection only; not a replacement global image scale'),
        walls_mm=walls,analysis_closures_mm=[slit],rooms=regions,area_ledger=ledger,
        dimension_planes_mm=dict(top_inner=0,bathroom_bottom_W05_upper=1960,W05_lower=2090,
            dry_core_bottom_W09_upper=3050,dry_zone_boundary_W20_lower=3330),
        floor_explanation=dict(net_width_mm=1720,left_passage_width_mm=x(802),W05_net_width_mm=x(879)-x(802),
            dry_core_depth_mm=960,dry_lower_band_mm=280,open_passage_depth_mm=1370,
            half_bedroom_threshold_width_mm=-portal_left,half_bedroom_threshold_length_mm=portal_bottom-portal_top,
            formula='(1720*1370 - 827.75*130 + 134.375*793.53982300885)/1000000'),
        conflicts=issues,
        door_policy='D02 remains symbol reference only; keep W17 and accepted analysis slit closure; no opening cut or door width confirmed.',
        unchanged_global_geometry=True)
    model['unified_wet_area_layout']=layout
    for room in model['rooms']:
        if room['id'] not in ['ROOM-02','ROOM-03']:continue
        solved=next(q for q in regions if q['id']==room['id'])
        room['area_before_v21_m2']=room['floor_area_m2_candidate']
        room['floor_area_m2_candidate']=solved['floor_area_m2_candidate']
        room['area_basis']='shared_local_dimension_constrained_metric_polygon'
        room['status']='unified_local_metric_candidate_pending_plane_confirmation'
        room['area_consistency_status']='metric_area_matches_authoritative_local_rings_source_pixel_rings_are_legacy'
        room['metric_outline_local_mm']=dict(frame_id=FRAME,rings=copy.deepcopy(solved['rings_mm']),area_m2=solved['floor_area_m2_candidate'])
        room['numeric_area_confirmed']=False;room['metric_review_ids']=['U1','U2','U3']
        for ring in room['rings']:ring['metric_coordinate_basis']='legacy_uniform_image_scale_not_authoritative_for_wet_zone'
    for group in model['reporting_groups']:
        group['floor_area_m2_candidate']=sum(q['floor_area_m2_candidate'] for q in model['rooms'] if q['id'] in group['room_ids'])
    model['reported_area_summary']=dict(total_room_area_m2_candidate=sum(q['floor_area_m2_candidate'] for q in model['rooms']),
        basis='unified_local_wet_zone_metric_polygons_plus_other_four_room_image_estimates',
        local_wet_zone_geometry_conserved=True,whole_plan_metric_layout_unified=False,
        image_scale_total_room_area_m2_candidate=model['area_ledger']['assigned_floor_area_m2_candidate'])
    model['metric_layout_status']='bathroom_and_dry_zone_share_consistent_local_metric_frame_candidate_rest_not_rebuilt'
    model['limitations'].append('V21 supersedes V20 isolated bathroom rectangle with one shared bathroom/dry metric frame. Global image rings remain historical; U1-U3 plane and chain conflicts need review.')
    result.update(version=21,baseline='output/v20-bathroom-dimensions/recognition.json',revision_type='local_bathroom_dry_metric_layout_and_1960_endpoint_audit')
    for d in result['dimensions']:
        if d['id']=='S39':d['room_endpoint_audit']=copy.deepcopy(endpoint)
    result['dimension_associations_history_v20']=copy.deepcopy(result['dimension_associations'])
    a=next(q for q in result['dimension_associations']['measurements'] if q['id']=='S39')
    a['room_metric_binding_candidate']=dict(frame_id=FRAME,axis='y',start_plane='top_inner',end_plane='W05_upper',
        coordinate_mm=[0,1960],pixel_binding_confirmed=False,review_ids=['U1'])
    binding=next(q for q in result['calibration']['dimension_bindings'] if q['dimension_id']=='S39')
    binding['applicability_history_before_v21']=copy.deepcopy(binding.get('applicability'))
    binding['applicability']=copy.deepcopy(next(d for d in result['dimensions'] if d['id']=='S39')['applicability'])
    binding['room_endpoint_audit']=copy.deepcopy(endpoint)
    return result


def export():
    source=ROOT/'output/v20-bathroom-dimensions';out=ROOT/'output/v21-wet-metric-layout'
    baseline=json.loads((source/'recognition.json').read_text());result=solve(baseline)
    model=result['floor_plan_candidate'];layout=model['unified_wet_area_layout']
    raw=cv2.imread(baseline['image']);hsv=cv2.cvtColor(raw,cv2.COLOR_BGR2HSV)
    neutral=(hsv[:,:,1]<85)&(hsv[:,:,2]>90)
    observed=[dict(y_px=row,neutral_pixels=int(neutral[row,802:879].sum())) for row in range(328,379) if neutral[row,802:879].sum()>35]
    layout['endpoint_audit']['raw_image_edge_evidence']=dict(roi_px=[802,328,879,379],saturation_max=85,value_min=90,minimum_neutral_pixels=36,rows=observed)
    shutil.copytree(source,out,dirs_exist_ok=True);shutil.copy2(source/'review.md',out/'historical-v20-review.md')
    # Render the source-image projection of the candidate wall positions separately from active geometry.
    display=copy.deepcopy(result);walls={w['id']:w for w in display['walls']};projection=layout['projection'];sy=projection['y_core_mm_per_image_px']
    top=182+1960/sy;bottom=182+2090/sy
    walls['W05']['box']=[802,top,905.5,bottom];walls['W19']['box'][3]=top;walls['W20']['box'][1]=bottom
    cfg=copy.deepcopy(model['assumptions']);next(b for b in cfg['virtual_boundaries'] if b['id']=='VB-BATH-DRY')['coordinate_px']=top
    display_model,grid=partition(display,cfg)
    authoritative={r['id']:r for r in model['rooms']}
    for q in display_model['rooms']:
        q.update(color=authoritative[q['id']]['color'],label_px=authoritative[q['id']]['label_px'],name=authoritative[q['id']]['name'],
            floor_area_m2_candidate=authoritative[q['id']]['floor_area_m2_candidate'])
    plan=draw_plan(display,display_model,grid);dr=ImageDraw.Draw(plan)
    dr.rectangle((0,0,plan.width,138),fill='#101921')
    dr.text((22,12),'V21 卫生间与干区：同一毫米布局候选，1960端点待核对',font=font(24),fill='white')
    dr.text((22,51),'卫生间3.37㎡；干区/过道约2.36㎡。青线是候选墙边投影，灰白底图为旧位置。'.replace('㎡','平方米'),font=font(17),fill='#c8dce9')
    dr.text((22,89),'此图为局部毫米方案投影，不覆盖原图或活动墙；其余房间仍沿用像素估算。',font=font(18),fill='#ffd16f')
    for yy in [top,bottom]:dr.line((802,yy+140,906,yy+140),fill='#67e8f9',width=3)
    plan.save(out/'room-overlay.png')
    # Dimension-driven schematic, exactly proportional within the shared local frame.
    sheet=Image.new('RGB',(1120,840),'#101921');sd=ImageDraw.Draw(sheet);scale=.18;ox=100;oy=105
    def pt(p):return (ox+p[0]*scale,oy+p[1]*scale)
    sd.text((18,12),'卫生间 / 干区统一局部毫米布局（候选）',font=font(25),fill='white')
    for wall in layout['walls_mm']:
        a,b,c,d=wall['box'];sd.rectangle((*pt([a,b]),*pt([c,d])),fill='#3d5261',outline='#8ba1b0')
    for room in layout['rooms']:
        col='#a78bfa' if room['id']=='ROOM-02' else '#2dd4bf'
        for ring in room['rings_mm']:sd.polygon([pt(p) for p in ring['points_mm']],fill=col,outline='white')
    for yy,title in [(0,'顶墙内边 Y=0'),(1960,'W05上边 Y=1960'),(2090,'W05下边 Y=2090'),(3050,'W09上边 Y=3050'),(3330,'干区下界 Y=3330')]:
        sd.line((pt([0,yy])[0],pt([0,yy])[1],600,pt([0,yy])[1]),fill='#c8dce9',width=1)
        sd.text((610,pt([0,yy])[1]-8),title,font=font(18),fill='#c8dce9')
    sd.text((120,250),'卫生间 1720 × 1960',font=font(19),fill='#101921');sd.text((145,285),'3.3712 m2',font=font(23),fill='#101921')
    sd.text((110,555),'干区/过道 ≈2.3554 m2',font=font(19),fill='#101921')
    sd.text((610,260),'确认厚130；旧图150仅参考',font=font(18),fill='#ffd16f')
    sd.text((610,310),'主体净深：3050-1960-130=960',font=font(18),fill='#ffd16f')
    sd.text((610,355),'按既定B1保留额外280过道带',font=font(18),fill='#ffd16f')
    sd.text((18,770),'W05局部净宽827.75；左侧开放通道892.25；地面含已接受的半个卧室门槛。',font=font(17),fill='#c8dce9')
    sd.text((18,805),'3050共面转移及280端点配对仍为候选；不把本图当作全部已确认的实测布局。',font=font(17),fill='#ffd16f')
    sheet.save(out/'metric-layout.png')
    original=Image.open(result['image']).convert('RGB');annotated=original.copy();ad=ImageDraw.Draw(annotated)
    for yy,text,col in [(180,'1960上刻度 y180','#75d5f6'),(362,'1960下刻度 y362','#ff647c'),
                        (335.92012655803364,'当前W05上边 y335.92','#ffb366'),(top,'候选W05上边 y363.54','#2dd4bf')]:
        ad.line((719,yy,950 if yy==top else 1508,yy),fill=col,width=2)
        text_y=190 if yy==180 else 340 if yy==362 else 308 if yy==335.92012655803364 else 377
        ad.text((1000,text_y),text,font=font(17),fill=col)
    annotated.crop((680,145,1525,400)).resize((1183,357)).save(out/'U1-endpoints.png')
    comparison=Image.new('RGB',(1100,410),'#101921');cd=ImageDraw.Draw(comparison)
    cd.text((18,12),'U2 旧尺寸链与当前确认不能同时成立',font=font(25),fill='white')
    for i,(text,col) in enumerate([('旧参考：1960 + 150 + 940 =3050','#ffb366'),('候选方案：1960 + 130 + 960 =3050','#75d5f6'),
        ('W05厚130优先，940不能继续作为现状干区净深。','#ffd16f'),('推荐：保留130，干区主体深960为派生候选。','#c8dce9'),
        ('3050来自卧室同高墙边的共面转移，仍需核对该关联。','#c8dce9')]):cd.text((22,85+i*56),text,font=font(22),fill=col)
    comparison.save(out/'U2-dimension-chain.png')
    candidate_crop=plan.crop((700,140+325,950,140+510)).resize((500,370));source_crop=original.crop((700,325,950,510)).resize((500,370))
    card=Image.new('RGB',(1100,455),'#101921');cd=ImageDraw.Draw(card)
    cd.text((18,10),'U3 W20毫米候选改变，但底边与B1口径保留',font=font(24),fill='white')
    card.paste(source_crop,(18,65));card.paste(candidate_crop,(570,65));cd.text((18,40),'原图 / 原墙位',font=font(17),fill='#c8dce9');cd.text((570,40),'候选投影：W05下边移动，W20下界不动',font=font(17),fill='#75d5f6')
    card.save(out/'U3-dry-boundary.png')
    # Report an authoritative local-frame feature collection; other four areas stay unchanged estimates.
    features=[]
    for q in layout['rooms']:
        features.append(dict(type='Feature',properties=dict(room_id=q['id'],name=q['name'],frame_id=FRAME,floor_area_m2_candidate=q['floor_area_m2_candidate']),
            geometry=dict(type='Polygon',coordinates=[r['points_mm'] for r in q['rings_mm']])))
    polygons=json.loads((source/'room-polygons-mm.json').read_text())
    for f in polygons['features']:
        if f['properties']['id'] in ['ROOM-02','ROOM-03']:
            f['properties'].update(status='legacy_global_image_geometry_superseded_by_unified_local_frame',
                authoritative_frame_id=FRAME,authoritative_area_m2=authoritative[f['properties']['id']]['floor_area_m2_candidate'])
    for name,data in [('recognition',result),('floor-regions',model),('wet-area-metric-layout',layout),('dimension-associations',result['dimension_associations']),
        ('calibration',result['calibration']),('endpoint-audit',layout['endpoint_audit']),('metric-conflicts',layout['conflicts']),
        ('wet-area-polygons-mm',dict(type='FeatureCollection',coordinate_system=FRAME,features=features)),('room-polygons-mm',polygons)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    four=next(g for g in model['reporting_groups'] if len(g['room_ids'])==4)
    (out/'requested-area-summary.json').write_text(json.dumps(four,ensure_ascii=False,indent=2))
    lines=['# V21 1960端点核对与卫生间/干区统一毫米候选','',
      '本轮将卫生间与干区放进同一局部毫米坐标系，并从闭合毫米多边形重新算面积。方案有U1～U3冲突待确认，不把候选毫米墙位写回原图活动墙。','',
      '![局部毫米布局](metric-layout.png)','',
      '| 区域 | V20报告㎡ | V21统一局部毫米候选㎡ |','| --- | ---: | ---: |',
      '| 卫生间 | 3.3712 | 3.3712 |',f"| 干区/过道 | 2.8641 | {layout['rooms'][1]['floor_area_m2_candidate']:.4f} |",'',
      f"两区合计约{sum(q['floor_area_m2_candidate'] for q in layout['rooms']):.4f}㎡；四区（次卧、餐厅/玄关、厨房、干区/过道）约{four['floor_area_m2_candidate']:.4f}㎡。其余四房间面积未改。",'',
      '## U1 1960端点对应哪条边','', '![U1](U1-endpoints.png)','',
      '上刻度y180与顶墙内面y182相差2px，支持对应W03/W04下侧内边；下刻度y362附近没有当前W05边，当前W05上边y335.9201，原白线y339/340和348。刻度跨度182px按原比例约1958.63mm，比例基本吻合，问题是下墙边没有与标注关联。',
      '', '建议以顶墙内边为Y0，将W05卫生间侧上边作为Y1960；候选投影y≈363.54，与当前墙位差约27.62px。下端的物理墙边指认仍是候选，需要你确认。','',
      '## U2 130 / 150 / 940冲突','', '![U2](U2-dimension-chain.png)','',
      '保留W05厚130确认。旧参考1960+150+940=3050；新方案1960+130+960=3050。不能同时把130、150、940全当现状实测约束。3050取自已确认卧室净深并沿当前共面顶边/底边转移；这一共面转移并非用户单独确认的新净尺寸。', '',
      '## U3 干区下界和墙长变化','', '![U3](U3-dry-boundary.png)','',
      '按已接受B1/F2保留下界至W20/W09下侧平面，局部Y3330=3050+280，不擅自改到上侧Y3050。W05下边Y2090，W20局部长度1240，W19局部长度1960；这些取代的是旧比例估计，不覆盖原活动墙，也不意味着新墙长已确认。', '',
      '干区不是1720×960矩形：左侧892.25宽通道可从Y1960延续，右侧827.75宽区域扣掉W05厚130；下部含280通道带，并按原方案计半个卧室门槛。因此面积=(1720×1370−827.75×130＋134.375×793.539823)/1000000≈2.355424㎡。', '',
      'D02继续只保留符号参考，不切W17；W17/W23的既有分析残缝闭合仍保留。局部坐标由宽1720、净高1960、厚130、共面3050和下带280构成，未把150/940恢复为墙体。', '',
      '## 数据与检查','',
      '共享局部frame_id为BATH-DRY-LOCAL-MM；两房间、W05/W19/W20候选及候选封口使用同一单位和原点。局部闭环面积与单元账目一致，面积无重叠；原像素环、V6毫米变换、实体墙及原图掩膜保留为历史来源，不能将其与新局部环混为一个全局模型。', '',
      f"六区报告合计约{model['reported_area_summary']['total_room_area_m2_candidate']:.4f}㎡，其中卫生间/干区为局部统一毫米方案，其余区域仍按原图像估计；这还不是全屋统一毫米布局。原图像area_ledger仍仅用于历史图像收支。", '',
      '[候选投影总图](room-overlay.png) · [统一局部毫米数据](wet-area-metric-layout.json) · [闭合毫米多边形](wet-area-polygons-mm.json) · [最新数据](recognition.json)', '',
      '复现：`.venv312/bin/python scripts/reconcile_wet_area_layout.py`。原实体墙、门窗、父组与掩膜不变；原有130、2140等确认保留，原始OCR保持。']
    (out/'review.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(bathroom_m2=layout['rooms'][0]['floor_area_m2_candidate'],dry_m2=layout['rooms'][1]['floor_area_m2_candidate'],
        four_zone_m2=four['floor_area_m2_candidate'],six_zone_report_m2=model['reported_area_summary']['total_room_area_m2_candidate'],
        projected_W05_upper_y_px=top,projected_W05_lower_y_px=bottom,local_ledger=layout['area_ledger']),ensure_ascii=False,indent=2))


if __name__=='__main__':export()
