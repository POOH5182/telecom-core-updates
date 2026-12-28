"""V506: 이어진 포트 = 케이블이 RN에 닿는 자리에 보라색 「P1」 배지 (초록 표 대신), Esc로 사라짐. V493 (user 2026-12-27): 현황에서 RN 내부 P1에 이어진 코어를 누르면 경로와 함께 RN 옆에 「P1 → 2번 이음」 표가 나온다
(V476 포트 표와 같은 모양). Both the field slot trace ('RN / P1') and the older trace ('RN(P1)'). Prints stay ASCII."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp
from check_after_final_confirm import put,splice


class TraceRnPort(unittest.TestCase):
    def make(self,slot_mode):
        d=Path(self.temp.name)/('s' if slot_mode else 'l');d.mkdir()
        b=code['Store'](d/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        t=b.add_node('TMP END',0,0);rn=b.add_node('RN-A',0,400,node_type='rn');m=b.add_node('MDF',0,800)
        b.ensure_ports(rn,{'mp':1,'sp':0,'p':4})
        k=b.add_cable(t,rn,'K100','12C','철거');j=b.add_cable(m,rn,'J100','12C','철거')
        put(b,k,2,'3060067227','x');put(b,j,5,'11490404','y')
        pi={r['label']:r['port_index'] for r in b.conn.execute('SELECT * FROM ports WHERE node_id=?',(rn,))}
        b.conn.execute("UPDATE ports SET core_id='3060067227' WHERE node_id=? AND label='P1'",(rn,))
        splice(b,rn,(k,2),('PORT:'+rn,pi['P1']))
        if slot_mode:b.conn.execute("INSERT OR REPLACE INTO meta VALUES('field_identity_policy','cable_slots_v72')")
        b.conn.commit();self.stores.append(b)
        app=FakeApp(b,'before',d)
        tr={i:app.work_view_trace({'view':'before','id':i}) for i in ('3060067227','11490404')}
        return app.work_view_text(live='T'),tr,rn

    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.stores=[]
    def tearDown(self):
        for s in self.stores:s.close()
        self.temp.cleanup()

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        for mode in (True,False):
            page,tr,rn=self.make(mode)
            with tempfile.TemporaryDirectory() as d:
                d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');(d/'tr.json').write_text(json.dumps(tr,ensure_ascii=False),encoding='utf-8')
                js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
                r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
            self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: list core on RN P1 shows the port tag next to the RN (slot and older trace); other core none; cleared with path')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const T=JSON.parse(fs.readFileSync(path.join(dir,'tr.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async r=>{const q=r.request(),name=q.url().split('/api/')[1].split('?')[0];let p={};try{p=JSON.parse(q.postData()||'{}')}catch(e){}
    let body={ok:true};if(name==='trace')body=T[p.id]||{ok:false,error:'none'};await r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('before')});
  const tiles=await pg.$$eval('#dash [data-kpi]',e=>e.map(x=>x.dataset.kpi));let at=-1,other=-1;
  for(const k of tiles){await pg.evaluate(k=>{kpiSel=k;kpiPick=null;renderDash()},k);
    at=await pg.evaluate(()=>kpiItems.findIndex(it=>it.id==='3060067227'&&it.n));other=await pg.evaluate(()=>kpiItems.findIndex(it=>it.id==='11490404'&&it.n));if(at>=0)break}
  check(at>=0,'core in a list '+JSON.stringify(tiles)+' '+errors.join('|'));
  await pg.click(`#dash [data-kl="${at}"]`);await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});await pg.waitForTimeout(150);
  const tag=await pg.evaluate(()=>{const g=document.querySelector('#world g.rn-port-tag');return g?{t:g.textContent,done:g.classList.contains('done')}:null});
  check(tag&&tag.t.includes('P1')&&tag.t.includes('2')&&tag.done,'port tag next to RN: '+JSON.stringify(tag));
  /* V506 (user, 예시 1번): 보라색 「P1」 배지가 케이블 K가 RN에 닿는 자리(RN 위쪽 선 위)에, RN 오른쪽 초록 표는 없음 */
  const pin=await pg.evaluate(()=>{const g=document.querySelector('#world g.rn-port-pin');if(!g)return null;const rn=nodes.find(x=>x.type==='rn'),m=/translate\(([-\d.]+) ([-\d.]+)\)/.exec(g.getAttribute('transform')||'');
    return {x:m?+m[1]:NaN,y:m?+m[2]:NaN,rx:rn.x,ry:rn.y,fill:g.querySelector('rect').getAttribute('fill'),text:g.querySelector('text').textContent,green:!!document.querySelector('#world g.rn-port-tag:not(.rn-port-pin)')}});
  check(pin&&pin.text==='P1'&&pin.fill==='#1e293b'&&!pin.green&&Math.abs(pin.x-pin.rx)<2&&pin.y<pin.ry-30&&pin.y>pin.ry-90,'navy P1 pin (V517) where the cable meets the RN: '+JSON.stringify(pin));
  check(await pg.evaluate(()=>[...document.querySelectorAll('g.trace-num text')].some(t=>t.textContent.endsWith('2번'))),'cable pill shows 2번');
  /* V539 (user: 축소하면 「IN」과 「12C · 1번」·함체 이름표가 겹침): 축소해도 포트 배지·경로 이름표·함체 이름표가 서로 안 겹침 */
  for(const f of [1.6,2.5]){const ov=await pg.evaluate(f=>{const v0={...vb};vb.x-=vb.w*(f-1)/2;vb.y-=vb.h*(f-1)/2;vb.w*=f;vb.h*=f;applyView();fixLabels();
    const R=sel=>[...document.querySelectorAll('#world '+sel)].filter(e=>e.style.display!=='none').map(e=>{const b=(e.querySelector('rect')||e).getBoundingClientRect();return {sel,l:b.left,r:b.right,t:b.top,b:b.bottom}});
    const items=[...R('g.rn-port-pin'),...R('g.trace-num'),...R('g.lab-n')],bad=[];
    for(let i=0;i<items.length;i++)for(let j=i+1;j<items.length;j++){const A=items[i],B=items[j];if(A.sel==='g.lab-n'&&B.sel==='g.lab-n')continue;if(A.r>B.l&&B.r>A.l&&A.b>B.t&&B.b>A.t)bad.push([A.sel,B.sel,Math.round(A.t),Math.round(A.b),Math.round(B.t),Math.round(B.b)])}
    const pins=items.filter(x=>x.sel==='g.rn-port-pin').length,pills=items.filter(x=>x.sel==='g.trace-num').length;vb=v0;applyView();fixLabels();return {bad,pins,pills}},f);
    check(ov.pins===1&&ov.pills>=1&&!ov.bad.length,'zoom out x'+f+': pin, path pill and name cards apart '+JSON.stringify(ov))}
  if(process.env.RNPIN_SHOT){await pg.evaluate(()=>{const rn=nodes.find(x=>x.type==='rn');focusOn(rn.x,rn.y-150)});await pg.waitForTimeout(200);await pg.screenshot({path:process.env.RNPIN_SHOT})}
  if(other>=0){await pg.click(`#dash [data-kl="${other}"]`);await pg.waitForFunction(()=>traceSet.size>0&&traceId==='11490404',null,{timeout:5000});await pg.waitForTimeout(150);
    check(!(await pg.$('#world g.rn-port-tag')),'core not on a port: no tag')}
  await pg.click(`#dash [data-kl="${at}"]`);await pg.waitForFunction(()=>traceId==='3060067227',null,{timeout:5000});await pg.waitForTimeout(150);
  check(await pg.$('#world g.rn-port-tag'),'tag again');
  await pg.keyboard.press('Escape');await pg.waitForTimeout(100);check(!(await pg.$('#world g.rn-port-tag')),'Esc removes the pin '+await pg.evaluate(()=>traceSet.size));
  /* V538 (user: 축소하면 RN 옆 「IN」이 너무 작아 안 보임): 오른쪽 포트 표는 축소해도 같은 화면 크기, RN 기호(빨간 테두리) 밖 */
  const side=await pg.evaluate(async()=>{const rn=nodes.find(x=>x.type==='rn');rnFocus={id:rn.id,port:'I_P1',cid:'X'};draw();
    const m=()=>{const t=document.querySelector('#world g.rn-side-tag rect'),r=document.querySelector('#world g.rn-focus circle');if(!t||!r)return null;const a=t.getBoundingClientRect(),b=r.getBoundingClientRect();return {h:a.height,left:a.left,ringR:b.right,txt:document.querySelector('#world g.rn-side-tag').textContent}};
    const z1=m();vb.x-=vb.w*2;vb.y-=vb.h*2;vb.w*=5;vb.h*=5;applyView();fixLabels();const z5=m();rnFocus=null;draw();return {z1,z5}});
  check(side.z1&&side.z5&&side.z5.h>23&&side.z5.h<30&&Math.abs(side.z5.h-side.z1.h)<3&&side.z5.left>=side.z5.ringR-1&&side.z1.left>=side.z1.ringR-1,'side port tag same size when zoomed out and outside the RN ring: '+JSON.stringify(side));
  /* V550 (user: 예시 「다」): 포트 표·보라 배지 = 케이블 규격 이름표보다 조금 크게 (높이 비율 1.1~1.3) */
  const rel=await pg.evaluate(()=>{const rn=nodes.find(x=>x.type==='rn');rnFocus={id:rn.id,port:'I_P1',cid:'X'};draw();
    const t=+document.querySelector('#world g.rn-side-tag rect').getAttribute('height'),c=+document.querySelector('#world g.lab-c rect').getAttribute('height');rnFocus=null;draw();return {t,c}});
  check(rel.t/rel.c>1.1&&rel.t/rel.c<1.3,'port tag a little bigger than the cable pill: '+JSON.stringify(rel));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
