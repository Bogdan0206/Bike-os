# Band limits in tenths of a km/h, matching the displayed digits.
bands=(
 (5,'ПИТ-СТОП','PIT STOP'),
 (20,'БРО, ТЫ МЕДЛЕННЕЕ ЧЕРЕПАХИ','BRO, THE TURTLE WON'),
 (40,'УЛИТКА ПРОСИТ ОБГОН','SNAIL WANTS TO PASS'),
 (70,'КОТ ИДЁТ ВРОВЕНЬ','CAT IS KEEPING UP'),
 (100,'ЦЕПЬ ПРОСНУЛАСЬ','CHAIN IS AWAKE'),
 (130,'ПОЙМАЛ РИТМ!','IN THE GROOVE!'),
 (160,'ВЕТЕР В СОЮЗНИКАХ','TAILWIND!'),
 (190,'ВОТ ЭТО ТЕМП!','NICE PACE!'),
 (220,'МОЩНО!','POWER!'),
 (250,'НОГИ ИЛИ МОТОР?','LEGS OR A MOTOR?'),
 (280,'КОТ ПОТЕРЯЛ КЕПКУ!','CAT LOST HIS CAP!'),
 (310,'ВЕТЕР СВИСТИТ!','WIND IS WHISTLING!'),
 (350,'РЕЖИМ ТУРБО','TURBO MODE'),
 (400,'АСФАЛЬТ В ПОЛОСКУ','ROAD IS A BLUR'),
 (450,'ШЛЕМ НА ГОЛОВЕ?','HELMET ON?'),
 (501,'ТЫ ТОЧНО НА ВЕЛИКЕ?','STILL ON A BIKE?'),
 (1600,'ГЛАЗА НА ДОРОГУ','EYES ON THE ROAD'))
turtle=(0x0000,0x0f00,0x1f98,0x3fec,0x3ffc,0xfff8,0x1980,0x3180)
bolt=(0x0380,0x0700,0x0e00,0x1fe0,0x03c0,0x0780,0x0700,0x0c00)
def reading(gps):
    return None if gps.raw_speed is None else int(gps.raw_speed*10+0.5)
def label(n,tr):
    if n is None:return tr('ЖДЁМ GPS','WAITING FOR GPS')
    for limit,ru,en in bands:
        if n<limit:return tr(ru,en)
def view(gps,fb,text,tr,clock,state):
    n=reading(gps)
    val='--' if n is None else '%d.%d'%(n//10,n%10)
    text(tr('СПОРТ +','SPORT +'),55,1,2)
    text(clock,161,1,1)
    text(state+' 16/20',259,1,3)
    fb.hline(10,24,300,4)
    text(val,115,31,1,2 if len(val)==5 else True)
    text(tr('КМ/Ч','KM/H'),268,84,3)
    if n is not None:
        for y,row in enumerate(turtle if n<40 else bolt):
            for x in range(16):
                if row&(32768>>x):fb.fill_rect(238+x*4,40+y*4,4,4,2)
    for i in range(30):
        fb.fill_rect(11+i*10,120,8,6,2 if n and n>i*15 else 4)
    fb.fill_rect(0,134,320,36,2 if n is not None else 0)
    phrase=label(n,tr)
    if n is not None and (gps.mm//1000000)%2:
        for edge,ru,en in ((5,'КОТ ВКЛЮЧИЛ ПАРКОВКУ','CAT IS PARKED'),(20,'ЧЕРЕПАХА УЖЕ ДОМА','TURTLE IS HOME'),(50,'УЛИТКА МИГНУЛА ФАРОЙ','SNAIL FLASHED ITS LIGHT'),(100,'КОТ ЕДЕТ ЗА ХЛЕБОМ','CAT ON A BREAD RUN'),(160,'ПЕДАЛИ В ЧАТЕ','PEDALS ONLINE'),(190,'ЦЕПЬ ПОЁТ','CHAIN IS SINGING'),(220,'МОЩНО! КОТ ОДОБРЯЕТ','POWER! CAT APPROVES'),(270,'УСЫ ПО ВЕТРУ','WHISKERS IN THE WIND'),(350,'КОТ УБРАЛ ШАССИ','CAT RETRACTED THE GEAR')):
            if n<edge:
                phrase=tr(ru,en)
                break
    text(phrase,160,142,0 if n is not None else 1)
