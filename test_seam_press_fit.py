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
                plain,nominal=puzzle_seam(base,length,plan['low'],plan['high'],stock,cutter,gap,count=plan['count'])
                wall,seam=puzzle_seam(base,length,plan['low'],plan['high'],stock,cutter,gap,count=plan['count'],interference=press)
                self.assertTrue(wall.is_valid);self.assertEqual(wall.geom_type,'Polygon')
                check_profile_access(wall,cutter,'Стык')
                tongue=plain.intersection(box(-seam['depth']-1,0,-1e-7,height))
                seated=affinity.translate(tongue,length,0)
                overlap=wall.intersection(seated)
                self.assertEqual(overlap.geom_type,'MultiPolygon')
                self.assertEqual(len(overlap.geoms),2*seam['count'])
                for pair in seam['lock_contacts']:
                    for point,direction in pair:
                        rib=min(overlap.geoms,key=lambda r:r.distance(Point(point)))
                        actual=max((x-point[0])*direction[0]+(y-point[1])*direction[1] for x,y in rib.exterior.coords)
                        self.assertAlmostEqual(actual,press,delta=.002)
                self.assertEqual(seam['centres'],nominal['centres'])
                # The cut is simplified at 0.0002 mm; no outward cusp is allowed.
                self.assertLessEqual(wall.bounds[2],length-gap+1e-8)
                self.assertGreaterEqual(wall.bounds[2],length-gap-.0002)
                # Nothing on the projecting head is enlarged or shortened.
                self.assertLess(wall.intersection(box(-seam['depth']-1,0,-1e-7,height)).symmetric_difference(tongue).area,1e-5)

    def test_disabled_or_zero_press_keeps_the_previous_clearance_joint(self):
        args=(box(0,3,1200,197),1200,7,193,3,3,.05)
        plain,m=puzzle_seam(*args,count=3)
        zero,n=puzzle_seam(*args,count=3,interference=0)
        self.assertTrue(plain.equals_exact(zero,0));self.assertEqual(n['lock_contacts'],[])

if __name__=='__main__':unittest.main()
