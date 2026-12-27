"""V301/V343: Esc goes back one step at a time until the start state.

User: "ESC 누르면 한 칸씩 뒤로 처음 상태로. 코어 눌러서 경로가 표시될 때 ESC 누르면 다시 경로 없이."
Before V301 a core row click focused the edit box input, so Esc only closed the edit box
(the purple core path stayed) and a second Esc removed the whole cable route first.
Now escStep() removes only the newest thing per press: help -> drawing tool -> box pick ->
core edit box + core path -> cable route -> multi select -> selection -> nothing.
V343: when 전체 연결 상자 is ON the start state keeps those boxes (Esc restores them after another cable)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_work_view_row_trace as rt


class EscStepTests(rt.RowTraceTests):
    test_page_has_row_trace=None
    test_browser_click_shows_path=None

    def test_page_has_esc_step(self):
        page=self.app.work_view_text(live='T')
        self.assertIn('function escStep()',page)
        self.assertIn("if(k==='Escape'){escStep();return}",page)
        self.assertIn("if(e.key==='Escape'){e.preventDefault();e.stopPropagation();escStep()}",page,'edit box Esc = same step')
        i=page.index('function escStep()');body=page[i:i+2000]
        order=[body.index(x) for x in ("return 'help'","return 'tool'","return 'box'","return 'core'","return 'route'","return 'msel'","return 'sel'")]
        self.assertEqual(order,sorted(order),'newest state goes first')
        print('PASS escStep order: help, tool, box, core path, cable route, multi select, selection')

    def test_esc_cancels_route_pick(self):
        """V379: Esc during 「경로 지정해서 배치」 cancels the pick (corePick) like the 취소 button."""
        page=self.app.work_view_text(live='T')
        i=page.index('function escStep0()');body=page[i:i+2000]
        self.assertIn("if(corePick){",body,'Esc must cancel route pick')
        self.assertLess(body.index("return 'pick'"),body.index("return 'core'"),'route pick goes before core edit box')
        self.assertIn("editN=null;corePick=null;",body,'closing the core box also ends the pick')
        self.assertIn("function setView(v){view=v;stage=null;corePick=null;",page,'view change ends the pick')
        print('PASS Esc cancels route pick (corePick) before closing core box; view change clears it')

    def test_browser_esc_steps(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        answers={json.dumps({'view':'during','id':'X1'},sort_keys=True):self.app.work_view_trace({'view':'during','id':'X1'}),
                 json.dumps({'view':'during','cable':self.k},sort_keys=True):self.app.work_view_route({'view':'during','cable':self.k}),
                 json.dumps({'view':'during','all':True},sort_keys=True):self.app.work_view_route({'view':'during','all':True})}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: Esc removes core path first, keeps cable route, then selection')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answers=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
const sortKeys=o=>JSON.stringify(Object.fromEntries(Object.keys(o).sort().map(k=>[k,o[k]]))).replace(/,/g,', ').replace(/:/g,': ');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let res={ok:true};if(name==='trace'||name==='route'){const b=JSON.parse(req.postData()||'{}');res=answers[sortKeys(b)]||{ok:false,error:'no answer'}}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const glow=()=>pg.evaluate("[...document.querySelectorAll('path')].filter(p=>p.getAttribute('stroke')==='#a855f7').length");
  const K=__K__;await pg.evaluate(k=>{setView('during');select('cable',k)},K);
  /* 1) core click with the edit box input focused: one Esc = no path, no edit box, cable still selected */
  await pg.click('tr[data-row=\"1\"]');await pg.waitForSelector('#rowTraceBox',{state:'attached',timeout:5000});
  await pg.waitForFunction("rowTrace&&!rowTrace.busy",null,{timeout:5000});
  check(await glow()>=1,'path shown after core click');
  check(await pg.evaluate("document.activeElement&&document.activeElement.closest('.editbox')!==null"),'edit box input has focus');
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("rowTrace===null&&editN===null"),'first Esc clears core path + edit box');
  check(await glow()===0,'first Esc removes purple path');
  check(!(await pg.$('.editbox')),'edit box closed');
  check(await pg.evaluate("sel.kind+':'+sel.id")==='cable:'+K,'cable still selected after first Esc');
  /* 2) with a cable route open, core path goes first and the route stays */
  await pg.evaluate(k=>showRoute(C[k]),K);await pg.waitForFunction("!!route",null,{timeout:5000});
  await pg.click('tr[data-row=\"1\"]');try{await pg.waitForFunction("rowTrace&&!rowTrace.busy",null,{timeout:5000})}catch(e){console.log('FAIL step2 '+await pg.evaluate("JSON.stringify(rowTrace)")+' err '+errors.join('|'));process.exit(1)}
  await pg.mouse.click(5,5);await pg.evaluate("document.activeElement&&document.activeElement.blur&&document.activeElement.blur()");
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("rowTrace===null&&routeCore===null&&!!route"),'Esc clears core path but keeps cable route');
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("route===null&&sel.kind==='cable'"),'next Esc clears cable route, selection stays');
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("sel.kind===null"),'next Esc clears the selection');
  await pg.keyboard.press('Escape');
  /* V343: 전체 연결 상자 ON = the start state. Another cable shows only its route, Esc brings all boxes back. */
  await pg.evaluate(()=>document.getElementById('allBoxes').click());await pg.waitForFunction("route&&route.all",null,{timeout:5000});
  await pg.evaluate(k=>{select('cable',k);showRoute(C[k])},K);await pg.waitForFunction(k=>route&&!route.all&&route.cable===k,K,{timeout:5000});
  await pg.evaluate("document.activeElement&&document.activeElement.blur&&document.activeElement.blur()");
  await pg.keyboard.press('Escape');
  await pg.waitForFunction("route&&route.all",null,{timeout:5000}).catch(()=>{});
  check(await pg.evaluate("!!(route&&route.all)"),'all ON: Esc after a cable brings all boxes back '+await pg.evaluate("JSON.stringify({r:route&&{all:route.all,c:route.cable},sel,editN,rt:!!rowTrace,ts:traceSet.size,tr:!!traceResult,rc:routeCore,allWant,rsel:!!rsel})"));
  await pg.keyboard.press('Escape');await pg.waitForTimeout(200);
  check(await pg.evaluate("sel.kind===null&&!!(route&&route.all)"),'all ON: next Esc clears selection, boxes stay');
  await pg.keyboard.press('Escape');await pg.waitForTimeout(200);
  check(await pg.evaluate("!!(route&&route.all)"),'all ON: Esc never turns the all boxes off');
  /* all OFF: the start state has no boxes */
  await pg.evaluate(()=>document.getElementById('allBoxes').click());
  check(await pg.evaluate("route===null&&!allWant"),'button turns all boxes off');
  await pg.evaluate(k=>{select('cable',k);showRoute(C[k])},K);await pg.waitForFunction(k=>route&&route.cable===k,K,{timeout:5000});
  await pg.keyboard.press('Escape');await pg.waitForTimeout(300);
  check(await pg.evaluate("route===null"),'all OFF: Esc after a cable leaves no boxes');
  await pg.keyboard.press('Escape');await pg.waitForTimeout(200);
  check(await pg.evaluate("route===null&&sel.kind===null"),'all OFF: start state without boxes');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log("FAIL "+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
