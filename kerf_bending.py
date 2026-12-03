"""Geometric layout for flat-ended and ball-nose kerfs; strength is not inferred."""
from math import atan, acos, ceil, cos, tan, sqrt, pi
from cutter_checks import CutterFitError


def kerf_profile(diameter,depth,tool_shape=0):
    if diameter<=0:raise ValueError('Задайте положительный диаметр фрезы для пропилов.')
    if tool_shape not in (0,1):raise ValueError('Для пропилов поддерживаются End Mill и Ball Nose.')
    r=diameter/2
    def width(y):
        return diameter if not tool_shape or y>=r else 2*sqrt(max(0,2*r*y-y*y))
    samples=[[width(depth*i/40),depth*(1-i/40)] for i in range(41)]
    return dict(tool_shape='ball_nose' if tool_shape else 'end_mill',effective_width=width(depth),
                profile_widths=samples,tool_diameter=diameter)


def plan_kerfs(radius, angle, thickness, diameter, remaining, tolerance, min_web, factor,tool_shape=0):
    if diameter <= 0:
        raise ValueError('Для несквозных пропилов задайте реальный диаметр прямой пазовой фрезы больше нуля.')
    if not 0 < remaining < thickness:
        raise ValueError('Остаточный наружный слой должен быть больше нуля и меньше толщины крыши.')
    if tolerance <= 0 or min_web <= 0:
        raise ValueError('Допуск огранки и минимальная ширина ребра должны быть положительными.')
    depth = thickness - remaining
    profile=kerf_profile(diameter,depth,tool_shape)
    opening=profile['effective_width']
    # Only the uncut outer skin bends continuously. K applies to that skin,
    # rather than to the whole thickness interrupted by the grooves.
    neutral = radius + depth + factor * remaining
    developed = neutral * angle
    lever = neutral - radius
    # The rigid flat-bottom closure bound does not describe the elastic,
    # rounded root left by a ball nose. For it the geometric control is the
    # facet tolerance and the actual opening/web width, not a false box gap.
    max_rotation = pi if tool_shape else 2 * atan(diameter / (2 * lever))
    if max_rotation<=0:
        raise ValueError('Диаметр фрезы слишком мал для расчёта пропилов на этой глубине. Увеличьте диаметр.')
    facet_rotation = 2 * acos(max(-1, min(1, 1 - tolerance / neutral)))
    if facet_rotation <= 0:
        raise ValueError('Слишком мал допуск огранки для выбранного радиуса.')
    count = max(1, ceil(angle / min(max_rotation, facet_rotation)))
    if count > 1000:
        raise ValueError('Более 1000 несквозных пропилов: увеличьте допуск огранки.')
    pitch = developed / count
    rib = pitch - opening
    if rib < min_web - 1e-6:
        raise CutterFitError([f'Между несквозными пропилами остаётся {rib:.2f} мм при минимуме {min_web:g} мм. Уменьшите фрезу или увеличьте допуск огранки.'],role='kerf')
    rotation = angle / count
    closure = None if tool_shape else 2 * lever * tan(rotation / 2)
    return dict(kind='blind_kerf', side='inside', depth=depth, remaining=remaining,
                max_pitch=neutral*min(max_rotation,facet_rotation),
                thickness=thickness, cutter=diameter, neutral_radius=neutral,
                developed_length=developed, count=count, pitch=pitch, rib=rib,
                end_margin=rib/2, closure=closure, gap_after_bend=None if tool_shape else opening-closure,
                facet_error=neutral*(1-cos(rotation/2)), tolerance=tolerance,
                layer=f'KERF_INSIDE_DEPTH_{depth:.4f}mm_REMAIN_{remaining:.4f}mm'+(f'_BALL_D{diameter:g}mm' if tool_shape else ''),
                depth_reference='from_inner_face', tool='ball_nose' if tool_shape else 'flat_end_mill',
                closure_model='elastic_root_requires_material_trial' if tool_shape else 'rigid_flat_sides',**profile)


def plan_kerfs_auto(radius,angle,thickness,diameter,remaining,min_web,factor,tool_shape=0):
    """Finest feasible grid from actual tool opening and a minimum intact web."""
    from math import floor
    broad=plan_kerfs(radius,angle,thickness,diameter,remaining,2*max(radius,thickness),min_web,factor,tool_shape)
    count=min(1000,floor(broad['developed_length']/(broad['effective_width']+min_web)))
    if count<1 or broad['developed_length']/count>broad['max_pitch']+1e-6:
        raise CutterFitError(['Не помещается сетка пропилов по ширине фрезы и оставляемому ребру. Увеличьте радиус или уменьшите фрезу.'],role='kerf')
    tol=broad['neutral_radius']*(1-cos(angle/(2*count)))+1e-8
    return plan_kerfs(radius,angle,thickness,diameter,remaining,tol,min_web,factor,tool_shape)
