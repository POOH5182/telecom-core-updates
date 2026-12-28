"""V526 (user 2026-12-27): 케이블 코어 표에서 코어ID가 3줄·4줄로 쪼개지지 않고 한 줄로 보인다.

Before: .cid had word-break:break-all, so in the narrow side panel a long 코어ID
(8 digits) and a long 코어내역 squeezed the 코어ID column to 3-4 digits per line.
Now the cable table's 코어ID header/cells (class cid1) are white-space:nowrap with
word-break:normal; tags/errors under the ID (.sub) still wrap."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

LONG='(OK)T_테스트국사1-2_0000Z001(1:8/4RN)~T_테스트함체1-2-3_가나다빌(1:4RN)~T_테스트함체1-2-3_가나다빌(1:4RN)'


class CoreIdOneLineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0)
        self.k=b.add_cable(self.na,self.nb,'K','36C','기설')
        for n in range(1,13):
            put(b,self.k,n,str(10000000+n*1234567))
            b.conn.execute('UPDATE cores SET detail=? WHERE cable_id=? AND core_index=?',(LONG,self.k,n))
        b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('th.cid1,td.cid1{white-space:nowrap;word-break:normal}','<th class="cid1">코어ID</th>','<td class="cid cid1">${pair}','<td class="cid cid1">${id?esc(id):(b&&r.fb?'):
            self.assertIn(mark,page)
        print('PASS core ID column marked one line')

    def test_browser_one_line(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        probe=subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True)
        if probe.returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('CID_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['CID_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core ID stays on one line in all views')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1100,height:760}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__;
  for(const v of ['before','during','after']){
    await pg.evaluate(([v,k])=>{setView(v);select('cable',k)},[v,K]);
    const info=await pg.evaluate(()=>{const out=[];document.querySelectorAll('#side tbody td.cid1').forEach(td=>{
      const rg=document.createRange();const t=[...td.childNodes].find(n=>n.nodeType===3&&n.textContent.trim());if(!t)return;
      rg.selectNodeContents(t);out.push(rg.getClientRects().length)});
      const th=document.querySelector('#side thead th.cid1');let thl=0;if(th){const rg=document.createRange();rg.selectNodeContents(th);thl=new Set([...rg.getClientRects()].map(r=>Math.round(r.top))).size}return {lines:out,th:thl}});
    check(info.lines.length>=1,'core ID cells found '+v);
    check(info.lines.every(n=>n===1),'core ID on one line '+v+': '+JSON.stringify(info.lines));
    check(info.th===1,'header one line '+v+': '+info.th);
  }
  await pg.evaluate(k=>{setView('after');select('cable',k)},K);
  await pg.screenshot({path:path.join(dir,'shot.png')});
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
