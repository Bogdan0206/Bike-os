import hostshim,bench
d=bench.boot()
exec("""
assert cursor==0
screen='menu'
for i in range(25):
    assert cursor==i
    paint(speed)
    action(0,False)
assert cursor==0
cursor=22;action(1,False);assert screen=='motion'
paint(speed)
action(0,False);assert screen=='menu'
screen='ride';page=0
remote.command=7;handle_remote();assert page==1
remote.command=8;handle_remote();assert running
remote.command=9;handle_remote();assert counting
chrono=1234;remote.command=10;handle_remote();assert laps==[1234]
gps.v=20;remote.command=11;handle_remote();assert screen=='ride'
gps.v=0;remote.command=11;handle_remote();assert screen=='games'
remote.command=13;handle_remote();assert screen=='snake'
""",d)
print('Menu, page, timer, stopwatch, lap and motion-gated game control OK')
