import os,tempfile,sys,json,shutil,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
src=root/'firmware/fs'
sys.path.insert(0,str(src))
import hostshim,bench
with tempfile.TemporaryDirectory() as tmp:
 old=os.getcwd()
 try:
  os.chdir(tmp)
  for n in ('boot.dat','main.py'):shutil.copy(src/n,tmp)
  d=bench.boot();p=d['portal'];p.ip='192.168.4.1';p.pin='012345'
  try:p.reply(b'GET / HTTP/1.1\r\nHost: 192.168.4.1\r\nX-Bike-Pin: 012345\r\n\r\n',d['api'])
  except ValueError:pass
  else:raise AssertionError()
  assert b'403' in p.reply(b'GET /state HTTP/1.1\r\nHost: 192.168.4.1\r\n\r\n',d['api'])
  raw=p.reply(sys.stdin.buffer.read(),d['api'])
  print(json.dumps([int(raw.split()[1]),json.loads(raw.split(b'\r\n\r\n')[1] or b'null')]))
 finally:os.chdir(old)
