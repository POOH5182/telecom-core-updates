"""V504 (user 2026-12-27): 코어를 누르면 그 코어 정보(코어ID·내역·신호·상태·이어짐 + 지나는 케이블과 번호,
시작 함체 -> 끝 함체)를 도면 가운데 위 #coreCard에 띄운다. 케이블 표·함체 창·현황 목록 어디서 눌러도 같고,
다른 케이블 누르기 / Esc / X = 사라짐. 도구 상자·현황 칸과 겹치지 않는다. Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CoreCard(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);nc=b.add_node('C',800,0)
        self.k=b.add_cable(na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,nc,'R','12C','기설')
        put(b,self.k,3,'P-1');put(b,self.r,5,'P-1');put(b,self.k,2,'P-2')
        b.conn.execute("UPDATE cores SET detail='CARD-DETAIL' WHERE cable_id=? AND core_index=3",(self.k,));b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        value=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        self.assertTrue(value.get('found'),value)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(str(self.k))).replace('__R__',json.dumps(str(self.r))).replace('__V__',json.dumps(value,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core card shows id/detail/cables+numbers at top centre, clears on other click/Esc/X, no overlap')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const V=__V__,K=__K__,R=__R__;
  await pg.route('**/api/**',r=>{const u=r.request().url();
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(u.includes('trace')?{ok:true,value:V}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const card=()=>pg.evaluate(()=>{const b=$('coreCard');return {on:b.style.display!=='none'&&b.getBoundingClientRect().width>0,t:b.textContent,chips:[...b.querySelectorAll('.cc-c')].map(x=>x.textContent)}});
  let st=await card();check(!st.on,'hidden at start '+JSON.stringify(st));
  // 1) cable table row click
  await pg.evaluate(K=>{setView('before');select('cable',K)},K);
  await pg.click('#side tr[data-row="3"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0&&rowTrace&&!rowTrace.busy,null,{timeout:5000});
  st=await card();
  check(st.on&&st.t.includes('P-1')&&st.t.includes('CARD-DETAIL'),'card shows id + detail: '+JSON.stringify(st));
  check(st.chips.some(x=>x.includes('3번'))&&st.chips.some(x=>x.includes('5번')),'card lists cables with numbers: '+JSON.stringify(st));
  check(st.t.includes('MDF')&&st.t.includes('C'),'start/end shown: '+st.t);
  // no overlap with tools/dash, sits in top area
  const ov=await pg.evaluate(()=>{const b=$('coreCard').getBoundingClientRect(),cv=$('canvas').getBoundingClientRect(),hit=x=>{if(!x||x.style.display==='none'||!x.offsetParent)return false;const q=x.getBoundingClientRect();return q.width>0&&q.left<b.right&&q.right>b.left&&q.top<b.bottom&&q.bottom>b.top};
    $('tools').style.display='';coreCardPlace();const b2=$('coreCard').getBoundingClientRect(),q=$('tools').getBoundingClientRect();
    return {dash:hit($('dash')),tools:(q.width>0&&q.left<b2.right&&q.right>b2.left&&q.top<b2.bottom&&q.bottom>b2.top),top:b.top-cv.top}});
  check(!ov.dash&&!ov.tools&&ov.top<200,'no overlap: '+JSON.stringify(ov));
  // chip click goes to that cable row
  await pg.evaluate(R=>{const c=[...document.querySelectorAll('#coreCard [data-ccgo]')].find(x=>x.dataset.ccgo===R);c.click()},R);
  st=await pg.evaluate(()=>({sel:sel.id,editN}));check(st.sel===R&&st.editN===5,'chip opens row: '+JSON.stringify(st));
  check((await card()).on,'card stays after chip click');
  // 2) Esc clears
  await pg.evaluate(()=>{document.activeElement&&document.activeElement.blur()});
  await pg.keyboard.press('Escape');
  check(!(await card()).on,'Esc hides card');
  // 3) node window path (cmpTrace) shows the same card
  await pg.evaluate(K=>{select('node',C[K].b);return cmpTrace(K,3,null)},K);
  await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  st=await card();check(st.on&&st.t.includes('P-1')&&st.t.includes('CARD-DETAIL'),'node window click shows card: '+JSON.stringify(st));
  // another cable click clears
  await pg.evaluate(R=>select('cable',R),R);
  check(!(await card()).on,'other cable hides card');
  // 4) X button + fold
  await pg.evaluate(K=>select('cable',K),K);
  await pg.click('#side tr[data-row="3"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0&&rowTrace&&!rowTrace.busy,null,{timeout:5000});
  await pg.click('#ccFold');
  st=await pg.evaluate(()=>({f:$('coreCard').classList.contains('fold'),p:getComputedStyle($('ccPath')).display}));
  check(st.f&&st.p==='none','fold hides path line: '+JSON.stringify(st));
  await pg.click('#ccFold');
  await pg.click('#ccOff');
  st=await pg.evaluate(()=>({on:$('coreCard').style.display!=='none',ts:traceSet.size}));
  check(!st.on&&st.ts===0,'X clears card and path: '+JSON.stringify(st));
  // empty slot
  await pg.evaluate(K=>traceRow(C[K],1),K);
  st=await card();check(st.on&&st.t.includes('빈칸'),'empty slot card: '+JSON.stringify(st));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main()
