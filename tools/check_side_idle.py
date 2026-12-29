"""V606 (user 2026-12-30: 「기본으로 계속 떠있는 이 화면 접을 수 있게」 「이 안에 있는 걸 하나도 안 써」).

- 아무것도 안 골랐을 때 오른쪽 칸(작업도면 요약·할 일·입력·코어 찾기·더보기)은 평소에 접혀 있다 (body.side-idle).
- 케이블·함체를 누르면 그 창이 열리고, 선택을 풀면 다시 접힌다.
- 기능이 탭을 열면(불일치 정리·작업집계·코어 추적 등, 같은 탭 두 번째도) 열린다.
- 「◀ 펴기」·\\ 키·☰ 더보기 「오른쪽 칸 열기」로 언제든 연다. 저장된 「접기」(side_off) 설정은 건드리지 않는다.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp
import check_auto_fix_move as fm


class SideIdleMarks(unittest.TestCase):
    def test_page_marks(self):
        with tempfile.TemporaryDirectory() as d:
            b=code['Store'](Path(d)/'b.sqlite3');app=FakeApp(b,'before',Path(d))
            page=app.work_view_text(live='T');b.close()
        for mark in ('function sideIdleUpdate','body.side-idle .side','id="sidePeekBtn"','function sideShow','sideIdleUpdate()'):
            self.assertIn(mark,page)
        print('PASS page: side panel idle fold marks')


class SideIdleBrowser(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_browser_idle(self):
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
        print('PASS browser: side hidden when nothing picked, opens for cable/node/features, closes again')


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
  const vis=()=>pg.isVisible('#side');
  check(!(await vis()),'nothing picked: side folded');
  check((await pg.textContent('#sideFold')).includes('펴기'),'button says 펴기');
  const w0=await pg.evaluate(()=>document.getElementById('map').getBoundingClientRect().width);
  check(w0>1300,'map uses full width '+w0);
  const K=await pg.evaluate(()=>Object.keys(C)[0]);
  await pg.evaluate(k=>select('cable',k),K);await pg.waitForTimeout(200);
  check(await vis(),'cable picked: side open');
  check((await pg.textContent('#sideFold')).includes('접기'),'button says 접기');
  await pg.evaluate(()=>{sel={kind:null,id:null};draw();renderSide()});await pg.waitForTimeout(200);
  check(!(await vis()),'deselect: folded again');
  const NK=await pg.evaluate(()=>Object.keys(N)[0]);
  await pg.evaluate(k=>select('node',k),NK);await pg.waitForTimeout(200);check(await vis(),'node picked: side open');
  await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');await pg.waitForTimeout(200);
  await pg.evaluate(()=>{if(sel.kind){sel={kind:null,id:null};renderSide()}});await pg.waitForTimeout(100);
  check(!(await vis()),'node deselect: folded');
  // a feature opening a tab shows it, also the same tab a second time
  await pg.evaluate(()=>{sel={kind:null,id:null};sideTab='tally';sidePeek=true;renderSide()});await pg.waitForTimeout(150);
  check(await vis(),'feature tab shown');
  await pg.evaluate(k=>select('cable',k),K);await pg.evaluate(()=>{sel={kind:null,id:null};renderSide()});await pg.waitForTimeout(150);
  check(!(await vis()),'after cable+deselect folded');
  await pg.evaluate(()=>{sel={kind:null,id:null};sideTab='tally';sidePeek=true;renderSide()});await pg.waitForTimeout(150);
  check(await vis(),'same feature tab second time shown');
  await pg.evaluate(()=>{sel={kind:null,id:null};renderSide()});await pg.waitForTimeout(100);
  check(await vis(),'feature tab stays while nothing else happens');
  // 접기 while peeking home -> idle again (not saved), 펴기 / \ / menu open it
  await pg.click('#sideFold');await pg.waitForTimeout(150);check(!(await vis()),'접기 folds');
  check(!sent.length,'idle fold does not save side_off: '+sent.join('|'));
  await pg.click('#sideFold');await pg.waitForTimeout(150);check(await vis(),'펴기 opens');
  await pg.keyboard.press('Backslash');await pg.waitForTimeout(150);check(!(await vis()),'\\\\ folds');
  await pg.keyboard.press('Backslash');await pg.waitForTimeout(150);check(await vis(),'\\\\ opens');
  await pg.keyboard.press('Backslash');await pg.waitForTimeout(150);
  await pg.evaluate(()=>document.getElementById('sidePeekBtn').click());await pg.waitForTimeout(150);check(await vis(),'menu 오른쪽 칸 열기 opens');
  check(!errors.length,'page errors: '+errors.join(' | '));
  if(process.env.SIDEIDLE_SHOT){await pg.evaluate(()=>{sel={kind:null,id:null};sidePeek=false;sideRest();renderSide()});await pg.waitForTimeout(200);await pg.screenshot({path:process.env.SIDEIDLE_SHOT});}
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
