"""Standalone geometry engine for ShipoMaster Aspire 1.12.25.

Adaptation of the supplied ShipoYashchik V2.01 formulas (Ulibka,
Superbizon, alleks67, May 2015). No Corel installation or VBA required.
"""
from pathlib import Path
from types import SimpleNamespace
from math import isfinite, ceil, pi, acos
from copy import deepcopy
import json
import sys
import traceback
import re

from shapely import affinity, make_valid, set_precision
from shapely.geometry import Point, Polygon, LineString, box
from shapely.ops import unary_union
import migrated_geometry as geom
from curved_roof import add_curved_roof
from joint_locks import locked_cut,straight_fit_cut
from cutter_checks import CutterFitError,TOOLS,rectangular_cut_issue,check_flex_cuts,check_profile_access,relieve_external_corners

from version import VERSION
from tool_inventory import available_inventory
from vector_cleanup import clean_points
from material_rules import minimum_web,fit_description
DEFAULTS = dict(material_kind=-1, mode=2, shirina=100, dlinna=200, visota=100, dFreza=4,
    dMaterial=9, DMaterialDna=9, Zazor=0.2, DlinaShipa=20,
    KolPoVisote=3, KolPoShirine=3, KolPoDlinne=3, count_mode=0,
    KolPeregorodokPoDline=0, KolPeregorodokPoShirine=0,
    TolshinaPeregorodok=9, VisotaPeregorodok=100, SmeshenieDno=8,
    SmeshenieKr=3, RazmerPror=100, ProrKolPoShirine=3,
    ProrMezduLin=10, ProrMezduParal=5, ProrRasstOtKraya=50,
    bottom_same=True, lid_removable=False, divider_removable=False, divider_same=True, height_same=True, centered=True,
    RoofRadius=50, RoofThickness=4, BendFactor=0.5,
    radius_auto=True, roof_same=True, roof_hinge=True,
    roof_mount=0, RoofInset=8, RoofOverhang=8,
    KerfRemaining=1, kerf_auto_tolerance=False, kerf_auto_remaining=True, KerfTolerance=0.2, KerfMinWeb=1,
    bottom_in_grooves=False, walls_in_grooves=False, WallBridge=8, roof_cut_type=-1, joint_locks=True, LockInterference=0.1, SeamInterference=0.1,
    KerfToolDiameter=0,kerf_tool_type=0,auto_joints=False,auto_profile_tool=False)

FIELD_NAMES = dict(shirina='Ширина / диаметр',dlinna='Длина',visota='Высота',
    dMaterial='Толщина стенок',DMaterialDna='Толщина дна / крышки',dFreza='Фреза контуров',
    Zazor='Прибавка к пазу с каждой стороны',DlinaShipa='Желаемая длина паза',
    KolPoVisote='Количество по высоте',KolPoDlinne='Количество по длине',KolPoShirine='Количество по ширине / окружности',
    TolshinaPeregorodok='Толщина перегородок',VisotaPeregorodok='Высота перегородок',
    KolPeregorodokPoDline='Перегородки по длине',KolPeregorodokPoShirine='Перегородки по ширине',
    SmeshenieDno='Отступ дна / наружная перемычка',SmeshenieKr='Припуск крышки',
    RazmerPror='Длина области прорезей',ProrKolPoShirine='Количество сегментов прорезей',
    ProrMezduLin='Перемычка между прорезями',ProrMezduParal='Шаг рядов прорезей',
    ProrRasstOtKraya='Отступ области прорезей',RoofRadius='Радиус крышки',RoofThickness='Толщина крышки',
    BendFactor='Коэффициент изгиба K',RoofInset='Перемычка над дуговым пазом',RoofOverhang='Свес крышки',
    KerfRemaining='Оставить наружный слой',KerfTolerance='Допуск огранки дуги',KerfMinWeb='Минимальная ширина ребра',
    KerfToolDiameter='Диаметр фрезы пропилов',LockInterference='Натяг каждого замка',SeamInterference='Натяг бокового стыка',WallBridge='Перемычка стенок',
    mode='Вид ящика',count_mode='Способ расчёта пазов',roof_mount='Крепление крышки',
    roof_cut_type='Вид прорезей',kerf_tool_type='Тип фрезы пропилов')

def input_number(key, value):
    label=FIELD_NAMES.get(key,key)
    text=str(value).strip()
    if not re.fullmatch(r'[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?',text):
        raise ValueError(f'«{label}»: введите число без единиц измерения, например 300 или 0,2.')
    number=float(text.replace(',','.'))
    if not isfinite(number):raise ValueError(f'«{label}»: число слишком большое; введите конечное значение.')
    return number

def polygons(g):
    if g.geom_type == 'Polygon':
        yield g
    elif hasattr(g, 'geoms'):
        for sub in g.geoms:
            yield from polygons(sub)


def area_geometry(g):
    """A machined part contains area; isolated Boolean edges are not stock."""
    if g.geom_type in ('Polygon','MultiPolygon'):return g
    return unary_union(list(polygons(g)))

def lines(g):
    if g.geom_type == 'LineString':
        if g.length > 1e-6:
            yield g
    elif hasattr(g, 'geoms'):
        for sub in g.geoms:
            yield from lines(sub)

