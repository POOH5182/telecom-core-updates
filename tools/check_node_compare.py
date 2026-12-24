"""V415 함체 누르면 코어내역 + 현장조사 비교 (같음/다름/현장에 없음/시스템에 없음, 색).

- 조사 전: 코어내역만 (state plain/none), compare False
- 선번조사결과입력 후: 시스템(조사 전 연결) vs 현장(지금 연결) 줄마다 비교
- 후도면 보기: 코어내역만
- 비교는 도면을 바꾸지 않는다 (읽기 전용)"""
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


class NodeCompareTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K-01','24C','기설');self.r=b.add_cable(self.nb,self.nc,'K-02','12C','기설')
        for n in (1,2,3,4):
            put(b,self.k,n,f'ID{n}');put(b,self.r,n,f'ID{n}')
            W.work_view_raw_link(b,self.nb,(self.k,n),(self.r,n))
        put(b,self.k,7,'ID7')
        b.conn.execute("UPDATE cores SET detail='내역1' WHERE cable_id=? AND core_index=1",(self.k,))
        b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=5",(self.k,))
        b.conn.commit();b.close()
        self.app=CmpApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def survey(self,rows):
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r]]+[['','',a,b] for a,b in rows]
        res=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True));self.assertTrue(res['ok'],res)

    def cmp(self,view='before'):
        res=self.app.work_view_node_compare(dict(view=view,node=self.nb));self.assertTrue(res['ok'],res);return res['value']

    def test_before_survey_plain(self):
        v=self.cmp()
        self.assertFalse(v['compare']);self.assertFalse(v['surveyed'])
        self.assertEqual([c['dir'] for c in v['cables']],['MDF','함체 C'])
        states=[(r['state'],r['system']) for r in v['rows']]
        self.assertEqual(states,[('plain',['1','1']),('plain',['2','2']),('plain',['3','3']),('plain',['4','4']),('none',['7',''])])
        self.assertEqual(v['rows'][0]['core_id'],'ID1');self.assertEqual(v['rows'][0]['detail'],'내역1')
        print('PASS before survey: core detail rows only, no compare colors')

    def test_after_survey_states(self):
        # field: 1-1 same, 2-3 / 3-2 swapped (diff), 4 missing in field, 5-5 new (only in field)
        self.survey([('1','1'),('2','3'),('3','2'),('5','5')])
        links=self.app.store.conn.execute('SELECT COUNT(*) FROM splices').fetchone()[0]
        v=self.cmp()
        self.assertTrue(v['compare'])
        self.assertEqual(self.app.store.conn.execute('SELECT COUNT(*) FROM splices').fetchone()[0],links,'compare must not change links')
        by={}
        for r in v['rows']:by.setdefault(r['state'],[]).append(r)
        self.assertEqual(v['counts']['same'],1);self.assertEqual(by['same'][0]['system'],['1','1'])
        self.assertEqual(v['counts']['diff'],2)
        d=by['diff'][0];self.assertEqual(d['system'],['2','2']);self.assertIn('3',d['field'][1]);self.assertIn(1,d['changed'])
        self.assertIn('MDF 2','\n'.join(x['field_text'] for x in by['diff']))
        self.assertEqual(v['counts']['field_missing'],1);self.assertEqual(by['field_missing'][0]['system'],['4','4'])
        self.assertEqual(v['counts']['system_missing'],1);sm=by['system_missing'][0]
        self.assertEqual(sm['field'],['5','5']);self.assertEqual(sm['signal'],'ON')
        self.assertEqual(v['counts']['none'],1)
        head=v['tsv'].split('\r\n')[0].split('\t');self.assertEqual(head[:3],['상태','코어ID','코어내역'])
        print('PASS after survey: same / diff (system->field) / missing in field / only in field, links unchanged')

    def test_after_view_no_compare(self):
        self.survey([('1','2')])
        v=W.work_view_node_compare(self.app.store,self.nb,compare=False)
        self.assertFalse(v['compare']);self.assertTrue(all(r['state'] in ('plain','none') for r in v['rows']))
        print('PASS after-drawing view: plain core detail list')

    def test_page_box(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('function cmpBox','${cmpBox(n)}','bindCmp(n)',"api('node_compare'",'현장에 없음','시스템에 없음','data-ncf','workCmpOpen'):
            self.assertIn(mark,html)
        print('PASS page: compare box in node panel')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        self.survey([('1','1'),('2','3'),('3','2'),('5','5')])
        page=self.app.work_view_text(live='T')
        ans=self.app.work_view_node_compare(dict(view='before',node=self.nb))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(ans,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(self.nb)),encoding='utf-8')
            args=[node,str(js),str(d)]
            import os
            if os.environ.get('NODE_COMPARE_SHOT'):args.append(os.environ['NODE_COMPARE_SHOT'])
            r=subprocess.run(args,capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: node click -> compare table with colored rows, chip filter, copy')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:process.argv[3]?2:1});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_compare')res=A;
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{window.__clip='';document.execCommand=function(){window.__clip=document.activeElement&&document.activeElement.value||'';return true}});
  await pg.evaluate(nb=>{setView('before');select('node',nb)},__NB__);
  try{await pg.waitForSelector('#ncBox tr.nc-diff',{timeout:5000})}catch(e){console.log('FAIL no compare rows; errors: '+errors.join(' | ')+' side: '+(await pg.innerHTML('#side')).slice(0,1500));process.exit(1)}
  for(const s of ['same','diff','field_missing','system_missing'])check(await pg.$('#ncBox tr.nc-'+s),'row '+s);
  const bg=await pg.$eval('#ncBox tr.nc-diff td',e=>getComputedStyle(e).backgroundColor);check(bg==='rgb(255, 243, 224)','diff color '+bg);
  check((await pg.innerText('#ncBox tr.nc-diff')).includes('\u2192'),'diff arrow');
  if(process.argv[3])await (await pg.$('#side')).screenshot({path:process.argv[3]});
  await pg.click('#ncBox [data-ncf="field_missing"]');
  check((await pg.$$('#ncBox tbody tr')).length===1,'filter rows');
  await pg.click('#ncCopy');await pg.waitForFunction(()=>window.__clip,null,{timeout:5000});
  check((await pg.evaluate(()=>window.__clip)).startsWith('\uc0c1\ud0dc\t'),'copy');
  const c=calls.find(x=>x[0]==='node_compare');check(c&&c[1].view==='before','api call');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
