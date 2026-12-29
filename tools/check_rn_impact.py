"""V464 상위 RN 연동 + 불통 영향 가입자 (user 2026-12-26).

User: 3차 RN 상위인 2차 RN IN 포트가 불통되면 3차 RN도 불통. 3차에서 2차를 연동하거나 2차 IN 코어를
연결해서, 실시간으로 작업하는 곳을 체크해 어떤 곳(RN·가입자)이 영향 가는지 보고 싶다.
- 상위 RN: 자동(IN 코어ID = 다른 RN 분배 포트), 직접 연동(도면의 다른 RN), 상위 IN 코어ID(도면에 2차 없음)
- 케이블·시설이 끊기면 불통되는 RN(전체/포트 일부)과 가입자 (상위 RN 불통이면 아래도)
- 작업 중 표시 (전도면 workflow_state, Ctrl+Z 한 번) + 지도 배지 + 요약 탭
(테스트 데이터는 모두 지어낸 값) Prints stay ASCII (Windows console)."""
import shutil
import subprocess
import tempfile
import unittest
import json
from pathlib import Path

from check_field_survey import code
from check_main_turn_allocation import Base,copy_after,join
from check_work_views import FakeApp,put

W=code['App'].__init__.__globals__['workflow']


class ImpactApp(FakeApp):
    work_view_rn_impact=code['App'].work_view_rn_impact
    work_view_rn_ports=code['App'].work_view_rn_ports


class Fixture(Base):
    """MDF -K1- A -K2- R2(2차 1-8:4) -K3- R3(3차 1:4) -K4- S(가입자)
    A -K5- R3B(3차, 위 RN 없음 · 상위 IN 코어 직접). R9 = 따로 있는 RN (불통 안 됨).
    F-IN: K1#1-K2#1 -> R2 IN. S-31: R2 M_P1 = K3#1 = R3 IN. P-1: R3 U_P1 = K4#1. S-99: K5#2 = R3B IN."""
    def setUp(self):
        super().setUp();b=self.before
        self.mdf=b.add_node('MDF',0,0);self.na=b.add_node('A',300,0);self.r2=b.add_node('R2',600,0,'rn')
        self.r3=b.add_node('R3',900,0,'rn');self.s=b.add_node('S',1200,0,'sub');self.r3b=b.add_node('R3B',300,300,'rn');self.r9=b.add_node('R9',900,300,'rn')
        self.k1=b.add_cable(self.mdf,self.na,'K1','12C','기설');self.k2=b.add_cable(self.na,self.r2,'K2','12C','기설')
        self.k3=b.add_cable(self.r2,self.r3,'K3','12C','기설');self.k4=b.add_cable(self.r3,self.s,'K4','12C','기설')
        self.k5=b.add_cable(self.na,self.r3b,'K5','12C','기설')
        put(b,self.k1,1,'F-IN');put(b,self.k2,1,'F-IN');join(b,self.na,(self.k1,1),(self.k2,1))
        put(b,self.k3,1,'S-31');put(b,self.k4,1,'P-1');put(b,self.k1,2,'S-99');put(b,self.k5,2,'S-99');join(b,self.na,(self.k1,2),(self.k5,2))
        b.conn.commit()
        W.rn_ports_apply(b,self.r2,'I_P1\t사용\tF-IN\tMDF~R2(1-8:4RN)\t\nM_P1\t사용\tS-31\tR2~R3\t','1-8:4')
        W.rn_ports_apply(b,self.r3,'I_P1\t사용\tS-31\tR2~R3(1:4RN)\t\nU_P1\t사용\tP-1\tR3~S\t가나다 / 500000000001 / 어느시 1\nU_P2\t사용\tP-2\tR3~집2\t라마바 / 500000000002 / 어느시 2','1:4')
        W.rn_ports_apply(b,self.r3b,'I_P1\t사용\tS-99\tMDF~R3B(1:4RN)\t\nU_P1\t사용\tP-9\tR3B~집9\t사아자 / 500000000009 / 어느시 9','1:4')
        W.rn_ports_apply(b,self.r9,'I_P1\t사용\tZ-1\tX~R9(1:4RN)\t\nU_P1\t사용\tZ-2\tR9~집\t','1:4')
        b.conn.commit()
        copy_after(self.folder,b)
        self.app=ImpactApp(b,'before',self.folder)

    def imp(self,cables=(),nodes=()):
        v=W.rn_impact(self.before,cables,nodes)
        return v,{r['name']:r for r in v['rns']}


