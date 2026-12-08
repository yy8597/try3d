"""The W11 partition is semantic and must preserve all wall material."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from split_w11_length import split


class W11SplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=json.loads((ROOT/'output/v11-kitchen-endpoints/recognition.json').read_text())
        cls.after,cls.cut,_=split(cls.before)

    def test_right_length_is_exact_and_left_is_estimated_remainder(self):
        walls={w['id']:w for w in self.after['walls']};scale=self.after['calibration']['scales']['x']['mm_per_pixel']
        self.assertNotIn('W11',walls)
        self.assertAlmostEqual((walls['W11-R']['box'][2]-walls['W11-R']['box'][0])*scale,2140)
        self.assertEqual(walls['W11-R']['length_mm_confirmed'],2140)
        self.assertNotIn('length_mm_confirmed',walls['W11-L'])
        self.assertAlmostEqual(walls['W11-L']['box'][2],walls['W11-R']['box'][0])
        self.assertFalse(next(g for g in self.after['wall_groups'] if g['id']=='W11')['active_geometry'])

    def test_no_new_wall_face_or_corner_at_semantic_split(self):
        faces=self.after['dimension_associations']['faces']
        self.assertFalse(any(f['axis']=='x' and abs(f['coordinate_px']-self.cut)<1e-6 for f in faces))
        relation=next(c for c in self.after['wall_connections'] if c['id']=='J-W11-L-R')
        self.assertFalse(relation['physical_corner'])
        for name in ('wall-union.png','wall-additions.png'):
            self.assertEqual((ROOT/'output/v11-kitchen-endpoints'/name).read_bytes(),(ROOT/'output/v12-w11-split'/name).read_bytes())

    def test_k1_uses_segment_limits_and_k2_cannot_restore_step(self):
        assoc=self.after['dimension_associations'];records={m['id']:m for m in assoc['measurements']}
        for mid in ('S10','S19'):
            self.assertEqual(records[mid]['current_segment_constraint']['wall_id'],'W11-R')
            self.assertEqual(records[mid]['current_segment_constraint']['length_mm'],2140)
            self.assertEqual(records[mid]['endpoints'],[])
        self.assertEqual(records['S74']['status'],'reference_only')
        self.assertFalse(records['S74']['applicability']['use_as_current_wall_constraint'])
        self.assertTrue(all(q['status']=='resolved' for q in assoc['focus_confirmation_questions']))

    def test_other_geometry_and_original_ocr_are_unchanged(self):
        for key in ('doors','windows','wall_repairs','sliding_door_references'):
            self.assertEqual(self.before[key],self.after[key])
        for old,new in zip(self.before['dimensions'],self.after['dimensions']):
            for key in ('box','raw_text','binary_raw_text','readings','value_mm_candidate','resolved_text_candidate'):
                self.assertEqual(old.get(key),new.get(key))
        self.assertEqual(self.before['calibration']['scales'],self.after['calibration']['scales'])


if __name__=='__main__':unittest.main()
