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
        self.phone=False
        self.phone_stamp=-1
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
        if now-self.last>2500:
            if self.phone:self.end_phone()
            else:self.lose()
        if now-self.lastgga>3000:self.alt=self.sats=None
    def state(self,now):
        if self.phone:return 'TEL'
        if self.error:return 'UART'
        if self.v is not None:return 'FIX'
        return 'WAIT' if now-self.link<=2500 else 'OFF'
    def feed(self,data,now):
        self.expire(now)
        if self.phone:return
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
        self.fix(f[9] if len(f)>9 else '',t,pos,raw_speed,course,now)
    def end_phone(self):
        if self.phone:
            self.lose()
            self.phone=False
            self.alt=self.sats=None
            self.link=self.rx_at=-10000
    def mobile(self,packet,now):
        # UTC milliseconds since 2000, microdegrees, cm/s, degrees, metres, accuracy.
        if len(packet)!=7 or not all(type(x)==int for x in packet):raise ValueError()
        stamp,lat,lon,cm,heading,alt,acc=packet
        if not (0<=stamp<3155760000000 and -90000000<=lat<=90000000 and -180000000<=lon<=180000000 and 0<=cm<=4166 and -1<=heading<360 and (alt==-9999 or -500<=alt<=10000) and 0<=acc<=30):raise ValueError()
        if stamp<=self.phone_stamp:return
        day,t=divmod(stamp,DAY)
        year=day//1461*4
        day%=1461
        while day>=365+(year%4==0):
            day-=365+(year%4==0)
            year+=1
        for month,days in enumerate((31,29 if year%4==0 else 28,31,30,31,30,31,31,30,31,30,31)):
            if day<days:break
            day-=days
        date='%02d%02d%02d'%(day+1,month+1,year)
        self.expire(now)
        if not self.phone or stamp-self.phone_stamp>2500:
            self.lose()
            self.tail=b''
        self.phone=True
        self.phone_stamp=stamp
        self.lastgga=now
        self.sats=None
        self.alt=None if alt==-9999 else alt
        self.fix(date,t,(lat,lon),cm*.036,None if heading<0 or cm<56 else heading,now)
    def fix(self,date,t,pos,raw_speed,course,now):
        v=raw_speed if raw_speed>=2 else 0.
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
        if self.count:self.count(date,t,step,dt)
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
