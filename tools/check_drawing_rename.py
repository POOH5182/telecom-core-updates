"""V607: 도면 이름 바꾸기 (user 2026-12-31: 도면명 수정할수있게).

- HTML 도면 목록: 줄을 고르고 「✏ 이름 바꾸기」(또는 F2) -> 이름 입력 -> rename_drawing {id,name}.
  다른 사람 도면은 단추가 흐림. 서버 단계가 남으면 목록이 끝날 때까지 기다림.
- 작업도면 ☰ 더보기 「✏ 도면 이름 바꾸기」 / 위쪽 도면 이름 두 번 누르기 -> 지금 열린 도면.
- Cloud (CloudController.web_rename): 열린 도면·서버에 안 올린 도면은 이름만 바꾸고 다음 동기화가 보냄;
  다른 서버 도면은 load -> 같은 내용·같은 revision 검사로 save(name) 한 번; 주인만; 실패는 그대로 알림.
- 이 PC 화면 설정(상자 위치·측정표·작업 끝 체크)이 새 이름으로 따라감 (새 이름에 있던 것은 덮지 않음).
- PC 저장 방식: 파일과 scenarios 폴더 이름을 함께 바꿈, 열린 도면·기본 도면은 거절.
All PASS/error lines are ASCII (Windows console)."""
import json
import os
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code, wf
from check_drawing_delete import request

A = '11111111-1111-1111-1111-111111111111'
B = '22222222-2222-2222-2222-222222222222'
C = '33333333-3333-3333-3333-333333333333'
S = '44444444-4444-4444-4444-444444444444'


def page_checks():
    page = wf.drawing_picker_document({'token': 'T', 'version': 'x', 'email': '', 'reason': '', 'gis': False})
    assert 'id="selRen"' in page and "api('rename_drawing'" in page and 'prompt(' in page.split('async function renameIt', 1)[1][:400]
    assert "e.key==='F2'" in page
    assert 'function canRen(r){return !!r&&r.mine!==false' in page
    work = wf.WORK_VIEW_TEMPLATE
    assert 'id="tabRename"' in work and 'async function renameDrawing' in work
    assert "$('tabRename').onclick=renameDrawing" in work and "$('fname').ondblclick=renameDrawing" in work
    body = work.split('async function renameDrawing', 1)[1][:1400]
    assert "api('rename_drawing',{id:'',name})" in body and "'route_boxes','measures','tally_checks'" in body
    print('PASS pages: picker rename button + F2, work page menu button + double-click name')
    browser_check(page)


BROWSER_JS = r'''
const {chromium}=require('playwright');const fs=require('fs');
const html=fs.readFileSync(process.argv[2],'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let b;try{b=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const p=await b.newPage();const calls=[],bodies=[],errors=[];let answer='  New   Bee  ';p.on('pageerror',e=>errors.push(String(e)));
  const st={rows:[{id:'A',name:'Open A'},{id:'B',name:'Bee'},{id:'S',name:'Shared',mine:false,owner:'x@y'}],current:'A',can_view:true,busy:false,switching:false,rename:null};
  p.on('dialog',d=>{if(d.type()==='prompt')d.accept(answer);else d.accept()});
  await p.route('**/*',async r=>{const u=r.request().url();
    if(u.includes('/api/')){const name=u.split('/api/')[1].split('?')[0];calls.push(name);
      if(name==='live')return r.fulfill({status:200,body:''});
      if(name==='rename_drawing'){const q=JSON.parse(r.request().postData()||'{}');bodies.push(q);
        setTimeout(()=>{st.rows.forEach(x=>{if(x.id===q.id)x.name=q.name});st.rename={id:q.id,status:'done',name:q.name}},400);
        return r.fulfill({json:{ok:true,id:q.id,old:'Bee',name:q.name,done:false}})}
      if(name==='drawings')return r.fulfill({json:{ok:true,value:st}});
      return r.fulfill({json:{ok:true,value:{}}})}
    return r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html})});
  await p.goto('http://x.test/?t=T&pick=1');await p.waitForTimeout(500);
  check(await p.locator('#selRen').isDisabled(),'rename disabled before a row is picked');
  await p.click('li[data-id="S"] .nm');check(await p.locator('#selRen').isDisabled(),'shared (not mine) cannot be renamed');
  await p.click('li[data-id="A"] .nm');check(!(await p.locator('#selRen').isDisabled()),'open drawing can be renamed (cloud)');
  await p.click('li[data-id="B"] .nm');await p.click('#selRen');await p.waitForTimeout(1500);
  check(bodies.length===1&&bodies[0].id==='B'&&bodies[0].name==='New Bee','sent trimmed name for B: '+JSON.stringify(bodies));
  check((await p.locator('li[data-id="B"] .nm').textContent()).includes('New Bee'),'list shows the new name');
  check((await p.locator('#msg').textContent()).includes('New Bee'),'message says renamed');
  check(!calls.includes('open_drawing'),'rename does not open');
  answer='Open A';await p.keyboard.press('F2');await p.waitForTimeout(300);
  check(bodies.length===2&&bodies[1].name==='Open A','F2 renames the selected row, same-name asks first');
  check(!errors.length,errors.join(';'));console.log('ALLOK');await b.close()})();
'''


