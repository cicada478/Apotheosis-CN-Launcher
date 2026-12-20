"""Read game history on a dedicated worker. GPUI owns all windows and input."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import zipfile

import battle_history as bh
from history_art import Art, ROOMS, norm
from floor_review import index_run, match_choices, changes, card_key, inventory

from project_paths import BASE
FILTERS = [['全部环境', *bh.ENV.values(), '未知'], ['全部开局模式', '自动游玩', '辅助决策', '未知'],
           ['全部进阶', *(f'A{i}' for i in range(21))], ['全部类型', '随机', '练习', '旧记录'],
           ['已结算', '所有记录', '击杀心脏', '胜利', '阵亡', '未结算']]


class Catalog(Art):
    """Reuse the original description rules, returning archive paths instead of Tk images."""
    def __init__(self, base):
        path = bh.load(base/'Apotheosis/game.json')['game_jar']
        with zipfile.ZipFile(path) as z:
            for k in ('cards','relics','events','monsters'):
                setattr(self, k, json.loads(z.read('localization/zhs/'+k+'.json')))
            self.portraits = {norm(Path(n).stem):n for n in z.namelist()
                              if re.match('images/1024Portraits/(red|colorless|curse)/.*png$', n)}
            self.icons = {norm(Path(n).stem):n for n in z.namelist()
                          if re.fullmatch('images/relics/[^/]+[.]png', n)}
            for n in z.namelist():
                if n.startswith('com/megacrit/cardcrawl/relics/') and n.endswith('.class'):
                    match = re.search(rb'([a-zA-Z0-9_]+)[.]png', z.read(n))
                    if match and norm(match[1].decode()) in self.icons:
                        self.icons[norm(Path(n).stem)] = self.icons[norm(match[1].decode())]

    def photo(self, name, *args):
        return name

    def item(self, c, relic=False):
        if relic:
            k = norm({'White Beast Statue':'WhiteBeast','WingedGreaves':'WingBoots'}.get(c['id'], c['id']))
            path = self.icons.get(k) or self.icons.get(k.removeprefix('the'))
            return dict(tip=self.relic(c,path), kind='遗物')
        key = c.get('key') or card_key(c)
        name = self.cards.get(c['id'],{}).get('NAME',c.get('name',c['id'])).rstrip('+')
        level = key.partition('+')[2]
        if '+' in key:
            name += '+' + ('' if level=='1' else level)
        return dict(tip=self.card(dict(c,name=name)), kind=bh.category(c))

    def cards_for(self, cards, marked):
        grouped = {}
        for c in cards:
            mark = marked.get(c.get('uuid'))
            key = (card_key(c),mark)
            if key not in grouped:
                grouped[key] = dict(self.item(c), mark=mark, count=0)
            grouped[key]['count'] += 1
        return list(grouped.values())

    def floor_tip(self, m, i):
        path = m['path_per_floor']
        icon, room = ROOMS.get(path[i],ROOMS['?'])
        if path[i] is None and i==len(path)-1:
            room = '结算'
        return self.floor(m,i,room,'images/ui/runHistory/mapIcons/'+icon+'.png')

    def review(self, m, index, n):
        if type(n) not in (float,int) or not float(n).is_integer():
            raise ValueError('无效楼层')
        n=int(n)
        row = index.get(n,{})
        path = m['path_per_floor']
        picks = sorted({int(f) for d in m.get('card_choices',[]) for f in [d.get('floor')]
                        if type(f) in (int,float) and 0<=f<=len(path) and float(f).is_integer()})
        start = 0 if 0 in index or 0 in picks else 1
        if not start<=n<=len(path):
            raise ValueError('该楼层没有记录')
        title, stats, detail, _ = self.floor_tip(m,n-1) if n else ('涅奥奖励','','',None)
        lines = [s for s in detail.splitlines() if not s.startswith(('选牌  ','跳过选牌','歌唱碗'))]
        for e in m.get('event_choices',[]):
            if e['floor']==n:
                lines.append(str(e.get('player_choice','')))
                lines.extend(f'{v} {e[k]:g}' for k,v in [('gold_gain','获得金币'),('gold_loss','失去金币'),
                    ('damage_taken','失去生命'),('damage_healed','回复生命'),('max_hp_gain','增加最大生命'),
                    ('max_hp_loss','减少最大生命')] if e.get(k))
        for f,k in zip(m.get('items_purged_floors',[]),m.get('items_purged',[])):
            if f==n:
                lines.append('移除 '+self.cards.get(k.split('+')[0],{}).get('NAME',k))
        marked, delta, blocks = {}, {}, []
        diff = changes(row['first'],row['last'],m,n) if row else []
        for kind,src,dst in diff:
            for c in src+dst:
                if c.get('uuid'):
                    marked[c['uuid']] = kind
            label = ' → '.join('、'.join(self.item(c)['tip'][0] for c in side) for side in (src,dst) if side)
            entry = delta.setdefault((kind,label),dict(kind=kind,label=label,count=0,tip=self.item((dst or src)[0])['tip']))
            entry['count'] += 1

        def deck(s, label):
            if not s:
                blocks.append(dict(title=label+'缺失'))
                return
            relics, potions = s.get('relics'), s.get('potions')
            blocks.append(dict(title=f"{label}   /   {len(s['deck'])} 张",
                stats=f"生命 {s['current_hp']} / {s['max_hp']}    金币 {s['gold']}",
                relics=[self.item(c,True) for c in relics] if relics is not None else None,
                potions=[None if p['id']=='Potion Slot' else p['name'] for p in potions] if potions is not None else None,
                deck=self.cards_for(s['deck'],marked)))

        choices = match_choices(m,n,row)
        for j,(picked,options,state) in enumerate(choices,1):
            result = {'SKIP':'跳过','Singing Bowl':'歌唱碗'}.get(picked,'选取卡牌')
            blocks.append(dict(title=f'选牌 {j} / {len(choices)}    ·    {result}',
                offers=[dict(self.item(c),chosen=(c.get('key') or card_key(c))==picked) for c in options]))
            if not state and picked=='SKIP' and row.get('reward'):
                deck(row['reward'],'本层奖励页快照')
            else:
                deck(state,'选牌前牌组')
        if not choices:
            deck(row.get('first'),'本层最早快照')
        if row:
            lines.append(f"本层牌组 {len(row['first']['deck'])} → {len(row['last']['deck'])} 张" + ('' if diff else ' · 无变化'))
            if diff or inventory(row['first'])!=inventory(row['last']):
                deck(row['last'],'本层最后快照')
        return dict(n=n,title=title,desc='   ·   '.join(filter(None,[stats,*lines])),delta=list(delta.values()),blocks=blocks,
                    nav=[max((i for i in picks if i<n),default=None),n-1 if n>start else None,
                         n+1 if n<len(path) else None,min((i for i in picks if i>n),default=None)])


class History:
    def __init__(self, base=BASE):
        self.base = base
        self.art = Catalog(base)
        self.pins = base/'战绩收藏.json'
        self.rows, self.cache = {}, {}
        self.trace_key = None

    def view(self,r):
        if r['key'] not in self.cache:
            g,m = bh.snapshot(self.base,r)
            self.cache[r['key']] = ({k:g.get(k) for k in ('deck','relics','gold')},m)
        return self.cache[r['key']]

    def detail(self,r):
        g,m = self.view(r)
        return dict(audit=r.get('audit',[]),score=m.get('score'),gold=g.get('gold'),hp=m.get('current_hp_per_floor',[]),
                    cap=m.get('max_hp_per_floor',[]),neow=any(c['floor']==0 for c in m.get('card_choices',[])),
                    floors=[self.art.floor_tip(m,i) for i in range(len(m.get('path_per_floor',[])))],
                    deck=self.art.cards_for(g['deck'] or [],{}),
                    relics=[self.art.item(c,True) for c in g['relics'] or []])

    def career(self,rows):
        done = [r for r in rows if r['status']!='未结算']
        if not done:
            return None
        pairs = [self.view(r) for r in done]
        games = [g for g,_ in pairs if g['deck']]
        metrics = [m for _,m in pairs if m]
        paths = Counter(x for m in metrics for x in m.get('path_per_floor',[]))
        types = Counter(bh.category(c) for g in games for c in g['deck'])
        levels = []
        for a in sorted({r['asc'] for r in done},key=lambda a:-1 if a is None else a,reverse=True):
            count = Counter(r['status'] for r in done if r['asc']==a)
            levels.append([f'A{a}',*[count[k] for k in (*bh.WIN,'阵亡')]])
        def top(key):
            counts = Counter(n for g in games for n in sorted({v['name'].rstrip('+') for v in g[key] or [] if v.get('rarity')!='BASIC'}))
            items = []
            for name,n in counts.most_common(6):
                obj = next(v for g in games for v in g[key] or [] if v['name'].rstrip('+')==name)
                items.append(dict(self.art.item(obj,key=='relics'),name=name,count=n))
            return items
        return dict(best=max((r['asc'] for r in done if r['status'] in bh.WIN and r['asc'] is not None),default=None),
                    score=max((m['score'] for m in metrics if 'score' in m),default=None),
                    floors=sum(r['floor'] or 0 for r in done),coverage=f'{len(metrics)} / {len(done)} 局',
                    levels=levels,rooms=[paths['E'],paths['$'],sum(m.get('campfire_rested',0) for m in metrics),
                    sum(m.get('campfire_upgraded',0) for m in metrics)] if metrics else [],
                    games=len(games),types=[types[t] for t,_,_ in bh.TYPES],cards=top('deck'),relics=top('relics'))

    def query(self,q):
        op = q['op']
        if op=='refresh':
            self.rows = {r['key']:r for r in bh.records(self.base)}
            self.cache.clear()
            self.trace_key = None
        key = q.get('key')
        if op=='open':
            os.startfile(self.rows[key]['folder'] if key else self.base/'Apotheosis/runs/bridge')
            return {}
        if op=='review':
            if self.trace_key!=key:
                self.trace = index_run(self.rows[key]['folder'])
                self.trace_key = key
            return dict(review=self.art.review(self.view(self.rows[key])[1],self.trace,q['floor']))
        fav = bh.load(self.pins)
        if op=='favorite' and key in self.rows:
            if self.pins.exists() and not fav and json.loads(self.pins.read_bytes())!={}:
                raise ValueError('收藏文件异常，已保留原文件')
            if key in fav:
                del fav[key]
            else:
                fav[key]=True
            tmp = self.pins.with_suffix('.tmp')
            tmp.write_text(json.dumps(fav),'utf8')
            tmp.replace(self.pins)
        filters = q['filters']
        def matches(r):
            if q['page']==2 and r['key'] not in fav:
                return False
            for j,t in enumerate([r['env'],r['mode'],f"A{r['asc']}",r['kind']]):
                if filters[j] and FILTERS[j][filters[j]]!=t:
                    return False
            return r['status']!='未结算' if not filters[4] else filters[4]==1 or FILTERS[4][filters[4]]==r['status']
        rows = [r for r in self.rows.values() if matches(r)]
        data = dict(options=FILTERS,summary=bh.summary(rows),rows=[dict(r,folder=None,fav=r['key'] in fav) for r in rows])
        if q['page']==1:
            data.update(career=self.career(rows))
        elif rows:
            row = next((r for r in rows if r['key']==key),rows[0])
            data.update(key=row['key'],detail=self.detail(row))
        return data


if __name__=='__main__':
    history = History()
    for line in sys.stdin:
        try:
            result = history.query(json.loads(line))
        except Exception as exc:
            result = {'error':str(exc)}
        print(json.dumps(result),flush=True)
