"""V495: 후도면 절단 케이블 끝 옮기기.

User (2026-12-27): a cable set to 절단 in 전도면 must also be in 후도면. Its end on a
철거 함체 (not in 후도면) is a black circle; dragging it onto another 함체 connects
it there (cores, IDs, 내역 follow; 전도면 unchanged). 현황 lists 「연결할 곳 없는
절단 케이블 N개」. A moved end can be dragged again (cable_copy_move) or undone.

- Logic: cable_copy_to from the 후도면 page, cable_copy_move re-places the moved end
  (old joins off, joins again with cables already moved to the new 함체), undo.
- Browser: 후도면 shows the cut cable + circle at the 철거 end, 현황 box, dragging
  the circle sends cable_copy_to; after the move the cut cable is hidden, the copy is
  shown, Ctrl+drag of its moved end sends cable_copy_move."""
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


class CutEndAfterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.n0=b.add_node('MDF',-300,0);self.ga=b.add_node('GA',0,0);self.na=b.add_node('NA',300,0);self.ma=b.add_node('MA',600,0)
        self.nn=b.add_node('NEW1',300,240);self.n2=b.add_node('NEW2',300,-240)
        self.k0=b.add_cable(self.n0,self.ga,'K0','12C','기설');self.k1=b.add_cable(self.ga,self.na,'K1','12C','절단');self.k2=b.add_cable(self.na,self.ma,'K2','12C','절단')
        for n in (1,2,3):
            for cab in (self.k0,self.k1,self.k2):put(b,cab,n,f'C{n}')
            b.conn.execute("UPDATE cores SET detail=?,signal='on' WHERE core_index=? AND core_id=?",(f'D{n}',n,f'C{n}'))
            join(b,self.ga,(self.k0,n),(self.k1,n));join(b,self.na,(self.k1,n),(self.k2,n))
        b.conn.execute("UPDATE nodes SET status='철거' WHERE id=?",(self.na,))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)

    def test_scene_roles(self):
        scene=self.app.work_view_live_scene();cs={c['id']:c for c in scene['cables']};ns={n['id']:n for n in scene['nodes']}
        self.assertEqual(cs[self.k1]['role'],'절단');self.assertTrue(cs[self.k1]['in_after']);self.assertFalse(cs[self.k1]['copied'])
        self.assertEqual(ns[self.na]['role'],'철거')
        print('PASS scene: cut cable in after, removed node role')

    def test_move_and_move_again(self):
        r=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn);n1=r['new_cable'];self.assertTrue(n1)
        r=self.e(op='cable_copy_to',view='during',cable=self.k2,end=self.na,to=self.nn);n2=r['new_cable']
        a=self.a()
        try:self.assertTrue(a.splice_for(self.nn,n1,1),'joined at NEW1')
        finally:a.close()
        scene=self.app.work_view_live_scene();cs={c['id']:c for c in scene['cables']}
        self.assertEqual(cs[n1]['src'],self.k1,'copy knows its cut cable');self.assertTrue(cs[self.k1]['copied'])
        # move K1's copy end from NEW1 to NEW2: NEW1 joins go, nothing to join at NEW2 yet
        r=self.e(op='cable_copy_move',view='after',cable=self.k1,to=self.n2);self.assertEqual(r['new_cable'],n1)
        a=self.a()
        try:
            c=a.cable(n1);self.assertEqual({str(c['n1id']),str(c['n2id'])},{self.ga,self.n2})
            self.assertFalse(a.splice_for(self.nn,n1,1),'old joins removed')
            self.assertTrue(a.splice_for(self.ga,n1,1),'far end joins kept')
            self.assertEqual([a.core(n1,n)['core_id'] for n in (1,2,3)],['C1','C2','C3'],'cores stay')
        finally:a.close()
        # K2's copy to NEW2 too -> joined again there
        r=self.e(op='cable_copy_move',view='after',cable=self.k2,to=self.n2)
        self.assertIn('3',r['result'])
        a=self.a()
        try:
            for n in (1,2,3):
                sp=a.splice_for(self.n2,n1,n);self.assertTrue(sp and n2 in (sp['cable1_id'],sp['cable2_id']),f'rejoined #{n}')
        finally:a.close()
        self.assertEqual(self.b.cable(self.k1)['n2id'],self.na,'before never changes')
        self.app.work_view_history({'view':'after'})
        a=self.a()
        try:c=a.cable(n2);self.assertIn(self.nn,(str(c['n1id']),str(c['n2id'])),'Ctrl+Z puts the end back')
        finally:a.close()
        with self.assertRaises(ValueError):self.e(op='cable_copy_move',view='after',cable=self.k1,to=self.ga)
        with self.assertRaises(ValueError):self.e(op='cable_copy_move',view='before',cable=self.k1,to=self.nn)
        print('PASS move cut end, move again (old joins off, rejoin at new), undo, guards')

    def _browser(self,script,**rep):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return None
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            for k,v in rep.items():script=script.replace(k,json.dumps(v))
            js=d/'run.js';js.write_text(script,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return None
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        return r

    def test_browser_dot_drag(self):
        if self._browser(DOT_JS,__K__=self.k1,__END__=self.na,__TO__=self.nn):
            print('PASS browser: after view shows cut cable + black circle at removed end, status box, drag sends cable_copy_to')

    def test_browser_redo(self):
        n1=self.e(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn)['new_cable']
        if self._browser(REDO_JS,__K__=self.k1,__N1__=n1,__TO__=self.n2,__OLD__=self.nn):
            print('PASS browser: moved cut cable hidden, copy shown, Ctrl+drag moved end sends cable_copy_move')


HEAD=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];let sent=null;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData();if(b&&b.includes('cable_copy'))sent=JSON.parse(b);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('after');renderAll()});
  const scr=async(x,y)=>pg.evaluate(([x,y])=>{const m=world.getScreenCTM();return [m.a*x+m.c*y+m.e,m.b*x+m.d*y+m.f]},[x,y]);
