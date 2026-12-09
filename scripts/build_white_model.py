"""V22 dimension-first candidate layout and white-model geometry (millimetres).

Source recognition is immutable. Plane assignments are hypotheses even when a
dimension's numeric value has been confirmed. The viewer consumes model.json.
"""
import copy
import json
from pathlib import Path
import numpy as np
from partition_floor_regions import polygon, inside, rings_for, partition

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/v22-white-model'


def area(points):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))/2)


def build(baseline, connect_partition=False):
    # Repeated nearby lines are assigned to the same architectural plane.
    # The dimension chain defines these planes; pixels only interpolate unknowns.
    x_groups = [([224.5,225,226],0),([243,244,250.5],280),([302.5,303,304],850),
        ([329,329.5,330],1130),([361,362,363,364],1480),([388,389],1760),
        ([684,685,694,695],5060),([706.5],5200),([718,719,720],5340),
        ([760],5770),([802],6232.25),([811],6310),([879,880,881],7060),
        ([904,905.5,906],7340),([941,943],7750),([1028,1029],8660),
        ([1053,1054],8940),([1078],9190),([1135],9890),
        ([1188.213929427274],10380),([1207,1208],10600),([1286],11420),
        ([1385,1386,1387,1388],12520),([1410,1412],12800)]
    y_groups = [([155,155.5,157],0),([181,182,183,184],280),
        ([464,464.5,466,467],3330),([485,489,490,490.5,491,492],3610),
        ([580,581],4580),([658,659,660],5420),([683,684.5],5700),
        ([714],6040),([773,774,775],6650),([798,799.5],6930)]
    def interpolate(groups, value):
        knots=sorted((p,v) for points,v in groups for p in points)
        return float(np.interp(value,*zip(*knots)))
    def point(p): return [interpolate(x_groups,p[0]),interpolate(y_groups,p[1])]
    def obj(q):
        result=copy.deepcopy(q);pts=[point(p) for p in polygon(q)]
        result['polygon']=pts
        result['box']=[min(p[0] for p in pts),min(p[1] for p in pts),max(p[0] for p in pts),max(p[1] for p in pts)]
        return result
    projected={k:[obj(q) for q in baseline[k]] for k in ['walls','wall_repairs','windows']}
    if connect_partition:
        projected['walls'].append(obj(dict(id='W25',axis='v',box=[694,341,719,349],
            source='user bedroom-bathroom partition continuity correction',status='user_confirmed_continuity')))
    by={w['id']:w for w in projected['walls']}
    for wid,box in {'W05':[6232.25,2240,7340,2370],
                    'W19':[7060,280,7340,2240],
                    'W20':[7060,2370,7340,3610]}.items():
        by[wid]['box']=box;by[wid].pop('polygon',None)
    # Floor solver receives only this version's mm polygons, with unit scale.
    for k in projected: projected[k]=[q for q in projected[k] if area(polygon(q))>1e-6]
    projected['calibration']={'scales':{a:{'mm_per_pixel':1} for a in ['x','y']}}
    cfg=copy.deepcopy(baseline['floor_plan_candidate']['assumptions'])
    cfg['outer_envelope']['polygon_px']=[point(p) for p in cfg['outer_envelope']['polygon_px']]
    cfg['closure_exclusions']=[obj(q) for q in cfg['closure_exclusions']]
    if connect_partition:
        cfg['closure_exclusions']=[q for q in cfg['closure_exclusions'] if q['id']!='CL-BATH-SLIT']
    for b in cfg['virtual_boundaries']:
        axis=0 if b['axis']=='x' else 1;other=1-axis
        sample=[0,0];sample[axis]=b['coordinate_px']
        b['coordinate_px']=point(sample)[axis]
        b['span_px']=[point([v,0] if other==0 else [0,v])[other] for v in b['span_px']]
        if b['id']=='VB-BATH-DRY': b['coordinate_px']=2240
    for r in cfg['rooms']:
        r['seed_px']=point(r['seed_px']);r['label_px']=point(r['label_px'])
    floors,grid=partition(projected,cfg)
    rooms=[dict(id=q['id'],name=q['name'],rings=[dict(role=r['role'],points_mm=r['points_px']) for r in q['rings']],
                area_m2=q['floor_area_m2_candidate'],label_mm=q['label_px'],status='provisional_metric_layout') for q in floors['rooms']]
    walls=[]
    for q in projected['walls']+projected['wall_repairs']:
        a,b,c,d=q['box'];wid=q['id']
        walls.append(dict(id=wid,polygon_mm=polygon(q),box_mm=q['box'],height_mm=2600,
            height_status='user_confirmed',plan_status='provisional_plane_assignment',
            dimension_mm=dict(x=c-a,y=d-b),source_object_id=wid,
            confirmed_constraints=(['thickness_130'] if wid=='W05' else ['length_2140'] if wid=='W11-R' else [])))
        wall=walls[-1]
        wall['net_length_mm_candidate']=(c-a if q.get('axis')=='h' else d-b)
        if wid=='W01':wall['net_length_mm_candidate']=1480-280
        if wid=='W08-L':wall['net_length_mm_candidate']=1130-280
        if wid=='W05':wall['net_length_mm_candidate']=7060-6232.25
        if wid=='W19':wall.update(length_deduction_mm_confirmed=130,length_deduction_wall_id='W05')
        wall['net_length_status']='provisional_except_W11-R_2140'
    openings=[]
    for q in projected['windows']:
        a,b,c,d=q['box']
        openings.append(dict(id=q['id'],kind='window',polygon_mm=polygon(q),box_mm=q['box'],
            sill_mm=900,head_mm=2300,status='provisional',width_mm=max(c-a,d-b),
            basis='plan width from dimension planes; vertical defaults are not confirmed CH/LD interpretation'))
        if connect_partition:
            height,region={'N01':(1440,'卫生间'),'N02':(1430,'客厅/餐厅区'),
                'N03':(1430,'厨房'),'N04':(1410,'卧室'),'N05':(1410,'次卧')}[q['id']]
            openings[-1].update(height_mm=height,height_status='user_confirmed',
                head_mm=900+height,sill_status='provisional',head_status='derived_from_confirmed_height_and_provisional_sill',
                region_name=region,status='height_confirmed_sill_and_plan_assignment_provisional',
                basis='user window height confirmation; sill900 remains provisional, independent of old CH/LD notes')
    # D01 is the vertical gap, not the horizontal door-leaf symbol. D02 stays solid.
    for did,box in [('D01',[5060,interpolate(y_groups,391),5340,3330]),
                    ('D03',[interpolate(x_groups,1196),3610,10600,5420])]:
        openings.append(dict(id=did,kind='door',box_mm=box,polygon_mm=polygon({'box':box}),sill_mm=0,head_mm=2100,
            width_mm=box[3]-box[1],status='provisional',basis='accepted threshold span; aperture extent and head not measured'))
    # Boolean union in each height band prevents shared walls/repairs being counted twice.
    solids=[]
    levels=sorted({0,2600}|{q[k] for q in openings for k in ['sill_mm','head_mm']})
    for lo,hi in zip(levels,levels[1:]):
        parts=[q['polygon_mm'] for q in walls]
        for q in openings:
            if q['kind']=='window' and (hi<=q['sill_mm'] or lo>=q['head_mm']):parts.append(q['polygon_mm'])
            if q['kind']=='door' and lo>=q['head_mm']:parts.append(q['polygon_mm'])
        xs=np.array(sorted({p[0] for pts in parts for p in pts}));ys=np.array(sorted({p[1] for pts in parts for p in pts}))
        x,y=np.meshgrid((xs[1:]+xs[:-1])/2,(ys[1:]+ys[:-1])/2);mask=np.zeros(x.shape,bool)
        for pts in parts: mask|=inside(pts,x,y)
        rings=rings_for(1,mask.astype(np.int32),xs,ys)
        solids.append(dict(bottom_mm=lo,top_mm=hi,rings=[dict(role=r['role'],points_mm=r['points_px']) for r in rings],
            union_footprint_m2=float((np.diff(ys)[:,None]*np.diff(xs)[None,:])[mask].sum()/1e6)))
    constraints=[
        dict(id='HEIGHT',description='统一层高',value_mm=2600,actual_mm=2600,source='本轮用户',status='confirmed'),
        dict(id='TOTAL-X',description='外廓总宽',value_mm=12800,actual_mm=12800,source='S21',status='numeric_confirmed_plane_assignment_provisional'),
        dict(id='TOTAL-Y',description='外廓总深',value_mm=6930,actual_mm=6930,source='S25/S45',status='numeric_confirmed_plane_assignment_provisional'),
        dict(id='BED-DEPTH',description='卧室净深',value_mm=3050,actual_mm=3330-280,source='S23/S24',status='numeric_confirmed_plane_assignment_provisional'),
        dict(id='BATH-X',description='卫生间净宽',value_mm=1720,actual_mm=7060-5340,source='S69+S70+S71',status='user_identified_dimension'),
        dict(id='BATH-Y',description='卫生间净深',value_mm=1960,actual_mm=2240-280,source='S39/U1',status='numeric_confirmed_plane_assignment_provisional'),
        dict(id='W05-T',description='W05厚度',value_mm=130,actual_mm=2370-2240,source='用户确认',status='confirmed'),
        dict(id='W11-R-L',description='W11右段长度',value_mm=2140,actual_mm=12520-10380,source='K1',status='confirmed'),
        dict(id='N02-W',description='N02宽度',value_mm=1440,actual_mm=9190-7750,source='S73',status='numeric_confirmed_plane_assignment_provisional'),
        dict(id='N03-W',description='N03宽度',value_mm=820,actual_mm=11420-10600,source='S76',status='numeric_confirmed_plane_assignment_provisional')]
    for c in constraints:c['residual_mm']=c['actual_mm']-c['value_mm']
    for cid,description,value,actual,source in [
        ('TOP-1200','W01窗内侧净长',1200,1480-280,'S57/S66'),
        ('TOP-3300','顶墙第二段',3300,5060-1760,'S59/S68'),
        ('BATH-430','卫生间窗左距',430,5770-5340,'S69'),
        ('BATH-540','卫生间窗宽',540,6310-5770,'S70'),
        ('BATH-750','卫生间窗右距',750,7060-6310,'S71'),
        ('BOTTOM-3930','下部左净跨度',3930,5060-1130,'S04/S15'),
        ('BOTTOM-3320','W13水平跨度',3320,8660-5340,'S06'),
        ('LEFT-970','W14竖向跨度',970,4580-3610,'S28/S29'),
        ('LEFT-1460','N05竖向跨度',1460,6040-4580,'S30/S31'),
        ('LEFT-610','W15竖向跨度',610,6650-6040,'S32/S33'),
        ('KITCHEN-1810','厨房右侧净深',1810,5420-3610,'S49'),
        ('LOWER-950','W11下边至底墙上边',950,6650-5700,'S53'),
        ('TOP-4550','上链水平跨度',4550,9890-5340,'S61')]:
        constraints.append(dict(id=cid,description=description,value_mm=value,actual_mm=actual,residual_mm=actual-value,
            source=source,status='drawing_numeric_dimension_plane_assignment_provisional'))
    issues=[
        dict(id='P1',title='卫生间 / 干区墙边暂定',position_mm=[6800,2240],related_ids=['W05','W19','W20'],
            detail='沿用V21的U1～U3方案：W05上边距顶墙内边1960，厚130；干区主体960，保留280下侧带。墙边关联仍待确认。'),
        dict(id='P2',title='门窗竖向尺寸暂定',position_mm=[5770,140],related_ids=[q['id'] for q in openings],
            detail='全部窗暂按窗台900、窗顶2300；D01/D03门顶2100。平面门洞也未实测，不据CH/LD推定确认。'),
        dict(id='P3',title='D02与W17冲突',position_mm=[5200,1800],related_ids=['D02','W17'],
            detail='按此前约定保留W17，不按D02符号切墙。8px原识别缝仅分析封口，模型仍保留缝隙。'),
        dict(id='P4',title='入口连接与厨房门洞暂定',position_mm=[9400,5560],related_ids=['CL-ENTRY','D03'],
            detail='入口水平连接只作为地面分析边界，未增实体墙；厨房门口沿已接受分区跨度示意，未确认门净宽。'),
        dict(id='P5',title='870尺寸链相差80',position_mm=[10500,6250],related_ids=['S08','S61','W11-L'],
            detail='按上链4550定位W11左端X9890，下链870对应的跨度为950，相差80。保留4550布局、870标注作冲突，W11左段490暂定。',
            annotated_mm=870,model_mm=950,residual_mm=80),
        dict(id='P6',title='未绑定墙位与厚度暂定',position_mm=[2000,6500],related_ids=['W14','W16','W21','W24'],
            detail='未被尺寸直接约束的端点按相邻尺寸平面插值；邻近1～数像素线归并共面，主体多处厚280仍属墙边关联候选。全部平面几何均非完整实测。')]
    model=dict(version=22,unit='mm',frame_id='PLAN-MM-V22',axis_directions=dict(x='right',y='down',z='up'),
        height_mm=2600,height_status='user_confirmed',status='dimension_constrained_provisional_white_model',
        source='output/v21-wet-metric-layout/recognition.json',
        plane_mapping=dict(x=x_groups,y=y_groups,method='dimension_chain_planes_then_piecewise_interpolation_with_explicit_wet_wall_override',
            registration='V21 bath origin registered at [5340,280]; portal half width becomes140 instead of134.375; areas recomputed'),
        walls=walls,wall_groups=copy.deepcopy(baseline['wall_groups']),wall_connections=copy.deepcopy(baseline['wall_connections']),openings=openings,solids=solids,rooms=rooms,
        constraints=constraints,issues=issues,area_ledger=floors['area_ledger'],
        analysis_closures=[dict(id=q['id'],polygon_mm=polygon(q),counts_as_wall=False) for q in cfg['closure_exclusions']],
        unassigned_floor_fragments=floors['unassigned_fragments'],
        source_dimensions=copy.deepcopy(baseline['dimensions']),
        limitations=['Plane assignments remain provisional, numeric confirmation alone does not confirm a face.',
            'Old pixel geometry and V21 areas remain historical; this version has its own mm rings and recomputed areas.',
            'No furniture, decorative materials, ceiling slab, structural engineering or final wall quantity calculation.',
            '2600 is modeled as floor-to-wall-top height; no floor/ceiling build-up supplied.'])
    if connect_partition:
        model.update(version=23,frame_id='PLAN-MM-V23',derived_from='output/v22-white-model/model.json')
        model['window_height_confirmation']=dict(revision='V23-window-heights-1',unit='mm',
            source='user: 两个卧室1410，卫生间1440，客厅、厨房1430',
            window_ids_by_region={'两个卧室':['N04','N05'],'卫生间':['N01'],'客厅/餐厅区':['N02'],'厨房':['N03']},
            sill_mm_candidate=900,sill_confirmed=False)
        for q in openings:
            if q['kind']=='window':constraints.append(dict(id=q['id']+'-HEIGHT',description=q['region_name']+'窗高',
                value_mm=q['height_mm'],actual_mm=q['head_mm']-q['sill_mm'],residual_mm=0,
                source='user window height confirmation',status='user_confirmed_numeric_height'))
        issue=next(q for q in issues if q['id']=='P2')
        issue.update(title='窗台标高及门高暂定',detail='窗高已确认：N04/N05两卧室1410，N01卫生间1440，N02客厅/餐厅区与N03厨房1430。窗台仍暂按900，窗顶相应2310/2340/2330；门顶2100及平面门洞未确认。')
        model['rendering']=dict(revision='V23-lighting-1',
            ceiling=dict(opaque=True,show_surface_by_default=False,cast_shadow_when_hidden=True,
                polygon_mm=[[0,0],[7340,0],[7340,3330],[12800,3330],[12800,5700],[8940,5700],[8940,6930],[850,6930],[850,3610],[0,3610],[0,0]],
                elevation_mm=2602,nominal_ceiling_height_mm=2600,render_offset_mm=2,
                thickness_mm=None,status='user_confirmed_opaque_lighting_boundary_not_structural_slab',included_in_structural_obj=False),
            hemisphere_intensity=.28,directional_intensity=2.8,
            method='shadow_map_direct_light_with_low_unoccluded_ambient_fill_not_photometric_simulation')
        model['rendering'].update(revision='V23-soft-lighting-1',hemisphere_intensity=.65,directional_intensity=1.8,
            bounce_fill_intensity=.45,indoor_direct_scale=.7,indoor_beam_angle_deg=140,indoor_penumbra=1,
            exposure=1.05,fill_basis='soft ambient approximation of diffuse wall/ceiling interreflection; not extra roof transmission')
        model['rendering']['indoor_lighting']=json.loads((ROOT/'references/lighting/indoor-lights.json').read_text())
        # White preview only: derived window heads are candidates while sills remain provisional.
        window_for_room={'ROOM-01':'N04','ROOM-02':'N01','ROOM-03':'N01','ROOM-04':'N05','ROOM-05':'N02','ROOM-06':'N03'}
        window_by_id={q['id']:q for q in openings}
        model['rendering']['white_model_ceiling']=dict(revision='V23-window-head-ceiling-1',
            scope='whole_house_white_only',show_surface_by_default=False,cast_shadow_when_hidden=True,
            thickness_mm=20,light_offset_below_mm=40,status='derived_from_provisional_900mm_sill_not_confirmed_installation',
            rooms=[dict(room_id=room,window_id=win,underside_mm=window_by_id[win]['head_mm']) for room,win in window_for_room.items()],
            curtain_adjustment_mm=-80,curtain_adjustment_status='user_confirmed_white_model',conflicts=[])

        model['rendering']['bathroom_baked_preview']=json.loads((ROOT/'references/finishes/bathroom-baked.json').read_text())
        model['rendering']['bathroom_progressive_preview']=json.loads((ROOT/'references/finishes/bathroom-progressive.json').read_text())
        model['rendering']['bathroom_shower_preview']=json.loads((ROOT/'references/fixtures/bathroom-shower.json').read_text())
        model['rendering']['kitchen_preview']=json.loads((ROOT/'references/finishes/kitchen.json').read_text())
        model['rendering']['bathroom_surface_preview']=json.loads((ROOT/'references/finishes/bathroom-surfaces.json').read_text())
        model['rendering']['bathroom_realtime_preview']=json.loads((ROOT/'references/finishes/bathroom-realtime.json').read_text())
        model['rendering']['bathroom_eevee_preview']=json.loads((ROOT/'references/finishes/bathroom-eevee.json').read_text())
        model['rendering']['material_validation']=json.loads((ROOT/'references/finishes/bathroom-cycles.json').read_text())
        model['wall_finishes']=json.loads((ROOT/'references/finishes/bathroom-tiles.json').read_text())
        model['fixture_layout']=json.loads((ROOT/'references/fixtures/white-fixtures.json').read_text())
        model['limitations'][2]='Requested fixtures and tile specifications are provisional; bathroom tile preview is enabled; final structural engineering and wall quantities are not implemented.'
        bridge=next(w for w in walls if w['id']=='W25')
        bridge.update(plan_status='user_confirmed_wall_continuity_metric_endpoints_provisional',
            source_object_id='CL-BATH-SLIT',related_wall_ids=['W17','W23'],
            source_box_px=[694,341,719,349])
        model['wall_connections'].append(dict(id='CON-W17-W23',wall_ids=['W17','W25','W23'],
            status='user_confirmed_continuous_solid_wall',height_mm=2600))
        resolved=next(q for q in issues if q['id']=='P3')
        resolved.update(title='卧室与卫生间隔墙已连接',status='resolved_user_confirmed_continuity',
            detail='按本轮截图补入W25，连接W17与W23；原8px分析封口转为2600mm高实体。D02保留历史符号，不切门洞。')
        model['resolved_issues']=[resolved];model['issues']=[q for q in issues if q['id']!='P3']
    return model


