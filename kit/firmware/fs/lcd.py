# LILYGO T-Display S3 1.9 only: ST7789, parallel 8-bit, landscape
from machine import Pin, PWM
from time import sleep_ms
import micropython, framebuf
from array import array
pins=(39,40,41,42,45,46,47,48)
def out(n,x=1):
    return Pin(n,Pin.OUT,value=x)
power=out(15)
back=out(38,0)
rd=out(9)
wr=out(8)
dc=out(7)
cs=out(6)
rst=out(5)
data=[out(n,0) for n in pins]
d0,d1,d2,d3,d4,d5,d6,d7=data
@micropython.native
def send(x):
    wr(0)
    d0(x&1)
    d1((x>>1)&1)
    d2((x>>2)&1)
    d3((x>>3)&1)
    d4((x>>4)&1)
    d5((x>>5)&1)
    d6((x>>6)&1)
    d7((x>>7)&1)
    wr(1)
def cmd(n,*args):
    cs(0)
    dc(0)
    send(n)
    dc(1)
    for b in args:send(b)
    cs(1)
sleep_ms(30)
rst(0)
sleep_ms(30)
rst(1)
sleep_ms(150)
cmd(0x01)
sleep_ms(150)
cmd(0x11)
sleep_ms(130)
cmd(0x3a,0x55)
cmd(0x36,0x60)
cmd(0x21)
cmd(0x13)
cmd(0x29)
sleep_ms(40)
cmd(0x2a,0,0,1,63)
cmd(0x2b,0,35,0,204)
pwm=PWM(back,freq=5000,duty=0)
buf=bytearray(54400)
fb=framebuf.FrameBuffer(buf,320,170,framebuf.GS8)
# Compatibility output via machine.Pin. Retain all RGB565 bits.
pal=bytearray(16)
def rgb(i,col):
    v=((col>>8)&0xf800)|((col>>5)&0x7e0)|((col>>3)&31)
    pal[2*i]=v>>8
    pal[2*i+1]=v&255
for idx,color in enumerate((0,0xffffff,0x49eab0,0x9babb8,0x28363c,0xff5967,0xffab38,0x101416)):
    rgb(idx,color)

# Send the same high/low pair as send(hi); send(lo). Reuse latched
# data lines where possible. WR rises only after data is present.
@micropython.native
def pixels(b,p,left,top,right,bottom,write,put):
    prev=-1
    for y in range(top,bottom):
        base=y*320
        for pos in range(base+left,base+right):
            k=b[pos]*2
            hi=p[k]
            lo=p[k+1]
            if prev!=hi:
                put(hi)
            else:
                write(0)
                write(1)
            if hi!=lo:
                put(lo)
            else:
                write(0)
                write(1)
            prev=lo

# ESP32-S3 only. The LCD bus is on GPIO39..42 and GPIO45..48.
# Only write set/clear bits for these pins and WR. Check the output
# latches at each transition, both to detect errors and fence APB writes.
bus=array('I',[0]*16)
def pack():
    for k in range(16):
        v=pal[k]
        bus[k]=((v&15)<<7)|((v&240)<<9)
@micropython.viper
def burst(b:ptr8,p:ptr32,left:int,top:int,right:int,bottom:int)->int:
    gpio=ptr32(0x60004000)
    mask=0x1e780
    latched=-1
    for y in range(top,bottom):
        start=y*320+left
        stop=y*320+right
        for i in range(start,stop):
            k=b[i]<<1
            for t in range(2):
                value=int(p[k+t])
                gpio[3]=256
                if int(gpio[1])&256:
                    return 0
                if value!=latched:
                    gpio[6]=mask^value
                    gpio[5]=value
                    if (int(gpio[4])&mask)!=value:
                        return 0
                    latched=value
                gpio[2]=256
                if (int(gpio[1])&256)==0:
                    return 0
    return 1

# Test with CS high, so no test pattern reaches the panel.
pack()
probe=bytearray(range(8))
safe_key=Pin(14,Pin.IN,Pin.PULL_UP)
fast=bool(safe_key()) and bool(burst(probe,bus,0,0,8,1))
wr(1)
print('BikeOS LCD:', 'FAST' if fast else 'COMPAT')
old=bytearray(54400)
prevpal=bytearray(16)
bounds=array('I',[0]*136)
changes=bytearray(8)
first=True
@micropython.viper
def compare(b:ptr8,prev:ptr8,m:ptr8,d:ptr32,split:int):
    for side in range(2):
        x0=0
        x1=split
        if side==1:
            x0=split
            x1=320
        for band in range(17):
            left=320
            right=0
            top=170
            bot=0
            for y in range(band*10,band*10+10):
                base=y*320
                for x in range(x0,x1):
                    i=base+x
                    v=b[i]
                    if v!=prev[i] or m[v]:
                        if x<left:left=x
                        if x>=right:right=x+1
                        if y<top:top=y
                        bot=y+1
            off=(side*17+band)*4
            d[off]=left
            d[off+1]=top
            d[off+2]=right
            d[off+3]=bot

