"""Bathroom render-only floor slabs and ceiling panels; Blender Z-up metres."""
import math


def build_surfaces(cube, material, spec):
    ceiling, floor = spec['ceiling'], spec['floor']
    roof = material('Aluminium ceiling white paint', ceiling['colour'], ceiling['roughness'])
    backing = material('Aluminium ceiling joint', '#d4d5d0', .6)
    stone = material('Limestone floor tile', floor['base_colour'], floor['roughness'])
    joint = material('Limestone floor joint', floor['joint_colour'], .75)
    face = ceiling['face_height_mm'] / 1000
    cube('Aluminium ceiling backing', (0, 0, face + .001), (1.72, 1.96, 2.6), backing)
    cube('Limestone floor backing', (0, 0, -.09), (1.72, 1.96, -floor['joint_recess_mm'] / 1000), joint)
    for kind, settings, surface in [('Aluminium ceiling panel', ceiling, roof), ('Limestone floor tile', floor, stone)]:
        sx, sy = [v / 1000 for v in settings.get('panel_mm', settings.get('tile_mm'))]
        gap = settings['joint_mm'] / 2000
        for i in range(math.ceil(1.72 / sx)):
            for j in range(math.ceil(1.96 / sy)):
                x0, x1 = i * sx + gap, min(1.72, (i + 1) * sx - gap)
                y0, y1 = j * sy + gap, min(1.96, (j + 1) * sy - gap)
                lo, hi = (face, 2.6) if kind.startswith('Aluminium') else (-.09, 0)
                cube(kind, (x0, y0, lo), (x1, y1, hi), surface, .00025)
