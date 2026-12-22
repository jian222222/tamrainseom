"""docs/발표.html (39장) → 파워포인트

브라우저에서 각 장의 글, 네모, 표, 그림 위치를 읽어 파워포인트 도형으로 옮겨요.
글은 글상자, 표는 표로 들어가서 파워포인트에서 바로 고칠 수 있어요.
(로고와 메뉴 구조도처럼 선으로 그린 그림만 사진으로 들어가요)

사용: python make_full_deck.py [결과.pptx] [그림 저장 폴더: 확인용 화면]
"""
import base64, functools, http.server, io, json, os, pathlib, re, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request, shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '발표직접' / '탐라in섬 프로젝트 발표.pptx'
SHOTS = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
SITE = 'https://jian222222.github.io/tamrainseom/'
FONT = '맑은 고딕'

_a = sys.argv; sys.argv = ['x', 'u', 'd', 'o']
sys.path.insert(0, str(ROOT / '영상')); sys.dont_write_bytecode = True
from make_video import WS, EDGE
sys.argv = _a

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

CSS = """.ui,.prog{display:none!important}.slide,.slide.on{animation:none!important}
*,svg text{font-family:'Malgun Gothic','Segoe UI Emoji',sans-serif!important}
.jua,h1,h2,h3,.quote,.num,.stat .v,.section .big,.bar .pct,.cover .sub,.foot .brand{font-weight:700!important}
h2{font-size:40px}.quote{font-size:28px}.cover .sub{font-size:27px}.quote b,h2 b,.big b{font-weight:700!important}"""

# 한 장의 모양을 읽어요: box(네모) · text(글) · table(표) · img(그림) · snap(선으로 그린 그림)
READ = r"""
(() => {
  const S = document.querySelector('.slide.on'), out = [], O = S.getBoundingClientRect();
  const R = r => [r.left - O.left, r.top - O.top, r.width, r.height];
  const vis = c => c && c !== 'transparent' && !/, 0\)$/.test(c);
  const cs = e => getComputedStyle(e);
  const hasBox = c => vis(c.backgroundColor) || ['Top','Right','Bottom','Left'].some(k => parseFloat(c['border'+k+'Width']) > 0 && c['border'+k+'Style'] !== 'none');
  const inline = n => n.nodeType === 3 || (n.nodeType === 1 && (n.tagName === 'BR' || (cs(n).display === 'inline' && n.tagName !== 'IMG')));
  const link = e => { const a = e.closest('a'); return a ? a.getAttribute('href') : null; };
  const run = (t, e) => { const c = cs(e); return {t, size: parseFloat(c.fontSize), bold: +c.fontWeight >= 600, color: c.color, sp: parseFloat(c.letterSpacing) || 0}; };
  function runs(nodes) {
    const a = [];
    const go = n => { if (n.nodeType === 3) { const t = n.textContent.replace(/\s+/g, ' '); if (t) a.push(run(t, n.parentElement)); }
      else if (n.nodeType === 1) { if (n.tagName === 'BR') a.push({br: 1}); else if (cs(n).display !== 'none') n.childNodes.forEach(go); } };
    nodes.forEach(go);
    // 줄 앞뒤 빈칸 정리
    for (let i = 0; i < a.length; i++) if (!a[i].br) { const p = a[i-1], q = a[i+1];
      if (!p || p.br || / $/.test(p.t || '')) a[i].t = a[i].t.replace(/^ /, ''); if (!q || q.br) a[i].t = a[i].t.replace(/ $/, ''); }
    return a.filter(x => x.br || x.t);
  }
  const lh = c => c.lineHeight === 'normal' ? parseFloat(c.fontSize) * 1.35 : parseFloat(c.lineHeight);
  function lines(nodes) { const r = document.createRange(); r.setStartBefore(nodes[0]); r.setEndAfter(nodes[nodes.length-1]);
    const b = r.getBoundingClientRect(); return {b, n: Math.max(1, Math.round(b.height / lh(cs(nodes[0].parentElement)) + .1))}; }
  function walk(e) {
    const c = cs(e); if (c.display === 'none' || c.visibility === 'hidden') return;
    const r = e.getBoundingClientRect(), tag = e.tagName.toLowerCase();
    if (tag === 'svg' || (tag === 'img' && /\.svg/.test(e.src))) { out.push({k: 'snap', r: R(r), alt: e.alt || (e.querySelector && e.querySelector('title') || {}).textContent || ''}); return; }
    if (tag === 'img') { out.push({k: 'img', r: R(r), src: decodeURIComponent(new URL(e.src).pathname), fit: c.objectFit, pos: c.objectPosition, rad: parseFloat(c.borderRadius) || 0,
        bw: parseFloat(c.borderTopWidth) || 0, bc: c.borderTopColor, bg: vis(c.backgroundColor) ? c.backgroundColor : null, alt: e.alt}); return; }
    if (tag === 'table') {
      const rows = [...e.rows].map(tr => ({h: tr.getBoundingClientRect().height, head: !!tr.closest('thead'), cells: [...tr.cells].map(td => ({
        bg: vis(cs(td).backgroundColor) ? cs(td).backgroundColor : null, runs: runs([...td.childNodes]), w: td.getBoundingClientRect().width, lh: lh(cs(td)), pl: parseFloat(cs(td).paddingLeft), pt: parseFloat(cs(td).paddingTop)}))}));
      out.push({k: 'table', r: R(r), rows}); return; }
    if (tag === 'ul') {
      const items = [...e.children].map(li => ({runs: runs([...li.childNodes]), lh: lh(cs(li)), gap: parseFloat(cs(li).marginTop) + (parseFloat(cs(li).marginBottom) || 0)}));
      out.push({k: 'list', r: R(r), items}); return; }
    const kids = [...e.childNodes].filter(n => n.nodeType === 1 || (n.nodeType === 3 && n.textContent.trim()));
    const only = kids.length && kids.every(inline) && kids.some(n => n.textContent.trim());
    const box = e !== S && hasBox(c);
    const align = c.textAlign, base = {align, lh: lh(c), href: link(e)};
    if (box) {
      const b = {k: 'box', r: R(r), bg: vis(c.backgroundColor) ? c.backgroundColor : null, rad: parseFloat(c.borderRadius) || 0, href: link(e), bw: parseFloat(c.borderTopWidth) || 0, bs: c.borderTopStyle, bc: c.borderTopColor};
      if (parseFloat(c.borderLeftWidth) > b.bw + 2) b.left = [parseFloat(c.borderLeftWidth), c.borderLeftColor];
      if (only) { b.runs = runs(kids); b.lh = base.lh; b.align = align; b.pad = ['Top','Right','Bottom','Left'].map(k => parseFloat(c['padding'+k])); b.n = lines(kids).n; out.push(b); return; }
      out.push(b);
    }
    let g = [];
    const flush = () => { if (g.some(n => n.textContent.trim())) { const L = lines(g), pr = e.getBoundingClientRect(), pl = parseFloat(c.paddingLeft) + parseFloat(c.borderLeftWidth), pw = parseFloat(c.paddingRight) + parseFloat(c.borderRightWidth);
        const flex = /flex/.test(c.display), x = flex ? L.b.left : pr.left + pl, w = flex ? L.b.width : pr.width - pl - pw;
        out.push({k: 'text', r: R({left: x, top: L.b.top, width: w, height: L.b.height}), n: L.n, tw: L.b.width, runs: runs(g), ...base}); } g = []; };
    for (const n of e.childNodes) {
      if (n.nodeType === 8) continue;
      if (n.nodeType === 3 || (n.nodeType === 1 && inline(n) && !hasBox(cs(n)) && !/flex|grid/.test(c.display))) { if (n.nodeType === 3 && !n.textContent.trim() && !g.length) continue; g.push(n); }
      else { flush(); if (n.nodeType === 1) walk(n); }
    }
    flush();
  }
  walk(S);
  return {bg: cs(S).backgroundColor, items: out};
})()"""


