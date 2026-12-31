"""V257: 현황 카드의 작업코어 목록, 숫자 칸 누르면 코어 목록, 격자 40칸 기본 켜짐.

- 전도면: every core ID on 철거·절단 cables, 신호 ON or 「신호없음」.
- 전+후도면·후도면: 신호 ON cores show 들어감 (new path) / 아직; others 「신호없음」.
- Grid snapping is on from the start (40) and a new facility lands on the grid."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


def sig(store,cable,n,value):
    store.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


class WorkCoresTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('A',0,0);self.nm=b.add_node('M',300,0);self.nb=b.add_node('B',600,0);self.nc=b.add_node('C',900,0)
        self.k1=b.add_cable(self.na,self.nm,'K1','12C','기설');self.x=b.add_cable(self.nm,self.nb,'X','12C','절단');self.y=b.add_cable(self.nb,self.nc,'Y','12C','철거')
        put(b,self.y,1,'ON1');sig(b,self.y,1,'on');b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.nb,self.x,1,self.y,1))
        for n,cid,s in ((1,'ON1','on'),(2,'OFF2','off'),(3,'NOSIG3','')):
            put(b,self.k1,n,cid);put(b,self.x,n,cid);sig(b,self.k1,n,s);sig(b,self.x,n,s)
            b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.nm,self.k1,n,self.x,n))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
        r=self.app.work_view_edit({'op':'cable_add','view':'during','a':self.nm,'b':self.nb,'status':'신설','spec':'12C','cable_id':'NEW','lot':''})
        self.new=r['result']
        self.app.work_view_edit({'op':'cable_add','view':'during','a':self.nb,'b':self.nc,'status':'신설','spec':'12C','cable_id':'NEW2','lot':''})
    def tearDown(self):
        self.b.close();self.temp.cleanup()

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function workCoresBox','작업코어','신호없음',"workview.grid40",'const GRID=120'):self.assertIn(name,page)
        print('PASS page has the work core list and the 40 grid')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: work cores (before all, after ON placed / no signal), kpi tile list, grid on, dash resize')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  check(await pg.evaluate('gridOn&&GRID===120'),'grid on by default');
  await pg.evaluate(()=>{setView('before');renderAll()});
  let t=await pg.innerText('#wcBox');
  check(t.includes('ON1')&&t.includes('OFF2')&&t.includes('NOSIG3')&&t.includes('신호 ON 1')&&t.includes('신호없음 2'),'before list: '+t);
  await pg.click('#dash [data-kpi="s:절단"]');
  t=await pg.innerText('#dash .kpi-list');
  check(t.includes('절단')&&t.includes('ON1')&&t.includes('OFF2')&&t.includes('3개'),'kpi list: '+t);
  if(process.env.WC_SHOT)await pg.screenshot({path:process.env.WC_SHOT+'-before.png'});
  let traced=0;await pg.unroute('**/api/**');await pg.route('**/api/**',r=>{if(r.request().url().includes('/api/trace'))traced++;r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  const vb0=await pg.evaluate('JSON.stringify(vb)+view+sel.kind');
  await pg.click('#dash .kpi-list [data-kl="0"]');await pg.waitForTimeout(150);
  check(traced>=1,'kpi item traces the core path (blink)');
  check(await pg.evaluate('JSON.stringify(vb)+view+sel.kind')===vb0,'screen, view and panel stay as they were');
  check(await pg.$('#dash .kpi-list [data-kl="0"].on'),'clicked row marked');
  await pg.click('#kpiClose');check(await pg.$('#dash .kpi-list')===null,'kpi list closes');
  await pg.evaluate(()=>{setView('during');renderAll()});
  await pg.click('#dash [data-kpi="s:철거,절단"]');t=await pg.innerText('#dash .kpi-list');
  const on1=(await pg.$$eval('#dash .kpi-list .wc-it',els=>els.map(e=>e.innerText))).filter(r=>r.includes('ON1'));
  check(on1.length===1&&on1[0].includes('같은 경로 2칸'),'one row per core, same path tagged: '+t);
  check(t.includes('3개'),'3 cores not 4 slots: '+t);
  const tile=await pg.innerText('#dash [data-kpi="s:철거,절단"]');check(tile.includes('3')&&tile.includes('코어')&&tile.includes('4칸'),'tile counts cores: '+tile);
  if(process.env.WC_SHOT)await pg.screenshot({path:process.env.WC_SHOT+'-during.png'});
  await pg.click('#kpiClose');
  await pg.evaluate(()=>{setView('after');renderAll()});
  t=await pg.innerText('#wcBox');
  check(t.includes('들어감')&&t.includes('후에 들어감 1/1'),'after list: '+t);
  const rows=await pg.$$eval('#wcBox .wc-it',els=>els.map(e=>e.innerText));
  check(rows.filter(r=>r.includes('신호없음')).length===2,'no-signal rows: '+rows.join(' | '));
  if(process.env.WC_SHOT)await pg.screenshot({path:process.env.WC_SHOT+'-after.png'});
  const t0=traced;await pg.click('#wcBox .wc-it[data-wc="0"]');await pg.waitForTimeout(150);
  check(traced>t0&&await pg.evaluate('view')==='after','work core click blinks without changing the view');
  // V264: drag the right edge of the 현황 card to widen it; double click = default
  const w0=await pg.$eval('#dash',e=>e.getBoundingClientRect().width);
  const gb=await pg.$eval('#dashGrip',e=>{const r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}});
  await pg.mouse.move(gb.x,gb.y);await pg.mouse.down();await pg.mouse.move(gb.x+120,gb.y,{steps:5});await pg.mouse.up();
  const w1=await pg.$eval('#dash',e=>e.getBoundingClientRect().width);
  check(w1>w0+100,'dash widened by dragging: '+w0+' -> '+w1);
  await pg.evaluate(()=>{renderAll()});
  check(Math.abs(await pg.$eval('#dash',e=>e.getBoundingClientRect().width)-w1)<2,'width kept after redraw');
  await pg.dblclick('#dashGrip');
  check(Math.abs(await pg.$eval('#dash',e=>e.getBoundingClientRect().width)-w0)<2,'double click restores width');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::work cores check failed');raise SystemExit(1)
