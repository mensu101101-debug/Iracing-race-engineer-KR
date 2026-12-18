# -*- coding: utf-8 -*-
"""설정 패널 화면 (HTML 한 장). 인터넷 없이 동작하도록 글꼴·아이콘은 모두 이 안에 있음."""

PAGE = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Race Engineer KR · 설정</title>
<style>
:root{
  --bg:#0b0d10; --side:#0f1216; --card:#151a20; --card2:#1a2028; --line:#242b35; --line2:#2e3743;
  --text:#e9edf2; --muted:#8a94a3; --dim:#5d6672; --accent:#ff7500; --accent2:#ffa24d;
  --good:#2fd07a; --warn:#ffc233; --bad:#ff4d4d; --blue:#4aa3ff;
  --r:14px;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--text);
  font-family:"Pretendard","Segoe UI Variable Text","Segoe UI","Malgun Gothic",sans-serif;font-size:14px;
  -webkit-font-smoothing:antialiased}
body{display:flex;overflow:hidden;
  background:radial-gradient(1200px 600px at 85% -10%,rgba(255,117,0,.10),transparent 60%),
             radial-gradient(900px 500px at -10% 110%,rgba(74,163,255,.06),transparent 60%),var(--bg)}
button{font:inherit;color:inherit}
::-webkit-scrollbar{width:10px}::-webkit-scrollbar-thumb{background:#262d37;border-radius:10px;border:3px solid var(--bg)}

/* 왼쪽 메뉴 */
.side{width:232px;flex:none;background:linear-gradient(180deg,#10141a,#0c0f13);border-right:1px solid var(--line);
  display:flex;flex-direction:column;padding:22px 14px}
.brand{display:flex;gap:11px;align-items:center;padding:0 8px 22px}
.logo{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,#ff8a1f,#e55a00);
  display:grid;place-items:center;box-shadow:0 6px 22px rgba(255,117,0,.35)}
.brand b{display:block;font-size:15px;letter-spacing:.2px}
.brand small{color:var(--muted);font-size:11.5px}
.nav{display:flex;flex-direction:column;gap:4px}
.nav button{all:unset;cursor:pointer;display:flex;align-items:center;gap:11px;padding:11px 12px;border-radius:10px;
  color:var(--muted);font-weight:600;transition:.15s}
.nav button svg{width:18px;height:18px;opacity:.85}
.nav button:hover{background:#151a21;color:var(--text)}
.nav button.on{background:linear-gradient(90deg,rgba(255,117,0,.18),rgba(255,117,0,.04));color:#fff;
  box-shadow:inset 3px 0 0 var(--accent)}
.side .foot{margin-top:auto;padding:12px 8px 0;color:var(--dim);font-size:11.5px;line-height:1.6}

/* 본문 */
main{flex:1;overflow:auto;padding:26px 34px 40px}
.top{display:flex;align-items:center;gap:14px;margin-bottom:22px}
.top h1{font-size:22px;margin:0;font-weight:750;letter-spacing:-.2px}
.top .sub{color:var(--muted);margin-top:3px;font-size:13px}
.chip{margin-left:auto;display:flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);
  padding:8px 13px;border-radius:999px;font-size:12.5px;color:var(--muted);white-space:nowrap}
.dot{width:8px;height:8px;border-radius:50%;background:var(--dim)}
.dot.ok{background:var(--good);box-shadow:0 0 10px var(--good)}
.dot.wait{background:var(--warn)}
.sec{display:none;animation:fade .2s ease}
.sec.on{display:block}
@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.h2{display:flex;align-items:baseline;gap:10px;margin:4px 0 14px}
.h2 h2{font-size:15px;margin:0;font-weight:700}
.h2 p{margin:0;color:var(--muted);font-size:12.5px}

/* 오버레이 카드 */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px}
.card{background:linear-gradient(180deg,var(--card2),var(--card));border:1px solid var(--line);border-radius:var(--r);
  padding:16px;position:relative;transition:.18s}
.card:hover{border-color:var(--line2);transform:translateY(-1px)}
.card.st-on{border-color:rgba(47,208,122,.45);box-shadow:0 0 0 1px rgba(47,208,122,.12),0 10px 30px rgba(0,0,0,.25)}
.card.st-move{border-color:rgba(255,117,0,.7);box-shadow:0 0 0 1px rgba(255,117,0,.2),0 10px 30px rgba(255,117,0,.12)}
.ov-head{display:flex;gap:12px;align-items:center}
.ico{width:42px;height:42px;border-radius:12px;display:grid;place-items:center;background:#202833;flex:none}
.ico svg{width:22px;height:22px}
.card.st-on .ico{background:rgba(47,208,122,.14)}
.card.st-move .ico{background:rgba(255,117,0,.16)}
.ov-head b{display:block;font-size:15px}
.ov-head span{color:var(--muted);font-size:12px}
.seg{display:flex;background:#0f1318;border:1px solid var(--line);border-radius:10px;padding:3px;margin:16px 0 12px}
.seg div{flex:1;text-align:center;font-size:12px;padding:6px 0;border-radius:7px;color:var(--dim);font-weight:600;transition:.15s}
.seg .a-off.cur{background:#262d37;color:#c9d1db}
.seg .a-on.cur{background:rgba(47,208,122,.18);color:var(--good)}
.seg .a-move.cur{background:rgba(255,117,0,.2);color:var(--accent2)}
.big{width:100%;border:0;border-radius:10px;padding:11px 0;font-weight:700;cursor:pointer;transition:.15s;
  background:#232b35;color:#fff}
.big:hover{filter:brightness(1.15)}
.big:active{transform:scale(.985)}
.big.go{background:linear-gradient(135deg,#ff8a1f,#e85d00);box-shadow:0 6px 18px rgba(255,117,0,.28)}
.big.ok{background:linear-gradient(135deg,#33d17f,#1fa25c)}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.btn{border:1px solid var(--line2);background:#171d24;border-radius:10px;padding:10px 14px;cursor:pointer;font-weight:600;
  transition:.15s}
.btn:hover{border-color:#3a4554;background:#1c232c}
.btn.accent{border-color:transparent;background:linear-gradient(135deg,#ff8a1f,#e85d00)}
.btn.danger:hover{border-color:var(--bad);color:#ffb3b3}
.tip{background:rgba(74,163,255,.07);border:1px solid rgba(74,163,255,.22);color:#b9d8ff;border-radius:12px;
  padding:11px 14px;font-size:12.5px;line-height:1.6;margin-top:16px}
kbd{background:#202833;border:1px solid var(--line2);border-bottom-width:2px;border-radius:6px;padding:1px 6px;font-size:11.5px;
  color:#fff;font-family:inherit}

/* 설정 블록 */
.panel{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:6px 18px;margin-bottom:16px}
.item{display:flex;align-items:center;gap:16px;padding:14px 0;border-bottom:1px solid var(--line)}
.item:last-child{border-bottom:0}
.item .t{flex:1;min-width:0}
.item .t b{display:block;font-size:14px;font-weight:650}
.item .t span{display:block;color:var(--muted);font-size:12.5px;margin-top:3px;line-height:1.5}
.sw{position:relative;width:44px;height:25px;flex:none;cursor:pointer}
.sw input{display:none}
.sw i{position:absolute;inset:0;border-radius:99px;background:#2a323d;transition:.18s}
.sw i:after{content:"";position:absolute;left:3px;top:3px;width:19px;height:19px;border-radius:50%;background:#cfd6df;
  transition:.18s;box-shadow:0 2px 6px rgba(0,0,0,.35)}
.sw input:checked+i{background:var(--accent)}
.sw input:checked+i:after{transform:translateX(19px);background:#fff}
.chips{display:flex;flex-wrap:wrap;gap:8px;padding:14px 0}
.chipb{border:1px solid var(--line2);background:#121820;color:var(--muted);border-radius:999px;padding:8px 14px;cursor:pointer;
  font-weight:600;font-size:13px;transition:.15s;user-select:none}
.chipb.on{background:rgba(255,117,0,.15);border-color:rgba(255,117,0,.6);color:#fff}
.chipb.on:before{content:"✓ ";color:var(--accent2)}
input[type=range]{-webkit-appearance:none;width:240px;height:6px;border-radius:9px;background:#28303b;outline:none}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:#fff;
  border:4px solid var(--accent);cursor:pointer}
select{background:#121820;color:var(--text);border:1px solid var(--line2);border-radius:9px;padding:8px 10px;font:inherit}
.val{min-width:46px;text-align:right;color:var(--accent2);font-weight:700}
.lic{display:inline-flex;gap:6px;margin-top:8px}
.lic em{font-style:normal;font-size:11.5px;font-weight:800;padding:2px 7px;border-radius:5px}
.preview{display:flex;gap:22px;align-items:center;padding:16px 0}
.preview svg{flex:none}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}
.tile{all:unset;cursor:pointer;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 15px;
  transition:.15s;display:flex;gap:12px;align-items:flex-start}
.tile:hover{border-color:#3a4554;background:#181e26}
.tile.danger:hover{border-color:var(--bad)}
.tile svg{width:20px;height:20px;flex:none;margin-top:1px;opacity:.9}
.tile b{display:block;font-size:13.5px}
.tile span{display:block;color:var(--muted);font-size:12px;margin-top:3px;line-height:1.45}
.toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);opacity:0;background:#1d242d;
  border:1px solid var(--line2);padding:10px 16px;border-radius:10px;font-size:13px;transition:.22s;pointer-events:none;
  box-shadow:0 10px 30px rgba(0,0,0,.4)}
.toast.show{opacity:1;transform:translateX(-50%)}
.offline{position:fixed;inset:0;background:rgba(8,10,13,.82);display:none;place-items:center;z-index:5;backdrop-filter:blur(3px)}
.offline.show{display:grid}
.offline div{background:var(--card);border:1px solid var(--line2);border-radius:16px;padding:26px 30px;text-align:center;max-width:420px}
.offline b{font-size:16px}.offline p{color:var(--muted);line-height:1.6}
</style>
</head>
<body>
<aside class="side">
  <div class="brand">
    <div class="logo"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#fff" stroke-width="2.2"
      stroke-linecap="round" stroke-linejoin="round"><path d="M4 18a8 8 0 1 1 16 0"/><path d="M12 18l4.5-6"/><circle cx="12" cy="18" r="1.2" fill="#fff"/></svg></div>
    <div><b>Race Engineer KR</b><small id="ver">설정 패널</small></div>
  </div>
  <nav class="nav" id="nav">
    <button data-s="overlays" class="on"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="8" height="7" rx="2"/><rect x="13" y="4" width="8" height="11" rx="2"/><rect x="3" y="13" width="8" height="7" rx="2"/></svg>오버레이</button>
    <button data-s="layout"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 6h16M4 12h16M4 18h10"/></svg>구성</button>
    <button data-s="spotter"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="7" width="6" height="10" rx="1.5"/><rect x="2" y="4" width="4" height="8" rx="1"/><rect x="18" y="10" width="4" height="8" rx="1"/></svg>스포터</button>
    <button data-s="voice"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"/></svg>자동 음성</button>
    <button data-s="more"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>고급 설정</button>
  </nav>
  <div class="foot">제작 서민수 · TRL Racing<br>Discord @chiyokokutsuki<br>iRacing Minsoo Seo</div>
</aside>

<main>
  <div class="top">
    <div><h1 id="title">오버레이</h1><div class="sub" id="subtitle">버튼을 누를 때마다 꺼짐 → 켜짐 → 이동 모드 → 꺼짐</div></div>
    <div class="chip"><span class="dot" id="dot"></span><span id="conn">연결 확인 중</span></div>
  </div>

  <section class="sec on" id="s-overlays">
    <div class="grid" id="cards"></div>
    <div class="row" style="margin-top:16px">
      <button class="btn accent" id="moveAll">켜진 창 전부 이동 모드</button>
      <button class="btn" data-act="refresh">화면 새로고침</button>
    </div>
    <div class="tip"><b>켜짐</b>: 게임 위에 보이고 클릭은 게임으로 그대로 통과해요. 실수로 눌러도 iRacing 포커스를 안 뺏어요.<br>
      <b>이동 모드</b>: 주황 테두리가 생기고 끌어서 옮기거나 오른쪽 아래 ◢로 크기를 바꿀 수 있어요. 다 옮기면 한 번 더 눌러 끝내세요.<br>
      단축키: 이 패널 열기 <kbd id="hkPanel">F20</kbd> · 이동 모드 켜기/끄기 <kbd id="hkMove">F21</kbd> (고급 설정 → 단축키에서 바꾸기, 휠 버튼도 가능)</div>
  </section>

  <section class="sec" id="s-layout">
    <div class="h2"><h2>Relative 열</h2><p>누르면 보임/숨김</p></div>
    <div class="panel"><div class="chips" id="cols"></div>
      <div class="item"><div class="t"><b>라이선스 SR 색</b><span>라이선스 칸을 등급 색으로 칠해요 (iRacing과 같은 색)</span>
        <div class="lic"><em style="background:#D9342B;color:#fff">R</em><em style="background:#F07F1A">D</em><em style="background:#F2C21B">C</em><em style="background:#2FA84F;color:#fff">B</em><em style="background:#1F73D9;color:#fff">A</em><em style="background:#1C1C1C;color:#fff;border:1px solid #333">P</em></div></div>
        <label class="sw"><input type="checkbox" data-cfg="sr_colors"><i></i></label></div>
    </div>
    <div class="h2"><h2>연료 계산기 줄</h2><p>필요한 것만 남기면 창이 작아져요</p></div>
    <div class="panel"><div class="chips" id="rows"></div></div>
    <div class="h2"><h2>모든 오버레이</h2></div>
    <div class="panel">
      <div class="item"><div class="t"><b>투명도</b><span>낮을수록 게임이 더 비쳐 보여요</span></div>
        <input type="range" min="30" max="100" step="1" id="alpha"><span class="val" id="alphaV"></span></div>
    </div>
  </section>

  <section class="sec" id="s-spotter">
    <div class="panel">
      <div class="preview">
        <svg width="210" height="190" viewBox="0 0 210 190" font-family="Malgun Gothic,Segoe UI,sans-serif">
          <rect x="1" y="1" width="208" height="188" rx="10" fill="#111" stroke="#ff7500" stroke-width="2"/>
          <rect x="6" y="10" width="5" height="170" rx="2" fill="#ff3b30"/>
          <g stroke="#222"><path d="M40 40h130M40 70h130M40 100h130M40 130h130M40 160h130"/></g>
          <rect x="94" y="78" width="22" height="40" rx="3" fill="#ff7500"/>
          <rect x="58" y="90" width="22" height="40" rx="3" fill="#ff3b30"/>
          <text x="69" y="114" font-size="10" text-anchor="middle" font-weight="700">21</text>
          <text x="54" y="108" font-size="11" fill="#ff3b30" text-anchor="end" font-weight="700">2.2m</text>
          <text x="54" y="122" font-size="11" fill="#ff3b30" text-anchor="end" font-weight="700">겹침</text>
          <rect x="130" y="40" width="22" height="40" rx="3" fill="#ffc233"/>
          <text x="141" y="64" font-size="10" text-anchor="middle" font-weight="700">8</text>
          <text x="157" y="56" font-size="11" fill="#ffc233" font-weight="700">앞</text>
          <text x="157" y="70" font-size="11" fill="#ffc233" font-weight="700">0.7m</text>
        </svg>
        <div class="t" style="line-height:1.75;color:var(--muted);font-size:13px">
          <b style="color:var(--text);font-size:14px">옆 차와 몇 미터인지 보여 줘요</b><br>
          가운데 주황 = 내 차. 1칸 = 1 m 비율이라 거리가 바로 보여요.<br>
          <span style="color:#ff6b62">빨강</span> 옆에 겹쳐 있음 (몇 m 겹쳤는지) ·
          <span style="color:#ffc233">노랑</span> 막 벗어남 (앞/뒤 몇 m)<br>
          창 가장자리 세로 막대로 눈 끝에서도 알 수 있어요. 같은 줄 앞·뒤 차는 회색.</div>
      </div>
      <div class="item"><div class="t"><b>아무도 가까이 없으면 숨기기</b><span>옆이나 바로 앞뒤(10 m)에 차가 없으면 투명해져요. 이동 모드에서는 항상 보여요</span></div>
        <label class="sw"><input type="checkbox" data-cfg="spotter_autohide"><i></i></label></div>
    </div>
    <div class="tip">iRacing은 옆 차가 '있는지'만 알려 주고 거리는 안 줘요. 그래서 차마다 트랙 위 위치로 앞뒤 거리를 계산하고,
      옆 신호와 합쳐서 그려요. 옆으로 얼마나 떨어졌는지는 알 수 없어요.</div>
  </section>

  <section class="sec" id="s-voice">
    <div class="panel" id="autos"></div>
    <div class="panel">
      <div class="item"><div class="t"><b>정기 브리핑</b><span>운전 중에 정해 둔 시간마다 연료·전략·앞뒤 간격을 말해요</span></div>
        <select id="brief"><option value="0">끄기</option><option value="60">1분</option><option value="120">2분</option>
          <option value="300">5분</option><option value="600">10분</option></select></div>
    </div>
  </section>

  <section class="sec" id="s-more">
    <div class="h2"><h2>설정</h2><p>아래 항목은 예전 설정 창으로 열려요 (다음 버전에서 이 패널로 옮길 예정)</p></div>
    <div class="tiles" id="tiles"></div>
    <div class="h2" style="margin-top:22px"><h2>도구</h2></div>
    <div class="tiles" id="tools"></div>
    <div class="panel" style="margin-top:16px">
      <div class="item"><div class="t"><b>프로그램을 켤 때 이 패널 열기</b><span>끄면 단축키나 프로그램을 한 번 더 실행해서 열어요</span></div>
        <label class="sw"><input type="checkbox" data-cfg="panel_on_start"><i></i></label></div>
    </div>
  </section>
</main>

<div class="toast" id="toast"></div>
<div class="offline" id="offline"><div><b>프로그램이 꺼져 있어요</b><p>iRacing Race Engineer KR을 다시 실행하면 자동으로 연결돼요.<br>이 창은 닫아도 돼요.</p></div></div>

<script>
const TOKEN="__TOKEN__";
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let S=null, built=false, busy={};
const TITLES={overlays:["오버레이","버튼을 누를 때마다 꺼짐 → 켜짐 → 이동 모드 → 꺼짐"],layout:["구성","오버레이에 보일 것을 골라요"],
  spotter:["스포터","옆 차 · 앞뒤 차 거리"],voice:["자동 음성","물어보지 않아도 엔지니어가 말할 것"],more:["고급 설정","AI 키 · 목소리 · 단축키 · 마이크 등"]};
const ICONS={
 fuel:'<svg viewBox="0 0 24 24" fill="none" stroke="#ff9a3d" stroke-width="2"><path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/></svg>',
 relative:'<svg viewBox="0 0 24 24" fill="none" stroke="#7cc0ff" stroke-width="2"><path d="M4 6h16M4 12h16M4 18h16"/><rect x="2" y="10" width="20" height="4" rx="1" stroke="#ff9a3d"/></svg>',
 radio:'<svg viewBox="0 0 24 24" fill="none" stroke="#9be7b4" stroke-width="2"><path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"/></svg>',
 spotter:'<svg viewBox="0 0 24 24" fill="none" stroke="#ffc233" stroke-width="2"><rect x="9" y="7" width="6" height="10" rx="1.5" stroke="#ff9a3d"/><rect x="2" y="4" width="4" height="8" rx="1"/><rect x="18" y="10" width="4" height="8" rx="1"/></svg>'};
const NEXT={off:["켜기","go"],on:["이동 모드로","" ],move:["이동 끝 · 끄기","ok"]};

async function api(path, body){
  const o = body===undefined ? {} : {method:"POST",headers:{"Content-Type":"application/json","X-Panel-Token":TOKEN},body:JSON.stringify(body)};
  const r = await fetch(path, o);
  const j = await r.json();
  if(!r.ok) throw new Error(j.error||r.status);
  return j;
}
function toast(t){const e=$("#toast");e.textContent=t;e.classList.add("show");clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove("show"),1800)}

$$("#nav button").forEach(b=>b.onclick=()=>{
  $$("#nav button").forEach(x=>x.classList.toggle("on",x===b));
  $$(".sec").forEach(s=>s.classList.toggle("on",s.id==="s-"+b.dataset.s));
  $("#title").textContent=TITLES[b.dataset.s][0]; $("#subtitle").textContent=TITLES[b.dataset.s][1];
});

function renderCards(list){
  const box=$("#cards");
  list.forEach(o=>{
    let c=box.querySelector(`[data-id="${o.id}"]`);
    if(!c){
      c=document.createElement("div"); c.className="card"; c.dataset.id=o.id;
      c.innerHTML=`<div class="ov-head"><div class="ico">${ICONS[o.id]||ICONS.fuel}</div><div><b>${o.name}</b><span>${o.desc||""}</span></div></div>
        <div class="seg"><div class="a-off">꺼짐</div><div class="a-on">켜짐</div><div class="a-move">이동 모드</div></div>
        <button class="big"></button>`;
      c.querySelector(".big").onclick=async()=>{
        try{const r=await api("/api/overlay",{id:o.id,action:"cycle"}); renderCards(r.overlays);
          const n=r.overlays.find(x=>x.id===o.id); toast(`${o.name}: ${n.label}`);}catch(e){toast("실패: "+e.message)}
      };
      box.appendChild(c);
    }
    c.className="card st-"+o.state;
    c.querySelectorAll(".seg div").forEach(d=>d.classList.toggle("cur",d.classList.contains("a-"+o.state)));
    const b=c.querySelector(".big"); b.textContent=NEXT[o.state][0]; b.className="big "+NEXT[o.state][1];
  });
  const anyMove=list.some(o=>o.state==="move");
  $("#moveAll").textContent=anyMove?"이동 모드 끝내기 (전체)":"켜진 창 전부 이동 모드";
}

function chips(el, meta, chosen, key){
  el.innerHTML="";
  meta.forEach(m=>{
    const b=document.createElement("div"); b.className="chipb"+(chosen.includes(m.id)?" on":""); b.textContent=m.name;
    b.onclick=async()=>{
      b.classList.toggle("on");
      const val=[...el.children].filter(x=>x.classList.contains("on")).map((x,i)=>meta[[...el.children].indexOf(x)].id);
      if(!val.length){b.classList.add("on");toast("하나는 남겨야 해요");return}
      try{await api("/api/config",{[key]:val}); toast("적용했어요")}catch(e){toast("실패: "+e.message)}
    };
    el.appendChild(b);
  });
}

function build(){
  const c=S.config, m=S.meta;
  chips($("#cols"), m.columns, c.relative_columns, "relative_columns");
  chips($("#rows"), m.fuel_rows, c.fuel_rows, "fuel_rows");
  const autos=$("#autos"); autos.innerHTML="";
  m.auto.forEach(a=>{
    const d=document.createElement("div"); d.className="item";
    d.innerHTML=`<div class="t"><b>${a.name}</b><span>${a.desc}</span></div><label class="sw"><input type="checkbox" data-cfg="${a.id}"><i></i></label>`;
    autos.appendChild(d);
  });
  $$("[data-cfg]").forEach(inp=>inp.onchange=async()=>{
    busy[inp.dataset.cfg]=Date.now();
    try{await api("/api/config",{[inp.dataset.cfg]:inp.checked}); toast(inp.checked?"켰어요":"껐어요")}catch(e){toast("실패: "+e.message)}
  });
  const al=$("#alpha");
  al.oninput=()=>{$("#alphaV").textContent=al.value+"%"; busy.alpha=Date.now()};
  al.onchange=async()=>{busy.alpha=Date.now(); try{await api("/api/config",{overlay_alpha:al.value/100})}catch(e){toast("실패")}};
  $("#brief").onchange=async e=>{busy.brief=Date.now(); try{await api("/api/config",{voice_auto_briefing_s:+e.target.value}); toast("적용했어요")}catch(_){toast("실패")}};
  const T=[["ai","AI 키","Groq · Gemini · Claude · ChatGPT 키와 테스트","M12 2l3 7h7l-5.5 4.5 2 7L12 16l-6.5 4.5 2-7L2 9h7z"],
    ["sound","소리 · 목소리","목소리 엔진, 스피커, 무전 효과","M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"],
    ["hotkey","단축키 · 휠 버튼","질문, 브리핑, 패널 열기, 이동 모드","M3 7h18v10H3zM7 11h2M11 11h2M15 11h2M8 14h8"],
    ["mic","마이크","음성 인식 방식, 말 끝 기다리는 시간","M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3"],
    ["words","단어집","레이스 용어 · 잘못 알아듣는 말 고치기","M4 5h16v14H4zM8 9h8M8 13h5"],
    ["colors","오버레이 색","강조색 · 클래스 색 · 백마커 색","M12 3a9 9 0 1 0 0 18c1 0 2-1 2-2s-1-2 0-3 3-1 5-1a4 4 0 0 0 4-4 9 9 0 0 0-11-8z"],
    ["cover","셋업 가림막 (OBS)","방송 중 셋업 화면 가리기","M3 5h18v12H3zM8 21h8"]];
  $("#tiles").innerHTML=T.map(t=>`<button class="tile" data-tab="${t[0]}"><svg viewBox="0 0 24 24" fill="none" stroke="#ff9a3d" stroke-width="2"><path d="${t[3]}"/></svg><div><b>${t[1]}</b><span>${t[2]}</span></div></button>`).join("");
  $$("#tiles .tile").forEach(b=>b.onclick=()=>act("settings",[b.dataset.tab],"설정 창을 열었어요"));
  const TO=[["team","팀 모드","방 만들기 · 참가 (Radmin · Hamachi)"],["save_results","레이스 결과 저장","평균 랩타임 포함"],
    ["cover_toggle","가림막 켜기/끄기","OBS 가림막을 지금 바로"],["mute","음성 끄기/켜기","엔지니어 목소리"],
    ["check_update","업데이트 확인","새 버전이 있으면 알려 줘요"],["diag","진단 기록 열기","느리거나 화면이 이상할 때"],
    ["quit","프로그램 종료","오버레이와 엔지니어를 모두 끔"]];
  $("#tools").innerHTML=TO.map(t=>`<button class="tile${t[0]==="quit"?" danger":""}" data-a="${t[0]}"><svg viewBox="0 0 24 24" fill="none" stroke="#8fa0b3" stroke-width="2"><circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/></svg><div><b>${t[1]}</b><span>${t[2]}</span></div></button>`).join("");
  $$("#tools .tile").forEach(b=>b.onclick=()=>{
    if(b.dataset.a==="quit" && !confirm("프로그램을 종료할까요?")) return;
    act(b.dataset.a,[], b.dataset.a==="quit"?"종료했어요":"실행했어요");
  });
  built=true;
}
async function act(name,args,msg){try{await api("/api/action",{name,args});toast(msg)}catch(e){toast("실패: "+e.message)}}
$$("[data-act]").forEach(b=>b.onclick=()=>act(b.dataset.act,[],"새로고침했어요"));
$("#moveAll").onclick=async()=>{try{const r=await api("/api/overlay",{action:"move_all"});renderCards(r.overlays)}catch(e){toast("실패")}};

function update(){
  const c=S.config;
  $("#ver").textContent="v"+S.version+" · 설정 패널";
  const dot=$("#dot");
  if(S.connected){dot.className="dot ok"; $("#conn").textContent="iRacing 연결됨"+(S.track?" · "+S.track:"")+(S.session?" · "+S.session:"")}
  else{dot.className="dot wait"; $("#conn").textContent="iRacing 기다리는 중"}
  renderCards(S.overlays);
  const now=Date.now();
  $$("[data-cfg]").forEach(inp=>{const k=inp.dataset.cfg; if(now-(busy[k]||0)<2500)return;
    const v=k in c.auto?c.auto[k]:c[k]; inp.checked=!!v});
  if(now-(busy.alpha||0)>2500){$("#alpha").value=Math.round(c.overlay_alpha*100); $("#alphaV").textContent=Math.round(c.overlay_alpha*100)+"%"}
  if(now-(busy.brief||0)>2500){const sel=$("#brief"); const v=String(c.voice_auto_briefing_s);
    if(![...sel.options].some(o=>o.value===v)){const o=document.createElement("option");o.value=v;o.textContent=v+"초";sel.appendChild(o)} sel.value=v}
  const hk=c.hotkeys||{}; $("#hkPanel").textContent=(hk.panel||"없음").toUpperCase(); $("#hkMove").textContent=(hk.overlay_move||"없음").toUpperCase();
}
async function load(){
  try{S=await api("/api/state"); $("#offline").classList.remove("show"); if(!built)build(); update()}
  catch(e){$("#offline").classList.add("show")}
}
load(); setInterval(load,1000);
</script>
</body>
</html>
"""
