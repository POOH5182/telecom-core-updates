"""Google login and revision-safe cloud drawings for the Windows desktop app.

Bundled into the versioned workflow module to retain the three-file update protocol.
No privileged server keys or Google client secrets are shipped to the desktop.
"""
import base64
import ctypes
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import sqlite3
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

CLOUD_URL = 'https://fbjluujeorqhzihwmkii.supabase.co'
CLOUD_KEY = 'sb_publishable_hc5zIiTpjdTZLa9s_Oey8Q_qZH1cIko'
CLOUD_CALLBACK = 'http://127.0.0.1:43851/callback'
CLOUD_MAX_ZIP = 8 * 1024 * 1024
CLOUD_MAX_EXPANDED = 128 * 1024 * 1024
CLOUD_FILES = {'working.sqlite3', 'gis.sqlite3', 'before.sqlite3', 'after.sqlite3'}
# 테스트 프로그램 (2026-12-28): tools/test_channel.py flips this to True only in test-channel builds.
# Then the server is READ ONLY for this program: login, drawing list and downloads work, every
# save/delete/lock/share/approval call is refused here, before anything leaves the PC.
CLOUD_TEST_CHANNEL = False
CLOUD_TEST_READ_ACTIONS = frozenset({'profile', 'catalog', 'list', 'load', 'people', 'users', 'shares'})
CLOUD_TEST_NOTE = '🧪 테스트 프로그램 · 이 PC에만 저장 (진짜 도면은 안 바뀌어요)'


def cloud_test_home_marked(home=None, here=None):
    """A 테스트 프로그램 folder has test_channel.json (planning/test_channel.py). Checked at start so
    even a normal build that ends up in that folder stays read-only on the server."""
    homes = [home if home is not None else os.environ.get('TELECOM_APP_HOME')]
    try:
        folder = Path(here if here is not None else __file__).resolve().parent
        homes.append(folder)
        if folder.parent.name == 'program_versions':
            homes.append(folder.parent.parent)
    except (NameError, OSError, ValueError):
        pass
    for item in homes:
        try:
            if item and (Path(item) / 'test_channel.json').is_file():
                return True
        except (OSError, ValueError):
            pass
    return False


if not CLOUD_TEST_CHANNEL and cloud_test_home_marked():
    CLOUD_TEST_CHANNEL = True


def cloud_test_allows(path, body=None):
    """True when a request may leave the PC. Normal program: always. Test program: Google
    login/token only, or a telecom_call whose action only reads."""
    if not CLOUD_TEST_CHANNEL:
        return True
    if path.startswith('/auth/v1/token?'):
        return True
    if path == '/rest/v1/rpc/telecom_call' and isinstance(body, dict) and isinstance(body.get('request'), dict):
        return body['request'].get('action') in CLOUD_TEST_READ_ACTIONS
    return False


class CloudError(Exception):
    def __init__(self, message, code=''):
        super().__init__(message)
        self.code = code


class CloudNoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def cloud_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def cloud_json(path, data):
    cloud_atomic(path, json.dumps(data, ensure_ascii=False).encode('utf-8'))


