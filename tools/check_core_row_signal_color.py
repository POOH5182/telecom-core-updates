"""V405 (user 2026-12-24: 케이블에서 코어 볼 때 신호없음 코어는 회색 줄, 신호 있는 코어는 연한 파랑).

- HTML cable panel core table: signal OFF row -> class sg-off (gray), signal ON row -> sg-on
  (light blue). Other signals (신호확인필요 blank, 보류, 양단 안맞음 ...) get no row color.
- A chosen row (editing) keeps its own, stronger blue so it is not mistaken for an ON row.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CoreRowSignalColor(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',300,0)
        self.k=b.add_cable(na,nb,'K','12C','기설')
        for n in range(1,7):put(b,self.k,n,'X%d'%n)
        for n,s in ((1,'on'),(2,'off'),(4,'errcore'),(5,'on'),(6,'off')):
            r=b.core(self.k,n);b.update_core(self.k,n,[r['core_id'],r['detail'],r['status1'],r['status2'],s])
        self.app=FakeApp(b,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('tbody tr.sg-on td{','tbody tr.sg-off td{',"v==='on'?' sg-on':v==='off'?' sg-off'","${sgc(r,'d')}","${sgc(r,b?'b':'a')}"):
            self.assertIn(mark,page)
        css=page.index('tbody tr.sg-on td{')
        for later in ('tbody tr.hit td{','tbody tr.boxhit td{','tbody tr.bad td{','tbody tr.editing td{','tbody tr.rsel td{'):
            self.assertGreater(page.index(later),css,'selection colors must win over signal colors: '+later)
        print('PASS page: core rows colored by signal (ON light blue, OFF gray), selection wins')

    def test_browser_colors(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('SIGROW_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['SIGROW_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: ON rows light blue, OFF rows gray, others plain, chosen row different')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:800}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:{found:false}})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__;
  for(const v of ['before','during']){
    await pg.evaluate(([k,v])=>{setView(v);select('cable',k)},[K,v]);await pg.waitForTimeout(300);
    const cls=await pg.evaluate(()=>{const o={};document.querySelectorAll('#side tbody tr[data-row]').forEach(t=>o[t.dataset.row]=t.className);return o});
    const bg=await pg.evaluate(()=>{const o={};document.querySelectorAll('#side tbody tr[data-row]').forEach(t=>o[t.dataset.row]=getComputedStyle(t.querySelector('td.det')).backgroundColor);return o});
    check(/sg-on/.test(cls[1])&&/sg-on/.test(cls[5]),v+' ON rows sg-on: '+JSON.stringify(cls));
    check(/sg-off/.test(cls[2])&&/sg-off/.test(cls[6]),v+' OFF rows sg-off: '+JSON.stringify(cls));
    check(!/sg-/.test(cls[3])&&!/sg-/.test(cls[4]),v+' blank / hold rows plain: '+JSON.stringify(cls));
    check(bg[1]==='rgb(227, 242, 253)','ON light blue: '+bg[1]);
    check(bg[2]==='rgb(236, 238, 241)','OFF gray: '+bg[2]);
    check(bg[3]!==bg[1]&&bg[3]!==bg[2],'blank row no signal color: '+bg[3]);
  }
  await pg.evaluate(k=>{setView('before');select('cable',k)},K);await pg.waitForTimeout(200);
  await pg.click('tr[data-row="1"] td.det');await pg.waitForTimeout(400);
  const ed=await pg.evaluate(()=>{const t=document.querySelector('#side tbody tr.editing');return t?[t.dataset.row,getComputedStyle(t.querySelector('td.det')).backgroundColor]:null});
  check(ed&&ed[0]==='1','row 1 chosen: '+JSON.stringify(ed));
  check(ed[1]!=='rgb(227, 242, 253)','chosen row differs from ON blue: '+ed[1]);
  await pg.screenshot({path:path.join(dir,'shot.png')});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
