"""V512 선번조사결과입력 표 (user 2026-12-27):
- 열 제목 케이블 고르기 상자 = 칸 너비 가득, 글은 두 줄(방향 함체 / 규격·케이블ID)로 잘리지 않음, 사용법 글은 접힘
- 다른 열에서 이미 고른 케이블(신호 열 포함)은 목록에서 회색(disabled)
- 「📶 신호」 열: ON·OFF = 그 줄에 적은 케이블 번호에만 신호 (V329), 빈 칸은 그대로, 미리보기에 보임, 되돌리기로 함께 돌아옴
Prints ASCII only (Windows console)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow']


class SurveySignalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF 강남국사 본관 아주 긴 이름',0,0);self.nb=b.add_node('2',300,0);self.nc=b.add_node('함체 C 역삼동',300,300)
        self.k=b.add_cable(self.na,self.nb,'K-01','36C','기설');self.r=b.add_cable(self.nb,self.nc,'K-02','144C','기설')
        self.r2=b.add_cable(self.nb,self.nc,'','144C','기설')  # same direction twice, no cable ID
        for n in (1,2,3):put(b,self.k,n,f'ID{n}');put(b,self.r,n,f'ID{n}')
        b.close()
        self.app=FakeApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def sig(self,cable,n):
        return str(self.app.store.core(cable,n)['signal'] or '')

    def test_signal_words(self):
        f=W.work_view_bulk_signal
        self.assertEqual([f('ON'),f('o'),f('있음'),f(' off '),f('X'),f('없음'),f(''),f('?')],['on','on','on','off','off','off','',None])

    def test_signal_preview_save_undo(self):
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r,'@@SIG'],['','','1','1','ON'],['','','2','2',''],['','','3','','off']]
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=t,replace=True))['value']
        self.assertEqual([c['kind'] for c in p['columns']][-1],'signal')
        self.assertEqual(p['signals'],3,p)
        r1=next(r for r in p['rows'] if r['row']==2)
        self.assertEqual([c['signal'] for c in r1['slots']],[['','on'],['','on']])
        self.assertIn('신호',r1['message'])
        self.assertEqual(self.sig(self.k,1),'','preview writes nothing')
        res=self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True));self.assertTrue(res['ok'],res)
        self.assertEqual((self.sig(self.k,1),self.sig(self.r,1)),('on','on'))
        self.assertEqual((self.sig(self.k,2),self.sig(self.r,2)),('',''),'blank = unchanged')
        self.assertEqual((self.sig(self.k,3),self.sig(self.r,3)),('off',''),'only the written number (V329)')
        self.assertEqual(self.sig(self.k,4),'')
        # undo -> signals back with the links
        log=self.app.work_view_node_bulk(dict(view='before',node=self.nb))['value']['log']
        self.assertTrue(self.app.work_view_edit(dict(op='node_bulk_undo',view='before',id=log[0]['id']))['ok'])
        self.assertEqual((self.sig(self.k,1),self.sig(self.r,1),self.sig(self.k,3)),('','',''))
        # blank keeps an existing signal
        self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True))
        self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=[t[0],['','','1','1','']],replace=True))
        self.assertEqual(self.sig(self.k,1),'on')

    def test_signal_only_change_and_bad_word(self):
        t=[['코어ID','코어명','@@'+self.k,'@@'+self.r,'@@SIG'],['','','1','1','']]
        self.assertTrue(self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True))['ok'])
        t[1][4]='ON'
        p=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=t,replace=True))['value']
        self.assertEqual(p['counts']['change'],1,'signal-only row counts as a change: '+json.dumps(p['counts']))
        self.assertTrue(self.app.work_view_edit(dict(op='node_bulk',view='before',node=self.nb,table=t,replace=True))['ok'])
        self.assertEqual(self.sig(self.k,1),'on')
        t[1][4]='maybe'
        bad=self.app.work_view_node_bulk(dict(view='before',node=self.nb,table=t,replace=True))['value']
        self.assertTrue(bad['counts']['error'] or bad['block'])

    def test_browser(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        empty=self.app.work_view_node_bulk(dict(view='before',node=self.nb))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(empty=empty),ensure_ascii=False,default=str),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__NB__',json.dumps(self.nb)).replace('__CAB__',json.dumps([self.k,self.r,self.r2])),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: header picker fills the column, two-line label, used cables disabled, signal column')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(r.request().url().includes('node_bulk')?A.empty:{ok:true})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(nb=>select('node',nb),__NB__);
  await pg.waitForSelector('#svOpen',{timeout:5000});await pg.click('#svOpen');await pg.waitForSelector('#svGrid',{timeout:5000});
  const CAB=__CAB__;
  const dirs=()=>pg.$$eval('#svGrid select[data-dir]',s=>s.map(x=>x.value));
  check(JSON.stringify(await dirs())===JSON.stringify([...CAB,'SIG']),'columns = cables + signal: '+JSON.stringify(await dirs()));
  check(!(await pg.$eval('.sv-help',d=>d.open)),'help text folded');
  await pg.click('[data-act="svcolm"]');
  const geo=await pg.$$eval('#svGrid th.dir',ts=>ts.map(t=>{const l=t.querySelector('.dsel'),s=t.querySelector('select'),dl=t.querySelector('.dl'),x=t.querySelector('.x');
    return {th:t.offsetWidth,lab:l.offsetWidth,sel:s.offsetWidth,clip:dl.scrollWidth>dl.clientWidth+1,x:x?x.offsetWidth:0,text:dl.innerText}}));
  geo.forEach((g,i)=>{check(g.lab>=g.th-44,'picker fills column '+i+': '+JSON.stringify(g));check(g.sel>=g.lab-2,'select covers label '+i);check(!g.clip,'label not clipped '+i);check(g.x<30,'x button small '+i+': '+g.x)});
  check(geo[0].text.includes('MDF') && geo[0].text.includes('36C'),'two-line label: '+geo[0].text);
  check(await pg.evaluate(()=>{const s=document.querySelector('#svGrid select[data-dir="0"]');const r=s.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===s}),'click opens the select');
  const opts=await pg.$$eval('#svGrid select[data-dir="4"] option',o=>o.map(x=>[x.value,x.disabled]));
  const dis=Object.fromEntries(opts);
  check(dis[CAB[0]]&&dis[CAB[1]]&&dis[CAB[2]]&&dis['SIG']&&!dis[''],'used cables + signal disabled: '+JSON.stringify(opts));
  const own=Object.fromEntries(await pg.$$eval('#svGrid select[data-dir="1"] option',o=>o.map(x=>[x.value,x.disabled])));
  check(!own[CAB[1]],'own choice not disabled');
  const t1=await pg.$$eval('#svGrid select[data-dir="1"] option',o=>o.map(x=>x.text));
  check(t1.filter(x=>x.includes('144C')).length===2&&new Set(t1).size===t1.length,'two cables to the same 함체 are told apart: '+JSON.stringify(t1));
  await pg.selectOption('#svGrid select[data-dir="0"]','');
  const after=Object.fromEntries(await pg.$$eval('#svGrid select[data-dir="4"] option',o=>o.map(x=>[x.value,x.disabled])));
  check(!after[CAB[0]],'freed cable is pickable again');
  const sig=await pg.$('#svGrid td.sig input[data-r="0"]');check(!!sig,'signal cells');
  await sig.fill('on');check((await sig.getAttribute('class'))==='sg-on','ON colour');
  await sig.fill('zz');check((await sig.getAttribute('class'))==='sg-bad','bad word marked');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
