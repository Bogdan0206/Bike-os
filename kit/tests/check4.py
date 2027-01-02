import hostshim,bench
d=bench.boot()
exec("""
assert PAGES==22
for lang in (0,1):
 cfg[0]=lang
 for i in range(22):
    assert api('page',i)['page']==i
    paint(speed)
 for n in rideplus.levels:
    gps.total=n*1000000
    gps.v=20;gps.raw_speed=20;gps.mm=1500000;gps.moving=260000
    gps.splits=[180000];gps.split_ms=180000
    periods.valid=True;periods.rows[cfg[1]*3][1]=gps.total
    history=[[3200000,400000,310]]
    for cmd in range(16,21):
        remote.command=cmd;handle_remote()
        assert page==cmd%20
        paint(20)
    page=15;paint(20)
assert rideplus.gap(1500000,260000,180000,180000)==10
assert rideplus.eta(5000000,1000000,180000)==15
assert rideplus.eta(1,0,0) is None
assert rideplus.eta(0,0,0)==0
assert rideplus.rank(999999)==0 and rideplus.rank(1000000)==1
page=21;action(1,False);assert page==0
action(0,False);assert page==21
""",d)
print('22 pages + Web API, languages, 12 ranks, ETA, pace and shortcuts OK')

exec("""
screen='settings';setting=6;action(1,False);assert screen=='screens'
paint(0)
action(0,False);action(1,True);assert cfg[6]==1
action(0,True);assert screen=='settings'
screen='ride';page=0
api('screens',((1<<21)|4)*32+2)
assert page==2
action(1,False);assert page==21
action(1,False);assert page==2
remote.command=6;handle_remote();assert page==21
remote.command=7;handle_remote();assert page==2
api('screens',32)
assert page==0
screen='settings';setting=6;action(1,False);action(1,False)
assert page_mask==1
action(0,True)
for bad in (0,33,1<<27):
    try:api('screens',bad)
    except ValueError:pass
    else:raise AssertionError()
""",d)
reloaded=bench.boot()
assert reloaded['page_mask']==1 and reloaded['page']==0
assert reloaded['preferences'].put([1,1,0,1,0,1,8,300,0])
legacy=bench.boot()
assert legacy['page_mask']==(1<<22)-1 and legacy['page']==8
print('Screen selection, Atom, restart and legacy migration OK')

# Local input and power transitions, no actual reset or deep sleep.
import sys,types
d=bench.boot()
exec('down=[None,None]'+open('main.py').read().split('down=[None,None]',1)[1].split('dirty=True\ndrawn=start')[0],d)
pressed=[1,1]
d['buttons']=[lambda:pressed[0],lambda:pressed[1]]
def poll(t,a,b):
    pressed[:]=[a,b]
    d['time'].ticks_ms=lambda:t
    d['poll']()
poll(0,0,1);poll(100,0,0);poll(1599,0,0)
assert d['power_pick']==-1
poll(1600,0,0);poll(2000,0,1);poll(2300,1,1)
assert d['power_pick']==0 and not d['pending']
d['paint'](0)
key=d['power_key']
key(0,False);key(1,False);d['paint'](0)
key(1,False);assert d['power_confirm']
key(0,False);assert not d['power_confirm']
calls=[]
sys.modules['machine']=types.SimpleNamespace(reset=lambda:calls.append('reset'),deepsleep=lambda:calls.append('sleep'))
sys.modules['esp32']=types.SimpleNamespace(WAKEUP_ALL_LOW=0,wake_on_ext0=lambda **kw:calls.append('wake' if kw=={'pin':d['buttons'][1],'level':0} else 'wrong'))
sys.modules['lcd']=types.SimpleNamespace(cmd=lambda *a:None,power=lambda v:None)
key(1,False);key(1,True)
assert calls==['sleep']
key(0,False);key(1,False);key(1,True)
assert calls[-1]=='reset'
key(0,False);key(1,False);key(1,True)
assert calls==['sleep','reset','wake','sleep']
d['checkpoint']=lambda:False
key(1,False);key(1,True)
assert d['power_error']=='FLASH ERROR' and len(calls)==4
print('Power chord, confirmation, wake, reset and save failure OK')
