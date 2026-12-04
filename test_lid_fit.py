import unittest
from itertools import product
from shapely import affinity
from shapely.geometry import Polygon,Point
from geometry_worker import _build
from verify_all_modes import verify


def shape(p):
    g=Polygon(next(c['points'] for c in p['contours'] if c['closed'] and not c['hole']),
              [c['points'] for c in p['contours'] if c['hole']])
    return affinity.translate(g,-p['origin'][0],-p['origin'][1]) if 'origin' in p else affinity.translate(g,-g.bounds[0],-g.bounds[1])


class LidFitTests(unittest.TestCase):
    def test_release_lid_keeps_bottom_and_side_seam_fit(self):
        for mode,kind,closed in product((4,7,9,10,11),(0,1),(False,True)):
            o=dict(mode=mode,material_kind=kind,bottom_in_grooves=closed,shirina=200,dlinna=320,visota=140,
                   dMaterial=3,dFreza=3,Zazor=.2,count_mode=1,KolPoVisote=3,KolPoDlinne=3,KolPoShirine=12,roof_cut_type=0)
            old=_build(o);new=_build(o|dict(lid_removable=True));verify(new)
            self.assertLess(shape(next(p for p in old['parts'] if p['role']=='bottom')).symmetric_difference(shape(next(p for p in new['parts'] if p['role']=='bottom'))).area,1e-5)
            self.assertLess(new['joint_lock_count'],old['joint_lock_count'])
            self.assertEqual(next(p for p in new['parts'] if p['role']=='lid')['joint_lock_count'],0)
            self.assertIn('Крышка съёмная',new['fit_note'])
            if mode>=9:
                self.assertEqual(old['round_box']['seam'],new['round_box']['seam'])
                self.assertEqual(old['round_box']['developed_length'],new['round_box']['developed_length'])
                if closed:
                    lid=shape(new['parts'][2]);t=3
                    for contacts in new['round_box']['lock_contacts']:
                        for (x,y),(tx,ty) in contacts:
                            self.assertFalse(lid.covers(Point(x,y)))
                            self.assertFalse(lid.covers(Point(x-.1*tx,y-.1*ty)))

    def test_irrelevant_modes_ignore_lid_flag(self):
        for mode in (0,1,2,3,5,6,8):
            r=_build(dict(mode=mode,material_kind=0,lid_removable=True,dMaterial=3,dFreza=3))
            self.assertFalse(r['options']['lid_removable'])

if __name__=='__main__':unittest.main()
