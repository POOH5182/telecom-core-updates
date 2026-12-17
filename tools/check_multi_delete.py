"""V310 (user: 함체같은것 여러개 선택하고 동시에 지워지게).
HTML 작업도면: Ctrl/Shift로 고른 함체 여러 개 -> Delete (또는 「N개 지우기」) -> edit op delete_many:
every chosen node + its cables go in ONE undo step; Ctrl+Z (history undo) brings all of them back."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp

Store=code['Store']


class MultiDeleteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        r=wf.build_branch_test_drawing(Store,self.home/'t','분기예시_1')
        self.store=Store(r['path']);self.app=FakeApp(self.store,'before',r['scenario']);self.app.cable_k=''
    def tearDown(self):self.store.close();self.temp.cleanup()

    def counts(self):
        q=lambda t:self.store.conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
        return q('nodes'),q('cables'),q('splices')

    def test_server_delete_many_and_undo(self):
        ids=[n['id'] for n in self.store.nodes()][1:4];before=self.counts()
        gone=set(c['id'] for k in ids for c in self.store.node_cables(k))
        r=self.app.work_view_edit(dict(op='delete_many',view='before',ids=ids+[ids[0]]));self.assertTrue(r['ok'],r)
        self.assertTrue(all(not self.store.node(k) for k in ids),'all chosen nodes gone')
        self.assertTrue(all(not self.store.cable(c) for c in gone),'their cables gone')
        after=self.counts();self.assertEqual(after[0],before[0]-3);self.assertEqual(after[1],before[1]-len(gone))
        h=self.app.work_view_history({'view':'before'});self.assertIn('실행취소',h['result'])
        self.assertEqual(self.counts(),before,'one Ctrl+Z restores every node, cable and splice')
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='delete_many',view='before',ids=[]))
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='delete_many',view='before',ids=[ids[0],'NOPE']))
        self.assertEqual(self.counts(),before,'a missing id deletes nothing')
        print('PASS delete_many: chosen nodes + cables in one step, one undo restores all, bad ids refused')

    def test_browser_ctrl_click_delete(self):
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
        print('PASS browser: click + Ctrl+click 3 -> Delete asks once and sends delete_many with 3 ids; button too')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2],ids=process.argv.slice(3);const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[],dialogs=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;if(name==='edit')edits.push(b);
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(name==='edit'?{ok:true,where:'전도면'}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>{dialogs.push(d.message());d.accept()});
  await pg.goto('http://local.test/');await pg.waitForTimeout(600);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(300);
  const at=id=>pg.evaluate(id=>{const n=N[id];const pt=svg.createSVGPoint();pt.x=n.x;pt.y=n.y;const s=pt.matrixTransform(world.getScreenCTM());return {x:s.x,y:s.y}},id);
  const P=[];for(const id of ids)P.push(await at(id));
  await pg.mouse.click(P[0].x,P[0].y);await pg.waitForTimeout(200);
  for(const i of [1,2]){await pg.keyboard.down('Control');await pg.mouse.click(P[i].x,P[i].y);await pg.keyboard.up('Control');await pg.waitForTimeout(200)}
  check(await pg.evaluate(()=>msel.size)===3,'3 selected');
  check(await pg.evaluate(()=>!!document.getElementById('mselDel')),'「3개 지우기」 button shown');
  await pg.keyboard.press('Delete');await pg.waitForTimeout(400);
  check(dialogs.length===1&&dialogs[0].includes('3개'),'one confirm naming 3: '+JSON.stringify(dialogs));
  const d=edits.find(b=>b&&b.op==='delete_many');check(d&&d.ids.length===3&&ids.every(i=>d.ids.includes(i)),'delete_many with 3 ids: '+JSON.stringify(edits));
  check(!edits.some(b=>b&&b.op==='delete'),'no single deletes');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():print('::error::multi delete checks failed');sys.exit(1)
