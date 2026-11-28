import time
import unittest
from geometry_worker import _build,normalize
from vector_cleanup import clean_points
from numeric_limits import bounded_count,joint_count

class AuditBoundaryTests(unittest.TestCase):
 def test_computed_counts_are_bounded_before_allocation(self):
  for span,pitch in ((300,1e-300),(10000,1e-20)):
   with self.assertRaisesRegex(ValueError,'Количество|количество'):joint_count(span,pitch)
  for value in (float('inf'),1e12):
   with self.assertRaises(ValueError):bounded_count(value,1000,'Ряды')
 def test_tiny_requested_pitch_fails_quickly(self):
  start=time.monotonic()
  for mode in (0,1,2,3,4,5,7,8,9,10,11):
   with self.subTest(mode=mode),self.assertRaises(ValueError):_build(dict(mode=mode,DlinaShipa=1e-300,count_mode=0))
  self.assertLess(time.monotonic()-start,10)
 def test_active_dimensions_below_vector_precision_are_rejected(self):
  for mode in range(12):
   for field in ('dMaterial','dFreza','shirina'):
    with self.subTest(mode=mode,field=field),self.assertRaisesRegex(ValueError,'точности векторов'):
     normalize(dict(mode=mode,**{field:1e-300}))
  for field in ('KerfRemaining','KerfToolDiameter','KerfTolerance'):
   with self.assertRaisesRegex(ValueError,'точности векторов'):
    normalize(dict(mode=9,roof_cut_type=2,kerf_auto_remaining=False,**{field:1e-300}))
 def test_numeric_roof_selector_formats_keep_blind_tool(self):
  for mount in (2,2.0,'2.0','2,0','2e0'):
   o=normalize(dict(mode=8,roof_mount=mount,roof_cut_type=-1,kerf_same_tool=False,KerfToolDiameter=8,kerf_tool_type=1,kerf_auto_remaining=False,KerfRemaining=1))
   self.assertEqual((o['roof_cut_type'],o['KerfToolDiameter'],o['kerf_tool_type']),(2,8,1))
 def test_coordinate_rounding_has_no_zero_spans(self):
  p=clean_points([(0,0),(0,1e-9),(1,0),(1,1),(0,0),(1e-9,0)],True)
  self.assertEqual(p,[[0,0],[1,0],[1,1],[0,0]])
  self.assertEqual(clean_points([(0,0),(1e-9,0)],False),[])
  with self.assertRaisesRegex(ValueError,'точности'):clean_points([(0,0),(1e-9,0),(0,0)],True)
 def test_stadium_press_reliefs_do_not_enlarge_slot_midsection(self):
  from shapely.geometry import Polygon,LineString,Point
  from shapely import affinity
  for stock,cutter,gap in ((.5,2,.8),(2,3,.55)):
   r=_build(dict(mode=11,shirina=240,dlinna=360,visota=180,dMaterial=stock,dFreza=cutter,
    Zazor=gap,bottom_in_grooves=True,SmeshenieDno=8,roof_cut_type=0,joint_locks=True,
    LockInterference=.1,DlinaShipa=20))
   p=r['parts'][1];x=-(120-r['round_box']['wall_edge_inset']-stock/2)
   holes=[affinity.translate(Polygon(c['points']),-p['origin'][0],-p['origin'][1]) for c in p['contours'] if c['hole']]
   slot=min(holes,key=lambda h:h.distance(Point(x,0)))
   self.assertAlmostEqual(slot.intersection(LineString([(x-10,0),(x+10,0)])).length,stock+2*gap,places=3)

if __name__=='__main__':unittest.main()
