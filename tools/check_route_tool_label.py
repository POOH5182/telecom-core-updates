"""V603 (user 2026-12-30): 「케이블 누르고 가만히 있는데 차수 적는 것 밑에 경고등 같은 게 계속 깜빡깜빡거려 없애줘」.

The orange 「경로 지정」 tag in the core edit box (후도면, under the 차수 row) sat outside the row grid and was drawn over the
button below it; it looked like a blinking warning light. Now the tag is gone, the 「🧭 경로 지정해서 배치」 button stays.
1. Page source: route tool has no orange 「경로 지정」 tag, button code still there.
2. Browser (when node + playwright exist): 후도면, cable clicked, core row edit box open -> .route-tool has no .ed-l,
   #rpStart visible, nothing in the edit box animates.
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class RouteToolLabel(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',400,0)
        self.k=b.add_cable(na,nb,'K','12C','기설')
        for i in (1,2):put(b,self.k,i,f'X{i}')
        b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page(self):
        page=self.app.work_view_text(live='T')
        self.assertNotIn('--c:#ea580c">경로 지정</span>',page)
        self.assertIn('id="rpStart">🧭 경로 지정해서 배치',page)
        print('PASS page: no orange route tag, route button kept')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: edit box route tool without tag, button visible, nothing blinking')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=String(__K__);
  await pg.evaluate(k=>{setView('after');select('cable',k);editN=1;renderCable(C[k])},K);await pg.waitForTimeout(300);
  const s=await pg.evaluate(()=>{const eb=document.querySelector('.editbox'),rt=eb&&eb.querySelector('.route-tool'),b=document.getElementById('rpStart');
    return {eb:!!eb,rt:!!rt,tag:rt?rt.querySelectorAll('.ed-l').length:-1,btn:!!(b&&b.offsetParent),
      anim:eb?eb.getAnimations({subtree:true}).length:-1}});
  check(s.eb&&s.rt,'edit box with route tool: '+JSON.stringify(s)+' '+errors.join('|'));
  check(s.tag===0,'no orange tag in route tool: '+JSON.stringify(s));
  check(s.btn,'route button visible: '+JSON.stringify(s));
  check(s.anim===0,'nothing animates in edit box: '+JSON.stringify(s));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