class Shape:
    def __init__(self, layer, geometry):
        self.layer, self.geometry, self.Name = layer, geometry, ''
        self.strokes = []
        self.stroke_settings = {}
        self.kind = ''
        layer.shapes.append(self)
        layer.selected = self

    @property
    def LeftX(self): return self.geometry.bounds[0]
    @property
    def BottomY(self): return self.geometry.bounds[1]
    @property
    def SizeWidth(self): return self.geometry.bounds[2] - self.LeftX
    @property
    def SizeHeight(self): return self.geometry.bounds[3] - self.BottomY

    def Rotate(self, degrees):
        center = ((self.LeftX+self.geometry.bounds[2])/2,
                  (self.BottomY+self.geometry.bounds[3])/2)
        self.geometry = affinity.rotate(self.geometry, degrees, origin=center)
        self.strokes = [affinity.rotate(g, degrees, origin=center) for g in self.strokes]
        if hasattr(self,'joint_cuts'):
            self.joint_cuts=[affinity.rotate(g,degrees,origin=center) for g in self.joint_cuts]
        if hasattr(self,'receiver_cuts'):
            self.receiver_cuts=[affinity.rotate(g,degrees,origin=center) for g in self.receiver_cuts]
        if hasattr(self,'release_cuts'):
            self.release_cuts=[affinity.rotate(g,degrees,origin=center) for g in self.release_cuts]

    def _combine(self, target, union=False):
        if not union and self.kind=='rectangle':
            issue=rectangular_cut_issue(self.geometry,target.geometry,self.layer.cutter)
            if issue:self.layer.cut_issues.append(issue)
            if self.layer.receiver_is_closed and getattr(self.layer,'capture_receiver',False):
                a,b,c,d=self.geometry.bounds
                if min(c-a,d-b)<self.layer.cutter+.1-1e-6:
                    self.layer.cut_issues.append(f'Ширина внутреннего паза {min(c-a,d-b):.2f} мм: для фрезы {self.layer.cutter:g} мм нужен паз не уже {self.layer.cutter+.1:.2f} мм. Уменьшите фрезу или увеличьте толщину материала/зазор.')
        if self.geometry.geom_type == 'LineString':
            target.strokes.extend(lines(self.geometry.intersection(target.geometry)))
        else:
            if not union and getattr(self.layer,'capture_cuts',False):
                target.joint_cuts=getattr(target,'joint_cuts',[])+[self.geometry]
                if getattr(self.layer,'capture_receiver',False):
                    target.receiver_cuts=getattr(target,'receiver_cuts',[])+[self.geometry]
            target.geometry = area_geometry(make_valid(target.geometry.union(self.geometry) if union
                                         else target.geometry.difference(self.geometry)))
        self.layer.shapes.remove(self)
        self.layer.selected = target
        if target.geometry.is_empty:
            raise ValueError('Параметры полностью удаляют одну из деталей. Увеличьте размеры или уменьшите шип/фрезу.')
        return target

    def Trim(self, target, *_): return self._combine(target)
    def Weld(self, target, *_): return self._combine(target, True)

class Layer:
    def __init__(self): self.shapes, self.selected = [], None;self.cutter=0;self.cut_issues=[]
    @property
    def receiver_is_closed(self):
        return getattr(self,'capture_cuts',False) and (geom.mode!=5 or getattr(self,'closing_book_cover',False))
    def CreateRectangle(self,x1,y1,x2,y2):
        shape=Shape(self,box(min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2)));shape.kind='rectangle';return shape
    def CloseBookWallSlots(self,bridge):
        # Keep the original mating coordinates; extend only the flexible cover.
        # Replaying full cutters preserves reliefs beyond the old open edges.
        s=self.selected
        cuts=getattr(s,'joint_cuts',[])
        x0,y0,x1,y1=s.geometry.bounds
        from shapely.ops import unary_union
        extent=unary_union(cuts).bounds if cuts else (x0,y0,x1,y1)
        s.geometry=box(min(x0,extent[0])-bridge,min(y0,extent[1])-bridge,
                       max(x1,extent[2])+bridge,max(y1,extent[3])+bridge)
        s.geometry=area_geometry(make_valid(s.geometry.difference(unary_union(cuts))))
        # The bend starts at the SAME X; flexible cuts must span the widened cover.
        geom.F.ProrRasstOtKraya += x0-s.LeftX
    def CreateLockedJoint(self,x0,y0,x1,y1,gap,interference,closed,divider=False):
        target=self.selected
        final_closed=closed or (self.receiver_is_closed and getattr(self,'capture_receiver',False))
        if final_closed and x1-x0<self.cutter+.1-1e-6:
            raise CutterFitError([f'Ширина внутреннего паза {x1-x0:.2f} мм: для фрезы {self.cutter:g} мм нужен паз не уже {self.cutter+.1:.2f} мм. Уменьшите фрезу или увеличьте толщину материала/зазор.'])
        if closed:
            issue=rectangular_cut_issue(box(x0,y0,x1,y1),target.geometry,self.cutter)
            if issue:raise CutterFitError([issue])
        removable=getattr(geom.F,'divider_removable',False) and (divider or target.Name=='Peregorodka')
        material_kind=getattr(self,'material_kind',-1)
        cut=(straight_fit_cut(x0,y0,x1,y1,self.cutter,gap,-max(gap,.05) if removable else interference,closed=final_closed,material_kind=material_kind) if material_kind>=0 or removable else locked_cut(x0,y0,x1,y1,self.cutter,gap,interference,closed=final_closed))
        if getattr(geom.F,'lid_removable',False) and geom.F.mode in (4,7):
            clear=straight_fit_cut(x0,y0,x1,y1,self.cutter,gap,-max(gap,.05),closed=final_closed,material_kind=material_kind)
            target.release_cuts=getattr(target,'release_cuts',[])+[clear]
        if closed and not target.geometry.buffer(1e-6).covers(cut):
            raise CutterFitError(['Разгрузки замков выходят за край детали или соседнего выреза. Увеличьте отступ/размеры детали или выберите меньшую фрезу.'])
        if not removable:
            self.lock_count=getattr(self,'lock_count',0)+2
            target.lock_count=getattr(target,'lock_count',0)+2
        return Shape(self,cut)
    def CreateEllipse(self,x1,y1,x2,y2):
        rx,ry=abs(x2-x1)/2,abs(y2-y1)/2
        radius=max(rx,ry)
        # Circular chords differ from the source curve by no more than 0.001 mm.
        segs=max(24,ceil(pi/(4*acos(max(-1,1-0.001/max(radius,0.001))))))
        g=affinity.scale(Point(0,0).buffer(1,quad_segs=segs),rx,ry,origin=(0,0))
        return Shape(self,affinity.translate(g,(x1+x2)/2,(y1+y2)/2))
    def CreateEllipse2(self,x,y,r,ry=None,*_):
        ry=r if ry is None else ry
        return self.CreateEllipse(x-r,y-ry,x+r,y+ry)
    def CreateReliefEllipse(self,x1,y1,x2,y2):
        # Reliefs require room for cutter-centre motion, not a polygonal
        # circle exactly equal to the swept tool diameter.
        pad=.05 if self.cutter>0 else 0
        return self.CreateEllipse(min(x1,x2)-pad,min(y1,y2)-pad,max(x1,x2)+pad,max(y1,y2)+pad)
    def CreateLineSegment(self,x1,y1,x2,y2):
        return Shape(self,LineString([(x1,y1),(x2,y2)]))

