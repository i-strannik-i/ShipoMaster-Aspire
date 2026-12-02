"""Broad material/panel/cutter audit with independent assembled-width checks."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from itertools import product
import json
from math import isfinite,pi
from pathlib import Path
import random
import time

# Import the whole geometry graph before accepting tasks. A baseline run must
# never lazily load half of a subsequently edited implementation.
import round_box,curved_roof,joint_locks,kerf_bending,migrated_geometry
from geometry_worker import _build
from cutter_checks import CutterFitError
from verify_all_modes import verify
from shapely.geometry import Polygon,LineString,Point
from shapely import affinity
from version import VERSION

THICKNESSES=(.1,.5,1,1.5,2,2.7,3,3.2,4,5,6,8,9,10,12,15,18,20,25,30,40,50,75,100,250,1000)


def base(mode,t,cutter):
    return dict(mode=mode,dMaterial=t,dFreza=cutter,shirina=min(10000,max(240,20*t)),
        dlinna=min(10000,max(360,30*t)),visota=min(10000,max(180,12*t)),
        DlinaShipa=max(20,2.5*t,3*cutter),Zazor=min(1,max(.05,(cutter+.1-t)/2)),
        SmeshenieDno=max(8,t+2*cutter),WallBridge=max(8,cutter),RoofInset=max(8,cutter),
        RoofOverhang=max(8,cutter+1),joint_locks=True,LockInterference=min(.1,t/5),
        KolPeregorodokPoDline=1,KolPeregorodokPoShirine=1,KerfTolerance=2,
        ProrMezduParal=max(8,2*cutter+1),ProrMezduLin=max(3,cutter+1))


def cases():
    for mode,t,cutter in product(range(12),THICKNESSES,(2,3,4,6)):
        o=base(mode,t,cutter);index=THICKNESSES.index(t)
        o.update(walls_in_grooves=bool((index+cutter)%2),bottom_in_grooves=bool((index+cutter)%2),
            roof_cut_type=(index+cutter)%3,roof_mount=(index+cutter)%2,joint_locks=bool((index+cutter)%2))
        yield 'thickness',o
    for mode,wall,panel in product(range(12),(2.7,3,4,6,9,18),(1,2.7,3,4,6,9,12)):
        o=base(mode,wall,2 if min(wall,panel)<3 else 3)
        o.update(bottom_same=False,DMaterialDna=panel,bottom_in_grooves=True,
            divider_same=False,TolshinaPeregorodok=panel,roof_same=False,RoofThickness=panel,
            roof_cut_type=0,count_mode=1,KolPoVisote=2,KolPoDlinne=3,KolPoShirine=8)
        yield 'different_panels',o
    for mode,t,tool,remaining in product((8,9,10,11),(.8,1.5,2.7,3.2,5,8,12,18,25,40),
            ((2,0),(3,0),(4,0),(6,0),(6,1),(8,1),(10,1)),(.15,.65)):
        o=base(mode,t,2 if t<3 else 3)
        o.update(roof_cut_type=2,kerf_auto_remaining=False,KerfRemaining=t*remaining,
            KerfToolDiameter=tool[0],kerf_tool_type=tool[1],bottom_in_grooves=remaining<.5,
            auto_joints=True,count_mode=1,KolPoShirine=20,KerfMinWeb=max(.1,t/10))
        yield 'blind_profiles',o
    rng=random.Random(20261128)
    for i in range(240):
        t=round(10**rng.uniform(-1,2),4);mode=i%12;cutter=rng.choice((1,1.5,2,2.5,3,3.175,4,4.2,6,6.35,8,10))
        o=base(mode,t,cutter)
        o.update(bottom_same=False,DMaterialDna=round(t*rng.choice((.5,.8,1,1.5,2)),4),
            Zazor=rng.choice((0,.01,.05,.2,.55,1)),joint_locks=bool(i%2),
            LockInterference=rng.choice((.01,.05,.1,.2,.5)),bottom_in_grooves=bool(i%2),
            roof_cut_type=i%3,BendFactor=rng.choice((0,.25,.5,.75,1)),
            count_mode=i%2,KolPoVisote=rng.randint(1,10),KolPoDlinne=rng.randint(1,10),KolPoShirine=rng.randint(3,40))
        yield 'seeded_fractional',o


def check_result(result):
    verify(result)
    for p in result['parts']:
        assert isfinite(p['thickness']) and p['thickness']>0,'Invalid material thickness'
        for c in p['contours']:
            assert all(isfinite(v) for xy in c['points'] for v in xy),'Nonfinite vector'
            assert all(a!=b for a,b in zip(c['points'],c['points'][1:])),'Duplicate consecutive nodes'
    if 'round_box' not in result:return
    o=result['options'];m=result['round_box'];wall=result['parts'][0];C=m['developed_length']
    outer=next(c for c in wall['contours'] if c['closed'] and not c['hole'])
    assert abs(max(x-wall['origin'][0] for x,y in outer['points'])-(C-m['seam']['receiver_setback']))<3e-6,'Receiver face peak or wrong clearance'
    kerf=m.get('kerf')
    if kerf:
        assert abs(kerf['depth']+kerf['remaining']-o['dMaterial'])<1e-6,'Wrong blind depth/skin'
        assert kerf['facet_error']<=kerf['tolerance']+1e-6,'Facet tolerance exceeded'
        assert kerf['rib']>=o['KerfMinWeb']-1e-6,'Insufficient kerf web'
        assert kerf['closure'] is None or kerf['closure']<=kerf['effective_width']+1e-6,'Kerf closes too early'
    if not o['bottom_in_grooves']:return
    panel=result['parts'][1]
    holes=[affinity.translate(Polygon(c['points']),-panel['origin'][0],-panel['origin'][1])
        for c in panel['contours'] if c['closed'] and c['hole']]
    assert len(holes)==m['tab_count'],'Lost or merged panel slots'
    outline=round_box.outline_for_mode(o['mode'],o['shirina'],o['dlinna']).buffer(-m['wall_edge_inset'])
    path=round_box.BendPath(o['mode'],outline,o['shirina'],o['dlinna'],o['shirina']/2-m['wall_edge_inset'],
        (1-o['BendFactor'])*o['dMaterial'],m['neutral_offset']-m['wall_edge_inset'],m['neutral_transition_land'])
    a,b=m['bands'][len(m['bands'])//2];p,tangent,normal,offset=path.frame((a+b)/2)
    target=Point(p[0]+(offset-o['dMaterial']/2)*normal[0],p[1]+(offset-o['dMaterial']/2)*normal[1])
    hole=min(holes,key=lambda h:h.distance(target));reach=4*max(o['dMaterial'],o['dFreza'],1)+4
    line=LineString([(target.x-reach*normal[0],target.y-reach*normal[1]),(target.x+reach*normal[0],target.y+reach*normal[1])])
    section=hole.intersection(line)
    assert abs(section.length-(o['dMaterial']+2*o['Zazor']))<.02,'Assembled panel slot has wrong material width'


def audit(item):
    group,o=item;started=time.monotonic();row=dict(group=group,options=o)
    try:
        r=_build(o);check_result(r);row.update(status='ok',parts=len(r['parts']))
    except CutterFitError as e:
        row.update(status='rejected',kind='cutter',reason=str(e))
    except ValueError as e:
        # A handled design restriction is recorded, not counted as success.
        row.update(status='rejected',kind='constraint',reason=str(e))
    except Exception as e:
        row.update(status='FAILED',kind=type(e).__name__,reason=str(e))
    row['seconds']=round(time.monotonic()-started,3)
    return row


def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=6)
    p.add_argument('--output',default='development/extended_audit.json');a=p.parse_args()
    todo=list(cases());rows=[];started=time.monotonic();last=started;out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    print('Extended cases:',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(audit,o) for o in todo]
        for f in as_completed(futures):
            row=f.result();rows.append(row)
            if row['status']=='FAILED':print('FAILED '+json.dumps(row,ensure_ascii=False),flush=True)
            now=time.monotonic()
            if now-last>=15 or len(rows)==len(todo):
                counts={s:sum(r['status']==s for r in rows) for s in ('ok','rejected','FAILED')}
                print(f'{len(rows)}/{len(todo)} {counts} elapsed={now-started:.0f}s',flush=True);last=now
                out.write_text(json.dumps(dict(version=VERSION,thicknesses=THICKNESSES,counts=counts,
                    elapsed_seconds=round(now-started,2),cases=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    if counts['FAILED']:raise SystemExit(1)


if __name__=='__main__':main()
