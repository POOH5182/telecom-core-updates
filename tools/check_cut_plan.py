"""V367 자를 케이블 고르기 + 절단 판정 (HTML 「✂ 자를 케이블」 도구, 「절단 판정」 탭).

- 「✂ 자를 케이블」 켜고 케이블을 누르면 기설 -> 절단 -> 철거 -> 기설 (op cable_cut, 전도면·후도면 둘 다)
- 판정: 신호 ON·확인필요 코어 = 절단 케이블을 지나면 절단절체, 철거만이면 코어절체; OFF = 그냥 절단; 예외
- 후도면 신설 케이블에 같은 코어ID가 있으면 배치됨, 아니면 아직
(테스트 데이터는 모두 지어낸 값)"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow'] if 'workflow' in code else code['App'].__init__.__globals__['workflow']


def sig(store,cable,n,value):
    store.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


class CutApp(FakeApp):
    def work_report(self):return {'rows':[]}


class CutPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.a=b.add_node('국사',0,0);self.m=b.add_node('함체 가',300,0);self.z=b.add_node('함체 나',600,0)
        self.k1=b.add_cable(self.a,self.m,'K-1','12C','기설');self.k2=b.add_cable(self.m,self.z,'K-2','12C','기설')
        for n,cid in ((1,'C1'),(2,'C2'),(3,'C3'),(4,'C4')):put(b,self.k1,n,cid);put(b,self.k2,n,cid)
        sig(b,self.k1,1,'on');sig(b,self.k2,1,'on');sig(b,self.k1,2,'off');sig(b,self.k2,2,'off');sig(b,self.k2,4,'exception')
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3');b.close()
        self.app=CutApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def cut(self,cables,status):
        res=self.app.work_view_edit(dict(op='cable_cut',view='before',cables=cables,status=status));self.assertTrue(res['ok'],res);return res

    def rows(self,scene=None):
        scene=scene or self.app.work_view_scene()
        return {r['id']:r for r in scene['cut']['rows']},scene

    def test_cycle_and_judge(self):
        rows,scene=self.rows()
        self.assertEqual(rows,{},'nothing cut yet')
        self.cut([self.k2],'철거')
        rows,scene=self.rows()
        self.assertEqual(rows['C1']['judge'],'코어절체');self.assertEqual(rows['C1']['sig'],'on')
        self.assertEqual(rows['C2']['judge'],'그냥 절단');self.assertEqual(rows['C3']['sig'],'chk');self.assertEqual(rows['C3']['judge'],'코어절체')
        self.assertEqual(rows['C4']['judge'],'예외')
        self.assertFalse(rows['C1']['placed'])
        k=scene['cut']['counts'];self.assertEqual((k['move'],k['transfer'],k['cut'],k['off'],k['exc'],k['wait']),(2,2,0,1,1,2))
        self.cut([self.k2],'절단')
        rows,scene=self.rows()
        self.assertEqual(rows['C1']['judge'],'절단절체');self.assertEqual(scene['cut']['counts']['cut'],2)
        st=scene['cut']['cables'][0];self.assertEqual((st['used'],st['on'],st['off'],st['move']),(4,1,1,2))
        # both drawings follow
        a=code['Store'](self.folder/'after.sqlite3')
        try:self.assertEqual(a.cable(self.k2)['status'],'절단')
        finally:a.close()
        self.assertEqual(self.app.store.cable(self.k2)['status'],'절단')
        self.cut([self.k2],'기설')
        rows,scene=self.rows();self.assertEqual(rows,{},'back to 기설 -> no rows')
        print('PASS cable_cut cycles status in both drawings; judge cut/transfer/plain cut/exception')

    def test_core_on_two_cut_cables_is_one_row(self):
        self.cut([self.k1],'철거');self.cut([self.k2],'절단')
        rows,scene=self.rows()
        self.assertEqual(len(rows['C1']['slots']),2);self.assertEqual(rows['C1']['judge'],'절단절체','절단 on any cable wins')
        self.assertEqual(scene['cut']['counts']['total'],4)
        print('PASS one core on two cut cables = one row, cut wins')

    def test_placed_on_new_cable(self):
        self.cut([self.k2],'절단')
        a=code['Store'](self.folder/'after.sqlite3')
        try:
            n=a.add_cable(self.m,self.z,'','12C','신설');put(a,n,1,'C1')
        finally:a.close()
        rows,scene=self.rows()
        self.assertTrue(rows['C1']['placed']);self.assertFalse(rows['C3']['placed'])
        print('PASS core already on a new cable = placed')

    def test_new_cable_refused(self):
        a=code['Store'](self.folder/'after.sqlite3')
        try:n=a.add_cable(self.m,self.z,'','12C','신설')
        finally:a.close()
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='cable_cut',view='before',cables=[n],status='절단'))
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='cable_cut',view='before',cables=[self.k1],status='신설'))
        print('PASS new cable / bad status refused')

    def test_page_has_tool_and_tab(self):
        src=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("id=\"cutBtn\"","function cutPanel()","edit('cable_cut'","['cut','절단판정'","if(cutPick&&cutClick(c))return;"):self.assertIn(needle,src)
        print('PASS page has cut tool, tab and click hook')

    def test_browser_cut_pick(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        self.cut([self.k2],'절단')
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K1__',json.dumps(self.k1)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: cut tab list, filter, cut tool click calls cable_cut')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='edit')res={ok:false,error:'test stop'};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('before');sideTab='cut';renderSide()});
  await pg.waitForSelector('#cutBox',{timeout:5000});
  let t=await pg.innerText('#cutBox');
  check(t.includes('C1')&&t.includes('절단절체')&&!t.includes('C2'),'move list: '+t.slice(0,600));
  await pg.click('[data-cf="off"]');t=await pg.innerText('#cutBox');
  check(t.includes('C2')&&t.includes('그냥 절단'),'off list: '+t.slice(0,600));
  check(await pg.$('#cutBtn'),'tool button');
  await pg.evaluate(()=>document.getElementById('cutBtn').click());
  check(await pg.evaluate(()=>cutPick),'cut pick on');
  await pg.evaluate(id=>cutClick(C[id]),__K1__);
  await pg.waitForTimeout(300);
  const e=calls.find(x=>x[0]==='edit');check(e&&e[1].op==='cable_cut'&&e[1].status==='절단'&&e[1].view==='before','edit call '+JSON.stringify(e&&e[1]));
  await pg.keyboard.press('Escape');check(!(await pg.evaluate(()=>cutPick)),'Esc ends cut pick');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
