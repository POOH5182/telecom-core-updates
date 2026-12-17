"""V355: 가운데 도구 상자 - 손잡이(⠿)로 끌어 옮기기, 더블클릭 = 가운데로, – 로 최소화, 다시 펼치기 (user request)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp


class ToolsDragTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('함체 B',300,0);b.add_cable(na,nb,'K','12C','기설')
        b.backup_to(self.folder/'after.sqlite3')
        self.after=code['Store'](self.folder/'after.sqlite3')
        self.after.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");self.after.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def test_page_has_parts(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function bindToolsUi','tb-grip','tb-min','workview.toolsPos','workview.toolsMin'):
            self.assertIn(mark,page)
        print('PASS page has tools grip / minimize parts')

    def test_browser_drag_and_minimize(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('TOOLS_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['TOOLS_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: tools box drags, double-click recentres, minimize/expand, kept after reload')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.waitForSelector('#tools .tb-grip',{timeout:5000});
  const box=()=>pg.evaluate("(()=>{const r=document.getElementById('tools').getBoundingClientRect();return {x:r.left,y:r.top,w:r.width,n:document.querySelectorAll('#tools button[data-t]').length}})()");
  const geo=()=>pg.evaluate("document.getElementById('world').getAttribute('transform')||''");
  const b0=await box(),g0=await geo();
  check(b0.n>=5,'tool buttons shown: '+JSON.stringify(b0));
  const gr=await pg.$('#tools .tb-grip');const gb=await gr.boundingBox();
  await pg.mouse.move(gb.x+gb.width/2,gb.y+gb.height/2);await pg.mouse.down();
  await pg.mouse.move(gb.x+gb.width/2-150,gb.y+gb.height/2+300,{steps:8});await pg.mouse.up();
  const b1=await box();
  check(Math.abs((b1.y-b0.y)-300)<6&&b1.x<b0.x-100,'dragged: '+JSON.stringify([b0,b1]));
  check(await geo()===g0,'drag does not pan the map');
  await pg.screenshot({path:path.join(dir,'shot-moved.png')});
  await pg.evaluate("setTool('hamche')");const b2=await box();
  check(Math.abs(b2.y-b1.y)<2&&Math.abs(b2.x-b1.x)<2,'stays after re-render: '+JSON.stringify([b1,b2]));
  await pg.evaluate("setTool('select')");
  await pg.click('#tools .tb-min');const m=await box();
  check(m.n===0&&await pg.$('#tools .tb-min')!==null,'minimized: '+JSON.stringify(m));
  await pg.screenshot({path:path.join(dir,'shot-min.png')});
  await pg.reload();await pg.waitForSelector('#tools .tb-grip',{timeout:5000});
  const r1=await box();check(r1.n===0&&Math.abs(r1.y-b1.y)<6,'kept after reload: '+JSON.stringify(r1));
  await pg.click('#tools .tb-min');check((await box()).n>=5,'expanded');
  await pg.dblclick('#tools .tb-grip');const c=await box();
  check(Math.abs(c.y-b0.y)<3&&Math.abs((c.x+c.w/2)-(b0.x+b0.w/2))<6,'double-click recentres: '+JSON.stringify([b0,c]));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main()
