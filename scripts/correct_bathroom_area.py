"""Use the user's bathroom net dimensions, preserving the conflicting image model."""
import copy,json,shutil
from pathlib import Path
from PIL import Image,ImageDraw
from calibrate_dimensions import font
from partition_floor_regions import partition,draw_plan

ROOT=Path(__file__).resolve().parents[1]
VALUES={'S69':430,'S70':540,'S71':750,'S39':1960}


def correct(baseline):
    result=copy.deepcopy(baseline);result.update(version=20,baseline='output/v19-secondary-bedroom/recognition.json',
        revision_type='bathroom_area_from_user_identified_net_dimensions')
    model=result['floor_plan_candidate'];room=next(q for q in model['rooms'] if q['id']=='ROOM-02')
    old_area=room['floor_area_m2_candidate'];width=sum(VALUES[k] for k in ['S69','S70','S71']);height=VALUES['S39'];area=width*height/1e6
    evidence=dict(source='user_annotated_image',reference='references/rooms/bathroom-net-dimensions.png',
        raw_reply='卫生间尺寸有点问题应该是我蓝框标出来的尺寸出的面积，2.86是怎么算出来的',
        dimension_values_mm=VALUES,width_components_dimension_ids=['S69','S70','S71'],height_dimension_id='S39',
        net_width_mm=width,net_height_mm=height,formula='(430+540+750)*1960/1000000',area_m2_from_dimensions=area,
        prior_image_scale_area_m2=old_area,area_difference_m2=area-old_area,
        priority='user_identified_net_dimensions_over_uniform_image_scale',
        physical_wall_geometry_changed=False,global_scale_changed=False,
        exact_pixel_endpoints_confirmed=False,
        image_geometry_conflict='Image boundary top y182 to W05 upper y335.9201 implies about1656mm height; annotation says1960mm. Reconciled metric layout remains pending.')
    room.update(floor_area_m2_candidate=area,image_scale_floor_area_m2_candidate=old_area,
        area_basis='rectangle_from_user_identified_net_dimensions',status='dimension_driven_area_image_geometry_conflict',
        net_dimensions_mm=dict(width=width,height=height),dimension_area_evidence=evidence,
        numeric_area_confirmed=False,dimension_values_confirmed=True,
        area_consistency_status='dimension_area_does_not_match_unadjusted_image_scaled_rings',
        metric_outline_local_mm=dict(coordinate_system='room_local_top_left_mm_y_down',
            rings=[[[0,0],[width,0],[width,height],[0,height],[0,0]]],area_m2=area,
            status='net_rectangle_from_user_dimensions_not_registered_to_global_metric_layout'))
    for ring in room['rings']:ring['metric_coordinate_basis']='legacy_uniform_image_scale_not_dimension_corrected'
    model.update(bathroom_area_correction=evidence,
        area_ledger_basis='unchanged_image_scale_geometry_ledger_not_current_reported_area_total',
        metric_layout_status='bathroom_dimension_constraint_conflicts_with_image_layout_reconciliation_pending')
    for group in model['reporting_groups']:
        group['floor_area_m2_candidate']=sum(q['floor_area_m2_candidate'] for q in model['rooms'] if q['id'] in group['room_ids'])
    model['reported_area_summary']=dict(total_room_area_m2_candidate=sum(q['floor_area_m2_candidate'] for q in model['rooms']),
        image_scale_total_room_area_m2_candidate=model['area_ledger']['assigned_floor_area_m2_candidate'],
        basis='mixed_dimension_driven_bathroom_and_image_estimated_other_rooms_not_unified_metric_geometry',
        discrepancy_m2=area-old_area,is_geometry_conserved_total=False)
    model['limitations'].append('Bathroom uses1720x1960mm net dimensions. Its global image-scaled rings and image area ledger remain historical and conflict; no whole-plan metric geometry reconciliation has been performed.')
    for dimension in result['dimensions']:
        if dimension['id'] not in VALUES:continue
        dimension['confirmation_history_v19']=copy.deepcopy(dimension.get('confirmation'))
        dimension['confirmation']=dict(status='user_confirmed_numeric',value_mm=VALUES[dimension['id']],
            source=evidence['reference'],endpoint_binding_confirmed=False)
        if dimension['id']=='S39':
            dimension['applicability_history_v19']=copy.deepcopy(dimension['applicability'])
            dimension['applicability']=dict(status='current_room_area_constraint',use_as_current_wall_constraint=False,
                use_as_room_area_constraint=True,room_id='ROOM-02',reason='latest_user_identifies_1960_as_bathroom_net_height',source=evidence['reference'])
    result['dimension_associations_history_v19']=copy.deepcopy(result['dimension_associations'])
    for record in result['dimension_associations']['measurements']:
        if record['dimension_id'] not in VALUES:continue
        record['numeric_confirmed']=True
        record['room_dimension_constraint']=dict(room_id='ROOM-02',role='net_height' if record['dimension_id']=='S39' else 'net_width_component',
            value_mm=VALUES[record['dimension_id']],semantic_confirmed=True,exact_pixel_binding_confirmed=False)
        if record['dimension_id']=='S39':
            record['applicability']=copy.deepcopy(next(d for d in result['dimensions'] if d['id']=='S39')['applicability'])
            record['status']='user_confirmed_room_dimension'
    return result


