"""V232: 도면 고르기 (HTML).

The program starts with only the HTML screen. When no drawing is open yet (cloud
login: the 「내 도면」 window used to pop up), or the open drawing cannot be shown
as a 작업도면 (임시도면 stage), the page server answers with this list instead.
The 작업도면 page links here with 「📂 도면 목록」 (/?t=..&pick=1).

Routes used: drawings (list + which one is open), open_drawing {id},
new_drawing {name}, test_drawing, switch {kind:'before'}, show_app, quit.
"""


DRAWING_PICKER_HTML = r'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>도면 고르기 · 통신 코어 도면</title>
<style>
:root{--navy:#0f1b2e;--navy-2:#16243d;--line:#dbe3ee;--ink:#0f172a;--ink-2:#334155;--ink-3:#64748b;--accent:#2563eb;--bg:#f3f6fa;--font:"Malgun Gothic","Apple SD Gothic Neo",system-ui,sans-serif}
*{box-sizing:border-box}html,body{margin:0;min-height:100%}
body{font-family:var(--font);background:var(--bg);color:var(--ink);font-size:13.5px}
button,input{font:inherit;color:inherit}button{cursor:pointer}
.tabs{display:flex;gap:4px;align-items:flex-end;padding:6px 16px 0;background:#0b1424;border-bottom:1px solid #1d2f4f}
.tab{background:transparent;border:1px solid transparent;border-bottom:none;color:#9fb2d3;border-radius:8px 8px 0 0;padding:6px 16px 7px;font-size:12.5px;font-weight:600}
.tab:hover{background:#16243d;color:#fff}.tab.on{background:var(--navy);border-color:#2f4a74;color:#fff;cursor:default}
.tab.quit{margin-left:auto;align-self:center;border:1px solid #5b2a2a;border-radius:6px;padding:4px 12px;margin-bottom:5px;color:#fecaca}
.tab.quit:hover{background:#7f1d1d;color:#fff}
header{background:var(--navy);color:#fff;padding:16px 24px;display:flex;align-items:center;gap:14px}
header b{font-size:18px;display:block}header small{color:#8ea3c4;font-size:11.5px}
main{max-width:920px;margin:22px auto;padding:0 16px}
.note{background:#fff7e6;border:1px solid #f3d19c;color:#7a4b00;border-radius:10px;padding:10px 14px;margin-bottom:14px;display:none;line-height:1.6}
.note button{margin-left:6px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 1px 2px rgba(15,23,42,.05);overflow:hidden}
.card h2{font-size:15px;margin:0;padding:14px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px}
.card h2 small{font-weight:500;color:var(--ink-3);font-size:12px}
.card h2 .r{margin-left:auto;display:flex;gap:6px}
.btn{border:1px solid var(--line);background:#fff;border-radius:7px;padding:7px 12px;font-size:12.5px}
.btn:hover{background:#f1f5fb}.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.primary:hover{background:#1d4ed8}.btn:disabled{opacity:.5;cursor:default}
.search{padding:10px 16px;border-bottom:1px solid var(--line)}
.search input{width:100%;border:1px solid var(--line);border-radius:7px;padding:8px 10px}
ul{list-style:none;margin:0;padding:0;max-height:56vh;overflow:auto}
li{display:grid;grid-template-columns:1fr auto auto;gap:12px;align-items:center;padding:11px 16px;border-bottom:1px solid #eef2f7}
li:hover{background:#f7faff}
li .nm{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
li .meta{color:var(--ink-3);font-size:11.5px;white-space:nowrap}
.badge{display:inline-block;font-size:10.5px;font-weight:700;border-radius:999px;padding:2px 8px;margin-left:6px;vertical-align:1px}
.badge.open{background:#dcfce7;color:#166534}.badge.last{background:#e0ecff;color:#1e40af}.badge.local{background:#fef3c7;color:#92400e}
.empty{padding:28px 16px;color:var(--ink-3);text-align:center}
.new{display:flex;gap:8px;padding:12px 16px;border-top:1px solid var(--line);background:#fafcff}
.new input{flex:1;border:1px solid var(--line);border-radius:7px;padding:8px 10px}
.msg{margin:12px 2px;color:var(--ink-2);min-height:20px}.msg.bad{color:#b91c1c;font-weight:600}
.foot{color:var(--ink-3);font-size:11.5px;margin:14px 2px;line-height:1.6}
</style></head><body>
<nav class="tabs"><button class="tab on">📂 도면 고르기</button><button class="tab" id="tabApp" title="기존 프로그램 화면(전체 기능)을 앞으로 가져옵니다">▭ 기존 프로그램</button><button class="tab quit" id="tabQuit">⏻ 프로그램 종료</button></nav>
<header><svg width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="#9cc0ff" stroke-width="1.8"><circle cx="7" cy="7" r="4"/><circle cx="23" cy="7" r="4"/><circle cx="7" cy="23" r="4"/><circle cx="23" cy="23" r="4"/><path d="M11 7h8M7 11v8M23 11v8M11 23h8"/></svg>
<div><b>도면 고르기</b><small id="sub"></small></div></header>
<main>
<div class="note" id="note"></div>
<section class="card">
<h2>내 도면 <small id="count"></small><span class="r"><button class="btn" id="refresh">새로고침</button><button class="btn" id="test" title="여러 경우가 담긴 연습용 새 도면을 만들어 엽니다">🧪 테스트 도면</button><button class="btn" id="testBranch" title="함체 10개 · 3분기·4분기 · 중간 통과 · 고리 · 끊긴 코어 3개 예시 도면을 새로 만들어 엽니다">🧪 분기 예시 (10함체)</button></span></h2>
<div class="search"><input id="q" placeholder="도면 이름 찾기"></div>
<ul id="list"><li class="empty">목록 불러오는 중…</li></ul>
<div class="new"><input id="newName" maxlength="120" placeholder="새 도면 이름"><button class="btn" id="newBtn">새 도면 만들기</button></div>
</section>
<div class="msg" id="msg"></div>
<div class="foot">도면을 누르면 바로 열리고 작업도면 화면으로 넘어가요. 도면 복사·이름 변경·삭제·파일 가져오기는 아직 「기존 프로그램」 탭에서 해요.</div>
</main>
<script id="meta" type="application/json">__META__</script>
<script>
const M=JSON.parse(document.getElementById('meta').textContent);
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let rows=[],state={},waiting=null,busy=false;
async function api(name,body){
  const opt={method:'POST',headers:{'X-Telecom-Token':M.token,'Content-Type':'application/json'},body:JSON.stringify(body||{})};
  const r=await fetch('/api/'+name,opt);return r.json();
}
function say(t,bad){const m=$('msg');m.textContent=t||'';m.className='msg'+(bad?' bad':'')}
/* V234: while this tab is open the program stays on. */
try{if(window.EventSource)new EventSource('/api/live?t='+encodeURIComponent(M.token))}catch(e){};
function workPage(){location.href='/?t='+encodeURIComponent(M.token)}
$('sub').textContent=(M.email?M.email+' · ':'')+(M.version||'');
if(M.reason){const n=$('note');n.style.display='block';n.innerHTML=esc(M.reason)+(M.gis?'<br><button class="btn primary" id="toBefore">현장반영으로 전환</button>':'');
  if(M.gis){$('toBefore').onclick=async()=>{if(!confirm('지금 도면을 현장반영(작업전)으로 전환할까요?\n임시도면 원본은 그대로 보관돼요.'))return;const r=await api('switch',{kind:'before'});say(r.ok?'전환했어요. 작업도면을 열어요…':(r.error||'전환하지 못했어요'),!r.ok);if(r.ok){if(r.started===false){setTimeout(workPage,300);return}waiting={name:state.current_name,kind:'before'};poll()}}}}
function render(){
  const q=$('q').value.trim().toLowerCase();const list=rows.filter(r=>!q||String(r.name).toLowerCase().includes(q));
  $('count').textContent=rows.length?`${rows.length}개`+(state.loading?' · 서버 목록 확인 중…':''):(state.loading?'서버 목록 확인 중…':'');
  if(!list.length){$('list').innerHTML=`<li class="empty">${rows.length?'찾는 도면이 없어요':(state.loading?'목록 불러오는 중…':'도면이 없어요. 아래에서 새 도면을 만들거나 🧪 테스트 도면을 눌러 보세요.')}</li>`;return}
  $('list').innerHTML=list.map(r=>`<li data-id="${esc(r.id)}"><div class="nm">${esc(r.name)}${r.id===state.current?'<span class="badge open">지금 열림</span>':''}${r.id===state.last&&r.id!==state.current?'<span class="badge last">마지막으로 쓴 도면</span>':''}${r.local?'<span class="badge local">PC 저장 · 동기화 대기</span>':''}</div><div class="meta">${[r.updated?esc(r.updated):'',r.revision!=null&&r.revision!==''?'버전 '+esc(r.revision):''].filter(Boolean).join(' · ')}</div><button class="btn primary" data-open="${esc(r.id)}">${r.id===state.current?'작업도면 보기':'열기'}</button></li>`).join('');
}
async function load(){
  try{const r=await api('drawings',{});if(!r.ok){say(r.error||'목록을 불러오지 못했어요',true);return}
    state=r.value;rows=state.rows||[];if(state.error)say(state.error,true);render();
    if(state.loading&&!waiting)setTimeout(load,1200);
  }catch(e){say('프로그램과 연결이 끊겼어요. 프로그램을 다시 실행하세요.',true)}
}
async function poll(){
  try{const r=await api('drawings',{});if(r.ok){state=r.value;rows=state.rows||rows;render();
      if(waiting&&!state.switching&&!state.busy&&((waiting.id&&state.current===waiting.id)||(waiting.name&&state.current_name===waiting.name)||(waiting.kind&&state.kind===waiting.kind))){
        if(state.can_view){say('열었어요. 작업도면으로 넘어가요…');setTimeout(workPage,300);return}
        say(state.reason||'이 도면은 아직 작업도면으로 볼 수 없어요.',true);waiting=null;busy=false;return}
      if(state.error&&waiting){say(state.error,true)}}
  }catch(e){}
  if(waiting)setTimeout(poll,700);
}
async function openIt(id){
  if(busy)return;if(id===state.current&&state.can_view){workPage();return}
  busy=true;say('도면을 여는 중… (서버에서 받는 데 몇 초 걸릴 수 있어요)');
  try{const r=await api('open_drawing',{id});if(!r.ok){say(r.error||'열지 못했어요',true);busy=false;return}
    waiting={id:r.id||id};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}
}
$('list').onclick=e=>{const b=e.target.closest('[data-open]');const li=e.target.closest('li[data-id]');const id=b?b.dataset.open:(li?li.dataset.id:null);if(id)openIt(id)};
$('q').oninput=render;$('refresh').onclick=async()=>{try{await api('drawings',{refresh:true})}catch(e){}load()};
$('newBtn').onclick=async()=>{const name=$('newName').value.trim();if(!name){say('새 도면 이름을 입력하세요.',true);$('newName').focus();return}
  if(busy)return;busy=true;say('새 도면을 만드는 중…');
  try{const r=await api('new_drawing',{name});if(!r.ok){say(r.error||'만들지 못했어요',true);busy=false;return}waiting={id:r.id,name:r.id?null:name};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}};
$('newName').onkeydown=e=>{if(e.key==='Enter')$('newBtn').click()};
$('test').onclick=async()=>{if(busy)return;if(!confirm('연습용 테스트 도면을 새로 만들어 열까요?\n지금 도면은 저장되고 목록에 그대로 남아요.'))return;busy=true;say('테스트 도면을 만드는 중…');
  try{const r=await api('test_drawing',{});if(!r.ok){say(r.error||'만들지 못했어요',true);busy=false;return}waiting={name:r.name};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}};
$('testBranch').onclick=async()=>{if(busy)return;if(!confirm('함체 10개 분기 예시 도면(3분기·4분기·중간 통과·고리·끊긴 코어 3개)을 새로 만들어 열까요?\n지금 도면은 저장되고 목록에 그대로 남아요.'))return;busy=true;say('분기 예시 도면을 만드는 중…');
  try{const r=await api('test_drawing',{kind:'branch'});if(!r.ok){say(r.error||'만들지 못했어요',true);busy=false;return}
    try{localStorage.setItem('workview.testguide',JSON.stringify({name:r.name,kind:r.kind,cases:r.cases,steps:r.steps}))}catch(e){}
    waiting={name:r.name};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}};
$('tabApp').onclick=async()=>{try{const r=await api('show_app',{});say(r.ok?'기존 프로그램 화면을 열었어요.':(r.error||'열지 못했어요'),!r.ok)}catch(e){say('프로그램과 연결이 끊겼어요',true)}};
$('tabQuit').onclick=async()=>{if(!confirm('프로그램을 종료할까요?\n도면은 저장되고, 기존 프로그램도 함께 닫혀요.'))return;
  try{const r=await api('quit',{});if(!r.ok){say(r.error||'종료하지 못했어요',true);return}}catch(e){say('프로그램과 연결이 끊겼어요',true);return}
  document.body.innerHTML='<div style="display:grid;place-items:center;height:100vh;font-size:15px;color:#334155;text-align:center;line-height:1.7"><div><b style="font-size:18px">프로그램을 종료하고 있어요</b><br>서버 저장이 끝나면 닫혀요. 이 탭은 닫아도 돼요.</div></div>'};
load();
</script></body></html>'''


def drawing_picker_document(meta):
    """meta: {token, version, email, reason, gis}. Text values are escaped by the page."""
    data = html_view_json(dict(meta)).replace('</', '<\\/')
    return DRAWING_PICKER_HTML.replace('__META__', data)
