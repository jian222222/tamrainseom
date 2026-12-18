/*
  탐라in섬 AI 연결 설정 — AI에 관한 설정은 이 파일 한 곳에만 둬요.

  지금은 '연결 안 함' 상태예요 (enabled: false).
  이 상태에서는 AI에게 아무것도 보내지 않고, 사이트에 원래 있던 고정 문구를 보여 줘요.

  연결하는 날 할 일
  1. AI를 불러 주는 작은 서버를 만들어요. AI 비밀 열쇠(API 키)는 그 서버에만 둬요.
     ⚠ 이 파일은 누구나 볼 수 있는 웹사이트 파일이라서, 여기에 비밀 열쇠를 적으면 안 돼요.
  2. 그 서버 주소를 endpoint에 적고, enabled를 true로 바꿔요.
*/
window.TAMRA_AI_CONFIG = {
  /* AI 연결 여부: false = 연결 안 함 (고정 문구만 보여 줘요) */
  enabled: false,

  /* AI에게 요청을 넘겨 주는 우리 서버 주소. 예: 'https://example.com/api/ai' */
  endpoint: '',

  /* 이 시간(1/1000초) 안에 답이 없으면 고정 문구를 보여 줘요 */
  timeoutMs: 8000,

  /* AI에게 매번 똑같이 보내는 고정 지시와, 답할 때 쓰는 재료 */
  systemPromptUrl: 'prompts/system-prompt.md',
  materialUrl: 'ai/material.json',

  /* 기능별 설정 */
  features: {
    stampLine: { on: true, maxChars: 40 },   /* 도장 찍을 때 추러비 한마디 */
    giftCard:  { on: true, maxChars: 100 },  /* 소포 선물 카드 문구 */
    tripChat:  { on: true, maxChars: 120 }   /* 추러비에게 물어봐 (챗봇) */
  }
};

/*
  내 컴퓨터 테스트 (test-server 폴더 참고)
  test-server를 켜고 http://127.0.0.1:8787 로 열었을 때만 AI 자리가 켜지고,
  요청은 내 컴퓨터의 테스트 서버로 가요. 인터넷 사이트에서는 위 설정(연결 안 함) 그대로예요.
  답은 AI 역할을 맡은 하위 에이전트가 써서 조금 오래 걸리므로 기다리는 시간을 늘렸어요.
*/
if (location.hostname === '127.0.0.1' && location.port === '8787') {
  Object.assign(window.TAMRA_AI_CONFIG, { enabled: true, endpoint: '/api/ai-test', timeoutMs: 120000 });
}

/*
  [5일차 반영] 가입·로그인 (로그인하고 쓰기)
  가입자와 도장 기록은 서버의 JSON 파일에 저장해요. 인터넷 사이트(GitHub Pages)에는 서버가 없어서 꺼 둬요.
  내 컴퓨터 테스트 서버(127.0.0.1:8787)에서만 켜져요. 데이터 파일: test-server/data/ (GitHub에 올리지 않아요)
*/
window.TAMRA_ACCOUNTS = (location.hostname === '127.0.0.1' && location.port === '8787');
