"""V522 전도면 최종확인 = 그때 경로 기억, 끝단(경로)이 바뀌면 「다시 확인」 (user 2026-12-27 「1번해줘」).

- 최종확인하면 그 코어의 경로(케이블·번호)와 끝 함체를 저장
- 함체·케이블을 더 이어서 경로가 바뀌면 완료가 풀려 미완료 「다시 확인」, 전 끝단 -> 지금 끝단
- 양쪽 신호가 맞으면 「최종확인만 하면 됨」 묶음(ready), 다시 최종확인하면 새 경로로 완료
- 함체 이름 바꾸기·옮기기는 경로가 바뀐 게 아님
- 예전 최종확인(경로 없음)은 업데이트해도 풀리지 않고, 열 때 지금 경로를 기준으로 한 번 저장
- 확정 풀기 그대로, 페이지 코드 있음
Prints ASCII only."""
import json
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['App'].__init__.__globals__['workflow'];S=code['Store']


class LiveApp(FakeApp):
    pass


for _k,_v in code['App'].__dict__.items():
    if _k.startswith('work_view') and _k!='work_view_show_app' and not hasattr(FakeApp,_k):setattr(LiveApp,_k,_v)


class ConfirmPathTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        s=S(self.folder/'before.sqlite3')
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");s.conn.commit()
        self.n1=s.add_node('N1',0,0);self.n2=s.add_node('N2',300,0);self.n3=s.add_node('N3',600,0)
        self.c12=s.add_cable(self.n1,self.n2,'','12C','기설');self.c23=s.add_cable(self.n2,self.n3,'','12C','철거')
        for c in (self.c12,self.c23):
            r=s.core(c,1);s.update_core(c,1,['111','A',r['status1'],r['status2'],'on'])
        W.work_view_raw_link(s,self.n2,(self.c12,1),(self.c23,1))
        s.conn.commit()
        self.store=s;self.app=LiveApp(s,'before',self.folder)

    def tearDown(self):
        self.store.close();self.temp.cleanup()

    def ed(self,**p):
        r=self.app.work_view_edit(p);self.assertTrue(r.get('ok'),(p,r));return r

    def scene(self):
        v=self.app.work_view_scene();return v.get('value',v)

    def row(self):
        return [r for r in self.scene()['during']['rows'] if str(r.get('id'))=='111'][0]

    def confirm(self,on=True):self.ed(op='core_confirm',view='before',keys=['111'],on=on)

    def extend(self):
        n4=self.ed(op='node_add',view='before',name='N4',type='hamche',x=900,y=0)['result']
        c34=self.ed(op='cable_add',view='before',a=self.n3,b=n4,spec='12C',status='기설')['result']
        self.ed(op='splice_batch',view='before',node=self.n3,a_cable=self.c23,b_cable=c34,a_start=1,a_end=1,b_start=1,b_end=1)
        return c34

    def test_confirm_saves_path_then_route_change_asks_again(self):
        self.confirm()
        e=W.work_view_confirmed(self.store)['111']
        self.assertEqual(e['path'],sorted([f'{self.c12}#1',f'{self.c23}#1']));self.assertEqual(e['ends'],['N1','N3'])
        self.assertEqual(self.row()['bstate'],'done')
        c34=self.extend()
        r=self.row()
        self.assertEqual(r['bstate'],'undone','route changed -> not done');self.assertTrue(r.get('bagain'))
        self.assertEqual(r['bwas'],['N1','N3']);self.assertEqual(r['bnow'],['N1','N4'])
        self.ed(op='core_signal',view='before',cable=c34,n=1,signal='on',confirm=True)
        r=self.row();self.assertEqual(r['bsig'],'ready','both ends ON -> in the confirm-only group');self.assertEqual(r['bstate'],'undone')
        self.confirm()
        r=self.row();self.assertEqual(r['bstate'],'done');self.assertFalse(r.get('bagain'))
        self.assertIn(f'{c34}#1',W.work_view_confirmed(self.store)['111']['path'])
        print('PASS confirm keeps path; longer route -> again (N1,N3 -> N1,N4); confirm again -> done with new path')

    def test_rename_and_move_keep_done(self):
        self.confirm()
        self.store.conn.execute("UPDATE nodes SET name='NEW3',x=700,y=50 WHERE id=?",(self.n3,));self.store.conn.commit()
        self.assertEqual(self.row()['bstate'],'done')
        print('PASS rename / move of a node is not a route change')

    def test_old_confirm_without_path(self):
        self.store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                                (W.CONFIRM_KEY,json.dumps({'111':{'at':'2026-12-20 10:00'}})));self.store.conn.commit()
        v=self.scene();self.assertEqual(v['bconf_fill'],1)
        self.assertEqual(self.row()['bstate'],'done','old 완료 stays after update')
        self.ed(op='confirm_path_fill',view='before')
        e=W.work_view_confirmed(self.store)['111'];self.assertEqual(e['at'],'2026-12-20 10:00');self.assertEqual(len(e['path']),2)
        self.assertEqual(self.scene()['bconf_fill'],0)
        self.extend();self.assertTrue(self.row().get('bagain'),'after the base is saved a change asks again')
        print('PASS old confirmations: not undone by the update, base path saved once, later change -> again')

    def test_release_still_works(self):
        self.confirm();self.confirm(False)
        self.assertNotIn('111',W.work_view_confirmed(self.store))
        print('PASS unconfirm still removes')

    def test_page(self):
        page=W.WORK_VIEW_TEMPLATE
        for t in ("op:'confirm_path_fill'",'D.bconf_fill>0','it.bagain&&it.state',"bagain:!!it.bagain",'끝단 바뀜'):self.assertIn(t,page)
        print('PASS page: again reason in the list, base path fill on open')


if __name__=='__main__':
    unittest.main(verbosity=1)
