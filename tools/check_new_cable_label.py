"""V539 (user 2026-12-28): 신설 케이블 = 기설과 같은 규격 색 (점선은 그대로), 규격 이름표 = 「신설 12C」 (경로 이름표 「신설 12C · 1번」도)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
import check_removal_badges as rb


class Source(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for need in ("function newTag(c){return roleOf(c)==='신설'&&!movedCut(c)?'신설 ':''}","return newTag(c)+(c.spec||cableName(c))+lot}",
                     "text=text0(c),","spec=text0(c),num=traceNumText(list);","rr==='철거'||rr==='신설'?specColor(c):ROLE_C[rr]",
                     "if(r==='신설')return {color:specColor(c),dash:NEW_DASH,cap:'butt',w:6,op:1}"):
            self.assertIn(need,t,need)
        self.assertNotIn("color:'#f59e0b',dash:NEW_DASH",t)
        print('PASS new cable label source')


class Browser(rb.RemovalBadgeBrowser):
    def test_browser(self):
        a=code['Store'](self.folder/'after.sqlite3')
        try:self.kn=a.add_cable(self.ga,self.nn,'KN','36C','신설');a.conn.commit()
        finally:a.close()
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8');(d/'run.js').write_text(JS.replace('__KN__',json.dumps(self.kn)),encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: new cable spec colour (dashed) + label with prefix, both colour modes')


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
  const KN=__KN__;
  for(const v of ['after','during'])for(const mode of ['spec','role']){
    const r=await pg.evaluate(([id,v,mode])=>{colorMode=mode;select(null,null);setView(v);renderAll();const c=C[id];if(!c)return null;
      const g=document.querySelector(`g.cable[data-id="${id}"]`),L=document.querySelector(`g.lab-c[data-cid="${id}"]`);
      const line=g&&[...g.querySelectorAll('path')].find(p=>p.getAttribute('stroke-dasharray')==='18 10');
      return {line:line&&line.getAttribute('stroke'),pill:L&&L.querySelector('rect').getAttribute('fill'),text:L&&L.querySelector('text').textContent,spec:specColor(c)}},[KN,v,mode]);
    check(r,'new cable shown in '+v);
    check(r.line===r.spec&&r.pill===r.spec,v+'/'+mode+': new cable line + pill = spec colour, dashed: '+JSON.stringify(r));
    check(r.text==='신설 36C','label text: '+JSON.stringify(r));
    if(process.env.RM_SHOT&&mode==='spec')await pg.screenshot({path:path.join(process.env.RM_SHOT,'new-'+v+'.png')});
  }
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS new cable label' if r.wasSuccessful() else '::error::new cable label')
    raise SystemExit(0 if r.wasSuccessful() else 1)
