"""V533 (user 2026-12-28):
1. 후도면: 옮긴 절단 케이블도 빨간 ★ (전도면·실시간 작업 노란 ★ 그대로).
2. 케이블 선택 띠·흐르는 점선 = 케이블 규격 색 (색: 상태별이어도, 절단·철거 케이블도).
3. 철거 케이블 선·규격 이름표 = 규격 색 (검정 아님), ✕는 그대로.
4. 누른 케이블의 코어가 한쪽 끝으로만 이어지면 그쪽으로만 화살표 (양쪽이면 가운데에서 양쪽)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import wf
import check_removal_badges as rb


class Source(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for need in ("const rmMovedKind=()=>view==='after'?'cut':'moved';","(mv?rmMovedKind():'cut')","rmKey(rmMovedKind())",
                     "function cableBand(c,g,cls,k){const col=specColor(c);","stroke:specColor(c),'stroke-width':TRACE_C.glowW",
                     "st.length<2?'mid':k===0?entry[i]:k===st.length-1?exit[i]:'mid'","if(ga!==gb)out[route.cable]=ga?c0.b:c0.a","lc=on?TRACE_C.pill:rr==='철거'||rr==='신설'?specColor(c):ROLE_C[rr]"):
            self.assertIn(need,t,need)
        self.assertNotIn('cableStyle(c).color',t)
        print('PASS V533 source')


class Browser(rb.RemovalBadgeBrowser):
    def test_browser(self):
        r=self.app.work_view_edit(dict(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn));self.cp=r['new_cable']
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        js=JS
        for k,v in dict(__CP__=self.cp,__K1__=self.k1,__K0__=self.k0,__K3__=self.k3,__GA__=self.ga,__NN__=self.nn,__N0__=self.n0,__RX__=self.rx).items():js=js.replace(k,json.dumps(v))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8');(d/'run.js').write_text(js,encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS browser: after red star, band spec colour in role mode, one-way arrows')


JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850},deviceScaleFactor:Number(process.env.RM_DPR||1)});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const CP=__CP__,K1=__K1__,K0=__K0__,K3=__K3__,GA=__GA__,NN=__NN__,N0=__N0__,RX=__RX__;
  const kinds=v=>pg.evaluate(([v,id])=>{setView(v);renderAll();return [...document.querySelectorAll(`g.cable[data-id="${id}"] g.rm-mark`)].map(g=>g.dataset.k)},[v,CP]);
  let k=await kinds('after');check(k.length&&k.every(x=>x==='cut'),'after: moved cut = red star '+k);
  if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,'1-후도면-옮긴절단-빨간별.png')});
  k=await kinds('during');check(k.length&&k.every(x=>x==='moved'),'live view keeps yellow '+k);
  // band colour = spec colour even in role colour mode (cut cable: role red #d32f2f vs 12C red)
  const b=await pg.evaluate(id=>{colorMode='role';setView('before');renderAll();select('cable',id);draw();
    const g=document.querySelector(`g.cable[data-id="${id}"]`),band=g.querySelector('path.sel-glow,path.route-glow');return [band&&band.getAttribute('stroke'),specColor(C[id]),cableStyle(C[id]).color]},K1);
  check(b[0]===b[1]&&b[1]!==b[2],'band = spec colour, not role colour: '+JSON.stringify(b));
  if(process.env.RM_SHOT)await pg.screenshot({path:path.join(process.env.RM_SHOT,'2-철거케이블-선택-규격색.png')});
  // 철거 cable = own spec colour (line + spec pill), both colour modes; X marks stay
  for(const mode of ['role','spec']){const rc=await pg.evaluate(([id,mode])=>{colorMode=mode;select(null,null);setView('before');renderAll();
      const g=document.querySelector(`g.cable[data-id="${id}"]`),L=document.querySelector(`g.lab-c[data-cid="${id}"] rect`);
      return [cableStyle(C[id]).color,L&&L.getAttribute('fill'),specColor(C[id]),g.querySelectorAll('g.rm-mark').length]},[K3,mode]);
    check(rc[0]===rc[2]&&rc[1]===rc[2]&&rc[3]>0,'removed cable own colour ('+mode+'): '+JSON.stringify(rc))}
  // route arrows: clicked cable continues only at GA -> flows toward GA (from the other end)
  const rf=await pg.evaluate(([cp,k0,ga])=>{colorMode='spec';route={cable:cp,splices:[{node:ga,frm:cp,to:k0}],colors:{}};const one=routeFrom()[cp];
    route={cable:cp,splices:[],colors:{}};const none=routeFrom()[cp];return [one,none,C[cp].a,C[cp].b]},[CP,K0,GA]);
  check(rf[0]!=='mid'&&rf[0]!==GA&&(rf[0]===rf[2]||rf[0]===rf[3]),'route: one-way from far end '+JSON.stringify(rf));
  check(rf[1]==='mid','route: no continuation -> both ways');
  // core trace: path K0 (MDF-GA) -> copy (GA-NEW1); clicked = last -> flows from NEW1 to GA; clicked = first -> from MDF to GA
  const td=await pg.evaluate(([cp,k0])=>{route=null;traceResult={groups:[{paths:[[{cable_id:k0,frm:'MDF'},{cable_id:cp,frm:'GA'}]]}]};
    sel={kind:'cable',id:cp};const a=traceDirs()[cp];sel={kind:'cable',id:k0};const b=traceDirs()[k0];
    traceResult={groups:[{paths:[[{cable_id:cp,frm:'GA'}]]}]};sel={kind:'cable',id:cp};const c=traceDirs()[cp];traceResult=null;return [a,b,c]},[CP,K0]);
  check(td[0]===NN,'trace: last cable flows toward previous cable (from NEW1) '+JSON.stringify(td));
  check(td[1]===N0,'trace: first cable flows toward next cable (from MDF) '+JSON.stringify(td));
  check(td[2]==='mid','trace: single cable both ways '+JSON.stringify(td));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    r=unittest.main(exit=False).result
    print('PASS after star band dir' if r.wasSuccessful() else '::error::after star band dir')
    raise SystemExit(0 if r.wasSuccessful() else 1)
