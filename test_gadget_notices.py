import unittest
import test_project_settings


class GadgetNoticeTests(unittest.TestCase):
    def test_live_dialog_messages_use_owned_overlay_without_native_messagebox(self):
        l=test_project_settings.ProjectSettingsTests().runtime(3)
        l.execute('''
          old_html=HTML_Dialog
          function HTML_Dialog(...)
            local d=old_html(...)
            d.ShowDialog=function(self)
              OnLuaButton_Export(self)
              first_notice=labels.dialog_notice;first_sequence=fields.dialog_notice_sequence
              OnLuaButton_Export(self)
              second_sequence=fields.dialog_notice_sequence
              return false
            end
            return d
          end
        ''')
        self.assertTrue(l.globals().main('unused'))
        self.assertIn('временно отключён',l.globals().first_notice)
        self.assertEqual(l.globals().first_sequence,'1');self.assertEqual(l.globals().second_sequence,'2')
        self.assertIsNone(l.globals().last_message)

    def test_startup_without_job_keeps_native_fallback(self):
        l=test_project_settings.ProjectSettingsTests().runtime(3);l.execute('has_job=false')
        self.assertFalse(l.globals().main('unused'));self.assertIn('Thickness',l.globals().last_message)

    def test_native_request_forwards_database_identity_and_current_cut_parameters(self):
        l=test_project_settings.ProjectSettingsTests().resize_runtime(5000,5000)
        l.execute('''
          function GetToolDatabaseLocation() return 'C:/Aspire/ToolDatabase' end
          checks.profile_db=true
          tools={ProfileToolPicker={ToolType=0,ToolDia=3,InMM=true,Stepdown=1,FeedRate=1000,
            PlungeRate=500,RateUnits=1,SpindleSpeed=21000}}
          old_registry=Registry
          function Registry(name)
            local r=old_registry(name);local get=r.GetString
            r.GetString=function(self,k,d) if k=='profile_tool__geomId' then return 'selected-id' end;return get(self,k,d) end
            return r
          end
          captured=''
          io.open=function() return {write=function(self,...) for _,v in ipairs({...}) do captured=captured..tostring(v) end end,close=function() end} end
        ''')
        l.globals().OnLuaButton_Create(l.globals().dialog)
        for text in ('tool_inventory_mode=database\n','tool_db_path=C:/Aspire/ToolDatabase\n',
                'profile_geometry_id=selected-id\n','profile_stepdown=1\n','profile_feed_rate=1000\n',
                'profile_plunge_rate=500\n','profile_rate_units=1\n','profile_spindle_speed=21000\n'):
            self.assertIn(text,l.globals().captured)


if __name__=='__main__':unittest.main()
