"""Tk-only history and floor views, excluded from the GPUI package."""
import os
from collections import Counter

import decision_stats as ds
from battle_history import (FILTERS, TYPES, WIN, audit, career as career_data, category,
                            load, records, select, snapshot, summary, toggle_favorite)
from floor_review import card_key, changes, index_run, inventory, match_choices

COLORS={'新增':'#64e2ad','移除':'#ff8994','升级':'#ffcf72','转化':'#c4a2ff'}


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
    from practice import Notebook
    book=Notebook(base)
    def open_book(record=None, floor=None, step=None):
        show_book(w,book,lambda:records(base),app.launch_practice,record,floor,step)
    w.open_book=open_book
    button(header,'练习与错题本',open_book)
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
    for choices,width in zip(FILTERS, (15,12,9,10,10)):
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
    decisions = ds.Review()
    def picture(key):
        return art.photo(art.icon_path(key), 32, 32)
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
        try:
            new=toggle_favorite(pins, r['key'])
        except (ValueError, OSError) as e:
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
            lambda j:highlight(j) if current[0] is r else None,picture,decisions)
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
        summary_counts=decisions.summary(r['folder'])
        drill=txt(body,20,100,'选层练习    ›',teal,11,True)
        body.tag_bind(drill,'<Button-1>',lambda e:open_book(r))
        y=142
        if summary_counts['total']:
            link=txt(body,20,y,f"决策复盘   /   {summary_counts['total']} 步    ·    值得回看 {summary_counts['focus']} 步    ›",gold,11,True)
            body.tag_bind(link,'<Button-1>',lambda e:show_decisions(w,decisions.load(r['folder']),open_book,r))
            y+=42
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
        for line in audit(r, decisions.summary(r['folder'])):
            y+=28
            txt(body,20,y,line,teal)
        finish(body,y+50)
    def career(width):
        c = career_data(visible, view, decisions)
        if not c:
            txt(body,24,24,'当前筛选范围没有已结算对局。',dim)
            finish(body,0)
            return
        panel(body,0,0,width,90,'#163b43')
        for i,(k,key) in enumerate([('最高通关进阶','best'),('最高得分','score'),('累计楼层','floors'),('结算明细','coverage')]):
            v = c[key] if c[key] is not None else '—'
            x=24+i*(width-32)//4
            txt(body,x,12,k,dim)
            txt(body,x,40,str(v),teal,16,True)
        txt(body,24,110,'进阶战绩',gold,13,True)
        txt(body,160,114,'● 击杀心脏',teal,9)
        txt(body,260,114,'● 其他胜利',gold,9)
        txt(body,360,114,'● 阵亡','#f5898c',9)
        y=155
        for level,*values in c['levels']:
            counts=dict(zip((*WIN,'阵亡'),values))
            total=sum(values)
            txt(body,24,y,level,fg,11,True)
            x=90
            for key,col in zip((*WIN,'阵亡'),(teal,gold,'#f5898c')):
                length=(width-285)*counts[key]/total
                if length:
                    panel(body,x,y+5,length,12,col)
                x+=length
            txt(body,width-175,y,f"{total-counts['阵亡']} 胜  /  {total} 局    {1-counts['阵亡']/total:.0%}")
            y+=34
        txt(body,24,y+6,'玩家决策一致率      隐藏提示                  提示曾显示',gold,11,True)
        y+=43
        for name,hidden,shown in c['decisions']['stats']:
            for x,t in [(24,name),(172,hidden),(370,shown)]:
                txt(body,x,y,t,teal)
            y+=28
        txt(body,24,y,f"有记录 {c['decisions']['covered']} / {c['decisions']['games']} 局    ·    仅统计已知提示状态的玩家多选决策。",dim,9)
        y+=36
        if c['rooms']:
            txt(body,24,y+8,'爬塔足迹',gold,13,True)
            y+=54
            for i,(name,num) in enumerate(zip(['精英房','商店','营火休息','营火升级'],c['rooms'])):
                x=22+i*(width-36)//4
                panel(body,x,y,(width-36)//4-10,58,'#233949')
                txt(body,x+12,y+16,f'{name}    {num} 次',teal,11,True)
            y+=83
        games=c['games']
        if games:
            txt(body,24,y,f'牌组构成   /   {games} 局快照',gold,13,True)
            y+=46
            types=c['types']
            x=24
            for i,(key,title,col) in enumerate(TYPES):
                n=types[i]
                length=(width-48)*n/sum(types)
                if n:
                    panel(body,x,y,length,16,col)
                x+=length
                txt(body,24+i*(width-40)//4,y+26,f'{title}   {n} 张',col)
            y+=83
            for i,(key,title) in enumerate([('cards','常见非基础牌'),('relics','常见遗物')]):
                x=24+i*(width-36)//2
                txt(body,x,y,title+'   /   持有局数',gold,12,True)
                for j,item in enumerate(c[key]):
                    name,n,obj=item['name'],item['count'],item['obj']
                    yy=y+45+j*35
                    txt(body,x,yy,name)
                    if key=='cards':
                        hover.add(x,yy,128,27,lambda c=obj:art.card(c))
                    else:
                        hover.add(x,yy,128,27,lambda i=obj:art.relic(i,picture(i['id'])))
                    panel(body,x+132,yy+7,(width//2-225)*n/games,7,teal)
                    txt(body,x+width//2-78,yy,str(n)+' 局',dim)
            y+=270
        finish(body,y+24)
    def render():
        if page.get()=='个人生涯':
            left.pack_forget()
        elif not left.winfo_manager():
            left.pack(side='left',fill='y',padx=(0,12),before=body)
        visible[:] = select(data, [b.current() for b in boxes], favorites if page.get()=='我的收藏' else None)
        current[0]=visible[0] if visible else None
        for widget,value in zip(values,summary(visible)):
            widget.config(text=value)
        listing.yview_moveto(0)
        body.yview_moveto(0)
        draw()
    def refresh():
        nonlocal decisions
        decisions = ds.Review()
        trace.clear()
        cache.clear()
        data[:]=records(base)
        render()
    body.bind('<Configure>',lambda e:draw())
    w.hover=hover
    w.reload_data=refresh
    refresh()


def show_review(parent,record,metrics,index,number,art,select,picture,decisions):
    import tkinter as tk
    from history_art import Hover,ROOMS
    bg,box,fg,gold,teal,dim='#101820','#1c3040','#eef4f7','#f3c775','#69dbbd','#a8bfcd'
    win=tk.Toplevel(parent)
    win.title(f"逐层复盘   /   A{record['asc']}   ·   {record['seed']}")
    win.geometry(f"{min(850,win.winfo_screenwidth()-80)}x{min(710,win.winfo_screenheight()-120)}")
    win.configure(bg=bg)
    path=metrics['path_per_floor']
    start=0 if 0 in index or any(d['floor']==0 for d in metrics.get('card_choices',[])) else 1
    nav=tk.Frame(win,bg=bg,padx=12,pady=10)
    nav.pack(fill='x')
    floor=[number]
    def button(t,fn,side='left'):
        b=tk.Button(nav,text=t,command=fn,relief='flat',bg=box,fg=fg,padx=7,pady=6)
        b.pack(side=side,padx=4)
        return b
    prev=button('‹ 上一层',lambda:go(floor[0]-1))
    title=tk.Label(nav,bg=bg,fg=gold,font=('Microsoft YaHei UI',13,'bold'))
    title.pack(side='left',padx=12)
    nxt=button('下一层 ›',lambda:go(floor[0]+1))
    pick_floors=sorted({int(d['floor']) for d in metrics.get('card_choices',[]) if start<=d['floor']<=len(path)})
    after=button('下次选牌 ›',lambda:go(min(i for i in pick_floors if i>floor[0])),'right')
    before=button('‹ 上次选牌',lambda:go(max(i for i in pick_floors if i<floor[0])),'right')
    button('练习本层',lambda:parent.open_book(record,floor[0]),'right')
    button('本层决策',lambda:show_decisions(win,decisions.load(record['folder']),parent.open_book,record,floor[0]),'right')
    cv=tk.Canvas(win,highlightthickness=0,bg=bg)
    sb=tk.Scrollbar(win,command=cv.yview)
    sb.pack(side='right',fill='y')
    cv.configure(yscrollcommand=sb.set)
    cv.pack(fill='both',expand=True)
    cv.bind('<MouseWheel>',lambda e:cv.yview_scroll(-int(e.delta/120),'units'))
    tips=Hover(win,cv)
    win.hover=tips
    def text(x,y,s,color=fg,size=10,bold=False,**kw):
        return cv.create_text(x,y,text=s,fill=color,anchor='nw',
                              font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),**kw)
    def render(event=None):
        tips.reset()
        cv.delete('all')
        width=max(380,cv.winfo_width())
        n=floor[0]
        row=index.get(n,{})
        room=ROOMS.get(path[n-1],ROOMS['?'])[1] if path[n-1] else '结算'
        if not n:
            room='涅奥奖励'
        title.config(text=f'第 {n} 层  ·  {room}')
        for b,ok in [(prev,n>start),(nxt,n<len(path)),(before,any(i<n for i in pick_floors)),(after,any(i>n for i in pick_floors))]:
            b.config(state='normal' if ok else 'disabled')
        _,stats,detail,_=art.floor(metrics,n-1,room,None) if n else ('','','',None)
        lines=[v for v in detail.splitlines() if not v.startswith(('选牌  ','跳过选牌','歌唱碗'))]
        for e in metrics.get('event_choices',[]):
            if e['floor']==n:
                resources=[f'{label} {e[key]:g}' for key,label in [('gold_gain','获得金币'),('gold_loss','失去金币'),('damage_taken','失去生命'),('damage_healed','回复生命'),('max_hp_gain','增加最大生命'),('max_hp_loss','减少最大生命')] if e.get(key)]
                lines.append('   ·   '.join([str(e.get('player_choice',''))]+resources))
        for f,k in zip(metrics.get('items_purged_floors',[]),metrics.get('items_purged',[])):
            if f==n:
                lines.append('移除  '+art.cards.get(k.split('+')[0],{}).get('NAME',k))
        heading='   /   '.join(filter(None,[stats,'   ·   '.join(lines)]))
        y=16
        if heading:
            y=cv.bbox(text(22,y,heading,dim,10,width=width-48))[3]+16
        choices=match_choices(metrics,n,row)
        diff=changes(row['first'],row['last'],metrics,n) if row else []
        marked={}
        def caption(c):
            name=art.cards.get(c['id'],{}).get('NAME')
            if not name:
                return c.get('name',card_key(c))
            level=c.get('upgrades',0)
            return name+('' if not level else '+' if level==1 else f'+{level}')
        if row:
            count1,count2=len(row['first']['deck']),len(row['last']['deck'])
            text(20,y,f'本层牌组   {count1} → {count2} 张'+('' if diff else '    ·    无变化'),gold,11,True)
            y+=33
            grouped=Counter()
            samples={}
            for kind,src,dst in diff:
                for item in src+dst:
                    if item.get('uuid'):
                        marked[item['uuid']]=kind
                line='   →   '.join('、'.join(map(caption,side)) for side in (src,dst) if side)
                grouped[kind,line]+=1
                samples[kind,line]=(dst or src)[0]
            for (kind,line),count in grouped.items():
                color=COLORS[kind]
                text(22,y,kind,color,10,True)
                end=cv.bbox(text(86,y,line+(f'  ×{count}' if count>1 else ''),color,10,True,width=width-110))[3]
                if kind in ('新增','移除'):
                    tips.add(20,y,width-40,end-y,lambda c=samples[kind,line]:art.card(c))
                y=end+9
            y+=8
        def cards(items,y,offer=False,picked=None):
            def group(c):
                return card_key(c),marked.get(c.get('uuid'))
            counts=Counter(map(group,items))
            unique=items if offer else list({group(c):c for c in items}.values())
            cols=max(1,min(len(unique), (width-36)//(184 if offer else 176)))
            step=(width-36)//cols
            h=119 if offer else 48
            for j,c in enumerate(unique):
                key=c.get('key') or card_key(c)
                x=18+j%cols*step
                yy=y+j//cols*h
                chosen=key==picked
                accent=COLORS.get(marked.get(c.get('uuid'))) if not offer else None
                cv.create_rectangle(x,yy,x+step-7,yy+h-6,fill='#19443f' if chosen else box,
                                    outline=teal if chosen else accent or '#314858')
                name=art.cards.get(c['id'],{}).get('NAME',c.get('name',c['id'])).rstrip('+')
                if '+' in key:
                    name+='+'+('' if key.endswith('+1') else key.split('+')[-1])
                if not offer:
                    name=caption(c)
                if offer:
                    img=art.photo(art.portraits.get(''.join(t for t in c['id'].removesuffix('_R').lower() if t.isalnum())),min(step-12,260),54,'crop')
                    if img:
                        cv.create_image(x+(step-7)//2,yy+29,image=img)
                    text(x+10,yy+61,name,fg,11,True)
                    text(x+10,yy+86,'✓ 已选' if chosen else '未选',teal if chosen else dim,9)
                else:
                    if accent:
                        cv.create_rectangle(x,yy,x+4,yy+42,fill=accent,outline='')
                    img=art.portrait(c)
                    if img:
                        cv.create_image(x+2,yy+2,anchor='nw',image=img)
                    amount=counts[group(c)]
                    text(x+61,yy+(1 if accent else 10),name+(f' ×{amount}' if amount>1 else ''),accent or fg,9)
                    if accent:
                        text(x+61,yy+21,marked[c['uuid']],accent,8,True)
                tips.add(x,yy,step-7,h-6,lambda item=dict(c,name=name):art.card(item))
            return y+((len(unique)+cols-1)//cols)*h+10
        def deck(state,y,label):
            if not state:
                text(20,y,label+'缺失',dim)
                return y+38
            items=state['deck']
            text(20,y,f"{label}   /   {len(items)} 张",gold,11,True)
            text(20,y+28,f"生命 {state['current_hp']} / {state['max_hp']}     金币 {state['gold']}",dim,9)
            y+=58
            relics=state.get('relics')
            potions=state.get('potions')
            text(20,y,'遗物  '+(str(len(relics)) if relics is not None else '未记录'),gold,10,True)
            y+=27
            cols=max(1,(width-40)//42)
            for j,item in enumerate(relics or []):
                x=20+j%cols*42
                yy=y+j//cols*42
                icon=picture(item['id']) if picture else None
                cv.create_oval(x,yy,x+36,yy+36,fill=box,outline='#465663')
                if icon:
                    cv.create_image(x+18,yy+18,image=icon)
                else:
                    text(x+4,yy+8,item['name'][:2],fg,9)
                tips.add(x,yy,38,38,lambda r=item,img=icon:art.relic(r,img))
            y+=((len(relics or [])+cols-1)//cols)*42+5
            text(20,y,'药水',gold,10,True)
            used=sum(v['id']!='Potion Slot' for v in potions or [])
            text(82,y,f'{used} / {len(potions)}' if potions is not None else '未记录',dim,9)
            y+=28
            cols=max(1,(width-40)//150)
            for j,v in enumerate(potions or []):
                x=20+j%cols*150
                yy=y+j//cols*38
                empty=v['id']=='Potion Slot'
                cv.create_rectangle(x,yy,x+142,yy+31,fill=box,outline='#354551' if empty else '#477a86')
                text(x+9,yy+5,f"{j+1}   "+('空槽' if empty else v['name']),dim if empty else '#92dff4',9)
            y+=((len(potions or [])+cols-1)//cols)*38+10
            return cards(items,y)
        for i,(picked,options,state) in enumerate(choices,1):
            result={'SKIP':'跳过','Singing Bowl':'歌唱碗'}.get(picked,'选取卡牌')
            text(20,y,f'选牌  {i} / {len(choices)}    ·    {result}',teal,12,True)
            y=cards(options,y+34,True,picked)
            if state:
                y=deck(state,y,'选牌前牌组')
            elif picked=='SKIP' and row.get('reward'):
                y=deck(row['reward'],y,'本层奖励页快照')
            else:
                y=deck(None,y,'选牌前快照')
        if not choices:
            y=deck(row.get('first'),y,'本层最早快照')
        if row and (diff or inventory(row['first'])!=inventory(row['last'])):
            y=deck(row['last'],y,'本层最后快照')
        cv.configure(scrollregion=(0,0,width,y+20))
    def go(n):
        if start<=n<=len(path):
            floor[0]=n
            cv.yview_moveto(0)
            select(n-1)
            render()
    win.bind('<Left>',lambda e:go(floor[0]-1))
    win.bind('<Right>',lambda e:go(floor[0]+1))
    win.bind('<Escape>',lambda e:win.destroy())
    cv.bind('<Configure>',render)
    go(number)
    return win


def show_decisions(parent, rows, open_book, record, floor=None):
    import tkinter as tk
    from tkinter import ttk
    win = tk.Toplevel(parent)
    win.title('决策复盘   /   ' + ('整局' if floor is None else f'第 {floor} 层'))
    win.geometry('850x580')
    nav = ttk.Frame(win, padding=8)
    nav.pack(fill='x')
    focus = ttk.Combobox(nav, values=ds.FOCUS, state='readonly', width=12)
    focus.current(0)
    category = ttk.Combobox(nav, state='readonly', width=12)
    for box in (focus, category):
        box.pack(side='left', padx=4)
        box.bind('<<ComboboxSelected>>', lambda e: render(0))
    status = ttk.Label(nav)
    status.pack(side='left', padx=8)
    body = tk.Text(win, bg='#101820', fg='#f1ede3', wrap='word', padx=16, pady=10,
                   font=('Microsoft YaHei UI',10), spacing1=4)
    bar = ttk.Scrollbar(win, command=body.yview)
    body.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    body.pack(fill='both', expand=True)
    body.tag_configure('title', foreground='#f3c775', spacing1=12)
    body.tag_configure('value', foreground='#69dbbd')
    offset = 0

    def render(n):
        nonlocal offset
        d = ds.page(rows, floor, focus.current(), category.get(), n)
        offset = d['offset']
        category.configure(values=d['categories'])
        category.set(d['category'])
        status.configure(text=f"{d['matches']} / {d['total']} 步    第 {offset+1} / {d['last']+1} 页")
        body.configure(state='normal')
        body.delete('1.0','end')
        body.insert('end', '策略概率表示选择倾向。值得回看包括玩家分歧、推荐调整和前两项概率差不足 10 个百分点的不同名候选，自动操作每层精选一步。\n')
        if d['legacy']:
            body.insert('end','含旧日志。缺少状态的同名牌按原动作列出，候选可能不全。\n')
        if not d['items']:
            body.insert('end','没有符合条件的决策。')
        for r in d['items']:
            body.insert('end', f"#{r['index']}    {r['title']}    {r['reason']}\n", 'title')
            body.insert('end', f"{r['actor']}    {r['played']}      AI 首选    {r['top']}    ·    {r['source']}\n", 'value')
            if rows[r['index']-1]['floor'] is not None:
                tag='practice'+str(r['index'])
                body.insert('end','收藏或练习这一步  ›\n',tag)
                body.tag_configure(tag,foreground='#8ac5ff',underline=True)
                body.tag_bind(tag,'<Button-1>',lambda e,i=r['index']:open_book(record,rows[i-1]['floor'],ds.bookmark(rows,i)))
            for o in r['choices']:
                body.insert('end', f"    {o['prob']:>7}    {o['label']}     {o['inputs']}     {o['tags']}\n")
        body.configure(state='disabled')
        body.yview_moveto(0)

    for step, label in [(1,'下页 ›'),(-1,'‹ 上页')]:
        ttk.Button(nav,text=label,command=lambda i=step:render(offset+i)).pack(side='right')
    win.bind('<Escape>',lambda e:win.destroy())
    render(0)


def show_book(parent,book,load_records,start,record=None,floor=None,step=None):
    import tkinter as tk
    from tkinter import messagebox, ttk
    from tkinter.scrolledtext import ScrolledText
    from practice import MODES, TABS
    win=tk.Toplevel(parent)
    win.title('选择练习起点' if record else '练习与错题本')
    win.geometry(f'{min(1020,win.winfo_screenwidth()-60)}x{min(650,win.winfo_screenheight()-100)}')
    win.configure(bg='#101820',padx=14,pady=14)
    nav=ttk.Frame(win)
    nav.pack(fill='x',pady=(0,10))
    tab=ttk.Combobox(nav,state='readonly',values=TABS,width=8)
    tab.current(0)
    tab.pack(side='left')
    def refresh():
        nonlocal records
        book.cache.clear()
        records=[] if record else load_records()
        render()
    ttk.Button(nav,text='刷新',command=refresh).pack(side='left')
    ttk.Button(nav,text='返回',command=win.destroy).pack(side='right')
    pin=ttk.Button(nav,command=lambda:render(True))
    pin.pack(side='right')
    listing=tk.Listbox(win,width=40,bg='#1b2934',fg='#f1ede3',selectbackground='#18665e',
                       font=('Microsoft YaHei UI',10),exportselection=False)
    scroll=ttk.Scrollbar(win,command=listing.yview)
    listing.configure(yscrollcommand=scroll.set)
    listing.pack(side='left',fill='y')
    scroll.pack(side='left',fill='y')
    tools=ttk.Frame(win)
    tools.pack(fill='x',padx=(10,0))
    info=ScrolledText(win,bg='#1b2934',fg='#f1ede3',wrap='word',padx=12,pady=12,
                      font=('Microsoft YaHei UI',10),spacing3=5)
    info.pack(fill='both',expand=True,padx=(10,0))
    info.tag_configure('title',foreground='#f3c775',spacing1=10)
    buttons=[]
    for mode,label in MODES.items():
        btn=ttk.Button(tools,text=label,command=lambda m=mode:start(current['token'],m))
        btn.pack(side='left',expand=True,fill='x')
        buttons.append(btn)
    items=[]
    current=None
    records=[]

    def render(toggle=False):
        nonlocal current
        selected=listing.curselection()
        key=items[selected[0]]['id'] if selected else None
        try:
            d=book.query(records,record,floor,step,tab.current(),key,toggle)
        except (OSError,ValueError) as exc:
            return messagebox.showwarning('错题本',str(exc),parent=win)
        items[:]=d['items']
        current=d.get('current')
        listing.delete(0,'end')
        for i,row in enumerate(items):
            listing.insert('end', ('★ ' if row['pinned'] else '')+row['title'])
            if row==current:
                listing.selection_set(i)
                listing.see(i)
        pin.configure(text='取消收藏' if current and current['pinned'] else '加入错题本',
                      state='normal' if current else 'disabled')
        for b in buttons:
            b.configure(state='normal' if current and not d['problem'] else 'disabled')
        info.configure(state='normal')
        info.delete('1.0','end')
        def line(s,title=False):
            info.insert('end',s+'\n','title' if title else '')
        line('使用独立存档副本，不同步进度。练习结束后点「刷新」更新成绩。')
        if not current:
            line('暂无记录。可从历史战绩选择楼层，或在决策复盘中收藏具体操作。',True)
        else:
            line(current['title']+'    种子 '+str(current['seed']),True)
            line(f"起始生命 {d['hp'] if d['hp'] is not None else '—'}    目标  {d['goal']}")
            note=current['note']
            if note:
                line(f"{note['kind']}    {note['actor']}选了 {note['played']}    AI 首选 {note['top']}")
                line('从本层存档重打，无法直接跳到出牌瞬间。')
            line(d['problem'] or '按 F 开关提示，按 P 切换控制权。')
            if current['event'] and not d['problem']:
                line('部分事件需要先手动操作。AI 无法接管时，可改用隐藏提示练习。')
            for score in d['stats']:
                best=score['best'] if score['best'] is not None else '—'
                line(f"{score['title']}    完成 {score['wins']} / {score['n']} 次    最佳剩余生命 {best}",True)
            line('练习记录',True)
            for a in d['history']:
                line(f"{a['at']}    {a['mode']}    {a['result']}    生命 {a['hp'] if a['hp'] is not None else '—'}    {a['turns']} 回合    {a['steps']} 步")
            line('最近一次有效记录对比    同序号可能对应不同局面',True)
            if d['difference']:
                line(d['difference'],True)
            from itertools import zip_longest
            for left,right in zip_longest(*(d['latest'].get(k,{}).get('actions',[]) for k in ('player','ai')),fillvalue='—'):
                line(f'玩家  {left}       /       AI  {right}')
        info.configure(state='disabled')
    listing.bind('<<ListboxSelect>>',lambda e:render())
    tab.bind('<<ComboboxSelected>>',lambda e:render())
    win.bind('<Escape>',lambda e:win.destroy())
    refresh()