class Selection:
    def __init__(self,layer): self.layer=layer;self.Shapes=self
    @property
    def First(self): return self.layer.selected

def normalize(options):
    opts=DEFAULTS | options
    if 'SeamInterference' not in options:opts['SeamInterference']=opts['LockInterference']
    # Ignore controls which are hidden, inherited or switched off. Do this on a
    # private copy: changing modes must not overwrite the user's saved fields.
    for key,default in DEFAULTS.items():
        if isinstance(default,bool):
            value=opts[key]
            if isinstance(value,str):value=value.strip().lower()
            if value in (True,1,'true','1'):opts[key]=True
            elif value in (False,0,'false','0'):opts[key]=False
            else:raise ValueError('Некорректное состояние переключателя. Выберите его заново: '+key)
    opts['material_kind']=input_number('material_kind',opts['material_kind'])
    if opts['material_kind'] not in (-1,0,1):raise ValueError('Выберите материал: монолитный поликарбонат или фанера.')
    mode=input_number('mode',opts['mode'])
    if mode not in range(12):raise ValueError('Неизвестный вид ящика.')
    if mode not in (4,7,9,10,11):opts['lid_removable']=False
    inactive=set()
    if mode not in (1,3):
        inactive.update(('KolPeregorodokPoDline','KolPeregorodokPoShirine','TolshinaPeregorodok','VisotaPeregorodok'))
    if mode!=8:
        inactive.update(('RoofRadius','RoofThickness','roof_mount','RoofInset','RoofOverhang'))
    if mode not in (8,9,10,11):inactive.update(('BendFactor','roof_cut_type'))
    pattern=input_number('roof_cut_type',opts['roof_cut_type']) if mode in (8,9,10,11) else -1
    mount=input_number('roof_mount',opts['roof_mount']) if mode==8 else 0
    blind=pattern==2 or mode==8 and pattern==-1 and mount==2
    through=mode in (5,6) or mode==8 and (pattern==1 or pattern==-1 and opts['roof_hinge'] and not blind) or mode>=9 and pattern in (-1,1)
    if not blind:
        inactive.update(('KerfRemaining','KerfTolerance','KerfToolDiameter','kerf_tool_type'))
        if not (mode>=9 and through):inactive.add('KerfMinWeb')
    if not through:
        inactive.update(('RazmerPror','ProrKolPoShirine','ProrMezduLin','ProrMezduParal','ProrRasstOtKraya'))
    if mode>=8:inactive.update(('RazmerPror','ProrRasstOtKraya'))
    if mode not in (5,6):inactive.add('SmeshenieKr')
    if opts['material_kind']>=0 and opts['kerf_auto_tolerance']:inactive.add('KerfTolerance')
    if not opts['joint_locks']:inactive.add('LockInterference')
    if mode<9 or not opts['joint_locks']:inactive.add('SeamInterference')
    if not opts['walls_in_grooves'] or mode>=9:inactive.add('WallBridge')
    if not (mode in (2,3,7) or mode==8 and opts['bottom_in_grooves'] or mode>=9 and opts['bottom_in_grooves']):
        inactive.add('SmeshenieDno')
    if opts['bottom_same']:inactive.add('DMaterialDna')
    if opts['divider_same']:inactive.add('TolshinaPeregorodok')
    if opts['height_same']:inactive.add('VisotaPeregorodok')
    if opts['roof_same']:inactive.add('RoofThickness')
    if opts['radius_auto']:inactive.add('RoofRadius')
    if opts['kerf_auto_remaining']:inactive.add('KerfRemaining')
    if opts['centered']:inactive.add('ProrRasstOtKraya')
    if opts['auto_joints']:inactive.add('DlinaShipa')
    if mode==9:inactive.update(('dlinna','KolPoDlinne'))
    if mode==8:
        inactive.add('RoofOverhang' if mount in (0,2) else 'RoofInset')
    for key in inactive:opts[key]=DEFAULTS[key]
    for key,default in DEFAULTS.items():
        if not isinstance(default,bool):opts[key]=input_number(key,opts[key])
    # Export coordinates have six decimal places. Positive dimensional values
    # below that precision otherwise collapse to zero or trigger pathological
    # cutter-offset calculations instead of a useful user-facing rejection.
    for key in ('shirina','dlinna','visota','dMaterial','DMaterialDna','dFreza','DlinaShipa',
                'TolshinaPeregorodok','VisotaPeregorodok','ProrMezduParal','ProrMezduLin','RazmerPror',
                'KerfToolDiameter','KerfRemaining','KerfTolerance','KerfMinWeb','LockInterference','SeamInterference',
                'WallBridge','SmeshenieDno','RoofThickness','RoofRadius','RoofInset','RoofOverhang',
                'ProrRasstOtKraya','SmeshenieKr','Zazor'):
        if 0<opts[key]<1e-6:
            raise ValueError('«'+FIELD_NAMES.get(key,key)+'»: значение меньше точности векторов 0,000001 мм.')
    if mode==9:opts['dlinna']=opts['shirina']
    if opts['bottom_same']:opts['DMaterialDna']=opts['dMaterial']
    if opts['divider_same']:opts['TolshinaPeregorodok']=opts['dMaterial']
    if opts['roof_same']:opts['RoofThickness']=opts['dMaterial']
    if opts['kerf_auto_remaining']:opts['KerfRemaining']=0.15*opts['RoofThickness']
    if opts['radius_auto']:opts['RoofRadius']=opts['shirina']/2
    if opts['height_same']:opts['VisotaPeregorodok']=opts['visota']
    if opts['centered']:opts['ProrRasstOtKraya']=(opts['dlinna']-opts['RazmerPror'])/2
    for key in ['mode','count_mode','roof_mount','roof_cut_type','kerf_tool_type','KolPoVisote','KolPoShirine','KolPoDlinne',
                'KolPeregorodokPoDline','KolPeregorodokPoShirine','ProrKolPoShirine']:
        if opts[key]!=int(opts[key]):raise ValueError('«'+FIELD_NAMES.get(key,key)+'»: требуется целое число.')
        opts[key]=int(opts[key])
    if opts['mode'] not in range(12):raise ValueError('Неизвестный вид ящика.')
    if opts['mode'] in (8,9,10,11) and not 0<=opts['BendFactor']<=1:
        raise ValueError('K должен быть от 0 до 1.')
    if opts['count_mode'] not in (0,1):raise ValueError('Неизвестный режим пазов.')
    if opts['kerf_tool_type'] not in (0,1) or not 0<=opts['KerfToolDiameter']<=100:
        raise ValueError('Проверьте тип и диаметр фрезы для пропилов.')
    for key in ['shirina','dlinna','visota','dMaterial','DMaterialDna','DlinaShipa',
                'TolshinaPeregorodok','VisotaPeregorodok','ProrMezduParal','ProrMezduLin','RazmerPror']:
        if not 0 < opts[key] <= 10000:raise ValueError('«'+FIELD_NAMES.get(key,key)+'»: размер должен быть больше 0 и не более 10000 мм.')
    if not 0<=opts['dFreza']<=100:
        raise ValueError('Диаметр фрезы должен быть от 0 до 100 мм.')
    if not 0<=opts['Zazor']<=1:raise ValueError('Зазор должен быть от 0 до 1 мм.')
    if not 0<opts['SeamInterference']<=.5:raise ValueError('Натяг бокового стыка: больше 0 и не более 0.5 мм.')
    if not 0<opts['LockInterference']<=0.5:raise ValueError('Натяг замка на торец: больше 0 и не более 0.5 мм.')
    for key in ['KolPeregorodokPoDline','KolPeregorodokPoShirine']:
        if not 0<=opts[key]<=20:raise ValueError('Количество перегородок: от 0 до 20.')
    for key in ['KolPoVisote','KolPoShirine','KolPoDlinne','ProrKolPoShirine']:
        if not 1<=opts[key]<=100:raise ValueError('Количество пазов/прорезей: от 1 до 100.')
    if min(opts['shirina'],opts['dlinna'],*(() if mode==6 else (opts['visota'],)))<=2*opts['dMaterial']:
        raise ValueError('Габариты должны быть больше двойной толщины стенок.')
    if (opts['mode'] in (2,3,7) or opts['mode']==8 and opts['bottom_in_grooves']) and not 0<opts['SmeshenieDno']<opts['visota']-opts['DMaterialDna']:
        raise ValueError('Смещение дна должно быть положительным и помещаться по высоте.')
    if opts['mode']==7 and opts['visota'] <= 2*(opts['SmeshenieDno']+opts['DMaterialDna']+opts['Zazor']+opts['dFreza']):
        raise ValueError('Пазы дна и крышки слишком близко: увеличьте высоту или уменьшите смещение.')
    if opts['mode'] in (1,3):
        for count,dim in [('KolPeregorodokPoDline','dlinna'),('KolPeregorodokPoShirine','shirina')]:
            if opts[count]*opts['TolshinaPeregorodok'] >= opts[dim]-2*opts['dMaterial']:
                raise ValueError('Перегородки не помещаются внутри ящика.')
        if opts['VisotaPeregorodok']>opts['visota']:raise ValueError('Перегородки выше стенок ящика.')
    if opts['walls_in_grooves'] and opts['mode']<9 and not max(2,opts['dFreza'])<=opts['WallBridge']<=100:
        raise ValueError('Перемычка стенок: от диаметра фрезы (минимум 2) до 100 мм.')
    if opts['mode'] in (5,6):
        if opts['SmeshenieKr']<0:raise ValueError('Припуск крышки не может быть отрицательным.')
        if opts['mode']==6 and not 0<=opts['ProrRasstOtKraya']<=opts['dlinna']-opts['RazmerPror']:
            raise ValueError('Область гибких прорезей выходит за край прямоугольника.')
        if (opts['ProrKolPoShirine']+1)*opts['ProrMezduLin'] >= opts['shirina']:
            raise ValueError('Перемычки занимают всю ширину. Уменьшите их количество или размер.')
        if opts['RazmerPror']/opts['ProrMezduParal']>1000:
            raise ValueError('Слишком много рядов прорезей (максимум 1000).')
    if opts['mode']==8:
        if opts['roof_cut_type'] not in (-1,0,1,2):
            raise ValueError('Неизвестный рисунок прорезей крыши.')
        if opts['roof_cut_type']==-1:
            opts['roof_cut_type']=2 if opts['roof_mount']==2 else 1 if opts['roof_hinge'] else 0
        if opts['roof_mount']==2:opts['roof_mount']=0  # Migrate the 1.3 combined selector.
        opts['roof_hinge']=opts['roof_cut_type']==1
        if opts['roof_mount'] not in (0,1,2):
            raise ValueError('Неизвестный вариант крепления крыши.')
        if opts['roof_mount'] in (0,2) and not max(2,opts['dFreza'])<=opts['RoofInset']<=100:
            raise ValueError('Перемычка над дуговым пазом: от диаметра фрезы (минимум 2) до 100 мм.')
        if opts['roof_mount']==1 and not max(2,opts['dFreza']+opts['Zazor'])<=opts['RoofOverhang']<=100:
            raise ValueError('Свес накладной крыши: не меньше диаметра фрезы плюс зазор (минимум 2), до 100 мм.')
        if not opts['shirina']/2<=opts['RoofRadius']<=10000:
            raise ValueError(f'Внутренний радиус крышки: от {opts["shirina"]/2:g} до 10000 мм.')
        if not 0<opts['RoofThickness']<=100 or not 0<=opts['BendFactor']<=1:
            raise ValueError('Толщина крышки должна быть положительной до 100 мм; K — от 0 до 1.')
        if opts['roof_cut_type']==2:
            if not 0<opts['KerfRemaining']<opts['RoofThickness']:
                raise ValueError('Остаточный слой должен быть больше нуля и меньше толщины крыши.')
            if not 0<opts['KerfTolerance']<=10 or not 0<opts['KerfMinWeb']<=100:
                raise ValueError('Допуск огранки: до 10 мм; минимальное ребро: до 100 мм; оба больше нуля.')
        if opts['roof_hinge'] and opts['roof_mount']!=2:
            available=opts['dlinna']-2*(opts['dMaterial']+max(2*opts['RoofThickness'],2*opts['dFreza']))
            if available <= (opts['ProrKolPoShirine']+1)*opts['ProrMezduLin']:
                raise ValueError('Прорези крышки не помещаются по длине: уменьшите перемычки/число сегментов или увеличьте длину.')
    if opts['material_kind']>=0:
        # Conservative prototype geometry minima; these are not strength data.
        stock=opts['RoofThickness'] if opts['mode']==8 else opts['DMaterialDna'] if opts['mode'] in (5,6) else opts['dMaterial']
        web=minimum_web(opts['material_kind'],stock)
        if opts['mode'] in (5,6) or opts['mode']==8 and opts['roof_cut_type']==1:
            opts['ProrMezduLin']=max(opts['ProrMezduLin'],opts['dFreza']+web)
            available=(opts['dlinna']-2*(opts['dMaterial']+max(2*opts['RoofThickness'],2*opts['dFreza']))) if opts['mode']==8 else opts['shirina']
            if (opts['ProrKolPoShirine']+1)*opts['ProrMezduLin']>=available:raise ValueError('Перемычки выбранного материала не помещаются: уменьшите число сегментов или увеличьте детали.')
        if opts['mode']>=8 and (blind or mode>=9 and through):opts['KerfMinWeb']=max(opts['KerfMinWeb'],web)
        if mode>=9 and through:opts['ProrMezduLin']=max(opts['ProrMezduLin'],opts['dFreza']+web)
        if through:opts['ProrMezduParal']=max(opts['ProrMezduParal'],opts['dFreza']+web)
    return opts

