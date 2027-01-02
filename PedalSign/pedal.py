#!/usr/bin/env python3
"""PedalSign 0.2.0 · one personal app, one trusted USB device."""
import datetime, fcntl, hashlib, json, os, pathlib, plistlib, re, shutil, subprocess as sp, sys, time, zipfile
P=pathlib.Path
ROOT=P.home()/'.local/share/pedalsign'
CLI=ROOT/'sidelight-cli'
STATE=ROOT/'state.json'
TIMER='pedalsign.timer'
def init():
    os.umask(0o077)
    ROOT.mkdir(parents=True,exist_ok=True)
    os.chdir(ROOT)
def read():
    return json.loads(STATE.read_text()) if STATE.exists() else {}
def write(s):
    f=ROOT/'state.tmp'
    f.write_text(json.dumps(s))
    f.replace(STATE)
def stamp(t):
    return datetime.datetime.fromtimestamp(t).strftime('%d.%m.%Y  %H:%M') if t else '—'
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def info(path):
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',n)]
        if len(names)!=1 or z.getinfo(names[0]).file_size>2000000:raise ValueError('Некорректный IPA')
        meta=plistlib.loads(z.read(names[0]))
        if z.testzip():raise ValueError('Повреждён IPA')
        return meta['CFBundleIdentifier'],meta['CFBundleShortVersionString']
def devices():
    r=sp.run(['idevice_id','-l'],capture_output=True,text=True,timeout=12,check=True)
    return [v for v in r.stdout.splitlines() if re.fullmatch('[a-fA-F0-9-]{20,48}',v)]
def ctl(*args):
    return sp.run(['systemctl','--user',*args],capture_output=True,text=True,timeout=20)
def notify(msg):
    print(msg,flush=True)
    if shutil.which('notify-send'):
        try:sp.run(['notify-send','PedalSign',msg],timeout=5,check=False)
        except (OSError,sp.TimeoutExpired):pass
def lock():
    f=(ROOT/'lock').open('a')
    try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:f.close();raise SystemExit('Одна установка уже идёт')
    return f
def args(s):
    return [str(CLI),'sign','--package',str(ROOT/(s['sha']+'.ipa')),'--apple-id','--register-and-install','--udid',s['device']]
def refresh(manual=False,s=None):
    with lock():return _refresh(manual,s)
