"""Cylindrical wall, matching sector tongues, and flat circular end panels."""
from math import pi,cos,sin,ceil,tan
from types import SimpleNamespace
from shapely.geometry import Point,Polygon,LineString,box
from shapely import affinity
from shapely import set_precision,make_valid
from shapely.ops import unary_union,substring
from shapely.geometry.polygon import orient
from curved_roof import relieved_rectangle
from kerf_bending import plan_kerfs
from cutter_checks import CutterFitError,check_flex_cuts,check_profile_access
from joint_locks import curved_locked_cut,flat_contact_cut
from version import VERSION
from material_profiles import seam_profile,recommended_seam_interference
from material_rules import minimum_web,through_intervals,fit_description
from numeric_limits import bounded_count
from vector_cleanup import clean_contours


def surface_polygon(points):
    raw=Polygon(points)
    if raw.is_valid:return raw
    fixed=make_valid(raw)
    def areas(g):
        if g.geom_type=='Polygon':yield g
        elif hasattr(g,'geoms'):
            for sub in g.geoms:yield from areas(sub)
    fixed=unary_union(list(areas(fixed)))
    if (fixed.geom_type!='Polygon' or not fixed.is_valid or fixed.interiors
            or abs(fixed.area-raw.area)>max(.001,abs(raw.area)*1e-10)
            or any(abs(a-b)>1e-5 for a,b in zip(fixed.bounds,raw.bounds))):
        raise ValueError('Сектор соединения пересекается при выбранном изгибе. Измените размеры, толщину или количество шипов.')
    return fixed


def outline_for_mode(mode,width,length):
    if mode==10:
        return affinity.scale(Point(0,0).buffer(1,quad_segs=1024),width/2,length/2)
    if mode==11:
        radius=min(width,length)/2;straight=abs(width-length)/2
        if not straight:return Point(0,0).buffer(radius,quad_segs=1024)
        line=LineString([(-straight,0),(straight,0)] if width>=length else [(0,-straight),(0,straight)])
        return line.buffer(radius,quad_segs=1024)
    return Point(0,0).buffer(width/2,quad_segs=1024)


def curve_frame(curve,distance):
    C=curve.length;eps=max(.001,C*1e-7)
    p=curve.interpolate(distance%C);a=curve.interpolate((distance-eps)%C);b=curve.interpolate((distance+eps)%C)
    dx,dy=b.x-a.x,b.y-a.y;norm=(dx*dx+dy*dy)**.5
    return (p.x,p.y),(dx/norm,dy/norm),(dy/norm,-dx/norm)


def neutral_curve(mode,profile,width,length):
    """Put the seam on a straight stadium side, or the gentlest ellipse end."""
    curve=LineString(orient(profile,sign=1).exterior.coords)
    x0,y0,x1,y1=profile.bounds
    target=Point(x1,0) if length>=width else Point(0,y1)
    start=curve.project(target)
    if start>1e-8 and start<curve.length-1e-8:
        first=substring(curve,start,curve.length);last=substring(curve,0,start)
        curve=LineString(list(first.coords)+list(last.coords)[1:])
    return curve


def seam_dimensions(thickness,cutter,gap,material_kind=-1,interference=0):
    if material_kind in (0,1):return seam_profile(thickness,cutter,material_kind,interference)
    radius=max(cutter/2,.25)
    neck=max(2*thickness,2*cutter+2*gap)
    head=neck+2*max(cutter+gap,thickness)
    head_depth=max(cutter+2*gap,thickness,2*radius+.1)
    depth=max(3*thickness,3*cutter+2*gap,head_depth+2*radius+.1)
    return dict(radius=radius,neck=neck,head=head,head_depth=head_depth,depth=depth,
                land=depth+max(2*thickness,2*cutter))


def seam_joint_plan(height,bottom,thickness,cutter,gap,requested=3,automatic=True,material_kind=-1,interference=0):
    dimensions=seam_dimensions(thickness,cutter,gap,material_kind,interference)
    low=bottom+gap+cutter;high=height-bottom-gap-cutter
    minimum_pitch=dimensions['head']+cutter+max(.1,2*gap)
    maximum=min(100,int((high-low+1e-9)/minimum_pitch))
    if maximum<1:
        raise CutterFitError(['Не хватает высоты для замка стыка. Увеличьте высоту или уменьшите фрезу.'])
    if automatic:
        minimum=max(thickness,2*cutter+2*gap);target=max(2*thickness,3*cutter+2*gap)
        limit=min(maximum,int((height/minimum-1)/2))
        count=(max(1,min(maximum,round((high-low)/(2*dimensions['head']+max(thickness,cutter))))) if material_kind==0 else min(range(1,max(1,limit)+1),key=lambda n:abs(height/(2*n+1)-target)))
    else:
        count=int(requested)
        if not 1<=count<=maximum:
            raise CutterFitError([f'По высоте задано {count} замков стыка; при высоте {height:g} мм помещается не более {maximum}. Уменьшите количество по высоте, увеличьте высоту или уменьшите фрезу.'])
    return dict(count=count,maximum=maximum,minimum_pitch=minimum_pitch,low=low,high=high,automatic=automatic)


