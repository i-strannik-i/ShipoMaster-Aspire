import json,tempfile,unittest
from copy import deepcopy
from pathlib import Path
from geometry_worker import build
from box_passport import attach_passport,save_passport
from box_assembly import build_box_assembly
from layout_info import add_info


class PassportTests(unittest.TestCase):
    def test_identity_matches_assembly_and_info_without_cut_changes(self):
        for mode in (0,4,7,9,10,11):
            o=dict(mode=mode,material_kind=0,dMaterial=3,dFreza=3,shirina=200,dlinna=320,roof_cut_type=0)
            r=build(o);same=build(o|dict(task='box_assembly',info_sheet_width=2000))
            self.assertEqual(r['passport']['bundle_id'],same['passport']['bundle_id'])
            before=deepcopy(r['parts']);add_info(r)
            self.assertEqual(r['parts'],before)
            self.assertTrue(all(c['bundle_id']==r['passport']['bundle_id'] for c in r['info']['labels']))
            assembly=build_box_assembly(r)
            self.assertTrue(any(r['passport']['bundle_id'] in t for t in assembly['info']['texts']))

    def test_translations_do_not_change_identity_but_geometry_fit_or_stock_do(self):
        o=dict(mode=4,material_kind=0,dMaterial=3,dFreza=3)
        r=build(o);moved=deepcopy(r)
        for p in moved['parts']:
            for c in p['contours']:c['points']=[[x+1200,y-400] for x,y in c['points']]
        self.assertEqual(attach_passport(moved)['passport']['bundle_id'],r['passport']['bundle_id'])
        for change in (dict(LockInterference=.2),dict(lid_removable=True),dict(dMaterial=4)):
            self.assertNotEqual(build(o|change)['passport']['bundle_id'],r['passport']['bundle_id'])
        moved['parts'][0]['contours'][0]['points'][2][0]+=.01
        self.assertNotEqual(attach_passport(moved)['passport']['bundle_id'],r['passport']['bundle_id'])

    def test_saved_passport_integrity_and_no_private_database_path(self):
        r=build(dict(mode=0,tool_db_path='PRIVATE-LOCAL-PATH',profile_geometry_id='private-id'))
        self.assertNotIn('PRIVATE-LOCAL-PATH',r['passport_json']);self.assertNotIn('private-id',r['passport_json'])
        with tempfile.TemporaryDirectory() as tmp:
            first=save_passport(r['passport_json'],tmp)
            self.assertEqual(save_passport(r['passport_json'],tmp),first)
            self.assertEqual(json.loads(Path(first['passport_path']).read_text(encoding='utf-8')),r['passport'])
            bad=deepcopy(r['passport']);bad['fit_note']='corrupted'
            with self.assertRaises(ValueError):save_passport(json.dumps(bad),tmp)
            Path(first['passport_path']).write_text('user data',encoding='utf-8')
            with self.assertRaises(ValueError):save_passport(r['passport_json'],tmp)

    def test_native_mismatched_passport_blocks_assembly_without_new_vectors(self):
        from test_project_settings import ProjectSettingsTests
        from geometry_worker import lua
        runtime=ProjectSettingsTests().resize_runtime(5000,5000)
        runtime.execute("saved={};function Registry(name) return {GetString=function(self,k,d) return saved[name..':'..k] or d end,SetString=function(self,k,v) saved[name..':'..k]=v end,SetBool=function() end,SetInt=function() end} end")
        r=add_info(build(dict(mode=0,dMaterial=4,dFreza=4)))
        runtime.execute('engine_result='+lua(r));g=runtime.globals();g.OnLuaButton_Create(g.dialog)
        before=g.added
        assembly=build_box_assembly(r);assembly['passport']=deepcopy(r['passport']);assembly['passport']['bundle_id']='SM-000000000000'
        runtime.execute('engine_result='+lua(assembly))
        g.OnLuaButton_BoxAssembly(g.dialog)
        self.assertEqual(g.added,before);self.assertIn('Паспорт',g.last_message)

if __name__=='__main__':unittest.main()