def _build(options):
    opts=normalize(options)
    if opts['mode'] in (9,10,11):
        from round_box import build_round_box
        return build_round_box(opts)
    layer=Layer()
    layer.capture_cuts=opts['walls_in_grooves']
    layer.cutter=opts['dFreza'];layer.material_kind=opts['material_kind']
    selection=Selection(layer)
    geom.F=SimpleNamespace(**opts,OptionButton1=opts['count_mode']==0,OptionButton2=opts['count_mode']==1)
    geom.mode=2 if opts['mode']==7 else (2 if opts['bottom_in_grooves'] else 0) if opts['mode']==8 else opts['mode']
    geom.DnoVPaz=geom.mode in (2,3)
    geom.DelatKrishku=geom.mode==4
    geom.DelatProrezi=geom.mode in (5,6)
    geom.DelatPeregorodki=geom.mode in (1,3)
    geom.Zazor_vokrug_kvadrata=10
    geom.ActiveLayer=layer
    geom.ActivePage=SimpleNamespace(SizeHeight=0,SizeWidth=0,ActiveLayer=layer)
    geom.ActiveDocument=SimpleNamespace(Selection=selection,SelectionRange=selection)
    geom.Application=SimpleNamespace(Documents=SimpleNamespace(Count=1))
    geom.CommandButton2_Click()
    if layer.capture_cuts and opts['mode']==5:
        # The extended cover must not overlap adjacent parts in the cut layout.
        cursor=0
        for s in layer.shapes:
            dx=cursor-s.LeftX;dy=-s.BottomY
            s.geometry=affinity.translate(s.geometry,dx,dy)
            s.strokes=[affinity.translate(g,dx,dy) for g in s.strokes]
            cursor=s.geometry.bounds[2]+10
    roof_info=add_curved_roof(layer,opts,Shape) if opts['mode']==8 else None
    if layer.cut_issues:raise CutterFitError(layer.cut_issues)
    if opts['mode']==7:
        # Mode 2 has the matching bottom fingers and lower mortises already.
        # Reflect those mortises through each wall's mid-height for the lid.
        for index,s in enumerate(layer.shapes):
            if s.Name=='DNO':continue
            holes=[Polygon(r.coords) for p in polygons(s.geometry) for r in p.interiors]
            if not holes:raise ValueError('Не удалось построить внутренние пазы для крышки.')
            center=((s.geometry.bounds[0]+s.geometry.bounds[2])/2,
                    (s.geometry.bounds[1]+s.geometry.bounds[3])/2)
            for hole in holes:
                if opts['lid_removable']:
                    hole=hole.union(unary_union([c for c in getattr(s,'release_cuts',[]) if c.intersection(hole).area>1e-6]))
                reflected=affinity.scale(hole,xfact=-1 if index in (0,4) else 1,
                                        yfact=1 if index in (0,4) else -1,origin=center)
                s.geometry=make_valid(s.geometry.difference(reflected))
            if opts['joint_locks'] and not opts['lid_removable']:s.lock_count=getattr(s,'lock_count',0)+2*len(holes)
    if layer.capture_cuts and opts['mode'] not in (5,6):
        for s in layer.shapes:
            receivers=getattr(s,'receiver_cuts',[])
            if not receivers:continue
            cuts=getattr(s,'joint_cuts',[])+[Polygon(r) for p in polygons(s.geometry) for r in p.interiors]
            additions=[]
            for cut in receivers:
                if s.geometry.exterior.distance(cut)<opts['WallBridge']-1e-5:
                    x0,y0,x1,y1=cut.bounds;b=opts['WallBridge']
                    additions.append(box(x0-b,y0-b,x1+b,y1+b))
            if additions:
                extended=s.geometry.union(unary_union(additions))
                if opts['dFreza']:
                    radius=opts['dFreza']/2+.05
                    extended=extended.buffer(radius,quad_segs=64).buffer(-radius,quad_segs=64)
                # Replay mating cuts after filleting the expanded outer frame.
                # Their position and the holding bridge remain unchanged.
                s.geometry=make_valid(relieve_external_corners(extended.difference(unary_union(cuts)),opts['dFreza']))
        cursor=0
        for s in layer.shapes:
            dx=cursor-s.LeftX;dy=-s.BottomY
            s.geometry=affinity.translate(s.geometry,dx,dy)
            s.strokes=[affinity.translate(g,dx,dy) for g in s.strokes]
            cursor=s.geometry.bounds[2]+10
    if opts['mode'] in (4,7):
        bottom=next(s for s in layer.shapes if s.Name=='DNO')
        g=bottom.geometry
        if opts['lid_removable']:g=g.difference(unary_union(getattr(bottom,'release_cuts',[])))
        shift=max(s.geometry.bounds[2] for s in layer.shapes)+10-bottom.LeftX
        lid=Shape(layer,affinity.translate(g,shift,0));lid.Name='LID'
        lid.lock_count=0 if opts['lid_removable'] else getattr(bottom,'lock_count',0)
    parts=[]
    for index,s in enumerate(layer.shapes):
        if opts['material_kind']>=0 and s.strokes and s.stroke_settings.get('operation')!='blind_kerf':
            stock=opts['RoofThickness'] if s.Name=='ROOF' else opts['DMaterialDna'] if s.Name=='DNO' or opts['mode']==6 else opts['dMaterial']
            web=minimum_web(opts['material_kind'],stock)
            free=s.geometry.buffer(-(opts['dFreza']/2+web+.002),quad_segs=128)
            s.strokes=[g for stroke in s.strokes for g in lines(stroke.intersection(free)) if g.length>.01]
            if not s.strokes:raise CutterFitError(['После сохранения перемычек не осталось места для прорезей. Увеличьте гибкую деталь или уменьшите фрезу.'])
            s.stroke_settings=dict(operation='through_flex',min_web=web)
        # Remove sub-micron tangencies before rounding contours for Aspire.
        # Otherwise adjoining round-tool envelopes can serialize as a crossing.
        s.geometry=set_precision(s.geometry,0.00001)
        for poly in polygons(s.geometry):
            if poly.area>=1e-5:check_profile_access(poly,opts['dFreza'],f'Деталь {index+1}')
        role='arch_end' if s.Name=='ARCH_END' else 'roof_lock' if s.Name=='ROOF_LOCK' else 'lid' if s.Name in ('ROOF','LID') else 'bottom' if s.Name=='DNO' or opts['mode']==6 else 'divider' if s.Name=='Peregorodka' else 'wall'
        thickness=opts['RoofThickness'] if s.Name=='ROOF' else opts['DMaterialDna'] if role in ('bottom','lid') else opts['TolshinaPeregorodok'] if role=='divider' else opts['dMaterial']
        contours=[]
        for poly in polygons(s.geometry):
            if poly.area<1e-5:continue
            contours.append({'closed':True,'points':list(poly.exterior.coords),'hole':False})
            contours.extend({'closed':True,'points':list(r.coords),'hole':True} for r in poly.interiors)
        contours.extend({'closed':False,'points':list(g.coords),'hole':False,**s.stroke_settings} for stroke in s.strokes for g in lines(stroke))
        if not contours:raise ValueError('Пустая деталь. Проверьте размеры.')
        if len(list(polygons(s.geometry)))>1:
            raise CutterFitError(['Выбранные размеры пазов и разгрузок разделяют деталь на несвязанные куски.'])
        parts.append(dict(name=f'{index+1:03d}_{role}',role=role,thickness=thickness,contours=contours,area=s.geometry.area,joint_lock_count=getattr(s,'lock_count',0)))
    if not parts:raise ValueError('Не создано ни одной детали.')
    coords=[xy for p in parts for c in p['contours'] for xy in c['points']]
    bounds=[min(p[0] for p in coords),min(p[1] for p in coords),max(p[0] for p in coords),max(p[1] for p in coords)]
    # Place every layout completely inside positive sheet coordinates, with a 10 mm margin.
    dx,dy=10-bounds[0],10-bounds[1]
    for part in parts:
        for contour in part['contours']:
            contour['points']=clean_points(((x+dx,y+dy) for x,y in contour['points']),contour['closed'])
        part['contours']=[c for c in part['contours'] if c['points']]
    check_flex_cuts(layer,opts['dFreza'])
    result=dict(ok=True,version=VERSION,options=opts,parts=parts,roof=roof_info,
                joint_lock_count=sum(p['joint_lock_count'] for p in parts),
                width=bounds[2]-bounds[0]+20,height=bounds[3]-bounds[1]+20,
                thickness=max(part['thickness'] for part in parts))
    result['fit_note']=fit_description(result)
    return result

