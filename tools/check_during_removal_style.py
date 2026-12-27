"""V235: 전+후도면 보기의 철거·절단 케이블 = 전도면과 같은 모양.

User: 전+후도면에서 철거케이블이 점선으로 나오는데 전도면이랑 모양이 같아야 함.
In 전+후도면 the 철거 cable is solid dark grey with black X marks and a filled
label pill, 절단 solid red with stars - exactly like 전도면. Only the stage
「철거 대기」 (after 1차 후) keeps its own grey dashed style."""
import unittest

from check_field_survey import wf


def page():
    return wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))


class DuringRemovalStyle(unittest.TestCase):
    def test_same_as_before(self):
        t=page()
        i=t.index('function cableStyle(c)');body=t[i:t.index('function cableBadge',i)]
        d=body[body.index("if(view==='during')"):]
        d=d[:d.index('return {color:\'#1565c0\'')]
        self.assertIn("if(r==='철거')return {color:'#424242',dash:null,w:4,op:1}",d)
        self.assertIn("if(r==='절단')return {color:'#d32f2f',dash:null,w:4,op:1}",d)
        self.assertNotIn("'14 9'",t,'old dashed 철거 line in 전+후도면')
        self.assertIn("x:{bg:'#d1d5db',ring:'#111',ink:'#111'},wait:{bg:'#f1f5f9',ring:'#64748b',ink:'#64748b'}",t,'X marks same black as 전도면 (V517 badges)')
        self.assertIn("open=view==='during'&&rr==='철거대기'",t,'label pill filled like 전도면')
        self.assertNotIn('철거·절단 (점선)',t,'legend')
        self.assertIn("if(r==='철거대기')return {color:'#64748b',dash:'6 6'",t,'stage 철거 대기 unchanged')


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS during removal style' if r.wasSuccessful() else '::error::during removal style')
    raise SystemExit(0 if r.wasSuccessful() else 1)
