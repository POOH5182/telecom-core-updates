"""V278/V279: 케이블을 누르면 경로의 함체마다 케이블별 번호 상자(1~4, 7 / 25~28, 9) + 연결 화살표.

전도면: K(12C) A-B, R(36C) B-C, T(12C) B-D. K 1~4 -> R 25~28, K 7 -> R 9, K 5~6 -> T 5~6.
Clicking K on the map runs 전체 경로 by itself: each enclosure shows a number box per cable
and an arrow K box -> R box / T box, the view does not move, Escape clears it."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put


class CableRouteNumberTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        na=b.add_node('MDF',0,0);self.nb=nb=b.add_node('함체 B',400,0);nc=b.add_node('함체 C',800,0);nd=b.add_node('함체 D',400,400)
        self.k=b.add_cable(na,nb,'K','12C','기설');self.r=b.add_cable(nb,nc,'R','36C','기설');self.t=b.add_cable(nb,nd,'T','12C','기설')
        for kn,(cab,on) in {1:(self.r,25),2:(self.r,26),3:(self.r,27),4:(self.r,28),7:(self.r,9),5:(self.t,5),6:(self.t,6)}.items():
            put(b,self.k,kn,f'X{kn}');put(b,cab,on,f'X{kn}');b.connect(nb,(self.k,kn),(cab,on))
        # V284: R goes on to E through U (R 25~28 -> U 1~4); R 9 (from K 7) stops at C, K 8 stops at B
        ne=b.add_node('함체 E',1200,0);self.u=b.add_cable(nc,ne,'U','12C','기설');self.nc=nc
        for i,rn in enumerate((25,26,27,28)):put(b,self.u,i+1,f'X{i+1}');b.connect(nc,(self.r,rn),(self.u,i+1))
        put(b,self.k,8,'X8')
        self.app=FakeApp(self.before,'before',self.folder)

    def tearDown(self):
        self.before.close();self.temp.cleanup()

    def test_route_value_has_number_pairs(self):
        res=self.app.work_view_route({'view':'before','cable':self.k})
        self.assertTrue(res['ok'],res)
        nums=res['value']['nums']
        self.assertEqual(nums.get(str(self.r)),[[1,25],[2,26],[3,27],[4,28],[7,9]],nums)
        self.assertEqual(nums.get(str(self.u)),[[1,1],[2,2],[3,3],[4,4]],nums)
        self.assertEqual(nums.get(str(self.t)),[[5,5],[6,6]],nums)
        self.assertNotIn(str(self.k),nums)
        sp={(x['node'],x['frm'],x['to']):x['pairs'] for x in res['value']['splices']}
        nb=str(self.nb)
        self.assertEqual(sp.get((nb,str(self.k),str(self.t))),[[5,5,0],[6,6,0]],sp)
        self.assertEqual(sp.get((str(self.nc),str(self.r),str(self.u))),[[25,1,0],[26,2,0],[27,3,0],[28,4,0]],sp)
        self.assertEqual(len(sp),3,sp)
        # V284: the pair K7 -> R9 is flagged (R9 stops at C), the rest is not
        self.assertEqual(sp.get((nb,str(self.k),str(self.r))),[[1,25,0],[2,26,0],[3,27,0],[4,28,0],[7,9,1]],sp)
        st={(x['node'],x['cable']):x['nums'] for x in res['value']['stops']}
        self.assertEqual(st,{(nb,str(self.k)):[8],(str(self.nc),str(self.r)):[9]},st)
        self.assertEqual(res['value']['bad'],[7,8])
        page=self.app.work_view_text(live='T')
        for mark in ('function routeBoxes','routeBoxes();','function autoRoute',"class:'route-box'"):
            self.assertIn(mark,page)
        print('PASS route value lists clicked-number -> route-cable-number pairs')

    def test_all_boxes_value(self):
        res=self.app.work_view_route({'view':'before','all':True})
        self.assertTrue(res['ok'],res);v=res['value']
        self.assertTrue(v['all'])
        keys={(x['node'],x['frm'],x['to']) for x in v['splices']}
        nb=str(self.nb);k,r,t,u=str(self.k),str(self.r),str(self.t),str(self.u)
        self.assertIn((nb,k,r) if k<r else (nb,r,k),keys)
        self.assertIn((str(self.nc),r,u) if r<u else (str(self.nc),u,r),keys)
        self.assertEqual(len(keys),3,keys)
        st={(x['node'],x['cable']):x['nums'] for x in v['stops']}
        self.assertEqual(st.get((nb,k)),[8],st);self.assertEqual(st.get((str(self.nc),r)),[9],st)
        # prefs keep a dragged box per drawing and can reset it (settings file in a temp folder)
        fn=code['App'].work_view_prefs;g=fn.__globals__;old=g.get('_CLOUD_ROOT_HOME');g['_CLOUD_ROOT_HOME']=str(self.folder)
        self.addCleanup(lambda:g.__setitem__('_CLOUD_ROOT_HOME',old) if old is not None else g.pop('_CLOUD_ROOT_HOME',None))
        self.app.work_view_prefs=lambda payload=None:fn(self.app,payload)
        self.app.work_view_prefs({'set':{'route_box':{'drawing':'D1','key':'a|b|c','pos':[10,-20]}}})
        got=self.app.work_view_prefs({})['value']['route_boxes']['D1']
        self.assertEqual(got,{'a|b|c':[10.0,-20.0]})
        self.app.work_view_prefs({'set':{'route_box_reset':'D1'}})
        self.assertNotIn('D1',self.app.work_view_prefs({})['value'].get('route_boxes',{}))
        print('PASS all-box value + saved box positions')

    def test_browser_pills(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        page_text=self.app.work_view_text(live='T')
        answers={}
        for v in ('before','during','after'):
            body={'view':v,'cable':self.k};answers[json.dumps(body,sort_keys=True)]=self.app.work_view_route({'view':'before','cable':self.k})
            body={'all':True,'view':v};answers[json.dumps(body,sort_keys=True)]=self.app.work_view_route({'view':'before','all':True})
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page_text,encoding='utf-8')
            (d/'answers.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__K__',json.dumps(self.k)).replace('__R__',json.dumps(self.r)).replace('__T__',json.dumps(self.t)).replace('__U__',json.dumps(self.u)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('ROUTENUM_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['ROUTENUM_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: cable click shows number boxes + arrows at every enclosure')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const answers=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
const sortKeys=o=>JSON.stringify(Object.fromEntries(Object.keys(o).sort().map(k=>[k,o[k]]))).replace(/,/g,', ').replace(/:/g,': ');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});await pg.addInitScript(()=>{try{localStorage.setItem('workSideAuto','0')}catch(e){}});  /* V606: 오른쪽 칸 늘 보이기 (평소 접힘은 check_side_idle) */const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    let res={ok:true};if(name==='route'){const b=JSON.parse(req.postData()||'{}');calls.push(b);res=answers[sortKeys(b)]||{ok:false,error:'no answer'}}
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const K=String(__K__),R=String(__R__),T=String(__T__);
  const pills=()=>pg.evaluate("Object.fromEntries([...document.querySelectorAll('g.route-box')].map(g=>[g.dataset.cable+'|'+g.textContent,1]))");
  const boxes=()=>pg.evaluate("[...document.querySelectorAll('g.route-box')].map(g=>g.dataset.cable+':'+[...g.querySelectorAll('text')].map(t=>t.textContent).join('')).sort()");
  const geo=()=>pg.evaluate("document.getElementById('world').getAttribute('transform')||''");
  /* pure range text */
  const t=await pg.evaluate("JSON.stringify(routeBoxText([[1,25],[2,26],[3,27],[4,28],[7,9]]))");
  check(t==='[["1~4","7"],["25~28","9"]]','box text: '+t);
  const wr=await pg.evaluate("routeWrap(['1~4','7','9','11~20','33','35','40','41~44','50'],12).join('|')");
  check(wr.split('|').every(x=>x.length<=13)&&wr.split('|').length>1,'wrap: '+wr);
  /* V282: every number is written, no 「외」 */
  const cl=await pg.evaluate("routeClip(Array.from({length:40},(_,i)=>String(i*2+1)),22,999)");
  check(!cl.join('').includes('외')&&cl.join(' ').split(',').filter(x=>x.trim()).length===40,'all numbers: '+JSON.stringify(cl));
  /* V611 (user: 접속 보기 안 켰으면 케이블 눌러도 번호 상자 없음 + 케이블마다 「쓰는수/규격C」 막대, 예시 「다」) */
  {await pg.evaluate(()=>{select(null,null);setView('before')});const U=String(__U__);
    await pg.evaluate(k=>{document.querySelector(`g.cable[data-id="${k}"]`).dispatchEvent(new MouseEvent('click',{bubbles:true}))},K);
    await pg.waitForFunction(k=>route&&route.cable===k&&document.querySelectorAll('g.use-pill').length>0,K,{timeout:5000}).catch(()=>{});
    const u=await pg.evaluate(()=>({all:!!(route&&route.all),boxes:document.querySelectorAll('g.route-box').length,
      pills:Object.fromEntries([...document.querySelectorAll('g.use-pill')].map(g=>[g.dataset.cable,g.querySelector('text').textContent])),
      bars:[...document.querySelectorAll('g.use-pill')].map(g=>+g.querySelector('rect.use-fill').getAttribute('width')/+g.querySelector('rect.use-bar').getAttribute('width')),
      plain:[...document.querySelectorAll('g.use-pill')].map(g=>{const L=document.querySelector(`g.lab-c[data-cid="${g.dataset.cable}"]`);return L?L.style.display:'none'})}));
    const want={[K]:'8/12C',[R]:'5/36C',[T]:'2/12C',[U]:'4/12C'};
    check(!u.all&&u.boxes===0,'V611 no number boxes with 접속 보기 off: '+JSON.stringify(u));
    check(JSON.stringify(Object.keys(u.pills).sort().map(k=>[k,u.pills[k]]))===JSON.stringify(Object.keys(want).sort().map(k=>[k,want[k]])),'V611 use pills: '+JSON.stringify(u.pills)+' want '+JSON.stringify(want));
    check(u.bars.every(x=>x>0&&x<=1),'V611 bars: '+JSON.stringify(u.bars));
    check(u.plain.every(x=>x==='none'),'V611 plain spec pill hidden under the use pill: '+JSON.stringify(u.plain));
    /* one core picked -> purple core pills only, no use pills */
    await pg.keyboard.press('Escape');await pg.waitForTimeout(100);
    const gone=await pg.evaluate(()=>{select(null,null);return document.querySelectorAll('g.use-pill').length});
    check(gone===0,'V611 use pills gone after clearing: '+gone);
    /* 접속 보기 on (route.all) keeps the boxes */
    await pg.evaluate(()=>showAllBoxes(true));await pg.waitForFunction("route&&route.all&&document.querySelectorAll('g.route-box').length>0",null,{timeout:5000}).catch(()=>{});
    const allB=await pg.evaluate(()=>({n:document.querySelectorAll('g.route-box').length,use:document.querySelectorAll('g.use-pill').length}));
    check(allB.n>0&&allB.use===0,'V611 접속 보기 on keeps boxes, no use pills: '+JSON.stringify(allB));
    await pg.evaluate(()=>{allWant=false;route=null;select(null,null);draw()});
    console.log('PASS V611 cable click: no boxes, use pills 8/12C 5/36C 2/12C 4/12C');}
  await pg.evaluate(()=>{routeBoxCable=true});  /* older V278~V553 box-layout checks below measure the cable-route boxes */
  for(const v of ['before','during','after']){
    await pg.evaluate(v=>{select(null,null);setView(v)},v);
    if(!(await pg.$(`g.cable[data-id="${K}"]`))){console.log('SKIPVIEW '+v);continue}
    const g0=await geo();
    await pg.evaluate(k=>{document.querySelector(`g.cable[data-id="${k}"]`).dispatchEvent(new MouseEvent('click',{bubbles:true}))},K);
    await pg.waitForFunction("document.querySelectorAll('g.route-box').length>0",null,{timeout:5000}).catch(()=>{});
    const U=String(__U__),bx=await boxes(),want=[K+':1~4, 7',K+':5~6',R+':25~28, 9',T+':5~6',R+':25~28',U+':1~4',K+':끊김 8',R+':끊김 9'].sort();
    check(JSON.stringify(bx)===JSON.stringify(want),v+' boxes: '+JSON.stringify(bx)+' want '+JSON.stringify(want)+' calls '+JSON.stringify(calls)+' err '+errors.join('|'));
    const arrows=await pg.evaluate("document.querySelectorAll('g.route-boxes path[marker-end]').length");
    check(arrows===3,v+' arrows: '+arrows);
    /* V303: wide glow on route cables, nothing faded here (every cable is on K's route) */
    check(await pg.evaluate(r=>!!document.querySelector(`g.cable[data-id="${r}"] path.route-glow`),R),v+' wide glow on route cable');
    /* V285: arrows are straight or right-angled (every segment horizontal or vertical) */
    const bent=await pg.evaluate(()=>[...document.querySelectorAll('g.route-boxes path[marker-end]')].map(p=>p.getAttribute('d')).filter(d=>{const n=d.replace(/[ML]/g,' ').trim().split(/\s+/).map(Number),pts=[];for(let i=0;i<n.length;i+=2)pts.push([n[i],n[i+1]]);return pts.some((q,i)=>i&&Math.abs(q[0]-pts[i-1][0])>.5&&Math.abs(q[1]-pts[i-1][1])>.5)}));
    check(bent.length===0,v+' slanted arrows: '+JSON.stringify(bent));
    /* V299: in the one-cable view the K -> T line at B also bends like the cables (an L) */
    const sh1=await pg.evaluate(()=>[...document.querySelectorAll('g.route-boxes path[marker-end]')].map(p=>{const n=p.getAttribute('d').replace(/[ML]/g,' ').trim().split(/\s+/).map(Number),pts=[];for(let i=0;i<n.length;i+=2)pts.push([n[i],n[i+1]]);return pts}));
    check(sh1.some(pts=>pts.length===3),v+' L line in the one-cable view: '+JSON.stringify(sh1));
    /* V285: core table first in the cable panel, 전체 경로 box below it */
    const order=await pg.evaluate(()=>{const t=document.querySelector('#side .table-wrap'),r=document.getElementById('routeBox');return !!(t&&r&&(t.compareDocumentPosition(r)&Node.DOCUMENT_POSITION_FOLLOWING))});
    check(order,v+' core table above the route box');
    /* V284: the core that does not reach the end is red: 7 on K, 9 on R, and red 끊김 boxes */
    const red=await pg.evaluate(()=>[...document.querySelectorAll('tspan.rt-bad')].map(t=>t.closest('g').dataset.cable+':'+t.textContent.replace(/[, ]/g,'')).sort());
    check(JSON.stringify(red)===JSON.stringify([K+':7',K+':8',R+':9',R+':9'].sort()),v+' red numbers: '+JSON.stringify(red));
    check(await pg.evaluate(()=>document.querySelectorAll('g.route-stop').length)===2,v+' two red stop boxes');
    const overlap=await pg.evaluate("(()=>{const r=[...document.querySelectorAll('g.route-box rect')].map(e=>e.getBoundingClientRect());for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i],b=r[j];if(a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom)return true}return false})()");
    check(!overlap,v+' boxes do not overlap');
    /* V282: box faces its partner cable: K's box for T (goes down) is below K, T's box (partner K on the left) is left of T */
    const pos=await pg.evaluate(()=>[...document.querySelectorAll('g.route-box')].map(g=>{const r=g.querySelector('rect');return {c:g.dataset.cable,t:[...g.querySelectorAll('text')].map(t=>t.textContent).join(''),x:+r.getAttribute('x')+(+r.getAttribute('width'))/2,y:+r.getAttribute('y')+(+r.getAttribute('height'))/2}}));
    const kT=pos.find(p=>p.c===K&&p.t==='5~6'),tB=pos.find(p=>p.c===T),nb=await pg.evaluate(()=>{const c=C[String(__T__)];return N[c.a]})
    check(kT&&kT.y>nb.y,v+' K box for T is below K: '+JSON.stringify(kT)+' node '+JSON.stringify(nb));
    check(tB&&tB.x<nb.x,v+' T box is left of T: '+JSON.stringify(tB));
    check(await geo()===g0,v+' click keeps the view');
    await pg.screenshot({path:path.join(dir,'shot-'+v+'.png')});
    /* V280: a core row click keeps only that core's boxes/arrow; 경로 끄기 of the row brings all back */
    await pg.click('tr[data-row="5"]');
    await pg.waitForFunction("document.querySelectorAll('g.route-box').length===2",null,{timeout:5000}).catch(()=>{});
    const one=await boxes();
    check(JSON.stringify(one)===JSON.stringify([K+':5',T+':5'].sort()),v+' one core boxes: '+JSON.stringify(one));
    const glowR=await pg.evaluate(r=>[...document.querySelectorAll(`g.cable[data-id="${r}"] path`)].some(p=>p.getAttribute('stroke')==='#ff7a00'),R);
    check(!glowR,v+' other route cable not highlighted for one core');
    check(await pg.evaluate(r=>document.querySelector(`g.cable[data-id="${r}"]`).classList.contains('route-off'),R),v+' cable off the one-core route fades');
    await pg.screenshot({path:path.join(dir,'shot-core-'+v+'.png')});
    await pg.evaluate("clearRowTrace();editN=null;draw()");
    check((await boxes()).length===8,v+' all boxes come back');
    await pg.evaluate("document.activeElement&&document.activeElement.blur()");
    await pg.keyboard.press('Escape');
    check(Object.keys(await pills()).length===0,v+' Escape clears pills');
  }
  /* V290: 전체 연결 상자 shows every box; dragging one keeps it there, also when a cable is clicked */
  await pg.evaluate(()=>{select(null,null);setView('before')});
  await pg.evaluate(()=>document.getElementById('allBoxes').click());
  await pg.waitForFunction("document.querySelectorAll('g.route-box').length>=6",null,{timeout:5000}).catch(()=>{});
  const allN=await pg.evaluate("document.querySelectorAll('g.route-box').length");
  // V487 (user: 코어연결도 보기 때 끊김 코어 번호는 안 보여도 됨): the 2 red stop boxes are not drawn in this mode
  check(allN===6&&!(await pg.$('g.route-box.route-stop')),'all boxes: '+allN+' err '+errors.join('|'));
  await pg.evaluate("fit()");
  const sel=`g.route-box[data-key="${(await pg.evaluate(k=>[...document.querySelectorAll('g.route-box')].find(g=>g.dataset.cable===k&&!g.classList.contains('route-stop')&&g.textContent.includes('1~4')).dataset.key,K))}"]`;
  const bb=await pg.$eval(sel+' rect',r=>{const b=r.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2}});
  await pg.mouse.move(bb.x,bb.y);await pg.mouse.down();await pg.mouse.move(bb.x+40,bb.y-60,{steps:5});await pg.mouse.up();
  const saved=await pg.evaluate(()=>JSON.stringify(rbSaved()));
  check(saved.includes(K)&&saved!=='{}','saved position: '+saved);
  check(await pg.evaluate("route&&route.all"),'all mode stays after the drag');
  const nb2=await pg.$eval(sel+' rect',r=>{const b=r.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2}});
  check(Math.abs(nb2.x-bb.x-40)<4&&Math.abs(nb2.y-bb.y+60)<4,'box stays where dropped: '+JSON.stringify([bb,nb2]));
  /* V295: in 전체 연결 상자 the box-to-box line copies the cable shape: K (horizontal) -> T (vertical) at B is an L */
  const shapes=await pg.evaluate(()=>[...document.querySelectorAll('g.route-boxes path[marker-end]')].map(p=>{const n=p.getAttribute('d').replace(/[ML]/g,' ').trim().split(/\s+/).map(Number),pts=[];for(let i=0;i<n.length;i+=2)pts.push([n[i],n[i+1]]);return pts}));
  const isL=pts=>pts.length===3&&((Math.abs(pts[0][1]-pts[1][1])<.6&&Math.abs(pts[1][0]-pts[2][0])<.6)||(Math.abs(pts[0][0]-pts[1][0])<.6&&Math.abs(pts[1][1]-pts[2][1])<.6));
  check(shapes.length===3&&shapes.some(isL),'an L line where the cables bend: '+JSON.stringify(shapes));
  const nbB=await pg.evaluate(()=>N[cables.find(c=>c.id===String(__K__)).b]);
  check(!shapes.some(p=>p.some(q=>Math.abs(q[0]-nbB.x)<.6&&Math.abs(q[1]-nbB.y)<.6)),'lines are not drawn on the cable through the enclosure centre');
  /* V292: a click on a box marks it and its partner box (other cable), the rest fades */
  await pg.mouse.click(nb2.x,nb2.y);
  const pk=await pg.evaluate(()=>[...document.querySelectorAll('g.route-box.route-pick')].map(g=>g.dataset.cable).sort());
  check(pk.includes(K)&&pk.includes(R),'picked box + partner (+ onward boxes, V327): '+JSON.stringify(pk));
  check(await pg.evaluate(()=>[...document.querySelectorAll('g.route-box:not(.route-pick)')].every(g=>(g.getAttribute('style')||'').includes('opacity:.35'))),'other boxes fade');
  /* V344: the picked box opens its cable's core list with the box's cores yellow */
  const bx=await pg.evaluate(()=>({cab:routePick.split('|')[1],sel:sel.kind+':'+sel.id,n:boxNums(routePick).length,hit:document.querySelectorAll('#side tr.boxhit').length,bg:(document.querySelector('#side tr.boxhit td')?getComputedStyle(document.querySelector('#side tr.boxhit td')).backgroundColor:'')}));
  check(bx.sel==='cable:'+bx.cab&&bx.n>0&&bx.hit===bx.n,'box click opens its cable list with box cores marked: '+JSON.stringify(bx));
  check(bx.bg==='rgb(219, 234, 254)','box cores are light blue (V516): '+bx.bg);
  check(await pg.evaluate("!!route&&!!routePick"),'route boxes stay while the cable list is open');
  /* V321: the picked box's cable + partner cable glow with a name tag; lines have arrows at both ends */
  const hi=await pg.evaluate(()=>[...document.querySelectorAll('g.route-pick-cable path.rb-cable-hi:not(.rb-cable-next)')].map(p=>p.dataset.cable).sort());
  check(JSON.stringify(hi)===JSON.stringify([K,R].sort()),'picked cables glow: '+JSON.stringify(hi));
  check(await pg.evaluate("document.querySelectorAll('g.route-pick-cable g.rb-cable-tag').length")===0,'V549: no extra spec tag on picked cables (cable pill shows it once)');
  /* V327: only the two cables of the picked boxes stand out (other route glow gone, others faded), in two colours */
  check(await pg.evaluate("document.querySelectorAll('path.route-glow').length")===0,'route glow off while a box is picked');
  const offs=await pg.evaluate(()=>[...document.querySelectorAll('g.cable[data-id]')].filter(g=>!g.classList.contains('route-off')).map(g=>g.dataset.id).sort());
  const ch=await pg.evaluate(()=>{const r=routeChain();return {first:r.first,cables:r.cables,keys:[...r.keys]}});
  check(JSON.stringify(offs)===JSON.stringify([...ch.first,...ch.cables].map(String).sort()),'only the picked cables + onward path are not faded: '+JSON.stringify(offs)+' '+JSON.stringify(ch));
  check(JSON.stringify(ch.first.map(String).sort())===JSON.stringify([K,R].map(String).sort()),'chain starts with the picked box cable and its partner');
  check(await pg.evaluate(ks=>ks.every(k=>document.querySelector(`g.route-box.route-pick[data-key="${CSS.escape(k)}"]`)||!document.querySelector(`g.route-box[data-key="${CSS.escape(k)}"]`)),ch.keys),'every onward box is marked');
  console.log('chain '+JSON.stringify(ch));
  const cols=await pg.evaluate(()=>[...new Set([...document.querySelectorAll('path.rb-cable-hi')].map(p=>p.getAttribute('stroke')))]);
  check(cols.length===2,'the two cables have different colours: '+JSON.stringify(cols));
  check(await pg.evaluate(()=>[...document.querySelectorAll('g.route-boxes path[marker-end]')].every(p=>p.getAttribute('marker-start'))),'box lines have arrows at both ends');
  await pg.screenshot({path:path.join(dir,'shot-pick.png')});
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("document.querySelectorAll('g.route-box.route-pick').length")===0,'Escape clears the pick');
  check(await pg.evaluate("document.querySelectorAll('g.route-pick-cable path').length")===0,'Escape clears the cable glow');
  check(await pg.evaluate("document.querySelectorAll('#side tr.boxhit').length")===0,'Escape clears the yellow rows');
  check(await pg.evaluate("route&&route.all"),'Escape first only clears the pick');
  /* V294: Ctrl+click two boxes, drag one -> both move and both spots are saved */
  const two=await pg.evaluate(()=>[...document.querySelectorAll('g.route-box')].filter(g=>g.dataset.node===String(N[cables.find(c=>c.id===String(__R__)).b].id)).slice(0,2).map(g=>g.dataset.key));
  check(two.length===2,'two boxes at C: '+JSON.stringify(two));
  const ctr=async k=>pg.$eval(`g.route-box[data-key="${k}"] rect.rb-main`,r=>{const b=r.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2}});
  const c0=await ctr(two[0]),c1=await ctr(two[1]);
  await pg.keyboard.down('Control');await pg.mouse.click(c0.x,c0.y);await pg.mouse.click(c1.x,c1.y);await pg.keyboard.up('Control');
  check(await pg.evaluate("document.querySelectorAll('g.route-box.route-sel').length")===2,'two boxes selected');
  await pg.mouse.move(c0.x,c0.y);await pg.mouse.down();await pg.mouse.move(c0.x+30,c0.y+50,{steps:5});await pg.mouse.up();
  const d0=await ctr(two[0]),d1=await ctr(two[1]);
  check(Math.abs(d0.x-c0.x-30)<4&&Math.abs(d0.y-c0.y-50)<4&&Math.abs(d1.x-c1.x-30)<4&&Math.abs(d1.y-c1.y-50)<4,'both moved: '+JSON.stringify([c0,c1,d0,d1]));
  const sv2=await pg.evaluate(k=>{const s=rbSaved();return k.every(x=>s[x])},two);
  check(sv2,'both spots saved');
  await pg.keyboard.press('Escape');
  check(await pg.evaluate("document.querySelectorAll('g.route-box.route-sel').length")===0,'Escape clears box selection');
  /* V328: in 전체 연결 상자, connections that are not work cores (no 철거·절단 cable, ID not on one) are grey */
  check(await pg.evaluate("document.querySelectorAll('g.route-box.route-gray').length")===0,'no grey boxes while no cable is 철거/절단');
  const gr=await pg.evaluate(k=>{sel={kind:null,id:null};/* V544: a picked cable now paints its cores red in 접속 보기 */const c=C[k],old=c.role;c.role='절단';cores[k].forEach(r=>{r._b=r.b;r.b=''});draw();
    const keys=[...document.querySelectorAll('g.route-box')].map(g=>[g.dataset.key,g.classList.contains('route-gray'),g.querySelector('rect.rb-main').getAttribute('stroke')]);
    const lines=document.querySelectorAll('g.route-boxes path.rt-gray-line').length;
    c.role=old;cores[k].forEach(r=>{r.b=r._b;delete r._b});return {keys,lines}},String(__R__));
  const rid=String(__R__);
  check(gr.keys.some(x=>x[1])&&gr.keys.filter(x=>!x[0].endsWith('|끊김')).every(x=>x[1]===!x[0].split('|').slice(1,3).includes(rid)),'boxes not on the 절단 cable are grey: '+JSON.stringify(gr.keys));
  check(gr.keys.filter(x=>x[1]).every(x=>x[2]==='#94a3b8')&&gr.lines>0,'grey border + grey line');
  await pg.evaluate(k=>{const c=C[k];c.role='절단';draw()},String(__R__));
  await pg.screenshot({path:path.join(dir,'shot-all-gray.png')});
  await pg.evaluate(k=>{C[k].role='기설';draw()},String(__R__));
  await pg.screenshot({path:path.join(dir,'shot-all.png')});
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction("route&&!route.all&&document.querySelectorAll('g.route-box').length>0",null,{timeout:5000}).catch(()=>{});
  const nb3=await pg.$eval(sel+' rect',r=>{const b=r.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2}});
  check(Math.abs(nb3.x-nb2.x)<2&&Math.abs(nb3.y-nb2.y)<2,'cable click uses the saved spot: '+JSON.stringify([nb2,nb3]));
  await pg.evaluate(()=>document.getElementById('allBoxReset').click()).catch(()=>{});await pg.evaluate("prefs.route_boxes={}");
  /* V307: an empty-floor click keeps the boxes of the clicked cable */
  await pg.evaluate(()=>{select(null,null);setView('before')});
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction("route&&!route.all&&document.querySelectorAll('g.route-box').length>0",null,{timeout:5000}).catch(()=>{});
  await pg.evaluate(()=>select(null,null));
  check(await pg.evaluate("document.querySelectorAll('g.route-box').length")>0,'floor click keeps the route boxes');
  await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');await pg.keyboard.press('Escape');
    /* V311: boxes are under the 함체 layer; a core picked from a list (blinkCore) drops the cable route */
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction("route&&document.querySelectorAll('g.route-box').length>0",null,{timeout:5000}).catch(()=>{});
  // V550 (user: 접속보기 상자가 RN 이름 뒤에 가려짐 → 최상단): boxes are the last layer, above 함체 and name cards
  check(await pg.evaluate(()=>{const rb=document.querySelector('g.route-boxes'),w=rb&&rb.parentNode;const last=[...w.children].filter(x=>!x.matches('g.sel-top')).pop();return !!(rb&&w&&last===rb&&[...document.querySelectorAll('g.node, g.lab-n')].every(nn=>rb.compareDocumentPosition(nn)&Node.DOCUMENT_POSITION_PRECEDING))}),'boxes drawn on top of everything');
  // auto-placed boxes keep off the name cards (same size as drawn)
  check(await pg.evaluate(()=>{const bad=[];document.querySelectorAll('g.route-box').forEach(g=>{if(g.querySelector('rect.rb-main')){const r=g.querySelector('rect.rb-main'),x=+r.getAttribute('x'),y=+r.getAttribute('y'),w=+r.getAttribute('width'),h=+r.getAttribute('height');
    nodes.filter(nodeShown).forEach(n=>{const lw=Math.max(60,Math.min(230,(n.name||'').length*13+22));if(x<n.x+lw/2&&n.x-lw/2<x+w&&y<n.y+67&&n.y+41<y+h)bad.push(g.dataset.key+'@'+n.id)})}});return bad.length?bad:true}),'boxes clear of name cards');
  await pg.evaluate(()=>blinkCore('X1','before'));
  check(await pg.evaluate("!route&&document.querySelectorAll('g.route-box').length===0"),'list core click drops the cable route');
  await pg.evaluate("clearRowTrace();draw()");
    /* clicking another cable replaces the route */
  await pg.evaluate(v=>{select(null,null);setView('before')});
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},K);
  await pg.waitForFunction("document.querySelectorAll('g.route-box').length>0",null,{timeout:5000}).catch(()=>{});
  await pg.evaluate(r=>select('cable',r),R);
  check(Object.keys(await pills()).length===0,'selecting another cable drops the old route');
  check(errors.length===0,'page errors: '+errors.join(' | '));
  await browser.close();console.log('ALLOK');
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""

if __name__=='__main__':
    unittest.main(verbosity=2)