def cloud_http(path, body=None, token=None):
    if not path.startswith('/') or path.startswith('//'):
        raise ValueError('Invalid API path')
    if not cloud_test_allows(path, body):
        raise CloudError('테스트 프로그램은 서버의 진짜 도면을 바꾸지 않아요 (저장·삭제·공유·잠금 막힘).', 'test_readonly')
    headers = {'apikey': CLOUD_KEY, 'Accept': 'application/json', 'User-Agent': 'Telecom-Core-Desktop'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = None
    if body is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(CLOUD_URL + path, data=data, headers=headers)
    try:
        with urllib.request.build_opener(CloudNoRedirect()).open(req, timeout=45) as response:
            content = response.read(13 * 1024 * 1024 + 1)
            if len(content) > 13 * 1024 * 1024:
                raise CloudError('서버 응답이 허용 크기를 초과했습니다.')
            return json.loads(content) if content else None
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read(4096))
        except (ValueError, OSError):
            detail = {}
        code = str(detail.get('code') or e.code)
        message = str(detail.get('message') or detail.get('msg') or detail.get('error_description') or '서버 요청 실패')
        friendly = {'DRAWING_CONFLICT': '다른 PC에서 수정된 도면입니다.',
                    'DRAWING_DELETED': '삭제된 도면입니다. 이 PC의 작업은 삭제 보관함에 보존됩니다.',
                    'APPROVAL_REQUIRED': '관리자 승인이 필요하거나 사용이 차단됐습니다.',
                    'GOOGLE_LOGIN_REQUIRED': 'Google 계정으로 다시 로그인해 주세요.',
                    'ADMIN_REQUIRED': '관리자 권한이 필요합니다.',
                    'DRAWING_LOCKED': '다른 사람이 이 도면을 쓰고 있습니다.',
                    'OWNER_REQUIRED': '도면 주인만 할 수 있어요.',
                    'SHARE_USER_NOT_FOUND': '승인된 사용자를 찾지 못했어요. 상대가 먼저 로그인하고 관리자 승인을 받아야 해요.',
                    'DRAWING_NOT_SAVED': '도면이 아직 서버에 저장되지 않았어요. 잠시 뒤 다시 누르세요.',
                    'NICKNAME_TOO_LONG': '별칭은 30자까지 쓸 수 있어요.',
                    'USER_NOT_FOUND_OR_ADMIN_PROTECTED': '그 사람을 찾지 못했거나 관리자 계정이라 바꿀 수 없어요.',
                    'INVALID_STATUS': '승인 상태를 다시 골라 주세요.',
                    'UNKNOWN_ACTION': '서버가 아직 공유 기능 준비가 안 됐어요 (서버 업데이트 필요).'}
        raise CloudError(friendly.get(message, message[:250]), code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise CloudError('서버에 연결할 수 없습니다. PC의 작업 내용은 보존됩니다.', 'network') from None


# A save/delete conflict or a drawing held by someone else. The server now answers PT409 (HTTP 409):
# SQLSTATE 40001 made PostgREST retry the same transaction forever and jammed the whole server
# (2026-12-28). 40001 is still accepted from servers that were not upgraded yet.
CONFLICT_CODES = ('PT409', '40001')


def korea_time_text(value):
    """V447: 서버 시간(세계표준시) -> 한국시간 'YYYY-MM-DD HH:MM'. 시간이 아닌 글은 그대로."""
    from datetime import datetime, timedelta
    text=str(value or '').strip()
    found=re.match(r'(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(?::\d\d(?:\.\d+)?)?\s*(?:Z|([+-])(\d\d):?(\d\d)?)?$',text)
    if not found:return text
    day,clock,sign,hours,minutes=found.groups()
    shift=timedelta(hours=int(hours or 0),minutes=int(minutes or 0))*(-1 if sign=='-' else 1)
    return (datetime.strptime(day+' '+clock,'%Y-%m-%d %H:%M')-shift+timedelta(hours=9)).strftime('%Y-%m-%d %H:%M')


def cloud_error_text(error):
    if getattr(error,'code','')=='57014' or 'canceling statement' in str(error).lower():
        return '서버 처리 시간 초과 · 클라우드 저장 확인 대기 · 자동 재시도합니다.'
    if getattr(error,'code','')=='network':
        return '서버 응답을 확인하지 못했습니다. 연결 복구 후 자동 재시도합니다.'
    return str(error)


def cloud_protect(data, decrypt=False):
    if os.name != 'nt':
        raise CloudError('로그인 정보 저장은 Windows에서 지원됩니다.')
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_ = [('length', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), buffer)
    output = Blob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise CloudError('Windows 로그인 정보 보호에 실패했습니다.')
    try:
        return ctypes.string_at(output.data, output.length)
    finally:
        kernel.LocalFree(output.data)


class CloudSession:
    def __init__(self, tokens, cache=None):
        self.tokens = dict(tokens)
        self.tokens.setdefault('expires_at', time.time() + int(tokens.get('expires_in', 3600)))
        self.cache = Path(cache) if cache else None
        self.profile = None
        self.lock = threading.RLock()

    def remember(self):
        if self.cache:
            try:
                cloud_atomic(self.cache, cloud_protect(json.dumps(self.tokens).encode()))
            except (CloudError, OSError):
                self.cache = None

    def refresh(self):
        tokens = cloud_http('/auth/v1/token?grant_type=refresh_token',
                            {'refresh_token': self.tokens['refresh_token']})
        self.tokens = dict(tokens, expires_at=time.time() + int(tokens.get('expires_in', 3600)))
        self.remember()

    def call(self, action, **values):
        with self.lock:
            if self.tokens['expires_at'] < time.time() + 60:
                self.refresh()
            result = cloud_http('/rest/v1/rpc/telecom_call',
                                {'request': dict(values, action=action)}, self.tokens['access_token'])
            if action == 'profile':
                self.profile = result
            return result


class CloudJobs:
    """All HTTP stays off Tk's thread; completions are applied by the Tk event loop."""
    def __init__(self, root):
        self.root = root
        self.busy = False
        self.closed = False
        self.results = queue.Queue()
        self.poll_id = self.root.after(100, self.poll)

    def stop(self):
        self.closed = True
        try:
            self.root.after_cancel(self.poll_id)
        except tk.TclError:
            pass

    def run(self, function, done, failed):
        if self.busy or self.closed:
            return False
        self.busy = True
        def work():
            try:
                result, error = function(), None
            except Exception as e:
                result, error = None, e
            self.results.put((done, failed, result, error))
        threading.Thread(target=work, daemon=True).start()
        return True

    def poll(self):
        if self.closed:
            return
        try:
            done, failed, result, error = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if error:
                failed(error)
            else:
                try:
                    done(result)
                except Exception as callback_error:
                    failed(callback_error)
        if not self.closed:
            self.poll_id = self.root.after(100, self.poll)


def cloud_google_login(cancel):
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    codes = queue.Queue()
    class Callback(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path != '/callback' or self.headers.get('Host') != '127.0.0.1:43851':
                self.send_error(404)
                return
            params = urllib.parse.parse_qs(parsed.query)
            if 'code' not in params and 'error' not in params:
                self.send_error(400)
                return
            codes.put(params)
            body = '<!doctype html><meta charset="utf-8"><title>통신 코어 도면</title><p>로그인 응답을 받았습니다. 이 탭은 닫고 통신 코어 도면 로그인 화면으로 돌아가 주세요.</p><script>setTimeout(function(){window.close()},1500)</script>'.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(body)
    try:
        server = http.server.HTTPServer(('127.0.0.1', 43851), Callback)
    except OSError:
        raise CloudError('로그인 포트가 사용 중입니다. 다른 통신 코어 프로그램을 닫고 다시 시도하세요.') from None
    try:
        server.timeout = 0.5
        url = CLOUD_URL + '/auth/v1/authorize?' + urllib.parse.urlencode({
            'provider': 'google', 'redirect_to': CLOUD_CALLBACK, 'code_challenge': challenge,
            'code_challenge_method': 's256', 'prompt': 'select_account'})
        if not webbrowser.open(url):
            raise CloudError('브라우저를 열지 못했습니다. 기본 브라우저 설정을 확인하세요.')
        deadline = time.monotonic() + 180
        while codes.empty() and not cancel.is_set() and time.monotonic() < deadline:
            server.handle_request()
        if codes.empty():
            raise CloudError('로그인이 취소됐거나 시간이 지났습니다. 다시 시도해 주세요.')
        params = codes.get()
        if params.get('error'):
            raise CloudError('Google 로그인이 완료되지 않았습니다. 계정과 로그인 설정을 확인해 주세요.')
        return cloud_http('/auth/v1/token?grant_type=pkce',
                          {'auth_code': params['code'][0], 'code_verifier': verifier})
    finally:
        server.server_close()


class CloudLogin(tk.Tk):
    def __init__(self, namespace, home):
        super().__init__()
        self.title('통신 코어 도면 · Google 로그인')
        self.geometry('590x380')
        self.minsize(530,340)
        self.configure(bg='#172033')
        self.session = None
        self.candidate = None
        self.home = Path(home)
        self.cache = self.home / 'cloud_login.bin'
        self.cancel = threading.Event()
        self.jobs = CloudJobs(self)
        self.protocol('WM_DELETE_WINDOW', self.close)
        tk.Label(self, text='통신 코어 도면', bg='#172033', fg='white',
                 font=('Malgun Gothic',20,'bold')).pack(pady=(30,8))
        tk.Label(self, text='Google 계정으로 로그인하고 내 도면을 이어서 작업하세요.',
                 bg='#172033', fg='#d7e1ef', font=('Malgun Gothic',10)).pack(pady=6)
        self.info = tk.StringVar(value='처음 로그인한 사용자는 관리자 승인이 필요합니다.')
        tk.Label(self, textvariable=self.info, bg='#172033', fg='#ffe08a',
                 wraplength=500, font=('Malgun Gothic',10)).pack(pady=20)
        self.login_button = ttk.Button(self, text='Google 계정으로 로그인', command=self.login)
        self.login_button.pack(ipadx=25, ipady=8)
        self.check_button = ttk.Button(self, text='승인 상태 다시 확인', command=self.check)
        self.check_button.pack(pady=10)
        self.remember = tk.BooleanVar(value=True)
        ttk.Checkbutton(self, text='이 PC에서 로그인 유지', variable=self.remember).pack()
        self.resume_id = self.after(150,self.resume)
        # V216: the same login as an HTML page (this window stays usable too).
        self.web = None
        self.web_state = None
        self.web_pump_id = None
        if namespace.get('AUTO_HTML_ON_START') and login_view_enabled(self.home):
            try:
                self.start_web(namespace)
            except Exception:
                self.stop_web()
            else:
                # V228: only the HTML login page is on screen; this window is hidden
                # (not even in the taskbar). The page's 「로그인 창 보기」 brings it back.
                # V239: hidden right away (it used to show for a moment first).
                self.hide_for_web()
                self.after(300, self.hide_for_web)

    def start_web(self, namespace):
        state = login_view_state()
        state['info'] = self.info.get()
        self.web_state = state
        namespace['LOGIN_WEB'] = state
        self.info.trace_add('write', lambda *args: state.__setitem__('info', self.info.get()))
        version = str(namespace.get('APP_VERSION_LABEL', ''))
        self.web = WorkViewServer({
            'page': lambda: login_view_document({'token': self.web.token, 'version': version}),
            'status': lambda: login_view_status(state),
            'login': self.web_login, 'check': self.web_check, 'show': self.web_show}, direct=('page', 'status'))
        state['_server'] = self.web
        self.web_pump_id = self.after(60, self.web_pump)
        webbrowser.open(self.web.url())
        # V228: starting the program again while this hidden window waits opens
        # this page again (the program's work_view_open_record format).
        try:
            record = self.home / 'data' / 'work_view_open.json'
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(json.dumps({'url': self.web.url(), 'pid': os.getpid()}), encoding='utf-8')
        except OSError:
            pass

    def web_pump(self):
        self.web_pump_id = None
        if not self.web or self.web.closed:
            return
        gone = False
        try:
            self.web.pump()
            # V234: the login page (the only thing on screen) was closed while this
            # window is hidden -> end instead of staying invisible in the background.
            gone = (self.web_state is not None and not self.web_state.get('approved') and not self.jobs.busy
                    and self.state() == 'withdrawn' and self.web.page_gone(20, 300))
        finally:
            if self.web_state is not None:
                self.web_state['busy'] = bool(self.jobs.busy)
            try:
                self.web_pump_id = self.after(10, self.close) if gone else self.after(60, self.web_pump)
            except tk.TclError:
                pass

    def web_login(self, payload):
        remember = bool(payload.get('remember', True))
        self.remember.set(remember)
        self.web_state['remember'] = remember
        if self.jobs.busy:
            raise ValueError('로그인을 처리하고 있습니다. 잠시 기다려 주세요.')
        self.login()
        return {'ok': True}

    def web_check(self, payload):
        if not self.candidate:
            raise ValueError('먼저 Google 계정으로 로그인하세요.')
        self.check()
        return {'ok': True}

    def hide_for_web(self):
        try:
            if self.web is not None and not self.web.closed:
                self.withdraw()
        except tk.TclError:
            pass

    def web_show(self, payload):
        try:
            self.deiconify(); self.lift(); self.attributes('-topmost', True)
            self.after(400, lambda: self.attributes('-topmost', False)); self.focus_force()
        except tk.TclError:
            pass
        return {'ok': True}

    def stop_web(self, keep_status=False):
        """keep_status: the page keeps reading its status (approved -> 작업도면 address)."""
        if self.web_pump_id:
            try:
                self.after_cancel(self.web_pump_id)
            except tk.TclError:
                pass
            self.web_pump_id = None
        web = self.web
        if web is None:
            return
        web.closed = True
        web.pump()
        if not keep_status:
            web.close_later(0)

    def resume(self):
        if not self.cache.exists():
            return
        try:
            tokens = json.loads(cloud_protect(self.cache.read_bytes(), decrypt=True))
            self.candidate = CloudSession(tokens, self.cache)
        except Exception:
            self.info.set('저장된 로그인을 사용할 수 없습니다. Google 계정으로 로그인해 주세요.')
            return
        self.info.set('저장된 계정의 승인 상태를 확인하고 있습니다…')
        self.jobs.run(lambda:(self.candidate.refresh(),self.candidate.call('profile'))[1],self.checked,self.failed)

    def login(self):
        if self.jobs.busy:
            return
        self.cancel.clear()
        self.info.set('브라우저에서 Google 로그인을 완료해 주세요.')
        remember = self.remember.get()
        def work():
            session = CloudSession(cloud_google_login(self.cancel), self.cache if remember else None)
            session.call('profile')
            return session
        def done(session):
            if not remember:
                self.cache.unlink(missing_ok=True)
            self.candidate = session
            self.checked(session.profile)
        self.jobs.run(work,done,self.failed)

    def check(self):
        if self.candidate:
            self.jobs.run(lambda:self.candidate.call('profile'),self.checked,self.failed)

    def checked(self, profile):
        self.candidate.remember()
        if self.web_state is not None:
            self.web_state['email'] = str(profile.get('email') or '')
            self.web_state['status'] = str(profile.get('status') or '')
        if profile['status'] == 'approved':
            if self.web_state is not None:
                self.web_state['approved'] = True
                self.stop_web(keep_status=True)
            self.session = self.candidate
            self.jobs.stop()
            self.after_cancel(self.resume_id)
            self.destroy()
        else:
            state = '관리자 승인 대기 중입니다.' if profile['status']=='pending' else '사용이 차단된 계정입니다. 관리자에게 확인해 주세요.'
            self.info.set(profile['email']+'\n'+state)

    def failed(self, error):
        self.info.set(str(error))

    def close(self):
        if self.web_state is not None and not self.web_state.get('approved') and self.web is not None:
            # V236: ending (not moving on to the drawing) -> a new start waits, not reopens.
            try:
                (self.home / 'data' / 'work_view_open.json').write_text(json.dumps({'closing': True, 'pid': os.getpid()}), encoding='utf-8')
            except OSError:
                pass
        if self.web_state is not None:
            self.web_state['closed'] = True
        self.stop_web(keep_status=True)
        if self.web is not None:
            self.web.close_later(5)
        self.cancel.set()
        self.jobs.stop()
        self.after_cancel(self.resume_id)
        self.destroy()


def cloud_sqlite_copy(source, destination):
    from contextlib import closing
    with closing(sqlite3.connect(Path(source).resolve().as_uri()+'?mode=ro',uri=True)) as src:
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst)
            dst.commit()


def cloud_edit_note(stores, since):
    """V327: 「무엇을 고쳤는지」 for the shared-drawing edit record: the change
    labels (변경 기록) made after `since`, e.g. '코어 수정 ×3 · 케이블 추가'."""
    seen, labels, newest = set(), [], since or ''
    for store in stores:
        try:
            if isinstance(store, (str, Path)):
                path = Path(store)
                if not path.is_file():
                    continue
                conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
                try:
                    rows = conn.execute('SELECT id,label,created_at FROM history_groups WHERE undone=0 AND created_at>? ORDER BY rowid', (since or '',)).fetchall()
                finally:
                    conn.close()
            else:
                rows = store.execute('SELECT id,label,created_at FROM history_groups WHERE undone=0 AND created_at>? ORDER BY rowid', (since or '',)).fetchall()
        except sqlite3.Error:
            continue
        for gid, label, created in rows:
            if gid in seen:
                continue
            seen.add(gid)
            labels.append(str(label or '수정').strip() or '수정')
            newest = max(newest, str(created or ''))
    counts = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    parts = [label + (' ×' + str(n) if n > 1 else '') for label, n in counts.items()]
    text = ' · '.join(parts[:8]) + (' 외 ' + str(len(parts) - 8) + '가지' if len(parts) > 8 else '')
    return text[:600], newest


def cloud_bundle(store, scenario_folder):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        if isinstance(store,(str,Path)):
            cloud_sqlite_copy(store,folder/'working.sqlite3')
        else:
            store.backup_to(folder/'working.sqlite3')
        for name in ('gis','before','after'):
            source = Path(scenario_folder)/(name+'.sqlite3')
            if source.exists():
                cloud_sqlite_copy(source,folder/source.name)
        cloud_stage_pack(folder,Path(scenario_folder))
        output = io.BytesIO()
        with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.iterdir()):
                item=zipfile.ZipInfo(path.name,(2026,1,1,0,0,0))
                item.compress_type=zipfile.ZIP_DEFLATED
                archive.writestr(item,path.read_bytes())
        data=output.getvalue()
        if len(data)>CLOUD_MAX_ZIP:
            raise CloudError('도면의 압축 크기가 8MB를 넘었습니다. 작업은 PC에 저장되며 동기화는 보류됩니다.')
        return data


CLOUD_STAGE_TABLE = 'cloud_stage_files'
CLOUD_STAGE_NAMES = ('stage1', 'stage2')


def _cloud_stage_pair(path):
    try:
        conn = sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True)
        try:
            row = conn.execute("SELECT value FROM meta WHERE key='stage_pair'").fetchone()
        finally:
            conn.close()
        return 'gis' if row and str(row[0] or '') == 'gis' else 'field'
    except sqlite3.Error:
        return 'field'


def _cloud_stage_strip(path):
    conn = sqlite3.connect(str(path))
    try:
        conn.execute('DROP TABLE IF EXISTS '+CLOUD_STAGE_TABLE)
        conn.commit()
    finally:
        conn.close()


