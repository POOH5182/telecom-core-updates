"""V331: 중접함체 (전+후도면·후도면 함체 설정).

- 「↔ 중접함체로」 joins the two through cables number for number.
- Skipped: two different 코어ID, a number already joined elsewhere here,
  a number cut by hand (until 「다시 중접」).
- Both numbers empty -> one new 임시코어 on both sides.
- Later edits join again (a cut-by-hand number stays cut).
- A 중접 임시코어 is a free number for the 신설 자동 배치.
- 3+ cables -> pick the two; 풀기 keeps the joins."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class MidTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('A',0,0);self.nm=b.add_node('M',300,0);self.nb=b.add_node('B',600,0);self.nx=b.add_node('X',300,300)
        self.l=b.add_cable(self.na,self.nm,'K1','12C','기설');self.r=b.add_cable(self.nm,self.nb,'K2','12C','기설')
        put(b,self.l,1,'C1');put(b,self.r,1,'C1')      # same ID -> join
        put(b,self.l,2,'C2');put(b,self.r,2,'OTHER')   # different -> skip
        put(b,self.l,3,'C3')                           # one side -> ID goes through
        put(b,self.l,5,'C5');put(b,self.r,6,'C5x')
        self.cut=b.add_cable(self.na,self.nb,'CUT','12C','절단')
        b.conn.execute("UPDATE cores SET core_id='ONX',signal='on' WHERE cable_id=? AND core_index=4",(self.cut,));b.conn.commit()
        b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
        join(a,self.nm,(self.l,5),(self.r,6))           # already joined elsewhere -> skip 5 and 6
        # V552: this fixture tests 중접함체 joining on its own -> the one-time open sweep (same ID) already ran
        a.conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)",(code['workflow'].AFTER_SAME_ID_POLICY,'1'));a.conn.commit()
        a.close()
        self.app=FakeApp(b,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def after(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def row(self,cable,n):
        a=self.after()
        try:return dict(a.core(cable,n))
        finally:a.close()
    def spliced(self,node,x,y):
        a=self.after()
        try:return a.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',(node,*x,*y,*y,*x)).fetchone() is not None
        finally:a.close()

    def test_set_joins_all_but_skips(self):
        r=self.e(op='mid_splice',view='during',what='set',node=self.nm)
        self.assertTrue(r['ok'],r)
        self.assertIn('중접',r['result'])
        L,R=self.l,self.r
        self.assertTrue(self.spliced(self.nm,(L,1),(R,1)))
        self.assertFalse(self.spliced(self.nm,(L,2),(R,2)),'different core IDs are not joined')
        self.assertTrue(self.spliced(self.nm,(L,3),(R,3)));self.assertEqual(self.row(R,3)['core_id'],'C3','ID goes through')
        self.assertFalse(self.spliced(self.nm,(L,5),(R,5)));self.assertTrue(self.spliced(self.nm,(L,5),(R,6)),'existing join kept')
        t=self.row(L,4)['core_id'];self.assertTrue(t.startswith('임시-'),t);self.assertEqual(self.row(R,4)['core_id'],t)
        self.assertTrue(self.spliced(self.nm,(L,12),(R,12)))
        ids={self.row(L,n)['core_id'] for n in (4,7,8,9,10,11,12)};self.assertEqual(len(ids),7,'one temp core per number')
        self.assertEqual(self.before.core(L,4)['core_id'],'','전도면 never changes')
        m=r['scene']['mid']['nodes'][self.nm]
        self.assertEqual(m['pairs'],[[L,R]]);self.assertEqual(m['done'],9)
        whys={x[3] for x in m['skip']};self.assertIn('코어ID 다름',whys);self.assertIn('다른 번호와 연결됨',whys)
        print('PASS mid-splice node: same numbers joined, temp cores for empty, different IDs / joined numbers skipped')

    def test_hand_cut_stays_and_redo(self):
        self.e(op='mid_splice',view='during',what='set',node=self.nm)
        self.e(op='splice_del',view='during',node=self.nm,cable=self.l,n=7)
        self.assertFalse(self.spliced(self.nm,(self.l,7),(self.r,7)))
        self.e(op='cable_info',view='during',cable=self.r,status='기설',spec='12C',cable_id='K2-b',lot='')
        self.assertFalse(self.spliced(self.nm,(self.l,7),(self.r,7)),'cut by hand stays cut after other edits')
        r=self.e(op='mid_splice',view='during',what='redo',node=self.nm)
        self.assertTrue(self.spliced(self.nm,(self.l,7),(self.r,7)),'다시 중접 joins it again')
        print('PASS hand cut kept on later edits, redo joins it again')

    def test_new_cable_joins_later_and_pick(self):
        r=self.e(op='mid_splice',view='during',what='set',node=self.nx)
        self.assertIn('없어요',r['result'])
        r=self.e(op='cable_add',view='during',a=self.nm,b=self.nx,status='신설',spec='12C',cable_id='',lot='')
        m=r['scene']['mid']['nodes'][self.nx];self.assertEqual(m['pairs'],[],'one cable: nothing to join yet')
        r=self.e(op='mid_splice',view='during',what='set',node=self.nm)
        self.assertTrue(r['scene']['mid']['nodes'][self.nm]['need_pick'] or r['scene']['mid']['nodes'][self.nm]['pairs'])
        new=[c for c in r['scene']['mid']['nodes'][self.nm]['cables'] if c not in (self.l,self.r)][0]
        r=self.e(op='mid_splice',view='during',what='pair',node=self.nm,pair=[self.l,new])
        self.assertTrue(self.spliced(self.nm,(self.l,1),(new,1)),'picked pair joined')
        self.assertEqual(r['scene']['mid']['nodes'][self.nm]['pairs'],[[self.l,new]])
        r=self.e(op='mid_splice',view='during',what='unset',node=self.nm)
        self.assertNotIn(self.nm,r['scene']['mid']['nodes']);self.assertTrue(self.spliced(self.nm,(self.l,1),(new,1)),'풀기 keeps the joins')
        print('PASS 3 cables -> pick two; unset keeps joins')

    def test_before_view_refused(self):
        with self.assertRaises(ValueError):self.e(op='mid_splice',view='before',what='set',node=self.nm)
        print('PASS before view refuses the mid-splice setting')

    def test_temp_is_free_for_auto(self):
        b=self.before;c=self.cut
        n1=self.e(op='cable_add',view='during',a=self.na,b=self.nm,status='신설',spec='12C',cable_id='N',lot='')['result']
        n2=self.e(op='cable_add',view='during',a=self.nm,b=self.nb,status='신설',spec='12C',cable_id='N',lot='')['result']
        r=self.e(op='mid_splice',view='during',what='pair',node=self.nm,pair=[n1,n2])
        self.assertEqual(self.row(n1,4)['core_id'],'ONX','auto placed (straight through M)')
        self.assertTrue(self.spliced(self.nm,(n1,4),(n2,4)))
        t=self.row(n1,5)['core_id'];self.assertTrue(t.startswith('임시-'))
        a=self.after()
        try:self.assertIn(t,wf.mid_temp_ids(a))
        finally:a.close()
        # the 전도면 now asks for one more ON core: it may take a 중접 임시 number
        for n in range(1,13):
            if n==4:continue
            b.conn.execute("UPDATE cores SET core_id=?,signal='on' WHERE cable_id=? AND core_index=?",(f'ON{n}',c,n))
        b.conn.commit()
        self.e(op='auto_new',view='during',what='run')
        self.assertEqual(self.row(n1,5)['core_id'],'ON5','중접 임시코어 number taken by the 자동 배치')
        self.assertTrue(self.spliced(self.nm,(n1,5),(n2,5)))
        print('PASS mid-splice temp numbers are free for the new-cable auto placement')

    def test_existing_numbers_lead(self):
        # V332 (user): 신설-함체-기설 -> 기설 번호대로 중접, 신설 번호를 옮기고 반대편 함체에서 틀기
        b=self.before;nz=b.add_node('Z',-300,0);k0=b.add_cable(nz,self.na,'K0','12C','기설')
        put(b,k0,1,'C1');put(b,k0,2,'C2')
        b.conn.execute("UPDATE cores SET core_id='' WHERE cable_id=? AND core_index=3",(self.r,));put(b,self.r,2,'C2')
        b.backup_to(self.folder/'after.sqlite3')
        a=self.after();a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
        a.conn.execute('DELETE FROM cables WHERE id=?',(self.l,));a.conn.execute('DELETE FROM cores WHERE cable_id=?',(self.l,))
        nn=a.add_cable(self.na,self.nm,'N','12C','신설')
        put(a,nn,5,'C1');put(a,nn,1,'C2')
        join(a,self.na,(k0,1),(nn,5));join(a,self.na,(k0,2),(nn,1))
        a.close()
        r=self.e(op='mid_splice',view='during',what='set',node=self.nm)
        self.assertIn('기설 번호대로',r['result'])
        self.assertEqual(self.row(nn,1)['core_id'],'C1');self.assertEqual(self.row(nn,2)['core_id'],'C2')
        self.assertNotIn(self.row(nn,5)['core_id'],('C1','C2'),'old place given up')
        self.assertTrue(self.spliced(self.nm,(self.r,1),(nn,1)));self.assertTrue(self.spliced(self.nm,(self.r,2),(nn,2)))
        self.assertTrue(self.spliced(self.na,(k0,1),(nn,1)),'far end turns: K0 1 -> N 1')
        self.assertTrue(self.spliced(self.na,(k0,2),(nn,2)),'far end turns: K0 2 -> N 2')
        self.assertFalse(self.spliced(self.na,(k0,1),(nn,5)))
        self.assertTrue(self.row(nn,12)['core_id'].startswith('임시-'),'empty -> temp')
        m=r['scene']['mid']['nodes'][self.nm];self.assertEqual(m['base'],[self.r]);self.assertEqual(m['moves'],0)
        snap={n:self.row(nn,n)['core_id'] for n in range(1,13)}
        r=self.e(op='cable_info',view='during',cable=self.r,status='기설',spec='12C',cable_id='K2-b',lot='')
        self.assertEqual({n:self.row(nn,n)['core_id'] for n in range(1,13)},snap,'stable on the next edit')
        self.assertEqual(r['scene']['auto']['skip'],[],'auto placement records followed the move')
        print('PASS existing cable numbers lead: new cable numbers moved, far end re-turned')

    def test_browser_panel(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        for mark in ('function midBox','function bindMid',"edit('mid_splice'"):self.assertIn(mark,page_text,mark)
        res=self.e(op='mid_splice',view='during',what='set',node=self.nm)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answer.json').write_text(json.dumps({'ok':True,'scene':res['scene'],'result':res['result'],'where':'후도면'},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('NODE_ID',json.dumps(self.nm)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('MID_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['MID_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: hamche panel mid-splice button, pill, map badge, skipped list')



class PassThroughTests(unittest.TestCase):
    """V335 (user): 후도면에 신설 1조 + 기설 1조인 함체는 직결 (기설 번호), 틀기는 반대편.
    그 함체에서 「번호 범위 직결」 = 기설 기준으로 신설 코어를 옮겨서 맞춤."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        nz=b.add_node('Z',-300,0);self.nd=b.add_node('D',0,0);self.nm=b.add_node('M',300,0);ny=b.add_node('Y',600,0)
        n2=b.add_node('U',0,-300);n3=b.add_node('W',0,300)
        self.l=b.add_cable(nz,self.nd,'L','12C','기설');b.add_cable(n2,self.nd,'U','12C','기설');b.add_cable(n3,self.nd,'W','12C','기설')
        self.c=b.add_cable(self.nd,self.nm,'C','12C','절단');self.r=b.add_cable(self.nm,ny,'R','12C','기설')
        for cab,n in ((self.l,1),(self.c,1),(self.r,5)):
            put(b,cab,n,'X');b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=?",(cab,n))
        join(b,self.nd,(self.l,1),(self.c,1));join(b,self.nm,(self.c,1),(self.r,5))
        put(b,self.r,7,'Y');put(b,self.l,2,'Y')
        b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.before.close();self.temp.cleanup()
    def after(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def cid(self,cable,n):
        a=self.after()
        try:return str(a.core(cable,n)['core_id'] or '')
        finally:a.close()
    def spliced(self,node,x,y):
        a=self.after()
        try:return a.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',(node,*x,*y,*y,*x)).fetchone() is not None
        finally:a.close()

    def test_auto_straight_at_pass_through(self):
        n=self.e(op='cable_add',view='during',a=self.nd,b=self.nm,status='신설',spec='12C',cable_id='N',lot='')['result']
        self.assertEqual(self.cid(n,5),'X','신설 takes the 기설 number at the 1:1 함체 M');self.assertEqual(self.cid(n,1),'')
        self.assertTrue(self.spliced(self.nm,(n,5),(self.r,5)),'M straight');self.assertTrue(self.spliced(self.nd,(self.l,1),(n,5)),'turn at D')
        print('PASS 1:1 enclosure gets the existing-cable number, the turn goes to the other end')

    def test_range_straight_moves_new_cores(self):
        n=self.e(op='cable_add',view='during',a=self.nd,b=self.nm,status='신설',spec='12C',cable_id='N',lot='')['result']
        a=self.after()
        try:
            with a.action('hand'):
                a.conn.execute("UPDATE cores SET core_id='Y' WHERE cable_id=? AND core_index=2",(n,))
                a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.nd,*sorted([(self.l,2),(n,2)])[0],*sorted([(self.l,2),(n,2)])[1]))
        finally:a.close()
        r=self.e(op='splice_range',view='during',node=self.nm,left=n,right=self.r,start=1,end=12)
        self.assertIn('기설 번호 기준',r['result'])
        self.assertEqual(self.cid(n,7),'Y','moved to the 기설 number');self.assertNotEqual(self.cid(n,2),'Y','not doubled')
        self.assertTrue(self.spliced(self.nm,(n,7),(self.r,7)));self.assertTrue(self.spliced(self.nd,(self.l,2),(n,7)),'far end re-turned')
        self.assertTrue(self.spliced(self.nm,(n,5),(self.r,5)))
        print('PASS range straight at a new+existing enclosure moves new-cable cores to the existing numbers')

    def test_old_join_replaced_and_far_end(self):
        # V342 (user's drawing): a core the 자동 배치 did not place (signal OFF on the 철거
        # cable) still has its old 작업전 join to the 철거 cable in 작업후. The 중접함체 replaces
        # it, the 신설 gets the 기설 core, and the other 함체 (D) joins the same 코어ID.
        b=self.before;b.conn.execute("UPDATE cores SET signal='off' WHERE cable_id=? AND core_index=1",(self.c,));b.conn.commit()
        n=self.e(op='cable_add',view='during',a=self.nd,b=self.nm,status='신설',spec='12C',cable_id='N',lot='')['result']
        self.assertEqual(self.cid(n,5),'','not placed by the 자동 배치')
        r=self.e(op='mid_splice',view='during',what='set',node=self.nm)
        self.assertEqual(self.cid(n,5),'X');self.assertTrue(self.spliced(self.nm,(n,5),(self.r,5)),'old join to the 철거 cable replaced')
        self.assertFalse(self.spliced(self.nm,(self.c,1),(self.r,5)))
        self.assertTrue(self.spliced(self.nd,(self.l,1),(n,5)),'other end joined to the same core ID')
        self.assertIn('반대편 함체',r['result'])
        print('PASS old joins to removed cables replaced, far end joined by core ID')

    def test_duplicate_on_new_cable_repaired(self):
        # an older placement left X on 신설 #1 (joined at D) and the 중접 put X on #5 (joined at M)
        n=self.e(op='cable_add',view='during',a=self.nd,b=self.nm,status='신설',spec='12C',cable_id='N',lot='')['result']
        a=self.after()
        try:
            with a.action('old state'):
                a.conn.execute('DELETE FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=5) OR (cable2_id=? AND core2_index=5))',(self.nd,n,n))
                a.conn.execute("UPDATE cores SET core_id='X' WHERE cable_id=? AND core_index=1",(n,))
                x,y=sorted([(self.l,1),(n,1)]);a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.nd,*x,*y))
        finally:a.close()
        self.e(op='mid_splice',view='during',what='set',node=self.nm)
        self.assertTrue(self.spliced(self.nd,(self.l,1),(n,5)),'D join moved to the 중접 number')
        self.assertNotEqual(self.cid(n,1),'X','old number emptied');self.assertTrue(self.spliced(self.nm,(n,5),(self.r,5)))
        print('PASS duplicate core on the new cable repaired (far-end join moved)')



