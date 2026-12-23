"""Read local bridge history on demand, without loading full gameplay traces."""
import json
import re
import zipfile
from collections import Counter
from supervisor import last_state
import os
from datetime import datetime
from pathlib import Path

ENV = {'personal':'Steam 个人进度', 'steam':'Steam 沙盒', 'local':'独立模式'}
WIN = ('击杀心脏', '胜利')


def load(path):
    try:
        data = json.loads(path.read_bytes())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def initial_mode(folder, meta):
    auto = meta.get('auto')
    if auto is None:
        try:
            with (folder/'messages.ndjson').open('rb') as stream:
                for line in stream.readlines(65536):
                    game = (json.loads(line).get('from_game') or {}).get('game_state') or {}
                    auto = (game.get('selfsts') or {}).get('autoplay')
                    if auto is not None:
                        break
        except (OSError, ValueError, AttributeError):
            pass
    return '未知' if auto is None else '自动游玩' if auto else '辅助决策'


def records(base):
    runs = base/'Apotheosis/runs'
    bridge = runs/'bridge'
    personal = {}
    for f in (base/'个人进度').rglob('*.out'):
        try:
            personal[Path(f.read_text('utf8').strip()).name] = f.relative_to(base/'个人进度').parts[0]
        except (OSError, UnicodeError):
            continue
    sessions = {}
    for path in (runs/'sessions').glob('*/events.ndjson'):
        try:
            lines = path.read_text('utf8', errors='replace').splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict) and e.get('event') == 'segment':
                sessions[e.get('run')] = (path.parent.name, e)
    jobs = {}
    for path in bridge.glob('*/job.json'):
        j = load(path)
        if j.get('seed') and path.parent.name.rsplit('_',1)[-1].isdigit():
            jobs[path.parent.name] = j
    def stamp(name):
        return int(name.rsplit('_',1)[1])
    groups = {}
    for name, job in jobs.items():
        root = name
        seen = set()
        while root not in seen:
            seen.add(root)
            parent = Path((jobs[root].get('resume') or {}).get('run') or '').name
            if parent not in jobs or jobs[parent]['seed'] != job['seed']:
                break
            root = parent
        groups.setdefault(root, []).append(name)
    rows = []
    for root, names in groups.items():
        names.sort(key=stamp)
        last = bridge/names[-1]
        job = jobs[root]
        meta = load(bridge/root/'history.json')
        results = [load(bridge/name/'result.json') for name in names]
        result = results[-1]
        advice = [r['advisor'] for r in results if isinstance(r.get('advisor'),dict)]
        env = ENV.get(meta.get('environment'), '未知')
        profile = next((personal[n] for n in reversed(names) if n in personal), None)
        if profile:
            env = ENV['personal']
        outcome = result.get('outcome')
        status = '未结算'
        if outcome == 'VICTORY' and result.get('ok'):
            status = WIN[0] if result.get('heart_killed') else WIN[1]
        elif outcome == 'DEATH':
            status = '阵亡'
        counts = {}
        practice = meta.get('custom_seed', False)
        for name in names:
            sid, event = sessions.get(name, ('', {}))
            sid = sid or load(bridge/name/'history.json').get('session')
            if not sid:
                continue
            cfg = load(runs/'sessions'/sid/'policy.json')
            practice |= cfg.get('policy','off') != 'off'
            counts[sid] = (event.get('recovery_loads',0), event.get('active_loads',0))
        active = sum(a for _,a in counts.values())
        if practice or active:
            kind = '练习'
        elif 'custom_seed' in meta:
            kind = '随机'
        else:
            kind = '旧记录'
        from decision_stats import lines
        stats=Counter()
        for name in names:
            stats.update(load(bridge/name/'decision_stats.json'))
        human=sum(a.get('human_decisions',0) for a in advice)
        agreed=sum(a.get('agreed',0) for a in advice)
        audit=lines(load(last/'receipt.json'),stats,dict(human=human,agreed=agreed) if human else None)
        if not (last/'receipt.json').exists() and env==ENV['personal'] and status!='未结算':
            audit.append('未记录个人进度同步结果')
        rows.append(dict(key=root,audit=audit, profile=profile, seed_long=job.get('seed_long'), time=datetime.fromtimestamp(stamp(root)).strftime('%Y-%m-%d %H:%M'),
                         asc=job.get('ascension'), seed=job['seed'], env=env, kind=kind,
                         mode=initial_mode(bridge/root, meta), status=status,
                         floor=result.get('floor'), hp=result.get('hp'), folder=last,
                         human=human,agreed=agreed,
                         parts=len(names), active=active, recover=sum(r for r,_ in counts.values())))
    return sorted(rows,key=lambda r:stamp(r['key']),reverse=True)


