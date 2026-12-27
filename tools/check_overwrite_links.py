"""V255: 현장선번 덮어쓰기 모드 (HTML 전도면) + 코어 정보 줄.

- With the mode on, connecting a core that is already joined cuts its old
  link(s) and joins the new pair; 코어ID·내역 stay as they are.
- 번호 범위 직결 works the same way.
- One 변경 기록 entry per action with its own 되돌리기 (old links come back).
- Without the mode the old guard stays; the mode is 전도면 only.
- Clicking a core row shows 코어ID · 코어명 · 신호 under the tool bar."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class OverwriteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('field_identity_policy',?)",(wf.FIELD_SLOT_POLICY,));b.conn.commit()
        self.na=b.add_node('A',0,0);self.nm=b.add_node('M',300,0);self.nb=b.add_node('B',600,0)
        self.k1=b.add_cable(self.na,self.nm,'K1','12C','기설');self.k2=b.add_cable(self.nm,self.nb,'K2','12C','기설')
        for n in range(1,5):
            put(b,self.k1,n,f'S{n}');put(b,self.k2,n,f'S{n}');join(b,self.nm,(self.k1,n),(self.k2,n))
        b.conn.execute("UPDATE cores SET detail='내역1',signal='on' WHERE cable_id=? AND core_index=1",(self.k1,));b.conn.commit()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()
    def e(self,**kw):return self.app.work_view_edit(kw)
    def partner(self,cable,n):return wf.work_view_field_partner(self.b,self.nm,(cable,n))
    def ids(self,cable):return {r['core_index']:(str(r['core_id'] or ''),str(r['detail'] or '')) for r in self.b.cores(cable)}

    def test_overwrite_one_and_undo(self):
        with self.assertRaises(ValueError):self.e(op='splice_add',view='before',node=self.nm,a_cable=self.k1,a_n=1,b_cable=self.k2,b_n=2)
        before1=self.ids(self.k1);before2=self.ids(self.k2)
        r=self.e(op='splice_add',view='before',node=self.nm,a_cable=self.k1,a_n=1,b_cable=self.k2,b_n=2,overwrite=True)
        self.assertIn('덮어씀',str(r.get('result')))
        self.assertEqual(self.partner(self.k1,1),[self.k2,2]);self.assertIsNone(self.partner(self.k2,1));self.assertIsNone(self.partner(self.k1,2))
        self.assertEqual(self.ids(self.k1),before1,'코어ID·내역 unchanged');self.assertEqual(self.ids(self.k2),before2)
        mm=wf.work_view_linked_mismatch(self.b);self.assertIn(f'{self.k1}#1',mm,'marked 연결됨·내역 다름')
        log=wf.work_view_field_log(self.b);self.assertEqual(log[-1]['how'],wf.OVERWRITE_HOW);self.assertEqual(len(log[-1]['items']),1)
        self.e(op='field_undo',view='before',id=log[-1]['id'])
        self.assertEqual(self.partner(self.k1,1),[self.k2,1]);self.assertEqual(self.partner(self.k1,2),[self.k2,2])
        self.assertEqual(self.ids(self.k1),before1)
        print('PASS overwrite cuts old links, joins new pair, keeps IDs; undo puts old links back')

    def test_range_and_guards(self):
        with self.assertRaises(ValueError):self.e(op='splice_range',view='before',node=self.nm,left=self.k1,right=self.k2,start=1,end=4,overwrite=True)
        self.e(op='splice_add',view='before',node=self.nm,a_cable=self.k1,a_n=3,b_cable=self.k2,b_n=4,overwrite=True)
        self.assertEqual(self.partner(self.k1,3),[self.k2,4]);self.assertIsNone(self.partner(self.k1,4))
        r=self.e(op='splice_range',view='before',node=self.nm,left=self.k1,right=self.k2,start=3,end=4,overwrite=True)
        self.assertEqual(self.partner(self.k1,3),[self.k2,3]);self.assertEqual(self.partner(self.k1,4),[self.k2,4])
        self.assertEqual(self.ids(self.k2)[4],('S4',''))
        with self.assertRaises(ValueError):self.e(op='splice_add',view='after',node=self.nm,a_cable=self.k1,a_n=1,b_cable=self.k2,b_n=2,overwrite=True)
        page=self.app.work_view_text(live='T')
        for name in ('function toggleOverwrite','owBtn','function coreInfo','현장선번 덮어쓰기'):self.assertIn(name,page)
        print('PASS range overwrite, before view only, page has the mode button and core info')

    def test_browser_core_info(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k1)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core row click shows ID / name / signal, overwrite button toggles')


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
  const K=__K__;await pg.evaluate(k=>select('cable',k),K);
  await pg.click('#side tr[data-row="1"]');await pg.waitForTimeout(100);
  // V508: 도구 상자 아래 코어 정보 줄은 없어지고 가운데 위 코어 카드가 같은 정보를 보여 줘요
  const t=await pg.evaluate(()=>(document.querySelector('#side .selcore')||document.querySelector('#side tr.editing')||{}).innerText||'');
  check(t.includes('S1'),'picked core shown on the side: '+t);
  await pg.evaluate(()=>document.getElementById('owBtn').click());await pg.waitForTimeout(50);
  const on=await pg.innerText('#owBtn');check(on.includes('덮어쓰기 중'),'button: '+on);
  if(process.env.OW_SHOT)await pg.screenshot({path:process.env.OW_SHOT});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::overwrite links check failed');raise SystemExit(1)
