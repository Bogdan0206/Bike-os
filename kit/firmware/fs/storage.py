# Alternate complete records. A short write never replaces the other slot.
import json
class Store:
    def __init__(self,name):
        self.name=name
        self.seq=0
        self.data=None
        self.failed=False
        for i in range(2):
            try:
                with open(name+str(i)) as f:n,p,end=json.load(f)
                if type(n)==int and n==end and n>self.seq and type(p)==list:
                    self.seq=n
                    self.data=p
            except (OSError,ValueError,TypeError):pass
    def put(self,p):
        if self.data==p and not self.failed:return True
        n=self.seq+1
        try:
            with open(self.name+str(n%2),'w') as f:json.dump([n,p,n],f)
            self.seq=n
            self.data=p[:]
            self.failed=False
            return True
        except OSError:
            self.failed=True
            return False
