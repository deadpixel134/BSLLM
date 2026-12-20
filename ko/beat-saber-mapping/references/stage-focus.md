# 노트를 보면서도 읽히는 소품과 빛

곡에서 먼저 들리는 소리 하나를 정해. 그 소리의 시작·길이·움직임과 다음 응답을 소품의 어느 부분이 보여 줄지 고른 다음, **정면에서 가장 중요한 동작이 보이는 자리**를 잡아. 화면 가장자리에는 여운이나 주변광을 남길 수 있어. 모든 장식에 똑같은 좌표를 쓰지 마.

## 소리에서 장면을 만들기

| 음악에서 짚은 순간 | 화면에서 알아볼 변화 | 확인할 점 |
|---|---|---|
| 짧은 화음과 대답 | 꽃의 중심에서 꽃잎이 펴지고 다음 악기가 반대편에 답해 | 꽃·꽃가루·중심이 분리되지 않고 강세가 보이는가 |
| 반복 리듬에 잘게 갈라지는 악기 | 시계의 눈금에 맞춰 셔터가 한 장씩 열려 | 작은 눈금이 배수 표시 밑에 계속 숨지 않는가 |
| 뻗는 고음이나 긴 반주 | 원경에서 세 가닥이 차례로 벌어져. 긴 음 동안 선을 유지하고 끝음에 거둬 | 바깥쪽 끝만 보이거나 중간이 끊기지 않는가 |
| 짧은 리드와 잔향 | 중거리의 접힌 날개를 펼치고 같은 꼭짓점에서 빛이 떨어져 | 날개 전체와 꼭짓점을 정면에서 함께 볼 수 있는가 |
| 건반·오선·소리의 윤곽 | [실제 음높이와 길이](musical-objects.md)에 맞춰 표시가 움직여 | 음이 바뀌면 위치도 바뀌는가. 기둥이 기호를 가르지 않는가 |
| 잔잔한 멜로디가 길게 내려가 | 해와 반사광의 중심을 연결하고 수면과 하늘은 넓게 이어 | 해가 배수 표시 밖으로 밀리거나 수평선과 분리되지 않는가 |
| 한꺼번에 터지는 관악·신스 | 깊은 뿌리에서 양쪽으로 광선을 길게 펴고 뒤따르는 잔향은 짧게 분리해 | 정점에 안쪽과 바깥쪽이 한 줄로 연결되는가 |

이 예시는 소재를 고르는 규칙이야. 악기와 리듬이 바뀌어도 같은 모양과 움직임이 남으면 다시 설계해. [가사가 적거나 없는 구간](stage-direction.md)도 소리를 따라 조명·레이저·입자의 강약과 쉼을 만들고, 뜻이 불분명한 샘플에 임의로 단어를 붙이지 마.

## 화면 표시를 무대 좌표로 옮기기

1. 캡처에서 같은 프레임의 정면 소실점, 좌우 HUD, 소품 전체와 표시한 목표 영역을 찾아. 방송 창, 잘린 확대 사진의 테두리, 사용자가 그린 안내선은 무대 요소에서 제외해. HUD 위치는 카메라·환경·설정에 따라 달라. 좌우를 각각 계산해.
2. 정면과 해당 패널 사이에서 먼저 비교해. 예를 들어 3840×2160 화면의 소실점 x≈1967, 콤보와 배수 중심 x≈1290·2640, 목표 x≈1653·2292라면 각 방향으로 **패널까지의 약 46~48%**야. 꽃의 중심만 맞추고 잎을 화면 밖에 두지 마. 같은 카메라에서 전체 윤곽과 꼭짓점, 남는 시간을 봐. 이 비율은 한 장면의 예야.
3. [프리셋](stage-preset.md)의 `focus`는 가로 ±11.3°, 세로 +2° 부근, 깊이 18 m에서 비교를 시작해. 가까워서 큰 물체는 뒤로 보내면서 옆으로 벌어진 정도도 줄여. 너무 먼 해처럼 작고 외진 물체는 당겨 오면서 형체를 살려. 중심 좌표와 실물 크기를 함께 조절해. 같은 각도를 유지하고 깊이만 늘리면 화면의 좌우 위치는 그대로야. [좌우 보조 자막](stage-readability.md)은 주변시에서 읽을 크기·체류 시간을 별도로 봐.
4. [stage_focus.py](../scripts/stage_focus.py)의 `screen_fit`은 원래 소품의 중심 좌표를 알고 정면으로 보정한 한 프레임에서만 사용해. 입력은 원래·목표의 픽셀 상자(좌·상·우·하), 소실점, 원래 중심(m), 새 깊이(m)야. 픽셀만 보고 실제 거리를 추정하지 마. 원근과 머리 회전이 크면 촬영 투영을 먼저 복원해. 같은 묶음의 루트 위치에 `transform`을 적용하고 크기는 한 번만 바꿔. 자식의 로컬 좌표를 또 옮기지 마.

