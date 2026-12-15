/**
 * 탐라in섬 설문지 → 구글폼 자동 만들기
 *
 * 사용법
 * 1. https://script.google.com 에 들어가 [새 프로젝트]를 눌러요.
 * 2. 편집기에 있는 내용을 모두 지우고, 이 파일 내용을 전부 붙여 넣어요.
 * 3. 위쪽 함수 선택 칸이 makeSurveyForm 인지 확인하고 [실행]을 눌러요.
 * 4. 처음 한 번은 구글 계정 권한 허용 창이 떠요. 본인 계정을 골라 허용해 주세요.
 * 5. 아래 [실행 로그]에 나온 '편집 주소'와 '응답 주소'를 확인해요.
 *    만든 폼은 내 구글 드라이브에도 저장돼요.
 *
 * 내용은 docs/설문지.md와 같아요(맨 아래 참고·점검 기록은 넣지 않았어요).
 */
function makeSurveyForm() {
  var form = FormApp.create('제주 작은 섬 여행과 기념품에 대한 설문');
  form.setDescription(
    '안녕하세요! 제주 부속섬(추자도, 가파도, 마라도 등) 여행에 대한 생각을 듣고 싶어요.\n' +
    '약 3분이면 끝나고, 응답은 기획 참고용으로만 쓰여요. 정답은 없으니 편하게 답해 주세요.'
  );
  form.setProgressBar(true);
  form.setConfirmationMessage('응답해 주셔서 감사합니다! 🐟');

  // 1. 나이대
  form.addMultipleChoiceItem()
    .setTitle('1. 나이대를 알려 주세요.')
    .setChoiceValues(['10대', '20대', '30대', '40대 이상'])
    .setRequired(true);

  // 2. 다녀온 섬 (여러 개)
  form.addCheckboxItem()
    .setTitle('2. 제주 본섬 말고, 다녀온 적 있는 섬을 모두 골라 주세요.')
    .setHelpText('여러 개 선택')
    .setChoiceValues(['우도', '가파도', '마라도', '추자도', '비양도', '다녀온 적 없어요'])
    .setRequired(true);

  // 3. 망설이는 이유 (최대 2개 + 기타)
  form.addCheckboxItem()
    .setTitle('3. 작은 섬 여행을 망설이게 하는 이유가 있다면 골라 주세요.')
    .setHelpText('최대 2개')
    .setChoiceValues([
      '섬에 무엇이 있는지 잘 몰라서',
      '배편(운항 시간, 결항)이 걱정돼서',
      '바다 날씨가 걱정돼서',
      '가는 데 시간이 오래 걸려서',
      '망설여지는 이유가 없어요'
    ])
    .showOtherOption(true)
    .setValidation(FormApp.createCheckboxValidation()
      .setHelpText('최대 2개까지 골라 주세요.').requireSelectAtMost(2).build())
    .setRequired(true);

  // 4. 기념품 구매 빈도
  form.addMultipleChoiceItem()
    .setTitle('4. 여행지에서 기념품을 얼마나 자주 사나요?')
    .setChoiceValues(['거의 매번 산다', '두 번에 한 번쯤 산다', '가끔 산다', '거의 사지 않는다'])
    .setRequired(true);

  // 5. 여행 기록 방법 (여러 개)
  form.addCheckboxItem()
    .setTitle('5. 여행을 어떻게 기록하나요?')
    .setHelpText('여러 개 선택')
    .setChoiceValues([
      '사진을 찍어 둔다',
      'SNS에 올린다',
      '다이어리나 일기에 쓴다 (다꾸 포함)',
      '여행지에서 받은 티켓이나 스티커를 모은다',
      '따로 기록하지 않는다'
    ])
    .setRequired(true);

  // 6. 추자도 특산품 → '있다'면 6-1 페이지로
  var q6 = form.addMultipleChoiceItem()
    .setTitle('6. 추자도 하면 떠오르는 특산품이 있나요?')
    .setRequired(true);

  var page61 = form.addPageBreakItem().setTitle('6-1. 떠오르는 특산품');
  form.addTextItem()
    .setTitle('떠오르는 추자도 특산품을 적어 주세요.')
    .setRequired(true);

  var pageRest = form.addPageBreakItem().setTitle('여행 기념품과 서비스');
  q6.setChoices([
    q6.createChoice('있다', page61),
    q6.createChoice('없다', pageRest)
  ]);

  // 7. 사고 싶은 기념품 (최대 3개 + 기타)
  form.addCheckboxItem()
    .setTitle('7. 섬 여행 기념품으로 사고 싶은 것이 있다면 골라 주세요.')
    .setHelpText('최대 3개')
    .setChoiceValues([
      '스티커', '마스킹테이프', '떡메모지', '엽서', '키링', '에코백',
      '섬 특산품 (먹거리)', '사고 싶은 것이 없다'
    ])
    .showOtherOption(true)
    .setValidation(FormApp.createCheckboxValidation()
      .setHelpText('최대 3개까지 골라 주세요.').requireSelectAtMost(3).build())
    .setRequired(true);

  // 8. 소포장 선물세트 의향
  form.addMultipleChoiceItem()
    .setTitle('8. 섬 특산품을 1~2인용 소포장 선물세트로 판다면 살 의향이 있나요?')
    .setChoiceValues(['꼭 사겠다', '아마 사겠다', '잘 모르겠다', '아마 사지 않겠다', '사지 않겠다'])
    .setRequired(true);

  // 9. 쓰고 싶은 기능 (최대 2개)
  form.addCheckboxItem()
    .setTitle('9. 섬 여행 웹 서비스에 아래 기능이 있다면, 쓰고 싶은 것을 골라 주세요.')
    .setHelpText('최대 2개')
    .setChoiceValues([
      '섬 명소에서 스탬프를 모으는 스탬프 투어',
      '여행 사진을 스티커로 꾸미는 기록장',
      '섬 굿즈와 특산품을 주문하는 온라인 상점',
      '배편과 바다 날씨를 보고 가기 좋은 날을 알려 주는 알림',
      '섬마다 모은 굿즈를 보여 주는 수집 현황판',
      '쓰고 싶은 기능이 없다'
    ])
    .setValidation(FormApp.createCheckboxValidation()
      .setHelpText('최대 2개까지 골라 주세요.').requireSelectAtMost(2).build())
    .setRequired(true);

  // 10. 자유 의견 (선택)
  form.addParagraphTextItem()
    .setTitle('10. 작은 섬 여행에 대해 하고 싶은 말이 있다면 자유롭게 적어 주세요.')
    .setHelpText('선택')
    .setRequired(false);

  Logger.log('편집 주소: ' + form.getEditUrl());
  Logger.log('응답 주소(나눠 줄 링크): ' + form.getPublishedUrl());
}
