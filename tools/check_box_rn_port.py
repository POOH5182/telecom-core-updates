"""V516 (user 2026-12-27): in the core connection boxes view (route.all) a box on the RN inner-port side (IN / P1 / P1~P2)
opens that RN in the side panel like a cable box opens its cable, and the box's port rows are highlighted in
the RN inner-port table. Another click / the same box again / Esc clears it. Also the box-pick colours are the
blue set (pressed blue, partner light blue) and the box rows are light blue. Prints stay ASCII."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp
from check_after_final_confirm import put,splice


class BoxRnPort(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();d=Path(self.temp.name)
        b=self.store=code['Store'](d/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        t=b.add_node('TMP END',0,0);rn=self.rn=b.add_node('RN-A',0,400,node_type='rn');m=b.add_node('MDF',0,800)
        b.ensure_ports(rn,{'mp':1,'sp':0,'p':4})
        k=self.k=b.add_cable(t,rn,'K100','12C','철거');j=b.add_cable(m,rn,'J100','12C','철거')
        put(b,k,2,'3060067227','x');put(b,k,3,'3060067228','x2');put(b,j,5,'11490404','y')
        pi={r['label']:r['port_index'] for r in b.conn.execute('SELECT * FROM ports WHERE node_id=?',(rn,))}
        b.conn.execute("UPDATE ports SET core_id='3060067227' WHERE node_id=? AND label='P1'",(rn,))
        b.conn.execute("UPDATE ports SET core_id='3060067228' WHERE node_id=? AND label='P2'",(rn,))
        splice(b,rn,(k,2),('PORT:'+rn,pi['P1']));splice(b,rn,(k,3),('PORT:'+rn,pi['P2']))
        b.conn.commit()
        self.app=FakeApp(b,'before',d)

    def tearDown(self):
        self.store.close();self.temp.cleanup()

    def test_source(self):
        src=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for mark in ('function pickBoxPort','rnBoxPorts','boxPortLabels','var HL_C=','const PKC=b=>b===pick?HL_C.strong:HL_C.soft'):
            self.assertIn(mark,src,mark)
        self.assertNotIn('tbody tr.boxhit td{background:#fde68a}',src)
        print('PASS source: port box opens RN panel, blue highlight set')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        route=self.app.work_view_route({'view':'before','all':True})
        self.assertTrue(route.get('ok'),route)
        self.assertTrue(any(sp.get('port') for sp in route['value']['splices']),route)
        W=code['workflow'];info=W.rn_ports_info(self.store,self.rn);info['tsv']=W.rn_ports_tsv(info);rnp={'ok':True,'value':info}
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            (d/'ans.json').write_text(json.dumps({'route':route,'rn_ports':rnp,'rn':self.rn,'k':self.k},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: RN port box -> RN panel with P1/P2 rows highlighted; cable box -> cable panel (light blue rows); Esc clears')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const A=JSON.parse(fs.readFileSync(path.join(dir,'ans.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async r=>{const q=r.request(),name=q.url().split('/api/')[1].split('?')[0];
    let body={ok:true};if(name==='route')body=A.route;else if(name==='rn_ports')body=A.rn_ports;await r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('before')});
  await pg.evaluate(()=>showAllBoxes());
  await pg.waitForFunction(()=>document.querySelectorAll('g.route-box').length>0,null,{timeout:5000});
  const keys=await pg.evaluate(()=>[...document.querySelectorAll('g.route-box')].map(g=>g.dataset.key));
  const pk=keys.find(k=>k.split('|')[1].startsWith('PORT:'));check(pk,'port box drawn: '+JSON.stringify(keys));
  await pg.evaluate(k=>pickBox(k),pk);
  await pg.waitForFunction(rn=>sel.kind==='node'&&sel.id===rn&&document.querySelectorAll('#rnCmp tr.nc-on').length>0,A.rn,{timeout:5000}).catch(()=>{});
  const s1=await pg.evaluate(()=>({sel:sel.kind+':'+sel.id,all:!!(route&&route.all),pick:routePick,on:[...document.querySelectorAll('#rnCmp tr.nc-on')].map(t=>t.dataset.rnp).sort(),
    bg:(document.querySelector('#rnCmp tr.nc-on td')?getComputedStyle(document.querySelector('#rnCmp tr.nc-on td')).backgroundColor:''),
    fill:(document.querySelector('g.route-box.route-pick rect.rb-main')||{getAttribute:()=>''}).getAttribute('fill')}));
  check(s1.sel==='node:'+A.rn&&s1.all&&s1.pick,'port box opens the RN and keeps the boxes: '+JSON.stringify(s1));
  check(JSON.stringify(s1.on)==='["P1","P2"]','P1~P2 box highlights both port rows: '+JSON.stringify(s1));
  check(s1.bg==='rgb(219, 234, 254)','port rows light blue: '+s1.bg);
  /* the partner box (cable side) -> cable panel, RN highlight gone */
  const ck=keys.find(k=>k!==pk&&k.split('|')[1]===A.k);check(ck,'cable side box');
  await pg.evaluate(k=>pickBox(k),ck);await pg.waitForTimeout(150);
  const s2=await pg.evaluate(()=>({sel:sel.kind+':'+sel.id,rb:rnBoxPorts,hit:document.querySelectorAll('#side tr.boxhit').length,
    bg:(document.querySelector('#side tr.boxhit td')?getComputedStyle(document.querySelector('#side tr.boxhit td')).backgroundColor:''),
    glow:[...document.querySelectorAll('g.route-pick-cable path.rb-cable-hi')].map(p=>p.getAttribute('stroke')),own:cableStyle(C[sel.id]).color}));
  check(s2.sel==='cable:'+A.k&&!s2.rb&&s2.hit===2,'cable box opens the cable, RN rows cleared: '+JSON.stringify(s2));
  check(s2.bg==='rgb(219, 234, 254)','box rows light blue (not yellow): '+s2.bg);
  check(s2.glow.length&&s2.glow.every(x=>x===s2.own),'pressed cable band = cable own colour (V519): '+JSON.stringify(s2.glow));
  /* back to the port box, then Esc clears pick + row highlight */
  await pg.evaluate(k=>pickBox(k),pk);await pg.waitForTimeout(150);
  check(await pg.evaluate(()=>document.querySelectorAll('#rnCmp tr.nc-on').length)===2,'port rows again');
  await pg.keyboard.press('Escape');await pg.waitForTimeout(150);
  const s3=await pg.evaluate(()=>({pick:routePick,rb:rnBoxPorts,on:document.querySelectorAll('#rnCmp tr.nc-on').length,all:!!(route&&route.all)}));
  check(!s3.pick&&!s3.rb&&s3.on===0&&s3.all,'Esc clears the box pick and port rows, boxes stay: '+JSON.stringify(s3));
  /* same box twice = off */
  await pg.evaluate(k=>{pickBox(k);pickBox(k)},pk);await pg.waitForTimeout(150);
  check(await pg.evaluate(()=>!rnBoxPorts&&document.querySelectorAll('#rnCmp tr.nc-on').length===0),'same box again clears');
  if(process.env.BOXRN_SHOT){await pg.evaluate(k=>pickBox(k),pk);await pg.waitForTimeout(300);await pg.screenshot({path:process.env.BOXRN_SHOT})}
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