class ImpactLogic(Fixture):
    def test_ports_joined(self):
        self.assertTrue(W.rn_port_path_end(self.before,self.r2,1)[0] in ('ok','stop'),'R2 IN joined to K2')
        self.assertEqual(W.rn_levels(self.before)[self.r3]['level'],3)
        print('PASS fixture: RN ports joined, R3 is 3rd level under R2')

    def test_feeder_cable_hits_whole_chain(self):
        v,by=self.imp(cables=[self.k1])
        self.assertEqual(by['R2']['kind'],'all');self.assertIn('IN',by['R2']['why'][0])
        self.assertEqual(by['R3']['kind'],'all');self.assertIn('R2',by['R3']['why'][0],'child of the dead 2nd RN')
        self.assertNotIn('R9',by)
        self.assertEqual(by['R3']['subs'],2);self.assertEqual({p['name'] for p in by['R3']['ports']},{'가나다','라마바'})
        self.assertEqual(by['R3']['ports'][0]['disp'],'P1')
        # R3B: own IN S-99 also on K1 (core 2)
        self.assertEqual(by['R3B']['kind'],'all')
        self.assertEqual(v['subs'],3);self.assertEqual(v['rn_count'],3)
        print('PASS feeder cable cut: 2nd RN + its 3rd RN (auto by core ID) + other RN on same cable, subscribers listed')

    def test_branch_cable_only_lower(self):
        v,by=self.imp(cables=[self.k3])
        self.assertEqual(set(by),{'R3'},by.keys());self.assertEqual(by['R3']['kind'],'all')
        print('PASS 2nd->3rd cable cut: only the 3rd RN, not the 2nd')

    def test_drop_cable_ports_only(self):
        v,by=self.imp(cables=[self.k4])
        self.assertEqual(set(by),{'R3'});self.assertEqual(by['R3']['kind'],'ports')
        self.assertEqual([p['port'] for p in by['R3']['ports']],['U_P1']);self.assertEqual(v['subs'],1);self.assertEqual(v['rn_count'],0)
        print('PASS subscriber cable cut: only that port subscriber (RN partly)')

    def test_node_work_hits(self):
        v,by=self.imp(nodes=[self.r2])
        self.assertEqual(by['R2']['why'][0],'이 RN 자체를 작업');self.assertEqual(by['R3']['kind'],'all')
        v,by=self.imp(nodes=[self.na])
        self.assertEqual(set(x for x in by if by[x]['kind']=='all'),{'R2','R3','R3B'})
        print('PASS node work: RN itself or a closure the feeders pass')

    def test_manual_upper_core(self):
        # R3B moved off K1: give its IN a different ID, then link the 2nd RN IN core by hand
        b=self.before;b.conn.execute("UPDATE cores SET core_id='Q-1' WHERE cable_id=? AND core_index=2",(self.k1,))
        b.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(self.na,self.k5,self.k5));b.conn.commit()
        v,by=self.imp(cables=[self.k1]);self.assertNotIn('R3B',by)
        with b.action('상위 RN'):txt=W.rn_upper_set(b,self.r3b,'','F-IN')
        self.assertIn('F-IN',txt)
        v,by=self.imp(cables=[self.k1]);self.assertEqual(by['R3B']['kind'],'all');self.assertIn('상위 RN IN 코어 F-IN',by['R3B']['why'][0])
        with self.assertRaises(ValueError):W.rn_upper_set(b,self.r3b,'','S-99')  # own IN
        print('PASS upper IN core typed by hand (2nd RN not in drawing) -> hit when that core is cut')

    def test_manual_link_and_cycle(self):
        b=self.before
        with b.action('상위 RN'):W.rn_upper_set(b,self.r9,self.r3b,'')
        lv=W.rn_levels(b)[self.r9];self.assertEqual(lv['level'],4);self.assertIn('직접',lv['why'])
        v,by=self.imp(cables=[self.k5]);self.assertEqual(by['R9']['kind'],'all');self.assertIn('R3B',by['R9']['why'][0])
        with self.assertRaises(ValueError):W.rn_upper_set(b,self.r3b,self.r9,'')  # cycle
        with self.assertRaises(ValueError):W.rn_upper_set(b,self.r9,self.r9,'')
        info=W.rn_upper_info(b,self.r3b);self.assertEqual([k['name'] for k in info['children']],['R9'])
        info=W.rn_upper_info(b,self.r3);self.assertEqual(info['auto']['name'],'R2');self.assertEqual(info['auto']['port'],'M_P1')
        with b.action('상위 RN'):W.rn_upper_set(b,self.r9,'','')
        self.assertFalse(W.rn_upper_info(b,self.r9)['manual']['node'])
        print('PASS link to an RN in the drawing: level/why, chain impact, cycle blocked, clear')

    def test_tsv(self):
        v,_=self.imp(cables=[self.k1]);t=W.rn_impact_tsv(v)
        self.assertTrue(t.startswith('RN\t차수\t영향'));self.assertIn('가나다',t);self.assertIn('\r\n',t)
        print('PASS excel copy rows')


