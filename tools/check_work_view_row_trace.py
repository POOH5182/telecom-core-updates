"""V231: 케이블 창에서 코어 줄을 누르면 그 코어의 경로가 도면에 보라색으로 나온다.

Before V231 the HTML cable panel only opened the edit box for the clicked row;
the path was shown only from the 코어 추적 tab. Now the row click also traces the
row's core (전+후도면: 후도면 ID, or the 전도면 ID on the 전도면 drawing when the
slot was removed), keeps the cable panel open, lists the steps in a 「코어 경로」
box and glows every cable of the path. 경로 끄기 / Esc / another view clear it.
V233: the purple path glow blinked. V412 (user): no blink; steady glow + purple dashes flowing the core's way + arrows."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class RowTraceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,self.nc,'R','12C','철거')
        for n,cid in ((1,'X1'),(2,'X2')):put(b,self.k,n,cid)
        put(b,self.r,1,'X1');put(b,self.r,2,'R2')
        b.connect(self.nb,(self.k,1),(self.r,1))
        b.backup_to(self.folder/'after.sqlite3')
        a=self.after=code['Store'](self.folder/'after.sqlite3')
        a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit()
        self.s=a.add_cable(self.nb,self.nc,'S','12C','신설');put(a,self.s,1,'X1');put(a,self.r,2,'')
        self.app=FakeApp(self.after,'after',self.folder);self.app.cable_k=self.k

    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def test_page_has_row_trace(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function traceRow','function rowTracePanel','id="rowTraceSlot"','traceRow(c,editN)',"id=\"rowTraceOff\"","'stroke-width':22"):
            self.assertIn(mark,page)
        for mark in ("class:'trace-glow'",'@keyframes traceFlow','.trace-flow{animation:traceFlow','function traceDirs','function traceFlow'):
            self.assertIn(mark,page,'V412 flowing path')
        self.assertNotIn("class:'trace-blink'",page,'V412: the path no longer blinks')
        self.assertIn("r.a?{id:r.a,view:'during'}:{id:r.b||'',view:'before'}",page,'removed slot traces the 전도면 ID')
        print('PASS core row click traces that core (panel stays, purple glow)')

    def test_browser_click_shows_path(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        probe=subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True)
        if probe.returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        answers={}
        for body in ({'view':'during','id':'X1'},{'view':'before','id':'R2'}):
            answers[json.dumps(body,sort_keys=True)]=self.app.work_view_trace(body)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__R__',json.dumps(self.r)).replace('__S__',json.dumps(self.s)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('ROWTRACE_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['ROWTRACE_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core row click shows the path box and flowing purple path; removal slot uses the before-drawing ID')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answers=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
const sortKeys=o=>JSON.stringify(Object.fromEntries(Object.keys(o).sort().map(k=>[k,o[k]]))).replace(/,/g,', ').replace(/:/g,': ');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let res={ok:true};if(name==='trace'){const b=JSON.parse(req.postData()||'{}');calls.push(b);res=answers[sortKeys(b)]||{ok:false,error:'no answer'}}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const glow=()=>pg.evaluate("[...document.querySelectorAll('path')].filter(p=>p.getAttribute('stroke')==='#a855f7').length");
  const K=__K__,R=__R__,S=__S__;await pg.evaluate(k=>{setView('during');select('cable',k)},K);
  await pg.click('tr[data-row=\"1\"]');
  /* V261: the 코어 경로 box starts folded; open it for the rest of this check */
  await pg.waitForSelector('#rowTraceBox',{state:'attached',timeout:5000});
  check(await pg.evaluate("!document.getElementById('rowTraceBox').open"),'코어 경로 box folded by default');
  await pg.click('#rowTraceBox summary');
  try{await pg.waitForSelector('#rowTraceBox .tr-sum',{timeout:5000})}catch(e){console.log('FAIL box: '+await pg.evaluate("(document.getElementById('rowTraceSlot')||{}).innerText")+' calls '+JSON.stringify(calls)+' err '+errors.join('|'));process.exit(1)}
  const box=await pg.innerText('#rowTraceBox');
  check(box.includes('X1'),'box names the core: '+box);
  check(JSON.stringify(calls[calls.length-1])==='{"view":"during","id":"X1"}','during traces after id: '+JSON.stringify(calls));
  check(await glow()>=1,'purple glow on the drawing');
  /* V412: glow does not blink; dashes flow along the path (K and S both drawn the way X1 goes) + 2 arrows each */
  check(await pg.evaluate("[...document.querySelectorAll('path.trace-glow')].every(p=>getComputedStyle(p).animationName==='none')&&document.querySelectorAll('path.trace-glow').length>0"),'glow is steady (V412)');
  const fl=await pg.evaluate("Object.fromEntries([...document.querySelectorAll('path.trace-flow')].map(p=>[p.parentNode.dataset.id,p.getAttribute('class')+'|'+getComputedStyle(p).animationName]))");
  check([K,S].every(id=>/^trace-flow( rev| mid)?\|traceFlow$/.test(fl[id]||'')),'dashes flow on K and S (direction: check_trace_flow): '+JSON.stringify(fl));
  check(await pg.evaluate(([K,S])=>[K,S].every(id=>document.querySelectorAll(`g.cable[data-id="${id}"] g.flow-rider path.trace-arrow`).length>=1),[K,S]),'moving arrows on each path cable');
  const offs=[];for(let i=0;i<5;i++){offs.push(await pg.evaluate("getComputedStyle(document.querySelector('path.trace-flow')).strokeDashoffset"));await pg.waitForTimeout(130)}
  check(new Set(offs).size>1,'dashes move over time: '+offs.join(','));
  const phase=async()=>pg.evaluate("(()=>{const p=document.querySelector('path.trace-flow');const a=p.getAnimations()[0];const t=a&&a.effect.getComputedTiming();return t&&t.progress!=null?t.progress*900:-1})()");
  const before=await phase();await pg.evaluate('draw()');const after=await phase();
  const diff=Math.min(Math.abs(after-before),900-Math.abs(after-before));
  check(before>=0&&after>=0&&diff<120,'flow phase kept after redraw: '+before+' -> '+after);
  check(await pg.evaluate("sel.kind+':'+sel.id")==='cable:'+K,'cable panel stays open');
  check(!!(await pg.$('.editbox')),'edit box still opens');
  await pg.screenshot({path:path.join(dir,'shot.png')});
  await pg.click('#rowTraceOff');
  check(!(await pg.$('#rowTraceBox')),'off removes the box');
  check(await glow()===0,'off removes the glow');
  await pg.evaluate(r=>select('cable',r),R);
  await pg.click('tr[data-row=\"2\"]');
  await pg.waitForSelector('#rowTraceBox .tr-sum',{timeout:5000});
  check(JSON.stringify(calls[calls.length-1])==='{"view":"before","id":"R2"}','removed slot traces before id: '+JSON.stringify(calls));
  await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
