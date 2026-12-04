"""Independent mating-face, removable-divider and material kerf regressions."""
import unittest
import json
import subprocess
from pathlib import Path
from itertools import product
from math import pi
from shapely import affinity
from shapely.geometry import Polygon, Point, LineString, box
from joint_locks import straight_fit_cut, flat_contact_cut
from geometry_worker import _build, normalize
from kerf_bending import plan_kerfs_auto
from cutter_checks import CutterFitError
from verify_all_modes import verify


def shape(part):
    contours=part['contours']
    return Polygon(next(c['points'] for c in contours if c['closed'] and not c['hole']),
                   [c['points'] for c in contours if c['hole']])


class MaterialFitTests(unittest.TestCase):
    def test_flat_bearing_faces_and_real_cutter_sweep(self):
        checked=0
        for kind,t,c,gap,press,closed in product((0,1),(1.5,3,6,9),(2,3,4,6),(.05,.55),(.03,.2),(False,True)):
            if c>t+2*gap-.1:continue
            width=t+2*gap
            with self.subTest(kind=kind,t=t,c=c,gap=gap,press=press,closed=closed):
                cut=straight_fit_cut(0,-gap,width,24+gap,c,gap,press,closed=closed,material_kind=kind)
                self.assertTrue(cut.is_valid);self.assertEqual(cut.geom_type,'Polygon');self.assertFalse(cut.interiors)
                for x in (width/2-t*.20,width/2,width/2+t*.20):
                    line=cut.intersection(LineString([(x,-10),(x,34)]))
                    self.assertAlmostEqual(line.bounds[1],press,delta=.0001)
                    self.assertAlmostEqual(line.bounds[3],24-press,delta=.0001)
                swept=cut.buffer(-c/2,quad_segs=96).buffer(c/2,quad_segs=96)
                self.assertLess(cut.symmetric_difference(swept).area,.02)
                checked+=1
        self.assertEqual(checked,168)

    def test_rotated_contacts_use_physical_direction(self):
        base=box(-1.6,-.1,1.6,20.1)
        contacts=[((0,0),(0,1)),((0,20),(0,-1))]
        original=flat_contact_cut(base,contacts,3,.03,half_width=1.05)
        for angle in (30,75,170,270):
            rotated=affinity.rotate(base,angle,origin=(0,0))
            cs=[]
            for point,direction in contacts:
                p=affinity.rotate(Point(point),angle,origin=(0,0));d=affinity.rotate(Point(direction),angle,origin=(0,0))
                cs.append(((p.x,p.y),(d.x,d.y)))
            cut=flat_contact_cut(rotated,cs,3,.03,half_width=1.05)
            self.assertLess(cut.hausdorff_distance(affinity.rotate(original,angle,origin=(0,0))),.001)

    def test_round_and_both_oval_panels_have_flat_measured_interference(self):
        for mode,closed,kind,(stock,cutter) in product((9,10,11),(False,True),(0,1),((3,3),(6,4))):
            press=.03 if kind==0 else .1
            r=_build(dict(material_kind=kind,mode=mode,shirina=300,dlinna=400,visota=140,
                          dMaterial=stock,dFreza=cutter,Zazor=.2,bottom_in_grooves=closed,SmeshenieDno=5,
                          auto_joints=True,kerf_auto_tolerance=True,roof_cut_type=2,KerfToolDiameter=6,
                          kerf_tool_type=1,kerf_auto_remaining=False,KerfRemaining=1,LockInterference=press))
            verify(r);m=r['round_box'];part=r['parts'][1 if closed else 0]
            g=affinity.translate(shape(part),-part['origin'][0],-part['origin'][1])
            for index in (0,len(m['lock_contacts'])//2,len(m['lock_contacts'])-1):
                for (x,y),(tx,ty) in m['lock_contacts'][index]:
                    for offset in (-stock*.15,0,stock*.15):
                        px,py=x+offset*ty,y-offset*tx
                        self.assertTrue(g.covers(Point(px+tx*press/2,py+ty*press/2)))
                        self.assertFalse(g.covers(Point(px+tx*(press+.01),py+ty*(press+.01))))

    def test_removable_dividers_ignore_force_fit_but_other_joints_keep_it(self):
        for mode,stock,divider in product((1,3),(3,6),(2,4)):
            common=dict(material_kind=0,mode=mode,shirina=200,dlinna=320,visota=140,dMaterial=stock,dFreza=2,
                        Zazor=.2,count_mode=1,KolPoVisote=3,KolPoShirine=3,KolPoDlinne=3,
                        KolPeregorodokPoDline=2,KolPeregorodokPoShirine=1,
                        divider_same=False,TolshinaPeregorodok=divider)
            results=[_build(common|dict(divider_removable=True,LockInterference=p)) for p in (.03,.2)]
            for r in results:verify(r)
            def local(p):
                g=shape(p);return affinity.translate(g,-g.bounds[0],-g.bounds[1])
            for a,b in zip(results[0]['parts'],results[1]['parts']):
                if a['role']=='divider':self.assertLess(local(a).symmetric_difference(local(b)).area,1e-5)
            self.assertGreater(abs(results[0]['parts'][0]['area']-results[1]['parts'][0]['area']),.01)
            fixed=_build(common|dict(divider_removable=False,LockInterference=.2));verify(fixed)
            self.assertGreater(fixed['joint_lock_count'],results[1]['joint_lock_count'])
            self.assertTrue(any(abs(a['area']-b['area'])>.01 for a,b in zip(fixed['parts'],results[1]['parts']) if a['role']=='wall'))

    def test_material_web_minima_and_manual_skin(self):
        for kind,t,mode in product((0,1),(3,6,9),(5,6,8,9,10,11)):
            web=max(1,t*(.5 if kind==0 else .35))
            opts=normalize(dict(material_kind=kind,mode=mode,dMaterial=t,roof_cut_type=2,
                           KerfMinWeb=.1,ProrMezduLin=.1,kerf_auto_remaining=False,KerfRemaining=1))
            if mode in (5,6):self.assertEqual(opts['ProrMezduLin'],opts['dFreza']+web)
            else:self.assertEqual(opts['KerfMinWeb'],web)
            if mode in (5,6):self.assertGreaterEqual(opts['ProrMezduParal'],opts['dFreza']+web)
            self.assertEqual(opts['KerfRemaining'],1)
        for kind in (0,1):
            o=normalize(dict(material_kind=kind,mode=11,dMaterial=6,roof_cut_type=1,ProrMezduLin=.1,KerfMinWeb=.1))
            self.assertEqual(o['ProrMezduLin'],o['dFreza']+o['KerfMinWeb'])

    def test_roof_auto_grid_ignores_hidden_manual_tolerance(self):
        for kind,mount in product((0,1),(0,1)):
            r=_build(dict(material_kind=kind,mode=8,shirina=200,dlinna=320,dMaterial=3,dFreza=3,
                          roof_mount=mount,roof_cut_type=2,kerf_auto_tolerance=True,KerfTolerance='stale',
                          KerfMinWeb=.1,kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1,
                          count_mode=1,KolPoShirine=3,KolPoDlinne=3,KolPoVisote=3))
            verify(r);plan=r['roof']['kerf']
            self.assertEqual(plan['remaining'],1);self.assertEqual(plan['depth'],2)
            self.assertGreaterEqual(plan['rib'],max(1,3*(.5 if kind==0 else .35))-1e-6)
        for t,c,shape_kind in product((3,6,9),(2,3,4,6,8,10),(0,1)):
            plan=plan_kerfs_auto(150,pi,t,c,1,max(1,t*.5),.5,shape_kind)
            self.assertGreaterEqual(plan['rib'],max(1,t*.5)-1e-6)
            self.assertLessEqual(plan['count'],1000)
            if not shape_kind:self.assertLessEqual(plan['closure'],c+1e-6)

    def test_invalid_user_toggle_rejected(self):
        with self.assertRaises(ValueError):normalize(dict(divider_removable='maybe'))
        with self.assertRaises(CutterFitError):straight_fit_cut(0,0,3.1,3.2,3,.05,.5)

    def test_removable_checkbox_is_saved_and_restored_natively(self):
        from test_project_settings import ProjectSettingsTests
        runtime=ProjectSettingsTests().runtime(3)
        runtime.execute("saved={};old_registry=Registry;function Registry(...) local r=old_registry(...);r.SetBool=function(self,k,v) saved[k]=v end;r.GetBool=function(self,k,d) if saved[k]~=nil then return saved[k] end;return d end;return r end")
        g=runtime.globals();g.main('unused');self.assertFalse(g.checks.divider_removable)
        g.checks.divider_removable=True;g.OnLuaButton_SaveSettings(g.dialog)
        self.assertTrue(g.saved.divider_removable)
        g.main('unused');self.assertTrue(g.checks.divider_removable)

    def test_auto_roof_preview_matches_engine(self):
        rows=[[150,pi,t,c,1,max(1,t*.5),.5,kind] for t,c,kind in product((3,6,9),(2,6,10),(0,1))]
        source=Path('preview.js').read_text(encoding='utf-8')
        source=source[source.index('function calculateBlindKerf('):source.index('function blindKerfDiagram(')]
        script=source+'\nconsole.log(JSON.stringify('+json.dumps(rows)+'.map(function(a){return calculateBlindKerfAuto.apply(null,a);})));'
        output=subprocess.run(['node','-e',script],capture_output=True,text=True,check=True)
        for args,preview in zip(rows,json.loads(output.stdout)):
            plan=plan_kerfs_auto(*args)
            self.assertEqual(preview['count'],plan['count'])
            for key in ('depth','remaining','pitch','rib','developed_length'):
                self.assertAlmostEqual(preview[key],plan[key],places=7)


if __name__=='__main__':unittest.main()
