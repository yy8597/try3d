"""Include the entire right-hand corner box in W08-R, preserving its stepped outline."""
import copy
import json
import shutil
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
from apply_wall_corrections import ROOT,comparison
from refine_recognition import draw_refined,wall_mask
from calibrate_dimensions import metric_geometry,font
from confirm_calibration import draw_overlay


def export():
    before=ROOT/'output/v7-confirmed';out=ROOT/'output/v8-w08-corner'
    baseline=json.loads((before/'recognition.json').read_text());result=copy.deepcopy(baseline)
    wall=next(q for q in result['walls'] if q['id']=='W08-R');old=copy.deepcopy(wall)
    # Original white corner edges: x=694..719, y=461..495. Keep long wall's
    # nominal thickness; its bbox is not a filled rectangle or a thickness measure.
    wall.update(box=[329,461,719,495],polygon=[[329,464.5],[694,464.5],[694,461],[719,461],
                [719,495],[694,495],[694,491],[329,491]],
                geometry_type='polygon',body_box=[329,464.5,695,491],
                corner_box=[694,461,719,495],thickness_px=26.5,
                method='user_requested_right_corner_inclusion')
    wall['provenance']={**wall['provenance'],'latest_request':'w08r右侧还有框也要算上',
                        'corner_bounds_source':'original_image_white_edges',
                        'corner_inclusion_confirmed':True,'metric_dimensions_confirmed':False}
    event={'id':'W08-R','group':'bedroom','action':'include_right_corner','before':old,'after':copy.deepcopy(wall),
           'reason':'User requested inclusion of the right-hand end box; preserve stepped corner geometry.'}
    history=copy.deepcopy(result['manual_correction_history'])
    if result.get('manual_corrections'):
        history.append({'version':7,'changes':copy.deepcopy(result['manual_corrections'])})
    result.update(version=8,revision_type='manual_wall_corner_inclusion',baseline='output/v7-confirmed/recognition.json',
                  manual_corrections=[event],manual_correction_history=history)
    parent=next(q for q in result['wall_groups'] if q['id']=='W08')
    parent.update(current_extent_box=[244,461,719,495],current_extent_revision=8,
                  current_extent_note='Metadata bbox only; source_wall remains historical V4. Active child polygons define geometry.')
    calibration=result['calibration'];calibration.update(unchanged_pixel_geometry=False,
                  pixel_geometry_revision=8,geometry_change='W08-R right corner included; dimensions and fitted scale unchanged.')
    geometry=metric_geometry(result,calibration['scales'])
    geometry.update(unit_confirmed=True,status='provisional_endpoint_and_wall_face_bindings_unconfirmed')
    result['metric_geometry_candidate']=geometry
    h,w=result['image_size'][1],result['image_size'][0]
    repair_mask=cv2.imread(str(before/'wall-additions.png'),0)
    old_union=cv2.imread(str(before/'wall-union.png'),0)
    union=wall_mask(result['walls'],(h,w))|repair_mask
    changed=union!=old_union
    allowed=np.zeros((h,w),np.uint8);cv2.rectangle(allowed,(694,461),(719,495),255,-1)
    assert not np.any(old_union>union),'Unexpected removal of wall material'
    assert not np.any(changed & (allowed==0)),'Geometry changed outside right corner'
    assert union[478,710]>0 and union[462,710]>0 and union[494,710]>0
    assert union[462,500]==old_union[462,500],'Filled bbox instead of stepped polygon'
    for key in ('dimensions','doors','windows','wall_repairs','wall_connections','confirmation_evidence'):
        assert result[key]==baseline[key],key
    for q in result['walls']:
        if q['id']!='W08-R':assert q==next(x for x in baseline['walls'] if x['id']==q['id'])
    assert wall['parent_wall_id']=='W08' and wall['shared_wall']
    assert wall['room_assignment']==old['room_assignment']
    out.mkdir(parents=True,exist_ok=True)
    cv2.imwrite(str(out/'wall-union.png'),union);shutil.copy2(before/'wall-additions.png',out/'wall-additions.png')
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    for name in ('structure','overlay','dimensions'):
        path=out/f'{name}.png';im=Image.open(path).convert('RGB');dr=ImageDraw.Draw(im)
        dr.rectangle((0,0,im.width,90),fill='#101921')
        dr.text((22,14),'V8 W08-R：纳入右侧完整墙端转角',font=font(26),fill='white')
        dr.text((22,53),'墙端保留台阶轮廓；共用墙、父子关系和已确认尺寸保留。',font=font(18),fill='#d8e3ee');im.save(path)
    draw_overlay(out,result)
    path=out/'calibration-overlay.png';im=Image.open(path);dr=ImageDraw.Draw(im)
    dr.rectangle((0,0,im.width,46),fill='#101921')
    dr.text((22,14),'V8 W08-R：已包含右侧墙端转角；尺寸确认保留',font=font(25),fill='white');im.save(path)
    comparison(before,out,[event],before_label='V7 BEFORE',after_label='V8 INCLUDE RIGHT CORNER')
    for name,data in [('recognition',result),('wall-corrections',[event]),('calibration',calibration)]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    shutil.copy2(before/'confirmations.json',out/'confirmations.json')
    review=(before/'review.md').read_text().replace('# 第七轮尺寸确认记录','# 第八轮墙端纳入与尺寸确认记录')
    review=review.replace('.venv312/bin/python scripts/confirm_calibration.py','.venv312/bin/python scripts/extend_w08_corner.py')
    review+='\n## 本轮墙体修正\n\nW08-R 纳入原图右侧墙端框 `[694,461,719,495]`，保留长墙主体原厚度及墙端上下凸出。`polygon` 是实体轮廓，`box` 仅为外接框，不能整体填充。父墙组仍不参与实体计量，房间归属保持待确认。像素变化仅在该墙端框内，尺寸和比例不变。\n\n[墙端前后对比](correction-details.png)\n'
    (out/'review.md').write_text(review)
    summary={'version':8,'wall_id':'W08-R','before_box':old['box'],'after_bbox':wall['box'],
             'corner_box':wall['corner_box'],'nominal_thickness_px':wall['thickness_px'],
             'added_mask_pixels':int(np.count_nonzero(changed)),'active_walls':len(result['walls']),
             'repairs':len(result['wall_repairs']),'only_corner_geometry_changed':True}
    (out/'correction-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':
    export()
