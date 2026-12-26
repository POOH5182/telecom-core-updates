"""V480 전도면에서 이은 코어가 후도면에도 이어지는지.

사용자 상황 (2026-12-26): 함체 1 -(기설 36C)- 2 -(철거 72C)- 3. 전도면에서 함체 4와 3-4 기설 36C를 새로
만들고, 함체 3에서 72C 1~3 <-> 새 36C 1~3을 「코어 접속」 -> 전도면 3-4는 111·222·333이 되는데 후도면 3-4는 비어 있었음.

- 전도면 「코어 접속 (두 케이블)」·「코어 연결」·「번호 범위 직결」 -> 후도면에도 같은 곳에서 이어지고 빈 칸은 코어ID·내역을 받음
- Ctrl+Z 한 번에 전도면·후도면 같이 되돌림
- 후도면 칸에 다른 코어ID(코어절체)가 있으면 그 칸은 안 건드림
- 후도면 보기에서 이은 건 전도면으로 안 감
- 예전 버전에서 전도면에만 이은 도면: 열 때 한 번 후도면에도 이음 (신호도), 다시 비우면 또 채우지 않음
- 페이지가 열릴 때 한 번 부르는 코드가 있음
Prints ASCII only."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['workflow'];S=code['Store']


def links(store,node):
    return {frozenset({(r[0],int(r[1])),(r[2],int(r[3]))}) for r in store.conn.execute(
        'SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=?',(node,))}


def ids(store,cable,k=3):
    return [(str(r['core_id'] or ''),str(r['detail'] or '')) for r in store.cores(cable)[:k]]


class AfterLinkMirrorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        s=S(self.folder/'before.sqlite3')
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");s.conn.commit()
        self.n1=s.add_node('1',0,0);self.n2=s.add_node('2',300,0);self.n3=s.add_node('3',600,0)
        self.c12=s.add_cable(self.n1,self.n2,'','36C','기설');self.c23=s.add_cable(self.n2,self.n3,'','72C','철거')
        for i,(cid,det,sig) in enumerate([('111','가','ON'),('222','나','ON'),('333','다','OFF')],1):
            for c in (self.c12,self.c23):
                r=s.core(c,i);s.update_core(c,i,[cid,det,r['status1'],r['status2'],sig])
            W.work_view_raw_link(s,self.n2,(self.c12,i),(self.c23,i))
        s.conn.commit()
        self.app=FakeApp(s,'before',self.folder)
        self.app.work_view_ensure_after()
        self.n4=self.edit(op='node_add',view='before',name='4',type='hamche',x=900,y=0)['result']
        self.c34=self.edit(op='cable_add',view='before',a=self.n3,b=self.n4,spec='36C',status='기설')['result']

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def edit(self,**kw):
        r=self.app.work_view_edit(kw);self.assertTrue(r.get('ok'),r);return r

    def after(self):return S(self.folder/'after.sqlite3')

    def test_splice_batch_reaches_after(self):
        self.edit(op='splice_batch',view='before',node=self.n3,a_cable=self.c23,b_cable=self.c34,a_start=1,a_end=3,b_start=1,b_end=3)
        s=self.app.store
        self.assertEqual(ids(s,self.c34),[('111','가'),('222','나'),('333','다')])
        a=self.after()
        try:
            self.assertEqual(ids(a,self.c34),[('111','가'),('222','나'),('333','다')],'after 3-4 got the cores')
            self.assertEqual(links(a,self.n3),links(s,self.n3),'same splices in after')
        finally:a.close()
        self.app.work_view_history({'view':'before'})
        a=self.after()
        try:
            self.assertEqual(links(a,self.n3),set(),'one Ctrl+Z undoes after too');self.assertEqual(ids(a,self.c34),[('','')]*3)
        finally:a.close()
        self.assertEqual(links(s,self.n3),set())
        print('PASS before splice_batch -> after joined + IDs, one undo for both')

    def test_splice_add_and_range(self):
        self.edit(op='splice_add',view='before',node=self.n3,a_cable=self.c23,a_n=1,b_cable=self.c34,b_n=1)
        self.edit(op='splice_range',view='before',node=self.n3,left=self.c23,right=self.c34,start=2,end=3)
        a=self.after()
        try:self.assertEqual(ids(a,self.c34),[('111','가'),('222','나'),('333','다')])
        finally:a.close()
        print('PASS before splice_add / splice_range -> after')

    def test_after_other_id_kept(self):
        a=self.after()
        try:
            r=a.core(self.c34,2);a.update_core(self.c34,2,['999','절체',r['status1'],r['status2'],r['signal']]);a.conn.commit()
        finally:a.close()
        self.edit(op='splice_batch',view='before',node=self.n3,a_cable=self.c23,b_cable=self.c34,a_start=1,a_end=3,b_start=1,b_end=3)
        a=self.after()
        try:
            self.assertEqual(ids(a,self.c34),[('111','가'),('999','절체'),('333','다')],'코어절체 slot untouched')
            self.assertNotIn(frozenset({(self.c23,2),(self.c34,2)}),links(a,self.n3))
        finally:a.close()
        print('PASS after slot with another core ID is not touched')

    def test_after_view_does_not_reach_before(self):
        self.edit(op='splice_add',view='after',node=self.n3,a_cable=self.c23,a_n=1,b_cable=self.c34,b_n=1)
        self.assertEqual(links(self.app.store,self.n3),set(),'after edit stays in after')
        print('PASS after-view splice does not go to before')

    def test_old_drawing_fixed_once(self):
        # old version: splice only in before, signals set in before
        s=self.app.store
        for i in (1,2,3):
            W.work_view_raw_link(s,self.n3,(self.c23,i),(self.c34,i))
            r=s.core(self.c23,i);W.field_slot_write(s,(self.c34,i),[r['core_id'],r['detail'],'','','ON' if i<3 else 'OFF'])
        s.conn.commit()
        a=self.after()
        try:self.assertTrue(W.after_link_fix_plan(s,a),'plan finds the missing after joins')
        finally:a.close()
        r=self.edit(op='after_link_fix',view='before')
        self.assertIn('후도면',r['result'])
        a=self.after()
        try:
            self.assertEqual(ids(a,self.c34),[('111','가'),('222','나'),('333','다')])
            self.assertEqual([str(x['signal'] or '') for x in a.cores(self.c34)[:3]],['ON','ON','OFF'],'signals follow')
            self.assertEqual(len(links(a,self.n3)),3)
            self.assertEqual(W.after_link_fix_plan(s,a),[],'nothing left')
            # emptied on purpose afterwards -> not filled again
            for i in (1,2,3):
                a.conn.execute('DELETE FROM splices WHERE node_id=?',(self.n3,))
                W.field_slot_write(a,(self.c34,i),['','','','',''])
            a.conn.commit()
            self.assertEqual(W.after_link_fix_plan(s,a),[],'remembered numbers are not filled twice')
        finally:a.close()
        print('PASS old drawing: after joins fixed once on open (IDs, signals), not refilled')

    def test_page_calls_fix_once(self):
        page=W.WORK_VIEW_TEMPLATE
        self.assertIn("edit('after_link_fix'",page);self.assertIn('D.after_link_fix>0',page)
        src=Path(__file__).resolve().parents[1].joinpath('app','telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("data['after_link_fix']=len(workflow.after_link_fix_plan(before,after))",src)
        print('PASS page asks for the fix once when the count is > 0')


if __name__=='__main__':
    unittest.main(verbosity=1)