def suggest_kerf_tools(opts,limit=2,inventory=None):
    """Keep all dimensions/fit settings; verify each proposed tool pair fully."""
    selected=opts['KerfToolDiameter'] or opts['dFreza']
    inventory=available_inventory(opts) if inventory is None else inventory
    shape=opts['kerf_tool_type'];profile=opts['dFreza']
    shapes=(shape,1-shape)
    profile_tools={t['diameter']:t for t in inventory['profiles']}
    profiles=([profile] if profile in profile_tools else [])+sorted((d for d in profile_tools if d<profile),reverse=True)
    for outline_tool in profiles:
        found=[]
        for tool_shape in shapes:
            kerf_tools={t['diameter']:t for t in inventory['kerfs'] if t['shape']==tool_shape}
            diameters=list(kerf_tools)
            diameters=sorted(diameters,key=lambda d:(not (tool_shape==0 and d==outline_tool),abs(d-selected),d))
            for diameter in diameters:
                if outline_tool==profile and diameter==selected and tool_shape==shape:continue
                candidate=opts|dict(dFreza=outline_tool,KerfToolDiameter=diameter,kerf_tool_type=tool_shape)
                try:
                    if opts['mode']>=9:
                        from round_box import build_round_box
                        build_round_box(candidate,planning_only=True)
                    _build(candidate)
                except ValueError:continue
                name='Ball Nose' if tool_shape else 'End Mill'
                label=f'Контуры End Mill Ø{outline_tool:g} + пропилы {name} Ø{diameter:g}'
                if inventory['source']=='database':label=f'Контуры {profile_tools[outline_tool]["name"]} + пропилы {kerf_tools[diameter]["name"]}'
                found.append(dict(profile_diameter=outline_tool,kerf_diameter=diameter,kerf_type=tool_shape,
                    profile_name=profile_tools[outline_tool]['name'],kerf_name=kerf_tools[diameter]['name'],
                    inventory_source=inventory['source'],scope=inventory['scope'],label=label,verified=True))
                if len(found)>=limit:return found
        if found:return found
    return []


