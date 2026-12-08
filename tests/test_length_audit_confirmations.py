"""User decisions must preserve room-side scope and existing numeric evidence."""
import copy,json,sys,unittest
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from apply_length_audit_confirmations import apply
from refine_recognition import wall_mask

class LengthDecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=json.loads((ROOT/'output/v15-w05-net-length/recognition.json').read_text())
        cls.after=apply(cls.before)
        cls.walls={w['id']:w for w in cls.after['walls']}

    def test_window_scope_does_not_deduct_W14_or_confirm_1200(self):
        self.assertEqual(self.walls['W08-L']['length_span_x_px'],[250.5,329])
        self.assertEqual(self.walls['W01']['length_span_x_px'],[250.5,363])
        for wid in ['W08-L','W01']:
            self.assertNotIn('length_mm_confirmed',self.walls[wid])
            self.assertEqual(self.walls[wid]['box'],next(w for w in self.before['walls'] if w['id']==wid)['box'])
        self.assertFalse(self.after['length_audit_confirmation']['decisions']['A1']['deduct_W14'])

    def test_only_right_corner_projections_removed_full_length_preserved(self):
        w=self.walls['W08-R'];self.assertEqual(w['box'],[329,464.5,719,491])
        self.assertTrue(all(p[1] in [464.5,491] for p in w['polygon']))
        a=wall_mask(self.before['walls'],(939,1574));b=wall_mask(self.after['walls'],(939,1574))
        allowed=np.zeros_like(a);cv2.rectangle(allowed,(694,461),(719,495),255,-1)
        self.assertFalse(np.any(b>a));self.assertGreater(np.count_nonzero(a!=b),0)
        self.assertFalse(np.any((a!=b)&(allowed==0)))
        self.assertEqual(w['shared_wall'],next(w for w in self.before['walls'] if w['id']=='W08-R')['shared_wall'])

    def test_prior_confirmations_and_unaffected_walls_preserved(self):
        for w in self.before['walls']:
            if w['id'] not in ['W08-L','W08-R','W01']:self.assertEqual(w,self.walls[w['id']])
        for k in ['doors','windows','wall_repairs','dimensions','wall_connections','wall_length_estimation']:
            self.assertEqual(self.before[k],self.after[k],k)
        self.assertEqual(self.walls['W11-R']['length_mm_confirmed'],2140)
        self.assertEqual(self.walls['W05']['thickness_mm_confirmed'],130)

    def test_active_face_and_corner_references_match_current_geometry(self):
        a=self.after['dimension_associations'];faces={f['id']:f for f in a['faces']};corners={c['id']:c for c in a['corners']}
        for m in a['measurements']:
            for e in m['endpoints']:
                for q in ([e['selected']] if e['selected'] else [])+e['alternatives']:
                    self.assertIn(q['face_id'],faces)
                    self.assertEqual(q['coordinate_px'],faces[q['face_id']]['coordinate_px'])
                    for cid in q['corner_ids']:
                        self.assertIn(cid,corners)
                        self.assertLess(np.linalg.norm(np.array(corners[cid]['point_px'])-q['anchor_point_px']),1)
                    self.assertTrue(set(q.get('coplanar_face_refs',[]))<=faces.keys())
        self.assertEqual(self.after['dimension_associations_history_v15'],self.before['dimension_associations'])

if __name__=='__main__':unittest.main()
