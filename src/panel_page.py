# -*- coding: utf-8 -*-
"""설정 패널 화면 (HTML 한 장). 인터넷 없이 동작하도록 글꼴·아이콘은 모두 이 안에 있음."""

PAGE = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Race Engineer KR · 설정</title>
<link rel="icon" type="image/png" href="/icon.png">
<link rel="shortcut icon" href="/favicon.ico">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="theme-color" content="#0b0d10">
<style>
:root{
  --bg:#0b0d10; --side:#0f1216; --card:#151a20; --card2:#1a2028; --line:#242b35; --line2:#2e3743;
  --text:#e9edf2; --muted:#8a94a3; --dim:#5d6672; --accent:#ff7500; --accent2:#ffa24d;
  --good:#2fd07a; --warn:#ffc233; --bad:#ff5a52; --blue:#4aa3ff; --r:14px;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--text);
  font-family:"Pretendard","Segoe UI Variable Text","Segoe UI","Malgun Gothic",sans-serif;font-size:14px;-webkit-font-smoothing:antialiased}
body{display:flex;overflow:hidden;
  background:radial-gradient(1200px 600px at 85% -10%,rgba(255,117,0,.09),transparent 60%),
             radial-gradient(900px 500px at -10% 110%,rgba(74,163,255,.05),transparent 60%),var(--bg)}