def _build_request(options):
    if str(options.get('task','')).lower()=='cage':
        from cage_geometry import build_cage
        return build_cage(options)
    raw_auto=options.get('auto_profile_tool',False)
    if raw_auto in (True,1) or isinstance(raw_auto,str) and raw_auto.strip().lower() in ('true','1'):
        from tool_selection import build_with_maximum_profile
        return build_with_maximum_profile(options,normalize,_build)
    opts=normalize(options)
    from tool_selection import build_automatic_counts
    try:return build_automatic_counts(opts,_build)
    except CutterFitError as error:
        inventory=available_inventory(opts)
        if error.role=='kerf':
            suggestions=suggest_kerf_tools(opts,inventory=inventory)
            issues=['Фреза пропилов не подходит при выбранных параметрах.',inventory['note']]
            if suggestions:
                if suggestions[0]['profile_diameter']!=opts['dFreza']:
                    issues.append(f"Для контурной Ø{opts['dFreza']:g} среди проверяемых фрез замены нет. Подойдут пары:")
                else:issues.append('Проверенные варианты без замены контурной фрезы:')
                issues.extend(item['label']+('.' if inventory['source']=='database' else ' мм.') for item in suggestions)
            else:issues.append('Подходящей пары фрез для этих параметров не найдено. Измените допуск, размеры или ручное количество соединений.')
            raise CutterFitError([*issues,*error.issues],role='kerf',kerf_suggestions=suggestions) from error
        diameter=opts['dFreza'];alternatives=[]
        for tool in sorted({t['diameter'] for t in inventory['profiles']}):
            if tool==diameter:continue
            try:_build(opts|{'dFreza':tool});alternatives.append(tool)
            except ValueError:pass
        raise CutterFitError([*error.issues,inventory['note']],diameter,alternatives) from error


