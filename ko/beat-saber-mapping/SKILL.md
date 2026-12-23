---
name: beat-saber-mapping
description: Beat Saber(비트세이버) 커스텀 맵을 만들거나 고치고 검토할 때 사용한다. 음원·MV 분석, 일반·Tech 채보와 안무, Expert++ 추가, NPS와 BeatLeader 별점 추정, 조명·가사·Cinema·Vivify·Noodle Extensions·Chroma 무대, 음량 조정, ZIP 검사와 로컬 설치를 다룬다.
---

# Beat Saber 맵 제작과 검토

공통 원칙과 맡은 역할부터 읽어. 새 맵과 전면 개편은 [단계표](#단계마다-꼭-읽을-것)를 따르고, 나머지 링크는 해당할 때만 열어.

- **위임·재개** — 사용자의 명시 조건과 이 스킬을 기준으로 삼아. 충돌하는 인계문을 바로잡고 제안·예시를 의무나 할당량으로 바꾸지 마.<br>(1) 단계를 시작할 때 `SKILL.md`의 [단계표](#단계마다-꼭-읽을-것)에서 맡은 줄의 꼭 읽을 절부터 읽어.<br>(2) **단계가 바뀌거나, 대화가 요약되거나, 멈췄다 이어 갈 때는 기억에 기대지 말고 `SKILL.md`와 요청 조건부터 다시 읽어.** 채보와 무대는 `python -B scripts/mapping_progress.py DIR --song 번호 --handoff chart`(무대는 `stage`)를 다시 실행하고, 메인은 `DIR`의 `request-scope.json`, `brief.json`과 `--brief`를 봐. 기록 폴더가 없는 작업은 원래 요청을 봐.<br>(3) **필수 지침을 조용히 건너뛰지 마.** 못 했거나 해당하지 않으면 이유를 `--next`에 남겨. 메인이 모아 마지막 채팅에 짧게 알려 줘. 지킨 것은 나열하지 마.<br>(4) **가사 전문을 채팅, 터미널, 진행 기록에 출력하지 마.** 파일로 저장하고 경로와 줄 번호로 말해. 가사를 출력하는 명령은 결과를 파일로 보내.
- **무인과 대화형** — 사용자가 처음부터 무인으로 하라고 분명히 말했을 때만 무인이야. 그 말이 없으면 대화형이야. 링크만 줬거나 답이 늦거나 예전 작업이 무인이었다는 이유로 무인이라고 짐작하지 마. 도중에 무인으로 하라고 하면 그때부터 무인이야. 대화형은 결과를 바꿀 미정 사항만 [하나씩 묻는](references/clarify.md) 방식이야. 이미 정한 것과 음원·파일로 확인할 수 있는 것은 묻지 마.
- **메인** — 요청·제외·판본·위임 범위를 보존해. 무인은 지정 영상 전부를 소리와 함께 확보하고 추천을 적용해. 시각과 판본을 공유해. 단일 곡도 채보와 무대를 함께 만들면 [두 담당을 분리하고 재개 지점을 저장해](references/handoffs.md). 위임할 방법이 없을 때만 [혼자 나눠 맡아](references/handoffs.md#위임할-수-없으면-혼자-나눠-맡아). `--handoff`로 넘겨.
- **제작 전** — 신규 제작·전곡 재편곡은 담당마다 실제 오디오 입력을 확인해. 소리를 입력받을 수 있는 채보·무대 담당은 각자 맵 음원 전곡을 반드시 직접 들어. 불가능할 때만 사유를 밝히고 [전곡 도구 분석](references/music-analysis.md)으로 진행해. 들은 범위와 분석 추정을 구분해. **맵의 0박은 등록한 음원의 0초야. 앞에 더한 무음도 박으로 세.**
- **채보** — 구절마다 칠 소리와 쉼을 [마디 표](references/arrangement.md)에 옮기고 [동선](references/flow.md)과 난이도를 지켜. 소리와 손에 맞는 연타와 공통 패턴을 임의로 제한하지 마.
- **무대** — 다른 문서와 어긋나면 이 항목을 따라.<br>(1) 뮤비가 있으면 [구간마다 실제 장면](references/stage-review.md)의 색, 장소, 소재, 전환을 찾아 옮기고, 없거나 정지화면이면 앨범아트의 색과 분위기, 가사의 뜻을 써. 영상을 그대로 트는 것은 요청받은 곡만 해.<br>(2) 장면을 전할 수 있는 [가장 단순한 조합](references/stage-concepts.md#모드-조합을-고르는-기준)을 골라. 보통은 Noodle Extensions + Chroma야. 그걸로 사라지는 깊이, 재질, 공간 변화가 있을 때 그 구간에만 Vivify를 더해.<br>(3) 메인 오브젝트는 필수가 아니야. 빼도 장면이 같으면 빼고, 쉬는 구절은 비워 둬. **덜어내라는 말은 역할이 없는 것에만 해당해.** 드롭과 마지막 후렴 같은 정점은 곡의 힘만큼 충분히 보여 줘. 그 이상 과장하라는 뜻은 아니야.<br>(4) 보컬곡은 [부른 구절](references/music-analysis.md#가사-확보와-동기화)을 반복과 짧은 응답까지 전부 온전히 읽히게 해. 필요한 글자가 도구나 글꼴에 없으면 직접 만들어. 없다는 이유로 가사를 빼거나 다른 글자로 바꾸지 마.<br>(5) 표현은 구절마다 곡에 맞게 고르고, 고를 이유가 없으면 그대로 둬. 노트나 가사가 안 읽힐 만큼 복잡하면 글자 말고 효과를 덜어.<br>(6) Vivify 장면과 겹치는 [환경 구조물](references/stage-focus.md#환경을-정리하면서-조명과-레이저-살리기)은 꺼. [빈 배경과 기본 조명](references/stage-focus.md#빈-배경과-기본-조명은-조건에-맞을-때만-고치기)은 그대로 두는 게 기본이고, 거기 적힌 조건에 맞을 때만 고쳐.<br>(7) 플레이어, 레인, 바닥, 수평선은 위아래로 움직이지 마. 다른 시점 이동도 [허락받은](references/clarify.md) 구간에만 써. 다음 노트가 읽힐 여백을 남겨.<br>(8) 보지 못한 것은 미확인으로, 추정한 가사 시각은 추정으로 남겨. 확인 못 한 가사 줄이나 추정한 시각이 있으면 전곡 확인이라고 하지 마.
- **부분 수정·조회** — [해당 작업](references/workflow.md#요청에-맞는-경로)만 수행해. 다른 판본과 수동 편집을 보존해.

<!-- 역할 항목은 mapping_progress.py가 한 줄씩 읽어 넘긴다. 줄을 나눌 때는 줄바꿈 대신 <br>을 쓴다. -->

## 단계마다 꼭 읽을 것

새 맵·재편곡·새 무대·전면 개편은 이 순서야. 채보나 무대만 만들면 다른 쪽 줄은 빼. 혼자 맡으면 여섯 줄을 차례로 다 하고 줄마다 다시 읽어. **‘남길 것’이 없으면 다음 단계로 넘어가지 마.** 저장은 `mapping_progress.py DIR --song 번호 --save chart --state ready --agent 이름 --file chart/난이도.dat --next "다음 일"`처럼 해. 막히면 `--state blocked`와 원인을 저장하고 할 수 있는 나머지를 이어 가. 표에 없는 도구는 읽던 절이 그 문제를 다룰 때만 써.

| 단계 | 꼭 읽기 | 해당하면 읽기 | 꼭 돌리기 | 남길 것 |
|---|---|---|---|---|
| **1. 준비** 메인 | [준비와 결정](references/workflow.md#준비와-결정), [원 요청](references/stage-review.md#1-원문에서-대상을-고정해), [음원과 영상](references/stage-review.md#2-실제-음원과-영상을-구분해), [최종 음원](references/handoffs.md#최종-음원을-하나로-맞춰), [진행 저장](references/handoffs.md#진행을-저장하고-이어-가기) | 대화형이면 [자료 받기](references/arrangement.md#대화형-제작), 새 음원이면 [음량](references/audio-levels.md), 혼자 맡으면 [나눠 맡기](references/handoffs.md#위임할-수-없으면-혼자-나눠-맡아) | `stage_review.py --init`, `mapping_progress.py --recording`, `--save brief` | 원 요청, 음원·영상 목록, 등록한 음원, `brief` |
| **2. 음원 파악** 채보, 무대 각자 | [음원 파악](references/arrangement.md#인터뷰-전-음원-파악), [진행 저장](references/handoffs.md#진행을-저장하고-이어-가기). 무대(채보 전용이면 채보)는 [영상 관찰](references/stage-review.md#3-판본별-관찰과-곡별-결정을-나눠), 보컬곡 무대는 [가사와 시각](references/music-analysis.md#가사-확보와-동기화)도 | 소리를 못 듣거나 박을 재야 하면 [전곡 분석](references/music-analysis.md#전곡과-필요한-소절), 결과를 바꿀 미정 사항이 있으면 구현 전에 메인이 [합의](references/clarify.md) | `mapping_progress.py --handoff` | 들은 범위나 분석 범위, 강박 하나의 초와 박. 무대는 영상 관찰과 기준 가사 |
| **3. 채보** 채보 | [마디 표](references/arrangement.md#제작-단계에서-타이밍을-확인하고-마디-표-만들기), [기본 칸](references/flow.md#1-일반-노트와-안무-나누기), [손 연결](references/flow.md#한-연결을-확인하는-방법), [빠른 검사](references/flow.md#4-읽기-전용-빠른-검사) | 대화형이면 [시범 구간](references/arrangement.md#합의한-콘셉트를-실제로-만들기), 요청 수치가 있으면 [필수 조건](references/checks.md#필수-조건과-예상치), Tech면 [손 경로](references/tech-phrase.md) | `flow_review.py`, `--save chart` | 마디 표, 전곡 난이도 파일 |
| **4. 무대** 무대 | [장면 고르기](references/stage-review.md#어떤-장면을-보여-줄까), [구절 기록](references/stage-review.md#구절과-완성본을-연결해), [만들기](references/stage-tools.md#파일을-만들고-검사하기). 보컬곡이면 [가사 대조](references/stage-review.md#부른-가사를-전곡에서-대조해)도 | Vivify를 쓰면 [환경 정리](references/stage-focus.md#환경을-정리하면서-조명과-레이저-살리기), [빈 배경과 기본 조명](references/stage-focus.md#빈-배경과-기본-조명은-조건에-맞을-때만-고치기), [번들과 색 공간](references/stage-build.md), 낱말을 강조하면 [이유와 시각](references/stage-direction.md#가사를-읽을-시간을-남겨) | 만들기 전 `stage_review.py`, `Stage`로 만든 뒤 `stage_audit.py`, Vivify를 쓰면 `stage_backdrop.py`, `--save stage` | 검토 행, 무대 파일, 고른 환경, 완성본 가사 |
| **5. 합치기** 메인 | [ZIP으로 묶기](references/handoffs.md#채보와-무대를-zip으로-묶어), [완성본 보기](references/quality.md#기본-검수는-한-번으로-끝내), [남길 기록](references/quality.md#무엇을-남기나), [검사 결과](references/stage-review.md#4-실제-결과를-대조해) | 보컬곡이면 [가사 대조](references/stage-review.md#부른-가사를-전곡에서-대조해), 가림이나 다른 문제가 보이면 [가독성](references/stage-readability.md)과 [원인별 검사](references/checks.md) | 묶기 절의 검사, `stage_review.py --inspect`, `--final`, `--save package` | 통과한 ZIP, 미확인·추정 목록 |
| **6. 전달** 메인 | [제작과 전달](references/workflow.md#제작과-전달) | 설치하면 [설치](references/install.md), 다 끝나면 [산출물·백업 삭제를 한 번 묻기](references/workflow.md#완료-후-정리) | 설치하면 `install_map.py` | 짧은 마지막 채팅. 못 한 지침과 이유 포함 |

정밀 검사는 문제나 요청이 있을 때만 하고, 별도 보고 자료는 요청할 때만 만들어.

스킬 폴더에서 `python -B scripts/read_section.py checks`로 목차와 줄 번호를 보고 `checks:10-14`처럼 필요한 절만 읽어. 위의 다시 읽기가 아니면 같은 자료는 다시 출력하지 마.
