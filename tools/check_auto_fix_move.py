"""V351: 자동 배분 손보기 (고정 · 번호 옮기기 · 경로 다시 돌리기 · 함체별 케이블 우선순위).

User (2026-12-18): 자동 배분 중 마음에 드는 건 고정, 안 드는 건 쉽게 옮기기,
경로가 다른 건 원하는 곳으로 다시 돌리기, 함체마다 케이블 우선순위 = 그 순서로 배정."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_main_turn_allocation import Base,copy_after,join,sig
from check_work_views import FakeApp,put


class Fixture(Base):
    """M -XB(144C 절단)- B and M -XS(36C 절단)- B both carry number 1, plus
    S2 on XS #2. 기설 KB1/KS1 at M, KB2/KS2 at B. Also a detour M-Q-B."""
    def setUp(self):
        super().setUp();b=self.before
        self.na=b.add_node('A',0,0);self.nd=b.add_node('D',0,300);self.nm=b.add_node('M',300,0)
        self.nb=b.add_node('B',600,0);self.nc=b.add_node('C',900,0);self.ne=b.add_node('E',900,300);self.nq=b.add_node('Q',450,300)
        self.kb1=b.add_cable(self.na,self.nm,'KB1','144C','기설');self.ks1=b.add_cable(self.nd,self.nm,'KS1','36C','기설')
        self.xb=b.add_cable(self.nm,self.nb,'XB','144C','절단');self.xs=b.add_cable(self.nm,self.nb,'XS','36C','절단')
        self.kb2=b.add_cable(self.nb,self.nc,'KB2','144C','기설');self.ks2=b.add_cable(self.nb,self.ne,'KS2','36C','기설')
        for k1,x,k2,cid,n in ((self.kb1,self.xb,self.kb2,'BIG',1),(self.ks1,self.xs,self.ks2,'SMALL',1),(self.ks1,self.xs,self.ks2,'S2',2)):
            for c in (k1,x,k2):put(b,c,n,cid);sig(b,c,n,'on')
            join(b,self.nm,(k1,n),(x,n));join(b,self.nb,(x,n),(k2,n))
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.kb1

    def test_fix_and_move(self):
        new,r=self.new_cable(self.nm,self.nb)
        self.assertEqual(self.num(new,'BIG'),[1]);small=self.num(new,'SMALL')[0]
        # move SMALL to 30 (free): joins follow, placement becomes fixed
        r=self.e(op='auto_move',view='during',cable=new,n=small,to=30,unit=False,path=True)
        self.assertEqual(self.num(new,'SMALL'),[30]);self.assertTrue(self.spliced(self.nm,(self.ks1,1),(new,30)));self.assertTrue(self.spliced(self.nb,(new,30),(self.ks2,1)))
        self.assertIn(f'{new}#30',r['scene']['auto']['fixed'],'moved placement is fixed')
        # 다시 배치 does not move it back
        self.e(op='auto_new',view='during',what='run');self.assertEqual(self.num(new,'SMALL'),[30],'fixed survives re-run')
        # swap with BIG: both trade places, joins too
        self.e(op='auto_move',view='during',cable=new,n=30,to=1,unit=False,path=True)
        self.assertEqual((self.num(new,'SMALL'),self.num(new,'BIG')),([1],[30]))
        self.assertTrue(self.spliced(self.nm,(self.kb1,1),(new,30)));self.assertTrue(self.spliced(self.nm,(self.ks1,1),(new,1)))
        self.e(op='auto_new',view='during',what='run');self.assertEqual(self.num(new,'BIG'),[30],'swapped core fixed too')
        # unfix all -> re-run puts BIG back at 1
        self.e(op='auto_new',view='during',what='unfix',id='*');self.e(op='auto_new',view='during',what='run')
        self.assertEqual(self.num(new,'BIG'),[1],'unfixed -> automatic again')
        # fix one -> it stays when the main changes
        s2=self.num(new,'S2')[0];self.e(op='auto_new',view='during',what='fix',id='S2')
        self.e(op='auto_new',view='during',what='main',cable=self.ks1)
        self.assertEqual(self.num(new,'S2'),[s2],'fixed core does not move on a main change');self.assertEqual(self.num(new,'SMALL'),[1])
        # unit move: 1~12 -> 25~36 keeps order
        self.e(op='auto_move',view='during',cable=new,n=1,to=25,unit=True,path=True)
        got={v:n for n,v in self.ids(new).items() if v}
        self.assertEqual(got['SMALL'],25);self.assertEqual(got['S2'],s2+24 if s2<=12 else s2,'only the unit of number 1 moves')
        with self.assertRaises(ValueError):self.e(op='auto_move',view='during',cable=new,n=25,to=999,unit=False)
        with self.assertRaises(ValueError):self.e(op='auto_move',view='during',cable=self.kb1,n=1,to=2,unit=False)
        # one Ctrl+Z undoes the last move
        self.app.work_view_history({'view':'during'})
        self.assertEqual(self.num(new,'SMALL'),[1])
        print('PASS fix keeps a placement, move swaps numbers + joins, unit move, undo')

    def test_via_reroute(self):
        new,_=self.new_cable(self.nm,self.nb);q1,_=self.new_cable(self.nm,self.nq,'36C');q2,_=self.new_cable(self.nq,self.nb,'36C')
        self.assertTrue(self.num(new,'S2'))
        r=self.e(op='auto_new',view='during',what='via',id='S2',nodes=[self.nq])
        self.assertEqual(self.num(new,'S2'),[],'off the direct cable');self.assertTrue(self.num(q1,'S2'));self.assertTrue(self.num(q2,'S2'))
        self.assertEqual(r['scene']['auto']['via'],{'s2':[self.nq]})
        self.e(op='auto_new',view='during',what='run');self.assertTrue(self.num(q1,'S2'),'stays on the chosen route')
        self.e(op='auto_new',view='during',what='via',id='S2',nodes=[])
        self.assertTrue(self.num(new,'S2'),'back to the automatic route')
        r=self.e(op='auto_new',view='during',what='via',id='S2',nodes=[self.nc])
        self.assertTrue([p for p in r['scene']['auto']['problems'] if p['id']=='S2'],'no 신설 cable through C -> listed')
        print('PASS via: core rerouted through the chosen node, back to auto, impossible route listed')

    def test_node_priority(self):
        # priority at M: KS1 above KB1 -> SMALL claims number 1 although BIG is bigger
        r=self.e(op='auto_new',view='during',what='prio',node=self.nm,order=[self.ks1,self.kb1])
        new,r=self.new_cable(self.nm,self.nb)
        self.assertEqual(self.num(new,'SMALL'),[1],'higher priority at the node keeps its number');self.assertNotEqual(self.num(new,'BIG'),[1])
        self.assertEqual(r['scene']['auto']['prio'],{self.nm:[self.ks1,self.kb1]})
        self.e(op='auto_new',view='during',what='prio',node=self.nm,order=[])
        self.assertEqual(self.num(new,'BIG'),[1],'cleared -> capacity order again')
        print('PASS per-node cable priority decides who gets the number')

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function autoEditTools','function prioBox','auto_move','📌 이 배분 고정','이 경로로 다시 돌리기','케이블 우선순위'):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        new,_=self.new_cable(self.nm,self.nb);self.e(op='auto_new',view='during',what='fix',id='BIG')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(new)).replace('__M__',json.dumps(self.nm)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            for name in ('shot.png','shot2.png'):
                if os.environ.get('AUTO_SHOT') and (d/name).exists():shutil.copy(d/name,os.environ['AUTO_SHOT']+'-'+name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: fix / move / via tools in the core editor, node priority list')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,M=__M__;
  await pg.evaluate(k=>{setView('during');select('cable',k);editN=1;renderCable(C[k])},K);
  const t=await pg.innerText('#side');
  check(t.includes('고정 풀기')&&t.includes('옮기기')&&t.includes('이 경로로 다시 돌리기'),'core editor tools: '+t.slice(0,600));
  check(t.includes('📌 고정'),'fixed tag');
  await pg.selectOption('#avSel',{index:1});await pg.click('#avAdd');
  check((await pg.innerText('.via-list')).includes('1.'),'via draft chip');
  await pg.screenshot({path:path.join(dir,'shot.png')});
  await pg.evaluate(m=>select('node',m),M);await pg.evaluate(()=>{const d=document.getElementById('nodeMore');if(d){d.open=true;nodeMoreOpen=true}}).then(()=>pg.click('.prio-box summary'));
  const p=await pg.innerText('.prio-box');check(p.includes('KB1')&&p.includes('KS1'),'priority list: '+p);
  await pg.click('.prio-box [data-pd="0"]');
  await pg.screenshot({path:path.join(dir,'shot2.png')});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::auto fix / move / via / priority check failed');raise SystemExit(1)
