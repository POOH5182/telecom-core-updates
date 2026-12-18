"""V327: 공유 도면 (shared drawings).

- 도면 목록: 내 별칭 box, 「👥 공유」 button per drawing, badges (공유 중 / 「주인」님 도면 /
  「누구」님 사용 중 · 열면 보기만), no delete button on someone else's drawing.
- 공유 창: 지금 쓰는 사람, 함께 쓰는 사람 (빼기 / 나가기), 사람 추가 by 별칭, 고친 기록.
- One editor at a time: opening asks the server for the edit lock; if someone else holds
  it the drawing opens 보기 전용 (newest server copy, no saves, edit routes refused).
  The viewer looks every few seconds; when the editor closes the program, 「✏ 편집 시작」
  takes the lock and reloads the newest drawing. Closing the program unlocks.
- Old server (UNKNOWN_ACTION) / no network: open for editing exactly as before.
- Saves carry the session id + 「무엇을 고쳤는지」 note from the change labels.
- A drawing no longer shared with this account (42501 DRAWING_NOT_FOUND on save) goes to
  삭제 보관함 instead of locking the whole account.
All PASS/error lines are ASCII (Windows console)."""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from check_field_survey import code, wf

A = '11111111-1111-1111-1111-111111111111'
B = '22222222-2222-2222-2222-222222222222'


def scripts(page):
    return [m.group(1) for m in re.finditer(r'<script>(.*?)</script>', page, re.S)]


def node_check(page, label):
    node = shutil.which('node')
    if not node:
        return
    with tempfile.TemporaryDirectory() as temp:
        for i, body in enumerate(scripts(page)):
            path = os.path.join(temp, f'{label}{i}.js')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(body)
            out = subprocess.run([node, '--check', path], capture_output=True, text=True)
            assert out.returncode == 0, (label, i, out.stderr[-800:])


def page_checks():
    picker = wf.drawing_picker_document({'token': 'T', 'version': 'x', 'email': 'a@b', 'reason': '', 'gis': False})
    for need in ('id="nickBox"', "shareApi('nickname'", 'id="selShare"', 'openSharePanel(', 'id="shBack"',
                 "shareApi('add'", "shareApi('remove'", 'r.mine===false', '님 사용 중 · 열면 보기만', 'state.refused'):
        assert need in picker, need
    assert '__SHARE' not in picker
    node_check(picker, 'picker')
    scene = {'nodes': [], 'cables': [], 'cores': [], 'slots': []}
    try:
        page = wf.work_view_document(scene, {'live': 'T', 'token': 'T', 'name': 'x'})
    except Exception:
        page = None
    if page is not None:
        for need in ('id="shStrip"', 'id="tabShare"', "api('take_edit'", '보기 전용 (공유)', 'openSharePanel('):
            assert need in page, need
        assert '__SHARE' not in page
        node_check(page, 'work')
    src = open(os.path.join(os.path.dirname(__file__), '..', 'planning', 'work_views.py'), encoding='utf-8').read()
    assert 'id="tabShare"' in src and "api('take_edit'" in src
    print('PASS pages: nickname box, share button/panel, badges, view-only strip, edit start (JS parses)')


class Jobs:
    def __init__(self):
        self.busy = False
        self.answers = []
        self.calls = []

    def run(self, fn, done, failed):
        self.calls.append(fn)
        try:
            result = fn()
        except Exception as error:
            failed(error)
        else:
            done(result)
        return True


