"""V424 (user 2026-12-24): 현황 목록에서 코어를 누르면 그 케이블의 코어 위치로 바로 가서 고치기 쉽게.
V487 (user 2026-12-27): 한 번 클릭 = 경로만 (오른쪽 칸·도면 그대로), 더블클릭 = 그 위치로 이동.
Double-clicking a core in a 현황 list opens its cable in the right panel with that row chosen (코어 고치기 box open),
draws the core path, moves the map, and keeps the 현황 list (tile, marked core) as it was. A folded right panel opens.
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class KpiGoRow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',400,0);nc=b.add_node('C',800,0)
        self.k=b.add_cable(na,nb,'K','12C','기설');self.r=b.add_cable(nb,nc,'R','12C','철거')
        for n in range(1,6):put(b,self.k,n,'P-%d'%n);put(b,self.r,n+3,'P-%d'%n)
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_source(self):
        src=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        self.assertIn('function kpiGoRow(',src)
        self.assertIn("if(listDbl(e))return listGo(it,i);",src)
        self.assertIn("if(listDbl(e))return listGo(wit,null);",src)
        self.assertIn("if(listDbl(e))return listGo(lit,null);",src)
        print('PASS source: status list click goes to the cable row')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        value=self.app.work_view_trace({'view':'before','id':'P-4'})['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(str(self.k))).replace('__R__',json.dumps(str(self.r))).replace('__V__',json.dumps(value,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: one click = path only; double click opens cable row + edit box + path + map move, list stays, folded panel opens')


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
  const K=__K__,R=__R__;
  await pg.evaluate(()=>{setView('before');select(null,null)});
  /* pick a tile whose list has a core on cable R (a 철거 cable's cores are 작업코어 in 전도면) */
  const tiles=await pg.evaluate(()=>[...document.querySelectorAll('#dash [data-kpi]')].map(t=>t.dataset.kpi));
  let used=null;
  for(const k of tiles){
    await pg.evaluate(k=>{kpiSel=k;kpiPick=null;renderDash()},k);
    const hit=await pg.evaluate(()=>kpiItems.findIndex(it=>it.n&&it.cable&&C[it.cable]&&shown(C[it.cable])&&!it.mm&&!it.aoff));
    if(hit>=0){used={k,i:hit};break}}
  check(used,'a 현황 list with a core on a cable: tiles='+JSON.stringify(tiles)+' '+errors.join('|'));
  /* fold the right panel first: clicking must open it again */
  await pg.evaluate(()=>setSideOff(true,true));
  const want=await pg.evaluate(i=>({cable:kpiItems[i].cable,n:kpiItems[i].n}),used.i);
  /* one click: path only, right panel and map stay */
  const vb0=await pg.evaluate(()=>{vb.x+=30000;applyView();return [vb.x,vb.y]});
  await pg.click(`#dash [data-kl="${used.i}"]`);
  await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  let one=await pg.evaluate(()=>({sel:sel.kind,edit:editN,off:document.body.classList.contains('side-off'),vb:[vb.x,vb.y]}));
  check(!one.sel&&!one.edit&&one.off&&one.vb[0]===vb0[0]&&one.vb[1]===vb0[1],'one click = path only, no panel jump, no map move: '+JSON.stringify(one));
  await pg.waitForTimeout(500);
  await pg.dblclick(`#dash [data-kl="${used.i}"]`);
  await pg.waitForFunction(()=>traceSet.size>0&&sel.kind==='cable',null,{timeout:5000});
  let st=await pg.evaluate(()=>({sel:sel.kind+':'+sel.id,edit:editN,row:(document.querySelector('#side tr.editing')||{}).dataset,box:!!document.querySelector('#side .editbox'),
    off:document.body.classList.contains('side-off'),kpiSel,kpiPick,on:document.querySelectorAll('#dash [data-kl].on').length,ts:traceSet.size}));
  check(st.sel==='cable:'+want.cable&&st.edit===want.n,'cable panel opened at the core row: '+JSON.stringify(st)+' want '+JSON.stringify(want));
  check(st.row&&+st.row.row===want.n&&st.box,'row marked and edit box open: '+JSON.stringify(st));
  check(!st.off,'folded right panel opens: '+JSON.stringify(st));
  const moved=await pg.evaluate(()=>[...traceSet].map(x=>C[x]).filter(c=>c&&c.mid).some(c=>c.mid[0]>=vb.x&&c.mid[0]<=vb.x+vb.w&&c.mid[1]>=vb.y&&c.mid[1]<=vb.y+vb.h));
  check(moved,'double click moves the map to the path');
  check(st.kpiSel===used.k&&st.kpiPick===used.i&&st.on===1,'현황 list stays with the core marked: '+JSON.stringify(st));
  /* row visible inside the side panel */
  const vis=await pg.evaluate(()=>{const tr=document.querySelector('#side tr.editing'),s=document.querySelector('#side');if(!tr)return false;const a=tr.getBoundingClientRect(),b=s.getBoundingClientRect();return a.top>=b.top-1&&a.bottom<=b.bottom+1});
  check(vis,'core row scrolled into view');
  /* a core on another cable switches panel and row */
  const j=await pg.evaluate(c=>kpiItems.findIndex(it=>it.n&&it.cable&&it.cable!==c&&C[it.cable]&&shown(C[it.cable])&&!it.mm&&!it.aoff),want.cable);
  if(j>=0){const w2=await pg.evaluate(i=>({cable:kpiItems[i].cable,n:kpiItems[i].n}),j);
    await pg.waitForTimeout(500);await pg.dblclick(`#dash [data-kl="${j}"]`);await pg.waitForTimeout(400);
    st=await pg.evaluate(()=>({sel:sel.id,edit:editN,kpiSel,kpiPick}));
    check(st.sel===w2.cable&&st.edit===w2.n&&st.kpiSel===used.k&&st.kpiPick===j,'second core switches cable: '+JSON.stringify(st))}
  /* not in this view -> false, nothing changes */
  const no=await pg.evaluate(()=>kpiGoRow('nope',1,null));
  check(no===false,'unknown cable returns false');
  check(!errors.length,'errors: '+errors.join('|'));
  if(process.env.SHOT)await pg.screenshot({path:process.env.SHOT});
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
