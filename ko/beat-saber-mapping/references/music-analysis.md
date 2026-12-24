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

원문부터 찾아. 가사 문구는 웹의 가사 사이트에서 찾은 원문이나 동기화 가사를 가장 먼저 쓰고 음원과 대조해. 거기에 없을 때만 가사를 찾다가 나온 다른 영상의 자막을 받거나 화면에 나온 글자를 읽어. 시각은 맵 음원과 시차를 확인한 것만 써. **찾은 원문은 그대로 `DIR/lyrics/<ZIP에서 .zip을 뺀 이름>.source.txt`에 저장하고 아래 `source`에 출처를 적어.** 가사 한 줄이 한 행이면 LRC, VTT, SRT, 일반 글 모두 돼. 발음 표기나 번역이 섞였으면 원문 줄만 남겨. 이번 판본의 공식 가사, 영상 설명, 화면 속 문구와 자막도 대조하고, 자동 자막·번역·화면에 남은 이전 줄은 따로 구별해. 부른 순서대로 반복과 짧은 응답까지 한 줄씩 파일에 적어. 가사 전문을 채팅이나 터미널에 출력하지 마. `lyric_sync.py`처럼 가사를 출력하는 명령은 결과를 파일로 보내.

**시각은 1번부터 차례로 정해.** 자료가 없거나 이 판본과 안 맞는 줄만 다음 번호로 넘겨. 소리를 들을 수 있으면 어느 번호든 들어서 맞춰.

1. **자막·동기화 가사** — UTF-8 VTT·SRT·LRC를 써. 일정한 차이를 확인한 자료만 `--shift`(맵 초 − 자료 초)로 옮기고, 영상 자막은 [시차](stage-tools.md#영상의-시간-맞추기)가 확인된 한 구간 안에서만 옮겨. LRC의 양수 offset은 그만큼 앞당겨 해석해. 자막이 목소리보다 먼저 뜰 수 있어.
2. **음성 인식·강제 정렬** — 맵 음원이나 정렬한 보컬에 돌려. 로컬 Whisper가 있으면 `whisper vocals.ogg --word_timestamps True --output_format json --output_dir work`의 결과를 써. 도구·모델 설치와 다운로드는 기존 합의를 지켜. 문구는 원문을 따르고 시각만 가져와.
3. **분리 보컬의 스펙트로그램** — 쓸 수 있는 분리 도구로 목소리만 뽑아 아래 `ffmpeg` 명령으로 10초씩 그려. 명령을 못 찾으면 `C:/ffmpeg/bin/ffmpeg.exe`처럼 전체 경로를 써. 여러 겹의 가로 줄무늬가 켜지는 곳이 부르기 시작, 이어지는 길이가 끄는 음, 끊긴 틈이 숨이야. 희미한 소리가 목소리인지 분리하다 샌 악기인지 모르겠으면 공식 연주판을 같은 자리에 맞춰 비교해. 연주판에도 들린다는 이유만으로 가사에서 빼지 마. 말로 들리면 안내 음성인지, 연주판에 남은 코러스인지 따로 확인해. 코러스면 가사로 적어.
4. **섞인 음원의 스펙트로그램** — 보컬을 분리할 수 없을 때만 써. 악기 줄무늬와 겹쳐서 3번보다 틀리기 쉬워. 반주가 비는 곳과 되풀이되는 후렴을 기준으로 삼아.

- **스펙트로그램으로 단어는 알 수 없어.** 원문의 줄을 순서대로 놓고 시각만 맞춰. 원문이 없으면 지어내지 말고 `null`로 남겨. 그림을 못 보면 같은 구간의 [어택과 음량](#전곡과-필요한-소절)을 써.
- **직접 들어서 맞춘 줄만 확인이야.** 나머지는 추정이니 확인했다고 쓰지 마. 추정한 줄의 번호를 아래 `estimated`에, 방법을 `stage-review.json` 그 곡의 `lyrics.reason`에 적고 마지막 채팅에도 시각과 함께 알려 줘.
- **다 적었으면 빠진 줄을 찾아.** 음원을 처음부터 끝까지 훑어 목소리가 들리거나 보이는 구간마다 줄이 있는지 봐. **말로 들리는 외침과 추임새도 가사야.** 말이 없는 허밍만 빼. 문구를 모르면 `null`로 넣어. 코드는 원문에 있는 줄만 대조하니, 원문에 없는 줄과 줄여 적은 반복은 여기서 찾아야 해. 가리지 못한 구간은 시각을 알려 줘.
- **움직일 말도 이때 찾아.** 라임이 맞는 말, 힘주어 부르는 말, 말이 끊기는 곳을 줄 번호와 시각으로 적어 둬. 실제로 그렇게 들리는 곳만 적어. 적을 것이 없는 줄이 대부분이야. [자막을 움직일 때](stage-direction.md#자막을-움직이고-읽을-시간을-남겨) 써.

~~~sh
yt-dlp --ignore-config --no-playlist --skip-download --no-overwrites --write-description --write-subs --write-auto-subs --sub-langs "ja,ja-orig" --sub-format vtt --retries 2 -o "work/%(id)s.%(ext)s" -- URL
python -B scripts/stage_sync.py song.egg video.mp4 > sync.json
python -B scripts/lyric_sync.py song.ja.vtt --sync sync.json --bpm 160 --seconds 9 16 > work/lines.json
python -B scripts/lyric_sync.py song.lrc --shift 2 --bpm 160 > work/lines.json
python -B scripts/lyric_sync.py words.json --shift 0 --words --text performed.txt --bpm 160 > work/lines.json
ffmpeg -ss 30 -t 10 -i vocals.ogg -lavfi showspectrumpic=s=1600x800:stop=5000 work/voice-30.png
~~~

- 자막은 다운로드가 허용된 작업에서만 받고 언어 코드는 곡에 맞춰 바꿔. JavaScript 실행기가 없다는 경고가 나오면 `--js-runtimes node`를 더해. 그림의 가로 눈금에는 `-ss`의 시작 초를 더해.
- 컷을 가로지르거나 근거가 없으면 `lyric_sync.py`의 시각이 비어. ASR JSON은 `segments`의 start/end/text, `--words`는 words의 word/start/end 또는 [단어, 시작, 끝, …]을 읽어. `--text`는 원문을 순서대로 대조해. `cueRange`는 0부터 세는 원자료 범위야. 건너뛴 구절·반복 혼동·부분 일치와 겹친 화음을 확인해. `--seconds`를 빼면 미해결 줄도 보여. `unresolved`가 0이어도 가사와 시각은 추정이야.
- 정한 줄은 초를 맵 박(변속이 없으면 초 × BPM ÷ 60)으로 바꿔 `DIR/lyrics/<ZIP에서 .zip을 뺀 이름>.sung.json`에 `{"audio":"등록한 음원의 SHA-256","source":{"from":"가사 사이트 이름과 번호","leftOut":[[1,2,"제작진 표기"]]},"estimated":[2],"lines":[[32,"문구"],[40,null]]}`로 적어. `leftOut`은 원문에 있지만 이번 음원이 부르지 않는 `[첫 줄, 끝 줄, 이유]`야. 없으면 빼. 원문을 못 찾았으면 `"source":{"from":null,"searched":"찾아본 곳"}`으로 적어. `estimated`는 들어서 맞추지 못한 줄이야. 전부면 `"all"`, 모두 들었으면 `[]`를 써. [완성본과 대조하는 방법](stage-review.md#부른-가사를-전곡에서-대조해)은 무대를 만들 때 봐.
