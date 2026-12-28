"""V413: 위쪽 메뉴 정리 + 도구 상자를 메뉴 줄 위로도 옮기기 (user request 2026-12-24).
- 「열린 도면: 현장반영 ⇄」 button hidden; 「전체 연결 상자」 -> 「코어연결도 보기」; 「📊 엑셀 도형」 -> 「📊 도면을 엑셀로」.
- Tool box can be dragged over the dark top bar, stays there after reload, and stays inside a smaller window."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp


class TopMenuToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',300,0);b.add_cable(na,nb,'K','12C','기설')
        b.backup_to(self.folder/'after.sqlite3')
        self.after=code['Store'](self.folder/'after.sqlite3')
        self.after.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");self.after.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def test_page_names(self):
        page=self.app.work_view_text(live='T')
        self.assertIn('>접속<span class="ct"> 보기</span></button>',page)  # V544: renamed, moved next to 되돌리기
        self.assertIn('>📊 도면을 엑셀로</button>',page)
        self.assertNotIn('>전체 연결 상자</button>',page)
        self.assertNotIn('>📊 엑셀 도형</button>',page)
        self.assertIn("b.setAttribute('aria-pressed',on?'true':'false')",page)
        print('PASS page: renamed top buttons')

    def test_browser(self):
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
        print('PASS browser: switch button hidden')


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
  const sw=await pg.evaluate("(()=>{const b=document.getElementById('switchKind');return b?getComputedStyle(b).display:'none'})()");
  check(sw==='none','switch button hidden: '+sw);
  // V508: 도구 상자 끌기는 없어짐 (맨 위 줄 작은 단추) — check_tools_drag.py 가 새 모양을 검사
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main()
