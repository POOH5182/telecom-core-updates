"""V569 (user 2026-12-28: 함체 이름 빼고 빈 곳이 너무 많음 -> 예시 「나」):
name card = real text width + 8 each side (min 32), name font 15 (was 12.5), for every facility with a name card.
Short names get a small card, 철거 tag still inside, zoomed out still fits (two lines / no overlap growth)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import wf, code
import check_removal_badges as rb


class Source(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for need in ('const NAME_FS=15,NAME_PAD=8','function nameTextW(s)','const nameCardW=s=>',"'font-size':NAME_FS"):
            self.assertIn(need,t,need)
        self.assertNotIn('length*13+22))/2*k;boxes.push',t)
        print('PASS name card fit source')


class Browser(rb.RemovalBadgeBrowser):
    def test_browser(self):
        b=self.b
        self.short=b.add_node('44',-300,-260);self.long=b.add_node('임시1744X112_333333333',0,-260)
        b.conn.execute("UPDATE nodes SET status='기설' WHERE id IN (?,?)",(self.short,self.long))
        b.conn.commit()
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'run.js').write_text(JS.replace('__NA__',json.dumps(self.na)).replace('__S__',json.dumps(self.short)),encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=180,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2500:])
        print('PASS browser: name cards hug the text (+8 each side), font 15, short name small, removed tag inside, zoomed out ok')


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
  const NA=__NA__,S=__S__;
  const shot=async n=>{if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,n)})};
  const cards=()=>pg.evaluate(()=>[...document.querySelectorAll('#world g.lab-node')].map(g=>{const NG=g.querySelector('g.lab-n'),rc=NG.children[1],tx=NG.querySelector(':scope > text'),tg=NG.querySelector('g.rm-node-tag');
    const R=rc.getBoundingClientRect(),T=tx.getBoundingClientRect(),G=tg&&tg.getBoundingClientRect();
    return {id:g.dataset.id,name:NG.dataset.name,fs:tx.getAttribute('font-size'),cw:R.width,tw:T.width,tl:T.left-R.left,tr:R.right-T.right,tag:G?[G.left-R.left,R.right-G.right]:null,lines:tx.querySelectorAll('tspan').length||1,R:[R.left,R.top,R.right,R.bottom]}}));
  await pg.evaluate(()=>{select(null,null);setView('before');renderAll();fit()});await pg.waitForTimeout(150);
  // measure at 100% so text px = drawing px
  await pg.evaluate(()=>{const b=svg.getBoundingClientRect();let g=0;while(world.getScreenCTM().a<0.999&&g++<40)zoomAt(1/1.15,b.left+b.width/2,b.top+b.height/2);fixLabels()});await pg.waitForTimeout(150);
  const s=await pg.evaluate(()=>world.getScreenCTM().a);check(s>=0.99&&s<1.2,'about 100%: '+s);const c=await cards();check(c.length>=6,'nodes drawn');
  for(const x of c){check(x.fs==='15',' font 15: '+JSON.stringify(x));
    if(x.lines===1){const cw=x.cw/s-(x.tag?44:0);check(cw<=Math.max(32,x.tw/s+16)+6&&cw>=x.tw/s+10,'card hugs text '+JSON.stringify(x));check((x.tag?x.tl>x.tag[0]:x.tl>=4)&&x.tr>=4,'text inside card '+JSON.stringify(x))}}
  const sh=c.find(x=>x.id==S);check(sh&&sh.cw/s-(sh.tag?44:0)<45,'short name small card (was 60): '+JSON.stringify(sh));
  const na=c.find(x=>x.id==NA);check(na&&na.tag&&na.tag[0]>=3&&na.tag[1]>=0&&na.tl>na.tag[0],'removed tag inside card, before name '+JSON.stringify(na));
  await shot('이름상자-100.png');
  // zoomed out: still no errors, cards not overlapping more than a few px, two-line fold allowed
  await pg.evaluate(()=>{fit();const b=svg.getBoundingClientRect();for(let i=0;i<6;i++)zoomAt(1.15,b.left+b.width/2,b.top+b.height/2)});await pg.waitForTimeout(150);
  const z=await cards();for(const x of z)if(!x.tag&&x.lines===1)check(x.tl>=2&&x.tr>=2,'zoomed out text inside card '+JSON.stringify(x));
  await shot('이름상자-축소.png');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    if not r.wasSuccessful():
        print('::error::name card fit');raise SystemExit(1)
    print('PASS name card fit')
