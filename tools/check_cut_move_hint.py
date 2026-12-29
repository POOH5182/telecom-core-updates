"""V542: 후도면 「절단 · 옮기기 전」 케이블을 눌렀을 때만 옮기는 방법 한 줄.

User (2026-12-28): 절단 케이블 후도면 「절단 · 옮기기 전」 옆에 설명 - 「Ctrl + 케이블 끝을 끌어 → 새 함체에 놓기」,
케이블 눌렀을 때만. (The gesture: Ctrl + mousedown on the cable grabs the nearer end -> drop on a 함체 = cable_copy_to.)
- not selected: only the badge, no hint
- selected: hint under the badge; selecting something else hides it
- Ctrl+drag from near an end of that cable sends cable_copy_to with that end"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CutMoveHintTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        self.n1=b.add_node('1',0,0);self.n2=b.add_node('2',300,0);self.n3=b.add_node('3',600,0);self.n4=b.add_node('4',600,300)
        self.c12=b.add_cable(self.n1,self.n2,'','36C','기설');self.c23=b.add_cable(self.n2,self.n3,'','72C','절단')
        for c in (self.c12,self.c23):put(b,c,1,'111')
        b.conn.execute("UPDATE cores SET signal='on' WHERE core_id='111'")
        b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.n2,self.c12,1,self.c23,1))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):self.b.close();self.temp.cleanup()

    def test_browser_hint(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(JS.replace('__K__',json.dumps(self.c23)).replace('__O__',json.dumps(self.c12)).replace('__END__',json.dumps(self.n3)).replace('__TO__',json.dumps(self.n4)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS cut move hint only when the cut cable is selected, Ctrl+drag near the end sends cable_copy_to')


JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[];let sent=null;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData();if(b&&b.includes('cable_copy'))sent=JSON.parse(b);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=__K__,O=__O__,END=__END__,TO=__TO__;
  await pg.evaluate(()=>{setView('after');renderAll()});
  const hint=()=>pg.evaluate(()=>[...document.querySelectorAll('g.cut-hint-top text')].filter(t=>t.getBoundingClientRect().width>0).map(t=>t.textContent));
  const badge=await pg.evaluate(()=>[...document.querySelectorAll('svg text')].map(t=>t.textContent).filter(t=>t.includes('옮기기 전')));
  check(badge.length===1,'badge shown: '+badge);
  check((await hint()).length===0,'no hint before selecting');
  await pg.evaluate(k=>select('cable',k),K);
  const h=await hint();check(h.length===1&&h[0]==='케이블 끝 ◎를 끌어 → 새 함체에 놓기','hint on select: '+h);
  if(process.env.SHOT){await pg.evaluate(k=>{const c=C[k];focusOn((N[c.a].x+N[c.b].x)/2,(N[c.a].y+N[c.b].y)/2)},K);await pg.waitForTimeout(200);await pg.screenshot({path:process.env.SHOT})}
  await pg.evaluate(k=>select('cable',k),O);
  check((await hint()).length===0,'hint gone when another cable is selected');
  const scr=async(x,y)=>pg.evaluate(([x,y])=>{const m=world.getScreenCTM();return [m.a*x+m.c*y+m.e,m.b*x+m.d*y+m.f]},[x,y]);
  const [a,b,c,d]=await pg.evaluate(([e,t])=>[N[e].x,N[e].y,N[t].x,N[t].y],[END,TO]);
  const [ax,ay]=await scr(a-60,b),[tx,ty]=await scr(c,d);
  await pg.keyboard.down('Control');await pg.mouse.move(ax,ay);await pg.mouse.down();await pg.mouse.move((ax+tx)/2,(ay+ty)/2,{steps:5});await pg.mouse.move(tx,ty,{steps:5});await pg.mouse.up();await pg.keyboard.up('Control');
  await pg.waitForTimeout(300);
  check(sent&&sent.op==='cable_copy_to'&&sent.cable===K&&sent.end===END&&sent.to===TO,'ctrl drag near end sends cable_copy_to: '+JSON.stringify(sent));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::cut move hint check failed');raise SystemExit(1)
