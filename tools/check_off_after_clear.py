"""V493 신호 OFF 코어는 후도면 케이블에서 비우기.

사용자 (2026-12-27): 신호가 OFF인 코어는 후도면에서 볼 때 신호없음/해지로 배치는 되고 케이블에서
내역 자체를 없앰.

도면: 함체 1 -(기설 36C)- 2 -(철거 72C)- 3. 코어 111(ON)·222(확인필요)·333.
- 전도면에서 333을 OFF로 (한쪽만이어도) -> 후도면 모든 케이블 칸에서 333 코어ID·내역·접속 빠짐
- 전도면 333은 그대로, 후도면 현황 「신호없음/해지」에는 333이 나옴 (한쪽 OFF도)
- 다른 코어(111·222)는 그대로
- 333을 다시 ON으로 -> 후도면에 코어ID·내역·접속 돌아옴
- Ctrl+Z 한 번에 전도면 신호와 후도면 비우기 같이 되돌림
- ON+OFF (양단 안맞음)는 비우지 않음
- 예전 도면 (후도면에 OFF 코어 남음): 작업도면을 열 때 한 번 비움, 보기 전용이면 안 씀
Prints ASCII only."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['workflow'];S=code['Store']


def ids(store,cable,k=3):
    return [(str(r['core_id'] or ''),str(r['detail'] or '')) for r in store.cores(cable)[:k]]


def links(store,node):
    return {frozenset({(r[0],int(r[1])),(r[2],int(r[3]))}) for r in store.conn.execute(
        'SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=?',(node,))}


class OffAfterClearTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        s=S(self.folder/'before.sqlite3')
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");s.conn.commit()
        self.n1=s.add_node('1',0,0);self.n2=s.add_node('2',300,0);self.n3=s.add_node('3',600,0)
        self.c12=s.add_cable(self.n1,self.n2,'','36C','기설');self.c23=s.add_cable(self.n2,self.n3,'','72C','철거')
        for i,(cid,det,sig) in enumerate([('111','가','ON'),('222','나',''),('333','다','')],1):
            for c in (self.c12,self.c23):
                W.field_slot_write(s,(c,i),[cid,det,'','',sig])
            W.work_view_raw_link(s,self.n2,(self.c12,i),(self.c23,i))
        s.conn.commit()
        self.app=FakeApp(s,'before',self.folder)
        self.app.work_view_ensure_after()
        a=self.after()
        try:self.assertEqual(ids(a,self.c12),[('111','가'),('222','나'),('333','다')],'after starts with the cores')
        finally:a.close()

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def edit(self,**kw):
        r=self.app.work_view_edit(kw);self.assertTrue(r.get('ok'),r);return r

    def after(self):return S(self.folder/'after.sqlite3')

    def signal(self,cable,n,sig):
        return self.edit(op='core_signal',view='before',cable=cable,n=n,signal=sig,confirm=True)

    def test_off_empties_after_and_comes_back(self):
        r=self.signal(self.c23,3,'off')
        self.assertIn('OFF',r.get('note','')+str(r.get('result','')))
        a=self.after()
        try:
            self.assertEqual(ids(a,self.c12),[('111','가'),('222','나'),('','')],'333 gone from after 1-2')
            self.assertEqual(ids(a,self.c23),[('111','가'),('222','나'),('','')],'333 gone from after 2-3')
            self.assertNotIn(frozenset({(self.c12,3),(self.c23,3)}),links(a,self.n2),'splice removed')
            self.assertIn(frozenset({(self.c12,1),(self.c23,1)}),links(a,self.n2),'other splices kept')
        finally:a.close()
        self.assertEqual(ids(self.app.store,self.c23)[2],('333','다'),'before keeps 333')
        print('PASS one-side OFF -> after cable numbers emptied, before kept')
        st=W.work_view_after_status(self.app.store,None,None)  # sanity: works with no data
        d=self.app.work_view_scene()
        aft=d.get('after_status') or (d.get('data') or {}).get('after_status')
        if aft is None:
            b=self.app.store;a=self.after()
            try:
                data=W.work_view_data(b,a);aft=W.work_view_after_status(b,a,data['during'])
            finally:a.close()
        self.assertIn('333',[x['id'] for x in aft['offrows']],'after status puts 333 in off tile')
        self.assertNotIn('333',[x['id'] for x in aft['rows']])
        print('PASS after status: 333 in the off tile (offrows)')
        self.signal(self.c23,3,'on')
        a=self.after()
        try:
            self.assertEqual(ids(a,self.c12),[('111','가'),('222','나'),('333','다')],'333 back in after 1-2')
            self.assertEqual(ids(a,self.c23)[2],('333','다'))
            self.assertIn(frozenset({(self.c12,3),(self.c23,3)}),links(a,self.n2),'splice back')
        finally:a.close()
        print('PASS OFF -> ON: after numbers and splice come back')

    def test_one_undo_restores_both(self):
        self.signal(self.c23,3,'off')
        self.app.work_view_history({'view':'before'})
        self.assertEqual(str(self.app.store.core(self.c23,3)['signal'] or ''),'')
        a=self.after()
        try:self.assertEqual(ids(a,self.c12)[2],('333','다'),'Ctrl+Z brings after back too')
        finally:a.close()
        print('PASS one Ctrl+Z undoes before signal + after clear')

    def test_mismatch_not_cleared(self):
        self.signal(self.c23,3,'off');self.signal(self.c12,3,'on')
        a=self.after()
        try:self.assertEqual(ids(a,self.c12)[2],('333','다'),'ON+OFF = 안맞음 -> not emptied')
        finally:a.close()
        print('PASS ON+OFF (mismatch) keeps after numbers')

    def test_not_work_core_untouched(self):
        # 444 only on the 기설 cable (not a work core) -> not emptied
        s=self.app.store;W.field_slot_write(s,(self.c12,5),['444','라','','','OFF']);s.conn.commit()
        a=self.after()
        try:W.field_slot_write(a,(self.c12,5),['444','라','','','']);a.conn.commit()
        finally:a.close()
        self.signal(self.c23,3,'off')
        a=self.after()
        try:self.assertEqual(ids(a,self.c12,5)[4],('444','라'))
        finally:a.close()
        print('PASS OFF core not on a removed/cut cable is left as it is')

    def test_old_drawing_fixed_on_open(self):
        s=self.app.store;W.field_slot_write(s,(self.c23,3),['333','다','','','OFF']);s.conn.commit()
        a=self.after()
        try:self.assertTrue(W.work_view_off_sync_needed(s,a))
        finally:a.close()
        # view-only PC: nothing written
        class Block:
            def edit_block(self):return 'view only'
        self.app.cloud=Block();self.app.work_view_scene_forget();self.app.work_view_scene()
        a=self.after()
        try:self.assertEqual(ids(a,self.c12)[2],('333','다'),'view-only: not written')
        finally:a.close()
        self.app.cloud=None;self.app.work_view_scene_forget();self.app.work_view_scene()
        a=self.after()
        try:
            self.assertEqual(ids(a,self.c12)[2],('',''),'emptied once on open')
            self.assertFalse(W.work_view_off_sync_needed(s,a),'in step afterwards')
        finally:a.close()
        print('PASS old drawing: emptied once when the page opens, not on a view-only PC')


if __name__=='__main__':
    unittest.main(verbosity=1)
