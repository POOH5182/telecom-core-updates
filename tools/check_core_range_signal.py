"""V307 (user: 케이블에서 코어 하나 클릭하고 Shift+클릭하면 그 사이 코어가 모두 선택되고
신호를 한번에 바꾸기).

- HTML cable panel: click a core row, then Shift+click another row -> every row between
  them is marked (class rsel), a 「범위 선택」 bar shows N번 ~ M번 and buttons
  신호확인필요 / 신호 ON / 신호 OFF / 보류, and the paths of the chosen cores turn purple.
- V324: clicking the 신호 cell of a row opens a small menu (신호확인필요/ON/OFF/보류) that changes
  that core at once (or the whole range when the row is inside it), without the edit box.
- One button = one edit op core_signals (one undo step) for every chosen number whose
  signal differs.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CoreRangeSignalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('B',300,0);self.nc=b.add_node('C',600,0)
        self.k=b.add_cable(self.na,self.nb,'K','24C','기설')
        self.j=b.add_cable(self.nb,self.nc,'J','24C','기설')
        for n in range(1,13):put(b,self.k,n,'X%d'%n)
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def sig(self,n):
        return str(self.before.core(self.k,n)['signal'] or '')

    def test_batch_signal_one_undo(self):
        r=self.app.work_view_edit({'op':'core_signals','view':'before','cable':self.k,'ns':[3,4,5,6,20],'signal':'on','confirm':True})
        self.assertTrue(r['ok'],r)
        self.assertEqual([self.sig(n) for n in (2,3,4,5,6,7,20)],['','on','on','on','on','','on'])
        self.assertIn('5',str(r['result']))
        # all already ON -> clear error, nothing written
        with self.assertRaises(ValueError):
            self.app.work_view_edit({'op':'core_signals','view':'before','cable':self.k,'ns':[3,4],'signal':'on','confirm':True})
        r=self.app.work_view_edit({'op':'core_signals','view':'before','cable':self.k,'ns':[3,4,5,6,7],'signal':'off','confirm':True})
        self.assertTrue(r['ok'],r)
        self.assertEqual([self.sig(n) for n in (3,7)],['off','off'])
        self.app.work_view_history({'view':'before'})
        self.assertEqual([self.sig(n) for n in (3,4,5,6,7)],['on','on','on','on',''],'one Ctrl+Z undoes the whole range')
        with self.assertRaises(ValueError):
            self.app.work_view_edit({'op':'core_signals','view':'before','cable':self.k,'ns':[],'signal':'on'})
        with self.assertRaises(ValueError):
            self.app.work_view_edit({'op':'core_signals','view':'before','cable':self.k,'ns':[1],'signal':'bogus'})
        print('PASS core_signals sets a range of signals in one undo step')

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function pickRange','function rangeBar','tbody tr.rsel td',"op:'core_signals'",'e.shiftKey&&rAnchor'):
            self.assertIn(mark,page)
        print('PASS page has the Shift+click range selection')

    def test_browser_range(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        probe=subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True)
        if probe.returncode:
            print('SKIP playwright (node) not installed');return
        answers={('X%d'%n):self.app.work_view_trace({'view':'before','id':'X%d'%n}) for n in range(1,13)}
        answers['X5']={'ok':True,'value':{'found':True,'cables':[self.k,self.j]}}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__J__',json.dumps(self.j)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('RANGE_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['RANGE_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: Shift+click selects the range, shows paths, sets signals at once')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answers=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:800}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let res={ok:true};const b=JSON.parse(req.postData()||'{}');
    if(name==='trace')res=answers[b.id]||{ok:false,error:'no answer'};
    if(name==='edit'){edits.push(b);res={ok:true,result:b.ns.length+'개 코어 신호 ON',where:'전도면',scene:null}}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,J=__J__;await pg.evaluate(k=>{setView('before');select('cable',k)},K);
  await pg.click('tr[data-row="3"]');await pg.waitForTimeout(200);
  await pg.click('tr[data-row="8"]',{modifiers:['Shift']});await pg.waitForTimeout(600);
  const rows=await pg.evaluate("[...document.querySelectorAll('#side tbody tr.rsel')].map(t=>+t.dataset.row).join(',')");
  check(rows==='3,4,5,6,7,8','rows 3..8 marked: '+rows);
  check(!(await pg.$('#side>.editbox')),'edit box closed in range mode');
  const bar=await pg.innerText('#rselBar');
  check(bar.includes('3번 ~ 8번')&&bar.includes('6개')&&bar.includes('신호 ON')&&bar.includes('신호 OFF'),'range bar: '+bar);
  const tr=await pg.evaluate(()=>[...traceSet].sort().join(','));
  check(tr.includes(J),'paths of chosen cores purple (J from X5): '+tr);
  await pg.screenshot({path:path.join(dir,'shot.png')});
  await pg.click('#rselBar [data-rsig="on"]');await pg.waitForTimeout(400);
  check(edits.length===1&&edits[0].op==='core_signals'&&edits[0].view==='before'&&edits[0].cable===K&&edits[0].signal==='on'&&edits[0].ns.join(',')==='3,4,5,6,7,8','one batch edit: '+JSON.stringify(edits));
  check(!!(await pg.$('#rselBar')),'range stays after the change');
  /* V324 (user: 신호 칸을 눌러서 바로 신호 바꾸기): inside the range = whole range */
  await pg.click('tr[data-row="5"] td.sigc');await pg.waitForTimeout(150);
  check((await pg.innerText('#sigMenu')).includes('3번~8번 6개'),'signal menu on a range row covers the range');
  await pg.click('#sigMenu [data-sms="off"]');await pg.waitForTimeout(300);
  check(edits.length===2&&edits[1].signal==='off'&&edits[1].ns.join(',')==='3,4,5,6,7,8','range menu edit: '+JSON.stringify(edits[1]));
  check(!(await pg.$('#sigMenu')),'menu closes after a pick');
  // outside the range: just that one core, no edit box
  await pg.keyboard.press('Escape');await pg.waitForTimeout(100);
  await pg.click('tr[data-row="11"] td.sigc');await pg.waitForTimeout(150);
  check(!(await pg.$('#side>.editbox')),'signal cell click does not open the edit box');
  const mt=await pg.innerText('#sigMenu');check(mt.includes('11번')&&mt.includes('신호 ON')&&mt.includes('보류'),'one-core menu: '+mt);
  await pg.keyboard.press('Escape');await pg.waitForTimeout(100);check(!(await pg.$('#sigMenu')),'Esc closes the menu');
  await pg.click('tr[data-row="11"] td.sigc');await pg.waitForTimeout(100);
  await pg.click('#sigMenu [data-sms="on"]');await pg.waitForTimeout(300);
  check(edits.length===3&&edits[2].ns.join(',')==='11'&&edits[2].signal==='on'&&edits[2].view==='before','one-core edit: '+JSON.stringify(edits[2]));
  // Shift+click upward works too
  await pg.click('tr[data-row="10"]');await pg.click('tr[data-row="9"]',{modifiers:['Shift']});await pg.waitForTimeout(200);
  check((await pg.innerText('#rselBar')).includes('9번 ~ 10번'),'upward/next range');
  await pg.keyboard.press('Escape');await pg.waitForTimeout(100);
  check(!(await pg.$('#rselBar'))&&!(await pg.$('#side tbody tr.rsel')),'Esc clears the range');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
