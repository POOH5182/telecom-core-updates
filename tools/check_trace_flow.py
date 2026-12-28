"""V412 (user 2026-12-24): 코어 경로 = 깜빡임 대신 「흐르는 점선 + 화살표」.

Path X1: MDF -K-> B -R-> C, R stored from C to B. The purple dashes flow the way the core goes
(class rev when the drawn line runs the other way) and the arrowheads point that way.
A trace with no direction (several cores / cable set only) keeps still dashes and no arrows.
The 「N번」 badges stay.
V440 (user): arrows ride along the line, stay readable when zoomed out, fewer on short screen length.
V418 (user): spread from the clicked cable (both ways from its middle) or clicked 함체; nothing clicked = old rule.
Prints stay ASCII (Windows console)."""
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
            rt=self.app.work_view_route({'view':'before','cable':self.k})
            (d/'route.json').write_text(json.dumps(rt,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__R__',json.dumps(self.r)).replace('__B__',json.dumps(self.nb)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: dashes flow the core way on each cable, arrows point that way, badges kept')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const T=JSON.parse(fs.readFileSync(path.join(dir,'trace.json'),'utf8'));const RT=JSON.parse(fs.readFileSync(path.join(dir,'route.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const n=r.request().url().split('/api/')[1].split('?')[0];r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(n==='trace'?T:n==='route'?RT:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{window.__arw=s=>[...document.querySelectorAll(s+' g.flow-rider')].filter(r=>r.style.display!=='none').map(r=>{const p=r.querySelector('path'),m=p.getCTM();return [p.getAttribute('fill'),Math.round(Math.atan2(m.b,m.a)*180/Math.PI)]})});
  const K=String(__K__),R=String(__R__);
  await pg.evaluate(()=>{setView('before');blinkCore('X1','before')});
  await pg.waitForFunction("document.querySelectorAll('path.trace-flow').length>=2",null,{timeout:5000}).catch(()=>{});
  const st=await pg.evaluate(([K,R])=>{const f=id=>document.querySelector(`g.cable[data-id="${id}"] path.trace-flow`);
    const arr=id=>__arw(`g.cable[data-id="${id}"]`).map(a=>a[1]);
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
  /* V440: arrows ride along the line (animateMotion, rotate auto): the angle of each visible rider = its travel direction */
  const rot=t=>t;
  check(st.ka.length>=1&&st.ka.every(t=>Math.abs(rot(t))<5),'K arrows point to B: '+st.ka.join(' / '));
  check(st.ra.length>=1&&st.ra.every(t=>Math.abs(rot(t)-90)<5),'R arrows point to C: '+st.ra.join(' / '));
  check(st.badges>=2&&st.blink===0,'N-number badges kept, nothing blinks: '+JSON.stringify(st));
  /* V440: riders move along the cable, keep screen size when zoomed out and thin out on short screen length */
  const mv=await pg.evaluate(k=>{const svg=document.getElementById('map');svg.pauseAnimations();const t=svg.getCurrentTime();
    const r=[...document.querySelectorAll(`g.cable[data-id="${k}"] g.flow-rider`)].find(x=>x.style.display!=='none');
    const at=()=>{const b=r.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]};const a=at();svg.setCurrentTime(t+0.05);const b=at();svg.setCurrentTime(t);svg.unpauseAnimations();
    return {a,b,anim:r.querySelector('animateMotion').getAttribute('repeatCount')}},K);
  check(mv.anim==='indefinite'&&Math.hypot(mv.b[0]-mv.a[0],mv.b[1]-mv.a[1])>0.5,'arrows travel along the cable: '+JSON.stringify(mv));
  const z0=await pg.evaluate(k=>({n:__arw(`g.cable[data-id="${k}"]`).length,sc:(document.querySelector(`g.cable[data-id="${k}"] path.trace-arrow`).getAttribute('transform')||'')}),K);
  await pg.evaluate(()=>{vb.x-=vb.w*2.5;vb.y-=vb.h*2.5;vb.w*=6;vb.h*=6;applyView();fixLabels()});
  const z1=await pg.evaluate(k=>({n:__arw(`g.cable[data-id="${k}"]`).length,k:labK,sc:(document.querySelector(`g.cable[data-id="${k}"] path.trace-arrow`).getAttribute('transform')||''),
    b:(()=>{const r=[...document.querySelectorAll(`g.cable[data-id="${k}"] g.flow-rider`)].find(x=>x.style.display!=='none');return r?Math.round(r.getBoundingClientRect().width):0})()}),K);
  const scv=t=>+(/scale\(([\d.]+)\)/.exec(t)||[0,1])[1];
  check(z1.k>1&&scv(z1.sc)>scv(z0.sc)&&z1.n<=z0.n&&(z1.n===0||z1.b>=14),'zoomed out: arrows scale up to stay readable, fewer on short screen length: '+JSON.stringify({z0,z1}));
  await pg.evaluate(()=>{vb.w/=6;vb.h/=6;vb.x+=vb.w*15;vb.y+=vb.h*15;applyView();fixLabels()});
  /* V418: spread from what was clicked. Cable K selected -> K flows from its middle to both ends (2 half lines, 2 arrows
     pointing away from the middle), R runs on from B. 함체 B selected -> K runs back to MDF (arrows left), R on to C. */
  await pg.evaluate(k=>{sel={kind:'cable',id:k};draw()},K);
  const m=await pg.evaluate(([K,R])=>{const q=(id,s)=>[...document.querySelectorAll(`g.cable[data-id="${id}"] ${s}`)];
    return {kMid:q(K,'path.trace-flow.mid').length,kWhole:q(K,'path.trace-flow:not(.mid)').length,ka:__arw(`g.cable[data-id="${K}"]`).map(a=>a[1]),
      rA:__arw(`g.cable[data-id="${R}"]`).map(a=>a[1])}},[K,R]);
  /* V533 (user 2026-12-28): K is the first cable and the core goes on only at B -> K flows one way, MDF -> B (not both ways) */
  check(m.kMid===0&&m.kWhole===1&&m.ka.length>=1,'clicked cable K (cores go on only at B) = one way: '+JSON.stringify(m));
  check(m.ka.every(a=>Math.abs(rot(a))<5),'K arrows run toward B only: '+m.ka.join(' / '));
  check(m.rA.length>=1&&m.rA.every(t=>Math.abs(rot(t)-90)<5),'R runs on from B to C: '+m.rA.join(' / '));
  await pg.evaluate(b=>{sel={kind:'node',id:b};draw()},String(__B__));
  const n2=await pg.evaluate(([K,R])=>({ka:__arw(`g.cable[data-id="${K}"]`).map(a=>a[1]),ra:__arw(`g.cable[data-id="${R}"]`).map(a=>a[1])}),[K,R]);
  check(n2.ka.length>=1&&n2.ka.every(t=>Math.abs(Math.abs(rot(t))-180)<5),'함체 B clicked: K runs back to MDF: '+n2.ka.join(' / '));
  check(n2.ra.length>=1&&n2.ra.every(t=>Math.abs(rot(t)-90)<5),'함체 B clicked: R runs to C: '+n2.ra.join(' / '));
  await pg.evaluate(()=>{sel={kind:null,id:null};draw()});
  /* a cable set with no direction: still dashes, no arrows */
  await pg.evaluate(([K,R])=>{clearRowTrace();traceSet=new Set([K,R]);traceResult=null;draw()},[K,R]);
  const s2=await pg.evaluate("({still:document.querySelectorAll('path.trace-flow.still').length,arrows:document.querySelectorAll('path.trace-arrow').length})");
  check(s2.still===2&&s2.arrows===0,'no direction -> still dashes, no arrows: '+JSON.stringify(s2));
  /* V418: cable click (전체 경로) = route colour flows outward from the clicked cable K (two halves), R from B */
  await pg.evaluate(k=>{clearRowTrace();select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction(k=>route&&route.cable===k,K,{timeout:5000}).catch(()=>{});
  const r1=await pg.evaluate(([K,R])=>({mid:document.querySelectorAll(`g.cable[data-id="${K}"] path.trace-flow.mid`).length,
    ra:__arw(`g.cable[data-id="${R}"]`).map(a=>a[1]),
    glow:document.querySelectorAll('path.route-glow').length,boxes:document.querySelectorAll('g.route-boxes g').length}),[K,R]);
  check(r1.mid===0&&r1.glow>=2&&r1.boxes>0,'cable route: K goes on only at B -> one way (V533), boxes shown: '+JSON.stringify(r1)+' '+errors.join('|'));
  check(r1.ra.length>=1&&r1.ra.every(t=>Math.abs(rot(t)-90)<5),'route: R runs on from B to C: '+r1.ra.join(' / '));
  /* one core picked inside that route: boxes, end pills and the route glow step aside, purple path only */
  await pg.click('tr[data-row="1"]');
  await pg.waitForFunction("traceResult&&routeCore===1",null,{timeout:5000}).catch(()=>{});
  const r2=await pg.evaluate("({only:coreOnly(),boxes:document.querySelectorAll('g.route-boxes').length,glow:document.querySelectorAll('path.route-glow').length,flow:document.querySelectorAll('path.trace-flow').length,badges:document.querySelectorAll('g.trace-num').length})");
  check(r2.only&&r2.boxes===0&&r2.glow===0&&r2.flow>=2&&r2.badges>=2,'single core: no boxes / route glow, purple path + N badges: '+JSON.stringify(r2));
  await pg.keyboard.press('Escape');
  const r3=await pg.evaluate("({boxes:document.querySelectorAll('g.route-boxes g').length,glow:document.querySelectorAll('path.route-glow').length})");
  check(r3.boxes>0&&r3.glow>=2,'Esc back to the cable brings the boxes back: '+JSON.stringify(r3));
  /* box pick at B (K's box): pressed K orange flows from B back to MDF, partner R magenta from B to C */
  const key=await pg.evaluate(([K,R,B])=>{routePick=rbKey(B,K,R);draw();return routePick},[K,R,String(__B__)]);
  await pg.waitForTimeout(200);
  const r4=await pg.evaluate(([K,R])=>{const q=(id,s)=>[...document.querySelectorAll(`g.route-pick-cable ${s}`)].filter(p=>p.previousElementSibling&&p.previousElementSibling.dataset&&p.previousElementSibling.dataset.cable===id||p.dataset.cable===id);
    const arrows=__arw('g.route-pick-cable');
    return {arrows,flows:[...document.querySelectorAll('g.route-pick-cable path.trace-flow')].map(p=>p.getAttribute('stroke'))}},[K,R]);
  const own=await pg.evaluate(()=>traceDark(cableStyle(cables[0]).color)),orange=r4.arrows.filter(a=>Math.abs(Math.abs(rot(a[1]))-180)<5),mag=r4.arrows.filter(a=>Math.abs(rot(a[1])-90)<5);
  check(r4.flows.length>=2&&r4.flows.every(f=>/^#[0-9a-f]{6}$/.test(f))&&r4.flows.includes(own),'box pick = cable own colour (V519) as flowing dashes: '+JSON.stringify(r4));
  check(orange.length>=1,'pressed K flows from B to MDF: '+JSON.stringify(orange)+' '+JSON.stringify(r4));
  check(mag.length>=1&&orange.length+mag.length===r4.arrows.length,'partner R flows from B to C: '+JSON.stringify(mag));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
