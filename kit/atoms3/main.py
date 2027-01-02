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
# BikeOS 5.2.0 • AtomS3 128x128
DARK=color(12,21,28);WHITE=color(240,248,255);MINT=color(73,234,176)
GRAY=color(158,181,194);RED=color(255,111,112);TRACK=color(43,63,74)
BLUE=color(81,184,255);GOLD=color(255,192,77);PANEL=color(23,37,47)
pages=('МУЗЫКА','ПУЛЬТ','ВРЕМЯ','ИГРЫ','ДАТЧИКИ','ПОЕЗДКА','УРОВЕНЬ')
choices=(('ПУСК / ПАУЗА','ТИШЕ','ГРОМЧЕ','ПРЕД. ТРЕК','СЛЕД. ТРЕК'),('ПРЕД. ЭКРАН','СЛЕД. ЭКРАН','ДАТЧИКИ','СНИМОК'),('ТАЙМЕР','СЕКУНДОМЕР','КРУГ'),('ОТКРЫТЬ ИГРЫ','КНОПКА А','КНОПКА Б','НАЗАД / ПАУЗА','НАКЛОН'),('МОНИТОР',),('ЦЕЛЬ ДНЯ','ТЕМП НА КМ','РЕКОРДЫ','ВЕЛОКОТ','СКОРОСТЬ'),('ЗАДАТЬ НОЛЬ','СБРОСИТЬ НОЛЬ'))
commands=((1,2,3,4,5),(6,7,15,21),(8,9,10),(11,12,13,14,0),(0,),(16,17,18,19,20),(0,0))
page=pick=0;down=None;axes=None;tilt=False;neutral=0;armed=True
last_feed=last_draw=last_imu=time.ticks_ms()
zero=(0,0)
def angles(a):
    if not a:return None
    x,y,z=a[:3]
    if not .85<x*x+y*y+z*z<1.15 or max(abs(v) for v in a[3:])>10:return None
    return (math.atan2(x,math.sqrt(y*y+z*z))*57.29578,math.atan2(y,math.sqrt(x*x+z*z))*57.29578)

# 5x7 columns, bit 0 is the top row. Runs use one framebuffer fill each.
font={}
for char,cols in zip('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',(
 (62,65,65,65,62),(0,66,127,64,0),(98,81,73,73,70),(34,65,73,73,54),(24,20,18,127,16),
 (39,69,69,69,57),(62,73,73,73,50),(1,113,9,5,3),(54,73,73,73,54),(38,73,73,73,62),
 (126,9,9,9,126),(127,73,73,73,54),(62,65,65,65,34),(127,65,65,34,28),(127,73,73,73,65),
 (127,9,9,9,1),(62,65,73,73,122),(127,8,8,8,127),(0,65,127,65,0),(32,64,65,63,1),
 (127,8,20,34,65),(127,64,64,64,64),(127,2,12,2,127),(127,4,8,16,127),(62,65,65,65,62),
 (127,9,9,9,6),(62,65,81,33,94),(127,9,25,41,70),(38,73,73,73,50),(1,1,127,1,1),
 (63,64,64,64,63),(31,32,64,32,31),(127,32,24,32,127),(99,20,8,20,99),(3,4,120,4,3),(97,81,73,69,67))):
    font[char]=cols
for a,b in zip('АВЕКМНОРСТУХ','ABEKMHOPCTYX'):font[a]=font[b]
font.update({'Б':(127,73,73,73,49),'Г':(127,1,1,1,1),'Д':(96,62,33,63,96),'Ж':(119,8,127,8,119),
 'З':(34,65,73,73,54),'И':(127,16,8,4,127),'Й':(124,33,18,9,124),'Л':(64,62,1,1,127),
 'П':(127,1,1,1,127),'Ф':(28,34,127,34,28),'Ц':(63,32,32,63,96),'Ч':(7,8,8,8,127),
 'Ш':(127,64,127,64,127),'Ы':(127,72,48,0,127),'Ь':(127,72,72,72,48),'Э':(34,65,73,73,62),
 'Ю':(127,8,62,65,62),'Я':(70,41,25,9,127),'У':(3,68,72,52,15),'Ё':(125,84,84,84,69),
 ' ':(0,0,0),'.':(96,96),':':(54,54),'-':(8,8,8,8,8),'/':(96,16,8,4,3),'+':(8,8,62,8,8),
 '%':(99,19,8,100,99),'?':(2,1,89,9,6),'!':(95,),"'":(3,),'°':(2,5,2),'&':(54,73,86,32,80)})
