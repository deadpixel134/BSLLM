# 완성한 맵을 PC에 자동 설치하기

**전곡과 수정본은 [완성본 검사](checks.md)를 마치면 같은 작업에서 바로 설치해.** [10% 이상 차이에 대한 선택](checks.md#패턴-완성-후-예상-범위와-비교하기)이나 [난이도 수정안 승인](checks.md#난이도를-바꾸기-전에-수정안-확인받기)을 기다리는 동안에는 설치하지 마. 별도 설치 질문은 생략해. 이번 작업에서 설치를 제외했거나 파일만 요청했으면 그 범위를 지켜. 설계·비교·분석, 편집 중인 조각이나 이전 곡의 ZIP은 설치하지 마. 시범본은 전곡과 분리해. 사용자가 시범 설치도 원하면 전곡을 덮지 않는 별도 폴더에 넣어.

## 어느 폴더에 넣을까

- 설치 대상은 실제로 사용하는 Windows 게임 폴더를 확인한 뒤 `--game-root`로 지정해. BSManager가 여러 버전의 [CustomLevels](https://bsmg.wiki/pc-modding.html)를 공유하면 실제 연결 대상을 확인해 한 번만 설치해. 대상이 불분명하면 먼저 물어봐.
- 새 맵은 곡과 판본이 구분되는 고유 폴더명을 골라. 수정은 작업 기록에서 같은 판본의 설치 폴더와 이전 해시를 찾아. 기존 맵과 곡명이 같아도 다른 편곡·난이도판·개인 수정본을 덮지 마. 다른 판본을 따로 남길 때는 ZIP 이름과 설치 폴더를 둘 다 구분해.
- [Info.dat](https://bsmg.wiki/mapping/map-format/info.html)와 오디오·표지·모든 난이도·조명·선택한 연출 파일이 ZIP 최상단에 있는지 확인해. 검증한 게임용 파일만 넣고 소스·문서·다른 ZIP·설치 도구·모드 DLL은 빼. 필수 모드의 설치 상태를 확인하고 빠진 항목을 보고해. 게임이나 모드 설치·설정 변경·게임 실행·외부 게시는 자동 설치에 포함되지 않아.

## 설치와 재검사

새 무대나 전면 개편은 [곡별 검토](stage-review.md)를 마치고 아래 예시처럼 모든 명령에 `--stage-review`를 붙여. 원 요청·제작 목록·검토 기록은 ZIP 옆에 둬. 셋 중 하나라도 있으면 전체 검사를 거쳐. `delivery`가 `zip`이면 설치하지 마.

- 채보 전용 검토 기록이 별도 폴더에 있다면 `--stage-review` 대신 `--chart-review DIR`을 써. `DIR`은 실제 검토 자료 폴더야.
- 검토 기록이 없는 기존 맵 가져오기, 음량 조정이나 기존 구간의 부분 수정은 `--stage-review` 대신 `--existing-map`를 써. 새 제작·전면 개편에서 파일이 빠졌다면 원 요청과 검토를 먼저 복구해.
- 이번에 검증한 맵만 설치해.

새 맵·음원 교체는 **설치 전 최종 ZIP과 설치 후 해당 폴더**에 [본편 음량 검사](audio-levels.md)를 실행해. 채보·연출만 수정한 경우에는 기존 음원과 해시가 같은지 확인해. 음량만 바꿀 때는 최신 설치본의 `Info.dat`가 가리키는 본편 하나만 교체해. ZIP과 설치 경로에서 나머지 모든 파일이 최신 설치 기록과 같은지 해시로 확인해. 설치된 음원과 검증한 ZIP 속 음원의 해시가 같으면 [전후 비교 결과](audio-levels.md#같은-곡의-조정-전후-비교)를 그대로 쓸 수 있어.

Windows의 스킬 폴더에서 [install_map.py](../scripts/install_map.py)를 실행해. 아래 값은 예시야. 실제 검증한 ZIP과 해당 판본의 폴더명으로 바꿔. ZIP 검사 시점에 SHA-256을 기록해 두고 설치에 같은 값을 써.

~~~powershell
$game = 'C:\Games\Beat Saber'
$package = 'C:\Maps\Batch\Song - Artist (Tech).zip'
$folder = 'Song - Artist (Tech)'
$verifiedHash = (Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash
python -B -X utf8 scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --stage-review --brief --check
if ($LASTEXITCODE -ne 0) { throw '패키지와 기존 설치 파일을 확인하세요.' }
python -B -X utf8 scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --stage-review --brief
if ($LASTEXITCODE -ne 0) { throw '맵 설치 결과를 확인하세요.' }
python -B -X utf8 scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --stage-review --brief --check
~~~

- `--brief`는 `--final`에서 이미 본 곡별 문장과 파일별 해시를 빼고 보여 줘. 검사는 같고, 설치하면 전체가 아래 `.installed.json`에 남아.
- 게임 실행 중에는 강제 종료하지 않고 종료를 기다려. 기본 5분이고 `--wait 분`으로 바꿔. 그때까지 안 꺼지면 아무것도 바꾸지 않고 `waiting_for_game`과 종료 코드 3으로 끝나. **설치 대기로 적고 남은 일을 먼저 해.** 다 끝나면 같은 명령을 한 번 더 실행해. 그래도 켜져 있으면 ZIP 경로와 함께 설치 대기라고 알리고 마쳐. 기다리는 동안 변경된 파일은 다시 검증해. 설치 완료 전에는 성공으로 보고하지 마.
- 첫 설치와 갱신은 ZIP 옆의 `<파일명>.zip.installed.json`에 실제 대상·ZIP과 파일별 SHA-256·백업 위치를 기록해. 같은 경로로 다시 만들 때 이 기록을 보존해. 이전 작업에서 만든 맵이나 ZIP 이름이 바뀐 갱신은 설치 전 검사와 설치 명령 양쪽에 `--previous "이전.zip"` 또는 `--previous "이전설치.json"`을 추가해. JSON에는 실제 경로 `folder`와 파일별 SHA-256 사전 `files`가 필요해.
- 기존 설치본이 이전 기록과 모두 일치할 때만 교체해. 기존 폴더 전체는 실제 `CustomLevels`와 같은 상위 폴더의 `CodexMapBackups`에 옮겨. [작업 완료 후 백업 삭제에 동의](workflow.md#완료-후-정리)할 때까지 보존해. 교체 검사가 실패하면 이전 폴더를 복구해. 일치하지 않는 파일이 있으면 작업 기록과 수동 변경을 먼저 대조해. 현재 파일로 이전 기록을 꾸며 통과시키지 마.
- 첫 명령에서 `installed`, `updated`, `already_installed` 중 하나를 확인해. `--check` 재검사에서 `already_installed`와 예상한 설치 경로·해시를 확인해. `would_install`과 `would_update`는 설치 전 상태야. 최종 답변에 설치한 판본, 실제 폴더, 검증한 해시와 백업 위치를 남겨. 게임 내 표시·플레이 확인은 실제로 한 범위만 밝혀.
- **재생목록(`.bplist`)에 든 곡은 파일이 바뀌면 목록에서 빠져.** 목록이 옛 해시를 가리키기 때문이야. 사용자가 부탁했으면 재생목록을 백업하고 그 항목의 `hash`만 결과의 `levelHash`로 바꿔. `levelid`가 있으면 `custom_level_` 뒤도 바꿔. 다른 항목과 순서는 건드리지 마. 부탁받지 않았으면 빠진다는 것만 알려 줘.
- Windows에서 [설치기 접근 검사](../scripts/game_access.py)는 관리자 그룹을 제외한 현재 계정으로 폴더와 미디어 읽기, 채보 읽기·쓰기 열기를 확인해. 새 임시 맵의 접근이 거부되면 현재 계정에만 필요한 권한을 더하고 교체 전후에 확인해. 기존 설치본은 권한을 바꾸지 않아. 다른 Windows 계정으로 실행하거나 권한 설정이 다르면 따로 확인해.
