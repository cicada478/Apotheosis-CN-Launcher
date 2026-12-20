"""Copy the selected Steam slot to a fresh bridge directory. Never touch saves/."""
import json
import os
import tempfile
from pathlib import Path

from project_paths import BASE
TRACK = ("STSDataVagabond", "STSPlayer", "STSUnlockProgress", "STSUnlocks",
         "STSSeenCards", "STSSeenRelics", "STSSeenBosses", "STSAchievements")
SLOTS = "STSSaveSlots"

def game_root():
    return Path(json.loads((BASE/"Apotheosis/game.json").read_text("utf-8"))["game_jar"]).parent

def decode(raw):
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("存档格式异常")
    return data

def cap(stats):
    level = int(stats.get("ASCENSION_LEVEL", 1 if int(stats.get("WIN_COUNT",0)) else 0))
    if not 0 <= level <= 20:
        raise ValueError("进阶数值异常")
    return level

class Profile:
    def __init__(self, game=None):
        self.folder = (game or game_root())/"preferences"
        slots = (self.folder/SLOTS).read_bytes()
        self.slot = int(decode(slots).get("DEFAULT_SLOT",0))
        if self.slot not in range(3):
            raise ValueError("未知存档槽")
        self.prefix = f"{self.slot}_" if self.slot else ""
        self.original = {SLOTS:slots}
        self.data = {}
        for name in TRACK:
            key = self.prefix + name
            p = self.folder/key
            raw = p.read_bytes() if p.exists() else None
            self.original[key] = raw
            self.data[name] = decode(raw) if raw is not None else {}
        if not self.data["STSPlayer"]:
            raise ValueError("原版存档尚未初始化")
        self.limit = cap(self.data["STSDataVagabond"])
        self.heart = all(str(self.data["STSPlayer"].get(k+"_WIN")).lower()=="true"
                         for k in ("IRONCLAD","THE_SILENT","DEFECT"))

    def snapshot(self, directory):
        directory.mkdir(parents=True)
        for k,raw in self.original.items():
            if raw is not None:
                (directory/k).write_bytes(raw)
        (directory/"slot.json").write_text(json.dumps({"slot":self.slot,"cap":self.limit,
            "missing":[k for k,v in self.original.items() if v is None]}),"utf-8")

    def sync(self, directory, level, awards, run):
        result = json.loads((directory/"result.json").read_text("utf8"))
        if result.get("ok") is not True or result.get("outcome") not in ("VICTORY","DEATH"):
            raise ValueError("未正常结算")
        if "Steam API initialized successfully" not in (directory/"game.log").read_text("utf8",errors="replace"):
            raise ValueError("Steam 未连接")
        changes = {}
        for name in TRACK:
            if name == "STSAchievements" and not awards:
                continue
            current = decode((run/"preferences"/name).read_bytes())
            before = self.data[name]
            if name == "STSPlayer":
                current = {**before, **{k:v for k,v in current.items() if k in
                    ("IRONCLAD_WIN","IRONCLAD_SPIRITS","DMG_DEALT","NOTE_CARD","NOTE_UPGRADE")}}
            if not before.keys() <= current.keys():
                raise ValueError("进度字段丢失，停止写回")
            if name == "STSDataVagabond":
                delta = {k:int(current.get(k,0))-int(before.get(k,0)) for k in ("WIN_COUNT","LOSE_COUNT")}
                win = result["outcome"] == "VICTORY"
                if delta != {"WIN_COUNT":int(win),"LOSE_COUNT":int(not win)}:
                    raise ValueError("胜负计数与本局结算不符，停止写回")
                if not 0 <= level <= self.limit or not self.limit <= cap(current) <= min(20,self.limit+int(win and level==self.limit)):
                    raise ValueError("进阶变化异常")
            if current != before:
                changes[self.prefix+name] = json.dumps(current,ensure_ascii=False,indent=2).encode("utf8")
        if Profile(self.folder.parent).original != self.original:
            raise ValueError("原版进度已变化，已保留副本，不覆盖")
        applied = []
        try:
            for name,raw in changes.items():
                path = self.folder/name
                if (path.read_bytes() if path.exists() else None) != self.original[name]:
                    raise ValueError("原档冲突")
                atomic(path,raw)
                applied.append(name)
        except Exception:
            for name in reversed(applied):
                p = self.folder/name
                if p.read_bytes() == changes[name]:
                    if self.original[name] is None:
                        p.unlink()
                    else:
                        atomic(p,self.original[name])
            raise
        return applied

def atomic(path,raw):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(raw)
    try:
        os.replace(f.name,path)
    finally:
        Path(f.name).unlink(missing_ok=True)
