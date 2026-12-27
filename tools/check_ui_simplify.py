"""V501 화면 단순화 (user 2026-12-27: 기능이 많아져 단순화 · 손 덜 가게, 그림 보고 「응 해줘」).

- 위쪽 한 줄: 보기 1·2·3 · 찾기 · 📂 파일 넣기 · ☰ 더보기 · ⏻. 나머지 단추(도면 목록·공유·사용자 관리·새로 고침 /
  절체 목록 복사·코어연결도 보기·도면을 엑셀로 / 연결상자 글자·상자 위치 초기화·전체 보기·단축키 / 연습 도면 3가지 /
  업데이트 확인·바탕화면 아이콘)는 ☰ 더보기 메뉴 안 (id·하는 일 그대로, 지운 것 없음). 메뉴는 바깥 누르기·Esc·항목 누르면 닫힘.
- 「다음 할 일」 한 줄: 단계 5개 + 할 일 하나 (확인 필요부터 「바로 가기」 · 「나중에」 = 다음 것).
- 오른쪽 탭 4개 = 할 일 · 입력 · 코어 찾기 · 더보기, 예전 탭은 그 안의 작은 탭 (sideTab 그대로).
- 함체 창 맨 위 큰 단추 = 코어 접속 · 선번조사 입력 · 복사 ▾, 작업집계·우선순위·여기가 끊기면 = 「더보기」 접기.
- 케이블 창: 빈 코어 숨김 + 「모두 보기」, 작업차수·붙여넣기·도움말 = 「더보기」 접기.
- 도구 상자: 선택·이동 · + 함체 · + 케이블 + 「⋯ 더」, 범례는 「범례 ▾」로 접힘.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp, put

W = code['workflow']


class CmpApp(FakeApp):
    work_view_node_compare = code['App'].work_view_node_compare


class UiSimplifyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.folder = Path(self.temp.name)
        b = code['Store'](self.folder / 'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')"); b.conn.commit()
        self.na = b.add_node('MDF', 0, 0); self.nb = b.add_node('함체 B', 300, 0); self.nc = b.add_node('함체 C', 300, 300)
        self.k = b.add_cable(self.na, self.nb, 'K-01', '24C', '기설'); self.r = b.add_cable(self.nb, self.nc, 'K-02', '12C', '기설')
        for n in (1, 2):
            put(b, self.k, n, f'ID{n}'); put(b, self.r, n, f'ID{n}')
            W.work_view_raw_link(b, self.nb, (self.k, n), (self.r, n))
        put(b, self.k, 3, 'ID1')  # 같은 케이블에 ID1이 두 번 -> 확인 필요 (중복)
        b.conn.commit(); b.close()
        self.app = CmpApp(code['Store'](self.folder / 'before.sqlite3'), 'before', self.folder)

    def tearDown(self):
        self.app.store.close(); self.temp.cleanup()

    def test_source(self):
        html = W.WORK_VIEW_TEMPLATE
        top = html[html.index('<header class="top">'):html.index('</header>')]
        menu = top[top.index('id="moreMenu"'):]
        bar = top[:top.index('id="moreMenu"')]
        for bid in ('tabPick', 'tabShare', 'tabUsers', 'reload', 'copyAll', 'allBoxes', 'xlsxOut', 'boxFs', 'allBoxReset',
                    'fit', 'helpBtn', 'tabTest', 'tabTestBranch', 'tabTestEr', 'tabUpd', 'tabIcon'):
            self.assertIn(f'id="{bid}"', menu, bid + ' moved into the ☰ 더보기 menu')
            self.assertNotIn(f'id="{bid}"', bar, bid + ' not on the top bar')
        for bid in ('views', 'q', 'fileIn', 'moreBtn', 'tabQuit'):
            self.assertIn(f'id="{bid}"', bar, bid + ' stays on the top bar')
        self.assertIn('id="nextBar"', html)
        for mark in ("const SIDE_GROUPS=[['todo','할 일',['acheck','check','fix','work']],['input','입력',['survey','measure','build']],['find','코어 찾기',['trace']],['more','더보기',['auto','cut','tally','impact','detail']]];",
                     'function renderNextBar()', 'function nodeTop(n,sp)', 'function nodeMore(n)', 'function cabRowsShown(c,rows)',
                     "localStorage.getItem('workview.toolsMore')", "localStorage.getItem('workview.legendOpen')", "localStorage.getItem('workview.cabEmpty')"):
            self.assertIn(mark, html)
        print('PASS source: top bar keeps views·search·file·more·quit, other buttons in the menu with the same ids, side groups, next bar')

    def test_browser(self):
        node = shutil.which('node')
        if not node or subprocess.run([node, '-e', "require('playwright')"], capture_output=True, text=True).returncode:
            print('SKIP node/playwright not installed'); return
        page = self.app.work_view_text(live='T')
        ans = self.app.work_view_node_compare(dict(view='before', node=self.nb))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'page.html').write_text(page, encoding='utf-8')
            (d / 'answers.json').write_text(json.dumps(ans, ensure_ascii=False), encoding='utf-8')
            js = d / 'run.js'
            js.write_text(BROWSER_JS.replace('__NB__', json.dumps(self.nb)).replace('__K__', json.dumps(self.k)), encoding='utf-8')
            r = subprocess.run([node, str(js), str(d)], capture_output=True, text=True, timeout=120, encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout: print('SKIP chromium not available'); return
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1500:]); self.assertIn('ALLOK', r.stdout, r.stdout[-1500:])
        print('PASS browser: menu open/close, next bar go/later, 4 side groups, node top buttons + more, cable empty rows, tools/legend fold')


BROWSER_JS = r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
const A=JSON.parse(fs.readFileSync(path.join(dir,'answers.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));pg.on('dialog',d=>d.accept());
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true};
    if(name==='node_compare')res=A;
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(300);
  await pg.evaluate(()=>{localStorage.clear();setView('before')});await pg.waitForTimeout(200);
  // ☰ 더보기 메뉴
  check(!(await pg.isVisible('#moreMenu')),'menu closed at start');
  check(!(await pg.isVisible('#allBoxes'))&&!(await pg.isVisible('#tabUpd')),'menu buttons hidden at start');
  check(await pg.isVisible('#fileIn')&&await pg.isVisible('#q')&&await pg.isVisible('#tabQuit'),'top bar: file, search, quit');
  await pg.click('#moreBtn');check(await pg.isVisible('#moreMenu'),'menu opens');
  for(const id of ['tabPick','tabShare','copyAll','allBoxes','xlsxOut','boxFs','fit','helpBtn','tabTest','tabTestBranch','tabTestEr','tabUpd','tabIcon'])check(await pg.isVisible('#'+id),id+' visible in the open menu');
  await pg.click('#boxFsUp');check(await pg.isVisible('#moreMenu'),'font size buttons keep the menu open');
  await pg.keyboard.press('Escape');check(!(await pg.isVisible('#moreMenu')),'Esc closes the menu');
  await pg.click('#moreBtn');await pg.mouse.click(700,600);check(!(await pg.isVisible('#moreMenu')),'outside click closes');
  await pg.click('#moreBtn');await pg.click('#allBoxes');await pg.waitForTimeout(200);
  check(!(await pg.isVisible('#moreMenu')),'item click closes the menu');check(calls.some(c=>c[0]==='route'),'코어연결도 보기 still works from the menu (asks for the boxes)');
  // 다음 할 일
  const nb=await pg.innerText('#nextBar');
  check(nb.includes('전도면 확인')&&nb.includes('후도면 확인')&&nb.includes('실시간 작업'),'steps: '+nb);
  check(nb.includes('확인 필요')&&nb.includes('ID1'),'first todo = issue ID1: '+nb.replace(/\s+/g,' '));
  check(await pg.$eval('#nextBar [data-nbs="before"]',e=>e.classList.contains('now')),'전도면 step is now');
  await pg.click('#nbGo');await pg.waitForTimeout(200);
  check(await pg.evaluate(K=>sel.kind==='cable'&&sel.id===K,__K__),'바로 가기 opens the cable of the issue');
  await pg.click('#nextBar [data-nbs="after"]');await pg.waitForTimeout(200);
  check(await pg.evaluate(()=>view==='after'),'step button switches the view');
  await pg.evaluate(()=>{select(null,null);setView('before')});await pg.waitForTimeout(100);
  // 오른쪽 탭 4개
  const g=await pg.$$eval('#side .gtabs .gtab',b=>b.map(x=>x.textContent.replace(/\s*\d+$/,'').trim()));
  check(g.join('|')==='할 일|입력|코어 찾기|더보기','4 groups: '+g.join('|'));
  check(await pg.$('#side .subtabs [data-tab="check"]')&&await pg.$('#side .subtabs [data-tab="work"]'),'todo group has 확인 필요 + 작업 목록');
  check(!(await pg.$('#side [data-tab="tally"]')),'tally not in the todo group');
  await pg.click('#side [data-grp="more"]');await pg.waitForTimeout(100);
  check(await pg.isVisible('#side .more-grid'),'more grid');
  const cards=await pg.$$eval('#side .more-card',b=>b.map(x=>x.dataset.tab));
  for(const k of ['auto','cut','tally','detail'])check(cards.includes(k),'more card '+k+': '+cards);
  await pg.click('#side .more-card[data-tab="tally"]');await pg.waitForTimeout(100);
  check(await pg.evaluate(()=>sideTab==='tally')&&await pg.$eval('#side [data-grp="more"]',e=>e.classList.contains('on')),'tally opens inside 더보기');
  await pg.click('#side [data-grp="input"]');await pg.waitForTimeout(100);
  check(await pg.evaluate(()=>sideTab==='survey'),'입력 = 선번조사결과입력');
  check((await pg.innerText('#side .tabs')).includes('선번조사결과입력'),'survey sub tab label');
  await pg.click('#side [data-grp="find"]');await pg.waitForTimeout(100);check(await pg.evaluate(()=>sideTab==='trace'),'코어 찾기 = 코어 추적');
  await pg.click('#side [data-grp="todo"]');await pg.waitForTimeout(100);check(await pg.evaluate(()=>sideTab==='check'),'할 일 = first tab with a count');
  // 도구 상자 · 범례
  check(await pg.isVisible('#tools [data-t="select"]')&&await pg.isVisible('#tools [data-t="hamche"]')&&await pg.isVisible('#tools [data-t="cable"]'),'main tools visible');
  check(!(await pg.isVisible('#tools [data-t="rn"]'))&&!(await pg.isVisible('#allLock'))&&!(await pg.isVisible('#owBtn')),'other tools folded');
  await pg.click('#tbMore');check(await pg.isVisible('#tools [data-t="rn"]')&&await pg.isVisible('#owBtn')&&await pg.isVisible('#cutBtn'),'⋯ 더 shows all');
  check(await pg.evaluate(()=>localStorage.getItem('workview.toolsMore'))==='1','tools choice saved');
  await pg.click('#tbMore');await pg.keyboard.press('Alt+2');await pg.waitForTimeout(100);
  check(await pg.isVisible('#tools [data-t="rn"]'),'the active tool stays visible (Alt+2 = + RN)');await pg.keyboard.press('Escape');
  check(await pg.isVisible('#lgOpen')&&!(await pg.$('#lgColor')),'legend folded');
  await pg.click('#lgOpen');check(await pg.isVisible('#lgColor'),'legend opens');await pg.click('#lgClose');check(await pg.isVisible('#lgOpen'),'legend folds again');
  // 함체 창
  await pg.evaluate(nb=>select('node',nb),__NB__);await pg.waitForSelector('.node-top',{timeout:5000});
  const top=await pg.$$eval('.node-top > .nt-big',b=>b.map(x=>x.id));check(top.join(',')==='spOpen,svOpen,ntCopy','top buttons: '+top);
  check(!(await pg.$('.nc-acts #svOpen'))&&!(await pg.$('.nc-acts #spOpen')),'no duplicate buttons in the box row');
  await pg.click('#spOpen');check(await pg.$('#spBox'),'splice tool opens from the big button');await pg.click('#spOpen');
  check(!(await pg.isVisible('[data-ncopy="system"]')),'copy list folded');await pg.click('#ntCopy summary');check(await pg.isVisible('[data-ncopy="system"]'),'copy ▾ opens');
  await pg.mouse.click(700,600);await pg.waitForTimeout(100);await pg.evaluate(nb=>select('node',nb),__NB__);await pg.waitForTimeout(100);
  check(await pg.$('#nodeMore')&&!(await pg.$eval('#nodeMore',e=>e.open)),'node 더보기 folded');
  check(!(await pg.isVisible('#ntBox')),'작업집계 inside 더보기');
  await pg.click('#nodeMore > summary');check(await pg.isVisible('#ntBox'),'더보기 opens');
  await pg.click('#svOpen');await pg.waitForTimeout(200);check(await pg.evaluate(()=>sideTab==='survey'&&!sel.kind),'선번조사 입력 opens the survey tab');
  // 케이블 창: 빈 코어
  await pg.evaluate(K=>select('cable',K),__K__);await pg.waitForSelector('#side tr[data-row="1"]',{timeout:5000});
  check(!(await pg.$('#side tr[data-row="10"]')),'empty row 10 hidden');
  check((await pg.innerText('#side .empty-tgl')).includes('빈 코어 21개'),'hidden count: '+await pg.innerText('#side .empty-tgl'));
  await pg.click('#cabEmpty');check(await pg.$('#side tr[data-row="10"]'),'모두 보기 shows empty rows');
  check(await pg.evaluate(()=>localStorage.getItem('workview.cabEmpty'))==='1','empty choice saved');
  await pg.click('#cabEmpty');check(!(await pg.$('#side tr[data-row="10"]')),'hidden again');
  check(await pg.$('#cabMore')&&!(await pg.$eval('#cabMore',e=>e.open)),'cable 더보기 folded');
  await pg.click('#side tr[data-row="3"]');await pg.waitForTimeout(100);check(await pg.$('#side tr[data-row="3"].editing'),'core row click still edits');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__ == '__main__':
    unittest.main(verbosity=1)
