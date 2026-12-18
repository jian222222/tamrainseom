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

## [5일차 반영] 가입·로그인과 도장 기록
> **[5일차 반영] 지금 사이트는 이 서버의 로그인을 쓰지 않아요.** 가입자와 도장 기록은 Supabase에 저장해요(`supabase/schema.sql`, `docs/config.js`의 `TAMRA_SUPABASE`). 아래는 처음에 만들었던 연습용 방식이라 기록으로만 남겨 둬요.

| 주소 | 하는 일 |
|---|---|
| `GET /api/me` | 지금 로그인한 아이디 (없으면 null) |
| `POST /api/signup` · `POST /api/login` | `{id, pw}` → 로그인 열쇠를 쿠키로 줘요 (페이지 스크립트는 못 읽어요) |
| `POST /api/logout` | 로그아웃 |
| `GET /api/stamps` | 내 도장 기록 (최근 것이 위로) |
| `POST /api/stamps` | `{place, kind, count, say}` 저장. 날짜·기록 번호·섬은 서버가 정해요 |
| `DELETE /api/stamps/<기록 번호>` · `DELETE /api/stamps` | 내 기록 하나 / 모두 지우기 (다른 사람 기록은 못 지워요) |

- 파일: `data/users.json`(아이디, 비밀번호 해시, 가입한 날), `data/stamps.json`(도장 기록). **GitHub에 올라가지 않아요**(.gitignore).
- 비밀번호: PBKDF2-SHA256, 사람마다 다른 소금 16바이트, 10만 번 반복. 원래 비밀번호는 어디에도 남기지 않아요.
- 로그인 열쇠는 서버 메모리에만 있어서, 서버를 끄면 모두 로그아웃돼요.
- 같은 아이디로 5번 틀리면 1분 동안 로그인을 막아요.
- 처음부터 다시 하려면 서버를 끄고 `data` 폴더의 두 파일을 지워요.
