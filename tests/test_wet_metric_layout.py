"""Shared bathroom/dry metric constraints, plane audit and geometry conservation."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from reconcile_wet_area_layout import solve

class WetMetricLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=json.loads((ROOT/'output/v20-bathroom-dimensions/recognition.json').read_text())
        cls.new=solve(cls.old);cls.model=cls.new['floor_plan_candidate'];cls.layout=cls.model['unified_wet_area_layout']

    def test_exact_constraints_and_shared_plane(self):
        walls={w['id']:w for w in self.layout['walls_mm']}
        self.assertEqual(walls['W05']['box'][1],1960)
        self.assertEqual(walls['W05']['box'][3]-walls['W05']['box'][1],130)
        self.assertEqual(walls['W19']['box'][3],walls['W05']['box'][1])
        self.assertEqual(walls['W20']['box'][1],walls['W05']['box'][3])
        self.assertEqual(walls['W20']['box'][3]-walls['W20']['box'][1],1240)
        self.assertEqual({q['frame_id'] for q in self.layout['rooms']},{self.layout['frame_id']})

    def test_polygon_area_equals_reported_area_and_ledger(self):
        for room in self.layout['rooms']:
            signed=0
            for ring in room['rings_mm']:
                ps=ring['points_mm'];self.assertEqual(ps[0],ps[-1])
                signed+=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ps,ps[1:]))/2
            self.assertAlmostEqual(signed/1e6,room['floor_area_m2_candidate'])
        bath,dry=self.layout['rooms']
        self.assertAlmostEqual(bath['floor_area_m2_candidate'],3.3712)
        expected=(1720*1370-827.75*130+134.375*(3050-3050*(391-182)/282.5))/1e6
        self.assertAlmostEqual(dry['floor_area_m2_candidate'],expected)
        ledger=self.layout['area_ledger'];self.assertEqual(ledger['unassigned_floor_area_m2_candidate'],0)
        self.assertAlmostEqual(ledger['envelope_area_m2_candidate'],sum(v for k,v in ledger.items() if k!='envelope_area_m2_candidate'))

    def test_endpoint_mismatch_is_not_false_confirmation_or_scale_change(self):
        audit=self.layout['endpoint_audit']
        self.assertEqual(audit['detected_ticks_px'],[[1508,180],[1508,362]])
        self.assertAlmostEqual(audit['tick_span_mm_at_v6_scale'],1958.629791418467)
        self.assertFalse(audit['exact_pixel_endpoint_confirmation'])
        self.assertGreater(abs(audit['lower']['tick_offset_px']),20)
        self.assertEqual(self.old['calibration']['scales'],self.new['calibration']['scales'])
        self.assertEqual(self.old['dimensions'][0],self.new['dimensions'][0])

    def test_other_rooms_pixels_and_confirmations_preserved(self):
        for key in ['walls','wall_repairs','windows','doors','wall_groups','metric_geometry_candidate','wall_connections']:
            self.assertEqual(self.old[key],self.new[key],key)
        for a,b in zip(self.old['floor_plan_candidate']['rooms'],self.model['rooms']):
            if a['id'] not in ['ROOM-02','ROOM-03']:self.assertEqual(a,b)
        total=sum(q['floor_area_m2_candidate'] for q in self.model['rooms'])
        self.assertAlmostEqual(total,self.model['reported_area_summary']['total_room_area_m2_candidate'])
        self.assertTrue(self.model['reported_area_summary']['local_wet_zone_geometry_conserved'])
        self.assertFalse(self.model['reported_area_summary']['whole_plan_metric_layout_unified'])

if __name__=='__main__':unittest.main()
