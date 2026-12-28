"""V398 (user: 글상자(연결상자) 글자 크기 조절하는 거 필요).

- Top bar 「연결상자 글자 가− 100% 가+」: 60~2000 % (V544; steps grow with size, number can be typed), double-click the % -> 100 %.
- Saved in the program settings (prefs box_font, 60~2000) and in the browser; loaded again on start.
- Box text, line spacing and box size follow the size; 엑셀 도형 export gets the same font size (fs).
"""
import io
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp
import json
import check_auto_fix_move as fm


class BoxFontTests(unittest.TestCase):
    def test_page_marks(self):
        with tempfile.TemporaryDirectory() as d:
            b=code['Store'](Path(d)/'b.sqlite3');app=FakeApp(b,'before',Path(d))
            page=app.work_view_text(live='T');b.close()
        for mark in ('id="boxFsDn"','id="boxFsUp"','id="boxFsVal"','function boxFs()','function setBoxFs','savePrefs({box_font:boxFsPct})',
                     'prefs.box_font','fs:+(10*boxFs()).toFixed(1)',"'font-size':+(13*fs).toFixed(1)",'(lines.length*17+9)*fs'):
            self.assertIn(mark,page)
        print('PASS page: box font buttons, saved setting, box size and Excel size follow it')

    def test_prefs_saved(self):
        App=code['App']
        with tempfile.TemporaryDirectory() as d:
            class A:pass
            a=A();old=App.work_view_prefs.__globals__.get('_CLOUD_ROOT_HOME');App.work_view_prefs.__globals__['_CLOUD_ROOT_HOME']=d
            try:
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':150}})['value']['box_font'],150)
                self.assertEqual(App.work_view_prefs(a,{})['value']['box_font'],150,'kept after restart')
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':2000}})['value']['box_font'],2000)
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':9999}})['value']['box_font'],2000)
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':'x'}})['value']['box_font'],2000,'bad value ignored')
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':10}})['value']['box_font'],60)
            finally:App.work_view_prefs.__globals__['_CLOUD_ROOT_HOME']=old
        print('PASS prefs: box_font saved, clamped 60..2000')

    def test_xlsx_font(self):
        base={'nodes':[{'id':'a','name':'A','x':0,'y':0}],'cables':[],'links':[],
              'boxes':[{'key':'k','x':80,'y':-40,'w':60,'h':26,'lines':[[['1~4','#1d4ed8']]],'fs':15}]}
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));x=z.read('xl/drawings/drawing1.xml').decode('utf-8')
        self.assertIn('sz="1500"',x)
        base['boxes'][0]['fs']=200
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));self.assertIn('sz="20000"',z.read('xl/drawings/drawing1.xml').decode('utf-8'),'2000% = 200pt')
        base['boxes'][0]['fs']=15
        base['boxes'][0].pop('fs')
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));self.assertIn('sz="1000"',z.read('xl/drawings/drawing1.xml').decode('utf-8'))
        print('PASS xlsx: box font size follows the page (default 10)')


