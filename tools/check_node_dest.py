"""V410/V413 (user 2026-12-24): 함체를 누르면 붙은 케이블마다 코어가 이 함체에서 나가는 쪽으로 어디까지 가는지
도면 위에 그린다 (케이블마다 한 색, 흐르는 점선+화살표, 끝마다 도착 코어 수, 가운데에서 멈추면 빨간 「멈춤」).
나머지 케이블은 흐리게. 옆 칸 목록은 없음. Prints stay ASCII (Windows console)."""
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
        self.nr=b.add_node('RN1',0,400,node_type='rn');self.s=b.add_cable(self.nb,self.nr,'S','12C','기설')
        put(b,self.k,6,'P-6');put(b,self.s,6,'P-6');b.connect(self.nb,(self.k,6),(self.s,6))   # P-6 MDF -> B -> RN1
        self.nf=b.add_node('F',1200,400);self.e=b.add_cable(self.nc,self.nf,'E','12C','기설')  # no cores -> fades
        b.conn.commit()
        self.app=DestApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_destinations(self):
        v=wf.node_core_destinations(self.before,self.nb)
        by={c['cable']:c for c in v['cables']}
        self.assertEqual(set(by),{self.k,self.r,self.t,self.s},by.keys())
        k=by[self.k];self.assertEqual(k['far'],self.na);self.assertEqual(k['used'],5)
        self.assertEqual([(g['node'],g['state'],g['text']) for g in k['groups']],[(self.na,'도착','1~4, 6')])
        r=by[self.r];g={(x['node'],x['state']):x for x in r['groups']}
        self.assertEqual(g[(self.nd,'도착')]['text'],'4~5',r['groups'])
        self.assertEqual(g[(self.nc,'미접속')]['nums'],[1],r['groups'])
        self.assertEqual((g[(self.nc,'미접속')]['in_cable'],g[(self.nc,'미접속')]['end_nums']),(self.r,[1]),r['groups'])
        self.assertEqual(r['groups'][0]['state'],'도착')
        t=by[self.t];self.assertEqual([(x['node'],x['state']) for x in t['groups']],[(self.nt,'도착')])
        cores={x['n']:x for x in k['cores']}
        self.assertTrue(cores[1]['here'] and 'R' in cores[1]['here'][0],cores[1])
        self.assertEqual(cores[2]['here'],[])
        self.assertEqual(cores[1]['id'],'P-1')
        rc={x['n']:x for x in r['cores']}
        self.assertEqual(rc[4]['hops'],2);self.assertEqual(rc[5]['here'],[])
        self.assertEqual(v['total'],5+3+1+1)
        rv=wf.node_core_destinations(self.before,self.nr)
        self.assertEqual([(g['node'],g['state'],g['text']) for g in rv['cables'][0]['groups']],[(self.na,'도착','6')],rv)
        self.assertEqual(rv['cables'][0]['route'],{self.s:self.nr,self.k:self.nb},rv)
        self.assertEqual(r['route'],{self.r:self.nb,self.q:self.nc});self.assertEqual(k['route'],{self.k:self.nb})
        self.assertEqual(t['route'],{self.t:self.nb})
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
        dest={n:self.app.work_view_node_dest({'view':'before','node':n})['value'] for n in (self.nb,self.nd,self.na,self.nc,self.nr)}
        trace=self.app.work_view_trace({'view':'before','id':'P-1'})['value']
        rt=self.app.work_view_route({'view':'before','cable':self.r})['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(str(self.nb))).replace('__NR__',json.dumps(str(self.nr))).replace('__ND__',json.dumps(str(self.nd))).replace('__K__',json.dumps(str(self.k))).replace('__NC__',json.dumps(str(self.nc))).replace('__NA__',json.dumps(str(self.na))).replace('__E__',json.dumps(str(self.e))).replace('__R__',json.dumps(str(self.r))).replace('__Q__',json.dumps(str(self.q)))
                                        .replace('__DEST__',json.dumps(dest,ensure_ascii=False)).replace('__TR__',json.dumps(trace,ensure_ascii=False)).replace('__RT__',json.dumps(rt,ensure_ascii=False)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: enclosure click draws every attached cable route on the map; works after cable route, core row, box, other node')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const DEST=__DEST__,TR=__TR__,RT=__RT__,NB0=__NB__;let calls=0;
  await pg.route('**/api/**',r=>{const u=r.request().url();if(u.includes('node_dest'))calls++;
    const pd=(()=>{try{return JSON.parse(r.request().postData()||'{}')}catch(e){return {}}})();
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(u.includes('node_dest')?{ok:true,value:DEST[pd.node]||DEST[NB0]}:u.includes('trace')?{ok:true,value:TR}:u.includes('/route')?{ok:true,value:RT}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const NR=__NR__,NB=__NB__,ND=__ND__,K=__K__,NC=__NC__,NA=__NA__,E=__E__,R=__R__,Q=__Q__;
  await pg.evaluate(()=>setView('before'));
  await pg.evaluate(NB=>select('node',NB),NB);
  await pg.waitForFunction(()=>nodeRoute&&document.querySelectorAll('#world .nr-glow').length>0,null,{timeout:5000});
  let st=await pg.evaluate(()=>({side:document.getElementById('ndBox')?1:0,
    glow:[...document.querySelectorAll('#world g.cable .nr-glow')].map(p=>p.closest('g.cable').dataset.id+':'+p.getAttribute('stroke')),
    flow:document.querySelectorAll('#world .trace-flow').length,arrows:document.querySelectorAll('#world .trace-arrow').length,
    off:[...document.querySelectorAll('#world g.cable.route-off')].map(g=>g.dataset.id).filter(Boolean),
    pills:[...document.querySelectorAll('#world .nr-pill')].map(g=>g.dataset.node+':'+g.dataset.state+':'+g.textContent),
    legend:(document.getElementById('nrLegend')||{}).textContent||'',legendShown:document.getElementById('nrLegend')&&document.getElementById('nrLegend').style.display!=='none'}));
  check(!st.side,'no side list: '+JSON.stringify(st));
  const col=id=>st.glow.filter(x=>x.startsWith(id+':')).map(x=>x.split(':')[1]);
  check(col(R).length===1&&col(Q).length===1&&col(R)[0]===col(Q)[0],'R and Q in the same colour: '+JSON.stringify(st.glow));
  check(col(K).length===1&&await pg.evaluate(([k,c])=>cableStyle(C[k]).color===c,[K,col(K)[0]]),'K band = its own colour (V519): '+JSON.stringify(st.glow));
  check(st.flow===0&&st.arrows>=2,'arrows only, no dashes (V563): '+JSON.stringify(st));
  check(st.off.includes(E)&&!st.off.includes(R)&&!st.off.includes(Q),'unrelated cable fades: '+JSON.stringify(st.off));
  check(!st.pills.some(p=>p.includes(':도착:')||p.includes('도착')),'no arrive pills (V475): '+JSON.stringify(st.pills));
  check(st.pills.some(p=>p.startsWith(NC+':미접속:')&&p.includes('1번코어 총 1C 경로끊김')&&p.includes('왼쪽')),'C stop pill (V481 wording + side): '+JSON.stringify(st.pills));
  st.cut=await pg.evaluate(()=>[...document.querySelectorAll('#world g.nr-cut')].map(g=>g.dataset.node+':'+g.dataset.cable));
  check(st.cut.includes(NC+':'+R),'red X on R next to C: '+JSON.stringify(st.cut));
  check(!st.legendShown&&!st.legend,'no legend box (V503): '+st.legend);
  const fc=await pg.evaluate(()=>{const f=[...document.querySelectorAll('#world g.flow-rider path.trace-arrow')].map(p=>p.getAttribute('fill'));return [...new Set(f)].length});
  check(fc>=1,'arrows use the cable colours: '+fc);
  if(process.env.DEST_SHOT){await pg.waitForTimeout(300);await pg.screenshot({path:process.env.DEST_SHOT})}
  // a cable click (route) hides it; Esc back to nothing
  await pg.evaluate(()=>escStep());
  st=await pg.evaluate(()=>({k:sel.kind,p:document.querySelectorAll('#world .nr-glow').length,lg:0}));
  check(!st.k&&st.p===0,'Esc clears the node and its routes: '+JSON.stringify(st));
  // Ctrl+click two nodes = no routes
  await pg.evaluate(NB=>select('node',NB),NB);
  await pg.waitForFunction(()=>document.querySelectorAll('#world .nr-glow').length>0,null,{timeout:5000});
  await pg.evaluate(([a,b])=>{msel.clear();msel.add(a);msel.add(b);draw()},[NB,ND]);
  st=await pg.evaluate(()=>document.querySelectorAll('#world .nr-glow').length);check(st===0,'multi-select hides routes: '+st);
  await pg.evaluate(()=>{msel.clear();draw()});
  st=await pg.evaluate(()=>document.querySelectorAll('#world .nr-glow').length);check(st>0,'back after multi-select: '+st);
  // V421: whatever was on before, a click on a 함체 opens it and shows its routes
  const clickNode=id=>pg.evaluate(id=>{const n=N[id];const g=[...document.querySelectorAll('#world g.node')].find(g=>+g.dataset.x===n.x&&+g.dataset.y===n.y);g.dispatchEvent(new MouseEvent('click',{bubbles:true}))},id);
  const shownFor=async(id,what)=>{await pg.waitForFunction(id=>sel.kind==='node'&&sel.id===id&&nodeRoute&&nodeRoute.node===id&&document.querySelectorAll('#world .nr-glow').length>0,id,{timeout:5000}).catch(()=>{});
    const r=await pg.evaluate(()=>({k:sel.kind,id:sel.id,p:document.querySelectorAll('#world .nr-glow').length,h:(document.querySelector('#side h2')||{}).textContent||'',route:!!route,tr:traceSet.size,rp:routePick}));
    check(r.k==='node'&&r.id===id&&r.p>0&&r.h&&!r.route&&!r.tr&&!r.rp,what+': '+JSON.stringify(r)+' '+errors.join('|'))};
  await pg.evaluate(()=>escStep());
  await pg.evaluate(R=>{select('cable',R)},R);await pg.evaluate(R=>showRoute(C[R]),R);
  await pg.waitForFunction(()=>route&&route.ends&&route.ends.length,null,{timeout:5000});
  await clickNode(ND);await shownFor(ND,'cable route then its end node');
  await pg.evaluate(R=>{select('cable',R)},R);await pg.evaluate(R=>showRoute(C[R]),R);
  await pg.waitForFunction(()=>route&&route.ends&&route.ends.length,null,{timeout:5000});
  st=await pg.evaluate(NC=>route.ends.some(e=>e.node===NC&&e.stop),NC);check(st,'cable route has the stop at C');
  await pg.evaluate(()=>draw());
  st=await pg.evaluate(()=>[...document.querySelectorAll('#world g.route-end')].map(g=>g.dataset.node+':'+g.textContent));
  check(st.length>=1&&st.some(x=>x.startsWith(NC+':'))&&st.every(x=>x.includes('미접속'))&&!st.join().includes('도착'),'cable route: no 도착 labels, only the stop (V480): '+JSON.stringify(st));
  await clickNode(NC);await shownFor(NC,'cable with a broken core then the stop node');
  await pg.evaluate(K=>select('cable',K),K);
  await pg.click('#side tr[data-row="1"] td:first-child');
  await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});
  await clickNode(NB);await shownFor(NB,'core row then node');
  await pg.evaluate(()=>{routePick='x|y|z';boxSel.add('x');draw()});
  await clickNode(NA);await shownFor(NA,'picked box then node');
  await clickNode(NB);await shownFor(NB,'node then another node');
  // V453: RN too
  await clickNode(NR);await shownFor(NR,'RN click shows its routes');
  st=await pg.evaluate(()=>[...document.querySelectorAll('#world g.cable .nr-glow')].map(p=>p.closest('g.cable').dataset.id));
  check(st.includes(K),'RN route runs on to K (toward MDF): '+JSON.stringify(st));
  // V503: no 끄기 button any more — an empty-floor click turns the routes off
  await pg.evaluate(()=>select(null,null));
  st=await pg.evaluate(()=>document.querySelectorAll('#world .nr-glow').length);check(st===0,'empty click clears routes: '+st);
  check(calls>=1,'node_dest asked: '+calls);
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
