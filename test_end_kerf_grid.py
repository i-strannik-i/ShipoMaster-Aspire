import unittest
from geometry_worker import _build
from verify_all_modes import verify
from shapely.geometry import LineString,box
class EndKerfGridTests(unittest.TestCase):
 def test_no_missing_first_or_last_row_for_shapes_and_tools(self):
  for mode,w,l in ((9,200,200),(10,200,300),(11,200,300)):
   for closed in (True,):
    for tool,kind in ((2,0),(3,0),(4,0),(6,1),(8,1),(10,1)):
     with self.subTest(mode=mode,closed=closed,tool=tool):
      r=_build(dict(mode=mode,shirina=w,dlinna=l,visota=100,dMaterial=3,dFreza=3,Zazor=.05,bottom_in_grooves=closed,SmeshenieDno=8,auto_joints=True,kerf_auto_tolerance=True,roof_cut_type=2,KerfRemaining=1,kerf_auto_remaining=False,KerfToolDiameter=tool,kerf_tool_type=kind))
      verify(r);m=r['round_box'];part=r['parts'][0];C=m['developed_length'];n=m['tab_count'];pitch=C/n;ox,oy=part['origin'];lines=[LineString([(x-ox,y-oy) for x,y in c['points']]) for c in part['contours'] if not c['closed']]
      expected=[j*pitch+(0 if closed else pitch/2) for j in range(1 if closed else 0,n)]
      for x in expected:
       rows=[g for g in lines if abs(g.coords[0][0]-x)<2e-6]
       self.assertEqual(len(rows),1,(x,C,n))
       self.assertAlmostEqual(rows[0].length,100-2*(3+(0 if closed else .05)),delta=.002)
      guard=box(C-m['kerf']['seam_receiver_width'],-10,C+100,110)
      for g in lines:self.assertLess(g.buffer(tool/2).intersection(guard).area,1e-5)
if __name__=='__main__':unittest.main()
