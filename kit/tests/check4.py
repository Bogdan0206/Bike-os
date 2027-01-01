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
