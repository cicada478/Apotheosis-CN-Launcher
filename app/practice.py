"""Single-room practice. Only a validated copy of an indexed checkpoint enters the game."""
from collections import defaultdict
from datetime import datetime
from itertools import zip_longest
import hashlib
import json
from pathlib import Path
import re
import tempfile

from decision_stats import read_run, totals
from floor_review import segments
from personal import atomic
from supervisor import checked, read

BATTLES = {'MonsterRoom': '普通战', 'MonsterRoomElite': '精英战', 'MonsterRoomBoss': '首领战'}
ROOMS = {**BATTLES, 'EventRoom':'事件', 'ShopRoom':'商店', 'RestRoom':'营火',
         'TreasureRoom':'宝箱', 'TreasureRoomBoss':'首领宝箱', 'NeowRoom':'涅奥', 'VictoryRoom':'心脏事件'}
MODES = {'blind':'隐藏提示', 'guided':'辅助练习', 'ai':'AI 示范'}
GOALS = {'battle':'战斗结束', 'room':'返回地图', 'route':'进入下一层'}
STAGES = {'enter':'进房','after_fight':'战后','after_neow':'涅奥奖励后'}
TABS = ['全部', '阵亡', '收藏', '练过']


def entries(folder):
    data = read(folder/'saves/index.json', [])
    if not isinstance(data,list):
        return []
    return [e for e in data if isinstance(e,dict) and type(e.get('floor')) is int
            and isinstance(e.get('kind'),str) and e['kind'] in STAGES
            and isinstance(e.get('room'),str) and e['room'] in ROOMS]


def point(folder, entry, goal=None):
    room = entry['room']
    stage = entry['kind']
    if not goal:
        goal = 'battle' if stage == 'enter' and room in BATTLES else 'room'
        if stage == 'after_neow':
            goal = 'route'
    hp = entry.get('hp')
    return dict(source=folder.name, floor=entry['floor'], stage=stage, goal=goal,
                sha=entry.get('sha256',''), room=ROOMS[room], asc=entry.get('ascension'),
                seed=entry.get('seed'), hp=hp[0] if isinstance(hp,list) and hp else None)


def key(p):
    return f"{p['source']}:{p['floor']}:{p['stage']}:{p['goal']}:{p['sha']}"


def valid_point(p):
    return (isinstance(p,dict) and all(isinstance(p.get(k),str) for k in ('goal','source','sha','room'))
            and p['goal'] in GOALS and p.get('stage') in (*STAGES,'missing')
            and type(p.get('floor')) is int and all(k in p for k in ('seed','asc','hp')))


def valid_pin(tag,item):
    if not isinstance(item,dict) or not valid_point(item.get('p')):
        return False
    token, note = key(item['p']), item.get('note')
    if note is None:
        return tag == token
    return (isinstance(note,dict) and type(note.get('index')) is int and tag == token+'#'+str(note['index'])
            and all(k in note for k in ('kind','actor','top','played')))


def locate(bridge, token):
    """The UI passes an opaque reference, never a path or launch options."""
    parts = token.split(':')
    if len(parts) != 5 or not re.fullmatch(r'[^\\/:]+_[0-9]+',parts[0]):
        raise ValueError('无效练习来源')
    name, floor, stage, goal, digest = parts
    folder = bridge/name
    if (name.startswith('practice_') or folder.resolve().parent != bridge.resolve()
            or not floor.isdecimal() or goal not in GOALS or not re.fullmatch('[0-9a-f]{64}',digest)):
        raise ValueError('练习来源无效或缺少校验信息')
    job = read(folder/'job.json', {})
    if not isinstance(job,dict):
        raise ValueError('原局信息异常')
    for e in entries(folder):
        if e['floor'] != int(floor) or e['kind'] != stage or e.get('sha256') != digest:
            continue
        path = folder/'saves'/str(e.get('file',''))
        if (path.resolve().parent != folder.resolve()/'saves' or not checked(folder,e,job)
                or job.get('practice') or (goal=='battle' and (stage!='enter' or e['room'] not in BATTLES))):
            break
        return path, point(folder,e,goal), job
    raise ValueError('存档缺失、已变更或校验失败，保留记录供复盘。')


