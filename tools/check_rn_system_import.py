"""V427 시스템 RN 엑셀 「RN(설치장소) 코어연결 정보」 그대로 넣기.

- 함체 파일과 같은 연결선로·코어연결정보 + 「<RN 이름>_<RN ID>」 줄 + 포트 줄 (I_P1·U_P1 …)
- 이름 줄 → RN 이름(T_ 뺌)·전산화번호(9999X001)·규격(1:4)·장비ID(끝 숫자), 코어ID 칸이든 다른 칸이든 모양으로 찾음
- RN 내부만 있는 파일 (이름 줄 + 포트 줄)도 읽음, 병합 없는 칸 순서도 읽음
- 3차 RN(분배 없음): M_P = 가입자 포트(U_P), 코어ID 없는 포트의 가입자는 IN(I_P1) 코어에 담김
- 시설 종류 RN, 규격은 이름 속 「RN 1:4」, 포트 줄 → RN 내부 (코어ID·내역·번호·가입자)
- 포트 코어ID와 같은 케이블 코어가 없으면 잇지 않고 확인 목록에
- 연결 접속점이 이 RN 자신이면 자기와 잇지 않음 (끝 미정)
- 함체 파일이 먼저 이 RN을 연결 접속점으로 만든 「임시 RN이름」 → RN 파일을 넣으면 그 자리가 RN
All data here is made up."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_node_build as NB

W=NB.W
RN_NAME='T_시험동1-2-3_9999X001_RN 1:4'   # 원래 이름 (연결 접속점에도 이렇게)
RN_SHORT='시험동1-2-3'                     # 나눈 RN 이름 (T_·전산화번호·규격 뺌)

# system layout: A 코어ID/포트, B:C 코어명/상태 (C blank = merged), D~ 선로 칸 / 코어ID·내역·번호·가입자
SYS_RN=[['RN(설치장소) 코어연결 정보','','','','','','','',''],
        ['■  연결선로','','','','','','','',''],
        ['순번','선로ID','','규격','연결 접속점','긍장(m)','선로NW구분','선로명','코어ID'],
        ['1','800000000001','','36C',RN_NAME,'79','가입자선로','가~나',''],
        ['2','800000000002','','12C','9999X002','11','가입자선로','나~다',''],
        ['3','800000000003','','12C',RN_NAME,'135','가입자선로','다~라',''],
        ['■  코어연결정보','','','','','','','',''],
        ['코어ID','코어명','','800000000001/36C','800000000002/12C','800000000003/12C','','',''],
        ['7001','(OK)회선 하나','','3','1','','','',''],
        ['7002','(OK)회선 둘','','7','','1','','',''],
        ['7003','(OK)회선 셋','','2','','','','',''],
        [RN_NAME+'_300000001','','','','','','','',''],
        ['I_P1','사용','','7003','회선 셋 내역~RN','1800000001','','',''],
        ['U_P1','사용','','5005','가입자 하나 회선','1800000002','홍길동','010-0000-0000','시험시 시험동 1'],
        ['U_P2','사용','','','','','','',''],
        ['U_P3','대기','','','','','','',''],
        ['U_P4','대기','','','','','','','']]

# a 함체 file that names the RN as the far end of 800000000001 (made before the RN file)
SYS_HAM=[['■ 연결선로','','',''],
         ['선로ID','규격','연결 접속점','긍장'],
         ['800000000001','36C',RN_NAME,'79'],
         ['■ 코어연결정보','','',''],
         ['코어ID','코어명','800000000001/36C','800000000009/12C'],
         ['7001','(OK)회선 하나','3','1']]


class RnSystemImportTests(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node;cable=NB.NodeBuildTests.cable;core=NB.NodeBuildTests.core

    def ports(self,nid):
        return {r['label']:(str(r['core_id'] or ''),str(r['detail'] or '')) for r in self.s.conn.execute('SELECT * FROM ports WHERE node_id=? ORDER BY port_index',(nid,))}

    def test_parse(self):
        sys_=W.work_view_system_table(SYS_RN)
        self.assertEqual(len(sys_['rows']),4,'name line and port rows are not core rows')
        rn=sys_['rn'];self.assertEqual((rn['name'],rn['code'],rn['ident'],rn['spec']),(RN_SHORT,'9999X001','300000001','1:4'))
        p=W.rn_parse_name('T_시험동5-6_9999W002(1:4RN)_300000002')
        self.assertEqual((p['name'],p['code'],p['spec'],p['ident']),('시험동5-6','9999W002','1:4','300000002'))
        p=W.rn_parse_name('A_시험동7_9999Z003(1-8:4RN)(1-2-1)')
        self.assertEqual((p['name'],p['code'],p['spec'],p['ident']),('시험동7','9999Z003','1-8:4',''))
        self.assertIsNone(W.rn_parse_name('1544H432'))
        self.assertEqual([p['port'] for p in rn['rows']],['I_P1','U_P1','U_P2','U_P3','U_P4'])
        i=rn['rows'][0];self.assertEqual((i['state'],i['core_id'],i['detail'],i['sub']['ref']),('사용','7003','회선 셋 내역~RN','1800000001'))
        u=rn['rows'][1]['sub'];self.assertEqual((u['name'],u['no'],u['addr'],u['ref']),('홍길동','010-0000-0000','시험시 시험동 1','1800000002'))
        # name line found in another column too; plain 함체 file has no RN
        self.assertEqual(W.rn_name_line(['','',RN_NAME+'_300000001']),(RN_NAME,'300000001'))
        self.assertIsNone(W.rn_name_line(['7001','(OK)RN(가)~RN(나)_1744W841#1430013']))
        self.assertIsNone(W.work_view_system_table(NB_SYS)['rn'])
        # unmerged layout (no blank C)
        p=W.rn_port_cells(['I_P1','사용','7003','내역','1800000001'])
        self.assertEqual((p['core_id'],p['detail'],p['sub']['ref']),('7003','내역','1800000001'))
        print('PASS RN sheet parsed: name, RN ID, spec, ports, subscriber')

    def test_build_rn(self):
        res=self.build('파일이름',SYS_RN);self.assertTrue(res['ok'],res)
        text=res['result']['text']
        for part in ('RN 새로 만듦','전산화번호 9999X001','장비ID 300000001','1:4 포트 5개','케이블 연결 1','가입자 1명'):self.assertIn(part,text)
        rn=self.node(RN_SHORT);self.assertEqual(rn['type'],'rn')
        self.assertFalse([n for n in self.s.nodes() if RN_NAME in str(n['name'])],'no node with the long name')
        extra=json.loads(rn['extra_json']);self.assertEqual(extra['rnId'],'300000001');self.assertEqual(extra['rnSpec']['text'],'1:4')
        self.assertEqual((extra['rnCode'],extra['rnFull']),('9999X001',RN_NAME))
        self.assertFalse([n for n in self.s.nodes() if n['name']=='파일이름'],'name comes from the RN line')
        ports=self.ports(rn['id']);self.assertEqual(list(ports),['I_P1','U_P1','U_P2','U_P3','U_P4'])
        self.assertEqual(ports['I_P1'],('7003','회선 셋 내역~RN'))
        # I_P1 7003 = 800000000001 2번 at this RN -> joined; U_P1 5005 has no cable core anywhere -> port only, 자료 대기 (V598)
        c1=self.cable('800000000001');self.assertTrue(self.s.splice_for(rn['id'],c1['id'],2))
        info=W.rn_ports_info(self.s,rn['id']);self.assertEqual((info['rid'],info['code']),('300000001','9999X001'))
        row={r['port']:r for r in info['rows']}
        self.assertTrue(row['I_P1']['link']);self.assertEqual((row['U_P1']['warn'],row['U_P1']['wait']),('',True))  # V598: 자료 대기
        self.assertEqual((row['U_P1']['name'],row['U_P1']['ref']),('홍길동','1800000002'))
        self.assertEqual(row['U_P2']['kind'],'subonly' if row['U_P2']['name'] else 'idle')
        st=self.app.work_view_node_build({})['value']['status']
        self.assertTrue(any('U_P1' in i['text'] and '5005' in i['text'] for i in st['issues']),st['issues'])
        # 연결 접속점 = this RN itself -> no self join, no 임시 RN copy
        self.assertFalse([n for n in self.s.nodes() if str(n['name']).startswith('임시 ')
                          and RN_NAME in str(n['name'])])
        for c in self.s.cables():self.assertNotEqual(c['n1id'],c['n2id'])
        # passthrough splice inside the RN kept like a 함체
        self.assertTrue(self.s.splice_for(rn['id'],c1['id'],3))
        print('PASS RN built: type rn, RN ID, ports, join by core ID, subscriber kept')

    def test_preview_has_rn_line(self):
        p=self.app.work_view_node_build(dict(name='x',table=SYS_RN))['value']
        self.assertEqual(p['kind'],'rn');self.assertIn('장비ID 300000001',p['rn']['line'])
        self.assertEqual(list(self.s.nodes()),[],'preview does not write')

    def test_hamche_first_then_rn(self):
        self.assertTrue(self.build('함체가',SYS_HAM)['ok'])
        t=self.node('임시 '+RN_NAME);self.assertEqual(t['type'],'hamche')
        res=self.build('x',SYS_RN);self.assertTrue(res['ok'],res)
        rn=self.node(RN_SHORT);self.assertEqual(rn['id'],t['id'],'the 임시 node became the RN');self.assertEqual(rn['type'],'rn')
        self.assertEqual(len([c for c in self.s.cables() if c['cable_id']=='800000000001']),1)
        c1=self.cable('800000000001');self.assertEqual({c1['n1id'],c1['n2id']},{rn['id'],self.node('함체가')['id']})
        self.assertEqual(self.ports(rn['id'])['I_P1'][0],'7003')
        print('PASS enclosure file first, RN file later: temp node becomes the RN')

    def test_rn_first_then_hamche(self):
        self.assertTrue(self.build('x',SYS_RN)['ok'])
        res=self.build('함체가',SYS_HAM);self.assertTrue(res['ok'],res)
        rn=self.node(RN_SHORT);c1=self.cable('800000000001')
        self.assertEqual({c1['n1id'],c1['n2id']},{rn['id'],self.node('함체가')['id']})
        print('PASS RN file first, enclosure file later: joined to the RN')

    def test_rn_only_file_third_level(self):
        res=self.build('ExcelFile_1',RN_ONLY);self.assertTrue(res['ok'],res)
        rn=self.node('시험동5-6');self.assertEqual(rn['type'],'rn')
        extra=json.loads(rn['extra_json']);self.assertEqual((extra['rnCode'],extra['rnId'],extra['rnSpec']['text']),('9999W002','300000002','1:4'))
        self.assertEqual(W.rn_spec_level(extra['rnSpec']['text']),3)
        ports=self.ports(rn['id']);self.assertEqual(list(ports),['I_P1','U_P1','U_P2','U_P3','U_P4'],'M_P1~4 of a 1:4 RN = 가입자 포트')
        self.assertEqual(ports['I_P1'][0],'7101')
        info=W.rn_ports_info(self.s,rn['id']);row={r['port']:r for r in info['rows']}
        self.assertEqual(row['I_P1']['name'],'김시험','3차 RN: 코어ID 없는 포트의 가입자 = IN 코어');self.assertIn('M_P3',row['I_P1']['note'])
        self.assertEqual(row['I_P1']['no'],'500000000001');self.assertEqual(row['I_P1']['ref'],'600000001')
        self.assertIn('IN 코어 7101',row['U_P3']['note'])
        self.assertFalse(info['out'],'M_P ports are not 규격 밖')
        self.assertIn('가입자 1명',res['result']['text'])
        self.assertEqual(list(self.s.cables()),[],'no cables in an RN-only file')
        print('PASS RN-only file: name split, 3rd-level ports, subscriber on IN core')

    def test_name_without_rn_letters(self):
        # V431: 국사 정보 + 「가나_101-2-6」 + 전산화번호 + (1:4), RN 글자 없음 -> 3차
        p=W.rn_parse_name('가나(신)_101_100001_가나_101-2-6_9999X111(1:4)_300000003')
        self.assertEqual((p['name'],p['code'],p['spec'],p['ident']),('가나101-2-6','9999X111','1:4','300000003'))
        self.assertEqual(W.rn_name_line(['가나(신)_101_100001_가나_101-2-6_9999X111(1:4)_300000003']),('가나(신)_101_100001_가나_101-2-6_9999X111(1:4)','300000003'))
        self.assertIsNone(W.rn_name_line(['7001','(OK)T_가_9999X111(1:4RN) 12345']),'core row is never a name line')
        self.assertTrue(W._build_name_eq('T_가나101-2-6_9999X111(1:4)','가나(신)_101_100001_가나_101-2-6_9999X111(1:4)'))
        self.assertEqual(W.rn_spec_level('1-4:0'),3,'old wrong guess (M ports only) shows 3rd level')
        self.assertEqual(W.rn_guess_spec([dict(label='I_P1',detail=''),dict(label='M_P4',detail='')])[0],'1:4')
        res=self.build('77',RN_NOLETTERS);self.assertTrue(res['ok'],res)
        rn=self.node('가나101-2-6');self.assertEqual(W.rn_levels(self.s)[rn['id']]['level'],3)
        self.assertEqual(list(self.ports(rn['id'])),['I_P1','U_P1','U_P2','U_P3','U_P4'])
        self.assertEqual(self.ports(rn['id'])['U_P1'][0],'7202')
        self.assertFalse([n for n in self.s.nodes() if n['name']=='77'])
        print('PASS name line without RN letters: split, spec 1:4, 3rd level')

    def test_wrong_name_rn_renamed_on_reimport(self):
        # V431: an RN first put in under the file name (name line not read) -> same IN core ID -> renamed, no duplicate
        old=[r[:] for r in RN_NOLETTERS];old[7]=['','','','','','','']
        res=self.build('77',old);self.assertTrue(res['ok'],res);first=self.node('77')
        res=self.build('77',RN_NOLETTERS);self.assertTrue(res['ok'],res)
        rn=self.node('가나101-2-6');self.assertEqual(rn['id'],first['id'])
        self.assertFalse([n for n in self.s.nodes() if n['name']=='77'])
        self.assertEqual(len([c for c in self.s.cables() if c['cable_id']=='800000000011']),1)
        self.assertEqual(json.loads(rn['extra_json'])['rnCode'],'9999X111')
        print('PASS RN put in under the file name is renamed on re-import')

    def linked(self,nid,label):
        idx=self.s.conn.execute('SELECT port_index FROM ports WHERE node_id=? AND label=?',(nid,label)).fetchone()[0]
        return bool(self.s.conn.execute("SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?))",(nid,'PORT:'+nid,idx,'PORT:'+nid,idx)).fetchone())

    def test_port_joins_when_neighbour_file_comes(self):
        # V436: U_P1 7202 is in no cable row of the RN file; a neighbour file puts 7202 on 800000000011 6번 -> joins (either order)
        for order in ((RN_NOLETTERS,SYS_NEIGH),(SYS_NEIGH,RN_NOLETTERS)):
            self.tearDown();self.setUp()
            for t in order:self.assertTrue(self.build('x' if t is RN_NOLETTERS else '이웃함체',t)['ok'])
            rn=self.node('가나101-2-6')
            self.assertTrue(self.linked(rn['id'],'I_P1'));self.assertTrue(self.linked(rn['id'],'U_P1'),order is SYS_NEIGH)
            ids={p[0]:p for p in W.rn_port_ids(self.s)[rn['id']]};self.assertTrue(ids['U_P1'][2])
            self.assertEqual(len([c for c in self.s.cables() if c['cable_id']=='800000000011']),1)
        print('PASS port joins by itself when a neighbour file gives the number (both orders)')

    def test_manual_port_link_and_undo(self):
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');c=self.cable('800000000011')
        self.assertFalse(self.linked(rn['id'],'U_P1'))
        self.assertEqual(W.rn_port_ids(self.s)[rn['id']][1][:3],['U_P1','7202',False])
        info=W.rn_ports_info(self.s,rn['id']);self.assertEqual([x['cid'] for x in info['cables']],['800000000011'])
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rn['id'],port='U_P1',cable=c['id'],n=5))  # 7201 there, joined to I_P1
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rn['id'],port='U_P1',cable=c['id'],n=99))
        r=self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rn['id'],port='U_P1',cable=c['id'],n=8));self.assertTrue(r['ok'],r)
        self.assertTrue(self.linked(rn['id'],'U_P1'));self.assertEqual(self.core('800000000011',8),('7202','가나101-2-6~시험'))
        self.s.undo()
        self.assertFalse(self.linked(rn['id'],'U_P1'));self.assertEqual(self.core('800000000011',8),('',''))
        nums={x[0]:x for x in W.rn_ports_info(self.s,rn['id'])['cables'][0]['nums']}
        self.assertEqual(nums[5][1:3],['7201',True]);self.assertEqual(nums[8][1:3],['',False])
        with self.s.action('x'):self.s._write_core(c['id'],9,['9999','딴 코어','','',''])
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rn['id'],port='U_P1',cable=c['id'],n=9))
        r=self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rn['id'],port='U_P1',cable=c['id'],n=9,replace=1));self.assertTrue(r['ok'],r)
        self.assertEqual(self.core('800000000011',9)[0],'7202');self.assertTrue(self.linked(rn['id'],'U_P1'))
        print('PASS manual port link writes the core and is undone in one step')

    def test_typed_core_id_joins_by_itself(self):
        # V447: 케이블에 같은 코어ID를 입력하면 버튼 없이 바로 이어짐 (Ctrl+Z 한 번), 직접 끊으면 다시 안 이음
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');c=self.cable('800000000011');self.assertFalse(self.linked(rn['id'],'U_P1'))
        put=lambda n,v:self.app.work_view_edit_core(dict(view='before',cable=c['id'],n=n,id=v,detail=''))
        put(8,'9999');self.assertFalse(self.linked(rn['id'],'U_P1'))
        put(8,'7202');self.assertTrue(self.linked(rn['id'],'U_P1'));self.assertTrue(self.linked(rn['id'],'I_P1'))
        self.s.undo();self.assertFalse(self.linked(rn['id'],'U_P1'));self.assertEqual(self.core('800000000011',8)[0],'9999')
        put(8,'7202');self.assertTrue(self.linked(rn['id'],'U_P1'))
        with self.s.action('코어 연결 해제'):self.s.disconnect(rn['id'],c['id'],8);self.assertEqual(W.rn_port_autojoin_edit(self.s),0)
        put(9,'8888');self.assertFalse(self.linked(rn['id'],'U_P1'))
        print('PASS typed core ID joins the RN port at once, one undo, not after a manual disconnect')

    def far7202(self):
        # V598 (user 2026-12-29): a port core found on NO cable = 자료 대기, not red. These two tests check how a REAL unjoined
        # port looks (core in the drawing but not reaching the RN, e.g. moved away), so they switch the 자료 대기 check off.
        import sys
        for m in {id(x):x for x in [W]+[v for k,v in list(sys.modules.items()) if k.startswith('workflow_v') and hasattr(v,'rn_port_waiting')]}.values():
            old=m.rn_port_waiting;m.rn_port_waiting=lambda *a,**k:False;self.addCleanup(setattr,m,'rn_port_waiting',old)

    def test_unconnected_marks_and_undone(self):
        # V439: U_P1 7202 = not joined; I_P1 7201 joined to 800000000011.
        # V457 (user: 임시 끝함체에서 멈춘 건 안 이어짐 아님): far 임시 함체 with ONE cable = end -> ok
        self.far7202();self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');pr=W.rn_port_problems(self.s)[rn['id']]
        self.assertEqual(pr['stop'],[],'single-cable temp end is an end');self.assertEqual(W.rn_ports_info(self.s,rn['id'])['counts']['stop'],0)
        c0=self.cable('800000000011');far=c0['n2id'] if str(c0['n1id'])==str(rn['id']) else c0['n1id']
        self.assertIn('임시',str(self.s.node(far)['name']))
        # a second cable at that 임시 함체 makes it a middle 함체 -> the core stops there
        with self.s.action('x'):self.s.add_cable(far,self.s.add_node('먼곳',2000,2000),'C-MORE','12C','기설')
        pr=W.rn_port_problems(self.s)[rn['id']]
        self.assertEqual(pr['nolink'],[['U_P1','7202']]);self.assertEqual([p[:2] for p in pr['stop']],[['I_P1','7201']])
        info=W.rn_ports_info(self.s,rn['id']);self.assertEqual((info['counts']['nolink'],info['counts']['stop']),(1,1))
        scene=self.app.work_view_live_scene()
        node=[n for n in scene['nodes'] if n['id']==rn['id']][0];self.assertEqual(len(node['rnbad']['nolink']),1)
        rows={str(r.get('id')):r for r in scene['during']['rows']}
        self.assertEqual(rows['7202']['bsig'],'rnport');self.assertEqual(rows['7202']['bstate'],'undone');self.assertEqual(rows['7202']['rn'],rn['id'])
        self.assertEqual(rows['7201']['rnport'],'I_P1');self.assertEqual(len([r for r in scene['during']['rows'] if str(r.get('id'))=='7201']),1,'listed once')
        # join U_P1 by hand onto a number that ends at the other (single-cable) end -> no longer 'nolink'
        c=self.cable('800000000011')
        self.assertTrue(self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rn['id'],port='U_P1',cable=c['id'],n=8))['ok'])
        pr=W.rn_port_problems(self.s).get(rn['id'],{});self.assertEqual(pr.get('nolink'),[])
        print('PASS temp end = end, middle temp stops; unconnected RN cores: map badge data, panel counts, listed once in before-status undone')

    def test_compare_hides_port_cores(self):
        # V458 (user: RN 내부 포트 코어는 아래 「RN 내부 포트·가입자」에만, 위 코어내역 표엔 없어도 됨)
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');c=self.cable('800000000011')
        self.assertTrue(self.linked(rn['id'],'I_P1'))
        with self.s.action('x'):self.s._write_core(c['id'],9,['7202','가나101-2-6~시험','','',''])
        with self.s.action('x'):self.s._write_core(c['id'],10,['5555','지나가는 코어','','',''])
        ids=[r['core_id'] for r in W.work_view_node_compare(self.s,rn['id'],False)['rows']]
        self.assertNotIn('7201',ids);self.assertNotIn('7202',ids);self.assertIn('5555',ids)
        print('PASS RN core table leaves out port cores (joined or same ID), keeps other cores')

    def test_all_boxes_include_rn_ports(self):
        # V487 (user: 코어연결도 보기 때 RN 내부에서 나가는 코어도): splice_overview lists RN port <-> cable joins
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');c=self.cable('800000000011')
        sp=[x for x in W.splice_overview(self.s)['splices'] if x.get('port')]
        self.assertEqual(len(sp),1,sp);self.assertEqual((sp[0]['node'],sp[0]['frm'],sp[0]['to']),(rn['id'],'PORT:'+rn['id'],c['id']))
        self.assertEqual([p[:2] for p in sp[0]['pairs']],[[1,5]]);self.assertEqual(sp[0]['names']['1'],'I_P1')
        print('PASS core map lists RN port joins (port order -> cable number, port names)')

    def test_splice_tool_rn_inside_side(self):
        # V442 (user: RN = 함체 + 내부): 「코어 접속 (두 케이블)」 한쪽 = RN 내부 (번호 = 포트 순서)
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');c=self.cable('800000000011');port='PORT:'+rn['id']
        labels=list(self.ports(rn['id']));self.assertEqual(labels[0],'I_P1');up=labels.index('U_P1')+1
        body=dict(view='before',node=rn['id'],a_cable=c['id'],b_cable=port,a_start=8,a_end=None,b_start=up,b_end=None)
        prev=lambda a,b:W.splice_batch_preview(self.s,rn['id'],c['id'],port,W.splice_batch_numbers(a,None,b,None))
        pv=prev(8,up)
        self.assertEqual(pv['counts'],{'ok':1},pv);self.assertEqual(pv['rows'][0]['b_label'],'U_P1');self.assertFalse(self.linked(rn['id'],'U_P1'))
        # I_P1 is already joined to 5 -> busy (not changed)
        pv=prev(4,1);self.assertEqual(pv['counts'],{'busy':1},pv)
        r=self.app.work_view_edit(dict(body,op='splice_batch'));self.assertTrue(r['ok'],r)
        self.assertTrue(self.linked(rn['id'],'U_P1'));self.assertEqual(self.core('800000000011',8)[0],'7202')
        self.s.undo();self.assertFalse(self.linked(rn['id'],'U_P1'));self.assertEqual(self.core('800000000011',8),('',''))
        # RN 내부 on the A side works too
        r=self.app.work_view_edit(dict(body,op='splice_batch',a_cable=port,b_cable=c['id'],a_start=up,b_start=8));self.assertTrue(r['ok'],r)
        self.assertTrue(self.linked(rn['id'],'U_P1'))
        # a 함체 cannot pick RN 내부
        with self.assertRaises(ValueError):W.splice_batch_run(self.s,c['n2id'] if c['n1id']==rn['id'] else c['n1id'],c['id'],port,[(1,1)])
        print('PASS splice tool: RN inside is one more side (preview, busy, join, undo, either side)')

    def test_survey_rn_inside_column(self):
        # V442: 선번조사결과입력 on an RN has a 「RN 내부」 column (port name or port order number)
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');c=self.cable('800000000011')
        table=[['코어ID','코어명','@@'+c['id'],'@@PORT:'+rn['id']],['','','5','I_P1'],['','','8','u_p1']]
        pv=W.work_view_survey_preview(self.s,rn['id'],table)
        self.assertFalse(pv['block'],pv['block']);self.assertEqual([r['state'] for r in pv['rows']],['same','change'],pv['rows'])
        self.assertEqual(pv['columns'][3]['name'],'RN 내부')
        bad=W.work_view_survey_preview(self.s,rn['id'],[table[0],['','','8','Z_P9']])
        self.assertEqual(bad['rows'][0]['state'],'error');self.assertIn('포트',bad['rows'][0]['message'])
        r=self.app.work_view_edit(dict(op='node_bulk',view='before',node=rn['id'],table=table,replace=1));self.assertTrue(r['ok'],r)
        self.assertTrue(self.linked(rn['id'],'U_P1'));self.assertTrue(self.linked(rn['id'],'I_P1'))
        # pasted header 「RN내부」 works too; a 함체 has no such column
        self.assertEqual(W.work_view_bulk_parse(self.s,rn['id'],[['코어ID','코어명','RN 내부'],['','','2']])['columns'][2]['cable'],'PORT:'+rn['id'])
        print('PASS survey input: RN inside column by port name or number')

    def test_browser_undone_row_shows_rn_port(self):
        # V442 (user: RN 내부 안 이어진 코어 누르면 그 RN 강조 + 어떤 포트인지)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        self.far7202();self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'ports.json').write_text(json.dumps(W.rn_ports_info(self.s,self.node('가나101-2-6')['id']) | {'where':'전도면','tsv':''},ensure_ascii=False,default=str),encoding='utf-8')
            (d/'route.json').write_text(json.dumps(W.splice_overview(self.s),ensure_ascii=False,default=str),encoding='utf-8')
            (d/'run.js').write_text(UNDONE_JS,encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: undone RN row names RN and port, press = still red ring with port and core ID')

    def test_no_core_subscriber_is_not_used(self):
        # V443 (user): 코어ID 없이 가입자만 있는 포트 = 구분 「사용안함」, 가입자 내용은 그대로, 가입자 수에 안 셈
        self.assertTrue(self.build('x',RN_ONLY)['ok'])
        rn=self.node('시험동5-6');info=W.rn_ports_info(self.s,rn['id'])
        self.assertNotIn('가입자만',json.dumps(info,ensure_ascii=False));self.assertNotIn('가입자만',W.rn_ports_tsv(info))
        self.assertIn('김시험',json.dumps(info,ensure_ascii=False))
        self.assertEqual(W.RN_KIND_LABEL['subonly'],'사용안함')
        ids=W.rn_port_ids(self.s).get(rn['id'],[]);self.assertEqual([p[0] for p in ids],['I_P1'],'only IN has a core ID -> 0 subscribers')
        print('PASS subscriber port without core ID is "not used", details kept, not counted')

    def test_port_display_names(self):
        # V448 (user): I_P1 = IN, U_P1 = P1 (data stays I_P1·U_P1)
        self.assertEqual([W.rn_port_display(x,False) for x in ('I_P1','U_P1','U_P4','M_P1','S_P2')],['IN','P1','P4','M_P1','S_P2'])
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');info=W.rn_ports_info(self.s,rn['id'])
        self.assertEqual([r['disp'] for r in info['rows']][:2],['IN','P1']);self.assertEqual(info['rows'][1]['port'],'U_P1')
        tsv=W.rn_ports_tsv(info).split('\r\n');self.assertTrue(tsv[1].startswith('IN\t'));self.assertTrue(tsv[2].startswith('P1\t'))
        c=info['cables'][0];self.assertEqual((c['spec'],c['status']),('12C','기설'));self.assertTrue(c['dir'])
        print('PASS port names shown as IN / SP, copy uses them, cable info has direction, spec, status')

    def test_browser_rn_box_copy_and_fix(self):
        # V448: 「내역복사」 on both tables, press 「케이블 코어와 연결 안 됨」 -> cable cards + number -> 배정 calls rn_port_link
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        self.assertTrue(self.build('x',RN_NOLETTERS)['ok'])
        rn=self.node('가나101-2-6');info=W.rn_ports_info(self.s,rn['id']);info['tsv']=W.rn_ports_tsv(info);info['where']='전도면'
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'info.json').write_text(json.dumps(dict(info=info,rn=rn['id']),ensure_ascii=False),encoding='utf-8')
            (d/'run.js').write_text(FIX_JS,encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: copy buttons on both tables, unconnected port -> cable cards -> number -> rn_port_link')

    def test_type_clash(self):
        with self.s.action('h'):self.s.add_node(RN_SHORT,40,40,'hamche')
        with self.assertRaises(ValueError) as e:self.build('x',SYS_RN)
        self.assertIn('RN 파일',str(e.exception))

    def test_page_marks(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('function fiRnName','FI_RN_LINE','rn-id','RN 파일이에요','v.rn.line','function rnPickFromList','info-gear','link_at','${rnHeadChips(n)}${termBtn(n)}','function rnHeadChips','function rnLinkBox','rn_port_link','function rnHitExplain','rnNolink','function rnNumOptions','replace:other?1:0','rn-bad','rnStop','function rnGoPort','rnport:[','function spIsPort','RN 내부 (포트)','spLoadPorts(n)','function rnFocusSet','rn-focus','rn-where','RN 내부 (포트 이름','function rnSubPorts','rn-subs','function rnFixHtml','function rnFixNums','function rnFixShow','function rnPickCable','rn-fix-on','rn-pick-off','function rnSelTag','rn-port-tag','ncCopyTop','rnCmpCopy','function rnHasS'):self.assertIn(mark,html)
        self.assertNotIn('rn-pick-lab',html)  # V497: no 「선택한 케이블」 text on the map

    def test_browser_names_rn(self):
        import check_file_import as FI
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'a시험동1-2-3.xlsx').write_bytes(FI.xlsx([('Table 1',SYS_RN)]))
            (d/'bExcelFile_1.xlsx').write_bytes(FI.xlsx([('Table 1',RN_ONLY)]))
            (d/'run.js').write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
            self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
            gs=[json.loads(x[6:]) for x in r.stdout.splitlines() if x.startswith('GROUP ')];g,g2=gs
        self.assertEqual(g['name'],RN_SHORT);self.assertTrue(g['rn']);self.assertTrue(g['system'])
        self.assertEqual(g2['name'],'시험동5-6');self.assertTrue(g2['rn'])
        print('PASS browser names the group by the RN line')


RN_ONLY=[['T_시험동5-6_9999W002(1:4RN)_300000002','','','','',''],
         ['I_P1','사용','7101','T_시험동5_9999Z003(1-8:4RN)(1-2-1)~T_시험동5-6_9999W002(1:4RN)','600000001',''],
         ['M_P1','대기','','','',''],
         ['M_P2','대기','','','',''],
         ['M_P3','사용','','','','김시험 / 500000000001 / 시험도 시험시 시험동 1'],
         ['M_P4','대기','','','','']]

RN_NOLETTERS=[['RN(설치장소) 코어연결 정보','','','','','',''],
              ['■  연결선로','','','','','',''],
              ['순번','선로ID','','규격','연결 접속점','긍장(m)','코어ID'],
              ['1','800000000011','','12C','T_가나21-2-1_9999X212(1:4RN)','54',''],
              ['■  코어연결정보','','','','','',''],
              ['코어ID','코어명','','회선번호','회선명','가입자명','800000000011/12C'],
              ['7201','(OK)회선 가','','','','','5'],
              ['가나(신)_101_100001_가나_101-2-6_9999X111(1:4)_300000003','','','','','',''],
              ['I_P1','사용','','7201','위~가나101-2-6','600000011',''],
              ['M_P1','사용','','7202','가나101-2-6~시험','600000012',''],
              ['M_P2','대기','','','','',''],
              ['M_P3','대기','','','','',''],
              ['M_P4','대기','','','','','']]

SYS_NEIGH=[['■ 연결선로','','',''],
           ['선로ID','규격','연결 접속점','긍장'],
           ['800000000011','12C','T_가나101-2-6_9999X111(1:4)','54'],
           ['■ 코어연결정보','','',''],
           ['코어ID','코어명','800000000011/12C','800000000012/12C'],
           ['7202','가나101-2-6~시험','6','2'],
           ['7201','위~가나101-2-6','5','3']]

NB_SYS=[['■ 연결선로','',''],['선로ID','규격','연결 접속점'],['1','12C','가'],['■ 코어연결정보','',''],['코어ID','코어명','1/12C'],['5','x','1']]

BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage();const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:{status:{}}})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  for(const f of fs.readdirSync(dir).filter(x=>x.endsWith('.xlsx')).sort()){
  const g=await pg.evaluate(async([n,b])=>{const u=Uint8Array.from(atob(b),c=>c.charCodeAt(0));const gs=fiGroups(await fiRead(n,u.buffer,true));
    if(gs.length===1&&!gs[0].rn)gs[0].name=gs[0].system?fiSysName(fiBase(n)):fiBase(n);return gs.length===1?gs[0]:{bad:gs.length}},[f,fs.readFileSync(path.join(dir,f)).toString('base64')]);
  console.log('GROUP '+JSON.stringify(g))}
  if(errors.length){console.log('FAIL '+errors.join(' | '));process.exit(1)}
  await browser.close();
})();
"""


