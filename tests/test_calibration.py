"""Calibration regression checks for evidence preservation and robust inference."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from calibrate_dimensions import bind_dimensions, fit_axis, metric_geometry


class CalibrationTests(unittest.TestCase):
    def test_fit_rejects_wrong_reading_and_does_not_overweight_duplicate(self):
        bindings=[]
        for i,(start,length,value) in enumerate([(0,100,1000),(150,200,2000),(400,300,3000),(800,100,9000),(0,100,1000)]):
            bindings.append({'dimension_id':str(i),'axis':'x','status':'detected_unverified',
                             'ocr_status':'unverified_consensus','span_px':length,
                             'value_mm_candidate':value,'endpoints_px':[[start,0],[start+length,0]]})
        result=fit_axis(bindings,'x',{'minimum_fit_span_px':80,'fit_relative_tolerance':0.02})
        self.assertAlmostEqual(result['mm_per_pixel'],10)
        self.assertEqual(result['rejected_ids'],['3'])
        self.assertEqual(len(result['independent_inliers']),3)
        self.assertEqual(bindings[4]['fit_role'],'duplicate_check_only')

    def test_total_interval_not_split_by_intermediate_ticks_on_parallel_band(self):
        dimensions=[{'id':'total','box':[0,470,10,490],'side':'left','status':'unverified_consensus','value_mm_candidate':6930}]
        bands=[{'id':'total','axis':'y','line_px':80,'text_side':'left','text_band_px':[0,20],'ticks_px':[156,800]},
               {'id':'inner','axis':'y','line_px':175,'text_side':'left','text_band_px':[140,180],'ticks_px':[156,464,491,800]}]
        bound=bind_dimensions(dimensions,bands)[0]
        self.assertEqual(bound['span_px'],644)
        self.assertEqual(bound['status'],'detected_unverified')

    def test_metric_candidate_transforms_repair_polygon_without_changing_source(self):
        source={'walls':[{'id':'w','box':[1,2,3,4]}],'doors':[],'windows':[],
                'wall_repairs':[{'id':'r','box':[0,0,3,3],'polygon':[[0,0],[3,0],[0,3]]}],
                'wall_groups':[{'id':'parent','active_geometry':False}]}
        before=copy.deepcopy(source)
        metric=metric_geometry(source,{'x':{'mm_per_pixel':10},'y':{'mm_per_pixel':20}})
        self.assertEqual(metric['wall_repairs'][0]['polygon_mm_candidate'],[[0,0],[30,0],[0,60]])
        self.assertEqual(metric['walls'][0]['box_mm_candidate'],[10,40,30,80])
        self.assertFalse(metric['wall_groups_included'])
        self.assertEqual(source,before)

    def test_delivered_snapshot_preserves_v5_and_excludes_invalid_fit_evidence(self):
        old=json.loads((ROOT/'output/v5-split/recognition.json').read_text())
        new=json.loads((ROOT/'output/v6-calibrated/recognition.json').read_text())
        for key in old:
            if key not in ('version','revision_type','baseline'):
                self.assertEqual(old[key],new[key],key)
        calibration=new['calibration'];bindings={b['dimension_id']:b for b in calibration['dimension_bindings']}
        for axis,scale in calibration['scales'].items():
            for qid in scale['independent_inliers']:
                b=bindings[qid]
                self.assertEqual(b['status'],'detected_unverified')
                self.assertEqual(b['ocr_status'],'unverified_consensus')
                self.assertTrue(b['whole_label_binding_valid'])
        self.assertFalse(bindings['S09']['whole_label_binding_valid'])
        self.assertFalse(bindings['S18']['whole_label_binding_valid'])
        self.assertNotIn('span_px',bindings['S21'])
        for filename in ('wall-union.png','wall-additions.png'):
            self.assertEqual((ROOT/'output/v5-split'/filename).read_bytes(),(ROOT/'output/v6-calibrated'/filename).read_bytes())


if __name__=='__main__':
    unittest.main()
