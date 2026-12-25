"""V232: 도면 고르기 in HTML; the old window never has to pop up at start.

- Starting with the HTML screen no longer opens the 「내 도면」 window (cloud) or
  the 시작 도면 window (local), which used to keep the old window on screen.
- The page server answers with the 도면 고르기 page when no drawing is open yet
  (cloud) or the drawing is still 임시도면; /?t=..&pick=1 always shows it.
- The list opens a drawing, makes a new one, and reports which one is open.
All PASS/error lines are ASCII (Windows console)."""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code, wf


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


def pure_checks():
    page = wf.drawing_picker_document({'token': 'T</script>', 'version': '261203.06v', 'email': 'a@b', 'reason': '<b>x</b>', 'gis': True})
    assert '</script>' not in page.split('id="meta"', 1)[1].split('</script>', 1)[0], 'meta block is closed only by its own tag'
    assert 'id="tabApp"' not in page and "show_app" not in page and 'id="tabQuit"' in page and "api('open_drawing'" in page and "api('new_drawing'" in page
    assert "api('test_drawing'" in page and 'esc(M.reason)' in page
    # server: pick=1 serves the picker route, and 'picker' is never a POST route
    seen = []
    server = wf.WorkViewServer({'page': lambda: 'WORK', 'picker': lambda: seen.append(1) or 'PICK'}, direct=('page', 'picker'))
    try:
        base = f'http://127.0.0.1:{server.port}'
        assert request(server.url())[1] == 'WORK'
        assert request(server.url() + '&pick=1')[1] == 'PICK' and seen == [1]
        assert request(base + '/api/picker', server.token, {})[0] == 404
    finally:
        server.close()
    # cloud controller: list, open and new without the 「내 도면」 window
    ctl = wf.CloudController.__new__(wf.CloudController)
    runs = []

    class Jobs:
        busy = False

        def run(self, fn, done, failed):
            runs.append(1); done({'drawings': [{'id': '11111111-1111-1111-1111-111111111111', 'name': 'Server A', 'revision': 3, 'updated_at': '2026-12-03T10:00:00'}], 'deleted': []}); return True
    ctl.jobs = Jobs(); ctl.access_lost = False; ctl.switching = False; ctl.current = None
    ctl.web_catalog = None; ctl.web_catalog_at = 0; ctl.web_catalog_error = ''
    ctl.session = SimpleNamespace(profile={'email': 'a@b'}, call=lambda name: None)
    ctl.index = {'docs': {'22222222-2222-2222-2222-222222222222': {'name': 'Local B', 'stem': 'x'}}, 'current': '11111111-1111-1111-1111-111111111111', 'deleted': {}}
    ctl.archive_deleted = lambda *a: None
    value = ctl.web_drawings()
    names = [r['name'] for r in value['rows']]
    assert names[0] == 'Server A' and 'Local B' in names and value['last'] == '11111111-1111-1111-1111-111111111111', value
    assert [r for r in value['rows'] if r['name'] == 'Local B'][0]['local'] is True
    # V447: the server time is UTC; the list shows Korea time (+9), also over midnight
    assert value['rows'][0]['updated'] == '2026-12-03 19:00', value['rows'][0]
    for raw, want in (('2026-12-31T15:30:11.12345+00:00', '2027-01-01 00:30'), ('2026-12-03T19:00:00+09:00', '2026-12-03 19:00'), ('2026-12-03T10:00:00Z', '2026-12-03 19:00'), ('', ''), ('PC 저장', 'PC 저장')):
        assert wf.korea_time_text(raw) == want, (raw, wf.korea_time_text(raw))
    assert '도면 목록' in page and '도면 고르기' not in page and '마지막 수정 ' in page
    opened = []
    ctl.open_drawing = lambda row: opened.append(row['id'])
    assert ctl.web_open('11111111-1111-1111-1111-111111111111') == '11111111-1111-1111-1111-111111111111' and opened
    for bad in ('nope', '33333333-3333-3333-3333-333333333333'):
        try:
            ctl.web_open(bad); raise AssertionError('unknown drawing must be refused')
        except ValueError:
            pass
    saved = []
    ctl.ensure_saved = lambda fn: saved.append(fn)
    try:
        ctl.web_new('  '); raise AssertionError('empty name refused')
    except ValueError:
        pass
    new_id = ctl.web_new('New C'); assert saved and len(new_id) == 36
    print('PASS drawing picker page, pick=1 route, cloud list/open/new without the old window')