UNDONE_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  const PI=JSON.parse(fs.readFileSync(path.join(dir,'ports.json'),'utf8'));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:r.request().url().includes('rn_ports')?PI:{rows:[],out:[],counts:{},cables:[]}})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.evaluate(()=>setView('before'));
  // V443: subscriber badge = U_P ports with a core ID (U_P1 7202 -> 1); IN not counted
  const sb=await pg.evaluate(()=>[...document.querySelectorAll('g.rn-subs')].map(g=>g.querySelector('text').textContent+'|'+g.querySelector('title').textContent));
  check(sb.length===1&&sb[0].startsWith('1|')&&sb[0].includes('P1')&&!sb[0].includes('U_P1')&&!sb[0].includes('IN'),'subscriber badge '+JSON.stringify(sb));
  // V445: lined up with the other badges: left edge = the red badge, top right; right above the name card, same height, clear of it
  const al=await pg.evaluate(()=>{const g=document.querySelector('g.rn-subs'),n=g.closest('g.node'),R=e=>{const r=e.querySelector('rect');return ['x','y','width','height'].map(k=>+r.getAttribute(k))};
    const b=n.querySelector('g.rn-bad'),l=n.querySelector('g.rn-level');
    return {s:R(g),b:b&&R(b),l:l&&R(l),x:+n.dataset.x,y:+n.dataset.y,ny:+n.querySelector('g.lab-n').dataset.y}});
  check(al.b&&al.l,'red and level badges on the same RN '+JSON.stringify(al));
  check(al.s[0]===al.b[0]&&al.s[3]===al.b[3]&&al.s[3]===al.l[3]&&al.s[0]-al.x===al.x-(al.l[0]+al.l[2]),'subscriber badge column '+JSON.stringify(al));
  check(al.s[1]+al.s[3]<al.ny&&al.ny-(al.s[1]+al.s[3])<=2,'subscriber badge above the name card '+JSON.stringify(al));
  const tile=await pg.evaluateHandle(()=>[...document.querySelectorAll('#dash [data-kpi]')].find(t=>t.textContent.includes('미완료')));
  check(tile&&tile.asElement(),'no undone tile; errors '+errors.join(' | '));await tile.asElement().click();
  const row=await pg.waitForSelector('#dash [data-kl]:has-text("7202")',{timeout:5000}).catch(()=>null);
  check(row,'no 7202 row: '+(await pg.innerText('#dash')).slice(0,600));
  const rt=await row.innerText();check(rt.includes('가나101-2-6')&&rt.includes('P1')&&!rt.includes('U_P1'),'row text '+rt);
  await row.click();
  await pg.waitForSelector('g.rn-focus',{timeout:3000}).catch(()=>null);
  const f=await pg.evaluate(()=>{const g=document.querySelector('g.rn-focus');return g?g.textContent:''});
  check(f.includes('P1')&&f.includes('7202'),'focus label '+f);
  check(await pg.$('#dash [data-kl]:has-text("7202")'),'list stays open');
  // V446: a path / cable picked by the row before must be gone, also one whose answer arrives late; only the RN is marked
  await pg.evaluate(()=>{const c=cables[0];select('cable',c.id);editN=(cores[c.id]||[])[0].n;traceSet=new Set([c.id]);traceResult={cables:[c.id]};durBlink=true;draw()});
  await pg.evaluate(()=>{const f=window.api0=api;api=(p,b)=>p==='trace'?new Promise(r=>setTimeout(()=>r({ok:true,value:{cables:[cables[0].id]}}),400)):f(p,b);blinkCore('7201','before',null)});
  await (await pg.$('#dash [data-kl]:has-text("7202")')).click();await pg.waitForTimeout(700);
  const cl=await pg.evaluate(()=>{api=window.api0;return {t:traceSet.size,r:!!traceResult,b:durBlink,e:editN,s:sel.kind,sid:sel.id,rn:(nodes.find(x=>x.type==='rn')||{}).id,f:!!document.querySelector('g.rn-focus'),row:!!document.querySelector('#dash [data-kl].on'),fix:rnFix,pick:!!document.querySelector('#rnCmp .rn-fix [data-rfc]'),on:!!document.querySelector('#rnCmp tr.nc-on[data-rnp="U_P1"]')}});
  // V458 (user: 현황에서 누르면 그 RN이 눌러지고 그 코어가 선택된 상태 -> 바로 배분): RN selected, U_P1 row on, cable picker open
  check(!cl.r&&!cl.b&&cl.e==null&&cl.s==='node'&&cl.sid===cl.rn&&cl.f&&cl.row&&cl.fix===cl.rn+'|U_P1'&&cl.pick&&cl.on,'list press = RN selected, port picker open '+JSON.stringify(cl));
  // V446: every list row starts clean: from the RN row to a normal core row, and to a 신호없음 row, nothing of the row before stays
  const nx=await pg.evaluate(()=>{const c=cables[0],n=(cores[c.id]||[])[0].n,K=document.querySelector('#dash [data-kl]');const i=+K.dataset.kl,old=kpiItems[i];
    const dirty=()=>{traceSet=new Set(['old']);traceResult={cables:['old']};durBlink=true};const S=()=>({t:[...traceSet],r:traceResult&&traceResult.cables,rn:!!rnFocus,g:!!document.querySelector('g.rn-focus'),s:sel.kind,e:editN});
    dirty();kpiItems[i]={...old,rn:'',rnport:'',cable:c.id,n,cables:[c.id]};K.click();const a=S();
    dirty();kpiItems[i]={...old,rn:'',rnport:'',aoff:true,cable:c.id,n,cables:[c.id]};document.querySelector('#dash [data-kl]').click();const b=S();kpiItems[i]=old;return {a,b}});
  check(!nx.a.t.includes('old')&&!(nx.a.r||[]).includes('old')&&!nx.a.rn&&!nx.a.g&&!nx.a.s,'next core only (V487: one click = path only, no cable panel) '+JSON.stringify(nx));
  check(!nx.b.t.length&&!nx.b.r&&!nx.b.s&&nx.b.e==null,'신호없음 row clears the row before '+JSON.stringify(nx));
  await (await pg.$('#dash [data-kl]:has-text("7202")')).click();
  // V447: arrow keys step through the list like a click; the ends stay; clicking the drawing gives the keys back to 시설 옮기기
  const ks=await pg.evaluate(()=>{const o=kpiCollect,b=kpiItems[0],three=[0,1,2].map(i=>({...b,id:'K'+i}));kpiCollect=k=>k===kpiSel?three:o(k);window.oldCollect=o;renderDash();document.querySelector('#dash [data-kl="0"]').click();return kpiPick});
  const at=()=>pg.evaluate(()=>[kpiPick,(document.querySelector('#dash [data-kl].on .t')||{}).textContent]);const seq=[ks];
  for(const k of ['ArrowDown','ArrowDown','ArrowDown','ArrowUp']){await pg.keyboard.press(k);seq.push((await at()).join())}
  check(JSON.stringify(seq)==='[0,"1,K1","2,K2","2,K2","1,K1"]','arrow keys walk the list '+JSON.stringify(seq));
  const mv=await pg.evaluate(()=>{document.querySelector('#map').dispatchEvent(new MouseEvent('mousedown',{bubbles:true}));const r=listStep(1,null);kpiCollect=window.oldCollect;renderDash();document.querySelector('#dash [data-kl]').click();return [r,kpiPick]});
  check(mv[0]===false&&mv[1]===0,'drawing click gives the keys back '+JSON.stringify(mv));
  // V446: 코어내역 box of an RN also lists its ports, with its own join buttons (separate from the window)
  const pi=JSON.parse(fs.readFileSync(path.join(dir,'ports.json'),'utf8'));
  await pg.evaluate(async([pi])=>{const f=window.api0;window.portCalls=[];api=(p,b)=>{if(p==='rn_ports'){portCalls.push(b.view);return Promise.resolve({ok:true,value:pi})}return f(p,b)};
    const n=nodes.find(x=>x.type==='rn'&&x.name==='가나101-2-6');cmpOpen=true;select(null,null);rnFocus=null;rnFix='';select('node',n.id)},[pi]);
  await pg.waitForSelector('#ncBox #rnCmp table',{timeout:4000}).catch(()=>null);
  // V448: the join picker opens from the red 「케이블 코어와 연결 안 됨」 of that port
  await pg.evaluate(()=>{const b=document.querySelector('#rnCmp [data-rnfix]');if(b)b.click()});
  const pc=await pg.evaluate(()=>{const b=document.querySelector('#ncBox #rnCmp');return b?{t:b.innerText,links:b.querySelectorAll('[data-rfn]').length,opts:[2],top:!document.querySelector('#rnList')&&!/줄을 누르면 그 코어 경로/.test(b.innerText)}:null});
  check(pc&&pc.t.includes('P1')&&pc.t.includes('7202')&&pc.t.includes('IN\n')&&!pc.t.includes('U_P1')&&pc.t.includes('케이블 코어와 연결 안 됨')&&pc.top,'ports inside the 코어내역 box '+JSON.stringify(pc));
  check(await pg.evaluate(()=>{const b=document.querySelector('#ncBox').getBoundingClientRect();return [...document.querySelectorAll('#rnCmp select')].every(x=>x.getBoundingClientRect().right<=b.right)}),'cable choice stays inside the box');
  check(pc.links>=1&&pc.opts.every(x=>x>1),'join boxes filled '+JSON.stringify(pc));
  const re=await pg.evaluate(async()=>{const a=portCalls.length;renderSide();await 0;const b=portCalls.length;setData({});renderSide();await new Promise(r=>setTimeout(r,100));const c=portCalls.length;window.edits=[];edit=async(o,b)=>{edits.push([o,b.port,b.n]);return {ok:false}};
    [...document.querySelectorAll('#rnCmp [data-rfn]')].find(t=>t.innerText.includes('빈 번호')).click();document.querySelector('#rnCmp [data-rfgo]').click();await new Promise(r=>setTimeout(r,50));return {a,b,c,edits}});
  check(re.b===re.a&&re.c===re.b+1,'ports read again only after the drawing changed '+JSON.stringify(re));
  check(re.edits.length===1&&re.edits[0][0]==='rn_port_link'&&re.edits[0][2]>0,'join from the box '+JSON.stringify(re));
  await pg.evaluate(()=>{const s=document.querySelector('#rnCmp');s.scrollIntoView({block:'center'})});
  // V447: a port row shows where its core goes: joined = path, not joined = only this RN; the path before is gone
  const pt=await pg.evaluate(async()=>{const f=api,asked=[];api=(p,b)=>{if(p==='trace'){asked.push([b.view,b.id]);return Promise.resolve({ok:true,value:{found:true,cables:[cables[0].id]}})}return f(p,b)};
    const row=p=>document.querySelector(`#rnCmp tr[data-rnp="${p}"]`),W=()=>new Promise(r=>setTimeout(r,60)),S=()=>({t:[...traceSet],f:!!rnFocus,on:[...document.querySelectorAll('#ncBox tr.nc-on')].map(x=>x.dataset.rnp),lab:(document.querySelector('.rn-port-tag.done')||{}).textContent||'',cl:(document.querySelector('.rn-pick-lab')||{}).textContent||''});
    row('I_P1').click();await W();const a=S();row('U_P1').click();await W();const b=S();row('I_P1').click();await W();const c=S();api=f;return {a,b,c,asked,cab:cables[0].id}});
  check(pt.a.t[0]===pt.cab&&!pt.a.f&&pt.a.on[0]==='I_P1'&&pt.asked[0].join()==='before,7201','joined port shows its path '+JSON.stringify(pt));
  check(!pt.b.t.length&&pt.b.f&&pt.b.on.join()==='U_P1','unjoined port: only the RN '+JSON.stringify(pt));
  // V460 (user: 배정이 끝난 포트를 누르면 「IN → 2번」을 도면에 다시): joined row = green label on its cable, unjoined row = none
  // V476 (user: RN 옆에 어떤 포트를 골랐는지, 케이블 위가 아니라): joined row = green tag next to the RN, nothing on the cable
  check(pt.a.lab.startsWith('IN')&&pt.a.lab.includes('5번')&&!pt.a.cl&&!pt.b.lab&&pt.c.lab.startsWith('IN'),'joined port: tag next to the RN '+JSON.stringify([pt.a,pt.b,pt.c]));
  check(await pg.evaluate(()=>{const t=document.querySelector('.rn-port-tag'),n=nodes.find(x=>x.type==='rn');if(!t)return false;const b=t.getBBox(),m=t.getCTM(),w=world.getCTM().inverse().multiply(m),cx=w.a*(b.x+b.width/2)+w.e,cy=w.d*(b.y+b.height/2)+w.f;return Math.abs(cx-n.x)<120&&Math.abs(cy-n.y)<120}),'tag sits right next to the RN');
  check(pt.c.t.length===1&&!pt.c.f&&pt.asked.length===2,'back to a path '+JSON.stringify(pt));
  if(process.env.RNF_SHOT)await pg.screenshot({path:process.env.RNF_SHOT});
  await pg.evaluate(()=>{rnFocus={id:nodes[0].id,port:'U_P1',cid:'7202'};draw()});await pg.keyboard.press('Escape');check(!(await pg.$('g.rn-focus')),'Esc clears the ring');
  // V455: the ring goes away when another facility is pressed
  await pg.evaluate(()=>{rnFocus={id:nodes.find(x=>x.type==='rn').id,port:'U_P1',cid:'7202'};draw();select('node',nodes.find(x=>x.type!=='rn').id)});check(!(await pg.$('g.rn-focus')),'another node clears the ring');
  // V487: 코어연결도 = RN port box right next to the RN (IN) tied to the cable box (5); no 끊김 boxes in this mode
  const RT=JSON.parse(fs.readFileSync(path.join(dir,'route.json'),'utf8'));
  const rb=await pg.evaluate(RT=>{select(null,null);RT.stops=[{node:nodes.find(x=>x.type==='rn').id,cable:cables[0].id,nums:[9]}];route=Object.assign({all:true,view:'before',cable:'',colors:{},ends:[],summary:'',nums:{},bad:[]},RT);draw();
    const n=nodes.find(x=>x.type==='rn'),bs=[...document.querySelectorAll('g.route-box')].map(g=>({c:g.dataset.cable,t:g.textContent,r:(b=>({x:b.x,y:b.y,width:b.width,height:b.height}))(g.querySelector('rect').getBBox())}));
    const pb=bs.find(b=>b.c==='PORT:'+n.id),cb=bs.find(b=>b.c===cables[0].id);
    return {n:[n.x,n.y],pb,cb,stop:!!document.querySelector('g.route-stop'),links:document.querySelectorAll('g.route-boxes line, g.route-boxes path[marker-end], g.route-boxes path[marker-start]').length}},RT);
  check(rb.pb&&rb.pb.t.includes('IN')&&rb.cb&&rb.cb.t.includes('5')&&!rb.stop,'port box + cable box, no stop box '+JSON.stringify(rb));
  if(process.env.MAP_SHOT){await pg.evaluate(()=>{const n=nodes.find(x=>x.type==='rn');focusOn(n.x,n.y);draw()});await pg.screenshot({path:process.env.MAP_SHOT})}
  check(Math.hypot(rb.pb.r.x+rb.pb.r.width/2-rb.n[0],rb.pb.r.y+rb.pb.r.height/2-rb.n[1])<140,'port box right next to the RN '+JSON.stringify(rb));
  await pg.evaluate(()=>{route=null;draw()});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


