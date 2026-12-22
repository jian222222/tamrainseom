# -*- coding: utf-8 -*-
"""직접 발표용 자료 만들기
   1) 발표직접/탐라in섬_직접발표.pptx  (슬라이드 7장 + 발표자 메모에 대본)
   2) docs/발표직접대본.html            (보고 바로 읽는 대본, 휴대폰·인쇄용)

   쓰는 법:  python make_live.py
   docs/video/시연영상.mp4 가 있으면 파워포인트 5장에 영상을 넣고,
   없으면 시연 캡처 4장을 대신 넣어요. 영상을 넣은 뒤 한 번 더 돌리면 돼요.
"""
import copy, html, os, subprocess, sys, tempfile
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, 'docs')
IMG = os.path.join(DOCS, 'images')
VIDEO = os.path.join(DOCS, 'video', '시연영상.mp4')
OUT_PPTX = os.path.join(HERE, '탐라in섬_직접발표.pptx')
OUT_HTML = os.path.join(DOCS, '발표직접대본.html')

# ---------------------------------------------------------------- 대본
# ('go', 글)  : → 를 눌러 다음 장으로 넘어가면서 읽기 (각 장의 첫 줄)
# ('say', 글) : 누르지 않고 이어서 읽기
# ('tap', 글) : → 를 한 번 누르고 읽기 (장 안의 움직임)
# ('vid', 시각, 장면, 글) : 시연 영상에 나오는 더빙 (발표자는 읽지 않아요)
# ('tip', 글) : 발표자에게만 보이는 도움말
SCRIPT = [
    {'title': '문제', 'time': '31초', 'lines': [
        ('say', '안녕하세요, 탐라인섬입니다. 제주의 옛 이름 \'탐라\'에, \'섬 안의 섬\'이라는 뜻을 담았습니다.'),
        ('say', '제주에는 본섬 말고도 작은 섬들이 많습니다. 이 섬들을 사람들에게 소개하고 싶어서 기획하게 되었습니다. 그 첫 번째 섬이 추자도입니다. 이름은 익숙하지만, 막상 무엇이 있는지는 잘 알려지지 않은 섬입니다.'),
        ('tap', '가상 설문에서 섬 여행을 망설이는 이유 1위는 "뭐가 있는지 몰라서", 46퍼센트였습니다.'),
        ('tap', '추자도 특산품을 떠올리지 못한 사람은 86퍼센트였습니다.'),
    ]},
    {'title': '직접 찍은 사진', 'time': '7초', 'lines': [
        ('go', '(말없이 이 장으로 넘기고, → 를 한 번 더 눌러 사진을 띄워요)'),
        ('tap', '여기가 추자도입니다. 너무 예쁘지 않나요? 제가 직접 가서 찍은 사진입니다.'),
    ]},
    {'title': '해결', 'time': '34초', 'lines': [
        ('go', '굴비 하면 영광이지만, 그 참조기는 추자도 바다에서 많이 잡힙니다.'),
        ('say', '그래서 참굴비는 추러비로, 멸치액젓은 멸치몽으로 만들었습니다. 이 섬 친구들을 만나러 가는 여행 웹사이트입니다.'),
        ('tap', '명소에 가면 우표 도장을 받고,'),
        ('tap', '수첩에 스티커와 한 줄, 사진을 남깁니다.'),
        ('tap', '배 시간, 숙소, 점심이 궁금할 때는 챗봇 추러비에게 물어보면 바로 답해 줍니다.'),
        ('tap', '굿즈와 특산품은 섬에서 바로 사도 되고, 무겁게 들고 다닐 필요 없이 추러비가 쓴 카드와 함께 소포로 받을 수 있습니다.'),
    ]},
    {'title': '시연 안내', 'time': '5초', 'lines': [
        ('go', '영상으로 보여 드리겠습니다. QR을 찍어 같이 보셔도 됩니다.'),
    ]},
    {'title': '시연 영상', 'time': '42초', 'lines': [
        ('go', '(말없이 이 장으로 넘기고, → 를 한 번 더 눌러 영상을 틀어요. 설명은 더빙이 대신 해요)'),
        ('vid', '0:00', '첫 화면', '사이트에 들어오면 추러비가 먼저 편지를 보냅니다. 가는 길, 볼거리, 먹거리가 한눈에 보여요.'),
        ('vid', '0:10', '우표 도장', '명소에 도착하면 도장 체험을 누르고 우표 도장을 받습니다. 기록장에 붙이면 여행 수첩에 바로 남아요.'),
        ('vid', '0:20', '추러비에게 물어봐', '여행 준비는 추러비에게 물어보세요. 하추자에 편의점이 있는지 물으면, 확인된 정보로만 답해요.'),
        ('vid', '0:30', '선물 카드', '여행이 끝나면 섬에서 소포를 보냅니다. 받는 사람과 이유만 고르고 카드 만들기를 누르면, 추러비가 카드를 써 줘요.'),
        ('tip', '더빙이 끝나면 한 박자 쉬고 → 를 눌러 다음 장으로 넘겨요. 소리가 안 나오면 위의 더빙 글을 직접 읽어요.'),
    ]},
    {'title': '배운 점', 'time': '23초', 'lines': [
        ('go', '챗봇을 만들면서, 모르는 질문에는 어떻게 답할지 고민했습니다.'),
        ('tap', '그래서 "택시 있어?"처럼 아직 확인하지 못한 것은, 확인 중이라고 답하게 했습니다.'),
        ('tap', '편의점도 원래는 확인 중이라고 답했습니다. 그런데 제가 직접 가서 확인하고 알려 주니, 이제는 위치까지 답해 줍니다.'),
        ('tap', '이 과정에서 틀린 안내보다 모른다는 말이 낫고, 직접 가 보는 것이 가장 정확하다는 걸 배웠습니다.'),
    ]},
    {'title': '마무리', 'time': '15초', 'lines': [
        ('go', '섬 하나씩, 친구 하나씩.'),
        ('tap', '추자도는 첫 번째 섬입니다. 다음은 가파도, 그다음은 마라도. 제주 안에 숨은 작은 섬들을 하나씩 알리는 것이 제 목표입니다.'),
        ('tap', '감사합니다.'),
    ]},
]

