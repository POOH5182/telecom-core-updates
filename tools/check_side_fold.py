"""V404 (user: 오른쪽에 나온 이 부분 안으로 넣을 수도 있게).

- 오른쪽 칸(작업도면 요약·탭·내용) 「▶ 접기」 버튼 / \\ 키 -> 접힘, 「◀ 펴기」로 다시 폄.
- 접어도 칸 안에 쓰던 글(저장 안 한 입력)은 그대로 남는다 (숨기기만 함).
- 도면 확대 % 는 그대로, 도면 칸이 넓어진다.
- 설정 저장: prefs side_off (+ 브라우저 workSideOff).
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp
import check_auto_fix_move as fm


class SideFoldTests(unittest.TestCase):
    def test_page_marks(self):
        with tempfile.TemporaryDirectory() as d:
            b=code['Store'](Path(d)/'b.sqlite3');app=FakeApp(b,'before',Path(d))
            page=app.work_view_text(live='T');b.close()
        for mark in ('id="sideFold"','function setSideOff','function toggleSide','body.side-off .side','savePrefs({side_off:',"'side_off' in prefs","e.code==='Backslash'"):
            self.assertIn(mark,page)
        print('PASS page: side panel fold button, key, saved setting')

    def test_prefs_saved(self):
        App=code['App']
        with tempfile.TemporaryDirectory() as d:
            class A:pass
            a=A();g=App.work_view_prefs.__globals__;old=g.get('_CLOUD_ROOT_HOME');g['_CLOUD_ROOT_HOME']=d
            try:
                self.assertEqual(App.work_view_prefs(a,{'set':{'side_off':1}})['value']['side_off'],1)
                self.assertEqual(App.work_view_prefs(a,{})['value']['side_off'],1,'kept after restart')
                self.assertEqual(App.work_view_prefs(a,{'set':{'side_off':0}})['value']['side_off'],0)
                self.assertEqual(App.work_view_prefs(a,{'set':{'side_off':'x'}})['value']['side_off'],0)
            finally:g['_CLOUD_ROOT_HOME']=old
        print('PASS prefs: side_off saved')


class SideFoldBrowser(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_browser_fold(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: fold hides panel, map wider, same zoom, typed text kept, unfold restores')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];const sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData()||'';if(b.includes('side_off'))sent.push(b);r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  await pg.evaluate(()=>{sideTab='trace';renderSide()});await pg.waitForTimeout(100);
  check(await pg.isVisible('#trId'),'trace input visible');await pg.fill('#trId','TYPED-123');
  const w0=await pg.evaluate(()=>document.getElementById('map').getBoundingClientRect().width);
  const p0=await pg.evaluate(()=>document.getElementById('pct').textContent);
  check(await pg.isVisible('#side'),'side open');
  await pg.click('#sideFold');await pg.waitForTimeout(200);
  check(!(await pg.isVisible('#side')),'side hidden after fold');
  /* V606: 아무것도 안 고른 채 접으면 평소 접힘(side-idle)으로 돌아가고 설정은 안 바꿈 · 케이블을 고른 채 접어야 side_off 저장 */
  check(await pg.evaluate(()=>document.body.classList.contains('side-idle')),'nothing picked: idle fold');
  await pg.evaluate(()=>document.activeElement&&document.activeElement.blur());await pg.keyboard.press('Backslash');await pg.waitForTimeout(200);
  check(await pg.isVisible('#side'),'idle: \\\\ opens');check(await pg.inputValue('#trId')==='TYPED-123','idle fold keeps typed text');
  await pg.evaluate(()=>{const k=Object.keys(C)[0];select('cable',k)});await pg.waitForTimeout(200);
  check(await pg.isVisible('#side'),'cable picked: side open');
  await pg.click('#sideFold');await pg.waitForTimeout(200);
  check(!(await pg.isVisible('#side')),'side hidden after fold (cable)');
  const w1=await pg.evaluate(()=>document.getElementById('map').getBoundingClientRect().width);
  check(w1>w0+300,'map wider '+w0+' -> '+w1);
  check(await pg.evaluate(()=>document.getElementById('pct').textContent)===p0,'zoom % same');
  check((await pg.textContent('#sideFold')).includes('펴기'),'button says 펴기');
  check(sent.some(b=>b.includes('"side_off":1')),'saved: '+sent.join('|'));
  check(await pg.evaluate("localStorage.getItem('workSideOff')")==='1','saved in browser');
  await pg.evaluate(()=>document.activeElement&&document.activeElement.blur());await pg.keyboard.press('Backslash');await pg.waitForTimeout(200);
  check(await pg.isVisible('#side'),'\\ key opens again');
  await pg.evaluate(()=>{sel={kind:null,id:null};sideTab='trace';sidePeek=true;renderSide()});await pg.waitForTimeout(100);
  await pg.fill('#trId','TYPED-123');check(await pg.isVisible('#side'),'trace tab shown');
  check((await pg.textContent('#sideFold')).includes('접기'),'button says 접기');
  await pg.focus('#trId');await pg.keyboard.press('Backslash');
  check(await pg.isVisible('#side'),'\\ while typing does not fold');
  check(!errors.length,'page errors: '+errors.join(' | '));
  if(process.env.SIDEFOLD_SHOT){await pg.screenshot({path:process.env.SIDEFOLD_SHOT+'-펴짐.png'});
    await pg.evaluate(()=>setSideOff(true,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.SIDEFOLD_SHOT+'-접힘.png'})}
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
