"""Flat two-piece coupon to verify seam fit before cutting a curved wall."""
from pathlib import Path
from shapely.geometry import box
from shapely import affinity
from round_box import puzzle_seam
from geometry_worker import write_dxf
from cutter_checks import check_profile_access

def make_coupon(destination,kind=0,stock=3,cutter=3,press=.03):
    length,height,width=1200,80,40
    wall,meta=puzzle_seam(box(0,0,length,height),length,8,72,stock,cutter,.55,count=2,interference=press,material_kind=kind)
    geometries=[wall.intersection(box(-meta['depth']-1,0,width,height)),wall.intersection(box(length-width,0,length,height))]
    parts=[];cursor=10
    for role,g in zip(('MALE','FEMALE'),geometries):
        if g.geom_type!='Polygon' or not g.is_valid:raise ValueError('Invalid coupon')
        check_profile_access(g,cutter,'Пробник')
        x,y,xx,yy=g.bounds;g=affinity.translate(g,cursor-x,10-y)
        parts.append(dict(name=role,role=role,contours=[dict(points=list(g.exterior.coords),closed=True,hole=False,layer=f'OUT_COUPON_{role}')]))
        cursor+=xx-x+15
    write_dxf(destination,parts)
    return parts
if __name__=='__main__':
    out=Path('output/Material_Coupons');out.mkdir(parents=True,exist_ok=True)
    file=out/'PC_3mm_TOOL_3mm_SIDE_0p03.dxf';make_coupon(file);print(file.resolve())