def seam_relief_paths(wall,positions,length,height,end_depth,seam,diameter,margin,panel_guard,*,root_width=None,receiver_width=None,protect_ends=True):
    """Blind passes behind projecting heads; keep receiver land and roots intact."""
    radius=diameter/2
    guards=[panel_guard]
    if protect_ends:
        guards.extend([box(-seam['depth']-diameter,-diameter,length+seam['depth']+diameter,end_depth),
                       box(-seam['depth']-diameter,height-end_depth,length+seam['depth']+diameter,height+diameter)])
    # Keep a full-height root strip behind the projecting heads. The
    # receiving edge must retain its cavity depth PLUS an intact root.
    if root_width is None:root_width=seam['land']-seam['depth']
    if receiver_width is None:receiver_width=seam['land']
    guards.extend([box(-seam['depth']-diameter,-diameter,root_width,height+diameter),
                   box(length-receiver_width,-diameter,length+seam['depth']+diameter,height+diameter)])
    protected=unary_union(guards)
    free=wall.difference(protected.buffer(radius+.05,quad_segs=64))
    result=[]
    for x in positions:
        if not radius+margin<=x<=length-radius-margin:continue
        clipped=LineString([(x,0),(x,height)]).intersection(free)
        pieces=[clipped] if clipped.geom_type=='LineString' else getattr(clipped,'geoms',[])
        for line in pieces:
            # A stopped On stroke may be shorter than the tool diameter.
            # Keep useful short capsules, but discard numerical slivers.
            if line.geom_type!='LineString' or line.length<.5:continue
            if line.buffer(radius,quad_segs=64).intersection(protected).area>1e-6:
                raise CutterFitError(['Дополнительный пропил заходит в усиление замка стыка.'],role='kerf')
            result.append(line)
    return result


class BendPath:
    """Arc mapping for a kerfed skin and intact, full-thickness seam lands.

    Blind cuts reach the joint recesses, interrupting circumferential end
    rails while keeping every tab and root intact. The uncut seam-root and
    end bands retain the solid-sheet reference; an extra pass behind the
    projecting heads leaves the mating stations unchanged.
    """
    def __init__(self,mode,outer,width,length,outer_radius,solid_offset,skin_offset,land=0):
        self.oval=mode!=9;self.solid_offset=solid_offset;self.skin_offset=skin_offset;self.land=land
        self.solid_radius=outer_radius-solid_offset;self.skin_radius=outer_radius-skin_offset
        if self.oval:
            self.solid=neutral_curve(mode,outer.buffer(-solid_offset),width,length)
            self.skin=neutral_curve(mode,outer.buffer(-skin_offset),width,length)
            self.solid_length=self.solid.length;self.skin_length=self.skin.length
            self.start=self.skin.project(self.solid.interpolate(land)) if land else 0
            self.end=self.skin.project(self.solid.interpolate(self.solid_length-land)) if land else self.skin_length
        else:
            self.solid_length=2*pi*self.solid_radius;self.skin_length=2*pi*self.skin_radius
            self.start=land*self.skin_radius/self.solid_radius
            self.end=(self.solid_length-land)*self.skin_radius/self.solid_radius
        self.length=2*land+self.end-self.start
        if self.length<=2*land:raise ValueError('Недостаточно длины для зоны изгиба между замками.')

    def frame(self,x):
        if self.land and x<self.land:
            s=x;curve=self.solid if self.oval else None;radius=self.solid_radius;offset=self.solid_offset
        elif self.land and x>self.length-self.land:
            s=self.solid_length-(self.length-x);curve=self.solid if self.oval else None;radius=self.solid_radius;offset=self.solid_offset
        else:
            s=self.start+x-self.land;curve=self.skin if self.oval else None;radius=self.skin_radius;offset=self.skin_offset
        if self.oval:p,tangent,normal=curve_frame(curve,s)
        else:
            phi=s/radius;p=(radius*cos(phi),radius*sin(phi));tangent=(-sin(phi),cos(phi));normal=(cos(phi),sin(phi))
        return p,tangent,normal,offset


