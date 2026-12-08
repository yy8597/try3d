"""Set W05=130mm and transfer the full junction band out of W19."""
import copy,json,shutil,math
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from apply_wall_corrections import ROOT,apply_corrections,comparison
from refine_recognition import draw_refined
from calibrate_dimensions import metric_geometry,font
from confirm_calibration import draw_overlay
import bind_wall_dimensions as binding


def correct(baseline):
    originals={w['id']:w for w in baseline['walls']}
    sy=baseline['calibration']['scales']['y']['mm_per_pixel']
    bottom=originals['W05']['box'][3];top=bottom-130/sy
    right=originals['W19']['box'][2]
    changes=[{'id':'W05','box':[originals['W05']['box'][0],top,right,bottom],'group':'bathroom-junction',
              'reason':'User confirmed W05 thickness 130mm; retain lower face and let W05 own full junction band.'},
             {'id':'W19','box':[originals['W19']['box'][0],originals['W19']['box'][1],right,top],'group':'bathroom-junction',
              'reason':'Deduct the full W05 thickness (130mm) from W19; terminate at W05 upper face.'}]
    result,union,repair_mask,events=apply_corrections(baseline,changes,version=13,
                   baseline_ref='output/v12-w11-split/recognition.json',erase_repair_ids=())
    result['revision_type']='confirmed_W05_thickness_and_W19_junction_deduction'
    walls={w['id']:w for w in result['walls']}
    walls['W05'].update(thickness_mm_confirmed=130,thickness_confirmation_source='user W05 thickness reply',
                         thickness_anchor='lower_face_y_348',junction_ownership='W05 owns complete W19 intersection width')
    old_length=(originals['W19']['box'][3]-originals['W19']['box'][1])*sy
    new_length=(top-originals['W19']['box'][1])*sy
    walls['W19'].update(length_mm_candidate=new_length,length_status='estimated_from_scale_after_confirmed_deduction',
                         length_deduction_mm_confirmed=130,length_deduction_wall_id='W05')
    for w in (walls['W05'],walls['W19']):
        w['provenance'].update(source='user: w05厚度130，这个厚度从w19的长度中去掉',
                              exact_pixel_coordinates_confirmed=False)
    for event in events:event['after']=copy.deepcopy(walls[event['id']])
    result['wall_connections'].append({'id':'J-W05-W19','relation':'butt_joint_horizontal_wall_owns_intersection',
        'related_wall_ids':['W05','W19'],'owner_wall_id':'W05','deduct_from_wall_id':'W19',
        'deduction_mm_confirmed':130,'joint_y_px':top,'status':'user_confirmed_thickness_derived_pixel_junction'})
    result['junction_confirmation']={'source':'user_conversation','raw_reply':'补充下 w05厚度 130，这个厚度从w19的长度中去掉',
        'thickness_mm':130,'retained_face':'W05 lower y=348','W05_top_y_px':top,
        'W19_length_before_mm_candidate':old_length,'W19_length_after_mm_candidate':new_length,
        'junction_model':'W05 extends through the full W19 width; W19 terminates at its upper face.',
        'pixel_geometry_basis':'current estimated y scale; not an independently measured endpoint'}
    geometry=metric_geometry(result,result['calibration']['scales'])
    geometry.update(unit_confirmed=True,status='provisional_coordinates_with_confirmed_W05_thickness_and_W11_R_length')
    for q in geometry['walls']:
        if q['id']=='W05':q['thickness_mm_confirmed']=130
        if q['id']=='W19':q.update(length_mm_candidate=new_length,length_deduction_mm_confirmed=130)
        if q['id']=='W11-R':q['length_mm_confirmed']=2140
    result['metric_geometry_candidate']=geometry
    result['calibration'].update(pixel_geometry_revision=13,unchanged_pixel_geometry=False,
        geometry_change='W05 thickness adjusted to 130mm; complete junction band transferred from W19 to W05.')
    assoc=result['dimension_associations']
    result['dimension_associations_history_v12']=copy.deepcopy(assoc)
    assoc['faces'],assoc['corners']=binding.material_catalog(result)
    current_ids={f['id'] for f in assoc['faces']}
    affected={'W05','W19'}
    def update_selected(selected,point,axis):
        if selected is None:return None
        if selected['object_id'] not in affected:
            selected['coplanar_face_refs']=[f for f in selected.get('coplanar_face_refs',[]) if f in current_ids]
            return selected
        options=[f for f in assoc['faces'] if f['axis']==axis and f['object_id'] in affected
                 and abs(f['coordinate_px']-selected['coordinate_px'])<=4]
        matched=binding.match_endpoint(point,axis,options)['selected']
        if matched is None:raise ValueError(f'Changed junction cannot retain association {selected["face_id"]}')
        return {**selected,**matched,'geometry_rechecked_version':13}
    for record in assoc['measurements']:
        for i,endpoint in enumerate(record['endpoints']):
            point=record['tick_endpoints_px'][i]
            endpoint['selected']=update_selected(endpoint['selected'],point,record['axis'])
            endpoint['alternatives']=[update_selected(q,point,record['axis']) for q in endpoint['alternatives']]
    assoc.update(baseline='output/v12-w11-split/recognition.json',geometry_source_label='V13',
        status='W05_W19_junction_rechecked_other_decisions_preserved')
    return result,union,repair_mask,events


