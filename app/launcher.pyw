from run_guard import spawn
from run_receipt import final_status
import os, re, tkinter as tk
from tkinter import ttk, messagebox
from project_paths import BASE, ROOT, PY, RUNNER, LOG
from personal import Profile
from supervisor import read, last_state, session_from_log, target
from recovery_info import heartbeat
from tkinter import simpledialog
import json

BG, BOX, FG, DIM, GOLD, TEAL = '#101820','#1b2934','#f1ede3','#b0c2cc','#f3c775','#69dbbd'
app = tk.Tk()
app.title('Apotheosis  ·  杀戮尖塔 AI')
app.configure(bg=BG)
app.resizable(False,False)
font='Microsoft YaHei UI'
app.option_add('*Font', (font,10))
app.option_add('*TCombobox*Listbox.font',(font,10))
style=ttk.Style()
style.theme_use('clam')
style.configure('TCombobox',padding=6,arrowsize=15)
style.map('TCombobox',fieldbackground=[('readonly','#304454')],foreground=[('readonly',FG)],
          selectbackground=[('readonly','#304454')],selectforeground=[('readonly',FG)])
def label(parent,text,size=10,color=FG,bold=False,**kw):
    return tk.Label(parent,text=text,bg=parent['bg'],fg=color,
                    font=(font,size,'bold' if bold else 'normal'),**kw)
def row(parent,bg=BG,**kw):
    w=tk.Frame(parent,bg=bg)
    w.pack(fill='x',**kw)
    return w
def button(parent,text,action,bg=BOX,fg=FG):
    return tk.Button(parent,text=text,command=action,relief='flat',bd=0,bg=bg,fg=fg,
                     activebackground='#97e7d1',activeforeground=BG,padx=13,pady=8,cursor='hand2')
body=tk.Frame(app,bg=BG)
body.pack(padx=28,pady=22)
head=row(body)
label(head,'APOTHEOSIS',19,GOLD,True).pack(side='left')
label(head,'杀戮尖塔  /  铁甲战士',11,DIM).pack(side='right')
mode=tk.IntVar(value=1)
steam=tk.BooleanVar()
award=tk.BooleanVar()
seed=tk.StringVar()
bar=row(body,pady=(16,12))
tabs=[]
def select(i):
    mode.set(i)
    for j,b in enumerate(tabs):
        b.config(bg=TEAL if i==j else BOX,fg=BG if i==j else FG)
for i,title in enumerate(['自动游玩   ·   AI 操作','辅助决策   ·   玩家操作']):
    b=button(bar,title,lambda i=i:select(i))
    b.pack(side='left',expand=True,fill='x',padx=(0,4) if i==0 else (4,0))
    tabs.append(b)
select(1)
panel=row(body,BOX)
fields=tk.Frame(panel,bg=BOX)
fields.pack(padx=14,pady=10)
def field(i,title,values):
    r,c=divmod(i,3)
    label(fields,title,9,DIM).grid(row=r*2,column=c,sticky='w',padx=7,pady=(4,3))
    if values:
        w=ttk.Combobox(fields,state='readonly',values=values,width=15)
        w.current(0)
    else:
        w=tk.Entry(fields,textvariable=seed,width=15,bg='#304454',fg=FG,insertbackground=FG,relief='flat')
    w.grid(row=r*2+1,column=c,sticky='nsew',padx=7,pady=(0,8))
    return w
