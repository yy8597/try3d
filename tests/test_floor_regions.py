"""Geometric floor areas, virtual partitions and preservation of V16 evidence."""
import copy,json,sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from partition_floor_regions import partition,CONFIG


def simple_config(divider=False):
    config=dict(outer_envelope=dict(polygon_px=[[0,0],[10,0],[10,10],[0,10]]),closure_exclusions=[],virtual_boundaries=[],
                rooms=[dict(id='A',name='A',seed_px=[1,1])])
    if divider:
        config['virtual_boundaries']=[dict(id='V',axis='x',coordinate_px=4,span_px=[0,10])]
        config['rooms'].append(dict(id='B',name='B',seed_px=[8,1]))
    return config


def simple_baseline(walls=None):
    return dict(walls=walls or [],wall_repairs=[],windows=[],calibration=dict(scales={a:dict(mm_per_pixel=1000) for a in ['x','y']}))


class FloorRegionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline=json.loads((ROOT/'output/v16-length-confirmed/recognition.json').read_text())
        cls.config=json.loads(CONFIG.read_text())
        cls.model,cls.grid=partition(cls.baseline,cls.config)

    def test_zero_area_partition_conserves_known_rectangle_area(self):
        plain,_=partition(simple_baseline(),simple_config())
        divided,_=partition(simple_baseline(),simple_config(True))
        self.assertAlmostEqual(plain['rooms'][0]['floor_area_m2_candidate'],100)
        self.assertEqual([r['floor_area_m2_candidate'] for r in divided['rooms']],[40,60])
        self.assertAlmostEqual(divided['area_ledger']['assigned_floor_area_m2_candidate'],100)

    def test_wall_island_is_hole_and_not_filled_bounding_box(self):
        wall=dict(id='W',box=[4,4,6,6])
        model,_=partition(simple_baseline([wall]),simple_config())
        self.assertEqual(model['rooms'][0]['floor_area_m2_candidate'],96)
        self.assertEqual(sorted(r['role'] for r in model['rooms'][0]['rings']),['exterior','hole'])
        self.assertEqual(model['area_ledger']['active_wall_and_repair_footprint_m2'],4)

    def test_duplicate_parent_metadata_does_not_add_footprint(self):
        b=copy.deepcopy(self.baseline);b['wall_groups'].append(copy.deepcopy(b['wall_groups'][0]))
        model,_=partition(b,self.config)
        self.assertEqual(model['area_ledger'],self.model['area_ledger'])

    def test_v17_preserves_all_v16_geometry_numeric_evidence_and_masks(self):
        new=json.loads((ROOT/'output/v17-floor-regions/recognition.json').read_text())
        for k,v in self.baseline.items():
            if k not in ['version','baseline','revision_type']:self.assertEqual(v,new[k],k)
        for name in ['wall-union.png','wall-additions.png']:
            self.assertEqual((ROOT/'output/v16-length-confirmed'/name).read_bytes(),(ROOT/'output/v17-floor-regions'/name).read_bytes())
        self.assertEqual(len(new['floor_plan_candidate']['rooms']),6)
        self.assertFalse(any(r['numeric_area_confirmed'] for r in new['floor_plan_candidate']['rooms']))

    def test_ring_area_matches_cell_area_and_ledger_accounts_for_fragments(self):
        model=self.model
        for room in model['rooms']:
            self.assertAlmostEqual(sum(r['signed_area_px2'] for r in room['rings']),room['area_px2'])
            for ring in room['rings']:self.assertEqual(ring['points_px'][0],ring['points_px'][-1])
            self.assertTrue(all(s['support_refs'] for s in room['boundary_segments']))
        ledger=model['area_ledger']
        self.assertAlmostEqual(ledger['envelope_area_m2_candidate'],sum(v for k,v in ledger.items() if k!='envelope_area_m2_candidate'))
        self.assertEqual(len(model['unassigned_fragments']),15)
        self.assertGreater(ledger['unassigned_floor_area_m2_candidate'],0)

    def test_move_threshold_only_reallocates_area_not_total(self):
        alternate=copy.deepcopy(self.config)
        next(b for b in alternate['virtual_boundaries'] if b['id']=='VB-BEDROOM')['coordinate_px']=694
        model,_=partition(self.baseline,alternate)
        self.assertAlmostEqual(model['area_ledger']['assigned_floor_area_m2_candidate'],self.model['area_ledger']['assigned_floor_area_m2_candidate'])
        self.assertLess(model['rooms'][0]['floor_area_m2_candidate'],self.model['rooms'][0]['floor_area_m2_candidate'])
        self.assertGreater(model['rooms'][2]['floor_area_m2_candidate'],self.model['rooms'][2]['floor_area_m2_candidate'])

if __name__=='__main__':unittest.main()
