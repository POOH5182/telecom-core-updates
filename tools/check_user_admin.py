"""V478: 「👥 사용자 관리」 on the HTML screens (관리자만).

- The button is hidden until the server says this account is admin; then it shows the
  승인 대기 count (red number) on the 작업도면 top menu and on the 도면 목록 page.
- The panel lists everyone who logged in with Google (승인 대기 first), filters
  전체/승인 대기/승인됨/차단됨, and 승인 · 차단 · 승인 대기로 send share {op: admin_set}.
  Admin accounts have no buttons (the server also protects them).
- cloud/client.py web_share: admin_users (no server call for a non-admin), admin_set
  (status and user id checked, non-admin refused, server error shown as text).
All PASS/error lines are ASCII (Windows console)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from check_field_survey import wf
from check_shared_drawings import controller, node_check

A = '11111111-1111-1111-1111-111111111111'
B = '22222222-2222-2222-2222-222222222222'
C = '33333333-3333-3333-3333-333333333333'
ROWS = [
    {'user_id': A, 'email': 'boss@x', 'role': 'admin', 'status': 'approved', 'created_at': '2026-10-01T00:00:00Z', 'updated_at': '2026-10-01T00:00:00Z'},
    {'user_id': B, 'email': 'new1@x', 'role': 'user', 'status': 'pending', 'created_at': '2026-12-26T15:00:00Z', 'updated_at': '2026-12-26T15:00:00Z', 'nickname': ''},
    {'user_id': C, 'email': 'old@x', 'role': 'user', 'status': 'approved', 'created_at': '2026-11-01T00:00:00Z', 'updated_at': '2026-11-02T00:00:00Z', 'nickname': '김대리'},
]


def fail(text):
    print('::error::' + text)
    sys.exit(1)


def page_checks():
    picker = wf.drawing_picker_document({'token': 'T', 'version': 'x', 'email': 'a@b', 'reason': '', 'gis': False})
    page = wf.work_view_document({'nodes': [], 'cables': [], 'cores': [], 'slots': []}, {'live': 'T', 'token': 'T', 'name': 'x'})
    for label, text, btn in (('picker', picker, 'id="usersBtn"'), ('work', page, 'id="tabUsers"')):
        for need in (btn, 'initUsersButton(', 'id="usBack"', "shareApi('admin_users')", "shareApi('admin_set'", '승인 대기로'):
            if need not in text:
                fail(f'{label} page misses {need!r}')
        if btn + ' style="display:none"' not in text:
            fail(label + ' users button must start hidden (admin only)')
        node_check(text, label)
    print('PASS pages: users button (hidden until admin) on picker + work page, panel, JS parses')
    return picker, page


def cloud_checks():
    ctl = controller({'users': ROWS})
    ctl.session.profile['role'] = 'user'
    ctl.session.profile['user_id'] = C
    if ctl.web_share({'op': 'admin_users'}) != {'admin': False} or ctl.calls:
        fail('non-admin: admin_users must answer admin False without a server call')
    try:
        ctl.web_share({'op': 'admin_set', 'user_id': B, 'status': 'approved'})
        fail('non-admin admin_set must be refused')
    except ValueError:
        pass
    if ctl.calls:
        fail('non-admin admin_set must not call the server')

    live = [dict(r) for r in ROWS]

    def saved(kw):
        for r in live:
            if r['user_id'] == kw['user_id']:
                r['status'] = kw['status']
        return {'ok': True}
    ctl = controller({'users': lambda kw: [dict(r) for r in live], 'set_status': saved})
    ctl.session.profile.update(role='admin', user_id=A)
    value = ctl.web_share({'op': 'admin_users'})
    if not value.get('admin') or value.get('pending') != 1 or len(value['rows']) != 3:
        fail('admin_users value ' + json.dumps(value, ensure_ascii=True)[:300])
    rows = {r['user_id']: r for r in value['rows']}
    if not rows[A]['me'] or rows[B]['me'] or rows[A]['role'] != 'admin' or rows[C]['nickname'] != '김대리':
        fail('admin_users rows mapped wrong')
    if rows[B]['created'] != '2026-12-27 00:00':
        fail('created time must be Korea time: ' + rows[B]['created'])
    ctl.web_share({'op': 'admin_set', 'user_id': B, 'status': 'approved'})
    if ('set_status', {'user_id': B, 'status': 'approved'}) not in ctl.calls or ctl.calls[-1][0] != 'users':
        fail('admin_set must call set_status then read users again ' + repr(ctl.calls[-2:]))
    # V534: server answers ok but the status did not change -> the page gets a clear error
    stuck = controller({'users': ROWS, 'set_status': {'ok': True}})
    stuck.session.profile.update(role='admin', user_id=A)
    try:
        stuck.web_share({'op': 'admin_set', 'user_id': C, 'status': 'blocked'})
        fail('unchanged status after set_status must be reported')
    except ValueError as error:
        if 'approved' not in str(error):
            fail('unchanged status message should show the real status')
    for bad in ({'op': 'admin_set', 'user_id': B, 'status': 'admin'}, {'op': 'admin_set', 'user_id': 'x', 'status': 'blocked'}):
        n = len(ctl.calls)
        try:
            ctl.web_share(bad)
            fail('bad admin_set must be refused ' + repr(bad))
        except ValueError:
            pass
        if len(ctl.calls) != n:
            fail('bad admin_set reached the server')
    ctl = controller({'set_status': wf.CloudError('그 사람을 찾지 못했거나 관리자 계정이라 바꿀 수 없어요.', 'P0001')})
    ctl.session.profile.update(role='admin', user_id=A)
    try:
        ctl.web_share({'op': 'admin_set', 'user_id': A, 'status': 'blocked'})
        fail('server error must reach the page')
    except ValueError as error:
        if '관리자' not in str(error) or 'P0001' not in str(error):
            fail('server error text lost')
    # V535: server not answering -> admin still gets admin True + a reason (button stays)
    down = controller({'users': wf.CloudError('net', 'network')})
    down.session.profile.update(role='admin', user_id=A)
    v = down.web_share({'op': 'admin_users'})
    if not v.get('admin') or not v.get('error') or v.get('rows') is not None:
        fail('server down: admin_users must keep admin True with an error ' + json.dumps(v, ensure_ascii=True)[:200])
    print('PASS cloud: admin_users (non-admin no call, rows, pending, Korea time), admin_set, bad input, server error')


BROWSER_JS = r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const ROWS=JSON.parse(fs.readFileSync(path.join(dir,'rows.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  for(const [file,btnSel,admin] of [['picker.html','#usersBtn',true],['work.html','#tabUsers',true],['picker.html','#usersBtn',false],['picker.html','#usersBtn','down']]){
    const html=fs.readFileSync(path.join(dir,file),'utf8');
    const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[],sent=[];
    let rows=JSON.parse(JSON.stringify(ROWS));
    pg.on('pageerror',e=>errors.push(String(e)));
    pg.on('dialog',d=>d.accept());
    await pg.route('**/api/**',r=>{let b={};try{b=JSON.parse(r.request().postData()||'{}')}catch(e){}
      const name=r.request().url().split('/api/')[1].split('?')[0];sent.push([name,b]);let out={ok:false,error:'test'};
      if(name==='drawings')out={ok:true,value:{rows:[],current:null,last:null,loading:false,busy:false,switching:false,error:'',email:'a@b',shares:true}};
      if(name==='share'&&b.op==='admin_users'&&admin==='down')out={ok:true,value:{admin:true,rows:null,pending:0,error:'SERVER DOWN'}};
      else if(name==='share'&&b.op==='admin_users')out={ok:true,value:admin?{admin:true,rows,pending:rows.filter(x=>x.role!=='admin'&&x.status==='pending').length}:{admin:false}};
      if(name==='share'&&b.op==='admin_set'){const x=rows.find(x=>x.user_id===b.user_id);x.status=b.status;out={ok:true,value:{ok:true}}}
      if(name==='share'&&b.op==='state')out={ok:true,value:{mode:'edit',current:'',revision:0}};
      r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(out)})});
    await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
    await pg.goto('http://local.test/');await pg.waitForTimeout(700);
    const vis=await pg.$eval(btnSel,b=>getComputedStyle(b).display!=='none');
    if(!admin){check(!vis,'non-admin: button stays hidden');await pg.close();continue}
    if(admin==='down'){check(vis,'server down: admin still sees the button');check((await pg.$eval(btnSel,b=>b.textContent)).includes('!'),'server down: ! mark');
      await pg.click(btnSel);await pg.waitForTimeout(400);check((await pg.$eval('#usBody',b=>b.textContent)).includes('SERVER DOWN'),'server down: reason in panel');await pg.close();continue}
    check(vis,file+': admin sees the button');
    check((await pg.$eval(btnSel,b=>b.textContent)).includes('1'),file+': pending count 1 on button');
    if(btnSel==='#tabUsers')await pg.click('#moreBtn');/* V501: ☰ 더보기 메뉴 안 */
    await pg.click(btnSel);await pg.waitForTimeout(400);
    check(await pg.$eval('#usBack',b=>b.classList.contains('on')),file+': panel opens');
    const emails=await pg.$$eval('#usBody .us-row b',b=>b.map(x=>x.textContent));
    check(emails.length===3&&emails[0].startsWith('new1@x')&&emails[2].startsWith('boss@x'),file+': order pending first, admin last '+emails);
    check(!(await pg.$$eval('#usBody .us-row',r=>r[2].querySelectorAll('[data-us]').length)),file+': no buttons on admin');
    if(file==='work.html')await pg.screenshot({path:path.join(dir,'panel.png')});
    await pg.click(`#usBody [data-us="${ROWS[1].user_id}"][data-st="approved"]`);await pg.waitForTimeout(400);
    const set=sent.filter(x=>x[0]==='share'&&x[1].op==='admin_set');
    check(set.length===1&&set[0][1].status==='approved'&&set[0][1].user_id===ROWS[1].user_id,file+': admin_set sent '+JSON.stringify(set));
    check((await pg.$eval('#usMsg',m=>m.textContent)).includes('승인됨'),file+': done message');
    check(!/\d/.test(await pg.$eval(btnSel,b=>b.textContent)),file+': count gone after approving');
    await pg.click('#usBody [data-f="blocked"]');await pg.waitForTimeout(100);
    check((await pg.$$('#usBody .us-row')).length===0,file+': blocked filter empty');
    await pg.keyboard.press('Escape');await pg.waitForTimeout(100);
    check(!(await pg.$eval('#usBack',b=>b.classList.contains('on'))),file+': Esc closes');
    const mine=errors.filter(e=>/us[A-Z]|Users|admin/.test(e));
    check(!mine.length,file+': page errors '+mine.join(' | '));
    await pg.close();
  }
  await browser.close();console.log('ALLOK');
})();
"""


