"""V410 (user 2026-12-24): 함체를 누르면 붙은 케이블마다 코어가 이 함체에서 나가는 쪽으로 어디까지 가는지
(도착·미접속·임시 끝) 묶어서 보이고, 코어 줄을 누르면 그 코어 경로가 보라색. Prints stay ASCII (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

wf=code['App'].__init__.__globals__['workflow']


class DestApp(FakeApp):
    work_view_node_dest=code['App'].work_view_node_dest


class NodeDest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('B',400,0);self.nc=b.add_node('C',800,0)
        self.nd=b.add_node('D',1200,0);self.nt=b.add_node('임시 T',400,400)
        b.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True,'tempName':'T'}),self.nt));b.conn.commit()
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,self.nc,'R','12C','기설')
        self.q=b.add_cable(self.nc,self.nd,'Q','12C','기설');self.t=b.add_cable(self.nb,self.nt,'T','12C','기설')
        for c in (self.k,self.r,self.q):put(b,c,1,'P-1')
        b.connect(self.nb,(self.k,1),(self.r,1))          # P-1 stops at C (not joined to Q)
        put(b,self.k,2,'P-2')                              # P-2 only on K
        put(b,self.k,3,'P-3');put(b,self.t,3,'P-3');b.connect(self.nb,(self.k,3),(self.t,3))
        for c in (self.k,self.r,self.q):put(b,c,4,'P-4')
        b.connect(self.nb,(self.k,4),(self.r,4));b.connect(self.nc,(self.r,4),(self.q,4))
        for c in (self.r,self.q):put(b,c,5,'P-5')
        b.connect(self.nc,(self.r,5),(self.q,5))           # P-5 starts unspliced at B, goes to D
        b.conn.commit()
        self.app=DestApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_destinations(self):
        v=wf.node_core_destinations(self.before,self.nb)
        by={c['cable']:c for c in v['cables']}
        self.assertEqual(set(by),{self.k,self.r,self.t},by.keys())
        k=by[self.k];self.assertEqual(k['far'],self.na);self.assertEqual(k['used'],4)
        self.assertEqual([(g['node'],g['state'],g['text']) for g in k['groups']],[(self.na,'도착','1~4')])
        r=by[self.r];g={(x['node'],x['state']):x for x in r['groups']}
        self.assertEqual(g[(self.nd,'도착')]['text'],'4~5',r['groups'])
        self.assertEqual(g[(self.nc,'미접속')]['nums'],[1],r['groups'])
        self.assertEqual(r['groups'][0]['state'],'도착')
        t=by[self.t];self.assertEqual([(x['node'],x['state']) for x in t['groups']],[(self.nt,'도착')])
        cores={x['n']:x for x in k['cores']}
        self.assertTrue(cores[1]['here'] and 'R' in cores[1]['here'][0],cores[1])
        self.assertEqual(cores[2]['here'],[])
        self.assertEqual(cores[1]['id'],'P-1')
        rc={x['n']:x for x in r['cores']}
        self.assertEqual(rc[4]['hops'],2);self.assertEqual(rc[5]['here'],[])
        self.assertEqual(v['total'],4+3+1)
        print('PASS per cable: cores grouped by where they end going away from the enclosure')

    def test_app_route(self):
        r=self.app.work_view_node_dest({'view':'before','node':self.nb})
        self.assertTrue(r['ok']);self.assertEqual(r['value']['basis'],'전도면')
        with self.assertRaises(ValueError):self.app.work_view_node_dest({'view':'before','node':'nope'})
        print('PASS node_dest route (read only, before basis)')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        dest=self.app.work_view_node_dest({'view':'before','node':self.nb})['value']
        trace=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(str(self.nb))).replace('__ND__',json.dumps(str(self.nd))).replace('__K__',json.dumps(str(self.k)))
                                        .replace('__DEST__',json.dumps(dest,ensure_ascii=False)).replace('__TR__',json.dumps(trace,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: enclosure panel shows core destinations, row click = purple path')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const DEST=__DEST__,TR=__TR__;let calls=0;
  await pg.route('**/api/**',r=>{const u=r.request().url();if(u.includes('node_dest'))calls++;
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(u.includes('node_dest')?{ok:true,value:DEST}:u.includes('trace')?{ok:true,value:TR}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const NB=__NB__,ND=__ND__,K=__K__;
  await pg.evaluate(()=>{try{localStorage.removeItem('workDestOpen')}catch(e){}setView('before')});
  await pg.evaluate(NB=>select('node',NB),NB);
  await pg.waitForFunction(()=>document.querySelectorAll('#ndBox .nd-c').length>0,null,{timeout:5000});
  let st=await pg.evaluate(()=>({open:document.getElementById('ndBox').open,cables:document.querySelectorAll('#ndBox .nd-c').length,
    groups:[...document.querySelectorAll('#ndBox .nd-g')].map(b=>b.dataset.ndn+':'+b.textContent),sum:document.querySelector('#ndBox summary').textContent}));
  check(st.open&&st.cables===3,'box open with 3 cables: '+JSON.stringify(st)+' '+errors.join('|'));
  check(st.groups.some(g=>g.startsWith(ND+':')&&g.includes('4~5')),'D group with 4~5: '+JSON.stringify(st.groups));
  check(st.groups.some(g=>g.includes('미접속')),'stopped group shown: '+JSON.stringify(st.groups));
  check(st.sum.includes('8'),'total in summary: '+st.sum);
  // row click -> purple path, panel stays on the enclosure
  await pg.evaluate(()=>document.querySelectorAll('#ndBox details.nd-t').forEach(d=>d.open=true));
  await pg.click(`#ndBox tr[data-ndt="${K}|1"]`);
  await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  st=await pg.evaluate(()=>({kind:sel.kind,id:sel.id,on:document.querySelectorAll('#ndBox tr.nd-on').length,trace:traceId}));
  check(st.kind==='node'&&st.id===NB&&st.on===1&&st.trace==='P-1','path shown, panel stays: '+JSON.stringify(st));
  if(process.env.DEST_SHOT){await pg.waitForTimeout(300);await pg.screenshot({path:process.env.DEST_SHOT})}
  // closing is remembered
  await pg.evaluate(()=>{const b=document.getElementById('ndBox');b.open=false});await pg.waitForTimeout(100);
  st=await pg.evaluate(()=>localStorage.getItem('workDestOpen'));check(st==='0','closed state saved: '+st);
  check(calls>=1,'node_dest asked: '+calls);
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
