"""Prototype seam profiles, not material strength or grade-specific fit data."""
def recommended_seam_interference(kind):
    return .03 if kind==0 else .10

def seam_profile(thickness,cutter,kind,interference=0):
    t,c=thickness,cutter
    radius=max(c/2,.6*t if kind==0 else .4*t,.25)
    neck=max((3 if kind==0 else 2.5)*t,3*c)
    shoulder=max(c/2,t/2)
    head=neck+2*shoulder
    head_radius=max(c/2,.25)+max(.5,.25*t if kind==0 else .15*t)+interference
    head_depth=2*head_radius+max(c,t)
    depth=head_depth+2*radius+.1
    return dict(radius=radius,neck=neck,head=head,head_depth=head_depth,depth=depth,
                head_radius=head_radius,land=depth+max(2*t,2*c),material_kind=kind)