# Buffers are full aligned bytearrays. Compare 4 indices per word.
# The boundaries are rounded inwards, so neither half can cross split.
@micropython.viper
def compare_plain(b:ptr8,prev:ptr8,d:ptr32,split:int):
    a=ptr32(b)
    z=ptr32(prev)
    for side in range(2):
        x0=0
        x1=split
        if side==1:
            x0=split
            x1=320
        if x0>=x1:continue
        for band in range(17):
            left=320
            right=0
            top=170
            bot=0
            for y in range(band*10,band*10+10):
                base=y*320
                i=base+x0
                end=base+x1
                while i<end and (i&3)!=0 and b[i]==prev[i]:i+=1
                while i+4<=end and (i&3)==0 and a[i>>2]==z[i>>2]:i+=4
                while i<end and b[i]==prev[i]:i+=1
                if i==end:continue
                if i-base<left:left=i-base
                if top>y:top=y
                bot=y+1
                while end>i+1 and (end&3)!=0 and b[end-1]==prev[end-1]:end-=1
                while end>=i+5 and (end&3)==0 and a[(end>>2)-1]==z[(end>>2)-1]:end-=4
                while end>i+1 and b[end-1]==prev[end-1]:end-=1
                if end-base>right:right=end-base
            off=(side*17+band)*4
            d[off]=left
            d[off+1]=top
            d[off+2]=right
            d[off+3]=bot

def begin(x,y,end,bot):
    cmd(0x2a,x>>8,x&255,(end-1)>>8,(end-1)&255)
    cmd(0x2b,0,y+35,0,bot+34)
    cmd(0x2c)
    cs(0)
    dc(1)
def window(x,y,end,bot):
    global fast
    begin(x,y,end,bot)
    try:
        if fast:
            if burst(buf,bus,x,y,end,bot):return
            cs(1)
            wr(1)
            fast=False
            print('BikeOS LCD: switching to COMPAT')
            x,y,end,bot=0,0,320,170
            begin(x,y,end,bot)
        pixels(buf,pal,x,y,end,bot,wr,send)
    finally:
        cs(1)
def show(poll=None,split=320):
    global first
    if fast:pack()
    if first:
        window(0,0,320,170)
        first=False
    else:
        for k in range(8):
            i=k*2
            changes[k]=int(pal[i]!=prevpal[i] or pal[i+1]!=prevpal[i+1])
        if pal==prevpal:compare_plain(buf,old,bounds,split)
        else:compare(buf,old,changes,bounds,split)
        # Join neighbouring bands only if this adds little empty space.
        for side in range(2 if split<320 else 1):
            end=0
            for k in range(side*68,side*68+68,4):
                x=bounds[k]
                r=bounds[k+2]
                if r<=x:continue
                y=bounds[k+1]
                b=bounds[k+3]
                if end:
                    l=min(left,x)
                    h=max(end,r)
                    if (h-l)*(b-top)<=(end-left)*(bot-top)+(r-x)*(b-y)+160:
                        left,end,bot=l,h,b
                        continue
                    if poll:poll()
                    window(left,top,end,bot)
                left,top,end,bot=x,y,r,b
            if end:
                if poll:poll()
                window(left,top,end,bot)
    old[:]=buf
    prevpal[:]=pal
    if poll:poll()

@micropython.viper
def stamp(dst:ptr8,src:ptr8,start:int,x:int,y:int,w:int,h:int,c:int):
    for j in range(h):
        for i in range(w):
            if src[start+j*w+i] and x+i>=0 and x+i<320 and y+j>=0 and y+j<170:
                dst[(y+j)*320+x+i]=c
def load(name):
    with open(name+'.txt') as f: letters=f.read()
    with open(name+'.dat','rb') as f: mask=f.read()
    return letters,mask
fonts=(load('font'),load('digits'),load('narrow'))
def text(s,x,y,c=1,big=False,center=True):
    letters,mask=fonts[int(big)]
    w,h=((18,20),(60,88),(47,70))[int(big)]
    steps=[(22 if a in '.:' else 41) if big==2 else (28 if a in '.:' else 55) if big else (7 if a in ' .!:,I' else 14 if a in 'MWШЩЖЫЮФ' else 12) for a in s]
    if center:x-=sum(steps)//2
    for a,step in zip(s,steps):
        k=letters.find(a)
        if k>=0:stamp(buf,mask,k*w*h,x+(3 if a=="/" else 0),y,w,h,c)
        x+=step
