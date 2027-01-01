import os, socket, network, binascii, json, gc
ap=listener=None
clients=[]
ssid='BIKEOS'
key=ip=''
pin=''
def close(s):
    try:s.close()
    except OSError:pass
def stop():
    global listener,pin,key
    for c in clients:close(c[0])
    del clients[:]
    if listener:close(listener)
    listener=None
    key=''
    pin=''
    if ap:ap.active(False)
stage='OFF'
def mark(name):
    global stage
    stage=name
    print('BikeOS APP',name)
def start(pause):
    global listener,ap,pin,key,ip
    if listener is not None:return
    mark('INIT')
    gc.collect()
    key=binascii.hexlify(os.urandom(6)).decode().upper()
    ap=network.WLAN(network.AP_IF)
    mark('RADIO')
    ap.active(True)
    mark('CONFIG')
    ap.config(essid=ssid,password=key,authmode=3,txpower=5)
    if ap.config('authmode')!=3:raise ValueError('AP config')
    mark('IP')
    for _ in range(20):
        ip=ap.ifconfig()[0]
        if ip and ip!='0.0.0.0':break
        pause(25)
    else:raise OSError('AP IP')
    mark('APP')
    pin='%06d'%(int(binascii.hexlify(os.urandom(4)),16)%1000000)
    listener=socket.socket()
    listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    listener.bind((ip,80))
    listener.listen(3)
    listener.setblocking(False)
    mark('ON')
def reply(data,handler):
    lines=data.split(b'\r\n')
    method,path,_=lines[0].decode().split()
    headers={}
    for line in lines[1:]:
        if not line:break
        k,v=line.split(b':',1)
        headers[k.strip().lower()]=v.strip()
    if headers.get(b'host') not in (ip.encode(),(ip+':80').encode()):raise ValueError()
    if not pin or headers.get(b'x-bike-pin')!=pin.encode() or b'origin' in headers:
        return b'HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n'
    if method=='GET' and path=='/state':
        typ='application/json'
        body=json.dumps(handler('',0)).encode()
    elif method=='POST' and headers.get(b'x-bike')==b'1' and headers.get(b'origin',('http://'+ip).encode())==('http://'+ip).encode():
        if path=='/route':
            raw=data.split(b'\r\n\r\n',1)[1]
            if not 0<len(raw)<=13000 or int(headers.get(b'content-length',0))!=len(raw):raise ValueError()
            if any(x not in b'[],0123456789-' for x in raw) or raw.count(b'[')>501 or b'[[[' in raw:raise ValueError()
            body=json.dumps(handler('route',json.loads(raw.decode()))).encode()
            return b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n'+body
        _,cmd,n=path.split('/')
        if not cmd or len(n)>9:raise ValueError()
        typ='application/json'
        if cmd=='phone' and n=='1':
            fix=headers.get(b'x-bike-fix',b'')
            if len(fix)>90 or fix.count(b',')!=6:raise ValueError()
            body=json.dumps(handler(cmd,[int(x) for x in fix.split(b',')])).encode()
        else:body=json.dumps(handler(cmd,int(n))).encode()
    else:raise ValueError()
    return ('HTTP/1.1 200 OK\r\nConnection: close\r\nCache-Control: no-store\r\nX-Frame-Options: DENY\r\nContent-Type: %s; charset=utf-8\r\nContent-Length: %d\r\n\r\n'%(typ,len(body))).encode()+body
def tick(now,handler):
    if len(clients)<3:
        try:
            s,_=listener.accept()
            s.setblocking(False)
            clients.append([s,now+4000,b'',0])
        except OSError:pass
    for c in clients[:]:
        s,end,data,i=c
        try:
            if now>=end:raise ValueError()
            if i==0:
                part=s.recv(1024)
                if not part:raise ValueError()
                data+=part
                if len(data)>(17096 if data.startswith(b'POST /route ') else 4096):raise ValueError()
                if data.startswith(b'POST /route ') and b'\r\n\r\n' in data:
                    hdr,payload=data.split(b'\r\n\r\n',1)
                    if len(hdr)>4096:raise ValueError()
                    size=int(next(h.split(b':',1)[1].strip() for h in hdr.lower().split(b'\r\n') if h.startswith(b'content-length:')))
                    if not 0<size<=13000:raise ValueError()
                    if len(payload)<size:
                        c[2]=data
                        continue
                if b'\r\n\r\n' not in data:
                    c[2]=data
                    continue
                try:data=reply(data,handler)
                except Exception:data=b'HTTP/1.1 400 Bad Request\r\nConnection: close\r\nContent-Length: 0\r\n\r\n'
                c[2]=data
                c[3]=1
                i=1
            sent=s.send(data[i-1:i+1023])
            if not sent:raise ValueError()
            c[3]+=sent
            if c[3]<=len(data):continue
        except OSError as e:
            if e.args and e.args[0] in (11,35,110,116):continue
        except Exception:pass
        close(s)
        clients.remove(c)
