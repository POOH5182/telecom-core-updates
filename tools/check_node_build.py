"""V240/V241 표로 전도면 만들기 (HTML 작업도면 「표로 만들기」 탭).

함체 이름 + 그 함체 엑셀표 (A 코어ID / B 코어명 / C~ 「케이블ID/규격」 + 선번):
- 함체가 없으면 만들고, 케이블ID가 없으면 규격대로 만들어 반대쪽은 「끝 미정」
- 다른 함체 표에 같은 케이블ID가 나오면 끝 미정 자리를 그 함체로 옮겨 잇기
- 오류(규격 밖, 3개 이상, 다른 코어ID, 규격 없음)는 목록에, 그 줄은 넣지 않음
- 기록 하나씩 되돌리기 (나중 것부터), 후도면이 있으면 같이 반영
- V241: 입력은 엑셀 같은 칸 격자, 오른쪽 칸은 왼쪽 경계를 끌어 넓히기
- V243: 칸은 기본 500줄"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['workflow']

TABLE_A=[['코어ID','코어명','100000232939/72C','100003360045/72C','54655236/12C','606107827/12C'],
         ['11','가가가','1','9','',''],
         ['22','나나나','2','10','',''],
         ['33','다다다','3','11','',''],
         ['44','라라라','','4','12',''],
         ['55','마마마','','5','29',''],      # 12C 범위 밖
         ['66','바바바','','6','30',''],      # 12C 범위 밖
         ['77','사사사','','','7','51']]      # 12C 범위 밖
TABLE_B=[['코어ID','코어명','100003360045/72C','NEWCAB/24C','EXTRA/12C'],
         ['11','가가가','9','1'],
         ['99','충돌','10','2'],               # 10번은 이미 22
         ['33','다른이름','11','3'],           # 코어명 다름 -> 확인
         ['44','라라라','4','5','6']]          # 3개 -> 확인 필요


class NodeBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
        self.app=FakeApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder);self.app.cable_k=''
    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    @property
    def s(self):return self.app.store
    def build(self,name,table):return self.app.work_view_edit(dict(op='node_build',view='before',name=name,table=table))
    def node(self,name):
        rows=[n for n in self.s.nodes() if n['name']==name];self.assertEqual(len(rows),1,name);return rows[0]
    def cable(self,ident):
        rows=[c for c in self.s.cables() if c['cable_id']==ident];self.assertEqual(len(rows),1,ident);return rows[0]
    def core(self,ident,n):
        r=self.s.core(self.cable(ident)['id'],n);return (str(r['core_id'] or ''),str(r['detail'] or ''))
    def status(self):return self.app.work_view_node_build({})['value']['status']

    def test_preview_writes_nothing(self):
        p=self.app.work_view_node_build(dict(name='함체A',table=TABLE_A))['value']
        self.assertTrue(p['created']);self.assertEqual([c['action'] for c in p['columns']],['새로']*4)
        self.assertEqual([c['spec'] for c in p['columns']],['72C','72C','12C','12C'])
        st={r['row']:r['state'] for r in p['rows']}
        self.assertEqual(st,{2:'change',3:'change',4:'change',5:'change',6:'error',7:'error',8:'error'})
        self.assertEqual(p['made'],4);self.assertEqual(p['open_after'],4);self.assertEqual(p['total']['splices'],4)
        self.assertEqual(len([i for i in p['issues'] if i['kind']=='error']),3)
        self.assertEqual(list(self.s.nodes()),[],'preview does not write')

    def test_build_join_undo(self):
        res=self.build('함체A',TABLE_A);self.assertTrue(res['ok'],res)
        self.assertIn('함체 새로 만듦',res['result']['text']);self.assertIn('확인 필요 3건',res['result']['text'])
        a=self.node('함체A');self.assertEqual(len(self.s.nodes()),5,'함체 + 끝 미정 4')
        self.assertEqual(self.cable('100000232939')['size'],72);self.assertEqual(self.cable('54655236')['spec'],'12C')
        self.assertEqual(self.core('100000232939',1),('11','가가가'));self.assertEqual(self.core('100003360045',9),('11','가가가'))
        self.assertTrue(self.s.splice_for(a['id'],self.cable('100000232939')['id'],1))
        self.assertEqual(self.core('100003360045',4),('44','라라라'));self.assertEqual(self.core('54655236',12),('44','라라라'))
        self.assertEqual(self.core('100003360045',5),('',''),'error row left out')
        opens=W.work_view_build_open_ends(self.s);self.assertEqual(len(opens),4)
        st=self.status();self.assertEqual(len(st['open']),4);self.assertEqual(len([i for i in st['issues'] if i['kind']=='error']),3)
        # same table again -> nothing new
        with self.assertRaises(ValueError):self.build('함체A',TABLE_A)
        hole=[o for o in opens if o['cable_id']=='100003360045'][0];spot=self.s.node(hole['open'])
        res=self.build('함체B',TABLE_B);self.assertTrue(res['ok'],res)
        b=self.node('함체B');cab=self.cable('100003360045')
        self.assertEqual({cab['n1id'],cab['n2id']},{a['id'],b['id']},'joined A-B by cable ID')
        self.assertIsNone(self.s.node(hole['open']),'끝 미정 spot removed')
        self.assertEqual((b['x'],b['y']),(spot['x'],spot['y']),'B placed where the open end was')
        self.assertEqual(self.core('NEWCAB',1),('11','가가가'));self.assertTrue(self.s.splice_for(b['id'],cab['id'],9))
        self.assertEqual(self.core('NEWCAB',2),('',''),'conflict row left out');self.assertEqual(self.core('100003360045',10),('22','나나나'))
        self.assertEqual(self.core('100003360045',11),('33','다른이름'))
        st=self.status();kinds=[(i['name'],i['kind']) for i in st['issues']]
        self.assertIn(('함체B','conflict'),kinds);self.assertIn(('함체B','warn'),kinds);self.assertIn(('함체B','error'),kinds)
        self.assertEqual(len(st['open']),5,'A has 3 + B has 2 new')
        logs=st['log'];self.assertEqual([x['name'] for x in logs],['함체B','함체A']);self.assertNotIn('states',logs[0])
        # moving B is fine for undo; undoing A first is refused (B used its cable)
        self.app.work_view_edit(dict(op='node_move',view='before',node=b['id'],x=900,y=900))
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='node_build_undo',view='before',id=logs[1]['id']))
        r=self.app.work_view_edit(dict(op='node_build_undo',view='before',id=logs[0]['id']));self.assertTrue(r['ok'],r)
        self.assertFalse([n for n in self.s.nodes() if n['name']=='함체B'])
        self.assertEqual(len(W.work_view_build_open_ends(self.s)),4);self.assertEqual(self.core('100003360045',11),('33','다다다'))
        r=self.app.work_view_edit(dict(op='node_build_undo',view='before',id=logs[1]['id']));self.assertTrue(r['ok'],r)
        self.assertEqual(list(self.s.nodes()),[]);self.assertEqual(list(self.s.cables()),[])

    def test_errors(self):
        rn=self.s.add_node('RN1',0,0,'rn')
        with self.assertRaises(ValueError):self.build('RN1',TABLE_A)
        with self.assertRaises(ValueError):self.build('',TABLE_A)
        with self.assertRaises(ValueError):self.build('끝 미정',TABLE_A)
        # V247: the same cable ID twice = 중간 통과 (no error); a third time is an error
        p=self.app.work_view_node_build(dict(name='X',table=[['코어ID','코어명','K-9','K-8/12C','K-8/12C','K-8/12C'],['1','a','1','2','','']]))['value']
        self.assertIn('규격',p['columns'][0]['error']);self.assertEqual(p['columns'][2]['error'],'');self.assertIn('같은 케이블ID',p['columns'][3]['error'])
        self.assertEqual([c['pass_'] for c in p['columns'][1:3]],['in','out'])
        self.assertEqual(p['rows'][0]['state'],'error')
        # a cable ID already joining two 함체 -> new cable with a note
        self.build('A',[['코어ID','코어명','Z/12C'],['1','a','1']]);self.build('B',[['코어ID','코어명','Z/12C'],['1','a','1']])
        p=self.app.work_view_node_build(dict(name='C',table=[['코어ID','코어명','Z/12C'],['1','a','1']]))['value']
        self.assertEqual(p['columns'][0]['action'],'새로');self.assertIn('이미 A–B',p['columns'][0]['warn'])

    def test_mirror_to_after(self):
        shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        self.assertTrue(self.build('함체A',TABLE_A)['ok'])
        after=code['Store'](self.folder/'after.sqlite3')
        try:
            names=sorted(n['name'] for n in after.nodes());self.assertIn('함체A',names);self.assertEqual(len(names),5)
            cab=[c for c in after.cables() if c['cable_id']=='100003360045'][0]
            self.assertEqual(str(after.core(cab['id'],9)['core_id']),'11')
        finally:after.close()

    def test_scene_marks_open_end(self):
        self.build('함체A',TABLE_A)
        scene=self.app.work_view_live_scene()
        self.assertEqual(sum(1 for n in scene['nodes'] if n['open']),4)

    def test_page_has_tab(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('function buildPanel','표로 만들기','node_build_undo','끝 미정 케이블','도면에 넣기','if(qopen)','id="sideGrip"','function bdGridHtml','--side-w'):
            self.assertIn(mark,html)

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        empty=self.app.work_view_node_build({})
        preview=self.app.work_view_node_build(dict(name='함체A',table=TABLE_A))
        saved=self.build('함체A',TABLE_A)
        after=self.app.work_view_node_build({})
        text='\n'.join('\t'.join(r) for r in TABLE_A)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(empty=empty,preview=preview,saved=saved,after=after,text=text),ensure_ascii=False,default=str),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('BUILD_SHOT'):
                for name in ('shot1.png','shot2.png','shot3.png','shot4.png'):
                    if (d/name).exists():shutil.copy(d/name,os.path.join(os.environ['BUILD_SHOT'],name))
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: name + paste -> one save press (no preview) -> open ends + log')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:Number(process.env.BUILD_SCALE||1)});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],calls=[];let saved=false;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_build')res=b&&b.table?A.preview:(saved?A.after:A.empty);
    else if(name==='edit'){res=A.saved;saved=true}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  pg.on('dialog',d=>d.accept());
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  await pg.click('#moreBtn');await pg.click('#fileIn');  // V508: 파일 넣기는 ☰ 더보기 안
  await pg.waitForSelector('#bdPaste summary',{timeout:5000});
  // V435: 붙여 넣기 칸은 접혀 있음 (파일을 넣는 게 기본)
  check(!(await pg.isVisible('#bdGrid input[data-r="0"][data-c="0"]')),'paste grid folded');
  check(!(await pg.$('[data-act="bdclear"]')),'no clear button');
  await pg.click('#bdPaste summary');
  await pg.waitForSelector('#bdGrid input[data-r="0"][data-c="0"]',{timeout:5000});
  await pg.waitForTimeout(200);
  check(calls.some(c=>c[0]==='node_build'&&!c[1].table),'status loaded on open');
  // V243: the grid starts with 500 rows
  check((await pg.$$('#bdGrid tr')).length===501,'500 rows + header: '+(await pg.$$('#bdGrid tr')).length);
  // paste without a name -> asks for the name
  await pg.evaluate(t=>{const c=document.querySelector('#bdGrid input[data-r="0"][data-c="0"]');c.focus();const dt=new DataTransfer();dt.setData('text/plain',t);c.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))},A.text);
  await pg.waitForTimeout(150);
  // V435: 이름이 없으면 검사 안 함, 미리보기 버튼 없음
  check(!calls.some(c=>c[0]==='node_build'&&c[1].table),'no check without a name');
  check(!(await pg.$('[data-act="bdcheck"]'))&&!(await pg.innerText('#buildBox')).includes('미리보기'),'no preview button');
  await pg.click('[data-act="bdsave"]');await pg.waitForTimeout(150);
  check((await pg.innerText('#buildBox')).includes('함체 이름을 먼저'),'name required');
  check(!calls.some(c=>c[0]==='edit'),'nothing saved without a name');
  // V241: the paste lands in separate cells like Excel
  check(await pg.inputValue('#bdGrid input[data-r="0"][data-c="2"]')==='100000232939/72C','header cell C1');
  check(await pg.inputValue('#bdGrid input[data-r="1"][data-c="3"]')==='9','cell D2');
  check(await pg.inputValue('#bdGrid input[data-r="7"][data-c="5"]')==='51','cell F8');
  // edit one cell by hand, Enter moves down
  if(!(await pg.isVisible('#bdGrid input[data-r="2"][data-c="1"]')))await pg.click('#bdPaste summary');
  await pg.click('#bdGrid input[data-r="2"][data-c="1"]');await pg.keyboard.press('Enter');
  check(await pg.evaluate(()=>document.activeElement.dataset.r)==='3','Enter moves down');
  await pg.fill('#bdGrid input[data-r="3"][data-c="1"]','다다다');
  await pg.fill('#buildBox [data-k="bdname"]','함체A');
  // V435: 이름을 쓰면 바로 검사 (충돌 줄 빨간색)
  await pg.waitForSelector('#bdChkBox .bk-table',{timeout:5000});
  check(calls.some(c=>c[0]==='node_build'&&c[1].table&&c[1].name==='함체A'),'name typed -> auto check');
  await pg.click('[data-act="bdsave"]');
  // V598: 넣고 나면 파일 넣기 창은 닫히고 결과는 알림으로 · 기록은 위 「📂 파일 넣기」로 다시 열어 봐요
  // V600 (user picked 가): 넣고 나면 「넣은 파일」 정리 카드 = 결과 한 줄 + 요약 3줄 + 확인할 것만 (파일 넣기 칸·붙여넣기 칸 없음)
  await pg.waitForSelector('#buildBox .dn-sum',{timeout:5000});
  const card=await pg.innerText('#buildBox');
  check(card.includes('넣은 파일')&&card.includes('함체A')&&card.includes('케이블')&&card.includes('코어')&&(card.includes('8줄')||card.includes('7줄')),'result card: '+card);
  check(!(await pg.$('#buildBox #fiDrop'))&&!(await pg.$('#buildBox #bdPaste'))&&!card.includes('케이블 연결 0'),'no drop zone / paste box / number list on the card');
  check(card.includes('넣은 기록')&&card.includes('붙여 넣기로 넣기'),'small links');
  if(process.env.BUILD_SHOT)await pg.screenshot({path:path.join(process.env.BUILD_SHOT,'done-card.png'),clip:await pg.$eval('#side',e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:Math.min(r.height,900)}})});
  await pg.click('#bdClose');check(!(await pg.$('#buildBox')),'닫기 closes the card');
  await pg.evaluate(()=>openBuild());
  await pg.waitForFunction("document.querySelector('[data-bdu]')",null,{timeout:5000});
  const e=calls.find(c=>c[0]==='edit');check(e&&e[1].op==='node_build'&&e[1].view==='before'&&e[1].name==='함체A'&&e[1].table.length===8&&e[1].table[0][2]==='100000232939/72C'&&e[1].table[3][1]==='다다다','save call: '+JSON.stringify(e));
  await pg.screenshot({path:path.join(dir,'shot1.png')});
  const done=await pg.$eval('#buildBox',e=>e.textContent);check(done.includes('끝 미정 케이블')&&done.includes('100000232939')&&done.includes('되돌리기'),'after save: '+done);
  // V598: 쓰던 표가 없으면 다른 것을 누를 때 파일 넣기 창이 닫혀요 · 쓰던 표가 있으면 그대로
  await pg.evaluate(()=>{const n=Object.values(N)[0];select('node',n.id)});
  check(!(await pg.$('#buildBox')),'empty file panel closes when another item is picked');
  await pg.evaluate(()=>{select(null,null);openBuild();bdGrid=[['코어ID','코어명','K/12C'],['1','가','1']];const n=Object.values(N)[0];select('node',n.id);sel={kind:null,id:null};renderSide()});
  check(!!(await pg.$('#buildBox')),'panel with a table being typed stays');
  await pg.evaluate(()=>{bdGrid=[];bdText=''});
  check((await pg.$$('#map circle[stroke-dasharray="6 5"]')).length===4,'4 open-end spots drawn as dashed 함체 (V461)');
  check(!(await pg.$$eval('#map text',t=>t.some(x=>x.textContent==='?'))),'no ? mark on open ends (V461)');
  await pg.screenshot({path:path.join(dir,'shot3.png')});
  // V241: drag the right panel's left edge to widen it
  const w0=(await pg.$eval('#side',e=>e.getBoundingClientRect().width));
  const g=await pg.$eval('#sideGrip',e=>{const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+200]});
  await pg.mouse.move(g[0],g[1]);await pg.mouse.down();await pg.mouse.move(g[0]-300,g[1],{steps:5});await pg.mouse.up();
  const w1=(await pg.$eval('#side',e=>e.getBoundingClientRect().width));
  check(w1>w0+250,'panel wider: '+w0+' -> '+w1);
  check(await pg.evaluate(()=>localStorage.getItem('workSideWidth'))!==null,'width saved');
  await pg.screenshot({path:path.join(dir,'shot4.png')});
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
