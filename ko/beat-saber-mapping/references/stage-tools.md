# 무대 자료와 제작 도구

[영상 준비](stage-review.md)는 [stage_media.py](../scripts/stage_media.py)에서 `yt-dlp` 실행 파일 또는 Python 모듈, 유튜브에는 Deno나 Node, `ffprobe`(`FFPROBE` 또는 PATH), 스트림을 합칠 때는 FFmpeg를 써. 검토·최종 검사·설치는 영상을 다운로드하지 않아.

경로 예시는 스킬 폴더 기준이야. 자료는 로컬에서만 열어. 새 곡의 음원과 실제 본 장면이 우선이야. [해석과 선택](stage-direction.md)을 먼저 읽고 이번 단계에 필요한 도구만 써. 해시·목록·개인 경로를 외부 질의나 배포 ZIP에 넣지 마.

## 실행에 필요한 것

Python 3.12 이상을 권장해. [무대 계획 검토](stage-review.md), [기본 배치와 SVG 미리보기](stage-focus.md#일반-python으로-시작하기), 환경 구조 검사와 [판본별 점프 확인](../scripts/stage_variants.py)은 파이썬 표준 라이브러리로 실행해. 헤드셋이나 별도 XR 도구가 없어도 돼. 필요한 단계에서만 다음 의존성을 확인해.

- [검토 자료](quality.md)를 읽을 때 SVG는 기본 도구로 확인해. PNG·JPEG·WebP는 Pillow나 FFmpeg, 동영상은 FFmpeg가 필요해. 시간순 화면과 유사 장면 비교에는 NumPy와 Pillow를 쓰고 영상·음원을 열 때는 FFmpeg를 더해.
- 도구는 모두 `FFMPEG` 환경 변수, PATH, Windows의 `C:/ffmpeg/bin` 순으로 FFmpeg를 찾아. 직접 부를 때도 이 순서로 찾아봐. 연습 장면 생성과 [음량 측정·출력](audio-levels.md)에는 libvorbis와 ebur128을 지원하는 빌드를 써.
- `stage_sight`, `stage_readability`, 가사 동작·전환 검사와 `stage_variants --span`에는 NumPy가 필요해.
- [빈 배경과 기본 조명 후보 검사](stage-focus.md#빈-배경과-기본-조명은-조건에-맞을-때만-고치기)에는 Windows용 Unity 2021.3, NumPy, SciPy, Pillow가 필요해. 없으면 미확인으로 남겨.
- 영상과 음원 동기화, `map_loudness --compare`에는 FFmpeg와 NumPy, SciPy가 필요해.
- [게임에 맵을 설치](install.md)할 때만 Windows와 사용자가 지정한 실제 게임 폴더가 필요해.

## 장면 검색

1. [관찰과 선택 사례](stage-direction.md#실제-사례가-가르치는-선택), [공개 맵의 구간](stage-examples.md), [비교 근거](stage-sources.md)를 읽어. 시연·데이터·해석을 구분해. 원본 파일이나 개인 색인이 없어도 진행할 수 있어.
2. 새 곡의 변화를 4~16박씩 들어. 공격음의 밀도와 강세, 길게 남는 음, 가사와 영상에서 장면이 바뀌는 의미를 따로 짚어. 의미가 비슷한 예와 소리만 비슷한 예를 구분해. 같은 곡의 다른 난이도가 같은 무대를 쓰면 한 사례로 세어.
3. 비교할 만한 장면에서 먼저 보이는 모양과 깊이, 정점, 정리 시각을 찾고 이번 곡의 첫 노출과 퇴장을 새로 정해. 적당한 사례가 없으면 직접 들은 사실에서 설계해. 개인 파일이나 기존 게임 자료를 자동으로 수집하지 마.
4. [소품과 광선 예시](stage-focus.md#일반-python으로-시작하기)를 그대로 실행해 좌우 응답과 원경의 연결을 먼저 확인해. 선택한 환경의 시야와 조명 배선은 별도로 확인해.

## 영상의 시간 맞추기

[stage_sync.py](../scripts/stage_sync.py)는 FFmpeg로 **두 로컬 파일의 오디오**를 읽어. FFmpeg는 위와 같은 순서로 찾아. 별도 다운로드 기능은 없어.

```text
python -B -X utf8 scripts/stage_sync.py "project/song.egg" "project/authorized.mp4" --anchors
```

원속도에서 영상 초 = 음원 초 + `videoMinusAudio`야. 화면보다 늦게 시작한 소리와 중간에 빈 시간도 영상 시계에 남겨. 자동 비교는 `intervals`의 시작부터 끝 직전까지만 해. `single`도 검증 범위 밖의 앞뒤 무음까지 보장하지 않아. `partial`은 구간별 차이만 쓰고 `unconfirmed`는 청취·화면으로 수동 대조해. 반복 후렴·대사·관중 소리·잘린 영상·반주 교체를 주의해. 동일 음향도 영상 자체의 편집이나 입 모양은 확인하지 못해. 처음·중간·끝에서 특징적인 발음과 화면의 변화를 직접 대조해. `trimmedBoundaries`는 두 가지 시간차가 충돌해 남겨 둔 빈 구간이야. 5초보다 짧거나 음성 트랙 없는 영상에는 실행하지 마.

[Cinema 설정](https://github.com/Kevga/BeatSaberCinema/blob/master/README.md)에서 환경·거리·회전·높이·곡률·추가 화면과 비디오 비율을 확인해. 설정 `offset`은 ms야. 동기화 결과를 덮어쓰지 말고 시각이 맞는지 확인해. 평면 정면에서 폭은 높이 × 영상 비율, 수평각은 2 atan(폭 / (2 × 거리))야. 곡면이나 회전한 영상은 실제 모서리를 투영해. `z`가 음수거나 별도 트랙이 제어하면 기본 정면으로 간주하지 마. 화면에 자막이 이미 읽히는 순간은 별도 가사를 거둬. 파일이 없을 때도 빛과 구도만으로 음악의 변화가 남게 해.

## 파일을 만들고 검사하기

**새 빈 프로젝트에서 전체 과정을 시험하려면** 아래 예제를 써. 새로 쓴 짧은 연주곡과 시험 문구, 표지를 만들고 12초에 120→90 BPM으로 바뀌는 동안 두 가장자리에서 응답하던 선이 한 지평으로 모여. 사용 가능한 로컬 FFmpeg에 libvorbis가 필요해. `--out`의 상위 폴더는 존재하고 마지막 폴더는 아직 없어야 해.

```text
python -B -X utf8 scripts/stage_demo.py --out "project/two-shores"
python -B -X utf8 scripts/stage_audit.py "project/two-shores/before/ExpertPlusLightshow.dat" "project/two-shores/stage/ExpertPlusLightshow.dat" --end 16
```

[stage_demo.py](../scripts/stage_demo.py)의 `layer()`가 최소 제작 예제야. `before`는 비교용 데이터, `stage`는 별도 Lightshow 시험 폴더야. 자동 설치하지 마. 실제 제작 때는 합의한 무대를 직접 쓰고 아래의 범위를 확인해.

1. [stage_cues.py](../scripts/stage_cues.py)의 `Clock(bpm, changes)`에 확인한 v3 BPM 이벤트를 순서대로 넣고 `Stage(고유_접두어, clock)`를 만들어. 입력 시각은 **음원 초**야. 변속을 지나는 움직임도 적은 초에 끝나. 비영 오프셋·v4·특수 시계는 별도 대조해.
2. `light`로 확인한 환경의 기본 그룹 0~4를 골라 순차 점등하고 같은 그룹을 꺼. `spin`은 해당 환경의 좌우 레이저 회전이 지원될 때만 쓰고 속도를 0으로 되돌려. 색상 이벤트 박스와의 충돌, [조명 ID와 분산](https://heck.aeroluna.dev/items/events/)은 따로 검토해. 기존 채널을 지우고 통과시키지 마.
3. `shape`는 Chroma 장식의 미터 단위 중심·크기와 배율을 받아. [붙어 있는 곳에서 드러낼 때](#장식이-붙어-있는-곳에서-드러내기)는 `anchor`를 써. `ribbon`은 [Noodle 경로](https://heck.aeroluna.dev/animation/properties/)를 쓸 비판정 벽의 **앞쪽 바닥 가운데**를 받아. 이 함수가 미터를 0.6m 칸으로 환산해. 소멸 → 등장 → 소멸 키를 주고 시작 전 6박을 확보해. 새 곡의 실제 점프 준비 시간과 벽 피벗을 다시 봐. 기존 트랙·환경 전체에 부모를 덧붙이지 마.
4. [stage_lettering.py](../scripts/stage_lettering.py)는 직접 그린 **일부 한글 자모**만 지원해. `delayed`는 공백을 빼고 0부터 세는 강조 글자 번호야. 기본 예제는 없는 자모·길이 초과·읽기 시간 부족을 거부해. 실제 읽는 시간을 직접 확인해. 글자를 움직일 때는 [구현 예](lyric-transitions.md#짧은-구현-예)를 봐.
5. Vivify를 선택하면 [Unity 제작과 점검](stage-build.md)에 따라 색 공간부터 맞추고, 직접 만든 번들의 실제 이름으로 `prefab`과 `surface`를 연결해. Noodle도 함께 골랐으면 맡은 움직임을 같은 구간에 넣어. 색·시간·트랙 이름을 타인 데이터에서 복사하지 마. `requirements()`는 생성한 부분의 필수 모드만 반환해. 원본 Info의 기존 요구·환경·난이도·커스텀 필드는 보존해.
6. `layer()`로 별도 데이터를 살피고 `merge(chart)`가 돌려준 새 객체를 프로젝트 사본에만 써. 채보가 아직 없으면 `merge({"version":"3.3.0"})`의 결과를 `stage/` 폴더의 난이도 파일로 저장해 넘겨. 효과가 실패하면 해당 호출에서 만들던 이름과 중간 항목은 되돌아가. 잘못된 키를 고쳐 같은 이름으로 다시 시도할 수 있어. 여러 호출을 한 묶음으로 되돌리려면 새 Stage에 그 소절을 다시 구성해. 원본 채보와 Info를 먼저 보존해. [stage_audit.py](../scripts/stage_audit.py)는 같은 파일명의 두 사본과 각 폴더의 `Info.dat`를 읽어 **이 도구가 추가한 v3 부분**을 검사해. 채보가 없으면 원본 자리에 빈 `{"version":"3.3.0"}` 파일을 둬. 원본과 결과에서 새 채보를 역으로 만들어 비교하지 마. 채점 데이터·시계·기존 트랙이 달라졌거나 등장 후 정리되지 않는 상태가 있으면 원인을 먼저 해결해. 중복 트랙과 채널은 비어 있는 이름·그룹으로 다시 설계해.
7. 검사에 통과해도 실행과 화면은 확인 전이야. [시야 계산](stage-scene.md), [눈별 읽힘·잔상 및 실제 설치 전 검사](checks.md)를 별도로 거쳐. 입력이 안 맞는 버전이나 추가 명령을 지원한다고 가정하지 마.

**`ready`로 저장하기 전에** 아래를 마쳐.

1. 시험 ZIP을 새 폴더에 만들고 7번 곡이면 `python -B scripts/stage_review.py DIR --inspect 7 --packages 그_폴더`를 통과시켜. 아직 `ready`가 아닌 역할과 합친 파일로 다시 적을 별점 추정은 `waiting`에 나올 뿐 막지 않아. 채보가 없으면 `--next`에 `--inspect`라고 적어. 그러면 메인이 합친 직후 먼저 돌려.
2. 대표 장면, 움직이는 물체, 두 줄 이상 가사를 [`stage_backdrop.py --look`](stage-focus.md#노트와-자막을-그림으로-보기)으로 그려 원본 크기로 봐. 뚫리거나 떠 있거나 번진 곳, 게임 구조물에 가리거나 뒤 색에 묻힌 글자를 고쳐. 빛기둥, 띠, 별밭처럼 가장자리가 있는 물체는 `--vfov 100`으로도 봐. 헤드셋은 더 넓게 보여서 끝이 칼로 자른 듯 드러날 수 있어. 끝을 옅게 풀거나 화면 밖까지 늘려.
3. 회전 링, 정면에 뜨는 조명, 인물이 남아 있으면 빼거나 이유를 적어. [가사나 물체만 얹은 구간](stage-review.md#무엇으로-보여-줄까)의 링과 조명은 무대를 가리지 않으면 ‘게임 배경을 그대로 씀’으로 충분해. 배경을 덮은 구간은 그 그림을 뺀 모습과 한 번 더 비교해.

### 함수와 검사 조건

소스를 열지 않고 쓸 수 있게 정리한 표야. 시각은 모두 음원 초, 길이는 미터, 색은 0~1의 `(r, g, b)`야.

| 호출 | 쓰는 법 |
|---|---|
| `Clock(bpm, changes=(), zero=0)` | `changes`는 채보의 `bpmEvents` 형식인 `{"b", "m"}` 목록이야. `beat(초)`와 `second(박)`으로 바꿔. 움직임을 직접 쓸 때는 `span(시작 초, 끝 초)`가 주는 시작 박과 `duration`을 써. 게임은 시작할 때의 BPM으로 길이를 재서, 변속을 지나면 두 박의 차이와 달라. 끝나는 박은 `reach(시작 박, duration)`이야. |
| `light(sec, group, rgb=None, intensity=1)` | 그룹 0~4. `rgb`를 빼면 꺼져. |
| `spin(sec, side, speed=0, clockwise=True)` | `side`는 2 또는 3, 속도는 0~4. 0이면 멈춰. |
| `shape(name, pos, size, rgb, envelope, roll=0, path=None, primitive="Cube", *, anchor=(0.5, 0.5))` | `envelope`은 `(초, 배율)` 또는 `(초, 폭, 높이, 깊이 배율)`이고 처음과 끝은 0. `path`는 `(초, x, y, z)`이고 첫 위치가 `pos`와 같아야 해. `primitive`는 `Cube`나 `Sphere`. |
| `ribbon(name, pos, size, rgb, envelope, roll=0, offsets=None)` | `envelope`은 `(초, 0~1)`이고 처음과 끝은 0. 시작이 6박 이후여야 해. `offsets`는 `(초, dx, dy, dz)`. |
| `prefab(name, asset, start, end, position=(0, 0, 0))` | `asset`은 번들 안의 `assets/….prefab`. |
| `surface(asset, start, end, curves)` | `assets/….mat`의 Float만 바꿔. `curves`는 `{"_Name": [(초, 값), …]}`이고 처음과 끝은 0. |
| `lettering(stage, label, line, start, end, rgb, …)` | `stage_lettering`의 함수야. 폭 합계 × `height`가 28을 넘으면 줄을 나눠. |
| `layer()`, `requirements()`, `merge(chart)` | 만든 부분, 필요한 모드, 합친 새 채보를 돌려줘. |

`stage_audit.py 이전.dat 이후.dat`는 다음을 봐. 파일명이 같고 폴더가 달라야 하며 두 폴더에 `Info.dat`가 있어야 해. **채보와 무대를 함께 만드는 곡이면 채보 담당의 폴더를 그대로 앞에 넣고 `--draft-info`를 붙여.** 그쪽 `Info.dat`는 환경과 미리듣기가 임시라서 안 붙이면 멈춰. 붙여도 난이도, NJS, 점프 오프셋, BPM, 음원은 같아야 하고, 나머지 차이는 `infoChanges`에 나와.

- 노트, 벽, BPM 이벤트와 원래 있던 연출이 그대로인지
- 조명(페이드·전환 포함)과 레이저 회전을 끝에서 껐는지, 도형과 프리팹이 사라지는지. 링 회전(`et=8`)은 한 번씩 실행돼서 끄는 명령이 필요 없어. `unverifiedLights`에 남은 명령은 종류(`et`), 값(`i`), 박(`b`)을 보고 따로 확인해.
- 쓴 모드가 `Info.dat`에 선언됐는지, 이미 쓰는 조명 그룹을 건드리지 않았는지
- `_songTimeOffset`이 0인지. 0이 아니면 박을 따로 대조해야 해
- Vivify를 썼으면 `--proof`에 넣은 [`bundle-check.json`](stage-build.md#unity에서-windows-번들-만들기)이 그 번들의 것인지, 재질이 모두 나타났다 사라지는지

`Unsupported …`와 `Review …`로 시작하는 오류는 결함이라는 판정이 아니라 **이 도구가 검사하지 못하는 형식**이라는 뜻이야. 통과시키려고 연출을 바꾸지 마. `Stage`로 만들지 않은 부분은 `stage_review.py`와 화면으로 확인하고, 못 본 것은 미확인으로 남겨.

## 장식이 붙어 있는 곳에서 드러내기

[앞뒤 장면을 정한 뒤](stage-entrances.md) 긴 난간에 빛이 걸려 선을 따라가는 경우를 보자. `scripts`에서 아래 예시를 실행하면 왼쪽 끝은 난간에 붙어 있고, 폭이 늘어나는 동안 굵기는 유지돼. 이 동작을 풍경 전체의 등장으로 반복하지 마.

```python
from stage_cues import Clock, Stage

stage = Stage("lantern", Clock(120, [{"b": 24, "m": 90}]))
stage.shape("rail", (-4, 1.2, 17), (2, .035, .035), (.98, .72, .38),
            [(10, 0), (10.2, .015, 1, 1), (11, 1), (12, 1),
             (12.8, .015, 1, 1), (13, 0)], roll=15, anchor=(0, .5))
```

- `pos`와 `path`는 **원래 크기일 때의 중심**이야. `anchor`는 회전 전 도형 안의 고정점이야. 왼쪽 아래가 (0, 0), 가운데가 기본값 (.5, .5), 바닥 가운데가 (.5, 0)이야. 이동 중에도 원래 경로에 붙어서 크기가 변해.
- 배율은 (초, 공통 배율)과 (초, 폭 배율, 높이 배율, 깊이 배율)을 섞어도 돼. 시작과 끝은 세 축 모두 0으로 둬. `shape`는 실제 크기를 바꿔. 투명도 변화가 필요하면 재질이나 `ribbon`의 `dissolve`를 검토해.
- 산이나 도시처럼 이미 규모가 있는 풍경은 [원경의 폭](stage-preset.md#큰-원경을-움직일-때)을 확보해. 가려진 동안에 준비하고 처음 드러나기 전부터 보이는 동안에는 원래 비율과 연속된 이동을 유지해. 시작부터 보여야 한다면 처음부터 제 크기로 배치한 환경이나 모델을 쓰고 초기화 프레임을 따로 확인해.

## 공유 무대의 판본별 점프 검사

[stage_variants.py](../scripts/stage_variants.py)로 제작 전과 최종본에서 모든 판본을 확인해. 맵 폴더, `Info.dat`, 루트에 파일을 둔 ZIP을 읽어. v2 정보 파일·v3 채보의 고정 시점과 고정 NJS를 지원해. `--span`으로 궤적을 투영할 때 NumPy를 추가로 사용해. 첫 명령은 여러 곡을 비교하고, 두 번째는 무대 수정 전후 한 쌍을 대조해. 마지막은 아래의 추가 장식 검사까지 모든 판본에 적용해.

```powershell
python -B -X utf8 scripts/stage_variants.py "A/Info.dat" "B.zip"
python -B -X utf8 scripts/stage_variants.py "A/stage" --before "A/before"
python -B -X utf8 scripts/stage_variants.py "A/stage" --before "A/before" --span 32 60 --strict
```

- `maps`의 각 항목은 입력 한 개야. `charts`에서 파일·모드·난이도·표시명과 해시를 확인해. `jump.jumpStartM`은 점프를 시작하는 깊이(m), `jump.halfSeconds`는 점프 시작부터 타격까지의 초, `approachLeadSeconds`는 점프 전 이동도 포함한 시간이야. `farthestJump`와 `longestJumpLead`는 각각의 최댓값을 표시해. 동률도 모두 남겨.
- `acrossPackages`는 입력 전체, `largestWithinPackageM`은 한 패키지 안에서 벌어진 가장 큰 차이야. 숫자를 공통 배경의 권장 거리로 쓰지 마. 한 곡의 판본이 여러 패키지에 나뉘면 [같은 음원과 시각을 대조](stage-readability.md#같은-무대를-쓰는-판본을-함께-확인해)한 뒤 그 곡 안에서 다시 집계해.
- `--before`는 판본 목록·설정과 플레이 데이터를 검사해. 채보 담당의 폴더를 넣으면 `--draft-info`를 붙여. `--span`까지 주면 판본마다 [무대의 도형과 벽](#추가한-장식의-가림-시각-찾기)을 `--near 0.65 --motion` 조건으로 검사해. 판정하지 못한 판본은 `judged`가 `none`으로 남고 나머지는 계속 검사해. `--strict`에서 종료값 1은 검토 후보, 2는 검사 실패야. 3은 어느 판본도 판정하지 못했다는 뜻이야. 긴 목록은 판본마다 앞의 5개 트랙만 나오고 `notShown`에 빠진 줄 수가 있어. `--all`은 다 보여 줘. `--span`이 없으면 가림을 계산하지 않아.
- 같은 배포본의 환경을 의도적으로 바꾼 경우에만 `--before 이전.zip --environment BigMirrorEnvironment --group structure`처럼 [실제 대상과 골라 끈 그룹](stage-focus.md)을 지정해. `--group`은 없거나 여러 개일 수 있어. 이 경로는 환경 이름·대상 외 메타데이터와 플레이 데이터·기본 조명 이벤트가 유지됐는지 확인해. 전체 조명 연결과 최종 무대 투영은 별도로 검사해. `--span`은 환경 변경과 섞지 마. 전환한 환경에서 새 장식을 추가하기 전 사본을 저장하고, 그 사본을 기준으로 장식 추가 후의 시야를 대조해.
- 전용 셰이더와 Vivify처럼 `unread`에 남는 것은 해당 맵의 투영기로 확인해. `stage_variants.inspect_map(path, before=original, review=project)`를 쓰면 `project(row, info, chart, old_info, old_chart)`가 판본마다 호출돼. `row["jump"]`와 그 채보의 `Clock(info["_beatsPerMinute"], chart.get("bpmEvents", []))`로 [접근 궤적](stage-readability.md)을 만들고, 그 판본의 검사 범위·가림 후보·미확인 항목을 딕셔너리로 반환해. 누락된 판본이나 지원 범위 밖의 이동은 직접 확인해.

## 추가한 장식의 가림 시각 찾기

[stage_sight.py](../scripts/stage_sight.py)는 두 번째 파일의 도형과 비판정 벽이 시각마다 어디 있는지 계산해 노트·폭탄·Arc 및 체인 양끝, HUD 사각형과 비교해. 첫 파일은 노트와 설정이 그대로인지 보는 데 써. 같은 음악이라도 **난이도마다** 실행해. 전체 경로를 찾은 뒤 문제가 있는 트랙만 좁혀 봐.

```text
python -B -X utf8 scripts/stage_sight.py "project/two-shores/before/ExpertPlusLightshow.dat" "project/two-shores/stage/ExpertPlusLightshow.dat" --span 0 16
python -B -X utf8 scripts/stage_sight.py "B/before/ExpertPlusStandard.dat" "B/ExpertPlusStandard.dat" --span 32 60 --prefix platformB.word --motion
```

- **`judged`가 `all`이면 구간의 도형과 벽을 다 읽었고, `part`면 `unread`에 적힌 것은 안 봤어.** 트랙이 없는 도형, 부모 트랙, 회전, 이징, 변속과 벽의 경로는 [게임의 규칙대로](../scripts/stage_shapes.py) 읽어. Vivify 물체, 켜거나 옮긴 기본 구조물, 장식용 노트, 게임 중에 정해지는 키는 못 읽어. Vivify 번들은 [stage_backdrop.py](stage-focus.md#빈-배경과-기본-조명은-조건에-맞을-때만-고치기)가 노트와 함께 봐. `unread`에는 종류, 이유, 개수, 이름 몇 개와 시각 범위가 나와. 미확인으로 알리고 통과로 세지 마. 읽을 수 있는 모양이 하나도 없으면 종료값 3이야.
- `--near`와 `--far`는 노트 접근 범위야. `cameraDepth.boundsM`은 정면 기준 무대 상자의 앞뒤 극값이야. 대상 카메라의 값을 확인했을 때 `--camera-clip 가까운m 먼m`으로 잘린 트랙과 시각을 봐. `Outside`는 상자 전체가 범위 밖이고 `Crossing`은 경계에 걸려. 모르면 `checked`가 거짓으로 남아. 거리와 크기를 함께 늘린 소품은 양안 깊이감도 비교해. Vivify 메시와 셰이더, 실행 중 카메라 변경은 따로 확인해.
- `--span`은 음원 초로 시작 포함·끝 제외야. 한 번에 180초 안쪽으로 잘라서 돌려. 기본 초당 60회, 눈 높이와 양옆·상하를 조합한 5개 시점, 깊이 2.7 m부터 초기 접근 시작점까지, 0.52m 접근 상자야. `--preset`으로 [프리셋](stage-preset.json)과 같은 형식의 프로젝트 값을 넣고 `--near`, `--far`, `--fps`, `--pad`를 조정할 수 있어. `--pad`는 노트에만 적용해. HUD의 가장자리에 여백을 요구하지 마.
- [점프 전과 자막 가림](stage-readability.md)도 확인해. `--near 0.65 --motion`으로 판정 지점까지 보고, 실제 리플레이의 `--jump-distance`(전체 JD, m)나 `--player-offset`(추가 박자) 중 하나만 적용해 기본값과 비교해. `--height-offset`은 정점의 높이 보정(m)이야. `jump`와 `croppedApproach`로 빠진 구간을 확인해. `frames.noteOcclusion`은 깊이상 노트를 가릴 수 있는 표본, `frames.preJumpOcclusion`은 그중 점프 전 표본이야. `findings`에서 두 수가 같은 트랙은 점프 전에만 가려. 멀리 세운 배경 벽이 대개 이래. 실제 불투명도와 표시 시작은 따로 확인해.
- **HUD 뒤에서 겹쳐 보이는 건 허용해.** `frames.hudBehind`와 `hudBehindTracks`는 참고용이고 경고하지 않아. 패널 앞에서 겹치는 `hudFront`, 패널 깊이에 걸치는 `hudPlane`, 합성 순서 때문에 실제로 위에 그려지는 `hudOverlay`만 가림 후보로 봐. `--hud-depth`로 측정한 패널 거리(m)를 넣을 수 있어. 기본 7m, 두께 13mm는 시험용 가정이야. 사용한 셰이더가 깊이를 무시하고 앞으로 그리는 게 확인되면 `--over-hud`로 해당 트랙 접두어를 명시해. 화면 후처리나 깊이를 바꾸는 모드는 실제 표시 순서를 따로 봐.
- `frames.note`는 노트 접근 상자와 겹친 표본 수야. `noteMargin`은 직접 겹침을 포함해 여유가 부족한 표본 수고 기본 1.5°는 검토용이야. `findings`에 트랙·첫 시각·마지막 시각과 첫 시점이 있어. 사이에 비는 시각도 있고 여러 눈과 트랙이 겹친 프레임은 한 번 세. `missingSamples`와 `noteCheck`를 보고 짧아서 못 본 장식이나 노트가 없는 구간을 구분해. `--strict`는 앞쪽 가림 후보·클리핑·표본 누락 때 종료값 1, 입력 오류는 2, 판정하지 못했으면 3이야. `note`·`noteMargin`·`noteBehind`는 정보용이라 `--strict`에서도 실패가 아니야. `noteUnknown`은 깊이를 더 확인해. **긴 목록은 앞의 15개 트랙만 한 줄씩 나와.** 빠진 줄 수가 `notShown`에 있으면 `--prefix`로 트랙을 좁히거나 `--all`로 다 봐. 깊이 검사를 무시하는 트랙은 `--overlay 접두사`로 표시하고 `noteOverlay`·`hudOverlay`를 확인해.
- 긴 벽이나 바닥의 먼 끝만 노트 뒤에 보이는 경우가 있어. 일반 깊이 검사에서는 장식 상자를 해당 노트나 HUD 뒷면까지만 잘라 다시 투영해. 먼 부분에서만 만나는 표본은 `noteBehind`·`hudBehind`로 남겨. 기울어진 물체는 둘레 사각형이 아니라 실제 윤곽으로 대조해.
- **옆으로 움직이거나 커지는 물체는 `--motion`으로 한 번 더 봐.** `edgePasses`에는 같은 장식의 왼쪽·오른쪽 끝이 노트·폭탄·Arc 또는 체인 양끝의 투영 상자와 만난 구간이 나와. 다섯 시점에서 본 같은 움직임은 한 줄로 합쳐. `track`, `cue`, `eye`(먼저 본 시점), `edge`, `start`·`end`(음원 초), `peakDegPerSec`(구간 안에서 가장 빠른 표본 간 각속도)를 확인해. 점프 중에 만난 것부터 나오고, `preJump`가 참이면 점프 전에만 만났어. 겹침 여백과 HUD를 빼고 인접한 두 표본 사이의 화면 각도를 선형으로 연결해. 양끝에서 안 겹쳐도 중간에 만나면 그 구간의 깊이를 대조해. 노트 뒤로 지나간 것은 목록에 없어. 나온 것은 `--strict` 검토 대상이야. 여러 조각에 걸친 같은 동작을 별개의 가림 횟수로 세지 마. 노트를 따라가며 원경도 자연스럽게 보였다면 그 근거를 남기고 유지해.
- 해당 시각에 실제로 구별되는 선이 있는지, 노트가 처음 보이는지, 시선을 빼앗는지 확인해. **경계가 겹친다는 이유로 원경을 빼지 마.** 표본 사이의 급회전·키 변경·등장·소멸과 정지한 큰 면은 이 보간만으로 알 수 없어. 필요하면 `--fps`를 높이고 원속도에서 확인해. `--far`와 `--near`는 실제로 본 접근 구간에 맞춰. 직접 만든 투영 코드가 있으면 `stage_sight.edge_intervals`에 앞뒤 두 시각의 동일한 조각과 노트를 각각 N×4 각도 배열로 넘길 수 있어.
- **그 시각의 직전과 직후를 그려 봐.** ‘한 칸 더’는 아래 획이 접근할 때 실제 판독을 방해해 문구와 원호를 위로 옮겼어. 연주곡에서는 곡선이 HUD 뒤를 지나도록 그대로 뒀어. 같은 화면 크기로 보이도록 깊이와 실물 크기를 함께 줄인 대조본에서만 앞으로 지나갔어. 시간과 화면 위치가 같아도 두 경우를 구분해.
- 결과가 비어도 실제 판독은 별개야. v3 채보를 정면 고정 시점에서 봐. NJS가 도중에 바뀌거나 레인이 회전하는 채보는 판정하지 않아. 0.008m 이하로 줄어든 폭·높이와 투명도 0.03 이하의 벽은 제외하고, 둥근 도형은 상자로, 조명 튜브는 늘 켜진 것으로 쳐. 정면 투영에는 실제 점프·컷과 회피 벽, Arc 몸체, 프리팹 내부, 조명·잔상과 원래 연출이 빠져. 특히 `wallsOutsideModel` 또는 `prefabsOutsideModel`이 있으면 그 실물과 노트 방향까지 별도 확인해. 화면 자체를 검사하지 않은 상태에서 가림이 없다고 보고하지 마.
