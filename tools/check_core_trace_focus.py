"""V323 (user 2026-12-17): 코어 경로가 보이는 중에 케이블을 누르면 케이블 정보만 (코어 경로·상자 없어짐),
코어 경로가 보일 때도 케이블 클릭처럼 경로 케이블만 진하게, 나머지 케이블은 흐리게 (route-off).
Prints stay ASCII (Windows console)."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CoreTraceFocus(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',400,0);nc=b.add_node('C',800,0)
        self.k=b.add_cable(na,nb,'K','12C','기설');self.r=b.add_cable(nb,nc,'R','12C','기설')
        put(b,self.k,1,'P-1');put(b,self.r,1,'Q-1')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        import json
        value=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',repr(str(self.k))).replace('__R__',repr(str(self.r))).replace('__V__',json.dumps(value,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core path fades other cables; clicking another cable shows only that cable')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,R=__R__;
  const V=__V__;
  await pg.evaluate(([K,V])=>{setView('before');select('cable',K);rowTrace={cable:K,n:1,id:'P-1',view:'before',basisView:'before',value:V};traceResult=V;traceSet=new Set(V.cables);draw();renderSide()},[K,V]);
  const cls=async id=>pg.$eval(`#world g.cable[data-id="${id}"]`,e=>e.getAttribute('class'));
  check(!(await cls(K)).includes('route-off'),'path cable stays strong: '+(await cls(K))+' '+errors.join('|'));
  check((await cls(R)).includes('route-off'),'other cable fades: '+(await cls(R)));
  check(await pg.$('#rowTraceSlot .ed-note, #rowTraceSlot *'),'core path box shown in cable panel');
  await pg.evaluate(R=>select('cable',R),R);
  const st=await pg.evaluate(()=>({rt:rowTrace,ts:traceSet.size,tr:traceResult}));
  check(!st.rt&&!st.ts&&!st.tr,'another cable clears the core path: '+JSON.stringify(st));
  check(!(await pg.$('#rowTraceSlot *')),'no core path box for the other cable');
  check(!(await cls(K)).includes('route-off')&&!(await cls(R)).includes('route-off'),'no fading without a path');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
