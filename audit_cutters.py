"""Exhaustive selected-parameter matrix; independent processes isolate legacy globals."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from itertools import product
import json
from pathlib import Path
import time

from geometry_worker import _build
from cutter_checks import CutterFitError
from verify_all_modes import verify
from version import VERSION


def cases():
    common=dict(shirina=200,dlinna=300,visota=140,
                KolPeregorodokPoDline=2,KolPeregorodokPoShirine=1)
    for mode,t,d,count,walls,locks in product(range(8),(3,4,6,9),(2,3,4,6),range(2),range(2),range(2)):
        yield dict(common,mode=mode,dMaterial=t,dFreza=d,count_mode=count,
                   walls_in_grooves=bool(walls),joint_locks=bool(locks))
    for t,d,count,mount,pattern,bottom in product((3,4,6,9),(2,3,4,6),range(2),range(2),range(3),range(2)):
        yield dict(common,mode=8,dMaterial=t,dFreza=d,count_mode=count,
                   roof_mount=mount,roof_cut_type=pattern,bottom_in_grooves=bool(bottom),joint_locks=count==0)
    for d,mount,pattern,bottom in product((2,3,4,6),range(2),range(3),range(2)):
        yield dict(common,mode=8,dMaterial=max(3,d),dFreza=d,roof_mount=mount,
                   roof_cut_type=pattern,bottom_in_grooves=bool(bottom),walls_in_grooves=True)
    for mode in (9,10,11):
        for W,L in ([(200,200)] if mode==9 else [(200,300),(300,200)]):
            for t,d,count,pattern,bottom in product((3,4,6,9),(2,3,4,6),range(2),range(3),range(2)):
                yield dict(mode=mode,shirina=W,dlinna=L,visota=140,dMaterial=t,dFreza=d,
                           count_mode=count,roof_cut_type=pattern,bottom_in_grooves=bool(bottom))


def extra_kerf_cases():
    for mode,W,L in ((9,300,300),(10,200,300),(10,300,200),(11,200,300),(11,300,200)):
        for t,diameter,shape,bottom,tolerance in product((3,4,6,9),(2,3,4,6,8,10),(0,1),range(2),(.2,2)):
            if shape==0 and diameter not in (2,3,4,6) or shape==1 and diameter not in (6,8,10):continue
            yield dict(mode=mode,shirina=W,dlinna=L,visota=200,dMaterial=t,dFreza=3,
                       roof_cut_type=2,kerf_auto_remaining=False,KerfRemaining=1,
                       KerfToolDiameter=diameter,kerf_tool_type=shape,bottom_in_grooves=bool(bottom),KerfTolerance=tolerance)


def audit(options):
    case=dict(options=options)
    try:
        result=_build(options)
        verify(result)
        if options['mode']>=9:
            from round_box import outline_for_mode
            o=result['options']
            inset=o['SmeshenieDno']+o['Zazor']+o['dFreza']/2 if o['bottom_in_grooves'] else 0
            from math import pi
            from round_box import BendPath,seam_dimensions
            outer=outline_for_mode(o['mode'],o['shirina'],o['dlinna']).buffer(-inset)
            k=result['round_box'].get('kerf')
            solid=(1-o['BendFactor'])*o['dMaterial']
            skin=(1-o['BendFactor'])*(k['remaining'] if k else o['dMaterial'])
            land=seam_dimensions(o['dMaterial'],o['dFreza'],o['Zazor'])['land'] if k else 0
            path=BendPath(o['mode'],outer,o['shirina'],o['dlinna'],o['shirina']/2-inset,solid,skin,land)
            assert abs(result['round_box']['developed_length']-path.length)<.001,'Neutral path mismatch'
            if o['mode']==9:
                rs=o['shirina']/2-inset-solid;rk=o['shirina']/2-inset-skin
                expected=2*land+(2*pi-2*land/rs)*rk
                assert abs(path.length-expected)<1e-6,'Independent circle arc mismatch'
            if k:
                assert k['facet_error']<=k['tolerance']+1e-6,'Final kerf pitch exceeds facet tolerance'
                assert k['closure'] is None or k['closure']<=k['effective_width']+1e-6,'Final kerf pitch closes before required bend'
                assert abs(k['depth']+k['remaining']-o['dMaterial'])<1e-6
                assert k['rib']>=o['KerfMinWeb']-1e-6
                assert abs(k['cutter']-(o['KerfToolDiameter'] or o['dFreza']))<1e-6
                from shapely.geometry import LineString,box
                from shapely.ops import unary_union
                m=result['round_box'];part=result['parts'][0];C=m['developed_length'];pitch=C/m['tab_count']
                root=(o['dFreza']/2+.05)*(1-1/2**.5)
                bands=m['bands'] if o['bottom_in_grooves'] else [(j*pitch-pitch/4,j*pitch+pitch/4) for j in range(m['tab_count']+1)]
                end=o['DMaterialDna']+(0 if o['bottom_in_grooves'] else o['Zazor'])+root+o['KerfMinWeb']
                guards=unary_union([g for a,b in bands for g in (box(a,0,b,end),box(a,o['visota']-end,b,o['visota']))])
                lines=[LineString([(x-part['origin'][0],y-part['origin'][1]) for x,y in c['points']]) for c in part['contours'] if not c['closed']]
                for line in lines:
                    assert line.buffer(k['cutter']/2).intersection(guards).area<1e-5,'Cutter footprint cuts joint/root'
                seam=m['seam'];margin=max(o['dMaterial'],o['dFreza'],o['KerfMinWeb'])
                seam_guards=[]
                if o['bottom_in_grooves']:
                    for a,b in bands:
                        seam_guards.extend((box(a-root,0,b+root,end),box(a-root,o['visota']-end,b+root,o['visota'])))
                seam_guards.extend((box(-100,-100,k.get('seam_root_width',seam['land']-seam['depth']),o['visota']+100),
                                    box(C-k.get('seam_receiver_width',seam['land']),-100,C+100,o['visota']+100)))
                seam_guard=unary_union(seam_guards)
                for c in part['contours']:
                    if not c.get('seam_relief'):continue
                    line=LineString([(x-part['origin'][0],y-part['origin'][1]) for x,y in c['points']])
                    assert line.buffer(k['cutter']/2).intersection(seam_guard).area<1e-5,'Seam cutter cuts reinforcing band'
                phase=0 if o['bottom_in_grooves'] else pitch/2
                for j in range(m['tab_count']):
                    x=j*pitch+phase
                    if k['cut_zone_start']+k['cutter']/2+.05<x<k['cut_zone_end']-k['cutter']/2-.05:
                        expected_height=o['visota']-2*(o['DMaterialDna']+(0 if o['bottom_in_grooves'] else o['Zazor']))
                        # Press-relief profiles are simplified at 0.0002 mm;
                        # allow sub-micron endpoint shifts after clipping.
                        assert any(abs(line.coords[0][0]-x)<1e-5 and line.length>=expected_height-.001 for line in lines),'Missing centred recess kerf'

        case.update(status='ok',parts=len(result['parts']))
    except CutterFitError as error:
        # A failing contour-access audit is a geometry defect to fix, not an
        # expected rejection of an over-wide cutter or impossible kerf spacing.
        defect=any('не достигает разгрузок' in s or 'не обходит внутренний паз' in s or 'разделяют деталь' in s or 'Полоса фрезы пропилов заходит' in s or 'усиление замка стыка' in s for s in error.issues)
        case.update(status='FAILED' if defect else 'rejected',reason=str(error))
    except Exception as error:
        case.update(status='FAILED',reason=repr(error))
    return case


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=3)
    parser.add_argument('--output',default='development/all_cutters_audit.json')
    parser.add_argument('--round-only',action='store_true')
    args=parser.parse_args();todo=[o for o in list(cases())+list(extra_kerf_cases()) if not args.round_only or o['mode']>=9];results=[];started=time.monotonic();last=started
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures=[pool.submit(audit,o) for o in todo]
        for future in as_completed(futures):
            result=future.result();results.append(result)
            if result['status']=='FAILED':print('FAILED '+json.dumps(result,ensure_ascii=False),flush=True)
            now=time.monotonic()
            if now-last>=15 or len(results)==len(todo):
                counts={s:sum(c['status']==s for c in results) for s in ('ok','rejected','FAILED')}
                print(f'{len(results)}/{len(todo)} {counts} elapsed={now-started:.0f}s',flush=True);last=now
    report=dict(version=VERSION,tools=[2,3,4,6],materials=[3,4,6,9],modes=sorted({o['mode'] for o in todo}),
                elapsed_seconds=round(time.monotonic()-started,2),counts=counts,cases=results)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(path.resolve(),flush=True)
    if counts['FAILED']:raise SystemExit(1)


if __name__=='__main__':main()
