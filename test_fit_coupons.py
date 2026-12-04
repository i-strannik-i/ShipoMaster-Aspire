import unittest
from itertools import product
from geometry_worker import build,lua
from verify_all_modes import verify
from layout_info import add_info
from fit_coupons import presets


def options(mode=9):
    return dict(task='fit_coupons',mode=mode,material_kind=0,shirina=200,dlinna=320,visota=140,dMaterial=3,dFreza=3,
        Zazor=.2,count_mode=1,KolPoVisote=3,KolPoDlinne=3,KolPoShirine=12,roof_cut_type=2,
        kerf_auto_tolerance=True,auto_joints=True,KerfToolDiameter=6,kerf_tool_type=1,
        kerf_auto_remaining=False,KerfRemaining=1)


class CouponTests(unittest.TestCase):
    def test_all_modes_and_materials_have_valid_identified_trials(self):
        for mode,kind in product(range(12),(0,1)):
            with self.subTest(mode=mode,kind=kind):
                r=build(options(mode)|dict(material_kind=kind));verify(r);add_info(r)
                self.assertEqual(len(r['coupon']['presets']),3)
                self.assertEqual(r['coupon']['has_fit'],mode!=6)
                self.assertEqual(r['coupon']['has_seam'],mode>=9)
                self.assertTrue(all(c['bundle_id']==r['passport']['bundle_id'] for c in r['info']['labels']))
                if r['coupon']['has_bend']:
                    paths=[c for p in r['parts'] if p['role']=='coupon_bend' for c in p['contours'] if not c['closed']]
                    self.assertGreaterEqual(len(paths),2)
                    if mode>=8:
                        for c in paths:self.assertEqual(c['depth'],2);self.assertEqual(c['remaining'],1);self.assertEqual(c['cutter'],6)

    def test_near_limits_presets_remain_distinct(self):
        for value in (.000001,.001,.01,.49,.5):
            p=presets(dict(material_kind=0,LockInterference=value,SeamInterference=value))
            self.assertEqual(len(set(x['fit'] for x in p)),3)
            self.assertIn(value,[x['fit'] for x in p])
            self.assertTrue(all(0<x['fit']<=.5 for x in p))

    def native(self,result,right_origin=False):
        from test_project_settings import ProjectSettingsTests
        l=ProjectSettingsTests().resize_runtime(5000,5000)
        l.execute("saved={};function Registry(name) return {GetString=function(self,k,d) return saved[name..':'..k] or d end,SetString=function(self,k,v) saved[name..':'..k]=v end,SetInt=function() end,SetBool=function() end} end")
        if right_origin:l.execute('old_job=VectricJob;function VectricJob() local j=old_job();j.MinX=-sheet_width;j.MinY=-sheet_height;return j end')
        l.execute('engine_result='+lua(add_info(result)))
        return l

    def test_native_mouse_only_append_and_independent_variant_application(self):
        for right in (False,True):
            r=build(options());l=self.native(r,right);g=l.globals();oldx=g.existing.x
            g.fields.MouseActionTicket='FitCoupons';g.OnLuaButton_MouseRun(g.dialog)
            self.assertGreater(g.added,0);self.assertEqual(g.existing.x,oldx)
            self.assertGreater(g.sheet_width,5000)
            g.lists.CouponFitChoice='Вариант 1';g.lists.CouponSeamChoice='Вариант 3'
            g.OnLuaButton_ApplyCouponFit(g.dialog)
            self.assertEqual(float(g.fields.LockInterference),r['coupon']['presets'][0]['fit'])
            self.assertEqual(float(g.fields.SeamInterference),r['coupon']['presets'][2]['seam'])
            g.stock=6;before=g.fields.LockInterference;g.OnLuaButton_ApplyCouponFit(g.dialog)
            self.assertEqual(g.fields.LockInterference,before);self.assertIn('изменились',g.last_message)

    def test_native_bad_second_choice_does_not_partly_apply_first(self):
        l=self.native(build(options()));g=l.globals();g.OnLuaButton_FitCoupons(g.dialog)
        before=g.fields.LockInterference
        g.lists.CouponFitChoice='Вариант 1';g.lists.CouponSeamChoice='bad'
        g.OnLuaButton_ApplyCouponFit(g.dialog)
        self.assertEqual(g.fields.LockInterference,before)

if __name__=='__main__':unittest.main()