def col(c):
    v = [float(x) for x in re.findall(r'[\d.]+', c)]
    return RGBColor(*(int(x) for x in v[:3]))


E = lambda v: Emu(int(round(v * 9525)))
P = lambda v: Pt(round(v * .75 * 4) / 4)


def fill_par(p, runs, lh, align='left'):
    pPr = p._p.get_or_add_pPr(); pPr.set('eaLnBrk', '0'); pPr.set('latinLnBrk', '0')
    p.alignment = {'center': PP_ALIGN.CENTER, 'right': PP_ALIGN.RIGHT}.get(align, PP_ALIGN.LEFT)
    p.line_spacing = Pt(round(lh * .75, 1))
    for x in runs:
        if x.get('br'): p.add_line_break(); continue
        r = p.add_run(); r.text = x['t']; f = r.font
        f.name = FONT; f.size = P(x['size']); f.bold = x['bold']; f.color.rgb = col(x['color'])
        rPr = r._r.get_or_add_rPr(); rPr.set('lang', 'ko-KR')
        if x['sp']: rPr.set('spc', str(int(x['sp'] * 75)))
        ea = etree.SubElement(rPr, qn('a:ea')); ea.set('typeface', FONT)


def frame(tf, pad=(0, 0, 0, 0), wrap=True, anchor=MSO_ANCHOR.TOP):
    tf.word_wrap = wrap; tf.vertical_anchor = anchor
    tf.margin_top, tf.margin_right, tf.margin_bottom, tf.margin_left = (E(v) for v in pad)


