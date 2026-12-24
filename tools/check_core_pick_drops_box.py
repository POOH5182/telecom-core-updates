"""V406 (user 2026-12-24): 케이블 클릭 -> 빨간 글씨 연결상자 누름 -> 케이블 코어 목록에서 코어를 누르면
상자 강조(주황·자주 케이블 빛, 흐린 다른 상자)가 꺼지고 코어 경로만 도드라진다. 상자 번호의 노란 줄은 남는다. (검사: 빨간 「끊김」 상자)
Esc: 코어 경로 -> 케이블 경로(노란 줄도 지움). Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CorePickDropsBox(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);nc=b.add_node('C',800,0)
        self.k=b.add_cable(na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,nc,'R','12C','기설')
        put(b,self.k,1,'P-1');put(b,self.r,1,'P-1');put(b,self.k,2,'P-2')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        value=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        rv=self.app.work_view_route({'view':'before','cable':str(self.k)})
        self.assertTrue(rv.get('ok'),rv);rv=rv['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(str(self.k))).replace('__R__',json.dumps(str(self.r))).replace('__NB__',json.dumps(str(self.nb))).replace('__V__',json.dumps(value,ensure_ascii=False)).replace('__RV__',json.dumps(rv,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: clicking a core row drops the box highlight, yellow rows stay, Esc steps back')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const V=__V__,RV=__RV__;
  await pg.route('**/api/**',r=>{const u=r.request().url();
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(u.includes('trace')?{ok:true,value:V}:u.includes('route')?{ok:true,value:RV}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,R=__R__,NB=__NB__;
  await pg.evaluate(([K,RV])=>{setView('before');select('cable',K);showRoute(C[K])},[K,RV]);
  await pg.waitForFunction(K=>route&&route.cable===K,K,{timeout:5000});
  await pg.evaluate(([K,R,NB])=>pickBox(rbKey(NB,K,'끊김')),[K,R,NB]);
  let st=await pg.evaluate(()=>({p:routePick,hi:document.querySelectorAll('#world .rb-cable-hi').length,y:document.querySelectorAll('#side tr.boxhit').length}));
  check(st.p&&st.hi>0&&st.y===2,'box picked: '+JSON.stringify(st)+' '+errors.join('|'));
  await pg.click('#side tr[data-row="1"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0&&rowTrace&&!rowTrace.busy,null,{timeout:5000});
  st=await pg.evaluate(()=>({p:routePick,hi:document.querySelectorAll('#world .rb-cable-hi').length,dim:[...document.querySelectorAll('#world g.route-box')].filter(g=>(g.getAttribute('style')||'').includes('opacity:.3')).length,y:boxRows.size,ts:traceSet.size}));
  check(!st.p&&st.hi===0&&st.dim===0,'core click drops box highlight: '+JSON.stringify(st));
  check(st.y===2&&st.ts>0,'yellow rows stay and core path shown: '+JSON.stringify(st));
  await pg.click('#side tr[data-row="2"] td:first-child');
  st=await pg.evaluate(()=>({p:routePick,y:boxRows.size}));
  check(!st.p&&st.y===2,'next core keeps yellow rows: '+JSON.stringify(st));
  await pg.evaluate(()=>{document.activeElement&&document.activeElement.blur()});
  let r1=await pg.evaluate(()=>escStep());
  check(r1==='core','first Esc clears the core path: '+r1);
  r1=await pg.evaluate(()=>escStep());
  st=await pg.evaluate(()=>({r:!!route,y:boxRows.size}));
  check(r1==='route'&&!st.r&&st.y===0,'second Esc clears route and yellow rows: '+r1+' '+JSON.stringify(st));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