def run(root, token, mode, window, env, call):
    """Invoked under the same single-game lock as a normal launch."""
    from supervisor import supervise
    if mode not in MODES or not re.fullmatch('[0-9]{3,4}x[0-9]{3,4}',window):
        raise ValueError('无效的练习参数')
    src, p, job = locate(root/'runs/bridge', token)
    raw = src.read_bytes()
    if hashlib.sha256(raw).hexdigest() != p['sha']:
        raise ValueError('原存档已变化，请刷新练习列表')
    for k in ('APO_PROFILE','APO_REPAIR_HINT','SteamAppId','SteamGameId','APO_VARIANT_FLOOR'):
        env.pop(k,None)
    env.update(APO_STEAM='0', APO_AWARDS='0', APO_PERSONAL_RANDOM='0', APO_CUSTOM_SEED='1',
               APO_PRACTICE=json.dumps(dict(p, mode=mode)), APO_HIDE_HINTS=str(int(mode=='blind')),
               SELFSTS_GAME_DIR=str(root/'runs/practice-game'))
    with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
        copy = Path(tmp)/'IRONCLAD.autosave'
        copy.write_bytes(raw)
        args = ['--resume-save',str(copy),'--name','practice','--window',window,
                '--delay','1' if mode=='ai' else '0']
        if mode != 'ai':
            args.append('--advise')
        if job.get('rng_fix'):
            args.append('--rng-fix')
        return supervise(root,env,args,call,'off',0)


def command(token, mode, window):
    from project_paths import PY, RUNNER, ROOT
    locate(ROOT/'runs/bridge',token)
    if mode not in MODES:
        raise ValueError('无效练习模式')
    return [PY,'-X','utf8','-u',RUNNER,'--drill',token,mode,window]


def attempt(folder, meta):
    result = read(folder/'result.json', {})
    outcome = result.get('outcome') if isinstance(result,dict) else None
    finished = outcome in ('PRACTICE','VICTORY','DEATH') and bool(result.get('ok'))
    success = finished and outcome != 'DEATH'
    mode = meta['mode']
    counts = read(folder/'decision_stats.json')
    if not isinstance(counts,dict) or 'turns' not in counts:
        counts = totals(folder)
    steps = counts.get('total',0)
    side = 'ai' if mode=='ai' else 'player'
    if counts.get('P') or counts.get('auto' if side=='ai' else 'human',0) != steps:
        side = 'mixed'
    hidden = steps and counts.get('hidden_moves') == steps
    name = '混合操作' if side=='mixed' else ('玩家练习' if mode=='blind' and not hidden else MODES[mode])
    hp = result.get('hp') if finished else None
    hp = hp if type(hp) is int else None
    stamp = int(folder.name.rsplit('_',1)[-1])
    return dict(id=folder.name, at=datetime.fromtimestamp(stamp).strftime('%m-%d %H:%M'),
                side=side, mode=name, hp=hp, steps=steps, success=success, finished=finished,
                result='完成' if success else '阵亡' if finished else '未完成',
                turns=counts.get('turns',0))


