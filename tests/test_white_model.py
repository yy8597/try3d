import copy,json,sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_white_model import build,area
from partition_floor_regions import inside

class WhiteModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=json.loads((ROOT/'output/v21-wet-metric-layout/recognition.json').read_text())
        cls.before=copy.deepcopy(cls.source);cls.model=build(cls.source)

    def test_confirmed_constraints_and_height(self):
        self.assertTrue(all(c['residual_mm']==0 for c in self.model['constraints']))
        self.assertEqual(self.model['height_mm'],2600)
        by={w['id']:w for w in self.model['walls']}
        self.assertEqual(by['W05']['dimension_mm']['y'],130)
        self.assertEqual(by['W05']['net_length_mm_candidate'],827.75)
        self.assertEqual(by['W11-R']['dimension_mm']['x'],2140)
        self.assertNotIn('W08',by);self.assertNotIn('W11',by);self.assertNotIn('W18',by)

    def test_room_rings_match_area_and_conserve(self):
        for room in self.model['rooms']:
            total=sum(area(r['points_mm'])*(1 if r['role']=='exterior' else -1) for r in room['rings'])/1e6
            self.assertAlmostEqual(total,room['area_m2'])
            for ring in room['rings']:self.assertEqual(ring['points_mm'][0],ring['points_mm'][-1])
        bath=next(r for r in self.model['rooms'] if r['id']=='ROOM-02')
        self.assertAlmostEqual(bath['area_m2'],1720*1960/1e6)
        ledger=self.model['area_ledger']
        self.assertAlmostEqual(ledger['envelope_area_m2_candidate'],sum(v for k,v in ledger.items() if k!='envelope_area_m2_candidate'))

    def test_no_floor_wall_overlap(self):
        # Continuous coordinate-grid cell samples, not a raster image assertion.
        polys=[w['polygon_mm'] for w in self.model['walls']]
        for room in self.model['rooms']:
            allpoints=[p for r in room['rings'] for p in r['points_mm']]+[p for q in polys for p in q]
            xs=sorted({p[0] for p in allpoints});ys=sorted({p[1] for p in allpoints})
            x,y=np.meshgrid((np.array(xs[1:])+xs[:-1])/2,(np.array(ys[1:])+ys[:-1])/2)
            floor=np.zeros(x.shape,bool);wall=np.zeros(x.shape,bool)
            for r in room['rings']:floor^=inside(r['points_mm'],x,y)
            for p in polys:wall|=inside(p,x,y)
            self.assertFalse((floor&wall).any(),room['id'])

    def test_provisional_openings_and_conflicts_not_confirmed(self):
        self.assertNotIn('D02',[q['id'] for q in self.model['openings']])
        self.assertTrue(all(o['status']=='provisional' for o in self.model['openings']))
        self.assertTrue(all(not q['counts_as_wall'] for q in self.model['analysis_closures']))
        p5=next(q for q in self.model['issues'] if q['id']=='P5');self.assertEqual(p5['residual_mm'],80)
        self.assertEqual(self.source,self.before)

    def test_connected_partition_closes_all_height_bands_without_changing_floor(self):
        connected=build(self.source,connect_partition=True)
        by={w['id']:w for w in connected['walls']}
        self.assertEqual(by['W17']['box_mm'][3],by['W25']['box_mm'][1])
        self.assertEqual(by['W25']['box_mm'][3],by['W23']['box_mm'][1])
        self.assertEqual(by['W25']['height_mm'],2600)
        x=(by['W25']['box_mm'][0]+by['W25']['box_mm'][2])/2
        y=(by['W25']['box_mm'][1]+by['W25']['box_mm'][3])/2
        for band in connected['solids']:
            self.assertTrue(sum(int(inside(r['points_mm'],np.array(x),np.array(y))) for r in band['rings'])%2)
        self.assertEqual(connected['rooms'],self.model['rooms'])
        self.assertNotIn('CL-BATH-SLIT',[q['id'] for q in connected['analysis_closures']])
        self.assertNotIn('P3',[q['id'] for q in connected['issues']])
        self.assertEqual(connected['resolved_issues'][0]['id'],'P3')
        self.assertEqual([o['box_mm'] for o in connected['openings']],[o['box_mm'] for o in self.model['openings']])

    def test_confirmed_window_heights_drive_opening_and_lintel(self):
        model=build(self.source,connect_partition=True)
        heights={'N01':1440,'N02':1430,'N03':1430,'N04':1410,'N05':1410}
        for window in model['openings']:
            if window['kind']!='window':continue
            self.assertEqual(window['head_mm']-window['sill_mm'],heights[window['id']])
            self.assertEqual(window['height_status'],'user_confirmed')
            self.assertEqual(window['sill_status'],'provisional')
            a,b,c,d=window['box_mm'];x=np.array((a+c)/2);y=np.array((b+d)/2)
            for height,expected in [(window['head_mm']-1,False),(window['head_mm']+1,True)]:
                band=next(s for s in model['solids'] if s['bottom_mm']<height<s['top_mm'])
                solid=sum(int(inside(r['points_mm'],x,y)) for r in band['rings'])%2
                self.assertEqual(bool(solid),expected,window['id'])

    def test_marked_lights_inside_requested_rooms_below_ceiling(self):
        from collections import Counter
        model=build(self.source,connect_partition=True)
        lights=model['rendering']['indoor_lighting']['lights']
        self.assertEqual(len(lights),12)
        self.assertEqual(Counter(l['room_id'] for l in lights),
            {'ROOM-01':2,'ROOM-02':2,'ROOM-03':4,'ROOM-04':1,'ROOM-05':2,'ROOM-06':1})
        rooms={r['id']:r for r in model['rooms']}
        for light in lights:
            x,y=map(np.array,light['position_mm'])
            self.assertEqual(sum(int(inside(r['points_mm'],x,y)) for r in rooms[light['room_id']]['rings'])%2,1,light['id'])
            self.assertLess(light['mount_height_mm'],2600)
        self.assertTrue(model['rendering']['ceiling']['cast_shadow_when_hidden'])

    def test_fixture_footprints_do_not_become_walls_or_change_floor_area(self):
        model=build(self.source,connect_partition=True)
        fixtures=model['fixture_layout']['items'];self.assertEqual(len(fixtures),9)
        self.assertEqual({q['kind'] for q in fixtures},{'toilet','counter','sliding_door','kitchen_counter','sink','hood','fridge','hob','water_heater'})
        for q in fixtures:
            self.assertFalse(q['counts_as_wall']);self.assertFalse(q['subtract_from_floor_area'])
            a,b,c,d=q['box_mm']
            # Sample the footprint against physical walls. Sink/hood may overlap the counter intentionally.
            x,y=np.meshgrid(np.linspace(a+.1,c-.1,7),np.linspace(b+.1,d-.1,7))
            self.assertFalse(any(inside(w['polygon_mm'],x,y).any() for w in model['walls']),q['id'])
            if q['kind']!='sliding_door':
                room=next(r for r in model['rooms'] if r['id']==q['room_id'])
                floor=np.zeros(x.shape,bool)
                for ring in room['rings']:floor^=inside(ring['points_mm'],x,y)
                self.assertTrue(floor.all(),q['id'])
        self.assertEqual(model['rooms'],self.model['rooms'])

if __name__=='__main__':unittest.main()
