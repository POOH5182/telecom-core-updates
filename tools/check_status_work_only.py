"""V487 (user 2026-12-27): 작업코어가 아닌데 시스템상 끊김으로 현황에 나오던 것 빼기.

44 -(기설 12C)- 123 -(철거 12C)- 12, 1~3번만 123에서 이어짐. 기설 4번 코어는 123에서 멈추고 철거 케이블엔 없음
-> 작업코어가 아니니 전도면 현황(목록·개수)과 후도면 현황에서 빠져요. 케이블 표 「미완료」는 그대로.
철거 케이블을 지나는 코어가 끊기면 계속 현황 미완료에 나와요. Prints stay ASCII."""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
code=runpy.run_path(str(ROOT/'app'/'telecom_core_app.pyw'),run_name='field_check')
wf=code['App'].__init__.__globals__['workflow']


class StatusWorkOnly(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'w.sqlite3')
        s.conn.execute("INSERT INTO meta VALUES('active_scenario','before')");s.conn.commit()
        self.n44=s.add_node('44',0,0);self.n123=s.add_node('123',240,0);self.n12=s.add_node('12',480,0)
        self.old=s.add_cable(self.n44,self.n123,'OLD','12C','기설');self.cut=s.add_cable(self.n123,self.n12,'CUT','12C','철거')
        def put(cable,n,cid):s.update_core(cable,n,(cid,cid+' 내역','normal','',''))
        for n,cid in ((1,'W1'),(2,'W2'),(3,'W3')):
            put(self.old,n,cid);put(self.cut,n,cid);s.connect(self.n123,(self.old,n),(self.cut,n))
        put(self.old,4,'K4')   # kept core that stops at 123 (not on the 철거 cable)
        s.conn.commit()

    def tearDown(self):
        self.s.close();self.temp.cleanup()

    def test_kept_break_not_in_status(self):
        D=wf.work_view_data(self.s,None)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertTrue(rows[(self.old,4)]['ks'],rows[(self.old,4)])        # cable table still 미완료
        self.assertIs(rows[(self.old,4)]['db'],False)
        listed={r['id'] for r in D['during']['rows'] if r.get('bstate')}
        # V559 (user 2026-12-28): OLD is at 123 where the 철거 cable is -> K4 joins the 전도면 현황 as 「작업코어 아님」
        self.assertEqual(listed,{'W1','W2','W3','K4'},D['during']['rows'])
        k4=next(r for r in D['during']['rows'] if r.get('id')=='K4');self.assertTrue(k4.get('nwork') and not k4.get('work'),k4)
        self.assertEqual(D['during']['btotal'],4)
        A=wf.work_view_after_status(self.s,None,D['during'])
        self.assertNotIn('K4',{r['id'] for r in A['rows']})
        self.assertEqual(A['all'],3)
        print('PASS a kept core at the removed cable node: before status as non-work, not in after status')

    def test_broken_work_core_still_listed(self):
        self.s.update_core(self.cut,5,('W5','W5 내역','normal','',''))
        self.s.update_core(self.old,5,('W5','W5 내역','normal','',''));self.s.conn.commit()   # same ID, not joined at 123
        D=wf.work_view_data(self.s,None)
        it=next(r for r in D['during']['rows'] if r.get('id')=='W5')
        self.assertEqual(it['bstate'],'undone',it)
        self.assertEqual(D['during']['btotal'],5)
        print('PASS a broken work core (on the removed cable) is still listed as undone')


if __name__=='__main__':
    unittest.main()
