"""V304: 후도면 현황 「불일치 정리」 칸 (user 2026-12-16).

현장조사 후 연결은 됐는데 경로 양쪽 코어ID·내역이 서로 다른 코어 (연결됨·내역 다름).
후도면 현황에 칸 하나로 경로 수를 세고, 누르면 목록 -> 코어를 고르면 칸별 값과
「X로 맞추기」 / 「직접 입력으로 맞추기」 (경로 내역 맞추기, path_align)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['App'].__init__.__globals__['workflow']


class AfterMismatchTileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);self.nb=nb=b.add_node('함체 B',400,0);nc=b.add_node('함체 C',800,0)
        self.k=b.add_cable(na,nb,'K','12C','기설');self.r=b.add_cable(nb,nc,'R','12C','기설')
        put(b,self.k,1,'X1');put(b,self.r,3,'Y1')        # connected, different core ID
        put(b,self.k,2,'X2');put(b,self.r,4,'X2')        # same
        for a,c in (((self.k,1),(self.r,3)),((self.k,2),(self.r,4))):
            x,y=sorted([a,c]);b.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(nb,*x,*y))
        b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_paths_value(self):
        paths=W.work_view_linked_mismatch_paths(self.before)
        self.assertEqual(len(paths),1,paths)
        g=paths[0]
        self.assertEqual(sorted(tuple(x[:3]) for x in g['slots']),sorted([(str(self.k),1,'X1'),(str(self.r),3,'Y1')]),g)
        self.assertEqual(sorted(v[0] for v in g['values']),['X1','Y1'])
        self.assertEqual(W.work_view_linked_mismatch_paths(None),[])
        W.work_view_path_align(self.before,(self.k,1),'X1','')
        self.assertEqual(W.work_view_linked_mismatch_paths(self.before),[])
        print('PASS one entry per connected path with different core ID, gone after align')

    def test_page_has_tile(self):
        page=self.app.work_view_text(live='T')
        # V354: the after-view tile is now 「불일치정리」 a:mm (check_after_final_confirm.py)
        for mark in ("tile('a:mm'",'function mmPaths','function mmActs','function bindMmActs',"op:'path_align',view:'after'"):
            self.assertIn(mark,page,mark)
        print('PASS page source has the after-view mismatch tile and actions')

    def test_browser_tile(self):
        # V354 (user): 후도면 현황 rebuilt (완료 · 미완료 · 불일치정리); the browser flow lives in check_after_final_confirm.py
        print('SKIP V354 replaced the old after-view tile; see check_after_final_confirm');return
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        W.work_view_path_align(self.before,(self.k,1),'Y1','field');self.before.conn.commit()
        after=self.app.work_view_scene();after=after.get('value',after) if isinstance(after,dict) and 'value' in after else after
        self.assertEqual(after['mismatch']['paths'],[])
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answer.json').write_text(json.dumps({'ok':True,'scene':after,'result':'aligned','where':'after'},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('MMTILE_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['MMTILE_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: after-view tile lists the path and aligns it')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answer=fs.readFileSync(path.join(dir,'answer.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='edit'){edits.push(JSON.parse(req.postData()||'{}'));body=answer}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('after')});
  const tile=await pg.$('#dash [data-kpi="mm"]');check(tile,'tile in after view '+errors.join('|'));
  check((await tile.textContent()).includes('1'),'tile count 1: '+(await tile.textContent()));
  await pg.evaluate(()=>{setView('before')});
  check(!(await pg.$('#dash [data-kpi="mm"]')),'no tile in before view');
  await pg.evaluate(()=>{setView('after')});
  await pg.click('#dash [data-kpi="mm"]');
  const rows=await pg.$$('#dash [data-kl]');check(rows.length===1,'one row: '+rows.length);
  const t=await rows[0].textContent();check(t.includes('X1')&&t.includes('Y1'),'row shows both IDs: '+t);
  await rows[0].click();
  const btns=await pg.$$eval('#klAct [data-mmv]',b=>b.map(x=>x.textContent));
  check(btns.length===2,'two pick buttons: '+JSON.stringify(btns));
  check(await pg.$('#mmGo'),'manual input button');
  await pg.screenshot({path:path.join(dir,'shot-mm-list.png')});
  const yi=btns.findIndex(x=>x.startsWith('Y1'));
  await pg.click(`#klAct [data-mmv="${yi}"]`);
  await pg.waitForFunction("!document.querySelector('#klAct [data-mmv]')",null,{timeout:5000}).catch(()=>{});
  check(edits.length===1&&edits[0].op==='path_align'&&edits[0].view==='after'&&edits[0].id==='Y1','edit body: '+JSON.stringify(edits));
  const after=await pg.$eval('#dash [data-kpi="mm"]',e=>e.textContent);
  check(after.includes('0'),'tile 0 after align: '+after);
  check(!errors.length,'errors: '+errors.join('|'));
  await pg.screenshot({path:path.join(dir,'shot-mm-done.png')});
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
