"""Verify the delivered bake keeps geometry and independently carries light UVs."""
import hashlib,json,struct,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/v23-connected-partition/photoreal'

def glb(path):
    data=path.read_bytes()
    magic,version,size=struct.unpack_from('<4sII',data)
    assert magic==b'glTF' and version==2 and size==len(data)
    length,kind=struct.unpack_from('<II',data,12)
    assert kind==0x4e4f534a
    doc=json.loads(data[20:20+length])
    binary=data[28+length:]
    return doc,binary

class BathroomBakedTests(unittest.TestCase):
    def test_baked_mesh_keeps_same_triangle_geometry_and_uv0_plus_uv1(self):
        settings=json.loads((ROOT/'references/finishes/bathroom-baked.json').read_text())
        original,_=glb(ROOT/settings['asset_baseline_glb'])
        baked,binary=glb(OUT/'bathroom-lightmapped.glb')
        count=lambda doc:sum(doc['accessors'][p['indices']]['count'] for m in doc['meshes'] for p in m['primitives'])
        self.assertEqual(count(original),count(baked))
        for mesh in baked['meshes']:
            for primitive in mesh['primitives']:
                attrs=primitive['attributes']
                self.assertIn('TEXCOORD_0',attrs)
                self.assertIn('TEXCOORD_1',attrs)
                self.assertNotEqual(attrs['TEXCOORD_0'],attrs['TEXCOORD_1'])
                accessor=baked['accessors'][attrs['TEXCOORD_1']]
                view=baked['bufferViews'][accessor['bufferView']]
                offset=view.get('byteOffset',0)+accessor.get('byteOffset',0)
                stride=view.get('byteStride',8)
                for i in range(accessor['count']):
                    u,v=struct.unpack_from('<2f',binary,offset+i*stride)
                    self.assertTrue(-.00001<=u<=1.00001 and -.00001<=v<=1.00001)

    def test_bake_is_linear_diffuse_with_live_reflection_not_fixed_picture(self):
        spec=json.loads((OUT/'baked-lighting.json').read_text())
        self.assertEqual(spec['bake_passes'],['DIFFUSE_DIRECT','DIFFUSE_INDIRECT'])
        for flag in ['albedo_included','glossy_included','tone_mapping_baked']:
            self.assertFalse(spec[flag])
        self.assertEqual(spec['source_mesh_count'],356)
        header=(OUT/spec['lightmap']).read_bytes()[:200]
        self.assertIn(b'FORMAT=32-bit_rle_rgbe',header)
        self.assertIn(b'-Y 2048 +X 2048',header)
        self.assertTrue(spec['reflection']['view_dependent'])
        html=(ROOT/'viewer/bathroom/index.html').read_text()
        self.assertNotIn('id="reference"',html)
        self.assertNotIn('id="compare"',html)
        self.assertIn('id="baked"',html)
        self.assertIn('id="progressive"',html)

    def test_structure_unchanged_and_historical_bake_signature_matches_archive(self):
        model=json.loads((OUT.parent/'model.json').read_text())
        old=json.loads((OUT.parent/'history/before-bathroom-baked/model.json').read_text())
        keys=['walls','solids','rooms','openings','fixture_layout']
        for key in keys[:-1]:self.assertEqual(model[key],old[key],key)
        config=model['rendering']['bathroom_baked_preview']
        self.assertFalse(config['geometry_current'])
        archived=json.loads((ROOT/config['asset_baseline_model']).read_text())
        signature=hashlib.sha256(json.dumps({k:archived[k] for k in keys},sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.assertEqual(signature,json.loads((OUT/'baked-lighting.json').read_text())['geometry_signature_sha256'])
        config=model['rendering']['bathroom_baked_preview']
        self.assertEqual(config['default_mode'],'enhanced')
        self.assertFalse(config['automatic_bake'])
        self.assertFalse(config['automatic_baked_asset_loading'])
        self.assertTrue(config['switch_keeps_camera'])
        self.assertFalse(config['static_reference_ui'])
        progressive=model['rendering']['bathroom_progressive_preview']
        self.assertEqual(progressive['quality']['default_samples'],32)
        self.assertTrue(progressive['interaction']['manual_start'])
        self.assertFalse(progressive['interaction']['auto_start'])

if __name__=='__main__':unittest.main()
