"""V483 케이블 코어 표: 내역 삭제 + 코어 줄 끌어 다른 번호로 옮기기.

- core_clear: 고른 번호 코어ID·내역 비움, 신호 그대로, 전도면·후도면 모두 그 번호 접속도 끊김 (V555)
- core_move joins=True: 코어ID·내역·신호 + 함체 접속도 새 번호로 (빈 칸이면 옮김, 있으면 자리 바꿈)
- core_move joins=False: 내역만 옮기고 접속은 번호에 그대로 (현장 도면: 접속 남은 빈 번호 = 임시코어)
- 한 번 = Ctrl+Z 한 번, 같은 번호/없는 번호/빈 번호 오류
- 페이지: 줄 끌어 놓기 -> 작은 창 -> 한 번 요청, Delete 키 = 고른 코어 내역 삭제(물어봄)
Prints ASCII only."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow']


def links(store,node):
    out=set()
    for r in store.conn.execute('SELECT * FROM splices WHERE node_id=?',(node,)):
        out.add(frozenset({(r['cable1_id'],int(r['core1_index'])),(r['cable2_id'],int(r['core2_index']))}))
    return out


class PrevApp(FakeApp):
    work_view_core_move_preview=code['App'].work_view_core_move_preview


class CoreMoveTests(unittest.TestCase):
    def make(self,kind,field=False):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        path=self.folder/(kind+'.sqlite3')
        s=code['Store'](path)
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario',?)",(kind,))
        if field:s.conn.execute("INSERT OR REPLACE INTO meta VALUES('field_identity_policy',?)",(W.FIELD_SLOT_POLICY,))
        s.conn.commit()
        self.na=s.add_node('MDF',0,0);self.nb=s.add_node('함체 B',300,0);self.nc=s.add_node('함체 C',600,0)
        self.a=s.add_cable(self.na,self.nb,'K-01','24C','기설');self.b=s.add_cable(self.nb,self.nc,'K-02','24C','기설')
        for n in range(1,13):put(s,self.a,n,f'ID{n}');put(s,self.b,n,f'ID{n}')
        for n in (1,2,3):W.work_view_raw_link(s,self.nb,(self.a,n),(self.b,n))
        s.conn.execute("UPDATE cores SET detail='내역1',signal='on' WHERE cable_id=? AND core_index=1",(self.a,))
        s.conn.commit()
        if kind=='after':
            s.backup_to(self.folder/'before.sqlite3');b=code['Store'](self.folder/'before.sqlite3')
            b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
        s.close()
        self.app=PrevApp(code['Store'](path),kind,self.folder)
        self.view='before' if kind=='before' else 'after'

    def tearDown(self):
        if hasattr(self,'app'):self.app.store.close();self.temp.cleanup()

    def op(self,name,**kw):
        r=self.app.work_view_edit(dict(op=name,view=self.view,cable=self.a,**kw));self.assertTrue(r.get('ok'),r);return r

    def core(self,n,cable=None):return self.app.store.core(cable or self.a,n)

    def test_move_with_joins_and_undo(self):
        self.make('before',field=True)
        before=links(self.app.store,self.nb)
        r=self.op('core_move',n=1,to=20,joins=True)
        self.assertIn('1번',r['result']);self.assertIn('20번',r['result'])
        c20=self.core(20);self.assertEqual((c20['core_id'],c20['detail'],c20['signal']),('ID1','내역1','on'))
        self.assertFalse(str(self.core(1)['core_id'] or '').strip(),'old number emptied')
        now=links(self.app.store,self.nb)
        self.assertIn(frozenset({(self.a,20),(self.b,1)}),now);self.assertNotIn(frozenset({(self.a,1),(self.b,1)}),now)
        self.app.work_view_history({'view':'before'})
        self.assertEqual(links(self.app.store,self.nb),before,'one Ctrl+Z puts the join back')
        self.assertEqual(self.core(1)['core_id'],'ID1');self.assertFalse(str(self.core(20)['core_id'] or '').strip())
        print('PASS move with joins: ID/detail/signal + join follow the new number, one undo')

    def test_swap(self):
        self.make('before',field=True)
        r=self.op('core_move',n=2,to=5,joins=True)
        self.assertIn('자리 바꿈',r['result'])
        self.assertEqual(self.core(5)['core_id'],'ID2');self.assertEqual(self.core(2)['core_id'],'ID5')
        self.assertIn(frozenset({(self.a,5),(self.b,2)}),links(self.app.store,self.nb))
        print('PASS swap when the target number holds a core')

    def test_move_detail_only(self):
        self.make('before',field=True)
        self.op('core_move',n=2,to=21,joins=False)
        self.assertEqual(self.core(21)['core_id'],'ID2')
        self.assertIn(frozenset({(self.a,2),(self.b,2)}),links(self.app.store,self.nb),'join stays on the number')
        self.assertTrue(str(self.core(2)['core_id']).startswith('임시-'),'field: a joined empty number becomes temporary')
        print('PASS detail-only move: joins stay, joined empty number -> temporary core')

    def test_errors(self):
        self.make('before',field=True)
        for kw in (dict(n=3,to=3),dict(n=3,to=99),dict(n=20,to=3)):
            with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='core_move',view='before',cable=self.a,**kw))
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='core_clear',view='before',cable=self.a,ns=[20,21]))
        print('PASS same number / missing number / empty source / nothing to clear are refused')

    def test_clear_field(self):
        # V555 (user: 내역을 없앴는데 접속 상자가 남아 있음): 지우면 그 번호의 접속도 끊김 (임시코어로 남기지 않음)
        self.make('before',field=True)
        self.assertIn(frozenset({(self.a,1),(self.b,1)}),links(self.app.store,self.nb))
        r=self.op('core_clear',ns=[1,6,7])
        self.assertIn('3개',r['result']);self.assertIn('접속',r['result']);self.assertNotIn('임시코어',r['result'])
        self.assertEqual(self.core(6)['core_id'] or '','');self.assertEqual(self.core(7)['core_id'] or '','')
        self.assertEqual(self.core(1)['core_id'] or '','','no temporary core left');self.assertEqual(self.core(1)['detail'] or '','')
        self.assertNotIn(frozenset({(self.a,1),(self.b,1)}),links(self.app.store,self.nb),'join cut with the details')
        self.assertEqual(self.app.store.core(self.b,1)['core_id'],'ID1','other cable keeps its details')
        self.assertEqual(self.core(1)['signal'],'on','signal kept')
        self.app.work_view_history({'view':'before'})
        self.assertEqual(self.core(6)['core_id'],'ID6');self.assertEqual(self.core(1)['core_id'],'ID1')
        self.assertIn(frozenset({(self.a,1),(self.b,1)}),links(self.app.store,self.nb),'one undo brings the join back')
        print('PASS clear (field): IDs/details emptied, joins cut too (no temporary core), other side kept, signal kept, one undo')

    def test_after_clear_and_move(self):
        self.make('after')
        self.op('core_clear',ns=[3])
        self.assertEqual(self.core(3)['core_id'] or '','');self.assertNotIn(frozenset({(self.a,3),(self.b,3)}),links(self.app.store,self.nb),'after: join cut')
        self.op('core_move',n=1,to=22,joins=True)
        self.assertEqual(self.core(22)['core_id'],'ID1');self.assertIn(frozenset({(self.a,22),(self.b,1)}),links(self.app.store,self.nb))
        self.assertNotIn(frozenset({(self.a,1),(self.b,1)}),links(self.app.store,self.nb))
        print('PASS after drawing: clear cuts the join, move keeps the path joined')

    def test_before_move_mirrors_after(self):
        self.make('after')
        r=self.app.work_view_edit(dict(op='core_move',view='before',cable=self.a,n=4,to=23,joins=True));self.assertTrue(r.get('ok'),r)
        self.assertEqual(self.core(23)['core_id'],'ID4','after drawing follows when both numbers held the same')
        b=code['Store'](self.folder/'before.sqlite3')
        try:self.assertEqual(b.core(self.a,23)['core_id'],'ID4')
        finally:b.close()
        print('PASS before-view move: after drawing follows when its numbers held the same cores')

    def test_preview(self):
        """V487: 미리보기 = 저장 안 함, 두 번호 전/후 + 접속 + 다른 도면 같이 바뀌는지."""
        self.make('after')
        before=links(self.app.store,self.nb)
        r=self.app.work_view_core_move_preview(dict(view='after',cable=self.a,n=1,to=2));self.assertTrue(r['ok'],r);v=r['value']
        self.assertEqual(links(self.app.store,self.nb),before,'preview saves nothing');self.assertEqual(self.core(1)['core_id'],'ID1')
        self.assertTrue(v['swap']);self.assertEqual(v['before']['1']['id'],'ID1');self.assertEqual(v['before']['2']['id'],'ID2')
        j=v['after']['joins'];o=v['after']['only']
        self.assertEqual((j['2']['id'],j['1']['id']),('ID1','ID2'))
        self.assertTrue(any('1번' in x for x in j['2']['links']),j)   # join of old #1 follows to #2
        self.assertTrue(any('2번' in x for x in o['2']['links']),o)   # detail only: #2 keeps its own join
        self.assertEqual(v['other']['name'],'전도면');self.assertTrue(v['other']['exists']);self.assertTrue(v['other']['follow'])
        r=self.app.work_view_core_move_preview(dict(view='after',cable=self.a,n=1,to=20));v=r['value']
        self.assertFalse(v['swap']);self.assertEqual(v['after']['joins']['1']['id'],'')
        self.assertIn('core_move_preview',code['WORK_VIEW_READ_ROUTES'])
        print('PASS preview: read-only, both numbers before/after, joins per way, swap flag, other drawing follows')

    def test_page(self):
        page=W.WORK_VIEW_TEMPLATE
        for s in ('function bindCoreDrag(c)','function openMoveMenu(','function coreClear(','coreDeleteKey()','data-eddel','rselDel',"'core_move'","'core_clear'"):
            self.assertIn(s,page)
        print('PASS page: drag binding, move menu, delete buttons and Delete key')

    def test_browser(self):
        self.make('before',field=True)
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        pv={f'{a}-{b}':self.app.work_view_core_move_preview(dict(view='before',cable=self.a,n=a,to=b))['value'] for a,b in ((1,20),(2,5))}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__A__',json.dumps(str(self.a))).replace('__PV__',json.dumps(pv,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8',env=dict(os.environ))
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: drag row 1 -> row 20 opens the menu, one core_move request; delete button / Delete key ask then core_clear')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:+(process.env.CM_SCALE||1)});const errors=[],dialogs=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>{dialogs.push(d.message());d.accept()});
  const A=__A__,PV=__PV__;const sent=[],prev=[],traces=[];
  await pg.route('**/api/**',r=>{const u=r.request().url();let body={};try{body=JSON.parse(r.request().postData()||'{}')}catch(e){}
    if(u.endsWith('/api/trace')){traces.push(body)}
    if(u.includes('core_move_preview')){prev.push(body);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:PV[body.n+'-'+body.to]})})}
    if(u.endsWith('/api/edit')){sent.push(body);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,result:body.op==='core_move'?'1번 → 20번 옮김 (접속도 같이)':'1번 코어ID·내역 삭제',where:'전도면'})})}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{setView('before')});/* V554: 빈 번호도 늘 보임 */
  await pg.evaluate(A=>select('cable',A),A);
  await pg.waitForSelector('#side tr[data-row="1"]');
  check(await pg.getAttribute('#side tr[data-row="1"]','draggable')==='true','row with a core is draggable');
  check(await pg.getAttribute('#side tr[data-row="20"]','draggable')!=='true','empty row is not draggable');
  // rows far apart: synthetic drag events (a real mouse drag scrolls the list under the pointer)
  await pg.evaluate(()=>{const q=n=>document.querySelector('#side tr[data-row="'+n+'"]'),dt=new DataTransfer();
    const ev=(t,el)=>{const b=el.getBoundingClientRect();el.dispatchEvent(new DragEvent(t,{bubbles:true,cancelable:true,dataTransfer:dt,clientX:b.left+20,clientY:b.top+5}))};
    ev('dragstart',q(1));ev('dragover',q(20));ev('drop',q(20));ev('dragend',q(1))});
  await pg.waitForSelector('#cmMenu .cm-t',{timeout:3000});
  const t=await pg.textContent('#cmMenu');check(t.includes('1번 → 20번')&&t.includes('ID1')&&t.includes('지금')&&t.includes('옮긴 후')&&t.includes('K-02'),'menu text: '+t);
  check(prev.length===1&&prev[0].n===1&&prev[0].to===20&&prev[0].view==='before','preview asked: '+JSON.stringify(prev));
  check(await pg.$('#cmMenu .cm-d'),'changed cells marked');
  // switch way -> preview table changes at once, still nothing saved
  const j1=await pg.innerHTML('#cmMenu .cm-t');await pg.click('#cmMenu [data-cmm="only"]');const j2=await pg.innerHTML('#cmMenu .cm-t');
  check(j1!==j2,'detail-only preview differs');
  check(await pg.$('#cmMenu .cm-cut'),'detail-only warns that the path breaks');check(sent.length===0,'switching way saves nothing');
  await pg.click('#cmMenu [data-cmm="joins"]');
  if(process.env.CM_SHOT){await pg.screenshot({path:process.env.CM_SHOT})}
  check(sent.length===0,'nothing sent before agreeing');
  await pg.click('#cmGo');
  await pg.waitForFunction(()=>!document.getElementById('cmMenu'));
  await pg.waitForTimeout(200);
  check(await pg.evaluate(()=>rowTrace&&rowTrace.n===20),'path drawn again for the new number after the move (V544)');
  check(sent.length===1&&sent[0].op==='core_move'&&sent[0].n===1&&sent[0].to===20&&sent[0].joins===true&&sent[0].view==='before'&&sent[0].cable===A,'move body: '+JSON.stringify(sent));
  // Esc closes the menu without sending
  // nearby rows: a real mouse drag
  await pg.evaluate(()=>document.querySelector('#side tr[data-row="2"]').scrollIntoView({block:'center'}));
  await pg.dragAndDrop('#side tr[data-row="2"] td.cid','#side tr[data-row="5"] td.cid');await pg.waitForSelector('#cmMenu .cm-t',{timeout:3000});
  check((await pg.textContent('#cmMenu')).includes('2번 → 5번'),'real drag menu: '+(await pg.textContent('#cmMenu')));
  check((await pg.textContent('#cmMenu')).includes('자리를 바꿔요'),'swap explained');
  await pg.keyboard.press('Escape');check(!(await pg.$('#cmMenu'))&&sent.length===1,'Esc cancels');
  // pick row 2 -> delete button
  await pg.click('#side tr[data-row="2"] td.det');await pg.waitForSelector('[data-eddel]');
  await pg.click('[data-eddel]');await pg.waitForTimeout(300);
  check(sent.length===2&&sent[1].op==='core_clear'&&JSON.stringify(sent[1].ns)==='[2]','delete body: '+JSON.stringify(sent[1]));
  check(dialogs.some(m=>m.includes('지울까요')&&m.includes('2번')),'asked first: '+JSON.stringify(dialogs));
  // Delete key on a picked row deletes the core, not the cable
  await pg.click('#side tr[data-row="4"] td.det');await pg.evaluate(()=>document.activeElement&&document.activeElement.blur());
  await pg.keyboard.press('Delete');await pg.waitForTimeout(300);
  check(sent.length===3&&sent[2].op==='core_clear'&&JSON.stringify(sent[2].ns)==='[4]','Delete key: '+JSON.stringify(sent[2]));
  check(!sent.some(x=>x.op==='delete'),'cable not deleted');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
