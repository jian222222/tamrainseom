# -*- coding: utf-8 -*-
"""시연 영상 만들기 → docs/video/시연영상.mp4 (1920×1080, 30fps, 더빙 포함)

로그인하지 않은 새 브라우저(Edge)를 화면 없이 띄워 실제 사이트를 움직이고, 화면 시계를 1/30초씩 넘기면서
한 장씩 찍어요. 그래서 컴퓨터가 느려도 영상은 부드러워요.
장면 4개의 길이는 발표 대본(make_live.py)의 영상 시각과 맞춰요.

사용: python make_demo.py [사이트 주소] [결과 mp4]   (5~6분쯤 걸려요)
     python make_demo.py --dub      (영상은 그대로 두고 더빙만 다시 입혀요)
다 찍은 뒤 make_live.py 를 돌리면 파워포인트에도 들어가요.
"""
import base64, io, json, os, pathlib, shutil, subprocess, sys, tempfile, time, urllib.request
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
DUB_ONLY = '--dub' in sys.argv
if DUB_ONLY: sys.argv.remove('--dub')
URL = sys.argv[1] if len(sys.argv) > 1 else 'https://tamrainseom-docs.vercel.app/'
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'docs' / 'video' / '시연영상.mp4'
VW, VH, DSF, FPS = 1280, 720, 1.5, 30        # 1280×720 화면을 1.5배로 찍어 1920×1080
# 더빙: 영상/대본음성 의 mp3와 읽기 시작하는 시각(초)
VOICE = [('10', 0.5), ('11', 10.4), ('12', 20.4), ('13', 30.5)]
FADE = 8                                     # 장면이 바뀔 때 겹치는 프레임 수
PORT = 9334

# 영상 도구(make_video.py)의 작은 웹소켓 클라이언트를 같이 써요
_argv, sys.argv = sys.argv, ['make_video.py', 'x', 'x', 'x']
sys.path.insert(0, str(ROOT / '영상'))
from make_video import WS, EDGE
sys.argv = _argv


# 화면 시계: __vt.on 이 켜지면 타이머·움직임이 step(ms)을 부를 때만 흘러가요
CLOCK = r"""
(() => {
  const N = {st: setTimeout.bind(window), ct: clearTimeout.bind(window), si: setInterval.bind(window), ci: clearInterval.bind(window),
             raf: requestAnimationFrame.bind(window), now: performance.now.bind(performance), siv: Element.prototype.scrollIntoView};
  let t = 0, base = 0, id = 1e6, timers = [], rafs = []; const born = new WeakMap();
  const V = window.__vt = { on: false, start(){ base = N.now(); V.on = true; },
    step(dt){
      t += dt;
      for (let g = 0; g < 200; g++) { const d = timers.filter(x => x.t <= t).sort((a, b) => a.t - b.t)[0]; if (!d) break;
        if (d.every) d.t += d.every; else timers = timers.filter(x => x !== d); d.fn(...d.args); }
      const r = rafs; rafs = []; r.forEach(f => f(performance.now()));
      let busy = timers.length + rafs.length;
      document.getAnimations().forEach(a => { if (!born.has(a)) born.set(a, t); const e = a.effect.getComputedTiming().endTime, c = t - born.get(a);
        if (c >= e) { try { a.finish(); } catch (_) {} } else { a.pause(); a.currentTime = c; busy++; } });
      return busy;
    } };
  const add = (fn, ms, args, every) => { timers.push({id: ++id, t: t + (+ms || 0), fn, args, every}); return id; };
  window.setTimeout = (fn, ms, ...a) => V.on ? add(fn, ms, a) : N.st(fn, ms, ...a);
  window.setInterval = (fn, ms, ...a) => V.on ? add(fn, ms, a, Math.max(+ms || 0, 10)) : N.si(fn, ms, ...a);
  window.clearTimeout = window.clearInterval = k => { timers = timers.filter(x => x.id !== k); if (k < 1e6) N.ct(k); };
  window.requestAnimationFrame = f => V.on ? (rafs.push(f), ++id) : N.raf(f);
  performance.now = () => V.on ? base + t : N.now();
  Element.prototype.scrollIntoView = function(o){ if (V.on && o && o.behavior === 'smooth') __d.glide(this.getBoundingClientRect().top + scrollY - 60, 900); else N.siv.call(this, o); };
  addEventListener('click', e => { const a = e.target.closest && e.target.closest('a[href="#island"].btn'); if (V.on && a) { e.preventDefault(); document.querySelector('#island').scrollIntoView({behavior: 'smooth'}); } }, true);
})()"""

