"""V412 (user 2026-12-24): 코어 경로 = 깜빡임 대신 「흐르는 점선 + 화살표」.

Path X1: MDF -K-> B -R-> C, R stored from C to B. The purple dashes flow the way the core goes
(class rev when the drawn line runs the other way) and the arrowheads point that way.
A trace with no direction (several cores / cable set only) keeps still dashes and no arrows.
The 「N번」 badges stay. Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class TraceFlow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);self.nc=b.add_node('C',400,400)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nc,self.nb,'R','12C','기설')
        put(b,self.k,1,'X1');put(b,self.r,2,'X1');b.connect(self.nb,(self.k,1),(self.r,2));b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function traceDirs','function traceFlow','@keyframes traceFlow','.trace-flow.rev{animation-direction:reverse}','tDirs[c.id]'):
            self.assertIn(mark,page)
        self.assertNotIn('.trace-blink{animation',page)
        print('PASS page has flowing path code, no blinking path')

    def test_browser_direction(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        tr=self.app.work_view_trace({'view':'before','id':'X1'})
        self.assertTrue(tr['ok'] and tr['value']['found'],tr)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'trace.json').write_text(json.dumps(tr,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__R__',json.dumps(self.r)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: dashes flow the core way on each cable, arrows point that way, badges kept')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const T=JSON.parse(fs.readFileSync(path.join(dir,'trace.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const n=r.request().url().split('/api/')[1].split('?')[0];r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(n==='trace'?T:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=String(__K__),R=String(__R__);
  await pg.evaluate(()=>{setView('before');blinkCore('X1','before')});
  await pg.waitForFunction("document.querySelectorAll('path.trace-flow').length>=2",null,{timeout:5000}).catch(()=>{});
  const st=await pg.evaluate(([K,R])=>{const f=id=>document.querySelector(`g.cable[data-id="${id}"] path.trace-flow`);
    const arr=id=>[...document.querySelectorAll(`g.cable[data-id="${id}"] path.trace-arrow`)].map(p=>p.getAttribute('transform'));
    return {k:f(K)&&f(K).getAttribute('class'),r:f(R)&&f(R).getAttribute('class'),ka:arr(K),ra:arr(R),
      kAnim:f(K)&&getComputedStyle(f(K)).animationName,rDir:f(R)&&getComputedStyle(f(R)).animationDirection,
      badges:document.querySelectorAll('g.trace-num').length,blink:document.querySelectorAll('.trace-blink').length}},[K,R]);
  /* the class follows the drawn line: rev exactly when the line starts away from the node the core comes from */
  const geo=await pg.evaluate(([K,R])=>{const f=id=>document.querySelector(`g.cable[data-id="${id}"] path.trace-flow`);
    const st=id=>{const p=f(id).getPointAtLength(0);return [Math.round(p.x),Math.round(p.y)]};return {k0:st(K),r0:st(R)}},[K,R]);
  const kRev=!(geo.k0[0]===0&&geo.k0[1]===0),rRev=!(geo.r0[0]===400&&geo.r0[1]===0);
  check(st.k===(kRev?'trace-flow rev':'trace-flow')&&st.kAnim==='traceFlow','K flows MDF -> B: '+JSON.stringify(st)+' '+JSON.stringify(geo)+' '+errors.join('|'));
  check(st.r===(rRev?'trace-flow rev':'trace-flow')&&st.rDir===(rRev?'reverse':'normal'),'R flows B -> C: '+JSON.stringify(st)+' '+JSON.stringify(geo));
  /* K goes MDF(0,0) -> B(400,0): arrows point right (rotate ~0); R goes B(400,0) -> C(400,400): arrows point down (~90) */
  const rot=t=>+(/rotate\(([-\d.e]+)\)/.exec(t)||[0,NaN])[1];
  check(st.ka.length===2&&st.ka.every(t=>Math.abs(rot(t))<5),'K arrows point to B: '+st.ka.join(' / '));
  check(st.ra.length===2&&st.ra.every(t=>Math.abs(rot(t)-90)<5),'R arrows point to C: '+st.ra.join(' / '));
  check(st.badges>=2&&st.blink===0,'N-number badges kept, nothing blinks: '+JSON.stringify(st));
  /* a cable set with no direction: still dashes, no arrows */
  await pg.evaluate(([K,R])=>{clearRowTrace();traceSet=new Set([K,R]);traceResult=null;draw()},[K,R]);
  const s2=await pg.evaluate("({still:document.querySelectorAll('path.trace-flow.still').length,arrows:document.querySelectorAll('path.trace-arrow').length})");
  check(s2.still===2&&s2.arrows===0,'no direction -> still dashes, no arrows: '+JSON.stringify(s2));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