def puzzle_seam(wall,length,low,high,thickness,cutter,gap,*,count=None,interference=0,material_kind=-1):
    """Rounded T heads engage in-plane; assembly is through the sheet thickness."""
    dimensions=seam_dimensions(thickness,cutter,gap,material_kind,interference)
    radius,neck,head,head_depth,depth=[dimensions[k] for k in ('radius','neck','head','head_depth','depth')]
    if material_kind<0:head_depth+=2*interference
    minimum_pitch=head+cutter+max(.1,2*gap)
    maximum=min(100,int((high-low+1e-9)/minimum_pitch))
    if count is None:count=maximum
    if not 1<=count<=maximum or length<6*depth:
        raise CutterFitError(['Не хватает места для широких замков стыка. Увеличьте высоту/размер коробки или уменьшите фрезу.'])
    centres=[low+(i+.5)*(high-low)/count for i in range(count)]
    tongues=[];receivers=[];lock_contacts=[]
    for y in centres:
        # Round the head so an internal profile can machine its matching cavity.
        head_shape=box(-depth,y-head/2,-depth+head_depth,y+head/2)
        hr=dimensions.get('head_radius',radius+interference)
        head_shape=head_shape.buffer(-hr,quad_segs=64).buffer(hr,quad_segs=64)
        stem=box(-depth+head_depth/2,y-neck/2,.001,y+neck/2)
        root=box(0,y-head/2-2*radius,4*radius,y+head/2+2*radius)
        tongue=head_shape.union(stem).union(root).buffer(radius,quad_segs=64).buffer(-radius,quad_segs=64)
        tongue=tongue.intersection(box(-depth-1,low-1,0,high+1))
        seated=affinity.translate(tongue,length,0)
        # Offset the actual receiving edge, not the artificial attachment
        # edge of a tongue clipped at x=0. Offsetting each clipped root first
        # left cusps between neighbouring reliefs, especially at large gaps.
        # Panel clearance is separate from the continuous seam interference.
        # The common outside half-plane avoids an artificial root offset.
        outside=box(length,-head-4*radius,length+depth+4*radius,high+head+4*radius)
        if material_kind>=0:
            # Flat opposing head faces provide the press fit. Enlarged male
            # corner radii and an uncompressed stem keep corners and roots
            # from wedging during through-thickness assembly.
            clearance=.03
            pocket=box(-depth-clearance,y-head/2+interference,-depth+head_depth+clearance,y+head/2-interference)
            pocket=pocket.buffer(-max(cutter/2,.005),quad_segs=64).buffer(max(cutter/2,.005),quad_segs=64)
            cavity=pocket.union(stem.buffer(clearance,quad_segs=64)).union(root.buffer(clearance,quad_segs=64))
            cavity=cavity.buffer(radius,quad_segs=64).buffer(-radius,quad_segs=64)
            cavity=affinity.translate(cavity,length,0).union(outside)
        else:
            cavity=seated.union(outside).buffer(-interference if interference>0 else gap,quad_segs=64)
        # The swept cutter disc is the actual removable area, not an ideal
        # sharp-cornered pocket. Reject a joint the selected cutter cannot fit.
        tool_radius=max(cutter/2,.005) if material_kind>=0 else radius
        cavity=cavity.buffer(-tool_radius,quad_segs=64).buffer(tool_radius,quad_segs=64)
        if interference<=0 and material_kind<0 and not cavity.buffer(1e-5).covers(seated):
            raise CutterFitError(['Фреза не обходит головку замка стыка. Уменьшите фрезу или увеличьте зазор.'])
        wall=wall.union(tongue).difference(cavity)
        tongues.append(tongue);receivers.append(cavity)
    # Buffering a complex cavity can leave a few microns beyond its nominal
    # common face. Enforce the receiving plane independently of those arcs.
    x0,y0,x1,y1=wall.bounds
    wall=wall.intersection(box(x0-1,y0-1,length-(0 if interference>0 else gap),y1+1))
    land=dimensions['land']
    return wall,dict(kind='puzzle_joint_no_glue',count=count,depth=depth,neck=neck,head=head,
                     centres=centres,land=land,head_depth=head_depth,receiver_setback=0 if interference>0 else gap,fit=('straight_flank_interference' if material_kind>=0 else 'continuous_interference') if interference>0 else 'clearance',material_kind=material_kind,recommended_interference=recommended_seam_interference(material_kind),lock_interference=interference,
                     lock_contacts=lock_contacts,assembly='through_thickness_then_end_panels')


