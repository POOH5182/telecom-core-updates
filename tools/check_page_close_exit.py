"""V234: closing the HTML page (tab or browser) ends the hidden program.

User: "한번 켰다가 끄면 ... 이미 실행 중입니다" - the program window is hidden
(HTML is the main screen), so after the browser was closed it stayed in the
background, kept the BAT launcher's lock, and the next 실행.bat stopped.

- Each open page keeps GET /api/live?t=.. (EventSource) open; the server
  counts open pages and page_gone(grace, never) says when none is left.
- The hidden program saves and ends like 「프로그램 종료」 once no page has
  been open for 20 s (not while its window is shown or a question is open).
- The hidden login window does the same for the HTML login page.
- V236: the running program holds telecom_gui.lock and lets the launcher's
  telecom_app.lock go, so starting again right after closing does not stop at
  "이미 실행 중": the open page is shown again, or the start waits while the
  first program saves and ends, then opens normally.
All PASS/error lines are ASCII (Windows console)."""
import socket
import sys
import time
from types import SimpleNamespace

from check_field_survey import code, wf


def fail(text):
    print('::error::' + text)
    sys.exit(1)


def wait_for(pred, seconds=6.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.05)
    return pred()


def open_live(server, token):
    s = socket.create_connection(('127.0.0.1', server.port), timeout=5)
    s.sendall(f'GET /api/live?t={token} HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n\r\n'.encode())
    head = b''
    while b'\r\n\r\n' not in head:
        chunk = s.recv(1024)
        if not chunk:
            break
        head += chunk
    return s, head


def server_checks():
    server = wf.WorkViewServer({'page': lambda: 'WORK'}, direct=('page',))
    try:
        if server.page_gone(20, 300):
            fail('a new server must wait for its page')
        if not server.page_gone(20, 0):
            fail('never-connected limit must end it')
        bad, head = open_live(server, 'wrong')
        bad.close()
        if b' 403 ' not in head.split(b'\r\n', 1)[0]:
            fail('live stream needs the page token')
        if server.ever_live:
            fail('a wrong token must not count as an open page')
        first, head = open_live(server, server.token)
        if b' 200 ' not in head or b'text/event-stream' not in head:
            fail('live stream must answer as event-stream')
        second, _ = open_live(server, server.token)
        if not wait_for(lambda: server.live == 2):
            fail('two open pages must be counted, got %d' % server.live)
        if server.page_gone(0, 0):
            fail('open page: program must stay')
        first.close()
        if not wait_for(lambda: server.live == 1):
            fail('closed tab must be noticed')
        if server.page_gone(0, 0):
            fail('one page still open: program must stay')
        second.close()
        if not wait_for(lambda: server.live == 0):
            fail('last closed tab must be noticed')
        if server.page_gone(20, 0):
            fail('grace time covers a reload / moving between pages')
        if not server.page_gone(0, 300):
            fail('after the grace time with no page the program may end')
        # V236: a second start asks the running program without its UI thread
        answers = code['work_view_page_answers']
        if not answers(server.url()) or answers(server.url().replace(server.token, 'wrong')):
            fail('ping must answer only with the page token')
        if server.page_gone(1, 300):
            fail('a ping (page about to reopen) must keep the program a little longer')
        # reload: a page comes back within the grace time
        third, _ = open_live(server, server.token)
        if not wait_for(lambda: server.live == 1) or server.page_gone(0, 0):
            fail('reopened page must keep the program')
        server.close()
        if not wait_for(lambda: server.live == 0, 4):
            fail('closing the server must end the live streams')
        third.close()
        if answers(server.url()):
            fail('a closed program must not be reopened')
    finally:
        server.close()
    print('PASS live stream counts open pages; closing the last tab is noticed; grace for reloads')


