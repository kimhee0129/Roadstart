# Roadstart

[English](README.md) · [MIT 라이선스](LICENSE)

*Be your Lodestar from the start of the road.*

Roadstart는 Windows용 Codex가 내 PC에 설치된 CLI, MCP 서버, 스킬, 플러그인 중에서 작업에 맞는 도구를 고르도록 돕습니다.

“어느 워크플로에서 `NODE_VERSION`을 설정했지?”

지난번에 이 설정을 찾을 때는 숨김 폴더인 `.github`를 빠뜨려 두 번 검색해야 했습니다. Codex가 그때의 경험을 기록해 뒀다면, 다음번에는 Roadstart가 `rg --hidden`을 추천하면서 왜 이 옵션이 필요한지도 알려줄 수 있습니다.

어떤 도구를 쓸지는 Codex가 정합니다. 대시보드에서는 검색 순위와 최종 추천 순위가 왜 달라졌는지, 실제로 어떤 도구를 썼는지 확인할 수 있습니다.

![최근 요청별로 추천 1위와 실제 사용한 도구, 결과를 나란히 보여 주는 Roadstart 개요 화면 예시](docs/dashboard.ko.png)

## 처음 추천받기

Windows에서 PowerShell, Python 3.11 이상, Codex와 OpenRouter API 키를 준비하세요. 저장소 최상위 폴더에서 다음 명령을 실행하면 설치 후 대시보드가 열립니다.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1 -Open
```

설치 스크립트는 별도의 Python 환경을 만들고 사용자 PATH에 CLI를 추가합니다. Codex에는 [Roadstart 스킬](roadstart/integration/SKILL.md)을 설치하고 `AGENTS.md`에 작업 지침을 추가합니다. PATH를 그대로 두려면 설치할 때 `-NoPath`를 붙이세요.

1. [설정](http://127.0.0.1:47327/#settings)에서 OpenRouter 키를 저장하세요. 대시보드는 한국어와 영어를 지원합니다. 새 PowerShell 창에서 `roadstart settings --set-key`를 실행해도 됩니다.
2. 작업할 프로젝트 폴더에서 **새 PowerShell 창**을 열고 `roadstart sync`를 실행하세요. 해당 프로젝트에서 사용할 수 있는 Codex 도구를 불러옵니다. 프로젝트 전용 스킬은 그 폴더 안에서만 추천합니다.
3. ripgrep이 설치돼 있다면 `roadstart add cli rg`로 등록하세요. CLI는 신뢰하는 명령만 하나씩 등록합니다. 등록 과정에서 도움말을 실행하고 일부 내용을 OpenRouter에 보낼 수 있습니다.
4. 프로젝트에서 **새 Codex 채팅**을 열고 평소처럼 작업을 요청하세요. [세션](http://127.0.0.1:47327/#sessions)에서 추천 결과를 확인하거나 [대시보드](http://127.0.0.1:47327/)에 직접 작업을 입력해 볼 수 있습니다.

**API 비용**이 발생할 수 있습니다. 추천에는 OpenRouter를 통해 Gemini Hydrogen과 임베딩 모델을 함께 사용합니다. 처음 추천을 받을 때는 카탈로그 검색을 위한 색인을 만드느라 API 호출이 많을 수 있습니다. 이후에는 변경되지 않은 도구의 임베딩을 재사용합니다. 임베딩 모델을 바꾸면 다음 추천 때 색인을 다시 만듭니다.

## Codex가 이 도구를 고른 이유는 뭘까요?

1. Codex에 `NODE_VERSION`을 어디서 설정하는지 물어본 뒤 [개요](http://127.0.0.1:47327/)에서 해당 요청을 찾아보세요. 최근 작업마다 추천 1위와 실제로 쓴 도구, 그 결과가 나란히 보입니다. Hydrogen이 시험을 제안한 도구 중 아직 써 보지 않은 후보가 있으면 제안 이유도 볼 수 있습니다.
2. 오래된 요청은 [세션](http://127.0.0.1:47327/#sessions)에서 요청 내용, 프로젝트, 도구 이름이나 작업 ID로 찾으세요. **추천 외 도구 사용**을 선택하면 Codex가 추천 목록 밖에서 도구를 고른 작업을 볼 수 있습니다. 같은 대화에서 진행한 작업은 **채팅별 보기**로 묶어 보세요.
3. 작업을 열고 검색 기준을 **벡터**, **키워드**, **통합 검색**으로 바꿔 가며 Hydrogen의 최종 추천과 비교하세요. 모델이 어떤 선호를 받았는지는 **전달된 선호**에서 확인할 수 있습니다. 모델이 그 선호를 어떻게 반영했는지 설명한 경우에만 **선호 반영**에 이유가 표시됩니다.
4. [카탈로그](http://127.0.0.1:47327/#catalog)에서 `rg`를 열면 최근 사용 결과와 업그레이드 이력을 볼 수 있습니다. [사용 경험](http://127.0.0.1:47327/#evaluations)에서는 작성자별로 내 의견과 Codex의 관찰을 구분해 보세요. 평가 정리를 승인하면 Hydrogen이 관찰 내용을 요약합니다. 요약의 근거가 된 평가도 다시 읽을 수 있습니다.

**해결 가능성**은 이 도구로 이번 요청을 해결할 수 있을지 Hydrogen이 추정한 값입니다. Codex가 **서로 다른 작업 3건**에서 그 도구를 평가한 뒤부터 수치가 나올 수 있습니다. 같은 채팅에서도 작업이 다르면 각각 인정합니다. 작업 ID가 없는 이전 기록은 도구별로 한 채팅에서 최대 한 건만 셉니다. 미검증 도구도 요청에 잘 맞으면 추천합니다.

## 사용 통계 읽기

[개요](http://127.0.0.1:47327/)의 숫자는 전체 기간의 합계이고, 옆의 작은 그래프는 UTC 기준 최근 14일의 추이입니다. [통계](http://127.0.0.1:47327/#analytics)에서 구체적인 사례를 살펴보세요.

- **카테고리별 사용**에서 용도를 고르면 도구별 사용 결과를 볼 수 있습니다. 여러 카테고리에 속한 도구는 각각 집계합니다. `roadstart categorize`를 실행하면 Hydrogen이 새로 추가되거나 바뀐 도구를 분류합니다. `--limit 24`로 한 묶음만 처리하거나 `--force`로 다시 분류할 수 있습니다.
- **검색 1위와 Hydrogen 추천 1위**에서 검색 기준을 고르고 1위가 달랐던 작업을 열어 보세요. 양쪽 1위가 모두 기록된 작업만 집계합니다. 바뀐 선택이 유용했는지는 실제 사용 결과를 보고 판단할 수 있습니다.
- **추천 채택률**은 사용 당시 추천 여부를 확인할 수 있는 작업 중 추천 도구를 하나라도 쓴 작업의 비율입니다. 같은 작업에서 다시 추천받으면 저장된 순위는 바뀔 수 있지만, 채택 여부는 도구를 처음 썼을 때의 기록을 유지합니다.

## PowerShell에서 한 작업을 기록하는 방법

채팅에서는 Codex가 스킬의 지침에 따라 추천을 받고 사용 결과를 기록합니다. CLI를 직접 써 보고 싶다면 세션 ID와 작업 ID를 하나씩 정하세요. 같은 작업을 다시 시도하거나 메모를 덧붙일 때는 두 값을 그대로 씁니다. Codex 안에서는 세션 ID를 자동으로 읽습니다. `recommend`에서 `--task`를 생략했다면 응답에 있는 `task_id`를 이후 명령에 사용하세요.

```powershell
roadstart recommend "Which workflow sets NODE_VERSION?" --session demo --task ci-1
```

이 명령을 실행하면 추천 후보와 이유가 나옵니다. 실제로 `rg`를 썼고 `--hidden`을 붙인 뒤에야 `.github`에서 설정을 찾았다면, 사용 결과와 다음에 참고할 점을 이렇게 나눠 적을 수 있습니다.

```powershell
roadstart use cli:rg --session demo --task ci-1 --outcome success
roadstart evaluate cli:rg "The default search missed .github." `
  --session demo --task ci-1 --context "Find a workflow setting" `
  --guidance "Use rg --hidden to include .github when searching from the project root."
