"""Height-based seam counts agree in the native dialog and generated vectors."""
import unittest
from geometry_worker import build
from round_box import seam_joint_plan
from cutter_checks import CutterFitError
from verify_all_modes import verify
import test_project_settings


class SeamCountTests(unittest.TestCase):
    def test_native_and_engine_automatic_counts(self):
        fixture=test_project_settings.ProjectSettingsTests()
        for t in (3,4,6,9):
            for cutter in (2,3,4,6):
                gap=max(.05,(cutter+.1-t)/2)
                if gap>1:continue
                for height in (40,50,100,200,300):
                    with self.subTest(t=t,cutter=cutter,height=height):
                        try:plan=seam_joint_plan(height,t,t,cutter,gap)
                        except CutterFitError:continue
                        runtime=fixture.runtime(t);runtime.globals().main('unused')
                        g=runtime.globals()
                        g.lists.mode='Круглая коробка'
                        for k,v in dict(shirina=300,dlinna=300,visota=height,dFreza=cutter,Zazor=gap).items():g.fields[k]=str(v)
                        self.assertTrue(g.OnLuaButton_SuggestJoints(g.dialog))
                        self.assertEqual(int(g.fields.KolPoVisote),plan['count'])

    def test_screenshot_all_curved_modes_and_kerf_tools(self):
        for mode in (9,10,11):
            for diameter,tool in ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)):
                with self.subTest(mode=mode,diameter=diameter):
                    r=build(dict(mode=mode,shirina=300,dlinna=400,visota=200,dMaterial=3,dFreza=3,
                        Zazor=.05,bottom_in_grooves=True,SmeshenieDno=5,auto_joints=True,count_mode=1,
                        KolPoVisote=11,KolPoShirine=49,LockInterference=.2,roof_cut_type=2,KerfTolerance=2,
                        kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=diameter,kerf_tool_type=tool))
                    verify(r)
                    self.assertEqual(r['round_box']['seam']['count'],11)
                    self.assertEqual(r['options']['KolPoVisote'],11)

    def test_manual_count_changes_only_seam(self):
        options=dict(mode=9,shirina=300,visota=200,dMaterial=3,dFreza=3,Zazor=.05,
            bottom_in_grooves=True,auto_joints=False,count_mode=1,KolPoShirine=48,roof_cut_type=2,KerfTolerance=2,
            kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=8,kerf_tool_type=1)
        results=[]
        for count in (3,7,11,12):
            r=build(options|dict(KolPoVisote=count));verify(r);results.append(r)
            self.assertEqual(r['round_box']['seam']['count'],count)
            self.assertEqual(r['parts'][1:],results[0]['parts'][1:])
            self.assertEqual(r['round_box']['developed_length'],results[0]['round_box']['developed_length'])
            self.assertEqual([c for c in r['parts'][0]['contours'] if not c['closed']],
                [c for c in results[0]['parts'][0]['contours'] if not c['closed']])
        with self.assertRaisesRegex(CutterFitError,'не более 12'):
            build(options|dict(KolPoVisote=13))


if __name__=='__main__':unittest.main()