def build(options):
    from box_passport import attach_passport
    source=attach_passport(_build_request(options))
    if options.get('task')=='fit_coupons':
        from fit_coupons import build_coupons
        return attach_passport(build_coupons(source))
    return source

def lua(value):
    if value is None:return 'nil'
    if value is True:return 'true'
    if value is False:return 'false'
    if isinstance(value,(int,float)):return repr(value)
    if isinstance(value,str):return json.dumps(value,ensure_ascii=False)
    if isinstance(value,(list,tuple)):return '{'+','.join(lua(v) for v in value)+'}'
    return '{'+','.join('['+lua(str(k))+']='+lua(v) for k,v in value.items())+'}'

def write_dxf(path,parts):
    pairs=[(0,'SECTION'),(2,'HEADER'),(9,'$ACADVER'),(1,'AC1015'),(9,'$INSUNITS'),(70,4),(0,'ENDSEC'),(0,'SECTION'),(2,'ENTITIES')]
    for p in parts:
        for c in p['contours']:
            pts=c['points'][:-1] if c['closed'] else c['points']
            pairs.extend([(0,'LWPOLYLINE'),(8,c.get('layer',p['role'])), (90,len(pts)),(70,int(c['closed']))])
            for x,y in pts:pairs.extend([(10,x),(20,y)])
    pairs.extend([(0,'ENDSEC'),(0,'EOF')])
    Path(path).write_text(''.join(f'{code}\n{value}\n' for code,value in pairs),encoding='ascii')

