"""V480 (user 2026-12-26): 후도면 현황에서 코어를 누르면 그 코어 경로가 도면에 보여야 한다.
A 후도면 slot whose 코어ID is still empty (new cable joined but not filled) broke the ID-only trace,
so the list click showed little or nothing. Now the 현황's own 후도면 path (apath) is drawn and merged
with the ID trace; purple numbers cover the empty slot too; the cable row opens. Prints stay ASCII."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp
from check_after_final_confirm import put,splice

W=code['App'].__init__.__globals__['workflow']


class AfterListPath(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        m=b.add_node('MDF',0,0);a=b.add_node('A',400,0);bn=b.add_node('B',800,0);e=b.add_node('E',1200,0)
        self.k=b.add_cable(m,a,'K','12C','기설');self.r=b.add_cable(a,bn,'R','12C','철거');self.t=b.add_cable(bn,e,'T','12C','기설')
        for n in (1,2):
            put(b,self.k,n,f'X{n}',f'd{n}');put(b,self.r,n,f'X{n}',f'd{n}');put(b,self.t,n,f'X{n}',f'd{n}')
            splice(b,a,(self.k,n),(self.r,n));splice(b,bn,(self.r,n),(self.t,n))
        b.conn.execute("UPDATE cores SET signal='on' WHERE core_index<=2");b.conn.commit();b.close()
        shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        f=code['Store'](self.folder/'after.sqlite3')
        f.conn.execute("DELETE FROM splices WHERE cable1_id=? OR cable2_id=?",(self.r,self.r))
        self.nw=nw=f.add_cable(a,bn,'N','12C','신설')
        put(f,nw,1,'X1','d1');splice(f,a,(self.k,1),(nw,1));splice(f,bn,(nw,1),(self.t,1))
        splice(f,a,(self.k,2),(nw,2));splice(f,bn,(nw,2),(self.t,2))   # X2: new cable slot joined, 코어ID still empty
        f.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");f.conn.commit();f.close()
        self.before=code['Store'](self.folder/'before.sqlite3')
        W.work_view_confirm_set(self.before,['X1','X2'],True);self.before.conn.commit()

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        app=FakeApp(self.before,'before',self.folder)
        rows={r['id']:r for r in app.work_view_scene()['afterst']['rows']}
        self.assertIn('X2',rows,rows.keys());ap=rows['X2'].get('apath') or []
        self.assertIn(f'{self.nw}#2',ap,ap)
        traces={i:app.work_view_trace({'view':'after','id':i}) for i in ('X1','X2')}
        self.assertNotIn(str(self.nw),traces['X2']['value']['cables'],'ID trace alone misses the empty slot (the bug)')
        page=app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');(d/'tr.json').write_text(json.dumps(traces,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NW__',json.dumps(str(self.nw))),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: after status core click draws the after path incl. empty-ID slot, numbers, double click = cable row + map move; trace failure still draws')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const T=JSON.parse(fs.readFileSync(path.join(dir,'tr.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
let failTrace=false;
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async r=>{const q=r.request(),name=q.url().split('/api/')[1].split('?')[0];let p={};try{p=JSON.parse(q.postData()||'{}')}catch(e){}
    let body={ok:true};if(name==='trace')body=failTrace?{ok:false,error:'x'}:(T[p.id]||{ok:false,error:'none'});
    await r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const NW=__NW__;
  await pg.evaluate(()=>{select(null,null);setView('after')});
  const tiles=await pg.$$eval('#dash [data-kpi]',e=>e.map(x=>x.dataset.kpi));
  let at=-1,tile=null;
  for(const k of tiles){await pg.evaluate(k=>{kpiSel=k;kpiPick=null;renderDash()},k);
    at=await pg.evaluate(()=>kpiItems.findIndex(it=>it.id==='X2'&&it.av));if(at>=0){tile=k;break}}
  check(at>=0,'X2 in an after status list: '+JSON.stringify(tiles)+' '+errors.join('|'));
  await pg.click(`#dash [data-kl="${at}"]`);
  await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  let st=await pg.evaluate(NW=>({ts:[...traceSet],nw:traceSet.has(NW),num:(traceResult&&traceResult.nums&&traceResult.nums[NW])||null,sel:sel.kind,edit:editN,kpiPick,flow:document.querySelectorAll('#world .trace-num').length}),NW);
  check(st.nw&&st.num&&st.num.includes(2),'new cable with empty ID is on the path with number 2: '+JSON.stringify(st));
  check(st.ts.length>=3,'whole after path (K, N, T): '+JSON.stringify(st));
  check(!st.sel,'one click keeps the right panel (V487): '+JSON.stringify(st));
  check(st.kpiPick===at&&st.flow>0,'list stays, purple numbers drawn: '+JSON.stringify(st));
  /* trace API failing still draws the status path */
  failTrace=true;await pg.evaluate(()=>{clearRowTrace();draw()});
  await pg.click(`#dash [data-kl="${at}"]`);await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  st=await pg.evaluate(NW=>({nw:traceSet.has(NW),n:traceSet.size}),NW);check(st.nw&&st.n>=3,'trace failure still draws: '+JSON.stringify(st));
  /* V487: one click does not move the map, double click does */
  failTrace=false;await pg.waitForTimeout(500);const x0=await pg.evaluate(()=>{clearRowTrace();vb.x+=50000;applyView();draw();return vb.x});
  await pg.click(`#dash [data-kl="${at}"]`);await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  check(await pg.evaluate(x0=>vb.x===x0,x0),'one click keeps the map');
  await pg.waitForTimeout(500);await pg.dblclick(`#dash [data-kl="${at}"]`);await pg.waitForFunction(()=>traceSet.size>0&&sel.kind==='cable',null,{timeout:5000});
  const seen=await pg.evaluate(()=>[...traceSet].map(x=>C[x]).filter(c=>c&&c.mid).some(c=>c.mid[0]>=vb.x&&c.mid[0]<=vb.x+vb.w));
  check(seen,'map moved to the path');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
