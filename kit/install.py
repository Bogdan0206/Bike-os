"""Install update over USB using mpremote. It never writes raw flash."""
from pathlib import Path
import argparse,subprocess,datetime,os,sys
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('board',choices=['tdisplay','atoms3'])
p.add_argument('port',help='e.g. /dev/ttyACM0')
a=p.parse_args()
tool=[sys.executable,'-m','mpremote','connect',a.port]
def run(*args,check=True):
    return subprocess.run(tool+list(args),check=check,capture_output=True,text=True)
if a.board=='tdisplay':
    r=run('fs','cat',':bike_version.py',check=False)
    if r.returncode or not any(v in r.stdout for v in ('3.8.0','3.9.0','4.0.0','4.1.0','4.2.0','4.3.0','5.0.0','5.1.0')):
        sys.exit('Expected existing BikeOS 3.8.0, 3.9.0 through 5.1.0 on T-Display; no changes made.')
    source=ROOT/'firmware/fs'
    names=('connect5.py','nav.py','desk.py','rideplus.py','coach.py','way.py','motion_key.py','motion_wire.py','motion.py','media.py','portal.py','cat.dat','bike_version.py','main.py')
    if '5.0.0' in r.stdout or '5.1.0' in r.stdout:
        names=('main.py','bike_version.py')
    elif '4.2.0' in r.stdout or '4.3.0' in r.stdout or '5.0.0' in r.stdout:
        names=('connect5.py','nav.py','portal.py','motion.py','media.py','way.py','coach.py','rideplus.py','main.py','bike_version.py')
else:
    source=ROOT/'atoms3'
    names=('motion_key.py','motion_wire.py','atom_hw.py','main.py')
    r=run('exec','import sys; print(sys.platform)',check=False)
    if r.returncode or 'esp32' not in r.stdout:
        sys.exit('ESP32 MicroPython not detected; no changes made.')
    if 'motion_key.py' in run('ls').stdout:
        names=('motion_wire.py','atom_hw.py','main.py')
    print('Confirm this is the normal AtomS3 with LCD, not T-Display or AtomS3 Lite.')
    if input('Type ATOMS3: ')!='ATOMS3':sys.exit('Cancelled')
backup=ROOT/('backup-'+a.board+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
backup.mkdir()
# Back up every file being changed if it exists. Main is required on the T-Display.
r=run('ls')
listing=r.stdout
print(listing)
for name in names + (('index.html',) if a.board=='tdisplay' else ()):
    if name in listing:
        run('fs','cp',':'+name,str(backup/name))
    elif a.board=='tdisplay' and name in ('main.py','media.py','cat.dat','bike_version.py'):
        sys.exit('Expected file absent: '+name+'; no update made.')
print('Backup:',backup)
try:
    for name in names:
        print('Copy',name)
        run('fs','cp',str(source/name),':'+name)
    if a.board=='tdisplay' and 'index.html' in listing:
        run('fs','rm',':index.html')
except subprocess.CalledProcessError as e:
    print(e.stderr or e.stdout or str(e))
    print('Update interrupted. Restore backed-up files before rebooting.')
    sys.exit(1)
print('Update copied. Reset the target board.')
