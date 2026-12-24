# Beat Saber Mapping

[English skill](en/beat-saber-mapping/SKILL.md) · [한국어 스킬](ko/beat-saber-mapping/SKILL.md) · [Downloads / 다운로드](https://github.com/deadpixel134/BSLLM/releases/latest)

A Codex skill for creating and reviewing Beat Saber custom maps. Plan how the player moves between phrases, place musical effects behind the action, and check the approach of each difficulty. Try the stage preview with Python alone.

비트세이버 커스텀 맵을 만들고 다듬는 Codex 스킬입니다. 한 손이 베기를 마친 뒤 다음 타를 준비하는 과정과 양손을 따라 무게중심이 이동하는 경로를 검토합니다. 무대에서는 노트 뒤로 배경을 이어 주고 조명과 회전 레이저를 유지하면서 시야를 가리는 구조물만 골라냅니다.

## Install one edition · 한 언어만 설치하기

| Edition | ZIP | Guide |
| --- | --- | --- |
| English | [beat-saber-mapping-en.zip](https://github.com/deadpixel134/BSLLM/releases/latest/download/beat-saber-mapping-en.zip) | [Workflow and tools](en/beat-saber-mapping/SKILL.md) |
| 한국어 | [beat-saber-mapping-ko.zip](https://github.com/deadpixel134/BSLLM/releases/latest/download/beat-saber-mapping-ko.zip) | [제작 순서와 도구](ko/beat-saber-mapping/SKILL.md) |

1. Download one ZIP and compare it with [SHA256SUMS.txt](https://github.com/deadpixel134/BSLLM/releases/latest/download/SHA256SUMS.txt). Both editions have the same skill name and tools. English guides condense the Korean references.
2. Extract the enclosed `beat-saber-mapping` folder into your Codex skills directory. For example, check for `~/.agents/skills/beat-saber-mapping/SKILL.md`. Keep customized versions separate. Restart Codex if needed.
3. Attach your own track or map and invoke `$beat-saber-mapping`. Use Python 3.12 or later. Only local map installation requires Windows and a verified game path. Specify review or ZIP delivery in your prompt to leave the game untouched.

ZIP 하나만 받아 SHA-256을 확인하세요. 두 판의 스킬 이름과 도구는 같고 영어판은 참고 내용을 간추렸습니다. 압축 안의 `beat-saber-mapping` 폴더를 Codex 스킬 경로에 넣으세요. 직접 수정한 기존 버전은 따로 보관하세요. 스킬이 보이지 않으면 Codex를 다시 시작하세요. Python 3.12 이상을 권장합니다. 게임에 직접 설치할 때만 Windows와 실제 게임 경로가 필요합니다.

## Unattended or interactive · 무인과 대화형

The skill asks about open choices one at a time. Say “unattended” in your first message to let it apply its own recommendations. If a star estimate only partly overlaps your range, the map is still finished and installed, and the report says so.

기본은 대화형이라 결과를 바꾸는 결정만 하나씩 묻습니다. 처음부터 “무인으로”라고 말하면 추천안을 적용해 끝까지 만듭니다. 별점 추정이 요청 범위와 일부만 겹치면 설치까지 마치고 경계에 걸렸다고 알려 줍니다.

## Audio and lyrics · 음원과 가사

[Analyze a local track and align lyrics](en/beat-saber-mapping/references/music-analysis.md) using FFmpeg, NumPy and SciPy. Workers with audio input still listen to the full track. Without that input, disclose the limitation and use full-track signal analysis. Keep direct listening and estimates separate in role checkpoints.

[전곡 분석과 가사 동기화](ko/beat-saber-mapping/references/music-analysis.md)에 FFmpeg, NumPy와 SciPy를 사용합니다. 소리를 입력받을 수 있는 담당은 여전히 각자 전곡을 직접 듣습니다. 입력이 불가능한 담당은 사유를 밝히고 전곡을 도구로 분석합니다. 인계할 때 직접 들은 범위와 분석 추정을 구분합니다.

## Moving to v2 · v2 전환 안내

Use one skill for mapping, stage design and focused edits. Start a new batch from its original song list. Keep the request, source assignments and review **outside the map ZIPs**. For a v1 review, recover the original request first. Use `--refresh` to save a backup and reopen entries that need evidence.

스킬 호출 이름은 그대로입니다. 새 묶음은 원래 곡 목록에서 시작하세요. 원 요청, 제작 목록, 검토 기록은 **맵 ZIP 밖에** 보관하세요. v1 기록은 원 요청을 먼저 복원한 뒤 `--refresh`로 이전 기록을 보존하고 필요한 근거를 보완할 수 있습니다.

| Work · 작업 | Review location · 검토 위치 | Installer option · 설치 옵션 |
| --- | --- | --- |
| New stage or major redesign · 새 무대 또는 전면 개편 | Beside the ZIPs · ZIP 옆 | `--stage-review` |
| New charts only · 신규 채보 전용 | Separate folder · 별도 자료 폴더 | `--chart-review DIR` |
| Import or limited edit without review records · 검토 파일 없는 기존 맵 가져오기 또는 부분 수정 | Existing map · 기존 맵 | `--existing-map` |

For a numbered UTF-8 table, [capture the original request](en/beat-saber-mapping/references/stage-review.md) once. Assign the audio and all video edits separately in `stage-sources.json`. Unattended work fetches assigned footage with sound before listening, reusing verified copies. With a music video, the stage follows its actual shots. The footage itself plays only when you ask for it. The skill picks the [simplest combination of mods](en/beat-saber-mapping/references/stage.md#choose-the-simplest-combination) that conveys the scene. Run `--final` even for ZIP-only delivery and skip installation in that case.

번호가 있는 UTF-8 표는 [곡별 검토 안내](ko/beat-saber-mapping/references/stage-review.md)에 따라 한 번 읽어 원 요청으로 보존합니다. `stage-sources.json`에는 실제 맵 음원과 영상 판본을 따로 적습니다. 무인 작업은 청취 전에 지정한 영상을 소리와 함께 확보하며, 검증한 저장본은 재사용합니다. 뮤직비디오가 있으면 실제 장면을 구간마다 옮기고, 영상 자체는 요청한 곡에서만 재생합니다. 모드는 장면을 전할 수 있는 [가장 단순한 조합](ko/beat-saber-mapping/references/stage-concepts.md#모드-조합을-고르는-기준)을 고릅니다. ZIP만 요청받아도 `--final`을 실행하고 설치는 생략합니다.

The example records the list only. Adapt the mode, output and exclusions to your request. 아래 예시는 목록만 기록합니다. 진행 방식, 전달 범위와 제외 번호를 요청에 맞게 바꾸세요.

```sh
python -B scripts/stage_review.py dist --capture songs.txt --mode unattended --delivery zip --exclude 3 --variants "Expert+" Tech
```

### Separate roles and resume work · 역할 분담과 작업 재개

For a combined build, follow the [per-song handoff guide](en/beat-saber-mapping/references/handoffs.md) even for a single link. Use `python -B scripts/mapping_progress.py DIR --song 7 --handoff stage` or `--handoff chart` for current role guidance, the recorded request and the next action. Keep proposed scenes optional. Register the finished recording once with `--recording` so both workers build on the same clock. Vocal songs [show every sung line and return](en/beat-saber-mapping/references/stage-review.md#check-every-sung-line). After an interruption or a conversation summary, run `--handoff` for the same role first, or `--handoff main` for the lead. It shows the current step and the sections to read. `python -B scripts/mapping_progress.py DIR --brief` lists every song. For existing stage reviews, retain the sources and add the [lyric decision, scene cues and development](en/beat-saber-mapping/references/stage-review.md#link-the-phrase-to-the-finished-scene) before the next build. Review recurring shapes against the final ZIP. Chart-only work skips scene decisions.

한 곡도 채보와 무대를 [별도 담당에게 맡기세요](ko/beat-saber-mapping/references/handoffs.md). `python -B scripts/mapping_progress.py DIR --song 7 --handoff stage` 또는 `--handoff chart`로 최신 역할 지침과 요청 조건, 다음 작업을 확인합니다. 장면 제안은 곡에 따라 바꿀 수 있습니다. 완성된 음원은 `--recording`으로 한 번 등록해 두 담당이 같은 시각을 씁니다. 보컬곡은 [반복을 포함한 전곡 가사](ko/beat-saber-mapping/references/stage-review.md#부른-가사를-전곡에서-대조해)를 보여 주고 대조합니다. 작업이 끊기거나 대화가 요약되면 같은 역할의 `--handoff`부터 실행하세요. 메인은 `--handoff main`입니다. 지금 단계와 읽을 절이 나옵니다. 모든 곡의 상태는 `python -B scripts/mapping_progress.py DIR --brief`로 봅니다. 이전 무대 기록은 출처를 유지하고 [가사 선택과 주요 장면](ko/beat-saber-mapping/references/stage-review.md#구절과-완성본을-연결해)을 보완하세요. 반복 도안은 최종 ZIP에서 대조합니다. 채보 전용 검토에는 무대 판단이 필요 없습니다.

Use `--brief` with progress queries and stage inspection, comparison or final checks for compact output. The lead [checks key passages once](en/beat-saber-mapping/references/quality.md) using `--inspect SONG`, then runs `--final`. A concrete issue or an explicit request can warrant closer inspection. The default builds both roles. Choose `stage-only` or `chart` only for that original scope. Keep private preview files and observations outside the ZIP. Repeat counts and matching patterns are diagnostic. A mirrored chorus can stay without a separate comparison. Before building, both workers listen to the recording once each. Screen visibility geometrically across each chart and investigate suspected obstructions locally. Results stay in chat unless you ask for a separate report.

진행 조회와 무대 검토·비교·최종 검사에서는 `--brief`로 출력을 줄일 수 있습니다. 메인이 `--inspect SONG`으로 [핵심 구간을 한 번 확인](ko/beat-saber-mapping/references/quality.md)한 뒤 `--final`을 실행합니다. 문제가 발견되거나 요청이 있을 때만 검토 범위를 넓힙니다. 원 요청이 한 분야만 다루면 `stage-only` 또는 `chart`를 선택하세요. 미리보기와 검토 기록은 ZIP 밖에 둡니다. 연타 횟수와 패턴 일치는 참고용입니다. 반복 후렴에 맞는 좌우 반전은 별도 비교 기록 없이 유지할 수 있습니다. 제작 전에 채보와 무대 담당이 각각 전곡을 한 번 듣습니다. 시야는 판본별로 전 구간을 기하학적으로 검사한 뒤 가림이 의심되는 곳만 자세히 봅니다. 결과는 채팅으로 요약하고 별도 보고 자료는 요청할 때만 만듭니다.

## Preview a stage · 무대 미리보기

From the extracted skill folder, run the commands below. Open `focus.svg` in a browser. At beat 33, compare the two props with the HUD. At 34.6 and 35, follow the rays back toward the center. Use a fresh filename each time.

압축을 푼 스킬 폴더에서 실행하고 `focus.svg`를 브라우저로 여세요. 33박에서는 소품이 정면과 양쪽 HUD 사이에 들어오는지, 34.6박과 35박에서는 광선이 원경부터 양옆으로 이어지는지 비교해 보세요. 다시 만들 때는 새 파일명을 쓰세요.

```sh
python -B -S scripts/stage_preview.py references/focus-example.json --beats 33 34.6 35 --out focus.svg
python -B -S scripts/stage_environment.py --environment BigMirrorEnvironment --group structure
python -B -S scripts/stage_environment.py --environment FitBeatEnvironment
```

The preview is a geometric diagram. The two read-only inspections return `environment_unverified` until `stage_backdrop_env.py` has read that environment from your own game. No game, XR toolkit or third-party package is needed here. Lighting, bloom and stereo visibility still need an in-game check.

이 예시는 게임이나 별도 XR 도구, 추가 패키지 없이 실행됩니다. 그림은 입력한 배치를 투영한 것입니다. 두 환경 검사 명령은 파일을 수정하지 않으며, `stage_backdrop_env.py`로 자신의 게임에서 환경 자료를 뽑기 전에는 `environment_unverified`로 표시합니다. 조명과 발광, 양안 시야는 게임에서 별도로 확인해야 합니다.

[Stage audit](en/beat-saber-mapping/references/stage-tools.md) checks light fades, transitions, ring rotations and laser spins separately. Review any `unverifiedLights` by event type, value and beat. Run `stage_backdrop_env.py GAME_ROOT --list` without UnityPy to see previously extracted environments.

[무대 검사](ko/beat-saber-mapping/references/stage-tools.md)는 조명 페이드·전환, 링 회전, 레이저 회전을 구분합니다. `unverifiedLights`에 나온 명령은 종류와 값, 박을 보고 따로 확인하세요. UnityPy가 없어도 `stage_backdrop_env.py GAME_ROOT --list`로 이미 뽑아 둔 환경을 볼 수 있습니다.

## Find gaps and stray lights in a Vivify stage · 빈 배경과 떠 있는 조명 찾기

[stage_backdrop.py](en/beat-saber-mapping/references/stage-focus.md#fix-empty-background-or-built-in-lights-only-under-these-conditions) draws a map's Vivify prefabs together with the built-in environment and lists places where the background shows through, a built-in light floats over the scene or the scenery covers a note. With `--look` it draws chosen seconds and with `--lines` one picture per caption line. These pictures also hold decorative walls, Chroma shapes and the notes, and they work for maps without a bundle. The game stays closed. Results are candidates, not verdicts. It needs Unity 2021.3 on Windows, NumPy, SciPy and Pillow, plus UnityPy to read environments from your own copy of the game. Only Big Mirror has been compared with real game pictures so far. Grouped lights, bloom, particles and screen effects are not modeled, and the list of candidates covers Vivify prefabs only.

[stage_backdrop.py](ko/beat-saber-mapping/references/stage-focus.md#빈-배경과-기본-조명은-조건에-맞을-때만-고치기)는 맵의 Vivify 프리팹과 게임 기본 환경을 함께 그려, 배경이 새거나 기본 조명이 장면 위에 떠 있거나 무대가 노트를 가리는 곳을 찾습니다. `--look`은 고른 초의 그림을, `--lines`는 자막 줄마다 그림 한 장을 그립니다. 이 그림에는 장식용 벽과 Chroma 도형, 노트도 함께 나오고 번들이 없는 맵도 그릴 수 있습니다. 게임은 켜지 않습니다. 결과는 결함 판정이 아니라 확인할 후보입니다. Windows용 Unity 2021.3, NumPy, SciPy, Pillow가 필요하고, 자신의 게임에서 환경 자료를 뽑을 때는 UnityPy도 필요합니다. 실제 게임 화면과 대조한 환경은 아직 Big Mirror뿐입니다. 그룹 조명, 빛 번짐, 입자, 화면 효과는 계산하지 않으며, 후보 찾기는 Vivify 프리팹만 봅니다.

## Guides · 주제별 가이드

| Task | English | 한국어 |
| --- | --- | --- |
| Hand movement | [Outer lanes](en/beat-saber-mapping/references/outer-flow.md) · [Diagonals](en/beat-saber-mapping/references/diagonal-context.md) · [Tech](en/beat-saber-mapping/references/tech-scenes.md) | [양손 이동](ko/beat-saber-mapping/references/outer-flow.md) · [대각선과 연타](ko/beat-saber-mapping/references/diagonal-context.md) · [Tech 사례](ko/beat-saber-mapping/references/tech-scenes.md) |
| Stage | [Framing and light controls](en/beat-saber-mapping/references/stage-focus.md) · [Approach by difficulty](en/beat-saber-mapping/references/stage-readability.md) | [소품·광선과 조명 유지](ko/beat-saber-mapping/references/stage-focus.md) · [난이도별 접근 시야](ko/beat-saber-mapping/references/stage-readability.md) |
| Music | [Pitched props](en/beat-saber-mapping/references/musical-objects.md) · [Lyrics](en/beat-saber-mapping/references/lyric-transitions.md) · [Constant gain](en/beat-saber-mapping/references/audio-levels.md) | [음정을 보여 주는 소품](ko/beat-saber-mapping/references/musical-objects.md) · [가사 강조와 전환](ko/beat-saber-mapping/references/lyric-transitions.md) · [전곡 고정 게인](ko/beat-saber-mapping/references/audio-levels.md) |
| Tools | [Exercises and dependencies](en/beat-saber-mapping/references/stage-tools.md) | [실행 예시와 선택 의존성](ko/beat-saber-mapping/references/stage-tools.md) |

## Try a review · 검토 예시

> $beat-saber-mapping Review beats 32–48 of the attached Expert+ chart. Trace each hand into the next downbeat. Keep my timing and explain two options for the Tech turn. Review only.

> $beat-saber-mapping 첨부한 Expert+의 32~48박을 검토해 줘. 타이밍은 유지하고 다음 강박까지 손별 경로를 읽어 줘. Tech에서 손목을 돌리는 두 가지 방법을 비교해 줘. 이번에는 검토만 해 줘.

## Test from source · 저장소에서 검사하기

Use the repository root. Use NumPy, SciPy and Pillow to include the projection and timing tests. The second command uses FFmpeg with libvorbis, ffprobe, NumPy, SciPy and yt-dlp. It serves generated clips on the loopback interface, simulates a failed download and verifies installation in a temporary library.

저장소 루트에서 실행하세요. 투영과 시점 검사까지 실행하려면 NumPy, SciPy와 Pillow를 준비하세요. 두 번째 명령은 libvorbis를 지원하는 FFmpeg, ffprobe, NumPy, SciPy와 yt-dlp를 사용합니다. 이 컴퓨터에서만 접근할 수 있는 임시 서버로 합성 영상의 다운로드와 복구를 시험하고 임시 폴더에서 설치를 검증합니다.

```sh
python -B -X utf8 -m unittest discover -s tests -v
python -B -X utf8 tests/local_workflow.py -v
```

## What ships · 배포 범위

Each edition includes command-line tools, reusable Python helpers, example inputs, a stage preset, observations on 100 public BeatSaver maps and 22 Tech comparisons. Reference downloads use yt-dlp and ffprobe, with FFmpeg for merging. [Preview checks](en/beat-saber-mapping/references/quality.md) read SVG with Python, still images with Pillow or FFmpeg and video with FFmpeg. Optional analyses use NumPy or SciPy. [Fixed-camera note projection](en/beat-saber-mapping/references/stage-readability.md#align-a-cropped-render-before-combining-layers) uses FFmpeg, NumPy and Pillow. No recordings, playable maps, game files, plugins or personal libraries are bundled. Verify the result with the intended game and mod versions.

각 언어판에 명령줄 도구와 Python 보조 모듈, 예시와 무대 프리셋, 공개 맵 100개의 관찰 자료와 Tech 비교 22건을 담았습니다. 참고 영상은 yt-dlp로 내려받고 ffprobe로 검사합니다. 영상과 소리를 합칠 때는 FFmpeg를 씁니다. [완성본 검토](ko/beat-saber-mapping/references/quality.md)에서 SVG는 Python으로, 그림 파일은 Pillow나 FFmpeg로, 동영상은 FFmpeg로 읽습니다. 일부 분석에는 NumPy 또는 SciPy가 필요합니다. [고정 카메라에 노트를 투영](ko/beat-saber-mapping/references/stage-readability.md#잘라낸-영상과-노트를-합칠-때)할 때는 FFmpeg, NumPy, Pillow를 사용합니다. 음원, 플레이용 채보, 게임 파일, 모드와 개인 자료는 포함하지 않습니다. 맵을 공개할 때는 원본 소재에 대한 권한을 확인하고 채보 생성에 AI를 사용했다면 해당 항목을 표시하세요.

Terminology follows the [BSMG glossary](https://bsmg.wiki/mapping/glossary.html), [mapping guides](https://bsmg.wiki/mapping/) and [beatmap format](https://bsmg.wiki/mapping/map-format/beatmap.html). See [SongCore](https://github.com/Kylemc1413/SongCore) for custom labels and [BeatSaver’s terms](https://beatsaver.com/policy/tos) for uploads. This community project is maintained by dpxl.
