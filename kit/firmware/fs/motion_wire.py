# 20-byte authenticated BLE frames, shared between both units.
import hashlib,struct
from motion_key import KEY
SERVICE='58e19c4a-0ca1-46ae-91c3-29f0c4704d10'
READ='58e19c4a-0ca1-46ae-91c3-29f0c4704d11'
WRITE='58e19c4a-0ca1-46ae-91c3-29f0c4704d12'
def mac(data):
    k=KEY+b'\0'*(64-len(KEY))
    a=bytes(x^0x36 for x in k);b=bytes(x^0x5c for x in k)
    return hashlib.sha256(b+hashlib.sha256(a+data).digest()).digest()[:8]
def eq(a,b):
    if len(a)!=len(b):return False
    n=0
    for x,y in zip(a,b):n|=x^y
    return n==0
def frame(prefix,payload):
    if len(payload)!=12:raise ValueError('frame size')
    return payload+mac(prefix+payload)
def unpack(prefix,data):
    if len(data)!=20 or not eq(data[12:],mac(prefix+data[:12])):return None
    return data[:12]
def newer(n,old):
    return old is None or 0<(n-old)&65535<32768
def seq(n):
    return struct.pack('<H',n&65535)
def number(p):
    return struct.unpack('<H',p[:2])[0]
def status_packet(s,kind,payload):
    return seq(s)+bytes([kind])+payload[:9]+bytes(max(0,9-len(payload)))
def ascii_label(s):
    letters='АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
    latin=('A','B','V','G','D','E','YO','ZH','Z','I','Y','K','L','M','N','O','P','R','S','T','U','F','KH','TS','CH','SH','SCH','','Y','','E','YU','YA')
    out=''
    for c in s.upper():
        if c in letters:out+=latin[letters.index(c)]
        elif ' '<=c<='~':out+=c
        else:out+=' '
    return out.strip().encode()[:27]
