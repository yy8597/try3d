"""User decisions must not restore obsolete partitions or fill sliding-door space."""
import json,sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from apply_regional_confirmations import apply


class RegionalConfirmationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=json.loads((ROOT/'output/v9-associated/recognition.json').read_text())
        evidence=json.loads((ROOT/'references/calibration/regional-confirmations.json').read_text())
        cls.after,cls.union,_,_=apply(cls.before,evidence)

    def test_e1_wall_added_but_sliding_symbol_is_not_solid(self):
        self.assertEqual(len(self.after['walls']),len(self.before['walls'])+1)
        self.assertTrue(self.union[700,705])
        self.assertEqual(self.union[700,688],0)
        self.assertFalse(self.after['sliding_door_references'][0]['counts_as_wall'])
        self.assertIsNone(self.after['sliding_door_references'][0]['opening_width_mm'])
        self.assertFalse(any(w['id']=='W18' for w in self.after['walls']))
        for old in self.before['walls']:
            self.assertEqual(old,next(w for w in self.after['walls'] if w['id']==old['id']))

    def test_confirmed_numbers_separate_from_original_ocr(self):
        for old,new in zip(self.before['dimensions'],self.after['dimensions']):
            for key,value in old.items():
                if key!='confirmation':self.assertEqual(value,new[key],(old['id'],key))
        dims={d['id']:d for d in self.after['dimensions']}
        self.assertEqual(dims['S39']['confirmation']['value_mm'],1960)
        self.assertEqual(dims['S53']['confirmation']['value_mm'],950)
        self.assertEqual(dims['S20']['confirmation']['value_mm'],280)

    def test_removed_and_flattened_structures_are_not_current_wall_constraints(self):
        measures=self.after['dimension_associations']['measurements']
        references=[m for m in measures if m['status']=='reference_only']
        self.assertEqual(len(references),15)
        for m in references:
            self.assertFalse(m['applicability']['use_as_current_wall_constraint'])
            self.assertEqual(m['endpoints'],[])
        self.assertEqual(len([m for m in references if m['dimension_id'] in ('S09','S18')]),4)

    def test_semantic_opening_confirmation_does_not_confirm_pixels(self):
        measures={m['id']:m for m in self.after['dimension_associations']['measurements']}
        for mid,owner in [('S73','N02'),('S76','N03')]:
            m=measures[mid]
            self.assertEqual(m['status'],'confirmed_interpretation')
            self.assertFalse(m['exact_endpoint_coordinates_confirmed'])
            self.assertTrue(all(e['selected']['object_id']==owner for e in m['endpoints']))
        for mid in ('S04','S15'):
            self.assertEqual(measures[mid]['endpoints'][1]['selected']['object_id'],'W24')

    def test_corner_confirmation_and_chain_arithmetic_do_not_expand_scope(self):
        repairs={r['id']:r for r in self.after['wall_repairs']}
        self.assertTrue(repairs['R01']['wall_material_confirmed'])
        self.assertTrue(repairs['R02']['wall_material_confirmed'])
        self.assertFalse(repairs['R03'].get('wall_material_confirmed',False))
        for chain in self.after['calibration']['chain_checks']:
            self.assertEqual(chain['delta_mm'],0)
            self.assertFalse(chain['use_as_current_geometry_constraint'])


if __name__=='__main__':unittest.main()
