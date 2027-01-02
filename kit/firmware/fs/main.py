# BikeOS GPS - T-Display S3
from bike_version import VERSION
import time,math,random,json,gc
from lcd import fb,buf,show,pwm,text,rgb,Pin,sleep_ms
buttons=[Pin(i,Pin.IN,Pin.PULL_UP) for i in (0,14)]
import coach,nav,storage,media,targets,way,motion
option=0
player=media.Player()
remote=motion.Motion()
player.motion=remote
import connect5
link=player.link=connect5.Link()
points=[]
from machine import UART
gps=nav.GPS()
uart=None
try:
    uart=UART(1,baudrate=9600,tx=17,rx=18,timeout=0,timeout_char=0,rxbuf=4096)
except Exception as exc:
    gps.error=True
    print('GPS UART:',exc)
ride_store=storage.Store('trip')
preferences=storage.Store('prefs')
cfg=[0,1,0,1,0,1,0,300,0]
import rideplus,desk
focus=desk.Focus()
echo=desk.Echo()
PAGES=22
ALL_PAGES=(1<<PAGES)-1
page_mask=ALL_PAGES
pick_screen=0
def next_screen(current,step,mask):
    for _ in range(PAGES):
        current=(current+step)%PAGES
        if mask & (1<<current):return current
    return 0
def set_screens(mask,first):
    global page_mask,page
    if not (0<mask<=ALL_PAGES and 0<=first<PAGES and mask&(1<<first)):raise ValueError()
    page_mask=mask
    cfg[6]=first
    if not mask&(1<<page):page=first
def screen_name(index):
    return tr(('СКОРОСТЬ И ЧАСЫ','СКОРОСТЬ','КРУПНЫЕ ЦИФРЫ','СПОРТ','ЧАСЫ','К СТАРТУ','СТАТИСТИКА','ДАННЫЕ GPS','КРУПНЫЕ ЧАСЫ','СТРЕЛОЧНЫЕ ЧАСЫ','ЗА МИНУТУ','МУЗЫКА','ДОМОЙ','МАРШРУТ','КАРТА РЯДОМ','КОММЕНТАРИИ','ЦЕЛЬ ДНЯ','ТЕМП НА КМ','РЕКОРДЫ','ВЕЛОКОТ','CONNECT','ТОЧКИ МАРШРУТА'),
              ('SPEED AND TIME','SPEED','BIG DIGITS','SPORT','CLOCK','TO START','STATISTICS','GPS DATA','BIG CLOCK','ANALOG CLOCK','LAST MINUTE','MUSIC','HOME','ROUTE MAP','NEARBY MAP','COMMENTS','DAILY GOAL','PACE','RECORDS','BIKE CAT','CONNECT','WAYPOINTS'))[index]
limits=[2,2,8,3,2,2,PAGES,6000,7]
try:
    a=preferences.data or []
    if len(a) in (9,10) and a[7]>0 and all(type(i)==int and 0<=i<n for i,n in zip(a,limits)):
        cfg=a[:9]
        if len(a)==10 and type(a[9])==int and 0<a[9]<=ALL_PAGES and a[9]&(1<<cfg[6]):page_mask=a[9]
except Exception:pass
def tr(r,e):return e if cfg[0] else r
def light():pwm.duty((220,580,1000)[cfg[3]])
if cfg[5]:
    with open('boot.dat','rb') as f:
        while True:
            start=time.ticks_ms()
            if f.readinto(buf)!=len(buf):break
            show()
            light()
            sleep_ms(max(1,80-time.ticks_diff(time.ticks_ms(),start)))
    fb.fill(0)
    text(tr('ПРИВЕТ!','HELLO!'),160,48,2)
    text(tr(('УДАЧНОЙ ПОЕЗДКИ!','ПОПУТНОГО ВЕТРА!','РОВНЫХ ДОРОГ!'),('ENJOY YOUR RIDE!','HAVE A NICE DAY!','RIDE SAFE!'))[random.getrandbits(12)%3],160,94)
    show()
    sleep_ms(850)
