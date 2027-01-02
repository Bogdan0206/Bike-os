# Bike OS Connect GATT. One central, encrypted characteristics, session PIN.
import os,binascii,json
def uid(i):return 'b10e050%d-91a1-4b1d-bd0a-8a5468db7000'%i
class Link:
    def __init__(self):
        self.enabled=False
        self.pin=''
        self.camera=0
        self.b=None
        self.clear()
    def clear(self):
        self.conn=None
        self.secure=self.ready=False
        self.queue=[]
        self.partial=b''
        self.battery=-1
        self.weather=None
        self.notice=''
        self.audio=[]
        self.command_id=0
        self.key=0
        self.event=''
        self.armed=False
        self.last=-100000
        self.latest=None
        self.fails=0
        self.hit=0
        self.tracking=False
    def register(self,b,bt):
        self.b=b
        self.uuid=bt.UUID(uid(0))
        flags=bt.FLAG_WRITE|getattr(bt,'FLAG_WRITE_ENCRYPTED',0x1000)
        read=bt.FLAG_READ|getattr(bt,'FLAG_READ_ENCRYPTED',0x0200)
        chars=((bt.UUID(uid(1)),flags),)+tuple((bt.UUID(uid(i)),read) for i in range(2,6))
        handles=b.gatts_register_services(((self.uuid,chars),))[0]
        self.rx=handles[0]
        self.out=handles[1:]
        for h in self.out:b.gatts_set_buffer(h,480)
        self.ad=b'\x02\x01\x06\x11\x07'+bytes(self.uuid)+b'\x07\x09BikeOS'
    def begin(self):
        self.clear()
        self.pin='%06d'%(int(binascii.hexlify(os.urandom(6)),16)%1000000)
        self.enabled=True
        self.wipe()
    def wipe(self):
        for h in self.out:self.b.gatts_write(h,b'')
    def close(self):
        self.enabled=False
        self.pin=''
        self.clear()
        if self.b:
            try:self.wipe()
            except Exception:pass
    def irq(self,e,d):
        if not self.enabled:return
        if e==1 and self.conn is None:self.conn=d[0]
        if e not in (2,3,28) or d[0]!=self.conn:return
        if e==28:self.secure=bool(d[1])
        if e==2:
            self.wipe()
            failures=self.fails
            self.clear()
            self.fails=failures
        if e==3 and self.secure and d[1]==self.rx:
            data=self.b.gatts_read(self.rx)
            if len(self.queue)<32:self.queue.append(data)
    def respond(self,i,data):
        raw=json.dumps(data).encode()
        if len(raw)>1880:raw=b'{"error":"SIZE"}'
        count=(len(raw)+469)//470
        for j in range(count-1,-1,-1):
            self.b.gatts_write(self.out[j],bytes((i,j,count))+raw[j*470:(j+1)*470])
    def tick(self,now,api):
        if not self.enabled:return
        if self.ready and now-self.last>10000:
            self.ready=False
            self.tracking=False
            self.battery=-1
            self.notice=''
            self.weather=None
            self.wipe()
        while self.queue and self.secure:
            data=self.queue.pop(0)
            if len(data)<3:continue
            i,k=data[:2]
            if not k&127:
                self.partial=b''
                self.index=0
                self.seq=i
            if not self.partial and k&127:continue
            if self.seq!=i or k&127!=self.index or len(self.partial)>480:
                self.partial=b''
                continue
            self.partial+=data[2:]
            self.index+=1
            if not k&128:continue
            try:
                raw=self.partial
                self.partial=b''
                if raw.count(b'[')>16 or b'[[[[' in raw or b'{' in raw:raise ValueError()
                pin,cmd,n,battery,utc,tracking,audio=json.loads(raw.decode())
                if pin!=self.pin or self.fails>=5:
                    self.fails+=1
                    self.respond(i,{'error':'PIN'})
                    continue
                if not isinstance(cmd,str) or type(battery)!=int or not -1<=battery<=100 or type(utc)!=int or not 0<=utc<86400000:raise ValueError()
                if cmd not in ('phone','weather','track') and type(n)!=int:raise ValueError()
                if cmd in ('locations','route','sync'):raise ValueError()
                if audio:
                    kind,title,artist,playing,elapsed,duration=audio
                    if type(kind)!=int or not 0<=kind<=2 or type(title)!=str or type(artist)!=str or len(title)>96 or len(artist)>96 or not all(type(v)==int for v in (playing,elapsed,duration)):raise ValueError()
                    audio=[binascii.unhexlify(title),binascii.unhexlify(artist),playing,elapsed,duration]
                    self.notice=('','CALL','MESSAGE')[kind]
                else:self.notice=''
                self.audio=audio
                self.battery=battery
                self.latest=utc
                self.last=now
                self.ready=True
                self.tracking=tracking==1
                self.respond(i,api(cmd,n))
            except Exception:self.respond(i,{'error':'CMD'})
    def sense(self,axes,now):
        if not axes:
            self.hit=0
            return
        norm=sum(a*a for a in axes[:3])
        if self.armed and (norm>1.8 or max(abs(a) for a in axes[3:])>45):
            self.event='MOVE'
        elif not self.armed:
            if norm>9:self.hit=now
            if self.hit and now-self.hit>5000:self.hit=0
            if self.hit and now-self.hit>1200 and .72<norm<1.35 and max(abs(a) for a in axes[3:])<20:
                self.event='IMPACT'
                self.hit=0
def voltage():
    try:
        from machine import ADC,Pin
        a=ADC(Pin(4))
        a.atten(ADC.ATTN_11DB)
        mv=sum(a.read_uv() for _ in range(4))//2000
        return mv if 2800<=mv<=4350 else None
    except Exception:return None
