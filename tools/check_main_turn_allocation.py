"""V270: 후도면 코어 자동배분 기준 (메인 케이블 · 용량 큰 순 · 틀기 함체).

User (2026-12-14): 코어가 최대한 직결, 선번이 틀어지는 함체는 최소.
- 메인 케이블 first; with none marked the biggest capacity is main.
- 기설 함체: the 신설 cable takes the same number as the 기설 cable.
- Number clash: the sub side gives way (turns), main keeps its number.
- 「여기서 틀기」 함체: when the two ends need different numbers, all other
  함체 stay straight and the number turns only there.
- Marking main / turn re-places the cores the tool placed."""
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


def copy_after(folder,b):
    b.backup_to(folder/'after.sqlite3')
    a=code['Store'](folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()


class Base(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
    def tearDown(self):
        self.before.close();self.temp.cleanup()
    def after(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def ids(self,cable):
        a=self.after()
        try:return {r['core_index']:str(r['core_id'] or '') for r in a.cores(cable)}
        finally:a.close()
    def num(self,cable,core):
        return [n for n,v in self.ids(cable).items() if v==core]
    def spliced(self,node,x,y):
        a=self.after()
        try:return a.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',(node,*x,*y,*y,*x)).fetchone() is not None
        finally:a.close()
    def new_cable(self,a,b,spec='144C'):
        r=self.e(op='cable_add',view='during',a=a,b=b,status='신설',spec=spec,cable_id='',lot='')
        return r['result'],r


class MainTests(Base):
    """Two cut cables M-B (144C and 36C) both carry core number 1; one 신설
    144C cable replaces both. Only one core can keep number 1."""
    def setUp(self):
        super().setUp();b=self.before
        self.na=b.add_node('A',0,0);self.nd=b.add_node('D',0,300);self.nm=b.add_node('M',300,0)
        self.nb=b.add_node('B',600,0);self.nc=b.add_node('C',900,0);self.ne=b.add_node('E',900,300)
        self.kb1=b.add_cable(self.na,self.nm,'KB1','144C','기설');self.ks1=b.add_cable(self.nd,self.nm,'KS1','36C','기설')
        self.xb=b.add_cable(self.nm,self.nb,'XB','144C','절단');self.xs=b.add_cable(self.nm,self.nb,'XS','36C','절단')
        self.kb2=b.add_cable(self.nb,self.nc,'KB2','144C','기설');self.ks2=b.add_cable(self.nb,self.ne,'KS2','36C','기설')
        for k1,x,k2,cid in ((self.kb1,self.xb,self.kb2,'BIG'),(self.ks1,self.xs,self.ks2,'SMALL')):
            for c in (k1,x,k2):put(b,c,1,cid);sig(b,c,1,'on')
            join(b,self.nm,(k1,1),(x,1));join(b,self.nb,(x,1),(k2,1))
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.kb1

    def test_capacity_then_main(self):
        new,r=self.new_cable(self.nm,self.nb)
        self.assertEqual(self.num(new,'BIG'),[1],'no main marked: bigger cable (144C) keeps number 1')
        small=self.num(new,'SMALL');self.assertEqual(len(small),1);self.assertNotEqual(small,[1])
        self.assertTrue(self.spliced(self.nm,(self.kb1,1),(new,1)));self.assertTrue(self.spliced(self.nb,(new,1),(self.kb2,1)))
        self.assertTrue(self.spliced(self.nm,(self.ks1,1),(new,small[0])),'sub side turns at its 기설 joint')
        rep=r['scene']['auto']
        self.assertIn(rep['auto_main'],(self.kb1,self.kb2,new),'auto main = a 144C cable')
        turns=[t for t in rep['turns'] if t['id']=='SMALL'];self.assertEqual(len(turns),2,turns)
        self.assertFalse([t for t in rep['turns'] if t['id']=='BIG'],'main core goes straight')
        print('PASS no main: biggest capacity keeps its number, sub side turns')
        # mark the 36C as main -> placement redone, SMALL takes number 1
        r=self.e(op='auto_new',view='during',what='main',cable=self.ks1)
        self.assertEqual(self.num(new,'SMALL'),[1],'main cable keeps its number');self.assertNotEqual(self.num(new,'BIG'),[1])
        self.assertTrue(self.spliced(self.nm,(self.ks1,1),(new,1)));self.assertTrue(self.spliced(self.nb,(new,1),(self.ks2,1)))
        rep=r['scene']['auto'];self.assertEqual(rep['main'],[self.ks1]);self.assertIsNone(rep['auto_main'])
        self.assertEqual(len([t for t in rep['turns'] if t['id']=='BIG']),2)
        self.assertEqual(self.ids(self.xb)[1],'','still moved off the cut cable')
        # unmark -> back to capacity order
        self.e(op='auto_new',view='during',what='main',cable=self.ks1)
        self.assertEqual(self.num(new,'BIG'),[1])
        # Ctrl+Z of the setting gives the main mark back
        self.app.work_view_history({'view':'during'})
        self.assertEqual(self.num(new,'SMALL'),[1],'undo restores the main mark and its placement')
        print('PASS main cable placed first, unmark/undo follow')


class TurnTests(Base):
    """Cut path M -X1- P -X2- B with numbers 3 then 5 (turned at P before).
    기설 at M: K1 144C #3, at B: K2 36C #5. One turn is unavoidable."""
    def setUp(self):
        super().setUp();b=self.before
        self.na=b.add_node('A',0,0);self.nm=b.add_node('M',300,0);self.np=b.add_node('P',600,0)
        self.nb=b.add_node('B',900,0);self.nc=b.add_node('C',1200,0)
        self.k1=b.add_cable(self.na,self.nm,'K1','144C','기설');self.x1=b.add_cable(self.nm,self.np,'X1','72C','절단')
        self.x2=b.add_cable(self.np,self.nb,'X2','72C','절단');self.k2=b.add_cable(self.nb,self.nc,'K2','36C','기설')
        for c,n in ((self.k1,3),(self.x1,3),(self.x2,5),(self.k2,5)):put(b,c,n,'T1');sig(b,c,n,'on')
        join(b,self.nm,(self.k1,3),(self.x1,3));join(b,self.np,(self.x1,3),(self.x2,5));join(b,self.nb,(self.x2,5),(self.k2,5))
        # a straight core on the same path (7 all the way) must stay straight
        for c in (self.k1,self.x1,self.x2,self.k2):put(b,c,7,'S7');sig(b,c,7,'on')
        join(b,self.nm,(self.k1,7),(self.x1,7));join(b,self.np,(self.x1,7),(self.x2,7));join(b,self.nb,(self.x2,7),(self.k2,7))
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.k1

    def test_turn_node(self):
        n1,_=self.new_cable(self.nm,self.np,'72C');n2,r=self.new_cable(self.np,self.nb,'72C')
        self.assertEqual((self.num(n1,'S7'),self.num(n2,'S7')),([7],[7]),'same number straight through')
        # V335 (user): M and B have one 신설 + one 기설 in 후도면 (1:1) -> both straight, the
        # turn goes to P between the two 신설 cables
        self.assertEqual((self.num(n1,'T1'),self.num(n2,'T1')),([3],[5]),'1:1 ends straight, turn at P')
        self.assertTrue(self.spliced(self.nb,(n2,5),(self.k2,5)))
        t=[x for x in r['scene']['auto']['turns'] if x['id']=='T1'];self.assertEqual([(x['node'],x['a'],x['b'],x['chosen']) for x in t],[(self.np,3,5,False)])
        print('PASS no turn node: straight where possible, turn on the sub side, listed')
        r=self.e(op='auto_new',view='during',what='turn',node=self.np)
        self.assertEqual((self.num(n1,'T1'),self.num(n2,'T1')),([3],[5]),'turns only at the chosen 함체 P')
        self.assertTrue(self.spliced(self.nm,(self.k1,3),(n1,3)));self.assertTrue(self.spliced(self.np,(n1,3),(n2,5)));self.assertTrue(self.spliced(self.nb,(n2,5),(self.k2,5)))
        rep=r['scene']['auto'];self.assertEqual(rep['turn'],[self.np])
        self.assertEqual([(x['node'],x['chosen']) for x in rep['turns'] if x['id']=='T1'],[(self.np,True)])
        self.assertEqual((self.num(n1,'S7'),self.num(n2,'S7')),([7],[7]),'a turn 함체 does not turn cores that can go straight')
        self.e(op='auto_new',view='during',what='turn',node=self.np);self.e(op='auto_new',view='during',what='turn',node=self.nm)
        self.assertEqual((self.num(n1,'T1'),self.num(n2,'T1')),([5],[5]),'turn moved to M')
        self.assertTrue(self.spliced(self.nm,(self.k1,3),(n1,5)))
        with self.assertRaises(ValueError):self.e(op='auto_new',view='during',what='turn',node='')
        print('PASS turn node: everything else straight, the number turns only there')

    def test_numbers_unit(self):
        steps=[('M','a','P'),('P','b','Q'),('Q','c','B')];c=[list(range(1,13))]*3
        self.assertEqual(wf.auto_new_numbers(steps,c,(3,None,0.0),(5,None,0.0),{'Q'},[0,0.015,0.015]),[3,3,5])
        self.assertEqual(wf.auto_new_numbers(steps,c,(4,None,0.0),(4,None,0.0),{'Q'},[0,0.015,0.015]),[4,4,4])
        self.assertEqual(wf.auto_new_numbers(steps,[[1,2],[2,3],[2,3]],(1,None,0.0),(None,1,0.0),set(),[0,0.015,0.015]),[2,2,2],'one turn at the end beats two')
        print('PASS number picker: fewest turns, chosen node first')

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function autoRules','mainBtn','turnBtn','↻ 여기서 틀기','☆ 메인 케이블로','틀기 함체 정하기','turn-mark','main-mark','12코어 유니트 단위'):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        n1,_=self.new_cable(self.nm,self.np,'72C');self.new_cable(self.np,self.nb,'72C')
        self.e(op='auto_new',view='during',what='turn',node=self.np);self.e(op='auto_new',view='during',what='main',cable=self.k1)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k1)).replace('__P__',json.dumps(self.np)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            for name in ('shot.png','shot2.png','shot3.png'):
                if os.environ.get('AUTO_SHOT') and (d/name).exists():shutil.copy(d/name,os.environ['AUTO_SHOT']+'-'+name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: main / turn buttons, map marks, auto tab lists')


class UnitTests(Base):
    """V271: 12코어 유니트 단위. Big 144C path has cores 1~3, small 48C path a
    full unit 1~12; one 신설 144C cable replaces both cut cables."""
    def setUp(self):
        super().setUp();b=self.before
        self.na=b.add_node('A',0,0);self.nd=b.add_node('D',0,300);self.nm=b.add_node('M',300,0)
        self.nb=b.add_node('B',600,0);self.nc=b.add_node('C',900,0);self.ne=b.add_node('E',900,300)
        self.kb1=b.add_cable(self.na,self.nm,'KB1','144C','기설');self.ks1=b.add_cable(self.nd,self.nm,'KS1','48C','기설')
        self.xb=b.add_cable(self.nm,self.nb,'XB','144C','절단');self.xs=b.add_cable(self.nm,self.nb,'XS','48C','절단')
        self.kb2=b.add_cable(self.nb,self.nc,'KB2','144C','기설');self.ks2=b.add_cable(self.nb,self.ne,'KS2','48C','기설')
        for k1,x,k2,cid,ns in ((self.kb1,self.xb,self.kb2,'B',range(1,4)),(self.ks1,self.xs,self.ks2,'S',range(1,13)),(self.ks1,self.xs,self.ks2,'T',range(25,28))):
            for n in ns:
                for c in (k1,x,k2):put(b,c,n,f'{cid}{n}');sig(b,c,n,'on')
                join(b,self.nm,(k1,n),(x,n));join(b,self.nb,(x,n),(k2,n))
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.kb1

    def test_unit_moves_whole(self):
        new,r=self.new_cable(self.nm,self.nb)
        got={v:n for n,v in self.ids(new).items() if v}
        self.assertEqual([got[f'B{n}'] for n in range(1,4)],[1,2,3],'big cable keeps 1~3')
        self.assertEqual([got[f'S{n}'] for n in range(1,13)],list(range(13,25)),'whole unit 1~12 moved to 13~24 in order (not split 4~12 + rest)')
        self.assertEqual([got[f'T{n}'] for n in range(25,28)],[25,26,27],'free unit stays the same (25~36)')
        self.assertTrue(self.spliced(self.nm,(self.ks1,3),(new,15)),'3 -> 15')
        units=r['scene']['auto']['units'];self.assertEqual([(u['a'],u['b'],u['count']) for u in units],[('1~12','13~24',12)])
        print('PASS 12-core unit moves whole to the next free unit, order kept, listed')

    def test_unit_pick_unit(self):
        c=[list(range(4,49))]
        self.assertEqual(wf.auto_new_unit_pick(list(range(12)),c,0),1,'9 fit in 1~12, 12 fit in 13~24')
        self.assertEqual(wf.auto_new_unit_pick([0,1],c,0),1)
        self.assertEqual(wf.auto_new_unit_pick([5,6],c,0),0,'own unit when its places are free')
        self.assertEqual(wf.auto_new_numbers([('M','a','B')],[list(range(1,25))],(3,None,0.0),(3,None,0.0),set(),[0],[15]),[15])
        print('PASS unit picker')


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
  check(await pg.evaluate("document.querySelectorAll('.turn-mark').length")===1,'turn mark on the map');
  check(await pg.evaluate("document.querySelectorAll('.main-mark').length")===1,'main mark on the map');
  await pg.click('#side [data-grp="more"]');await pg.click('#side [data-tab="auto"]');
  const t=await pg.innerText('#autoBox');
  check(t.includes('메인 케이블')&&t.includes('K1')&&t.includes('틀기 함체')&&t.includes('P'),'auto tab: '+t.slice(0,500));
  await pg.screenshot({path:path.join(dir,'shot.png')});
  const K=__K__,P=__P__;await pg.evaluate(k=>select('cable',k),K);
  check((await pg.innerText('#mainBtn')).includes('메인 풀기'),'cable main button');
  await pg.screenshot({path:path.join(dir,'shot2.png')});
  await pg.evaluate(p=>select('node',p),P);
  check(await pg.$('#turnBtn.tg-btn.on')&&(await pg.innerText('#turnBtn')).trim()==='트는함체','node turn button (V495 toggle, colored when on)');
  await pg.screenshot({path:path.join(dir,'shot3.png')});
  await pg.evaluate(()=>setView('before'));
  check(await pg.evaluate("document.querySelectorAll('.turn-mark,.main-mark').length")===0,'no marks in before view');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::main / turn allocation check failed');raise SystemExit(1)
