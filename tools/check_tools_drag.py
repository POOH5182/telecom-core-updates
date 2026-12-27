"""V508 (user 2026-12-27): 떠 있던 도구 상자(V355 끌기·최소화)를 없애고 맨 위 줄에 작은 만들기 단추.
선택·+함체·+RN·+가입자·+케이블은 맨 위 줄, 전체 잠금·격자·자를 케이블·현장선번 덮어쓰기·파일 넣기는 ☰ 더보기.
지금 쓰는 도구·켜진 모드는 도면 위 작은 줄(#toolHint)에 보이고 거기서 끔. 좁은 창에서도 맨 위 줄이 겹치지 않음."""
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
        for mark in ('const TOOL_SHORT=','function renderToolHint','id="toolHint"','id="mmToolBtns"','<div class="tools top-tools" id="tools"'):
            self.assertIn(mark,page)
        for gone in ('function bindToolsUi','tb-grip','workview.toolsMin','id="tbMore"','class="float tools"'):
            self.assertNotIn(gone,page)
        bar=page[page.index('<header class="top">'):page.index('<div class="more-menu"')]
        self.assertNotIn('id="fileIn"',bar,'파일 넣기 moved to the menu')
        menu=page[page.index('<div class="more-menu"'):page.index('</header>')]
        self.assertIn('id="fileIn"',menu)
        print('PASS page: small make buttons in top bar, floating box gone, file-in button in menu')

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
        print('PASS browser: top bar tools, hint line, menu tools, narrow window no overlap')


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
  await pg.waitForSelector('#tools button[data-t]',{timeout:5000});
  await pg.evaluate(()=>{localStorage.clear();setView('before')});await pg.waitForTimeout(150);
  const hdr=await pg.evaluate("document.querySelector('header.top').getBoundingClientRect()");
  const tb=await pg.evaluate("(()=>{const r=document.getElementById('tools').getBoundingClientRect(),v=document.getElementById('views').getBoundingClientRect();return {t:r.top,b:r.bottom,l:r.left,vr:v.right,n:document.querySelectorAll('#tools button[data-t]').length,txt:document.getElementById('tools').innerText}})()");
  check(tb.n===5&&tb.t>=hdr.top&&tb.b<=hdr.bottom&&tb.l>=tb.vr,'5 buttons in the top bar after views: '+JSON.stringify([tb,hdr]));
  for(const w of ['선택','함체','RN','가입자','케이블'])check(tb.txt.includes(w),'label '+w+': '+tb.txt);
  check(!(await pg.isVisible('#toolHint')),'no hint while selecting');
  check(!(await pg.isVisible('#fileIn')),'파일 넣기 not on the top bar');
  // make tool: lit + hint with 그만
  await pg.click('#tools [data-t="hamche"]');await pg.waitForTimeout(80);
  check(await pg.$eval('#tools [data-t="hamche"]',e=>e.classList.contains('on')),'함체 lit');
  const h=await pg.innerText('#toolHint');check(h.includes('함체')&&h.includes('그만'),'hint: '+h);
  await pg.click('#thTool');await pg.waitForTimeout(80);
  check(await pg.evaluate(()=>tool==='select')&&!(await pg.isVisible('#toolHint')),'그만 = back to select');
  await pg.keyboard.press('Alt+3');await pg.waitForTimeout(80);
  check(await pg.$eval('#tools [data-t="sub"]',e=>e.classList.contains('on')),'Alt+3 lights 가입자');
  await pg.keyboard.press('Escape');await pg.waitForTimeout(80);check(await pg.evaluate(()=>tool==='select'),'Esc back to select');
  // menu: 도구 + 파일 넣기
  await pg.click('#moreBtn');
  for(const id of ['#fileIn','#allLock','#gridBtn','#cutBtn','#owBtn'])check(await pg.isVisible(id),'menu has '+id);
  await pg.click('#owBtn');await pg.waitForTimeout(80);
  check(!(await pg.isVisible('#moreMenu')),'menu closes after a tool');
  check((await pg.innerText('#toolHint')).includes('덮어쓰기'),'overwrite shown on the hint');
  await pg.click('#thOw');await pg.waitForTimeout(80);
  check(await pg.evaluate(()=>!overwriteOn)&&!(await pg.isVisible('#toolHint')),'turned off from the hint');
  await pg.evaluate(()=>setView('after'));await pg.waitForTimeout(80);await pg.click('#moreBtn');
  check(!(await pg.$('#owBtn'))&&!(await pg.$('#cutBtn'))&&await pg.isVisible('#allLock'),'후도면: no overwrite/cut');
  await pg.keyboard.press('Escape');
  await pg.screenshot({path:path.join(dir,'shot-wide.png')});
  // narrow window: top bar items do not overlap
  for(const w of [1100,900]){await pg.setViewportSize({width:w,height:700});await pg.waitForTimeout(150);
    const ov=await pg.evaluate(()=>{const ids=['views','tools','q','moreBtn'],rs=ids.map(i=>{const e=i==='q'?document.querySelector('header.top .search'):document.getElementById(i);return e.getBoundingClientRect()});
      for(let i=0;i<rs.length;i++)for(let j=i+1;j<rs.length;j++){const a=rs[i],b=rs[j];if(a.width&&b.width&&a.left<b.right-1&&a.right>b.left+1&&a.top<b.bottom-1&&a.bottom>b.top+1)return ids[i]+'/'+ids[j]}
      return rs.some(r=>r.right>window.innerWidth+1)?'off screen':''});
    check(!ov,'no overlap at '+w+': '+ov);await pg.screenshot({path:path.join(dir,'shot-'+w+'.png')})}
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main()
