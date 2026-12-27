"""Decision history shared by the two launchers. No inference or game access."""
from collections import Counter, defaultdict
import json
from itertools import chain

from floor_review import segments

KINDS = {
    'COMBAT_TURN': '战斗出牌', 'HAND_SELECT': '手牌选择', 'CARD_CHOICE': '战斗选牌',
    'CARD_REWARD': '奖励选牌', 'COMBAT_REWARD': '领取奖励', 'MAP': '路线',
    'SHOP': '商店', 'CAMPFIRE': '营火', 'EVENT': '事件', 'NEOW': '涅奥',
    'GRID_SELECT': '牌组选择', 'BOSS_RELIC': '首领遗物',
}
SOURCES = {'policy': '模型', 'search': '搜索', 'free_kill': '斩杀规则',
           'sl_variant': '重试变招', 'unavailable': '无建议'}
HINTS = {'shown': '提示曾显示', 'hidden': '隐藏提示', 'unknown': '提示未知', 'auto': 'AI 自动'}
FOCUS = ['全部决策', '值得回看', '玩家分歧', '隐藏提示', '概率接近', '提示曾显示', '推荐调整', '玩家操作', 'AI 自动']
PAGE_SIZE = 12


def events(path):
    try:
        with path.open('rb') as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    yield row
    except OSError:
        return


def number(value):
    return value if type(value) is int and value >= 0 else None


def group_key(o):
    """Only the writer can confirm identical card state. Target and verb must also match."""
    slot = number(o.get('same_card'))
    parts = str(o.get('input')).split()
    if slot is not None and len(parts) == 3:
        if parts[0] == 'play' and parts[1].isdigit():
            return ('play', slot, parts[2])
        if parts[:2] == ['pick', 'hand'] and parts[2].isdigit():
            return ('hand', slot)
    return o['action']


def options(row):
    groups = {}
    targets = defaultdict(set)
    seen = set()
    raw = row.get('options')
    for o in raw if isinstance(raw, list) else ():
        if type(o) is int:
            o = dict(action=o)
        if not isinstance(o, dict):
            continue
        a = number(o.get('action'))
        if a is None or a in seen:
            continue
        seen.add(a)
        p = o.get('p')
        if type(p) not in (float, int) or not 0 <= p <= 1:
            p = None
        label = str(o.get('label') or o.get('input') or f'动作 {a}')
        g = groups.setdefault(group_key(o), dict(label=label, p=0, ids=[], inputs=[]))
        g['ids'].append(a)
        text = str(o.get('input') or f'#{a}')
        g['inputs'].append(text)
        parts = text.split()
        if len(parts)==3 and parts[0] in ('play','potion') and parts[2].startswith('t'):
            slot = parts[2][1:]
            if slot.isascii() and slot.isdigit() and len(slot)<=2:
                targets[label].add(slot)
                g['target'] = slot
        g['p'] = g['p'] + p if p is not None and g['p'] is not None else None
    # Same-name monsters can have different HP, powers and intents.
    for g in groups.values():
        if 'target' in g and len(targets[g['label']])>1:
            g['label'] += f"（目标 {int(g['target'])+1}）"
    return sorted(groups.values(), key=lambda g: -1 if g['p'] is None else g['p'], reverse=True)


def analyze(row):
    opts = options(row)
    human = row.get('actor') == 'human'
    hint = row.get('hint')
    if not human or hint not in ('shown', 'hidden'):
        hint = 'auto' if row.get('actor') == 'auto' else 'unknown'
    def find(key):
        return next((o for o in opts if number(row.get(key)) in o['ids']), None)
    picked, top, policy = map(find, ('action', 'top', 'policy_top'))
    agree = picked is top if human and picked and top else None
    if (human and agree is None and type(row.get('agreed')) is bool and opts
            and not row.get('partial') and row.get('top') is None and row.get('action') is None):
        agree = row['agreed']
    legacy = row.get('version') != 2
    if legacy and agree is False and picked and top and picked['label'] == top['label']:
        # A legacy label alone cannot distinguish identical cards from modified copies.
        agree = None
    complete = (len(opts) > 1 and all(o['p'] is not None for o in opts)
                and abs(sum(o['p'] for o in opts) - 1) < .001)
    close = (complete and not row.get('partial') and opts[0]['p'] - opts[1]['p'] < .10
             and opts[0]['label'] != opts[1]['label'])
    verb = str(row.get('input') or (picked and picked['inputs'][0]) or '').split(' ')[0]
    different = agree is False and bool(top) and bool(picked) and len(opts) > 1
    kind = str(row.get('kind') or '')
    scene = KINDS.get(kind, kind or '未知场景')
    category = KINDS.get(kind, '其他')
    if kind=='MAP' and verb=='confirm' and row.get('screen')!='MAP':
        scene = category = '离开房间'
    if verb == 'potion':
        category = '使用药水'
    elif verb == 'end':
        category = '结束回合'
    reason = ('玩家分歧' if different else '推荐调整' if policy and top and policy is not top
              else '概率接近' if close else '')
    flags = (True, bool(reason), different, hint == 'hidden', close, hint == 'shown',
             bool(policy and top and policy is not top), human, hint == 'auto')
    return dict(floor=number(row.get('floor')), turn=number(row.get('turn')), hint=hint,
                category=category, kind=scene, reason=reason,
                flags=flags, options=opts, agreed=agree, legacy=legacy,
                actor='玩家' if human else 'AI' if hint == 'auto' else '未知',
                played=picked['label'] if picked else str(row.get('label') or row.get('input') or '未记录'),
                top=top['label'] if top else '未记录', source=SOURCES.get(str(row.get('source')), '来源未知'),
                chosen=number(row.get('action')), recommended=number(row.get('top')),
                policy=number(row.get('policy_top')))


