"""V553 (user 2026-12-28: 축소하니 케이블이 너무 얇아짐 + 평소에도 좀 굵게 -> 예시 「다」):
cable lines are always at least 8 px on screen (fit and zoomed out), white rim and 신설 dashes scale with them,
highlight bands keep >= 22 px (not fatter), ✕/★ still drawn. Zoomed in, lines grow with the drawing."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import wf
import check_removal_badges as rb


class Source(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for need in ('const CABLE_MIN_PX=8;','function cableWidthFit(svg,k)','cableWidthFit(svg,k);',"class:'cw-line cw-main'","class:'cw-hit'"):
            self.assertIn(need,t,need)
        print('PASS cable min width source')


class Browser(rb.RemovalBadgeBrowser):
    def test_browser(self):
        from check_field_survey import code
        a=code['Store'](self.folder/'after.sqlite3')
        try:self.kn=a.add_cable(self.ga,self.nn,'KN','36C','신설');a.conn.commit()
        finally:a.close()
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'run.js').write_text(JS.replace('__KN__',json.dumps(self.kn)).replace('__K0__',json.dumps(self.k0)),encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=180,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2500:])
        print('PASS browser: cables >= 8 px on screen at every zoom, rim/dash scale, bands not fat, marks kept')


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
  const KN=__KN__,K0=__K0__;
  const shot=async n=>{if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,n)})};
  const meas=()=>pg.evaluate(()=>{const M=world.getScreenCTM(),s=Math.abs(M.a);
    return [...document.querySelectorAll('#world g.cable[data-id]')].map(g=>{const m=g.querySelector(':scope > path.cw-main'),rim=g.querySelector(':scope > path.cw-line:not(.cw-main)'),band=g.querySelector(':scope > path.sel-glow,:scope > path.route-glow');
      return {id:g.dataset.id,main:m?+m.getAttribute('stroke-width')*s:0,rim:rim?+rim.getAttribute('stroke-width')*s:0,da:m&&m.getAttribute('stroke-dasharray'),band:band?+band.getAttribute('stroke-width')*s:null,marks:g.querySelectorAll('g.rm-mark').length}})});
  for(const v of ['before','after']){await pg.evaluate(v=>{select(null,null);setView(v);renderAll();fit()},v);await pg.waitForTimeout(100);
    for(let step=0;step<4;step++){const r=await meas();check(r.length>=3,'cables drawn');
      for(const x of r){check(x.main>=7.9,v+' step '+step+' line >= 8px: '+JSON.stringify(x));check(x.rim>x.main,'white rim wider than line '+JSON.stringify(x))}
      if(step===0)await shot('굵기-'+v+'-맞춤.png');if(step===3)await shot('굵기-'+v+'-축소.png');
      await pg.evaluate(()=>{const b=svg.getBoundingClientRect();for(let i=0;i<3;i++)zoomAt(1.15,b.left+b.width/2,b.top+b.height/2)});await pg.waitForTimeout(80)}}
  // 신설 dashes scale with the line (pattern grows, not a tiny dotted line)
  await pg.evaluate(()=>{setView('after');renderAll();fit();const b=svg.getBoundingClientRect();for(let i=0;i<9;i++)zoomAt(1.15,b.left+b.width/2,b.top+b.height/2)});await pg.waitForTimeout(80);
  const nd=(await meas()).find(x=>x.id===KN);check(nd&&nd.da&&+nd.da.split(' ')[0]>18,'new cable dash grows with width: '+JSON.stringify(nd));
  // selected band: at least 22px, not more than 4x the line
  await pg.evaluate(k=>{setView('before');renderAll();fit();const b=svg.getBoundingClientRect();for(let i=0;i<9;i++)zoomAt(1.15,b.left+b.width/2,b.top+b.height/2);select('cable',k);draw()},K0);await pg.waitForTimeout(80);
  const sb=(await meas()).find(x=>x.id===K0);check(sb&&sb.band>=21.9&&sb.band<=sb.main*4+1,'band >=22px and not fat: '+JSON.stringify(sb));
  // zoomed in: line grows with the drawing
  await pg.evaluate(()=>{select(null,null);draw();fit();const b=svg.getBoundingClientRect();for(let i=0;i<6;i++)zoomAt(1/1.15,b.left+b.width/2,b.top+b.height/2)});await pg.waitForTimeout(80);
  const zi=await meas();check(zi.every(x=>x.main>=8),'zoomed in lines still thick: '+JSON.stringify(zi.map(x=>x.main)));
  await pg.evaluate(()=>{setView('before');renderAll();fit()});await pg.waitForTimeout(80);
  const mk=(await meas()).reduce((a,x)=>a+x.marks,0);check(mk>0,'removal/cut marks still drawn '+JSON.stringify(await meas()));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS cable min width' if r.wasSuccessful() else '::error::cable min width')
    raise SystemExit(0 if r.wasSuccessful() else 1)
