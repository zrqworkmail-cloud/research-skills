"""Small index and rendering primitives for explicit sequence transformations.

Indices are zero-based. This is diagram QA, not a learning implementation.
"""
from math import exp, fsum
from draw import require, number
from plate import BLUE, RUST, TEAL, GRAY, INK, PAPER, MUTED, contrast

def integer(v,lo,hi,what):
    require(type(v)is int and lo<=v<=hi,what+' must be an integer in [%d,%d]'%(lo,hi))

def windows(length,width,stride,pad=0,masked=()):
    """Tail repetition is *not* zero fill. Emit the full source index list, including repeats."""
    integer(length,1,256,'length')
    integer(width,1,length,'window')
    integer(stride,1,width,'stride')
    integer(pad,0,width-1,'tail repeat')
    require((length+pad-width)%stride==0,'incomplete trailing window: specify a trim or revise the padding')
    rows=[[min(i,length-1) for i in range(j,j+width)]
          for j in range(0,length+pad-width+1,stride)]
    require(type(masked)in(list,tuple),'masked indices')
    for k in masked:integer(k,0,len(rows)-1,'masked index')
    require(len(set(masked))==len(masked)<len(rows),'duplicate mask or no visible window')
    hidden=set(masked)
    exposed={t for i,row in enumerate(rows)if i not in hidden for t in row}
    covered={t for i in hidden for t in rows[i]}
    require(covered.isdisjoint(exposed),'masked values visible through another window or replicated tail')
    return rows

def fold(length,period,segments=None,phase_down=False):
    """Row = consecutive segment, column = phase. None marks padding, not a sample."""
    integer(length,1,256,'length')
    integer(period,1,length,'period')
    require(type(phase_down)is bool,'explicit phase orientation required')
    minimum=(length+period-1)//period
    if segments is None:segments=minimum
    integer(segments,minimum,length,'declared number of segments')
    require(segments*period<=2*length,'excessive padding for this example')
    rows=[[i if i<length else None for i in range(j,j+period)]for j in range(0,segments*period,period)]
    return [list(col)for col in zip(*rows)]if phase_down else rows

def unfold(rows,length,period,segments=None,phase_down=False):
    require(type(rows)is list and rows and type(rows[0])is list,'rectangular array required')
    truth=fold(length,period,segments,phase_down)
    require(rows==truth and all(type(i)is int or i is None for row in rows for i in row),
            'wrong orientation, padding, order or source identity')
    return [i for row in (zip(*rows)if phase_down else rows)for i in row if i is not None]

def gather(length,offset):
    integer(length,1,256,'length')
    integer(offset,-length+1,length-1,'signed offset')
    return [(i+offset)%length for i in range(length)]

def _vector(seq,n):
    require(type(seq)in(list,tuple) and len(seq)==n,'equal-length vectors required')
    for a in seq:number(a)

def lag_mix(query,key,value,k):
    """Direct circular score and value lookup with an explicit +lag convention.
    Break ties by smaller lag. Different conventions must use a different ledger.
    """
    size=len(query)
    integer(size,2,256,'length')
    for seq in (query,key,value):_vector(seq,size)
    integer(k,1,size,'top count')
    scores=[fsum(query[i]*key[j]for i,j in enumerate(gather(size,-d))) for d in range(size)]
    order=sorted(range(size),key=lambda d:(-scores[d],d))[:k]
    weights=[exp(scores[d]-scores[order[0]]) for d in order]
    denom=fsum(weights)
    weights=[w/denom for w in weights]
    reads=[[value[j]for j in gather(size,d)] for d in order]
    merged=[fsum(w*row[i]for w,row in zip(weights,reads)) for i in range(size)]
    return dict(scores=scores,order=order,weights=weights,reads=reads,merged=merged)

def nested_pair(a,x,y,outer=RUST,inner=BLUE):
    """Exact shared center only. Call this for a declared coincidence, not an approximate tie.
    Paint the opaque square first, dot last. A later white-filled mark would erase the dot.
    """
    a.mark(x,y,1,outer,3.55,False,.78)
    a.mark(x,y,0,inner,1.35,True,.55)

def check_pair(rows):
    """Validate the two-member painted glyph, not a full scene occlusion test."""
    require(type(rows)is list and len(rows)==2,'expected only the outer square and the dot')
    outer,inner=rows
    require(outer[0]=='r'and inner[0]=='c','outer first; do not paint over the center')
    _,x,y,w,h,r,fill,stroke,sw,dashes=outer
    _,u,v,radius,paint,border,bw,m=inner
    for d in (x,y,w,h,r,sw,u,v,radius,bw):number(d)
    require(abs(u-x-w/2)<1e-6 and abs(v-y-h/2)<1e-6,'mismatched centers')
    require(w==h and r==0 and not dashes and not m and stroke!=PAPER and fill==PAPER and
            paint not in ('none',PAPER) and border==paint and stroke!='none','invalid layers')
    require(contrast(stroke,PAPER)>=3 and contrast(paint,PAPER)>=3,'insufficient mark contrast')
    require(min(radius,sw,bw)>=.25 and w/2-sw/2-radius-bw/2>=.75,'insufficient negative space')
    return True

def tiles(a,rows,tag,x,y,w,h,masked=(),length=None,base=0):
    """Place numbered sample tiles with honest wrap/replication marks, plus mask and pad states.
    Repeated tail indices receive a bar. None gets a diagonal. Hidden windows show no values.
    """
    require(type(base)is int and base in (0,1),'state index origin')
    require(isinstance(rows,list)and rows and isinstance(rows[0],list) and rows[0],'nonempty grid')
    n=len(rows[0])
    require(all(type(row)is list and len(row)==n for row in rows),'rectangular grid')
    require(type(masked)in(list,tuple),'masked row list')
    for j in masked:integer(j,0,len(rows)-1,'masked row')
    require(len(masked)==len(set(masked))<len(rows),'repeated or complete mask')
    for row in rows:
        for t in row:
            if t is not None:integer(t,0,255,'tile index')
    observed={t for j,row in enumerate(rows)if j not in masked for t in row if t is not None}
    hidden={t for j in masked for t in rows[j]if t is not None}
    require(observed.isdisjoint(hidden),'hidden tile visible outside the mask')
    require(all(all(t is not None for t in rows[j])for j in masked),'do not count padding as a masked target')
    for i in (x,y,w,h):number(i)
    cell=w/n
    for j,row in enumerate(rows):
        top=y+j*h
        a.block(tag+'row'+str(j),'node')
        for k,t in enumerate(row):
            digits=len(str(t+base))if t is not None else 1
            require(cell>=5+4.1*digits and h>=12,'split the grid; do not shrink indices')
            u=x+k*cell;mid=u+cell*.5;cy=top+h*.5
            repeated=k>0 and row[k-1]==t and t is not None
            if repeated:
                require(type(length)is int and t==length-1,'only tail repeat is supported')
            hidden=j in masked
            fill='#F2F4F6'if t is None else('#FDEEDC'if hidden else('#E5F2F1'if repeated else PAPER))
            a.rect(u,top,cell,h,fill,GRAY,.5)
            if t is None:a.line(u+2,top+h-2,u+cell-2,top+2,MUTED,.6)
            elif hidden:a.label(mid,cy+2.5,'M',7.2,'middle',RUST,True)
            else:
                a.label(mid,cy+2.4,t+base,7.1,'middle',INK)
                if repeated:a.line(u+1.5,top+h-1.4,u+cell-1.5,top+h-1.4,TEAL,.7)
