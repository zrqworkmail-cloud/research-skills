"""Small native SVG vocabulary. Dimensions and type are in physical points for the target width."""
from draw import require, render, name, words, number
import math

INK='#172836'
MUTED='#475C69'
PAPER='#FFFFFF'
GRAY='#D8E0E5'
BLUE='#125D92'
RUST='#AD4919'
TEAL='#08756E'
GRAPE='#704D8E'
FONT='Liberation Sans, Arial, sans-serif'
MONO='Liberation Mono, Courier New, monospace'
PT=72/25.4

class Plate:
    def __init__(self,mm,height,title,source,rights,change,mode='original',viewwidth=None):
        self.w=viewwidth if viewwidth is not None else mm*PT
        self.h=height
        self.g=[]
        self.spec=dict(schema='portable-figure/1',title=title,source=source,rights=rights,change=change,
                       mode=mode,view=[self.w,height],mm=mm,groups=self.g)
        self.block('paper','ink').rect(0,0,self.w,height)
    def block(self,key,role='node',*ends):
        self.now=[]
        self.g.append([key,role,self.now,*ends])
        return self
    def rect(self,x,y,w,h,fill=PAPER,stroke='none',sw=0,r=0,dash=()):
        self.now.append(['r',x,y,w,h,r,fill,stroke,sw,list(dash)])
        return self
    def label(self,x,y,s,size=8,anchor='start',color=INK,bold=False,font=FONT,italic=False,angle=0):
        self.now.append(['t',x,y,str(s),size,font,700 if bold else 400,color,anchor,
                         'italic' if italic else 'normal',*([angle]if angle else[])])
        return self
    def circle(self,x,y,r=2,fill=BLUE,stroke='none',sw=0):
        self.now.append(['c',x,y,r,fill,stroke,sw,[]])
        return self
    def path(self,pts,color=INK,sw=.55,dash=(),op='l',fill='none'):
        self.now.append([op,[list(p)for p in pts],fill,color,sw,list(dash)])
        return self
    def line(self,x,y,u,v,color=INK,sw=.55,dash=()):
        return self.path([(x,y),(u,v)],color,sw,dash)
    def mark(self,x,y,kind=0,color=BLUE,r=2,solid=True,sw=.7):
        """Different symbols still carry series ID when colour is lost. No inference from area."""
        require(type(kind)is int and 0<=kind<6,'six marker families; facet the rest')
        fill=color if solid else PAPER
        if kind==0:return self.circle(x,y,r,fill,color,sw)
        if kind==1:return self.rect(x-.88*r,y-.88*r,1.76*r,1.76*r,fill,color,sw)
        if kind==2:
            return self.path([(x,y-1.1*r),(x+r,y+.8*r),(x-r,y+.8*r)],color,sw,op='p',fill=fill)
        if kind==3:
            return self.path([(x,y-1.15*r),(x+r,y),(x,y+1.15*r),(x-r,y)],color,sw,op='p',fill=fill)
        if kind==4:return self.line(x-r,y,x+r,y,color,sw).line(x,y-r,x,y+r,color,sw)
        return self.line(x-r,y-r,x+r,y+r,color,sw).line(x-r,y+r,x+r,y-r,color,sw)
    def arrow(self,pts,color=INK,sw=.8,dash=(),size=3.5):
        require(len(pts)>1,'missing shaft')
        (x,y),(X,Y)=pts[-2:]
        l=math.hypot(X-x,Y-y)
        require(l>size,'arrowhead does not fit final segment')
        dx,dy=(X-x)/l,(Y-y)/l
        shaft=list(pts[:-1])+[(X-size*.65*dx,Y-size*.65*dy)]
        left=(X-size*(dx+.5*dy),Y-size*(dy-.5*dx))
        right=(X-size*(dx-.5*dy),Y-size*(dy+.5*dx))
        return self.path(shaft,color,sw,dash).path([left,(X,Y),right],'none',0,op='p',fill=color)
    def svg(self,entry='generic'):
        return render(self.spec,entry)

def axis(v,lo,hi,a,b):
    """Linear mapping with fail-closed bounds: no silent clipping or zero-width scales."""
    for z in (v,lo,hi,a,b):number(z)
    require(a!=b and lo<hi and lo<=v<=hi,'bad limits or out-of-range value')
    return a+(v-lo)*(b-a)/(hi-lo)

def blend(c1,c2,t):
    require(type(t)in(int,float)and 0<=t<=1,'colour outside the scale')
    return '#'+''.join('%02X'%round((1-t)*int(c1[i:i+2],16)+t*int(c2[i:i+2],16))for i in (1,3,5))

def luminance(c):
    def gamma(u):return u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4
    return sum(w*gamma(int(c[i:i+2],16)/255) for i,w in zip((1,3,5),(.2126,.7152,.0722)))

def contrast(c1,c2):
    a,b=sorted([luminance(c1),luminance(c2)])
    return (b+.05)/(a+.05)

def ink_on(background):
    return max(('#000000',PAPER),key=lambda c:contrast(c,background))

def tile_band(p,tag,x,y,w,h,palette,vertical=False,undercoat=True):
    """Keep exact opaque cells. Optional seam backing is pure paint, not an extra row of observations.

    Only a regular *gap-free* strip. Never cross missing cells, separator gutters or classes.
    The auxiliary strip is shifted by half a pitch so anti-aliased seams meet colour, not paper.
    It uses only a neighbouring literal fill; the topmost data rectangles keep their exact positions.
    """
    name(tag)
    require(palette and all(isinstance(c,str) and c!='none' for c in palette),'no gaps in a tile band')
    for v in (w,h):number(v,True)
    n=len(palette)
    def add(a,b,c):
        if vertical:p.rect(x,y+h*a/n,w,h*(b-a)/n,c)
        else:p.rect(x+w*a/n,y,w*(b-a)/n,h,c)
    if undercoat and n>1:
        p.block(tag+'-undercoat','ink')
        for i in range(n-1):
            add(0 if i==0 else i+.5,n if i==n-2 else i+1.5,palette[i])
    p.block(tag,'tiles')
    for j,c in enumerate(palette):add(j,j+1,c)
    return p
