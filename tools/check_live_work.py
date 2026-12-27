"""V464 (user 2026-12-26): 「실시간 작업」 보기 (전+후도면 단추 대신).

- 후도면 기준. 함체·RN·케이블을 「작업 중」으로 바꾸기 전에는 그곳 코어가 작업코어로 안 올라옴 (미작업).
- 현황 칸: 미작업 · 작업중 · 작업완료 · 확인필요 · 확인완료 (+ 작업 기록).
- 코어 작업완료 체크, 내역 다름 체크(메모), 최종확인 (후도면 최종확인과 같은 확정).
- 시설 작업 끝인데 체크 안 한 코어 = 확인필요.
- 모든 일은 작업 기록(시간)에 남고, 기록을 지우면 그 기록이 만든 상태도 풀림 (최종확인이면 확정도).
- 페이지: 보기 단추 = 전도면 · 후도면 · 실시간 작업 (전+후도면 단추 없음), 작업 중 시설 깜빡임.
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
import check_auto_fix_move as fm

W=code['App'].__init__.__globals__['workflow']


class LiveWorkTests(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=None

    def live(self):
        self.app.work_view_scene_forget()
        return self.app.work_view_scene()['livew']

    def by(self,lv):return {r['id']:r for r in lv['rows']}

    def test_flow(self):
        lv=self.live();r=self.by(lv)
        self.assertEqual(sorted(r),['BIG','S2','SMALL'],lv)
        self.assertEqual(lv['counts']['wait'],3,'no work item -> every core waits (not a work core yet)')
        # 작업 시작 at M (all three pass M)
        self.e(op='live_item',view='after',kind='node',id=self.nm,state='on',name='M')
        lv=self.live();r=self.by(lv)
        self.assertEqual({k:v['st'] for k,v in r.items()},{'BIG':'doing','S2':'doing','SMALL':'doing'})
        self.assertEqual(lv['items'][0]['cores'],3);self.assertEqual(lv['items'][0]['st'],'on')
        # a cable item only raises its own cores
        self.e(op='live_item',view='after',kind='node',id=self.nm,state='',name='M')
        self.e(op='live_item',view='after',kind='cable',id=self.xs,state='on',name='XS')
        r=self.by(self.live());self.assertEqual((r['BIG']['st'],r['SMALL']['st'],r['S2']['st']),('wait','doing','doing'))
        self.e(op='live_item',view='after',kind='node',id=self.nm,state='on',name='M')
        self.e(op='live_item',view='after',kind='cable',id=self.xs,state='',name='XS')
        # 신설 replaces the cut cables -> cores ready (same connection as 전도면)
        self.new_cable(self.nm,self.nb)
        r=self.by(self.live());self.assertTrue(r['BIG']['ready'],r['BIG'])
        self.e(op='live_core',view='after',keys=['BIG'],what='work',on=True,names={'BIG':'BIG'})
        self.e(op='live_core',view='after',keys=['SMALL'],what='mm',on=True,note='현장 내역 다름')
        r=self.by(self.live())
        self.assertEqual(r['BIG']['st'],'worked',r['BIG']);self.assertTrue(r['BIG']['work'])
        self.assertEqual(r['SMALL']['st'],'check');self.assertIn('현장 내역 다름',' '.join(r['SMALL']['why']))
        # 최종확인 = 후도면 최종확인 too
        self.e(op='live_confirm',view='after',keys=['S2'],on=True,names={'S2':'S2'},paths={'s2':r['S2']['apath']})
        lv=self.live();r=self.by(lv);self.assertEqual(r['S2']['st'],'done',r['S2']);self.assertTrue(r['S2']['work'],'confirm marks work too')
        a=self.after()
        try:self.assertIn('s2',W.work_view_after_confirmed(a))
        finally:a.close()
        self.assertEqual(self.app.work_view_scene()['afterst']['done'],1)
        log=lv['log'];self.assertGreaterEqual(len(log),6);self.assertTrue(all(x.get('at') for x in log))
        self.assertTrue(all(x.get('who') for x in log),'V466: who is logged')
        self.assertEqual(log[0]['act'],'confirm','newest first')
        # 기록 지우기 -> 최종확인도 풀림
        self.e(op='live_log_del',view='after',ids=[log[0]['id']])
        lv=self.live();r=self.by(lv);self.assertEqual(r['S2']['st'],'doing',r['S2'])
        a=self.after()
        try:self.assertNotIn('s2',W.work_view_after_confirmed(a))
        finally:a.close()
        self.assertFalse(any(x['id']==log[0]['id'] for x in lv['log']))
        # 작업 끝 -> unchecked cores need a look
        self.e(op='live_item',view='after',kind='node',id=self.nm,state='done',name='M')
        r=self.by(self.live());self.assertEqual(r['S2']['st'],'check');self.assertIn('작업 끝',' '.join(r['S2']['why']))
        self.assertEqual(r['BIG']['st'],'worked')
        # undo (Ctrl+Z) works on live edits too
        self.app.work_view_history({'view':'after'})
        r=self.by(self.live());self.assertEqual(r['S2']['st'],'doing','Ctrl+Z took 작업 끝 back')
        # V468 시설 메모 + 확인필요 이유 코드
        self.e(op='live_memo',view='after',kind='node',id=self.nm,memo='맨홀 3번')
        lv=self.live();self.assertEqual([x['memo'] for x in lv['items'] if x['key']=='node:'+self.nm],['맨홀 3번']);self.assertEqual(lv['log'][0]['act'],'memo')
        self.assertIn('mm',self.by(lv)['SMALL']['whyk'])
        self.assertTrue(any('node:'+self.nm in x.get('via',[]) for x in lv['rows']),'V470 rows list the places they pass')
        r=self.by(lv);self.assertEqual(r['S2']['nums'].get(self.xs),2,'V489 number on each path cable');self.assertEqual(r['BIG']['nums'].get(self.xb),1)
        with self.assertRaises(ValueError):self.e(op='live_memo',view='after',kind='node',id=self.na,memo='x')
        # V467 여러 곳 한 번에
        self.e(op='live_item',view='after',kind='node',ids=[self.nm,self.nb],state='on',names={})
        its={x['key']:x['st'] for x in self.live()['items']};self.assertEqual((its['node:'+self.nm],its['node:'+self.nb]),('on','on'))
        self.app.work_view_history({'view':'after'});its={x['key']:x['st'] for x in self.live()['items']}
        self.assertNotIn('node:'+self.nb,its,'one Ctrl+Z undoes the multi start')
        # V472 작업 예정: not a work core yet, counts its cores; 예정 -> 작업 시작 sets the start; kind 'key' mixes kinds
        self.e(op='live_item',view='after',kind='node',id=self.nb,state='plan',name='B')
        lv=self.live();it=[x for x in lv['items'] if x['key']=='node:'+self.nb][0]
        self.assertEqual((it['st'],it['start']),('plan',''));self.assertEqual(it['cores'],3)
        self.assertTrue(all('node:'+self.nb not in r['hit'] for r in lv['rows']),'plan does not hit')
        self.e(op='live_item',view='after',kind='key',ids=['node:'+self.nb,'cable:'+self.xs],state='on',names={})
        its={x['key']:x for x in self.live()['items']};self.assertEqual(its['node:'+self.nb]['st'],'on');self.assertTrue(its['node:'+self.nb]['start'])
        self.assertEqual(its['cable:'+self.xs]['st'],'on')
        self.app.work_view_history({'view':'after'});its={x['key']:x['st'] for x in self.live()['items']}
        self.assertEqual(its.get('node:'+self.nb),'plan','one Ctrl+Z puts both back');self.assertNotIn('cable:'+self.xs,its)
        with self.assertRaises(ValueError):self.e(op='live_item',view='after',kind='x',id=self.nm,state='on')
        with self.assertRaises(ValueError):self.e(op='live_core',view='after',keys=['BIG'],what='zz',on=True)
        print('PASS live work: gated by work items, states, confirm = after confirm, log delete reverts, end -> check')

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for mark in ("['live','실시간 작업'","const TABS=","function liveBody()","data-lvdel","'live_item'","function drawLive()","'1 · 2 · 3','전도면 · 후도면 · 실시간 작업 보기'"):
            self.assertIn(mark,page,mark)
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.e(op='live_item',view='after',kind='node',id=self.nm,state='on',name='M')
        self.app.work_view_scene_forget()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NM__',json.dumps(self.nm)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        # V473: read-only page (보기 전용): live view opens, no edit buttons, no page errors
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live=None),encoding='utf-8')
            js=d/'run.js';js.write_text(RO_JS.replace('__NM__',json.dumps(self.nm)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: 3 view buttons, live tiles, item chip, blinking ring, side buttons, log list')


RO_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const NM=__NM__;
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('ALLOK');return}
  const pg=await browser.newPage({viewport:{width:1400,height:850}});const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":false}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.click('#views button[data-v="live"]');await pg.waitForTimeout(300);
  check((await pg.textContent('#dash')).includes('미작업'),'ro live dash');
  await pg.click('#dash [data-lv="doing"]');await pg.waitForTimeout(150);
  const rows=await pg.$$('#dash [data-lr]');if(rows.length){await rows[0].click();await pg.waitForTimeout(150)}
  check(!(await pg.$('#lvAct [data-lva="work1"]')),'ro: no work button');
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  check(!(await pg.$('#lvSide [data-lvs]')),'ro: no state buttons');
  await pg.click('#lvHelpBtn');await pg.waitForTimeout(100);await pg.keyboard.press('Escape');
  await pg.keyboard.press('Enter');await pg.waitForTimeout(100);
  check(!errors.length,'ro page errors: '+errors.join(' | '));console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const NM=__NM__;
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];const sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData()||'';sent.push(b);r.fulfill({status:200,contentType:'application/json',body:'{"ok":false,"error":"test"}'})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  const tabs=await pg.$$eval('#views button',b=>b.map(x=>x.dataset.v));
  check(JSON.stringify(tabs)==='["before","after","live"]','tabs '+JSON.stringify(tabs));
  await pg.click('#views button[data-v="live"]');await pg.waitForTimeout(300);
  check(await pg.evaluate(()=>liveW&&view==='after'),'live = after view + liveW');
  const dash=await pg.textContent('#dash');
  for(const t of ['실시간 작업 현황','미작업','작업중','작업완료','확인필요','확인완료','🕘 기록'])check(dash.includes(t),'dash has '+t);
  check(await pg.$('.lv-chip.on'),'work item chip');
  check(await pg.$('.lv-layer .lv-ring'),'blinking ring on the work node');
  check((await pg.$$('#dash [data-lr]')).length===3,'3 doing rows');
  await pg.click('#dash [data-lr="0"]');await pg.waitForTimeout(200);
  check(!(await pg.$('#lvAct [data-lva="go"]'))&&!(await pg.$('#lvAct [data-lva="sigon"]')),'V490 no core-edit / signal buttons');
  await pg.evaluate(n=>select('node',n),NM);await pg.click('#dash [data-lr="0"]');await pg.waitForTimeout(150);check(await pg.evaluate(()=>!sel.kind),'V472 row click clears the picked place');check(await pg.$('#lvAct [data-lva="work1"]'),'V472 row stays picked');
  check(await pg.$('#lvAct [data-lva="work1"]'),'work button');check(!(await pg.$('#lvAct [data-lva="mm1"]'))&&!(await pg.$('#lvAct [data-lva="conf1"]')),'V490 doing row = only the work button');
  check(!(await pg.textContent('#dash')).includes('🔧 작업 중'),'V490 one status tag per row');
  await pg.click('#lvAct [data-lva="work1"]');await pg.waitForTimeout(200);
  check(sent.some(b=>b.includes('"op":"live_core"')&&b.includes('"what":"work"')),'work sent');
  await pg.evaluate(n=>{select('node',n)},NM);await pg.waitForTimeout(200);
  check(await pg.$('#lvSide [data-lvs="done"]'),'side 작업 끝 button');
  // V495 title-row toggles: 작업중 · 끝단함체 · 중접함체 · 트는함체, colored when on, labels stay short
  {const ids=await pg.$$eval('.title-row .tg-row button',b=>b.map(x=>x.id+':'+x.textContent.trim()+':'+x.classList.contains('on')));
   check(ids[0]==='impMark:작업중:true'&&ids[1]==='termBtn:끝단함체:false','V495 toggles '+JSON.stringify(ids));
   check(ids.some(x=>x.startsWith('midSet:중접함체'))&&ids.some(x=>x.startsWith('turnBtn:트는함체')),'V495 mid/turn toggles up top '+JSON.stringify(ids));
   check(!(await pg.$('#side .imp-box #impMark'))&&!(await pg.$('#lvSide [data-lvs="on"]')),'V495 no duplicate work buttons');
   const n0=sent.length;await pg.click('#impMark');await pg.waitForTimeout(200);check(sent.slice(n0).some(b=>b.includes('"op":"rn_work"')&&b.includes('"on":false')),'V495 toggle off sends rn_work');
   if(process.env.TG_SHOT)await (await pg.$('#side')).screenshot({path:process.env.TG_SHOT});}
  check(await pg.$('#lvSide [data-lvallwork]'),'V466 side: all cores work button');
  check((await pg.$$('#lvSide [data-lvsw]')).length===3,'V467 side core list with work toggles');
  await pg.click('#lvSide [data-lvlog]');await pg.waitForTimeout(150);check(await pg.evaluate(()=>liveLogOpen&&liveItemF.startsWith('node:')),'V473 place log button');await pg.evaluate(()=>{liveLogOpen=false;liveItemF='';renderDash()});
  check(await pg.$('#lvSide .lv-here'),'V470 side progress bar');check((await pg.textContent('#lvSide .lv-hered')).includes('3'),'V470 side counts');
  check((await pg.textContent('.lv-badges')).includes('0/3'),'V467 map badge progress');
  await pg.fill('#lvQ','BIG');await pg.waitForTimeout(150);check((await pg.$$('#dash [data-lr]')).length===1,'V467 search filters list');
  await pg.fill('#lvQ','');await pg.waitForTimeout(150);
  // V470 Enter = 작업완료 on the picked row; 미작업 row shows the places it passes (작업 시작 buttons)
  let n0=sent.length;await pg.click('#dash [data-lr="0"]');await pg.waitForTimeout(150);await pg.keyboard.press('Enter');await pg.waitForTimeout(200);
  check(sent.slice(n0).some(b=>b.includes('"op":"live_core"')),'V470 Enter sends live_core');
  await pg.evaluate(()=>{window.__lv=JSON.stringify(D.livew);const r=D.livew.rows.find(x=>(x.via||[]).length);r.st='wait';r.hit=[];renderDash()});
  await pg.click('#dash [data-lv="wait"]');await pg.waitForTimeout(200);
  check((await pg.$$('#dash [data-lr]')).length>0,'V470 wait rows');
  await pg.click('#dash [data-lr="0"]');await pg.waitForTimeout(150);
  check((await pg.$$('#lvAct .lv-vb')).length>0,'V470 via buttons on a wait row');
  n0=sent.length;const vb=await pg.$('#lvAct .lv-vb:not([disabled])');check(vb,'V470 an enabled via button');await vb.click();await pg.waitForTimeout(200);
  check(sent.slice(n0).some(b=>b.includes('"op":"live_item"')&&b.includes('"state":"on"')),'V470 via button starts work');
  await pg.click('#dash [data-lv="wait"]');await pg.waitForTimeout(150);
  // V471 연결 다름 -> 자동 배치로 고치기 (one row and the whole reason group)
  await pg.evaluate(()=>{const r=D.livew.rows[0];r.st='check';r.whyk=['conn'];r.why=['연결이 전도면과 달라요'];D.livew.counts.check=1;liveSel=null;renderDash()});
  await pg.click('#dash [data-lv="check"]');await pg.waitForTimeout(150);await pg.click('#dash [data-lr="0"]');await pg.waitForTimeout(150);
  n0=sent.length;check(await pg.$('#lvAct [data-lva="fix"]'),'V471 fix button on a conn row');await pg.click('#lvAct [data-lva="fix"]');await pg.waitForTimeout(200);
  check(sent.slice(n0).some(b=>b.includes('"op":"auto_new"')&&b.includes('redo_ids')),'V471 fix sends auto_new redo_ids');
  await pg.click('#dash [data-lvwhy="conn"]');await pg.waitForTimeout(150);check(await pg.$('#lvFixAll'),'V471 fix-all button for conn reason');
  await pg.evaluate(()=>{const r=D.livew.rows[0];r.whyk=['noend','again'];r.ready=true;renderDash()});
  await pg.click('#dash [data-lvwhy="noend"]');await pg.waitForTimeout(150);n0=sent.length;check(await pg.$('#lvNoendAll'),'V473 noend group button');
  await pg.click('#lvNoendAll');await pg.waitForTimeout(150);check(sent.slice(n0).some(b=>b.includes('"op":"live_core"')),'V473 noend all sends work');
  await pg.click('#dash [data-lvwhy="again"]');await pg.waitForTimeout(150);n0=sent.length;check(await pg.$('#lvAgainAll'),'V473 again group button');
  await pg.click('#lvAgainAll');await pg.waitForTimeout(150);check(sent.slice(n0).some(b=>b.includes('"op":"live_confirm"')),'V473 again all confirms');
  await pg.click('#dash [data-lv="check"]');await pg.waitForTimeout(150);
  await pg.evaluate(()=>{D.livew=JSON.parse(window.__lv);livePick=null;renderAll()});await pg.waitForTimeout(150);
  // V473 all cores of a working place confirmed -> hint to end it
  await pg.evaluate(n=>{const L=JSON.parse(window.__lv);L.rows.forEach(r=>{if((r.hit||[]).includes('node:'+n))r.st='done'});D.livew=L;select('node',n)},NM);await pg.waitForTimeout(200);
  check(await pg.$('#lvSide .lv-alldone'),'V473 all-done hint');
  await pg.evaluate(()=>{D.livew=JSON.parse(window.__lv);select(null,null);renderAll()});await pg.waitForTimeout(150);
  {const v0=await pg.evaluate(()=>vb.w);await pg.click('#lvFit');await pg.waitForTimeout(150);check(await pg.evaluate(v=>vb.w!==v,v0),'V471 fit to work places changes the view')}
  await pg.click('#lvFade');await pg.waitForTimeout(150);check((await pg.$$('.lv-fade')).length>0,'V468 fade others');await pg.click('#lvFade');await pg.waitForTimeout(150);
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(150);
  check(await pg.$('#lvMemoGo'),'V468 memo box');
  check(await pg.$('#dash #lvCopy'),'V466 list copy');
  check((await pg.textContent('.lv-chip.on')).includes('0/3'),'V466 chip progress 0/3: '+(await pg.textContent('.lv-chip.on')));
  check(await pg.evaluate(()=>{const r=document.querySelector('.lv-layer .lv-ring');return getComputedStyle(r).animationName==='traceFlow'&&r.getAttribute('stroke-dasharray')}),'V466 ring flows (no blink)');
  check(!(await pg.evaluate(()=>[...document.styleSheets].some(ss=>{try{return [...ss.cssRules].some(r=>/lvBlink/.test(r.cssText))}catch(e){return false}}))),'no lvBlink');
  // V474 diary lists planned places
  await pg.evaluate(()=>{window.__lv2=JSON.stringify(D.livew);const L=JSON.parse(window.__lv2);L.items.push({key:'node:'+L.items[0].id+'x',kind:'node',id:L.items[0].id+'x',st:'plan',at:'2026-12-26 08:00:00',start:'',cores:2,memo:'내일'});D.livew=L;lvDiaryOpen()});
  await pg.waitForTimeout(150);check((await pg.textContent('#lvDiary')).includes('작업 예정'),'V474 diary plan section');
  await pg.evaluate(()=>{document.getElementById('lvDiary').classList.remove('open');D.livew=JSON.parse(window.__lv2);renderAll()});await pg.waitForTimeout(100);
  // V471 help: how to use, Esc closes
  await pg.click('#lvHelpBtn');await pg.waitForTimeout(150);check(await pg.$('#lvHelp.open'),'V471 help opens');
  check((await pg.textContent('#lvHelp')).includes('최종확인'),'V471 help text');await pg.keyboard.press('Escape');await pg.waitForTimeout(100);
  check(!(await pg.$('#lvHelp.open')),'V471 Esc closes help');check(await pg.evaluate(()=>liveW),'Esc kept live view');
  // V473 chip filter also filters the log (that place + its cores)
  await pg.click('#lvLogT');await pg.waitForTimeout(150);await pg.click('.lv-chip.on');await pg.waitForTimeout(150);
  check(await pg.evaluate(()=>liveLogOpen&&!!liveItemF),'V473 log stays open with place filter');check((await pg.textContent('#dash')).includes('M만'),'V473 log filter tag');
  await pg.click('.lv-chip.on');await pg.waitForTimeout(150);await pg.click('#lvLogT');await pg.waitForTimeout(150);
  await pg.click('#lvLogT');await pg.waitForTimeout(200);
  check(await pg.$('#dash [data-lvdel]'),'log row with delete');
  check(await pg.$('#dash #lvLogCopy'),'V466 log copy');
  if(process.env.LIVE_SHOT){await pg.screenshot({path:process.env.LIVE_SHOT})}
  await pg.keyboard.press('2');await pg.waitForTimeout(200);
  check(!(await pg.$('.lv-layer')),'후도면 has no live layer');check(await pg.evaluate(()=>!liveW),'liveW off');
  await pg.keyboard.press('3');await pg.waitForTimeout(200);check(await pg.evaluate(()=>liveW),'key 3 = live');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


class LiveBridgeTests(fm.Fixture):
    """V469: real round trip - the page talks to the real edit/scene code through a tiny local server."""
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_bridge(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        import http.server
        self.new_cable(self.nm,self.nb)
        app=self.app;page=app.work_view_text(live='T').encode('utf-8')
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def send(self,obj,ctype='application/json'):
                body=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode('utf-8')
                self.send_response(200);self.send_header('Content-Type',ctype+'; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            def do_GET(self):
                if self.path.startswith('/api/'):return self.send(dict(ok=False,error='get'))
                self.send(page,'text/html')
            def do_POST(self):
                n=int(self.headers.get('Content-Length') or 0);data=json.loads(self.rfile.read(n) or b'{}')
                name=self.path[5:]
                try:
                    if name=='edit':out=app.work_view_edit(data)
                    elif name=='scene':out=dict(ok=True,value=app.work_view_live_scene())
                    elif name=='trace':out=app.work_view_trace(data)
                    else:out=dict(ok=False,error='skip '+name)
                except Exception as error:
                    import traceback;out=dict(ok=False,error=str(error)+' '+traceback.format_exc()[-600:])
                self.send(out)
        # one thread only: the drawing (SQLite) is used by the thread that opened it, like the real app
        srv=http.server.HTTPServer(('127.0.0.1',0),H);port=srv.server_address[1];srv.timeout=0.2
        import time
        try:
            with tempfile.TemporaryDirectory() as d:
                js=Path(d)/'run.js';js.write_text(BRIDGE_JS.replace('__PORT__',str(port)).replace('__NM__',json.dumps(self.nm)),encoding='utf-8')
                proc=subprocess.Popen([node,str(js)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8')
                end=time.time()+180
                while proc.poll() is None and time.time()<end:srv.handle_request()
                if proc.poll() is None:proc.kill()
                out,err=proc.communicate()
                r=subprocess.CompletedProcess(proc.args,proc.returncode,out,err)
        finally:srv.server_close()
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        a=self.after()
        try:
            st=W.live_work_state(a);self.assertEqual(st['items']['node:'+self.nm]['st'],'done')
            self.assertIn('big',W.work_view_after_confirmed(a))
        finally:a.close()
        print('PASS bridge: start work, check, confirm, memo, end work, delete log - real saves')


BRIDGE_JS=r"""
const {chromium}=require('playwright');const NM=__NM__;
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.goto('http://127.0.0.1:__PORT__/');await pg.waitForTimeout(500);
  await pg.click('#views button[data-v="live"]');await pg.waitForTimeout(300);
  const txt=async s=>(await pg.textContent(s))||'';
  check((await txt('#dash')).includes('미작업'),'live dash');
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  // V472 작업 예정 first: shown, but cores stay 미작업; then 예정 모두 작업 시작
  await pg.click('#lvSide [data-lvs="plan"]');await pg.waitForTimeout(700);
  check(await pg.$('.lv-chip.plan'),'V472 plan chip');check(await pg.evaluate(()=>D.livew.counts.wait===3),'V472 plan keeps cores waiting');
  check(await pg.$('.lv-layer .lv-plan'),'V472 plan ring on map');check((await txt('.lv-chip.plan')).includes('3'),'V472 plan chip core count');
  await pg.click('.lv-chip.plan');await pg.waitForTimeout(200);check(await pg.evaluate(()=>liveSel==='wait'),'V474 plan chip opens 미작업');check((await pg.$$('#dash [data-lr]')).length===3,'V474 plan chip lists the cores passing it');
  await pg.click('.lv-chip.plan');await pg.evaluate(()=>{liveSel=null;renderDash()});await pg.waitForTimeout(150);
  await pg.click('#lvPlanGo');await pg.waitForTimeout(700);
  check(await pg.$('.lv-chip.on'),'item chip after real save: '+(await pg.evaluate(()=>document.getElementById('toast').textContent+' / '+JSON.stringify((D.livew||{}).items))));
  check((await pg.$$('#dash [data-lr]')).length===3,'3 rows doing');
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  // V489 목록 순서: 코어번호순(기본) / 기준 케이블 번호순 (케이블 창 단추) / 상태순
  const ids=async()=>await pg.$$eval('#dash [data-lr] .t',b=>b.map(x=>x.textContent));
  check(JSON.stringify(await ids())==='["BIG","SMALL","S2"]','V489 default core-number order '+JSON.stringify(await ids()));
  const xs=await pg.evaluate(()=>Object.keys(C).find(k=>cableName(C[k]).includes('XS')));check(xs,'XS cable');
  await pg.evaluate(c=>select('cable',c),xs);await pg.waitForTimeout(200);await pg.click('#lvSide [data-lvord]');await pg.waitForTimeout(300);
  check(JSON.stringify(await ids())==='["SMALL","S2","BIG"]','V489 base XS order '+JSON.stringify(await ids()));
  check(await pg.$('#dash .lv-odiv'),'V489 divider for cores not on the base cable');check((await pg.$$('#dash .lv-bno')).length===2,'V489 base number tags');
  check(await pg.evaluate(()=>localStorage.getItem('workview.liveOrder'))===xs,'V489 order saved');
  await pg.selectOption('#lvOrd','');await pg.waitForTimeout(200);check(JSON.stringify(await ids())==='["BIG","SMALL","S2"]','V489 back to core-number order');
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  // check BIG via side list toggle
  await pg.click('#lvSide [data-lvsw="BIG"]');await pg.waitForTimeout(700);
  check(await pg.evaluate(()=>((D.livew.rows||[]).find(r=>r.id==='BIG')||{}).st==='worked'),'BIG worked');
  // open 작업완료 tile and confirm all
  await pg.click('#dash [data-lv="worked"]');await pg.waitForTimeout(200);
  check(await pg.$('#lvConfAll'),'confirm-all button in the worked tile');
  // V470: the place window confirms its own worked cores (real save)
  check(await pg.$('#lvSide [data-lvconfhere]'),'V470 confirm-here button');
  await pg.click('#lvSide [data-lvconfhere]');await pg.waitForTimeout(800);
  check(await pg.evaluate(()=>((D.livew.rows||[]).find(r=>r.id==='BIG')||{}).st==='done'),'BIG done');
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  await pg.fill('#lvMemo','맨홀 3번');await pg.click('#lvMemoGo');await pg.waitForTimeout(700);
  check(await pg.evaluate(()=>((D.livew.items||[])[0]||{}).memo==='맨홀 3번'),'memo saved');
  // end work (dialog accepted -> all remaining checked then done)
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  await pg.click('#lvSide [data-lvs="done"]');await pg.waitForTimeout(1200);
  check(await pg.evaluate(()=>((D.livew.items||[])[0]||{}).st==='done'),'item done: '+(await pg.evaluate(()=>document.getElementById('toast').textContent+' / '+JSON.stringify(D.livew.items))));
  check(await pg.evaluate(()=>(D.livew.rows||[]).filter(r=>r.work).length===3),'all checked on end');
  // log: delete newest (end) -> item back to on
  await pg.click('#lvLogT');await pg.waitForTimeout(200);
  const n0=await pg.evaluate(()=>(D.livew.log||[]).length);check(n0>=5,'log entries '+n0);
  await pg.click('#dash [data-lvdel]');await pg.waitForTimeout(800);
  check(await pg.evaluate(()=>((D.livew.items||[])[0]||{}).st==='on'),'deleting the end log reverts to on');
  // V469 작업 일지
  await pg.click('#lvLogT');await pg.waitForTimeout(150);await pg.click('#lvDiaryBtn');await pg.waitForTimeout(200);
  const dtx=await txt('#lvDiary');check(dtx.includes('작업한 곳')&&dtx.includes('맨홀 3번')&&dtx.includes('BIG'),'diary content: '+dtx.slice(0,300));
  if(process.env.DIARY_SHOT)await pg.screenshot({path:process.env.DIARY_SHOT});
  await pg.click('#lvdClose');await pg.waitForTimeout(100);
  // end again for the final state
  await pg.evaluate(n=>select('node',n),NM);await pg.waitForTimeout(200);
  await pg.click('#lvSide [data-lvs="done"]');await pg.waitForTimeout(900);
  if(process.env.LIVE_SHOT){await pg.click('#dash [data-lv="done"]');await pg.waitForTimeout(200);await pg.click('#dash [data-lr="0"]');await pg.waitForTimeout(300);await pg.screenshot({path:process.env.LIVE_SHOT})}
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
