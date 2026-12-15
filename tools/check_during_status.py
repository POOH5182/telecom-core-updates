"""V276: 작업중 현황 = 진행 % + 완료/미완료/신호없음, 미완료 이유 6가지.
Prints stay ASCII (Windows console)."""
import unittest
from check_field_survey import wf


def cable(cid,role,n1='A',n2='B',before=True):
    return dict(id=cid,role=role,in_before=before,row=dict(id=cid,n1id=n1,n2id=n2,cable_id=cid))


def core(n,b='',a='',sb='',s='',da=None,ra='',xb='',xa='',bd=''):
    return dict(n=n,b=b,a=a,sb=sb,s=s,da=da,ra=ra,xb=xb,xa=xa,bd=bd,ad='')


def node(nid,role='기설'):return dict(id=nid,role=role,row=dict(name='N'+nid))


class DuringStatus(unittest.TestCase):
    def status(self,cables,cores,nodes=None):
        return wf.work_view_during_status(nodes or [node('A'),node('B'),node('C')],cables,cores)

    def by_id(self,st):return {r['id']:r for r in st['rows']}

    def test_reasons(self):
        cables=[cable('CUT','절단'),cable('NEW','신설','A','C',False)]
        cores={'CUT':[core(1,'K-1','K-1','on',bd='done one'),core(2,'K-2','K-2',''),core(3,'K-3','K-3','off'),
                      core(4,'K-4','K-4','on'),core(5,'K-5','K-5','mismatch'),core(6,'K-6','K-6','on'),core(7,'K-7','K-7','on')],
               'NEW':[core(1,'','K-1',s='신설',da=True),core(2,'','K-2',s='신설'),
                      core(6,'','K-6',s='신설',da=False,ra='X 6번(절단·철거)이 가던 끝단 MDF까지 새 경로 미접속: ...'),
                      core(7,'','K-7',s='신설',xa='신호 ON인데 양쪽이 끝까지 안 이어져 있어요')]}
        st=self.status(cables,cores);r=self.by_id(st)
        self.assertEqual(r['K-1']['state'],'done');self.assertEqual(r['K-1']['detail'],'done one')
        self.assertEqual(r['K-2']['reasons'],[]);self.assertEqual(r['K-2']['state'],'chk')
        self.assertEqual(r['K-3']['state'],'off')
        self.assertEqual(r['K-4']['reasons'],['wait'])
        self.assertIn('mix',r['K-5']['reasons'])
        self.assertEqual(r['K-6']['reasons'],['dest'])
        self.assertEqual(r['K-7']['reasons'],['brk'])
        self.assertEqual((st['total'],st['done'],st['undone'],st['chk'],st['off']),(6,1,4,1,1))
        self.assertIn('NEW',r['K-6']['cables'])
        self.assertEqual(st['by_reason']['wait'],2)

    def test_on_and_off_same_id_is_mismatch(self):
        cables=[cable('CUT','절단'),cable('OLD','기설')]
        cores={'CUT':[core(1,'K-9','','on')],'OLD':[core(1,'K-9','K-9','off',s='유지')]}
        self.assertIn('mix',self.by_id(self.status(cables,cores))['K-9']['reasons'])

    def test_existing_cable_at_removed_node(self):
        nodes=[node('A','철거'),node('B'),node('C')]
        cables=[cable('OLD','기설','A','B'),cable('EMPTY','기설','C','A'),cable('FINE','기설','B','C')]
        cores={'OLD':[core(1,'E-1','E-1','off',s='유지')],'EMPTY':[core(1)],'FINE':[core(1,'F-1','F-1','on',s='유지')]}
        st=self.status(cables,cores,nodes);r=self.by_id(st)
        self.assertEqual(r['E-1']['reasons'],['node']);self.assertEqual(r['E-1']['state'],'undone')
        self.assertTrue(any(x['cable']=='EMPTY' and x['reasons']==['node'] for x in st['rows']))
        self.assertNotIn('F-1',r);self.assertEqual(st['undone'],2)

    def test_page_parts(self):
        page=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for part in ('작업중 진행','data-kpi="d:done"','data-kpi="d:undone"','data-kpi="d:off"','data-kpi="d:r:','function duringBlink','미완료 이유'):
            self.assertIn(part,page)
        self.assertEqual([c for c,_,_ in wf.WORK_DURING_REASONS],['mix','wait','brk','dest','node'])


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::check_during_status failed');raise SystemExit(1)
    print('PASS check_during_status')
