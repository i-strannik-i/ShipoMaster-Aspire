import tempfile,unittest
from pathlib import Path
from geometry_worker import lua
import test_project_settings


class AsyncUpdateTests(unittest.TestCase):
    def runtime(self,folder):
        runtime=test_project_settings.ProjectSettingsTests().runtime()
        runtime.globals().main('C:/Тест 🌟/ShipoMaster Aspire')
        runtime.globals().request_file=str(Path(folder)/'check.txt')
        runtime.execute('os.tmpname=function() return request_file end;clock=100;os.time=function() return clock end')
        self.commands=[]
        def launch(command):
            script=Path(str(runtime.globals().request_file)+'.vbs')
            text=script.read_text(encoding='utf-16')
            self.assertIn('C:/Тест 🌟/ShipoMaster Aspire',text)
            self.assertIn(', 0, False',text)
            self.commands.append(command)
            return 0
        runtime.globals().launch_callback=launch
        runtime.execute('os.execute=function(command) return launch_callback(command) end')
        return runtime

    def test_start_does_not_wait_and_partial_output_is_not_applied(self):
        with tempfile.TemporaryDirectory() as folder:
            runtime=self.runtime(folder);g=runtime.globals();before=g.fields.shirina
            self.assertTrue(g.OnLuaButton_CheckUpdate(g.dialog))
            self.assertEqual(g.fields.update_check_state,'pending')
            g.OnLuaButton_CheckUpdate(g.dialog);self.assertEqual(len(self.commands),1)
            output=Path(str(g.request_file)+'.lua');output.write_text('return {ok=true,',encoding='utf-8')
            g.OnLuaButton_PollUpdateCheck(g.dialog)
            self.assertEqual(g.fields.update_check_state,'pending')
            output.write_text('return '+lua(dict(ok=True,available=True,message='Доступна новая версия')),encoding='utf-8')
            g.OnLuaButton_PollUpdateCheck(g.dialog)
            self.assertEqual(g.fields.update_check_state,'done');self.assertEqual(g.fields.update_available,'1')
            self.assertEqual(g.fields.shirina,before)
            self.assertFalse(output.exists());self.assertFalse(Path(str(g.request_file)).exists())

    def test_timeout_is_quiet_and_manual_retry_starts_new_worker(self):
        with tempfile.TemporaryDirectory() as folder:
            runtime=self.runtime(folder);g=runtime.globals()
            g.OnLuaButton_CheckUpdate(g.dialog);g.clock=145
            g.OnLuaButton_PollUpdateCheck(g.dialog)
            self.assertEqual(g.fields.update_check_state,'error');self.assertEqual(g.fields.update_available,'0')
            self.assertIn('Проверить сейчас',g.labels.about_update_status)
            self.assertIsNone(g.last_message)
            g.OnLuaButton_CheckUpdate(g.dialog)
            self.assertEqual(len(self.commands),2);self.assertEqual(g.fields.update_check_state,'pending')
            g.clock=200;g.OnLuaButton_PollUpdateCheck(g.dialog)


if __name__=='__main__':unittest.main()
