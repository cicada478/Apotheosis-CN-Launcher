import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import battle_history
import decision_stats as ds
import practice
import launcher_bridge
from history_bridge import History


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf8')


class PracticeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.book = practice.Notebook(self.base)
        self.folder = self.book.bridge/'desktop_1700000000'
        self.job = dict(seed='ABC',ascension=12,final_act=True,rng_fix=True)
        write(self.folder/'job.json',self.job)
        write(self.folder/'result.json',dict(ok=True,outcome='DEATH',floor=3))
        self.record = battle_history.records(self.base)[0]
        self.index = []
        for stage in ['enter','after_fight']:
            path = self.folder/'saves'/stage
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(stage.encode())
            entry = dict(self.job,kind=stage,floor=3,file=stage,hp=[57,80],room='MonsterRoom',
                         sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            entry['class'] = 'IRONCLAD'
            self.index.append(entry)
        write(self.folder/'saves/index.json',self.index)
        self.point = self.book.targets(self.record)[0]
        self.key = practice.key(self.point)

    def test_launcher_ignores_steam_seed_and_sl(self):
        session=launcher_bridge.Session()
        with patch('project_paths.ROOT',self.base/'Apotheosis'), patch('launcher_bridge.spawn') as spawn:
            reply=session.handle(dict(op='start',drill=self.key,mode='blind',
                                      values=[20,1,'OTHER',1,3,2,2,2,3],award=True,personal=True))
            self.assertTrue(reply['running'])
            self.assertFalse(session.online)
            args,_,_,wait=spawn.call_args.args
            self.assertEqual(args[5:],['--drill',self.key,'blind','1280x720'])
            self.assertEqual(wait,'0')

    def test_copy_isolation_and_settings(self):
        root = self.base/'Apotheosis'
        for mode in practice.MODES:
            env=dict(APO_PROFILE='private',SteamAppId='1',APO_AWARDS='1')
            def call(*args):
                copy=Path(args[args.index('--resume-save')+1])
                self.assertNotEqual(copy,self.folder/'saves/enter')
                self.assertEqual(copy.read_bytes(),b'enter')
                copy.write_bytes(b'changed')
                self.assertNotIn('--resume',args)
                self.assertIn('--rng-fix',args)
                self.assertEqual('--advise' in args,mode!='ai')
                self.assertNotIn('APO_PROFILE',env)
                self.assertNotIn('SteamAppId',env)
                self.assertEqual(env['APO_HIDE_HINTS'],str(int(mode=='blind')))
                self.assertEqual(env['APO_AWARDS'],env['APO_STEAM'])
                self.assertEqual(env['APO_STEAM'],'0')
                self.assertEqual(env['SELFSTS_GAME_DIR'],str(root/'runs/practice-game'))
                self.assertEqual(json.loads(env['APO_PRACTICE'])['mode'],mode)
                self.assertEqual(json.loads((Path(env['APO_SESSION'])/'policy.json').read_bytes())['policy'],'off')
                return 0
            self.assertEqual(practice.run(root,self.key,mode,'1280x720',env,call),0)
            self.assertEqual((self.folder/'saves/enter').read_bytes(),b'enter')

    def test_tampering_and_path_escape(self):
        for token in ['../'+self.key,self.key.replace('enter','after_fight'),self.key.replace(':3:',':4:')]:
            with self.assertRaises(ValueError):
                practice.locate(self.book.bridge,token)
        write(self.folder/'job.json',dict(self.job,seed='BAD'))
        with self.assertRaises(ValueError):
            practice.locate(self.book.bridge,self.key)
        write(self.folder/'job.json',self.job)
        (self.folder/'saves/enter').write_bytes(b'other')
        self.assertTrue(self.book.query([self.record])['problem'])

    def test_filtered_decision_and_bookmarks(self):
        rows=[ds.analyze(dict(floor=f,kind=k,actor='human',label='选择'))
              for f,k in [(1,'NEOW'),(3,'CARD_REWARD'),(3,'MAP')]]
        index=ds.page(rows,3)['items'][0]['index']
        self.assertEqual(index,2)
        with patch('history_bridge.Catalog'):
            h=History(self.base)
        key=self.record['key']
        h.rows={key:self.record}
        with patch.object(h.decisions,'load',return_value=rows):
            req=dict(op='practice',key=key,step=index)
            item=h.query(req)['practice']['current']
            self.assertIn('after_fight:room',item['token'])
            h.query(dict(req,selected=item['id'],toggle=True))
            self.assertIn('after_fight:route',h.query(dict(req,step=3))['practice']['current']['token'])
        book=practice.Notebook(self.base)
        saved=book.query([],tab=2)['current']
        self.assertEqual(saved['note']['index'],index)
        self.assertEqual(book.query([],tab=2,selected=saved['id'],toggle=True)['items'],[])
        missing=book.query([],self.record,1,ds.bookmark(rows,1))
        self.assertTrue(missing['problem'])
        self.assertEqual(missing['current']['note']['played'],'选择')

    def test_auto_death_including_overwritten_branch(self):
        other=self.book.bridge/'desktop_1700000001'
        write(other/'job.json',dict(self.job,resume=dict(run=self.folder.name,floor=3)))
        write(other/'result.json',dict(ok=True,outcome='VICTORY',floor=51))
        records=battle_history.records(self.base)
        self.assertEqual(len(records),1)
        self.assertNotEqual(records[0]['status'],'阵亡')
        self.assertEqual(self.book.query(records,tab=1)['current']['token'],self.key)
        self.assertFalse(self.book.targets(records[0]))

    def test_corrupt_pins_are_preserved(self):
        self.book.path.write_bytes(b'{"broken"')
        with self.assertRaises(ValueError):
            self.book.query([],self.record,selected=self.key,toggle=True)
        self.assertEqual(self.book.path.read_bytes(),b'{"broken"')

    def test_scores_and_history_exclusion(self):
        def add(i,mode,hp,outcome='PRACTICE',mixed=False):
            d=self.book.bridge/f'practice_{1700000000+i}'
            write(d/'job.json',dict(self.job,practice=dict(self.point,mode=mode)))
            write(d/'decisions.ndjson',dict(floor=3,turn=2,actor='auto' if mode=='ai' else 'human',
                                             hint='hidden',label='防御' if mode=='ai' else '攻击'))
            if mixed:
                write(d/'controls.ndjson',dict(key='P'))
            if outcome:
                write(d/'result.json',dict(ok=True,hp=hp,outcome=outcome))
        add(1,'blind',48)
        add(2,'guided',0,'DEATH')
        add(3,'ai',59)
        add(4,'blind',75,mixed=True)
        add(5,'guided',80,None)
        d=self.book.query([],tab=3)
        self.assertEqual(len(battle_history.records(self.base)),1)
        self.assertEqual([(a['wins'],a['n'],a['best']) for a in d['stats']],[(1,2,48),(1,1,59)])
        self.assertEqual([a['result'] for a in d['history'][:2]],['未完成','完成'])
        self.assertEqual(d['history'][1]['side'],'mixed')
        self.assertIn('第 1 步',d['difference'])
        self.assertTrue(d['current']['death'])

    def test_route_and_heart_checkpoints(self):
        index = [dict(self.index[0],floor=0,room='NeowRoom',kind=k) for k in ('enter','after_neow')]
        index.append(dict(self.index[0],floor=51,room='VictoryRoom'))
        write(self.folder/'saves/index.json',index)
        for kind,stage in [('路线','after_neow'),('涅奥','enter')]:
            point,=self.book.targets(self.record,step=dict(kind=kind,floor=0))
            self.assertEqual(point['stage'],stage)
        self.assertEqual(self.book.targets(self.record,51)[0]['room'],'心脏事件')

    def test_reward_falls_back_to_valid_room_entry(self):
        rows=[ds.analyze(dict(floor=3,kind=k)) for k in ['COMBAT_REWARD','GRID_SELECT']]
        note=ds.bookmark(rows,2)
        point,=self.book.targets(self.record,step=note)
        self.assertEqual(point['stage'],'after_fight')
        (self.folder/'saves/after_fight').write_bytes(b'damaged')
        d=self.book.query([],self.record,step=note)
        self.assertFalse(d['problem'])
        self.assertIn(':enter:room:',d['current']['token'])

    def test_summary_cache_avoids_loading_unselected_actions(self):
        for i in range(3):
            d=self.book.bridge/f'practice_{1700000000+i}'
            write(d/'job.json',dict(self.job,practice=dict(self.point,mode='blind')))
            write(d/'decision_stats.json',dict(total=1,human=1,turns=1,hidden_moves=1))
            write(d/'result.json',dict(ok=True,hp=60,outcome='PRACTICE'))
        with patch.object(practice,'read_run',return_value=[]) as rows:
            report=self.book.query([])
            self.assertEqual(report['stats'][0]['n'],3)
            rows.assert_called_once_with(self.book.bridge/'practice_1700000002')
        self.assertTrue(all('actions' not in a for a in report['history']))

    def test_refresh_picks_up_new_death_without_reopening_history(self):
        with patch('history_bridge.Catalog'):
            h=History(self.base)
        query=dict(op='practice',tab=1,refresh=True)
        self.assertEqual(len(h.query(query)['practice']['items']),1)
        write(self.folder/'result.json',dict(ok=True,outcome='VICTORY',floor=51))
        self.assertEqual(h.query(query)['practice']['items'],[])

    def test_notice_for_unsupported_attach(self):
        from run_receipt import classify
        write(self.folder/'job.json',dict(self.job,practice=self.point))
        write(self.folder/'result.json',{'ok':False,'class':'attach'})
        self.assertEqual(classify(self.folder,1)[0],'attach')

    def test_room_boundaries(self):
        path=Path(__file__).resolve().parents[1]/'Apotheosis/python/sts_bridge/continuity.py'
        if not path.exists():
            self.skipTest('requires patched upstream')
        module=runpy.run_path(str(path))
        done=module['drill_complete']
        live=module['live_result']
        frame=dict(floor=3,screen_type='MAP',current_hp=53)
        self.assertIsNone(live(dict(self.point,goal='route'),frame))
        self.assertEqual(live(self.point,frame)['hp'],53)
        self.assertEqual(live(self.point,dict(frame,screen_type='GAME_OVER',screen_state=dict(victory=False)))['outcome'],'DEATH')
        self.assertFalse(done(self.point,3,'COMBAT_TURN',True))
        self.assertTrue(done(self.point,3,'COMBAT_REWARD',True))
        post=dict(self.point,stage='after_fight',goal='room')
        self.assertFalse(done(post,3,'CARD_REWARD',True))
        self.assertTrue(done(post,3,'MAP',True))
        route=dict(post,goal='route')
        self.assertFalse(done(route,3,'MAP',True))
        self.assertTrue(done(route,4,'COMBAT_TURN',True))
