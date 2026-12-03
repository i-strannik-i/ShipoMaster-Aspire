"""Read-only material-sensitivity audit for modes 0..8; never changes CAD or presets."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import hashlib,json
from geometry_worker import _build
from verify_all_modes import verify
from version import VERSION

def cases():
 common=dict(shirina=200,dlinna=320,visota=140,Zazor=.2,count_mode=1,KolPoVisote=3,KolPoDlinne=3,KolPoShirine=3,KolPeregorodokPoDline=2,KolPeregorodokPoShirine=1)
 for mode in range(9):
  for t,c in ((3,3),(6,4),(9,4)):
   yield dict(common,mode=mode,dMaterial=t,dFreza=c)
 for mode in (1,3):
  for t in (3,6):
   for divider in (2,4):
    yield dict(common,mode=mode,dMaterial=t,dFreza=2,divider_same=False,TolshinaPeregorodok=divider,height_same=False,VisotaPeregorodok=80)
 for pattern in (0,1,2):
  for mount in (0,1):
   yield dict(common,mode=8,dMaterial=3,dFreza=3,roof_cut_type=pattern,roof_mount=mount,KerfTolerance=.5,kerf_auto_remaining=False,KerfRemaining=1,KerfToolDiameter=6,kerf_tool_type=1)
 for step in (3,6,12):
  yield dict(common,mode=6,dMaterial=3,dFreza=2,ProrMezduParal=step,ProrMezduLin=3)

def check(o):
 rows=[]
 for kind in (0,1):
  try:
   r=_build(o|dict(material_kind=kind));verify(r)
   encoded=json.dumps(dict(parts=r['parts'],roof=r.get('roof')),sort_keys=True,ensure_ascii=False).encode()
   rows.append(dict(material=kind,status='ok',sha256=hashlib.sha256(encoded).hexdigest(),parts=len(r['parts']),roles=sorted(set(p['role'] for p in r['parts'])),strokes=sum(not c['closed'] for p in r['parts'] for c in p['contours']),locks=r.get('joint_lock_count',0)))
  except ValueError as e:rows.append(dict(material=kind,status='rejected',error=str(e)))
  except Exception as e:rows.append(dict(material=kind,status='FAILED',error=repr(e)))
 same=rows[0]['status']==rows[1]['status'] and (rows[0].get('sha256')==rows[1].get('sha256') if rows[0]['status']=='ok' else rows[0].get('error')==rows[1].get('error'))
 return dict(options=o,results=rows,material_changes_geometry=not same)

if __name__=='__main__':
 inputs=list(cases());rows=[]
 with ProcessPoolExecutor(max_workers=4) as pool:
  for f in as_completed([pool.submit(check,o) for o in inputs]):
   rows.append(f.result())
   if len(rows)%10==0:print(f'{len(rows)}/{len(inputs)} checked',flush=True)
 rows.sort(key=lambda r:(r['options']['mode'],json.dumps(r['options'],sort_keys=True)))
 summary=dict(version=VERSION,pairs=len(rows),builds=2*len(rows),accepted=sum(r['status']=='ok' for c in rows for r in c['results']),rejected=sum(r['status']=='rejected' for c in rows for r in c['results']),failed=sum(r['status']=='FAILED' for c in rows for r in c['results']),material_sensitive_pairs=sum(c['material_changes_geometry'] for c in rows))
 out=Path('development/remaining_materials_audit.json');out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(dict(summary=summary,cases=rows),ensure_ascii=False,indent=2),encoding='utf-8');print(summary,flush=True)
 if summary['failed']:raise SystemExit(1)