def _refresh(manual,s):
    s=read() if s is None else s
    if not s:raise SystemExit('Сначала выполни setup')
    if not manual and (s.get('blocked') or time.time()<s.get('last',0)+86400):return
    if s['device'] not in devices():
        if manual:raise SystemExit('Подключи нужный iPhone по USB и повтори команду')
        s['message']='Жду iPhone по USB'
        write(s)
        print(s['message'])
        return
    path=ROOT/(s['sha']+'.ipa')
    if not path.exists() or digest(path)!=s['sha'] or not CLI.exists() or digest(CLI)!=s['cli']:
        s.update(blocked=True,message='Изменился IPA или CLI. Проверь файлы и повтори setup.')
        write(s);notify(s['message']);return
    s.update(blocked=True,message='Установка начата. При прерывании повтори вручную.')
    write(s)
    try:
        # Never pass account secrets as arguments or send prompts to the journal.
        io={} if manual else dict(stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        result=sp.run(args(s),timeout=540,**io)
        if result.returncode:raise RuntimeError('CLI '+str(result.returncode))
    except (OSError,RuntimeError,sp.TimeoutExpired) as exc:
        s['message']='Пауза. Открой терминал и выполни pedalsign retry.'
        write(s);notify(s['message']);raise SystemExit(1) from exc
    s.update(last=int(time.time()),message='Sidelight завершил установку без ошибок',blocked=False)
    write(s);notify(s['message'])
def setup(path):
    app,ver=info(path)
    ids=devices()
    if len(ids)!=1:raise SystemExit('Подключи ровно один разблокированный iPhone по USB и подтверди доверие.')
    print(app,ver,'· iPhone …'+ids[0][-6:])
    helptext=sp.check_output([str(CLI),'sign','--help'],text=True,stderr=sp.STDOUT)
    if not all(opt in helptext for opt in ('--package','--apple-id','--register-and-install','--udid')):
        raise SystemExit('Не совпадают параметры Sidelight. Автоустановка отменена.\n'+helptext)
    if input('Установить и повторять раз в сутки на этом телефоне? [y/N] ').strip().lower()!='y':return
    sp.run(['idevicepair','-u',ids[0],'pair'],check=True)
    sp.run([str(CLI),'account','login'],check=True)
    sha=digest(path)
    target=ROOT/(sha+'.ipa')
    if path.resolve()!=target:shutil.copyfile(path,target)
    refresh(True,dict(app=app,version=ver,sha=sha,device=ids[0],cli=digest(CLI)))
    if not read().get('last') or read().get('sha')!=sha or read().get('device')!=ids[0]:raise SystemExit('Повтори setup с подключённым телефоном')
    ctl('daemon-reload').check_returncode()
    ctl('enable','--now',TIMER).check_returncode()
    print('Таймер включён. Для управления запусти pedalsign.')
def gui():
    import tkinter as tk
    from tkinter import messagebox
    bg='#0d1518';panel='#192529';lime='#c3fb6b';fg='#edf5ee';muted='#a3bab9'
    w=tk.Tk();w.title('PedalSign');w.configure(bg=bg);w.resizable(False,False)
    def label(parent,text,size=11,color=fg,bold=False):
        a=tk.Label(parent,text=text,fg=color,bg=parent['bg'],font=('DejaVu Sans',size,'bold' if bold else 'normal'),anchor='w',wraplength=389,justify='left')
        a.pack(fill='x',padx=20,pady=4);return a
    label(w,'PEDALSIGN 0.2.0    /    LINUX',10,lime,True)
    title=label(w,'Bike OS Connect',19,fg,True)
    phone=label(w,'',10,muted)
    card=tk.Frame(w,bg=panel,pady=12);card.pack(fill='x',padx=18,pady=12)
    status=label(card,'',15,lime,True)
    last=label(card,'',11);due=label(card,'',11)
    msg=label(w,'',10,muted)
    def act(*a):
        r=ctl(*a)
        if r.returncode:messagebox.showerror('systemd',r.stderr)
        update()
    def button(txt,fn,c=panel):
        b=tk.Button(w,text=txt,command=fn,bg=c,fg=bg if c==lime else fg,font=('DejaVu Sans',11,'bold'),relief='flat',pady=10,width=36)
        b.pack(fill='x',padx=20,pady=4);return b
    run=button('Подписать и установить сейчас',lambda:act('start','--no-block','pedalsign-now.service'),lime)
    toggle=button('Таймер',lambda:None)
    label(w,'USB   •   24 ч   •   Проверка каждые 15 мин',9,muted)
    def update():
        s=read();t=s.get('last',0)
        on=ctl('is-active',TIMER).returncode==0
        busy=any(ctl('show',u,'-p','ActiveState','--value').stdout.strip() in ('activating','active') for u in ['pedalsign.service','pedalsign-now.service'])
        title.config(text=('Bike OS Connect' if s.get('app')=='com.bogdan0206.bikeosconnect' else s.get('app','Сначала выполни setup'))+'  '+s.get('version',''))
        phone.config(text='iPhone  •  …'+s.get('device','')[-6:])
        status.config(text='Установка…' if busy else 'Нужно вмешательство' if s.get('blocked') else 'Автоподпись включена' if on else 'Таймер выключен')
        last.config(text='Последний успех    '+stamp(t))
        due.config(text='Следующая попытка    '+(stamp(t+86400) if on and t and not s.get('blocked') else '—'))
        msg.config(text=s.get('message',''))
        run.config(state='disabled' if busy or not t or s.get('blocked') else 'normal')
        toggle.config(text='Остановить таймер' if on else 'Включить таймер',state='normal' if t else 'disabled',command=lambda:act('disable' if on else 'enable','--now',TIMER))
    def tick():update();w.after(5000,tick)
    tick();w.mainloop()
if __name__=='__main__':
    argv=sys.argv[1:];cmd=argv[0] if argv else 'gui'
    path=P(argv[1]).absolute() if len(argv)>1 else ROOT/'BikeOS-Connect-unsigned.ipa'
    init()
    if cmd=='setup':setup(path)
    elif cmd in ('tick','retry','now'):refresh(cmd!='tick')
    elif cmd=='gui':gui()
    elif cmd=='status':
        s=read();print(s.get('message','Нет настроек'),stamp(s.get('last')))
        print(ctl('list-timers','--all',TIMER).stdout)
    elif cmd=='stop':ctl('disable','--now',TIMER).check_returncode()
    else:raise SystemExit('pedalsign [setup [file.ipa] | retry | status | stop]')
