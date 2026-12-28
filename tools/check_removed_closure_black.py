"""V557 (user 2026-12-28: 함체를 철거로 하면 테두리 검정 -> 예시 4번 「다」):
a 함체 set to 철거 = black ring, black X, grey inside, black bar on the name card and a black 「철거」 tag
in front of the name (전도면 and 전+후도면; 전+후도면 keeps its dashed ring). Other 함체 stay blue.
The tag stays inside the name card when zoomed out."""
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
        for need in ("const RM_NODE_V={outline:'#0f172a',fill:'#d1d5db'}",'const isRemovedClosure=n=>',"class:'rm-node-tag'","tt.textContent='철거'"):
            self.assertIn(need,t,need)
        print('PASS removed closure black source')


class Browser(rb.RemovalBadgeBrowser):
    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'run.js').write_text(JS.replace('__NA__',json.dumps(self.na)).replace('__GA__',json.dumps(self.ga)),encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=180,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2500:])
        print('PASS browser: removed closure black ring/X/bar + tag, others blue, dashed in during, tag inside card zoomed out')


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
  const NA=__NA__,GA=__GA__;
  const shot=async n=>{if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,n)})};
  const look=id=>pg.evaluate(id=>{const g=document.querySelector(`#world g.lab-node[data-id="${CSS.escape(String(id))}"]`);if(!g)return null;
    const ring=[...g.querySelectorAll(':scope > circle')].find(c=>c.getAttribute('stroke-width')==='7'),x=g.querySelector(':scope > path'),NG=g.querySelector('g.lab-n');
    const bar=[...NG.querySelectorAll(':scope > rect')].find(r=>r.getAttribute('height')==='4'),tag=NG.querySelector('g.rm-node-tag');
    const cr=NG.querySelector(':scope > rect:nth-of-type(2)').getBoundingClientRect(),tr=tag&&tag.getBoundingClientRect();
    return {ring:ring&&ring.getAttribute('stroke'),fill:ring&&ring.getAttribute('fill'),dash:ring&&ring.getAttribute('stroke-dasharray'),x:x&&x.getAttribute('stroke'),bar:bar&&bar.getAttribute('fill'),
      tag:tag&&tag.textContent,inside:!tr||tr.left>=cr.left-0.5&&tr.right<=cr.right+0.5&&tr.top>=cr.top-0.5&&tr.bottom<=cr.bottom+0.5,name:NG.querySelector(':scope > text').textContent}},id);
  for(const v of ['before','during']){
    await pg.evaluate(v=>{select(null,null);setView(v);renderAll();fit()},v);await pg.waitForTimeout(100);
    const a=await look(NA),b=await look(GA);
    check(a&&a.ring==='#0f172a'&&a.x==='#0f172a'&&a.fill==='#d1d5db'&&a.bar==='#0f172a'&&a.tag==='철거'&&a.name==='NA'&&a.inside,v+' removed closure black + tag: '+JSON.stringify(a));
    check(b&&b.ring!=='#0f172a'&&b.x!=='#0f172a'&&b.bar!=='#0f172a'&&!b.tag,v+' normal closure not black: '+JSON.stringify(b));
    check(v==='during'?!!a.dash:!a.dash,v+' dash rule kept: '+JSON.stringify(a));
    await shot('철거함체-'+v+'.png');
    await pg.evaluate(()=>{const b=svg.getBoundingClientRect();for(let i=0;i<8;i++)zoomAt(1.15,b.left+b.width/2,b.top+b.height/2)});await pg.waitForTimeout(100);
    const z=await look(NA);check(z&&z.inside,v+' zoomed out tag inside card: '+JSON.stringify(z));
    if(v==='before')await shot('철거함체-before-축소.png')}
  await pg.evaluate(()=>{setView('after');renderAll();fit()});await pg.waitForTimeout(100);
  check(!(await look(NA)),'after view: removed closure hidden');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    if not r.wasSuccessful():
        print('::error::removed closure black');raise SystemExit(1)
    print('PASS removed closure black')