def machining_instructions(result):
    kerf=(result.get('roof') or result.get('round_box') or {}).get('kerf')
    if not kerf:return ''
    subject='СТЕНКИ' if result.get('round_box') else 'КРЫШИ'
    return (f'ШипоМастер Aspire {VERSION}: НЕСКВОЗНЫЕ ПРОПИЛЫ {subject}\n'
        f'Обрабатывать ВНУТРЕННЮЮ сторону будущего изгиба.\n'
        f'Фактическая толщина детали: {kerf["thickness"]:.4f} мм.\n'
        f'Глубина от обрабатываемой поверхности: {kerf["depth"]:.4f} мм.\n'
        f'Оставить непрорезанный НАРУЖНЫЙ слой: {kerf["remaining"]:.4f} мм.\n'
        f'{"Шаровая фреза Ball Nose" if kerf.get("tool_shape")=="ball_nose" else "Прямая пазовая фреза с плоским торцом"}: диаметр {kerf["cutter"]:g} мм.\n'
        f'Ширина пропила у поверхности: {kerf.get("effective_width",kerf["cutter"]):.4f} мм.\n'
        f'Количество: {kerf["count"]}; шаг центров: {kerf["pitch"]:.4f} мм; ребро: {kerf["rib"]:.4f} мм.\n'
        +(f'Основных проходов: {kerf["main_cut_count"]}; дополнительных у стыка: {kerf["seam_cut_count"]}. Корни замков и торцевые полосы сохранены.\n' if 'seam_cut_count' in kerf else '')
        +f'Слой: {kerf["layer"]}\n'
        f'Траектория ПО ЦЕНТРАЛЬНЫМ ЛИНИЯМ. Start depth = 0; cut depth = {kerf["depth"]:.4f} мм.\n'
        'DXF хранит 2D-векторы и имя слоя; глубина не назначается автоматически.\n'
        'Не объединять этот слой со сквозными прорезями HINGE_CUTS.\n'
        'Внешний контур и соединительные пазы обрабатываются отдельно на полную толщину.\n'
        'Наружная сторона остаётся целой. Фанера: сохранить наружный слой шпона;\n'
        'автооценка 15% толщины — исходная настройка, а не расчёт прочности.\n'
        'Перед основной деталью проверить изгиб и остаточный слой на пробнике из того же листа.\n'
        +('Для Ball Nose профиль канавки учтён. Упругая деформация округлого корня и коэффициент изгиба требуют проверки на материале.\n' if kerf.get('tool_shape')=='ball_nose' else ''))


def main():
    request,output=map(Path,sys.argv[1:3])
    try:
        text=request.read_text(encoding='utf-8-sig')
        opts=dict(line.split('=',1) for line in text.splitlines() if '=' in line)
        export_dir=opts.pop('export_dir','')
        cage_export_dir=opts.pop('cage_export_dir','')
        if opts.get('task') in ('update_check','update_download'):
            from gadget_updates import check_update,download_update
            result=check_update(VERSION) if opts['task']=='update_check' else download_update(VERSION)
        elif opts.get('task')=='save_passport':
            from box_passport import save_passport
            result=save_passport(opts.get('passport_data',''),opts.get('passport_dir',''))
        else:
            result=build(opts)
            if opts.get('task')=='box_assembly':
                from box_assembly import build_box_assembly
                metadata={k:result[k] for k in ('options','round_box','profile_selection','automatic_count_adjustment','passport','passport_json','fit_note') if k in result}
                result=build_box_assembly(result)
                result.update(metadata)
            else:
                from layout_info import add_info
                add_info(result,float(opts.get('info_sheet_width',0)),float(opts.get('info_sheet_height',0)))
        if cage_export_dir:
            if not result.get('cage'):raise ValueError('Экспорт каркаса доступен только для клетки.')
            from cage_export import export_cage
            result['export_path']=export_cage(result,cage_export_dir)
            result['pdf_path']=str(Path(result['export_path'])/'cage_drawings.pdf')
        if export_dir:
            folder=Path(export_dir)
            if not folder.is_dir():raise ValueError('Папка экспорта не существует.')
            from datetime import datetime
            stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            for p in result['parts']:
                write_dxf(folder/f'ShipoMaster_{stamp}_{p["name"]}_{p["thickness"]:g}mm.dxf',[p])
            instructions=machining_instructions(result)
            if instructions:
                (folder/f'ShipoMaster_{stamp}_KERF_DEPTH.txt').write_text(instructions,encoding='utf-8-sig')
            if result.get('passport_json'):
                from box_passport import save_passport
                save_passport(result['passport_json'],folder)
        output.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    except Exception as e:
        result={'ok':False,'error':str(e)}
        if isinstance(e,CutterFitError):result.update(kind='cutter',cutter_options=e.alternatives,cutter_role=e.role,kerf_options=e.kerf_suggestions)
        output.with_suffix('.log').write_text(traceback.format_exc(),encoding='utf-8')
    try:response='return '+lua(result)
    except Exception as e:
        result={'ok':False,'error':'Не удалось подготовить результат для Aspire: '+str(e)}
        output.with_suffix('.log').write_text(traceback.format_exc(),encoding='utf-8')
        response='return '+lua(result)
    output.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    output.write_text(response,encoding='utf-8')

if __name__=='__main__':main()
