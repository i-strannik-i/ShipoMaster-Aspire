"""Rounded sacrificial ribs, designed from an accessible cutter-centre region."""
from math import pi, sin, cos, acos
from shapely.geometry import box, LineString, Point
from shapely.ops import unary_union
from cutter_checks import CutterFitError


def curved_locked_cut(base,contacts,cutter,interference,*,half_width):
    """Leave two press ribs using real planar cutter discs, without warping them.

    Each contact is a nominal finger-end point and a unit direction INTO the
    mortise. Interference is measured along that physical end tangent.
    """
    radius=max(cutter/2,.005);rib_radius=.5;stroke=.025
    centers=base.buffer(-radius,quad_segs=96);arcs=[]
    for (px,py),(tx,ty) in contacts:
        nx,ny=ty,-tx
        cx,cy=px+(interference-rib_radius)*tx,py+(interference-rib_radius)*ty
        def point(u,v):return cx+u*nx+v*tx,cy+u*ny+v*ty
        from shapely.geometry import Polygon
        stem=Polygon([point(-rib_radius,-4*radius-10),point(rib_radius,-4*radius-10),
                      point(rib_radius,0),point(-rib_radius,0)])
        rib=stem.union(Point(cx,cy).buffer(rib_radius,quad_segs=96))
        centers=centers.difference(rib.buffer(radius,quad_segs=96))
        orbit=radius+rib_radius+stroke
        # Only the front part of the orbit is needed to mill the rib tip.
        # The discarded side tails made oversized, asymmetric-looking lobes.
        angle=acos(min(1,max(.001,half_width)/orbit))
        arc=LineString([point(orbit*cos(angle+(pi-2*angle)*j/192),
                             orbit*sin(angle+(pi-2*angle)*j/192)) for j in range(193)])
        arcs.append(arc.buffer(stroke,quad_segs=96))
    # Sweep each cutter-centre region before combining it. GEOS can displace
    # long straight edges when buffering the union of a very narrow centre
    # strip and the rib orbits (notably with cutter diameter > stock).
    cut=unary_union([region.buffer(radius,quad_segs=96) for region in [centers,*arcs]])
    if cut.geom_type!='Polygon' or cut.interiors:
        raise CutterFitError(['Для подминаемых замков не хватает длины паза. Уменьшите количество шипов или натяг.'])
    return cut.simplify(.0002,preserve_topology=True)


def locked_cut(x0,y0,x1,y1,cutter,gap,interference,*,closed=True):
    # Y follows the mating finger. Crowns touch it at nominal end +/- natyg.
    radius=max(cutter/2,0.005)
    lo,hi=y0+gap+interference,y1-gap-interference
    if hi-lo < 2*radius+0.2:
        raise CutterFitError(['Для замков не хватает длины паза: уменьшите натяг или количество шипов.'])
    if closed and x1-x0 < 2*radius+0.1-1e-6:
        raise CutterFitError(['Замки: ширина паза должна превышать диаметр фрезы минимум на 0.10 мм.'])
    middle=(x0+x1)/2
    rib_radius=max(0.5,2*interference)
    stroke=0.025
    centers=box(x0+radius if closed else x0-2*radius-1,lo-radius,
                x1-radius,hi+radius)
    for cy,sign in ((lo-rib_radius,1),(hi+rib_radius,-1)):
        stem=(box(middle-rib_radius,lo-4*radius-10,middle+rib_radius,cy)
              if sign==1 else box(middle-rib_radius,cy,middle+rib_radius,hi+4*radius+10))
        rib=stem.union(Point(middle,cy).buffer(rib_radius,quad_segs=96))
        centers=centers.difference(rib.buffer(radius,quad_segs=96))
    paths=[centers]
    for cy,sign in ((lo-rib_radius,1),(hi+rib_radius,-1)):
        # The swept disc defines the reliefs and keeps each rib attached.
        orbit=radius+rib_radius+stroke
        arc=LineString([(middle+orbit*cos(pi*j/192),
                         cy+sign*orbit*sin(pi*j/192)) for j in range(193)])
        paths.append(arc.buffer(stroke,quad_segs=96))
    centers=unary_union(paths)
    cut=centers.buffer(radius,quad_segs=96)
    if cut.geom_type!='Polygon' or cut.interiors:
        raise CutterFitError(['Не удалось построить связные разгрузки замков. Измените размеры паза или диаметр фрезы.'])
    return cut.simplify(0.00001,preserve_topology=True)
