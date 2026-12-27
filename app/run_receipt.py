"""Small per-run receipts. A reporting failure never retries or cancels a writeback."""
import json
from datetime import datetime
from pathlib import Path
from personal import atomic
from supervisor import fault, read


def save(folder,name,data):
    try:
        atomic(folder/name,json.dumps(data,ensure_ascii=False,indent=2).encode('utf8'))
    except OSError as exc:
        print(f'[audit] 记录保存失败 {name} {exc}',flush=True)


def classify(out,code):
    result=read(out/'result.json',{})
    rc=read(out/'exit.json')
    why=str(result.get('why') or '')
    game=out/'game.log'
    if result.get('ok') and result.get('outcome')=='PRACTICE':
        return 'practice','练习完成'
    if result.get('ok') and result.get('outcome') in ('VICTORY','DEATH'):
        return ('victory','胜利') if result['outcome']=='VICTORY' else ('death','阵亡')
    if result.get('class')=='attach' and read(out/'job.json',{}).get('practice'):
        return 'attach','AI 无法恢复此局面，请尝试手动练习或选择其他起点'
    if (out/'timeout.flag').exists():
        return 'timeout','运行超时'
    if fault({}, {},rc)=='JVM crash':
        return 'crash','游戏进程崩溃'
    if (out/'requested.json').exists():
        return 'reload','主动读档'
    if result.get('class')=='manual' and 'left the run' in why:
        return 'manual','玩家操作期间离开对局' + ('（曾失去同步）' if 'lost track' in why else '')
    if (result.get('class')=='advisor' or fault(result,{},None)
            or 'exception' in why or 'lost track' in why):
        return 'agent','AI 异常或状态失同步'
    if not game.exists():
        return 'setup','游戏启动失败'
    if rc==0 and not result:
        return 'closed','游戏窗口已关闭，未结算'
    return 'unknown','非正常结束，原因待确认'


def receipt(env,code,personal=None,sync=None,reason='',files=None):
    session=Path(env['APO_SESSION']) if env.get('APO_SESSION') else None
    out=None
    if session:
        try:
            raw=(session/'run.txt').read_text('utf8').strip()
            if raw and Path(raw).parent==session.parent.parent/'bridge':
                out=Path(raw)
        except OSError:
            pass
    kind,label=classify(out,code) if out else ('setup','启动失败')
    data=dict(time=datetime.now().isoformat(timespec='seconds'),kind=kind,label=label,
              code=code,run=out.name if out else None,sync=sync or '不适用',
              reason=reason,files=files or [])
    if personal:
        data.update(slot=personal.slot,cap_before=personal.limit)
        save(Path(env['APO_PROFILE']).parent,'receipt.json',data)
    for folder in (out,session):
        if folder:
            save(folder,'receipt.json',data)
    print('[receipt] '+json.dumps(data,ensure_ascii=False),flush=True)
    return code


def final_status(text):
    for line in reversed(text.splitlines()):
        if not line.startswith('[receipt] '):
            continue
        try:
            r=json.loads(line[10:])
            status=r['label']
            if r.get('sync')!='不适用':
                status+=' · '+r['sync']
            if r.get('reason'):
                status+=' · '+r['reason'][:80]
            if '[stopped]' in text:
                status+=' · 请查看异常报告'
            return status, r['kind'] not in ('victory','death','practice','manual','closed') or r['sync']=='同步失败'
        except (KeyError,ValueError,TypeError):
            continue
    return None
