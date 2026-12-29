"""V581 (user 2026-12-28): 2차 RN = I_P → IN, M_P → SP, U_P → P (M_P만 3차와 다름). 처음 받은 실제 2차 RN 파일 모양으로 확인.
- 포트 칸 병합(A:B): 포트 | (빈 칸) | 상태 | 코어ID | 내역 | 번호 → 상태·코어ID가 밀리지 않음
- 이름 줄 「T_시험 21-2_…」(띄어쓰기·국사명 빠짐)인데 선로 칸은 「T_시험동21-2_9999X422(1:8/4RN)」 → 선로 칸 이름
- 규격 1-8:4 → 2차, 포트 이름 IN·SP1~8·P1~4 (화면·엑셀 복사), 3차 1:4 RN은 P1~P4
- 1차 (user 2026-12-28): I_P → IN, M_P → MP, S_P → SP, U_P → P. 1-2-8:4인데 S_P1~12만 있고 U_P가 없으면 S_P9~12 = P1~4
  이름 줄 전산화번호(…X512)와 선로 칸(…X514)이 달라도 RN 하나, 1차 M_P1 코어 = 2차 IN 코어 → 2차의 상위 = 1차 (파일 순서 둘 다)
- 지나가는 코어 4개 이음, 포트 코어(케이블 표에 없음)는 안 이어짐 표시, 아래 3차 RN 파일을 넣으면 그 RN = 3차, 상위 = 이 2차 RN
- 선번조사결과입력 RN 내부 열: SP2·M_P2·MP2 모두 같은 포트
All data here is made up."""
import unittest

import check_node_build as NB

W=NB.W
CODE='9999X422'
SECOND=[['RN(설치장소) 코어연결 정보','','','','','','','','',''],
        ['■  연결선로','','','','','','','','',''],
        ['순번','','선로ID','규격','연결 접속점','긍장(m)','선로NW구분','선로명','코어ID',''],
        ['1','','800000007518','36C','T_시험동21-2-4_9999X322_RN 1:4','53','가입자선로',f'T_시험동21-2-6_9999X322(1:4RN)~T_시험동21-2_{CODE}(1:8/4RN)','',''],
        ['2','','800000007520','36C','9999X513','59','가입자선로',f'T_시험동21-2_{CODE}(1:8/4RN)~9999X513','',''],
        ['■  코어연결정보','','','','','','','','',''],
        ['코어ID','','코어명','800000007518/36C','800000007520/36C','','','','',''],
        ['7100001','','(OK)회선 하나','8','9','','','','',''],
        ['7100002','','(OK)회선 둘','9','7','','','','',''],
        ['7100003','','(OK)회선 셋','10','2','','','','',''],
        ['7100004','','(OK)회선 넷','11','8','','','','',''],
        [f'T_시험 21-2_{CODE}_RN 1-8:4_300000425','','','','','','','','',''],
        ['I_P1','','사용','7200000','T_시험동21_9999X512(1:2:8/4RN)~시험동 1 인근_RN 1-8:4','1800000001','','','',''],
        ['M_P1','','대기','','','','','','',''],
        ['M_P2','','사용','7200002','[담당]T_시험동21-2-1_9999X212(1:4RN)','1800000002','','','',''],
        ['M_P3','','사용','7200003',f'T_시험 21-2_{CODE}_RN 1-8:4~T_시험동21-2-4_9999X322_RN 1:4','1800000003','','','',''],
        ['M_P4','','대기','','','','','','',''],
        ['M_P5','','대기','','','','','','',''],
        ['M_P6','','대기','','','','','','',''],
        ['M_P7','','대기','','','','','','',''],
        ['M_P8','','사용','7200008',f'[담당]RN(시험21-2_{CODE})~RN(시험21-2-7_1:4)_9999W841#1','1800000008','','','',''],
        ['U_P1','','대기','','','','','','',''],
        ['U_P2','','대기','','','','','','',''],
        ['U_P3','','대기','','','','','','',''],
        ['U_P4','','대기','','','','','','','']]

