"""V589 파일 다시 넣기 = 다른 곳만 + 고른 것만, 처음 넣기 = 맞은편 없는 코어 줄은 안 만들기 (user 2026-12-28).

- 이미 도면에 있는 함체·RN 파일을 다시 넣으면 미리보기(검사)는 도면과 다른 칸만 diffs로 (코어ID·내역·연결·끊기·RN 포트),
  같은 줄은 숫자(same)만
- 저장할 때 picks = 「파일」로 고른 칸 key. 고르지 않은 칸은 도면 그대로 (코어ID·내역·연결·RN 포트)
- picks를 안 보내면 예전처럼 (분기 예시 등)
- 처음 넣는 표: 케이블 2개 이상인데 한 케이블에만 번호가 있는 줄은 넣지 않고 빨간 줄 (케이블 1개 표, RN 포트에 같은
  코어ID가 있는 줄은 넣음). 뺀 줄은 나중에 RN 포트 파일에 같은 코어ID가 오면 그때 넣고 포트와 이음
All data here is made up."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_node_build as NB
import check_rn_system_import as RS

# 시스템 파일 모양 (제목 줄 + 연결선로 + 코어연결정보, 코어ID가 B열)
NB_SYS=[['접속함체 코어연결 정보','','','',''],
        ['■ 연결선로','','','',''],
        ['순번','선로ID','규격','연결 접속점','긍장'],
        ['1','900000000011','24C','가함체','10'],
        ['2','900000000012','24C','나함체','20'],
        ['■ 코어연결정보','','','',''],
        ['순번','코어ID','코어명','900000000011/24C','900000000012/24C'],
        ['1','501','회선 하나','1','1'],
        ['2','503','회선 셋','3',''],
        ['3','502','회선 둘','2','2']]

W=NB.W
HEAD=['코어ID','코어명','700000000001/24C','700000000002/24C']
FIRST=[HEAD,
       ['101','가','1','1'],
       ['102','나','2','2'],
       ['103','다','3','3'],
       ['104','라','4','4'],
       ['106','바','7','7']]
ONE=FIRST+[['108','아','9','']]      # V590 짝 없는 코어 줄 (맞은편 번호 없음) -> 고치기 전엔 못 넣음
AGAIN=[HEAD,
       ['101','가','1','1'],          # 같음
       ['102','나나','2','2'],        # 내역 다름 (두 칸)
       ['109','다','3','3'],          # 코어ID 다름 (두 칸)
       ['104','라','4','5'],          # 연결 다름: 도면 4↔4, 파일 4↔5 (+ 5번 코어ID·내역 채우기)
       ['105','마','6','6']]          # 도면엔 없음 (코어ID·내역·연결)
                                       # 7↔7 은 파일에 없음 -> 끊기


class ReimportDiffTests(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node;cable=NB.NodeBuildTests.cable;core=NB.NodeBuildTests.core

    def commit(self,name,table,picks):
        return self.app.work_view_edit(dict(op='node_build',view='before',name=name,table=table,picks=picks))

    def joined(self,a,b):
        n=self.node('가함체')['id'];x=self.cable('700000000001')['id'];y=self.cable('700000000002')['id']
        r=self.s.splice_for(n,x,a)
        return bool(r) and {(str(r['cable1_id']),int(r['core1_index'])),(str(r['cable2_id']),int(r['core2_index']))}=={(x,a),(y,b)}

    def test_unpaired_blocks_until_fixed(self):
        p=self.app.work_view_node_build(dict(name='가함체',table=ONE))['value']
        self.assertTrue(p['created']);self.assertEqual(len(p['unpaired']),1)
        u=p['unpaired'][0];self.assertEqual((u['r'],u['need'],u['core_id']),(6,[3],'108'),'grid row 7 (index 6), empty column D')
        bad=[r for r in p['rows'] if r['state']=='error'];self.assertEqual([r['row'] for r in bad],[7]);self.assertIn('짝 없는',bad[0]['message'])
        with self.assertRaisesRegex(ValueError,'짝 없는 코어 1줄'):self.build('가함체',ONE)
        self.assertEqual(list(self.s.nodes()),[],'nothing written while an unpaired row is left')
        fixed=[r[:] for r in ONE];fixed[6][3]='9'
        self.assertEqual(self.app.work_view_node_build(dict(name='가함체',table=fixed))['value']['unpaired'],[])
        self.assertTrue(self.build('가함체',fixed)['ok']);self.assertEqual(self.core('700000000002',9),('108','아'))
        # re-import with an unpaired row is blocked too (even with picks)
        again=[r[:] for r in FIRST]+[['110','차','11','']]
        p=self.app.work_view_node_build(dict(name='가함체',table=again))['value'];self.assertTrue(p['again']);self.assertEqual(len(p['unpaired']),1)
        self.assertFalse(any(d['slots'] and d['slots'][0][1]==11 for d in p['diffs']),'unpaired row not offered as a difference')
        with self.assertRaisesRegex(ValueError,'짝 없는'):self.commit('가함체',again,[])
        # one cable only = 끝단 -> fine
        res=self.build('나함체',[['코어ID','코어명','700000000003/12C'],['201','하나','1']]);self.assertTrue(res['ok'],res)
        self.assertEqual(self.core('700000000003',1),('201','하나'))
        print('PASS unpaired core row: red with the empty opposite cell, blocks first import and re-import until fixed; single cable ok')

    def test_unpaired_system_file_grid_rows(self):
        sysf=[r[:] for r in NB_SYS]
        p=self.app.work_view_node_build(dict(name='시험함체',table=sysf))['value']
        self.assertEqual(len(p['unpaired']),1);u=p['unpaired'][0]
        self.assertEqual(sysf[u['r']][1],'503','points at the file row of core 503');self.assertEqual(u['need'],[4],'empty cell = file column E')
        print('PASS system file: unpaired row/column point at the original file cells')

    def test_reimport_diffs_and_picks(self):
        self.assertTrue(self.build('가함체',FIRST)['ok'])
        p=self.app.work_view_node_build(dict(name='가함체',table=AGAIN))['value']
        self.assertTrue(p['again']);self.assertEqual(p['same'],1,'row 101 hidden')
        keys={d['key']:d for d in p['diffs']}
        x=self.cable('700000000001')['id'];y=self.cable('700000000002')['id']
        kinds=sorted(d['kind'] for d in p['diffs'])
        self.assertEqual(kinds.count('detail'),2+1+2,'102 x2, 104 Y5, 105 x2')
        self.assertEqual(kinds.count('id'),2+1+2,'109 x2 (conflict), 104 Y5 fill, 105 x2')
        self.assertEqual(kinds.count('link'),2);self.assertEqual(kinds.count('unlink'),1)
        self.assertTrue(keys[f'id|{x}|3']['conflict']);self.assertEqual((keys[f'id|{x}|3']['draw'],keys[f'id|{x}|3']['file']),('103','109'))
        lk=next(d for d in p['diffs'] if d['kind']=='link' and [x,4] in d['slots']);self.assertTrue(lk['conflict']);self.assertIn('4번',lk['draw'])
        self.assertFalse(any(d['slots'] and d['slots'][0][1]==1 for d in p['diffs']),'same row not listed')
        before=[tuple(r) for r in self.s.conn.execute('SELECT * FROM cores ORDER BY cable_id,core_index')]
        with self.assertRaisesRegex(ValueError,'고르지 않아서'):self.commit('가함체',AGAIN,[])
        self.assertEqual([tuple(r) for r in self.s.conn.execute('SELECT * FROM cores ORDER BY cable_id,core_index')],before,'nothing picked = drawing unchanged')
        un=next(d for d in p['diffs'] if d['kind']=='unlink')
        picks=[f'detail|{x}|2',f'detail|{y}|2',lk['key'],f'id|{y}|5',un['key']]
        res=self.commit('가함체',AGAIN,picks);self.assertTrue(res['ok'],res);self.assertIn('파일로 5개',res['result']['text'])
        self.assertEqual(self.core('700000000001',2),('102','나나'));self.assertEqual(self.core('700000000002',2),('102','나나'))
        self.assertEqual(self.core('700000000001',3)[0],'103','id conflict kept (not picked)')
        self.assertTrue(self.joined(4,5));self.assertFalse(self.joined(4,4))
        self.assertEqual(self.core('700000000002',5)[0],'104')
        self.assertFalse(self.joined(7,7),'picked 끊기')
        self.assertEqual(self.core('700000000001',6),('',''),'not picked: new row stays out');self.assertFalse(self.joined(6,6))
        # picking the id conflict overwrites it
        p=self.app.work_view_node_build(dict(name='가함체',table=AGAIN))['value']
        k=[d['key'] for d in p['diffs'] if d['kind']=='id' and d['conflict']];self.assertEqual(len(k),2)
        self.assertTrue(self.commit('가함체',AGAIN,k)['ok']);self.assertEqual(self.core('700000000001',3)[0],'109');self.assertEqual(self.core('700000000002',3)[0],'109')
        # no picks key = old behaviour (everything)
        self.assertTrue(self.build('가함체',AGAIN)['ok']);self.assertEqual(self.core('700000000001',6),('105','마'))
        print('PASS re-import: only differences listed, only picked ones applied, id conflict on pick, old call unchanged')

    def test_rn_port_end_is_not_unpaired(self):
        rn=[r[:] for r in RS.SYS_RN]
        res=self.build('x',rn);self.assertTrue(res['ok'],res)
        c=self.cable('800000000001')['id']
        self.assertEqual(self.s.core(c,2)['core_id'],'7003','one number only but ends at the RN port (I_P1) -> fine')
        bad=[r[:] for r in RS.SYS_RN];at=next(i for i,r in enumerate(bad) if r[0]=='7003');bad.insert(at+1,['7004','(OK)회선 넷','','4','','','','',''])
        p=self.app.work_view_node_build(dict(name='x',table=bad))['value'];self.assertEqual([u['core_id'] for u in p['unpaired']],['7004'])
        only=[[RS.RN_NAME+'_300000001','','','','','','','',''],
              ['I_P1','사용','','7003','회선 셋 내역~RN','1800000001','','',''],
              ['U_P1','사용','','5005','가입자 하나 회선','1800000002','홍길동','010-0000-0000','시험시 시험동 1'],
              ['U_P2','사용','','7004','회선 넷 내역','','','',''],
              ['U_P3','대기','','','','','','',''],['U_P4','대기','','','','','','','']]
        nid=self.node(RS.RN_SHORT)['id']
        self.assertTrue(self.build(RS.RN_SHORT,only)['ok'])
        # re-import RN-only file with a different port: diff listed, not picked -> port kept
        only2=[r[:] for r in only];only2[3]=['U_P2','사용','','7099','다른 내역','','','','']
        p=self.app.work_view_node_build(dict(name=RS.RN_SHORT,table=only2))['value']
        d=[x for x in p['diffs'] if x['kind']=='port'];self.assertEqual([x['port'] for x in d],['U_P2'])
        with self.assertRaisesRegex(ValueError,'고르지 않아서'):self.commit(RS.RN_SHORT,only2,[])
        row=self.s.conn.execute("SELECT core_id,port_index FROM ports WHERE node_id=? AND label='U_P2'",(nid,)).fetchone()
        self.assertEqual(row[0],'7004','unpicked port diff kept')
        print('PASS RN: core ending at a port is not unpaired, unpicked port diff kept')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.assertTrue(self.build('가함체',FIRST)['ok'])
        page=self.app.work_view_text(live='T')
        preview=self.app.work_view_node_build(dict(name='가함체',table=AGAIN))
        empty=self.app.work_view_node_build({})
        text='\n'.join('\t'.join(r) for r in AGAIN)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(preview=preview,empty=empty,text=text),ensure_ascii=False,default=str),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('BUILD_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.path.join(os.environ['BUILD_SHOT'],'reimport.png'))
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: re-import shows one table of differences only, filter, pick file, save sends picks')

    def test_browser_unpaired(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        bad=self.app.work_view_node_build(dict(name='가함체',table=ONE))
        fixed=[r[:] for r in ONE];fixed[6][3]='9'
        good=self.app.work_view_node_build(dict(name='가함체',table=fixed))
        cut=self.app.work_view_node_build(dict(name='가함체',table=FIRST))
        empty=self.app.work_view_node_build({})
        text='\n'.join('\t'.join(r) for r in ONE)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(bad=bad,good=good,cut=cut,empty=empty,text=text),ensure_ascii=False,default=str),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_UNPAIRED_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('BUILD_SHOT'):
                for n in ('unpaired1.png','unpaired2.png'):
                    if (d/n).exists():shutil.copy(d/n,os.path.join(os.environ['BUILD_SHOT'],n))
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: unpaired row red + dashed empty cell, save disabled, typing the number turns it green, x removes a row')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:Number(process.env.BUILD_SCALE||1)});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_build')res=b&&b.table?A.preview:A.empty;
    else if(name==='edit')res={ok:true,result:{text:'다시 넣기',node:''}};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  await pg.click('#moreBtn');await pg.click('#fileIn');
  await pg.waitForSelector('#bdPaste summary',{timeout:5000});await pg.click('#bdPaste summary');
  await pg.waitForSelector('#bdGrid input[data-r="0"][data-c="0"]',{timeout:5000});
  await pg.evaluate(t=>{const c=document.querySelector('#bdGrid input[data-r="0"][data-c="0"]');c.focus();const dt=new DataTransfer();dt.setData('text/plain',t);c.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))},A.text);
  await pg.fill('#buildBox [data-k="bdname"]','가함체');
  await pg.waitForSelector('#bdChkBox .rd-tbl',{timeout:5000});
  const D=A.preview.value.diffs;
  check((await pg.$$('#bdChkBox .rd-tbl tbody tr')).length===D.length,'one row per difference');
  const box=await pg.innerText('#bdChkBox');check(box.includes('다른 곳 '+D.length+'개')&&box.includes('같은 것 1줄'),'summary: '+box.slice(0,200));
  check(!(await pg.$('#bdChkBox .bk-table')),'no full core table');
  await pg.click('[data-rdk="link"]');
  check((await pg.$$('#bdChkBox .rd-tbl tbody tr')).length===D.filter(d=>d.kind==='link'||d.kind==='unlink').length,'filter link');
  const lk=D.find(d=>d.kind==='link');
  await pg.click(`[data-rdp="${lk.key}"][data-v="1"]`);
  check(await pg.$eval(`[data-rdp="${lk.key}"][data-v="1"]`,e=>e.classList.contains('on')),'picked file');
  await pg.click('[data-rdk=""]');
  check((await pg.innerText('#bdChkBox')).includes('파일로 1개'),'count');
  await pg.screenshot({path:path.join(dir,'shot.png'),clip:await pg.$eval('#side',e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:Math.min(r.height,900)}})});
  await pg.click('#bdChkBox [data-act="bdsave"]');
  await pg.waitForTimeout(300);
  const e=calls.find(c=>c[0]==='edit');check(e&&e[1].op==='node_build'&&JSON.stringify(e[1].picks)===JSON.stringify([lk.key]),'save sends picks: '+JSON.stringify(e&&e[1].picks));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


BROWSER_UNPAIRED_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:950},deviceScaleFactor:Number(process.env.BUILD_SCALE||1)});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_build'){if(!b||!b.table)res=A.empty;else if(b.table.length<7)res=A.cut;else res=(b.table[6][3]==='9')?A.good:A.bad}
    else if(name==='edit')res={ok:true,result:{text:'넣음',node:''}};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  await pg.click('#moreBtn');await pg.click('#fileIn');
  await pg.waitForSelector('#bdPaste summary',{timeout:5000});await pg.click('#bdPaste summary');
  await pg.waitForSelector('#bdGrid input[data-r="0"][data-c="0"]',{timeout:5000});
  await pg.evaluate(t=>{const c=document.querySelector('#bdGrid input[data-r="0"][data-c="0"]');c.focus();const dt=new DataTransfer();dt.setData('text/plain',t);c.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))},A.text);
  await pg.fill('#buildBox [data-k="bdname"]','가함체');
  await pg.waitForSelector('#bdGrid tr.g-bad',{timeout:5000});
  check(await pg.$eval('#bdGrid tr.g-bad input',e=>e.dataset.r)==='6','red row = grid row 7');
  check(await pg.$('#bdGrid input[data-r="6"][data-c="3"]').then(e=>e.evaluate(x=>x.closest('td').classList.contains('g-need'))),'empty opposite cell dashed');
  check((await pg.innerText('#upAlert')).includes('짝 없는 코어 1줄'),'red alert');
  check(await pg.$eval('[data-act="bdsave"]',e=>e.disabled),'save disabled');
  await pg.evaluate(()=>{const i=document.querySelector('#bdGrid input[data-r="6"]');i.scrollIntoView({block:'center'})});
  await pg.screenshot({path:path.join(dir,'unpaired1.png'),clip:await pg.$eval('#side',e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:Math.min(r.height,950)}})});
  // force-click save -> nothing sent
  await pg.evaluate(()=>buildSave());await pg.waitForTimeout(100);check(!calls.some(c=>c[0]==='edit'),'blocked: no save call');
  await pg.fill('#bdGrid input[data-r="6"][data-c="3"]','9');
  await pg.waitForSelector('#bdGrid tr.g-fixed',{timeout:5000});
  check(!(await pg.$('#bdGrid tr.g-bad')),'no red row left');
  check(!(await pg.$eval('[data-act="bdsave"]',e=>e.disabled)),'save enabled again');
  await pg.evaluate(()=>{const i=document.querySelector('#bdGrid input[data-r="6"]');i.scrollIntoView({block:'center'})});
  await pg.screenshot({path:path.join(dir,'unpaired2.png'),clip:await pg.$eval('#side',e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:Math.min(r.height,950)}})});
  // back to unpaired, then x removes the row
  await pg.fill('#bdGrid input[data-r="6"][data-c="3"]','');
  await pg.waitForSelector('#bdGrid tr.g-bad .g-del',{timeout:5000});
  await pg.click('#bdGrid tr.g-bad .g-del');
  await pg.waitForTimeout(400);
  check(!(await pg.$('#bdGrid tr.g-bad')),'row removed');
  check(await pg.inputValue('#bdGrid input[data-r="6"][data-c="0"]')==='','row 7 gone');
  await pg.click('[data-act="bdsave"]');await pg.waitForTimeout(300);
  const e=calls.find(c=>c[0]==='edit');check(e&&e[1].table.length===6,'saved without the removed row: '+JSON.stringify(e&&e[1].table));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    unittest.main(verbosity=1)
