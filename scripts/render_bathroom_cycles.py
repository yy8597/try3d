"""Dimension-driven bathroom material check; run with Blender 4.1+ in background.
Existing structural OBJ stays authoritative. Tile thickness/bevel/light powers are preview settings.
"""
import bpy, json, math, random, sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/v23-connected-partition/photoreal'
MODEL=json.loads((ROOT/'output/v23-connected-partition/model.json').read_text())
SPEC=MODEL['wall_finishes']
GREEN_START,GREEN_END=SPEC['green_face']['along_y_mm']
CONFIG=json.loads((ROOT/'references/finishes/bathroom-cycles.json').read_text())
GEOMETRY_ONLY='--geometry-only' in sys.argv
random.seed(23)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.render.engine='CYCLES'
scene.cycles.samples=CONFIG['samples'];scene.cycles.use_denoising=True;scene.cycles.max_bounces=10
scene.cycles.diffuse_bounces=5;scene.cycles.glossy_bounces=5;scene.cycles.transmission_bounces=6
try:
 prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='METAL';prefs.get_devices()
 devices=[d for d in prefs.devices if d.type=='METAL']
 if devices:
  for d in prefs.devices:d.use=d.type=='METAL'
  scene.cycles.device='GPU'
 print('CYCLES_DEVICES',[(d.name,d.type,d.use) for d in prefs.devices],flush=True)
except Exception as e:print('CPU fallback',e,flush=True)
scene.render.resolution_x=850;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=CONFIG['exposure_ev']
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.72,.81,1,1);scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.28

def linear(hexcolor):
 h=hexcolor.lstrip('#');c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
 return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in c)+(1,)