## 노트와 겹치게 해도 되는 경우

**같은 시각·같은 눈·같은 화면 위치**에서 어느 쪽이 앞인지 봐. 양쪽 노트 사이의 빈틈이나 여러 시각을 한 덩어리로 막지 마.

- 효과의 가까운 면이 노트나 HUD의 먼 면 뒤에 있으면 겹쳐도 돼. 가로지르는 선과 뒤에서 이어지는 풍경도 허용해. 화살표의 대비가 실제로 사라지거나 필수 글자·동작이 읽을 시간 내내 가려질 때만 해당 획·노출 시간을 다듬어.
- 앞을 덮거나 깊이를 가로지르면 해당 부분의 깊이·각도·밝기를 고쳐. 깊이 검사를 무시하는 셰이더, 화면 합성, 블룸과 잔상은 별도로 봐. 정보가 없으면 미확인으로 남겨. `noteBehind`, `hudBehind`, 단순 교차·여백 표본을 0으로 만드는 목표를 두지 마.
- [판본별 궤적](stage-tools.md#공유-무대의-판본별-점프-검사)을 써. 점프 전 이동·점프 시작·실제 첫 노출은 서로 달라. 리플레이가 있으면 판본과 해시가 일치하는 구간에만 기록된 전체 JD와 머리 위치를 써. 기본 설정에서도 모든 판본을 검사해. 배경을 고치려고 NJS, 오프셋, 채보나 사용자 설정을 바꾸지 마.
- 광선은 선분 중 노트나 HUD와 실제로 겹친 부분의 깊이를 비교해. 뿌리와 끝을 한 상자로 감싸서 안쪽 전체를 막지 마. `ray`는 원경의 한쪽 끝을 고정하고 피크 때 전 길이가 드러나. `tunnel`은 짧은 빛이 다가와 스치는 동작이야. 두 동작은 같은 소리에 맞춰 겹쳐 쓸 수 있어.

## 환경을 정리하면서 조명과 레이저 살리기

1. 먼저 원래 환경에서 가리는 구조물과 시각을 찾아. 조명을 유지할 수 있고 주 소품이 읽히면 환경을 유지해. 기둥이나 사선 링이 글자·소품을 자르거나 제거 시 조명까지 사라질 우려가 있으면 **Big Mirror**에서 먼저 비교하고 **FitBeat**도 검토해. 다른 맵에서 본 무대의 일괄 비활성화 목록을 복사하지 마. 환경 변경만으로 해결되면 추가로 끄지 않아.
2. [stage_environment.py](../scripts/stage_environment.py)는 v2 Info와 v3 Chroma용이야. 맵별로 필요한 항목만 골라. `structure`는 Big Mirror의 직속 `Construction`, FitBeat의 `TrackConstruction`이고 `floor`는 각각 `Floor`, `TrackMirror`야. 하단 파형이나 반사광이 잘릴 때만 바닥을 검토해. `spectrum`은 `Spectrograms`가 실제로 방해할 때만 써. 무대 전체, 플레이어 발판, HUD, 링 부모, `FrontLights`, `RotatingLasersPair`, `DoubleColorLaser`, 네온·조명 제어기는 유지해. `Contains`·광범위한 정규식으로 지우지 마.
3. 기본 점등 0~4, 좌우 회전 12·13, 개별 `lightID`, 기존 커스텀 광원, 이벤트 박스, 숨긴 루트 아래의 자식·제어기를 따로 대조해. 특정 ID에만 점등하는 맵에서 환경을 바꾸면 같은 ID가 같은 등을 가리키는지 확인해. 미해결 ID나 이벤트 박스가 있으면 자동 전환을 멈추고 해당 환경의 실제 연결을 검토해. 조명이 사라지면 가리던 부모를 복구하고 더 좁은 메시나 다른 환경을 골라.
4. 빛을 보강할 때에는 원래 이벤트와 빈 ID를 확인하고 `accent`로 필요한 얇은 획만 연결할 수 있어. 전체 점등이 있는 그룹만 사용해. 장식용 `Glowing` 획을 추가한 것만으로 기본 조명이나 회전 레이저가 살아 있다고 판정하지 마. 가장 약한 소절·첫 강세·후렴 정점에서 켜짐과 꺼짐, 회전, 자막 대비와 원경을 비교해.
5. 환경·HUD·동적 링·발광은 실제 렌더가 있어야 최종 확인할 수 있어. 없는 경우에는 확인한 정보만 사용해. 계층을 모를 때는 광범위하게 추측 제거하지 말고, 먼저 가림이 적은 환경을 그대로 시도해. 게임 설정이나 설치된 환경 에셋을 고치지 마.

## 일반 Python으로 시작하기

스킬 폴더에서 실행해. 이 예시는 표준 라이브러리만 사용해. XR 도구, 게임 설치, 리플레이, 추가 패키지는 필요 없어. `-S`는 추가 패키지 없이 동작하는지 확인하는 옵션이야.

```sh
python -B -S scripts/stage_layout.py focus --notes 6 -3 12 2 --note-depth 12
python -B -S scripts/stage_scene.py references/focus-example.json
python -B -S scripts/stage_preview.py references/focus-example.json --beats 33 34.6 35 --out focus.svg
python -B -S scripts/stage_environment.py --environment BigMirrorEnvironment --group structure
python -B -S scripts/stage_environment.py --environment FitBeatEnvironment
```

[예시 데이터](focus-example.json)에서 오른쪽과 왼쪽 소품이 반 박 차이로 답하고, 35박에 세 쌍의 광선이 길게 열려. `focus.svg`를 브라우저로 열어. 입력한 상자와 구도만 비교하는 그림이야. 게임의 환경 메시·조명·잔상·양안 렌더를 포함하지 않아. `--out`은 새 경로만 써. 실제 v3 작업 사본에 추가하는 법은 [장면 내보내기](stage-scene.md)를 봐.

환경 명령은 읽기 전용이야. `--chart`에 v3 파일을 주면 개별 광원 연결을 확인해. `--inventory`를 쓰려면 실제 버전에서 얻은 `environment`와 전체 `paths` 목록이 담긴 JSON을 줘. 선택 사항인 `controls`는 각 항목에 장면 `path`와 `type`을 넣어. `group`은 `event`와 `group`, `rotation`은 `events`, `tube`는 연결한 `group`, `ring`은 생성 개수 `count`와 한 링의 광원 그룹 목록 `groups`를 포함해. 1.40.7·1.40.8에서 Big Mirror의 큰 링은 `[2,2,2,2]`, FitBeat의 패널과 중앙 링은 각각 `[1,1]`, `[2,2]`였어. 다른 버전에서 구조가 달라지면 대상을 다시 확인해. 경로만 맞으면 `paths_matched`, 계층이 없으면 `environment_unverified`야. `connections_preserved`도 입력한 연결에 한정해. 실제 표시 확인과 구별해.

빌드 코드에서 환경을 명시적으로 바꿀 때는 모든 난이도를 복사한 다음 `select_info(info, MIRROR)` 또는 `select_info(info, FIT)`의 반환값을 새 Info로 쓰고 각 복사본에 `apply(chart, 새_Info, 선택한_그룹, inventory=계층)`를 적용해. 그룹이 없으면 빈 목록을 줘. 기존 환경 선택자가 있으면 먼저 서로 충돌하는지 검토해. 새 ZIP에서 [판본별 비교](stage-tools.md)와 같은 시각의 전후 투영을 다시 해.

## 선택한 구조물과 조명 신호만 비교하기

`scripts` 폴더에서 실행하는 작은 예시야. 같은 점등과 회전 신호를 두고 두 환경을 각각 그대로 쓴 경우와 구조물 하나만 끈 경우를 비교해. 입력은 메모리에서 만든 최소 자료야. 게임이나 설치 파일은 열지 않아.

```python
from copy import deepcopy
from stage_environment import FIT, MIRROR, apply, select_info

binding = {"_customData": {"_requirements": ["Chroma"]}}
info = {"_version": "2.1.0", "_environmentName": "DefaultEnvironment",
        "_difficultyBeatmapSets": [{"_beatmapCharacteristicName": "Standard",
                                    "_difficultyBeatmaps": [binding]}]}
events = [{"b": i, "et": kind, "i": 1, "f": 1.0}
          for i, kind in enumerate([0, 1, 2, 3, 4, 12, 13])]
for name in (MIRROR, FIT):
    selected = select_info(info, name)
    for groups in ([], ["structure"]):
        chart = {"version": "3.3.0", "basicBeatmapEvents": deepcopy(events)}
        result = apply(chart, selected, groups)
        assert result["state"] == "environment_unverified"
        assert result["routing"]["globalOn"] == [0, 1, 2, 3, 4]
        assert result["routing"]["rotations"] == [12, 13]
        assert chart["basicBeatmapEvents"] == events
        assert len(chart["customData"]["environment"]) == len(groups)
```

이 검사로 확인하는 범위는 선택자 수와 이벤트 보존이야. 실제 계층과 연결은 미확인으로 남겨. 실전에서는 사본에만 적용하고, 해당 판본에서 구조물이 조명과 분리되어 있음을 확인해. [환경 변경 전후와 추가 장식](stage-tools.md#공유-무대의-판본별-점프-검사)은 따로 대조해.