asc=field(0,'进阶等级',list(range(20,-1,-1)))
window=field(1,'窗口分辨率',['1024x576','1280x720','1536x864','1600x900','1920x1080','2560x1440','3840x2160'])
window.current(1)
pace=field(2,'操作间隔',['0 秒','0.5 秒','1 秒','2 秒','3 秒'])
lang=field(3,'游戏语言',['简体中文','English'])
entry=field(4,'种子（留空随机）',None)
profile=field(5,'运行环境',['独立模式','Steam 沙盒模式','Steam 个人进度模式'])
sl=field(6,'主动 SL 策略',['禁止主动 SL','战斗 SL','全局 SL'])
limit=field(7,'每局主动读档上限',['2','1','3','4','5'])
def request_reload():
    folder=app.session
    out=app.out
    cfg=read(folder/'policy.json',{})
    current=last_state(out/'messages.ndjson').get('floor',0)
    entries=read(out/'saves/index.json',[])
    floor=current
    if cfg.get('policy')=='global':
        options=sorted(set(e['floor'] for e in entries if e['kind']=='enter' and 0<e['floor']<=current))
        if not options: return messagebox.showinfo('读档','暂无可选楼层')
        floor=simpledialog.askinteger('全局 SL','选择楼层入口 '+', '.join(map(str,options)),minvalue=1,maxvalue=current)
        if floor is None: return
    if not target(entries,current,cfg.get('policy'),floor):
        return messagebox.showinfo('读档','当前没有符合策略的存档。')
    if messagebox.askyesno('主动 SL',f'将关闭本次游戏窗口，用第 {floor} 层入口重新启动，是否继续？'):
        tmp=folder/'request.tmp'
        tmp.write_text(json.dumps(dict(run=out.name,floor=floor)),'utf8')
        tmp.replace(folder/'request.json')
reload_button=button(fields,'主动读档',request_reload,GOLD,BG)
reload_button.grid(row=5,column=2,sticky='nsew',padx=7,pady=(0,8))
reload_button.config(state='disabled')
opts=row(body,BOX,pady=(10,0))
choices=row(opts,BOX)
finish=ttk.Combobox(choices,state='readonly',width=16,values=['结算后等 30 秒','结算后等 60 秒','手动关闭游戏','结算后自动关闭'])
finish.current(0)
finish.pack(side='right',padx=(0,12),pady=(9,0))
check=tk.Checkbutton(choices,text='允许本局触发 Steam 成就（实验性）',variable=award,
    bg=BOX,fg=GOLD,activebackground=BOX,activeforeground=GOLD,disabledforeground='#8496a2',selectcolor=BG)
check.pack(anchor='w',padx=16,pady=(11,0))
hint=label(opts,'',9,DIM,anchor='w',justify='left',wraplength=490)
hint.pack(fill='x',padx=20,pady=(3,13))
def sync(*_,refresh=False):
    env=profile.current()
    steam.set(env!=0)
    if refresh or not hasattr(app,'cap'):
        app.cap=20
        app.info=['不连接 Steam，使用隔离存档。','记录 Steam 时长，使用隔离存档，不触发成就。',''][env]
        if env==2:
            try:
                p=Profile()
                app.slot=p.slot
                app.cap=p.limit
                app.info=f'存档槽 {p.slot+1}  ·  铁甲战士最高进阶 {p.limit}  ·  第四幕'+('已开放' if p.heart else '未开放')
            except (OSError,ValueError,KeyError,TypeError):
                app.cap=-1
                app.info='无法读取个人存档，请先从 Steam 原版游戏初始化存档。'
        asc.configure(values=list(range(app.cap,-1,-1)),state='readonly' if app.cap>0 else 'disabled')
        asc.set(str(app.cap) if app.cap>=0 else '不可用')
    running='proc' in globals() and proc is not None and proc.poll() is None
    limit.config(state='readonly' if sl.current() and not running else 'disabled')
    valid=env==2 and app.cap>=0 and not seed.get().strip() and not sl.current()
    if not valid: award.set(False)
    check.config(state='normal' if valid else 'disabled')
    note=''
    if env==2 and app.cap>=0:
        note='\n随机新局结算后同步进度，保留原版未完成局。' if valid else '\n练习局，不同步进度或成就。'
    if sl.current(): note+=' AI 阵亡时重试，玩家可手动读档。'
    hint.config(text=app.info+note)
    if 'go' in globals() and (proc is None or proc.poll() is not None):
        go.config(state='normal' if app.cap>=0 else 'disabled')
