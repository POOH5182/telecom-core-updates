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
    def make(self,kind,field=False):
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
        """V479: 눌러서 잇기 - A 코어 + B 코어 누르면 한 쌍 접속, 다른 곳과 이어진 코어는 못 고름, 코어ID 다름은 물어봄, 끊기."""
        self.make('before',field=True)
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        pv={str(a):self.preview(a_start=a,a_end=a,b_start=b,b_end=b) for a,b in ((1,13),(8,20))}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(CLICK_JS.replace('__NB__',json.dumps(str(self.nb))).replace('__A__',json.dumps(str(self.a))).replace('__B__',json.dumps(str(self.b)))
                                        .replace('__PV__',json.dumps(pv,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8',env=dict(os.environ))
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser click mode: A core + B core = one join, busy core locked, different ID asks, cut button')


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
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:+(process.env.SP_SCALE||1)});const errors=[],dialogs=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>{dialogs.push(d.message());d.accept()});
  const PV=__PV__,NB=__NB__,A=__A__,B=__B__;const sent=[];
  await pg.route('**/api/**',r=>{const u=r.request().url();let body={};try{body=JSON.parse(r.request().postData()||'{}')}catch(e){}
    if(u.includes('splice_preview')){sent.push(['preview',body]);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:PV[String(body.a_start)]})})}
    if(u.endsWith('/api/edit')){sent.push(['edit',body]);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,result:'1개 접속',where:'전도면'})})}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  await pg.evaluate(NB=>select('node',NB),NB);
  await pg.click('#spOpen');
  await pg.selectOption('#spBox select[data-spk="a"]',A);await pg.selectOption('#spBox select[data-spk="b"]',B);
  const st=await pg.evaluate(()=>({a:document.querySelectorAll('#spBox .sp-col[data-col="A"] .sp-c').length,b:document.querySelectorAll('#spBox .sp-col[data-col="B"] .sp-c').length,
    else3:document.querySelector('#spBox [data-spn="A|3"]').className,pair5:document.querySelector('#spBox [data-spn="A|5"]').className,pairB:document.querySelector('#spBox [data-spn="B|17"]').className,
    t5:document.querySelector('#spBox [data-spn="A|5"]').textContent}));
  check(st.a===24&&st.b===24,'both core lists: '+JSON.stringify(st));
  check(st.else3.includes('sp-else'),'A3 joined elsewhere is locked: '+st.else3);
  check(st.pair5.includes('sp-pair')&&st.pairB.includes('sp-pair')&&st.t5.includes('B 17'),'A5 <-> B17 shown as a pair: '+JSON.stringify(st));
  // locked core: no request
  await pg.click('#spBox [data-spn="A|3"]');check(sent.length===0,'locked core sends nothing');
  check((await pg.textContent('#spMsg')).includes('먼저 끊'),'locked core explains');
  // A1 then B13 -> one join
  await pg.click('#spBox [data-spn="A|1"]');
  check((await pg.getAttribute('#spBox [data-spn="A|1"]','class')).includes('sp-pick'),'picked A1 is yellow');
  if(process.env.SP_SHOT){await pg.evaluate(()=>document.getElementById('spBox').scrollIntoView());await pg.waitForTimeout(200);await pg.screenshot({path:process.env.SP_SHOT})}
  await pg.click('#spBox [data-spn="B|13"]');
  await pg.waitForFunction(()=>(document.getElementById('spMsg')||{}).textContent.includes('이었어요'),null,{timeout:5000});
  let ed=sent.filter(x=>x[0]==='edit');
  check(ed.length===1&&ed[0][1].op==='splice_batch'&&ed[0][1].a_start===1&&ed[0][1].a_end===1&&ed[0][1].b_start===13&&ed[0][1].b_end===13&&ed[0][1].allow_diff===0,'one pair join: '+JSON.stringify(ed));
  // B20 first then A8 (different core ID) -> asks, then joins with allow_diff
  await pg.click('#spBox [data-spn="B|20"]');await pg.click('#spBox [data-spn="A|8"]');
  await pg.waitForFunction(()=>(document.getElementById('spMsg')||{}).textContent.includes('이었어요'),null,{timeout:5000});
  ed=sent.filter(x=>x[0]==='edit');check(ed.length===2&&ed[1][1].allow_diff===1&&ed[1][1].a_start===8&&ed[1][1].b_start===20,'diff join after asking: '+JSON.stringify(ed[1]));
  check(dialogs.some(m=>m.includes('코어ID가 달라요')),'asked about different IDs: '+JSON.stringify(dialogs));
  // cut the A5-B17 pair
  await pg.click('#spBox [data-spcut="'+A+'|5"]');
  await pg.waitForFunction(()=>(document.getElementById('spMsg')||{}).textContent.includes('끊었어요'),null,{timeout:5000});
  ed=sent.filter(x=>x[0]==='edit');check(ed.length===3&&ed[2][1].op==='splice_del'&&ed[2][1].cable===A&&ed[2][1].n===5,'cut: '+JSON.stringify(ed[2]));
  // number mode is still there
  await pg.click('#spBox [data-spmode="range"]');check(await pg.$('#spBox input[data-spk="a1"]'),'number mode kept');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
