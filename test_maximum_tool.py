from unittest.mock import patch
import unittest
import test_tool_inventory
import test_project_settings
from geometry_worker import build,normalize
from tool_selection import suggest_joint_counts
from cutter_checks import CutterFitError


class MaximumToolTests(unittest.TestCase):
    setUp=test_tool_inventory.ToolInventoryTests.setUp
    tearDown=test_tool_inventory.ToolInventoryTests.tearDown
    add=test_tool_inventory.ToolInventoryTests.add
    options=test_tool_inventory.ToolInventoryTests.options

    def sample(self,**extra):
        return self.options(mode=0,shirina=200,dlinna=300,visota=100,dMaterial=3,
            Zazor=.05,auto_profile_tool=True,auto_joints=True)|extra

    def test_largest_not_wider_than_mating_stock(self):
        for stock,expected in ((2.7,2),(3,3),(3.2,3),(4,4),(9,4)):
            with self.subTest(stock=stock):
                result=build(self.sample(dMaterial=stock))
                self.assertEqual(result['profile_selection']['diameter'],expected)
                self.assertEqual(result['options']['dFreza'],expected)
                self.assertEqual(result['options']['profile_geometry_id'],f'end{expected}')
                self.assertLessEqual(expected,result['profile_selection']['stock_limit'])

    def test_thinner_bottom_and_divider_limit_tool(self):
        for changes in (dict(bottom_same=False,DMaterialDna=2.7),
                dict(mode=1,divider_same=False,TolshinaPeregorodok=2.7,KolPeregorodokPoDline=1)):
            result=build(self.sample(dMaterial=4)|changes)
            self.assertEqual(result['profile_selection']['diameter'],2)

    def test_full_geometry_rejection_tries_next_smaller(self):
        from tool_selection import build_with_maximum_profile
        tried=[]
        def geometry(o):
            tried.append(o['dFreza'])
            if o['dFreza']==3:raise CutterFitError(['Узкий замок'])
            return dict(ok=True,options=o)
        r=build_with_maximum_profile(self.sample(),normalize,geometry)
        self.assertEqual(tried,[3,2]);self.assertEqual(r['profile_selection']['diameter'],2)
        self.assertEqual(r['profile_selection']['attempts'][0]['diameter'],3)

    def test_no_smaller_tool_is_explicit_and_does_not_expand_slot_for_four(self):
        with self.assertRaisesRegex(ValueError,'не больше 1'):
            build(self.sample(dMaterial=1))

    def test_manual_gap_and_counts_remain_manual(self):
        o=self.sample(auto_joints=False,count_mode=1,KolPoVisote=2,KolPoDlinne=3,KolPoShirine=4,Zazor=.55)
        before=dict(o);r=build(o)
        self.assertEqual(o,before);self.assertEqual(r['options']['Zazor'],.55)
        self.assertEqual([r['options'][k] for k in ('KolPoVisote','KolPoDlinne','KolPoShirine')],[2,3,4])

    def test_minimum_pass_clearance_is_added_for_equal_diameter(self):
        r=build(self.sample(Zazor=0))
        self.assertEqual(r['profile_selection']['diameter'],3)
        self.assertAlmostEqual(r['options']['Zazor'],.05)

    def test_missing_database_never_selects_hypothetical_tool(self):
        with self.assertRaisesRegex(ValueError,'Tool Database'):build(self.sample(tool_db_path=''))

    def test_decimal_comma_source_diameter_keeps_auto_selection(self):
        r=build(self.sample(dFreza='4,0'))
        self.assertEqual(r['profile_selection']['diameter'],3)
        self.assertEqual(r['profile_selection']['previous_diameter'],4)

    def test_disabled_manual_counts_cannot_block_auto_counts(self):
        r=build(self.sample(KolPoVisote='',KolPoDlinne='bad',KolPoShirine='0',count_mode='bad'))
        self.assertEqual(r['profile_selection']['diameter'],3)
        self.assertTrue(all(1<=r['options'][k]<=100 for k in ('KolPoVisote','KolPoDlinne','KolPoShirine')))

    def test_invalid_bend_factor_has_clear_error_before_auto_arithmetic(self):
        for mode in (9,10,11):
            with self.subTest(mode=mode),self.assertRaisesRegex(ValueError,'K должен быть'):
                build(self.sample(mode=mode,BendFactor=1e308))

    def test_book_retries_auto_counts_before_reducing_tool_diameter(self):
        from verify_all_modes import verify
        for stock,diameter in ((2.7,2),(3,3),(4,4),(6,4)):
            with self.subTest(stock=stock):
                r=build(self.sample(mode=5,dMaterial=stock,shirina=300,dlinna=400,visota=200,roof_cut_type=0))
                self.assertEqual(r['profile_selection']['diameter'],diameter)
                verify(r)
                self.assertIn('automatic_count_adjustment',r)

    def test_worker_and_native_joint_suggestion_match(self):
        fixture=test_project_settings.ProjectSettingsTests()
        modes=('Простой','Простой с перегородками','С дном в пазы','С дном в пазы с перегородками',
            'Шип-паз под крышку','Книжка с прорезями','Прямоугольник с прорезями','Дно и крышка в пазы',
            'Изогнутая крышка','Круглая коробка','Овальная — эллипс','Овальная — прямые боковины')
        for mode in range(12):
            for t,c in ((2.7,2),(3,3),(4,3),(6,4),(9,6)):
                with self.subTest(mode=mode,t=t,c=c):
                    o=normalize(dict(mode=mode,shirina=300,dlinna=400,visota=200,dMaterial=t,dFreza=c,
                        Zazor=.2,bottom_in_grooves=True,roof_cut_type=2,kerf_auto_remaining=False,KerfRemaining=.3*t))
                    expected=suggest_joint_counts(o);runtime=fixture.runtime(t);runtime.globals().main('unused')
                    g=runtime.globals();g.lists.mode=modes[mode]
                    for key in ('shirina','dlinna','visota','dFreza','Zazor','roof_cut_type','KerfRemaining'):
                        g.fields[key]=str(o[key])
                    g.checks.bottom_in_grooves=True;g.checks.kerf_auto_remaining=False
                    self.assertTrue(g.OnLuaButton_SuggestJoints(g.dialog))
                    self.assertEqual([int(g.fields[k]) for k in ('KolPoVisote','KolPoDlinne','KolPoShirine')],
                        [expected[k] for k in ('KolPoVisote','KolPoDlinne','KolPoShirine')])


if __name__=='__main__':unittest.main()