def mat(name,color,rough=.3,coat=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=linear(color);n.inputs['Roughness'].default_value=rough;n.inputs['Coat Weight'].default_value=coat;n.inputs['Coat Roughness'].default_value=.095;n.inputs['IOR'].default_value=1.52
 return m
white=mat('White glazed ceramic 400x800',CONFIG['white_glaze_color'],.16,1)
green=mat('Sage glazed ceramic 100x100',CONFIG['green_glaze_color'],.18,1)
grout=mat('Recessed warm grout','#d3d0c8',.8)
porcelain=mat('White porcelain props','#f1f1eb',.18,.65)
structure=mat('White model substrate','#e6e6df',.8)
# Glaze waviness changes reflected light; it is not a painted stripe pattern.
for material,strength,scale in [(green,.00045,3.5),(white,.000035,5)]:
 nodes=material.node_tree.nodes;links=material.node_tree.links
 tex=nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=scale;tex.inputs['Detail'].default_value=2;tex.inputs['Roughness'].default_value=.6
 bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.22;bump.inputs['Distance'].default_value=strength
 links.new(tex.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal']);links.new(bump.outputs['Normal'],nodes.get('Principled BSDF').inputs['Coat Normal'])

def cube(name,lo,hi,material,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=tuple((a+b)/2 for a,b in zip(lo,hi)))
 ob=bpy.context.object;ob.name=name;ob.dimensions=tuple(b-a for a,b in zip(lo,hi));bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);ob.data.materials.append(material)
 if bevel:
  mod=ob.modifiers.new('Ceramic edge radius','BEVEL');mod.width=bevel;mod.segments=3
  mod=ob.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return ob

# Three.js OBJ: X-right, Y-up, plan-Y maps to +Z. Import to Blender Z-up.
bpy.ops.wm.obj_import(filepath=str(ROOT/'output/v23-connected-partition/white-model-furnished-metres.obj'),forward_axis='NEGATIVE_Z',up_axis='Y')
for ob in list(bpy.context.selected_objects):
 ob.location.x+=1.06;ob.location.y-=1.225
 ob.data.materials.clear();ob.data.materials.append(porcelain if ob.name.startswith('F') else structure)
 if ob.name.startswith('F01'):
  mod=ob.modifiers.new('Porcelain softened edges','BEVEL');mod.width=.002;mod.segments=3
print('TOILET_BOUNDS',[(o.name,tuple(round(v,3) for v in o.location)) for o in bpy.data.objects if o.name.startswith('F01')][:2],flush=True)

# Recover actual room-facing union edges, including window splits and wall gaps.
def room_faces():
 for band in MODEL['solids']:
  for ring in band['rings']:
   for a,b in zip(ring['points_mm'],ring['points_mm'][1:]):
    if abs(a[0]-b[0])<.001 and (abs(a[0]-5340)<.01 or abs(a[0]-7060)<.01):
     low=max(280,min(a[1],b[1]));high=min(2240,max(a[1],b[1]));axis='x';plane=a[0];normal=1 if abs(plane-5340)<.01 else -1
    elif abs(a[1]-b[1])<.001 and (abs(a[1]-280)<.01 or abs(a[1]-2240)<.01):
     low=max(5340,min(a[0],b[0]));high=min(7060,max(a[0],b[0]));axis='y';plane=a[1];normal=1 if abs(plane-280)<.01 else -1
    else:continue
    if high>low:yield axis,plane,normal,low,high,band['bottom_mm'],band['top_mm']

def wall_box(axis,plane,normal,u0,u1,z0,z1,depth):
 # Plan mm to bathroom local metres, north = +Y.
 if axis=='x':
  xx=(plane-5340)/1000;xa=xx+normal*.001;xb=xx+normal*depth
  return (min(xa,xb),(2240-u1)/1000,z0/1000),(max(xa,xb),(2240-u0)/1000,z1/1000)
 yy=(2240-plane)/1000;ya=yy-normal*.001;yb=yy-normal*depth
 return ((u0-5340)/1000,min(ya,yb),z0/1000),((u1-5340)/1000,max(ya,yb),z1/1000)

count={'green':0,'white':0};face_count=0
# Full tiles share global grids even across height bands. Join intersections before beveling,
# so window-height bands do not create artificial horizontal seams.
rects={}
for axis,plane,n,low,high,z0,z1 in room_faces():
 cuts=[low,high]
 if axis=='x' and abs(plane-7060)<.01:cuts+= [v for v in SPEC['green_face']['along_y_mm'] if low<v<high]
 cuts=sorted(cuts)
 for lo,hi in zip(cuts,cuts[1:]):
  mid=(lo+hi)/2;kind='green' if axis=='x' and abs(plane-7060)<.01 and GREEN_START<=mid<=GREEN_END else 'white'
  config=SPEC[kind];tw,th=config['tile_mm'];g=config['grout_mm'];origin=280 if axis=='x' else 5340
  # Substrate for grout gaps is independent of glazed face roughness.
  b0,b1=wall_box(axis,plane,n,lo,hi,z0,z1,.002);cube('Grout backing',b0,b1,grout)
  for i in range(math.floor((lo-origin)/tw),math.ceil((hi-origin)/tw)):
   for j in range(math.floor(z0/th),math.ceil(z1/th)):
    u0=max(lo,origin+i*tw+g/2);u1=min(hi,origin+(i+1)*tw-g/2);v0=max(z0,j*th+g/2);v1=min(z1,(j+1)*th-g/2)
    if u1<=u0 or v1<=v0:continue
    key=(axis,plane,n,kind,i,j,round(u0,4),round(u1,4));rects.setdefault(key,[]).append([v0,v1])

variants=[]
for i in range(9):
 v=green.copy();v.name='Sage glaze tone '+str(i);bs=v.node_tree.nodes.get('Principled BSDF');c=list(bs.inputs['Base Color'].default_value);factor=.965+i*.009
 bs.inputs['Base Color'].default_value=tuple(c[k]*factor for k in range(3))+(1,);variants.append(v)
for key,spans in rects.items():
 axis,plane,n,kind,i,j,u0,u1=key;merged=[]
 for a,b in sorted(spans):
  if merged and a<=merged[-1][1]+.01:merged[-1][1]=max(merged[-1][1],b)
  else:merged.append([a,b])
 for z0,z1 in merged:
  lo,hi=wall_box(axis,plane,n,u0,u1,z0,z1,.009)
  cube(kind+' tile',lo,hi,random.choice(variants) if kind=='green' else white,.00065 if kind=='green' else .00045);count[kind]+=1
import runpy
shower_spec=json.loads((ROOT/'references/fixtures/bathroom-shower.json').read_text())
runpy.run_path(str(ROOT/'scripts/build_bathroom_shower.py'))['build_shower'](cube,porcelain,shower_spec)
cube('Opaque ceiling',(0,0,2.6),(1.72,1.96,2.66),structure)
surface_spec=json.loads((ROOT/'references/finishes/bathroom-surfaces.json').read_text())
runpy.run_path(str(ROOT/'scripts/build_bathroom_surfaces.py'))['build_surfaces'](cube,mat,surface_spec)
# Window frame at the measured N01 aperture (540 x 1440, sill provisional 900).
for lo,hi in [((.43,1.958,.9),(.45,2.0,2.34)),((.95,1.958,.9),(.97,2.0,2.34)),((.43,1.958,.9),(.97,2.0,.92)),((.43,1.958,2.32),(.97,2.0,2.34))]:cube('Window edge preview',lo,hi,porcelain,.001)

def area(name,location,target,power,width,height,color):
 data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='RECTANGLE';data.size=width;data.size_y=height;data.color=color
 ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);ob.location=location;ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler();return ob
