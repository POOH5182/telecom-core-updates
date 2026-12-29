"""V598 (user 2026-12-29): 「파일을 넣었는데 RN 내부의 상태는 연결 안 되어 있어도 돼, 자료 없는 게 맞아. 다른 주변 RN이나
함체에서 케이블에 코어ID를 심으면 같은 걸 알아서 연결해 주면 돼」.
- RN 포트 코어ID가 이 RN 케이블에 아직 없으면 = 「자료 대기」: 파일 넣기 화면 빨간 「안 이어짐 / 확인」 아님,
  RN 창 빨간 경고·도면 ⚠ 배지·미완료(rn_port_problems) 아님
- 같은 코어ID가 나중에 들어오면 저절로 이음: 옆 함체 파일(RN 먼저·나중 둘 다), 케이블 코어 직접 입력(붙여넣기)
  (끝 미정 케이블을 RN에 붙이기 = check_open_end_attach)
- 같은 코어ID 케이블 코어가 2곳 이상 = 안 잇고 빨간 확인, 손으로 이은 연결은 그대로
All data here is made up."""
import unittest

import check_node_build as NB

W=NB.W
RN='T_시험동41_9999Z100(1:4RN)_300000950'
RN_FILE=[[RN,'','','','',''],
         ['I_P1','사용','7700001','T_시험동40~T_시험동41_9999Z100(1:4RN)','1',''],
         ['M_P1','대기','','','',''],['M_P2','대기','','','',''],['M_P3','대기','','','',''],['M_P4','대기','','','','']]

def ham(cable,rows):
    return ([['■ 연결선로','','',''],['선로ID','규격','연결 접속점','긍장'],[cable,'12C','T_시험동41_9999Z100(1:4RN)','40'],
             ['■ 코어연결정보','','',''],['코어ID','코어명',cable+'/12C','']]+[[cid,'(OK)'+cid,str(n),''] for n,cid in rows])


class RnPortWait(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node;cable=NB.NodeBuildTests.cable

    def rn(self):return self.node('시험동41')
    def in_link(self):
        rn=self.rn()['id'];idx=self.s.conn.execute("SELECT port_index FROM ports WHERE node_id=? AND label='I_P1'",(rn,)).fetchone()[0]
        sp=self.s.splice_for(rn,'PORT:'+rn,idx)
        if not sp:return None
        return (sp['cable2_id'],sp['core2_index']) if str(sp['cable1_id']).startswith('PORT:') else (sp['cable1_id'],sp['core1_index'])
    def row(self):
        return next(r for r in W.rn_ports_info(self.s,self.rn()['id'])['rows'] if r['port']=='I_P1')

    def test_waiting_is_not_an_error(self):
        p=self.app.work_view_node_build(dict(name='rn',table=RN_FILE))['value']
        L=(p.get('rn') or {}).get('list') or [];st={x['port']:x['state'] for x in L}
        self.assertEqual(st.get('I_P1'),'wait','file screen: waiting, not red 「안 이어짐」 '+repr(st))
        self.assertFalse([x for x in L if x['state'] in ('open','bad')],'no 「확인」 count')
        self.assertTrue(self.build('rn',RN_FILE)['ok']);rid=self.rn()['id']
        r=self.row();self.assertTrue(r['wait']);self.assertEqual(r['warn'],'','RN panel: no red warning')
        info=W.rn_ports_info(self.s,rid);self.assertEqual((info['counts']['nolink'],info['counts']['wait']),(0,1))
        self.assertNotIn(rid,W.rn_port_problems(self.s),'no map badge / 미완료')
        # a cable at the RN without that ID: still waiting
        self.assertTrue(self.build('a',ham('800000009101',[(2,'7700999')]))['ok'])
        self.assertTrue(self.row()['wait']);self.assertNotIn(rid,W.rn_port_problems(self.s))
        print('PASS port core with no data on the cables yet = waiting, no red, badge or undone')

    def check_join(self,order):
        F={'rn':RN_FILE,'a':ham('800000009101',[(3,'7700001'),(4,'7700004')])}
        for k in order:self.assertTrue(self.build('f'+k,F[k])['ok'],k)
        self.assertEqual(self.in_link(),(self.cable('800000009101')['id'],3),f'{order}: IN joins core 3 by the same core ID')
        r=self.row();self.assertFalse(r['wait']);self.assertEqual(r['warn'],'')

    def test_neighbour_file_after_rn(self):
        self.check_join(('rn','a'));print('PASS RN file first, neighbour file later: IN joins by itself')

    def test_neighbour_file_before_rn(self):
        self.check_join(('a','rn'));print('PASS neighbour file first, RN file later: IN joins by itself')

    def test_typed_core_id_joins(self):
        self.assertTrue(self.build('rn',RN_FILE)['ok'])
        self.assertTrue(self.build('a',ham('800000009101',[(2,'7700999')]))['ok'])
        c=self.cable('800000009101')['id'];self.assertIsNone(self.in_link())
        r=self.app.work_view_edit(dict(op='core_paste',view='before',cable=c,start=5,lines=[['7700001','직접 넣은 내역']]));self.assertTrue(r['ok'],r)
        self.assertEqual(self.in_link(),(c,5),'typing the same core ID on a cable at the RN joins IN')
        print('PASS typing the core ID on a cable at the RN joins the port')

    def test_two_places_wait_for_pick(self):
        self.assertTrue(self.build('rn',RN_FILE)['ok'])
        self.assertTrue(self.build('a',ham('800000009101',[(2,'7700999')]))['ok']);self.assertTrue(self.build('b',ham('800000009102',[(2,'7700998')]))['ok'])
        a,b=self.cable('800000009101')['id'],self.cable('800000009102')['id']
        self.app.work_view_edit(dict(op='core_paste',view='before',cable=a,start=6,lines=[['7700001','']]))
        # second place in one paste batch is impossible; put both, then ask again
        self.s.update_core(b,6,['7700001','','','',''])
        rid=self.rn()['id']
        self.s.conn.execute("DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)",(rid,'PORT:'+rid,'PORT:'+rid));self.s.conn.commit()
        self.assertEqual(W.rn_port_autojoin(self.s),0,'two cables with the same ID: no automatic join')
        r=self.row();self.assertFalse(r['wait']);self.assertTrue(r['warn'],'shown red for checking')
        self.assertIn(rid,W.rn_port_problems(self.s))
        print('PASS same core ID on two cables at the RN: not joined, red for checking')

    def test_hand_join_kept(self):
        self.assertTrue(self.build('rn',RN_FILE)['ok'])
        self.assertTrue(self.build('a',ham('800000009101',[(2,'7700999')]))['ok']);c=self.cable('800000009101')['id']
        rid=self.rn()['id']
        self.assertTrue(self.app.work_view_edit(dict(op='rn_port_link',view='before',node=rid,port='I_P1',cable=c,n=8))['ok'])
        self.assertEqual(self.in_link(),(c,8))
        self.app.work_view_edit(dict(op='core_paste',view='before',cable=c,start=9,lines=[['7700001','']]))
        self.assertEqual(self.in_link(),(c,8),'a join made by hand stays')
        print('PASS a port joined by hand stays as it is')


if __name__=='__main__':
    unittest.main(verbosity=1)