def export(out=OUT, connect_partition=False):
    OUT=out
    baseline=json.loads((ROOT/'output/v21-wet-metric-layout/recognition.json').read_text())
    model=build(baseline,connect_partition=connect_partition);OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'model.json').write_text(json.dumps(model,ensure_ascii=False,indent=2))
    result=copy.deepcopy(baseline);result.update(version=model['version'],baseline=model['source'],revision_type='dimension_driven_white_model')
    result['white_model']=dict(frame_id=model['frame_id'],data_file='model.json',height_mm=2600,status=model['status'])
    if connect_partition:
        result['white_model']['wall_continuity_confirmation']=copy.deepcopy(model['wall_connections'][-1])
        result['white_model']['window_height_confirmation']=copy.deepcopy(model['window_height_confirmation'])
    (OUT/'recognition.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    (OUT/'provisional-dimensions.json').write_text(json.dumps(dict(constraints=model['constraints'],issues=model['issues']),ensure_ascii=False,indent=2))
    (OUT/'model-data.js').write_text('window.WHITE_MODEL = '+json.dumps(model,ensure_ascii=False)+';\n')
    from PIL import Image,ImageDraw
    from calibrate_dimensions import font
    image=Image.new('RGB',(1280,850),'#eef2f5');draw=ImageDraw.Draw(image)
    def pt(p):return (65+p[0]*.087,125+p[1]*.087)
    draw.text((28,20),f"V{model['version']} 毫米布局 / 层高2600 / 平面墙边仍有暂定项",font=font(24),fill='#243541')
    draw.text((28,63),'外廓12800 × 6930；卫生间1720 × 1960；W05厚130；W11右段2140',font=font(19),fill='#526f81')
    for q in model['rooms']:
        for r in q['rings']:draw.polygon([pt(p) for p in r['points_mm']],fill='white',outline='#cbd6df')
    for q in model['walls']:draw.polygon([pt(p) for p in q['polygon_mm']],fill='#728c9e')
    for q in model['openings']:draw.line([pt(q['polygon_mm'][0]),pt(q['polygon_mm'][2])],fill='#90b8d0',width=3)
    for q in model['rooms']:
        x,y=pt(q['label_mm']);draw.text((x-48,y-10),q['name'],font=font(17),fill='#243541')
        draw.text((x-48,y+14),f"{q['area_m2']:.3f} m2",font=font(14),fill='#526f81')
    for q in model['issues']:
        x,y=pt(q['position_mm']);draw.rectangle((x-13,y-13,x+16,y+11),fill='#fff1ce',outline='#b78a41')
        draw.text((x-10,y-12),q['id'],font=font(15),fill='#775114')
    draw.text((28,786),'P1湿区墙边 / P2门窗高度 / '+('P3隔墙已连接' if connect_partition else 'P3 D02冲突')+' / P4入口与厨房门口 / P5尺寸链差80 / P6其他插值墙位',font=font(17),fill='#80602c')
    draw.text((28,818),'青灰为实体墙；蓝线为暂定门窗范围；分析封口不补成实体墙。原图与V21保持。',font=font(17),fill='#526f81')
    image.save(OUT/'metric-plan.png')
    lines=['# V22 可旋转三维白模','',
        '本轮用户指定层高2600mm，按图上标注和已确认值构造统一毫米布局候选，缺失和冲突标为暂定。无家具、装修材质或天花封顶。','',
        '查看器：http://127.0.0.1:8765/viewer/ 。服务关闭时在项目根目录运行 `.venv312/bin/python scripts/serve_white_model.py`。','',
        '![毫米布局](metric-plan.png)','',
        '## 实际步骤','',
        '1. 冻结读取V21，不覆盖像素墙、OCR、历史房间环和确认记录。',
        '2. 按外廓、顶/底/左右尺寸链建立毫米墙边平面；相邻识别线归并共面，未知端点分段插值。平面配对均保留候选状态。',
        '3. V21卫生间原点注册到全局[5340,280]，W05上/下边2240/2370，W19止于2240；W20从2370到3610。W11分界X10380，右端X12520，长2140。',
        '4. 在同一毫米输入上重做六区闭合与连续多边形面积；不沿用旧像素面积。卧室半门槛宽从局部134.375变为全局140，干区面积有小幅变化。',
        '5. 按0/900/2100/2300/2600高度带对实体取并集，避免墙角及共用墙重复。窗台900、窗顶2300、门顶2100仅为白模暂定值。',
        '6. 使用本地固定Three.js 0.180.0、OrbitControls及OBJExporter制作查看器。旋转/缩放/平移、俯视、剖切、暂定定位和OBJ导出均可操作。','',
        '## 当前尺寸约束','', '| 约束 | 标注mm | 模型mm | 状态 |','| --- | ---: | ---: | --- |']
    lines.extend(f"| {c['description']} | {c['value_mm']} | {c['actual_mm']} | {c['status']} |" for c in model['constraints'])
    lines+=['','数字满足不代表端点墙边已经用户确认。未用约束、原OCR和旧参考尺寸完整保存在model.json的source_dimensions。旧150/940、700凸起及330/240不用于补墙。','',
        '## 暂定与冲突','']
    for issue in model['issues']:lines += [f"### {issue['id']} {issue['title']}",'',issue['detail'],'']
    lines+=['## 面积与数据','', '| 区域 | 本版候选面积㎡ |','| --- | ---: |']
    lines.extend(f"| {r['name']} | {r['area_m2']:.6f} |" for r in model['rooms'])
    lines += ['',f"六区合计{sum(r['area_m2'] for r in model['rooms']):.6f}㎡。另有1处未归属碎片约0.000272㎡，单列；总外包面积62.9524㎡包含实体、窗带和分析排除带。V21报告保留为历史，非本版算量依据。",'',
        '- [model.json](model.json)：本版权威毫米墙体、房间环、分高实体并集、尺寸来源、残差与暂定项。',
        '- [recognition.json](recognition.json)：原像素识别及历史字段保留；white_model指向本版，旧floor_plan_candidate仍属V21。',
        '- [provisional-dimensions.json](provisional-dimensions.json)：暂定项和尺寸约束单独导出。',
        '- [white-model-metres.obj](white-model-metres.obj)：查看器导出的白模，单位米、Y向上；数据JSON单位毫米、Z为竖向。',
        '- [白模预览](white-model.png)：浏览器渲染导出；模型无装修贴图。','',
        '## 检查与复现','',
        '```sh','.venv312/bin/python scripts/build_white_model.py','.venv312/bin/python -m unittest discover -s tests -q','.venv312/bin/python scripts/serve_white_model.py','```','',
        '46项检查通过，包括确认约束、W05净长、父墙排除、六区毫米环面积、面积收支、地面与实体不重叠、D02不切墙及原V21不修改。浏览器验证渲染、自动旋转、俯视、暂定定位、1200剖切与2600恢复、OBJ导出。',
        'OBJ/预览通过查看器导出后归档到本目录；重建数据后如几何变化，重新导出。Python运行依赖不变，Three.js运行文件已本地存放，可离线查看；Playwright安装依赖冲突，交互验证改用已连接浏览器。','',
        '剖切只裁剪显示，不改变数据和OBJ墙高。2600暂按地面至墙顶，无楼板/吊顶构造厚度；未做完整实体拓扑定稿、最终墙面面积或施工算量。']
    report='\n'.join(lines)+'\n'
    if connect_partition:
        report=report.replace('V22','V23').replace('46项检查通过','56项检查通过').replace('scripts/build_white_model.py','scripts/connect_bathroom_partition.py')
        report=report.replace('无家具、装修材质或天花封顶。','已按用户需求补充白模物件及可隐藏遮光顶板，无装修材质。')
        report=report.replace('按0/900/2100/2300/2600高度带','按窗台、门顶、各窗顶及墙顶的实际高度带').replace('窗台900、窗顶2300、门顶2100仅为白模暂定值。','窗高按用户确认值；窗台900与门顶2100仍为暂定，窗顶由两者推导。')
        report+='\n## 本轮隔墙连接修正\n\n按用户截图将卧室与卫生间之间W17/W23的细缝连接，新增W25实体，厚280mm沿用相邻墙，层高2600mm。原CL-BATH-SLIT由地面分析封口改为实体，不再在analysis_closures中重复保留。W17/W23原ID和卧室正常门口D01保留；D02只作旧符号，不另切洞。连接关系CON-W17-W23单独保存，P3移入resolved_issues，其余5项暂定不变。原像素墙作为历史证据不覆盖，本版实际几何见model.json。\n\n六区地面轮廓和面积与V22相同：补墙位置此前已排除为分析封口。实体足迹增加的面积与分析排除带减少的面积相等，保持总账守恒。V22归档保持，当前查看器加载V23。\n'
        report+='\n## 顶部遮光修正（V23-lighting-1）\n\n用户确认增加不透光顶板，可隐藏查看。顶板覆盖外包轮廓，名义高2600mm，显示面上偏2mm避免共面闪烁，厚度未指定。隐藏只关闭颜色/主视图深度写入，物体仍参与阴影深度渲染，因此不会重新变成露天采光。采用RGBA阴影深度，墙面接收阴影；半球补光从1.8降为0.28，主方向光2.8，模拟从门窗进入的直射光。环境补光仅保证暗部可读，不是精确日照或多次反射模拟。\n\n顶板是独立采光示意面，不参与已确认结构实体、地面面积及结构OBJ算量。model.json.rendering保存显示/遮光约定；浏览器已验证显示开关、隐藏后遮光保留，预览按隐藏表面保留遮光归档。\n'
        report+='\n## 窗高确认（V23-window-heights-1）\n\n两卧室N04/N05窗高1410；卫生间N01窗高1440；客厅/餐厅区N02、厨房N03窗高1430，单位毫米，均为用户确认。客厅按现有客厅/餐厅区外窗N02对应，不更改ROOM-04次卧名称。窗台900仍暂定，因此窗顶分别2310、2340、2330为派生暂定标高，不表示窗台已确认。旧CH/LD原始识别保留历史。\n\n高度带按0、900、2100、2310、2330、2340、2600动态取并集，保证每扇窗洞与上方实体正确。地面轮廓和面积不变；OBJ及预览重新导出。修改前快照保存于history/before-confirmed-window-heights/。\n'
        report+='\n## 红标室内光源（V23-indoor-lights-1）\n\n按用户截图补入12处灯光：卧室2、卫生间2、干区4、次卧1、餐厅/玄关2、厨房1。红色粗圆圈/圆角矩形作为灯位，原图细红墙线和家具不参与。截图位置经锚点和原毫米平面映射估算；卫生间单独使用已纠正的局部深度。灯高暂按2500mm，光色/亮度/120度光束均为预览暂定。\n\n使用带阴影的向下聚光近似，圆形/矩形仅示意标记形状，不指定灯具产品；墙面阻挡灯光，顶板持续遮光。可开关室内灯、调整总亮度和隐藏灯位标记。灯光与标记不计结构OBJ及地面面积。配置与截图位于references/lighting，模型rendering.indoor_lighting保存副本。修改前预览/数据保存在history/before-indoor-lights/。\n'
        report+='\n## 柔和光照修正（V23-soft-lighting-1）\n\n针对顶部和上半墙面过暗、射灯光斑过强，调整为柔和直射加间接反射近似：半球补光0.65、暖中性漫反射补光0.45，室外方向光1.8；12处原灯位不变，直射强度乘0.7、光束140度、边缘完全柔化，ACES曝光1.05。顶板仍完整投影遮光，未取消顶部遮挡；上部提亮来自模拟墙顶漫反射的环境补光，不是重新开放天光。此为实时预览近似，非路径追踪。查看器可调柔和补光。修改前预览保存于history/before-soft-lighting/。\n'
        report+='\n## 按用户要求补充白模物件（V23-white-fixtures-1）\n\n新增7项：卫生间马桶、干区台面、厨房半开双轨移门、L形台面、水槽和油烟机、餐厅冰箱。位置参考原图符号，尺寸、安装高度、半开状态及预留距离均为候选；采用白色素面，无装修贴图。台面高850、移门高2100、冰箱高1850、马桶背水箱高800；水槽真实留孔、盆体深200和白模龙头；油烟机底1770、顶部2500。详见references/fixtures/white-fixtures.json。\n\n物件为独立fixture_layout，不新增墙、不扣地面面积；原结构OBJ保留，完整白模另导出white-model-furnished-metres.obj。显示开关可隐藏物件，重新计算阴影；导出完整模型始终包含物件。修改前快照保存在history/before-white-fixtures/。\n'
    if connect_partition:
        report+='\n## 厨房三扇玻璃移门修正（V23-white-fixtures-2）\n\n用户确认三扇、玻璃、靠冰箱收拢；F03保留原门洞位置，三片透明玻璃配白框，收拢在平面Y较小的F07冰箱侧。当前以三扇叠放开启示意，折叠/联动五金及具体开启角度仍暂定；门高2100及洞口尺寸沿用候选。玻璃透光为实时近似，玻璃面不投不透明阴影，边框仍投影。完整OBJ包含三扇几何，但OBJ不保存玻璃透射外观。结构、地面和其他物件不变；修改前归档history/before-kitchen-glass-door/。\n'
    if connect_partition:
        report+='\n## 卫生间墙砖预览（V23-bathroom-tiles-1）\n\n参考assets/weishengjian.jpg：马桶F01背后的W19室内侧铺浅绿色亮面小方砖，卫生间其余实体墙面铺暖白大砖；满高2600，保留窗洞及实际墙体空隙。绿砖100×100、白砖300×600、缝2mm均为视觉暂定规格。以程序化釉面、砖缝和轻微色差近似照片，不投影照片中的洁具/反光。配置references/finishes/bathroom-tiles.json，模型wall_finishes保留副本。材质表面跟随剖切，不计结构OBJ/地面面积；OBJ仍导出白模几何。修改前归档history/before-bathroom-tiles/。\n'
    if connect_partition:
        report+='\n## 墙砖范围与白砖规格纠正（V23-bathroom-tiles-2，替代上一轮）\n\n用户确认白砖400×800mm竖铺，只保留大砖接缝；绿色仅在与马桶同侧、靠窗的淋浴段，水箱背后恢复白砖。W19内侧Y280～1110暂作830深淋浴段，准确分界待实测，方向与范围语义已确认；其他三侧全白。移除白砖凹凸贴图，调整阴影偏移消除细条纹伪影。结构和面积保持，旧预览归档history/before-shower-tile-correction/。\n'
    if connect_partition:
        report+='\n## 真实瓷砖PBR与亮釉（V23-bathroom-glossy-pbr-1）\n\n使用Poly Haven Interior Tiles（Charlotte Baglioni，CC0）的1K diffuse/normal/roughness本地素材，仅采样砖面并按参考图重新调色、重排毫米网格，不沿用素材的菱形缝。白400×800竖铺、绿100×100及830淋浴段保持。亮釉clearcoat=1，低粗糙度、微法线与砖缝差异；在卫生间中心以完整墙高和不透光顶板捕获一次房间环境，PMREM作为瓷砖反射。不是商品同款测量材质，也不是动态光线追踪。配置及来源见references/finishes和assets/materials/interior-tiles/source.json，离线可用。结构/面积/OBJ保持，修改前history/before-glossy-pbr/。\n'
    if connect_partition:
        report+='\n## 真实感校验：物理渲染对照（V23-bathroom-cycles-1）\n\n上一轮实时预览仍呈平涂感，不能把PBR接入等同照片真实感。本轮导入相同结构/白模物件，使用Blender Cycles固定视角渲染；实际砖片、窄倒角、凹入砖缝与釉面起伏参与反射，顶板不透光，N01窗光和两处原卫生间灯位提供面光，多次反射计算间接光。白400×800竖铺、淋浴段绿色及所有原几何保持；9mm渲染表皮、倒角、光功率均暂定，不回写结构和面积。\n\n配置references/finishes/bathroom-cycles.json，入口scripts/render_bathroom_cycles.py，图像及可编辑blend见photoreal/。实时预览和高清固定视角分别提供，未声称网页已有同等动态渲染质量。\n'
    if connect_partition:
        report+='\n## 卫生间精细渐进预览（V23-bathroom-progressive-1）\n\n独立入口/ viewer/bathroom /（实际路径无空格），导入与Cycles同源的bathroom-detail.glb，含356网格、绿234片/裁片、白68片/裁片，饰面真实倒角/凹缝。Noise釉面起伏从Blender烘焙为两张512px高度图。保持原全屋墙体白模作为遮挡上下文，精细材质只用于卫生间。\n\n拖动时渲染同一精细场景的快速预览；停止250ms后WebGPU路径追踪累积32/96/256采样并用本地OIDN降噪，相机变化清空旧采样。原不透光顶板继续参与光线遮挡。两种参考相机从Blender导出实际视场角和位置，可同视角滑动对比Cycles。进入手动旋转退出固定对比，避免错位图误作一致结果。材质转换、色调和积分器仍有差异。所有代码/模型/降噪权重本地部署；版本和数据见references/finishes/bathroom-progressive.json。\n'
    if connect_partition:
        report+='\n## 卫生间双模式可旋转预览（V23-bathroom-baked-1）\n\n按用户最新要求暂缓烘焙，默认快速32采样、手动开始的可旋转渐进模式，移动视角后清空并暂停；烘焙脚本、已有试验光照和手动切换入口保留，但不自动执行烘焙或加载烘焙资产。两种模式切换不复位相机。移除两查看器中固定Cycles图入口及滑动覆盖图，历史物理场景和图像只保留复现档案。烘焙使用独立UV1及2048²线性HDR，不烘入高光/色调映射；基础色乘归一化光照，实时釉面反射单独计算，避免重复漫反射补光。结构、房间面积、窗洞、物件和已确认铺贴保持。光照/墙体改变需重新烘焙；单一局部探针不等于精确光线追踪。配置references/finishes/bathroom-baked.json，脚本scripts/bake_bathroom_lighting.py，阶段性状态见bathroom-baked-validation.json；最终效果与性能对比未验收，完整步骤见主文档最新补充。\n'
    if connect_partition:
        report+='\n## 近墙穿透观察（V23-bathroom-progressive-4）\n\n默认开启穿透近墙，房间内不裁切；相机在卫生间外侧时按观察侧自动建立临近墙/顶板裁切面，视觉内偏12mm跨过9mm饰面。快速预览使用clipShadows=false的ClippingGroup，渐进模式只前移相机首条射线；完整实体、阴影和反射射线保持。不使用材质透明或删除墙体。新增外侧观察预设及开关，变更后清空采样、等待手动开始。烘焙仍暂缓、不自动加载。\n'
    if connect_partition:
        report+='\n## 其他房间地面补齐（V23-bathroom-progressive-5）\n\n原卫生间精细GLB只有卫生间地面，其他房间地面缺失。本轮按model.rooms毫米轮廓在运行时补入其余5区不透明地面，顶面0、向下90mm为沿用白模的展示厚度，不是结构板厚确认。其他地面独立于近墙裁切组；首条射线若先撞到卫生间以外地面，保留原起点，避免穿墙逻辑跳过地面。GLB、毫米实体及面积不变，不启动烘焙。\n'
        report+='\n## 网页实时增强（V23-bathroom-realtime-1）\n\n默认enhanced，独立精细光栅场景，带阴影聚光灯近似原面光源、GTAO、SSR与完整房间局部反射；不烘焙、不读取光照资产。正常拖动内部70%分辨率，停下100%；同路径性能测试固定100%尺寸。保留渐进32采样手动切换/开始及近墙穿透，其他房间地面不透明。反射仅运行时捕获六个方向，主视图裁切不影响阴影和环境捕获；间接光仍是补光近似。配置bathroom-realtime.json，效果/性能/限制见docs/卫生间网页实时增强.md。\n'
    (OUT/'review.md').write_text(report)
    print(json.dumps(dict(walls=len(model['walls']),rooms=[(r['name'],round(r['area_m2'],4)) for r in model['rooms']],issues=len(model['issues'])),ensure_ascii=False))


if __name__=='__main__':export()
