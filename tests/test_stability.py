import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run_guard
from decision_stats import totals,lines
from run_receipt import classify, receipt, final_status
from project_paths import APP, PY


class StabilityTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def test_protect_log(self):
        log=self.root/'test.log'
        log.write_text('running')
        with run_guard.reserve(),patch.object(subprocess,'Popen') as pop:
            with self.assertRaises(BlockingIOError):
                run_guard.spawn([],self.root,log,'0')
            pop.assert_not_called()
        self.assertEqual(log.read_text(),'running')

    @unittest.skipUnless(PY.is_file(), "需要先在 Apotheosis 目录中运行 uv sync")
    def test_lock_transfers_to_venv_child(self):
        log=self.root/'test.log'
        code="""from run_guard import runner_lock,reserve
with runner_lock():
    try:
        with reserve(): raise AssertionError('lock lost')
    except BlockingIOError: print('protected')
"""
        child=run_guard.spawn([PY,'-X','utf8','-c',code],APP,log,'0')
        self.assertEqual(child.wait(timeout=15),0,log.read_text('utf8'))
        self.assertIn('protected',log.read_text('utf8'))
        with run_guard.reserve():
            pass

    def test_categories(self):
        d=self.root
        self.assertEqual(classify(d,1)[0],'setup')
        (d/'game.log').touch()
        self.assertEqual(classify(d,1)[0],'unknown')
        (d/'exit.json').write_text('0')
        self.assertEqual(classify(d,2)[0],'closed')
        (d/'exit.json').write_text('3221225477')
        self.assertEqual(classify(d,2)[0],'crash')
        (d/'exit.json').write_text('1')
        for obj,kind in [({'why':'the game left the run while you played','class':'manual'},'manual'),
                         ({'why':'divergence'},'agent'),({'ok':True,'outcome':'VICTORY'},'victory'),
                         ({'ok':True,'outcome':'DEATH'},'death')]:
            (d/'result.json').write_text(json.dumps(obj))
            self.assertEqual(classify(d,1)[0],kind)

    def test_sync_receipt(self):
        from types import SimpleNamespace
        session=self.root/'sessions'/'abc'
        out=self.root/'bridge'/'run1'
        for d in [session,out]:
            d.mkdir(parents=True)
        (session/'run.txt').write_text(str(out),'utf8')
        (out/'result.json').write_text('{"ok":true,"outcome":"VICTORY"}')
        env=dict(APO_SESSION=str(session),APO_PROFILE=str(self.root/'profile.json'))
        with patch('builtins.print') as output:
            self.assertEqual(receipt(env,3,SimpleNamespace(slot=1,limit=4),'同步失败','冲突'),3)
            status,warning=final_status(output.call_args.args[0])
        self.assertTrue(warning)
        self.assertIn('冲突',status)
        for d in (self.root,session,out):
            self.assertEqual(json.loads((d/'receipt.json').read_bytes())['sync'],'同步失败')

    def test_learning(self):
        rows=[dict(actor='auto'),dict(actor='human',hint='hidden',agreed=True,options=[1,2]),
              dict(actor='human',hint='shown',agreed=False,options=[1,2]),
              dict(actor='human',hint='hidden',agreed=True,options=[1]),dict(actor='human')]
        (self.root/'decisions.ndjson').write_text('\n'.join(map(json.dumps,rows))+'\n{')
        (self.root/'controls.ndjson').write_text('{"key":"P"}\n{"key":"F"}')
        c=totals(self.root)
        self.assertEqual([c[k] for k in ('P','F','human','hidden','hidden_agreed','single','shown','unknown')],[1,1,4,1,1,1,1,1])
        self.assertIn('100.0%',lines({},c,None)[1])
