"""V368 후도면 점검 탭 (전+후도면·후도면): 끊김 · 빠진 말단 · 충돌 · 내역 다름 · 못 넣은 코어 · 아직 안 옮김을
한 목록에 모아 빨간 줄만 보게 함. 전부 0이면 「후도면 점검 통과」. 자동 배치 다시 하고 점검 버튼.
(테스트 데이터는 모두 지어낸 값)"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


def sig(store,cable,n,value):
    store.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


class CheckApp(FakeApp):
    def work_report(self):return {'rows':[]}


class AfterCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.a=b.add_node('국사',0,0);self.m=b.add_node('함체 가',300,0);self.z=b.add_node('함체 나',600,0)
        self.k1=b.add_cable(self.a,self.m,'K-1','12C','기설');self.k2=b.add_cable(self.m,self.z,'K-2','12C','철거')
        put(b,self.k1,1,'C1');put(b,self.k2,1,'C1');b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.m,self.k1,1,self.k2,1))
        sig(b,self.k1,1,'on');sig(b,self.k2,1,'on')
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3');b.close()
        self.app=CheckApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_page_has_tab(self):
        src=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("['acheck','점검'","function acheckGroups()","function acheckPanel()","id=\"acRun\"","acheckToast()"):self.assertIn(needle,src)
        print('PASS page has after-check tab, groups, rerun button, toast')

    def test_browser_groups(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        before=self.app.work_view_text(live='T')
        res=self.app.work_view_edit(dict(op='cable_add',view='during',a=self.m,b=self.z,status='신설',spec='12C',cable_id=''))
        self.assertTrue(res['ok'],res)
        after=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'before.html').write_text(before,encoding='utf-8');(d/'after.html').write_text(after,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: unmoved core listed, after new cable + auto placement check passes')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  for(const [file,expect] of [['before.html','list'],['after.html','pass']]){
    const html=fs.readFileSync(path.join(dir,file),'utf8');
    const pg=await browser.newPage({viewport:{width:1500,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],calls=[];
    pg.on('pageerror',e=>errors.push(String(e)));
    await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
      const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);
      await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(name==='edit'?{ok:false,error:'test stop'}:{ok:true})})});
    await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
    await pg.goto('http://local.test/');
    await pg.evaluate(()=>{setView('after');sideTab='acheck';renderSide()});
    try{await pg.waitForSelector('#acBox',{timeout:5000})}catch(e){console.log('FAIL no box '+file+' errors: '+errors.join(' | ')+' side: '+(await pg.innerText('#side')).slice(0,600));process.exit(1)}
    const t=await pg.innerText('#acBox');
    const tab=await pg.innerText('#side .tabs');
    check(tab.includes('점검'),'tab '+tab);
    if(expect==='list'){check(t.includes('C1')&&t.includes('확인할 줄'),'list: '+t.slice(0,800));
      if(await pg.$('#acRun')){await pg.click('#acRun');await pg.waitForTimeout(300);const e=calls.find(x=>x[0]==='edit');check(e&&e[1].op==='auto_new'&&e[1].what==='run','rerun call '+JSON.stringify(e&&e[1]))}}
    else check(t.includes('점검 통과'),'pass: '+t.slice(0,800));
    check(!errors.length,'page errors: '+errors.join(' | '));
    await pg.close();
  }
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
