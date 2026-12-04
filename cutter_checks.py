"""Geometric cutter access checks; no toolpath or material-strength claims."""
from shapely.strtree import STRtree
from shapely.geometry import Polygon,box,Point
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

TOOLS=(2,3,4,6)


def relieve_external_corners(shape,diameter):
    """Minimal dogbones at sharp re-entrant corners of an expanded frame."""
    if diameter<=0 or shape.geom_type!='Polygon':return shape
    points=list(orient(shape,sign=1).exterior.coords)[:-1];cuts=[];radius=diameter/2+.05
    for i,(x,y) in enumerate(points):
        ax,ay=points[i-1];bx,by=points[(i+1)%len(points)]
        incoming=(x-ax,y-ay);outgoing=(bx-x,by-y)
        if incoming[0]*outgoing[1]-incoming[1]*outgoing[0]>=-1e-9:continue
        u=(ax-x,ay-y);v=(bx-x,by-y)
        a=(u[0]**2+u[1]**2)**.5;b=(v[0]**2+v[1]**2)**.5
        if min(a,b)<1e-8:continue
        u=(u[0]/a,u[1]/a);v=(v[0]/b,v[1]/b)
        if u[0]*v[0]+u[1]*v[1]<-.707:continue  # Already a smooth fillet.
        dx,dy=u[0]+v[0],u[1]+v[1];norm=(dx*dx+dy*dy)**.5
        if norm>1e-8:cuts.append(Point(x+radius*dx/norm,y+radius*dy/norm).buffer(radius,quad_segs=64))
    result=shape.difference(unary_union(cuts)) if cuts else shape
    if result.geom_type=='MultiPolygon':
        pieces=sorted(result.geoms,key=lambda p:-p.area)
        # Overlapping relieved corners can leave sub-0.1 mm polygon slivers.
        # Remove only those machining remnants, never a structural component.
        if all(p.area<.01 and max(p.bounds[2]-p.bounds[0],p.bounds[3]-p.bounds[1])<.1 for p in pieces[1:]):
            return pieces[0]
    return result

class CutterFitError(ValueError):
    def __init__(self,issues,diameter=None,alternatives=None,role='profile',kerf_suggestions=None):
        self.role=role
        self.issues=list(dict.fromkeys(issues));self.diameter=diameter
        self.alternatives=[] if alternatives is None else alternatives
        self.kerf_suggestions=[] if kerf_suggestions is None else kerf_suggestions
        message='\n'.join(self.issues[:8])
        if diameter is not None:
            message=f'Фреза {diameter:g} мм не подходит при текущих параметрах.\n'+message
            if self.alternatives:
                message+='\nПроверенные фрезы контуров: '+', '.join(f'End Mill Ø{tool:g} мм' for tool in self.alternatives)+'.'
            message+='\nВыберите в Tool Database фрезу меньшего диаметра или измените указанные параметры.'
        super().__init__(message)


def check_profile_access(shape,diameter,label='Деталь',tolerance=.01):
    """Audit the swept disc, including access from outside through narrow necks.

    Closed interior contours may be entered independently. Exterior reliefs
    must be connected to the surrounding cutter-centre region; an isolated
    circle behind a sub-diameter neck is not an accessible profile relief.
    """
    if diameter<=0:return
    radius=diameter/2;outer=Polygon(shape.exterior)
    x0,y0,x1,y1=outer.bounds;margin=max(2*diameter,1)
    frame=box(x0-margin,y0-margin,x1+margin,y1+margin)
    centres=frame.difference(outer.buffer(radius,quad_segs=64))
    pieces=[centres] if centres.geom_type=='Polygon' else list(getattr(centres,'geoms',[]))
    reachable=[p for p in pieces if p.geom_type=='Polygon' and p.distance(frame.exterior)<1e-6]
    swept=unary_union(reachable).buffer(radius,quad_segs=64)
    remaining=frame.difference(swept).difference(outer.buffer(tolerance,quad_segs=64))
    if remaining.area>1e-4:
        raise CutterFitError([f'{label}: фреза {diameter:g} мм не достигает разгрузок внешнего контура. Непрорезанный остаток {remaining.area:.3f} мм².'])
    for ring in shape.interiors:
        hole=Polygon(ring)
        swept=hole.buffer(-radius,quad_segs=64).buffer(radius,quad_segs=64)
        remaining=hole.buffer(-tolerance,quad_segs=64).difference(swept)
        if remaining.area>1e-4:
            raise CutterFitError([f'{label}: фреза {diameter:g} мм не обходит внутренний паз. Непрорезанный остаток {remaining.area:.3f} мм².'])

