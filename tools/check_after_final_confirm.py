"""V354: 후도면 현황 새로 만들기 (user 2026-12-18). V362: 대상 = 전도면 작업코어 전부,
전도면 신호없음 코어는 「신호없음/해지」 칸 (전도면 케이블·번호·내역만).

(V354) 대상 = 전도면 완료(최종확인) 코어 중 신호없음 제외. 칸 = 완료 · 미완료 · 불일치정리.
미완료에서 연결이 전도면과 같으면 (코어내역 상관없이) 확인 대기 -> 최종확인 -> 완료.
불일치정리는 경로 코어ID·내역이 다르면 나오고 「정리완료」를 눌러야 빠짐.
Prints stay ASCII (Windows console)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['App'].__init__.__globals__['workflow']


def put(store,cable,n,cid,det=''):
    store.conn.execute('UPDATE cores SET core_id=?,detail=? WHERE cable_id=? AND core_index=?',(cid,det,cable,n))


def splice(store,node,a,b):
    x,y=sorted([a,b]);store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(node,*x,*y))


class AfterFinalConfirmTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        m=b.add_node('MDF',0,0);self.a=a=b.add_node('A',400,0);self.bn=bn=b.add_node('B',800,0);e=b.add_node('E',1200,0)
        self.k=b.add_cable(m,a,'K','12C','기설');self.r=b.add_cable(a,bn,'R','12C','철거');self.t=b.add_cable(bn,e,'T','12C','기설')
        for n in range(1,7):
            put(b,self.k,n,f'X{n}',f'd{n}');put(b,self.r,n,f'X{n}',f'd{n}');put(b,self.t,n,f'X{n}',f'd{n}')
            splice(b,a,(self.k,n),(self.r,n));splice(b,bn,(self.r,n),(self.t,n))
        b.conn.commit();b.close()
        shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        self.before=code['Store'](self.folder/'before.sqlite3');self.after=f=code['Store'](self.folder/'after.sqlite3')
        f.conn.execute("DELETE FROM splices WHERE cable1_id=? OR cable2_id=?",(self.r,self.r))
        self.nw=nw=f.add_cable(a,bn,'N','12C','신설')
        put(f,nw,1,'X1','d1');splice(f,a,(self.k,1),(nw,1));splice(f,bn,(nw,1),(self.t,1))      # same connection
        put(f,nw,2,'Y2','other');splice(f,a,(self.k,2),(nw,2));splice(f,bn,(nw,2),(self.t,2))  # same connection, 내역 다름
        put(f,nw,3,'X3','d3');splice(f,a,(self.k,3),(nw,3))                                     # 끊김 at B
        put(f,nw,5,'X5','d5');splice(f,a,(self.k,5),(nw,5));splice(f,bn,(nw,5),(self.t,6))      # wrong number at the far end
        f.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
        f.conn.commit()
        rows=[dict(id=f'X{n}',bstate='done',bsig='ready',cable=self.r,n=n,detail=f'd{n}') for n in (1,2,3,4,5)]
        rows.append(dict(id='X6',bstate='off',bsig='off',cable=self.r,n=6,bconf='t'))  # 신호없음 -> 신호없음/해지 칸
        rows.append(dict(id='X9',bstate='undone',bsig='ready',cable=self.r,n=9))   # V362: 전도면 미완료도 셈
        rows.append(dict(id='X8',bstate='',bsig='',cable=self.k,n=8))              # 작업코어 아님 -> 안 셈
        self.during=dict(rows=rows)

    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def status(self):return W.work_view_after_status(self.before,self.after,self.during)

    def by(self,st):return {r['id']:r for r in st['rows']}

    def test_scope_and_ready(self):
        st=self.status();r=self.by(st)
        self.assertEqual(st['total'],6,st['total']);self.assertEqual(sorted(r),['X1','X2','X3','X4','X5','X9'])
        self.assertTrue(r['X1']['bdone']);self.assertFalse(r['X9']['bdone']);self.assertEqual(r['X9']['reasons'],['wait'])
        self.assertEqual((st['off'],st['all']),(1,7));o=st['offrows'][0]
        self.assertEqual(o['id'],'X6');self.assertTrue(o['conf'])
        self.assertEqual(sorted((x[1],x[3],x[4]) for x in o['bslots']),[(6,'X6','d6')]*3,o['bslots'])
        self.assertTrue(r['X1']['ready']);self.assertTrue(r['X2']['ready'],r['X2'])
        self.assertEqual(r['X3']['reasons'],['brk'],r['X3']);self.assertEqual(r['X4']['reasons'],['wait'],r['X4'])
        self.assertFalse(r['X5']['ready'],r['X5'])
        self.assertEqual((st['done'],st['ready'],st['undone']),(0,2,6))
        self.assertEqual(st['rows'][0]['id'] in ('X1','X2'),True)
        print('PASS scope = all before work cores, off cores in own tile; ready = same connection regardless of details')

    def test_mismatch_stays_until_done(self):
        st=self.status();mm={x['id']:x for x in st['mmrows']}
        self.assertEqual(sorted(mm),['X2','X5'],mm)  # X5 goes to X6's number: IDs differ too;self.assertTrue(self.by(st)['X2']['mm'])
        # 최종확인 -> 완료, but still in 불일치정리
        W.work_view_after_confirm_set(self.after,['X2'],True)
        st=self.status();self.assertEqual(self.by(st)['X2']['state'],'done');self.assertEqual([x['id'] for x in st['mmrows']],['X2','X5'])
        # align values: still listed (touched) until 정리완료
        W.work_view_path_align(self.after,(self.nw,2),'X2','d2');W.work_view_after_mm_touch(self.after,self.after.component((self.nw,2)))
        st=self.status();g=[x for x in st['mmrows'] if x['id']=='X2'];self.assertTrue(g and g[0]['same'],st['mmrows'])
        W.work_view_after_mm_set(self.after,'X2',True,g[0]['snap'],g[0]['slots'])
        st=self.status();self.assertEqual([x['id'] for x in st['mmrows']],['X5']);self.assertEqual(self.by(st)['X2']['state'],'done')
        print('PASS mismatch coexists with done and leaves only on mm-done button')

    def test_unconfirmed_signal_is_undone(self):
        # V393 (user): 전도면 신호가 확인 안 된 코어(한쪽 OFF·한쪽 모름 등)는 후도면에서 연결이 같아도 미완료
        for it in self.during['rows']:
            if it['id']=='X1':it['bsig']='halfoff'
            if it['id']=='X2':it['bsig']='chk'
        W.work_view_after_confirm_set(self.after,['X1','X2'],True)
        st=self.status();r=self.by(st)
        for k in ('X1','X2'):
            self.assertEqual(r[k]['state'],'undone',r[k]);self.assertFalse(r[k]['ready']);self.assertEqual(r[k]['reasons'][0],'sig',r[k])
        self.assertIn('한쪽은 OFF',r['X1']['why'][0]);self.assertIn('신호 확인 안 됨',r['X2']['why'][0])
        self.assertEqual(st['done'],0);self.assertEqual(st['undone'],st['total'])
        print('PASS unconfirmed before-signal stays undone in after status')

    def test_confirm_needs_ready(self):
        W.work_view_after_confirm_set(self.after,['X1','X3'],True)
        st=self.status();r=self.by(st)
        self.assertEqual(r['X1']['state'],'done');self.assertTrue(r['X1']['conf'])
        self.assertEqual(r['X3']['state'],'undone');self.assertTrue(r['X3']['again'])
        self.assertEqual(st['done'],1)
        W.work_view_after_confirm_set(self.after,['X1'],False)
        self.assertEqual(self.by(self.status())['X1']['state'],'undone')
        self.assertEqual(W.work_view_after_status(self.before,None,self.during)['rows'][0]['reasons'],['wait'])
        print('PASS final confirm counts only while the connection matches; undo works')

    def test_page_parts(self):
        app=FakeApp(self.before,'before',self.folder)
        page=app.work_view_text(live='T')
        for mark in ('function afterBody',"tile('a:off'",'function offActs','data-kpi="${key}"',"tile('a:done'","tile('a:undone'","tile('a:mm'","op:'after_confirm'","op:'after_mm_done'",'id="mmDone"',"if(view==='during')body+=workCoresBox();"):
            self.assertIn(mark,page,mark)
        self.assertNotIn("data-kpi=\"broken\" style",page)
        print('PASS page has the new after tiles and buttons; work-core line only in during view')

    def test_confirm_answers_with_scene(self):
        """V366: 최종확인·정리완료 answer with the new scene right away (light edits had none -> slow to show)."""
        app=FakeApp(self.before,'before',self.folder)
        src=(Path(__file__).resolve().parents[1]/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("if scene:out['scene']=self.work_view_live_scene()",src)
        self.assertIn("work_view_after_confirm_set(store,keys,on,paths),light=True,scene=True)",src)
        self.assertIn("work_view_after_mm_set(store,key,on,snap,slots),light=True,scene=True)",src)
        page=app.work_view_text(live='T')
        self.assertIn('function afLocal',page);self.assertIn('afLocal(it,on);kpiPick=null;renderAll();',page)
        print('PASS final confirm answers with the scene and the page updates at once')

    def test_js_syntax(self):
        import re,shutil as sh
        node=sh.which('node')
        if not node:print('SKIP node not installed');return
        page=FakeApp(self.before,'before',self.folder).work_view_text(live='T')
        js=self.folder/'p.js';js.write_text('\n'.join(re.findall(r'<script>(.*?)</script>',page,re.S)),encoding='utf-8')
        res=subprocess.run([node,'--check',str(js)],capture_output=True,text=True)
        self.assertEqual(res.returncode,0,res.stderr[-800:])
        print('PASS page script parses')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        b=self.before
        b.conn.execute("UPDATE cores SET signal='on' WHERE core_index<=5");b.conn.execute("UPDATE cores SET signal='off' WHERE core_index=6");b.conn.commit()
        W.work_view_confirm_set(b,['X1','X2','X3','X4','X5','X6'],True);b.conn.commit()
        app=FakeApp(b,'before',self.folder)
        scene=app.work_view_scene();g=scene['afterst']
        # the page's own auto tools may join more (same-ID joins), so only the floor is fixed here
        self.assertEqual(g['total'],5);self.assertEqual(g['off'],1);self.assertGreaterEqual(g['ready'],2);self.assertGreaterEqual(g['mm'],1)
        page=app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answer.json').write_text(json.dumps({'ok':True,'scene':scene,'result':'ok','where':'after'},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('AFTER_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['AFTER_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: after tiles, final confirm and mm-done buttons send the right edits')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const answer=fs.readFileSync(path.join(dir,'answer.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='edit'){edits.push(JSON.parse(req.postData()||'{}'));body=answer}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('after')});
  const kp=await pg.$$eval('#dash [data-kpi]',e=>e.map(x=>x.dataset.kpi));
  check(JSON.stringify(kp)===JSON.stringify(['a:done','a:undone','a:off','a:mm']),'four tiles: '+JSON.stringify(kp)+' '+errors.join('|'));
  check(!(await pg.$('#wcBox')),'no work-core line in after view');
  const und=await pg.$eval('#dash [data-kpi="a:undone"]',e=>e.textContent);check(und.includes('5')&&und.includes('확인 대기'),'undone 5 with waiting count: '+und);
  await pg.click('#dash [data-kpi="a:off"]');
  const orows=await pg.$$('#dash [data-kl]');check(orows.length===1,'one off row: '+orows.length);
  await orows[0].click();const oa=await pg.$eval('#klAct',e=>e.textContent);
  check(oa.includes('X6')&&oa.includes('6번')&&oa.includes('d6')&&oa.includes('신호없음'),'off info: '+oa);
  check(!(await pg.$('#klAct button')),'off info has no buttons');
  await pg.screenshot({path:path.join(dir,'shot-after-off.png')});
  await pg.click('#dash [data-kpi="a:undone"]');
  const rows=await pg.$$('#dash [data-kl]');check(rows.length===5,'five rows: '+rows.length);
  await rows[0].click();check(await pg.$('#afGo[data-on="1"]'),'final confirm button on a ready core');
  await pg.screenshot({path:path.join(dir,'shot-after-undone.png')});
  await pg.click('#afGo');await pg.waitForTimeout(300);
  check(edits.length===1&&edits[0].op==='after_confirm'&&edits[0].view==='after'&&edits[0].on===true,'confirm edit: '+JSON.stringify(edits));
  await pg.click('#dash [data-kpi="a:mm"]');
  const mrows=await pg.$$('#dash [data-kl]');check(mrows.length>=1,'mm rows: '+mrows.length);
  await mrows[0].click();check(await pg.$('#mmDone'),'mm-done button');
  await pg.screenshot({path:path.join(dir,'shot-after-mm.png')});
  await pg.click('#mmDone');await pg.waitForTimeout(300);
  const last=edits[edits.length-1];check(last.op==='after_mm_done'&&last.key&&last.snap,'mm-done edit: '+JSON.stringify(last).slice(0,300));
  await pg.evaluate(()=>{setView('before')});check(!(await pg.$('#wcBox')),'no work-core line in before view');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