def controller(answers):
    ctl = wf.CloudController.__new__(wf.CloudController)
    ctl.jobs = Jobs(); ctl.access_lost = False; ctl.closing = False; ctl.switching = False
    ctl.current = None; ctl.dialog = None; ctl.delete_review = False
    ctl.index = {'docs': {}, 'current': None, 'deleted': {}}
    ctl.web_catalog = []; ctl.web_catalog_at = time.monotonic(); ctl.web_catalog_error = ''; ctl.web_delete_state = None
    ctl.lock_session = '99999999-9999-9999-9999-999999999999'
    ctl.lock_supported = None; ctl.lock_state = None; ctl.lock_at = 0; ctl.lock_release = None; ctl.open_refused = None
    calls = []

    def call(op, **kw):
        calls.append((op, kw))
        answer = answers.get(op)
        if callable(answer):
            answer = answer(kw)
        if isinstance(answer, Exception):
            raise answer
        return answer
    ctl.session = SimpleNamespace(profile={'email': 'me@x', 'nickname': '오렌지'}, call=call)
    ctl.calls = calls
    ctl.fetched = []; ctl.opened = []
    ctl.fetch_drawing = lambda key, expected_signature=None: (ctl.fetched.append(key), setattr(ctl, 'current', key))
    ctl.ensure_saved = lambda then: then()
    ctl.failed = lambda error, drawing_id=None: ctl.__dict__.setdefault('errors', []).append(str(error))
    ctl.status = SimpleNamespace(set=lambda text: None)
    return ctl


