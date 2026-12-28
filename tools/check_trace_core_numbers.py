"""V506: 규격·N번·신호를 보라 이름표 하나 「● 12C · 1번」 (점 색=신호). V265 (+V340 badge click -> that cable row + signal menu): 코어를 누르면 경로의 케이블마다 그 코어가 몇 번에 있는지 도면에 보라색 「N번」 배지.

Before: 전도면 X1 = K 1번 -> R 3번. After: X1 = K 1번 -> S 5번.
Row click in the cable panel and blinkCore (현황표) both show the badges, in 전도면,
전+후도면 and 후도면, and the view/zoom (svg transform) does not move."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class TraceNumberTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,self.nc,'R','12C','철거')
        put(b,self.k,1,'X1');put(b,self.r,3,'X1')
        b.connect(self.nb,(self.k,1),(self.r,3))
        b.backup_to(self.folder/'after.sqlite3')
        a=self.after=code['Store'](self.folder/'after.sqlite3')
        a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit()
        self.s=a.add_cable(self.nb,self.nc,'S','12C','신설');put(a,self.r,3,'')
        put(a,self.s,5,'X1');a.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=5",(self.s,));a.conn.execute("UPDATE cores SET signal='off' WHERE cable_id=? AND core_index=1",(self.k,));a.conn.commit();a.disconnect(self.nb,self.k,1);a.connect(self.nb,(self.k,1),(self.s,5))
        self.app=FakeApp(self.after,'after',self.folder);self.app.cable_k=self.k

    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def test_trace_value_has_numbers(self):
        before=self.app.work_view_trace({'view':'before','id':'X1'})
        self.assertTrue(before['ok'],before)
        nums=before['value']['nums']
        self.assertEqual(nums.get(str(self.k)) or nums.get(self.k),[1],nums)
        self.assertEqual(nums.get(str(self.r)) or nums.get(self.r),[3],nums)
        after=self.app.work_view_trace({'view':'after','id':'X1'})
        nums=after['value']['nums']
        self.assertEqual(nums.get(str(self.s)) or nums.get(self.s),[5],nums)
        page=self.app.work_view_text(live='T')
        for mark in ('function traceNums','traceNums();',"class:'trace-num'"):
            self.assertIn(mark,page)
        print('PASS trace value lists the core number of every cable on the path')

    def test_browser_badges(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        answers={}
        for v in ('before','during','after'):
            body={'view':v,'id':'X1'};answers[json.dumps(body,sort_keys=True)]=self.app.work_view_trace(body)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__R__',json.dumps(self.r)).replace('__S__',json.dumps(self.s)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('TRACENUM_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['TRACENUM_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: N-number badges on every path cable in all 3 views, screen not moved')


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
  const K=String(__K__),R=String(__R__),S=String(__S__);
  /* V506: one purple pill 「● 12C · 1번」 — compare the number part */
  const badges=()=>pg.evaluate("Object.fromEntries([...document.querySelectorAll('g.trace-num')].map(g=>[g.dataset.cable,g.querySelector('text').textContent.split(' · ').pop()]))");
  const geo=()=>pg.evaluate("document.getElementById('world').getAttribute('transform')||''");
  /* 1) cable panel row click (전+후도면): K 1번, S 5번 */
  await pg.evaluate(k=>{setView('during');select('cable',k)},K);
  const g0=await geo();
  if(!(await pg.$('tr[data-row=\"1\"]'))){console.log('FAIL no row: '+await pg.evaluate("sel.kind+':'+sel.id+' '+document.getElementById('side').innerText.slice(0,400)")+' err '+errors.join('|'));process.exit(1)}
  await pg.click('tr[data-row=\"1\"]');
  await pg.waitForFunction("document.querySelectorAll('g.trace-num').length>0",null,{timeout:5000}).catch(()=>{});
  let b=await badges();
  check(b[K]==='1번'&&b[S]==='5번','during row click badges: '+JSON.stringify(b)+' calls '+JSON.stringify(calls)+' err '+errors.join('|'));
  check(await geo()===g0,'row click keeps the view');
  /* V506: signal = dot colour in the same pill: S 5번 on (after side), K = no 전도면 signal = check (yellow) */
  const sigs=await pg.evaluate("Object.fromEntries([...document.querySelectorAll('g.trace-num')].map(g=>[g.dataset.cable,(g.querySelector('g.trace-sig')||{dataset:{}}).dataset.sig||'']))");
  check(sigs[S]==='on'&&sigs[K]==='check','signal dots (K uses its 전도면 signal here = none): '+JSON.stringify(sigs));
  /* V506: merged pill sits ON the cable name label (covers the spec pill), text has the spec */
  const pos=await pg.evaluate(k=>{const c=cables.find(x=>x.id==k);const [lx,ly]=c.lab||c.mid;const r=document.querySelector(`g.trace-num[data-cable="${k}"] rect`);
    const x=+r.getAttribute('x')+(+r.getAttribute('width'))/2,y=+r.getAttribute('y')+12,t=document.querySelector(`g.trace-num[data-cable="${k}"] text`).textContent,
      fill=document.querySelector(`g.trace-num[data-cable="${k}"] circle`).getAttribute('fill');return {lx,ly,x,y,t,fill}},K);
  check(Math.abs(pos.x-pos.lx)<1&&Math.abs(pos.y-pos.ly)<1&&pos.t==='12C · 1번'&&pos.fill==='#ffd600','one pill on the name, 12C · 1번, yellow dot: '+JSON.stringify(pos));
  check(await pg.evaluate(()=>document.querySelector('g.trace-num title').textContent.includes('신호확인필요'))&&(await pg.evaluate(s=>document.querySelector(`g.trace-num[data-cable="${s}"] title`).textContent.includes('신호 ON'),S)),'hover text says the signal');
  check(await pg.evaluate(s=>document.querySelector(`g.trace-num[data-cable="${s}"] circle`).getAttribute('fill'),S)==='#16a34a','ON = green dot');
  await pg.screenshot({path:path.join(dir,'shot-during.png')});
  await pg.evaluate("document.getElementById('rowTraceOff').click()");
  check(Object.keys(await badges()).length===0,'off removes badges');
  /* 2) 현황표 style blink (blinkCore) in every view, screen stays */
  for(const [v,basis,want] of [['before','before',{[K]:'1번',[R]:'3번'}],['after','after',{[K]:'1번',[S]:'5번'}],['during','after',{[K]:'1번',[S]:'5번'}]]){
    await pg.evaluate(v=>{select(null,null);setView(v)},v);const g1=await geo();
    await pg.evaluate(([b])=>blinkCore('X1',b),[basis]);
    await pg.waitForFunction("document.querySelectorAll('g.trace-num').length>0",null,{timeout:5000}).catch(()=>{});
    b=await badges();
    for(const id of Object.keys(want))check(b[id]===want[id],v+' blink badges: '+JSON.stringify(b));
    if(v==='after'){const sg=await pg.evaluate("Object.fromEntries([...document.querySelectorAll('g.trace-num')].map(g=>[g.dataset.cable,(g.querySelector('g.trace-sig')||{dataset:{}}).dataset.sig||'']))");
      check(sg[K]==='off'&&sg[S]==='on','after view signal dots: '+JSON.stringify(sg));
      check(await pg.evaluate(k=>document.querySelector(`g.trace-num[data-cable="${k}"] circle`).getAttribute('fill'),K)==='#64748b','OFF = gray dot')}
    if(v==='before')check(await pg.evaluate("[...document.querySelectorAll('g.trace-sig')].every(g=>g.dataset.sig==='check')"),'no signal -> yellow check dot');
    check(await pg.evaluate("document.querySelectorAll('g.trace-num path').length")===0,'no separate arrow / number pill');
    check(await geo()===g1,v+' blink keeps the view');
    await pg.screenshot({path:path.join(dir,'shot-'+v+'.png')});
    if(v==='before'){
      /* V340: clicking the purple 「3번」 opens cable R on row 3 with the signal menu, path and view kept */
      await pg.dispatchEvent('g.trace-num[data-cable="'+R+'"]','click');
      const st=await pg.evaluate("({sel:sel.kind+':'+sel.id,editN,row:!!document.querySelector('#side tr.editing[data-row=\\'3\\']'),menu:!!document.querySelector('.sigmenu'),path:traceSet.size,badges:document.querySelectorAll('g.trace-num').length})");
      check(st.sel==='cable:'+R&&st.editN===3&&st.row&&!st.menu&&st.path>0&&st.badges>0,'badge click goes to row 3, no signal menu (V346): '+JSON.stringify(st));
      check(await geo()===g1,'badge click keeps the view');
      await pg.screenshot({path:path.join(dir,'shot-badge-click.png')});
      await pg.evaluate('typeof closeSigMenu==="function"&&closeSigMenu();select(null,null)');
    }
    await pg.evaluate('clearRowTrace();draw()');
  }
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
