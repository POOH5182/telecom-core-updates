"""V420 (user 2026-12-24): 후도면 불일치정리에서 1번 내역 / 2번 내역 / 제3의 내역 중 골라서 맞추기
+ 수정했으면 「내역 수정」으로 따로 남기기.

- 줄마다 ① 국사 쪽 끝 값 (RN/가입자 반대쪽, 아니면 MDF/FDF/OFD/국사 이름 쪽) · ② 반대쪽 끝 값,
  가운데 다른 값은 따로. 방향을 모르면 (갈라짐 / 국사 쪽 없음) 줄에 이유를 보여줌
- 여러 경로 체크 -> ①/②/③ 미리보기 -> 한 번에 맞춤 = Ctrl+Z 한 번
- 맞춘 칸 = 「내역 수정」 기록 (처음 값, 바꾼 값, 언제, 누가, 어떻게), Ctrl+Z 하면 기록도 없어짐
- 맞춰도 불일치정리에서 저절로 안 빠짐 (정리완료 따로)
Prints ASCII only."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['App'].__init__.__globals__['workflow']


def put(store,cable,n,cid,det=''):
    store.conn.execute('UPDATE cores SET core_id=?,detail=? WHERE cable_id=? AND core_index=?',(cid,det,cable,n))


def splice(store,node,a,b):
    x,y=sorted([a,b]);store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(node,*x,*y))


def val(store,cable,n):
    r=store.core(cable,n);return (str(r['core_id'] or ''),str(r['detail'] or ''))


class MmPickAlignTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        # RN at the left end, MDF at the right end: ① (국사 쪽) must still be the MDF side
        self.e=e=b.add_node('RN-1',0,0,'rn');self.a=a=b.add_node('A',400,0);self.bn=bn=b.add_node('B',800,0);m=b.add_node('국사 MDF',1200,0)
        self.t=b.add_cable(e,a,'T','12C','기설');self.r=b.add_cable(a,bn,'R','12C','철거');self.k=b.add_cable(bn,m,'K','12C','기설')
        for n in range(1,4):
            for c in (self.t,self.r,self.k):put(b,c,n,f'X{n}',f'd{n}')
            splice(b,a,(self.t,n),(self.r,n));splice(b,bn,(self.r,n),(self.k,n))
        b.conn.execute("UPDATE cores SET signal='on'")
        b.conn.commit();b.close()
        shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        f=code['Store'](self.folder/'after.sqlite3')
        f.conn.execute("DELETE FROM splices WHERE cable1_id=? OR cable2_id=?",(self.r,self.r))
        self.nw=nw=f.add_cable(a,bn,'N','12C','신설')
        for n in range(1,4):splice(f,a,(self.t,n),(nw,n));splice(f,bn,(nw,n),(self.k,n))
        put(f,self.t,1,'X1','rn-side');put(f,nw,1,'MID1','middle');put(f,self.k,1,'X1','office-side')   # 3 values
        put(f,self.t,2,'Y2','rn2');put(f,nw,2,'X2','d2');put(f,self.k,2,'X2','d2')                     # ID differs
        put(f,nw,3,'X3','d3')                                                                         # same
        f.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");f.conn.commit();f.close()
        self.before=code['Store'](self.folder/'before.sqlite3')
        W.work_view_confirm_set(self.before,['X1','X2','X3'],True);self.before.conn.commit()
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def after(self):return code['Store'](self.folder/'after.sqlite3')

    def sides(self,store,slot):
        g=W._wv_graph(store,True);return W.work_view_mm_sides(g,W._wv_comp(g,[slot]))

    def test_sides(self):
        f=self.after()
        try:
            s=self.sides(f,(self.nw,1))
            self.assertTrue(s['known'],s);self.assertEqual((s['n1'],s['n2']),('국사 MDF','RN-1'))
            self.assertEqual(s['v1'],['X1','office-side']);self.assertEqual(s['v2'],['X1','rn-side']);self.assertEqual(s['mid'],[['MID1','middle']])
            self.assertEqual(s['order'][0],[self.k,1]);self.assertEqual(s['order'][-1],[self.t,1])
            # no RN / office name: direction unknown, said so
            f.conn.execute("UPDATE nodes SET type='hamche' WHERE id=?",(self.e,));f.conn.execute("UPDATE nodes SET name='C' WHERE name='국사 MDF'")
            s=self.sides(f,(self.nw,1));self.assertFalse(s['known']);self.assertIn('국사 쪽',s['why'])
            self.assertEqual({tuple(s['v1']),tuple(s['v2'])},{('X1','office-side'),('X1','rn-side')})
            # branch: a third cable joined to the same number -> unknown, path not linear
            f.conn.execute("UPDATE nodes SET type='rn' WHERE id=?",(self.e,))
            x=f.add_cable(self.a,self.e,'Z','12C','기설');put(f,x,1,'Z1','branch');splice(f,self.a,(self.nw,1),(x,1))
            s=self.sides(f,(self.nw,1));self.assertFalse(s['known']);self.assertIn('갈라',s['why'])
        finally:f.close()
        print('PASS sides: 1 = office end, 2 = RN end, middle values apart; unknown direction says why')

    def test_status_rows(self):
        f=self.after()
        try:
            during=dict(rows=[dict(id=f'X{n}',bstate='done',bsig='ready',cable=self.r,n=n,detail=f'd{n}') for n in (1,2,3)])
            st=W.work_view_after_status(self.before,f,during);mm={x['id']:x for x in st['mmrows']}
        finally:f.close()
        self.assertEqual(sorted(mm),['X1','X2'],mm)
        g=mm['X1'];self.assertEqual((g['n1'],g['n2'],g['known']),('국사 MDF','RN-1',True))
        self.assertEqual(g['v1'],['X1','office-side']);self.assertEqual(g['vmid'],[['MID1','middle']]);self.assertEqual(g['edited'],0)
        self.assertEqual(g['slots'][0][:2],[self.k,1],'slots listed from the office end')
        self.assertEqual(mm['X2']['v2'],['Y2','rn2'])
        print('PASS status rows carry 1/2 values, end names and path order')

    def test_bulk_apply_record_undo(self):
        items=[dict(cable=self.nw,n=1,id='X1',detail='office-side',n1='국사 MDF',n2='RN-1'),dict(cable=self.nw,n=2,id='Y2',detail='rn2')]
        r=self.app.work_view_edit(dict(op='path_align_many',view='after',how='bulk',items=items));self.assertTrue(r.get('ok'),r)
        self.assertIn('2',r['result'])
        f=self.after()
        try:
            for c in (self.t,self.nw,self.k):self.assertEqual(val(f,c,1),('X1','office-side'));self.assertEqual(val(f,c,2),('Y2','rn2'))
            ed=W.work_view_detail_edits(f);marks=W.work_view_edit_marks(f)
            self.assertEqual(len(ed['log']),2);lg=ed['log'][0]
            self.assertEqual(lg['how'],'bulk');self.assertTrue(lg['who']);self.assertEqual(lg['a'],['X1','office-side'])
            self.assertIn(['MID1','middle'],lg['old']);self.assertIn(['X1','rn-side'],lg['old'])
            self.assertEqual(sorted(tuple(x) for x in lg['slots']),sorted([(self.nw,1),(self.t,1)]),'only numbers that changed')
            self.assertEqual(marks[f'{self.t}#1']['b'],['X1','rn-side']);self.assertNotIn(f'{self.k}#1',marks)
            self.assertEqual(marks[f'{self.nw}#2']['b'],['X2','d2'])
            touched={(str(x[0]),int(x[1])) for x in W.work_view_after_mm(f)['slots']}
            self.assertIn((self.nw,1),touched,'aligned paths stay in the list until mm-done')
        finally:f.close()
        self.app.work_view_history({'view':'after'})
        f=self.after()
        try:
            self.assertEqual(val(f,self.nw,1),('MID1','middle'));self.assertEqual(val(f,self.t,2),('Y2','rn2'));self.assertEqual(val(f,self.k,2),('X2','d2'))
            self.assertEqual(W.work_view_detail_edits(f)['log'],[],'one Ctrl+Z takes the record away too');self.assertEqual(W.work_view_edit_marks(f),{})
        finally:f.close()
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='path_align_many',view='after',items=[]))
        print('PASS bulk align: all paths, edit record with before/after/who, one undo removes values and record')

    def test_single_records_and_keeps_first(self):
        r=self.app.work_view_edit(dict(op='path_align',view='after',cable=self.nw,n=1,id='X1',detail='typed',how='typed'));self.assertTrue(r.get('ok'),r)
        r=self.app.work_view_edit(dict(op='path_align',view='after',cable=self.nw,n=1,id='X1',detail='typed2'));self.assertTrue(r.get('ok'),r)
        f=self.after()
        try:
            m=W.work_view_edit_marks(f)[f'{self.nw}#1']
            self.assertEqual(m['b'],['MID1','middle'],'first value kept');self.assertEqual(m['a'],['X1','typed2']);self.assertEqual(m['now'],['X1','typed2'])
            self.assertEqual(len(W.work_view_detail_edits(f)['log']),2)
        finally:f.close()
        scene=self.app.work_view_scene();mm=scene['mismatch']
        self.assertIn(f'{self.nw}#1',mm['edits']['after']);self.assertEqual(mm['elog'][0]['a'],['X1','typed2'],'newest first')
        print('PASS single align records too; first value kept; scene has marks and log')

    def test_page_parts(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function mmRow','function mmActsSides','function mmHeadBar','function mmPrevBox','function edRow','function bindMmBulk',"op:'path_align_many'",'✎ 내역 수정',"'a:ed'",'data-mmck','id="mmPrevGo"'):
            self.assertIn(mark,page,mark)
        print('PASS page has pick/bulk/preview/edit-log parts')

    def test_js_syntax(self):
        import re
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        page=self.app.work_view_text(live='T')
        js=self.folder/'p.js';js.write_text('\n'.join(re.findall(r'<script>(.*?)</script>',page,re.S)),encoding='utf-8')
        res=subprocess.run([node,'--check',str(js)],capture_output=True,text=True)
        self.assertEqual(res.returncode,0,res.stderr[-800:])
        print('PASS page script parses')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        scene=self.app.work_view_scene();g=scene['afterst']
        self.assertGreaterEqual(g['mm'],2,g.get('mmrows'))
        page=self.app.work_view_text(live='T')
        r0=self.app.work_view_edit(dict(op='path_align',view='after',cable=self.nw,n=1,id='X1',detail='office-side',how='pick'));self.assertTrue(r0.get('ok'))
        done=self.app.work_view_scene()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'scene.json').write_text(json.dumps(scene,ensure_ascii=False),encoding='utf-8')
            (d/'answer.json').write_text(json.dumps({'ok':True,'scene':done,'result':'ok','where':'after'},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('MMPICK_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['MMPICK_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: rows show 1/2, bulk preview then one edit, row pick sends how, edit log list')


class BeforeDoneNotMovedTests(unittest.TestCase):
    """V429 (user: 전도면에서 완료로 넘어간 내역다름 코어는 후도면 불일치정리에 나와야 함): listed before the core is
    moved to a new cable in the after drawing; values from the before ends; the pick goes to the after cells only;
    OFF cores stay out; mm-done keeps it out unless the after cells differ again."""
    def setUp(self):
        from check_er_test_drawing import LiveApp
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        res=W.build_er_test_drawing(code['Store'],self.folder/'made','er')
        (self.folder/'before.sqlite3').write_bytes(Path(res['path']).read_bytes())
        self.store=code['Store'](self.folder/'before.sqlite3');self.app=LiveApp(self.store,'before',self.folder)
        self.C={str(r[1]):str(r[0]) for r in self.store.conn.execute('SELECT id,cable_id FROM cables')}
        self.N={str(r[1]).split(' ')[0]:str(r[0]) for r in self.store.conn.execute('SELECT id,name FROM nodes')}

    def tearDown(self):
        self.store.close();self.temp.cleanup()

    def ed(self,**p):
        r=self.app.work_view_edit(p);self.assertTrue(r.get('ok'),(p,r));return r

    def af(self):
        s=self.app.work_view_scene();return s.get('value',s)['afterst']

    def test_listed_before_move(self):
        self.ed(op='core_confirm',view='before',keys=['ER-02','ER-06','ER-10'],on=True)
        af=self.af();ids=[m['id'] for m in af['mmrows']]
        self.assertEqual(ids,['ER-02'],'done + different detail listed at once; OFF (06, 10) left out')
        self.assertEqual(af['mm'],len(af['mmrows']))
        m=af['mmrows'][0];self.assertTrue(m['pre']);self.assertTrue(m['known']);self.assertTrue(m['n1'].startswith('함체1'))
        self.assertIn('코끼리',m['v1'][1]);self.assertIn('고양이',m['v2'][1])  # V430: 함체1 end elephant, far end cat
        self.ed(op='path_align_many',view='after',how='2',items=[dict(cable=m['cable'],n=m['n'],id=m['v2'][0],detail=m['v2'][1],slots=m['targets'])])
        a=code['Store'](self.folder/'after.sqlite3')
        try:
            for c in ('K-12','K-34'):self.assertEqual(a.core(self.C[c],2)['detail'],m['v2'][1],c)
            self.assertTrue(W.work_view_detail_edits(a)['log'])
        finally:a.close()
        self.assertIn('코끼리',self.store.core(self.C['K-12'],2)['detail'],'before survey value kept')
        m=self.af()['mmrows'][0];self.assertEqual(m['id'],'ER-02');self.assertTrue(m['same'],'stays until mm-done')
        self.ed(op='after_mm_done',view='after',key=m['key'],on=True,snap=m['snap'],slots=[])
        self.assertEqual(self.af()['mm'],0)
        self.ed(op='cable_add',view='during',a=self.N['함체2'],b=self.N['함체3'],status='신설',spec='36C',cable_id='K-23N')
        self.assertNotIn('ER-02',[x['id'] for x in self.af()['mmrows']],'moving after mm-done does not bring it back')
        print('PASS before-done mismatch listed before the move, OFF left out, pick written to after only, done sticks')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const answer=fs.readFileSync(path.join(dir,'answer.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:2});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='edit'){edits.push(JSON.parse(req.postData()||'{}'));body=answer}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('after')});
  await pg.click('#dash [data-kpi="a:mm"]');
  const rows=await pg.$$('#dash .mm-row');check(rows.length===2,'two mm rows: '+rows.length+' '+errors.join('|'));
  const t0=await pg.$eval('#dash .wc-list',e=>e.textContent);
  check(t0.includes('국사 MDF')&&t0.includes('RN-1')&&t0.includes('office-side')&&t0.includes('rn-side'),'row shows both ends: '+t0.slice(0,300));
  // bulk: check both, press 1, preview, apply
  for(let i=0;i<2;i++){const c=(await pg.$$('#dash [data-mmck]'))[i];await c.click();await pg.waitForTimeout(50)}
  check((await pg.$$('#dash [data-mmck]:checked')).length===2,'both checked after re-render');
  await pg.click('#dash [data-mmb="1"]');check(await pg.$('#mmPrevGo'),'preview shown');check(edits.length===0,'preview sends nothing');
  const pv=await pg.$eval('.mm-prev',e=>e.textContent);check(pv.includes('office-side')&&pv.includes('2개'),'preview text: '+pv.slice(0,300));
  await pg.screenshot({path:path.join(dir,'shot-mm-preview.png')});
  await pg.click('#mmPrevGo');await pg.waitForTimeout(300);
  check(edits.length===1&&edits[0].op==='path_align_many'&&edits[0].items.length===2&&edits[0].view==='after','bulk edit: '+JSON.stringify(edits).slice(0,400));
  check(edits[0].items.some(x=>x.id==='X1'&&x.detail==='office-side'),'item 1 uses office value: '+JSON.stringify(edits[0].items));
  check(edits[0].items.some(x=>x.id==='X2'&&x.detail==='d2'),'item 2 uses office value: '+JSON.stringify(edits[0].items));
  // after the answer: page shows the edit mark and the record list
  await pg.evaluate(()=>{setView('after')});
  if(!(await pg.$('#mmEdSw')))await pg.click('#dash [data-kpi="a:mm"]');
  const t1=await pg.$eval('#dash .kpi-list',e=>e.textContent);check(t1.includes('내역 수정'),'edit mark in list: '+t1.slice(0,300));
  // row pick: 2 button
  const r1=await pg.$$('#dash .mm-row [data-kl]');await r1[0].click();
  check(await pg.$('#klAct [data-mmw="1"]')&&await pg.$('#klAct [data-mmw="2"]')&&await pg.$('#mmGo'),'1/2/typed buttons');
  await pg.screenshot({path:path.join(dir,'shot-mm-row.png')});
  await pg.click('#klAct [data-mmw="2"]');await pg.waitForTimeout(300);
  const l=edits[edits.length-1];check(l.op==='path_align'&&l.how&&l.how.includes('②'),'row pick edit: '+JSON.stringify(l));
  if(!(await pg.$('#mmEdSw')))await pg.click('#dash [data-kpi="a:mm"]');
  await pg.click('#mmEdSw');const t2=await pg.$eval('#dash .kpi-list',e=>e.textContent);
  check(t2.includes('수정 기록')&&t2.includes('office-side')&&t2.includes('pick'),'edit log list: '+t2.slice(0,300));
  const er=await pg.$$('#dash [data-kl]');check(er.length>=1,'log rows');await er[0].click();
  const ea=await pg.$eval('#klAct',e=>e.textContent);check(ea.includes('전')&&ea.includes('후'),'log detail: '+ea);
  await pg.screenshot({path:path.join(dir,'shot-mm-log.png')});
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main()
