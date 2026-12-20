"""Compact incident reports. Never replay old commands or feed stale RNG into a run."""
import hashlib
import json
import time


def tail(path, size=512_000):
    try:
        with path.open("rb") as f:
            f.seek(max(0, path.stat().st_size-size))
            lines=f.read().splitlines()
    except OSError:
        return
    for line in reversed(lines):
        try:
            item=json.loads(line)
        except (ValueError,UnicodeError):
            continue
        if isinstance(item,dict):
            yield item


def incident(out, result, game, why):
    ss=game.get("screen_state") or {}
    previous={}
    for item in tail(out/"messages.ndjson",2_000_000):
        cmd=item.get("to_game","")
        if cmd and not cmd.startswith(("wait","state")):
            previous["command"]=cmd
        elif "command" in previous:
            g=(item.get("from_game") or {}).get("game_state") or {}
            if g:
                if g.get("floor")==game.get("floor"):
                    previous.update(screen=g.get("screen_type"),event=(g.get("screen_state") or {}).get("event_id"),
                                    turn=(g.get("combat_state") or {}).get("turn"))
                break
    reason=next((i.get("why") for i in tail(out/"recover.ndjson") if
                 i.get("event") in ("unsupported","failed") and i.get("decision")==result.get("decisions")),None)
    cards=ss.get("cards") or ss.get("relics") or []
    actual=[c.get("id") for c in cards if isinstance(c,dict)][:50]
    diffs=[str(x)[:480] for x in (result.get("diffs") or [])[:5]]
    event=ss.get("event_id") or previous.get("event")
    screen=game.get("screen_type")
    title={"The Library":"图书馆选牌","Drug Dealer":"药贩事件"}.get(event)
    title=title or {"GRID":"卡牌选择","BOSS_REWARD":"首领遗物","EVENT":"事件对话",
                    "SHOP_SCREEN":"商店","CARD_REWARD":"战斗选牌" if game.get("combat_state") else "卡牌奖励",
                    "MAP":"地图"}.get(screen,"游戏状态")
    label={"JVM crash":"游戏进程崩溃","agent exception":"AI 程序异常"}.get(why,title+"不同步")
    key=[game.get("floor"),screen,event,result.get("engine_kind"),previous,actual,
         [d.partition(":")[0] for d in diffs],why]
    signature=hashlib.sha256(json.dumps(key,sort_keys=True).encode()).hexdigest()[:16]
    return dict(run=out.name,floor=game.get("floor"),screen=screen,event=event,label=label,
                reason=why,detail=str(reason or "")[:300],previous=previous,actual=actual,diffs=diffs,
                signature=signature)


def report(session, info, action):
    with (session/"异常报告.txt").open("a",encoding="utf8") as f:
        f.write(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')}  第 {info['floor']} 层  {info['label']}\n")
        f.write(f"处理方式  {action}\n对局目录  {info['run']}    故障编号  {info['signature']}\n")
        f.write(f"最后界面  {info['screen']}    事件  {info['event'] or '无'}\n")
        f.write(f"触发前  {info['previous']}\n原因  {info['reason']}  {info['detail']}\n")
        if info["actual"]:
            f.write("实机候选  "+", ".join(map(str,info["actual"]))+"\n")
        for line in info["diffs"]:
            f.write("差异  "+line+"\n")


def heartbeat(out, now=None):
    """Return a warning only. Hand control, delays and OS pauses are not crashes."""
    path=out/"messages.ndjson"
    try:
        elapsed=(time.time() if now is None else now)-path.stat().st_mtime
        if elapsed<90 or (out/"result.json").exists():
            return ""
    except OSError:
        return ""
    for item in tail(path):
        game=(item.get("from_game") or {}).get("game_state") or {}
        if game:
            if (game.get("selfsts") or {}).get("autoplay") is True and game.get("screen_type")!="GAME_OVER":
                return f"已 {int(elapsed)} 秒无通信，请检查游戏窗口；未强制读档"
            return ""
    return ""
