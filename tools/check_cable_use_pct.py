"""V391 (user 2026-12-23): 케이블을 누르면 「사용 코어」에 몇 %인지도 보인다.
코어내역에 (ER)이나 해지가 있는 코어, 신호없음(OFF) 코어는 사용 코어에서 뺀다
(신호확인필요=빈칸은 사용으로 셈). 케이블 이름·규격·사용 코어 머리 상자는 위에 고정되고
아래(코어 목록 등)만 스크롤된다."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CableUsePctTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0)
        self.k=b.add_cable(self.na,self.nb,'K','48C','기설')
        for n in range(1,21):put(b,self.k,n,'X%d'%n)
        sets={1:('A국 (ER)',''),2:('B국(er)',''),3:('C국 해지',''),4:('D국(해지)',''),5:('E국','off'),6:('F국','on'),7:('G국','')}
        for n,(d,sg) in sets.items():
            b.conn.execute('UPDATE cores SET detail=?,signal=? WHERE cable_id=? AND core_index=?',(d,sg,self.k,n))
        b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function usedCount(c,all)','function usePct(u,n)','USE_ER=/\\(\\s*ER\\s*\\)/i','USE_CANCEL=/해지/',
                     ".side>.side-h.cable-h{position:sticky;top:0","--cabh"):
            self.assertIn(mark,page)
        print('PASS use-core percent and sticky cable header marks')

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('PCT_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['PCT_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: 15/48 (31.3%), ER/cancel/OFF excluded, header stays on top')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:700}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__;await pg.evaluate(k=>{setView('before');select('cable',k)},K);
  const meta=await pg.innerText('#side .cable-h .meta');
  check(meta.includes('15 / 48')&&meta.includes('(31.3%)'),'used 15 of 48 with percent: '+meta);
  check(meta.includes('(ER) 2')&&meta.includes('해지 2')&&meta.includes('신호없음 1'),'excluded counts shown: '+meta);
  await pg.evaluate("document.getElementById('side').scrollTop=99999");await pg.waitForTimeout(100);
  const st=await pg.evaluate(()=>{const s=document.getElementById('side'),h=s.querySelector(':scope>.cable-h').getBoundingClientRect(),r=s.getBoundingClientRect();return {sc:s.scrollTop,top:h.top-r.top}});
  check(st.sc>0&&Math.abs(st.top)<2,'header stays on top while the panel scrolls: '+JSON.stringify(st));
  await pg.evaluate("document.getElementById('side').scrollTop=0;document.querySelector('#side tr[data-row=\"10\"]').scrollIntoView({block:'center'})");
  await pg.click('tr[data-row="10"]');await pg.waitForTimeout(200);
  await pg.evaluate("document.getElementById('side').scrollTop=99999");await pg.waitForTimeout(100);
  const ov=await pg.evaluate(()=>{const h=document.querySelector('#side>.cable-h').getBoundingClientRect(),b=document.getElementById('selCore').getBoundingClientRect();return b.top>=h.bottom-1});
  check(ov,'selected core bar sits below the fixed header');
  await pg.evaluate("document.getElementById('side').scrollTop=0");
  await pg.screenshot({path:path.join(dir,'shot.png')});
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
