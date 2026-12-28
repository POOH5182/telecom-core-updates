"""V554 (user 2026-12-28): 케이블을 눌렀을 때 빈 코어 숨김 기능을 없앤다.

V501 hid empty numbers in the cable core table behind 「빈 코어 N개 숨김 · 모두 보기」.
Now the table always lists every number (1..size) in all three views, the toggle is
gone, an old saved 'workview.cabEmpty' setting is ignored (and removed), a 288C table
still opens quickly, and clicking a core still keeps/scrolls to its row."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CableAllCoresTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0)
        self.k=b.add_cable(self.na,self.nb,'K','72C','기설')
        put(b,self.k,6,'666')
        self.big=b.add_cable(self.na,self.nb,'BIG','288C','기설')
        for n in (1,150,288):put(b,self.big,n,'B%d'%n)
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for gone in ('id="cabEmpty"','cabShowEmpty','cabRowsShown','empty-tgl','모두 보기</button>'):
            self.assertNotIn(gone,page)
        self.assertIn("localStorage.removeItem('workview.cabEmpty')",page)
        print('PASS empty-core hiding removed from the page')

    def test_browser_all_rows(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        probe=subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True)
        if probe.returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__BIG__',json.dumps(self.big)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=180,encoding='utf-8')
            if os.environ.get('ALL_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['ALL_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: every core number listed, 288C opens fast, click keeps row')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:800}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.addInitScript(()=>{try{localStorage.setItem('workview.cabEmpty','0')}catch(e){}});
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,BIG=__BIG__;
  for(const v of ['before','during','after']){
    const n=await pg.evaluate(([v,k])=>{setView(v);select('cable',k);return document.querySelectorAll('#side .table-wrap tbody tr[data-row]').length},[v,K]);
    check(n===72,'all 72 rows in '+v+': '+n);
    check(!(await pg.$('#cabEmpty'))&&!(await pg.$('#side .empty-tgl')),'no hide toggle in '+v);
  }
  check(await pg.evaluate(()=>localStorage.getItem('workview.cabEmpty'))===null,'old saved setting removed');
  await pg.evaluate(k=>{setView('before');select('cable',k)},K);
  const ms=await pg.evaluate(k=>{const t=performance.now();select('cable',k);return performance.now()-t},BIG);
  const nb=await pg.evaluate("document.querySelectorAll('#side .table-wrap tbody tr[data-row]').length");
  check(nb===288,'288C lists 288 rows: '+nb);
  check(ms<1500,'288C opens quickly: '+Math.round(ms)+'ms');
  await pg.evaluate("document.querySelector('#side tr[data-row=\"150\"]').scrollIntoView({block:'center'})");
  await pg.click('#side tr[data-row="150"]');await pg.waitForTimeout(400);
  const vis=await pg.evaluate(()=>{const r=document.querySelector('#side tr.editing[data-row="150"]');if(!r)return 'no row';const b=r.getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight?'ok':'off '+b.top});
  check(vis==='ok','clicked core row stays in view: '+vis);
  await pg.screenshot({path:path.join(dir,'shot.png')});
  check(errors.length===0,'page errors: '+errors.join(' | '));
  console.log('time288 '+Math.round(ms));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
