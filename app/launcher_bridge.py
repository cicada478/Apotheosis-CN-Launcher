"""Local JSON-lines adapter for the GPUI launcher. No network listener."""
import json
from run_guard import spawn
from run_receipt import final_status
import os
import re
import sys
from datetime import datetime

from personal import Profile
from recovery_info import heartbeat
from project_paths import BASE, ROOT, PY, RUNNER, LOG
from supervisor import read, last_state, session_from_log, target

WINDOWS = ['1024x576','1280x720','1536x864','1600x900','1920x1080','2560x1440','3840x2160']
OPTIONS = [[], ['简体中文','English'], [], WINDOWS, ['0 秒','0.5 秒','1 秒','2 秒','3 秒'],
           ['等待 30 秒','等待 60 秒','手动关闭','自动关闭'],
           ['独立模式','Steam 沙盒模式','Steam 个人进度模式'],
           ['禁止主动 SL','战斗 SL','全局 SL'], ['2','1','3','4','5']]


def profile():
    try:
        p = Profile()
        return [p.slot, p.limit, p.heart]
    except (OSError, ValueError, TypeError, KeyError):
        return [-1, -1, False]


def command(req):
    level, lang, raw, size, delay, finish, env, sl, limit = req['values']
    seed = raw.strip().upper()
    if seed and not re.fullmatch('[0-9A-NP-Z]{1,13}', seed):
        raise ValueError('请输入最多 13 位游戏种子，字母 O 请用数字 0 代替。')
    cap = 20
    if env == 2:
        current = profile()
        if current != req['profile'] or current[0] < 0:
            raise ValueError('存档已变化，请重新核对个人进度。')
        cap = current[1]
    if not 0 <= level <= cap:
        raise ValueError('请重新选择进阶等级。')
    args = [PY, '-X', 'utf8', '-u', RUNNER, '--name', 'desktop',
            '--ascension', str(level), '--window', WINDOWS[size],
            '--delay', OPTIONS[4][delay].split()[0]]
    if req['advise']:
        args.append('--advise')
    if seed:
        args += ['--seed', seed]
    if lang:
        args.append('--english')
    if env == 2:
        args += ['--personal', '--slot', str(current[0])]
    elif env == 1:
        args.append('--steam')
    if req['award']:
        if env != 2 or seed or sl or not req.get('confirmed'):
            raise ValueError('成就需要个人进度模式、随机种子、禁用主动 SL 和本局确认。')
        args.append('--achievements')
    args += ['--sl', ('off','battle','global')[sl], '--sl-limit', OPTIONS[8][limit]]
    return args, ('30','60','manual','0')[finish]


