"""V500 (user 2026-12-27: RN은 한쪽에서만 신호가 나오면 됨. RN 내부 쪽엔 신호를 잘 안 잼).

A core that reaches an RN (its number goes into an RN port or stops at the RN) needs a signal
on one side only: one measured side ON -> 「양쪽 ON · 최종확인 대기」 (and V425 auto 완료 when
the 내역 is one), one side OFF -> 신호없음 대기. No 「한쪽」/「확인필요」 marks for such a core.
A core between ordinary 함체 still needs both ends. ON + OFF stays 양단 안맞음.
Prints stay ASCII (Windows console)."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class RNOneSide(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name);self.stores=[]

    def tearDown(self):
        for s in self.stores:s.close()
        self.temp.cleanup()

    def make(self,end_type='rn',port=False,sig_k='on',sig_r='',release=True):
        b=code['Store'](self.folder/f'b{len(self.stores)}.sqlite3');self.stores.append(b)
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        mdf=b.add_node('MDF',0,0);mid=b.add_node('B',300,0)
        end=b.add_node('END',600,0,node_type=end_type) if end_type!='hamche' else b.add_node('END',600,0)
        k=b.add_cable(mdf,mid,'K','12C','절단');r=b.add_cable(mid,end,'R','12C','기설')
        put(b,k,1,'Q-1');put(b,r,1,'Q-1')
        b.connect(mid,(k,1),(r,1))
        if port:
            b.ensure_ports(end);b.conn.execute("UPDATE ports SET core_id='Q-1' WHERE node_id=? AND port_index=1",(end,))
            b.connect(end,('PORT:'+end,1),(r,1))
        b.conn.execute("UPDATE cores SET signal=? WHERE cable_id=? AND core_index=1",(sig_k,k))
        b.conn.execute("UPDATE cores SET signal=? WHERE cable_id=? AND core_index=1",(sig_r,r))
        if release:b.conn.execute("INSERT OR REPLACE INTO workflow_state VALUES('work_view_auto_released','{\"q-1\":{\"at\":\"x\"}}')")
        b.conn.commit()
        self.k,self.r=k,r
        app=FakeApp(b,'before',self.folder)
        sc=app.work_view_scene();sc=sc.get('value',sc) if isinstance(sc,dict) and 'value' in sc else sc
        rows={x['id']:x for x in sc['during']['rows']}
        return sc,rows['Q-1']

    def hb(self,sc,cable):
        return [x.get('hb') for x in sc['cores'][cable] if x['n']==1][0]

    def test_rn_stop_one_side_on(self):
        sc,it=self.make('rn',port=False,sig_k='on',sig_r='')
        # not in an RN port yet -> still has to be joined there (V411/V423 rule), but no 「한쪽」/「확인필요」 marks
        self.assertEqual(it['bsig'],'brkon',it.get('bsig'))
        self.assertFalse(self.hb(sc,self.r));self.assertFalse(self.hb(sc,self.k))
        print('PASS core stopping at an RN without a port: no half marks, still must be joined to a port')

    def test_rn_port_rn_side_on(self):
        sc,it=self.make('rn',port=True,sig_k='',sig_r='on')
        self.assertEqual(it['bsig'],'ready',it.get('bsig'))
        sc,it=self.make('rn',port=True,sig_k='on',sig_r='')
        self.assertEqual(it['bsig'],'ready',it.get('bsig'))
        print('PASS core into an RN port: ON on either one side -> ready')

    def test_rn_one_side_off(self):
        sc,it=self.make('rn',port=True,sig_k='off',sig_r='')
        self.assertEqual(it['bsig'],'off',it.get('bsig'))
        sc,it=self.make('rn',port=True,sig_k='on',sig_r='off')
        self.assertEqual(it['bsig'],'mix',it.get('bsig'))
        print('PASS RN core: one side OFF -> no-signal wait; ON + OFF still mismatch')

    def test_rn_auto_done(self):
        sc,it=self.make('rn',port=True,sig_k='on',sig_r='',release=False)
        self.assertEqual((it['bsig'],it['bstate']),('ready','done'),(it.get('bsig'),it.get('bstate')))
        print('PASS RN core with one side ON and one detail goes to auto done')

    def test_plain_hamche_still_both(self):
        sc,it=self.make('hamche',sig_k='on',sig_r='')
        self.assertEqual(it['bsig'],'half',it.get('bsig'))
        self.assertEqual((self.hb(sc,self.r) or [''])[0],'wait')
        print('PASS ordinary enclosure end still needs both ends (half + check mark)')

    def test_rn_side_slots(self):
        b=self.stores[-1] if self.stores else None
        self.make('rn',port=False)
        self.assertEqual(wf.work_view_rn_side_slots(self.stores[-1]),{(self.r,n) for n in range(1,13)})
        print('PASS rn side slots = numbers on the RN cable not joined to another cable at the RN')


if __name__=='__main__':unittest.main(verbosity=1)