button,input,select,textarea{font:inherit;color:inherit}
::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-thumb{background:#262d37;border-radius:10px;border:3px solid var(--bg)}
a{color:var(--accent2)}

.side{width:236px;flex:none;background:linear-gradient(180deg,#10141a,#0c0f13);border-right:1px solid var(--line);
  display:flex;flex-direction:column;padding:20px 12px;overflow:auto}
.brand{display:flex;gap:11px;align-items:center;padding:0 8px 18px}
.logo{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,#ff8a1f,#e55a00);display:grid;place-items:center;
  box-shadow:0 6px 22px rgba(255,117,0,.35);flex:none}
.brand b{display:block;font-size:15px}.brand small{color:var(--muted);font-size:11.5px}
.grp{font-size:11px;letter-spacing:1.4px;color:var(--dim);font-weight:700;padding:14px 12px 6px}
.nav{display:flex;flex-direction:column;gap:2px}
.nav button{all:unset;cursor:pointer;display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:10px;color:var(--muted);
  font-weight:600;transition:.15s;font-size:13.5px}
.nav button:hover{background:#151a21;color:var(--text)}
.nav button.on{background:linear-gradient(90deg,rgba(255,117,0,.18),rgba(255,117,0,.04));color:#fff;box-shadow:inset 3px 0 0 var(--accent)}
.nav .d{width:8px;height:8px;border-radius:50%;background:#3a424d;flex:none}
.nav .d.on{background:var(--good);box-shadow:0 0 8px rgba(47,208,122,.7)}
.nav .d.move{background:var(--accent);box-shadow:0 0 8px rgba(255,117,0,.8)}
.nav svg{width:17px;height:17px;flex:none;opacity:.85}
.nav .place{color:var(--accent2)}
.side .foot{margin-top:auto;padding:14px 10px 0;color:var(--dim);font-size:11.5px;line-height:1.6}

main{flex:1;overflow:auto;padding:24px 34px 60px}
.wrap{max-width:1000px}
.top{display:flex;align-items:center;gap:14px;margin-bottom:18px}
.top h1{font-size:23px;margin:0;font-weight:750}
.top .sub{color:var(--muted);margin-top:3px;font-size:13px}
.chip{margin-left:auto;display:flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);padding:8px 13px;border-radius:999px;
  font-size:12.5px;color:var(--muted);white-space:nowrap}
.dot{width:8px;height:8px;border-radius:50%;background:var(--dim)}.dot.ok{background:var(--good);box-shadow:0 0 10px var(--good)}.dot.wait{background:var(--warn)}

.card{background:linear-gradient(180deg,var(--card2),var(--card));border:1px solid var(--line);border-radius:var(--r);padding:16px 18px;margin-bottom:16px}
.vis{display:flex;align-items:center;gap:16px}
.vis .t{flex:1}.vis b{font-size:15px}.vis span{display:block;color:var(--muted);font-size:12.5px;margin-top:3px}
.seg{display:inline-flex;background:#0f1318;border:1px solid var(--line);border-radius:11px;padding:3px;gap:2px}
.seg button{all:unset;cursor:pointer;padding:8px 16px;border-radius:8px;color:var(--muted);font-weight:650;font-size:13px;transition:.15s}
.seg button:hover{color:var(--text)}
.seg button.cur.v-off{background:#2a313b;color:#dfe5ec}
.seg button.cur.v-on{background:rgba(47,208,122,.2);color:var(--good)}
.seg button.cur.v-move{background:rgba(255,117,0,.22);color:var(--accent2)}
.seg button.cur.v-plain{background:rgba(255,117,0,.2);color:#fff}
.note{margin-top:10px;font-size:12.5px;color:var(--warn)}

.tabs{display:flex;gap:2px;border-bottom:1px solid var(--line);margin:6px 0 14px}
.tabs button{all:unset;cursor:pointer;padding:10px 16px;color:var(--muted);font-weight:600;border-bottom:2px solid transparent;margin-bottom:-1px}
.tabs button:hover{color:var(--text)}
.tabs button.on{color:#fff;border-color:var(--accent)}
.panel{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:4px 18px;margin-bottom:16px}
.panel h3{margin:14px 0 4px;font-size:14px}
.panel .hint{color:var(--muted);font-size:12.5px;margin:0 0 6px;line-height:1.55}
.item{display:flex;align-items:center;gap:16px;padding:13px 0;border-bottom:1px solid var(--line)}
.item:last-child{border-bottom:0}
.item .t{flex:1;min-width:0}.item .t b{display:block;font-size:14px;font-weight:650}
.item .t span{display:block;color:var(--muted);font-size:12.5px;margin-top:3px;line-height:1.5}
.item .c{display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.sw{position:relative;width:44px;height:25px;flex:none;cursor:pointer;display:inline-block}
.sw input{display:none}.sw i{position:absolute;inset:0;border-radius:99px;background:#2a323d;transition:.18s}
.sw i:after{content:"";position:absolute;left:3px;top:3px;width:19px;height:19px;border-radius:50%;background:#cfd6df;transition:.18s;box-shadow:0 2px 6px rgba(0,0,0,.35)}
.sw input:checked+i{background:var(--accent)}.sw input:checked+i:after{transform:translateX(19px);background:#fff}
select,.in{background:#10151b;color:var(--text);border:1px solid var(--line2);border-radius:9px;padding:8px 10px;min-width:0}
select{max-width:420px}.in:focus,select:focus,textarea:focus{outline:none;border-color:var(--accent)}
.in.key{width:360px;font-family:Consolas,monospace}.in.num{width:90px;text-align:center}
textarea{background:#10151b;border:1px solid var(--line2);border-radius:10px;padding:10px;width:100%;min-height:150px;resize:vertical}
.step{display:inline-flex;align-items:center;border:1px solid var(--line2);border-radius:9px;overflow:hidden;background:#10151b}
.step button{all:unset;cursor:pointer;width:32px;text-align:center;padding:7px 0;color:var(--muted);font-weight:700}
.step button:hover{background:#1b222b;color:#fff}.step span{min-width:46px;text-align:center;font-weight:700}
input[type=range]{-webkit-appearance:none;width:220px;height:6px;border-radius:9px;background:#28303b;outline:none}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:#fff;border:4px solid var(--accent);cursor:pointer}
input[type=color]{width:44px;height:30px;border:1px solid var(--line2);border-radius:8px;background:#10151b;padding:2px;cursor:pointer}
.val{min-width:52px;text-align:right;color:var(--accent2);font-weight:700}
.btn{border:1px solid var(--line2);background:#171d24;border-radius:10px;padding:9px 14px;cursor:pointer;font-weight:600;transition:.15s;white-space:nowrap}
.btn:hover{border-color:#3a4554;background:#1c232c}
.btn.accent{border-color:transparent;background:linear-gradient(135deg,#ff8a1f,#e85d00)}
.btn.sm{padding:6px 10px;font-size:12.5px}
.st{font-size:12.5px;color:var(--muted)}.st.ok{color:var(--good)}.st.bad{color:var(--bad)}
.tip{background:rgba(74,163,255,.07);border:1px solid rgba(74,163,255,.22);color:#b9d8ff;border-radius:12px;padding:11px 14px;font-size:12.5px;line-height:1.65;margin-bottom:16px}
.warn{background:rgba(255,194,51,.08);border:1px solid rgba(255,194,51,.28);color:#ffe3a1}
kbd{background:#202833;border:1px solid var(--line2);border-bottom-width:2px;border-radius:6px;padding:1px 6px;font-size:11.5px;color:#fff;font-family:inherit}

.tbl{width:100%;border-collapse:collapse}
.tbl th{font-size:11px;letter-spacing:1.2px;color:var(--dim);text-align:left;padding:12px 6px 8px;font-weight:700}
.tbl th.c,.tbl td.c{text-align:center;width:56px}
.tbl td{padding:8px 6px;border-top:1px solid var(--line)}
.tbl tr.off td.n{color:var(--dim)}
.tbl tr.dragging{opacity:.4}.tbl tr.over td{border-top:2px solid var(--accent)}
.grab{cursor:grab;color:var(--dim);width:24px;user-select:none;font-size:16px;letter-spacing:-2px}
.ck{width:18px;height:18px;accent-color:var(--accent);cursor:pointer}

.choice{display:flex;gap:12px}
.choice button{all:unset;cursor:pointer;flex:1;border:1px solid var(--line2);border-radius:12px;padding:14px;background:#11161c;transition:.15s;text-align:center}
.choice button:hover{border-color:#3d4856}
.choice button.on{border-color:var(--accent);background:rgba(255,117,0,.08)}
.choice b{display:block;margin-top:8px}.choice span{color:var(--muted);font-size:12px}

.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin-bottom:16px}
.tile{all:unset;cursor:pointer;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 15px;transition:.15s}
.tile:hover{border-color:#3a4554;background:#181e26}.tile b{display:block;font-size:13.5px}.tile span{display:block;color:var(--muted);font-size:12px;margin-top:3px;line-height:1.45}
.tile.danger:hover{border-color:var(--bad)}
.list{max-height:260px;overflow:auto;border:1px solid var(--line2);border-radius:10px;background:#10151b}
.list div{padding:7px 10px;border-bottom:1px solid #1b2129;cursor:pointer;font-size:13px}.list div:hover{background:#18202a}
.meter{width:240px;height:10px;border-radius:9px;background:#252c36;overflow:hidden}.meter i{display:block;height:100%;width:0;background:var(--good);transition:width .08s}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.preview{position:relative;width:384px;height:216px;border-radius:10px;overflow:hidden;background:#2B4C6F;border:1px solid var(--line2)}
.toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);opacity:0;background:#1d242d;border:1px solid var(--line2);padding:10px 16px;
  border-radius:10px;font-size:13px;transition:.22s;pointer-events:none;box-shadow:0 10px 30px rgba(0,0,0,.4);z-index:9}
.toast.show{opacity:1;transform:translateX(-50%)}
.offline{position:fixed;inset:0;background:rgba(8,10,13,.82);display:none;place-items:center;z-index:5;backdrop-filter:blur(3px)}
.offline.show{display:grid}.offline div{background:var(--card);border:1px solid var(--line2);border-radius:16px;padding:26px 30px;text-align:center;max-width:420px}
.offline p{color:var(--muted);line-height:1.6}
.hidden{display:none!important}
.welcome{position:fixed;inset:0;background:rgba(5,7,10,.72);backdrop-filter:blur(3px);display:none;align-items:center;justify-content:center;z-index:50}
.welcome.show{display:flex}
.welcome .box{width:min(620px,92vw);background:#151a20;border:1px solid var(--accent);border-radius:16px;padding:26px 28px;box-shadow:0 0 0 4px rgba(255,117,0,.15),0 20px 60px rgba(0,0,0,.6);animation:wpop .25s ease}
@keyframes wpop{from{transform:scale(.96);opacity:0}to{transform:none;opacity:1}}
.welcome .tag{display:inline-block;background:var(--accent);color:#111;font-weight:800;font-size:12px;padding:3px 9px;border-radius:999px;letter-spacing:.3px}
.welcome h2{margin:10px 0 6px;font-size:22px}
.welcome p.lead{margin:0 0 16px;color:var(--muted);font-size:13.5px;line-height:1.55}
.welcome .step{display:flex;align-items:center;gap:12px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;margin:8px 0;background:#10141a}
.welcome .step.done{border-color:#2e7d4f;background:#10201a}
.welcome .num{width:28px;height:28px;border-radius:50%;background:#232a33;display:flex;align-items:center;justify-content:center;font-weight:800;flex:none}
.welcome .step.done .num{background:#2e7d4f;color:#fff}
.welcome .step .t{flex:1}.welcome .step .t b{display:block;font-size:14px}.welcome .step .t span{font-size:12px;color:var(--muted)}
.welcome .foot{display:flex;gap:10px;justify-content:flex-end;margin-top:18px}
.newsbody{max-height:58vh;overflow:auto;padding-right:6px;font-size:13.5px;line-height:1.6;color:#d6dbe2}
.newsbody h4{margin:14px 0 4px;color:var(--accent2);font-size:14.5px}
.newsbody ul{margin:4px 0 4px 18px;padding:0}
.newsbody li{margin:2px 0}
.newsbody b{color:#fff}
.pill{display:inline-block;padding:3px 10px;border-radius:999px;background:#232a33;color:var(--accent2);font-size:12px;font-weight:700}
.closebar{position:fixed;right:18px;bottom:14px;font-size:11.5px;color:var(--dim);background:rgba(15,18,22,.85);border:1px solid var(--line);
  padding:6px 10px;border-radius:9px}
</style>
</head>
<body>
<aside class="side">
  <div class="brand">
    <img src="/icon.png" width="40" height="40" style="border-radius:11px;box-shadow:0 6px 22px rgba(255,117,0,.35);flex:none" alt="">
    <div><b>Race Engineer KR</b><small id="ver">설정</small></div>
  </div>
  <div class="grp">오버레이</div>
  <nav class="nav" id="navOv"></nav>
  <nav class="nav"><button class="place" id="placeAll"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v20M2 12h20M12 2l-3 3M12 2l3 3M12 22l-3-3M12 22l3-3M2 12l3-3M2 12l3 3M22 12l-3-3M22 12l-3 3"/></svg><span>모니터에 배치 (이동 모드)</span></button></nav>
  <div class="grp">설정</div>
  <nav class="nav" id="navSet"></nav>
  <div class="foot">제작 서민수 · TRL Racing<br>Discord @chiyokokutsuki<br>iRacing Minsoo Seo</div>
</aside>
<main><div class="wrap">
  <div class="top"><div><h1 id="title"></h1><div class="sub" id="subtitle"></div></div>
    <div class="chip"><span class="dot" id="dot"></span><span id="conn">연결 확인 중</span></div></div>
  <div id="page"></div>
</div></main>
<div class="toast" id="toast"></div>
<div class="offline" id="offline"><div><b>프로그램이 꺼져 있어요</b><p>iRacing Race Engineer KR을 다시 실행하면 자동으로 연결돼요.<br>이 창은 닫아도 돼요.</p></div></div>
<div class="welcome" id="news"><div class="box" style="width:min(720px,94vw)">
<span class="tag" id="newsTag">업데이트 완료</span>
<h2 id="newsTitle"></h2>
<div id="newsBody" class="newsbody"></div>
<div class="foot"><button class="btn accent" id="newsOk">확인했어요</button></div>
</div></div>
<div class="welcome" id="welcome"><div class="box">
<span class="tag">⚠ 처음 켰어요 · 레이스 전에 꼭!</span>
<h2>달리기 전에 이것부터 해 주세요</h2>
<p class="lead">오버레이 위치를 안 잡고 바로 레이스에 들어가면 화면 한가운데를 가리거나 iRacing 화면과 겹칠 수 있어요.<br>아래를 하나씩 눌러서 끝내고 달리세요. (1분이면 돼요)</p>
<div id="wSteps"></div>
<div class="foot"><button class="btn" id="wLater">나중에 (다음에 켤 때 또 알려줘요)</button><button class="btn accent" id="wDone">다 했어요, 다시 안 보기</button></div>
</div></div>
<div class="welcome" id="langbox"><div class="box" style="width:min(520px,92vw);text-align:center">
<span class="tag">Language · 언어</span>
<h2>Choose your language · 언어를 고르세요</h2>
<p class="lead">Settings, overlays, voice and AI answers all use this language. You can change it later in Team · tools → Language.<br>설정 창 · 오버레이 · 음성 · AI 대답 모두 이 언어로 나와요. 나중에 팀 · 도구 → 언어에서 바꿀 수 있어요.</p>
<div class="foot" style="justify-content:center;gap:14px"><button class="btn accent" style="font-size:17px;padding:12px 28px" id="langKo">한국어</button><button class="btn accent" style="font-size:17px;padding:12px 28px" id="langEn">English</button></div>
<p class="lead" id="langMsg" style="margin-top:14px;display:none">다시 시작하는 중... · Restarting...</p>
</div></div>
<div class="closebar" id="closebar">이 창을 닫으면 <b>오버레이와 엔지니어도 같이 꺼져요.</b> 레이스 중에는 최소화해 두세요.</div>

<script>
const TOKEN="__TOKEN__";
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let ST=null, SET=null, CUR=null, TAB={}, DEV=null, EDGE=null;
const OV=[["fuel","엔지니어 (연료)"],["relative","Relative"],["standings","스탠딩"],["radio","AI 무전"],["spotter","스포터"]];
const PAGES=[["ai","AI 키","M12 2l3 7h7l-5.5 4.5 2 7L12 16l-6.5 4.5 2-7L2 9h7z"],["voice","목소리 · 소리","M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"],
 ["hotkeys","단축키 · 휠 버튼","M3 7h18v10H3zM7 11h2M11 11h2M15 11h2M8 14h8"],["mic","마이크","M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3"],
 ["auto","자동 음성","M3 11h4l5-5v12l-5-5H3zM16 9a4 4 0 0 1 0 6"],["words","단어집","M4 5h16v14H4zM8 9h8M8 13h5"],
 ["colors","오버레이 색","M12 3a9 9 0 1 0 0 18c1 0 2-1 2-2s-1-2 0-3 3-1 5-1a4 4 0 0 0 4-4 9 9 0 0 0-11-8z"],["cover","셋업 가림막 (OBS)","M3 5h18v12H3zM8 21h8"],
 ["tools","팀 · 도구","M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-2.5z"]];
const SUB={ai:"질문에 대답할 AI. 무료 키 하나만 있어도 돼요",voice:"엔지니어 목소리와 스피커",hotkeys:"키보드 · Stream Deck · 휠 버튼",
 mic:"질문할 때 쓰는 마이크와 음성 인식",auto:"물어보지 않아도 엔지니어가 말할 것",words:"레이스 말을 더 잘 알아듣게",colors:"오버레이 글자 · 배경 · 클래스 색",
 cover:"방송·녹화에서만 셋업 화면 가리기",tools:"팀 모드, 결과 저장, 업데이트"};
const OVSUB={standings:"클래스별 순위표 · 간격 · 랩타임 · iRating 예상 변화",fuel:"연료 · 전략 · 피트 · 인시던트 (카드 블록을 내용 탭에서 고름)",relative:"앞뒤 차 간격 · iRating · 라이선스",radio:"엔지니어가 한 말 자막",spotter:"옆 차 · 앞뒤 차 거리 (레이더 / 바)"};

async function api(path, body, raw){
  const o = body===undefined ? {headers:{"X-Panel-Token":TOKEN}} :
    raw ? {method:"POST",headers:{"X-Panel-Token":TOKEN,"X-Filename":encodeURIComponent(raw)},body} :
          {method:"POST",headers:{"Content-Type":"application/json","X-Panel-Token":TOKEN},body:JSON.stringify(body)};
  const r = await fetch(path, o); const j = await r.json();
  if(!r.ok) throw new Error(j.error||r.status); return j;
}
function toast(t){const e=$("#toast");e.textContent=t;e.classList.add("show");clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove("show"),1900)}
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function h(tag, attrs, ...kids){const e=document.createElement(tag);for(const [k,v] of Object.entries(attrs||{})){if(k==="class")e.className=v;else if(k.startsWith("on"))e[k]=v;else if(k==="html")e.innerHTML=v;else e.setAttribute(k,v)}
  for(const k of kids.flat()){if(k==null)continue;e.appendChild(typeof k==="string"?document.createTextNode(k):k)}return e}
function item(title, desc, ...ctrl){return h("div",{class:"item"},h("div",{class:"t"},h("b",{},title),desc?h("span",{html:desc}):null),h("div",{class:"c"},...ctrl))}
function sw(on, fn){const i=h("input",{type:"checkbox"});i.checked=!!on;i.onchange=()=>fn(i.checked);return h("label",{class:"sw"},i,h("i"))}
function sel(opts, val, fn){const s=h("select",{});for(const o of opts){const [v,t]=Array.isArray(o)?o:[o,o];const op=h("option",{value:v},t);if(String(v)===String(val))op.selected=true;s.appendChild(op)}
  if(val!=null&&val!==""&&![...s.options].some(o=>o.value===String(val))){const op=h("option",{value:val},String(val));op.selected=true;s.appendChild(op)}s.onchange=()=>fn(s.value);return s}
function stepper(v,min,max,fn,step=1){const sp=h("span",{},String(v));const set=n=>{n=Math.max(min,Math.min(max,n));sp.textContent=n;fn(n)};
  return h("div",{class:"step"},h("button",{onclick:()=>set(+sp.textContent-step)},"−"),sp,h("button",{onclick:()=>set(+sp.textContent+step)},"+"))}
function slider(v,min,max,step,fmt,fn){const r=h("input",{type:"range",min,max,step});r.value=v;const lab=h("span",{class:"val"},fmt(v));
  r.oninput=()=>lab.textContent=fmt(r.value);r.onchange=()=>fn(+r.value);return [r,lab]}
function panel(...kids){return h("div",{class:"panel"},...kids)}
async function saveSet(obj,msg){try{await api("/api/settings",obj);Object.assign(SET.values,obj);toast(msg||"저장했어요")}catch(e){toast("실패: "+e.message)}}
async function saveOv(id,vals,msg){try{const oc=await api("/api/overlay_cfg",{id,values:vals});SET.overlays[id]=oc;toast(msg||"적용했어요");return oc}catch(e){toast("실패: "+e.message)}}
async function act(name,args,msg){try{await api("/api/action",{name,args});if(msg)toast(msg)}catch(e){toast("실패: "+e.message)}}

/* ---------- 왼쪽 메뉴 ---------- */
function buildNav(){
  $("#navOv").innerHTML=""; OV.forEach(([id,name])=>$("#navOv").appendChild(h("button",{"data-p":id,onclick:()=>go(id)},h("span",{class:"d",id:"d-"+id}),h("span",{},name))));
  $("#navSet").innerHTML=""; PAGES.forEach(([id,name,path])=>$("#navSet").appendChild(h("button",{"data-p":id,onclick:()=>go(id),
    html:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg><span>${name}</span>`})));
  $("#placeAll").onclick=async()=>{try{const r=await api("/api/overlay",{action:"move_all"});ST.overlays=r.overlays;updateDots();if(OV.some(o=>o[0]===CUR))render();
    toast(r.overlays.some(o=>o.state==="move")?"이동 모드: 오버레이를 끌어서 옮기세요":"이동 모드 끝")}catch(e){toast("실패")}};
}
function go(p){CUR=p;location.hash=p;$$(".nav button").forEach(b=>b.classList.toggle("on",b.dataset.p===p));render();$("main").scrollTop=0}
function updateDots(){(ST?.overlays||[]).forEach(o=>{const d=$("#d-"+o.id);if(d)d.className="d "+(o.state==="off"?"":o.state)})}

/* ---------- 오버레이 페이지 ---------- */
function ovPage(id){
  const oc=SET.overlays[id], o=(ST.overlays||[]).find(x=>x.id===id)||{state:"off"};
  $("#title").textContent=SET.meta.names[id]; $("#subtitle").textContent=OVSUB[id];
  const page=$("#page"); page.innerHTML="";
  const seg=h("div",{class:"seg"});
  [["off","꺼짐"],["on","켜짐"],["move","이동 모드"]].forEach(([s,t])=>seg.appendChild(h("button",{class:"v-"+s+(o.state===s?" cur":""),onclick:async()=>{
    try{const r=await api("/api/overlay",{id,action:"set",state:s});ST.overlays=r.overlays;lastStates=JSON.stringify(r.overlays);updateDots();ovPage(id)}catch(e){toast("실패")}}},t)));
  const card=h("div",{class:"card"},h("div",{class:"vis"},h("div",{class:"t"},h("b",{},"모니터에 보이기"),
    h("span",{html:"켜짐: 게임 위에 보이고 클릭은 게임으로 통과 · 이동 모드: 끌어서 옮기기 · 단축키 <kbd>"+(SET.values.hotkeys.overlay_cycle||"F6").toUpperCase()+"</kbd>로 전부 켜짐 → 이동 → 꺼짐"})),seg));
  if(o.hidden_by_rule) card.appendChild(h("div",{class:"note"},"지금은 '보이기' 탭 조건(운전 중 · 가라지 등) 때문에 잠깐 숨겨져 있어요."));
  page.appendChild(card);
  const tabs=[["layout","배치"],["vis","보이기"]];
  if(id!=="fuel") tabs.push(["general","일반"]);
  if(id==="fuel"||id==="relative"||id==="standings") tabs.push(["content","내용"]);
  if(id==="standings") tabs.push(["classh","클래스 헤더"]);
  if(id!=="spotter") tabs.push(["header","헤더"]);
  const cur=TAB[id]&&tabs.some(t=>t[0]===TAB[id])?TAB[id]:"layout";
  const tb=h("div",{class:"tabs"}); tabs.forEach(([t,n])=>tb.appendChild(h("button",{class:t===cur?"on":"",onclick:()=>{TAB[id]=t;ovPage(id)}},n)));
  page.appendChild(tb);
  const body=h("div",{}); page.appendChild(body);
  ({layout:tabLayout,vis:tabVis,general:tabGeneral,content:tabContent,header:id==="standings"?(b,i,o)=>tabContent(b,i,o,"header_items"):tabHeader,classh:(b,i,o)=>tabContent(b,i,o,"class_header")})[cur](body,id,oc);
}
function tabLayout(b,id,oc){
  const x=h("input",{class:"in num",type:"number",value:oc.x??0}), y=h("input",{class:"in num",type:"number",value:oc.y??0});
  const setPos=()=>saveOv(id,{x:+x.value,y:+y.value},"위치를 옮겼어요"); x.onchange=setPos; y.onchange=setPos;
  const [op,opl]=slider(oc.opacity,20,100,1,v=>v+"%",v=>saveOv(id,{opacity:v}));
  b.appendChild(panel(
    item("가로 위치 (X)","화면 왼쪽에서부터 픽셀. 이동 모드에서 끌어도 돼요",x),
    item("세로 위치 (Y)","화면 위에서부터 픽셀",y),
    item("크기",id==="spotter"?"스포터 전체 크기 (%)":"글자 · 창 크기 (%). 이동 모드에서 오른쪽 아래 ◢를 끌어도 돼요",stepper(oc.scale??100,50,250,v=>saveOv(id,{scale:v}),5)),
    item("투명도","낮을수록 게임이 더 비쳐 보여요",op,opl)));
  b.appendChild(h("div",{class:"tip",html:"위치·크기는 이동 모드에서 마우스로 바꾸는 게 제일 편해요. 왼쪽 메뉴의 <b>모니터에 배치</b>를 누르면 켜진 오버레이가 전부 이동 모드가 돼요."+(id==="spotter"?"<br>바 모양 스포터는 왼쪽·오른쪽 막대를 이동 모드에서 각각 끌어서 옮겨요.":"")}));
}
function tabVis(b,id,oc){
  const t=(k,n,d)=>item(n,d,sw(oc[k],v=>saveOv(id,{[k]:v})));
  b.appendChild(panel(t("show_driving","운전 중","내가 차에 타서 달릴 때"),t("show_garage","가라지 (셋업 화면)","차고 · 셋업 화면이 열려 있을 때"),
    t("show_spectating","관전 · 리플레이 중","팀원이 운전할 때 · 다른 차 보기 · 리플레이"+(id==="spotter"?" — 스포터는 카메라가 따라가는 차 기준 (좌우는 보통 모름)":"")),t("show_disconnected","iRacing이 꺼져 있을 때","iRacing을 안 켰거나 메뉴 화면일 때")));
  b.appendChild(h("div",{class:"tip",html:"꺼 둔 상황에서는 '켜짐'이어도 오버레이가 자동으로 숨어요. 이동 모드에서는 항상 보여요."}));
}
function tabGeneral(b,id,oc){
  if(id==="relative"){
    b.appendChild(panel(
      item("앞 차 대수","내 위에 보일 차",stepper(oc.ahead,0,8,v=>saveOv(id,{ahead:v}))),
      item("뒤 차 대수","내 아래에 보일 차",stepper(oc.behind,0,8,v=>saveOv(id,{behind:v}))),
      item("줄 높이","",sel([["compact","좁게"],["normal","보통"],["wide","넓게"]],oc.row_height,v=>saveOv(id,{row_height:v}))),
      item("줄 구분선","줄 사이에 얇은 선",sw(oc.row_lines,v=>saveOv(id,{row_lines:v}))),
      item("칸 이름 보이기","맨 위에 순위 · 이름 · 간격 같은 칸 이름",sw(oc.column_names,v=>saveOv(id,{column_names:v}))),
      item("내 줄 강조","내 줄 배경색",sw(oc.highlight_me,v=>saveOv(id,{highlight_me:v}))),
      item("라이선스 SR 색","R 빨강 · D 주황 · C 노랑 · B 초록 · A 파랑 · P 검정",sw(SET.values.sr_colors!==false,v=>saveSet({sr_colors:v})))));
  } else if(id==="standings"){
    b.appendChild(panel(
      item("줄 높이","",sel([["compact","좁게"],["normal","보통"],["wide","넓게"]],oc.row_height,v=>saveOv(id,{row_height:v}))),
      item("줄 구분","줄 사이 선 · 한 줄씩 배경 번갈아",sel([["none","없음"],["lines","선"],["stripes","줄무늬"]],oc.row_sep,v=>saveOv(id,{row_sep:v}))),
      item("위에서 몇 명","내 클래스에서 1등부터 몇 명까지 항상 보일지",stepper(oc.top_n,0,60,v=>saveOv(id,{top_n:v}))),
      item("다른 클래스 위에서 몇 명","멀티 클래스일 때 다른 클래스는 몇 명만",stepper(oc.other_top,0,20,v=>saveOv(id,{other_top:v}))),
      item("내 앞뒤 몇 명","위 목록과 별개로 내 앞뒤 차도 보이기",stepper(oc.around,0,20,v=>saveOv(id,{around:v}))),
      item("순위 바뀜 표시","순위가 오르면 초록, 내리면 빨강으로 3초",sw(oc.show_changes,v=>saveOv(id,{show_changes:v}))),
      item("내 줄 강조","내 줄 배경색",sw(oc.highlight_me,v=>saveOv(id,{highlight_me:v}))),
      item("칸 이름 보이기","맨 위에 P · # · 이름 · 간격 같은 칸 이름",sw(oc.column_names,v=>saveOv(id,{column_names:v}))),
      item("이름 칸 폭","'드라이버 이름'이 켜져 있을 때 (픽셀)",stepper(oc.name_width,60,400,v=>saveOv(id,{name_width:v}),5)),
      item("팀 이름 칸 폭","'팀 이름'이 켜져 있을 때 (픽셀)",stepper(oc.team_width,60,400,v=>saveOv(id,{team_width:v}),5)),
      item("라이선스 SR 색","R 빨강 · D 주황 · C 노랑 · B 초록 · A 파랑 · P 검정",sw(SET.values.sr_colors!==false,v=>saveSet({sr_colors:v})))));
    const irBox=h("div",{});
    const irRender=st=>{irBox.innerHTML="";
      const fileIn=h("input",{type:"file",accept:".csv,.json,.txt",multiple:"multiple",style:"display:none"});
      fileIn.onchange=async()=>{const fs=[...fileIn.files];if(!fs.length)return;let last=null,okN=0,msgs=[];
        for(const f of fs){try{const r=await api("/api/ir_results",await f.arrayBuffer(),f.name);last=r;
          if(r.ok){okN++;if(r.mae!=null)msgs.push(r.mae)}else toast(f.name+": "+r.msg)}catch(e){toast("실패: "+e.message)}}
        if(okN)toast(`결과 ${okN}개 넣음`+(msgs.length?` · 예상과 평균 ${(msgs.reduce((a,b)=>a+b,0)/msgs.length).toFixed(1)}점 차이`:""));
        if(last&&last.fit&&last.fit.msg)setTimeout(()=>toast(last.fit.msg),2200);if(last&&last.status)irRender(last.status)};
      irBox.appendChild(panel(h("h3",{},"iRating 예상 맞추기"),
        h("p",{class:"hint",html:"레이스가 끝나면 프로그램이 순위 · iRating · 예상 변화를 자동 저장해요. iRacing 홈페이지 레이스 결과 화면에서 <b>내보내기(CSV)</b> 파일을 받아 아래 버튼으로 넣으면, 실제 변화와 비교해서 공식을 <b>이 PC 안에서</b> 맞춰요. 내 iRating 변화는 다음 세션에 들어가면 자동으로 기록돼요."}),
        item("저장된 레이스",`실제 변화가 있는 레이스 ${st.with_actual}개 · 비교 데이터 ${st.points}개`,h("b",{},String(st.logged))),
        item("예상 정확도",st.mae!=null?`실제와 평균 ${st.mae}점 차이`+(st.custom&&st.mae_default!=null?` (기본 공식은 ${st.mae_default}점)`:""):"아직 비교할 데이터가 없어요",
          h("span",{class:"pill"},st.custom?"맞춘 공식":"기본 공식")),
        item("결과 파일 넣기","CSV 또는 JSON. 여러 개를 한 번에 골라도 돼요 (팀 · 멀티 클래스 레이스도 돼요)",h("div",{},h("button",{class:"btn accent",onclick:()=>fileIn.click()},"파일 고르기"),fileIn)),
        st.custom?item("기본 공식으로 되돌리기","맞춘 숫자를 지우고 처음 공식으로",h("button",{class:"btn",onclick:async()=>{irRender(await api("/api/ir_reset",{}));toast("기본 공식으로 되돌렸어요")}},"되돌리기")):null))};
    b.appendChild(irBox);
    api("/api/ir_status").then(irRender).catch(()=>{});
    b.appendChild(h("div",{class:"tip",html:"<b>iRating 예상 변화</b>는 '내용' 탭에서 켜요. 지금 순위 그대로 끝나면 몇 점 오르내리는지 초록/빨강으로 보여 줘요 (레이스에서만, iRacing 공식을 흉내 낸 근사값)."}));
  } else if(id==="radio"){
    b.appendChild(panel(item("흐려지기까지","말한 뒤 이 시간이 지나면 글자가 흐려져요 (초)",stepper(oc.fade_s,3,120,v=>saveOv(id,{fade_s:v}),1))));
  } else if(id==="spotter"){
    const ch=h("div",{class:"choice"});
    [["radar","레이더",'<svg width="70" height="70" viewBox="0 0 70 70"><rect x="10" y="3" width="50" height="64" rx="14" fill="#14181d" stroke="#2a3038"/><rect x="31" y="27" width="8" height="16" rx="3" fill="#ff7500"/><rect x="17" y="33" width="8" height="16" rx="3" fill="#FF4136"/><rect x="45" y="17" width="8" height="16" rx="3" fill="#FFB020"/></svg>',"옆 차 · 앞뒤 차를 1 m 비율 그림으로"],
     ["bar","바",'<svg width="70" height="70" viewBox="0 0 70 70"><rect x="12" y="4" width="9" height="62" rx="4.5" fill="#3A4049"/><rect x="12" y="24" width="9" height="20" rx="4.5" fill="#FF4136"/><rect x="49" y="4" width="9" height="62" rx="4.5" fill="#3A4049"/><path d="M8 30h17M8 40h17M45 30h17M45 40h17" stroke="#fff"/></svg>',"화면 양쪽 세로 막대 (미러 근처에)"]]
     .forEach(([v,n,svg,d])=>ch.appendChild(h("button",{class:oc.style===v?"on":"",onclick:async()=>{await saveOv(id,{style:v},n+" 모양으로 바꿨어요");ovPage(id)},html:svg+`<b>${n}</b><span>${d}</span>`})));
    b.appendChild(panel(h("h3",{},"모양"),h("p",{class:"hint"},"둘 다 장점이 있어요. 레이더는 거리가 한눈에, 바는 시야를 덜 가려요."),h("div",{style:"padding:6px 0 16px"},ch)));
    b.appendChild(panel(
      item("항상 보이기","옆에 차가 없어도 흐리게 보여요. 끄면 차가 가까이 올 때만 보여요",sw(oc.always_visible,v=>saveOv(id,{always_visible:v}))),
      item("거리 숫자","'2.2m 겹침' · '앞 0.7m' 글자",sw(oc.show_distance,v=>saveOv(id,{show_distance:v}))),
      item("보여 줄 범위","내 차 앞뒤로 몇 m까지 그릴지",stepper(oc.range_m,6,20,v=>saveOv(id,{range_m:v}))),
      oc.style==="bar"?item("바 길이","막대 높이 (픽셀, 크기 % 적용 전)",stepper(oc.bar_length,120,600,v=>saveOv(id,{bar_length:v}),10)):null));
    b.appendChild(h("div",{class:"tip",html:"빨강 = 옆에 겹쳐 있음 (몇 m 겹쳤는지) · 노랑 = 막 벗어남 (앞/뒤 몇 m).<br>iRacing은 옆 차가 '있는지'만 알려 주고 거리는 안 줘서, 차마다 트랙 위 위치로 앞뒤 거리를 계산해 합쳐요."}));
  }
}
function tabContent(b,id,oc,key="content"){
  const names=Object.fromEntries(SET.meta.items[{content:id,class_header:id+":class",header_items:id+":header"}[key]]);
  const rows=oc[key].map(x=>({...x}));
  const tbl=h("table",{class:"tbl"});
  tbl.appendChild(h("tr",{},h("th",{}),h("th",{}),h("th",{},"줄 순서 · 끌어서 바꾸기"),h("th",{class:"c"},"레이스"),h("th",{class:"c"},"퀄리"),h("th",{class:"c"},"연습")));
  const save=()=>saveOv(id,{[key]:rows},"내용을 바꿨어요");
  let drag=null;
  rows.forEach((r,i)=>{
    const tr=h("tr",{draggable:"true",class:r.on?"":"off"});
    tr.ondragstart=()=>{drag=i;tr.classList.add("dragging")}; tr.ondragend=()=>tr.classList.remove("dragging");
    tr.ondragover=e=>{e.preventDefault();tr.classList.add("over")}; tr.ondragleave=()=>tr.classList.remove("over");
    tr.ondrop=async e=>{e.preventDefault();tr.classList.remove("over");if(drag===null||drag===i)return;const [m]=rows.splice(drag,1);rows.splice(i,0,m);
      await save();tabRefresh(id)};
    const ck=k=>{const c=h("input",{type:"checkbox",class:"ck"});c.checked=r[k]!==false;c.disabled=!r.on;c.onchange=()=>{r[k]=c.checked;save()};return h("td",{class:"c"},c)};
    tr.append(h("td",{class:"grab"},"⋮⋮"),h("td",{},sw(r.on,async v=>{r.on=v;await save();tabRefresh(id)})),h("td",{class:"n"},names[r.id]||r.id),ck("race"),ck("qual"),ck("prac"));
    tbl.appendChild(tr);
  });
  b.appendChild(panel(tbl));
  b.appendChild(h("div",{class:"tip",html:"켜진 것만 보여요. 레이스 · 퀄리 · 연습 칸을 끄면 그 세션에서만 숨겨요. 왼쪽 ⋮⋮를 잡고 끌어서 순서를 바꿔요."}));
}
function tabHeader(b,id,oc){
  b.appendChild(panel(item("제목",id==="radio"?"'무전' 글자":"창 맨 위 제목",sw(oc.header_title,v=>saveOv(id,{header_title:v}))),
    id!=="radio"?item("세션 표시","Race · Practice 같은 세션 종류"+(id==="fuel"?" · 랩":""),sw(oc.header_session,v=>saveOv(id,{header_session:v}))):null));
  b.appendChild(h("div",{class:"tip",html:"제작자 표시(작은 글씨)는 라이선스 때문에 항상 보여요."}));
}
function tabRefresh(id){if(CUR===id)ovPage(id)}

/* ---------- 설정 페이지 ---------- */
function setPage(p){
  $("#title").textContent=PAGES.find(x=>x[0]===p)[1]; $("#subtitle").textContent=SUB[p];
  const page=$("#page"); page.innerHTML="";
  ({ai:pgAI,voice:pgVoice,hotkeys:pgHotkeys,mic:pgMic,auto:pgAuto,words:pgWords,colors:pgColors,cover:pgCover,tools:pgTools})[p](page);
}
function keyRow(name, desc, keyName, url){
  const inp=h("input",{class:"in key",type:"password",placeholder:SET.keys[keyName]?("저장됨  "+SET.keys[keyName]+"  (바꾸려면 새 키 붙여넣기)"):"여기에 키 붙여넣기 (Ctrl+V)"});
  const st=h("span",{class:"st"},SET.keys[keyName]?"저장된 키 있음":"");
  const save=async()=>{const v=inp.value.trim();if(!v){toast("키를 붙여넣어 주세요");return}
    try{const r=await api("/api/keys",{[keyName]:v});SET.keys=r.keys;SET.has_key=true;inp.value="";inp.placeholder="저장됨  "+SET.keys[keyName];st.textContent="저장했어요";st.className="st ok";toast("키를 저장했어요")}catch(e){toast("실패: "+e.message)}};
  const test=async()=>{st.textContent="확인 중...";st.className="st";try{const r=await api("/api/test_key",{key:keyName,value:inp.value.trim()});st.textContent=r.msg;st.className="st "+(r.ok?"ok":"bad")}catch(e){st.textContent="실패";st.className="st bad"}};
  return h("div",{class:"item",style:"flex-wrap:wrap"},h("div",{class:"t",style:"min-width:260px"},h("b",{},name),h("span",{html:desc})),
    h("div",{class:"c"},inp,h("button",{class:"btn sm",onclick:()=>inp.type=inp.type==="password"?"text":"password"},"보이기"),h("button",{class:"btn sm accent",onclick:save},"저장"),
      h("button",{class:"btn sm",onclick:test},"연결 테스트"),h("button",{class:"btn sm",onclick:()=>window.open(url,"_blank")},"키 발급 사이트")),
    h("div",{style:"width:100%;text-align:right;margin-top:6px"},st));
}
function pgAI(page){
  page.appendChild(h("div",{class:"tip",html:"무료 키 하나만 넣어도 돼요 (Groq 추천). 둘 다 넣으면 하나가 막혔을 때 다른 AI가 대신 대답해요. 키 없이도 오버레이와 음성 알림은 그대로 돼요.<br>키는 비밀번호와 같아요. 다른 사람에게 보여 주지 마세요."}));
  page.appendChild(panel(...SET.meta.providers.map(p=>keyRow(p.name,p.how,p.key,p.url))));
  const v=SET.values;
  const modes=h("div",{class:"seg"});
  [["free","기본 (무료 · Groq)"],["claude","Claude 먼저"],["openai","ChatGPT 먼저"]].forEach(([m,t])=>modes.appendChild(h("button",{class:"v-plain"+((v.ai_mode||"free")===m?" cur":""),onclick:async()=>{await saveSet({ai_mode:m});pgRefresh()}},t)));
  const prem=[];
  SET.meta.premium.forEach(p=>{
    const cur=p.model_key==="openai_models"?((v.openai_models||[])[0]):v.claude_model;
    prem.push(keyRow(p.name+" 키","크레딧이 있으면 이 AI가 먼저 대답해요. 크레딧이 떨어지면 자동으로 무료 AI로",p.key,p.url));
    prem.push(item(p.name+" 모델","",sel(p.models,cur||p.models[0][0],m=>{
      if(p.model_key==="openai_models"){const rest=p.models.map(x=>x[0]).filter(x=>x!==m&&x!=="gpt-6.1-sol");saveSet({openai_models:[m,...rest]})}else saveSet({claude_model:m})})));
  });
  page.appendChild(panel(h("h3",{},"엔지니어 성격"),
    item("말투","AI가 대답할 때의 성격이에요. 숫자 · 길이는 똑같고 말하는 느낌만 달라져요",
      sel([["calm","차분하게 (기본)"],["hype","흥 넘치게"],["buddy","찐친 모드 (거친 반말 · 놀리기)"]],(SET.values.ai_personality==="humor"?"calm":SET.values.ai_personality)||"calm",x=>saveSet({ai_personality:x}))),
    item("유머","말투와 따로 켜요. 가끔 대답 끝에 짧은 농담 (사고 · 데미지 같은 급한 상황에서는 안 해요)",sw(!!SET.values.ai_humor||SET.values.ai_personality==="humor",x=>saveSet({ai_humor:x}))),
    item("TMI 난이도","“심심해”, “재밌는 얘기 해줘”라고 하면 F1 · 모터스포츠 · 자동차 TMI를 하나씩 말해 줘요 (AI 키 없이도, 난이도마다 50개)",
      sel([["casual","일반인 (누구나 아는 재미)"],["fan","시청자 (레이스 팬 · 명장면)"],["driver","드라이버 (셋업 · 주행 기술)"]],SET.values.tmi_level||"casual",x=>saveSet({tmi_level:x})))));
  page.appendChild(panel(h("h3",{},"더 좋은 답변 (유료 · 선택)"),h("p",{class:"hint",html:"Claude · ChatGPT API 크레딧이 있을 때만. <b>Claude 앱 구독(Pro 등)과 API 크레딧은 결제가 따로</b>예요 (console.anthropic.com · platform.openai.com).<br>라디오 체크 · 간격 · 연료 · 전략 추천 같은 빠른 대답은 어느 쪽이든 AI 없이 바로 해요."}),
    h("div",{style:"padding:8px 0 12px"},modes),...prem));
}
async function pgVoice(page){
  const v=SET.values;
  if(!DEV) try{DEV=await api("/api/devices")}catch(e){DEV={output:["Windows 기본 장치"],input:["Windows 기본 장치"]}}
  if(!EDGE) api("/api/edge_voices").then(r=>{EDGE=r.voices;if(CUR==="voice")pgRefresh()}).catch(()=>{});
  const eng=v.voice_engine||"edge";
  const rate=parseInt(String(v.edge_rate||"+10%").replace("%",""))||0;
  const [rr,rl]=slider(rate,-30,50,5,x=>(x>0?"+":"")+x+"%",x=>saveSet({edge_rate:(x>=0?"+":"")+x+"%"}));
  const [gr,gl]=slider(Math.round((v.output_gain??1)*100),20,200,10,x=>x+"%",x=>saveSet({output_gain:x/100}));
  page.appendChild(panel(
    item("목소리가 나올 장치","헤드셋으로 듣거나 방송(OBS)에 안 섞이게 따로 뺄 때",sel(DEV.output,v.audio_output_device||DEV.output[0],x=>saveSet({audio_output_device:x})),
      h("button",{class:"btn sm",onclick:async()=>{DEV=await api("/api/devices");pgRefresh();toast("장치 목록을 새로 불러왔어요")}},"새로고침")),
    item("목소리 엔진","고른 엔진이 안 되면(한도 초과 · 인터넷 오류) 자동으로 Edge 목소리로 말해요",sel(SET.meta.engines,eng,async x=>{await saveSet({voice_engine:x});pgRefresh()})),
    eng==="edge"?item("Edge 목소리","",sel(EDGE||[v.edge_voice||"ko-KR-InJoonNeural"],v.edge_voice||"ko-KR-InJoonNeural",x=>saveSet({edge_voice:x}))):null,
    eng==="gemini"?item("Gemini 목소리","키는 AI 키의 Gemini 키를 같이 써요",sel(SET.meta.gemini_voices,v.gemini_voice||"Charon",x=>saveSet({gemini_voice:x}))):null,
    item("말 속도","0 = 보통",rr,rl), item("볼륨","100% = 그대로",gr,gl),
    item("무전 효과","팀 무전처럼 지직거리는 소리",sw(v.radio_effect,x=>saveSet({radio_effect:x}))),
    item("문장 사이 쉬는 시간 줄이기","",sw(v.tts_compact!==false,x=>saveSet({tts_compact:x}))),
    item("미리 듣기","지금 설정으로 한 문장 말해 봐요",h("button",{class:"btn accent",onclick:async()=>{await api("/api/preview",{});toast("재생 중... (엔진에 따라 1~4초)")}},"▶ 미리 듣기"))));
  if(eng==="elevenlabs"||eng==="typecast"){
    const name=eng==="elevenlabs"?"ElevenLabs":"타입캐스트", url=eng==="elevenlabs"?"https://elevenlabs.io/app/settings/api-keys":"https://typecast.ai/developers/api";
    const vk=eng+"_voice_id"; const vsel=h("select",{}); vsel.appendChild(h("option",{value:v[vk]||""},v[vk]?("지금 목소리 ("+v[vk].slice(0,10)+"…)"):"기본 목소리"));
    vsel.onchange=()=>saveSet({[vk]:vsel.value});
    const st=h("span",{class:"st"});
    const load=async()=>{st.textContent="불러오는 중...";const r=await api("/api/tts_voices",{engine:eng});if(!r.ok){st.textContent=r.msg;st.className="st bad";return}
      vsel.innerHTML="";r.voices.forEach(x=>{const o=h("option",{value:x.id},x.name);if(x.id===v[vk])o.selected=true;vsel.appendChild(o)});st.textContent=r.voices.length+"개";st.className="st ok"};
    page.appendChild(panel(keyRow(name+" 키","",eng+"_api_key",url),item(name+" 목소리","키를 저장한 뒤 '목록 불러오기'",vsel,h("button",{class:"btn sm",onclick:load},"목록 불러오기"),st)));
  }
}
function pgHotkeys(page){
  const v=SET.values, hk={...v.hotkeys};
  page.appendChild(h("div",{class:"tip warn",html:"<b>F5 · F6은 iRacing에서도 블랙박스(정보 창) 키예요.</b> 그대로 쓰면 iRacing 창도 같이 열릴 수 있어요. 겹치면 iRacing 설정(Options → Controls)에서 그 키를 빼거나, 여기서 다른 키로 바꾸세요."}));
  const fkeys=[...Array(24)].map((_,i)=>"f"+(i+1));
  const rows=SET.meta.hotkeys.map(([k,name,desc])=>{
    const cur=hk[k]||""; const opts=[["","없음"],...fkeys.map(f=>[f,f.toUpperCase()])];
    const s=sel(opts,cur,x=>{hk[k]=x;saveSet({hotkeys:hk},"단축키를 바꿨어요").then(pgRefresh)});
    const cap=h("button",{class:"btn sm",onclick:async()=>{cap.textContent="키를 누르세요... (6초)";try{const r=await api("/api/hotkey_capture",{});if(r.ok){hk[k]=r.key;await saveSet({hotkeys:hk},"'"+r.key+"'(으)로 지정했어요");pgRefresh()}else{toast(r.msg);cap.textContent="직접 누르기"}}catch(e){toast("실패: "+e.message);cap.textContent="직접 누르기"}}},"직접 누르기");
    const wb=SET.wheel.binds[k];
    const wbtn=h("button",{class:"btn sm",onclick:async()=>{wbtn.textContent="휠 버튼을 누르세요... (7초)";const r=await api("/api/wheel_capture",{action:k});toast(r.msg);if(r.ok)SET.wheel=r.wheel;pgRefresh()}},wb?"휠: "+wb:"휠 버튼 지정");
    const wclr=wb?h("button",{class:"btn sm",onclick:async()=>{SET.wheel=await api("/api/wheel_clear",{action:k});pgRefresh()}},"휠 지우기"):null;
    return item(name,desc,s,cap,wbtn,wclr);
  });
  page.appendChild(panel(...rows));
  const w=SET.wheel; const ws={ok:"연결된 컨트롤러: "+(w.devices.join(", ")||"없음 (꽂고 잠깐 기다리면 잡혀요)"),loading:"휠·컨트롤러 찾는 중...",error:"휠 버튼 기능을 켤 수 없어요",none:"휠 기능 꺼짐",off:"휠 기능 꺼짐"}[w.status]||"";
  page.appendChild(h("div",{class:"tip",html:"Stream Deck: 시스템 → 단축키에서 위와 같은 키를 지정하면 돼요. 휠 버튼은 게임을 방해하지 않고 같이 읽어요 (비독점).<br>"+esc(ws)}));
  page.appendChild(h("button",{class:"btn",onclick:async()=>{await saveSet({hotkeys:{ask:"f5",overlay_cycle:"f6",briefing:"f14",mute:"f17",cover_toggle:"f18",refresh:"f19",panel:"f20"}},"기본값으로 되돌렸어요");pgRefresh()}},"기본값으로 (F5 질문 · F6 오버레이)"));
  if(w.status==="loading") setTimeout(async()=>{SET.wheel=await api("/api/wheel");if(CUR==="hotkeys")pgRefresh()},1500);
}
async function pgMic(page){
  const v=SET.values;
  if(!DEV) try{DEV=await api("/api/devices")}catch(e){DEV={output:["Windows 기본 장치"],input:["Windows 기본 장치"]}}
  const meter=h("div",{class:"meter"},h("i",{})), st=h("span",{class:"st"});
  const test=async()=>{await api("/api/mic_test",{});const tick=async()=>{const m=await api("/api/mic_level");meter.firstChild.style.width=m.level+"%";st.textContent=m.msg;
    st.className="st "+(m.ok===true?"ok":m.ok===false?"bad":"");if(!m.done)setTimeout(tick,80)};tick()};
  const [sr,sl]=slider(v.mic_silence_seconds??0.8,0.4,2,0.1,x=>(+x).toFixed(1)+"초",x=>saveSet({mic_silence_seconds:x}));
  page.appendChild(panel(
    item("질문할 때 쓸 마이크","헤드셋 마이크를 쓰면 게임 소리가 덜 섞여서 더 잘 알아들어요",sel(DEV.input,v.audio_input_device||DEV.input[0],x=>saveSet({audio_input_device:x}))),
    item("마이크 테스트","버튼을 누르고 3초 동안 말해 보세요",meter,h("button",{class:"btn accent",onclick:test},"테스트 (3초)")),
    h("div",{style:"text-align:right;padding-bottom:8px"},st),
    item("음성 인식 방식","Groq 음성 인식은 웅얼거려도 잘 알아듣고 빨라요 (AI 키의 Groq 키 사용, 무료)",sel([["auto","자동 (추천)"],["groq","Groq만"],["local","내 PC만 (인터넷 없이)"]],v.stt_engine||"auto",x=>saveSet({stt_engine:x}))),
    item("말 끝 기다리는 시간","짧을수록 대답이 빨라요. 말하다 중간에 끊기면 늘리세요",sr,sl),
    item("내 PC 음성 인식 정확도","Groq를 못 쓸 때만. medium은 더 정확하지만 느리고 처음에 1.5GB를 받아요",sel([["small","small (빠름)"],["medium","medium (정확)"]],v.whisper_model||"small",x=>saveSet({whisper_model:x})))));
}
function pgAuto(page){
  const v=SET.values;
  page.appendChild(panel(...SET.meta.auto.map(a=>item(a.name,a.desc,sw(v.auto[a.id],x=>{v.auto[a.id]=x;saveSet({[a.id]:x})})))));
  page.appendChild(panel(item("정기 브리핑","운전 중에 정해 둔 시간마다 연료 · 전략 · 앞뒤 간격",sel([[0,"끄기"],[60,"1분"],[120,"2분"],[300,"5분"],[600,"10분"]],v.voice_auto_briefing_s||0,x=>saveSet({voice_auto_briefing_s:+x})))));
}
async function pgWords(page){
  const v=SET.values;
  const terms=h("textarea",{}); terms.value=(v.glossary_terms||[]).join("\n");
  const fixes=h("textarea",{}); fixes.value=Object.entries(v.glossary_fixes||{}).map(([a,b])=>a+" = "+b).join("\n");
  const parse=()=>{const f={};fixes.value.split("\n").forEach(l=>{const i=l.indexOf("=");if(i>0){const a=l.slice(0,i).trim(),b=l.slice(i+1).trim();if(a&&b)f[a]=b}});
    return {glossary_terms:terms.value.split("\n").map(x=>x.trim()).filter(Boolean),glossary_fixes:f}};
  page.appendChild(h("div",{class:"cols"},
    panel(h("h3",{},"내 단어"),h("p",{class:"hint"},"음성 인식이 미리 알고 듣게 할 말. 한 줄에 하나 (팀원 이름, 코너 이름 등)"),terms,h("div",{style:"height:12px"})),
    panel(h("h3",{},"고쳐 듣기"),h("p",{class:"hint"},"'잘못 들린 말 = 맞는 말' 한 줄에 하나. 예) 카루 셀 = 카루셀"),fixes,h("div",{style:"height:12px"}))));
  page.appendChild(panel(item("비슷하게 들린 말도 단어집 말로 맞추기","추천",sw(v.glossary_fuzzy!==false,x=>saveSet({glossary_fuzzy:x}))),
    item("단어집 저장","내 단어 · 고쳐 듣기를 저장해요",h("button",{class:"btn accent",onclick:()=>saveSet(parse(),"단어집을 저장했어요")},"저장"))));
  const tryIn=h("input",{class:"in",style:"width:300px",value:"세이프티 가 나왔어?"}), out=h("span",{class:"st ok"});
  page.appendChild(panel(item("시험해 보기","저장 전 단어집으로 고쳐 봐요",tryIn,h("button",{class:"btn",onclick:async()=>{const p=parse();const r=await api("/api/glossary_try",{text:tryIn.value,terms:p.glossary_terms,fixes:p.glossary_fixes});
    out.textContent=r.out!==tryIn.value?"→ "+r.out:"그대로 (고칠 것 없음)"}},"고쳐 보기"),out)));
  const list=h("div",{class:"list"},h("div",{},"불러오는 중..."));
  page.appendChild(panel(h("h3",{},"최근에 알아들은 말"),h("p",{class:"hint"},"틀린 게 있으면 눌러서 '고쳐 듣기'에 넣고 = 뒤에 맞는 말을 적으세요"),list,h("div",{style:"height:14px"})));
  try{const r=await api("/api/transcripts");list.innerHTML="";if(!r.rows.length)list.appendChild(h("div",{},"아직 없어요. 질문하면 여기에 쌓여요"));
    r.rows.forEach(x=>list.appendChild(h("div",{onclick:()=>{const t=x.text.split("  →  ")[0];fixes.value+=(fixes.value.trim()?"\n":"")+t+" = ";fixes.focus()}},x.time+"  "+x.text)))}catch(e){}
}
function pgColors(page){
  const v=SET.values, col={...(v.colors||{})}, now=v.colors_now;
  page.appendChild(panel(h("h3",{},"창 색"),...SET.meta.color_roles.map(([k,name,desc])=>{const c=h("input",{type:"color",value:now[k]});
    c.onchange=()=>{col[k]=c.value;now[k]=c.value;saveSet({colors:col},"색을 바꿨어요")};return item(name,desc,c)})));
  const cls={...(v.class_colors||{})};
  const known={GT3:"#ffda59",GTP:"#33ceff",GT4:"#53ff1a"};
  (SET.meta.classes||[]).forEach(([n,c])=>{if(n)known[n]=c&&String(c).startsWith("0x")?"#"+String(c).slice(2).padStart(6,"0"):(c||"#888888")});
  Object.keys(cls).forEach(n=>known[n]=known[n]||"#888888");
  const rows=Object.entries(known).map(([n,ic])=>{const c=h("input",{type:"color",value:cls[n]||ic});
    c.onchange=()=>{cls[n]=c.value;saveSet({class_colors:cls},n+" 색을 바꿨어요")};
    return item(n,cls[n]?"바꾼 색":"iRacing 기본 색",c,cls[n]?h("button",{class:"btn sm",onclick:()=>{delete cls[n];saveSet({class_colors:cls}).then(pgRefresh)}},"되돌리기"):null)});
  const nn=h("input",{class:"in",style:"width:120px",placeholder:"예) LMP2"});
  page.appendChild(panel(h("h3",{},"클래스 색 (멀티 클래스)"),h("p",{class:"hint"},"세션에 들어가 있으면 지금 클래스가 목록에 떠요"),...rows,
    item("클래스 추가","iRacing 클래스 짧은 이름",nn,h("button",{class:"btn sm",onclick:()=>{const n=nn.value.trim();if(!n)return;cls[n]="#888888";saveSet({class_colors:cls}).then(pgRefresh)}},"추가")),
    item("다른 클래스 이름을 클래스 색으로","끄면 왼쪽 색 막대만",sw(v.other_class_text!==false,x=>saveSet({other_class_text:x})))));
  page.appendChild(h("button",{class:"btn",onclick:async()=>{await saveSet({colors:{},class_colors:{}},"색을 기본값으로 되돌렸어요");SET=await api("/api/settings");pgRefresh()}},"색 전부 기본값으로"));
}
function pgCover(page){
  const c=SET.values.cover, url=SET.meta.cover_url;
  const pv=h("div",{class:"preview"});
  const draw=()=>{pv.innerHTML="";for(let i=0;i<6;i++)pv.appendChild(h("div",{style:`position:absolute;left:20px;right:20px;top:${30+i*28}px;height:20px;background:#3C6A99`}));
    if(c.cover_mode==="off"){pv.appendChild(h("div",{style:"position:absolute;inset:0;display:grid;place-items:center;font-weight:700"},"가림막 꺼짐"));return}
    if(c.cover_bg)pv.appendChild(h("div",{style:`position:absolute;inset:0;background:${c.cover_bg_color};opacity:${c.cover_bg_opacity/100}`}));
    const W=384,H=216,bw=W*c.cover_size/100,bh=H*c.cover_size/100,cx=W*c.cover_x/100,cy=H*c.cover_y/100;
    const box=h("div",{style:`position:absolute;left:${cx-bw/2}px;top:${cy-bh/2}px;width:${bw}px;height:${bh}px;outline:1px dashed #ff7500;display:grid;place-items:center`});
    box.appendChild(h("img",{src:url.replace("/cover","/image")+"?v="+Date.now(),style:"max-width:100%;max-height:100%;object-fit:contain"}));pv.appendChild(box)};
  const set=(k,val)=>{c[k]=val;draw();saveSet({[k]:val})};
  const sl=(k,lab,min,max)=>{const [r,l]=slider(c[k],min,max,1,x=>x+"%",x=>set(k,x));r.addEventListener("input",()=>{c[k]=+r.value;draw()});return item(lab,"",r,l)};
  const file=h("input",{type:"file",accept:"image/*",class:"hidden"});
  file.onchange=async()=>{const f=file.files[0];if(!f)return;try{await api("/api/cover_image",await f.arrayBuffer(),f.name);toast("이미지를 바꿨어요");draw()}catch(e){toast("실패: "+e.message)}};
  page.appendChild(panel(h("h3",{},"OBS에 한 번만 넣기"),h("p",{class:"hint"},"OBS → 소스 + → 브라우저 → 아래 주소, 너비 · 높이는 OBS 캔버스 크기(예: 1920×1080). 소스 목록 맨 위에 두면 셋업 화면이 열릴 때만 녹화 · 방송에 가림막이 나와요. 내 모니터에는 안 보여요."),
    item(url,"",h("button",{class:"btn sm",onclick:()=>{navigator.clipboard.writeText(url);toast("주소를 복사했어요")}},"주소 복사"),h("button",{class:"btn sm accent",onclick:()=>{act("cover_test",[5],"5초 동안 OBS에 가림막이 보여요")}},"테스트 (5초)"))));
  page.appendChild(h("div",{class:"cols"},
    panel(item("언제 보일까","",sel([["auto","셋업 화면이 열릴 때 자동"],["always","항상"],["off","끄기"]],c.cover_mode,x=>set("cover_mode",x))),
      item("이미지","",file,h("button",{class:"btn sm accent",onclick:()=>file.click()},"이미지 고르기"),h("button",{class:"btn sm",onclick:async()=>{await api("/api/cover_default",{});toast("기본 이미지");draw()}},"기본 이미지")),
      sl("cover_size","크기 (화면 %) · 비율 유지",10,100),sl("cover_x","가로 위치",0,100),sl("cover_y","세로 위치",0,100),
      item("이미지 뒤 전체 배경","",sw(c.cover_bg,x=>set("cover_bg",x))),
      item("배경색","",(()=>{const i=h("input",{type:"color",value:c.cover_bg_color});i.onchange=()=>set("cover_bg_color",i.value);return i})()),
      sl("cover_bg_opacity","배경 불투명도",10,100)),
    panel(h("h3",{},"미리보기 (녹화 화면 16:9)"),h("div",{style:"padding:8px 0"},pv),h("p",{class:"hint"},"파란 바탕 = 원래 셋업 화면. 가림막이 덮는 부분을 확인하세요."))));
  draw();
}
function pgTools(page){
  const T=[["team","팀 모드","방 만들기 · 참가 (Radmin · Hamachi)"],["save_results","레이스 결과 저장","평균 랩타임 포함"],["cover_toggle","가림막 켜기/끄기","OBS 가림막을 지금 바로"],
    ["mute","음성 끄기/켜기","엔지니어 목소리"],["refresh","화면 새로고침","창이 비어 보이거나 깨져 보일 때"],["check_update","업데이트 확인","새 버전이 있으면 알려 줘요"],
    ["diag","진단 기록 열기","느리거나 화면이 이상할 때"],["settings","예전 설정 창","혹시 필요할 때만"],["quit","프로그램 종료","오버레이와 엔지니어를 모두 끔"]];
  page.appendChild(h("div",{class:"tiles"},...T.filter(t=>!(t[0]==="settings"&&SET.meta.lang==="en")).map(([a,n,d])=>h("button",{class:"tile"+(a==="quit"?" danger":""),onclick:()=>{if(a==="quit"){if(!confirm("프로그램을 종료할까요? (오버레이 · 엔지니어 · 이 창 모두 꺼져요)"))return;QUITTING=true}act(a,[],a==="quit"?"종료했어요":"실행했어요")}},h("b",{},n),h("span",{},d)))));
  const v=SET.values;
  page.appendChild(panel(item("언어 · Language","한국어 / English (바꾸면 프로그램이 다시 켜져요 · the program restarts)",
      sel([["ko","한국어"],["en","English"]],SET.meta.lang||"ko",x=>{if(x===(SET.meta.lang||"ko"))return;
        if(confirm("프로그램을 다시 켜서 언어를 바꿀까요?\nRestart the program to change the language?"))setLang(x);else pgRefresh()})),
    item("켤 때 업데이트 확인","",sw(v.check_updates!==false,x=>saveSet({check_updates:x}))),
    item("콘솔 창 (검은 창) 보이기","문제 확인할 때만 켜세요. 꺼져 있어도 기록은 data\\console_log.txt에 남아요",sw(!!v.show_console,x=>saveSet({show_console:x})))));
}
function pgRefresh(){render()}

/* ---------- 공통 ---------- */
function render(){
  if(!SET||!ST)return;
  if(OV.some(o=>o[0]===CUR))ovPage(CUR); else setPage(CUR);
}
function updateTop(){
  $("#ver").textContent="v"+ST.version+" · 설정";
  const dot=$("#dot");
  if(ST.connected){dot.className="dot ok";$("#conn").textContent="iRacing 연결됨"+(ST.track?" · "+ST.track:"")+(ST.session?" · "+ST.session:"")}
  else{dot.className="dot wait";$("#conn").textContent="iRacing 기다리는 중"}
  updateDots();
}

const WDONE={};
function showWelcome(){
  const steps=[
    ["place","오버레이 위치 잡기","누르면 이동 모드가 돼요. 오버레이를 끌어서 옮기고, 다 되면 왼쪽 '모니터에 배치'를 한 번 더 눌러 끝내요",
      "지금 배치하기",async()=>{const r=await api("/api/overlay",{action:"move_all"});ST.overlays=r.overlays;updateDots();toast("이동 모드: 오버레이를 끌어서 옮기세요")}],
    ["ai","AI 키 넣기","질문에 대답하려면 AI 키가 하나는 있어야 해요 (Groq 무료)","AI 키로",()=>go("ai")],
    ["voice","목소리 · 볼륨 확인","미리듣기로 소리가 잘 나오는지, 어느 스피커로 나오는지 확인","목소리로",()=>go("voice")],
    ["hotkeys","단축키 · 휠 버튼","질문 F5, 오버레이 F6. 휠 버튼에 연결해 두면 운전 중에 편해요","단축키로",()=>go("hotkeys")],
    ["content","오버레이에 보일 것 고르기","각 오버레이의 '내용' · '보이기' 탭에서 보고 싶은 것만 남겨요 (스탠딩은 기본으로 꺼져 있어요)","엔지니어 창으로",()=>go("fuel")]];
  if(SET.has_key)WDONE.ai=true;
  const box=$("#wSteps");box.innerHTML="";
  steps.forEach(([id,t,d,b,fn],i)=>box.appendChild(h("div",{class:"step"+(WDONE[id]?" done":""),id:"ws-"+id},
    h("div",{class:"num"},WDONE[id]?"✓":String(i+1)),h("div",{class:"t"},h("b",{},t),h("span",{},d)),
    h("button",{class:"btn",onclick:async()=>{WDONE[id]=true;$("#ws-"+id).classList.add("done");$("#ws-"+id+" .num").textContent="✓";
      try{await fn()}catch(e){toast("실패: "+e.message)}
      if(id!=="place")$("#welcome").classList.remove("show")}},b))));
  $("#welcome").classList.add("show");
}
function mdLite(t){            /* 릴리스 노트(간단한 마크다운) → HTML */
  const esc=x=>x.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
  const inl=x=>esc(x).replace(/\*\*(.+?)\*\*/g,"<b>$1</b>").replace(/`(.+?)`/g,"<code>$1</code>");
  let out="",open=0;
  for(const raw of t.split("\n")){const l=raw.replace(/\s+$/,"");const ind=raw.match(/^\s*/)[0].length;
    if(/^###\s/.test(l)){if(open){out+="</ul>".repeat(open);open=0}out+="<h4>"+inl(l.replace(/^###\s*/,""))+"</h4>";continue}
    const m=l.match(/^\s*-\s+(.*)$/);
    if(m){const lvl=ind>=2?2:1;while(open<lvl){out+="<ul>";open++}while(open>lvl){out+="</ul>";open--}out+="<li>"+inl(m[1])+"</li>";continue}
    if(open){out+="</ul>".repeat(open);open=0}
    if(l.trim())out+="<p>"+inl(l)+"</p>"}
  return out+"</ul>".repeat(open)}
function showNews(n,then){
  $("#newsTitle").textContent=n.title; $("#newsTag").textContent="업데이트 완료 · v"+n.version+" 에서 바뀐 것";
  $("#newsBody").innerHTML=mdLite(n.body); $("#news").classList.add("show");
  $("#newsOk").onclick=async()=>{$("#news").classList.remove("show");try{await api("/api/settings",{seen_version:n.version});SET.values.seen_version=n.version}catch(e){}if(then)then()}}
async function setLang(l,then){
  const cur=SET.meta.lang||"ko";
  try{await api("/api/settings",{language:l});SET.values.language=l}catch(e){toast("Failed: "+e.message);return}
  if(l===cur){$("#langbox").classList.remove("show");if(then)then();return}
  $("#langbox").classList.add("show");$("#langMsg").style.display="block";$("#langKo").disabled=$("#langEn").disabled=true;
  QUITTING=true;await act("restart",[])}
function showLang(then){$("#langbox").classList.add("show");$("#langKo").onclick=()=>setLang("ko",then);$("#langEn").onclick=()=>setLang("en",then)}
$("#wLater").onclick=()=>$("#welcome").classList.remove("show");
$("#wDone").onclick=async()=>{$("#welcome").classList.remove("show");try{await api("/api/settings",{welcome_v05_done:true});SET.values.welcome_v05_done=true}catch(e){}};
let lastStates="";
async function poll(){
  try{ST=await api("/api/state");$("#offline").classList.remove("show");
    if(!SET){SET=await api("/api/settings");buildNav();lastStates=JSON.stringify(ST.overlays);const want=location.hash.slice(1);
      go(want&&([...OV.map(o=>o[0]),...PAGES.map(p=>p[0])].includes(want))?want:(SET.has_key?"fuel":"ai"));
      const afterNews=()=>{if(!SET.values.welcome_v05_done)showWelcome()};
      const afterLang=()=>{if(SET.meta.whats_new)showNews(SET.meta.whats_new,afterNews); else afterNews()};
      if(!SET.values.language)showLang(afterLang); else afterLang()}
    updateTop();
    const sig=JSON.stringify(ST.overlays); if(sig!==lastStates){lastStates=sig;if(OV.some(o=>o[0]===CUR)&&!document.activeElement?.matches("input,select,textarea"))ovPage(CUR)}
  }catch(e){$("#offline").classList.add("show")}
}
poll(); setInterval(poll,1000);
/* 이 창이 프로그램 본체: 닫을 때 한 번 더 물어보고, 닫으면 프로그램(오버레이 · 엔지니어)도 같이 끝남 */
let QUITTING=false;
const NATIVE=new URLSearchParams(location.search).has("native");   // 전용 창: 닫을 때 창이 직접 '종료할까요?' 물어봄
window.addEventListener("beforeunload",e=>{if(NATIVE||QUITTING||$("#offline").classList.contains("show"))return;e.preventDefault();e.returnValue="설정 창을 닫으면 오버레이와 엔지니어도 같이 꺼져요."});
window.addEventListener("pagehide",()=>{if(!QUITTING&&!NATIVE)navigator.sendBeacon("/api/closing?t="+TOKEN)});
</script>
</body>
</html>
"""
