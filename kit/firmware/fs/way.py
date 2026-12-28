# Home is distinct from the trip origin. Microdegrees, latitude first.
import math,nav,storage
store=storage.Store('way')
home=None
path=[]
access=0
def valid(p):
    return type(p) in (tuple,list) and len(p)==2 and type(p[0])==int and type(p[1])==int and abs(p[0])<=90000000 and abs(p[1])<=180000000
def load():
    global home,path
    d=store.data
    if d and len(d)==2 and valid(d[0]):
        home=tuple(d[0])
        if type(d[1])==list and len(d[1])<=500 and all(valid(p) for p in d[1]):path=d[1]
load()
def mark(p):
    global home,path,access
    if p is not None and not valid(p):return False
    if not store.put([list(p),[]] if p else []):return False
    home=tuple(p) if p else None
    path=[]
    access=0
    return True
def upload(points,pos):
    global path
    if not home or not pos or type(points)!=list or not 2<=len(points)<=500 or not all(valid(p) for p in points):raise ValueError()
    if nav.vector(points[-1],home)[0]>200 or nav.vector(points[0],pos)[0]>300:raise ValueError()
    if not store.put([list(home),points]):raise OSError()
    path=points
def distance(n):
    return ('%.2f KM'%(n/1000)) if n>=1000 else '%d M'%n
def project(pos):
    # Local tangent plane centred on bike. North up.
    k=.111195*math.cos(pos[0]*math.pi/180000000)
    def xy(p):
        return ((p[1]-pos[1]+180000000)%360000000-180000000)*k,(pos[0]-p[0])*.111195
    return xy(home),[xy(p) for p in path]
def nearest(pts):
    best=1e30
    left=0
    total=0
    for i in range(len(pts)-1,0,-1):
        a,b=pts[i]
        u,v=pts[i-1]
        x,y=u-a,v-b
        l=x*x+y*y
        if not l:continue
        f=max(0,min(1,-(a*x+b*y)/l))
        d=(a+x*f)**2+(b+y*f)**2
        if d<=best:best=d;left=total+math.sqrt(l)*f
        total+=math.sqrt(l)
    return math.sqrt(best),round(left),round(total)
def marker(fb,x,y):
    fb.fill_rect(x-5,y-2,11,8,6)
    for i in range(7):fb.hline(x-i,y-8+i,2*i+1,6)
    fb.fill_rect(x-1,y+1,3,5,0)
def view(page,gps,fb,text,tr,clock):
    text(tr(('ДОМОЙ','ВЕСЬ ПУТЬ','РЯДОМ'),('HOME','ROUTE','NEARBY'))[page-12],74,3,2)
    text(clock,202,3)
    text(str(page+1)+'/20',282,3,3)
    fb.hline(8,26,304,4)
    if not home or not gps.pos:
        text(tr('МЕНЮ > МОЙ ДОМ','MENU > MY HOME') if not home else tr('ЖДЁМ GPS','WAIT FOR GPS'),160,78,2)
        return
    meters,bearing=nav.vector(gps.pos,home)
    if page==12:
        text(distance(meters),223,48,2)
        text(tr('ПО ПРЯМОЙ','DIRECT'),223,81,3)
        if bearing is None:
            marker(fb,66,95)
            text(tr('У ДОМА','HOME'),223,117)
            return
        course=gps.course if gps.v and gps.v>=5 else None
        angle=math.radians(bearing-(course or 0))
        dx,dy=math.sin(angle),-math.cos(angle)
        for i in range(36):
            a=math.radians(i*10)
            fb.fill_rect(66+round(56*math.sin(a)),95-round(56*math.cos(a)),2,2,3)
        for i in range(-31,41):
            fb.fill_rect(65+round(dx*i),94+round(dy*i),3,3,2)
        for sign in (-1,1):
            for i in range(22):
                fb.fill_rect(65+round(dx*(40-i)+dy*sign*i*.7),94+round(dy*(40-i)-dx*sign*i*.7),3,3,2)
        text(('N %d'%bearing) if course is None else tr('ПО КУРСУ','GPS COURSE'),223,117)
        return
    if not path:
        text(tr('ЗАГРУЗИ ПУТЬ В APP','LOAD ROUTE IN APP'),160,71,2)
        text(tr('МЕНЮ > МОЙ ДОМ','MENU > MY HOME'),160,108,3)
        return
    h,pts=project(gps.pos)
    gap,left,total=nearest(pts)
    if page==13:
        xs=[0,h[0]]+[p[0] for p in pts]
        ys=[0,h[1]]+[p[1] for p in pts]
        cx=(max(xs)+min(xs))/2
        cy=(max(ys)+min(ys))/2
        scale=max((max(xs)-min(xs))/284,(max(ys)-min(ys))/86,.2)
    else:
        cx=cy=0
        scale=2
    def pixel(p):
        return 160+round((p[0]-cx)/scale),84+round((p[1]-cy)/scale)
    # Keep line traversal bounded for distant points on zoomed map.
    def line(x,y,r,b):
        dx,dy=r-x,b-y
        lo,hi=0,1
        for p,q in ((-dx,x-3),(dx,316-x),(-dy,y-30),(dy,137-y)):
            if not p:
                if q<0:return
            elif p<0:lo=max(lo,q/p)
            else:hi=min(hi,q/p)
            if lo>hi:return
        a,c=x+round(lo*dx),y+round(lo*dy)
        u,v=x+round(hi*dx),y+round(hi*dy)
        fb.line(a,c,u,v,2)
        fb.line(a+1,c,u+1,v,2)
        fb.line(a,c+1,u,v+1,2)
    x,y=pixel(pts[0])
    for p in pts[1:]:
        r,b=pixel(p)
        line(x,y,r,b)
        x,y=r,b
    x,y=pixel(h)
    if 7<=x<=312 and 37<=y<=132:marker(fb,x,y)
    x,y=pixel((0,0))
    fb.fill_rect(x-5,y-5,11,11,0)
    fb.fill_rect(x-3,y-3,7,7,1)
    text('N',12,29,3)
    if page==14:
        fb.hline(9,136,50,3)
        text('100 M',37,144,3)
    else:text(distance(total),52,144,3)
    if meters<15:label=tr('У ДОМА','HOME')
    elif gap>60:label=tr('ВНЕ ПУТИ ','OFF ROUTE ')+distance(round(gap))
    else:label=tr('ЕЩЁ ','LEFT ')+distance(left)
    text(label,207,144,6 if gap>60 else 1)
