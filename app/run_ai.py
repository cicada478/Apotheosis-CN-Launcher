import os, sys, subprocess
import argparse, json, uuid
from personal import Profile
from run_guard import runner_lock
from run_receipt import receipt
from supervisor import supervise
from pathlib import Path

from project_paths import APP, BASE, ROOT, PY, PORTABLE

def launch(args):
    try:
        with runner_lock():
            return run_locked(args)
    except BlockingIOError as exc:
        if exc.errno is not None:
            raise
        print(exc,flush=True)
        return 4


def run_locked(args):
    args = list(args)
    def flag(name):
        if name in args:
            args.remove(name)
            return True
        return False
    drill = args[1:] if args[:1] == ["--drill"] else None
    if drill is not None:
        if len(drill)!=3:
            raise ValueError("无效练习参数")
        args = []
    personal = flag("--personal")
    steam = flag("--steam") or personal
    awards = flag("--achievements")
    sl=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    sl.add_argument("--sl",choices=("off","battle","global"),default="off")
    sl.add_argument("--sl-limit",type=int,choices=range(1,6),default=2)
    config,args=sl.parse_known_args(args)
    if config.sl!="off" and awards:
        raise SystemExit("主动 SL 练习局禁用成就")
    zh = not flag("--english")
    if awards and not personal:
        raise SystemExit("成就仅支持个人进度模式随机新局")
    env = os.environ.copy()
    for k in ("APO_SESSION","APO_PRACTICE","APO_HIDE_HINTS"):
        env.pop(k,None)
    env["APO_CUSTOM_SEED"]=str(int(any(a=="--seed" or a.startswith("--seed=") for a in args)))
    env["PYTHONPATH"]=str(APP)+os.pathsep+env.get("PYTHONPATH","")
    env.pop("APO_PROFILE",None)
    env["APO_PERSONAL_RANDOM"]="0"
    env.update(PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", APO_ZH=str(int(zh)),
               APO_STEAM=str(int(steam)), APO_AWARDS=str(int(awards)),
               SELFSTS_GAME_DIR=str(ROOT / ("bridge-steam" if steam else "bridge-game")),
               SELFSTS_MOD_JAR=str(BASE / "mods/BridgeLocal.jar"))
    env["PATH"] = str(BASE / ".tools/bin") + os.pathsep + env["PATH"]
    def call(*parts):
        return subprocess.call([str(PY), "-X", "utf8", "-u", *parts], env=env, cwd=ROOT)
    # Only preflight is repeatable. Never retry a game, a save sync or an achievement.
    setup = ("setup_game.py", "--mods", "../mods", "--mods", "../lib")
    if PORTABLE:
        # Keep the game selected at startup, including non-standard Steam libraries.
        config_path = ROOT / "game.json"
        game = Path(json.loads(config_path.read_bytes())["game_jar"]).parent
        env["SELFSTS_GAME_JSON"] = str(config_path)
        setup += ("--game", str(game))
    if call(*setup):
        import time
        print("[setup] 首次环境检查未通过，1 秒后重新检查。", flush=True)
        time.sleep(1)
        if call(*setup):
            return receipt(env,1,reason="环境检查失败")
    if drill is not None:
        from practice import run
        try:
            code = run(ROOT, *drill, env, call)
        except (ValueError, OSError) as exc:
            return receipt(env, 1, reason=str(exc))
        return receipt(env, code, sync="独立练习，未同步")
    if not personal:
        code=supervise(ROOT,env,args,call,config.sl,config.sl_limit)
        return receipt(env,code)
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for arg in ("seed","window","delay","timeout","name"):
        parser.add_argument("--"+arg)
    parser.add_argument("--ascension",type=int)
    parser.add_argument("--slot",type=int)
    parser.add_argument("--advise",action="store_true")
    parser.add_argument("--preview",action="store_true")
    opt=parser.parse_args(args)
    p=Profile()
    if opt.slot is not None and opt.slot!=p.slot:
        raise SystemExit("存档槽已切换，请重新启动")
    level=p.limit if opt.ascension is None else opt.ascension
    if not 0<=level<=p.limit:
        raise SystemExit(f"当前存档最高进阶 {p.limit}，请重新选择")
    preview=opt.preview or opt.seed is not None or config.sl!="off"
    if awards and preview:
        raise SystemExit("指定种子或测试局不支持成就")
    backup_id = uuid.uuid4().hex
    session = BASE / "个人进度" / backup_id
    p.snapshot(session/"backup")
    profile=session/"profile.json"
    profile.write_text(json.dumps(p.data,ensure_ascii=False),"utf8")
    env.update(APO_PROFILE=str(profile), SELFSTS_GAME_DIR=str(session/"game"),
               APO_PERSONAL_RANDOM=str(int(opt.seed is None)))
    args=["--name","desktop","--ascension",str(level),"--recover"]
    for arg in ("seed","window","delay","timeout"):
        if getattr(opt,arg) is not None:
            args.extend(["--"+arg,getattr(opt,arg)])
    if opt.advise: args.append("--advise")
    if not p.heart: args.append("--act3-only")
    print(f"存档槽 {p.slot+1}，最高进阶 {p.limit}，备份编号 {backup_id}", flush=True)
    code=supervise(ROOT,env,args,call,config.sl,config.sl_limit)
    if code or preview:
        print("[personal] 本局未写回原档")
        return receipt(env,code,p,"练习局未同步" if preview else "未正常完成，未同步")
    try:
        out=Path(Path(env["APO_PROFILE"]).with_suffix(".out").read_text("utf8"))
        applied=p.sync(out,level,awards,session/"game")
        print("[personal] 已同步个人进度",applied)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        reason = "读写存档失败" if isinstance(exc, OSError) else str(exc)
        print("[personal] 未同步，请查看备份", reason)
        return receipt(env,3,p,"同步失败",reason)
    return receipt(env,0,p,"已同步个人进度",files=applied)

if __name__ == "__main__":
    sys.exit(launch(sys.argv[1:]))
