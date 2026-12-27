"""V425: 마우스 오른쪽 클릭으로 시설 종류·케이블 상태 바꾸기.

User (2026-12-24): 함체로 만들어놨는데 IJP나 가입자로 바꿀수 있게 해줘. 마우스 오른쪽클릭해서
바꿀수없나? 케이블도 마우스 오른쪽클릭해서 철거나 그런걸로 바꾸고싶고.
- 함체·RN·가입자 우클릭 -> 종류(함체·RN·가입자·중계기·IJP) + 상태 메뉴, 케이블 우클릭 -> 상태 메뉴
- 종류 바꾸기 = op node_type: 전도면·후도면 둘 다, Ctrl+Z 한 번에 둘 다 되돌림
- 포트 내용(RN·가입자 포트 코어ID·연결)이 지워질 때는 먼저 물어봄 (confirm), 함체 안 코어 연결은 그대로
- 잠긴 함체 / RN 교체 짝이 있는 RN 은 거절
- 케이블 상태는 「정보 고치기」와 같은 cable_info 로 저장"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_main_turn_allocation import Base,copy_after,join
from check_work_views import FakeApp,put


def scene_node(r,key):
    return next(n for n in r['scene']['nodes'] if n['id']==key)


class NodeTypeMenu(Base):
    """A -K1- X -K2- B (X 함체, 1번 접속), R = RN with port P1 joined to K3 #1 (B -K3- R)."""
    def setUp(self):
        super().setUp();b=self.before
        self.na=b.add_node('A',0,0);self.nx=b.add_node('X',300,0);self.nb=b.add_node('B',600,0)
        self.nr=b.add_node('R',900,0,'rn')
        self.k1=b.add_cable(self.na,self.nx,'K1','12C','기설');self.k2=b.add_cable(self.nx,self.nb,'K2','12C','기설')
        self.k3=b.add_cable(self.nb,self.nr,'K3','12C','기설')
        for c in (self.k1,self.k2,self.k3):put(b,c,1,'C-1')
        join(b,self.nx,(self.k1,1),(self.k2,1));join(b,self.nb,(self.k2,1),(self.k3,1))
        b.conn.execute("UPDATE ports SET core_id='C-1',detail='RN IN' WHERE node_id=? AND port_index=1",(self.nr,))
        b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.nr,'PORT:'+self.nr,1,self.k3,1));b.conn.commit()
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.k1

    def node_row(self,side,key):
        st=self.before if side=='before' else self.after()
        try:
            r=st.node(key);return (str(r['type']),json.loads(r['extra_json'] or '{}').get('subscriberKind'))
        finally:
            if side!='before':st.close()

    def count(self,side,sql,args):
        st=self.before if side=='before' else self.after()
        try:return st.conn.execute(sql,args).fetchone()[0]
        finally:
            if side!='before':st.close()

    def test_hamche_to_ijp_both_drawings_and_undo(self):
        r=self.e(op='node_type',view='before',node=self.nx,type='sub',kind='ijp')
        self.assertTrue(r['ok'],r);self.assertEqual(scene_node(r,self.nx)['type_label'],'IJP')
        self.assertEqual(self.node_row('before',self.nx),('sub','ijp'))
        self.assertEqual(self.node_row('after',self.nx),('sub','ijp'),'mirrored to 후도면')
        self.assertTrue(self.count('before','SELECT COUNT(*) FROM ports WHERE node_id=?',(self.nx,)),'IJP gets ports')
        self.assertEqual(self.count('before','SELECT COUNT(*) FROM splices WHERE node_id=?',(self.nx,)),1,'inner splice kept')
        # 가입자 <-> IJP: only the kind changes, no question
        r=self.e(op='node_type',view='after',node=self.nx,type='sub',kind='subscriber')
        self.assertTrue(r['ok'],r);self.assertEqual(self.node_row('before',self.nx),('sub','subscriber'))
        # one Ctrl+Z per change, both drawings together
        self.app.work_view_history({'view':'after'})
        self.assertEqual(self.node_row('before',self.nx),('sub','ijp'));self.assertEqual(self.node_row('after',self.nx),('sub','ijp'))
        self.app.work_view_history({'view':'before'})
        self.assertEqual(self.node_row('before',self.nx),('hamche',None));self.assertEqual(self.node_row('after',self.nx),('hamche',None))
        self.assertEqual(self.count('before','SELECT COUNT(*) FROM ports WHERE node_id=?',(self.nx,)),0,'ports gone after undo')
        print('PASS hamche -> IJP -> subscriber on both drawings, inner splice kept, undo one step each')

    def test_rn_port_loss_asks_first(self):
        r=self.e(op='node_type',view='before',node=self.nr,type='hamche',kind='')
        self.assertFalse(r['ok']);self.assertIn('IN C-1',r['confirm']);self.assertIn('C-1',r['confirm'])
        self.assertEqual(self.node_row('before',self.nr),('rn',None),'nothing changed before yes')
        r=self.e(op='node_type',view='before',node=self.nr,type='hamche',kind='',confirm=True)
        self.assertTrue(r['ok'],r)
        for side in ('before','after'):
            self.assertEqual(self.node_row(side,self.nr),('hamche',None),side)
            self.assertEqual(self.count(side,'SELECT COUNT(*) FROM ports WHERE node_id=?',(self.nr,)),0,side)
            self.assertEqual(self.count(side,'SELECT COUNT(*) FROM splices WHERE cable1_id=? OR cable2_id=?',('PORT:'+self.nr,)*2),0,side)
        self.app.work_view_history({'view':'before'})
        for side in ('before','after'):
            self.assertEqual(self.node_row(side,self.nr),('rn',None),side)
            self.assertEqual(self.count(side,"SELECT COUNT(*) FROM ports WHERE node_id=? AND core_id='C-1'",(self.nr,)),1,'port back '+side)
            self.assertEqual(self.count(side,'SELECT COUNT(*) FROM splices WHERE cable1_id=? OR cable2_id=?',('PORT:'+self.nr,)*2),1,'port join back '+side)
        # an empty hamche -> RN asks nothing
        r=self.e(op='node_type',view='before',node=self.na,type='rn',kind='')
        self.assertTrue(r['ok'],r);self.assertEqual(scene_node(r,self.na)['type_label'],'RN')
        print('PASS RN with port data asks first, yes removes ports+port joins on both, undo brings them back')

    def test_refusals(self):
        self.e(op='node_lock',view='before',node=self.nx,locked=True)
        with self.assertRaises(ValueError):self.e(op='node_type',view='before',node=self.nx,type='sub',kind='ijp')
        self.assertEqual(self.node_row('before',self.nx),('hamche',None))
        with self.assertRaises(ValueError):self.e(op='node_type',view='before',node=self.nb,type='box',kind='')
        print('PASS locked hamche and unknown kind refused')

    def test_cable_status_same_path(self):
        r=self.e(op='cable_info',view='before',cable=self.k2,status='철거',spec='12C',cable_id='K2',lot='')
        self.assertTrue(r['ok'],r)
        a=self.after()
        try:self.assertEqual(a.cable(self.k2)['status'],'철거')
        finally:a.close()
        self.assertEqual(self.before.cable(self.k2)['status'],'철거')
        print('PASS cable status from the menu saves like the info form (both drawings)')

    def test_size_and_new_menus_server(self):
        # V508: shrink asks first when cores/joins go away (both drawings), grow does not ask
        r=self.e(op='cable_info',view='before',cable=self.k1,status='기설',spec='36C',cable_id='K1',lot='',ask=1)
        self.assertTrue(r['ok'],r);self.assertEqual(self.before.cable(self.k1)['spec'],'36C')
        self.before.conn.execute("UPDATE cores SET core_id='Z-30' WHERE cable_id=? AND core_index=30",(self.k1,));self.before.conn.commit()
        r=self.e(op='cable_info',view='before',cable=self.k1,status='기설',spec='12C',cable_id='K1',lot='',ask=1)
        self.assertFalse(r['ok']);self.assertIn('30번 Z-30',r['confirm'])
        self.assertEqual(self.before.cable(self.k1)['spec'],'36C','nothing changed before yes')
        r=self.e(op='cable_info',view='before',cable=self.k1,status='기설',spec='12C',cable_id='K1',lot='',ask=1,confirm=True)
        self.assertTrue(r['ok']);self.assertEqual(self.before.cable(self.k1)['spec'],'12C')
        # node_add with kind + status
        r=self.e(op='node_add',view='before',name='I1',type='sub',kind='ijp',status='철거',x=100,y=400)
        n=scene_node(r,r['result']);self.assertEqual((n['type_label'],n['edit']['before']['status']),('IJP','철거'))
        r=self.e(op='node_add',view='before',name='H9',type='hamche',x=200,y=400)
        self.assertEqual(scene_node(r,r['result'])['edit']['before']['status'],'기설','old body still works')
        print('PASS shrink asks first (cores listed), node_add takes kind+status, old body unchanged')

    def test_page(self):
        # V461: an open end (끝 미정) is drawn as its kind (함체 here; IJP after a change), never a 「?」 circle
        a=self.after()
        try:
            for st in (self.before,a):st.conn.execute("UPDATE nodes SET extra_json=json_set(COALESCE(extra_json,'{}'),'$.openEnd',json('true')) WHERE id=?",(self.na,));st.conn.commit()
        finally:a.close()
        self.app.work_view_scene_forget()
        self.assertTrue(next(n for n in self.app.work_view_live_scene()['nodes'] if n['id']==self.na)['open'],'A is an open end')
        page=self.app.work_view_text(live='T')
        for name in ('function openCtx','ctxMenu','CTX_KINDS',"openCtx('node'","openCtx('cable'",'node_type'):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__X__',json.dumps(self.nx)).replace('__K__',json.dumps(self.k2)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            for name in ('node','cable','newcable','newnode'):
                if os.environ.get('CTX_SHOT') and (d/f'{name}.png').exists():shutil.copy(d/f'{name}.png',os.environ['CTX_SHOT']+f'-{name}.png')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: right-click node/cable opens the menu, picks send node_type / cable_info, Esc closes, view-only blocks')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[],sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{let b={};try{b=JSON.parse(r.request().postData()||'{}')}catch(e){}sent.push(b);
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(b.op==='node_type'&&!b.confirm?{ok:false,confirm:'ask'}:{ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const X=__X__,K=__K__;
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  check(!(await pg.$$eval('#map text',t=>t.some(x=>x.textContent==='?'))),'open end has no ? mark (V461)');
  check((await pg.$$('#map circle[stroke-dasharray="6 5"]')).length===1,'open end = dashed 함체 ring (V461)');
  // right-click the 함체
  const nb=await pg.evaluate(x=>{const n=N[x];const r=svg.getScreenCTM();const p=svg.createSVGPoint();p.x=n.x;p.y=n.y;const q=p.matrixTransform(world.getScreenCTM());return [q.x,q.y]},X);
  await pg.mouse.click(nb[0],nb[1],{button:'right'});await pg.waitForTimeout(150);
  check(await pg.$('#ctxMenu'),'menu opens on node right-click');
  const kinds=await pg.$$eval('#ctxMenu [data-ckt]',b=>b.map(x=>x.textContent.trim()));
  check(kinds.length===5&&kinds[0].includes('함체')&&kinds[0].includes('✓')&&kinds.some(k=>k==='IJP'),'kinds '+kinds);
  check((await pg.$$('#ctxMenu [data-cst]')).length>=3,'status buttons on node');
  await pg.screenshot({path:path.join(dir,'node.png')});
  pg.once('dialog',dg=>dg.dismiss());
  await pg.click('#ctxMenu [data-ckk="ijp"]');await pg.waitForTimeout(300);
  check(!(await pg.$('#ctxMenu')),'menu closes after pick');
  let b=sent.filter(x=>x.op==='node_type');
  check(b.length===1&&b[0].node===X&&b[0].type==='sub'&&b[0].kind==='ijp'&&b[0].view==='before','node_type body '+JSON.stringify(b));
  // confirm declined -> no second call
  check(sent.filter(x=>x.op==='node_type').length===1,'declined confirm sends nothing more');
  // Esc closes
  await pg.mouse.click(nb[0],nb[1],{button:'right'});await pg.waitForTimeout(100);
  await pg.keyboard.press('Escape');check(!(await pg.$('#ctxMenu')),'Esc closes');
  // right-click the cable label
  const lab=await pg.$(`g.lab-c[data-cid="${K}"]`);check(lab,'cable label');
  const bx=await lab.boundingBox();await pg.mouse.click(bx.x+bx.width/2,bx.y+bx.height/2,{button:'right'});await pg.waitForTimeout(150);
  check(await pg.$('#ctxMenu'),'menu opens on cable right-click');
  check(!(await pg.$('#ctxMenu [data-ckt]')),'no kinds on cable');
  await pg.screenshot({path:path.join(dir,'cable.png')});
  await pg.click('#ctxMenu [data-cst="철거"]');await pg.waitForTimeout(300);
  b=sent.filter(x=>x.op==='cable_info').pop();
  check(b&&b.cable===K&&b.status==='철거'&&b.spec==='12C'&&b.cable_id==='K2','cable_info body '+JSON.stringify(b));
  // view-only (shared) -> no menu
  await pg.evaluate(()=>{document.getElementById('shStrip').className='sh-strip on'});
  await pg.mouse.click(bx.x+bx.width/2,bx.y+bx.height/2,{button:'right'});await pg.waitForTimeout(100);
  check(!(await pg.$('#ctxMenu')),'view-only shows no menu');
  // V477: a 가입자 ▲ is drawn around where the view puts it (not the saved x,y the server poly used)
  await pg.evaluate(()=>{document.getElementById('shStrip').className='sh-strip'});
  const tri=await pg.evaluate(x=>{const n=N[x];n.type='sub';n.v=Object.assign({},n.v,{shape:'triangle',fill:'#0000ff',outline:'#000000',text:''});n.poly='0,0 10,10 20,0';n.x+=200;draw();
    return [n.x,n.y,[...document.querySelectorAll('#map polygon')].map(p=>p.getAttribute('points').trim().split(/\s+/).map(q=>q.split(',').map(Number)))]},X);
  check(tri[2].some(pts=>pts.length===3&&Math.abs(pts[0][0]-tri[0])<1&&Math.abs(pts[0][1]-(tri[1]-32))<1),'triangle drawn at the facility spot '+JSON.stringify(tri));
  // V508: size row on the cable menu
  await pg.mouse.click(bx.x+bx.width/2,bx.y+bx.height/2,{button:'right'});await pg.waitForTimeout(150);
  const sz=await pg.$$eval('#ctxMenu [data-csz]',b=>b.map(x=>x.textContent.trim()));
  check(sz.some(z=>z.includes('✓')&&z.includes('12C'))&&sz.includes('36C')&&sz.includes('288C'),'size row '+sz);
  await pg.click('#ctxMenu [data-csz="36C"]');await pg.waitForTimeout(300);
  b=sent.filter(x=>x.op==='cable_info').pop();check(b&&b.spec==='36C'&&b.ask===1&&b.cable===K,'size body '+JSON.stringify(b));
  // V508: new cable = click two facilities -> menu -> pick a size
  const pos=id=>pg.evaluate(x=>{const n=N[x];const p=svg.createSVGPoint();p.x=n.x;p.y=n.y;const q=p.matrixTransform(world.getScreenCTM());return [q.x,q.y]},id);
  const ids=await pg.evaluate(()=>nodes.map(n=>n.id));
  await pg.evaluate(()=>{tool='cable'});
  const p1=await pos(ids[0]),p2=await pos(ids[2]);
  await pg.mouse.click(p1[0],p1[1]);await pg.waitForTimeout(100);await pg.mouse.click(p2[0],p2[1]);await pg.waitForTimeout(200);
  check(await pg.$('#ctxMenu [data-nsz]'),'new cable menu');
  await pg.screenshot({path:path.join(dir,'newcable.png')});
  await pg.click('#ctxMenu [data-nst="철거"]');await pg.click('#ctxMenu [data-nsz="72C"]');await pg.waitForTimeout(300);
  b=sent.filter(x=>x.op==='cable_add').pop();check(b&&b.spec==='72C'&&b.status==='철거'&&b.a===ids[0]&&b.b===ids[2],'cable_add body '+JSON.stringify(b));
  // V508: new facility = click a spot -> menu -> pick a kind
  await pg.evaluate(()=>{tool='hamche'});
  await pg.mouse.click(p1[0]+40,p1[1]+260);await pg.waitForTimeout(200);
  check(await pg.$('#ctxMenu [data-nkd]'),'new node menu');
  check((await pg.$eval('#ctxMenu [data-nnm]',e=>e.value)).startsWith('함체'),'auto name');
  await pg.screenshot({path:path.join(dir,'newnode.png')});
  await pg.click('#ctxMenu [data-nkd="4"]');await pg.waitForTimeout(300);
  b=sent.filter(x=>x.op==='node_add').pop();check(b&&b.type==='sub'&&b.kind==='ijp'&&b.name==='IJP1'&&b.status==='기설','node_add body '+JSON.stringify(b));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::node type menu check failed');raise SystemExit(1)