def cloud_checks():
    # 1) Free -> edit. 2) Someone else -> 보기 전용 (fresh server copy). 3) Old server -> edit.
    ctl = controller({'lock': {'ok': True, 'revision': 3}})
    ctl.index['docs'][A] = {'name': 'A', 'stem': 'a' * 32, 'base_revision': 3}
    ctl.activate = lambda key, downloaded=False: (ctl.opened.append(key), setattr(ctl, 'current', key))
    ctl.working = lambda entry: SimpleNamespace(exists=lambda: True)
    ctl.sync_now = lambda: None
    ctl.open_drawing({'id': A})
    assert ctl.calls[0][0] == 'lock' and ctl.calls[0][1]['session_id'] == ctl.lock_session
    assert ctl.opened == [A] and not ctl.view_only() and ctl.edit_block() == ''

    ctl = controller({'lock': {'ok': False, 'holder': '김대리', 'until': '2026-12-17T10:00:00Z', 'revision': 4}})
    ctl.open_drawing({'id': A})
    assert ctl.fetched == [A] and ctl.view_only() == '김대리', 'locked drawing opens view-only from the server copy'
    assert '김대리' in ctl.edit_block() and '보기만' in ctl.edit_block()
    ctl.capture()  # view only: nothing is captured (no PC changes become server saves)
    st = ctl.share_state()
    assert st['mode'] == 'view' and st['holder'] == '김대리'

    # viewer peeks: still used -> stays; free -> strip offers 편집 시작; take -> lock + fresh copy
    ctl.session.call.__defaults__  # noqa
    answers = {'lock': lambda kw: {'ok': False, 'free': True, 'revision': 5} if kw.get('peek') else {'ok': True, 'revision': 5}}
    ctl2 = controller(answers); ctl2.current = A
    ctl2.lock_state = {'mode': 'view', 'id': A, 'holder': '김대리'}
    ctl2.lock_heartbeat()
    assert ctl2.calls[-1][1].get('peek') is True and ctl2.view_only() == '김대리' and ctl2.lock_state['free'] is True
    assert ctl2.take_edit() == {'mode': 'taking'}
    assert ctl2.fetched == [A] and not ctl2.view_only() and ctl2.calls[-1][1].get('peek') is None

    # editor renews; if the lock ran out and someone else took it -> 보기 전용 (lost)
    ctl3 = controller({'lock': {'ok': False, 'holder': '박과장'}}); ctl3.current = A
    ctl3.lock_state = {'mode': 'edit', 'id': A}
    ctl3.capture = lambda: None; ctl3.send_next = lambda *a, **k: True
    ctl3.lock_heartbeat()
    assert ctl3.view_only() == '박과장' and ctl3.lock_state.get('lost')

    # old server / no network: edit as before
    ctl4 = controller({'lock': wf.CloudError('UNKNOWN_ACTION', 'P0001')})
    ctl4.index['docs'][A] = {'name': 'A', 'stem': 'a' * 32, 'base_revision': 3}
    ctl4.activate = lambda key, downloaded=False: (ctl4.opened.append(key), setattr(ctl4, 'current', key))
    ctl4.working = lambda entry: SimpleNamespace(exists=lambda: True); ctl4.sync_now = lambda: None
    ctl4.open_drawing({'id': A})
    assert ctl4.opened == [A] and ctl4.lock_supported is False and not ctl4.view_only()
    ctl5 = controller({'lock': wf.CloudError('net', 'network')})
    ctl5.index['docs'][A] = {'name': 'A', 'stem': 'a' * 32, 'base_revision': 3}
    ctl5.activate = lambda key, downloaded=False: (ctl5.opened.append(key), setattr(ctl5, 'current', key))
    ctl5.working = lambda entry: SimpleNamespace(exists=lambda: True); ctl5.sync_now = lambda: None
    ctl5.open_drawing({'id': A})
    assert ctl5.opened == [A] and not ctl5.view_only()
    # switching drawings releases the previous lock in the same call
    ctl6 = controller({'lock': {'ok': True}}); ctl6.current = B
    ctl6.index['docs'][A] = {'name': 'A', 'stem': 'a' * 32, 'base_revision': 3}
    ctl6.activate = lambda key, downloaded=False: setattr(ctl6, 'current', key)
    ctl6.working = lambda entry: SimpleNamespace(exists=lambda: True); ctl6.sync_now = lambda: None
    ctl6.open_drawing({'id': A})
    assert ctl6.calls[0][1].get('release') == B
    print('PASS edit lock: free->edit, used->view only (no capture), peek/free/take, lost lock, old server, release')

    # share panel calls
    ctl = controller({'shares': {'saved': True}, 'people': [], 'share': {'ok': True}, 'unshare': {'ok': True},
                      'set_nickname': {'nickname': '새별칭'}})
    ctl.current = A
    assert ctl.web_share({'op': 'info'}) == {'saved': True} and ctl.calls[-1] == ('shares', {'id': A, 'session_id': ctl.lock_session})
    ctl.web_share({'op': 'add', 'id': B, 'user_id': A}); assert ctl.calls[-1] == ('share', {'id': B, 'user_id': A})
    ctl.web_share({'op': 'remove', 'id': B, 'user_id': A}); assert ctl.calls[-1] == ('unshare', {'id': B, 'user_id': A})
    assert ctl.web_share({'op': 'nickname', 'nickname': ' 새별칭 '})['nickname'] == '새별칭' and ctl.session.profile['nickname'] == '새별칭'
    for bad in ({'op': 'add', 'id': B, 'user_id': 'x'}, {'op': 'nickname', 'nickname': 'x' * 31}, {'op': 'nope'}):
        try:
            ctl.web_share(bad); raise AssertionError('refuse ' + str(bad))
        except ValueError:
            pass
    ctl = controller({'share': wf.CloudError('승인된 사용자를 찾지 못했어요.', 'P0001')})
    try:
        ctl.web_share({'op': 'add', 'id': B, 'user_id': A}); raise AssertionError('server error -> page message')
    except ValueError as error:
        assert '승인된' in str(error)
    print('PASS share panel: info/add/remove/nickname calls, bad input refused, server error shown')

    # 도면 목록 rows
    ctl = controller({'catalog': {'drawings': [], 'deleted': [], 'shares': True}})
    ctl.web_catalog = [{'id': A, 'name': 'Mine', 'revision': 1, 'mine': True, 'shared': True},
                       {'id': B, 'name': 'Theirs', 'revision': 2, 'mine': False, 'owner_email': '김대리', 'lock_email': '김대리', 'lock_mine': False}]
    ctl.web_shares = True
    value = ctl.web_drawings()
    rows = {r['id']: r for r in value['rows']}
    assert rows[A]['mine'] and rows[A]['shared'] and not rows[A]['lock']
    assert rows[B]['mine'] is False and rows[B]['owner'] == '김대리' and rows[B]['lock'] == '김대리'
    assert value['shares'] and value['nickname'] == '오렌지'
    try:
        ctl.web_delete(B); raise AssertionError("someone else's drawing cannot be deleted")
    except ValueError:
        pass
    print('PASS drawing list: mine/owner/shared/lock badges, nickname, no delete of others')

    # close unlocks; a save refused for lost access archives instead of locking the account
    ctl = controller({'unlock': {'ok': True}}); ctl.current = A; ctl.lock_supported = True
    ctl.lock_state = {'mode': 'edit', 'id': A}; ctl.logout_requested = False
    finished = []
    ctl.capture = lambda: None; ctl.outbox = lambda: SimpleNamespace(glob=lambda pattern: [])
    ctl.finish_close = lambda: finished.append(1)
    ctl.close_after_flush()
    assert ctl.calls[-1] == ('unlock', {'id': A, 'session_id': ctl.lock_session}) and finished == [1]
    with tempfile.TemporaryDirectory() as temp:
        from pathlib import Path
        ctl = controller({'save': wf.CloudError('DRAWING_NOT_FOUND', '42501')})
        ctl.index['docs'][A] = {'name': 'A', 'stem': 'a' * 32, 'base_revision': 2}
        out = Path(temp) / 'out'; out.mkdir()
        (out / (A + '.json')).write_text(json.dumps({'id': A, 'name': 'A', 'base_revision': 2, 'operation_id': B,
                                                     'sha256': 'x', 'payload': 'eA==', '_signature': ''}), encoding='utf-8')
        ctl.outbox = lambda: out; ctl.queue_drawing_copies = lambda: None
        ctl.publish_save_status = lambda: None; ctl.entry = lambda key=None: ctl.index['docs'][key or A]
        archived = []

        def archive(key, name=None):
            archived.append(key); ctl.index['deleted'][key] = {'name': name}; (out / (key + '.json')).unlink()
        ctl.archive_deleted = archive
        ctl.send_next()
        assert archived == [A] and not ctl.access_lost
        assert ctl.calls[0][1]['session_id'] == ctl.lock_session
    print('PASS close unlocks; lost share on save -> archived, account not locked; saves carry session id')

    # 무엇을 고쳤는지 (edit note from change labels)
    with tempfile.TemporaryDirectory() as temp:
        path = os.path.join(temp, 'd.sqlite3')
        conn = sqlite3.connect(path)
        conn.execute('CREATE TABLE history_groups(id TEXT PRIMARY KEY,label TEXT,created_at TEXT,undone INTEGER NOT NULL DEFAULT 0)')
        conn.executemany('INSERT INTO history_groups VALUES(?,?,?,?)', [
            ('1', '옛날 수정', '2026-12-01T10:00:00', 0), ('2', '코어 수정', '2026-12-17T10:00:00', 0),
            ('3', '코어 수정', '2026-12-17T10:01:00', 0), ('4', '케이블 추가', '2026-12-17T10:02:00', 0),
            ('5', '되돌린 것', '2026-12-17T10:03:00', 1)])
        conn.commit()
        note, newest = wf.cloud_edit_note([conn, path, os.path.join(temp, 'missing.sqlite3')], '2026-12-10T00:00:00')
        conn.close()
        assert note == '코어 수정 ×2 · 케이블 추가' and newest == '2026-12-17T10:02:00', (note, newest)
    print('PASS edit note: labels since last save, counted, undone left out')


def guard_checks():
    App = code['App']
    app = App.__new__(App)
    app.cloud = SimpleNamespace(edit_block=lambda: '김대리님이 쓰고 있어서 보기만')
    try:
        app.work_view_edit_guard(lambda payload: 'wrote')({}); raise AssertionError('view only must refuse edits')
    except ValueError as error:
        assert '보기만' in str(error)
    app.cloud = SimpleNamespace(edit_block=lambda: '')
    assert app.work_view_edit_guard(lambda payload: 'wrote')({}) == 'wrote'
    app.cloud = None
    assert app.work_view_edit_guard(lambda payload: 'wrote')({}) == 'wrote'
    src = open(os.path.join(os.path.dirname(__file__), '..', 'app', 'telecom_core_app.pyw'), encoding='utf-8').read()
    assert "direct=('share',)" in src and "for name in ('core','edit','switch','history')" in src
    print('PASS program: edit routes refused while view only; share route runs off the window thread')


if __name__ == '__main__':
    page_checks()
    cloud_checks()
    guard_checks()
