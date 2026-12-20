import json
from pathlib import Path
import tempfile
import unittest

from battle_history import records, summary


class HistoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.runs = self.base/'Apotheosis/runs'

    def segment(self, n, outcome, parent=None):
        d = self.runs/'bridge'/f'desktop_{n}'
        d.mkdir(parents=True)
        job = dict(seed='ABC',ascension=1)
        if parent:
            job['resume'] = dict(run=str(parent))
        (d/'job.json').write_text(json.dumps(job))
        (d/'history.json').write_text(json.dumps(dict(environment='personal',auto=False,custom_seed=False)))
        if outcome:
            (d/'result.json').write_text(json.dumps(dict(ok=True,outcome=outcome,floor=56,heart_killed=outcome=='VICTORY')))
        return d

    def test_same_seed_distinct_starts(self):
        d = self.segment(1,'VICTORY')
        self.segment(2,'VICTORY',d)
        self.segment(3,'DEATH')
        self.segment(4,None)
        rows = records(self.base)
        self.assertEqual(len(rows),3)
        self.assertEqual(summary(rows),['2 局','1 胜  1 负','50.0%','1 次','56.0'])

    def test_retry_not_final_death(self):
        d = self.segment(1,'DEATH')
        self.segment(2,None,d)
        s = self.runs/'sessions/test'
        s.mkdir(parents=True)
        (s/'policy.json').write_text('{"policy":"battle"}')
        (s/'events.ndjson').write_text('{"event":"segment","run":"desktop_1"}\n{')
        row, = records(self.base)
        self.assertEqual(row['status'],'未结算')
        self.assertEqual(row['kind'],'练习')
        self.assertEqual(row['mode'],'辅助决策')
        self.assertEqual(summary([row])[2],'—')
