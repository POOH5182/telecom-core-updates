"""V375 작업집계 탭: 총 몇 코어 작업했는지 · 차수별 · 함체별 체크.

- 작업한 코어 = 후도면에서 새로 이은 코어 (전도면 같은 함체에 없던 접속)
- 차수 = 코어 차수 (없으면 케이블 차수), 차수별 코어·함체·접속 수, 계획(옮길 코어)·배치됨
- 함체별 코어 수 (차수별), 「작업 끝」 체크는 prefs tally_check 로 도면마다 저장
(테스트 데이터는 모두 지어낸 값)"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow'] if 'workflow' in code else code['App'].__init__.__globals__['workflow']


def sig(store,cable,n,value):
    store.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


def splice(store,node,c1,n1,c2,n2):
    store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(node,c1,n1,c2,n2));store.conn.commit()


class TallyApp(FakeApp):
    def work_report(self):return {'rows':[]}


class WorkTallyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.a=b.add_node('국사',0,0);self.m=b.add_node('함체 가',300,0);self.z=b.add_node('함체 나',600,0)
        self.k1=b.add_cable(self.a,self.m,'K-1','12C','기설');self.k2=b.add_cable(self.m,self.z,'K-2','12C','절단')
        for n,cid in ((1,'C1'),(2,'C2'),(3,'C3')):
            put(b,self.k1,n,cid);put(b,self.k2,n,cid);splice(b,self.m,self.k1,n,self.k2,n)
            sig(b,self.k1,n,'on');sig(b,self.k2,n,'on')
        b.backup_to(self.folder/'after.sqlite3');b.close()
        a=code['Store'](self.folder/'after.sqlite3')
        try:
            self.k3=a.add_cable(self.m,self.z,'K-3','12C','신설')
            # 이미 있던 접속 (전도면에도 있음) 은 안 셈: K-1/K-2 접속은 그대로 남김
            for n,cid in ((1,'C1'),(2,'C2')):
                put(a,self.k3,n,cid);splice(a,self.m,self.k1,n,self.k3,n)
        finally:a.close()
        self.app=TallyApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_counts_new_splices_only(self):
        T=self.app.work_view_scene()['tally']
        self.assertEqual(T['total'],2,T);self.assertEqual(T['splices'],2)
        nodes={n['name']:n for n in T['nodes']}
        self.assertEqual(list(nodes),['함체 가'],'only the 함체 with new joins')
        self.assertEqual((nodes['함체 가']['cores'],nodes['함체 가']['new'],nodes['함체 가']['swap']),(2,2,0))
        self.assertEqual(T['plan'],3,'3 ON cores on the cut cable');self.assertEqual(T['placed'],2)
        self.assertEqual([p['name'] for p in T['phases']],[W.TALLY_NONE])
        print('PASS tally counts only new joins in after drawing, plan vs placed')

    def test_phase_split(self):
        names=self.app.work_view_scene()['phase']['names']
        for nm in ('1차작업','2차작업'):
            if nm not in names:self.assertTrue(self.app.work_view_edit(dict(op='phase_add',name=nm))['ok'])
        res=self.app.work_view_edit(dict(op='core_phase',ids=['C2'],name='2차작업'));self.assertTrue(res['ok'],res)
        res=self.app.work_view_edit(dict(op='core_phase',ids=['C1'],name='1차작업'));self.assertTrue(res['ok'],res)
        T=self.app.work_view_scene()['tally']
        ph={p['name']:p for p in T['phases']}
        self.assertEqual((ph['1차']['cores'],ph['2차']['cores']),(1,1),T['phases'])
        p=T['nodes'][0]['phases'];self.assertEqual((p.get('1차'),p.get('2차')),(1,1),p)
        print('PASS tally splits by core phase')

    def test_pure_function_swap_and_dedupe(self):
        nodes=[dict(id='N1',role='기설',row=dict(name='A',type='hamche')),dict(id='N2',role='기설',row=dict(name='B',type='hamche'))]
        cables=[dict(id='x',role='기설'),dict(id='y',role='기설'),dict(id='z',role='신설')]
        cores={'x':[dict(n=1,a='Q1',ph=['1차'])],'y':[dict(n=1,a='Q1',ph=['1차'])],'z':[dict(n=1,a='Q1',ph=['3차'])]}
        spl=dict(before={},after={'N1':[['x',1,'y',1,'Q1']],'N2':[['y',1,'z',1,'Q1']]})
        T=W.work_tally(nodes,cables,cores,spl,{})
        self.assertEqual(T['total'],1,'one core joined in two 함체 counts once in total')
        by={n['name']:n for n in T['nodes']}
        self.assertEqual((by['A']['swap'],by['B']['new']),(1,1))
        self.assertEqual(by['B']['phases'],{'3차':1},'신설 side phase first')
        print('PASS pure tally: dedupe across nodes, old-old joins, new-cable side phase')

    def test_prep_cores_new_to_new_at_new_node(self):
        nodes=[dict(id='S',role='신설',row=dict(name='신설함체',type='hamche')),dict(id='K',role='기설',row=dict(name='기설함체',type='hamche'))]
        cables=[dict(id='n1',role='신설'),dict(id='n2',role='신설'),dict(id='o',role='기설')]
        cores={'n1':[dict(n=1,a='P1',ph=['1차']),dict(n=2,a='P2',ph=['1차'])],'n2':[dict(n=1,a='P1',ph=['1차'])],'o':[dict(n=2,a='P2',ph=['1차'])]}
        spl=dict(before={},after={'S':[['n1',1,'n2',1,'P1'],['n1',2,'o',2,'P2']],'K':[['n2',1,'n1',1,'P1']]})
        T=W.work_tally(nodes,cables,cores,spl,{})
        by={n['name']:n for n in T['nodes']}
        self.assertEqual((by['신설함체']['prep'],by['신설함체']['cores']),(1,1),by['신설함체'])
        self.assertEqual((by['기설함체']['prep'],by['기설함체']['cores']),(1,0),'V393: new-new at an old node is prep too')
        self.assertEqual((T['prep'],T['total']),(1,1))
        self.assertEqual(T['phases'][0]['prep'],1)
        print('PASS prep cores = new-new joins at any node, counted apart')

    def test_prefs_check_saved(self):
        app=code['App']
        src=Path(__file__).resolve().parents[1].joinpath('app','telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("key=='tally_check'",src)
        page=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("['tally','작업집계'","function tallyPanel()","tally_check:{drawing"):self.assertIn(needle,page)
        print('PASS prefs tally_check + page tab present')

    def test_browser_tab(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: tally tab + node panel box, check toggles and saves to prefs')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true,value:{}};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.waitForTimeout(300);
  await pg.evaluate(()=>{setView('after');sel={kind:null,id:null};sideTab='tally';renderSide()});
  await pg.waitForSelector('#tallyBox',{timeout:5000});
  let t=await pg.innerText('#tallyBox');
  check(t.includes('함체 가')&&t.includes('2코어'),'node row: '+t.slice(0,800));
  const k=await pg.$('[data-tk]');check(k,'check chip');
  await k.click();await pg.waitForTimeout(200);
  t=await pg.innerText('#tallyBox');check(t.includes('✅'),'checked: '+t.slice(0,800));
  const c=calls.find(x=>x[0]==='prefs'&&x[1]&&x[1].set&&x[1].set.tally_check);check(c&&c[1].set.tally_check.on===true,'prefs call '+JSON.stringify(calls.slice(-3)));
  // V376: 함체 누르면 함체 창에도 작업집계
  await pg.evaluate(()=>{const n=Object.values(N).find(x=>x.name==='함체 가');select('node',n.id)});
  await pg.waitForSelector('#nodeMore',{timeout:5000});await pg.evaluate(()=>{nodeMoreOpen=true;document.getElementById('nodeMore').open=true});/* V501: 함체 창 「더보기」 안 */
  await pg.waitForSelector('#ntBox',{timeout:5000});
  t=await pg.innerText('#ntBox');check(t.includes('작업집계')&&t.includes('2코어')&&t.includes('C1'),'node box: '+t.slice(0,600));
  check(t.includes('✅'),'node box shows check from tab: '+t.slice(0,300));
  await pg.click('[data-ntk]');await pg.waitForTimeout(200);
  t=await pg.innerText('#ntBox');check(!t.includes('✅'),'node box uncheck: '+t.slice(0,300));
  await pg.click('#ntAll');await pg.waitForSelector('#tallyBox',{timeout:5000});
  // V379: 후도면 지도 배지 + 현황 줄
  check(await pg.evaluate(()=>view==='after'&&document.querySelectorAll('g.tally-badge').length===1),'after map tally badge');
  const dl=await pg.$('#dashTally');check(dl,'after dash tally line');check((await dl.innerText()).includes('작업 코어'),'dash line text');
  await pg.evaluate(()=>{setView('before')});check(await pg.evaluate(()=>document.querySelectorAll('g.tally-badge').length===0),'no badge in before view');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
