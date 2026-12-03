import unittest
from itertools import product
from math import sqrt
from shapely.geometry import box,Point
from round_box import puzzle_seam,seam_joint_plan,seam_dimensions
from cutter_checks import check_profile_access
from geometry_worker import _build,normalize
from verify_all_modes import verify
import test_project_settings as ps
class MaterialProfileTests(unittest.TestCase):
 def test_material_input_and_native_persistence(self):
  for v in (2,-2,'bad'):
   with self.assertRaises(ValueError):normalize(dict(material_kind=v))
  l=ps.ProjectSettingsTests().runtime(3);l.globals().main('unused');g=l.globals()
  self.assertEqual(g.fields.SeamInterference,'0.03');self.assertEqual(g.fields.LockInterference,'0.03')
  l.execute("persisted={};old_registry=Registry;function Registry(...) local r=old_registry(...);r.SetString=function(self,k,v) persisted[k]=v end;return r end")
  g.lists.MaterialProfile='Фанера';g.fields.SeamInterference='0.1';g.OnLuaButton_SaveSettings(g.dialog)
  self.assertEqual(g.persisted.material_kind,'1')
 def test_native_existing_manual_values_survive_restart(self):
  l=ps.ProjectSettingsTests().runtime(3)
  l.execute("""old_registry=Registry;function Registry(...) local r=old_registry(...);local get=r.GetString;r.GetString=function(self,key,default) if key=='material_kind' then return '0' elseif key=='LockInterference' then return '0.12' elseif key=='SeamInterference' then return '0.07' end;return get(self,key,default) end;return r end""")
  l.globals().main('unused');g=l.globals()
  self.assertEqual(g.fields.LockInterference,'0.12');self.assertEqual(g.fields.SeamInterference,'0.07')
 def test_flat_fit_and_clear_corners_for_both_materials(self):
  for kind,t,c,p in product((0,1),(1.5,3,6,9),(2,3,6),(.03,.2,.5)):
   with self.subTest(kind=kind,t=t,c=c,p=p):
    dims=seam_dimensions(t,c,.55,kind,p);plan=seam_joint_plan(400,t,t,c,.55,material_kind=kind,interference=p)
    wall,m=puzzle_seam(box(0,t,2000,400-t),2000,plan['low'],plan['high'],t,c,.55,count=plan['count'],interference=p,material_kind=kind)
    self.assertTrue(wall.is_valid);self.assertEqual(wall.geom_type,'Polygon');check_profile_access(wall,c,'Стык')
    y=m['centres'][0];x=2000-dims['depth']+dims['head_depth']/2
    for sign in (-1,1):
     point=Point(x,y+sign*dims['head']/2);self.assertTrue(wall.covers(point));self.assertAlmostEqual(wall.boundary.distance(point),p,delta=.003)
     r=dims['head_radius'];corner=Point(2000-dims['depth']+r-r/sqrt(2),y+sign*(dims['head']/2-r+r/sqrt(2)))
     self.assertFalse(wall.covers(corner),'Rounded corner must not wedge')
    self.assertFalse(wall.covers(Point(2000-dims['depth'],y)))
 def test_complete_shapes_and_both_end_rows(self):
  for kind in (0,1):
   for mode in (9,10,11):
    r=_build(dict(material_kind=kind,mode=mode,shirina=300,dlinna=400,visota=200,dMaterial=3,dFreza=3,Zazor=.55,bottom_in_grooves=True,SmeshenieDno=5,auto_joints=True,kerf_auto_tolerance=True,roof_cut_type=2,kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1,SeamInterference=.03 if kind==0 else .1))
    verify(r);m=r['round_box'];part=r['parts'][0];C=m['developed_length'];pitch=C/m['tab_count'];xs=[c['points'][0][0]-part['origin'][0] for c in part['contours'] if not c['closed']]
    self.assertEqual(m['seam']['material_kind'],kind);self.assertEqual(m['seam']['fit'],'straight_flank_interference')
    for x in (pitch,C-pitch):self.assertLess(min(abs(pos-x) for pos in xs),2e-6)
 def test_pc_profile_has_wider_shorter_neck_and_fewer_heads(self):
  old=seam_dimensions(3,3,.55);new=seam_dimensions(3,3,.55,0,.03)
  self.assertGreater(new['neck'],old['neck']);self.assertLess(new['depth']-new['head_depth'],old['depth']-old['head_depth']);self.assertGreater(new['radius'],old['radius'])
  pc=seam_joint_plan(200,3,3,3,.55,material_kind=0,interference=.03);ply=seam_joint_plan(200,3,3,3,.55,material_kind=1,interference=.1)
  self.assertLess(pc['count'],ply['count'])
if __name__=='__main__':unittest.main()
