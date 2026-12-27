import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import decision_stats as ds
from history_bridge import History, Catalog


def move(action, text, p, slot=None, label='打击'):
    return dict(action=action, input=text, p=p, same_card=slot, label=label)


def step(**kw):
    return dict(dict(version=2, actor='human', hint='hidden', floor=3, turn=2,
                     kind='COMBAT_TURN', action=2, top=1, policy_top=1, agreed=False,
                     options=[move(1,'play 0 t0',.3,0), move(2,'play 1 t0',.3,0),
                              move(3,'end',.4,label='结束回合')]), **kw)


class Decisions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def segment(self, name, rows, parent=None, cut=None, seed='S'):
        path = self.root/name
        path.mkdir()
        resume = dict(run=str(parent),floor=cut) if parent else {}
        (path/'job.json').write_text(json.dumps(dict(seed=seed,resume=resume)))
        (path/'decisions.ndjson').write_text('\n'.join(map(json.dumps, rows))+'\n{')
        return path

    def test_equivalence_preserves_original_recommendation_and_inputs(self):
        a = ds.analyze(step())
        self.assertTrue(a['agreed'])
        self.assertFalse(a['reason'])
        self.assertEqual(ds.breakdown(ds.summarize([a]))[0],['合计','1/1  ·  100.0%','—'])
        first = ds.page([a])['items'][0]['choices'][0]
        self.assertEqual(first['prob'],'60.0%')
        self.assertEqual(first['tags'],'首选 · 实际')
        self.assertEqual(first['inputs'],'play 0 t0 / play 1 t0')
        b = ds.analyze(step(top=3,source='free_kill',actor='auto'))
        self.assertEqual(b['reason'],'推荐调整')
        self.assertEqual(b['top'],'结束回合')
        self.assertIsNone(b['agreed'])

    def test_target_and_legacy(self):
        for other in [move(2,'play 1 t1',.3,0),move(2,'pick hand 1',.3,0),move(2,'play 1 t0',.3)]:
            a = ds.analyze(step(options=[move(1,'play 0 t0',.7,0),other]))
            self.assertFalse(a['agreed'])
            self.assertEqual(len(a['options']),2)
        self.assertFalse(ds.analyze(step(options=[move(1,'play 0 t0',.51),move(2,'play 1 t0',.49)]))['flags'][4])

    def test_legacy_identical_labels_are_not_evidence_of_disagreement(self):
        row = ds.analyze(step(version=1,options=[move(1,'play 0 t0',.5),move(2,'play 1 t0',.5)]))
        self.assertIsNone(row['agreed'])
        self.assertEqual(ds.summarize([row])['unknown'],1)
        self.assertEqual(ds.page([row],focus=2)['matches'],0)

    def test_single_auto_unknown_and_malformed(self):
        path = self.segment('a',[step(actor='auto'),step(hint=None),step(options=step()['options'][:2]),
                                 step(options=[None,{},move(1,'a',float('nan'))]),step(options=None),
                                 step(hint='shown',action=3,input='end'),[],None])
        rows = list(ds.read_run(path))
        counts = ds.summarize(rows)
        self.assertEqual(counts['shown'],1)
        self.assertEqual(counts['hidden'],0)
        self.assertEqual(counts['auto'],1)
        self.assertEqual(ds.breakdown(counts)[1],['结束回合','—','0/1  ·  0.0%'])
        json.dumps(ds.page(rows),allow_nan=False)

    def test_resume_cuts_and_other_seeds(self):
        a = self.segment('a',[step(floor=i) for i in range(5)])
        b = self.segment('b',[step(floor=3),step(floor=4)],a,3)
        c = self.segment('c',[step(floor=2),step(floor=3)],b,2)
        self.assertEqual([r['floor'] for r in ds.read_run(c)],[0,1,2,3])
        d = self.segment('d',[step(floor=0)],c,0)
        self.assertEqual(len(list(ds.read_run(d))),1)
        e = self.segment('e',[step(floor=2)],a,2,'other')
        self.assertEqual(len(list(ds.read_run(e))),1)

    def test_old_advisor_only_no_inferred_exposure_or_close(self):
        path = self.segment('a',[])
        old = dict(played=3, floor=2, options=[move(1,'play 0 t0',.52), move(3,'end',.48,label='结束')])
        (path/'advisor.ndjson').write_text(json.dumps(old))
        row, = ds.read_run(path)
        self.assertTrue(row['legacy'])
        self.assertEqual(row['hint'],'unknown')
        self.assertEqual(row['reason'],'玩家分歧')
        self.assertFalse(row['flags'][4])
        self.assertFalse(ds.breakdown(ds.summarize([row])))

    def test_target_slots_disambiguate_same_enemy_and_equivalent_policy(self):
        row = ds.analyze(step(version=1,options=[move(1,'play 0 t0',.6),move(2,'play 0 t1',.4)]))
        self.assertFalse(row['agreed'])
        self.assertIn('目标 2',row['played'])
        self.assertIn('目标 1',row['top'])
        row = ds.analyze(step(policy_top=2))
        self.assertEqual(ds.page([row])['items'][0]['choices'][0]['tags'],'首选 · 实际')

    def test_resume_after_fight_preserves_combat_only(self):
        from floor_review import index_run
        parent=self.segment('first',[step(floor=2),step(turn=4),step(kind='COMBAT_REWARD'),
                                    step(kind='GRID_SELECT'),step(floor=4)])
        child=self.segment('second',[step(kind='CARD_REWARD'),step(kind='MAP')],parent,3)
        job=dict(seed='S',resume=dict(run=str(parent),floor=3,kind='after_fight'))
        (child/'job.json').write_text(json.dumps(job))
        rows=list(ds.read_run(child))
        self.assertEqual([r['kind'] for r in rows],['战斗出牌','战斗出牌','奖励选牌','路线'])
        def message(screen,hp):
            state=dict(floor=3,screen_type=screen,current_hp=hp,deck=[dict(id='Strike')])
            return json.dumps(dict(from_game=dict(game_state=state)))
        (parent/'messages.ndjson').write_text(message('NONE',71)+'\n'+message('COMBAT_REWARD',40))
        (child/'messages.ndjson').write_text(message('CARD_REWARD',61))
        floor=index_run(child)[3]
        self.assertEqual((floor['first']['current_hp'],floor['last']['current_hp']),(71,61))

    def test_confirm_leaving_room_is_not_a_route_choice(self):
        rows=[ds.analyze(step(kind='MAP',screen='REST',input='confirm')),
              ds.analyze(step(kind='MAP',screen='MAP',input='opt 0'))]
        self.assertEqual(ds.page(rows,category='路线')['matches'],1)
        self.assertEqual(rows[0]['kind'],'离开房间')

    def test_filters_and_pages(self):
        close = step(actor='auto',options=[move(1,'play 0 t0',.52),move(2,'end',.48,label='结束回合')])
        data = [close]*24 + [step(action=3,input='end'),step(input='potion 1 tn',floor=4)]
        rows = list(map(ds.analyze,data))
        self.assertEqual(ds.page(rows,focus=1)['items'][0]['reason'],'玩家分歧')
        self.assertEqual(ds.page(rows,focus=2)['matches'],1)
        self.assertEqual(ds.page(rows,focus=4)['matches'],24)
        self.assertEqual(ds.page(rows,focus=1)['matches'],2)
        self.assertEqual(ds.summarize(rows)['focus'],2)
        self.assertEqual(ds.page(rows,category='使用药水',floor=4)['matches'],1)
        self.assertEqual(ds.page(rows,focus=3,category='结束回合')['matches'],1)
        self.assertEqual(ds.page(rows,offset=900)['offset'],2)
        self.assertEqual(len(ds.page(rows,offset=2)['items']),2)
        self.assertEqual(ds.page(rows,floor=7)['items'],[])

    def test_bridge_without_run_file_and_refresh(self):
        path = self.segment('a',[step(),step(hint='shown',action=3,input='end')])
        record = dict(key='a',folder=path,status='阵亡',env='独立模式',kind='随机',mode='辅助决策',
                      floor=3,asc=10,profile=None)
        with patch.object(Catalog,'__init__',return_value=None), patch('battle_history.records',return_value=[record]), \
                patch('battle_history.snapshot',return_value=({},{})):
            h = History(self.root)
            q = dict(op='refresh',page=0,filters=[0]*5)
            detail = h.query(q)['detail']
            self.assertEqual((detail['decisions'],detail['different'],detail['merged']),(2,1,2))
            self.assertEqual(h.query(dict(op='decisions',key='a',floor=3,focus=2))['decisions']['matches'],1)
            career = h.query(dict(q,op='list',page=1))['career']['decisions']
            self.assertEqual(career['stats'][0],['合计','1/1  ·  100.0%','0/1  ·  0.0%'])
            (path/'decisions.ndjson').write_text('')
            self.assertEqual(h.query(q)['detail']['decisions'],0)
