"""V518 (user 2026-12-27, mockup 3 「케이블 본래 색 살리기」): a picked core's path uses each cable's own spec colour
(soft band in that colour + darker flowing dashes/arrows in the same hue, line 2 px thicker), other cables fade more
(trace-off), the 「● 12C · 1번」 pill and RN 「P1」 pin are navy. No purple. Prints stay ASCII."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_trace_rn_port as base


class TraceOwnColor(base.TraceRnPort):
    def test_source(self):
        src=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for mark in ("var TRACE_C={glowOp:.32,glowW:26,pill:'#1e293b',fade:.14}",'function traceDark','traceDark(specColor(c))',"stroke:specColor(c),'stroke-width':TRACE_C.glowW",'.cable.route-off.trace-off{opacity:.14}'):
            self.assertIn(mark,src,mark)
        self.assertNotIn("stroke:'#a855f7','stroke-width':26",src)
        print('PASS source: trace uses the cable own colour, navy pill')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page,tr,rn=self.make(True)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');(d/'tr.json').write_text(json.dumps(tr,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: band = cable colour, arrows same colour (V563), pill/pin navy, other cable trace-off')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const T=JSON.parse(fs.readFileSync(path.join(dir,'tr.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async r=>{const q=r.request(),name=q.url().split('/api/')[1].split('?')[0];let p={};try{p=JSON.parse(q.postData()||'{}')}catch(e){}
    let body={ok:true};if(name==='trace')body=T[p.id]||{ok:false,error:'none'};await r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('before')});
  const k=await pg.evaluate(()=>cables.find(c=>c.name==='K100'||cableName(c).includes('K100')).id);
  await pg.evaluate(id=>select('cable',id),k);await pg.waitForTimeout(150);
  await pg.click('#side tr[data-row="2"]');await pg.waitForFunction(()=>traceSet.size>0,null,{timeout:5000});await pg.waitForTimeout(200);
  await pg.evaluate(()=>{sel={kind:null,id:null};editN=null;renderSide();draw()});await pg.waitForTimeout(150);
  const r=await pg.evaluate(id=>{const g=document.querySelector(`#world g.cable[data-id="${id}"]`),glow=g.querySelector('path.trace-glow'),flow=g.querySelector('path.trace-arrow'),dash=g.querySelector('path.trace-flow'),c=C[id],st=cableStyle(c);
    const other=[...document.querySelectorAll('#world g.cable')].filter(x=>x.dataset.id&&!traceSet.has(x.dataset.id));
    return {glow:glow&&glow.getAttribute('stroke'),flow:flow&&flow.getAttribute('fill'),dash:!!dash,own:specColor(c),dark:traceDark(specColor(c)),
      pill:(document.querySelector('#world g.trace-num rect')||{getAttribute:()=>''}).getAttribute('fill'),pin:(document.querySelector('#world g.rn-port-pin rect')||{getAttribute:()=>''}).getAttribute('fill'),
      off:other.map(x=>x.classList.contains('trace-off')),purple:[...document.querySelectorAll('#world path,#world rect')].some(p=>['#7c3aed','#a855f7'].includes(p.getAttribute('stroke'))||['#7c3aed','#a855f7'].includes(p.getAttribute('fill')))}},k);
  check(r.glow===r.own&&r.flow===r.own&&!r.dash,'band + arrows own colour, no dashes (V563): '+JSON.stringify(r));
  check(r.pill==='#1e293b'&&r.pin==='#1e293b','navy pill and pin: '+JSON.stringify(r));
  check(r.off.length&&r.off.every(Boolean),'other cable faded more: '+JSON.stringify(r));
  check(!r.purple,'no purple on the map: '+JSON.stringify(r));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
