"""V248: 함체 can be dragged anywhere the HTML page shows, also above/left of the
drawing (the old hidden wall at x/y 40 is gone; negative positions are kept).
The old program's canvas scroll area grows to reach such 함체."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp

Store=code['Store']


class FreeMoveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        r=wf.build_branch_test_drawing(Store,self.home/'t','분기예시_1');self.r=r
        self.store=Store(r['path']);self.app=FakeApp(self.store,'before',r['scenario']);self.app.cable_k=''
    def tearDown(self):self.store.close();self.temp.cleanup()

    def node(self,name):return next(n for n in self.store.nodes() if n['name']==name)

    def test_server_keeps_negative(self):
        sa=self.node('사')['id']
        r=self.app.work_view_edit(dict(op='node_move',view='before',node=sa,x=1080,y=-260));self.assertTrue(r['ok'],r)
        self.assertEqual((self.node('사')['x'],self.node('사')['y']),(1080,-260))
        r=self.app.work_view_edit(dict(op='nodes_move',view='before',items=[{'node':sa,'x':-30,'y':5}]));self.assertTrue(r['ok'],r)
        self.assertEqual((self.node('사')['x'],self.node('사')['y']),(-30,5))
        self.assertEqual(wf.work_view_coord(10**9),wf.WORK_VIEW_COORD)
        with self.assertRaises(ValueError):wf.work_view_coord('x')
        app_text=(Path(__file__).resolve().parents[1]/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertNotIn("max(40,round(number('y')))",app_text);self.assertIn('self.world_y0',app_text)
        print('PASS node_move / nodes_move keep positions above and left of 40 (negative ok)')

    def test_browser_drag_up(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T');sa=self.node('사')['id']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d),sa],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: dragging a node far up sends a y below 40 (no hidden wall)')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2],id=process.argv[3];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;if(name==='edit')edits.push(b);
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(name==='edit'?{ok:true,where:'전도면'}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');await pg.waitForTimeout(600);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(300);
  const p=await pg.evaluate(id=>{const n=N[id];const pt=svg.createSVGPoint();pt.x=n.x;pt.y=n.y;const s=pt.matrixTransform(world.getScreenCTM());return {x:s.x,y:s.y,k:world.getScreenCTM().a}},id);
  check(p.y>150,'node on screen: '+JSON.stringify(p));
  await pg.mouse.move(p.x,p.y);await pg.mouse.down();
  for(let i=1;i<=10;i++){await pg.mouse.move(p.x,p.y-i*(p.y-20)/10);await pg.waitForTimeout(20)}
  await pg.mouse.up();await pg.waitForTimeout(400);
  const mv=edits.find(b=>b&&b.op==='node_move');check(mv,'node_move sent: '+JSON.stringify(edits));
  check(mv.y<40,'y below the old wall: '+mv.y);
  const local=await pg.evaluate(id=>N[id].y,id);check(local===mv.y,'drawn where dropped');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():print('::error::free move checks failed');sys.exit(1)
