"""Largest compatible real profile cutter, bounded by mating-slot stock."""
from math import pi,sqrt,floor
from tool_inventory import database_inventory
from cutter_checks import CutterFitError


def build_automatic_counts(options,build_geometry):
    """A fast count suggestion is provisional until cutter access passes."""
    try:return build_geometry(options)
    except CutterFitError as original:
        if (not options.get('auto_joints') or options['mode']>=9 or options['count_mode']!=1
                or original.role!='profile'
                or not any('не достигает разгрузок' in issue or 'не обходит внутренний паз' in issue for issue in original.issues)):
            raise
        keys=('KolPoVisote','KolPoDlinne','KolPoShirine');seen=set()
        for factor in (.9,.75,.5,.25,.1):
            counts=tuple(max(1,round(options[k]*factor)) for k in keys)
            if counts in seen:continue
            seen.add(counts);candidate=options|dict(zip(keys,counts))
            try:result=build_geometry(candidate)
            except ValueError:continue
            result['automatic_count_adjustment']=dict(previous={k:options[k] for k in keys},selected=dict(zip(keys,counts)))
            return result
        raise original


def joint_stocks(o):
    mode=o['mode']
    if mode==6:return [('Деталь',o['DMaterialDna'])]
    stocks=[('Стенки',o['dMaterial'])]
    if mode<9 or not o['bottom_in_grooves']:stocks.append(('Дно / крышка',o['DMaterialDna']))
    if mode in (1,3) and (o['KolPeregorodokPoDline'] or o['KolPeregorodokPoShirine']):
        stocks.append(('Перегородки',o['TolshinaPeregorodok']))
    if mode==8 and o['roof_mount']==0:stocks.append(('Изогнутая крышка',o['RoofThickness']))
    return stocks


def suggest_joint_counts(o):
    """Keep the native fast suggestion and the worker's candidate in agreement."""
    if o['mode']==6:return dict(KolPoVisote=1,KolPoDlinne=1,KolPoShirine=1,count_mode=1)
    t,c,g=o['dMaterial'],o['dFreza'],o['Zazor'];bottom=o['DMaterialDna']
    minimum=max(t,2*c+2*g);target=max(2*t,3*c+2*g);counts={}
    for axis,key in [('visota','KolPoVisote'),('dlinna','KolPoDlinne'),('shirina','KolPoShirine')]:
        span=o['shirina'] if o['mode']==9 and axis=='dlinna' else o[axis]
        if o['mode']>=9 and axis=='shirina':
            k=o['BendFactor'];edge=o['SmeshenieDno']+g+c/2 if o['bottom_in_grooves'] else 0
            w,l=o['shirina'],o['dlinna'];a,b=w/2,l/2
            if o['mode']==9:span=2*pi*(w/2-edge-t+k*t)
            else:
                h=((a-b)/(a+b))**2
                span=pi*(a+b)*(1+3*h/(10+sqrt(4-3*h))) if o['mode']==10 else 2*abs(w-l)+pi*min(w,l)
                span-=2*pi*(edge+(1-k)*t)
            if o['roof_cut_type']==2:
                remaining=.15*t if o['kerf_auto_remaining'] else o['KerfRemaining']
                if 0<remaining<t:
                    small,large=min(w,l)/2,max(w,l)/2
                    head_depth=max(c+2*g,t,c+.1)
                    depth=max(3*t,3*c+2*g,head_depth+c+.1);land=depth+max(2*t,2*c)
                    radius=(large*large/small if o['mode']==10 else small)-edge-(1-k)*t
                    if radius>0:
                        turn=2*max(0,land-abs(w-l)/2)/radius if o['mode']==11 else 2*land/radius
                        span+=(1-k)*(t-remaining)*(2*pi-turn)
        if axis=='visota':
            if o['mode'] in (0,1) or o['mode']==8 and not o['bottom_in_grooves']:span-=bottom
            if o['mode']==4:span-=2*bottom
        limit=min(100,floor((span/minimum-1)/2))
        if o['mode']>=9 and axis=='visota':
            neck=max(2*t,2*c+2*g);head=neck+2*max(c+g,t)
            usable=span-2*(bottom+g+c)
            limit=min(limit,floor((usable+1e-9)/(head+c+max(.1,2*g))))
        if limit<1:raise ValueError('Не помещается соединение: увеличьте габарит или выберите меньшую фрезу.')
        counts[key]=min(range(1,limit+1),key=lambda n:abs(span/(2*n+1)-target))
    return counts|dict(count_mode=1)


def build_with_maximum_profile(options,normalize,build_geometry):
    if options.get('tool_inventory_mode')!='database':
        raise ValueError('Для автоподбора выберите фрезу из нужного набора Tool Database.')
    inventory=database_inventory(options)
    if not inventory['profiles']:raise ValueError(inventory['note'])
    incoming=options|dict(dFreza=0)
    auto_counts=options.get('auto_joints',False)
    if auto_counts in (True,1) or isinstance(auto_counts,str) and auto_counts.strip().lower() in ('true','1'):
        # Disabled manual controls can retain invalid text from an earlier edit.
        # Their values must not prevent automatic count calculation.
        incoming.update(count_mode=1,KolPoVisote=3,KolPoDlinne=3,KolPoShirine=3)
    base=normalize(incoming)
    stocks=joint_stocks(base);limit=min(t for label,t in stocks)
    candidates=sorted((t for t in inventory['profiles'] if t['diameter']<=limit+1e-8),key=lambda t:-t['diameter'])
    if not candidates:
        raise ValueError(f'В наборе «{inventory["scope"]}» нет End Mill диаметром не больше {limit:g} мм. Выберите другой набор или меньшую фрезу.')
    attempts=[]
    for tool in candidates:
        diameter=tool['diameter'];gap=max(base['Zazor'],max(0,(diameter+.1-limit)/2))
        candidate=base|dict(dFreza=diameter,Zazor=gap,profile_geometry_id=tool['geometry_id'])
        for name,value in tool['parameters'].items():candidate['profile_'+('stepdown' if name=='stepdown_mm' else name)]=value
        try:
            candidate=normalize(candidate)
            if candidate['auto_joints']:candidate.update(suggest_joint_counts(candidate))
            result=build_automatic_counts(candidate,build_geometry)
        except ValueError as error:
            attempts.append(dict(diameter=diameter,reason=str(error)));continue
        result['profile_selection']=tool|dict(stock_limit=limit,stocks=stocks,required_gap=max(0,(diameter+.1-limit)/2),
            effective_gap=gap,previous_diameter=float(str(options['dFreza']).replace(',','.')),attempts=attempts)
        return result
    raise CutterFitError([f'Автоподбор: в наборе «{inventory["scope"]}» нет подходящей фрезы до {limit:g} мм для текущих параметров.',
        *[f'Ø{a["diameter"]:g}: {a["reason"].splitlines()[0]}' for a in attempts]],role='profile')
