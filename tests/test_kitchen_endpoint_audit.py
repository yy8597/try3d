"""Historical pixels must never be promoted to current wall geometry."""
import copy,json,sys,unittest
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from refine_kitchen_bindings import detect_old_vertical,corroborate_duplicates


class KitchenAuditTests(unittest.TestCase):
    def test_raw_vertical_detector_uses_pixels_not_dimension_value(self):
        image=np.zeros((40,40,3),np.uint8);image[10:21,20]=180
        material=np.zeros((40,40),np.uint8)
        feature=detect_old_vertical(image,material,20.5,[15,5,25,30])
        self.assertEqual(feature['coordinate_px'],20)
        self.assertEqual(feature['endpoints_px'],[[20,10],[20,20]])
        self.assertEqual(feature['current_material_support_fraction'],0)
        self.assertFalse(feature['use_as_current_wall'])

    def test_duplicate_support_requires_same_side_interval_and_target(self):
        def make(mid,confirmed,side='bottom',owner='A'):
            return {'id':mid,'numeric_confirmed':confirmed,'status':'needs_review','side':side,
                    'value_mm':1000,'axis':'x','tick_endpoints_px':[[10,0],[110,0]],
                    'endpoints':[{'selected':{'object_id':owner}},{'selected':{'object_id':'B'}}],
                    'review_reasons':['ocr_review']}
        matched=make('match',False);opposite=make('opposite',False,'top');different=make('different',False,owner='C')
        records=[matched,opposite,different,make('confirmed',True)]
        evidence=corroborate_duplicates(records)
        self.assertEqual([e['measurement_id'] for e in evidence],['match'])
        self.assertFalse(matched['numeric_confirmed'])
        self.assertEqual(matched['status'],'clear_candidate')
        self.assertIn('ocr_review',opposite['review_reasons'])
        self.assertIn('ocr_review',different['review_reasons'])

    def test_v11_preserves_all_geometry_numeric_evidence_and_scale(self):
        old=json.loads((ROOT/'output/v10-regional-confirmed/recognition.json').read_text())
        new=json.loads((ROOT/'output/v11-kitchen-endpoints/recognition.json').read_text())
        for key in old:
            if key not in ('version','revision_type','baseline','dimension_associations'):
                self.assertEqual(old[key],new[key],key)
        for filename in ['wall-union.png','wall-additions.png']:
            self.assertEqual((ROOT/'output/v10-regional-confirmed'/filename).read_bytes(),(ROOT/'output/v11-kitchen-endpoints'/filename).read_bytes())

    def test_explained_legacy_endpoint_still_has_no_current_wall_binding(self):
        data=json.loads((ROOT/'output/v11-kitchen-endpoints/dimension-associations.json').read_text())
        records={r['id']:r for r in data['measurements']}
        for mid,index in [('S10',0),('S19',0),('S74',1)]:
            r=records[mid]
            self.assertEqual(r['status'],'historical_endpoint_review')
            self.assertIsNone(r['endpoints'][index]['selected'])
            self.assertFalse(r['endpoints'][index]['current_wall_match_confirmed'])
            self.assertFalse(r['applicability_candidate']['use_as_current_wall_constraint'])
        self.assertTrue(all(not f['user_confirmed'] and not f['use_as_current_wall'] for f in data['historical_image_features']))
        self.assertEqual({q['id'] for q in data['focus_confirmation_questions']},{'K1','K2'})
        self.assertTrue(all(q['status']=='pending' for q in data['focus_confirmation_questions']))
        self.assertFalse(any(f['id'].startswith('OLD-') for f in data['faces']))


if __name__=='__main__':unittest.main()
