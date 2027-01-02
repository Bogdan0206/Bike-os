import bluetooth as bt,time,os,struct,math
from machine import Pin
from atom_hw import Display,IMU,color
import motion_wire as w

class Link:
    def __init__(self):
        self.b=bt.BLE();self.b.active(True)
        self.b.config(gap_name='BikeOS Motion')
        ((self.rh,self.wh),)=self.b.gatts_register_services(((bt.UUID(w.SERVICE),((bt.UUID(w.READ),bt.FLAG_READ),(bt.UUID(w.WRITE),bt.FLAG_WRITE))),))
        self.conn=None;self.connected_at=None;self.events=[];self.session=None
        self.seq=0;self.txseq=None;self.token=0;self.cmd=0;self.wait_at=0
        self.last_status=None;self.ready=False;self.phone=False;self.play=2;self.volume=255;self.speed=65535;self.screen=0;self.trip=None
        self.title=[b' '*9]*3;self.artist=[b' '*9]*3
        self.b.irq(self.irq)
        self.ad=b'\x02\x01\x06\x11\x07'+bytes(bt.UUID(w.SERVICE))
        self.advertise()
    def advertise(self):
        self.challenge=os.urandom(12)
        self.session=None;self.ready=False;self.phone=False;self.play=2;self.volume=255;self.speed=65535;self.screen=0;self.trip=None
        self.title=[b' '*9]*3;self.artist=[b' '*9]*3;self.token=0;self.cmd=0
        self.last_status=None;self.txseq=None;self.seq=0
        self.b.gatts_write(self.rh,w.frame(b'C',self.challenge))
        self.b.gap_advertise(170000,self.ad)
    def irq(self,e,d):
        if len(self.events)>=16:return
        if e in (1,2):self.events.append((e,d[0],None))
        elif e==3 and d[1]==self.wh:
            self.events.append((e,d[0],self.b.gatts_read(self.wh)))
    def command(self,n,now):
        if self.ready and not self.cmd:
            self.token=(self.token%255)+1;self.cmd=n;self.wait_at=now
    def tick(self,now,axes):
        for i in range(10):
            if not self.events:break
            e,c,data=self.events.pop(0)
            if e==1:
                if self.conn is not None and c!=self.conn:self.b.gap_disconnect(c)
                else:self.conn=c;self.connected_at=now
            elif e==2 and c==self.conn:
                self.conn=None;self.advertise()
            elif e==3 and c==self.conn:
                if self.session is None:
                    s=w.unpack(b'H'+self.challenge,data)
                    if s is not None:
                        self.session=s;self.seq=0;self.txseq=None
                else:
                    p=w.unpack(b'S'+self.session,data)
                    if p is None:continue
                    n=w.number(p)
                    if not w.newer(n,self.txseq):continue
                    self.txseq=n;self.last_status=now;self.ready=True
                    k=p[2]
                    if k==0:
                        ok,self.play,self.volume,ack,self.speed,self.screen=struct.unpack('<BBBBHB',p[3:10])
                        self.phone=bool(ok)
                        if self.cmd and self.token==ack:self.cmd=0
                    elif k==7 and p[11]:self.trip=struct.unpack('<IHH',p[3:11])
                    elif 1<=k<=3:self.title[k-1]=p[3:]
                    elif 4<=k<=6:self.artist[k-4]=p[3:]
        if self.conn is not None and self.last_status is None and self.connected_at is not None and time.ticks_diff(now,self.connected_at)>12000:
            try:self.b.gap_disconnect(self.conn)
            except OSError:pass
            self.ready=False;self.cmd=0
            return
        if self.session is not None:
            if self.last_status is not None and time.ticks_diff(now,self.last_status)>5000:
                self.ready=False;self.cmd=0
                try:self.b.gap_disconnect(self.conn)
                except OSError:pass
                return
            if self.cmd and time.ticks_diff(now,self.wait_at)>3000:self.cmd=0
            self.seq=(self.seq+1)&65535
            vals=[0]*6 if axes is None else [max(-127,min(127,round(v/(.05 if j<3 else 5)))) for j,v in enumerate(axes)]
            data=w.seq(self.seq)+struct.pack('<B6bBBB',int(axes is not None),*vals,self.token if self.cmd else 0,self.cmd,0)
            self.b.gatts_write(self.rh,w.frame(b'T'+self.session,data))
    def label(self,group):
        return b''.join(group).decode().strip()

