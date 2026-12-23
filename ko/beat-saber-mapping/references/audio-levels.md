# 곡을 바꿔도 음량이 비슷하도록 만들기

새 맵과 음원 교체 작업에 적용해. 먼저 합의한 판본의 앞 무음·편집·여운을 확정하고 원본을 보존해. **최종 게임용 음원 전체**를 하나의 단위로 측정해. 난이도와 시범 구간마다 따로 조절하지 마. 기존 맵의 채보·연출·난이도만 바꿀 때는 기존 오디오 바이트와 해시를 유지해. 사용자가 다른 음량을 정했다면 그 기준을 기록하고 최종본에도 똑같이 적용해.

## 기준과 방법

- 내장 예시는 [YARARARA](https://beatsaver.com/maps/52616)의 본편 음량을 참고한 설정이야. 최종 Ogg의 통합 음량은 −8.7 LUFS(±0.5 LU)를 목표로 하고, 양의 피크는 +1.4 dBTP까지 허용해. 피크가 먼저 닿으면 게인을 더 올리지 마. 재생 환경이나 배포 기준에 맞춰 `--target`과 `--ceiling`을 조정해. 0 dB를 넘는 부분은 재생 장치나 출력 설정에 따라 찌그러질 수 있어. 측정 방법은 [EBU의 음량 설명](https://tech.ebu.ch/loudness)과 [FFmpeg ebur128](https://ffmpeg.org/ffmpeg-filters.html#ebur128)을 참고해.
- 가장 큰 순간의 피크가 같아도 조용한 도입과 밀도 높은 후렴이 차지하는 비율에 따라 곡을 바꿀 때 크기가 다르게 들려. 통합 음량으로 곡 사이의 차이를 좁히고, 피크로 올릴 수 있는 한도를 정해.
- 곡 안의 강약을 유지해. **왼쪽·오른쪽, 도입·후렴·간주·끝까지 같은 고정 게인 하나**만 써. [FFmpeg volume](https://ffmpeg.org/ffmpeg-filters.html#volume)으로 전체를 키우거나 줄여. 목표 음량까지의 차이와 허용 피크까지의 여유에서 0.1 dB를 뺀 값 중 작은 쪽으로 시작해. 인코딩 후 다시 측정하고, 필요하면 원본에서 전곡 게인만 고쳐 다시 만들어. 리미터·컴프레서·클리핑·자동 게인·구간별 정규화로 숫자를 맞추지 마. 음정, 속도, 원래의 무음과 여운도 유지해.

## 내보내기와 검사

스킬 폴더에서 [map_loudness.py](../scripts/map_loudness.py)를 실행해. `ebur128` 트루 피크 측정과 `libvorbis`를 지원하는 FFmpeg가 필요해. 경로는 `--ffmpeg`로 지정할 수 있어. 전후 비교에는 같은 실행 파일을 써. 마지막 샘플 수만 다르면 오디오 시간표와 디코더를 대조한 뒤 실제 차이를 판정해. 아래 경로는 실제 파일로 바꿔. 새 출력 폴더를 먼저 준비해.

```powershell
python -B -X utf8 scripts/map_loudness.py "source/master.m4a"
python -B -X utf8 scripts/map_loudness.py "source/master.m4a" --out "build/song.egg"
python -B -X utf8 scripts/map_loudness.py "build/song.egg" --check
python -B -X utf8 scripts/map_loudness.py "dist/map.zip" --check
```

1. 첫 명령은 읽기 전용이야. 원본의 `integrated_lufs`, `true_peak_dbtp`, `range_lu`와 권장 게인을 확인해. 무음이거나 측정에 실패하면 원본과 디코더부터 확인해.
2. `--out`은 새 .egg 또는 .ogg만 만들어. 조건을 이미 충족한 Ogg Vorbis는 그대로 복사해. 원본·설치 폴더·ZIP을 덮어쓰지 마. 한 곡의 모든 난이도에서 같은 게임용 파일을 참조해. 새 맵이면 이 파일을 [최종 음원으로 등록하고](handoffs.md#최종-음원을-하나로-맞춰), 다시 내보냈을 때도 등록부터 해. 별도 미리듣기를 만들면 조정한 본편에서 잘라.
3. [조정 전후를 비교](#같은-곡의-조정-전후-비교)해. 시차가 생기면 인코딩과 타임스탬프부터 확인해. 채보 시각이나 게임 전체 볼륨을 움직여 맞추지 마.
4. 최종 ZIP과 설치 폴더의 `--check`는 Info.dat가 가리키는 **본편**을 읽어. 게임용 .egg와 .ogg는 Ogg Vorbis 식별 헤더까지 확인해. 원본에서 조정한 게인, 최종 LUFS와 dBTP, 예외만 간략히 알려 줘. 파일을 다시 만들면 ZIP과 설치 해시도 다시 확인해.

| 결과 | 처리 |
|---|---|
| `matched` | 목표와 피크 조건을 충족해. |
| `peak_limited` | 한 가지 게인을 전곡에 적용했을 때 피크 여유가 0.4 dB 이내이고 목표 음량보다 낮아. `difference_lu`만큼 차이가 난다고 밝혀. 이 표시는 피크 제한기의 사용 여부를 판별하지 않아. |
| `adjust`, `over_peak` | `--check`가 1을 반환해. 원본에서 다시 조정하고 패키지를 재검사해. |
| 실행 오류 | 종료값 2야. 원본·도구·경로를 점검해. 새 음원의 검사를 생략한 채 완료로 처리하지 마. |

프로젝트별로 `--target`, `--ceiling`, `--tolerance`를 바꾸면 출력과 재검사에 같은 인자를 사용해. 설치 시에는 [설치 절차](install.md)를 따라.

## 같은 곡의 조정 전후 비교

기준곡은 목표 음량과 허용 피크를 고를 때만 참고해. **`--compare`에는 이번 곡의 조정 전 파일**을 넣어. 같은 곡을 같은 길이로 준비하고 앞 무음·편집·끝 여운과 샘플레이트가 일치하는지 확인해. 새 맵은 편집을 마친 원본, 기존 맵은 직전 설치 폴더·백업 또는 ZIP과 대조해. 음원만 수정할 때는 원본을 확보하고 반복 인코딩을 피해.

```powershell
python -B -X utf8 scripts/map_loudness.py "dist/map.zip" --check --compare "source/aligned.wav"
python -B -X utf8 scripts/map_loudness.py "dist/updated.zip" --check --compare "backups/previous.zip"
```

- `--check`는 음량과 피크를 확인해. `--compare`를 더하면 NumPy와 SciPy를 사용해 두 파일을 원래 레이트와 채널 그대로 디코딩해. 길이·레이트·채널 수가 다르면 해당 항목을 먼저 알려 줘. 미리듣기나 다른 버전과 비교하지 마.
- `comparison`에서 0.5초씩 채널별로 비교한 증폭량의 중앙값과 편차를 확인해. 함께 조용한 구간은 제외해. 편차의 99백분위가 0.25 dB를 넘거나 한 구간이라도 0.5 dB를 넘으면 `nonuniform_gain`이야. `worst_window_sec`부터 `worst_channel`을 확인해. 작은 압축 오차와 실제 강약 변화를 구분해.
- `observed_lags_samples`는 양쪽 채널에서 고르게 고른 구간과 에너지가 큰 구간의 표본 시차야. `timing_shift`나 `waveform_change`가 뜨면 시작·변속 전후·잔향을 직접 대조해. 가장 큰 순간에도 전곡과 같은 게인이 적용됐는지 제작 과정도 확인해. 표본 검사만으로 리미터를 쓰지 않았다고 단정하지 마.
- `comparison.review`가 있으면 내용이 비어 있는지 봐. 항목이 하나라도 있으면 음량이 맞아도 종료값이 1이야. 원인을 확인하고 다시 검사해. 여러 판본은 조정 전후의 음원 해시 쌍이 같은 경우에만 음량·싱크 결과를 공유하고, 각 맵의 설치 파일은 따로 확인해.
