"""V306/V314/V315/V318/V320/V321: 전도면 미완료 안에서 최종확인 (user 2026-12-17).

전도면 현황: 미완료 = 최종확인 안 한 코어 전부 (신호확인필요·보류·양단 안맞음 포함).
양쪽 신호 ON 코어는 미완료 목록 맨 위 -> 「최종확인」 -> 완료, 완료에서 「확정 풀기」.
내역 같음/다름 표시. 신호가 ON이 아니게 바뀌면 확인은 저절로 안 셈.
Prints stay ASCII (Windows console)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_during_status import cable,core,node
from check_work_views import FakeApp,put

W=code['App'].__init__.__globals__['workflow']


class StatusValue(unittest.TestCase):
    def rows(self,confirmed=None):
        cables=[cable('CUT','절단'),cable('OLD','기설')]
        cores={'CUT':[core(1,'R-1','R-1','on',bd='A'),core(2,'C-2','C-2',''),core(3,'H-3','H-3','errcore'),core(4,'M-4','M-4','on'),
                      core(5,'F-5','F-5','off'),core(6,'D-6','D-6','on',bd='X'),core(7,'E-7','E-7','exception')],
               'OLD':[core(1,'R-1','R-1','on',s='유지',bd='A'),core(4,'M-4','M-4','off',s='유지'),core(6,'D-6','D-6','on',s='유지',bd='Y'),core(9,'Z-9','Z-9','errcore',s='유지')]}
        k8=core(8,'S-8','S-8','',s='유지');k8['ks']='같은 코어ID가 끊긴 채로 2조각이에요';cores['OLD'].append(k8)
        # V425: auto done (same signal + detail) is tested in check_er_test_drawing; here every core is released
        # (「확정 풀기」) so the button flow is checked as before
        rel={k:{'at':'x'} for k in ('r-1','c-2','h-3','m-4','f-5','d-6','e-7','s-8','z-9')}
        st=wf.work_view_during_status([node('A'),node('B')],cables,cores,None,confirmed,rel)
        return st,{r['id']:r for r in st['rows']}

    def test_before_states(self):
        st,r=self.rows()
        self.assertEqual({k:r[k]['bstate'] for k in r},{'R-1':'undone','C-2':'undone','H-3':'undone','M-4':'undone','F-5':'undone','D-6':'undone','E-7':'undone','S-8':'','Z-9':''})
        # V487 (user): S-8 is broken only on a 기설 cable (not a work core) -> not in the 전도면 현황
        self.assertEqual({k:r[k].get('bsig') for k in r if k not in ('Z-9','S-8')},{'R-1':'ready','C-2':'chk','H-3':'hold','M-4':'mix','F-5':'off','D-6':'ready','E-7':'exc'})
        self.assertTrue(r['R-1']['bsame']);self.assertFalse(r['D-6']['bsame'])
        self.assertEqual((st['btotal'],st['bdone'],st['bcomplete'],st['bundone'],st['bready'],st['bhold'],st['boff'],st['bexc']),(7,0,0,7,4,1,1,1))
        print('PASS before view: work cores only (system break on a kept cable left out), everything undone until final confirm (ON/OFF/exception wait)')

    def test_ready_with_blank_middle(self):
        """V337: signals are per number now; ON at both ends + a blank middle number = ready,
        a number still asking for a check (half wait/part) = not ready."""
        cables=[cable('CUT','절단'),cable('MID','기설'),cable('END','기설')]
        a=core(1,'W-1','W-1','on');m=core(1,'W-1','W-1','',s='유지');m['jb']=2;e=core(1,'W-1','W-1','on',s='유지')
        cores={'CUT':[a],'MID':[m],'END':[e]}
        st=wf.work_view_during_status([node('A'),node('B')],cables,cores,None,None)
        self.assertEqual({r['id']:r['bsig'] for r in st['rows']},{'W-1':'ready'})
        e2=dict(e,sb='');e2['hb']=['wait','x'];a2=dict(a,hb=['part','y'])
        st=wf.work_view_during_status([node('A'),node('B')],cables,{'CUT':[a2],'MID':[m],'END':[e2]},None,None)
        self.assertEqual({r['id']:r['bsig'] for r in st['rows']},{'W-1':'half'})
        print('PASS both ends ON with a blank middle number waits for final confirm; a number to check keeps it undone')

    def test_off_needs_both_ends(self):
        """V380: OFF waits for final confirm only when every end number is OFF; one end OFF = halfoff."""
        cables=[cable('CUT','절단'),cable('END','기설')]
        a=core(1,'O-1','O-1','off');e=core(1,'O-1','O-1','off',s='유지')
        st=wf.work_view_during_status([node('A'),node('B')],cables,{'CUT':[a],'END':[e]},None,None)
        self.assertEqual({r['id']:r['bsig'] for r in st['rows']},{'O-1':'off'})
        st=wf.work_view_during_status([node('A'),node('B')],cables,{'CUT':[a],'END':[dict(e,sb='')]},None,None)
        self.assertEqual({r['id']:r['bsig'] for r in st['rows']},{'O-1':'halfoff'})
        st=wf.work_view_during_status([node('A'),node('B')],cables,{'CUT':[a],'END':[dict(e,sb='')]},None,{'o-1':{'at':'x'}})
        self.assertEqual((st['rows'][0]['bstate'],st['bdone']),('undone',0))
        print('PASS OFF needs both ends OFF before final confirm; one end OFF stays undone')

    def test_confirmed_goes_done(self):
        st,r=self.rows({'r-1':{'at':'x'},'m-4':{'at':'x'},'d-6':{'at':'y'},'f-5':{'at':'z'}})
        self.assertEqual(r['R-1']['bstate'],'done');self.assertEqual(r['D-6']['bstate'],'done');self.assertEqual(r['F-5']['bstate'],'done')  # V380: confirmed both-OFF -> 완료
        self.assertEqual(r['M-4']['bstate'],'undone')   # not both ON -> confirmation does not count
        self.assertEqual((st['bdone'],st['bcomplete'],st['bundone'],st['bready'],st['boff'],st['boffc']),(3,3,4,1,1,1))
        st0,_=self.rows()
        self.assertEqual((st['done'],st['undone'],st['chk'],st['hold']),(st0['done'],st0['undone'],st0['chk'],st0['hold']))
        print('PASS confirmed both-ON cores count as done, confirmed OFF goes to no-signal; stale confirmation ignored; during view unchanged')


class StoreOp(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);nb=b.add_node('B',400,0)
        self.k=b.add_cable(na,nb,'K','12C','절단')
        put(b,self.k,1,'Q-1');b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=1",(self.k,));b.conn.commit()
        b.conn.execute("INSERT OR REPLACE INTO workflow_state VALUES('work_view_auto_released','{\"q-1\":{\"at\":\"x\"}}')");b.conn.commit()  # V425: test the button, not auto done
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_confirm_op(self):
        res=self.app.work_view_edit({'op':'core_confirm','view':'before','keys':['Q-1'],'on':True})
        self.assertTrue(res['ok'],res)
        self.assertIn('q-1',W.work_view_confirmed(self.before))
        rows={r['id']:r for r in res['scene']['during']['rows']}
        self.assertEqual(rows['Q-1']['bstate'],'done',rows)
        res=self.app.work_view_edit({'op':'core_confirm','view':'before','keys':['Q-1'],'on':False})
        self.assertTrue(res['ok'],res);self.assertEqual(W.work_view_confirmed(self.before),{})
        with self.assertRaises(ValueError):W.work_view_confirm_set(self.before,[''],True)
        print('PASS core_confirm op saves / clears the confirmation and the scene follows')

    def test_page_source(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function cfActs','function cfSet',"op:'core_confirm'",'function k2Row','최종확인만 하면 됨','bundone'):
            self.assertIn(mark,page,mark)
        print('PASS page source has the final-confirm list and actions')

    def test_browser(self):
        node_bin=shutil.which('node')
        if not node_bin:print('SKIP node not installed');return
        if subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        W.work_view_confirm_set(self.before,['Q-1'],True);self.before.conn.commit()
        after=self.app.work_view_scene();after=after.get('value',after) if isinstance(after,dict) and 'value' in after else after
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answer.json').write_text(json.dumps({'ok':True,'scene':after,'result':'ok','where':'before'},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('CONFIRM_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['CONFIRM_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: both-ON core on top of undone, final confirm moves it to done')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answer=fs.readFileSync(path.join(dir,'answer.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='edit'){edits.push(JSON.parse(req.postData()||'{}'));body=answer}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('before')});
  /* V314 (user): 전도면 현황 = 완료·미완료 / 보류·예외 / 신호없음 */
  /* V435 (user): 완료 · 미완료 · 신호없음/해지 · 보류 (보류는 오른쪽) */
  const keys=await pg.$$eval('#dash .kpis [data-kpi]',a=>a.map(x=>x.dataset.kpi));
  check(JSON.stringify(keys)===JSON.stringify(['d:done','d:undone','d:oe']),'before tiles order: '+JSON.stringify(keys)+' '+errors.join('|'));
  const un=await pg.$('#dash [data-kpi="d:undone"]');check(un,'undone tile');
  check((await un.textContent()).includes('확인 대기'),'undone tile shows waiting count: '+(await un.textContent()));
  await un.click();
  const rows=await pg.$$('#dash [data-kl]');check(rows.length===1,'one row: '+rows.length);
  const t=await rows[0].textContent();check(t.includes('Q-1')&&t.includes('양쪽 ON'),'row: '+t);
  /* V513 (user 「가」): 두 줄 + 묶음 머리 */
  check(await pg.$('#dash .k2-grp[data-k2g="ok"]')&&await rows[0].$('.k2-dot')&&await rows[0].$('.k2-2'),'V513 grouped two-line row');
  /* V333: 상태가 한 가지뿐이어도 보기 버튼이 보여요 */
  const one=await pg.$$eval('#dash [data-ksub]',a=>a.map(x=>x.dataset.ksub));check(JSON.stringify(one)===JSON.stringify(['*','ready']),'chips with one state: '+JSON.stringify(one));
  await rows[0].click();
  check(await pg.$('#cfGo'),'final confirm button');
  check(await pg.$('#excGo')&&await pg.$('#excNote'),'V318: exception with note in before undone list');
  await pg.screenshot({path:path.join(dir,'shot-confirm-list.png')});
  await pg.click('#cfGo');
  await pg.waitForFunction("!document.querySelector('#cfGo')",null,{timeout:5000}).catch(()=>{});
  check(edits.length===1&&edits[0].op==='core_confirm'&&edits[0].on===true&&edits[0].keys[0]==='Q-1','edit body: '+JSON.stringify(edits));
  const done=await pg.$eval('#dash [data-kpi="d:done"]',e=>e.textContent);check(done.includes('1'),'done 1: '+done);
  await pg.click('#dash [data-kpi="d:done"]');const dr=await pg.$$('#dash [data-kl]');check(dr.length===1,'done row');
  await dr[0].click();const b=await pg.$('#cfGo');check(b&&(await b.textContent()).includes('확정 풀기'),'unconfirm button');
  /* V320: 상태 버튼으로 원하는 상태만 보기 */
  await pg.evaluate(()=>{const r=D.during.rows[0];D.during.rows.push(Object.assign({},r,{id:'C-9',bstate:'undone',bsub:'chk',bsig:'chk',bconf:''}),Object.assign({},r,{id:'H-9',bstate:'undone',bsub:'hold',bsig:'hold',bconf:''}));kpiSel='d:undone';kpiPick=null;renderAll()});
  /* V325 (user): 처음엔 「전체」만 켜짐, 상태 버튼을 누르면 그 상태만 */
  let chips=await pg.$$eval('#dash [data-ksub]',a=>a.map(x=>x.dataset.ksub+(x.classList.contains('on')?'+':'')));check(JSON.stringify(chips)===JSON.stringify(['*+','chk','hold']),'chips: '+JSON.stringify(chips));
  check((await pg.$$('#dash [data-kl]')).length===2,'two rows before filter');
  await pg.click('#dash [data-ksub="hold"]');let ids=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));
  check(JSON.stringify(ids)===JSON.stringify(['H-9']),'only hold shown: '+JSON.stringify(ids));
  chips=await pg.$$eval('#dash [data-ksub]',a=>a.map(x=>x.dataset.ksub+(x.classList.contains('on')?'+':'')));check(JSON.stringify(chips)===JSON.stringify(['*','chk','hold+']),'chips after: '+JSON.stringify(chips));
  /* V340: 하나씩만 · 다른 버튼 누르면 그걸로 바뀜 · 같은 버튼 다시 누르면 전체 */
  await pg.click('#dash [data-ksub="chk"]');ids=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));
  check(JSON.stringify(ids)===JSON.stringify(['C-9']),'switch to chk only: '+JSON.stringify(ids));
  await pg.click('#dash [data-ksub="chk"]');check((await pg.$$('#dash [data-kl]')).length===2,'same chip again = all');
  await pg.click('#dash [data-ksub="*"]');check((await pg.$$('#dash [data-kl]')).length===2,'all again');
  /* V321: 보류에서 사유 적고 예외로 */
  const hi=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent).indexOf('H-9'));await pg.click('#dash [data-kl="'+hi+'"]');
  check(await pg.$('#excGo')&&await pg.$('#excNote'),'hold row: exception with note');
  /* 보류 칸 없음: 보류 코어는 미완료 맨 아래 「보류」 묶음 + 미완료 칸 「보류 N」 */
  await pg.evaluate(()=>{kpiSel='d:undone';kpiPick=null;renderAll()});check((await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent))).includes('H-9'),'hold core listed in undone');
  /* V435→V565: 최종확인한 양쪽 OFF = 완료 칸 · 확정 풀기 · 최종확인 전 OFF는 미완료 */
  await pg.evaluate(()=>{const r=D.during.rows[0];D.during.rows.push(Object.assign({},r,{id:'F-8',bstate:'done',bsub:'off',bsig:'off',bconf:'x'}),Object.assign({},r,{id:'F-7',bstate:'undone',bsub:'off',bsig:'off',bconf:''}));D.during.boffc=1;kpiSel='d:done';kpiPick=null;renderAll()});
  /* V565 (user 「가」): 신호없음/해지 칸 없음 · 최종확인한 양쪽 OFF = 완료 칸 안 회색 점 「신호 OFF」 */
  let offIds=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));check(!offIds.includes('F-8')&&!offIds.includes('F-7'),'confirmed OFF not in done tile (신호없음/예외 칸): '+JSON.stringify(offIds));
  await pg.evaluate(()=>{kpiSel='d:oe';kpiPick=null;renderAll()});offIds=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));check(offIds.includes('F-8')&&!offIds.includes('F-7'),'신호없음/예외 tile lists confirmed OFF: '+JSON.stringify(offIds));
  const kk=await pg.$$eval('#dash .kpis [data-kpi]',a=>a.map(x=>x.dataset.kpi));check(JSON.stringify(kk)===JSON.stringify(['d:done','d:undone','d:oe']),'V565 tile order: '+JSON.stringify(kk));
  const subs=await pg.$$eval('#dash [data-ksub]',a=>a.map(x=>x.dataset.ksub));check(JSON.stringify(subs)===JSON.stringify(['*','doff','exc']),'신호없음/예외 chips: '+JSON.stringify(subs));
  await pg.click('#dash [data-ksub="doff"]');offIds=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));check(JSON.stringify(offIds)===JSON.stringify(['F-8']),'OFF chip lists confirmed OFF only: '+JSON.stringify(offIds));
  check((await pg.$eval('#dash [data-kl] .k2-why',e=>e.textContent))==='신호 OFF','OFF row reason');
  await pg.click('#dash [data-kl="0"]');const ub=await pg.$('#cfGo');check(ub&&(await ub.textContent()).includes('확정 풀기'),'confirmed OFF: unconfirm button');
  await pg.evaluate(()=>{kpiSel='d:undone';kpiPick=null;renderAll()});offIds=await pg.$$eval('#dash [data-kl] .t',a=>a.map(x=>x.textContent));
  check(offIds.includes('F-7')&&!offIds.includes('F-8'),'unconfirmed OFF waits in undone: '+JSON.stringify(offIds));
  /* V354 (user): 현황 칸 아래 가장자리를 끌어서 높이 늘리기 */
  const vg=await pg.$('#dashVGrip');check(vg,'bottom grip');
  const h0=(await pg.$eval('#dash',e=>e.getBoundingClientRect().height));const gb=await vg.boundingBox();
  await pg.mouse.move(gb.x+gb.width/2,gb.y+gb.height/2);await pg.mouse.down();await pg.mouse.move(gb.x+gb.width/2,gb.y+260,{steps:5});await pg.mouse.up();
  const h1=(await pg.$eval('#dash',e=>e.getBoundingClientRect().height));check(h1>h0+100,'dash taller after drag: '+h0+' -> '+h1);
  check(await pg.$eval('#dash',e=>e.classList.contains('tall')),'tall class');
  await pg.evaluate(()=>{kpiSel='d:done';renderAll()});const h2=(await pg.$eval('#dash',e=>e.getBoundingClientRect().height));check(Math.abs(h2-h1)<3,'height kept after re-render: '+h2);
  await pg.dblclick('#dashVGrip');check(!(await pg.$eval('#dash',e=>e.classList.contains('tall'))),'double click resets height');
  check(!errors.length,'errors: '+errors.join('|'));
  await pg.screenshot({path:path.join(dir,'shot-confirm-done.png')});
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
