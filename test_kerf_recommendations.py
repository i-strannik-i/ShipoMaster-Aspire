import unittest
from unittest.mock import patch
from pathlib import Path
from geometry_worker import build,_build
from cutter_checks import CutterFitError
from verify_all_modes import verify
import test_project_settings


def sample(**changes):
    return dict(mode=9,shirina=300,visota=200,dMaterial=4,dFreza=4,
        bottom_in_grooves=True,SmeshenieDno=5,Zazor=.05,LockInterference=.2,
        auto_joints=True,count_mode=1,KolPoShirine=49,roof_cut_type=2,
        kerf_auto_remaining=False,KerfRemaining=1,KerfTolerance=.8,KerfMinWeb=1,
        KerfToolDiameter=100,kerf_tool_type=1)|changes


class KerfRecommendationTests(unittest.TestCase):
    def test_curved_roof_recommendations_also_pass_full_geometry(self):
        options=sample(mode=8,shirina=200,dlinna=300,RoofRadius=100,
            KerfToolDiameter=100,KerfTolerance=.2,count_mode=0)
        with self.assertRaises(CutterFitError) as caught:build(options)
        self.assertTrue(caught.exception.kerf_suggestions)
        for tool in caught.exception.kerf_suggestions:
            result=_build(options|dict(dFreza=tool['profile_diameter'],KerfToolDiameter=tool['kerf_diameter'],kerf_tool_type=tool['kerf_type']))
            verify(result)

    def test_both_oval_shapes_and_orientations_offer_only_working_pairs(self):
        for mode in (10,11):
            for width,length in ((300,400),(400,300)):
                with self.subTest(mode=mode,width=width,length=length):
                    options=sample(mode=mode,shirina=width,dlinna=length)
                    with self.assertRaises(CutterFitError) as caught:build(options)
                    self.assertTrue(caught.exception.kerf_suggestions)
                    for tool in caught.exception.kerf_suggestions:
                        result=_build(options|dict(dFreza=tool['profile_diameter'],KerfToolDiameter=tool['kerf_diameter'],kerf_tool_type=tool['kerf_type']))
                        verify(result)
                        self.assertLessEqual(result['round_box']['kerf']['facet_error'],options['KerfTolerance']+1e-6)

    def test_oversized_kerf_keeps_profile_in_verified_pairs(self):
        options=sample();before=dict(options)
        with self.assertRaises(CutterFitError) as caught:build(options)
        error=caught.exception
        self.assertEqual(error.role,'kerf');self.assertEqual(options,before)
        self.assertEqual(error.alternatives,[])
        self.assertEqual(error.kerf_suggestions[0]['profile_diameter'],4)
        self.assertIn(error.kerf_suggestions[0]['kerf_diameter'],(6,8,10))
        self.assertEqual(error.kerf_suggestions[0]['kerf_type'],1)
        self.assertIn(error.kerf_suggestions[0]['label'],str(error))
        self.assertIn('End Mill Ø4',str(error))
        for tool in error.kerf_suggestions:
            result=_build(options|dict(dFreza=tool['profile_diameter'],
                KerfToolDiameter=tool['kerf_diameter'],kerf_tool_type=tool['kerf_type']))
            verify(result);self.assertLessEqual(result['round_box']['kerf']['facet_error'],options['KerfTolerance']+1e-6)

    def test_keeps_profile_tool_when_only_kerf_replacement_is_needed(self):
        with self.assertRaises(CutterFitError) as caught:build(sample(dMaterial=3,dFreza=3))
        self.assertTrue(caught.exception.kerf_suggestions)
        self.assertTrue(all(tool['profile_diameter']==3 for tool in caught.exception.kerf_suggestions))

    def test_manual_count_is_preserved_in_recommendation_search(self):
        with self.assertRaises(CutterFitError) as caught:build(sample(auto_joints=False,KolPoShirine=3))
        self.assertEqual(caught.exception.kerf_suggestions,[])
        self.assertIn('не найдено',str(caught.exception))

    def test_strict_manual_tolerance_does_not_invent_working_pairs(self):
        with self.assertRaises(CutterFitError) as caught:build(sample(KerfToolDiameter=8,KerfTolerance=.2))
        self.assertEqual(caught.exception.kerf_suggestions,[])
        self.assertIn('не найдено',str(caught.exception))

    def test_candidate_must_pass_full_build_not_just_pitch_filter(self):
        with patch('geometry_worker._build',side_effect=CutterFitError(['test'],role='kerf')):
            with self.assertRaises(CutterFitError) as caught:build(sample())
        self.assertEqual(caught.exception.kerf_suggestions,[])

    def test_ui_has_only_database_diameter_and_check_does_not_create_vectors(self):
        source=Path('ShipoMaster_Aspire.html').read_text(encoding='utf-8')
        self.assertNotIn('Диаметр фрезы пропилов, мм',source)
        self.assertRegex(source,r'id="KerfToolDiameter"[^>]*readonly="readonly"[^>]*display:none')
        runtime=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
        g=runtime.globals();self.assertEqual(g.added,0)
        self.assertTrue(g.OnLuaButton_CheckKerfTool(g.dialog))
        self.assertEqual(g.added,0);self.assertIn('без создания',g.labels.kerf_tool_hint)
        runtime.execute("engine_result={ok=false,cutter_role='kerf',error='Контуры Ø3 + Ball Nose Ø6'};last_message=nil")
        g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(g.added,0);self.assertIsNone(g.last_message)
        self.assertIn('Ball Nose',g.labels.kerf_tool_hint)
        runtime.execute("engine_result={ok=false,cutter_role='profile',error='Проверенные фрезы контуров: End Mill Ø2 мм.'}")
        g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertIn('End Mill Ø2',g.labels.kerf_tool_hint);self.assertIsNone(g.last_message)
        self.assertEqual(g.added,0)


if __name__=='__main__':unittest.main()
