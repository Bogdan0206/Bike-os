from pathlib import Path
from littlefs import LittleFS,UserContext
import hashlib,struct
root=Path(__file__).resolve().parent
import os,re,runpy
os.chdir(root)
version=Path("VERSION").read_text().strip()
assert re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,3})?",version)
Path("fs/bike_version.py").write_text("VERSION="+repr(version)+"\n")
for target in [Path("README.txt")]:
    updated=re.sub(r"(?i)(bikeos[ -])\d+(?:\.\d+)+",lambda m:m[1]+version,target.read_text())
    target.write_text(updated)
runpy.run_path("cat_art.py")
base=(root/'base.bin').read_bytes()
assert base[0]==233 and base[12]==9 and base[65536]==233
off,length=struct.unpack_from('<II',base,0x8064)
assert off==0x200000 and length==0x600000 and len(base)<off
params=dict(block_size=4096,block_count=length//4096,disk_version=0x00020000,prog_size=32,read_size=32,cache_size=128,lookahead_size=32)
fs=LittleFS(**params)
files=sorted(p for p in (root/'fs').iterdir() if p.is_file() and p.suffix in ('.py','.dat','.txt','.html'))
for fn in files:
    with fs.open('/'+fn.name,'wb') as stream:stream.write(fn.read_bytes())
fs.unmount()
path=root/('BikeOS-'+version+'-GPS.bin')
path.write_bytes(base.ljust(off,b'\xff')+fs.context.buffer)
blob=path.read_bytes()
check=LittleFS(context=UserContext(buffer=bytearray(blob[off:])),mount=False,**params)
check.mount()
for fn in files:
    with check.open('/'+fn.name,'rb') as f:assert f.read()==fn.read_bytes()
print(check.listdir('/'))
digest=hashlib.sha256(blob).hexdigest()
Path("SHA256SUMS").write_text(digest+'  '+path.name+'\n')
print(digest,path.name)
