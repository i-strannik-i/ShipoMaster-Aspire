"""Existing lock switch/interference must also press both flanks of each seam head."""
import unittest
from itertools import product
from shapely.geometry import box,Point
from shapely import affinity
from round_box import puzzle_seam,seam_joint_plan
from cutter_checks import check_profile_access

class SeamPressFitTests(unittest.TestCase):
    def test_actual_overlap_matches_existing_interference_for_all_tools(self):
        for stock,cutter,gap,press in product((.5,1,2,3,4,6,9,18),(1,2,3,4,6,8,10),(.05,.55),(.05,.2,.5)):
            with self.subTest(stock=stock,cutter=cutter,gap=gap,press=press):
                length=1500;height=300
                plan=seam_joint_plan(height,stock,stock,cutter,gap)
                base=box(0,stock,length,height-stock)
                wall,seam=puzzle_seam(base,length,plan['low'],plan['high'],stock,cutter,gap,count=plan['count'],interference=press)
                self.assertTrue(wall.is_valid);self.assertEqual(wall.geom_type,'Polygon')
                check_profile_access(wall,cutter,'Стык')
                self.assertEqual(seam['fit'],'continuous_interference')
                self.assertEqual(seam['lock_contacts'],[])
                self.assertAlmostEqual(wall.bounds[2],length,delta=1e-6)
                # Probe actual mating straight flanks and the end face, not
                # a decorative bump. Each has the same inward interference.
                for y in seam['centres']:
                    x=length-seam['depth']+seam['head_depth']/2
                    for point in (Point(x,y-seam['head']/2),Point(x,y+seam['head']/2),
                                  Point(length-seam['depth'],y)):
                        self.assertTrue(wall.covers(point))
                        self.assertAlmostEqual(wall.boundary.distance(point),press,delta=.003)

    def test_disabled_or_zero_press_keeps_the_previous_clearance_joint(self):
        args=(box(0,3,1200,197),1200,7,193,3,3,.05)
        plain,m=puzzle_seam(*args,count=3)
        zero,n=puzzle_seam(*args,count=3,interference=0)
        self.assertTrue(plain.equals_exact(zero,0));self.assertEqual(n['lock_contacts'],[])

if __name__=='__main__':unittest.main()
