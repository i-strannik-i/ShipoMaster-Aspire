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
        Zazor=.05,bottom_in_grooves=True,roof_cut_type=2,KerfTolerance=2,count_mode=1,KolPoShirine=48,
        kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1)|extra


class SeamReliefTests(unittest.TestCase):
    def test_closed_first_and_last_recess_full_length_for_all_kerf_tools(self):
        for mode,W,L in ((9,300,300),(10,300,400),(11,300,400)):
            for diameter,tool in ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)):
                with self.subTest(mode=mode,diameter=diameter):
                    r=build(options(mode=mode,shirina=W,dlinna=L,visota=200,
                        KolPoShirine=49,KolPoVisote=11,auto_joints=True,SmeshenieDno=5,
                        LockInterference=.2,KerfToolDiameter=diameter,kerf_tool_type=tool))
                    verify(r);m=r['round_box'];p=r['parts'][0];dx,dy=p['origin']
                    C=m['developed_length'];pitch=C/m['tab_count'];k=m['kerf']
                    lines=[LineString([(x-dx,y-dy) for x,y in c['points']])
                        for c in p['contours'] if not c['closed']]
                    for j in range(1,m['tab_count']):
                        self.assertTrue(any(abs(g.coords[0][0]-j*pitch)<1e-5 and
                            abs(g.length-194)<.001 for g in lines),j)
                    for g in lines:
                        self.assertAlmostEqual(g.coords[0][0]/pitch,round(g.coords[0][0]/pitch),places=5)
                        footprint=g.buffer(diameter/2)
                        self.assertLess(footprint.intersection(box(-100,-100,4,300)).area,1e-6)
                        self.assertLess(footprint.intersection(box(C-m['seam']['depth']-.05-4,-100,C+100,300)).area,1e-6)
                    if mode==9 and diameter==8:
                        self.assertEqual(k['main_cut_count'],46)
                        self.assertEqual(k['seam_cut_count'],2)
                        self.assertAlmostEqual(pitch,18.325889565,places=6)

    def test_open_user_case_first_notch_is_full_length_and_no_stopped_tab_pass(self):
        r=build(options(mode=11,shirina=118.703,dlinna=474.813,visota=40,
            bottom_in_grooves=False,KolPoShirine=59,auto_joints=True,KerfToolDiameter=8))
        verify(r);m=r['round_box'];pitch=m['kerf']['pitch'];p=r['parts'][0];dx,dy=p['origin']
        extra=[c for c in p['contours'] if c.get('seam_relief')]
        self.assertEqual(len(extra),1)
        line=LineString([(x-dx,y-dy) for x,y in extra[0]['points']])
        self.assertAlmostEqual(line.coords[0][0],pitch/2,places=5)
        self.assertAlmostEqual(line.length,33.9,delta=.001)
        self.assertAlmostEqual(line.bounds[1],3.05,delta=.001)
        for c in p['contours']:
            if c['closed']:continue
            x=c['points'][0][0]-dx
            self.assertAlmostEqual(x/pitch-.5,round(x/pitch-.5),places=5)
        self.assertGreater(line.bounds[0]-4,4)

    def test_open_seam_uses_recess_centres_and_full_tool_preserves_root_for_all_tools(self):
        for mode,W,L in ((9,300,300),(10,200,300),(10,300,200),(11,118.703,474.813),(11,474.813,118.703)):
            for diameter,tool in ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)):
                with self.subTest(mode=mode,W=W,L=L,diameter=diameter,tool=tool):
                    r=build(options(mode=mode,shirina=W,dlinna=L,visota=40,bottom_in_grooves=False,
                        KolPoShirine=59,auto_joints=True,KerfToolDiameter=diameter,kerf_tool_type=tool))
                    verify(r);m=r['round_box'];p=r['parts'][0];dx,dy=p['origin'];pitch=m['kerf']['pitch']
                    root=box(-100,-100,m['kerf']['seam_root_width'],140)
                    for c in p['contours']:
                        if c['closed']:continue
                        line=LineString([(x-dx,y-dy) for x,y in c['points']]);x=line.coords[0][0]
                        self.assertAlmostEqual(x/pitch-.5,round(x/pitch-.5),places=5)
                        self.assertAlmostEqual(line.length,33.9,delta=.001)
                        self.assertLess(line.buffer(diameter/2).intersection(root).area,1e-6)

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
            old=build(options(KerfToolDiameter=8))
        new=build(options(KerfToolDiameter=8));verify(new)
        self.assertEqual(new['parts'][1:],old['parts'][1:])
        self.assertEqual([c for c in new['parts'][0]['contours'] if not c.get('seam_relief')],old['parts'][0]['contours'])
        for field in ('developed_length','bands','seam'):
            self.assertEqual(new['round_box'][field],old['round_box'][field])
        extra=[c for c in new['parts'][0]['contours'] if c.get('seam_relief')]
        self.assertEqual(len(extra),2)
        self.assertGreater(min(LineString(c['points']).length for c in extra),80)
        native=LuaRuntime().execute('return '+lua(new))
        self.assertEqual(native.round_box.kerf.seam_cut_count,2)

    def test_full_tool_disc_keeps_seam_roots_and_end_bands(self):
        for mode,W,L in ((9,300,300),(10,200,300),(10,300,200),(11,200,300),(11,300,200)):
            for diameter,tool in ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)):
                with self.subTest(mode=mode,W=W,L=L,diameter=diameter,tool=tool):
                    result=build(options(mode=mode,shirina=W,dlinna=L,visota=200,
                        count_mode=0,KerfToolDiameter=diameter,kerf_tool_type=tool))
                    verify(result);m=result['round_box'];k=m['kerf'];s=m['seam'];C=m['developed_length']
                    end=3+k['root_intrusion']+1
                    root=max(3,3)+1
                    guards=[box(-30,-20,root,220),box(C-(s['depth']+.05+root),-20,C+30,220)]
                    for a,b in m['bands']:
                        guards.extend((box(a-k['root_intrusion'],0,b+k['root_intrusion'],end),box(a-k['root_intrusion'],200-end,b+k['root_intrusion'],200)))
                    protected=unary_union(guards);part=result['parts'][0];dx,dy=part['origin']
                    extra=[c for c in part['contours'] if c.get('seam_relief')]
                    self.assertTrue(all(0<c['points'][0][0]-dx<C for c in extra))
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
