# -*- coding: utf-8 -*-
"""팀 모드 — 마인크래프트 LAN 서버처럼 쓰는 팀원 연동.

쉽게 말하면:
  - 팀원 모두 라드민 VPN / 하마치 / Tailscale 같은 VPN으로 "같은 공유기에 꽂힌 것처럼" 묶여 있음
  - 한 명이 "방 만들기" → 같은 네트워크에 1초마다 "여기 방 있어요" 신호(방송)를 보냄
  - 다른 팀원은 그 신호를 보고 방 목록에서 골라 참가 (안 보이면 주소 직접 입력)
  - 운전 중인 사람의 프로그램이 연료·전략 데이터를 방장에게 보내고, 방장이 모두에게 나눠 줌
  - 방장이 나가거나 PC가 꺼지면 → 들어온 순서대로 다음 팀원이 자동으로 방장을 이어받음

통신: TCP(데이터, 기본 8791) + UDP 방송(방 찾기, 기본 8792). 메시지는 한 줄에 JSON 하나."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import hashlib
import json
import socket
import threading
import time
import uuid

APP_TAG = "iRRE-team-1"
PING_EVERY = 2.0          # 초마다 살아있다는 신호
DEAD_AFTER = 7.0          # 이만큼 소식이 없으면 끊긴 걸로 봄
BEACON_EVERY = 1.0
ROOM_SEEN_FOR = 4.0       # 방 목록에서 이만큼 신호 없으면 지움


def pw_hash(room, pw):
    return hashlib.sha256(f"{room}\n{pw or ''}".encode("utf-8")).hexdigest()[:24]


def local_ipv4s():
    """이 PC의 IPv4 주소들 (VPN 어댑터 포함)."""
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    # 기본 경로 주소 (위에서 빠지는 경우 대비)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def vpn_name(ip):
    if ip.startswith("25."):
        return _t('하마치')
    if ip.startswith("26."):
        return _t('라드민 VPN')
    a = ip.split(".")
    if len(a) == 4 and a[0] == "100" and 64 <= int(a[1]) <= 127:
        return "Tailscale"
    return ""


def broadcast_addrs():
    """방 신호를 보낼 주소들. 하마치(25.x)·라드민(26.x)은 /8 방송, 일반 공유기는 /24 방송."""
    out = {"255.255.255.255"}
    for ip in local_ipv4s():
        a = ip.split(".")
        if a[0] in ("25", "26"):
            out.add(f"{a[0]}.255.255.255")
        elif vpn_name(ip) == "Tailscale":
            continue                      # Tailscale은 방송이 안 됨 → 주소 직접 입력
        else:
            out.add(f"{a[0]}.{a[1]}.{a[2]}.255")
    return sorted(out)


class Peer:
    """TCP 연결 하나 (방장 ↔ 팀원)."""

    def __init__(self, sock, addr):
        self.sock, self.addr = sock, addr
        self.ip = addr[0]
        self.id = None
        self.name = None
        self.port = None
        self.last_seen = time.time()
        self.wlock = threading.Lock()
        self.alive = True

    def send(self, msg):
        if not self.alive:
            return False
        data = (json.dumps(msg, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        try:
            with self.wlock:
                self.sock.sendall(data)
            return True
        except OSError:
            self.close()
            return False

    def close(self):
        self.alive = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

    def lines(self):
        """받은 메시지를 하나씩 돌려줌 (연결이 끊기면 끝)."""
        buf = b""
        while self.alive:
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if line.strip():
                    try:
                        yield json.loads(line.decode("utf-8"))
                    except ValueError:
                        pass
            self.last_seen = time.time()
        self.close()


class TeamNode:
    """팀 연결 담당. role: 'off' / 'host'(방장) / 'member'(팀원) / 'joining'(연결 중)."""

    def __init__(self, cfg, name=None, on_message=None, on_event=None):
        self.cfg = cfg
        self.id = uuid.uuid4().hex[:12]
        self.name = name or cfg.get("team_name") or _t('드라이버')
        self.port = int(cfg.get("team_port", 8791))
        self.disc_port = int(cfg.get("team_discovery_port", 8792))
        self.on_message = on_message or (lambda msg: None)   # data / lap / cmd 받으면 호출
        self.on_event = on_event or (lambda text: None)      # 사람이 볼 알림 (방장 바뀜 등)
        self.lock = threading.RLock()
        self.role = "off"
        self.room = None
        self.pw = None
        self.host_id = None
        self.host_addr = None          # (ip, port) — 팀원일 때 방장 주소
        self.members = []              # [{id, name, ip, port, order}] 들어온 순서
        self.peers = {}                # 방장일 때: id → Peer
        self.upstream = None           # 팀원일 때: 방장과의 연결
        self.rooms = {}                # 방 찾기 결과: (ip, port) → {room, host, members, locked, seen}
        self._order = 0
        self._server = None
        self._stop = threading.Event()
        self._started = False
        self._migrating = False
        self.status = _t('꺼짐')

    # ============================================================ 공통
    def start(self):
        """방 찾기(UDP)와 받기용 서버(TCP)를 켬. 팀 기능을 쓰는 동안 계속 켜 둠."""
        if self._started:
            return True
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("0.0.0.0", self.port))
            srv.listen(16)
            srv.settimeout(1.0)
            self._server = srv
        except OSError as e:
            self.status = _f('포트 {0}을 열 수 없음: {1}', self.port, e)
            self.on_event(self.status)
            return False
        self._started = True
        threading.Thread(target=self._accept_loop, daemon=True).start()
        threading.Thread(target=self._discovery_listen, daemon=True).start()
        threading.Thread(target=self._beacon_loop, daemon=True).start()
        threading.Thread(target=self._watchdog, daemon=True).start()
        return True

    def stop(self):
        self.leave()
        self._stop.set()
        if self._server:
            try:
                self._server.close()
            except OSError:
                pass

    def snapshot(self):
        """화면 표시용 상태."""
        with self.lock:
            return {"role": self.role, "room": self.room, "host_id": self.host_id, "me": self.id,
                    "members": [dict(m) for m in self.members], "status": self.status}

    def _set_members(self, members, host_id):
        with self.lock:
            self.members = sorted(members, key=lambda m: m["order"])
            self.host_id = host_id

    # ============================================================ 방 찾기
    def _beacon_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        addrs, addrs_at = [], 0
        while not self._stop.is_set():
            with self.lock:
                beacon = None
                if self.role == "host":
                    beacon = {"app": APP_TAG, "room": self.room, "host": self.id, "host_name": self.name,
                              "port": self.port, "members": len(self.members), "locked": bool(self.pw)}
            if beacon:
                if time.time() - addrs_at > 10:
                    addrs, addrs_at = broadcast_addrs(), time.time()
                data = json.dumps(beacon, ensure_ascii=False).encode("utf-8")
                for a in addrs:
                    try:
                        sock.sendto(data, (a, self.disc_port))
                    except OSError:
                        pass
            self._stop.wait(BEACON_EVERY)

    def _discovery_listen(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", self.disc_port))
        except OSError as e:
            print(f"[팀] 방 찾기 포트 {self.disc_port} 사용 불가 (주소 직접 입력은 됨): {e}")
            return
        sock.settimeout(1.0)
        while not self._stop.is_set():
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                b = json.loads(data.decode("utf-8"))
            except ValueError:
                continue
            if b.get("app") != APP_TAG:
                continue
            with self.lock:
                if b["host"] == self.id:
                    continue
                self.rooms[(addr[0], b["port"])] = dict(b, ip=addr[0], seen=time.time())
                # 같은 방에 방장이 둘? (끊겼다 돌아온 옛 방장 등) → 인원 적은 쪽이 큰 쪽으로 합류
                if (self.role == "host" and b.get("room") == self.room and not self._migrating):
                    mine, theirs = len(self.members), b.get("members", 0)
                    if theirs > mine or (theirs == mine and b["host"] < self.id):
                        threading.Thread(target=self._merge_into, args=(addr[0], b["port"]), daemon=True).start()

    def found_rooms(self):
        now = time.time()
        with self.lock:
            self.rooms = {k: v for k, v in self.rooms.items() if now - v["seen"] < ROOM_SEEN_FOR}
            return sorted(self.rooms.values(), key=lambda r: (r["room"], r["ip"]))

    # ============================================================ 방장
    def host(self, room, pw=""):
        if not self.start():
            return False
        self.leave(quiet=True)
        with self.lock:
            self.role, self.room, self.pw = "host", room, pw_hash(room, pw) if pw else None
            self.host_id = self.id
            self._order = 1
            self.members = [{"id": self.id, "name": self.name, "ip": "", "port": self.port, "order": 0}]
            self.status = _f('방장 · {0}', room)
        self.on_event(_f("'{0}' 방을 만들었어.", room))
        return True

    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                sock, addr = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(1.0)
            threading.Thread(target=self._serve_peer, args=(Peer(sock, addr),), daemon=True).start()

    def _serve_peer(self, peer):
        hello = None
        for msg in peer.lines():
            if hello is None:
                hello = msg
                if not self._accept_hello(peer, msg):
                    peer.close()
                    return
                continue
            self._from_member(peer, msg)
        # 연결 끊김
        with self.lock:
            if peer.id and self.peers.get(peer.id) is peer:
                del self.peers[peer.id]
                gone = [m for m in self.members if m["id"] == peer.id]
                self.members = [m for m in self.members if m["id"] != peer.id]
                is_host = self.role == "host"
            else:
                gone, is_host = [], False
        if gone and is_host:
            self.on_event(_f('{0} 님이 나갔어.', gone[0]['name']))
            self._broadcast_members()

    def _accept_hello(self, peer, msg):
        if msg.get("t") != "hello":
            return False
        with self.lock:
            # 방장이 없어져서 다음 순서인 나한테 온 경우 → 내가 방장을 이어받음
            if self.role in ("member", "joining") and msg.get("migrate_from") and msg["migrate_from"] == self.host_id:
                self._become_host(reason="takeover")
            if self.role != "host":
                peer.send({"t": "deny", "reason": "not_host",
                           "host": list(self.host_addr) if self.host_addr else None})
                return False
            if msg.get("room") and msg["room"] != self.room:
                peer.send({"t": "deny", "reason": "room"})
                return False
            if self.pw and msg.get("pw") != self.pw:
                peer.send({"t": "deny", "reason": "pw"})
                return False
            peer.id, peer.name, peer.port = msg["id"], msg.get("name") or "?", int(msg.get("port") or 8791)
            old = self.peers.pop(peer.id, None)
            if old:
                old.close()
            self.peers[peer.id] = peer
            order = msg.get("order")
            if not any(m["id"] == peer.id for m in self.members):
                if order is None:
                    order = self._order
                    self._order += 1
                self.members.append({"id": peer.id, "name": peer.name, "ip": peer.ip,
                                     "port": peer.port, "order": order})
                self.members.sort(key=lambda m: m["order"])
                self._order = max(self._order, order + 1)
            else:
                for m in self.members:
                    if m["id"] == peer.id:
                        m.update(ip=peer.ip, port=peer.port, name=peer.name)
            room = self.room
        peer.send({"t": "welcome", "room": room, "host_id": self.id, "host_name": self.name,
                   "members": self.members, "pw": self.pw})
        if not msg.get("migrate_from"):
            self.on_event(_f('{0} 님이 들어왔어.', peer.name))
        self._broadcast_members()
        # 마지막으로 받은 운전자 데이터를 바로 보내 줌 (방장이 모아 둔 것)
        last = getattr(self, "_last_data", None)
        if last:
            peer.send(last)
        return True

    def _broadcast_members(self):
        with self.lock:
            if self.role != "host":
                return
            msg = {"t": "members", "host_id": self.id, "members": self.members}
            peers = list(self.peers.values())
        for p in peers:
            p.send(msg)

    def _from_member(self, peer, msg):
        t = msg.get("t")
        if t == "ping":
            peer.send({"t": "pong"})
            return
        if t in ("data", "lap", "cmd", "say"):
            self._relay(msg, exclude=peer.id)
            self._handle(msg)
        elif t == "bye":
            peer.close()

    def _relay(self, msg, exclude=None):
        if msg.get("t") == "data":
            self._last_data = msg
        with self.lock:
            peers = [p for pid, p in self.peers.items() if pid != exclude]
        for p in peers:
            p.send(msg)

    # ============================================================ 팀원
    def join(self, ip, port=8791, room=None, pw="", order=None, migrate_from=None, quiet=False, pw_hashed=None):
        """방장(ip:port)에 연결. 성공하면 True. pw = 사람이 입력한 비밀번호, pw_hashed = 이미 변환된 값."""
        if not self.start():
            return False
        if not migrate_from:
            self.leave(quiet=True)
        with self.lock:
            if not migrate_from:
                self.role = "joining"
                self.status = _f('{0} 연결 중...', ip)
        try:
            sock = socket.create_connection((ip, int(port)), timeout=3)
        except OSError as e:
            with self.lock:
                if not migrate_from:
                    self.role, self.status = "off", _f('연결 실패: {0}:{1} ({2})', ip, port, e.__class__.__name__)
            if not quiet:
                self.on_event(_f('연결 실패. 방장 주소와 VPN 연결을 확인해 줘. ({0}:{1})', ip, port))
            return False
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.settimeout(1.0)
        peer = Peer(sock, (ip, int(port)))
        hello = {"t": "hello", "id": self.id, "name": self.name, "port": self.port,
                 "room": room, "pw": pw_hashed or (pw_hash(room, pw) if pw else None),
                 "order": order, "migrate_from": migrate_from}
        peer.send(hello)
        it = peer.lines()
        deadline = time.time() + 4
        first = None
        while time.time() < deadline:
            try:
                first = next(it)
                break
            except StopIteration:
                break
        if not first or first.get("t") != "welcome":
            peer.close()
            reason = (first or {}).get("reason")
            text = {"pw": _t('비밀번호가 달라.'), "room": _t('방 이름이 달라.'),
                    "not_host": _t('그 PC는 지금 방장이 아니야.')}.get(reason, _t('방장이 응답하지 않아.'))
            with self.lock:
                if not migrate_from:
                    self.role, self.status = "off", text
            if not quiet:
                self.on_event(text)
            return first.get("host") if first and reason == "not_host" else False
        with self.lock:
            self.role, self.room, self.upstream = "member", first["room"], peer
            self.pw = first.get("pw")
            self.host_addr = (ip, int(port))
            self.host_name = first.get("host_name")
            self._set_members(first["members"], first["host_id"])
            self._fill_host_ip(ip)
            self.status = _f('팀원 · {0} (방장 {1})', self.room, self.host_name)
        if not quiet:
            self.on_event(_f("'{0}' 방에 들어왔어. 방장은 {1}.", self.room, self.host_name))
        threading.Thread(target=self._member_loop, args=(peer, it), daemon=True).start()
        return True

    def _fill_host_ip(self, ip):
        for m in self.members:
            if m["id"] == self.host_id and not m.get("ip"):
                m["ip"] = ip

    def _member_loop(self, peer, it):
        for msg in it:
            t = msg.get("t")
            if t == "members":
                with self.lock:
                    self._set_members(msg["members"], msg["host_id"])
                    self._fill_host_ip(peer.ip)
            elif t in ("data", "lap", "cmd", "say"):
                self._handle(msg)
            elif t == "goto":          # 방이 합쳐짐 → 새 방장에게 옮겨 감
                with self.lock:
                    room, pw = self.room, self.pw
                    self.upstream = None
                peer.close()
                threading.Thread(target=self.join, args=(msg["ip"], msg["port"]),
                                 kwargs={"room": room, "pw_hashed": pw, "quiet": True}, daemon=True).start()
                return
        # 방장과 끊김
        with self.lock:
            still_mine = self.upstream is peer and self.role == "member"
        if still_mine:
            self._migrate()

    def _merge_into(self, ip, port):
        """방장이 둘이 됐을 때 큰 쪽 방으로 합류."""
        with self.lock:
            if self.role != "host" or self._migrating:
                return
            self._migrating = True
            room, pw = self.room, self.pw
            peers = list(self.peers.values())
        try:
            ok = self.join(ip, port, room=room, pw_hashed=pw, quiet=True)
            if ok is True:
                for p in peers:
                    p.send({"t": "goto", "ip": ip, "port": port})
                    p.close()
                self.on_event(_t('같은 방이 둘이라 하나로 합쳤어.'))
        finally:
            with self.lock:
                self._migrating = False

    # ============================================================ 방장 이어받기
    def _migrate(self):
        """방장이 사라짐 → 들어온 순서대로 다음 사람이 방장."""
        with self.lock:
            if self._migrating:
                return
            self._migrating = True
            old_host = self.host_id
            old_name = next((m["name"] for m in self.members if m["id"] == old_host), _t('방장'))
            candidates = [m for m in self.members if m["id"] != old_host]
            room, pw = self.room, self.pw
            self.status = _t('방장 연결 끊김 · 다음 방장 찾는 중...')
        self.on_event(_f('방장({0}) 연결이 끊겼어. 다음 방장으로 넘기는 중.', old_name))
        try:
            for c in candidates:
                if c["id"] == self.id:
                    with self.lock:
                        if self.role != "host":
                            self._become_host(reason="migrate", old_host=old_host)
                    return
                # 앞 순서 팀원에게 연결 시도 (그 사람이 방장을 이어받음)
                for _attempt in range(3):
                    if self._stop.is_set():
                        return
                    with self.lock:
                        if self.role == "host":       # 다른 팀원이 먼저 나한테 와서 이미 방장이 됨
                            return
                    r = self.join(c["ip"], c["port"], room=room, pw_hashed=pw, order=self._my_order(),
                                  migrate_from=old_host, quiet=True)
                    if r is True:
                        self.on_event(_f('새 방장은 {0}.', c['name']))
                        return
                    if isinstance(r, list):        # 이미 다른 사람이 방장이 됐다고 알려 줌
                        if self.join(r[0], r[1], room=room, pw_hashed=pw, order=self._my_order(),
                                     migrate_from=old_host, quiet=True) is True:
                            return
                    time.sleep(1.0)
            with self.lock:
                self._become_host(reason="alone")
        finally:
            with self.lock:
                self._migrating = False

    def _my_order(self):
        return next((m["order"] for m in self.members if m["id"] == self.id), None)

    def _become_host(self, reason="", old_host=None):
        """(lock 잡은 상태에서 호출) 내가 방장이 됨. 기존 순서는 유지."""
        old_host = old_host or self.host_id
        if self.upstream:
            self.upstream.close()
            self.upstream = None
        self.role = "host"
        self.host_id = self.id
        self.host_addr = None
        # 옛 방장만 빼고, 나머지는 다시 들어올 때까지 목록에 남겨 둠 (순서 유지)
        self.members = [m for m in self.members if m["id"] != old_host]
        for m in self.members:
            if m["id"] == self.id:
                m["ip"] = ""
        self._order = max([m["order"] for m in self.members] + [0]) + 1
        self.status = _f('방장 · {0} (이어받음)', self.room)
        threading.Thread(target=self.on_event, args=(_t('내가 방장을 이어받았어.'),), daemon=True).start()
        # 다시 안 들어온 사람은 잠시 뒤 목록에서 정리
        threading.Thread(target=self._prune_later, daemon=True).start()

    def _prune_later(self, wait=12):
        time.sleep(wait)
        with self.lock:
            if self.role != "host":
                return
            self.members = [m for m in self.members if m["id"] == self.id or m["id"] in self.peers]
        self._broadcast_members()

    # ============================================================ 보내기 / 받기
    def send(self, msg):
        """data / lap / cmd 를 팀 전체에 보냄."""
        msg = dict(msg, frm=self.id, frm_name=self.name)
        with self.lock:
            role, up = self.role, self.upstream
        if role == "host":
            self._relay(msg)
        elif role == "member" and up:
            up.send(msg)

    def _handle(self, msg):
        if msg.get("frm") == self.id:
            return
        if msg.get("t") == "goto":
            return
        try:
            self.on_message(msg)
        except Exception as e:
            print(f"[팀] 메시지 처리 오류: {e}")

    def leave(self, quiet=False):
        with self.lock:
            role = self.role
            up, peers = self.upstream, list(self.peers.values())
            self.role, self.room, self.pw, self.host_id = "off", None, None, None
            self.upstream, self.peers, self.members = None, {}, []
            self.status = _t('꺼짐')
        if up:
            up.send({"t": "bye"})
            up.close()
        for p in peers:          # 방장이 나가면 팀원들이 알아서 다음 방장을 정함
            p.close()
        if role != "off" and not quiet:
            self.on_event(_t('팀 방에서 나왔어.'))

    def _watchdog(self):
        """핑 보내기 + 응답 없는 연결 정리."""
        while not self._stop.is_set():
            self._stop.wait(PING_EVERY)
            now = time.time()
            with self.lock:
                role, up, peers = self.role, self.upstream, list(self.peers.values())
            if role == "member" and up:
                up.send({"t": "ping"})
                if now - up.last_seen > DEAD_AFTER:
                    up.close()               # → _member_loop가 끝나면서 방장 이어받기 시작
            elif role == "host":
                for p in peers:
                    if now - p.last_seen > DEAD_AFTER:
                        p.close()
