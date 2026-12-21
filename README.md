# Beat Saber Mapping

[English skill](en/beat-saber-mapping/SKILL.md) · [한국어 스킬](ko/beat-saber-mapping/SKILL.md) · [Downloads / 다운로드](https://github.com/deadpixel134/beat-saber-mapping/releases/latest)

A Codex skill for creating and reviewing Beat Saber custom maps. Plan how the player moves between phrases, place musical effects behind the action, and check the approach of each difficulty. Try the stage preview with Python alone.

비트세이버 커스텀 맵을 만들고 다듬는 Codex 스킬입니다. 한 손이 베기를 마친 뒤 다음 타를 준비하는 과정과 양손을 따라 무게중심이 이동하는 경로를 검토합니다. 무대에서는 노트 뒤로 배경을 이어 주고 조명과 회전 레이저를 유지하면서 시야를 가리는 구조물만 골라냅니다.

## Install one edition · 한 언어만 설치하기

| Edition | ZIP | Guide |
| --- | --- | --- |
| English | [beat-saber-mapping-en.zip](https://github.com/deadpixel134/beat-saber-mapping/releases/latest/download/beat-saber-mapping-en.zip) | [Workflow and tools](en/beat-saber-mapping/SKILL.md) |
| 한국어 | [beat-saber-mapping-ko.zip](https://github.com/deadpixel134/beat-saber-mapping/releases/latest/download/beat-saber-mapping-ko.zip) | [제작 순서와 도구](ko/beat-saber-mapping/SKILL.md) |

1. Download one ZIP and compare it with [SHA256SUMS.txt](https://github.com/deadpixel134/beat-saber-mapping/releases/latest/download/SHA256SUMS.txt). Both editions have the same skill name and tools. English guides condense the Korean references.
2. Extract the enclosed `beat-saber-mapping` folder into your Codex skills directory. For example, check for `~/.agents/skills/beat-saber-mapping/SKILL.md`. Keep customized versions separate. Restart Codex if needed.
3. Attach your own track or map and invoke `$beat-saber-mapping`. Use Python 3.12 or later. Only local map installation requires Windows and a verified game path. Specify review or ZIP delivery in your prompt to leave the game untouched.

ZIP 하나만 받아 SHA-256을 확인하세요. 두 판의 스킬 이름과 도구는 같고 영어판은 참고 내용을 간추렸습니다. 압축 안의 `beat-saber-mapping` 폴더를 Codex 스킬 경로에 넣으세요. 직접 수정한 기존 버전은 따로 보관하세요. 스킬이 보이지 않으면 Codex를 다시 시작하세요. Python 3.12 이상을 권장합니다. 게임에 직접 설치할 때만 Windows와 실제 게임 경로가 필요합니다.

## Review each stage · 곡별 무대 검토

For a new stage or major redesign, start the [stage review](en/beat-saber-mapping/references/stage-review.md) before listening. Unattended runs automatically download assigned video references with sound or reuse verified copies. Watch each edit before choosing Cinema, original effects or a combination. Keep reference downloads outside map ZIPs. Use `--stage-review` when installing these maps. Volume-only edits and imports with unchanged stages keep their usual workflow.

무대를 새로 만들거나 크게 바꿀 때는 음원을 듣기 전에 [곡별 무대 검토](ko/beat-saber-mapping/references/stage-review.md)를 시작합니다. 무인 작업에서는 지정된 참고 영상을 소리와 함께 자동으로 내려받고, 같은 영상이 이미 있으면 검증한 뒤 재사용합니다. 각 버전을 보고 Cinema 재생과 직접 만든 효과를 함께 쓸지, 한 가지만 쓸지 정합니다. 참고 영상은 맵 ZIP 밖에 보관하고 설치할 때는 `--stage-review`를 붙이세요. 음량만 조정하거나 기존 무대를 그대로 가져올 때는 종전 절차를 유지합니다.

## Preview a stage · 무대 미리보기

From the extracted skill folder, run the commands below. Open `focus.svg` in a browser. At beat 33, compare the two props with the HUD. At 34.6 and 35, follow the rays back toward the center. Use a fresh filename each time.

압축을 푼 스킬 폴더에서 실행하고 `focus.svg`를 브라우저로 여세요. 33박에서는 소품이 정면과 양쪽 HUD 사이에 들어오는지, 34.6박과 35박에서는 광선이 원경부터 양옆으로 이어지는지 비교해 보세요. 다시 만들 때는 새 파일명을 쓰세요.

```sh
python -B -S scripts/stage_preview.py references/focus-example.json --beats 33 34.6 35 --out focus.svg
python -B -S scripts/stage_environment.py --environment BigMirrorEnvironment --group structure
python -B -S scripts/stage_environment.py --environment FitBeatEnvironment
```

The preview is a geometric diagram. The two read-only inspections return `environment_unverified` without a scene inventory. No game, XR toolkit or third-party package is needed here. Lighting, bloom and stereo visibility still need an in-game check.

이 예시는 게임이나 별도 XR 도구, 추가 패키지 없이 실행됩니다. 그림은 입력한 배치를 투영한 것입니다. 두 환경 검사 명령은 파일을 수정하지 않으며, 실제 환경 목록이 없으면 `environment_unverified`로 표시합니다. 조명과 발광, 양안 시야는 게임에서 별도로 확인해야 합니다.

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

## What ships · 배포 범위

Each edition includes 26 command-line tools, seven Python helpers, example inputs, a stage preset, observations on 100 public BeatSaver maps and 22 Tech comparisons. Reference downloads use yt-dlp and ffprobe, with FFmpeg for merging. Some optional tasks use NumPy or SciPy. No recordings, playable maps, game files, plugins or personal libraries are bundled. Verify the result with the intended game and mod versions.

각 언어판에 명령줄 도구 26개와 Python 보조 모듈 7개, 예시와 무대 프리셋, 공개 맵 100개의 관찰 자료와 Tech 비교 22건을 담았습니다. 참고 영상은 yt-dlp로 내려받고 ffprobe로 검사합니다. 영상과 소리를 합칠 때는 FFmpeg를 씁니다. 일부 기능에는 NumPy 또는 SciPy가 필요합니다. 음원, 플레이용 채보, 게임 파일, 모드와 개인 자료는 포함하지 않습니다. 맵을 공개할 때는 원본 소재에 대한 권한을 확인하고 채보 생성에 AI를 사용했다면 해당 항목을 표시하세요.

Terminology follows the [BSMG glossary](https://bsmg.wiki/mapping/glossary.html), [mapping guides](https://bsmg.wiki/mapping/) and [beatmap format](https://bsmg.wiki/mapping/map-format/beatmap.html). See [SongCore](https://github.com/Kylemc1413/SongCore) for custom labels and [BeatSaver’s terms](https://beatsaver.com/policy/tos) for uploads. This community project is maintained by dpxl.