def read_run(folder):
    if not folder:
        return
    for segment in segments(folder):
        stream = events(segment.folder/'decisions.ndjson')
        first = next(stream, None)
        if first is None:
            # Old advisor logs carry displayed alternatives only.
            for r in segment.stream(events(segment.folder/'advisor.ndjson')):
                opts = r.get('options')
                if isinstance(opts, list) and opts and isinstance(opts[0], dict):
                    r.update(actor='human', action=r.get('played'), top=opts[0].get('action'),
                             hint='unknown', partial=True)
                    yield analyze(r)
        else:
            for r in segment.stream(chain((first,), stream)):
                if number(r.get('floor')) is not None or r.get('actor') in ('human','auto'):
                    yield analyze(r)


def highlight_key(r):
    # Keep every human disagreement and recommendation override, but only one
    # near-tie per automated floor. Unfiltered history remains chronological.
    if r['reason'] == '概率接近' and r['hint'] == 'auto':
        return r['floor']
    return None


def summarize(rows):
    counts = Counter()
    highlighted = set()
    for r in rows:
        counts['total'] += 1
        counts['turns'] = max(counts['turns'], r['turn'] or 0)
        counts['hidden_moves'] += r['hint']=='hidden'
        key = highlight_key(r)
        if key is None:
            counts['focus'] += bool(r['reason'])
        else:
            highlighted.add(key)
        counts['different'] += r['flags'][2]
        counts['merged'] += sum(len(o['ids'])-1 for o in r['options'])
        if r['hint'] == 'auto':
            counts['auto'] += 1
            continue
        if r['actor'] != '玩家':
            continue
        counts['human'] += 1
        hint = r['hint']
        if len(r['options']) == 1:
            counts['single'] += 1
        elif not r['options'] or hint == 'unknown' or r['agreed'] is None:
            counts['unknown'] += 1
        else:
            for prefix in ('', r['category'] + '/'):
                counts[prefix + hint] += 1
                counts[prefix + hint + '_agreed'] += int(r['agreed'])
    if highlighted:
        counts['focus'] += len(highlighted)
    return counts


def totals(folder):
    """Per-segment compact receipt for older launchers."""
    counts = summarize(analyze(r) for r in events(folder/'decisions.ndjson'))
    for event in events(folder/'controls.ndjson'):
        if event.get('key') in ('P', 'F'):
            counts[event['key']] += 1
    return counts


def breakdown(counts):
    def ratio(prefix, hint):
        n = counts[prefix + hint]
        yes = counts[prefix + hint + '_agreed']
        return f'{yes}/{n}  ·  {yes/n:.1%}' if n else '—'
    result = []
    for name in ['合计', *KINDS.values(), '离开房间', '使用药水', '结束回合', '其他']:
        prefix = '' if name == '合计' else name + '/'
        if counts[prefix+'hidden'] or counts[prefix+'shown']:
            result.append([name, ratio(prefix, 'hidden'), ratio(prefix, 'shown')])
    return result


def bookmark(rows, index):
    if type(index) is not int or not 1 <= index <= len(rows):
        raise ValueError('找不到对应的决策')
    row = rows[index-1]
    if row['floor'] is None:
        raise ValueError('缺少决策楼层')
    after_fight = False
    if row['kind']=='牌组选择':
        for i in range(index-2,-1,-1):
            if rows[i]['floor']!=row['floor']:
                break
            if rows[i]['kind'] in ('领取奖励','奖励选牌'):
                after_fight = True
                break
    return dict(index=index, after_fight=after_fight, **{k:row[k] for k in ('floor','turn','kind','actor','played','top')})


