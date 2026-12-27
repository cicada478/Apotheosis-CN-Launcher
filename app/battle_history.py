"""Read local bridge history on demand, without loading full gameplay traces."""
import json
from collections import Counter
from supervisor import last_state
from datetime import datetime
from pathlib import Path

ENV = {'personal':'Steam 个人进度', 'steam':'Steam 沙盒', 'local':'独立模式'}
WIN = ('击杀心脏', '胜利')


FILTERS = [['全部环境', *ENV.values(), '未知'], ['全部开局模式', '自动游玩', '辅助决策', '未知'],
           ['全部进阶', *(f'A{i}' for i in range(21))], ['全部类型', '随机', '练习', '旧记录'],
           ['已结算', '所有记录', '击杀心脏', '胜利', '阵亡', '未结算']]


def select(records, filters, favorites=None):
    for r in records:
        if favorites is not None and r['key'] not in favorites:
            continue
        fields = [r['env'], r['mode'], f"A{r['asc']}", r['kind']]
        if any(j and FILTERS[i][j] != v for i, (j, v) in enumerate(zip(filters, fields))):
            continue
        outcome = filters[4]
        if (r['status'] != '未结算' if not outcome else outcome == 1 or FILTERS[4][outcome] == r['status']):
            yield r


def toggle_favorite(path, key):
    favorites = load(path)
    if path.exists() and not favorites and path.read_bytes().strip() != b'{}':
        raise ValueError('收藏文件异常，已保留原文件')
    if key in favorites:
        del favorites[key]
    else:
        favorites[key] = True
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(favorites), 'utf8')
    tmp.replace(path)
    return favorites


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
        if path.parent.name.startswith('practice_'):
            continue
        j = load(path)
        if j.get('practice'):
            continue
        stamp_text = path.parent.name.rsplit('_',1)[-1]
        if j.get('seed') and stamp_text.isascii() and stamp_text.isdigit() and len(stamp_text)<=11:
            jobs[path.parent.name] = j
    def stamp(name):
        return int(name.rsplit('_',1)[1])
    groups = {}
    for name, job in jobs.items():
        root = name
        seen = set()
        while root not in seen:
            seen.add(root)
            resume = jobs[root].get('resume')
            if not isinstance(resume,dict) or not isinstance(resume.get('run'),str):
                break
            parent = Path(resume['run']).name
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
        human=sum(a.get('human_decisions',0) for a in advice)
        agreed=sum(a.get('agreed',0) for a in advice)
        rows.append(dict(key=root, profile=profile, seed_long=job.get('seed_long'), time=datetime.fromtimestamp(stamp(root)).strftime('%Y-%m-%d %H:%M'),
                         asc=job.get('ascension'), seed=job['seed'], env=env, kind=kind,
                         mode=initial_mode(bridge/root, meta), status=status,
                         floor=result.get('floor'), hp=result.get('hp'), folder=last,
                         deaths=[(name,res['floor']) for name,res in zip(names,results)
                                 if res.get('outcome')=='DEATH' and type(res.get('floor')) is int],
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

def audit(r, counts):
    from decision_stats import lines, events
    from floor_review import segments
    if not r.get('folder'):
        return []
    folder = r['folder']
    stats = counts.copy()
    for segment in segments(folder):
        if segment.start is not None or segment.stop is not None:
            controls = segment.stream(events(segment.folder/'controls.ndjson'))
            stats.update(e['key'] for e in controls if e.get('key') in ('P','F'))
        else:
            saved = load(segment.folder/'decision_stats.json')
            if counts['total']:
                stats.update({k:saved.get(k,0) for k in ('P','F')})
            else:
                stats.update(saved)
    receipt = load(folder/'receipt.json')
    legacy = dict(human=r['human'], agreed=r['agreed']) if r.get('human') else None
    result = lines(receipt, stats, legacy)
    if not receipt and r['env'] == ENV['personal'] and r['status'] != '未结算':
        result.append('未记录个人进度同步结果')
    return result


def career(rows, view, review):
    done = [r for r in rows if r['status']!='未结算']
    if not done:
        return None
    pairs = [view(r) for r in done]
    games = [g for g,_ in pairs if g.get('deck')]
    metrics = [m for _,m in pairs if m]
    paths = Counter(x for m in metrics for x in m.get('path_per_floor',[]))
    types = Counter(category(c) for g in games for c in g['deck'])
    levels = []
    for a in sorted({r['asc'] for r in done},key=lambda a:-1 if a is None else a,reverse=True):
        count = Counter(r['status'] for r in done if r['asc']==a)
        levels.append([f'A{a}',*[count[k] for k in (*WIN,'阵亡')]])
    def top(key):
        counts = Counter(n for g in games for n in sorted({v['name'].rstrip('+') for v in g.get(key) or [] if v.get('rarity')!='BASIC'}))
        items = []
        for name,n in counts.most_common(6):
            obj = next(v for g in games for v in g.get(key) or [] if v['name'].rstrip('+')==name)
            items.append(dict(obj=obj,name=name,count=n))
        return items
    return dict(decisions=review.career(done), best=max((r['asc'] for r in done if r['status'] in WIN and r['asc'] is not None),default=None),
                score=max((m['score'] for m in metrics if 'score' in m),default=None),
                floors=sum(r['floor'] or 0 for r in done),coverage=f'{len(metrics)} / {len(done)} 局',
                levels=levels,rooms=[paths['E'],paths['$'],sum(m.get('campfire_rested',0) for m in metrics),
                sum(m.get('campfire_upgraded',0) for m in metrics)] if metrics else [],
                games=len(games),types=[types[t] for t,_,_ in TYPES],cards=top('deck'),relics=top('relics'))
