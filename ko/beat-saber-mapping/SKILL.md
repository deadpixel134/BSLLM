---
name: beat-saber-mapping
description: Beat Saber(비트세이버) 커스텀 맵을 만들거나 고치고 검토할 때 사용한다. 음원·MV 분석, 일반·Tech 채보와 안무, Expert++ 추가, NPS와 BeatLeader 별점 추정, 조명·가사·Cinema·Vivify·Noodle Extensions·Chroma 무대, 음량 조정, ZIP 검사와 로컬 설치를 다룬다.
---

# Beat Saber 맵 제작과 검토

플레이어가 어떤 소리를 치고 다음 타를 어떻게 준비할지 알 수 있게 해. 원 요청과 기존 합의에서 곡·제외·판본·편집 범위·무인 여부·위임한 항목·금지 사항·전달 범위를 확인해. 수동 편집을 지키고 다른 곡의 수치·모드·동의를 가져오지 마. [기준과 출처](references/standards.md)를 확인할 때 개인용·모드 연출·랭킹용을 구분해. [용어와 공개 준비](references/terminology.md)를 확인해.

## 요청에 맞는 경로

해당하는 행만 따라. **링크 하나로 한 곡을 만들 때도** 채보와 무대는 [서로 다른 두 에이전트에게 맡겨](references/handoffs.md). 메인은 준비·청취 자료를 공유하고 통합과 검증을 맡아. 위임 전에 곡별로 진행 상태를 기록하고, 중단 후에는 같은 기록에서 이어 가.

