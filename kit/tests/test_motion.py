# Host test: mock only BLE transport and hardware, simulate both state machines.
import sys,os,time,pathlib,types
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'firmware/fs'))
import motion_wire as w,motion,media
time.ticks_diff=lambda a,b:a-b
time.ticks_ms=lambda:0
class AtomRadio:
    FLAG_READ=2;FLAG_WRITE=8
    def __init__(self):self.attrs={};self.cb=None
    def BLE(self):return self
    def UUID(self,u):return bytes.fromhex(u.replace('-',''))[::-1]
    def active(self,x):pass
    def config(self,**k):pass
    def gatts_register_services(self,x):return ((12,15),)
    def irq(self,f):self.cb=f
    def gatts_write(self,h,v):self.attrs[h]=v
    def gatts_read(self,h):return self.attrs[h]
    def gap_advertise(self,*args):pass
    def gap_disconnect(self,c):self.cb(2,(c,0,b'host'))
atom=AtomRadio();sys.modules['bluetooth']=atom
sys.modules['machine']=types.SimpleNamespace(Pin=object)
sys.modules['atom_hw']=types.SimpleNamespace(Display=None,IMU=None,color=None)
d={}
exec((root/'atoms3/main.py').read_text().split('display=Display()')[0],d)
link=d['Link']()
class Central:
    def __init__(self,m):self.m=m
    def gap_scan(self,*args):
        if args[0] is not None:
            self.m.irq(5,(0,b'atom',0,-35,link.ad));self.m.irq(6,())
    def gap_connect(self,*args):
        atom.cb(1,(7,0,b'host'));self.m.irq(7,(9,0,b'atom'))
    def gap_disconnect(self,c):atom.cb(2,(7,0,b'host'))
    def gattc_discover_services(self,c,u):
        self.m.irq(9,(c,10,20,u));self.m.irq(10,(c,0))
    def gattc_discover_characteristics(self,c,*args):
        self.m.irq(11,(c,13,12,2,atom.UUID(w.READ)));self.m.irq(11,(c,16,15,8,atom.UUID(w.WRITE)));self.m.irq(12,(c,0))
    def gattc_read(self,c,h):
        self.m.irq(15,(c,h,atom.attrs[h]));self.m.irq(16,(c,h,0))
    def gattc_write(self,c,h,v,m):
        atom.attrs[h]=v;atom.cb(3,(7,h));self.m.irq(17,(c,h,0))
m=motion.Motion()
p=types.SimpleNamespace(ble=Central(m),phase='READY',playing=True,volume=55,title='ПРИВЕТ',artist='ARTIST')
m.enable(p,0)
m.ride=types.SimpleNamespace(mm=12345000,moving=600000,max10=274)
axes=(.25,-.5,1,25,-40,100)
for t in range(0,8000,40):
    m.tick(t,12.3,1);link.tick(t,axes)
assert link.ready and link.phone and link.volume==55 and link.speed==123 and link.screen==1
assert link.trip==(12345,10,274)
assert link.label(link.title)=='PRIVET' and link.label(link.artist)=='ARTIST'
assert m.values and abs(m.values[0]-.25)<.001 and m.values[-1]==100
link.command(3,8000)
commands=[]
for t in range(8000,11000,40):
    m.tick(t,12.3,1);link.tick(t,axes)
    if m.command is not None:commands.append(m.command);m.command=None
assert commands==[3] and link.cmd==0,commands
v=w.frame(b'T'+m.session,w.seq(10)+bytes(10))
assert w.unpack(b'T'+m.session,v) is not None
assert w.unpack(b'T'+m.session,v[:-1]+bytes([v[-1]^1])) is None
assert not w.newer(5,5) and w.newer(0,65535) and not w.newer(65535,0)
m.irq(8,(9,0,b'atom'));m.tick(11000,0,0);link.tick(11000,axes)
assert m.values is None
for t in range(11040,20000,40):
    m.tick(t,0,0);link.tick(t,axes)
assert m.values and link.ready
print('BLE Motion: handshake, sensors, title/artist, speed, one-shot command, MAC tamper, replay sequence, reconnect OK')
class Panel:
    def __init__(self):self.fb=self
    def text(self,*args):pass
    def fill(self,*args):pass
    def hline(self,*args):pass
    def fill_rect(self,x,y,w,h,c):
        assert 0<=x<x+w<=128 and 0<=y<y+h<=128,(x,y,w,h)
    def show(self):pass
d.update(Display=Panel,IMU=lambda:None,color=lambda *a:0,Pin=type('Pin',(),dict(IN=0,PULL_UP=0,__init__=lambda *a:None)))
src=(root/'atoms3/main.py').read_text()
exec(src[src.index('display=Display()'):src.rindex('while True:')],d)
offline=d['link']
link.phone=True
link.title=link.artist=[b'LONG NAME']*3
link.trip=(4294967295,65535,65535)
for i in range(7):
    d['page']=i
    assert len(d['commands'][i])==len(d['choices'][i])
    for j in range(len(d['choices'][i])):
        d.update(pick=j,link=offline,axes=None,down=None)
        d['draw']()
        d.update(link=link,axes=(.12,-.06,.99,4,0,2))
        for speed,down in ((65535,None),(245,-599),(1000,-600),(65534,-1800)):
            link.speed=speed
            d['down']=down
            d['draw']()
d['down']=None
print('ATOM 7 pages, 128x128 bounds and hold states OK')
d['axes']=(0,0,1,0,0,0);d['draw']()
assert d['angles'](d['axes'])==(0,0)
assert d['angles']((0,0,1,20,0,0)) is None
assert abs(d['angles']((.5,0,.866,0,0,0))[0]-30)<.01

