from pathlib import Path
import sys, shutil, zipfile, subprocess
root = Path(__file__).resolve().parent
versions = {p.stem:p for p in (root/'versions').glob('*.zip')}
if len(sys.argv)!=2 or sys.argv[1] not in versions:
    sys.exit('python unpack.py ВЕРСИЯ — доступны '+', '.join(sorted(versions)))
v=sys.argv[1]
out=root/'local'/v
if out.exists():
    sys.exit('Папка уже существует, сохрани её отдельно перед повторной распаковкой.')
with zipfile.ZipFile(versions[v]) as z:
    z.extractall(out)
fw=out/'firmware' if (out/'firmware').is_dir() else out
shutil.copyfile(root/'base.bin',fw/'base.bin')
if (out/'setup_pair.py').exists():
    subprocess.run([sys.executable,str(out/'setup_pair.py')],check=True)
print(out)
