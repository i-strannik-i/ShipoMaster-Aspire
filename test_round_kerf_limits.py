"""The emitted recess-only pitch must obey the requested bend limits."""
import unittest
from math import cos
from geometry_worker import build
from cutter_checks import CutterFitError
from verify_all_modes import verify


def options(**changes):
    return dict(mode=9,shirina=300,dlinna=400,visota=200,dMaterial=3,dFreza=3,
        Zazor=.05,SmeshenieDno=5,bottom_in_grooves=True,roof_cut_type=2,
        count_mode=1,KolPoVisote=11,KolPoShirine=49,auto_joints=True,
        kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=3)|changes


class RoundKerfLimitTests(unittest.TestCase):
    def test_export_rounding_cannot_create_panel_self_touch(self):
        from shapely.geometry import Polygon
        from shapely import affinity
        r=build(options(mode=10,shirina=200,dlinna=300,dMaterial=9,
            bottom_in_grooves=False,KerfToolDiameter=2,KerfTolerance=2,
            Zazor=.2,auto_joints=False,count_mode=0));verify(r)
        panels=[]
        for p in r['parts'][1:]:
            g=Polygon(p['contours'][0]['points']);self.assertTrue(g.is_valid)
            panels.append(affinity.translate(g,-p['origin'][0],-p['origin'][1]))
        self.assertLess(panels[0].hausdorff_distance(panels[1]),2e-6)

    def test_auto_uses_actual_recess_pitch_instead_of_discarded_subdivisions(self):
        for mode in (9,10,11):
            for closed in (False,True):
                with self.subTest(mode=mode,closed=closed):
                    r=build(options(mode=mode,bottom_in_grooves=closed));verify(r)
                    k=r['round_box']['kerf']
                    self.assertLessEqual(k['facet_error'],k['tolerance']+1e-9)
                    self.assertLessEqual(k['closure'],k['effective_width']+1e-9)
                    self.assertLessEqual(k['pitch'],k['max_pitch']+1e-6)
                    self.assertAlmostEqual(k['facet_error'],k['neutral_radius']*(1-cos(k['pitch']/k['neutral_radius']/2)))

    def test_manual_pitch_cannot_ignore_bend_limits(self):
        for count in (3,49):
            with self.subTest(count=count),self.assertRaisesRegex(CutterFitError,'Шаг пропилов'):
                build(options(auto_joints=False,KolPoShirine=count))

    def test_ball_eight_needs_relaxed_tolerance_without_adding_under_tab_rows(self):
        with self.assertRaises(CutterFitError) as caught:
            build(options(KerfToolDiameter=8,kerf_tool_type=1))
        self.assertEqual(caught.exception.role,'kerf')
        self.assertIn('огранк','\n'.join(caught.exception.issues))
        r=build(options(KerfToolDiameter=8,kerf_tool_type=1,KerfTolerance=.3));verify(r)
        k=r['round_box']['kerf'];self.assertEqual(r['round_box']['tab_count'],49)
        self.assertEqual(k['main_cut_count'],46);self.assertEqual(k['seam_cut_count'],2)
        self.assertLessEqual(k['facet_error'],.3)


if __name__=='__main__':unittest.main()
