"""V237 불일치 정리함: every 「시스템과 내역/연결 다름」 end of the drawing in one
list beside the work drawing. 확정 (현장값 / 시스템값 / 시스템 연결 / 직접 입력)
moves an end from 남은 to 확정; 0 left = 전도면 확정 완료. Each 확정 is kept in a
변경 기록 (who / when / what) and every entry can be undone on its own."""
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


class FieldInboxTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,self.nc,'R','12C','기설')
        for n,cid in ((1,'X1'),(2,'X2'),(7,'X7')):put(b,self.k,n,cid)
        put(b,self.r,3,'X7')
        a,c=sorted([(self.k,7),(self.r,3)])
        b.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(self.nb,*a,*c));b.conn.commit()
        W.field_keep_reference(b,W.field_capture_reference(b.conn))
        # field differs: K2 내역 (ID), K1 ID, the K7-R3 link is missing at B
        put(b,self.k,2,'X2-현장');put(b,self.k,1,'X1-현장')
        b.conn.execute('DELETE FROM splices WHERE node_id=?',(self.nb,));b.conn.commit()
        b.close()
        self.app=FakeApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder);self.app.cable_k=self.k

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def inbox(self):
        return self.app.work_view_field_inbox({})['value']

    def edit(self,**body):
        return self.app.work_view_edit(dict(view='before',**body))

    def test_inbox_settle_and_undo(self):
        v=self.inbox()
        keys={(i['node'],i['key']):i for i in v['items']}
        self.assertEqual((v['total'],v['left'],v['done']),(6,6,0),'K1, K2 at MDF and B + K7 and R3 link at B')
        self.assertIn((self.nb,f'{self.k}#7'),keys);self.assertEqual(keys[(self.nb,f'{self.k}#7')]['state'],'연결 다름')
        self.assertEqual(keys[(self.na,f'{self.k}#2')]['state'],'내역 다름')
        self.assertEqual(keys[(self.nb,f'{self.k}#2')]['node_name'],'함체 B')
        self.assertTrue(all(i['shown'] for i in v['items']))
        # 현장값 확정 -> off the 남은 list, kept in 변경 기록 with who
        self.edit(op='field_check',node=self.nb,keys=[f'{self.k}#2'])
        v=self.inbox();self.assertEqual(v['done'],2,'내역 belongs to the core: both ends of K2 settled');self.assertEqual(v['left'],4)
        self.assertEqual(v['log'][0]['how'],'현장값');self.assertTrue(v['log'][0]['who'].startswith('이 PC'))
        check_id=v['log'][0]['id']
        # 시스템값 확정 changes the 현장반영 value
        self.edit(op='field_fix',node=self.na,keys=[f'{self.k}#1'],what='detail')
        self.assertEqual(self.app.store.core(self.k,1)['core_id'],'X1')
        v=self.inbox();fix=v['log'][0];self.assertEqual(fix['how'],'시스템값')
        self.assertEqual(fix['items'][0]['core_before'][0],'X1-현장');self.assertEqual(fix['items'][0]['core_after'][0],'X1')
        # 시스템 연결
        self.edit(op='field_fix',node=self.nb,keys=[f'{self.k}#7'],what='link')
        v=self.inbox();self.assertEqual(v['left'],0,'all settled');self.assertEqual(v['log'][0]['how'],'시스템 연결')
        scene=self.app.work_view_live_scene();tot=scene['field']['nodes']
        self.assertTrue(all(x['u']==0 for x in tot.values()),'전도면 확정 완료 (0 left)')
        link_id=v['log'][0]['id']
        # 되돌리기 one entry (not the last one): 시스템값 -> value back, end listed again
        self.edit(op='field_undo',id=fix['id'])
        self.assertEqual(self.app.store.core(self.k,1)['core_id'],'X1-현장','value back')
        v=self.inbox();self.assertEqual(v['left'],2,'K1 back on the list at both ends')
        self.assertTrue(next(x for x in v['log'] if x['id']==fix['id'])['undone'])
        with self.assertRaises(ValueError):self.edit(op='field_undo',id=fix['id'])
        # 되돌리기 the link: K7-R3 unlinked again
        self.edit(op='field_undo',id=link_id)
        self.assertIsNone(self.app.store.splice_for(self.nb,self.k,7))
        # 되돌리기 the first 현장값 check (marks only)
        self.edit(op='field_undo',id=check_id)
        v=self.inbox();self.assertEqual((v['left'],v['done']),(6,0),'everything back as at the start')
        print('PASS inbox lists every different end; settle -> off the list; 0 left = done; undo each log entry')

    def test_undo_refused_after_later_change(self):
        self.edit(op='field_fix',node=self.na,keys=[f'{self.k}#2'],what='manual',id='X2-NEW',detail='새')
        log=self.inbox()['log'][0];self.assertEqual(log['how'],'직접 입력')
        put(self.app.store,self.k,2,'X2-LATER')
        with self.assertRaises(ValueError):self.edit(op='field_undo',id=log['id'])
        self.assertEqual(self.app.store.core(self.k,2)['core_id'],'X2-LATER','nothing changed')
        print('PASS undo refused when the core was changed again afterwards')

    def test_page_has_inbox(self):
        page=self.app.work_view_text(live='T')
        for mark in ('function fixPanel',"api('field_inbox'",'불일치 정리','전도면 확정 완료','변경 기록','되돌리기',"edit('field_undo'",'function fixGo',"['fix','불일치 정리'",'function openFix'):
            self.assertIn(mark,page)
        print('PASS page has the field inbox tab')

    def test_browser_panel(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        first=self.app.work_view_field_inbox({})
        trace=self.app.work_view_trace({'view':'before','id':'X2-현장'})
        edited=self.app.work_view_edit({'op':'field_check','view':'before','node':self.nb,'keys':[f'{self.k}#2']})
        second=self.app.work_view_field_inbox({})
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(inbox=[first,second],trace=trace,edit=edited),ensure_ascii=False,default=str),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__NB__',json.dumps(self.nb)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('INBOX_SHOT'):
                for name in ('shot1.png','shot2.png','shot3.png'):
                    if (d/name).exists():shutil.copy(d/name,os.path.join(os.environ['INBOX_SHOT'],name))
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: inbox tab lists ends, jump traces the core, settle moves it off, log has undo')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:Number(process.env.INBOX_SCALE||1)});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],calls=[];let inboxN=0;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='field_inbox'){res=A.inbox[Math.min(inboxN,A.inbox.length-1)]}
    else if(name==='trace')res=A.trace;else if(name==='edit'){res=A.edit;inboxN=1}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');
  const K=__K__,NB=__NB__;
  const tab=await pg.$('[data-tab="fix"]');check(!!tab,'fix tab shown');
  check((await tab.innerText()).includes('6'),'tab count 6: '+await tab.innerText());
  await tab.click();
  await pg.waitForSelector('.fx-sum',{timeout:5000});
  const sum=await pg.innerText('.fx-sum');check(sum.includes('남은 6칸'),'summary: '+sum);
  check((await pg.$$('.fx-it')).length===6,'6 items');
  await pg.screenshot({path:path.join(dir,'shot1.png')});
  const idx=await pg.evaluate(([nb,k])=>fixData.items.findIndex(x=>x.node===nb&&x.key===k+'#2'),[NB,K]);check(idx>=0,'K2 at B listed');
  await pg.click(`[data-fxg="${idx}"]`);
  await pg.waitForTimeout(300);
  check(calls.some(c=>c[0]==='trace'&&c[1].view==='before'),'jump traces in before view: '+JSON.stringify(calls));
  check(await pg.evaluate("[...document.querySelectorAll('path')].filter(p=>p.classList.contains('trace-glow')).length")>=1,'purple glow');
  check(await pg.evaluate("view")==='before','before view');
  check(!!(await pg.$('.fx-it.on')),'item highlighted');
  await pg.screenshot({path:path.join(dir,'shot2.png')});
  await pg.click(`[data-fxa="check"][data-i="${idx}"]`);
  await pg.waitForFunction("fixData&&fixData.done===2",null,{timeout:5000});
  const e=calls.find(c=>c[0]==='edit');check(e&&e[1].op==='field_check'&&e[1].node===NB,'edit call: '+JSON.stringify(e));
  check((await pg.innerText('.fx-sum')).includes('남은 4칸'),'4 left after settle');
  await pg.click('[data-fxf="log"]');
  const log=await pg.innerText('.list');check(log.includes('현장값')&&log.includes('되돌리기'),'log entry with undo: '+log);
  await pg.screenshot({path:path.join(dir,'shot3.png')});
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