seed.trace_add('write',sync)
sl.bind('<<ComboboxSelected>>',sync)
profile.bind('<<ComboboxSelected>>',lambda _:sync(refresh=True))
sync()
state=label(body,'●  就绪',10,TEAL,anchor='w',wraplength=525,justify='left')
state.pack(fill='x',pady=(14,8))
proc=None
logs=ROOT/'runs/bridge'
def poll():
    code=proc.poll()
    text=LOG.read_text('utf8',errors='replace') if LOG.exists() else ''
    matches=re.findall(r'\[launch\] ((?:desktop|practice)_\d+):',text)
    app.session = session_from_log(ROOT, text)
    stops=re.findall(r"\[stopped\] \{'reason': '([^']+)'",text)
    issues=re.findall(r"\[diagnosis\] \{'floor': (\d+), 'label': '([^']+)'",text)
    issue=('第 '+issues[-1][0]+' 层 · '+issues[-1][1]) if issues else ''
    if code is not None:
        finish.config(state='readonly')
        reload_button.config(state='disabled')
        sl.config(state='readonly')
        limit.config(state='readonly' if sl.current() else 'disabled')
        go.config(state='normal',text='启动游戏')
        state.config(text='●  本局已结束' if code==0 else '游戏已关闭或启动失败，请查看启动日志',fg=DIM if code==0 else GOLD)
        if '[personal]' in text:
            state.config(text=text.split('[personal]')[-1].strip().split(' [')[0][:58])
        if '[stopped]' in text:
            state.config(text=issue+'  '+(stops[-1] if stops else '自动恢复已停止')+'，请查看异常报告',fg=GOLD)
        finished=final_status(text)
        if finished:
            state.config(text=finished[0],fg=GOLD if finished[1] else DIM)
        if profile.current()==2: sync(refresh=True)
        return
    if matches and app.session:
        d=logs/matches[-1]
        if getattr(app,'out',None)!=d: app.connected=False
        app.out=d
        cfg=read(app.session/'policy.json',{})
        reload_button.config(state='normal' if cfg.get('policy','off')!='off' and cfg.get('remaining',0)>0 else 'disabled')
        g=d/'game.log'
        content=g.read_text('utf8',errors='replace')[-500000:] if g.exists() else ''
        if 'Steam API initialized successfully' in content: app.connected=True
        status='独立练习' if d.name.startswith('practice_') else '独立模式'
        if app.online:
            status='Steam 已连接' if app.connected else ('Steam 连接失败' if 'Steam API failed' in content else '正在连接 Steam')
        count=d/'steps.ndjson'
        n=len(count.read_bytes().splitlines()) if count.exists() else 0
        fixes=text.count('[recovery]')
        retries=text.count('[active_sl]')
        warning=heartbeat(d)
        if (d/'settling').exists():
            reload_button.config(state='disabled')
            notice='请手动关闭游戏窗口' if finish.current()==2 else '等待游戏窗口关闭'
            state.config(text='●  已结算，'+notice+'。关闭后完成进度处理，请勿另开新局。',fg=GOLD)
            app.after(1500,poll)
            return
        if text.rfind('[recovery]')>text.rfind('[launch]'):
            warning='正在校验并恢复同层存档，请勿重复启动'
            reload_button.config(state='disabled')
        detail=warning or ('最近异常：'+issue if issue else '')
        state.config(text=f'●  {status}    /    {n} 步    /    异常读档 {fixes}    /    主动 SL {retries}'
                     + ('\n'+detail if detail else ''),fg=GOLD if warning else TEAL)
    app.after(1500,poll)
