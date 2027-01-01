"""Pair BikeOS 4.2.0 with a regular AtomS3 over USB."""
import argparse, os, secrets, subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('board', choices=['tdisplay','atoms3'])
parser.add_argument('port')
a = parser.parse_args()
os.umask(0o077)
key=root/'motion_key.py'
if a.board=='atoms3' and not key.exists():
    sys.exit('Сначала выполни pair.py tdisplay ПОРТ в этой же папке.')
def remote(*args):
    subprocess.run([sys.executable,'-m','mpremote','connect',a.port,*args],check=True)
if a.board=='tdisplay':
    remote('exec',"import bike_version; assert bike_version.VERSION=='4.2.0'")
else:
    remote('exec',"import sys,os; assert sys.platform=='esp32' and 'ESP32S3' in os.uname().machine.upper().replace('-',''); assert 'bike_version.py' not in os.listdir('/')")
print('Target:',a.board,a.port)
if input('Записать файлы и заменить ключ? Введи '+a.board.upper()+': ').strip()!=a.board.upper():
    sys.exit('Отмена')
if not key.exists():
    with key.open('xb') as f:
        f.write(('KEY='+repr(secrets.token_bytes(32))+'\n').encode())
if not key.read_bytes().startswith(b'KEY=') or key.stat().st_size<38:
    sys.exit('Проверь локальный файл ключа')
names=['motion_key.py']
if a.board=='atoms3': names+=['motion_wire.py','atom_hw.py','main.py']
for name in names:
    remote('fs','cp',str(root/name),':'+name)
print('OK. Нажми Reset на плате. Не публикуй motion_key.py.')
