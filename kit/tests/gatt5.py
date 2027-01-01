import os,tempfile,sys,json,shutil,pathlib,base64
src=pathlib.Path(__file__).resolve().parents[1]/'firmware/fs'
sys.path.insert(0,str(src))
import hostshim,bench
class Radio:
    FLAG_WRITE=8
    FLAG_READ=2
    UUID=staticmethod(lambda s:bytes.fromhex(s.replace('-','')))
    def __init__(self):self.data={}
    def gatts_register_services(self,services):return [[1,2,3,4,5]]
    def gatts_set_buffer(self,h,n):pass
    def gatts_write(self,h,b):self.data[h]=b
    def gatts_read(self,h):return self.data[h]
with tempfile.TemporaryDirectory() as tmp:
    for n in ('boot.dat','main.py'):shutil.copy(src/n,tmp)
    os.chdir(tmp)
    d=bench.boot()
    l=d['link']
    b=Radio()
    l.register(b,b)
    l.begin()
    l.pin='012345'
    l.irq(1,(1,))
    l.irq(3,(1,1))
    assert not l.queue
    l.irq(28,(1,True))
    for raw in json.load(sys.stdin):
        b.data[1]=base64.b64decode(raw)
        l.irq(3,(1,1))
        l.tick(0,d['api'])
    print(json.dumps([base64.b64encode(b.data[i]).decode() for i in l.out]))
    l.irq(2,(1,))
    assert not l.ready and not any(b.data[i] for i in l.out)
    l.armed=True
    l.sense([2,0,0,0,0,0],100)
    assert l.event=='MOVE'
    l.armed=False
    l.sense([4,0,0,0,0,0],1000)
    l.sense([1,0,0,0,0,0],3000)
    assert l.event=='IMPACT'