def export():
    source=ROOT/'output/v19-secondary-bedroom';out=ROOT/'output/v20-bathroom-dimensions'
    baseline=json.loads((source/'recognition.json').read_text());result=correct(baseline);model=result['floor_plan_candidate'];evidence=model['bathroom_area_correction']
    shutil.copytree(source,out,dirs_exist_ok=True);shutil.copy2(source/'review.md',out/'historical-v19-review.md')
    _,grid=partition(baseline,model['assumptions']);im=draw_plan(result,model,grid);dr=ImageDraw.Draw(im)
    dr.rectangle((0,0,im.width,138),fill='#101921')
    dr.text((22,12),'V20 卫生间按标注1720×1960mm计：3.37平方米',font=font(25),fill='white')
    dr.text((22,52),'卫生间标注尺寸优先；底图及像素轮廓未移动，与标注的高度冲突仍保留。',font=font(18),fill='#ffd16f')
    dr.text((22,89),'其他区域不变；次卧、餐厅/玄关、厨房、干区/过道仍合计约32.25平方米。',font=font(18),fill='#c8dce9')
    im.save(out/'room-overlay.png')
    sheet=Image.new('RGB',(1060,620),'#101921');sd=ImageDraw.Draw(sheet)
    sd.text((20,15),'R02 卫生间：像素估算与标注尺寸对照',font=font(26),fill='white')
    rows=[('旧方法：统一像素比例','#ffb366'),('主体宽160px × 10.7653 ≈1722mm','#c8dce9'),
          ('主体高153.9201px × 10.7617 ≈1656mm','#c8dce9'),('含窗边小轮廓：24680.2202px2 × 面积比例 ≈2.8593m2','#c8dce9'),
          ('新方法：用户蓝框净尺寸','#75d5f6'),('宽：430 + 540 + 750 =1720mm','#75d5f6'),('高：1960mm','#75d5f6'),
          ('1720 × 1960 / 1000000 =3.3712m2 → 约3.37平方米','#75d5f6'),
          ('高度相差约304mm；不再用旧像素面积代替标注尺寸。','#ffd16f'),
          ('当前只更正面积依据；统一毫米布局与墙位尚未据此重建。','#ffd16f')]
    for i,(text,color) in enumerate(rows):sd.text((25,70+i*48),text,font=font(23 if i in [0,4] else 21),fill=color)
    sheet.save(out/'bathroom-area-explanation.png')
    polygons=json.loads((source/'room-polygons-mm.json').read_text())
    feature=next(f for f in polygons['features'] if f['properties']['id']=='ROOM-02')
    feature['properties'].update(status='image_scaled_geometry_conflicts_with_dimension_area',
        floor_area_m2_candidate=evidence['prior_image_scale_area_m2'],dimension_driven_area_m2=3.3712,
        geometry_area_basis='legacy_uniform_image_scale_not_authoritative_reported_bathroom_area')
    local=dict(coordinate_system='room_local_top_left_mm_y_down',room_id='ROOM-02',width_mm=1720,height_mm=1960,
        polygon_mm=[[0,0],[1720,0],[1720,1960],[0,1960],[0,0]],area_m2=3.3712,
        global_registration_status='not_registered_due_to_image_layout_conflict')
    for name,data in [('recognition',result),('floor-regions',model),('dimension-associations',result['dimension_associations']),
        ('bathroom-area-correction',evidence),('bathroom-local-metric-outline',local),('room-polygons-mm',polygons)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    (out/'review.md').write_text('''# V20 卫生间改按蓝框净尺寸计算

用户指出卫生间应按蓝框宽430+540+750、高1960计算。本轮优先采用这些净尺寸：**1720×1960÷1000000=3.3712㎡，约3.37㎡**。

此前2.859287485㎡按像素闭合环计算，环面积24680.220249px²乘横纵比例乘积；主体宽160px约1722mm，高153.920126558px约1656mm，并包含窗边细小轮廓。高度没有正确受1960标注约束，是旧面积偏小的主要原因。S39=1960此前因B1被列为旧参考，本次根据用户明确指认改为卫生间净长约束；不因此恢复已删除墙体。

![计算对照](bathroom-area-explanation.png)

当前房间面积字段采用3.3712㎡，原2.859287485㎡另存图像估算历史。局部毫米净矩形1720×1960单独导出；底图墙位及原像素环不移动，原全局毫米环明确标记仍有冲突，不冒充已经满足新尺寸的布局。

六区报告值混合合计约50.071808353㎡，其中卫生间按净尺寸，其余按原图像估算；尚不是统一毫米几何下的总净面积。原`area_ledger`保留图像计算收支、合计49.559895838㎡，不再作为最新报告总数。次卧、餐厅/玄关、厨房、干区/过道四区仍合计约32.25㎡，未归属碎片继续单列。

[最新分区图](room-overlay.png) · [完整数据](recognition.json) · [净尺寸矩形](bathroom-local-metric-outline.json) · [纠正依据](bathroom-area-correction.json)

复现：`.venv312/bin/python scripts/correct_bathroom_area.py`。本轮未改实体墙、门窗、厚度、其他房间及像素比例；只更正卫生间尺寸适用性与面积。后续需要用净尺寸约束统一毫米布局，不能将当前像素位置直接用于准确三维。
''')
    for key in ['walls','doors','windows','wall_repairs','wall_groups','calibration','metric_geometry_candidate']:
        assert result[key]==baseline[key],key
    for a,b in zip(baseline['floor_plan_candidate']['rooms'],model['rooms']):
        if a['id']!='ROOM-02':assert a==b
    assert model['area_ledger']==baseline['floor_plan_candidate']['area_ledger']
    print(json.dumps(evidence,ensure_ascii=False,indent=2))

if __name__=='__main__':export()
