"""User mistakes must be rejected clearly, without changing unrelated controls."""
import unittest
from geometry_worker import normalize
import test_project_settings


class UserInputTests(unittest.TestCase):
    def test_active_numeric_errors_name_the_field_in_russian(self):
        for mode in range(12):
            for value in ('', ' ', '300 мм', '1_000', '1,2,3', 'NaN', 'inf', '1e999', None, True):
                with self.subTest(mode=mode,value=value),self.assertRaisesRegex(ValueError,'Ширина / диаметр'):
                    normalize(dict(mode=mode,shirina=value))

    def test_common_decimal_formats(self):
        for value in (' 300 ', '300,0', '300.0', '3e2'):
            self.assertEqual(normalize(dict(shirina=value))['shirina'],300)

    def test_invalid_boolean_is_not_silently_false(self):
        for value in ('maybe','',2,None):
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'переключателя'):
                normalize(dict(bottom_same=value))
        self.assertTrue(normalize(dict(bottom_same=' TRUE '))['bottom_same'])
        self.assertTrue(normalize(dict(auto_joints='1'))['auto_joints'])

    def test_inherited_and_inactive_fields_do_not_block_other_modes(self):
        cases=[dict(bottom_same=True,DMaterialDna=''),
            dict(mode=9,dlinna='',KolPoDlinne=''),
            dict(joint_locks=False,LockInterference=0),
            dict(mode=0,divider_same=False,TolshinaPeregorodok='',VisotaPeregorodok=''),
            dict(mode=0,kerf_auto_remaining=False,KerfRemaining='',KerfToolDiameter=''),
            dict(mode=9,roof_cut_type=2,kerf_auto_remaining=True,KerfRemaining=''),
            dict(mode=0,roof_same=False,RoofThickness='',radius_auto=False,RoofRadius=''),
            dict(mode=9,walls_in_grooves=True,WallBridge=''),
            dict(mode=9,roof_cut_type=1,RazmerPror='',ProrRasstOtKraya=''),
            dict(mode=8,roof_cut_type=1,RazmerPror='',ProrRasstOtKraya='')]
        cases.append(dict(auto_joints=True,DlinaShipa=''))
        for options in cases:
            before=dict(options)
            with self.subTest(options=options):
                normalize(options)
                self.assertEqual(options,before)

    def test_activating_invalid_option_requires_correction(self):
        for options in (dict(bottom_same=False,DMaterialDna=''),
                dict(joint_locks=True,LockInterference=0),
                dict(mode=10,dlinna=''),dict(mode=11,dlinna=''),
                dict(mode=1,divider_same=False,TolshinaPeregorodok=''),
                dict(mode=9,roof_cut_type=2,kerf_auto_remaining=False,KerfRemaining=''),
                dict(mode=8,roof_same=False,RoofThickness=''),
                dict(mode=0,walls_in_grooves=True,WallBridge='')):
            with self.subTest(options=options),self.assertRaises(ValueError):normalize(options)

    def test_native_round_does_not_require_hidden_oval_length(self):
        l=test_project_settings.ProjectSettingsTests().runtime(3);l.globals().main('unused')
        l.execute("lists.mode='Круглая коробка';fields.shirina='300';fields.dlinna='' ")
        self.assertTrue(l.globals().OnLuaButton_SuggestJoints(l.globals().dialog))
        self.assertEqual(l.globals().fields.dlinna,'')

    def test_failed_auto_selection_does_not_partially_replace_counts(self):
        l=test_project_settings.ProjectSettingsTests().runtime(3);l.globals().main('unused')
        l.execute("fields.visota='200';fields.dlinna='';fields.KolPoVisote='7';fields.KolPoDlinne='8';fields.KolPoShirine='9'")
        self.assertFalse(l.globals().OnLuaButton_SuggestJoints(l.globals().dialog))
        self.assertEqual([l.globals().fields[k] for k in ('KolPoVisote','KolPoDlinne','KolPoShirine')],['7','8','9'])

    def test_bad_database_diameter_does_not_reach_geometry(self):
        for diameter in (0,-3,101,float('nan'),float('inf')):
            l=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
            l.execute('tools={ProfileToolPicker={ToolType=0,InMM=true}};checks.profile_db=true')
            l.globals().tools.ProfileToolPicker.ToolDia=diameter
            l.globals().OnLuaButton_Create(l.globals().dialog)
            self.assertEqual(l.globals().added,0)

    def test_ranges_and_integer_counts_reject_user_mistakes(self):
        for options in (dict(shirina=0),dict(dlinna=-1),dict(visota=10001),
                dict(dMaterial=0),dict(dFreza=-1),dict(dFreza=101),dict(Zazor=-.1),dict(Zazor=1.01),
                dict(KolPoVisote=0),dict(KolPoVisote=1.5),dict(KolPoShirine=101),
                dict(mode=1,KolPeregorodokPoDline=-1),dict(mode=1,KolPeregorodokPoShirine=21),
                dict(mode=8,roof_cut_type=8),dict(mode=13),dict(count_mode=3)):
            with self.subTest(options=options),self.assertRaises(ValueError):normalize(options)

    def test_round_and_oval_through_cut_settings_remain_active(self):
        for mode in (9,10,11):
            for pattern in (-1,1):
                o=normalize(dict(mode=mode,roof_cut_type=pattern,ProrMezduLin=7,
                    ProrMezduParal=11,ProrKolPoShirine=4,KerfMinWeb=2))
                self.assertEqual([o[k] for k in ('ProrMezduLin','ProrMezduParal','ProrKolPoShirine','KerfMinWeb')],[7,11,4,2])
                with self.assertRaises(ValueError):normalize(dict(mode=mode,roof_cut_type=pattern,ProrMezduLin=''))


if __name__=='__main__':unittest.main()
