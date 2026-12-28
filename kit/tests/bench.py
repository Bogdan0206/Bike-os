# Execute from a disposable copy of fs with MicroPython 1.25 unix.
import sys,os,time
class Pin:
    IN=PULL_UP=0
    def __init__(self,*a):pass
    def __call__(self):return 1
class UART:
    data=b''
    def __init__(self,*a,**kw):assert kw['rx']==18 and kw['baudrate']==9600
    def any(self):return len(self.data)
    def read(self,n):
        s=self.data[:n]
        self.data=self.data[n:]
        return s
class Mock:
    def __getattr__(self,key):return lambda *args:None
fb=pwm=Mock()
buf=bytearray(54400)
show=rgb=sleep_ms=lambda *args:None
def text(s,x,y,c=1,big=False,center=True):
    if big:assert all(a in '0123456789.:-+' for a in s),s
for name in ('lcd','network','machine'):sys.modules[name]=type('Hardware',(),dict(fast=True,Pin=Pin,UART=UART,fb=fb,pwm=pwm,buf=buf,show=show,rgb=rgb,text=text,sleep_ms=sleep_ms))
def line(msg):
    check=0
    for b in msg.encode():check^=b
    return ('$%s*%02X\r\n'%(msg,check)).encode()
def rmc(t,v='10.0',flag='A'):
    return line('GNRMC,'+t+','+flag+',5545.1234,N,09255.4321,E,'+v+',045.0,241226,,,A')
def boot():
    d={'line':line,'rmc':rmc}
    exec(open('main.py').read().split('down=[None,None]')[0],d)
    return d
def run():
    d=boot()
    exec(open('cases.txt').read(),d)
    b=boot()
    assert b['gps'].total==d['gps'].total>0 and b['gps'].mm==0 and b['cfg'][0]==1
    assert b['records'][1]==7 and b['best']==321
    with open('trip'+str(b['ride_store'].seq%2),'w') as f:f.write('[1,')
    assert boot()['gps'].total>0
    print('Restart and interrupted save OK')
if __name__=='__main__':run()
