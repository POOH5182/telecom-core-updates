"""V373 (user 2026-12-22): 후도면 최종확인 다듬기.
1. V547 (user): 「맞는 것 모두 확정」 단추 없음 (하나씩 최종확인).
2. 미완료 묶음 (다시 확인 · 아직 안 옮김 · 끊김 · 목적지 다름) + 묶음마다 「자동 배치로 고치기」 (redo_ids).
3. 확정 잠금: 최종확인 때 경로를 저장, 자동 배치 다시 하기는 확정 코어를 안 옮김,
   다른 수정으로 경로가 바뀌면 「다시 확인」 + 이유 (빠진 칸·새 칸) + 화면 알림.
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
import check_after_final_confirm as AF
put,splice=AF.put,AF.splice

W=code['App'].__init__.__globals__['workflow']


class AfterLockBundleTests(unittest.TestCase):
    setUp=AF.AfterFinalConfirmTests.setUp
    tearDown=AF.AfterFinalConfirmTests.tearDown
    status=AF.AfterFinalConfirmTests.status
    by=AF.AfterFinalConfirmTests.by

    def test_confirm_all_with_paths(self):
        st=self.status();ready=[r for r in st['rows'] if r['ready']]
        self.assertEqual(sorted(r['id'] for r in ready),['X1','X2'])
        self.assertTrue(all(r['apath'] for r in ready),ready)
        msg=W.work_view_after_confirm_set(self.after,[r['id'] for r in ready],True,{r['key']:r['apath'] for r in ready})
        self.assertIn('2',msg)
        conf=W.work_view_after_confirmed(self.after)
        self.assertEqual(sorted(conf),['x1','x2']);self.assertEqual(conf['x1']['path'],self.by(st)['X1']['apath'])
        st=self.status();self.assertEqual((st['done'],st['ready'],st['again']),(2,0,0))
        print('PASS confirm-all stores each path and moves both ready cores to done')

    def test_path_change_unlocks_with_reason(self):
        st=self.status();r1=self.by(st)['X1']
        W.work_view_after_confirm_set(self.after,['X1'],True,{'x1':r1['apath']})
        f=self.after;nw=self.nw
        # the user moves X1 to number 7 of the new cable (same ends -> still ready, but the path changed)
        f.conn.execute('DELETE FROM splices WHERE (cable1_id=? AND core1_index=1) OR (cable2_id=? AND core2_index=1)',(nw,nw))
        put(f,nw,1,'','');put(f,nw,7,'X1','d1');splice(f,self.a,(self.k,1),(nw,7));splice(f,self.bn,(nw,7),(self.t,1))
        st=self.status();r=self.by(st)['X1']
        self.assertEqual(r['state'],'undone');self.assertTrue(r['again']);self.assertTrue(r['ready'])
        why=' '.join(r['again_why']);self.assertIn('확정 뒤 경로가 바뀌었어요',why);self.assertIn('1번',why);self.assertIn('7번',why)
        self.assertEqual(st['again'],1)
        # pressing 다시 최종확인 stores the new path -> done again
        W.work_view_after_confirm_set(self.after,['X1'],True,{'x1':r['apath']})
        st=self.status();self.assertEqual(self.by(st)['X1']['state'],'done');self.assertEqual(st['again'],0)
        # a break after confirmation -> 다시 확인 with the break reason
        f.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?) AND (core1_index=7 OR core2_index=7)',(self.bn,nw,nw))
        st=self.status();r=self.by(st)['X1']
        self.assertTrue(r['again']);self.assertFalse(r['ready']);self.assertIn('전도면과 달라졌어요',' '.join(r['again_why']))
        print('PASS a confirmed core whose path changes goes back to re-check with the reason')

    def test_old_confirmation_without_path_still_works(self):
        W.work_view_after_confirm_set(self.after,['X1'],True)
        st=self.status();self.assertEqual(self.by(st)['X1']['state'],'done')
        print('PASS confirmations saved before V373 (no path) still count')

    def test_auto_lock_and_group_redo(self):
        b=self.before;b.conn.execute("UPDATE cores SET signal='on' WHERE core_index<=5");b.conn.commit()
        with self.after.action(W.AUTO_NEW_LABEL):W.auto_new_apply(b,self.after)
        st=W.auto_new_state(self.after);recs={W._auto_key(r.get('id')):k for k,r in st['records'].items()}
        self.assertIn('x4',recs,st['records'].keys())
        # 다시 배치 (redo) would take X4 back and place it again; once 최종확인 it is kept (locked)
        W.auto_new_setting(self.after,'run')
        plan,_=W.auto_new_plan(b,self.after);self.assertIn(recs['x4'],plan['remove'])
        W.work_view_after_confirm_set(self.after,['X4'],True)
        self.assertIn('x4',W.auto_after_locked(self.after))
        plan,_=W.auto_new_plan(b,self.after);self.assertIn(recs['x4'],plan['keep']);self.assertIn('x4',plan['locked'])
        with self.after.action(W.AUTO_NEW_LABEL):W.auto_new_apply(b,self.after)
        # 「자동 배치로 고치기」 for a group: only those cores are placed again (even locked / user-cleared ones)
        W.auto_new_setting(self.after,'redo_ids','',['X4'])
        st=W.auto_new_state(self.after);self.assertEqual(st['redo_ids'],['x4'])
        plan,_=W.auto_new_plan(b,self.after);self.assertIn(recs['x4'],plan['remove']);self.assertTrue(plan['changed'])
        with self.after.action(W.AUTO_NEW_LABEL):W.auto_new_apply(b,self.after)
        st=W.auto_new_state(self.after);self.assertEqual(st['redo_ids'],[])
        self.assertIn('x4',{W._auto_key(r.get('id')) for r in st['records'].values()})
        with self.assertRaises(ValueError):W.auto_new_setting(self.after,'redo_ids','',[])
        print('PASS auto placement keeps confirmed cores; group fix re-places only the picked cores')

    def test_app_and_page_parts(self):
        src=(Path(__file__).resolve().parents[1]/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("'via','redo_ids'):raise",src);self.assertIn('work_view_after_confirm_set(store,keys,on,paths)',src)
        page=FakeApp(self.before,'before',self.folder).work_view_text(live='T')
        for mark in ('function afGroupBar','function afFixGroup','function afUnlockBox',"what:'redo_ids'",'data-affix=','function afDoneKeys'):
            self.assertIn(mark,page,mark)
        print('PASS app routes and page parts for confirm-all, groups and unlock notice')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        b=self.before
        b.conn.execute("UPDATE cores SET signal='on' WHERE core_index<=5");b.conn.execute("UPDATE cores SET signal='off' WHERE core_index=6");b.conn.commit()
        W.work_view_confirm_set(b,['X1','X2','X3','X4','X5','X6'],True);b.conn.commit()
        app=FakeApp(b,'before',self.folder)
        scene=app.work_view_scene();g=scene['afterst']
        self.assertGreaterEqual(g['ready'],2)
        ready=[r for r in g['rows'] if r['ready']]
        # answer 1 (after confirm-all): ready cores done; answer 2: one of them moved -> 다시 확인
        s1=json.loads(json.dumps(scene,ensure_ascii=False))
        for r in s1['afterst']['rows']:
            if r['ready']:r['state']='done';r['conf']='t'
        s1['afterst']['done']=len(ready);s1['afterst']['ready']=0
        s2=json.loads(json.dumps(s1,ensure_ascii=False));r0=[r for r in s2['afterst']['rows'] if r['state']=='done'][0]
        r0.update(state='undone',again=True,ready=False,reasons=['brk'],again_why=['TESTWHY 확정 뒤 경로가 바뀌었어요']);s2['afterst']['again']=1;s2['afterst']['done']-=1
        page=app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'a1.json').write_text(json.dumps({'ok':True,'scene':s1,'result':'ok','where':'후도면'},ensure_ascii=False),encoding='utf-8')
            (d/'a2.json').write_text(json.dumps({'ok':True,'scene':s2,'result':'ok','where':'후도면'},ensure_ascii=False),encoding='utf-8')
            (d/'meta.json').write_text(json.dumps({'ready':len(ready),'moved':r0['id']}),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('AFTER_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['AFTER_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: confirm-all, group fix button and unlock notice')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const a1=fs.readFileSync(path.join(dir,'a1.json'),'utf8'),a2=fs.readFileSync(path.join(dir,'a2.json'),'utf8');const meta=JSON.parse(fs.readFileSync(path.join(dir,'meta.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='edit'){const e=JSON.parse(req.postData()||'{}');edits.push(e);body=e.op==='after_confirm'?a1:a2}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('after')});
  check(!(await pg.$('#afAllTop')),'V547: no confirm-all button in the summary '+errors.join('|'));
  await pg.click('#dash [data-kpi="a:undone"]');
  check(!(await pg.$('#afAll')),'V547: no confirm-all button in the undone list');
  check(await pg.evaluate(()=>typeof afConfirmAll==='undefined'),'V547: confirm-all function gone');
  const groups=await pg.$$eval('#dash [data-affix]',e=>e.map(x=>x.dataset.affix));check(groups.length>=1,'group fix buttons: '+JSON.stringify(groups));
  await pg.screenshot({path:path.join(dir,'shot-groups.png')});
  // confirm the matching cores one by one is the UI path now; send the same save directly so the lock flow below has confirmed cores
  await pg.evaluate(async()=>{const rows=((D.afterst||{}).rows||[]).filter(r=>r.ready&&r.state!=='done');const paths={};rows.forEach(r=>paths[r.key]=r.apath||[]);
    const res=await api('edit',{op:'after_confirm',view:'after',keys:rows.map(r=>r.id),on:true,paths});applyScene(res.scene);kpiPick=null;renderAll()});
  const done=await pg.$eval('#dash [data-kpi="a:done"]',e=>e.textContent);check(done.includes(String(meta.ready)),'done count: '+done);
  // group fix -> redo_ids edit; the answer unlocks one confirmed core -> notice
  if(!(await pg.$('[data-affix]')))await pg.click('#dash [data-kpi="a:undone"]');
  const gb=await pg.$('#dash [data-affix]');check(gb,'group button still there');
  await gb.click();await pg.waitForTimeout(400);
  const e2=edits[edits.length-1];check(e2.op==='auto_new'&&e2.what==='redo_ids'&&Array.isArray(e2.ids)&&e2.ids.length>0,'redo edit: '+JSON.stringify(e2));
  const msg=await pg.$eval('.af-fixmsg',e=>e.textContent).catch(()=>'');check(msg.includes('다시 점검'),'re-check message: '+msg);
  const un=await pg.$eval('.af-unlock',e=>e.textContent).catch(()=>'');check(un.includes(meta.moved)&&un.includes('TESTWHY'),'unlock notice: '+un);
  await pg.screenshot({path:path.join(dir,'shot-unlock.png')});
  await pg.click('#dash [data-afshow="again"]');const rows=await pg.$$('#dash [data-kl]');check(rows.length===1,'again filter rows: '+rows.length);
  await rows[0].click();const act=await pg.$eval('#klAct',e=>e.textContent);check(act.includes('TESTWHY'),'again reason in detail: '+act);
  await pg.click('#afUnClose');check(!(await pg.$('.af-unlock')),'notice cleared');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