print("BikeOS "+VERSION+" / Block LCD / GPS")
light()
start=last=time.ticks_ms()
elapsed=dist=peak=0.
page=cfg[6]
# All spans use a wrap-safe monotonic counter, independent of clock edits.
ms=0
wall=None
timer_ms=cfg[7]*1000
running=False
chrono=0
counting=False
laps=[]
lastlap=0
rest=(0,15,30,45,60,90,120)
nextrest=rest[cfg[8]]*60000
alarm=None
alerts=[]
screen='ride'
cursor=setting=field=lapno=0
digits=[0,0,0,0]
status=''
def local():
    if wall is None:return None
    return ((ms+wall)//1000+(7 if cfg[1] else 3)*3600)%86400
def hm(t):
    if t is None:return '--:--'
    return '%02d:%02d'%(t//3600,t//60%60)
def duration(n):
    n=n//1000
    return '%02d:%02d'%(n//60%100,n%60)
sports=('interval','goal','water')
plans=((30,30,6),(60,60,5),(120,60,4),(180,120,5))
goals=(1,3,5,10,15,20,30,50,100)
drinks=(10,15,20,30,45,60)
plan=gi=wi=0
active=False
training=0
origin=None
water_at=0
goal_ms=0
service_steps=(0,50,100,200,300,500,1000,2000)
service_idx=service_pick=service_base=0
notified=False
def service_left():
    if not service_idx:return None
    return max(0,service_steps[service_idx]*1000000+service_base-gps.total)
def estimate():
    if origin is None or not gps.v:return None
    span=gps.moving-goal_ms
    delta=dist-origin
    if span<10000 or delta<=0:return None
    return max(0,round((goals[gi]-delta)*span/(1000*delta)))
def eta_label():
    n=estimate()
    if n is None:return tr('ПАУЗА','PAUSED') if gps.v==0 else tr('ЖДЁМ GPS','WAIT GPS') if gps.v is None else tr('РАСЧЁТ','CALCULATING')
    return '%02d:%02d:%02d'%(n//3600,n//60%60,n%60)
def phase():
    a,b,k=plans[plan]
    seconds=training//1000
    cycle=seconds//(a+b)
    pos=seconds%(a+b)
    return (cycle+1,pos>=a,(a if pos<a else a+b)-pos)
def sport(which,key):
    global plan,gi,wi,training,active,origin,water_at,goal_ms
    if which=='interval':
        if key:active=not active
        elif training or active:active=False;training=0
        else:plan=(plan+1)%len(plans)
    elif which=='goal':
        goal_ms=gps.moving
        if key:origin=dist if origin is None else None
        elif origin is None:gi=(gi+1)%len(goals)
        else:origin=dist
    elif which=='water':
        if key:water_at=0 if water_at else ms+drinks[wi]*60000
        else:
            wi=(wi+1)%len(drinks)
            if water_at:water_at=ms+drinks[wi]*60000
def progress(delta):
    global training,active,origin,water_at
    if active:
        training+=delta
        a,b,k=plans[plan]
        if training>=(a+b)*k*1000:
            active=False
            training=0
            if 3 not in alerts:alerts.append(3)
    if origin is not None and dist-origin>=goals[gi]:
        origin=None
        if 4 not in alerts:alerts.append(4)
    if water_at and ms>=water_at:
        water_at+=((ms-water_at)//(drinks[wi]*60000)+1)*drinks[wi]*60000
        if 5 not in alerts:alerts.append(5)
def sport_info():
    return [plan,active,training,phase(),gi,None if origin is None else round(dist-origin,3),wi,max(0,water_at-ms)]
def sport_view():
    start=tr('СТАРТ','START')
    stop=tr('СТОП','STOP')
    select=tr('ВЫБОР','SELECT')
    reset=tr('СБРОС','RESET')
    if screen=='interval':
        a,b,k=plans[plan]
        lap,easy,left=phase()
        head(tr('ИНТЕРВАЛЫ','INTERVALS')+'  %d/%d'%(lap,k))
        text(duration(left*1000),160,34,1,2)
        label=tr('ОТДЫХ','REST') if easy else tr('ТЕМП','PACE')
        text((label if active else tr('ПАУЗА','PAUSED') if training else tr('СЕК','SEC'))+'  %d + %d'%(a,b),160,113,2)
        hints(reset if active or training else select,tr('ПАУЗА','PAUSE') if active else start)
    elif screen=='goal':
        head(tr('ЦЕЛЬ','GOAL')+'   GPS')
        done=0 if origin is None else max(0,dist-origin)
        text('%.2f / %d '%(done,goals[gi])+tr('КМ','KM'),160,44,2)
        fb.fill_rect(20,79,280,8,3)
        fb.fill_rect(20,79,min(280,int(done*280/goals[gi])),8,2)
        if origin is not None:text(tr('ОСТАЛОСЬ ','LEFT ')+eta_label(),160,105)
        hints(select if origin is None else reset,start if origin is None else stop)
    else:
        head(tr('ВОДА','WATER')+'   %d '%drinks[wi]+tr('МИН','MIN'))
        text(duration(((water_at-ms+999)//1000)*1000) if water_at else tr('ВЫКЛ','OFF'),160,42,1,2 if water_at else False)
        hints(select,stop if water_at else start)

def advance(delta):
    global ms,timer_ms,running,chrono,nextrest,alarm
    ms+=delta
    focus.tick(delta,alerts)
    progress(delta)
    if counting:chrono+=delta
    if running:
        timer_ms=max(0,timer_ms-delta)
        if timer_ms==0:
            running=False
            alerts.append(0)
    if nextrest and ms>=nextrest:
        nextrest=ms+rest[cfg[8]]*60000
        if 1 not in alerts:alerts.append(1)
    if alarm is not None and ms>=alarm:
        alarm=None
        alerts.append(2)
periods=targets.Targets()
gps.count=lambda s,t,n,dt:periods.add(s,t,n,dt,cfg[1],alerts)
period=0
presets=(0,1,3,5,10,15,20,25,30,40,50,75,100,150,200,250,300,400,500,750,1000,1500,2000)
def dated():return periods.valid and gps.v is not None
def change_target(i,n):
    old=periods.snapshot()
    periods.set(i,n)
    if checkpoint():return True
    periods.restore(old)
    return False
history=[]
hist=0
badges=(1,5,10,25,50,100,250,500,1000,2500,5000,10000)
trip_mark=0
speed=0.
def save():
    global status
    if not preferences.put(cfg+[page_mask]):status='FLASH ERROR'
def checkpoint():
    global trip_mark
    trip_mark=ms
    return ride_store.put([gps.mm,gps.total,gps.moving,gps.max10,list(gps.home) if gps.home else None,records[:],best,history[:],gps.splits[:],gps.split_ms,service_idx,service_base,periods.snapshot()])
def new_trip():
    global dist,elapsed,peak,origin
    global history,hist,status
    previous=history
    if gps.mm:
        history=[[gps.mm,gps.moving,gps.max10]]+history[:19]
    saved=gps.mm,gps.moving,gps.max10,gps.home,gps.back,gps.ts,gps.splits,gps.split_ms
    gps.reset()
    if not checkpoint():
        gps.mm,gps.moving,gps.max10,gps.home,gps.back,gps.ts,gps.splits,gps.split_ms=saved
        history=previous
        status='FLASH ERROR'
        return
    hist=0
    trace[:]=bytes([255]*60)
    dist=elapsed=peak=0.
    origin=None
def navigation(packet=None):
    global speed,dist,elapsed,peak,wall,alarm,notified
    old=gps.seq
    gps.expire(ms)
    if packet is not None:gps.mobile(packet,ms)
    if uart is not None:
        try:
            size=uart.any()
            if size:gps.feed(uart.read(min(size,2048)) or b'',ms)
            gps.error=False
        except OSError:
            gps.error=True
            if not gps.phone:gps.lose()
    if old!=gps.seq and gps.ts is not None:
        before=wall
        wall=gps.ts-ms
        if alarm is not None and before is not None:
            diff=(wall-before+43200000)%nav.DAY-43200000
            if abs(diff)>2000:alarm=ms+(alarm-ms-diff)%nav.DAY
    speed=gps.v or 0.
    dist=gps.mm/1000000
    elapsed=gps.moving/1000
    peak=gps.max10/10
    if service_left()==0 and not notified:
        if 6 not in alerts:alerts.append(6)
        notified=True
    if ms-trip_mark>=60000:checkpoint()
def check_save():
    return ride_store.failed or preferences.failed
def edit(kind,n):
    global screen,digits,field
    screen=kind
    field=0
    digits=[int(a) for a in n if a!=':']
import portal
app_error=''
def stop_wifi():
    gps.end_phone()
    gps.phone_stamp=-1
    way.access=0
    try:portal.stop()
    except Exception as e:print('APP stop:',repr(e))
def toggle_ble():
    global app_error
    app_error=''
    if link.enabled:
        player.stop()
        gps.end_phone()
        gps.phone_stamp=-1
        return
    if portal.listener or player.conn is not None:
        app_error='RADIO BUSY'
        return
    try:
        if player.ble is None:player.start(ms,False)
        if player.ble is None:raise ValueError()
        link.begin()
        player.advertise(ms)
    except Exception:
        player.stop()
        app_error='BLE'
def toggle_wifi():
    global app_error
    app_error=''
    if player.ble is not None:
        app_error='BT ON'
        return
    if portal.listener is not None:
        stop_wifi()
        light()
        return
    try:
        # Keep the display backlight low through RF calibration. No flash writes here.
        pwm.duty(80)
        fb.fill(0)
        head('BIKE OS CONNECT')
        text(tr('ЗАПУСК WI-FI','STARTING WI-FI'),160,70,2)
        show()
        sleep_ms(120)
        portal.start(sleep_ms)
        sleep_ms(200)
    except Exception as e:
        app_error=portal.stage
        print('APP failed',app_error,repr(e))
        stop_wifi()
    finally:
        light()

def api(cmd,n):
    global dirty,wall,alarm,timer_ms,running,chrono,counting,lastlap,lapno,nextrest,page,screen
    if link.ready and link.audio:
        title,artist,playing,t,duration=link.audio
        player.phase='ANDROID'
        player.title=media.label(title,False)
        player.artist=media.label(artist,False)
        player.playing=bool(playing)
        player.elapsed=t
        player.duration=duration
    elif player.phase=='ANDROID':
        player.phase='CONNECT'
        player.title=player.artist=''
    if link.ready and link.latest is not None and gps.pos is None and alarm is None:
        wall=link.latest-ms
    if cmd:
        if cmd in ('locations','route'):
            if not portal.listener or ms>=way.access or not gps.pos or not way.home:raise ValueError()
            if cmd=='locations':return [gps.pos,way.home]
            way.upload(n,gps.pos)
            page=13
            if screen=='cat':stop_film()
            if screen=='settings':save()
            screen='ride'
            dirty=True
            way.access=0
            return [len(way.path)]
        if cmd=='phone' and type(n)==list:
            navigation(n)
        elif cmd=='weather' and link.ready:
            if type(n)!=list or len(n)!=3 or not all(type(x)==int for x in n) or not (-100<=n[0]<=80 and 0<=n[1]<=500 and 0<=n[2]<=100):raise ValueError()
            link.weather=(ms,n)
        elif cmd=='track' and link.ready:
            if type(n)!=list or len(n)>12 or not all(way.valid(x) for x in n):raise ValueError()
            points[:]=n
            page=21
            screen='ride'
        elif cmd=='guard' and link.ready and n in (0,1):
            link.armed=bool(n)
            link.event=''
            link.hit=0
        elif cmd=='ams' and link.ready and player.phase=='CONNECT':
            player.phase='WAIT'
            player.attempt=0
            player.deadline=ms+100
        elif cmd=='media' and link.ready and 0<=n<=6:player.command(n)
        elif cmd=='save':
            if not checkpoint():raise OSError()
        elif cmd in ('target0','target1','target2') and 0<=n<=9999:
            if not change_target(int(cmd[-1]),n):raise OSError()
        elif cmd in sports and n in (0,1):sport(cmd,n)
        elif cmd=='sync' and 0<=n<86400000 and gps.pos is None:
            wall=n-ms
            alarm=None
        elif cmd=='timer' and 1<=n<=5999:
            running=False
            timer_ms=n*1000
            if cfg[7]!=n:
                cfg[7]=n
                save()
        elif cmd=='run':
            if not timer_ms:timer_ms=cfg[7]*1000
            running=bool(n)
        elif cmd=='chrono':counting=bool(n)
        elif cmd=='lap' and counting:
            laps.insert(0,chrono-lastlap)
            if len(laps)>10:laps.pop()
            lastlap=chrono
        elif cmd=='clear' and not counting:
            chrono=lastlap=lapno=0
            del laps[:]
        elif cmd=='alarm' and wall is not None and -1<=n<1440:
            alarm=None if n==-1 else ms+((n*60000-ms-wall-(7 if cfg[1] else 3)*3600000)%86400000 or 86400000)
        elif cmd=='dismiss' and alerts:alerts.pop(0)
        elif cmd=='screens' and type(n)==int:
            set_screens(n>>5,n&31)
            save()
        elif cmd=='page' and 0<=n<PAGES:
            if screen=='settings':save()
            if screen=='cat':stop_film()
            page=n
            screen='ride'
        elif cmd.startswith('cfg') and len(cmd)==4:
            i=int(cmd[3])
            if i not in opts or not 0<=n<limits[i]:raise ValueError()
            if i==6 and not page_mask&(1<<n):
                set_screens(page_mask|(1<<n),n)
                save()
            elif cfg[i]!=n:
                cfg[i]=n
                if i==8:nextrest=ms+rest[n]*60000 if n else 0
                light()
                save()
        else:raise ValueError()
        dirty=True
    return dict(version=VERSION,boardMV=connect5.voltage() if link.ready else None,
        audio=[link.command_id,link.key],camera=link.camera,guard=link.armed,event=link.event,ram=gc.mem_free(),
        music=[player.phase,player.title[:32],player.artist[:24],player.elapsed,player.duration] if link.ready else None,
        position=gps.pos if link.ready and link.tracking else None,
        motion=remote.phase,motionAxes=remote.values,targets=periods.goals,dated=dated(),progress=[periods.rows[cfg[1]*3+i][1] for i in range(3)],kmCount=gps.mm//1000000,eta=estimate(),splits=gps.splits,service=service_left(),sport=sport_info(),cfg=cfg,screenMask=page_mask,page=page,gps=gps.state(ms),sat=gps.sats,alt=gps.alt if gps.pos else None,home=gps.back,heading=gps.course,odo=round(gps.total/1000000,2),moving=gps.moving,flash=check_save(),speed=None if gps.v is None else round(speed,1),dist=round(dist,2),peak=round(peak,1),clock=hm(local()),timer=timer_ms,run=running,chrono=chrono,count=counting,laps=laps,alarm=hm(None if alarm is None else (wall+alarm+(7 if cfg[1] else 3)*3600000)//1000%86400),alerts=alerts)

games=('snake','race','ball','reaction','coin','dice','echo')
arcades=games[:3]
gpos=0
records=[0,0,0]
stage='intro'
turns=[]
def game_titles():
    return tr(('ЗМЕЙКА','ГОНКА','МЯЧ','РЕАКЦИЯ','МОНЕТКА','КУБИК','ЭХО'),('SNAKE','RACE','BALL','REACTION','COIN','DICE','ECHO'))
def food_at():
    free=420-len(body)
    if not free:return -1
    n=random.getrandbits(16)%free
    taken=set(body)
    for i in range(420):
        if i not in taken:
            if not n:return i
            n-=1
def arcade_start():
    global stage,score,nextframe,body,food,direction,lane,obstacle,oy,px,bx,by,vx,vy
    stage='play'
    score=0
    nextframe=ms+350
    if screen=='snake':
        body=[220,219,218,217]
        food=food_at()
        direction=0
        del turns[:]
    elif screen=='race':
        lane=2
        obstacle=random.getrandbits(10)%5
        oy=31
    else:
        px=160
        bx=160
        by=109
        vx=4
        vy=-5
def arcade_press(key):
    global screen,stage,nextframe,lane,px
    if stage!='play':
        if not key:screen='games'
        elif stage=='pause':
            stage='play'
            nextframe=ms+350
        else:arcade_start()
    elif screen=='snake':
        if len(turns)<2:turns.append(2*key-1)
    elif screen=='race':lane=max(0,min(4,lane+2*key-1))
    else:px=max(37,min(283,px+(2*key-1)*25))
def arcade_tick():
    global score,stage,nextframe,direction,food,oy,obstacle,bx,by,vx,vy
    if stage!='play' or ms<nextframe:return False
    if alerts:
        stage='pause'
        return True
    if screen=='snake':
        nextframe=ms+max(105,245-6*score)
        if turns:direction=(direction+turns.pop(0))%4
        x=body[0]%30+(1,0,-1,0)[direction]
        y=body[0]//30+(0,1,0,-1)[direction]
        pos=30*y+x
        if not (0<=x<30 and 0<=y<14) or (pos in body and pos!=body[-1]):stage='over'
        else:
            body.insert(0,pos)
            if pos==food:
                score+=1
                food=food_at()
                if food<0:stage='win'
            else:body.pop()
    elif screen=='race':
        nextframe=ms+max(42,95-score*2)
        oy+=7
        if oy+18>137 and oy<161 and lane==obstacle:stage='over'
        elif oy>161:
            score+=1
            oy=31
            obstacle=random.getrandbits(10)%5
    else:
        nextframe=ms+max(32,60-score)
        bx+=vx
        by+=vy
        if bx<=11 or bx>=309:
            vx=-vx
            bx=max(11,min(309,bx))
        if by<37:by=37;vy=5
        if vy>0 and 146<=by<151 and abs(bx-px)<=36:
            score+=1
            vy=-5
            vx=(1 if bx>=px else -1)*(3+abs(bx-px)//10)
        if by>=163:stage='over'
    records[gpos]=max(records[gpos],score)
    return True
def arcade_draw():
    title=game_titles()[gpos]
    if stage!='play':
        head(title)
        if stage=='intro':
            text(tr(('СОБИРАЙ ЕДУ','ОБЪЕЗЖАЙ БЛОКИ','ОТБИВАЙ МЯЧ'),('EAT THE DOTS','DODGE THE BLOCKS','BOUNCE THE BALL'))[gpos],160,43,2)
            text(tr('A ВЛЕВО   B ВПРАВО','A LEFT   B RIGHT'),160,74)
        else:
            text(tr('ПАУЗА','PAUSED') if stage=='pause' else tr('ПОБЕДА','YOU WIN') if stage=='win' else tr('ИГРА ОКОНЧЕНА','GAME OVER'),160,43,2)
            text(tr('ОЧКИ ','SCORE ')+str(score),160,74)
        text(tr('РЕКОРД ','BEST ')+str(records[gpos]),160,107,3)
        hints(tr('ВЫХОД','EXIT'),tr('ДАЛЬШЕ','RESUME') if stage=='pause' else tr('СТАРТ','START'))
        return
    text(title,68,4,2)
    text(str(score),160,4)
    text('MAX '+str(records[gpos]),253,4,3)
    fb.rect(6,27,308,143,3)
    if screen=='snake':
        for i,k in enumerate(body):fb.fill_rect(10+k%30*10,29+k//30*10,9,9,1 if not i else 2)
        x=10+food%30*10
        y=29+food//30*10
        fb.fill_rect(x+3,y,3,9,1)
        fb.fill_rect(x,y+3,9,3,1)
    elif screen=='race':
        for x in range(70,251,60):
            for y in range(32,160,20):fb.vline(x,y,8,3)
        x=40+60*lane
        fb.fill_rect(x-13,143,26,17,2)
        fb.fill_rect(x-7,137,14,9,2)
        fb.fill_rect(x-7,146,14,4,0)
        fb.fill_rect(23+60*obstacle,oy,34,min(18,168-oy),1)
    else:
        fb.fill_rect(px-32,151,64,7,2)
        fb.fill_rect(bx-4,by-4,9,9,1)

extras=('reaction','coin','dice','counter')
game='ready'
due=signal=result=best=counter=rolls=flips=0
coin=die=None
try:
    mm0,total0,mov0,max0,home0,rec0,best0=(ride_store.data or [])[:7]
    if (len(rec0)==3 and all(type(x)==int and x>=0 for x in [mm0,total0,mov0,max0,best0]+rec0)
        and (home0 is None or (len(home0)==2 and all(type(x)==int for x in home0)))):
        gps.mm,gps.total,gps.moving,gps.max10=mm0,total0,mov0,max0
        gps.home=tuple(home0) if home0 else None
        records,best=rec0,best0
        if len(ride_store.data)>7:
            history=[row for row in ride_store.data[7][:20] if type(row)==list and len(row)==3 and all(type(n)==int and n>=0 for n in row)]
        if len(ride_store.data)>=12:
            rows,mark,idx,base=ride_store.data[8:12]
            if type(mark)==int and 0<=mark<=gps.moving and type(rows)==list and all(type(n)==int and n>0 for n in rows):
                gps.splits,gps.split_ms=rows[:10],mark
            if type(idx)==int and 0<=idx<len(service_steps) and type(base)==int and 0<=base<=gps.total:
                service_idx,service_base=idx,base
        if len(ride_store.data)>12:periods.restore(ride_store.data[12])
except (ValueError,TypeError):pass
def play(key,pressed=None):
    global game,due,result,best,counter,coin,die,flips,rolls
    if screen=='reaction':
        if not key:game='ready'
        elif game=='wait':game='early'
        elif game=='go':
            result=time.ticks_diff(time.ticks_ms() if pressed is None else pressed,signal)
            if result<0:game='early'
            else:
                game='done'
                if not best or result<best:best=result
        else:
            game='wait'
            due=ms+1200+random.getrandbits(12)
    elif screen=='counter':counter=max(0,min(99999,counter+2*key-1))
    elif screen=='coin':
        if key:
            coin=random.getrandbits(1)
            flips+=1
        else:coin=None;flips=0
    elif screen=='dice':
        if key:
            die=random.getrandbits(3)
            while die>=6:die=random.getrandbits(3)
            rolls+=1
        else:die=None;rolls=0
def extra_view():
    reset=tr('СБРОС','RESET')
    if screen=='reaction':
        head(tr('РЕАКЦИЯ','REACTION'))
        if game=='go':
            fb.fill_rect(8,35,304,68,2)
            text(tr('ЖМИ B!','PRESS B!'),160,59,0)
        elif game=='done':text(str(result)+tr(' МС',' MS'),160,58,2)
        elif game=='early':text(tr('ФАЛЬСТАРТ','TOO EARLY'),160,58,5)
        elif game=='wait':text(tr('ЖДИ СИГНАЛА','WAIT FOR IT'),160,58)
        else:text(tr('НАЖМИ B ДЛЯ СТАРТА','PRESS B TO START'),160,58)
        if best:text(tr('РЕКОРД ','BEST ')+str(best)+tr(' МС',' MS'),160,111,3)
        hints(reset,tr('ЖМИ','HIT') if game=='go' else tr('ЖДИ','WAIT') if game=='wait' else tr('СТАРТ','START'))
    elif screen=='counter':
        head(tr('СЧЁТЧИК','COUNTER'))
        text(str(counter),160,46,2,2)
        hints('-1','+1')
    elif screen=='coin':
        head(tr('МОНЕТКА','COIN')+'   '+str(flips))
        fb.fill_rect(82,49,156,62,2)
        text('?' if coin is None else tr(('ОРЁЛ','РЕШКА'),('HEADS','TAILS'))[coin],160,69,0)
        hints(reset,tr('БРОСИТЬ','FLIP'))
    else:
        head(tr('КУБИК','DICE')+'   '+str(rolls))
        fb.fill_rect(114,38,92,92,2)
        if die is None:text('?',160,73,0)
        else:
            for i in ((4,),(0,8),(0,4,8),(0,2,6,8),(0,2,4,6,8),(0,2,3,5,6,8))[die]:
                fb.fill_rect(128+i%3*26,52+i//3*26,12,12,0)
        hints(reset,tr('БРОСИТЬ','ROLL'))

info_parent='menu'
taps=0
film=None
frame=0
cat_colors=(0x19162e,0xfff2ce,0x55efcf,0x56518a,0xff9260,0xf55372,0x9785da,0xffadbc)
def stop_film():
    global film,frame
    if film is not None:film.close()
    film=None
    frame=0
def cat_frame():
    global film,frame,screen
    try:
        if film is None:film=open('cat.dat','rb')
        if frame==48:
            film.seek(0)
            frame=0
        if film.readinto(buf)!=len(buf):raise OSError()
        frame+=1
        for i,col in enumerate(cat_colors):rgb(i,col)
        return True
    except OSError:
        stop_film()
        screen='info'
        return False

def action(key,hold,pressed=None):
    global pick_screen
    global option,info_parent,taps,hist,period,service_idx,service_pick,service_base,notified
    global game,gpos,stage
    global screen,page,cursor,setting,field,wall,running,timer_ms,chrono,counting,lastlap,lapno,nextrest,alarm,status
    status=''
    if alerts:
        alerts.pop(0)
        return
    if screen=='screens':
        if hold and not key:
            save()
            if not preferences.failed:screen='settings'
        elif not key:pick_screen=(pick_screen+1)%PAGES
        else:
            bit=1<<pick_screen
            if hold:set_screens(page_mask|bit,pick_screen)
            elif page_mask==bit:status=tr('НУЖЕН ОДИН','KEEP ONE')
            else:
                mask=page_mask^bit
                first=cfg[6] if mask&(1<<cfg[6]) else next_screen(pick_screen,1,mask)
                set_screens(mask,first)
        return
    if screen=='app' and key and hold:
        toggle_ble()
        return
    if screen=='music' and link.enabled and player.phase not in ('READY','ANDROID'):
        if not key:screen='menu'
        elif player.phase=='CONNECT':player.phase='WAIT';player.deadline=ms+100;player.attempt=0
        return
    if screen=='music':
        if hold and key==0:
            if player.phase not in ('READY','ANDROID') or hold==2:player.stop()
            else:page=11
            screen='ride'
        elif player.phase in ('READY','ANDROID'):
            player.command(2 if hold else (5 if key else 6))
        elif not key:
            player.stop()
            screen='menu'
        elif player.ble is None or player.phase=='OFF' or 'ERROR' in player.phase:
            if portal.listener is not None:status=tr('ВЫКЛЮЧИ APP','TURN APP OFF')
            else:
                gc.collect()
                try:
                    pwm.duty(80)
                    player.start(ms)
                finally:light()
        return
    if screen=='cat':
        stop_film()
        screen='info'
        taps=0
        return
    if screen=='info':
        if hold or not key:
            screen=info_parent
            taps=0
        else:
            taps+=1
            if taps>=3:
                screen='cat'
                taps=0
        return
    if hold:
        game='ready'
        if screen in arcades and stage=='play':stage='pause'
        elif screen in games:screen='games'
        elif screen=='ride' and hold==2 and not key:page=cfg[6]
        elif screen=='ride':screen='music' if key else 'menu'
        elif screen=='menu':screen='ride'
        elif screen=='settimer':screen='timer'
        elif screen=='setalarm':screen='alarm'
        elif screen=='setclock':screen='clock'
        else:
            if screen=='settings':save()
            screen='menu'
        return
    if screen=='ride':page=next_screen(page,2*key-1,page_mask)
    elif screen=='menu':
        if key==0:cursor=(cursor+1)%25
        else:
            screen=('clock','timer','chrono','laps','alarm','settings','info','app','interval','goal','water','games','counter','trip','history','badges','music','splits','service','targets','house','ride','motion','focus','diag')[cursor]
            option=1 if way.home else 0
            period=0
            service_pick=service_idx
            hist=0
            info_parent='menu'
            taps=0
            lapno=0
            game="ready"
    elif screen=='motion':
        if not key:screen='menu'
        elif remote.enabled:remote.disable()
        elif portal.listener:status=tr('ВЫКЛЮЧИ APP','TURN APP OFF')
        else:
            try:
                pwm.duty(80)
                remote.enable(player,ms)
            finally:light()
    elif screen=='games':
        if not key:gpos=(gpos+1)%len(games)
        else:
            screen=games[gpos]
            if screen=='echo':echo.reset();echo.tick(ms,gps.v,False)
            stage='intro'
            game='ready'
    elif screen=='house':
        if not key:option=(option+1)%4
        elif option==3:screen='menu'
        elif option==1:
            if not way.home:status=tr('НЕТ ДОМА','NO HOME')
            elif not portal.listener:status=tr('ВКЛЮЧИ APP','TURN APP ON')
            else:way.access=0 if ms<way.access else ms+300000
        elif option==0 and not gps.pos:status=tr('ЖДЁМ GPS','WAIT GPS')
        else:screen='house_ok'
    elif screen=='house_ok':
        screen='house'
        if key:
            if option==0 and not gps.pos:status=tr('ЖДЁМ GPS','WAIT GPS')
            elif way.mark(gps.pos if option==0 else None):status='OK'
            else:status='FLASH ERROR'
    elif screen=='targets':
        if not key:period=(period+1)%3
        else:
            n=periods.goals[period]
            value=0
            for option in presets:
                if option>n:
                    value=option
                    break
            if not change_target(period,value):status='FLASH ERROR'
    elif screen=='splits':
        if key:screen='menu'
        elif gps.splits:hist=(hist+1)%len(gps.splits)
    elif screen=='service':
        if key:screen='service_ok'
        else:service_pick=(service_pick+1)%len(service_steps)
    elif screen=='service_ok':
        if key:
            previous=service_idx,service_base,notified
            service_idx,service_base,notified=service_pick,gps.total,False
            if not checkpoint():
                service_idx,service_base,notified=previous
                status='FLASH ERROR'
            else:status='OK'
        screen='service'
    elif screen in ('history','badges'):
        if key:screen='menu'
        elif screen=='history' and history:hist=(hist+1)%len(history)
    elif screen=='trip':
        if key:screen='confirm'
        else:status=('OK' if checkpoint() else 'FLASH ERROR')
    elif screen=='confirm':
        if key:new_trip()
        screen='trip'
    elif screen in arcades:arcade_press(key)
    elif screen=='focus':focus.press(key)
    elif screen=='diag':screen='menu' if not key else 'ride'
    elif screen=='echo':
        echo.tick(ms,gps.v,False)
        echo.press(key,ms)
    elif screen in extras:play(key,pressed)
    elif screen in sports:sport(screen,key)
    elif screen=='clock':
        if key==0:
            if gps.pos is None:edit('setclock',hm(local() or 0))
        else:
            cfg[1]^=1
            save()
    elif screen in ('setclock','settimer','setalarm'):
        if key==0:
            limit=(10 if screen=='settimer' else 3,4 if digits[0]==2 and screen!='settimer' else 10,6,10)[field]
            digits[field]=(digits[field]+1)%limit
            if screen!='settimer' and digits[0]==2 and digits[1]>3:digits[1]=0
        elif field<3:field+=1
        else:
            n=(10*digits[0]+digits[1])*60+10*digits[2]+digits[3]
            if screen=='settimer':
                if not n:
                    field=0
                    status=tr('НУЖНО БОЛЬШЕ НУЛЯ','MUST BE POSITIVE')
                    return
                cfg[7]=n
                timer_ms=n*1000
                save()
                screen='timer'
            elif screen=='setclock':
                if gps.pos is None:
                    wall=(n*60-(7 if cfg[1] else 3)*3600)*1000-ms
                    alarm=None
                screen='clock'
            else:
                alarm=ms+((n*60-local())%86400 or 86400)*1000-(ms+wall)%1000
                screen='alarm'
    elif screen=='timer':
        if key:
            if not timer_ms:timer_ms=cfg[7]*1000
            running=not running
        elif running or timer_ms!=cfg[7]*1000:
            running=False
            timer_ms=cfg[7]*1000
        else:edit('settimer',duration(timer_ms))
    elif screen=='chrono':
        if key:counting=not counting
        elif counting:
            laps.insert(0,chrono-lastlap)
            if len(laps)>10:laps.pop()
            lastlap=chrono
        else:
            chrono=lastlap=0
            del laps[:]
    elif screen=='laps':
        if key:screen='chrono'
        elif laps:lapno=(lapno+1)%len(laps)
    elif screen=='alarm':
        if wall is None:screen='clock'
        elif key==0:alarm=None
        else:edit('setalarm',hm((local()+60)%86400))
    elif screen=='settings':
        if not key:setting=(setting+1)%(len(opts)+1)
        elif setting==len(opts):
            save()
            screen='info'
            info_parent='settings'
            taps=0
        else:
            i=opts[setting]
            if i==6:
                pick_screen=cfg[6]
                screen='screens'
                return
            cfg[i]=(cfg[i]+1)%limits[i]
            if i==8:nextrest=(ms+rest[cfg[8]]*60000) if cfg[8] else 0
            light()
    elif screen=='app':
        if key and link.enabled:toggle_ble()
        elif key:toggle_wifi()
        else:screen='menu'
opts=(0,1,2,3,4,5,6,8)
def head(title):
    text(title,160,4,2)
    fb.hline(8,28,304,3)
def hints(a,b):
    fb.hline(8,141,304,3)
    text('A '+a,78,145,3)
    text('B '+b,240,145,2)
def listview(labels,pos,values=None):
    for j in range(3):
        k=(pos+j-1)%len(labels)
        if j==1:fb.fill_rect(6,68,308,31,2)
        text(labels[k],16,37+j*36,0 if j==1 else 1,False,False)
        if values:text(values[k],233,37+j*36,0 if j==1 else 3)
    hints(tr('ДАЛЕЕ','NEXT'),tr('ИЗМЕНИТЬ','CHANGE') if values and pos<len(opts) else tr('ОТКРЫТЬ','OPEN'))
def marquee(s):
    if len(s)<=20:return s
    offset=(ms//370)%(len(s)+5)
    return (s+'     '+s)[offset:offset+20]
def music_view():
    m=player
    if m.phase not in ('READY','ANDROID'):
        head(tr('МУЗЫКА','MUSIC')+' / IPHONE')
        if m.ble is None or m.phase=='OFF' or 'ERROR' in m.phase:
            text(status or ('BLUETOOTH' if m.phase=='OFF' else m.phase),160,57,2)
            text('BIKEOS',160,96,3)
            hints(tr('НАЗАД','BACK'),tr('ВКЛ','ON'))
        else:
            text('IPHONE > BLUETOOTH',160,42,3)
            text('BIKEOS',160,75,2)
            text(m.phase,160,108)
            hints(tr('ОТМЕНА','CANCEL'),'-')
        return
    state='AMS' if m.playing is None else ('PLAY' if m.playing else tr('ПАУЗА','PAUSE'))
    head((m.message or state)+'   '+('VOL --' if m.volume is None else 'VOL %d%%'%m.volume))
    text(marquee(m.title) or tr('ВКЛЮЧИ ТРЕК','START PLAYBACK'),160,40)
    text(marquee(m.artist) or 'IPHONE',160,68,3)
    fb.fill_rect(19,96,282,5,4)
    if m.duration>0:fb.fill_rect(19,96,282*min(m.duration,max(0,m.elapsed))//m.duration,5,2)
    elif m.volume:fb.fill_rect(19,96,282*m.volume//100,5,2)
    text(tr('A 1С ЕХАТЬ  3С ВЫКЛ','A 1S RIDE  3S OFF'),160,112,3)
    hints('VOL -','VOL +')
def tools():
    names=tr(('ЧАСЫ','ТАЙМЕР','СЕКУНДОМЕР','КРУГИ','БУДИЛЬНИК','НАСТРОЙКИ','О СИСТЕМЕ','ПРИЛОЖЕНИЕ','ИНТЕРВАЛЫ','ЦЕЛЬ ПО КМ','ВОДА','ИГРЫ','СЧЁТЧИК','ПОЕЗДКА','ИСТОРИЯ','ДОСТИЖЕНИЯ','МУЗЫКА','КИЛОМЕТРЫ','СЕРВИС','ЦЕЛИ ПО ДАТАМ','МОЙ ДОМ','К ПОЕЗДКЕ','ATOM S3','ФОКУС','ДИАГНОСТИКА'),('CLOCK','TIMER','STOPWATCH','LAPS','ALARM','SETTINGS','SYSTEM','APP','INTERVALS','GOAL','WATER','GAMES','COUNTER','TRIP','HISTORY','ACHIEVEMENTS','MUSIC','KILOMETRES','SERVICE','DAILY GOALS','MY HOME','BACK TO RIDE','ATOM S3','FOCUS','DIAGNOSTICS'))
    if alerts:
        head('BIKEOS '+VERSION)
        text(tr(('ВРЕМЯ ВЫШЛО','ПОРА ОТДОХНУТЬ','БУДИЛЬНИК','ТРЕНИРОВКА ГОТОВА','ЦЕЛЬ ДОСТИГНУТА','ПОРА ПОПИТЬ','ПОРА НА ТО','ЦЕЛЬ ДНЯ ГОТОВА','ЦЕЛЬ НЕДЕЛИ ГОТОВА','ЦЕЛЬ МЕСЯЦА ГОТОВА','ФОКУС ЗАВЕРШЁН','ПЕРЕРЫВ ОКОНЧЕН'),('TIME IS UP','TAKE A BREAK','ALARM','WORKOUT COMPLETE','GOAL REACHED','DRINK WATER','SERVICE DUE','DAILY GOAL MET','WEEKLY GOAL MET','MONTHLY GOAL MET','FOCUS COMPLETE','BREAK OVER'))[alerts[0]],160,66,2)
        text(tr('ЛЮБАЯ КНОПКА','PRESS ANY KEY'),160,118,3)
    elif screen=='music':music_view()
    elif screen=='motion':
        head('ATOM S3 / MOTION')
        q=remote.summary()
        if q:
            norm,roll,pitch,gyro=q
            text('ACC %.2f G    GYRO %d'% (norm,gyro),160,40,2)
            text('ROLL '+('--' if roll is None else str(roll))+'  PITCH '+('--' if pitch is None else str(pitch)),160,76)
            text('BLE OK  '+player.phase,160,108,3)
        else:
            text(status or remote.phase,160,67,2)
            text(tr('ВКЛЮЧИ ATOM S3','TURN ON ATOM S3'),160,106,3)
        hints(tr('НАЗАД','BACK'),tr('ВЫКЛ','OFF') if remote.enabled else tr('ВКЛ','ON'))
    elif screen=='games':
        head(tr('ИГРЫ','GAMES')+'  %d/7'%(gpos+1))
        listview(game_titles(),gpos)
    elif screen=='house':
        head(tr('МОЙ ДОМ','MY HOME')+'  %d/4'%(option+1))
        names=tr(('ЗАПОМНИТЬ ЗДЕСЬ','ДОСТУП APP','УДАЛИТЬ ДОМ','НАЗАД'),('SAVE HERE','APP ACCESS','DELETE HOME','BACK'))
        text(names[option],160,46,2)
        hint=tr('ДОМ СОХРАНЁН','HOME SAVED') if way.home else tr('ДОМ НЕ ЗАДАН','NO HOME')
        if option==1:hint='APP '+duration(way.access-ms) if way.access>ms else tr('ОТКРЫТЬ НА 5 МИН','SHARE FOR 5 MIN')
        text(status or hint,160,91)
        hints(tr('ДАЛЕЕ','NEXT'),'OK')
    elif screen=='house_ok':
        head(tr('МОЙ ДОМ','MY HOME'))
        text((tr('ЗАПОМНИТЬ ЗДЕСЬ?','SAVE HERE?') if not option else tr('УДАЛИТЬ ДОМ?','DELETE HOME?')),160,55)
        text(tr('ПУТЬ БУДЕТ УДАЛЁН','CLEARS ROUTE'),160,97,6)
        hints(tr('НЕТ','NO'),tr('ДА','YES'))
    elif screen=='targets':
        head(tr(('ДЕНЬ','НЕДЕЛЯ','МЕСЯЦ'),('DAY','WEEK','MONTH'))[period]+'   %d/3'%(period+1))
        value=periods.rows[3*cfg[1]+period][1]/1000000
        target=periods.goals[period]
        text('%.2f / '%value+(str(target)+' KM' if target else tr('ВЫКЛ','OFF')),160,41,2)
        fb.fill_rect(20,78,280,9,4)
        if target:fb.fill_rect(20,78,min(280,int(value*280/target)),9,2)
        label=tr('ЦЕЛЬ ВЫПОЛНЕНА','GOAL MET') if target else tr('БЕЗ ЦЕЛИ','NO GOAL')
        if target>value:label=tr('ЕЩЁ ','LEFT ')+'%.2f KM'%(target-value)
        if not dated():label=tr('ЖДЁМ ДАТУ GPS','WAIT FOR GPS DATE')
        text(status or label,160,103,3)
        hints(tr('ПЕРИОД','PERIOD'),tr('ЦЕЛЬ','GOAL'))
    elif screen=='splits':
        if gps.splits:
            t=gps.splits[hist]
            head(tr('КИЛОМЕТР ','KILOMETRE ')+str(gps.mm//1000000-hist))
            text('%02d:%02d.%d'%(t//60000,t//1000%60,t//100%10),160,37,2)
            text('%.1f '%(3600000/t)+tr('КМ/Ч','KM/H'),160,70)
            if hist+1<len(gps.splits):
                diff=(t-gps.splits[hist+1])/1000
                label=tr('БЫСТРЕЕ НА ','FASTER BY ') if diff<0 else tr('МЕДЛЕННЕЕ НА ','SLOWER BY ')
                text(label+'%.1f '%abs(diff)+tr('С','S') if abs(diff)>=0.05 else tr('ТОТ ЖЕ ТЕМП','SAME PACE'),160,104,2 if diff<=0 else 6)
            else:text(tr('ВРЕМЯ В ДВИЖЕНИИ','MOVING TIME'),160,104,3)
        else:
            head(tr('КИЛОМЕТРЫ','KILOMETRES'))
            text(tr('ДО ПЕРВОГО КМ','FIRST KM IN'),160,50)
            text('%d '%((1000000-gps.mm%1000000+999)//1000)+tr('М','M'),160,91,2)
        hints(tr('ДАЛЕЕ','NEXT'),tr('НАЗАД','BACK'))
    elif screen in ('service','service_ok'):
        head(tr('СЕРВИС','SERVICE'))
        off=tr('ВЫКЛ','OFF')
        choice=str(service_steps[service_pick])+' KM' if service_pick else off
        if screen=='service_ok':
            text(tr('НАЧАТЬ ОТСЧЁТ?','START COUNTDOWN?') if service_pick else tr('ОТКЛЮЧИТЬ ТО?','DISABLE REMINDER?'),160,47)
            text(choice,160,91,2)
            hints(tr('НЕТ','NO'),tr('ДА','YES'))
        else:
            left=service_left()
            text(tr('ДО ТО ','DUE IN ')+(off if left is None else '%.2f KM'%(left/1000000)),160,40)
            text(tr('ИНТЕРВАЛ ','INTERVAL ')+choice,160,75,2)
            text(status or tr('ОТСЧЁТ С СЕЙЧАС','FROM NOW'),160,107,3)
            hints(tr('ВЫБОР','SELECT'),tr('ЗАДАТЬ','SET'))
    elif screen=='history':
        head(tr('ИСТОРИЯ','HISTORY')+('  %d/%d'%(hist+1,len(history)) if history else ''))
        if history:
            length,tm,mx=history[hist]
            t=tm//1000
            text('%.2f KM'%(length/1000000),160,39,2)
            text('%02d:%02d:%02d'%(t//3600,t//60%60,t%60),160,71)
            text('MAX %.1f '%(mx/10)+tr('КМ/Ч','KM/H'),160,105)
        else:text(tr('НЕТ ЗАВЕРШЁННЫХ ПОЕЗДОК','NO COMPLETED RIDES'),160,74,3)
        hints(tr('ДАЛЕЕ','NEXT') if history else '-',tr('НАЗАД','BACK'))
    elif screen=='badges':
        done=sum(1 for n in badges if gps.total>=n*1000000)
        head(tr('ДОСТИЖЕНИЯ','ACHIEVEMENTS')+' %d/%d'%(done,len(badges)))
        text('ODO %.2f KM'%(gps.total/1000000),160,40)
        for i in range(len(badges)):fb.fill_rect(17+24*i,73,21,12,2 if i<done else 4)
        text(tr('ЦЕЛЬ ','NEXT ')+str(badges[done])+' KM' if done<len(badges) else tr('ВСЕ ОТКРЫТЫ!','ALL UNLOCKED!'),160,104,2)
        hints('-',tr('НАЗАД','BACK'))
    elif screen=='trip':
        head(tr('ПОЕЗДКА','TRIP'))
        text('%.2f KM'%dist,160,40,2)
        text('ODO %.2f KM'%(gps.total/1000000),160,73)
        text('FLASH ERROR' if check_save() else status or tr('АВТОСОХРАНЕНИЕ 60 С','AUTOSAVE 60 S'),160,109,3)
        hints(tr('СОХРАНИТЬ','SAVE'),tr('НОВАЯ','NEW'))
    elif screen=='confirm':
        head(tr('НОВАЯ ПОЕЗДКА?','NEW TRIP?'))
        text(tr('СБРОС ПУТИ И СТАРТА','RESET TRIP AND START'),160,60)
        text(tr('ОБЩИЙ ПРОБЕГ ОСТАНЕТСЯ','ODOMETER IS KEPT'),160,96,2)
        hints(tr('НЕТ','NO'),tr('ДА','YES'))
    elif screen in arcades:arcade_draw()
    elif screen=='focus':focus.draw(text,tr,head,hints)
    elif screen=='echo':echo.draw(ms,fb,text,tr,head,hints)
    elif screen=='diag':
        head(tr('ДИАГНОСТИКА','DIAGNOSTICS'))
        text('GPS '+gps.state(ms)+'   SAT '+str(gps.sats if gps.sats is not None else '--'),160,34,2)
        text('ATOM '+remote.phase+'  APP '+('ON' if portal.listener else 'OFF'),160,60)
        text('RAM %d KB  FLASH '%(gc.mem_free()//1024)+('ERR' if check_save() else 'OK'),160,86,5 if check_save() else 1)
        text('UP %d:%02d:%02d'%(ms//3600000,ms//60000%60,ms//1000%60),160,112,3)
        hints(tr('МЕНЮ','MENU'),tr('ПОЕЗДКА','RIDE'))
    elif screen in extras:extra_view()
    elif screen in sports:sport_view()
    elif screen=='menu':
        head(tr('МЕНЮ','MENU')+'   %d/25'%(cursor+1))
        listview(names,cursor)
    elif screen=='screens':
        head(tr('ЭКРАНЫ ','SCREENS ')+'%d/%d'%(pick_screen+1,PAGES))
        text(screen_name(pick_screen),160,37)
        value=tr('СТАРТОВЫЙ','START') if pick_screen==cfg[6] else tr('ВКЛ','ON') if page_mask&(1<<pick_screen) else tr('ВЫКЛ','OFF')
        text(status or value,160,67,5 if status else 2)
        text(tr('1С A СОХР B СТАРТ','1S A SAVE B START'),160,106,3)
        hints(tr('ДАЛЕЕ','NEXT'),tr('ВКЛ/ВЫКЛ','ON/OFF'))
    elif screen=='settings':
        head(names[5]+'   %d/9'%(setting+1))
        off=tr('ВЫКЛ','OFF')
        titles=tr(('ЯЗЫК','ПОЯС','ЦВЕТ','ЯРКОСТЬ','ТЕМА','ЗАСТАВКА','ЭКРАНЫ','ОТДЫХ'),('LANGUAGE','ZONE','COLOR','LIGHT','THEME','INTRO','SCREENS','BREAK'))
        vals=(('РУССКИЙ','ENGLISH')[cfg[0]],tr(('МОСКВА','КРАСНОЯРСК'),('MOSCOW','KRASNOYARSK'))[cfg[1]],tr(('МЯТА','СИНИЙ','ЯНТАРЬ','КРАСНЫЙ','ЛИЛОВЫЙ','БЕЛЫЙ','БИРЮЗА','СКОРОСТЬ'),('MINT','BLUE','AMBER','RED','PURPLE','WHITE','TEAL','SPEED'))[cfg[2]],('25%','60%','100%')[cfg[3]],tr(('ТЁМНАЯ','СВЕТЛАЯ'),('DARK','LIGHT'))[cfg[4]],(off,tr('ВКЛ','ON'))[cfg[5]],'>',str(rest[cfg[8]])+tr(' МИН',' MIN') if cfg[8] else off)
        listview(titles+(names[6],),setting,vals+('>',))
    elif screen in ('setclock','settimer','setalarm'):
        head(names[{'setclock':0,'settimer':1,'setalarm':4}[screen]]+'  '+('MM:SS' if screen=='settimer' else 'HH:MM'))
        for i,x in enumerate((76,122,198,244)):
            text(str(digits[i]),x,39,2 if field==i else 1,2)
            if field==i:fb.fill_rect(x-18,109,36,3,2)
        text(':',160,39,1,2)
        if status:text(status,160,116,5)
        hints('+1',tr('ГОТОВО','SAVE') if field==3 else tr('ДАЛЕЕ','NEXT'))
    elif screen=='clock':
        head(names[0])
        t=local()
        text(hm(t),160,29,1,True)
        text(tr('ЗАДАЙ ВРЕМЯ','SET TIME') if t is None else '%02d '%(t%60)+tr('СЕК','SEC'),160,115,2)
        hints('GPS' if gps.pos else tr('ЗАДАТЬ','SET'),tr('ПОЯС','ZONE'))
    elif screen=='timer':
        head(names[1]+'   MM:SS')
        text(duration((timer_ms+999)//1000),160,28,1,True)
        fb.fill_rect(28,122,264,4,3)
        fb.fill_rect(28,122,264*timer_ms//(cfg[7]*1000),4,2)
        hints(tr('ЗАДАТЬ','SET') if not running and timer_ms==cfg[7]*1000 else tr('СБРОС','RESET'),tr('ПАУЗА','PAUSE') if running else tr('СТАРТ','START'))
    elif screen=='chrono':
        head(names[2]+'   MM:SS')
        text(duration(chrono%3600000),160,27,1,True)
        text('%02d H    %01d/10 S'%(chrono//3600000,chrono//100%10),160,114,2)
        hints(tr('КРУГ','LAP') if counting else tr('СБРОС','RESET'),tr('СТОП','STOP') if counting else tr('СТАРТ','START'))
    elif screen=='laps':
        head(names[3])
        if laps:
            t=laps[lapno]
            text('%02d:%02d:%02d.%03d'%(t//3600000,t//60000%60,t//1000%60,t%1000),160,48)
            text(tr('С КОНЦА ','NEWEST FIRST ')+str(lapno+1)+'/'+str(len(laps)),160,95,2)
        else:text(tr('ПОКА НЕТ КРУГОВ','NO LAPS YET'),160,72)
        hints(tr('ДАЛЕЕ','NEXT'),tr('СЕКУНДОМЕР','STOPWATCH'))
    elif screen=='alarm':
        head(names[4])
        if wall is None:
            text(tr('СНАЧАЛА ЗАДАЙ ЧАСЫ','SET CLOCK FIRST'),160,67)
            hints(names[0],names[0])
        else:
            text(hm(None if alarm is None else (wall+alarm+(7 if cfg[1] else 3)*3600000)//1000%86400),160,36,1,True)
            hints(tr('ВЫКЛ','OFF'),tr('ЗАДАТЬ','SET'))
    elif screen=='app':
        head('BIKE OS CONNECT')
        if link.enabled:
            text('BLUETOOTH  '+('OK' if link.ready else player.phase),160,40,2)
            text('PIN '+link.pin,160,78)
            text('BIKEOS',160,112,3)
        elif portal.listener:
            text('WI-FI   '+portal.ssid,160,34)
            text(tr('ПАРОЛЬ ','KEY ')+portal.key,160,62,2)
            text('IP '+portal.ip,160,91)
            text('PIN '+portal.pin,160,116,2)
        else:
            text('ERROR '+app_error if app_error else 'B WI-FI / B 1S BLE',160,70)
        hints(tr('НАЗАД','BACK'),tr('ВЫКЛ','OFF') if portal.listener or link.enabled else tr('ВКЛ','ON'))
    else:
        import lcd
        head('BIKEOS '+VERSION+' GPS')
        text('LCD  '+('FAST' if lcd.fast else 'COMPAT'),160,44)
        text('RAM  %d KB'%(gc.mem_free()//1024),160,77,2)
        text('UP  %d:%02d:%02d'%(ms//3600000,ms//60000%60,ms//1000%60),160,109)
        hints(tr('НАЗАД','BACK'),'.'*(taps+1))

arc=[(int(104-85*math.cos(i*math.pi/50)),int(128-84*math.sin(i*math.pi/50))) for i in range(51)]
# 60 wall-independent one-second samples. 255 denotes no fix.
trace=bytearray([255]*60)
sample=-1
def sample_speed():
    global sample
    t=ms//1000
    if t!=sample:
        for i in range(max(t-59,sample+1),t):trace[i%60]=255
        sample=t
    trace[t%60]=255 if gps.v is None else round(gps.v)
def dial(t):
    x,y=73,83
    for i in range(60):
        a=i*math.pi/30
        dx,dy=math.sin(a),-math.cos(a)
        r=54 if i%5==0 else 61
        fb.line(x+round(dx*r),y+round(dy*r),x+round(dx*64),y+round(dy*64),2 if i%5==0 else 3)
    if t is None:
        text('--:--',x,y-10,3)
        return
    for pos,r,c,w in ((t%43200/720,33,1,2),(t%3600/60,48,2,1),(t%60,52,5,0)):
        a=pos*math.pi/30
        dx,dy=math.sin(a),-math.cos(a)
        if not w:fb.line(x,y,x+round(r*dx),y+round(r*dy),c)
        else:
            for k in range(r+1):
                fb.fill_rect(x+round(k*dx)-w,y+round(k*dy)-w,2*w+1,2*w+1,c)
    fb.fill_rect(x-3,y-3,7,7,2)
def dashboards(v,val,units,clock):
    state='ERR' if check_save() else gps.state(ms)
    now=local()
    if page==8:
        text(clock,158,0,2,True)
        fb.hline(12,86,296,4)
        text(val,105,93,1,2)
        text(units,251,103,2)
        text(state,251,134,3)
        return
    if page==9:
        dial(now)
        text(clock,230,12,2)
        text(val if v<100 else str(round(v)),229,46,1,2)
        text(units+'  '+state,230,130,3)
        return
    text(state,40,4,3)
    text(clock,160,4,2)
    if page==10:
        text('60 '+tr('С','S'),276,4,3)
        text(val,115,26,1,2)
        text(units,257,42,2)
        high=30
        for n in trace:
            if n!=255 and n>high:high=((n+9)//10)*10
        text('0-'+str(high),257,69,3)
        fb.hline(10,161,300,3)
        for i in range(60):
            n=trace[(sample+1+i)%60]
            if n==255:continue
            h=max(1,n*58//high)
            fb.fill_rect(10+i*5,160-h,4,h,2)
        return
    m=player
    text('BT' if m.phase in ('READY','ANDROID') else 'B > BT',267,4,2 if m.phase in ('READY','ANDROID') else 3)
    text(val,111,25,1,2)
    text(units,251,35,2)
    if m.phase in ('READY','ANDROID'):
        text('PLAY' if m.playing else ('AMS' if m.playing is None else tr('ПАУЗА','PAUSE')),251,66,3)
    fb.hline(10,101,300,4)
    if m.phase in ('READY','ANDROID'):
        text(marquee(m.title) or tr('ВКЛЮЧИ ТРЕК','START PLAYBACK'),160,110,2)
        text(marquee(m.artist) or 'IPHONE',160,138,3)
    else:
        text(tr('ДЕРЖИ B','HOLD B')+' > '+tr('МУЗЫКА','MUSIC'),160,110,2)
        text(m.phase if m.phase!='OFF' else 'IPHONE',160,138,3)

# Modal overlay, controlled by local keys only. Keep the underlying page.
power_pick=-1
power_confirm=False
power_error=''
power_until=0
chord_at=None
swallow=False
def power_view():
    labels=tr(('ВЫХОД','POWER OFF','RESTART','SHUTDOWN'),('BACK','POWER OFF','RESTART','SHUTDOWN'))
    if power_confirm:
        head(labels[power_pick]+'?')
        text(tr(('','СОН ДО КНОПКИ B','ПЕРЕЗАГРУЗКА','ТОЛЬКО RESET'),('','SLEEP UNTIL B','REBOOT','RESET ONLY'))[power_pick],160,51,2)
        text(tr('УДЕРЖИВАЙ B 1 С','HOLD B 1 SEC'),160,97)
        hints(tr('ОТМЕНА','CANCEL'),tr('ДА','YES'))
    else:
        head(power_error or tr('ПИТАНИЕ','POWER'))
        listview(labels,power_pick)
def power_run(choice):
    global power_error,power_confirm
    power_confirm=False
    try:
        import machine,os
        save()
        if preferences.failed or not checkpoint():
            power_error='FLASH ERROR'
            return
        if player.ble is not None:player.save()
        if hasattr(os,'sync'):os.sync()
        if choice==2:
            machine.reset()
            return
        import esp32,lcd
        if not buttons[1]():
            power_error='RELEASE B'
            return
        if choice==1:
            esp32.wake_on_ext0(pin=buttons[1],level=esp32.WAKEUP_ALL_LOW)
        if remote.enabled:remote.disable()
        if player.ble is not None:player.stop()
        if portal.listener:stop_wifi()
        pwm.duty(0)
        lcd.cmd(0x28)
        lcd.cmd(0x10)
        sleep_ms(125)
        lcd.power(0)
        machine.deepsleep()
    except Exception as exc:
        print('Power:',repr(exc))
        power_error='POWER ERROR'
        try:
            import lcd
            lcd.power(1)
            lcd.cmd(0x11)
            sleep_ms(125)
            lcd.cmd(0x29)
            light()
        except Exception:pass
def power_key(key,hold):
    global power_pick,power_confirm,power_error,power_until
    power_error=''
    if power_confirm:
        if not key or ms>=power_until:power_confirm=False
        elif hold:power_run(power_pick)
    elif not key:
        power_pick=-1 if hold else (power_pick+1)%4
    elif not power_pick:power_pick=-1
    else:
        power_confirm=True
        power_until=ms+10000
def paint(v):
    if power_pick<0 and screen=='cat' and not alerts and cat_frame():return
    for i,c in enumerate((0x28363c,0xff5967,0xffab38,0x101416)):rgb(4+i,c)
    mode=cfg[2]
    accent=(0x49eab0,0x51b8ff,0xffab3d,0xff536a,0xb78aff,0xffffff,0x29caaa)[min(6,mode)]
    if mode==7:accent=(0x51b8ff,0x49eab0,0xffdc32,0xff9131,0xff4d5d)[min(4,int(v/10))]
    rgb(2,((accent>>1)&0x7f7f7f) if cfg[4] else accent)
    rgb(0,0xffffff if cfg[4] else 0)
    rgb(1,0 if cfg[4] else 0xffffff)
    rgb(3,0x394951 if cfg[4] else 0x9babb8)
    fb.fill(0)
    if power_pick>=0:return power_view()
    if screen!='ride' or alerts:
        tools()
        return
    units=tr('КМ/Ч','KM/H')
    val='%.1f'%v if gps.v is not None else '--'
    sec=int(elapsed)

    clock=hm(local())
    if page==20:
        head('CONNECT   '+clock)
        text('TEL '+(str(link.battery)+'%' if link.battery>=0 else '--')+'  ATOM '+remote.phase,160,41,3)
        if link.weather and ms-link.weather[0]<3600000:
            temp,wind,rain=link.weather[1]
            text('%d C   %d KM/H'%(temp,wind),160,76)
            text(tr('ОСАДКИ ','RAIN ')+str(rain)+'%',160,109,2)
        else:text('BLE '+('OK' if link.ready else 'OFF'),160,83,2)
        if link.notice:text(link.notice,160,140,2)
        elif link.event:text(link.event,160,140,5)
        elif link.armed:text('GUARD',160,140,2)
        return
    if page==21:
        head(tr('МАРШРУТ','ROUTE')+'  '+clock)
        if not points or not gps.pos:
            text('CONNECT > GPS' if not gps.pos else tr('НУЖНЫ ТОЧКИ','ADD POINTS'),160,75)
            return
        meters,bearing=nav.vector(gps.pos,points[0])
        if meters<=18:
            points.pop(0)
            text(tr('ТОЧКА','ARRIVED'),160,72,2)
            return
        angle=math.radians(bearing-(gps.course or 0))
        for sign in (-1,1):
            dx,dy=math.sin(angle),-math.cos(angle)
            x,y=76+round(40*dx),96+round(40*dy)
            for z in (-1,0,1):
                fb.line(76-round(34*dx)+z,96-round(34*dy),x+z,y,2)
                fb.line(x+z,y,x+z-round(20*dx+sign*15*dy),y-round(20*dy-sign*15*dx),2)
        text(way.distance(meters),222,61,2)
        text('N %d'%bearing if gps.course is None else tr('ПО КУРСУ','COURSE'),222,99)
        text(tr('ОСТАЛОСЬ ','LEFT ')+str(len(points)),218,134,3)
        return
    if page>=16:return rideplus.view(page-16,gps,fb,text,tr,clock,periods,cfg[1],history,check_save())
    if page==15:return coach.view(gps,fb,text,tr,clock,'ERR' if check_save() else gps.state(ms))
    if page>=12:return way.view(page,gps,fb,text,tr,clock)
    if page>=8:return dashboards(v,val,units,clock)
    if page==2:
        text(val,160,22,1,True)
        text(units+'  '+gps.state(ms),160,125,2)
        return
    if page==4:
        text(clock,160,20,2,True)
        text(tr('ЗАДАЙ ВРЕМЯ В МЕНЮ','SET TIME IN MENU') if wall is None else '%02d '%(local()%60)+tr('СЕК','SEC'),160,123,3)
        return
    text('ERR' if check_save() else gps.state(ms),36,5,2 if gps.pos else 3)
    if active:
        lap,easy,left=phase()
        text((tr('ОТДЫХ','REST') if easy else tr('ТЕМП','PACE'))+' '+duration(left*1000),160,5,2)
    else:text(clock if page==0 or page==3 else 'BIKEOS',160,5)
    text('%d/%d'%(page+1,PAGES),281,5,3)
    fb.hline(10,29,300,3)
    if page in (0,1):
        for i in range(51):
            x,y=arc[i]
            fb.fill_rect(x,y,4,5,2 if gps.pos and i<=v else 3)
        text(val,106,81,1,2)
        text(units,106,142,2)
        fb.vline(207,43,111,3)
        text(tr('КМ','KM'),262,46,3)
        text(('%.2f' if dist<1000 else '%.1f')%dist,262,71)
        text('MAX',262,103,3)
        text('%.1f'%peak,262,128)
    elif page==3:
        text(val,138,40,2,True)
        text(units,279,94)
        for i in range(30):fb.fill_rect(11+10*i,131-i//3,7,10+i//3,2 if gps.pos and i*50/30<v else 3)
        text('MAX %.1f    %.2f KM'%(peak,dist),160,145)
    elif page==5:
        meters,bearing=gps.back
        text(tr('ДО СТАРТА','TO START'),160,40,3)
        if meters is None:
            text(tr('ЖДЁМ GPS','WAIT FOR GPS'),160,89,2)
        else:
            if bearing is not None and gps.course is not None and v>=5:
                a=(bearing-gps.course)*math.pi/180
                dx,dy=math.sin(a),-math.cos(a)
                x,y=60+round(38*dx),97+round(38*dy)
                for k in (-1,0,1):
                    fb.line(60-round(32*dx)+k,97-round(32*dy),x+k,y,2)
                    for sign in (-1,1):
                        fb.line(x+k,y,x+k-round(21*dx+sign*14*dy),y-round(21*dy-sign*14*dx),2)
                text(('%.2f KM'%(meters/1000)) if meters>=1000 else str(meters)+' M',208,75,2)
                text(tr('ПО КУРСУ','GPS COURSE'),208,110,3)
                return
            text(('%.2f KM'%(meters/1000)) if meters>=1000 else str(meters)+' M',160,76,2)
            text(tr('У СТАРТА','AT START') if bearing is None else tr('АЗИМУТ ','BEARING ')+str(bearing),160,119)
    elif page==6:
        for i,(k,s) in enumerate((('KM','%.2f'%dist),('TIME','%02d:%02d:%02d'%(sec//3600,sec//60%60,sec%60)),('AVG','%.1f'%(3600*dist/max(.1,elapsed))),('MAX','%.1f'%peak))):
            x,y=80+160*(i%2),39+64*(i//2)
            text(k,x,y,3)
            text(s,x,y+25,2)
    else:
        if gps.v is None:
            if gps.error:msg=tr('ОШИБКА UART','UART ERROR')
            elif ms-gps.link<=2500:msg=tr('ПОИСК СПУТНИКОВ','WAITING FOR FIX')
            elif ms-gps.rx_at<=2500:msg=tr('ПРОВЕРЬ NMEA','CHECK NMEA')
            else:msg=tr('НЕТ ДАННЫХ','NO DATA')
            text(msg,160,40,6)
            text('RX 18    9600',160,78,3)
            text(tr('СПУТНИКИ ','SATELLITES ')+str(gps.sats if gps.sats is not None else '--'),160,116,2)
            return
        text(tr('СПУТНИКИ ','SATELLITES ')+str(gps.sats if gps.sats is not None else '--'),160,45)
        text(tr('ВЫСОТА ','ALTITUDE ')+(str(gps.alt) if gps.pos and gps.alt is not None else '--')+' M',160,82,2)
        text(tr('КУРС ','COURSE ')+str(gps.course if gps.course is not None else '--'),160,120)
def handle_remote():
    global page,screen,timer_ms,running,counting,lastlap,dirty
    if remote.command is not None:
        cmd=remote.command
        remote.command=None
        # Remote cannot dismiss alerts, interact with confirmations or change settings.
        if cmd==21 and link.ready:link.camera=(link.camera+1)%65536
        elif cmd<=5:
            player.command((2,6,5,4,3)[cmd-1])
        elif cmd in (6,7) and screen=='ride':
            page=next_screen(page,-1 if cmd==6 else 1,page_mask)
        elif cmd==8 and not alerts:
            if not timer_ms:timer_ms=cfg[7]*1000
            running=not running
        elif cmd==9 and not alerts:counting=not counting
        elif cmd==10 and counting and not alerts:
            laps.insert(0,chrono-lastlap)
            if len(laps)>10:laps.pop()
            lastlap=chrono
        elif cmd==11 and (gps.v is None or gps.v<2) and screen in ('ride','menu','games') and not alerts:
            screen='games'
        elif cmd in (12,13,14) and (gps.v is None or gps.v<2) and not alerts and screen in ('games',)+arcades+('reaction','coin','dice','echo'):
            if cmd==14:
                if screen=='games':screen='menu'
                else:action(0,True)
            else:action(cmd-12,False)
        elif 16<=cmd<=20 and screen=="ride" and not alerts:page=cmd if cmd<20 else 0
        elif cmd==15 and screen=='ride' and not alerts:screen='motion'
        dirty=True

down=[None,None]
pending=[]
def poll():
    global chord_at,swallow,power_pick,power_confirm,power_error,dirty
    now=time.ticks_ms()
    a,b=buttons[0](),buttons[1]()
    if swallow:
        if a and b:swallow=False
        return
    if not a and not b:
        if chord_at is None:
            chord_at=now
            down[0]=down[1]=None
            del pending[:]
        elif time.ticks_diff(now,chord_at)>=1500:
            power_pick=0 if power_pick<0 else -1
            power_confirm=False
            power_error=''
            dirty=True
            chord_at=None
            swallow=True
        return
    if chord_at is not None:
        chord_at=None
        swallow=not (a and b)
        return
    for i,p in enumerate((a,b)):
        if not p:
            if down[i] is None:down[i]=now
        elif down[i] is not None:
            pressed=down[i]
            duration=time.ticks_diff(now,pressed)
            down[i]=None
            if duration>=25:pending.append((i,2 if duration>=2500 else duration>=850,pressed))
dirty=True
drawn=start
while True:
    now=time.ticks_ms()
    delta=time.ticks_diff(now,last)
    advance(delta)
    last=now
    navigation()
    sample_speed()
    if player.ble is not None:player.tick(ms)
    if remote.enabled:remote.ride=gps
    remote.tick(ms,gps.v,1 if screen in arcades or screen=='echo' else 2 if screen=='games' else 0)
    if power_pick<0:handle_remote()
    else:remote.command=None
    if link.enabled:
        if not link.ready and player.phase=='ANDROID':
            player.phase='CONNECT'
            player.title=player.artist=''
        link.sense(remote.values,ms)
        try:link.tick(ms,api)
        except Exception:player.stop()
    if portal.listener:
        try:portal.tick(ms,api)
        except Exception as e:
            print('App:',e)
            stop_wifi()
            app_error='HTTP'
            dirty=True
    poll()
    if power_confirm and ms>=power_until:power_confirm=False
    while pending:
        key,hold,pressed=pending.pop(0)
        if power_pick>=0:power_key(key,hold)
        else:action(key,hold,pressed)
        dirty=True
    if screen=='echo':echo.tick(ms,gps.v,bool(alerts))
    if screen in arcades and arcade_tick():dirty=True
    new_signal=False
    if screen=='reaction':
        if alerts:game='ready'
        elif game=='wait' and ms>=due:
            game='go'
            new_signal=dirty=True
    if power_pick>=0:tag=('power',power_pick,power_confirm,power_error)
    elif alerts:
        tag=('alert',alerts[0])
    elif screen=='music':
        tag=(screen,player.phase,player.title,player.artist,player.volume,player.playing,player.message,ms//370 if max(len(player.title),len(player.artist))>20 else 0)
    elif screen=='screens':tag=(screen,page_mask,pick_screen,cfg[6],status)
    elif screen=='app':tag=(screen,ms//500)
    elif screen=='motion':tag=(screen,remote.phase,remote.values,ms//500,player.phase)
    elif screen=='cat':tag=(screen,ms//100)
    elif screen=='ride':
        tag=(screen,page,gps.seq,gps.state(ms),gps.sats,gps.alt,local() if page in (4,9) else hm(local()),training//1000,check_save())
        if page>=20:tag+=(ms//500,)
        if page==7:tag+=(ms-gps.rx_at<=2500,gps.course)
        if page==15:tag=(screen,page,coach.reading(gps),gps.mm//1000000,gps.state(ms),hm(local()),check_save())
        if page==2:tag=(screen,page,None if gps.v is None else '%.1f'%speed,gps.state(ms),int(speed/10) if cfg[2]==7 else 0)
        if page==10:tag+=(sample,)
        if page==11:tag+=(player.phase,player.title,player.artist,player.playing,ms//370 if max(len(player.title),len(player.artist))>20 else 0)
    elif screen in sports:tag=(screen,training//1000,active,ms//500)
    elif screen=='echo':tag=(screen,echo.state,echo.idx,((ms-echo.start-400)//800,(ms-echo.start-400)%800<550) if echo.state=='show' else 0)
    elif screen=='focus':tag=(screen,focus.mode,focus.running,(focus.left+999)//1000)
    elif screen=='diag':tag=(screen,ms//1000)
    elif screen=='chrono':tag=(screen,chrono//100)
    elif screen=='timer':tag=(screen,(timer_ms+999)//1000)
    elif screen in ('clock','info','trip','alarm','badges','service','splits','targets','house'):tag=(screen,ms//1000,local())
    else:tag=(screen,)
    if dirty or tag!=drawn:
        paint(speed)
        split=320
        if power_pick<0 and screen=='ride' and not alerts and not dirty:
            if page in (0,1):split=207
            elif page==9:split=144
        show(poll,split)
        if new_signal:signal=time.ticks_ms()
        drawn=tag
        dirty=False
    sleep_ms(4)
