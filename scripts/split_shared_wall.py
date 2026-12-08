"""Split the active W08 span while retaining its continuous parent wall identity."""
from pathlib import Path
import copy,json
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from apply_wall_corrections import ROOT,comparison
from refine_recognition import draw_refined,wall_mask


def split_shared_wall(baseline):
    result=copy.deepcopy(baseline)
    parent=next(q for q in baseline['walls'] if q['id']=='W08')
    branch=next(q for q in baseline['walls'] if q['id']=='W14')
    a,b,c,d=parent['box'];cut=branch['box'][2]
    assert parent['axis']=='h' and branch['axis']=='v' and a<cut<c
    child_ids=['W08-L','W08-R'];children=[]
    for index,(qid,low,high,shared) in enumerate([(child_ids[0],a,cut,False),(child_ids[1],cut,c,True)]):
        child=copy.deepcopy(parent)
        child.update({'id':qid,'box':[low,b,high,d],'parent_wall_id':'W08','segment_index':index,
                      'sibling_wall_ids':[value for value in child_ids if value!=qid],
                      'segment_role':'shared' if shared else 'independent','shared_wall':shared,
                      'method':'user_requested_wall_split','status':'user_corrected_image',
                      'room_assignment':{'status':'pending_confirmation' if shared else 'unassigned',
                                         'negative_y':{'room_id':None,'room_name':None},
                                         'positive_y':{'room_id':None,'room_name':None}}})
        child['provenance']={**child.get('provenance',{}),'split_from':'W08',
                             'split_reference_wall_id':'W14','split_edge':'right','split_x_px':cut,
                             'room_assignment_confirmed':False}
        children.append(child)
    active=[]
    for wall in result['walls']:
        active.extend(children if wall['id']=='W08' else [wall])
    group={'id':'W08','record_type':'continuous_wall_group','active_geometry':False,
           'source_version':4,'source_wall':copy.deepcopy(parent),'segment_ids':child_ids,
           'merged_from':parent.get('merged_from',[]),'continuity':'continuous',
           'split_reference':{'wall_id':'W14','edge':'right','axis':'x','coordinate_px':cut},
           'junction_wall_ids':['W14'],
           'usage':'Metadata only; generate geometry and compute quantities from active walls, not this group.'}
    connection={'id':'J-W08-W14','wall_group_id':'W08','branch_wall_id':'W14',
                'related_segment_ids':child_ids,'relation':'T_junction','status':'user_specified',
                'reference':{'wall_id':'W14','edge':'right','x_px':cut},
                'note':'Semantic connection reference; centerline snapping and closed room topology remain pending.'}
    event={'id':'W08','action':'split','group':'bedroom','before':copy.deepcopy(parent),'after':None,
           'child_wall_ids':child_ids,'after_segments':copy.deepcopy(children),
           'reason':'Split at the right edge of W14; right segment is shared with room assignment pending.'}
    history=copy.deepcopy(result.get('manual_correction_history',[]))
    history.append({'version':baseline['version'],'changes':copy.deepcopy(baseline.get('manual_corrections',[]))})
    result.update({'version':5,'revision_type':'manual_wall_semantic_split','baseline':'output/v4-corrected/recognition.json',
                   'walls':active,'wall_groups':result.get('wall_groups',[])+[group],
                   'wall_connections':result.get('wall_connections',[])+[connection],
                   'manual_corrections':[event],'manual_correction_history':history,
                   'superseded_wall_ids':sorted(set(result.get('superseded_wall_ids',[]))|{'W08'})})
    return result,event


def export(baseline_dir,out):
    baseline=json.loads((baseline_dir/'recognition.json').read_text());result,event=split_shared_wall(baseline)
    out.mkdir(parents=True,exist_ok=True)
    for name,data in [('recognition',result),('wall-corrections',[event])]:
        (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    # This is a semantic partition: the physical wall mask must stay exactly the same.
    old_mask=cv2.imread(str(baseline_dir/'wall-union.png'),0)
    repair_mask=cv2.imread(str(baseline_dir/'wall-additions.png'),0)
    h,w=old_mask.shape;new_mask=wall_mask(result['walls'],(h,w))|repair_mask
    assert np.array_equal(old_mask,new_mask),'Splitting changed physical wall geometry'
    cv2.imwrite(str(out/'wall-union.png'),new_mask);cv2.imwrite(str(out/'wall-additions.png'),repair_mask)
    draw_refined(Path(result['image']),out,result,result['wall_repairs'])
    title=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',23)
    small=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',13)
    group=next(q for q in result['wall_groups'] if q['id']=='W08');x=group['split_reference']['coordinate_px']
    _,y1,_,y2=group['source_wall']['box']
    for name in ['overlay','structure','dimensions']:
        path=out/f'{name}.png';im=Image.open(path).convert('RGB');dr=ImageDraw.Draw(im)
        dr.rectangle((0,0,im.width,42),fill=(15,19,25));dr.text((22,12),'V5 W08 SPLIT AT W14 - ORIGINAL WALL RELATION RETAINED',font=title,fill='white')
        dr.rectangle((990,45,im.width,82),fill=(15,19,25))
        dr.text((995,51),'W08-R: shared wall / room assignment pending',font=small,fill=(255,215,85))
        if name!='dimensions':
            dr.line((x,y1+95-4,x,y2+95+4),fill=(255,215,85),width=3)
        im.save(path)
    branch=next(q for q in result['walls'] if q['id']=='W14')
    comparison_context={'group':'bedroom','before':branch,'after':branch}
    comparison(baseline_dir,out,[event,comparison_context],before_label='V4 BEFORE',after_label='V5 SPLIT AT W14')
    summary={'version':5,'active_wall_segments':len(result['walls']),'parent_wall_group':'W08',
             'child_wall_ids':['W08-L','W08-R'],'split_x_px':x,'shared_segment_id':'W08-R',
             'room_assignment_status':'pending_confirmation','wall_union_unchanged':True}
    (out/'split-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':
    export(ROOT/'output/v4-corrected',ROOT/'output/v5-split')
