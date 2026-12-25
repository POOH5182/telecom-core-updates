"""V448 (user: 전도면현황 크기조절하는데 대각선으로도 조절되게).

- 현황 칸 오른쪽 아래 모서리(.dash-cgrip)를 끌면 넓이와 높이가 함께 바뀐다.
- 놓으면 넓이·높이 둘 다 저장 (prefs dash_width/dash_height + 브라우저).
- 모서리를 두 번 누르면 넓이·높이 둘 다 원래대로.
- 기존 오른쪽 가장자리(넓이)·아래 가장자리(높이) 끌기는 그대로.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp
import check_auto_fix_move as fm


class DashCornerTests(unittest.TestCase):
    def test_page_marks(self):
        with tempfile.TemporaryDirectory() as d:
            b=code['Store'](Path(d)/'b.sqlite3');app=FakeApp(b,'before',Path(d))
            page=app.work_view_text(live='T');b.close()
        for mark in ('class="dash-cgrip"','.dash-cgrip{','cursor:nwse-resize',"closest('.dash-cgrip')",'savePrefs({dash_width:w,dash_height:h})','class="dash-grip"','class="dash-vgrip"'):
            self.assertIn(mark,page)
        print('PASS page: corner grip + old edge grips kept')


class DashCornerBrowser(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_browser_corner(self):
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
        print('PASS browser: corner drag grows width+height, saved, double-click resets both')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];const sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData()||'';if(b.includes('dash_'))sent.push(b);r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  const box=()=>pg.evaluate(()=>{const r=document.getElementById('dash').getBoundingClientRect();return {w:r.width,h:r.height,l:r.left,t:r.top}});
  const b0=await box();
  check(await pg.isVisible('#dashCGrip'),'corner grip visible');
  const cur=await pg.evaluate(()=>getComputedStyle(document.getElementById('dashCGrip')).cursor);
  check(cur==='nwse-resize','diagonal cursor '+cur);
  const g=await pg.locator('#dashCGrip').boundingBox();
  const sx=g.x+g.width/2,sy=g.y+g.height/2;
  await pg.mouse.move(sx,sy);await pg.mouse.down();await pg.mouse.move(sx+60,sy+40,{steps:4});await pg.mouse.move(sx+120,sy+90,{steps:4});await pg.mouse.up();
  await pg.waitForTimeout(200);
  const b1=await box();
  check(b1.w>b0.w+80,'wider '+b0.w+' -> '+b1.w);
  check(b1.h>b0.h+50||b1.h>=b0.h+40,'taller '+b0.h+' -> '+b1.h);
  check(Math.abs(b1.l-b0.l)<2&&Math.abs(b1.t-b0.t)<2,'top-left stays');
  check(sent.some(b=>b.includes('dash_width')&&b.includes('dash_height')),'saved both: '+sent.join('|'));
  check(+(await pg.evaluate("localStorage.getItem('workDashWidth')"))>0&&+(await pg.evaluate("localStorage.getItem('workDashHeight')"))>0,'saved in browser');
  await pg.evaluate(()=>setView('after'));await pg.waitForTimeout(200);await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  const b2=await box();check(Math.abs(b2.w-b1.w)<3&&Math.abs(b2.h-b1.h)<3,'size kept after redraw '+JSON.stringify([b1,b2]));
  await pg.dblclick('#dashCGrip');await pg.waitForTimeout(200);
  const b3=await box();check(Math.abs(b3.w-b0.w)<3,'width reset '+b3.w+' vs '+b0.w);
  check(!(await pg.evaluate(()=>document.getElementById('dash').classList.contains('tall'))),'height reset');
  check(sent.some(b=>b.includes('"dash_width":0')&&b.includes('"dash_height":0')),'reset saved');
  // old edge grips still work
  const e=await pg.locator('#dashGrip').boundingBox();
  await pg.mouse.move(e.x+e.width/2,e.y+e.height/2);await pg.mouse.down();await pg.mouse.move(e.x+e.width/2+70,e.y+e.height/2,{steps:4});await pg.mouse.up();
  const b4=await box();check(b4.w>b3.w+50&&Math.abs(b4.h-b3.h)<3,'right edge = width only');
  check(!errors.length,'page errors: '+errors.join(' | '));
  if(process.env.DASHCORNER_SHOT){await pg.dblclick('#dashGrip');const g2=await pg.locator('#dashCGrip').boundingBox();
    await pg.mouse.move(g2.x+9,g2.y+9);await pg.mouse.down();await pg.mouse.move(g2.x+130,g2.y+120,{steps:6});
    await pg.screenshot({path:process.env.DASHCORNER_SHOT});await pg.mouse.up()}
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