def rect(sl, r, bg, rad=0, bw=0, bc=None, dash=False, full=None):
    x, y, w, h = r
    if bw: x += bw / 2; y += bw / 2; w -= bw; h -= bw
    s = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rad > 1 else MSO_SHAPE.RECTANGLE, E(x), E(y), E(w), E(h))
    if rad > 1: s.adjustments[0] = min(.5, rad / min(w, h))
    if bg: s.fill.solid(); s.fill.fore_color.rgb = col(bg)
    else: s.fill.background()
    if bw: s.line.color.rgb = col(bc); s.line.width = E(bw); s.line.dash_style = MSO_LINE.DASH if dash else None
    else: s.line.fill.background()
    s.shadow.inherit = False
    return s


def url(h):
    return h if h.startswith('http') else SITE + urllib.parse.quote(h)


def build(slides, snaps):
    prs = Presentation(); prs.slide_width, prs.slide_height = E(1280), E(720)
    prs.core_properties.title = '탐라in섬 프로젝트 발표'; prs.core_properties.author = '탐라in섬'
    prs.core_properties.last_modified_by = '탐라in섬'; prs.core_properties.comments = ''
    for k, d in enumerate(slides):
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        sl.background.fill.solid(); sl.background.fill.fore_color.rgb = col(d['bg'])
        for j, it in enumerate(d['items']):
            x, y, w, h = it['r']
            if it['k'] == 'box':
                s = rect(sl, it['r'], it['bg'], it['rad'], it['bw'] if it['bs'] != 'none' else 0, it['bc'], it['bs'] == 'dashed')
                if it.get('left'):
                    lw, lc = it['left']; rect(sl, [x, y + it['rad'] / 2, lw, h - it['rad']], lc)
                if it.get('runs'):
                    one = it['n'] <= 1 + sum('br' in x for x in it['runs'])
                    frame(s.text_frame, (0, 0, 0, 0) if one and it['align'] == 'center' or it['rad'] > 60 else (0, max(0, it['pad'][1] - 6), 0, it['pad'][3]), wrap=not one, anchor=MSO_ANCHOR.MIDDLE)
                    fill_par(s.text_frame.paragraphs[0], it['runs'], it['lh'], 'center' if it['rad'] > 60 else it['align'])
                if it.get('href'): s.click_action.hyperlink.address = url(it['href'])
            elif it['k'] == 'text':
                one = it['n'] <= 1 + sum('br' in x for x in it['runs'])
                nl = max(1, it['n']); hh = max(h, nl * it['lh']); top = y + h / 2 - hh / 2
                al = it['align'] if it['align'] in ('center', 'right') else 'left'
                s = sl.shapes.add_textbox(E(x), E(top), E(w + (0 if al != 'left' else 6)), E(hh))
                frame(s.text_frame, wrap=not one or al != 'left')
                fill_par(s.text_frame.paragraphs[0], it['runs'], it['lh'], al)
                if it.get('href'): s.click_action.hyperlink.address = url(it['href'])
            elif it['k'] == 'list':
                s = sl.shapes.add_textbox(E(x), E(y), E(w + 6), E(h)); frame(s.text_frame)
                for q, li in enumerate(it['items']):
                    p = s.text_frame.paragraphs[0] if q == 0 else s.text_frame.add_paragraph()
                    fill_par(p, li['runs'], li['lh'])
                    p.space_before = Pt(0 if q == 0 else li['gap'] * .75 / 2)
                    pPr = p._p.get_or_add_pPr(); pPr.set('marL', str(E(20))); pPr.set('indent', str(-E(20)))
                    bc = etree.SubElement(pPr, qn('a:buClr')); etree.SubElement(bc, qn('a:srgbClr')).set('val', 'F28C28')
                    etree.SubElement(pPr, qn('a:buFont')).set('typeface', 'Arial'); etree.SubElement(pPr, qn('a:buChar')).set('char', '•')
            elif it['k'] == 'table':
                rows = it['rows']; nc = max(len(r['cells']) for r in rows)
                gf = sl.shapes.add_table(len(rows), nc, E(x), E(y), E(w), E(h)); t = gf.table
                tp = t._tbl.tblPr
                for a in ('firstRow', 'bandRow'): tp.set(a, '0')
                sid = tp.find(qn('a:tableStyleId'))
                if sid is not None: sid.text = '{2D5ABB26-0587-4C30-8999-92F81FD0307C}'     # 꾸밈 없는 표
                for c in range(nc): t.columns[c].width = E(rows[0]['cells'][c]['w'])
                for a, r in enumerate(rows):
                    t.rows[a].height = E(r['h'])
                    for c, ce in enumerate(r['cells']):
                        cell = t.cell(a, c); cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                        cell.margin_left = E(ce['pl']); cell.margin_right = E(4); cell.margin_top = cell.margin_bottom = E(2)
                        cell.text_frame.word_wrap = True
                        fill_par(cell.text_frame.paragraphs[0], ce['runs'], ce['lh'])
                        cell.fill.solid(); cell.fill.fore_color.rgb = col(ce['bg']) if ce['bg'] else RGBColor(255, 255, 255)
                        tc = cell._tc.get_or_add_tcPr()
                        ln = etree.Element(qn('a:lnB'), w='9525'); sf = etree.SubElement(ln, qn('a:solidFill')); etree.SubElement(sf, qn('a:srgbClr')).set('val', 'EDE6D7')
                        tc.insert(0, ln)
            elif it['k'] == 'img':
                f = DOCS / it['src'].lstrip('/'); im = Image.open(f); iw, ih = im.size
                if it['bg']: rect(sl, it['r'], it['bg'], it['rad'])
                buf = f
                if f.stat().st_size > 700_000:      # 큰 그림은 보기 좋은 크기로 줄여요
                    im = im.convert('RGB'); im.thumbnail((1700, 1700), Image.LANCZOS); buf = io.BytesIO(); im.save(buf, 'JPEG', quality=88); buf.seek(0)
                p = sl.shapes.add_picture(str(buf) if buf is f else buf, E(x), E(y), E(w), E(h))
                if it['fit'] == 'cover':
                    a, b = w / h, iw / ih
                    if b > a: p.crop_left = p.crop_right = (1 - a / b) / 2
                    else:
                        cut = 1 - b / a; tp = cut * float(it['pos'].split()[-1].rstrip('%')) / 100; p.crop_top, p.crop_bottom = tp, cut - tp
                if it['rad']:
                    p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
                    g = p._element.spPr.find(qn('a:prstGeom')); av = g.find(qn('a:avLst'))
                    if av is None: av = etree.SubElement(g, qn('a:avLst'))
                    for o in list(av): av.remove(o)
                    etree.SubElement(av, qn('a:gd'), name='adj', fmla=f"val {int(min(.5, it['rad'] / min(w, h)) * 100000)}")
                if it['bw']: p.line.color.rgb = col(it['bc']); p.line.width = E(it['bw'])
                p._element.nvPicPr.cNvPr.set('descr', it['alt'])
            else:
                p = sl.shapes.add_picture(io.BytesIO(snaps[k, j]), E(x), E(y), E(w), E(h)); p._element.nvPicPr.cNvPr.set('descr', it['alt'])
    prs.save(OUT)