def browser_checks(picker, page):
    node = shutil.which('node')
    if not node or subprocess.run([node, '-e', "require('playwright')"], capture_output=True).returncode:
        print('SKIP playwright (node) not installed')
        return
    rows = [dict(user_id=r['user_id'], email=r['email'], role=r['role'], status=r['status'], nickname=r.get('nickname', ''),
                 created=r['created_at'][:16].replace('T', ' '), updated='', me=r['role'] == 'admin') for r in ROWS]
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'picker.html').write_text(picker, encoding='utf-8')
        (d / 'work.html').write_text(page, encoding='utf-8')
        (d / 'rows.json').write_text(json.dumps(rows), encoding='utf-8')
        js = d / 'run.js'
        js.write_text(BROWSER_JS, encoding='utf-8')
        r = subprocess.run([node, str(js), str(d)], capture_output=True, text=True, timeout=180, encoding='utf-8')
        if os.environ.get('USERS_SHOT') and (d / 'panel.png').exists():
            shutil.copy(d / 'panel.png', os.environ['USERS_SHOT'])
    if 'SKIPBROWSER' in r.stdout:
        print('SKIP chromium not available')
        return
    if r.returncode != 0 or 'ALLOK' not in r.stdout:
        fail('browser: ' + (r.stdout + r.stderr)[-1500:].encode('ascii', 'replace').decode())
    print('PASS browser: admin sees button + count, panel order, approve sends admin_set, filter, Esc; non-admin hidden')


if __name__ == '__main__':
    picker, page = page_checks()
    cloud_checks()
    browser_checks(picker, page)
    print('PASS check_user_admin')