class BoxFontBrowser(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_browser_font(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            route=self.app.work_view_route({'view':'before','all':True})['value']
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'route.json').write_text(json.dumps(route,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: box text and box grow with A+, shrink with A-, double-click = 100%')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const route=fs.readFileSync(path.join(dir,'route.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];const sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  const routeCalls=[];await pg.route('**/api/**',r=>{const b=r.request().postData()||'';if(b.includes('box_font')||b.includes('box_all'))sent.push(b);if(r.request().url().endsWith('/api/route'))routeCalls.push(b);
    if(r.request().url().endsWith('/api/route'))return r.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+route+'}'});r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='100','starts at 100%');
  // V544 (user: 접속보기를 되돌리기 옆에 · 시안 나): 「접속 보기」 left of 되돌리기, font control only while on
  check(await pg.isVisible('#allBoxes')&&!(await pg.isVisible('#boxFs'))&&!(await pg.isVisible('#moreMenu')),'접속 보기 on the top bar, font control hidden while off');
  check(await pg.evaluate("document.getElementById('allBoxes').textContent")==='접속 보기','button name');check(!(await pg.evaluate("document.body.innerText.includes('코어연결도 보기')")),'old name gone');
  check(await pg.evaluate("(()=>{const a=document.getElementById('allBoxes'),u=document.getElementById('undoPair');return !!(a.compareDocumentPosition(u)&Node.DOCUMENT_POSITION_FOLLOWING)})()"),'접속 보기 comes before 되돌리기');
  await pg.click('#allBoxes');await pg.waitForTimeout(400);
  check(await pg.evaluate("document.getElementById('allBoxes').classList.contains('on')")&&await pg.isVisible('#boxFs'),'on: blue + 가−·가+ beside it');
  const bg=await pg.evaluate("getComputedStyle(document.getElementById('allBoxes')).backgroundColor");check(bg==='rgb(37, 99, 235)','blue while on: '+bg);
  for(const w of [1920,1500,1366]){await pg.setViewportSize({width:w,height:850});await pg.waitForTimeout(150);
    const row=await pg.evaluate(()=>{const ids=['views','allBoxes','undoBtn','redoBtn','q','moreBtn'];const ab=document.getElementById('allBoxes').getBoundingClientRect(),fb=document.getElementById('boxFs').getBoundingClientRect();const rs=ids.map(i=>document.getElementById(i)).filter(e=>e&&e.offsetParent).map(e=>e.getBoundingClientRect());
      const top=document.querySelector('header.top').getBoundingClientRect();const act=document.querySelector('header.top .actions'),tt=document.getElementById('tools');return {tops:rs.map(r=>Math.round(r.top+r.height/2)),right:Math.max(...rs.map(r=>r.right)),w:innerWidth,h:top.height,act:Math.round(act.getBoundingClientRect().width),tools:tt&&Math.round(tt.getBoundingClientRect().right),fsMid:Math.round(fb.top+fb.height/2),abMid:Math.round(ab.top+ab.height/2),abBottom:Math.round(ab.bottom),fsTop:Math.round(fb.top),fsLeft:Math.round(fb.left),fsRight:Math.round(fb.right)}});
    check(Math.max(...row.tops)-Math.min(...row.tops)<=4&&row.right<=row.w+1,'one row at '+w+'px: '+JSON.stringify(row));
    // wide: 가− N% 가+ right beside the button; narrower (<=1640px): it drops just under the button so the top row stays one line
    check(w>1640?Math.abs(row.fsMid-row.abMid)<=3:(row.fsTop>=row.abBottom&&row.fsRight<=row.w),'font control beside/under 접속 보기 at '+w+'px: '+JSON.stringify(row));
    if(process.env.BOXFS_SHOT)await pg.screenshot({path:process.env.BOXFS_SHOT+'-top-'+w+'.png',clip:{x:0,y:0,width:w,height:140}})}
  await pg.setViewportSize({width:1500,height:850});await pg.waitForTimeout(150);
  const make=()=>pg.evaluate(()=>{const t=document.querySelector('g.route-box text'),r=document.querySelector('g.route-box rect.rb-main');
    return t&&r?{fs:+t.getAttribute('font-size'),w:+r.getAttribute('width'),h:+r.getAttribute('height'),n:document.querySelectorAll('g.route-box').length}:null});
  const s1=await make();check(s1&&s1.n>0&&s1.fs===13,'boxes drawn at 13px: '+JSON.stringify(s1));
  for(let i=0;i<5;i++)await pg.evaluate(()=>document.getElementById('boxFsUp').click());await pg.waitForTimeout(150);
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='150','5x 가+ = 150%');
  await pg.waitForTimeout(200);const s2=await make();check(Math.abs(s2.fs-19.5)<.01&&Math.abs(s2.w-s1.w*1.5)<.5&&Math.abs(s2.h-s1.h*1.5)<.5,'150% text+box: '+JSON.stringify(s2));
  check(sent.some(b=>b.includes('"box_font":150')),'saved to program settings: '+sent.join('|'));
  check(await pg.evaluate("localStorage.getItem('workview.boxFont')")==='150','saved in browser');
  // V544: steps grow (10 up to 200, 50 up to 500, 100 up to 1000, 250 above) -> 2000% in about 30 clicks
  const seq=[];for(let i=0;i<40;i++){if(await pg.evaluate("document.getElementById('boxFsUp').disabled"))break;await pg.evaluate(()=>document.getElementById('boxFsUp').click());seq.push(+(await pg.evaluate("document.getElementById('boxFsVal').value")))}
  check(seq[seq.length-1]===2000&&seq.length<=30&&await pg.evaluate("document.getElementById('boxFsUp').disabled"),'max 2000% and A+ off: '+seq.join(','));
  for(const v of [200,250,500,600,1000,1250,1750])check(seq.includes(v),'step passes '+v+': '+seq.join(','));
  await pg.waitForTimeout(200);const sBig=await make();check(Math.abs(sBig.fs-260)<.01&&Math.abs(sBig.w-s1.w*20)<2,'2000% text+box: '+JSON.stringify(sBig)+' base '+JSON.stringify(s1));
  check(sent.some(b=>b.includes('"box_font":2000')),'2000 saved');
  check(await pg.evaluate("boxFsStepDn(2000)")===1750&&await pg.evaluate("boxFsStepDn(1000)")===900&&await pg.evaluate("boxFsStepDn(500)")===450&&await pg.evaluate("boxFsStepDn(200)")===190,'A- steps back the same way');
  // typed number
  const typeIn=async t=>{await pg.evaluate(()=>setMoreMenu(true));await pg.fill('#boxFsVal',t);await pg.press('#boxFsVal','Enter');await pg.waitForTimeout(100);return pg.evaluate("[document.getElementById('boxFsVal').value,boxFsPct]")};
  let tv=await typeIn('730');check(tv[0]==='730'&&tv[1]===730,'typed 730: '+tv);
  tv=await typeIn('5000');check(tv[0]==='2000'&&tv[1]===2000,'typed 5000 -> 2000: '+tv);
  tv=await typeIn('abc');check(tv[1]===2000&&tv[0]==='2000','bad text ignored: '+tv);
  await pg.evaluate(()=>setMoreMenu(false));
  await pg.evaluate(()=>document.getElementById('boxFsVal').dispatchEvent(new MouseEvent('dblclick',{bubbles:true})));await pg.waitForTimeout(100);
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='100','double-click = 100%');
  for(let i=0;i<10;i++)await pg.evaluate(()=>document.getElementById('boxFsDn').click());
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='60','min 60%');
  await pg.waitForTimeout(200);const s3=await make();check(Math.abs(s3.fs-7.8)<.01,'60% text: '+JSON.stringify(s3));
  // a reload with prefs box_font restores it
  await pg.evaluate(()=>{prefs.box_font=120;boxFsPct=boxFsClamp(prefs.box_font);renderBoxFs()});
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='120','prefs value shown');
  // V547 (user: 케이블·함체 누르면 그 코어만 빨간 숫자, 나머지 흐리게 — 시안 나)
  await pg.evaluate(()=>setBoxFs(100,true));await pg.waitForTimeout(100);
  const hot=()=>pg.evaluate(()=>({hot:[...document.querySelectorAll('g.route-box.rb-hot')].map(g=>g.dataset.key),cold:[...document.querySelectorAll('g.route-box.rb-cold')].map(g=>g.dataset.key),
    n:document.querySelectorAll('g.route-box').length,red:document.querySelectorAll('tspan.rt-hot').length,pale:document.querySelectorAll('tspan.rt-cold').length,all:!!(route&&route.all),
    op:[...document.querySelectorAll('g.route-box.rb-cold')].map(g=>g.style.opacity),stroke:[...document.querySelectorAll('g.route-box.rb-hot rect.rb-main')].map(r=>r.getAttribute('stroke'))}));
  const h0=await hot();check(h0.n>=4&&!h0.hot.length&&!h0.cold.length&&!h0.red,'nothing picked: all blue: '+JSON.stringify(h0));
  const kb1=await pg.evaluate(()=>cables.find(c=>c.cable_id==='KB1').id),xb=await pg.evaluate(()=>cables.find(c=>c.cable_id==='XB').id);
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},kb1);await pg.waitForTimeout(300);
  const h1=await hot();if(process.env.BOXFS_SHOT)await pg.screenshot({path:process.env.BOXFS_SHOT+'-hot.png'});check(h1.all&&h1.n===h0.n,'접속 보기 stays (all boxes) after a cable click: '+JSON.stringify(h1));
  check(h1.hot.length>0&&h1.cold.length>0,'some boxes red, the rest faded: '+JSON.stringify(h1));
  check(h1.hot.some(k=>k.includes(kb1))&&h1.cold.every(k=>!k.includes(kb1)),'clicked cable boxes are red: '+JSON.stringify(h1));
  check(h1.red>0&&h1.op.every(o=>o==='0.3')&&h1.stroke.every(c=>c==='#dc2626'),'red numbers, red rim, other boxes faded: '+JSON.stringify(h1));
  // V555 (user: 함체 같은 걸 클릭하면 그 정보는 접속보기 상자보다 위로)
  const lay=async()=>pg.evaluate(()=>{const rb=document.querySelector('g.route-boxes'),top=document.querySelector('g.sel-top');
    return {top:!!top&&rb.compareDocumentPosition(top)&Node.DOCUMENT_POSITION_FOLLOWING?1:0,lab:top?top.querySelectorAll('g.lab-c,g.lab-node').length:0,
      hotLast:(()=>{const gs=[...rb.querySelectorAll('g.route-box')];const i=gs.findIndex(g=>g.classList.contains('rb-hot'));return i<0||gs.slice(i).every(g=>g.classList.contains('rb-hot'))})()}});
  // V556 (user: 케이블 누르면 함체처럼 코어 경로가 쭉 나와야): clicked cable's cores' cables glow and flow, others fade
  const gl=await pg.evaluate(()=>({glow:[...document.querySelectorAll('g.cable[data-id]')].filter(g=>g.querySelector('path.route-glow')).map(g=>(C[g.dataset.id]||{}).cable_id).sort(),
    off:[...document.querySelectorAll('g.cable.route-off[data-id]')].map(g=>(C[g.dataset.id]||{}).cable_id).sort()}));
  check(JSON.stringify(gl.glow)===JSON.stringify(['KB1','KB2','XB'])&&gl.off.includes('KS1')&&!gl.off.includes('KB1'),'cable click in 접속 보기 shows its cores path: '+JSON.stringify(gl));
  const l1=await lay();check(l1.top===1&&l1.lab===1&&l1.hotLast,'clicked cable label + red boxes above the other boxes: '+JSON.stringify(l1));

  const nm=await pg.evaluate(()=>nodes.find(n=>n.name==='M').id);
  await pg.evaluate(k=>select('node',k),nm);await pg.waitForTimeout(200);const h2=await hot();
  check(h2.all&&h2.hot.length>0&&h2.hot.some(k=>k.startsWith(nm+'|')),'함체 click: its cores red: '+JSON.stringify(h2));
  const l2=await lay();check(l2.top===1&&l2.lab===1,'clicked 함체 symbol above the boxes: '+JSON.stringify(l2));
  await pg.evaluate(()=>select(null,null));await pg.waitForTimeout(200);const h3=await hot();
  check(!(await pg.evaluate("!!document.querySelector('g.sel-top')")),'empty click: order back');
  check(h3.all&&!h3.hot.length&&!h3.cold.length&&!h3.red,'empty click: all blue again: '+JSON.stringify(h3));
  // broken numbers get ✕ while something is picked
  await pg.evaluate(k=>{route.splices.forEach(sp=>{if(sp.frm===k||sp.to===k)sp.pairs.forEach(p=>p[2]=1)});route._hot=null;route._hotKey=null;select('cable',k)},kb1);await pg.waitForTimeout(200);
  check(await pg.evaluate(()=>[...document.querySelectorAll('g.route-box.rb-hot text')].some(t=>t.textContent.includes('✕'))),'broken numbers get the x mark');
  await pg.evaluate(()=>select(null,null));await pg.waitForTimeout(100);
  check(!(await pg.evaluate(()=>[...document.querySelectorAll('g.route-box text')].some(t=>t.textContent.includes('✕')))),'no x mark when nothing is picked');
  // V563 (user: 케이블 클릭 후 코어 하나 클릭하면 그 코어만 빨간색): a traced core wins over the cable, per number
  const tc=await pg.evaluate(()=>{const ks1=cables.find(c=>c.cable_id==='KS1').id;select('cable',ks1);traceSet=new Set([ks1]);traceResult={nums:{[ks1]:[2]}};draw();
    const red=[...document.querySelectorAll('tspan.rt-hot')].map(t=>t.textContent.replace(/[, ]/g,'')),pale=[...document.querySelectorAll('tspan.rt-cold')].map(t=>t.textContent.replace(/[, ]/g,''));
    const r={all:!!(route&&route.all),red,pale,hot:document.querySelectorAll('g.route-box.rb-hot').length,cold:document.querySelectorAll('g.route-box.rb-cold').length,dimL:[...document.querySelectorAll('g.route-boxes path.rt-dim-line')].map(p=>p.getAttribute('opacity')),lines:document.querySelectorAll('g.route-boxes path[marker-end]').length};traceSet=new Set();traceResult=null;select(null,null);return r});
  check(tc.all&&tc.hot>0&&tc.red.length&&tc.red.every(t=>t==='2')&&tc.pale.includes('1'),'core picked in the table: only its number red, 1 pale: '+JSON.stringify(tc));
  /* V581 (user: 글상자는 회색인데 연결선은 파란색 그대로): lines between faded boxes fade too (arrowheads included = element opacity) */
  check(tc.cold>0&&tc.dimL.length===tc.cold/2&&tc.dimL.every(o=>+o<=.3)&&tc.lines>tc.dimL.length,'faded boxes -> their lines fade, lit ones stay: '+JSON.stringify(tc));
  // V551 (user: 2·3번 사이 상자 눌렀는데 왼쪽 연결은 왜 안 나와?): a picked box follows its cores both ways
  const kb2=await pg.evaluate(()=>cables.find(c=>c.cable_id==='KB2').id),nb=await pg.evaluate(()=>nodes.find(n=>n.name==='B').id);
  const ch=await pg.evaluate(([nb,xb,kb2])=>{route._hot=null;route._hotKey=null;routePick=rbKey(nb,xb,kb2);route._pickK=null;draw();const r=routeChain();
    return {first:r.first,cables:r.cables,keys:[...r.keys],picked:[...document.querySelectorAll('g.route-box.route-pick')].map(g=>g.dataset.key),
      tag:(document.querySelector('text.rb-tag')||{}).textContent||''}},[nb,xb,kb2]);
  /* V578 (user 2026-12-28, 시안 「다」): pressed box + partner = own cable spec colour border, spec chip on top, dashed guide to a dot
     on that cable; the pair's cables glow stronger than the onward path; numbers keep their colours (no extra pill at the cable) */
  const pr=await pg.evaluate(()=>{const pk=[...document.querySelectorAll('g.route-box.route-pick')].filter(g=>g.querySelector('g.rb-chip'));
    return {n:pk.length,ok:pk.map(g=>{const c=C[g.dataset.cable],col=specColor(c),r=g.querySelector('rect.rb-main'),ch=g.querySelector('g.rb-chip');
      const gl=document.querySelector(`line.rb-guide[data-key="${CSS.escape(g.dataset.key)}"]`),dot=document.querySelector(`circle.rb-guide-dot[data-key="${CSS.escape(g.dataset.key)}"]`);
      return r.getAttribute('stroke')===col&&ch.querySelector('rect').getAttribute('fill')===col&&ch.querySelector('text').textContent===String(c.spec||c.size)
        &&!!gl&&gl.getAttribute('stroke')===col&&!!gl.getAttribute('stroke-dasharray')&&!!dot&&dot.getAttribute('stroke')===col}),
      pairOp:Math.min(...[...document.querySelectorAll('path.rb-cable-pair')].map(p=>+p.getAttribute('stroke-opacity'))),
      nextOp:Math.max(0,...[...document.querySelectorAll('path.rb-cable-next')].map(p=>+p.getAttribute('stroke-opacity'))),
      extra:document.querySelectorAll('g.route-pick-cable g.rb-cable-tag').length,
      offLines:[...document.querySelectorAll('g.route-boxes path[marker-end]')].filter(p=>p.getAttribute('stroke')!==HL_C.soft).map(p=>p.getAttribute('opacity'))}});
  check(pr.n===2&&pr.ok.every(Boolean)&&pr.pairOp>pr.nextOp&&pr.extra===0&&pr.offLines.every(o=>+o>0&&+o<=.3),'box pair = own cable colour border/chip/dashed guide, pair cables stand out: '+JSON.stringify(pr));
  if(process.env.BOXPAIR_SHOT){await pg.evaluate(()=>{const n=nodes.find(x=>x.name==='B');vb.w=360;vb.h=200;vb.x=n.x-200;vb.y=n.y-110;applyView();draw();fixLabels()});await pg.waitForTimeout(300);await pg.screenshot({path:process.env.BOXPAIR_SHOT,clip:{x:340,y:100,width:720,height:500}});await pg.evaluate(()=>{fit();draw()})}
  check(await pg.evaluate(()=>{const pk=document.querySelector('g.route-pick-cable'),nn=document.querySelector('g.lab-node'),lb=document.querySelector('g.lab-c');
    return !!pk&&!pk.closest('g.route-boxes')&&!!(pk.compareDocumentPosition(nn)&Node.DOCUMENT_POSITION_FOLLOWING)&&!!(pk.compareDocumentPosition(lb)&Node.DOCUMENT_POSITION_FOLLOWING)}),'picked path lies under 함체 and spec pills (not on top)');
  check(ch.cables.includes(kb1)&&ch.keys.some(k=>k.split('|')[1]===kb1)&&ch.picked.some(k=>k.split('|')[1]===kb1),'box at B on XB->KB2 also follows back over XB to KB1: '+JSON.stringify(ch));
  check(!ch.keys.some(k=>{const c=k.split('|')[1];return c!==kb1&&c!==xb&&c!==kb2}),'only the box\'s own cores (other chain stays dim): '+JSON.stringify(ch.keys));
  const tg=await pg.evaluate(()=>{const svg=document.getElementById('map');const vb=svg.viewBox.baseVal;vb.width*=3;vb.height*=3;fixLabels();const t=document.querySelector('text.rb-tag');return t?+t.getAttribute('font-size'):0});
  check(tg>=30,'caption grows when zoomed out: '+tg);
  await pg.evaluate(()=>{routePick=null;fit();draw()});
  // V553 (user: IN 상자 눌렀는데 1, 5, 7 다 빨강 — 1만): a picked box paints only its own cores, per number, both ways
  const pn=await pg.evaluate(()=>{const keep=[route.splices,route._adj,route._hot,route._hotKey,routePick];
    route.splices=[{node:'n0',frm:'P',to:'A',pairs:[[1,1]]},{node:'n1',frm:'A',to:'B',pairs:[[1,1],[5,5],[7,7]]},{node:'n2',frm:'B',to:'C',pairs:[[1,3],[5,5],[7,7]]}];
    route._adj=null;route._hot=null;route._hotKey=null;routePick='n0|P|A';const h=[...allHot()].sort();
    [route.splices,route._adj,route._hot,route._hotKey,routePick]=keep;route._adj=null;route._hot=null;route._hotKey=null;return h});
  check(JSON.stringify(pn)===JSON.stringify(['A#1','B#1','C#3','P#1']),'picked box: only its core, per number along the way: '+JSON.stringify(pn));
  // V553 (user: 글상자 줄바꿈 기준은 12C씩 — 1~12 / 13~24)
  const ul=await pg.evaluate(()=>{const pairs=[];for(let i=1;i<=30;i++)pairs.push([i,i]);pairs.push([40,40]);const [ta]=routeBoxText(pairs),un=routeBoxUnits(pairs).map(x=>x[0]);
    const r1=routeUnitLines(ta,un,22).map(r=>r.map(k=>ta[k]).join(', '));
    const p2=[[10,1],[11,2],[12,3],[13,4],[14,5]],[a2,b2]=routeBoxText(p2),u2=routeBoxUnits(p2);
    return {r1,a2:routeUnitLines(a2,u2.map(x=>x[0]),22).map(r=>r.map(k=>a2[k]).join(', ')),b2:routeUnitLines(b2,u2.map(x=>x[1]),22).map(r=>r.map(k=>b2[k]).join(', '))}});
  check(JSON.stringify(ul.r1)===JSON.stringify(['1~12','13~24','25~30','40']),'one line per 12-core unit: '+JSON.stringify(ul));
  check(JSON.stringify(ul.a2)===JSON.stringify(['10~12','13~14'])&&JSON.stringify(ul.b2)===JSON.stringify(['1~3, 4~5']),'each box breaks by its own units, order still matches: '+JSON.stringify(ul));
  // V556 (user: 접속보기 상태에서 새 접속을 했는데 바로 안 나옴): a new scene (edit/undo/auto join) re-asks for the boxes, selection stays
  const before=routeCalls.length;await pg.evaluate(k=>{select('cable',k);applyScene({});},kb1);await pg.waitForTimeout(300);
  check(routeCalls.length===before+1&&await pg.evaluate("route&&route.all&&sel.kind==='cable'"),'boxes asked again after an edit, still on, cable still picked: '+(routeCalls.length-before));
  await pg.evaluate(()=>select(null,null));
  await pg.click('#allBoxes');await pg.waitForTimeout(200);
  check(!(await pg.evaluate("document.getElementById('allBoxes').classList.contains('on')"))&&!(await pg.isVisible('#boxFs')),'click again: off, font control hidden');
  check(sent.some(b=>b.includes('"box_all":0')),'off is saved: '+sent.join('|'));
  check(!errors.length,'page errors: '+errors.join(' | '));
  if(process.env.BOXFS_SHOT){await pg.evaluate(()=>setBoxFs(100,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.BOXFS_SHOT+'-100.png'});
    await pg.evaluate(()=>setBoxFs(170,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.BOXFS_SHOT+'-170.png'})}
  // V547 (user: 접속 보기 기본으로 켜진 채 시작 + 켜짐/꺼짐 항상 저장): prefs with nothing saved -> on; saved 0 -> off
  for(const [saved,want] of [['{}',true],['{"box_all":1}',true],['{"box_all":0}',false]]){
    const p2=await browser.newPage({viewport:{width:1500,height:850}});const calls=[];
    await p2.route('**/api/**',r=>{const u=r.request().url();calls.push(u.split('/api/')[1]);
      if(u.endsWith('/api/route'))return r.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+route+'}'});
      if(u.endsWith('/api/prefs')&&!(r.request().postData()||'').includes('"set"'))return r.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+saved+'}'});
      r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'})});
    await p2.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
    await p2.goto('http://local.test/');await p2.waitForTimeout(600);
    const st=await p2.evaluate(()=>({all:!!(route&&route.all),on:document.getElementById('allBoxes').classList.contains('on'),boxes:document.querySelectorAll('g.route-box').length,fs:getComputedStyle(document.getElementById('boxFs')).display!=='none'}));
    check(st.all===want&&st.on===want&&st.fs===want&&(want?st.boxes>0:st.boxes===0),'start with saved '+saved+': '+JSON.stringify(st));
    await p2.close()}
  /* V563 (user 2026-12-28: 접속 보기 글자 % 정해 놓고 껐다 켰는데 저장 안 됨): a stateful program-settings mock, a fresh
     browser (new address = empty localStorage) each start. Typed % (Enter) and +/- both come back after restart, and
     turning 접속 보기 off/on keeps it. */
  const store={};
  const start=async()=>{const ctx=await browser.newContext({viewport:{width:1500,height:850}});const p=await ctx.newPage();
    p.on('pageerror',e=>errors.push(String(e)));
    await p.route('**/api/**',r=>{const u=r.request().url();
      if(u.endsWith('/api/route'))return r.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+route+'}'});
      if(u.endsWith('/api/prefs')){let b={};try{b=JSON.parse(r.request().postData()||'{}')}catch(e){}if(b&&b.set)Object.assign(store,b.set);
        return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:Object.assign({},store)})})}
      r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'})});
    await p.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
    await p.goto('http://local.test/');await p.waitForTimeout(700);return [ctx,p]};
  let [c1,q1]=await start();
  check(await q1.isVisible('#boxFsVal'),'font box visible on start (접속 보기 on)');
  await q1.fill('#boxFsVal','350');await q1.press('#boxFsVal','Enter');await q1.waitForTimeout(300);
  check(store.box_font===350,'typed 350 saved: '+JSON.stringify(store));
  await q1.click('#allBoxes');await q1.waitForTimeout(150);await q1.click('#allBoxes');await q1.waitForTimeout(300);
  check(await q1.evaluate("document.getElementById('boxFsVal').value")==='350'&&await q1.evaluate('boxFsPct')===350,'접속 보기 off/on keeps 350');
  /* typed without Enter, then a click on the drawing (or the program closed): saved too */
  await q1.click('#boxFsVal');await q1.keyboard.type('420');await q1.mouse.click(700,500);await q1.waitForTimeout(900);
  const t1=store.box_font;await q1.click('#boxFsVal');await q1.keyboard.type('350');await q1.waitForTimeout(900);
  check(t1===420&&store.box_font===350,'typed % saved without Enter (map click / just typing): '+t1+' '+JSON.stringify(store));
  await c1.close();
  let [c2,q2]=await start();
  const k2=await q2.evaluate(()=>({v:document.getElementById('boxFsVal').value,p:boxFsPct,fs:boxFs()}));
  check(k2.v==='350'&&k2.p===350&&Math.abs(k2.fs-3.5)<1e-9,'restart: 350 comes back: '+JSON.stringify(k2)+' '+JSON.stringify(store));
  await q2.click('#boxFsUp');await q2.waitForTimeout(200);const up=await q2.evaluate('boxFsPct');await c2.close();
  let [c3,q3]=await start();
  check(await q3.evaluate('boxFsPct')===up&&store.box_font===up,'restart after +: '+up+' kept: '+JSON.stringify(store));
  await c3.close();
  check(!errors.length,'page errors (restart): '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
