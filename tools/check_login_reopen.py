"""V543: login page 「↻ Google 창 다시 열기」 / 「✕ 취소」 while it waits for the Google tab.

2026-12-28 (and 12-16) the login page stayed on 「브라우저에서 Google 로그인을 완료해 주세요.」 because the
Google tab was lost, and the only way out was the 3-minute wait.
- cloud_google_login(cancel, opened) reports the Google page address; cancel ends the wait at once.
- CloudLogin: web_reopen opens that same address again (only while waiting); web_cancel_login stops the wait.
- login_view_status carries 'google'; the page shows the two buttons only while waiting.
All PASS/error lines are ASCII (Windows console)."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code, wf


def pure_checks():
    state = wf.login_view_state()
    assert state['google'] is False and wf.login_view_status(state)['google'] is False
    state['google'] = True
    assert wf.login_view_status(state)['google'] is True
    page = wf.login_view_document({'token': 'T', 'version': 'x'})
    assert 'id="reopen"' in page and 'id="gcancel"' in page
    assert "api('reopen'" in page and "api('cancel_login'" in page
    assert "classList.toggle('on',!!(s.google&&s.busy" in page
    print('PASS page: reopen / cancel buttons only while waiting for Google')


def google_login_checks():
    cancel = threading.Event()
    seen, opened = [], []
    result = {}

    def run():
        try:
            wf.cloud_google_login(cancel, seen.append)
        except wf.CloudError as error:
            result['error'] = str(error)

    with patch.object(wf.webbrowser, 'open', lambda url: opened.append(url) or True):
        worker = threading.Thread(target=run, daemon=True)
        started = time.monotonic()
        worker.start()
        for _ in range(100):
            if seen:
                break
            time.sleep(0.05)
        assert seen and opened and seen[0] == opened[0] and '/auth/v1/authorize?' in seen[0], (seen, opened)
        cancel.set()
        worker.join(10)
    assert not worker.is_alive() and time.monotonic() - started < 10, 'cancel must end the wait at once'
    assert '취소' in result.get('error', ''), result
    print('PASS cloud_google_login: reports the Google address, cancel ends the wait')


def window_checks():
    class Jobs:
        busy = True
    login = wf.CloudLogin.__new__(wf.CloudLogin)
    login.jobs = Jobs()
    login.cancel = threading.Event()
    login.google_url = 'https://example.invalid/auth/v1/authorize?x=1'
    opened = []
    with patch.object(wf.webbrowser, 'open', lambda url: opened.append(url) or True):
        assert login.web_reopen({}) == {'ok': True} and opened == [login.google_url]
        login.google_url = ''
        try:
            login.web_reopen({}); raise AssertionError('reopen needs a waiting Google login')
        except ValueError:
            pass
    assert login.web_cancel_login({}) == {'ok': True} and login.cancel.is_set()
    # login() publishes 'google' to the page while waiting and clears it afterwards
    login.web_state = wf.login_view_state()
    login.cache = Path(tempfile.gettempdir()) / 'never-used-login.bin'
    login.remember = SimpleNamespace(get=lambda: False)
    login.info = SimpleNamespace(set=lambda text: None)
    flags = []

    def fake_google(cancel, opened=None):
        opened('https://g.invalid/a')
        flags.append((login.web_state['google'], login.google_url))
        raise wf.CloudError('로그인이 취소됐거나 시간이 지났습니다. 다시 시도해 주세요.')

    class RunJobs:
        busy = False

        def run(self, fn, done, failed):
            try:
                done(fn())
            except Exception as error:
                failed(error)
    login.jobs = RunJobs()
    errors = []
    login.failed = errors.append
    with patch.dict(wf.cloud_google_login.__globals__, {'cloud_google_login': fake_google}):
        login.login()
    assert flags == [(True, 'https://g.invalid/a')], flags
    assert login.web_state['google'] is False and login.google_url == '' and errors, (login.web_state, errors)
    print('PASS login window: reopen only while waiting, cancel sets the stop flag, google flag cleared')


BROWSER_JS = r'''
const {chromium}=require('playwright');const fs=require('fs');
const html=fs.readFileSync(process.argv[2],'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let b;try{b=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const p=await b.newPage();const calls=[];const errors=[];p.on('pageerror',e=>errors.push(String(e)));
  let st={info:'브라우저에서 Google 로그인을 완료해 주세요.',busy:true,google:true,approved:false,closed:false,remember:true};
  await p.route('**/*',async r=>{const u=r.request().url();
    if(u.includes('/api/')){const name=u.split('/api/')[1].split('?')[0];
      if(name==='status')return r.fulfill({contentType:'application/json',body:JSON.stringify({ok:true,value:st})});
      if(name==='live')return r.fulfill({status:204,body:''});
      calls.push(name);if(name==='cancel_login')st=Object.assign({},st,{busy:false,google:false,info:'로그인이 취소됐거나 시간이 지났습니다.'});
      return r.fulfill({contentType:'application/json',body:'{"ok":true}'})}
    return r.fulfill({contentType:'text/html',body:html})});
  await p.goto('http://127.0.0.1:9/');await p.waitForTimeout(1500);
  check(await p.isVisible('#reopen')&&await p.isVisible('#gcancel'),'buttons shown while waiting');
  await p.click('#reopen');await p.waitForTimeout(300);check(calls.includes('reopen'),'reopen called');
  await p.click('#gcancel');await p.waitForTimeout(1600);
  check(calls.includes('cancel_login'),'cancel called');
  check(!(await p.isVisible('#reopen')),'buttons hidden after cancel');
  check(!(await p.isDisabled('#login')),'login button usable again');
  check(!errors.length,'page errors '+errors.join(';'));
  console.log('ALLOK');await b.close();
})();
'''


def browser_check():
    node = shutil.which('node')
    if not node:
        print('SKIP node not available'); return
    with tempfile.TemporaryDirectory() as temp:
        html = Path(temp) / 'login.html'
        html.write_text(wf.login_view_document({'token': 'T', 'version': 'x'}), encoding='utf-8')
        js = Path(temp) / 'check.js'
        js.write_text(BROWSER_JS, encoding='utf-8')
        env = dict(os.environ)
        r = subprocess.run([node, str(js), str(html)], capture_output=True, text=True, timeout=120, encoding='utf-8', env=env)
    if 'SKIPBROWSER' in r.stdout or 'Cannot find module' in r.stderr:
        print('SKIP chromium not available'); return
    assert r.returncode == 0 and 'ALLOK' in r.stdout, (r.stdout + r.stderr)[-1500:]
    print('PASS browser: waiting shows reopen/cancel, cancel hides them and frees the login button')


if __name__ == '__main__':
    pure_checks()
    google_login_checks()
    window_checks()
    browser_check()
    print('ALL PASS login reopen')
