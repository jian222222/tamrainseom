# 내 컴퓨터 AI 테스트 서버

인터넷 사이트에는 영향이 없어요. 이 폴더는 GitHub Pages(docs)에 올라가지 않아요.
AI 열쇠(API 키)도 쓰지 않아요. 답은 Claude Code의 **하위 에이전트**가 AI 역할을 맡아 직접 써요.

## 흐름

```
[브라우저] http://127.0.0.1:8787
   │  도장 받기 / 선물 카드 만들기  → 화면에 로딩 표시 (●●●)
   ▼
docs/config.js  ── 주소가 127.0.0.1:8787이면 AI 자리 켜기 (endpoint: /api/ai-test)
   ▼
docs/ai/ai.js   ── {feature, system, material, input, answer_format} POST
   ▼
test-server/serve.ps1
   │  queue/log/<id>.request.json  ← 보낸 요청 전체 기록
   │  queue/in/<id>.json           ← 하위 에이전트에게 넘기는 것 (feature + input)
   ▼
[하위 에이전트 = AI 역할]
   │  prompts/system-prompt.md 를 지시로, ai/material.json 을 재료로 읽고 답을 씀
   │  queue/out/<id>.json          ← 답
   ▼
serve.ps1 → 브라우저로 답 전달 → ai.js 검사(글자 수·금지어·꼭 넣을 말·서명)
   → 통과하면 AI 문장, 아니면 고정 문구
```

## 켜는 법
1. 서버 켜기 (프로젝트 폴더에서)
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File test-server\serve.ps1
   ```
2. Claude Code에 "AI 역할 하위 에이전트 띄워 줘"라고 말해요. 에이전트가 켜지면 `queue/agent.on` 파일이 생겨요.
3. 브라우저에서 http://127.0.0.1:8787 을 열어요.

## 끄는 법
- 하위 에이전트: `queue/stop` 파일을 만들면 멈춰요 (60분이 지나도 저절로 멈춰요).
- 서버: 서버를 켠 창에서 Ctrl+C.

## 에이전트가 꺼져 있으면?
서버가 바로 "꺼져 있음(503)"을 돌려주고, 사이트는 원래 고정 문구를 보여 줘요.
답이 115초 안에 안 오면 "시간 초과(504)" → 역시 고정 문구.