def summary(rows):
    done = [r for r in rows if r['status'] != '未结算']
    wins = sum(r['status'] in WIN for r in done)
    hearts = sum(r['status'] == WIN[0] for r in done)
    floors = [r['floor'] for r in done if isinstance(r['floor'], int)]
    rate = f'{wins/len(done):.1%}' if done else '—'
    avg = f'{sum(floors)/len(floors):.1f}' if floors else '—'
    return [f'{len(done)} 局', f'{wins} 胜  {len(done)-wins} 负', rate, f'{hearts} 次', avg]


def show_history(app, base):
    import tkinter as tk
    from tkinter import ttk, messagebox
    old = getattr(app,'history_window',None)
    if old and old.winfo_exists():
        old.deiconify()
        old.lift()
        old.reload_data()
        return
    bg, box, fg, teal, gold, dim = '#101820','#1b2934','#f1ede3','#69dbbd','#f3c775','#a9bdca'
    w = app.history_window = tk.Toplevel(app)
    w.title('Apotheosis · 战绩统计')
    w.minsize(min(960,w.winfo_screenwidth()-60),min(580,w.winfo_screenheight()-100))
    w.configure(bg=bg, padx=20, pady=16)
    w.geometry(f'{min(1160,w.winfo_screenwidth()-60)}x{min(780,w.winfo_screenheight()-100)}')
    def bar():
        f=tk.Frame(w,bg=bg)
        f.pack(fill='x',pady=5)
        return f
    def label(parent, text, color=fg, size=10):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=color,font=('Microsoft YaHei UI',size))
    def button(parent,title,command):
        b=tk.Button(parent,text=title,command=command,bg=box,fg=fg,relief='flat',padx=12,pady=5,cursor='hand2')
        b.pack(side='right',padx=4)
        return b
    from history_art import Art, Hover, ROOMS
    art=Art(base,w)
    header=bar()
    crest=art.photo('images/ui/charSelect/ironcladButton.png',64,64)
    if crest:
        tk.Label(header,image=crest,bg=bg).pack(side='left')
    label(header,'APOTHEOSIS   /   铁甲战士',gold,15).pack(side='left',padx=(0,24))
    page=tk.StringVar(value='历史战绩')
    for name in ('历史战绩','个人生涯','我的收藏'):
        tk.Radiobutton(header,text=name,variable=page,value=name,indicatoron=False,selectcolor="#18665e",
                       bg=box,fg='#d4e4ec',activebackground=gold,activeforeground=bg,
                       relief='flat',padx=14,pady=6,command=lambda:render()).pack(side='left',padx=2)
    button(header,'刷新',lambda:refresh())
    def open_folder(path):
        try:
            os.startfile(path)
        except OSError:
            messagebox.showinfo('记录目录','未找到对局目录。',parent=w)
    button(header,'原始记录',lambda:open_folder(base/'Apotheosis/runs/bridge'))
    cards=bar()
    values=[]
    for title in ('已结算','胜负','胜率','击杀心脏','平均楼层'):
        cell=tk.Frame(cards,bg=box,pady=7)
        cell.pack(side='left',fill='both',expand=True,padx=3)
        label(cell,title,dim,9).pack()
        value=label(cell,'—',teal,15)
        value.pack()
        values.append(value)
    filters=bar()
    boxes=[]
    for choices,width in [(['全部环境',*ENV.values(),'未知'],15),(['全部开局模式','自动游玩','辅助决策','未知'],12),
                          (['全部进阶']+[f'A{i}' for i in range(21)],9),
                          (['全部类型','随机','练习','旧记录'],10),
                          (['已结算','所有记录','击杀心脏','胜利','阵亡','未结算'],10)]:
        boxctl=ttk.Combobox(filters,values=choices,width=width,state='readonly')
        boxctl.current(0)
        boxctl.pack(side='left',padx=3)
        boxctl.bind('<<ComboboxSelected>>',lambda e:render())
        boxes.append(boxctl)
    foot=bar()
    foot.pack(side='bottom')
    label(foot,'悬停楼层、卡牌或遗物查看详情   ·   双击左侧打开日志   ·   按开局模式统计，默认含练习局，未结算不计胜率。',dim,9).pack(anchor='w')
    frame=tk.Frame(w,bg=bg)
    frame.pack(fill='both',expand=True,pady=6)
    left=tk.Frame(frame,bg=bg)
    left.pack(side='left',fill='y',padx=(0,12))
    listing=tk.Canvas(left,width=322,bg=bg,highlightthickness=0)
    body=tk.Canvas(frame,bg=box,highlightthickness=0)
    for cv in (listing,body):
        sb=ttk.Scrollbar(cv.master,command=cv.yview)
        sb.pack(side='right',fill='y')
        cv.configure(yscrollcommand=sb.set)
        cv.pack(fill='both',expand=True)
        cv.bind('<MouseWheel>',lambda e,c=cv:c.yview_scroll(-int(e.delta/120),'units'))
    hover=Hover(w,body)
    data=[]
    visible=[]
    current=[None]
    cache={}
    pins=base/'战绩收藏.json'
    favorites=set(load(pins))
    icons={}
    def picture(key):
        if key not in icons:
            icons[key]=relic_icon(base,w,key)
        return icons[key]
    def txt(c,x,y,t,color=fg,size=10,bold=False,**kw):
        return c.create_text(x,y,text=t,anchor='nw',fill=color,
            font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),**kw)
    def panel(c,x,y,width,height,color):
        c.create_rectangle(x,y,x+width,y+height,fill=color,outline='')
    def finish(c,y):
        c.configure(scrollregion=(0,0,c.winfo_width(),max(y,c.winfo_height())))
    def view(r):
        if r['key'] not in cache:
            cache[r['key']]=snapshot(base,r)
        return cache[r['key']]
    def toggle(r):
        new=favorites.symmetric_difference({r['key']})
        try:
            tmp=pins.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict.fromkeys(new,True)),'utf8')
            tmp.replace(pins)
        except OSError as e:
            return messagebox.showerror('收藏失败',str(e),parent=w)
        favorites.clear()
        favorites.update(new)
        if page.get()=='我的收藏':
            render()
        else:
            draw()
    def choose(event):
        i=int(listing.canvasy(event.y)//116)
        if 0<=i<len(visible):
            current[0]=visible[i]
            body.yview_moveto(0)
            draw()
    listing.bind('<Button-1>',choose)
    listing.bind('<Double-1>',lambda e:open_folder(current[0]['folder']) if current[0] else None)
    from floor_review import index_run, show_review
    nodes={}
    curve={}
    trace={}
    review=[None]
    def highlight(i):
        body.delete('linked')
        if i not in nodes:
            return
        x,y=nodes[i]
        if i==-1:
            body.create_rectangle(x-42,y,x+42,y+28,outline=gold,tags='linked')
            return
        body.create_rectangle(x-16,y,x+16,y+56,outline=gold,width=2,tags='linked')
        if i in curve:
            x,yy,top,hp=curve[i]
            body.create_line(x,top,x,top+90,fill=gold,dash=(3,3),tags='linked')
            body.create_oval(x-4,yy-4,x+4,yy+4,fill=gold,outline=bg,tags='linked')
            body.create_text(body.winfo_width()-24,top-25,text=f'第 {i+1} 层   ·   生命 {hp:g}',
                             anchor='e',fill=gold,tags='linked',font=('Microsoft YaHei UI',10))
    def hit(e):
        x,y=body.canvasx(e.x),body.canvasy(e.y)
        for i,(cx,cy) in nodes.items():
            if i==-1 and abs(x-cx)<=42 and cy<=y<=cy+28:
                return i
            if i>=0 and abs(x-cx)<=16 and cy<=y<=cy+56:
                return i
        if curve and curve[0][2]<=y<=curve[0][2]+90 and 50<=x<=body.winfo_width()-20:
            return min(curve,key=lambda i:abs(curve[i][0]-x))
    def review_floor(e):
        i=hit(e)
        if i not in nodes:
            return
        hover.hide()
        r=current[0]
        m=view(r)[1]
        if r['folder'] not in trace:
            trace.clear()
            trace[r['folder']]=index_run(r['folder'])
        if review[0] and review[0].winfo_exists():
            review[0].destroy()
        review[0]=show_review(w,r,m,trace[r['folder']],i+1,art,
            lambda j:highlight(j) if current[0] is r else None,picture)
        review[0].bind('<Destroy>',lambda ev:highlight(None) if ev.widget==review[0] else None,add='+')
    body.bind('<Motion>',lambda e:highlight(hit(e)),add='+')
    body.bind('<Leave>',lambda e:highlight(None),add='+')
    body.bind('<MouseWheel>',lambda e:highlight(None),add='+')
    body.bind('<Button-1>',review_floor,add='+')
    def route(m,y,width):
        path=m.get('path_per_floor',[])
        if not path:
            txt(body,20,y,'没有匹配的原版楼层记录',dim)
            return y+40
        txt(body,20,y,'爬塔路线',gold,12,True)
        txt(body,136,y+3,'悬停联动生命曲线   /   单击楼层复盘',dim,9)
        y+=38
        if any(d['floor']==0 for d in m.get('card_choices',[])):
            nodes[-1]=(width-70,y-42)
            txt(body,width-106,y-40,'涅奥奖励 ›',teal,10,True)
        cols=max(5,(width-100)//35)
        for act,start in enumerate(range(0,len(path),17)):
            end=min(start+17,len(path))
            for first in range(start,end,cols):
                stop=min(first+cols,end)
                panel(body,14,y,width-28,58,'#152632' if act%2==0 else '#203442')
                txt(body,23,y+15,['一幕','二幕','三幕','终幕'][min(act,3)] if first==start else '  ↳',gold,10,True)
                step=(width-98)/min(cols,17)
                if stop-first>1:
                    body.create_line(82,y+19,82+(stop-first-1)*step,y+19,fill='#b59259',dash=(3,4))
                for j in range(first,stop):
                    x=82+(j-first)*step
                    nodes[j]=(x,y)
                    key,title=ROOMS.get(path[j],ROOMS['?'])
                    if path[j] is None and j==len(path)-1:
                        title='结算'
                    icon=art.photo('images/ui/runHistory/mapIcons/'+key+'.png',29,29)
                    body.create_oval(x-15,y+4,x+15,y+34,fill='#d6be90',outline='#997243')
                    if icon:
                        body.create_image(x,y+19,image=icon)
                    else:
                        txt(body,x-6,y+9,title[0],bg,9)
                    body.create_text(x,y+45,text=str(j+1),fill=fg,font=('Segoe UI',9))
                    hover.add(x-16,y,32,58,lambda n=j,t=title,img=icon:art.floor(m,n,t,img))
                y+=60
        return y+16

    def draw():
        nodes.clear()
        curve.clear()
        hover.reset()
        listing.delete('all')
        body.delete('all')
        width=max(400,body.winfo_width())
        if page.get()=='个人生涯':
            career(width)
            return
        for i,r in enumerate(visible):
            y=i*116
            color={'击杀心脏':teal,'胜利':gold,'阵亡':'#ff9795'}.get(r['status'],dim)
            panel(listing,0,y,322,108,'#294354' if r is current[0] else box)
            panel(listing,0,y,4,108,color)
            if r is current[0]:
                listing.create_rectangle(1,y+1,320,y+107,outline=color)
            txt(listing,16,y+10,f"进阶 {r['asc']}   ·   {r['status']}",color,12,True)
            txt(listing,198,y+12,('★  ' if r['key'] in favorites else '')+f"第 {r['floor'] or '—'} 层",gold)
            txt(listing,16,y+44,f"{r['env']}   /   {r['mode']}   /   {r['kind']}",fg,9)
            txt(listing,16,y+75,r['time'],dim,9)
            txt(listing,192,y+75,f"生命  {r['hp'] if r['hp'] is not None else '—'}",dim,9)
        finish(listing,len(visible)*116)
        r=current[0]
        if not r:
            txt(body,24,30,'没有符合条件的对局，试试切换筛选条件。',dim)
            finish(body,0)
            return
        g,m=view(r)
        tint='#412a35' if r['status']=='阵亡' else '#163b43'
        panel(body,0,0,width,96,tint)
        hero=art.photo('images/ui/charSelect/ironcladPortrait.jpg',width,96,'banner')
        if hero:
            body.create_image(0,0,image=hero,anchor='nw')
            panel(body,width-110,10,102,35,'#152532')
        body.create_line(0,95,width,95,fill='#ae8d58',width=2)
        txt(body,20,13,f"A{r['asc']}    {r['status']}    /    得分 {m.get('score','—')}",fg,15,True)
        star=txt(body,width-98,16,'★ 已收藏' if r['key'] in favorites else '☆ 收藏',gold,11)
        body.tag_bind(star,'<Button-1>',lambda e:toggle(r))
        txt(body,20,58,f"种子  {r['seed']}     ·     金币  {g.get('gold','—')}     ·     {r['parts']} 段记录",teal)
        y=112
        hp=m.get('current_hp_per_floor',[])
        if hp:
            cap=m.get('max_hp_per_floor',[])
            txt(body,20,y,'逐层生命',gold,12,True)
            txt(body,135,y+2,'● 剩余生命',teal,9)
            txt(body,238,y+2,'● 生命上限',dim,9)
            top=max(hp+cap+[1])
            y+=36
            for frac in (0,.5,1):
                yy=y+90*(1-frac)
                body.create_line(55,yy,width-24,yy,fill='#344857')
                txt(body,12,yy-9,str(round(top*frac)),dim,8)
            for j,v in enumerate(hp):
                curve[j]=(55+j*(width-80)/max(1,len(hp)-1),y+90-v*90/top,y,v)
            for series,color in [(cap,dim),(hp,teal)]:
                if len(series)>1:
                    body.create_line(*[(55+j*(width-80)/(len(series)-1),y+90-v*90/top)
                                       for j,v in enumerate(series)],fill=color,width=2)
            txt(body,50,y+96,'1 层',dim,8)
            txt(body,width-76,y+96,f'{len(hp)} 层',dim,8)
            y+=128
        y=route(m,y,width)
        relics=g.get('relics',[])
        deck=g.get('deck',[])
        if relics:
            txt(body,20,y,f"遗物   /   {len(relics)}",gold,12,True)
            y+=34
            cols=max(2,(width-32)//142)
            for i,item in enumerate(relics):
                x=16+i%cols*((width-32)//cols)
                yy=y+i//cols*40
                icon=picture(item['id'])
                hover.add(x,yy,138,38,lambda i=item,p=icon:art.relic(i,p))
                body.create_oval(x,yy,x+32,yy+32,fill='#10212b',outline='#4b5e66')
                if icon:
                    body.create_image(x+16,yy+16,image=icon)
                txt(body,x+35,yy+5,item['name'],fg,9)
            y+=40*((len(relics)+cols-1)//cols)+10
        if deck:
            txt(body,20,y,f"牌组   /   {len(deck)} 张",gold,12,True)
            y+=35
            for kind,title,color in TYPES:
                names=Counter(c['name'] for c in deck if category(c)==kind)
                if not names:
                    continue
                txt(body,20,y,title+'  '+str(sum(names.values())),color,10,True)
                y+=28
                cols=max(1,(width-36)//171)
                cw=(width-36)//cols
                for i,(name,count) in enumerate(names.items()):
                    c=next(v for v in deck if v['name']==name)
                    x=18+i%cols*cw
                    yy=y+i//cols*48
                    panel(body,x,yy,cw-5,42,'#11232f')
                    thumb=art.portrait(c)
                    if thumb:
                        body.create_image(x+2,yy+2,image=thumb,anchor='nw')
                    body.create_line(x,yy,x,yy+41,fill=color,width=2)
                    txt(body,x+61,yy+10,name+(f' ×{count}' if count>1 else ''),teal if '+' in name else fg,9)
                    hover.add(x,yy,cw-5,42,lambda card=c:art.card(card))
                y+=48*((len(names)+cols-1)//cols)+10
        if not deck:
            txt(body,20,y,'没有可用的牌组快照',dim)
            y+=35
        txt(body,20,y,f"异常读档 {r['recover']} 次    ·    主动 SL {r['active']} 次    ·    开局为{r['mode']}",dim,9)
        for line in r['audit']:
            y+=28
            txt(body,20,y,line,teal)
        finish(body,y+50)
    def career(width):
        done=[r for r in visible if r['status']!='未结算']
        if not done:
            txt(body,24,24,'当前筛选范围没有已结算对局。',dim)
            finish(body,0)
            return
        pairs=[view(r) for r in done]
        metrics=[m for g,m in pairs if m]
        games=[g for g,m in pairs if g.get('deck')]
        best=max((r['asc'] for r in done if r['status'] in WIN),default='—')
        score=max((m['score'] for m in metrics if 'score' in m),default='—')
        panel(body,0,0,width,90,'#163b43')
        for i,(k,v) in enumerate([('最高通关进阶',best),('最高得分',score),('累计楼层',sum(r['floor'] or 0 for r in done)),('结算明细',f'{len(metrics)} / {len(done)} 局')]):
            x=24+i*(width-32)//4
            txt(body,x,12,k,dim)
            txt(body,x,40,str(v),teal,16,True)
        txt(body,24,110,'进阶战绩',gold,13,True)
        txt(body,160,114,'● 击杀心脏',teal,9)
        txt(body,260,114,'● 其他胜利',gold,9)
        txt(body,360,114,'● 阵亡','#f5898c',9)
        y=155
        for level in sorted({r['asc'] for r in done},reverse=True):
            counts=Counter(r['status'] for r in done if r['asc']==level)
            total=sum(counts.values())
            txt(body,24,y,'A'+str(level),fg,11,True)
            x=90
            for key,col in zip((*WIN,'阵亡'),(teal,gold,'#f5898c')):
                length=(width-285)*counts[key]/total
                if length:
                    panel(body,x,y+5,length,12,col)
                x+=length
            txt(body,width-175,y,f"{total-counts['阵亡']} 胜  /  {total} 局    {1-counts['阵亡']/total:.0%}")
            y+=34
        if metrics:
            txt(body,24,y+8,'爬塔足迹',gold,13,True)
            y+=54
            paths=Counter(v for m in metrics for v in m.get('path_per_floor',[]))
            for i,(name,num) in enumerate([('精英房',paths['E']),('商店',paths['$']),('营火休息',sum(m.get('campfire_rested',0) for m in metrics)),('营火升级',sum(m.get('campfire_upgraded',0) for m in metrics))]):
                x=22+i*(width-36)//4
                panel(body,x,y,(width-36)//4-10,58,'#233949')
                txt(body,x+12,y+16,f'{name}    {num} 次',teal,11,True)
            y+=83
        if games:
            txt(body,24,y,f'牌组构成   /   {len(games)} 局快照',gold,13,True)
            y+=46
            types=Counter(category(c) for g in games for c in g['deck'])
            x=24
            for i,(key,title,col) in enumerate(TYPES):
                n=types[key]
                length=(width-48)*n/sum(types.values())
                if n:
                    panel(body,x,y,length,16,col)
                x+=length
                txt(body,24+i*(width-40)//4,y+26,f'{title}   {n} 张',col)
            y+=83
            for i,(key,title) in enumerate([('deck','常见非基础牌'),('relics','常见遗物')]):
                x=24+i*(width-36)//2
                txt(body,x,y,title+'   /   持有局数',gold,12,True)
                counts=Counter(n for g in games for n in sorted({v['name'].rstrip('+') for v in g.get(key,[]) if v.get('rarity')!='BASIC'}))
                for j,(name,n) in enumerate(counts.most_common(6)):
                    yy=y+45+j*35
                    txt(body,x,yy,name)
                    obj=next(v for g in games for v in g.get(key,[]) if v['name'].rstrip('+')==name)
                    if key=='deck':
                        hover.add(x,yy,128,27,lambda c=obj:art.card(c))
                    else:
                        hover.add(x,yy,128,27,lambda i=obj:art.relic(i,picture(i['id'])))
                    panel(body,x+132,yy+7,(width//2-225)*n/len(games),7,teal)
                    txt(body,x+width//2-78,yy,str(n)+' 局',dim)
            y+=270
        finish(body,y+24)
    def render():
        if page.get()=='个人生涯':
            left.pack_forget()
        elif not left.winfo_manager():
            left.pack(side='left',fill='y',padx=(0,12),before=body)
        visible.clear()
        for r in data:
            if page.get()=='我的收藏' and r['key'] not in favorites:
                continue
            if any(b.current() and b.get()!=v for b,v in zip(boxes,[r['env'],r['mode'],f"A{r['asc']}",r['kind']])):
                continue
            status=boxes[-1].get()
            if status=='已结算' and r['status']=='未结算':
                continue
            if status not in ('已结算','所有记录',r['status']):
                continue
            visible.append(r)
        current[0]=visible[0] if visible else None
        for widget,value in zip(values,summary(visible)):
            widget.config(text=value)
        listing.yview_moveto(0)
        body.yview_moveto(0)
        draw()
    def refresh():
        trace.clear()
        cache.clear()
        data[:]=records(base)
        render()
    body.bind('<Configure>',lambda e:draw())
    w.hover=hover
    w.reload_data=refresh
    refresh()


TYPES=[('ATTACK','攻击','#f5898c'),('SKILL','技能','#69dbbd'),('POWER','能力','#eaca83'),('OTHER','其他','#abb3ed')]


def category(c):
    return c.get('type') if c.get('type') in ('ATTACK','SKILL','POWER') else 'OTHER'


def snapshot(base,r):
    game=last_state(r['folder']/'messages.ndjson')
    metric={}
    source=None
    if r['profile']:
        source=base/'个人进度'/r['profile']
    elif r['env'] in (ENV['steam'],ENV['local']):
        source=base/'Apotheosis'/('bridge-steam' if r['env']==ENV['steam'] else 'bridge-game')/'runs'
    if source and r['status']!='未结算':
        for file in source.rglob('*.run'):
            m=load(file)
            if not r['profile'] and not (int(r['key'].rsplit('_',1)[1])-2 <= m.get('timestamp',0) <= (r['folder']/'result.json').stat().st_mtime+20):
                continue
            if (str(m.get('seed_played'))==str(r['seed_long']) and m.get('ascension_level')==r['asc']
                and m.get('floor_reached')==r['floor'] and m.get('timestamp',0)>metric.get('timestamp',0)):
                metric=m
    return game,metric


def relic_icon(base,w,key):
    import tkinter as tk
    def norm(s):
        return re.sub('[^a-z0-9]','',s.lower())
    try:
        if not hasattr(w,'relic_files'):
            with zipfile.ZipFile(base/'lib/desktop-1.0.jar') as z:
                files={norm(Path(n).stem):n for n in z.namelist() if re.fullmatch('images/relics/[^/]+[.]png',n)}
                for n in z.namelist():
                    if n.startswith('com/megacrit/cardcrawl/relics/') and n.endswith('.class'):
                        match=re.search(rb'([a-zA-Z0-9_]+)[.]png',z.read(n))
                        if match and norm(match[1].decode()) in files:
                            files[norm(Path(n).stem)]=files[norm(match[1].decode())]
                w.relic_files={k:z.read(v) for k,v in files.items()}
        k=norm({'White Beast Statue':'WhiteBeast','WingedGreaves':'WingBoots'}.get(key,key))
        raw=w.relic_files.get(k) or w.relic_files.get(k.removeprefix('the'))
        if raw:
            return tk.PhotoImage(master=w,data=raw).subsample(2)
    except (OSError,zipfile.BadZipFile,tk.TclError,KeyError):
        return None
