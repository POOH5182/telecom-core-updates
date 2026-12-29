"""V602 (user 2026-12-29): 「해당 케이블에서 차수별로 나눠서 코어진행방향」 + 「전체에서 해당 차수 작업경로」.

Drawing: MDF -K- B, at B K 1~2 go on R1 to C, K 3~4 go on R2 to D. X1·X2 = 1차작업, X3·X4 = 2차작업 (core phase).
1. Cable K clicked -> 전체 경로 box has chips 전체 4 · 1차 2 · 2차 2. 1차 -> only K + R1 glow/flow (R2 faded), boxes
   only for 1~2; 전체 -> both again.
2. Nothing picked + bottom 작업차수 bar 2차 -> K and R2 glow with arrows away from MDF (R2 runs B -> D), R1 none.
3. With 2차 picked on the bar, clicking K opens its route already on 2차.
V605 (user 2026-12-30): top 「차수 ▾」 menu picks the same phase (always there; no phase = where to set one), and phases saved
in the 전도면 reach the page even when a 후도면 exists (tags/core phases read from both drawings).
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class PhaseRoute(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);self.nc=b.add_node('C',800,0);self.nd=b.add_node('D',400,400)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r1=b.add_cable(self.nb,self.nc,'R1','12C','기설');self.r2=b.add_cable(self.nb,self.nd,'R2','12C','기설')
        for i in (1,2,3,4):put(b,self.k,i,f'X{i}')
        put(b,self.r1,1,'X1');put(b,self.r1,2,'X2');put(b,self.r2,1,'X3');put(b,self.r2,2,'X4')
        b.connect(self.nb,(self.k,1),(self.r1,1));b.connect(self.nb,(self.k,2),(self.r1,2))
        b.connect(self.nb,(self.k,3),(self.r2,1));b.connect(self.nb,(self.k,4),(self.r2,2));b.conn.commit()
        wf.set_core_phase(b,['X1','X2'],'1차작업');wf.set_core_phase(b,['X3','X4'],'2차작업')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_phase_in_other_drawing(self):
        other=code['Store'](self.folder/'after.sqlite3')
        try:
            other.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");other.conn.commit()
            self.assertEqual(wf.cable_phase_tags(other),{})
            tags=wf.cable_phase_tags_pair(other,self.before)
            self.assertEqual(tags.get(self.r1),['1차작업']);self.assertEqual(tags.get(self.r2),['2차작업'])
            self.assertEqual(sorted(tags.get(self.k)),['1차작업','2차작업'])
            self.assertEqual(wf._work_view_phase_join(other,{'core_id':'X3'},self.before,{'core_id':'X3'}),['2차'])
            self.assertEqual(wf._work_view_phase_join(other,{'core_id':'X3'},None,{'core_id':'X3'}),[])
        finally:other.close()
        print('PASS phases saved in the other drawing still reach the page')

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('id="phTopBtn"','function pickPhase','function cablePhCounts','function setRoutePh','function routeEnds','function phaseFlow','data-rph'):
            self.assertIn(mark,page)
        print('PASS page has phase route code')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            rt=self.app.work_view_route({'view':'before','cable':self.k})
            self.assertTrue(rt.get('ok'),rt)
            (d/'route.json').write_text(json.dumps(rt,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__R1__',json.dumps(self.r1)).replace('__R2__',json.dumps(self.r2)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: cable route by phase chips, whole-drawing phase path with arrows, bar phase carried to cable click')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const RT=JSON.parse(fs.readFileSync(path.join(dir,'route.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const n=r.request().url().split('/api/')[1].split('?')[0];r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(n==='route'?RT:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=String(__K__),R1=String(__R1__),R2=String(__R2__);
  await pg.evaluate(()=>{try{localStorage.removeItem('workview.phase')}catch(e){}phaseF='';setView('before')});
  const st=()=>pg.evaluate(([K,R1,R2])=>{const has=(id,s)=>document.querySelectorAll(`g.cable[data-id="${id}"] ${s}`).length;
    const ang=id=>[...document.querySelectorAll(`g.cable[data-id="${id}"] g.flow-rider`)].filter(r=>r.style.display!=='none').map(r=>{const m=r.querySelector('path').getCTM();return Math.round(Math.atan2(m.b,m.a)*180/Math.PI)});
    const off=id=>document.querySelector(`g.cable[data-id="${id}"]`).classList.contains('route-off');
    return {glow:{K:has(K,'path.route-glow'),R1:has(R1,'path.route-glow'),R2:has(R2,'path.route-glow')},off:{R1:off(R1),R2:off(R2)},
      ang:{K:ang(K),R1:ang(R1),R2:ang(R2)},chips:[...document.querySelectorAll('[data-rph]')].map(b=>b.textContent.replace(/\s+/g,' ').trim()),
      ph:route?route.ph:null,boxes:[...document.querySelectorAll('g.route-boxes text')].map(t=>t.textContent).join('|')}},[K,R1,R2]);
  /* 1. cable K route with phase chips */
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction(k=>route&&route.cable===k,K,{timeout:5000}).catch(()=>{});
  await pg.waitForTimeout(150);
  let s=await st();
  check(s.chips.join(',')==='전체 4,1차 2,2차 2','chips: '+JSON.stringify(s)+' '+errors.join('|'));
  check(s.glow.K&&s.glow.R1&&s.glow.R2,'all phases: K R1 R2 glow: '+JSON.stringify(s));
  await pg.click('[data-rph="1차"]');await pg.waitForTimeout(150);s=await st();
  check(s.ph==='1차'&&s.glow.K&&s.glow.R1&&!s.glow.R2&&s.off.R2&&!s.off.R1,'1차: only K+R1: '+JSON.stringify(s));
  check(s.ang.R1.length>=1&&s.ang.R1.every(a=>Math.abs(a)<5),'1차: R1 arrows B -> C: '+JSON.stringify(s.ang));
  check(!/3|4/.test(s.boxes.replace(/1~2|1, 2/g,'')),'1차: boxes show only numbers 1~2: '+s.boxes);
  await pg.click('[data-rph="2차"]');await pg.waitForTimeout(150);s=await st();
  check(s.ph==='2차'&&s.glow.R2&&!s.glow.R1,'2차: only K+R2: '+JSON.stringify(s));
  await pg.click('[data-rph=""]');await pg.waitForTimeout(150);s=await st();
  check(s.ph===''&&s.glow.R1&&s.glow.R2,'전체 again: '+JSON.stringify(s));
  /* 2. whole drawing: nothing picked, bottom bar 2차 */
  await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');
  await pg.evaluate(()=>{dropRoute();clearRowTrace();sel={kind:null,id:null};draw();renderSide()});
  await pg.click('#phasebar [data-ph="2차"]');await pg.waitForTimeout(150);s=await st();
  check(!s.ph&&s.glow.K&&s.glow.R2&&!s.glow.R1,'bar 2차: K and R2 glow, R1 not: '+JSON.stringify(s)+' '+errors.join('|'));
  check(s.ang.K.length>=1&&s.ang.K.every(a=>Math.abs(a)<5),'bar 2차: K arrows away from MDF: '+JSON.stringify(s.ang));
  check(s.ang.R2.length>=1&&s.ang.R2.every(a=>Math.abs(a-90)<5),'bar 2차: R2 arrows B -> D: '+JSON.stringify(s.ang));
  /* 3. click K with 2차 on the bar -> route on 2차 */
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction(k=>route&&route.cable===k,K,{timeout:5000}).catch(()=>{});await pg.waitForTimeout(150);s=await st();
  check(s.ph==='2차'&&s.glow.R2&&!s.glow.R1,'cable click with bar 2차 = route on 2차: '+JSON.stringify(s));
  await pg.click('#phasebar [data-ph=""]');await pg.waitForTimeout(150);s=await st();
  check(s.ph===''&&s.glow.R1&&s.glow.R2,'bar 전체 -> route all again: '+JSON.stringify(s));
  /* V604: top 「차수 ▾」 menu */
  await pg.evaluate(()=>{dropRoute();clearRowTrace();sel={kind:null,id:null};draw();renderSide()});
  check(await pg.isVisible('#phTopBtn'),'top 차수 button visible');
  await pg.click('#phTopBtn');check(await pg.isVisible('#phMenu'),'menu opens');
  const items=await pg.evaluate(()=>[...document.querySelectorAll('#phMenu [data-tph]')].map(b=>b.textContent.replace(/\s+/g,' ').trim()));
  check(items.join(',').replace(/ /g,'')==='전체모두,1차케이블2개,2차케이블2개','menu items: '+items.join(','));
  await pg.click('#phMenu [data-tph="1차"]');await pg.waitForTimeout(150);s=await st();
  const top=await pg.evaluate(()=>({t:$('phTopBtn').textContent,on:$('phTopBtn').classList.contains('ph-on'),menu:$('phMenu').style.display,bar:[...document.querySelectorAll('#phasebar .chip.on')].map(b=>b.dataset.ph)}));
  check(s.glow.K&&s.glow.R1&&!s.glow.R2&&top.t==='차수: 1차 ▾'&&top.on&&top.menu==='none'&&top.bar[0]==='1차','top menu 1차 = whole 1차 path, bar follows: '+JSON.stringify([s,top]));
  await pg.click('#phTopBtn');await pg.click('#phMenu [data-tph=""]');await pg.waitForTimeout(150);s=await st();
  check(!s.glow.K&&!s.glow.R1&&await pg.evaluate(()=>$('phTopBtn').textContent==='차수 ▾'),'top menu 전체 clears: '+JSON.stringify(s));
  /* no phases at all -> help text, not an empty menu */
  await pg.evaluate(()=>{cables.forEach(c=>c.phases=[]);renderPhaseBar()});
  await pg.click('#phTopBtn');const help=await pg.evaluate(()=>$('phMenu').textContent);
  const noItems=await pg.evaluate(()=>!document.querySelector('#phMenu [data-tph]'));
  check(/아직 없어요/.test(help)&&/작업차수/.test(help)&&noItems,'no phase -> where to set it: '+help);
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
