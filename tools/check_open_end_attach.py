"""V577: 「끝 미정」 케이블 끝을 끌어 RN·함체에 놓기 + 절단 케이블 끝도 Ctrl 없이 손잡이로 끌기.

User (2026-12-28): 끝 미정 자리에 RN이 들어가야 하는데 RN 자료가 내부 자료뿐이라 케이블 내역을 가져와야 함 ->
「12C 끝을 당겨서 놓으면 끝미정은 없어지게」, 「절단케이블 당길 때도 그냥 당겨서 놓을 수 있게」.
- open_end_attach: only the 끝 미정 end moves; core IDs, 내역, signals stay; 끝 미정 spot removed when empty
  (kept when another cable is on it); the RN's ports stay; RN IN joins by the same core ID; a different ID
  does not join; 후도면 gets the same move; one Ctrl+Z restores everything.
- guards: cable without 끝 미정 end, dropping on the far end, dropping on another 끝 미정.
- Browser: grips only when the cable is selected; plain drag of the blue grip onto the RN asks once and
  sends open_end_attach; drop on empty floor sends nothing; a cut cable grip (no Ctrl) sends cable_copy_to.
Made-up names only (public repo)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class OpenEndAttachTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        self.m=b.add_node('MDF',0,0);self.rn0=b.add_node('RN-ONE',400,0,node_type='rn')
        self.rn=b.add_node('RN-TWO',800,-300,node_type='rn');self.h=b.add_node('H-1',400,400)
        self.o=b.add_node('끝 미정',800,0)
        b.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True}),self.o))
        b.ensure_ports(self.rn,{'mp':1,'sp':0,'p':4})
        self.k0=b.add_cable(self.m,self.rn0,'K0','36C','기설');self.k=b.add_cable(self.rn0,self.o,'K1','12C','기설')
        self.cut=b.add_cable(self.m,self.h,'KC','12C','절단')
        for n,cid in ((1,'AA01'),(2,'AA02')):put(b,self.k,n,cid)
        put(b,self.cut,1,'CC01')
        b.conn.execute("UPDATE cores SET detail='D-'||core_id,signal='on'")
        pi={r['label']:r['port_index'] for r in b.conn.execute('SELECT * FROM ports WHERE node_id=?',(self.rn,))}
        self.in_label=next(l for l in pi if l.upper() in ('IN','I_P1'))
        b.conn.execute("UPDATE ports SET core_id='AA01',detail='IN-D' WHERE node_id=? AND label=?",(self.rn,self.in_label))
        b.conn.execute("UPDATE ports SET core_id='PP9' WHERE node_id=? AND label='P1'",(self.rn,))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):
        self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def in_link(self,store):
        idx=store.conn.execute('SELECT port_index FROM ports WHERE node_id=? AND label=?',(self.rn,self.in_label)).fetchone()[0]
        return store.splice_for(self.rn,'PORT:'+self.rn,idx)

    def test_attach_to_rn_same_id_joins_in(self):
        r=self.e(op='open_end_attach',view='before',cable=self.k,to=self.rn)
        self.assertTrue(r['ok'],r);self.assertEqual(r['attach']['node'],self.rn);self.assertTrue(r['attach']['rn']);self.assertTrue(r['attach']['removed'])
        c=self.b.cable(self.k);self.assertEqual({str(c['n1id']),str(c['n2id'])},{self.rn0,self.rn})
        self.assertIsNone(self.b.node(self.o),'끝 미정 spot removed')
        got={x['core_index']:(x['core_id'],x['detail'],x['signal']) for x in self.b.cores(self.k)}
        self.assertEqual(got[1],('AA01','D-AA01','on'));self.assertEqual(got[2],('AA02','D-AA02','on'))
        sp=self.in_link(self.b);self.assertTrue(sp,'RN IN joined by the same core ID')
        self.assertIn(self.k,(sp['cable1_id'],sp['cable2_id']))
        port=self.b.conn.execute('SELECT core_id,detail FROM ports WHERE node_id=? AND label=?',(self.rn,self.in_label)).fetchone()
        self.assertEqual((port[0],port[1]),('AA01','IN-D'),'RN port data stays')
        self.assertEqual(self.b.conn.execute("SELECT core_id FROM ports WHERE node_id=? AND label='P1'",(self.rn,)).fetchone()[0],'PP9')
        a=self.a()
        try:
            c=a.cable(self.k);self.assertEqual({str(c['n1id']),str(c['n2id'])},{self.rn0,self.rn},'after drawing moved too')
            self.assertIsNone(a.node(self.o));self.assertTrue(self.in_link(a),'after: IN joined too')
        finally:a.close()
        self.app.work_view_history({'view':'before'})
        c=self.b.cable(self.k);self.assertIn(self.o,(str(c['n1id']),str(c['n2id'])),'Ctrl+Z puts the end back')
        self.assertIsNotNone(self.b.node(self.o),'Ctrl+Z restores 끝 미정');self.assertFalse(self.in_link(self.b))
        a=self.a()
        try:self.assertIsNotNone(a.node(self.o),'Ctrl+Z restores after too')
        finally:a.close()
        print('PASS drag open end onto RN: cores stay, spot removed, IN joined by same ID, ports kept, after too, one undo')

    def test_different_id_does_not_join(self):
        self.b.conn.execute("UPDATE ports SET core_id='ZZ99' WHERE node_id=? AND label=?",(self.rn,self.in_label));self.b.conn.commit()
        self.e(op='open_end_attach',view='before',cable=self.k,to=self.rn)
        self.assertFalse(self.in_link(self.b),'different ID -> no guess')
        rows=wf.rn_port_cables(self.b,self.rn);self.assertIn(self.k,[x['id'] for x in rows],'cable is offered in the IN number list')
        print('PASS different core ID: no auto join, cable offered for picking')

    def test_other_cable_keeps_spot(self):
        x=self.b.add_cable(self.h,self.o,'K2','12C','기설');self.b.conn.commit()
        self.e(op='open_end_attach',view='before',cable=self.k,to=self.h)
        self.assertIsNotNone(self.b.node(self.o),'spot stays while another cable is on it')
        c=self.b.cable(x);self.assertIn(self.o,(str(c['n1id']),str(c['n2id'])),'other cable untouched')
        c=self.b.cable(self.k);self.assertEqual({str(c['n1id']),str(c['n2id'])},{self.rn0,self.h})
        print('PASS only this cable end moves when another cable is on the open-end spot')

    def test_guards(self):
        with self.assertRaises(ValueError):self.e(op='open_end_attach',view='before',cable=self.k0,to=self.h)
        with self.assertRaises(ValueError):self.e(op='open_end_attach',view='before',cable=self.k,to=self.rn0)
        o2=self.b.add_node('끝 미정',1200,0);self.b.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True}),o2));self.b.conn.commit()
        with self.assertRaises(ValueError):self.e(op='open_end_attach',view='before',cable=self.k,to=o2)
        self.assertIsNotNone(self.b.node(self.o))
        print('PASS guards: no open end, far end, another open end')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            ids=dict(K=self.k,O=self.o,RN=self.rn,K0=self.k0,CUT=self.cut,H=self.h,RN0=self.rn0,M=self.m)
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__IDS__',json.dumps(ids)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: grips only on the selected cable, plain drag onto RN asks then sends open_end_attach, floor drop sends nothing, cut grip sends cable_copy_to without Ctrl')


    def test_browser_rn_pick(self):
        # different IN core ID -> after the drop the RN is selected and the IN number picker opens on this cable
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.b.conn.execute("UPDATE ports SET core_id='ZZ99' WHERE node_id=? AND label=?",(self.rn,self.in_label));self.b.conn.commit()
        page=self.app.work_view_text(live='T')
        r=self.e(op='open_end_attach',view='before',cable=self.k,to=self.rn)
        reply=dict(ok=True,where='전도면',result=r.get('result'),note='',scene=self.app.work_view_live_scene(),attach=r['attach'])
        ports=code['App'].work_view_rn_ports(self.app,{'view':'before','node':self.rn})
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'reply.json').write_text(json.dumps(dict(edit=reply,rn=ports),ensure_ascii=False,default=str),encoding='utf-8')
            ids=dict(K=self.k,O=self.o,RN=self.rn)
            js=d/'run.js';js.write_text(PICK_JS.replace('__IDS__',json.dumps(ids)),encoding='utf-8')
            res=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in res.stdout:print('SKIP chromium not available');return
        self.assertEqual(res.returncode,0,(res.stdout+res.stderr)[-1500:]);self.assertIn('ALLOK',res.stdout,res.stdout[-1500:])
        print('PASS browser: drop on RN with a different IN ID selects the RN and opens the IN number picker on that cable')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const I=__IDS__;
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];const sent=[];let asked=0;
  pg.on('pageerror',e=>errors.push(String(e)));
  pg.on('dialog',async dg=>{asked++;await dg.accept()});
  await pg.route('**/api/**',r=>{const b=r.request().postData();try{const j=JSON.parse(b||'{}');if(j.op)sent.push(j)}catch(e){}r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('before');renderAll()});
  const grips=()=>pg.evaluate(()=>[...document.querySelectorAll('g.end-grip')].map(g=>[g.dataset.cable,g.dataset.end,g.dataset.kind]));
  check((await grips()).length===0,'no grips before selecting');
  await pg.evaluate(k=>{select('cable',k)},I.K);
  let g=await grips();check(g.length===1&&g[0][1]===I.O&&g[0][2]==='open','one open grip on the 끝 미정 end: '+JSON.stringify(g));
  const tip=await pg.evaluate(()=>!!document.querySelector('.open-grip-tip'));check(tip,'side panel tip for the 끝 미정 cable');
  const scr=async(x,y)=>pg.evaluate(([x,y])=>{const m=world.getScreenCTM();return [m.a*x+m.c*y+m.e,m.b*x+m.d*y+m.f]},[x,y]);
  const gripXY=async()=>pg.evaluate(()=>{const c=document.querySelector('g.end-grip circle');const r=c.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]});
  const vb0=await pg.evaluate('JSON.stringify(vb)');
  let p=await gripXY();await pg.mouse.move(p[0],p[1]);await pg.mouse.down();await pg.mouse.move(p[0]+40,p[1]+200,{steps:6});
  check(await pg.$('#copyGhost'),'ghost line while dragging');await pg.mouse.up();await pg.waitForTimeout(150);
  check(!sent.some(s=>s.op==='open_end_attach'),'drop on empty floor sends nothing');check(asked===0,'no question on empty floor');
  check(await pg.evaluate('JSON.stringify(vb)')===vb0,'grip drag does not pan the map');
  const t=await pg.evaluate(n=>[N[n].x,N[n].y],I.RN);const tt=await scr(...t);
  p=await gripXY();await pg.mouse.move(p[0],p[1]);await pg.mouse.down();await pg.mouse.move(tt[0],tt[1],{steps:8});
  const lit=await pg.evaluate(()=>{const c=document.querySelector('#copyGhost circle');return c&&+c.getAttribute('cx')>-9999});check(lit,'target RN lit before dropping');
  if(process.env.SHOT)await pg.screenshot({path:process.env.SHOT});
  await pg.mouse.up();await pg.waitForTimeout(300);
  check(asked===1,'asked once before connecting: '+asked);
  const s=sent.find(x=>x.op==='open_end_attach');check(s&&s.cable===I.K&&s.to===I.RN&&s.view==='before','sent: '+JSON.stringify(sent));
  // the other drawn cables have no grips (normal cable)
  await pg.evaluate(k=>select('cable',k),I.K0);check((await grips()).length===0,'normal cable has no grip');
  // cut cable: plain drag (no Ctrl) of its grip onto a facility = cable_copy_to
  await pg.evaluate(k=>select('cable',k),I.CUT);g=await grips();check(g.length===2&&g.every(x=>x[2]==='cut'),'cut cable grips at both ends: '+JSON.stringify(g));
  const hp=await pg.evaluate(h=>{const c=[...document.querySelectorAll('g.end-grip')].find(g=>g.dataset.end===h).querySelector('circle');const r=c.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]},I.H);
  const to=await scr(...(await pg.evaluate(n=>[N[n].x,N[n].y],I.RN0)));
  await pg.mouse.move(hp[0],hp[1]);await pg.mouse.down();await pg.mouse.move(to[0],to[1],{steps:8});await pg.mouse.up();await pg.waitForTimeout(300);
  const cs=sent.find(x=>x.op==='cable_copy_to');check(cs&&cs.cable===I.CUT&&cs.end===I.H&&cs.to===I.RN0,'cut grip sends cable_copy_to: '+JSON.stringify(sent));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


PICK_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const I=__IDS__;const R=JSON.parse(fs.readFileSync(path.join(dir,'reply.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',r=>{const u=r.request().url(),b=JSON.parse(r.request().postData()||'{}');let body={ok:false,error:'test'};
    if(/\/api\/edit/.test(u)&&b.op==='open_end_attach')body=R.edit;else if(/\/api\/rn_ports/.test(u))body=R.rn;
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('before');renderAll()});
  await pg.evaluate(k=>select('cable',k),I.K);
  await pg.evaluate(([k,o,rn])=>{const c=C[k];copyDrag=null;return dropOpenEnd({c,end:o,far:c.a===o?c.b:c.a,target:N[rn]})},[I.K,I.O,I.RN]);
  await pg.waitForTimeout(400);
  const st=await pg.evaluate(()=>({sel:sel.kind+':'+sel.id,fix:rnFix,cable:rnFixCable[rnFix]||'',row:!!document.querySelector('#rnCmp .rn-fix-row')}));
  check(st.sel==='node:'+I.RN,'RN selected: '+JSON.stringify(st));
  check(st.fix.startsWith(I.RN+'|'),'IN picker open: '+JSON.stringify(st));
  check(st.cable===I.K,'picker uses the dropped cable: '+JSON.stringify(st));
  check(st.row,'picker row shown in RN panel');
  if(process.env.SHOT2)await pg.screenshot({path:process.env.SHOT2});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::open end attach check failed');raise SystemExit(1)
