"""Read only the finished run's actual resume chain. No live game connection."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple


def card_key(c):
    n=c.get('upgrades',0)
    return c['id']+(f'+{n}' if n else '')


class Segment(NamedTuple):
    folder: Path
    start: tuple | None
    stop: tuple | None

    def contains(self, floor, post=False):
        if floor is None:
            return self.start is None and self.stop is None
        pos = (floor, post)
        return (self.start is None or pos >= self.start) and (self.stop is None or pos < self.stop)

    def stream(self, rows):
        # A post-combat resume replaces rewards on its floor, but keeps the fight.
        post_floor = self.start[0] if self.start and self.start[1] else None
        for row in rows:
            n = row.get('floor')
            if type(n) is not int or n < 0:
                if self.contains(None):
                    yield row
                continue
            if row.get('kind') in ('COMBAT_REWARD','CARD_REWARD','BOSS_RELIC','MAP') or (
                    row.get('screen_type') in ('COMBAT_REWARD','CARD_REWARD','BOSS_REWARD','MAP')):
                post_floor = n
            if self.contains(n, n == post_floor):
                yield row


def segments(folder):
    """Only keep floors on the final resume branch."""
    limit = None
    seed = None
    seen=set()
    parts=[]
    while folder not in seen:
        seen.add(folder)
        try:
            job=json.loads((folder/'job.json').read_bytes())
            if seed and job.get('seed') and job['seed'] != seed:
                break
            seed = seed or job.get('seed')
            resume=job.get('resume') or {}
            if not isinstance(resume,dict):
                resume={}
        except (ValueError,OSError,AttributeError):
            resume={}
        cut = resume.get('floor')
        cut = ((int(cut), resume.get('kind') in ('after_fight','after_neow'))
               if type(cut) in (int,float) and 0 <= cut <= 999 and int(cut) == cut else None)
        if limit is None or cut is None or cut < limit:
            parts.append(Segment(folder, cut, limit))
        if cut is not None:
            limit = cut if limit is None else min(limit, cut)
        name=Path(str(resume.get('run') or '')).name
        if not name or name in ('.','..'):
            break
        folder=folder.parent/name
    return reversed(parts)


def game_states(part):
    try:
        with (part/'messages.ndjson').open('rb') as f:
            for line in f:
                if b'"game_state"' not in line:
                    continue
                try:
                    g=(json.loads(line).get('from_game') or {}).get('game_state')
                except (ValueError,AttributeError):
                    continue
                if isinstance(g,dict) and g.get('deck') and type(g.get('floor')) is int:
                    yield g
    except OSError:
        return


def index_run(folder):
    floors=defaultdict(lambda:dict(offers=[]))
    for segment in segments(folder):
        for g in segment.stream(game_states(segment.folder)):
            n = g['floor']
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
