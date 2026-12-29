"""V604: a phase given on one number goes along the core's whole path (also through other core IDs spliced to it);
another phase on the same path is never overwritten -> 차수 충돌 list, resolved as 「두 번 작업」 or 「N차만 (오류)」."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp

P1,P2='1차작업','2차작업'


class PhasePathConflictTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'p.sqlite3')
        a=s.add_node('MDF',0,0);self.j=j=s.add_node('J',240,0);x=s.add_node('X',480,0)
        self.f=s.add_cable(a,j,'F','12C','기설');self.d=s.add_cable(j,x,'D','12C','기설')
        # A-1 (cable F #1) spliced at J to B-1 (cable D #4): one fiber path, two core IDs
        s.update_core(self.f,1,('A-1','F','normal','','on'));s.update_core(self.d,4,('B-1','D','normal','','on'))
        self.join(j,(self.f,1),(self.d,4))
        s.update_core(self.f,2,('C-2','F','normal','','on'))
    def tearDown(self):self.s.close();self.temp.cleanup()

    def join(self,node,a,b):
        # field drawings join different core IDs (현장 연결); the gis Store.connect refuses that, so write the splice row
        self.s.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,a[0],a[1],b[0],b[1]));self.s.conn.commit()

    def names(self,cid):return wf.phase_names(self.s,{'core_id':cid})

    def test_core_phase_goes_along_path_and_moves_with_changes(self):
        s=self.s
        msg=wf.set_core_phase_path(s,['A-1'],P1)
        self.assertEqual(self.names('A-1'),[P1]);self.assertEqual(self.names('B-1'),[P1])
        self.assertIn('경로 케이블 2개',msg);self.assertIn('이어진 다른 코어 1개',msg);self.assertNotIn('충돌',msg)
        self.assertEqual(self.names('C-2'),[])
        # changing / clearing on the other end moves the auto-given part too
        wf.set_core_phase_path(s,['A-1'],P2);self.assertEqual(self.names('B-1'),[P2])
        wf.set_core_phase_path(s,['A-1'],'');self.assertEqual(self.names('B-1'),[]);self.assertEqual(self.names('A-1'),[])
        self.assertEqual(wf.phase_conflicts(s),{'items':[],'fills':[]})
        print('PASS core phase on one end goes along the whole path')

    def test_clash_is_listed_not_overwritten_then_resolved(self):
        s=self.s
        wf.set_core_phase(s,['B-1'],P2)  # user gave the far end 2차 by hand
        msg=wf.set_core_phase_path(s,['A-1'],P1)
        self.assertIn('차수 충돌 1개',msg);self.assertEqual(self.names('B-1'),[P2]);self.assertEqual(self.names('A-1'),[P1])
        conf=wf.phase_conflicts(s);self.assertEqual(len(conf['items']),1)
        it=conf['items'][0];self.assertEqual(it['ids'],['A-1','B-1']);self.assertEqual(it['names'],[P1,P2])
        self.assertEqual(it['short'],['1차','2차']);self.assertEqual(it['cables'],2)
        # 「두 번 작업」: both phases on every core of the path -> no longer a conflict
        out=wf.phase_conflict_resolve(s,it['ids'],it['names'])
        self.assertIn('두 번 작업',out);self.assertEqual(self.names('A-1'),[P1,P2]);self.assertEqual(self.names('B-1'),[P1,P2])
        self.assertEqual(wf.phase_conflicts(s)['items'],[])
        s.undo();self.assertEqual(len(wf.phase_conflicts(s)['items']),1)
        # 「2차만 (오류)」
        wf.phase_conflict_resolve(s,it['ids'],[P2])
        self.assertEqual(self.names('A-1'),[P2]);self.assertEqual(self.names('B-1'),[P2]);self.assertEqual(wf.phase_conflicts(s)['items'],[])
        with self.assertRaises(ValueError):wf.phase_conflict_resolve(s,it['ids'],['없는차수'])
        print('PASS clash kept and listed; two-works or one-phase resolves it')

    def test_two_cable_phases_on_one_core_is_a_conflict(self):
        s=self.s
        wf.set_cable_phase_path(s,self.f,P1);self.assertEqual(self.names('B-1'),[P1])  # via the splice (auto)
        msg=wf.set_cable_phase_path(s,self.d,P2)
        # B-1 was auto-given 1차 by cable F -> it now follows cable D (2차): the path has 1차 and 2차
        self.assertEqual(self.names('B-1'),[P2]);self.assertIn('경로 케이블',msg)
        conf=wf.phase_conflicts(s);self.assertEqual(len(conf['items']),1);self.assertEqual(conf['items'][0]['names'],[P1,P2])
        # same core ID in two cables with different cable phases = conflict too
        s.update_core(self.d,7,('C-2','D','normal','','on'))
        ids=sorted(i for it in wf.phase_conflicts(s)['items'] for i in it['ids'])
        self.assertIn('C-2',ids)
        # own core phase different from its cable phase (hidden before V604) is listed
        wf.phase_conflict_resolve(s,['C-2'],[P1]);wf.phase_conflict_resolve(s,['A-1','B-1'],[P1])
        self.assertEqual(wf.phase_conflicts(s)['items'],[])
        print('PASS different cable phases on one path are listed')

    def test_fill_for_paths_joined_later(self):
        s=self.s
        wf.set_core_phase_path(s,['C-2'],P1)
        s.update_core(self.d,9,('E-9','D','normal','','on'));self.join(self.j,(self.f,2),(self.d,9))  # joined after the phase
        fills=wf.phase_conflicts(s)['fills'];self.assertEqual(len(fills),1);self.assertEqual(fills[0]['ids'],['E-9'])
        self.assertIn('채움',wf.phase_conflict_resolve(s,['E-9'],[P1],'fill'));self.assertEqual(self.names('E-9'),[P1])
        self.assertIn('건너뜀',wf.phase_conflict_resolve(s,['E-9'],[P1],'fill'))
        # auto-filled core follows when the start core changes
        wf.set_core_phase_path(s,['C-2'],P2);self.assertEqual(self.names('E-9'),[P2])
        print('PASS fill for cores joined after the phase was given')

    def test_page_has_conflict_list(self):
        src=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for needle in ('function renderPhConf','phConfBtn','phase_resolve',"op==='core_phase'||op==='cable_phase'||op==='phase_resolve'",'두 번 작업','만 (오류)'):
            self.assertIn(needle,src)
        info=wf.work_view_phase_info(self.s);self.assertIn('conflicts',info)
        pyw=(Path(__file__).resolve().parents[1]/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        for needle in ("op=='phase_resolve'",'set_core_phase_path(store,ids,name)','set_cable_phase_path(store,key,name)'):
            self.assertIn(needle,pyw)
        print('PASS page shows the conflict list and the program saves the choice')

    def test_browser_conflict_panel(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        s=self.s;s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");s.conn.commit()
        wf.set_core_phase(s,['B-1'],P2);wf.set_core_phase_path(s,['A-1'],P1)
        app=FakeApp(s,'before',Path(self.temp.name))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: conflict chip opens the list, buttons send the choice')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const html=fs.readFileSync(path.join(process.argv[2],'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[],sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const n=r.request().url().split('/api/')[1].split('?')[0];if(n==='edit')sent.push(JSON.parse(r.request().postData()||'{}'));
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,result:'두 번 작업으로 확정 (1차+2차)',where:'현장반영'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{try{localStorage.removeItem('workview.phase')}catch(e){}phaseF='';setView('before');renderPhaseBar()});
  const btn=await pg.$('#phConfBtn');check(btn,'conflict chip on the phase bar '+errors.join('|'));
  check((await btn.textContent()).includes('1'),'chip shows count');
  await btn.click();await pg.waitForTimeout(100);
  const txt=await pg.$eval('#phConf',e=>e.textContent);
  check(txt.includes('A-1')&&txt.includes('B-1')&&txt.includes('두 번 작업 (1차+2차)')&&txt.includes('1차만 (오류)')&&txt.includes('2차만 (오류)'),'panel text: '+txt);
  await pg.click('#phConf [data-pcset="0|1"]');await pg.waitForTimeout(200);
  check(sent.length&&sent[0].op==='phase_resolve'&&JSON.stringify(sent[0].names)==='["2차작업"]'&&sent[0].ids.join()==='A-1,B-1','sent: '+JSON.stringify(sent));
  await pg.evaluate(()=>{phConfOpen=true;renderPhConf()});await pg.keyboard.press('Escape');await pg.waitForTimeout(50);
  check(!(await pg.$('#phConf')),'Esc closes the list');
  check(!errors.length,'page errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=2)
