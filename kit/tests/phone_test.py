import sys,pathlib,datetime
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'firmware/fs'))
import nav,bench
g=nav.GPS()
dates=[]
g.count=lambda date,*args:dates.append(date)
def sample(ms):
    return [ms,1000000,-2000000,500,-1,-9999,4]
g.feed(bench.rmc('235958'),0)
g.mobile(sample(nav.DAY-1000),1000)
g.feed(bench.rmc('235959',flag='V'),1010)
assert g.phone and g.mm==0
g.mobile(sample(nav.DAY),2000)
assert dates[-2:]==['010100','020100'] and g.mm==5000 and g.moving==1000
g.mobile(sample(nav.DAY),3000)
g.mobile(sample(nav.DAY-50),3300)
assert g.mm==5000 and g.last==2000
for i,x in enumerate([-1,90000001,180000001,4167,360,10001,31]):
    p=sample(nav.DAY+1)
    p[i]=x
    try:g.mobile(p,3500)
    except ValueError:pass
    else:raise AssertionError(i)
g.expire(4501)
assert g.v is None and not g.phone and g.pos is None
g.feed(bench.rmc('000004'),4600)
assert g.state(4600)=='FIX' and g.mm==5000
for day in [59,365,366,1460,1461,9862,36524]:
    g.mobile(sample(day*nav.DAY),5000)
    assert dates[-1]==(datetime.date(2000,1,1)+datetime.timedelta(days=day)).strftime('%d%m%y')