def page_checks():
    page = wf.drawing_picker_document({'token': 'T', 'version': 'x', 'email': '', 'reason': '', 'gis': False})
    if "new EventSource('/api/live?t='" not in page:
        fail('picker page must keep the live stream')
    login = wf.login_view_document({'token': 'T', 'version': 'x'})
    if "new EventSource('/api/live?t='" not in login:
        fail('login page must keep the live stream')
    work_src = open(wf.__file__, encoding='utf-8').read()
    if "if(LIVE){/* V234" not in work_src or "new EventSource('/api/live?t='+encodeURIComponent(M.token))" not in work_src:
        fail('live work page must keep the live stream')
    print('PASS work page, drawing picker and login page keep the live stream')


class FakeServer:
    def __init__(self, gone):
        self.gone = gone
        self.closed = False

    def page_gone(self, grace, never):
        return self.gone


def app_checks():
    App = code['App']
    if code.get('WORK_VIEW_PAGE_GRACE') != 20:
        fail('grace must be 20 s')

    def fake(**kw):
        quits = []
        state = dict(dict(state='withdrawn', dialogs=[], hold=0, depth=0, main=True, hidden=True), **kw)
        self = SimpleNamespace()
        self.__dict__.update(_work_view_main=state['main'], _work_view_hidden=state['hidden'])
        self.state = lambda: state['state']
        self.work_view_open_dialogs = lambda: state['dialogs']
        self.store = SimpleNamespace(conn=SimpleNamespace(hold_commit=state['hold']), _history_depth=state['depth'])
        self.work_view_quit = lambda payload=None: quits.append(1) or {'ok': True}
        return self, quits

    for label, kw, gone, expect in [
        ('page closed, hidden', {}, True, 1),
        ('page open', {}, False, 0),
        ('window shown', {'state': 'normal', 'hidden': False}, True, 0),
        ('question open', {'dialogs': [1]}, True, 0),
        ('saving', {'hold': 1}, True, 0),
        ('not html main', {'main': False}, True, 0),
    ]:
        self, quits = fake(**kw)
        App.work_view_watch_page_gone(self, FakeServer(gone))
        if len(quits) != expect:
            fail('auto end: %s -> %d (want %d)' % (label, len(quits), expect))
    self, quits = fake()
    App.work_view_watch_page_gone(self, FakeServer(True))
    App.work_view_watch_page_gone(self, FakeServer(True))
    if len(quits) != 1:
        fail('auto end must run only once (cloud save waits)')
    # Tk X with the page already gone ends the program instead of hiding it.
    closed = []
    self = SimpleNamespace(_work_view_main=True, _work_server=FakeServer(True))
    self.on_close = lambda: closed.append(1)
    self.work_view_hide_app = lambda: True
    App.on_window_close(self)
    if closed != [1]:
        fail('window X with no page must end the program')
    self = SimpleNamespace(_work_view_main=True, _work_server=FakeServer(False))
    self.on_close = lambda: closed.append(2)
    self.work_view_hide_app = lambda: True
    App.on_window_close(self)
    if closed != [1]:
        fail('window X with the page open still only hides')
    print('PASS hidden program ends itself once when its page is closed (not when shown/asking/saving)')


