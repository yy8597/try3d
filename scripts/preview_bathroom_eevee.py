"""Independent Blender 4.1 EEVEE preview; never bakes or overwrites source assets.
Build: Blender -b --python scripts/preview_bathroom_eevee.py
Open generated .blend normally; optional -- --benchmark measures actual GUI redraws.
"""
import argparse
import hashlib
import json
import math
import statistics
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/v23-connected-partition/eevee'
CONFIG = json.loads((ROOT / 'references/finishes/bathroom-eevee.json').read_text())
parser = argparse.ArgumentParser()
parser.add_argument('--benchmark', action='store_true')
parser.add_argument('--no-images', action='store_true')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def write_json(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def set_view(area, camera):
    space = area.spaces.active
    space.shading.type = 'RENDERED'
    space.shading.use_scene_world_render = True
    space.shading.use_scene_lights_render = True
    space.overlay.show_overlays = False
    space.clip_start = .025
    space.clip_end = 100
    space.lens = 18
    region = space.region_3d
    region.view_perspective = 'PERSP'
    region.view_rotation = camera.rotation_euler.to_quaternion()
    region.view_distance = .8
    region.view_location = camera.location + camera.rotation_euler.to_quaternion() @ Vector((0, 0, -.8))
    return region


def build():
    source = ROOT / CONFIG['source_blend']
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scene = bpy.context.scene
    scene.render.engine = CONFIG['renderer']
    e = scene.eevee
    e.gi_auto_bake = False
    e.taa_samples = CONFIG['viewport_samples']
    e.taa_render_samples = CONFIG['image_samples']
    e.use_taa_reprojection = True
    e.use_ssr = CONFIG['screen_space_reflections']
    e.use_ssr_halfres = True
    e.ssr_quality = .6
    e.ssr_thickness = .05
    e.ssr_border_fade = .12
    e.use_gtao = True
    e.gtao_distance = CONFIG['ambient_occlusion_distance_m']
    e.gtao_factor = CONFIG['ambient_occlusion_factor']
    e.use_gtao_bent_normals = True
    e.use_gtao_bounce = True
    scene.render.preview_pixel_size = str(CONFIG['viewport_pixel_size'])
    e.use_soft_shadows = True
    e.shadow_cube_size = '2048'
    e.shadow_cascade_size = '2048'
    e.use_bloom = False
    scene.render.resolution_x, scene.render.resolution_y = CONFIG['image_resolution']
    scene.render.resolution_percentage = 100
    scene.unit_settings.system = 'METRIC'
    # Keep all original geometry/floors opaque; only unrelated props are hidden.
    for obj in scene.objects:
        if obj.name.startswith(('F02', 'F03', 'F04', 'F05', 'F06', 'F07')):
            obj.hide_render = True
            obj.hide_set(True)
        if obj.type == 'LIGHT':
            obj.data.use_shadow = True
            obj.data.use_contact_shadow = CONFIG['contact_shadows']
    # No irradiance volume/lightmap. One broad low-power interior fill approximates
    # missing multi-bounce diffuse illumination; it remains explicitly provisional.
    data = bpy.data.lights.new('EEVEE approximate indirect fill (not measured)', 'AREA')
    data.energy = CONFIG['indirect_fill_watts']
    data.shape = 'DISK'
    data.size = 1.4
    data.color = (1, .97, .92)
    data.use_shadow = CONFIG['indirect_fill_casts_shadow']
    data.specular_factor = 0  # Do not invent an extra bright reflected lamp.
    fill = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(fill)
    fill.location = (.35, .25, 1.35)
    fill.rotation_euler = (Vector((1.5, 1.45, 1.3)) - fill.location).to_track_quat('-Z', 'Y').to_euler()
    camera = scene.camera
    camera.location = (.16, .13, 1.55)
    camera.rotation_euler = (Vector((1.68, 1.12, 1.36)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = 18
    scene['preview_notes'] = 'EEVEE 4.1: SSR + AO + approximate fill; no GI/lightmap/probe bake. Interior navigation. Web preview retained.'
    for screen in bpy.data.screens:
        views = [a for a in screen.areas if a.type == 'VIEW_3D']
        primary = max(views, key=lambda a: a.width * a.height) if views else None
        for area in views:
            if area == primary:
                set_view(area, camera)
            else:
                area.spaces.active.shading.type = 'SOLID'
    bpy.ops.object.select_all(action='DESELECT')
    OUT.mkdir(parents=True, exist_ok=True)
    # Avoid future save overwriting the Cycles source.
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / CONFIG['preview_blend']))
    report = dict(configuration=CONFIG, blender_version=bpy.app.version_string,
                  source_sha256=source_hash, source_unchanged=source_hash == hashlib.sha256(source.read_bytes()).hexdigest(),
                  model_sha256=hashlib.sha256((ROOT / 'output/v23-connected-partition/model.json').read_bytes()).hexdigest(),
                  tile_counts={p: sum(o.name.startswith(p + ' tile') for o in scene.objects) for p in ['green', 'white']},
                  opaque_ceiling=bool(scene.objects.get('Opaque ceiling')),
                  images=[], viewport_benchmark='pending_separate_GUI_run',
                  limitations=['SSR misses offscreen/occluded objects', 'No baked or dynamic diffuse GI; fill is approximate',
                               'No native camera-only near-wall cutaway; navigate from inside',
                               'Native preview uses Blender controls, not web keyboard bindings'])
    if not args.no_images:
        for name, position, target, lens, resolution in [
            ('bathroom-eevee.png', (.16, .13, 1.55), (1.68, 1.12, 1.36), 18, (850, 1000)),
            ('bathroom-eevee-closeup.png', (.28, .12, 1.65), (1.71, 1.13, 1.6), 48, (1000, 850)),
        ]:
            camera.location = position
            camera.rotation_euler = (Vector(target) - camera.location).to_track_quat('-Z', 'Y').to_euler()
            camera.data.lens = lens
            scene.render.resolution_x, scene.render.resolution_y = resolution
            scene.render.filepath = str(OUT / name)
            start = time.perf_counter()
            bpy.ops.render.render(write_still=True)
            report['images'].append(dict(file=name, wall_seconds=time.perf_counter() - start,
                                         meaning='complete EEVEE image render including setup; not viewport FPS'))
    write_json('validation.json', report)
    print('EEVEE_PREVIEW_READY', json.dumps(report, ensure_ascii=False), flush=True)


def benchmark():
    """Measure successive actual redraw callbacks under a continuously changing view.
    Timer requests at most 120 Hz; results include UI scheduling and presentation cost.
    Never equate these intervals with GPU-only frame time.
    """
    if bpy.app.background:
        raise RuntimeError('--benchmark requires a visible Blender window')
    OUT.mkdir(parents=True, exist_ok=True)
    window = bpy.context.window
    area = max((a for a in window.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    rv = set_view(area, bpy.context.scene.camera)
    base_rotation = rv.view_rotation.copy()
    base_location = rv.view_location.copy()
    start = time.perf_counter()
    stamps = []
    state = {'done': False}

    def draw():
        if bpy.context.area != area or state['done']:
            return
        now = time.perf_counter()
        if now - start > 5:  # warm-up excludes initial shader compilation
            stamps.append(now)

    handle = bpy.types.SpaceView3D.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')

    def tick():
        elapsed = time.perf_counter() - start
        if elapsed < 13:
            # Small interior orbit keeps the camera in the room instead of behind a wall.
            from mathutils import Quaternion
            rv.view_rotation = Quaternion((0, 0, 1), .09 * math.sin(elapsed * 1.4)) @ base_rotation
            rv.view_location = base_location + Vector((.025 * math.sin(elapsed), 0, 0))
            area.tag_redraw()
            return 1 / 120
        rv.view_rotation = base_rotation
        rv.view_location = base_location
        state['done'] = True
        bpy.types.SpaceView3D.draw_handler_remove(handle, 'WINDOW')
        # Blender's supported OpenGL viewport export avoids Metal framebuffer readback
        # inconsistencies. This export is outside the timed measurement.
        bpy.context.scene.render.filepath = str(OUT / 'bathroom-eevee-viewport.png')
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.render.opengl(write_still=True, view_context=True)
        # Capture frame is excluded; measurement stops at the end of orbiting.
        measured = [t for t in stamps if t - start < 13]
        intervals = [(b - a) * 1000 for a, b in zip(measured, measured[1:])]
        if not intervals:
            raise RuntimeError('No measured viewport redraws')
        report = dict(blender_version=bpy.app.version_string, renderer=bpy.context.scene.render.engine,
                      viewport_pixels=[region.width, region.height], viewport_samples=bpy.context.scene.eevee.taa_samples,
                      preview_pixel_size=bpy.context.scene.render.preview_pixel_size,
                      warmup_seconds=5, measurement_seconds=measured[-1] - measured[0],
                      redraw_count=len(measured), mean_interval_ms=statistics.mean(intervals),
                      p95_interval_ms=sorted(intervals)[math.ceil(.95 * len(intervals)) - 1],
                      observed_redraws_per_second=1000 / statistics.mean(intervals),
                      method='actual POST_PIXEL redraw callbacks, 120Hz request ceiling, continuous small interior orbit',
                      interpretation='observed GUI redraw throughput including scheduling; not GPU time or guaranteed interactive FPS',
                      bake_executed=False, screenshot='bathroom-eevee-viewport.png',
                      screenshot_method='Blender viewport render export after timing; not desktop screen capture')
        write_json('viewport-benchmark.json', report)
        validation_path = OUT / 'validation.json'
        if validation_path.exists():
            validation = json.loads(validation_path.read_text())
            validation['viewport_benchmark'] = report
            write_json('validation.json', validation)
        print('EEVEE_VIEWPORT_BENCHMARK', json.dumps(report), flush=True)
        # Leave independent preview open at its original interior view.
        return None

    bpy.app.timers.register(tick, first_interval=.2)


if args.benchmark:
    benchmark()
else:
    build()
