"""V258: 전+후도면 절단 케이블 끝을 Ctrl+끌어서 다른 함체에 놓기 + 케이블 눌러 끌면 화면 안 움직임.

- 가-나 (절단) end 나 dropped on 나-신설 -> 신설 가-나신설 with the same spec,
  numbers, core IDs, 내역, signal; 가 splices move to it; 가-나 numbers emptied
  in 후도면 only; 나-마 copied the same way -> joined again at 나-신설.
- Ctrl+Z undoes one copy.
- Browser: Ctrl+drag sends cable_copy_to (end 나, to 나-신설); a plain drag on
  a cable does not pan the map."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class CopyDragTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.n0=b.add_node('MDF',-300,0);self.ga=b.add_node('GA',0,0);self.na=b.add_node('NA',300,0);self.ma=b.add_node('MA',600,0);self.nn=b.add_node('NA-NEW',300,240)
        self.k0=b.add_cable(self.n0,self.ga,'K0','12C','기설');self.k1=b.add_cable(self.ga,self.na,'K1','12C','절단');self.k2=b.add_cable(self.na,self.ma,'K2','12C','절단')
        for n in (1,2,3):
            for cab in (self.k0,self.k1,self.k2):put(b,cab,n,f'C{n}')
            b.conn.execute("UPDATE cores SET detail=?,signal='on' WHERE core_index=? AND core_id=?",(f'D{n}',n,f'C{n}'))
            join(b,self.ga,(self.k0,n),(self.k1,n));join(b,self.na,(self.k1,n),(self.k2,n))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)

    def test_copy_two_and_rejoin(self):
        r=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)
        n1=r['new_cable'];self.assertTrue(n1)
        a=self.a()
        try:
            c=a.cable(n1);self.assertEqual((c['status'],c['spec'],{str(c['n1id']),str(c['n2id'])}),('신설','12C',{self.ga,self.nn}))
            got={r2['core_index']:(r2['core_id'],r2['detail'],r2['signal']) for r2 in a.cores(n1)}
            self.assertEqual(got[2],('C2','D2','on'))
            self.assertEqual(str(a.core(self.k1,2)['core_id'] or ''),'','cut cable emptied in after')
            self.assertTrue(a.splice_for(self.ga,n1,1),'far end splices moved')
        finally:a.close()
        self.assertEqual(self.b.core(self.k1,2)['core_id'],'C2','before never changes')
        r=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn)
        n2=r['new_cable']
        a=self.a()
        try:
            for n in (1,2,3):
                sp=a.splice_for(self.nn,n1,n);self.assertTrue(sp,f'joined at NA-NEW #{n}')
                self.assertIn(n2,(sp['cable1_id'],sp['cable2_id']))
        finally:a.close()
        scene=self.app.work_view_live_scene();cs={c['id']:c for c in scene['cables']}
        self.assertTrue(cs[n1]['moved'] and cs[n2]['moved'],'copies flagged as moved cut cables');self.assertFalse(cs[self.k1]['moved'])
        self.assertTrue(cs[self.k1]['copied'])
        with self.assertRaises(ValueError):self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.ma)
        a=self.a()
        try:self.assertEqual(sum(1 for c in a.cables() if str(c['status'])=='신설'),2,'second drag of the same cut cable makes no copy')
        finally:a.close()
        a=self.a()
        try:self.assertEqual(a.cable(n1)['cable_id'],'K1','keeps the cut cable ID')
        finally:a.close()
        self.app.work_view_history({'view':'during'})
        a=self.a()
        try:self.assertIsNone(a.cable(n2),'Ctrl+Z removes the second copy');self.assertIsNotNone(a.cable(n1))
        finally:a.close()
        r=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn);self.assertTrue(r['new_cable'],'after undo it can be moved again')
        print('PASS copy cut cable end to new facility, cores copied, far splices moved, rejoined, only once, undo')

    def test_only_signal_on_moves(self):
        # V272 (user): only 신호 ON cores move; an OFF core stays on the cut
        # cable and follows (auto placement) once it is switched ON in 전도면.
        # V274: 신호확인필요 moves too; OFF / 양단신호 안맞음 stays.
        self.b.conn.execute("UPDATE cores SET signal='off' WHERE core_index=3");self.b.conn.commit()
        a=self.a();a.conn.execute("UPDATE cores SET signal='off' WHERE core_index=3");a.conn.commit();a.close()
        n1=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)['new_cable']
        r=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn);n2=r['new_cable']
        self.assertIn('2',r['result'])
        a=self.a()
        try:
            for cab in (n1,n2):
                self.assertEqual([str(a.core(cab,n)['core_id'] or '') for n in (1,2,3)],['C1','C2',''],'only ON cores copied')
            # V493 (user): an OFF 작업코어 has no 내역 in 후도면 cables (comes back when switched ON)
            self.assertEqual(str(a.core(self.k2,3)['core_id'] or ''),'','OFF core emptied in after (V493)')
            self.assertEqual(str(a.core(self.k2,1)['core_id'] or ''),'','ON core emptied on the cut cable')
            self.assertFalse(a.splice_for(self.ga,self.k1,3),'OFF core join removed in after (V493)')
            self.assertFalse(a.splice_for(self.nn,n2,3),'OFF core not joined at the new facility')
        finally:a.close()
        # V329: a signal is saved on that number only, so switch every end ON
        for cab in (self.k0,self.k1):self.e(op='core_signal',view='before',cable=cab,n=3,signal='on')
        r=self.e(op='core_signal',view='before',cable=self.k2,n=3,signal='on')
        a=self.a()
        try:
            self.assertEqual(str(a.core(n2,3)['core_id'] or ''),'C3','switched ON later -> follows to the moved cable')
            self.assertEqual(str(a.core(n1,3)['core_id'] or ''),'C3')
            self.assertEqual(str(a.core(self.k2,3)['core_id'] or ''),'')
        finally:a.close()
        print('PASS only signal ON cores move; OFF core stays, follows when switched ON')

    def test_copy_shares_and_keeps_numbers(self):
        # V274 (user): the moved copy is not re-placed: a core switched on later
        # goes to the same number, and it shares the cut cable's 내역 (전도면).
        self.b.conn.execute("UPDATE cores SET signal='off' WHERE core_index=3");self.b.conn.commit()
        a=self.a();a.conn.execute("UPDATE cores SET signal='off' WHERE core_index=3");a.conn.commit();a.close()
        n1=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)['new_cable']
        n2=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn)['new_cable']
        with self.b.action('field rename'):self.b.conn.execute("UPDATE cores SET core_id='C1X',detail='새내역' WHERE cable_id=? AND core_index=1",(self.k1,))
        r=self.e(op='auto_new',view='during',what='run');self.assertIn('내역',r.get('note','')+str(r.get('result','')))
        a=self.a()
        try:
            row=a.core(n1,1);self.assertEqual((row['core_id'],row['detail']),('C1X','새내역'),'copy shares the cut cable 내역')
        finally:a.close()
        self.e(op='core_signal',view='before',cable=self.k1,n=3,signal='on')
        self.e(op='core_signal',view='before',cable=self.k0,n=3,signal='on')
        self.e(op='core_signal',view='before',cable=self.k2,n=3,signal='on')
        a=self.a()
        try:
            self.assertEqual(str(a.core(n1,3)['core_id'] or ''),'C3','same number on the moved copy')
            self.assertEqual(str(a.core(n2,3)['core_id'] or ''),'C3')
            self.assertTrue(a.splice_for(self.ga,n1,3));sp=a.splice_for(self.nn,n1,3);self.assertTrue(sp and n2 in (sp['cable1_id'],sp['cable2_id']))
            self.assertEqual(sum(1 for n in range(1,13) if str(a.core(n1,n)['core_id'] or '')),3,'nothing re-placed')
        finally:a.close()
        print('PASS moved copy keeps numbers and shares the cut cable info')

    def test_removed_cable_copy_is_plain_new(self):
        # V275 (user): Ctrl+dragging a 철거 cable makes a plain 신설 cable (no
        # yellow star 옮긴 절단) with the same cores; it still shares the 내역.
        for st in (self.b,):
            st.conn.execute("UPDATE cables SET status='철거' WHERE id=?",(self.k2,));st.conn.commit()
        a=self.a();a.conn.execute("UPDATE cables SET status='철거' WHERE id=?",(self.k2,));a.conn.commit();a.close()
        n2=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn)['new_cable']
        n1=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)['new_cable']
        scene=self.app.work_view_live_scene();cs={c['id']:c for c in scene['cables']}
        self.assertEqual(cs[n2]['role'],'신설');self.assertFalse(cs[n2]['moved'],'removed-cable copy is a plain new cable')
        self.assertTrue(cs[n1]['moved'],'cut-cable copy keeps the yellow star')
        a=self.a()
        try:self.assertEqual([str(a.core(n2,n)['core_id'] or '') for n in (1,2,3)],['C1','C2','C3'])
        finally:a.close()
        with self.b.action('rename'):self.b.conn.execute("UPDATE cores SET detail='D2X' WHERE cable_id=? AND core_index=2",(self.k2,))
        self.e(op='auto_new',view='during',what='run')
        a=self.a()
        try:self.assertEqual(a.core(n2,2)['detail'],'D2X','shares the removed cable info')
        finally:a.close()
        print('PASS removed-cable drag -> plain new cable, same cores, shared info')

    def test_auto_placed_cores_come_back_and_move(self):
        # V276 (user): cores 신설 자동 배치 had put on another 신설 cable still go
        # with the dragged cut cable (내역 and joins), not empty numbers.
        r=self.e(op='cable_add',view='during',a=self.ga,b=self.ma,status='신설',spec='12C',cable_id='S',lot='')
        s=r['result']
        a=self.a()
        try:self.assertEqual(str(a.core(s,1)['core_id'] or ''),'C1','placed on the new cable first');self.assertEqual(str(a.core(self.k1,1)['core_id'] or ''),'')
        finally:a.close()
        n1=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)['new_cable']
        a=self.a()
        try:
            self.assertEqual([(a.core(n1,n)['core_id'],a.core(n1,n)['detail']) for n in (1,2,3)],[('C1','D1'),('C2','D2'),('C3','D3')])
            self.assertTrue(a.splice_for(self.ga,n1,1),'far end joined')
            self.assertEqual(sum(1 for n in range(1,13) if str(a.core(s,n)['core_id'] or '')=='C1'),0,'taken back from the other new cable')
        finally:a.close()
        print('PASS auto-placed cores come back and move with the dragged cut cable')

    def test_none_on_message(self):
        self.b.conn.execute("UPDATE cores SET signal='off'");self.b.conn.commit()
        a=self.a();a.conn.execute("UPDATE cores SET signal='off'");a.conn.commit();a.close()
        r=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn)
        self.assertIn('옮길 코어가 없어서',r['result'])
        print('PASS all OFF -> moved without cores + tells the user')

    def test_unknown_moves_and_signal_shown(self):
        # V274 (user): 신호확인필요 cores move as well; the 전도면 signal of the cut
        # core (ON on the cut cable itself) is shown on the moved copy.
        self.b.conn.execute("UPDATE cores SET signal=''");self.b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=2",(self.k2,));self.b.conn.commit()
        a=self.a();a.conn.execute("UPDATE cores SET signal=''");a.conn.commit();a.close()
        r=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn);n2=r['new_cable']
        self.assertIn('코어 3개 옮김',r['result'])
        a=self.a()
        try:
            self.assertEqual([str(a.core(n2,n)['core_id'] or '') for n in (1,2,3)],['C1','C2','C3'])
            self.assertEqual(str(a.core(n2,2)['signal'] or ''),'on','cut-cable ON goes to the copy')
        finally:a.close()
        rows={r['n']:r for r in self.app.work_view_live_scene()['cores'][n2]}
        self.assertEqual(rows[2]['sa'],'on')
        print('PASS unknown-signal cores move too, cut-cable ON shown on the moved copy')

    def test_guards(self):
        with self.assertRaises(ValueError):self.e(op='cable_copy_to',view='during',cable=self.k0,end=self.ga,to=self.nn)
        with self.assertRaises(ValueError):self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.ga)
        with self.assertRaises(ValueError):self.e(op='cable_copy_to',view='before',cable=self.k1,end=self.na,to=self.nn)
        print('PASS only cut/removed cables, other facility, during view')

    def test_browser_moved_style(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        n1=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)['new_cable']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(STYLE_JS.replace('__K__',json.dumps(n1)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: moved cable drawn as cut (solid red) with yellow stars in during view, red in after (V533), hidden in before')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k1)).replace('__END__',json.dumps(self.na)).replace('__TO__',json.dumps(self.nn)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: Ctrl+drag sends cable_copy_to, plain drag on a cable does not pan')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];let sent=null;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData();if(b&&b.includes('cable_copy_to'))sent=JSON.parse(b);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('during');renderAll()});
  const K=__K__,END=__END__,TO=__TO__;
  const scr=async(x,y)=>pg.evaluate(([x,y])=>{const m=world.getScreenCTM();return [m.a*x+m.c*y+m.e,m.b*x+m.d*y+m.f]},[x,y]);
  const pts=await pg.evaluate(([k,t])=>{const c=C[k],A=N[c.a],B=N[c.b];return {a:[A.x,A.y],b:[B.x,B.y],t:[N[t].x,N[t].y],end:c.b}},[K,TO]);
  const nearEnd=END===pts.end?[pts.a[0]+(pts.b[0]-pts.a[0])*0.8,pts.a[1]+(pts.b[1]-pts.a[1])*0.8]:[pts.a[0]+(pts.b[0]-pts.a[0])*0.2,pts.a[1]+(pts.b[1]-pts.a[1])*0.2];
  const mid=[pts.a[0]+(pts.b[0]-pts.a[0])*0.35,pts.a[1]+(pts.b[1]-pts.a[1])*0.35];
  const vb0=await pg.evaluate('JSON.stringify(vb)');
  let p=await scr(...mid);await pg.mouse.move(p[0],p[1]);await pg.mouse.down();await pg.mouse.move(p[0]+120,p[1]+90,{steps:5});await pg.mouse.up();
  check(await pg.evaluate('JSON.stringify(vb)')===vb0,'plain drag on a cable must not pan');
  p=await scr(...nearEnd);const t=await scr(...pts.t);
  await pg.keyboard.down('Control');await pg.mouse.move(p[0],p[1]);await pg.mouse.down();
  await pg.mouse.move(t[0],t[1],{steps:8});
  check(await pg.$('#copyGhost'),'ghost line while dragging');
  if(process.env.COPY_SHOT)await pg.screenshot({path:process.env.COPY_SHOT});
  await pg.mouse.up();await pg.keyboard.up('Control');await pg.waitForTimeout(150);
  check(sent&&sent.op==='cable_copy_to'&&sent.cable===K&&sent.end===END&&sent.to===TO&&sent.view==='during','sent: '+JSON.stringify(sent));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

STYLE_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__;
  await pg.evaluate(()=>{setView('before');renderAll()});
  check(!(await pg.evaluate(k=>!!document.querySelector(`g.cable[data-id="${k}"]`),K)),'moved cable must not be shown in before');
  for(const v of ['during','after']){
    await pg.evaluate(v=>{setView(v);renderAll()},v);
    const info=await pg.evaluate(k=>{const g=document.querySelector(`g.cable[data-id="${k}"]`);if(!g)return null;const stars=[...g.querySelectorAll('polygon')].map(p=>p.getAttribute('fill')).filter(f=>f!=='#f6f8fb');  /* V523 halo */
      const dashes=[...g.querySelectorAll('path')].map(p=>p.getAttribute('stroke-dasharray')).filter(Boolean);return {stars,dashes}},K);
    check(info,'moved cable shown in '+v);
    check(info.stars.length&&info.stars.every(f=>f===(v==='after'?'#ff1744':'#facc15')),v+' stars (V533: 후도면 red, during yellow): '+JSON.stringify(info));
    check(!info.dashes.length,v+' solid like a cut cable: '+JSON.stringify(info));
    if(process.env.COPY_SHOT)await pg.screenshot({path:process.env.COPY_SHOT.replace('.png','-'+v+'.png')});
  }
  await pg.evaluate(()=>{setView('during');renderAll()});
  const other=await pg.evaluate(()=>[...document.querySelectorAll('g.cable polygon')].map(p=>p.getAttribute('fill')));
  check(other.includes('#ff1744'),'ordinary cut cable keeps red stars');
  if(process.env.COPY_SHOT)await pg.screenshot({path:process.env.COPY_SHOT});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::cable copy drag check failed');raise SystemExit(1)
