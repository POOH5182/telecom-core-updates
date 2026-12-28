"""V246: 「업데이트 확인」 한 번 누르면 업데이트 확인 창이 열린다.

- 창: 지금 버전, 새 버전, 바뀌는 내용, 「지금 업데이트」 / 최신이면 「최신 버전이에요」
- 「지금 업데이트」 -> api update now -> 업데이트 중 화면
- 확인 실패(주소 없음 등)도 창에 이유를 보여준다
All PASS/error lines are ASCII."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['workflow']


class UpdateDialogTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3');b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
        self.app=FakeApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)
    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_page_marks(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('function openUpdateDialog','function startUpdate',"v.id='updDlg'",'최신 버전이에요','지금 업데이트','.upd-veil>div'):
            self.assertIn(mark,html)
        self.assertNotIn('.upd-veil div{',html)

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('UPD_SHOT'):
                for name in ('upd0.png','upd1.png','upd2.png','upd3.png'):
                    if (d/name).exists():shutil.copy(d/name,os.path.join(os.environ['UPD_SHOT'],name))
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: one press opens the update window, update now starts')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:Number(process.env.UPD_SCALE||1)});const errors=[],calls=[];
  let mode='new';
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='update'){
      const base={current:244,label:'261212.07v',latest:246,latest_label:'261213.02v',error:'',notes:''};
      if(mode==='new')res={ok:true,value:Object.assign(base,{new:true,notes:'- 업데이트 확인 창이 생겼어요'}),started:b&&b.action==='now'};
      else if(mode==='nolabel')res={ok:true,value:Object.assign(base,{new:true,latest_label:''})};
      else if(mode==='same')res={ok:true,value:Object.assign(base,{latest:244,new:false})};
      else res={ok:true,value:Object.assign(base,{latest:null,new:false,error:'자동 업데이트 주소가 없어요.'})};
    }else if(name==='prefs')res={ok:true,value:{}};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  let dialogs=0;pg.on('dialog',d=>{dialogs++;d.accept()});
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{const v=document.querySelector('.upd-veil');if(v)v.remove()});
  // V556 (user 2026-12-28, 예시 다): 새 버전이 나오면 노란 줄 오른쪽에 버전 · 바뀐 내용 한 줄 · 지금 업데이트 (검은 줄 🔔 단추 없음)
  await pg.waitForSelector('#nextBar #nbUpd',{state:'visible',timeout:9000});
  check(!(await pg.$('#updBell')),'no bell on the dark bar');
  check(!(await pg.isVisible('#moreMenu')),'notice shown without opening the menu');
  let nb=await pg.innerText('#nextBar');
  check(nb.includes('다음 할 일')&&nb.includes('261213.02v')&&nb.includes('업데이트 확인 창이 생겼어요')&&nb.includes('지금 업데이트'),'yellow bar: '+nb);
  // narrow window: the change text shrinks, the button never
  for(const w of [1500,900]){await pg.setViewportSize({width:w,height:900});await pg.waitForTimeout(80);
    const g=await pg.evaluate(()=>{const b=document.getElementById('nbUpd').getBoundingClientRect(),bar=document.getElementById('nextBar').getBoundingClientRect(),t=document.querySelector('#nextBar .nb-ut');
      return {bw:b.width,inside:b.right<=bar.right+0.5&&b.left>=bar.left,sw:t.scrollWidth,cw:t.clientWidth,txt:document.getElementById('nbUpd').textContent}});
    check(g.inside&&g.bw>70&&g.txt==='지금 업데이트','button whole at '+w+': '+JSON.stringify(g));
    if(w===900)check(g.cw<g.sw||g.cw===0,'text shrinks first at 900: '+JSON.stringify(g))}
  await pg.setViewportSize({width:1500,height:900});
  await pg.screenshot({path:path.join(dir,'upd0.png'),clip:{x:0,y:0,width:1500,height:110}});
  // the 업데이트 확인 window (☰ 더보기) still shows versions + notes
  await pg.click('#moreBtn');await pg.click('#tabUpd');
  await pg.waitForSelector('#updDlg #updGo',{timeout:5000});
  let t=await pg.innerText('#updDlg');
  check(t.includes('261212.07v')&&t.includes('261213.02v')&&t.includes('새 버전이 있어요')&&t.includes('업데이트 확인 창이 생겼어요'),'new window: '+t);
  check(dialogs===0,'no browser confirm');
  // V451 (user 2026-12-25): old V number is not shown, only the YYMMDD.NNv label
  check(!/V2\d\d|\(V/.test(t),'no old V number in window: '+t);
  const tip=await pg.getAttribute('#tabUpd','title');
  check(tip.includes('261212.07v')&&tip.includes('261213.02v')&&!/V2\d\d|\(V/.test(tip),'tab title: '+tip);
  await pg.screenshot({path:path.join(dir,'upd1.png')});
  await pg.click('#updGo');
  await pg.waitForFunction("!document.getElementById('updDlg')&&document.body.innerText.includes('업데이트 중이에요')",null,{timeout:5000});
  check(calls.some(c=>c[0]==='update'&&c[1]&&c[1].action==='now'),'update now called');
  check(calls.some(c=>c[0]==='prefs'&&c[1]&&c[1].set&&c[1].set.update_notes),'notes kept for after update');
  await pg.evaluate(()=>document.querySelectorAll('.upd-veil').forEach(v=>v.remove()));
  // no label from the release text -> still no V number
  mode='nolabel';await pg.click('#moreBtn');await pg.click('#tabUpd');
  await pg.waitForSelector('#updDlg #updGo',{timeout:5000});
  t=await pg.innerText('#updDlg');check(t.includes('새 버전이 있어요')&&!/V2\d\d/.test(t),'no-label window: '+t);
  await pg.evaluate(()=>document.querySelectorAll('.upd-veil').forEach(v=>v.remove()));
  // already latest
  mode='same';await pg.click('#moreBtn');await pg.click('#tabUpd');
  await pg.waitForSelector('#updDlg #updAgain',{timeout:5000});
  t=await pg.innerText('#updDlg');check(t.includes('최신 버전이에요')&&!t.includes('지금 업데이트'),'latest window: '+t);
  await pg.screenshot({path:path.join(dir,'upd2.png')});
  check(!(await pg.$('#nbUpd')),'no yellow-bar notice when already latest');
  await pg.click('#updClose');check(!(await pg.$('#updDlg')),'closed');
  // check failed -> reason in the window
  mode='err';await pg.click('#moreBtn');await pg.click('#tabUpd');
  await pg.waitForSelector('#updDlg #updAgain',{timeout:5000});
  t=await pg.innerText('#updDlg');check(t.includes('확인하지 못했어요')&&t.includes('주소가 없어요'),'error window: '+t);
  await pg.screenshot({path:path.join(dir,'upd3.png')});
  // yellow-bar button = update now in one press
  await pg.evaluate(()=>closeUpdateDialog());mode='new';await pg.evaluate(()=>checkUpdate(true));await pg.waitForSelector('#nbUpd',{state:'visible',timeout:5000});
  const before=calls.filter(c=>c[0]==='update'&&c[1]&&c[1].action==='now').length;await pg.click('#nbUpd');
  await pg.waitForFunction("document.body.innerText.includes('업데이트 중이에요')",null,{timeout:5000});
  check(calls.filter(c=>c[0]==='update'&&c[1]&&c[1].action==='now').length===before+1,'yellow button starts the update');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
