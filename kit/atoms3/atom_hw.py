# AtomS3 with 128x128 GC9107 and MPU6886, not Lite.
from machine import Pin,SPI,I2C
import time,framebuf,struct
def color(r,g,b):
    # Pre-swap RGB565 so framebuf transmits native LCD byte order.
    c=((r&248)<<8)|((g&252)<<3)|(b>>3)
    return ((c&255)<<8)|(c>>8)
class Display:
    def __init__(self):
        self.cs=Pin(15,Pin.OUT,value=1);self.dc=Pin(33,Pin.OUT)
        rst=Pin(34,Pin.OUT,value=1);self.bl=Pin(16,Pin.OUT,value=0)
        self.spi=SPI(2,baudrate=24000000,sck=Pin(17),mosi=Pin(21),miso=None)
        rst(0);time.sleep_ms(120);rst(1);time.sleep_ms(120)
        self.cmd(0x11);time.sleep_ms(120)
        self.cmd(0x3A,b'\x05');self.cmd(0x36,b'\x08')
        self.cmd(0x21);self.cmd(0x29);time.sleep_ms(20)
        self.buf=bytearray(128*128*2)
        self.fb=framebuf.FrameBuffer(self.buf,128,128,framebuf.RGB565)
        self.fb.fill(0);self.show();self.bl(1)
    def cmd(self,n,data=None):
        self.cs(0);self.dc(0);self.spi.write(bytes([n]))
        if data is not None:self.dc(1);self.spi.write(data)
        self.cs(1)
    def show(self):
        self.cmd(0x2a,struct.pack('>HH',2,129))
        self.cmd(0x2b,struct.pack('>HH',1,128))
        self.cs(0);self.dc(0);self.spi.write(b'\x2c')
        self.dc(1);self.spi.write(self.buf);self.cs(1)
class IMU:
    def __init__(self):
        self.i2c=I2C(0,sda=Pin(38),scl=Pin(39),freq=400000)
        self.ready=False
        self.init()
    def init(self):
        try:
            if self.i2c.readfrom_mem(0x68,0x75,1)[0]!=0x19:raise OSError('MPU6886 ID')
            for reg,val in ((0x6b,0x80),(0x6b,0x01),(0x6c,0x00),(0x1c,0x10),(0x1b,0x18),(0x1a,0x03),(0x19,0x04)):
                self.i2c.writeto_mem(0x68,reg,bytes([val]));time.sleep_ms(100 if val==0x80 else 10)
            self.ready=True
        except Exception as e:self.ready=False;print('IMU',repr(e))
    def read(self):
        if not self.ready:return None
        try:
            x,y,z,t,gx,gy,gz=struct.unpack('>7h',self.i2c.readfrom_mem(0x68,0x3b,14))
            return (x/4096,y/4096,z/4096,gx/16.4,gy/16.4,gz/16.4)
        except OSError:return None