class ImpactApi(Fixture):
    def test_marks_scene_undo(self):
        r=self.e(op='rn_work',view='before',what='cable',id=self.k3,on=True);self.assertTrue(r['ok'],r)
        sc=self.app.work_view_live_scene()['rnimp']
        self.assertEqual(sc['marks']['cables'],[self.k3]);self.assertEqual(sc['hit'][self.r3]['kind'],'all');self.assertEqual(sc['subs'],2)
        v=self.app.work_view_rn_impact({'marks':True})['value'];self.assertEqual(v['marks'][0]['name'],'K3');self.assertEqual(v['subs'],2)
        with self.assertRaises(ValueError):self.e(op='rn_work',view='before',what='cable',id=self.k3,on=True)
        # V465: 작업 중 표시 = 실시간 작업 상태 (후도면에 저장) -> Ctrl+Z도 후도면
        self.assertEqual(self.app.work_view_live_scene()['livew']['items'][0]['key'],'cable:'+self.k3)
        self.app.work_view_history({'view':'after'})
        self.assertEqual(self.app.work_view_live_scene()['rnimp']['marks']['cables'],[])
        self.e(op='rn_work',view='before',what='node',id=self.na,on=True);self.e(op='rn_work',view='before',what='clear',id='',on=False)
        self.assertEqual(self.app.work_view_live_scene()['rnimp']['marks'],dict(cables=[],nodes=[]))
        print('PASS work marks: saved, scene hit/subs, duplicate blocked, Ctrl+Z, clear all')

    def test_upper_edit_both_drawings(self):
        r=self.e(op='rn_upper',view='before',node=self.r9,upper=self.r2,core='');self.assertTrue(r['ok'],r)
        a=self.after()
        try:self.assertEqual(W.rn_upper_raw(a.node(self.r9))['node'],self.r2,'mirrored to after')
        finally:a.close()
        v=self.app.work_view_rn_ports({'view':'before','node':self.r9})['value']
        self.assertEqual(v['upper']['manual']['name'],'R2')
        v=self.app.work_view_rn_impact({'cables':[self.k2]})['value'];self.assertIn('R9',[x['name'] for x in v['rns']]);self.assertEqual(v['basis'],'전도면')
        self.app.work_view_history({'view':'before'})
        self.assertFalse(W.rn_upper_raw(self.before.node(self.r9))['node'])
        print('PASS rn_upper edit: before+after, shown in RN panel data, impact read, Ctrl+Z')

    def test_page_marks(self):
        page=self.app.work_view_text(live='T')
        for mark in ("['impact','불통 영향'","function impBox(","function rnUpBox(","'rn_upper'","'rn_work'","api('rn_impact'",'imp-ring','⚡ 불통','🚧 작업 중으로 표시','상위 RN 정하기','imp-work'):
            self.assertIn(mark,page,mark)
        print('PASS page: upper RN box, impact box, tab, map marks')


