# 맵 음원에서 구절 찾기

## 전곡과 필요한 소절

[제작 전 청취 기준](arrangement.md)을 따라. 모든 담당이 쓸 수 있어. 스킬 폴더에서 FFmpeg와 NumPy·SciPy를 사용해. 아래 숫자는 예시야. 같은 파일의 분석은 공유하고 짧은 구간만 자세히 봐.

~~~sh
python -B scripts/music_analysis.py song.egg --bpm 160
python -B scripts/music_analysis.py song.egg --bpm 160 --origin 4.62 --span 4 --seconds 9 13 --stem voice vocals.ogg --stem kit drums.ogg
~~~

- 앞 무음까지 포함한 맵 초로 읽어. 두 도구 모두 `--zero`는 0박의 맵 초야. 실제 맵이 0초부터 박을 세면 무음을 다시 더하지 마. 변속은 기본 `--bpm`과 `--events Expert.dat`의 v3 bpmEvents를 함께 쓰거나, 대신 `--grid anchors.json`에 증가하는 `[[초,박], ...]`을 줘. 사이를 선형 보간하니 속도가 바뀌는 곳과 음원 양끝을 포함해. 마디 시작 후보를 맵 박으로 오인하지 마.
- 박을 모르면 옵션 없이 시작해. `pulseCandidates`는 반복 주기와 위상(초) 추정이야. 반속·배속 후보, 첫 강박과 끝쪽 밀림을 대조해. 추정 박은 임시야. 주기가 불분명하면 초만 나와. `--origin`은 묶음을 시작할 박, `--span`은 묶을 박 수야. 박이 없으면 초 단위야. 이 묶음이 실제 마디나 구절을 확정하지 않아.
- `windows`에서 `dbOrder` 순서의 상대 레벨(믹스 최대 프레임 기준 dB), 어택 수, 두드러진 변화 후보 `change`(초)와 비슷한 앞 구간 `similar`(초와 유사도)를 봐. 앞뒤와 반복을 대조해 진입·쉼·잔향, 반주 교대와 음색 변화를 찾아. 비슷한 리듬에도 다른 선율이 들어와. 경계가 묻히면 묶음을 좁혀.
- `--seconds`는 해당 범위의 템포 후보 `localBpmCandidates`와 어택을 [맵 초, 박, 해당 파트 내 상대 강도, 주된 대역]으로 줘. `mix`는 대역 구분이 약해. `--bands`로 대역별 후보도 봐. 강한 저역만으로 킥과 베이스를 구별할 수 없어. 같은 길이와 시작점을 확인한 분리 음원은 `--stem 이름 파일`로 더해. 분리 누출·지속음·약한 자음은 놓치거나 잘못 잡을 수 있어. 악기명은 분리 파트, 연주 장면, 악보 등과 대조하고 불확실하면 소리의 성질로 설명해.
- [기존 마디 표](arrangement.md)에서 판단해. 예컨대 보컬이 쉬는 사이 리프가 이어지면 한 손이 답하고, 함께 끊기면 다음 베기를 준비할 수 있어. [무대](stage-flow.md)는 같은 시각에 전경을 비울지, 응답 동작을 남길지 골라. 검출점을 전부 타격이나 점멸로 옮기지 마.

## 가사 확보와 동기화

이번 판본의 공식 가사·영상 설명·화면 속 문구와 자막을 찾아. 한 곳이 비거나 틀리면 다른 출처를 확인해. 허용된 지정 영상에만 아래 예처럼 원어 자막과 설명을 받아. 언어 코드는 곡에 맞춰 바꿔. 자동 자막·번역·화면에 남은 이전 줄은 따로 구별해.

~~~sh
yt-dlp --ignore-config --no-playlist --skip-download --no-overwrites --write-description --write-subs --write-auto-subs --sub-langs "ja,ja-orig" --sub-format vtt --retries 2 -o "work/%(id)s.%(ext)s" -- URL
python -B scripts/stage_sync.py song.egg video.mp4 > sync.json
python -B scripts/lyric_sync.py song.ja.vtt --sync sync.json --bpm 160 --seconds 9 16
python -B scripts/lyric_sync.py song.lrc --shift 2 --bpm 160
python -B scripts/lyric_sync.py words.json --shift 0 --words --text performed.txt --bpm 160
~~~

- UTF-8 VTT·SRT나 같은 판본의 동기화 가사(LRC)를 써. 영상 자막은 [시차](stage-tools.md#영상의-시간-맞추기)가 확인된 한 구간 안에서만 옮겨. 컷을 가로지르거나 근거가 없으면 시각이 비어. 일정한 차이를 확인한 자료만 `--shift`(맵 초 − 자료 초)로 옮겨. LRC의 양수 offset은 그만큼 앞당겨 해석해. 판본과 부호를 확인해.
- 시각이 없거나 부정확하면 맵 음원 또는 정렬한 보컬에 사용 가능한 음성 인식이나 강제 정렬을 적용해. 예를 들어 로컬 Whisper가 준비돼 있으면 `whisper vocals.ogg --word_timestamps True --output_format json --output_dir work`의 결과를 써. 도구·모델 설치와 다운로드 범위는 기존 합의를 지켜. ASR JSON은 `segments`의 start/end/text, `--words`는 words의 word/start/end 또는 [단어, 시작, 끝, …]을 읽어.
- `--text`는 이번 가창 순서대로 반복·짧은 응답까지 한 줄씩 적은 원문을 시간 있는 자료와 순서대로 대조해. 문자 일치로 찾은 후보라 발성 정렬은 별도로 확인해. `cueRange`는 0부터 세는 원자료 범위야. 건너뛴 구절·반복 혼동·부분 일치와 겹친 화음을 확인해. `--seconds`를 빼면 미해결 줄도 보여. `unresolved`가 0이어도 가사와 시각은 추정이야.
- 원문과 발음 시작·지속·숨을 각각 대조해. 직접 청취가 안 되면 분리 보컬의 어택·지속과 단어 시각, 입 모양 등을 비교해. 자막이 먼저 뜰 수 있어. 불확실한 글자나 박을 지어내지 마. 확인한 전체 순서만 [기존 가사 대조](stage-review.md#가사를-쓸-때만-전곡을-대조해)의 `lyric_reference`에 넘기고 실제 표시는 따로 읽어. 가사 원문과 작업 자료는 검토 기록·배포 ZIP 밖에 둬.