| 요청 | 필요한 절차 | 지킬 범위 |
|---|---|---|
| 조사·검토·시안 | 해당 주제만 확인하고 근거와 한계를 알려 줘. | 시안은 분석에서 끝내. 시범은 전곡과 분리하고 따로 요청받은 경우에만 설치해. |
| 음량만 | [본편 음량과 전후 비교](references/audio-levels.md) → [설치](references/install.md) | 최신 설치본의 싱크·채보·무대·게임 설정을 보존해. 새 맵 질문은 생략해. |
| 새 곡·재편곡·음원 교체 | [준비와 청취](references/arrangement.md) → [편곡](references/phrasing.md). 새 음원은 [음량 검사](references/audio-levels.md)도 해. | 짧은 MV와 실제 맵 음원을 구분해. |
| 새 무대·전면 개편 | **청취 전 [곡별 검토](references/stage-review.md)** → [구도](references/stage-flow.md) → [제작](references/stage-build.md) | 채보 없이도 설계할 수 있어. 실제 가림을 확인하지 못했으면 밝혀. |
| 부분 무대 수정 | [연출](references/stage-direction.md)과 [가독성](references/stage-readability.md)에서 해당 구간만 봐. | 무대만 바꾸면 판정·회피·타이밍·NJS·점프 오프셋을 보존해. |
| 새 채보·재편곡 | 청취 후 첫 제안 전에 [패턴 사례](references/pattern-library.md)를 봐. 특정 플레이어용은 [허용한 참고 채보](references/personal-patterns.md)와 비교해. | 같은 음원에 판본을 통합하고 기존 안무를 보존해. |
| 손·밀도·난이도 수정 | [동선](references/flow.md)·[외곽](references/outer-flow.md)·[대각선](references/diagonal-context.md)을 앞뒤 타까지 봐. | 대상 밖 판본을 유지해. 난이도 변경 전 [수정안 승인](references/checks.md#난이도를-바꾸기-전에-수정안-확인받기)을 확인해. |
| Tech | [자세와 실제 Arc](references/tech-phrase.md), [초견 단서](references/tech-reading.md)를 함께 확인해. | 연출용 Arc를 끄더라도 손이 따라갈 길은 시범과 완성본에 표시해. |

## 준비와 결정

1. 새 무대·전면 개편은 전용 ZIP 폴더 `DIR`에 [원 요청과 제작 목록](references/stage-review.md#한-곡도-빠뜨리지-않기)을 먼저 준비해. `request-scope.json`은 원문에서, `stage-sources.json`은 실제 음원과 영상 배정에서 만들어. 무대 전용이면 `task`를 `stage-only`로 둬. 무대 없이 신규 채보만 만들 때는 `task`를 `chart`로 두고 자료 폴더를 ZIP과 분리해.
2. **위 제작 절차에서 무인은 청취 전에 `python -B scripts/stage_review.py DIR --init --unattended`로 지정 영상을 소리와 함께 전부 확보해.** 대화형이나 명시적 다운로드 금지는 `--init`만 써. 실패 곡은 미완료로 두고 다른 곡을 분석하면서 원인을 해결해. 다운로드 재시도는 `--fetch`를 써. 재개 시 원 요청과 달라진 입력은 `--refresh`로 다시 검토해.
3. 전체 제작은 전곡, 국소 수정은 대상과 앞뒤를 직접 들어. 영상마다 시각·장면·대응 소리와 편집 차이를 기록해. 무대는 보여 줄 장면을 정한 뒤 같은 소절의 직접 재생·재해석·영상 없는 안을 비교해. Cinema에 우선순위나 할당량을 두지 마. [모드별 역할](references/stage-concepts.md)을 비교하고 Vivify는 별도 제한이 없으면 Noodle Extensions와 함께 써. 플레이어 시점은 허용받은 범위 외에는 고정해.
4. 위임한 항목은 비교·근거를 남기고 추천을 적용해. 미정 사항에 따라 결과가 달라지면 청취 후 초안·계획·코드 작성 전에 [합의 절차](references/clarify.md)를 따라. 인터뷰로 합의했으면 확인받은 내용을 저장하고 그 턴을 끝내. 검토 기록을 만든 경우 구현 전 `python -B scripts/stage_review.py DIR`을 실행해.

## 제작과 전달

강세와 쉼, 손별 진입·회수와 체중 이동을 우선해. 수치를 채우려 빈 박에 노트를 넣지 마. 연타와 곡 간 패턴 일치는 들을 곳을 찾는 단서야. 생성·선별·검수에서 임의로 횟수나 비율을 제한하지 마. 채보 완성 후 [필수 조건과 예상치](references/checks.md#필수-조건과-예상치)를 따로 대조해. 예상 범위에서 10% 이상 벗어나면 해당 판본의 확정·설치를 보류하고 기존 확인 절차를 지켜. 승인한 같은 차이를 다시 묻지 마.

제작 중 손 충돌과 시야 가림을 예방해. 통합 후 각 판본의 기본 충돌 검사와 핵심 구간의 시야 확인을 [최종 ZIP 검사](references/checks.md)와 함께 끝내. 문제가 의심되거나 요청받은 경우에만 필요한 부분을 정밀하게 봐. 전체 제작·새 무대·신규 채보는 메인이 [핵심 구간을 한 번 검토](references/quality.md)하고 파일만 전달해도 `python -B scripts/stage_review.py DIR --final`을 실행해. 채보 전용 검토는 `--packages ZIP_DIR`을 더해. 완성본은 설치 제외·파일 전용 지시가 없으면 검증 직후 [로컬 설치와 해시 대조](references/install.md)까지 해. 원 요청과 완료·보류 번호를 대조하고 파일 검사·리플레이·실기 체감을 구분해 보고해.

**결과는 채팅에 짧게 알려 줘.** 곡별 판본, 요청한 난이도 수치와 추정 여부, 적용 모드, 설치 상태를 정리하고 연출 요점과 특이사항만 덧붙여. **별도 보고 자료는 사용자가 요청한 경우에만 지정한 범위로 만들어.** HTML 보고서, 비교 영상, 장면표, 발표 자료도 마찬가지야.

필수 검사와 전달을 마치면 종료해. 추가 시안·비교표·전곡 재생·새 검수 도구 제작은 기본 작업에서 빼. 구체적인 결함은 해당 구간과 영향을 받는 판본만 다시 봐.

## 해당할 때만 열어

- 채보 사례는 [일반](references/patterns-general.md)·[Tech](references/patterns-tech.md)·[초견 동작](references/tech-scenes.md)·[장르](references/patterns.md)에서 골라. [손 분담](references/hands.md), [드롭](references/drop-rhythm.md), [과밀](references/simplify.md), [AI 초안](references/automation.md)은 해당 문제를 다룰 때 봐.
- 무대 소재를 찾을 때 [강약](references/patterns-stage.md)·[출처](references/stage-sources.md)·[사례](references/stage-examples.md)·[소품](references/musical-objects.md)을 봐. 전환은 [등장과 퇴장](references/stage-entrances.md)·[반복 가사](references/lyric-transitions.md)·[효과](references/stage-effects.md)에서 골라.
- 배치·구현·검사는 [시선](references/stage-focus.md)·[시야](references/stage-preset.md)·[장면](references/stage-scene.md)·[환경](references/stage.md)·[도구](references/stage-tools.md) 중 필요한 부분만 봐.
