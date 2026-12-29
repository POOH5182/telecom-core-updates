"""V265: 3 cables at one 함체 with the same 코어ID (기설 + 절단 + 신설) are no 충돌.

In 후도면 the 신설 cable takes over from the cut cable: 기설 ↔ 신설 are joined
and the old 기설 ↔ 절단 link at that 함체 is dropped. Saved drawings are fixed
once when the 작업도면 opens (backup + one undo step); new edits do it at once.
Three live cables (no cut one) stay a 충돌 (the program cannot guess).

전도면 (user's 다·라 drawing): same 코어ID typed on each cable is 끊김 until
joined. 「같은 코어ID 끊김 잇기」 joins every 함체 with exactly two such cables;
a 함체 with three (다: 0002 / 36C / 144C) offers pair buttons instead."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp

Store=code['Store']


def pairs(store):
    return sorted(tuple(sorted(((r[1],r[2]),(r[3],r[4])))) for r in store.conn.execute('SELECT * FROM splices'))


class CutTakeoverTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        b=Store(self.home/'before.sqlite3');b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.U=b.add_node('U',-200,0);self.X=b.add_node('X',0,0);self.D=b.add_node('D',200,0)
        self.K=b.add_cable(self.U,self.X,'K','12C','기설');self.P=b.add_cable(self.X,self.D,'P','12C','절단')
        for c in (self.K,self.P):self.put(b,c,1,'900001')
        b.connect(self.X,(self.K,1),(self.P,1));b.close()
        shutil.copy(self.home/'before.sqlite3',self.home/'after.sqlite3')
        a=Store(self.home/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit()
        self.a=a
    def tearDown(self):
        self.a.close();self.temp.cleanup()

    def put(self,s,cable,n,cid):
        r=s.core(cable,n);s.update_core(cable,n,[cid,'회선',r['status1'],r['status2'],'on'])

    def issues(self):
        b=Store(self.home/'before.sqlite3')
        try:return wf.work_view_data(b,self.a)['issues']['after']
        finally:b.close()

    def test_saved_conflict_fixed_once(self):
        a=self.a;N=a.add_cable(self.X,self.D,'N','12C','신설');self.put(a,N,1,'900001')
        self.assertTrue(any('3개 번호' in i['text'] for i in self.issues()),'before V265 = 충돌')
        self.assertEqual(len(wf.after_cut_takeover_plan(a)),1)
        self.assertEqual(wf.after_cut_takeover_activate(a),1)
        self.assertEqual(pairs(a),[tuple(sorted(((self.K,1),(N,1))))],'기설 ↔ 신설, 절단 link dropped')
        self.assertEqual(self.issues(),[])
        self.assertEqual(wf.after_cut_takeover_activate(a),0,'only once');self.assertEqual(wf.after_cut_takeover_plan(a),[])
        self.assertTrue((self.home/'backup').exists(),'backup made first')
        label=a.conn.execute('SELECT label FROM history_groups ORDER BY rowid DESC LIMIT 1').fetchone()[0]
        self.assertEqual(label,'절단 케이블 같은 코어 신설로 잇기')

    def test_live_edit_joins_at_once(self):
        a=self.a;wf.after_auto_activate(a)
        N=a.add_cable(self.X,self.D,'N','12C','신설');self.put(a,N,1,'900001')
        self.assertIn(tuple(sorted(((self.K,1),(N,1)))),pairs(a))
        self.assertNotIn(tuple(sorted(((self.K,1),(self.P,1)))),pairs(a))
        self.assertFalse(any('3개 번호' in i['text'] for i in self.issues()))

    def test_three_live_cables_stay_conflict(self):
        a=self.a;a.conn.execute("UPDATE cables SET status='기설' WHERE id=?",(self.P,));a.conn.commit()
        N=a.add_cable(self.X,self.D,'N','12C','신설');self.put(a,N,1,'900001')
        self.assertEqual(wf.after_cut_takeover_plan(a),[])
        self.assertTrue(any('3개 번호' in i['text'] for i in self.issues()))

    def test_other_id_on_route_not_joined(self):
        a=self.a;V=a.add_node('V',-400,0);L=a.add_cable(V,self.U,'L','12C','기설')
        N=a.add_cable(self.X,self.D,'N','12C','신설');self.put(a,N,1,'900001')
        self.put(a,L,1,'900002')
        # N's far side meets another ID: still safe at X (route ids only 900001)
        self.assertEqual(len(wf.after_cut_takeover_plan(a)),1)

    def test_before_drawing_untouched(self):
        b=Store(self.home/'before.sqlite3')
        try:
            self.assertEqual(wf.after_cut_takeover_plan(b),[])
            self.assertEqual(wf.after_cut_takeover_activate(b),0)
        finally:b.close()

    def test_page_open_fixes_saved_after(self):
        from check_work_views import FakeApp
        a=self.a;wf.after_auto_activate(a);a.conn.execute("DELETE FROM meta WHERE key=?",(wf.AFTER_CUT_TAKEOVER_POLICY,))
        N=a.add_cable(self.X,self.D,'N','12C','신설')
        a.conn.execute("UPDATE cores SET core_id='900001' WHERE cable_id=? AND core_index=1",(N,));a.conn.commit();a.close()
        b=Store(self.home/'before.sqlite3')
        try:
            app=FakeApp(b,'before',self.home);app.cable_k=self.K
            scene=app.work_view_scene()
            self.assertFalse(any('3개 번호' in i['text'] for i in scene['issues']['after']))
            self.assertEqual(app.work_view_after_takeover_once(),0,'only once')
        finally:b.close()
        self.a=Store(self.home/'after.sqlite3')
        self.assertIn(tuple(sorted(((self.K,1),(N,1)))),pairs(self.a))


class BeforeSameIdTests(unittest.TestCase):
    """User chose 「입력하면 자동으로 잇기」. 다 = 0002 / 36C(바) / 144C(라) with
    the same ID (real route 0002 -> 144C only), 라 = 144C / 72C."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        b=self.b=Store(self.home/'before.sqlite3');b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        ga=b.add_node('가',-300,0);self.da=b.add_node('다',0,0);ba=b.add_node('바',0,-300);self.ra=b.add_node('라',300,0);sa=b.add_node('사',600,0)
        self.c0=b.add_cable(ga,self.da,'200000000002','144C','기설');self.c36=b.add_cable(self.da,ba,'200000000005','36C','기설')
        self.c144=b.add_cable(self.da,self.ra,'200000000003','144C','기설');self.c72=b.add_cable(self.ra,sa,'200000000006','72C','기설')
        self.app=FakeApp(b,'before',self.home);self.app.cable_k=self.c0
    def tearDown(self):self.b.close();self.temp.cleanup()

    def type_all(self,one_step):
        b=self.b
        def put_all():
            for c in (self.c0,self.c36,self.c144,self.c72):
                r=b.core(c,5);b._write_core(c,5,['900005','회선',r['status1'],r['status2'],'on'])
        # through the HTML page's save path (전도면), like the user's input
        if one_step:self.app.work_view_apply('before','엑셀표 일괄 입력',lambda st:put_all())
        else:
            for c in (self.c0,self.c36,self.c144,self.c72):
                r=b.core(c,5);self.app.work_view_apply('before','코어 정보 변경',lambda st,c=c,r=r:b._write_core(c,5,['900005','회선',r['status1'],r['status2'],'on']))
    def link(self,node,cable):
        row=self.b.splice_for(node,cable,5)
        if not row:return None
        return row['cable2_id'] if row['cable1_id']==cable else row['cable1_id']
    def breaks_at(self,node):return [x for x in wf.work_view_breaks(self.b) if x['node']==node]

    def test_one_step_input_joins_two_and_asks_at_three(self):
        self.type_all(True)
        self.assertEqual(self.link(self.ra,self.c144),self.c72,'라: 2 cables join by themselves')
        self.assertIsNone(self.link(self.da,self.c0),'다: 3 cables are never guessed')
        da=self.breaks_at(self.da);self.assertEqual(len(da),3);self.assertTrue(all(x['many'] for x in da));self.assertIn('골라',da[0]['text'])
        self.assertEqual(self.breaks_at(self.ra),[])
        res=self.app.work_view_edit({'op':'same_id_pick','view':'before','node':self.da,'id':'900005','a_cable':self.c0,'a_n':5,'b_cable':self.c144,'b_n':5})
        self.assertTrue(res['ok'])
        self.assertEqual(self.link(self.da,self.c0),self.c144)
        self.assertEqual(self.breaks_at(self.da),[],'36C left there is not 끊김 after the pick')

    def test_one_by_one_input_can_be_corrected(self):
        self.type_all(False)
        self.assertEqual(self.link(self.da,self.c0),self.c36,'typed one by one: first two joined')
        da=self.breaks_at(self.da);self.assertEqual(len(da),1);self.assertTrue(da[0]['many'])
        self.assertEqual(len(da[0]['same']),3);self.assertEqual(len(da[0]['linked']),2)
        res=self.app.work_view_edit({'op':'same_id_pick','view':'before','node':self.da,'id':'900005','a_cable':self.c0,'a_n':5,'b_cable':self.c144,'b_n':5})
        self.assertTrue(res['ok'],res)
        self.assertEqual(self.link(self.da,self.c0),self.c144);self.assertIsNone(self.link(self.da,self.c36))
        self.assertEqual(self.breaks_at(self.da),[])
        # the 36C ID is not joined again by itself on the next edit
        r=self.b.core(self.c36,6);self.app.work_view_apply('before','코어 정보 변경',lambda st:st._write_core(self.c36,6,['900006','',r['status1'],r['status2'],'']))
        self.assertIsNone(self.link(self.da,self.c36))

    def test_hand_disconnect_is_kept(self):
        self.type_all(True)
        self.assertTrue(self.b.disconnect(self.ra,self.c144,5))
        r=self.b.core(self.c72,5);self.app.work_view_apply('before','코어 정보 변경',lambda st:st._write_core(self.c72,5,['900005','회선2',r['status1'],r['status2'],'on']))
        self.assertIsNone(self.link(self.ra,self.c144),'hand disconnect is not rejoined')
        res=self.app.work_view_edit({'op':'same_id_join','view':'before'})
        self.assertTrue(res['ok']);self.assertEqual(self.link(self.ra,self.c144),self.c72,'button joins on request')

    def test_saved_drawing_not_joined_on_open_button_joins(self):
        b=self.b;b.conn.execute("UPDATE cores SET core_id='900005' WHERE core_index=5");b.conn.commit()
        self.assertEqual(len(wf.work_view_same_id_auto_pairs(b)),1)
        self.app.work_view_scene()
        self.assertIsNone(self.link(self.ra,self.c144),'opening never joins field data by itself')
        res=self.app.work_view_edit({'op':'same_id_join','view':'before'})
        self.assertTrue(res['ok']);self.assertEqual(self.link(self.ra,self.c144),self.c72)

    def test_program_store_edits_unchanged(self):
        r=self.b.core(self.c144,5);self.b.update_core(self.c144,5,['900005','',r['status1'],r['status2'],''])
        r=self.b.core(self.c72,5);self.b.update_core(self.c72,5,['900005','',r['status1'],r['status2'],''])
        self.assertIsNone(self.link(self.ra,self.c144),'only HTML 전도면 edits join (field rules elsewhere stay)')

    def test_browser_buttons(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.type_all(True)
        b=self.b;b.disconnect(self.ra,self.c144,5) # one 2-cable 끊김 left for the button
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: same-ID join button (2 cables) + pick buttons (3 cables)')

    def test_end_hamche_is_not_break(self):
        # V268 (user: 바·사는 끝 함체라 끊김이면 안 됨): 바 표 lists another core only
        app=self.app
        self.assertTrue(app.work_view_edit(dict(op='node_build',view='before',name='바',table=[['코어ID','코어명','200000000005/36C'],['900009','','9']]))['ok'])
        self.type_all(True)
        names={n['id']:n['name'] for n in self.b.nodes()}
        self.assertNotIn('바',[names[x['node']] for x in wf.work_view_breaks(self.b)],'말단 바: core ends there')
        self.assertNotIn('사',[names[x['node']] for x in wf.work_view_breaks(self.b)])

    def test_page_has_buttons(self):
        page=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for word in ('id="sameJoin"','data-sp=','function samePick','same_id_join','same_id_pick'):self.assertIn(word,page)


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];const sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData();if(b)sent.push(b);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('before');sel={kind:null,id:null};sideTab='check';renderAll()});
  const bar=await pg.innerText('#sameBar');
  check(bar.includes('같은 코어ID 끊김 잇기 (1곳)')&&bar.includes('3개 이상인 곳 1곳'),'bar: '+bar);
  const picks=await pg.$$eval('[data-sp]',els=>els.map(e=>e.innerText));
  check(picks.length===3&&picks.some(t=>t.includes('200000000002')&&t.includes('200000000003')),'pairs: '+picks.join(' | '));
  if(process.env.SAME_SHOT)await pg.screenshot({path:process.env.SAME_SHOT});
  await pg.click('#sameJoin');await pg.waitForTimeout(150);
  check(sent.some(b=>b.includes('same_id_join')),'join sends same_id_join: '+sent.join(' | '));
  await pg.click('[data-sp]');await pg.waitForTimeout(150);
  check(sent.some(b=>b.includes('same_id_pick')),'pair sends same_id_pick');
  await pg.evaluate(()=>{setView('during');renderAll()});
  check(await pg.$('#sameJoin')===null,'button only in 전도면');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::same core 3 cables check failed');raise SystemExit(1)
