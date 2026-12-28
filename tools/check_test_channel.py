"""테스트 프로그램 (2026-12-28): proof that the test program can never change the real drawings.

Runs without a screen (Linux or Windows). Checks:
 1. normal build: server calls unchanged (CLOUD_TEST_CHANNEL False, nothing refused)
 2. test build (made by tools/test_channel.py, or --test-build <app folder>): only Google
    login/token and read actions (profile, catalog, list, load, people, users, shares) leave the PC;
    save, delete, lock, unlock, share, unshare, set_status, set_nickname, logout and any unknown
    call are refused BEFORE any network request
 3. a normal build started inside a test folder (test_channel.json) is read-only too
 4. the program's sync paths in test mode: no outbox file, no upload, no server lock, no polling
 5. installing the test program never changes a file of the normal program folder
 6. the test feed is a prerelease that never becomes 'latest'; normal feed/Kakao untouched
Output is ASCII (Windows console).
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
FAILS = []


def check(ok, text):
    line = ('PASS ' if ok else '::error::FAIL ') + text
    print(line.encode('ascii', 'backslashreplace').decode('ascii'))
    if not ok:
        FAILS.append(text)


def stub_tk():
    try:
        import tkinter  # noqa: F401
        return
    except ImportError:
        pass
    class Any:
        def __init__(self, *a, **k):
            pass
        def __getattr__(self, name):
            return Any()
        def __call__(self, *a, **k):
            return Any()
    def module(name):
        m = types.ModuleType(name)
        m.__getattr__ = lambda attr: Any
        return m
    tk = module('tkinter')
    for sub in ('ttk', 'messagebox', 'simpledialog', 'filedialog'):
        setattr(tk, sub, module('tkinter.' + sub))
        sys.modules['tkinter.' + sub] = getattr(tk, sub)
    tk.Tk = type('Tk', (), {})
    sys.modules['tkinter'] = tk


def load_sections(workflow_text, home=None):
    """The cloud client (and test-channel helpers) of a built workflow file, run on their own."""
    marker = '\n\n# BEGIN TELECOM CLOUD CLIENT\n'
    client = workflow_text.split(marker, 1)[1]
    ns = {'__name__': 'cloud_section', '__file__': str(ROOT / 'nowhere' / 'workflow_section.py'),
          'WorkViewServer': object, 'login_view_enabled': lambda h: False}
    old = os.environ.get('TELECOM_APP_HOME')
    if home is not None:
        os.environ['TELECOM_APP_HOME'] = str(home)
    else:
        os.environ.pop('TELECOM_APP_HOME', None)
    try:
        exec(compile(client, 'cloud_section', 'exec'), ns)
    finally:
        if old is None:
            os.environ.pop('TELECOM_APP_HOME', None)
        else:
            os.environ['TELECOM_APP_HOME'] = old
    return ns


class Recorder:
    def __init__(self):
        self.requests = []

    def install(self, ns):
        recorder = self
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self, n=-1):
                return b'{}'
        class Opener:
            def open(self, req, timeout=None):
                recorder.requests.append((req.full_url, req.data))
                return Response()
        ns['urllib'].request.build_opener = lambda *a, **k: Opener()


WRITE_ACTIONS = ['save', 'delete', 'lock', 'unlock', 'share', 'unshare', 'set_status', 'set_nickname', 'unknown_future_action']
READ_ACTIONS = ['profile', 'catalog', 'list', 'load', 'people', 'users', 'shares']


def server_calls(ns, label, test):
    import urllib.request as real
    saved = real.build_opener
    rec = Recorder()
    rec.install(ns)
    try:
        for action in WRITE_ACTIONS + READ_ACTIONS:
            before = len(rec.requests)
            refused = False
            try:
                ns['cloud_http']('/rest/v1/rpc/telecom_call', {'request': {'action': action, 'id': 'x'}}, 'token')
            except ns['CloudError'] as error:
                refused = error.code == 'test_readonly'
            sent = len(rec.requests) > before
            if test and action in WRITE_ACTIONS:
                check(refused and not sent, f'{label}: {action} refused before any network request')
            else:
                check(sent and not refused, f'{label}: {action} allowed')
        for path, body in (('/auth/v1/logout?scope=local', {}), ('/rest/v1/drawings', {'x': 1}),
                           ('/rest/v1/rpc/other_function', {'request': {'action': 'load'}})):
            before = len(rec.requests)
            try:
                ns['cloud_http'](path, body, 'token')
                refused = False
            except ns['CloudError'] as error:
                refused = error.code == 'test_readonly'
            if test:
                check(refused and len(rec.requests) == before, f'{label}: {path} refused')
        before = len(rec.requests)
        ns['cloud_http']('/auth/v1/token?grant_type=refresh_token', {'refresh_token': 'r'})
        check(len(rec.requests) == before + 1, f'{label}: Google login token request allowed')
    finally:
        real.build_opener = saved


def controller_paths(ns, home):
    """Sync code of CloudController in test mode, with a fake controller."""
    C = ns['CloudController']
    calls = []
    class Jobs:
        busy = False
        def run(self, *a, **k):
            calls.append('job')
            return True
    class Session:
        def call(self, *a, **k):
            calls.append(('call',) + a)
    class Var:
        def set(self, v):
            self.v = v
    class Label:
        def configure(self, **k):
            pass
    fake = types.SimpleNamespace(current='11111111-1111-1111-1111-111111111111', jobs=Jobs(), session=Session(),
                                 home=Path(home), status=Var(), status_label=Label(), lock_at=0, lock_supported=None,
                                 index={'docs': {}, 'deleted': {}}, access_lost=False, sync_errors={})
    fake.outbox = lambda: C.outbox(fake)
    fake.view_only = lambda drawing_id=None: ''
    fake.save_status = lambda drawing_id=None: C.save_status(fake, drawing_id)
    fake.publish_save_status = lambda: C.publish_save_status(fake)
    fake.queue_drawing_copies = lambda: calls.append('copies')
    C.capture(fake)
    check(not any(fake.outbox().glob('*.json')), 'test mode: capture writes no outbox (nothing queued for the server)')
    done = []
    C.send_next(fake, done=lambda: done.append(1))
    check(done == [1] and not calls, 'test mode: send_next uploads nothing and reports done')
    check(C.save_status(fake).startswith('\U0001f9ea'), 'test mode: save status says the test program keeps edits on this PC')
    C.poll_remote(fake)
    check(not calls, 'test mode: no server polling that could replace test copies')
    opened = []
    C.acquire(fake, fake.current, lambda mode, info: opened.append(mode))
    check(opened == ['edit'] and not calls, 'test mode: opens for editing without a server edit lock')
    C.lock_heartbeat(fake)
    check(not calls, 'test mode: no lock heartbeat')


def installer(ns_plan):
    tmp = Path(tempfile.mkdtemp(prefix='tc_install_'))
    normal = tmp / '프로그램'
    app = normal / 'program_versions' / 'v570-aaaaaaaaaaaa'
    app.mkdir(parents=True)
    (normal / 'telecom_updater.py').write_text('# launcher\n', encoding='utf-8')
    (normal / '실행.bat').write_text('@echo off\n', encoding='utf-8')
    (normal / 'update_config.json').write_text(json.dumps({'enabled': True, 'source': 'https://github.com/POOH5182/telecom-core-updates/releases/latest/download/latest.json'}), encoding='utf-8')
    (normal / 'data' / 'cloud').mkdir(parents=True)
    (normal / 'data' / 'cloud' / 'drawing.sqlite3').write_bytes(b'SQLite format 3\x00real drawing')
    (normal / 'cloud_index.json').write_text('{"docs":{}}', encoding='utf-8')
    (app / 'telecom_core_app.pyw').write_text('import workflow_v570 as workflow\n', encoding='utf-8')
    (app / 'workflow_v570.py').write_text('X=1\n', encoding='utf-8')
    (app / 'version.json').write_text(json.dumps({'schema': 1, 'product': 'telecom-core-python', 'version': 570, 'launcher_min': 1}), encoding='utf-8')

    def snapshot():
        return {str(p.relative_to(normal)): hashlib.sha256(p.read_bytes()).hexdigest() for p in normal.rglob('*') if p.is_file()}
    before = snapshot()
    started = []
    result = ns_plan['test_channel_install'](normal, app, sys.executable, start=True, platform='linux',
                                             popen=lambda *a, **k: started.append((a, k)))
    target = ns_plan['test_channel_root'](normal)
    check(result.get('ok') is True and target.resolve() == (tmp / '프로그램_테스트').resolve(), 'install: test program goes to <program>_테스트 next to the normal folder')
    check(snapshot() == before, 'install: no file of the normal program folder changed (drawings, settings, update address)')
    config = json.loads((target / 'update_config.json').read_text(encoding='utf-8'))
    check(config['source'] == ns_plan['TEST_CHANNEL_FEED'] and 'releases/latest' not in config['source'],
          'install: test program reads only the test feed')
    check((target / 'test_channel.json').is_file(), 'install: test folder marked (server read-only even for a normal build)')
    check((target / 'telecom_core_app.pyw').is_file() and (target / 'telecom_updater.py').is_file() and (target / 'telecom_start.pyw').is_file(),
          'install: test folder can start on its own')
    check(len(started) == 1 and Path(started[0][1]['cwd']).resolve() == target.resolve() and not any(k.startswith('TELECOM_') for k in started[0][1]['env']),
          'install: starts the test program from its own folder with a clean environment')
    again = ns_plan['test_channel_install'](target, target, sys.executable, start=False, platform='linux')
    check(again.get('ok') is False, 'install: refused from inside the test program')
    # Desktop icon in a test folder: its own name, never the normal icon or its 실행.bat
    pyw_dir = tmp / 'py'
    pyw_dir.mkdir()
    (pyw_dir / 'python.exe').write_bytes(b'')
    (pyw_dir / 'pythonw.exe').write_bytes(b'')
    seen = []
    def runner(values):
        seen.append(dict(values))
        return {'own': values['TC_NAME'], 'exists': False, 'bats': [], 'written': [values['TC_NAME']]}
    ns_plan['desktop_shortcut_ensure'](target, str(pyw_dir / 'python.exe'), runner=runner, platform='win32')
    check(seen and all(v['TC_NAME'] == '통신코어도면 (테스트).lnk' and v['TC_BAT'] == '' for v in seen),
          'desktop icon of the test program is 「통신코어도면 (테스트)」 and never takes over the normal icon')
    seen.clear()
    ns_plan['desktop_shortcut_ensure'](normal, str(pyw_dir / 'python.exe'), runner=runner, platform='win32')
    check(seen and seen[0]['TC_NAME'] == '통신코어도면.lnk', 'desktop icon of the normal program unchanged')


def plan_namespace(workflow_text):
    ns = {'__name__': 'plan_section'}
    for name in ('DESKTOP SHORTCUT', 'TEST CHANNEL'):
        part = workflow_text.split(f'\n\n# BEGIN TELECOM {name}\n', 1)[1].split('\n\n# BEGIN TELECOM ', 1)[0]
        exec(compile(part, name, 'exec'), ns)
    return ns


def feed_rules():
    tool = (ROOT / 'tools' / 'test_channel.py').read_text(encoding='utf-8')
    flow = (ROOT / '.github' / 'workflows' / 'test-channel.yml').read_text(encoding='utf-8')
    check("'make_latest': 'true'" not in tool and "'prerelease': True" in tool and "'make_latest': 'false'" in tool,
          'test feed: prerelease, never marked latest (normal feed releases/latest unchanged)')
    check('test-channel' in flow and 'name: 자동 업데이트 배포' not in flow and 'publish_release.py' not in flow,
          'test workflow: own name (no KakaoTalk alert) and never runs the normal publisher')
    views = (ROOT / 'planning' / 'work_views.py').read_text(encoding='utf-8')
    pyw = (ROOT / 'app' / 'telecom_core_app.pyw').read_text(encoding='utf-8')
    check('id="tabTestApp" style="display:none"' in views and 'btn&&M.admin' in views and
          "테스트 프로그램 설치는 관리자만" in pyw, 'install button: shown and allowed for admins only')
    publish = (ROOT / '.github' / 'workflows' / 'publish.yml').read_text(encoding='utf-8')
    check('test-channel' not in publish.split('jobs:')[0], 'normal publisher does not run on the test branch')


def promote_rules(ns_plan):
    calls = []
    def fetch(url):
        calls.append(url)
        if url.endswith('/branches/test-channel'):
            return {'commit': {'sha': 'abc123'}}
        return {'ahead_by': 3, 'behind_by': 0, 'commits': [
            {'commit': {'message': 'V571 (261228.39v): 새 기능 하나\n\nbody'}},
            {'commit': {'message': 'Merge main (tools) [skip ci]'}},
            {'commit': {'message': 'CLAUDE.md: rules [skip ci]'}}]}
    info = ns_plan['test_channel_promote_info'](fetch)
    check(info.get('ok') and info['changes'] == ['261228.39v: 새 기능 하나'] and calls[1].endswith('/compare/main...abc123'),
          'promote list: real changes only (no merges/doc commits, no V numbers), branch read by sha (tag has the same name)')
    flow = (ROOT / '.github' / 'workflows' / 'promote.yml').read_text(encoding='utf-8')
    check('secrets.' not in flow and 'workflow_dispatch' in flow and 'push:' not in flow,
          'promote workflow: runs only when the owner presses Run workflow on GitHub; uses no stored secret')
    pyw = (ROOT / 'app' / 'telecom_core_app.pyw').read_text(encoding='utf-8')
    views = (ROOT / 'planning' / 'work_views.py').read_text(encoding='utf-8')
    check("정식으로 넘기기는 관리자만" in pyw and "if(M.admin){$('testPromote')" in views and views.count('window.confirm(') >= 2
          and 'token' not in ns_plan['test_channel_promote_info'].__code__.co_names,
          'promote button: test program + admins only, shows the list and asks twice, no key in the program')
    import payload_merge
    check(payload_merge.next_label(['261228.40v', '261228.38v', '261227.52v'], now=1798440000) == '261228.41v'
          and payload_merge.next_label(['261227.52v'], now=1798440000) == '261228.01v',
          'payload merge: next label = today in Korea, next number')
    text = 'import workflow_v571 as workflow\nAPP_VERSION_LABEL = "x"\nAPP_UPDATE_NUMBER = 571\n'
    check(payload_merge.neutral(text) == payload_merge.neutral(text.replace('571', '572')),
          'payload merge: version lines never conflict (renumbered after the merge)')


def main(argv):
    stub_tk()
    from test_channel import transform
    app = ROOT / 'app'
    meta = json.loads((app / 'version.json').read_text(encoding='utf-8'))
    normal_text = (app / f"workflow_v{meta['version']}.py").read_text(encoding='utf-8')
    if '--test-build' in argv:
        build = Path(argv[argv.index('--test-build') + 1])
    else:
        out = Path(tempfile.mkdtemp(prefix='tc_build_'))
        transform(app, out, 900000 + 1, stamp='261228.1500')
        build = out / 'app'
    tmeta = json.loads((build / 'version.json').read_text(encoding='utf-8'))
    test_text = (build / f"workflow_v{tmeta['version']}.py").read_text(encoding='utf-8')
    app_text = (build / 'telecom_core_app.pyw').read_text(encoding='utf-8')
    check(tmeta['version'] > 900000 and f"import workflow_v{tmeta['version']} as workflow" in app_text
          and f"APP_UPDATE_NUMBER = {tmeta['version']}" in app_text and '테스트' in re.search(r'APP_VERSION_LABEL = "([^"]*)"', app_text).group(1),
          'test build: own version number and a 「테스트」 label on screen')

    normal_ns = load_sections(normal_text)
    check(normal_ns['CLOUD_TEST_CHANNEL'] is False, 'normal build: server read-only switch is off')
    server_calls(normal_ns, 'normal build', test=False)

    test_ns = load_sections(test_text)
    check(test_ns['CLOUD_TEST_CHANNEL'] is True, 'test build: server read-only switch is on')
    check(set(test_ns['CLOUD_TEST_READ_ACTIONS']) == set(READ_ACTIONS), 'test build: allowed actions are exactly the read-only ones')
    server_calls(test_ns, 'test build', test=True)
    called = set(re.findall(r"session\.call\('([a-z_]+)'", normal_text))
    check(called - set(READ_ACTIONS) <= set(WRITE_ACTIONS), 'every write action the program uses is in the refused list: ' + ','.join(sorted(called - set(READ_ACTIONS))))

    home = Path(tempfile.mkdtemp(prefix='tc_home_'))
    (home / 'test_channel.json').write_text('{}', encoding='utf-8')
    marked_ns = load_sections(normal_text, home=home)
    check(marked_ns['CLOUD_TEST_CHANNEL'] is True, 'normal build inside a test folder: read-only switch turns on by itself')
    server_calls(marked_ns, 'normal build in test folder', test=True)

    controller_paths(test_ns, Path(tempfile.mkdtemp(prefix='tc_ctrl_')))
    installer(plan_namespace(normal_text))
    if '\nTEST_CHANNEL_PROMOTE_PAGE=' in normal_text:
        promote_rules(plan_namespace(normal_text))
    feed_rules()
    print(f'{len(FAILS)} failure(s)')
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main(sys.argv)
