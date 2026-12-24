"""V387 시스템 엑셀 「접속함체 코어연결 정보」 그대로 표로 만들기.

- 위 「■ 연결선로」(순번·선로ID·규격·연결 접속점·긍장) + 아래 「■ 코어연결정보」
  (코어ID·코어명·선로ID/규격…)에서 필요한 칸만 뽑고 다른 칸·줄은 무시
- 선로ID 반대쪽 = 연결 접속점 이름의 「임시 <이름>」 함체 (같은 이름은 함께 씀)
- 임시 함체 「확정」 = 이름에서 임시 빠짐, 같은 이름 함체가 있으면 합침
- 그 이름의 표를 넣으면 임시 함체가 그 함체가 됨 (저절로 확정)
All data here is made up."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_node_build as NB

W=NB.W

SYS_A=[['접속함체 코어연결 정보','','','','',''],
       ['■  연결선로','','','','',''],
       ['순번','선로ID','규격','연결 접속점','긍장(m)','비고'],
       ['1','900000000001','24C','가함체','100','x'],
       ['2','900000000002','24C','나함체','200',''],
       ['3','900000000003','12C','다함체','6',''],
       ['■  코어연결정보','','','','',''],
       ['코어ID','코어명','900000000001/24C','900000000002/24C','900000000003/12C','메모칸'],
       ['501','회선 하나','1','1','','무시'],
       ['502','회선 둘','2','2','',''],
       ['503','회선 셋','3','','5',''],
       ['','','','','',''],
       ['504','회선 넷','','7','6','']]
# 가함체 쪽 시스템 파일: 같은 선로 900000000001 (반대쪽 = 시험함체)
SYS_GA=[['■ 연결선로','','',''],
        ['선로ID','규격','연결 접속점','긍장'],
        ['900000000001','24C','시험함체','100'],
        ['900000000004','12C','나함체','50'],
        ['■ 코어연결정보','','',''],
        ['순번','코어ID','코어명','900000000001/24C','900000000004/12C'],
        ['1','501','회선 하나','1','1'],
        ['2','502','회선 둘','2','2']]


class SystemImportTests(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node;cable=NB.NodeBuildTests.cable;core=NB.NodeBuildTests.core

    def test_parse_only_needed(self):
        sys_=W.work_view_system_table(SYS_A)
        self.assertEqual(sys_['rows'][0],['코어ID','코어명','900000000001/24C','900000000002/24C','900000000003/12C'])
        self.assertEqual(len(sys_['rows']),5,'blank row skipped, memo column dropped')
        self.assertEqual(sys_['ends'],{'900000000001':'가함체','900000000002':'나함체','900000000003':'다함체'})
        self.assertIsNone(W.work_view_system_table([['코어ID','코어명','A/12C'],['1','x','1']]))
        g=W.work_view_system_table(SYS_GA)
        self.assertEqual(g['rows'][1],['501','회선 하나','1','1'],'코어ID column found even when not column A')

    def test_temp_nodes_and_confirm(self):
        res=self.build('시험함체',SYS_A);self.assertTrue(res['ok'],res)
        self.assertIn('임시 함체로 3개',res['result']['text'])
        names=sorted(n['name'] for n in self.s.nodes())
        self.assertEqual(names,sorted(['시험함체','임시 가함체','임시 나함체','임시 다함체']))
        self.assertEqual(self.core('900000000001',1),('501','회선 하나'));self.assertEqual(self.core('900000000003',6),('504','회선 넷'))
        t=self.node('임시 다함체');self.assertEqual(W.work_view_temp_name(t),'다함체');self.assertTrue(W.work_view_open_end(t))
        st=self.app.work_view_node_build({})['value']['status']
        self.assertEqual(sorted(o['temp'] for o in st['open']),['가함체','나함체','다함체'])
        scene=self.app.work_view_live_scene()
        self.assertEqual(sorted(n['temp'] for n in scene['nodes'] if n.get('temp')),['가함체','나함체','다함체'])
        r=self.app.work_view_edit(dict(op='node_temp_confirm',view='before',node=t['id']));self.assertTrue(r['ok'],r)
        d=self.node('다함체');self.assertEqual(W.work_view_temp_name(d),'');self.assertFalse(W.work_view_open_end(d))
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='node_temp_confirm',view='before',node=d['id']))

    def test_file_of_temp_name_confirms(self):
        self.assertTrue(self.build('시험함체',SYS_A)['ok'])
        ga=self.node('임시 가함체')['id']
        res=self.build('가함체',SYS_GA);self.assertTrue(res['ok'],res)
        self.assertIn('임시 함체 확정',res['result']['text'])
        self.assertEqual(self.node('가함체')['id'],ga,'the 임시 함체 itself became 가함체')
        self.assertEqual(len([c for c in self.s.cables() if c['cable_id']=='900000000001']),1,'same 선로 not doubled')
        self.assertTrue(self.s.splice_for(ga,self.cable('900000000001')['id'],1))
        # 900000000004 -> 나함체: the existing 「임시 나함체」 is reused
        self.assertEqual(len([n for n in self.s.nodes() if n['name']=='임시 나함체']),1)
        self.assertEqual(len(self.s.node_cables(self.node('임시 나함체')['id'])),2)

    def test_confirm_merges_into_real(self):
        self.assertTrue(self.build('시험함체',SYS_A)['ok'])
        with self.s.action('real'):real=self.s.add_node('다함체',900,900,'hamche')
        t=self.node('임시 다함체')['id']
        r=self.app.work_view_edit(dict(op='node_temp_confirm',view='before',node=t));self.assertTrue(r['ok'],r)
        self.assertIsNone(self.s.node(t));self.assertIn(real,(self.cable('900000000003')['n1id'],self.cable('900000000003')['n2id']))

    def test_existing_real_end_joins_directly(self):
        self.assertTrue(self.build('나함체',[['코어ID','코어명','OTHER/12C'],['1','x','1']])['ok'])
        res=self.build('시험함체',SYS_A);self.assertTrue(res['ok'],res)
        real=self.node('나함체')['id'];c=self.cable('900000000002')
        self.assertIn(real,(c['n1id'],c['n2id']));self.assertFalse([n for n in self.s.nodes() if n['name']=='임시 나함체'])

    def test_browser_reads_system_file(self):
        import check_file_import as FI
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'시험함체_24C_123.xlsx').write_bytes(FI.xlsx([('Table 1',SYS_A)]))
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
            self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
            g=json.loads([x for x in r.stdout.splitlines() if x.startswith('GROUP ')][0][6:])
            self.assertIn('OVERLAYOK',r.stdout,r.stdout[-800:])
        self.assertEqual(g['name'],'시험함체');self.assertTrue(g['system'])
        res=self.build(g['name'],g['table']);self.assertTrue(res['ok'],res)
        self.assertEqual(sorted(n['name'] for n in self.s.nodes()),sorted(['시험함체','임시 가함체','임시 나함체','임시 다함체']))
        print('PASS browser reads the system sheet whole; file name before _ = enclosure name')

    def _old_open_end(self):
        """An older 끝 미정 copy of 900000000003 at 다른함체 (as entered before V387)."""
        with self.s.action('old'):
            o=self.s.add_node('다른함체',50,50,'hamche');h=self.s.add_node('끝 미정',90,50,'hamche')
            self.s.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',('{"openEnd": true}',h))
            c=self.s.add_cable(o,h,'900000000003','12C','기설');self.s._write_core(c,5,['503','회선 셋','','',''])
        return o

    def test_existing_pair_joins(self):
        self.assertTrue(self.build('시험함체',SYS_A)['ok'])
        o=self._old_open_end()
        self.assertEqual(len(W.work_view_open_pairs(self.s)),1)
        self.assertEqual(self.app.work_view_live_scene()['open_pairs'],1)
        r=self.app.work_view_edit(dict(op='open_pairs_join',view='before'));self.assertTrue(r['ok'],r)
        c=self.cable('900000000003');t=self.node('시험함체')['id']
        self.assertEqual({c['n1id'],c['n2id']},{o,t})
        self.assertEqual(self.core('900000000003',5),('503','회선 셋'));self.assertEqual(self.core('900000000003',6),('504','회선 넷'))
        self.assertTrue(self.s.splice_for(t,c['id'],5),'splice at 시험함체 kept')
        names=[n['name'] for n in self.s.nodes()];self.assertNotIn('임시 다함체',names);self.assertNotIn('끝 미정',names)

    def test_pair_with_clash_joined_and_marked(self):
        self.assertTrue(self.build('시험함체',SYS_A)['ok'])
        o=self._old_open_end()
        old=[x for x in self.s.cables() if x['cable_id']=='900000000003' and o in (x['n1id'],x['n2id'])][0]
        with self.s.action('x'):self.s._write_core(old['id'],6,['999','딴것','','',''])
        r=self.app.work_view_edit(dict(op='open_pairs_join',view='before'));self.assertTrue(r['ok'],r)
        c=self.cable('900000000003');jc=W.work_view_join_clashes(self.s)
        self.assertEqual(list(jc),[f"{c['id']}#6"]);x=jc[f"{c['id']}#6"]
        self.assertEqual({x['keep']['id'],x['other']['id']},{'504','999'})
        self.assertEqual({x['keep']['name'],x['other']['name']},{'시험함체','다른함체'})
        self.assertIn('jclash',self.app.work_view_live_scene())
        pick='keep' if x['keep']['id']=='999' else 'other'
        r=self.app.work_view_edit(dict(op='join_clash_pick',view='before',cable=c['id'],n=6,pick=pick));self.assertTrue(r['ok'],r)
        self.assertEqual(self.core('900000000003',6),('999','딴것'));self.assertEqual(W.work_view_join_clashes(self.s),{})

    def test_build_joins_pair(self):
        self._old_open_end()
        res=self.build('시험함체',SYS_A);self.assertTrue(res['ok'],res)
        self.assertEqual(len([c for c in self.s.cables() if c['cable_id']=='900000000003']),1)

    def test_new_nodes_on_grid(self):
        self.assertTrue(self.build('시험함체',SYS_A)['ok']);self.assertTrue(self.build('가함체',SYS_GA)['ok'])
        self.assertTrue(self.build('딴함체',[['코어ID','코어명','ZZ/12C'],['1','x','1']])['ok'])
        for n in self.s.nodes():
            self.assertEqual((float(n['x'])%40,float(n['y'])%40),(0.0,0.0),(n['name'],n['x'],n['y']))

    def test_rename_temp_confirms(self):
        self.assertTrue(self.build('시험함체',SYS_A)['ok'])
        t=self.node('임시 다함체')['id']
        # same name (e.g. only 규격 changed) -> still 임시
        r=self.app.work_view_edit(dict(op='node_info',view='before',node=t,name='다함체',status='기설'));self.assertTrue(r['ok'],r)
        self.assertEqual(self.s.node(t)['name'],'임시 다함체');self.assertTrue(W.work_view_temp_name(self.s.node(t)))
        # another name -> confirmed by itself
        r=self.app.work_view_edit(dict(op='node_info',view='before',node=t,name='다함체-1',status='기설'));self.assertTrue(r['ok'],r)
        n=self.s.node(t);self.assertEqual(n['name'],'다함체-1');self.assertEqual(W.work_view_temp_name(n),'');self.assertFalse(W.work_view_open_end(n))
        # renamed to an existing 함체 name -> merged into it
        g=self.node('임시 가함체')['id'];real=self.node('시험함체')['id']
        with self.s.action('real'):other=self.s.add_node('진짜함체',800,800,'hamche')
        r=self.app.work_view_edit(dict(op='node_info',view='before',node=g,name='진짜함체',status='기설'));self.assertTrue(r['ok'],r)
        self.assertIsNone(self.s.node(g));c=self.cable('900000000001');self.assertEqual({c['n1id'],c['n2id']},{other,real})

    def test_preview_rn_inside(self):
        # V435: 파일 넣기 검사 화면 — RN이면 포트마다 안 연결 (이어진 케이블 코어 / 안 이어짐 / 가입자)
        import check_rn_system_import as RS
        p=self.app.work_view_node_build(dict(name='x',table=RS.SYS_RN))['value']
        L={x['port']:x for x in p['rn']['list']}
        self.assertEqual(L['I_P1']['state'],'join');self.assertIn('800000000001 2번',L['I_P1']['to'])
        self.assertEqual(L['U_P1']['state'],'open');self.assertEqual(L['U_P1']['core_id'],'5005');self.assertIn('홍길동',L['U_P1']['sub'])
        self.assertTrue(L['U_P1']['note'])
        self.assertEqual(list(self.s.nodes()),[],'preview does not write')
        cols={c['name']:c for c in p['columns']}
        self.assertTrue(all('temp' in c for c in cols.values()))
        print('PASS check screen: RN ports show joined cable core / not joined / subscriber')

    def test_page_marks(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('function fiSystem','function fiSysName','function tempBtn','node_temp_confirm','n.open&&!n.temp','function joinOpenPairs','open_pairs_join','function jcBox','join_clash_pick','코어ID 다름','window.fiOverlayOff','다른 이름으로 바꿔 저장하면 저절로 확정'):
            self.assertIn(mark,html)


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage();const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  // V435: 표가 오면 검사 결과 (충돌 줄 하나 + RN 포트 목록)
  const PREV={name:'시험함체',kind:'rn',created:true,counts:{change:1,same:0,conflict:1,error:0},issues:[],
    columns:[{col:'C',title:'900000000001/24C',kind:'cable',cable:'c1',name:'900000000001',spec:'24C',action:'새로',temp:'임시 가함체',other:'',error:'',warn:''},
             {col:'D',title:'900000000002/24C',kind:'cable',cable:'c2',name:'900000000002',spec:'24C',action:'이음',other:'나함체',error:'',warn:''}],
    rows:[{row:2,core_id:'501',detail:'회선 하나',cells:{C:'1'},slots:[{cable:'c1',n:1,before:['',''],after:['501','회선 하나'],changed:true}],state:'change',message:'저장'},
          {row:3,core_id:'502',detail:'회선 둘',cells:{C:'2'},slots:[{cable:'c1',n:2,before:['999',''],after:['999',''],changed:false}],state:'conflict',message:'충돌: 이미 999'}],
    rn:{line:'장비ID 1',list:[{port:'I_P1',core_id:'501',detail:'회선 하나',sub:'',to:'900000000001 1번 (가함체 쪽)',state:'join',note:''},
                             {port:'U_P1',core_id:'777',detail:'',sub:'홍길동',to:'',state:'open',note:'같은 코어ID 케이블 코어가 없어요'}]}};
  const calls=[];
  await pg.route('**/api/**',r=>{const n=r.request().url().split('/api/')[1].split('?')[0];const b=r.request().postData()?JSON.parse(r.request().postData()):{};calls.push([n,b]);
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:n==='node_build'&&b.table?PREV:{status:{}}})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const f=fs.readdirSync(dir).find(x=>x.endsWith('.xlsx'));
  const g=await pg.evaluate(async([n,b])=>{const u=Uint8Array.from(atob(b),c=>c.charCodeAt(0));const gs=fiGroups(await fiRead(n,u.buffer,true));
    return gs.length===1?Object.assign(gs[0],{name:gs[0].system?fiSysName(fiBase(n)):fiBase(n)}):{bad:gs.length}},[f,fs.readFileSync(path.join(dir,f)).toString('base64')]);
  console.log('GROUP '+JSON.stringify(g));if(errors.length){console.log('FAIL '+errors.join(' | '));process.exit(1)}
  // V397: the drop overlay closes by itself when dragover stops (dropped outside / Esc / lost dragleave)
  const dt=await pg.evaluateHandle(()=>{const d=new DataTransfer();d.items.add(new File(['x'],'a.csv'));return d});
  await pg.dispatchEvent('body','dragenter',{dataTransfer:dt});await pg.dispatchEvent('body','dragover',{dataTransfer:dt});
  const on1=await pg.evaluate(()=>document.body.classList.contains('fi-over'));await pg.waitForTimeout(900);
  const on2=await pg.evaluate(()=>document.body.classList.contains('fi-over'));
  if(!on1||on2){console.log('FAIL overlay '+on1+' '+on2);process.exit(1)}
  // V435: 파일을 넣으면 바로 검사 → 충돌 줄 빨간색, 케이블 연결, RN 포트 연결 / 지우기 없음 / 도면에 넣기는 함체 이름 위
  await pg.evaluate(async([n,b])=>{const u=Uint8Array.from(atob(b),c=>c.charCodeAt(0));setView('before');await importFiles([new File([u],n)])},[f,fs.readFileSync(path.join(dir,f)).toString('base64')]);
  await pg.waitForSelector('#bdChkBox tr.bk-conflict',{timeout:5000});
  const v=await pg.evaluate(()=>{const s=document.getElementById('side'),h=s.innerHTML,box=document.getElementById('bdChkBox');
    return {order:[h.indexOf('data-act="bdsave"'),h.indexOf('data-k="bdname"')],clear:!!s.querySelector('[data-act="bdclear"]'),acts:[...s.querySelectorAll('#buildBox button.primary')].map(b=>b.textContent),
      red:getComputedStyle(box.querySelector('tr.bk-conflict td')).backgroundColor,txt:box.innerText,first:box.querySelector('#bdChkRows tbody tr').className,
      grid:document.getElementById('bdPaste').open,name:s.querySelector('[data-k="bdname"]').value}});
  const bad=[];if(!(v.order[0]>0&&v.order[0]<v.order[1]))bad.push('order '+v.order);if(v.clear)bad.push('clear button');
  if(v.acts.join('|')!=='도면에 넣기')bad.push('actions '+v.acts.join('|'));if(v.red!=='rgb(253, 236, 236)')bad.push('red '+v.red);
  if(v.first!=='bk-conflict')bad.push('red rows first '+v.first);if(v.grid)bad.push('grid open');if(v.name!=='시험함체')bad.push('name '+v.name);
  ['빨간 줄 1개','임시 가함체','나함체','RN 안 연결','I_P1','900000000001 1번','안 이어짐','홍길동'].forEach(w=>{if(!v.txt.includes(w))bad.push('missing '+w)});
  if(!calls.some(c=>c[0]==='node_build'&&c[1].table&&c[1].name==='시험함체'))bad.push('no auto check');
  if(bad.length){console.log('FAIL check screen '+bad.join(' / '));process.exit(1)}
  // V434: no 「표로 만들기」 tab; 「📂 파일 넣기」 opens the same screen (and unfolds the right side)
  const t=await pg.evaluate(()=>{setView('before');sel={kind:null,id:null};sideTab='work';renderSide();const noTab=!document.querySelector('[data-tab="build"]');
    setSideOff(true);document.getElementById('fileIn').click();return [noTab,sideTab,!!document.getElementById('buildBox'),document.body.classList.contains('side-off'),document.getElementById('fileIn').style.display]});
  if(!(t[0]&&t[1]==='build'&&t[2]&&!t[3]&&t[4]==='')){console.log('FAIL fileIn '+JSON.stringify(t));process.exit(1)}
  console.log('OVERLAYOK');
  await browser.close()})();
"""


if __name__=='__main__':
    unittest.main(verbosity=2)
