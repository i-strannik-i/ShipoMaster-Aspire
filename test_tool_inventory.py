import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
from geometry_worker import build,_build
from cutter_checks import CutterFitError
from tool_inventory import database_inventory


class ToolInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='Фрезы проверка ')
        self.folder=Path(self.temp.name);self.path=self.folder/'tools.vtdb'
        self.db=sqlite3.connect(self.path)
        self.db.executescript('''
          CREATE TABLE tool_tree_entry(id TEXT,parent_group_id TEXT,tool_geometry_id TEXT,name TEXT,sibling_order INTEGER);
          CREATE TABLE tool_geometry(id TEXT,tool_type INTEGER,units INTEGER,diameter REAL,name_format TEXT);
          CREATE TABLE material(id TEXT,name TEXT); CREATE TABLE machine(id TEXT,name TEXT);
          CREATE TABLE tool_entity(tool_geometry_id TEXT,material_id TEXT,machine_id TEXT,tool_cutting_data_id TEXT);
          CREATE TABLE tool_cutting_data(id TEXT,stepdown REAL,feed_rate REAL,plunge_rate REAL,length_units INTEGER DEFAULT 0,rate_units INTEGER DEFAULT 1,spindle_speed INTEGER DEFAULT 21000);
          INSERT INTO material VALUES ('material','Пластик'),('other','Дерево');
          INSERT INTO machine VALUES ('machine','Станок');
          INSERT INTO tool_tree_entry VALUES ('poly',NULL,NULL,'Poly',0),('wood',NULL,NULL,'Дерево',1);
        ''')
        for name,d,shape in [('end2',2,1),('end3',3,1),('end4',4,1),('ball6',6,0)]:self.add(name,d,shape)
        self.add('foreign_end6',6,1,group='wood');self.add('wrong_material_ball8',8,0,material='other')
        self.add('unconfigured_ball10',10,0,configured=False)
        self.db.commit()

    def tearDown(self):self.db.close();self.temp.cleanup()

    def add(self,name,d,shape,group='poly',material='material',configured=True,units=0):
        self.db.execute('INSERT INTO tool_tree_entry VALUES (?,?,?,?,?)',(name,group,name,None,10+d))
        self.db.execute('INSERT INTO tool_geometry VALUES (?,?,?,?,?)',(name,shape,units,d,'P {Tool Type} ({Diameter|F}{Units Short})'))
        self.db.execute('INSERT INTO tool_cutting_data(id,stepdown,feed_rate,plunge_rate) VALUES (?,?,?,?)',(name,1 if configured else None,1000 if configured else None,500 if configured else None))
        self.db.execute('INSERT INTO tool_entity VALUES (?,?,?,?)',(name,material,'machine',name))
        self.db.commit()

    def options(self,**extra):
        return dict(tool_inventory_mode='database',tool_db_path=str(self.folder),profile_geometry_id='end4',dFreza=4)|extra

    def test_scope_material_and_configured_tools_are_strict_and_read_only(self):
        before=self.path.read_bytes();inventory=database_inventory(self.options())
        self.assertEqual([t['diameter'] for t in inventory['profiles']],[2,3,4])
        self.assertEqual([t['diameter'] for t in inventory['kerfs']],[2,3,4,6])
        self.assertEqual(inventory['scope'],'Poly');self.assertIn('Пластик',inventory['note'])
        self.assertEqual(self.path.read_bytes(),before)

    def test_switching_group_does_not_reuse_other_tools(self):
        inventory=database_inventory(self.options(profile_geometry_id='foreign_end6',dFreza=6))
        self.assertEqual([t['diameter'] for t in inventory['profiles']],[6])
        self.assertEqual(inventory['scope'],'Дерево')

    def test_missing_bad_identity_mismatch_or_schema_never_falls_back(self):
        for changes in (dict(tool_db_path=''),dict(profile_geometry_id=''),dict(profile_geometry_id='missing'),dict(dFreza=3)):
            with self.subTest(changes=changes):
                inventory=database_inventory(self.options(**changes))
                self.assertEqual(inventory['profiles'],[]);self.assertEqual(inventory['kerfs'],[])
        self.db.execute('DROP TABLE material');self.db.commit()
        self.assertEqual(database_inventory(self.options())['profiles'],[])

    def test_multiple_material_contexts_do_not_mix(self):
        self.db.execute("INSERT INTO tool_entity VALUES ('end4','other','machine','end4')");self.db.commit()
        inventory=database_inventory(self.options())
        self.assertEqual(inventory['profiles'],[]);self.assertIn('однозначно',inventory['note'])

    def test_native_cut_parameters_must_match_context(self):
        self.assertEqual(database_inventory(self.options(profile_stepdown=0))['profiles'],[])
        inventory=database_inventory(self.options(profile_stepdown=1,profile_feed_rate=1000,
            profile_plunge_rate=500,profile_rate_units=1,profile_spindle_speed=21000))
        self.assertEqual([t['diameter'] for t in inventory['profiles']],[2,3,4])

    def test_inch_diameter_is_converted_to_mm(self):
        self.add('inch',.125,1,group='wood',units=1)
        inventory=database_inventory(self.options(profile_geometry_id='inch',dFreza=3.175))
        self.assertIn(3.175,[t['diameter'] for t in inventory['profiles']])

    def test_full_recommendations_use_only_real_candidates(self):
        from test_kerf_recommendations import sample
        options=sample(shirina=150,KerfToolDiameter=100,kerf_tool_type=0,kerf_auto_tolerance=True,material_kind=0)|self.options()
        with self.assertRaises(CutterFitError) as caught:build(options)
        suggestions=caught.exception.kerf_suggestions
        self.assertTrue(suggestions)
        self.assertIn('Набор «Poly»',str(caught.exception))
        for item in suggestions:
            self.assertIn(item['profile_diameter'],(2,3,4))
            self.assertIn((item['kerf_type'],item['kerf_diameter']),((0,2),(0,3),(0,4),(1,6)))
            self.assertEqual(item['inventory_source'],'database');self.assertEqual(item['scope'],'Poly')
            self.assertIn('P ',item['label'])
            self.assertIn(item['label'],str(caught.exception))
            self.assertTrue(_build(options|dict(dFreza=item['profile_diameter'],KerfToolDiameter=item['kerf_diameter'],kerf_tool_type=item['kerf_type']))['ok'])

    def test_missing_database_suppresses_native_recommendations(self):
        from test_kerf_recommendations import sample
        with self.assertRaises(CutterFitError) as caught:build(sample()|self.options(tool_db_path=''))
        self.assertEqual(caught.exception.kerf_suggestions,[])
        self.assertIn('Выберите контурную фрезу',str(caught.exception))

    def test_profile_replacements_cannot_include_foreign_end_six(self):
        options=self.options(mode=9,shirina=300,visota=100,dMaterial=3,Zazor=.05,
            bottom_in_grooves=True,roof_cut_type=0)
        with self.assertRaises(CutterFitError) as caught:build(options)
        self.assertEqual(caught.exception.alternatives,[2,3])
        self.assertIn('Poly',str(caught.exception))


if __name__=='__main__':unittest.main()