def main():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(DOCS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    prof = tempfile.mkdtemp(prefix='edge-deck-'); b = None
    edge = subprocess.Popen([EDGE, '--headless=new', '--remote-debugging-port=0', f'--user-data-dir={prof}', '--hide-scrollbars', '--no-first-run', '--lang=ko', 'about:blank'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(75):
            try:
                port = open(os.path.join(prof, 'DevToolsActivePort')).readline().strip()
                page = next(p for p in json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=5)) if p['type'] == 'page'); break
            except Exception: time.sleep(.2)
        b = WS(page['webSocketDebuggerUrl']); b.s.settimeout(40)
        b.call('Emulation.setDeviceMetricsOverride', width=1280, height=720, deviceScaleFactor=1, mobile=False)
        b.call('Page.navigate', url=f'http://127.0.0.1:{srv.server_port}/' + urllib.parse.quote('발표.html'))
        for _ in range(100):
            time.sleep(.2)
            if b.js("document.readyState === 'complete' && typeof go === 'function'"): break
        b.js(f"document.head.appendChild(Object.assign(document.createElement('style'), {{textContent: {json.dumps(CSS)}}}))")
        n = b.js('total'); slides, snaps = [], {}
        if SHOTS: SHOTS.mkdir(parents=True, exist_ok=True)
        for k in range(n):
            b.js(f"(go({k}), Promise.all([...document.querySelectorAll('.slide.on img')].map(i => i.decode().catch(() => 0))).then(() => 1))")
            d = b.js(READ); slides.append(d)
            for j, it in enumerate(d['items']):
                if it['k'] == 'snap':
                    x, y, w, h = it['r']
                    snaps[k, j] = base64.b64decode(b.call('Page.captureScreenshot', format='png', clip=dict(x=x, y=y, width=w, height=h, scale=2.5))['data'])
            if SHOTS: (SHOTS / f'{k + 1:02}.png').write_bytes(base64.b64decode(b.call('Page.captureScreenshot', format='png')['data']))
    finally:
        try: b.call('Browser.close')
        except Exception: edge.kill()
        time.sleep(1); shutil.rmtree(prof, ignore_errors=True); srv.shutdown()
    build(slides, snaps)
    print(f'완성: {OUT} · {len(slides)}장 · {OUT.stat().st_size / 1e6:.1f}MB')


if __name__ == '__main__':
    main()
