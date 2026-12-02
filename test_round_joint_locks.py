"""Physical press-rib contacts, cutter access, and preservation of proven fit."""
import unittest
from shapely import affinity
from shapely.geometry import Polygon,Point
from geometry_worker import build
from test_book_wall_grooves import shape
import test_round_box
from verify_all_modes import verify
from geometry_worker import lua
from lupa import LuaRuntime
from shapely.geometry import box
from shapely.ops import unary_union
from joint_locks import curved_locked_cut


class RoundJointLockTests(unittest.TestCase):
    def test_open_edge_notches_have_adjustable_locks_in_the_wall(self):
        for mode,W,L in ((9,300,300),(10,200,300),(10,300,200),(11,200,300),(11,300,200)):
            options=dict(mode=mode,shirina=W,dlinna=L,visota=40,dMaterial=3,dFreza=3,
                Zazor=.05,bottom_in_grooves=False,roof_cut_type=2,KerfTolerance=2,kerf_auto_remaining=False,
                KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1)
            plain=build(options|{'joint_locks':False});previous_area=0
            for press in (.05,.1,.2,.3,.5):
                with self.subTest(mode=mode,W=W,L=L,press=press):
                    result=build(options|{'joint_locks':True,'LockInterference':press});verify(result)
                    m=result['round_box'];count=m['tab_count'];wall=result['parts'][0]
                    self.assertTrue(m['press_locks']);self.assertEqual(m['lock_contact_part'],'wall')
                    self.assertEqual([p['joint_lock_count'] for p in result['parts']],[4*count,0,0])
                    # The zero-gap seam changes the wall layout bounding width.
                    # Compare panel geometry in its own coordinates.
                    for new,old in zip(result['parts'][1:],plain['parts'][1:]):
                        a=affinity.translate(shape(new),-new['origin'][0],-new['origin'][1])
                        b=affinity.translate(shape(old),-old['origin'][0],-old['origin'][1])
                        self.assertLess(a.symmetric_difference(b).area,1e-6)
                    self.assertEqual(m['bands'],plain['round_box']['bands'])
                    self.assertEqual(m['developed_length'],plain['round_box']['developed_length'])
                    self.assertEqual(m['kerf'],plain['round_box']['kerf'])
                    g=affinity.translate(shape(wall),-wall['origin'][0],-wall['origin'][1])
                    a,b=m['bands'][count//2];total=0
                    for z in (0,37):
                        overlap=g.intersection(box(a,z,b,z+3))
                        self.assertEqual(overlap.geom_type,'MultiPolygon');self.assertEqual(len(overlap.geoms),2)
                        total+=overlap.area
                        for x,sign in ((a,1),(b,-1)):
                            rib=min(overlap.geoms,key=lambda p:p.centroid.distance(Point(x,z+1.5)))
                            actual=max(sign*(px-x) for px,py in rib.exterior.coords)
                            self.assertAlmostEqual(actual,press,delta=.002)
                    self.assertGreater(total,previous_area);previous_area=total
                    native=LuaRuntime().execute('return '+lua(result))
                    self.assertEqual(native.joint_lock_count,4*count)

    def test_reliefs_are_centred_symmetric_and_compact(self):
        radius=1.55;q=radius/2**.5;length=10
        base=box(-1.55,-.05,1.55,length+.05)
        base=base.union(unary_union([Point(x,y).buffer(radius,quad_segs=96)
            for x in (-1.55+q,1.55-q) for y in (-.05+q,length+.05-q)]))
        for press in (.05,.1,.2,.3,.5):
            cut=curved_locked_cut(base,[((0,0),(0,1)),((0,length),(0,-1))],3,press,half_width=1.4)
            mirror=affinity.scale(cut,xfact=-1,origin=(0,0))
            self.assertLess(cut.hausdorff_distance(mirror),.001)
            mirror=affinity.scale(cut,yfact=-1,origin=(0,length/2))
            self.assertLess(cut.hausdorff_distance(mirror),.001)
            self.assertGreaterEqual(cut.bounds[0],-2.926);self.assertLessEqual(cut.bounds[2],2.926)
            self.assertEqual(cut.buffer(-1.5).geom_type,'Polygon')
            contacts=box(-1.5,0,1.5,length).difference(cut)
            self.assertEqual(contacts.geom_type,'MultiPolygon');self.assertEqual(len(contacts.geoms),2)
            for rib in contacts.geoms:self.assertAlmostEqual(rib.centroid.x,0,delta=.001)

    def test_two_adjustable_contacts_without_changing_wall_or_joint_positions(self):
        for mode,W,L,n in ((9,300,300,48),(10,200,300,32),(10,300,200,32),
                           (11,200,300,32),(11,300,200,32)):
            options=dict(mode=mode,shirina=W,dlinna=L,visota=200,dMaterial=3,dFreza=3,
                Zazor=.05,bottom_in_grooves=True,roof_cut_type=2,KerfTolerance=2,count_mode=1,KolPoShirine=n,
                kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1)
            plain=build(options|{'joint_locks':False})
            self.assertEqual(plain['joint_lock_count'],0)
            previous_area=0
            for press in (.05,.1,.2,.3,.5):
                with self.subTest(mode=mode,W=W,L=L,press=press):
                    result=build(options|{'joint_locks':True,'LockInterference':press});verify(result)
                    if mode==9 and press==.1:
                        native=LuaRuntime().execute('return '+lua(result))
                        self.assertEqual(native.round_box.lock_contacts[1][1][1][1],result['round_box']['lock_contacts'][0][0][0][0])
                    # The common setting now also adds press ribs to the seam.
                    current=shape(result['parts'][0]);old_wall=shape(plain['parts'][0])
                    ox,oy=result['parts'][0]['origin'];C=result['round_box']['developed_length']
                    middle=box(ox+1,oy-1,ox+C-result['round_box']['seam']['land']-1,oy+201)
                    self.assertLess(current.intersection(middle).symmetric_difference(old_wall.intersection(middle)).area,1e-5)
                    m=result['round_box'];self.assertEqual(m['bands'],plain['round_box']['bands'])
                    self.assertEqual(m['developed_length'],plain['round_box']['developed_length'])
                    self.assertEqual(m['kerf'],plain['round_box']['kerf'])
                    self.assertEqual(result['joint_lock_count'],4*n)
                    panel=result['parts'][1];disk=affinity.translate(shape(panel),-panel['origin'][0],-panel['origin'][1])
                    old=plain['parts'][1];old_disk=affinity.translate(shape(old),-old['origin'][0],-old['origin'][1])
                    self.assertLess(disk.exterior.hausdorff_distance(old_disk.exterior),1e-9)
                    self.assertEqual(len(disk.interiors),n)
                    self.assertAlmostEqual(result['parts'][1]['area'],result['parts'][2]['area'])
                    for ring in disk.interiors:self.assertGreaterEqual(disk.exterior.distance(ring),8-1e-5)
                    path=test_round_box.RoundBoxTests().path(result);a,b=m['bands'][n//3]
                    stations=[a+(b-a)*j/200 for j in range(201)]
                    def surface(s,delta):
                        p,t,norm,offset=path.frame(s)
                        return p[0]+(offset+delta)*norm[0],p[1]+(offset+delta)*norm[1]
                    tab=Polygon([surface(s,0) for s in stations]+[surface(s,-3) for s in reversed(stations)])
                    self.assertLess(tab.intersection(old_disk).area,1e-6)
                    overlap=tab.intersection(disk)
                    self.assertEqual(overlap.geom_type,'MultiPolygon');self.assertEqual(len(overlap.geoms),2)
                    self.assertGreater(overlap.area,previous_area);previous_area=overlap.area
                    for point,direction in m['lock_contacts'][n//3]:
                        self.assertLess(min(Point(point).distance(Point(surface(s,-1.5))) for s in (a,b)),1e-8)
                        rib=min(overlap.geoms,key=lambda g:g.centroid.distance(Point(point)))
                        actual=max((x-point[0])*direction[0]+(y-point[1])*direction[1] for x,y in rib.exterior.coords)
                        self.assertAlmostEqual(actual,press,delta=.002)


if __name__=='__main__':unittest.main()
