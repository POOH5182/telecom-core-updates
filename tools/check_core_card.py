"""V504 (user 2026-12-27): 코어를 누르면 그 코어 정보를 도면 가운데 위 #coreCard에 띄운다.
V506 (user: 첫번째줄 빼곤 다 없어도 됨, 경로는 안 보여줘도 돼): 한 줄만 = 코어ID·내역·신호·상태·이어짐 + 작은 X.
V511 (user: 어디서든 코어 누르고 코어내역 수정 쉽게 + 코어내역 완전히 보이게): 내역은 자르지 않음(길면 다음 줄),
내역/✎ 누르면 그 자리에서 고치기 (Enter 저장 · Esc 취소) = detail_bulk (같은 코어ID 모든 칸, 전·후도면, Ctrl+Z 한 번),
내역이 다른 칸·코어ID가 다른 칸이 있으면 먼저 몇 칸 바뀌는지 보여 줌.
V512 (user: 현황에서 RN으로 가는 코어 눌렀더니 카드 안 나옴): 케이블 경로 없는 RN 포트 코어도 카드 (rnFocus 따라감) + 내역 고치기. 케이블 표·함체 창·현황 목록 어디서 눌러도 같고,
다른 케이블 누르기 / Esc / X = 사라짐. 도구 상자·현황 칸과 겹치지 않는다. Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put
import check_detail_bulk as _db
LONG=_db.LONG


class CoreCard(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);nc=b.add_node('C',800,0)
        self.k=b.add_cable(na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,nc,'R','12C','기설')
        put(b,self.k,3,'P-1');put(b,self.r,5,'P-1');put(b,self.k,2,'P-2')
        b.conn.execute("UPDATE cores SET detail='CARD-DETAIL '||'(OK)T_LONG-DETAIL-TEXT-0123456789-ABCDEFGHIJ-0123456789-KLMNOPQRST' WHERE cable_id=? AND core_index=3",(self.k,));b.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        value=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        self.assertTrue(value.get('found'),value)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(str(self.k))).replace('__R__',json.dumps(str(self.r))).replace('__NB__',json.dumps(str(self.nb))).replace('__V__',json.dumps(value,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: one-line core card (id/detail/signal/state) at top centre, clears on other click/Esc/X, no overlap')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const V=__V__,K=__K__,R=__R__,edits=[];
  await pg.route('**/api/**',r=>{const u=r.request().url();let b={};try{b=JSON.parse(r.request().postData()||'{}')}catch(e){}
    if(u.includes('/api/edit')){edits.push(b);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'MOCK-SAVED'})});return}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(u.includes('trace')?{ok:true,value:V}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const card=()=>pg.evaluate(()=>{const b=$('coreCard'),q=b.getBoundingClientRect(),d=b.querySelector('.cc-det');return {on:b.style.display!=='none'&&q.width>0,t:b.textContent,h:q.height,dw:d?d.getBoundingClientRect().width:0,extra:b.querySelectorAll('.cc-c,.cc-p,#ccFold').length}});
  let st=await card();check(!st.on,'hidden at start '+JSON.stringify(st));
  // 1) cable table row click
  await pg.evaluate(K=>{setView('before');select('cable',K)},K);
  await pg.click('#side tr[data-row="3"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0&&rowTrace&&!rowTrace.busy,null,{timeout:5000});
  st=await card();
  check(st.on&&st.t.includes('P-1')&&st.t.includes('CARD-DETAIL'),'card shows id + detail: '+JSON.stringify(st));
  check(st.extra===0&&!st.t.includes('5번')&&!st.t.includes('MDF'),'no path/cables/fold: '+JSON.stringify(st));
  check(st.dw>300&&st.t.includes('KLMNOPQRST'),'long detail gets more room and is shown in full: '+JSON.stringify(st));
  st=await pg.evaluate(()=>{const d=$('ccDet');return {cut:d.scrollWidth>d.clientWidth+1,ws:getComputedStyle(d).whiteSpace,te:getComputedStyle(d).textOverflow}});
  check(!st.cut&&st.ws==='normal','detail not cut off: '+JSON.stringify(st));
  // narrow window: detail wraps to more lines instead of …
  await pg.setViewportSize({width:1000,height:900});await pg.evaluate(()=>coreCardPlace());
  st=await pg.evaluate(()=>{const d=$('ccDet');return {cut:d.scrollWidth>d.clientWidth+1,h:d.getBoundingClientRect().height,t:d.textContent}});
  check(!st.cut&&st.h>25&&st.t.endsWith('KLMNOPQRST'),'narrow: detail wraps in full: '+JSON.stringify(st));
  await pg.setViewportSize({width:1500,height:900});await pg.evaluate(()=>coreCardPlace());
  // edit in place: click detail -> input, Esc cancels and keeps the core path
  await pg.click('#ccDet');
  check(await pg.evaluate(()=>!!$('ccIn')&&document.activeElement===$('ccIn')),'click detail opens focused input');
  await pg.keyboard.press('Escape');
  st=await pg.evaluate(()=>({in:!!$('ccIn'),on:$('coreCard').style.display!=='none',ts:traceSet.size}));
  check(!st.in&&st.on&&st.ts>0,'Esc in input cancels edit only: '+JSON.stringify(st));
  // ✎ -> type -> redraw keeps typed text -> Enter: path has a slot with a different detail -> confirm count first
  edits.length=0;
  await pg.click('#ccEd');await pg.fill('#ccIn','NEW-DET');
  await pg.evaluate(()=>draw());
  check(await pg.evaluate(()=>$('ccIn')&&$('ccIn').value==='NEW-DET'),'redraw keeps typed text');
  await pg.keyboard.press('Enter');
  st=await pg.evaluate(()=>({cf:$('ccCf')?$('ccCf').textContent:'',n:0}));
  check(st.cf.includes('2칸')&&st.cf.includes('1칸')&&edits.length===0,'confirm shows counts before saving: '+JSON.stringify(st)+' '+edits.length);
  await pg.click('#ccSure');
  await pg.waitForFunction(()=>!busy,null,{timeout:5000});
  check(edits.length===1&&edits[0].op==='detail_bulk'&&JSON.stringify(edits[0].items)===JSON.stringify([['P-1','NEW-DET']]),'saves via detail_bulk: '+JSON.stringify(edits));
  check(await pg.evaluate(()=>$('coreCard').textContent.includes('MOCK-SAVED')),'server message shown in card');
  await pg.click('#ccCancel');
  // no overlap with tools/dash, sits in top area
  const ov=await pg.evaluate(()=>{const b=$('coreCard').getBoundingClientRect(),cv=$('canvas').getBoundingClientRect(),hit=x=>{if(!x||x.style.display==='none'||!x.offsetParent)return false;const q=x.getBoundingClientRect();return q.width>0&&q.left<b.right&&q.right>b.left&&q.top<b.bottom&&q.bottom>b.top};
    $('tools').style.display='';coreCardPlace();const b2=$('coreCard').getBoundingClientRect(),q=$('tools').getBoundingClientRect();
    return {dash:hit($('dash')),tools:(q.width>0&&q.left<b2.right&&q.right>b2.left&&q.top<b2.bottom&&q.bottom>b2.top),top:b.top-cv.top}});
  check(!ov.dash&&!ov.tools&&ov.top<200,'no overlap: '+JSON.stringify(ov));
  // 2) Esc clears
  await pg.evaluate(()=>{document.activeElement&&document.activeElement.blur()});
  await pg.keyboard.press('Escape');
  check(!(await card()).on,'Esc hides card');
  // 3) node window path (cmpTrace) shows the same card
  await pg.evaluate(K=>{select('node',C[K].b);return cmpTrace(K,3,null)},K);
  await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  st=await card();check(st.on&&st.t.includes('P-1')&&st.t.includes('CARD-DETAIL'),'node window click shows card: '+JSON.stringify(st));
  // another cable click clears
  await pg.evaluate(R=>select('cable',R),R);
  check(!(await card()).on,'other cable hides card');
  // 4) X button + fold
  await pg.evaluate(K=>select('cable',K),K);
  await pg.click('#side tr[data-row="3"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0&&rowTrace&&!rowTrace.busy,null,{timeout:5000});
  await pg.click('#ccOff');
  st=await pg.evaluate(()=>({on:$('coreCard').style.display!=='none',ts:traceSet.size}));
  check(!st.on&&st.ts===0,'X clears card and path: '+JSON.stringify(st));
  // RN port core with no cable path (현황 RN 내부 안 이어짐 / RN 포트 표): card from rnFocus
  await pg.evaluate(()=>{clearRowTrace();draw()});
  await pg.evaluate(NB=>{select('node',NB);rnFocusSet({rn:NB,rnport:'I_P1',id:'RN-X',detail:'RN-DET',rnwhy:'RN 내부 안 이어짐'},true)},__NB__);
  st=await card();check(st.on&&st.t.includes('RN-X')&&st.t.includes('RN-DET')&&st.t.includes('RN 내부 안 이어짐'),'RN-only core card: '+JSON.stringify(st));
  await pg.evaluate(NB=>{rnInfo={rows:[{port:'I_P1',core_id:'RN-X',detail:'FROM-TABLE',link:''}],out:[]};rnInfoNode=NB;coreCard()},__NB__);
  st=await card();check(st.t.includes('FROM-TABLE'),'RN card detail from port table: '+JSON.stringify(st));
  edits.length=0;await pg.click('#ccDet');await pg.fill('#ccIn','RN-NEW');await pg.keyboard.press('Enter');
  await pg.waitForFunction(()=>!busy,null,{timeout:5000});
  check(edits.length===1&&JSON.stringify(edits[0].items)===JSON.stringify([['RN-X','RN-NEW']]),'RN card saves via detail_bulk: '+JSON.stringify(edits));
  await pg.click('#ccCancel');
  await pg.evaluate(()=>{document.activeElement&&document.activeElement.blur()});
  await pg.keyboard.press('Escape');
  check(!(await card()).on,'Esc (RN focus off) hides RN card');
  await pg.evaluate(NB=>{rnFocusSet({rn:NB,rnport:'I_P1',id:'RN-X',detail:'RN-DET'},true)},__NB__);
  check((await card()).on,'RN card again');
  await pg.evaluate(R=>select('cable',R),R);
  check(!(await card()).on,'other click hides RN card');
  // empty slot
  await pg.evaluate(K=>traceRow(C[K],1),K);
  st=await card();check(st.on&&st.t.includes('빈칸'),'empty slot card: '+JSON.stringify(st));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

class CoreCardSave(_db.DetailBulkTests):
    """The card saves through detail_bulk: one core ID, every slot, both drawings, one Ctrl+Z."""
    def test_apply_both_drawings_keep_original_and_undo(self):pass
    def test_nothing_changed_and_restore_original(self):pass
    def test_system_compare_sees_short_as_original(self):pass
    def test_page_has_tab(self):pass
    def test_browser_tab(self):pass

    def test_card_save_and_ctrl_z(self):
        b0,a0=self.details('before'),self.details('after')
        res=self.app.work_view_edit(dict(op='detail_bulk',view='before',items=[['C2','짧은 내역']]))
        self.assertTrue(res['ok'],res)
        for side in ('before','after'):
            d=self.details(side)
            self.assertEqual(d[(str(self.k1),2)],'짧은 내역');self.assertEqual(d[(str(self.k2),2)],'짧은 내역')
            self.assertEqual(d[(str(self.k1),1)],f'C1 {LONG}','other core IDs untouched')
        self.app.work_view_history({'view':'before'})
        self.assertEqual(self.details('before'),b0,'one Ctrl+Z restores 전도면')
        print('PASS card save = detail_bulk on every slot of the core ID in both drawings, Ctrl+Z restores')


if __name__=='__main__':
    unittest.main()
