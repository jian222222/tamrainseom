"""발표2분.html → mp4 (1920×1080, 30fps, 음성·자막 포함)

Edge를 화면 없이(headless) 띄워서 페이지의 녹화용 모드(?render)로 한 프레임씩 찍고,
FFmpeg로 영상을 만든 뒤 대본 음성을 시간에 맞춰 붙여요.

사용: python make_video.py <발표 주소> <docs 폴더> <결과 mp4> [초: 시험용 길이]
  예) python make_video.py http://127.0.0.1:8765/발표2분.html  ..\\docs  발표영상.mp4
"""
import base64, json, os, socket, struct, subprocess, sys, tempfile, time, urllib.request, pathlib, shutil, math

URL, DOCS, OUT = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
LIMIT = float(sys.argv[4]) if len(sys.argv) > 4 else None
W, H, FPS, TAIL = 1920, 1080, 30, 1.5          # TAIL: 끝난 뒤 마지막 화면을 더 보여 주는 시간(초)
PORT = 9333
EDGE = next(p for p in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"] if os.path.exists(p))


class WS:
    """표준 라이브러리만 쓰는 아주 작은 웹소켓 클라이언트 (Edge 개발자 도구 연결용)"""
    def __init__(self, url):
        host, rest = url[len("ws://"):].split("/", 1)
        h, p = host.split(":")
        self.s = socket.create_connection((h, int(p)))
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{rest} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        self.extra = buf.split(b"\r\n\r\n", 1)[1]
        self.n = 0

    def _read(self, k):
        while len(self.extra) < k:
            chunk = self.s.recv(1 << 20)
            if not chunk:
                raise ConnectionError("closed")
            self.extra += chunk
        d, self.extra = self.extra[:k], self.extra[k:]
        return d

    def send(self, text):
        data = text.encode()
        hdr = bytearray([0x81])
        n = len(data)
        if n < 126: hdr.append(0x80 | n)
        elif n < 65536: hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else: hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.s.sendall(bytes(hdr) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        out = b""
        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126: n = struct.unpack(">H", self._read(2))[0]
            elif n == 127: n = struct.unpack(">Q", self._read(8))[0]
            out += self._read(n)
            if b0 & 0x80:
                return out.decode()

    def call(self, method, **params):
        self.n += 1
        self.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m.get("result", {})

    def js(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r["result"].get("value")


def main():
    prof = tempfile.mkdtemp(prefix="edge-render-")
    edge = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={prof}",
                             f"--window-size={W},{H}", "--hide-scrollbars", "--mute-audio", "--no-first-run",
                             "--force-device-scale-factor=1", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                page = next(p for p in pages if p["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        ws = WS(page["webSocketDebuggerUrl"])
        ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
        ws.call("Page.enable")
        ws.call("Page.navigate", url=URL + ("&" if "?" in URL else "?") + "render#1")
        for _ in range(100):   # 그림·글꼴까지 다 받을 때까지 기다려요
            time.sleep(0.2)
            if ws.js("document.readyState") == "complete" and ws.js("!!window.__render"):
                break
        ws.js("document.fonts.ready.then(() => Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))))")
        time.sleep(0.5)
        info = ws.js("({total: __render.begin(), start: __render.start, durs: __render.durs, names: __render.names})")
        total = info["total"]
        length = min(total + TAIL, LIMIT) if LIMIT else total + TAIL
        frames = math.ceil(length * FPS)
        print(f"전체 {total:.2f}초 → 영상 {length:.2f}초, 프레임 {frames}개", flush=True)

        silent = OUT.with_name(OUT.stem + "_영상만.mp4")
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                               "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                               "-pix_fmt", "yuv420p", "-r", str(FPS), str(silent)], stdin=subprocess.PIPE)
        t0 = time.time()
        for f in range(frames):
            ws.js(f"__render.frame({f / FPS:.4f})")
            shot = ws.call("Page.captureScreenshot", format="jpeg", quality=95,
                           clip={"x": 0, "y": 0, "width": W, "height": H, "scale": 1})
            ff.stdin.write(base64.b64decode(shot["data"]))
            if f % 150 == 0:
                el = time.time() - t0
                print(f"  {f / FPS:6.1f}초 / {length:.1f}초  (지난 {el:.0f}초)", flush=True)
        ff.stdin.close(); ff.wait()
    finally:
        edge.kill()
        shutil.rmtree(prof, ignore_errors=True)

    # 음성: 문장마다 시작 시각만큼 늦춰서 한 줄로 섞어요
    ins, flt = [], []
    for k, (n, st) in enumerate(zip(info["names"], info["start"])):
        if LIMIT and st >= length:
            break
        ins += ["-i", str(DOCS / "audio" / "pitch" / f"{n}.mp3")]
        ms = int(round(st * 1000))
        flt.append(f"[{k + 1}:a]adelay={ms}|{ms}[a{k}]")   # 0번 입력은 영상이라 음성은 1번부터
    cnt = len(flt)
    flt.append("".join(f"[a{k}]" for k in range(cnt)) + f"amix=inputs={cnt}:normalize=0,apad,atrim=0:{length:.3f}[aout]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), *ins, "-filter_complex", ";".join(flt),
                    "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", "-shortest", str(OUT)], check=True)
    silent.unlink()
    print("완성:", OUT, flush=True)


if __name__ == "__main__":
    main()