def ui_checks():
    if sys.platform != 'win32' and not os.environ.get('TELECOM_CHECK_UI'):
        return
    import faulthandler
    faulthandler.dump_traceback_later(180, exit=True)
    with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, TELECOM_APP_HOME=temp):
        g = code['App'].__init__.__globals__
        g['AUTO_HTML_ON_START'] = True
        try:
            app = code['App']()
        finally:
            g['AUTO_HTML_ON_START'] = False
        errors = []; app.report_callback_exception = lambda *a: errors.append(a)
        try:
            assert app._work_view_html_start is True
            app.update()
            assert not app.work_view_open_dialogs(), 'no start-up window when the HTML screen starts'
            opened = []
            with patch.object(code['webbrowser'], 'open', lambda url: opened.append(url)):
                url = app.auto_open_work_view()
            assert url and opened == [url]
            app.update(); assert app.state() == 'withdrawn', 'empty drawing: old window stays hidden, page shows the list'
            token = url.split('t=', 1)[1]; base = url.split('/?', 1)[0]
            box = {}

            def run(fn):
                t = threading.Thread(target=lambda: box.__setitem__('r', fn())); t.start(); deadline = time.time() + 60
                while t.is_alive() and time.time() < deadline:
                    app.update(); time.sleep(.02)
                t.join(1); return box.pop('r')
            page = run(lambda: request(url))[1]
            # V242: an empty (new) drawing starts as 현장반영 and opens as the 작업도면
            assert 'id="tabPick"' in page and 'id="appTabs"' in page, 'empty drawing -> work page (V242)'
            assert 'id="list"' in run(lambda: request(url + '&pick=1'))[1]
            listed = json.loads(run(lambda: request(base + '/api/drawings', token, {}))[1])
            assert listed['ok'] and listed['value']['can_view'] is True and listed['value']['rows'], listed
            made = json.loads(run(lambda: request(base + '/api/new_drawing', token, {'name': 'HTML new'}))[1])
            assert made['ok'], made
            deadline = time.time() + 5
            while time.time() < deadline and app.store.path.stem != 'HTML new':
                app.update(); time.sleep(.02)
            assert app.store.path.stem == 'HTML new' and app.state() == 'withdrawn'
            listed = json.loads(run(lambda: request(base + '/api/drawings', token, {}))[1])['value']
            assert listed['can_view'] is True and listed['kind'] == 'before', ('new drawing opens as 전도면', listed.get('reason'))
            bad = json.loads(run(lambda: request(base + '/api/new_drawing', token, {'name': 'a/b'}))[1])
            assert bad['ok'] is False
            # a drawing in 현장반영 opens as the 작업도면; pick=1 still shows the list
            s = app.store; a = s.add_node('P A', 0, 0); b = s.add_node('P B', 300, 0); s.add_cable(a, b, 'K', '12C', '기설')
            app.set_scenario_kind('before'); app.refresh(); app.save_current_drawing(silent=True)
            page = run(lambda: request(url))[1]
            assert 'id="tabPick"' in page and 'id="appTabs"' in page, 'work page with the drawing list tab'
            assert 'id="list"' in run(lambda: request(url + '&pick=1'))[1]
            listed = json.loads(run(lambda: request(base + '/api/drawings', token, {}))[1])['value']
            assert listed['can_view'] is True and listed['current_name'] == 'HTML new'
            other = [r for r in listed['rows'] if r['name'] != 'HTML new'][0]
            moved = json.loads(run(lambda: request(base + '/api/open_drawing', token, {'id': other['id']}))[1])
            assert moved['ok'], moved
            deadline = time.time() + 5
            while time.time() < deadline and app.store.path.stem == 'HTML new':
                app.update(); time.sleep(.02)
            assert app.store.path.stem == other['name'] and app.state() == 'withdrawn'
            assert not errors, errors
        finally:
            app.on_close()
    faulthandler.cancel_dump_traceback_later()
    print('PASS Windows HTML start: no start-up window, empty/new drawing opens as work page, new/open drawing from the page, old window stays hidden')


if __name__ == '__main__':
    pure_checks()
    ui_checks()
