"""V610 (user 2026-12-31): 「함체사이에 케이블 2조가 지나가는데 케이블이 잘 안보여」「원래는 잘보이는데 도면을 축소하니깐 안보임」 -> 예시안 가안.

Zoomed out, every cable line is kept at least 8px wide on screen but the gap between parallel cables (26 in drawing units)
shrank with the drawing, so 2~3 cables between the same two 함체 merged into one line. Now the gap stays about 14px on
screen (3+ cables: bundle at most 36px, gap at least 9px); at 100% or closer the shapes are exactly as before.
1. Page source: parStep/pgeo/parRedrawSoon present, ppath takes the zoom factor.
2. Browser (when node + playwright exist): 2 and 3 cables between two 함체. Close up: same path as the stored geometry.
   Zoomed out about 6x: neighbouring cables are >= 9px apart on screen in the middle, bundle ends stay inside the 함체
   symbol, zoom back in -> old shapes again. No page errors.
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class ParallelZoom(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',600,0);nc=b.add_node('C',600,500)
        self.two=[b.add_cable(na,nb,'K1','36C','기설'),b.add_cable(na,nb,'K2','12C','기설')]
        self.three=[b.add_cable(nb,nc,f'T{i}','72C','기설') for i in (1,2,3)]
        for k in self.two+self.three:put(b,k,1,'X'+str(k))
        b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for t in ('function parStep(','function pgeo(','function parRedrawSoon(','ppath(a[0],a[1],b[0],b[1],i,n,parK)'):
            self.assertIn(t,page)
        print('PASS page: zoom aware parallel gap code present')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__G__',json.dumps([self.two,self.three])),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: parallel cables keep a screen gap zoomed out, old shapes close up')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  const G=__G__.map(g=>g.map(String));const nd=d=>String(d||'').replace(/-?\d+(\.\d+)?/g,x=>String(Math.round(+x*10)/10));const same=g=>JSON.stringify(g.d.map(nd))===JSON.stringify(g.geo.map(nd));
  const measure=()=>pg.evaluate(G=>{const scr=(p,t)=>{const L=p.getTotalLength(),q=p.getPointAtLength(L*t),M=p.getScreenCTM();return [M.a*q.x+M.c*q.y+M.e,M.b*q.x+M.d*q.y+M.f]};
    const path=id=>document.querySelector(`#world g.cable[data-id="${CSS.escape(id)}"] > path.cw-main`);
    const out={k:labK,parK,groups:[]};
    G.forEach(g=>{const ps=g.map(path);if(ps.some(p=>!p)){out.groups.push(null);return}
      const mids=ps.map(p=>scr(p,.5)),ends=ps.map(p=>scr(p,0)),gaps=[];
      for(let i=1;i<mids.length;i++)gaps.push(Math.hypot(mids[i][0]-mids[i-1][0],mids[i][1]-mids[i-1][1]));
      const na=N[C[g[0]].a],nb=N[C[g[0]].b],A=[na,nb].map(n=>{const M=world.getScreenCTM();return [M.a*n.x+M.e,M.d*n.y+M.f]});
      const endR=Math.max(...ends.map(e=>Math.min(...A.map(a=>Math.hypot(e[0]-a[0],e[1]-a[1])))));
      out.groups.push({gaps,endR,d:ps.map(p=>p.getAttribute('d')),geo:g.map(id=>((C[id].geo||{})[view]||{}).d)})});
    return out},G);
  let m=await measure();
  check(m.parK===1&&m.groups.every(Boolean),'close up start: '+JSON.stringify(m)+' '+errors.join('|'));
  m.groups.forEach((g,i)=>check(same(g),'close up = stored shape '+i+': '+JSON.stringify(g)));
  await pg.evaluate(()=>{const c=[vb.x+vb.w/2,vb.y+vb.h/2];const f=6*vb.w/svg.getBoundingClientRect().width;vb.w*=f;vb.h*=f;vb.x=c[0]-vb.w/2;vb.y=c[1]-vb.h/2;applyView()});
  await pg.waitForTimeout(700);
  m=await measure();
  check(m.k>4&&m.parK>1,'zoomed out: '+JSON.stringify({k:m.k,parK:m.parK}));
  m.groups.forEach((g,i)=>{check(g&&g.gaps.every(x=>x>=9),'gap >= 9px zoomed out '+i+': '+JSON.stringify(g));
    check(g.endR<=26,'ends inside node symbol '+i+': '+JSON.stringify(g))});
  console.log('zoomed gaps',JSON.stringify(m.groups.map(g=>g.gaps.map(x=>+x.toFixed(1)))));
  await pg.evaluate(()=>{fit()});await pg.waitForTimeout(700);
  m=await measure();
  check(m.parK===1,'back close: '+JSON.stringify({k:m.k,parK:m.parK}));
  m.groups.forEach((g,i)=>check(same(g),'back to stored shape '+i));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
