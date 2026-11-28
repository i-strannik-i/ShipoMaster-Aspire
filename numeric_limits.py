"""Bound computed loop sizes before rounding or allocating geometry."""
from math import isfinite,floor,ceil


def bounded_count(value,limit,label,*,rounding='floor',minimum=1):
    if not isfinite(value):raise ValueError(f'{label}: расчёт слишком велик. Увеличьте длину паза или шаг прорезей.')
    if value>limit+1:
        raise ValueError(f'{label}: больше {limit}. Увеличьте длину паза или шаг прорезей.')
    count={'floor':floor,'ceil':ceil,'round':round}[rounding](value)
    if count>limit:raise ValueError(f'{label}: больше {limit}. Увеличьте длину паза или шаг прорезей.')
    return max(minimum,int(count))


def joint_count(span,pitch,requested=None):
    if requested is not None:
        if requested!=int(requested) or not 1<=requested<=100:
            raise ValueError('Количество пазов должно быть целым числом от 1 до 100.')
        return int(requested)
    if not isfinite(pitch) or pitch<=0:raise ValueError('Длина паза должна быть положительным конечным числом.')
    return bounded_count(span/(2*pitch),100,'Расчётное количество пазов')
