# Original indexed pixel art. Run with Python + Pillow before build.py to redraw.
from pathlib import Path
version=Path("VERSION").read_text().strip()
from PIL import Image,ImageDraw
from math import sin,cos,pi
colors=[0x19162e,0xfff2ce,0x55efcf,0x56518a,0xff9260,0xf55372,0x9785da,0xffadbc]
frames=[]
with open('fs/cat.dat','wb') as out:
 for f in range(48):
    im=Image.new('P',(160,85),6)
    im.putpalette([v>>k&255 for v in colors for k in (16,8,0)])
    d=ImageDraw.Draw(im)
    def box(x,y,w,h,c):d.rectangle((x,y,x+w-1,y+h-1),c)
    def oval(x,y,r,c):d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    def line(p,c,w=1):d.line(p,c,width=w,joint='curve')
    def edge(p,c,w):line(p,0,w+2);line(p,c,w)
    box(0,21,160,40,7)
    box(0,34,160,24,4)
    oval(128,28,12,1)
    for y in (30,34,38):box(112,y,32,1,7)
    for x,y in [(9,13),(113,6),(44,22),(155,19)]:
        x=x+round(3*sin(f*pi/24))
        for i in [x,x+160]:
            box(i,y,21,2,1);box(i+4,y-2,12,2,1);box(i+8,y-4,5,2,1)
    for x,y in [(4,4),(77,8),(100,18),(48,10),(25,26),(148,7)]:
        box(x,y,1,1,1)
        if (x+f)%24<8:box(x-1,y,3,1,1);box(x,y-1,1,3,1)
    for j in range(-1,3):
        x=j*80-f*80//48
        d.polygon([(x,53),(x+18,36),(x+25,41),(x+42,26),(x+72,54),(x+80,48),(x+80,65),(x,65)],6)
        d.polygon([(x+35,32),(x+42,26),(x+51,34),(x+44,31),(x+41,33),(x+40,30)],1)
    for j in range(-1,3):
        x=j*96-2*f
        d.polygon([(x,60),(x+26,44),(x+47,52),(x+67,39),(x+96,60),(x+96,70),(x,70)],3)
        for k,h in [(7,20),(17,12),(67,32),(76,17),(88,24)]:
            a=x+k
            for y in (0,5,10):
                b=64-h+y
                d.polygon([(a,b),(a-4-y//3,b+10),(a+4+y//3,b+10)],0)
            box(a-1,64-h+10,3,h-6,0)
    box(0,63,160,22,0);box(0,65,160,1,2);box(0,67,160,14,3)
    for i in range(-1,8):
        x=i*32-(4*f)%32
        box(x,76,15,2,1);box(x+7,70,6,1,6);box(x,82,9,1,2)
    box(48,72,65,2,0)
    phase=2*pi*f/16
    bob=round(sin(phase*2))
    for x in (59,101):
        for i in range(5):
            a=2*pi*i/5+2*pi*f*3/48
            line([(x,61),(x+round(10*cos(a)),61+round(10*sin(a)))],1)
        for r,c in [(11,0),(9,2)]:
            d.ellipse((x-r,61-r,x+r,61+r),outline=c,width=2 if r==11 else 1)
        oval(x,61,2,0)
    # Far foot, frame, saddle and bars
    dx,dy=round(6*cos(phase)),round(6*sin(phase))
    edge([(74,43),(83-dx,46-dy),(79-dx,59-dy)],4,3)
    for p in [[(59,61),(79,59),(94,45),(73,46),(59,61)],[(79,59),(72,42)],[(101,61),(92,40),(97,39)]]:
        edge(p,2,2)
    box(65,41,12,3,0);oval(79,59,3,0);oval(79,59,1,1)
    # Curled tail
    t=round(2*sin(phase))
    tail=[(71,39),(63,41),(55,39+t),(52,34+t),(48,33+t)]
    edge(tail,4,4);box(47,32+t,4,4,1);box(56,38+t,2,4,5)
    y=bob
    d.ellipse((66,28+y,86,42),4,0,2)
    edge([(79,31+y),(86,38),(94,39)],4,4);box(92,37,4,4,1)
    # Pedal
    line([(79,59),(79+dx,59+dy)],0,2)
    edge([(72,40),(83+dx//2,45+dy//2),(79+dx,56+dy)],4,4)
    box(76+dx,55+dy,9,5,0);box(77+dx,56+dy,7,3,1)
    # Scarf
    edge([(79,30+y),(68,30+y),(60,26-t),(49,28+t)],5,3)
    box(72,29+y,14,4,5)
    # Cat sprite
    sprite=[
    '00              00',
    '0400          0040',
    '045400000000004540',
    '045544044404445540',
    '044444044404444440',
    '044444444444444440',
    '044444444444444440',
    '044444440044440040',
    '044444440044440040',
    '044444440044440040',
    '044454441110011110',
    '044444411111111110',
    ' 0444411110101010 ',
    '  00011111111100  ',
    '     000000000    ']
    for j,row in enumerate(sprite):
        for i,c in enumerate(row):
            if c!=' ':box(69+i*2,3+j*2+y,2,2,4 if f in (22,23) and j in (7,8) and i in (8,9,14,15) else int(c))
    for x in [65,103]:
        box(x,22+y,6,1,0);box(x,25+y,6,1,0)
    # Fixed nameplate, below both wheels. Keep lane markings moving at the sides.
    glyph={
    'B':'1e11111e11111e','I':'1f04040404041f','K':'11121418141211','E':'1f10101e10101f',
    'O':'0e11111111110e','S':'0f10100e01011e',' ':'00000000000000',
    '0':'0e11131519110e','1':'040c040404040e','2':'0e11010204081f','3':'1e01010e01011e',
    '4':'02060a121f0202','5':'1f10101e01011e','6':'0e10101e11110e','7':'1f010204080808',
    '8':'0e11110e11110e','9':'0e11110f01010e','.':'00000000000606'}
    label='BIKE OS '+version
    widths=[3 if c in ' .' else 6 for c in label]
    x=(161-sum(widths))//2
    assert x>8
    for j in range(10):
        box(x-6-j//3,75+j,160-2*x+12+2*(j//3),1,0)
    for i,c in enumerate(label):
        for j,row in enumerate(bytes.fromhex(glyph[c])):
            for bit in range(5):
                if row & (16>>bit):box(x+bit-(2 if c=='.' else 0),77+j,1,1,1 if i<4 else 2 if i<7 else 4)
        x+=widths[i]
    out.write(im.resize((320,170),Image.Resampling.NEAREST).tobytes())
    frames.append(im.resize((640,340),Image.Resampling.NEAREST))

frames[0].save('BikeOS-'+version+'-Cat.gif',save_all=True,append_images=frames[1:],loop=0,duration=100,optimize=False)
