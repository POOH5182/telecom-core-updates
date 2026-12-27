"""V352 함체별 코어내역 엑셀 복사 (HTML 함체 창).

- 전도면 「시스템 내역 복사」: 코어ID / 코어내역 / 케이블ID/규격 ... (선번조사결과입력 전 연결)
- 전도면 「선번조사결과 복사」: 신호 / 케이블ID/규격 ... (지금 연결)
- 후도면 「후도면 코어내역 복사」: 코어ID 형식, 지금 연결
- 탭으로 나뉜 줄이라 엑셀 A1에 붙여 넣으면 칸이 맞는다."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow']


class CopyApp(FakeApp):
    work_view_node_copy=code['App'].work_view_node_copy


class NodeCopyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K-01','24C','기설');self.r=b.add_cable(self.nb,self.nc,'K-02','12C','기설')
        for n in (1,2,3):
            put(b,self.k,n,f'ID{n}');put(b,self.r,n,f'ID{n}')
            W.work_view_raw_link(b,self.nb,(self.k,n),(self.r,n))
        put(b,self.k,7,'ID7')
        for n in (1,2,3):b.conn.execute('UPDATE cores SET detail=? WHERE cable_id IN (?,?) AND core_index=?',(f'내역{n}',self.k,self.r,n))
        b.conn.execute("UPDATE cores SET detail='내역7' WHERE cable_id=? AND core_index=7",(self.k,))
        b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=1",(self.k,))
        b.conn.execute("UPDATE cores SET signal='off' WHERE cable_id=? AND core_index=2",(self.r,))
        b.conn.commit();b.close()
        self.app=CopyApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def copy(self,mode,view='before'):
        res=self.app.work_view_node_copy(dict(view=view,node=self.nb,mode=mode));self.assertTrue(res['ok'],res)
        v=res['value'];lines=v['tsv'].split('\r\n');self.assertEqual(lines[-1],'');return v,[l.split('\t') for l in lines[:-1]]

    def test_system_before_survey(self):
        v,rows=self.copy('system')
        self.assertEqual(rows[0],['코어ID','코어내역','K-01/24C','K-02/12C'])
        self.assertEqual(rows[1:],[['ID1','내역1','1','1'],['ID2','내역2','2','2'],['ID3','내역3','3','3'],['ID7','내역7','7','']])
        self.assertFalse(v['surveyed'])
        print('PASS system copy: core ID / detail / cable columns, spliced pairs on one row')

    def test_survey_changes_links_system_keeps_old(self):
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r],['','','1','2'],['','','2','1'],['','','3','3']]
        res=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True));self.assertTrue(res['ok'],res)
        v,rows=self.copy('system')
        self.assertTrue(v['surveyed'])
        self.assertEqual(rows[1:4],[['ID1','내역1','1','1'],['ID2','내역2','2','2'],['ID3','내역3','3','3']],'system = links before the survey')
        v,rows=self.copy('survey')
        self.assertEqual(rows[0],['신호','K-01/24C','K-02/12C'])
        self.assertEqual(rows[1:],[['ON/OFF','1','2'],['','2','1'],['','3','3']])
        # a second survey on the same 함체 keeps the first system snapshot
        t2=[t[0],['','','1','1'],['','','2','2']]
        self.assertTrue(self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t2,replace=True))['ok'])
        _,rows=self.copy('system');self.assertEqual(rows[1:4],[['ID1','내역1','1','1'],['ID2','내역2','2','2'],['ID3','내역3','3','3']])
        print('PASS survey copy: signal / cable columns from current links; system copy keeps pre-survey links')

    def test_log_fallback_without_snapshot(self):
        # surveyed before V352 (no snapshot): rebuild from the survey log
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r],['','','1','2'],['','','2','1'],['','','3','3']]
        self.assertTrue(self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True))['ok'])
        self.app.store.conn.execute('DELETE FROM workflow_state WHERE key=?',(W.NODE_SYSTEM_LINKS_KEY,));self.app.store.conn.commit()
        _,rows=self.copy('system');self.assertEqual(rows[1:4],[['ID1','내역1','1','1'],['ID2','내역2','2','2'],['ID3','내역3','3','3']])
        print('PASS system copy falls back to the survey log')

    def test_page_buttons(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('function nodeCopyBox','data-ncopy','시스템 내역 복사','선번조사결과 복사','후도면 코어내역 복사',"api('node_copy'",'bindNodeCopy(n)'):
            self.assertIn(mark,html)
        print('PASS page: copy buttons in the node panel')

    def test_browser_click_copies(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        page=self.app.work_view_text(live='T')
        ans=self.app.work_view_node_copy(dict(view='before',node=self.nb,mode='system'))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(ans,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(self.nb)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: node panel copy buttons, click -> node_copy -> clipboard text')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_copy')res=A;
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{window.__clip='';document.execCommand=function(){window.__clip=document.activeElement&&document.activeElement.value||'';return true}});
  await pg.evaluate(nb=>select('node',nb),__NB__);
  check(!!(await pg.$('[data-ncopy="current"]'))||!!(await pg.$('[data-ncopy="system"]')),'copy button in node panel');
  await pg.evaluate(nb=>{setView('before');select('node',nb)},__NB__);
  try{await pg.waitForSelector('[data-ncopy="system"]',{timeout:5000,state:'attached'})}catch(e){console.log('FAIL no copy button; errors: '+errors.join(' | ')+' side: '+(await pg.innerHTML('#side')).slice(0,1500));process.exit(1)}
  check(!!(await pg.$('[data-ncopy="survey"]')),'survey copy button in 전도면');
  await pg.click('#ntCopy summary');/* V501: 복사 ▾ 펼치기 */
  await pg.click('[data-ncopy="system"]');
  await pg.waitForFunction(()=>window.__clip,null,{timeout:5000});
  const got=await pg.evaluate(()=>window.__clip);
  check(got.startsWith('코어ID\t코어내역\tK-01/24C'),'clipboard text: '+got.slice(0,60));
  const c=calls.find(x=>x[0]==='node_copy');check(c&&c[1].mode==='system'&&c[1].view==='before','api call '+JSON.stringify(c));
  check((await pg.innerText('#toast')).includes('복사됨'),'toast');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
