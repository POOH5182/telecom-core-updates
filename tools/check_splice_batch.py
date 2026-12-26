"""V419 함체 「🔗 코어 접속 (두 케이블)」: A a1~a2 <-> B b1~b2 를 미리보기 후 한 번에 잇기.

- 미리보기는 도면을 바꾸지 않고, 접속 결과와 같은 줄을 보여준다
- 이미 다른 번호와 이어진 코어는 바꾸지 않고 건너뛴다 (busy), 이미 서로 이어진 건 same
- 전도면(현장 기준): 코어ID가 다르면 기본은 건너뜀, 「코어ID 달라도 잇기」면 잇고 케이블별 내역 그대로
- 후도면: 코어ID가 다르면 원래 규칙대로 못 이음 (error)
- 양쪽 빈 번호는 「임시코어로」를 고른 경우에만
- 거꾸로 범위(12~1), 개수 다르면 오류, 이을 게 없으면 아무것도 저장 안 함
- 한 번의 접속 = Ctrl+Z 한 번에 전부 되돌림
- 페이지: 도구는 처음엔 닫혀 있음 (버튼 하나)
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


class SpApp(FakeApp):
    work_view_splice_preview=code['App'].work_view_splice_preview


def links(store,node):
    out=set()
    for r in store.conn.execute('SELECT * FROM splices WHERE node_id=?',(node,)):
        out.add(frozenset({(r['cable1_id'],int(r['core1_index'])),(r['cable2_id'],int(r['core2_index']))}))
    return out


class SpliceBatchTests(unittest.TestCase):
    def make(self,kind,field=False,with_after=False):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        path=self.folder/(kind+'.sqlite3')
        s=code['Store'](path)
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario',?)",(kind,))
        if field:s.conn.execute("INSERT OR REPLACE INTO meta VALUES('field_identity_policy',?)",(W.FIELD_SLOT_POLICY,))
        s.conn.commit()
        self.na=s.add_node('MDF',0,0);self.nb=s.add_node('함체 B',300,0);self.nc=s.add_node('함체 C',600,0);self.nd=s.add_node('함체 D',300,300)
        self.a=s.add_cable(self.na,self.nb,'K-01','24C','기설');self.b=s.add_cable(self.nb,self.nc,'K-02','24C','기설')
        self.x=s.add_cable(self.nb,self.nd,'K-03','12C','기설')
        for n in range(1,13):put(s,self.a,n,f'ID{n}')
        for n in range(13,25):put(s,self.b,n,f'ID{n-12}')   # B 13~24 carry the same IDs as A 1~12
        put(s,self.b,20,'OTHER8')                               # A8 <-> B20: different core ID
        put(s,self.b,22,'');put(s,self.a,10,'')                 # A10 <-> B22: both empty
        put(s,self.x,3,'ID3')
        W.work_view_raw_link(s,self.nb,(self.a,3),(self.x,3))   # A3 already joined to K-03 3 (busy)
        W.work_view_raw_link(s,self.nb,(self.a,5),(self.b,17))  # A5 <-> B17 already (same)
        s.conn.commit()
        if with_after:
            s.backup_to(self.folder/'after.sqlite3');x=code['Store'](self.folder/'after.sqlite3')
            x.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");x.conn.execute("DELETE FROM meta WHERE key='field_identity_policy'");x.conn.commit();x.close()
        if kind=='after':
            # the after drawing needs its before drawing next to it (same content, before scenario)
            s.backup_to(self.folder/'before.sqlite3');b=code['Store'](self.folder/'before.sqlite3')
            b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
        s.close()
        self.app=SpApp(code['Store'](path),kind,self.folder)
        self.view='before' if kind=='before' else 'after'

    def tearDown(self):
        if hasattr(self,'app'):self.app.store.close();self.temp.cleanup()

    def body(self,**kw):
        d=dict(view=self.view,node=self.nb,a_cable=self.a,b_cable=self.b,a_start=1,a_end=12,b_start=13,b_end='')
        d.update(kw);return d

    def preview(self,**kw):
        r=self.app.work_view_splice_preview(self.body(**kw));self.assertTrue(r['ok'],r);return r['value']

    def apply(self,**kw):
        r=self.app.work_view_edit(dict(op='splice_batch',**self.body(**kw)));self.assertTrue(r.get('ok'),r);return r

    def states(self,v):return {(r['a'],r['b']):r['state'] for r in v['rows']}

    def test_field_preview_then_apply(self):
        self.make('before',field=True)
        before=links(self.app.store,self.nb)
        v=self.preview()
        self.assertEqual(links(self.app.store,self.nb),before,'preview must not change the drawing')
        st=self.states(v)
        self.assertEqual(len(st),12);self.assertEqual(st[(1,13)],'ok');self.assertEqual(st[(3,15)],'busy')
        self.assertEqual(st[(5,17)],'same');self.assertEqual(st[(8,20)],'skip_diff');self.assertEqual(st[(10,22)],'empty')
        busy=[r for r in v['rows'] if r['state']=='busy'][0];self.assertEqual(busy['partner'],['A',self.x,3])
        self.assertTrue(v['field'])
        r=self.apply()
        self.assertIn('8개 접속',r['result']);self.assertIn('건너뜀',r['result'])
        now=links(self.app.store,self.nb)
        self.assertIn(frozenset({(self.a,1),(self.b,13)}),now);self.assertIn(frozenset({(self.a,12),(self.b,24)}),now)
        self.assertIn(frozenset({(self.a,3),(self.x,3)}),now,'busy link kept');self.assertNotIn(frozenset({(self.a,3),(self.b,15)}),now)
        self.assertNotIn(frozenset({(self.a,8),(self.b,20)}),now,'different ID skipped by default')
        self.assertEqual(len(now-before),sum(1 for s in st.values() if s=='ok'),'apply = preview')
        self.app.work_view_history({'view':'before'})
        self.assertEqual(links(self.app.store,self.nb),before,'one Ctrl+Z undoes the whole batch')
        print('PASS field: preview read-only, busy kept, same/diff/empty skipped, apply = preview, one undo')

    def test_field_allow_diff_and_temp(self):
        self.make('before',field=True)
        v=self.preview(allow_diff=1,temporary=1);st=self.states(v)
        self.assertEqual(st[(8,20)],'diff');self.assertEqual(st[(10,22)],'ok')
        self.apply(allow_diff=1,temporary=1)
        s=self.app.store
        self.assertIn(frozenset({(self.a,8),(self.b,20)}),links(s,self.nb))
        self.assertEqual(s.core(self.a,8)['core_id'],'ID8');self.assertEqual(s.core(self.b,20)['core_id'],'OTHER8','field keeps each cable ID')
        self.assertTrue(str(s.core(self.a,10)['core_id']).startswith('임시-'));self.assertEqual(s.core(self.a,10)['core_id'],s.core(self.b,22)['core_id'])
        print('PASS field: allow different IDs (kept per cable), empty pair -> one temporary ID')

    def test_after_rules(self):
        self.make('after')
        v=self.preview(allow_diff=1);st=self.states(v)
        self.assertEqual(st[(8,20)],'error','after drawing refuses different IDs even if asked')
        self.assertEqual(st[(1,13)],'ok');self.assertEqual(st[(3,15)],'busy')
        self.apply(allow_diff=1)
        self.assertNotIn(frozenset({(self.a,8),(self.b,20)}),links(self.app.store,self.nb))
        print('PASS after: different IDs are not joined, others are')

    def test_reverse_and_errors(self):
        self.make('before',field=True)
        self.assertEqual(W.splice_batch_numbers(12,1,13,''),[(12-i,13+i) for i in range(12)])
        self.assertEqual(W.splice_batch_numbers(1,3,5,''),[(1,5),(2,6),(3,7)])
        self.assertEqual(W.splice_batch_numbers(4,'',9,''),[(4,9)])
        with self.assertRaises(ValueError):W.splice_batch_numbers(1,12,13,20)
        with self.assertRaises(ValueError):W.splice_batch_numbers('',3,1,3)
        with self.assertRaises(ValueError):self.preview(b_cable=self.a)
        with self.assertRaises(ValueError):self.preview(node=self.nc)   # K-01 is not at C
        before=links(self.app.store,self.nb)
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='splice_batch',**self.body(a_start=5,a_end=5,b_start=17)))
        self.assertEqual(links(self.app.store,self.nb),before,'nothing to join -> nothing saved')
        print('PASS reverse range, count mismatch / same cable / wrong node errors, nothing-to-join saves nothing')


    def core(self,cable,n,store=None):
        r=(store or self.app.store).core(cable,n);return (str(r['core_id'] or ''),str(r['detail'] or ''))

    def test_fill_same_number(self):
        """V484 동일연결: 반대쪽 데이터 있으면 건너뜀 (같은 코어ID는 이음), 빈 번호·임시코어는 이음, 임시코어는 기존 코어ID·내역을 따라감."""
        self.make('before',field=True)
        s=self.app.store
        put(s,self.b,2,'임시-9');put(s,self.b,4,'ID4');put(s,self.b,6,'ZZ')
        s.conn.execute("UPDATE cores SET detail='tmpdet' WHERE cable_id=? AND core_index=2",(self.b,))
        s.conn.execute("UPDATE cores SET detail='real2' WHERE cable_id=? AND core_index=2",(self.a,))
        s.conn.execute("UPDATE cores SET detail='memo' WHERE cable_id=? AND core_index=7",(self.b,));s.conn.commit()
        v=self.preview(a_start=1,a_end=12,b_start=1,b_end=12,fill='b');st=self.states(v)
        self.assertEqual(st[(1,1)],'ok');self.assertEqual(st[(2,2)],'ok');self.assertEqual(st[(3,3)],'busy');self.assertEqual(st[(4,4)],'ok')
        self.assertEqual(st[(5,5)],'busy');self.assertEqual(st[(6,6)],'has_data');self.assertEqual(st[(7,7)],'has_data');self.assertEqual(st[(10,10)],'empty')
        r=self.apply(a_start=1,a_end=12,b_start=1,b_end=12,fill='b')
        self.assertIn('반대쪽 데이터 있음 2',r['result'])
        self.assertEqual(self.core(self.b,1)[0],'ID1','empty number takes the real core ID (not a new temporary one)')
        self.assertEqual(self.core(self.b,2),('ID2','real2'),'temporary core takes the real ID and the real detail')
        self.assertEqual(self.core(self.b,6),('ZZ',''),'number with data untouched');self.assertEqual(self.core(self.b,7),('','memo'))
        self.assertNotIn(frozenset({(self.a,6),(self.b,6)}),links(s,self.nb))
        print('PASS same-number join: data skipped (same ID joined), empty/temporary joined, real ID and detail win over temporary')

    def test_cut_reverts_join(self):
        """V484: ✕ 끊기 = 이을 때 들어간 코어ID·내역만 이을 전으로, 예전 연결은 연결만 끊음, Ctrl+Z로 다시."""
        self.make('before',field=True)
        s=self.app.store
        self.apply(a_start=1,a_end=1,b_start=1,b_end=1)
        self.assertEqual(self.core(self.b,1)[0],'ID1')
        r=self.app.work_view_edit(dict(op='splice_del',view='before',node=self.nb,cable=self.b,n=1,revert=1))
        self.assertIn('되돌림',r['result']);self.assertEqual(self.core(self.b,1),('',''),'copied ID removed');self.assertEqual(self.core(self.a,1)[0],'ID1','original kept')
        self.assertNotIn(frozenset({(self.a,1),(self.b,1)}),links(s,self.nb))
        self.app.work_view_history({'view':'before'})
        self.assertIn(frozenset({(self.a,1),(self.b,1)}),links(s,self.nb));self.assertEqual(self.core(self.b,1)[0],'ID1','undo brings the join back')
        # changed after the join -> kept
        self.app.work_view_edit(dict(op='splice_del',view='before',node=self.nb,cable=self.b,n=1))
        self.apply(a_start=2,a_end=2,b_start=2,b_end=2)
        s.conn.execute("UPDATE cores SET detail='hand' WHERE cable_id=? AND core_index=2",(self.b,));s.conn.commit()
        r=self.app.work_view_edit(dict(op='splice_del',view='before',node=self.nb,cable=self.a,n=2,revert=1))
        self.assertIn('그대로',r['result']);self.assertEqual(self.core(self.b,2),('ID2','hand'),'edited since the join -> not reverted')
        # old join (no memory) -> only the link
        r=self.app.work_view_edit(dict(op='splice_del',view='before',node=self.nb,cable=self.a,n=5,revert=1))
        self.assertIn('예전',r['result']);self.assertEqual(self.core(self.b,17)[0],'ID5')
        print('PASS cut: copied values reverted, original kept, undo, edited-since kept, old join only unlinked')

    def test_cut_reverts_after_mirror(self):
        """V484: 전도면에서 이은 것이 후도면에도 따라 이어졌으면 ✕로 같이 끊고 되돌림."""
        self.make('before',field=True,with_after=True)
        self.apply(a_start=1,a_end=1,b_start=1,b_end=1)
        after=code['Store'](self.folder/'after.sqlite3')
        try:
            mirrored=frozenset({(self.a,1),(self.b,1)}) in links(after,self.nb);b1=self.core(self.b,1,after)
        finally:after.close()
        self.assertTrue(mirrored,'V483 mirrors the join into the after drawing');self.assertEqual(b1[0],'ID1')
        self.app.work_view_edit(dict(op='splice_del',view='before',node=self.nb,cable=self.a,n=1,revert=1))
        after=code['Store'](self.folder/'after.sqlite3')
        try:
            self.assertNotIn(frozenset({(self.a,1),(self.b,1)}),links(after,self.nb),'after link cut too')
            self.assertEqual(self.core(self.b,1,after)[0],'','after copied ID reverted too')
            self.assertEqual(self.core(self.a,1,after)[0],'ID1')
        finally:after.close()
        print('PASS cut in before also cuts and reverts the mirrored after join')

    def test_page_tool_closed(self):
        page=W.WORK_VIEW_TEMPLATE
        for s in ('function spliceTool(n)','spOpen','splice_preview','splice_batch','${spliceTool(n)}','bindSpliceTool(n)'):
            self.assertIn(s,page)
        self.assertIn("open:false",page.split('function spReset(n)')[1][:400],'tool starts closed')
        self.assertIn('splice_preview',code['WORK_VIEW_READ_ROUTES'])
        print('PASS page: tool button in node panel, closed by default, preview is a read route')

    def test_browser(self):
        self.make('before',field=True)
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        prev=self.preview()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(str(self.nb))).replace('__A__',json.dumps(str(self.a))).replace('__B__',json.dumps(str(self.b)))
                                        .replace('__PREV__',json.dumps(prev,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: closed button -> pick cables and ranges -> preview table -> one join request')


    def test_browser_click(self):
        """V479/V484: 눌러서 잇기 - 목록 위 케이블 고르기(반대쪽 케이블 회색), 짝 없음 노랑·고름 파랑, 양쪽 누르고 Enter/Space,
        끌어서 여러 개 + 동일연결, 다른 곳과 이어진 코어는 못 고름, 코어ID 다름은 물어봄, 끊기는 revert."""
        self.make('before',field=True)
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        pv={'1-1-':self.preview(a_start=1,a_end=1,b_start=13,b_end=13),'8-8-':self.preview(a_start=8,a_end=8,b_start=20,b_end=20),
            '9-12-b':self.preview(a_start=9,a_end=12,b_start=9,b_end=12,fill='b')}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(CLICK_JS.replace('__NB__',json.dumps(str(self.nb))).replace('__A__',json.dumps(str(self.a))).replace('__B__',json.dumps(str(self.b)))
                                        .replace('__PV__',json.dumps(pv,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8',env=dict(os.environ))
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser click mode: pick both + Enter/Space, drag + same-number join, locked/lone/picked colours, other side cable greyed, cut reverts')

    def test_browser_stale_cable(self):
        """V491: 예전 값(빈 값·없는 케이블)이 남아 있어도 코어 목록이 비지 않음 (72C 철거 케이블 「코어가 없어요」)."""
        self.make('before',field=True)
        s=self.app.store;r=s.add_cable(self.nc,self.nb,'R-72','72C','철거')
        for i in (1,2,3):put(s,r,i,f'R{i}')
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        js_text=STALE_JS.replace('__NB__',json.dumps(str(self.nb))).replace('__R__',json.dumps(str(r)))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');js=d/'run.js';js.write_text(js_text,encoding='utf-8')
            res=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in res.stdout:print('SKIP chromium not available');return
        self.assertEqual(res.returncode,0,(res.stdout+res.stderr)[-1500:]);self.assertIn('ALLOK',res.stdout,res.stdout[-1500:])
        print('PASS browser: stale or empty cable choice is replaced, removal cable lists its cores')

BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:+(process.env.SP_SCALE||1)});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  const PREV=__PREV__,NB=__NB__,A=__A__,B=__B__;const sent=[];
  await pg.route('**/api/**',r=>{const u=r.request().url();let body={};try{body=JSON.parse(r.request().postData()||'{}')}catch(e){}
    if(u.includes('splice_preview')){sent.push(['preview',body]);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:PREV})})}
    if(u.endsWith('/api/edit')){sent.push(['edit',body]);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,result:'8개 접속 · 건너뜀 이미 이어짐 1',where:'전도면'})})}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  await pg.evaluate(NB=>select('node',NB),NB);
  check(await pg.$('#spOpen'),'closed button shown');check(!(await pg.$('#spBox')),'tool closed by default');
  await pg.click('#spOpen');check(await pg.$('#spBox'),'tool opens');
  check(await pg.$('#spBox .sp-cols'),'click mode is the default (V479)');
  await pg.click('#spBox [data-spmode="range"]');
  await pg.selectOption('#spBox select[data-spk="a"]',A);await pg.selectOption('#spBox select[data-spk="b"]',B);
  await pg.fill('#spBox input[data-spk="a1"]','1');await pg.fill('#spBox input[data-spk="a2"]','12');await pg.fill('#spBox input[data-spk="b1"]','13');
  await pg.click('#spPrev');
  await pg.waitForSelector('#spBox .sp-t tbody tr');
  const st=await pg.evaluate(()=>({rows:document.querySelectorAll('#spBox .sp-t tbody tr').length,busy:document.querySelectorAll('#spBox tr.sp-busy').length,
    go:(document.getElementById('spGo')||{}).textContent||'',chips:document.querySelector('#spBox .nc-chips').textContent}));
  check(st.rows===12&&st.busy===1,'preview rows: '+JSON.stringify(st));check(st.go.includes('8개'),'join button count: '+st.go);
  check(sent[0][1].a_cable===A&&sent[0][1].b_cable===B&&sent[0][1].a_start==='1'&&sent[0][1].a_end==='12'&&sent[0][1].b_start==='13','preview body: '+JSON.stringify(sent[0]));
  if(process.env.SP_SHOT){await pg.evaluate(()=>{const b=document.getElementById('spBox');if(b)b.scrollIntoView()});await pg.waitForTimeout(200);await pg.screenshot({path:process.env.SP_SHOT})}
  // typing again drops the old preview (must preview again)
  await pg.fill('#spBox input[data-spk="a2"]','11');check(!(await pg.$('#spBox .sp-prev')),'stale preview removed');
  await pg.fill('#spBox input[data-spk="a2"]','12');await pg.click('#spPrev');await pg.waitForSelector('#spGo');
  await pg.click('#spGo');
  await pg.waitForFunction(()=>(document.getElementById('spMsg')||{}).textContent.includes('8개 접속'),null,{timeout:5000});
  const ed=sent.filter(x=>x[0]==='edit');check(ed.length===1&&ed[0][1].op==='splice_batch'&&ed[0][1].node===NB,'one join request: '+JSON.stringify(ed));
  await pg.click('#spClose');check(!(await pg.$('#spBox'))&&await pg.$('#spOpen'),'closes back to the button');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


CLICK_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:950},deviceScaleFactor:+(process.env.SP_SCALE||1)});const errors=[],dialogs=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>{dialogs.push(d.message());d.accept()});
  const PV=__PV__,NB=__NB__,A=__A__,B=__B__;const sent=[];
  await pg.route('**/api/**',r=>{const u=r.request().url();let body={};try{body=JSON.parse(r.request().postData()||'{}')}catch(e){}
    if(u.includes('splice_preview')){sent.push(['preview',body]);const v=PV[body.a_start+'-'+body.a_end+'-'+(body.fill||'')];
      return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(v?{ok:true,value:v}:{ok:false,error:'no mock '+JSON.stringify(body)})})}
    if(u.endsWith('/api/edit')){sent.push(['edit',body]);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,result:body.op==='splice_del'?'5번 연결 해제 · 이을 때 들어간 내역 1칸 되돌림':'1개 접속',where:'전도면'})})}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  await pg.evaluate(NB=>select('node',NB),NB);
  await pg.click('#spOpen');
  check(await pg.$('#spBox .sp-colw .sp-colh select[data-spk="a"]')&&await pg.$('#spBox .sp-colw .sp-colh select[data-spk="b"]'),'cable pickers above each list');
  await pg.selectOption('#spBox select[data-spk="a"]',A);await pg.selectOption('#spBox select[data-spk="b"]',B);
  const dis=await pg.evaluate(([A,B])=>({inB:document.querySelector(`#spBox select[data-spk="b"] option[value="${A}"]`).disabled,inA:document.querySelector(`#spBox select[data-spk="a"] option[value="${B}"]`).disabled}),[A,B]);
  check(dis.inB&&dis.inA,'cable chosen on one side is greyed on the other: '+JSON.stringify(dis));
  const cls=s=>pg.getAttribute('#spBox [data-spn="'+s+'"]','class');
  check((await cls('A|3')).includes('sp-else'),'A3 joined elsewhere locked');
  check((await cls('A|5')).includes('sp-pair')&&(await cls('B|17')).includes('sp-pair'),'A5-B17 pair');
  check((await cls('A|1')).includes('sp-lone')&&!(await cls('A|10')).includes('sp-lone'),'A1 has data and no join = yellow, A10 empty not yellow');
  await pg.click('#spBox [data-spn="A|3"]');check(sent.length===0&&(await pg.textContent('#spMsg')).includes('먼저 끊'),'locked core sends nothing');
  // A1 + B13 -> nothing until Enter
  await pg.click('#spBox [data-spn="A|1"]');check((await cls('A|1')).includes('sp-pick'),'A1 picked (blue)');
  await pg.click('#spBox [data-spn="B|13"]');await pg.waitForTimeout(150);
  check(sent.length===0,'no join on the second click');check(await pg.$('#spJoin'),'연결 button shown');
  if(process.env.SP_SHOT){await pg.evaluate(()=>document.getElementById('spBox').scrollIntoView());await pg.waitForTimeout(200);await pg.screenshot({path:process.env.SP_SHOT})}
  await pg.keyboard.press('Enter');
  await pg.waitForFunction(()=>(document.getElementById('spMsg')||{}).textContent.includes('Ctrl+Z'),null,{timeout:5000});
  let ed=sent.filter(x=>x[0]==='edit');
  check(ed.length===1&&ed[0][1].op==='splice_batch'&&ed[0][1].a_start===1&&ed[0][1].a_end===1&&ed[0][1].b_start===13&&ed[0][1].b_end===13&&ed[0][1].allow_diff===0,'Enter joins one pair: '+JSON.stringify(ed));
  // B20 then A8 (different core ID) -> Space -> asks -> allow_diff
  await pg.click('#spBox [data-spn="B|20"]');await pg.click('#spBox [data-spn="A|8"]');await pg.keyboard.press(' ');
  await pg.waitForFunction(n=>window.__n=(window.__n||0)+0||true,null);
  for(let i=0;i<50&&sent.filter(x=>x[0]==='edit').length<2;i++)await pg.waitForTimeout(100);
  ed=sent.filter(x=>x[0]==='edit');check(ed.length===2&&ed[1][1].allow_diff===1&&ed[1][1].a_start===8&&ed[1][1].b_start===20,'Space + diff ask: '+JSON.stringify(ed[1]));
  check(dialogs.some(m=>m.includes('코어ID가 달라요')),'asked about different IDs');
  // drag A9..A12 then 동일연결
  const b9=await (await pg.$('#spBox [data-spn="A|9"]')).boundingBox(),b12=await (await pg.$('#spBox [data-spn="A|12"]')).boundingBox();
  await pg.mouse.move(b9.x+20,b9.y+b9.height/2);await pg.mouse.down();await pg.mouse.move(b9.x+20,b9.y+b9.height*1.5,{steps:3});await pg.mouse.move(b12.x+20,b12.y+b12.height/2,{steps:6});await pg.mouse.up();
  await pg.waitForSelector('#spSame');
  check((await cls('A|10')).includes('sp-pick')&&(await cls('A|12')).includes('sp-pick')&&!(await cls('A|13')).includes('sp-pick'),'drag picks 9~12');
  await pg.click('#spSame');
  for(let i=0;i<50&&sent.filter(x=>x[0]==='edit').length<3;i++)await pg.waitForTimeout(100);
  ed=sent.filter(x=>x[0]==='edit');const sm=ed[2]&&ed[2][1];
  check(sm&&sm.fill==='b'&&sm.a_start===9&&sm.a_end===12&&sm.b_start===9&&sm.b_end===12,'same-number join: '+JSON.stringify(sm));
  check(dialogs.some(m=>m.includes('동일연결')),'same-number join asks with a summary: '+JSON.stringify(dialogs));
  // cut A5-B17 -> revert
  await pg.click('#spBox [data-spcut="'+A+'|5"]');
  await pg.waitForFunction(()=>(document.getElementById('spMsg')||{}).textContent.includes('되돌림'),null,{timeout:5000});
  ed=sent.filter(x=>x[0]==='edit');const ct=ed[3][1];check(ct.op==='splice_del'&&ct.cable===A&&ct.n===5&&ct.revert===1,'cut with revert: '+JSON.stringify(ct));
  await pg.click('#spBox [data-spmode="range"]');check(await pg.$('#spBox input[data-spk="a1"]'),'number mode kept');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


STALE_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.evaluate(()=>setView('before'));
  const NB=__NB__,R=__R__;
  await pg.evaluate(NB=>select('node',NB),NB);await pg.click('#spOpen');
  for(const bad of ['','gone-cable']){
    await pg.evaluate(([bad,NB])=>{spT.b=bad;spRedraw(N[NB])},[bad,NB]);
    const st=await pg.evaluate(()=>({b:spT.b,a:spT.a,sel:document.querySelector('#spBox select[data-spk="b"]').value,rows:document.querySelectorAll('#spBox .sp-col[data-col="B"] .sp-c').length}));
    check(st.b&&st.b!==st.a&&st.sel===st.b&&st.rows>0,'stale B '+JSON.stringify(bad)+' fixed: '+JSON.stringify(st));
  }
  await pg.selectOption('#spBox select[data-spk="b"]',R);
  const st=await pg.evaluate(()=>({rows:document.querySelectorAll('#spBox .sp-col[data-col="B"] .sp-c').length,t:document.querySelector('#spBox .sp-col[data-col="B"]').textContent.slice(0,40)}));
  check(st.rows===72&&st.t.includes('R1'),'removal cable lists 72 cores: '+JSON.stringify(st));
  check(!errors.length,'errors: '+errors.join('|'));console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
