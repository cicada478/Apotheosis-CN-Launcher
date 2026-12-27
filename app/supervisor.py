"""One bounded chain of launches. An exit code alone never authorizes a reload."""
import hashlib
import json
import re
from pathlib import Path
import time
import uuid
from recovery_info import incident, report

def session_from_log(root, text):
    """Resolve new run IDs and legacy paths only inside this project's sessions."""
    markers = re.findall(r"^\[(run-id|session)\] ([^\r\n]+)", text, re.MULTILINE)
    if not markers:
        return None
    kind, value = markers[-1]
    run_id = Path(value).name if kind == "session" else value
    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        return None
    return root / "runs/sessions" / run_id


def read(path,default=None):
    try:
        return json.loads(path.read_bytes())
    except (OSError,ValueError):
        return default

def last_state(path):
    if not path.is_file():
        return {}
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-2_000_000))
        for line in reversed(f.readlines()):
            try:
                state=json.loads(line).get("from_game",{}).get("game_state")
                if state: return state
            except (ValueError,AttributeError):
                pass
    return {}

def fault(result,game,exitcode):
    if (game.get("screen_type")=="GAME_OVER" or result.get("outcome") in ("DEATH","VICTORY","TRUNCATED")
        or result.get("ok") or game.get("current_hp",1)<=0):
        return None
    why=result.get("why","")
    if why.startswith(("divergence","agent exception","the game's state","untranslatable input","the env's RNG")):
        return why
    # Fatal VM errors, signals and Windows exceptions. X, cancellation and ordinary exits stay closed.
    if isinstance(exitcode,int) and (exitcode in (-11,-6,134,139) or
            exitcode & 0xffffffff in (0xc0000005,0xc0000409,0xc0000374,0xc000001d)):
        return "JVM crash"
    return None

def checked(out,entry,job):
    try:
        path=out/"saves"/entry["file"]
        return (path.parent==out/"saves" and path.name==entry["file"] and path.is_file()
                and entry["seed"]==job["seed"] and entry["ascension"]==job["ascension"]
                and entry.get("class")=="IRONCLAD" and bool(entry["final_act"])==bool(job.get("final_act"))
                and hashlib.sha256(path.read_bytes()).hexdigest()==entry["sha256"])
    except (KeyError,TypeError,OSError):
        return False

def target(entries,floor,policy,requested=None):
    rooms={e["floor"]:e for e in reversed(entries) if e.get("kind")=="enter" and 0<e["floor"]<=floor}
    if policy=="battle":
        e=rooms.get(floor)
        if e and e["room"] in ("MonsterRoom","MonsterRoomElite","MonsterRoomBoss") and requested in (None,floor):
            return e
    if policy=="global":
        if requested is not None: return rooms.get(requested)
        return rooms.get(max((n for n in rooms if n<floor),default=floor))

def approve_request(out,session):
    path=session/"request.json"
    data=read(path,{})
    path.unlink(missing_ok=True)
    if data.get("run")!=out.name: return False
    state=last_state(out/"messages.ndjson")
    if state.get("screen_type")=="GAME_OVER" or not state.get("floor"): return False
    cfg=read(session/"policy.json",{})
    if cfg.get("remaining",0)<1: return False
    e=target(read(out/"saves/index.json",[]),state["floor"],cfg.get("policy"),data.get("floor"))
    if not e or not checked(out,e,read(out/"job.json")): return False
    if cfg.get("personal") and not read(session/(e["sha256"]+".json")): return False
    (out/"requested.json").write_text(json.dumps({"floor":e["floor"]}),"utf8")
    return True

