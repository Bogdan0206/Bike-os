#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $EUID == 0 ]]; then echo "Запусти без sudo"; exit 1; fi
for bin in idevice_id idevicepair systemctl python; do command -v "$bin" >/dev/null || { echo "Не установлен $bin. См. README.md"; exit 1; }; done
python -c 'import sys,tkinter; assert sys.version_info >= (3,11)'
[[ -f SHA256SUMS && -f BikeOS-Connect-unsigned.ipa ]] || { echo "Скачай PedalSign-Linux-0.2.0.zip из Releases"; exit 1; }
sha256sum -c SHA256SUMS
base="$HOME/.local/share/pedalsign"
units="$HOME/.config/systemd/user"
mkdir -p "$HOME/.local/bin" "$units" "$HOME/.local/share/applications"
install -d -m700 "$base"
python - "$base" <<'PY'
import urllib.request as net,hashlib,json,sys,pathlib,platform
arch={'x86_64':'x86_64','aarch64':'aarch64'}[platform.machine()]
repo='second-light/Sidelight'
tag='v1.6.0'
name='sidelight-cli-linux-'+arch
url='https://github.com/'+repo+'/releases/download/'+tag+'/'+name
target=pathlib.Path(sys.argv[1])/'sidelight-cli'
def get(url):
    with net.urlopen(net.Request(url,headers={'User-Agent':'PedalSign-Linux/0.2.0'}),timeout=100) as r:return r.read()
print('Загрузка Sidelight CLI',tag,flush=True)
release=json.loads(get('https://api.github.com/repos/'+repo+'/releases/tags/'+tag))
a=next(a for a in release['assets'] if a['name']==name)
if a['browser_download_url'].lower()!=url.lower() or not a.get('digest'):sys.exit('Не удалось подтвердить источник или SHA-256')
data=get(url)
if 'sha256:'+hashlib.sha256(data).hexdigest()!=a['digest'] or not data.startswith(b'\x7fELF'):sys.exit('Ошибка проверки CLI')
tmp=target.with_suffix('.tmp')
tmp.write_bytes(data);tmp.chmod(0o700);tmp.replace(target)
PY
"$base/sidelight-cli" --help >/dev/null
install -m700 pedal.py "$HOME/.local/bin/pedalsign"
install -m600 BikeOS-Connect-unsigned.ipa "$base/"
install -m644 pedalsign*.service pedalsign.timer "$units/"
cat > "$HOME/.local/share/applications/pedalsign.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PedalSign
Exec="$HOME/.local/bin/pedalsign"
Terminal=false
Icon=phone
Categories=Utility;
EOF
systemctl --user daemon-reload
"$HOME/.local/bin/pedalsign" setup
