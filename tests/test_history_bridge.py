import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from history_bridge import History, Catalog, bh


class HistoryBridgeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.object(Catalog, '__init__', return_value=None):
            self.h = History(Path(tmp.name))
        self.h.art.cards = {'Strike_R': {'NAME':'打击','DESCRIPTION':'造成 !D! 点伤害。'}}
        self.h.art.portraits = {}
        self.h.art.icons = {}
        self.h.art.relics = {}
        self.base = dict(op='list',page=0,filters=[0]*5)
        record = dict(env='独立模式',mode='自动游玩',asc=2,kind='随机',floor=8)
        for key,status in [('win','击杀心脏'),('loss','阵亡'),('other','未结算')]:
            self.h.rows[key] = dict(record,key=key,status=status)
            self.h.cache[key] = (dict(deck=[],relics=[],gold=0),{})
        self.h.rows['loss']['kind'] = '练习'

    def test_filters_and_career(self):
        self.assertEqual(self.h.query(self.base)['summary'],bh.summary(list(self.h.rows.values())))
        data = self.h.query(dict(self.base,page=1,filters=[0,0,0,0,1]))
        self.assertEqual(len(data['rows']),3)
        self.assertEqual(data['career']['levels'],[['A2',1,0,1]])
        data = self.h.query(dict(self.base,filters=[3,1,3,1,2]))
        self.assertEqual([r['key'] for r in data['rows']],['win'])
        self.assertEqual(data['detail']['floors'],[])
        self.assertIsNone(self.h.query(dict(self.base,page=1,filters=[0,0,0,0,5]))['career'])

    def test_pins_round_trip(self):
        self.h.pins.write_text('{"legacy":true}')
        q = dict(self.base,page=2,op='favorite',key='win')
        self.assertTrue(self.h.query(q)['rows'][0]['fav'])
        self.assertFalse(self.h.query(dict(self.base,page=2,filters=[0,0,0,2,0]))['rows'])
        self.assertFalse(self.h.query(q)['rows'])
        self.assertEqual(json.loads(self.h.pins.read_bytes()),{'legacy':True})
        self.h.pins.write_text('incomplete')
        with self.assertRaises(ValueError):
            self.h.query(q)
        self.assertEqual(self.h.pins.read_text(),'incomplete')

    def test_legacy_floors(self):
        m=dict(path_per_floor=['M','R'],card_choices=[dict(floor=2.0,picked='SKIP',not_picked=[])])
        n=self.h.art.review(m,{},1.0)['nav'][3]
        self.assertIs(type(n),int)
        self.assertEqual(self.h.art.review(m,{},n)['n'],2)
        with self.assertRaises(ValueError):
            self.h.art.review(m,{},1.5)

    def test_review_and_navigation(self):
        metrics = dict(path_per_floor=['M','R','M'],card_choices=[
            dict(floor=0,picked='SKIP',not_picked=['Strike_R']),
            dict(floor=1,picked='Strike_R+1',not_picked=[]),
            dict(floor=3,picked='SKIP',not_picked=[])])
        before = dict(deck=[dict(id='Strike_R',uuid='a')],current_hp=70,max_hp=80,gold=46)
        after = dict(before,deck=[dict(id='Strike_R',uuid='a',upgrades=1)])
        data = self.h.art.review(metrics,{1:dict(first=before,last=after)},1)
        self.assertEqual(data['nav'],[0,0,2,3])
        self.assertEqual(data['delta'][0]['kind'],'升级')
        self.assertTrue(data['blocks'][0]['offers'][0]['chosen'])
        self.assertIn('缺失',data['blocks'][1]['title'])
        self.assertIn('9',data['blocks'][-1]['deck'][0]['tip'][2])
        self.assertEqual(self.h.art.review(metrics,{},0)['title'],'涅奥奖励')
        self.assertEqual(self.h.art.review(metrics,{},3)['nav'],[1,2,None,None])
