---
name: beat-saber-mapping
description: Beat Saber(비트세이버) 커스텀 맵을 만들거나 고치고 검토할 때 사용한다. 음원·MV 분석, 일반·Tech 채보와 안무, Expert++ 추가, NPS와 BeatLeader 별점 추정, 조명·가사·Cinema·Vivify·Noodle Extensions·Chroma 무대, 음량 조정, ZIP 검사와 로컬 설치를 다룬다.
---

# Beat Saber 맵 제작과 검토

공통 원칙과 맡은 역할부터 읽어. 링크는 필요할 때만 열어.

- **위임·재개** — 사용자의 명시 조건과 이 스킬을 기준으로 삼아. 충돌하는 인계문을 바로잡고 제안·예시를 의무나 할당량으로 바꾸지 마.
- **메인** — 요청·제외·판본·위임 범위를 보존해. 신규 제작은 청취 전 [준비 절차](references/workflow.md#준비와-결정)부터 확인해. 무인은 `--init --unattended`로 지정 영상 전부를 소리와 함께 확보하고 추천을 적용해. 시각과 판본을 공유해. 단일 곡도 채보와 무대를 함께 만들면 [두 담당을 분리하고 재개 지점을 저장해](references/handoffs.md). `--handoff chart` 또는 `--handoff stage`로 넘겨.
- **제작 전** — 채보·무대 담당은 맵 음원을 각자 한 번 끝까지 들어. 메인은 두 기록을 재사용해.
- **채보** — [동선](references/flow.md)과 요청한 난이도를 우선해. 소리와 손에 맞는 연타와 공통 패턴을 임의로 제한하지 마.
- **무대** — [구절과 실제 장면](references/stage-review.md)을 연결해. 보컬은 가사와 소품의 조합을 검토해. 가사를 쓰면 반복까지 전곡의 모든 구절을 온전히 보여 줘. 영상 분석 뒤 모드를 골라. 말뜻·가창·영상에 맞춰 강조와 반복을 정하고 Cinema 가사에 무대 효과를 맞춰도 돼. 다음 노트가 읽힐 여백을 남겨.
- **부분 수정·조회** — [해당 작업](references/workflow.md#요청에-맞는-경로)만 수행해. 다른 판본과 수동 편집을 보존해.

결과를 바꾸는 미정 사항은 청취 후 구현 전에 [합의 절차](references/clarify.md)를 따라.

메인은 통합 후 판본별 충돌과 [시야 기하 검사](references/stage-readability.md)를 한 번 하고 [핵심 장면](references/quality.md)을 봐. 신규 채보·무대는 파일만 전달해도 `stage_review.py DIR --final`을 실행하고 [검사와 설치 범위](references/workflow.md#제작과-전달)를 지켜. 정밀 검사는 문제나 요청이 있을 때만, 별도 보고 자료는 요청할 때만 만들어. 결과는 채팅에 짧게 알려 줘. 완료 후 메인이 [산출물·백업 삭제 여부](references/workflow.md#완료-후-정리)를 한 번 묻고 동의가 없으면 보존해.

스킬 폴더에서 `python -B scripts/read_section.py checks`로 목차와 줄 번호를 보고 `checks:10-14`처럼 필요한 부분만 읽어. 같은 자료는 다시 출력하지 마.
