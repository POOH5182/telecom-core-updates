"""V422 함체 창 버튼 자리 (user 2026-12-24) · V501: 맨 위 큰 단추 3개 (코어 접속 · 선번조사 입력 · 복사 ▾).

- 밑의 「선번조사결과입력」 버튼 삭제 -> 코어내역 상자 줄에 하나만 (#svOpen)
- 「코어 접속 (두 케이블)」 = 선번조사결과입력 바로 오른쪽 (#spOpen), 누르면 도구가 열림
- 「끝단함체로 지정」 = 제목 줄 「시설 정보 고치기」 왼쪽 (설명은 마우스 대면)
- 상자를 접어도 버튼 줄은 보임"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow']


class CmpApp(FakeApp):
    work_view_node_compare=code['App'].work_view_node_compare


class NodePanelButtonTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K-01','24C','기설');self.r=b.add_cable(self.nb,self.nc,'K-02','12C','기설')
        for n in (1,2):
            put(b,self.k,n,f'ID{n}');put(b,self.r,n,f'ID{n}')
            W.work_view_raw_link(b,self.nb,(self.k,n),(self.r,n))
        b.conn.commit();b.close()
        self.app=CmpApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_source(self):
        html=W.WORK_VIEW_TEMPLATE
        i=html.index('function renderNode(n)');body=html[i:html.index('\n}\n',i)]
        self.assertNotIn('${surveyBtn(n)}',body);self.assertNotIn('   ${termBtn(n)}',body)
        self.assertIn("${termBtn(n)}${infoBtn('node')}</div>",body)  # V458: 포트·가입자 보기 gone, gear top right
        self.assertIn('function cmpActions(n,v)',html)
        print('PASS source: lower survey button gone, terminal button in title row, action row in the box')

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
            args=[node,str(js),str(d)]+([os.environ['PANEL_SHOT']] if os.environ.get('PANEL_SHOT') else [])
            r=subprocess.run(args,capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: one survey button, splice button right of it, terminal button left of info button, folded box keeps buttons')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:process.argv[3]?2:1});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_compare')res=A;
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(nb=>{localStorage.setItem('workCmpOpen','1');setView('before');select('node',nb)},__NB__);
  await pg.waitForSelector('#ncBox tbody tr',{timeout:5000});
  check((await pg.$$('#svOpen')).length===1,'one survey button');
  check(await pg.$('.node-top #svOpen'),'survey button in the top big buttons (V501)');
  const order=await pg.$$eval('.node-top > .nt-big',b=>b.map(x=>x.id));
  check(order.join(',')==='spOpen,svOpen,ntCopy','V501 top buttons = splice · survey · copy: '+order);
  const t=await pg.$$eval('.title-row button',b=>b.map(x=>x.id));
  check(t.indexOf('termBtn')>=0&&t.indexOf('termBtn')+1===t.indexOf('infoBtn'),'terminal left of info: '+t);
  check((await pg.getAttribute('#termBtn','title')).includes('도착'),'terminal tooltip');
  check(!(await pg.innerText('#side')).includes('끝단함체로 지정하면 케이블이'),'old terminal sentence gone from body');
  check(!(await pg.innerText('#side')).includes('현장에서 조사한 선번을 방향 함체별로 넣어요'),'old survey sentence gone');
  const tb=await pg.$eval('#termBtn',e=>e.getBoundingClientRect()),ib=await pg.$eval('#infoBtn',e=>e.getBoundingClientRect());
  const hb=await pg.$eval('.side-h',e=>e.getBoundingClientRect());
  check(tb.right<=ib.left+1&&ib.right>hb.right-60&&ib.top<hb.top+30,'gear top right, terminal left of it '+JSON.stringify([tb,ib,hb]));
  check((await pg.innerText('#infoBtn')).trim()==='⚙','info button = gear only (V458)');
  if(process.argv[3])await (await pg.$('#side')).screenshot({path:process.argv[3]});
  await pg.click('#spOpen');check(await pg.$('#spBox'),'splice tool opens');
  await pg.click('#spOpen');check(!(await pg.$('#spBox')),'splice tool closes');
  await pg.click('#ncBox > summary');await pg.waitForTimeout(100);
  check(!(await pg.$eval('#ncBox',e=>e.open)),'folded');
  check(await pg.isVisible('#svOpen')&&await pg.isVisible('#spOpen'),'buttons visible when folded');
  await pg.click('#termBtn');await pg.waitForTimeout(200);
  check(calls.some(c=>c[0]==='edit'&&c[1]&&c[1].op==='node_terminal'),'terminal edit sent');
  await pg.click('#svOpen');await pg.waitForSelector('#svGrid',{timeout:5000});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