```

- `use`는 추천 목록에 없던 도구도 기록합니다. 한 작업에서 같은 도구를 여러 번 써도 한 건으로 셉니다. 결과는 `success`, `partial`, `failure`, `unknown` 중 하나를 고릅니다. 사용 기록이 있어야 통계에 반영됩니다.
- `evaluate`는 다음 선택에 도움이 될 경험을 남깁니다. 같은 작업에서 같은 도구를 다시 평가하면 앞선 평가를 갱신합니다. 버그가 의심되면 `--bug-note`를 붙이세요. `roadstart consolidate cli:rg`를 실행하면 Hydrogen이 원문을 보존하고 요약을 따로 저장합니다. 도구 ID를 생략하면 정리가 필요한 도구를 모두 검토합니다.
- `--author user`는 사용자가 직접 남긴 의견에 씁니다. 앞으로도 적용할 선호라면 `--scope preference`를 추가하세요. Codex의 기록은 영어를 기본으로 하되 다른 언어도 입력할 수 있습니다. 의견을 번역했다면 `--original`에 원문을 보관하세요.

<details>
<summary>새 도구 탐색과 업데이트</summary>

추천 후보가 없거나 필요한 기능이 빠졌거나, 표시된 해결 가능성 중 가장 높은 값이 60% 미만이면 외부 탐색을 제안합니다. 평가가 부족해 점수가 없다는 이유만으로 탐색을 권하지는 않습니다.

```powershell
roadstart discover "diagram export" --kind cli
roadstart upgrade --all
roadstart upgrade --kind plugin
roadstart upgrade cli:rg
roadstart upgrades cli:rg
```

`discover`는 Codex가 참고할 검색 절차와 출처를 알려줍니다. Codex는 공개해도 되는 검색어로 GitHub, MCP Registry, skills.sh, Codex Plugin Marketplace 등을 검색합니다. 출처를 확인하고 설치나 시험 전에 동의를 구합니다. 시험이 끝나면 결과를 공유하고 다시 쓸지, 한 번 더 시험할지, 제거할지 묻습니다. 제거할 때는 별도 승인이 필요합니다. 승인한 시험은 `use`에 `--trial`을 붙여 기록합니다.

전체 도구를 점검하려면 [카탈로그](http://127.0.0.1:47327/#catalog)에 안내된 `roadstart upgrade --all` 명령을 Codex에 요청하세요. 이 명령은 점검할 도구 목록을 보여줍니다. 도구 ID로 하나만 지정하거나 `--kind`로 `cli`, `mcp`, `skill`, `plugin` 중 하나를 고를 수도 있습니다. Codex가 설치 버전과 로컬 변경 사항을 확인하고 플러그인에 포함된 스킬을 상위 플러그인 단위로 묶어 업데이트 계획을 제시합니다. **사용자가 승인한 항목만 업데이트**합니다. 검증 후 `roadstart sync`로 갱신하거나 바뀐 CLI를 다시 등록하세요.

결과는 `roadstart report-upgrade TOOL --status STATUS`로 남깁니다. `checked`에는 `--from-version` 또는 `--latest-version`을, `verified`에는 `--to-version`과 검증 근거인 `--notes`를 지정하세요. 실패하거나 건너뛰었다면 `failed` 또는 `skipped`와 함께 사유를 적습니다. 설치 출처는 `--source`로 남기고 전체 이력은 `roadstart upgrades`로 확인합니다.

</details>

<details>
<summary>로컬 저장 위치, 모델에 보내는 정보와 비용</summary>

대시보드와 API는 이 PC에서만 접속할 수 있습니다. 실행 환경과 SQLite 데이터베이스의 기본 위치는 `%LOCALAPPDATA%\Roadstart`입니다. OpenRouter 키는 Windows 자격 증명 관리자에 저장합니다. 서버의 `OPENROUTER_API_KEY` 환경 변수가 있으면 그 값을 우선합니다.

Roadstart는 채팅 원문을 자동 수집하지 않습니다. 작업 설명, 도움말, 메모에는 비밀키나 비공개 URL을 넣지 마세요. `--original` 필드에 따로 보관한 원문은 이 PC에만 남습니다.

| 기능 | OpenRouter에 보내는 정보 |
| --- | --- |
| 임베딩 | 요청, 도구 명세, 재사용할 선택 기준, 요약, 지속 선호 |
| 추천 | 작업과 후보 정보, 평가 수, 사용 여부, 관련 선택 기준, 버그 메모, 요약, 의견 |
| 분류 및 CLI 등록 | 분류 시 도구 이름과 기능, 기존 카테고리. 등록 시 명령 이름과 도움말 일부 |
| 평가 정리 | 도구 ID, 기록 시각, Codex의 관찰, 작업 맥락, 선택 기준, 버그 메모, 중간 요약. 사용자 의견과 사용 기록, 프로젝트·세션 ID는 제외 |

추천 모델은 `~google/gemini-hydrogen-latest`입니다. 임베딩 기본 모델은 `google/gemini-embedding-2`이며, 0.1에서 설정을 비워 둔 경우에도 이 모델을 사용합니다. 필수 모델 호출에 실패하면 오류를 표시하고 마지막으로 성공한 결과를 유지합니다.

[설정](http://127.0.0.1:47327/#settings)에서 OpenRouter 크레딧과 개인 공급자 키로 호출한 비용을 합산해 미국 달러로 표시합니다. 비용 정보가 불완전한 요청은 미확인으로 남깁니다. 키 전체 사용액에는 같은 키를 쓰는 다른 앱의 비용도 포함될 수 있습니다.

</details>

<details>
<summary>업데이트 및 제거, 개발 환경 설정</summary>

- **Roadstart를 업데이트하려면** `.\Scripts\stop.ps1`로 서비스를 중지하고 데이터 폴더를 백업한 뒤 최신 소스에서 설치와 시작 명령을 다시 실행하세요. 서비스가 시작될 때 기존 기록을 유지하면서 SQLite 구조를 갱신합니다.
- **제거**하려면 `.\Scripts\uninstall.ps1`을 실행하세요. Roadstart가 관리하는 실행 환경과 CLI, Codex 연동이 제거됩니다. 데이터베이스와 저장된 키는 남습니다. 키도 삭제하려면 제거 전에 설정에서 지우세요.
- **명령어 목록**은 `roadstart --help`로 확인하세요. `roadstart catalog`, `roadstart show cli:rg`, `roadstart sessions`, `roadstart stats`로 도구와 기록을 살펴볼 수 있습니다. 다른 프로젝트를 동기화하려면 `roadstart sync --cwd "C:\Projects\Example"`을 실행하세요.

저장소 최상위 폴더에서 다음 명령으로 테스트를 실행하고 개발 서버를 시작할 수 있습니다. 기존 설치와 분리하려면 `ROADSTART_HOME`, `ROADSTART_PORT`, `CODEX_HOME`을 별도로 지정하세요.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m roadstart serve
```

**기존 기록의 오프라인 번역**은 선택 사항입니다. 첫 명령으로 내보낸 JSON 파일은 개인 기록이 포함될 수 있으니 비공개로 보관하세요. 키는 그대로 두고 값에 번역을 채워 검토한 뒤 두 번째 명령을 실행합니다. 적용 전에 `backups`에 SQLite 백업을 만들고 무결성을 확인합니다. 번역 누락이나 키 충돌이 있으면 변경을 취소합니다. 외부 번역 API는 호출하지 않습니다.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

</details>

[대시보드 아이콘 라이선스 · Lucide](roadstart/web/lucide-license.txt)
