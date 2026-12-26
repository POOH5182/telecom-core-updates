"""V365 RN 내부 입력 + RN 차수 (HTML RN 창).

- 규격 문자열을 그대로 읽는다: 1:4 / 1-8:4 / 1-2-8:4 / 1-3-8:4 / (1:2:8/4RN)
- 사용+코어ID = 포트가 코어의 끝, 같은 코어ID 케이블 코어와 자동 연결
- 대기 = 무시, 사용인데 코어ID·내역 없음 = 가입자만, 규격보다 큰 번호 = 규격 밖
- 가입자 「이름 / 번호 / 주소」를 칸으로 나눔, 엑셀 복사
- 차수: 입력 포트 코어ID가 위 RN 분배 포트와 같으면 위+1, 아니면 규격으로 추정
(테스트 데이터는 모두 지어낸 값)"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow']


class RnApp(FakeApp):
    work_view_rn_ports=code['App'].work_view_rn_ports


FIRST='\n'.join([
    'I_P1\t사용\tF100\t국사~RN가(1:2:8/4RN)\t',
    'M_P1\t사용\tF200\tRN가(1:2:8/4RN)~RN나_RN 1-8:4\t',
    'M_P2\t대기\t\t\t',
    'S_P1\t사용\tF301\tRN가(1:2:8/4RN)~가입자1\t홍길동 / 500000000001 / 어느시 어느동 1',
    'S_P2\t대기\t\t\t',
    'S_P9\t사용\t\t\t테스트상사 / 500000000009 / 어느시 어느동 9',
    'S_P11\t사용\tF311\tRN가(1:2:8/4RN)~어디\t다른회사 / 500000000011 / 어느시 11',
    'U_P1\t대기\t\t\t'])
SECOND='\n'.join([
    'I_P1\t사용\tF200\tRN가(1:2:8/4RN)~RN나_RN 1-8:4\t',
    'M_P1\t사용\tF400\tRN나_RN 1-8:4~RN다_RN 1:4\t',
    'U_P1\t대기\t\t\t'])
THIRD='I_P1\t사용\tF400\tRN나_RN 1-8:4~RN다_RN 1:4\t\nU_P1\t대기\t\t\t'


class RnPortTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.mdf=b.add_node('국사',0,0);self.r1=b.add_node('RN가',300,0,'rn');self.r2=b.add_node('RN나',600,0,'rn');self.r3=b.add_node('RN다',900,0,'rn')
        self.k1=b.add_cable(self.mdf,self.r1,'K-1','12C','기설');self.k2=b.add_cable(self.r1,self.r2,'K-2','12C','기설');self.k3=b.add_cable(self.r2,self.r3,'K-3','12C','기설')
        put(b,self.k1,1,'F100');put(b,self.k2,3,'F200');put(b,self.k3,5,'F400')
        b.conn.commit();b.close()
        self.app=RnApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def save(self,node,text,spec=''):
        res=self.app.work_view_edit(dict(op='rn_ports',view='before',node=node,text=text,spec=spec));self.assertTrue(res['ok'],res);return res

    def test_spec_parse(self):
        P=W.rn_spec_parse
        self.assertEqual(P('1:4'),dict(m=0,s=0,u=4,text='1:4'))
        self.assertEqual(P('1-8:4'),dict(m=8,s=0,u=4,text='1-8:4'))
        self.assertEqual(P('1-2-8:4'),dict(m=2,s=8,u=4,text='1-2-8:4'))
        self.assertEqual(P('1-3-8:4'),dict(m=3,s=8,u=4,text='1-3-8:4'))
        self.assertEqual(P('1:2:8/4RN')['text'],'1-2-8:4')
        self.assertEqual(W.rn_spec_labels(P('1-3-8:4'))[:5],['I_P1','M_P1','M_P2','M_P3','S_P1'])
        self.assertEqual(len(W.rn_spec_labels(P('1-3-8:4'))),1+3+8+4)
        with self.assertRaises(ValueError):P('2-8:4')
        self.assertEqual([W.rn_spec_level(x) for x in ('1-2-8:4','1-3-8:4','1-8:4','1:4')],[1,1,2,3])
        print('PASS spec strings read generically (1-3-8:4 -> I1 M3 S8 U4)')

    def test_preview_kinds_and_guess(self):
        res=self.app.work_view_rn_ports(dict(view='before',node=self.r1,text=FIRST,spec=''));self.assertTrue(res['ok'],res)
        v=res['value'];self.assertEqual(v['spec'],'1-2-8:4');self.assertEqual(v['guess_from'],'내역')
        kinds={r['port']:r['kind'] for r in v['rows']}
        self.assertEqual(kinds,{'I_P1':'use','M_P1':'use','M_P2':'idle','S_P1':'use','S_P2':'idle','S_P9':'out','S_P11':'out','U_P1':'idle'})
        s1=[r for r in v['rows'] if r['port']=='S_P1'][0];self.assertEqual((s1['name'],s1['no'],s1['addr']),('홍길동','500000000001','어느시 어느동 1'))
        joins={r['port']:r['join'] for r in v['rows']};self.assertEqual(joins['I_P1'],'join');self.assertEqual(joins['M_P1'],'join');self.assertEqual(joins['S_P1'],'nocable')
        self.assertEqual(self.app.store.conn.execute('SELECT COUNT(*) FROM ports WHERE node_id=? AND label=?',(self.r1,'I_P1')).fetchone()[0],0,'preview writes nothing')
        # spec typed by the user wins; with 12 S ports S_P9 becomes 가입자만, S_P11 사용
        v=self.app.work_view_rn_ports(dict(view='before',node=self.r1,text=FIRST,spec='1-2-12:4'))['value']
        kinds={r['port']:r['kind'] for r in v['rows']};self.assertEqual((kinds['S_P9'],kinds['S_P11']),('subonly','use'))
        print('PASS preview: use / idle / subscriber-only / out-of-spec, spec guessed from details')

    def test_save_joins_ports_and_levels(self):
        self.save(self.r1,FIRST);self.save(self.r2,SECOND);self.save(self.r3,THIRD)
        st=self.app.store
        labels=[r[0] for r in st.conn.execute('SELECT label FROM ports WHERE node_id=? ORDER BY port_index',(self.r1,))]
        self.assertEqual(labels,W.rn_spec_labels(W.rn_spec_parse('1-2-8:4')))
        row=st.conn.execute('SELECT core_id,detail FROM ports WHERE node_id=? AND label=?',(self.r1,'M_P1')).fetchone();self.assertEqual(row['core_id'],'F200')
        def linked(node,label,cable,n):
            i=st.conn.execute('SELECT port_index FROM ports WHERE node_id=? AND label=?',(node,label)).fetchone()[0]
            return bool(st.conn.execute('''SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?)
                OR (cable2_id=? AND core2_index=? AND cable1_id=? AND core1_index=?))''',(node,'PORT:'+node,i,cable,n,'PORT:'+node,i,cable,n)).fetchone())
        self.assertTrue(linked(self.r1,'I_P1',self.k1,1));self.assertTrue(linked(self.r1,'M_P1',self.k2,3))
        self.assertTrue(linked(self.r2,'I_P1',self.k2,3));self.assertTrue(linked(self.r2,'M_P1',self.k3,5));self.assertTrue(linked(self.r3,'I_P1',self.k3,5))
        info=W.rn_ports_info(st,self.r1)
        self.assertEqual(info['spec'],'1-2-8:4');self.assertEqual(info['counts']['out'],2)
        self.assertEqual({r['port'] for r in info['out']},{'S_P9','S_P11'})
        self.assertEqual([r['port'] for r in info['rows'] if r['kind']=='use'],['I_P1','M_P1','S_P1'])
        tsv=W.rn_ports_tsv(info).split('\r\n');self.assertEqual(tsv[0].split('\t'),['포트','구분','코어ID','코어내역','연결','가입자명','가입자번호','주소','번호','메모'])
        self.assertIn('규격 밖 · 시스템 기록 부정확',W.rn_ports_tsv(info))
        lv=W.rn_levels(st)
        self.assertEqual((lv[self.r1]['level'],lv[self.r2]['level'],lv[self.r3]['level']),(1,2,3))
        self.assertEqual(lv[self.r2]['parent'],self.r1)
        # re-entering with another spec keeps the link of a port whose name stays
        self.save(self.r1,FIRST,'1-3-8:4')
        self.assertTrue(linked(self.r1,'M_P1',self.k2,3));self.assertTrue(linked(self.r1,'I_P1',self.k1,1))
        print('PASS save: ports per spec, same-ID cable joins, subscriber/out lists, levels 1/2/3 by chain')

    def test_scene_level_and_page(self):
        self.save(self.r3,THIRD)
        scene=self.app.work_view_scene()
        node=[n for n in scene['nodes'] if n['id']==self.r3][0]
        self.assertEqual(node['rnlv']['level'],3,'1:4 alone -> 3차 by spec')
        html=W.work_view_html(scene,live=True) if hasattr(W,'work_view_html') else ''
        src=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("rnBox(n)","bindRn(n)","api('rn_ports'","edit('rn_ports'","class:'rn-level'"):self.assertIn(needle,src)
        print('PASS scene carries RN level; page has RN box, input and level badge')

    def test_browser_rn_input(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        self.save(self.r1,FIRST);self.save(self.r2,SECOND)
        page=self.app.work_view_text(live='T')
        info=self.app.work_view_rn_ports(dict(view='before',node=self.r1))
        prev=self.app.work_view_rn_ports(dict(view='before',node=self.r1,text=FIRST,spec=''))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(dict(info=info,prev=prev),ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__RN__',json.dumps(self.r1)).replace('__TEXT__',json.dumps(FIRST)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: RN level badge, RN box, paste -> preview -> save calls rn_ports')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='rn_ports')res=b&&b.text!==undefined?A.prev:A.info;
    if(name==='edit')res={ok:false,error:'test stop'};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>setView('before'));
  const lv=await pg.$$eval('g.rn-level text',x=>x.map(t=>t.textContent));
  check(lv.includes('1차')&&lv.includes('2차'),'level badges: '+JSON.stringify(lv)+' errors '+errors.join(' | '));
  await pg.evaluate(id=>select('node',id),__RN__);
  try{await pg.waitForSelector('#rnOpen',{timeout:5000})}catch(e){console.log('FAIL no RN box; errors: '+errors.join(' | ')+' side: '+(await pg.innerHTML('#side')).slice(0,1500));process.exit(1)}
  await pg.waitForFunction(()=>document.querySelector('#side .rn-head')&&document.querySelector('#side .rn-head').innerText.includes('규격 1-2-8:4'),null,{timeout:5000});
  check((await pg.innerText('#side .rn-head')).includes('RN 1차'),'RN panel shows level');
  if(process.env.RN_SHOT)await pg.screenshot({path:process.env.RN_SHOT,clip:{x:Math.max(0,(await pg.evaluate(()=>document.querySelector('#side').getBoundingClientRect().x))),y:0,width:560,height:300}});
  // V442: 「코어 접속 (두 케이블)」 on an RN offers 「RN 내부 (포트)」 as a side, ports listed by name
  try{await pg.waitForSelector('#spOpen',{timeout:5000})}catch(e){console.log('FAIL no splice button on RN; side: '+(await pg.innerText('#side')).slice(0,800));process.exit(1)}
  await pg.click('#spOpen');await pg.waitForSelector('#spBox');
  await pg.click('#spBox [data-spmode="range"]');  // V479: 눌러서 잇기가 기본, 번호 방식은 탭
  await pg.waitForFunction(()=>[...document.querySelectorAll('#spBox select[data-spk="b1"] option')].some(o=>o.textContent.startsWith('IN')),null,{timeout:5000});
  const sp=await pg.evaluate(()=>({b:document.querySelector('#spBox select[data-spk="b"]').selectedOptions[0].textContent,ports:[...document.querySelectorAll('#spBox select[data-spk="b1"] option')].map(o=>o.textContent)}));
  check(sp.b.includes('RN 내부')&&sp.ports.some(x=>x.startsWith('M_P1')),'splice tool RN side: '+JSON.stringify(sp));
  if(process.env.SP_SHOT)await (await pg.$('#spBox')).screenshot({path:process.env.SP_SHOT});
  await pg.click('#spClose');
  await pg.click('#rnOpen');await pg.waitForSelector('#rnText');
  await pg.fill('#rnText',__TEXT__);await pg.click('#rnCheck');
  await pg.waitForFunction(()=>document.querySelector('#bulkModal .bk-table'),null,{timeout:5000});
  const t=await pg.innerText('#bulkModal');
  check(t.includes('규격 밖')&&t.includes('홍길동')&&t.includes('500000000001'),'preview table: '+t.slice(0,400));
  check(!(await pg.$eval('#rnSave',b=>b.disabled)),'save enabled');
  await pg.click('#rnSave');
  await pg.waitForFunction(()=>document.querySelector('#rnMsg')&&document.querySelector('#rnMsg').textContent.includes('test stop'),null,{timeout:5000});
  const e=calls.find(x=>x[0]==='edit');check(e&&e[1].op==='rn_ports'&&e[1].text.includes('S_P11')&&e[1].spec==='1-2-8:4','edit call '+JSON.stringify(e&&e[1]).slice(0,200));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
