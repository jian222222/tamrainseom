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
    giftCard:  { on: true, maxChars: 100 }   /* 소포 선물 카드 문구 */
  }
};
