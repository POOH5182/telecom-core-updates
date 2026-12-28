"""V308 (user: 도면을 축소하면 함체 이름·케이블 규격이 잘 안 보임 -> 함체도 좀 크게, 케이블은 규격만,
마우스를 그 위에 대면 케이블ID도 같이).

- Cable pills on the HTML drawing show only the spec (144C); hovering the cable line or the pill shows
  「144C (케이블ID)」 and leaving returns to the spec.
- Zoomed out, cable pills and 함체 name cards keep their 100% screen size (scaled by drawing units per
  pixel); the 함체 symbol grows to 70% of that. Names that would touch fold into two lines at the first
  「_」 and shrink a little; a cable pill that would cover a 함체 or another pill is hidden.
- At 100% or closer nothing is scaled.
- V316: the purple 「N번」 badge of a traced core keeps its screen size too; traced cables' pills are never hidden.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp


class ZoomLabelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        ids=[b.add_node('TEAEP01%02d_KS0%03dN_288C'%(i,i*7),(i%4)*700,(i//4)*600) for i in range(8)]
        self.k=b.add_cable(ids[0],ids[1],'100000123456','144C','기설')
        b.set_cable_lot_no(self.k,'111')  # V349: pill = 144C =111=
        for a,c in ((1,2),(2,3),(0,4),(4,5),(5,6),(6,7),(1,5)):b.add_cable(ids[a],ids[c],'1000001%05d'%(a*10+c),'288C','기설')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function fixLabels','function labHover',"text=text0(c),","class:'lab-n'",'fixLabelsSoon()','s*.7',"svg.querySelectorAll('g.trace-num').forEach(g=>labScale(g,k))"):
            self.assertIn(mark,page)
        print('PASS page has fixed-size labels, spec-only pills and hover ID')

    def test_browser_zoom(self):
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
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: labels keep their size when zoomed out, hover shows the cable ID')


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
  const texts=await pg.evaluate("[...document.querySelectorAll('g.lab-c text')].map(t=>t.textContent)");
  check(texts.length===8&&texts.every(t=>/^\d+C( =\d+=)?$/.test(t)),'pills show spec only (+ =LOT=): '+texts.join(','));
  check(texts.filter(t=>t==='144C =111=').length===1&&texts.filter(t=>t.includes('=')).length===1,'LOT 111 -> 144C =111=: '+texts.join(','));
  const zoom=z=>pg.evaluate(z=>{const r=svg.getBoundingClientRect();vb.w=r.width*z;vb.h=r.height*z;vb.x=1000-vb.w/2;vb.y=300-vb.h/2;applyView()},z);
  await zoom(1);await pg.waitForTimeout(150);
  check(await pg.evaluate("[...document.querySelectorAll('g.lab-node,g.lab-c')].every(g=>!g.getAttribute('transform'))"),'no scaling at 100%');
  const h1=await pg.evaluate("document.querySelector('g.lab-n rect:nth-child(2)').getBoundingClientRect().height");
  await zoom(3);await pg.waitForTimeout(200);
  const st=await pg.evaluate(()=>{const vis=[...document.querySelectorAll('g.lab-c')].filter(l=>l.style.display!=='none');
    return {pill:vis.map(l=>l.querySelector('rect').getBoundingClientRect().height),vis:vis.length,
      name:[...document.querySelectorAll('g.lab-n rect:nth-child(2)')].map(r=>r.getBoundingClientRect().height),
      two:document.querySelectorAll('g.lab-n tspan').length,
      rects:[...document.querySelectorAll('g.lab-n')].map(g=>g.getBoundingClientRect()).map(r=>[r.left,r.top,r.right,r.bottom])}});
  check(st.vis>0&&st.pill.every(h=>h>18&&h<26),'cable pills keep ~22px when zoomed out: '+st.pill.join(','));
  check(st.name.every(h=>h>h1*0.5),'name cards stay readable: '+st.name.join(',')+' vs '+h1);
  const ov=st.rects.some((a,i)=>st.rects.some((b,j)=>j>i&&!(a[2]<b[0]||b[2]<a[0]||a[3]<b[1]||b[3]<a[1])));
  check(!ov,'name cards do not overlap');
  // hover the visible pill -> full ID, leave -> spec again
  const pos=await pg.evaluate(()=>{const L=[...document.querySelectorAll('g.lab-c')].find(l=>{if(l.style.display==='none')return false;const r=l.getBoundingClientRect(),e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return e&&l.contains(e)});if(!L)return [0,0,''];const r=L.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2,L.dataset.full]});
  await pg.mouse.move(pos[0],pos[1]);await pg.waitForTimeout(150);
  const hv=await pg.evaluate("(document.querySelector('g.lab-c.lab-hover text')||{}).textContent");
  check(hv===pos[2]&&/\(\d+\)/.test(hv),'hover shows spec + cable ID: '+hv);
  await pg.mouse.move(3,790);await pg.waitForTimeout(150);
  check(await pg.evaluate("!document.querySelector('g.lab-c.lab-hover')"),'leave returns to spec');
  // V316: a traced core's purple 「N번」 badge keeps its size too and its cable pill is never hidden
  const tb=await pg.evaluate(()=>{const c=cables[0];traceSet=new Set([c.id]);traceResult={nums:{[c.id]:[3]}};draw();fixLabels();
    const g=document.querySelector('g.trace-num'),L=document.querySelector('g.lab-c[data-cid="'+c.id+'"]');
    return g?{h:g.querySelector('rect').getBoundingClientRect().height,t:g.textContent,shown:L&&L.style.display!=='none'}:null});
  check(tb&&tb.h>20&&tb.h<28&&!tb.shown,'trace badge ~24px when zoomed out, plain spec pill hidden (V561: path pill shows the spec): '+JSON.stringify(tb));
  // V561 (user: 36C 와 36C 몇 번이 같이 나옴): at 100% too, and with 접속 보기 + the cable picked; no path -> the plain pill is back
  const t2=await pg.evaluate(()=>{const c=cables[0];fit();sel={kind:'cable',id:c.id};draw();fixLabels();const L=()=>document.querySelector('g.lab-c[data-cid="'+c.id+'"]');
    const a=L().style.display;traceSet=new Set();traceResult=null;draw();fixLabels();return [a,L().style.display]});
  check(t2[0]==='none'&&t2[1]!=='none','pill hidden while the path pill is on, back after: '+JSON.stringify(t2));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