class ImpactBrowser(Fixture):
    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        self.e(op='rn_work',view='before',what='cable',id=self.k1,on=True)
        imp=self.app.work_view_rn_impact({'cables':[self.k1]});ports=self.app.work_view_rn_ports({'view':'before','node':self.r3})
        marks=self.app.work_view_rn_impact({'marks':True})
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'data.json').write_text(json.dumps(dict(imp=imp,ports=ports,marks=marks,k1=self.k1,r3=self.r3,r2=self.r2),ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: cable impact box + ring, RN upper box, impact tab, map badges')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const X=JSON.parse(fs.readFileSync(path.join(dir,'data.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url(),b=JSON.parse(r.request().postData()||'{}');let out={ok:true};
    if(u.endsWith('/rn_impact'))out=b.marks?X.marks:b.nodes?{ok:true,value:{rns:[],subs:0,rn_count:0,port_rn:0,tsv:'',basis:'전도면'}}:X.imp;else if(u.endsWith('/rn_ports'))out=X.ports;
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(out)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(150);
  check(await pg.locator('g.rn-imp').count()>=2,'map badges for hit RNs');
  check(await pg.locator('path.imp-work').count()>=1,'work cable band');
  await pg.evaluate(id=>select('cable',id),X.k1);await pg.waitForTimeout(400);
  await pg.evaluate(()=>{const d=document.getElementById('cabMore');if(d)d.open=true});/* V501: 케이블 창 「더보기」 안 */
  check(await pg.isVisible('#side .imp-box'),'impact box in cable panel');
  const sum=await pg.textContent('#impSum');check(/RN 3개 불통/.test(sum)&&/가입자 3명/.test(sum),'summary '+sum);
  check(await pg.locator('circle.imp-ring').count()===3,'rings on 3 RNs');
  check(await pg.$('.title-row #impMark.tg-btn.on'),'marked button (V495 title-row toggle 작업중, colored)');
  await pg.click('#impMore');await pg.waitForTimeout(200);check(/가나다/.test(await pg.textContent('#impList')),'details list');
  await pg.evaluate(id=>select('node',id),X.r3);await pg.waitForTimeout(400);
  check(await pg.locator('circle.imp-ring').count()===0,'old rings cleared on new selection');
  check(/불통되는 RN 없음/.test(await pg.textContent('#impSum')),'node summary');
  const up=await pg.textContent('#side .rn-up');check(/R2/.test(up)&&/자동/.test(up),'upper box '+up);
  await pg.click('#rnUpEdit');await pg.waitForTimeout(150);check(await pg.isVisible('#rnUpPick')&&await pg.isVisible('#rnUpCore'),'upper form');
  await pg.evaluate(()=>{sel={kind:null,id:null};sideTab='impact';draw();renderSide()});await pg.waitForTimeout(400);
  const tab=await pg.textContent('#impBox');check(/K1/.test(tab)&&/가입자 3명/.test(tab),'impact tab '+tab.slice(0,300));
  check(!errors.length,'page errors '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main()
