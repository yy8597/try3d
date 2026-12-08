"""Confirmed thickness changes ownership of the complete corner band."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from correct_w05_thickness import correct


class W05JunctionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=json.loads((ROOT/'output/v12-w11-split/recognition.json').read_text())
        cls.new,cls.union,_,_=correct(cls.old)

    def test_thickness_and_full_length_deduction_are_130(self):
        old={w['id']:w for w in self.old['walls']};new={w['id']:w for w in self.new['walls']}
        sy=self.new['calibration']['scales']['y']['mm_per_pixel']
        a,b,c,d=new['W05']['box']
        self.assertAlmostEqual((d-b)*sy,130)
        self.assertEqual(d,old['W05']['box'][3])
        self.assertAlmostEqual((old['W19']['box'][3]-new['W19']['box'][3])*sy,130)
        self.assertEqual(new['W19']['box'][3],b)

    def test_horizontal_wall_owns_whole_intersection_with_no_area_overlap(self):
        walls={w['id']:w for w in self.new['walls']}
        h,v=walls['W05']['box'],walls['W19']['box']
        self.assertEqual(h[2],v[2])
        self.assertEqual(max(0,min(h[3],v[3])-max(h[1],v[1])),0)
        self.assertTrue(self.union[340,890])
        self.assertEqual(walls['W05']['thickness_mm_confirmed'],130)
        self.assertNotIn('length_mm_confirmed',walls['W19'])

    def test_other_confirmed_geometry_and_evidence_stay_intact(self):
        for old in self.old['walls']:
            if old['id'] not in ('W05','W19'):
                self.assertEqual(old,next(w for w in self.new['walls'] if w['id']==old['id']))
        for key in ('dimensions','doors','windows','wall_groups','wall_repairs','sliding_door_references'):
            self.assertEqual(self.old[key],self.new[key])
        faces={f['id'] for f in self.new['dimension_associations']['faces']}
        for m in self.new['dimension_associations']['measurements']:
            for e in m['endpoints']:
                for selected in ([e['selected']] if e['selected'] else [])+e['alternatives']:
                    self.assertIn(selected['face_id'],faces)


if __name__=='__main__':unittest.main()
