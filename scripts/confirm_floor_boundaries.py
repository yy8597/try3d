"""Accept V17's proposed F1-F5 floor boundaries, preserving all geometry and areas."""
import copy
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image,ImageDraw
from calibrate_dimensions import font

ROOT=Path(__file__).resolve().parents[1]


def export():
    source=ROOT/'output/v17-floor-regions';out=ROOT/'output/v18-floor-confirmed'
    baseline=json.loads((source/'recognition.json').read_text());result=copy.deepcopy(baseline)
    result.update(version=18,baseline='output/v17-floor-regions/recognition.json',revision_type='user_accepted_F1_F5_floor_boundary_model')
    model=result['floor_plan_candidate']
    model.update(status='user_accepted_boundary_model_with_estimated_geometry_and_area',boundary_confirmation_version=18,
        confirmation=dict(source='user_conversation',raw_reply='全案建议',interpreted_as='F1-F5全部按建议',
            accepted_review_ids=['F1','F2','F3','F4','F5'],
            scope='floor partition semantics and current analysis closure choices only',
            numeric_area_confirmed=False,exact_pixel_coordinates_confirmed=False,
            active_wall_geometry_changed=False,
            D02_handling='retain W17 and do not cut an opening from symbol; actual door existence and opening dimensions are not independently confirmed',
            source_recognition_sha256=hashlib.sha256((source/'recognition.json').read_bytes()).hexdigest()))
    model['assumptions']['status']='user_accepted_for_floor_partition'
    for q in model['assumptions']['reviews']:
        q.update(status='accepted_proposed_option',prompt_is_historical=True,confirmation_version=18)
    for key in ['closure_exclusions','virtual_boundaries']:
        for q in model['assumptions'][key]:q.update(status='user_accepted_for_floor_partition',counts_as_wall=False)
    for room in model['rooms']:
        room.update(status='boundary_model_accepted_area_estimated',boundary_scope_confirmed=True,
                    boundary_confirmation_version=18,numeric_area_confirmed=False)
    for q in model['wall_room_adjacency_candidate']:
        q['status']='accepted_for_floor_model_exact_face_coordinates_estimated'
    model['limitations']=[
        'F1-F5 floor boundary choices accepted; pixel coordinates, scales and numeric areas remain estimated, not surveyed.',
        'Closures remain floor-analysis exclusions, not active walls or confirmed door openings.',
        '15 small fragments remain unassigned; no automatic additional confirmation of microgap geometry.',
        'Fixtures and cabinets remain floor. Areas are not legal building areas or purchase quantities.',
        'Alternative scenarios remain historical sensitivity examples, not statistical confidence intervals.']
    by_id={r['id']:r for r in model['rooms']}
    combined=sum(by_id[k]['floor_area_m2_candidate'] for k in ['ROOM-04','ROOM-05'])
    model['reporting_groups']=[dict(id='GROUP-LIVING-DINING',name='客餐厅/玄关合计',
        room_ids=['ROOM-04','ROOM-05'],floor_area_m2_candidate=combined,counts_as_additional_area=False,
        status='accepted_report_aggregate_alongside_separate_functional_zones')]
    # This is only a semantic confirmation; neither geometry nor any area may change.
    oldmodel=baseline['floor_plan_candidate']
    assert model['area_ledger']==oldmodel['area_ledger']
    for room,old in zip(model['rooms'],oldmodel['rooms']):
        for key in ['rings','boundary_segments','area_px2','floor_area_m2_candidate']:assert room[key]==old[key]
    for key in baseline:
        if key not in ['version','baseline','revision_type','floor_plan_candidate']:assert result[key]==baseline[key],key
    shutil.copytree(source,out,dirs_exist_ok=True)
    shutil.copy2(source/'review.md',out/'historical-v17-review.md')
    image=Image.open(source/'room-overlay.png').convert('RGB');dr=ImageDraw.Draw(image)
    dr.rectangle((0,0,image.width,138),fill='#101921')
    dr.text((22,12),'V18 F1–F5分区口径已接受，地面面积仍为估算',font=font(25),fill='white')
    dr.text((22,52),'六区合计约49.56平方米；客餐厅/玄关约25.82平方米，分项与合计不重复累加。',font=font(18),fill='#c8dce9')
    dr.text((22,88),'白虚线为已接受分区；红框仅作地面封口。V16实体保留，未归属碎片约0.067平方米。',font=font(18),fill='#ffd16f')
    image.save(out/'room-overlay.png')
    polygons=json.loads((source/'room-polygons-mm.json').read_text())
    for feature in polygons['features']:feature['properties']['status']='boundary_model_accepted_area_estimated'
    for name,data in [('recognition',result),('floor-regions',model),('boundary-review',model['assumptions']['reviews']),
                      ('floor-confirmation',model['confirmation']),('room-polygons-mm',polygons)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    lines=['# V18 F1–F5房间边界确认','',
      '用户答复“全案建议”，按全部采用V17建议解释。确认的是房间分区、门槛分配和当前地面分析封口的使用口径；毫米坐标、比例、面积仍是估算，实体墙不改。','',
      '- F1：卧室门口采用竖向缺口中面，门槛两侧各分一半。',
      '- F2：卫生间止于W05上面，干区下界y490.5；保留W17、不据D02符号切墙，8px残缝采用分析封口。这不代表单独确认D02门已拆除或门洞尺寸。',
      '- F3：厨房入口沿D03中面延至W11上边，门槛两侧各分一半，保留上角分析封口。',
      '- F4：入口缺失连接段按水平边界处理，不恢复凸起、不新增实体墙。',
      '- F5：保留W24中面延长的功能分界，同时报告客餐厅/玄关合计，不重复计入总面积。','',
      '![当前分区与估算面积](room-overlay.png)','','| 区域 | 地面面积估算㎡ |','| --- | ---: |']
    lines += [f"| {r['name']} | {r['floor_area_m2_candidate']:.2f} |" for r in model['rooms']]
    lines += ['',f"六区合计约 **{model['area_ledger']['assigned_floor_area_m2_candidate']:.2f}㎡**；客餐厅/玄关约 **{combined:.2f}㎡**。15个未归属碎片共约0.067㎡继续单列，未暗中并入房间。",'',
      '所有V17闭合环、面积及V16墙体结构保持不变。候选墙面邻接只标记为已接受的地面模型归属，不覆盖墙段既有房间字段；精确墙面和开口仍需后续建模。','',
      '[确认依据](floor-confirmation.json) · [完整数据](recognition.json) · [房间与面积明细](floor-regions.json) · [V17历史局部图与敏感性对照](historical-v17-review.md)','',
      '历史局部图保留原候选文字，当前状态以本记录和V18总图为准。复现：`.venv312/bin/python scripts/confirm_floor_boundaries.py`。校验结构数据不变、闭环及面积不变、口径确认与面积数值确认分开。']
    (out/'review.md').write_text('\n'.join(lines)+'\n')
    for name in ['wall-union.png','wall-additions.png']:
        assert (source/name).read_bytes()==(out/name).read_bytes()
    print(json.dumps(dict(version=18,accepted=['F1','F2','F3','F4','F5'],total_estimated_m2=model['area_ledger']['assigned_floor_area_m2_candidate'],
        combined_living_dining_estimated_m2=combined,geometry_changed=False),ensure_ascii=False,indent=2))


if __name__=='__main__':export()
