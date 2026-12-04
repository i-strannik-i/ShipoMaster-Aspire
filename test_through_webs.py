import unittest
from itertools import product
from types import SimpleNamespace
from shapely.geometry import LineString,Polygon,box
from shapely.strtree import STRtree
from geometry_worker import _build
from cutter_checks import check_flex_cuts,CutterFitError
from material_rules import minimum_web
from verify_all_modes import verify


class ThroughWebTests(unittest.TestCase):
    def test_rounding_regression_and_all_through_modes(self):
        for mode,kind,(stock,cutter) in product((5,6,8,9,10,11),(0,1),((3,3),(6,4))):
            with self.subTest(mode=mode,kind=kind,stock=stock,cutter=cutter):
                result=_build(dict(material_kind=kind,mode=mode,shirina=200,dlinna=320,visota=140,
                    dMaterial=stock,dFreza=cutter,Zazor=.2,count_mode=1,KolPoVisote=3,KolPoDlinne=3,
                    KolPoShirine=3,roof_cut_type=1,auto_joints=True,ProrMezduParal=.1,ProrMezduLin=.1))
                verify(result)
                for part in result['parts']:
                    cuts=[LineString(c['points']) for c in part['contours'] if not c['closed']]
                    if not cuts:continue
                    web=minimum_web(kind,part['thickness'])
                    shape=Polygon(next(c['points'] for c in part['contours'] if c['closed'] and not c['hole']),
                                  [c['points'] for c in part['contours'] if c['hole']])
                    for cut in cuts:self.assertGreaterEqual(cut.distance(shape.boundary)-cutter/2,web-3e-5)
                    tree=STRtree(cuts)
                    for i,cut in enumerate(cuts):
                        for j in tree.query(cut.buffer(cutter+web+.01).envelope):
                            if int(j)>i:self.assertGreaterEqual(cut.distance(cuts[int(j)])-cutter,web-3e-5)

    def test_validator_rejects_thin_end_bridge_and_single_boundary_cut(self):
        for cuts in ([LineString([(10,10),(10,40)]),LineString([(14,10),(14,40)])],
                     [LineString([(1,10),(1,40)])]):
            shape=SimpleNamespace(geometry=box(0,0,50,50),strokes=cuts,stroke_settings=dict(min_web=1.5))
            with self.assertRaises(CutterFitError):check_flex_cuts(SimpleNamespace(shapes=[shape]),3)

    def test_flat_blank_does_not_depend_on_box_height(self):
        r=_build(dict(mode=6,material_kind=0,dMaterial=3,dFreza=3,shirina=200,dlinna=320,visota=1))
        verify(r)
        from tool_selection import suggest_joint_counts
        self.assertEqual(suggest_joint_counts(r['options'])['KolPoVisote'],1)

if __name__=='__main__':unittest.main()
