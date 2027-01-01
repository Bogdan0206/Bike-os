# Central link to AtomS3. Shares the existing AMS BLE controller.
import motion_wire as w,os,struct,math
class Motion:
    def __init__(self):
        self.enabled=False;self.conn=None;self.events=[];self.phase='OFF'
        self.values=None;self.last_rx=-10000;self.command=None;self.token=0
        self.restart=0;self.overflow=False;self.ride=None
    def accept(self,e,d):
        if not self.enabled:return False
        return e in (5,6,7,8) or (self.conn is not None and e in (9,10,11,12,13,14,15,16,17,18,21,28) and d[0]==self.conn)
    def irq(self,e,d):
        if e==5:
            if self.phase!='SCAN' or self.found or bytes(d[4]).find(self.uid)<0:return
            self.found=(d[0],bytes(d[1]))
            return
        if len(self.events)>=32:self.overflow=True;return
        if e in (7,8,9,11,13,15,18):d=tuple(d[:-1])+(bytes(d[-1]),)
        else:d=tuple(d)
        self.events.append((e,d))
    def enable(self,player,now):
        import bluetooth as bt
        self.enabled=True;self.player=player
        try:
            self.uid=bytes(bt.UUID(w.SERVICE));self.ids=(bytes(bt.UUID(w.READ)),bytes(bt.UUID(w.WRITE)))
            self.uuid=bt.UUID(w.SERVICE)
            if player.ble is None:player.start(now,False)
            if player.ble is None:raise OSError('BLE')
            self.b=player.ble;self.phase='WAIT';self.restart=now
        except Exception as e:
            print('Motion init',repr(e));self.disable();self.phase='ERROR'
    def close(self):
        if getattr(self,'b',None):
            try:
                if self.phase=='SCAN':self.b.gap_scan(None)
                if self.phase=='CONNECT':self.b.gap_connect(None)
                if self.conn is not None:self.b.gap_disconnect(self.conn)
            except Exception:pass
        self.conn=None;self.events=[];self.values=None;self.command=None
        self.last_rx=-10000;self.overflow=False;self.token=0
    def disable(self):
        self.enabled=False
        self.close();self.phase='OFF'
        p=getattr(self,'player',None)
        if p and p.ble is not None and (p.phase=='OFF' or 'ERROR' in p.phase):p.stop()
    def retry(self,now):
        self.close();self.phase='WAIT';self.restart=now+4000
    def scan(self,now):
        self.found=None;self.phase='SCAN';self.deadline=now+8000
        self.b.gap_scan(5000,180000,50000)
    def read(self,now,phase):
        self.phase=phase;self.deadline=now+3000;self.raw=None
        self.b.gattc_read(self.conn,self.rh)
    def write(self,now,data,phase):
        self.phase=phase;self.deadline=now+3000
        self.b.gattc_write(self.conn,self.wh,data,1)
    def handle(self,e,d,now):
        if e==6 and self.phase=='SCAN':
            if not self.found:self.retry(now);return
            self.phase='CONNECT';self.deadline=now+5500
            self.b.gap_connect(*self.found);return
        if e==7 and self.phase=='CONNECT':
            self.conn=d[0];self.service=None;self.rh=self.wh=0
            self.phase='SERVICE';self.deadline=now+3500
            self.b.gattc_discover_services(self.conn,self.uuid);return
        if e==8:
            if self.conn is None or d[0]==self.conn:self.retry(now)
            return
        if self.conn is None or not d or d[0]!=self.conn:return
        if e==9 and self.phase=='SERVICE' and d[3]==self.uid:self.service=d[1:3]
        elif e==10 and self.phase=='SERVICE':
            if d[1] or not self.service:raise ValueError('service')
            self.phase='CHARS';self.deadline=now+3500
            self.b.gattc_discover_characteristics(self.conn,*self.service)
        elif e==11 and self.phase=='CHARS':
            if d[4]==self.ids[0]:self.rh=d[2]
            if d[4]==self.ids[1]:self.wh=d[2]
        elif e==12 and self.phase=='CHARS':
            if d[1] or not self.rh or not self.wh:raise ValueError('characteristics')
            self.read(now,'CHALLENGE')
        elif e==15 and d[1]==self.rh:self.raw=d[2]
        elif e==16 and d[1]==self.rh:
            if d[2] or self.raw is None:raise ValueError('read')
            if self.phase=='CHALLENGE':
                challenge=w.unpack(b'C',self.raw)
                if challenge is None:raise ValueError('key')
                self.session=os.urandom(12)
                self.write(now,w.frame(b'H'+challenge,self.session),'AUTH')
            elif self.phase=='READ':
                p=w.unpack(b'T'+self.session,self.raw)
                if p is None:raise ValueError('auth')
                seq=w.number(p)
                if w.newer(seq,self.rxseq):
                    self.rxseq=seq;self.last_rx=now
                    flag,ax,ay,az,gx,gy,gz,token,cmd,unused=struct.unpack('<B6bBBB',p[2:])
                    self.values=(ax*.05,ay*.05,az*.05,gx*5,gy*5,gz*5) if flag&1 else None
                    if token and token!=self.token and 1<=cmd<=21:
                        self.token=token;self.command=cmd
                self.phase='READY';self.next_at=now+130
        elif e==17 and d[1]==self.wh:
            if d[2]:raise ValueError('write')
            if self.phase=='AUTH':
                self.rxseq=None;self.txseq=0;self.index=0;self.token=0
                self.phase='READY';self.next_at=now+150;self.next_status=now
            elif self.phase=='WRITE':self.phase='READY';self.next_at=now
    def send_status(self,now,speed,screen):
        p=self.player
        k=self.index
        if k==8:
            g=self.ride
            data=struct.pack('<IHHB',min(4294967295,g.mm//1000),min(65535,g.moving//60000),min(65535,g.max10),1) if g else bytes(9)
            kind=7
        elif k==0 or k==4:
            v=65535 if speed is None else int(min(65534,max(0,speed*10)))
            data=struct.pack('<BBBBH',1 if p.phase in ('READY','ANDROID') else 0,2 if p.playing is None else int(p.playing),255 if p.volume is None else p.volume,self.token,v)+bytes([screen])
            kind=0
        else:
            title=k<=3
            j=k-1 if title else k-5
            data=(w.ascii_label(p.title if title else p.artist)+b' '*27)[j*9:j*9+9]
            kind=(1 if title else 4)+j
        self.index=(k+1)%9
        self.txseq=(self.txseq+1)&65535
        self.write(now,w.frame(b'S'+self.session,w.status_packet(self.txseq,kind,data)),'WRITE')
        self.next_status=now+350
    def tick(self,now,speed,screen):
        if not self.enabled:return
        try:
            if self.player.ble is not self.b:raise ValueError('radio')
            if self.overflow:raise ValueError('queue')
            for i in range(12):
                if not self.events:break
                e,d=self.events.pop(0);self.handle(e,d,now)
            if self.phase=='WAIT' and now>=self.restart:self.scan(now)
            elif self.phase=='READY' and now>=self.next_at:
                if now>=self.next_status:self.send_status(now,speed,screen)
                else:self.read(now,'READ')
            elif self.phase not in ('READY','WAIT') and now>=self.deadline:self.retry(now)
            if now-self.last_rx>2000:self.values=None
        except Exception as e:
            print('Motion',self.phase,repr(e));self.retry(now)
    def summary(self):
        if self.values is None:return None
        x,y,z,gx,gy,gz=self.values
        norm=math.sqrt(x*x+y*y+z*z)
        roll=round(math.atan2(y,z)*180/math.pi) if .75<norm<1.25 else None
        pitch=round(math.atan2(-x,math.sqrt(y*y+z*z))*180/math.pi) if .75<norm<1.25 else None
        return norm,roll,pitch,max(abs(gx),abs(gy),abs(gz))
