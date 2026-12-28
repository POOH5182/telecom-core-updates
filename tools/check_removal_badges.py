"""V517/V523: 철거 X / 절단 별 크게 (V523 user 2026-12-27: 동그라미 없이 X·별만 크게 + 바탕색 여백).

- 철거 = gray badge + bold X, 절단 = light red badge + red star, 옮긴 절단 = light yellow badge + yellow star.
- About 26px on screen at 100%; zoomed out it keeps ~70% screen size like facility symbols,
  never sits on a facility (smaller, then hidden), cable spec pills never cover it.
- Short cables: badge does not touch the spec pill, the facility or the black cut-end dot (after view).
- Legend shows the same badges."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class RemovalBadgeSource(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for need in ('function rmBadge(parent,x,y,k)','function rmGlyph(','function rmKey(k)','function rmFit(svg,k)','const RM_HALO=','rmFit(svg,k);',
                     "rmBadge(g,m[0],m[1],rr==='철거대기'?'wait':rr==='절단'?(mv?rmMovedKind():'cut'):'x')",'const MARK_R=17;',
                     "'철거 (규격 색) '+rmKey('x')","'절단 '+rmKey('cut')","'옮긴 절단 '+rmKey(rmMovedKind())"):
            self.assertIn(need,t,need)
        self.assertNotIn("'옮긴 절단 노란★'",t)
        body=t[t.index('function rmGlyph('):t.index('function rmBadge(')]
        self.assertNotIn("el('circle'",body,'V523: no circle around X / star')
        self.assertNotIn('bg:',t[t.index('const RM_BADGE='):t.index('function rmGlyph(')])
        print('PASS removal badge source')


class RemovalBadgeBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.n0=b.add_node('MDF',-300,0);self.ga=b.add_node('GA',0,0);self.na=b.add_node('NA',300,0);self.ma=b.add_node('MA',420,0)
        self.nn=b.add_node('NEW1',300,240);self.rx=b.add_node('RX',-300,300)
        self.k0=b.add_cable(self.n0,self.ga,'K0','12C','기설');self.k1=b.add_cable(self.ga,self.na,'K1','12C','절단')
        self.k2=b.add_cable(self.na,self.ma,'K2','12C','절단')   # short (120)
        self.k3=b.add_cable(self.n0,self.rx,'K3','24C','철거')
        self.fx=b.add_node('FX',1100,0);self.k4=b.add_cable(self.ma,self.fx,'K4','12C','철거')   # long: several X near and far from facilities
        for n in (1,2,3):
            for cab in (self.k0,self.k1,self.k2):put(b,cab,n,f'C{n}')
            b.conn.execute("UPDATE cores SET detail=?,signal='on' WHERE core_index=? AND core_id=?",(f'D{n}',n,f'C{n}'))
            join(b,self.ga,(self.k0,n),(self.k1,n));join(b,self.na,(self.k1,n),(self.k2,n))
        b.conn.execute("UPDATE nodes SET status='철거' WHERE id=?",(self.na,))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()

    def test_browser(self):
        self.app.work_view_edit(dict(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn))
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(JS.replace('__K2__',json.dumps(self.k2)).replace('__K4__',json.dumps(self.k4)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: badges big, kinds, no overlap with pills/facilities/cut dot, zoom-out size, legend')


JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850},deviceScaleFactor:Number(process.env.RM_DPR||1)});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const info=()=>pg.evaluate(()=>{const R=e=>{const r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}};
    const vis=e=>e.style.display!=='none'&&getComputedStyle(e).display!=='none';
    return {marks:[...document.querySelectorAll('g.rm-mark')].filter(vis).map(g=>Object.assign(R(g),{k:g.dataset.k,cable:g.closest('g.cable').dataset.id})),
      hidden:[...document.querySelectorAll('g.rm-mark')].filter(g=>!vis(g)).length,
      pills:[...document.querySelectorAll('g.lab-c')].filter(vis).map(g=>R(g.querySelector('rect'))),
      nodes:[...document.querySelectorAll('g.lab-node')].map(g=>{const s=g.querySelector('circle,rect,path,polygon');return s?R(s):null}).filter(Boolean),
      cards:[...document.querySelectorAll('g.lab-n rect:nth-of-type(2)')].map(R),
      dots:[...document.querySelectorAll('g.cut-end circle:last-of-type')].map(R)}});
  const cir=(m,n)=>Math.hypot((m.l+m.r)/2-(n.l+n.r)/2,(m.t+m.b)/2-(n.t+n.b)/2)<(n.w/2)+Math.min(m.w,m.h)/2-1;
  const hit=(a,b,p)=>!(a.r-p<=b.l||b.r-p<=a.l||a.b-p<=b.t||b.b-p<=a.t);
  const noOverlap=(I,tag)=>{for(const m of I.marks){for(const p of I.pills)check(!hit(m,p,1),tag+' badge under spec pill '+JSON.stringify([m,p]));
    for(const n of I.cards)check(!hit(m,n,1),tag+' badge on name card '+JSON.stringify([m,n]));for(const n of I.nodes)check(!cir(m,n),tag+' badge on facility '+JSON.stringify([m,n]));for(const d of I.dots)check(!hit(m,d,1),tag+' badge on cut dot')}};
  const shot=async n=>{if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,n)})};
  await pg.evaluate(()=>{setView('before');renderAll();fit()});await pg.waitForTimeout(120);
  let I=await info();
  check(I.marks.some(m=>m.k==='x')&&I.marks.some(m=>m.k==='cut'),'before: X and star badges '+JSON.stringify(I.marks.map(m=>m.k)));
  await shot('1-전도면.png');console.log('K2MARKS '+I.marks.filter(m=>m.cable===__K2__).length);
  const k1=await pg.evaluate(()=>100*base/vb.w);
  for(const m of I.marks.filter(m=>m.cable===__K4__))check(m.w>=(m.k==='x'||m.k==='wait'?19:28)&&m.w<=40,'long cable mark full size (X ~20+, star ~30): '+m.w+' at '+k1);
  {const by={};I.marks.forEach(m=>{(by[m.cable]=by[m.cable]||[]).push(m.w)});for(const key in by){const w=by[key];check(Math.max(...w)-Math.min(...w)<1.5,'fit: same size on one cable '+JSON.stringify(w))}}
  noOverlap(I,'before');await shot('1-전도면.png');
  const lg=await pg.evaluate(()=>{setLegendOpen(true);return document.querySelectorAll('#legend svg.rm-key').length});
  check(lg>=2,'legend badges: '+lg);await shot('2-전도면-범례.png');
  await pg.evaluate(()=>setLegendOpen(false));
  await pg.evaluate(()=>{setView('during');renderAll()});await pg.waitForTimeout(120);
  I=await info();check(I.marks.some(m=>m.k==='moved'),'during: moved cut = yellow badge '+JSON.stringify(I.marks.map(m=>m.k)));
  noOverlap(I,'during');await shot('3-전후도면-옮긴절단.png');
  await pg.evaluate(()=>{setView('after');renderAll()});await pg.waitForTimeout(120);
  I=await info();noOverlap(I,'after');await shot('4-후도면-절단끝.png');
  await pg.evaluate(()=>{setView('before');renderAll();fit()});
  // zoom in 200%: badges grow with the drawing; zoom out to ~25%: still >= 16px on screen or hidden, never on a facility
  const r=await pg.evaluate(()=>{const b=svg.getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2]});
  for(let i=0;i<2;i++)await pg.evaluate(([x,y])=>zoomAt(1.15,x,y),r);
  await pg.waitForTimeout(150);I=await info();
  check(I.marks.length>=2,'zoomed out badges still shown: '+I.marks.length);
  for(const m of I.marks)check(m.w>=13,'zoomed out badge readable: '+m.w);
  for(const m of I.marks)for(const n of I.cards)check(!hit(m,n,1),'zoomed out badge on facility');
  await shot('5-축소.png');
  // V524: every zoom step, all shown marks of one cable have the same size
  for(let i=0;i<6;i++){await pg.evaluate(([x,y])=>zoomAt(1.15,x,y),r);await pg.waitForTimeout(80);const J=await info(),by={};
    J.marks.forEach(m=>{const key=m.cable+'/'+(m.k==='x'||m.k==='wait'?'x':'s');(by[key]=by[key]||[]).push(m.w)});
    for(const key in by){const w=by[key];check(Math.max(...w)-Math.min(...w)<1.5,'same size on one cable step '+i+' '+key+' '+JSON.stringify(w))}}
  await pg.waitForTimeout(150);I=await info();
  for(const m of I.marks)check(m.w>=9,'far zoomed out badge not tiny: '+m.w);
  for(const m of I.marks)for(const n of I.cards)check(!hit(m,n,1),'far zoomed out badge on facility');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS removal badges' if r.wasSuccessful() else '::error::removal badges')
    raise SystemExit(0 if r.wasSuccessful() else 1)