area('Daylight through N01',(.70,2.3,1.65),(1.3,.55,1.1),170,.54,1.44,(.88,.94,1))
for q in MODEL['rendering']['indoor_lighting']['lights']:
 if q['room_id']!='ROOM-02':continue
 x,y=q['position_mm'];loc=((x-5340)/1000,(2240-y)/1000,2.56)
 area(q['id']+' ceiling panel',loc,(loc[0],loc[1],0),24,.40,.21,(1,.94,.86))
 panel=mat('Lamp diffuser '+q['id'],'#fffcf3',.3);bs=panel.node_tree.nodes.get('Principled BSDF');bs.inputs['Emission Color'].default_value=(1,.94,.86,1);bs.inputs['Emission Strength'].default_value=3
 cube('Ceiling lamp preview',(loc[0]-.20,loc[1]-.105,2.565),(loc[0]+.20,loc[1]+.105,2.58),panel,.005)

bpy.ops.object.camera_add(location=(.16,.13,1.55));cam=bpy.context.object;cam.name='Bathroom interior camera';target=Vector((1.68,1.12,1.36));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=18;cam.data.sensor_width=36;cam.data.clip_start=.025;scene.camera=cam
OUT.mkdir(exist_ok=True)
meta={'source_model':'output/v23-connected-partition/model.json','renderer':'Blender Cycles','version':bpy.app.version_string,'unit':'metres','samples':scene.cycles.samples,'exposure_ev':scene.view_settings.exposure,'configuration':CONFIG,'tile_counts':count,'confirmed_white_tile_mm':[400,800],'green_region_plan_y_mm':[GREEN_START,GREEN_END],'geometry_status':'render_only_finish_thickness_9mm_bevel_and_window_frame_provisional','floor_material':'existing white model unchanged','lights':'two original bathroom positions area-light approximation and N01 daylight; powers provisional','structure_modified':False}
if GEOMETRY_ONLY:
 meta['floor_material']=surface_spec['floor']
 meta['ceiling_finish']=surface_spec['ceiling']
 meta['renderer']='geometry_only_no_render_or_bake'
 (OUT/'geometry-settings.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
 bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'bathroom-geometry.blend'))
 print('GEOMETRY_ONLY_DONE',count,flush=True)
else:
 (OUT/'render-settings.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
 bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'bathroom-cycles.blend'))
 scene.render.filepath=str(OUT/'bathroom-cycles.png');bpy.ops.render.render(write_still=True)
 print('RENDER_DONE',count,str(OUT/'bathroom-cycles.png'),flush=True)
 # Matching wall close-up for judging glaze, seams and edge roll rather than an aerial white-model view.
 cam.location=(.28,.12,1.65);target=Vector((1.71,1.13,1.6));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=48
 scene.render.resolution_x=1000;scene.render.resolution_y=850
 scene.render.filepath=str(OUT/'bathroom-tiles-closeup.png');bpy.ops.render.render(write_still=True)
 print('CLOSEUP_DONE',flush=True)
