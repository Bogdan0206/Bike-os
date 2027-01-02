# Apple Media Service client. No audio transport.
import binascii,storage
SERVICE='89D3502B-0F36-433A-8EF4-C502AD55F8DC'
REMOTE='9B3C81D8-57B1-4A8A-B8DF-0E56F7CA51C2'
UPDATE='2F7CABCE-808D-411F-9A0C-BB92BA96C102'
def label(raw,truncated):
    for cut in range(4):
        try:
            s=raw[:len(raw)-cut].decode()
            break
        except UnicodeError:s=''
    lo='абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
    hi='АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
    out=''
    for c in s[:100]:
        if c in lo:c=hi[lo.index(c)]
        elif 'a'<=c<='z':c=c.upper()
        if c in hi or c in ' ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:+-./%?!,>':out+=c
        else:out+=' '
    out=out.strip()
    return out+'...' if truncated and out else out

class Player:
    def __init__(self):
        self.ble=None
        self.motion=None
        self.link=None
        self.phase='OFF'
        self.events=[]
        self.keys={}
        self.changed=False
        self.store=None
        self.clear()
    def clear(self):
        self.conn=None
        self.title=self.artist=''
        self.volume=self.playing=None
        self.elapsed=self.duration=0
        self.commands=[]
        self.pending=None
        self.message=''
        self.notice=0
        self.service=None
        self.remote=self.update=self.cccd=0
        self.attempt=0
        self.deadline=0
        self.overflow=False
    def irq(self,e,d):
        # NimBLE reuses IRQ buffers on return. Persist bonds from main loop.
        if e==29:
            kind,index,key=d
            if key is not None:return self.keys.get((kind,bytes(key)))
            for (k,a),v in self.keys.items():
                if kind==k:
                    if index==0:return v
                    index-=1
            return None
        if e==30:
            kind,key,value=d
            k=(kind,bytes(key))
            if value is None:self.keys.pop(k,None)
            else:
                if len(self.keys)>=16 and k not in self.keys:return False
                self.keys[k]=bytes(value)
            self.changed=True
            return True
        if self.link:self.link.irq(e,d)
        if self.motion and self.motion.accept(e,d):
            self.motion.irq(e,d)
            return
        if e not in (1,2,9,10,11,12,13,14,17,18,28):return
        if len(self.events)>=40:
            self.overflow=True
            return
        if e in (1,2):arg=(d[0],)
        elif e in (9,11,13,18):arg=tuple(d[:-1])+(bytes(d[-1]),)
        else:arg=tuple(d)
        self.events.append((e,arg))
    def save(self):
        if self.changed:
            self.changed=False
            enc=lambda x:binascii.hexlify(x).decode()
            if not self.store.put([[k,enc(a),enc(v)] for (k,a),v in self.keys.items()]):
                print('BLE bond save failed')
    def start(self,now,phone=True):
        try:
            import bluetooth as bt
            if self.ble is not None:
                if phone and self.conn is None:self.advertise(now)
                return
            if self.store is None:
                self.store=storage.Store('btkeys')
                for k,a,v in self.store.data or []:
                    self.keys[k,binascii.unhexlify(a)]=binascii.unhexlify(v)
            self.clear()
            self.events=[]
            self.ble=b=bt.BLE()
            b.irq(self.irq)
            b.active(True)
            b.config(gap_name='BikeOS',bond=True,io=3,mitm=False,mtu=185)
            if self.link:self.link.register(b,bt)
            self.uuid=bt.UUID(SERVICE)
            self.ids=[bytes(bt.UUID(x)) for x in (REMOTE,UPDATE,0x2902)]
            self.ad=b'\x02\x01\x06\x11\x15'+bytes(self.uuid)+b'\x07\x09BikeOS'
            if phone:self.advertise(now)
            else:self.phase='OFF'
        except Exception as e:
            print('BLE init',repr(e))
            self.stop('BLE ERROR')
    def advertise(self,now):
        self.clear()
        self.phase='PAIR'
        self.deadline=now+90000
        self.ble.gap_advertise(100000,self.link.ad if self.link and self.link.enabled else self.ad)
    def stop(self,reason='OFF'):
        if self.link:self.link.close()
        b=self.ble
        if b:
            try:b.gap_advertise(None)
            except Exception:pass
            if self.conn is not None:
                try:b.gap_disconnect(self.conn)
                except Exception:pass
            if self.motion and self.motion.enabled and getattr(self.motion,'b',None) is b:
                self.clear()
                self.events=[]
                self.phase=reason
                return
            try:b.active(False)
            except Exception as e:print('BLE stop',repr(e))
            try:b.irq(None)
            except Exception:pass
            try:self.save()
            except Exception:pass
        self.ble=None
        self.clear()
        self.events=[]
        self.phase=reason
    def command(self,n):
        if self.phase=='ANDROID' and self.link and self.link.ready:
            self.link.command_id=(self.link.command_id+1)%65536
            self.link.key=n
            return
        if self.phase=='READY' and len(self.commands)<6:self.commands.append(n)
    def update_value(self,v):
        if len(v)<3:return
        entity,attr,flags=v[:3]
        raw=v[3:]
        if entity==2:
            if attr==3:
                try:self.duration=int(float(raw))
                except Exception:self.duration=0
            if attr==0:self.artist=label(raw,flags&1)
            if attr==2:self.title=label(raw,flags&1)
        elif entity==0:
            try:
                if attr==1:
                    parts=raw.split(b',')
                    self.playing=int(parts[0])==1
                    if len(parts)>2:self.elapsed=int(float(parts[2]))
                if attr==2:self.volume=max(0,min(100,round(float(raw)*100)))
            except (ValueError,OverflowError):pass
    def write(self,handle,value,now):
        self.pending=handle
        self.deadline=now+5000
        self.ble.gattc_write(self.conn,handle,value,1)
    def handle(self,e,d,now):
        b=self.ble
        c=d[0]
        if e==1:
            if self.conn is not None or self.phase!='PAIR':
                b.gap_disconnect(c)
                return
            self.conn=c
            self.phase='SECURE'
            self.deadline=now+30000
            try:b.gap_pair(c)
            except OSError:pass # May already be pairing.
            return
        if c!=self.conn:return
        if e==2:
            self.advertise(now)
            return
        if e==28:
            if not d[1]:raise ValueError('Encryption')
            if self.phase=='SECURE':
                if self.link and self.link.enabled:
                    self.phase='CONNECT'
                    self.deadline=0
                else:
                    self.phase='WAIT'
                    self.deadline=now+450
            return
        if e==18:
            if d[1]==self.update:self.update_value(d[2])
            return
        if e in (10,12,14) and d[1]:raise ValueError('Discovery')
        if e==9 and d[3]==bytes(self.uuid):self.service=d[1:3]
        elif e==10:
            if not self.service:
                if self.attempt>=5:raise ValueError('AMS')
                self.phase='WAIT'
                self.deadline=now+1500
                return
            self.phase='CHARS'
            b.gattc_discover_characteristics(c,*self.service)
        elif e==11:
            if d[4]==self.ids[0]:self.remote=d[2]
            if d[4]==self.ids[1]:self.update=d[2];self.end=d[1]
        elif e==12:
            if not self.remote or not self.update:raise ValueError('Characteristics')
            self.phase='DESC'
            b.gattc_discover_descriptors(c,self.update,self.end)
        elif e==13 and d[2]==self.ids[2]:self.cccd=d[1]
        elif e==14:
            if not self.cccd:raise ValueError('CCCD')
            self.phase='SUB'
            self.write(self.cccd,b'\x01\x00',now)
        elif e==17 and d[1]==self.pending:
            self.pending=None
            self.deadline=0
            if d[2]:
                if self.phase!='READY':raise ValueError('Subscribe')
                self.message='CMD ERROR'
                self.notice=now+1600
            elif self.phase=='SUB':
                self.phase='TRACK'
                self.write(self.update,b'\x02\x00\x02\x03',now)
            elif self.phase=='TRACK':
                self.phase='PLAYER'
                self.write(self.update,b'\x00\x01\x02',now)
            elif self.phase=='PLAYER':self.phase='READY'
    def tick(self,now):
        if self.ble is None:return
        try:
            if self.overflow:raise ValueError('Queue')
            for i in range(12):
                if not self.events:break
                e,d=self.events.pop(0)
                self.handle(e,d,now)
            self.save()
            if self.message and now>=self.notice:self.message=''
            if self.deadline and now>=self.deadline:
                if self.phase=='WAIT':
                    self.phase='AMS'
                    self.attempt+=1
                    self.deadline=now+7000
                    self.ble.gattc_discover_services(self.conn,self.uuid)
                else:raise ValueError('Timeout')
            if self.phase=='READY' and self.commands and self.pending is None:
                self.write(self.remote,bytes([self.commands.pop(0)]),now)
        except Exception as e:
            print('BikeOS BLE',self.phase,repr(e))
            if self.link and self.link.enabled and self.link.secure:
                self.phase='CONNECT'
                self.pending=None
                self.deadline=0
                self.overflow=False
                self.events=[]
                self.message='AMS ERROR'
            else:self.stop(self.phase+' ERROR')
