"""V252: 신설 케이블 선번 자동 배치 (HTML 작업도면 · 전+후도면).

- Drawing a 신설 cable in 전+후도면 places every 전도면 신호 ON core of the
  철거·절단 cable it replaces onto free numbers (same number first) and joins
  both ends; OFF cores are not placed.
- 전도면 changes re-plan: a core turned OFF goes back to the cut cable.
- What the user did by hand is kept: a core already on a 신설 cable is left,
  a placed number the user clears is not placed again (until 다시 자동으로).
- Ctrl+Z after drawing undoes the cable and the placement together; deleting
  the 신설 cable gives the cores back to the cut cable.
- Not enough free numbers / no 신설 cable yet are listed in the 자동 배치 tab."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


def sig(store,cable,n,value):
    store.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class AutoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('A',0,0);self.nm=b.add_node('M',300,0);self.nb=b.add_node('B',600,0);self.nc=b.add_node('C',900,0)
        self.k1=b.add_cable(self.na,self.nm,'K1','12C','기설');self.x=b.add_cable(self.nm,self.nb,'X','12C','절단');self.k2=b.add_cable(self.nb,self.nc,'K2','12C','기설')
        for n,cid,s in ((1,'ON1','on'),(2,'ON2','on'),(3,'OFF3','off'),(4,'ON4','on')):
            put(b,self.k1,n,cid);put(b,self.x,n,cid);sig(b,self.k1,n,s);sig(b,self.x,n,s)
            join(b,self.nm,(self.k1,n),(self.x,n))
        for n in (1,3,4):
            put(b,self.k2,n,['','ON1','','OFF3','ON4'][n]);sig(b,self.k2,n,'on' if n!=3 else 'off');join(b,self.nb,(self.x,n),(self.k2,n))
        b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.k1
    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def after(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def ids(self,cable):
        a=self.after()
        try:return {r['core_index']:str(r['core_id'] or '') for r in a.cores(cable)}
        finally:a.close()
    def spliced(self,node,x,y):
        a=self.after()
        try:return a.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',(node,*x,*y,*y,*x)).fetchone() is not None
        finally:a.close()
    def new_cable(self,spec='12C'):
        r=self.e(op='cable_add',view='during',a=self.nm,b=self.nb,status='신설',spec=spec,cable_id='',lot='')
        return r['result'],r

    def test_place_on_cores_and_join(self):
        new,r=self.new_cable()
        self.assertIn('자동 배치',r['note'])
        got=self.ids(new)
        self.assertEqual((got[1],got[2],got[4]),('ON1','ON2','ON4'),'same number first')
        self.assertEqual(got[3],'','OFF core is not placed')
        self.assertTrue(self.spliced(self.nm,(self.k1,1),(new,1)));self.assertTrue(self.spliced(self.nb,(new,1),(self.k2,1)))
        self.assertTrue(self.spliced(self.nm,(self.k1,2),(new,2)),'terminal end at B: joined only at M')
        cut=self.ids(self.x);self.assertEqual((cut[1],cut[2],cut[3]),('','',''),'moved off the cut cable in 후도면 only (V493: OFF3 emptied in 후도면)')
        self.assertEqual(self.before.core(self.x,1)['core_id'],'ON1','전도면 never changes')
        rep=r['scene']['auto'];self.assertTrue(rep['on']);self.assertEqual(rep['placed'],3)
        self.assertEqual(rep['slots'].get(f'{new}#1'),'ON1')
        data=r['scene'];self.assertFalse([i for i in data['issues']['broken'] if i['id'] in ('ON1','ON2','ON4')])
        print('PASS new cable gets the ON cores of the cut cable (same number, both ends joined, OFF left)')

    def test_before_change_replans(self):
        new,_=self.new_cable()
        sig(self.before,self.x,2,'off');sig(self.before,self.k1,2,'off')
        r=self.e(op='cable_info',view='before',cable=self.k2,status='기설',spec='12C',cable_id='K2-새이름',lot='')
        got=self.ids(new);self.assertEqual(got[2],'','ON2 turned OFF in 전도면 -> taken back')
        # V493 (user): an OFF 작업코어 has no 내역 in 후도면 cables -> not on the cut cable either
        self.assertEqual(self.ids(self.x)[2],'','OFF -> emptied in 후도면');self.assertFalse(self.spliced(self.nm,(self.k1,2),(self.x,2)))
        self.assertIn('되돌림',r['note'])
        # V274: ON on one side + OFF on the other = 양단신호 안맞음 -> stays
        sig(self.before,self.x,2,'on')
        r=self.e(op='auto_new',view='during',what='run');self.assertEqual(self.ids(new)[2],'','ON + OFF -> not placed')
        self.assertEqual(self.ids(self.x)[2],'ON2','not OFF any more -> back on the cut cable');self.assertTrue(self.spliced(self.nm,(self.k1,2),(self.x,2)))
        sig(self.before,self.k1,2,'')
        r=self.e(op='auto_new',view='during',what='run');self.assertEqual(self.ids(new)[2],'ON2','ON again -> placed again')
        print('PASS before-drawing changes re-plan the placement (OFF -> back, ON -> placed)')

    def test_off_core_gives_its_place(self):
        # V274 (user): a 신호 OFF core leaves in 후도면, so its number on the 신설
        # cable is free for another core; 신호확인필요 cores are placed too.
        new,_=self.new_cable('4C')
        self.assertEqual([self.ids(new)[n] for n in (1,2,3,4)],['ON1','ON2','','ON4'])
        a=self.after()
        try:
            with a.action('hand OFF core'):
                a.conn.execute("UPDATE cores SET core_id='DROP9',detail='빼는 코어',signal='off' WHERE cable_id=? AND core_index=3",(new,))
        finally:a.close()
        for cab in (self.k1,self.x,self.k2):sig(self.before,cab,3,'')
        self.e(op='auto_new',view='during',what='run')
        self.assertEqual(self.ids(new)[3],'OFF3','신호확인필요 core placed on the OFF core number')
        self.assertTrue(self.spliced(self.nm,(self.k1,3),(new,3)))
        for cab in (self.k1,self.x,self.k2):sig(self.before,cab,3,'off')
        self.e(op='auto_new',view='during',what='run')
        self.assertEqual(self.ids(new)[3],'DROP9','taken back -> the OFF core returns')
        print('PASS OFF core on a new cable gives its number; undo puts it back')

    def test_manual_kept_and_skip(self):
        a=self.after();s=a.add_cable(self.nm,self.nb,'S-hand','2C','신설');put(a,s,1,'ON4');put(a,s,2,'HAND2');a.close()
        new,_=self.new_cable()
        got=self.ids(new);self.assertEqual(got[4],'','ON4 already on a 신설 cable by hand -> left alone')
        self.assertEqual(self.ids(s),{1:'ON4',2:'HAND2'})
        self.app.work_view_edit_core({'view':'after','cable':new,'n':1,'id':'','detail':''})
        self.assertEqual(self.ids(new)[1],'');self.app.work_view_edit({'op':'auto_new','view':'during','what':'run'})
        self.assertEqual(self.ids(new)[1],'','user cleared -> not placed again')
        scene=self.app.work_view_live_scene();self.assertIn('on1',scene['auto']['skip'])
        self.e(op='auto_new',view='during',what='reset');self.assertEqual(self.ids(new)[1],'ON1','다시 자동으로')
        self.e(op='auto_new',view='during',what='off')
        sig(self.before,self.x,2,'off');self.e(op='auto_new',view='during',what='run')
        self.assertEqual(self.ids(new)[2],'ON2','off: nothing changes')
        self.assertFalse(self.app.work_view_live_scene()['auto']['on'])
        print('PASS hand-made placements kept, cleared core not re-placed, reset, off switch')

    def test_undo_delete_and_capacity(self):
        new,_=self.new_cable()
        self.app.work_view_history({'view':'during'})
        a=self.after()
        try:self.assertIsNone(a.cable(new),'one Ctrl+Z removes the cable and the placement')
        finally:a.close()
        self.assertEqual(self.ids(self.x)[1],'ON1');self.assertTrue(self.spliced(self.nm,(self.k1,1),(self.x,1)))
        new,_=self.new_cable()
        self.e(op='delete',view='during',kind='cable',id=new)
        self.assertEqual(self.ids(self.x)[1],'ON1','deleted 신설 cable -> cores back on the cut cable')
        self.assertTrue(self.spliced(self.nb,(self.x,1),(self.k2,1)))
        small,r=self.new_cable('2C')
        got=self.ids(small);self.assertEqual(sorted(v for v in got.values() if v),['ON1','ON2'])
        probs=r['scene']['auto']['problems'];self.assertEqual([(p['id'],p['kind']) for p in probs],[('ON4','부족')])
        page=self.app.work_view_text(live='T')
        for name in ('function autoPanel','function bindAuto',"'auto_new'",'자동 배치'):self.assertIn(name,page)
        print('PASS Ctrl+Z undoes cable+placement, delete gives cores back, too few cores listed, page tab')

    def test_waiting_without_new_cable(self):
        a=self.after();b=self.before
        rep=wf.auto_new_report(b,a);a.close()
        self.assertEqual(sorted(p['id'] for p in rep['problems'] if p['kind']=='대기'),['ON1','ON2','ON4'])
        self.assertEqual(rep['placed'],0)
        print('PASS cores waiting for a new cable are listed')

    def test_mixed_ids_follow_splices(self):
        b=self.before
        for cable,cid,s in ((self.k1,'SYS5','on'),(self.x,'CUT5',''),(self.k2,'FLD5','on')):
            put(b,cable,5,cid);sig(b,cable,5,s)
        join(b,self.nm,(self.k1,5),(self.x,5));join(b,self.nb,(self.x,5),(self.k2,5))
        put(b,self.x,6,'');put(b,self.k1,6,'SYS6');sig(b,self.k1,6,'on');join(b,self.nm,(self.k1,6),(self.x,6))
        b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        new,r=self.new_cable()
        got=self.ids(new)
        self.assertEqual(got[5],'SYS5','mixed 내역: placed by the 전도면 splice path')
        self.assertEqual(got[6],'SYS6','blank cut core joined to an ON core: placed too')
        self.assertTrue(self.spliced(self.nm,(self.k1,5),(new,5)));self.assertTrue(self.spliced(self.nb,(new,5),(self.k2,5)))
        self.assertEqual(self.ids(self.k2)[5],'FLD5','each end keeps its own 내역')
        self.assertEqual(self.ids(self.k1)[5],'SYS5')
        self.assertEqual(self.ids(self.x)[5],'','moved off the cut cable')
        rep=r['scene']['auto'];mixed={m['id']:m for m in rep['mixed']}
        self.assertIn('CUT5',mixed);self.assertEqual(mixed['CUT5']['ids'],['CUT5','SYS5','FLD5'])
        self.assertNotIn('ON1',mixed)
        self.assertFalse([p for p in rep['problems'] if p['id'] in ('SYS5','CUT5','FLD5','SYS6')],rep['problems'])
        a=self.after()
        try:mm=wf.work_view_linked_mismatch(a)
        finally:a.close()
        self.assertIn(f'{new}#5',mm,'path marked 연결됨·내역 다름 for later 경로 내역 맞추기')
        page=self.app.work_view_text(live='T');self.assertIn('내역 달라도 전도면 연결대로 이은 코어',page)
        r=self.e(op='auto_new',view='during',what='run');self.assertEqual(self.ids(new)[5],'SYS5','stable on re-run')
        print('PASS mismatched IDs: placed along the before splices, ends keep their own IDs, marked')

    def test_browser_tab(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        small,_=self.new_cable('2C')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(small)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            for name in ('shot.png','shot2.png'):
                if os.environ.get('AUTO_SHOT') and (d/name).exists():shutil.copy(d/name,os.environ['AUTO_SHOT']+'-'+name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: auto tab (placed / too few cores), auto tag on the new cable')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:800}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('during');sel={kind:null,id:null};renderSide()});
  await pg.click('#side [data-grp="more"]');await pg.click('#side [data-tab="auto"]');
  const t=await pg.innerText('#autoBox');
  check(t.includes('넣은 코어')&&t.includes('ON4')&&t.includes('코어 모자람'),'auto tab: '+t.slice(0,400));
  await pg.screenshot({path:path.join(dir,'shot.png')});
  const K=__K__;await pg.evaluate(k=>select('cable',k),K);
  const tags=await pg.evaluate("[...document.querySelectorAll('#side tbody .st')].filter(e=>e.textContent==='자동 배치').length");
  check(tags===2,'tags on the new cable: '+tags);
  await pg.screenshot({path:path.join(dir,'shot2.png')});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::new cable auto placement check failed');raise SystemExit(1)
