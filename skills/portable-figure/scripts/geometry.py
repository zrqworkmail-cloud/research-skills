"""Vector primitives for figure revision. Standard library only; no document I/O."""
import math
from copy import deepcopy

def map_item(item,dx=0,dy=0,scale=1):
    """Uniform resize about origin then translate, including strokes, radii and dashes."""
    if type(scale) not in (float,int) or not 0<scale<1e5:
        raise ValueError('positive uniform scale required')
    q=deepcopy(item)
    def point(x,y):
        return [x*scale+dx,y*scale+dy]
    if q[0] in ('t','r','c'):
        q[1],q[2]=point(q[1],q[2])
        if q[0]=='t':
            q[4]*=scale
            return q
        for i in range(3,6 if q[0]=='r' else 4):
            q[i]*=scale
    elif q[0] in ('l','b','p'):
        q[1]=[point(*xy) for xy in q[1]]
    else:
        raise ValueError('unknown primitive')
    q[-2]*=scale
    q[-1]=[d*scale for d in q[-1]]
    return q

def map_group(group,dx=0,dy=0,scale=1):
    bid,role,items,*ends=group
    return [bid,role,[map_item(q,dx,dy,scale) for q in items],*ends]

def path_samples(points,steps=24):
    """Sample cubics at fixed t; a screening approximation, not a visibility proof."""
    if len(points)<4 or len(points)%3!=1 or type(steps) is not int or not 4<=steps<=200:
        raise ValueError('bad cubic')
    yield points[0]
    for i in range(0,len(points)-1,3):
        section=points[i:i+4]
        for j in range(1,steps+1):
            u=j/steps
            w=(1-u)**3,3*u*(1-u)**2,3*u*u*(1-u),u**3
            yield [sum(s*p[k] for s,p in zip(w,section)) for k in (0,1)]

def tip(points,length,half,paint='#000000',width=1,open_head=False):
    """Terminal tangent works on a polyline or a cubic control polygon, even with a repeated endpoint."""
    if not (length>0 and half>0 and width>0):
        raise ValueError('positive tip dimensions required')
    x,y=points[-1]
    for u,v in reversed(points[:-1]):
        n=math.hypot(x-u,y-v)
        if n>1e-9:
            break
    else:
        raise ValueError('degenerate tangent')
    a,b=(x-u)/n,(y-v)/n
    corners=[[x-length*a+half*b,y-length*b-half*a],[x,y],[x-length*a-half*b,y-length*b+half*a]]
    return ['l',corners,'none',paint,width,[]] if open_head else ['p',corners,paint,'none',width,[]]

def overlap(a,b,eps=1e-5):
    return min(a[2],b[2])-max(a[0],b[0])>eps and min(a[3],b[3])-max(a[1],b[1])>eps

def touches(p,q,box,pad=0):
    xmin,ymin,xmax,ymax=box
    t0,t1=0.,1.
    for i,left,right in [(0,xmin-pad,xmax+pad),(1,ymin-pad,ymax+pad)]:
        delta=q[i]-p[i]
        if abs(delta)<1e-12:
            if not left<=p[i]<=right:return False
            continue
        a,b=sorted(((left-p[i])/delta,(right-p[i])/delta))
        t0,t1=max(t0,a),min(t1,b)
        if t0>t1:return False
    return True

def crosses(p,q,u,v):
    """Proper crossings only. Touching, shared junctions and collinear runs need inspection."""
    def side(p0,p1,p2):
        return (p1[0]-p0[0])*(p2[1]-p0[1])-(p1[1]-p0[1])*(p2[0]-p0[0])
    return side(p,q,u)*side(p,q,v)<-1e-9 and side(u,v,p)*side(u,v,q)<-1e-9

def segments(item):
    """Return segment and physical half-stroke. Tip polygons include the closing side."""
    op=item[0]
    if op not in ('l','b','p'):
        return
    pts=list(path_samples(item[1])) if op=='b' else list(item[1])
    if op=='p':
        pts=pts+[pts[0]]
    pad=0 if item[-3]=='none' else item[-2]/2
    for s,t in zip(pts,pts[1:]):
        yield s,t,pad

def inside(point,polygon):
    hit=False
    x,y=point
    for (x0,y0),(x1,y1) in zip(polygon,polygon[1:]+polygon[:1]):
        if (y0>y)!=(y1>y):
            if x<(x1-x0)*(y-y0)/(y1-y0)+x0:
                hit=not hit
    return hit
