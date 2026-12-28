from pathlib import Path
import secrets
root=Path(__file__).resolve().parent/'kit'
paths=[root/path/'motion_key.py' for path in ('atoms3','firmware/fs')]
files=[p.read_bytes() for p in paths if p.exists()]
if files and (not files[0].strip() or any(v!=files[0] for v in files)):
    raise SystemExit('Проверь локальные ключи. Ничего не изменено.')
data=files[0] if files else ('KEY='+repr(secrets.token_bytes(32))+'\n').encode()
for p in paths:
    if not p.exists():
        with p.open('xb') as f:f.write(data)
print('Пара готова. Устанавливай обе платы из одной папки.')
