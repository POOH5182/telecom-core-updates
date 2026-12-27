"""V374 RN 교체 (user 2026-12-22): 기설 RN이 철거되고 신설 RN이 그 자리를 대신함.

- 철거 RN에 「대신하는 신설 RN」 짝 지정 (후도면 workflow_state rn_swap)
- 후도면 점검: 전도면 끝이 기설 RN이던 코어는 신설 RN에 닿으면 완료, 안 닿으면 「RN 교체 미완료」(rn)
- 기설 RN 포트 -> 신설 RN 같은 포트 자동 (신설 RN에 기설 규격 포트), 「다른 포트로」 옮기기, 짝 풀기
- 신설 자동 배치: 철거 구간 끝이 기설 RN이면 신설 RN 같은 포트로 잇기
- 지도: 전+후도면 교체 화살표 (scene rnswap)
(테스트 데이터는 모두 지어낸 값) Prints stay ASCII (Windows console)."""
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


def put(store,cable,n,cid,det='',sig=''):
    store.conn.execute('UPDATE cores SET core_id=?,detail=?,signal=? WHERE cable_id=? AND core_index=?',(cid,det,sig,cable,n))


def splice(store,node,a,b):
    x,y=sorted([a,b]);store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(node,*x,*y))


class SwapApp(FakeApp):
    work_view_rn_swap=code['App'].work_view_rn_swap
    work_view_rn_ports=code['App'].work_view_rn_ports


class RnSwapTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        m=b.add_node('MDF',0,0);self.a=a=b.add_node('A',400,0);self.old=old=b.add_node('RN-OLD',800,0,'rn')
        self.k=b.add_cable(m,a,'K','12C','기설');self.d=b.add_cable(a,old,'D','12C','철거')
        for n,cid in ((1,'F1'),(2,'F2')):
            put(b,self.k,n,cid,f'MDF~RN-OLD {n}','on');put(b,self.d,n,cid,f'MDF~RN-OLD {n}','on');splice(b,a,(self.k,n),(self.d,n))
        b.conn.commit()
        W.rn_ports_apply(b,old,'I_P1\t사용\tF1\tMDF~RN-OLD(1:4RN)\t\nU_P1\t사용\tF7\tRN-OLD~집1\t가나다 / 500000000001 / 어느시 1\nU_P2\t사용\t\t\t라마바 / 500000000002 / 어느시 2','1:4');b.conn.commit()
        assert b.conn.execute('SELECT COUNT(*) FROM splices WHERE cable1_id=? OR cable2_id=?',('PORT:'+old,'PORT:'+old)).fetchone()[0]==1
        b.set_node_status(old,'철거');b.conn.commit();b.close()
        shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        self.before=code['Store'](self.folder/'before.sqlite3');self.after=f=code['Store'](self.folder/'after.sqlite3')
        f.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
        self.new=f.add_node('RN-NEW',800,200,'rn');f.set_node_status(self.new,'신설')
        self.nw=f.add_cable(a,self.new,'N','12C','신설');f.conn.commit()
        rows=[dict(id=x,bstate='done',bsig='ready',cable=self.d,n=n,detail='') for n,x in ((1,'F1'),(2,'F2'))]
        self.during=dict(rows=rows)

    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def status(self):return {r['id']:r for r in W.work_view_after_status(self.before,self.after,self.during)['rows']}

    def pair(self):
        with self.after.action(W.RN_SWAP_LABEL):return W.rn_swap_set(self.before,self.after,self.old,self.new)

    def test_norm_and_choices(self):
        N=W.rn_port_norm
        self.assertEqual([N(x) for x in ('IN','I_P1','MP3','M_P3','SP2','S_P2','P4','U_P4')],[('I',1),('I',1),('M',3),('M',3),('S',2),('S',2),('U',4),('U',4)])
        ch=W.rn_swap_choices(self.before,self.after);self.assertEqual([c['name'] for c in ch],['RN-NEW'])
        print('PASS port names match across styles; only new RNs are offered')

    def test_refuse_when_not_removed(self):
        self.before.set_node_status(self.old,'기설');self.after.set_node_status(self.old,'기설')
        with self.assertRaises(ValueError):self.pair()
        self.before.set_node_status(self.old,'철거')
        with self.assertRaises(ValueError):W.rn_swap_set(self.before,self.after,self.old,self.a)
        print('PASS pairing needs a removed RN and a new RN')

    def test_ports_copied_moved_and_cleared(self):
        text=self.pair();self.assertIn('RN-NEW',text)
        labels=[r[0] for r in self.after.conn.execute('SELECT label FROM ports WHERE node_id=? ORDER BY port_index',(self.new,))]
        self.assertEqual(labels,['I_P1','U_P1','U_P2','U_P3','U_P4'],labels)
        self.assertEqual(self.after.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND label=?',(self.new,'I_P1')).fetchone()[0],'F1')
        info=W.rn_swap_info(self.before,self.after,self.old)
        self.assertEqual(info['pair']['name'],'RN-NEW');self.assertEqual([(r['port'],r['to'],r['state']) for r in info['rows']],[('I_P1','I_P1','same'),('U_P1','U_P1','same')])
        self.assertIn('U_P3',info['free'])
        W.rn_swap_move(self.after,self.old,'F1','U_P2')
        self.assertEqual(self.after.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND label=?',(self.new,'U_P2')).fetchone()[0],'F1')
        self.assertEqual(self.after.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND label=?',(self.new,'I_P1')).fetchone()[0],'')
        info=W.rn_swap_info(self.before,self.after,self.old);self.assertEqual(info['rows'][0]['state'],'moved');self.assertEqual(info['rows'][1]['sub'],'가나다 / 500000000001')
        with self.after.action(W.RN_SWAP_LABEL):W.rn_swap_set(self.before,self.after,self.old,'')
        self.assertEqual(self.after.conn.execute("SELECT COUNT(*) FROM ports WHERE node_id=? AND TRIM(core_id)<>''",(self.new,)).fetchone()[0],0)
        self.assertEqual(W.rn_swap_map(self.after),{})
        print('PASS ports copied to the same new-RN port, moved by hand, emptied on unpair')

    def test_status_rn_reason_then_done(self):
        r=self.status()
        self.assertFalse(r['F1']['ready']);self.assertNotIn('rn',r['F1']['reasons'])
        self.pair();r=self.status()
        self.assertEqual(r['F1']['reasons'][0],'rn',r['F1']);self.assertIn('RN-NEW',r['F1']['why'][0]);self.assertEqual(r['F1']['rnswap'],[['RN-OLD','RN-NEW']])
        self.assertEqual(r['F2']['reasons'][0],'rn',r['F2'])
        # the user puts F1 on the new cable to the new RN port, F2 ends on the new cable at RN-NEW
        f=self.after;f.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(self.d,self.d))
        put(f,self.nw,1,'F1');put(f,self.nw,2,'F2');splice(f,self.a,(self.k,1),(self.nw,1));splice(f,self.a,(self.k,2),(self.nw,2))
        splice(f,self.new,(self.nw,1),('PORT:'+self.new,1));f.conn.commit()
        r=self.status()
        self.assertTrue(r['F1']['ready'],r['F1']);self.assertTrue(r['F2']['ready'],r['F2'])
        print('PASS cores that ended at the old RN count as done once they reach the new RN')

    def test_auto_placement_goes_to_new_rn(self):
        with self.after.action(W.AUTO_NEW_LABEL):W.auto_new_apply(self.before,self.after)
        _,rep=W.auto_new_plan(self.before,self.after)
        self.assertTrue(any('철거' in p['text'] for p in rep['problems']),rep['problems'])
        self.pair()
        with self.after.action(W.AUTO_NEW_LABEL):res=W.auto_new_apply(self.before,self.after)
        self.assertEqual(res.get('placed'),2,res)
        f=self.after;port=('PORT:'+self.new,1)
        n1=f.conn.execute("SELECT core_index FROM cores WHERE cable_id=? AND core_id='F1'",(self.nw,)).fetchone()[0]
        self.assertTrue(f.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable2_id=? AND core2_index=? AND cable1_id=? AND core1_index=?))',
                                       (self.new,self.nw,n1,*port,self.nw,n1,*port)).fetchone(),'F1 joined to the new RN input port')
        r=self.status();self.assertTrue(r['F1']['ready'],r['F1']);self.assertTrue(r['F2']['ready'],r['F2'])
        print('PASS auto placement routes cores of the old RN to the same port of the new RN')

    def test_app_scene_and_page(self):
        f=self.after;f.conn.commit();f.close();self.before.close()
        app=SwapApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)
        try:
            res=app.work_view_edit(dict(op='rn_swap',view='after',what='set',old=self.old,new=self.new));self.assertTrue(res['ok'],res)
            info=app.work_view_rn_swap(dict(node=self.old))['value'];self.assertEqual(info['pair']['id'],self.new)
            scene=app.work_view_scene();self.assertEqual([(w['old'],w['new']) for w in scene['rnswap']],[(self.old,self.new)])
            ports=app.work_view_rn_ports(dict(view='during',node=self.new))['value'];self.assertEqual(ports['where'],'후도면')
            res=app.work_view_edit(dict(op='rn_ports',view='during',node=self.new,text='I_P1\t사용\tF1\t새\t',spec='1:4'));self.assertTrue(res['ok'],res)
            page=app.work_view_text(live='T')
            for mark in ('function rnSwapBox','function rnSwapShow','id="rnswSet"',"what:'set'","what:'move'",'RN 교체 미완료',"class:'rn-swap'","['rn','RN 교체 미완료'"):
                self.assertIn(mark,page,mark)
        finally:
            app.store.close()
        self.before=code['Store'](self.folder/'before.sqlite3');self.after=code['Store'](self.folder/'after.sqlite3')
        print('PASS app route, edit op, scene arrows, new-RN port input and page parts')

    def test_subscribers_copied_and_refill(self):
        self.pair()
        ex=json.loads(self.after.conn.execute('SELECT extra_json FROM nodes WHERE id=?',(self.new,)).fetchone()[0])
        subs=ex.get('rnSubs') or {}
        self.assertEqual(subs.get('U_P1',{}).get('name'),'가나다');self.assertEqual(subs.get('U_P2',{}).get('no'),'500000000002')
        self.assertEqual(self.after.conn.execute('SELECT core_id,detail FROM ports WHERE node_id=? AND label=?',(self.new,'U_P1')).fetchone()[:],('F7','RN-OLD~집1'))
        info=W.rn_swap_info(self.before,self.after,self.old)
        self.assertGreaterEqual(info['counts']['subs'],2);self.assertEqual(info['counts']['submiss'],0);self.assertTrue(all(r['ok'] for r in info['subs']))
        # a pair made before V450 (no subscribers copied) -> 다시 옮기기 fills them, keeps what the user typed
        ex['rnSubs']={'U_P2':{'name':'직접','no':'1','addr':''}};self.after.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(ex,ensure_ascii=False),self.new))
        st=W._wv_state_dict(self.after,W.RN_SWAP_KEY);st[self.old]['subs']=[];W._wv_state_put(self.after,W.RN_SWAP_KEY,st)
        info=W.rn_swap_info(self.before,self.after,self.old);self.assertGreaterEqual(info['counts']['submiss'],2);self.assertGreaterEqual(info['counts']['refill'],2)
        self.pair()
        subs=json.loads(self.after.conn.execute('SELECT extra_json FROM nodes WHERE id=?',(self.new,)).fetchone()[0])['rnSubs']
        self.assertEqual(subs['U_P1']['name'],'가나다');self.assertEqual(subs['U_P2']['name'],'직접')
        with self.after.action(W.RN_SWAP_LABEL):W.rn_swap_set(self.before,self.after,self.old,'')
        subs=json.loads(self.after.conn.execute('SELECT extra_json FROM nodes WHERE id=?',(self.new,)).fetchone()[0]).get('rnSubs') or {}
        self.assertNotIn('U_P1',subs);self.assertEqual(subs.get('U_P2',{}).get('name'),'직접')
        print('PASS subscribers move with the ports; refill for older pairs; unpair removes only copied ones')

    def test_old_rn_to_new_status_keeps_data(self):
        f=self.after;f.conn.commit();f.close();self.before.close()
        app=SwapApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)
        try:
            st=app.store;count=lambda:(st.conn.execute('SELECT COUNT(*) FROM ports WHERE node_id=? AND TRIM(core_id)<>\'\'',(self.old,)).fetchone()[0],
                                       len(json.loads(st.conn.execute('SELECT extra_json FROM nodes WHERE id=?',(self.old,)).fetchone()[0]).get('rnSubs') or {}))
            first=count()
            res=app.work_view_edit(dict(op='node_info',view='before',node=self.old,name='RN-OLD',status='신설'));self.assertTrue(res['ok'],res)
            sc=app.work_view_scene();n=[x for x in sc['nodes'] if x['id']==self.old][0]
            self.assertEqual(n['role'],'신설');self.assertEqual(count(),first)
            res=app.work_view_edit(dict(op='node_info',view='before',node=self.old,name='RN-OLD',status='기설'));self.assertTrue(res['ok'],res)
            sc=app.work_view_scene();n=[x for x in sc['nodes'] if x['id']==self.old][0]
            self.assertNotEqual(n['role'],'신설');self.assertEqual(count(),first)
            page=app.work_view_text(live='T');self.assertIn('function rnToNewOk',page)
        finally:app.store.close()
        self.before=code['Store'](self.folder/'before.sqlite3');self.after=code['Store'](self.folder/'after.sqlite3')
        print('PASS a removed-to-new status change only hides the RN in before view; back to existing keeps ports and subscribers')

    def test_removed_rn_no_warning_after_pair(self):
        b0=self.before.conn.execute('SELECT COUNT(*) FROM splices WHERE cable1_id=? OR cable2_id=?',('PORT:'+self.old,'PORT:'+self.old)).fetchone()[0]
        self.pair()
        with self.after.action(W.AUTO_NEW_LABEL):W.auto_new_apply(self.before,self.after)
        self.assertIn(self.old,W.rn_port_problems(self.after))  # 후도면: cores moved off the 철거 cable (intended)
        want=W.rn_port_problems(self.before).get(self.old)
        f=self.after;f.conn.commit();f.close();self.before.close()
        app=SwapApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)
        try:
            self.assertEqual(app.store.conn.execute('SELECT COUNT(*) FROM splices WHERE cable1_id=? OR cable2_id=?',('PORT:'+self.old,'PORT:'+self.old)).fetchone()[0],b0)
            sc=app.work_view_scene();n=[x for x in sc['nodes'] if x['id']==self.old][0]
            self.assertEqual(n.get('rnbad'),want)
            for view in ('during','after'):
                v=app.work_view_rn_ports(dict(view=view,node=self.old))['value'];self.assertEqual(v['where'],'전도면');self.assertEqual(v['counts'].get('nolink',0),len((want or {}).get('nolink') or []),v['counts'])
        finally:app.store.close()
        self.before=code['Store'](self.folder/'before.sqlite3');self.after=code['Store'](self.folder/'after.sqlite3')
        print('PASS removed RN keeps its before-drawing joins; no warning badge after pairing')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        self.pair();self.after.conn.commit()
        info=W.rn_swap_info(self.before,self.after,self.old)
        choose=W.rn_swap_info(self.before,self.after,self.new)
        f=self.after;f.close();self.before.close()
        app=SwapApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)
        try:
            app.store.conn.execute("UPDATE cores SET signal='on'");W.work_view_confirm_set(app.store,['F1','F2'],True);app.store.conn.commit()
            page=app.work_view_text(live='T');scene=app.work_view_scene()
        finally:app.store.close()
        self.before=code['Store'](self.folder/'before.sqlite3');self.after=code['Store'](self.folder/'after.sqlite3')
        self.assertTrue(scene['rnswap']);self.assertTrue(any('rn' in (r.get('reasons') or []) for r in scene['afterst'].get('rows') or []),scene['afterst'])
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'info.json').write_text(json.dumps({'ok':True,'value':info},ensure_ascii=False),encoding='utf-8')
            (d/'meta.json').write_text(json.dumps({'old':self.old,'new':self.new}),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('RNSWAP_SHOT'):
                for x in d.glob('shot*.png'):shutil.copy(x,Path(os.environ['RNSWAP_SHOT'])/x.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: swap arrow, RN panel, port table, RN group in check tab')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const info=fs.readFileSync(path.join(dir,'info.json'),'utf8');const meta=JSON.parse(fs.readFileSync(path.join(dir,'meta.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],edits=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let body=JSON.stringify({ok:true});if(name==='rn_swap')body=info;if(name==='rn_ports')body=JSON.stringify({ok:true,value:{name:'RN',spec:'1:4',rows:[],out:[],counts:{},tsv:'',where:'x'}});if(name==='edit'){edits.push(JSON.parse(req.postData()||'{}'));body=JSON.stringify({ok:false,error:'test'})}
    await route.fulfill({status:200,contentType:'application/json',body})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('during')});await pg.waitForTimeout(200);
  check(await pg.$('g.rn-swap'),'swap arrow on the map '+errors.join('|'));
  await pg.evaluate(id=>select('node',id),meta.old);await pg.waitForTimeout(500);
  const box=await pg.$eval('.rnsw-box',e=>e.textContent).catch(()=>'');check(box.includes('RN-NEW'),'swap box: '+box);
  await pg.screenshot({path:path.join(dir,'shot-panel.png')});
  await pg.click('#rnswPorts');await pg.waitForTimeout(200);
  const tbl=await pg.$eval('#bulkModal',e=>e.textContent);check(tbl.includes('I_P1')&&tbl.includes('같은 포트')&&tbl.includes('가나다')&&tbl.includes('라마바'),'port table: '+tbl.slice(0,300));
  await pg.screenshot({path:path.join(dir,'shot-ports.png')});
  await pg.selectOption('#bulkModal .rnsw-to','U_P2');await pg.waitForTimeout(300);
  const e=edits[edits.length-1];check(e&&e.op==='rn_swap'&&e.what==='move'&&e.to==='U_P2'&&e.core==='F1','move edit: '+JSON.stringify(e));
  await pg.click('#bkClose');
  await pg.evaluate(()=>{select(null,null);setView('after');sideTab='acheck';renderSide()});await pg.waitForTimeout(200);
  const side=await pg.$eval('#side',e=>e.textContent);check(side.includes('RN 교체 미완료'),'check tab RN group: '+side.slice(0,300));
  await pg.screenshot({path:path.join(dir,'shot-check.png')});
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=2)