class RouteTests(unittest.TestCase):
    """V352 (user): 후도면 기설1-함체1-신설2-함체2-기설3. 함체2 중접함체 = 기설3 선번 중심으로 신설2,
    신설2 번호가 바뀌면 함체1의 기설1-신설2 연결도 자동으로 따라감. Matched by the 작업전 route
    (기설1 -> 철거 -> 기설3), even when the 코어ID differ."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        nz=b.add_node('Z',-300,0);self.h1=b.add_node('H1',0,0);self.h2=b.add_node('H2',300,0);ny=b.add_node('Y',600,0)
        self.k1=b.add_cable(nz,self.h1,'K1','12C','기설');c=b.add_cable(self.h1,self.h2,'C','12C','철거');self.k3=b.add_cable(self.h2,ny,'K3','12C','기설')
        self.rows=[(2,2,7),(3,3,9)]   # K1 j, C n, K3 m
        for j,n,m in self.rows:
            put(b,self.k1,j,f'A{j}');put(b,c,n,f'A{j}');put(b,self.k3,m,f'SYS{m}')   # K3 ID differs (system data)
            join(b,self.h1,(self.k1,j),(c,n));join(b,self.h2,(c,n),(self.k3,m))
        b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.before.close();self.temp.cleanup()
    def e(self,**kw):return self.app.work_view_edit(kw)
    def spliced(self,node,x,y):
        a=code['Store'](self.folder/'after.sqlite3')
        try:return a.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',(node,*x,*y,*y,*x)).fetchone() is not None
        finally:a.close()

    def test_route_moves_new_numbers_and_first_enclosure(self):
        self.e(op='auto_new',view='during',what='off')
        n=self.e(op='cable_add',view='during',a=self.h1,b=self.h2,status='신설',spec='12C',cable_id='N',lot='')['result']
        a=code['Store'](self.folder/'after.sqlite3')
        try:
            with a.action('hand: 신설2 by 기설1 numbers'):
                for j,_,_ in self.rows:
                    a.conn.execute("UPDATE cores SET core_id=? WHERE cable_id=? AND core_index=?",(f'A{j}',n,j))
                    x,y=sorted([(self.k1,j),(n,j)]);a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.h1,*x,*y))
        finally:a.close()
        r=self.e(op='mid_splice',view='during',what='set',node=self.h2)
        for j,_,m in self.rows:
            self.assertTrue(self.spliced(self.h2,(n,m),(self.k3,m)),f'H2: 신설 {m} - 기설3 {m}')
            self.assertTrue(self.spliced(self.h1,(self.k1,j),(n,m)),f'H1 follows: 기설1 {j} - 신설 {m}')
            self.assertFalse(self.spliced(self.h1,(self.k1,j),(n,j)))
        print('PASS route rule: new cable takes the far existing numbers, the first enclosure follows')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answer=fs.readFileSync(path.join(dir,'answer.json'),'utf8');const NID=NODE_ID;
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='edit'){edits.push(JSON.parse(req.postData()||'{}'));body=answer}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(id=>{setView('before');select('node',id)},NID);
  check(!(await pg.$('#midSet')),'no button in before view '+errors.join('|'));
  await pg.evaluate(id=>{setView('during');select('node',id)},NID);
  check(await pg.$('#midSet'),'button in during view '+errors.join('|'));
  await pg.click('#midSet');
  await pg.waitForSelector('#midRedo',{timeout:5000}).catch(()=>{});
  check(edits.length===1&&edits[0].op==='mid_splice'&&edits[0].what==='set'&&edits[0].node===NID,'edit body: '+JSON.stringify(edits));
  const box=await pg.$eval('#midBox',e=>e.textContent);
  check(box.includes('중접됨')&&box.includes('코어ID 다름'),'box text: '+box);
  check((await pg.$eval('#side',e=>e.textContent)).includes('↔ 중접함체'),'pill');
  check(await pg.$('svg .mid-mark'),'map badge');
  await pg.evaluate(id=>{setView('after');select('node',id)},NID);
  check(await pg.$('#midRedo'),'after view too');
  check(!errors.length,'errors: '+errors.join('|'));
  await pg.screenshot({path:path.join(dir,'shot-mid-panel.png')});
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