FIRST=[['RN(설치장소) 코어연결 정보','','','','','','','',''],
       ['■  연결선로','','','','','','','',''],
       ['순번','','선로ID','규격','연결 접속점','긍장(m)','선로NW구분','선로명','코어ID'],
       ['1','','800000007601','72C','9999X513','80','가입자선로','T_시험동21_9999X514(1:2:8/4RN)~9999X513',''],
       ['2','','800000007602','24C','T_시험동21-1-5_9999X501(1:4RN)','30','가입자선로','T_시험동21_9999X514(1:2:8/4RN)~T_시험동21-1-5_9999X501(1:4RN)',''],
       ['■  코어연결정보','','','','','','','',''],
       ['코어ID','','코어명','800000007601/72C','800000007602/24C','','','',''],
       ['7400001','','(OK)지나가는 회선','5','6','','','',''],
       ['T_시험동21_9999X512(1:2:8/4RN)_300000400','','','','','','','',''],
       ['I_P1','사용','','7400100','T_국사~T_시험동21_9999X512(1:2:8/4RN)','1','','',''],
       ['M_P1','사용','','7200000','T_시험동21_9999X512(1:2:8/4RN)~T_시험동21-2_'+CODE+'(1:8/4RN)','2','','',''],
       ['M_P2','대기','','','','','','','']]+[
       ['S_P%d'%i,'사용' if i in (1,2,9,11,12) else '대기','',('74002%02d'%i) if i in (1,2,11,12) else '',
        ('T_시험동21~시험 법원' if i>8 else 'T_시험동21~T_시험동21-1-%d'%i) if i in (1,2,11,12) else '','',('가입자 %d'%i) if i==9 else '','',''] for i in range(1,13)]

def third(name,code,in_core,ident):
    return [[f'T_{name}_{code}(1:4RN)_{ident}','','','','',''],
            ['I_P1','사용',in_core,f'T_시험동21-2_{CODE}(1-8:4RN)~T_{name}_{code}(1:4RN)','1',''],
            ['M_P1','사용','7300001','가입자 회선','2',''],['M_P2','대기','','','',''],['M_P3','대기','','','',''],['M_P4','대기','','','','']]


