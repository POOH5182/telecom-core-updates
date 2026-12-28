"""V581 (user 2026-12-28): 2차 RN = I_P → IN, M_P → SP, U_P → P (M_P만 3차와 다름). 처음 받은 실제 2차 RN 파일 모양으로 확인.
- 포트 칸 병합(A:B): 포트 | (빈 칸) | 상태 | 코어ID | 내역 | 번호 → 상태·코어ID가 밀리지 않음
- 이름 줄 「T_시험 21-2_…」(띄어쓰기·국사명 빠짐)인데 선로 칸은 「T_시험동21-2_9999X422(1:8/4RN)」 → 선로 칸 이름
- 규격 1-8:4 → 2차, 포트 이름 IN·SP1~8·P1~4 (화면·엑셀 복사), 3차 1:4 RN은 P1~P4, 1차는 원래 이름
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
        self.assertEqual([d(x,True,1) for x in ('I_P1','M_P2','S_P3','U_P1')],['IN','M_P2','S_P3','P1'],'1차 stays as it is')
        self.assertEqual({'m_p2','mp2','sp2'},W.rn_port_aliases('M_P2',2))
        print('PASS 2nd-level names IN / SP / P, 3rd level P, 1st level unchanged')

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
        self.assertEqual(row['M_P2']['warn'],'케이블 코어와 연결 안 됨','port core not in the cable table -> not joined yet')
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
        print('PASS page: 2nd-level RN shows SP (M_P), 3rd level P, map badge 2차')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{let b;try{b=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await b.newPage();const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:{}})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const v=await pg.evaluate(([a,l])=>({lv:rnLevel(a),low:rnLevel(l),n:['I_P1','M_P2','M_P8','U_P3'].map(p=>rnPortName(p,a)),t:rnPortText('시험 / M_P8 · U_P1',a),lp:rnPortName('M_P2',l)}),[__RN__,__LOW__]);
  check(v.lv===2&&v.low===3,'levels '+JSON.stringify(v));
  check(JSON.stringify(v.n)==='["IN","SP2","SP8","P3"]'&&v.t==='시험 / SP8 · P1'&&v.lp==='P2','names '+JSON.stringify(v));
  check(!errors.length,'errors '+errors.join('|'));console.log('ALLOK');await b.close()})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
