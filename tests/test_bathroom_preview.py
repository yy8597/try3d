"""Validate portable preview assets against the dimension-driven source and Cycles reference."""
import json,struct,unittest,hashlib
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/v23-connected-partition/photoreal'
class BathroomPreviewTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.scene=json.loads((OUT/'preview-scene.json').read_text());blob=(OUT/'bathroom-detail.glb').read_bytes()
  magic,version,size=struct.unpack_from('<4sII',blob);assert magic==b'glTF' and version==2 and size==len(blob)
  length,kind=struct.unpack_from('<II',blob,12);assert kind==0x4e4f534a
  cls.gltf=json.loads(blob[20:20+length])
 def test_real_tile_geometry_and_finish_materials_survive_export(self):
  nodes=self.gltf['nodes'];self.assertEqual(sum(n.get('name','').startswith('green tile') for n in nodes),260)
  self.assertEqual(sum(n.get('name','').startswith('white tile') for n in nodes),68)
  self.assertTrue(any(n.get('name')=='Opaque ceiling' for n in nodes))
  self.assertFalse(any(n.get('name','').startswith(('F02','F03','F04','F05','F06','F07')) for n in nodes))
  self.assertIn('KHR_materials_clearcoat',self.gltf['extensionsUsed'])
  # Applied bevels must produce more than the twelve triangles of a plain box.
  meshid=next(n['mesh'] for n in nodes if n.get('name','').startswith('green tile'))
  self.assertGreater(sum(self.gltf['accessors'][p['indices']]['count'] for p in self.gltf['meshes'][meshid]['primitives']),36)
 def test_reference_camera_aspect_and_height_maps_are_real_assets(self):
  for camera in self.scene['cameras'].values():
   with Image.open(OUT/camera['reference_image']) as im:self.assertAlmostEqual(im.width/im.height,camera['reference_aspect'])
   self.assertTrue(0<camera['vertical_fov_deg']<120)
  for material in self.scene['height_maps'].values():
   with Image.open(OUT/material['file']) as im:
    self.assertEqual(im.size,(512,512));extrema=im.convert('L').getextrema();self.assertGreater(extrema[1]-extrema[0],50)
 def test_preview_keeps_confirmed_dimensions_and_original_geometry(self):
  m=json.loads((OUT.parent/'model.json').read_text());old=json.loads((OUT.parent/'history/before-bathroom-progressive/model.json').read_text())
  for key in ['walls','solids','rooms','openings']:self.assertEqual(m[key],old[key],key)
  for item in old['fixture_layout']['items']:
   if item['id'] not in {'F01','F06'}:self.assertEqual(next(q for q in m['fixture_layout']['items'] if q['id']==item['id']),item)
  # Kitchen-only props changed; bathroom GLB still corresponds to this archived full-house input.
  source=json.loads((OUT.parent/'history/before-kitchen-ceiling/model.json').read_text())
  for key in ['walls','solids','rooms','openings']:self.assertEqual(m[key],source[key])
  self.assertEqual(next(q for q in m['fixture_layout']['items'] if q['id']=='F01'),next(q for q in source['fixture_layout']['items'] if q['id']=='F01'))
  signature=hashlib.sha256(json.dumps({k:source[k] for k in ['walls','solids','rooms','openings','fixture_layout']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
  self.assertEqual(signature,self.scene['geometry_signature_sha256'])
  config=m['rendering']['bathroom_progressive_preview'];self.assertEqual(config['geometry_invariants']['white_tile_mm'],[400,800])
  self.assertTrue(config['geometry_invariants']['ceiling_opaque']);self.assertFalse(config['geometry_invariants']['floor_area_changed'])
 def test_realtime_mode_preserves_manual_tracing_and_no_bake_policy(self):
  model=json.loads((OUT.parent/'model.json').read_text())
  realtime=model['rendering']['bathroom_realtime_preview']
  self.assertEqual(realtime,json.loads((ROOT/'references/finishes/bathroom-realtime.json').read_text()))
  self.assertEqual(realtime['default_mode'],'enhanced')
  self.assertFalse(realtime['offline_bake']);self.assertFalse(realtime['lightmap_bake'])
  self.assertFalse(realtime['baked_asset_loading_by_default'])
  self.assertFalse(realtime['probe_diffuse_irradiance'])
  tracing=model['rendering']['bathroom_progressive_preview']
  self.assertEqual(tracing['default_mode'],'enhanced')
  self.assertTrue(tracing['interaction']['manual_start']);self.assertFalse(tracing['interaction']['auto_start'])
  self.assertTrue(tracing['camera_cutaway']['default_enabled'])
 def test_equal_colour_sections_and_toilet_centred_in_white(self):
  model=json.loads((OUT.parent/'model.json').read_text())
  face=model['wall_finishes']['green_face'];green=face['along_y_mm'];white=face['white_along_y_mm']
  self.assertEqual(green,[280,1260]);self.assertEqual(white,[1260,2240])
  self.assertEqual(green[1]-green[0],white[1]-white[0])
  self.assertEqual(face['ratio_status'],'user_confirmed_equal_green_white_wall_widths')
  toilet=next(q for q in model['fixture_layout']['items'] if q['id']=='F01')
  a,b,c,d=toilet['box_mm'];self.assertEqual((b+d)/2,(white[0]+white[1])/2)
  self.assertEqual([c-a,d-b],[680,400]);self.assertGreater(b,white[0]);self.assertLess(d,white[1])
  self.assertEqual(toilet['placement_status'],'white_segment_centre_candidate_not_measured_installation')
if __name__=='__main__':unittest.main()
