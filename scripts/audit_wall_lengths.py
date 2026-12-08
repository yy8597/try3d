"""Create a review-only audit of V15 wall length endpoints; never edit source data."""
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw
from calibrate_dimensions import font

ROOT=Path(__file__).resolve().parents[1]

def export():
    source=ROOT/'output/v15-w05-net-length/recognition.json'
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    r=json.loads(source.read_text());walls={w['id']:w for w in r['walls']}
    out=ROOT/'output/v15-w05-net-length/length-audit';out.mkdir(exist_ok=True)
    sx=r['calibration']['scales']['x']['mm_per_pixel'];sy=r['calibration']['scales']['y']['mm_per_pixel']
    cases=[
      dict(id='A1',wall_id='W08-L',title='卧室左下：W14接头与窗侧转角',roi=[210,420,420,610],axis='h',old=[244,329],proposed=[251,303],fixed=477,
       explanation='右端x329包含W14宽度26px；按下侧墙面口径应量至x303。左端x244还落在N04外包延续带x225–251内，但N04是窗，不是实体竖墙证据。',
       recommendation='建议净长度取窗侧内墙面x≈251到W14左面x303，约560mm；若窗侧暂不确认，只扣右端则约635mm。上侧墙面连续，不能把这个结果套到两侧墙面。',
       alternatives=[dict(span=[244,303],length_mm=(303-244)*sx,meaning='只扣W14，窗侧暂不改')]),
      dict(id='A2',wall_id='W08-R',title='卧室右下：整体墙角是否计入长度',roi=[575,360,755,530],axis='h',old=[329,719],proposed=[329,694],fixed=477,
       explanation='多边形右端x694–719为整体加宽墙角，外包长包含25px。此处没有直接相接的独立活动竖墙，不能说成重复计入W23厚度。',
       recommendation='建议主体净跨度到x694，约3929mm；整体墙角单独保留材料。若你要的是完整墙段长度，则仍可保留约4198mm，需明确口径。',alternatives=[]),
      dict(id='B1',wall_id='W20',title='卫生间外侧：下端横墙转角',roi=[830,325,980,520],axis='v',old=[349,490.5],proposed=[349,464.5],fixed=892,
       explanation='W20目前量到y490.5；右侧W09的上面y464.5、下面y490.5。按净墙面长度，下端多含26px转角带，约280mm。',
       recommendation='建议下端量至W09上面y464.5，约1243mm。上端y349已在W05下面y348之后，不再扣130mm。',alternatives=[]),
      dict(id='C1',wall_id='W01',title='卧室左上：窗侧外转角',roi=[200,125,425,270],axis='h',old=[225,363],proposed=[251,361],fixed=169,
       explanation='左端x225与窗外包外侧对齐，内侧约x251，可能把26px外转角计入。右端x363与W16左面x361仅差2px，属于像素边界疑点。',
       recommendation='建议按两内侧墙面统计，图像候选约1184mm；结合原图1200标注，建议人工核对是否取1200mm。只去左侧角带、右端暂不动则约1206mm。窗框不能自动当实体竖墙。',
       alternatives=[dict(span=[251,363],length_mm=(363-251)*sx,meaning='只去左侧角带，保留右端像素位置')])]
    for c in cases:
        scale=sx if c['axis']=='h' else sy
        c.update(status='pending_user_confirmation',current_extent_mm=(c['old'][1]-c['old'][0])*scale,
                 proposed_net_mm=(c['proposed'][1]-c['proposed'][0])*scale,
                 changes_active_data=False)
    reasons={
     'W02':'两端在W16/W17转角补全之外，无整段墙厚包含迹象。',
     'W03':'左端在W17右面之外；右端为N01开口。',
     'W04':'右端与W19左面仅1px差异，不是完整墙厚。',
     'W05':'已按不含W19厚度记录约829mm，数值仍待确认。',
     'W06':'两端对应N02/N03开口；R10为门边候选补全，不能当完整竖墙扣除。',
     'W09':'左端906已在W20右面905.5之外。',
     'W10':'右端1386与W22左面1385仅1px差异。',
     'W11-L':'左端为已拉平结构起点；右端是语义分界，不扣墙厚。',
     'W11-R':'2140已确认；右端1387与W22左面1385只差2px，完整转角R05在其右侧，不能再扣约280mm。',
     'W12':'左右转角R01/R03在主体区间外，不重复扣；W24在右端更远处。',
     'W13':'从W24右面719到W21左面1028，已排除两端竖墙。',
     'W14':'上端492已在W08下面491之后；下端到N05。',
     'W15':'上端到N05；下端774与W12上面773仅1px差异，R01在更下方。',
     'W16':'上端183已在顶墙下面182之后；下端为自由端。',
     'W17':'顶端184在顶墙下面182之后，下端是D02开口端；W05位于另一侧不相接。',
     'W19':'上端在顶墙之后；下端止于W05上面，已扣130，勿重复扣。',
     'W21':'上端693在R04下方；下端773止于W13上面。',
     'W22':'上端491在W10下面490.5之后；下端659与W11上面658仅1px差异。',
     'W23':'上端D02开口下缘，下端自由端，未跨入横墙。',
     'W24':'下端773止于底墙上面，顶端自由/移门旁，不含底墙厚。'}
    inventory=[]
    for w in r['walls']:
        c=next((c for c in cases if c['wall_id']==w['id']),None)
        b=w['box'];scale=sx if w['axis']=='h' else sy
        inventory.append(dict(wall_id=w['id'],extent_mm_candidate=(b[2]-b[0] if w['axis']=='h' else b[3]-b[1])*scale,
            status='review_required' if c else 'no_full_perpendicular_thickness_detected',
            explicit_length_fields={k:v for k,v in w.items() if k.startswith('length')},
            finding=c['explanation'] if c else reasons[w['id']]))
    repair_notes={
        'R01':'W15/W12下左角，位于W12左侧；不自动并入主体长度。',
        'R02':'W21/W13下右角，位于W13右侧。',
        'R03':'W24底端转角，位于W12/W13之间；形状不规则且仍待确认。',
        'R04':'W21上方短角补全，勿把外包高当作已确认长度。',
        'R05':'W22/W11右下角，在W11-R右端之外。',
        'R08':'窗侧/W08左角候选，与A1相关。',
        'R09':'W10/W22右上角，位于W10右端之外。',
        'R10':'D03旁门边候选，未确认独立竖墙。',
        'R15':'W04/W19顶角，位于W04右侧。',
        'R16':'W02/W17顶角，位于W02右侧。',
        'R17':'W01/W16顶角，位于W01右侧；C1右端有2px边界差异。'}
    # Render review-only options over the frozen wall overlay. Colors do not alter geometry.
    # V13 and V15 have identical pixel geometry; use V13 to omit the unrelated W05 net-length label.
    original=Image.open(ROOT/'output/v13-w05-thickness/structure.png').convert('RGB').crop((0,95,1574,1034))
    for c in cases:
        x0,y0,x3,y3=c['roi'];factor=3
        crop=original.crop(c['roi']).resize(((x3-x0)*factor,(y3-y0)*factor))
        sheet=Image.new('RGB',(1100,max(440,crop.height+70)),'#101921');dr=ImageDraw.Draw(sheet)
        sheet.paste(crop,(20,60))
        dr.text((20,14),c['id']+'  '+c['wall_id']+'  '+c['title'],font=font(24),fill='white')
        def coord(a,b):return (20+(a-x0)*factor,60+(b-y0)*factor)
        # Only visible parts are drawn; A2's semantic start lies outside the focused crop.
        lo,hi=c['old'];nlo,nhi=c['proposed'];fixed=c['fixed']
        if c['axis']=='h':
            for v,color in [(hi,'#ffb366'),(nhi,'#75d5f6'),(lo,'#ffb366'),(nlo,'#75d5f6')]:
                if x0<=v<=x3:dr.line([coord(v,fixed-25),coord(v,fixed+25)],fill=color,width=4)
        else:
            for v,color in [(hi,'#ffb366'),(nhi,'#75d5f6')]:
                dr.line([coord(fixed-35,v),coord(fixed+35,v)],fill=color,width=4)
        tx=max(640,crop.width+40)
        for j,(t,col) in enumerate([
          ('橙：当前范围端点','#ffb366'),('蓝：建议净长度端点','#75d5f6'),
          (f"当前外包约 {c['current_extent_mm']:.0f} mm",'white'),
          (f"建议净长约 {c['proposed_net_mm']:.0f} mm",'#75d5f6'),
          ('均为估算；待你确认','#ffd16f'),('仅审核，未修改数据','#c8dce9')]):
            dr.text((tx,85+40*j),t,font=font(20),fill=col)
        sheet.save(out/f"{c['id']}-{c['wall_id']}.png")
    audit=dict(baseline=str(source.relative_to(ROOT)),baseline_sha256=digest,scope='24 active walls and 11 repair patches',
        active_data_changed=False,cases=cases,inventory=inventory,
        repairs=[dict(id=q['id'],finding=repair_notes[q['id']]) for q in r['wall_repairs']],
        method='Review current polygon/body extents, endpoint planes, perpendicular wall faces, corner patches and prior confirmations. Window envelopes and 1–2px differences are not confirmed solid wall thicknesses.',
        limitations='Not a room-face length model. Opposite faces of a T-junction can have different usable lengths. Most walls still have no explicit length field; extent values below are audit calculations, not stored or confirmed net lengths.')
    (out/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    lines=['# V15墙段长度口径核对（只读审核）','',
      '已核对24个活动墙段及11个转角/短墙补全；4项需要确认。V15数据与掩膜未修改。多数墙段尚无独立长度字段，本次比较的是几何跨度，不能称为已写入的错误长度。',
      '', '所有毫米数均按现有比例估算；建议确认起止墙面，再决定数值。不能对每条墙机械扣除两端墙厚，T接头两侧墙面可能长度不同。','']
    for c in cases:
        lines += [f"## {c['id']} {c['wall_id']}：{c['title']}",'',
         f"![{c['id']}]({c['id']}-{c['wall_id']}.png)",'',c['explanation'],'',
         f"当前范围估算 {c['current_extent_mm']:.0f}mm → 建议净长约 {c['proposed_net_mm']:.0f}mm。",'',c['recommendation'],'']
    lines += ['## 逐墙检查结果','','| 墙段 | 本次判断 |','| --- | --- |']
    lines += [f"| {q['wall_id']} | {q['finding']} |" for q in inventory]
    lines += ['','## 补全与保护项','']+[f"- {q}: {v}" for q,v in repair_notes.items()]
    lines += ['', 'W11-R=2140、W19已扣W05厚130、W05净长约829等既有状态保留。父墙组不计第二次长度；本轮未计算面积或三维。', '',
              '复现：`.venv312/bin/python scripts/audit_wall_lengths.py`。检查24墙/11补全各覆盖一次、4个编号唯一、候选跨度不大于原范围、源文件SHA256不变；审核数据见 [audit.json](audit.json)。']
    (out/'review.md').write_text('\n'.join(lines)+'\n')
    assert len(inventory)==24 and len(repair_notes)==11
    assert {q['id'] for q in r['wall_repairs']}==set(repair_notes)
    assert len({c['id'] for c in cases})==4
    assert all(c['proposed_net_mm']<=c['current_extent_mm'] for c in cases)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
    print(json.dumps([dict(id=c['id'],wall=c['wall_id'],extent=c['current_extent_mm'],net=c['proposed_net_mm']) for c in cases],indent=2))

if __name__=='__main__':export()