def build_round_box(o,*,planning_only=False):
    D,H,t,bt=o['shirina'],o['visota'],o['dMaterial'],o['DMaterialDna']
    mode=o['mode'];L=D if mode==9 else o['dlinna'];oval=mode in (10,11)
    gap,cutter=o['Zazor'],o['dFreza'];closed=o['bottom_in_grooves']
    seam_press=o['SeamInterference'] if o['joint_locks'] else 0
    bridge=o['SmeshenieDno'] if closed else 0
    if closed and bridge<max(2,cutter):
        raise ValueError('Перемычка снаружи пазов дна и крышки должна быть не меньше диаметра фрезы и 2 мм.')
    # D and L describe the end panels. The curved wall sits inside their
    # closed mortises, with intact material outside the cutter reliefs.
    edge_inset=bridge+gap+cutter/2 if closed else 0
    panel_outer=outline_for_mode(mode,D,L)
    wall_outer=panel_outer.buffer(-edge_inset) if closed else panel_outer
    r=D/2-edge_inset-t
    if oval:
        r=((min(D,L)/2)**2/(max(D,L)/2) if mode==10 else min(D,L)/2)-edge_inset-t
    if r<=2*max(t,cutter):raise ValueError('Минимальный радиус изгиба слишком мал для материала и фрезы. Увеличьте меньший размер или уменьшите вытянутость эллипса.')
    pattern=o['roof_cut_type']
    if pattern==-1:pattern=1
    if pattern not in (0,1,2):raise ValueError('Неизвестный рисунок прорезей стенки.')
    if not 0<=o['BendFactor']<=1:raise ValueError('K должен быть от 0 до 1.')
    kerf=None
    if pattern==2:
        remaining=.15*t if o['kerf_auto_remaining'] else o['KerfRemaining']
        kerf=plan_kerfs(r,2*pi,t,o['KerfToolDiameter'] or cutter,remaining,2*max(r,t) if o.get('kerf_auto_tolerance') else o['KerfTolerance'],o['KerfMinWeb'],o['BendFactor'],o['kerf_tool_type'])
    solid_offset=(1-o['BendFactor'])*t
    outer_inset=(1-o['BendFactor'])*(kerf['remaining'] if kerf else t)
    path=BendPath(mode,wall_outer,D,L,D/2-edge_inset,solid_offset,outer_inset,
                  seam_dimensions(t,cutter,gap,o['material_kind'],seam_press)['land'] if kerf else 0)
    neutral=path.skin_radius;C=path.length
    outer=wall_outer
    inset=0
    if H<=2*(bt+gap+cutter):
        raise ValueError('Дно и крышка слишком близко: увеличьте высоту или уменьшите толщину.')
    if (t if closed else bt)+2*gap<cutter+.1:
        stock=t if closed else bt
        minimum=max(0,(cutter+.1-stock)/2)
        def mm(value):return f'{value:.2f}'.replace('.',',')
        raise CutterFitError([f'Ширина соединительного паза {mm(stock+2*gap)} мм; для фрезы {mm(cutter)} мм нужен паз не уже {mm(cutter+.1)} мм (запас 0,10 мм).',
            f'Поле «Прибавка к пазу с каждой стороны»: сейчас {mm(gap)} мм; задайте не менее {mm(minimum)} мм.',
            'Это минимальная прибавка для прохода инструмента; посадку проверьте на пробной паре.'])
    count=o['KolPoShirine'] if o['count_mode']==1 else bounded_count(C/(2*o['DlinaShipa']),100,'Расчётное количество шипов по окружности',rounding='round',minimum=3)
    seam_plan=seam_joint_plan(H,bt,t,cutter,gap,o['KolPoVisote'],
        o['count_mode']==0 or str(o.get('auto_joints',False)).lower()=='true',o['material_kind'],seam_press)
    if not 3<=count<=100:raise ValueError('Для круглой коробки нужно от 3 до 100 шипов по окружности.')
    if kerf and (o['count_mode']==0 or str(o.get('auto_joints',False)).lower()=='true'):
        # The automatic joint count must fit BOTH tools, rather than choosing
        # tabs first and then forcing an incompatible kerf grid into them.
        root=(cutter/2+.05)*(1-1/2**.5) if cutter else 0
        # Keep the first AND last recess-centred passes machinable. The old
        # grid fitted the repeating tabs but lost the receiver-side last row
        # when its cutter footprint intersected the reinforced seam root.
        dims=seam_dimensions(t,cutter,gap,o['material_kind'],seam_press)
        receiver_keep=(dims['depth']+gap+max(t,cutter)+o['KerfMinWeb']) if closed else dims['land']
        edge_pitch=receiver_keep+kerf['cutter']/2+.06 if closed else 0
        def fits(n):
            p=C/n
            return (p/2>=max(2*cutter+2*gap,kerf['cutter']+2*root+.1)-1e-6
                    and p>=kerf['effective_width']+o['KerfMinWeb']-1e-6
                    and p<=kerf['max_pitch']+1e-6 and p>=edge_pitch-1e-6)
        candidates=[n for n in range(3,101) if fits(n)]
        if candidates:
            count=max(candidates) if o.get('kerf_auto_tolerance') else min(candidates,key=lambda n:(abs(n-count),n))
            if o.get('kerf_auto_tolerance'):
                o=dict(o,KerfTolerance=kerf['neutral_radius']*(1-cos(C/count/(2*kerf['neutral_radius']))))
                kerf=dict(kerf,tolerance=o['KerfTolerance'])
        else:
            minimum_pitch=max(edge_pitch,2*max(2*cutter+2*gap,kerf['cutter']+2*root+.1))
            minimum_facet=kerf['neutral_radius']*(1-cos(minimum_pitch/(2*kerf['neutral_radius'])))
            raise CutterFitError([f'Нет допустимого количества шипов для фрезы пропилов Ø{kerf["cutter"]:g} мм и допуска огранки {o["KerfTolerance"]:g} мм.',
                f'Минимальный шаг по ширине фрезы и корням {minimum_pitch:.3f} мм; допустимый шаг по изгибу не больше {kerf["max_pitch"]:.3f} мм.',
                f'При таком минимальном шаге огранка не меньше {minimum_facet:.3f} мм. Увеличьте допуск огранки или уменьшите фрезу пропилов; проверьте минимальное ребро и размеры коробки.'],role='kerf')
    pitch=C/count;tab=pitch/2
    if min(tab,pitch-tab)<2*cutter+2*gap:
        raise CutterFitError(['Мало места для шипов по окружности: уменьшите их количество или диаметр фрезы.'])
    bands=[(i*pitch+pitch/4,i*pitch+3*pitch/4) for i in range(count)]
    seam_candidates=[]
    if kerf:
        if pitch>kerf['max_pitch']+1e-6:
            needed=ceil(C/kerf['max_pitch']-1e-9)
            raise CutterFitError([f'Шаг пропилов после привязки к шипам {pitch:.3f} мм; по допуску огранки и закрытию канавки допустимо не больше {kerf["max_pitch"]:.3f} мм.',
                f'Нужно не менее {needed} шипов по окружности. Включите автоподбор, увеличьте количество или измените допуск/инструмент.'],role='kerf')
        # Keep one main pass at each recess centre; do not add stopped
        # intermediate rows beneath the panel tabs. The seam pass is separate.
        subdivisions=max(1,ceil(pitch/kerf['pitch']))
        step=pitch/subdivisions;opening=kerf['effective_width']
        root_intrusion=(cutter/2+.05)*(1-1/2**.5) if cutter else 0
        required_recess=kerf['cutter']+2*root_intrusion+.1
        if pitch/2<required_recess-1e-6:
            raise CutterFitError([f'Между шипами {pitch/2:.2f} мм; для фрезы пропилов и разгрузок нужно не менее {required_recess:.2f} мм. Уменьшите количество шипов или диаметр фрезы пропилов.'],role='kerf')
        if step-opening<o['KerfMinWeb']-1e-6:
            raise CutterFitError(['Шаг пропилов, согласованный с шипами, не оставляет минимальное ребро. Измените количество шипов или уменьшите фрезу пропилов.'],role='kerf')
        if count*subdivisions>1000:raise ValueError('Более 1000 пропилов стенки: увеличьте допуск огранки.')
        phase=0 if closed else pitch/2
        clearance=kerf['cutter']/2+.05
        positions=sorted((j*step+phase)%C for j in range(count*subdivisions))
        positions=[(j*pitch+phase)%C for j in range(count)]
        # Seam passes follow the same recess centres as the main passes.
        # The dense planning grid also contains unwanted rows under tabs.
        seam_candidates=[x for x in positions if x<path.land+clearance or x>C-path.land-clearance]
        if not closed:
            # Only recess-centred passes belong in the open-edge seam land.
            # The dense auxiliary grid also contains stopped rows under tabs.
            seam_candidates=[x for x in positions if x<path.land+clearance]
        positions=sorted(x for x in positions if path.land+clearance<=x<=C-path.land-clearance)
        subdivisions=1;step=pitch
        if not positions:raise CutterFitError(['Нет места для пропилов вне замка стыка. Увеличьте размеры.'],role='kerf')
        rotation=step/kerf['neutral_radius']
        closure=None if o['kerf_tool_type'] else 2*(kerf['neutral_radius']-r)*tan(rotation/2)
        kerf=dict(kerf,developed_length=C,count=len(positions),pitch=step,rib=step-opening,
                  end_margin=positions[0]-path.land-opening/2,closure=closure,
                  gap_after_bend=None if closure is None else opening-closure,
                  facet_error=kerf['neutral_radius']*(1-cos(rotation/2)),
                  length_reference='kerfed_skin_and_solid_seam',cut_zone_start=path.land,
                  cut_zone_end=C-path.land,cut_zone_length=C-2*path.land,
                  solid_neutral_radius=None if oval else path.solid_radius,
                  aligned_to='panel_joint_pitch',subdivisions_per_joint=subdivisions,
                  positions=positions,root_clearance=o['KerfMinWeb'],root_intrusion=root_intrusion)

    if planning_only:
        return dict(tab_count=count,seam_count=seam_plan['count'],kerf=kerf,developed_length=C)
    press_locks=o['joint_locks'];wall_lock_contacts=[]
    slots=[];wall_low=bt if closed else 0;wall_high=H-bt if closed else H
    wall=box(0,wall_low,C,wall_high)
    levels=[0,H-bt]
    for a,b in bands:
        if closed:
            wall=wall.union(box(a,0,b,bt+.001)).union(box(a,H-bt-.001,b,H))
            # Dogbones on the external roots of the wall tongues.
            # A small centre-motion margin avoids a zero-width tool-centre
            # cusp in polygonal offsets and Aspire's profile calculation.
            relief_radius=cutter/2+.05 if cutter else 0
            q=relief_radius/2**.5
            for x,sx in ((a,-1),(b,1)):
                for z,sz in ((bt,-1),(H-bt,1)):
                    wall=wall.difference(Point(x+sx*q,z+sz*q).buffer(relief_radius,quad_segs=64))
            continue
        for z in levels:
            low=z-gap;high=z+bt+gap
            if inset==0:
                if z==0:low=-cutter-1
                else:high=H+cutter+1
            slot=relieved_rectangle(a-gap,low,b+gap,high,cutter)
            if press_locks:
                contacts=[((a,z+bt/2),(1,0)),((b,z+bt/2),(-1,0))]
                released=o['lid_removable'] and z==levels[1]
                press=-max(gap,.05) if released else o['LockInterference']
                slot=(flat_contact_cut(slot,contacts,cutter,press,half_width=max(.05,bt*.35)) if o['material_kind']>=0 or released else curved_locked_cut(slot,contacts,cutter,press,half_width=max(.1,bt/2-.1)))
                if not released:wall_lock_contacts.append([[list(point),list(direction)] for point,direction in contacts])
            slots.append(slot)
    # End-panel edge notches also occupy the top/bottom bands when the
    # closed-mortise option is off. Keep all locking heads clear of both.
    seam_low=seam_plan['low'];seam_high=seam_plan['high']
    wall,seam=puzzle_seam(wall,C,seam_low,seam_high,t,cutter,gap,count=seam_plan['count'],
                          interference=o['SeamInterference'] if press_locks else 0,material_kind=o['material_kind'])
    seam.update(maximum_count=seam_plan['maximum'],minimum_pitch=seam_plan['minimum_pitch'],automatic=seam_plan['automatic'])
    seam['on_straight']=mode==11 and abs(D-L)>1e-6
    wall=wall.difference(unary_union(slots))
    if wall.geom_type!='Polygon' or not wall.is_valid:raise ValueError('Стенка разделилась: измените размеры или фрезу.')
    settings={};strokes=[]
    # Clip cutter CENTRES against the joint keep-outs expanded by the
    # actual surface footprint. Clipping only the centreline to the wall
    # outline leaves half of a cutter cutting through tabs and dogbones.
    protected=None
    seam_strokes=[]
    if kerf:
        end_depth=bt+(0 if closed else gap)+kerf['root_intrusion']+o['KerfMinWeb']
        protected_bands=bands if closed else [(i*pitch-pitch/4,i*pitch+pitch/4) for i in range(count+1)]
        guards=[]
        for a,b in protected_bands:
            a-=kerf['root_intrusion'];b+=kerf['root_intrusion']
            guards.extend([box(a,0,b,end_depth),box(a,H-end_depth,b,H)])
        protected=unary_union(guards)
        free=wall.difference(protected.buffer(kerf['cutter']/2+.05,quad_segs=64))
        safe_radius=kerf['cutter']/2+.05
    else:
        free=wall.difference(unary_union(slots).buffer(cutter/2+max(1,o['KerfMinWeb'])))
        safe_radius=cutter/2
        if o['material_kind']>=0 and pattern==1:
            free=free.intersection(wall.buffer(-(safe_radius+minimum_web(o['material_kind'],t)+.002),quad_segs=128))
    free=free.intersection(box(seam['land']+safe_radius,0,C-seam['land']-safe_radius,H))
    if closed and not kerf:
        margin=max(cutter,o['ProrMezduLin'],o['KerfMinWeb'])
        free=free.intersection(box(2*t,bt+margin,C-2*t,H-bt-margin))
    def append_stroke(line):
        clipped=line.intersection(free)
        items=[clipped] if clipped.geom_type=='LineString' else getattr(clipped,'geoms',[])
        if kerf:
            strokes.extend(g for g in items if g.geom_type=='LineString' and g.length>.01)
            return
        accepted=[]
        for g in sorted((g for g in items if g.geom_type=='LineString' and g.length>.01),key=lambda g:-g.length):
            if all(g.distance(other)>cutter+.001 for other in accepted):accepted.append(g)
        strokes.extend(accepted)
    if kerf:
        settings=dict(operation='blind_kerf',side='inside',depth=kerf['depth'],remaining=kerf['remaining'],cutter=kerf['cutter'],effective_width=kerf['effective_width'],tool_shape=kerf['tool_shape'],layer=kerf['layer'])
        for x in kerf['positions']:append_stroke(LineString([(x,0),(x,H)]))
        for line in strokes:
            if line.buffer(kerf['cutter']/2,quad_segs=64).intersection(protected).area>1e-6:
                raise CutterFitError(['Полоса фрезы пропилов заходит в шип или его корень. Измените размеры соединения.'],role='kerf')
        seam_root=max(t,cutter)+o['KerfMinWeb']
        receiver_width=seam['depth']+gap+seam_root if closed else seam['land']
        seam_strokes=seam_relief_paths(wall,seam_candidates,C,H,end_depth,seam,kerf['cutter'],
                                      max(t,cutter,o['KerfMinWeb']),protected,root_width=seam_root,
                                      receiver_width=receiver_width,protect_ends=False)
        kerf=dict(kerf,main_cut_count=len(strokes),seam_cut_count=len(seam_strokes),seam_root_width=seam_root,
                  seam_receiver_width=receiver_width,
                  seam_positions=sorted(set(line.coords[0][0] for line in seam_strokes)),
                  count=len(strokes)+len(seam_strokes))
    elif pattern==1:
        rows=bounded_count(C/o['ProrMezduParal'],1000,'Ряды прорезей стенки',rounding='ceil');step=C/rows
        if o['material_kind']>=0:
            rows=through_intervals(C,o['ProrMezduParal'],cutter+minimum_web(o['material_kind'],t));step=C/rows
            settings=dict(operation='through_flex',min_web=minimum_web(o['material_kind'],t))
        if rows>1000:raise ValueError('Более 1000 рядов прорезей стенки: увеличьте шаг.')
        segments=o['ProrKolPoShirine'];web=o['ProrMezduLin']
        length=(H-(segments+1)*web)/segments
        if length<=cutter:raise CutterFitError(['Для прорезей стенки не хватает высоты: уменьшите перемычки или количество сегментов.'])
        for i in range(rows):
            x=(i+.5)*step
            for j in range(-1,segments+1):
                a=web+j*(length+web)+(length+web)/2*(i%2)
                low=max(0,a);high=min(H,a+length)
                if high>low+.01:append_stroke(LineString([(x,low),(x,high)]))
    check_flex_cuts(SimpleNamespace(shapes=[SimpleNamespace(geometry=wall,strokes=strokes+seam_strokes,stroke_settings=settings)]),cutter)
    disk=panel_outer if closed else wall_outer.buffer(-t-gap)
    lid_disk=disk
    lock_contacts=list(wall_lock_contacts)
    for a,b in bands:
        start=a-gap if closed else a;end=b+gap if closed else b
        steps=max(8,ceil((end-start)/.2))
        stations=[start+(end-start)*j/steps for j in range(steps+1)]
        stations=sorted(set(stations+[x for x in (path.land,C-path.land) if start<x<end]))
        def surface(s,delta):
            p,tangent,norm,offset=path.frame(s)
            return (p[0]+(offset+delta)*norm[0],p[1]+(offset+delta)*norm[1])
        if closed:
            mortise=surface_polygon([surface(s,gap) for s in stations]+[surface(s,-t-gap) for s in reversed(stations)])
            relief_radius=cutter/2+.05 if cutter else 0;q=relief_radius/2**.5
            for x,st in ((start,1),(end,-1)):
                p,tangent,norm,offset=path.frame(x)
                for d,sd in ((offset-t-gap,1),(offset+gap,-1)):
                    centre=(p[0]+(d+sd*q)*norm[0]+st*q*tangent[0],p[1]+(d+sd*q)*norm[1]+st*q*tangent[1])
                    mortise=mortise.union(Point(*centre).buffer(relief_radius,quad_segs=64))
            if press_locks:
                # Centre both ribs on the nominal wall mid-thickness. Limit
                # the relief orbits instead of shifting the rib off centre.
                contact_delta=-t/2
                contacts=[]
                for station,sign in ((a,1),(b,-1)):
                    p,tangent,norm,offset=path.frame(station)
                    point=(p[0]+(offset+contact_delta)*norm[0],p[1]+(offset+contact_delta)*norm[1])
                    contacts.append((point,(sign*tangent[0],sign*tangent[1])))
                released_mortise=flat_contact_cut(mortise,contacts,cutter,-max(gap,.05),half_width=max(.05,t*.35)) if o['lid_removable'] else None
                mortise=(flat_contact_cut(mortise,contacts,cutter,o['LockInterference'],half_width=max(.05,t*.35)) if o['material_kind']>=0 else curved_locked_cut(mortise,contacts,cutter,o['LockInterference'],half_width=max(.1,t/2-.1)))
                lock_contacts.append([[list(point),list(direction)] for point,direction in contacts])
            else:released_mortise=None
            if panel_outer.exterior.distance(mortise)<bridge-1e-5:
                raise ValueError('Не хватает наружной перемычки у пазов панели. Увеличьте размеры или уменьшите фрезу.')
            disk=disk.difference(mortise)
            top_cut=released_mortise if released_mortise is not None else mortise
            if panel_outer.exterior.distance(top_cut)<bridge-1e-5:raise ValueError('У съёмной крышки не хватает наружной перемычки. Увеличьте размер или перемычку панели.')
            lid_disk=lid_disk.difference(top_cut)
        else:
            sector=surface_polygon([surface(s,-gap) for s in stations]+[surface(s,-t-gap-.02) for s in reversed(stations)])
            disk=disk.union(sector)
            if cutter:
                relief_radius=cutter/2+.05;q=relief_radius/2**.5
                for x,sign in ((a,-1),(b,1)):
                    p,tangent,norm,offset=path.frame(x);root=offset-t-gap
                    centre=(p[0]+(root+q)*norm[0]+sign*q*tangent[0],p[1]+(root+q)*norm[1]+sign*q*tangent[1])
                    disk=disk.difference(Point(*centre).buffer(relief_radius,quad_segs=64))
    if disk.geom_type!='Polygon' or not disk.is_valid:raise ValueError('Шипы круглой панели разделяют её на части.')
    if closed and len(disk.interiors)!=count:
        raise ValueError('Закрытые пазы панели пересекаются. Уменьшите количество шипов или фрезу.')
    check_profile_access(wall,cutter,'Стенка')
    check_profile_access(disk,cutter,'Дно / крышка')
    if not closed:lid_disk=disk
    if lid_disk.geom_type!='Polygon' or not lid_disk.is_valid or closed and len(lid_disk.interiors)!=count:raise ValueError('Пазы съёмной крышки пересекаются или разделяют панель.')
    check_profile_access(lid_disk,cutter,'Крышка')
    parts=[];cursor=10
    for index,(role,g,thickness) in enumerate([('wall',wall,t),('bottom',disk,bt),('lid',lid_disk,bt)]):
        x0,y0,x1,y1=g.bounds;dx,dy=cursor-x0,10-y0
        g=affinity.translate(g,dx,dy)
        contours=[dict(closed=True,hole=False,points=list(g.exterior.coords))]
        contours += [dict(closed=True,hole=True,points=list(ring.coords)) for ring in g.interiors]
        if role=='wall':
            contours += [dict(closed=False,hole=False,points=list(affinity.translate(line,dx,dy).coords),**settings) for line in strokes]
            contours += [dict(closed=False,hole=False,seam_relief=True,points=list(affinity.translate(line,dx,dy).coords),**settings) for line in seam_strokes]
        contours=clean_contours(contours)
        # Independent coordinate rounding can collapse sub-micron vertices
        # into a self-touch, even though the source polygon is valid. Snap
        # topology as a whole only for that case; preserve all normal output.
        exported=Polygon(contours[0]['points'],[c['points'] for c in contours if c['closed'] and c['hole']])
        if not exported.is_valid:
            stable=set_precision(g,1e-6,mode='valid_output')
            if (stable.geom_type!='Polygon' or not stable.is_valid
                    or len(stable.interiors)!=len(g.interiors)
                    or abs(stable.area-g.area)>.001 or stable.hausdorff_distance(g)>2e-6):
                raise ValueError('Контур теряет корректность при выводе координат. Измените параметры соединения.')
            closed_contours=[dict(closed=True,hole=False,points=[[round(x,6),round(y,6)] for x,y in stable.exterior.coords])]
            closed_contours += [dict(closed=True,hole=True,points=[[round(x,6),round(y,6)] for x,y in ring.coords]) for ring in stable.interiors]
            exported=Polygon(closed_contours[0]['points'],[c['points'] for c in closed_contours if c['hole']])
            if not exported.is_valid:raise ValueError('Не удалось вывести корректный замкнутый контур.')
            contours=clean_contours(closed_contours+[c for c in contours if not c['closed']])
        locks_in_part=(2*count if role!='wall' else 0) if closed else (4*count if role=='wall' else 0)
        if o['lid_removable']:
            if closed and role=='lid':locks_in_part=0
            elif not closed and role=='wall':locks_in_part=2*count
        parts.append(dict(name=f'{index+1:03d}_{role}',role=role,thickness=thickness,origin=[dx,dy],contours=contours,area=g.area,joint_lock_count=locks_in_part if press_locks else 0))
        cursor+=x1-x0+10
    o=dict(o,dlinna=L,roof_cut_type=pattern,KolPoShirine=count,KolPoVisote=seam['count'])
    result=dict(ok=True,version=VERSION,options=o,parts=parts,roof=None,
                round_box=dict(diameter=D if not oval else None,width=D,length=L,shape='ellipse' if mode==10 else 'stadium' if mode==11 else 'circle',
                               inner_radius=r if not oval else None,minimum_inner_radius=r,neutral_offset=edge_inset+outer_inset,
                               neutral_radius=neutral if not oval else None,solid_neutral_radius=path.solid_radius if not oval else None,
                               solid_neutral_offset=edge_inset+solid_offset,solid_perimeter=path.solid_length,skin_perimeter=path.skin_length,
                               neutral_transition_land=path.land,developed_length=C,
                               tab_count=count,bands=[list(band) for band in bands],levels=levels,inset=inset,kerf=kerf,
                               joint_type='wall_tabs_panel_mortises' if closed else 'edge_notches',outer_bridge=bridge,wall_edge_inset=edge_inset,
                               cut_pattern=pattern,seam=seam,press_locks=press_locks,lock_interference=o['LockInterference'] if press_locks else 0,
                               lock_contacts=lock_contacts,lock_contact_part='panels' if closed else 'wall',lid_removable=o['lid_removable']),joint_lock_count=sum(p['joint_lock_count'] for p in parts),
                width=cursor,height=max(H,D,L)+20,thickness=max(t,bt))
    result['fit_note']=fit_description(result)
    return result


