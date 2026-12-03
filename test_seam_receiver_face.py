"""Receiving puzzle edge must have one flat clearance face, without cusps."""
from itertools import product
import unittest
from shapely.geometry import box,Point
from shapely import affinity
from round_box import puzzle_seam,seam_joint_plan
from cutter_checks import check_profile_access
from geometry_worker import _build
from verify_all_modes import verify


class SeamReceiverFaceTests(unittest.TestCase):
    def test_clearance_face_and_mating_heads_for_all_cutters_and_gaps(self):
        for thickness,cutter,gap in product((3,4,6,9),(2,3,4,6),(.05,.2,.55,1)):
            with self.subTest(thickness=thickness,cutter=cutter,gap=gap):
                height=200;length=1200
                plan=seam_joint_plan(height,thickness,thickness,cutter,gap)
                wall,seam=puzzle_seam(box(0,thickness,length,height-thickness),length,
                    plan['low'],plan['high'],thickness,cutter,gap,count=plan['count'])
                self.assertTrue(wall.is_valid);self.assertEqual(wall.geom_type,'Polygon')
                # The former cusps reached the nominal length instead of the
                # clearance face, and corner steps survived at either end.
                self.assertAlmostEqual(wall.bounds[2],length-gap,delta=2e-5)
                for y in (thickness,height-thickness):
                    self.assertLess(wall.boundary.distance(Point(length-gap,y)),2e-5)
                tongue=wall.intersection(box(-seam['depth']-1,0,-1e-7,height))
                seated=affinity.translate(tongue,length,0)
                self.assertLess(wall.intersection(seated).area,1e-6)
                check_profile_access(wall,cutter,'Стенка')

    def test_user_case_and_both_ovals_have_straight_receiver_faces(self):
        for mode,width,length in ((9,300,300),(10,300,400),(10,400,300),(11,300,400),(11,400,300)):
            with self.subTest(mode=mode,width=width,length=length):
                result=_build(dict(mode=mode,shirina=width,dlinna=length,visota=200,dMaterial=3,dFreza=3,
                    Zazor=.55,bottom_in_grooves=True,SmeshenieDno=5,auto_joints=True,kerf_auto_tolerance=True,count_mode=1,
                    KolPoVisote=9,KolPoShirine=44,joint_locks=True,LockInterference=.2,roof_cut_type=2,
                    kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1,KerfTolerance=.2 if mode==9 else .3))
                verify(result);wall=result['parts'][0];origin=wall['origin'];m=result['round_box']
                self.assertEqual(m['seam']['count'],9)
                outer=next(c for c in wall['contours'] if c['closed'] and not c['hole'])
                maximum=max(x-origin[0] for x,y in outer['points'])
                self.assertAlmostEqual(maximum,m['developed_length'],delta=2e-6)


if __name__=='__main__':unittest.main()