class Notebook:
    def __init__(self, base):
        self.bridge = base/'Apotheosis/runs/bridge'
        self.path = self.bridge.parent/'practice-book.json'
        self.cache = {}

    def targets(self, record, floor=None, step=None):
        """Pick the final resume branch. Post-combat starts are distinct from room entry."""
        folder = record['folder']
        available = {}
        if step:
            floor = step['floor']
        for segment in segments(folder):
            for entry in entries(segment.folder):
                n, stage = entry['floor'], entry['kind']
                if (floor is None or n==floor) and segment.contains(n, stage!='enter'):
                    available.setdefault((n,stage), (segment.folder,entry))
        if step:
            route = step['kind'] in ('路线','离开房间')
            post = step['kind'] in ('奖励选牌','领取奖励','首领遗物') or step.get('after_fight')
            goal = 'route' if route else 'room' if post else None
            stages = ['enter']
            if route or post:
                stages.insert(0,'after_fight')
            if route and floor==0:
                stages.insert(0,'after_neow')
            candidates = [point(*available[floor,stage],goal) for stage in stages if (floor,stage) in available]
            # A stale index can outlive its after-fight save. Show the actual fallback start.
            for candidate in candidates[:-1]:
                try:
                    locate(self.bridge,key(candidate))
                    return [candidate]
                except (ValueError,OSError):
                    pass
            if candidates:
                return [candidates[-1]]
        elif available or floor is None:
            return [point(*available[k]) for k in sorted(available,key=lambda k:(k[0],k[1]!='enter'))]
        return [dict(source=folder.name,floor=floor,stage='missing',goal='room',sha='',
                     room=step['kind'] if step else '原局',asc=record['asc'],seed=record['seed'],hp=None)]

    def attempts(self):
        runs = defaultdict(list)
        points = {}
        folders = [f for f in self.bridge.glob('practice_*') if re.fullmatch('practice_[0-9]{1,11}',f.name)]
        for folder in sorted(folders,key=lambda f:int(f.name.rsplit('_',1)[1]),reverse=True):
            pair = self.cache.get(folder)
            if pair is None:
                job = read(folder/'job.json')
                p = job.get('practice') if isinstance(job,dict) else None
                if not valid_point(p) or p.get('mode') not in tuple(MODES):
                    continue
                pair = p, attempt(folder,p)
                if pair[1]['finished']:
                    self.cache[folder] = pair
            token = key(pair[0])
            points.setdefault(token,dict(p=pair[0],note=None))
            runs[token].append(pair[1])
        return points, runs

    def query(self, records, record=None, floor=None, step=None, tab=0, selected=None, toggle=False):
        pins = read(self.path) if self.path.exists() else {}
        if not isinstance(pins,dict) or any(not valid_pin(k,v) for k,v in pins.items()):
            raise ValueError('错题本文件异常，已保留原文件。')
        if type(tab) is not int or not 0 <= tab < len(TABS):
            raise ValueError('无效的错题本筛选条件')
        practiced, runs = self.attempts()
        all_points = {}
        failed = set()
        def add(p, note=None):
            tag = key(p) + ('#'+str(note['index']) if note else '')
            all_points[tag] = dict(p=p,note=note)
        for r in ([record] if record else records):
            deaths = r.get('deaths')
            if deaths is None:
                deaths = [(r['folder'].name,r['floor'])] if r['status']=='阵亡' else []
            for name,n in deaths:
                if type(n) is not int:
                    continue
                for p in self.targets(dict(r,folder=self.bridge/name),n):
                    if p['stage'] in ('enter','missing'):
                        if not record:
                            add(p)
                        failed.add(key(p))
        if record:
            for p in self.targets(record,floor,step):
                add(p,step)
        else:
            all_points.update(practiced)
            all_points.update(pins)
        if toggle:
            if selected not in all_points:
                raise ValueError('该练习已变化，请刷新。')
            if selected in pins:
                del pins[selected]
            else:
                pins[selected] = all_points[selected]
            self.path.parent.mkdir(parents=True,exist_ok=True)
            atomic(self.path,json.dumps(pins,ensure_ascii=False,indent=1).encode())
            if not record and selected not in pins and selected not in failed and selected not in runs:
                del all_points[selected]
        items = []
        for tag, item in all_points.items():
            p = item['p']
            token = key(p)
            history = runs.get(token,())
            death = token in failed or any(a['result']=='阵亡' for a in history)
            if not (True,death,tag in pins,bool(history))[tab]:
                continue
            label = STAGES.get(p['stage'],'仅复盘')
            note = item.get('note')
            title = f"A{p['asc']}  ·  第 {p['floor']} 层  ·  {p['room']}  ·  {label}"
            if note:
                title += f"  ·  #{note['index']}"
            items.append(dict(id=tag,title=title,pinned=tag in pins,death=death,n=len(history),
                              seed=p['seed'],note=note,token=token,event=p['room']=='事件'))
        current = next((i for i in items if i['id']==selected),items[0] if items else None)
        if not current:
            return dict(items=[],tab=tab,tabs=TABS)
        token = current['token']
        p = all_points[current['id']]['p']
        try:
            locate(self.bridge,token)
            error = ''
        except (ValueError,OSError):
            error = '缺少可验证的存档，无法重练。仍可查看记录。'
        return dict(items=items,tab=tab,tabs=TABS,current=current,problem=error,
                    hp=p['hp'],goal=GOALS[p['goal']],**self.results(runs[token]))

    def results(self, history):
        scores = []
        latest = {}
        for side, title in [('player','玩家'),('ai','AI 示范')]:
            group = [a for a in history if a['side']==side and a['finished']]
            wins = [a for a in group if a['success']]
            best = max((a['hp'] for a in wins if a['hp'] is not None),default=None)
            scores.append(dict(title=title,n=len(group),wins=len(wins),best=best))
            if group:
                recent = group[0]
                actions = [f"{r['turn'] or '·'}  {r['played']}" for r in read_run(self.bridge/recent['id'])]
                latest[side] = dict(recent, actions=actions)
        difference = ''
        if 'player' in latest and 'ai' in latest:
            pairs = zip_longest(latest['player']['actions'],latest['ai']['actions'])
            first = next((i for i,(a,b) in enumerate(pairs,1) if a!=b),None)
            if not all(a['actions'] and len(a['actions'])==a['steps'] for a in latest.values()):
                difference = '缺少完整操作记录，仅对比结果'
            else:
                difference = f'第 {first} 步首次出现不同的回合或动作' if first else '已记录的回合与动作相同'
        return dict(stats=scores,difference=difference,latest=latest,history=history)
