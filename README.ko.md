# Roadstart

[English](README.md) · [MIT 라이선스](LICENSE)

Roadstart는 Windows에서 Codex가 작업에 맞는 도구를 고를 때, 내 PC에 뭐가 설치돼 있고 지난번엔 어떤 방법이 통했는지 알려 줍니다.

> “혹시 `.github` 안에도 찾아봤어요?”

배포할 때만 Node 버전이 달라져서 한참을 찾았는데, 첫 검색에서 숨김 폴더가 빠져 있었습니다. `rg --hidden`으로 다시 찾아보니 `.github/workflows/deploy.yml`에 설정이 있었죠.

다음 주엔 배포 캐시가 자꾸 초기화되는 이유를 찾게 될지도 모릅니다. 이때도 **배포 설정을 찾을 땐 숨김 폴더까지 검색하자**는 요령은 그대로 쓸 수 있습니다. Codex가 이걸 기록해 두면 Roadstart는 다음 작업에서 `--hidden`을 권하고, 왜 그 옵션을 붙이는 게 좋은지 설명할 수 있습니다.

어떤 도구를 실행할지는 Codex가 정합니다. [대시보드](http://127.0.0.1:47327/)에서 요청 하나를 열면 `rg`가 어떻게 후보에 올랐는지, 추천 이유에 지난번 메모가 쓰였는지, 실제 검색은 어땠는지 확인할 수 있습니다.

![Roadstart 개요 예시. 최근 작업에 어떤 도구를 추천했고 실제로 무엇을 썼는지 나란히 보여 줍니다.](docs/dashboard.ko.png)

## 처음 써 보기

Windows, PowerShell, Python 3.11 이상과 Codex가 필요합니다. **예시를 보거나 설치된 도구를 불러오는 데는 OpenRouter 키가 필요 없습니다.** 내 작업에 맞는 추천을 받을 때 키를 연결하세요.

저장소를 내려받은 뒤 최상위 폴더에서 PowerShell을 열고 두 명령을 차례로 실행하세요.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1 -Open
```

설치 스크립트가 별도의 Python 환경을 만들고 Codex에 [스킬](roadstart/integration/SKILL.md)과 `AGENTS.md`의 Roadstart 지침을 추가합니다. CLI는 사용자 PATH에 추가됩니다. PATH를 그대로 두려면 `.\Scripts\install.ps1 -NoPath`를 사용하세요.

### 첫 작업 연결하기

대시보드는 한국어와 영어를 지원합니다. 안내를 닫았다면 [개요](http://127.0.0.1:47327/)에서 **시작 안내**를 눌러 예시부터 다시 볼 수 있습니다. 이어서 설정하려면 **연결 상태 확인**을 누르세요.

1. **예시 먼저 보기**에서 [예시의 추천 경로](http://127.0.0.1:47327/#demo)를 여세요. 통합 검색에서 2위였던 `rg`가 왜 추천 1위가 됐을까요? 도구를 눌러 이유를 읽고 직접 별도 매겨 보세요. 이 예시는 PC에서만 열리고 비용이나 기록이 남지 않습니다.
2. **내 프로젝트 연결**에서 평소 작업하는 폴더의 전체 경로를 입력하세요. **이 폴더의 도구 확인**을 누르면 Codex의 MCP 서버, 스킬, 플러그인을 불러옵니다. 프로젝트 전용 스킬이 없어도 공용 도구를 쓸 수 있습니다.
3. **[설정](http://127.0.0.1:47327/#settings)에서 OpenRouter 키를 저장하고 개요로 돌아오세요.** 이미 키가 감지됐다면 건너뛰세요. 새 PowerShell 창에서 `roadstart settings --set-key`로 저장해도 됩니다.

   **첫 추천 전에 알아 두세요.** 작업 설명, 도구 정보와 관련 지침이 OpenRouter로 전송됩니다. Gemini Hydrogen과 임베딩 모델을 함께 사용하며 비용이 들 수 있습니다. 첫 추천 때는 카탈로그를 색인하느라 호출이 많을 수 있습니다. 이후에는 변경되지 않은 도구의 임베딩을 재사용합니다. 임베딩 모델을 바꾸면 다음 추천 때 색인을 다시 만듭니다.

4. **그 폴더에서 새 Codex 채팅을 열고** 평소 하던 일을 부탁하세요. 마땅한 질문이 떠오르지 않으면 **첫 요청 예시 복사**를 눌러 아래 문장을 붙여 넣어 보세요.

   > 이 프로젝트를 로컬에서 실행하는 방법을 찾아서 근거 파일과 함께 알려줘. 파일은 수정하지 마.

5. **결과 확인**을 누르세요. 같은 프로젝트에서 Codex가 첫 추천을 받고 도구 사용을 기록하면 **작업 열기**로 세부 내용을 볼 수 있습니다. 추천 목록 밖에서 고른 도구도 함께 보입니다. 대시보드에서 직접 추천받은 기록과 Codex 채팅의 작업은 따로 보관합니다.

CLI는 직접 등록합니다. 예를 들어 ripgrep을 쓰고 있다면 새 PowerShell 창에서 `roadstart add cli rg`를 실행하세요. 등록할 때 명령과 하위 명령의 도움말을 실행하고, 키가 있으면 일부 내용을 OpenRouter로 보낼 수 있습니다. 신뢰하는 명령만 등록하세요.

## 이 요청에 왜 이 도구를 추천했을까요?

작업을 연 상태에서 **추천 경로 보기**를 누르세요. [통계](http://127.0.0.1:47327/#analytics)에서 **요청 선택**으로 다른 작업도 불러올 수 있습니다. 요청이 많다면 작업 유형과 단계로 좁혀 보세요. 테스트 오류를 고친 요청은 **코딩 흐름**에서 **디버깅**을 골라 찾는 식입니다.

가령 “배포 캐시 키를 어디서 정하는지 찾아줘”라고 부탁했다면 이렇게 따라가 보세요.

1. **후보 검색**에서 `rg`를 눌러 보세요. 선이 같은 도구를 이어 줍니다. 검색 기준을 바꾸면 저장된 순위를 비교할 수 있습니다. 키워드 검색은 요청에 나온 단어를, 벡터 검색은 표현이 달라도 뜻이 비슷한 도구 설명을 찾습니다. 통합 검색은 두 순위에 도구 이름과 이전 메모에서 찾은 단서까지 반영합니다.
2. **Hydrogen 추천**에서 `rg`의 순위가 올라갔다면 아래 **추천 이유**를 읽어 보세요. 지난번에 남긴 숨김 폴더 메모를 근거로 들었나요?
3. **Codex 실제 사용**에서 도구를 고르면 **실제 결과**와 다음에 참고할 메모를 볼 수 있습니다. 추천 목록 밖의 도구로 해결했을 수도 있습니다. 사용 기록이 비어 있으면 결과는 아직 모릅니다.

처음에는 검색 후보와 사용 도구를 각각 다섯 개까지 보여 줍니다. 찾는 도구가 없다면 **전체 후보와 사용 도구**를 눌러 보세요.

![추천 경로 예시. 한 요청의 검색 순위, Hydrogen의 추천과 이유, 실제로 사용한 도구와 그 결과를 보여 줍니다.](docs/analytics.ko.png)

Hydrogen은 추천할 때 요청 목적에 따라 **코딩 흐름**, **기획**, **디자인**, **미디어**, **데이터 분석**, **환경·배포**, **기타** 중 한 가지와 그 안의 단계를 정합니다. 예전 기록이나 분류가 빠진 작업은 Roadstart가 내 PC에서 한국어·영어 요청 문구를 보고 추정합니다. 단서가 부족하면 **기타**로 분류합니다.

분류가 어색하면 [세션](http://127.0.0.1:47327/#sessions)에서 해당 작업을 열고 **작업 분류 수정**을 누르세요. 유형과 단계를 고른 뒤 **저장**하세요. 나중에 **자동 분류로 되돌리기**를 눌러 원래대로 돌릴 수 있습니다. 작업 ID가 없는 예전 기록은 수정할 수 없습니다.

## 지금 시험 중인 도구가 있나요?

[통계](http://127.0.0.1:47327/#analytics)의 **실험**에서 **실험 중**을 고르세요. 도구 이름 아래의 요청을 누르면 그 도구가 후보에 오른 과정을 볼 수 있습니다.

- **시험 후보**에는 Hydrogen이 골랐지만 Codex가 시험을 제안했다는 기록이 없는 도구가 나옵니다.
- **제안·승인**에서는 아직 답을 기다리는 도구와 내가 시험에 동의한 도구를 구분해 볼 수 있습니다. 시험을 미루거나 거절한 기록은 **보류·거절**에서 확인하세요.
- **결과**에는 시험이 끝난 도구가 나옵니다. 실패했거나 결과가 불분명한 경우도 포함됩니다. 다음에도 쓸지 결정하기 전에 **진행 이력**과 메모를 읽어 보세요.

## 결과에 별점 남기기

도구가 파일을 찾는 데는 성공했지만 엉뚱한 결과까지 수백 줄을 보여 줬다면 어떨까요? 사용 결과는 성공으로 두고, 그 작업에서 도구가 내게 얼마나 유용했는지는 별점으로 남길 수 있습니다.

- **내 평가**는 작업마다 도구별로 남깁니다. 추천 경로의 **Codex 실제 사용**에서 도구를 고르고 별 1개부터 5개까지 원하는 점수를 누르면 바로 저장됩니다. 다른 별을 눌러 바꾸거나 **지우기**로 없앨 수 있습니다. [카탈로그](http://127.0.0.1:47327/#catalog)에서 도구를 열면 내가 별을 매긴 작업을 모아 볼 수 있습니다.
- **AI 적합도**는 추천 당시 이 도구가 요청을 해결할 가능성을 Hydrogen이 추정한 값입니다. 80%라면 별 5개 중 4개가 채워집니다. Codex가 서로 다른 작업 3건 이상에서 도구를 평가했고 추정치가 기록된 경우에만 표시합니다.

내 별점은 추천 순위에 영향을 주지 않습니다. 다음에 무엇을 바꾸면 좋을지 Codex에 말해 주세요. 예를 들어 “앞으로 배포 설정은 `.github/workflows`부터 찾아줘”라고 하면 Codex가 이 요청을 선호 사항으로 남겨 다음 추천에 활용할 수 있습니다.

## 지난번에 배운 걸 정말 썼을까요?

[세션](http://127.0.0.1:47327/#sessions)에서 **Codex가 적용**을 고르면 이전에 남긴 지침을 실제로 활용한 작업만 볼 수 있습니다. 한 건을 열고 **이 작업에 연결된 경험**을 펼쳐 보세요.

| 확인할 것 | `rg` 예시 |
| --- | --- |
| 경험 전달 | 지난번에 쓴 숨김 폴더 검색 지침이 이번 추천 요청에 포함됐습니다. |
| 추천 근거로 인용 | Hydrogen이 해당 지침을 추천 이유로 꼽았습니다. |
| Codex가 적용 | Codex가 그 지침에 따라 검색했다고 기록했습니다. 결과는 별도로 남깁니다. |

**적용 후 성공**에는 지침을 적용한 도구가 성공한 작업만 들어갑니다. 예전 기록에 근거가 없으면 집계에서 제외합니다. Codex가 직접 적용한 지침이 Hydrogen의 추천 이유에는 없을 수도 있습니다.

같은 문제가 반복되면 **전체 통계**의 **부분 성공과 실패**에서 **검토할 기록 보기**를 열어 보세요. [사용 경험](http://127.0.0.1:47327/#evaluations)에서는 Codex의 관찰과 직접 작성한 의견을 따로 볼 수 있습니다. **평가 정리**에서 도구를 고르면 Hydrogen이 그동안 쌓인 관찰을 요약합니다. 근거가 된 원문도 그대로 남습니다.

<details>
<summary>추천 순위와 숫자를 읽는 법</summary>

- **카탈로그의 도구 카테고리**는 작업 유형과 별도로 관리합니다. 한 도구가 여러 용도에 속할 수 있어 합계가 겹칩니다. `roadstart categorize --limit 24`로 도구를 최대 24개까지 분류해 볼 수 있습니다. 비용이 들 수 있습니다. `roadstart categorize`는 새 도구와 바뀐 도구를 분류하고 `--force`를 붙이면 이미 분류한 도구도 다시 검토합니다.
- **개요**의 합계는 전체 기간 기준입니다. 옆의 작은 그래프는 최근 14일을 UTC로 집계합니다. [카탈로그](http://127.0.0.1:47327/#catalog)에서 개별 도구의 사용 결과와 업데이트 이력을 볼 수 있습니다.
- **순위 비교**에는 선택한 검색 방식과 Hydrogen의 1위가 모두 남은 작업만 포함됩니다. [세션](http://127.0.0.1:47327/#sessions)에서 요청 내용, 프로젝트, 도구 이름, 작업 ID로 찾아 벡터·키워드·통합 검색을 비교해 보세요. 사용자 선호도 모델에 전달된 내용과 모델이 설명한 영향을 구분해 표시합니다.
- **추천 채택률**은 첫 사용 시점에 추천 여부를 확인할 수 있는 작업 중 추천 도구를 하나라도 쓴 비율입니다. 다시 추천받아 순위가 바뀌어도 최초 사용 당시 기록을 유지합니다. 작업의 성공 여부는 결과에서 확인하세요.
- **해결 가능성**을 추정할 때 같은 채팅 안에서도 작업 ID가 다르면 별개의 작업으로 셉니다. 작업 ID가 없는 예전 기록은 도구당 한 채팅에서 최대 한 건으로 셉니다. 아직 평가가 부족한 도구도 추천될 수 있습니다.

</details>

## 처음에 막히기 쉬운 곳

| 증상 | 확인할 내용 |
| --- | --- |
| PowerShell이 `roadstart`를 찾지 못해요. | 설치 후 새 터미널을 엽니다. `-NoPath`로 설치했다면 `& "$env:LOCALAPPDATA\Roadstart\bin\roadstart.exe" status`처럼 실행 파일을 지정하세요. |
| 대시보드가 열리지 않아요. | Roadstart 저장소에서 `.\Scripts\start.ps1 -Open`을 다시 실행하세요. 기본 포트는 `47327`입니다. |
| 프로젝트 스킬이 안 보여요. | 작업할 폴더에서 `roadstart sync`를 실행하고 경고를 확인하세요. 다른 폴더에 있다면 `roadstart sync --cwd "C:\Projects\Example"`처럼 경로를 지정할 수 있습니다. 프로젝트 전용 스킬은 해당 범위 안에서만 추천합니다. |
| 키를 저장했는데 추천이 안 돼요. | `roadstart status`로 카탈로그를 살펴보고 요청 시 표시된 모델 오류를 확인하세요. 서버에 설정된 `OPENROUTER_API_KEY`가 저장한 키보다 우선합니다. |
| 추천만 있고 결과가 없어요. | 새 Codex 채팅에서 작업을 시작했는지 확인하세요. 같은 채팅·작업 ID에 사용 기록이 들어와야 결과가 보입니다. 사용 기록이 없어도 실패로 집계하지 않습니다. |

## 더 알아보기

<details>
<summary>PowerShell로 작업 두 건을 연결해 보기</summary>

채팅에서는 Codex가 스킬 지침에 따라 기록합니다. 직접 해 보고 싶다면 `rg`를 등록한 다음 프로젝트 폴더에서 시작하세요. 아래 명령은 실제 추천을 요청하고 기록을 남깁니다. 사용과 평가는 실제로 확인한 내용에 맞게 적으세요.

Codex 밖에서는 `--session`에 대화를 구분할 이름을 지정하세요. 여기서는 `demo`라는 세션 안에 `ci-1`, `ci-2` 두 작업을 만듭니다. 이미 이 이름을 쓴 적이 있다면 다른 세션 이름으로 바꿔 주세요.

```powershell
roadstart recommend "Which workflow sets NODE_VERSION?" --session demo --task ci-1
```

실제로 `rg --hidden`을 써서 설정을 찾았다면 결과와 다음에 참고할 점을 나눠 적습니다.

```powershell
roadstart use cli:rg --session demo --task ci-1 --outcome success
roadstart evaluate cli:rg "The first search missed .github/workflows." `
  --session demo --task ci-1 --context "Looking for CI settings from the project root" `
  --guidance "Use rg --hidden to include .github/workflows."
```

이제 같은 프로젝트에서 다른 질문을 해 보세요.

```powershell
roadstart recommend "Where is the deployment cache key set?" --session demo --task ci-2
```

응답의 `sources`에서 앞서 작성한 평가를 찾으세요. `trace.candidates`에서 `cli:rg`의 `experience_ids`를 보면 이번 작업에서 이 도구를 처음 쓰기 전에 받은 평가 ID를 확인할 수 있습니다. 그 목록에 있는 지침을 실제로 따랐다면 아래의 `17`을 해당 ID로 바꿔 기록하세요.

```powershell
roadstart use cli:rg --session demo --task ci-2 --outcome success --applied 17
```

- 같은 작업을 다시 시도할 때는 세션과 작업 ID를 유지합니다. Codex 안에서는 세션 ID를 자동으로 읽습니다. `recommend`에서 `--task`를 생략했다면 응답의 `task_id`를 다음 명령의 `--task`에 지정하세요.
- `use`는 작업당 도구별로 한 건만 셉니다. 결과는 `success`, `partial`, `failure`, `unknown` 중 하나입니다. 여러 지침을 적용했다면 `--applied ID`를 각각 붙입니다.
- 부분 성공이나 실패가 있었다면 다음에 쓸 지침을 `evaluate`로 남길 수 있습니다. 기존 지침에 해당하면 `use`에 `--link ID`, 검토 후 남길 교훈이 없으면 `--no-lesson`을 씁니다. 같은 작업에서 다른 도구로 해결했다면 그 도구의 성공을 먼저 기록하고 원래 도구에 `--resolved-by TOOL_ID`를 붙이세요.
- 한 작업에서 같은 도구에 대한 Codex 평가를 다시 남기면 이전 내용을 갱신합니다. 버그가 의심되면 `--bug-note`에 조건을 적으세요. `roadstart consolidate cli:rg`는 이 도구의 평가를 요약합니다. 도구 ID를 생략하면 정리가 필요한 모든 도구를 검토합니다.
- 직접 밝힌 의견은 `evaluate --author user`로 구분합니다. 앞으로도 적용할 선호일 때만 `--scope preference`를 추가하세요. Codex는 기본적으로 영어로 기록하며 한국어로도 입력할 수 있습니다. 의견을 번역하면 `--original`에 원문을 따로 보관하세요.

</details>

<details>
<summary>새 도구를 찾거나 업데이트하기</summary>

후보가 없거나 필수 기능이 빠진 경우, 또는 확인 가능한 해결 가능성 중 최고값이 60% 미만이면 외부 탐색을 제안합니다. 수치가 없다는 이유만으로 탐색을 권하지는 않습니다.

```powershell
roadstart discover "diagram export" --kind cli
roadstart upgrade --all
roadstart upgrade --kind plugin
roadstart upgrade cli:rg
roadstart upgrades cli:rg
```

`discover`는 Codex가 찾아볼 출처와 확인할 사항을 알려 줍니다. Codex가 공개 가능한 키워드로 GitHub, MCP Registry, skills.sh, Codex Plugin Marketplace 등을 검색하고 출처를 확인합니다. 설치하거나 시험하기 전에는 동의를 구합니다.

**실험 기록**은 `roadstart trials`로 확인합니다. 추천받은 시험 후보에는 `roadstart trial TOOL_ID --session SESSION_ID --task TASK_ID --status STATUS`로 진행 상황을 남깁니다. 이 명령은 상태만 기록합니다. 원래 추천의 도구, 세션, 작업 ID를 그대로 사용하세요.

| 실제로 한 일 | `STATUS` |
| --- | --- |
| Codex가 시험해 볼지 물었습니다. | `offered` |
| 사용자가 동의했습니다. | `approved` |
| 동의를 받고 시험을 시작했습니다. | `running` |
| 사용자가 다음으로 미루거나 거절했습니다. | `deferred` 또는 `declined` |

보류한 시험을 다시 시작하려면 새로 제안하고 동의를 받아야 합니다. 각 단계에서 `--notes`로 짧은 메모를 남길 수 있습니다.

시험을 마치면 `roadstart use TOOL_ID --session SESSION_ID --task TASK_ID --trial --outcome RESULT`로 실제 결과를 남깁니다. 결과가 불분명하면 `unknown`을 사용하세요. Codex는 결과를 공유하고 계속 쓸지, 한 번 더 시험할지, 제거할지 묻습니다. 삭제는 별도 승인이 필요합니다.

`upgrade`는 점검할 목록만 준비합니다. 도구 한 개 또는 `--kind`로 `cli`, `mcp`, `skill`, `plugin` 중 한 종류를 지정할 수 있습니다. Codex가 버전과 로컬 변경 사항을 점검하고 플러그인에 속한 스킬을 함께 묶어 계획을 제시합니다. 승인한 항목만 변경하고 동작을 검증한 후 `roadstart sync`를 실행하거나 변경된 CLI를 다시 등록합니다.

`roadstart report-upgrade TOOL --status STATUS`로 결과를 남깁니다. `checked`에는 `--from-version` 또는 `--latest-version`, `verified`에는 `--to-version`과 검증 근거인 `--notes`를 지정하세요. 실패하거나 건너뛰었다면 `failed` 또는 `skipped`와 사유를 적으세요. 설치 출처는 `--source`로 남기고 전체 이력은 `roadstart upgrades`로 확인합니다.

</details>

<details>
<summary>이 PC에 남는 정보와 OpenRouter로 보내는 정보</summary>

대시보드와 API는 로컬 주소에서 실행됩니다. 기본 저장 폴더는 `%LOCALAPPDATA%\Roadstart`로 실행 환경과 SQLite 데이터베이스가 들어 있습니다. OpenRouter 키는 Windows 자격 증명 관리자에 저장합니다. Roadstart는 채팅 전문을 자동으로 수집하지 않습니다. 작업 설명, 도구 도움말과 메모에 비밀키나 비공개 URL이 들어가지 않도록 주의하세요. **내 평가**에 남긴 별점과 `--original`로 따로 적은 원문은 로컬에만 남습니다.

| 기능 | OpenRouter로 보내는 정보 |
| --- | --- |
| 임베딩 | 요청, 도구 명세, 재사용할 지침, 요약, 장기 선호 |
| 추천 | 작업과 후보 정보, 평가 수, 사용 여부, 관련 지침과 평가 ID, 버그 메모, 요약, 의견 |
| 도구 분류와 CLI 등록 | 분류 시 도구 이름과 기능, 기존 카테고리. 등록 시 명령 이름과 도움말 일부 |
| 평가 정리 | 도구 ID, 기록 시각, Codex의 관찰, 작업 맥락, 지침, 버그 메모, 중간 요약. 사용자 의견과 사용 기록, 프로젝트·세션 ID는 제외 |

추천 모델은 `~google/gemini-hydrogen-latest`입니다. 임베딩 기본 모델은 `google/gemini-embedding-2`이며, 0.1에서 설정을 비워 둔 경우에도 이 모델을 사용합니다. 필수 모델 호출에 실패하면 오류를 표시하고 마지막으로 성공한 결과를 유지합니다.

[설정](http://127.0.0.1:47327/#settings)에서는 OpenRouter 크레딧 사용액과 개인 공급자 키로 호출한 비용을 합산해 미국 달러로 표시합니다. 비용 정보가 불완전하면 미확인으로 남깁니다. 키 전체 사용액에는 같은 키를 쓰는 다른 앱의 비용도 포함될 수 있습니다.

</details>

<details>
<summary>업데이트와 제거, 개발 환경 설정</summary>

- **Roadstart 업데이트** 전에는 `.\Scripts\stop.ps1`로 서비스를 중지하고 데이터 폴더를 백업하세요. 새 소스에서 설치 및 시작 명령을 다시 실행하면 서비스가 시작될 때 기존 기록을 유지하며 SQLite 구조를 갱신합니다.
- **제거**할 때는 `.\Scripts\uninstall.ps1`을 실행하세요. 관리 대상인 실행 환경, CLI, Codex 연동이 제거됩니다. 데이터베이스와 저장된 키는 남습니다. 키를 지우려면 제거 전에 설정에서 삭제하세요.
- **CLI 명령**은 `roadstart --help`로 확인합니다. `roadstart catalog`, `roadstart show cli:rg`, `roadstart sessions`, `roadstart stats`로 도구와 기록을 살펴볼 수 있습니다.

저장소 최상위 폴더에서 테스트를 실행하고 개발 서버를 시작하려면 다음 명령을 사용하세요. 기존 설치와 분리하려면 `ROADSTART_HOME`, `ROADSTART_PORT`, `CODEX_HOME`을 따로 지정하세요.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest tests
.\.venv\Scripts\python -m roadstart serve
```

**예전 기록을 영어로 번역하는 절차는 선택 사항입니다.** 첫 명령으로 내보낸 JSON 파일은 비공개로 보관하세요. 키를 유지한 채 번역문을 채우고 검토한 뒤 두 번째 명령을 실행합니다. 적용 전에 `backups`에 SQLite 백업을 만들고 무결성을 확인합니다. 누락되거나 키가 충돌하면 변경을 취소합니다. 외부 번역 API 호출은 없습니다.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

</details>

*Be your Lodestar from the start of the road.* · [대시보드 아이콘 · Lucide](roadstart/web/lucide-license.txt)
