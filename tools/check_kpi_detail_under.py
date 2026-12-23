"""V377: 현황 목록에서 코어를 누르면 코어내역 상자(#klAct)가 누른 코어 줄 바로 밑에 나와요 (user 2026-12-23).

예전에는 상자가 목록 위에 있어서 코어를 누를 때마다 목록 줄들이 밀렸어요.
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_work_cores as _wc


class KpiDetailUnder(_wc.WorkCoresTests):
    test_page=None;test_browser=None

    def test_detail_box_under_clicked_row(self):
        node_bin=shutil.which('node')
        if not node_bin or subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__X__',json.dumps(self.x)),encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS detail box sits right under the clicked core row, rows above do not move')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:1800}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,where:'test'})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const X=__X__;
  await pg.evaluate(X=>{setView('during');for(let i=1;i<=5;i++){D.during.rows.push({id:'UN'+i,cable:X,n:i,detail:'내역 '+i,reasons:['wait'],why:[],cables:[X],state:'undone',nkey:'un'+i})}
    D.during.undone=(D.during.undone||0)+5;kpiSel='d:undone';kpiPick=null;renderAll()},X);
  const n=await pg.$$eval('#dash .kpi-list [data-kl]',b=>b.length);check(n>=4,'list rows: '+n);
  const top=async i=>pg.$eval(`#dash .kpi-list [data-kl="${i}"]`,b=>b.getBoundingClientRect().top);
  const t0=await top(0),t1=await top(1);
  const under=async i=>pg.evaluate(i=>{const b=document.querySelector(`#dash .kpi-list [data-kl="${i}"]`),ka=document.getElementById('klAct');
    return !!ka&&b.nextElementSibling===ka&&ka.textContent.trim().length>0},i);
  await pg.click('#dash .kpi-list [data-kl="0"]');await pg.waitForTimeout(150);
  check(await under(0),'box under row 0');{const a=await top(0);check(Math.abs(a-t0)<1,'row 0 did not move '+t0+' '+a+' '+(await pg.evaluate(()=>{const ka=document.getElementById('klAct');return ka.parentNode.className+' '+document.querySelector('#dash').scrollTop+' '+document.querySelector('.wc-list').scrollTop})))}
  await pg.click('#dash .kpi-list [data-kl="3"]');await pg.waitForTimeout(150);
  check(await under(3),'box under row 3');check(Math.abs((await top(0))-t0)<1&&Math.abs((await top(1))-t1)<1,'rows above did not move');
  const ky=await pg.$eval('#klAct',e=>e.getBoundingClientRect().top),ry=await pg.$eval('#dash .kpi-list [data-kl="3"]',b=>b.getBoundingClientRect().bottom);
  check(ky>=ry-1,'box is below the row: '+ky+' '+ry);
  await pg.evaluate(()=>renderDash());check(await under(3),'still under row 3 after re-render');
  if(process.env.KU_SHOT)await (await pg.$('#dash .kpi-list')).screenshot({path:process.env.KU_SHOT});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::check_kpi_detail_under failed');raise SystemExit(1)
    print('PASS check_kpi_detail_under')
