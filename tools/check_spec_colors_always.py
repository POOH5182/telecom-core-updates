"""V541 (user 2026-12-28): 케이블은 상태와 상관없이 항상 규격 색 — 12C 이하 빨강, 36C 이하 파랑, 72C 이하 초록, 144C 이하 분홍, 288C 이하 갈색.
Line and spec pill, every state (기설·절단·철거·신설·옮긴 절단), 전도면·후도면·실시간 작업, zoomed out too.
The old 「색: 상태별」 switch is gone and a saved color_mode 'role' is ignored."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put

EXPECT={'12C':'#e53935','36C':'#1e63d6','72C':'#2e9d4a','144C':'#e8559a','288C':'#8d5a2b'}


class Source(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for need in ("const colorMode='spec';","lc=on?TRACE_C.pill:specColor(c)","const SPEC_C=[[12,'#e53935','12C 이하'],[36,'#1e63d6','36C 이하'],[72,'#2e9d4a','72C 이하'],[144,'#e8559a','144C 이하'],[288,'#8d5a2b','288C 이하']];"):
            self.assertIn(need,t,need)
        for gone in ('id="lgColor"',"colorMode=prefs","savePrefs({color_mode"):
            self.assertNotIn(gone,t,gone)
        print('PASS spec colours source')


class Browser(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.cab={}
        x=0
        prev=b.add_node('S0',0,0)
        for i,(spec,role) in enumerate([('12C','기설'),('36C','기설'),('72C','기설'),('144C','기설'),('288C','기설'),('12C','절단'),('72C','절단'),('36C','철거'),('144C','철거')]):
            n=b.add_node(f'S{i+1}',(i+1)*320,0);self.cab[(spec,role)]=b.add_cable(prev,n,f'K{i}',spec,role);prev=n
        self.far=b.add_node('FAR',320,400);self.far2=b.add_node('FAR2',960,400)
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3')
        try:
            a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
            self.cab[('72C','신설')]=a.add_cable(self.far,self.far2,'KN1','72C','신설')
            self.cab[('288C','신설')]=a.add_cable(self.far2,prev,'KN2','288C','신설');a.conn.commit()
        finally:a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        cabs={f'{s}/{r}':cid for (s,r),cid in self.cab.items()}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'run.js').write_text(JS.replace('__CABS__',json.dumps(cabs)).replace('__EXP__',json.dumps(EXPECT)),encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=180,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2500:])
        print('PASS browser: every state and size = spec colour (line + pill), 3 views, zoomed out, saved role mode ignored')


JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1600,height:900},deviceScaleFactor:Number(process.env.RM_DPR||1)});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  // the saved preference still says 상태별 (old switch): it must be ignored
  await pg.route('**/api/**',r=>{const u=r.request().url();if(u.endsWith('/api/prefs'))return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:{color_mode:'role'}})});
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(300);
  const CABS=__CABS__,EXP=__EXP__;
  check(await pg.evaluate(()=>colorMode)==='spec','colour mode stays spec after loading prefs role');
  const look=v=>pg.evaluate(([v,CABS])=>{select(null,null);setView(v);renderAll();const out={};
    for(const k in CABS){const id=CABS[k],g=document.querySelector(`g.cable[data-id="${id}"]`);if(!g)continue;
      const st=cableStyle(C[id]),paths=[...g.querySelectorAll(':scope > path')],line=paths.find(p=>+p.getAttribute('stroke-width')===st.w&&p.getAttribute('stroke')!=='#fff'&&p.getAttribute('stroke')!=='transparent');
      const L=document.querySelector(`g.lab-c[data-cid="${id}"] rect`);out[k]={line:line&&line.getAttribute('stroke'),pill:L&&L.getAttribute('fill'),role:C[id].role}}
    return out},[v,CABS]);
  const verify=(v,o,tag)=>{let n=0;for(const k in o){const spec=k.split('/')[0],e=EXP[spec];n++;
      check(o[k].line===e,tag+' '+v+' '+k+' line '+o[k].line+' expected '+e);check(o[k].pill===e,tag+' '+v+' '+k+' pill '+o[k].pill+' expected '+e)}return n};
  const shot=async n=>{if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,n)})};
  const seen={};
  for(const v of ['before','after','during']){await pg.evaluate(()=>fit());const o=await look(v);const n=verify(v,o,'fit');seen[v]=Object.keys(o);check(n>=4,v+' cables shown: '+n);await shot('색-'+v+'.png');
    // zoomed out: still the same colours
    await pg.evaluate(()=>{const b=svg.getBoundingClientRect();for(let i=0;i<5;i++)zoomAt(1.15,b.left+b.width/2,b.top+b.height/2)});await pg.waitForTimeout(100);
    verify(v,await pg.evaluate(([CABS])=>{const out={};for(const k in CABS){const id=CABS[k],g=document.querySelector(`g.cable[data-id="${id}"]`);if(!g)continue;const st=cableStyle(C[id]);
      const line=[...g.querySelectorAll(':scope > path')].find(p=>+p.getAttribute('stroke-width')===st.w&&p.getAttribute('stroke')!=='#fff'&&p.getAttribute('stroke')!=='transparent');
      const L=document.querySelector(`g.lab-c[data-cid="${id}"] rect`);out[k]={line:line&&line.getAttribute('stroke'),pill:L&&L.getAttribute('fill')}}return out},[CABS]),'zoomed-out')}
  check(seen.before.includes('12C/절단')&&seen.before.includes('36C/철거'),'before shows cut + removed: '+seen.before);
  check(seen.after.some(k=>k.endsWith('/신설')),'after shows new cables: '+seen.after);
  const lg=await pg.evaluate(()=>{setLegendOpen(true);return {tog:!!document.getElementById('lgColor'),txt:document.getElementById('legend').textContent}});
  check(!lg.tog&&lg.txt.includes('12C 이하')&&lg.txt.includes('288C 이하'),'legend: no 상태별 switch, size colours listed: '+JSON.stringify(lg));
  await shot('색-범례.png');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS spec colours always' if r.wasSuccessful() else '::error::spec colours always')
    raise SystemExit(0 if r.wasSuccessful() else 1)
