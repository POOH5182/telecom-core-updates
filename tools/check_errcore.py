"""V283: 에러코어 (core signal errcore) + 확인 필요 목록 바로 처리.
- 에러코어 = 미완료·확인 필요에서 빠짐, 완료도 아님 (전+후도면 현황 에러코어 칸, OFF로 바꿔야 마무리)
- 자동 배치·복사에서 OFF처럼 그대로 둠
Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import wf
from check_during_status import cable,core,node
import check_work_cores as _wc


class ErrCore(unittest.TestCase):
    def test_during_status(self):
        cables=[cable('CUT','절단'),cable('NEW','신설','A','C',False)]
        cores={'CUT':[core(1,'K-1','K-1','on'),core(2,'K-2','K-2','errcore'),core(3,'K-3','K-3','off'),core(4,'K-4','K-4','on'),core(5,'K-5','K-5','errcore',xb='x')],
               'NEW':[core(1,'','K-1',s='신설',da=True)]}
        st=wf.work_view_during_status([node('A'),node('B'),node('C')],cables,cores)
        r={x['id']:x for x in st['rows']}
        self.assertEqual(r['K-2']['state'],'hold');self.assertEqual(r['K-2']['reasons'],[])
        self.assertEqual(r['K-5']['state'],'hold')
        self.assertEqual((st['total'],st['done'],st['undone'],st['hold'],st['off']),(4,1,1,2,1))
        self.assertFalse(st['finished'])
        self.assertEqual(sum(st['by_reason'].values()),1)

    def test_finished_only_without_errcore(self):
        cables=[cable('CUT','절단'),cable('NEW','신설','A','C',False)]
        cores={'CUT':[core(1,'K-1','K-1','on'),core(2,'K-2','K-2','off')],'NEW':[core(1,'','K-1',s='신설',da=True)]}
        st=wf.work_view_during_status([node('A'),node('B')],cables,cores)
        self.assertTrue(st['finished']);self.assertEqual(st['err'],0)

    def test_hold_and_exception(self):
        cables=[cable('CUT','절단'),cable('NEW','신설','A','C',False)]
        cores={'CUT':[core(1,'H-1','H-1','errcore'),core(2,'E-2','E-2','exception'),core(3,'U-3','U-3','on'),core(4,'C-4','C-4','')]}
        st=wf.work_view_during_status([node('A'),node('B'),node('C')],cables,cores);r={x['id']:x for x in st['rows']}
        self.assertEqual([r[k]['state'] for k in ('H-1','E-2','U-3','C-4')],['hold','exc','undone','chk'])
        self.assertEqual((st['total'],st['hold'],st['exc'],st['undone'],st['chk']),(3,1,1,1,1))

    def test_hold_outside_work_cables(self):
        """V297: 보류 set on a 기설 cable (확인 필요 끊김) still shows in 현황 보류; 후도면 side too."""
        cables=[cable('CUT','절단'),cable('OLD','기설')]
        o=core(2,'X-2','X-2','');o['sa']='errcore'
        cores={'CUT':[core(1,'U-1','U-1','on')],'OLD':[core(1,'B-1','B-1','errcore',s='유지'),o,core(3,'','','errcore')]}
        st=wf.work_view_during_status([node('A'),node('B')],cables,cores);r={x['id']:x for x in st['rows']}
        self.assertEqual(r['B-1']['state'],'hold');self.assertEqual(r['X-2']['state'],'hold')
        self.assertEqual(st['hold'],3)

    def test_off_after_hold_goes_to_no_signal(self):
        """V300: 기설 cable core not fully joined: blank = 확인필요, 보류 = hold, OFF = 신호없음 (not back to 확인필요);
        a stale 후도면 보류 does not beat a 전도면 OFF."""
        cables=[cable('CUT','절단'),cable('OLD','기설')]
        def k(sig,sa=''):
            c=core(1,'B-1','B-1',sig,s='유지');c['ks']='같은 코어ID가 끊긴 채로 2조각이에요';c['sa']=sa;return c
        for sig,sa,want in (('','','chk'),('errcore','','hold'),('off','','off'),('off','errcore','off'),('on','','undone')):
            cores={'CUT':[core(1,'U-1','U-1','on')],'OLD':[k(sig,sa)]}
            st=wf.work_view_during_status([node('A'),node('B')],cables,cores)
            self.assertEqual({x['id']:x for x in st['rows']}['B-1']['state'],want,(sig,sa))

    def test_exception_note_in_status(self):
        cables=[cable('CUT','절단')]
        cores={'CUT':[core(1,'E-1','E-1','exception'),core(2,'','','exception')]}
        st=wf.work_view_during_status([node('A'),node('B')],cables,cores,{'e-1':'고객 해지 예정','#CUT#2':'빈 코어'})
        r={x['id'] or '#':x for x in st['rows']}
        self.assertEqual(r['E-1']['note'],'고객 해지 예정');self.assertEqual(r['E-1']['nkey'],'e-1')
        self.assertEqual(r['#']['note'],'빈 코어')

    def test_system_break_goes_to_check(self):
        """V285: 신호 모름 = 예외(신호확인필요), 시스템상 끊김 표시; OFF = 신호없음; ON = 후도면 연결로 완료/미완료."""
        cables=[cable('CUT','절단'),cable('NEW','신설','A','C',False)]
        c=core(1,'S-1','S-1','');c['kb']='같은 코어ID가 끊긴 채로 2조각이에요'
        cores={'CUT':[c,core(2,'S-2','S-2','off'),core(3,'S-3','S-3','on'),core(4,'S-4','S-4','on')],'NEW':[core(3,'','S-3',s='신설',da=True)]}
        st=wf.work_view_during_status([node('A'),node('B'),node('C')],cables,cores);r={x['id']:x for x in st['rows']}
        self.assertEqual(r['S-1']['state'],'chk');self.assertTrue(r['S-1']['sys'])
        self.assertEqual(r['S-2']['state'],'off');self.assertEqual(r['S-3']['state'],'done');self.assertEqual(r['S-4']['state'],'undone')
        self.assertEqual((st['chk'],st['sys'],st['undone'],st['done']),(1,1,1,1))

    def test_issues_drop_errcore(self):
        cores={'C1':[dict(n=1,sb='errcore',sa=''),dict(n=2,sb='',sa='')],'C2':[dict(n=1,sb='errcore',sa='')]}
        issues=dict(before=[dict(kind='오류',cable='C1',n=[1]),dict(kind='오류',cable='C1',n=[2]),dict(kind='중복',cable='C1',n=[1,2])],
                    after=[dict(kind='오류',cable='C1',n=[1])],broken=[dict(kind='끊김',cable='C2',n=[1])])
        wf.work_view_drop_errcore(issues,cores)
        self.assertEqual([i['n'] for i in issues['before']],[[2],[1,2]])
        self.assertEqual(len(issues['after']),1)
        self.assertEqual(issues['broken'],[])

    def test_auto_skip(self):
        self.assertIn('errcore',wf.AUTO_SKIP_SIGNALS)
        self.assertEqual(wf._auto_sig(dict(signal='errcore')),'errcore')
        self.assertTrue(wf.is_errcore('에러코어'))

    def test_page_parts(self):
        page=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for part in ("['errcore','보류']","SIG_PICK=['','on','off','mismatch','errcore','exception']","tile('d:hold'","tile('d:exc'",'function klActs','if(durBlink)duringBlink(null)','function excNote','id="excGo"','function issBox','function bindIssBox',
                     "data-ia","same_id_pick',{view:'before'",'function errAllOff','목록 닫기',"tile('d:chk'","['sysbrk','시스템상 끊김']"):
            self.assertIn(part,page)


class ErrCoreApp(_wc.WorkCoresTests):
    """Real program edits (FakeApp): 신호 에러코어 is accepted and shows in 전+후도면 현황."""
    test_page=None;test_browser=None

    def during(self):
        return self.app.work_view_live_scene()['during']

    def test_signal_and_status(self):
        r=self.app.work_view_edit({'op':'core_signal','view':'before','cable':self.x,'n':3,'signal':'errcore','confirm':True})
        self.assertTrue(r.get('scene') is not None or r.get('ok',True))
        row=self.b.core(self.x,3);self.assertEqual(row['signal'],'errcore')
        d=self.during();rows={x['id']:x for x in d['rows']}
        self.assertEqual(rows['NOSIG3']['state'],'hold');self.assertEqual(d['hold'],1);self.assertFalse(d['finished'])
        self.app.work_view_edit({'op':'core_signal','view':'before','cable':self.x,'n':3,'signal':'off','confirm':True})
        d=self.during();self.assertEqual(d['hold'],0)
        self.assertEqual({x['id']:x for x in d['rows']}['NOSIG3']['state'],'off')

    def test_exc_note_saved(self):
        r=self.app.work_view_edit({'op':'exc_note','view':'before','key':'nosig3','note':'현장 확인 불가'})
        self.assertIn('scene',r)
        self.assertEqual(wf.work_view_exc_notes(self.b),{'nosig3':'현장 확인 불가'})
        self.app.work_view_edit({'op':'core_signal','view':'before','cable':self.x,'n':3,'signal':'exception','confirm':True})
        rows={x['id']:x for x in self.during()['rows']}
        self.assertEqual(rows['NOSIG3']['state'],'exc');self.assertEqual(rows['NOSIG3']['note'],'현장 확인 불가')
        self.app.work_view_edit({'op':'exc_note','view':'before','key':'nosig3','note':''})
        self.assertEqual(wf.work_view_exc_notes(self.b),{})

    def test_browser_issue_list(self):
        node_bin=shutil.which('node')
        if not node_bin or subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.app.work_view_edit({'op':'core_signal','view':'before','cable':self.x,'n':3,'signal':'errcore','confirm':True})
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__X__',json.dumps(self.x)).replace('__K__',json.dumps(self.k1)),encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',r=>{const u=r.request().url();let b={};try{b=JSON.parse(r.request().postData()||'{}')}catch(e){}
    calls.push([u.split('/api/')[1],b]);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,where:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');let c;
  const X=__X__,K=__K__;
  await pg.evaluate(()=>{setView('during');renderAll()});
  let t=await pg.innerText('#dash');
  for(const w of ['완료','미완료','신호확인필요','신호없음','보류','예외'])check(t.includes(w),'during tile '+w+': '+t);
  /* V316: 칸을 눌러도 케이블이 깜빡이지 않음 (traceSet 비어 있음) */
  await pg.evaluate(()=>{traceSet=new Set();draw()});await pg.click('#dash [data-kpi="d:done"]');await pg.waitForTimeout(100);
  check(await pg.evaluate('traceSet.size===0&&!durBlink'),'tile click must not blink cables');
  await pg.click('#dash [data-kpi="d:done"]');
  await pg.click('#dash [data-kpi="d:hold"]');t=await pg.innerText('#dash .kpi-list');
  check(t.includes('NOSIG3')&&t.includes('보류'),'hold list: '+t);
  await pg.click('#dash .kpi-list [data-kl="0"]');await pg.waitForSelector('#klAct [data-ks="on"]',{timeout:5000});
  t=await pg.textContent('#klAct');check(t.includes('신호 ON')&&t.includes('신호없음(OFF)')&&!(await pg.$('#klAct [data-ks="errcore"]')),'hold actions: '+t);
  await pg.click('#klAct [data-ks="on"]');await pg.waitForTimeout(200);
  c=calls.find(x=>x[0]==='edit'&&x[1].op==='core_signal');check(c&&c[1].signal==='on'&&c[1].view==='before'&&c[1].cable===X&&c[1].n===3,'hold->on call: '+JSON.stringify(calls));calls.length=0;
  /* V305 예외 사유: 미완료 코어를 골라 사유 적고 예외로 지정 */
  await pg.evaluate(X=>{D.during.rows.push({id:'UN9',cable:X,n:1,detail:'',reasons:['wait'],why:[],cables:[X],state:'undone',nkey:'un9'});D.during.undone=(D.during.undone||0)+1;kpiSel='d:undone';kpiPick=null;renderAll()},X);
  await pg.click('#dash .kpi-list [data-kl="0"]');await pg.waitForSelector('#excNote',{timeout:5000});
  await pg.fill('#excNote','고객 해지 예정');await pg.click('#excGo');await pg.waitForTimeout(300);
  let en=calls.find(x=>x[0]==='edit'&&x[1].op==='exc_note'),es=calls.find(x=>x[0]==='edit'&&x[1].op==='core_signal'&&x[1].signal==='exception');
  check(en&&en[1].key==='un9'&&en[1].note==='고객 해지 예정'&&es&&es[1].cable===X&&es[1].n===1,'exc note calls: '+JSON.stringify(calls));calls.length=0;
  await pg.evaluate(X=>{const it=D.during.rows.find(r=>r.id==='UN9');it.state='exc';it.reasons=[];it.note='고객 해지 예정';kpiSel='d:exc';kpiPick=null;renderAll()},X);
  t=await pg.innerText('#dash .kpi-list');check(t.includes('사유: 고객 해지 예정'),'exc list shows note: '+t);
  if(process.env.EC_SHOT){await pg.evaluate(X=>{const it=D.during.rows.find(r=>r.id==='UN9');it.state='undone';it.reasons=['wait'];it.note='';kpiSel='d:undone';kpiPick=null;renderAll()},X);
    await pg.click('#dash .kpi-list [data-kl="0"]');await pg.waitForSelector('#excNote');await pg.fill('#excNote','고객 해지 예정');await pg.screenshot({path:process.env.EC_SHOT.replace('.png','-exc.png')});
    await pg.evaluate(X=>{const it=D.during.rows.find(r=>r.id==='UN9');it.state='exc';it.reasons=[];it.note='고객 해지 예정';kpiSel='d:exc';kpiPick=null;renderAll()},X);await pg.screenshot({path:process.env.EC_SHOT.replace('.png','-exclist.png')});calls.length=0}
  await pg.evaluate(()=>{setView('before');kpiSel=null;renderAll()});t=await pg.innerText('#dash');
  /* V306 (user): 전도면 = 완료 · 미완료(신호확인필요·보류 포함) · 절단절체 · 코어절체 · 신호없음 · 예외 */
  /* V314 (user): 전도면 = 완료 · 미완료 / 보류 · 예외 / 신호없음 (절단절체·코어절체 칸 없음) */
  for(const w of ['완료','미완료','보류'])check(t.includes(w),'before tile '+w+': '+t);
  /* V435 (user): 전도면 칸 순서 = 완료 · 미완료 · 신호없음/해지 · 보류 */
  const bk=await pg.$$eval('#dash .kpis [data-kpi]',a=>a.map(x=>x.dataset.kpi));check(JSON.stringify(bk)===JSON.stringify(['d:done','d:undone','d:off','d:hold']),'V435 before tile order: '+JSON.stringify(bk));
  check(t.includes('신호없음/해지'),'V435 no-signal tile name: '+t);
  check(!(await pg.$('#dash [data-kpi="d:exc"]')),'V354: no exception tile in before view');
  check(!(await pg.$('#dash [data-kpi="d:chk"]'))&&!(await pg.$('#dash [data-kpi="m:절단절체"]')),'before: chk inside undone, no cut tiles');
  check(!t.includes('철거 칸'),'old tiles gone');
  if(process.env.EC_SHOT)await pg.screenshot({path:process.env.EC_SHOT.replace('.png','-before.png')});
  await pg.evaluate(()=>{setView('during');renderAll()});
  await pg.evaluate(({X,K})=>{issues.before=[{kind:'중복',cable:K,n:[1,2],id:'ON1',text:'같은 코어ID가 한 케이블 2칸에 배정'},
      {kind:'오류',cable:X,n:[1],id:'ON1',text:'테스트 오류'},
      {kind:'끊김',cable:X,n:[1],id:'ON1',node:'N1',name:'M',text:'같은 코어ID 안 이어짐',same:[[X,1,'X'],[K,1,'K1']]}];kpiSel=null;renderAll()},{X,K});
  t=await pg.innerText('#dash');check(t.includes('확인 필요 3건'),'foot count: '+t);
  await pg.click('#showIss');
  t=await pg.innerText('#issBox');
  check(t.includes('1번만 남기기')&&t.includes('신호 ON')&&t.includes('신호없음(OFF)')&&(await pg.$('#issBox [data-ix="errcore"]'))&&t.includes('잇기')&&t.includes('보기'),'inline actions: '+t);
  check((await pg.innerText('#showIss')).includes('목록 닫기'),'toggle label');
  check(t.includes('코어ID')&&t.includes('코어명')&&t.includes('사유'),'three fields: '+t);
  await pg.click('#issBox [data-ia="trace"]');await pg.waitForTimeout(200);
  c=calls.find(x=>x[0]==='trace');check(c&&c[1].id==='ON1','trace call: '+JSON.stringify(calls));
  if(process.env.EC_SHOT)await pg.screenshot({path:process.env.EC_SHOT});
  await pg.click('#issBox [data-ia="sig"]');await pg.waitForTimeout(200);
  c=calls.find(x=>x[0]==='edit'&&x[1].op==='core_signal');
  check(c&&c[1].signal==='on'&&c[1].view==='before'&&c[1].cable===X&&c[1].n===1,'errcore call: '+JSON.stringify(calls));
  await pg.click('#issBox [data-ia="pick"]');await pg.waitForTimeout(200);
  c=calls.find(x=>x[0]==='edit'&&x[1].op==='same_id_pick');
  check(c&&c[1].view==='before'&&c[1].a_cable===X&&c[1].b_cable===K,'pick call: '+JSON.stringify(c));
  await pg.click('#issBox [data-ia="keep"][data-ix="2"]');await pg.waitForTimeout(200);
  c=calls.find(x=>x[0]==='core');
  check(c&&c[1].n===1&&c[1].id===''&&c[1].cable===K,'keep call: '+JSON.stringify(c));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::check_errcore failed');raise SystemExit(1)
    print('PASS check_errcore')