display=Display();imu=IMU();button=Pin(41,Pin.IN,Pin.PULL_UP)
link=Link()
DARK=color(12,21,28);WHITE=color(240,248,255);MINT=color(62,222,155);GRAY=color(145,165,183);RED=color(245,95,115)
# Short press: select action. Hold 0.6–1.8s: execute. Hold >=1.8s: next screen.
pages=('MUSIC','REMOTE','TOOLS','GAMES','SENSORS','RIDE','LEVEL')
choices=(('PLAY / PAUSE','VOL -','VOL +','PREV TRACK','NEXT TRACK'),('PREV SCREEN','NEXT SCREEN','SHOW MOTION','SHUTTER'),('TIMER ON/OFF','STOPWATCH','ADD LAP'),('OPEN GAMES','GAME A','GAME B','BACK / PAUSE','TILT ON/OFF'),('NO ACTION',),('DAY GOAL','KM PACE','RECORDS','BIKE CAT','SPEED HOME'),('SET ZERO','RESET ZERO'))
commands=((1,2,3,4,5),(6,7,15,21),(8,9,10),(11,12,13,14,0),(0,),(16,17,18,19,20),(0,0))
page=pick=0;down=None;axes=None;tilt=False;neutral=0;armed=True
last_feed=last_draw=last_imu=time.ticks_ms()
def line(f,s,x,y,c=WHITE):
    f.text(str(s)[:(128-x)//8],x,y,c)
zero=(0,0)
def angles(a):
    if not a:return None
    x,y,z=a[:3]
    if not .85<x*x+y*y+z*z<1.15 or max(abs(v) for v in a[3:])>10:return None
    return (math.atan2(x,math.sqrt(y*y+z*z))*57.29578,math.atan2(y,math.sqrt(x*x+z*z))*57.29578)
def draw():
    f=display.fb;f.fill(DARK)
    line(f,'BIKEOS 5.0.0',4,4,MINT)
    line(f,pages[page]+' '+str(page+1)+'/7',4,16)
    f.hline(4,28,120,GRAY)
    line(f,'LOCAL LEVEL' if page==6 else 'BLE OK' if link.ready else 'WAIT BIKEOS',4,32,MINT if link.ready or page==6 else RED)
    if page==0:
        if link.ready and link.phone:
            t=link.label(link.title) or 'NO TRACK';a=link.label(link.artist)
            line(f,t[:15],4,46);line(f,t[15:],4,58)
            line(f,a[:15],4,70,GRAY)
            line(f,('PLAY' if link.play==1 else 'PAUSE' if link.play==0 else 'AMS')+' VOL '+('--' if link.volume==255 else str(link.volume)),4,82,MINT)
        else:line(f,'CONNECT IPHONE',4,57,GRAY)
    elif page==1:
        line(f,'GPS SPEED',4,49,GRAY)
        line(f,'-- KM/H' if link.speed==65535 else '%.1f KM/H'%(link.speed/10),4,66,MINT)
    elif page==2:
        line(f,'REMOTE TOOLS',4,54,GRAY);line(f,'SEE T-DISPLAY',4,72)
    elif page==3:
        line(f,'TILT '+('ON' if tilt else 'OFF'),4,50,MINT)
        line(f,'STOP TO PLAY',4,68,GRAY)
        line(f,'LEFT A RIGHT B',4,80)
    elif page==4:
        if axes is None:line(f,'IMU ERROR',4,54,RED)
        else:
            x,y,z,gx,gy,gz=axes
            line(f,'ACC X %.2f G'%x,4,45)
            line(f,'ACC Y %.2f G'%y,4,57)
            line(f,'ACC Z %.2f G'%z,4,69)
            line(f,'GYRO %d D/S'%max(abs(gx),abs(gy),abs(gz)),4,81,GRAY)
    elif page==5:
        if link.ready and link.trip:
            meters,minutes,peak=link.trip
            line(f,'%.2f KM'%(meters/1000),4,46,MINT)
            line(f,'MOVE %d:%02d'%(minutes//60,minutes%60),4,61)
            line(f,'MAX %.1f KM/H'%(peak/10),4,76)
        else:line(f,'WAIT FOR TRIP',4,60,GRAY)
    elif page==6:
        pair=angles(axes)
        if pair is None:line(f,'HOLD STILL',4,60,RED)
        else:
            x,y=pair[0]-zero[0],pair[1]-zero[1]
            line(f,'X %+.1f DEG'%x,4,46)
            line(f,'Y %+.1f DEG'%y,4,59)
            f.hline(8,81,112,GRAY)
            f.fill_rect(63,73,2,16,WHITE)
            f.fill_rect(61+int(max(-52,min(52,x*3))),78,6,6,MINT)
    f.fill_rect(3,95,122,17,MINT if link.ready else GRAY)
    line(f,choices[page][pick],5,99,DARK)
    line(f,'HOLD: USE/PAGE',4,117,GRAY)
    display.show()

while True:
    now=time.ticks_ms()
    if time.ticks_diff(now,last_imu)>=50:
        axes=imu.read();last_imu=now
    if not button():
        if down is None:down=now
    elif down is not None:
        elapsed=time.ticks_diff(now,down);down=None
        if elapsed>=1800:
            page=(page+1)%len(pages);pick=0;tilt=False
        elif elapsed>=600:
            cmd=commands[page][pick]
            if page==3 and pick==4:
                tilt=not tilt and axes is not None;neutral=axes[0] if axes else 0;armed=True
            elif page==6:
                if pick:zero=(0,0)
                elif angles(axes):zero=angles(axes)
            elif cmd:link.command(cmd,now)
        elif elapsed>=35:pick=(pick+1)%len(choices[page])
    # Deliberate one-shot tilts after returning to neutral; only in an active game.
    if page==3 and tilt and axes and link.ready and link.screen==1 and link.speed in (0,65535):
        delta=axes[0]-neutral
        if abs(delta)<.15:armed=True
        elif armed and abs(delta)>.38 and not link.cmd:
            link.command(12 if delta<0 else 13,now);armed=False
    if time.ticks_diff(now,last_feed)>=80:
        try:link.tick(now,axes)
        except Exception as e:print('BLE',repr(e))
        last_feed=now
    if time.ticks_diff(now,last_draw)>=220:
        draw();last_draw=now
    time.sleep_ms(10)
