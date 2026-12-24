"""V423: 신호·ER 연습 도면 (함체 4개 한 줄, 28가지) + ER 코어 전도면 판정 (user 2026-12-24).

ER 코어 = 가운데 함체에서 멈춘 코어 (시스템상 끊김). 신호 ON = 끝까지 이어야 함 (미완료 'brkon',
양쪽 ON이어도 최종확인 대기 아님). 신호 OFF = 한쪽만 재도 최종확인 대기 ('off'). ON+OFF = 양단 안맞음.
Checks: every case's first verdict = ER_TEST_CASES, the whole practice route (signals, 코어 접속,
최종확인, 신설 케이블, 후도면 최종확인, 불일치정리 맞추기·정리완료) reaches 100%, joining keeps the
joined number's own 내역, and the page has the button. Prints stay ASCII (Windows console)."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp

W=code['App'].__init__.__globals__['workflow']


class LiveApp(FakeApp):
    pass


for _k,_v in code['App'].__dict__.items():
    if _k.startswith('work_view') and _k!='work_view_show_app' and not hasattr(FakeApp,_k):setattr(LiveApp,_k,_v)


class ErDrawing(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        res=W.build_er_test_drawing(code['Store'],self.folder/'made','er')
        (self.folder/'before.sqlite3').write_bytes(Path(res['path']).read_bytes())
        self.store=code['Store'](self.folder/'before.sqlite3')
        self.app=LiveApp(self.store,'before',self.folder)
        s=self.store
        self.C={str(r[1]):str(r[0]) for r in s.conn.execute('SELECT id,cable_id FROM cables')}
        self.N={str(r[1]).split(' ')[0]:str(r[0]) for r in s.conn.execute('SELECT id,name FROM nodes')}

    def tearDown(self):
        self.store.close();self.temp.cleanup()

    def scene(self):
        s=self.app.work_view_scene();return s.get('value',s)

    def rows(self):
        return {r['id']:r for r in self.scene()['during']['rows'] if r.get('bstate')}

    def ed(self,**p):
        r=self.app.work_view_edit(p);self.assertTrue(r.get('ok'),(p,r));return r

    def sig(self,cable,n,v):self.ed(op='core_signal',view='before',cable=self.C[cable],n=n,signal=v,confirm=True)

    def confirm(self,ns):self.ed(op='core_confirm',view='before',keys=[f'ER-{n:02d}' for n in ns],on=True)

    def join(self,a,z):
        self.ed(op='splice_batch',view='before',node=self.N['함체3'],a_cable=self.C['K-23'],b_cable=self.C['K-34'],a_start=a,a_end=z,b_start=a,b_end=z)

    def test_first_verdicts(self):
        r=self.rows();self.assertEqual(len(W.ER_TEST_CASES),28);self.assertEqual(len(r),28)
        bad=[]
        for n,kind,s1,s2,diff,exp,_ in W.ER_TEST_CASES:
            it=r[f'ER-{n:02d}']
            want='done' if n in (1,5) else 'undone'  # V425: same signal both ends + same detail = auto done
            if it['bsig']!=exp or it['bstate']!=want or it['bsame']==diff or bool(it.get('bauto'))!=(n in (1,5)):bad.append((n,it['bsig'],exp,it['bstate'],it['bsame']))
            if kind=='ER' and (s1 or s2) and not (s1=='off' and s2=='off'):self.assertTrue(it['bbrk'],n)
            if kind=='OK':self.assertFalse(it['bbrk'],n)
        self.assertEqual(bad,[])
        d=self.scene()['during'];self.assertEqual((d['btotal'],d['bdone'],d['bready']),(28,2,8))
        print('PASS 28 cases: first verdicts match the table (ER ON = must join, ER OFF one end = final confirm wait, 1 and 5 auto done)')

    def test_rule_er_values(self):
        """ER 15 (both ON) used to wait for final confirm; now it never counts even when confirmed."""
        self.confirm([15,7,9]);r=self.rows()
        self.assertEqual((r['ER-15']['bstate'],r['ER-07']['bstate'],r['ER-09']['bstate']),('undone','undone','done'))
        self.assertIn('brkon',W.AFTER_SIG_WHY)
        print('PASS ER with ON cannot be confirmed before it is joined; ER OFF with one end confirms')

    def test_whole_route(self):
        self.confirm([1,2,5,6,9,10,13,14,21,22])
        self.sig('K-34',3,'on');self.sig('K-34',4,'on');self.sig('K-23',19,'off');self.sig('K-23',20,'off')
        self.sig('K-23',17,'on');self.sig('K-23',18,'on')
        r=self.rows();self.assertEqual([r[f'ER-{n:02d}']['bsig'] for n in (3,4,17,18,19,20)],['ready','ready','brkon','brkon','off','off'])
        self.join(7,8);self.join(11,12);self.join(15,18)
        r=self.rows();self.assertTrue(all(r[f'ER-{n:02d}']['bsig']=='half' and not r[f'ER-{n:02d}']['bbrk'] for n in (7,8,11,12,15,16,17,18)))
        for n in (7,8,15,16,17,18):self.sig('K-34',n,'on')
        for n in (11,12,23,24):self.sig('K-12',n,'on');self.sig('K-34',n,'on')
        self.sig('K-34',25,'on');self.sig('K-34',26,'off');self.sig('K-12',27,'off');self.sig('K-12',28,'on');self.join(28,28);self.sig('K-34',28,'on')
        self.confirm([3,4,7,8,11,12,15,16,17,18,19,20,23,24,25,26,27,28])
        d=self.scene()['during'];self.assertEqual((d['btotal'],d['bdone']),(28,28),[(r['id'],r['bsig']) for r in d['rows'] if r.get('bstate')=='undone'])
        # 후도면: 신설 케이블 함체2-함체3 -> ON 코어 자동 배치
        self.ed(op='cable_add',view='during',a=self.N['함체2'],b=self.N['함체3'],status='신설',spec='36C',cable_id='K-23N')
        af=self.scene()['afterst'];self.assertEqual((af['total'],af['off'],af['ready']),(16,12,16))
        self.ed(op='after_confirm',view='after',keys=[x['key'] for x in af['rows']],on=True,paths={x['key']:x.get('apath') for x in af['rows']})
        af=self.scene()['afterst'];self.assertEqual((af['done'],af['mm']),(16,8))
        self.assertEqual(sorted(m['id'] for m in af['mmrows']),[f'ER-{n:02d}' for n in (2,4,8,12,16,18,24,28)])
        self.assertTrue(all(m.get('known') and m.get('n1','').startswith('함체1') for m in af['mmrows']))
        items=[dict(cable=m['cable'],n=m['n'],id=m['v2'][0],detail=m['v2'][1],n1=m['n1'],n2=m['n2']) for m in af['mmrows']]
        self.ed(op='path_align_many',view='after',how='2',items=items)
        for m in self.scene()['afterst']['mmrows']:
            self.ed(op='after_mm_done',view='after',key=m['key'],on=True,snap=m.get('snap',''),slots=[[x[0],x[1]] for x in m.get('slots',[])])
        af=self.scene()['afterst'];self.assertEqual((af['total'],af['done'],af['undone'],af['mm']),(16,16,0,0))
        print('PASS practice route: before 28/28 done, after 16/16 done + 12 no-signal, 8 detail mismatches settled')

    def test_join_keeps_own_detail(self):
        s=self.store;k23=self.C['K-23'];k34=self.C['K-34']
        for seed_n in (7,8,16):
            s.connect(self.N['함체3'],(k23,seed_n),(k34,seed_n))
            self.assertEqual(s.core(k34,seed_n)['detail'],s.core(k23,seed_n)['detail'])
            self.assertEqual(s.core(k34,seed_n)['core_id'],f'ER-{seed_n:02d}')
        print('PASS a joined empty number takes the detail of the number it is joined to')

    def test_auto_done(self):
        """V425: same signal at both ends + same detail + reaches the last node = done without 최종확인;
        not for ER (even both OFF), different detail or one end; 확정 풀기 keeps it out; changes undo it."""
        r=self.rows()
        self.assertEqual({n:r[f'ER-{n:02d}']['bstate'] for n in (1,2,5,6,15,21,22)},{1:'done',2:'undone',5:'done',6:'undone',15:'undone',21:'undone',22:'undone'})
        self.sig('K-34',3,'on');self.assertEqual(self.rows()['ER-03']['bstate'],'done')   # fixed mismatch, same detail -> auto
        self.sig('K-34',4,'on');self.assertEqual(self.rows()['ER-04']['bstate'],'undone') # different detail -> 최종확인
        self.sig('K-34',1,'off');self.assertEqual(self.rows()['ER-01']['bstate'],'undone') # no longer the same -> back
        self.sig('K-34',1,'on');self.assertEqual(self.rows()['ER-01']['bstate'],'done')
        self.ed(op='core_confirm',view='before',keys=['ER-01'],on=False)
        self.assertEqual(self.rows()['ER-01']['bstate'],'undone')                          # released stays released
        self.confirm([1]);self.assertEqual(self.rows()['ER-01']['bstate'],'done')
        self.ed(op='cable_add',view='during',a=self.N['함체2'],b=self.N['함체3'],status='신설',spec='36C',cable_id='K-23N')
        k5=self.C['K-12'];after=code['Store'](self.folder/'after.sqlite3')
        try:self.assertEqual(after.core(k5,5)['core_id'],'ER-05')                             # auto OFF done empties nothing in 후도면
        finally:after.close()
        print('PASS auto done: same signal+detail completes, ER / different detail do not, release sticks, no after clearing')

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for mark in ('tabTestEr',"makeTestDrawing('er')","brkon:['이어야 함 (ON·끊김)'","bs==='brkon'"):
            self.assertIn(mark,page,mark)
        print('PASS page has the ER practice button and the must-join label')
        for mark in ('function detDiffLine(it)','const dl=detDiffLine(it);return dl+r0'):
            self.assertIn(mark,page,mark)
        print('PASS page shows which numbers hold which detail when details differ (V430)')

    def test_diff_words(self):
        """V430: a diff case has a plainly different word at each end (K-12 elephant vs cat elsewhere)."""
        r=self.rows();s=self.store
        for n,kind,s1,s2,diff,exp,_ in W.ER_TEST_CASES:
            it=r[f'ER-{n:02d}'];dets={' '.join(str(x[2]).split()) for x in it['bslots']}
            k12=s.conn.execute('SELECT detail FROM cores WHERE cable_id=? AND core_index=?',(self.C['K-12'],n)).fetchone()[0]
            if diff:
                self.assertEqual(len(dets),2,(n,dets));self.assertIn('코끼리',k12)
                self.assertTrue(any('고양이' in d for d in dets),(n,dets))
            else:
                self.assertEqual(len(dets),1,(n,dets));self.assertNotIn('코끼리',k12)
        print('PASS diff cases: K-12 elephant vs cat on the other cables; same cases one detail')

    def test_space_only_is_same(self):
        """V430: details that differ only by spaces are the same detail."""
        s=self.store;d=s.conn.execute('SELECT detail FROM cores WHERE cable_id=? AND core_index=1',(self.C['K-23'],)).fetchone()[0]
        s.conn.execute('UPDATE cores SET detail=? WHERE cable_id=? AND core_index=1',('  '+d.replace(' ','   ')+' ',self.C['K-23']));s.conn.commit()
        it=self.rows()['ER-01'];self.assertTrue(it['bsame']);self.assertEqual(it['bstate'],'done')
        print('PASS spaces-only difference is not a detail difference')


if __name__=='__main__':
    unittest.main(verbosity=1)
