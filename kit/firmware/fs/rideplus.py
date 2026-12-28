def eta(left,mm,moving):
    if left<=0:return 0
    if mm<100000 or moving<30000:return None
    return (left*moving+mm*60000-1)//(mm*60000)
def gap(mm,moving,mark,prev):
    return round(((mm%1000000)*prev/1000000-(moving-mark))/1000)
levels=(0,1,5,10,25,50,100,250,500,1000,2500,5000)
def rank(total):
    return sum(1 for n in levels if total>=n*1000000)-1
def view(i,g,fb,t,tr,clock,periods,zone,history,err):
    title=tr(('ДНЕВНАЯ ЦЕЛЬ','ТЕМП НА КМ','МОИ РЕКОРДЫ','ВЕЛОКОТ'),('DAY GOAL','KM PACE','MY BEST','BIKE CAT'))[i]
    t(title,96,3,2)
    t('ERR' if err else clock,211,3,1)
    t(str(i+17)+'/20',282,3,3)
    fb.hline(10,27,300,4)
    def bar(n,d):
        fb.fill_rect(12,115,296,7,4)
        w=min(296,296*n//max(1,d))
        if w:fb.fill_rect(12,115,w,7,2)
    if i==0:
        goal=periods.goals[0]*1000000
        if not goal:return t(tr('ЗАДАЙ ЦЕЛЬ В МЕНЮ','SET GOAL IN MENU'),160,75,2)
        if not periods.valid or g.v is None:return t(tr('ЖДЁМ ДАТУ GPS','WAIT FOR GPS DATE'),160,75,3)
        done=periods.rows[zone*3][1]
        left=max(0,goal-done)
        t('%.2f / %d KM'%(done/1e6,goal//1000000),160,40)
        t(tr('ОСТАЛОСЬ ','LEFT ')+'%.2f KM'%(left/1e6),160,77,2)
        bar(done,goal)
        m=eta(left,g.mm,g.moving)
        t(tr('ЕЩЁ НУЖЕН ПРОБЕГ','KEEP RIDING') if m is None else tr('ЦЕЛЬ ВЗЯТА!','GOAL REACHED!') if not m else tr('ПРИМЕРНО %d МИН','ABOUT %d MIN')%m,160,136,2)
    elif i==1:
        n=g.mm%1000000
        t('KM %d   %d M'%(1+g.mm//1000000,n//1000),160,38)
        bar(n,1000000)
        if g.v is None:return t(tr('ЖДЁМ GPS','WAITING FOR GPS'),160,76,3)
        if not g.splits:return t(tr('ПЕРВЫЙ КИЛОМЕТР','FIRST KILOMETRE'),160,75,2)
        prev=g.splits[0]
        s=gap(g.mm,g.moving,g.split_ms,prev)
        t((tr('ВПЕРЕДИ ','AHEAD ') if s>0 else tr('ПОЗАДИ ','BEHIND '))+str(abs(s))+tr(' С',' S') if s else tr('ИДЁШЬ ВРОВЕНЬ','ON PACE'),160,75,2)
        t(tr('ПРОШЛЫЙ ','PREVIOUS ')+'%02d:%02d'%(prev//60000,prev//1000%60),160,136,3)
    elif i==2:
        far=g.mm;fast=g.max10;longest=g.moving
        for a,b,c in history:
            far=max(far,a);fast=max(fast,c);longest=max(longest,b)
        for j,(k,v) in enumerate(((tr('ПУТЬ','DIST'),'%.2f KM'%(far/1e6)),(tr('СКОРОСТЬ','SPEED'),'%.1f KM/H'%(fast/10)),(tr('В ДВИЖЕНИИ','MOVING'),'%02d:%02d:%02d'%(longest//3600000,longest//60000%60,longest//1000%60)))):
            t(k,79,38+32*j,3);t(v,235,38+32*j,2)
        t(tr('СЕЙЧАС + АРХИВ ','NOW + ARCHIVE ')+str(len(history)),160,140)
    else:
        r=rank(g.total)
        name=tr(('КОТЁНОК','ЛОВЕЦ СПИЦ','УСАТЫЙ ГОНЩИК','КОТ НА ЦЕПИ','БАРОН ПЕДАЛЕЙ','ШЕРСТЬ ПО ВЕТРУ','КОТ В САПОГАХ','МУРРАТОНЕЦ','МЯУХАНИК','КОТОМОТОР','ТИГР ТРАССЫ','КОТ ЛЕГЕНДА'),('KITTEN','SPOKE HUNTER','WHISKER RACER','CHAIN CAT','PEDAL BARON','FLYING FUR','BOOT CAT','PURRATHLETE','MEOWCHANIC','CAT ENGINE','TRAIL TIGER','LEGEND CAT'))[r]
        for y,row in enumerate(('100000001','110000011','111111111','111111111','101111101','111101111','111010111','011111110')):
            for x,b in enumerate(row):
                if b=='1':fb.fill_rect(20+x*7,42+y*7,7,7,2)
        t(name,201,43,2);t('LV %d   %.1f KM'%(r+1,g.total/1e6),201,78)
        lo=levels[r]*1000000
        if r+1<len(levels):
            hi=levels[r+1]*1000000
            bar(g.total-lo,hi-lo)
            t(tr('ДО УРОВНЯ ','NEXT LEVEL ')+'%.2f KM'%((hi-g.total)/1e6),160,135)
        else:bar(1,1);t(tr('КОТ ПРОШЁЛ ИГРУ!','CAT BEAT THE GAME!'),160,135,2)
