/*
  탐라in섬 AI 도우미 — AI에게 보낼 요청을 만들고, 받은 답을 검사해요.

  - 설정은 config.js(window.TAMRA_AI_CONFIG)에서만 읽어요.
  - 연결 안 함이거나, 답이 없거나, 답이 규칙에 어긋나면 화면이 넘겨준 기본 문구(fallback)를 그대로 돌려줘요.
    그래서 화면은 언제나 글이 비지 않아요.

  요청 모양 (우리 서버로 POST, JSON)
  {
    "feature": "stamp_line" | "gift_card" | "trip_chat",
    "system":  "prompts/system-prompt.md 내용",
    "material": { "common": {...}, "<feature>": {...} },   ← ai/material.json에서 필요한 부분만
    "input":   { 사용자가 고르거나 입력한 것 + 사이트가 아는 것 },
    "answer_format": { ... }
  }
  답 모양 (서버가 AI의 JSON 답을 그대로 돌려줘요)
  stamp_line → {"line": "..."}
  gift_card  → {"card": "...", "sign": "..."}
  trip_chat  → {"answer": "...", "found": true|false, "link": "ferry"|"olle"|"rest"|""}
  답할 수 없을 때 → {"skip": true}
*/
(function () {
  const cfg = window.TAMRA_AI_CONFIG || { enabled: false };
  const FEATURE_KEY = { stamp_line: 'stampLine', gift_card: 'giftCard', trip_chat: 'tripChat' };
  const FORMATS = {
    stamp_line: { line: '추러비의 한마디, 40자 안쪽' },
    gift_card: { card: '카드 본문, 100자 안쪽, 줄바꿈은 \\n', sign: '― 추자도에서, 추러비가 | ― 추자도 멸치몽이' },
    trip_chat: { answer: '추러비의 답, 120자 안쪽 | 정보가 없으면 "저장된 정보에는 없어요."', found: 'true | false', link: 'ferry | olle | rest | 빈칸' }
  };
  const SIGNS = ['― 추자도에서, 추러비가', '― 추자도 멸치몽이'];

  /* 파일은 한 번만 불러 와요 */
  const cache = {};
  function load(url, type) {
    if (!cache[url]) {
      cache[url] = fetch(url, { cache: 'no-cache' }).then(r => {
        if (!r.ok) throw new Error('load ' + url);
        return type === 'json' ? r.json() : r.text();
      });
      cache[url].catch(() => { delete cache[url]; });
    }
    return cache[url];
  }

  /* 시간대: 아침 5~11 · 낮 11~16 · 저녁 16~21 · 밤 21~5 (AI참고자료 15번) */
  function timeband(h) {
    if (h >= 5 && h < 11) return '아침';
    if (h >= 11 && h < 16) return '낮';
    if (h >= 16 && h < 21) return '저녁';
    return '밤';
  }

  /* 계절: 봄 3~5월 · 여름 6~8월 · 가을 9~11월 · 겨울 12~2월 */
  function season(m) {
    if (m >= 3 && m <= 5) return '봄';
    if (m >= 6 && m <= 8) return '여름';
    if (m >= 9 && m <= 11) return '가을';
    return '겨울';
  }

  /* 답 검사: 글자 수, 쓰면 안 되는 말 */
  function goodText(t, max, material) {
    if (typeof t !== 'string') return false;
    t = t.trim();
    if (!t || t.length > max) return false;
    const bad = (material && material.common && material.common.rules && material.common.rules.forbidden) || [];
    return !bad.some(w => t.includes(w));
  }

  function buildRequest(feature, input, system, material) {
    const m = { common: material.common };
    m[feature] = material[feature];
    return { feature, system, material: m, input, answer_format: FORMATS[feature] };
  }

  async function ask(feature, input, fallback, pick) {
    const f = cfg.features && cfg.features[FEATURE_KEY[feature]];
    if (!cfg.enabled || !cfg.endpoint || !f || !f.on) return Object.assign({}, fallback, { from: 'fallback', why: 'off' });
    let timer;
    try {
      const [system, material] = await Promise.all([
        load(cfg.systemPromptUrl, 'text'),
        load(cfg.materialUrl, 'json')
      ]);
      const ctl = new AbortController();
      timer = setTimeout(() => ctl.abort(), cfg.timeoutMs || 8000);
      const res = await fetch(cfg.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildRequest(feature, input, system, material)),
        signal: ctl.signal
      });
      if (!res.ok) throw new Error('http ' + res.status);
      const answer = await res.json();
      const out = answer && !answer.skip ? pick(answer, f.maxChars, material) : null;
      if (!out) throw new Error('answer');
      return Object.assign(out, { from: 'ai' });
    } catch (e) {
      return Object.assign({}, fallback, { from: 'fallback', why: 'error' });
    } finally {
      clearTimeout(timer);
    }
  }

  window.TamraAI = {
    /* AI가 연결되어 있는지 */
    connected: () => !!(cfg.enabled && cfg.endpoint),
    timeband,
    season,

    /* 도장 한마디: input은 문서 AI구조.md의 '요청' 표 참고 */
    stampLine(input, fallbackLine) {
      return ask('stamp_line', input, { line: fallbackLine }, (a, max, m) =>
        goodText(a.line, max, m) ? { line: a.line.trim() } : null);
    },

    /* 선물 카드 */
    giftCard(input, fallbackCard) {
      return ask('gift_card', input, fallbackCard, (a, max, m) => {
        if (!goodText(a.card, max, m)) return null;
        const card = a.card.trim();
        /* 사용자가 꼭 넣고 싶은 말은 그대로 들어 있어야 해요 */
        if (input.must_include && !card.includes(input.must_include)) return null;
        const sign = SIGNS.includes(a.sign) ? a.sign : fallbackCard.sign;
        return { card, sign };
      });
    },

    /* 추러비에게 물어봐 (챗봇): input = { question }
       fallback = 화면이 규칙으로 만든 답 {answer, found, link}
       AI 답은 글자 수·금지어를 검사하고, found가 false면 문장을 "저장된 정보에는 없어요."로 고정해요. */
    tripChat(input, fallback) {
      return ask('trip_chat', input, fallback, (a, max, m) => {
        const links = (m.trip_chat && m.trip_chat.links) || {};
        const link = a.link && links[a.link] ? a.link : '';
        if (a.found === false) return { answer: '저장된 정보에는 없어요.', found: false, link: '' };
        if (a.found !== true || !goodText(a.answer, max, m)) return null;
        return { answer: a.answer.trim(), found: true, link };
      });
    },

    /* 발표·점검용: 실제로 보내지 않고 요청 모양만 만들어 봐요 (콘솔에서 TamraAI.preview(...)) */
    async preview(feature, input) {
      const [system, material] = await Promise.all([load(cfg.systemPromptUrl, 'text'), load(cfg.materialUrl, 'json')]);
      return buildRequest(feature, input, system, material);
    }
  };
})();
