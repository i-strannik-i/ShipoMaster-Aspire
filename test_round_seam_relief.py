"""Stopped seam passes preserve mating geometry and full cutter clearance."""
import unittest
from unittest.mock import patch
from shapely.geometry import LineString, box
from shapely.ops import unary_union
from geometry_worker import build, lua
from verify_all_modes import verify
from lupa.lua51 import LuaRuntime
from round_box import seam_relief_paths


def options(**extra):
    return dict(mode=9,shirina=300,dlinna=300,visota=100,dMaterial=3,dFreza=3,
        Zazor=.05,bottom_in_grooves=True,roof_cut_type=2,count_mode=1,KolPoShirine=48,
        kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1)|extra


class SeamReliefTests(unittest.TestCase):
    def test_no_intermediate_stopped_passes_under_panel_tabs(self):
        for mode,W,L in ((9,300,300),(10,200,300),(10,300,200),(11,200,300),(11,300,200)):
            for closed in (True,False):
                with self.subTest(mode=mode,closed=closed):
                    result=build(options(mode=mode,shirina=W,dlinna=L,bottom_in_grooves=closed))
                    verify(result);m=result['round_box'];part=result['parts'][0];dx,dy=part['origin']
                    pitch=m['developed_length']/m['tab_count'];phase=0 if closed else pitch/2
                    main=[c for c in part['contours'] if not c['closed'] and not c.get('seam_relief')]
                    self.assertGreater(len(main),0)
                    for c in main:
                        x=c['points'][0][0]-dx
                        self.assertAlmostEqual((x-phase)/pitch,round((x-phase)/pitch),places=7)
                        self.assertAlmostEqual(LineString(c['points']).length,100-2*(3+(0 if closed else .05)),delta=.001)
                    self.assertAlmostEqual(m['kerf']['pitch'],pitch)

    def test_existing_fit_and_all_original_vectors_unchanged(self):
        with patch('round_box.seam_relief_paths',return_value=[]):
            old=build(options())
        new=build(options());verify(new)
        self.assertEqual(new['parts'][1:],old['parts'][1:])
        self.assertEqual([c for c in new['parts'][0]['contours'] if not c.get('seam_relief')],old['parts'][0]['contours'])
        for field in ('developed_length','bands','seam'):
            self.assertEqual(new['round_box'][field],old['round_box'][field])
        extra=[c for c in new['parts'][0]['contours'] if c.get('seam_relief')]
        self.assertEqual(len(extra),1)
        self.assertGreater(min(LineString(c['points']).length for c in extra),80)
        native=LuaRuntime().execute('return '+lua(new))
        self.assertEqual(native.round_box.kerf.seam_cut_count,1)

    def test_full_tool_disc_keeps_seam_roots_and_end_bands(self):
        for mode,W,L in ((9,300,300),(10,200,300),(10,300,200),(11,200,300),(11,300,200)):
            for diameter,tool in ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)):
                with self.subTest(mode=mode,W=W,L=L,diameter=diameter,tool=tool):
                    result=build(options(mode=mode,shirina=W,dlinna=L,visota=200,
                        count_mode=0,KerfToolDiameter=diameter,kerf_tool_type=tool))
                    verify(result);m=result['round_box'];k=m['kerf'];s=m['seam'];C=m['developed_length']
                    end=3+k['root_intrusion']+1
                    guards=[box(-30,-20,C+30,end),box(-30,200-end,C+30,220)]
                    guards.extend((box(-30,-20,s['land']-s['depth'],220),box(C-s['land'],-20,C+30,220)))
                    protected=unary_union(guards);part=result['parts'][0];dx,dy=part['origin']
                    extra=[c for c in part['contours'] if c.get('seam_relief')]
                    self.assertTrue(all(c['points'][0][0]-dx<C/2 for c in extra))
                    self.assertEqual(k['count'],k['main_cut_count']+len(extra))
                    for c in extra:
                        line=LineString([(x-dx,y-dy) for x,y in c['points']])
                        self.assertLess(line.buffer(diameter/2).intersection(protected).area,1e-6)
                        self.assertGreaterEqual(line.length,.5)
                        self.assertEqual(c['depth'],2);self.assertEqual(c['remaining'],1)
                        self.assertEqual(c['cutter'],diameter);self.assertEqual(c['layer'],k['layer'])

    def test_no_extra_cut_when_no_safe_room_or_not_blind(self):
        self.assertEqual(seam_relief_paths(box(0,0,100,50),[3],100,50,5,
            dict(depth=9.1,land=15.1),6,3,box(0,0,100,5)),[])
        for pattern in (0,1):
            result=build(options(roof_cut_type=pattern))
            self.assertFalse(any(c.get('seam_relief') for c in result['parts'][0]['contours']))


if __name__=='__main__':unittest.main()