def supervise(root,env,args,call,policy="off",limit=2):
    run_id = uuid.uuid4().hex
    session = root / "runs/sessions" / run_id
    session.mkdir(parents=True)
    env.update(APO_SESSION=str(session),APO_VARIANT="0")
    args=list(args)
    if "--no-recover" not in args and "--recover" not in args:
        args.append("--recover")
    settings=[]
    for key in ("--window","--delay","--fps","--timeout"):
        if key in args:
            i=args.index(key)
            settings+=args[i:i+2]
    was_human="--advise" in args
    faults={}
    attempted=set()
    active=0
    pointer=session/"run.txt"
    def note(kind,**kw):
        event=dict(event=kind,**kw)
        with (session/"events.ndjson").open("a",encoding="utf8") as f:
            print(json.dumps(event,ensure_ascii=False),file=f)
        print(f"[{kind}] {kw}",flush=True)
    print(f"[run-id] {run_id}", flush=True)
    while True:
        (session/"policy.json").write_text(json.dumps(dict(policy=policy,remaining=limit-active,
            personal=bool(env.get("APO_PROFILE")))),"utf8")
        pointer.write_text("",encoding="utf8")
        code=call("-m","sts_bridge.play",*args)
        value=pointer.read_text("utf8")
        if not value: return code
        out=Path(value)
        if out.parent!=root/"runs/bridge": return 2
        # Aggregate once after this game process has released its log files.
        from decision_stats import totals
        from run_receipt import save
        if (out/"decisions.ndjson").exists() or (out/"controls.ndjson").exists():
            save(out,"decision_stats.json",dict(totals(out)))
        result=read(out/"result.json",{})
        job=read(out/"job.json",{})
        game=last_state(out/"messages.ndjson")
        why=fault(result,game,read(out/"exit.json"))
        env.pop("APO_REPAIR_HINT",None)
        info=incident(out,result,game,why) if why else None
        if "autoplay" in (game.get("selfsts") or {}):
            was_human=not game["selfsts"]["autoplay"]
        entries=read(out/"saves/index.json",[])
        def stop(reason):
            if info:
                report(session,info,"停止并保留现场："+reason)
            note("stopped",reason=reason,run=out.name)
            print("已停止，保留现场",out,flush=True)
            return code or 2
        requested=read(out/"requested.json",{}).get("floor")
        proactive=policy!="off" and active<limit and (requested is not None or
            (result.get("outcome")=="DEATH" and not was_human))
        note("segment",run=out.name,status=result.get("outcome") or result.get("why") or code,
             recovery_loads=sum(faults.values()),active_loads=active)
        # A drill is one attempt. Never relaunch it as a normal game on failure.
        if env.get("APO_PRACTICE"):
            return code
        if not why and not proactive:
            return code
        floor=game.get("floor") or result.get("floor")
        if not floor or not job or not entries:
            return stop("没有可验证的同层存档")
        if proactive:
            entry=target(entries,floor,policy,requested)
            if not entry: return stop("缺少可用的主动 SL 存档")
            floor=entry["floor"]
        else:
            same=[e for e in entries if e.get("floor")==floor and e.get("kind") in ("enter","after_fight")]
            if not same or max(e["floor"] for e in entries)!=floor:
                return stop("存档楼层不匹配")
            entry=next((e for e in same if e["kind"]=="after_fight"),same[0])
            if info["signature"] in attempted:
                return stop("同层相同异常再次出现，已停止重复读档")
            if faults.get(floor,0)>=2 or sum(faults.values())>=6:
                return stop("异常重试达到上限")
        if not checked(out,entry,job): return stop("存档校验失败")
        if env.get("APO_PROFILE"):
            snapshot=session/(entry["sha256"]+".json")
            if not read(snapshot): return stop("缺少对应个人进度快照")
            resume_profile=Path(env["APO_PROFILE"]).parent/"resume_profile.json"
            resume_profile.write_bytes(snapshot.read_bytes())
            env["APO_PROFILE"]=str(resume_profile)
        if proactive:
            active+=1
            env["APO_VARIANT"]=str(active)
            env["APO_VARIANT_FLOOR"]=str(floor)
            note("active_sl",floor=floor,reason="manual" if requested else "death",run=out.name,attempt=active)
        else:
            env["APO_VARIANT"]="0"
            if info["screen"] and (info["diffs"] or info["detail"]):
                attempted.add(info["signature"])
            report(session,info,"校验通过，从同层恢复；自动模式下尝试重新读取实机状态")
            (out/"incident.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),"utf8")
            if not was_human and job.get("mode","shadow")=="shadow" and info["previous"].get("screen"):
                env["APO_REPAIR_HINT"]=json.dumps(dict(floor=floor,seed=job["seed"],
                    **{k:v for k,v in info["previous"].items() if k!="command"}))
            note("diagnosis",floor=floor,label=info["label"],signature=info["signature"])
            faults[floor]=faults.get(floor,0)+1
            note("recovery",floor=floor,reason=why,run=out.name,attempt=faults[floor])
        args=["--resume",str(out),"--floor",str(floor),"--name","desktop","--recover",*settings]
        if entry["kind"]=="after_fight": args.append("--after-fight")
        if was_human: args.append("--advise")
        time.sleep(1.2)
