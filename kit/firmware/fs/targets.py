# Dates are from RMC (ddmmyy), 2000..2099. Day zero is Saturday 01.01.2000.
DAY=86400000
def date(s):
    if len(s)!=6 or not s.isdigit():return None
    d,m,y=int(s[:2]),int(s[2:4]),int(s[4:])
    days=(31,29 if y%4==0 else 28,31,30,31,30,31,31,30,31,30,31)
    if not 1<=m<=12 or not 1<=d<=days[m-1]:return None
    return y*365+(y+3)//4+sum(days[:m-1])+d-1,12*y+m-1,d==days[m-1]

class Targets:
    def __init__(self):
        self.goals=[10,50,200]
        # Moscow and Krasnoyarsk in parallel, so a zone change preserves both.
        self.rows=[[-1,0,0] for i in range(6)]
        self.valid=False
        self.cached=None
        self.day=None
    def snapshot(self):
        return [self.goals[:]]+[r[:] for r in self.rows]
    def restore(self,p):
        if type(p)!=list or len(p)!=7:return
        if not all(type(a)==list and len(a)==3 and all(type(n)==int for n in a) for a in p):return
        if not all(0<=n<=9999 for n in p[0]):return
        if not all(k>=-1 and v>=0 and hit in (0,1) for k,v,hit in p[1:]):return
        self.goals=p[0][:]
        self.rows=[r[:] for r in p[1:]]
    def add(self,s,t,step,dt,zone,alerts):
        if s!=self.cached:self.day=date(s);self.cached=s
        self.valid=self.day is not None
        if not self.valid:return
        day,month,last=self.day
        for z in range(2):
            carry,local=divmod(t+(7 if z else 3)*3600000,DAY)
            today=day+carry
            keys=(today,(today+5)//7,month+int(carry and last))
            for i in range(3):
                row=self.rows[z*3+i]
                n=step
                if row[0]>keys[i]:
                    if zone==z:self.valid=False
                    continue
                if row[0]!=keys[i]:
                    if dt and local<dt:n=step*local//dt
                    row[0],row[1],row[2]=keys[i],0,0
                row[1]+=n
                goal=self.goals[i]*1000000
                if goal and row[1]>=goal and not row[2]:
                    row[2]=1
                    if z==zone and i+7 not in alerts:alerts.append(i+7)
    def set(self,i,n):
        self.goals[i]=n
        for j in (i,i+3):
            r=self.rows[j]
            r[2]=int(n>0 and r[1]>=n*1000000)
