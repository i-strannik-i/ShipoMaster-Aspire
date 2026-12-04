"""Deterministic, translation-independent identity for a computed box kit."""
import hashlib
import json
import re
from pathlib import Path
from version import VERSION


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def attach_passport(result):
    if result.get('cage'):return result
    from geometry_worker import DEFAULTS
    settings={k:result['options'][k] for k in DEFAULTS}
    records=[]
    for part in result['parts']:
        points=[p for c in part['contours'] if c['closed'] and not c.get('hole') for p in c['points']]
        x0=min(x for x,y in points);y0=min(y for x,y in points)
        contours=[]
        for c in part['contours']:
            contours.append(c|dict(points=[[round(x-x0,6)+0.,round(y-y0,6)+0.] for x,y in c['points']]))
        digest=hashlib.sha256(encoded(contours).encode()).hexdigest()
        records.append(dict(name=part['name'],role=part['role'],thickness=part['thickness'],
                            width=round(max(x for x,y in points)-x0,6),height=round(max(y for x,y in points)-y0,6),
                            geometry_sha256=digest,sample=part.get('sample'),
                            operations=[{k:v for k,v in c.items() if k!='points'} for c in part['contours'] if not c['closed']][:1]))
    identity=dict(schema=1,engine_version=VERSION,settings=settings,parts=records,
                  coupon=result.get('coupon'))
    identity.update(fit_note=result.get('fit_note',''),
                           units='mm',material='Монолитный поликарбонат' if settings['material_kind']==0 else 'Фанера' if settings['material_kind']==1 else 'Совместимый прежний профиль',
                           tools=dict(profile_diameter=settings['dFreza'],kerf_diameter=settings['KerfToolDiameter'] or settings['dFreza'],kerf_type=settings['kerf_tool_type']),
                           limitations='Геометрический паспорт; усилие удержания и ресурс не определены. Ручные изменения векторов после создания не отслеживаются.')
    digest=hashlib.sha256(encoded(identity).encode()).hexdigest()
    passport=identity|dict(bundle_id='SM-'+digest[:12].upper(),content_sha256=digest)
    result['passport']=passport
    result['passport_json']=encoded(passport)
    return result


def save_passport(data, folder):
    passport=json.loads(data)
    if not isinstance(passport,dict) or not re.fullmatch(r'SM-[A-F0-9]{12}',str(passport.get('bundle_id',''))):
        raise ValueError('Некорректный паспорт комплекта. Создайте комплект заново.')
    identity={k:v for k,v in passport.items() if k not in ('bundle_id','content_sha256')}
    digest=hashlib.sha256(encoded(identity).encode()).hexdigest()
    if digest!=passport.get('content_sha256') or passport['bundle_id']!='SM-'+digest[:12].upper():
        raise ValueError('Содержимое паспорта изменено или повреждено. Создайте комплект заново.')
    directory=Path(folder)
    if not directory.is_dir():raise ValueError('Выберите существующую папку для паспорта.')
    path=directory/(passport['bundle_id']+'.json')
    content=(encoded(passport)+'\n').encode('utf-8')
    try:
        with path.open('xb') as f:f.write(content)
    except FileExistsError:
        if path.read_bytes()!=content:raise ValueError('Файл с этим именем уже существует и отличается. Выберите другую папку.')
    return dict(ok=True,passport_path=str(path),bundle_id=passport['bundle_id'])
