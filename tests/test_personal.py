import io, json, unittest, tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from personal import Profile, cap, atomic
from run_ai import launch

def save(path,obj):
    path.write_text(json.dumps(obj),"utf8")

class ProgressTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.pref=self.root/"preferences"
        self.pref.mkdir()
        save(self.pref/"STSSaveSlots",{"DEFAULT_SLOT":"1"})
        save(self.pref/"1_STSPlayer",{"name":"test"})
        save(self.pref/"1_STSDataVagabond",{"LOSE_COUNT":"3"})
        save(self.pref/"STSDataVagabond",{"ASCENSION_LEVEL":"20"})
        self.p=Profile(self.root)
        self.p.snapshot(self.root/"backup")
        self.run=self.root/"game"
        (self.run/"preferences").mkdir(parents=True)
        for k,data in self.p.data.items():
            save(self.run/"preferences"/k,data)
        self.stats=self.run/"preferences/STSDataVagabond"
        save(self.stats,{"WIN_COUNT":"1","LOSE_COUNT":"3"})
        save(self.run/"preferences/STSPlayer",{"IRONCLAD_WIN":"true","name":"bot"})
        save(self.root/"result.json",{"ok":True,"outcome":"VICTORY"})
        (self.root/"game.log").write_text("Steam API initialized successfully")

    def commit(self):
        return self.p.sync(self.root,0,False,self.run)

    def test_first_win(self):
        self.assertEqual(self.p.limit,0)
        self.commit()
        new=Profile(self.root)
        self.assertEqual(new.limit,1)
        self.assertEqual(new.data["STSPlayer"]["name"],"test")
        self.assertEqual(cap({"ASCENSION_LEVEL":"17","LAST_ASCENSION_LEVEL":"2"}),17)
        self.assertEqual(cap({"ASCENSION_LEVEL":"20"}),20)
        self.assertEqual(json.loads((self.pref/"STSDataVagabond").read_bytes())["ASCENSION_LEVEL"],"20")

    def test_counter_must_match_result(self):
        save(self.stats,{"WIN_COUNT":"0","LOSE_COUNT":"4","ASCENSION_LEVEL":"1"})
        with self.assertRaises(ValueError): self.commit()
        save(self.root/"result.json",{"ok":True,"outcome":"DEATH"})
        with self.assertRaises(ValueError): self.commit()
        save(self.stats,{"WIN_COUNT":"0","LOSE_COUNT":"4","ASCENSION_LEVEL":"0"})
        self.commit()
        self.assertEqual(Profile(self.root).limit,0)

    def test_unknown_outcome(self):
        save(self.root/"result.json",{"ok":True,"outcome":"UNKNOWN"})
        with self.assertRaises(ValueError): self.commit()

    def test_external_change(self):
        save(self.pref/"1_STSPlayer",{"name":"new"})
        with self.assertRaises(ValueError): self.commit()
        self.assertEqual(Profile(self.root).limit,0)

    def test_bad_results(self):
        save(self.stats,{"WIN_COUNT":"1","LOSE_COUNT":"3","ASCENSION_LEVEL":"20"})
        with self.assertRaises(ValueError): self.commit()
        save(self.root/"result.json",{"ok":False})
        with self.assertRaises(ValueError): self.commit()
        self.assertEqual(Profile(self.root).original,self.p.original)

    def test_rollback(self):
        def fail(path,raw):
            if path.name.endswith("STSPlayer"): raise OSError("busy")
            atomic(path,raw)
        with patch('personal.atomic',fail),self.assertRaises(OSError): self.commit()
        self.assertEqual(Profile(self.root).original,self.p.original)

    def test_backup_log_uses_id_without_local_path(self):
        log = io.StringIO()
        with patch('run_ai.BASE', self.root), patch('run_ai.Profile', return_value=self.p), \
                patch('run_ai.subprocess.call', return_value=0), patch('run_ai.supervise', return_value=0), \
                redirect_stdout(log):
            # A missing output pointer forces a sync error without touching the original game.
            self.assertEqual(launch(['--personal']), 3)
        backup, = (self.root / '个人进度').iterdir()
        self.assertIn(backup.name, log.getvalue())
        self.assertNotIn(str(self.root), log.getvalue())
        self.assertNotIn(str(self.root), (backup / 'receipt.json').read_text('utf8'))

    def test_options(self):
        with patch("run_ai.Profile",return_value=self.p),patch("run_ai.subprocess.call",return_value=0):
            for args in (["--personal","--ascension","1"],["--personal","--seed","ABC","--achievements"],
                         ["--steam","--achievements"],["--achievements"]):
                with self.assertRaises(SystemExit): launch(args)
            for mode in ([],["--steam"]):
                for control in ([],["--advise"]):
                    self.assertEqual(launch(mode+control),0)

if __name__=="__main__": unittest.main()
