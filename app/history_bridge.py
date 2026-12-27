"""Read game history on a dedicated worker. GPUI owns all windows and input."""
import json
import os
import sys
import zipfile

import battle_history as bh
from history_art import Art, ROOMS
from floor_review import index_run, match_choices, changes, card_key, inventory

from project_paths import BASE
import decision_stats as ds
from practice import Notebook


class Catalog(Art):
    """Reuse the original description rules, returning archive paths instead of Tk images."""
    def __init__(self, base):
        path = bh.load(base/'Apotheosis/game.json')['game_jar']
        with zipfile.ZipFile(path) as z:
            self.load_assets(z)

    def photo(self, name, *args):
        return name

    def item(self, c, relic=False):
        if relic:
            path = self.icon_path(c['id'])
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
        self.decisions = ds.Review()
        self.book = Notebook(base)
        self.book_rows = None

    def view(self,r):
        if r['key'] not in self.cache:
            g,m = bh.snapshot(self.base,r)
            self.cache[r['key']] = ({k:g.get(k) for k in ('deck','relics','gold')},m)
        return self.cache[r['key']]

    def detail(self,r):
        g,m = self.view(r)
        self.decisions.load(r.get('folder'))
        counts = self.decisions.summary(r.get('folder'))
        return dict(audit=bh.audit(r, counts), decisions=counts['total'], highlights=counts['focus'],
                    different=counts['different'], merged=counts['merged'], score=m.get('score'),gold=g.get('gold'),hp=m.get('current_hp_per_floor',[]),
                    cap=m.get('max_hp_per_floor',[]),neow=any(c['floor']==0 for c in m.get('card_choices',[])),
                    floors=[self.art.floor_tip(m,i) for i in range(len(m.get('path_per_floor',[])))],
                    deck=self.art.cards_for(g['deck'] or [],{}),
                    relics=[self.art.item(c,True) for c in g['relics'] or []])

    def career(self, rows):
        data = bh.career(rows, self.view, self.decisions)
        if data:
            for key in ('cards', 'relics'):
                for item in data[key]:
                    item.update(self.art.item(item.pop('obj'), key == 'relics'))
        return data

    def query(self,q):
        op = q['op']
        if op=='refresh':
            self.book.cache.clear()
            self.rows = {r['key']:r for r in bh.records(self.base)}
            self.cache.clear()
            self.decisions = ds.Review()
            self.trace_key = None
        key = q.get('key')
        if op=='practice':
            record = self.rows.get(key)
            step = None
            floor = q.get('floor')
            if key and not record:
                raise ValueError('原局已变化，请刷新战绩')
            if q.get('step'):
                i = q['step']
                rows = self.decisions.load(record['folder'])
                step = ds.bookmark(rows, i)
                floor = step['floor']
            if q.get('refresh'):
                self.book.cache.clear()
            if not record and (q.get('refresh') or 'tab' not in q or self.book_rows is None):
                self.book_rows = bh.records(self.base)
            book = self.book.query(self.book_rows,record,floor,step,q.get('tab',0),
                                   q.get('selected'),q.get('toggle',False))
            book.update(key=key, floor=floor, step=q.get('step'))
            return dict(practice=book)
        if op=='decisions':
            rows = self.decisions.load(self.rows[key]['folder'])
            return dict(decisions=ds.page(rows, q.get('floor'), q.get('focus',0),
                                          q.get('category'), q.get('offset',0)))
        if op=='open':
            os.startfile(self.rows[key]['folder'] if key else self.base/'Apotheosis/runs/bridge')
            return {}
        if op=='review':
            if self.trace_key!=key:
                self.trace = index_run(self.rows[key]['folder'])
                self.trace_key = key
            return dict(review=self.art.review(self.view(self.rows[key])[1],self.trace,q['floor']))
        fav = (bh.toggle_favorite(self.pins,key) if op=='favorite' and key in self.rows else bh.load(self.pins))
        rows = list(bh.select(self.rows.values(), q['filters'], fav if q['page']==2 else None))
        data = dict(options=bh.FILTERS,summary=bh.summary(rows),rows=[dict(r,folder=None,fav=r['key'] in fav) for r in rows])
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
