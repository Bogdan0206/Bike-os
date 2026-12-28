import random
class Focus:
    def __init__(self):
        self.mode=0
        self.rounds=0
        self.reset()
    def reset(self):
        self.running=False
        self.left=(25,5,15)[self.mode]*60000
    def press(self,k):
        if k:self.running=not self.running
        elif not self.running:
            self.mode=(self.mode+1)%3
            self.reset()
    def tick(self,dt,alerts):
        if not self.running:return
        self.left-=dt
        if self.left<=0:
            alerts.append(11 if self.mode else 10)
            if self.mode:self.mode=0
            else:
                self.rounds+=1
                self.mode=2 if self.rounds%4==0 else 1
            self.reset()
    def draw(self,t,tr,head,hints):
        head(tr(('ФОКУС','ПЕРЕРЫВ','ДЛИННЫЙ ПЕРЕРЫВ'),('FOCUS','BREAK','LONG BREAK'))[self.mode]+' / '+str(self.rounds))
        n=(self.left+999)//1000
        t('%02d:%02d'%(n//60,n%60),160,44,2,2)
        hints('--' if self.running else tr('РЕЖИМ','MODE'),tr('ПАУЗА','PAUSE') if self.running else tr('СТАРТ','START'))
class Echo:
    def __init__(self):
        self.best=0
        self.reset()
    def reset(self):
        self.state='ready'
        self.seq=[]
        self.idx=0
    def add(self,now):
        self.seq.append(random.getrandbits(1))
        self.start=now
        self.state='show'
        self.idx=0
    def tick(self,now,v,alert):
        if v is not None and v>=2:
            self.state='stop'
        elif self.state=='stop':self.reset()
        elif self.state=='show':
            if alert:self.start=now
            elif now-self.start>=len(self.seq)*800+400:self.state='copy'
    def press(self,k,now):
        if self.state in ('ready','lost','won'):
            self.reset();self.add(now)
        elif self.state=='copy':
            if k!=self.seq[self.idx]:
                self.state='lost'
                return
            self.idx+=1
            if self.idx==len(self.seq):
                self.best=max(self.best,self.idx)
                if self.idx==20:self.state='won'
                else:self.add(now)
    def draw(self,now,fb,t,tr,head,hints):
        head(tr('ЭХО / РЕКОРД ','ECHO / BEST ')+str(self.best))
        if self.state=='stop':
            t(tr('ТОЛЬКО НА ОСТАНОВКЕ','STOP TO PLAY'),160,70,6)
            return
        if self.state in ('show','copy'):
            t((tr('ЗАПОМНИ ','WATCH ') if self.state=='show' else tr('ПОВТОРИ ','REPEAT '))+str(len(self.seq)),160,38)
            pos=now-self.start-400
            lit=self.seq[pos//800] if self.state=='show' and 0<=pos<len(self.seq)*800 and pos%800<550 else -1
            for i in range(2):
                fb.fill_rect(15+150*i,70,140,51,2 if lit==i else 4)
                t('AB'[i],85+150*i,84,0 if lit==i else 1)
            if self.state=='copy':t('%d / %d'%(self.idx,len(self.seq)),160,143,3)
        else:
            t(tr('КОТ ЗАПУТАЛСЯ!','CAT GOT LOST!') if self.state=='lost' else tr('ВСЕ 20! МЯУ!','ALL 20! MEOW!') if self.state=='won' else tr('ПОВТОРИ РИТМ A И B','COPY THE A B PATTERN'),160,65,2)
            hints(tr('СТАРТ','START'),tr('СТАРТ','START'))
