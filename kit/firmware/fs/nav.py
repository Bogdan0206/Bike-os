# GPS receive only. NMEA GP/GN RMC and GGA with mandatory checksums.
import math
DAY=86400000
def utc(t):
    s=t[:6]
    if len(s)!=6 or not s.isdigit():raise ValueError()
    h,m,d=int(s[:2]),int(s[2:4]),int(s[4:])
    if h>=24 or m>=60 or d>=60:raise ValueError()
    if len(t)>6 and (t[6]!='.' or not t[7:].isdigit()):raise ValueError()
    return ((h*60+m)*60+d)*1000+int((t[7:]+'000')[:3])
def coord(s,h,lat):
    n=2 if lat else 3
    if len(h)!=1 or h not in ('NS' if lat else 'EW'):raise ValueError()
    if not s[:n+2].isdigit() or len(s)<n+2:raise ValueError()
    mins=float(s[n:])
    if not 0<=mins<60:raise ValueError()
    x=int(s[:n])*1000000+round(mins*1000000/60)
    if x>(90000000 if lat else 180000000):raise ValueError()
    return -x if h in 'SW' else x
def vector(a,b):
    rad=math.pi/180
    lat=a[0]*1e-6*rad
    dest=b[0]*1e-6*rad
    dy=(b[0]-a[0])*1e-6*rad
    dx=(b[1]-a[1])*1e-6*rad
    u=math.sin(dy/2)**2+math.cos(lat)*math.cos(dest)*math.sin(dx/2)**2
    meters=round(12742000*math.asin(math.sqrt(min(1,max(0,u)))))
    x=math.sin(dy)+2*math.sin(lat)*math.cos(dest)*math.sin(dx/2)**2
    y=math.sin(dx)*math.cos(dest)
    return meters,None if meters<10 else round(math.atan2(y,x)/rad)%360
class GPS:
    def __init__(self):
        self.count=None
        self.tail=b''
        self.last=self.lastgga=self.link=-10000
        self.raw_speed=self.sats=self.alt=self.course=self.pos=self.v=self.ts=None
        self.home=None
        self.back=(None,None)
        self.splits=[]
        self.split_ms=0
        self.mm=self.moving=self.total=self.max10=0
        self.seq=0
        self.rx_at=-10000
        self.error=False
    def lose(self):
        self.raw_speed=self.v=self.course=self.pos=self.ts=None
        self.back=(None,None)
    def expire(self,now):
        if now-self.last>2500:self.lose()
        if now-self.lastgga>3000:self.alt=self.sats=None
    def state(self,now):
        if self.error:return 'UART'
        if self.v is not None:return 'FIX'
        return 'WAIT' if now-self.link<=2500 else 'OFF'
    def feed(self,data,now):
        self.expire(now)
        if data:self.rx_at=now
        parts=(self.tail+data).split(b'\n')
        self.tail=parts.pop()[-128:]
        for raw in parts:
            try:
                line=raw.strip().split(b'$')
                if len(line)<2:continue
                msg,cs=line[-1].split(b'*')
                if len(cs)!=2 or len(msg)>120:continue
                check=0
                for c in msg:check^=c
                if check!=int(cs,16):continue
                fields=msg.decode().split(',')
                if fields[0][:2] not in ('GP','GN'):continue
                self.link=now
                if fields[0][2:]=='RMC':self.rmc(fields,now)
                if fields[0][2:]=='GGA':
                    q=int(fields[6])
                    self.sats=int(fields[7] or '0')
                    self.lastgga=now
                    self.alt=None
                    if q==0:self.lose()
                    elif fields[10]=='M':
                        a=float(fields[9])
                        if -500<=a<=10000:self.alt=round(a)
            except (ValueError,IndexError,OverflowError,UnicodeError):pass
    def rmc(self,f,now):
        if f[2]!='A' or (len(f)>12 and f[12] in ('N','S','E','M')):
            self.lose()
            return
        t=utc(f[1])
        pos=(coord(f[3],f[4],True),coord(f[5],f[6],False))
        v=float(f[7])*1.852
        if not 0<=v<=150:
            self.lose()
            return
        raw_speed=v
        if v<2:v=0.
        course=float(f[8]) if f[8] and v else None
        if course is not None and not 0<=course<=360:course=None
        dt=step=0
        if self.ts is not None:
            dt=(t-self.ts)%DAY
            if dt==0:return
            if dt<=2500 and v and self.v:
                step=round((v+self.v)*dt/7.2)
                # Interpolate time at the kilometre boundary within this fix.
                left=1000000-self.mm%1000000
                if step>=left:
                    crossing=self.moving+(dt*left+step//2)//step
                    self.splits=([crossing-self.split_ms]+self.splits)[:10]
                    self.split_ms=crossing
                self.mm+=step
                self.total+=step
                self.moving+=dt
        if self.count:self.count(f[9] if len(f)>9 else "",t,step,dt)
        self.ts=t
        self.pos=pos
        self.course=None if course is None else round(course)%360
        self.v=v
        self.raw_speed=raw_speed
        self.max10=max(self.max10,round(v*10))
        self.last=now
        self.seq+=1
        if self.home is None:self.home=pos
        self.back=vector(pos,self.home)
    def reset(self):
        self.splits=[]
        self.split_ms=0
        self.mm=self.moving=self.max10=0
        self.home=self.pos
        self.back=(0,None) if self.pos else (None,None)
        self.ts=None
