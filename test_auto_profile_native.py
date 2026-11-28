import unittest
import test_project_settings
from geometry_worker import lua


class AutoProfileNativeTests(unittest.TestCase):
    def runtime(self,broken=False):
        l=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
        l.execute('''
          checks.profile_db=true;checks.auto_profile_tool=true
          fields.dFreza='4';checks.auto_joints=false
          saved_auto={}
          function make_tool(d)
            return {ToolType=0,ToolDia=d,InMM=true,Stepdown=1,FeedRate=1000,PlungeRate=500,
              RateUnits=1,SpindleSpeed=21000,ToolDBId={SaveDefaults=function() saved_profile=d end}}
          end
          tools={ProfileToolPicker=make_tool(4)};original_tool=tools.ProfileToolPicker
          function HTML_Dialog() return {AddLabelField=function() end,AddToolPicker=function() end,
            AddToolPickerValidToolType=function() end,GetTool=function() return make_tool(3) end} end
          function ToolDBId() return {} end
          dialog.UpdateToolPickerField=function(self,key,tool) tools[key]=tool end
          engine_result.profile_selection={geometry_id='three',diameter=3,name='P End Mill (3 mm)',
            scope='Poly',stock_limit=3,effective_gap=.05,required_gap=.05,
            parameters={stepdown_mm=1,feed_rate=1000,plunge_rate=500,rate_units=1,spindle_speed=21000}}
        ''')
        if broken:l.execute("function HTML_Dialog() error('Picker API failure') end")
        return l

    def test_native_picker_and_saved_tool_change_before_vectors_are_added(self):
        l=self.runtime();g=l.globals();g.OnLuaButton_Create(g.dialog)
        self.assertEqual(g.saved_profile,3)
        self.assertEqual(float(g.fields.dFreza),3);self.assertAlmostEqual(float(g.fields.Zazor),.05)
        self.assertEqual(g.added,1)

    def test_failed_apply_adds_no_vectors_and_keeps_original_tool(self):
        l=self.runtime(broken=True);g=l.globals();g.OnLuaButton_Create(g.dialog)
        self.assertEqual(g.added,0);self.assertIsNone(g.saved_profile)
        self.assertEqual(g.tools.ProfileToolPicker.ToolDia,4)
        self.assertIn('Детали не добавлены',g.last_message)

    def test_changed_cut_parameters_abort_before_application(self):
        l=self.runtime();l.execute("function HTML_Dialog() return {AddLabelField=function() end,AddToolPicker=function() end,AddToolPickerValidToolType=function() end,GetTool=function() local t=make_tool(3);t.FeedRate=999;return t end} end")
        g=l.globals();g.OnLuaButton_Create(g.dialog)
        self.assertEqual(g.added,0);self.assertEqual(g.tools.ProfileToolPicker.ToolDia,4)

    def test_missing_selection_from_old_engine_cannot_create_under_auto_mode(self):
        l=self.runtime();l.execute('engine_result.profile_selection=nil')
        g=l.globals();g.OnLuaButton_Create(g.dialog);self.assertEqual(g.added,0)

    def test_oversized_current_tool_cannot_block_smaller_auto_candidate(self):
        l=self.runtime();l.execute("checks.auto_joints=true;fields.shirina='30';fields.dlinna='40';fields.visota='25';stock=3")
        g=l.globals();g.OnLuaButton_Create(g.dialog)
        self.assertEqual(g.saved_profile,3);self.assertEqual(g.added,1)

    def test_next_check_keeps_automatically_selected_tool(self):
        l=self.runtime();g=l.globals();g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(float(g.fields.dFreza),3)
        # Aspire's original visible picker still holds its old value; the
        # verified contextual tool must remain authoritative until a new pick.
        g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(float(g.fields.dFreza),3)

    def test_save_does_not_replace_final_kerf_count_with_fast_estimate(self):
        l=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
        l.execute('''
          stock=3;lists.mode='Круглая коробка';fields.shirina='300';fields.visota='200';fields.dFreza='3'
          fields.Zazor='.55';checks.bottom_in_grooves=true;fields.SmeshenieDno='5';fields.roof_cut_type='2'
          checks.kerf_same_tool=false;fields.KerfToolDiameter='6';fields.kerf_tool_type='1'
          checks.kerf_auto_remaining=true;fields.KerfRemaining='1'
          engine_result.round_box={seam={count=9},tab_count=60}
        ''')
        g=l.globals();g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(int(g.fields.KolPoShirine),60)
        g.fields.KerfRemaining='.45';g.fields.ProrRasstOtKraya='999'
        g.OnLuaButton_SaveSettings(g.dialog)
        self.assertEqual(int(g.fields.KolPoShirine),60)
        l.execute('engine_result.round_box=nil')
        g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(int(g.fields.KolPoShirine),60)
        g.fields.shirina='500';g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertNotEqual(int(g.fields.KolPoShirine),60)

    def test_reenabled_auto_does_not_keep_edited_manual_count(self):
        l=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
        l.execute("stock=3;lists.mode='Круглая коробка';fields.shirina='300';fields.visota='200';fields.dFreza='3';fields.Zazor='.05';engine_result.round_box={seam={count=11},tab_count=60}")
        g=l.globals();g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(int(g.fields.KolPoShirine),60)
        # Edit in manual mode, then enable auto before the next Lua callback.
        g.fields.KolPoShirine='3';l.execute('engine_result.round_box=nil')
        g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertGreater(int(g.fields.KolPoShirine),3)

    def test_worker_count_adjustment_is_shown_and_kept_without_tool_auto(self):
        l=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
        l.execute("""engine_result.options={KolPoVisote=4,KolPoDlinne=5,KolPoShirine=6};engine_result.automatic_count_adjustment={selected={}}
          persisted={};original_registry=Registry
          function Registry(...) local r=original_registry(...);r.SetString=function(self,k,v) persisted[k]=v end;return r end
        """)
        g=l.globals();g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual([int(g.fields[k]) for k in ('KolPoVisote','KolPoDlinne','KolPoShirine')],[4,5,6])
        self.assertEqual(int(g.persisted.KolPoShirine),6)
        l.execute('engine_result.options=nil;engine_result.automatic_count_adjustment=nil')
        g.OnLuaButton_CheckKerfTool(g.dialog)
        self.assertEqual(int(g.fields.KolPoShirine),6)


if __name__=='__main__':unittest.main()
