# Kitchen reference oak v1

Input reference: `references/fixtures/kitchen-wood-sample.jpg`, user-provided sample photo on 2026-12-09.
Output: `reference-oak-v1.png`, generated using the built-in image_gen tool, then copied into this repository. Generated visual approximation; not a manufacturer scan. No external texture library attribution is claimed.

Use as sRGB albedo. Grain runs vertically in the image and is mapped along plan X in the kitchen. Roughness 0.65 is provisional. Do not use the image as a displacement map: the sample's fibre contrast does not establish physical groove depth. Original photographer lighting/product colour is not measured. Standalone build embeds the same PNG bytes.

Exact generation prompt:

> Create a photorealistic PBR base-color texture for a wood-look ceramic floor tile, faithfully matching the supplied reference photograph. Reference is warm medium honey brown natural oak, visibly irregular wispy broad grain and thin pores, a few subtle small knots, NO straight uniform repeating stripes. Output one continuous rectangular portrait texture, ideally 768x1536 pixels, grain running vertically along the long dimension. The wood fills every pixel edge to edge. Orthographic flat surface scan with perfectly even diffuse neutral illumination, no perspective, no black border, no plank edges, no grout, no bevel, no cast shadows, no lighting gradient, no specular reflections, no labels. Retain the reference's warm tan medium-brown color and characteristic irregular natural wood pores and grain. This will be applied to a 3D floor as albedo, not a finished room render. Do not add furniture or tile layout.
