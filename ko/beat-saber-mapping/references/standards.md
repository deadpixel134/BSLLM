# 출처와 적용 범위

2026-12-18에 대조한 자료야. 수치와 지원 버전은 바뀔 수 있어. 랭킹·공개를 실제로 요청받으면 해당 서비스의 원문과 변경일을 다시 확인해. 아래는 먼저 확인할 항목이야. 전체 조항의 통과를 보증하지 않아.

## 판단 순서

1. **게임에서 읽히는가.** [BSMG 파일 구조](https://bsmg.wiki/mapping/map-format.html)와 [오브젝트 필드](https://bsmg.wiki/mapping/map-format/beatmap.html)를 실제 게임·에디터·모드 버전과 대조해. Info와 난이도, 음원 시간표, 조명 파일의 버전을 각각 읽어. v2·v3·v4의 자료 구조를 구분해. v4의 인덱스와 공유 데이터를 수정할 때는 다른 타격까지 바뀌지 않게 해. 생략된 기본값을 먼저 복원해.
2. **어디에서 어떤 조건으로 쓸까.** 로컬 플레이, BeatSaver 공개, BeatLeader 또는 ScoreSaber 랭킹은 별도 목표야. 목표와 무관한 랭킹 조건을 일반 맵이나 다른 플랫폼의 의무로 적용하지 마. 모드 동작은 [Heck 오브젝트](https://heck.aeroluna.dev/items/objects/)와 [환경 변경](https://heck.aeroluna.dev/environment/environment/)처럼 해당 모드의 원문을 우선해.
3. **연주감이 납득되는가.** [BSMG 기본 매핑](https://bsmg.wiki/mapping/basic-mapping.html)과 [중급 매핑](https://bsmg.wiki/mapping/intermediate-mapping.html), [용어집](https://bsmg.wiki/mapping/glossary.html)에서 해당 문제를 확인해. 같은 대상과 버전의 공개 사례·리플레이·초견 피드백으로 검토해. 예전 곡의 처방과 자동화 도구의 경고가 가이드와 어긋나면 근거가 강한 쪽으로 고쳐. 확인되지 않은 추측은 검토 후보로만 남겨.
4. **기술적으로 허용돼도 지금 쓸 이유가 있는가.** 일반 맵에서는 정규 칸과 기본 방향을 우선해. 무대의 움직임과 실제 판정 배치를 따로 봐. 장르·안무 선택은 곡과 대상에 따라 달라져. 참고 사례의 개수나 평균으로 우열을 정하지 마.

## BeatLeader 랭킹 목표

[랭킹 규정](https://beatleader.wiki/ranking/rules)에서 [필수 기준](https://beatleader.wiki/en/ranking/rules/criteria)과 [품질 지침](https://beatleader.wiki/en/ranking/rules/nqt-guidelines)을 구별해. 기준 문서에서 아래 조항을 우선 대조해.

- **R1~2** — 필수 외부 모드 없이 플레이 가능해야 해. 첫 상호작용까지 1.5초 이상(2초 권장), 마지막 뒤 2초 이상을 확보해. 첫 노트에서 마지막 노트·체인 링크까지 45초 이상인지 봐. 들리는 소리마다 근거 있는 기준점을 정하고 노트가 그 시각에서 12ms 이내인지 확인해. 같은 발성·악기에는 같은 판단법을 써. 일정한 당김음을 정박으로 밀지 마. 느린 어택이나 연주 실수에 대한 예외는 R2의 조건을 따로 읽어.
- **R3~5** — 동일 칸 물체의 진행 방향 간격, 벽 관통, 반대손 준비 동작, 여러 노트를 긋는 한 스윙의 속도·곡률을 봐. 한 스윙의 시작각에서 45°를 넘겨 꺾이거나 여러 방향으로 휘지 않게 해. 시야 가림은 별점별 최소 시간과 예외가 있어. [AutoModder](https://github.com/LightAi39/ChroMapper-AutoModder)와 실제 화면으로 확인해. 리셋은 음악적 근거, 의도와 시각 단서를 점검해.
- **R6~8** — 첫 16노트에는 체인과 링크를 넣지 마. 머리부터 링크 쪽으로 부드럽게 진행하고 시작 방향에서 45° 이내로 유지해. 같은 손은 마지막 링크 뒤에 최소한 그 체인 길이만큼 시간을 줘. 체인 완전성·밀도·범위, 폭탄 가시성과 회피 경로, 벽의 실제 통과 공간도 확인해.
- **R9~11** — 가변 NJS의 범위·이징·판정 간격을 확인해. 조명은 별도 합의가 없으면 곡 평균 박당 1개 이상의 이벤트가 기준이야. 레이저·기둥·강한 점멸로 노트가 사라지지 않게 해. 제목·버전·로마자 표기, 매퍼와 조명 제작자 크레딧, 게임 내 난이도 이름 겹침과 순서를 확인해. R11.J는 음원 전체나 대부분이 AI 생성인 경우에 관한 조항이야. 아래의 자동 채보 표시와 구분해.
- [Pass·Acc·Tech](https://beatleader.wiki/en/ranking/PP)는 각각 완주, 정확도, 패턴 복잡성을 해석하는 단서야. 계산식은 [변경 내역](https://beatleader.wiki/en/ranking/update4-1)과 최신 모델을 확인해. 목표 별점과 공식 평가를 구분해.

## ScoreSaber 랭킹 목표

[매핑 규정](https://wiki.scoresaber.com/ranking/criteria/mapping-criteria.html)의 Rules와 Guidelines, [기술 제한](https://wiki.scoresaber.com/ranking/criteria/technical-limitations-criteria.html), [난이도 구성](https://wiki.scoresaber.com/ranking/criteria/difficulty-spread-requirements.html)을 함께 확인해.

- Standard, 필수 모드 없이 플레이, 난이도 안에서 일정한 NJS, 화살표 보정각 0°, 점 노트 보정각 45°의 정수배가 기준이야. 확인 당시 기술 제한에는 v4와 체인이 제외돼 있었어. 제출 직전에 재확인해.
- 시작 1.5초 동안은 상호작용 오브젝트를 비우고 마지막 상호작용 뒤에는 2초를 초과하는 여유를 줘. 마지막 오브젝트 소멸 또는 최종 조명 변화 기준 후주는 15초 미만이어야 해.
- 같은 손의 동시타는 다음 블록으로 이어지는 경로와 방향 차를 봐. 아크는 연결 노트·방향·승수와 앞뒤 충돌을 검사하고, 제거해도 원래 노트만으로 기준을 만족해야 해. 긴 고속 연타는 곡의 표기 BPM과 실제 손 속도를 구별하고 폭타 지속·휴식 제한을 별도로 대조해.

## 배포

[BeatSaver 이용약관](https://www.beatsaver.com/policy/tos)에서 오디오·표지·채보·조명·추가 파일의 배포 권한과 완성본 요건을 확인해. 다른 사람의 맵은 비교용으로 사용하고 데이터나 연출을 베껴 재게시하지 마. **노트 일부라도 자동 생성했다면 해당 사실을 정확히 표시해.** 사람이 놓은 노트로 조명만 자동 생성하는 경우의 예외를 확인해. 분석·오류 검사만 한 경우와 생성한 경우의 작업 기록을 구분해. 업로드 여부는 이번 요청 범위를 따라.
