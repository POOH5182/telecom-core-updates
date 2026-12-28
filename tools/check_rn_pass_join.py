"""V586 (user 2026-12-28): 「RN 한 개 기준으로 그 RN의 코어내역은 안 들어가 있고 양쪽에서 쭉 코어 1번으로 와서 만나는데
연결이 안 된 상태 → 자동 연결」. 같은 진짜 코어ID가 RN에서 만나는 케이블 2개에 있고 둘 다 거기서 안 이어져 있으면
지나가는 코어로 자동 연결 (기억해 두고, 그 RN 파일이 다시 오면 파일 연결이 먼저). 지키는 것:
- 코어ID가 다르거나 없으면 안 이음, 케이블 3개 이상이면 안 이음 (고르기)
- 그 RN 포트에 있는 코어ID는 포트 쪽 연결 (지나가는 코어로 안 이음)
- 손으로 끊은 번호는 다시 안 이음, 파일 순서 상관없음
All data here is made up."""
import unittest

import check_node_build as NB

W=NB.W
RN='T_시험동31_9999Y100(1:4RN)_300000900'
RN_FILE=[[RN,'','','','',''],
         ['I_P1','사용','7600100','T_시험동30~T_시험동31_9999Y100(1:4RN)','1',''],
         ['M_P1','사용','7600101','가입자 회선','2',''],['M_P2','대기','','','',''],['M_P3','대기','','','',''],['M_P4','대기','','','','']]

def ham(cable,rows):
    return ([['■ 연결선로','','',''],['선로ID','규격','연결 접속점','긍장'],[cable,'12C','T_시험동31_9999Y100(1:4RN)','40'],
             ['■ 코어연결정보','','',''],['코어ID','코어명',cable+'/12C','']]+[[cid,'(OK)'+cid,str(n),''] for n,cid in rows])


class RnPassJoin(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node;cable=NB.NodeBuildTests.cable

    def joined(self,rn,a,na,b,nb):
        return bool(self.s.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',
                                         (rn,a,na,b,nb,b,nb,a,na)).fetchone())

    def ojoin(self):
        try:self.app.work_view_edit(dict(op='open_end_join',view='before'))  # same as page open
        except ValueError:pass  # nothing left to join

    def files(self,order):
        F={'rn':RN_FILE,'a':ham('800000009001',[(1,'7600001'),(2,'7600002'),(3,'7600100')]),
           'b':ham('800000009002',[(1,'7600001'),(2,'7600099')])}
        for k in order:self.assertTrue(self.build('file'+k,F[k])['ok'],k)
        self.ojoin()
        rn=self.node('시험동31');self.assertEqual(rn['type'],'rn')
        return rn['id'],self.cable('800000009001')['id'],self.cable('800000009002')['id']

    def check(self,order):
        rn,a,b=self.files(order)
        self.assertTrue(self.joined(rn,a,1,b,1),f'{order}: same core ID 7600001 on core 1 both sides joins at the RN')
        self.assertFalse(self.joined(rn,a,2,b,2),f'{order}: different core IDs stay apart')
        self.assertFalse(self.s.conn.execute("SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND cable2_id=?) OR (cable1_id=? AND cable2_id=?)) AND (core1_index=3 OR core2_index=3)",(rn,a,b,b,a)).fetchone(),'IN core is not a pass-through')
        return rn,a,b

    def test_rn_file_first(self):
        self.check(('rn','a','b'));print('PASS RN file first: same core ID on both cables joins at the RN, different IDs stay apart')

    def test_rn_file_last(self):
        self.check(('a','b','rn'));print('PASS RN file last: same result, the RN file does not undo the pass-through join')

    def test_three_cables_wait_for_pick(self):
        rn,a,b=self.check(('rn','a','b'))
        self.assertTrue(self.build('filec',ham('800000009003',[(4,'7600001')]))['ok'])
        self.ojoin()
        c=self.cable('800000009003')['id']
        self.assertFalse(self.joined(rn,a,1,c,4) or self.joined(rn,b,1,c,4),'third cable is not joined by itself')
        print('PASS a third cable with the same ID is not joined by itself')

    def test_hand_disconnect_stays(self):
        rn,a,b=self.check(('rn','a','b'))
        with self.s.action('코어 연결 해제'):self.assertTrue(self.s.disconnect(rn,a,1))
        self.assertFalse(self.joined(rn,a,1,b,1))
        self.ojoin()
        self.assertFalse(self.joined(rn,a,1,b,1),'a join the user took apart is not made again')
        print('PASS a join taken apart by hand is not made again')


if __name__=='__main__':
    unittest.main(verbosity=1)
