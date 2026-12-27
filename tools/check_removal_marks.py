"""V253: 전+후도면 철거 케이블 X 표시가 이름표에 가려지지 않음.

User: 전도면에서 철거케이블로 바꿨는데 전+후도면에서 그 케이블에 X 표시가 안 돼 있음.
A cable shorter than 300 had one X at its middle, exactly under its name pill
(drawn above the line), so it looked unmarked. Marks now skip the label/badge
and facility symbols; if none is left, one X goes in each free stretch.
Also (same version): 신설 cables in 전+후도면 draw as a long dashed line."""
import unittest

from check_field_survey import wf


def page():
    return wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))


class RemovalMarks(unittest.TestCase):
    def test_marks_avoid_label(self):
        t=page()
        self.assertIn('function removalMarks(c,rr,line)',t)
        # V384: draw keeps the marks in rmk (also sent to the 엑셀 도형 export) before drawing them
        self.assertTrue('removalMarks(c,rr,line).forEach(m=>{' in t or ('const rmk=removalMarks(c,rr,line);' in t and ('rmk.forEach(m=>{' in t or 'rmk.forEach(m=>rmBadge(' in t)),'draw uses the label-aware marks')
        self.assertNotIn('(c.marks||[]).forEach(m=>{',t,'old marks (hidden under label) not drawn directly')
        body=t[t.index('function removalMarks'):t.index('function star(')]
        for need in ("rr==='철거'||rr==='철거대기'||rr==='절단'",'getTotalLength','getPointAtLength','cableName(c)','cableBadge(c)','Math.floor(L/150)','.filter(free)'):
            self.assertIn(need,body,need)
        # V517: X/star drawn as round badges (rmBadge); 철거 X black, 철거 대기 gray (V235 colours kept)
        self.assertIn("x:{bg:'#d1d5db',ring:'#111',ink:'#111'},wait:{bg:'#f1f5f9',ring:'#64748b',ink:'#64748b'}",t,'X colour unchanged (V235)')

    def test_new_cable_dashed_during(self):
        t=page()
        self.assertIn("const NEW_DASH='18 10'",t)
        body=t[t.index('function cableStyleRole(c)'):t.index('function cableBadge')]
        d=body[body.index("if(view==='during')"):]
        self.assertIn("if(r==='신설')return {color:'#f59e0b',dash:NEW_DASH,cap:'butt',w:6,op:1}",d[:d.index('}\n')+400])
        self.assertIn("'stroke-linecap':st.cap||'round'",t)
        self.assertIn("['#f59e0b',NEW_DASH,'신설 (점선)',6]",t,'legend')

    def test_new_cable_dashed_after(self):
        """V335 (user): 후도면 신설 케이블도 점선 (실선이던 것)."""
        t=page()
        body=t[t.index('function cableStyleRole(c)'):t.index('function cableBadge')]
        tail=body[body.rindex("if(r==='절단')"):]
        self.assertIn("if(r==='신설')return {color:'#f59e0b',dash:NEW_DASH,cap:'butt',w:6,op:1}",tail)
        self.assertNotIn("dash:null,w:6",body)
        self.assertIn("after:[['#1565c0',null,'기설'],['#f59e0b',NEW_DASH,'신설 (점선)',6]]",t,'after legend')
        self.assertNotIn("신설 굵게",t)


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS removal marks' if r.wasSuccessful() else '::error::removal marks')
    raise SystemExit(0 if r.wasSuccessful() else 1)
