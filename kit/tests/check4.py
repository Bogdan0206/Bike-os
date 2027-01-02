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
