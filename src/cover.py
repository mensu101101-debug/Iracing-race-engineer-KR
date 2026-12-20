# -*- coding: utf-8 -*-
"""셋업 가림막 (OBS 전용).

원리: 내 모니터는 그대로 두고, OBS 안에만 가림막 레이어를 둔다.
  1) 이 프로그램이 내 PC 안에 작은 웹페이지(http://127.0.0.1:8790/cover)를 띄움
  2) OBS에 그 주소를 "브라우저 소스"로 한 번 넣어 둠 (배경은 투명)
  3) iRacing에서 가라지(셋업) 화면이 열리면 페이지에 가림막이 나타나고, 닫히면 사라짐
→ 나는 셋업이 그대로 보이고, 녹화·방송에만 가림막이 나옴.

이미지는 비율을 유지한 채(찌그러지지 않게) 정해진 칸 안에 맞춰지고,
위치(x, y), 크기, 뒤쪽 배경(화면 전체 가리기)을 설정 창에서 조절."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from paths import APP_DIR, resource

DEFAULTS = {
    "cover_enabled": True,
    "cover_mode": "auto",          # auto = 셋업 화면 열릴 때 / always = 항상 / off = 끔
    "cover_port": 8790,
    "cover_image": "",             # 비어 있으면 기본 이미지
    "cover_x": 50,                 # 이미지 중심 위치 (화면 가로 %, 0=왼쪽 끝, 100=오른쪽 끝)
    "cover_y": 50,                 # 이미지 중심 위치 (화면 세로 %)
    "cover_size": 70,              # 이미지가 들어갈 칸 크기 (화면의 %)
    "cover_bg": True,              # 이미지 뒤에 화면 전체를 덮는 배경 (셋업이 하나도 안 보이게)
    "cover_bg_color": "#111111",
    "cover_bg_opacity": 100,       # 배경 불투명도 %
    "cover_fade_ms": 150,
}


def cfg_get(cfg, key):
    return cfg.get(key, DEFAULTS[key])


def image_path(cfg):
    """지금 쓸 이미지 파일 (사용자가 고른 이미지가 없으면 기본 이미지)."""
    p = cfg_get(cfg, "cover_image")
    if p:
        q = Path(p)
        if not q.is_absolute():
            q = APP_DIR / q
        if q.exists():
            return q
    return resource("assets/default_cover.jpg")


PAGE = _t('<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8"><title>Setup Cover</title>\n<style>\n  html, body { margin: 0; width: 100%; height: 100%; overflow: hidden; background: transparent; }\n  #wrap { position: fixed; inset: 0; opacity: 0; transition: opacity 150ms ease; }\n  #bg { position: absolute; inset: 0; }\n  #box { position: absolute; transform: translate(-50%, -50%); display: flex;\n         align-items: center; justify-content: center; }\n  #img { max-width: 100%; max-height: 100%; width: 100%; height: 100%; object-fit: contain; }\n</style></head>\n<body>\n<div id="wrap"><div id="bg"></div><div id="box"><img id="img" alt=""></div></div>\n<script>\n  // 0.15초마다 프로그램에 "지금 가려야 해?"를 물어봄\n  const wrap = document.getElementById(\'wrap\'), bg = document.getElementById(\'bg\'),\n        box = document.getElementById(\'box\'), img = document.getElementById(\'img\');\n  let imgVer = null;\n  async function tick() {\n    try {\n      const s = await (await fetch(\'/state\', {cache: \'no-store\'})).json();\n      wrap.style.transition = \'opacity \' + s.fade_ms + \'ms ease\';\n      wrap.style.opacity = s.show ? 1 : 0;\n      bg.style.display = s.bg ? \'block\' : \'none\';\n      bg.style.background = s.bg_color;\n      bg.style.opacity = s.bg_opacity / 100;\n      box.style.left = s.x + \'%\'; box.style.top = s.y + \'%\';\n      box.style.width = s.size + \'vw\'; box.style.height = s.size + \'vh\';\n      if (s.img_ver !== imgVer) { imgVer = s.img_ver; img.src = \'/image?v=\' + encodeURIComponent(imgVer); }\n    } catch (e) { /* 프로그램이 꺼져 있으면 그냥 숨김 */ wrap.style.opacity = 0; }\n    setTimeout(tick, 150);\n  }\n  tick();\n</script></body></html>\n')


class CoverServer:
    def __init__(self, cfg, get_show):
        """get_show() → 지금 가림막을 보여야 하면 True."""
        self.cfg, self.get_show = cfg, get_show
        self.port = int(cfg_get(cfg, "cover_port"))
        self.httpd = None

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/cover"

    def state(self):
        c = self.cfg
        img = image_path(c)
        try:
            ver = f"{img.name}-{img.stat().st_mtime_ns}"
        except OSError:
            ver = "none"
        return {
            "show": bool(self.get_show()),
            "x": cfg_get(c, "cover_x"), "y": cfg_get(c, "cover_y"), "size": cfg_get(c, "cover_size"),
            "bg": bool(cfg_get(c, "cover_bg")), "bg_color": cfg_get(c, "cover_bg_color"),
            "bg_opacity": cfg_get(c, "cover_bg_opacity"), "fade_ms": cfg_get(c, "cover_fade_ms"),
            "img_ver": ver,
        }

    def start(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):          # 콘솔에 접속 기록 안 찍기
                pass

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path = self.path.split("?")[0]
                if path in ("/", "/cover"):
                    self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
                elif path == "/state":
                    self._send(200, json.dumps(server.state()).encode("utf-8"), "application/json")
                elif path == "/image":
                    p = image_path(server.cfg)
                    try:
                        data = p.read_bytes()
                    except OSError:
                        self._send(404, b"no image", "text/plain")
                        return
                    self._send(200, data, mimetypes.guess_type(p.name)[0] or "image/png")
                else:
                    self._send(404, b"not found", "text/plain")

        try:
            self.httpd = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        except OSError as e:
            print(f"[가림막] 포트 {self.port}을 열 수 없음 (다른 프로그램이 쓰는 중?): {e}")
            return False
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        print(f"[가림막] OBS 브라우저 소스 주소: {self.url}")
        return True
