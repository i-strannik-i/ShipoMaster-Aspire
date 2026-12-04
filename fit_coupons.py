"""Machinable material trials; bend sample copies the accepted production grid."""
from copy import deepcopy
from math import ceil
from types import SimpleNamespace
from shapely import affinity
from shapely.geometry import Polygon,LineString,box
from cutter_checks import check_profile_access,check_flex_cuts,relieve_external_corners,CutterFitError
from joint_locks import straight_fit_cut
from material_rules import minimum_web
from vector_cleanup import clean_contours
from version import VERSION


def presets(o):
    step=.02 if o['material_kind']==0 else .05
    def values(base):
        lo=max(.000001,base-step);hi=min(.5,base+step)
        if lo==base:return [base,round(base+step,6),round(base+2*step,6)]
        if hi==base:return [round(base-2*step,6),round(base-step,6),base]
        return [round(lo,6),base,round(hi,6)]
    fits=values(o['LockInterference']);seams=values(o['SeamInterference'])
    result=[]
    for i,(fit,seam) in enumerate(zip(fits,seams),1):result.append(dict(index=i,fit=fit,seam=seam))
    return result


def fit_pair(o,press):
    c,g=o['dFreza'],o['Zazor']
    insert=o['dMaterial'] if o['mode']>=9 and o['bottom_in_grooves'] else min(o['dMaterial'],o['DMaterialDna'])
    if o['mode'] in (1,3) and o['KolPeregorodokPoDline']+o['KolPeregorodokPoShirine']:
        insert=min(insert,o['TolshinaPeregorodok'])
    receiver=o['DMaterialDna'] if o['mode']>=9 and o['bottom_in_grooves'] else o['dMaterial']
    margin=max(8,3*c,2*insert,2*receiver);length=max(20,4*c+2*press+1)
    slot=straight_fit_cut(margin,margin-g,margin+insert+2*g,margin+length+g,c,g,press,material_kind=o['material_kind'])
    female=box(0,0,2*margin+insert+2*g,2*margin+length).difference(slot)
    male=relieve_external_corners(box(0,0,margin*2,2*margin+length).union(box(-receiver,margin,0,margin+length)),c)
    return [(female,receiver,'ГНЕЗДО'),(male,insert,'ШИП')]


