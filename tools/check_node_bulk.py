"""V238 함체 엑셀표 일괄 입력 -> V286 「선번조사결과입력」 탭 (HTML 작업도면).

Table = A 코어ID / B 코어명 / C부터 1행 「케이블ID/케이블규격」, 그 아래 선번.
- 미리보기 changes nothing; rows are 바뀜 / 그대로 / 충돌 (다른 실제 코어ID) / 확인 필요
- 저장: 2 선번 = 연결 + 코어ID·코어명, 1 선번 = 정보만; 충돌·확인 줄은 그대로
- 일괄 입력 기록 하나를 통째로 되돌리기 (그 뒤에 바뀐 칸이 있으면 거절)"""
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


class NodeBulkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300);self.nd=b.add_node('함체 D',600,0)
        self.k=b.add_cable(self.na,self.nb,'K-01','48C','기설');self.r=b.add_cable(self.nb,self.nc,'K-02','24C','기설');self.s=b.add_cable(self.nb,self.nd,'K-03','12C','기설')
        put(b,self.k,9,'REAL9');put(b,self.k,10,'REAL10')
        b.close()
        self.app=FakeApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder);self.app.cable_k=self.k
        self.table=[['코어ID','코어명','K-01/48C','K-02/24C','K-03/12C'],
                    ['A1','강남-1','1','3',''],      # 연결 + 정보
                    ['A2','강남-2','2','',''],       # 정보만
                    ['X9','충돌','10','5',''],       # K-01 10 has REAL10 -> 충돌
                    ['A4','셋','4','4','4'],         # 3 선번 -> 확인 필요
                    ['A5','범위','','30',''],        # 24C 범위 밖
                    ['','','','',''],
                    ['REAL9','이름만','9','','']]    # same real ID -> 내역만
    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def core(self,cable,n):
        r=self.app.store.core(cable,n);return (str(r['core_id'] or ''),str(r['detail'] or ''))

    def test_header_spec_split(self):
        self.assertEqual(W.work_view_bulk_header('K-01/48C'),('K-01','48C'))
        self.assertEqual(W.work_view_bulk_header('K-01 / 48 c'),('K-01','48C'))
        self.assertEqual(W.work_view_bulk_header('K-01'),('K-01',''))
        self.assertEqual(W.work_view_bulk_id('임시코어 7'),'임시-7')

    def test_preview_then_save_then_undo(self):
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=self.table))['value']
        st={r['row']:r['state'] for r in p['rows']}
        self.assertEqual(st,{2:'change',3:'change',4:'conflict',5:'error',6:'error',8:'change'})
        self.assertEqual([c['name'] for c in p['columns'] if c['kind']=='cable'],['K-01','K-02','K-03'])
        self.assertEqual(self.core(self.k,1),('',''),'미리보기 does not write')
        self.assertEqual(p['total']['splices'],1)
        r2=next(r for r in p['rows'] if r['row']==2);self.assertTrue(all(c['changed'] for c in r2['slots']))
        self.assertEqual(r2['slots'][0]['after'],['A1','강남-1'])
        res=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=self.table))
        self.assertTrue(res['ok'],res);self.assertIn('3줄 저장',res['result']);self.assertIn('건너뜀 3줄',res['result'])
        self.assertEqual(self.core(self.k,1),('A1','강남-1'));self.assertEqual(self.core(self.r,3),('A1','강남-1'))
        self.assertTrue(self.app.store.splice_for(self.nb,self.k,1))
        self.assertEqual(self.core(self.k,2),('A2','강남-2'))
        self.assertEqual(self.core(self.k,9),('REAL9','이름만'),'same real ID: 내역 only')
        self.assertEqual(self.core(self.r,5),('',''),'충돌 row unchanged');self.assertFalse(self.app.store.splice_for(self.nb,self.r,5))
        self.assertEqual(self.core(self.k,4),('',''))
        log=self.app.work_view_node_bulk(dict(view='before',node=self.nb))['value']['log']
        self.assertEqual(len(log),1);self.assertEqual(log[0]['rows'],3);self.assertNotIn('states',log[0])
        # a second identical paste changes nothing
        again=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=self.table))['value']
        self.assertEqual(again['counts']['change'],0)
        # undo refused when a changed cell was edited afterwards
        self.app.work_view_edit_core(dict(view='before',cable=self.k,n=2,id='A2',detail='바뀜'))
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='node_bulk_undo',view='before',id=log[0]['id']))
        self.app.work_view_edit_core(dict(view='before',cable=self.k,n=2,id='A2',detail='강남-2'))
        res=self.app.work_view_edit(dict(op='node_bulk_undo',view='before',id=log[0]['id']));self.assertTrue(res['ok'],res)
        self.assertEqual(self.core(self.k,1),('',''));self.assertEqual(self.core(self.r,3),('',''));self.assertEqual(self.core(self.k,2),('',''))
        self.assertEqual(self.core(self.k,9),('REAL9',''));self.assertFalse(self.app.store.splice_for(self.nb,self.k,1))
        log=self.app.work_view_node_bulk(dict(view='before',node=self.nb))['value']['log'];self.assertTrue(log[0]['undone'])
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='node_bulk_undo',view='before',id=log[0]['id']))

    def test_bad_header_and_temp_path(self):
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=[['코어ID','코어명','없는케이블/12C'],['A','B','1']]))['value']
        col=[c for c in p['columns'] if c['kind']=='cable'][0];self.assertTrue(col['error']);self.assertEqual(p['rows'][0]['state'],'error')
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=[['코어ID','코어명','K-01/24C'],['A','B','1']]))['value']
        self.assertIn('도면은 48C',[c for c in p['columns'] if c['kind']=='cable'][0]['warn'])
        # 임시코어 path gets the real ID everywhere along it
        self.app.work_view_edit(dict(op='splice_add',view='before',node=self.nb,a_cable=self.k,a_n=6,b_cable=self.s,b_n=6,temporary=True))
        temp=self.core(self.k,6)[0];self.assertTrue(temp.startswith('임시-'))
        self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=[['코어ID','코어명','K-01/48C'],['T6','확정','6']]))
        self.assertEqual(self.core(self.k,6),('T6','확정'));self.assertEqual(self.core(self.s,6)[0],'T6')

    def test_direction_headers(self):
        # V334: page sends '@@<cable id>' = the exact cable (column title = 방향 함체), no 코어ID/코어명
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r],['','','1','3'],['','','2','5']]
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=t))['value']
        cols=[c for c in p['columns'] if c['kind']=='cable']
        self.assertEqual([c['cable'] for c in cols],[self.k,self.r])
        self.assertTrue(cols[0]['name'].startswith('MDF 방향'),cols[0]);self.assertEqual(cols[1]['title'],'함체 C 방향')
        self.assertEqual(p['counts']['change'],2,p['counts'])
        res=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t));self.assertTrue(res['ok'],res)
        bad=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=[['코어ID','코어명','@@'+self.s+'x'],['','','1']]))['value']
        self.assertTrue([c for c in bad['columns'] if c['kind']=='cable'][0]['error'])

    def test_survey_replace_links_only(self):
        # V344: replace=True -> the 함체's links of the listed cables become exactly the table; 코어ID·내역 untouched
        s=self.app.store
        for n in range(1,13):code['workflow'].work_view_raw_link(s,self.nb,(self.k,n),(self.r,n))
        s.conn.commit()
        before=[(r['core_id'],r['detail']) for r in s.conn.execute('SELECT core_id,detail FROM cores ORDER BY cable_id,core_index')]
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r],['','','1','2'],['','','2','1']]+[['','',str(n),str(n)] for n in range(5,13)]
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=t,replace=True))['value']
        self.assertEqual((p['counts']['change'],p['counts']['same'],p['made'],len(p['removed'])),(2,8,2,4),p)
        res=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True));self.assertTrue(res['ok'],res)
        links={(r['cable1_id'],r['core1_index'],r['cable2_id'],r['core2_index']) for r in s.conn.execute('SELECT * FROM splices WHERE node_id=?',(self.nb,))}
        self.assertEqual(len(links),10)
        self.assertIsNone(s.splice_for(self.nb,self.k,3));self.assertEqual(code['workflow'].work_view_field_partner(s,self.nb,(self.k,1)),[self.r,2])
        after=[(r['core_id'],r['detail']) for r in s.conn.execute('SELECT core_id,detail FROM cores ORDER BY cable_id,core_index')]
        self.assertEqual(before,after)
        log=self.app.work_view_node_bulk(dict(view='before',node=self.nb))['value']['log']
        self.app.work_view_edit(dict(op='node_bulk_undo',view='before',id=log[0]['id']))
        self.assertEqual(s.conn.execute('SELECT COUNT(*) FROM splices WHERE node_id=?',(self.nb,)).fetchone()[0],12)
        bad=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=[t[0],['','','1','40']],replace=True))['value']
        self.assertTrue(bad['block'] or bad['counts']['error'])

    def test_page_has_form(self):
        html=code['workflow'].WORK_VIEW_TEMPLATE
        for mark in ('function surveyPanel','선번조사결과입력','bulkCells','node_bulk_undo','id="bulkModal"','표 크게 보기',"view:'before'",'svMoveCol','방향 고르기','replace:true','표대로 연결 바꾸기'):
            self.assertIn(mark,html)
        self.assertNotIn('function bulkForm',html);self.assertNotIn('id="bulkBox"',html)

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        empty=self.app.work_view_node_bulk(dict(view='before',node=self.nb))
        nums=[['1','3',''],['2','5',''],['','7','4']]
        table=[['코어ID','코어명','@@'+self.k,'@@'+self.r,'@@'+self.s]]+[['','']+r for r in nums]
        preview=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=table,replace=True))
        saved=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=table,replace=True))
        after=self.app.work_view_node_bulk(dict(view='before',node=self.nb))
        text='\n'.join('\t'.join(r) for r in nums)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(empty=empty,preview=preview,saved=saved,after=after,text=text),ensure_ascii=False,default=str),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(self.nb)).replace('__CAB__',json.dumps([self.k,self.r,self.s])),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('BULK_SHOT'):
                for name in ('shot1.png','shot2.png','shot3.png'):
                    if (d/name).exists():shutil.copy(d/name,os.path.join(os.environ['BULK_SHOT'],name))
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: survey tab direction columns, add/drag/remove column, paste -> preview -> save to before')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:Number(process.env.BULK_SCALE||1)});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],calls=[];let saved=false;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_bulk')res=b&&b.table?A.preview:(saved?A.after:A.empty);
    else if(name==='edit'){res=A.saved;saved=true}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');
  const NB=__NB__;
  await pg.evaluate(nb=>select('node',nb),NB);
  await pg.waitForSelector('#svOpen',{timeout:5000});
  check(!(await pg.$('#bulkBox')),'old 엑셀표 일괄 입력 box is gone');
  await pg.click('#svOpen');
  await pg.waitForSelector('#svBox #svGrid',{timeout:5000});
  check((await pg.inputValue('[data-k="svname"]'))==='함체 B','함체 name filled');
  check((await pg.innerText('.tabs')).includes('선번조사결과입력'),'tab shown');
  const CAB=__CAB__;
  const dirs=()=>pg.$$eval('#svGrid select[data-dir]',s=>s.map(x=>x.value));
  check(JSON.stringify(await dirs())===JSON.stringify([...CAB,'SIG']),'one direction column per cable + signal: '+JSON.stringify(await dirs()));
  const heads=await pg.$$eval('#svGrid select[data-dir]',s=>s.map(x=>x.options[x.selectedIndex].text));
  check(heads[0].startsWith('MDF 방향')&&heads[1].startsWith('함체 C 방향')&&heads[2].startsWith('함체 D 방향'),'headers = 방향 함체: '+heads);
  check(!(await pg.innerText('#svGrid')).includes('코어ID'),'no 코어ID column');
  await pg.waitForTimeout(200);
  check(calls.some(c=>c[0]==='node_bulk'&&!c[1].table&&c[1].node===NB),'log loaded on open');
  // + 열 then drag last header to the front, then remove it again
  await pg.click('[data-act="svcolm"]');check((await dirs()).length===5&&(await dirs())[4]==='','added column');
  await pg.locator('#svGrid th.dir[data-dc="2"] .grip').dragTo(pg.locator('#svGrid th.dir[data-dc="0"]'));
  check(JSON.stringify(await dirs())===JSON.stringify([CAB[2],CAB[0],CAB[1],'SIG','']),'drag moved column: '+JSON.stringify(await dirs()));
  await pg.locator('#svGrid th.dir[data-dc="0"] .grip').dragTo(pg.locator('#svGrid th.dir[data-dc="2"]'));
  check(JSON.stringify(await dirs())===JSON.stringify([CAB[0],CAB[1],CAB[2],'SIG','']),'drag back: '+JSON.stringify(await dirs()));
  await pg.click('#svGrid [data-dx="4"]');check((await dirs()).length===4,'removed column');
  await pg.evaluate(t=>{const a=document.querySelector('#svGrid input[data-r="0"][data-c="0"]');a.focus();const dt=new DataTransfer();dt.setData('text/plain',t);a.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))},A.text);
  await pg.waitForSelector('#bulkModal.open',{timeout:5000});
  const sent=calls.find(c=>c[0]==='node_bulk'&&c[1].table);
  check(sent&&sent[1].view==='before'&&sent[1].node===NB&&JSON.stringify(sent[1].table[0])===JSON.stringify(['코어ID','코어명',...CAB.map(x=>'@@'+x),'@@SIG'])&&sent[1].table.length===4&&sent[1].table[1][2]==='1'&&sent[1].table[1][0]==='','table sent: '+JSON.stringify(sent&&sent[1]));
  check((await pg.$$('#bulkModal td.bk-chg')).length>=4,'changed cells colored');
  check((await pg.innerText('#bulkModal thead')).includes('MDF 방향'),'preview header = 방향');
  await pg.screenshot({path:path.join(dir,'shot1.png')});
  await pg.keyboard.press('Escape');check(!(await pg.$('#bulkModal.open')),'Esc closes');
  await pg.screenshot({path:path.join(dir,'shot2.png')});
  await pg.click('[data-act="svsave"]');
  await pg.waitForFunction("document.querySelector('[data-svu]')",null,{timeout:5000});
  const e=calls.find(c=>c[0]==='edit');check(e&&e[1].op==='node_bulk'&&e[1].node===NB&&e[1].view==='before'&&e[1].replace===true&&e[1].table.length===4,'save call: '+JSON.stringify(e));
  const box=await pg.innerText('#svBox');check(box.includes('이 함체에 넣은 기록')&&box.includes('되돌리기'),'log entry: '+box);
  await pg.screenshot({path:path.join(dir,'shot3.png')});
  await pg.evaluate(()=>{setView('during');sel={kind:null,id:null};sideTab='survey';renderSide()});
  check(!!(await pg.$('#svBox')),'tab works in 전+후도면 view');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