def export():
    source=ROOT/'output/v12-w11-split';out=ROOT/'output/v13-w05-thickness'
    baseline=json.loads((source/'recognition.json').read_text())
    result,union,repairs,events=correct(baseline)
    old=cv2.imread(str(source/'wall-union.png'),0)
    allowed=np.zeros_like(old);cv2.rectangle(allowed,(802,335),(906,348),255,-1)
    assert not np.any(old>union),'Junction transfer removed wall material'
    assert not np.any((old!=union)&(allowed==0)),'Changed geometry outside junction'
    for key in ('dimensions','doors','windows','wall_groups','sliding_door_references','wall_repairs'):
        assert result[key]==baseline[key],key
    for w in baseline['walls']:
        if w['id'] not in ('W05','W19'):assert w==next(q for q in result['walls'] if q['id']==w['id'])
    out.mkdir(parents=True,exist_ok=True)
    cv2.imwrite(str(out/'wall-union.png'),union);cv2.imwrite(str(out/'wall-additions.png'),repairs)
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    for name in ('structure','overlay','dimensions'):
        path=out/f'{name}.png';im=Image.open(path);dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,90),fill='#101921')
        dr.text((22,14),'V13 W05厚130mm；W19长度扣除130mm',font=font(25),fill='white')
        dr.text((22,54),'W05接管完整交接区，W19止于其上面；其他墙体与确认保留。',font=font(18),fill='#c8dce9');im.save(path)
    draw_overlay(out,result)
    binding.COLORS.update(reference_only='#899ba8',confirmed_interpretation='#75d5f6',user_confirmed_segment_length='#75d5f6',historical_endpoint_review='#c7a1ff')
    binding.REASONS['historical_edge_dependency']='旧转角参考'
    binding.render(out,result,result['dimension_associations'],out)
    for name,header in [('calibration-overlay',130),('association-overlay',150)]:
        p=out/f'{name}.png';im=Image.open(p);dr=ImageDraw.Draw(im);dr.rectangle((0,0,im.width,header-2),fill='#101921')
        dr.text((22,14),'V13：W05厚度130mm，完整厚度从W19长度中扣除',font=font(24),fill='white')
        dr.text((22,54),'W05下边固定，向上增厚并接管交接角；W19从上端量至W05上边。',font=font(18),fill='#c8dce9')
        dr.text((22,91),'W11-R=2140mm等既有确认保留；墙边精确坐标仍受比例估计影响。',font=font(17),fill='#ffd16f');im.save(p)
    top=result['junction_confirmation']['W05_top_y_px']
    for name in ('structure','calibration-overlay','association-overlay'):
        p=out/f'{name}.png';im=Image.open(p);dr=ImageDraw.Draw(im);offset=95 if name=='structure' else 130 if name=='calibration-overlay' else 150
        dr.line((890,top+offset,890,348+offset),fill='#ffd16f',width=3)
        dr.line((802,top+offset,906,top+offset),fill='#75d5f6',width=2)
        dr.text((802,top+offset+18),'W05 = 130 mm',font=font(15),fill='#ffd16f');im.save(p)
    # Focused full-height context clarifies the new W19 end instead of only showing a thin strip.
    before=Image.open(source/'structure.png').convert('RGB');after=Image.open(out/'structure.png').convert('RGB')
    region=(775,265,925,475);scale=2.5;size=(375,525)
    sheet=Image.new('RGB',(820,595),'#101921');dr=ImageDraw.Draw(sheet)
    dr.text((20,12),'V12 修改前',font=font(22),fill='white');dr.text((430,12),'V13 W05=130，W19扣130',font=font(21),fill='white')
    sheet.paste(before.crop(region).resize(size),(20,55));sheet.paste(after.crop(region).resize(size),(430,55));sheet.save(out/'junction-detail.png')
    for name,data in [('recognition',result),('calibration',result['calibration']),('dimension-associations',result['dimension_associations']),
                      ('wall-corrections',events),('junction-confirmation',result['junction_confirmation'])]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    summary={'version':13,'W05_thickness_mm_confirmed':130,'W05_top_y_px':top,
             'W19_deduction_mm_confirmed':130,'W19_remaining_mm_candidate':result['junction_confirmation']['W19_length_after_mm_candidate'],
             'walls':len(result['walls']),'repairs':len(result['wall_repairs']),
             'added_material_pixels':int(np.count_nonzero((union>0)&(old==0))),'intersection_owner':'W05'}
    (out/'junction-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    (out/'review.md').write_text(f'''# V13 W05厚度与W19交接扣减

用户确认W05厚度130mm，并要求从W19长度中扣除该厚度。

- W05下边y=348保持，按纵向比例10.761702151 mm/px换算厚度约12.079874px，上边y={top:.9f}。
- W19下端止于W05上边，长度恰减少130mm。扣减前后总长均由像素比例估计，扣后约{summary['W19_remaining_mm_candidate']:.2f}mm，不能把这个总长视为新实测确认。
- W05向右覆盖到x=905.5，接管W19原交接带，使交接区只归W05，无缺口、不重复归属。W05的长度因此包含交接角，并非另行确认其实际长度。
- W20及其他墙体、原始OCR、尺寸数字确认、W11右段2140及其父子关系保留。剩余关联引用已按新墙边重建；历史结果保留。

[交接前后局部图](junction-detail.png) · [完整叠加图](association-overlay.png) · [完整数据](recognition.json) · [扣减依据](junction-confirmation.json)

```sh
.venv312/bin/python scripts/correct_w05_thickness.py
```

实体变化只在W05交接附近，没有删除旧材料；交接实体按所属墙段重新划分。精确像素端点由估计比例换算，厚度130与扣减130是用户确认项。
''')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':export()