def browser_check(page):
    import shutil
    import subprocess
    node = shutil.which('node')
    if not node or subprocess.run([node, '-e', "require('playwright')"], capture_output=True, text=True).returncode:
        print('SKIP playwright (node) not installed'); return
    with tempfile.TemporaryDirectory() as d:
        html = os.path.join(d, 'page.html'); js = os.path.join(d, 'run.js')
        open(html, 'w', encoding='utf-8').write(page); open(js, 'w', encoding='utf-8').write(BROWSER_JS)
        r = subprocess.run([node, js, html], capture_output=True, text=True, timeout=120, encoding='utf-8')
    if 'SKIPBROWSER' in r.stdout:
        print('SKIP chromium not available'); return
    assert r.returncode == 0 and 'ALLOK' in r.stdout, (r.stdout + r.stderr)[-1500:]
    print('PASS browser: pick a row -> rename (prompt) -> server name, shared row greyed, F2')


def cloud_checks():
    calls = []

    class Jobs:
        busy = False
        result = None

        def run(self, fn, done, failed):
            try:
                value = fn()
            except Exception as error:
                failed(error); return True
            done(value); return True

    def make():
        ctl = wf.CloudController.__new__(wf.CloudController)
        ctl.jobs = Jobs(); ctl.access_lost = False; ctl.closing = False; ctl.switching = False; ctl.current = A
        ctl.web_catalog = [{'id': A, 'name': 'Open A', 'revision': 2}, {'id': B, 'name': 'Server B', 'revision': 5},
                           {'id': S, 'name': 'Shared', 'revision': 1, 'mine': False}]
        ctl.web_catalog_at = time.monotonic(); ctl.web_catalog_error = ''; ctl.web_delete_state = None; ctl.web_rename_state = None
        ctl.index = {'docs': {A: {'name': 'Open A', 'stem': 'a' * 32, 'base_revision': 2, 'synced_name': 'Open A'},
                              B: {'name': 'Server B', 'stem': 'b' * 32, 'base_revision': 5, 'synced_name': 'Server B'},
                              C: {'name': 'Local C', 'stem': 'c' * 32, 'base_revision': 0}}, 'current': A, 'deleted': {}}
        ctl.lock_state = None; ctl.open_refused = None
        moved = []
        ctl.app = SimpleNamespace(update_title=lambda: None, work_view_prefs_rename=lambda o, n: moved.append((o, n)))
        ctl.moved = moved
        ctl.persisted = 0

        def persist():
            ctl.persisted += 1
        ctl.persist = persist

        def call(op, **kw):
            calls.append((op, kw))
            if op == 'load':
                return {'id': kw['id'], 'name': 'Server B', 'revision': 5, 'payload': 'UEFZ', 'sha256': 'abc'}
            if op == 'save':
                if ctl.fail:
                    raise ctl.fail
                return {'id': kw['id'], 'name': kw['name'], 'revision': 6, 'sha256': kw['sha256']}
            raise AssertionError(op)
        ctl.fail = None
        ctl.session = SimpleNamespace(profile={'email': 'a@b'}, call=call)
        return ctl

    ctl = make()
    for bad_id, bad_name in ((A, ''), (A, 'x' * 121), ('nope', 'ok'), ('55555555-5555-5555-5555-555555555555', 'ok'), (S, 'mine now')):
        try:
            ctl.web_rename(bad_id, bad_name); raise AssertionError('must refuse %r' % bad_id)
        except ValueError:
            pass
    assert not calls and not ctl.moved
    # open drawing: name changes here; the next sync (capture) sends it
    r = ctl.web_rename('', '  Open   A2 ')
    assert r['done'] and r['name'] == 'Open A2' and r['old'] == 'Open A' and not calls, r
    assert ctl.index['docs'][A]['name'] == 'Open A2' and ctl.index['docs'][A]['synced_name'] == 'Open A', 'synced_name kept -> capture sends'
    assert ctl.moved == [('Open A', 'Open A2')] and ctl.web_drawings()['rows'][0]['name'] == 'Open A2'
    # never-sent drawing: local only
    r = ctl.web_rename(C, 'Local C2')
    assert r['done'] and not calls and ctl.index['docs'][C]['name'] == 'Local C2'
    # another server drawing: load + save with same payload/sha and revision check, cache follows
    r = ctl.web_rename(B, 'Server B2')
    assert r['done'] is False and ctl.web_rename_state['status'] == 'done', ctl.web_rename_state
    assert [c[0] for c in calls] == ['load', 'save'], calls
    save = calls[1][1]
    assert save['name'] == 'Server B2' and save['base_revision'] == 5 and save['payload'] == 'UEFZ' and save['sha256'] == 'abc'
    cached = ctl.index['docs'][B]
    assert cached['name'] == cached['synced_name'] == 'Server B2' and cached['base_revision'] == 6
    assert ('Server B', 'Server B2') in ctl.moved
    assert ctl.web_drawings()['rename']['status'] == 'done'
    # server refusal: reported, nothing changed
    ctl = make(); calls.clear(); ctl.fail = wf.CloudError('conflict', 'PT409')
    ctl.web_rename(B, 'Nope')
    assert ctl.web_rename_state['status'] == 'failed' and ctl.web_rename_state['error']
    assert ctl.index['docs'][B]['name'] == 'Server B' and not ctl.moved
    # someone else editing the open drawing: refused
    ctl = make(); ctl.lock_state = {'id': A, 'mode': 'view', 'holder': 'kim'}
    try:
        ctl.web_rename(A, 'X'); raise AssertionError('view-only must refuse')
    except ValueError:
        pass
    print('PASS cloud rename: open drawing via next sync, other server drawing load+save name only, owner only, failure kept')


