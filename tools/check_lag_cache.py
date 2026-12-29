"""V395 (user: 렉이 좀 심하다 렉좀 줄여).
1. While the HTML page is the only screen, the hidden old window no longer repaints its
   whole map after every HTML edit (3~8 s on a big drawing); it repaints once if shown.
2. The 작업도면 data (scene) is kept while nothing changed: the page reload on window
   focus answers at once. Any change in the open drawing or in the other drawing files
   makes it rebuild. The other drawing's in-memory copy is reused only while its file is
   unchanged and nobody wrote to the copy.
V396: core saves in the cable panel send noscene (answer without the whole data), the row
shows the typed value, the next row opens at once and the data is fetched once in the
background (「검사 중…」 mark); typing in the next row survives that redraw.
V397: Enter does not wait for the save at all: queued saves run in order behind, the row says
「저장 중…」, a refused save puts the old value back with a red 「저장 안 됨: 이유」."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from check_field_survey import code,wf
from check_work_views import FakeApp,put

App=code['App'];Store=code['Store']


class FakeTk:
    work_view_skip_refresh=App.work_view_skip_refresh
    def __init__(self,main=True,state='withdrawn',alpha=1.0,children=()):
        self._work_view_main=main;self._state=state;self._alpha=alpha;self._children=list(children)
    def state(self):return self._state
    def attributes(self,name):return self._alpha
    def winfo_children(self):return self._children


class LagCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=Store(self.folder/'before.sqlite3');b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설')
        for n in range(1,6):put(b,self.k,n,f'X{n}')
        b.backup_to(self.folder/'after.sqlite3')
        a=Store(self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.store=b;self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.k
    def tearDown(self):
        for item in getattr(self.app,'_work_view_side_copies',{}).values():item[1].close()
        self.store.close();self.temp.cleanup()

    def builds(self):
        calls=[];real=App.work_view_scene_build
        def counted(app):calls.append(1);return real(app)
        return calls,patch.object(FakeApp,'work_view_scene_build',counted)

    def test_scene_kept_until_change(self):
        calls,p=self.builds()
        with p:
            first=self.app.work_view_live_scene();second=self.app.work_view_live_scene()
            self.assertEqual(len(calls),1,'second load without change must reuse the data')
            self.assertEqual(wf.html_view_json({k:v for k,v in first.items() if k!='created'}),wf.html_view_json({k:v for k,v in second.items() if k!='created'}))
            second['nodes']=[]  # a caller changing its copy never changes the kept data
            self.assertTrue(self.app.work_view_live_scene()['nodes'])
            put(self.store,self.k,6,'X6')  # open drawing changed
            self.app.work_view_live_scene();self.assertEqual(len(calls),2,'open drawing change rebuilds')
            other=Store(self.folder/'after.sqlite3');put(other,self.k,7,'Y7');other.close()  # other file changed
            scene=self.app.work_view_live_scene();self.assertEqual(len(calls),3,'other drawing file change rebuilds')
            self.assertIn('Y7',wf.html_view_json(scene['cores']))
            self.app.work_view_scene_forget();self.app.work_view_live_scene();self.assertEqual(len(calls),4,'forget rebuilds')
        print('PASS scene data kept while unchanged; open drawing / other file change / forget rebuild')

    def test_edit_forgets_and_answers_fresh(self):
        self.app.work_view_live_scene()
        res=self.app.work_view_edit_core({'view':'before','cable':self.k,'n':2,'id':'X2','detail':'새 내역'})
        self.assertTrue(res['ok']);self.assertIn('새 내역',wf.html_view_json(res['scene']['cores']))
        self.assertIn('새 내역',wf.html_view_json(self.app.work_view_live_scene()['cores']))
        print('PASS edit answer and the next reload carry the new data')

    def test_side_copy_reuse(self):
        b1,a1,o1=self.app.work_view_stores(keep=True);b2,a2,o2=self.app.work_view_stores(keep=True)
        self.assertIs(a1,a2);self.assertEqual(o1+o2,[])
        a2.conn.execute("UPDATE cores SET detail='x' WHERE cable_id=? AND core_index=1",(self.k,))
        b3,a3,_=self.app.work_view_stores(keep=True);self.assertIsNot(a3,a2,'a written copy is never reused')
        other=Store(self.folder/'after.sqlite3');put(other,self.k,3,'Z3');other.close()
        b4,a4,_=self.app.work_view_stores(keep=True);self.assertIsNot(a4,a3)
        self.assertEqual(a4.core(self.k,3)['core_id'],'Z3')
        b5,a5,o5=self.app.work_view_stores();self.assertIsNot(a5,a4);self.assertEqual(o5,[a5]);a5.close()
        print('PASS other drawing copy reused only while file unchanged and unwritten')

    def test_hidden_refresh_skipped(self):
        self.assertTrue(FakeTk().work_view_skip_refresh(),'withdrawn + HTML main -> skip')
        self.assertTrue(FakeTk(state='normal',alpha=0.0).work_view_skip_refresh(),'see-through -> skip')
        self.assertFalse(FakeTk(main=False).work_view_skip_refresh(),'no HTML page -> paint')
        self.assertFalse(FakeTk(state='normal',alpha=1.0).work_view_skip_refresh(),'shown -> paint')
        src=Path(sys.modules['check_field_survey'].ROOT/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        body=src.split('    def refresh(self):',1)[1][:900]
        self.assertIn('if self.work_view_skip_refresh():return',body)
        self.assertIn("if self.__dict__.get('_work_view_refresh_stale'):",src.split('    def work_view_unveil(self):',1)[1][:700])
        self.assertIn('WORK_VIEW_READ_ROUTES',src)
        print('PASS hidden old window skips repaint; painted again when shown')

    def test_noscene_answer(self):
        run=App.work_view_scene_forget_around(self.app,self.app.work_view_edit_core)
        res=run({'view':'before','cable':self.k,'n':3,'id':'X3','detail':'빠른 저장','noscene':True})
        self.assertTrue(res['ok']);self.assertNotIn('scene',res);self.assertFalse(self.app.__dict__.get('_work_view_noscene'))
        self.assertIn('빠른 저장',wf.html_view_json(self.app.work_view_live_scene()['cores']),'data fetched after has the save')
        res=run({'view':'before','cable':self.k,'n':4,'id':'X4','detail':'보통 저장'})
        self.assertIn('scene',res);self.assertIn('보통 저장',wf.html_view_json(res['scene']['cores']))
        print('PASS noscene save answers without data; next fetch has it; normal save still answers with data')

    def test_browser_quick_save(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T');scene=self.app.work_view_live_scene()
        rows=scene['cores'][self.k];row=next(r for r in rows if r['n']==1);row['b']='NEW1';row['bd']='새 내역'
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');(d/'scene.json').write_text(wf.html_view_json(scene),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d),self.k],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: Enter -> next row before the save answers, saves in order, one check after, refused save red + old value')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2],cab=process.argv[3];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8'),scene=fs.readFileSync(path.join(dir,'scene.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],bodies=[];let scenes=0,refuse=null;
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('http://local.test/**',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    if(name.startsWith('live'))return route.abort();
    if(name==='scene'){scenes++;await new Promise(r=>setTimeout(r,1200));return route.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+scene+'}'})}
    const b=req.postData()?JSON.parse(req.postData()):null;
    if(name==='core'){bodies.push(b);await new Promise(r=>setTimeout(r,500));
      if(refuse&&b.n===refuse)return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'잠긴 함체입니다'})})}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,where:'전도면',result:'저장'})})});
  await pg.goto('http://local.test/?t=T');await pg.waitForTimeout(500);
  await pg.evaluate(c=>{setView('before');sel={kind:'cable',id:c};editN=1;renderCable(C[c])},cab);await pg.waitForTimeout(200);
  const idIn='.editbox input[data-side="before"][data-f="id"]',detIn='.editbox input[data-side="before"][data-f="detail"]';
  const rowText=n=>pg.evaluate(n=>{const t=document.querySelector(`#side tr[data-row="${n}"]`);return t?t.innerText:''},n);
  await pg.fill(idIn,'NEW1');await pg.fill(detIn,'새 내역');
  let t0=Date.now();await pg.click('#edSave');await pg.waitForFunction(()=>editN===2,null,{timeout:400});
  check(Date.now()-t0<300,'next row opened before the save answered: '+(Date.now()-t0)+'ms');
  check((await rowText(1)).includes('NEW1')&&(await rowText(1)).includes('저장 중'),'row 1 shows typed id + 저장 중: '+await rowText(1));
  // second quick save while the first is still on its way -> sent after it, in order
  await pg.fill(idIn,'NEW2');await pg.press(idIn,'Enter');await pg.waitForFunction(()=>editN===3,null,{timeout:400});
  await pg.fill(idIn,'');await pg.type(idIn,'ABC');
  await pg.waitForFunction(()=>!savePending.size,null,{timeout:5000});
  check(bodies.length===2&&bodies[0].n===1&&bodies[1].n===2&&bodies.every(b=>b.noscene===true),'saves sent in order with noscene: '+JSON.stringify(bodies));
  check(!(await rowText(1)).includes('저장 중')&&(await rowText(1)).includes('NEW1'),'row 1 saved mark gone: '+await rowText(1));
  await pg.waitForFunction(()=>{const m=document.getElementById('chkBusy');return m&&m.style.display==='none'},null,{timeout:6000});
  check(scenes===1,'one background check after both saves: '+scenes);
  const typed=await pg.evaluate(s=>document.querySelector(s).value,idIn);check(typed==='ABC','typing kept through redraws: '+typed);
  check(await pg.evaluate(s=>document.activeElement===document.querySelector(s),idIn),'cursor stays in row 3');
  check(await pg.evaluate(c=>(cores[c]||[]).find(x=>x.n===1).bd,cab)==='새 내역','data from the program applied');
  // refused save: old value back, red 저장 안 됨, never shows saved
  const before3=await pg.evaluate(c=>(cores[c]||[]).find(x=>x.n===3).b||'',cab);refuse=3;
  await pg.fill(idIn,'BAD3');await pg.press(idIn,'Enter');
  check((await rowText(3)).includes('BAD3'),'row 3 shows typed value while saving');
  await pg.waitForFunction(()=>!savePending.size,null,{timeout:5000});await pg.waitForTimeout(100);
  const t3=await rowText(3);check(t3.includes('저장 안 됨')&&t3.includes('잠긴 함체')&&!t3.includes('BAD3'),'refused row: old value + 저장 안 됨 reason: '+t3);
  check(await pg.evaluate(c=>(cores[c]||[]).find(x=>x.n===3).b||'',cab)===before3,'refused row data is the old value');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():print('::error::lag cache checks failed');sys.exit(1)
