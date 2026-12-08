"""Rename ROOM-04 and report the requested four-zone floor area."""
import copy,json,shutil
from pathlib import Path
from PIL import ImageDraw
from calibrate_dimensions import font
from partition_floor_regions import partition,draw_plan

ROOT=Path(__file__).resolve().parents[1]


def export():
    source=ROOT/'output/v18-floor-confirmed';out=ROOT/'output/v19-secondary-bedroom'
    baseline=json.loads((source/'recognition.json').read_text());result=copy.deepcopy(baseline)
    result.update(version=19,baseline='output/v18-floor-confirmed/recognition.json',revision_type='rename_ROOM_04_secondary_bedroom_and_report_area')
    model=result['floor_plan_candidate'];room=next(q for q in model['rooms'] if q['id']=='ROOM-04')
    room['name']='次卧'
    next(q for q in model['assumptions']['rooms'] if q['id']=='ROOM-04')['name']='次卧'
    for group in model['reporting_groups']:
        if group['room_ids']==['ROOM-04','ROOM-05']:group['name']='次卧与餐厅/玄关合计'
    ids=['ROOM-04','ROOM-05','ROOM-06','ROOM-03'];by={q['id']:q for q in model['rooms']}
    group=dict(id='GROUP-SECONDARY-DINING-KITCHEN-DRY',name='次卧、餐厅/玄关、厨房、干区/过道合计',room_ids=ids,
        floor_area_m2_candidate=sum(by[k]['floor_area_m2_candidate'] for k in ids),counts_as_additional_area=False,
        status='requested_aggregate_of_estimated_areas')
    model['reporting_groups'].append(group)
    model['room_name_confirmation']=dict(room_id='ROOM-04',previous_name='客厅',name='次卧',source='user_conversation',
        raw_reply='r04 改叫次卧；次卧、餐厅、厨房、干区 面积合起来是多少',geometry_changed=False)
    for a,b in zip(baseline['floor_plan_candidate']['rooms'],model['rooms']):
        assert {k:v for k,v in a.items() if k!='name'}=={k:v for k,v in b.items() if k!='name'}
    assert model['area_ledger']==baseline['floor_plan_candidate']['area_ledger']
    for k in baseline:
        if k not in ['version','baseline','revision_type','floor_plan_candidate']:assert result[k]==baseline[k]
    shutil.copytree(source,out,dirs_exist_ok=True)
    shutil.copy2(source/'review.md',out/'historical-v18-review.md')
    _,grid=partition(baseline,model['assumptions']);image=draw_plan(result,model,grid);dr=ImageDraw.Draw(image)
    dr.rectangle((0,0,image.width,138),fill='#101921')
    dr.text((22,12),'V19 R04更名次卧；既有分区边界与面积保持',font=font(25),fill='white')
    dr.text((22,52),f"次卧 + 餐厅/玄关 + 厨房 + 干区/过道 ≈ {group['floor_area_m2_candidate']:.2f} 平方米",font=font(20),fill='#ffd16f')
    dr.text((22,89),'面积仍为估算；门槛与地面封口按已接受方案，实体墙不改。',font=font(18),fill='#c8dce9')
    image.save(out/'room-overlay.png')
    polygons=json.loads((source/'room-polygons-mm.json').read_text())
    next(f for f in polygons['features'] if f['properties']['id']=='ROOM-04')['properties']['name']='次卧'
    for name,data in [('recognition',result),('floor-regions',model),('room-polygons-mm',polygons),('requested-area-summary',group)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    lines=['# V19 R04更名次卧及四区面积合计','', '用户将R04/ROOM-04由客厅更名为次卧。边界、闭合轮廓、地面面积与此前确认保持。','',
        '| 区域 | 地面面积估算㎡ |','| --- | ---: |']
    lines += [f"| {by[k]['name']} | {by[k]['floor_area_m2_candidate']:.2f} |" for k in ids]
    lines += [f"| 合计 | **{group['floor_area_m2_candidate']:.2f}** |",'',
        '按未取整面积求和后保留两位小数。餐厅沿用餐厅/玄关范围，干区沿用干区/过道范围；不是实测面积。六区域总面积仍约49.56㎡。原两区报告组改名为次卧与餐厅/玄关合计，旧组ID只作稳定标识。历史提问及答复原文保留。','',
        '[最新分区图](room-overlay.png) · [最新数据](recognition.json) · [四区面积数据](requested-area-summary.json) · [V18历史确认](historical-v18-review.md)','',
        '复现：`.venv312/bin/python scripts/rename_secondary_bedroom.py`。检查房间仅名称改变、闭环与面积未变、此前结构与证据保持。']
    (out/'review.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(group,ensure_ascii=False,indent=2))

if __name__=='__main__':export()
