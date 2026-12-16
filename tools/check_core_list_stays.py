"""V249: 케이블 창에서 코어 줄을 눌러도 코어 목록(표)이 그대로 보인다.
V250: 목록 위에 「선택한 코어」 줄이 붙어 있고(줄로 가기/✕), 고치기 칸의 신호 선택이
「신호 ON (있음) / 신호 OFF (없음)」처럼 이름이 보인다.
V251: 코어 표 칸 순서 = # · 색 · 신호 · 상태 · 코어ID · 코어내역 · 연결 (세 보기 모두).

Before V249 the clicked row opened the edit box and the 「코어 경로」 box above the
table; the side panel is a flex column with the table as flex:1/min-height:0, so
the table shrank to almost nothing (the list "disappeared") and its scroll
position was reset. Now the cable panel scrolls as a whole, the table keeps a
minimum height, the path box has a max height, and the table scroll position is
kept (the clicked row stays in view)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CoreListStaysTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0)
        self.k=b.add_cable(self.na,self.nb,'K','48C','기설')
        for n in range(1,49):put(b,self.k,n,'X%d'%n)
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ('class="side-h cable-h"','.side:has(>.cable-h){overflow-y:auto}','#rowTraceBox{max-height:28vh','keep=mk&&mk.dataset.cable===c.id','function selCoreBar','.selcore{position:sticky;top:0',"on:'신호 ON (있음)',off:'신호 OFF (없음)'"):
            self.assertIn(mark,page)
        print('PASS cable panel keeps the core table (min height, own scroll kept)')

    def test_browser_list_stays(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        probe=subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True)
        if probe.returncode:
            print('SKIP playwright (node) not installed');return
        answers={'X30':self.app.work_view_trace({'view':'before','id':'X30'})}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('LIST_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['LIST_SHOT'])
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core list stays visible after clicking a core row')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answers=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:760}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let res={ok:true};if(name==='trace'){const b=JSON.parse(req.postData()||'{}');res=answers[b.id]||{ok:false,error:'no answer'}}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate('rowTraceOpen=true');
  const K=__K__;await pg.evaluate(k=>{setView('before');select('cable',k)},K);
  await pg.evaluate("document.querySelector('#side .table-wrap tr[data-row=\"30\"]').scrollIntoView({block:'center'})");
  await pg.click('tr[data-row="30"]');
  await pg.waitForSelector('#rowTraceBox .tr-sum',{timeout:5000});
  await pg.waitForTimeout(200);
  const info=await pg.evaluate(()=>{const side=document.getElementById('side'),tw=side.querySelector('.table-wrap'),sr=side.getBoundingClientRect(),tr=tw.getBoundingClientRect();
    const row=tw.querySelector('tr[data-row="30"]').getBoundingClientRect();
    const vis=[...tw.querySelectorAll('tbody tr')].filter(t=>{const b=t.getBoundingClientRect();return b.bottom>Math.max(tr.top,sr.top)+20&&b.top<Math.min(tr.bottom,sr.bottom)}).length;
    return {h:tw.clientHeight,vis,rowTop:row.top,rowBot:row.bottom,top:Math.max(tr.top,sr.top),bot:Math.min(tr.bottom,sr.bottom),editing:!!tw.querySelector('tr.editing[data-row="30"]')}});
  check(info.h>=250,'table keeps its height: '+JSON.stringify(info));
  check(info.vis>=6,'several core rows still visible: '+JSON.stringify(info));
  check(info.editing,'clicked row marked');
  for(const v of ['before','during','after']){
    const hd=await pg.evaluate(([v,k])=>{setView(v);select('cable',k);return [...document.querySelectorAll('#side thead th')].map(t=>t.textContent.trim()).join('|')},[v,K]);
    check(hd.startsWith('#|색|신호|상태|코어ID|코어내역|연결'),'header order '+v+': '+hd);
    const cell=await pg.evaluate("[...document.querySelectorAll('#side tbody tr[data-row=\"5\"] td')].map(t=>t.textContent.trim()).join('|')");
    if(v!=='after')check(cell.includes('X5')&&cell.split('|')[4].includes('X5'),'core ID in 5th column '+v+': '+cell);
  }
  await pg.evaluate(k=>{setView('before');select('cable',k)},K);
  await pg.evaluate("document.querySelector('#side .table-wrap tr[data-row=\"30\"]').scrollIntoView({block:'center'})");
  await pg.click('tr[data-row="30"]');await pg.waitForSelector('#rowTraceBox .tr-sum',{timeout:5000});
  const bar=await pg.innerText('#selCore');check(bar.includes('30번')&&bar.includes('X30'),'selected core bar: '+bar);
  const opts=await pg.evaluate("[...document.querySelectorAll('.editbox select[data-f=\"signal\"] option')].map(o=>o.textContent).join('|')");
  check(opts.includes('신호 ON (있음)')&&opts.includes('신호 OFF (없음)'),'signal choices named: '+opts);
  /* V298 (user: 코어 누르면 코어 고치기가 위로): edit box right under the selected-core bar, above the core table, and on screen */
  const above=await pg.evaluate(()=>{const e=document.querySelector('#side>.editbox'),t=document.querySelector('#side>.table-wrap'),b=document.getElementById('selCore');
    if(!e||!t||!b)return 'missing';const r=e.getBoundingClientRect(),s=document.getElementById('side').getBoundingClientRect();
    return (b.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING)&&(e.compareDocumentPosition(t)&Node.DOCUMENT_POSITION_FOLLOWING)&&r.top<s.bottom-40&&r.bottom>s.top?'ok':'bad '+JSON.stringify([r.top,r.bottom,s.top,s.bottom])});
  check(above==='ok','edit box above the core table and visible: '+above);
  await pg.evaluate("document.getElementById('side').scrollTop=99999");await pg.waitForTimeout(100);
  const stuck=await pg.evaluate(()=>{const b=document.getElementById('selCore').getBoundingClientRect(),s=document.getElementById('side').getBoundingClientRect();return b.top>=s.top-1&&b.bottom<=s.bottom});
  check(stuck,'selected core bar stays in view while the panel scrolls');
  // bring the clicked row into the panel's view by scrolling the side panel: it must be reachable
  await pg.evaluate("document.querySelector('tr.editing').scrollIntoView({block:'nearest'})");
  const ok=await pg.evaluate(()=>{const r=document.querySelector('tr.editing').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight});
  check(ok,'clicked row reachable on screen');
  // another row click keeps the list too
  await pg.click('tr[data-row="31"]');await pg.waitForTimeout(300);
  check(await pg.evaluate("document.querySelector('#side .table-wrap').clientHeight")>=250,'second click keeps the table');
  check(await pg.evaluate("!!document.querySelector('#side .table-wrap tr.editing[data-row=\"31\"]')"),'second row marked');
  check((await pg.innerText('#selCore')).includes('31번'),'bar follows the new row');
  await pg.screenshot({path:path.join(dir,'shot.png')});
  await pg.click('#selCoreOff');check(!(await pg.$('#selCore'))&&!(await pg.$('.editbox')),'x clears the selection');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