def cloud_stage_pack(folder, scenario_folder):
    """5단계 ①② (stage1/stage2.sqlite3) travel INSIDE an existing bundle file, in table
    cloud_stage_files, because older programs refuse any extra file name in the zip
    (CLOUD_FILES). The table goes into before.sqlite3 (older programs keep that file
    whole: they load it, edit it and save it back), else working.sqlite3.
    When ①② are open, working.sqlite3 is the live ①: it travels as stage1 and the
    bundle's working becomes ③ (before.sqlite3), so an older program opens ③."""
    folder = Path(folder)
    work = folder/'working.sqlite3'
    data = {}
    if _cloud_stage_pair(work) == 'gis':
        data['stage1'] = work.read_bytes()
        if (folder/'before.sqlite3').exists():
            shutil.copyfile(folder/'before.sqlite3', work)
        else:
            conn = sqlite3.connect(str(work))
            try:
                conn.execute("DELETE FROM meta WHERE key='stage_pair'")
                conn.commit()
            finally:
                conn.close()
    for name in CLOUD_STAGE_NAMES:
        source = Path(scenario_folder)/(name+'.sqlite3')
        if name not in data and source.exists():
            temp = folder/(name+'.copy')
            cloud_sqlite_copy(source, temp)
            data[name] = temp.read_bytes()
            temp.unlink()
    for name in ('working.sqlite3', 'before.sqlite3', 'after.sqlite3', 'gis.sqlite3'):
        if (folder/name).exists():
            _cloud_stage_strip(folder/name)
    if not data:
        return False
    target = folder/'before.sqlite3' if (folder/'before.sqlite3').exists() else work
    stamp = time.strftime('%Y-%m-%dT%H:%M:%S')
    conn = sqlite3.connect(str(target))
    try:
        conn.execute('CREATE TABLE '+CLOUD_STAGE_TABLE+'(name TEXT PRIMARY KEY, stamp TEXT, data BLOB)')
        conn.executemany('INSERT INTO '+CLOUD_STAGE_TABLE+' VALUES(?,?,?)', [(k, stamp, sqlite3.Binary(v)) for k, v in sorted(data.items())])
        conn.commit()
    finally:
        conn.close()
    return True


def cloud_stage_unpack(working, scenario_folder):
    """Take ①② back out of an installed bundle (any of before / working / after / gis,
    newest stamp wins) into stage1/stage2.sqlite3, then drop the carrier table."""
    folder = Path(scenario_folder)
    found = {}
    for path in (folder/'before.sqlite3', Path(working), folder/'after.sqlite3', folder/'gis.sqlite3'):
        if not path.exists():
            continue
        try:
            conn = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
            try:
                if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (CLOUD_STAGE_TABLE,)).fetchone():
                    continue
                rows = conn.execute('SELECT name, stamp, data FROM '+CLOUD_STAGE_TABLE).fetchall()
            finally:
                conn.close()
        except sqlite3.Error:
            continue
        for name, stamp, blob in rows:
            if name in CLOUD_STAGE_NAMES and isinstance(blob, bytes) and blob.startswith(b'SQLite format 3\x00'):
                if name not in found or str(stamp or '') > found[name][0]:
                    found[name] = (str(stamp or ''), blob)
        _cloud_stage_strip(path)
    for name, (stamp, blob) in found.items():
        target = folder/(name+'.sqlite3')
        cloud_atomic(target, blob)
        conn = sqlite3.connect(str(target))
        try:
            ok = conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        finally:
            conn.close()
        if not ok:
            target.unlink()
            raise CloudError('도면의 ①·② 단계 파일 검증에 실패했습니다.')
    return sorted(found)


def cloud_unpack(data):
    if len(data)>CLOUD_MAX_ZIP:
        raise CloudError('도면 파일이 허용 크기를 초과했습니다.')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos=archive.infolist()
        names=[i.filename for i in infos]
        if not names or 'working.sqlite3' not in names or len(names)!=len(set(names)) or not set(names)<=CLOUD_FILES:
            raise CloudError('도면 파일 구성이 올바르지 않습니다.')
        if sum(i.file_size for i in infos)>CLOUD_MAX_EXPANDED:
            raise CloudError('도면의 압축 해제 크기가 허용 범위를 넘었습니다.')
        contents={name:archive.read(name) for name in names}
    with tempfile.TemporaryDirectory() as temp:
        for name,content in contents.items():
            if not content.startswith(b'SQLite format 3\x00'):
                raise CloudError('올바른 SQLite 도면이 아닙니다.')
            path=Path(temp)/name
            path.write_bytes(content)
            conn=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
            try:
                if conn.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                    raise CloudError('손상된 도면입니다. PC의 기존 작업을 유지합니다.')
                tables={r[0] for r in conn.execute("select name from sqlite_master where type='table'")}
                if not {'nodes','cables','cores','splices'}<=tables:
                    raise CloudError('통신 코어 도면 파일이 아닙니다.')
            finally:
                conn.close()
    return contents


