"""Final coordinate precision must not create zero-length CAD spans."""
from math import isfinite


def clean_points(points,closed):
    result=[]
    for x,y in points:
        if not isfinite(x) or not isfinite(y):raise ValueError('Вектор содержит неконечные координаты.')
        point=[round(x,6),round(y,6)]
        if not result or point!=result[-1]:result.append(point)
    if closed:
        if result and result[0]!=result[-1]:result.append(result[0])
        if len(result)<4:raise ValueError('Контур меньше точности вывода координат. Увеличьте размеры детали.')
    elif len(result)<2:return []
    return result


def clean_contours(contours):
    result=[]
    for contour in contours:
        points=clean_points(contour['points'],contour['closed'])
        if points:result.append(contour|dict(points=points))
    return result
