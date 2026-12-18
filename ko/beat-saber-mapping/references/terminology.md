# 매핑 용어와 공개 준비

[BSMG 용어집](https://bsmg.wiki/mapping/glossary.html)과 [기본 매핑](https://bsmg.wiki/mapping/basic-mapping.html), [중급 매핑](https://bsmg.wiki/mapping/intermediate-mapping.html)을 기준으로 설명해. 플레이어에게는 먼저 무엇을 듣고 어떻게 움직일지 알려 줘.

| 용어 | 채보에서 확인할 것 |
| --- | --- |
| Swing · 스윙 | 한 번의 베기로 여러 노트를 칠 수 있어. 초당 노트 수(NPS)와 손별 스윙 수를 구분해. |
| Parity · 패리티 | 왼손과 오른손을 따로 읽고, 직전 포핸드나 백핸드가 끝난 자세에서 다음 베기를 시작할 수 있는지 봐. |
| Flow · 흐름 | 베기가 끝난 위치, 손목 각도와 남은 시간이 다음 스윙으로 자연스럽게 이어지는지 확인해. |
| Vision block · 시야 가림 | 먼저 보이는 노트나 벽이 다음 화살표 또는 회피 신호를 언제, 얼마나 가리는지 점검해. |
| Handclap · 손 충돌 | 두 손이 비슷한 순간 같은 공간을 향해 움직이는지 확인해. 세이버 끝이 교차하는 것과 구분해. |
| NJS · 노트 점프 속도 | 노트가 다가오는 속도야. HJD는 점프의 절반에 해당하는 시간으로, 이 도구에는 박 단위로 넣어. |
| Arc · 아크 | 의도한 스윙 궤적을 보여 주는 곡선이야. v3의 `sliders`에서 시작·끝·곡선을 확인해. |
| Chain · 체인 | 머리에서 꼬리로 이어지는 여러 조각을 한 번에 베어. v3의 `burstSliders`를 확인해. |

## Tech를 찾기 쉽게 만들기

[Info.dat](https://bsmg.wiki/mapping/map-format/info.html)에서 모드(characteristic)와 난이도(difficulty)를 구분해. Tech는 플레이 스타일이야. v2 메타데이터의 `_difficulty`에 유효한 기본값을 쓰고, `_customData._difficultyLabel`로 표시할 이름을 지정해. 전용 모드가 있으면 해당 세트의 `_customData`에 `_characteristicLabel`과 `_characteristicIconImageFilename`을 둘 수 있어. [SongCore](https://github.com/Kylemc1413/SongCore) 버전과 설정에 따라 표시가 달라져. 아이콘 파일도 ZIP에 넣어. 사이트에는 기본 난이도가 표시될 수 있으니 설명에도 어떤 모드를 고를지 써.

아티스트·곡명과 채보 제작자를 구분하고 임의의 부제를 추가하지 마. 업로드를 요청받았을 때만 [BeatSaver 규정](https://beatsaver.com/policy/tos)을 다시 확인해. 소스별 배포 권한, AI 채보 생성 여부, 필수 모드와 점멸 효과를 정확하게 밝혀. 초안 등록과 공개 상태는 따로 확인해.