class RnSecondLevel(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node;cable=NB.NodeBuildTests.cable

    def ports(self,nid):
        return {r['label']:str(r['core_id'] or '') for r in self.s.conn.execute('SELECT * FROM ports WHERE node_id=? ORDER BY port_index',(nid,))}

    def test_display_names(self):
        d=W.rn_port_display
        self.assertEqual([d(x,False,2) for x in ('I_P1','M_P1','M_P8','U_P1','U_P4')],['IN','SP1','SP8','P1','P4'])
        self.assertEqual([d(x,False,3) for x in ('I_P1','M_P2','U_P3')],['IN','P2','P3'])
        self.assertEqual([d(x,True,1) for x in ('I_P1','M_P2','S_P3','U_P1')],['IN','MP2','SP3','P1'],'1차 = IN · MP · SP · P')
        self.assertEqual({'m_p2','mp2','sp2'},W.rn_port_aliases('M_P2',2))
        self.assertEqual({'s_p3','sp3'},W.rn_port_aliases('S_P3',1))
        print('PASS names: 1st IN / MP / SP / P, 2nd IN / SP / P, 3rd IN / P')

    def check_first(self,order):
        for k in order:self.assertTrue(self.build('file'+k,{'1':FIRST,'2':SECOND}[k])['ok'],k)
        rns={n['name']:n for n in self.s.nodes() if n['type']=='rn'}
        self.assertEqual(sorted(rns),['시험동21','시험동21-2'],f'{order}: one 1st-level RN although X512 / X514')
        first,second=rns['시험동21'],rns['시험동21-2'];lv=W.rn_levels(self.s)
        self.assertEqual((lv[first['id']]['level'],lv[second['id']]['level'],lv[second['id']]['parent']),(1,2,first['id']),order)
        info=W.rn_ports_info(self.s,first['id']);rows={r['port']:r for r in info['rows']}
        self.assertEqual(info['spec'],'1-2-8:4')
        self.assertEqual([rows[x]['disp'] for x in ('I_P1','M_P1','S_P2','U_P1','U_P3','U_P4')],['IN','MP1','SP2','P1','P3','P4'])
        self.assertFalse([r for r in info['rows'] if r['kind']=='out'],'S_P9~12 become P1~4, nothing out of spec')
        self.assertEqual((rows['U_P1']['kind'],str(rows['U_P4']['core_id'])),('subonly','7400212'))
        self.assertTrue(self.s.splice_for(first['id'],self.cable('800000007601')['id'],5),'pass-through core joined')
        self.assertEqual(len([n for n in self.s.nodes() if '9999X513' in str(n['name'])]),1)

    def test_first_level_file(self):
        self.check_first('12');print('PASS 1st-level file then 2nd: one RN, MP/SP/P, S_P9~12 = P1~4, 2nd parent = 1st')

    def test_first_level_file_reverse(self):
        self.check_first('21');print('PASS 2nd-level file then 1st: same result')

    def test_second_level_file(self):
        res=self.build('file',SECOND);self.assertTrue(res['ok'],res)
        rn=self.node('시험동21-2');self.assertEqual(rn['type'],'rn')
        self.assertFalse([n for n in self.s.nodes() if n['name']=='시험 21-2'],'name from the cable cells, not the spaced name line')
        p=self.ports(rn['id']);self.assertEqual(p['I_P1'],'7200000');self.assertEqual(p['M_P2'],'7200002');self.assertEqual(p['M_P1'],'')
        lv=W.rn_levels(self.s)[rn['id']];self.assertEqual(lv['level'],2,lv)
        info=W.rn_ports_info(self.s,rn['id']);self.assertEqual(info['spec'],'1-8:4')
        disp={r['port']:r['disp'] for r in info['rows']}
        self.assertEqual([disp[k] for k in ('I_P1','M_P1','M_P8','U_P1')],['IN','SP1','SP8','P1'])
        tsv=W.rn_ports_tsv(info).split('\r\n');self.assertTrue(tsv[1].startswith('IN\t'));self.assertTrue(tsv[2].startswith('SP1\t'))
        row={r['port']:r for r in info['rows']}
        self.assertEqual((row['M_P2']['warn'],row['M_P2']['wait']),('',True),'V598: port core not on any cable yet -> 자료 대기 (not red)')
        a,b=self.cable('800000007518'),self.cable('800000007520')
        for x,y in ((8,9),(9,7),(10,2),(11,8)):
            sp=self.s.splice_for(rn['id'],a['id'],x);self.assertTrue(sp,(x,y))
        # lower 3차 RNs (I_P1 = this RN's SP core) -> 3차, parent = this RN, ports P1~P4
        for name,code,core,ident in (('시험동21-2-1','9999X212','7200002','300000431'),('시험동21-2-4','9999X322','7200003','300000434'),('시험동21-2-7','9999W841','7200008','300000437')):
            self.assertTrue(self.build('x',third(name,code,core,ident))['ok'])
            low=self.node(name);lv=W.rn_levels(self.s)[low['id']]
            self.assertEqual((lv['level'],lv['parent']),(3,rn['id']),(name,lv))
            info=W.rn_ports_info(self.s,low['id']);self.assertEqual([r['disp'] for r in info['rows']],['IN','P1','P2','P3','P4'])
        self.assertEqual(len([n for n in self.s.nodes() if n['type']=='rn' and n['name']=='시험동21-2-4']),1,'temp node from the cable became the RN')
        self.assertEqual(W.rn_levels(self.s)[rn['id']]['level'],2)
        print('PASS real-shaped 2nd-level file: merged port cell, name, spec, ports, pass-through joins, lower RNs 3rd level')

    def test_survey_column_accepts_both_names(self):
        self.assertTrue(self.build('file',SECOND)['ok']);rn=self.node('시험동21-2')
        a=self.cable('800000007518')
        for typed in ('SP2','M_P2','mp2','Sp 2'):
            pv=W.work_view_survey_preview(self.s,rn['id'],[['코어ID','코어명','@@'+a['id'],'@@PORT:'+rn['id']],['','','5',typed]])
            self.assertNotEqual(pv['rows'][0]['state'],'error',(typed,pv['rows'][0]))
        bad=W.work_view_survey_preview(self.s,rn['id'],[['코어ID','코어명','@@'+a['id'],'@@PORT:'+rn['id']],['','','5','SP9']])
        self.assertEqual(bad['rows'][0]['state'],'error')
        self.assertEqual(W.work_view_bulk_parse(self.s,rn['id'],[['코어ID','코어명','RN 내부'],['','','2']])['columns'][2]['size'],13,'size = ports, not names')
        print('PASS survey RN column takes SP2 / M_P2 / MP2')


    def test_neighbour_file_first(self):
        ham=[['■ 연결선로','','',''],['선로ID','규격','연결 접속점','긍장'],['800000007599','12C','T_시험동21-2_'+CODE+'(1:8/4RN)','40'],
             ['■ 코어연결정보','','',''],['코어ID','코어명','800000007599/12C',''],['7200000','(OK)IN 코어','3','']]
        self.assertTrue(self.build('이웃함체',ham)['ok'])
        self.assertTrue(self.build('file',SECOND)['ok'])
        rns=[n for n in self.s.nodes() if '21-2' in str(n['name']) and '21-2-' not in str(n['name'])]
        self.assertEqual([(n['name'],n['type']) for n in rns],[('시험동21-2','rn')],'one RN, neighbour spelling')
        rn=rns[0];c=self.cable('800000007599');self.assertIn(rn['id'],(c['n1id'],c['n2id']))
        idx=self.s.conn.execute("SELECT port_index FROM ports WHERE node_id=? AND label='I_P1'",(rn['id'],)).fetchone()[0]
        self.assertTrue(self.s.conn.execute("SELECT 1 FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)",(rn['id'],'PORT:'+rn['id'],'PORT:'+rn['id'])).fetchone(),'IN joins the neighbour cable by the same core ID')
        print('PASS neighbour file first: temp node becomes the 2nd-level RN, IN joins by core ID')


    def test_browser_names(self):
        import shutil,subprocess,tempfile,json
        from pathlib import Path
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:print('SKIP node/playwright');return
        self.assertTrue(self.build('file',SECOND)['ok']);rn=self.node('시험동21-2')
        self.assertTrue(self.build('x',third('시험동21-2-1','9999X212','7200002','300000431'))['ok']);low=self.node('시험동21-2-1')
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'run.js').write_text(BROWSER_JS.replace('__RN__',json.dumps(rn['id'])).replace('__LOW__',json.dumps(low['id'])),encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium');return
        self.assertIn('ALLOK',r.stdout,(r.stdout+r.stderr)[-1200:])
        print('PASS page: 2nd-level RN shows SP (M_P), 3rd level P, badge colours 1st black, 2nd purple, 3rd yellow')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{let b;try{b=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await b.newPage();const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:{}})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const v=await pg.evaluate(([a,l])=>{N.__one={id:'__one',rnlv:{level:1}};return {lv:rnLevel(a),low:rnLevel(l),n:['I_P1','M_P2','M_P8','U_P3'].map(p=>rnPortName(p,a)),t:rnPortText('시험 / M_P8 · U_P1',a),lp:rnPortName('M_P2',l),
    one:['I_P1','M_P2','S_P5','U_P1'].map(p=>rnPortName(p,'__one')),ot:rnPortText('M_P1~S_P3',  '__one'),ts:rnPortName('S_P3',a)}},[__RN__,__LOW__]);
  check(JSON.stringify(v.one)==='["IN","MP2","SP5","P1"]'&&v.ot==='MP1~SP3'&&v.ts==='S_P3','1st names '+JSON.stringify(v));
  check(v.lv===2&&v.low===3,'levels '+JSON.stringify(v));
  check(JSON.stringify(v.n)==='["IN","SP2","SP8","P3"]'&&v.t==='시험 / SP8 · P1'&&v.lp==='P2','names '+JSON.stringify(v));
  const col=await pg.evaluate(([a,l])=>{const f=lv=>{const g=document.querySelector(`g.rn-level[data-lv="${lv}"]`);return g?[g.querySelector('rect').getAttribute('fill'),g.querySelector('text').getAttribute('fill')]:null};
    return {two:f(2),three:f(3),chip:rnLvChip(1,'RN 1차','rn-lv'),c:[1,2,3,0].map(x=>rnLvCol(x).bg)}},[__RN__,__LOW__]);
  /* V585 (user, 시안 2번): 1차 검정 · 2차 보라 · 3차 노랑(진한 글자) */
  check(JSON.stringify(col.two)==='["#7c3aed","#fff"]'&&JSON.stringify(col.three)==='["#facc15","#1f2937"]','badge colours '+JSON.stringify(col));
  check(JSON.stringify(col.c)==='["#111827","#7c3aed","#facc15","#0369a1"]'&&col.chip.includes('background:#111827')&&col.chip.includes('color:#fff'),'chip colours '+JSON.stringify(col));
  check(!errors.length,'errors '+errors.join('|'));console.log('ALLOK');await b.close()})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
