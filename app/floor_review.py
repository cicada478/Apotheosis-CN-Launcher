"""Read only the finished run's actual resume chain. No live game connection."""
import json
from collections import Counter, defaultdict
from pathlib import Path


def card_key(c):
    n=c.get('upgrades',0)
    return c['id']+(f'+{n}' if n else '')


def chain(folder):
    seen=set()
    parts=[]
    while folder not in seen:
        seen.add(folder)
        try:
            resume=json.loads((folder/'job.json').read_bytes()).get('resume') or {}
        except (ValueError,OSError):
            resume={}
        parts.append((folder,resume))
        name=Path(resume.get('run') or '').name
        if not name or name in ('.','..'):
            break
        folder=folder.parent/name
    return reversed(parts)


def index_run(folder):
    floors=defaultdict(lambda:dict(offers=[]))
    for part,resume in chain(folder):
        cut=resume.get('floor')
        if cut:
            for floor in list(floors):
                if floor>=cut:
                    del floors[floor]
        try:
            f=(part/'messages.ndjson').open('rb')
        except OSError:
            continue
        with f:
            for line in f:
                if b'"game_state"' not in line:
                    continue
                try:
                    g=(json.loads(line).get('from_game') or {}).get('game_state') or {}
                except (ValueError,AttributeError):
                    continue
                n=g.get('floor')
                if n is None or not g.get('deck') or (cut and n<cut):
                    continue
                row=floors[n]
                state={k:g.get(k) for k in ('deck','gold','current_hp','max_hp','relics','potions')}
                row.setdefault('first',state)
                row['last']=state
                if g.get('screen_type')=='COMBAT_REWARD' and any(
                        v.get('reward_type')=='CARD' for v in (g.get('screen_state') or {}).get('rewards',[])):
                    row['reward']=state
                if g.get('screen_type')=='CARD_REWARD':
                    cards=(g.get('screen_state') or {}).get('cards') or []
                    if not cards:
                        continue
                    sig=tuple((c.get('uuid'),card_key(c)) for c in cards)
                    if not row['offers'] or sig!=row['offers'][-1]['sig']:
                        row['offers'].append(dict(sig=sig,cards=cards,state=state))
    return dict(floors)


def match_choices(m,n,row):
    pool=list(row.get('offers',[]))
    out=[]
    for d in m.get('card_choices',[]):
        if d['floor']!=n:
            continue
        picked=d['picked']
        keys=list(d.get('not_picked',[]))
        if picked not in ('SKIP','Singing Bowl'):
            keys.append(picked)
        exact=next((i for i,o in enumerate(pool) if Counter(map(card_key,o['cards']))==Counter(keys)),None)
        offer=pool.pop(exact) if exact is not None else {}
        out.append((picked,offer.get('cards') or [dict(id=k.split('+')[0],key=k) for k in keys],offer.get('state')))
    return out


COLORS={'新增':'#64e2ad','移除':'#ff8994','升级':'#ffcf72','转化':'#c4a2ff'}


def changes(first,last,metrics,n):
    # Stable card identities distinguish a real upgrade from buying a different copy.
    before=first['deck']
    after=last['deck']
    old={c.get('uuid'):c for c in before if c.get('uuid')}
    new={c.get('uuid'):c for c in after if c.get('uuid')}
    out=[]
    if len(old)==len(before) and len(new)==len(after) and old.keys() & new.keys():
        removed=[c for k,c in old.items() if k not in new]
        added=[c for k,c in new.items() if k not in old]
        for k,c in old.items():
            if k not in new:
                continue
            other=new[k]
            if c['id']!=other['id']:
                out.append(('转化',[c],[other]))
            elif c.get('upgrades',0)<other.get('upgrades',0):
                out.append(('升级',[c],[other]))
    else:
        # Older traces may not have UUIDs. Only report observable net differences.
        added=list(after)
        removed=[]
        for c in before:
            j=next((j for j,v in enumerate(added) if card_key(v)==card_key(c)),None)
            if j is None:
                removed.append(c)
            else:
                added.pop(j)
    def take(pool,keys):
        result=[]
        for key in keys:
            c=next((c for c in pool if card_key(c)==key),None)
            if c is None:
                continue
            pool.remove(c)
            result.append(c)
        return result
    for event in metrics.get('event_choices',[]):
        if event.get('floor')!=n or not event.get('cards_transformed'):
            continue
        src=take(removed,event['cards_transformed'])
        dst=take(added,event.get('cards_obtained') or []) if src else []
        if src and len(src)==len(dst):
            out.append(('转化',src,dst))
        else:
            removed.extend(src)
            added.extend(dst)
    relics={r['id'] for r in last.get('relics') or []}-{r['id'] for r in first.get('relics') or []}
    if removed and len(removed)==len(added) and (
        relics.intersection({'Astrolabe','Pandora\'s Box'}) or
        (n==0 and 'TRANSFORM' in str(metrics.get('neow_bonus','')))):
        out.append(('转化',removed,added))
    else:
        out.extend(('移除',[c],[]) for c in removed)
        out.extend(('新增',[],[c]) for c in added)
    return out


def inventory(state):
    return tuple(tuple(v['id'] for v in state.get(key) or []) for key in ('relics','potions'))


def show_review(parent,record,metrics,index,number,art,select,picture=None):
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
        b=tk.Button(nav,text=t,command=fn,relief='flat',bg=box,fg=fg,padx=12,pady=6)
        b.pack(side=side,padx=4)
        return b
    prev=button('‹ 上一层',lambda:go(floor[0]-1))
    title=tk.Label(nav,bg=bg,fg=gold,font=('Microsoft YaHei UI',13,'bold'))
    title.pack(side='left',padx=12)
    nxt=button('下一层 ›',lambda:go(floor[0]+1))
    pick_floors=sorted({int(d['floor']) for d in metrics.get('card_choices',[]) if start<=d['floor']<=len(path)})
    after=button('下次选牌 ›',lambda:go(min(i for i in pick_floors if i>floor[0])),'right')
    before=button('‹ 上次选牌',lambda:go(max(i for i in pick_floors if i<floor[0])),'right')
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