class Session:
    proc = session = out = None
    status = '就绪'
    reloadable = False
    connected = False
    warning = False

    def start(self, req):
        if self.proc is not None:
            raise ValueError('游戏正在运行。')
        if req.get('drill'):
            from practice import command as practice_command
            args = practice_command(req['drill'],req['mode'],WINDOWS[req['values'][3]])
            wait = '0'
        else:
            args, wait = command(req)
        self.proc=spawn(args,BASE,LOG,wait)
        self.online = not req.get('drill') and bool(req['values'][6])
        self.manual = wait == 'manual'
        self.session = self.out = None
        self.connected = self.reloadable = False
        self.warning = False
        self.status = '正在检查环境并加载模组…'

    def poll(self):
        if self.proc is None:
            return
        code = self.proc.poll()
        self.reloadable = False
        text = LOG.read_text('utf8', errors='replace') if LOG.exists() else ''
        runs = re.findall(r'\[launch\] ((?:desktop|practice)_\d+):', text)
        self.session = session_from_log(ROOT, text)
        issues = re.findall(r"\[diagnosis\] \{'floor': (\d+), 'label': '([^']+)'", text)
        issue = '第 %s 层 · %s' % issues[-1] if issues else ''
        if code is not None:
            self.warning = code != 0 or '[stopped]' in text
            self.proc = None
            self.status = '本局已结束' if code == 0 else '游戏已关闭或启动失败，请查看启动日志'
            if '[personal]' in text:
                self.status = text.split('[personal]')[-1].strip().split(' [')[0][:58]
            if '[stopped]' in text:
                stops = re.findall(r"\[stopped\] \{'reason': '([^']+)'", text)
                self.status = issue + ' ' + (stops[-1] if stops else '自动恢复已停止') + '，请查看异常报告'
            finished=final_status(text)
            if finished:
                self.status,self.warning=finished
            if code and self.warning:
                stage = '游戏运行' if runs else ('创建对局' if self.session else '启动准备')
                if not runs and not finished:
                    self.status = f'{stage}失败（退出码 {code}），请查看启动日志'
                try:
                    folder = LOG.parent/'启动失败日志'
                    folder.mkdir(exist_ok=True)
                    dest = folder / (datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.txt')
                    dest.write_text(f'{stage} · 退出码 {code}\n{text}', encoding='utf8')
                except OSError:
                    self.status += '，失败日志未能归档'
            return
        if not runs or not self.session:
            return
        d = ROOT/'runs/bridge'/runs[-1]
        if self.out != d:
            self.connected = False
        self.out = d
        if (d/'settling').exists():
            self.warning = True
            notice = '请手动关闭游戏窗口' if self.manual else '等待游戏窗口关闭'
            self.status = '已结算，' + notice + '。关闭后完成进度处理，请勿另开新局。'
            return
        if text.rfind('[recovery]') > text.rfind('[launch]'):
            self.warning = True
            self.status = '正在校验并恢复同层存档，请勿重复启动'
            return
        cfg = read(self.session/'policy.json', {})
        self.reloadable = cfg.get('policy','off') != 'off' and cfg.get('remaining',0) > 0
        status = '隔离练习' if d.name.startswith('practice_') else '独立模式'
        if self.online:
            game = d/'game.log'
            content = ''
            if game.exists():
                with game.open('rb') as f:
                    f.seek(max(0, game.stat().st_size - 500000))
                    content = f.read().decode('utf8', 'replace')
            self.connected |= 'Steam API initialized successfully' in content
            status = 'Steam 已连接' if self.connected else ('Steam 连接失败' if 'Steam API failed' in content else '正在连接 Steam')
        count = d/'steps.ndjson'
        n = len(count.read_bytes().splitlines()) if count.exists() else 0
        detail = heartbeat(d) or ('最近异常：' + issue if issue else '')
        self.warning = bool(detail) or status == 'Steam 连接失败'
        self.status = f"{status} / {n} 步 / 异常读档 {text.count('[recovery]')} / 主动 SL {text.count('[active_sl]')}  {detail}"

    def reload(self, req):
        if not self.reloadable:
            raise ValueError('当前无法主动读档。')
        cfg = read(self.session/'policy.json', {})
        cur = last_state(self.out/'messages.ndjson').get('floor', 0)
        entries = read(self.out/'saves/index.json', [])
        floors = sorted({e['floor'] for e in entries if e['kind']=='enter' and 0<e['floor']<=cur})
        if cfg['policy'] == 'battle':
            floors = [cur] if target(entries, cur, 'battle', cur) else []
        if not floors:
            raise ValueError('当前没有符合策略的存档。')
        if 'floor' not in req:
            return dict(floors=floors, run=self.out.name)
        floor = req['floor']
        if req['run'] != self.out.name or floor not in floors or not target(entries,cur,cfg['policy'],floor):
            raise ValueError('进度已变化，请重新选择。')
        tmp = self.session/'request.tmp'
        tmp.write_text(json.dumps(dict(run=self.out.name, floor=floor)), 'utf8')
        tmp.replace(self.session/'request.json')
        self.reloadable = False
        return {}

    def action(self, req):
        op = req['op']
        if op == 'start':
            self.start(req)
        elif op == 'reload':
            return self.reload(req)
        elif op == 'log':
            if not LOG.exists():
                raise ValueError('首次启动游戏后会生成日志。')
            os.startfile(LOG)
        elif op == 'backup':
            folder = BASE/'个人进度'
            folder.mkdir(exist_ok=True)
            os.startfile(folder)
        elif op == 'report':
            folder = self.session
            if folder is None:
                files = [p for p in (ROOT/'runs/sessions').glob('*/异常报告.txt') if (p.parent/'run.txt').is_file()]
                if files:
                    folder = max(files, key=lambda p:p.stat().st_mtime).parent
            if not folder or not (folder/'异常报告.txt').is_file():
                raise ValueError('暂无恢复报告。若游戏长时间没有响应，请先查看启动日志。')
            os.startfile(folder/'异常报告.txt')
        return {}

    def handle(self, req):
        try:
            self.poll()
            result = self.action(req)
        except Exception as exc:
            result = {'error':str(exc)}
        return dict(result, status=self.status, running=self.proc is not None,
                    reloadable=self.reloadable, options=OPTIONS, warning=self.warning,
                    profile=profile() if req.get('personal') and not self.proc else None)


if __name__ == '__main__':
    session = Session()
    for line in sys.stdin:
        # One JSON response per request on the Rust launcher's private pipe.
        response = session.handle(json.loads(line))
        json.dump(response, sys.stdout)
        sys.stdout.write("\n")
        sys.stdout.flush()