def round_assembly(result):
    from box_assembly import Sheet,rectangle,fit_path,fmt
    s=Sheet();o=result['options'];meta=result['round_box'];D=o['shirina'];H=o['visota'];L=o['dlinna'];oval=o['mode']!=9
    title='ОВАЛЬНАЯ — ЭЛЛИПС' if o['mode']==10 else 'ОВАЛЬНАЯ — ПРЯМЫЕ БОКОВИНЫ' if o['mode']==11 else 'КРУГЛАЯ КОРОБКА'
    s.path(rectangle(210,297),True);s.text(105,282,title+' — СБОРКА',3.5,True)
    size=f'Ширина {fmt(D)} × длина {fmt(L)} × высота {fmt(H)} мм' if oval else f'Наружный Ø {fmt(D)} мм × высота {fmt(H)} мм'
    s.text(105,271,size,3,True)
    if result.get('passport'):s.text(10,262,'КОМПЛЕКТ '+result['passport']['bundle_id']+' / '+result['passport']['engine_version'],2.1)
    lid=result['parts'][2];dx,dy=lid['origin']
    paths=[[(x-dx+D/2,y-dy+L/2) for x,y in c['points']] for c in lid['contours'] if c['closed']]
    p,_=fit_path(s,paths,(25,172,70,70));s.text(60,250,'ВИД СВЕРХУ',3,True)
    a=p(0,0);b=p(D,0);s.dim((a[0],a[1]-5),(b[0],b[1]-5),('' if oval else 'Ø ')+fmt(D))
    if oval:
        a=p(D,0);b=p(D,L);s.dim((a[0]+5,a[1]),(b[0]+5,b[1]),fmt(L),True)
    p,_=fit_path(s,[rectangle(D,H)],(120,172,65,70));s.text(152,250,'ВИД СБОКУ',3,True)
    for z in meta['levels']:
        s.line(p(0,z),p(D,z));s.line(p(0,z+o['DMaterialDna']),p(D,z+o['DMaterialDna']))
    a=p(D,0);b=p(D,H);s.dim((a[0]+5,a[1]),(b[0]+5,b[1]),fmt(H),True)
    y=145
    closed=meta['joint_type']=='wall_tabs_panel_mortises'
    seam=meta['seam']
    for text in [f'001 — СТЕНКА: развёртка по нейтральной линии {meta["developed_length"]:.2f} мм.',
                 f'002 — ДНО; 003 — КРЫШКА: по {meta["tab_count"]} закрытых пазов.' if closed else f'002 — ДНО; 003 — КРЫШКА: по {meta["tab_count"]} краевых шипов.',
                 f'Шипы на стенке. Наружная перемычка панелей не менее {meta["outer_bridge"]:.2f} мм.' if closed else 'Краевые соединения без наружной удерживающей перемычки.',
                 fit_description(result),
                 '1. Обработать прорези с внутренней стороны. Проверить изгиб на пробнике.',
                 f'Стык без клея: {seam["count"]} замков, глубина {seam["depth"]:.2f} мм, натяг {seam["lock_interference"]:.2f} мм по контуру головки. '+('Шов на прямой стороне.' if seam['on_straight'] else ''),
                 '2. Согнуть стенку. Совместить головки и захваты со смещением по толщине.',
                 '3. Вывести края в одну поверхность; головки удерживают шов от расхождения.',
                 '4. Установить дно и крышку в закрытые пазы для ограничения смещения по толщине.' if closed else '4. Рекомендуются закрытые пазы панелей для ограничения смещения шва по толщине.',
                 'Разборка: сначала снять панели, затем разомкнуть шов по толщине.',
                 'K и остаточный слой требуют подбора под фактический лист.']:
        y=s.wrap(12,y,text,185,2.7,5)-5
    s.text(12,12,'INFO — НЕ ФРЕЗЕРОВАТЬ. Схематические виды.',2.5)
    return dict(ok=True,version=VERSION,parts=[],width=210,height=297,thickness=result['thickness'],
                info=dict(layer='INFO',contours=s.contours,texts=s.texts,callouts=[],
                          views=[dict(name='top',part_ids=['003']),dict(name='side',part_ids=['001','002','003'])],
                          assembly=True,source_parts=[p['name'] for p in result['parts']]))
