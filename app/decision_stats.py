"""Small summaries for the history UI. Never infer blind play from old logs."""
from collections import Counter
import json


def events(path):
    try:
        with path.open('rb') as stream:
            for line in stream:
                try:
                    row=json.loads(line)
                except ValueError:
                    continue
                if isinstance(row,dict):
                    yield row
    except OSError:
        return


def totals(folder):
    counts=Counter()
    for event in events(folder/'controls.ndjson'):
        if event.get('key') in ('P','F'):
            counts[event['key']]+=1
    for row in events(folder/'decisions.ndjson'):
        if row.get('actor')=='auto':
            counts['auto']+=1
        elif row.get('actor')=='human':
            counts['human']+=1
            if len(row.get('options') or [])==1:
                counts['single']+=1
                continue
            hint=row.get('hint')
            if not row.get('options') or hint not in ('shown','hidden') or row.get('agreed') is None:
                hint='unknown'
            counts[hint]+=1
            if row.get('agreed') is True:
                counts[hint+'_agreed']+=1
    return counts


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
