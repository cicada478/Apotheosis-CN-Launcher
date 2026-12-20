import sys, unittest, tempfile, json, hashlib
from pathlib import Path
from unittest.mock import patch
from supervisor import supervise, fault, checked,read,approve_request,session_from_log
upstream = Path(__file__).resolve().parents[1] / "Apotheosis/python"
has_bridge = (upstream / "sts_bridge").is_dir()
if has_bridge:
    sys.path.insert(0, str(upstream))
    from sts_bridge.continuity import repair_overlay, repair_hint, at_repair_point
from recovery_info import heartbeat, incident

def put(p,obj):
    p.write_text(json.dumps(obj),"utf8")

class Recovery(unittest.TestCase):
    @unittest.skipUnless(has_bridge, "需要先获取 Apotheosis 并应用补丁")
    def test_overlay(self):
        offered=dict(screen_type="BOSS_REWARD",seed=44,act=2,floor=34,selfsts={"autoplay":True},
                     relics=[],screen_state={"relics":[{"id":"Runic Dome"},{"id":"Fusion Hammer"},{"id":"Black Star"}]})
        overlay={**offered,"screen_type":"MAP","screen_state":{}}
        def msg(g): return dict(game_state=g,available_commands=["wait","return","choose"])
        class Link:
            def send(self,c): cmds.append(c)
            def recv(self): return next(replies)
            def log(self,t): pass
        changed={**offered,"screen_state":{"relics":list(reversed(offered["screen_state"]["relics"]))}}
        for state,after,expected in (
                (overlay,offered,["wait 18","return","wait 12","choose 1"]),
                (overlay,changed,["wait 18","return","wait 12"]),
                ({**overlay,"floor":35},offered,[]),
                ({**overlay,"relics":[{"id":"Fusion Hammer"}]},offered,[]),
                ({**overlay,"selfsts":{"autoplay":False}},offered,[])):
            cmds=[]
            replies=iter([msg(overlay),msg(after),msg(after),msg({})])
            repair_overlay(offered,"choose 1",msg(state),Link())
            self.assertEqual(cmds,expected)

    def test_fault(self):
        self.assertIsNone(fault({}, {},0))
        self.assertIsNone(fault({"why":"divergence","outcome":"DEATH"}, {},1))
        self.assertIsNone(fault({"why":"divergence"}, {"current_hp":0},1))
        self.assertEqual(fault({}, {},-1073741819),"JVM crash")

    def chain(self,results,policy="off",bad=False,human=False,details=False):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root=Path(t.name)
        env={}
        calls=[]
        self.hints=[]
        def game(*args):
            calls.append(args)
            self.hints.append(env.get("APO_REPAIR_HINT"))
            self.session=Path(env["APO_SESSION"])
            d=root/"runs/bridge"/str(len(calls))
            (d/"saves").mkdir(parents=True)
            (Path(env["APO_SESSION"])/"run.txt").write_text(str(d),"utf8")
            put(d/"job.json",{"seed":"T","ascension":0})
            put(d/"messages.ndjson",{"from_game":{"game_state":{"floor":34,"selfsts":{"autoplay":not human}}}})
            if details:
                messages=[{"from_game":{"game_state":{"floor":34,"screen_type":"EVENT","screen_state":{"event_id":"The Library"}}}},
                          {"to_game":"choose 0"},{"to_game":"wait 12"},
                          {"from_game":{"game_state":{"floor":34,"screen_type":"GRID","selfsts":{"autoplay":not human}}}}]
                (d/"messages.ndjson").write_text("\n".join(map(json.dumps,messages)),"utf8")
            entries=[]
            for floor in (33,34):
                f=str(floor)+".autosave"
                (d/"saves"/f).write_bytes(b"a")
                entries.append({"file":f,"kind":"enter","class":"IRONCLAD","room":"MonsterRoom",
                    "floor":floor,"seed":"T","ascension":0,"final_act":False,
                    "sha256":"bad" if bad else hashlib.sha256(b"a").hexdigest()})
            put(d/"saves/index.json",entries)
            r=results[len(calls)-1]
            put(d/"result.json",r)
            return 0 if r.get("ok") else 1
        with patch("supervisor.time.sleep"):
            supervise(root,env,[],game,policy)
        return calls

    def test_log_contains_only_relative_run_id(self):
        from contextlib import redirect_stdout
        from io import StringIO
        log = StringIO()
        with redirect_stdout(log):
            self.chain([{"ok": True, "outcome": "VICTORY"}])
        root = self.session.parents[2]
        self.assertNotIn(str(root), log.getvalue())
        self.assertEqual(session_from_log(root, log.getvalue()), self.session)

    @unittest.skipUnless(has_bridge, "需要先获取 Apotheosis 并应用补丁")
    def test_repeat_stop_and_hints(self):
        error={"why":"divergence","diffs":["grid: choices differ"]}
        self.assertEqual(len(self.chain([error]*3,details=True)),2)
        self.assertIsNone(self.hints[0])
        self.assertNotIn("command",json.loads(self.hints[1]))
        report=(self.session/"异常报告.txt").read_text("utf8")
        self.assertIn("图书馆",report)
        self.assertIn("已停止重复读档",report)
        with patch.dict("os.environ",APO_SESSION=str(self.session),APO_REPAIR_HINT=self.hints[1]):
            job={"seed":"T","resume":{"floor":34}}
            hint=repair_hint(job)
            self.assertFalse(repair_hint({**job,"seed":"other"}))
            gs={"screen_type":"EVENT","floor":34,"screen_state":{"event_id":"The Library"},"selfsts":{"autoplay":True}}
            self.assertTrue(at_repair_point(hint,{"game_state":gs}))
            for changed in ({"floor":35},{"screen_type":"MAP"},{"selfsts":{"autoplay":False}},{"screen_state":{}}):
                self.assertFalse(at_repair_point(hint,{"game_state":{**gs,**changed}}))

    def test_human_recovery_and_distinct_faults(self):
        a={"why":"divergence","diffs":["grid: mismatch"]}
        b={"why":"divergence","diffs":["deck: mismatch"]}
        self.assertEqual(len(self.chain([a,b,{"ok":True}],human=True,details=True)),3)
        self.assertFalse(any(self.hints))

    def test_idle_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            path=out/"messages.ndjson"
            for auto in (False,True):
                put(path,{"from_game":{"game_state":{"selfsts":{"autoplay":auto}}}})
                start=path.stat().st_mtime
                self.assertFalse(heartbeat(out,start+89))
                self.assertEqual(bool(heartbeat(out,start+91)),auto)
            put(out/"result.json",{"ok":True})
            self.assertFalse(heartbeat(out,start+200))

    def test_actual_faults(self):
        root=Path(__file__).resolve().parents[1]/"Apotheosis/runs/bridge"
        from supervisor import last_state
        keys=[]
        for suffix in ("8431","8873","8901","9039","9368"):
            d=root/("desktop_179758"+suffix)
            if not (d/"result.json").exists(): self.skipTest("archived logs absent")
            keys.append(incident(d,read(d/"result.json"),last_state(d/"messages.ndjson"),"divergence")["signature"])
        self.assertEqual(len(set(keys[:3])),1)
        self.assertEqual(len(set(keys[3:])),1)
        self.assertNotEqual(keys[0],keys[-1])

    def test_retry(self):
        error={"why":"divergence"}
        calls=self.chain([error,{"ok":True,"outcome":"VICTORY"}],human=True)
        self.assertIn("--advise",calls[-1])
        self.assertIn("34",calls[-1])
        self.assertEqual(len(self.chain([error]*3)),3)
        self.assertEqual(len(self.chain([error],bad=True)),1)
        self.assertEqual(len(self.chain([{"ok":True,"outcome":"DEATH"}])),1)

    def test_sl_policy(self):
        loss={"ok":True,"outcome":"DEATH"}
        win={"ok":True,"outcome":"VICTORY"}
        for mode,floor in (("battle","34"),("global","33")):
            self.assertEqual(len(self.chain([win],mode)),1)
            self.assertEqual(len(self.chain([loss],mode,human=True)),1)
            self.assertEqual(len(self.chain([loss]*3,mode)),3)
            calls=self.chain([loss,win],mode)
            self.assertIn(floor,calls[1])

    def test_actual_checkpoint(self):
        root=Path(__file__).resolve().parents[1]/"Apotheosis/runs/bridge/continued_1797578294"
        if not root.is_dir(): self.skipTest("archived local run absent")
        entries=read(root/"saves/index.json")
        self.assertTrue(checked(root,entries[-1],read(root/"job.json")))
        with tempfile.TemporaryDirectory() as tmp:
            import shutil
            session=Path(tmp)
            out=session/"mock"
            (out/"saves").mkdir(parents=True)
            put(out/"job.json",read(root/"job.json"))
            put(out/"saves/index.json",entries)
            shutil.copyfile(root/"saves"/entries[-1]["file"],out/"saves"/entries[-1]["file"])
            put(out/"messages.ndjson",{"from_game":{"game_state":{"floor":34}}})
            for strategy,valid in (("off",False),("battle",False),("global",True)):
                put(session/"policy.json",dict(policy=strategy,remaining=1))
                put(session/"request.json",dict(run="mock",floor=34))
                self.assertEqual(approve_request(out,session),valid)
            self.assertEqual(read(out/"requested.json")["floor"],34)

if __name__=="__main__": unittest.main()
