"""V293 (user: 함체 하나 집고 Ctrl 누르고 다른 거 하나 집으면 다수 선택).
HTML 작업도면: click one 함체, Ctrl+click others -> all selected (Ctrl+click again removes one),
dragging one of them moves the whole group (one nodes_move), a plain click on empty floor clears."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp

Store=code['Store']


class CtrlMultiSelectTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        r=wf.build_branch_test_drawing(Store,self.home/'t','분기예시_1')
        self.store=Store(r['path']);self.app=FakeApp(self.store,'before',r['scenario']);self.app.cable_k=''
    def tearDown(self):self.store.close();self.temp.cleanup()

    def test_page_text(self):
        page=self.app.work_view_text(live='T')
        self.assertIn('e.shiftKey||e.ctrlKey||e.metaKey',page)
        self.assertIn("['Ctrl+클릭','함체를 하나씩 더하기",page)
        print('PASS page: Ctrl+click toggles multi-select, shown in shortcut help')

    def test_browser_ctrl_click(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T');ids=[n['id'] for n in self.store.nodes()][:3]
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d),*ids],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: click + Ctrl+click selects 3, Ctrl+click removes, drag moves group, floor click clears')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2],ids=process.argv.slice(3);const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;if(name==='edit')edits.push(b);
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(name==='edit'?{ok:true,where:'작업전'}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');await pg.waitForTimeout(600);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(300);
  const at=id=>pg.evaluate(id=>{const n=N[id];const pt=svg.createSVGPoint();pt.x=n.x;pt.y=n.y;const s=pt.matrixTransform(world.getScreenCTM());return {x:s.x,y:s.y}},id);
  const P=[];for(const id of ids)P.push(await at(id));
  const st=()=>pg.evaluate(()=>({m:[...msel].sort(),k:sel.kind,id:sel.id}));
  await pg.mouse.click(P[0].x,P[0].y);await pg.waitForTimeout(200);
  let s=await st();check(s.k==='node'&&s.id===ids[0],'first click selects one: '+JSON.stringify(s));
  await pg.keyboard.down('Control');await pg.mouse.click(P[1].x,P[1].y);await pg.keyboard.up('Control');await pg.waitForTimeout(200);
  s=await st();check(s.m.length===2&&s.m.includes(ids[0])&&s.m.includes(ids[1]),'Ctrl+click adds second (and keeps first): '+JSON.stringify(s));
  await pg.keyboard.down('Control');await pg.mouse.click(P[2].x,P[2].y);await pg.keyboard.up('Control');await pg.waitForTimeout(200);
  s=await st();check(s.m.length===3,'Ctrl+click adds third: '+JSON.stringify(s));
  const chip=await pg.evaluate(()=>document.body.innerText.includes('3개 선택'));check(chip,'「3개 선택」 chip shown');
  await pg.keyboard.down('Control');await pg.mouse.click(P[2].x,P[2].y);await pg.keyboard.up('Control');await pg.waitForTimeout(200);
  s=await st();check(s.m.length===2&&!s.m.includes(ids[2]),'Ctrl+click again removes: '+JSON.stringify(s));
  await pg.keyboard.down('Control');await pg.mouse.click(P[2].x,P[2].y);await pg.keyboard.up('Control');await pg.waitForTimeout(200);
  P[0]=await at(ids[0]);await pg.mouse.move(P[0].x,P[0].y);await pg.mouse.down();
  for(let i=1;i<=8;i++){await pg.mouse.move(P[0].x+i*8,P[0].y+i*5);await pg.waitForTimeout(20)}
  await pg.mouse.up();await pg.waitForTimeout(400);
  const mv=edits.find(b=>b&&b.op==='nodes_move');check(mv&&mv.items.length===3,'group drag sends nodes_move with 3: '+JSON.stringify(edits));
  await pg.waitForTimeout(400);
  const fl=await pg.evaluate(()=>{const r=svg.getBoundingClientRect();for(let y=r.top+40;y<r.bottom-40;y+=23)for(let x=r.left+380;x<r.right-40;x+=29){const t=document.elementFromPoint(x,y);if(t&&(t===svg||t.id==='world'||t.parentNode&&t.parentNode.id==='world'))return {x,y,t:t.tagName}}return null});
  if(!fl){const r=await pg.evaluate(()=>{const r=svg.getBoundingClientRect();const t=document.elementFromPoint(r.right-200,r.bottom-200);return t.outerHTML.slice(0,200)+' / '+t.parentNode.tagName+'#'+t.parentNode.id});check(false,'found empty floor '+r)}
  await pg.mouse.click(fl.x,fl.y);await pg.waitForTimeout(200);
  s=await st();check(s.m.length===0,'plain floor click clears: '+JSON.stringify(s));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():print('::error::ctrl multi-select checks failed');sys.exit(1)
