"""V552 후도면 같은 코어ID 자동 연결 + 안 이어진 이유 + 「이 두 번호 잇기」.

- 열 때 한 번: 함체·임시 함체·RN에서 같은 코어ID 두 번호(둘 다 비어 있음) -> 이음, 기록 남김, 한 번 더 열어도 다시 안 함
- 직접 끊은 기록(autoSameNumberExcluded)이 있으면 자동으로 안 이음 -> 이유 + 짝 버튼 -> same_id_join 으로 이음 (표시 풀림)
- RN 포트까지 같은 ID(3개)면 자동 안 함, 짝 3개 고르기
- Ctrl+Z 한 번으로 되돌림, 다른 코어ID는 거절
- 페이지: 코어 고치기 칸에 같은 코어ID 상자, 버튼 -> 물어보고 한 번 요청
Prints ASCII only."""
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


def links(store,node):
    return {frozenset({(r['cable1_id'],int(r['core1_index'])),(r['cable2_id'],int(r['core2_index']))}) for r in store.conn.execute('SELECT * FROM splices WHERE node_id=?',(node,))}


class SidApp(FakeApp):
    work_view_same_id_why=code['App'].work_view_same_id_why


class AfterSameIdTests(unittest.TestCase):
    def make(self,exclude=False,port=False):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        p=self.folder/'after.sqlite3';s=code['Store'](p)
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");s.conn.commit()
        self.top=s.add_node('rrrr',0,0);self.tmp=s.add_node('임시 1744X112',0,300);self.rn=s.add_node('123132',0,600,'rn');self.t=s.add_node('임시 T',0,900)
        self.c36=s.add_cable(self.top,self.tmp,'K-36','36C','기설')
        self.u=s.add_cable(self.tmp,self.rn,'N-1','12C','신설');self.l=s.add_cable(self.rn,self.t,'N-2','12C','신설')
        put(s,self.c36,1,'11490404');put(s,self.u,1,'11490404');put(s,self.l,5,'11490404')
        if port:s.conn.execute("UPDATE ports SET core_id='11490404' WHERE node_id=? AND label='IN'",(self.rn,))
        if exclude:
            s.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'autoSameNumberExcluded':[f'{self.c36}::1']}),self.tmp))
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)",(W.AFTER_AUTO_POLICY,'1'))
        s.conn.commit()
        s.backup_to(self.folder/'before.sqlite3');b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
        s.close()
        self.app=SidApp(code['Store'](p),'after',self.folder)

    def tearDown(self):
        if hasattr(self,'app'):self.app.store.close();self.temp.cleanup()

    def test_open_joins_once(self):
        self.make()
        s=self.app.store
        n=W.after_same_id_activate(s)
        self.assertEqual(n,2,'temp node + RN joined')
        self.assertIn(frozenset({(self.c36,1),(self.u,1)}),links(s,self.tmp))
        self.assertIn(frozenset({(self.u,1),(self.l,5)}),links(s,self.rn),'through the RN: 12C 1 <-> 12C 5')
        v=self.app.work_view_same_id_why({'id':'11490404'})['value']
        self.assertEqual(v['places'],[]);self.assertEqual(len(v['log']),2)
        self.app.work_view_history({'view':'after'})
        self.assertEqual(links(s,self.tmp),set(),'one Ctrl+Z undoes the sweep')
        self.assertEqual(W.after_same_id_activate(s),0,'never again after undo')
        print('PASS open: temp hamche and RN pass-through joined once, logged, one undo, not redone')

    def test_excluded_reason_and_join(self):
        self.make(exclude=True)
        s=self.app.store;W.after_same_id_activate(s)
        self.assertEqual(links(s,self.tmp),set(),'hand-disconnect mark is respected')
        v=self.app.work_view_same_id_why({'id':'11490404'})['value']
        p=[x for x in v['places'] if x['node']==self.tmp][0]
        self.assertIn('제외',p['reason']);self.assertEqual(len(p['pairs']),1)
        q=p['pairs'][0]
        r=self.app.work_view_edit(dict(op='after_same_id_join',view='after',node=self.tmp,a=q['a'],b=q['b']));self.assertTrue(r.get('ok'),r)
        self.assertIn(frozenset({(self.c36,1),(self.u,1)}),links(s,self.tmp))
        self.assertNotIn(f'{self.c36}::1',json.loads(s.node(self.tmp)['extra_json'] or '{}').get('autoSameNumberExcluded') or [])
        self.app.work_view_history({'view':'after'})
        self.assertEqual(links(s,self.tmp),set())
        print('PASS excluded: reason shown, pair button joins and clears the mark, one undo')

    def test_rn_port_three(self):
        self.make(port=True)
        s=self.app.store;W.after_same_id_activate(s)
        self.assertNotIn(frozenset({(self.u,1),(self.l,5)}),links(s,self.rn),'3 numbers at the RN (port too): not automatic')
        v=self.app.work_view_same_id_why({'id':'11490404'})['value']
        p=[x for x in v['places'] if x['node']==self.rn][0]
        self.assertIn('3개',p['reason']);self.assertEqual(len(p['pairs']),3)
        print('PASS RN with the same ID on a port: 3 numbers -> user picks one of 3 pairs')

    def test_refuse_other_id(self):
        self.make(exclude=True)
        put(self.app.store,self.u,2,'OTHER')
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='after_same_id_join',view='after',node=self.tmp,a=[self.c36,1],b=[self.u,2]))
        print('PASS different core IDs are refused')

    def test_page(self):
        page=W.WORK_VIEW_TEMPLATE
        for t in ('function sidBox(c,r)','sidLoad(','bindSid(c)',"'after_same_id_join'","api('same_id_why'"):self.assertIn(t,page)
        self.assertIn('same_id_why',code['WORK_VIEW_READ_ROUTES'])
        print('PASS page: same-ID box in the core edit box, read route')

    def test_browser(self):
        self.make(exclude=True)
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        W.after_same_id_activate(self.app.store)
        why=self.app.work_view_same_id_why({'id':'11490404'})['value']
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__U__',json.dumps(str(self.u))).replace('__WHY__',json.dumps(why,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8',env=dict(os.environ))
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: core row in after view shows the same-ID box, pair button asks then sends one same_id_join')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:+(process.env.SID_SCALE||1)});const errors=[],dialogs=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>{dialogs.push(d.message());d.accept()});
  const U=__U__,WHY=__WHY__;const sent=[],asked=[];
  await pg.route('**/api/**',r=>{const u=r.request().url();let body={};try{body=JSON.parse(r.request().postData()||'{}')}catch(e){}
    if(u.endsWith('/api/same_id_why')){asked.push(body);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:WHY})})}
    if(u.endsWith('/api/edit')){sent.push(body);return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,result:'이음',where:'후도면'})})}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('after'));
  await pg.evaluate(U=>select('cable',U),U);
  await pg.waitForSelector('#side tr[data-row="1"]');
  await pg.click('#side tr[data-row="1"] td.det');
  await pg.waitForSelector('#sidBox [data-sidj]',{timeout:4000});
  const t=await pg.textContent('#sidBox');check(t.includes('11490404')&&t.includes('제외'),'box text: '+t);
  check(asked.length>=1&&asked[0].id==='11490404','asked why: '+JSON.stringify(asked));
  if(process.env.SID_SHOT){await pg.evaluate(()=>document.getElementById('sidBox').scrollIntoView({block:'center'}));await pg.screenshot({path:process.env.SID_SHOT})}
  await pg.click('#sidBox [data-sidj="0:0"]');await pg.waitForTimeout(300);
  check(dialogs.some(m=>m.includes('이을까요')),'asked first');
  check(sent.length===1&&sent[0].op==='after_same_id_join'&&sent[0].view==='after','join body: '+JSON.stringify(sent));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
