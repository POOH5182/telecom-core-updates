"""V441: RN을 철거로 하면 붙은 기설 케이블도 저절로 철거.

User (2026-12-24): 케이블-RN-케이블 이렇게 있는데 중간 RN을 철거로 하면 그 RN 내부에 있는 코어와
RN을 통하는 코어들은 다 작업대상에 들어가고 자동으로 그것과 연결된 케이블들은 전부 철거로 잡혀야됨.
- RN 상태 철거 (우클릭·정보 고치기 = op node_info) -> 붙은 기설 케이블만 철거 (신설·절단 그대로), 전도면·후도면 함께
- RN을 지나는 코어, RN 포트 코어(케이블과 안 이어진 것 포함) = 작업코어 (전도면 현황 대상)
- Ctrl+Z 한 번에 RN·케이블 함께 되돌림, RN을 다시 기설로 하면 같이 바꾼 케이블만 기설로
- V444 (user 2026-12-25): 함체도 같음 (RN이나 함체 철거 -> 연결된 케이블 전부 철거, 이미 절단인 건 그대로)
(테스트 데이터는 모두 지어낸 값) Prints stay ASCII (Windows console)."""
import unittest

from check_main_turn_allocation import Base,copy_after,join
from check_work_views import FakeApp,put


class RnRemoveCascade(Base):
    """A -K1- R(RN) -K2- B, R -K3(신설)- C, R -K4(절단)- D, R2(RN) -K5- R (RN끼리), X(함체) -K6- A.
    C-1: K1#1 = K2#1 through R. R port I_P1 = C-9, not joined to any cable."""
    def setUp(self):
        super().setUp();b=self.before
        self.na=b.add_node('A',0,0);self.nr=b.add_node('R',300,0,'rn');self.nb=b.add_node('B',600,0)
        self.nc=b.add_node('C',300,300);self.nd=b.add_node('D',300,-300);self.nr2=b.add_node('R2',600,300,'rn');self.nx=b.add_node('X',-300,0)
        self.k1=b.add_cable(self.na,self.nr,'K1','12C','기설');self.k2=b.add_cable(self.nr,self.nb,'K2','12C','기설')
        self.k3=b.add_cable(self.nr,self.nc,'','12C','신설');self.k4=b.add_cable(self.nr,self.nd,'K4','12C','절단')
        self.k5=b.add_cable(self.nr2,self.nr,'K5','12C','기설');self.k6=b.add_cable(self.nx,self.na,'K6','12C','기설')
        put(b,self.k1,1,'C-1');put(b,self.k2,1,'C-1');put(b,self.k5,2,'C-5')
        join(b,self.nr,(self.k1,1),(self.k2,1))
        b.conn.execute("UPDATE ports SET core_id='C-9',detail='RN IN' WHERE node_id=? AND port_index=1",(self.nr,));b.conn.commit()
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder)

    def status(self,side,key,node=False):
        st=self.before if side=='before' else self.after()
        try:
            r=st.node(key) if node else st.cable(key)
            return str(r['status'] or '기설')
        finally:
            if side!='before':st.close()

    def cables(self,side):
        return [self.status(side,k) for k in (self.k1,self.k2,self.k3,self.k4,self.k5,self.k6)]

    def set_node(self,key,name,status,view='before'):
        return self.e(op='node_info',view=view,node=key,name=name,status=status)

    def test_rn_removed_cables_follow_both_drawings(self):
        r=self.set_node(self.nr,'R','철거')
        self.assertTrue(r['ok'],r)
        self.assertIsInstance(r['result'],dict,r['result']);self.assertIn('3',r['result']['rnrm']);self.assertIn('K1',r['result']['rnrm'])
        for side in ('before','after'):
            self.assertEqual(self.status(side,self.nr,True),'철거',side)
            self.assertEqual(self.cables(side),['철거','철거','신설','절단','철거','기설'],side)
        print('PASS RN -> removed: its existing cables removed on both drawings, new/cut and far cables kept')

    def test_work_cores(self):
        self.set_node(self.nr,'R','철거')
        scene=self.app.work_view_live_scene()
        rows={str(r.get('id')):r for r in scene['during']['rows']}
        self.assertIn('C-1',rows,'core through the RN');self.assertTrue(rows['C-1'].get('work'))
        self.assertIn('C-5',rows,'core on the RN-RN cable');self.assertTrue(rows['C-5'].get('work'))
        self.assertIn('C-9',rows,'RN port core not joined');self.assertTrue(rows['C-9'].get('work'))
        for k in ('C-1','C-5','C-9'):self.assertTrue(rows[k].get('bstate'),k+' counted in before status')
        roles={c['id']:c['role'] for c in scene['cables']}
        self.assertEqual(roles[self.k1],'철거');self.assertEqual(roles[self.k2],'철거')
        print('PASS cores through / inside the removed RN are work cores in the before status')

    def test_undo_one_step(self):
        self.set_node(self.nr,'R','철거')
        self.app.work_view_history({'view':'before'})
        for side in ('before','after'):
            self.assertEqual(self.status(side,self.nr,True),'기설',side)
            self.assertEqual(self.cables(side),['기설','기설','신설','절단','기설','기설'],side)
        print('PASS one Ctrl+Z brings the RN and its cables back on both drawings')

    def test_back_to_existing_restores_only_changed(self):
        self.set_node(self.nr,'R','철거')
        # user changes K2 by hand meanwhile -> not touched on restore
        self.e(op='cable_info',view='before',cable=self.k2,status='절단',spec='12C',cable_id='K2',lot='')
        r=self.set_node(self.nr,'R','기설');self.assertTrue(r['ok'],r)
        self.assertIn('되돌림',r['result']['rnrm'])
        for side in ('before','after'):
            self.assertEqual(self.cables(side),['기설','절단','신설','절단','기설','기설'],side)
        print('PASS RN back to existing restores only the cables it removed (hand-changed kept)')

    def test_two_removed_rns_share_a_cable(self):
        self.set_node(self.nr,'R','철거');self.set_node(self.nr2,'R2','철거')
        self.set_node(self.nr,'R','기설')
        self.assertEqual(self.status('before',self.k5),'철거','other end still a removed RN')
        self.assertEqual(self.status('before',self.k1),'기설')
        self.set_node(self.nr2,'R2','기설')
        self.assertEqual(self.status('before',self.k5),'기설','restored with the second RN')
        print('PASS cable between two removed RNs stays removed until both are back')

    def test_hamche_removed_cascades_too(self):
        # V444 (user 2026-12-25): 함체도 철거로 하면 붙은 케이블 전부 철거, 이미 절단인 건 그대로
        r=self.set_node(self.na,'A','철거');self.assertTrue(r['ok'],r)
        self.assertIsInstance(r['result'],dict,r['result']);self.assertIn('A',r['result']['rnrm']);self.assertIn('K6',r['result']['rnrm'])
        for side in ('before','after'):
            self.assertEqual(self.cables(side),['철거','기설','신설','절단','기설','철거'],side)
        r=self.set_node(self.nd,'D','철거');self.assertTrue(r['ok'],r)
        self.assertEqual(self.status('before',self.k4),'절단','cut cable kept')
        # RN R also removed -> K1 shared by two removed nodes (함체 A, RN R)
        self.set_node(self.nr,'R','철거')
        self.set_node(self.na,'A','기설')
        self.assertEqual(self.status('before',self.k6),'기설');self.assertEqual(self.status('before',self.k1),'철거','R still removed')
        self.set_node(self.nr,'R','기설')
        self.assertEqual(self.cables('before'),['기설','기설','신설','절단','기설','기설'])
        self.app.work_view_history({'view':'before'})
        self.assertEqual(self.cables('before'),['철거','철거','신설','절단','철거','기설'],'undo one step')
        print('PASS hamche removed: its existing cables removed too, cut kept, shared cable waits for both, undo one step')

    def test_page_toast(self):
        page=self.app.work_view_text(live='T')
        self.assertIn("op==='node_info'&&res.result&&typeof res.result==='object'&&res.result.rnrm",page)
        print('PASS page shows which cables changed in the save toast')


if __name__=='__main__':
    unittest.main(verbosity=1)