f=display.fb
box=f.fill_rect
def width(s):
    return sum(len(font.get(c,font['?']))+1 for c in s)-1
def label(s,y,c=WHITE,size=1,x=None):
    if x is None:x=(128-width(s)*size)//2
    for ch in s:
        for col in font.get(ch,font['?']):
            row=0
            while col:
                if col&1:
                    start=row
                    while col&1:row+=1;col>>=1
                    box(x,y+start*size,size,(row-start)*size,c)
                else:row+=1;col>>=1
            x+=size
        x+=size
def pill(x,y,w,h,c):
    box(x+3,y,w-6,h,c)
    box(x+1,y+1,w-2,h-2,c)
    box(x,y+3,w,h-6,c)
def bar(x,y,w,v,c):
    box(x,y,w,4,TRACK)
    n=int(w*max(0,min(1,v)))
    if n:box(x,y,n,4,c)
def marquee(s):
    if len(s)<=19:return s
    start=(time.ticks_ms()//360)%(len(s)+4)
    return (s+'    '+s)[start:start+19]
def sprite(rows,x,y,c,k=2):
    for j,row in enumerate(rows):
        for i in range(9):
            if row&(256>>i):box(x+i*k,y+j*k,k,k,c)
icons=((15,9,9,9,9,57,59,48,0),(56,68,130,146,162,68,56,0,0),(56,16,56,84,146,130,68,56,0),
 (0,198,313,383,511,238,198,0,0),(16,16,84,341,341,84,16,16,0),(0,96,60,74,341,341,198,0,0),(16,56,84,146,341,146,84,56,16))
def header():
    sprite(icons[page],6,5,MINT,1)
    label(pages[page],6,WHITE,1,20)
    label('BLE',6,GRAY,1,90)
    pill(114,6,8,7,MINT if link.ready else RED)
    box(5,18,118,1,TRACK)
def footer():
    local=page in (4,6) or (page==3 and pick==4)
    active=link.ready or local
    action=choices[page][pick]
    if page==3 and pick==4:action='ВЫКЛ НАКЛОН' if tilt else 'ВКЛ НАКЛОН'
    if page==0 and pick==0 and link.phone:action='ПАУЗА' if link.play==1 else 'ПУСК' if link.play==0 else action
    if not active:action='НЕТ СВЯЗИ'
    held=0 if down is None else time.ticks_diff(time.ticks_ms(),down)
    shade=MINT if active else TRACK
    if held>=1800:action='СЛЕД. СТРАНИЦА';shade=BLUE
    elif held>=600 and active and page!=4:action='ВЫПОЛНИТЬ';shade=GOLD
    elif link.cmd and active:action='ОТПРАВКА'
    pill(5,93,118,21,shade)
    label(action,97 if width(action)<=54 else 100,DARK if active or held>=1800 else WHITE,2 if width(action)<=54 else 1)
    if down is None:
        for i in range(7):box(6+i*17,120,14,3,MINT if page==i else TRACK)
    else:
        bar(6,119,116,held/1800,shade)
        box(44,118,2,6,WHITE)
def draw():
    f.fill(DARK)
    header()
    if page==0:
        if link.ready and link.phone:
            t=link.label(link.title).upper() or 'НЕТ ТРЕКА'
            a=link.label(link.artist).upper()
            label(marquee(t),29,WHITE,2 if width(t)<=59 else 1)
            label(marquee(a),50,GRAY)
            label('PLAY' if link.play==1 else 'PAUSE' if link.play==0 else 'AMS',68,MINT,1,6)
            vol=link.volume
            s='VOL --' if vol==255 else 'VOL %d%%'%vol
            label(s,68,WHITE,1,122-width(s))
            bar(6,81,116,0 if vol==255 else vol/100,MINT)
        else:
            sprite(icons[0],50,26,MINT,3)
            label('ВКЛЮЧИ МУЗЫКУ' if link.ready else 'ЖДУ T-DISPLAY',65,GRAY)
    elif page==1:
        speed=link.speed if link.ready else 65535
        valid=speed!=65535
        for i in range(39):
            a=math.pi*(1+i/38)
            x=63+round(55*math.cos(a));y=79+round(53*math.sin(a))
            box(x-1,y-1,3,4,MINT if valid and i*500<speed*39 else TRACK)
        label('%.1f'%(speed/10) if valid else '--',49,WHITE,2 if valid and speed>=10000 else 3 if valid and speed>=1000 else 4)
        label('КМ/Ч' if valid else 'ЖДУ GPS' if link.ready else 'ОФЛАЙН',82,MINT)
    elif page==2:
        for j in range(3):
            x=24+j*40
            pill(x-17,31,34,33,MINT if j==pick else PANEL)
            sprite(((56,16,124,146,146,138,130,68,56),(124,68,40,16,40,68,68,124,0),(256,448,496,508,496,448,256,256,256))[j],x-9,38,DARK if j==pick else GRAY)
        label('НА T-DISPLAY',69,GRAY)
        label('BIKEOS 5.2.0',81,MINT)
    elif page==3:
        sprite((0,198,511,511,511,511,495,390,0),37,20,MINT,6)
        box(49,40,4,14,DARK);box(44,45,14,4,DARK)
        box(70,46,5,5,DARK);box(78,39,5,5,DARK)
        label('ОСТАНОВИСЬ' if link.ready and link.speed not in (0,65535) else 'НАКЛОН ВКЛ' if tilt else 'НАКЛОН ВЫКЛ',77,GOLD if tilt else GRAY)
    elif page==4:
        if axes is None:label('ОШИБКА IMU',53,RED)
        else:
            for i in range(3):
                y=27+i*16
                v=axes[i];c=(MINT,BLUE,GOLD)[i]
                label('XYZ'[i],y,c,1,6)
                box(18,y+2,57,4,TRACK)
                n=int(max(-28,min(28,v*24)))
                if n:box(46+min(0,n),y+2,abs(n),4,c)
                box(46,y,1,8,WHITE)
                s='%+.2f'%v;label(s,y,WHITE,1,122-width(s))
            label('GYRO %d DEG/S'%max(abs(v) for v in axes[3:]),77,GRAY)
    elif page==5:
        if link.ready and link.trip:
            meters,minutes,peak=link.trip
            t='%.2f'%(meters/1000)
            label(t,25,WHITE,min(4,118//width(t)))
            label('КМ',57,MINT)
            label('В ПУТИ',69,GRAY,1,7)
            label('МАКС КМ/Ч',81,GRAY,1,7)
            for y,s in ((69,'%d:%02d'%(minutes//60,minutes%60)),(81,'%.1f'%(peak/10))):
                label(s,y,WHITE,1,121-width(s))
        else:label('ЖДУ ДАННЫЕ',54,GRAY)
    else:
        pair=angles(axes)
        if pair is None:label('НЕ ДВИГАЙ',53,GOLD)
        else:
            x,y=pair[0]-zero[0],pair[1]-zero[1]
            for i in range(60):
                a=i*math.pi/30
                box(36+round(28*math.cos(a)),55+round(28*math.sin(a)),2,2,GRAY)
            box(9,56,56,1,TRACK);box(37,28,1,56,TRACK)
            r=max(10,math.sqrt(x*x+y*y))
            pill(32+int(22*x/r),51+int(22*y/r),10,10,MINT if r==10 and abs(x)+abs(y)<2 else GOLD)
            for i,v in enumerate((x,y)):
                label('XY'[i],31+i*28,MINT,1,76)
                label('%+.1f°'%v,43+i*28,WHITE,1,76)
    footer()
    display.show()
while True:
    now=time.ticks_ms()
    if time.ticks_diff(now,last_imu)>=50:
        axes=imu.read();last_imu=now
    if not button():
        if down is None:down=now;last_draw=time.ticks_add(now,-230)
    elif down is not None:
        elapsed=time.ticks_diff(now,down);down=None
        last_draw=time.ticks_add(now,-230)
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
    if time.ticks_diff(now,last_draw)>=(70 if down is not None else 110 if page in (4,6) else 220):
        draw();last_draw=now
    time.sleep_ms(10)