FIX_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const A=JSON.parse(fs.readFileSync(path.join(dir,'info.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:950}});const errors=[],calls=[];pg.on('pageerror',e=>errors.push(String(e.stack||e).slice(0,400)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);
    let res={ok:true,value:{}};
    if(name==='rn_ports')res={ok:true,value:A.info};
    if(name==='node_compare')res={ok:true,value:{cables:[{id:'c',dir:'위',label:'800000000011/12C'}],rows:[{core_id:'7201',detail:'x',system:['5'],field:['5'],state:'plain',slots:[]}],counts:{},compare:false,basis:'전도면',tsv:'코어ID\\tX\\r\\n'}};
    if(name==='edit')res={ok:false,error:'test stop'};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.evaluate(()=>{localStorage.setItem('workCmpOpen','1');setView('before')});
  await pg.evaluate(()=>{window.__clip=[];window.clip=(t,m)=>window.__clip.push(t)});
  await pg.evaluate(id=>select('node',id),A.rn);
  await pg.waitForSelector('#rnCmp [data-rnfix]',{timeout:6000}).catch(async()=>{console.log('FAIL no fix button; side: '+(await pg.innerText('#side')).slice(0,1200)+' errors '+errors.join(' | '));process.exit(1)});
  const ports=await pg.$$eval('#rnCmp tr[data-rnp] td:first-child b',x=>x.map(b=>b.textContent));
  check(ports.includes('IN')&&ports.includes('P1')&&!ports.includes('U_P1'),'port names '+JSON.stringify(ports));
  check(await pg.$('#ncCopyTop'),'top copy button');check(await pg.$('#rnCmpCopy'),'RN copy button');
  await pg.click('#rnCmpCopy');await pg.click('#ncCopyTop');
  const cl=await pg.evaluate(()=>window.__clip);check(cl.length===2&&cl[0].includes('P1\t')&&cl[1].startsWith('코어ID'),'copied '+JSON.stringify(cl).slice(0,300));
  await pg.click('#rnCmp [data-rnfix]');
  await pg.waitForSelector('#rnCmp .rn-fix [data-rfc]',{timeout:3000});
  const card=await pg.innerText('#rnCmp .rn-fix [data-rfc]');check(card.includes('방향')&&card.includes('12C')&&card.includes('800000000011'),'cable card '+card);
  // V452: the chosen cable is shown on the map; numbers = that cable's core list, empty ones pickable
  const nums=await pg.$$eval('#rnCmp .rn-fix-nums tbody tr',x=>x.map(t=>t.innerText.replace(/\s+/g,' ')));
  check(nums.length===12&&nums[4].includes('7201')&&nums[7].includes('빈 번호'),'number list '+JSON.stringify(nums).slice(0,400));
  const ts=await pg.evaluate(()=>[rnPickCable(),!!rnFocus,document.querySelectorAll('.rn-pick-glow').length,(document.querySelector('.rn-pick-lab')||{}).textContent]);
  check(ts[0]&&ts[1]&&ts[2]===1&&ts[3]===undefined,'map shows the chosen cable (orange band, no 선택한 케이블 text V497) '+JSON.stringify(ts));
  check(await pg.$eval('#rnCmp [data-rfgo]',b=>b.disabled),'assign waits for a number');
  if(process.env.FIX_SHOT)await (await pg.$('#rnCmp')).screenshot({path:process.env.FIX_SHOT});
  await pg.click('#rnCmp [data-rfn$="|8"]');check((await pg.innerText('#rnCmp .rn-fix-pick')).includes('8번'),'picked 8');
  const tg=await pg.evaluate(()=>[(document.querySelector('.rn-port-tag.pick')||{}).textContent||'',(document.querySelector('.rn-pick-lab')||{}).textContent||'']);
  check(tg[0].startsWith('P1')&&tg[0].includes('8번')&&tg[1]==='','port tag next to the RN (P1 -> 8), no cable label '+JSON.stringify(tg));
  // V455: chosen row is yellow, whole side scrolls so 배정 can be reached
  check(await pg.$eval('#rnCmp tr.rn-fix-on',t=>getComputedStyle(t.cells[2]).backgroundColor==='rgb(219, 234, 254)'&&t.dataset.rfn.endsWith('|8')),'chosen row light blue (V519)');
  check(await pg.evaluate(()=>{const g=document.querySelector('.rn-pick-glow').parentElement;return !g.classList.contains('dim')&&!g.classList.contains('route-off')}),'chosen cable not faded');
  // V456: label on top of every layer, chosen line orange, other cables gray while choosing
  check(await pg.evaluate(()=>{const w=document.querySelector('.rn-pick-lab'),t=document.querySelector('.rn-port-tag');return !w&&t&&t.parentElement.lastElementChild===t}),'labels on top');
  check(await pg.evaluate(()=>[...document.querySelector('.rn-pick-glow').parentElement.querySelectorAll('path')].some(p=>p.getAttribute('stroke')===cableStyle(C[rnPickCable()]).color&&p.classList.contains('cw-main')&&+p.getAttribute('stroke-width')>=cableStyle(C[rnPickCable()]).w+4)),'chosen line = own colour, thicker (V519)');
  check(await pg.evaluate(()=>{const id=rnPickCable();return [...document.querySelectorAll('g.cable[data-id]')].filter(g=>g.dataset.id!==id).every(g=>g.classList.contains('rn-pick-off'))&&!document.querySelector(`g.lab-c[data-cid="${id}"]`).classList.contains('route-off')}),'others gray, chosen label not faded');
  // V461 (user: 어떤 케이블은 주황, 어떤 건 회색 -> 주황으로 통일): chosen line solid orange, full opacity, no dashes, no other colours on top
  check(await pg.evaluate(()=>{const id=rnPickCable(),C0=cables.find(x=>x.id===id);C0.role='철거';C0.state='철거';draw();const g=document.querySelector(`g.cable[data-id="${id}"]`);
    const ln=[...g.querySelectorAll('path')].find(p=>p.classList.contains('cw-main')&&p.getAttribute('stroke')===cableStyle(C0).color);const cs=getComputedStyle(g);
    return ln&&ln.getAttribute('stroke-opacity')==='1'&&!ln.getAttribute('stroke-dasharray')&&cs.opacity==='1'&&cs.filter==='none'}),'chosen cable stays solid (own colour) even when removed');
  check(await pg.evaluate(()=>{const s=document.getElementById('side');return getComputedStyle(s).overflowY==='auto'}),'side scrolls');
  await pg.evaluate(()=>document.querySelector('#rnCmp [data-rfgo]').scrollIntoView({block:'nearest'}));
  check(await pg.evaluate(()=>document.querySelector('#rnCmp [data-rfgo]').getBoundingClientRect().bottom<=innerHeight),'assign button reachable');
  if(process.env.FIX_SHOT)await (await pg.$('#rnCmp')).screenshot({path:process.env.FIX_SHOT});
  if(process.env.FULL_SHOT)await pg.screenshot({path:process.env.FULL_SHOT});
  await pg.click('#rnCmp [data-rfgo]');
  await pg.waitForFunction(()=>(document.querySelector('#rnCmpMsg')||{}).textContent.includes('test stop'),null,{timeout:4000}).catch(()=>{});
  const e=calls.find(x=>x[0]==='edit');check(e&&e[1].op==='rn_port_link'&&e[1].port==='U_P1'&&e[1].n===8&&e[1].cable,'edit call '+JSON.stringify(e&&e[1]));
  await pg.waitForTimeout(150);
  const jl=await pg.evaluate(()=>{const id=rnFixCable[rnFix]||Object.values(rnFixCable)[0];rnJust={cable:id,node:sel.id,port:'U_P1',n:8};rnFix='';draw();const l=document.querySelector('.rn-port-tag.done');const t=l?l.textContent:'';select('node',nodes.find(x=>x.type!=='rn').id);return [t,!document.querySelector('.rn-port-tag')&&!document.querySelector('.rn-pick-lab')]});
  check(jl[0].includes('P1')&&jl[0].includes('8번 이음')&&jl[1],'after assigning: green mark, gone on another node '+JSON.stringify(jl));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
