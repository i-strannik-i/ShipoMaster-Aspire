import unittest
from math import pi,cos,sin,atan2
from itertools import combinations
from shapely.geometry import Point,LineString,Polygon
from shapely import affinity
from shapely.geometry.polygon import orient
from round_box import outline_for_mode,curve_frame,neutral_curve,BendPath
from verify_all_modes import verify
from geometry_worker import build,machining_instructions
from test_book_wall_grooves import shape
from box_assembly import build_box_assembly


class RoundBoxTests(unittest.TestCase):
    def test_blind_cutter_disc_avoids_tabs_roots_and_centres_each_recess(self):
        from shapely.geometry import box
        from shapely.ops import unary_union
        for mode,W,L in ((9,200,200),(9,300,300),(10,200,300),(10,300,200),(11,200,300),(11,300,200)):
            for diameter,tool_type in ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)):
                with self.subTest(mode=mode,W=W,L=L,diameter=diameter,tool_type=tool_type):
                    result=build(dict(mode=mode,shirina=W,dlinna=L,visota=50,dMaterial=3,dFreza=3,
                        Zazor=.05,bottom_in_grooves=True,roof_cut_type=2,KerfTolerance=2,kerf_auto_remaining=False,
                        KerfRemaining=1,KerfToolDiameter=diameter,kerf_tool_type=tool_type))
                    verify(result);part=result['parts'][0];m=result['round_box'];k=m['kerf'];bt=3
                    cuts=[LineString([(x-part['origin'][0],y-part['origin'][1]) for x,y in c['points']])
                          for c in part['contours'] if not c['closed']]
                    roots=unary_union([g for a,b in m['bands'] for g in
                        (box(a,0,b,bt+k['root_intrusion']+1),box(a,50-bt-k['root_intrusion']-1,b,50))])
                    for line in cuts:
                        # Use the full selected diameter, including Ball Nose,
                        # rather than a centreline or only its surface opening.
                        self.assertLess(line.buffer(diameter/2).intersection(roots).area,1e-6)
                    pitch=m['developed_length']/m['tab_count']
                    for j in range(1,m['tab_count']):
                        x=j*pitch
                        if k['cut_zone_start']+diameter/2+.05<x<k['cut_zone_end']-diameter/2-.05:
                            self.assertTrue(any(abs(line.coords[0][0]-x)<1e-5 and line.length>=44-1e-5 for line in cuts))
                    self.assertAlmostEqual(k['facet_error'],k['neutral_radius']*(1-cos(k['pitch']/k['neutral_radius']/2)))

    def test_remaining_controls_the_neutral_path_and_blind_depth(self):
        for mode,W,L in ((9,300,300),(10,200,300),(11,300,200)):
            lengths=[]
            for remaining in (.45,1,2.4):
                result=build(dict(mode=mode,shirina=W,dlinna=L,visota=200,dMaterial=3,dFreza=3,
                                  bottom_in_grooves=True,roof_cut_type=2,KerfTolerance=2,kerf_auto_remaining=False,KerfRemaining=remaining))
                verify(result);m=result['round_box'];k=m['kerf'];lengths.append(m['developed_length'])
                self.assertAlmostEqual(k['remaining'],remaining)
                self.assertAlmostEqual(k['depth'],3-remaining)
                self.assertLessEqual(k['closure'],3+1e-6)
                self.assertAlmostEqual(k['facet_error'],k['neutral_radius']*(1-cos(k['pitch']/k['neutral_radius']/2)))
                strokes=[c for c in result['parts'][0]['contours'] if not c['closed']]
                self.assertTrue(any(abs(max(y for x,y in c['points'])-min(y for x,y in c['points'])-194)<.001 for c in strokes))
            self.assertGreater(lengths[0],lengths[1]);self.assertGreater(lengths[1],lengths[2])

    def test_300_mm_panel_actual_slot_radius_matches_piecewise_neutral_path(self):
        result=build(dict(mode=9,shirina=300,visota=200,dMaterial=3,dFreza=3,
                          bottom_in_grooves=True,roof_cut_type=2,KerfTolerance=2,count_mode=1,KolPoShirine=49,joint_locks=False,
                          kerf_auto_remaining=False,KerfRemaining=1))
        panel=result['parts'][1];m=result['round_box']
        g=affinity.translate(shape(panel),-panel['origin'][0],-panel['origin'][1])
        hole=Polygon(g.interiors[10]);phi=atan2(hole.centroid.y,hole.centroid.x)
        section=hole.intersection(LineString([(0,0),(160*cos(phi),160*sin(phi))]))
        radii=[(x*x+y*y)**.5 for x,y in section.coords]
        slot_mid_radius=(min(radii)+max(radii))/2
        skin_radius=slot_mid_radius+(3-1)/2
        land=m['neutral_transition_land']
        expected=2*land+(2*pi-2*land/slot_mid_radius)*skin_radius
        self.assertAlmostEqual(slot_mid_radius,138.8,places=3)
        self.assertAlmostEqual(m['developed_length'],expected,places=3)
        self.assertAlmostEqual(m['developed_length'],878.1674039264,places=6)
        self.assertAlmostEqual(m['kerf']['remaining'],1)
        self.assertAlmostEqual(m['kerf']['depth'],2)

    def path(self,result):
        o=result['options'];m=result['round_box'];outer=outline_for_mode(o['mode'],o['shirina'],o['dlinna']).buffer(-m['wall_edge_inset'])
        return BendPath(o['mode'],outer,o['shirina'],o['dlinna'],o['shirina']/2-m['wall_edge_inset'],
                        (1-o['BendFactor'])*o['dMaterial'],m['neutral_offset']-m['wall_edge_inset'],m['neutral_transition_land'])

    def test_both_oval_shapes_and_mating_stations(self):
        for mode in (10,11):
            for W,L in ((200,300),(300,200)):
                for pattern in (0,1,2):
                    with self.subTest(mode=mode,W=W,L=L,pattern=pattern):
                        r=build(dict(mode=mode,shirina=W,dlinna=L,visota=120,roof_cut_type=pattern,KerfTolerance=2,bottom_in_grooves=True,joint_locks=False))
                        verify(r);m=r['round_box'];wall,bottom,lid=r['parts']
                        outer=outline_for_mode(mode,W,L)
                        path=self.path(r)
                        self.assertAlmostEqual(path.length,m['developed_length'],places=3)
                        disk=affinity.translate(shape(bottom),-bottom['origin'][0],-bottom['origin'][1])
                        self.assertTrue(outer.buffer(.01).covers(disk))
                        self.assertEqual(len(shape(wall).interiors),0)
                        self.assertEqual(len(disk.interiors),m['tab_count'])
                        self.assertLess(disk.exterior.hausdorff_distance(outer.exterior),1e-5)
                        for ring in disk.interiors:
                            self.assertGreaterEqual(disk.exterior.distance(ring),m['outer_bridge']-1e-5)
                        for a,b in m['bands']:
                            for fraction in (.01,.25,.5,.75,.99):
                                station=a+(b-a)*fraction
                                p,tangent,n,offset=path.frame(station)
                                for depth in (.01,.5,.99):
                                    radial=offset-r['options']['dMaterial']*depth
                                    contact=Point(p[0]+radial*n[0],p[1]+radial*n[1])
                                    self.assertTrue(any(Polygon(ring).covers(contact) for ring in disk.interiors))
                                flat=affinity.translate(shape(wall),-wall['origin'][0],-wall['origin'][1])
                                for z in (r['options']['DMaterialDna']/2,120-r['options']['DMaterialDna']/2):
                                    self.assertTrue(flat.contains(Point(station,z)))
                        self.assertAlmostEqual(bottom['area'],lid['area'])
                        self.assertEqual(r['options']['dlinna'],L)
                        self.assertTrue(build_box_assembly(r)['info']['assembly'])

    def test_stadium_and_ellipse_are_distinct_and_use_both_dimensions(self):
        a=build(dict(mode=10,shirina=200,dlinna=300))
        b=build(dict(mode=11,shirina=200,dlinna=300))
        self.assertNotAlmostEqual(a['parts'][1]['area'],b['parts'][1]['area'])
        c=build(dict(mode=10,shirina=200,dlinna=400))
        self.assertGreater(c['round_box']['developed_length'],a['round_box']['developed_length'])

    def test_three_parts_and_matching_angular_joints(self):
        for pattern in (0,1,2):
            for grooves in (False,True):
                r=build(dict(mode=9,shirina=200,visota=120,roof_cut_type=pattern,KerfTolerance=2,bottom_in_grooves=grooves))
                m=r['round_box'];o=r['options'];wall,bottom,lid=r['parts']
                self.assertEqual([p['role'] for p in r['parts']],['wall','bottom','lid'])
                self.assertAlmostEqual(m['developed_length'],self.path(r).length)
                self.assertAlmostEqual(bottom['area'],lid['area'])
                for p in r['parts']:self.assertTrue(shape(p).is_valid)
                for a,b in combinations(r['parts'],2):self.assertLess(shape(a).intersection(shape(b)).area,1e-6)
                wg=shape(wall);disk=shape(bottom);xmin,ymin,_,_=disk.bounds
                # Layout preserves the disk centre at translated (0,0).
                # Its opposite symmetry is exact for the chosen even tab count.
                cx,cy=bottom['origin']
                self.assertEqual(len(wg.interiors),0)
                self.assertEqual(len(disk.interiors),m['tab_count'] if grooves else 0)
                for a,b in m['bands']:
                    point,_,_,_=self.path(r).frame((a+b)/2);phi=atan2(point[1],point[0])
                    self.assertEqual(disk.buffer(.001).covers(Point(cx+(m['inner_radius']+o['dMaterial']/2)*cos(phi),cy+(m['inner_radius']+o['dMaterial']/2)*sin(phi))),not grooves)
                    for z in m['levels']:
                        self.assertEqual(wg.contains(Point(wall['origin'][0]+(a+b)/2,wall['origin'][1]+z+o['DMaterialDna']/2)),grooves)
                if grooves:
                    for ring in disk.interiors:self.assertGreaterEqual(disk.exterior.distance(ring),m['outer_bridge']-1e-5)
                    for c in wall['contours']:
                        if not c['closed']:
                            self.assertTrue(all(0<=y-wall['origin'][1]<=o['visota'] for x,y in c['points']))
                strokes=[c for c in wall['contours'] if not c['closed']]
                self.assertEqual(bool(strokes),pattern!=0)
                if pattern==2:
                    self.assertTrue(all(c['operation']=='blind_kerf' and c['depth']<o['dMaterial'] for c in strokes))
                    self.assertIn('Глубина',machining_instructions(r))

    def test_saved_wall_checkbox_does_not_change_curved_wall_joints(self):
        for mode in (9,10,11):
            for grooves in (False,True):
                options=dict(mode=mode,shirina=200,dlinna=300,bottom_in_grooves=grooves)
                expected=build(dict(options,walls_in_grooves=False))
                actual=build(dict(options,walls_in_grooves=True,WallBridge=30))
                self.assertEqual(actual['round_box']['inset'],expected['round_box']['inset'])
                self.assertEqual(actual['parts'],expected['parts'])

    def test_count_and_thickness_controls(self):
        options=dict(mode=9,shirina=300,dMaterial=6,bottom_same=False,DMaterialDna=9,count_mode=1,KolPoShirine=8)
        r=build(options|dict(KolPoVisote=2))
        self.assertEqual(r['round_box']['tab_count'],8)
        self.assertEqual(r['round_box']['seam']['count'],2)
        with self.assertRaisesRegex(ValueError,'не более 2'):
            build(options|dict(KolPoVisote=3))
        self.assertEqual([p['thickness'] for p in r['parts']],[6,9,9])
        self.assertAlmostEqual(r['round_box']['neutral_radius'],147)

    def test_three_mm_wall_and_cutter_with_49_tabs(self):
        r=build(dict(mode=9,shirina=300,visota=100,dMaterial=3,dFreza=3,bottom_in_grooves=True,count_mode=1,KolPoShirine=49))
        verify(r)
        self.assertEqual([len(shape(p).interiors) for p in r['parts']],[0,49,49])
        part=r['parts'][0]
        wall=affinity.translate(shape(part),-part['origin'][0],-part['origin'][1])
        from shapely.geometry import box
        # Relief penetration is ~0.454 mm including cutter-centre clearance,
        # rather than the former 2.56066 mm gouge into the root.
        for a,b in r['round_box']['bands']:
            self.assertTrue(wall.buffer(1e-5).covers(box(a-2,3.47,b+2,5.6)))
            self.assertTrue(wall.buffer(1e-5).covers(box(a-2,94.4,b+2,96.53)))

    def test_mechanical_seam_fits_and_blocks_pull_apart(self):
        from shapely.geometry import box
        for mode,W,L in ((9,300,300),(10,200,300),(11,200,300),(11,300,200)):
            r=build(dict(mode=mode,shirina=W,dlinna=L,visota=100,dMaterial=3,dFreza=3,bottom_in_grooves=True))
            verify(r);meta=r['round_box'];seam=meta['seam'];part=r['parts'][0]
            wall=affinity.translate(shape(part),-part['origin'][0],-part['origin'][1])
            C=meta['developed_length']
            tongues=wall.intersection(box(-seam['depth']-1,0,-.00001,100))
            self.assertEqual(len(tongues.geoms),seam['count'])
            self.assertGreaterEqual(seam['depth'],9)
            self.assertGreaterEqual(seam['neck'],6)
            self.assertEqual(seam['count'],5)
            machined=wall.buffer(1.5,quad_segs=64).buffer(-1.5,quad_segs=64)
            for y in seam['centres']:
                head_region=box(-seam['depth']-2,y-seam['head']/2-2,2,y+seam['head']/2+2)
                self.assertLess(machined.difference(wall).intersection(head_region).area,.01)
            seated=affinity.translate(tongues,C,0)
            # Enabled press locks intentionally contact both head flanks.
            overlap=seated.intersection(wall)
            self.assertEqual(len(overlap.geoms),2*seam['count'])
            self.assertEqual(seam['lock_interference'],r['options']['LockInterference'])
            # Pulling the ends apart circumferentially hits the shoulders.
            for tongue in tongues.geoms:
                pulled=affinity.translate(tongue,C+1,0)
                self.assertGreater(pulled.intersection(wall).area,.1)
            # Cutter envelopes never enter the solid seam reinforcement lands.
            for contour in part['contours']:
                if not contour['closed']:
                    cut=LineString([(x-part['origin'][0],y-part['origin'][1]) for x,y in contour['points']]).buffer(1.5)
                    self.assertGreaterEqual(cut.bounds[0],seam['land']-1e-5)
                    self.assertLessEqual(cut.bounds[2],C-seam['land']+1e-5)
            if mode==11:
                curve=neutral_curve(mode,outline_for_mode(mode,W,L).buffer(-meta['neutral_offset']),W,L)
                a=curve.interpolate(1);b=curve.interpolate(curve.length-1)
                if L>W:self.assertAlmostEqual(a.x,b.x,places=5)
                else:self.assertAlmostEqual(a.y,b.y,places=5)
                self.assertTrue(seam['on_straight'])

    def test_invalid_dimensions(self):
        for options in (dict(shirina=20),dict(visota=20),dict(count_mode=1,KolPoShirine=1),dict(BendFactor=2)):
            with self.assertRaises(ValueError):build(dict(mode=9,**options))

    def test_round_assembly(self):
        r=build(dict(mode=9));a=build_box_assembly(r)
        self.assertTrue(a['info']['assembly'])
        self.assertEqual(len(a['info']['source_parts']),3)
        self.assertTrue(any('КРУГЛАЯ' in t for t in a['info']['texts']))


if __name__=='__main__':unittest.main()
