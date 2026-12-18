# Beat Saber Mapping

[English skill](en/beat-saber-mapping/SKILL.md) · [한국어 스킬](ko/beat-saber-mapping/SKILL.md) · [Downloads / 다운로드](https://github.com/deadpixel134/beat-saber-mapping/releases/latest)

A Codex skill for turning a song into playable Beat Saber patterns. Follow the vocals with one hand, let the other answer on the drums, then check whether both hands can reach the next phrase. Review v3 charts, add guide arcs to selected Tech swings and plan effects around the notes.

비트세이버 커스텀 맵을 만들고 다듬는 Codex 스킬입니다. 곡을 듣고 어떤 소리를 어느 손으로 칠지 정합니다. v3 채보에서 소절별 리듬과 손목 회전, 가림을 확인하고 Tech의 손 경로는 Arc로 연결할 수 있습니다. 무대는 노트가 들어오는 시점과 플레이어 시야에 맞춰 배치합니다.

## Install one edition · 한 언어만 설치하기

| Edition | ZIP | Guide |
| --- | --- | --- |
| English | [beat-saber-mapping-en.zip](https://github.com/deadpixel134/beat-saber-mapping/releases/latest/download/beat-saber-mapping-en.zip) | [Workflow and tools](en/beat-saber-mapping/SKILL.md) |
| 한국어 | [beat-saber-mapping-ko.zip](https://github.com/deadpixel134/beat-saber-mapping/releases/latest/download/beat-saber-mapping-ko.zip) | [제작 순서와 도구](ko/beat-saber-mapping/SKILL.md) |

1. Download one ZIP. Compare its SHA-256 with [SHA256SUMS.txt](https://github.com/deadpixel134/beat-saber-mapping/releases/latest/download/SHA256SUMS.txt). Both editions use the same skill name and include all eight Python tools. The English guides condense the Korean reference notes.
2. Extract the folder into your Codex skills directory, for example `~/.agents/skills/beat-saber-mapping/SKILL.md`. Keep any existing customized version separate. Restart Codex if the skill is missing.
3. Attach your own music or map and invoke `$beat-saber-mapping`. Use Python 3.12+ for the bundled scripts. Only the optional map installer requires Windows and a verified game root. For review or ZIP delivery only, say so in your prompt.

ZIP 하나를 내려받고 체크섬을 대조하세요. 두 언어판은 스킬 이름이 같습니다. 압축을 풀어 `beat-saber-mapping` 폴더를 개인 스킬 경로에 넣으세요. 기존에 편집한 스킬은 보존하세요. Codex가 스킬을 찾지 못하면 다시 시작하세요. 영어판은 한국어 참고 문서를 압축해 정리했으며 두 판 모두 Python 도구 8개를 제공합니다. Python 3.12 이상을 권장합니다. 게임에 설치할 때만 Windows와 실제 게임 경로가 필요합니다.

## Try a review · 검토 예시

> $beat-saber-mapping Review beats 32–48 of the attached Expert+ chart. Trace each hand into the next downbeat. Keep my timing and explain two options for the Tech turn. Review only.

> $beat-saber-mapping 첨부한 Expert+의 32~48박을 검토해 줘. 타이밍은 유지하고 다음 강박까지 손별 경로를 읽어 줘. Tech에서 손목을 돌리는 두 가지 방법을 비교해 줘. 이번에는 검토만 해 줘.

## What ships · 배포 범위

The two editions include review scripts, small input examples, a stage preset and summary statistics for 100 public BeatSaver maps. No songs, playable charts, game files, plugins or model weights are included. Review reports are screening aids. Check the result in the intended game and mod versions before sharing it.

곡, 플레이용 채보, 게임 파일과 모드 자체는 포함하지 않습니다. 통계는 공개 맵 100개의 비교 자료입니다. 수치만으로 플레이 가능 여부를 확정할 수 없으므로 실제 플레이 환경에서도 확인하세요. 공개할 때는 원본 소재에 대한 권한을 확인하고 채보 생성에 AI를 사용했다면 해당 항목을 표시하세요.

Terminology follows the [BSMG glossary](https://bsmg.wiki/mapping/glossary.html), [mapping guides](https://bsmg.wiki/mapping/) and [beatmap format](https://bsmg.wiki/mapping/map-format/beatmap.html). See [SongCore](https://github.com/Kylemc1413/SongCore) for custom labels and [BeatSaver’s terms](https://beatsaver.com/policy/tos) for uploads. This community project is maintained by dpxl.
