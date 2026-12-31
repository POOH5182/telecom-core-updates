"""V357: 방향키로 함체·연결 상자 옮기기 + 상자를 끌 때 연결된 상자와 가로·세로 일직선 보정 (user request).

전도면: K A-B, R B-C (K 1~4 -> R 25~28). 함체 B를 고르고 → 누르면 격자 120칸만큼(V609), Shift+↓ 는 600 옮겨지고
0.4초 뒤 node_move 하나로 저장. 전체 연결 상자에서 상자를 고르고 ← 누르면 5 옮겨져 저장. K 상자를 R 상자와
거의 같은 높이로 끌어 놓으면 정확히 같은 높이로 맞춰지고(초록 안내선), Alt를 누르고 끌면 그대로."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class KeyMoveSnapTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);self.nb=nb=b.add_node('함체 B',400,0);nc=b.add_node('함체 C',800,0)
        self.k=b.add_cable(na,nb,'K','12C','기설');self.r=b.add_cable(nb,nc,'R','36C','기설')
        for i in range(1,5):put(b,self.k,i,f'X{i}');put(b,self.r,24+i,f'X{i}');b.connect(nb,(self.k,i),(self.r,24+i))
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_has_parts(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function keyMove','function boxSnap','function boxGuide','boxSnapTargets(group)','keyMove(k,e.shiftKey)','방향키'):
            self.assertIn(mark,page)
        print('PASS page has arrow-key move + box snap parts')

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        answers={}
        for v in ('before','during','after'):
            answers[json.dumps({'view':v,'cable':self.k},sort_keys=True)]=self.app.work_view_route({'view':'before','cable':self.k})
            answers[json.dumps({'all':True,'view':v},sort_keys=True)]=self.app.work_view_route({'view':'before','all':True})
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(str(self.k))).replace('__R__',json.dumps(str(self.r))).replace('__B__',json.dumps(str(self.nb))),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('KEYMOVE_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['KEYMOVE_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: arrow keys move enclosure / box and save, box drag snaps in line with its partner')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answers=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
const K=__K__,R=__R__,B=__B__;
const sortKeys=o=>JSON.stringify(Object.fromEntries(Object.keys(o).sort().map(k=>[k,o[k]]))).replace(/,/g,', ').replace(/:/g,': ');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[],prefs=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];let b={};try{b=JSON.parse(req.postData()||'{}')}catch(e){}
    let res={ok:true,where:'전도면'};if(name==='route')res=answers[sortKeys(b)]||{ok:false,error:'no answer'};
    if(name==='edit')edits.push(b);if(name==='prefs'&&b.set)prefs.push(b.set);if(name==='prefs'&&!b.set)res={ok:true,value:{}};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.waitForFunction("typeof keyMove==='function'&&N&&Object.keys(N).length>=3",null,{timeout:5000});
  await pg.evaluate(b=>{select('node',b);document.activeElement&&document.activeElement.blur()},B);
  const xy=()=>pg.evaluate(b=>[N[b].x,N[b].y],B);
  const x0=await xy();
  await pg.keyboard.press('ArrowRight');await pg.keyboard.press('ArrowRight');
  let x1=await xy();const g2=v=>Math.round(v/120)*120,xr=g2(g2(x0[0]+120)+120);/* V609: grid 120 */
  check(x1[0]===xr&&x1[0]%120===0&&x1[0]-x0[0]>=180&&x1[1]===x0[1],'two right presses = two 120 grid steps: '+JSON.stringify([x0,x1]));
  await pg.keyboard.press('Shift+ArrowDown');x1=await xy();check(x1[1]===g2(x0[1]+600),'Shift+down = +600 (120 x5): '+JSON.stringify(x1));
  check(edits.length===0,'nothing saved while keys are still moving');
  await wait(700);
  check(edits.length===1&&edits[0].op==='node_move'&&edits[0].node===B&&edits[0].x===xr&&edits[0].y===g2(x0[1]+600),'one save after rest: '+JSON.stringify(edits));
  await pg.evaluate("toggleGrid()");await pg.keyboard.press('ArrowLeft');x1=await xy();
  check(x1[0]===xr-5,'grid off: left = -5: '+JSON.stringify(x1));
  await pg.evaluate("toggleGrid()");await wait(600);
  /* V609: grid 120 puts B elsewhere than the old 40 run did; put B back where the box part below was written for (475,200) */
  await pg.evaluate(b=>{moveLocal(b,475,200,view);draw()},B);await wait(200);
  await pg.evaluate(()=>{select(null,null)});
  /* boxes */
  await pg.evaluate(()=>setView('before'));await wait(300);/* V548: 접속 보기 starts on (nothing saved) */await pg.evaluate(()=>{if(!(route&&route.all))document.getElementById('allBoxes').click()});
  await pg.waitForFunction("document.querySelectorAll('g.route-box').length>=2",null,{timeout:5000});
  await pg.evaluate("fit()");
  const kKey=await pg.evaluate(k=>[...document.querySelectorAll('g.route-box')].find(g=>g.dataset.cable===k).dataset.key,K);
  const rKey=await pg.evaluate(r=>[...document.querySelectorAll('g.route-box')].find(g=>g.dataset.cable===r).dataset.key,R);
  const cen=k=>pg.evaluate(k=>{const g=document.querySelector(`g.route-box[data-key="${CSS.escape(k)}"]`);return boxCenter(g)},k);
  const scr=k=>pg.$eval(`g.route-box[data-key="${kKey===k?kKey:rKey}"] rect.rb-main`,r=>{const b=r.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2}});
  const c0=await cen(kKey);
  await pg.evaluate(k=>pickBox(k),kKey);
  await pg.evaluate("document.activeElement&&document.activeElement.blur()");
  await pg.keyboard.press('ArrowLeft');await pg.keyboard.press('Shift+ArrowUp');
  const c1=await cen(kKey);check(Math.abs(c1[0]-(c0[0]-5))<.2&&Math.abs(c1[1]-(c0[1]-25))<.2,'box moves by keys: '+JSON.stringify([c0,c1]));
  await wait(700);
  check(prefs.some(s=>s.route_box&&s.route_box.key===kKey),'box key move saved: '+JSON.stringify(prefs));
  await pg.keyboard.press('Escape');
  /* drag K box near R box's row -> snaps onto it */
  const sR=await scr(rKey),sK=await scr(kKey);
  await pg.mouse.move(sK.x,sK.y);await pg.mouse.down();
  await pg.mouse.move(sK.x+15,sR.y+5,{steps:6});
  check(await pg.evaluate("!!document.querySelector('#boxGuide .guide-h')"),'green row guide shows while dragging');
  await pg.screenshot({path:path.join(dir,'shot-snap.png')});
  await pg.mouse.up();
  check(!(await pg.evaluate("!!document.getElementById('boxGuide')")),'guide gone after drop');
  const ck=await cen(kKey),cr=await cen(rKey);
  check(Math.abs(ck[1]-cr[1])<.6,'K box lined up with R box: '+JSON.stringify([ck,cr]));
  /* Alt drag: no snap */
  const sK2=await scr(kKey);
  await pg.keyboard.down('Alt');await pg.mouse.move(sK2.x,sK2.y);await pg.mouse.down();await pg.mouse.move(sK2.x+10,sK2.y+5,{steps:6});await pg.mouse.up();await pg.keyboard.up('Alt');
  const ck2=await cen(kKey);check(Math.abs(ck2[1]-cr[1])>1,'Alt drag does not snap: '+JSON.stringify([ck2,cr]));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main()
