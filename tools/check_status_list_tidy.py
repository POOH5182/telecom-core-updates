"""V513 (user 2026-12-27, 「가」): 현황 목록 깔끔하게.
- 위쪽은 「N개 중 M개 끝남」만 (자세한 것은 마우스를 대면), 칸은 「이름 숫자」.
- 코어 한 개 = 두 줄: 「● 코어ID」 + 오른쪽 짧은 이유 / 회색 내역 한 줄. 완료는 이유 없이 초록 점.
- 미완료 = 최종확인만 하면 됨(초록, 맨 위) · 고쳐야 함(빨강) · 신호 확인해야 함(노랑) 묶음.
- 신호없음/해지 = 회색 점 + 양쪽 OFF · 한쪽 OFF · 해지. 실시간 작업 목록도 같은 두 줄.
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


class StatusListTidy(unittest.TestCase):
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
        for mark in ('function k2Row','function k2Info','function k2Head','function lvRow','최종확인만 하면 됨','고쳐야 함','신호 확인해야 함','양쪽 OFF','한쪽 OFF','개 중 ${bc}개 끝남'):
            self.assertIn(mark,page,mark.encode('ascii','replace'))
        print('PASS page source has the tidy two-line list and groups')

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
        print('PASS browser: groups in order, two-line rows, short reasons, off reasons, live rows')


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
    const mk=(id,bstate,bsig,o)=>Object.assign({id,cable:K,n:1,detail:'T_test detail for '+id+' (very long text that should be cut with dots at the end of the line)',reasons:[],why:[],cables:[K],state:'undone',bstate,bsig,bsame:true,bslots:[],nkey:id.toLowerCase()},o||{});
    D.during.rows=[mk('D-1','done','ready'),mk('D-2','done','ready',{bsame:false}),mk('S-1','undone','half'),mk('F-1','undone','mix'),mk('R-1','undone','ready'),mk('F-2','undone','sys',{bbrk:true}),mk('B-1','undone','half',{bbrk:true}),
      mk('S-2','undone','chk'),mk('R-2','undone','off'),mk('S-3','undone','hold'),mk('O-1','done','off'),mk('O-2','done','off',{detail:'해지 고객'})];
    Object.assign(D.during,{btotal:12,bcomplete:4,bundone:7,bready:2,bhold:1,boffc:2});kpiSel='d:undone';kpiPick=null;renderAll()},K);
  const of=await pg.$eval('#dash .rate .of',e=>e.textContent);check(/^12\D+4\D+$/.test(of)&&of.length<16,'short summary: '+of);
  check(!(await pg.$('#dash .err-note:not(.ok)')),'no long waiting note');
  const tileB=await pg.$eval('#dash [data-kpi="d:done"] b',e=>e.textContent);check(tileB==='2','tile number only (완료 = 신호 ON만): '+tileB);
  check((await pg.$eval('#dash [data-kpi="d:oe"] b',e=>e.textContent))==='2','신호없음/예외 tile counts done OFF');
  check(!(await pg.$('#dash [data-kpi="d:hold"]')),'no 보류 tile in 전도면');
  check((await pg.$eval('#dash [data-kpi="d:undone"]',e=>e.textContent)).includes('보류 1'),'undone tile small 보류 N');
  const mmT=await pg.$eval('#dash [data-kpi="d:done"] .kpi-mm',e=>e.textContent);check(mmT==='내역다름 1개','V565 small 내역다름 count (ON only)');
  check(!(await pg.$('#dash [data-kpi="d:off"]')),'V565 no 신호없음/해지 tile');
  const ids=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));
  check(JSON.stringify(ids)===JSON.stringify(['F-2','B-1','F-1','S-2','S-1','R-1','R-2','S-3']),'group order: '+JSON.stringify(ids));
  const g=await pg.$$eval('#dash .k2-grp',a=>a.map(x=>x.dataset.k2g+':'+x.querySelector('b').textContent));
  check(JSON.stringify(g)===JSON.stringify(['fix:2','sig:3','ok:2','hold:1']),'group heads: '+JSON.stringify(g));
  const why=await pg.$$eval('#dash [data-kl]',a=>a.map(x=>(x.querySelector('.k2-why')||{}).textContent||''));
  check(why[5].includes('ON')&&why[5].length<12,'ready reason short: '+why[5]);
  check(why.every(w=>w.length<=22),'reasons short');
  /* V536 (user): 끝 함체 바뀜 = 바뀐 쪽만 */
  check(await pg.evaluate(()=>k2EndChg({bwas:['1','3'],bnow:['1','4']}))==='끝 함체 바뀜 · 3 → 4','changed end shows only the changed side');
  /* V536 (user): 연결·신호 둘 다면 코어연결 안 됨에 한 번, 사유 둘 */
  check(why[1].includes(' · ')&&why[2]&&!why[2].includes(' · '),'both reasons on a broken one-side core: '+why[1]);
  check((await pg.$eval('#dash .k2-grp[data-k2g="fix"]',e=>e.textContent)).startsWith('연결 안 됨'),'before group name');
  check(await pg.$$eval('#dash [data-kl]',a=>a.every(x=>x.querySelector('.k2-dot')&&x.querySelector('.k2-2')&&!x.querySelector('.st'))),'two-line rows without tag boxes');
  const tip=await pg.$eval('#dash [data-kl="0"]',e=>e.title);check(tip.includes('1')&&tip.includes('T_test'),'tooltip has cable and detail');
  await pg.screenshot({path:path.join(dir,'shot-undone.png'),clip:{x:0,y:60,width:420,height:880}});
  await pg.click('#dash [data-kl="2"]');check(await pg.$('#klAct'),'row still opens actions');
  await pg.evaluate(()=>{kpiSel='d:done';kpiPick=null;renderAll()});
  const dw=await pg.$$eval('#dash [data-kl]',a=>a.map(x=>x.querySelector('.t').textContent+'='+((x.querySelector('.k2-why')||{}).textContent||'')));
  check(JSON.stringify(dw)===JSON.stringify(['D-1=','D-2=내역다름']),'done: ON only, 내역다름 on ON: '+JSON.stringify(dw));
  await pg.evaluate(()=>{kpiSel='d:oe';kpiPick=null;renderAll()});
  const ow=await pg.$$eval('#dash [data-kl]',a=>a.map(x=>x.querySelector('.t').textContent+'='+((x.querySelector('.k2-why')||{}).textContent||'')));
  check(JSON.stringify(ow)===JSON.stringify(['O-1=신호 OFF','O-2=해지']),'신호없음/예외: OFF gray, 해지: '+JSON.stringify(ow));
  await pg.screenshot({path:path.join(dir,'shot-oe.png'),clip:{x:0,y:60,width:420,height:600}});
  await pg.evaluate(()=>{kpiSel='d:done';kpiPick=null;renderAll()});
  await pg.screenshot({path:path.join(dir,'shot-done.png'),clip:{x:0,y:60,width:420,height:600}});
  /* after: off rows one side */
  await pg.evaluate(K=>{D.afterst=Object.assign(D.afterst||{},{offrows:[{id:'A-1',key:'a-1',cable:K,n:1,detail:'x',conf:false,both:false,bslots:[]},{id:'A-2',key:'a-2',cable:K,n:2,detail:'y',conf:true,both:true,bslots:[]}]});kpiSel='a:off';kpiPick=null;
    const t=kpiCollect('a:off').map(k2Info);window.__aw=t.map(x=>x.why)},K);
  const aw=await pg.evaluate(()=>window.__aw);check(aw.length===2&&aw[0]!==aw[1],'after off: one side vs both');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(verbosity=1,exit=False).result
    if not r.wasSuccessful():print('::error::status list tidy check failed');sys.exit(1)
