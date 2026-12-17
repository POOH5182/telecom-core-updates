"""V311: 도면 고르기 (HTML) - delete a drawing, and one click opens the 작업도면.

- Each row (except the open drawing / default drawing) has a 「삭제」 button; the page asks to confirm.
- Cloud: web_delete uses the same server 'delete' call + 삭제 보관함 (archive_deleted); the open
  drawing and unknown drawings are refused; a failure is reported to the page.
- PC: the file moves to backup/deleted_drawings (not erased); the open drawing is refused.
- Opening: the page goes to the 작업도면 as soon as the drawing is open and viewable, without waiting
  for the background server sync, and shows 「여는 중…」 instead of a second 「작업도면 보기」 button.
All PASS/error lines are ASCII (Windows console)."""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code, wf

A = '11111111-1111-1111-1111-111111111111'
B = '22222222-2222-2222-2222-222222222222'
C = '33333333-3333-3333-3333-333333333333'


def request(url, token=None, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), method='GET' if body is None else 'POST')
    if token:
        req.add_header('X-Telecom-Token', token)
    req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return response.status, response.read().decode('utf-8')
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode('utf-8')


def page_checks():
    page = wf.drawing_picker_document({'token': 'T', 'version': 'x', 'email': '', 'reason': '', 'gis': False})
    assert "api('delete_drawing'" in page and 'data-del=' in page and 'confirm(' in page.split('async function deleteIt', 1)[1][:400]
    assert '여는 중' in page and 'function openBtn' in page
    assert '(state.can_view||!state.busy)' in page, 'opened + viewable -> go now, do not wait for the background sync'
    assert 'r.id===state.current||r.default' in page, 'no delete button on the open drawing'
    print('PASS picker page: delete button with confirm, one-click open')


def cloud_checks():
    calls = []

    class Jobs:
        busy = False
        result = {'id': B, 'deleted': True}

        def run(self, fn, done, failed):
            calls.append(fn())
            if isinstance(self.result, Exception):
                failed(self.result)
            else:
                done(self.result)
            return True

    def make():
        ctl = wf.CloudController.__new__(wf.CloudController)
        ctl.jobs = Jobs(); ctl.access_lost = False; ctl.closing = False; ctl.switching = False; ctl.current = A
        ctl.web_catalog = [{'id': A, 'name': 'Open A', 'revision': 2}, {'id': B, 'name': 'Server B', 'revision': 5}]
        ctl.web_catalog_at = time.monotonic(); ctl.web_catalog_error = ''; ctl.web_delete_state = None
        ctl.index = {'docs': {C: {'name': 'Local C', 'stem': 'c', 'base_revision': 0}}, 'current': A, 'deleted': {}}
        ctl.session = SimpleNamespace(profile={'email': 'a@b'}, call=lambda op, **kw: (op, kw))
        ctl.archived = []
        ctl.archive_deleted = lambda key, name=None: (ctl.archived.append(key), ctl.index['deleted'].__setitem__(key, {'name': name}))
        ctl.entry = lambda: {'name': 'Open A'}
        return ctl
    ctl = make()
    for bad in (A, 'nope', '44444444-4444-4444-4444-444444444444'):
        try:
            ctl.web_delete(bad); raise AssertionError('must refuse ' + bad)
        except ValueError:
            pass
    assert not calls and not ctl.archived
    result = ctl.web_delete(B)
    assert calls and calls[0][0] == 'delete' and calls[0][1]['id'] == B and calls[0][1]['base_revision'] == 5, calls
    assert ctl.archived == [B] and ctl.web_delete_state['status'] == 'done' and result['id'] == B
    assert B not in [r['id'] for r in ctl.web_drawings()['rows']]
    # never-sent local drawing: archived without a server call
    calls.clear(); ctl.web_delete(C)
    assert not calls and C in ctl.archived
    # server failure -> reported, nothing archived
    ctl = make(); ctl.jobs.result = wf.CloudError('conflict', '40001'); calls.clear()
    ctl.web_delete(B)
    assert not ctl.archived and ctl.web_delete_state['status'] == 'failed' and ctl.web_delete_state['error']
    assert ctl.web_drawings()['delete']['status'] == 'failed'
    # list not loaded yet -> refused (a server drawing could be hidden only locally)
    ctl = make(); ctl.web_catalog = None
    try:
        ctl.web_delete(C); raise AssertionError('refuse while the server list is loading')
    except ValueError:
        pass
    print('PASS cloud delete: server delete + archive, open/unknown refused, failure reported')


def ui_checks():
    if sys.platform != 'win32' and not os.environ.get('TELECOM_CHECK_UI'):
        return
    import faulthandler
    faulthandler.dump_traceback_later(180, exit=True)
    with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, TELECOM_APP_HOME=temp):
        app = code['App']()
        errors = []; app.report_callback_exception = lambda *a: errors.append(a)
        try:
            app.update()
            url = app.work_view_server_start().url()
            token = url.split('t=', 1)[1]; base = url.split('/?', 1)[0]
            box = {}

            def run(fn):
                t = threading.Thread(target=lambda: box.__setitem__('r', fn())); t.start(); deadline = time.time() + 60
                while t.is_alive() and time.time() < deadline:
                    app.update(); time.sleep(.02)
                t.join(1); return box.pop('r')

            def api(name, body):
                return json.loads(run(lambda: request(base + '/api/' + name, token, body))[1])
            for name in ('Del one', 'Del two'):
                assert api('new_drawing', {'name': name})['ok']
                deadline = time.time() + 5
                while time.time() < deadline and app.store.path.stem != name:
                    app.update(); time.sleep(.02)
            assert app.store.path.stem == 'Del two'
            rows = api('drawings', {})['value']['rows']
            one = [r for r in rows if r['name'] == 'Del one'][0]; two = [r for r in rows if r['name'] == 'Del two'][0]
            assert api('delete_drawing', {'id': two['id']})['ok'] is False, 'open drawing refused'
            done = api('delete_drawing', {'id': one['id']})
            assert done['ok'] and done['deleted'], done
            names = [r['name'] for r in api('drawings', {})['value']['rows']]
            assert 'Del one' not in names and 'Del two' in names, names
            kept = list((code['app_dir']() / 'backup' / 'deleted_drawings').glob('*_Del one/Del one.sqlite3'))
            assert kept, 'deleted drawing kept in backup/deleted_drawings'
            assert not errors, errors
        finally:
            app.on_close()
    faulthandler.cancel_dump_traceback_later()
    print('PASS PC delete from the page: open drawing refused, file kept in backup/deleted_drawings')


if __name__ == '__main__':
    page_checks()
    cloud_checks()
    ui_checks()
