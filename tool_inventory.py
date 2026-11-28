"""Read-only adapter for the local Vectric SQLite tool database.

Recommendations stay in the selected profile tool's tree group and its unique
configured material/machine context. Unknown schemas/context fail closed.
"""
from pathlib import Path
import math
import re
import sqlite3
from contextlib import closing


def _name(template,shape,diameter,units):
    values={'Tool Type':'Ball Nose' if shape else 'End Mill',
            'Diameter':f'{diameter:g}','Units Short':' mm' if units==0 else ' in'}
    return re.sub(r'\{([^{}|]+)(?:\|[^{}]*)?\}',lambda m:values.get(m[1],''),template).strip()


def database_inventory(options):
    empty=dict(profiles=[],kerfs=[],source='database',scope='')
    try:
        location=str(options.get('tool_db_path','')).strip()
        identity=str(options.get('profile_geometry_id','')).strip()
        if not location or not identity:
            raise ValueError('Выберите контурную фрезу в Tool Database, чтобы определить доступный набор.')
        path=Path(location)/'tools.vtdb'
        if not path.is_file():raise ValueError('База фрез недоступна. Повторно откройте Tool Database; подбор замен не выполнен.')
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=1)) as connection:
            connection.execute('PRAGMA query_only=ON')
            connection.row_factory=sqlite3.Row
            chosen=connection.execute('''SELECT t.parent_group_id,g.* FROM tool_tree_entry t
                JOIN tool_geometry g ON g.id=t.tool_geometry_id WHERE g.id=?''',(identity,)).fetchall()
            if len(chosen)!=1 or chosen[0]['tool_type']!=1:
                raise ValueError('Не удалось определить набор контурной фрезы. Выберите её заново в Tool Database.')
            chosen=chosen[0]
            diameter=chosen['diameter']*(25.4 if chosen['units']==1 else 1)
            if chosen['units'] not in (0,1) or abs(diameter-float(str(options['dFreza']).replace(',','.')))>1e-6:
                raise ValueError('Выбранная фреза не совпадает с записью базы. Выберите её заново в Tool Database.')
            contexts=connection.execute('''SELECT DISTINCT e.material_id,e.machine_id,m.name AS material_name,
                machine.name AS machine_name,c.stepdown,c.length_units,c.feed_rate,c.plunge_rate,c.rate_units,c.spindle_speed FROM tool_entity e
                JOIN material m ON m.id=e.material_id JOIN machine ON machine.id=e.machine_id
                JOIN tool_cutting_data c ON c.id=e.tool_cutting_data_id
                WHERE e.tool_geometry_id=? AND c.stepdown>0 AND c.feed_rate>0 AND c.plunge_rate>0''',(identity,)).fetchall()
            def matches(row):
                for key,column in [('profile_stepdown','stepdown'),('profile_feed_rate','feed_rate'),
                        ('profile_plunge_rate','plunge_rate'),('profile_rate_units','rate_units'),('profile_spindle_speed','spindle_speed')]:
                    if key not in options:continue
                    actual=row[column]
                    if actual is None:return False
                    if column=='stepdown':
                        if row['length_units'] not in (0,1):return False
                        actual*=25.4 if row['length_units']==1 else 1
                    if not math.isclose(float(str(options[key]).replace(',','.')),actual,rel_tol=1e-7,abs_tol=1e-6):return False
                return True
            contexts=[row for row in contexts if matches(row)]
            if len(contexts)!=1:
                raise ValueError('Материал и станок выбранной фрезы не определяются однозначно. Автоматические замены из базы не предлагаются.')
            context=contexts[0];group=chosen['parent_group_id'];names=[];seen=set();parent=group
            while parent is not None:
                if parent in seen:raise ValueError('Повреждена структура набора фрез.')
                seen.add(parent)
                row=connection.execute('SELECT name,parent_group_id FROM tool_tree_entry WHERE id=?',(parent,)).fetchone()
                if row is None:raise ValueError('Набор фрез больше не существует. Повторно выберите инструмент.')
                names.append(row['name'] or 'Без названия');parent=row['parent_group_id']
            scope=' / '.join(reversed(names)) or 'Корень базы'
            rows=connection.execute('''SELECT g.*,t.sibling_order,c.stepdown,c.length_units,c.feed_rate,
                c.plunge_rate,c.rate_units,c.spindle_speed FROM tool_tree_entry t
                JOIN tool_geometry g ON g.id=t.tool_geometry_id
                JOIN tool_entity e ON e.tool_geometry_id=g.id
                JOIN tool_cutting_data c ON c.id=e.tool_cutting_data_id
                WHERE t.parent_group_id IS ? AND g.tool_type IN (0,1)
                AND e.material_id=? AND e.machine_id=?
                AND c.stepdown>0 AND c.feed_rate>0 AND c.plunge_rate>0
                ORDER BY t.sibling_order''',(group,context['material_id'],context['machine_id'])).fetchall()
            tools=[];keys=set()
            for row in rows:
                if row['units'] not in (0,1):continue
                if not isinstance(row['diameter'],(int,float)) or not isinstance(row['name_format'],str):continue
                d=row['diameter']*(25.4 if row['units']==1 else 1)
                if not math.isfinite(d) or not 0<d<=100:continue
                shape=1 if row['tool_type']==0 else 0
                name=_name(row['name_format'],shape,row['diameter'],row['units'])
                if not re.search(r'[\w]',name) or (shape,round(d,8)) in keys:continue
                keys.add((shape,round(d,8)))
                tools.append(dict(diameter=d,shape=shape,name=name,geometry_id=row['id'],scope=scope,
                    parameters=dict(stepdown_mm=row['stepdown']*(25.4 if row['length_units']==1 else 1),
                        feed_rate=row['feed_rate'],plunge_rate=row['plunge_rate'],rate_units=row['rate_units'],
                        spindle_speed=row['spindle_speed'])))
        return dict(profiles=[t for t in tools if t['shape']==0],kerfs=tools,source='database',scope=scope,
            note=f'Набор «{scope}»; материал «{context["material_name"]}»; станок «{context["machine_name"]}».')
    except (ValueError,TypeError,sqlite3.Error,OSError,KeyError) as error:
        return empty|dict(note=str(error) if isinstance(error,ValueError) else 'Не удалось прочитать набор фрез. Замены из других наборов не предлагаются.')


def available_inventory(options):
    if options.get('tool_inventory_mode')=='database':return database_inventory(options)
    # Standalone geometry/CLI diagnostics have no connected Aspire database.
    # These entries are explicitly theoretical, never used by the gadget UI.
    profiles=[dict(diameter=d,shape=0,name=f'End Mill Ø{d:g}') for d in (2,3,4,6)]
    kerfs=profiles+[dict(diameter=d,shape=1,name=f'Ball Nose Ø{d:g}') for d in (6,8,10)]
    return dict(profiles=profiles,kerfs=kerfs,source='calculation',scope='',
        note='Расчётные варианты: наличие в Tool Database не проверено.')
