"""V408 (user 2026-12-24, 「더 하면 좋은 것」 1·2번): 미완료 코어가 멈춘 함체를 찾는다 (현황과 같은 미완료 규칙).
1) 코어를 눌러 보라색 경로가 나오면 멈춘 함체에 빨간 점이 깜빡인다.
2) 현황 미완료 목록 「멈춘 함체별」 버튼 = 함체별로 묶기, 묶음 머리를 누르면 그 함체로 가서 빨간 점.
끝단(케이블 1개) 함체·임시(끝 미정) 함체·완료 코어는 멈춘 곳이 아니다. Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

wf=code['App'].__init__.__globals__['workflow']


class StopPoints(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);self.nc=b.add_node('C',800,0)
        self.nd=b.add_node('D',1200,0);self.nt=b.add_node('임시 T',400,400)
        b.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True,'tempName':'T'}),self.nt));b.conn.commit()
        self.k=b.add_cable(self.na,self.nb,'K','12C','철거');self.r=b.add_cable(self.nb,self.nc,'R','12C','기설')
        self.q=b.add_cable(self.nc,self.nd,'Q','12C','기설');self.t=b.add_cable(self.nb,self.nt,'T','12C','기설')
        # V487: K is 철거 so P-1/P-2 are work cores (the status list shows work cores only)
        # P-1: joined at B, same ID on R and Q not joined at C -> stops at C
        for c in (self.k,self.r,self.q):put(b,c,1,'P-1')
        b.connect(self.nb,(self.k,1),(self.r,1))
        # P-2: only on K, not joined at B (B has 3 cables) -> stops at B
        put(b,self.k,2,'P-2')
        # P-3: goes to the 임시 T (끝 미정) -> 끝단, complete, no stop
        put(b,self.k,3,'P-3');put(b,self.t,3,'P-3');b.connect(self.nb,(self.k,3),(self.t,3))
        # P-4: MDF -> B -> C -> D joined all the way -> complete
        for c in (self.k,self.r,self.q):put(b,c,4,'P-4')
        b.connect(self.nb,(self.k,4),(self.r,4));b.connect(self.nc,(self.r,4),(self.q,4))
        b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def stops(self):
        D=wf.work_view_data(self.before,None)
        return D,D['stops']['before']

    def test_stop_nodes(self):
        D,st=self.stops()
        self.assertEqual(st.get('p-1'),[self.nc],st)
        self.assertEqual(st.get('p-2'),[self.nb],st)
        self.assertNotIn('p-3',st,st);self.assertNotIn('p-4',st,st)
        # same rule as the cable table: every core with a stop is 미완료 there
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertTrue(rows[(self.k,2)]['ks']);self.assertTrue(rows[(self.r,1)]['ks'])
        self.assertFalse(rows[(self.k,3)]['ks']);self.assertFalse(rows[(self.k,4)]['ks'])
        self.assertEqual(D['stops']['after'],st)
        print('PASS unfinished cores stop at the real enclosure; end and temp enclosures are not stops')

    def test_joined_later_clears(self):
        self.before.connect(self.nc,(self.r,1),(self.q,1));self.before.conn.commit()
        _,st=self.stops()
        self.assertNotIn('p-1',st,st)
        print('PASS joining the core removes its stop point')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        value=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(str(self.k))).replace('__NB__',json.dumps(str(self.nb))).replace('__NC__',json.dumps(str(self.nc))).replace('__V__',json.dumps(value,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: red blinking dot at the stop, unfinished list grouped by stop enclosure')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const V=__V__;
  await pg.route('**/api/**',r=>{const u=r.request().url();
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(u.includes('trace')?{ok:true,value:V}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,NB=__NB__,NC=__NC__;
  await pg.evaluate(()=>{try{localStorage.removeItem('workKpiByNode')}catch(e){}kpiByNode=false;setView('before')});
  let st=await pg.evaluate(()=>document.querySelectorAll('#world .stop-dot').length);
  check(st===0,'no dot before a core is picked: '+st);
  // 1) core row click -> purple path + red dot at C
  await pg.evaluate(K=>select('cable',K),K);
  await pg.click('#side tr[data-row="1"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0&&rowTrace&&!rowTrace.busy,null,{timeout:5000});
  st=await pg.evaluate(()=>[...document.querySelectorAll('#world .stop-dot')].map(g=>g.dataset.node));
  check(st.length===1&&st[0]===NC,'dot at the stop enclosure: '+JSON.stringify(st)+' '+errors.join('|'));
  const anim=await pg.evaluate(()=>getComputedStyle(document.querySelector('#world .stop-dot .sd-core')).animationName);
  check(anim==='stopBlink','dot blinks: '+anim);
  await pg.evaluate(()=>{document.activeElement&&document.activeElement.blur()});
  await pg.evaluate(()=>escStep());
  st=await pg.evaluate(()=>document.querySelectorAll('#world .stop-dot').length);
  check(st===0,'Esc clears the dot with the path: '+st);
  // 2) 현황 미완료 grouped by stop enclosure
  await pg.evaluate(()=>{select(null,null);kpiSel='d:undone';kpiPick=null;renderDash()});
  st=await pg.evaluate(()=>({btn:!!document.getElementById('klByNode'),grp:document.querySelectorAll('#dash .kl-grp').length,n:kpiItems.length}));
  check(st.btn&&st.grp===0&&st.n>=2,'button shown, not grouped yet: '+JSON.stringify(st));
  await pg.click('#klByNode');
  st=await pg.evaluate(()=>({grp:[...document.querySelectorAll('#dash .kl-grp')].map(g=>g.dataset.stopn||'none'),ids:kpiItems.map(i=>i.id),saved:localStorage.getItem('workKpiByNode')}));
  check(st.grp.includes(NB)&&st.grp.includes(NC)&&st.saved==='1','grouped by B and C: '+JSON.stringify(st));
  const iB=st.ids.indexOf('P-2'),iC=st.ids.indexOf('P-1');
  check(iB>=0&&iC>=0&&iB<iC,'B group before C group: '+JSON.stringify(st));
  await pg.click(`#dash .kl-grp[data-stopn="${NB}"]`);
  if(process.env.STOP_SHOT){await pg.waitForTimeout(300);await pg.screenshot({path:process.env.STOP_SHOT})}
  st=await pg.evaluate(()=>[...document.querySelectorAll('#world .stop-dot')].map(g=>g.dataset.node));
  check(st.includes(NB),'group head click blinks that enclosure: '+JSON.stringify(st));
  await pg.click('#klByNode');
  st=await pg.evaluate(()=>document.querySelectorAll('#dash .kl-grp').length);
  check(st===0,'second click = back to normal list: '+st);
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