def prefs_checks():
    with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, TELECOM_APP_HOME=temp):
        path = code['app_dir']() / 'data' / 'work_view_prefs.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'route_boxes': {'Old': {'k': [1, 2]}, 'Keep': {'z': [0, 0]}}, 'measures': {'Old': 'T'},
                                    'tally_checks': {'Old': ['a'], 'New': ['b']}, 'box_font': 120}), encoding='utf-8')
        fake = SimpleNamespace()
        assert code['App'].work_view_prefs_rename(fake, 'Old', 'New') is True
        value = json.loads(path.read_text(encoding='utf-8'))
        assert value['route_boxes'] == {'New': {'k': [1, 2]}, 'Keep': {'z': [0, 0]}}
        assert value['measures'] == {'New': 'T'}
        assert value['tally_checks'] == {'Old': ['a'], 'New': ['b']}, 'existing settings of the new name are not overwritten'
        assert value['box_font'] == 120
    print('PASS prefs follow the new name (box positions, measure table, work-done checks), never overwrite')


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
            for name in ('Ren one', 'Ren two'):
                assert api('new_drawing', {'name': name})['ok']
                deadline = time.time() + 5
                while time.time() < deadline and app.store.path.stem != name:
                    app.update(); time.sleep(.02)
            assert app.store.path.stem == 'Ren two'
            rows = api('drawings', {})['value']['rows']
            one = [r for r in rows if r['name'] == 'Ren one'][0]; two = [r for r in rows if r['name'] == 'Ren two'][0]
            assert api('rename_drawing', {'id': two['id'], 'name': 'X'})['ok'] is False, 'open drawing refused (PC)'
            assert api('rename_drawing', {'id': one['id'], 'name': 'Ren two'})['ok'] is False, 'same name refused'
            assert api('rename_drawing', {'id': one['id'], 'name': 'a/b'})['ok'] is False, 'bad characters refused'
            done = api('rename_drawing', {'id': one['id'], 'name': 'Ren first'})
            assert done['ok'] and done['done'] and done['old'] == 'Ren one', done
            names = [r['name'] for r in api('drawings', {})['value']['rows']]
            assert 'Ren first' in names and 'Ren one' not in names and 'Ren two' in names, names
            assert (code['app_dir']() / 'data' / 'projects' / 'Ren first.sqlite3').is_file()
            assert not errors, errors
        finally:
            app.on_close()
    faulthandler.cancel_dump_traceback_later()
    print('PASS PC rename from the page: file renamed, open drawing / same name / bad characters refused')


if __name__ == '__main__':
    page_checks()
    cloud_checks()
    prefs_checks()
    ui_checks()
