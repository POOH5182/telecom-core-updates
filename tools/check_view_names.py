"""V338: 보기 이름 전도면·후도면·전+후도면 + 순서, 보기마다 평행 케이블 다시 나누기.

User: 작업전/작업중/작업후 -> 전도면 · 후도면 · 전+후도면 (이 순서, 숫자키 1·2·3도 같은 순서).
User: 두 함체 사이 신설1조+철거1조 -> 전도면은 철거 케이블이 가운데, 후도면은 신설 케이블이 가운데,
전+후도면은 둘이 나란히. (The page spreads parallel lines only over the cables the view shows.)"""
import json,shutil,subprocess,unittest

from check_field_survey import wf


def page():
    return wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))


def js_fn(t,name):
    i=t.index('function '+name+'(');depth=0;j=t.index('{',i)
    for k in range(j,len(t)):
        if t[k]=='{':depth+=1
        elif t[k]=='}':
            depth-=1
            if not depth:return t[i:k+1]
    raise AssertionError(name)


class ViewNames(unittest.TestCase):
    def test_names_and_order(self):
        t=page()
        self.assertIn("const VIEWS=[['before','전도면',",t)
        v=t[t.index('const VIEWS='):t.index(';',t.index('const VIEWS='))]
        self.assertLess(v.index("'before'"),v.index("'after'"))
        self.assertLess(v.index("'after'"),v.index("'during'"))
        self.assertIn("'전+후도면'",v)
        # V464 (user): 보기 단추 = 전도면 · 후도면 · 실시간 작업 (전+후도면 단추 뺌); 숫자 키도 단추 순서
        self.assertIn("setView(TABS[i][0])",t,'number keys follow the tab order')
        self.assertIn("const TABS=[VIEWS[0],VIEWS[1],['live','실시간 작업'",t)
        # V464: 「작업중」 is now a 실시간 작업 현황 tile name (user's word), the old view names stay gone
        for old in ('작업전','작업후','작업중 보기','작업전 보기','작업후 보기'):
            self.assertNotIn(old,t,old)

    def test_python_labels(self):
        self.assertEqual(dict(wf.WORK_VIEW_MODES),{'before':'전도면','during':'전+후도면','after':'후도면'})

    def test_parallel_regroup(self):
        node=shutil.which('node')
        if not node:
            print('node missing: skip run');return
        t=page()
        src='\n'.join(js_fn(t,n) for n in ('parStep','pgeo','ppath','plens','ppoint','peven','psvg','geoFor','applyGeo'))
        harness=src+"""
const P_GAP=26,P_END=18,P_TAPER=65,P_GAP_PX=14,P_MIN_PX=9,P_SPAN_PX=36,P_END_PX=9,P_TAPER_PX=34;let parK=1;  // V610
const VISIBLE={before:['기설','철거','절단'],during:['기설','철거','절단','신설'],after:['기설','신설']};
let view='before',stage=null;const movedCut=()=>false;
const shown=c=>VISIBLE[view].includes(c.role);
const P={before:[0,0],during:[0,0],after:[0,0]},Q={before:[400,0],during:[400,0],after:[400,0]};
const nodes=[{id:'A',pos:P},{id:'B',pos:Q}],N={A:nodes[0],B:nodes[1]};
const cables=[{id:'new',a:'A',b:'B',role:'신설',pi:[0,2]},{id:'old',a:'A',b:'B',role:'철거',pi:[1,2]}];
cables.forEach(c=>{c.geo={};['before','during','after'].forEach(k=>c.geo[k]=geoFor(c,k))});
const out={};
for(const v of ['before','after','during']){view=v;applyGeo();out[v]=Object.fromEntries(cables.filter(shown).map(c=>[c.id,c.mid]))}
console.log(JSON.stringify(out));
"""
        r=subprocess.run([node,'-e',harness],capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(r.returncode,0,r.stderr)
        o=json.loads(r.stdout)
        self.assertEqual(list(o['before']),['old']);self.assertEqual(o['before']['old'],[200,0],'전도면: 철거 가운데')
        self.assertEqual(list(o['after']),['new']);self.assertEqual(o['after']['new'],[200,0],'후도면: 신설 가운데')
        self.assertEqual(len(o['during']),2)
        self.assertNotEqual(o['during']['old'][1],0);self.assertNotEqual(o['during']['new'][1],0)
        self.assertNotEqual(o['during']['old'][1],o['during']['new'][1],'전+후도면: 나란히')


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS view names' if r.wasSuccessful() else '::error::view names')
    raise SystemExit(0 if r.wasSuccessful() else 1)