def page(rows, floor=None, focus=0, category='全部类型', offset=0):
    """Return a bounded page even when a fight contains thousands of actions."""
    scope = [(i,r) for i,r in enumerate(rows,1) if floor is None or r['floor'] == floor]
    categories = ['全部类型', *dict.fromkeys(r['category'] for _,r in scope)]
    if category not in categories:
        category = categories[0]
    if type(focus) is not int or focus not in range(len(FOCUS)):
        focus = 0
    filtered = [(i,r) for i,r in scope if r['flags'][focus]
                and (category == categories[0] or r['category'] == category)]
    if focus == 1:
        best = {}
        for i, r in filtered:
            key = highlight_key(r)
            if key is not None:
                gap = r['options'][0]['p'] - r['options'][1]['p']
                best[key] = min(best.get(key, (1, i)), (gap, i))
        filtered = [(i,r) for i,r in filtered if highlight_key(r) is None or best[r['floor']][1] == i]
        # Keep chronological order within each priority, with independent disagreements first.
        filtered.sort(key=lambda pair: (not pair[1]['flags'][2], pair[1]['reason'] == '概率接近',
                                        pair[1]['hint'] != 'hidden', pair[1]['hint'] == 'auto'))
    last = max(0, (len(filtered)-1)//PAGE_SIZE)
    offset = min(number(offset) or 0, last)
    items = []
    for i,r in filtered[offset*PAGE_SIZE:(offset+1)*PAGE_SIZE]:
        title = '楼层未知' if r['floor'] is None else f"第 {r['floor']} 层"
        if r['turn']:
            title += f"  ·  回合 {r['turn']}"
        title += f"  ·  {r['kind']}  ·  {HINTS[r['hint']]}"
        choices = []
        for o in r['options']:
            tags = [tag for tag,key in [('首选','recommended'),('实际','chosen'),('模型原选','policy')]
                    if r[key] in o['ids'] and (key != 'policy' or r['recommended'] not in o['ids'])]
            p = o['p']
            prob = '—' if p is None else '<0.1%' if 0 < p < .001 else f'{p:.1%}'
            choices.append(dict(label=o['label'], prob=prob, tags=' · '.join(tags),
                                inputs=' / '.join(o['inputs']), count=len(o['ids'])))
        items.append(dict(index=i, title=title, floor=r['floor'], reason=r['reason'], choices=choices,
                          source=r['source'], played=r['played'], top=r['top'], actor=r['actor'],
                          agreed=r['agreed'], legacy=r['legacy']))
    return dict(items=items, floor=floor, focus=focus, focuses=FOCUS, categories=categories,
                category=category, offset=offset, last=last, matches=len(filtered), total=len(scope),
                legacy=any(r['legacy'] for _,r in scope))


class Review:
    """Retain details for one run and compact, session-local counters for career filters."""
    def __init__(self):
        self.cache = {}
        self.folder = None
        self.rows = []

    def load(self, folder):
        if folder != self.folder:
            self.rows = list(read_run(folder))
            self.folder = folder
            self.cache[folder] = summarize(self.rows)
        return self.rows

    def summary(self, folder):
        if folder not in self.cache:
            self.cache[folder] = summarize(read_run(folder))
        return self.cache[folder]

    def career(self, done):
        counts = Counter()
        covered = 0
        for r in done:
            folder = r.get('folder')
            if not folder:
                continue
            c = self.summary(folder)
            counts.update(c)
            covered += bool(c['total'])
        return dict(stats=breakdown(counts), covered=covered, games=len(done),
                    excluded=counts['single']+counts['unknown'], auto=counts['auto'])


def lines(receipt,counts,legacy):
    result=[]
    if receipt:
        text=receipt.get('label','')
        if receipt.get('sync') and receipt['sync']!='不适用':
            text+='   ·   '+receipt['sync']
        result.append(text)
        if receipt.get('reason'):
            result.append(str(receipt['reason'])[:46])
    if counts:
        result.append(f"记录决策   AI {counts['auto']} 次   ·   玩家 {counts['human']} 次   ·   P 切换 {counts['P']} 次   ·   F 切换 {counts['F']} 次")
        for name,title in [('hidden','隐藏提示'),('shown','提示曾显示')]:
            n=counts[name]
            if n:
                k=counts[name+'_agreed']
                result.append(f"{title}   {n} 次   ·   与 AI 首选一致 {k} 次（{k/n:.1%}）")
        if counts['unknown'] or counts['single']:
            result.append(f"仅单一候选 {counts['single']} 次，状态未知 {counts['unknown']} 次，未计入两组一致率")
    elif legacy:
        result.append(f"玩家决策 {legacy['human']} 次，其中 {legacy['agreed']} 次与 AI 首选一致")
    return result
