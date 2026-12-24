"""V423: 정보 고치기 folds when another cable / facility is opened.

- Open 「✎ 케이블 정보 고치기」 on cable K1, then open cable K2: form closed.
- Same for a facility (시설 정보 고치기) -> another facility / a cable.
- Re-rendering the same cable (renderSide) keeps it open."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class InfoFoldTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('A',0,0);self.nb=b.add_node('B',300,0);self.nc=b.add_node('C',600,0)
        self.k1=b.add_cable(self.na,self.nb,'K1','12C','기설');put(b,self.k1,1,'S1')
        self.k2=b.add_cable(self.nb,self.nc,'K2','12C','기설');put(b,self.k2,1,'S1')
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function infoFoldOnSwitch','infoFoldOnSwitch();','var infoKey'):self.assertIn(name,page)
        print('PASS page has the fold-on-switch code')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K1__',json.dumps(self.k1)).replace('__K2__',json.dumps(self.k2))
                .replace('__NA__',json.dumps(self.na)).replace('__NB__',json.dumps(self.nb)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: info form folds on switching cable / facility, stays on re-render')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('before');renderAll()});
  const open=async()=>{await pg.click('#infoBtn');check(await pg.$('#infoBox [data-save]'),'form opens')};
  await pg.evaluate(k=>select('cable',k),__K1__);await open();
  await pg.evaluate(()=>renderSide());check(await pg.$('#infoBox'),'same cable re-render keeps form open');
  await pg.evaluate(k=>select('cable',k),__K1__);check(await pg.$('#infoBox'),'clicking same cable keeps form open');
  await pg.evaluate(k=>select('cable',k),__K2__);check(await pg.$('#infoBox')===null,'other cable: form folded');
  await open();const v=await pg.inputValue('#infoBox [data-k="cable_id"]');check(v==='K2','K2 in form: '+v);
  await pg.evaluate(n=>select('node',n),__NA__);check(await pg.$('#infoBox')===null,'cable -> facility: folded');
  await open();
  await pg.evaluate(n=>select('node',n),__NB__);check(await pg.$('#infoBox')===null,'other facility: folded');
  await open();
  await pg.evaluate(k=>select('cable',k),__K1__);check(await pg.$('#infoBox')===null,'facility -> cable: folded');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::info fold check failed');raise SystemExit(1)
