"""V432 코어내역 표 모양 (user 2026-12-24).

- 코어 줄 누르면: 칸마다 굵은 보라 테두리 대신 줄 전체 연한 보라 + 왼쪽 보라 띠
- 코어ID 칸과 코어내역 칸 따로
- 케이블 칸 제목 = 방향 함체 짧은 이름 + 규격 (전체 이름·케이블ID는 마우스 대면), 짧은 이름 같으면 ①② 붙임
- 엑셀 복사는 전체 정보 그대로"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow']
LONG1='임시 T_가상A21-2-1_9000X212(1:4RN)'
LONG2='임시 9000X112'


class CmpApp(FakeApp):
    work_view_node_compare=code['App'].work_view_node_compare


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node(LONG1,0,0);self.nb=b.add_node('함체 77',300,0);self.nc=b.add_node(LONG2,300,300)
        self.k=b.add_cable(self.na,self.nb,'900000000001','12C','기설');self.r=b.add_cable(self.nb,self.nc,'900000000002','12C','기설')
        put(b,self.k,5,'90000001');put(b,self.r,1,'90000001')
        W.work_view_raw_link(b,self.nb,(self.k,5),(self.r,1))
        b.conn.execute("UPDATE cores SET detail=? WHERE core_id='90000001'",('(OK)T_가상B6-2_9000Z071(1:8/4RN)~T_가상B6-2-8_샘플빌(1:4RN) T_가상B6-2_9000Z071',))
        b.conn.commit();b.close()
        self.app=CmpApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_copy_keeps_full_info(self):
        v=self.app.work_view_node_compare(dict(view='before',node=self.nb))['value']
        head=v['tsv'].split('\r\n')[0]
        self.assertIn('900000000001/12C',head);self.assertIn('900000000002/12C',head)
        self.assertIn('(OK)T_가상B6-2_9000Z071',v['tsv'])
        print('PASS copy keeps full cable IDs and full detail')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        page=self.app.work_view_text(live='T')
        ans=self.app.work_view_node_compare(dict(view='before',node=self.nb))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(ans,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(self.nb)),encoding='utf-8')
            import os
            args=[node,str(js),str(d)]+([os.environ['LAYOUT_SHOT']] if os.environ.get('LAYOUT_SHOT') else [])
            r=subprocess.run(args,capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: short cable headers with hover, ID and detail columns, calm selected row')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:process.argv[3]?2:1});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const name=route.request().url().split('/api/')[1].split('?')[0];
    let res={ok:true};if(name==='node_compare')res=A;
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(nb=>{localStorage.setItem('workCmpOpen','1');setView('before');select('node',nb)},__NB__);
  await pg.waitForSelector('#ncBox tbody tr[data-nct]',{timeout:5000});
  const heads=await pg.$$eval('#ncBox thead th',t=>t.map(x=>x.innerText.replace(/\s+/g,' ').trim()));
  check(heads[0]==='코어ID'&&heads[1]==='코어내역','separate ID and detail columns: '+heads);
  const cab=await pg.$$eval('#ncBox th.nc-cab',t=>t.map(x=>[x.innerText.replace(/\s+/g,' ').trim(),x.title]));
  check(cab.length===2,'two cable columns');
  check(cab[0][0].length<=16&&cab[0][0].startsWith('9000X212'),'short header 1: '+cab[0][0]);
  check(cab[0][1].includes('T_가상A21-2-1_9000X212(1:4RN)')&&cab[0][1].includes('900000000001'),'hover has full name and ID: '+cab[0][1]);
  check(cab[1][0].startsWith('9000X112'),'short header 2: '+cab[1][0]);
  check(!heads.includes('신호'),'no empty signal column');
  const ids=await pg.$$eval('#ncBox td.nc-id',t=>t.map(x=>x.innerText));check(ids.includes('90000001'),'id cell');
  check((await pg.$eval('#ncBox td.nc-det',e=>e.innerText)).startsWith('(OK)T_'),'detail cell');
  const w=await pg.$eval('#ncBox td.nc-det',e=>e.getBoundingClientRect().width),nw=await pg.$eval('#ncBox td.no',e=>e.getBoundingClientRect().width);
  check(w>nw*2,'detail wider than number columns '+w+' / '+nw);
  await pg.click('#ncBox tbody tr[data-nct]');
  const st=await pg.$eval('#ncBox tr.nc-on td.no',e=>{const c=getComputedStyle(e);return [c.backgroundColor,c.outlineStyle]});
  check(st[0]==='rgb(243, 238, 254)'&&st[1]==='none','calm selected row: '+st);
  check((await pg.$eval('#ncBox tr.nc-on td:first-child',e=>getComputedStyle(e).borderLeftColor))==='rgb(124, 58, 237)','left accent');
  check(JSON.stringify(await pg.evaluate(()=>cmpShortNames([{dir:'임시 A_X1(1:4)'},{dir:'B_X1'}])))===JSON.stringify(['X1 ①','X1 ②']),'same short names get numbers');
  if(process.argv[3])await (await pg.$('#side')).screenshot({path:process.argv[3]});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
