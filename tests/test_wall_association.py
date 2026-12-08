"""Regressions for exposed wall faces, user evidence and candidate status."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from bind_wall_dimensions import material_catalog,match_endpoint,measurements


class AssociationTests(unittest.TestCase):
    def test_adjacent_wall_partition_is_not_exposed_face(self):
        r={'image_size':[80,80],'walls':[{'id':'A','box':[10,10,30,30]},
                                        {'id':'B','box':[30,10,60,30]}],
           'wall_repairs':[],'windows':[],'doors':[]}
        faces,_=material_catalog(r)
        self.assertFalse(any(f['axis']=='x' and f['coordinate_px']==30 for f in faces))
        self.assertTrue(any(f['axis']=='x' and f['coordinate_px']==10 for f in faces))
        self.assertTrue(any(f['axis']=='x' and f['coordinate_px']==60 for f in faces))

    def test_opening_envelope_stays_review_and_does_not_become_solid_wall(self):
        r={'image_size':[80,80],'walls':[],'wall_repairs':[],
           'windows':[{'id':'N','box':[20,20,30,60]}],'doors':[]}
        faces,_=material_catalog(r)
        endpoint=match_endpoint([20,0],'x',faces)
        self.assertEqual(endpoint['status'],'needs_review')
        self.assertIn('opening_envelope',endpoint['reasons'])
        self.assertEqual(endpoint['selected']['role'],'opening_envelope_only')
        self.assertFalse(endpoint['user_confirmed'])

    def test_selected_corner_is_coincident_not_opposite_face_end(self):
        r={'image_size':[80,80],'walls':[{'id':'A','box':[20,20,30,60]}],
           'wall_repairs':[],'windows':[],'doors':[]}
        faces,corners=material_catalog(r)
        endpoint=match_endpoint([20,0],'x',faces)['selected']
        self.assertEqual(len(endpoint['corner_ids']),1)
        corner=next(c for c in corners if c['id']==endpoint['corner_ids'][0])
        self.assertEqual(corner['point_px'],endpoint['anchor_point_px'])

    def test_components_and_cropped_total_remain_unconfirmed_bindings(self):
        r=json.loads((ROOT/'output/v8-w08-corner/recognition.json').read_text())
        measures={m['id']:m for m in measurements(r)}
        self.assertEqual(len(measures),83)
        self.assertEqual([measures[q]['value_mm'] for q in ['S09.1','S09.2']],[330,240])
        self.assertTrue(measures['S09.1']['numeric_confirmed'])
        self.assertFalse(measures['S09.1']['user_confirmed'])
        self.assertIn('component_split_candidate',measures['S09.1']['review_reasons'])
        self.assertEqual(measures['S21']['endpoint_source'],'overall_active_wall_extent_not_observed_ticks')

    def test_v9_preserves_every_v8_geometry_and_evidence_field(self):
        old=json.loads((ROOT/'output/v8-w08-corner/recognition.json').read_text())
        new=json.loads((ROOT/'output/v9-associated/recognition.json').read_text())
        for key in old:
            if key not in ('version','baseline','revision_type'):self.assertEqual(old[key],new[key],key)
        for name in ['wall-union.png','wall-additions.png']:
            self.assertEqual((ROOT/'output/v8-w08-corner'/name).read_bytes(),(ROOT/'output/v9-associated'/name).read_bytes())
        association=new['dimension_associations'];face_ids={f['id'] for f in association['faces']}
        for m in association['measurements']:
            for e in m['endpoints']:
                if e['selected']:self.assertIn(e['selected']['face_id'],face_ids)
        # The missing right-side horizontal faces are not supplied by furniture or removed W18.
        self.assertFalse(any(f['object_id']=='W18' for f in association['faces']))
        self.assertFalse(any(f['axis']=='y' and abs(f['coordinate_px']-257)<6 for f in association['faces']))


if __name__=='__main__':unittest.main()
