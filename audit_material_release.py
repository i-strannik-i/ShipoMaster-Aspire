"""Synthetic material/fit audit. Creates no Aspire jobs and changes no presets."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import product
from pathlib import Path
import json
from geometry_worker import _build
from verify_all_modes import verify
from version import VERSION


def cases():
    common=dict(shirina=200,dlinna=320,visota=140,Zazor=.2,count_mode=1,
                KolPoVisote=3,KolPoDlinne=3,KolPoShirine=3,
                KolPeregorodokPoDline=2,KolPeregorodokPoShirine=1,
                auto_joints=True,kerf_auto_tolerance=True,kerf_auto_remaining=False,
                KerfRemaining=1,kerf_tool_type=1,KerfToolDiameter=6)
    for kind,mode,(stock,cutter) in product((0,1),range(12),((1.5,1),(3,2),(4,3),(6,4),(9,6),(12,6))):
        yield common|dict(material_kind=kind,mode=mode,dMaterial=stock,dFreza=cutter,
                          LockInterference=.03 if kind==0 else .1,SeamInterference=.03 if kind==0 else .1)
    for kind,mode,pattern,closed in product((0,1),(8,9,10,11),(0,1,2),(False,True)):
        yield common|dict(material_kind=kind,mode=mode,dMaterial=3,dFreza=3,
                          roof_cut_type=pattern,bottom_in_grooves=closed,roof_mount=int(closed),
                          walls_in_grooves=closed,SmeshenieDno=5)
    for stock in (3,6):
        yield common|dict(material_kind=0,mode=9,shirina=300,dMaterial=stock,dFreza=4,
                          roof_cut_type=2,KerfToolDiameter=8,bottom_in_grooves=True,SmeshenieDno=5)


def check(options):
    try:
        result=_build(options);verify(result)
        return dict(options=options,status='ok',parts=len(result['parts']))
    except ValueError as e:
        return dict(options=options,status='rejected',error=str(e))
    except Exception as e:
        return dict(options=options,status='FAILED',error=repr(e))


if __name__=='__main__':
    inputs=list(cases());rows=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for future in as_completed([pool.submit(check,o) for o in inputs]):
            rows.append(future.result())
            if len(rows)%25==0:print(f'{len(rows)}/{len(inputs)} checked',flush=True)
    rows.sort(key=lambda r:json.dumps(r['options'],sort_keys=True))
    summary=dict(version=VERSION,cases=len(rows),**{s:sum(r['status']==s for r in rows) for s in ('ok','rejected','FAILED')})
    out=Path('development/material_release_audit.json');out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(dict(summary=summary,cases=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    print(summary,flush=True)
    if summary['FAILED']:raise SystemExit(1)
