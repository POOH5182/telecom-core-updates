"""V398 (user: 함체와 함체 사이 간격이 너무 좁으면 케이블 규격이 나타나지 않음. 그렇다고 이질적으로 튀어나오는 건 싫음).

- A cable pill that would sit on a 함체 (symbol or name card), an 철거 X / 절단 ★ or another pill is not hidden at once:
  it slides along its own cable, then gets a little smaller (80%, 66%) and slides again, then sits just beside the line.
- Same pill (same colours/shape); never smaller than 66% of the normal screen size.
- Pills that already have room stay exactly where they were.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp


class TightCableLabelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        ids=[b.add_node('A0',0,0)];x=0
        for i,g in enumerate((110,140,170,200,420)):
            x+=g;ids.append(b.add_node('N%d'%(i+1),x,0))
            b.add_cable(ids[-2],ids[-1],'10000%d'%i,('12C','36C','72C','144C','288C')[i],'기설')
        v1=b.add_node('V1',0,300);v2=b.add_node('V2',0,420);v3=b.add_node('V3',130,520)
        b.add_cable(v1,v2,'200001','144C','기설');b.add_cable(v2,v3,'200002','72C','기설')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function labSpot','function labPlace',"class:'rm-mark'",'[1,.8,.66]','const spot=M&&labSpot('):
            self.assertIn(mark,page)
        print('PASS page slides/shrinks tight cable pills instead of hiding them')

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:]);print(r.stdout.strip().splitlines()[-2])
        print('PASS browser: tight cable pills stay visible, off nodes and each other')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:800}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  const zoom=z=>pg.evaluate(z=>{const r=svg.getBoundingClientRect();vb.w=r.width*z;vb.h=r.height*z;vb.x=500-vb.w/2;vb.y=260-vb.h/2;applyView();fixLabels()},z);
  const state=()=>pg.evaluate(()=>{
    const R=b=>[b.left,b.top,b.right,b.bottom],ov=(a,b)=>!(a[2]<=b[0]+1||b[2]<=a[0]+1||a[3]<=b[1]+1||b[3]<=a[1]+1);
    const obs=[];document.querySelectorAll('g.lab-node').forEach(g=>{const c=[...g.querySelectorAll(':scope>circle,:scope>polygon')].filter(e=>e.getAttribute('fill')!=='#0e1a2f');
      c.forEach(e=>obs.push(R(e.getBoundingClientRect())));const n=g.querySelector('g.lab-n');if(n)obs.push(R(n.getBoundingClientRect()))});
    const labs=[...document.querySelectorAll('g.lab-c')].map(l=>({t:l.dataset.short,hid:l.style.display==='none',tr:l.getAttribute('transform')||'',b:R(l.querySelector('rect').getBoundingClientRect())}));
    const vis=labs.filter(l=>!l.hid);
    return {hidden:labs.filter(l=>l.hid).map(l=>l.t),onNode:vis.filter(l=>obs.some(o=>ov(l.b,o))).map(l=>l.t),
      pillPill:vis.some((a,i)=>vis.some((b,j)=>j>i&&ov(a.b,b.b))),minH:Math.min(...vis.map(l=>l.b[3]-l.b[1])),
      wide:(labs.find(l=>l.t==='288C')||{}).tr,home:(()=>{const l=[...document.querySelectorAll('g.lab-c')].find(l=>l.dataset.short==='288C');return 'translate('+l.dataset.x+' '+l.dataset.y+')'})()}});
  await zoom(1);await pg.waitForTimeout(150);
  let s=await state();
  check(s.hidden.length===0,'100%: no pill hidden: '+s.hidden);
  check(s.onNode.length===0,'100%: no pill under a 함체: '+s.onNode);
  check(!s.wide,'pill with room is not moved: '+s.wide);
  for(const z of [1.6,2.5]){await zoom(z);await pg.waitForTimeout(150);s=await state();
    check(s.hidden.length===0,z+': no pill hidden: '+s.hidden);
    check(s.onNode.length===0,z+': no pill on a 함체: '+s.onNode);
    check(!s.pillPill,z+': pills do not overlap');
    check(s.minH>=22*0.66-1,z+': pills stay readable (>=66%): '+s.minH);
    check(s.wide.startsWith(s.home+' scale('),z+': roomy pill keeps its place: '+s.wide+' vs '+s.home);}
  // names: one touching pair no longer shrinks every name; the lone N5 card keeps full size, touching ones >= 80%
  const nm=await pg.evaluate(()=>{const o={};document.querySelectorAll('g.lab-n').forEach(g=>{o[g.dataset.name]=g.querySelector('rect:nth-child(2)').getBoundingClientRect().height});return o});
  check(nm.N5>=25,'lone name card keeps its full size: '+JSON.stringify(nm));
  check(Object.values(nm).every(h=>h>=26*0.8-1),'touching names stay >= 80%: '+JSON.stringify(nm));
  // speed: a big drawing still re-places labels quickly
  const ms=await pg.evaluate(()=>{const t=performance.now();for(let i=0;i<5;i++)fixLabels();return (performance.now()-t)/5});
  console.log('fixLabels ms',ms.toFixed(1));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