# 화면 위에 그리는 마우스·동그라미·장면 이름 (대화창보다 위에 보이게 popover를 써요)
OVERLAY = r'''
(() => {
  document.documentElement.style.scrollBehavior = 'auto';
  const o = document.createElement('div'); o.popover = 'manual'; o.id = 'demoOv';
  o.innerHTML = '<div id="dCur"><svg width="34" height="34" viewBox="0 0 24 24"><path d="M5 2l14 11h-7l4 7-3 1.6-4-7L5 19z" fill="#1F3A4D" stroke="#fff" stroke-width="1.6"/></svg></div><div id="dRing"></div><div id="dCap"></div>';
  const st = document.createElement('style');
  st.textContent = `#demoOv{position:fixed;inset:0;width:100vw;height:100vh;max-width:none;max-height:none;margin:0;padding:0;border:0;background:none;pointer-events:none;overflow:hidden}
  #demoOv::backdrop{background:none}
  #dCur{position:absolute;left:0;top:0;transform:translate(900px,560px);transition:transform .6s cubic-bezier(.4,0,.2,1);filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))}
  #dRing{position:absolute;width:64px;height:64px;margin:-32px 0 0 -32px;border-radius:50%;border:6px solid #F28C28;opacity:0}
  #dRing.go{animation:dr .7s ease-out}
  @keyframes dr{0%{opacity:1;transform:scale(.35)}70%{opacity:.9}100%{opacity:0;transform:scale(1.25)}}
  #dCap{position:absolute;left:24px;bottom:22px;font:22px Jua,sans-serif;color:#fff;background:#F28C28;border-radius:99px;padding:7px 22px;box-shadow:0 3px 10px rgba(0,0,0,.25)}
  dialog:focus-visible{outline:none}`;
  document.head.append(st); document.body.append(o);
  window.__d = {
    up(){ if (o.matches(':popover-open')) o.hidePopover(); o.showPopover(); },
    cap(t){ this.up(); document.getElementById('dCap').textContent = t; },
    at(sel){ const e = document.querySelector(sel); e.scrollIntoView({block:'nearest'}); const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; },
    move(x, y){ this.up(); document.getElementById('dCur').style.transform = `translate(${x - 6}px,${y - 3}px)`; },
    ring(x, y){ this.up(); const r = document.getElementById('dRing'); r.style.left = x + 'px'; r.style.top = y + 'px'; r.classList.remove('go'); void r.offsetWidth; r.classList.add('go'); },
    jump(sel, off){ scrollTo(0, document.querySelector(sel).getBoundingClientRect().top + scrollY - off); },
    glide(y, ms){ const a = scrollY, t0 = performance.now(); return new Promise(res => { (function f(n){ const k = Math.min((n - t0) / ms, 1), e = k < .5 ? 2*k*k : 1 - (2 - 2*k) ** 2 / 2; scrollTo(0, a + (y - a) * e); k < 1 ? requestAnimationFrame(f) : res(); })(performance.now()); }); },
    glideTo(sel, off, ms){ return this.glide(document.querySelector(sel).getBoundingClientRect().top + scrollY - off, ms); }
  };
  __d.up();
})()'''