def rectangular_cut_issue(cut,target,diameter):
    if diameter<=0:return None
    x0,y0,x1,y1=cut.bounds;a,b,c,d=target.bounds;eps=1e-5
    if cut.intersection(target).area<eps:return None
    open_x=x0<=a+eps or x1>=c-eps
    open_y=y0<=b+eps or y1>=d-eps
    if open_x and open_y:return None  # Corner profiling, no enclosed channel.
    width=y1-y0 if open_x else x1-x0 if open_y else min(x1-x0,y1-y0)
    if width<diameter-1e-4:
        return f'Ширина '+('открытого выреза' if open_x or open_y else 'внутреннего паза')+f' {width:.2f} мм меньше диаметра фрезы {diameter:g} мм.'
    if not open_x and not open_y and width < diameter + 0.1 - 1e-6:
        return (f'Ширина внутреннего паза {width:.2f} мм: для внутреннего профиля '
                f'фрезой {diameter:g} мм нужен паз не уже {diameter+0.1:.2f} мм '
                '(запас по ширине 0.10 мм). Увеличьте зазор шип / паз '
                'или выберите меньшую фрезу.')
    return None

def check_flex_cuts(layer,diameter):
    if diameter<=0:return
    for part_index,shape in enumerate(layer.shapes):
        strokes=shape.strokes
        if not strokes:continue
        width=getattr(shape,'stroke_settings',{}).get('effective_width',diameter)
        web=getattr(shape,'stroke_settings',{}).get('min_web',0)
        geometry=getattr(shape,'geometry',None)
        if web and geometry is not None:
            for line in strokes:
                if line.distance(geometry.boundary)<width/2+web-1e-5:
                    raise CutterFitError([f'Деталь {part_index+1}: у контура не сохраняется перемычка {web:g} мм после прохода фрезы.'])
        if len(strokes)<2:continue
        tree=STRtree(strokes)
        for index,line in enumerate(strokes):
            for candidate in tree.query(line.buffer(width+web+0.0001).envelope):
                other=int(candidate)
                if other<=index:continue
                if (getattr(shape,'stroke_settings',{}).get('operation')=='blind_kerf'
                    and ((abs(line.bounds[1]-strokes[other].bounds[1])<1e-6
                          and abs(line.bounds[3]-strokes[other].bounds[3])<1e-6)
                         or (abs(line.bounds[0]-strokes[other].bounds[0])<1e-6
                             and abs(line.bounds[2]-strokes[other].bounds[2])<1e-6))):
                    # A through mortise can split one intentional kerf pass
                    # into collinear fragments; the gap is already empty.
                    continue
                distance=line.distance(strokes[other])
                if web and distance-width<web-1e-5:
                    raise CutterFitError([f'Деталь {part_index+1}: фактическая перемычка {distance-width:.3f} мм меньше требуемой {web:g} мм. Увеличьте шаг/промежутки или уменьшите фрезу.'])
                if distance<=width+1e-4:
                    raise CutterFitError([f'Деталь {part_index+1}: расстояние между гибкими прорезями {distance:.2f} мм; ширина реза {width:g} мм объединит прорези и уберёт перемычку.'],role='kerf' if getattr(shape,'stroke_settings',{}).get('operation')=='blind_kerf' else 'profile')
