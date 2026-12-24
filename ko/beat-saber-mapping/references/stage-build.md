# 모드별 제작과 실패 복구

필요한 효과만 골라. [모드와 시안](stage-concepts.md)을 정하고 [작업 사본](stage-tools.md#파일을-만들고-검사하기)에서 한 효과씩 확인해. **Unity가 없어 번들을 못 만들면 Vivify를 쓴 척하지 마.** 같은 장면을 Noodle Extensions + Chroma로 가장 가깝게 만들고, 깊이나 재질처럼 못 살린 것을 알려 줘. 사용자가 Vivify를 직접 부탁했으면 대화형은 대신할 방법을 보여 주고 물어봐. 무인은 대신 만들고, 부탁대로 못 한 점을 마지막에 꼭 알려 줘. [구도 투영](stage-focus.md#일반-python으로-시작하기)은 Unity 없이도 돼.

## 무엇을 어느 도구에 맡길까

건반·오선·음표를 쓸 때는 [한 소절의 음과 동작을 맞춰](musical-objects.md#구현과-대조) 봐. [stage_pitch.py](../scripts/stage_pitch.py)는 확인한 음에서 건반 위치와 오선의 줄·칸, 발음과 해제 박을 구하고 실제 출력에서 읽은 값을 비교해. 판정 노트의 행이나 장식 트랙 번호를 음높이로 쓰지 마.

| 표현할 변화 | 구현과 확인 순서 | 실패하면 |
|---|---|---|
| 짧은 대답·저역의 복귀 | [기본 조명](https://bsmg.wiki/mapping/basic-lighting.html)에서 환경별로 실제 켜지는 그룹을 하나씩 찾고 시작 색 → 점등 → 소등을 시험해. 순차 점등과 레이저 회전·정지는 별도 이벤트로 검사해. | 이벤트 박스와 구형 그룹이 경쟁하면 같은 채널을 중복 작성하지 마. 다른 그룹이나 단순한 면으로 전달해. |
| 같은 공간의 빛·외곽선·안개 | [환경 편집](https://heck.aeroluna.dev/environment/environment/)으로 정확한 대상과 연결한 뒤 [조명](https://heck.aeroluna.dev/items/events/)에서 ID·색·순서·간격을 확인해. [AnimateComponent](https://heck.aeroluna.dev/animation/additional-events/)의 BloomFogEnvironment는 대상 환경의 실제 초기값을 확인하고 끝에서 복귀시켜. | 환경명만으로 조명 번호·안개 초깃값을 추정하지 마. 타깃이 없거나 초기값을 모르면 해당 효과를 빼고 명암으로 대체해. |
| 짧게 지나가는 선·다시 모이는 물체 | [비판정 물체](https://heck.aeroluna.dev/items/objects/)와 [경로](https://heck.aeroluna.dev/animation/properties/)를 사용해. 준비 키는 출현 전에 보내고 실제 점프 시간·박·수명을 분리해. 부모 트랙은 반복 배치할 장식에만 연결하고 변환 전후의 중심과 끝점을 대조해. | `AssignTrackParent`의 `worldPositionStays`, 좌표 단위, 상속 순서와 중복 변환을 확인해. 부모와 자식에 같은 이동을 주지 마. 실패하면 각 자식에 독립 경로를 써. |
| 지형·바람·재질·공간의 개방 | Unity에서 지형·입자·짧은 주변 애니메이션을 만들고 [Vivify 명령](https://heck.aeroluna.dev/vivify/events/)에서 생성·재질 제어·퇴장을 정해. 같은 소절의 짧은 획은 별도 Noodle 트랙에 맡겨. | 프리팹은 더 일찍 만들되 보이지 않게 두고, 새 공간은 필요한 음에 노출해. 부하가 크면 입자·화면 효과부터 덜어. |
| 문장과 상징물 | 문장 전체가 읽히게 두고 [움직일 줄](stage-direction.md#자막을-움직이고-읽을-시간을-남겨)은 낱말, 글자, 획을 나눠 만들어 따로 움직여. | 차분한 줄은 기본 재질·배율로 두고 밑줄, 확대, 개별 지연을 넣지 마. 이전 줄의 트랙·색·크기를 재사용하기 전에 초기화해. [한글 시험 도구](../scripts/stage_lettering.py)에서는 움직일 줄에 `motion`과 `strokes`를 쓰고 차분한 줄은 `delayed=None`으로 둬. |

구조물을 숨기기 전과 후에 조명 그룹과 좌우 레이저를 각각 같은 구간으로 대조해. 부모를 통한 장식 회전, 안개 상속과 Cinema 크기도 대상 환경에서 검토해.

트랙이 있다는 것만으로 Noodle의 움직임이라고 부르지 마. 같은 이름이 어떤 대상에 붙고 위치·회전·크기·투명도가 실제로 달라지는지 추적해. 노트 점프값만 바뀌면 배경의 근거에서 빼. 모드 조합 시험은 각 층을 켠 상태, 하나씩 끈 상태, 둘 다 끈 상태를 같은 시각으로 대조해. 비교용으로 일부를 뺀 사본을 최종본으로 혼동하지 마.

## Unity에서 Windows 번들 만들기

1. [Vivify 준비 문서](https://heck.aeroluna.dev/vivify/getting-started-with-vivify/)에서 대상 게임과 모드에 맞는 Unity 버전과 빌드 대상을 확인해. 게임과 분리한 Built-in Render Pipeline 프로젝트에서 작업해. 다른 플랫폼의 번들은 해당 환경에서 다시 검증해.
2. **프로젝트 색 공간을 게임과 같은 Linear(선형)로 맞춰.** Gamma(감마)에서 정한 색은 게임에서 더 밝고 뿌옇게 보일 수 있어.
   - **도구를 새로 만들면** 에셋을 넣기 전에 `PlayerSettings.colorSpace = ColorSpace.Linear`로 정하고, 빌드 직전에 다시 읽어 다르면 멈추게 해.
   - **있던 도구나 번들을 쓰면** 빌드 전에 그 프로젝트의 `PlayerSettings.colorSpace`나 `ProjectSettings/ProjectSettings.asset`의 `m_ActiveColorSpace`(0 Gamma, 1 Linear)를 읽어. Gamma면 도구부터 고치고, 그 도구로 만든 번들을 모두 다시 빌드해 색을 새로 맞춰. 다른 곡도 쓰는 도구면 메인에게 알려. 설정을 알 수 없는 번들의 색은 미확인이야.
3. **번들에는 [고른 중심](stage-review.md#무엇으로-보여-줄까)만 넣어.** 가사나 물체가 중심이면 글자와 그 물체만 프리팹으로 묶고 하늘, 땅, 방은 만들지 마. 에디터 코드는 번들에서 제외해. 입자의 고개 기울기 추종을 끄고 속도·수량 상한·난수 시드를 확인해. 가사처럼 정확한 타이밍이 필요한 변화는 곡 시간으로 제어해.
4. [Unity 양안 셰이더 지침](https://docs.unity3d.com/2021.3/Documentation/Manual/SinglePassInstancing.html)에 맞춰 인스턴스 ID와 눈별 출력 매크로를 확인해. 화면 텍스처는 눈별 배열 샘플링을 검토해. 빌드에서 실제로 필요한 셰이더 변형이 제거되지 않았는지 번들을 다시 열어 확인해.
5. **색과 발광 입력을 따로 검사해.** 색과 밝기는 Linear로 그린 화면에서 정해. 재질의 일반 Color 속성과 sRGB 텍스처는 Unity가 선형으로 바꿔 주지만 셰이더에 적은 색, Vector, 전역 색, 정점 색은 그대로 들어갈 수 있어. 안 바뀌는 색만 `GammaToLinearSpace`로 한 번 바꿔. 입자 색은 Renderer의 Apply Active Color Space가 바꾸니 두 번 바꾸지 마. 반투명과 가산 효과는 겹친 밝기도 달라지니 설정만 바꾸고 끝내지 마. 투명 지형에서 색이 맞아도 알파가 커지면 발광이 강해질 수 있어. 빈 배경과 이미 빛이 있는 배경에 각각 두 번 그린 뒤 소멸 시점까지 RGBA를 확인해. 알파를 보존해야 하는 재질은 RGB만 쓰는 방법을 비교해. 전역 발광 설정을 바꾸지 마.
6. 프리팹과 제어할 재질을 **같은 번들의 명시적 엔트리**로 만들어. 빌드 후 [Unity의 CRC 조회](https://docs.unity3d.com/2021.3/Documentation/ScriptReference/BuildPipeline.GetCRCForAssetBundle.html)로 CRC를 얻고 파일 SHA-256과 구분해. `AssetBundle.LoadFromFile`로 CRC를 넣어 다시 열어. 엔트리 경로·재질 참조 동일성·셰이더 지원·속성명과 타입·애니메이션 길이·기본 상태를 검사해. **검사하는 스크립트가 확인한 결과를 아래 형식의 `bundle-check.json`에 직접 적게 해.** 인계와 8번의 `--proof`에 이 파일 하나를 그대로 써. 번들을 다시 빌드하면 Info와 이 파일도 같은 바이트 기준으로 갱신해.
7. v2 Info의 `_customData._assetBundle._windows2021`에 실제 CRC를 쓰고 Windows 파일명은 `bundleWindows2021.vivify`로 맞춰. 곡의 다른 메타데이터를 보존해. 대상 난이도별 요구 사항을 합치고, 고유 ID로 `InstantiatePrefab` → `SetMaterialProperty` → 원래 값으로 복귀 → `DestroyObject`를 순서대로 넣어. 끝을 넘어가는 속성 애니메이션, 재사용한 재질의 다음 장면 오염, 잔류 입자를 확인해.
8. 예를 들어 101.75초에 준비하고 102초부터 드러내. 111초에는 조명과 재질을 바꾸고 129.97초까지 숨긴 뒤 130초에 정리해. 끝나면 아래처럼 검사해. 앞은 채보 담당의 폴더야. 이미 있던 맵에 무대만 더했으면 그 맵을 앞에 넣고 [`--draft-info`](stage-tools.md#함수와-검사-조건)를 빼.

```text
python -B -X utf8 scripts/stage_audit.py "A/chart/ExpertPlusStandard.dat" "A/ExpertPlusStandard.dat" --draft-info --proof "A/bundle-check.json" --end 130
```

```json
{"sha256":"번들 파일의 SHA-256","crc":305419896,"colorSpace":"Linear","platform":"StandaloneWindows64","loaded":true,"supported":true,"materialsLinked":true,"resets":true,"floatProperties":["_Clock","_Presence"],"entries":["assets/lantern/stage.prefab","assets/lantern/world.mat","assets/lantern/letter.mat"]}
```

위는 `bundle-check.json`의 예야. **Unity에서 확인한 것만 `true`로 적어.** `entries`는 다시 연 번들의 경로 전부, `floatProperties`는 채보가 바꿀 Float 속성이야. `loaded`는 CRC로 다시 열림, `supported`는 셰이더가 모두 지원됨, `materialsLinked`는 프리팹이 `entries`의 재질을 그대로 씀, `resets`는 그 속성의 기본값이 모두 0이라는 뜻이야. 다른 항목을 더 적어도 돼.

이 검사기의 Vivify 범위는 **프리팹 하나와, 0에서 시작해 0으로 돌아오는 Float 속성으로 바꾸는 재질**이야. `entries`의 재질은 저마다 `_Presence`로 나타나고 사라져야 해. 다른 구조는 해당 번들의 참조·타입과 정리를 별도 검사하고 [ZIP 구성](checks.md#vivify와-noodle-extensions-확인하기)도 확인해. 데이터, 좌표, Unity 로드, 오프라인 투영, 실제 게임, HMD에서 어디까지 확인했는지 밝혀. **`--final`은 색 공간을 보지 않아.** 게임 화면으로 못 본 색은 미확인으로 남겨.
