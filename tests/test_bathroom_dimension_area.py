"""Dimension-driven area must supersede image estimate without falsifying geometry."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from correct_bathroom_area import correct

class BathroomAreaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=json.loads((ROOT/'output/v19-secondary-bedroom/recognition.json').read_text())
        cls.new=correct(cls.old);cls.model=cls.new['floor_plan_candidate']

    def test_net_dimensions_override_image_estimate(self):
        room=next(r for r in self.model['rooms'] if r['id']=='ROOM-02')
        self.assertEqual(room['net_dimensions_mm'],{'width':1720,'height':1960})
        self.assertEqual(room['floor_area_m2_candidate'],3.3712)
        self.assertAlmostEqual(room['image_scale_floor_area_m2_candidate'],2.8592874849827026)
        d=next(d for d in self.new['dimensions'] if d['id']=='S39')
        self.assertTrue(d['applicability']['use_as_room_area_constraint'])
        self.assertFalse(d['applicability']['use_as_current_wall_constraint'])
        self.assertEqual(d['raw_text'],next(d for d in self.old['dimensions'] if d['id']=='S39')['raw_text'])

    def test_unchanged_geometry_and_other_room_areas(self):
        for key in ['walls','windows','doors','wall_repairs','wall_groups','metric_geometry_candidate','calibration']:
            self.assertEqual(self.old[key],self.new[key],key)
        for a,b in zip(self.old['floor_plan_candidate']['rooms'],self.model['rooms']):
            self.assertEqual(a['area_px2'],b['area_px2'])
            self.assertEqual([r['points_px'] for r in a['rings']],[r['points_px'] for r in b['rings']])
            if a['id']!='ROOM-02':self.assertEqual(a,b)

    def test_report_total_does_not_pretend_image_ledger_was_reconciled(self):
        self.assertEqual(self.old['floor_plan_candidate']['area_ledger'],self.model['area_ledger'])
        s=self.model['reported_area_summary']
        self.assertAlmostEqual(s['total_room_area_m2_candidate'],sum(r['floor_area_m2_candidate'] for r in self.model['rooms']))
        self.assertFalse(s['is_geometry_conserved_total'])
        self.assertAlmostEqual(s['discrepancy_m2'],0.5119125150172974)
        group=next(g for g in self.model['reporting_groups'] if len(g['room_ids'])==4)
        self.assertAlmostEqual(group['floor_area_m2_candidate'],32.25363116155703)

if __name__=='__main__':unittest.main()
