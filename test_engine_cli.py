"""Integration tests against the built executable, including per-part DXF export."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from lupa import LuaRuntime
from verify_all_modes import verify
from version import VERSION

ENGINE = Path(__file__).parent / 'bin' / 'ShipoMasterEngine.exe'


@unittest.skipUnless(ENGINE.exists(), 'Build the engine EXE first')
class EngineCliTests(unittest.TestCase):
    def test_ellipse_output_remains_valid_after_coordinate_rounding(self):
        with tempfile.TemporaryDirectory() as temp:
            r=self.run_engine(Path(temp),'mode=10\nshirina=200\ndlinna=300\nvisota=200\ndMaterial=9\ndFreza=3\nroof_cut_type=2\nkerf_auto_remaining=false\nKerfRemaining=1\nKerfToolDiameter=2\nkerf_tool_type=0\nbottom_in_grooves=false\nKerfTolerance=2\n')
            self.assertTrue(r['ok'],r)
            self.assertEqual(r['version'],VERSION)
            verify(r)

    def test_blind_300_by_200_wall_respects_remaining_and_seam(self):
        with tempfile.TemporaryDirectory() as temp:
            r=self.run_engine(Path(temp),'KerfTolerance=2\nmode=9\nshirina=300\nvisota=200\ndMaterial=3\ndFreza=3\nbottom_in_grooves=true\nroof_cut_type=2\nkerf_auto_remaining=false\nKerfRemaining=1\nKerfToolDiameter=6\nkerf_tool_type=1\ncount_mode=1\nKolPoShirine=49\n')
            self.assertTrue(r['ok'],r)
            self.assertAlmostEqual(r['round_box']['developed_length'],878.1674039264,places=6)
            self.assertEqual(r['round_box']['kerf']['length_reference'],'kerfed_skin_and_solid_seam')
            verify(r)

    def test_three_mm_round_box_closed_panel_slots(self):
        with tempfile.TemporaryDirectory() as temp:
            r=self.run_engine(Path(temp),'KerfTolerance=2\nmode=9\nshirina=300\nvisota=100\ndMaterial=3\ndFreza=3\nbottom_in_grooves=true\ncount_mode=1\nKolPoShirine=49\n')
            self.assertTrue(r['ok'],r)
            verify(r)
            self.assertEqual(r['version'],VERSION)
            self.assertEqual([sum(bool(c.get('hole')) for c in p['contours']) for p in r['parts']],[0,49,49])
            self.assertEqual(r['round_box']['seam']['kind'],'puzzle_joint_no_glue')
            self.assertEqual(r['round_box']['seam']['count'],3)
            self.assertAlmostEqual(r['round_box']['seam']['depth'],9.4)

    def test_both_oval_shapes_in_built_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            for mode in (10,11):
                for pattern in (0,1,2):
                    folder=Path(temp)/f'{mode}_{pattern}';folder.mkdir()
                    r=self.run_engine(folder,f'KerfTolerance=2\nmode={mode}\nshirina=200\ndlinna=300\nvisota=120\nroof_cut_type={pattern}\nbottom_in_grooves=true\nexport_dir={folder}\n')
                    self.assertTrue(r['ok'],r);verify(r)
                    self.assertEqual(r['version'],VERSION)
                    self.assertEqual(r['options']['dlinna'],300)
                    self.assertEqual(r['round_box']['shape'],'ellipse' if mode==10 else 'stadium')
                    self.assertEqual(r['round_box']['seam']['on_straight'],mode==11)
                    self.assertEqual(r['round_box']['joint_type'],'wall_tabs_panel_mortises')
                    for panel in r['parts'][1:]:
                        self.assertEqual(sum(c.get('hole',False) for c in panel['contours']),r['round_box']['tab_count'])
                    self.assertFalse(any(c.get('hole') for c in r['parts'][0]['contours']))
                    self.assertEqual(len(list(folder.glob('*.dxf'))),3)

    def test_round_box_patterns_and_assembly(self):
        with tempfile.TemporaryDirectory() as temp:
            for pattern in (0,1,2):
                folder=Path(temp)/str(pattern);folder.mkdir()
                r=self.run_engine(folder,f'KerfTolerance=2\nmode=9\nshirina=200\nvisota=120\nroof_cut_type={pattern}\nbottom_in_grooves=true\nexport_dir={folder}\n')
                self.assertTrue(r['ok'],r);self.assertEqual(r['version'],VERSION)
                verify(r);self.assertEqual(len(r['parts']),3)
                self.assertEqual(r['round_box']['joint_type'],'wall_tabs_panel_mortises')
                for panel in r['parts'][1:]:
                    self.assertEqual(sum(c.get('hole',False) for c in panel['contours']),r['round_box']['tab_count'])
                self.assertEqual(len(list(folder.glob('*.dxf'))),3)
                if pattern==2:self.assertEqual(len(list(folder.glob('*KERF_DEPTH.txt'))),1)
            folder=Path(temp)/'assembly';folder.mkdir()
            r=self.run_engine(folder,'mode=9\ntask=box_assembly\n')
            self.assertTrue(r['ok'],r);self.assertTrue(r['info']['assembly'])

    def test_existing_lock_control_presses_round_and_oval_seams_in_built_engine(self):
        from shapely.geometry import box
        from shapely import affinity
        from test_book_wall_grooves import shape
        with tempfile.TemporaryDirectory() as temp:
            for mode in (9,10,11):
                for closed in (False,True):
                    text=f'mode={mode}\nshirina=200\ndlinna=300\nvisota=100\ndMaterial=3\ndFreza=3\nZazor=.05\nroof_cut_type=0\nbottom_in_grooves={str(closed).lower()}\n'
                    plain=self.run_engine(Path(temp),text+'joint_locks=false\n')
                    pressed=self.run_engine(Path(temp),text+'joint_locks=true\nLockInterference=.2\n')
                    self.assertTrue(plain['ok'],plain);self.assertTrue(pressed['ok'],pressed);verify(pressed)
                    m=pressed['round_box'];seam=m['seam'];self.assertEqual(seam['lock_interference'],.2)
                    self.assertEqual(m['developed_length'],plain['round_box']['developed_length'])
                    def local(result):
                        part=result['parts'][0];return affinity.translate(shape(part),-part['origin'][0],-part['origin'][1])
                    tongue=local(plain).intersection(box(-seam['depth']-1,0,-1e-6,100))
                    seated=affinity.translate(tongue,m['developed_length'],0)
                    overlap=local(pressed).intersection(seated)
                    self.assertEqual(len(overlap.geoms),2*seam['count'])

    def run_engine(self, folder, text):
        request = folder / 'request.txt'
        output = folder / 'result.lua'
        request.write_text(text, encoding='utf-8-sig')
        subprocess.run([str(ENGINE.resolve()), str(request), str(output)],
                       check=True, timeout=60)
        result = json.loads(output.with_suffix('.json').read_text(encoding='utf-8'))
        native = LuaRuntime().execute(output.read_text(encoding='utf-8'))
        self.assertEqual(result['ok'], native.ok)
        return result

    def test_all_nine_modes_export_with_lua_response(self):
        with tempfile.TemporaryDirectory(prefix='ShipoMaster проверка ') as temp:
            for mode,mount,cut in [(m,0,-1) for m in range(9)]+[(8,1,1),(8,0,2),(8,1,2)]:
                with self.subTest(mode=mode,mount=mount,cut=cut):
                    folder = Path(temp) / f'{mode}_{mount}_{cut}'
                    folder.mkdir()
                    result = self.run_engine(folder,
                        f'mode={mode}\nroof_mount={mount}\nroof_cut_type={cut}\nbottom_in_grooves={str(cut==2).lower()}\ndMaterial=4\ndFreza=4\ncount_mode=1\n'
                        'KolPeregorodokPoDline=2\nKolPeregorodokPoShirine=1\n'
                        f'export_dir={folder}\n')
                    self.assertTrue(result['ok'], result)
                    self.assertEqual(result['version'], VERSION)
                    verify(result)
                    if cut==2:
                        notes=list(folder.glob('*KERF_DEPTH.txt'))
                        self.assertEqual(len(notes),1)
                        self.assertIn('3.4000',notes[0].read_text(encoding='utf-8-sig'))
                        self.assertEqual(result['roof']['cut_pattern'],'blind_kerf')
                    files = list(folder.glob('*.dxf'))
                    self.assertEqual(len(files), len(result['parts']))
                    for path in files:
                        text = path.read_text(encoding='ascii')
                        self.assertIn('$INSUNITS\n70\n4\n', text)
                        self.assertTrue(text.endswith('0\nEOF\n'))

    def test_invalid_input_writes_error_without_dxf(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            result = self.run_engine(folder, f'shirina=nan\nexport_dir={folder}\n')
            self.assertFalse(result['ok'])
            self.assertIn('Ширина / диаметр', result['error'])
            self.assertFalse(list(folder.glob('*.dxf')))

    def test_user_errors_in_built_engine_leave_no_exported_parts(self):
        for field,value,label in [('shirina','','Ширина'),('dlinna','300 мм','Длина'),
                ('visota','-1','Высота'),('KolPoVisote','1.5','целое число'),
                ('Zazor','2','Зазор'),('LockInterference','0','Натяг')]:
            with self.subTest(field=field),tempfile.TemporaryDirectory() as temp:
                folder=Path(temp)
                result=self.run_engine(folder,f'{field}={value}\nexport_dir={folder}\n')
                self.assertFalse(result['ok'])
                self.assertIn(label,result['error'])
                self.assertFalse(list(folder.glob('*.dxf')))

    def test_inherited_and_disabled_fields_in_built_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            result=self.run_engine(Path(temp),'bottom_same=true\nDMaterialDna=\njoint_locks=false\nLockInterference=0\n')
            self.assertTrue(result['ok'],result.get('error'))
            verify(result)

    def test_database_scope_and_full_names_in_built_engine(self):
        import test_tool_inventory
        from test_kerf_recommendations import sample
        fixture=test_tool_inventory.ToolInventoryTests();fixture.setUp()
        try:
            options=sample()|fixture.options()
            text='\n'.join(f'{k}={str(v).lower() if isinstance(v,bool) else v}' for k,v in options.items())+'\n'
            before=fixture.path.read_bytes()
            result=self.run_engine(fixture.folder,text)
            self.assertFalse(result['ok']);self.assertTrue(result['kerf_options'])
            self.assertIn('Набор «Poly»',result['error'])
            for tool in result['kerf_options']:
                self.assertIn(tool['label'],result['error'])
                self.assertEqual(tool['inventory_source'],'database');self.assertEqual(tool['scope'],'Poly')
                self.assertIn(tool['profile_diameter'],(2,3,4))
                self.assertIn((tool['kerf_type'],tool['kerf_diameter']),((0,2),(0,3),(0,4),(1,6)))
            self.assertEqual(fixture.path.read_bytes(),before)
            self.assertFalse(list(fixture.folder.glob('*.dxf')))
        finally:fixture.tearDown()

    def test_maximum_profile_metadata_reaches_native_lua_in_built_engine(self):
        import test_tool_inventory
        fixture=test_tool_inventory.ToolInventoryTests();fixture.setUp()
        try:
            for mode in (0,5,9):
                o=fixture.options(mode=mode,auto_profile_tool=True,auto_joints=True,dMaterial=3,
                    shirina=300,dlinna=400,visota=200,Zazor=.05,roof_cut_type=0)
                text='\n'.join(f'{k}={str(v).lower() if isinstance(v,bool) else v}' for k,v in o.items())+'\n'
                r=self.run_engine(fixture.folder,text)
                self.assertTrue(r['ok'],r)
                self.assertEqual(r['profile_selection']['diameter'],3)
                self.assertEqual(r['profile_selection']['stocks'][0],['Стенки',3])
                verify(r)
                if mode==5:self.assertIn('automatic_count_adjustment',r)
        finally:fixture.tearDown()

    def test_unknown_database_has_no_hypothetical_native_recommendations(self):
        from test_kerf_recommendations import sample
        with tempfile.TemporaryDirectory() as temp:
            options=sample()|dict(tool_inventory_mode='database',tool_db_path='',profile_geometry_id='')
            text='\n'.join(f'{k}={str(v).lower() if isinstance(v,bool) else v}' for k,v in options.items())+'\n'
            result=self.run_engine(Path(temp),text)
            self.assertFalse(result['ok']);self.assertEqual(result['kerf_options'],[])
            self.assertIn('Выберите контурную фрезу',result['error'])

    def test_user_055_clearance_has_no_receiver_peaks_in_built_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            result=self.run_engine(Path(temp),'mode=9\nshirina=300\nvisota=200\ndMaterial=3\ndFreza=3\nZazor=0.55\nbottom_in_grooves=true\nSmeshenieDno=5\nauto_joints=true\ncount_mode=1\nKolPoShirine=44\nKolPoVisote=9\njoint_locks=true\nLockInterference=0.2\nroof_cut_type=2\nkerf_auto_remaining=false\nKerfRemaining=1\nKerfToolDiameter=6\nkerf_tool_type=1\nKerfTolerance=0.2\n')
            self.assertTrue(result['ok'],result.get('error'));verify(result)
            wall=result['parts'][0];m=result['round_box'];outer=next(c for c in wall['contours'] if c['closed'] and not c['hole'])
            self.assertEqual(m['seam']['count'],9)
            self.assertAlmostEqual(max(x-wall['origin'][0] for x,y in outer['points']),m['developed_length']-.55,delta=2e-6)

    def test_closed_mortise_clearance_in_built_engine(self):
        from shapely.geometry import Polygon
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            result=self.run_engine(folder,'mode=2\ndMaterial=4\ndFreza=4\nZazor=0.05\n')
            self.assertTrue(result['ok'],result)
            self.assertGreater(result['joint_lock_count'],0)
            holes=[Polygon(c['points']) for p in result['parts']
                   for c in p['contours'] if c.get('hole')]
            self.assertTrue(holes)
            for hole in holes:
                centers=hole.buffer(-2)
                self.assertEqual(centers.geom_type,'Polygon')
                self.assertGreater(centers.area,0)
            result=self.run_engine(folder,'mode=2\ndMaterial=4\ndFreza=4\nZazor=0\n')
            self.assertFalse(result['ok'])
            self.assertIn('4.10',result['error'])


if __name__ == '__main__':
    unittest.main()
