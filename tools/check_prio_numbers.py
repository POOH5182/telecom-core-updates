"""V383: 후도면 함체 케이블 우선순위 = 도면 케이블 위 숫자.

User (2026-12-23): 후도면 함체에서 케이블 우선순위 정할때 좀 직관적으로 케이블에 숫자 나오게.
함체를 고르면 그 함체의 케이블마다 함체 바로 옆에 1, 2, 3 동그라미 (청록=저장, 주황=저장 전,
점선=자동 순서 메인→용량 큰 순). 「🖱 도면에서 차례로 누르기」 = 누르는 순서대로 1, 2, 3…"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_auto_fix_move as fm


class PrioNumbers(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=None

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function prioMarks','function pickPrioCable','prio-num','도면에서 차례로 누르기','prioMarks();'):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.new_cable(self.nm,self.nb)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__M__',json.dumps(self.nm)).replace('__KB__',json.dumps(self.kb1)).replace('__KS__',json.dumps(self.ks1)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            for name in ('shot.png','shot2.png'):
                if os.environ.get('PRIO_SHOT') and (d/name).exists():shutil.copy(d/name,os.environ['PRIO_SHOT']+'-'+name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: priority numbers on the cables of the picked node, click-in-order, Esc, undo')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const M=__M__,KB=__KB__,KS=__KS__;const rk=c=>(b.find(x=>x.c===c)||{}).r;
  // 전도면: no numbers
  await pg.evaluate(m=>{setView('before');select('node',m)},M);
  check(await pg.$$eval('g.prio-num',x=>x.length)===0,'no numbers in 전도면');
  await pg.evaluate(m=>{setView('after');select('node',m)},M);
  const info=()=>pg.$$eval('g.prio-num',x=>x.map(g=>({c:g.dataset.cable,r:+g.dataset.rank,s:g.dataset.state,t:g.querySelector('text').textContent})));
  let b=await info();const here=await pg.evaluate(m=>prioHere(N[m]).length,M);
  /* V563 (user 2026-12-28: 후도면 케이블 우선순위 1,2 안 보여줘도 됨): a plain 함체 click shows no numbers - only while choosing/changing */
  check(b.length===0&&here>=2,'plain click: no numbers on the drawing (V563): '+JSON.stringify(b)+' here='+here);
  // side list still shows the auto order
  const dots=await pg.$$eval('.prio-box .prio-dot',x=>x.map(e=>e.textContent));check(dots.length===here,'side dots '+dots);
  // click in order: KS first
  await pg.evaluate(()=>{const d=document.getElementById('nodeMore');if(d){d.open=true;nodeMoreOpen=true}}).then(()=>pg.click('.prio-box summary'));await pg.click('#prioPick');
  b=await info();
  check(b.length===here,'choosing: one number per cable of the 함체: '+JSON.stringify(b)+' here='+here);
  b=await info();check(b.every(x=>x.t==='?'),'waiting badges show ? '+JSON.stringify(b));
  await pg.$eval(`g.cable[data-id="${KS}"]`,g=>g.dispatchEvent(new MouseEvent('click',{bubbles:true})));
  b=await info();check(rk(KS)===1&&b.find(x=>x.c===KS).s==='draft','KS1 = 1 (draft) '+JSON.stringify(b));
  check(await pg.evaluate(()=>sel.kind==='node'),'node stays selected');
  check(!(await pg.$eval('#prioSave',e=>e.disabled)),'save enabled');
  await pg.screenshot({path:path.join(dir,'shot.png')});
  // Esc stops picking, keeps the draft
  await pg.keyboard.press('Escape');
  check(await pg.evaluate(()=>prioPick===null&&sel.kind==='node'),'Esc stops picking only');
  b=await info();check(rk(KS)===1&&b.every(x=>x.t!=='?'),'draft kept after Esc '+JSON.stringify(b));
  // ▼ on row 0 moves KS down
  await pg.click('.prio-box [data-pd="0"]');b=await info();check(rk(KS)===2,'▼ updates map numbers '+JSON.stringify(b));
  await pg.click('#prioUndo');b=await info();check(b.length===0||b.every(x=>x.s==='auto')&&rk(KB)<rk(KS),'undo -> auto again (numbers hide when nothing is being chosen) '+JSON.stringify(b));
  // 전+후도면 also shows them
  await pg.evaluate(m=>{setView('during');select('node',m)},M);
  check((await pg.$$eval('g.prio-num',x=>x.length))===0,'plain click in 전+후도면: no numbers (V563)');
  // another node / nothing selected -> gone
  await pg.evaluate(()=>select(null,null));check(await pg.$$eval('g.prio-num',x=>x.length)===0,'no numbers without a 함체');
  await pg.evaluate(m=>{setView('after');select('node',m)},M);await pg.screenshot({path:path.join(dir,'shot2.png')});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::priority numbers check failed');raise SystemExit(1)