def start():
    s=seed.get().strip().upper()
    if s and not re.fullmatch('[0-9A-NP-Z]{1,13}',s):
        return messagebox.showwarning('检查种子','请输入最多 13 位游戏种子，字母 O 请用数字 0 代替。')
    if profile.current()==2:
        try:
            current=Profile()
            if current.limit!=app.cap or current.slot!=app.slot or not 0<=int(asc.get())<=current.limit:
                sync(refresh=True)
                return messagebox.showinfo('进度已刷新','请核对个人存档和进阶后重新启动。')
        except (OSError,ValueError,KeyError,TypeError):
            sync(refresh=True)
            return
    if award.get() and not messagebox.askyesno('确认本局成就','本局将放宽模组限制。AI 操作也可能永久解锁当前 Steam 账号成就。是否继续？'):
        return
    args=[PY,'-X','utf8','-u',RUNNER,'--name','desktop','--ascension',asc.get(),
          '--window',window.get(),'--delay',pace.get().split()[0]]
    if mode.get(): args+=['--advise']
    if s: args+=['--seed',s]
    if lang.current(): args+=['--english']
    if profile.current()==2: args+=['--personal','--slot',str(app.slot)]
    elif steam.get(): args+=['--steam']
    if award.get(): args+=['--achievements']
    args+=['--sl',('off','battle','global')[sl.current()],'--sl-limit',limit.get()]
    launch_args(args)

def launch_practice(token,mode):
    from practice import command
    try:
        launch_args(command(token,mode,window.get()),True)
    except (ValueError,OSError) as exc:
        messagebox.showwarning('无法练习',str(exc))
app.launch_practice=launch_practice

def launch_args(args,drill=False):
    global proc
    try:
        proc=spawn(args,BASE,LOG,'0' if drill else ('30','60','manual','0')[finish.current()])
    except OSError as exc:
        return messagebox.showerror('启动失败',str(exc))
    app.online=not drill and steam.get()
    finish.config(state='disabled')
    app.session=None
    sl.config(state='disabled')
    limit.config(state='disabled')
    app.connected=False
    award.set(False)
    go.config(state='disabled',text='游戏运行中')
    state.config(text='●  正在检查环境并加载模组…',fg=TEAL)
    app.after(1000,poll)
actions=row(body)
def open_log():
    if LOG.exists(): os.startfile(LOG)
    else: messagebox.showinfo('启动日志','首次启动游戏后会生成日志。')
button(actions,'启动日志',open_log).pack(side='left')
from legacy_history import show_history
button(actions,'战绩统计',lambda:show_history(app,BASE)).pack(side='left',padx=8)
def backups():
    folder=BASE/'个人进度'
    folder.mkdir(exist_ok=True)
    os.startfile(folder)
button(actions,'进度备份',backups).pack(side='left',padx=(0,8))
def open_report():
    folder=getattr(app,'session',None)
    if not folder:
        files=[p for p in (ROOT/'runs/sessions').glob('*/异常报告.txt') if (p.parent/'run.txt').exists()]
        if files:
            folder=max(files,key=lambda p:p.stat().st_mtime).parent
    if folder and (folder/'异常报告.txt').is_file():
        os.startfile(folder/'异常报告.txt')
    else:
        messagebox.showinfo('异常报告','暂无恢复报告。若游戏长时间没有响应，请先查看启动日志。')
button(actions,'异常报告',open_report).pack(side='left',padx=(0,8))
go=button(actions,'启动游戏',start,GOLD,BG)
go.pack(side='right',fill='x',expand=True)
label(body,'P  切换控制权    F  AI 提示    L  近期记录    C  牌组    [  ]  调速',9,DIM).pack(pady=(15,0))
def watch_profile():
    if profile.current()==2 and (proc is None or proc.poll() is not None):
        try:
            p=Profile()
            if app.cap!=p.limit or p.slot!=app.slot:
                award.set(False)
                sync(refresh=True)
        except (OSError,ValueError,KeyError,TypeError):
            sync(refresh=True)
    app.after(2500,watch_profile)
app.after(2500,watch_profile)
app.mainloop()