def login_checks():
    Login = wf.CloudLogin
    for label, approved, busy, st, gone, expect in [
        ('login page closed', False, False, 'withdrawn', True, 'close'),
        ('login page open', False, False, 'withdrawn', False, 'pump'),
        ('login window shown', False, False, 'normal', True, 'pump'),
        ('approved', True, False, 'withdrawn', True, 'pump'),
        ('google login running', False, True, 'withdrawn', True, 'pump'),
    ]:
        scheduled = []
        self = SimpleNamespace(web=SimpleNamespace(closed=False, pump=lambda: 0, page_gone=lambda g, n: gone),
                               web_state={'approved': approved}, jobs=SimpleNamespace(busy=busy), web_pump_id=None)
        self.state = lambda: st
        self.close = 'close'
        self.web_pump = 'pump'
        self.after = lambda ms, fn: scheduled.append(fn) or 'id'
        Login.web_pump(self)
        if scheduled != [expect]:
            fail('login: %s -> %s' % (label, scheduled))
    print('PASS hidden login window ends when the login page is closed')


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def gui_lock_checks():
    import contextlib
    take = code['take_gui_lock']

    def run(free_after, rec, answers=lambda url: False, wait=120, short=15):
        clock = FakeClock()
        opened = []

        class Lock:
            def __init__(self, home, name):
                if name != 'telecom_gui.lock':
                    fail('wrong lock name ' + name)
                if free_after is None or clock.t < free_after:
                    raise RuntimeError('busy')

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def reopen(url):
            ok = answers(url)
            if ok:
                opened.append(url)
            return ok
        with contextlib.ExitStack() as locks:
            got = take(locks, Lock, '.', wait=wait, short=short, record=lambda: rec(clock.t) if callable(rec) else rec,
                       reopen=reopen, sleep=clock.sleep, clock=clock)
        return got, opened, clock.t

    got, opened, t = run(0, {})
    if got is not True or opened or t:
        fail('free lock: start at once')
    got, opened, _ = run(None, {'url': 'http://127.0.0.1:1/?t=a'}, answers=lambda u: True)
    if got is not False or opened != ['http://127.0.0.1:1/?t=a']:
        fail('running program with a page: reopen it')
    got, opened, t = run(30, {'url': 'http://127.0.0.1:1/?t=a', 'closing': True}, answers=lambda u: True)
    if got is not True or opened or t < 30:
        fail('ending program: wait for it and start (no dying page), got %s %s %.1f' % (got, opened, t))
    got, opened, t = run(None, {'url': '', 'closing': True})
    if got is not None or t < 120:
        fail('ending program that never ends: tell the user after the wait')
    got, opened, t = run(None, {})
    if got is not None or t < 15 or t > 20:
        fail('busy without page/closing: short wait then tell')
    # page address appears a bit later (login -> drawing): reopened then
    got, opened, _ = run(None, lambda t: {'url': 'http://127.0.0.1:2/?t=b'} if t >= 5 else {}, answers=lambda u: True)
    if got is not False or opened != ['http://127.0.0.1:2/?t=b']:
        fail('page that appears later must be reopened')
    print('PASS second start: reopens the open page, waits while the first one ends, never a dying page')


def launcher_lock_release_check():
    import os
    import shutil
    import tempfile
    from pathlib import Path
    if os.name == 'nt':
        print('PASS launcher lock release (checked on Linux run)')
        return
    import fcntl
    home = Path(tempfile.mkdtemp())
    try:
        root = Path(__file__).resolve().parent
        shutil.copy(root / 'telecom_updater.py', home / 'telecom_updater.py')
        seen = {}

        def held(name):
            f = open(home / name, 'a+b')
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
                return False
            except OSError:
                return True
            finally:
                f.close()

        class Stop(Exception):
            pass

        def fake_login(ns, home_):
            seen['app'] = held('telecom_app.lock')
            seen['gui'] = held('telecom_gui.lock')
            raise Stop()
        g = code['run_desktop'].__globals__
        old = (os.environ.get('TELECOM_APP_HOME'), os.environ.get('TELECOM_LAUNCHED'), g['workflow'].CloudLogin)
        os.environ['TELECOM_APP_HOME'] = str(home)
        os.environ['TELECOM_LAUNCHED'] = '1'
        g['workflow'].CloudLogin = fake_login
        g['AUTO_HTML_ON_START'] = True
        try:
            try:
                code['run_desktop']()
            except Stop:
                pass
        finally:
            g['workflow'].CloudLogin = old[2]
            for key, value in (('TELECOM_APP_HOME', old[0]), ('TELECOM_LAUNCHED', old[1])):
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        if seen != {'app': False, 'gui': True}:
            fail('running program must hold only the gui lock, got %s' % seen)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    print('PASS running program lets the launcher lock go and holds telecom_gui.lock')


if __name__ == '__main__':
    gui_lock_checks()
    launcher_lock_release_check()
    server_checks()
    page_checks()
    app_checks()
    login_checks()
    print('PASS V234/V236 page close ends the program; starting again right away works')
