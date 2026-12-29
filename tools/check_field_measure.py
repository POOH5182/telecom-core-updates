"""V371 현장대조 탭 (후도면·전+후도면): 작업 후 현장 신호 측정표를 넣으면 후도면에서 예상한 코어(코어ID + 전도면 신호)와
비교해서 다른 코어만 빨간색 (목록 · 케이블 「측정 다름」 배지 · 코어 줄 태그). 측정표는 도면마다 prefs measures에 저장.
(테스트 데이터는 모두 지어낸 값)"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check_field_survey import code
from check_work_views import FakeApp,put

App=code['App'];G=App.__init__.__globals__


def sig(store,cable,n,value):
    store.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


class CheckApp(FakeApp):
    def work_report(self):return {'rows':[]}


class PrefsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.env=patch.dict(os.environ,TELECOM_APP_HOME=str(self.root));self.env.start();G['_CLOUD_ROOT_HOME']=None
    def tearDown(self):
        self.env.stop();self.temp.cleanup()

    def test_measure_saved_per_drawing(self):
        app=type('A',(),{'work_view_prefs':App.work_view_prefs})()
        v=app.work_view_prefs({'set':{'measure':{'drawing':'D1','text':'케이블ID\t코어번호\nK-1\t1'}}})['value']
        self.assertEqual(v['measures'],{'D1':'케이블ID\t코어번호\nK-1\t1'})
        app.work_view_prefs({'set':{'measure':{'drawing':'D2','text':'x'}}})
        v=app.work_view_prefs({'set':{'measure':{'drawing':'D1','text':''}}})['value']
        self.assertEqual(v['measures'],{'D2':'x'})
        print('PASS measure table saved per drawing, empty text removes it')


class MeasureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.a=b.add_node('국사',0,0);self.m=b.add_node('함체 가',300,0)
        self.k1=b.add_cable(self.a,self.m,'K-1','12C','기설')
        put(b,self.k1,1,'C1');put(b,self.k1,2,'C2');sig(b,self.k1,1,'on');sig(b,self.k1,2,'off')
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3');b.close()
        self.app=CheckApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_page_has_tab(self):
        src=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("['measure','현장대조'","function msParse(","function msCompare()","function msPanel()","id=\"msRun\"","ms-badge","measure:{drawing"):self.assertIn(needle,src)
        print('PASS page has measure tab, parser, compare, badge, saving')

    def test_browser_compare(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        html=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(html,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: list and grid tables compared, only different cores red, badge + core row tag, saved')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
  const pg=await browser.newPage({viewport:{width:1500,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(name==='prefs'?{ok:true,value:{}}:name==='edit'?{ok:false,error:'test stop'}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(300);
  await pg.evaluate(()=>{setView('after');sideTab='measure';renderSide()});
  await pg.waitForSelector('#msBox',{timeout:5000});
  check((await pg.innerText('#side .tabs')).includes('현장대조'),'tab');
  const list=['케이블ID\t코어번호\t코어ID\t신호','K-1\t1\tC1\tON','K-1\t2\tC2\tON','K-1\t3\t\tX','K-1\t4\tC9\t','K-77\t1\tC1\tON'].join('\n');
  await pg.fill('#msText',list);await pg.click('#msRun');await pg.waitForTimeout(200);
  let t=await pg.innerText('#msBox');
  check(t.includes('예상과 다른 코어 3개'),'bad count: '+t.slice(0,900));
  check(t.includes('신호 있음 (예상 OFF)')&&t.includes('후도면은 빈 코어인데 코어ID가 있어요')&&t.includes('후도면에 이 케이블이 없어요'),'reasons: '+t.slice(0,1200));
  check(!t.includes('K-1) 1번 '),'ok row hidden in 다름 filter: '+t.slice(0,1200));
  check(await pg.$('.ms-badge'),'map badge');
  const bt=await pg.$eval('.ms-badge',e=>e.textContent);check(bt.includes('측정 다름 2'),'badge text '+bt);
  const save=calls.find(c=>c[0]==='prefs'&&c[1]&&c[1].set&&c[1].set.measure);check(save&&save[1].set.measure.text.includes('K-77'),'saved '+JSON.stringify(save));
  await pg.click('#msBox [data-mr="0"]');await pg.waitForTimeout(200);
  t=await pg.innerText('#side');check(t.includes('측정 다름'),'core row tag: '+t.slice(0,1500));
  /* 표로 만들기 모양 */
  await pg.evaluate(()=>{sideTab='measure';sel={kind:null,id:null};renderSide()});
  const grid=['코어ID\t코어명\tK-1/12C','C1\t\t1','C9\t\t2'].join('\n');
  await pg.fill('#msText',grid);await pg.click('#msRun');await pg.waitForTimeout(200);
  t=await pg.innerText('#msBox');
  check(t.includes('예상과 다른 코어 1개')&&t.includes('코어ID 다름'),'grid: '+t.slice(0,900));
  /* 예상 ON 인데 측정 안 한 번호 */
  await pg.fill('#msText',['케이블ID\t코어번호\t신호','K-1\t2\tOFF'].join('\n'));await pg.click('#msRun');await pg.waitForTimeout(200);
  t=await pg.innerText('#msBox');check(t.includes('✅')&&/측정 안 함\s*1/.test(t),'miss: '+t.slice(0,900));
  check(!(await pg.$('.ms-badge')),'badge gone when all match');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
