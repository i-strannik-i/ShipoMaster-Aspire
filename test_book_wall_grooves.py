import unittest
from itertools import combinations
from shapely import affinity
from shapely.geometry import Polygon, LineString
from geometry_worker import build


def shape(part):
    outer=next(c for c in part['contours'] if c['closed'] and not c['hole'])
    return Polygon(outer['points'],[c['points'] for c in part['contours'] if c['closed'] and c['hole']])


def local(g):
    return affinity.translate(g,-g.bounds[0],-g.bounds[1])


class BookWallGrooveTests(unittest.TestCase):
    def test_closed_slots_matching_walls_and_full_width_bend(self):
        for locks in (False,True):
            for count_mode in (0,1):
                for cutter in (2,4,6):
                    options=dict(mode=5,dFreza=cutter,joint_locks=locks,count_mode=count_mode,ProrMezduParal=8)
                    old=build(options);new=build(options|dict(walls_in_grooves=True,WallBridge=8))
                    for a,b in zip(old['parts'],new['parts']):
                        ga,gb=shape(a),shape(b)
                        self.assertTrue(gb.is_valid)
                        if a['role']=='wall':
                            self.assertLess(local(ga).symmetric_difference(local(gb)).area,.01)
                        else:
                            self.assertGreaterEqual(len(gb.interiors),len(ga.interiors))
                            # Align using retained closed mortises, then confirm all
                            # original mating regions inside the old extent remain.
                            oldholes=sorted([Polygon(r) for r in ga.interiors],key=lambda g:g.centroid.x)
                            newholes=sorted([Polygon(r) for r in gb.interiors],key=lambda g:g.centroid.x)
                            anchor=oldholes[0]
                            match=min(newholes,key=lambda g:ga.difference(affinity.translate(gb,anchor.centroid.x-g.centroid.x,anchor.centroid.y-g.centroid.y)).area)
                            aligned=affinity.translate(gb,anchor.centroid.x-match.centroid.x,anchor.centroid.y-match.centroid.y)
                            self.assertLess(ga.difference(aligned).area,.01)
                            for ring in aligned.interiors:
                                self.assertGreater(aligned.exterior.distance(ring),7.99)
                            strokes=[LineString(c['points']) for c in b['contours'] if not c['closed']]
                            self.assertTrue(strokes)
                            ymin,ymax=gb.bounds[1],gb.bounds[3]
                            self.assertTrue(any(s.bounds[1]<ymin+.02 for s in strokes))
                            self.assertTrue(any(s.bounds[3]>ymax-.02 for s in strokes))
                    for a,b in combinations(new['parts'],2):
                        self.assertLess(shape(a).intersection(shape(b)).area,1e-6)

    def test_independent_option_for_all_box_modes(self):
        for mode in range(9):
            a=build(dict(mode=mode));b=build(dict(mode=mode,walls_in_grooves=True))
            self.assertEqual(len(a['parts']),len(b['parts']))
            if mode==6:self.assertEqual(a['parts'],b['parts']);continue
            self.assertNotEqual(a['parts'],b['parts'])
            for part in b['parts']:
                self.assertTrue(shape(part).is_valid)
            for p,q in combinations(b['parts'],2):
                self.assertLess(shape(p).intersection(shape(q)).area,1e-6)

    def test_zero_original_cover_allowance_closes_open_slots(self):
        for locks in (False,True):
            old=build(dict(mode=5,SmeshenieKr=0,joint_locks=locks))
            new=build(dict(mode=5,SmeshenieKr=0,joint_locks=locks,walls_in_grooves=True))
            a=shape(next(p for p in old['parts'] if p['role']=='bottom'))
            b=shape(next(p for p in new['parts'] if p['role']=='bottom'))
            self.assertGreater(len(b.interiors),len(a.interiors))
            for hole in b.interiors:self.assertGreater(b.exterior.distance(hole),7.99)

    def test_insufficient_bridge_rejected(self):
        with self.assertRaisesRegex(ValueError,'Перемычка стенок'):
            build(dict(mode=5,walls_in_grooves=True,WallBridge=1,dFreza=4))


if __name__=='__main__':unittest.main()