"""
TAIL=r"""
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""
DOT_JS=HEAD+r"""
  const K=__K__,END=__END__,TO=__TO__;
  check(await pg.evaluate(k=>!!document.querySelector(`g.cable[data-id="${k}"]`),K),'cut cable shown in after');
  const dot=await pg.evaluate(k=>{const g=document.querySelector(`g.cut-end[data-cable="${k}"]`);return g?g.dataset.end:null},K);
  check(dot===END,'black circle at removed end: '+dot);
  const dash=await pg.evaluate(()=>(document.getElementById('cutLoose')||{}).textContent||'');
  check(dash.includes('2'),'status box counts 2 cut cables: '+dash);
  const p0=await pg.evaluate(e=>[N[e].x,N[e].y],END),t0=await pg.evaluate(t=>[N[t].x,N[t].y],TO);
  // the circle sits on the K1 and K2 ends; pick K1's group
  const box=await pg.evaluate(k=>{const r=document.querySelector(`g.cut-end[data-cable="${k}"] circle:last-of-type`).getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]},K);
  const t=await scr(...t0);
  await pg.evaluate(k=>{document.querySelectorAll('g.cut-end').forEach(g=>{if(g.dataset.cable!==k)g.remove()})},K);
  await pg.mouse.move(box[0],box[1]);await pg.mouse.down();await pg.mouse.move(t[0],t[1],{steps:8});
  check(await pg.$('#copyGhost'),'ghost line while dragging');
  if(process.env.CUT_SHOT)await pg.screenshot({path:process.env.CUT_SHOT});
  await pg.mouse.up();await pg.waitForTimeout(150);
  check(sent&&sent.op==='cable_copy_to'&&sent.cable===K&&sent.end===END&&sent.to===TO,'sent: '+JSON.stringify(sent));
"""+TAIL
REDO_JS=HEAD+r"""
  const K=__K__,N1=__N1__,TO=__TO__,OLD=__OLD__;
  check(!(await pg.evaluate(k=>!!document.querySelector(`g.cable[data-id="${k}"]`),K)),'moved cut cable hidden in after');
  check(await pg.evaluate(k=>!!document.querySelector(`g.cable[data-id="${k}"]`),N1),'copy shown in after');
  const dash=await pg.evaluate(()=>(document.getElementById('cutLoose')||{}).textContent||'');
  check(dash.includes('1'),'one cut cable left: '+dash);
  const pts=await pg.evaluate(([k,o,t])=>{const c=C[k];const A=N[c.a],B=N[c.b],O=N[o];const near=c.a===o?[A.x+(B.x-A.x)*0.15,A.y+(B.y-A.y)*0.15]:[B.x+(A.x-B.x)*0.15,B.y+(A.y-B.y)*0.15];return {near,t:[N[t].x,N[t].y]}},[N1,OLD,TO]);
  const p=await scr(...pts.near),t=await scr(...pts.t);
  await pg.keyboard.down('Control');await pg.mouse.move(p[0],p[1]);await pg.mouse.down();await pg.mouse.move(t[0],t[1],{steps:8});
  await pg.mouse.up();await pg.keyboard.up('Control');await pg.waitForTimeout(150);
  check(sent&&sent.op==='cable_copy_move'&&sent.cable===K&&sent.to===TO,'sent: '+JSON.stringify(sent));
"""+TAIL

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::cut end after check failed');raise SystemExit(1)
