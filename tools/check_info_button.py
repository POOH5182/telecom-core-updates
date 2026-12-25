"""V256: 시설·케이블 정보 고치기 = 오른쪽 위 버튼 (HTML 작업도면).

- The side panel header of a cable / facility has 「✎ ... 정보 고치기」 at the
  right; the form is hidden until it is pressed, 닫기 hides it again.
- Saving from the opened form still works (cable_info)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class InfoButtonTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('A',0,0);self.nb=b.add_node('B',300,0)
        self.k=b.add_cable(self.na,self.nb,'K1','12C','기설');put(b,self.k,1,'S1')
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()

    def test_page_and_save(self):
        page=self.app.work_view_text(live='T')
        for name in ('function infoBtn','infoBtn','data-infoclose','정보 고치기'):self.assertIn(name,page)
        self.app.work_view_edit({'op':'cable_info','view':'before','cable':self.k,'status':'기설','spec':'12C','cable_id':'K1-NEW','lot':''})
        self.assertEqual(self.b.cable(self.k)['cable_id'],'K1-NEW')
        print('PASS page has the info button; cable_info save still works')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__N__',json.dumps(self.na)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: button at top right opens / closes the info form (cable and facility)')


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
  await pg.evaluate(k=>select('cable',k),__K__);
  check(await pg.$('#infoBox')===null,'form hidden at first');
  const btn=await pg.$('.side-h .title-row #infoBtn');check(btn,'button in the header');
  const bb=await btn.boundingBox(),hb=await (await pg.$('.side-h')).boundingBox();
  check(bb.x+bb.width>hb.x+hb.width-60,'button at the right: '+JSON.stringify([bb,hb]));
  check((await btn.innerText()).trim()==='⚙','cable info button = gear only (V460)');
  await btn.click();check(await pg.$('#infoBox [data-save]'),'form opens');
  const v=await pg.inputValue('#infoBox [data-k="cable_id"]');check(v==='K1','cable id in form: '+v);
  /* V319 (user): 케이블 정보 고치기 누르면 제일 위 (코어 표보다 위) */
  const top=await pg.evaluate(()=>{const f=document.getElementById('infoBox'),t=document.querySelector('#side .table-wrap');return !!(f&&t&&(f.compareDocumentPosition(t)&Node.DOCUMENT_POSITION_FOLLOWING))});
  check(top,'cable info form above the core table');
  if(process.env.INFO_SHOT)await pg.screenshot({path:process.env.INFO_SHOT});
  await pg.click('[data-infoclose]');check(await pg.$('#infoBox')===null,'closed');
  await pg.evaluate(n=>select('node',n),__N__);
  await pg.click('#infoBtn');check(await pg.$('#infoBox [data-k="name"]'),'facility form opens');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::info button check failed');raise SystemExit(1)