def dub(path):
    """장면마다 정해진 시각에 대본 음성을 넣어요 (화면은 다시 만들지 않아요)"""
    ins, flt = [], []
    for k, (n, st) in enumerate(VOICE):
        ins += ['-i', str(ROOT / '영상' / '대본음성' / f'{n}.mp3')]
        flt.append(f'[{k + 1}:a]adelay={int(st * 1000)}:all=1[a{k}]')
    flt.append(''.join(f'[a{k}]' for k in range(len(VOICE))) + f'amix=inputs={len(VOICE)}:normalize=0,apad[out]')
    tmp = path.with_name(path.stem + '_더빙중.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(path), *ins, '-filter_complex', ';'.join(flt), '-map', '0:v', '-map', '[out]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-shortest', '-movflags', '+faststart', str(tmp)], check=True)
    tmp.replace(path)
    print('더빙 넣음:', path)


def main():
    prof = tempfile.mkdtemp(prefix='edge-demo-')
    edge = subprocess.Popen([EDGE, '--headless=new', f'--remote-debugging-port={PORT}', f'--user-data-dir={prof}',
                             '--window-size=1500,1000', '--hide-scrollbars', '--mute-audio', '--no-first-run', '--lang=ko', 'about:blank'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    scenes = []
    try:
        for _ in range(50):
            try:
                page = next(p for p in json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json')) if p['type'] == 'page'); break
            except Exception: time.sleep(.2)
        b = WS(page['webSocketDebuggerUrl']); b.s.settimeout(40)
        b.call('Page.enable')
        b.call('Emulation.setDeviceMetricsOverride', width=VW, height=VH, deviceScaleFactor=DSF, mobile=False)
        b.call('Page.addScriptToEvaluateOnNewDocument', source=CLOCK)
        b.call('Page.navigate', url=URL)
        for _ in range(100):
            time.sleep(.2)
            if b.js("location.href!=='about:blank' && document.readyState==='complete' && !!window.__vt"): break
        # 그림을 미리 다 받아 두고, 로그인 없이 쓰기를 골라요
        b.js("Promise.all([document.fonts.ready, ...[...document.images].map(i => { i.loading = 'eager'; return i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }); })])")
        time.sleep(1)
        if b.js("document.querySelector('#modeDlg').open"): b.js("document.querySelector('#modeGuest').click()")
        time.sleep(4)      # 안내 문구가 사라질 때까지
        b.js(OVERLAY); b.js('__vt.start()')

        shots, idle = [], 0
        def shoot():
            r = b.call('Page.captureScreenshot', format='jpeg', quality=93)
            return base64.b64decode(r['data'])

        def wait(sec, record=True):
            """화면 시계를 sec초 흘리면서 찍어요 (움직임이 없으면 앞 장을 다시 써요)"""
            nonlocal idle
            for _ in range(round(sec * FPS)):
                busy = b.js(f'__vt.step({1000 / FPS})')
                if not record: continue
                idle = 0 if busy else idle + 1
                shots.append(shots[-1] if shots and idle > 3 else shoot())

        def click(sel, move=.8):
            nonlocal idle
            x, y = b.js(f'__d.at({json.dumps(sel)})')
            b.js(f'__d.move({x},{y})'); idle = 0; wait(move)
            b.js(f'__d.ring({x},{y})'); wait(.17)
            for t in ('mousePressed', 'mouseReleased'):
                b.call('Input.dispatchMouseEvent', type=t, x=x, y=y, button='left', clickCount=1)
            b.js('__d.up()'); idle = 0

        def pick(sel, value):
            """목록 고르기: 펼친 목록은 찍히지 않아서, 누른 표시와 함께 값만 바꿔요"""
            nonlocal idle
            x, y = b.js(f'__d.at({json.dumps(sel)})')
            b.js(f'__d.move({x},{y})'); idle = 0; wait(.75)
            b.js(f'__d.ring({x},{y})'); wait(.2)
            b.js(f"(() => {{ const s = document.querySelector({json.dumps(sel)}); s.value = {json.dumps(value)}; s.dispatchEvent(new Event('change', {{bubbles:true}})); }})()")
            wait(.45)

        def glide(sel, off, sec):
            nonlocal idle
            b.js(f'void __d.glideTo({json.dumps(sel)}, {off}, {sec * 1000})'); idle = 0; wait(sec + .05)

        def scene(cap, secs, setup, act):
            nonlocal idle
            setup(); b.js(f'__d.cap({json.dumps(cap)})'); wait(.7, record=False); idle = 0
            shots.clear(); act(); used = len(shots) / FPS
            wait(max(0, secs - used)); scenes.append(list(shots))
            print(f'{cap}: 움직임 {used:.1f}초 / 장면 {len(shots) / FPS:.1f}초 · 서로 다른 화면 {len(set(map(id, shots)))}장', flush=True)

        def s1():
            wait(1); click('a[href="#island"].btn.main'); wait(1.1)
            glide('#island .letter', 190, .6); wait(1.6); glide('#island .letter', -150, 2.4)

        def s2():
            wait(1.4); click('#stamp .try', .9); wait(2.8)
            click('#okDlg [data-ok=note]'); wait(1)

        def s3():
            nonlocal idle
            wait(.4); click('.ask-fab'); wait(1.3)
            x, y = b.js("__d.at('#chatIn')"); b.js(f'__d.move({x},{y})')
            b.js("document.querySelector('#chatIn').focus()"); wait(.4)
            for ch in '하추자에 편의점 있어?':
                b.call('Input.insertText', text=ch); idle = 0; wait(.14)
            wait(.2); click('#chatForm button', .6); wait(.8)

        def s4():
            wait(1.2); click('[data-gift=gulbi]'); wait(.7)
            pick('#gTo', '친구'); pick('#gWhy', '여행 기념'); click('#gMake')
            for _ in range(40):
                wait(.1)
                if b.js("!document.querySelector('#giftOut').hidden && document.querySelector('#gWait').hidden"): break

        scene('1  추러비의 편지', 10, lambda: b.js('scrollTo(0,0)'), s1)
        scene('2  우표 도장', 10, lambda: b.js("__d.jump('#stamp .try', 500)"), s2)
        scene('3  추러비에게 물어봐', 10, lambda: None, s3)
        print('챗봇 답:', b.js("[...document.querySelectorAll('#chatLog .msg.bot p')].pop().innerText"))
        b.js("document.querySelector('#chatClose').click()")
        scene('4  선물 카드', 12, lambda: b.js("__d.jump('[data-gift=gulbi]', 500)"), s4)
        print('카드:', b.js("document.querySelector('#gCard').value + ' / ' + document.querySelector('#gFrom').textContent"))
    finally:
        edge.kill(); edge.wait(); shutil.rmtree(prof, ignore_errors=True)

    # 장면 사이는 살짝 겹쳐 넘겨요
    OUT.parent.mkdir(parents=True, exist_ok=True)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(OUT)], stdin=subprocess.PIPE)
    prev = None
    for sc in scenes:
        for f, raw in enumerate(sc):
            if prev and f < FADE:
                im = Image.blend(Image.open(io.BytesIO(prev)).convert('RGB'), Image.open(io.BytesIO(raw)).convert('RGB'), (f + 1) / (FADE + 1))
                o = io.BytesIO(); im.save(o, 'JPEG', quality=93, subsampling=2); raw = o.getvalue()
            ff.stdin.write(raw)
        prev = sc[-1]
    ff.stdin.close(); ff.wait()
    print(f'완성: {OUT} · {sum(map(len, scenes)) / FPS:.1f}초 · {OUT.stat().st_size / 1e6:.1f}MB · 화면 {Image.open(io.BytesIO(prev)).size}')


if __name__ == '__main__':
    if not DUB_ONLY: main()
    dub(OUT)