class CloudController:
    # V327 공유 도면 defaults (set per program run in __init__).
    lock_session = ''
    lock_supported = None
    lock_state = None
    lock_at = 0
    lock_release = None
    open_refused = None
    web_shares = False

    def __init__(self, app, session, namespace, root_home):
        self.app, self.session, self.ns = app, session, namespace
        self.root_home = Path(root_home)
        self.home = self.ns['app_dir']()
        self.index_path = self.home/'cloud_index.json'
        try:
            self.index = json.loads(self.index_path.read_bytes())
            if self.index.get('owner') != session.profile['user_id']:
                raise ValueError('Wrong account')
        except FileNotFoundError:
            self.index = {'owner':session.profile['user_id'],'docs':{},'current':None}
        self.current = None
        self.switching = False
        self.closing = False
        self.logout_requested = False
        self.access_lost = False
        self.retry_at = 0
        self.refresh_at = 0
        self.dialog = None
        self.jobs = CloudJobs(app)
        self.bar = tk.Frame(app,bg='#eaf0f8',padx=8,pady=5)
        self.bar.pack(fill='x',before=app.winfo_children()[0])
        role='관리자 · 사용자' if session.profile['role']=='admin' else '사용자'
        ttk.Label(self.bar,text=session.profile['email']+' · '+role).pack(side='left',padx=4)
        ttk.Button(self.bar,text='내 도면',command=self.projects).pack(side='left',padx=4)
        ttk.Button(self.bar,text='지금 동기화',command=self.sync_now).pack(side='left',padx=4)
        if session.profile['role']=='admin':
            ttk.Button(self.bar,text='사용자 승인 관리',command=self.admin).pack(side='left',padx=4)
        ttk.Button(self.bar,text='로그아웃',command=self.logout).pack(side='right',padx=4)
        self.status=tk.StringVar(value='내 도면을 불러오고 있습니다…')
        self.status_label=tk.Label(self.bar,textvariable=self.status,bg='#eaf0f8',fg='#155e42')
        self.status_label.pack(side='right',padx=10)
        # V232: when the program starts with the HTML screen, drawings are picked in
        # the page (도면 고르기), so the 「내 도면」 window does not pop up.
        self.projects_id = None if getattr(app,'_work_view_html_start',False) else self.app.after(200,self.projects)
        self.web_catalog = None
        self.web_delete_state = None
        self.web_rename_state = None
        self.web_catalog_at = 0
        self.web_catalog_error = ''
        # V327 공유 도면: one editor at a time. This program run's lock id; the
        # server lock lasts 3 minutes and is renewed while the drawing is open.
        self.lock_session = str(uuid.uuid4())
        self.lock_supported = None
        self.lock_state = None
        self.lock_at = 0
        self.lock_release = None
        self.open_refused = None
        if CLOUD_TEST_CHANNEL:
            self.lock_supported=False  # no server edit lock: the test program edits its own copies
        self.tick_id = self.app.after(2000,self.tick)

    def persist(self):
        if self.index_path.exists():
            cloud_atomic(self.index_path.with_suffix('.previous.json'),self.index_path.read_bytes())
        cloud_json(self.index_path,self.index)

    def entry(self, drawing_id=None):
        return self.index['docs'][drawing_id or self.current]

    def working(self, entry):
        stem=entry['stem']
        if not re.fullmatch(r'[a-f0-9_]{32,70}',stem):
            raise CloudError('도면 저장 경로가 올바르지 않습니다.')
        folder=self.home/'data'/'cloud'
        folder.mkdir(parents=True,exist_ok=True)
        return folder/(stem+'.sqlite3')

    def outbox(self):
        folder=self.home/'cloud_outbox'
        folder.mkdir(parents=True,exist_ok=True)
        return folder

    def signature(self):
        if not self.current:
            return ''
        stats=[]
        for name in ('gis','before','after'):
            p=self.app.scenario_path(name)
            stats.append([p.stat().st_mtime_ns,p.stat().st_size] if p.exists() else None)
        return json.dumps([self.app.store.data_revision(),stats,self.app.scenario_kind()])

    def editable_idle(self):
        return not (self.app.store.conn.hold_commit or self.app.store._history_depth or self.app.pending_drag)

    def save_status(self,drawing_id=None):
        drawing_id=drawing_id or self.current
        if not drawing_id:return '클라우드 도면 선택 필요'
        if CLOUD_TEST_CHANNEL:return CLOUD_TEST_NOTE
        if self.access_lost:return '클라우드 저장 미완료 · 로그인 또는 계정 승인 확인 필요'
        entry=self.entry(drawing_id)
        pending=(self.outbox()/(drawing_id+'.json')).exists()
        if drawing_id==self.current and not pending and entry.get('synced_signature')==self.signature() and entry.get('synced_name')==entry['name']:
            return '클라우드 저장 완료'+(' · '+entry['synced_at'] if entry.get('synced_at') else '')
        issue=getattr(self,'sync_errors',{}).get(drawing_id)
        if issue:return '클라우드 저장 미완료 · '+issue
        return '클라우드 전송 중…' if self.jobs.busy else '클라우드 저장 대기 · 자동 재시도합니다.'

    def publish_save_status(self):
        text=self.save_status()
        self.status.set(text)
        self.status_label.configure(fg='#155e42' if text.startswith('클라우드 저장 완료') or CLOUD_TEST_CHANNEL else '#a03c16')

    def view_only(self, drawing_id=None):
        """V327: '' when this PC may edit the open drawing, else who is using it."""
        state = self.lock_state
        if not state or state.get('mode') != 'view' or state.get('id') != (drawing_id or self.current):
            return ''
        return state.get('holder') or '다른 사용자'

    def edit_block(self):
        holder = self.view_only()
        if not holder:
            return ''
        return '「'+holder+'」님이 이 도면을 쓰고 있어서 지금은 보기만 할 수 있어요. 그분이 프로그램을 닫으면 「✏ 편집 시작」을 누르세요.'

    def capture(self):
        if not self.current or CLOUD_TEST_CHANNEL:
            # Test program: edits stay in this PC's test folder; nothing is queued for the server.
            return
        if self.view_only():
            return
        if not self.editable_idle():
            raise CloudError('진행 중인 편집을 마친 뒤 동기화합니다.')
        path=self.outbox()/(self.current+'.json')
        if path.exists():
            return
        entry=self.entry()
        signature=self.signature()
        if entry.get('synced_signature')==signature and entry.get('synced_name')==entry['name']:
            return
        data=cloud_bundle(self.app.store,self.app.scenario_folder())
        digest=hashlib.sha256(data).hexdigest()
        if entry.get('synced_sha')==digest and entry.get('synced_name')==entry['name']:
            entry['synced_signature']=signature
            self.persist()
            return
        stores=[self.app.store.conn]+[self.app.scenario_path(k) for k in ('before','after')]
        note,since=cloud_edit_note(stores,entry.get('note_since') or entry.get('opened_at') or '')
        request={'id':self.current,'name':entry['name'],'base_revision':entry.get('base_revision',0),
                 'operation_id':str(uuid.uuid4()),'sha256':digest,'note':note,
                 'payload':base64.b64encode(data).decode(),'_signature':signature,'_note_since':since}
        cloud_json(path,request)
        self.status.set('PC 저장 완료 · 클라우드 동기화 대기')

    def send_next(self, done=None, failed=None):
        if self.jobs.busy:
            return False
        if CLOUD_TEST_CHANNEL:
            # Test program: never uploads (no saves, copies, renames or deletes go out).
            self.publish_save_status()
            if done:
                done()
            return True
        self.queue_drawing_copies()
        # Complete quarantine after an interrupted index/outbox transition.
        for drawing_id in self.index.get('deleted',{}):
            self.quarantine_outbox(drawing_id)
        pending=sorted(self.outbox().glob('*.json'))
        if not pending:
            self.publish_save_status()
            if done:
                done()
            return True
        path=pending[0]
        request=json.loads(path.read_bytes())
        drawing_id=str(uuid.UUID(request['id']))
        if path.stem!=drawing_id or drawing_id not in self.index['docs']:
            raise CloudError('계정의 동기화 대기 파일을 확인해 주세요.')
        self.status.set('클라우드에 저장하는 중…')
        if hasattr(self,'sync_errors'):self.sync_errors.pop(drawing_id,None)
        def work():
            return self.session.call('save',session_id=self.lock_session,**{k:v for k,v in request.items() if not k.startswith('_')})
        def succeeded(result):
            try:
                if (result.get('id')!=drawing_id or result.get('sha256')!=request['sha256']
                        or result.get('revision')!=request['base_revision']+1):
                    raise CloudError('서버 저장 확인 응답이 일치하지 않습니다. 대기 파일을 보존합니다.')
                entry=self.entry(drawing_id)
                entry.update(base_revision=result['revision'],synced_sha=request['sha256'],
                             synced_name=request['name'],synced_signature=request['_signature'],synced_at=time.strftime('%H:%M:%S'))
                if request.get('_note_since'):entry['note_since']=request['_note_since']
                self.persist()
                path.unlink(missing_ok=True)
                # An acknowledgement covers only its captured revision. Queue edits
                # made during upload before reporting completion or switching files.
                if self.current and self.editable_idle():self.capture()
                self.send_next(done,failed)
            except Exception as error:
                self.failed(error,drawing_id)
                if failed:failed(error)
        def failure(error):
            lost=isinstance(error,CloudError) and error.code=='42501' and str(error)=='DRAWING_NOT_FOUND'
            if isinstance(error,CloudError) and (error.code=='PT410' or lost):
                # V327: deleted, or no longer shared with this account: keep the PC copy
                # and unsent work in 삭제 보관함 instead of locking the account.
                try:
                    self.archive_deleted(drawing_id)
                    self.send_next(done,failed)
                except Exception as problem:
                    self.failed(problem,drawing_id)
                    if failed:failed(problem)
                return
            if isinstance(error,CloudError) and error.code in CONFLICT_CODES:
                # Keep both revisions: local changes become a distinct cloud drawing.
                if '_conflict_id' not in request:
                    entry=dict(self.entry(drawing_id))
                    entry.update(name=(entry['name'][:75]+' · 충돌 보관 '+time.strftime('%m-%d %H-%M')),
                                 base_revision=0,synced_sha=None,synced_signature=None)
                    request.update(_conflict_id=str(uuid.uuid4()),_conflict_entry=entry,
                                   _conflict_operation_id=str(uuid.uuid4()))
                    # Persist the split decision before changing the index so a crash can resume it.
                    cloud_json(path,request)
                new_id=request['_conflict_id']
                entry=dict(request['_conflict_entry'])
                new_request={k:v for k,v in request.items() if not k.startswith('_conflict')}
                new_request.update(id=new_id,name=entry['name'],base_revision=0,
                                   operation_id=request['_conflict_operation_id'])
                self.index['docs'][new_id]=entry
                # Original cache is intentionally not reused for the server's newer original.
                self.index['docs'][drawing_id] = dict(self.entry(drawing_id),stem=uuid.uuid4().hex,
                                                     synced_signature=None)
                if self.current==drawing_id:
                    self.current=new_id
                    self.index['current']=new_id
                self.persist()
                cloud_json(self.outbox()/(new_id+'.json'),new_request)
                path.unlink(missing_ok=True)
                self.app.update_title()
                if getattr(self.app,'_work_view_html_start',False):
                    self.open_refused={'id':new_id,'text':'다른 사람(또는 다른 PC)의 변경과 겹쳐서 이 PC의 작업은 “'+entry['name']+'”으로 따로 보관했어요.','notice':True}
                else:
                    messagebox.showinfo('동시에 수정된 도면',
                        '다른 PC의 변경과 겹쳤습니다.\n이 PC의 작업은 “'+entry['name']+'”으로 따로 보관합니다.\n다른 PC의 원본도 내 도면 목록에 그대로 남습니다.',parent=self.app)
                self.send_next(done,failed)
                return
            self.failed(error,drawing_id)
            if failed:
                failed(error)
        return self.jobs.run(work,succeeded,failure)

    def failed(self,error,drawing_id=None):
        self.retry_at=time.monotonic()+20
        if not hasattr(self,'sync_errors'):self.sync_errors={}
        self.sync_errors[drawing_id or self.current]=cloud_error_text(error)
        self.status.set('클라우드 동기화 미완료 · '+cloud_error_text(error))
        self.status_label.configure(fg='#a03c16')
        if isinstance(error,CloudError) and error.code in ('42501','401','PGRST301'):
            self.access_lost=True
            if self.dialog and self.dialog.winfo_exists():
                self.dialog.destroy()
            notice=tk.Toplevel(self.app)
            notice.title('계정 확인 필요')
            ttk.Label(notice,text='로그인 또는 관리자 승인을 다시 확인해야 합니다.\n현재 작업은 이 계정의 PC 저장 공간에 보존됩니다.',padding=20).pack()
            ttk.Button(notice,text='저장하고 종료',command=self.finish_close).pack(pady=15)
            notice.protocol('WM_DELETE_WINDOW',self.finish_close)
            notice.grab_set()

    def sync_now(self):
        if self.jobs.busy or self.access_lost or getattr(self,'delete_review',False):
            return
        try:
            self.capture()
            self.send_next()
        except Exception as error:
            self.failed(error)

    def tick(self):
        if self.closing:
            return
        try:
            if (self.current and self.lock_supported is not False and not self.access_lost and not self.jobs.busy
                    and time.monotonic()>=self.lock_at and not getattr(self,'delete_review',False)):
                self.lock_heartbeat()
            elif not getattr(self,'delete_review',False) and not self.access_lost and not self.jobs.busy and (self.current or any(self.outbox().glob('*.json')) or any(e.get('copy_pending') for e in self.index['docs'].values())) and time.monotonic()>=self.retry_at:
                if self.editable_idle():
                    self.capture()
                if any(self.outbox().glob('*.json')) or any(e.get('copy_pending') for e in self.index['docs'].values()):
                    self.send_next()
                elif self.current and time.monotonic()>=self.refresh_at and not self.has_dialogs():
                    self.refresh_at=time.monotonic()+20
                    self.poll_remote()
        except Exception as error:
            self.failed(error)
        if not self.closing:
            self.tick_id = self.app.after(2000,self.tick)

    def has_dialogs(self):
        return any(isinstance(w,tk.Toplevel) and w.winfo_exists() for w in self.app.winfo_children())

    def poll_remote(self):
        if CLOUD_TEST_CHANNEL:
            return  # test copies change only when the user asks (test_refresh)
        drawing_id=self.current
        signature=self.signature()
        def checked(catalog):
            rows=self.reconcile_catalog(catalog)
            row=next((r for r in rows if r['id']==drawing_id),None)
            if not row or self.current!=drawing_id or self.signature()!=signature or self.has_dialogs():
                return
            if row['revision']>self.entry()['base_revision']:
                self.fetch_drawing(drawing_id,expected_signature=signature)
        self.jobs.run(lambda:self.session.call('catalog',session_id=self.lock_session),checked,self.failed)

    def delete_idle(self):
        if not self.editable_idle() or getattr(self.app,'_saving_now',False):
            raise CloudError('진행 중인 편집·저장을 먼저 마쳐 주세요.')
        if stage_open_editors(self.app):
            raise CloudError('열린 케이블·함체·코어 편집창을 먼저 저장하거나 닫아 주세요. 입력 내용은 유지됩니다.')

    def quarantine_outbox(self,drawing_id):
        drawing_id=str(uuid.UUID(drawing_id))
        path=self.outbox()/(drawing_id+'.json')
        if path.exists():
            cloud_atomic(self.home/'cloud_deleted'/drawing_id/'pending.json',path.read_bytes())
            path.unlink()

    def archive_deleted(self,drawing_id,name=None):
        """Hide one confirmed tombstone, preserving snapshots and unsent local work."""
        drawing_id=str(uuid.UUID(drawing_id));entry=self.index['docs'].get(drawing_id)
        active=self.current==drawing_id
        if active:self.delete_idle()
        if entry:
            path=self.working(entry)
            if path.exists():
                data=cloud_bundle(self.app.store if active else path,self.home/'scenarios'/entry['stem'])
                cloud_atomic(self.home/'cloud_deleted'/drawing_id/'drawing.zip',data)
        previous=json.loads(json.dumps(self.index))
        self.index.setdefault('deleted',{})[drawing_id]={'name':name or (entry or {}).get('name','삭제된 도면'),'entry':entry}
        self.index['docs'].pop(drawing_id,None)
        if self.index.get('current')==drawing_id:self.index['current']=None
        try:self.persist()
        except Exception:
            self.index=previous
            raise
        # A failed quarantine is recoverable from the durable tombstone at next send.
        try:self.quarantine_outbox(drawing_id)
        finally:
            if active:
                self.current=None;self.switching=True
                try:self.app.switch_project(self.home/'data'/('unselected_'+uuid.uuid4().hex+'.sqlite3'))
                finally:self.switching=False
                if not self.closing and not getattr(self.app,'_work_view_html_start',False):self.app.after(0,self.projects)
        self.status.set('도면 삭제 완료 · 이 PC의 작업과 전송 대기 내용은 삭제 보관함에 보존됩니다.')

    def reconcile_catalog(self,catalog):
        if not isinstance(catalog,dict) or not isinstance(catalog.get('drawings'),list) or not isinstance(catalog.get('deleted'),list):
            raise CloudError('도면 목록 응답이 올바르지 않습니다.')
        for row in catalog['deleted']:
            key=str(uuid.UUID(row['id']))
            if key not in self.index.get('deleted',{}) or key in self.index['docs']:
                self.archive_deleted(key,row['name'])
        return [row for row in catalog['drawings'] if row['id'] not in self.index.get('deleted',{})]

    def delete_drawing(self,row,changed=None):
        if self.access_lost or self.closing:return
        parent=self.dialog if self.dialog and self.dialog.winfo_exists() else self.app
        if self.jobs.busy:
            messagebox.showinfo('도면 삭제','진행 중인 동기화가 끝난 뒤 다시 눌러 주세요.',parent=parent);return
        try:self.delete_idle()
        except Exception as error:
            messagebox.showwarning('도면 삭제 보류',str(error),parent=parent);return
        drawing_id=str(uuid.UUID(row['id']));name=row['name']
        if drawing_id in self.index.get('deleted',{}):return
        self.delete_review=True
        try:
            confirmed=messagebox.askyesno('도면 삭제 확인','“'+name+'” 도면을 목록에서 삭제할까요?\n\n'
                '같은 계정의 다른 PC 목록에서도 삭제됩니다.\nGIS·현장반영·후도면을 포함한 도면 전체가 대상입니다.\n'
                '이 PC에 저장된 작업과 전송 대기 내용은 삭제 보관함에 보존합니다.',parent=parent,default='no')
        finally:self.delete_review=False
        if not confirmed or self.access_lost or self.closing or self.jobs.busy:return
        try:
            self.delete_idle()
            entry=self.index['docs'].get(drawing_id)
            if entry and self.working(entry).exists():
                data=cloud_bundle(self.app.store if self.current==drawing_id else self.working(entry),self.home/'scenarios'/entry['stem'])
                cloud_atomic(self.home/'cloud_deleted'/drawing_id/'drawing.zip',data)
            request=dict(id=drawing_id,name=name,base_revision=int(row.get('revision',0)),operation_id=str(uuid.uuid4()))
        except Exception as error:
            messagebox.showwarning('도면 삭제 보류',str(error),parent=parent);return
        def deleted(result):
            try:
                if result.get('id')!=drawing_id or result.get('deleted') is not True:raise CloudError('서버에서 삭제 완료를 확인하지 못했습니다.')
                self.archive_deleted(drawing_id,name)
                if changed:changed()
            except Exception as error:failure(error)
        def failure(error):
            self.failed(error,drawing_id)
            messagebox.showwarning('도면 삭제 확인 필요',
                '다른 PC에서 도면이 변경되었습니다. 새로고침 후 다시 확인해 주세요.' if isinstance(error,CloudError) and error.code in CONFLICT_CODES
                else '삭제 완료를 확인하지 못했습니다. 작업은 보존됩니다.\n목록을 새로고침하거나 다시 시도해 주세요.\n'+str(error),parent=parent)
        self.jobs.run(lambda:self.session.call('delete',**request),deleted,failure)

    def test_refresh(self):
        """Test program 「진짜 도면 다시 가져오기」: forget this PC's test copies and download the
        open drawing again from the server (read only). Other drawings download when opened."""
        if not CLOUD_TEST_CHANNEL:
            raise CloudError('테스트 프로그램에서만 쓸 수 있어요.')
        if self.jobs.busy:
            raise CloudError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        keep=self.current
        for drawing_id,entry in list(self.index['docs'].items()):
            if drawing_id==keep:
                continue
            self.index['docs'].pop(drawing_id,None)
            try:
                self.working(entry).unlink(missing_ok=True)
                shutil.rmtree(self.home/'scenarios'/entry['stem'],ignore_errors=True)
            except (CloudError,OSError,KeyError):
                pass
        self.persist()
        if keep:
            self.fetch_drawing(keep)
        return {'ok':True,'reloading':bool(keep)}

    def ensure_saved(self, continuation):
        if self.jobs.busy:
            messagebox.showinfo('동기화 중','진행 중인 연결이 끝난 뒤 다시 눌러 주세요.',parent=self.app)
            return
        try:
            self.capture()
            self.send_next(done=continuation)
        except Exception as error:
            self.failed(error)

    def install(self, drawing, contents):
        drawing_id=str(uuid.UUID(drawing['id']))
        stem=uuid.UUID(drawing_id).hex+'_'+uuid.uuid4().hex
        entry={'name':drawing['name'],'stem':stem,'base_revision':drawing['revision'],
               'synced_sha':drawing['sha256'],'synced_name':drawing['name']}
        path=self.working(entry)
        folder=self.home/'scenarios'/stem
        folder.mkdir(parents=True,exist_ok=True)
        for name,data in contents.items():
            cloud_atomic(path if name=='working.sqlite3' else folder/name,data)
        cloud_stage_unpack(path,folder)
        # Change one small pointer only after every new generation file is valid and complete.
        self.index['docs'][drawing_id]=entry
        self.persist()
        self.activate(drawing_id,downloaded=True)

    def fetch_drawing(self,drawing_id,expected_signature=None):
        old_current=self.current
        def work():
            drawing=self.session.call('load',id=drawing_id)
            data=base64.b64decode(drawing['payload'],validate=True)
            if hashlib.sha256(data).hexdigest()!=drawing['sha256']:
                raise CloudError('다운로드한 도면의 검증에 실패했습니다.')
            return drawing,cloud_unpack(data)
        def done(result):
            if expected_signature is not None and (self.current!=old_current or self.signature()!=expected_signature or self.has_dialogs()):
                return
            self.install(*result)
            if self.dialog and self.dialog.winfo_exists():
                self.dialog.destroy()
            self.status.set('클라우드 최신 도면을 열었습니다.')
        self.jobs.run(work,done,self.failed)

    def activate(self,drawing_id,downloaded=False):
        self.current=drawing_id
        self.index['current']=drawing_id
        self.index['docs'][drawing_id].setdefault('note_since',time.strftime('%Y-%m-%dT%H:%M:%S'))
        self.switching=True
        try:
            self.app.switch_project(self.working(self.entry()))
        finally:
            self.switching=False
        if downloaded:
            self.entry()['synced_signature']=self.signature()
        self.persist()
        self.app.update_title()

    def lock_call(self, drawing_id, peek=False):
        values={'id':drawing_id,'session_id':self.lock_session}
        if peek:values['peek']=True
        if self.lock_release and self.lock_release!=drawing_id:values['release']=self.lock_release
        return self.session.call('lock',**values)

    @staticmethod
    def lock_unsupported(error):
        return isinstance(error,CloudError) and ('UNKNOWN_ACTION' in str(error) or '공유 기능 준비' in str(error))

    def acquire(self, drawing_id, proceed, failed=None):
        """V327: ask the server for the edit lock, then proceed('edit'|'view', answer).
        Old server (no lock) or no network: open for editing as before."""
        if self.lock_supported is False or CLOUD_TEST_CHANNEL:
            proceed('edit',{});return True
        def done(result):
            self.lock_supported=True;self.lock_release=None
            if isinstance(result,dict) and result.get('ok') is False:proceed('view',result)
            else:proceed('edit',result or {})
        def failure(error):
            if self.lock_unsupported(error):
                self.lock_supported=False;proceed('edit',{});return
            if isinstance(error,CloudError) and error.code=='network':
                proceed('edit',{});return
            if failed:failed(error)
            else:self.failed(error,drawing_id)
        return self.jobs.run(lambda:self.lock_call(drawing_id),done,failure)

    def lock_heartbeat(self):
        """Editor: renew the lock (3 min). Viewer: look whether the editor left."""
        if CLOUD_TEST_CHANNEL:
            self.lock_at=time.monotonic()+3600
            return
        drawing_id=self.current
        viewing=bool(self.view_only(drawing_id))
        self.lock_at=time.monotonic()+(15 if viewing else 45)
        def done(result):
            self.lock_supported=True;self.lock_release=None
            if self.current!=drawing_id or not isinstance(result,dict):return
            if viewing:
                state=dict(self.lock_state or {})
                state.update(free=bool(result.get('free')),holder=result.get('holder') or state.get('holder'),
                             until=str(result.get('until') or ''),checked=time.strftime('%H:%M:%S'))
                self.lock_state=state
                return
            if result.get('ok') is False:
                # Our lock ran out (sleep / no network) and someone else took it.
                try:self.capture()
                except Exception:pass
                self.lock_state={'mode':'view','id':drawing_id,'holder':result.get('holder') or '다른 사용자',
                                 'until':str(result.get('until') or ''),'lost':True,'checked':time.strftime('%H:%M:%S')}
                self.status.set('「'+self.lock_state['holder']+'」님이 도면을 열어서 보기 전용으로 바뀌었어요.')
                self.send_next()
            else:
                self.lock_state={'mode':'edit','id':drawing_id}
        def failure(error):
            if self.lock_unsupported(error):self.lock_supported=False
            elif isinstance(error,CloudError) and error.code=='PT410':
                try:self.archive_deleted(drawing_id)
                except Exception as problem:self.failed(problem,drawing_id)
        self.jobs.run(lambda:self.lock_call(drawing_id,peek=viewing),done,failure)

    def take_edit(self):
        """V327 「✏ 편집 시작」: viewer takes the free lock and loads the newest drawing."""
        drawing_id=self.current
        if not drawing_id or not self.view_only():return {'mode':'edit'}
        if self.jobs.busy:raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        def proceed(mode,info):
            if mode=='view':
                self.lock_state={'mode':'view','id':drawing_id,'holder':info.get('holder') or '다른 사용자',
                                 'until':str(info.get('until') or ''),'checked':time.strftime('%H:%M:%S')}
                self.open_refused={'id':drawing_id,'text':'아직 「'+self.lock_state['holder']+'」님이 쓰고 있어요.'}
                return
            self.lock_state={'mode':'edit','id':drawing_id,'taking':True}
            self.fetch_drawing(drawing_id)
        def failed(error):
            self.open_refused={'id':drawing_id,'text':'편집을 시작하지 못했어요. '+cloud_error_text(error)}
        if not self.acquire(drawing_id,proceed,failed):raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        return {'mode':'taking'}

    def open_drawing(self,row):
        if row['id'] in self.index.get('deleted',{}):return
        previous=self.current
        def opened(mode,info):
            if mode=='view':
                self.lock_state={'mode':'view','id':row['id'],'holder':info.get('holder') or '다른 사용자',
                                 'until':str(info.get('until') or ''),'checked':time.strftime('%H:%M:%S')}
                # View only: always show the newest server copy.
                self.fetch_drawing(row['id'])
            else:
                self.lock_state={'mode':'edit','id':row['id']}
                open_it()
            self.lock_at=time.monotonic()+(15 if mode=='view' else 45)
        def locked_open():
            if previous and previous!=row['id']:self.lock_release=previous
            if not self.acquire(row['id'],opened,lambda e:self.refuse_open(row['id'],e)):
                self.refuse_open(row['id'],CloudError('서버와 연결 중입니다. 잠시 후 다시 누르세요.'))
        def open_it():
            entry=self.index['docs'].get(row['id'])
            if entry and self.working(entry).exists():
                # Open the cache first, including edits made immediately before a crash.
                # Capture and CAS-save those edits before considering a newer remote revision.
                self.activate(row['id'])
                if self.dialog and self.dialog.winfo_exists():
                    self.dialog.destroy()
                self.sync_now()
                self.refresh_at=0
            else:
                self.fetch_drawing(row['id'])
        self.ensure_saved(locked_open)

    def refuse_open(self,drawing_id,error):
        self.open_refused={'id':drawing_id,'text':'도면을 열지 못했어요. '+cloud_error_text(error)}
        self.failed(error,drawing_id)

    def new_drawing(self):
        name=simpledialog.askstring('새 도면','도면 이름을 입력하세요.',parent=self.dialog or self.app)
        if not name or not name.strip():
            return
        def create():
            drawing_id=str(uuid.uuid4())
            entry={'name':name.strip()[:120],'stem':uuid.UUID(drawing_id).hex,'base_revision':0}
            self.ns['Store'](self.working(entry)).close()
            self.index['docs'][drawing_id]=entry
            self.activate(drawing_id)
            if self.dialog and self.dialog.winfo_exists():
                self.dialog.destroy()
            self.sync_now()
        self.ensure_saved(create)

    def queue_drawing_copies(self):
        """Recover an interrupted copy without losing it or inventing a new save ID."""
        for drawing_id,entry in list(self.index['docs'].items()):
            operation=entry.get('copy_pending')
            if not operation:continue
            path=self.outbox()/(drawing_id+'.json')
            if not path.exists():
                data=cloud_bundle(self.working(entry),self.home/'scenarios'/entry['stem'])
                cloud_json(path,dict(id=drawing_id,name=entry['name'],base_revision=0,
                    operation_id=operation,sha256=hashlib.sha256(data).hexdigest(),
                    payload=base64.b64encode(data).decode(),_signature=''))
            del entry['copy_pending']
            try:self.persist()
            except Exception:
                entry['copy_pending']=operation
                raise

    def save_drawing_copy(self,data,name):
        if not isinstance(name,str) or not name.strip() or len(name)>120:raise CloudError('도면 이름을 1~120자로 입력해 주세요.')
        contents=cloud_unpack(data)
        drawing_id=str(uuid.uuid4());stem=uuid.UUID(drawing_id).hex
        entry=dict(name=name,stem=stem,base_revision=0,copy_pending=str(uuid.uuid4()))
        path=self.working(entry);folder=self.home/'scenarios'/stem
        folder.mkdir(parents=True,exist_ok=False)
        # Register only a fully validated, independently stored generation.
        for filename,content in contents.items():
            cloud_atomic(path if filename=='working.sqlite3' else folder/filename,content)
        cloud_stage_unpack(path,folder)
        self.index['docs'][drawing_id]=entry
        try:self.persist()
        except Exception:
            self.index['docs'].pop(drawing_id,None)
            raise
        return drawing_id

    def copy_drawing(self,row,changed=None):
        if self.access_lost or self.closing:return
        parent=self.dialog if self.dialog and self.dialog.winfo_exists() else self.app
        if self.jobs.busy or not self.editable_idle():
            messagebox.showinfo('도면 복사','진행 중인 편집·동기화가 끝난 뒤 다시 눌러 주세요.',parent=parent);return
        source_id=str(uuid.UUID(row['id']));entry=self.index['docs'].get(source_id)
        source_name=entry['name'] if source_id==self.current and entry else row['name']
        name=simpledialog.askstring('도면 복사','복사본 이름을 입력하세요. (최대 120자)\n저장된 도면과 GIS·현장반영·후도면을 함께 복사합니다.',
                                   initialvalue=source_name[:114]+' - 복사본',parent=parent)
        if name is None:return
        name=name.strip()
        if not name or len(name)>120:
            messagebox.showwarning('도면 이름 확인','도면 이름을 1~120자로 입력해 주세요.',parent=parent);return
        if self.access_lost or self.closing:return
        if self.jobs.busy or not self.editable_idle():
            messagebox.showinfo('도면 복사','진행 중인 편집·동기화가 끝난 뒤 다시 눌러 주세요.',parent=parent);return
        def create(data):
            if self.access_lost or self.closing:return
            try:
                drawing_id=self.save_drawing_copy(data,name)
                if changed:changed(drawing_id)
                self.status.set('도면 복사 완료 · '+name+' · 동기화 대기')
                self.send_next()
            except Exception as error:self.failed(error)
        try:
            # Keep uncaptured local edits, including a cache left by a crash.
            # A clean, older cache can instead use the server's latest snapshot.
            if entry and self.working(entry).exists():
                data=cloud_bundle(self.app.store,self.app.scenario_folder()) if source_id==self.current else cloud_bundle(self.working(entry),self.home/'scenarios'/entry['stem'])
                dirty=entry.get('base_revision',0)==0 or hashlib.sha256(data).hexdigest()!=entry.get('synced_sha')
                if source_id==self.current or dirty or entry.get('base_revision',0)>=row.get('revision',0):
                    create(data);return
            def download():
                drawing=self.session.call('load',id=source_id)
                data=base64.b64decode(drawing['payload'],validate=True)
                if drawing['id']!=source_id or hashlib.sha256(data).hexdigest()!=drawing['sha256']:
                    raise CloudError('복사할 도면의 검증에 실패했습니다. 원본은 유지됩니다.')
                cloud_unpack(data)
                return data
            self.jobs.run(download,create,self.failed)
        except Exception as error:self.failed(error)

    def rename_drawing(self,row,changed=None):
        if self.access_lost:
            return
        drawing_id=row['id']
        entry=self.index['docs'].get(drawing_id)
        old_name=entry['name'] if drawing_id==self.current and entry else row['name']
        parent=self.dialog if self.dialog and self.dialog.winfo_exists() else self.app
        name=simpledialog.askstring('도면 이름 변경','새 도면 이름을 입력하세요. (최대 120자)',
                                    initialvalue=old_name,parent=parent)
        if name is None:
            return
        name=name.strip()
        if not name or len(name)>120:
            messagebox.showwarning('도면 이름 확인','도면 이름을 1~120자로 입력해 주세요.',parent=parent)
            return
        if name==old_name:
            return
        def finish():
            if changed:
                changed()
        def rename():
            entry=self.index['docs'].get(drawing_id)
            if drawing_id==self.current or (entry and entry.get('base_revision',0)==0):
                entry['name']=name
                self.persist()
                self.app.update_title()
                if drawing_id==self.current:
                    self.capture()
                    self.send_next(done=finish)
                else:
                    self.status.set('이름 변경 완료 · 이 PC의 도면을 열면 동기화됩니다.')
                    finish()
                return
            # Preserve the complete server payload and its optimistic revision check.
            # Renaming another drawing does not switch the currently open editor.
            def work():
                drawing=self.session.call('load',id=drawing_id)
                result=self.session.call('save',id=drawing_id,name=name,
                    base_revision=drawing['revision'],operation_id=str(uuid.uuid4()),
                    payload=drawing['payload'],sha256=drawing['sha256'])
                return drawing['revision'],result
            def saved(result):
                previous_revision,response=result
                cached=self.index['docs'].get(drawing_id)
                if cached:
                    cached.update(name=name,synced_name=name)
                    # Advance a matching cache's baseline only: its server content did not change.
                    if cached.get('base_revision')==previous_revision:
                        cached['base_revision']=response['revision']
                    self.persist()
                self.status.set('도면 이름 변경 · 동기화 완료')
                self.status_label.configure(fg='#155e42')
                finish()
            def failed(error):
                if isinstance(error,CloudError) and error.code in CONFLICT_CODES:
                    self.status.set('이름 변경 보류 · 다른 PC에서 수정된 도면입니다.')
                    messagebox.showwarning('도면 이름 변경 보류',
                        '다른 PC에서 도면이 수정됐습니다. 목록을 새로고침한 뒤 다시 변경해 주세요.',parent=self.app)
                    finish()
                else:
                    self.failed(error)
            self.jobs.run(work,saved,failed)
        self.ensure_saved(rename)

    def import_external(self,path=None,legacy=False):
        if path is None:
            path=filedialog.askopenfilename(parent=self.dialog or self.app,title='기존 SQLite 도면 가져오기',filetypes=[('통신 코어 도면','*.sqlite3')])
        if not path:
            return
        source=Path(path)
        def load():
            drawing_id=str(uuid.uuid4())
            stem=uuid.UUID(drawing_id).hex
            entry={'name':source.stem[:120],'stem':stem,'base_revision':0}
            target=self.working(entry)
            cloud_sqlite_copy(source,target)
            with sqlite3.connect(target) as check:
                tables={r[0] for r in check.execute("select name from sqlite_master where type='table'")}
                if not {'nodes','cables','cores','splices'}<=tables:
                    raise CloudError('통신 코어 도면 파일을 선택해 주세요.')
            scenario=None
            candidates=[self.home/'scenarios'/source.stem,self.root_home/'scenarios'/source.stem,source.parent/'scenarios'/source.stem,
                        source.parent.parent/'scenarios'/source.stem]
            for candidate in candidates:
                if candidate.exists():
                    scenario=candidate
                    break
            dest=self.home/'scenarios'/stem
            dest.mkdir(parents=True,exist_ok=True)
            if scenario:
                for kind in ('gis','before','after','stage1','stage2'):
                    if (scenario/(kind+'.sqlite3')).exists():
                        cloud_sqlite_copy(scenario/(kind+'.sqlite3'),dest/(kind+'.sqlite3'))
            store=self.ns['Store'](target)
            try:
                cloud_unpack(cloud_bundle(store,dest))
            finally:
                store.close()
            self.index['docs'][drawing_id]=entry
            self.activate(drawing_id)
            if self.dialog and self.dialog.winfo_exists():
                self.dialog.destroy()
            self.sync_now()
        self.ensure_saved(load)

    def import_previous(self):
        source=self.root_home/'data'/'telecom_core.sqlite3'
        marker=self.root_home/'data'/'current_project.txt'
        if marker.exists():
            remembered=Path(marker.read_text(encoding='utf-8').strip())
            if remembered.is_file():
                source=remembered
        if not source.exists():
            self.import_external()
            return
        if messagebox.askyesno('기존 도면 가져오기','이 PC에서 마지막으로 사용한 도면을 현재 Google 계정에 복사하고 동기화할까요?\n\n'+str(source),parent=self.dialog or self.app):
            self.import_external(source,legacy=True)

    def web_drawings(self, refresh=False):
        """V232: 도면 고르기 page. Local docs at once; the server list is fetched in
        the background (same catalog/reconcile as the 「내 도면」 window)."""
        def loaded(catalog):
            try:
                self.web_catalog = self.reconcile_catalog(catalog)
                self.web_shares = bool(catalog.get('shares'))
                self.web_catalog_error = ''
            except Exception as error:
                self.web_catalog_error = cloud_error_text(error)
            self.web_catalog_at = time.monotonic()
        def failed(error):
            self.web_catalog_error = cloud_error_text(error)
            self.web_catalog_at = time.monotonic()
        stale = refresh or self.web_catalog is None or time.monotonic()-self.web_catalog_at > 30
        loading = False
        if stale and not self.access_lost:
            loading = bool(self.jobs.run(lambda:self.session.call('catalog',session_id=self.lock_session),loaded,failed)) or self.jobs.busy
        rows = {}
        for row in (self.web_catalog or []):
            if row['id'] in self.index.get('deleted',{}):
                continue
            mine = row.get('mine', True) is not False
            lock = row.get('lock_email') if row.get('lock_email') and not row.get('lock_mine') else ''
            rows[row['id']] = {'id':row['id'],'name':row.get('name',''),'revision':row.get('revision',''),
                               'updated':korea_time_text(row.get('updated_at')),'local':False,
                               'mine':mine,'owner':'' if mine else str(row.get('owner_email') or ''),
                               'shared':bool(row.get('shared')) or not mine,'lock':str(lock or '')}
        for key,entry in self.index['docs'].items():
            if key not in rows and key not in self.index.get('deleted',{}):
                rows[key] = {'id':key,'name':entry['name'],'revision':entry.get('base_revision',0),'updated':'','local':True,
                             'mine':True,'owner':'','shared':False,'lock':''}
        ordered = sorted(rows.values(), key=lambda r:r['updated'], reverse=True)
        ordered.sort(key=lambda r:(r['id']!=self.current, r['id']!=self.index.get('current')))
        return {'rows':ordered,'current':self.current,'last':self.index.get('current'),
                'current_name':self.entry()['name'] if self.current else '',
                'loading':loading and self.web_catalog is None,'busy':bool(self.jobs.busy),'switching':bool(self.switching),
                'error':self.web_catalog_error,'email':self.session.profile.get('email',''),
                'delete':getattr(self,'web_delete_state',None),
                'rename':getattr(self,'web_rename_state',None),
                'nickname':self.session.profile.get('nickname') or '','shares':bool(getattr(self,'web_shares',False)),
                'refused':self.open_refused,'view':self.view_only()}

    def share_state(self):
        """V327: what the 작업도면 page shows about the open drawing (no network)."""
        state=self.lock_state if self.lock_state and self.lock_state.get('id')==self.current else {}
        entry=self.index['docs'].get(self.current) if self.current else None
        return {'current':self.current,'name':(entry or {}).get('name',''),'revision':(entry or {}).get('base_revision',0),
                'mode':state.get('mode') or 'edit','holder':state.get('holder') or '','free':bool(state.get('free')),
                'lost':bool(state.get('lost')),'checked':state.get('checked') or '','taking':bool(self.jobs.busy and state.get('taking')),
                'refused':self.open_refused,'supported':self.lock_supported is not False,
                'nickname':self.session.profile.get('nickname') or '','email':self.session.profile.get('email','')}

    def web_share(self, payload):
        """V327: 공유 창 (runs on the page-server thread: only server calls, no Tk).
        op: state · info {id} · people · add {id,user_id} · remove {id,user_id} · nickname {nickname} · seen
        · admin_users · admin_set {user_id,status}  (V478 사용자 관리, 관리자만)"""
        op=str(payload.get('op') or '')
        if op=='state':return self.share_state()
        if op=='seen':
            self.open_refused=None;return {'ok':True}
        if self.access_lost or self.closing:raise ValueError('서버 연결이 끊겼어요. 프로그램을 다시 실행하세요.')
        def drawing():
            try:return str(uuid.UUID(str(payload.get('id') or self.current or '')))
            except ValueError:raise ValueError('도면을 다시 골라 주세요.')
        def person():
            try:return str(uuid.UUID(str(payload.get('user_id') or '')))
            except ValueError:raise ValueError('사람을 골라 주세요.')
        try:
            if op=='info':
                return self.session.call('shares',id=drawing(),session_id=self.lock_session)
            if op=='people':
                return self.session.call('people')
            if op=='add':
                result=self.session.call('share',id=drawing(),user_id=person())
                self.web_catalog_at=0
                return result
            if op=='remove':
                result=self.session.call('unshare',id=drawing(),user_id=person())
                self.web_catalog_at=0
                return result
            if op=='admin_users':
                # V478 「👥 사용자 관리」 (관리자만): Google 로그인한 사람 목록 + 승인 대기 수.
                if (self.session.profile or {}).get('role')!='admin':return {'admin':False}
                # V535: the server may not answer; an admin still sees the button and why.
                try:found=self.session.call('users') or []
                except CloudError as error:
                    return {'admin':True,'rows':None,'pending':0,'error':'서버가 응답하지 않아 사용자 목록을 못 불러왔어요: '+cloud_error_text(error)}
                rows=[{'user_id':str(r.get('user_id') or ''),'email':str(r.get('email') or ''),
                       'nickname':str(r.get('nickname') or ''),'role':'admin' if r.get('role')=='admin' else 'user',
                       'status':str(r.get('status') or 'pending'),'created':korea_time_text(r.get('created_at')),
                       'updated':korea_time_text(r.get('updated_at')),'me':str(r.get('user_id'))==str(self.session.profile.get('user_id'))}
                      for r in found if isinstance(r,dict)]
                return {'admin':True,'rows':rows,'pending':sum(1 for r in rows if r['status']=='pending' and r['role']!='admin')}
            if op=='admin_set':
                if (self.session.profile or {}).get('role')!='admin':raise ValueError('관리자만 바꿀 수 있어요.')
                status=str(payload.get('status') or '')
                if status not in ('approved','blocked','pending'):raise ValueError('상태를 다시 골라 주세요.')
                target=person()
                try:result=self.session.call('set_status',user_id=target,status=status)
                except CloudError as error:
                    raise ValueError('서버가 바꾸지 않았어요: '+cloud_error_text(error)+(' ('+str(error.code)+')' if getattr(error,'code','') else ''))
                # V534: read the list again and make sure the server really saved it.
                now=next((r for r in (self.session.call('users') or []) if isinstance(r,dict) and str(r.get('user_id'))==target),None)
                if now is None:raise ValueError('서버 목록에서 그 사람을 찾지 못했어요. 「새로고침」을 눌러 주세요.')
                if str(now.get('status'))!=status:
                    raise ValueError('서버가 「바꿨다」고 답했지만 실제 상태는 그대로예요 ('+str(now.get('status'))+'). 서버 답: '+json.dumps(result,ensure_ascii=False)[:200])
                return {'ok':True,'status':status,'result':result}
            if op=='nickname':
                name=str(payload.get('nickname') or '').strip()
                if len(name)>30:raise ValueError('별칭은 30자까지 쓸 수 있어요.')
                result=self.session.call('set_nickname',nickname=name)
                if isinstance(result,dict):self.session.profile['nickname']=result.get('nickname')
                return {'nickname':(result or {}).get('nickname') or ''}
        except CloudError as error:
            raise ValueError(cloud_error_text(error))
        raise ValueError('없는 기능입니다.')

    def web_open(self, drawing_id):
        """V232: open a drawing from the HTML list (same steps as the 「열기」 button)."""
        try:
            drawing_id = str(uuid.UUID(str(drawing_id)))
        except ValueError:
            raise ValueError('도면을 다시 골라 주세요.')
        if drawing_id in self.index.get('deleted',{}):
            raise ValueError('삭제된 도면입니다.')
        if self.jobs.busy:
            raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        known = {r['id'] for r in (self.web_catalog or [])} | set(self.index['docs'])
        if drawing_id not in known:
            raise ValueError('목록에 없는 도면입니다. 새로고침 후 다시 누르세요.')
        if drawing_id == self.current:
            return drawing_id
        self.open_drawing({'id':drawing_id})
        return drawing_id

    def web_delete(self, drawing_id):
        """V311: 도면 삭제 from the HTML 도면 고르기 list. Same server call and
        삭제 보관함 copy as the 「도면 삭제」 button; the page asked to confirm.
        The open drawing is not deleted here (open another drawing first)."""
        try:
            drawing_id = str(uuid.UUID(str(drawing_id)))
        except ValueError:
            raise ValueError('도면을 다시 골라 주세요.')
        if self.access_lost or self.closing:
            raise ValueError('서버 연결이 끊겼어요. 프로그램을 다시 실행하세요.')
        if drawing_id in self.index.get('deleted',{}):
            return {'id':drawing_id,'deleted':True}
        if drawing_id == self.current:
            raise ValueError('지금 열린 도면은 지울 수 없어요. 다른 도면을 먼저 열고 지우세요.')
        if self.jobs.busy:
            raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        if self.web_catalog is None:
            raise ValueError('서버 도면 목록을 불러오는 중이에요. 잠시 후 다시 누르세요.')
        rows = {r['id']:r for r in self.web_catalog}
        entry = self.index['docs'].get(drawing_id)
        row = rows.get(drawing_id)
        if row is None and entry is None:
            raise ValueError('목록에 없는 도면입니다. 새로고침 후 다시 누르세요.')
        if row is not None and row.get('mine') is False:
            raise ValueError('다른 사람의 도면은 지울 수 없어요. 「👥 공유」에서 「나가기」를 누르세요.')
        name = (row or {}).get('name') or (entry or {}).get('name') or '도면'
        if row is None and int((entry or {}).get('base_revision',0) or 0) > 0:
            raise ValueError('서버 목록에서 이 도면을 찾지 못했어요. 새로고침 후 다시 누르세요.')
        if row is None:
            # Never sent to the server: keep the PC copy in 삭제 보관함 and hide it here.
            self.archive_deleted(drawing_id,name)
            self.web_delete_state = {'id':drawing_id,'name':name,'status':'done','error':''}
            return {'id':drawing_id,'deleted':True}
        if entry and self.working(entry).exists():
            data = cloud_bundle(self.working(entry),self.home/'scenarios'/entry['stem'])
            cloud_atomic(self.home/'cloud_deleted'/drawing_id/'drawing.zip',data)
        request = dict(id=drawing_id,name=name,base_revision=int(row.get('revision',0) or 0),operation_id=str(uuid.uuid4()))
        def deleted(result):
            try:
                if result.get('id')!=drawing_id or result.get('deleted') is not True:
                    raise CloudError('서버에서 삭제 완료를 확인하지 못했습니다.')
                self.archive_deleted(drawing_id,name)
                self.web_catalog = [r for r in (self.web_catalog or []) if r['id']!=drawing_id]
                self.web_delete_state = {'id':drawing_id,'name':name,'status':'done','error':''}
            except Exception as error:
                failure(error)
        def failure(error):
            text = ('다른 PC에서 도면이 바뀌었어요. 새로고침 후 다시 지워 주세요.'
                    if isinstance(error,CloudError) and getattr(error,'code','') in CONFLICT_CODES
                    else '삭제를 확인하지 못했어요. 작업은 그대로 보존돼요. ' + cloud_error_text(error))
            self.web_delete_state = {'id':drawing_id,'name':name,'status':'failed','error':text}
        self.web_delete_state = {'id':drawing_id,'name':name,'status':'running','error':''}
        if not self.jobs.run(lambda:self.session.call('delete',**request),deleted,failure):
            self.web_delete_state = None
            raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        return {'id':drawing_id,'deleted':False}

    def web_rename(self, drawing_id, name):
        """V607 도면 이름 바꾸기 (HTML 도면 목록 · 작업도면 ☰ 더보기).
        Same rules as the old 「이름 변경」 button: the open drawing (or a drawing never
        sent to the server) changes its name here and the next sync sends it; another
        server drawing is loaded and saved again with only the new name (same payload,
        same revision check). Only the owner renames; a drawing someone else is editing
        is refused. Returns {id, old, name, done}; done False = the server step runs in
        the background (web_rename_state)."""
        try:
            drawing_id = str(uuid.UUID(str(drawing_id or self.current or '')))
        except ValueError:
            raise ValueError('도면을 다시 골라 주세요.')
        name = re.sub(r'\s+', ' ', str(name or '')).strip()
        if not name:
            raise ValueError('새 도면 이름을 입력하세요.')
        if len(name) > 120:
            raise ValueError('도면 이름은 120자까지 쓸 수 있어요.')
        if self.access_lost or self.closing:
            raise ValueError('서버 연결이 끊겼어요. 프로그램을 다시 실행하세요.')
        if drawing_id in self.index.get('deleted',{}):
            raise ValueError('삭제된 도면입니다.')
        rows = {r['id']:r for r in (self.web_catalog or [])}
        row = rows.get(drawing_id)
        entry = self.index['docs'].get(drawing_id)
        if row is None and entry is None:
            raise ValueError('목록에 없는 도면입니다. 새로고침 후 다시 누르세요.')
        if row is not None and row.get('mine') is False:
            raise ValueError('다른 사람의 도면은 이름을 바꿀 수 없어요. 도면 주인에게 부탁하세요.')
        old = (entry or {}).get('name') if (drawing_id == self.current and entry) else ((row or {}).get('name') or (entry or {}).get('name') or '')
        if name == old:
            return {'id':drawing_id,'old':old,'name':name,'done':True,'same':True}
        if drawing_id == self.current and self.view_only():
            raise ValueError(self.edit_block())
        if row is not None and row.get('lock_email') and not row.get('lock_mine') and drawing_id != self.current:
            raise ValueError('「'+str(row.get('lock_email'))+'」님이 이 도면을 쓰고 있어요. 그분이 닫은 뒤 바꿔 주세요.')
        def renamed_here():
            for item in (self.web_catalog or []):
                if item['id'] == drawing_id:
                    item['name'] = name
            mover = getattr(self.app,'work_view_prefs_rename',None)
            if callable(mover):
                try:mover(old,name)
                except Exception:pass
        if drawing_id == self.current or (entry and int(entry.get('base_revision',0) or 0) == 0) or (CLOUD_TEST_CHANNEL and entry):
            # The next capture sees synced_name != name and sends the drawing with the new name.
            entry['name'] = name
            self.persist()
            renamed_here()
            self.web_rename_state = {'id':drawing_id,'old':old,'name':name,'status':'done','error':''}
            if drawing_id == self.current:
                try:self.app.update_title()
                except Exception:pass
            return {'id':drawing_id,'old':old,'name':name,'done':True,'test':bool(CLOUD_TEST_CHANNEL)}
        if CLOUD_TEST_CHANNEL:
            raise ValueError('테스트 프로그램은 서버를 읽기만 해요. 이 도면을 먼저 열고 이름을 바꾸세요 (이 PC에서만 바뀌어요).')
        if self.jobs.busy:
            raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        def work():
            drawing = self.session.call('load',id=drawing_id)
            result = self.session.call('save',id=drawing_id,name=name,
                base_revision=drawing['revision'],operation_id=str(uuid.uuid4()),
                payload=drawing['payload'],sha256=drawing['sha256'],note='도면 이름 변경: '+old+' → '+name)
            return drawing['revision'],result
        def saved(result):
            try:
                previous_revision,response = result
                if not isinstance(response,dict) or response.get('name') != name:
                    raise CloudError('서버에서 이름 변경을 확인하지 못했습니다.')
                cached = self.index['docs'].get(drawing_id)
                if cached:
                    cached.update(name=name,synced_name=name)
                    # Only the name changed on the server: a matching cache keeps its content baseline.
                    if cached.get('base_revision') == previous_revision:
                        cached['base_revision'] = response['revision']
                    self.persist()
                for item in (self.web_catalog or []):
                    if item['id'] == drawing_id:
                        item['revision'] = response.get('revision',item.get('revision'))
                renamed_here()
                self.web_rename_state = {'id':drawing_id,'old':old,'name':name,'status':'done','error':''}
            except Exception as error:
                failure(error)
        def failure(error):
            code = getattr(error,'code','') if isinstance(error,CloudError) else ''
            if code in CONFLICT_CODES:
                text = '다른 사람(또는 다른 PC)이 이 도면을 쓰고 있거나 방금 바꿨어요. 새로고침 후 다시 바꿔 주세요.'
            else:
                text = '이름을 바꾸지 못했어요. 도면 내용은 그대로예요. ' + cloud_error_text(error)
            self.web_rename_state = {'id':drawing_id,'old':old,'name':name,'status':'failed','error':text}
        self.web_rename_state = {'id':drawing_id,'old':old,'name':name,'status':'running','error':''}
        if not self.jobs.run(work,saved,failure):
            self.web_rename_state = None
            raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        return {'id':drawing_id,'old':old,'name':name,'done':False}

    def web_new(self, name):
        """V232: 새 도면 from the HTML list (same as the 「새 도면」 button, name typed in the page)."""
        name = str(name or '').strip()[:120]
        if not name:
            raise ValueError('새 도면 이름을 입력하세요.')
        if self.jobs.busy:
            raise ValueError('서버와 연결 중입니다. 잠시 후 다시 누르세요.')
        drawing_id = str(uuid.uuid4())
        def create():
            entry = {'name':name,'stem':uuid.UUID(drawing_id).hex,'base_revision':0}
            self.ns['Store'](self.working(entry)).close()
            self.index['docs'][drawing_id] = entry
            self.activate(drawing_id)
            if self.dialog and self.dialog.winfo_exists():
                self.dialog.destroy()
            self.sync_now()
        self.ensure_saved(create)
        return drawing_id

    def projects(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        window=tk.Toplevel(self.app)
        self.dialog=window
        window.title('내 도면 · '+self.session.profile['email'])
        window.geometry('940x540')
        window.transient(self.app)
        window.grab_set()
        window.protocol('WM_DELETE_WINDOW',lambda:window.destroy() if self.current else self.close())
        ttk.Label(window,text='같은 Google 계정으로 다른 PC에서도 이 목록의 도면을 열 수 있습니다.',padding=12).pack(fill='x')
        tree=ttk.Treeview(window,columns=('name','version','updated'),show='headings',selectmode='browse')
        for key,title,width in [('name','도면 이름',420),('version','서버 버전',80),('updated','마지막 수정 (한국시간)',250)]:
            tree.heading(key,text=title)
            tree.column(key,width=width)
        tree.pack(fill='both',expand=True,padx=10)
        rows={}
        label=ttk.Label(window,text='목록 불러오는 중…',padding=8)
        label.pack(fill='x')
        def populate(remote,selected_id=None):
            if not window.winfo_exists():
                return
            selected_id=selected_id or (tree.selection()[0] if tree.selection() else self.index.get('current'))
            rows.clear()
            rows.update({r['id']:r for r in remote if r['id'] not in self.index.get('deleted',{})})
            for key,entry in self.index['docs'].items():
                if key not in rows:
                    rows[key]={'id':key,'name':entry['name'],'revision':entry.get('base_revision',0),'updated_at':'PC 저장 · 동기화 대기'}
            tree.delete(*tree.get_children())
            for key,row in rows.items():
                tree.insert('','end',iid=key,values=(row['name'],row['revision'],korea_time_text(row['updated_at'])))
            if selected_id in rows:
                tree.selection_set(selected_id)
            label.configure(text='도면을 선택하고 열기·도면 복사·이름 변경·도면 삭제를 누르세요.' if rows else '새 도면을 만들거나 기존 PC 도면을 가져오세요.')
        def loaded(catalog):
            try:populate(self.reconcile_catalog(catalog))
            except Exception as error:label.configure(text=str(error))
        def load_rows():
            if not window.winfo_exists():
                return
            if not self.jobs.run(lambda:self.session.call('catalog'),loaded,lambda e:(populate([]),label.configure(text=str(e)))):
                window.after(300,load_rows)
        def selected():
            if tree.selection():
                self.open_drawing(rows[tree.selection()[0]])
        def rename_selected(event=None):
            if tree.selection():
                self.rename_drawing(rows[tree.selection()[0]],changed=load_rows)
            else:
                label.configure(text='이름을 변경할 도면을 먼저 선택하세요.')
            return 'break'
        def copied(drawing_id):
            if not window.winfo_exists():return
            populate(list(rows.values()),selected_id=drawing_id)
            tree.see(drawing_id)
            label.configure(text='복사본을 만들었습니다. 선택한 복사본을 열면 별도로 수정할 수 있습니다.')
        def copy_selected():
            if tree.selection():self.copy_drawing(rows[tree.selection()[0]],changed=copied)
            else:label.configure(text='복사할 도면을 먼저 선택하세요.')
        def delete_selected():
            if tree.selection():self.delete_drawing(rows[tree.selection()[0]],changed=load_rows)
            else:label.configure(text='삭제할 도면을 먼저 선택하세요.')
        buttons=ttk.Frame(window,padding=10)
        buttons.pack(fill='x')
        for i,(text,command) in enumerate([('열기',selected),('도면 복사',copy_selected),('이름 변경',rename_selected),('도면 삭제',delete_selected),('새 도면',self.new_drawing),('기존 PC 도면 가져오기',self.import_previous),('파일 선택해서 가져오기',self.import_external),('새로고침',load_rows)]):
            ttk.Button(buttons,text=text,command=command).grid(row=i//4,column=i%4,padx=3,pady=3,sticky='ew')
        for i in range(4):buttons.columnconfigure(i,weight=1)
        tree.bind('<Double-1>',lambda e:selected())
        tree.bind('<F2>',rename_selected)
        load_rows()

    def admin(self):
        if self.session.profile['role']!='admin':
            return
        window=tk.Toplevel(self.app)
        window.title('사용자 승인 관리')
        window.geometry('750x440')
        tree=ttk.Treeview(window,columns=('email','role','status'),show='headings',selectmode='browse')
        for key,title,width in [('email','Google 이메일',430),('role','권한',100),('status','승인 상태',150)]:
            tree.heading(key,text=title)
            tree.column(key,width=width)
        tree.pack(fill='both',expand=True,padx=10,pady=10)
        states={'pending':'승인 대기','approved':'승인됨','blocked':'차단됨'}
        def populate(rows):
            if not window.winfo_exists():
                return
            tree.delete(*tree.get_children())
            for row in rows:
                tree.insert('','end',iid=row['user_id'],values=(row['email'],'관리자' if row['role']=='admin' else '사용자',states[row['status']]))
        def refresh():
            if not window.winfo_exists():
                return
            if not self.jobs.run(lambda:self.session.call('users'),populate,self.failed):
                window.after(300,refresh)
        def change(status):
            if not tree.selection() or self.jobs.busy:
                return
            target=tree.selection()[0]
            email=tree.item(target,'values')[0]
            if not messagebox.askyesno('승인 상태 변경',email+'\n'+states[status]+' 상태로 변경할까요?',parent=window):
                return
            self.jobs.run(lambda:self.session.call('set_status',user_id=target,status=status),lambda r:refresh(),lambda e:messagebox.showerror('변경 실패',str(e),parent=window))
        bar=ttk.Frame(window,padding=10)
        bar.pack(fill='x')
        for text,status in [('승인','approved'),('차단','blocked'),('승인 대기로','pending')]:
            ttk.Button(bar,text=text,command=lambda s=status:change(s)).pack(side='left',padx=4)
        ttk.Button(bar,text='새로고침',command=refresh).pack(side='right')
        refresh()

    def logout(self):
        self.logout_requested=True
        self.close()

    def close(self):
        if self.closing:
            return
        if self.jobs.busy:
            self.status.set('진행 중인 동기화를 마친 후 종료합니다…')
            self.app.after(300,self.close)
            return
        try:
            self.capture()
        except Exception as error:
            self.failed(error)
            messagebox.showwarning('종료 보류','동기화를 준비하지 못했습니다.\n'+str(error)+'\n\n편집을 마친 뒤 다시 종료해 주세요.',parent=self.app)
            return
        if self.access_lost:
            self.finish_close()
            return
        def failure(error):
            if messagebox.askyesno('동기화 대기 중','서버 저장을 완료하지 못했습니다.\n작업과 전송 대기 파일은 이 PC에 보존됩니다.\n다음 로그인 때 이어서 전송합니다. 지금 종료할까요?',parent=self.app):
                self.finish_close()
            else:self.logout_requested=False
        self.send_next(done=self.close_after_flush,failed=failure)

    def close_after_flush(self):
        # The user may have edited while the prior snapshot was being uploaded.
        self.capture()
        if any(self.outbox().glob('*.json')):
            self.send_next(done=self.close_after_flush,failed=lambda e:self.failed(e))
        else:
            def signed_out():
                if self.logout_requested:
                    self.jobs.run(lambda:cloud_http('/auth/v1/logout?scope=local',{},self.session.tokens['access_token']),
                                  lambda r:self.finish_close(),lambda e:self.finish_close())
                else:self.finish_close()
            # V327: closing the program frees the drawing for the next person at once.
            if self.current and self.lock_supported and not self.view_only():
                drawing_id=self.current
                if self.jobs.run(lambda:self.session.call('unlock',id=drawing_id,session_id=self.lock_session),
                                 lambda r:signed_out(),lambda e:signed_out()):return
            signed_out()

    def finish_close(self):
        self.closing=True
        self.jobs.stop()
        for timer in (self.projects_id,self.tick_id):
            if not timer:continue
            try:self.app.after_cancel(timer)
            except (tk.TclError,ValueError):pass
        if self.logout_requested:
            (self.root_home/'cloud_login.bin').unlink(missing_ok=True)
        self.app.on_close()


def run_cloud_editor(namespace, session, root_home):
    root_home=Path(root_home)
    user_id=str(uuid.UUID(session.profile['user_id']))
    account=root_home/'accounts'/user_id
    account.mkdir(parents=True,exist_ok=True)
    namespace['_CLOUD_ACTIVE']=True
    namespace['_CLOUD_ROOT_HOME']=root_home
    os.environ['TELECOM_APP_HOME']=str(account)
    app=namespace['App']()
    app.cloud=CloudController(app,session,namespace,root_home)
    app.mainloop()