def seam_pair(source,press):
    from round_box import puzzle_seam,seam_joint_plan,seam_dimensions
    o=source['options'];t,c,g=o['dMaterial'],o['dFreza'],o['Zazor'];H=o['visota']
    n=source['round_box']['seam']['count']
    plan=seam_joint_plan(H,o['DMaterialDna'],t,c,g,n,False,o['material_kind'],press)
    dims=seam_dimensions(t,c,g,o['material_kind'],press)
    width=dims['depth']+max(2*t,2*c,12);L=max(1000,10*width)
    wall,m=puzzle_seam(box(0,0,L,H),L,plan['low'],plan['high'],t,c,g,count=n,interference=press,material_kind=o['material_kind'])
    centre=m['centres'][n//2];half=(plan['high']-plan['low'])/(2*n)
    low,high=centre-half,centre+half
    return [(wall.intersection(box(-m['depth']-1,low,width,high)),t,'ГОЛОВКА'),
            (wall.intersection(box(L-width,low,L+1,high)),t,'ЗАХВАТ')]


def bend_sample(source):
    candidates=[p for p in source['parts'] if any(not c['closed'] and not c.get('seam_relief') for c in p['contours'])]
    if not candidates:return None
    part=max(candidates,key=lambda p:sum(not c['closed'] for c in p['contours']))
    boundary=Polygon(next(c['points'] for c in part['contours'] if c['closed'] and not c['hole']),
                     [c['points'] for c in part['contours'] if c['hole']])
    paths=[c for c in part['contours'] if not c['closed'] and not c.get('seam_relief')]
    lines=[LineString(c['points']) for c in paths];settings={k:v for k,v in paths[0].items() if k not in ('points','closed','hole')}
    angle=90 if abs(lines[0].coords[-1][0]-lines[0].coords[0][0])>abs(lines[0].coords[-1][1]-lines[0].coords[0][1]) else 0
    boundary=affinity.rotate(boundary,angle,origin=(0,0));lines=[affinity.rotate(g,angle,origin=(0,0)) for g in lines]
    x0,y0,x1,y1=boundary.bounds;cx,cy=(x0+x1)/2,(y0+y1)/2
    xs=sorted(set(round(g.coords[0][0],5) for g in lines));pitch=min((b-a for a,b in zip(xs,xs[1:]) if b-a>.001),default=10)
    w=min(600,(x1-x0)*.75,max(140,5*pitch));h=min(70,(y1-y0)*.75)
    for _ in range(24):
        region=box(cx-w/2,cy-h/2,cx+w/2,cy+h/2)
        if boundary.buffer(.00001).covers(region):break
        w*=.9;h*=.9
    else:raise ValueError('Не удалось выделить целый участок для пробника гиба.')
    if min(w,h)<10:raise ValueError('Для пробника гиба слишком мало места. Увеличьте гибкую деталь.')
    o=source['options'];web=minimum_web(o['material_kind'],part['thickness']) or 1
    tool=settings.get('cutter',o['dFreza']);free=region.buffer(-(tool/2+web+.002),quad_segs=128)
    strokes=[]
    for line in lines:
        clipped=line.intersection(free)
        strokes.extend([clipped] if clipped.geom_type=='LineString' and clipped.length>.01 else [g for g in getattr(clipped,'geoms',[]) if g.geom_type=='LineString' and g.length>.01])
    if len(set(round(g.coords[0][0],5) for g in strokes))<2:raise ValueError('В пробник не попадают два ряда пропилов. Увеличьте деталь или уменьшите шаг.')
    settings=dict(settings,min_web=web)
    check_flex_cuts(SimpleNamespace(shapes=[SimpleNamespace(geometry=region,strokes=strokes,stroke_settings=settings)]),tool)
    return region,part['thickness'],strokes,settings,part['name']


def build_coupons(source):
    o=source['options'];trials=presets(o);parts=[];cursor=10;y=10;row=0;maxx=10
    if o['dFreza']<=0:raise ValueError('Для физических пробников выберите реальную контурную фрезу.')
    def add(g,thickness,role,label,sample,strokes=(),settings=None):
        nonlocal cursor,y,row,maxx
        if g.geom_type!='Polygon' or not g.is_valid:raise ValueError('Пробник разделён на части: измените параметры соединения.')
        check_profile_access(g,o['dFreza'],'Пробник')
        x0,y0,x1,y1=g.bounds;w,h=x1-x0,y1-y0
        if cursor>10 and cursor+w>650:cursor=10;y+=row+15;row=0
        dx,dy=cursor-x0,y-y0;g=affinity.translate(g,dx,dy)
        contours=[dict(closed=True,hole=False,points=list(g.exterior.coords))]+[dict(closed=True,hole=True,points=list(r.coords)) for r in g.interiors]
        contours += [dict(closed=False,hole=False,points=list(affinity.translate(line,dx,dy).coords),**(settings or {})) for line in strokes]
        index=len(parts)+1
        parts.append(dict(name=f'{index:03d}_{role}',role=role,thickness=thickness,area=g.area,contours=clean_contours(contours),
                          coupon_label=f'{index:03d} {label}',sample=sample))
        cursor+=w+15;maxx=max(maxx,cursor-15);row=max(row,h)
    has_fit=o['mode']!=6
    for trial in trials:
        if has_fit:
            for g,t,name in fit_pair(o,trial['fit']):
                add(g,t,'coupon_fit',f"V{trial['index']} {trial['fit']:g} {name}",trial|dict(kind='straight_fit'))
        if o['mode']>=9:
            for g,t,name in seam_pair(source,trial['seam']):
                add(g,t,'coupon_seam',f"V{trial['index']} {trial['seam']:g} {name}",trial|dict(kind='side_seam'))
    bend=bend_sample(source)
    if bend:
        g,t,lines,settings,original=bend
        add(g,t,'coupon_bend','ГИБ: ВНУТРЕННЯЯ СТОРОНА',dict(kind='bend',source_part=original),lines,settings)
    if not parts:raise ValueError('Для этих параметров нет активного соединения или рисунка гиба.')
    result=dict(ok=True,version=VERSION,options=deepcopy(o),parts=parts,width=maxx+10,height=y+row+10,
                thickness=max(p['thickness'] for p in parts),joint_lock_count=0,
                coupon=dict(source_bundle_id=source['passport']['bundle_id'],presets=trials,has_fit=has_fit,has_seam=o['mode']>=9,has_bend=bool(bend),
                            scope='Прямая проба посадки, производственный боковой стык и выборка рисунка гиба. Не подтверждает удержание целой коробки или точную посадку дуговых панелей.'),
                fit_note='Пробники: три варианта натяга. Сначала проверить посадку и гиб фактического листа.')
    for key in ('profile_selection','automatic_count_adjustment'):
        if key in source:result[key]=source[key]
    return result
