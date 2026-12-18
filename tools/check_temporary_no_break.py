"""V359 (user): 임시코어는 중간중간 끊겨도 되는 코어 -> 끊김(빨간 번호·「끊김」 상자·미접속·미완료)으로 안 보여요.
진짜 코어ID는 그대로 끊김으로 보여요."""
import inspect
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf


class TemporaryNoBreak(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'w.sqlite3')
        self.mdf=s.add_node('MDF',0,0);self.j=s.add_node('함체 J',240,0);self.x=s.add_node('함체 X',480,0);self.y=s.add_node('함체 Y',720,0)
        self.f=s.add_cable(self.mdf,self.j,'F','12C','기설');self.d=s.add_cable(self.j,self.x,'D','12C','기설')
        self.e=s.add_cable(self.x,self.y,'E','12C','기설')
        for n,cid in ((1,'CORE-1'),(2,'임시-7')):
            s.update_core(self.f,n,(cid,'내역','normal','','on'));s.update_core(self.d,n,(cid,'내역','normal','','on'))
            s.connect(self.j,(self.f,n),(self.d,n))
    def tearDown(self):self.s.close();self.temp.cleanup()

    def test_route_boxes_skip_temporary_stops(self):
        model=wf.cable_route_overview(self.s,self.f)
        self.assertEqual(model['bad'],[1],model['bad'])
        self.assertEqual([st['nums'] for st in model['stops']],[[1]],model['stops'])
        x=next(e for e in model['ends'] if e['name']=='함체 X')
        self.assertEqual(x['stop'],1,x)
        self.assertEqual([c['number'] for c in x['cores']],[1])
        flags={tuple(p[:2]):p[2] for sp in model['splices'] for p in sp['pairs']}
        self.assertEqual(flags,{(1,1):1,(2,2):0},flags)
        allm=wf.splice_overview(self.s)
        self.assertEqual([st['nums'] for st in allm['stops']],[[1]],allm['stops'])
        flags={tuple(p[:2]):p[2] for sp in allm['splices'] for p in sp['pairs']}
        self.assertEqual(flags,{(1,1):1,(2,2):0},flags)
        print('PASS temporary core ends are not break boxes, red numbers or unjoined; real cores still are')

    def test_work_view_hides_temporary_incomplete(self):
        src=inspect.getsource(wf.work_view_data)
        self.assertIn("if da is False and aid.startswith('임시-'):da,ra=None,''",src)
        self.assertIn("if db is False and bid.startswith('임시-'):db,rb=None,''",src)
        print('PASS work view rows: temporary cores are not shown as incomplete')


if __name__=='__main__':unittest.main()
