"""V566 (user 2026-12-28): 시스템 1-1-1 / 2-2-2 / 3-3-3, 현장은 3-3-8 -> 현장조사대로 넣었더니 끊김·양단 안맞음·미완료.

전도면에서는 현장 접속이 경로를 정해요:
- 현장 경로에 있는 빈 번호(8번)는 그 코어로 봐요 (표에 코어ID를 흐리게, 「빈 번호」 표시·접속 끊기 없음)
- 현장 경로가 안 지나가는 같은 코어ID 번호(3번)는 시스템 값일 뿐: 끊김·양단 안맞음·미완료로 안 셈 (저장 값은 그대로)
- 진짜 가운데서 끊긴 코어는 계속 끊김, 한쪽 ON·한쪽 OFF는 계속 양단 안맞음. Prints stay ASCII."""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
code=runpy.run_path(str(ROOT/'app'/'telecom_core_app.pyw'),run_name='field_check')
wf=code['App'].__init__.__globals__['workflow']
IDS={1:'123123',2:'3332',3:'1123'}


class FieldPathWins(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'b.sqlite3')
        s.conn.execute("INSERT INTO meta VALUES('active_scenario','before')")
        self.n=[s.add_node(x,i*300,0) for i,x in enumerate(['44','123','12','4444444'])]
        self.c=[s.add_cable(self.n[i],self.n[i+1],f'C{i}','12C','기설') for i in range(3)]
        for k,cid in IDS.items():
            for cc in self.c:s.update_core(cc,k,(cid,'d'+cid,'normal','',''))
        for k in (1,2):
            s.connect(self.n[1],(self.c[0],k),(self.c[1],k));s.connect(self.n[2],(self.c[1],k),(self.c[2],k))
        s.connect(self.n[1],(self.c[0],3),(self.c[1],3))
        # field survey: 3 goes on to the third cable's 8 (8 stays empty, 3 keeps the system ID)
        s.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.n[2],self.c[1],3,self.c[2],8));s.conn.commit()

    def tearDown(self):
        self.s.close();self.temp.cleanup()

    def sig(self,ci,k,v):
        self.s.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(v,self.c[ci],k));self.s.conn.commit()

    def rows(self):
        D=wf.work_view_data(self.s,None)
        return D,{(i,r['n']):r for i,cc in enumerate(self.c) for r in D['cores'][cc]}

    def test_field_path_is_complete(self):
        self.sig(2,8,'on');self.sig(0,3,'on');self.sig(2,3,'off')
        D,r=self.rows()
        for key in ((0,3),(1,3),(2,8)):
            self.assertIs(r[key]['db'],True,(key,r[key]));self.assertFalse(r[key]['xb'],r[key]);self.assertFalse(r[key]['ks'],r[key])
        self.assertIsNone(r[(2,3)]['db']);self.assertFalse(r[(2,3)]['xb']);self.assertFalse(r[(2,3)]['ks']);self.assertFalse(r[(2,3)]['kx'])
        self.assertIn('시스템상 1123',r[(2,3)]['lb']);self.assertIn('8번',r[(2,3)]['lb'])
        self.assertEqual(r[(2,8)]['fb'],'1123')
        self.assertEqual(self.s.core(self.c[2],3)['core_id'],'1123');self.assertEqual(str(self.s.core(self.c[2],8)['core_id'] or ''),'')  # stored values untouched
        self.assertFalse([i for i in D['issues']['before'] if i.get('kind')=='끊김'])
        self.assertEqual(D['stops']['before'],{})
        print('PASS field path 3-3-8 is complete, the system number 3 is only a note (no break / mismatch / unfinished)')

    def test_real_cut_still_breaks(self):
        self.s.conn.execute('DELETE FROM splices WHERE node_id=? AND cable2_id=? AND core2_index=8',(self.n[2],self.c[2]));self.s.conn.commit()
        _,r=self.rows()
        self.assertIs(r[(0,3)]['db'],False,r[(0,3)]);self.assertIs(r[(2,3)]['db'],False,r[(2,3)])
        print('PASS a core really cut in the middle is still unfinished')

    def test_real_mismatch_still_shows(self):
        self.sig(0,3,'on');self.sig(2,8,'off')
        _,r=self.rows()
        self.assertTrue(r[(0,3)]['xb']);self.assertTrue(r[(2,8)]['xb'])
        print('PASS ON at one end and OFF at the other end of the field path is still a mismatch')

    def test_page_hides_empty_join_button(self):
        src=Path(wf.__file__).read_text(encoding='utf-8')
        for part in ("if(side==='b'&&r.fb)return","!((s.v==='before'||s.id==='b')&&r.fb)&&","b&&r.lb?","fb=b_fids.get(slot,'')"):
            self.assertIn(part,src)
        print('PASS page shows the field core on the empty number and no empty-join button there')


if __name__=='__main__':
    unittest.main()
