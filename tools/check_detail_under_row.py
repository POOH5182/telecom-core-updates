"""V563 (user 2026-12-28): 현황 목록에서 코어를 누르면 내역 상자(#klAct)가 목록 위가 아니라 누른 코어 바로 밑에 나와요.
코어1 / 코어2 / 코어3 에서 코어1을 누르면 코어1 / 내역 / 코어2 / 코어3. 다른 코어를 누르면 그 밑으로 옮겨가요.
Output is ASCII only (Windows console)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_field_survey import code
from check_work_views import FakeApp,put


class DetailUnderRow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',400,0)
        self.k=b.add_cable(na,nb,'K','12C','절단');put(b,self.k,1,'Q-1')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_source(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function klPlace','klPlace(i,true)','klPlace(kpiPick,false)','#klAct.kl-under'):
            self.assertIn(mark,page,mark)
        print('PASS page source moves the detail box under the picked row')

    def test_browser(self):
        node_bin=shutil.which('node')
        if not node_bin:print('SKIP node not installed');return
        if subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'cable.json').write_text(json.dumps(self.k),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('TIDY_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['TIDY_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:].encode('ascii','replace'))
        self.assertIn('ALLOK',r.stdout)
        print('PASS browser: detail box opens right under the clicked core and follows the next click')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const K=JSON.parse(fs.readFileSync(path.join(dir,'cable.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:950},deviceScaleFactor:2});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(K=>{select(null,null);setView('before');
    const mk=(id,bstate,bsig,o)=>Object.assign({id,cable:K,n:1,detail:'detail '+id,reasons:[],why:[],cables:[K],state:'undone',bstate,bsig,bsame:true,bslots:[],nkey:id.toLowerCase()},o||{});
    D.during.rows=[mk('C-1','done','ready'),mk('C-2','done','ready'),mk('C-3','done','ready'),mk('U-1','undone','half'),mk('U-2','undone','chk')];
    Object.assign(D.during,{btotal:5,bcomplete:3,bundone:2,bready:0,bhold:0,boffc:0});kpiSel='d:done';kpiPick=null;renderAll()},K);
  const order=()=>pg.$$eval('#dash .kpi-list .wc-list > *',a=>a.map(x=>x.id==='klAct'?'BOX':(x.querySelector('.t')||{}).textContent||x.className));
  let o=await order();check(!o.includes('BOX'),'no box inside the list before a click: '+JSON.stringify(o));
  await pg.click('#dash [data-kl="0"]');o=await order();
  check(JSON.stringify(o)===JSON.stringify(['C-1','BOX','C-2','C-3']),'box under first core: '+JSON.stringify(o));
  check((await pg.$eval('#klAct',e=>e.textContent.trim().length))>0,'box has the detail');
  await pg.screenshot({path:path.join(dir,'shot-under.png'),clip:{x:0,y:60,width:420,height:700}});
  await pg.click('#dash [data-kl="2"]');o=await order();
  check(JSON.stringify(o)===JSON.stringify(['C-1','C-2','C-3','BOX']),'box follows the next click: '+JSON.stringify(o));
  await pg.evaluate(()=>renderAll());o=await order();
  check(JSON.stringify(o)===JSON.stringify(['C-1','C-2','C-3','BOX']),'box stays under the pick after redraw: '+JSON.stringify(o));
  await pg.evaluate(()=>{kpiSel='d:undone';kpiPick=null;renderAll()});
  await pg.click('#dash [data-kl="1"]');
  const u=await pg.$$eval('#dash .kpi-list .wc-list > *',a=>{const i=a.findIndex(x=>x.id==='klAct');return i>0?a[i-1].dataset.kl:null});
  check(u==='1','undone list: box under the clicked core: '+u);
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(verbosity=1,exit=False).result
    if not r.wasSuccessful():print('::error::detail under row check failed');sys.exit(1)
