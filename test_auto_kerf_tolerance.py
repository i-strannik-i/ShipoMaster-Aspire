import unittest
from geometry_worker import build
from verify_all_modes import verify
class AutoKerfTests(unittest.TestCase):
 def test_user_case_and_ovals(self):
  for mode,w,l in ((9,300,300),(10,300,400),(11,300,400)):
   for cutter in (2,3,4,6):
    with self.subTest(mode=mode,cutter=cutter):
     r=build(dict(mode=mode,shirina=w,dlinna=l,visota=300,dMaterial=6,dFreza=cutter,Zazor=.55,bottom_in_grooves=True,SmeshenieDno=6,auto_joints=True,roof_cut_type=2,KerfRemaining=1,kerf_auto_remaining=False,KerfToolDiameter=8,kerf_tool_type=1,KerfTolerance=.3,kerf_auto_tolerance=True))
     verify(r);self.assertEqual(r['options']['dFreza'],cutter)
     k=r['round_box']['kerf'];self.assertGreaterEqual(k['rib'],1-1e-6)
     self.assertAlmostEqual(k['tolerance'],k['neutral_radius']*(1-__import__('math').cos(k['pitch']/k['neutral_radius']/2)))
if __name__=='__main__':unittest.main()
