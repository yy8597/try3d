"""Bake camera-independent diffuse lighting; preserve separate live specular reflection.

Run Blender -b output/v23-connected-partition/photoreal/bathroom-cycles.blend
    -t 8 --python scripts/bake_bathroom_lighting.py
The original .blend and detail GLB are never overwritten.
"""
import bpy, json, time, hashlib, math, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/v23-connected-partition/photoreal'
scene = bpy.context.scene
started = time.monotonic()
scene.render.engine = 'CYCLES'
scene.cycles.samples = 256
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 10
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'METAL'
    if any(d.use for d in prefs.devices):
        scene.cycles.device = 'GPU'
except Exception as error:
    print('BAKE_CPU_FALLBACK', error, flush=True)
# Blender 4.1 Metal image baking crashes on this host; CPU baking is offline only.
scene.cycles.device = 'CPU'

# Apply exactly the geometry modifiers used by the progressive GLB, then join
# receivers to share one non-overlapping light atlas. Other rooms still occlude.
bpy.ops.object.select_all(action='DESELECT')
chosen = [o for o in scene.objects if o.type == 'MESH' and o.name.startswith(
    ('green tile', 'white tile', 'Grout backing', 'Opaque ceiling',
     'Window edge', 'Ceiling lamp', 'F01', 'walls_', 'ROOM-02'))]
source_names = sorted(o.name for o in chosen)
for ob in chosen:
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for modifier in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    ob.select_set(False)
for ob in chosen:
    ob.select_set(True)
bpy.context.view_layer.objects.active = chosen[0]
bpy.ops.object.join()
ob = bpy.context.object
ob.name = 'Bathroom lightmapped detail'
ob.data.uv_layers[0].name = 'UVMap'
ob.data.uv_layers.new(name='Lightmap')
ob.data.uv_layers.active_index = 1
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003,
                         area_weight=1, correct_aspect=True, scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
# Whole-plan context has a much larger surface area than the bathroom. Give
# bathroom UV islands priority; otherwise tiny cut tiles get sub-pixel lighting.
uvs = ob.data.uv_layers.active.data
parent = list(range(len(ob.data.polygons)))
def find(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i
owners = {}
for p in ob.data.polygons:
    for li in p.loop_indices:
        key = tuple(round(v, 6) for v in uvs[li].uv)
        if key in owners:
            parent[find(p.index)] = find(owners[key])
        else:
            owners[key] = p.index
islands = {}
for p in ob.data.polygons:
    islands.setdefault(find(p.index), []).append(p)
for polygons in islands.values():
    loops = [li for p in polygons for li in p.loop_indices]
    points = [uvs[i].uv.copy() for i in loops]
    cx = sum(v.x for v in points)/len(points)
    cy = sum(v.y for v in points)/len(points)
    relevant = any(-.01 <= (ob.matrix_world @ p.center).x <= 1.73 and
                   -.01 <= (ob.matrix_world @ p.center).y <= 1.97 and
                   -.1 <= (ob.matrix_world @ p.center).z <= 2.7 for p in polygons)
    factor = 8 if relevant else .125
    for li in loops:
        v = uvs[li].uv
        v.x = cx+(v.x-cx)*factor
        v.y = cy+(v.y-cy)*factor
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=True, margin=.002, scale=True)
bpy.ops.object.mode_set(mode='OBJECT')
image = bpy.data.images.new('Bathroom diffuse irradiance', width=2048, height=2048,
                            alpha=False, float_buffer=True)
image.colorspace_settings.name = 'Non-Color'
for material in ob.data.materials:
    if material is None or not material.use_nodes:
        continue
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.name = 'BAKE_TARGET'
    node.image = image
    material.node_tree.nodes.active = node
scene.render.bake.use_pass_direct = True
scene.render.bake.use_pass_indirect = True
scene.render.bake.use_pass_color = False
scene.render.bake.margin = 8
scene.render.bake.use_clear = True
print('BAKE_START', len(source_names), len(ob.data.polygons), flush=True)
bpy.ops.object.bake(type='DIFFUSE', uv_layer='Lightmap')
# Linear floating HDR: no exposure, AgX or material albedo burned into lighting.
scene.view_settings.view_transform = 'Raw'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
scene.render.image_settings.file_format = 'HDR'
image.save_render(str(OUT / 'bathroom-diffuse-light-raw.hdr'), scene=scene)
shutil.copy2(OUT / 'bathroom-diffuse-light-raw.hdr', OUT / 'bathroom-diffuse-light.hdr')
for material in ob.data.materials:
    if material is None or not material.use_nodes:
        continue
    nodes = material.node_tree.nodes
    nodes.remove(nodes['BAKE_TARGET'])
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            for field in ['Normal', 'Coat Normal']:
                for link in list(node.inputs[field].links):
                    material.node_tree.links.remove(link)
# Original cube UVs remain TEXCOORD_0; unique atlas UVs are TEXCOORD_1.
ob.data.uv_layers.active_index = 0
ob.data.uv_layers[0].active_render = True
bpy.ops.export_scene.gltf(filepath=str(OUT / 'bathroom-lightmapped.glb'),
    export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
    export_materials='EXPORT', export_texcoords=True, export_extras=True,
    export_cameras=False, export_lights=False)
model = json.loads((OUT.parent / 'model.json').read_text())
signature = hashlib.sha256(json.dumps({k: model[k] for k in
    ['walls', 'solids', 'rooms', 'openings', 'fixture_layout']},
    sort_keys=True, separators=(',', ':')).encode()).hexdigest()
manifest = dict(revision='V23-bathroom-baked-1', unit='metres', up='Y',
    model='bathroom-lightmapped.glb', lightmap='bathroom-diffuse-light.hdr',
    resolution=[2048, 2048], samples=256, uv_channel=1,
    bake_passes=['DIFFUSE_DIRECT', 'DIFFUSE_INDIRECT'], albedo_included=False,
    glossy_included=False, tone_mapping_baked=False,
    source_blend='bathroom-cycles.blend', source_mesh_count=len(source_names),
    uv_allocation='bathroom_islands_8x_context_0.125x_then_repack',
    source_mesh_names=source_names, geometry_signature_sha256=signature,
    bake_elapsed_seconds=round(time.monotonic()-started, 2),
    bake_device='CPU', blender_version=bpy.app.version_string,
    source_blend_sha256=hashlib.sha256((OUT/'bathroom-cycles.blend').read_bytes()).hexdigest(),
    reflection=dict(method='local_cube_probe_specular_only', resolution=256,
                    position_m=[.86, 1.4, -.98], update='once_after_loading',
                    view_dependent=True, parallax_corrected=True, projection_bounds_m=[[0,0,-1.96],[1.72,2.6,0]]),
    limitations=['Static diffuse shadows; rebake after light/geometry changes',
      'Probe reflections are view-dependent approximations, not traced contact reflections',
      'Unspecified tile/shower/light measurements remain provisional'])
(OUT / 'baked-lighting.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
print('BAKE_COMPLETE', manifest['bake_elapsed_seconds'], flush=True)
