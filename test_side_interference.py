import unittest
from geometry_worker import build,normalize
from verify_all_modes import verify
class SideInterferenceTests(unittest.TestCase):
 def sample(self,**kw):return dict(mode=9,shirina=300,dlinna=400,visota=100,dMaterial=3,dFreza=3,Zazor=.55,bottom_in_grooves=True,roof_cut_type=0,joint_locks=True,LockInterference=.2,SeamInterference=.1)|kw
 def test_independent_side_and_panel_controls(self):
  for mode in (9,10,11):
   a=build(self.sample(mode=mode));b=build(self.sample(mode=mode,SeamInterference=.3));verify(a);verify(b)
   self.assertEqual(a['parts'][1:],b['parts'][1:])
   self.assertNotEqual(a['parts'][0]['contours'],b['parts'][0]['contours'])
   self.assertEqual(b['round_box']['seam']['lock_interference'],.3)
   c=build(self.sample(mode=mode,LockInterference=.1));verify(c)
   self.assertEqual(a['parts'][0]['contours'],c['parts'][0]['contours'])
 def test_migration_validation_and_inactive_input(self):
  self.assertEqual(normalize(dict(mode=9,LockInterference=.2))['SeamInterference'],.2)
  for v in ('bad',0,-.1,.6):
   with self.assertRaises(ValueError):normalize(self.sample(SeamInterference=v))
  self.assertEqual(normalize(self.sample(SeamInterference='0,3'))['SeamInterference'],.3)
  normalize(self.sample(mode=0,SeamInterference='bad'));normalize(self.sample(joint_locks=False,SeamInterference='bad'))
if __name__=='__main__':unittest.main()
