import hostshim,bench
d=bench.boot()
exec("""
for lang in (0,1):
 cfg[0]=lang
 screen='menu';cursor=24;action(1,False);assert screen=='diag';paint(0)
 action(0,False);cursor=23;action(1,False);assert screen=='focus';paint(0)
focus=desk.Focus()
for i in range(4):
 action(1,False);advance(1000);action(1,False);advance(5000);assert focus.left==1499000
 action(1,False);screen='ride';advance(1499000);assert alerts==[10];paint(0);action(0,False)
 assert focus.left==(900000 if i==3 else 300000)
 screen='focus';action(1,False);advance(focus.left);assert alerts==[11];paint(0);action(0,False)
assert focus.rounds==4
screen='games';gpos=6;gps.v=0
remote.command=13;handle_remote();assert screen=='echo'
action(0,False)
for i in range(1,21):
 assert len(echo.seq)==i
 ms+=500;paint(0);ms+=i*800;echo.tick(ms,0,False);paint(0)
 for k in echo.seq[:]:
    remote.command=12+k;handle_remote()
assert echo.state=='won' and echo.best==20
paint(0);action(1,False);echo.tick(ms,5,False);assert echo.state=='stop'
screen='ride';page=15;cfg[6]=8;action(0,2);assert page==8
""",d)
print('Focus 4 rounds, diagnostics, 20 Echo rounds via remote, stop, shortcut OK')
