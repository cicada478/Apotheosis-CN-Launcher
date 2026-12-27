import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import launcher_bridge as b


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.req = dict(advise=True, award=False, profile=[0,10,True],
                        values=[10,0,'',1,0,0,0,0,0])
        self.v = self.req['values']

    def test_default(self):
        args, wait = b.command(self.req)
        self.assertEqual(args[4], Path(__file__).resolve().parents[1]/'app/run_ai.py')
        self.assertTrue(args[4].is_file())
        self.assertEqual(args[5:], ['--name','desktop','--ascension','10','--window','1280x720',
                                    '--delay','0','--advise','--sl','off','--sl-limit','2'])
        self.assertEqual(wait,'30')

    def test_auto(self):
        self.v[1:] = [1,'abc0',4,1,2,1,2,4]
        self.req['advise'] = False
        args, wait = b.command(self.req)
        self.assertEqual(args[10:],['1920x1080','--delay','0.5','--seed','ABC0','--english',
                                    '--steam','--sl','global','--sl-limit','5'])
        self.assertEqual(wait,'manual')
        self.v[2] = 'O'
        self.assertRaises(ValueError,b.command,self.req)

    def test_game_can_import_supervisor(self):
        import os
        import run_ai
        with patch.object(run_ai.subprocess, 'call', return_value=0) as setup, \
                patch.object(run_ai, 'supervise', return_value=0), patch.object(run_ai, 'receipt'):
            run_ai.run_locked([])
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(setup.call_args.kwargs['cwd'], root / 'Apotheosis')
        env = setup.call_args.kwargs['env']
        modules = Path(env['PYTHONPATH'].split(os.pathsep)[0])
        self.assertEqual(modules, root / 'app')
        self.assertTrue((modules / 'supervisor.py').is_file())

    @patch.object(b,'profile',return_value=[0,10,True])
    def test_awards(self, profile):
        self.v[6] = 2
        self.req['award'] = True
        self.assertRaises(ValueError,b.command,self.req)
        self.req['confirmed'] = True
        self.assertIn('--achievements',b.command(self.req)[0])
        for index, value in [(2,'AB'),(7,1),(0,11),(6,1)]:
            old = self.v[index]
            self.v[index] = value
            self.assertRaises(ValueError,b.command,self.req)
            self.v[index] = old
        profile.return_value = [1,10,True]
        self.assertRaises(ValueError,b.command,self.req)

    def test_launch_and_finish(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(b,'LOG',Path(tmp)/'test.log'), \
                patch('run_guard.subprocess.Popen') as spawn:
            s = b.Session()
            self.v[5] = 3
            self.req['op'] = 'start'
            spawn.return_value.poll.return_value = None
            self.assertTrue(s.handle(self.req)['running'])
            self.assertEqual(spawn.call_args.kwargs['env']['APO_END_WAIT'],'0')
            self.assertEqual(spawn.call_args.args[0],b.command(self.req)[0])
            self.assertIn('error',s.handle(self.req))
            spawn.assert_called_once()
            spawn.return_value.poll.return_value = 1
            result = s.handle(dict(op='poll'))
            self.assertFalse(result['running'])
            self.assertTrue(result['warning'])
            self.assertIn('启动日志',result['status'])
            saved = list((Path(tmp)/'启动失败日志').glob('*.txt'))
            self.assertEqual(len(saved), 1)
            self.assertIn('退出码 1', saved[0].read_text('utf8'))
            spawn.return_value.poll.return_value = None
            self.assertTrue(s.handle(self.req)['running'])
            self.assertTrue(saved[0].is_file())

    def test_preflight_retries_once_without_replaying_a_game(self):
        import run_ai
        with patch.object(run_ai.subprocess, 'call', side_effect=[1,0]) as setup, \
                patch('time.sleep'), patch.object(run_ai, 'supervise', return_value=2) as game:
            self.assertEqual(run_ai.launch(['--advise']), 2)
            self.assertEqual(setup.call_count, 2)
            game.assert_called_once()
        with patch.object(run_ai.subprocess, 'call', return_value=1) as setup, \
                patch('time.sleep'), patch.object(run_ai, 'supervise') as game:
            self.assertEqual(run_ai.launch(['--advise']), 1)
            self.assertEqual(setup.call_count, 2)
            game.assert_not_called()

    def test_session_log_formats(self):
        root = Path('project')
        run_id = 'ab' * 16
        expected = root / 'runs/sessions' / run_id
        legacy = f'[session] {Path("old-location").absolute() / run_id}\r\n'
        self.assertEqual(b.session_from_log(root, legacy), expected)
        self.assertEqual(b.session_from_log(root, f'[run-id] {run_id}\n'), expected)
        for invalid in ('../outside', 'a' * 31, 'z' * 32, '../' + run_id):
            self.assertIsNone(b.session_from_log(root, f'[run-id] {invalid}'))

    def test_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root/'runs/bridge/desktop_123'
            (run/'saves').mkdir(parents=True)
            log = root/'test.log'
            folder = root / 'runs/sessions' / ('ab' * 16)
            folder.mkdir(parents=True)
            log.write_text(f'[run-id] {folder.name}\n[launch] desktop_123:\n','utf8')
            (folder/'policy.json').write_text('{"policy":"global","remaining":1}')
            (run/'saves/index.json').write_text('[{"floor":1,"kind":"enter"}]')
            s = b.Session()
            s.online = s.manual = False
            s.proc = Mock()
            s.proc.poll.return_value = None
            with patch.object(b,'ROOT',root),patch.object(b,'LOG',log),patch.object(b,'last_state',return_value={'floor':2}):
                result = s.handle(dict(op='reload'))
                self.assertEqual(result['floors'],[1])
                req = dict(op='reload',floor=1,run='desktop_123')
                s.handle(req)
                self.assertEqual(b.read(folder/'request.json',{}),dict(floor=1,run=req['run']))
                (run/'settling').touch()
                self.assertIn('error',s.handle(req))
                s.proc.poll.return_value = 0
                self.assertFalse(s.handle(dict(op='poll'))['running'])
