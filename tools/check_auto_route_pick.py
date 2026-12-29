"""V358: 경로 지정 배치 (후도면 코어 재배치).

User (2026-12-18): 기설 코어를 누르고 케이블 경로를 고르면 그 경로로 코어를
자동으로 잡아 주고, 선번이 마음에 안 들면 고친 다음 최종 확정."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_auto_fix_move as fm
from check_field_survey import wf


class RouteTests(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_route_pick(self):
        new,_=self.new_cable(self.nm,self.nb);q1,_=self.new_cable(self.nm,self.nq,'36C');q2,_=self.new_cable(self.nq,self.nb,'36C')
        self.assertTrue(self.num(new,'S2'))
        # click the 기설 core KS1 #2, pick the detour in reverse click order
        r=self.e(op='auto_route',view='during',cable=self.ks1,n=2,cables=[q2,q1])
        self.assertEqual(self.num(new,'S2'),[]);self.assertEqual(self.num(q1,'S2'),[2]);self.assertEqual(self.num(q2,'S2'),[2],'same number straight through')
        self.assertTrue(self.spliced(self.nm,(self.ks1,2),(q1,2)));self.assertTrue(self.spliced(self.nq,(q1,2),(q2,2)));self.assertTrue(self.spliced(self.nb,(q2,2),(self.ks2,2)))
        e=r['scene']['auto']['routed']['s2'];self.assertEqual(e['cables'],[q2,q1]);self.assertFalse(e['fixed']);self.assertIn(f'{self.ks1}#2',e['src'])
        self.assertEqual([tuple(p) for p in e['path']],[(q1,2),(q2,2)])
        # adjust (move) then final confirm
        self.e(op='auto_move',view='during',cable=q1,n=2,to=5,unit=False,path=True)
        self.assertEqual((self.num(q1,'S2'),self.num(q2,'S2')),([5],[5]))
        r=self.e(op='auto_new',view='during',what='fix',id='s2');self.assertTrue(r['scene']['auto']['routed']['s2']['fixed'])
        self.e(op='auto_new',view='during',what='run');self.assertEqual(self.num(q1,'S2'),[5],'confirmed stays')
        # a route that does not connect the two ends is refused
        with self.assertRaises(ValueError):self.e(op='auto_route',view='during',cable=self.ks1,n=2,cables=[q1])
        with self.assertRaises(ValueError):self.e(op='auto_route',view='during',cable=self.ks1,n=2,cables=[self.kb1])
        with self.assertRaises(ValueError):self.e(op='auto_route',view='during',cable=self.kb1,n=7,cables=[new])
        # clicking the 신설 core row works too; empty list = automatic again
        self.e(op='auto_route',view='during',cable=q1,n=5,cables=[])
        self.assertTrue(self.num(new,'S2'),'back to the automatic route');self.assertEqual(self.num(q1,'S2'),[])
        self.app.work_view_history({'view':'during'});self.assertEqual(self.num(q1,'S2'),[5],'Ctrl+Z gives the picked route back')
        print('PASS route pick: core placed along the clicked cables, adjust, confirm, refuse bad routes, back to auto, undo')

    def test_deleted_route_goes_auto(self):
        new,_=self.new_cable(self.nm,self.nb);q1,_=self.new_cable(self.nm,self.nq,'36C');q2,_=self.new_cable(self.nq,self.nb,'36C')
        self.e(op='auto_route',view='during',cable=self.ks1,n=2,cables=[q1,q2]);self.e(op='auto_new',view='during',what='fix',id='s2')
        self.assertEqual(self.num(q1,'S2'),[2])
        r=self.e(op='delete',view='during',kind='cable',id=q2)
        self.assertTrue(self.num(new,'S2'),'route cable deleted -> placed automatically again');self.assertEqual(self.num(q1,'S2'),[])
        rep=r['scene']['auto'];self.assertNotIn('s2',rep['routed']);self.assertFalse([k for k,v in rep['fixed'].items() if v=='S2'],'not confirmed any more')
        self.assertFalse([p for p in rep['problems'] if p['id']=='S2'])
        a=self.after()
        try:st=wf.auto_new_state(a)
        finally:a.close()
        self.assertNotIn('s2',st['route'])
        # a confirmed automatic placement whose cable is deleted is placed again too
        self.e(op='auto_new',view='during',what='fix',id='S2');new2,_=self.new_cable(self.nm,self.nb)
        self.e(op='delete',view='during',kind='cable',id=new)
        self.assertTrue(self.num(new2,'S2'),'goes to the remaining 신설 cable');rep=self.app.work_view_live_scene()['auto']
        self.assertFalse([k for k,v in rep['fixed'].items() if v=='S2'])
        print('PASS deleted route cable: confirmation released, core placed automatically again')

    def test_route_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function routeTool','pickRouteCable','auto_route','경로 지정해서 배치','이대로 확정'):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        new,_=self.new_cable(self.nm,self.nb);q1,_=self.new_cable(self.nm,self.nq,'36C');q2,_=self.new_cable(self.nq,self.nb,'36C')
        self.e(op='auto_route',view='during',cable=self.ks1,n=2,cables=[q1,q2])
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.ks1)).replace('__Q__',json.dumps(new)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            for name in ('shot.png','shot2.png'):
                if os.environ.get('AUTO_SHOT') and (d/name).exists():shutil.copy(d/name,os.environ['AUTO_SHOT']+'-'+name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: route tool on a basic core row, map clicks pick cables')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,Q=__Q__;
  await pg.evaluate(k=>{setView('during');select('cable',k);editN=2;renderCable(C[k])},K);
  let t=await pg.innerText('.route-tool');
  check(t.includes('지정 경로 배치')&&t.includes('이대로 확정'),'routed result on the basic core: '+t);
  await pg.screenshot({path:path.join(dir,'shot.png')});
  await pg.click('#rpStart');
  check((await pg.innerText('.route-tool')).includes('경로 지정 중'),'pick mode');
  await pg.evaluate(q=>{document.querySelector(`#world g.cable[data-id="${q}"]`).dispatchEvent(new MouseEvent('click',{bubbles:true}))},Q);
  t=await pg.innerText('.route-tool');check(t.includes('3.'),'clicked cable added (3rd): '+t);
  check(await pg.evaluate("sel.id")===K,'selection stays on the basic cable');
  check(await pg.evaluate("document.querySelectorAll('.route-pick').length")===3,'picked cables highlighted');
  await pg.screenshot({path:path.join(dir,'shot2.png')});
  await pg.click('#rpCancel');check(await pg.evaluate("corePick")===null,'cancel');
  // V379: Esc cancels the pick (user: ESC로 취소했는데 경로 지정이 계속 남아 오류)
  await pg.click('#rpStart');check(await pg.evaluate("!!corePick"),'pick mode again');
  await pg.click('body',{position:{x:5,y:5}}).catch(()=>{});await pg.evaluate("document.activeElement&&document.activeElement.blur()");
  await pg.evaluate("corePick||(editN=2,renderCable(C[sel.id||'"+K+"']),document.querySelector('#rpStart').click())");
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("corePick")===null,'Esc cancels route pick');
  check(await pg.evaluate("document.querySelectorAll('.route-pick').length")===0,'Esc removes pick highlight');
  check(!(await pg.innerText('#side')).includes('경로 지정 중'),'pick box gone after Esc');
  await pg.evaluate(q=>{document.querySelector(`#world g.cable[data-id="${q}"]`).dispatchEvent(new MouseEvent('click',{bubbles:true}))},Q);
  check(await pg.evaluate("sel.id")===Q,'after Esc a cable click selects normally');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::route pick placement check failed');raise SystemExit(1)