# ---------------------------------------------------------------- 색과 단위
INK, TANG, TANG_DEEP = '1F3A4D', 'F28C28', 'B5500C'
MIST, PAPER, IVORY, SHORE, SOFT, LINE = 'E6F0EE', 'FBF7EF', 'F8F3E6', 'BFD9D4', '4A5D6B', 'E7DFCF'
NIGHT, NIGHT2, PEACH = '16293A', '0F1E2B', 'FFD3A8'
FONT = '맑은 고딕'
PX = 7620                       # 웹 무대 1600×900 의 1px = 7620 EMU (13.333in 폭)
px = lambda v: Emu(int(v * PX))
pt = lambda v: Pt(v * 0.6)      # 웹 글자 크기(px) → 파워포인트 pt
rgb = RGBColor.from_string


def bg(slide, color):
    f = slide.background.fill
    f.solid(); f.fore_color.rgb = rgb(color)


def box(shapes, x, y, w, h, fill=None, line=None, lw=3, radius=24, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = shapes.add_shape(shape, px(x), px(y), px(w), px(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = min(0.5, radius / min(w, h))
    if fill: s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    else: s.fill.background()
    if line: s.line.color.rgb = rgb(line); s.line.width = Emu(int(lw * PX))
    else: s.line.fill.background()
    s.shadow.inherit = False
    s.text_frame.text = ''
    return s


def text(shapes, x, y, w, h, parts, size=30, color=INK, bold=False, align='l', anchor='t', spacing=1.15, shape=None):
    """parts: 글 또는 [(글, {color,bold,size}), ...] · 줄바꿈은 \n"""
    s = shape or shapes.add_textbox(px(x), px(y), px(w), px(h))
    tf = s.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE}[anchor]
    if isinstance(parts, str): parts = [(parts, {})]
    p = tf.paragraphs[0]
    first = True
    for t, o in parts:
        for k, seg in enumerate(t.split('\n')):
            if k: p = tf.add_paragraph()
            if k or first:
                p.alignment = {'l': PP_ALIGN.LEFT, 'c': PP_ALIGN.CENTER, 'r': PP_ALIGN.RIGHT}[o.get('align', align)]
                p.line_spacing = spacing
            first = False
            if not seg: continue
            r = p.add_run(); r.text = seg
            f = r.font; f.name = FONT; f.size = pt(o.get('size', size))
            f.bold = o.get('bold', bold); f.color.rgb = rgb(o.get('color', color))
            r._r.get_or_add_rPr().set('lang', 'ko-KR')
            ea = r._r.get_or_add_rPr().find(qn('a:ea'))
            if ea is None:
                ea = etree.SubElement(r._r.get_or_add_rPr(), qn('a:ea'))
            ea.set('typeface', FONT)
    return s


def pill(shapes, x, y, label, size=30, fill='FFFFFF', line=TANG, color=TANG_DEEP, padx=24, h=50):
    w = int(len(label) * size * 1.0 + padx * 2)
    b = box(shapes, x, y, w, h, fill=fill, line=line, lw=2, radius=h / 2)
    text(None, 0, 0, 0, 0, label, size=size, color=color, bold=True, align='c', anchor='m', shape=b)
    return b


def picture(shapes, path, x, y, w, h, crop=True):
    """칸(w×h)을 꽉 채우게 가운데를 잘라 넣어요"""
    iw, ih = Image.open(path).size
    p = shapes.add_picture(path, px(x), px(y), px(w), px(h))
    if crop:
        r_box, r_img = w / h, iw / ih
        if r_img > r_box:      # 그림이 더 넓으면 좌우를 잘라요
            c = (1 - r_box / r_img) / 2; p.crop_left = p.crop_right = c
        elif r_img < r_box:
            c = (1 - r_img / r_box) / 2; p.crop_top = p.crop_bottom = c
    return p


def round_picture(p, ratio):
    """사진 모서리를 둥글게"""
    p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
    g = p._element.spPr.find(qn('a:prstGeom')); av = g.find(qn('a:avLst'))
    if av is None: av = etree.SubElement(g, qn('a:avLst'))
    for old in list(av): av.remove(old)
    etree.SubElement(av, qn('a:gd'), name='adj', fmla=f'val {int(ratio * 100000)}')


def num(slide, k, color=SOFT):
    text(slide.shapes, 1400, 836, 144, 40, f'{k} / {len(SCRIPT)}', size=26, color=color, align='r')


def notes(slide, k):
    """발표자 메모: 그 장의 대본 (▶ = → 한 번 누르기)"""
    sc = SCRIPT[k]; out = [f'[{k + 1}. {sc["title"]} · {sc["time"]}]']
    for ln in sc['lines']:
        if ln[0] == 'go': out.append(('▶ (다음 장) ' if k else '') + ln[1])
        elif ln[0] == 'tap': out.append('▶ ' + ln[1])
        elif ln[0] == 'say': out.append(ln[1])
        elif ln[0] == 'vid': out.append(f'[더빙 {ln[1]} {ln[2]}] {ln[3]}')
        elif ln[0] == 'tip': out.append('※ ' + ln[1])
    slide.notes_slide.notes_text_frame.text = '\n'.join(out)


# ---------------------------------------------------------------- 클릭 움직임 (나타나기·흐리게)
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'


def add_clicks(slide, groups):
    """groups: [[shape, ...], ...] 클릭 한 번에 한 묶음씩 흐리게 나타나요"""
    if not groups: return
    ids = iter(range(3, 1000))
    clicks = []
    for g in groups:
        pars = []
        for j, shp in enumerate(g):
            sid = shp.shape_id
            a, b, c = next(ids), next(ids), next(ids)
            node = 'clickEffect' if j == 0 else 'withEffect'
            pars.append(f'''<p:par><p:cTn id="{a}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" nodeType="{node}">
<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:set><p:cBhvr><p:cTn id="{b}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>
<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{c}" dur="500"/><p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl></p:cBhvr></p:animEffect>
</p:childTnLst></p:cTn></p:par>''')
        o1, o2 = next(ids), next(ids)
        clicks.append(f'''<p:par><p:cTn id="{o1}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="{o2}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{''.join(pars)}</p:childTnLst></p:cTn></p:par>
</p:childTnLst></p:cTn></p:par>''')
    xml = f'''<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>
<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{''.join(clicks)}</p:childTnLst></p:cTn>
<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>
<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>
</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'''
    sld = slide._element
    old = sld.find(P + 'timing')
    if old is not None: sld.remove(old)
    sld.insert(list(sld).index(sld.find(P + 'clrMapOvr')) + 1, etree.fromstring(xml))


def add_fade(slide):
    """장이 바뀔 때 부드럽게 (흐리게 넘기기)"""
    sld = slide._element
    t = etree.fromstring('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med"><p:fade/></p:transition>')
    sld.insert(list(sld).index(sld.find(P + 'clrMapOvr')) + 1, t)


def group(slide):
    return slide.shapes.add_group_shape()


# ---------------------------------------------------------------- 슬라이드 만들기
def build():
    prs = Presentation()
    prs.slide_width, prs.slide_height = px(1600), px(900)
    blank = prs.slide_layouts[6]
    S = []

    # 1. 문제 ---------------------------------------------------------
    def problem_page():
        s = prs.slides.add_slide(blank); bg(s, PAPER); sh = s.shapes
        pill(sh, 104, 84, '문제')
        text(sh, 104, 150, 1300, 110, [('추자도', {'color': TANG}), (', 왜 가야 할까?', {})], size=84, bold=True)
        text(sh, 1300, 44, 244, 50, [('탐라', {'color': INK}), ('in', {'color': TANG}), ('섬', {'color': INK})], size=40, bold=True, align='r')
        return s, sh

    s, sh = problem_page()
    text(sh, 104, 270, 1392, 60, '이름은 알아도 무엇을 보고, 무엇을 먹을지 몰라서 가지 않는 섬', size=40, color=SOFT)
    clicks = []
    for k, (v, lab) in enumerate([('46%', '섬 여행을 망설이는 이유 1위\n"뭐가 있는지 몰라서"'), ('86%', '추자도 특산품을\n떠올리지 못했다')]):
        g = group(s); x = 104 + k * 720
        box(g.shapes, x, 370, 672, 390, fill='FFFFFF', line=LINE, radius=28)
        text(g.shapes, x + 30, 392, 612, 190, v, size=160, color=TANG, bold=True, align='c')
        text(g.shapes, x + 30, 600, 612, 130, lab, size=40, bold=True, spacing=1.25, align='c')
        clicks.append([g])
    text(sh, 104, 832, 800, 40, '설문 50명 (가상 응답) 기준', size=24, color=SOFT)
    num(s, 1); add_clicks(s, clicks); S.append(s)

    # 2. 직접 찍은 사진 ------------------------------------------------
    s, sh = problem_page()
    photos = []
    for k, f in enumerate(['cliff', 'village', 'sea', 'harbor']):
        g = group(s); x = 104 + k * 356
        box(g.shapes, x, 310, 324, 432, fill='FFFFFF', line=LINE, lw=1.5, radius=24)
        p = picture(g.shapes, os.path.join(IMG, 'photo', f'chujado-{f}.jpg'), x + 10, 320, 304, 412)
        round_picture(p, 14 / 304)
        g.rotation = 1.2 if k % 2 else -1.2
        photos.append(g)
    text(sh, 104, 832, 800, 40, '추자도에서 직접 찍은 사진', size=24, color=SOFT)
    num(s, 2); add_clicks(s, [photos]); S.append(s)   # 한 번 누르면 4장이 함께

    # 3. 해결 ---------------------------------------------------------
    s = prs.slides.add_slide(blank); bg(s, PAPER); sh = s.shapes
    box(sh, 104, 130, 540, 410, fill='FFFFFF', radius=32)
    picture(sh, os.path.join(IMG, 'pitch-hero.png'), 114, 140, 520, 390)
    for k, (b, t) in enumerate([('추러비', '추자도 참굴비'), ('멸치몽', '멸치액젓')]):
        c = box(sh, 104 + k * 278, 560, 262, 100, fill='FFFFFF', line=LINE, radius=20)
        text(None, 0, 0, 0, 0, [(b + '\n', {'color': TANG_DEEP, 'size': 36, 'bold': True}), (t, {'size': 26})],
             size=26, color=SOFT, align='c', anchor='m', spacing=1.1, shape=c)
    c = box(sh, 104, 676, 540, 110, fill='FFE9D1', line=TANG, radius=20)
    text(None, 0, 0, 0, 0, '굴비 하면 영광이지만,\n그 참조기는 추자도 바다에서 잡혀요', size=28, color=INK, bold=True, align='c', anchor='m', spacing=1.2, shape=c)
    pill(sh, 692, 130, '해결')
    text(sh, 692, 196, 820, 200, [('추러비가\n', {}), ('추자도', {'color': TANG}), ('에서 기다려', {})], size=80, bold=True, spacing=1.1)
    text(sh, 692, 400, 820, 60, '섬 친구를 만나러 가는 여행 웹사이트', size=40, color=SOFT)
    clicks = []
    feats = [('①', '우표 도장', '명소에서 도장 받기'), ('②', '여행 수첩', '스티커·한 줄·사진'),
             ('③', '추러비에게 물어봐', '배·숙소·점심 질문'), ('④', '섬에서 온 소포', '굿즈와 선물 카드')]
    for k, (n, b, t) in enumerate(feats):
        g = group(s); x = 692 + (k % 2) * 414; y = 490 + (k // 2) * 150
        box(g.shapes, x, y, 392, 130, fill='FFFFFF', line=LINE, radius=24)
        text(g.shapes, x + 24, y + 20, 360, 54, [(n + ' ', {'color': TANG}), (b, {})], size=33, bold=True)
        text(g.shapes, x + 24, y + 76, 360, 40, t, size=28, color=SOFT)
        clicks.append([g])
    num(s, 3); add_clicks(s, clicks); S.append(s)

    # 4. 시연 안내 -----------------------------------------------------
    s = prs.slides.add_slide(blank); bg(s, INK); sh = s.shapes
    pill(sh, 104, 170, '시연', fill=INK, color=PEACH)
    text(sh, 104, 236, 640, 90, '직접 둘러보기', size=68, color=PAPER, bold=True)
    for k, t in enumerate(['첫 화면 · 추러비의 편지', '스탬프 · 우표 도장', '추러비에게 물어봐', '선물가게 · 선물 카드']):
        y = 360 + k * 96
        box(sh, 104, y, 600, 82, fill='2C4759', radius=20)
        c = box(sh, 124, y + 13, 56, 56, fill=TANG, shape=MSO_SHAPE.OVAL)
        text(None, 0, 0, 0, 0, str(k + 1), size=30, color='FFFFFF', bold=True, align='c', anchor='m', shape=c)
        text(sh, 200, y, 490, 82, t, size=32, color=PAPER, bold=True, anchor='m')
    picture(sh, os.path.join(IMG, 'qr-card.png'), 760, 170, 740, 506, crop=False)
    num(s, 4, color=SHORE); S.append(s)

    # 5. 시연 영상 -----------------------------------------------------
    s = prs.slides.add_slide(blank); bg(s, NIGHT); sh = s.shapes
    pill(sh, 60, 22, '시연', fill=NIGHT, color=PEACH, size=26, h=44)
    box(sh, 60, 84, 1480, 746, fill=NIGHT2, radius=20)
    if os.path.exists(VIDEO):
        add_video(s, VIDEO, 60, 84, 1480, 746)
    else:
        demos = ['1-첫화면.png', '2-1-스탬프-도장.png', '3-추러비에게-물어봐.png', '4-1-선물카드-고르기.png']
        caps = ['1 추러비의 편지', '2 우표 도장', '3 추러비에게 물어봐', '4 선물 카드']
        for k, (f, c) in enumerate(zip(demos, caps)):
            x = 86 + (k % 2) * 726; y = 110 + (k // 2) * 360
            picture(sh, os.path.join(IMG, 'demo', f), x, y, 702, 340)
            pill(sh, x + 14, y + 14, c, fill=TANG, line=TANG, color='FFFFFF', size=24, h=42, padx=16)
    num(s, 5, color=SHORE); S.append(s)

    # 6. 배운 점 -------------------------------------------------------
    s = prs.slides.add_slide(blank); bg(s, PAPER); sh = s.shapes
    pill(sh, 104, 84, '배운 점')
    text(sh, 104, 150, 1400, 110, [('모르는 건 모른다고 말하는 ', {}), ('추러비', {'color': TANG})], size=76, bold=True)
    box(sh, 104, 300, 668, 470, fill='FFFFFF', line=LINE, radius=32)
    clicks = []
    talks = [('택시 있어?', '그건 아직 확인 중이라\n정확히 말해 줄 수 없어.', None),
             ('하추자에 편의점 있어?', "신양항 바로 옆에 '레몬비'라는\n편의점이 있어.", '기획자가 직접 다녀와서 확인')]
    y = 326
    for q, a, small in talks:
        g = group(s)
        qw = int(len(q) * 30 + 60)
        b = box(g.shapes, 748 - qw, y, qw, 60, fill=INK, radius=20)
        text(None, 0, 0, 0, 0, q, size=30, color='FFFFFF', align='c', anchor='m', shape=b)
        ah = 110 if not small else 150
        b = box(g.shapes, 128, y + 76, 540, ah, fill=MIST, radius=20)
        parts = [(a, {})] + ([('\n' + small, {'color': TANG_DEEP, 'size': 22, 'bold': True, 'align': 'r'})] if small else [])
        text(None, 0, 0, 0, 0, parts, size=30, align='l', anchor='m', spacing=1.25, shape=b)
        b.text_frame.margin_left = b.text_frame.margin_right = px(22)
        clicks.append([g]); y += 76 + ah + 22
    g = group(s)
    learn = [('확인된 정보만 답하게 하기', '틀린 안내보다 "아직 확인 중"이 낫다'),
             ('가장 정확한 자료는 직접 다녀온 경험', '검색에 없던 편의점·카드 결제를\n현장에서 확인')]
    for k, (b, t) in enumerate(learn):
        y = 310 + k * 220
        c = box(g.shapes, 828, y + 6, 50, 50, fill=TANG, shape=MSO_SHAPE.OVAL)
        text(None, 0, 0, 0, 0, str(k + 1), size=30, color='FFFFFF', bold=True, align='c', anchor='m', shape=c)
        text(g.shapes, 900, y, 620, 200, [(b + '\n', {'bold': True, 'size': 36}), (t, {'color': SOFT, 'size': 32})], size=32, spacing=1.3)
    clicks.append([g])
    num(s, 6); add_clicks(s, clicks); S.append(s)

    # 7. 마무리 --------------------------------------------------------
    s = prs.slides.add_slide(blank); bg(s, IVORY); sh = s.shapes
    pill(sh, 800 - 59, 84, '마무리')
    text(sh, 100, 150, 1400, 100, [('섬', {'color': TANG}), (' 하나씩, ', {}), ('친구', {'color': TANG}), (' 하나씩', {})], size=68, bold=True, align='c')
    goods = ['gift-churobi-keyring.jpg', 'gift-island-sticker-set.jpg', 'gift-chamgulbi-box.jpg', 'gift-myeolchimong-fish-sauce.jpg']
    for k, f in enumerate(goods):
        picture(sh, os.path.join(IMG, f), 200 + k * 307, 280, 279, 279)
    g = group(s)
    xs = 335
    for k, (lab, now) in enumerate([('#01 추자도', True), ('#02 가파도', False), ('#03 마라도', False)]):
        x = xs + k * 330
        b = box(g.shapes, x, 610, 270, 76, fill=TANG if now else 'FFFFFF', line=TANG if now else LINE, radius=38)
        text(None, 0, 0, 0, 0, lab, size=42, color='FFFFFF' if now else SOFT, bold=True, align='c', anchor='m', shape=b)
        if k < 2: text(g.shapes, x + 276, 616, 54, 64, '→', size=42, color=SOFT, align='c', anchor='m')
    clicks = [[g]]
    t = text(sh, 100, 730, 1400, 70, '감사합니다 · 탐라in섬', size=48, color=SOFT, bold=True, align='c')
    clicks.append([t])
    num(s, 7); add_clicks(s, clicks); S.append(s)

    for k, s in enumerate(S):
        notes(s, k); add_fade(s)
    prs.save(OUT_PPTX)
    return OUT_PPTX


def add_video(slide, path, x, y, w, h):
    """영상 비율에 맞춰 칸 가운데에 넣고, 첫 장면을 미리보기로 써요.
       → (클릭)을 한 번 누르면 재생, 한 번 더 누르면 다음 장. 재생 중 잠시 멈춤은 Alt+P"""
    probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration',
                            '-of', 'default=nw=1', path], capture_output=True, text=True).stdout
    info = dict(l.split('=', 1) for l in probe.split() if '=' in l)
    vw, vh, dur = int(info['width']), int(info['height']), float(info['duration'])
    r = min(w / vw, h / vh); dw, dh = vw * r, vh * r
    poster = os.path.join(tempfile.gettempdir(), 'tamra_poster.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.5', '-i', path, '-frames:v', '1', poster], check=True)
    mv = slide.shapes.add_movie(path, px(x + (w - dw) / 2), px(y + (h - dh) / 2), px(dw), px(dh),
                                poster_frame_image=poster, mime_type='video/mp4')
    sid, ms = mv.shape_id, int(dur * 1000)
    seq = etree.fromstring(f'''<p:seq xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" concurrent="1" nextAc="seek"><p:cTn id="10" dur="indefinite" nodeType="mainSeq"><p:childTnLst>
<p:par><p:cTn id="11" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="12" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="13" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="clickEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="14" dur="{ms}" fill="hold"/><p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl></p:cBhvr></p:cmd>
</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>
</p:childTnLst></p:cTn>
<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>
<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>''')
    root = slide._element.find(P + 'timing').find(P + 'tnLst').find(P + 'par').find(P + 'cTn').find(P + 'childTnLst')
    root.insert(0, seq)


# ---------------------------------------------------------------- 대본 웹페이지
def build_html():
    e = html.escape
    sec = []
    for k, sc in enumerate(SCRIPT):
        rows = []
        for ln in sc['lines']:
            if ln[0] == 'go':
                tag = '<span class="key go">→ 다음 장</span>' if k else ''
                rows.append(f'<p class="ln">{tag}{e(ln[1])}</p>')
            elif ln[0] == 'tap':
                rows.append(f'<p class="ln"><span class="key">→</span>{e(ln[1])}</p>')
            elif ln[0] == 'say':
                rows.append(f'<p class="ln">{e(ln[1])}</p>')
            elif ln[0] == 'vid':
                rows.append(f'<p class="ln dub"><span class="cue">더빙 {e(ln[1])} · {e(ln[2])}</span>{e(ln[3])}</p>')
            elif ln[0] == 'tip':
                rows.append(f'<p class="tip">※ {e(ln[1])}</p>')
        sec.append(f'''<section><h2><b>{k + 1}</b>{e(sc["title"])} <small>약 {e(sc["time"])}</small></h2>
{chr(10).join(rows)}
</section>''')
    page = f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>탐라in섬 · 직접 발표 대본</title>
<link rel="icon" type="image/png" sizes="32x32" href="icons/favicon-32.png">
<style>
/* 이 파일은 발표직접/make_live.py 가 만들어요. 대본을 고칠 때는 그 파일의 SCRIPT 를 고친 뒤 다시 돌려요 */
:root{{--ink:#1F3A4D;--tang:#F28C28;--deep:#B5500C;--soft:#4A5D6B;--line:#E7DFCF;--paper:#FBF7EF}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Noto Sans KR','맑은 고딕',sans-serif;background:var(--paper);color:var(--ink);word-break:keep-all;line-height:1.7}}
main{{max-width:860px;margin:0 auto;padding:28px 20px 60px}}
h1{{font-size:26px}}
.how{{margin:12px 0 22px;font-size:16px;color:var(--soft);background:#fff;border:2px solid var(--line);border-radius:14px;padding:12px 16px}}
.how .key{{font-size:14px}}
section{{background:#fff;border:2px solid var(--line);border-radius:18px;padding:18px 22px;margin-top:16px;break-inside:avoid}}
h2{{font-size:20px;display:flex;align-items:center;gap:10px;margin-bottom:8px}}
h2 b{{width:34px;height:34px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-size:18px}}
h2 small{{font-size:15px;color:var(--soft);font-weight:400}}
.ln{{font-size:25px;font-weight:500;margin-top:10px}}
.key{{display:inline-block;background:var(--tang);color:#fff;font-weight:700;font-size:19px;border-radius:8px;padding:0 10px;margin-right:10px;vertical-align:3px;line-height:1.6}}
.key.go{{background:var(--ink)}}
.cue{{display:block;font-size:16px;font-weight:700;color:var(--deep)}}
.ln.dub{{font-size:18px;font-weight:400;color:var(--soft)}}
.tip{{font-size:16px;color:var(--soft);margin-top:12px;background:#FFF5EA;border-radius:10px;padding:8px 12px}}
.end{{text-align:center;color:var(--soft);font-size:15px;margin-top:24px}}
@media print{{body{{background:#fff}} main{{padding:0}} .ln{{font-size:17pt}} section{{border-color:#ccc}}}}
</style>
</head>
<body>
<main>
<h1>탐라in섬 · 직접 발표 대본 (약 2분 40초)</h1>
<p class="how"><span class="key go">→ 다음 장</span>다음 장으로 넘기고 읽기 &nbsp; <span class="key">→</span>한 번 누르고 읽기 &nbsp; 표시가 없으면 이어서 읽기<br>
슬라이드: <a href="발표직접.html">발표직접.html</a> (웹) 또는 탐라in섬_직접발표.pptx (파워포인트, 발표자 메모에 같은 대본)</p>
{chr(10).join(sec)}
<p class="end">천천히, 문장 끝에서 한 박자 쉬기</p>
</main>
</body>
</html>
'''
    open(OUT_HTML, 'w', encoding='utf-8', newline='\n').write(page)
    return OUT_HTML


if __name__ == '__main__':
    print(build())
    print(build_html())
    print('영상 넣음' if os.path.exists(VIDEO) else '영상 없음: 시연 캡처 4장을 넣었어요')
