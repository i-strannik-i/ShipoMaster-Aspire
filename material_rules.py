"""Shared prototype geometry rules, not material strength data."""
from math import floor
from cutter_checks import CutterFitError


def minimum_web(kind, thickness):
    return max(1, thickness*(.5 if kind==0 else .35)) if kind>=0 else 0


def through_intervals(span, requested, minimum_pitch):
    """Round towards fewer rows, then verify the FINAL physical spacing."""
    if span < minimum_pitch-1e-6:
        raise CutterFitError(['Область гиба слишком короткая для фрезы и минимальной перемычки. Увеличьте область или уменьшите фрезу.'])
    count=max(1,floor(span/max(requested,minimum_pitch)+1e-9))
    if count>1000:raise ValueError('Более 1000 рядов прорезей: увеличьте шаг.')
    return count


def fit_description(result):
    o=result['options']
    if o['mode']==6:return 'Гибкая заготовка без соединений.'
    if not o['joint_locks']:return 'Плотная посадка отключена; соединения с прибавкой.'
    if o['material_kind']>=0:
        text=f"Прямые площадки контакта: натяг {o['LockInterference']:g} мм с торца."
    else:text=f"Подминаемые выступы: натяг {o['LockInterference']:g} мм с торца."
    if o.get('lid_removable'):text+=' Крышка съёмная, без силового натяга.'
    if o.get('divider_removable') and o['mode'] in (1,3):text+=' Перегородки съёмные, без силового натяга.'
    return text
