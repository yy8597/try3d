"""Export the saved Cycles validation scene to a portable detail GLB and baked glaze height maps.
Run: Blender -b output/v23-connected-partition/photoreal/bathroom-cycles.blend --python scripts/export_bathroom_preview.py
"""
import bpy,json,math,hashlib,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/v23-connected-partition/photoreal';scene=bpy.context.scene
GEOMETRY_ONLY='--geometry-only' in sys.argv
scene.cycles.samples=4
# Bake the exact Blender noise graph into the existing cube UVs. This supplements glTF's portable PBR fields.
if not GEOMETRY_ONLY:
 for prefix,file in [('green tile','green-glaze-height.png'),('white tile','white-glaze-height.png')]:
  ob=next(o for o in scene.objects if o.name.startswith(prefix));material=ob.active_material
  bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
  nodes=material.node_tree.nodes;links=material.node_tree.links;output=next(n for n in nodes if n.type=='OUTPUT_MATERIAL');noise=next(n for n in nodes if n.type=='TEX_NOISE');original=output.inputs['Surface'].links[0].from_socket
  emission=nodes.new('ShaderNodeEmission');links.new(noise.outputs['Fac'],emission.inputs['Color']);links.new(emission.outputs[0],output.inputs['Surface'])
  image=bpy.data.images.new(file,width=512,height=512,alpha=False);image.colorspace_settings.name='Non-Color'
  target=nodes.new('ShaderNodeTexImage');target.image=image;nodes.active=target
  bpy.ops.object.bake(type='EMIT',use_clear=True,margin=4)
  image.filepath_raw=str(OUT/file);image.file_format='PNG';image.save()
  links.new(original,output.inputs['Surface']);nodes.remove(emission);nodes.remove(target)
 

# Procedural normals are supplied by the baked height maps in the browser, rather than silently dropped on export.
for material in bpy.data.materials:
 if not material.use_nodes:continue
 for node in material.node_tree.nodes:
  if node.type=='BSDF_PRINCIPLED':
   for field in ['Normal','Coat Normal']:
    for link in list(node.inputs[field].links):material.node_tree.links.remove(link)

bpy.ops.object.select_all(action='DESELECT');chosen=[]
for ob in scene.objects:
 keep=ob.type=='MESH' and (ob.name.startswith(('green tile','white tile','Grout backing','Opaque ceiling','Aluminium ceiling','Limestone floor','Window edge','Ceiling lamp','Shower ','F01','walls_')))
 if keep:ob.select_set(True);chosen.append(ob)
bpy.ops.export_scene.gltf(filepath=str(OUT/'bathroom-detail.glb'),export_format='GLB',use_selection=True,export_apply=True,export_yup=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_extras=True)

def camera(position,target,lens,width,height,reference):
 cam=scene.camera;cam.location=position;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
 scene.render.resolution_x=width;scene.render.resolution_y=height
 frame=cam.data.view_frame(scene=scene);fov=math.degrees(2*math.atan(max(abs(v.y/v.z) for v in frame)))
 convert=lambda p:[p[0],p[2],-p[1]]
 return dict(position=convert(position),target=convert(target),vertical_fov_deg=fov,reference_aspect=width/height,reference_image=reference)
manifest=dict(revision='V23-bathroom-progressive-1',model='bathroom-detail.glb',unit='metres',up='Y',
 source_blend=Path(bpy.data.filepath).name,tile_counts={kind:sum(o.name.startswith(kind+' tile') for o in chosen) for kind in ['green','white']},mesh_count=len(chosen),
 geometry='evaluated bevel geometry from geometry-only build; original full-plan wall context retained, only bathroom floor and toilet exported' if GEOMETRY_ONLY else 'same Cycles evaluated bevel geometry; original full-plan wall context retained, only bathroom floor and toilet exported',
 height_maps={'green':{'file':'green-glaze-height.png','bump_scale_m':.00045*.22},'white':{'file':'white-glaze-height.png','bump_scale_m':.000035*.22}},
 cameras={'interior':camera((.16,.13,1.55),(1.68,1.12,1.36),18,850,1000,'bathroom-cycles.png'),
 'closeup':camera((.28,.12,1.65),(1.71,1.13,1.6),48,1000,850,'bathroom-tiles-closeup.png')},
 environment={'linear_color':[.72,.81,1],'intensity':.28},exposure_ev=-.65,
 lights=[])
for ob in scene.objects:
 if ob.type=='LIGHT' and ob.data.type=='AREA':
  forward=ob.rotation_euler.to_matrix()@Vector((0,0,-1));pos=ob.location;tar=pos+forward
  manifest['lights'].append(dict(name=ob.name,position=[pos.x,pos.z,-pos.y],target=[tar.x,tar.z,-tar.y],power_w=ob.data.energy,width_m=ob.data.size,height_m=ob.data.size_y,color=list(ob.data.color)))
manifest['height_map_generation']='existing_UV_compatible_maps_retained_no_bake' if GEOMETRY_ONLY else 'baked_from_source_procedural_glaze'
manifest['notes']=['glTF Principled-to-physical conversion differs from Cycles BSDF','AgX medium-high contrast is not numerically identical to Three AgX','material thickness and light powers remain provisional; equal colour-section ratio confirmed, toilet centring provisional','mesh modifiers and grout are real geometry; height maps preserve micro glaze variation']
model=json.loads((ROOT/'output/v23-connected-partition/model.json').read_text())
manifest['geometry_signature_sha256']=hashlib.sha256(json.dumps({k:model[k] for k in ['walls','solids','rooms','openings','fixture_layout']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
manifest['asset_sha256']=hashlib.sha256((OUT/'bathroom-detail.glb').read_bytes()).hexdigest()
manifest['shower_preview']=json.loads((ROOT/'references/fixtures/bathroom-shower.json').read_text())
manifest['surface_preview']=json.loads((ROOT/'references/finishes/bathroom-surfaces.json').read_text())
(OUT/'preview-scene.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print('PREVIEW_EXPORT_DONE',len(chosen),flush=True)
